---
title: Concept questions
summary: Forty conceptual SQL questions asked in data analyst interviews, each with the answer a strong candidate gives and a short example on the Brightcart database or in the dialect that matters.
---

These are the questions interviewers use to check that you understand what your queries do, not only that they
run. A strong answer is short: the definition in one or two sentences, the practical consequence, and an example.
Practise saying each answer out loud in under a minute. Runnable examples use SQLite; where PostgreSQL, SQL Server
or MySQL differ, the difference is shown.

## Fundamentals

### In what order does the database logically process a SELECT statement?

`FROM` and `JOIN`s first (build the row set), then `WHERE` (filter rows), `GROUP BY` (form groups), `HAVING` (filter
groups), window functions, `SELECT` (compute output columns), `DISTINCT`, `ORDER BY`, and finally `LIMIT` /
`OFFSET`. This is the logical order, not necessarily the physical plan the optimizer chooses, but it explains most
rules you run into.

For example, you cannot use a SELECT alias in `WHERE`, because WHERE is evaluated before SELECT. You can use it in
`ORDER BY` in every major database, and SQLite and MySQL also allow it in `GROUP BY` and `HAVING` as an extension
(PostgreSQL allows it in `GROUP BY` but not in `HAVING`; SQL Server allows neither).

```sql
SELECT region, COUNT(*) AS orders
FROM orders
WHERE status <> 'Cancelled'      -- rows filtered first
GROUP BY region                  -- then grouped
HAVING COUNT(*) > 100            -- then groups filtered
ORDER BY orders DESC;            -- alias usable here
```

### What is the difference between WHERE and HAVING?

`WHERE` filters individual rows before grouping and cannot contain aggregates. `HAVING` filters groups after
`GROUP BY` and usually contains an aggregate. Put every condition that does not need an aggregate in WHERE: it
removes rows early, so less data is grouped, and the intent is clearer.

```sql
SELECT customer_id, COUNT(*) AS orders_2025
FROM orders
WHERE order_date >= '2025-01-01' AND order_date < '2026-01-01'   -- row filter
GROUP BY customer_id
HAVING COUNT(*) >= 10;                                           -- group filter
```

### What are DDL, DML, DCL and TCL?

They are the four families of SQL statements. DDL (data definition) changes structure: `CREATE`, `ALTER`, `DROP`,
`TRUNCATE`. DML (data manipulation) reads and changes rows: `SELECT`, `INSERT`, `UPDATE`, `DELETE`, `MERGE`. DCL
(data control) manages permissions: `GRANT`, `REVOKE`. TCL (transaction control) groups changes: `BEGIN`,
`COMMIT`, `ROLLBACK`, `SAVEPOINT`.

As an analyst you mostly write DML (`SELECT`), sometimes DDL for temp tables and views. Some classifications put
`SELECT` in its own group (DQL, data query language); mention it if the interviewer uses that term.

### What is the difference between COUNT(*), COUNT(column) and COUNT(DISTINCT column)?

`COUNT(*)` counts rows. `COUNT(column)` counts rows where that column is not NULL. `COUNT(DISTINCT column)` counts
distinct non-NULL values. The difference between the first two is a fast way to count NULLs.

```sql
SELECT COUNT(*)              AS customers,
       COUNT(email)          AS with_email,
       COUNT(DISTINCT city)  AS cities,
       COUNT(state)          AS with_state      -- NULL outside India
FROM customers;
```

### How does a CASE expression work, and what is conditional aggregation?

`CASE WHEN condition THEN value ... ELSE value END` returns the value of the first true condition, or the ELSE
value (NULL if there is no ELSE). Putting CASE inside an aggregate is conditional aggregation: it computes several
filtered metrics in one pass and is the portable way to pivot rows into columns.

```sql
SELECT region,
       COUNT(*) AS orders,
       SUM(CASE WHEN status = 'Cancelled' THEN 1 ELSE 0 END) AS cancelled,
       ROUND(100.0 * SUM(CASE WHEN status = 'Cancelled' THEN 1 ELSE 0 END) / COUNT(*), 2) AS cancel_pct
FROM orders
GROUP BY region
ORDER BY cancel_pct DESC;
```

PostgreSQL and SQLite also support `COUNT(*) FILTER (WHERE status = 'Cancelled')`, which reads more cleanly but is
not available in SQL Server or MySQL.

## Joins

### How do INNER, LEFT, RIGHT and FULL OUTER JOIN differ?

An `INNER JOIN` returns only pairs of rows that match the join condition. A `LEFT JOIN` returns every row from the
left table, with matching right-table columns or NULLs when there is no match. `RIGHT JOIN` is the mirror image
(rarely used; swap the tables and use LEFT). `FULL OUTER JOIN` returns every row from both sides, matched where
possible and NULL-padded otherwise. MySQL has no FULL OUTER JOIN; you emulate it with a LEFT JOIN `UNION` a RIGHT
JOIN.

```sql Customers with their order counts, including those with none
SELECT c.customer_id, c.first_name, COUNT(o.order_id) AS orders
FROM customers AS c
LEFT JOIN orders AS o ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.first_name
ORDER BY orders
LIMIT 10;
```

`COUNT(o.order_id)` returns 0 for customers without orders; `COUNT(*)` would return 1, because the NULL-padded row
still counts.

### Why does a condition in the WHERE clause turn a LEFT JOIN into an inner join?

A LEFT JOIN keeps unmatched left rows by filling the right side with NULLs. A WHERE condition on a right-table
column, such as `o.status = 'Delivered'`, is then unknown for those NULL rows, so WHERE removes them, and you are
left with only matches. To filter the right table while keeping all left rows, put the condition in the `ON`
clause.

```sql
-- Keeps every customer; counts only their delivered orders
SELECT c.customer_id, COUNT(o.order_id) AS delivered_orders
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
 AND o.status = 'Delivered'
GROUP BY c.customer_id
ORDER BY delivered_orders
LIMIT 5;
```

The exception is a deliberate `WHERE o.order_id IS NULL`, which is how you find left rows with no match (an
anti-join).

### What is a self join, and when do you use one?

A self join joins a table to itself under two aliases, so one row can be compared with another row of the same
table. Typical uses are hierarchies (employee and manager), referrals (customer and referrer), and comparing rows of
the same entity (two orders of one customer).

```sql
SELECT e.first_name AS employee, m.first_name AS manager, e.job_title
FROM employees AS e
LEFT JOIN employees AS m ON m.employee_id = e.manager_id
LIMIT 10;
```

The LEFT JOIN keeps the CEO, whose `manager_id` is NULL.

### What is a CROSS JOIN, and when is it useful?

A `CROSS JOIN` returns every combination of rows from two tables (the Cartesian product): 10 stores times 12
months gives 120 rows. It is useful for building a complete grid, such as every store for every month, which you
then LEFT JOIN to the facts so that months with no sales show 0 instead of disappearing. An accidental cross join
(a missing join condition) is a classic cause of exploding row counts.

```sql
WITH months AS (
  SELECT DISTINCT strftime('%Y-%m', order_date) AS month
  FROM orders WHERE order_date >= '2025-01-01'
)
SELECT s.store_name, m.month
FROM stores AS s
CROSS JOIN months AS m
ORDER BY s.store_name, m.month
LIMIT 12;
```

### What is join fan-out, and how do you avoid double counting?

Fan-out happens when you join a table to another at a finer grain: each order joins to several order lines, so any
order-level value (a shipping fee, an order count via `COUNT(*)`) is repeated once per line and gets inflated when
summed. The fix is to aggregate each table to the grain you need before joining, or to count distinct keys.

```sql
SELECT COUNT(*)                   AS joined_rows,      -- order lines, not orders
       COUNT(DISTINCT o.order_id) AS orders
FROM orders AS o
JOIN order_items AS oi ON oi.order_id = o.order_id;
```

Always know the grain of every table ("one row per order line") and check row counts after each join.

### When would you use EXISTS, IN or a JOIN to filter by another table?

All three can express "customers who have an order". `IN (subquery)` and `EXISTS` are semi-joins: they return each
outer row at most once, however many matches there are. A plain JOIN returns one row per match, so it can duplicate
outer rows unless you add DISTINCT. Modern optimizers usually plan IN and EXISTS the same way.

The real difference is with negation: `NOT IN` returns no rows if the subquery produces any NULL, while `NOT EXISTS`
behaves as expected. Prefer `NOT EXISTS` (or `LEFT JOIN ... IS NULL`) for anti-joins.

```sql
SELECT COUNT(*) AS customers_with_orders
FROM customers AS c
WHERE EXISTS (SELECT 1 FROM orders AS o WHERE o.customer_id = c.customer_id);
```

## NULLs

### How do NULLs behave in comparisons, arithmetic and aggregates?

NULL means unknown or missing. Any comparison with NULL (`=`, `<>`, `<`) yields UNKNOWN, not TRUE or FALSE, and
WHERE keeps only TRUE rows, so `WHERE email = NULL` returns nothing; use `IS NULL` / `IS NOT NULL`. Arithmetic or
concatenation with NULL yields NULL. Aggregates such as `SUM`, `AVG`, `MIN`, `MAX` and `COUNT(col)` ignore NULLs,
so `AVG(performance_rating)` is the average of rated employees only.

```sql
SELECT COUNT(*) AS employees,
       COUNT(performance_rating) AS rated,
       ROUND(AVG(performance_rating), 2) AS avg_of_rated,
       ROUND(AVG(COALESCE(performance_rating, 0)), 2) AS avg_treating_null_as_0
FROM employees;
```

The last two columns differ, which is why you should decide deliberately whether a NULL means "unknown" or "zero".

### Why is NOT IN dangerous when the subquery can return NULL?

`x NOT IN (1, 2, NULL)` means `x <> 1 AND x <> 2 AND x <> NULL`. The last comparison is UNKNOWN, so the whole
condition can never be TRUE, and the query returns zero rows without any error. `NOT EXISTS` does not have this
problem because it only checks whether a matching row exists.

```sql
-- Returns 0: one referred_by value in the list is NULL
SELECT COUNT(*) AS never_referred_anyone
FROM customers
WHERE customer_id NOT IN (SELECT referred_by FROM customers);
```

```sql
-- Correct
SELECT COUNT(*) AS never_referred_anyone
FROM customers AS c
WHERE NOT EXISTS (SELECT 1 FROM customers AS r WHERE r.referred_by = c.customer_id);
```

### What do COALESCE and NULLIF do?

`COALESCE(a, b, c)` returns the first non-NULL argument; use it to label or default missing values. `NULLIF(a, b)`
returns NULL when `a = b`, otherwise `a`; its classic use is avoiding division by zero, because dividing by NULL
gives NULL instead of an error (PostgreSQL and SQL Server raise an error on division by zero).

```sql
SELECT COALESCE(state, 'Outside India') AS state_label,
       COUNT(*) AS customers
FROM customers
GROUP BY COALESCE(state, 'Outside India')
ORDER BY customers DESC
LIMIT 5;
```

```postgres
SELECT revenue / NULLIF(orders, 0) AS avg_order_value FROM daily_summary;
```

SQL Server also has `ISNULL(a, b)` and MySQL `IFNULL(a, b)`, two-argument versions of COALESCE.

### How do NULLs behave in GROUP BY, ORDER BY and DISTINCT?

For grouping and DISTINCT, NULLs are treated as equal to each other: all NULLs form one group. For sorting, the
position differs by dialect: SQLite, MySQL and SQL Server sort NULLs first in ascending order; PostgreSQL and
Oracle sort them last. PostgreSQL, Oracle and SQLite (3.30+) support `NULLS FIRST` / `NULLS LAST` to make it
explicit; in SQL Server and MySQL you sort on a CASE expression.

```sql
SELECT brand, COUNT(*) AS products
FROM products
GROUP BY brand
ORDER BY brand NULLS LAST;
```

## Keys and design

### What is the difference between a primary key, a unique key and a foreign key?

A primary key uniquely identifies each row and cannot be NULL; a table has at most one. A unique constraint also
enforces uniqueness, but a table can have several, and most databases allow NULLs in it (SQL Server allows only
one NULL in a unique column; PostgreSQL, MySQL and SQLite allow many). A foreign key requires each value to exist
as a key in the referenced table, which protects referential integrity: `orders.customer_id` must point at a real
customer.

```sql
SELECT name, sql FROM sqlite_master WHERE name IN ('orders', 'salary_history');
```

`salary_history` has a composite primary key `(employee_id, effective_date)`: one salary per employee per date.

### What is the difference between a natural key and a surrogate key?

A natural key comes from the business (an email, a GST number, a product SKU). A surrogate key is a meaningless
generated id (`customer_id`). Surrogate keys are stable, compact and never change when business facts change (a
customer can change their email), so warehouses use them for joins, while keeping the natural key as a unique
attribute for lookups and deduplication.

### What constraints can a table have, and why should an analyst care?

`NOT NULL`, `UNIQUE`, `PRIMARY KEY`, `FOREIGN KEY`, `CHECK` and `DEFAULT`. Constraints are the guarantees you can
rely on when writing queries: if `order_items.quantity` has `CHECK (quantity > 0)`, you do not need to defend
against negative quantities. When a source has no constraints (raw exports, logs), you must test those assumptions
yourself before trusting a result.

```sql error
-- Fails: the CHECK constraint rejects a zero quantity
INSERT INTO order_items (order_item_id, order_id, product_id, quantity, unit_price, discount)
VALUES (999999, 1, 1, 0, 100, 0);
```

### What is normalization, and what are 1NF, 2NF and 3NF?

Normalization organizes tables so each fact is stored once, which prevents update anomalies (changing a price in
one row but not another). First normal form (1NF): each column holds a single atomic value, with no repeating groups
or comma-separated lists. Second normal form (2NF): 1NF, and every non-key column depends on the whole primary key,
not part of a composite key. Third normal form (3NF): 2NF, and non-key columns depend only on the key, not on other
non-key columns.

Brightcart's design is normalized: `department_name` lives in `departments`, not repeated on every employee row,
and `order_items` holds lines separately from `orders`. Storing `customer_city` on `orders` would violate 3NF,
because city depends on the customer, not the order.

### When would you denormalize?

In analytics. Reporting tables and data warehouses deliberately repeat attributes (for example, `region` on each
order, or a wide sales table with product and customer attributes) to avoid joins, make queries simpler and scan
faster. The cost is redundancy and the need for a pipeline that keeps copies in sync. OLTP systems stay normalized
for safe writes; OLAP models denormalize for fast reads. Brightcart's `orders.region` is a small example: it copies
the customer's region at order time.

## Indexes and performance

### What is an index, and what does it cost?

An index is a separate sorted structure (usually a B-tree) on one or more columns that lets the database find rows
without scanning the whole table, like a book's index. It speeds up filters, joins and sorts on the indexed columns.
The costs: extra storage, and slower `INSERT`, `UPDATE` and `DELETE`, because every index must be maintained.
Indexes help most on selective filters (few matching rows); for a query that reads most of a table, a full scan can
be faster.

```sql
-- The course database already has an index on orders(customer_id)
EXPLAIN QUERY PLAN
SELECT * FROM orders WHERE customer_id = 126;
```

The plan shows `SEARCH orders USING INDEX idx_orders_customer (customer_id=?)` instead of `SCAN orders`. Creating
one is a single statement: `CREATE INDEX idx_orders_customer ON orders (customer_id);`.

### What is the difference between a clustered and a non-clustered index?

A clustered index defines the physical order in which the table's rows are stored, so a table can have only one (in
SQL Server, the primary key is clustered by default; MySQL InnoDB always clusters on the primary key). A non-clustered
index is a separate structure holding the key columns plus a pointer to the row, and a table can have many. A
covering index includes every column a query needs, so the database never visits the table. PostgreSQL has no
maintained clustered index: tables are heaps, and `CLUSTER` reorders them only once.

### What makes a predicate sargable, and why does it matter?

A sargable (search-argument-able) predicate lets the database use an index: the indexed column appears on its own on
one side of the comparison. Wrapping the column in a function or calculation usually prevents index use, because
the index is sorted by the raw values.

```sql
-- web_events has an index on event_time
EXPLAIN QUERY PLAN
SELECT COUNT(*) FROM web_events WHERE strftime('%Y-%m', event_time) = '2025-10';   -- scan
```

```sql
EXPLAIN QUERY PLAN
SELECT COUNT(*) FROM web_events
WHERE event_time >= '2025-10-01' AND event_time < '2025-11-01';                   -- index range search
```

The first plan reads `SCAN ... USING COVERING INDEX`: every index entry is visited and the function evaluated on
each. The second reads `SEARCH ... (event_time>? AND event_time<?)`: the database jumps straight to the range.

Other non-sargable patterns: `LIKE '%term'` (leading wildcard), `salary * 1.1 > 100000`, and implicit type
conversions. For a composite index on `(a, b)`, filters on `a` alone can use it, filters on `b` alone usually cannot
(the leftmost-prefix rule).

### How do you approach optimizing a slow query?

Start with the plan, not guesses: `EXPLAIN` (SQLite `EXPLAIN QUERY PLAN`, PostgreSQL `EXPLAIN ANALYZE`, SQL Server
the actual execution plan). Look for full scans of large tables, row estimates far from reality, and huge
intermediate results. Then, in rough order of payoff: filter early and select only needed columns, make predicates
sargable, aggregate before joining (avoid fan-out), replace correlated subqueries that run per row with joins or
window functions, add or fix indexes on filter and join columns, and for warehouses, use partition and cluster keys
so less data is scanned.

Always confirm the rewritten query returns the same result as the original, then measure. A faster wrong query is
not an optimization.

## Transactions

### What is a transaction, and what does ACID mean?

A transaction is a group of statements that succeed or fail as one unit. ACID describes its guarantees: Atomicity
(all changes apply or none do), Consistency (constraints hold before and after), Isolation (concurrent transactions
do not see each other's partial work, to the degree the isolation level promises) and Durability (once committed,
changes survive a crash).

```sql
BEGIN;
UPDATE products SET unit_price = unit_price * 1.10 WHERE category = 'Books';
ROLLBACK;                                   -- undo: nothing was changed
SELECT product_name, unit_price FROM products WHERE category = 'Books' LIMIT 3;
```

The prices shown are the originals, because the transaction was rolled back.

### What are isolation levels, and which anomalies do they prevent?

Isolation levels trade consistency for concurrency. The SQL standard defines four: READ UNCOMMITTED (allows dirty
reads, seeing another transaction's uncommitted changes), READ COMMITTED (no dirty reads, but re-reading a row can
return a different value: a non-repeatable read), REPEATABLE READ (rows you read stay the same, but new matching
rows can appear: phantoms) and SERIALIZABLE (results as if transactions ran one after another).

Defaults differ: PostgreSQL, SQL Server and Oracle use READ COMMITTED; MySQL InnoDB uses REPEATABLE READ. For an
analyst this explains why a long report run during heavy writes can see slightly inconsistent numbers, and why
snapshot reads on a replica or warehouse are preferred for reporting.

### What is the difference between DELETE, TRUNCATE and DROP?

`DELETE` is DML: it removes the rows that match an optional WHERE, one by one, fires row triggers and can be rolled
back. `TRUNCATE` is DDL: it removes all rows at once, much faster, usually resets identity counters and cannot take a
WHERE. `DROP` removes the table itself, structure and data. TRUNCATE can be rolled back inside a transaction in
PostgreSQL and SQL Server, but in MySQL and Oracle it commits implicitly. SQLite has no TRUNCATE; `DELETE FROM t`
without WHERE is optimized to do the same.

```sql
DELETE FROM returns WHERE reason = 'Changed mind';
SELECT reason, COUNT(*) AS returns_left FROM returns GROUP BY reason;
```

```tsql
TRUNCATE TABLE staging_orders;   -- all rows, fast, no WHERE
DROP TABLE staging_orders;       -- table gone
```

## Views, CTEs and temporary tables

### What is a view, and how does it differ from a materialized view?

A view is a saved query with a name. It stores no data: every time you select from it, the query runs against the
current tables. Views simplify repeated logic (one definition of "revenue") and can restrict which columns users
see. A materialized view stores the query's result physically, so reading it is fast, but it is only as fresh as its
last refresh (`REFRESH MATERIALIZED VIEW` in PostgreSQL; SQL Server's equivalent is an indexed view, kept updated
automatically). SQLite and MySQL have no materialized views; you build a summary table instead.

```sql
CREATE VIEW sales_lines AS
SELECT o.order_id, o.order_date, o.region,
       oi.quantity * oi.unit_price * (1 - oi.discount) AS line_revenue
FROM orders AS o
JOIN order_items AS oi ON oi.order_id = o.order_id
WHERE o.status <> 'Cancelled';

SELECT region, ROUND(SUM(line_revenue), 2) AS revenue
FROM sales_lines
GROUP BY region
ORDER BY revenue DESC;
```

### When would you use a CTE, a subquery or a temporary table?

A CTE (`WITH name AS (...)`) names a step so a multi-step query reads top to bottom, and it can be referenced
several times in the same statement; recursive CTEs walk hierarchies. A subquery is fine for a small, single-use
piece, such as a scalar comparison in WHERE. A temporary table physically stores an intermediate result for the
session, so it can be indexed, inspected and reused across several statements, which helps for very large or
repeatedly used intermediate results.

Performance depends on the engine: PostgreSQL 12+ inlines a CTE that is referenced once unless you write
`MATERIALIZED`; SQL Server always inlines CTEs, so a CTE referenced twice may run twice. When a step is expensive and reused, a temp table is the
predictable choice.

```sql
WITH customer_revenue AS (
  SELECT o.customer_id, SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders AS o
  JOIN order_items AS oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
  GROUP BY o.customer_id
)
SELECT COUNT(*) AS customers,
       ROUND(AVG(revenue), 2) AS avg_revenue,
       SUM(CASE WHEN revenue > (SELECT AVG(revenue) FROM customer_revenue) THEN 1 ELSE 0 END) AS above_avg
FROM customer_revenue;
```

### What is the difference between a correlated and a non-correlated subquery?

A non-correlated subquery runs independently of the outer query, logically once (for example, the company average
salary). A correlated subquery references a column of the outer row, so logically it runs once per outer row (for
example, the average salary of that row's department). Correlated subqueries are expressive but can be slow on large
tables; window functions or a join to a pre-aggregated CTE often do the same work in one pass.

```sql
SELECT e.employee_id, e.department_id, e.salary
FROM employees AS e
WHERE e.termination_date IS NULL
  AND e.salary > (SELECT AVG(e2.salary)
                  FROM employees AS e2
                  WHERE e2.department_id = e.department_id
                    AND e2.termination_date IS NULL)
LIMIT 10;
```

### What is a recursive CTE?

A CTE that refers to itself. It has an anchor member (the starting rows) and a recursive member joined to the rows
produced so far, combined with `UNION ALL`; recursion stops when the recursive member returns no new rows. Uses:
org charts, category trees, bill of materials, and generating series of dates or numbers. SQL Server writes it
without the `RECURSIVE` keyword.

```sql
WITH RECURSIVE chain(employee_id, first_name, manager_id, level) AS (
  SELECT employee_id, first_name, manager_id, 0
  FROM employees WHERE employee_id = 120
  UNION ALL
  SELECT m.employee_id, m.first_name, m.manager_id, c.level + 1
  FROM employees AS m
  JOIN chain AS c ON m.employee_id = c.manager_id
)
SELECT * FROM chain;
```

This walks from employee 120 up to the CEO.

## Set operations

### What is the difference between UNION and UNION ALL?

Both stack the results of two queries with the same number of compatible columns. `UNION` removes duplicate rows
from the combined result, which requires a sort or hash step; `UNION ALL` keeps every row and is faster. Use UNION
ALL unless you specifically need deduplication, and remember that UNION can silently remove legitimate repeated rows
(two identical transactions). Column names come from the first query.

```sql
SELECT (SELECT COUNT(*) FROM (SELECT city FROM customers
                              UNION ALL
                              SELECT location FROM employees)) AS union_all_rows,
       (SELECT COUNT(*) FROM (SELECT city FROM customers
                              UNION
                              SELECT location FROM employees)) AS union_rows;
```

`UNION ALL` returns all 820 rows (600 customers plus 220 employees); `UNION` returns only the distinct city names.

`INTERSECT` returns rows present in both results and `EXCEPT` rows in the first but not the second (`MINUS` in
Oracle); MySQL supports both only from 8.0.31.

## Window functions

### What is a window function, and how does it differ from GROUP BY?

A window function computes a value across a set of rows related to the current row (the window) without collapsing
them: every input row stays in the output. GROUP BY collapses each group to one row. The window is defined by
`OVER (PARTITION BY ... ORDER BY ... frame)`. Window functions run after WHERE, GROUP BY and HAVING, so you cannot
filter on them in the same query's WHERE; wrap the query in a CTE.

```sql
SELECT employee_id, department_id, salary,
       ROUND(AVG(salary) OVER (PARTITION BY department_id), 0) AS dept_avg,
       ROUND(salary - AVG(salary) OVER (PARTITION BY department_id), 0) AS diff_from_avg
FROM employees
WHERE termination_date IS NULL
LIMIT 10;
```

### What is the difference between ROW_NUMBER, RANK and DENSE_RANK?

All three number rows in window order. On ties, `ROW_NUMBER` gives distinct numbers in an arbitrary order (1, 2, 3),
`RANK` gives tied rows the same number and leaves a gap (1, 1, 3), and `DENSE_RANK` gives the same number without a
gap (1, 1, 2). Use ROW_NUMBER to pick exactly one row per group (with a tie-breaker in ORDER BY), DENSE_RANK for
"the top N distinct values", RANK for competition-style rankings.

```sql
SELECT salary,
       ROW_NUMBER() OVER (ORDER BY salary DESC) AS row_num,
       RANK()       OVER (ORDER BY salary DESC) AS rnk,
       DENSE_RANK() OVER (ORDER BY salary DESC) AS dense_rnk
FROM employees
WHERE salary IN (1049000, 1102000)
ORDER BY salary DESC;
```

### What do LAG and LEAD do?

`LAG(col, n, default)` returns the value from n rows before the current row in the window order; `LEAD` returns the
value n rows after. They replace self joins for comparing a row with its neighbor: month-over-month change, time
since the previous order, the next event in a funnel.

```sql
SELECT order_id, order_date,
       LAG(order_date) OVER (ORDER BY order_date, order_id) AS previous_order,
       ROUND(julianday(order_date)
             - julianday(LAG(order_date) OVER (ORDER BY order_date, order_id)), 2) AS days_since_previous
FROM orders
WHERE customer_id = 126
ORDER BY order_date
LIMIT 5;
```

### What is a window frame, and why does LAST_VALUE often give the wrong answer?

The frame decides which rows within the partition an aggregate window function sees. `ROWS BETWEEN 6 PRECEDING AND
CURRENT ROW` means a fixed number of physical rows; `RANGE` means all rows whose ORDER BY value falls in a range,
so ties are included together. When you write `ORDER BY` without a frame, the default is `RANGE BETWEEN UNBOUNDED
PRECEDING AND CURRENT ROW`: a running total. That default is why `LAST_VALUE(x) OVER (ORDER BY d)` returns the
current row's value rather than the partition's last value. Specify the full frame.

```sql
SELECT login_date,
       LAST_VALUE(login_date) OVER (ORDER BY login_date) AS default_frame,
       LAST_VALUE(login_date) OVER (ORDER BY login_date
         ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) AS full_frame
FROM app_logins
WHERE customer_id = 1
LIMIT 5;
```

## Data modeling and warehousing

### What is the difference between OLTP and OLAP?

OLTP (online transaction processing) systems run the business: many small, concurrent reads and writes of single
rows (place an order, update stock), normalized schemas, row-oriented storage, strict transactions. OLAP (online
analytical processing) systems answer questions: fewer, large read queries that scan and aggregate millions of rows,
denormalized star schemas, columnar storage (Snowflake, BigQuery, Redshift). Analysts query OLAP copies so heavy
reports do not slow down the production database.

### What is a star schema? How does it differ from a snowflake schema?

A star schema has a central fact table of measurable events at a declared grain (one row per order line, with
quantity and revenue) surrounded by dimension tables that describe them (date, product, customer, store). Facts
hold foreign keys and numbers; dimensions hold descriptive attributes used to filter and group. A snowflake schema
normalizes dimensions further (product points to a separate category table), saving space at the cost of more
joins. Star schemas are the default for BI tools such as Power BI because they are simple and fast.

In Brightcart, `order_items` is the natural fact table; `products`, `customers`, `stores` and a date dimension would
be its dimensions.

### What does the grain of a table mean?

The grain is what one row represents: "one row per order", "one row per customer per day", "one row per salary
change". Stating the grain is the first step of any analysis, because it tells you what `COUNT(*)` counts, which
joins are safe, and which metrics can be summed. Mixing grains in one table, or joining tables of different grains
without aggregating, is the root of most double-counting bugs.

```sql
-- Check a claimed grain: one row per customer per day
SELECT customer_id, login_date, COUNT(*) AS n
FROM app_logins
GROUP BY customer_id, login_date
HAVING COUNT(*) > 1;
```

No rows returned means the grain holds.

### What is a slowly changing dimension, and how do type 1 and type 2 differ?

A slowly changing dimension (SCD) is an attribute that changes occasionally, such as a customer's city or an
employee's salary. Type 1 overwrites the old value: simple, but history is lost, so last year's report changes when
it is re-run. Type 2 adds a new row per change with validity dates (`valid_from`, `valid_to`, often an
`is_current` flag), so you can join facts to the value that was true at the time. Brightcart's `salary_history` is
type 2 style; `employees.salary` is type 1.

```sql
-- Salary in effect on 2023-01-01 for employee 2 (an "as of" lookup)
SELECT employee_id, effective_date, salary
FROM salary_history
WHERE employee_id = 2 AND effective_date <= '2023-01-01'
ORDER BY effective_date DESC
LIMIT 1;
```

## Dialects

### What are the most common syntax differences between SQL dialects?

Row limits: `LIMIT 10` (PostgreSQL, MySQL, SQLite), `TOP 10` (SQL Server), `FETCH FIRST 10 ROWS ONLY` (standard,
PostgreSQL, Oracle 12c+; SQL Server needs `ORDER BY ... OFFSET 0 ROWS FETCH NEXT 10 ROWS ONLY`). String concatenation: `||` (PostgreSQL, SQLite, Oracle),
`+` or `CONCAT()` (SQL Server), `CONCAT()` (MySQL). Case-insensitive matching: `LIKE` is case-insensitive in SQLite
(ASCII), MySQL (default collations) and SQL Server (default collations), but case-sensitive in PostgreSQL, which
has `ILIKE`. Identifier quoting: double quotes (standard, PostgreSQL), square brackets (SQL Server), backticks
(MySQL).

```postgres
SELECT first_name || ' ' || last_name AS name FROM customers WHERE city ILIKE 'pune' LIMIT 10;
```

```tsql
SELECT TOP 10 first_name + ' ' + last_name AS name FROM customers WHERE city LIKE 'pune';
```

```mysql
SELECT CONCAT(first_name, ' ', last_name) AS name FROM customers WHERE city LIKE 'pune' LIMIT 10;
```

### How do date functions differ across dialects?

Truncating to a month: `DATE_TRUNC('month', d)` in PostgreSQL and Snowflake, `DATETRUNC(month, d)` in SQL Server
2022+ (older: `DATEFROMPARTS(YEAR(d), MONTH(d), 1)`), `DATE_FORMAT(d, '%Y-%m-01')` in MySQL, and
`date(d, 'start of month')` in SQLite. Differences: `d2 - d1` gives days for dates in PostgreSQL, `DATEDIFF(day, d1,
d2)` in SQL Server, `DATEDIFF(d2, d1)` in MySQL (note the reversed argument order and no unit), and
`julianday(d2) - julianday(d1)` in SQLite. Adding intervals: `d + INTERVAL '7 days'`, `DATEADD(day, 7, d)`,
`DATE_ADD(d, INTERVAL 7 DAY)`, `date(d, '+7 days')`.

```sql
SELECT order_date,
       date(order_date, 'start of month') AS month_start,
       date(order_date, '+7 days') AS plus_7_days,
       ROUND(julianday(ship_date) - julianday(order_date), 1) AS days_to_ship
FROM orders
WHERE ship_date IS NOT NULL
LIMIT 5;
```

```postgres
SELECT DATE_TRUNC('month', order_date) AS month_start,
       order_date + INTERVAL '7 days' AS plus_7_days,
       ship_date - order_date::date AS days_to_ship
FROM orders LIMIT 5;
```

```tsql
SELECT DATETRUNC(month, order_date) AS month_start,
       DATEADD(day, 7, order_date) AS plus_7_days,
       DATEDIFF(day, order_date, ship_date) AS days_to_ship
FROM orders;
```

### Why can 7 / 2 return 3, and how do you avoid it?

When both operands are integers, SQLite, PostgreSQL and SQL Server perform integer division and truncate the result,
so `7 / 2 = 3` and a percentage like `cancelled / total * 100` becomes 0. MySQL and Oracle return a decimal for `/`.
Convert one operand first: multiply by `1.0` or `100.0`, or `CAST(x AS REAL)` (SQLite), `x::numeric` (PostgreSQL),
`CAST(x AS DECIMAL(10, 2))` (SQL Server).

```sql
SELECT 7 / 2 AS integer_division,
       7 * 1.0 / 2 AS decimal_division,
       ROUND(100.0 * 211 / 2957, 2) AS cancel_pct;
```

### How do you remove duplicate rows, and which method do you choose?

`SELECT DISTINCT` removes rows that are identical in every selected column. `GROUP BY` does the same and lets you
aggregate. When duplicates differ in some columns and you must keep one specific row (the latest, the most
complete), use `ROW_NUMBER() OVER (PARTITION BY <business key> ORDER BY <preference>)` and keep row 1: it is the
only method that controls which row survives. To delete duplicates from a table, delete the rows whose number is
above 1, after checking the count with a SELECT.

```sql
WITH ranked AS (
  SELECT lead_id, LOWER(TRIM(email)) AS email,
         ROW_NUMBER() OVER (PARTITION BY LOWER(TRIM(email)) ORDER BY lead_id DESC) AS rn
  FROM raw_leads
  WHERE email IS NOT NULL
)
SELECT COUNT(*) AS leads, SUM(CASE WHEN rn = 1 THEN 1 ELSE 0 END) AS unique_emails
FROM ranked;
```
