---
title: How a query is evaluated
minutes: 25
job: When a query fails with "column does not exist" or returns surprising numbers, knowing the logical order of the clauses is how you find the cause in seconds instead of guessing.
objectives:
  - List the logical order in which SQL clauses are evaluated
  - Explain why a SELECT alias cannot be used in WHERE, and where it can be used
  - Rewrite a query that filters on a calculated column so it runs in any database
review: SQL is evaluated FROM, WHERE, GROUP BY, HAVING, SELECT, DISTINCT, ORDER BY, LIMIT, so a SELECT alias exists only for ORDER BY (and, in some databases, a few other places).
---

You write `SELECT unit_price * 1.18 AS price_incl_gst ... WHERE price_incl_gst > 25000` and PostgreSQL answers
`column "price_incl_gst" does not exist`. But the alias is right there in your query. The reason is that SQL is not
evaluated in the order you type it. Once you know the real order, this error and several others stop being
mysterious.

## Written order vs logical order

You **write** a query in this order: `SELECT`, `FROM`, `WHERE`, `GROUP BY`, `HAVING`, `ORDER BY`, `LIMIT`.
The database **evaluates** it, logically, in this order:

| Step | Clause | What it does | Result after the step |
|---|---|---|---|
| 1 | `FROM` / `JOIN ... ON` | picks the tables and combines them | all candidate rows |
| 2 | `WHERE` | keeps rows that pass the row conditions | fewer rows |
| 3 | `GROUP BY` | forms groups | one row per group |
| 4 | `HAVING` | keeps groups that pass the group conditions | fewer groups |
| 5 | `SELECT` | computes expressions, aggregates, window functions, aliases | the output columns |
| 6 | `DISTINCT` | removes duplicate output rows | unique rows |
| 7 | `ORDER BY` | sorts | sorted rows |
| 8 | `LIMIT` / `OFFSET` | keeps a slice | the final result |

Each step only sees what earlier steps produced. That single idea explains the rules you have met so far:

- `WHERE` cannot use aggregates, because groups do not exist until step 3.
- `HAVING` can use aggregates, because it runs after grouping.
- `ORDER BY` can use a `SELECT` alias, because it runs after step 5.
- `LIMIT` applies to the sorted result, so "top 5" needs `ORDER BY` first, or you get 5 arbitrary rows.

## Walking through one query

```sql Top two high-paying departments
SELECT department_id,
       COUNT(*)              AS headcount,
       ROUND(AVG(salary), 0) AS avg_salary
FROM employees                          -- 1. all 220 employees
WHERE termination_date IS NULL          -- 2. 191 active employees
GROUP BY department_id                  -- 3. one group per department
HAVING AVG(salary) > 1500000            -- 4. groups averaging over 15 lakh
ORDER BY avg_salary DESC                -- 7. highest first (alias is known here)
LIMIT 2;                                -- 8. keep two rows
```

Step 5 (`SELECT`) runs between `HAVING` and `ORDER BY`. That is why `HAVING` repeats `AVG(salary)` but `ORDER BY` can
say `avg_salary`.

> [!note] Logical, not physical
> This is the order the result is **defined** by, not the order the engine must work in. Optimizers reorder
> freely, for example pushing a `WHERE` into an index lookup, as long as the result is the same as the logical
> order would give. Reason about correctness with the logical order; reason about speed with `EXPLAIN` (module 13).

## Why aliases cannot be used in WHERE

`WHERE` runs at step 2. The alias is created at step 5. In standard SQL, and in PostgreSQL, SQL Server, MySQL and
Oracle, the alias does not exist yet when `WHERE` runs:

```postgres
-- ERROR: column "price_incl_gst" does not exist
SELECT product_name, unit_price * 1.18 AS price_incl_gst
FROM products
WHERE price_incl_gst > 25000;
```

```tsql
-- Msg 207: Invalid column name 'price_incl_gst'.
SELECT product_name, unit_price * 1.18 AS price_incl_gst
FROM products
WHERE price_incl_gst > 25000;
```

The portable fix is to repeat the expression in `WHERE`:

```sql Repeat the expression in WHERE
SELECT product_name,
       unit_price,
       unit_price * 1.18 AS price_incl_gst
FROM products
WHERE unit_price * 1.18 > 25000;
```

When the expression is long, wrap the query and filter outside it. The inner query creates the alias; the outer
query sees it as an ordinary column:

```sql Filter on an alias from an inner query
SELECT product_name, margin_pct
FROM (
    SELECT product_name,
           ROUND(100.0 * (unit_price - unit_cost) / unit_price, 1) AS margin_pct
    FROM products
) AS p
WHERE margin_pct > 50
ORDER BY margin_pct DESC;
```

You will meet this "derived table" pattern, and its tidier form `WITH` (a CTE), in module 6.

> [!mistake] Trusting SQLite's alias leniency
> SQLite resolves a `SELECT` alias in `WHERE`, so `WHERE price_incl_gst > 25000` runs here and fails everywhere
> else. Worse, when the alias has the same name as a real column, SQLite's `WHERE` uses the **column**, not your
> calculation. The query below looks like it filters on the GST-inclusive price, but it filters on the original
> `unit_price` and silently drops the Orbit Feature Phone (₹23,839 before GST, ₹28,130 after). Never use aliases in
> `WHERE`, and never give an alias the name of an existing column.

```sql The alias is ignored: WHERE uses the table column
SELECT product_name,
       unit_price * 1.18 AS unit_price
FROM products
WHERE unit_price > 25000;
```

## Where each database lets you use an alias

| Clause | SQLite | PostgreSQL | MySQL | SQL Server |
|---|---|---|---|---|
| `WHERE` | yes (avoid) | no | no | no |
| `GROUP BY` | yes | yes | yes | no |
| `HAVING` | yes | no | yes | no |
| `ORDER BY` | yes | yes | yes | yes |

Only `ORDER BY` is safe everywhere. In the other clauses, repeat the expression or use an inner query.

## Other consequences of the order

**Window functions run in step 5**, after `WHERE`, so you cannot filter on them in `WHERE` either. Ranking and then
keeping the top 3 needs an inner query (module 8):

```sql error
SELECT product_name,
       ROW_NUMBER() OVER (ORDER BY unit_price DESC) AS price_rank
FROM products
WHERE price_rank <= 3;
```

**DISTINCT runs before ORDER BY.** After `SELECT DISTINCT category`, each output row stands for many products, so
sorting by `unit_price` is meaningless. PostgreSQL rejects it (`for SELECT DISTINCT, ORDER BY expressions must
appear in select list`); SQLite sorts by a value from an arbitrary row. Sort by a selected column, or group and
sort by an aggregate such as `MAX(unit_price)`.

**LIMIT runs last.** `LIMIT` with no `ORDER BY` returns whichever rows the engine reaches first, which can change
between runs. Ties need a tie-breaker too:

```sql Top 5 customers by 2025 orders, with a tie-breaker
SELECT customer_id,
       COUNT(*) AS orders
FROM orders
WHERE order_date >= '2025-01-01'
  AND order_date <  '2026-01-01'
GROUP BY customer_id
ORDER BY orders DESC, customer_id
LIMIT 5;
```

Customers 64 and 406 both have 27 orders; the `customer_id` tie-breaker decides that 64 makes the top 5. Without it,
either could appear. When ties matter to the business, say so in the report or show both.

## Practice

```exercise
title: High-margin products
ordered: true
Return every product whose gross margin percentage, `100.0 * (unit_price - unit_cost) / unit_price`, is **greater
than 50**. Return `product_name` and `margin_pct` (the margin rounded to 1 decimal). Sort by `margin_pct` descending,
then `product_name`. Filter on the unrounded margin.
--- hint
Repeat the full expression in WHERE (an alias cannot be used there portably), or compute it in an inner query and filter outside.
--- solution
SELECT product_name,
       ROUND(100.0 * (unit_price - unit_cost) / unit_price, 1) AS margin_pct
FROM products
WHERE 100.0 * (unit_price - unit_cost) / unit_price > 50
ORDER BY margin_pct DESC, product_name;
--- explain
WHERE runs before SELECT, so it repeats the calculation. ORDER BY runs after SELECT, so it can use the alias.
```

```exercise
title: Expensive categories
ordered: true
Using **active** products only (`is_active = 1`), return the categories whose average `unit_price` is **above
1000**. Return `category`, `active_products` (the count) and `avg_price` (average unit price rounded to 2 decimals),
sorted by `avg_price` descending.
--- hint
Row condition in WHERE, group condition in HAVING with the aggregate repeated, and ORDER BY can use the alias.
--- solution
SELECT category,
       COUNT(*)                  AS active_products,
       ROUND(AVG(unit_price), 2) AS avg_price
FROM products
WHERE is_active = 1
GROUP BY category
HAVING AVG(unit_price) > 1000
ORDER BY avg_price DESC;
--- explain
`HAVING avg_price > 1000` would run in SQLite and MySQL but fail in PostgreSQL and SQL Server, because HAVING is evaluated before SELECT creates the alias.
```

```exercise
title: Busiest order days of 2025
ordered: true
Return the **3** calendar days in 2025 with the most orders. Return `order_day` (the date part of `order_date`,
`YYYY-MM-DD`) and `orders`. Sort by `orders` descending, then `order_day` ascending, and keep the first 3 rows.
--- hint
Group by `date(order_date)`. LIMIT runs after ORDER BY, so sort first, then LIMIT 3.
--- solution
SELECT date(order_date) AS order_day,
       COUNT(*)         AS orders
FROM orders
WHERE order_date >= '2025-01-01'
  AND order_date <  '2026-01-01'
GROUP BY date(order_date)
ORDER BY orders DESC, order_day
LIMIT 3;
--- explain
The tie-breaker on `order_day` makes the top 3 fully defined even when several days share the same count.
```

## Check your understanding

```check
In which logical order are these clauses evaluated?
- [ ] SELECT, FROM, WHERE, GROUP BY, HAVING, ORDER BY
- [x] FROM, WHERE, GROUP BY, HAVING, SELECT, ORDER BY
- [ ] FROM, GROUP BY, WHERE, SELECT, HAVING, ORDER BY
- [ ] FROM, WHERE, SELECT, GROUP BY, HAVING, ORDER BY
> Rows are chosen (FROM, WHERE), grouped and filtered as groups (GROUP BY, HAVING), then the output columns are computed (SELECT), and finally sorted (ORDER BY) and limited.
```

```check
This query runs in SQLite but fails in PostgreSQL. Why?

    SELECT customer_id, COUNT(*) AS n
    FROM orders
    GROUP BY customer_id
    HAVING n > 10;

- [ ] PostgreSQL does not support HAVING
- [x] HAVING is evaluated before SELECT, so PostgreSQL does not know the alias `n` there
- [ ] The alias `n` is a reserved word
- [ ] COUNT(*) needs a column name in PostgreSQL
> PostgreSQL follows the logical order strictly in HAVING. Write `HAVING COUNT(*) > 10`, which runs everywhere.
```

```check
Which clause can use a SELECT alias in every major database?
- [ ] WHERE
- [ ] GROUP BY
- [ ] HAVING
- [x] ORDER BY
> ORDER BY is evaluated after SELECT, so the alias exists. SQL Server rejects aliases in GROUP BY and HAVING, and only SQLite accepts them in WHERE.
```

## Key takeaways

- Logical order: FROM, WHERE, GROUP BY, HAVING, SELECT, DISTINCT, ORDER BY, LIMIT.
- Aliases are created in SELECT, so `WHERE` cannot use them; repeat the expression or filter in an outer query.
- SQLite's alias leniency hides bugs, especially when an alias shadows a real column name.
- `LIMIT` needs `ORDER BY` with a tie-breaker to return a defined set of rows.
