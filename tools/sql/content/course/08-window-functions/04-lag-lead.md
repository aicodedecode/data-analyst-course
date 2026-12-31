---
title: LAG and LEAD
minutes: 30
job: Month-over-month growth, days between a customer's orders and the size of each salary raise all compare a row with the one before it, which is what LAG does.
objectives:
  - Read the previous or next row's value with LAG and LEAD, including offsets and defaults
  - Calculate month-over-month and year-over-year change safely with NULLIF
  - Use PARTITION BY so comparisons never cross from one customer or employee to another
  - Recognize when missing periods make LAG compare the wrong rows
review: LAG(x, n, default) reads x from n rows earlier in the window's order and LEAD reads n rows later; partition by the entity, and remember that "previous row" is not "previous month" when months are missing.
---

The monthly business review always opens with one slide: revenue this month, last month, and the percentage
change. Without window functions you would join the monthly table to itself on "month minus one". `LAG` reads the
previous row's value directly.

## LAG and LEAD

`LAG(expr)` returns `expr` from the **previous** row in the window's order; `LEAD(expr)` returns it from the
**next** row. Both need an `ORDER BY` inside `OVER`, and neither takes a frame.

```sql Each month next to the month before and after
WITH monthly AS (
  SELECT strftime('%Y-%m', o.order_date) AS month,
         ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount)), 2) AS revenue
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-01-01'
    AND o.order_date <  '2026-01-01'
  GROUP BY strftime('%Y-%m', o.order_date)
)
SELECT month, revenue,
       LAG(revenue)  OVER (ORDER BY month) AS prev_month_revenue,
       LEAD(revenue) OVER (ORDER BY month) AS next_month_revenue
FROM monthly
ORDER BY month;
```

January has no previous row in the result, so its `prev_month_revenue` is NULL; December's `next_month_revenue` is
NULL for the same reason. The `WHERE` limits the query to 2025, so December 2024 is not available to January.

## Month-over-month change

Subtract the previous value for the absolute change and divide for the percentage. Wrap the divisor in `NULLIF(...,
0)` so a zero month returns NULL instead of an error or a meaningless number.

```sql Month-over-month revenue change, 2025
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
       ROUND(revenue - LAG(revenue) OVER (ORDER BY month), 2) AS mom_change,
       ROUND(100.0 * (revenue - LAG(revenue) OVER (ORDER BY month))
             / NULLIF(LAG(revenue) OVER (ORDER BY month), 0), 1) AS mom_pct
FROM monthly
ORDER BY month;
```

October 2025 roughly doubled September, the festive-season jump the review slide should call out.

## Offsets and defaults

The full form is `LAG(expr, offset, default)`:

- `offset` is how many rows back to look (default 1). On a table with one row per month, `LAG(revenue, 12)` is the
  same month last year.
- `default` replaces the NULL you would get when that row does not exist.

```sql Year-over-year with an offset of 12
WITH monthly AS (
  SELECT strftime('%Y-%m', o.order_date) AS month,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
  GROUP BY strftime('%Y-%m', o.order_date)
)
SELECT month,
       ROUND(revenue, 2) AS revenue,
       ROUND(LAG(revenue, 12) OVER (ORDER BY month), 2) AS same_month_last_year,
       ROUND(100.0 * (revenue - LAG(revenue, 12) OVER (ORDER BY month))
             / NULLIF(LAG(revenue, 12) OVER (ORDER BY month), 0), 1) AS yoy_pct
FROM monthly
ORDER BY month DESC
LIMIT 12;
```

This works because the data has all 36 months from January 2023 to December 2025. The `LIMIT` is applied after the
windows, so the 2025 rows can still see 2024. Use a default only when it is true for the business: `LAG(quantity,
1, 0)` is fine if "no earlier row" really means zero, but a default of 0 in a growth calculation turns "no data"
into "infinite growth".

## Partition so comparisons stay inside one entity

For per-customer or per-employee comparisons, partition by the entity. Then each customer's first order has no
previous order instead of borrowing the last order of the customer before.

```sql Days since the customer's previous order
SELECT customer_id, order_id, date(order_date) AS order_day,
       LAG(date(order_date)) OVER (PARTITION BY customer_id ORDER BY order_date, order_id) AS prev_order_day,
       CAST(julianday(date(order_date))
            - julianday(LAG(date(order_date)) OVER (PARTITION BY customer_id ORDER BY order_date, order_id))
            AS INTEGER) AS days_since_prev
FROM orders
WHERE customer_id IN (1, 4)
ORDER BY customer_id, order_date;
```

`LEAD` answers the forward-looking version. A customer's last order has no next order, which is how a
"lapsed customers" query starts:

```sql Days until the next order (NULL = no later order yet)
SELECT customer_id, order_id, date(order_date) AS order_day,
       LEAD(date(order_date)) OVER (PARTITION BY customer_id ORDER BY order_date, order_id) AS next_order_day
FROM orders
WHERE customer_id = 1
ORDER BY order_date;
```

Note the `WHERE customer_id IN (1, 4)` filter is safe here because it removes whole partitions. A filter on
dates would remove earlier orders and change what `LAG` sees; to compare and then filter by date, compute `LAG` in a
CTE and filter outside, as in the last practice exercise.

> [!mistake] Assuming the previous row is the previous month
> `LAG` looks at the previous **row**, not the previous calendar period. The Kolkata store had no orders in
> March 2025, so its monthly table jumps from February to April, and April's "month-over-month" change below is
> really a two-month change. Fill missing months with a date spine first (covered in the time analysis module), or
> check that the previous period is the one you expect.

```sql Kolkata store: April is compared with February
WITH monthly AS (
  SELECT strftime('%Y-%m', o.order_date) AS month,
         COUNT(*) AS orders
  FROM orders o
  WHERE o.store_id = 7
    AND o.status <> 'Cancelled'
    AND o.order_date >= '2025-01-01'
    AND o.order_date <  '2026-01-01'
  GROUP BY strftime('%Y-%m', o.order_date)
)
SELECT month, orders,
       LAG(month)  OVER (ORDER BY month) AS compared_with,
       LAG(orders) OVER (ORDER BY month) AS prev_orders
FROM monthly
ORDER BY month;
```

Showing `LAG(month)` next to the value is a cheap guard: any row where `compared_with` is not the previous month
is a gap.

> [!dialect] LAG and LEAD elsewhere
> The syntax `LAG(expr, offset, default) OVER (...)` is identical in PostgreSQL, SQL Server 2012+, MySQL 8.0+,
> Oracle, BigQuery and Snowflake. Oracle, Snowflake, SQL Server 2022 and PostgreSQL 19 also accept `IGNORE NULLS`
> on `LAG` and `LEAD` (skip NULL values when looking back). BigQuery accepts it on `FIRST_VALUE`, `LAST_VALUE` and
> `NTH_VALUE` but not on `LAG` or `LEAD`; MySQL, SQLite and PostgreSQL 18 and earlier do not support it, so check
> your version's documentation before relying on it.

```tsql
SELECT employee_id, effective_date, salary,
       LAG(salary, 1, salary) OVER (PARTITION BY employee_id ORDER BY effective_date) AS prev_salary
FROM salary_history;
```

## Practice

```exercise
title: Month-over-month order count
ordered: true
For 2025, return one row per month with `month` (`YYYY-MM`), `orders` (number of orders that were not cancelled),
`prev_orders` (the previous month's count, NULL for January) and `pct_change` (the change versus the previous
month as a percentage, rounded to 1 decimal). Sort by month.
--- hint
Count per month in a CTE, then `LAG(orders) OVER (ORDER BY month)`. Use `100.0 *` and `NULLIF(..., 0)`.
--- solution
WITH monthly AS (
  SELECT strftime('%Y-%m', order_date) AS month, COUNT(*) AS orders
  FROM orders
  WHERE status <> 'Cancelled'
    AND order_date >= '2025-01-01'
    AND order_date <  '2026-01-01'
  GROUP BY strftime('%Y-%m', order_date)
)
SELECT month, orders,
       LAG(orders) OVER (ORDER BY month) AS prev_orders,
       ROUND(100.0 * (orders - LAG(orders) OVER (ORDER BY month))
             / NULLIF(LAG(orders) OVER (ORDER BY month), 0), 1) AS pct_change
FROM monthly
ORDER BY month;
--- explain
`100.0` forces real division (`orders` is an integer). January has no previous row, so both `prev_orders` and
`pct_change` are NULL.
```

```exercise
title: Average gap between orders
ordered: false
For customers with **at least 5 orders** (any status), return `customer_id`, `orders` (their order count) and
`avg_days_between`: the average number of days between consecutive orders, using `date(order_date)`, rounded to
1 decimal. One row per qualifying customer.
--- hint
CTE: for each order, `julianday(date(order_date)) - julianday(LAG(date(order_date)) OVER (PARTITION BY customer_id
ORDER BY order_date, order_id))`. Then group by customer: `AVG` ignores the NULL on each first order, and
`HAVING COUNT(*) >= 5`.
--- solution
WITH gaps AS (
  SELECT customer_id,
         julianday(date(order_date))
           - julianday(LAG(date(order_date)) OVER (PARTITION BY customer_id ORDER BY order_date, order_id)) AS gap_days
  FROM orders
)
SELECT customer_id,
       COUNT(*) AS orders,
       ROUND(AVG(gap_days), 1) AS avg_days_between
FROM gaps
GROUP BY customer_id
HAVING COUNT(*) >= 5;
--- explain
Each customer's first order has a NULL gap. `COUNT(*)` still counts it as an order, while `AVG` skips the NULL, so a
customer with 5 orders averages 4 gaps.
```

```exercise
title: Salary raises in 2025
ordered: false
Using `salary_history`, return every salary change with an `effective_date` in **2025** that has an earlier
salary for the same employee. Return `employee_id`, `effective_date`, `prev_salary`, `salary` and `raise_pct` (the
increase over the previous salary as a percentage, rounded to 1 decimal). The previous salary may come from before
2025.
--- hint
Compute `LAG(salary) OVER (PARTITION BY employee_id ORDER BY effective_date)` over the **whole** table in a CTE.
Filter to 2025 and to rows with a previous salary in the outer query.
--- solution
WITH changes AS (
  SELECT employee_id, effective_date, salary,
         LAG(salary) OVER (PARTITION BY employee_id ORDER BY effective_date) AS prev_salary
  FROM salary_history
)
SELECT employee_id, effective_date, prev_salary, salary,
       ROUND(100.0 * (salary - prev_salary) / prev_salary, 1) AS raise_pct
FROM changes
WHERE effective_date >= '2025-01-01'
  AND effective_date <  '2026-01-01'
  AND prev_salary IS NOT NULL;
--- explain
If you filtered to 2025 inside the CTE, the April 2025 revision would have no earlier row to look back to. Compute
the window on all rows first, then filter. Employees hired in 2025 have no earlier salary and are excluded.
```

## Check your understanding

```check
Monthly rows exist for 2025-01 through 2025-12 with no gaps. What does `LAG(revenue, 3) OVER (ORDER BY month)`
return on the 2025-02 row?
- [ ] January's revenue
- [ ] November 2024's revenue
- [x] NULL
- [ ] 0
> There is only one earlier row in the result, so the row three back does not exist and LAG returns NULL (or the default, if a third argument is given). Rows outside the query's result are never visible.
```

```check
Which expression gives days since the same customer's previous order?
- [ ] `julianday(order_date) - julianday(LAG(order_date) OVER (ORDER BY order_date))`
- [x] `julianday(order_date) - julianday(LAG(order_date) OVER (PARTITION BY customer_id ORDER BY order_date))`
- [ ] `julianday(order_date) - julianday(LEAD(order_date) OVER (PARTITION BY customer_id ORDER BY order_date))`
- [ ] `julianday(order_date) - julianday(MIN(order_date) OVER (PARTITION BY customer_id))`
> Without PARTITION BY the previous row could belong to another customer. LEAD looks forward and gives a negative number, and MIN gives days since the first order, not the previous one.
```

```check
A store's monthly table is missing June. What does `LAG(revenue)` on the July row return?
- [ ] NULL, because June is missing
- [x] May's revenue
- [ ] 0
- [ ] An error
> LAG reads the previous row in the result, which is May. That is why you fill missing periods with a date spine or check the previous period before reporting month-over-month change.
```

## Key takeaways

- `LAG(x, n, default)` looks n rows back, `LEAD` n rows forward, in the window's `ORDER BY`.
- Percentage change: `100.0 * (x - LAG(x)) / NULLIF(LAG(x), 0)`.
- Partition by the entity (customer, employee, store) so comparisons do not cross between them.
- Compute `LAG` before filtering on dates, and watch for missing periods.
