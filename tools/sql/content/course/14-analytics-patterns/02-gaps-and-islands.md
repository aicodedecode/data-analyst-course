---
title: Gaps and islands
minutes: 40
job: Login streaks, consecutive days out of stock, unbroken months of subscription and missing invoice numbers are all gaps-and-islands questions, and they come up in product, operations and audit work.
objectives:
  - Group consecutive dates into islands with the date-minus-ROW_NUMBER trick
  - Report each island's start, end and length, and the longest streak per customer
  - Find gaps between rows with LAG or LEAD
  - List missing values in a numeric or date sequence
review: Consecutive dates minus their ROW_NUMBER give the same value, so that difference is a group key for each streak (island); LAG or LEAD between neighbors finds the gaps.
---

The mobile team asks: "How long do our customers' login streaks last, and who has the longest one?" The
`app_logins` table has one row per customer per day they opened the app, October to December 2025. A streak is a run
of consecutive days with no day missing. Runs of consecutive rows are called **islands**, and the missing stretches
between them are **gaps**. SQL has no "consecutive" keyword, but one subtraction does the job.

## The trick: date minus row number

Number each customer's logins in date order. Inside a streak the date goes up by one day and the row number goes up
by one, so **date minus row number stays constant**. When a day is skipped, the date jumps by more than one while the
row number still adds one, so the difference changes. That constant is a label for the island.

```sql Customer 1: the difference is constant inside each streak
SELECT login_date,
       ROW_NUMBER() OVER (ORDER BY login_date) AS rn,
       date(julianday(login_date)
            - ROW_NUMBER() OVER (ORDER BY login_date)) AS island_key
FROM app_logins
WHERE customer_id = 1
ORDER BY login_date
LIMIT 12;
```

`julianday()` turns the text date into a day number, so subtracting the row number moves back that many days;
`date()` turns it back into text only so you can read it. Logins on 14 and 15 October share the key `2025-10-13`; the
run from 21 to 25 October shares `2025-10-18`. The key itself means nothing; only "same key, same island" matters.

> [!mistake] Subtracting a number from a text date
> In SQLite, `'2025-10-14' - 1` does not move back a day. The text is converted to the number at its start, 2025,
> so the result is 2024 for every row in 2025, and every login lands in the same "island". Convert first:
> `julianday(login_date) - rn`. Other databases need a real `DATE` and a date function (see the dialect note below).

```sql The bug: text minus a number
SELECT login_date, login_date - 1 AS broken, date(julianday(login_date) - 1) AS day_before
FROM app_logins
WHERE customer_id = 1
LIMIT 3;
```

## From labels to streaks

Once every row has its island key, an ordinary `GROUP BY` turns each island into one row. You must partition the row
number by customer, otherwise one customer's numbering runs into the next.

```sql Every login streak with its start, end and length
WITH numbered AS (
  SELECT customer_id, login_date,
         julianday(login_date)
           - ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY login_date) AS grp
  FROM app_logins
)
SELECT customer_id,
       MIN(login_date) AS streak_start,
       MAX(login_date) AS streak_end,
       COUNT(*)        AS streak_days
FROM numbered
GROUP BY customer_id, grp
ORDER BY streak_days DESC, customer_id
LIMIT 10;
```

The 6,456 login rows collapse into 2,018 streaks. The longest is 23 days, by customer 37, from 20 October to
11 November. `COUNT(*)` equals the length in days only because the table has **one row per customer per day** (its
primary key guarantees it).

> [!warning] Duplicate days break the trick
> If a customer can appear twice on one day, as in a raw event log, the second row gets a new row number but the same
> date, so the difference shifts and one streak splits in two. De-duplicate first
> (`SELECT DISTINCT customer_id, date(event_time) AS d`) or number with `DENSE_RANK()`, which gives both rows of a day
> the same number.

## Summarizing islands

Streaks are now ordinary rows, so the patterns from earlier modules apply. The distribution of streak lengths tells
the team how sticky the app is:

```sql How many streaks of each length
WITH numbered AS (
  SELECT customer_id, login_date,
         julianday(login_date)
           - ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY login_date) AS grp
  FROM app_logins
),
streaks AS (
  SELECT customer_id, grp, COUNT(*) AS streak_days
  FROM numbered
  GROUP BY customer_id, grp
)
SELECT streak_days, COUNT(*) AS streaks
FROM streaks
GROUP BY streak_days
ORDER BY streak_days;
```

632 streaks (31%) are a single day, and fewer than 2% reach 12 days. For the longest streak per customer, group the
streaks again with `MAX(streak_days)`; you will do that in the practice.

## Finding gaps with LAG

Sometimes the question is about the gaps: "How long do customers stay away between visits?" Compare each row with the
previous one. A difference of more than one day is a gap, and its length is the difference minus one.

```sql The longest absences between two logins
WITH with_prev AS (
  SELECT customer_id, login_date,
         LAG(login_date) OVER (PARTITION BY customer_id ORDER BY login_date) AS prev_login
  FROM app_logins
)
SELECT customer_id, prev_login, login_date,
       CAST(julianday(login_date) - julianday(prev_login) - 1 AS INTEGER) AS days_missed
FROM with_prev
WHERE julianday(login_date) - julianday(prev_login) > 1
ORDER BY days_missed DESC, customer_id, login_date
LIMIT 10;
```

The first login of each customer has no previous row, so `prev_login` is NULL and the `WHERE` condition is not true;
those rows drop out on their own. The longest absence anyone has inside the quarter is 8 days.

The same approach finds missing days in a business series. Brightcart took orders on 358 days of 2025, so seven days
had none:

```sql Days in 2025 with no orders at all
WITH order_days AS (
  SELECT DISTINCT date(order_date) AS d
  FROM orders
  WHERE order_date >= '2024-12-31' AND order_date < '2026-01-01'
),
with_next AS (
  SELECT d, LEAD(d) OVER (ORDER BY d) AS next_d
  FROM order_days
)
SELECT date(d, '+1 day')     AS gap_start,
       date(next_d, '-1 day') AS gap_end,
       CAST(julianday(next_d) - julianday(d) - 1 AS INTEGER) AS missing_days
FROM with_next
WHERE julianday(next_d) - julianday(d) > 1
ORDER BY gap_start;
```

Each gap is a single day, such as 12 February. Including 31 December 2024 in the input lets the query notice a gap on
1 January 2025 if there were one. The other approach, a full calendar from a [date spine](../10-time-analysis/01-date-spines.html)
anti-joined to the order days, lists every missing date individually and also catches gaps at the very end of the
range; you will use it in the practice.

## Missing numbers in a sequence

Auditors ask for missing invoice or order numbers, because a skipped number can mean a deleted record. Suppose a
finance export lost a few order numbers (the CTE removes them to simulate the export):

```sql Ranges of missing order numbers
WITH invoices AS (
  SELECT order_id AS invoice_no
  FROM orders
  WHERE order_id <= 60
    AND order_id NOT IN (7, 8, 9, 23, 41, 42)
),
with_next AS (
  SELECT invoice_no, LEAD(invoice_no) OVER (ORDER BY invoice_no) AS next_no
  FROM invoices
)
SELECT invoice_no + 1 AS first_missing,
       next_no - 1    AS last_missing,
       next_no - invoice_no - 1 AS how_many
FROM with_next
WHERE next_no - invoice_no > 1;
```

Three gaps: 7 to 9, 23, and 41 to 42. Ranges keep the output short when gaps are long. To list each missing number
individually, generate the full sequence with a recursive CTE and anti-join it:

```sql Every missing number, one per row
WITH RECURSIVE invoices AS (
  SELECT order_id AS invoice_no
  FROM orders
  WHERE order_id <= 60
    AND order_id NOT IN (7, 8, 9, 23, 41, 42)
),
seq(n) AS (
  SELECT MIN(invoice_no) FROM invoices
  UNION ALL
  SELECT n + 1 FROM seq WHERE n < (SELECT MAX(invoice_no) FROM invoices)
)
SELECT s.n AS missing_no
FROM seq s
LEFT JOIN invoices i ON i.invoice_no = s.n
WHERE i.invoice_no IS NULL;
```

Islands of consecutive numbers use the same trick as dates: `invoice_no - ROW_NUMBER() OVER (ORDER BY invoice_no)`
is constant inside each unbroken run.

> [!dialect] Date minus row number in other databases
> Compute the row number in a CTE first, then subtract it with the database's date arithmetic. PostgreSQL subtracts
> an integer from a `date` directly, but `ROW_NUMBER()` returns `bigint`, so cast it. SQL Server uses `DATEADD`, MySQL
> uses `DATE_SUB`.

```postgres
WITH numbered AS (
  SELECT customer_id, login_date,
         ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY login_date) AS rn
  FROM app_logins
)
SELECT customer_id, MIN(login_date) AS streak_start, MAX(login_date) AS streak_end, COUNT(*) AS streak_days
FROM numbered
GROUP BY customer_id, login_date - rn::int;
```

```tsql
WITH numbered AS (
  SELECT customer_id, login_date,
         ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY login_date) AS rn
  FROM app_logins
)
SELECT customer_id, MIN(login_date) AS streak_start, MAX(login_date) AS streak_end, COUNT(*) AS streak_days
FROM numbered
GROUP BY customer_id, DATEADD(day, -CAST(rn AS int), login_date);
```

```mysql
WITH numbered AS (
  SELECT customer_id, login_date,
         ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY login_date) AS rn
  FROM app_logins
)
SELECT customer_id, MIN(login_date) AS streak_start, MAX(login_date) AS streak_end, COUNT(*) AS streak_days
FROM numbered
GROUP BY customer_id, DATE_SUB(login_date, INTERVAL rn DAY);
```

## Practice

```exercise
title: Longest streak per customer
ordered: false
For every customer in `app_logins`, return their **longest login streak** (the most consecutive days with a login).
Return `customer_id` and `longest_streak` (a number of days), one row per customer.
--- hint
Build the streaks first (group by `customer_id` and `julianday(login_date) - ROW_NUMBER() ...`), then group the streaks
by `customer_id` and take `MAX` of their lengths.
--- starter
WITH numbered AS (
  SELECT customer_id, login_date,
         julianday(login_date)
           - ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY login_date) AS grp
  FROM app_logins
)
SELECT customer_id, COUNT(*) AS longest_streak
FROM numbered
GROUP BY customer_id
--- solution
WITH numbered AS (
  SELECT customer_id, login_date,
         julianday(login_date)
           - ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY login_date) AS grp
  FROM app_logins
),
streaks AS (
  SELECT customer_id, COUNT(*) AS streak_days
  FROM numbered
  GROUP BY customer_id, grp
)
SELECT customer_id, MAX(streak_days) AS longest_streak
FROM streaks
GROUP BY customer_id;
--- explain
Two levels of grouping: first by customer and island to get each streak's length, then by customer alone to keep the
longest. The starter counts all of a customer's logins, which is their total active days, not a streak. 180 rows.
```

```exercise
title: Week-long streaks
ordered: true
List every login streak of **7 or more consecutive days**. Return `customer_id`, `streak_start` (first date),
`streak_end` (last date) and `streak_days`. Sort by `streak_days` from longest to shortest, then by `customer_id`,
then by `streak_start`.
--- hint
Group the numbered rows by `customer_id` and the island key, then filter the groups with `HAVING COUNT(*) >= 7`.
--- solution
WITH numbered AS (
  SELECT customer_id, login_date,
         julianday(login_date)
           - ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY login_date) AS grp
  FROM app_logins
)
SELECT customer_id,
       MIN(login_date) AS streak_start,
       MAX(login_date) AS streak_end,
       COUNT(*)        AS streak_days
FROM numbered
GROUP BY customer_id, grp
HAVING COUNT(*) >= 7
ORDER BY streak_days DESC, customer_id, streak_start;
--- explain
`HAVING` filters islands after they are formed. Filtering logins with `WHERE` would remove rows before the islands
exist and change them. A customer can appear more than once if they had two long streaks. 223 rows.
```

```exercise
title: Every day without an order in 2025
ordered: true
List **every calendar date in 2025** on which Brightcart received no orders at all (any status counts as an order).
Return one column, `missing_date`, as text in `YYYY-MM-DD` format, sorted from earliest to latest.
--- hint
Generate all 365 dates of 2025 with a recursive CTE starting at `'2025-01-01'` and adding `'+1 day'`, then keep the
dates with no matching `date(order_date)` using a LEFT JOIN and `IS NULL` (or `NOT EXISTS`).
--- solution
WITH RECURSIVE days(d) AS (
  SELECT '2025-01-01'
  UNION ALL
  SELECT date(d, '+1 day') FROM days WHERE d < '2025-12-31'
),
order_days AS (
  SELECT DISTINCT date(order_date) AS d
  FROM orders
)
SELECT days.d AS missing_date
FROM days
LEFT JOIN order_days od ON od.d = days.d
WHERE od.d IS NULL
ORDER BY missing_date;
--- explain
The spine contains every date whether or not anything happened, so the anti join returns exactly the days that had no
order: seven of them. `date(order_date)` strips the time part so the comparison is day to day.
```

## Check your understanding

```check
Logins on 3, 4, 5, 8 and 9 March get row numbers 1 to 5. What are the values of `day_number - rn`, if 3 March is day
number 100?
- [ ] 99, 99, 99, 99, 99
- [x] 99, 99, 99, 101, 101
- [ ] 99, 100, 101, 104, 105
- [ ] 100, 100, 100, 103, 103
> Day numbers are 100, 101, 102, 105, 106. Subtracting 1 to 5 gives 99, 99, 99, 101, 101: two distinct values, so
> two islands (3 to 5 March and 8 to 9 March). The jump from 99 to 101 equals the two missing days.
```

```check
A streak query on raw `web_events` (several events per customer per day) splits obvious streaks into pieces. Why?
- [ ] `julianday` cannot handle timestamps
- [x] Repeated days get extra row numbers, so date minus row number shifts within a streak
- [ ] ROW_NUMBER needs a `PARTITION BY event_type`
- [ ] GROUP BY cannot group on a calculated value
> The trick assumes one row per day. Two events on the same day add two row numbers but only one date step, so the
> key changes mid-streak. Reduce to distinct customer-days first, or use DENSE_RANK so a day's rows share a number.
```

```check
Which query finds the start and end of each run of missing invoice numbers most directly?
- [ ] `GROUP BY invoice_no HAVING COUNT(*) = 0`
- [x] Compare each number with `LEAD(invoice_no)` and keep rows where the difference is more than 1
- [ ] `SELECT MAX(invoice_no) - COUNT(*) FROM invoices`
- [ ] `SELECT invoice_no FROM invoices WHERE invoice_no IS NULL`
> A gap sits between two existing neighbors, so LEAD shows it: the range is `invoice_no + 1` to `next_no - 1`.
> GROUP BY cannot produce rows for values that do not exist, and `MAX - COUNT` only tells you how many are missing,
> not which ones.
```

## Key takeaways

- Consecutive dates minus a `ROW_NUMBER` (partitioned per entity) are constant within a run: group by that difference.
- Make sure there is one row per entity per day before numbering, or use `DENSE_RANK`.
- `LAG`/`LEAD` find gaps between neighbors; a spine plus an anti join lists every missing value.
- In SQLite convert dates with `julianday()` before doing arithmetic on them.
