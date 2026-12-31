---
title: Constraints
minutes: 35
job: Constraints are why you can trust that every order has a real customer and no quantity is negative; when a table lacks them, you write the same rules as data-quality queries.
objectives:
  - Define PRIMARY KEY, FOREIGN KEY, UNIQUE, NOT NULL, CHECK and DEFAULT constraints
  - Predict which inserts a constraint rejects and read the error message
  - Turn on foreign key enforcement in SQLite with PRAGMA foreign_keys
  - Write queries that find rows breaking a rule a constraint would have enforced
review: Constraints make the database reject bad rows at write time; in SQLite, foreign keys are enforced only after PRAGMA foreign_keys = ON.
---

A colleague's dashboard shows revenue for "customer 99999", who does not exist, and an order line with a
quantity of zero. Someone loaded bad rows, and nothing stopped them. **Constraints** are rules attached to a
table that make the database refuse such rows when they are written, so every query you run later can trust
the data.

## The six constraints

| Constraint | Rule it enforces | Brightcart example |
|---|---|---|
| `NOT NULL` | the column must have a value | every order has an `order_date` |
| `UNIQUE` | no two rows share the value | no two employees share an `email` |
| `PRIMARY KEY` | unique and not null; the row's identity | `orders.order_id` |
| `FOREIGN KEY` | the value must exist in another table | `orders.customer_id` must be a real customer |
| `CHECK` | a condition must be true | `order_items.quantity > 0` |
| `DEFAULT` | the value used when an insert leaves the column out | `order_items.discount` defaults to 0 |

`DEFAULT` does not reject anything; it fills a gap. The other five reject rows.

## NOT NULL, DEFAULT and CHECK

Constraints go after the column type (a **column constraint**) or on their own line after the columns (a
**table constraint**, needed when a rule involves more than one column).

```sql Defaults fill columns the insert leaves out
CREATE TABLE promo_codes (
  code          TEXT    NOT NULL,
  pct_off       REAL    NOT NULL CHECK (pct_off > 0 AND pct_off <= 0.5),
  is_active     INTEGER NOT NULL DEFAULT 1,
  valid_from    TEXT    NOT NULL,
  valid_to      TEXT,
  CHECK (valid_to IS NULL OR valid_to > valid_from)
);

INSERT INTO promo_codes (code, pct_off, valid_from) VALUES
  ('DIWALI20', 0.20, '2025-10-15'),
  ('NEWUSER10', 0.10, '2025-01-01');

SELECT * FROM promo_codes;
```

Both rows got `is_active = 1` from the default and `valid_to` is `NULL` because it has no default. Now break
the rules. Each of these blocks is supposed to fail:

```sql error NOT NULL rejects a missing value
CREATE TABLE promo_codes (code TEXT NOT NULL, pct_off REAL NOT NULL);
INSERT INTO promo_codes (code, pct_off) VALUES ('FLASH', NULL);
```

```sql error CHECK rejects a 90% discount
CREATE TABLE promo_codes (
  code    TEXT NOT NULL,
  pct_off REAL NOT NULL CONSTRAINT chk_pct_off CHECK (pct_off > 0 AND pct_off <= 0.5)
);
INSERT INTO promo_codes (code, pct_off) VALUES ('OOPS90', 0.90);
```

The error reads `CHECK constraint failed: chk_pct_off`. Naming a constraint with `CONSTRAINT name` makes errors
far easier to trace than an unnamed condition.

A `CHECK` passes when its condition is true **or NULL**. `CHECK (pct_off > 0)` alone would let a `NULL`
discount through, which is why the column also has `NOT NULL`.

The Brightcart tables have constraints of their own. `order_items.quantity` has `CHECK (quantity > 0)`:

```sql error The real order_items table rejects quantity 0
INSERT INTO order_items (order_id, product_id, quantity, unit_price)
VALUES (1, 28, 0, 2584);
```

## PRIMARY KEY and UNIQUE

A primary key identifies each row. It is unique and, in standard SQL, never `NULL`. A table has at most one
primary key, but it can span several columns (a **composite key**), as in `salary_history`, whose key is
`(employee_id, effective_date)`. `UNIQUE` also forbids duplicates, and a table can have many unique
constraints.

```sql error UNIQUE rejects a second Sales department
INSERT INTO departments (department_name, annual_budget, location)
VALUES ('Sales', 1000000, 'Pune');
```

```sql A composite primary key: one target per store per month
CREATE TABLE store_targets (
  store_id     INTEGER NOT NULL,
  target_month TEXT    NOT NULL,
  target_inr   REAL    NOT NULL,
  PRIMARY KEY (store_id, target_month)
);

INSERT INTO store_targets VALUES
  (1, '2026-01', 450000),
  (1, '2026-02', 470000),
  (2, '2026-01', 380000);

SELECT * FROM store_targets ORDER BY store_id, target_month;
```

Store 1 appears twice and `'2026-01'` appears twice, but each pair is unique. Inserting `(1, '2026-01', ...)`
again would fail. The primary key states the table's grain in a way the database enforces.

In SQLite, a column declared `INTEGER PRIMARY KEY` is filled automatically with the next number when you leave
it out, which is how `order_id` gets new values.

> [!dialect] Auto-numbered keys and NULLs in UNIQUE columns
> PostgreSQL uses `GENERATED ALWAYS AS IDENTITY` (or the older `SERIAL`), SQL Server `IDENTITY(1,1)`, and MySQL
> `AUTO_INCREMENT`. A `UNIQUE` column accepts many `NULL`s in SQLite, PostgreSQL and MySQL, but only **one** in
> SQL Server. SQLite also lets `NULL` into a primary key that is not `INTEGER PRIMARY KEY` (a historical quirk),
> so add `NOT NULL` explicitly.

```postgres
CREATE TABLE promo_codes (
  promo_id  INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  code      VARCHAR(20)  NOT NULL UNIQUE,
  pct_off   NUMERIC(4,2) NOT NULL CHECK (pct_off > 0 AND pct_off <= 0.5)
);
```

```tsql
CREATE TABLE dbo.promo_codes (
  promo_id  INT IDENTITY(1,1) PRIMARY KEY,
  code      NVARCHAR(20) NOT NULL UNIQUE,
  pct_off   DECIMAL(4,2) NOT NULL CHECK (pct_off > 0 AND pct_off <= 0.5)
);
```

## FOREIGN KEY: the value must exist elsewhere

A foreign key says "this column refers to the primary key of that table". `orders.customer_id` references
`customers(customer_id)`, so an order for a customer who does not exist should be refused.

In SQLite there is a catch: foreign keys are **not enforced by default**, for backward compatibility. You turn
enforcement on per connection with `PRAGMA foreign_keys = ON;`. Without it, the bad order goes in:

```sql Without the pragma, an order for customer 99999 is accepted
INSERT INTO orders (customer_id, order_date, status, channel, region)
VALUES (99999, '2026-01-02 10:00:00', 'Processing', 'Online', 'West')
RETURNING order_id, customer_id;
```

```sql error With the pragma on, the same insert fails
PRAGMA foreign_keys = ON;

INSERT INTO orders (customer_id, order_date, status, channel, region)
VALUES (99999, '2026-01-02 10:00:00', 'Processing', 'Online', 'West');
```

A foreign key also protects the other direction: with enforcement on, you cannot delete a customer who still
has orders, because those orders would point at nothing. You choose what should happen instead with
`ON DELETE`:

- `NO ACTION` / `RESTRICT` (the default): refuse the delete.
- `CASCADE`: delete the child rows too.
- `SET NULL`: keep the child rows and set the reference to `NULL`.

```sql ON DELETE CASCADE removes the lines with their order
PRAGMA foreign_keys = ON;

CREATE TABLE carts (
  cart_id     INTEGER PRIMARY KEY,
  customer_id INTEGER NOT NULL
);
CREATE TABLE cart_lines (
  cart_id    INTEGER NOT NULL REFERENCES carts(cart_id) ON DELETE CASCADE,
  product_id INTEGER NOT NULL,
  quantity   INTEGER NOT NULL CHECK (quantity > 0),
  PRIMARY KEY (cart_id, product_id)
);

INSERT INTO carts VALUES (1, 452), (2, 106);
INSERT INTO cart_lines VALUES (1, 28, 1), (1, 42, 2), (2, 6, 1);

DELETE FROM carts WHERE cart_id = 1;

SELECT * FROM cart_lines;
```

Only cart 2's line is left: deleting cart 1 removed its two lines. `CASCADE` is convenient and dangerous; one
delete can remove thousands of rows in other tables.

> [!mistake] Assuming SQLite checks your foreign keys
> A `REFERENCES` clause in SQLite does nothing until `PRAGMA foreign_keys = ON` runs on that connection, and
> many tools never run it. PostgreSQL, SQL Server and MySQL (InnoDB) always enforce declared foreign keys. In any
> database, analytics copies of tables are often loaded without constraints, so check for orphans yourself.

## When constraints are missing: test the rule yourself

Warehouses such as BigQuery and Snowflake accept primary and foreign key declarations but do not enforce them,
and CSV loads often skip constraints for speed. An analyst's version of a constraint is a query that should
return nothing. This finds orders whose customer does not exist (an orphan check for the foreign key):

```sql Orphan check: should return 0
SELECT COUNT(*) AS orphan_orders
FROM orders o
LEFT JOIN customers c ON c.customer_id = o.customer_id
WHERE c.customer_id IS NULL;
```

And this is a uniqueness check, the query version of `UNIQUE`, on the messy CRM export:

```sql Emails that would break a UNIQUE constraint
SELECT LOWER(TRIM(email)) AS email_clean,
       COUNT(*)           AS copies
FROM raw_leads
WHERE email IS NOT NULL
GROUP BY LOWER(TRIM(email))
HAVING COUNT(*) > 1
ORDER BY copies DESC, email_clean
LIMIT 10;
```

A `UNIQUE` constraint on `email` could not be added to `raw_leads` until these duplicates are resolved. You
will meet this kind of check again in [data quality checks](../09-data-cleaning/06-data-quality-checks.html).

> [!job] Constraints you cannot change
> You will rarely add constraints to production tables yourself. You will often be asked "can we trust this
> column?". Answer with the checks above: nulls in required columns, duplicate keys, orphan references and
> values outside a valid range.

## Practice

```exercise
title: A membership plans table
ordered: true
Create a table `plans` with three columns: `plan` (TEXT, NOT NULL, the primary key), `monthly_fee` (REAL, NOT NULL,
with a CHECK that it is greater than 0) and `is_public` (INTEGER, NOT NULL, DEFAULT 1). Then return SQLite's
description of it by running `SELECT name, type, "notnull", dflt_value, pk FROM pragma_table_info('plans');`,
in column order (`ORDER BY cid`).
--- hint
`pragma_table_info('plans')` returns one row per column: its name, declared type, whether it is NOT NULL (1/0),
its default as written, and its position in the primary key. Spell the types exactly: `TEXT`, `REAL`, `INTEGER`.
--- starter
CREATE TABLE plans (
  plan        TEXT,
  monthly_fee REAL,
  is_public   INTEGER
);

SELECT name, type, "notnull", dflt_value, pk
FROM pragma_table_info('plans')
ORDER BY cid;
--- solution
CREATE TABLE plans (
  plan        TEXT    NOT NULL PRIMARY KEY,
  monthly_fee REAL    NOT NULL CHECK (monthly_fee > 0),
  is_public   INTEGER NOT NULL DEFAULT 1
);

SELECT name, type, "notnull", dflt_value, pk
FROM pragma_table_info('plans')
ORDER BY cid;
--- explain
`pk = 1` marks the primary key column, `notnull = 1` the NOT NULL columns, and `dflt_value` shows the default.
Without the explicit NOT NULL, `plan` would show `notnull = 0`, because SQLite does not add it to a TEXT
primary key automatically. CHECK
constraints do not appear in `pragma_table_info`; the full definition is in `sqlite_master.sql`. Other databases
expose the same information in `information_schema.columns`.
```

```exercise
title: Can full names be unique?
ordered: false
A product manager suggests a UNIQUE constraint on `(first_name, last_name)` in `customers` to stop duplicate
sign-ups. Test whether the current data allows it. Return `first_name`, `last_name` and the number of customers
with that name as `copies`, one row per name combination that appears more than once.
--- hint
Group by both name columns and keep the groups with `HAVING COUNT(*) > 1`.
--- starter
SELECT first_name, last_name, COUNT(*) AS copies
FROM customers
GROUP BY first_name, last_name;
--- solution
SELECT first_name, last_name, COUNT(*) AS copies
FROM customers
GROUP BY first_name, last_name
HAVING COUNT(*) > 1;
--- explain
This is the query form of a UNIQUE check. Every row returned would make adding the constraint fail. It
also shows why names make poor keys: different people share names, so a UNIQUE constraint would block real
customers. That is why tables use a surrogate key such as `customer_id`.
```

```exercise
title: Cascade a store deletion
ordered: false
Turn on foreign keys. Create `promo_stores` (`store_id` INTEGER PRIMARY KEY, `store_name` TEXT NOT NULL) and
`store_promos` (`promo_code` TEXT NOT NULL, `store_id` INTEGER NOT NULL referencing `promo_stores(store_id)` with
ON DELETE CASCADE). Insert stores (1, 'Mumbai') and (2, 'Pune'), and promos ('DIWALI20', 1), ('MONSOON15', 1)
and ('PUNE10', 2). Delete store 1, then return `promo_code` and `store_id` of the promos that remain.
--- hint
Start with `PRAGMA foreign_keys = ON;`. The child column is declared
`store_id INTEGER NOT NULL REFERENCES promo_stores(store_id) ON DELETE CASCADE`.
--- starter
PRAGMA foreign_keys = ON;

CREATE TABLE promo_stores (
  store_id   INTEGER PRIMARY KEY,
  store_name TEXT NOT NULL
);
--- solution
PRAGMA foreign_keys = ON;

CREATE TABLE promo_stores (
  store_id   INTEGER PRIMARY KEY,
  store_name TEXT NOT NULL
);
CREATE TABLE store_promos (
  promo_code TEXT    NOT NULL,
  store_id   INTEGER NOT NULL REFERENCES promo_stores(store_id) ON DELETE CASCADE
);

INSERT INTO promo_stores VALUES (1, 'Mumbai'), (2, 'Pune');
INSERT INTO store_promos VALUES ('DIWALI20', 1), ('MONSOON15', 1), ('PUNE10', 2);

DELETE FROM promo_stores WHERE store_id = 1;

SELECT promo_code, store_id
FROM store_promos;
--- explain
With enforcement on and ON DELETE CASCADE, deleting store 1 also deletes its two promos, leaving only PUNE10.
Without the pragma, SQLite would ignore the foreign key and all three promos would remain, pointing at a store
that no longer exists.
```

## Check your understanding

```check
A column is defined as `discount REAL CHECK (discount >= 0)`. Which insert succeeds?
- [ ] `discount = -0.1`
- [x] `discount = NULL`
- [ ] Neither; CHECK also rejects NULL
- [ ] Both, because CHECK only applies to UPDATE
> A CHECK fails only when its condition is false. `NULL >= 0` is NULL (unknown), so the row is accepted. Add
> NOT NULL when a value is required.
```

```check
In SQLite, `orders.customer_id` is declared `REFERENCES customers(customer_id)`. You insert an order for a
customer that does not exist, with no PRAGMA run. What happens?
- [ ] The insert fails with FOREIGN KEY constraint failed
- [x] The insert succeeds, because SQLite enforces foreign keys only after `PRAGMA foreign_keys = ON`
- [ ] SQLite creates the missing customer automatically
- [ ] The customer_id is set to NULL
> SQLite parses foreign keys but does not enforce them by default. PostgreSQL, SQL Server and MySQL InnoDB would
> reject the row.
```

```check
`salary_history` has `PRIMARY KEY (employee_id, effective_date)`. Which pair of rows can both exist?
- [ ] (7, '2024-04-01') and (7, '2024-04-01')
- [x] (7, '2024-04-01') and (7, '2025-04-01')
- [ ] (NULL, '2024-04-01') and (NULL, '2025-04-01')
- [ ] None; employee_id 7 can appear only once
> A composite key must be unique as a combination, so the same employee can have many dates. An identical pair
> is a duplicate, and key columns should not be NULL.
```

## Key takeaways

- `NOT NULL`, `UNIQUE`, `PRIMARY KEY`, `FOREIGN KEY` and `CHECK` reject bad rows; `DEFAULT` fills missing values.
- `CHECK` passes on NULL, so pair it with `NOT NULL` when the value is required.
- SQLite enforces foreign keys only after `PRAGMA foreign_keys = ON`; `ON DELETE` decides what happens to child rows.
- When constraints are missing, write them as queries that should return nothing: orphans, duplicates, nulls.
