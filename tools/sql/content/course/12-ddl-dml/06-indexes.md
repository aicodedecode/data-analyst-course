---
title: Indexes
minutes: 35
job: When a dashboard query takes minutes, the first question is whether its filters and joins can use an index; analysts propose indexes on their own summary tables and discuss them with engineers for shared ones.
objectives:
  - Explain what an index is and why it speeds up filters, joins and sorts
  - Create single-column, composite, unique, expression and partial indexes
  - Choose the column order of a composite index from the query's filters
  - Explain when an index does not help or makes things worse
review: An index is a sorted copy of some columns that lets the database jump to matching rows instead of scanning the table; a composite index helps only when the query filters on its leading columns.
---

The finance team's ledger report filters `gl_transactions` by account and date, and it gets slower every month
as rows pile up. To answer `WHERE account_id = 4000`, the database reads every row and keeps the matches. An
**index** lets it jump straight to the matching rows, the way a book's index takes you to page 212 without
reading the first 211.

## What an index is

An index is a separate structure, usually a **B-tree**, that stores the values of one or more columns in sorted
order, each with a pointer to its row. Because the values are sorted, the database can find a value, or the
start of a range, in a handful of steps even in a table of millions of rows, then read only the rows it needs.

Without a usable index the database does a **scan**: it reads every row. With one it does a **search** (also
called a seek). The Brightcart database already has a few indexes. You can list them from SQLite's catalog:

```sql Indexes in the course database
SELECT name, tbl_name, sql
FROM sqlite_master
WHERE type = 'index'
ORDER BY tbl_name, name;
```

The `sqlite_autoindex_...` entries were created automatically for `PRIMARY KEY` and `UNIQUE` constraints, so
their `sql` is empty. The four `idx_...` indexes were created explicitly. An `INTEGER PRIMARY KEY` needs no
separate index at all: in SQLite it is the row's own address.

## Seeing whether an index is used

`EXPLAIN QUERY PLAN` shows how SQLite will run a query, without running it. The next module reads plans in
detail; for now look for `SCAN` (read everything) or `SEARCH ... USING INDEX` (jump to matches).

```sql Filter on an indexed column: SEARCH
EXPLAIN QUERY PLAN
SELECT order_id, order_date
FROM orders
WHERE customer_id = 452;
```

```sql Filter on a column without an index: SCAN
EXPLAIN QUERY PLAN
SELECT order_id, order_date
FROM orders
WHERE status = 'Returned';
```

## CREATE INDEX

```sql Add an index, then check the plan again
CREATE INDEX idx_orders_status ON orders (status);

EXPLAIN QUERY PLAN
SELECT order_id, order_date
FROM orders
WHERE status = 'Returned';
```

The same query now reads `SEARCH orders USING INDEX idx_orders_status (status=?)`. The results are identical
with or without the index; only the work done to find them changes. Indexes never change what a query returns.

Name indexes so you can tell what they cover: `idx_<table>_<columns>`. Remove one with
`DROP INDEX idx_orders_status;`.

A `UNIQUE` index also enforces uniqueness, exactly like a `UNIQUE` constraint:

```sql error A unique index rejects a duplicate email
CREATE UNIQUE INDEX idx_customers_email ON customers (email);

INSERT INTO customers (first_name, last_name, email, city, country, signup_date, segment)
VALUES ('Krishna', 'Mehta', 'krishna.mehta1@gmail.com', 'Chennai', 'India', '2026-01-05', 'Consumer');
```

## Composite indexes: column order matters

A **composite** index covers several columns, sorted by the first column, then by the second within each value
of the first, and so on, like a phone book sorted by last name then first name. It can be used for a filter on
the first column, or the first and second, but **not on the second column alone**, just as a phone book cannot
find everyone named "Priya" without reading every page.

```sql Equality on account, range on date: both columns used
CREATE INDEX idx_gl_account_date ON gl_transactions (account_id, txn_date);

EXPLAIN QUERY PLAN
SELECT SUM(amount)
FROM gl_transactions
WHERE account_id = 4000
  AND txn_date >= '2025-01-01';
```

The plan shows `(account_id=? AND txn_date>?)`: the database jumps to account 4000 and, within it, to the first
2025 date. (SQLite prints `>` for both `>` and `>=`.) Now filter on the second column only:

```sql Filter only on the second column: SCAN
CREATE INDEX idx_gl_account_date ON gl_transactions (account_id, txn_date);

EXPLAIN QUERY PLAN
SELECT SUM(amount)
FROM gl_transactions
WHERE txn_date >= '2025-01-01';
```

The index is ignored, because 2025 dates are scattered across every account. The rule of thumb for column order:

1. Columns compared with **equality** (`=`, `IN`) first.
2. Then **one range** column (`>`, `<`, `BETWEEN`), or the column you `ORDER BY`.
3. A column after a range column cannot be used to narrow the search.

```sql The wrong order uses only the date
CREATE INDEX idx_gl_date_account ON gl_transactions (txn_date, account_id);

EXPLAIN QUERY PLAN
SELECT SUM(amount)
FROM gl_transactions
WHERE account_id = 4000
  AND txn_date >= '2025-01-01';
```

With the date first, the plan narrows only by `txn_date>?` and then checks the account of every 2025 row.

## Covering indexes

If an index contains every column a query needs, the database never visits the table: the plan says
`COVERING INDEX`. Adding `amount` to the end of the index makes the ledger query covered:

```sql Every needed column is in the index
CREATE INDEX idx_gl_account_date_amount ON gl_transactions (account_id, txn_date, amount);

EXPLAIN QUERY PLAN
SELECT SUM(amount)
FROM gl_transactions
WHERE account_id = 4000
  AND txn_date >= '2025-01-01';
```

> [!dialect] Clustered indexes and included columns
> In SQL Server, a table's **clustered index** (by default its primary key) is the table itself, stored in key
> order; other indexes are nonclustered and can carry extra columns with `INCLUDE` to cover queries without
> making the key wider. MySQL InnoDB always clusters the table by its primary key. PostgreSQL stores tables
> unordered (a heap) and supports `INCLUDE` from version 11.

```tsql
CREATE NONCLUSTERED INDEX idx_gl_account_date
ON dbo.gl_transactions (account_id, txn_date)
INCLUDE (amount);
```

## Expression and partial indexes

An index on an **expression** helps queries that filter on that same expression. A **partial** index covers
only rows matching a `WHERE`, which keeps it small when you only ever query a slice of the table.

```sql A partial index for the few orders still processing
CREATE INDEX idx_orders_open ON orders (order_date)
WHERE status = 'Processing';

EXPLAIN QUERY PLAN
SELECT order_id, order_date
FROM orders
WHERE status = 'Processing'
  AND order_date >= '2025-12-01';
```

SQLite and PostgreSQL support both kinds (`CREATE INDEX ... ON customers (lower(email))`). SQL Server calls
partial indexes **filtered indexes** and indexes expressions through a computed column. MySQL 8.0.13+ supports
functional indexes but not partial ones.

## When indexes do not help, or hurt

Indexes are not free. Every index is extra storage and must be updated on every `INSERT`, `UPDATE` of its
columns and `DELETE`, so each one slows writes. An index is worth it only when queries use it often enough.

- **Small tables**: scanning 46 products is faster than using an index.
- **Low selectivity**: a column like `channel` with three values, where each value matches a third of the
  table, rarely benefits; reading a third of the rows through an index can cost more than one scan.
- **Queries that wrap the column**: `WHERE date(order_date) = '2025-11-01'` cannot use an index on
  `order_date`. Lesson [Writing index-friendly queries](../13-performance/03-sargable-queries.html) covers this.
- **Write-heavy tables**: a table loaded with millions of rows an hour pays for every index on every insert.
  Bulk loads often drop indexes, load, and recreate them.
- **Duplicates**: an index on `(account_id)` is redundant when `(account_id, txn_date)` exists, because the
  composite index already serves filters on `account_id` alone.

> [!mistake] Indexing every column one by one
> Ten single-column indexes serve a query that filters on two columns at once worse than one composite index
> (SQLite usually uses only one index per table in a query), and every one of them slows every write.
> Look at the queries that actually run (their `WHERE`, `JOIN` and `ORDER BY` columns), then add one well-ordered
> composite index that serves them.

> [!job] Who creates indexes at work
> On production databases, indexes are usually owned by engineers or DBAs. Your job is to notice the slow
> query, show the plan, and propose the index with the column order and the queries it serves. On your own
> analytics tables, you create them yourself. Columnar warehouses such as BigQuery and Snowflake have no
> B-tree indexes; they rely on partitioning and clustering keys instead.

## Practice

```exercise
title: Index the status filter
ordered: false
Create an index named `idx_orders_status` on `orders (status)`. Then run `EXPLAIN QUERY PLAN` on exactly this
query: `SELECT order_id FROM orders WHERE status = 'Returned';`.
--- hint
Put `CREATE INDEX idx_orders_status ON orders (status);` before the `EXPLAIN QUERY PLAN` line, in the same run.
--- starter
EXPLAIN QUERY PLAN
SELECT order_id FROM orders WHERE status = 'Returned';
--- solution
CREATE INDEX idx_orders_status ON orders (status);

EXPLAIN QUERY PLAN
SELECT order_id FROM orders WHERE status = 'Returned';
--- explain
The plan becomes `SEARCH orders USING COVERING INDEX idx_orders_status (status=?)`. It is covering because the
only other column needed, `order_id`, is the rowid, which every SQLite index stores.
```

```exercise
title: Choose the column order
ordered: false
The marketing team runs `SELECT COUNT(*) FROM web_events WHERE event_type = 'purchase' AND event_time >= '2025-11-01';`
many times a day. Create **one** index named `idx_web_events_type_time` on the two filtered columns, in the column order that
lets SQLite narrow the search by **both** conditions, then run `EXPLAIN QUERY PLAN` on exactly that query.
--- hint
Equality columns go first, the range column second.
--- starter
CREATE INDEX idx_web_events_type_time ON web_events (event_time, event_type);

EXPLAIN QUERY PLAN
SELECT COUNT(*) FROM web_events WHERE event_type = 'purchase' AND event_time >= '2025-11-01';
--- solution
CREATE INDEX idx_web_events_type_time ON web_events (event_type, event_time);

EXPLAIN QUERY PLAN
SELECT COUNT(*) FROM web_events WHERE event_type = 'purchase' AND event_time >= '2025-11-01';
--- explain
With `(event_type, event_time)`, the plan reads `(event_type=? AND event_time>?)`: jump to purchases, then to
November within them. The starter's order can only narrow by the range on `event_time` and must check
`event_type` on every row after 1 November.
```

```exercise
title: Which indexes does order_items have?
ordered: true
Using SQLite's catalog table `sqlite_master`, return the `name` and the `sql` of every index on the
`order_items` table, ordered by `name`.
--- hint
Indexes have `type = 'index'`; the table they belong to is in `tbl_name`.
--- solution
SELECT name, sql
FROM sqlite_master
WHERE type = 'index'
  AND tbl_name = 'order_items'
ORDER BY name;
--- explain
`order_items` has indexes on `order_id` and `product_id`, the two columns used to join it to `orders` and
`products`. Indexing foreign key columns used in joins is one of the most common and useful choices. Other
databases expose the same information through `pg_indexes` (PostgreSQL), `sys.indexes` (SQL Server) or
`information_schema.statistics` (MySQL).
```

## Check your understanding

```check
A table has an index on `(region, order_date)`. Which filter can use it to narrow the search?
- [x] `WHERE region = 'South' AND order_date >= '2025-01-01'`
- [ ] `WHERE order_date >= '2025-01-01'`
- [ ] `WHERE channel = 'Online'`
- [ ] `WHERE order_date = '2025-03-01' OR channel = 'Store'`
> A composite index is sorted by its first column. A filter that does not constrain `region` cannot jump into it,
> just as a phone book sorted by last name cannot find a first name quickly.
```

```check
You add an index to `orders`. What happens to the results of existing queries?
- [ ] They may return fewer rows
- [x] Nothing; indexes change how rows are found, never which rows are returned
- [ ] They return rows in index order, guaranteed
- [ ] Queries without the indexed column fail
> Indexes affect performance only. Row order is still guaranteed only by ORDER BY, even if an index often makes
> results come back sorted.
```

```check
Which situation is the **weakest** case for adding an index?
- [ ] Joining `order_items` to `orders` on `order_id` in most reports
- [ ] Filtering a 50-million-row event table by `customer_id`
- [x] Filtering a table that receives millions of inserts an hour by a column with three distinct values
- [ ] Looking up employees by their unique email
> Low selectivity means the index barely narrows the search, and heavy inserts pay the cost of maintaining it on
> every write. The other three are classic, selective, frequently used lookups.
```

## Key takeaways

- An index is a sorted structure that turns a full `SCAN` into a `SEARCH` for matching rows.
- In a composite index, put equality columns first and one range or sort column after them.
- A covering index holds every column a query needs, so the table is never read.
- Indexes cost storage and slow writes; add them for frequent, selective filters and joins.
