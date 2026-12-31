---
title: LIMIT, OFFSET and TOP
minutes: 25
job: Requests for the top 10 products, the five biggest customers or a quick sample of a huge table come every week, and each one needs a row limit written for your database's dialect.
objectives:
  - Return the top N rows of a sorted result with LIMIT
  - Skip rows with OFFSET to fetch a page of results
  - Write the same row limit in SQL Server (TOP, OFFSET FETCH), PostgreSQL and MySQL
  - Explain why pagination needs a unique sort order and when OFFSET becomes slow
review: LIMIT n returns at most n rows and only means "top n" together with ORDER BY; SQL Server uses TOP (n) or OFFSET ... FETCH instead.
---

The head of merchandising asks: "What are our five most expensive products?" You already know how to sort. Now you
need to keep only the first five rows of the sorted result. Every database can do this, but the syntax is one of the
most visible differences between dialects.

## LIMIT: at most n rows

`LIMIT n` goes at the very end of the query and returns at most `n` rows:

```sql Five most expensive products
SELECT product_name, category, unit_price
FROM products
ORDER BY unit_price DESC
LIMIT 5;
```

The database sorts first, then keeps the first five rows. `LIMIT` always applies last, after filtering and sorting,
whatever its position suggests.

If the table has fewer rows than the limit, you simply get them all: `LIMIT 100` on `departments` returns 9 rows.

## LIMIT without ORDER BY is a sample, not a "top"

Without `ORDER BY`, `LIMIT` returns *some* rows, not any particular ones:

```sql Any ten orders: fine for a quick look
SELECT order_id, order_date, status
FROM orders
LIMIT 10;
```

This is perfect for peeking at a table's columns, which is how this course has used `LIMIT` so far. It is wrong for
any question with "top", "first", "latest" or "biggest" in it.

> [!mistake] "Top 10" without ORDER BY
> `SELECT * FROM orders LIMIT 10` is not "the 10 latest orders". It is ten rows the database found convenient. On
> a small SQLite table they may happen to be the oldest; on a cloud warehouse they can be different on every run.
> Every "top N" query needs `ORDER BY` on the measure, plus a tie-breaker.

## Ties at the cut-off

If the 5th and 6th rows tie on the sort column, `LIMIT 5` keeps one of them and drops the other arbitrarily. Add a
unique tie-breaker so the result is repeatable:

```sql Cheapest three products, repeatable
SELECT product_id, product_name, unit_price
FROM products
ORDER BY unit_price, product_id
LIMIT 3;
```

Three products cost 179, so without `product_id` the database could return any of them in any order.
Sometimes you want *all* tied rows instead ("everyone tied for third place"). SQL Server, PostgreSQL 13+ and Oracle
offer `WITH TIES` for that; in SQLite you will use `RANK()` (module 8).

```tsql
SELECT TOP (3) WITH TIES product_name, unit_price
FROM products
ORDER BY unit_price;
```

## OFFSET: skipping rows to build pages

`OFFSET m` skips the first `m` rows before `LIMIT` starts counting. Apps and exports use it to show results one page
at a time. With 10 rows per page, page *p* starts at `OFFSET (p - 1) * 10`:

```sql Page 2 of the customer list (rows 11 to 20)
SELECT customer_id, first_name, last_name
FROM customers
ORDER BY customer_id
LIMIT 10 OFFSET 10;
```

Customers 11 to 20 come back. Page 3 would be `LIMIT 10 OFFSET 20`.

> [!note] The comma form
> SQLite and MySQL also accept `LIMIT 10, 20`, which means "skip 10, return 20": the offset comes **first**. It is
> easy to misread, so prefer `LIMIT 20 OFFSET 10`, which works in SQLite, PostgreSQL and MySQL.

## Pagination caveats

Paging with `OFFSET` looks simple but has three traps that show up in real reports and APIs:

1. **The order must be fully determined.** If rows tie on the sort columns, the database may order the ties
   differently on each request, so a row can appear on two pages or on none. Always end the `ORDER BY` with a unique
   column.
2. **Data changes between pages.** If new orders arrive while someone is paging, every later row shifts down, and the
   reader sees duplicates or misses rows.
3. **Large offsets are slow.** `OFFSET 100000` makes the database produce and throw away 100,000 rows before
   returning anything.

For large or changing tables, **keyset pagination** avoids all three: remember the last key you showed and ask for
rows after it.

```sql Keyset pagination: the 10 orders after order 2940
SELECT order_id, order_date, status
FROM orders
WHERE order_id > 2940
ORDER BY order_id
LIMIT 10;
```

The database can jump straight to `order_id` 2941 using the primary key, however deep into the table you are.

## Dialects: TOP, FETCH FIRST and friends

SQLite, PostgreSQL, MySQL, BigQuery and Snowflake support `LIMIT`. SQL Server does not: it uses `TOP` right after
`SELECT`, and the SQL-standard `OFFSET ... FETCH` for paging. SQLite, in turn, does not understand `TOP`:

```sql error
SELECT TOP 5 product_name, unit_price
FROM products
ORDER BY unit_price DESC;
```

The same "five most expensive products" and "page 2" in other dialects:

```tsql
-- Top N: TOP goes right after SELECT (parentheses recommended)
SELECT TOP (5) product_name, unit_price
FROM products
ORDER BY unit_price DESC;

-- Paging: OFFSET ... FETCH requires an ORDER BY
SELECT customer_id, first_name, last_name
FROM customers
ORDER BY customer_id
OFFSET 10 ROWS FETCH NEXT 10 ROWS ONLY;
```

```postgres
-- LIMIT ... OFFSET, or the SQL-standard form
SELECT product_name, unit_price
FROM products
ORDER BY unit_price DESC
FETCH FIRST 5 ROWS ONLY;

SELECT customer_id, first_name, last_name
FROM customers
ORDER BY customer_id
OFFSET 10 ROWS FETCH NEXT 10 ROWS ONLY;
```

```mysql
SELECT customer_id, first_name, last_name
FROM customers
ORDER BY customer_id
LIMIT 10 OFFSET 10;    -- or LIMIT 10, 10 (offset first)
```

```oracle
-- Oracle 12c and later; older versions filter on ROWNUM
SELECT product_name, unit_price
FROM products
ORDER BY unit_price DESC
FETCH FIRST 5 ROWS ONLY;
```

| Database | Top N | Skip m, take n |
|---|---|---|
| SQLite (this site) | `LIMIT n` | `LIMIT n OFFSET m` |
| PostgreSQL | `LIMIT n` or `FETCH FIRST n ROWS ONLY` | `LIMIT n OFFSET m` or `OFFSET m ROWS FETCH NEXT n ROWS ONLY` |
| MySQL | `LIMIT n` | `LIMIT n OFFSET m` or `LIMIT m, n` |
| SQL Server | `TOP (n)` | `OFFSET m ROWS FETCH NEXT n ROWS ONLY` (needs `ORDER BY`) |
| Oracle 12c+ | `FETCH FIRST n ROWS ONLY` | `OFFSET m ROWS FETCH NEXT n ROWS ONLY` |
| BigQuery, Snowflake | `LIMIT n` | `LIMIT n OFFSET m` |

> [!dialect] TOP without ORDER BY
> SQL Server lets you write `SELECT TOP (10) * FROM orders` without `ORDER BY`, and it has the same problem as `LIMIT`
> without `ORDER BY`: you get an arbitrary 10 rows. `OFFSET ... FETCH` refuses to run without `ORDER BY`.

## Practice

```exercise
title: The five latest orders
ordered: true
Return the `order_id`, `order_date` and `status` of the **5 most recent** orders, newest first. Break ties on
`order_date` by `order_id`, highest first.
--- hint
Sort by `order_date DESC, order_id DESC`, then `LIMIT 5`.
--- starter
SELECT order_id, order_date, status
FROM orders
LIMIT 5;
--- solution
SELECT order_id, order_date, status
FROM orders
ORDER BY order_date DESC, order_id DESC
LIMIT 5;
--- explain
Without `ORDER BY`, `LIMIT 5` returns any five rows. Sorting newest first and then limiting gives the latest five.
```

```exercise
title: Three highest salaries
ordered: true
Return the `first_name`, `last_name` and `salary` of the **3 highest-paid** employees, highest salary first. Break
ties by `employee_id` ascending.
--- hint
`ORDER BY salary DESC, employee_id`, then limit to 3 rows.
--- solution
SELECT first_name, last_name, salary
FROM employees
ORDER BY salary DESC, employee_id
LIMIT 3;
--- explain
The sort puts the biggest salaries on top and `LIMIT 3` keeps them. The tie-breaker makes the cut-off repeatable.
```

```exercise
title: Page 3 of the catalog
ordered: true
The website lists products alphabetically by `product_name`, 10 per page. Return the `product_id` and `product_name`
of the products on **page 3** (positions 21 to 30), in the same alphabetical order.
--- hint
Page 3 skips the first 20 rows: `LIMIT 10 OFFSET 20`. Product names are unique, so they are a safe sort key.
--- starter
SELECT product_id, product_name
FROM products
ORDER BY product_name
LIMIT 10;
--- solution
SELECT product_id, product_name
FROM products
ORDER BY product_name
LIMIT 10 OFFSET 20;
--- explain
Page *p* with 10 rows per page skips `(p - 1) * 10` rows. Because product names are unique, every product appears on
exactly one page.
```

## Check your understanding

```check
What does `SELECT customer_id FROM customers ORDER BY customer_id LIMIT 5 OFFSET 15;` return?
- [ ] Customers 15 to 20
- [x] Customers 16 to 20
- [ ] Customers 5 to 15
- [ ] Customers 1 to 5 and 15
> OFFSET 15 skips the first 15 rows (customers 1 to 15), then LIMIT 5 returns the next five: 16, 17, 18, 19 and 20.
```

```check
Which query returns the 10 highest-salary employees in SQL Server?
- [ ] `SELECT * FROM employees ORDER BY salary DESC LIMIT 10;`
- [x] `SELECT TOP (10) * FROM employees ORDER BY salary DESC;`
- [ ] `SELECT * FROM employees TOP 10 ORDER BY salary DESC;`
- [ ] `SELECT TOP (10) * FROM employees;`
> SQL Server uses `TOP (n)` immediately after `SELECT`. Without `ORDER BY`, `TOP` returns an arbitrary 10 rows.
```

```check
An app pages through orders with `ORDER BY order_date LIMIT 50 OFFSET ...`. Users report seeing some orders on two
pages. What is the most likely cause?
- [ ] OFFSET is not supported in SQLite
- [x] Orders that tie on `order_date` can come back in a different order on each request; add a unique tie-breaker such as `order_id`
- [ ] LIMIT 50 is too large
- [ ] Pages must be requested in reverse order
> Paging needs a fully determined order. Ending the sort with a unique column (or switching to keyset pagination)
> fixes it.
```

## Key takeaways

- `LIMIT n` returns at most n rows; with `ORDER BY` it means "top n", without it just "some rows".
- `OFFSET m` skips rows; page p of size n is `LIMIT n OFFSET (p - 1) * n`.
- Paging needs a unique sort order; for big or changing tables, prefer keyset pagination (`WHERE id > last_id`).
- SQL Server uses `TOP (n)` and `OFFSET ... FETCH`; PostgreSQL and Oracle also support `FETCH FIRST n ROWS ONLY`.
