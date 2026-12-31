---
title: "Module quiz: Query performance"
---

Questions on how queries run, reading plans, sargable filters and efficient query patterns.

```check
Which statement about the logical order of a query (FROM, WHERE, GROUP BY, HAVING, SELECT, ORDER BY, LIMIT) is true?
- [ ] The engine always executes the clauses physically in that order
- [x] It defines what the result means; the optimizer may execute the work in any order that gives the same result
- [ ] It only applies to queries without joins
- [ ] It decides which indexes are used
> The logical order explains rules such as where aliases are visible. The physical plan, chosen by the optimizer,
> can push filters down, reorder joins and use indexes freely.
```

```check
A SQLite plan shows `SCAN orders` followed by `USE TEMP B-TREE FOR ORDER BY`. What does it tell you?
- [ ] The query used an index and returned rows presorted
- [x] Every row of orders is read, and the results are sorted in a temporary structure afterwards
- [ ] The query failed and was retried
- [ ] SQLite created a permanent index on orders
> SCAN is a full table read; TEMP B-TREE FOR ORDER BY is an explicit sort step. An index matching the filter and
> sort could remove both.
```

```check
What does `EXPLAIN ANALYZE` do in PostgreSQL that plain `EXPLAIN` does not?
- [ ] Updates the table statistics
- [x] Runs the query and reports actual rows and times for each plan node
- [ ] Rewrites the query to be faster
- [ ] Shows the plan without running the query
> EXPLAIN shows estimates only. EXPLAIN ANALYZE executes the statement, so wrap data-changing statements in a
> transaction you roll back. ANALYZE (without EXPLAIN) is the command that updates statistics.
```

```check
In a PostgreSQL plan, a Nested Loop node estimated 8 rows but actually processed 2,400,000. What is the most
likely root cause, and the first thing to try?
- [ ] The server is short of memory; restart it
- [x] Wrong row estimates from stale or missing statistics; run ANALYZE on the tables and recheck the plan
- [ ] Nested loops are always wrong; disable them permanently
- [ ] The query has too many columns; remove some
> The optimizer chose a nested loop because it expected very few rows. Large estimate errors usually come from
> statistics, so refreshing them is the cheapest first step.
```

```check
`web_events.event_time` is indexed. Which query can SEARCH the index?
- [ ] `WHERE date(event_time) = '2025-11-15'`
- [ ] `WHERE strftime('%H', event_time) = '09'`
- [x] `WHERE event_time >= '2025-11-15' AND event_time < '2025-11-16'`
- [ ] `WHERE substr(event_time, 1, 10) = '2025-11-15'`
> Only the half-open range compares the raw column. The functions compute a new value per row, which the index
> does not store, so the database must scan.
```

```check
Spot the problem: `SELECT * FROM orders WHERE customer_id + 0 = 452;` Why is this slower than it needs to be?
- [ ] `+ 0` changes which rows match
- [x] Arithmetic on the indexed column prevents an index search on `idx_orders_customer`
- [ ] `SELECT *` is not allowed with WHERE
- [ ] 452 should be in quotes
> The result is the same as `customer_id = 452`, but the expression hides the column from its index. Keep the
> column bare. (`SELECT *` also adds cost, but it is not what blocks the index here.)
```

```check
In SQLite, an index on `customers(last_name)` (default collation) exists. Why does `WHERE last_name LIKE 'Sh%'` still scan?
- [ ] LIKE can never use an index in any database
- [x] SQLite's LIKE is case-insensitive, so it needs an index declared with COLLATE NOCASE
- [ ] The pattern needs a leading wildcard
- [ ] last_name must be the primary key
> A prefix pattern is sargable, but the index's sort order must match the comparison. A NOCASE index (or GLOB,
> which is case-sensitive) lets SQLite search.
```

```check
Which index best serves `WHERE store_id = 3 AND order_date >= '2025-10-01' ORDER BY order_date`?
- [ ] `(order_date)`
- [ ] `(order_date, store_id)`
- [x] `(store_id, order_date)`
- [ ] Two separate indexes, `(store_id)` and `(order_date)`
> Equality column first, then the range and sort column: the database jumps to store 3, reads its dates already in
> order from 1 October, and needs no sort step.
```

```check
`referred_by` is NULL for most customers. What does this return?

    SELECT COUNT(*) FROM customers
    WHERE customer_id NOT IN (SELECT referred_by FROM customers);

- [ ] The number of customers who never referred anyone
- [x] 0, because the subquery contains NULL and NOT IN is then never true
- [ ] An error
- [ ] The number of customers with a NULL referred_by
> `x NOT IN (a, b, NULL)` is unknown when x matches none of the values, so no row passes. Use NOT EXISTS, or filter
> NULLs out of the subquery.
```

```check
A report joins `orders` to `order_items` to `subscriptions` and sums revenue per customer. Totals are too high for
customers with two subscriptions. What is the best fix?
- [ ] Add DISTINCT to the SELECT
- [ ] Change the joins to LEFT JOIN
- [x] Aggregate revenue per customer and subscriptions per customer in separate CTEs, then join the results
- [ ] Divide revenue by 2
> Joining two one-to-many tables multiplies rows. Pre-aggregating each side to one row per customer restores the
> grain, is correct, and is faster.
```

```check
In a columnar warehouse billed by bytes scanned, which change usually cuts cost the most for a query on a large
event table partitioned by date?
- [ ] Adding LIMIT 100 to an aggregate query
- [x] Filtering on the partition date column and selecting only the needed columns
- [ ] Replacing UNION ALL with UNION
- [ ] Adding DISTINCT
> Partition filters skip whole blocks of data and column selection skips unread columns. LIMIT on an aggregate
> still scans everything, and UNION and DISTINCT add work.
```

```check
Which situation makes a correlated subquery most likely to be slow?
- [ ] An outer table of 10 rows and an indexed correlation column
- [x] An outer table of millions of rows and no index on the inner table's correlation column
- [ ] A subquery in SELECT that returns a constant
- [ ] Any query that uses EXISTS
> The subquery runs once per outer row; without an index each run scans the inner table. A window function or a
> join to a pre-aggregated table computes the same result in one pass.
```
