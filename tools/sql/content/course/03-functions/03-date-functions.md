---
title: Dates and times
minutes: 40
job: Nearly every report is cut by time (by month, by weekday, days to ship, tenure), so you need to truncate, shift and subtract dates fluently in whichever database your company uses.
objectives:
  - Extract the date, month, weekday or hour from a timestamp with date() and strftime()
  - Shift dates with modifiers such as '+7 days' and 'start of month'
  - Calculate the number of days between two dates with julianday()
  - Translate the same logic to DATE_TRUNC, DATEADD, DATEDIFF, EXTRACT and DATE_FORMAT in other databases
review: In SQLite, dates are ISO text handled by date(), strftime() and julianday(); strftime returns text, so compare its result with '2025', not 2025.
---

The operations lead asks: "How many days do we take to ship an order, and are weekend orders slower?" The `orders`
table has `order_date` (a timestamp such as `2025-01-02 14:33:35`) and `ship_date` (a date). To answer, you need
the day of the week of each order and the number of days between two dates. SQLite handles both with a small set
of date functions.

## How SQLite stores dates

SQLite has no separate date type. Brightcart stores dates as ISO 8601 text: `YYYY-MM-DD` for dates and
`YYYY-MM-DD HH:MM:SS` for timestamps. That format sorts correctly as text, which is why the range filters in
[Filtering with WHERE](../02-filtering/01-where.html) work. Five functions read and produce these values:

| Function | Returns | Example result |
|---|---|---|
| `date(x, ...)` | `YYYY-MM-DD` | `2025-01-02` |
| `time(x, ...)` | `HH:MM:SS` | `14:33:35` |
| `datetime(x, ...)` | `YYYY-MM-DD HH:MM:SS` | `2025-01-02 14:33:35` |
| `strftime(format, x, ...)` | text in any format you choose | `2025-01` |
| `julianday(x, ...)` | a number of days (decimal) | `2460678.106655` |

## Parts of a timestamp: date() and strftime()

`date()` drops the time part. `strftime()` formats a value using codes such as `%Y` for the year:

```sql Day, month, hour and weekday of each order
SELECT order_id,
       order_date,
       date(order_date)              AS order_day,
       strftime('%Y-%m', order_date) AS order_month,
       strftime('%H', order_date)    AS order_hour,
       strftime('%w', order_date)    AS weekday_num
FROM orders
LIMIT 10;
```

The examples are for `'2025-03-09 14:05:00'`, a Sunday:

| Code | Meaning | Example |
|---|---|---|
| `%Y` | four-digit year | `2025` |
| `%m` | month, `01` to `12` | `03` |
| `%d` | day of month, `01` to `31` | `09` |
| `%H` | hour, `00` to `23` | `14` |
| `%w` | weekday, `0` = Sunday to `6` = Saturday | `0` |
| `%u` | ISO weekday, `1` = Monday to `7` = Sunday | `7` |
| `%j` | day of year, `001` to `366` | `068` |
| `%W` | week of year, `00` to `53` (weeks start Monday) | `09` |

`strftime('%Y-%m', ...)` is the usual way to label months for a report; you will group by it in
[Grouping with GROUP BY](../04-aggregation/02-group-by.html). A weekday filter uses `%w`:

```sql Orders placed on a Sunday in December 2025
SELECT order_id, order_date
FROM orders
WHERE strftime('%w', order_date) = '0'
  AND order_date >= '2025-12-01'
  AND order_date <  '2026-01-01'
LIMIT 10;
```

> [!mistake] Comparing strftime() output with a number
> `strftime()` always returns **text**. In SQLite, the text `'2025'` is not equal to the number `2025`, so
> `WHERE strftime('%Y', order_date) = 2025` returns zero rows, without an error. Compare with a quoted value
> (`= '2025'`), or convert with `CAST(strftime('%Y', order_date) AS INTEGER)`. Even better, filter years with a
> range on the raw column (`order_date >= '2025-01-01' AND order_date < '2026-01-01'`), which can use an index.

```sql The text-versus-number trap, counted
SELECT SUM(strftime('%Y', order_date) = 2025)   AS compared_to_number,
       SUM(strftime('%Y', order_date) = '2025') AS compared_to_text
FROM orders;
```

0 against 1,692. (`SUM` of a true/false test counts the true rows; you will use that pattern in
[Conditional aggregation](../04-aggregation/04-conditional-aggregation.html).)

## Shifting dates with modifiers

`date()`, `datetime()`, `strftime()` and `julianday()` accept **modifiers** after the value, applied left to right:

| Modifier | Effect | `date('2025-03-15', modifier)` |
|---|---|---|
| `'+7 days'`, `'-1 day'` | add or subtract days | `2025-03-22`, `2025-03-14` |
| `'+1 month'`, `'-1 year'` | add or subtract months or years | `2025-04-15`, `2024-03-15` |
| `'start of month'` | first day of the month | `2025-03-01` |
| `'start of year'` | 1 January of the year | `2025-01-01` |
| `'weekday 1'` | next Monday, or the same day if it already is one (`0` = Sunday) | `2025-03-17` |

Modifiers chain. The last day of the month is "start of month, plus one month, minus one day":

```sql Return window and month boundaries
SELECT order_id,
       date(order_date)                                        AS order_day,
       date(order_date, '+30 days')                            AS return_deadline,
       date(order_date, 'start of month')                      AS month_start,
       date(order_date, 'start of month', '+1 month', '-1 day') AS month_end
FROM orders
LIMIT 10;
```

`'start of month'` is the SQLite version of truncating a date to its month. Unlike a `'YYYY-MM'` label, it is
still a valid date, so you can compare it, subtract from it and join on it.

> [!warning] Adding months to the 31st
> SQLite adds a month by changing the month number and then normalizing: `date('2025-01-31', '+1 month')` is
> `2025-03-03`, because 31 February does not exist. PostgreSQL, SQL Server and MySQL return `2025-02-28`. In SQLite
> 3.46 and later, adding the `'floor'` modifier gives the same answer: `date('2025-01-31', '+1 month', 'floor')`.
> For monthly logic, the safest habit is to work from `'start of month'`.

## Days between two dates: julianday()

`julianday()` turns a date into a count of days since a fixed point in 4714 BC. Subtracting two of them gives the
days in between, including fractions of a day for times:

```sql Days from order to shipment
SELECT order_id,
       order_date,
       ship_date,
       julianday(ship_date) - julianday(date(order_date)) AS days_to_ship,
       julianday(ship_date) - julianday(order_date)       AS raw_difference
FROM orders
WHERE status = 'Delivered'
  AND order_date >= '2025-01-01'
LIMIT 10;
```

`ship_date` has no time, so it means midnight. Subtracting the full `order_date` timestamp gives fractions, and an
order shipped the same afternoon gets a negative number (-0.78 for order 1267). Apply `date()` to the timestamp
first, so both sides are whole days.

Tenure works the same way. Pick a fixed "as of" date so the result does not change every time you run it:

```sql Tenure in years at 1 January 2026
SELECT employee_id,
       hire_date,
       ROUND((julianday('2026-01-01') - julianday(hire_date)) / 365.25, 1) AS tenure_years
FROM employees
WHERE termination_date IS NULL
LIMIT 10;
```

> [!tip] 'now' is not reproducible
> `date('now')` returns today's date in UTC (`date('now', 'localtime')` for local time). It is handy for live
> dashboards, but a query that uses it gives a different answer tomorrow, and Brightcart's data stops at
> 31 December 2025. In analysis you will share, use a fixed as-of date.

## Other databases

Date functions are the least portable part of SQL. The same five jobs in each dialect:

| Job | SQLite | PostgreSQL | SQL Server | MySQL |
|---|---|---|---|---|
| Truncate to month | `date(d, 'start of month')` | `DATE_TRUNC('month', d)` | `DATETRUNC(month, d)` (2022+) | `DATE_FORMAT(d, '%Y-%m-01')` |
| Part of a date | `strftime('%m', d)` | `EXTRACT(MONTH FROM d)` | `DATEPART(month, d)`, `MONTH(d)` | `EXTRACT(MONTH FROM d)`, `MONTH(d)` |
| Add 7 days | `date(d, '+7 days')` | `d + INTERVAL '7 days'` | `DATEADD(day, 7, d)` | `DATE_ADD(d, INTERVAL 7 DAY)` |
| Days between | `julianday(b) - julianday(a)` | `b::date - a::date` | `DATEDIFF(day, a, b)` | `DATEDIFF(b, a)` |
| Format as text | `strftime('%Y-%m', d)` | `TO_CHAR(d, 'YYYY-MM')` | `FORMAT(d, 'yyyy-MM')` | `DATE_FORMAT(d, '%Y-%m')` |

```postgres
SELECT DATE_TRUNC('month', order_date)          AS order_month,   -- a timestamp, e.g. 2025-03-01 00:00:00
       EXTRACT(DOW FROM order_date)             AS weekday_num,   -- 0 = Sunday
       ship_date - order_date::date             AS days_to_ship,  -- integer
       order_date + INTERVAL '30 days'          AS return_deadline
FROM orders;
```

```tsql
SELECT DATETRUNC(month, order_date)              AS order_month,  -- SQL Server 2022+
       DATEFROMPARTS(YEAR(order_date), MONTH(order_date), 1) AS order_month_older_versions,
       DATEDIFF(day, order_date, ship_date)      AS days_to_ship,
       DATEADD(day, 30, order_date)              AS return_deadline,
       EOMONTH(order_date)                       AS month_end
FROM orders;
```

```mysql
SELECT DATE_FORMAT(order_date, '%Y-%m-01')       AS order_month,
       DAYOFWEEK(order_date)                     AS weekday_num,  -- 1 = Sunday
       DATEDIFF(ship_date, order_date)           AS days_to_ship, -- later date first
       DATE_ADD(order_date, INTERVAL 30 DAY)     AS return_deadline,
       LAST_DAY(order_date)                      AS month_end
FROM orders;
```

> [!dialect] DATEDIFF is not the same function everywhere
> SQL Server's `DATEDIFF(unit, start, end)` counts **boundaries crossed**, not elapsed time:
> `DATEDIFF(month, '2025-01-31', '2025-02-01')` is 1 and `DATEDIFF(year, '2025-12-31', '2026-01-01')` is 1. MySQL's
> `DATEDIFF(end, start)` takes the **later date first** and only counts days. Weekday numbers differ too: SQLite
> and PostgreSQL use 0 for Sunday, MySQL's `DAYOFWEEK` uses 1 for Sunday, and SQL Server's `DATEPART(weekday, d)`
> depends on the session's `DATEFIRST` setting. Check the documentation before you trust a weekday number.

## Practice

```exercise
title: Sunday orders in December 2025
ordered: false
Return the `order_id` and `order_date` of every order placed on a **Sunday** in **December 2025**.
--- hint
`strftime('%w', order_date)` is `'0'` on Sundays (as text). Add a half-open range for December 2025.
--- starter
SELECT order_id, order_date
FROM orders
WHERE strftime('%w', order_date) = 0
  AND order_date >= '2025-12-01'
  AND order_date <  '2026-01-01'
--- solution
SELECT order_id, order_date
FROM orders
WHERE strftime('%w', order_date) = '0'
  AND order_date >= '2025-12-01'
  AND order_date <  '2026-01-01';
--- explain
The starter compares text with the number 0 and returns nothing. Quoting `'0'` compares text with text.
```

```exercise
title: Days to ship in January 2025
ordered: false
For every **Delivered** order placed in **January 2025**, return `order_id`, `order_date`, `ship_date` and
`days_to_ship`: the number of whole days from the order's **calendar date** to `ship_date` (an order shipped the
same day has 0).
--- hint
`julianday(ship_date) - julianday(date(order_date))`. Wrapping `order_date` in `date()` removes the time part.
--- starter
SELECT order_id, order_date, ship_date,
       julianday(ship_date) - julianday(order_date) AS days_to_ship
FROM orders
WHERE status = 'Delivered'
  AND order_date >= '2025-01-01'
  AND order_date <  '2025-02-01'
--- solution
SELECT order_id,
       order_date,
       ship_date,
       julianday(ship_date) - julianday(date(order_date)) AS days_to_ship
FROM orders
WHERE status = 'Delivered'
  AND order_date >= '2025-01-01'
  AND order_date <  '2025-02-01';
--- explain
Without `date()`, the time of day leaks into the difference and produces fractions and negative values.
```

```exercise
title: How long Family memberships lasted
ordered: false
For every **Cancelled** subscription on the **Family** plan, return `subscription_id`, `start_date`, `end_date`,
`days_active` (days from `start_date` to `end_date`) and `start_month` (the first day of the start month, as a
`YYYY-MM-DD` date).
--- hint
Both columns are plain dates, so `julianday(end_date) - julianday(start_date)` gives whole days. The month start
is `date(start_date, 'start of month')`.
--- solution
SELECT subscription_id,
       start_date,
       end_date,
       julianday(end_date) - julianday(start_date) AS days_active,
       date(start_date, 'start of month')          AS start_month
FROM subscriptions
WHERE status = 'Cancelled'
  AND plan = 'Family';
--- explain
`'start of month'` keeps the value a real date, which is what a cohort analysis later in the course needs.
```

## Check your understanding

```check
What does `date('2025-03-15 18:22:01', 'start of month', '+1 month', '-1 day')` return?
- [ ] `2025-04-14`
- [x] `2025-03-31`
- [ ] `2025-04-01`
- [ ] `2025-03-31 18:22:01`
> Modifiers apply left to right: `2025-03-01`, then `2025-04-01`, then `2025-03-31`. `date()` returns only the date
> part, so no time appears.
```

```check
Why does `WHERE strftime('%m', order_date) = 3` return no rows in SQLite?
- [ ] `%m` is the code for minutes
- [x] `strftime` returns the text `'03'`, which is not equal to the number 3
- [ ] SQLite cannot filter on a function
- [ ] March has no orders
> `strftime` returns text, zero-padded. Compare with `'03'`, or convert with `CAST(... AS INTEGER) = 3`. (`%M` with a
> capital M is minutes.)
```

```check
In SQL Server, what does `DATEDIFF(year, '2025-12-31', '2026-01-01')` return?
- [ ] 0, because only one day has passed
- [x] 1, because it counts year boundaries crossed
- [ ] 0.0027, the fraction of a year
- [ ] An error, because the dates are in different years
> SQL Server's `DATEDIFF` counts how many unit boundaries lie between the two values. One New Year falls in
> between, so the answer is 1 even though only a day passed. For true age or tenure, compare days instead.
```

## Key takeaways

- SQLite dates are ISO text; `date()`, `strftime()` and `julianday()` read them.
- `strftime()` returns text: compare with `'2025'` or `'0'`, never the bare number.
- Modifiers chain left to right: `date(d, 'start of month', '+1 month', '-1 day')` is the month end.
- `julianday(b) - julianday(a)` gives days between; strip time parts with `date()` first.
- Other databases use `DATE_TRUNC`, `DATEADD`, `DATEDIFF`, `EXTRACT` and `DATE_FORMAT`, with different argument
  orders and weekday numbering.
