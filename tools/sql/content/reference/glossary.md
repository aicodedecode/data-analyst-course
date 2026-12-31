---
title: Glossary
summary: Plain definitions of the SQL, data modeling and analytics terms used in this course, each linked to the lesson that teaches it.
---

Every term used in the course, in alphabetical order, with a short definition and a link to the lesson where it is taught. Definitions describe standard SQL first and name the dialect when behavior differs between SQLite, PostgreSQL, SQL Server and MySQL.

## 1NF (first normal form)

A table is in first normal form when every column holds one atomic value per row and there are no repeating groups, such as `phone1`, `phone2`, `phone3` columns or a comma-separated list in one cell. [Normalization](../course/11-data-modeling/01-normalization.html)

## 2NF (second normal form)

A table in 1NF is in second normal form when every non-key column depends on the whole primary key, not on part of a composite key. In an order-line table keyed by `(order_id, product_id)`, a `product_name` column breaks 2NF because it depends on `product_id` alone. [Normalization](../course/11-data-modeling/01-normalization.html)

## 3NF (third normal form)

A table in 2NF is in third normal form when no non-key column depends on another non-key column (no transitive dependency). Storing `department_name` on every employee row breaks 3NF, because it depends on `department_id`, not on the employee. [Normalization](../course/11-data-modeling/01-normalization.html)

## ABC analysis

A Pareto-style segmentation that sorts items by their share of revenue and labels the top slice A, the middle B and the long tail C, often at 80% and 95% of cumulative revenue. It tells a buyer which few products deserve the most attention. [Pareto and RFM](../course/14-analytics-patterns/06-pareto-and-rfm.html)

## ACID

The four guarantees of a database transaction: Atomicity (all or nothing), Consistency (constraints hold before and after), Isolation (concurrent transactions do not see each other's half-finished work) and Durability (committed changes survive a crash). [Transactions](../course/12-ddl-dml/04-transactions.html)

## Aggregate function

A function that turns many rows into one value, such as `COUNT`, `SUM`, `AVG`, `MIN` and `MAX`. Without `GROUP BY` it returns one row for the whole table; with `GROUP BY` it returns one row per group. [Aggregate functions](../course/04-aggregation/01-aggregate-functions.html)

## Alias

A temporary name for a column or table inside one query, written with `AS`: `quantity * unit_price AS gross_amount` or `FROM orders AS o`. Column aliases name output columns; table aliases shorten references in joins. [Calculated columns and aliases](../course/01-select-basics/02-expressions-and-aliases.html)

## AND

A logical operator that keeps a row only when both conditions are true. `AND` binds more tightly than `OR`, so mix them with parentheses. [AND, OR and NOT](../course/02-filtering/02-and-or-not.html)

## Anti join

A query that returns rows from one table that have no match in another, such as customers who never ordered. Write it with `NOT EXISTS` or with `LEFT JOIN ... WHERE right_key IS NULL`; avoid `NOT IN` when the subquery can return NULL. [Semi joins and anti joins](../course/05-joins/05-semi-and-anti-joins.html)

## Average order value (AOV)

Revenue divided by the number of orders in the same period and scope. Count distinct orders, not order lines, or the denominator is inflated. [Grain](../course/11-data-modeling/04-grain.html)

## AVG

An aggregate that returns the arithmetic mean of the non-NULL values in a column. Rows where the value is NULL are left out of both the sum and the count. [Aggregate functions](../course/04-aggregation/01-aggregate-functions.html)

## BETWEEN

A shorthand for an inclusive range: `x BETWEEN a AND b` means `x >= a AND x <= b`. On columns with a time part, `BETWEEN '2025-01-01' AND '2025-01-31'` misses most of 31 January, so prefer `>= start AND < next_start`. [IN and BETWEEN](../course/02-filtering/03-in-and-between.html)

## BI tool

Software such as Power BI, Tableau or Looker that connects to a database and turns query results into dashboards. Analysts often write the SQL views or queries that feed these tools. [SQL for Power BI](../course/15-sql-in-the-stack/01-sql-for-power-bi.html)

## Bridge table

A table that resolves a many-to-many relationship by holding one row per pair of keys, such as `order_items` linking orders to products. Also called a junction or associative table. [Keys and relationships](../course/11-data-modeling/02-keys-and-relationships.html)

## Cardinality

In data modeling, how many rows on one side of a relationship can match the other side: one-to-one, one-to-many or many-to-many. In query tuning, it also means the number of distinct values in a column or the estimated number of rows a step returns. [Keys and relationships](../course/11-data-modeling/02-keys-and-relationships.html)

## Cartesian product

Every row of one table paired with every row of another, so 10 stores and 12 months give 120 rows. A `CROSS JOIN` produces it on purpose; a missing or wrong join condition produces it by accident. [CROSS JOIN](../course/05-joins/06-cross-joins.html)

## CASE expression

SQL's if-then-else: `CASE WHEN condition THEN value ... ELSE value END` returns the value of the first true branch, or NULL when no branch matches and there is no `ELSE`. It works anywhere an expression is allowed, including inside aggregates. [CASE expressions](../course/03-functions/05-case-expressions.html)

## CAST

Converts a value to another data type: `CAST(deal_value AS REAL)`, `CAST(order_id AS TEXT)`. Type names and failure behavior differ by database; SQL Server's `TRY_CAST` returns NULL instead of an error. [Data types and CAST](../course/03-functions/06-type-casting.html)

## CHECK constraint

A rule a row must satisfy before the database accepts it, such as `CHECK (quantity > 0)`. It blocks bad data at the door instead of cleaning it later. [Constraints](../course/12-ddl-dml/02-constraints.html)

## Churn

The share of customers or subscribers active at the start of a period who are no longer active at its end. Define the denominator (who was at risk) before you count who left. [Retention and churn](../course/10-time-analysis/04-retention-and-churn.html)

## COALESCE

Returns the first non-NULL argument: `COALESCE(email, 'not provided')`. It is standard SQL and works in every major database. [COALESCE and NULLIF](../course/03-functions/04-null-functions.html)

## Cohort

A group of customers who share a starting event in the same period, such as everyone whose first order was in March 2025. Cohort analysis tracks each group over the months that follow. [Cohort analysis](../course/10-time-analysis/03-cohorts.html)

## Column

A named attribute of a table with one data type, such as `order_date` in `orders`. Every row has a value (or NULL) in every column. [Tables, rows and keys](../course/00-start-here/03-relational-databases.html)

## Comment

Text in a query that the database ignores: `--` to the end of the line, or `/* ... */` for a block. Use comments to explain why a filter or join exists, not what each keyword does. [Readable SQL](../course/01-select-basics/06-style-and-comments.html)

## COMMIT

Ends a transaction and makes all its changes permanent and visible to other sessions. [Transactions](../course/12-ddl-dml/04-transactions.html)

## Common table expression (CTE)

A named subquery defined with `WITH name AS (...)` before the main query. CTEs let you build a query in readable steps and refer to each step by name. [CTEs](../course/06-subqueries-ctes/04-ctes.html)

## Composite index

An index on more than one column, such as `(customer_id, order_date)`. It helps queries that filter on the leading column, or on the leading columns together, but usually not on the second column alone. [Indexes](../course/12-ddl-dml/06-indexes.html)

## Composite key

A primary key made of two or more columns, such as `(employee_id, effective_date)` in `salary_history`. Only the combination must be unique. [Keys and relationships](../course/11-data-modeling/02-keys-and-relationships.html)

## Concatenation

Joining strings end to end. SQLite and PostgreSQL use `first_name || ' ' || last_name`; SQL Server uses `+` or `CONCAT` (and `||` from SQL Server 2025); MySQL uses `CONCAT`. With `||`, a NULL input makes the whole result NULL. [String functions](../course/03-functions/01-string-functions.html)

## Conditional aggregation

Putting a condition inside an aggregate to compute several filtered totals in one pass, such as `SUM(CASE WHEN status = 'Cancelled' THEN 1 ELSE 0 END)`. It is how you build one row per group with a column per category. [Conditional aggregation](../course/04-aggregation/04-conditional-aggregation.html)

## Constraint

A rule stored with a table that the database enforces on every insert and update: `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, `NOT NULL`, `CHECK` and `DEFAULT`. [Constraints](../course/12-ddl-dml/02-constraints.html)

## Contribution

The share of a total, or of a change in the total, that one part accounts for. "Electronics drove 60% of this year's revenue growth" is a contribution-to-growth statement. [Share and growth](../course/14-analytics-patterns/05-share-and-growth.html)

## Conversion rate

The share of units at one step that reach a later step, such as sessions with a purchase divided by sessions with a product view. State the unit (visitor, session, order) and the window. [Conversion funnels](../course/10-time-analysis/05-funnels.html)

## Correlated subquery

A subquery that refers to a column of the outer query, so it is logically evaluated once per outer row. Example: products priced above the average of their own category. [Correlated subqueries](../course/06-subqueries-ctes/03-correlated-subqueries.html)

## COUNT

An aggregate that counts rows. `COUNT(*)` counts every row; `COUNT(column)` counts rows where that column is not NULL; `COUNT(DISTINCT column)` counts unique non-NULL values. [Aggregate functions](../course/04-aggregation/01-aggregate-functions.html)

## Covering index

An index that contains every column a query needs, so the database can answer from the index without reading the table rows. [Efficient query patterns](../course/13-performance/04-efficient-patterns.html)

## CREATE TABLE

The DDL statement that defines a new table, its columns, their data types and its constraints. [CREATE TABLE](../course/12-ddl-dml/01-create-table.html)

## CROSS JOIN

A join with no condition that pairs every row of one table with every row of the other. Analysts use it on purpose to build complete grids, such as every store for every month. [CROSS JOIN](../course/05-joins/06-cross-joins.html)

## CUME_DIST

A window function that returns the fraction of rows in the partition whose value is less than or equal to the current row's value, between 0 and 1. [Distribution functions](../course/08-window-functions/06-distribution-functions.html)

## Data profiling

The first look at a new dataset: row counts, NULL counts, distinct values, minimum and maximum, and odd formats, before any analysis. [Profiling a new dataset](../course/09-data-cleaning/01-profiling.html)

## Data quality check

A query that should return zero rows (or an expected number) when the data is healthy, such as orders with no matching customer or negative quantities. Run them before you trust a result. [Data quality checks](../course/09-data-cleaning/06-data-quality-checks.html)

## Data type

The kind of value a column holds, such as integer, decimal, text, date or boolean. SQLite stores values with flexible type affinity; PostgreSQL, SQL Server and MySQL enforce declared types strictly. [Data types and CAST](../course/03-functions/06-type-casting.html)

## Database

An organized collection of data managed by software (a database management system) that lets many users store, query and change it safely. [Tables, rows and keys](../course/00-start-here/03-relational-databases.html)

## Date spine

A table or CTE with one row per day, week or month in a range, used as the left side of a join so periods with no activity still appear with zero. [Date spines](../course/10-time-analysis/01-date-spines.html)

## DDL

Data Definition Language: statements that define structure, such as `CREATE`, `ALTER` and `DROP`. [CREATE TABLE](../course/12-ddl-dml/01-create-table.html)

## Deduplication

Finding rows that describe the same real-world thing and keeping one. A common pattern ranks duplicates with `ROW_NUMBER()` over a normalized key and keeps row number 1. [Finding and removing duplicates](../course/09-data-cleaning/05-deduplication.html)

## DEFAULT

A column setting that supplies a value when an `INSERT` does not give one, such as `discount REAL NOT NULL DEFAULT 0`. [Constraints](../course/12-ddl-dml/02-constraints.html)

## DELETE

The DML statement that removes rows: `DELETE FROM t WHERE ...`. Without `WHERE` it removes every row, so run the same `WHERE` in a `SELECT` first. [INSERT, UPDATE, DELETE](../course/12-ddl-dml/03-insert-update-delete.html)

## Denormalization

Deliberately storing redundant data, such as a category name on every sales row, to make reads simpler or faster. Common in reporting tables and star schemas. [Normalization](../course/11-data-modeling/01-normalization.html)

## DENSE_RANK

A ranking window function that gives tied rows the same rank and leaves no gaps: 1, 2, 2, 3. [Ranking functions](../course/08-window-functions/02-ranking.html)

## Derived table

A subquery in the `FROM` clause that acts as a temporary table for the outer query. PostgreSQL before version 16, SQL Server and MySQL require it to have an alias. [Subqueries in FROM and IN](../course/06-subqueries-ctes/02-subqueries-in-from-and-in.html)

## Dialect

One database's version of SQL. The core is shared, but functions for dates, strings, row limits and upserts differ between SQLite, PostgreSQL, SQL Server and MySQL. [Know your dialect](../course/00-start-here/05-setup-and-dialects.html)

## Dimension table

A table in a star schema that describes the who, what, where and when of facts, such as customers, products, stores and dates. It has one row per member and many descriptive columns. [Star schema](../course/11-data-modeling/03-star-schema.html)

## DISTINCT

Removes duplicate rows from a result: `SELECT DISTINCT city FROM customers`. It applies to the whole selected row, not to one column. [DISTINCT](../course/01-select-basics/03-distinct.html)

## DML

Data Manipulation Language: statements that read or change rows, such as `SELECT`, `INSERT`, `UPDATE` and `DELETE`. [INSERT, UPDATE, DELETE](../course/12-ddl-dml/03-insert-update-delete.html)

## Double counting

Inflated totals caused by joining a table to one with several matching rows, then summing a column from the first table. Aggregate each table to the same grain before joining. [Join pitfalls](../course/05-joins/07-join-pitfalls.html)

## ER diagram

An entity-relationship diagram: boxes for tables and lines for the relationships between them, usually marked with their cardinality. [Keys and relationships](../course/11-data-modeling/02-keys-and-relationships.html)

## EXCEPT

A set operation that returns distinct rows from the first query that do not appear in the second. Oracle calls it `MINUS`. [INTERSECT and EXCEPT](../course/07-set-operations/02-intersect-except.html)

## EXISTS

A predicate that is true when its subquery returns at least one row. `WHERE EXISTS (...)` is the usual way to write a semi join. [Semi joins and anti joins](../course/05-joins/05-semi-and-anti-joins.html)

## EXPLAIN

A command that shows the plan the database will use to run a query, such as which indexes it uses and where it scans whole tables. SQLite uses `EXPLAIN QUERY PLAN`. [Reading EXPLAIN plans](../course/13-performance/02-explain.html)

## Expression

Any combination of columns, values, operators and functions that produces a value, such as `quantity * unit_price * (1 - discount)`. [Calculated columns and aliases](../course/01-select-basics/02-expressions-and-aliases.html)

## Fact table

The central table in a star schema with one row per measurable event, such as an order line, holding numeric measures and foreign keys to dimensions. [Star schema](../course/11-data-modeling/03-star-schema.html)

## Fan-out

The growth in row count when a join matches one row to several rows on the other side. Fan-out is expected; summing columns from the "one" side after it is the bug. [Join pitfalls](../course/05-joins/07-join-pitfalls.html)

## FILTER clause

Standard syntax for conditional aggregation: `COUNT(*) FILTER (WHERE status = 'Cancelled')`. SQLite and PostgreSQL support it; SQL Server and MySQL do not, so use `CASE` there. [Conditional aggregation](../course/04-aggregation/04-conditional-aggregation.html)

## FIRST_VALUE

A window function that returns the value from the first row of the window frame, such as each customer's first order channel. [FIRST_VALUE and distributions](../course/08-window-functions/06-distribution-functions.html)

## Foreign key

A column whose values must match a primary key in another table, such as `orders.customer_id` pointing to `customers.customer_id`. It defines the relationship you join on. [Tables, rows and keys](../course/00-start-here/03-relational-databases.html)

## FROM

The clause that names the table or tables a query reads. Logically it runs first, before `WHERE` and `SELECT`. [SELECT and FROM](../course/01-select-basics/01-select-from.html)

## FULL OUTER JOIN

A join that keeps every row from both tables, matching where possible and filling NULLs on the side with no match. Useful for reconciling two lists, such as budget lines against actuals. [Outer joins](../course/05-joins/02-outer-joins.html)

## Funnel

An ordered sequence of steps, such as product view, add to cart, checkout and purchase, with the count and conversion rate at each step. [Conversion funnels](../course/10-time-analysis/05-funnels.html)

## Gaps and islands

A family of problems about runs of consecutive values, such as login streaks (islands) or missing days (gaps). The classic solution subtracts a `ROW_NUMBER()` from the date so each run shares a constant group key. [Gaps and islands](../course/14-analytics-patterns/02-gaps-and-islands.html)

## Grain

What one row of a table or result represents, such as "one row per order line" or "one row per customer per month". State the grain before you join or aggregate. [Grain](../course/11-data-modeling/04-grain.html)

## GROUP BY

Groups rows that share values in the listed columns so aggregates return one row per group. Every selected column must be grouped or aggregated. [GROUP BY](../course/04-aggregation/02-group-by.html)

## HAVING

Filters groups after `GROUP BY`, using aggregates: `HAVING COUNT(*) >= 5`. Use `WHERE` for conditions on individual rows. [HAVING](../course/04-aggregation/03-having.html)

## Hierarchy

Data where rows point to a parent row in the same table, such as employees and their managers. Walk one level with a self join and any depth with a recursive CTE. [Self joins and hierarchies](../course/05-joins/04-self-joins.html)

## IN

Tests whether a value matches any item in a list or subquery: `region IN ('North', 'South')`. [IN and BETWEEN](../course/02-filtering/03-in-and-between.html)

## Index

A separate, sorted structure that lets the database find rows by a column's value without reading the whole table. Indexes speed up reads and slow down writes slightly. [Indexes](../course/12-ddl-dml/06-indexes.html)

## INNER JOIN

A join that returns only the pairs of rows that satisfy the `ON` condition; rows with no match on either side are dropped. Plain `JOIN` means `INNER JOIN`. [INNER JOIN](../course/05-joins/01-inner-join.html)

## INSERT

The DML statement that adds rows: `INSERT INTO t (col1, col2) VALUES (...)` or `INSERT INTO t SELECT ...`. [INSERT, UPDATE, DELETE](../course/12-ddl-dml/03-insert-update-delete.html)

## Integer division

Dividing one integer by another returns a truncated integer in SQLite, PostgreSQL and SQL Server, so `7 / 2` is `3`. Multiply by `1.0` or cast first. MySQL's `/` returns a decimal. [Numbers and division](../course/03-functions/02-numeric-functions.html)

## INTERSECT

A set operation that returns distinct rows that appear in both queries. [INTERSECT and EXCEPT](../course/07-set-operations/02-intersect-except.html)

## IS NULL

The only correct test for a missing value: `WHERE email IS NULL`. Comparing with `= NULL` is never true. [NULL logic](../course/02-filtering/05-null-logic.html)

## Join

Combining rows from two tables by a condition, usually a foreign key matching a primary key. The join type decides what happens to rows with no match. [INNER JOIN](../course/05-joins/01-inner-join.html)

## julianday

A SQLite function that turns a date into a fractional day number, so `julianday(b) - julianday(a)` is the number of days between two dates. [Dates and times](../course/03-functions/03-date-functions.html)

## LAG

A window function that returns a value from an earlier row in the partition, such as last month's revenue, without a self join. [LAG and LEAD](../course/08-window-functions/04-lag-lead.html)

## LAST_VALUE

A window function that returns the value from the last row of the frame. With the default frame it returns the current row, so add `ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING`. [FIRST_VALUE and distributions](../course/08-window-functions/06-distribution-functions.html)

## Latest record per key

The pattern of keeping only the newest row for each entity, such as each employee's current salary from `salary_history`, usually with `ROW_NUMBER()` ordered by date descending. [Latest record per key](../course/14-analytics-patterns/04-latest-record-dedup.html)

## LEAD

A window function that returns a value from a later row in the partition, such as the date of a customer's next order. [LAG and LEAD](../course/08-window-functions/04-lag-lead.html)

## LEFT JOIN

A join that keeps every row of the left table and fills the right table's columns with NULL where there is no match. A filter on the right table in `WHERE` silently turns it back into an inner join; put such filters in `ON`. [Outer joins](../course/05-joins/02-outer-joins.html)

## LIKE

Pattern matching on text with `%` (any run of characters) and `_` (one character): `email LIKE '%@gmail.com'`. It is case-insensitive for ASCII in SQLite and case-sensitive in PostgreSQL. [LIKE](../course/02-filtering/04-like-patterns.html)

## LIMIT

Caps how many rows a query returns: `LIMIT 10`. Used in SQLite, PostgreSQL and MySQL; SQL Server uses `TOP` or `OFFSET ... FETCH`. Without `ORDER BY`, which rows you get is not defined. [LIMIT, OFFSET and TOP](../course/01-select-basics/05-limit-and-top.html)

## Logical order of execution

The order in which a query's clauses are evaluated: `FROM` and joins, `WHERE`, `GROUP BY`, `HAVING`, `SELECT`, `DISTINCT`, `ORDER BY`, `LIMIT`. It explains why a `SELECT` alias cannot be used in `WHERE`. [How a query is evaluated](../course/04-aggregation/06-order-of-execution.html)

## Many-to-many relationship

A relationship where each row on either side can match many rows on the other, such as orders and products. It is stored through a bridge table. [Keys and relationships](../course/11-data-modeling/02-keys-and-relationships.html)

## Market share

One part's share of a total in the same period, such as a channel's revenue divided by all revenue, often computed with `SUM(...) OVER ()` as the denominator. [Share and growth](../course/14-analytics-patterns/05-share-and-growth.html)

## Materialized view

A view whose result is stored and refreshed on demand or on a schedule. PostgreSQL supports `CREATE MATERIALIZED VIEW`; SQL Server's equivalent is an indexed view; SQLite and MySQL have none. [Views](../course/12-ddl-dml/05-views.html)

## MAX

An aggregate that returns the largest non-NULL value; on text it returns the last value in sort order, on ISO dates the latest date. [Aggregate functions](../course/04-aggregation/01-aggregate-functions.html)

## Median

The middle value of a sorted list, or the average of the two middle values. It resists outliers better than the mean. SQLite has no standard median function, so you compute it with `ROW_NUMBER()` and `COUNT(*)`. [Medians and percentiles](../course/14-analytics-patterns/07-medians-and-percentiles.html)

## MIN

An aggregate that returns the smallest non-NULL value, such as the first order date. [Aggregate functions](../course/04-aggregation/01-aggregate-functions.html)

## Modulo

The remainder after division, written `%` in SQLite, PostgreSQL, SQL Server and MySQL: `17 % 5` is `2`. PostgreSQL and MySQL also offer `MOD()`. [Numbers and division](../course/03-functions/02-numeric-functions.html)

## Month-over-month (MoM)

The change from one month to the previous month, as a difference or a percentage: `(this_month - last_month) / last_month`. [Period over period](../course/10-time-analysis/02-period-over-period.html)

## Moving average

The average over a sliding window of recent rows, such as the last seven days, written with `AVG(...) OVER (ORDER BY day ROWS BETWEEN 6 PRECEDING AND CURRENT ROW)`. It smooths noisy daily data. [Moving averages](../course/08-window-functions/05-moving-averages.html)

## Natural key

A key that comes from the business data itself, such as an email address or a tax ID. Natural keys can change, so warehouses often add a surrogate key. [Keys and relationships](../course/11-data-modeling/02-keys-and-relationships.html)

## Normalization

Organizing tables so each fact is stored once, which prevents update anomalies. The usual steps are first, second and third normal form. [Normalization](../course/11-data-modeling/01-normalization.html)

## NOT

A logical operator that reverses a condition. `NOT` of an unknown (NULL) result is still unknown, so `NOT (email = 'x')` does not return rows where `email` is NULL. [AND, OR and NOT](../course/02-filtering/02-and-or-not.html)

## NOT NULL

A constraint that forbids missing values in a column. [Constraints](../course/12-ddl-dml/02-constraints.html)

## NTILE

A window function that splits ordered rows into a given number of roughly equal buckets and returns the bucket number, such as quartiles with `NTILE(4)`. [Ranking functions](../course/08-window-functions/02-ranking.html)

## NULL

A marker for a missing or unknown value. It is not zero and not an empty string; any comparison with NULL is unknown, and most functions return NULL when an input is NULL. [NULL logic](../course/02-filtering/05-null-logic.html)

## NULLIF

Returns NULL when its two arguments are equal, otherwise the first argument. `x / NULLIF(y, 0)` avoids division-by-zero errors. [COALESCE and NULLIF](../course/03-functions/04-null-functions.html)

## OFFSET

Skips a number of rows before returning results, used with `LIMIT` for paging. Paging with large offsets is slow because the skipped rows are still read. [LIMIT, OFFSET and TOP](../course/01-select-basics/05-limit-and-top.html)

## One-to-many relationship

A relationship where one row on one side matches many rows on the other, such as one customer with many orders. The foreign key sits on the "many" side. [Keys and relationships](../course/11-data-modeling/02-keys-and-relationships.html)

## Operator precedence

The order in which operators are applied when there are no parentheses. `AND` is evaluated before `OR`, and `*` before `+`. [AND, OR and NOT](../course/02-filtering/02-and-or-not.html)

## OR

A logical operator that keeps a row when at least one condition is true. Wrap `OR` groups in parentheses when they sit next to `AND`. [AND, OR and NOT](../course/02-filtering/02-and-or-not.html)

## ORDER BY

Sorts the result by one or more columns or expressions, ascending by default; add `DESC` to reverse. Without it, row order is not guaranteed. [ORDER BY](../course/01-select-basics/04-order-by.html)

## OVER

The clause that turns a function into a window function and defines its window: `SUM(amount) OVER (PARTITION BY region ORDER BY month)`. [OVER and PARTITION BY](../course/08-window-functions/01-over-and-partition.html)

## Pandas

A Python library for tables in memory (DataFrames). Analysts often pull data with SQL through `pandas.read_sql` and continue in Python. [SQL and Python](../course/15-sql-in-the-stack/02-sql-and-python.html)

## Parameterized query

A query whose values are passed separately from the SQL text, with placeholders such as `?`. It prevents SQL injection and lets the database reuse the plan. [SQL and Python](../course/15-sql-in-the-stack/02-sql-and-python.html)

## Pareto principle

The observation that a small share of causes often drives a large share of results, such as 20% of customers bringing 80% of revenue. Test it with a cumulative share computed by a running total. [Pareto and RFM](../course/14-analytics-patterns/06-pareto-and-rfm.html)

## Parsing

Turning text into a typed value, such as reading `'02-May-2025'` as the date `2025-05-02`. Messy sources often need a `CASE` per format. [Parsing messy dates](../course/09-data-cleaning/03-parsing-dates.html)

## PARTITION BY

Splits rows into groups for a window function without collapsing them; the function restarts in each partition. [OVER and PARTITION BY](../course/08-window-functions/01-over-and-partition.html)

## PERCENT_RANK

A window function that returns `(rank - 1) / (rows in partition - 1)`, from 0 for the first row to 1 for the last. [Distribution functions](../course/08-window-functions/06-distribution-functions.html)

## Percentile

The value below which a given percentage of observations fall; the median is the 50th percentile. PostgreSQL and SQL Server have `PERCENTILE_CONT`; in SQLite you compute it from row numbers. [Medians and percentiles](../course/14-analytics-patterns/07-medians-and-percentiles.html)

## Period-over-period

Comparing a metric with the same metric in an earlier period, such as month-over-month or year-over-year, usually with `LAG` or a self join on the period. [Period over period](../course/10-time-analysis/02-period-over-period.html)

## Pivot

Turning row values into columns, such as one column per year. In portable SQL you pivot with conditional aggregation. [Pivoting and unpivoting](../course/14-analytics-patterns/03-pivot-unpivot.html)

## Predicate

A condition that evaluates to true, false or unknown, such as `status = 'Cancelled'`. `WHERE`, `HAVING` and `ON` keep rows whose predicate is true. [WHERE](../course/02-filtering/01-where.html)

## Primary key

A column, or set of columns, that uniquely identifies each row and cannot be NULL, such as `orders.order_id`. [Tables, rows and keys](../course/00-start-here/03-relational-databases.html)

## Query

A statement that asks the database for data, usually a `SELECT`. [SELECT and FROM](../course/01-select-basics/01-select-from.html)

## Query optimizer

The part of the database that chooses how to run a query, such as which index to use and which join method and order to apply, based on statistics about the data. [How a database runs your query](../course/13-performance/01-how-queries-run.html)

## Query plan

The step-by-step method the optimizer picked for a query, shown by `EXPLAIN`. [Reading EXPLAIN plans](../course/13-performance/02-explain.html)

## RANK

A ranking window function that gives tied rows the same rank and skips the following ranks: 1, 2, 2, 4. [Ranking functions](../course/08-window-functions/02-ranking.html)

## Recursive CTE

A CTE that refers to itself, with an anchor query and a recursive query joined by `UNION ALL`. Use it to walk hierarchies or generate series such as a date spine. [Recursive CTEs](../course/06-subqueries-ctes/05-recursive-ctes.html)

## Relational database

A database that stores data in tables linked by keys and is queried with SQL. Examples are PostgreSQL, SQL Server, MySQL and SQLite. [Tables, rows and keys](../course/00-start-here/03-relational-databases.html)

## Result set

The table of rows and columns a query returns. It is computed when the query runs and is not stored. [SELECT and FROM](../course/01-select-basics/01-select-from.html)

## Retention

The share of a starting group that is still active after a given period, such as customers from the January cohort who ordered again in month 3. [Retention and churn](../course/10-time-analysis/04-retention-and-churn.html)

## RFM

Recency, Frequency, Monetary: a customer segmentation by how recently they bought, how often and how much, often scored 1 to 5 with `NTILE(5)`. [Pareto and RFM](../course/14-analytics-patterns/06-pareto-and-rfm.html)

## RIGHT JOIN

The mirror of `LEFT JOIN`: it keeps every row of the right table. Most teams rewrite it as a `LEFT JOIN` with the tables swapped for readability. [Outer joins](../course/05-joins/02-outer-joins.html)

## ROLLBACK

Ends a transaction and undoes every change made since it began. [Transactions](../course/12-ddl-dml/04-transactions.html)

## ROUND

Rounds a number to a given number of decimal places: `ROUND(123.456, 2)` gives `123.46`. Round at the end of a calculation, not in the middle. [Numbers and division](../course/03-functions/02-numeric-functions.html)

## Row

One record in a table, such as one order in `orders`. [Tables, rows and keys](../course/00-start-here/03-relational-databases.html)

## ROW_NUMBER

A window function that numbers rows 1, 2, 3 within each partition in the given order, with no ties. Add a unique tie-breaker to `ORDER BY` so the numbering is repeatable. [Ranking functions](../course/08-window-functions/02-ranking.html)

## ROWS and RANGE frames

Two ways to define a window frame. `ROWS` counts physical rows; `RANGE` groups rows with equal `ORDER BY` values (peers). The default frame with `ORDER BY` is `RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`, which includes ties. [Running totals and frames](../course/08-window-functions/03-running-totals-and-frames.html)

## Running total

A cumulative sum up to each row, written `SUM(x) OVER (ORDER BY ...)`. Use a `ROWS` frame or a unique sort key so ties do not jump together. [Running totals and frames](../course/08-window-functions/03-running-totals-and-frames.html)

## Sargable

Short for Search ARGument ABLE: a condition written so an index can be used, such as `order_date >= '2025-01-01'` instead of `strftime('%Y', order_date) = '2025'`. Wrapping the column in a function usually prevents index use. [Index-friendly queries](../course/13-performance/03-sargable-queries.html)

## Scalar subquery

A subquery that returns exactly one value (one row, one column) and can be used wherever a single value is expected, such as `WHERE unit_price > (SELECT AVG(unit_price) FROM products)`. [Scalar subqueries](../course/06-subqueries-ctes/01-scalar-subqueries.html)

## Schema

The structure of a database: its tables, columns, types and relationships. In PostgreSQL and SQL Server, a schema is also a named container for tables, such as `sales.orders`. [Meet the datasets](../course/00-start-here/04-meet-the-data.html)

## SELECT

The clause that lists the columns and expressions a query returns, and the name of the read statement as a whole. [SELECT and FROM](../course/01-select-basics/01-select-from.html)

## Self join

Joining a table to itself under two aliases, such as matching each employee to their manager in `employees`. [Self joins and hierarchies](../course/05-joins/04-self-joins.html)

## Semi join

A query that returns rows from one table that have at least one match in another, without duplicating them, written with `EXISTS` or `IN`. [Semi joins and anti joins](../course/05-joins/05-semi-and-anti-joins.html)

## Session

A run of activity by one visitor with no gap longer than an inactivity limit, commonly 30 minutes. [Sessionization](../course/10-time-analysis/06-sessionization.html)

## Sessionization

Building session ids from raw events: flag an event as a new session when the gap from the visitor's previous event exceeds the limit, then take a running sum of the flags. [Sessionization](../course/10-time-analysis/06-sessionization.html)

## Set operation

Combining the results of two queries with the same number of columns and compatible types: `UNION`, `UNION ALL`, `INTERSECT` and `EXCEPT`. Columns are matched by position, not by name. [UNION and UNION ALL](../course/07-set-operations/01-union.html)

## Slowly changing dimension (SCD)

A dimension whose attributes change over time, such as a customer's city. Type 1 overwrites the old value, Type 2 adds a new row with valid-from and valid-to dates, Type 3 keeps the previous value in an extra column. [Slowly changing dimensions](../course/11-data-modeling/05-slowly-changing-dimensions.html)

## Snowflake schema

A star schema whose dimensions are further normalized into sub-tables, such as products linked to a separate category table. Not to be confused with the Snowflake database product. [Star schema](../course/11-data-modeling/03-star-schema.html)

## SQL

Structured Query Language, the standard language for defining, querying and changing data in relational databases. [SQL in the analyst job](../course/00-start-here/02-sql-in-the-analyst-job.html)

## SQL injection

An attack where user input is pasted into SQL text and changes the query. Parameterized queries prevent it. [SQL and Python](../course/15-sql-in-the-stack/02-sql-and-python.html)

## Star schema

A warehouse design with a central fact table joined to several dimension tables, named for its shape on a diagram. [Star schema](../course/11-data-modeling/03-star-schema.html)

## strftime

A SQLite function that formats a date as text: `strftime('%Y-%m', order_date)` returns the year and month. Other databases use `DATE_TRUNC`, `DATETRUNC`, `FORMAT` or `DATE_FORMAT`. [Dates and times](../course/03-functions/03-date-functions.html)

## String function

A function that works on text, such as `UPPER`, `LOWER`, `TRIM`, `SUBSTR`, `REPLACE`, `INSTR` and `LENGTH`. Names and argument orders vary by dialect. [String functions](../course/03-functions/01-string-functions.html)

## Subquery

A query nested inside another, in `SELECT`, `FROM`, `WHERE` or `HAVING`. [Scalar subqueries](../course/06-subqueries-ctes/01-scalar-subqueries.html)

## SUM

An aggregate that adds the non-NULL values in a column. Over zero rows, or only NULLs, it returns NULL, not 0. [Aggregate functions](../course/04-aggregation/01-aggregate-functions.html)

## Surrogate key

A meaningless identifier the database generates, such as an auto-incrementing integer, used as the primary key instead of a natural key. [Keys and relationships](../course/11-data-modeling/02-keys-and-relationships.html)

## Table

A named set of rows that all share the same columns, such as `customers`. [Tables, rows and keys](../course/00-start-here/03-relational-databases.html)

## Take-home test

A SQL or analysis assignment that hiring teams send to do on your own time, judged on correctness, clarity and how you explain assumptions. [Take-home tests and interviews](../course/15-sql-in-the-stack/04-take-home-and-interviews.html)

## Three-valued logic

SQL conditions evaluate to true, false or unknown; any comparison involving NULL is unknown. `WHERE` keeps only rows where the condition is true. [NULL logic](../course/02-filtering/05-null-logic.html)

## TOP

SQL Server's way to limit rows: `SELECT TOP (10) ...`. Pair it with `ORDER BY` so the result is defined. [LIMIT, OFFSET and TOP](../course/01-select-basics/05-limit-and-top.html)

## Top N per group

Returning the best few rows within each group, such as the three best-selling products per category, by ranking with `ROW_NUMBER()` or `DENSE_RANK()` in a CTE and filtering on the rank. [Top N per group](../course/14-analytics-patterns/01-top-n-per-group.html)

## Transaction

A group of statements that succeed or fail as one unit, started with `BEGIN` and ended with `COMMIT` or `ROLLBACK`. [Transactions](../course/12-ddl-dml/04-transactions.html)

## TRIM

Removes leading and trailing spaces (or given characters) from text: `TRIM(full_name)`. [Cleaning text](../course/09-data-cleaning/02-cleaning-text.html)

## Type affinity

SQLite's flexible typing: a column's declared type is a preference, and a value of another type can still be stored. Check with `typeof(x)`. [Data types and CAST](../course/03-functions/06-type-casting.html)

## UNION

Stacks the rows of two queries and removes duplicates. [UNION and UNION ALL](../course/07-set-operations/01-union.html)

## UNION ALL

Stacks the rows of two queries and keeps duplicates. It is faster than `UNION` and is the right choice when the parts cannot overlap or duplicates matter. [UNION and UNION ALL](../course/07-set-operations/01-union.html)

## UNIQUE constraint

A constraint that forbids two rows from having the same value (or combination of values) in the listed columns. Most databases allow several NULLs in a unique column; SQL Server allows only one. [Constraints](../course/12-ddl-dml/02-constraints.html)

## Unpivot

Turning columns into rows, such as `q1`, `q2`, `q3`, `q4` columns into one row per quarter, written portably with `UNION ALL`. [Pivoting and unpivoting](../course/14-analytics-patterns/03-pivot-unpivot.html)

## UPDATE

The DML statement that changes values in existing rows: `UPDATE t SET col = value WHERE ...`. Without `WHERE` it changes every row. [INSERT, UPDATE, DELETE](../course/12-ddl-dml/03-insert-update-delete.html)

## Upsert

Insert a row, or update it if a row with the same key already exists. SQLite and PostgreSQL use `INSERT ... ON CONFLICT ... DO UPDATE`, MySQL uses `ON DUPLICATE KEY UPDATE`, and SQL Server uses `MERGE`. [INSERT, UPDATE, DELETE and UPSERT](../course/12-ddl-dml/03-insert-update-delete.html)

## Version control

Tracking changes to files over time, usually with Git, so SQL used in reports can be reviewed, compared and rolled back. [Documenting and versioning SQL](../course/15-sql-in-the-stack/03-documenting-and-version-control.html)

## View

A saved query that you can select from like a table. It stores the SQL, not the data, so it always reflects the current rows. [Views](../course/12-ddl-dml/05-views.html)

## WHERE

Filters individual rows before grouping, keeping rows whose condition is true. It cannot contain aggregates. [WHERE](../course/02-filtering/01-where.html)

## Wildcard

A placeholder character in a `LIKE` pattern: `%` matches any number of characters, `_` matches exactly one. [LIKE](../course/02-filtering/04-like-patterns.html)

## Window frame

The subset of a partition a window function looks at for each row, such as `ROWS BETWEEN 6 PRECEDING AND CURRENT ROW`. [Running totals and frames](../course/08-window-functions/03-running-totals-and-frames.html)

## Window function

A function that computes a value for each row from a set of related rows (its window) without collapsing them, such as ranks, running totals and `LAG`. Written with `OVER (...)`. [OVER and PARTITION BY](../course/08-window-functions/01-over-and-partition.html)

## Year-over-year (YoY)

The change from the same period one year earlier, such as March 2025 against March 2024. It removes seasonality that month-over-month comparisons include. [Period over period](../course/10-time-analysis/02-period-over-period.html)
