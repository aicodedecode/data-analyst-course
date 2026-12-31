---
title: Numbers, rounding and division
minutes: 35
job: Margins, shares, averages and per-unit figures all involve division and rounding, and integer division is one of the most common reasons an analyst reports a ratio of 0.
objectives:
  - Avoid integer division by making one side of the division a decimal
  - Round, truncate and bucket numbers with ROUND, CEIL, FLOOR, ABS and %
  - Explain what SQLite, PostgreSQL, SQL Server and MySQL do with division by zero and rounding
review: In SQLite, PostgreSQL and SQL Server an integer divided by an integer is truncated to an integer (7 / 2 = 3), so write 1.0 * a / b, and round only at the end.
---

The category manager asks: "What share of our catalogue is still active, and what margin does each book make?"
Both answers are divisions. The first one, written the obvious way, returns 0. This lesson covers how SQL does
arithmetic, where it quietly loses precision, and how to round results for a report.

## Arithmetic operators

| Operator | Meaning | With 7 and 2 |
|---|---|---|
| `+` | add | 9 |
| `-` | subtract | 5 |
| `*` | multiply | 14 |
| `/` | divide | 3 (integers), 3.5 (if either side is decimal) |
| `%` | remainder (modulo) | 1 |

The usual precedence applies: `*`, `/` and `%` before `+` and `-`; use parentheses when in doubt. Line revenue
from the course definitions is a good example:

```sql Line revenue
SELECT order_item_id,
       quantity,
       unit_price,
       discount,
       quantity * unit_price * (1 - discount) AS line_revenue
FROM order_items
LIMIT 10;
```

## Integer division

When both sides of `/` are integers, SQLite returns an integer and throws the fraction away:

```sql Integer and decimal division
SELECT 7 / 2               AS int_div,
       7.0 / 2             AS dec_div,
       1.0 * 7 / 2         AS times_one_point_zero,
       CAST(7 AS REAL) / 2 AS with_cast,
       -7 / 2              AS negative_int_div;
```

`7 / 2` is 3, not 3.5, and `-7 / 2` is -3: the result is truncated toward zero, not rounded. This bites hardest
with counts, which are always integers:

```sql Share of active products: wrong and right
SELECT SUM(is_active) / COUNT(*)       AS share_wrong,
       1.0 * SUM(is_active) / COUNT(*) AS share_right
FROM products;
```

39 active products out of 46 gives `share_wrong` = 0 and `share_right` = 0.848. (`SUM` and `COUNT` are covered in
[COUNT, SUM, AVG, MIN and MAX](../04-aggregation/01-aggregate-functions.html); here they just produce two integers.)

> [!mistake] Dividing two integers
> `active / total` with two integer columns or counts returns 0 for any share below 1. Multiply by `1.0` first
> (`1.0 * active / total`), or `CAST` one side to `REAL`. For a percentage, `100.0 * active / total` does both
> jobs at once. Put the `1.0` at the **front**: `active / total * 1.0` divides first and converts too late.

## Modulo: the remainder

`a % b` is what is left after dividing `a` by `b`. It is how you test "every Nth row" or even and odd numbers,
for example to split customers into two test groups by id:

```sql Even and odd customer ids for an A/B split
SELECT customer_id,
       customer_id % 2 AS remainder,
       customer_id / 2 AS pairs
FROM customers
LIMIT 6;
```

> [!note] Modulo with negatives and decimals
> In SQLite, PostgreSQL, SQL Server and MySQL the result of `%` takes the sign of the left side (`-7 % 2` is -1).
> SQLite also converts both sides of `%` to integers first, so `5.5 % 2` is 1, while PostgreSQL and MySQL return
> 1.5.

## ROUND

`ROUND(x, n)` rounds to `n` decimal places; `ROUND(x)` rounds to a whole number. Margin per book, in rupees and
as a percentage of price:

```sql Book margins
SELECT product_name,
       unit_price,
       unit_cost,
       ROUND(unit_price - unit_cost, 2)                     AS margin,
       ROUND(100.0 * (unit_price - unit_cost) / unit_price, 1) AS margin_pct
FROM products
WHERE category = 'Books'
ORDER BY margin_pct DESC;
```

Round once, at the end, on the value you display. Rounding intermediate steps (each line, then the total)
accumulates error and makes your totals disagree with finance's.

Three details about SQLite's `ROUND`:

- Halves round away from zero: `ROUND(2.5)` is 3.0 and `ROUND(-2.5)` is -3.0.
- Values are binary floating point, so `2.675` is stored as slightly less than 2.675 and `ROUND(2.675, 2)` is
  2.67. For money that must round exactly, databases with a `DECIMAL` type store exact values.
- A negative number of places is treated as 0. To round to the nearest thousand, divide, round and multiply:
  `ROUND(salary / 1000.0) * 1000`.

```sql Rounding salaries to the nearest lakh
SELECT employee_id,
       salary,
       ROUND(salary / 100000.0) * 100000 AS salary_nearest_lakh
FROM employees
LIMIT 5;
```

## CEIL, FLOOR and ABS

`CEIL(x)` rounds **up** to the next whole number, `FLOOR(x)` rounds **down**, and `ABS(x)` drops the sign.

`CEIL` answers "how many containers do I need?" If a shipping box holds 2 units, an order line of 5 units needs 3
boxes:

```sql Boxes needed per order line
SELECT order_item_id,
       quantity,
       CEIL(quantity / 2.0) AS boxes
FROM order_items
WHERE quantity >= 3
LIMIT 10;
```

Note the `2.0`: `CEIL(5 / 2)` is `CEIL(2)`, which is 2, because the integer division happens first.

`FLOOR` builds price bands of equal width:

```sql Price bands of 1,000 rupees
SELECT product_name,
       unit_price,
       FLOOR(unit_price / 1000) * 1000 AS band_start
FROM products
WHERE category = 'Electronics'
ORDER BY unit_price;
```

`ABS` is useful when signs carry meaning you want to set aside. Costs in `gl_transactions` are negative; `ABS`
shows their size:

```sql Size of cost postings
SELECT txn_id, account_id, amount, ABS(amount) AS amount_abs
FROM gl_transactions
WHERE amount < 0
LIMIT 5;
```

## Division by zero

In SQLite, dividing by zero returns NULL instead of an error: `SELECT 10 / 0` gives NULL. That is convenient and
dangerous, because a report can fill with blanks without anyone noticing. Other databases stop the query, so the
portable pattern is to turn a zero divisor into NULL yourself with `NULLIF`, covered in
[COALESCE, NULLIF and friends](04-null-functions.html).

```sql Division by zero in SQLite
SELECT 10 / 0     AS int_by_zero,
       10.0 / 0   AS real_by_zero,
       10 % 0     AS mod_by_zero;
```

## Dialect differences

> [!dialect] Division, rounding and their names
> - **Integer division:** PostgreSQL and SQL Server truncate `7 / 2` to 3, like SQLite. MySQL's `/` always
>   returns a decimal (`7 / 2` is 3.5000); its `DIV` operator does integer division.
> - **Division by zero:** PostgreSQL and SQL Server raise an error. MySQL returns NULL with a warning (and can
>   error in strict mode when inserting or updating data).
> - **Ceiling:** SQL Server only has `CEILING()`. PostgreSQL and MySQL accept both `CEIL()` and `CEILING()`. The
>   SQLite build in this course has `ceil` and `floor`, but not `ceiling`.
> - **Truncation:** PostgreSQL has `TRUNC(x, n)`, MySQL `TRUNCATE(x, n)`, and SQL Server uses
>   `ROUND(x, n, 1)`. In this course's SQLite, `CAST(x AS INTEGER)` truncates to a whole number.
> - **ROUND:** SQL Server requires the second argument (`ROUND(x, 0)`). PostgreSQL's two-argument `round` only
>   accepts `numeric`, so a `double precision` value needs a cast: `ROUND(x::numeric, 2)`. Negative places work
>   in all three (`ROUND(4143000, -5)` is 4100000).
> - **Modulo:** PostgreSQL and MySQL also have `MOD(a, b)`; SQL Server and SQLite only have `%`.

```postgres
SELECT product_name,
       ROUND((100.0 * (unit_price - unit_cost) / unit_price)::numeric, 1) AS margin_pct,
       CEIL(unit_price / 1000.0) AS thousands_up
FROM products;
```

```tsql
SELECT product_name,
       ROUND(100.0 * (unit_price - unit_cost) / unit_price, 1) AS margin_pct,
       CEILING(unit_price / 1000.0) AS thousands_up
FROM products;
```

```mysql
SELECT 7 / 2 AS decimal_div, 7 DIV 2 AS int_div, MOD(7, 2) AS remainder;
```

## Practice

```exercise
title: Margin percentage for Home products
ordered: false
For every product in the **Home** category, return `product_name`, `unit_price`, `unit_cost` and `margin_pct`:
the margin as a percentage of the price, `(unit_price - unit_cost) / unit_price * 100`, rounded to **1 decimal**.
--- hint
Write `ROUND(100.0 * (unit_price - unit_cost) / unit_price, 1)`. The `100.0` at the front keeps the division decimal.
--- starter
SELECT product_name, unit_price, unit_cost
FROM products
WHERE category = 'Home'
--- solution
SELECT product_name,
       unit_price,
       unit_cost,
       ROUND(100.0 * (unit_price - unit_cost) / unit_price, 1) AS margin_pct
FROM products
WHERE category = 'Home';
--- explain
The prices happen to be stored as REAL already, but writing `100.0` makes the query correct even if a column were
an integer.
```

```exercise
title: Revenue per order line
ordered: true
For order lines whose `order_id` is **between 100 and 120** (inclusive), return `order_item_id`, `order_id` and
`line_revenue` (quantity times unit price times one minus the discount), rounded to **2 decimals**. Sort by
`order_item_id`.
--- hint
`ROUND(quantity * unit_price * (1 - discount), 2)`, filtered with `BETWEEN 100 AND 120`.
--- solution
SELECT order_item_id,
       order_id,
       ROUND(quantity * unit_price * (1 - discount), 2) AS line_revenue
FROM order_items
WHERE order_id BETWEEN 100 AND 120
ORDER BY order_item_id;
--- explain
Rounding is applied once, to the final value of each line. `order_id` holds whole numbers, so `BETWEEN` is safe here.
```

```exercise
title: Boxes for bigger orders
ordered: false
A shipping box holds **2 units**. For every order line with a `quantity` of **3 or more**, return
`order_item_id`, `quantity` and `boxes`: the number of boxes needed (a part-full box still counts as a box).
--- hint
Rounding **up** is `CEIL`. Divide by `2.0`, not `2`, or the integer division happens before `CEIL` sees it.
--- starter
SELECT order_item_id, quantity, quantity / 2 AS boxes
FROM order_items
WHERE quantity >= 3
--- solution
SELECT order_item_id,
       quantity,
       CEIL(quantity / 2.0) AS boxes
FROM order_items
WHERE quantity >= 3;
--- explain
The starter returns 1 box for 3 units and 2 boxes for 5 units, because `/` truncates. `CEIL(3 / 2.0)` is 2 and
`CEIL(5 / 2.0)` is 3.
```

## Check your understanding

```check
`active_count` is 39 and `total_count` is 46, both integers. Which expression returns about 84.8 in SQLite?
- [ ] `active_count / total_count * 100`
- [ ] `ROUND(active_count / total_count, 3) * 100`
- [x] `100.0 * active_count / total_count`
- [ ] `active_count / total_count * 100.0`
> Evaluation runs left to right. In the other options the integer division `39 / 46` runs first and gives 0, so
> the result is 0. Starting with `100.0` makes the first multiplication decimal and keeps the fraction.
```

```check
What does `SELECT CEIL(7 / 2), FLOOR(-2.5), ROUND(-2.5)` return in SQLite?
- [ ] 4, -2, -2
- [x] 3, -3, -3
- [ ] 4, -3, -3
- [ ] 3, -2, -3
> `7 / 2` is integer division (3), so `CEIL(3)` is 3. `FLOOR` rounds down, toward negative infinity: -3. SQLite's
> `ROUND` sends halves away from zero: -3.
```

```check
A query runs fine in SQLite but fails in PostgreSQL with a division-by-zero error. Why?
- [ ] PostgreSQL does not support the `/` operator on decimals
- [x] SQLite returns NULL when dividing by zero, while PostgreSQL raises an error
- [ ] SQLite skips rows with a zero divisor automatically
- [ ] PostgreSQL treats NULL as zero
> SQLite quietly returns NULL for `x / 0`; PostgreSQL and SQL Server stop the query. Write `x / NULLIF(y, 0)` so the
> query behaves the same everywhere.
```

## Key takeaways

- Integer divided by integer truncates in SQLite, PostgreSQL and SQL Server: write `1.0 * a / b` or `100.0 * a / b`.
- `ROUND(x, n)` once, at the end; SQLite ignores negative `n`, so divide, round and multiply instead.
- `CEIL` rounds up (containers needed), `FLOOR` rounds down (bands), `ABS` drops the sign, `%` gives the remainder.
- SQLite returns NULL for division by zero; most other databases raise an error.
