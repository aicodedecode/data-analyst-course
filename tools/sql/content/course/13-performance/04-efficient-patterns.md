---
title: Efficient query patterns
minutes: 35
job: On a warehouse billed by bytes scanned, or a shared database where your report competes with everyone else's, these habits decide whether your query takes seconds or holds up the team for an hour.
objectives:
  - Reduce the rows and columns a query reads by filtering early and naming columns
  - Choose between EXISTS, IN and JOIN for "has at least one" questions, and NOT EXISTS for "has none"
  - Pre-aggregate before joining, prefer UNION ALL, and replace correlated subqueries on big tables
  - Explore large tables cheaply without being misled by LIMIT
review: Read less (filter early, name columns), shrink before you join (pre-aggregate), avoid work you do not need (UNION ALL, EXISTS instead of JOIN plus DISTINCT), and check the plan.
---

Your query works on the sample data and returns the right answer. Then it runs against two years of production
orders, or a 3-billion-row event table in the warehouse, and takes 20 minutes or costs a noticeable amount of
money. Most slow analyst queries are not exotic: they read more data than needed, multiply rows in a join and
then remove them again, or repeat work row by row. This lesson collects the patterns that avoid that.

## Read fewer rows: filter early

Every row a query reads has to be fetched, joined, grouped and sorted. Put filters where they remove rows
**before** expensive steps. Optimizers push simple `WHERE` conditions down for you, but not across every boundary:
a filter applied after a window function, a `GROUP BY` or a `DISTINCT` in a CTE often cannot be moved inside it,
because it would change the result.

```sql Filter inside the CTE, before the window function
WITH nov_events AS (
  SELECT anonymous_id, event_time, event_type,
         ROW_NUMBER() OVER (PARTITION BY anonymous_id ORDER BY event_time) AS event_seq
  FROM web_events
  WHERE event_time >= '2025-11-01' AND event_time < '2025-12-01'   -- uses idx_web_events_time
)
SELECT event_type, COUNT(*) AS first_events
FROM nov_events
WHERE event_seq = 1
GROUP BY event_type
ORDER BY first_events DESC;
```

The date filter sits inside the CTE, so only November's rows are numbered. Moving it outside would number all
7,315 events first, and it would also change the meaning: "first event ever, if it happened in November" rather
than "first event in November".

In warehouses, filtering on the **partition column** (usually a date) is the single biggest saving: BigQuery and
Snowflake skip whole partitions or micro-partitions that cannot match.

## Read fewer columns: avoid SELECT *

`SELECT *` reads every column. In a columnar warehouse you pay for each column scanned, so `SELECT *` on a wide
event table can cost 20 times more than the three columns you need. In row databases it prevents covering
indexes and moves more data over the network. It also breaks downstream code when someone adds a column.

```sql Covering: both columns are in the index (order_id is the rowid)
EXPLAIN QUERY PLAN
SELECT customer_id, order_id
FROM orders
WHERE customer_id BETWEEN 100 AND 120;
```

```sql SELECT * must visit the table for every row
EXPLAIN QUERY PLAN
SELECT *
FROM orders
WHERE customer_id BETWEEN 100 AND 120;
```

Use `SELECT *` only to peek at a table with `LIMIT`, never in saved queries, views or dashboards.

## EXISTS, IN or JOIN for "has at least one"

"Which customers have at least one returned order?" is a **semi-join**: you want each customer once, whatever
the number of matches. A plain `JOIN` returns one row per matching order, so people add `DISTINCT` to undo the
duplication: extra work, and a sign the query says something different from the question.

```sql JOIN plus DISTINCT: duplicates created, then removed
EXPLAIN QUERY PLAN
SELECT DISTINCT c.customer_id, c.first_name
FROM customers c
JOIN orders o ON o.customer_id = c.customer_id
WHERE o.status = 'Returned';
```

```sql EXISTS: stops at the first match per customer
EXPLAIN QUERY PLAN
SELECT c.customer_id, c.first_name
FROM customers c
WHERE EXISTS (
  SELECT 1 FROM orders o
  WHERE o.customer_id = c.customer_id
    AND o.status = 'Returned'
);
```

The first plan needs `USE TEMP B-TREE FOR DISTINCT`. The second checks each customer through the index and stops
at the first returned order. Both return 78 customers; the join produced 106 rows before `DISTINCT`.

`WHERE c.customer_id IN (SELECT customer_id FROM orders WHERE status = 'Returned')` expresses the same semi-join,
and PostgreSQL and SQL Server usually plan `IN` and `EXISTS` the same way. SQLite does not: it builds the `IN`
list once and runs a correlated `EXISTS` once per customer through the index, and both are fast here. Pick the one
that reads most clearly; reach for `JOIN` when you need columns from the other table.

For **"has none"** (an anti-join), prefer `NOT EXISTS`. `NOT IN` returns no rows at all if the subquery produces
a single `NULL`:

```sql NOT IN with a NULL in the list returns nothing
SELECT
  (SELECT COUNT(*) FROM customers
   WHERE customer_id NOT IN (SELECT referred_by FROM customers))            AS not_in_result,
  (SELECT COUNT(*) FROM customers c
   WHERE NOT EXISTS (SELECT 1 FROM customers r
                     WHERE r.referred_by = c.customer_id))                  AS not_exists_result;
```

"Customers who never referred anyone": `NOT IN` says 0 because `referred_by` is `NULL` for organic sign-ups, and
`x NOT IN (..., NULL)` is never true. `NOT EXISTS` gives the right answer, 498.

## UNION ALL unless you need deduplication

`UNION` sorts or hashes the combined rows to remove duplicates. `UNION ALL` just appends. When the parts cannot
overlap (different years, different sources with a label column), or duplicates are wanted, use `UNION ALL`.

```sql UNION ALL: no deduplication step
EXPLAIN QUERY PLAN
SELECT 'store' AS source, customer_id FROM orders WHERE channel = 'Store'
UNION ALL
SELECT 'plus', customer_id FROM subscriptions;
```

The plan has no `USING TEMP B-TREE` line, unlike the `UNION` version in the previous lesson. Because of the
`source` label, the two halves could never produce identical rows anyway, so `UNION` would only add cost.

## Pre-aggregate before joining

Joining two detail tables and then aggregating multiplies rows (every order line times every subscription of
the customer) and often double counts, as you saw in
[join pitfalls](../05-joins/07-join-pitfalls.html). Aggregate each side to the grain you need first, then join
the small results.

```sql Revenue and refunds per customer, each aggregated first
WITH revenue AS (
  SELECT o.customer_id,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
  GROUP BY o.customer_id
),
refunds AS (
  SELECT o.customer_id, SUM(r.refund_amount) AS refunds
  FROM returns r
  JOIN order_items oi ON oi.order_item_id = r.order_item_id
  JOIN orders o       ON o.order_id = oi.order_id
  GROUP BY o.customer_id
)
SELECT rf.customer_id,
       ROUND(rv.revenue, 2)                    AS revenue,
       ROUND(rf.refunds, 2)                    AS refunds,
       ROUND(100.0 * rf.refunds / rv.revenue, 1) AS refund_pct
FROM refunds rf
JOIN revenue rv ON rv.customer_id = rf.customer_id
ORDER BY rf.refunds DESC
LIMIT 10;
```

Each CTE returns at most one row per customer, so the final join is one-to-one: fast, and no double counting.

> [!mistake] DISTINCT as a fix for a join that multiplied rows
> When totals look too big or rows repeat, adding `DISTINCT` hides the symptom and adds a sort. It can also
> silently drop legitimate duplicates (two identical order lines). Find the join that changed the grain and
> aggregate before it, or use `EXISTS`.

## Replace correlated subqueries on big tables

A correlated subquery runs once per outer row. With an index on the correlation column this can be acceptable,
but on large tables, or without an index, it means millions of lookups. A window function or a join to an
aggregated table computes the same thing in one pass.

```sql Correlated: the product average is recomputed for each of 5,167 lines
EXPLAIN QUERY PLAN
SELECT oi.order_item_id
FROM order_items oi
WHERE oi.quantity * oi.unit_price * (1 - oi.discount) >
      (SELECT AVG(x.quantity * x.unit_price * (1 - x.discount))
       FROM order_items x
       WHERE x.product_id = oi.product_id);
```

```sql Window function: one pass computes every product's average
WITH lines AS (
  SELECT order_item_id,
         product_id,
         quantity * unit_price * (1 - discount) AS line_revenue,
         AVG(quantity * unit_price * (1 - discount)) OVER (PARTITION BY product_id) AS product_avg
  FROM order_items
)
SELECT COUNT(*) AS lines_above_product_avg
FROM lines
WHERE line_revenue > product_avg;
```

## Explore with LIMIT, but know what it saves

`LIMIT 20` is the right way to look at a table you do not know. But `LIMIT` is applied last: with `ORDER BY`,
`GROUP BY`, `DISTINCT` or a window function, the database still processes every row before keeping 20. A
`LIMIT` on an aggregate query saves almost nothing, and in a columnar warehouse `SELECT * ... LIMIT 10` may still
bill for scanning whole columns (use the table preview instead, which is free in BigQuery).

> [!dialect] Sampling large tables
> To explore a fraction of a huge table, PostgreSQL and SQL Server support `TABLESAMPLE`
> (`FROM web_events TABLESAMPLE SYSTEM (1)` reads about 1% of pages), Snowflake `SAMPLE (1)` and BigQuery
> `TABLESAMPLE SYSTEM (1 PERCENT)`. Samples are for exploring; never report totals from them.

> [!job] A checklist before you share a heavy query
> Does it filter on the partition or indexed column without wrapping it? Does it name only the columns it needs?
> Does every join keep the grain you expect (check row counts before and after)? Is any `DISTINCT` hiding a
> fan-out? Could a `UNION` be `UNION ALL`? Then read the plan.

## Practice

```exercise
title: Customers with a returned order
ordered: true
Return `customer_id`, `first_name` and `last_name` of every customer with at least one order whose status is
**Returned**, one row per customer, ordered by `customer_id`. Use `EXISTS` (or `IN`) rather than a join with DISTINCT.
--- hint
`WHERE EXISTS (SELECT 1 FROM orders o WHERE o.customer_id = c.customer_id AND o.status = 'Returned')`.
--- starter
SELECT DISTINCT c.customer_id, c.first_name, c.last_name
FROM customers c
JOIN orders o ON o.customer_id = c.customer_id
ORDER BY c.customer_id;
--- solution
SELECT c.customer_id, c.first_name, c.last_name
FROM customers c
WHERE EXISTS (
  SELECT 1
  FROM orders o
  WHERE o.customer_id = c.customer_id
    AND o.status = 'Returned'
)
ORDER BY c.customer_id;
--- explain
EXISTS returns each customer once and can stop at the first matching order. The join version needs DISTINCT to
remove the extra rows it created for customers with several returned orders.
```

```exercise
title: Refunds per region without double counting
ordered: true
For each order `region`, return `revenue` (line revenue of non-cancelled orders) and `refunds` (sum of
`returns.refund_amount`), both rounded to 2 decimals, one row per region, ordered by `region`. Aggregate revenue
and refunds separately before combining them.
--- hint
One CTE sums revenue by `o.region` from `orders` joined to `order_items`; another sums refunds by `o.region` from
`returns` joined to `order_items` and `orders`. Then join the two CTEs on `region`. Every region has refunds.
--- solution
WITH revenue AS (
  SELECT o.region,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
  GROUP BY o.region
),
refunds AS (
  SELECT o.region, SUM(r.refund_amount) AS refunds
  FROM returns r
  JOIN order_items oi ON oi.order_item_id = r.order_item_id
  JOIN orders o       ON o.order_id = oi.order_id
  GROUP BY o.region
)
SELECT rv.region,
       ROUND(rv.revenue, 2) AS revenue,
       ROUND(rf.refunds, 2) AS refunds
FROM revenue rv
JOIN refunds rf ON rf.region = rv.region
ORDER BY rv.region;
--- explain
Joining `returns` into the revenue query directly would either drop orders without returns (inner join) or
repeat each order line's revenue per return. Aggregating each side to one row per region first makes the final
join one-to-one.
```

```exercise
title: Lines above their product's average
ordered: true
For each product `category`, count the order lines whose line revenue is **greater than the average line
revenue of the same product** (across all order lines, no status filter). Return `category` and
`lines_above_avg`, one row per category, ordered by `category`. Use a window function instead of a correlated
subquery.
--- hint
In a CTE, compute `quantity * unit_price * (1 - discount)` and `AVG(...) OVER (PARTITION BY product_id)`. Then
join to `products`, keep rows where line revenue exceeds the average, and group by category.
--- solution
WITH lines AS (
  SELECT product_id,
         quantity * unit_price * (1 - discount) AS line_revenue,
         AVG(quantity * unit_price * (1 - discount)) OVER (PARTITION BY product_id) AS product_avg
  FROM order_items
)
SELECT p.category, COUNT(*) AS lines_above_avg
FROM lines l
JOIN products p ON p.product_id = l.product_id
WHERE l.line_revenue > l.product_avg
GROUP BY p.category
ORDER BY p.category;
--- explain
The window computes every product's average in one pass over `order_items`. The correlated version returns the
same counts but recomputes an average for each of the 5,167 lines.
```

## Check your understanding

```check
You need customers who have **never** placed a Store order. Which query is correct even when `orders.customer_id`
could contain NULLs?
- [ ] `WHERE customer_id NOT IN (SELECT customer_id FROM orders WHERE channel = 'Store')`
- [x] `WHERE NOT EXISTS (SELECT 1 FROM orders o WHERE o.customer_id = c.customer_id AND o.channel = 'Store')`
- [ ] `JOIN orders o ON o.customer_id = c.customer_id WHERE o.channel <> 'Store'`
- [ ] `WHERE customer_id <> ALL (SELECT DISTINCT channel FROM orders)`
> NOT IN returns nothing if the subquery contains a NULL. The JOIN option keeps customers who have any non-Store
> order, even if they also shopped in a store. NOT EXISTS is the reliable anti-join.
```

```check
You combine 2024 orders from one table and 2025 orders from another, with no overlap possible. Which is better?
- [ ] `UNION`, because it is the standard operator
- [x] `UNION ALL`, because no duplicates can exist and it skips the deduplication step
- [ ] `FULL OUTER JOIN`
- [ ] `INTERSECT`
> UNION removes duplicates by sorting or hashing every row. When the parts cannot overlap that work is wasted.
```

```check
`SELECT region, COUNT(*) FROM huge_events GROUP BY region LIMIT 5;` runs for minutes. Why does LIMIT not help?
- [ ] LIMIT is ignored when GROUP BY is present
- [x] Every row must be read and grouped before the first five groups can be returned
- [ ] LIMIT only works with ORDER BY
- [ ] LIMIT 5 reads five rows per region
> LIMIT is applied at the end. With aggregation, the full input is processed first. Filter the rows (for example
> by date) to make it cheaper.
```

## Key takeaways

- Filter as early as possible, especially on partition and indexed columns, and name only the columns you need.
- Use `EXISTS`/`IN` for "has at least one" and `NOT EXISTS` for "has none"; avoid JOIN plus DISTINCT.
- Prefer `UNION ALL`; pre-aggregate each side before joining.
- Replace correlated subqueries on big tables with window functions or joins to aggregates.
- `LIMIT` is for looking, not for making heavy queries cheap.
