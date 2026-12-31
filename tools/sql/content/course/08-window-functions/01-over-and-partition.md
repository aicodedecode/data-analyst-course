---
title: OVER and PARTITION BY
minutes: 30
job: Whenever a report needs a detail row next to a total, such as each order beside its customer's lifetime spend or each region beside its share of national revenue, you reach for a window function.
objectives:
  - Explain how a window function differs from GROUP BY (rows are kept, not collapsed)
  - Compute company-wide and per-group aggregates with OVER () and OVER (PARTITION BY ...)
  - Calculate percent-of-total and difference-from-average columns in one query
  - Place window functions correctly in the order a query is evaluated
review: A window function computes across a set of related rows but keeps every row; OVER () uses all rows, OVER (PARTITION BY x) restarts the calculation for each value of x.
---

The category manager asks: "For each product, show its price and how far it sits above or below the average
price of its category." With `GROUP BY category` you get the averages, but you lose the products: one row per
category comes back. You need the detail rows and the group figure on the same line. Window functions do exactly
that.

## GROUP BY collapses, OVER keeps

An aggregate with `GROUP BY` turns many rows into one row per group. The same aggregate followed by `OVER (...)`
becomes a **window function**: it still computes across many rows, but it returns its answer on every row and
removes nothing.

```sql One row per category (GROUP BY)
SELECT category, ROUND(AVG(unit_price), 2) AS avg_price
FROM products
GROUP BY category;
```

That returns 5 rows. Now the window version:

```sql One row per product, with the company average on each (OVER)
SELECT product_name, category, unit_price,
       ROUND(AVG(unit_price) OVER (), 2) AS company_avg_price
FROM products
ORDER BY product_id
LIMIT 10;
```

All 46 products come back (the `LIMIT` only trims the display). The empty brackets in `OVER ()` mean "the window
is every row in the result", so `company_avg_price` is the same on every line.

## PARTITION BY restarts the calculation per group

`PARTITION BY` splits the rows into groups, called partitions, and the function runs separately inside each one.
It is the window equivalent of `GROUP BY`, without the collapsing.

```sql Each product against its category average
SELECT product_name, category, unit_price,
       ROUND(AVG(unit_price) OVER (PARTITION BY category), 2) AS category_avg,
       ROUND(unit_price - AVG(unit_price) OVER (PARTITION BY category), 2) AS diff_from_avg
FROM products
ORDER BY category, unit_price DESC;
```

Every Books row shows the Books average, every Electronics row the Electronics average, and `diff_from_avg` is
positive for products priced above their category's norm. One query answers the manager's question.

You can partition by several columns, `PARTITION BY region, channel`, just as you can group by several columns.

## Several windows in one query

Each window function has its own `OVER`, so one `SELECT` can mix different partitions. This shows each active
employee's salary next to their department's average, their department's headcount and the company maximum:

```sql Three windows side by side
SELECT employee_id, first_name, department_id, salary,
       ROUND(AVG(salary) OVER (PARTITION BY department_id), 0) AS dept_avg_salary,
       COUNT(*)    OVER (PARTITION BY department_id)           AS dept_headcount,
       MAX(salary) OVER ()                                     AS company_max_salary
FROM employees
WHERE termination_date IS NULL
ORDER BY department_id, salary DESC
LIMIT 15;
```

`SUM`, `AVG`, `COUNT`, `MIN` and `MAX` all work as window functions. The next lessons add functions that only exist
as window functions, such as `ROW_NUMBER` and `LAG`.

## Where windows run in a query

Window functions are computed **after** `FROM`, `WHERE`, `GROUP BY` and `HAVING`, and **before** `ORDER BY` and
`LIMIT`. Two consequences follow:

- `WHERE` changes what the window sees. Above, `dept_headcount` counts only active employees because the
  `WHERE` removed the others first.
- `LIMIT` does not change what the window sees. `company_max_salary` is the maximum across all 191 active
  employees even though only 15 rows are displayed.

Because windows run after `GROUP BY`, you can apply a window to an aggregate. This is the standard
percent-of-total pattern: aggregate per group, then divide by the sum of the group totals.

```sql Each region's share of 2025 revenue
SELECT o.region,
       ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount)), 2) AS revenue,
       ROUND(100.0 * SUM(oi.quantity * oi.unit_price * (1 - oi.discount))
             / SUM(SUM(oi.quantity * oi.unit_price * (1 - oi.discount))) OVER (), 1) AS pct_of_total
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.status <> 'Cancelled'
  AND o.order_date >= '2025-01-01'
  AND o.order_date <  '2026-01-01'
GROUP BY o.region
ORDER BY revenue DESC;
```

Read `SUM(SUM(...)) OVER ()` from the inside out: the inner `SUM` is the regular aggregate, one value per region;
the outer `SUM(...) OVER ()` adds those five values across all rows of the grouped result. West and South
together bring in about two thirds of 2025 revenue.

> [!mistake] Putting a window function in WHERE
> `WHERE` runs before window functions are computed, so the value does not exist yet when rows are being filtered.
> The query below fails. To filter on a window result, compute it in a subquery or CTE and filter in the outer
> query (you will do this in the next lesson).

```sql error
SELECT product_name, category, unit_price
FROM products
WHERE unit_price > AVG(unit_price) OVER (PARTITION BY category);
```

```sql The fix: compute the window first, filter outside
SELECT product_name, category, unit_price, category_avg
FROM (
  SELECT product_name, category, unit_price,
         AVG(unit_price) OVER (PARTITION BY category) AS category_avg
  FROM products
) AS p
WHERE unit_price > category_avg
ORDER BY category, unit_price DESC;
```

The same rule applies to `HAVING`, which also runs before windows. Window functions are allowed only in `SELECT`
and `ORDER BY`.

> [!dialect] Window function support
> PostgreSQL, SQL Server, Oracle, BigQuery and Snowflake all support the syntax in this lesson. MySQL supports
> window functions from version **8.0**; MySQL 5.7 has none, which is why older MySQL code is full of self joins
> and user variables. SQLite has supported them since 3.25. In SQL Server, an `ORDER BY` inside `OVER` for
> aggregates such as `SUM` needs SQL Server 2012 or later.

## Practice

```exercise
title: Salary against the department average
ordered: false
For every **active** employee (`termination_date IS NULL`), return `employee_id`, `department_id`, `salary` and
`dept_avg_salary`: the average salary of active employees in the same department, rounded to 2 decimals.
One row per active employee.
--- hint
Filter with `WHERE termination_date IS NULL`, then use `AVG(salary) OVER (PARTITION BY department_id)`.
--- starter
SELECT employee_id, department_id, salary
FROM employees
WHERE termination_date IS NULL;
--- solution
SELECT employee_id, department_id, salary,
       ROUND(AVG(salary) OVER (PARTITION BY department_id), 2) AS dept_avg_salary
FROM employees
WHERE termination_date IS NULL;
--- explain
The `WHERE` runs first, so the average covers active employees only. `PARTITION BY department_id` restarts the
average for each department, and every employee row is kept.
```

```exercise
title: Lines and their order total
ordered: false
For orders placed on **31 December 2025** (any status), return `order_id`, `order_item_id`, `line_revenue`
(quantity * unit_price * (1 - discount)) and `order_total` (the sum of line revenue for the whole order), both
rounded to 2 decimals. One row per order line.
--- hint
Join `orders` to `order_items`, filter `order_date` with a half-open range for that day, and use
`SUM(...) OVER (PARTITION BY o.order_id)` for the total.
--- solution
SELECT o.order_id, oi.order_item_id,
       ROUND(oi.quantity * oi.unit_price * (1 - oi.discount), 2) AS line_revenue,
       ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) OVER (PARTITION BY o.order_id), 2) AS order_total
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.order_date >= '2025-12-31'
  AND o.order_date <  '2026-01-01';
--- explain
Each line keeps its own revenue, and the partitioned sum repeats the order's total on every line of that order.
Orders with a single line show the same number in both columns.
```

```exercise
title: Channel share of revenue
ordered: false
For **2024**, return one row per `channel` with `revenue` (line revenue, excluding cancelled orders) rounded to 2
decimals and `pct_of_total`, the channel's share of all 2024 revenue as a percentage rounded to 1 decimal.
--- hint
Group by channel, then divide `SUM(...)` by `SUM(SUM(...)) OVER ()`. Multiply by `100.0` to avoid integer division.
--- solution
SELECT o.channel,
       ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount)), 2) AS revenue,
       ROUND(100.0 * SUM(oi.quantity * oi.unit_price * (1 - oi.discount))
             / SUM(SUM(oi.quantity * oi.unit_price * (1 - oi.discount))) OVER (), 1) AS pct_of_total
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.status <> 'Cancelled'
  AND o.order_date >= '2024-01-01'
  AND o.order_date <  '2025-01-01'
GROUP BY o.channel;
--- explain
The window runs after `GROUP BY`, so `SUM(SUM(...)) OVER ()` adds up the three channel totals. The three
percentages sum to 100 (give or take rounding).
```

## Check your understanding

```check
`products` has 46 rows in 5 categories. How many rows does this return?

    SELECT category, AVG(unit_price) OVER (PARTITION BY category)
    FROM products;

- [ ] 5
- [x] 46
- [ ] 1
- [ ] 230
> A window function never removes rows: every product comes back, each showing its category's average. `GROUP BY category` would return 5.
```

```check
Which query correctly lists products priced above their category average?
- [ ] `SELECT * FROM products WHERE unit_price > AVG(unit_price) OVER (PARTITION BY category);`
- [ ] `SELECT * FROM products GROUP BY category HAVING unit_price > AVG(unit_price);`
- [x] A subquery that computes `AVG(unit_price) OVER (PARTITION BY category) AS avg_p`, with `WHERE unit_price > avg_p` in the outer query
- [ ] `SELECT * FROM products ORDER BY AVG(unit_price) OVER (PARTITION BY category);`
> Window functions are computed after WHERE and HAVING, so they cannot be used there. Compute the window in an inner query, then filter its result. The ORDER BY option sorts but filters nothing.
```

```check
A query has `WHERE region = 'South'` and `SUM(revenue) OVER ()` in its SELECT. What does the window sum?
- [ ] Revenue for all regions, because OVER () means every row in the table
- [x] Revenue for South only, because WHERE removes the other rows before windows run
- [ ] Nothing: WHERE and OVER cannot be used together
- [ ] Only the rows that survive the final LIMIT
> `OVER ()` covers every row of the query's result after WHERE, GROUP BY and HAVING, not every row of the table. LIMIT is applied after windows and does not affect them.
```

## Key takeaways

- `function(...) OVER (...)` computes across related rows and keeps every row.
- `OVER ()` is the whole result; `OVER (PARTITION BY x)` restarts per value of `x`.
- Windows run after `WHERE`, `GROUP BY` and `HAVING`, so `SUM(SUM(x)) OVER ()` gives percent-of-total.
- To filter on a window result, compute it in a subquery or CTE first.
