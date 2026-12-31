---
title: Running totals and window frames
minutes: 35
job: Year-to-date revenue, cumulative signups and "when did this customer pass ₹50,000 lifetime spend" are running totals, and finance will notice if yours double-counts tied dates.
objectives:
  - Build running totals and year-to-date figures with SUM() OVER (ORDER BY ...)
  - Write explicit frames with ROWS BETWEEN ... AND ...
  - Explain the default frame and why it inflates running totals when the ORDER BY has ties
  - Choose between ROWS and RANGE frames
review: Adding ORDER BY to an aggregate window makes it cumulative; the default frame is RANGE UNBOUNDED PRECEDING, which lumps tied rows together, so write ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW with a unique ORDER BY for an exact running total.
---

Finance asks for a table of 2025 monthly revenue with a "year to date" column next to it. Each row needs the sum
of its own month plus every month before it. That is a running total, and it is one window function away,
provided you understand which rows the window adds up.

## ORDER BY inside OVER makes an aggregate cumulative

`SUM(x) OVER ()` adds up the whole result. Put an `ORDER BY` inside the `OVER` and the sum becomes cumulative: each
row adds itself to everything that came before it in that order.

```sql 2025 revenue with a year-to-date running total
WITH monthly AS (
  SELECT strftime('%Y-%m', o.order_date) AS month,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-01-01'
    AND o.order_date <  '2026-01-01'
  GROUP BY strftime('%Y-%m', o.order_date)
)
SELECT month,
       ROUND(revenue, 2) AS revenue,
       ROUND(SUM(revenue) OVER (ORDER BY month), 2) AS ytd_revenue
FROM monthly
ORDER BY month;
```

The December `ytd_revenue` equals the full-year total. The `ORDER BY month` inside `OVER` controls the
accumulation; the final `ORDER BY month` only controls how rows are displayed. They are independent, and you
usually want both.

Add `PARTITION BY` to restart the total, for example each year: `SUM(revenue) OVER (PARTITION BY year ORDER BY
month)`. You will do that in the practice.

## The frame: which rows the window adds up

Inside a partition, the **frame** is the set of rows the function looks at for the current row. You can spell it
out after the `ORDER BY`:

```text
ROWS BETWEEN <start> AND <end>

start / end:  UNBOUNDED PRECEDING   the first row of the partition
              n PRECEDING           n rows before the current row
              CURRENT ROW
              n FOLLOWING           n rows after the current row
              UNBOUNDED FOLLOWING   the last row of the partition
```

A running total is `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`. A three-month window is `ROWS BETWEEN 2
PRECEDING AND CURRENT ROW`, and the grand total of the partition is `ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED
FOLLOWING`.

```sql Running, 3-month and full-year sums side by side
WITH monthly AS (
  SELECT strftime('%Y-%m', o.order_date) AS month,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-01-01'
    AND o.order_date <  '2026-01-01'
  GROUP BY strftime('%Y-%m', o.order_date)
)
SELECT month,
       ROUND(revenue, 2) AS revenue,
       ROUND(SUM(revenue) OVER (ORDER BY month
             ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW), 2) AS running_total,
       ROUND(SUM(revenue) OVER (ORDER BY month
             ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS last_3_months,
       ROUND(SUM(revenue) OVER (ORDER BY month
             ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING), 2) AS full_year
FROM monthly
ORDER BY month;
```

January and February have fewer than two earlier rows, so `last_3_months` sums only what exists there. The frame
never reaches outside the partition.

## The default frame, and the ties trap

When you write no frame, the database uses one for you:

| You write | Default frame |
|---|---|
| `OVER ()` or `OVER (PARTITION BY ...)` with no `ORDER BY` | the whole partition |
| `OVER (ORDER BY ...)` with no frame | `RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` |

`RANGE` does not count rows. It includes every row whose `ORDER BY` value is **equal** to the current row's
(its *peers*). When the `ORDER BY` has ties, all tied rows get the same, larger running total. Watch the orders
placed on 12, 15 and 20 January 2023:

```sql Default frame versus ROWS on tied dates
SELECT date(order_date) AS order_day, order_id,
       COUNT(*) OVER (ORDER BY date(order_date)) AS default_frame,
       COUNT(*) OVER (ORDER BY date(order_date), order_id
                      ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS rows_frame
FROM orders
WHERE order_date < '2023-02-01'
ORDER BY order_day, order_id;
```

Orders 6 and 7 were both placed on 12 January. With the default frame, order 6 already shows 7, because its peer
order 7 is included. With `ROWS` and a unique ordering (`order_id` as tie-breaker), the count climbs one row at a
time.

> [!mistake] Trusting the default frame for a running total
> `SUM(amount) OVER (ORDER BY txn_date)` looks like a running total, but every transaction on the same date gets
> that date's end-of-day total, so a "running balance after each transaction" report is wrong on every busy day.
> For a row-by-row running total, order by something unique and write the frame:
> `SUM(amount) OVER (ORDER BY txn_date, txn_id ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)`.

The default is harmless when the `ORDER BY` values are unique, as with one row per month in the first example.
It is also exactly what you want for "total up to and including this date". The problem is only using it without
knowing which one you are getting.

## ROWS versus RANGE

- `ROWS` counts physical rows: `2 PRECEDING` means the two rows above, whatever their values.
- `RANGE` works on values: peers are always included, and `RANGE BETWEEN 6 PRECEDING AND CURRENT ROW` (with a
  numeric or date `ORDER BY`) means "values within 6 of the current value", however many rows that is.

You will use value-based `RANGE` for true 7-day windows in the moving averages lesson. A third frame type,
`GROUPS`, counts groups of peers; it exists in SQLite, PostgreSQL and Oracle 21c+ but not in SQL Server or MySQL,
so you will rarely meet it.

```sql Cumulative share of 2025 revenue by category (Pareto style)
SELECT p.category,
       ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount)), 2) AS revenue,
       ROUND(100.0 * SUM(SUM(oi.quantity * oi.unit_price * (1 - oi.discount)))
                       OVER (ORDER BY SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) DESC
                             ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
             / SUM(SUM(oi.quantity * oi.unit_price * (1 - oi.discount))) OVER (), 1) AS cumulative_pct
FROM order_items oi
JOIN orders o   ON o.order_id = oi.order_id
JOIN products p ON p.product_id = oi.product_id
WHERE o.status <> 'Cancelled'
  AND o.order_date >= '2025-01-01'
  AND o.order_date <  '2026-01-01'
GROUP BY p.category
ORDER BY revenue DESC;
```

Electronics and Home together bring in about 85% of 2025 revenue, and the cumulative percentage reaches 100 on
the last row. The same shape answers "how many products make up 80% of
revenue", which you will build in the analytics patterns module.

> [!dialect] Frames in other databases
> PostgreSQL, MySQL 8 and Oracle support `ROWS` and `RANGE` with numeric or interval offsets; PostgreSQL and
> Oracle 21c+ also support `GROUPS`. SQL Server supports `ROWS` fully but allows `RANGE` only with `UNBOUNDED PRECEDING`, `CURRENT ROW` and
> `UNBOUNDED FOLLOWING`, not `RANGE BETWEEN 6 PRECEDING ...`. SQL Server also runs `ROWS` frames noticeably faster
> than the `RANGE` default, one more reason to write the frame explicitly.

```tsql
SELECT txn_id, txn_date, amount,
       SUM(amount) OVER (ORDER BY txn_date, txn_id
                         ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS running_balance
FROM gl_transactions;
```

## Practice

```exercise
title: Year-to-date revenue that resets each year
ordered: true
For 2024 and 2025, return one row per month with `month` (`YYYY-MM`), `revenue` (excluding cancelled orders) and
`ytd_revenue`, the running total that restarts in January of each year. Round both to 2 decimals and sort by
month.
--- hint
Aggregate per month in a CTE, then `SUM(revenue) OVER (PARTITION BY substr(month, 1, 4) ORDER BY month)`.
--- solution
WITH monthly AS (
  SELECT strftime('%Y-%m', o.order_date) AS month,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2024-01-01'
    AND o.order_date <  '2026-01-01'
  GROUP BY strftime('%Y-%m', o.order_date)
)
SELECT month,
       ROUND(revenue, 2) AS revenue,
       ROUND(SUM(revenue) OVER (PARTITION BY substr(month, 1, 4) ORDER BY month
             ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW), 2) AS ytd_revenue
FROM monthly
ORDER BY month;
--- explain
Partitioning by the year restarts the total each January. Months are unique within a year, so the default frame
would give the same numbers here, but the explicit `ROWS` frame states the intent.
```

```exercise
title: Cumulative customer signups
ordered: true
For signups in **2025**, return one row per signup month with `month` (`YYYY-MM`), `new_customers` (customers whose
`signup_date` falls in that month) and `cumulative_customers` (2025 signups up to and including that month).
Sort by month.
--- hint
`COUNT(*)` per month with `GROUP BY`, then `SUM(COUNT(*)) OVER (ORDER BY month)` in the same SELECT.
--- solution
SELECT strftime('%Y-%m', signup_date) AS month,
       COUNT(*) AS new_customers,
       SUM(COUNT(*)) OVER (ORDER BY strftime('%Y-%m', signup_date)
                           ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS cumulative_customers
FROM customers
WHERE signup_date >= '2025-01-01'
  AND signup_date <  '2026-01-01'
GROUP BY strftime('%Y-%m', signup_date)
ORDER BY month;
--- explain
The window runs after `GROUP BY`, so it adds up the monthly counts. Sorting the window by the grouped month
expression makes it cumulative.
```

```exercise
title: When customers crossed ₹50,000
ordered: false
For each customer whose lifetime spend reached **₹50,000** (50000) or more, find the order that took them over the
line. Use order revenue excluding cancelled orders, accumulated in order of `order_date`, then `order_id`. Return
`customer_id`, `order_id`, `order_date` and `cumulative_spend` (the running total after that order, rounded to
2 decimals). One row per customer.
--- hint
CTE 1: revenue per order. CTE 2: running total per customer with `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`.
CTE 3: keep rows with running total >= 50000 and number them per customer by date; keep number 1.
--- solution
WITH order_rev AS (
  SELECT o.customer_id, o.order_id, o.order_date,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
  GROUP BY o.customer_id, o.order_id, o.order_date
),
running AS (
  SELECT customer_id, order_id, order_date,
         SUM(revenue) OVER (PARTITION BY customer_id ORDER BY order_date, order_id
                            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS cumulative_spend
  FROM order_rev
),
crossed AS (
  SELECT customer_id, order_id, order_date, cumulative_spend,
         ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY order_date, order_id) AS rn
  FROM running
  WHERE cumulative_spend >= 50000
)
SELECT customer_id, order_id, order_date, ROUND(cumulative_spend, 2) AS cumulative_spend
FROM crossed
WHERE rn = 1;
--- explain
A running total only grows (revenue is positive), so the first row at or above the threshold is the crossing order.
Filtering on the running total needs its own step because `WHERE` cannot see window results in the same SELECT.
```

## Check your understanding

```check
Two transactions share `txn_date = '2025-03-05'` with amounts 100 and 50, and the running total before that day is
1,000. What does `SUM(amount) OVER (ORDER BY txn_date)` show on **both** rows?
- [ ] 1,100 and 1,150
- [x] 1,150 on both rows
- [ ] 1,000 on both rows
- [ ] An error, because the ORDER BY is not unique
> With ORDER BY and no frame, the default is RANGE UNBOUNDED PRECEDING, which includes peers (rows with the same date). Both rows see 1,000 + 100 + 50.
```

```check
Which window gives the sum of the current month and the two months before it, assuming one row per month?
- [ ] `SUM(revenue) OVER (ORDER BY month)`
- [x] `SUM(revenue) OVER (ORDER BY month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW)`
- [ ] `SUM(revenue) OVER (ORDER BY month ROWS BETWEEN 3 PRECEDING AND CURRENT ROW)`
- [ ] `SUM(revenue) OVER (PARTITION BY month)`
> Two preceding rows plus the current row is three rows. 3 PRECEDING would cover four months. The first option is a running total, and partitioning by month sums each month alone.
```

```check
What is the frame of `AVG(salary) OVER (PARTITION BY department_id)`?
- [x] Every row in the employee's department
- [ ] The rows from the start of the department up to the current row
- [ ] Only the current row
- [ ] Every row in the table
> Without ORDER BY there is no notion of "before", so the default frame is the whole partition. Adding ORDER BY would switch the default to RANGE UNBOUNDED PRECEDING and turn the average into a running average.
```

## Key takeaways

- `SUM(x) OVER (ORDER BY y)` is cumulative; `PARTITION BY` restarts it.
- Frames are `ROWS|RANGE BETWEEN start AND end`; `UNBOUNDED PRECEDING ... CURRENT ROW` is the running total.
- With `ORDER BY` and no frame you get `RANGE`, which gives tied rows the same total.
- For row-by-row totals: unique `ORDER BY` plus an explicit `ROWS` frame.
