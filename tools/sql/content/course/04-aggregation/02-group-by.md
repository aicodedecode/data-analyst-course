---
title: Grouping with GROUP BY
minutes: 35
job: Breakdowns such as "orders by channel", "revenue by month" or "headcount by department" are GROUP BY queries, and they make up a large share of analyst requests.
objectives:
  - Group rows by one or more columns and aggregate each group
  - Apply the rule that every non-aggregated SELECT column must appear in GROUP BY
  - Group by an expression such as the order month
  - Recognize SQLite's bare-column leniency as a trap that other databases reject
review: GROUP BY returns one row per distinct combination of the grouping columns, and every column in SELECT must either be in GROUP BY or inside an aggregate.
---

The previous lesson gave you one number for the whole table. Your manager now wants a breakdown: "How many orders
came through each channel?" You need one number **per channel**, not one number overall. `GROUP BY` splits the rows
into groups and runs the aggregates once per group.

## One row per group

```sql Orders per channel
SELECT channel,
       COUNT(*) AS orders
FROM orders
GROUP BY channel;
```

The result has one row per channel: Marketplace, Online and Store. Think of it in three steps: the database sorts
the 2,957 orders into piles by `channel`, counts each pile, and returns one row per pile with the pile's label
and its count.

Any aggregate works per group:

```sql Salary profile of each department
SELECT department_id,
       COUNT(*)              AS headcount,
       ROUND(AVG(salary), 0) AS avg_salary,
       MAX(hire_date)        AS latest_hire
FROM employees
WHERE termination_date IS NULL
GROUP BY department_id
ORDER BY department_id;
```

`WHERE` removed former employees first; then each department got one row. The result shape is "one row per
department that has at least one active employee".

## Grouping by several columns

List more than one column to get one row per **combination**:

```sql Orders per channel and status
SELECT channel,
       status,
       COUNT(*) AS orders
FROM orders
GROUP BY channel, status
ORDER BY channel, status;
```

Only combinations that exist in the data appear. There is no "Marketplace, Shipped" row because no such order
exists; `GROUP BY` never invents empty groups. (Producing a full grid with zeros needs a join to a list of all
combinations, which you will see in the joins and time-analysis modules.)

## The GROUP BY rule

After grouping, each output row stands for many input rows. A column in `SELECT` must therefore have **one value
per group**. That is guaranteed for two kinds of column:

1. columns listed in `GROUP BY` (every row in the group shares the value), and
2. aggregates (they reduce the group to one value).

Anything else is ambiguous. Which `order_date` should the "West" row show when West has 1,000 orders?

> [!mistake] SQLite's bare columns look like answers
> SQLite accepts a column that is neither grouped nor aggregated and silently picks a value from some row in the
> group. The query below runs, but the `order_date` it shows means nothing. PostgreSQL, SQL Server and MySQL (in
> its default mode) reject it. Treat it as an error even when SQLite does not.

```sql A query that only SQLite accepts
SELECT region,
       order_date,          -- not grouped, not aggregated
       COUNT(*) AS orders
FROM orders
GROUP BY region;
```

The fix depends on what you meant. If you wanted the latest order date per region, aggregate it:

```sql Fixed: say which date you want
SELECT region,
       MAX(order_date) AS latest_order,
       COUNT(*)        AS orders
FROM orders
GROUP BY region;
```

If you wanted one row per region and date, add the column to `GROUP BY`. The result then has many more rows,
which is a different question.

> [!dialect] How other databases enforce the rule
> **PostgreSQL**: error `column "orders.order_date" must appear in the GROUP BY clause or be used in an aggregate
> function`. It does allow other columns of a table when you group by that table's primary key, because they are
> then guaranteed to have one value. **SQL Server**: error 8120, `Column 'orders.order_date' is invalid in the
> select list because it is not contained in either an aggregate function or the GROUP BY clause`; no exceptions.
> **MySQL**: since 5.7.5 the `ONLY_FULL_GROUP_BY` SQL mode is on by default and gives error 1055. Older servers, or
> servers where an administrator removed that mode, behave like SQLite. When you knowingly want an arbitrary value,
> MySQL offers `ANY_VALUE(col)`, which makes the intent visible.

```mysql
SELECT region,
       ANY_VALUE(order_date) AS some_order_date,  -- explicit: any value is fine
       COUNT(*) AS orders
FROM orders
GROUP BY region;
```

The opposite direction is allowed everywhere: you may group by a column you do not show. `GROUP BY region, channel`
with only `region` in `SELECT` is valid, but the result then has several rows per region with no label telling
them apart, which confuses readers. Show what you group by.

## NULL forms its own group

Rows whose grouping value is NULL are collected into a single group:

```sql Orders per discount code
SELECT discount_code,
       COUNT(*) AS orders
FROM orders
GROUP BY discount_code
ORDER BY orders DESC;
```

The largest group has `discount_code` NULL: orders placed without a code. `GROUP BY` treats all NULLs as one group,
even though `NULL = NULL` is not true in a `WHERE`. Give it a readable label with `COALESCE(discount_code, 'No code')`
in both `SELECT` and `GROUP BY` if the report goes to a business audience.

## Grouping by an expression: orders per month

You can group by any expression. Monthly trends group by the month part of a date. In SQLite,
`strftime('%Y-%m', order_date)` turns `2025-03-14 10:22:05` into `2025-03`:

```sql Orders and customers per month in 2025
SELECT strftime('%Y-%m', order_date) AS order_month,
       COUNT(*)                      AS orders,
       COUNT(DISTINCT customer_id)   AS customers
FROM orders
WHERE order_date >= '2025-01-01'
  AND order_date <  '2026-01-01'
GROUP BY strftime('%Y-%m', order_date)
ORDER BY order_month;
```

Writing the expression twice (in `SELECT` and in `GROUP BY`) works in every database. SQLite, PostgreSQL and MySQL
also let you write `GROUP BY order_month` (the alias) or `GROUP BY 1` (the first `SELECT` column). SQL Server
accepts neither, so repeating the expression is the portable habit.

> [!dialect] Month buckets in other databases
> Each engine has its own date functions. All three below return one row per month.

```postgres
SELECT DATE_TRUNC('month', order_date) AS order_month, COUNT(*) AS orders
FROM orders
GROUP BY DATE_TRUNC('month', order_date)
ORDER BY order_month;
```

```tsql
-- SQL Server 2022+: DATETRUNC; older versions: YEAR(order_date), MONTH(order_date)
SELECT DATETRUNC(month, order_date) AS order_month, COUNT(*) AS orders
FROM orders
GROUP BY DATETRUNC(month, order_date)
ORDER BY order_month;
```

```mysql
SELECT DATE_FORMAT(order_date, '%Y-%m') AS order_month, COUNT(*) AS orders
FROM orders
GROUP BY order_month
ORDER BY order_month;
```

> [!tip] GROUP BY does not sort
> Results often come back in group order, but no database promises it. Add `ORDER BY` whenever order matters,
> especially for months.

## Money by group: the general ledger

`gl_transactions` holds every accounting posting, with revenue positive and costs negative. Grouping one year of it
by account gives a compact profit and loss view:

```sql Net amount per account, 2025
SELECT account_id,
       COUNT(*)              AS postings,
       ROUND(SUM(amount), 2) AS net_amount
FROM gl_transactions
WHERE txn_date >= '2025-01-01'
  AND txn_date <  '2026-01-01'
GROUP BY account_id
ORDER BY account_id;
```

Accounts 4000 and 4100 are revenue (positive); the rest are costs (negative). You will turn these numbers into
labeled columns with conditional aggregation later in this module.

## Practice

```exercise
title: Customers per segment
ordered: false
Return one row per customer `segment` with two columns: `segment` and `customers` (the number of customers in it).
--- hint
GROUP BY segment and COUNT(*).
--- starter
SELECT segment
FROM customers
--- solution
SELECT segment,
       COUNT(*) AS customers
FROM customers
GROUP BY segment;
--- explain
Each segment becomes one group, and COUNT(*) counts its rows.
```

```exercise
title: Ledger net by year and cost center
ordered: true
Using `gl_transactions`, return one row per year and `cost_center` with three columns: `txn_year` (the four-digit
year of `txn_date`), `cost_center` and `net_amount` (the sum of `amount`, rounded to 2 decimals). Sort by `txn_year`,
then `cost_center`.
--- hint
`strftime('%Y', txn_date)` gives the year. Group by both the year expression and `cost_center`.
--- solution
SELECT strftime('%Y', txn_date) AS txn_year,
       cost_center,
       ROUND(SUM(amount), 2)    AS net_amount
FROM gl_transactions
GROUP BY strftime('%Y', txn_date), cost_center
ORDER BY txn_year, cost_center;
--- explain
Two grouping columns give one row per year and cost-center combination: 2 years x 4 cost centers = 8 rows.
```

```exercise
title: Monthly signups in 2024
ordered: true
Return one row per signup month in **2024** with two columns: `signup_month` (format `YYYY-MM`) and `signups`
(the number of customers who signed up that month). Sort by `signup_month`.
--- hint
Filter `signup_date` to 2024 with a half-open range, then group by `strftime('%Y-%m', signup_date)`.
--- solution
SELECT strftime('%Y-%m', signup_date) AS signup_month,
       COUNT(*)                       AS signups
FROM customers
WHERE signup_date >= '2024-01-01'
  AND signup_date <  '2025-01-01'
GROUP BY strftime('%Y-%m', signup_date)
ORDER BY signup_month;
--- explain
The expression in GROUP BY creates one bucket per month; WHERE limits the input to 2024 before grouping.
```

## Check your understanding

```check
Which query is valid in PostgreSQL and SQL Server?
- [ ] `SELECT region, channel, COUNT(*) FROM orders GROUP BY region;`
- [x] `SELECT region, channel, COUNT(*) FROM orders GROUP BY region, channel;`
- [ ] `SELECT region, COUNT(*) FROM orders;`
- [ ] `SELECT region, channel FROM orders GROUP BY COUNT(*);`
> Every non-aggregated column in SELECT must be in GROUP BY. The first query leaves `channel` out, the third has no GROUP BY at all, and you cannot group by an aggregate.
```

```check
`SELECT region, order_date, COUNT(*) FROM orders GROUP BY region;` runs in SQLite. What does `order_date` show?
- [ ] The earliest order date in each region
- [ ] The latest order date in each region
- [x] A value from some row in the group, with no guarantee which
- [ ] Every order date in the region, separated by commas
> SQLite fills a bare column from an arbitrary row of the group. It looks like data but answers no question. Use MIN or MAX, or add the column to GROUP BY.
```

```check
You group `orders` by `discount_code`, and 2,459 orders have no code. What happens to them?
- [ ] They are dropped, because NULL is not equal to NULL
- [x] They form one group whose `discount_code` is NULL
- [ ] Each becomes its own group of one row
- [ ] The query fails
> GROUP BY puts all NULLs in a single group. Label it with COALESCE if the audience needs a readable name.
```

## Key takeaways

- `GROUP BY` returns one row per distinct combination of its columns; `WHERE` runs before grouping.
- Every `SELECT` column must be grouped or aggregated; SQLite's leniency hides bugs that other engines reject.
- Group by expressions for time buckets; repeat the expression in `GROUP BY` for portability.
- NULLs form one group; add `ORDER BY` because grouping does not sort.
