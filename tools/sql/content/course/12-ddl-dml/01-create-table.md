---
title: CREATE TABLE and data types
minutes: 35
job: Analysts create tables to load a target sheet from finance, save a cleaned extract, or store a summary that a dashboard reads every morning.
objectives:
  - Write a CREATE TABLE statement with sensible column names and types
  - Choose the right data type for money, counts, text, dates and flags in SQLite, PostgreSQL, SQL Server and MySQL
  - Create a table from a query with CREATE TABLE AS
  - Change an existing table with ALTER TABLE and remove it with DROP TABLE
review: CREATE TABLE defines columns and types; use exact DECIMAL types for money in server databases, and remember that CREATE TABLE AS copies data but not keys or constraints.
---

Finance emails you a spreadsheet of 2026 revenue targets per region and asks for a weekly "actual vs target"
report. The targets are not in the database, so you need somewhere to put them. Until now you have only read
tables. This module is about creating tables and changing the data inside them, starting with `CREATE TABLE`.

## Why an analyst creates tables

Most analysts do not design the production database, but they create tables all the time:

- **Lookup and target tables**: targets, a mapping of old city spellings to new ones, a holiday calendar.
- **Scratch and staging tables**: a cleaned copy of a messy extract that several later queries reuse.
- **Summary tables**: a pre-aggregated table that a dashboard reads instead of scanning millions of rows.

At work you usually do this in a schema set aside for analysts (often named `analytics`, `sandbox` or
`scratch`), not in the production tables.

## The shape of CREATE TABLE

A `CREATE TABLE` statement names the table, then lists each column with a data type, separated by commas.

```sql Create, fill and read a targets table
CREATE TABLE region_targets (
  region       TEXT    NOT NULL,
  target_year  INTEGER NOT NULL,
  target_inr   REAL    NOT NULL
);

INSERT INTO region_targets (region, target_year, target_inr) VALUES
  ('North', 2026, 2500000),
  ('South', 2026, 4000000),
  ('West',  2026, 4200000),
  ('East',  2026,  900000);

SELECT region, target_year, target_inr
FROM region_targets
ORDER BY target_inr DESC;
```

The result has one row per region. In this course every runnable block starts from a fresh copy of the
database, so the table exists only while this block runs. That is why each block creates, fills and reads its
table in one go. In a real database the table stays until someone drops it.

`NOT NULL` is a constraint: it rejects rows with a missing value. The next lesson covers constraints in detail.
`INSERT` gets its own lesson too; here it only puts a few rows in so you can see the table.

> [!tip] Name columns for the people who read them
> Use lowercase `snake_case`, no spaces, and put the unit in the name when it is not obvious: `target_inr`,
> `duration_days`, `discount_pct`. Avoid reserved words such as `order`, `date`, `user` and `group` as column
> names; they force you to quote the name forever.

## Data types: what each database offers

A data type says what kind of value a column holds. It controls which values are allowed, how they sort and
compare, which functions work on them and how much space they take. The names differ by database:

| Kind of value | SQLite (this course) | PostgreSQL | SQL Server | MySQL |
|---|---|---|---|---|
| Whole numbers | `INTEGER` | `INTEGER`, `BIGINT` | `INT`, `BIGINT` | `INT`, `BIGINT` |
| Exact decimals (money) | no exact type; `NUMERIC` stores REAL or INTEGER | `NUMERIC(12,2)` | `DECIMAL(12,2)` | `DECIMAL(12,2)` |
| Approximate decimals | `REAL` | `DOUBLE PRECISION`, `REAL` | `FLOAT`, `REAL` | `DOUBLE`, `FLOAT` |
| Text | `TEXT` | `TEXT`, `VARCHAR(n)` | `NVARCHAR(n)`, `VARCHAR(n)` | `VARCHAR(n)`, `TEXT` |
| Date | `TEXT` as `'YYYY-MM-DD'` | `DATE` | `DATE` | `DATE` |
| Date and time | `TEXT` as `'YYYY-MM-DD HH:MM:SS'` | `TIMESTAMP`, `TIMESTAMPTZ` | `DATETIME2`, `DATETIMEOFFSET` | `DATETIME`, `TIMESTAMP` |
| True / false | `INTEGER` 0 or 1 | `BOOLEAN` | `BIT` | `BOOLEAN` (stored as `TINYINT(1)`) |

`NUMERIC(12,2)` means up to 12 digits in total, 2 of them after the decimal point, so values up to
9,999,999,999.99. `DECIMAL` and `NUMERIC` are synonyms in PostgreSQL, SQL Server and MySQL.

## SQLite is flexible about types

PostgreSQL, SQL Server and MySQL enforce the declared type: putting `'abc'` into an `INTEGER` column fails.
SQLite uses **type affinity** instead. The declared type is a preference: SQLite converts a value when it can
and otherwise stores it as given. It has five storage classes: `NULL`, `INTEGER`, `REAL`, `TEXT` and `BLOB`.

```sql What SQLite actually stored
CREATE TABLE type_demo (
  qty      INTEGER,
  price    REAL,
  code     TEXT,
  amount   DECIMAL(10,2),
  city     VARCHAR(5)
);

INSERT INTO type_demo VALUES ('12', '3.5', 42, '19.90', 'Thiruvananthapuram');

SELECT typeof(qty)    AS qty_type,
       typeof(price)  AS price_type,
       typeof(code)   AS code_type,
       typeof(amount) AS amount_type,
       amount,
       city
FROM type_demo;
```

The text `'12'` became an integer, `42` became text, and `'19.90'` became the floating-point number `19.9`.
`VARCHAR(5)` did not stop an 18-character city. PostgreSQL and SQL Server would reject that value, and MySQL
rejects it in its default strict mode.

SQLite does accept `DECIMAL(10,2)` as a type name, which is why scripts written for other databases often run
here, but it does not store an exact decimal. SQLite 3.37 and later also offer `STRICT` tables, which enforce
types the way other databases do:

```sql error A STRICT table rejects the wrong type
CREATE TABLE strict_demo (qty INTEGER) STRICT;
INSERT INTO strict_demo VALUES ('twelve');
```

## Money needs an exact type

`REAL`, `FLOAT` and `DOUBLE` store binary approximations. Most decimal fractions, such as 0.1, cannot be stored
exactly, so small errors appear and can break equality tests and reconciliations:

```sql Floating-point arithmetic is approximate
SELECT 0.1 + 0.2        AS sum_of_floats,
       0.1 + 0.2 = 0.3  AS equals_point_three;
```

`equals_point_three` is `0` (false). In a ledger with millions of rows those tiny errors can add up to a
visible difference against the finance system. In PostgreSQL, SQL Server and MySQL, store money as
`DECIMAL(p,s)` / `NUMERIC(p,s)`, which store exact decimal digits. In SQLite, the usual choices are storing
whole paise as `INTEGER` (₹199.50 becomes 19950) or accepting `REAL` and rounding when you report, which is
what the Brightcart database does.

```postgres
CREATE TABLE region_targets (
  region       VARCHAR(20)   NOT NULL,
  target_year  SMALLINT      NOT NULL,
  target_inr   NUMERIC(14,2) NOT NULL,
  loaded_at    TIMESTAMPTZ   NOT NULL DEFAULT now()
);
```

```tsql
CREATE TABLE dbo.region_targets (
  region       NVARCHAR(20)  NOT NULL,
  target_year  SMALLINT      NOT NULL,
  target_inr   DECIMAL(14,2) NOT NULL,
  loaded_at    DATETIME2     NOT NULL DEFAULT SYSDATETIME()
);
```

> [!mistake] Storing money in FLOAT or REAL on a server database
> `FLOAT` looks like the natural type for rupees and paise, but it is approximate. Totals drift by fractions of
> a paisa and `WHERE amount = 199.90` can miss rows. Use `DECIMAL(p,s)` for currency in PostgreSQL, SQL Server
> and MySQL. Avoid SQL Server's `MONEY` type too: it has fixed 4-decimal precision and rounding surprises in
> division.

## Create a table from a query

`CREATE TABLE ... AS SELECT` (often called CTAS) creates a table and fills it with the result of a query in one
statement. Analysts use it to save an expensive result so later queries can read it quickly.

```sql Save 2025 revenue by category as a table
CREATE TABLE category_revenue_2025 AS
SELECT p.category,
       ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount)), 2) AS revenue
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
JOIN products p    ON p.product_id = oi.product_id
WHERE o.status <> 'Cancelled'
  AND o.order_date >= '2025-01-01'
  AND o.order_date <  '2026-01-01'
GROUP BY p.category;

SELECT category, revenue
FROM category_revenue_2025
ORDER BY revenue DESC;
```

The new table has one row per category. It is a snapshot: if more 2025 orders arrive tomorrow, the table does
not change. CTAS copies column names and data, but not primary keys, foreign keys, `UNIQUE`, `CHECK` or
indexes, and in SQLite a calculated column may get no declared type at all. You can see what SQLite created by
reading the stored definition:

```sql The definition CTAS produced
CREATE TABLE products_copy AS
SELECT * FROM products;

SELECT sql
FROM sqlite_master
WHERE name = 'products_copy';
```

`product_id` is now plain `INT`, no longer the `INTEGER PRIMARY KEY` of the original, and every `NOT NULL` is
gone.

> [!dialect] CTAS and temporary tables in other databases
> PostgreSQL and MySQL support `CREATE TABLE ... AS SELECT`. SQL Server uses `SELECT ... INTO` instead.
> Temporary tables, dropped automatically when your session ends, are `CREATE TEMP TABLE` in SQLite and
> PostgreSQL, `CREATE TEMPORARY TABLE` in MySQL, and a name starting with `#` in SQL Server.

```tsql
SELECT category, SUM(revenue) AS revenue
INTO #category_revenue        -- # = temporary table for this session
FROM dbo.sales
GROUP BY category;
```

## Change a table with ALTER TABLE

`ALTER TABLE` changes a table that already holds data, so you do not need to drop and rebuild it.

```sql Add, rename and drop columns
CREATE TABLE store_list AS
SELECT store_id, store_name, city, region, opened_date
FROM stores;

ALTER TABLE store_list ADD COLUMN sq_feet INTEGER;
ALTER TABLE store_list RENAME COLUMN opened_date TO opened_on;
ALTER TABLE store_list DROP COLUMN city;

SELECT *
FROM store_list
LIMIT 5;
```

A new column is `NULL` in existing rows unless you give it a `DEFAULT`. SQLite supports adding, renaming and
dropping columns and renaming the table (`ALTER TABLE store_list RENAME TO store_master`). It cannot change a
column's type or add a constraint to an existing column; for that you create a new table, copy the data and
swap the names. Server databases can change a type in place:

```postgres
ALTER TABLE store_list ALTER COLUMN sq_feet TYPE NUMERIC(10,1);
```

```tsql
ALTER TABLE dbo.store_list ADD sq_feet INT;              -- no COLUMN keyword
ALTER TABLE dbo.store_list ALTER COLUMN sq_feet DECIMAL(10,1);
EXEC sp_rename 'dbo.store_list.opened_date', 'opened_on', 'COLUMN';
```

```mysql
ALTER TABLE store_list MODIFY COLUMN sq_feet DECIMAL(10,1);
```

## Remove a table with DROP TABLE

`DROP TABLE store_list;` deletes the table and all its rows. There is no undo outside a transaction, so check
the name twice. `DROP TABLE IF EXISTS store_list;` does nothing instead of failing when the table is missing,
which makes rerunnable scripts possible. It works in SQLite, PostgreSQL, MySQL and SQL Server 2016 or later.

> [!warning] DROP is permanent
> Never drop or alter a table you did not create unless the owner agrees. Analysts break dashboards most
> often by renaming a column that a report depends on.

## Practice

```exercise
title: Store sales targets
ordered: false
Create a table named `store_targets` with columns `store_id` (INTEGER), `target_month` (TEXT) and
`target_inr` (REAL). Insert three rows: store 1, `'2026-01'`, 450000; store 2, `'2026-01'`, 380000;
store 3, `'2026-01'`, 410000. Then return `store_id`, `target_month` and `target_inr` from your table.
--- hint
Write `CREATE TABLE store_targets (...)`, then one `INSERT INTO store_targets (...) VALUES (...), (...), (...);`,
then a `SELECT` from the new table, all in one editor run.
--- starter
CREATE TABLE store_targets (
  store_id     INTEGER,
  target_month TEXT,
  target_inr   REAL
);

SELECT store_id, target_month, target_inr
FROM store_targets;
--- solution
CREATE TABLE store_targets (
  store_id     INTEGER,
  target_month TEXT,
  target_inr   REAL
);

INSERT INTO store_targets (store_id, target_month, target_inr) VALUES
  (1, '2026-01', 450000),
  (2, '2026-01', 380000),
  (3, '2026-01', 410000);

SELECT store_id, target_month, target_inr
FROM store_targets;
--- explain
The CREATE statement defines the columns; the INSERT adds three rows in one statement; the final SELECT is the
result the editor shows.
```

```exercise
title: Snapshot of department budgets
ordered: true
Use `CREATE TABLE ... AS SELECT` to create a table named `dept_budget_2026` from `departments` with the columns
`department_name` and `monthly_budget`, where `monthly_budget` is `annual_budget / 12` rounded to 2 decimals.
Then return both columns from the new table, largest `monthly_budget` first, ties broken by `department_name`.
--- hint
`CREATE TABLE dept_budget_2026 AS SELECT department_name, ROUND(annual_budget / 12, 2) AS monthly_budget FROM departments;`
then select from the new table with `ORDER BY monthly_budget DESC, department_name`.
--- solution
CREATE TABLE dept_budget_2026 AS
SELECT department_name,
       ROUND(annual_budget / 12, 2) AS monthly_budget
FROM departments;

SELECT department_name, monthly_budget
FROM dept_budget_2026
ORDER BY monthly_budget DESC, department_name;
--- explain
The alias in the CTAS query becomes the column name in the new table. `annual_budget` is REAL, so dividing by 12
keeps the decimals.
```

```exercise
title: Add a flagship flag
ordered: false
Create a table `store_flags` from `stores` with the columns `store_id`, `store_name` and `region`. Add a column
`is_flagship` of type INTEGER that is NOT NULL with a DEFAULT of 0. Then return `store_id`, `store_name`,
`region` and `is_flagship` for the stores in the **West** region (one row per store).
--- hint
`ALTER TABLE store_flags ADD COLUMN is_flagship INTEGER NOT NULL DEFAULT 0;` fills existing rows with the default.
SQLite only allows `NOT NULL` on a new column when it has a non-NULL default.
--- solution
CREATE TABLE store_flags AS
SELECT store_id, store_name, region
FROM stores;

ALTER TABLE store_flags ADD COLUMN is_flagship INTEGER NOT NULL DEFAULT 0;

SELECT store_id, store_name, region, is_flagship
FROM store_flags
WHERE region = 'West';
--- explain
Adding a column with a DEFAULT gives every existing row that value, so all three West stores show 0. Without
the DEFAULT, a NOT NULL column could not be added to a table that already has rows.
```

## Check your understanding

```check
You need a column for invoice amounts in PostgreSQL. Which type is the best choice?
- [ ] `REAL`
- [ ] `DOUBLE PRECISION`
- [x] `NUMERIC(14,2)`
- [ ] `TEXT`
> NUMERIC stores exact decimal digits, so sums and comparisons of money are exact. REAL and DOUBLE PRECISION are
> binary approximations that drift, and TEXT cannot be summed without casting.
```

```check
You run `CREATE TABLE products_copy AS SELECT * FROM products;`. What does `products_copy` have?
- [ ] An exact copy, including the primary key and all constraints
- [x] The same columns and rows, but no primary key, constraints or indexes
- [ ] Only the column definitions, with no rows
- [ ] A live link that shows new products as they are added
> CTAS copies the data and column names as a snapshot. Keys, constraints and indexes are not copied, and the
> new table does not change when `products` changes.
```

```check
In a normal (non-STRICT) SQLite table, what happens when you insert `'Thiruvananthapuram'` into a `VARCHAR(5)` column?
- [ ] An error: value too long
- [ ] It is truncated to `'Thiru'`
- [x] It is stored in full, because SQLite does not enforce the length
- [ ] It is stored as NULL
> SQLite treats VARCHAR(5) as TEXT affinity and ignores the length. PostgreSQL and SQL Server would raise an
> error, so do not rely on SQLite to catch values that are too long.
```

## Key takeaways

- `CREATE TABLE name (column type constraints, ...)` defines a table; name columns in `snake_case` with units.
- Type names differ by database; SQLite uses flexible type affinity unless the table is `STRICT`.
- Use exact `DECIMAL`/`NUMERIC` for money on server databases, never `FLOAT`.
- `CREATE TABLE ... AS SELECT` saves a snapshot of a result, without keys or constraints.
- `ALTER TABLE` adds, renames and drops columns; `DROP TABLE` is permanent.
