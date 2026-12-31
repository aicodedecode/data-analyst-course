---
title: Common table expressions (WITH)
minutes: 35
job: Most production analytics SQL, from dbt models to dashboard queries, is written as a chain of named CTEs, because each step can be read, checked and reused on its own.
objectives:
  - Write a query with one or more named CTEs using WITH
  - Chain CTEs so that each step builds on the previous one
  - Reuse one CTE several times in the same query
  - Explain how CTE materialization differs between SQLite, PostgreSQL, SQL Server and MySQL
review: A CTE (WITH name AS (...)) names a subquery at the top of a statement; chain CTEs to build a result step by step, and check each step on its own before adding the next.
---

The head of growth asks for a summary: "For each customer segment, how many customers bought, how many orders did
they place on average, and what is their average lifetime revenue?" That needs three steps: order totals, then
customer totals, then segment averages. As nested derived tables, it becomes a query you read from the inside out,
three levels deep. A **common table expression** (CTE) lets you write the same steps top to bottom, each with a name.

## The WITH clause

A CTE is a named subquery defined **before** the main query with `WITH name AS ( ... )`. The main query then uses
the name like a table.

```sql Average order value with a CTE
WITH order_totals AS (
  SELECT o.order_id,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS order_value
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
  GROUP BY o.order_id
)
SELECT COUNT(*) AS orders,
       ROUND(AVG(order_value), 2) AS avg_order_value
FROM order_totals;
```

This is the derived-table query from [Subqueries in FROM and IN](02-subqueries-in-from-and-in.html), with the
inner query lifted to the top and given a name. The result is identical: 2,746 orders, average 6,382.76. The
difference is readability: you read the steps in the order they happen.

A CTE exists only for the single statement it belongs to. After the final `SELECT`, `order_totals` is gone; it is
not saved in the database like a table or a view.

## Chaining CTEs

Separate several CTEs with commas, writing `WITH` only once. Each CTE can use the ones defined above it.

```sql Segment summary in three named steps
WITH order_totals AS (          -- step 1: one row per order
  SELECT o.order_id,
         o.customer_id,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS order_value
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
  GROUP BY o.order_id, o.customer_id
),
customer_totals AS (            -- step 2: one row per customer
  SELECT customer_id,
         COUNT(*)         AS orders,
         SUM(order_value) AS revenue
  FROM order_totals
  GROUP BY customer_id
)
SELECT c.segment,                -- step 3: one row per segment
       COUNT(*)                    AS customers,
       ROUND(AVG(ct.orders), 2)    AS avg_orders,
       ROUND(AVG(ct.revenue), 2)   AS avg_revenue
FROM customer_totals ct
JOIN customers c ON c.customer_id = ct.customer_id
GROUP BY c.segment
ORDER BY avg_revenue DESC;
```

Each step has one clear grain, written in its comment. Consumer customers average 35,588.90 in lifetime revenue
across 5.58 orders. Because the joins happen at the right grain, there is no fan-out to worry about.

> [!tip] Build and check one step at a time
> Write the first CTE, then end the query with `SELECT * FROM order_totals LIMIT 10` and check it: right grain,
> plausible values, expected row count. Then add the next CTE and point the final `SELECT` at it. When a number looks
> wrong later, you can inspect any step the same way.

## Reusing a CTE

A CTE can be referenced several times, which avoids copying the same subquery. Here the monthly revenue for 2025 is
compared with the average month, computed from the same CTE:

```sql 2025 months against the average month
WITH monthly AS (
  SELECT strftime('%Y-%m', o.order_date) AS month,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-01-01'
    AND o.order_date <  '2026-01-01'
  GROUP BY month
)
SELECT month,
       ROUND(revenue, 2) AS revenue,
       ROUND(revenue - (SELECT AVG(revenue) FROM monthly), 2) AS vs_avg_month
FROM monthly
ORDER BY month;
```

12 rows. Only October, November and December beat the average month, the festive-season peak. With derived tables,
you would have to write the monthly aggregation twice and keep both copies identical.

## Naming columns in the CTE header

You can list the column names after the CTE name. This is handy when the inner query's expressions are long, and it
is required in recursive CTEs in some databases:

```sql Column names in the CTE header
WITH store_orders (store_id, orders_2025) AS (
  SELECT store_id, COUNT(*)
  FROM orders
  WHERE store_id IS NOT NULL
    AND status <> 'Cancelled'
    AND order_date >= '2025-01-01'
    AND order_date <  '2026-01-01'
  GROUP BY store_id
)
SELECT s.store_name, so.orders_2025
FROM store_orders so
JOIN stores s ON s.store_id = so.store_id
ORDER BY so.orders_2025 DESC;
```

> [!mistake] Ending the statement after the CTE
> A semicolon after the closing parenthesis (`WITH t AS (...);`) ends the statement before the main query, which
> is a syntax error. The same goes for running the CTE in one statement and the `SELECT` in the next: the CTE is
> already gone. The `WITH` block and the query that uses it are one statement.

## CTE, derived table, view or temp table?

| Tool | Lives for | Use it when |
|---|---|---|
| Derived table | one place in one query | a small, one-off step |
| CTE | one statement | several steps, or a step used more than once |
| View | until dropped | many queries and people need the same logic ([Views](../12-ddl-dml/05-views.html)) |
| Temporary table | the session | a costly intermediate result reused across several statements |

Most analytics teams write everything as CTEs for readability, and promote a CTE to a view or a dbt model when other
queries need it.

## Is a CTE computed once?

Not necessarily. A database can either **inline** a CTE (substitute its text wherever it is referenced, like a
derived table, and optimize the whole query together) or **materialize** it (compute it once into a temporary result
and read that). Inlining lets filters from the outer query reach inside the CTE; materializing avoids recomputing a
CTE that is referenced several times.

SQLite (3.35 and later) and PostgreSQL (12 and later) let you choose:

```sql Asking SQLite to materialize a CTE
WITH monthly AS MATERIALIZED (
  SELECT strftime('%Y-%m', order_date) AS month, COUNT(*) AS orders
  FROM orders
  WHERE status <> 'Cancelled'
  GROUP BY month
)
SELECT month, orders
FROM monthly
WHERE orders > (SELECT AVG(orders) FROM monthly)
ORDER BY month;
```

`AS NOT MATERIALIZED` asks for inlining instead. Without either keyword, the database decides.

> [!dialect] Materialization differs by database
> **PostgreSQL 12+** inlines a CTE that is referenced once and has no side effects, and materializes one referenced
> two or more times; `MATERIALIZED` / `NOT MATERIALIZED` override this. Before version 12, every CTE was
> materialized, which made CTEs an "optimization fence" and is why older advice says CTEs are slow. **SQL Server**
> has no materialize option: each reference is expanded into the plan, so a CTE used three times may be computed three times; use a
> temp table (`#name`) to compute once. **MySQL 8** decides automatically between merging and materializing and has
> no `MATERIALIZED` keyword. **SQLite** materializes a CTE that is used more than once unless you say otherwise.
> All of them return the same **result**; only the speed differs.

```tsql
-- SQL Server: the statement before WITH must end with a semicolon
SELECT 1 AS warm_up;
WITH order_totals AS (
  SELECT order_id, SUM(quantity * unit_price * (1 - discount)) AS order_value
  FROM order_items
  GROUP BY order_id
)
SELECT AVG(order_value) AS avg_order_value
FROM order_totals;
```

That is why you often see `;WITH` in T-SQL code: the leading semicolon terminates whatever came before.

## Practice

```exercise
title: Busy months of 2025
ordered: true
Using a CTE that counts **non-cancelled** orders per month of **2025** (`month` as text `YYYY-MM`), return `month`
and `orders` for the months whose order count is **greater than the average monthly count** of 2025. Sort by
`month` ascending.
--- hint
`WITH monthly AS (SELECT strftime('%Y-%m', order_date) AS month, COUNT(*) AS orders ... GROUP BY month)`, then
compare `orders` with `(SELECT AVG(orders) FROM monthly)`.
--- starter
WITH monthly AS (
  SELECT strftime('%Y-%m', order_date) AS month, COUNT(*) AS orders
  FROM orders
  WHERE status <> 'Cancelled'
    AND order_date >= '2025-01-01'
    AND order_date <  '2026-01-01'
  GROUP BY month
)
SELECT month, orders
FROM monthly
ORDER BY month
--- solution
WITH monthly AS (
  SELECT strftime('%Y-%m', order_date) AS month, COUNT(*) AS orders
  FROM orders
  WHERE status <> 'Cancelled'
    AND order_date >= '2025-01-01'
    AND order_date <  '2026-01-01'
  GROUP BY month
)
SELECT month, orders
FROM monthly
WHERE orders > (SELECT AVG(orders) FROM monthly)
ORDER BY month;
--- explain
The CTE is used twice: once as the rows to filter and once to compute the benchmark. Only October to December are
above the 2025 average.
```

```exercise
title: High-value customers
ordered: true
Return `customer_id`, `first_name` and `revenue` (lifetime line revenue from **non-cancelled** orders, rounded to 2
decimals) for customers whose revenue is **at least twice** the average lifetime revenue of all customers who have
non-cancelled orders. Sort by `revenue` highest first, then `customer_id`.
--- hint
CTE `customer_revenue` with `customer_id, SUM(...) AS revenue`. Then join to `customers` and filter
`revenue >= 2 * (SELECT AVG(revenue) FROM customer_revenue)`. Round only in the final SELECT.
--- solution
WITH customer_revenue AS (
  SELECT o.customer_id,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
  GROUP BY o.customer_id
)
SELECT c.customer_id,
       c.first_name,
       ROUND(cr.revenue, 2) AS revenue
FROM customer_revenue cr
JOIN customers c ON c.customer_id = cr.customer_id
WHERE cr.revenue >= 2 * (SELECT AVG(revenue) FROM customer_revenue)
ORDER BY cr.revenue DESC, c.customer_id;
--- explain
The benchmark and the rows come from the same CTE, so they are guaranteed to use the same definition of revenue.
```

```exercise
title: Segment summary
ordered: true
For customers with at least one **non-cancelled** order, return per `segment`: `customers` (how many such
customers), `avg_orders` (average non-cancelled orders per customer, rounded to 2 decimals) and `avg_order_value`
(average value of their non-cancelled orders, where an order's value is its summed line revenue, rounded to 2
decimals). One row per segment, sorted by `segment` A to Z.
--- hint
Chain two CTEs: `order_totals` (one row per order with `customer_id` and `order_value`), then `customer_totals`
(one row per customer with order count). Average order value comes from `order_totals`, not from customers.
--- solution
WITH order_totals AS (
  SELECT o.order_id,
         o.customer_id,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS order_value
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
  GROUP BY o.order_id, o.customer_id
),
customer_totals AS (
  SELECT customer_id, COUNT(*) AS orders
  FROM order_totals
  GROUP BY customer_id
),
segment_orders AS (
  SELECT c.segment, AVG(ot.order_value) AS avg_order_value
  FROM order_totals ot
  JOIN customers c ON c.customer_id = ot.customer_id
  GROUP BY c.segment
)
SELECT c.segment,
       COUNT(*) AS customers,
       ROUND(AVG(ct.orders), 2) AS avg_orders,
       ROUND(so.avg_order_value, 2) AS avg_order_value
FROM customer_totals ct
JOIN customers c       ON c.customer_id = ct.customer_id
JOIN segment_orders so ON so.segment    = c.segment
GROUP BY c.segment, so.avg_order_value
ORDER BY c.segment;
--- explain
Average orders per customer is computed at customer grain; average order value at order grain. Mixing them in one
step would weight orders and customers incorrectly, so each gets its own CTE.
```

## Check your understanding

```check
How do you define two CTEs in one statement?
- [ ] `WITH a AS (...) WITH b AS (...) SELECT ...`
- [x] `WITH a AS (...), b AS (...) SELECT ...`
- [ ] `WITH a AS (...); WITH b AS (...); SELECT ...`
- [ ] `WITH (a, b) AS (...) SELECT ...`
> `WITH` appears once, CTEs are separated by commas, and the main query follows the last one. A semicolon would end
> the statement.
```

```check
Which statement about CTEs is true?
- [ ] A CTE is stored in the database and can be queried tomorrow
- [ ] A CTE can only be referenced once
- [x] A CTE can refer to CTEs defined before it in the same WITH clause
- [ ] A CTE always runs faster than the equivalent derived table
> CTEs can be chained and reused within their statement, then disappear. Speed depends on the database's choice to
> inline or materialize, not on the syntax.
```

```check
A SQL Server query references the same expensive CTE three times and is slow. What is the likely reason?
- [ ] SQL Server does not support CTEs
- [x] SQL Server does not materialize CTEs, so each reference may recompute it
- [ ] The CTE needs `AS MATERIALIZED`
- [ ] CTEs cannot contain GROUP BY in SQL Server
> SQL Server inlines every reference. Compute the result once into a temp table if it is reused and costly.
> `MATERIALIZED` is PostgreSQL and SQLite syntax.
```

## Key takeaways

- `WITH name AS (...)` names a step; the main query uses it like a table, and it lasts one statement.
- Chain CTEs with commas, one grain per step, and check each step before adding the next.
- A CTE can be referenced several times, so benchmarks and rows share one definition.
- Inline or materialize is the database's choice; SQLite and PostgreSQL accept `MATERIALIZED` hints, SQL Server always inlines.
