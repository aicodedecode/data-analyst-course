---
title: "Module quiz: Subqueries and CTEs"
---

Twelve questions on everything in this module. Several show a query a colleague wrote; read it the way the
database would, not the way the author intended.

```check
Which query lists products priced above the average product price?
- [ ] `SELECT * FROM products WHERE unit_price > AVG(unit_price)`
- [x] `SELECT * FROM products WHERE unit_price > (SELECT AVG(unit_price) FROM products)`
- [ ] `SELECT * FROM products HAVING unit_price > AVG(unit_price)`
- [ ] `SELECT * FROM products WHERE unit_price > (SELECT unit_price FROM products)`
> Aggregates cannot appear in WHERE, so the average is computed in a scalar subquery. The last option is not scalar:
> it returns 46 rows (an error in most databases, and an arbitrary first row in SQLite).
```

```check
`SELECT (SELECT product_name FROM products WHERE category = 'Books')` returns one book title in SQLite. What happens in SQL Server?
- [ ] The same title is returned
- [x] An error, because the subquery returns more than one value
- [ ] All seven titles are returned
- [ ] NULL is returned
> SQL Server, PostgreSQL, MySQL and Oracle reject a scalar subquery that returns several rows. SQLite silently takes
> the first, which hides the bug until the query moves to another database.
```

```check
A colleague computes each category's share of revenue as `100.0 * SUM(revenue) / (SELECT SUM(revenue) FROM ...)`. The outer query excludes cancelled orders; the subquery does not. What happens?
- [ ] The shares add up to more than 100%
- [x] The shares add up to less than 100%, because the denominator includes cancelled orders
- [ ] Nothing; the filters do not matter
- [ ] The query fails
> The subquery is an independent query. Its total includes cancelled revenue, so every share is too small. Apply the
> same filters at both levels.
```

```check
Why do you need a derived table (or CTE) to compute the average order value from `order_items`?
- [ ] AVG does not work on calculated columns
- [x] Revenue is stored per line, so you must first sum lines into one row per order, then average those totals
- [ ] `order_items` has no `order_id`
- [ ] Derived tables are faster than single-level queries
> `AVG` over lines gives the average line. Two aggregations need two query levels: SUM per order, then AVG.
```

```check
Which statement about aliases for subqueries in FROM is correct?
- [ ] No database requires them
- [ ] Every database requires them, including SQLite
- [x] MySQL and SQL Server require them; PostgreSQL made them optional in version 16; SQLite does not require them
- [ ] They are only required when the subquery has a WHERE clause
> Write an alias every time: it is portable and the outer query needs it to qualify columns.
```

```check
What is wrong with this query?

    SELECT p.product_name
    FROM products p
    WHERE p.unit_price > (SELECT AVG(unit_price)
                          FROM products
                          WHERE category = category);

- [ ] Nothing; it compares each product with its category average
- [x] `category = category` compares the inner column with itself, so the subquery returns the overall average
- [ ] The subquery returns several rows
- [ ] A table cannot appear in its own subquery
> Unqualified names resolve to the nearest table. Alias the inner copy and write `WHERE p2.category = p.category` to
> correlate it with the outer row.
```

```check
Which rewrite usually speeds up a correlated scalar subquery that computes a per-department average for every employee?
- [ ] Wrap the outer query in `SELECT DISTINCT`
- [x] Compute `department_id, AVG(salary)` once in a derived table or CTE and join it on `department_id`
- [ ] Replace the subquery with `NOT IN`
- [ ] Add `LIMIT 1` to the subquery
> Aggregating once and joining computes nine averages instead of one lookup per employee, and the benchmark becomes a
> column you can show.
```

```check
How many times is `WITH` written in a statement with three CTEs?
- [x] Once, with the CTEs separated by commas
- [ ] Three times, once per CTE
- [ ] Twice: once at the start and once before the final SELECT
- [ ] It depends on whether the CTEs are recursive
> `WITH a AS (...), b AS (...), c AS (...) SELECT ...`. Later CTEs may refer to earlier ones.
```

```check
A query references the same expensive CTE three times. Which database is most likely to compute it three times?
- [ ] PostgreSQL 12+
- [ ] SQLite 3.35+
- [x] SQL Server
- [ ] All databases compute it exactly once
> SQL Server always inlines CTEs, so each reference may re-run it. PostgreSQL and SQLite materialize a CTE referenced
> more than once by default, and both accept `MATERIALIZED` hints.
```

```check
What does this return?

    WITH RECURSIVE n (x) AS (
      SELECT 1
      UNION ALL
      SELECT x + 2 FROM n WHERE x < 7
    )
    SELECT COUNT(*) FROM n;

- [ ] 3
- [x] 4
- [ ] 7
- [ ] It never finishes
> The rows are 1, 3, 5 and 7. From 7, `x < 7` is false, the round adds nothing and the recursion stops.
```

```check
In an org-chart recursive CTE, where does the `level` column come from?
- [ ] It is a built-in column every recursive CTE provides
- [x] The anchor sets it (for example to 0) and the recursive member adds 1 to the parent's value
- [ ] It is the row number of the result
- [ ] It is read from `employees.level`
> Recursive CTEs have no automatic depth counter; you carry one through each round yourself, just like a path column.
```

```check
Your recursive referral walk runs forever on production data. What is the most likely cause and fix?
- [ ] The anchor returns too many rows; add DISTINCT to it
- [x] The data contains a referral loop; add a visited-path check and a depth limit to the recursive member
- [ ] UNION ALL is unsupported; use JOIN instead
- [ ] The CTE needs `AS MATERIALIZED`
> A cycle means each round keeps finding new rows. Stop revisiting ids already in the path, and cap the depth as a
> backstop. SQLite has no built-in recursion limit to save you.
```
