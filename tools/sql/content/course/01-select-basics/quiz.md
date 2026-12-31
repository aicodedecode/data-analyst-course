---
title: "Module quiz: Querying with SELECT"
---

Questions on selecting and calculating columns, DISTINCT, sorting, row limits and readable SQL.

```check
This query runs without an error. How many columns does it return?

    SELECT product_name category, unit_price
    FROM products;

- [ ] 3
- [x] 2
- [ ] 1
- [ ] 46
> The missing comma makes `category` an alias for `product_name`. You get two columns: product names labeled
> `category`, and `unit_price`. Fewer columns than expected usually means a missing comma.
```

```check
`order_items` has `quantity` (integer), `unit_price` and `discount`. Which expression gives line revenue?
- [ ] `quantity * unit_price - discount`
- [ ] `quantity * unit_price * 1 - discount`
- [x] `quantity * unit_price * (1 - discount)`
- [ ] `(quantity * unit_price) / discount`
> Discount is a fraction (0.10 = 10% off), so the line value is multiplied by `1 - discount`. Without parentheses,
> multiplication runs first and the fraction is simply subtracted.
```

```check
In SQLite, `orders_count` and `customer_count` are both integers (for example 7 and 2). Which expression returns 3.5?
- [ ] `orders_count / customer_count`
- [x] `orders_count * 1.0 / customer_count`
- [ ] `ROUND(orders_count / customer_count, 1)`
- [ ] `(orders_count / customer_count) * 1.0`
> Integer divided by integer drops the fraction, so `7 / 2` is 3. Rounding or multiplying *after* the division is too
> late. Making one side a decimal *before* dividing keeps 3.5.
```

```check
A customer has `first_name = 'Omar'` and `email` NULL. What does `first_name || ' <' || email || '>'` return in SQLite?
- [ ] `Omar <>`
- [ ] `Omar`
- [x] `NULL`
- [ ] An error
> Concatenating NULL with `||` returns NULL for the whole expression. SQLite's `concat()` or `COALESCE` (module 3)
> treat it as empty text instead.
```

```check
How many rows does this query return?

    SELECT DISTINCT channel, status
    FROM orders;

- [ ] One row per order
- [ ] One row per channel
- [x] One row per unique combination of channel and status
- [ ] One row per status
> DISTINCT applies to all selected columns together, so it keeps each (channel, status) pair once.
```

```check
You need the number of different cities customers live in, not the list. Which query is right?
- [ ] `SELECT DISTINCT COUNT(city) FROM customers;`
- [x] `SELECT COUNT(DISTINCT city) FROM customers;`
- [ ] `SELECT COUNT(city) FROM customers;`
- [ ] `SELECT DISTINCT city FROM customers LIMIT 1;`
> `COUNT(DISTINCT city)` counts unique non-NULL values. `DISTINCT COUNT(city)` counts every non-NULL city first and
> then de-duplicates the single resulting number.
```

```check
`SELECT product_name, unit_price FROM products ORDER BY unit_price DESC LIMIT 3;` is run twice. Three products tie
for third place. What can happen?
- [ ] The query fails because of the tie
- [ ] All tied products are returned, so you get 5 rows
- [x] A different one of the tied products may appear in third place on different runs or databases
- [ ] The tied products are always returned alphabetically
> When rows tie on every sort column, their order is undefined, so the cut-off picks arbitrarily. Add a unique
> tie-breaker such as `product_id`, or use `WITH TIES` or `RANK()` if you want all tied rows.
```

```check
`performance_rating` is NULL for some employees. Where do they appear with `ORDER BY performance_rating ASC` in SQLite,
and in PostgreSQL?
- [ ] Last in both
- [ ] First in both
- [x] First in SQLite, last in PostgreSQL
- [ ] Last in SQLite, first in PostgreSQL
> SQLite (like MySQL and SQL Server) treats NULL as the smallest value; PostgreSQL (like Oracle and Snowflake) treats
> it as the largest. Write `NULLS FIRST` or `NULLS LAST` to make the order explicit where it is supported.
```

```check
Your team uses SQL Server, which has no `NULLS LAST`. How do you sort by `performance_rating` ascending with NULLs at the end?
- [ ] `ORDER BY performance_rating DESC`
- [x] `ORDER BY CASE WHEN performance_rating IS NULL THEN 1 ELSE 0 END, performance_rating`
- [ ] `ORDER BY performance_rating NULLS LAST`
- [ ] `ORDER BY ISNULL(performance_rating)`
> The `CASE` expression is 0 for real ratings and 1 for NULLs, so sorting by it first pushes NULLs to the end; the
> second key then sorts the ratings. `DESC` would reverse the ratings as well.
```

```check
What does `SELECT order_id FROM orders ORDER BY order_id LIMIT 20 OFFSET 40;` return?
- [ ] Orders 20 to 40
- [ ] Orders 40 to 60
- [x] Orders 41 to 60
- [ ] Orders 1 to 20, then 40
> OFFSET skips the first 40 rows, then LIMIT returns the next 20. This is page 3 with 20 rows per page.
```

```check
A query must return the 10 most expensive products in SQL Server. Which is correct?
- [ ] `SELECT product_name FROM products ORDER BY unit_price DESC LIMIT 10;`
- [x] `SELECT TOP (10) product_name FROM products ORDER BY unit_price DESC;`
- [ ] `SELECT product_name FROM products ORDER BY unit_price DESC TOP 10;`
- [ ] `SELECT TOP (10) product_name FROM products;`
> SQL Server uses `TOP (n)` right after `SELECT`, and it needs `ORDER BY` to mean "most expensive". `LIMIT` is not
> supported there, and `TOP` without `ORDER BY` returns an arbitrary 10 rows.
```

```check
Which version of this filter is correct and portable to PostgreSQL?
- [ ] `WHERE segment = "Corporate"`
- [x] `WHERE segment = 'Corporate'`
- [ ] `WHERE "segment" = "Corporate"`
- [ ] `WHERE segment = Corporate`
> Text values take single quotes. Double quotes mark identifiers in standard SQL; SQLite tolerates `"Corporate"` as text,
> but PostgreSQL looks for a column with that name and fails.
```
