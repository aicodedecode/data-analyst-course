---
title: INSERT, UPDATE, DELETE and UPSERT
minutes: 40
job: You load target and mapping tables, fix a mislabeled batch of rows, and refresh summary tables without creating duplicates, all with these four statements.
objectives:
  - Insert rows with VALUES (one or many) and with INSERT ... SELECT
  - Change and remove rows with UPDATE and DELETE, always scoped by WHERE
  - Insert-or-update in one statement with ON CONFLICT, MERGE or ON DUPLICATE KEY UPDATE
  - Return the affected rows with RETURNING (OUTPUT in SQL Server)
review: INSERT adds rows, UPDATE and DELETE change every row their WHERE matches (all rows if there is no WHERE), and an UPSERT inserts new keys and updates existing ones in one statement.
---

Finance sends revised targets every month: some regions change, one region is new. You could delete the old
targets and load the new ones, or update the changed rows and insert the new one. The statements that change
data are called **DML** (data manipulation language): `INSERT`, `UPDATE`, `DELETE` and the combined
insert-or-update called **UPSERT**. `SELECT` only reads; these write, so mistakes are not just wrong results
but wrong data.

## INSERT ... VALUES

List the target columns in parentheses, then one parenthesized row per record. Columns you leave out get their
`DEFAULT`, or `NULL` if they have none.

```sql Insert one row, then several
INSERT INTO departments (department_name, annual_budget, location)
VALUES ('Sustainability', 6000000, 'Pune');

INSERT INTO departments (department_name, annual_budget, location) VALUES
  ('Legal',       7500000, 'Mumbai'),
  ('Procurement', 8200000, 'Pune');

SELECT department_id, department_name, annual_budget, location
FROM departments
ORDER BY department_id DESC
LIMIT 4;
```

`department_id` is an `INTEGER PRIMARY KEY`, so SQLite numbered the new rows 10, 11 and 12. A multi-row
`VALUES` list is one statement: if any row breaks a constraint, none of them is inserted.

> [!tip] Always name the columns
> `INSERT INTO departments VALUES (...)` without a column list depends on the table's column order. When someone
> adds a column later, the insert breaks or, worse, puts values in the wrong columns.

## INSERT ... SELECT

Replace `VALUES` with a query to insert its result. This is how analysts fill summary and staging tables.

```sql Load 2025 top spenders into a table
CREATE TABLE vip_customers (
  customer_id  INTEGER PRIMARY KEY,
  spend_2025   REAL NOT NULL
);

INSERT INTO vip_customers (customer_id, spend_2025)
SELECT o.customer_id,
       ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount)), 2)
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.status <> 'Cancelled'
  AND o.order_date >= '2025-01-01'
  AND o.order_date <  '2026-01-01'
GROUP BY o.customer_id
HAVING SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) >= 150000;

SELECT * FROM vip_customers ORDER BY spend_2025 DESC;
```

The query's columns are matched to the target columns by position, not by name, so the order in `SELECT` must
match the column list.

## UPDATE ... SET ... WHERE

`UPDATE` changes values in existing rows. `SET` says what to change; `WHERE` says which rows.

```sql Raise Books prices by 5%, rounded to the rupee
UPDATE products
SET unit_price = ROUND(unit_price * 1.05)
WHERE category = 'Books';

SELECT product_id, product_name, unit_price
FROM products
WHERE category = 'Books';
```

`SET` can change several columns at once (`SET unit_price = ..., is_active = 0`), and the right side can use
the row's current values. Every expression reads the values from **before** the update.

You can also update from another table. SQLite 3.33+, PostgreSQL and SQL Server support `UPDATE ... FROM`:

```sql Flag products that sold in December 2025
CREATE TABLE product_flags AS
SELECT product_id, product_name, 0 AS sold_dec_2025
FROM products;

UPDATE product_flags
SET sold_dec_2025 = 1
FROM (
  SELECT DISTINCT oi.product_id
  FROM order_items oi
  JOIN orders o ON o.order_id = oi.order_id
  WHERE o.order_date >= '2025-12-01' AND o.order_date < '2026-01-01'
) AS dec_sales
WHERE product_flags.product_id = dec_sales.product_id;

SELECT sold_dec_2025, COUNT(*) AS products
FROM product_flags
GROUP BY sold_dec_2025;
```

## The missing WHERE

Without `WHERE`, `UPDATE` changes **every row** in the table. `changes()` reports how many rows the last
statement touched:

```sql One forgotten line changes the whole catalogue
UPDATE products
SET unit_price = unit_price * 1.10;   -- meant: WHERE category = 'Books'

SELECT changes() AS rows_updated;
```

All 46 products just got 10% more expensive. In a real database there is no undo button unless you were inside
a transaction (next lesson) or someone restores a backup.

> [!mistake] Running UPDATE or DELETE without testing the WHERE first
> Write the change as a `SELECT` with the same `WHERE`, check the row count and a sample of rows, and only then
> turn it into `UPDATE` or `DELETE`. Better still, run it inside `BEGIN` so you can `ROLLBACK`. Many SQL clients
> warn about this, and MySQL's safe-updates mode (on by default in MySQL Workbench) refuses it.

```sql Step 1: preview the rows you are about to change
SELECT COUNT(*) AS rows_to_change
FROM products
WHERE category = 'Books';
```

## DELETE

`DELETE FROM table WHERE condition` removes the matching rows. The same rule applies: no `WHERE` removes
everything.

```sql Remove events logged by a broken tracking tag
DELETE FROM web_events
WHERE event_time < '2025-09-08';

SELECT COUNT(*) AS events_left
FROM web_events;
```

The tracking team reported that the website tag was broken during the first week of September 2025, so those
569 events are removed and 6,746 remain. Notice the half-open condition: the same date-range habits you use in
`SELECT` protect you here, where a wrong boundary deletes real data. To empty a whole table fast, PostgreSQL,
SQL Server and MySQL have `TRUNCATE TABLE name;`. SQLite has no `TRUNCATE`; `DELETE FROM name;` does the same job.

## UPSERT: insert or update in one statement

Back to the revised targets. New keys should be inserted and existing keys updated. Doing that with separate
statements is error-prone; an upsert does it in one. In SQLite and PostgreSQL the syntax is
`INSERT ... ON CONFLICT (key) DO UPDATE`. The conflict target must be a primary key or unique constraint, and
`excluded` refers to the row you tried to insert.

```sql Apply revised targets: update South, add East
CREATE TABLE region_targets (
  region      TEXT PRIMARY KEY,
  target_inr  REAL NOT NULL
);
INSERT INTO region_targets VALUES ('North', 2500000), ('South', 4000000), ('West', 4200000);

INSERT INTO region_targets (region, target_inr) VALUES
  ('South', 4300000),
  ('East',   900000)
ON CONFLICT (region) DO UPDATE
SET target_inr = excluded.target_inr;

SELECT * FROM region_targets ORDER BY region;
```

South changed to 4,300,000, East was added, and North and West were untouched. `DO NOTHING` instead of
`DO UPDATE` skips conflicting rows, which is handy for "insert only what is new". `DO UPDATE` can also combine
old and new values, such as `SET qty = qty + excluded.qty` for stock counts.

> [!warning] INSERT OR REPLACE is not an update
> SQLite's older `INSERT OR REPLACE` (and MySQL's `REPLACE`) deletes the conflicting row and inserts a new one.
> Columns you did not supply are reset to their defaults, and with foreign key cascades the delete can remove
> child rows. Prefer `ON CONFLICT ... DO UPDATE`.

With `INSERT ... SELECT`, SQLite needs a `WHERE` clause before `ON CONFLICT` so it can tell where the query
ends; `WHERE true` is the usual idiom: `INSERT INTO t SELECT ... FROM src WHERE true ON CONFLICT (id) DO NOTHING;`.

> [!dialect] UPSERT across databases
> PostgreSQL supports the same `ON CONFLICT` syntax, and since version 15 also the standard `MERGE`. SQL Server
> uses `MERGE`. MySQL uses `INSERT ... ON DUPLICATE KEY UPDATE`; in MySQL 8.0.20+ refer to the new row through a
> row alias rather than the deprecated `VALUES()` function.

```postgres
MERGE INTO region_targets AS t
USING revised_targets AS s
   ON t.region = s.region
WHEN MATCHED THEN
  UPDATE SET target_inr = s.target_inr
WHEN NOT MATCHED THEN
  INSERT (region, target_inr) VALUES (s.region, s.target_inr);
```

```tsql
MERGE dbo.region_targets AS t
USING dbo.revised_targets AS s
   ON t.region = s.region
WHEN MATCHED THEN
  UPDATE SET target_inr = s.target_inr
WHEN NOT MATCHED BY TARGET THEN
  INSERT (region, target_inr) VALUES (s.region, s.target_inr);   -- MERGE must end with ;
```

```mysql
INSERT INTO region_targets (region, target_inr)
VALUES ('South', 4300000), ('East', 900000) AS new
ON DUPLICATE KEY UPDATE target_inr = new.target_inr;
```

## RETURNING: see what you changed

`RETURNING` makes `INSERT`, `UPDATE` or `DELETE` return the affected rows, including values the database
generated, such as new ids or defaults. SQLite (3.35+) and PostgreSQL support it.

```sql Return the new order line with its generated id and default discount
INSERT INTO order_items (order_id, product_id, quantity, unit_price)
VALUES (2950, 42, 2, 609)
RETURNING order_item_id, order_id, quantity, discount;
```

```sql Return the rows a cancellation update touched
UPDATE orders
SET status = 'Cancelled', ship_date = NULL
WHERE status = 'Processing'
  AND order_date < '2025-12-24'
RETURNING order_id, order_date, status;
```

> [!dialect] RETURNING in other databases
> SQL Server uses `OUTPUT inserted.col` (or `deleted.col` for old values), placed before `VALUES`/`WHERE`.
> MySQL has no `RETURNING`; use `LAST_INSERT_ID()` for the newest auto-increment id.

```tsql
UPDATE dbo.orders
SET status = 'Cancelled'
OUTPUT inserted.order_id, deleted.status AS old_status, inserted.status AS new_status
WHERE status = 'Processing' AND order_date < '2025-12-24';
```

## Practice

```exercise
title: Add two stores
ordered: true
Insert two new stores in one statement: ('Brightcart Lucknow', 'Lucknow', 'North', '2026-02-01') and
('Brightcart Indore', 'Indore', 'West', '2026-03-15') into the columns `store_name`, `city`, `region` and
`opened_date` (leave `store_id` and `manager_employee_id` out). Then return `store_id`, `store_name` and `region`
for every store opened in 2026, ordered by `store_id`.
--- hint
One `INSERT INTO stores (store_name, city, region, opened_date) VALUES (...), (...);`, then a SELECT with
`WHERE opened_date >= '2026-01-01'`.
--- starter
INSERT INTO stores (store_name, city, region, opened_date) VALUES
  ('Brightcart Lucknow', 'Lucknow', 'North', '2026-02-01');

SELECT store_id, store_name, region
FROM stores
WHERE opened_date >= '2026-01-01'
ORDER BY store_id;
--- solution
INSERT INTO stores (store_name, city, region, opened_date) VALUES
  ('Brightcart Lucknow', 'Lucknow', 'North', '2026-02-01'),
  ('Brightcart Indore',  'Indore',  'West',  '2026-03-15');

SELECT store_id, store_name, region
FROM stores
WHERE opened_date >= '2026-01-01'
ORDER BY store_id;
--- explain
The new rows get store_id 11 and 12 automatically. `manager_employee_id` has no default, so it is NULL for both.
```

```exercise
title: A price cut on premium electronics
ordered: true
Cut the price of every **active** Electronics product priced **above 20000** by 15%, rounded to the nearest
rupee (`ROUND(unit_price * 0.85)`). Leave every other product unchanged. Then return `product_id`,
`product_name` and `unit_price` for **all** Electronics products, ordered by `product_id`.
--- hint
Three conditions in the WHERE: `category = 'Electronics'`, `unit_price > 20000` and `is_active = 1`. Preview them
with a SELECT before you turn it into an UPDATE.
--- starter
SELECT product_id, product_name, unit_price
FROM products
WHERE category = 'Electronics'
ORDER BY product_id;
--- solution
UPDATE products
SET unit_price = ROUND(unit_price * 0.85)
WHERE category = 'Electronics'
  AND unit_price > 20000
  AND is_active = 1;

SELECT product_id, product_name, unit_price
FROM products
WHERE category = 'Electronics'
ORDER BY product_id;
--- explain
Only products 3 and 4 match all three conditions; the rest of the Electronics list keeps its old prices. No
discontinued product is above 20000 today, but keeping `is_active = 1` makes the statement match the request
even after the catalogue changes.
```

```exercise
title: Upsert stock counts
ordered: true
Create `stock` with `product_id` INTEGER PRIMARY KEY and `units` INTEGER NOT NULL, and insert (1, 20), (2, 5)
and (3, 0). A delivery arrives: 10 units of product 2, 8 units of product 3 and 12 units of product 4. In one
`INSERT ... ON CONFLICT` statement, add the delivered units to existing rows and insert rows for new products.
Return `product_id` and `units` for all rows, ordered by `product_id`.
--- hint
`ON CONFLICT (product_id) DO UPDATE SET units = units + excluded.units`. Inside DO UPDATE, `units` is the
current value and `excluded.units` the incoming one.
--- starter
CREATE TABLE stock (
  product_id INTEGER PRIMARY KEY,
  units      INTEGER NOT NULL
);
INSERT INTO stock VALUES (1, 20), (2, 5), (3, 0);

SELECT product_id, units FROM stock ORDER BY product_id;
--- solution
CREATE TABLE stock (
  product_id INTEGER PRIMARY KEY,
  units      INTEGER NOT NULL
);
INSERT INTO stock VALUES (1, 20), (2, 5), (3, 0);

INSERT INTO stock (product_id, units) VALUES (2, 10), (3, 8), (4, 12)
ON CONFLICT (product_id) DO UPDATE
SET units = units + excluded.units;

SELECT product_id, units FROM stock ORDER BY product_id;
--- explain
Products 2 and 3 conflict on the primary key, so their units are increased to 15 and 8. Product 4 is new and is
inserted with 12. Product 1 is untouched.
```

## Check your understanding

```check
What does `UPDATE customers SET segment = 'Corporate';` do?
- [ ] Nothing, because UPDATE requires a WHERE clause
- [ ] Updates only the first row
- [x] Sets segment to Corporate for every customer
- [ ] Returns an error unless a transaction is open
> Without WHERE, UPDATE applies to every row. The database will not stop you, which is why you preview with a
> SELECT using the same WHERE first.
```

```check
`region_targets` has `region` as its primary key and contains ('South', 4000000). What is South's target after
`INSERT INTO region_targets VALUES ('South', 4300000) ON CONFLICT (region) DO NOTHING;`?
- [x] 4000000
- [ ] 4300000
- [ ] Two rows for South, one with each value
- [ ] The statement fails with a UNIQUE error
> DO NOTHING skips the conflicting row silently. To overwrite the value you need `DO UPDATE SET target_inr = excluded.target_inr`.
```

```check
You need to apply a monthly upsert in SQL Server. Which statement do you use?
- [ ] `INSERT ... ON CONFLICT DO UPDATE`
- [x] `MERGE ... WHEN MATCHED THEN UPDATE ... WHEN NOT MATCHED THEN INSERT`
- [ ] `INSERT ... ON DUPLICATE KEY UPDATE`
- [ ] `INSERT OR REPLACE`
> SQL Server uses MERGE. ON CONFLICT is SQLite and PostgreSQL, ON DUPLICATE KEY UPDATE is MySQL, and INSERT OR
> REPLACE is a SQLite-only form that deletes and reinserts.
```

## Key takeaways

- Name the columns in every `INSERT`; use `INSERT ... SELECT` to load query results.
- `UPDATE` and `DELETE` affect every row their `WHERE` matches, and every row when `WHERE` is missing.
- Preview changes with a `SELECT` using the same `WHERE`, ideally inside a transaction.
- Upsert with `ON CONFLICT` (SQLite, PostgreSQL), `MERGE` (SQL Server, PostgreSQL 15+) or `ON DUPLICATE KEY UPDATE` (MySQL).
- `RETURNING` (or `OUTPUT` in SQL Server) shows exactly which rows changed.
