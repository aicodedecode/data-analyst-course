---
title: Reading EXPLAIN plans
minutes: 35
job: Before you ask an engineer for help with a slow query, or propose an index, you attach its plan; reading it yourself often finds the problem in minutes.
objectives:
  - Get a query plan with EXPLAIN QUERY PLAN in SQLite and read SCAN, SEARCH, COVERING INDEX and TEMP B-TREE lines
  - Use a plan to decide which index would help, and confirm the change with a second plan
  - Read estimated versus actual rows in PostgreSQL EXPLAIN ANALYZE and SQL Server actual execution plans
review: EXPLAIN shows the plan the optimizer chose; look for full scans of big tables, temporary sorts, and estimates that differ wildly from actual rows.
---

The customer service team says their "order history" screen query is slow. You could guess, or you could ask
the database how it runs the query. Every database has an `EXPLAIN` command that returns the **execution
plan**: the access method for each table, the join order, and any sorting or temporary structures. Reading plans
is the core skill of query tuning.

## EXPLAIN QUERY PLAN in SQLite

Put `EXPLAIN QUERY PLAN` in front of any `SELECT`. SQLite returns the plan instead of running the query. The
`detail` column is the part to read; `id` and `parent` arrange the lines into a tree.

```sql One customer's order history
EXPLAIN QUERY PLAN
SELECT o.order_id, o.order_date, p.product_name, oi.quantity
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
JOIN products p    ON p.product_id = oi.product_id
WHERE o.customer_id = 126
ORDER BY o.order_date;
```

Read it top to bottom as nested loops, outermost first:

1. `SEARCH o USING INDEX idx_orders_customer (customer_id=?)`: find customer 126's orders through the index.
2. `SEARCH oi USING INDEX idx_order_items_order (order_id=?)`: for each order, find its lines.
3. `SEARCH p USING INTEGER PRIMARY KEY (rowid=?)`: for each line, fetch the product by its key.
4. `USE TEMP B-TREE FOR ORDER BY`: collect the rows and sort them by date at the end.

Every table is reached by a search, so this query is in good shape. The final sort is cheap because one customer
has only a few dozen rows.

> [!note] Plain EXPLAIN is something else
> In SQLite, `EXPLAIN` without `QUERY PLAN` prints the low-level bytecode program, which is rarely useful for
> analysts. Always use `EXPLAIN QUERY PLAN`.

## The phrases to recognize

| Plan text | Meaning | Good or bad? |
|---|---|---|
| `SCAN t` | reads every row of `t` | fine for small tables or when you need most rows; a warning sign on big tables with selective filters |
| `SEARCH t USING INDEX i (col=?)` | jumps into index `i`, then fetches matching rows | usually good |
| `USING COVERING INDEX i` | the index holds every needed column; table not read | best case |
| `USING INTEGER PRIMARY KEY (rowid=?)` | direct lookup by primary key | best case |
| `USE TEMP B-TREE FOR ORDER BY` / `GROUP BY` / `DISTINCT` | builds a temporary sorted structure | costs memory and time on large inputs |
| `AUTOMATIC COVERING INDEX` | SQLite builds a throwaway index for this query | a real index may help if the query is frequent |
| `CORRELATED SCALAR SUBQUERY` | a subquery rerun for each outer row | check that its inner lookup is a SEARCH |
| `CO-ROUTINE` / `MATERIALIZE` | a subquery or CTE computed as a stream or stored as a temporary table | normal for CTEs and derived tables |
| `UNION USING TEMP B-TREE` | duplicates removed for `UNION` | `UNION ALL` avoids it |

## From a SCAN to a SEARCH

The web team wants every event for one logged-in customer:

```sql Before: a full scan of web_events
EXPLAIN QUERY PLAN
SELECT event_time, event_type, page
FROM web_events
WHERE customer_id = 112;
```

`SCAN web_events` means all 7,315 rows are read to find a handful. With millions of events this is the query
that times out. An index on the filter column turns it into a search:

```sql After: a search through a new index
CREATE INDEX idx_web_events_customer ON web_events (customer_id);

EXPLAIN QUERY PLAN
SELECT event_time, event_type, page
FROM web_events
WHERE customer_id = 112;
```

The workflow is always the same: read the plan, form a hypothesis (an index, a rewrite), change one thing, read
the plan again.

## Removing a sort

Sorting is often the most expensive step after reading. An index already stores values in order, so a composite
index can return rows presorted:

```sql The sort disappears with an index on (customer_id, order_date)
CREATE INDEX idx_orders_customer_date ON orders (customer_id, order_date);

EXPLAIN QUERY PLAN
SELECT order_id, order_date
FROM orders
WHERE customer_id = 126
ORDER BY order_date;
```

Without the new index the plan has a `USE TEMP B-TREE FOR ORDER BY` line; with it, there is a single
`SEARCH ... USING COVERING INDEX` line. Within customer 126 the index entries are already in date order, and
`order_id` (the rowid) is in every index entry, so the table is never touched.

A sort on the primary key needs no index at all. This returns the five newest orders by scanning the table
backwards and stopping after five rows, with no sort step:

```sql Newest five orders: no TEMP B-TREE
EXPLAIN QUERY PLAN
SELECT order_id, order_date, status
FROM orders
ORDER BY order_id DESC
LIMIT 5;
```

## Plans for subqueries, CTEs and set operations

```sql A correlated subquery runs once per customer
EXPLAIN QUERY PLAN
SELECT c.customer_id,
       c.first_name,
       (SELECT COUNT(*) FROM orders o WHERE o.customer_id = c.customer_id) AS orders
FROM customers c;
```

`CORRELATED SCALAR SUBQUERY` with a child `SEARCH o USING COVERING INDEX` means 600 quick index lookups, which
is fine. If the child line said `SCAN o`, the database would read all 2,957 orders 600 times.

```sql UNION removes duplicates with a temporary structure
EXPLAIN QUERY PLAN
SELECT customer_id FROM orders WHERE channel = 'Store'
UNION
SELECT customer_id FROM subscriptions;
```

> [!mistake] Treating EXPLAIN QUERY PLAN as a measurement
> SQLite's plan shows the chosen strategy, not how long it took or how many rows each step produced. Two plans can
> look equally good and differ a lot in time. Measure as well: in PostgreSQL and SQL Server, use the actual plan
> (below); in any tool, compare elapsed times on realistic data, running each query more than once because the
> first run also loads data into memory.

## PostgreSQL: EXPLAIN and EXPLAIN ANALYZE

`EXPLAIN` shows the estimated plan. `EXPLAIN ANALYZE` **runs** the query and adds actual times and row counts;
`EXPLAIN (ANALYZE, BUFFERS)` also reports how many pages were read from memory or disk. Because it runs the query, wrap an `UPDATE` or `DELETE` in a
transaction you roll back.

```postgres
EXPLAIN ANALYZE
SELECT o.region, SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.status <> 'Cancelled'
GROUP BY o.region;
```

```text
HashAggregate  (cost=245.10..245.16 rows=5 width=40) (actual time=6.91..6.92 rows=5 loops=1)
  Group Key: o.region
  ->  Hash Join  (cost=97.53..206.35 rows=4830 width=30) (actual time=1.23..4.80 rows=4806 loops=1)
        Hash Cond: (oi.order_id = o.order_id)
        ->  Seq Scan on order_items oi  (cost=0.00..95.67 rows=5167 width=26) (actual time=0.01..0.91 rows=5167 loops=1)
        ->  Hash  (cost=60.96..60.96 rows=2746 width=12) (actual time=1.19..1.19 rows=2746 loops=1)
              ->  Seq Scan on orders o  (cost=0.00..60.96 rows=2746 width=12) (actual time=0.01..0.70 rows=2746 loops=1)
                    Filter: (status <> 'Cancelled'::text)
                    Rows Removed by Filter: 211
Planning Time: 0.41 ms
Execution Time: 7.01 ms
```

This output is illustrative; your numbers will differ. How to read it:

- The plan is a tree read **from the innermost (most indented) node outwards**: scan `orders`, build a hash
  table, scan `order_items` and probe the hash, then aggregate.
- `cost=start..total` is in arbitrary planner units, useful only for comparing plans of the same query.
- `rows=` in the first parentheses is the **estimate**; `rows=` in `actual` is the truth. Multiply actual rows by
  `loops` for the total.
- A large mismatch between estimated and actual rows (10x or more) is the most common root cause of a bad plan;
  refresh statistics with `ANALYZE` first.
- `Seq Scan` is PostgreSQL's full scan; `Index Scan`, `Index Only Scan` and `Bitmap Heap Scan` use indexes.

## SQL Server: estimated and actual execution plans

In SQL Server Management Studio, **Display Estimated Execution Plan** (Ctrl+L) shows the plan without running
the query; **Include Actual Execution Plan** (Ctrl+M) runs it and shows actual rows per operator. Read the
graphical plan **right to left**: data flows from the operators on the right (table and index access) to the
`SELECT` on the left. Look for:

- `Table Scan` or `Clustered Index Scan` on a large table where you expected `Index Seek`.
- `Key Lookup` repeated thousands of times: the index found the rows but lacked columns, so add them with `INCLUDE`.
- Thick arrows (many rows) and big gaps between estimated and actual rows.
- Yellow warning triangles: spills to tempdb, implicit conversions, missing index suggestions.

```tsql
SET STATISTICS IO ON;    -- logical reads per table, in the Messages tab
SET STATISTICS TIME ON;  -- CPU and elapsed time
SELECT region, COUNT(*) FROM dbo.orders WHERE status <> 'Cancelled' GROUP BY region;
```

> [!dialect] MySQL
> `EXPLAIN SELECT ...` returns one row per table; the `type` column shows the access method (`ALL` = full scan,
> `range`, `ref`, `eq_ref` and `const` use indexes), `key` the index chosen and `rows` the estimate.
> MySQL 8.0.18+ adds `EXPLAIN ANALYZE`, which runs the query and prints a tree with actual times and rows, and
> `EXPLAIN FORMAT=TREE` shows the estimated tree without running it.

```mysql
EXPLAIN ANALYZE
SELECT region, COUNT(*) FROM orders WHERE status <> 'Cancelled' GROUP BY region;
```

## Practice

```exercise
title: Index the customer lookup
ordered: false
Create an index named `idx_web_events_customer` on `web_events (customer_id)`, then run `EXPLAIN QUERY PLAN` on
exactly this query: `SELECT event_time, event_type, page FROM web_events WHERE customer_id = 112;`
--- hint
`CREATE INDEX idx_web_events_customer ON web_events (customer_id);` before the EXPLAIN line, in the same run.
--- starter
EXPLAIN QUERY PLAN
SELECT event_time, event_type, page FROM web_events WHERE customer_id = 112;
--- solution
CREATE INDEX idx_web_events_customer ON web_events (customer_id);

EXPLAIN QUERY PLAN
SELECT event_time, event_type, page FROM web_events WHERE customer_id = 112;
--- explain
The plan changes from `SCAN web_events` to `SEARCH web_events USING INDEX idx_web_events_customer (customer_id=?)`.
```

```exercise
title: Get rid of the sort
ordered: false
The order history query `SELECT order_id, order_date FROM orders WHERE customer_id = 126 ORDER BY order_date;`
shows `USE TEMP B-TREE FOR ORDER BY`. Create an index named `idx_orders_customer_date` that removes the sort step,
then run `EXPLAIN QUERY PLAN` on exactly that query.
--- hint
The index must start with the equality column, followed by the column you sort by.
--- starter
CREATE INDEX idx_orders_customer_date ON orders (order_date);

EXPLAIN QUERY PLAN
SELECT order_id, order_date FROM orders WHERE customer_id = 126 ORDER BY order_date;
--- solution
CREATE INDEX idx_orders_customer_date ON orders (customer_id, order_date);

EXPLAIN QUERY PLAN
SELECT order_id, order_date FROM orders WHERE customer_id = 126 ORDER BY order_date;
--- explain
With `(customer_id, order_date)`, the rows for one customer are stored in date order inside the index, so no sort
is needed, and the index covers both selected columns. An index on `order_date` alone cannot find customer 126
quickly.
```

```exercise
title: Events on one day, index-friendly
ordered: false
Return one row with the number of web events on **15 November 2025** as `events`. Write the filter so that SQLite
can use `idx_web_events_time` (check with `EXPLAIN QUERY PLAN`: you want a SEARCH, not a SCAN).
--- hint
Compare the raw `event_time` column with a half-open range, from `'2025-11-15'` up to but not including
`'2025-11-16'`. Wrapping the column in `date()` would force a scan.
--- solution
SELECT COUNT(*) AS events
FROM web_events
WHERE event_time >= '2025-11-15'
  AND event_time <  '2025-11-16';
--- explain
The plan reads `SEARCH web_events USING COVERING INDEX idx_web_events_time (event_time>? AND event_time<?)`.
`WHERE date(event_time) = '2025-11-15'` returns the same count but scans every row; the next lesson explains why.
```

## Check your understanding

```check
A plan line says `SEARCH orders USING COVERING INDEX idx_orders_customer (customer_id=?)`. What does it mean?
- [ ] Every row of orders is read and filtered by customer_id
- [x] The index finds the matching customer_id entries, and every needed column is in the index, so the table is not read
- [ ] SQLite created a temporary index for this query
- [ ] The query will return rows in customer_id order without ORDER BY, guaranteed
> SEARCH means the index narrows the rows; COVERING means no trip to the table. Row order is still guaranteed only
> by ORDER BY.
```

```check
In PostgreSQL `EXPLAIN ANALYZE`, a node shows `rows=12` estimated and `actual ... rows=480000`. What does this suggest?
- [ ] The query is fast, because the estimate was low
- [x] The optimizer's estimate was badly wrong, so the chosen plan may be poor; check statistics first
- [ ] 480,000 rows were removed by the filter
- [ ] EXPLAIN ANALYZE did not run the query
> A plan built for 12 rows (for example a nested loop) can be a disaster for 480,000. Large estimate errors are the
> classic root cause; refreshing statistics with ANALYZE is the first fix to try.
```

```check
You want to see actual row counts per operator for a slow SQL Server query. What do you use?
- [ ] Display Estimated Execution Plan (Ctrl+L)
- [x] Include Actual Execution Plan (Ctrl+M), then run the query
- [ ] `EXPLAIN QUERY PLAN`
- [ ] `SET SHOWPLAN_TEXT ON`, which runs the query and reports times
> The estimated plan and SHOWPLAN options do not run the query, so they have no actual rows. The actual plan runs it
> and records rows per operator. EXPLAIN QUERY PLAN is SQLite syntax.
```

## Key takeaways

- `EXPLAIN QUERY PLAN` (SQLite) shows how each table is reached: `SCAN`, `SEARCH`, `COVERING INDEX`, temp B-trees.
- Change one thing at a time and compare plans before and after.
- Composite indexes can remove sorts as well as scans.
- PostgreSQL `EXPLAIN ANALYZE`, MySQL `EXPLAIN ANALYZE` and SQL Server actual plans add real rows and times; big estimate errors point to the cause.
