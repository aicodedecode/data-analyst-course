---
title: How a database runs your query
minutes: 30
job: When a report that took two seconds last month now takes two minutes, knowing what the engine actually does (scan, seek, join, sort) tells you where to look first.
objectives:
  - Distinguish the logical order of a query's clauses from the physical plan the engine runs
  - Describe the steps from SQL text to result (parse, optimize, execute)
  - Name the main physical operations (scan, index search, nested loop, hash and merge joins, sort, aggregate)
  - Explain why table statistics matter to the optimizer
review: SQL says what you want, not how to get it; the optimizer chooses a physical plan (scans, index searches, join methods, sorts) using statistics, and that plan decides the speed.
---

Two analysts write the same report. One writes `FROM orders JOIN customers`, the other
`FROM customers JOIN orders`, and one filters in a subquery while the other filters at the end. Both queries run
in the same time and return the same rows. That is because SQL is **declarative**: you describe the result you
want, and the database decides how to produce it. To write fast queries, you need a working picture of how it
decides.

## Logical order versus physical execution

In [How a query is evaluated](../04-aggregation/06-order-of-execution.html) you learned the **logical** order of
a query's clauses:

| Step | Clause | What it means |
|---|---|---|
| 1 | `FROM` / `JOIN` | build the rows to work with |
| 2 | `WHERE` | keep matching rows |
| 3 | `GROUP BY` | form groups |
| 4 | `HAVING` | keep matching groups |
| 5 | `SELECT` | compute output columns and aliases |
| 6 | `DISTINCT` | remove duplicate rows |
| 7 | `ORDER BY` | sort |
| 8 | `LIMIT` / `OFFSET` | keep some rows |

This order defines **what the result means**, and it explains rules such as "you cannot use a `SELECT` alias in
`WHERE`". It is not what the engine physically does. The engine is free to run steps in any order and in any
way, as long as the result is the same as if it had followed the logical order.

```postgres
-- ERROR: column "line_revenue" does not exist (WHERE runs before SELECT creates the alias)
SELECT order_item_id,
       quantity * unit_price * (1 - discount) AS line_revenue
FROM order_items
WHERE line_revenue > 50000;
```

```sql Repeat the expression (or wrap the query) instead
SELECT order_item_id,
       ROUND(quantity * unit_price * (1 - discount), 2) AS line_revenue
FROM order_items
WHERE quantity * unit_price * (1 - discount) > 50000
ORDER BY line_revenue DESC
LIMIT 10;
```

`ORDER BY line_revenue` works because `ORDER BY` comes after `SELECT` in the logical order. SQLite happens to
accept an alias in `WHERE` as an extension, but PostgreSQL, SQL Server and MySQL reject it, so write portable SQL
and do not rely on it.

## From SQL text to result

Every query goes through three stages:

1. **Parse and bind**: check the syntax, resolve table and column names, check types. Typos fail here.
2. **Optimize**: generate many possible plans (which table first, which index, which join method) and pick the
   one with the lowest **estimated cost**, based on statistics about the data.
3. **Execute**: run the chosen plan, reading pages from disk or memory and passing rows between operators.

The plan is a tree of physical operators. You can ask for it with `EXPLAIN` (the next lesson reads plans in
detail). Here the written join order differs, but the plan is identical:

```sql Plan for orders JOIN customers
EXPLAIN QUERY PLAN
SELECT c.city, COUNT(*) AS orders
FROM orders o
JOIN customers c ON c.customer_id = o.customer_id
WHERE c.city = 'Pune'
GROUP BY c.city;
```

```sql Plan for customers JOIN orders: the same
EXPLAIN QUERY PLAN
SELECT c.city, COUNT(*) AS orders
FROM customers c
JOIN orders o ON o.customer_id = c.customer_id
WHERE c.city = 'Pune'
GROUP BY c.city;
```

Both plans scan `customers` (keeping the Pune rows) and, for each one, search `orders` through
`idx_orders_customer`. For inner joins, the optimizer reorders tables freely.

The optimizer also pushes filters into subqueries and CTEs where it can. The query below looks as if it reads
all of `orders` first, but the plan goes straight to customer 5 through the index:

```sql The filter is pushed into the subquery
EXPLAIN QUERY PLAN
SELECT *
FROM (SELECT * FROM orders) AS all_orders
WHERE customer_id = 5;
```

## Physical operations you will see

**Access methods**: how rows are read from a table.

- **Full scan**: read every row. Cheap per row, expensive for big tables when you need few rows.
- **Index search (seek)**: jump into an index to the matching key or range, then fetch those rows.
- **Index-only (covering) scan or search**: the index has every needed column, so the table is not touched.

**Join methods**: how two inputs are matched.

- **Nested loop**: for each row of the outer input, look up matches in the inner input. Fast when the outer side
  is small and the inner side has an index on the join key. SQLite uses only nested loops, and builds a
  temporary **automatic index** on the inner table when no index exists.
- **Hash join**: build a hash table on the smaller input's join key, then stream the larger input through it.
  Good for large joins without useful indexes; PostgreSQL, SQL Server, MySQL 8.0.18+ and warehouses use it.
- **Merge join**: walk two inputs already sorted on the join key side by side. Good when both are sorted, for
  example by an index.

**Other operators**: **sort** (for `ORDER BY`, `DISTINCT`, some `GROUP BY` and window functions), **aggregate**
(by hashing or by sorting first) and **limit**. Sorts of large inputs can spill to disk, which is slow.

```sql An automatic index for a join on a non-indexed column
EXPLAIN QUERY PLAN
SELECT e.first_name, e.last_name, d.department_name
FROM employees e
JOIN departments d ON d.location = e.location;
```

`SEARCH d USING AUTOMATIC COVERING INDEX (location=?)` means SQLite built a throwaway index on
`departments.location` for this query. If you see automatic indexes on large tables in a frequent query, a real
index would save rebuilding it each time.

> [!mistake] Assuming the clause order is the execution order
> "WHERE runs before the JOIN, so my filter is cheap" or "the subquery runs first, so it scans the whole table"
> are guesses about the physical plan. The optimizer rewrites queries. Look at the plan instead of reasoning
> from the text.

## Statistics: how the optimizer estimates cost

To compare plans, the optimizer estimates how many rows each step produces. It uses **statistics**: row counts
per table, the number of distinct values per column or index, and in most server databases histograms of value
distributions. Stale statistics (for example after a large load) lead to bad estimates and slow plans.

```sql The statistics SQLite's optimizer uses
ANALYZE;

SELECT tbl, idx, stat
FROM sqlite_stat1
ORDER BY tbl, idx;
```

For `idx_orders_customer` the stat is `2957 6`: the table has 2,957 rows and each `customer_id` value matches
about 6 of them. For `idx_order_items_product` it is `5167 113`: a product appears on about 113 order lines,
so a product filter narrows far less than a customer filter.

> [!dialect] Updating statistics
> SQLite: `ANALYZE;`. PostgreSQL: `ANALYZE table_name;` (autovacuum also runs it automatically).
> SQL Server: `UPDATE STATISTICS dbo.table_name;` (auto-update is on by default). MySQL: `ANALYZE TABLE table_name;`.
> After loading or deleting a large share of a table, refreshing statistics is a cheap first step when plans go bad.

## Where the time goes

For analytical queries, most time is spent **moving data**: reading pages from disk, and in distributed
warehouses shipping rows between machines. Sorting and hashing large intermediate results come next. That gives
the rules the rest of this module builds on:

- Read fewer rows: filters that can use an index, partition filters in warehouses.
- Read fewer columns: in **columnar** warehouses (BigQuery, Snowflake, Redshift, Synapse) each column is stored
  separately and billed or timed by the bytes scanned, so `SELECT *` costs real money.
- Shrink data before expensive steps: aggregate before joining, filter before sorting.

> [!job] Row stores and column stores
> Operational databases (PostgreSQL, SQL Server, MySQL) store rows together, ideal for fetching one order with all
> its fields. Analytical warehouses store columns together, ideal for `SUM(revenue)` over a billion rows. The same
> SQL runs on both, but what makes it fast differs: indexes matter most in row stores; scanned bytes, partitions
> and clustering matter most in warehouses.

## Practice

```exercise
title: Filter on a calculated value
ordered: true
Return the `order_item_id` and the line revenue as `line_revenue` (rounded to 2 decimals) for every order line
whose line revenue is **above 50000**, highest first, ties broken by `order_item_id`.
--- hint
Portable SQL cannot use the alias `line_revenue` in WHERE, because WHERE is evaluated before SELECT. Repeat the expression
`quantity * unit_price * (1 - discount)` in WHERE; you can use the alias in ORDER BY.
--- starter
SELECT order_item_id,
       ROUND(quantity * unit_price * (1 - discount), 2) AS line_revenue
FROM order_items
ORDER BY line_revenue DESC, order_item_id;
--- solution
SELECT order_item_id,
       ROUND(quantity * unit_price * (1 - discount), 2) AS line_revenue
FROM order_items
WHERE quantity * unit_price * (1 - discount) > 50000
ORDER BY line_revenue DESC, order_item_id;
--- explain
The logical order explains where an alias is visible: not in WHERE (before SELECT), but in ORDER BY (after it).
```

```exercise
title: Read the optimizer's statistics
ordered: true
Run `ANALYZE` and then return `idx` and `stat` from `sqlite_stat1` for the `order_items` table, ordered by `idx`.
--- hint
`ANALYZE;` fills the `sqlite_stat1` table. Filter it with `WHERE tbl = 'order_items'`.
--- starter
SELECT idx, stat
FROM sqlite_stat1
WHERE tbl = 'order_items'
ORDER BY idx;
--- solution
ANALYZE;

SELECT idx, stat
FROM sqlite_stat1
WHERE tbl = 'order_items'
ORDER BY idx;
--- explain
Both indexes report 5,167 rows. An `order_id` matches about 2 lines and a `product_id` about 113, so the optimizer
knows that an `order_id` lookup is far more selective than a `product_id` lookup.
```

```exercise
title: Average lines per order
ordered: false
The statistics said each `order_id` matches about 2 order lines. Check it: return one row with `orders` (the
number of distinct `order_id` values in `order_items`), `lines` (the number of rows) and `lines_per_order`
(lines divided by orders, rounded to 2 decimals).
--- hint
`COUNT(DISTINCT order_id)` and `COUNT(*)` in one SELECT; multiply by `1.0` before dividing so the division is
not integer division.
--- solution
SELECT COUNT(DISTINCT order_id) AS orders,
       COUNT(*)                 AS lines,
       ROUND(1.0 * COUNT(*) / COUNT(DISTINCT order_id), 2) AS lines_per_order
FROM order_items;
--- explain
The true average is about 1.75. SQLite's `sqlite_stat1` stores whole numbers and rounds the average up, so it
showed 2. Statistics are estimates, which is one reason optimizer row counts never match reality exactly.
```

## Check your understanding

```check
You rewrite `FROM orders o JOIN customers c ON ...` as `FROM customers c JOIN orders o ON ...` (an inner join, same
condition). What changes?
- [ ] The result, because the first table drives the join
- [ ] The speed, always, because the first table is read first
- [x] Usually nothing: the optimizer picks the join order itself
- [ ] The query fails unless you add a hint
> For inner joins the optimizer considers many join orders and picks the cheapest. Written order matters for
> outer joins (which side keeps unmatched rows), not for inner join performance in general.
```

```check
A query that ran in 3 seconds now takes 3 minutes after a big data load, and the query text did not change.
What is a sensible first check?
- [ ] Rewrite it with different aliases
- [x] Whether table statistics are stale, and whether the plan changed
- [ ] Replace every JOIN with a subquery
- [ ] Add DISTINCT to reduce the rows
> The optimizer chooses plans from statistics. After a big load they can be out of date, leading to a poor plan.
> Compare the plan with the old one and refresh statistics.
```

```check
Which join method suits two large tables with no useful index on the join key?
- [ ] Nested loop with a full scan of the inner table for each outer row
- [x] Hash join
- [ ] Index seek
- [ ] It is impossible to join them
> A hash join reads each input once, building a hash table on the smaller one. A nested loop without an index
> would scan the inner table once per outer row.
```

## Key takeaways

- The logical clause order defines what a query means; the physical plan defines how fast it runs.
- The optimizer parses, considers many plans, and runs the one with the lowest estimated cost.
- Scans, index searches, nested loop, hash and merge joins, sorts and aggregates are the building blocks of plans.
- Estimates come from statistics; stale statistics are a common cause of sudden slowdowns.
