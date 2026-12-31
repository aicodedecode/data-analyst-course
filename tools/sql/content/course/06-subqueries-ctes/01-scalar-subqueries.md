---
title: Scalar subqueries
minutes: 30
job: Comparisons against a benchmark, such as "above the average price", "orders on the latest day" or "share of the total", are everyday requests, and a scalar subquery computes the benchmark inside the same query.
objectives:
  - Write a scalar subquery that returns exactly one value and use it in WHERE and SELECT
  - Compare rows to an overall average, minimum, maximum or total
  - Compute a share of the total without hard-coding numbers
  - Explain what happens when a scalar subquery returns zero rows or several rows
review: A scalar subquery is a query in parentheses that returns one row and one column; use it wherever a single value fits, such as comparing to the average or dividing by a total.
---

The category manager asks: "Which products are priced above our average product price?" You could run
`SELECT AVG(unit_price) FROM products`, read the answer (3405.52), and type it into a second query. That works
once, but the number is stale the moment a price changes, and a typed-in number is easy to get wrong. Instead you
can put the first query **inside** the second.

## A query that returns one value

A **subquery** is a complete `SELECT` written inside another statement, in parentheses. When it returns exactly
one row with one column, it is a **scalar subquery**, and you can use it anywhere a single value is allowed: in
`WHERE`, in `SELECT`, in a calculation.

```sql Products priced above the average
SELECT product_name,
       category,
       unit_price
FROM products
WHERE unit_price > (SELECT AVG(unit_price) FROM products)
ORDER BY unit_price DESC;
```

The database evaluates `(SELECT AVG(unit_price) FROM products)` once, gets 3405.52, and then filters with
`unit_price > 3405.52`. 11 of the 46 products qualify.

You cannot write `WHERE unit_price > AVG(unit_price)`: aggregates are not allowed in `WHERE`, because `WHERE` runs
row by row before any grouping (see [How a query is evaluated](../04-aggregation/06-order-of-execution.html)). The
subquery computes the aggregate separately, as its own query.

## The subquery has its own WHERE

The inner query can filter differently from the outer one. Here the benchmark is the average salary of **active**
employees, and the outer query lists the active employees above it:

```sql Active employees paid above the active average
SELECT employee_id,
       first_name,
       last_name,
       salary
FROM employees
WHERE termination_date IS NULL
  AND salary > (SELECT AVG(salary)
                FROM employees
                WHERE termination_date IS NULL)
ORDER BY salary DESC
LIMIT 10;
```

70 of 191 active employees earn more than the active average of about 13.1 lakh. If you forgot the
`termination_date` filter inside the subquery, the benchmark would include former staff: a different, and
probably wrong, number. Read each query level on its own.

## MAX and MIN as benchmarks

"Orders placed on the most recent day in the data" is a common pattern for a daily report:

```sql Orders on the latest order day
SELECT order_id,
       customer_id,
       order_date,
       status
FROM orders
WHERE date(order_date) = (SELECT MAX(date(order_date)) FROM orders)
ORDER BY order_date;
```

The subquery returns `'2025-12-31'`, so this lists the 11 orders from that day. Unlike `ORDER BY ... LIMIT 1`, it
returns **all** ties. The same works for "customers who signed up on the first day" with `MIN`.

## Scalar subqueries in SELECT

A scalar subquery in the `SELECT` list adds the same value to every row, which lets you compare each row or group
with the overall figure:

```sql Each department's average salary against the company average
SELECT d.department_name,
       ROUND(AVG(e.salary)) AS dept_avg,
       ROUND((SELECT AVG(salary) FROM employees WHERE termination_date IS NULL)) AS company_avg,
       ROUND(AVG(e.salary)
             - (SELECT AVG(salary) FROM employees WHERE termination_date IS NULL)) AS difference
FROM employees e
JOIN departments d ON d.department_id = e.department_id
WHERE e.termination_date IS NULL
GROUP BY d.department_name
ORDER BY difference DESC;
```

One row per department. Customer Support sits about 8.6 lakh below the company average.

### Share of the total

Dividing by a scalar subquery gives a percentage of the total, one of the most requested numbers in reporting:

```sql Share of non-cancelled revenue by category
SELECT p.category,
       ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount)), 2) AS revenue,
       ROUND(100.0 * SUM(oi.quantity * oi.unit_price * (1 - oi.discount))
             / (SELECT SUM(oi2.quantity * oi2.unit_price * (1 - oi2.discount))
                FROM order_items oi2
                JOIN orders o2 ON o2.order_id = oi2.order_id
                WHERE o2.status <> 'Cancelled'), 1) AS pct_of_total
FROM order_items oi
JOIN orders   o ON o.order_id   = oi.order_id
JOIN products p ON p.product_id = oi.product_id
WHERE o.status <> 'Cancelled'
GROUP BY p.category
ORDER BY revenue DESC;
```

Electronics makes up 60.6% of revenue. Two details matter. The inner query must apply the **same filters** as the
outer one (non-cancelled), or the percentages will not add up to 100. And `100.0` keeps the division in decimals.
The inner query uses its own aliases (`oi2`, `o2`) so it is obvious which tables belong to which level. In
[window functions](../08-window-functions/01-over-and-partition.html) you will meet a shorter way to write shares,
`SUM(...) OVER ()`.

## Zero rows, many rows

A scalar subquery must produce at most one row:

- **Zero rows**: the value is NULL. `WHERE unit_price > (SELECT unit_price FROM products WHERE category = 'Toys')`
  compares with NULL, so no product qualifies, and there is no error.
- **More than one row**: PostgreSQL, SQL Server, MySQL and Oracle raise an error. SQLite does **not**: it silently
  uses the first row it happens to produce.

```sql SQLite quietly takes the first of several rows
SELECT (SELECT product_name
        FROM products
        WHERE category = 'Books') AS one_book;
```

There are seven Books, and SQLite returned one of them without warning. The same query in PostgreSQL fails:

```postgres
SELECT (SELECT product_name FROM products WHERE category = 'Books') AS one_book;
-- ERROR:  more than one row returned by a subquery used as an expression
```

> [!mistake] A "scalar" subquery that is not scalar
> Code that works in SQLite can return arbitrary results there and crash in production on PostgreSQL or SQL Server.
> Make the single row guaranteed: use an aggregate (`MAX`, `AVG`, `SUM`, `COUNT`), filter on a unique key
> (`WHERE product_id = 7`), or, when you really mean "any of these", use `IN` (next lesson).

> [!dialect] Scalar subqueries everywhere
> The syntax is identical across PostgreSQL, SQL Server, MySQL and Oracle. The error messages differ: SQL Server
> says "Subquery returned more than 1 value", MySQL says "Subquery returns more than 1 row". All of them return NULL
> for an empty scalar subquery.

```tsql
SELECT product_name, unit_price
FROM products
WHERE unit_price > (SELECT AVG(unit_price) FROM products);
```

## Practice

```exercise
title: Above-average products
ordered: false
Return the `product_name`, `category` and `unit_price` of every product whose `unit_price` is **greater than the
average `unit_price` of all products**. Do not type the average as a number.
--- hint
Compare `unit_price` with `(SELECT AVG(unit_price) FROM products)`.
--- starter
SELECT product_name, category, unit_price
FROM products
--- solution
SELECT product_name, category, unit_price
FROM products
WHERE unit_price > (SELECT AVG(unit_price) FROM products);
--- explain
The subquery runs once and returns a single number, so it can be used exactly like a literal value.
```

```exercise
title: Below the cheapest phone
ordered: true
Return the `product_name` and `unit_price` of every **Electronics** product whose `unit_price` is lower than the
cheapest product in the **Phones** subcategory. Sort by `unit_price` highest first, then `product_name` A to Z.
--- hint
The benchmark is `(SELECT MIN(unit_price) FROM products WHERE subcategory = 'Phones')`.
--- solution
SELECT product_name, unit_price
FROM products
WHERE category = 'Electronics'
  AND unit_price < (SELECT MIN(unit_price)
                    FROM products
                    WHERE subcategory = 'Phones')
ORDER BY unit_price DESC, product_name;
--- explain
`MIN` guarantees a single value. The outer filter on `category` and the inner filter on `subcategory` are
independent; each query level has its own WHERE.
```

```exercise
title: Segment share of non-cancelled orders
ordered: true
For each customer `segment`, return `orders` (number of non-cancelled orders) and `pct_of_orders` (that number as a
percentage of **all** non-cancelled orders, rounded to 1 decimal). One row per segment, most orders first.
--- hint
Join `orders` to `customers`, filter `status <> 'Cancelled'`, and divide `100.0 * COUNT(*)` by
`(SELECT COUNT(*) FROM orders WHERE status <> 'Cancelled')`.
--- solution
SELECT c.segment,
       COUNT(*) AS orders,
       ROUND(100.0 * COUNT(*)
             / (SELECT COUNT(*) FROM orders WHERE status <> 'Cancelled'), 1) AS pct_of_orders
FROM orders o
JOIN customers c ON c.customer_id = o.customer_id
WHERE o.status <> 'Cancelled'
GROUP BY c.segment
ORDER BY orders DESC;
--- explain
The denominator uses the same status filter as the numerator, so the three percentages add up to 100. Without
`100.0`, integer division would turn every share into 0.
```

## Check your understanding

```check
Why does `SELECT * FROM products WHERE unit_price > AVG(unit_price)` fail?
- [ ] AVG only works on integers
- [x] Aggregate functions are not allowed in WHERE, which filters individual rows before any aggregation
- [ ] You must write HAVING instead of WHERE in every query with numbers
- [ ] The column needs a table alias
> WHERE evaluates one row at a time. Compute the average in a scalar subquery: `WHERE unit_price > (SELECT AVG(unit_price) FROM products)`.
```

```check
A scalar subquery returns no rows. What happens in `WHERE salary > (subquery)`?
- [ ] The query fails with an error
- [x] The subquery's value is NULL, so the comparison is never true and no rows are returned
- [ ] The subquery's value is 0, so every positive salary qualifies
- [ ] The condition is ignored
> An empty scalar subquery yields NULL, and any comparison with NULL is UNKNOWN, which WHERE treats as false.
```

```check
`SELECT (SELECT product_name FROM products WHERE category = 'Books')` runs in SQLite. What happens in PostgreSQL?
- [ ] It returns the same single book
- [ ] It returns all seven books as seven rows
- [x] It fails, because the subquery returns more than one row
- [ ] It returns NULL
> SQLite silently uses the first row; PostgreSQL, SQL Server, MySQL and Oracle reject a scalar subquery that
> returns several rows.
```

## Key takeaways

- A scalar subquery returns one value and can stand anywhere a single value can.
- Use it to compare rows with an average, minimum, maximum or total that the query computes itself.
- For shares of a total, the subquery must apply the same filters as the outer query.
- Zero rows give NULL. Several rows are an error everywhere except SQLite, which hides the bug.
