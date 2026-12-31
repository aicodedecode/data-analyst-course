---
title: Views
minutes: 30
job: Analysts publish views such as "order revenue" or "active employees" so every report and dashboard uses one agreed definition instead of copying the logic.
objectives:
  - Create, query, replace and drop a view
  - Explain why a view always shows current data and stores no rows
  - Decide when to use a view, a table built with CREATE TABLE AS, or a materialized view
review: A view is a saved query that you select from like a table; it stores the definition, not the rows, so it always reflects the current data.
---

Three dashboards at Brightcart show three different revenue numbers for October. One forgot to exclude
cancelled orders, one ignored discounts, one counted returns twice. The fix is not a fourth query: it is one
agreed definition of revenue that everybody reads. A **view** is a query saved in the database under a name,
which you then use like a table.

## CREATE VIEW

```sql One row per order with its revenue
CREATE VIEW v_order_revenue AS
SELECT o.order_id,
       o.customer_id,
       date(o.order_date) AS order_day,
       o.channel,
       o.region,
       SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.status <> 'Cancelled'
GROUP BY o.order_id, o.customer_id, date(o.order_date), o.channel, o.region;

SELECT region,
       ROUND(SUM(revenue), 2) AS revenue_2025
FROM v_order_revenue
WHERE order_day >= '2025-01-01' AND order_day < '2026-01-01'
GROUP BY region
ORDER BY revenue_2025 DESC;
```

The second query reads like a query on a simple table. The join, the revenue formula and the cancellation rule
live in one place. If finance decides tomorrow that returned orders must also be excluded, you change the view
once and every report that uses it changes with it.

Document the grain in the view's name or a comment: `v_order_revenue` has **one row per non-cancelled order**.
Anyone summing `revenue` from it knows they cannot also join `order_items` without double counting.

## A view stores the query, not the rows

When you select from a view, the database substitutes the view's query and runs it against the current tables.
Nothing is copied, so a view is always up to date:

```sql A new order appears in the view immediately
CREATE VIEW v_order_revenue AS
SELECT o.order_id, o.order_date,
       SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.status <> 'Cancelled'
GROUP BY o.order_id, o.order_date;

INSERT INTO orders (order_id, customer_id, order_date, status, channel, region)
VALUES (5000, 452, '2026-01-02 11:00:00', 'Processing', 'Online', 'West');
INSERT INTO order_items (order_id, product_id, quantity, unit_price, discount)
VALUES (5000, 28, 2, 2584, 0.10);

SELECT order_id, order_date, ROUND(revenue, 2) AS revenue
FROM v_order_revenue
WHERE order_id = 5000;
```

The view was created before the order existed, yet it returns it. The trade-off: the work runs every time
someone queries the view. A view over a slow query is just as slow.

> [!mistake] Treating a view as a snapshot
> A view is not a saved result. If you need numbers frozen as of month-end (for a board pack, or to compare
> with last month's report), save them in a table with `CREATE TABLE ... AS SELECT` and a date in its name or
> columns. Querying the view next month gives next month's data.

## Why analysts build views

- **One definition**: revenue, active customer and gross margin are defined once and reused.
- **Simpler queries**: report writers select from `v_order_revenue` instead of writing a three-table join.
- **A stable interface**: a BI tool connected to a view keeps working when the underlying tables are
  restructured, as long as the view keeps its columns.
- **Access control**: a view can expose only some columns (no salaries, no phone numbers) or rows (one region),
  and users can be granted access to the view without access to the base tables.

```sql A view that hides personal data
CREATE VIEW v_customer_profile AS
SELECT customer_id,
       city,
       state,
       country,
       segment,
       signup_date,
       email IS NOT NULL AS has_email
FROM customers;

SELECT segment, COUNT(*) AS customers, SUM(has_email) AS with_email
FROM v_customer_profile
GROUP BY segment
ORDER BY segment;
```

Analysts can study segments from this view without ever seeing a name, email address or phone number.

## Views on views

A view can select from another view. That lets you build in layers: a cleaned layer, then a business layer.

```sql Monthly revenue built on top of the order view
CREATE VIEW v_order_revenue AS
SELECT o.order_id, o.order_date,
       SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.status <> 'Cancelled'
GROUP BY o.order_id, o.order_date;

CREATE VIEW v_monthly_revenue AS
SELECT strftime('%Y-%m', order_date) AS month,
       COUNT(*)                      AS orders,
       ROUND(SUM(revenue), 2)        AS revenue
FROM v_order_revenue
GROUP BY strftime('%Y-%m', order_date);

SELECT month, orders, revenue
FROM v_monthly_revenue
WHERE month >= '2025-07'
ORDER BY month;
```

Two or three layers are fine. Ten layers of views on views become hard to debug and can confuse the optimizer,
so when a stack gets deep, flatten it or materialize the middle layer.

## Changing and dropping views

SQLite has no `CREATE OR REPLACE VIEW`. To change a view, drop it and create it again:

```sql Replace a view in SQLite
CREATE VIEW v_active_employees AS
SELECT employee_id, first_name, last_name, department_id
FROM employees
WHERE termination_date IS NULL;

DROP VIEW IF EXISTS v_active_employees;

CREATE VIEW v_active_employees AS
SELECT employee_id, first_name, last_name, department_id, job_title, hire_date
FROM employees
WHERE termination_date IS NULL;

SELECT COUNT(*) AS active_employees, COUNT(job_title) AS with_title
FROM v_active_employees;
```

`DROP VIEW` removes only the definition; the underlying tables and their rows are untouched.

> [!dialect] Replacing views, and ORDER BY inside a view
> PostgreSQL and MySQL support `CREATE OR REPLACE VIEW` (PostgreSQL only lets you add columns at the end, not
> remove or retype them). SQL Server 2016 SP1 and later use `CREATE OR ALTER VIEW`, and `ALTER VIEW` everywhere.
> SQL Server rejects `ORDER BY` in a view unless `TOP` or `OFFSET` is also used, and in every database the order of rows from
> a view is not guaranteed: sort in the query that reads the view.

```tsql
CREATE OR ALTER VIEW dbo.v_active_employees AS
SELECT employee_id, first_name, last_name, department_id, job_title, hire_date
FROM dbo.employees
WHERE termination_date IS NULL;
```

## Materialized views

A **materialized view** stores the result of its query, like a table, and remembers the query so the database
can refresh it. Reading it is fast; the data is as fresh as the last refresh. Dashboards over large fact tables
often read materialized views refreshed nightly.

```postgres
CREATE MATERIALIZED VIEW mv_monthly_revenue AS
SELECT date_trunc('month', o.order_date) AS month,
       SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.status <> 'Cancelled'
GROUP BY 1;

REFRESH MATERIALIZED VIEW mv_monthly_revenue;   -- rerun the query, replace the stored rows
```

| Database | Materialized option |
|---|---|
| PostgreSQL | `CREATE MATERIALIZED VIEW`, refreshed manually with `REFRESH MATERIALIZED VIEW` (`CONCURRENTLY` needs a unique index) |
| SQL Server | indexed views: `WITH SCHEMABINDING` plus a unique clustered index; kept up to date automatically, with strict rules on what the query may contain |
| MySQL, SQLite | none; build a summary table with `CREATE TABLE ... AS` and rebuild it on a schedule |
| Snowflake, BigQuery | `CREATE MATERIALIZED VIEW`, maintained automatically, with limits on the query (Snowflake allows no joins; BigQuery allows only some) |

## Practice

```exercise
title: An active employees view
ordered: true
Create a view `v_active_employees` with `employee_id`, `department_id` and `salary` for employees whose
`termination_date` is NULL. Then, using the view joined to `departments`, return `department_name` and the
number of active employees as `headcount`, one row per department, largest `headcount` first, ties broken by
`department_name`.
--- hint
`CREATE VIEW v_active_employees AS SELECT ... FROM employees WHERE termination_date IS NULL;` then join the view
to `departments` on `department_id` and `GROUP BY department_name`.
--- solution
CREATE VIEW v_active_employees AS
SELECT employee_id, department_id, salary
FROM employees
WHERE termination_date IS NULL;

SELECT d.department_name, COUNT(*) AS headcount
FROM v_active_employees e
JOIN departments d ON d.department_id = e.department_id
GROUP BY d.department_name
ORDER BY headcount DESC, d.department_name;
--- explain
The view holds the definition of "active" so later queries cannot forget the `termination_date IS NULL` rule.
You join a view exactly like a table.
```

```exercise
title: Customer spend view
ordered: true
Create a view `v_customer_spend` with one row per customer who has at least one non-cancelled order:
`customer_id`, `orders` (number of distinct non-cancelled orders) and `revenue` (sum of line revenue). Then
return the top 5 customers from the view: `customer_id`, `orders` and `revenue` rounded to 2 decimals, highest
revenue first.
--- hint
Join `orders` to `order_items`, filter `status <> 'Cancelled'`, `GROUP BY o.customer_id`, and use
`COUNT(DISTINCT o.order_id)` because the join has one row per order line. Round in the final query.
--- solution
CREATE VIEW v_customer_spend AS
SELECT o.customer_id,
       COUNT(DISTINCT o.order_id) AS orders,
       SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.status <> 'Cancelled'
GROUP BY o.customer_id;

SELECT customer_id, orders, ROUND(revenue, 2) AS revenue
FROM v_customer_spend
ORDER BY revenue DESC, customer_id
LIMIT 5;
--- explain
Rounding in the reading query rather than the view keeps full precision for anyone who sums the view later.
`COUNT(DISTINCT ...)` avoids counting an order once per line.
```

```exercise
title: Best months from a layered view
ordered: true
Create a view `v_order_revenue` (one row per non-cancelled order: `order_id`, `order_date`, `revenue`), then a
second view `v_monthly_revenue` on top of it with `month` (`strftime('%Y-%m', order_date)`) and `revenue` (sum).
Using `v_monthly_revenue`, return the three months of **2025** with the highest revenue: `month` and `revenue`
rounded to 2 decimals, highest first.
--- hint
The second view selects from the first and groups by the month expression. Filter with
`WHERE month >= '2025-01' AND month <= '2025-12'` (month is text like `'2025-10'`).
--- solution
CREATE VIEW v_order_revenue AS
SELECT o.order_id, o.order_date,
       SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.status <> 'Cancelled'
GROUP BY o.order_id, o.order_date;

CREATE VIEW v_monthly_revenue AS
SELECT strftime('%Y-%m', order_date) AS month,
       SUM(revenue) AS revenue
FROM v_order_revenue
GROUP BY strftime('%Y-%m', order_date);

SELECT month, ROUND(revenue, 2) AS revenue
FROM v_monthly_revenue
WHERE month >= '2025-01' AND month <= '2025-12'
ORDER BY revenue DESC, month
LIMIT 3;
--- explain
Each view does one job: the first defines order revenue, the second rolls it up by month. The final query only
filters and ranks.
```

## Check your understanding

```check
You create `v_order_revenue` on Monday. On Tuesday 50 new orders are inserted. What does the view return on Wednesday?
- [ ] Only Monday's orders, because the view stored them when it was created
- [x] All orders including Tuesday's, because the view reruns its query each time
- [ ] An error until you run REFRESH VIEW
- [ ] Tuesday's orders only
> A regular view stores only the query. Materialized views, not regular views, need a refresh.
```

```check
Finance wants October's revenue figures frozen exactly as reported at month-end. What should you build?
- [ ] A view, so the numbers stay current
- [x] A table created with CREATE TABLE ... AS SELECT at month-end
- [ ] A view with ORDER BY
- [ ] Nothing; rerun the query next year
> A view would change as late orders, returns and corrections arrive. A table created at month-end keeps the
> numbers exactly as they were.
```

```check
Which is a good reason to give the BI team a view instead of access to the base tables?
- [ ] Views always run faster than the same query
- [ ] Views store a copy of the data, so the base tables are protected from load
- [x] Views can expose only the columns and rows the team should see, with agreed definitions built in
- [ ] Views let users update data without constraints
> A plain view runs its query each time, so it is not automatically faster and stores no copy. Its value is one
> agreed definition and control over what is exposed.
```

## Key takeaways

- `CREATE VIEW name AS SELECT ...` saves a query you can select from like a table.
- A view stores no rows: it always shows current data and costs the same as its query.
- Use views for one shared definition, simpler queries, a stable BI interface and column-level privacy.
- For frozen numbers use a table; for fast reads of heavy queries use a materialized view or a summary table.
