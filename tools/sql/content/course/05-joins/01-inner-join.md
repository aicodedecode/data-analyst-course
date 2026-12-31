---
title: INNER JOIN
minutes: 30
job: Facts and descriptions live in separate tables, so nearly every report you build (sales by store, headcount by department, revenue by category) starts with a join.
objectives:
  - Combine two tables with INNER JOIN and a join condition in ON
  - Choose between ON and USING, and know which databases support USING
  - Use table aliases and qualify column names to avoid ambiguity errors
  - Predict which rows an inner join keeps and which it drops
review: INNER JOIN keeps only the row pairs whose join condition is true; qualify every column with a table alias so the query is unambiguous.
---

The regional manager asks: "How many in-store orders did each store take?" The `orders` table knows the
`store_id` of every in-store order, but not the store's name or city. Those live in `stores`. To answer in words a
manager understands, you need columns from both tables in one result. A join does exactly that.

## Why data is split across tables

Brightcart stores each fact once. A store's name and city sit in one row of `stores`; each order only carries the
store's key, `store_id`. This avoids repeating "Brightcart Mumbai, Mumbai, West" on 174 order rows, and it means a
renamed store is fixed in one place. The price you pay is that questions crossing tables need a join.

The link is a **key**: `stores.store_id` is the primary key of `stores` (unique, one row per store), and
`orders.store_id` is a foreign key pointing at it. Most joins you write follow a foreign key to its primary key.

## The shape of an inner join

```sql In-store orders with the store's name
SELECT orders.order_id,
       orders.order_date,
       stores.store_name,
       stores.city
FROM orders
INNER JOIN stores
  ON orders.store_id = stores.store_id
LIMIT 10;
```

Read it as: for every pair of one `orders` row and one `stores` row, keep the pair when the `ON` condition is
true. Each order matches at most one store, so the result has one row per in-store order, now carrying the
store's name and city.

`INNER` is optional: `JOIN` on its own means `INNER JOIN` in every major database. This course writes `JOIN`
from here on.

## What an inner join drops

An inner join keeps only rows that found a partner. Online and marketplace orders have `store_id` NULL, and
`NULL = 3` is never true, so those orders vanish from the result.

```sql How many orders survive the join
SELECT COUNT(*) AS orders_with_a_store
FROM orders
JOIN stores
  ON orders.store_id = stores.store_id;
```

The result is 902, the number of orders with `channel = 'Store'`, out of 2,957 orders in total. That is correct
for "orders per store", but it would be a silent bug if the question were "orders per region": you would lose
two thirds of the business. Always ask what the join removes.

## Table aliases

Writing `orders.` and `stores.` in front of every column gets long. A **table alias** is a short name given in
`FROM` or `JOIN`; once you define it, use it everywhere in the query.

```sql In-store orders per store
SELECT s.store_name,
       s.city,
       COUNT(*) AS orders
FROM orders AS o
JOIN stores AS s
  ON o.store_id = s.store_id
GROUP BY s.store_id, s.store_name, s.city
ORDER BY orders DESC;
```

One row per store. `AS` is optional for table aliases (`FROM orders o`), and that short form is the common
style. Pick aliases that hint at the table (`o`, `oi`, `p`, `c`), not `a`, `b`, `c` in order of appearance.

> [!note] Oracle and table aliases
> Oracle rejects `AS` before a table alias: write `FROM orders o`, not `FROM orders AS o`. Leaving `AS` out
> works in every database, so it is the portable habit.

## Ambiguous column names

Both `orders` and `stores` have a `region` column. In `orders` it is the **customer's** region; in `stores` it is
the store's. If you write `region` without saying which table, the database cannot choose and stops:

```sql error
SELECT o.order_id, region
FROM orders o
JOIN stores s ON o.store_id = s.store_id;
```

SQLite reports `ambiguous column name: region`; PostgreSQL, SQL Server and MySQL raise the same kind of error.
The fix is to qualify the column, and the choice matters: 97 in-store orders came from customers whose home
region differs from the store's region.

```sql Customer region next to store region
SELECT o.order_id,
       o.region AS customer_region,
       s.region AS store_region,
       s.store_name
FROM orders o
JOIN stores s ON o.store_id = s.store_id
WHERE o.region <> s.region
LIMIT 10;
```

> [!tip] Qualify every column once you join
> Even when a column name is unique today, write `o.order_date`, not `order_date`. If someone later adds an
> `order_date` column to the other table, an unqualified query breaks. Qualified columns also tell the reader
> where each value comes from.

## ON versus USING

When the key column has the **same name** in both tables, `USING` is a shorter way to write an equality join:

```sql Headcount of active staff by department
SELECT d.department_name,
       COUNT(*) AS active_staff
FROM employees e
JOIN departments d USING (department_id)
WHERE e.termination_date IS NULL
GROUP BY d.department_name
ORDER BY active_staff DESC;
```

`JOIN departments d USING (department_id)` means the same as `ON e.department_id = d.department_id`, with one
difference: the result has a single merged `department_id` column, which you may refer to without a table
prefix. `SELECT *` shows it once.

Use `ON` when:

- the column names differ, for example `stores.manager_employee_id = employees.employee_id`;
- the condition is not plain equality, or has several parts (`ON a.x = b.x AND b.status = 'Active'`);
- you need the query to run on SQL Server.

`ON` works everywhere and handles every case, so many teams use it exclusively. Recognize `USING` when you read it.

```sql A join where the key names differ: store managers
SELECT s.store_name,
       e.first_name,
       e.last_name,
       e.job_title
FROM stores s
JOIN employees e
  ON s.manager_employee_id = e.employee_id
ORDER BY s.store_id;
```

> [!dialect] USING support
> PostgreSQL, MySQL, Oracle, SQLite, BigQuery and Snowflake support `USING`. SQL Server does not; write the
> equality in `ON`.

```tsql
SELECT d.department_name, COUNT(*) AS active_staff
FROM employees AS e
JOIN departments AS d
  ON e.department_id = d.department_id
WHERE e.termination_date IS NULL
GROUP BY d.department_name;
```

> [!warning] Avoid NATURAL JOIN
> `NATURAL JOIN` joins on **every** column whose name appears in both tables. `orders NATURAL JOIN stores`
> would match on `store_id` *and* `region`, silently dropping the 97 orders above. Name your join columns.

## The old comma syntax

You will meet older code that lists tables with commas and puts the join condition in `WHERE`:

```sql Comma join (old style)
SELECT o.order_id, s.store_name
FROM orders o, stores s
WHERE o.store_id = s.store_id
LIMIT 5;
```

It returns the same rows as the `JOIN ... ON` version. The risk is that forgetting the `WHERE` condition pairs
every order with every store (2,957 x 10 = 29,570 rows) instead of raising an error. Write explicit `JOIN ... ON`.

> [!mistake] Joining on the wrong columns
> `ON o.order_id = s.store_id` runs without complaint, because both are integers, and returns nonsense: order 3
> paired with the Delhi store. The database checks only that the condition is true, not that it makes sense.
> Join a foreign key to the primary key it references, and sanity-check the row count afterwards.

## Practice

```exercise
title: Employees and their departments
ordered: false
Return the `first_name`, `last_name` and `department_name` of every employee who works in the **Finance**
department (include people who have left). One row per employee.
--- hint
Join `employees` to `departments` on `department_id`, then filter on `department_name`.
--- starter
SELECT e.first_name, e.last_name
FROM employees e
--- solution
SELECT e.first_name, e.last_name, d.department_name
FROM employees e
JOIN departments d ON e.department_id = d.department_id
WHERE d.department_name = 'Finance';
--- explain
The department name lives only in `departments`, so you need the join before you can filter on it. Each
employee matches exactly one department, so there is one row per Finance employee.
```

```exercise
title: Revenue by product category
ordered: true
Return each product `category` and its total line revenue as `revenue`, rounded to 2 decimals, across all
order lines (include cancelled orders for this exercise). Line revenue is `quantity * unit_price * (1 - discount)`,
using the price stored on `order_items`. One row per category, highest revenue first.
--- hint
Join `order_items` to `products` on `product_id`. Use `oi.unit_price` (the price charged), not `p.unit_price`
(today's list price). Group by category.
--- starter
SELECT p.category
FROM order_items oi
JOIN products p ON oi.product_id = p.product_id
--- solution
SELECT p.category,
       ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount)), 2) AS revenue
FROM order_items oi
JOIN products p ON oi.product_id = p.product_id
GROUP BY p.category
ORDER BY revenue DESC;
--- explain
Both tables have a `unit_price` column, so it must be qualified. `oi.unit_price` is what the customer paid on the
day; `p.unit_price` is the current list price and would misstate history. The five category totals are all
different, so `ORDER BY revenue DESC` fully determines the order.
```

```exercise
title: In-store sales by store region
ordered: true
For orders that are **not cancelled**, count in-store orders by the **store's** region (not the customer's).
Return `store_region` and `orders`, one row per store region, most orders first.
--- hint
Both tables have `region`. You need `s.region`. Filter `o.status <> 'Cancelled'`.
--- solution
SELECT s.region AS store_region,
       COUNT(*) AS orders
FROM orders o
JOIN stores s ON o.store_id = s.store_id
WHERE o.status <> 'Cancelled'
GROUP BY s.region
ORDER BY orders DESC;
--- explain
`o.region` would group by where the customer lives. The question is about where the store is, so qualify with
`s.`. The inner join also correctly removes online and marketplace orders, which have no store.
```

## Check your understanding

```check
`orders` has 2,957 rows. 902 of them have a non-NULL `store_id`, and every one of those matches a store.
How many rows does `SELECT * FROM orders o JOIN stores s ON o.store_id = s.store_id` return?
- [ ] 2,957
- [x] 902
- [ ] 10
- [ ] 29,570
> An inner join keeps only rows that found a partner. Rows with a NULL `store_id` never satisfy the equality,
> so they are dropped. 29,570 is what you would get with no join condition at all.
```

```check
Which query fails with an "ambiguous column" error?
- [ ] `SELECT o.region FROM orders o JOIN stores s ON o.store_id = s.store_id;`
- [x] `SELECT store_id FROM orders o JOIN stores s ON o.store_id = s.store_id;`
- [ ] `SELECT store_id FROM orders o JOIN stores s USING (store_id);`
- [ ] `SELECT s.store_name FROM orders o JOIN stores s ON o.store_id = s.store_id;`
> With `ON`, both `o.store_id` and `s.store_id` exist, so an unqualified `store_id` is ambiguous. `USING`
> merges the key into one column, which you may name without a prefix.
```

```check
You must run a query on SQL Server that joins `employees` to `departments` on `department_id`. Which join clause works?
- [ ] `JOIN departments d USING (department_id)`
- [x] `JOIN departments d ON e.department_id = d.department_id`
- [ ] `NATURAL JOIN departments d`
- [ ] `JOIN departments d WITH department_id`
> SQL Server supports neither `USING` nor `NATURAL JOIN`. `ON` with an explicit equality works in every database.
```

## Key takeaways

- `JOIN ... ON` pairs rows from two tables and keeps the pairs where the condition is true.
- An inner join drops rows without a partner, including rows whose key is NULL. Check what it removed.
- Give tables short aliases and qualify every column; ambiguous names are an error, and a wrong choice is a silent bug.
- `USING (col)` is shorthand for an equality on a same-named column; `ON` works everywhere, including SQL Server.
