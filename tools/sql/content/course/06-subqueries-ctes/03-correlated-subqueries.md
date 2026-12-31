---
title: Correlated subqueries
minutes: 35
job: Comparisons where the benchmark changes from row to row (above their own category average, each customer's first order date) are correlated subqueries, and you will also read them constantly in other people's SQL.
objectives:
  - Write a correlated subquery that refers to a column of the outer query
  - Compare each row with a benchmark for its own group, such as its category or department
  - Use a correlated scalar subquery in SELECT to look up a per-row value
  - Explain the performance cost and rewrite a correlated subquery as a join to an aggregate
review: A correlated subquery refers to the outer row, so it is logically evaluated once per row; it answers "compared with its own group" questions, and a join to a pre-aggregated derived table is the usual faster rewrite.
---

In the last two lessons, each subquery could run on its own: "the average price of all products" is one number.
Now the category manager asks a sharper question: "Which products are priced above the average **of their own
category**?" A ₹4,000 product is expensive among books and cheap among phones. The benchmark changes with every
row, so the subquery has to know which row it is working for.

## A subquery that refers to the outer row

A **correlated subquery** mentions a column from the outer query. Here the inner query uses `p.category`, the
category of the product the outer query is currently looking at:

```sql Products priced above their category's average
SELECT p.product_name,
       p.category,
       p.unit_price
FROM products p
WHERE p.unit_price > (
  SELECT AVG(p2.unit_price)
  FROM products p2
  WHERE p2.category = p.category
)
ORDER BY p.category, p.unit_price DESC;
```

Read it from the outside in. For each product `p`, compute the average price of products `p2` in the same category,
then keep `p` if it is more expensive. 20 products qualify, a different list from the 11 that beat the overall
average in [Scalar subqueries](01-scalar-subqueries.html): cheaper categories like Books now contribute products too.

The aliases do real work here. `products` appears twice, so the inner copy (`p2`) needs a different name from the
outer one (`p`). The condition `p2.category = p.category` is the **correlation**: it ties the inner query to the
current outer row.

> [!mistake] Losing the correlation
> Writing `WHERE category = category` inside the subquery compares the inner table's column with itself. It is
> always true (for non-NULL values), so the subquery returns the overall average and the query quietly returns the 11
> products above the company-wide average instead of 20. When a table appears at two levels, qualify every column
> with its alias.

```sql Same query with the correlation lost (wrong)
SELECT COUNT(*) AS products_returned
FROM products p
WHERE p.unit_price > (
  SELECT AVG(unit_price)
  FROM products
  WHERE category = category
);
```

## Comparing with your own group

The same shape works for any "compared with its own group" question. Active employees paid more than the average of
active colleagues in their department:

```sql Above their department's average salary
SELECT e.employee_id,
       e.first_name,
       e.department_id,
       e.salary
FROM employees e
WHERE e.termination_date IS NULL
  AND e.salary > (
    SELECT AVG(e2.salary)
    FROM employees e2
    WHERE e2.department_id = e.department_id
      AND e2.termination_date IS NULL
  )
ORDER BY e.department_id, e.salary DESC
LIMIT 10;
```

74 employees qualify. The inner query repeats the "active" filter, because the benchmark should be built from the
same population as the rows being compared.

## Correlated subqueries in SELECT

A correlated scalar subquery in the `SELECT` list looks up one value per row:

```sql Each customer's first order date and order count
SELECT c.customer_id,
       c.first_name,
       c.signup_date,
       (SELECT MIN(date(o.order_date))
        FROM orders o
        WHERE o.customer_id = c.customer_id) AS first_order_day,
       (SELECT COUNT(*)
        FROM orders o
        WHERE o.customer_id = c.customer_id) AS orders
FROM customers c
ORDER BY c.customer_id
LIMIT 10;
```

One row per customer. A customer with no orders gets NULL for `first_order_day` (MIN over no rows) and 0 for
`orders` (COUNT over no rows), with no `LEFT JOIN` needed. Each subquery must still return a single value, which is
why both use an aggregate.

## EXISTS is correlated too

You already used correlated subqueries in [Semi joins and anti joins](../05-joins/05-semi-and-anti-joins.html):
`WHERE EXISTS (SELECT 1 FROM orders o WHERE o.customer_id = c.customer_id)` refers to the outer `c`. A correlated
subquery can also sit in a filter with a count:

```sql Customers with two or more cancelled orders
SELECT c.customer_id,
       c.first_name,
       c.last_name
FROM customers c
WHERE (SELECT COUNT(*)
       FROM orders o
       WHERE o.customer_id = c.customer_id
         AND o.status = 'Cancelled') >= 2
ORDER BY c.customer_id
LIMIT 10;
```

37 customers. This one is simple to read; the next section shows a version that scales better.

## Performance: once per row, logically

Logically, a correlated subquery runs once for every outer row: 600 customers means 600 small lookups. On small
tables this does not matter. On a table with millions of rows it can, especially when the column in the correlation
(`o.customer_id`) has no index.

Modern optimizers often **decorrelate** the query, rewriting it as a join internally. SQL Server and Oracle do this
aggressively; PostgreSQL turns `EXISTS` and `IN` into semi joins but generally runs a correlated scalar subquery in
`SELECT` or `WHERE` once per row; MySQL 8 decorrelates some cases. You cannot count on it, so learn the manual
rewrite: aggregate once in a derived table, then join.

```sql Rewrite: join each product to its category average
SELECT p.product_name,
       p.category,
       p.unit_price,
       ROUND(ca.avg_price, 2) AS category_avg
FROM products p
JOIN (
  SELECT category, AVG(unit_price) AS avg_price
  FROM products
  GROUP BY category
) AS ca ON ca.category = p.category
WHERE p.unit_price > ca.avg_price
ORDER BY p.category, p.unit_price DESC;
```

Same 20 products. The averages are computed once (one row per category) and joined, and you can show the benchmark
next to each row, which a stakeholder usually wants anyway. In
[window functions](../08-window-functions/01-over-and-partition.html) you will meet a third form,
`AVG(unit_price) OVER (PARTITION BY category)`, which is often the clearest of all.

> [!tip] When to keep the correlated form
> `EXISTS` and `NOT EXISTS` are correlated and are usually the best tool for existence checks; optimizers handle them
> well. Rewrite correlated **scalar** subqueries (in `SELECT` or compared with `>`) when the outer table is large or
> when you need several values from the same lookup: three correlated subqueries against `orders` mean three lookups
> per row, while one derived table can return all three columns.

> [!dialect] Correlated subqueries across databases
> Correlated subqueries are standard SQL and behave the same in PostgreSQL, SQL Server, MySQL, Oracle and SQLite.
> Performance differs, and `EXPLAIN` shows whether yours was decorrelated (see
> [Reading EXPLAIN plans](../13-performance/02-explain.html)). SQL Server also offers `CROSS APPLY` and PostgreSQL and
> MySQL 8.0.14+ offer `LATERAL` joins, which run a correlated subquery that can return several rows and columns.

```postgres
-- PostgreSQL: LATERAL returns the latest two orders per customer
SELECT c.customer_id, lo.order_id, lo.order_date
FROM customers AS c
CROSS JOIN LATERAL (
  SELECT o.order_id, o.order_date
  FROM orders AS o
  WHERE o.customer_id = c.customer_id
  ORDER BY o.order_date DESC
  LIMIT 2
) AS lo;
```

## Practice

```exercise
title: Above their subcategory's average
ordered: false
Return the `product_name`, `subcategory` and `unit_price` of every product whose `unit_price` is greater than the
average `unit_price` of products in **its own subcategory**.
--- hint
Use `products p` outside and `products p2` inside, correlated with `p2.subcategory = p.subcategory`.
--- starter
SELECT p.product_name, p.subcategory, p.unit_price
FROM products p
WHERE p.unit_price > (SELECT AVG(unit_price) FROM products)
--- solution
SELECT p.product_name, p.subcategory, p.unit_price
FROM products p
WHERE p.unit_price > (
  SELECT AVG(p2.unit_price)
  FROM products p2
  WHERE p2.subcategory = p.subcategory
);
--- explain
The starter compares with the overall average. The correlation makes the benchmark the average of the product's own
subcategory.
```

```exercise
title: Each store's last order day
ordered: true
Return each store's `store_name` and `last_order_day`, the date (without time) of its most recent order of any
status. One row per store, sorted by `store_id`.
--- hint
`(SELECT MAX(date(o.order_date)) FROM orders o WHERE o.store_id = s.store_id)` in the SELECT list.
--- solution
SELECT s.store_name,
       (SELECT MAX(date(o.order_date))
        FROM orders o
        WHERE o.store_id = s.store_id) AS last_order_day
FROM stores s
ORDER BY s.store_id;
--- explain
The correlated scalar subquery runs per store and returns one value thanks to MAX. A store with no orders would show
NULL rather than disappearing.
```

```exercise
title: Above their department's average, rewritten
ordered: false
For **active** employees (`termination_date IS NULL`), return `employee_id`, `first_name`, `salary` and `dept_avg`,
the average salary of active employees in the same department rounded to 2 decimals. Keep only employees whose
salary is greater than `dept_avg`. One row per employee.
--- hint
Build a derived table with `department_id, AVG(salary) AS dept_avg` for active employees, join it on
`department_id`, and filter. Compare the unrounded average, and round only in the SELECT.
--- solution
SELECT e.employee_id,
       e.first_name,
       e.salary,
       ROUND(d.dept_avg, 2) AS dept_avg
FROM employees e
JOIN (
  SELECT department_id, AVG(salary) AS dept_avg
  FROM employees
  WHERE termination_date IS NULL
  GROUP BY department_id
) AS d ON d.department_id = e.department_id
WHERE e.termination_date IS NULL
  AND e.salary > d.dept_avg;
--- explain
The derived table computes nine averages once, instead of one lookup per employee, and makes the benchmark
available as a column. The result matches the correlated version: 74 employees.
```

## Check your understanding

```check
What makes a subquery **correlated**?
- [ ] It appears in the WHERE clause
- [ ] It uses an aggregate function
- [x] It refers to a column of the outer query
- [ ] It returns more than one row
> A correlated subquery depends on the current outer row, such as `WHERE p2.category = p.category`. A subquery in
> WHERE with AVG but no outer reference is an ordinary scalar subquery.
```

```check
In `SELECT * FROM products p WHERE unit_price > (SELECT AVG(unit_price) FROM products WHERE category = category)`, what does the subquery compute?
- [ ] The average of the current product's category
- [x] The average of all products, because `category = category` compares the inner column with itself
- [ ] NULL, because the condition is ambiguous
- [ ] An error, because the table appears twice
> Unqualified names resolve to the nearest table, the inner `products`. Alias the outer table and write
> `WHERE p2.category = p.category`.
```

```check
A correlated scalar subquery in SELECT is slow on a 10-million-row table. What is the usual rewrite?
- [ ] Add DISTINCT to the outer query
- [x] Aggregate the inner table once in a derived table (or CTE) and join it on the correlation column
- [ ] Replace it with a CROSS JOIN
- [ ] Move it into ORDER BY
> Aggregating once and joining computes each group's value a single time. Adding an index on the correlation column
> also helps, and window functions are another option.
```

## Key takeaways

- A correlated subquery refers to the outer row and computes a benchmark per row or per group.
- Use distinct aliases for the same table at each level and qualify every column.
- Correlated scalar subqueries in SELECT look up one value per row; zero matches give NULL (or 0 for COUNT).
- For large tables, rewrite as a join to a pre-aggregated derived table; keep `EXISTS` for existence checks.
