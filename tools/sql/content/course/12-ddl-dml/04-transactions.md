---
title: Transactions
minutes: 30
job: Any time you change data by hand, such as fixing mislabeled orders or reloading a target table, you wrap the change in a transaction so you can check it and undo it before anyone sees it.
objectives:
  - Group several changes into one all-or-nothing unit with BEGIN, COMMIT and ROLLBACK
  - Explain the four ACID properties in plain words
  - Undo part of a transaction with SAVEPOINT and ROLLBACK TO
  - Describe what isolation levels control and why long reports can block or be blocked
review: A transaction makes several statements succeed or fail together; BEGIN starts it, COMMIT makes the changes permanent and ROLLBACK discards them.
---

Finance asks you to move ₹20,00,000 of annual budget from Marketing to Data & Analytics. That is two updates:
subtract from one department and add to the other. If the first update runs and the second fails, ₹20,00,000
disappears from the company's budget. A **transaction** groups statements so they either all take effect or
none do.

## BEGIN, COMMIT and ROLLBACK

`BEGIN` starts a transaction. Every change after it is provisional until you end the transaction:

- `COMMIT` makes all the changes permanent and visible to everyone.
- `ROLLBACK` discards all of them, as if they never ran.

```sql Move budget between departments as one unit
BEGIN;

UPDATE departments
SET annual_budget = annual_budget - 2000000
WHERE department_name = 'Marketing';

UPDATE departments
SET annual_budget = annual_budget + 2000000
WHERE department_name = 'Data & Analytics';

COMMIT;

SELECT department_name, annual_budget
FROM departments
WHERE department_name IN ('Marketing', 'Data & Analytics');
```

Marketing now has 19,000,000 and Data & Analytics 16,000,000; the total is unchanged. If the database had
crashed between the two updates, neither change would have been saved.

Outside an explicit transaction, most databases run in **autocommit** mode: every statement is its own
transaction and is committed as soon as it finishes. That is why a lone `UPDATE` without `WHERE` cannot be undone.

## ROLLBACK is your safety net

The most useful habit for an analyst who changes data: open a transaction, make the change, look at the
result, and only then decide.

```sql Inside the transaction: the change is visible to you
BEGIN;

DELETE FROM orders
WHERE status = 'Cancelled';

SELECT COUNT(*) AS orders_now
FROM orders;
```

Inside the transaction the 211 cancelled orders are gone and you see 2,746 rows. Suppose that was not what you
meant. Roll back, and the table is exactly as before:

```sql After ROLLBACK: nothing happened
BEGIN;

DELETE FROM orders
WHERE status = 'Cancelled';

ROLLBACK;

SELECT COUNT(*) AS orders_now
FROM orders;
```

All 2,957 orders are back. Other users never saw the deletion, because uncommitted changes are visible only
inside your own transaction (under the isolation levels databases use by default).

> [!mistake] Leaving a transaction open
> A transaction you start and forget keeps its locks. Other people's queries and loads that need those rows (or,
> in SQLite, the whole database file) wait behind you, and your changes are lost if the session disconnects.
> End every `BEGIN` with `COMMIT` or `ROLLBACK`, and check your SQL client: some, such as DBeaver in manual-commit
> mode or Oracle tools, open a transaction for you without you typing `BEGIN`.

## ACID: what a transaction guarantees

Relational databases promise four properties for transactions, known as **ACID**:

| Property | Plain meaning | Budget example |
|---|---|---|
| **Atomicity** | all or nothing | both updates happen, or neither does |
| **Consistency** | constraints still hold afterwards | a CHECK that budgets are positive cannot be broken by a commit |
| **Isolation** | concurrent transactions do not see each other's half-finished work | a report running meanwhile sees the old or new budgets, not a mix |
| **Durability** | once committed, it survives a crash or power cut | after COMMIT returns, the move is on disk |

Isolation is the property with settings, covered below.

## SAVEPOINT: undo part of a transaction

A savepoint is a named point inside a transaction. `ROLLBACK TO name` undoes everything after it while keeping
the work before it, and the transaction stays open. `RELEASE name` forgets the savepoint and keeps its changes.

```sql Keep the load, undo a bad correction
CREATE TABLE region_targets (
  region      TEXT PRIMARY KEY,
  target_inr  REAL NOT NULL
);

BEGIN;

INSERT INTO region_targets VALUES
  ('North', 2500000), ('South', 4000000), ('West', 4200000), ('East', 900000);

SAVEPOINT before_fix;

UPDATE region_targets SET target_inr = target_inr * 1.10;   -- oops: meant only East

ROLLBACK TO before_fix;

UPDATE region_targets SET target_inr = target_inr * 1.10
WHERE region = 'East';

RELEASE before_fix;
COMMIT;

SELECT region, target_inr FROM region_targets ORDER BY region;
```

The insert survived, the accidental 10% on every region was undone, and only East went up to 990,000.

> [!dialect] Transaction syntax across databases
> SQLite and PostgreSQL accept `BEGIN` (or `BEGIN TRANSACTION`), `COMMIT` and `ROLLBACK`; MySQL uses
> `START TRANSACTION`. SQL Server uses `BEGIN TRANSACTION` / `COMMIT TRANSACTION` and names savepoints with
> `SAVE TRANSACTION name` and `ROLLBACK TRANSACTION name`. In PostgreSQL an error inside a transaction marks it
> as failed, and every later statement is refused until you `ROLLBACK`. For ordinary errors such as a
> constraint violation, SQLite and MySQL undo only the failed statement and keep the transaction open. SQL Server
> behaves that way for many errors by default; with `SET XACT_ABORT ON`, which production scripts usually set,
> it rolls back the whole transaction instead.

```tsql
SET XACT_ABORT ON;
BEGIN TRY
  BEGIN TRANSACTION;
    UPDATE dbo.departments SET annual_budget = annual_budget - 2000000 WHERE department_name = 'Marketing';
    UPDATE dbo.departments SET annual_budget = annual_budget + 2000000 WHERE department_name = 'Data & Analytics';
  COMMIT TRANSACTION;
END TRY
BEGIN CATCH
  IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
  THROW;   -- re-raise the error so the caller sees it
END CATCH;
```

```mysql
START TRANSACTION;
UPDATE departments SET annual_budget = annual_budget - 2000000 WHERE department_name = 'Marketing';
UPDATE departments SET annual_budget = annual_budget + 2000000 WHERE department_name = 'Data & Analytics';
COMMIT;
```

Not every statement can be rolled back everywhere. MySQL commits automatically before and after DDL such as
`CREATE TABLE` or `DROP TABLE`, so a `DROP TABLE` inside a MySQL transaction is permanent. PostgreSQL, SQL Server
and SQLite can roll back most DDL along with the data changes.

## Isolation levels

When many people read and write at once, the database must decide what one transaction sees of another's
changes. Stricter isolation prevents more surprises but makes transactions wait for, or retry after, each other
more often. The SQL standard names the surprises:

- **Dirty read**: you read a change another transaction has not committed (and may roll back).
- **Non-repeatable read**: you read a row twice in one transaction and get different values, because someone
  committed an update in between.
- **Phantom read**: you run the same filter twice and new rows appear, because someone inserted matching rows.

| Isolation level | Dirty reads | Non-repeatable reads | Phantoms |
|---|---|---|---|
| Read uncommitted | possible | possible | possible |
| Read committed | prevented | possible | possible |
| Repeatable read | prevented | prevented | possible in the standard |
| Serializable | prevented | prevented | prevented |

The table shows what the standard allows; real databases often give more protection. Defaults differ:
**read committed** in PostgreSQL and SQL Server, **repeatable read** in MySQL (InnoDB), and effectively
**serializable** in SQLite, which allows only one writer at a time.

```postgres
BEGIN ISOLATION LEVEL REPEATABLE READ;   -- one consistent snapshot for the whole report
SELECT SUM(amount) FROM gl_transactions WHERE txn_date >= '2025-01-01';
SELECT account_id, SUM(amount) FROM gl_transactions WHERE txn_date >= '2025-01-01' GROUP BY account_id;
COMMIT;
```

Under read committed, the two queries above could see different data if a load commits between them, and the
total would not match the breakdown. Repeatable read in PostgreSQL gives both queries the same snapshot.

> [!job] What isolation means for an analyst
> You rarely change isolation levels, but you see their effects. A long report on a busy SQL Server database can
> wait on locks held by a load, or make the load wait. You may see the `WITH (NOLOCK)` hint suggested as a fix:
> it reads uncommitted data, so rows can be missed or counted twice. Ask the DBA about read committed snapshot
> isolation, or run heavy reports against a replica or warehouse instead.

## Practice

```exercise
title: Transfer stock between stores
ordered: true
Create `store_stock` with `store_id` INTEGER, `product_id` INTEGER, `units` INTEGER NOT NULL and the primary key
`(store_id, product_id)`. Insert (1, 28, 40) and (2, 28, 5). In **one transaction**, move 15 units of product 28
from store 1 to store 2, and commit. Return `store_id` and `units` for product 28, ordered by `store_id`.
--- hint
`BEGIN;` then two UPDATEs, one subtracting 15 for store 1 and one adding 15 for store 2, then `COMMIT;`.
--- starter
CREATE TABLE store_stock (
  store_id   INTEGER,
  product_id INTEGER,
  units      INTEGER NOT NULL,
  PRIMARY KEY (store_id, product_id)
);
INSERT INTO store_stock VALUES (1, 28, 40), (2, 28, 5);

BEGIN;

COMMIT;

SELECT store_id, units FROM store_stock WHERE product_id = 28 ORDER BY store_id;
--- solution
CREATE TABLE store_stock (
  store_id   INTEGER,
  product_id INTEGER,
  units      INTEGER NOT NULL,
  PRIMARY KEY (store_id, product_id)
);
INSERT INTO store_stock VALUES (1, 28, 40), (2, 28, 5);

BEGIN;
UPDATE store_stock SET units = units - 15 WHERE store_id = 1 AND product_id = 28;
UPDATE store_stock SET units = units + 15 WHERE store_id = 2 AND product_id = 28;
COMMIT;

SELECT store_id, units FROM store_stock WHERE product_id = 28 ORDER BY store_id;
--- explain
Store 1 ends with 25 and store 2 with 20; the total of 45 is unchanged. Inside a transaction, a failure between
the two updates cannot leave 15 units missing.
```

```exercise
title: Undo an accidental delete
ordered: true
The starter deletes every Online order inside a transaction. Without removing the DELETE, finish the script so
that no change is kept, then return `channel` and the number of orders as `orders`, one row per channel, ordered
by `channel`.
--- hint
Add `ROLLBACK;` after the DELETE and before the final SELECT.
--- starter
BEGIN;

DELETE FROM orders WHERE channel = 'Online';

SELECT channel, COUNT(*) AS orders
FROM orders
GROUP BY channel
ORDER BY channel;
--- solution
BEGIN;

DELETE FROM orders WHERE channel = 'Online';

ROLLBACK;

SELECT channel, COUNT(*) AS orders
FROM orders
GROUP BY channel
ORDER BY channel;
--- explain
ROLLBACK discards everything since BEGIN, so all 1,599 Online orders are back. Run without ROLLBACK, the result
shows only Marketplace and Store, because inside the open transaction the deleted rows are already gone for you.
```

```exercise
title: Roll back to a savepoint
ordered: true
Create `price_list` from `products` with the columns `product_id`, `category` and `unit_price` (use CREATE TABLE
AS). In one transaction: set a savepoint named `before_books`, multiply **every** price by 0.9 by mistake, roll
back to the savepoint, then multiply only the **Books** prices by 0.9, release the savepoint and commit. Return
`product_id` and `unit_price` rounded to 2 decimals for the Books products, ordered by `product_id`.
--- hint
`SAVEPOINT before_books;` ... `ROLLBACK TO before_books;` undoes the mistaken update but keeps the transaction open.
--- solution
CREATE TABLE price_list AS
SELECT product_id, category, unit_price
FROM products;

BEGIN;
SAVEPOINT before_books;
UPDATE price_list SET unit_price = unit_price * 0.9;
ROLLBACK TO before_books;
UPDATE price_list SET unit_price = unit_price * 0.9 WHERE category = 'Books';
RELEASE before_books;
COMMIT;

SELECT product_id, ROUND(unit_price, 2) AS unit_price
FROM price_list
WHERE category = 'Books'
ORDER BY product_id;
--- explain
Books prices are discounted once, not twice: the first update was undone by ROLLBACK TO. If you had used plain
ROLLBACK there, the whole transaction would have ended and the release would fail.
```

## Check your understanding

```check
You run `BEGIN;`, then `UPDATE orders SET status = 'Delivered' WHERE order_id = 10;`, then `ROLLBACK;`. What is
order 10's status?
- [ ] Delivered
- [x] Whatever it was before the BEGIN
- [ ] NULL
- [ ] It depends on whether the UPDATE matched a row
> ROLLBACK discards every change made since BEGIN, so the row is exactly as it was.
```

```check
Which ACID property guarantees that a report running during the budget transfer never sees Marketing reduced
but Data & Analytics not yet increased?
- [ ] Atomicity
- [ ] Durability
- [x] Isolation
- [ ] Consistency
> Isolation controls what concurrent transactions see of each other. Atomicity is about the transfer itself
> being all-or-nothing; isolation is about others not seeing it half-done.
```

```check
A colleague adds `WITH (NOLOCK)` to every SQL Server report query "to make it faster". What is the risk?
- [ ] None; NOLOCK only skips logging
- [x] The query can read uncommitted changes and miss or double-count rows
- [ ] The query locks the whole table
- [ ] The query is rolled back automatically
> NOLOCK means read uncommitted: dirty reads, and rows moving during the scan can be missed or read twice.
> It trades correctness for less blocking.
```

## Key takeaways

- `BEGIN` ... `COMMIT` makes several changes permanent together; `ROLLBACK` discards them all.
- Wrap manual changes in a transaction, check the result, then decide; never leave one open.
- ACID: atomic, consistent, isolated, durable.
- Savepoints undo part of a transaction; isolation levels decide what concurrent work you can see.
