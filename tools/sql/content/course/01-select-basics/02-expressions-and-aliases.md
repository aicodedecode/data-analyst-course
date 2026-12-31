---
title: Calculated columns and aliases
minutes: 35
job: Margins, line totals, full names and percentages are rarely stored in a table, so analysts calculate them in the SELECT list every day.
objectives:
  - Create calculated columns with arithmetic operators and parentheses
  - Give columns clear names with AS
  - Join text columns with the || operator and predict what happens with NULL
  - Avoid integer division when calculating ratios and percentages
review: You can calculate new columns in SELECT and name them with AS; multiply by 1.0 before dividing integers, and remember that NULL in any part of || or arithmetic gives NULL.
---

The category manager asks: "What is our margin on each product?" The `products` table stores `unit_price` and
`unit_cost`, but not the margin. You do not need a new column in the table: you calculate it in the query. This
lesson shows how to build calculated columns, name them clearly and avoid the two traps that catch most beginners.

## Arithmetic in SELECT

Any item in the `SELECT` list can be an **expression**: a calculation using columns, numbers and operators.

| Operator | Meaning | Example |
|---|---|---|
| `+` `-` | add, subtract | `unit_price - unit_cost` |
| `*` | multiply | `quantity * unit_price` |
| `/` | divide | `salary / 12` |
| `%` | remainder (modulo) | `order_id % 2` |

```sql Margin per product
SELECT product_name,
       unit_price,
       unit_cost,
       unit_price - unit_cost AS margin
FROM products;
```

The calculation runs once per row, so every product gets its own margin. The table itself is unchanged; `margin`
exists only in this result.

Multiplication and division happen before addition and subtraction, just as in arithmetic class. Use parentheses to
make the order explicit. Line revenue needs them:

```sql Line revenue for the lines in order 10
SELECT order_item_id,
       quantity,
       unit_price,
       discount,
       quantity * unit_price * (1 - discount) AS line_revenue
FROM order_items
WHERE order_id = 10;
```

Without the parentheses, `quantity * unit_price * 1 - discount` would subtract the discount fraction (for example
0.05) from the whole amount, a meaningless number.

## Naming columns with AS

Without a name, a calculated column is labeled with its own expression, such as `unit_price - unit_cost`. An
**alias** gives it a proper name with `AS`:

- Use lowercase words joined by underscores: `gross_margin`, `line_revenue`, `monthly_salary`.
- `AS` is optional (`unit_price - unit_cost margin` also works), but writing it makes the alias obvious and avoids
  the missing-comma confusion from the previous lesson.
- You can alias plain columns too, to rename them for a report: `segment AS customer_segment`.

```sql Rounded margin percentage
SELECT product_name,
       unit_price - unit_cost AS margin,
       ROUND((unit_price - unit_cost) * 100.0 / unit_price, 1) AS margin_pct
FROM products;
```

`ROUND(value, 1)` rounds to one decimal place. You will meet more numeric functions in module 3; `ROUND` is
introduced now because almost every calculated column you hand to a stakeholder should be rounded.

If an alias needs a space or a capital letter, wrap it in double quotes: `AS "Margin %"`. This is fine for a final
report, but in working queries stick to underscores so you never have to quote.

> [!warning] Aliases and WHERE
> Standard SQL evaluates `WHERE` before `SELECT`, so `WHERE margin > 1000` fails in PostgreSQL, SQL Server and MySQL
> because `margin` does not exist yet. SQLite happens to allow it, but do not rely on that: repeat the expression in
> `WHERE`, or use a subquery or CTE (module 6). Aliases **can** be used in `ORDER BY` in every dialect.

```postgres
SELECT product_name, unit_price - unit_cost AS margin
FROM products
WHERE margin > 1000;          -- ERROR: column "margin" does not exist

SELECT product_name, unit_price - unit_cost AS margin
FROM products
WHERE unit_price - unit_cost > 1000;   -- works everywhere
```

## The integer division trap

When both sides of `/` are integers, SQLite, PostgreSQL and SQL Server perform **integer division**: they drop the
fraction.

```sql 7 divided by 2, three ways
SELECT 7 / 2       AS integer_division,
       7.0 / 2     AS decimal_division,
       CAST(7 AS REAL) / 2 AS cast_division;
```

The first column is `3`, not `3.5`. This bites hardest on percentages. `performance_rating` is an integer from 1 to
5; dividing it by 5 to get "share of the top score" gives 0 for almost everyone:

```sql A percentage that goes wrong, and the fix
SELECT employee_id,
       performance_rating,
       performance_rating / 5 * 100     AS wrong_pct,
       performance_rating * 100.0 / 5   AS right_pct
FROM employees
LIMIT 10;
```

`wrong_pct` is 0 for every rating below 5 (because `4 / 5` is `0`) and 100 for a 5. Writing `100.0` makes one side
a decimal, so the whole calculation keeps its fraction. Employees with no rating get `NULL` in both columns.

> [!mistake] Dividing two integer columns
> `quantity / 2`, `rating / 5` or a count divided by a count silently loses the fraction in SQLite, PostgreSQL and
> SQL Server. Multiply by `1.0` (or `100.0` for a percentage) before dividing, or `CAST` one side to a decimal type.
> Columns stored as `REAL`, such as `unit_price`, are already safe.

> [!dialect] Division in other databases
> MySQL, Oracle, BigQuery and Snowflake return a decimal from `/` even for two integers (`7 / 2` is 3.5). MySQL has
> a separate `DIV` operator for integer division. Writing `1.0 *` is harmless everywhere, so the habit makes your
> query portable.

```mysql
SELECT 7 / 2 AS decimal_division,    -- 3.5000
       7 DIV 2 AS integer_division;  -- 3
```

## Joining text with ||

The `||` operator joins (concatenates) text. Text you type yourself goes in single quotes:

```sql Full names for a mailing list
SELECT customer_id,
       first_name || ' ' || last_name AS full_name,
       city
FROM customers
LIMIT 10;
```

The `' '` adds a space between the names. Numbers are converted to text automatically, so
`'Order #' || order_id` produces `Order #1`.

## NULL spreads through expressions

`NULL` means "unknown". Any arithmetic or `||` involving `NULL` gives `NULL`: unknown plus anything is still unknown.
Customers outside India have no `state`, so building a location label loses them entirely:

```sql NULL in a concatenation
SELECT first_name,
       city,
       state,
       city || ', ' || state AS location
FROM customers
WHERE country <> 'India'
LIMIT 5;
```

Every `location` is `NULL`, even though `city` has a value. SQLite's `concat()` function treats `NULL` as empty
text instead, and in module 3 you will learn `COALESCE`, which replaces `NULL` with a value of your choice.

```sql concat() skips NULLs
SELECT first_name,
       concat(city, ', ', state) AS location
FROM customers
WHERE country <> 'India'
LIMIT 5;
```

Here a Dubai customer gets `Dubai, ` with a trailing comma and space: better than `NULL`, but you will learn to tidy it
properly later.

> [!dialect] Concatenation in other databases
> PostgreSQL, Oracle, BigQuery and Snowflake use `||` as well. SQL Server uses `+` or `CONCAT()`; SQL Server 2025 and
> Azure SQL also accept `||`. In MySQL, `||` means logical OR by default, so use `CONCAT()`. Note that MySQL's
> `CONCAT()` returns `NULL` if any argument is `NULL`, while PostgreSQL's and SQL Server's `CONCAT()` treat `NULL`
> as empty text.

```tsql
SELECT first_name + ' ' + last_name AS full_name,
       CONCAT(city, ', ', state) AS location
FROM customers;
```

```mysql
SELECT CONCAT(first_name, ' ', last_name) AS full_name
FROM customers;
```

## Practice

```exercise
title: Margin per product
ordered: false
Return each product's `product_name`, `unit_price`, `unit_cost` and a column `margin` equal to `unit_price` minus
`unit_cost`, rounded to 2 decimals (one row per product).
--- hint
Write the subtraction in the SELECT list, wrap it in `ROUND(..., 2)` and add `AS margin`.
--- starter
SELECT product_name, unit_price, unit_cost
FROM products;
--- solution
SELECT product_name,
       unit_price,
       unit_cost,
       ROUND(unit_price - unit_cost, 2) AS margin
FROM products;
--- explain
Calculated columns run once per row. `ROUND(x, 2)` keeps two decimal places, which is how money is usually shown.
```

```exercise
title: Monthly pay sheet
ordered: false
Return one row per employee with `employee_id`, a column `full_name` made of `first_name`, a space and `last_name`
(for example `Meera Kulkarni`), and a column `monthly_salary` equal to `salary` divided by 12, rounded to 2 decimals.
--- hint
Join the names with `first_name || ' ' || last_name`. For the salary, use `ROUND(salary / 12, 2)`.
--- solution
SELECT employee_id,
       first_name || ' ' || last_name AS full_name,
       ROUND(salary / 12, 2) AS monthly_salary
FROM employees;
--- explain
`salary` is stored as `REAL`, so dividing by 12 keeps the fraction. The `' '` literal puts a space between the names.
```

```exercise
title: Rating as a percentage of the top score
ordered: false
Return one row per employee with `employee_id`, `performance_rating` and a column `rating_pct` equal to the rating as
a percentage of the maximum score of 5 (a rating of 4 gives 80). Employees without a rating should show `NULL` in
`rating_pct`.
--- hint
`performance_rating` is an integer. Put a decimal number into the calculation, such as `* 100.0`, before dividing by 5.
--- starter
SELECT employee_id,
       performance_rating,
       performance_rating / 5 * 100 AS rating_pct
FROM employees;
--- solution
SELECT employee_id,
       performance_rating,
       performance_rating * 100.0 / 5 AS rating_pct
FROM employees;
--- explain
In the starter, `4 / 5` is integer division and returns 0. Multiplying by `100.0` first makes the expression a
decimal, so 4 becomes 80.0. `NULL` ratings stay `NULL` automatically.
```

## Check your understanding

```check
In SQLite, what does `SELECT 3 / 4 * 100;` return?
- [ ] 75
- [ ] 75.0
- [x] 0
- [ ] 0.75
> `3 / 4` is integer division, which gives 0, and 0 times 100 is 0. Write `3 * 100.0 / 4` to get 75.0.
```

```check
A customer has `city = 'Dubai'` and `state` is NULL. What does `city || ', ' || state` return for them?
- [ ] `Dubai, `
- [ ] `Dubai`
- [x] `NULL`
- [ ] An error
> Any `||` involving NULL returns NULL. SQLite's `concat()` or `COALESCE` (module 3) avoids losing the city.
```

```check
Which expression correctly calculates line revenue?
- [ ] `quantity * unit_price * 1 - discount`
- [x] `quantity * unit_price * (1 - discount)`
- [ ] `quantity * (unit_price * 1) - discount`
- [ ] `(quantity * unit_price) - (1 - discount)`
> Multiplication runs before subtraction, so without parentheses the discount fraction is subtracted from the total.
> The parentheses apply the discount as a percentage of the line value.
```

## Key takeaways

- Any SELECT item can be an expression; name it with `AS` in lowercase_with_underscores.
- Use parentheses whenever you mix `+`/`-` with `*`/`/`.
- Integer divided by integer drops the fraction in SQLite, PostgreSQL and SQL Server: multiply by `1.0` first.
- `NULL` in arithmetic or `||` gives `NULL`; join text with `||` (SQLite, PostgreSQL) or `CONCAT()` (MySQL, SQL Server).
