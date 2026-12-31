---
title: "Module quiz: Creating and changing data"
---

Questions on data types, constraints, INSERT/UPDATE/DELETE/UPSERT, transactions, views and indexes.

```check
You are creating a `refunds` table in PostgreSQL. Which definition is best for the refund amount in rupees and paise?
- [ ] `refund_amount REAL`
- [ ] `refund_amount VARCHAR(20)`
- [x] `refund_amount NUMERIC(12,2)`
- [ ] `refund_amount INTEGER`
> NUMERIC stores exact decimal digits, so totals reconcile with the finance system. REAL is approximate binary
> floating point, text cannot be summed without casting, and INTEGER would drop the paise (unless you
> deliberately store whole paise).
```

```check
What does this SQLite script return?

    CREATE TABLE t (qty INTEGER);
    INSERT INTO t VALUES ('7');
    SELECT typeof(qty) FROM t;

- [ ] `text`
- [x] `integer`
- [ ] An error: wrong type
- [ ] `real`
> With INTEGER affinity, SQLite converts text that looks like a whole number into an integer. A STRICT table, or
> PostgreSQL, would be stricter about types, but `'7'` converts cleanly there too.
```

```check
A colleague creates `orders_backup` with `CREATE TABLE orders_backup AS SELECT * FROM orders;` and later inserts
two rows with the same `order_id`. Why did nothing stop the duplicate?
- [ ] SQLite never enforces primary keys
- [x] CREATE TABLE AS copies columns and rows but not the primary key or other constraints
- [ ] The duplicate was inserted inside a transaction
- [ ] `order_id` is text in the backup
> CTAS creates a plain table without keys, constraints or indexes. If the copy needs a primary key, create the
> table explicitly and then use INSERT ... SELECT.
```

```check
A column is defined `pct_off REAL CHECK (pct_off <= 0.5)`. Which inserted value is rejected?
- [ ] `0.5`
- [ ] `NULL`
- [x] `0.75`
- [ ] `0`
> A CHECK rejects a row only when the condition is false. `0.75 <= 0.5` is false. `NULL <= 0.5` is unknown, so NULL
> passes; add NOT NULL to forbid it.
```

```check
In SQLite, with no PRAGMA run, you insert an order whose `customer_id` does not exist, although the column is
declared `REFERENCES customers(customer_id)`. Which query finds rows like this afterwards?
- [ ] `SELECT * FROM orders WHERE customer_id IS NULL;`
- [x] `SELECT o.* FROM orders o LEFT JOIN customers c ON c.customer_id = o.customer_id WHERE c.customer_id IS NULL;`
- [ ] `SELECT * FROM orders o JOIN customers c ON c.customer_id = o.customer_id;`
- [ ] `PRAGMA foreign_keys = ON;`
> The anti-join keeps orders with no matching customer: orphans. The PRAGMA only enforces the rule for future
> writes on that connection; it does not find rows that are already wrong. The first option looks for a missing
> value, not a value that points nowhere.
```

```check
You meant to run `UPDATE products SET is_active = 0 WHERE product_id = 13;` but the WHERE line was not selected
when you pressed Run. What happened, and what would have let you undo it?
- [ ] Only product 13 changed; nothing to undo
- [ ] The statement failed because UPDATE requires WHERE
- [x] Every product became inactive; running it after BEGIN would have allowed a ROLLBACK
- [ ] Every product became inactive; running SELECT afterwards restores it
> Without WHERE, UPDATE changes every row, and in autocommit mode the change is committed at once. Inside an
> explicit transaction you could inspect the result and roll back.
```

```check
`region_targets` has `region` as its primary key and holds ('North', 2500000). What is North's target after this?

    INSERT INTO region_targets (region, target_inr) VALUES ('North', 2700000)
    ON CONFLICT (region) DO UPDATE SET target_inr = target_inr + excluded.target_inr;

- [ ] 2700000
- [x] 5200000
- [ ] 2500000
- [ ] Two rows for North
> Inside DO UPDATE, `target_inr` is the existing value (2500000) and `excluded.target_inr` the value you tried to
> insert (2700000), so the expression adds them. To overwrite, use `SET target_inr = excluded.target_inr`.
```

```check
Which statement performs an upsert in MySQL?
- [ ] `MERGE INTO t USING s ON ... WHEN MATCHED THEN UPDATE ...`
- [ ] `INSERT ... ON CONFLICT (id) DO UPDATE ...`
- [x] `INSERT ... ON DUPLICATE KEY UPDATE ...`
- [ ] `UPDATE ... RETURNING *`
> MySQL uses ON DUPLICATE KEY UPDATE. ON CONFLICT is SQLite and PostgreSQL; MERGE is SQL Server and PostgreSQL 15+.
> MySQL does not support MERGE or RETURNING.
```

```check
What does this script leave in table `t` (which starts empty)?

    BEGIN;
    INSERT INTO t VALUES (1);
    SAVEPOINT s;
    INSERT INTO t VALUES (2);
    ROLLBACK TO s;
    INSERT INTO t VALUES (3);
    COMMIT;

- [ ] 1, 2 and 3
- [x] 1 and 3
- [ ] Only 3
- [ ] Nothing, because a rollback happened
> ROLLBACK TO undoes only what came after the savepoint (the 2) and keeps the transaction open, so 1 and 3 are
> committed. A plain ROLLBACK would have discarded everything.
```

```check
Three dashboards calculate revenue differently. What is the best fix?
- [ ] Copy the correct query into each dashboard
- [x] Create a view such as `v_order_revenue` with the agreed rules and point every dashboard at it
- [ ] Create a table with CREATE TABLE AS and never refresh it
- [ ] Add an index on `order_items.discount`
> A view puts one definition in one place, always reflecting current data. Copies drift apart again, a
> never-refreshed table goes stale, and an index changes speed, not results.
```

```check
A query filters `WHERE txn_date >= '2025-01-01'` on a table whose only index is on `(account_id, txn_date)`. Why
does the plan show `SCAN`?
- [ ] Indexes cannot be used for ranges
- [ ] Text dates cannot be indexed
- [x] The index is sorted by `account_id` first, so a filter without `account_id` cannot jump into it
- [ ] The index must be rebuilt after every insert
> A composite index helps only when the query constrains its leading column. An index on `(txn_date)`, or on
> `(txn_date, ...)`, would serve this filter.
```

```check
Which statement about indexes is true?
- [ ] Adding an index can change the rows a query returns
- [ ] More indexes always make a database faster
- [x] Each index speeds up some reads but adds work to every INSERT and DELETE on the table
- [ ] An index guarantees that results come back sorted without ORDER BY
> Indexes affect only how rows are found. They must be maintained on every write, so unused indexes are pure
> cost. Only ORDER BY guarantees order.
```
