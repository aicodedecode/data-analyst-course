---
title: Writing index-friendly queries
minutes: 35
job: The most common reason an analyst's query ignores a perfectly good index is a function or calculation wrapped around the filtered column; rewriting the filter is free and often makes a query 100 times faster.
objectives:
  - Define a sargable predicate and recognize filters that prevent index use
  - Rewrite date functions on columns as half-open ranges
  - Move arithmetic and functions from the column to the constant side
  - Explain why leading wildcards and implicit type conversions cause scans
review: Keep the indexed column bare on one side of the comparison (no functions, arithmetic or casts on it) so the database can search the index instead of scanning.
---

The web team's "events this month" query takes 40 seconds on the production clickstream, even though
`event_time` has an index. The filter is `WHERE strftime('%Y-%m', event_time) = '2025-11'`. The index is fine;
the filter hides the column from it. This lesson shows how to write filters that indexes can use.

## Sargable predicates

A predicate (a condition in `WHERE` or `JOIN ... ON`) is **sargable**, from "Search ARGument ABLE", when the
database can use an index to find the matching rows. The rule behind it is simple: an index stores the column's
**raw values** in sorted order. If your condition compares the raw column with a value, the database can jump
to that value in the index. If it compares `some_function(column)`, the index is sorted by the wrong thing, so
the database must compute the function for every row: a scan.

| Not sargable | Sargable rewrite |
|---|---|
| `WHERE date(event_time) = '2025-11-15'` | `WHERE event_time >= '2025-11-15' AND event_time < '2025-11-16'` |
| `WHERE strftime('%Y', order_date) = '2025'` | `WHERE order_date >= '2025-01-01' AND order_date < '2026-01-01'` |
| `WHERE customer_id + 1 = 43` | `WHERE customer_id = 42` |
| `WHERE unit_price * 1.18 > 25000` | `WHERE unit_price > 25000 / 1.18` |
| `WHERE COALESCE(region, 'Unknown') = 'West'` | `WHERE region = 'West'` |
| `WHERE LOWER(email) = 'a@b.com'` | store emails normalized, or index `LOWER(email)` |
| `WHERE name LIKE '%shah'` | no simple rewrite: see below |

## Functions on date columns

Truncating a date column to a month or year is the classic case. Compare the two plans:

```sql Function on the column: the whole index is scanned
EXPLAIN QUERY PLAN
SELECT COUNT(*)
FROM web_events
WHERE strftime('%Y-%m', event_time) = '2025-11';
```

```sql Half-open range on the raw column: a SEARCH
EXPLAIN QUERY PLAN
SELECT COUNT(*)
FROM web_events
WHERE event_time >= '2025-11-01'
  AND event_time <  '2025-12-01';
```

The first plan reads `SCAN web_events USING COVERING INDEX`: it walks every entry of the index and computes
`strftime` on each one, because the index is smaller than the table. The second reads `SEARCH ... (event_time>?
AND event_time<?)`: it jumps to 1 November and stops at 1 December. Both return the same count:

```sql Same answer, different amount of work
SELECT
  (SELECT COUNT(*) FROM web_events
   WHERE strftime('%Y-%m', event_time) = '2025-11')              AS with_function,
  (SELECT COUNT(*) FROM web_events
   WHERE event_time >= '2025-11-01' AND event_time < '2025-12-01') AS with_range;
```

The half-open range (`>=` the first moment, `<` the first moment of the next period) also handles time parts
correctly, which `BETWEEN '2025-11-01' AND '2025-11-30'` does not.

> [!dialect] The same rule in other databases
> `YEAR(order_date) = 2025` (SQL Server, MySQL), `EXTRACT(YEAR FROM order_date) = 2025` and
> `date_trunc('month', order_date) = '2025-11-01'` (PostgreSQL) all hide the column. Use the range. One exception
> worth knowing: SQL Server can still seek on `CAST(order_datetime AS DATE) = '2025-11-15'`, but the range is
> portable and never wrong.

```tsql
-- Not sargable
SELECT COUNT(*) FROM dbo.orders WHERE YEAR(order_date) = 2025;
-- Sargable
SELECT COUNT(*) FROM dbo.orders WHERE order_date >= '2025-01-01' AND order_date < '2026-01-01';
```

## Arithmetic on the column

Do the arithmetic on the constant side instead. The two queries below are equivalent, but only the second can
use `idx_orders_customer`:

```sql Arithmetic on the column: SCAN
EXPLAIN QUERY PLAN
SELECT order_id FROM orders WHERE customer_id + 1 = 43;
```

```sql Arithmetic on the constant: SEARCH
EXPLAIN QUERY PLAN
SELECT order_id FROM orders WHERE customer_id = 43 - 1;
```

The same applies to `COALESCE(customer_id, 0) = 42` or `customer_id * 1 = 42`. Optimizers do not solve
equations for you, so a column wrapped in anything is treated as a new, unindexed expression.

> [!mistake] Wrapping the column "to be safe"
> `WHERE TRIM(UPPER(status)) = 'CANCELLED'` feels defensive, but it disables the index on every run. Clean the
> data once (or in a view or staging table), then filter on the raw column. If you truly need the expression,
> create an index on that exact expression, as shown in [Indexes](../12-ddl-dml/06-indexes.html).

## Text patterns and leading wildcards

An index on `last_name` is sorted alphabetically, like a dictionary. `LIKE 'Sh%'` (a fixed prefix) can jump to
"Sh" in the dictionary. `LIKE '%ah'` (a leading wildcard) could be anywhere, so it must check every row.

SQLite adds a twist: its `LIKE` is case-insensitive, so an ordinary (case-sensitive) index cannot serve it. An
index declared `COLLATE NOCASE` can:

```sql Prefix LIKE with a NOCASE index: SEARCH
CREATE INDEX idx_customers_last_nocase ON customers (last_name COLLATE NOCASE);

EXPLAIN QUERY PLAN
SELECT customer_id, first_name, last_name
FROM customers
WHERE last_name LIKE 'Sh%';
```

```sql Leading wildcard: SCAN, whatever the index
CREATE INDEX idx_customers_last_nocase ON customers (last_name COLLATE NOCASE);

EXPLAIN QUERY PLAN
SELECT customer_id, first_name, last_name
FROM customers
WHERE last_name LIKE '%ah';
```

When you must search inside text often (for example by email domain), the fix is in the data design: store the
part you search in its own column and index it, or use the database's full-text search (`FTS5` in SQLite,
`tsvector` and GIN indexes or `pg_trgm` in PostgreSQL, full-text indexes in SQL Server and MySQL).

> [!dialect] Prefix searches elsewhere
> SQL Server and MySQL use an index for `LIKE 'Sh%'` directly. PostgreSQL can, but only when the index uses the
> `C` collation or the `text_pattern_ops` operator class; `ILIKE` needs a trigram index (`pg_trgm`).

## Implicit type conversions

When the two sides of a comparison have different types, the database converts one of them. If it converts the
**column**, the index cannot be used, and the meaning can change too.

```sql A cast on the column changes both the plan and the result
CREATE TABLE sku_codes (code TEXT);
CREATE INDEX idx_sku_codes_code ON sku_codes (code);
INSERT INTO sku_codes VALUES ('123'), ('0123'), ('456');

SELECT 'code = 123' AS filter, COUNT(*) AS matches
FROM sku_codes WHERE code = 123
UNION ALL
SELECT 'CAST(code AS INTEGER) = 123', COUNT(*)
FROM sku_codes WHERE CAST(code AS INTEGER) = 123;
```

With `code = 123`, SQLite converts the **constant** to text (the column's affinity wins), uses the index and
matches only `'123'`. With the cast on the column, every row is converted, the index is skipped and `'0123'`
matches as well. Write the constant in the column's own type: `WHERE code = '123'`.

> [!dialect] Implicit conversions in server databases
> **SQL Server**: comparing a `VARCHAR` column with an `NVARCHAR` value (`N'...'`, or a parameter typed as
> nvarchar by an application or BI tool) or with a number converts the column; the plan shows
> `CONVERT_IMPLICIT` and a warning, and often a scan. Comparing a `VARCHAR` column with an `INT` also fails with
> a conversion error if any value is not numeric. **MySQL**: a string column compared with a number is converted
> row by row and cannot use its index. **PostgreSQL** refuses `text = integer` outright with an error, which
> forces you to fix the type.

## Other patterns worth knowing

- `OR` across **different** columns (`WHERE event_time >= '2025-11-01' OR customer_id = 5`) often forces a scan,
  because no single index serves both. A `UNION ALL` of two sargable queries can help when each side is
  selective (careful with rows matching both).
- `IN (list)` and `OR` on the **same** column are sargable: `customer_id IN (42, 99)` uses the index.
- `IS NULL` can use an index in SQLite, PostgreSQL, SQL Server and MySQL.
- `<>` and `NOT IN` match most of the table, so a scan is usually right anyway.

## Practice

```exercise
title: Orders in 2024 by channel
ordered: true
A colleague counts 2024 orders per channel with `WHERE strftime('%Y', order_date) = '2024'`, which cannot use an
index on `order_date`. Write the filter as a half-open range on the raw column instead. Return `channel` and
`orders` (the number of orders placed in 2024), one row per channel, ordered by `channel`.
--- hint
The year 2024 is `order_date >= '2024-01-01' AND order_date < '2025-01-01'`.
--- starter
SELECT channel, COUNT(*) AS orders
FROM orders
-- WHERE: a half-open range on order_date for 2024
GROUP BY channel
ORDER BY channel;
--- solution
SELECT channel, COUNT(*) AS orders
FROM orders
WHERE order_date >= '2024-01-01'
  AND order_date <  '2025-01-01'
GROUP BY channel
ORDER BY channel;
--- explain
The counts are the same as with `strftime`, but an index on `order_date` can now jump straight to 2024. The range
also stays correct because `order_date` has a time part.
```

```exercise
title: Price including GST
ordered: true
Return `product_name` and `unit_price` for products whose price **including 18% GST** is above 25000, highest
price first. Write the filter so that `unit_price` stands alone on one side of the comparison.
--- hint
`unit_price * 1.18 > 25000` is the same condition as `unit_price > 25000 / 1.18`, with the arithmetic moved to
the constant.
--- starter
SELECT product_name, unit_price
FROM products
WHERE unit_price * 1.18 > 25000
ORDER BY unit_price;
--- solution
SELECT product_name, unit_price
FROM products
WHERE unit_price > 25000 / 1.18
ORDER BY unit_price DESC;
--- explain
`25000 / 1.18` is computed once, and an index on `unit_price` could then be searched for the range. `1.18` makes
the division a decimal division; `25000 / 118 * 100` would truncate in SQLite.
```

```exercise
title: Case-insensitive name lookup
ordered: true
Support agents type last names in lowercase. Create an index named `idx_customers_last_nocase` on
`customers (last_name COLLATE NOCASE)`, then return `customer_id`, `first_name` and `last_name` for customers whose
last name starts with `'sh'` (typed in lowercase, using LIKE), ordered by `customer_id`.
--- hint
`WHERE last_name LIKE 'sh%'` is case-insensitive in SQLite, and the NOCASE index lets it SEARCH. Check with
`EXPLAIN QUERY PLAN`.
--- solution
CREATE INDEX idx_customers_last_nocase ON customers (last_name COLLATE NOCASE);

SELECT customer_id, first_name, last_name
FROM customers
WHERE last_name LIKE 'sh%'
ORDER BY customer_id;
--- explain
A prefix pattern is sargable; the NOCASE collation makes the index sort letters regardless of case, matching how
SQLite's LIKE compares. A pattern starting with `%` could not use this index.
```

## Check your understanding

```check
`orders.order_date` is indexed. Which filter can use the index?
- [ ] `WHERE strftime('%Y-%m', order_date) = '2025-03'`
- [ ] `WHERE date(order_date) = '2025-03-14'`
- [x] `WHERE order_date >= '2025-03-01' AND order_date < '2025-04-01'`
- [ ] `WHERE substr(order_date, 1, 7) = '2025-03'`
> Only the range compares the raw column with constants. The other three compute a new expression from every row,
> which the index on `order_date` does not store.
```

```check
Which filter on an indexed `email` column is **not** sargable, even in SQL Server where LIKE prefixes use indexes?
- [ ] `WHERE email = 'pari.das@example.com'`
- [ ] `WHERE email LIKE 'pari%'`
- [x] `WHERE email LIKE '%@yahoo.in'`
- [ ] `WHERE email IS NULL`
> A leading wildcard means the match could start anywhere in the sorted list, so every entry must be checked.
> Equality, a fixed prefix and IS NULL can all use the index.
```

```check
In SQL Server, `customer_code` is `VARCHAR(20)` and indexed. A BI tool sends `WHERE customer_code = N'C1042'`. The
plan shows `CONVERT_IMPLICIT` and an index scan. Why?
- [ ] VARCHAR columns cannot be indexed
- [x] The NVARCHAR value forces the VARCHAR column to be converted, which can prevent a seek
- [ ] The N prefix makes the comparison case-insensitive
- [ ] Statistics are out of date
> When types differ, the lower-precedence side (VARCHAR) is converted to the higher one (NVARCHAR). Converting the
> column hides its raw values from the index. Match the parameter type to the column.
```

## Key takeaways

- A predicate is sargable when the indexed column appears bare, compared with a constant or parameter.
- Replace date functions on columns with half-open ranges; move arithmetic to the constant side.
- Prefix patterns can use an index; leading wildcards cannot, so redesign or use full-text search.
- Match constant and parameter types to the column, so the database converts the constant, not the column.
