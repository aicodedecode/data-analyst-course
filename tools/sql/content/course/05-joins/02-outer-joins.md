---
title: LEFT, RIGHT and FULL OUTER JOIN
minutes: 35
job: Reports that must list every customer, product or department, including the ones with zero activity, and checks for records with no match ("customers who never ordered") are outer joins.
objectives:
  - Keep unmatched rows with LEFT, RIGHT and FULL OUTER JOIN and explain where the NULLs come from
  - Find unmatched rows with LEFT JOIN ... WHERE key IS NULL
  - Decide whether a condition belongs in ON or in WHERE for an outer join
  - Write a FULL OUTER JOIN workaround for MySQL
review: An outer join keeps unmatched rows and fills the other side with NULL; a condition on the optional table belongs in ON, because in WHERE it removes those NULL rows again.
---

Marketing asks: "Give me a list of every customer and how many orders each placed, including people who signed
up and never bought." An inner join cannot answer that. A customer with no orders has no partner row in `orders`,
so an inner join drops them, and the people marketing cares about most disappear from the list.

## LEFT JOIN keeps every row from the left table

`LEFT JOIN` (also written `LEFT OUTER JOIN`; `OUTER` is optional) keeps every row from the table written first,
the **left** table. Where a row finds a partner, you get the pair, exactly as in an inner join. Where it finds
none, you still get the left row once, with NULL in every column from the right table.

```sql Every customer with their orders, if any
SELECT c.customer_id,
       c.first_name,
       c.signup_date,
       o.order_id,
       o.order_date
FROM customers c
LEFT JOIN orders o
  ON o.customer_id = c.customer_id
ORDER BY o.order_id IS NOT NULL, c.signup_date DESC
LIMIT 10;
```

The `ORDER BY` puts customers without orders first (`o.order_id IS NOT NULL` is 0 for them). Their `order_id`
and `order_date` are NULL: not stored as NULL anywhere, just "no partner found". The full result has 3,023 rows:
2,957 customer-order pairs plus 66 customers with no order.

## Counting with a LEFT JOIN

To count orders per customer including zeros, count a column from the **right** table, never `*`:

```sql Orders per customer, zeros included
SELECT c.customer_id,
       c.first_name,
       c.last_name,
       COUNT(o.order_id) AS orders
FROM customers c
LEFT JOIN orders o
  ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.first_name, c.last_name
ORDER BY orders, c.customer_id
LIMIT 10;
```

One row per customer, 600 rows in total. `COUNT(o.order_id)` skips NULLs, so a customer with no orders gets 0.
`COUNT(*)` counts rows, and the unmatched customer still has one row, so it would wrongly report 1.

## Finding unmatched rows

The NULLs are useful on their own. Keep only the rows where the right side is NULL, and you have the left rows
that have **no** match. This is the standard "who never did X" query.

```sql Customers who have never placed an order
SELECT c.customer_id,
       c.first_name,
       c.last_name,
       c.signup_date
FROM customers c
LEFT JOIN orders o
  ON o.customer_id = c.customer_id
WHERE o.order_id IS NULL
ORDER BY c.signup_date DESC;
```

66 customers, 49 of whom signed up in 2025. Test a column that can never be NULL in a real match, such as the
right table's primary key. If you tested a nullable column like `o.discount_code`, every order without a code
would look unmatched too. You will see other ways to write this in
[Semi joins and anti joins](05-semi-and-anti-joins.html).

## ON versus WHERE: the classic outer join trap

Question: "For every customer, how many orders did they place **in 2025**?" The date condition can go in two
places, and they give different answers.

Condition in `ON`: the filter decides which orders count as a match. Customers without a 2025 order keep their
row, with NULLs.

```sql Correct: filter the optional table in ON
SELECT COUNT(DISTINCT c.customer_id) AS customers_listed
FROM customers c
LEFT JOIN orders o
  ON o.customer_id = c.customer_id
 AND o.order_date >= '2025-01-01'
 AND o.order_date <  '2026-01-01';
```

All 600 customers are listed. Now move the date into `WHERE`:

```sql Wrong: the WHERE clause undoes the LEFT JOIN
SELECT COUNT(DISTINCT c.customer_id) AS customers_listed
FROM customers c
LEFT JOIN orders o
  ON o.customer_id = c.customer_id
WHERE o.order_date >= '2025-01-01'
  AND o.order_date <  '2026-01-01';
```

Only 471 customers. `WHERE` runs after the join. For the 129 customers with no 2025 order, `o.order_date` is
NULL, `NULL >= '2025-01-01'` is not true, and `WHERE` throws the row away. The query is now an inner join wearing
a `LEFT JOIN` label.

The rule:

| Condition is on... | Put it in | Effect |
|---|---|---|
| the optional (right) table, to decide what counts as a match | `ON` | unmatched left rows survive with NULLs |
| the preserved (left) table, to decide which rows to report | `WHERE` | removes left rows, as you intended |
| the right table, testing `IS NULL` | `WHERE` | keeps only unmatched rows (anti join) |

> [!mistake] Counting `*` and filtering in WHERE together
> "Leavers per department, including departments with none" fails twice if you write
> `COUNT(*) ... WHERE e.termination_date IS NOT NULL`: the `WHERE` drops departments with no leavers, and even
> with the filter moved to `ON`, `COUNT(*)` reports 1 instead of 0 for them. Put the filter in `ON` and count
> the right table's key.

```sql Leavers per department, zeros kept
SELECT d.department_name,
       COUNT(e.employee_id) AS leavers
FROM departments d
LEFT JOIN employees e
  ON e.department_id = d.department_id
 AND e.termination_date IS NOT NULL
GROUP BY d.department_name
ORDER BY leavers DESC, d.department_name;
```

Nine rows, one per department; Executive shows 0.

## RIGHT JOIN

`RIGHT JOIN` is the mirror image: it keeps every row from the table written **second**. These two queries return
the same rows:

```sql RIGHT JOIN, written for comparison
SELECT c.customer_id, c.first_name, o.order_id
FROM orders o
RIGHT JOIN customers c
  ON o.customer_id = c.customer_id
WHERE o.order_id IS NULL
LIMIT 5;
```

It is the same as `FROM customers c LEFT JOIN orders o`. Most analysts write only `LEFT JOIN` and order the tables
so the one they want to keep comes first; a query that mixes left and right joins is hard to read. Know
`RIGHT JOIN` so you can read other people's SQL.

## FULL OUTER JOIN

`FULL OUTER JOIN` (or `FULL JOIN`) keeps unmatched rows from **both** sides. It is the reconciliation join:
"what is in A but not B, in B but not A, and in both?"

Example: compare customers who used the website while logged in (Sep to Nov 2025) with customers who ordered in
the same months. Each side is first reduced to one row per customer. The parenthesized `SELECT DISTINCT`
queries act as temporary tables, called derived tables; you will study them in
[Subqueries in FROM and IN](../06-subqueries-ctes/02-subqueries-in-from-and-in.html).

```sql Web visitors versus buyers, Sep to Nov 2025
SELECT CASE
         WHEN w.customer_id IS NULL THEN 'Bought, no logged-in visit'
         WHEN b.customer_id IS NULL THEN 'Visited, did not buy'
         ELSE 'Visited and bought'
       END AS bucket,
       COUNT(*) AS customers
FROM (SELECT DISTINCT customer_id
      FROM web_events
      WHERE customer_id IS NOT NULL) w
FULL OUTER JOIN
     (SELECT DISTINCT customer_id
      FROM orders
      WHERE order_date >= '2025-09-01'
        AND order_date <  '2025-12-01') b
  ON w.customer_id = b.customer_id
GROUP BY bucket
ORDER BY customers DESC;
```

288 customers visited without buying, 267 did both, and 22 bought without a logged-in visit (for example in a
store, on a marketplace, or while logged out). Neither a left nor a right join alone shows all three groups. To get the customer id
whichever side it came from, use `COALESCE(w.customer_id, b.customer_id)`.

> [!dialect] RIGHT and FULL OUTER JOIN support
> PostgreSQL, SQL Server, Oracle, BigQuery and Snowflake support both. SQLite added `RIGHT` and `FULL OUTER JOIN`
> in version 3.39.0 (2022), so older SQLite tools reject them. MySQL supports `RIGHT JOIN` but has **no**
> `FULL OUTER JOIN`; emulate it by combining a left join with the unmatched rows of a right join.

```mysql
-- Every row of a, every row of b, matched where possible
SELECT a.id AS a_id, b.id AS b_id
FROM a
LEFT JOIN b ON a.id = b.id
UNION ALL
SELECT a.id, b.id
FROM a
RIGHT JOIN b ON a.id = b.id
WHERE a.id IS NULL;   -- only the b rows the first half missed
```

You will often see the shorter version, `LEFT JOIN ... UNION ... RIGHT JOIN` with no `WHERE`. Plain `UNION`
removes the matched rows that appear in both halves, but it also removes rows that are genuinely duplicated in
the data, so the `UNION ALL` plus `WHERE a.id IS NULL` form above is the exact one.

## Practice

```exercise
title: Customers who never ordered
ordered: false
Return the `customer_id`, `first_name`, `last_name` and `segment` of every customer who has **never placed an
order** of any status. One row per customer.
--- hint
`LEFT JOIN orders` and keep rows where `o.order_id IS NULL`.
--- starter
SELECT c.customer_id, c.first_name, c.last_name, c.segment
FROM customers c
--- solution
SELECT c.customer_id, c.first_name, c.last_name, c.segment
FROM customers c
LEFT JOIN orders o ON o.customer_id = c.customer_id
WHERE o.order_id IS NULL;
--- explain
Unmatched customers get NULL in every `orders` column. Testing the primary key `o.order_id` is safe because a
real order never has a NULL id.
```

```exercise
title: Corporate customers' 2025 orders, zeros included
ordered: false
For every customer in the **Corporate** segment, count their **non-cancelled** orders placed in **2025**.
Return `customer_id`, `first_name` and `orders_2025`, one row per Corporate customer (113 rows), with 0 for
customers who had no such order.
--- hint
The segment filter is on the preserved table, so it goes in `WHERE`. The date and status filters are on the
optional table, so they go in `ON`. Count `o.order_id`, not `*`.
--- starter
SELECT c.customer_id, c.first_name, COUNT(*) AS orders_2025
FROM customers c
JOIN orders o ON o.customer_id = c.customer_id
WHERE c.segment = 'Corporate'
GROUP BY c.customer_id, c.first_name
--- solution
SELECT c.customer_id,
       c.first_name,
       COUNT(o.order_id) AS orders_2025
FROM customers c
LEFT JOIN orders o
  ON o.customer_id = c.customer_id
 AND o.status <> 'Cancelled'
 AND o.order_date >= '2025-01-01'
 AND o.order_date <  '2026-01-01'
WHERE c.segment = 'Corporate'
GROUP BY c.customer_id, c.first_name;
--- explain
34 Corporate customers had no qualifying order and show 0. Putting the order filters in `WHERE` would drop
them, and `COUNT(*)` would show 1 for them.
```

```exercise
title: Departments with active headcount
ordered: true
For every department, return `department_name` and `active_staff`, the number of employees with
`termination_date IS NULL`. Include departments with no active staff (they would show 0). One row per
department, most active staff first, ties broken by `department_name` A to Z.
--- hint
`departments LEFT JOIN employees`, with `e.termination_date IS NULL` inside `ON`, and `COUNT(e.employee_id)`.
--- solution
SELECT d.department_name,
       COUNT(e.employee_id) AS active_staff
FROM departments d
LEFT JOIN employees e
  ON e.department_id = d.department_id
 AND e.termination_date IS NULL
GROUP BY d.department_name
ORDER BY active_staff DESC, d.department_name;
--- explain
Here `e.termination_date IS NULL` describes which employees count, so it belongs in `ON`. In `WHERE` it would
make a department whose staff have all left disappear: the join matches its former employees, and `WHERE` then
removes every one of those rows. With the test in `ON`, that department survives with 0.
```

## Check your understanding

```check
`customers` has 600 rows. What does `SELECT COUNT(*) FROM customers c LEFT JOIN orders o ON o.customer_id = c.customer_id WHERE o.status = 'Cancelled'` count?
- [ ] All 600 customers, with cancelled orders where they exist
- [x] Only customer-order pairs where the order was cancelled
- [ ] Customers with no cancelled orders
- [ ] It fails, because WHERE cannot follow a LEFT JOIN
> Unmatched customers have `o.status` NULL, and `NULL = 'Cancelled'` is not true, so WHERE removes them. The
> result is the same as an inner join. To keep every customer, move the status test into `ON`.
```

```check
You need the employees who manage **no** store. Which query is correct?
- [ ] `SELECT e.employee_id FROM employees e JOIN stores s ON s.manager_employee_id = e.employee_id WHERE s.store_id IS NULL`
- [x] `SELECT e.employee_id FROM employees e LEFT JOIN stores s ON s.manager_employee_id = e.employee_id WHERE s.store_id IS NULL`
- [ ] `SELECT e.employee_id FROM employees e LEFT JOIN stores s ON s.manager_employee_id = e.employee_id AND s.store_id IS NULL`
- [ ] `SELECT e.employee_id FROM stores s LEFT JOIN employees e ON s.manager_employee_id = e.employee_id WHERE e.employee_id IS NULL`
> The anti-join pattern keeps every employee, then keeps only those whose store side is NULL. The inner join can
> never produce a NULL `store_id`. Putting `IS NULL` in `ON` keeps every employee. The last query keeps stores, not employees.
```

```check
Your team runs MySQL and needs all rows from two tables, matched where possible. What do you write?
- [ ] `FULL OUTER JOIN`, which MySQL supports
- [ ] `CROSS JOIN`
- [x] A `LEFT JOIN`, then `UNION ALL` the `RIGHT JOIN` rows where the left key `IS NULL`
- [ ] Two `INNER JOIN`s combined with `UNION`
> MySQL has no `FULL OUTER JOIN`. The left join gives all left rows; the right join filtered to unmatched rows adds
> the right rows the left join missed, without duplicating the matches.
```

## Key takeaways

- `LEFT JOIN` keeps every left row; unmatched rows get NULL in the right table's columns.
- Count the right table's key, not `*`, to get true zeros.
- `LEFT JOIN ... WHERE right_key IS NULL` finds rows with no match.
- Conditions on the optional table go in `ON`; in `WHERE` they turn the outer join back into an inner join.
- MySQL lacks `FULL OUTER JOIN`; SQLite needs 3.39 or later for `RIGHT` and `FULL`.
