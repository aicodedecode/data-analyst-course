---
title: Self joins and hierarchies
minutes: 30
job: Org charts, "who referred whom" programs and row-to-row comparisons (pairs of products, an employee versus their manager) all need a table joined to itself.
objectives:
  - Join a table to itself using two different aliases
  - Look up a manager or referrer through a self-referencing foreign key
  - Compare rows of the same table and avoid duplicate pairs
  - Walk a fixed number of levels up a hierarchy with repeated self joins
review: A self join treats one table as two by giving it two aliases; the alias names the role (employee e, manager m), and a LEFT JOIN keeps rows at the top of the hierarchy.
---

HR asks for a list of every employee next to the name of their manager. The `employees` table has a
`manager_id` column, but it holds a number, not a name. The manager's name is in `employees` too, in another
row. To put two rows of the same table side by side, you join the table to itself.

## One table, two roles

A **self join** is an ordinary join where both sides are the same table. What makes it work is aliases: each copy
gets its own name, and the name should describe its role.

`employees.manager_id` references `employees.employee_id`. So read the join as: take an employee row `e`, and find
the row `m` whose `employee_id` equals `e.manager_id`.

```sql Each employee with their manager
SELECT e.employee_id,
       e.first_name || ' ' || e.last_name AS employee,
       e.job_title,
       m.first_name || ' ' || m.last_name AS manager,
       m.job_title AS manager_title
FROM employees e
JOIN employees m
  ON e.manager_id = m.employee_id
ORDER BY e.employee_id
LIMIT 10;
```

One row per employee who has a manager. Notice employee 1, the CEO, is missing. Her `manager_id` is NULL, so
the inner join finds no partner. Use a `LEFT JOIN` to keep the top of the hierarchy:

```sql Keep the CEO with a LEFT JOIN
SELECT e.employee_id,
       e.first_name || ' ' || e.last_name AS employee,
       COALESCE(m.first_name || ' ' || m.last_name, '(no manager)') AS manager
FROM employees e
LEFT JOIN employees m
  ON e.manager_id = m.employee_id
ORDER BY e.employee_id
LIMIT 5;
```

All 220 employees now appear, the CEO with `(no manager)`.

> [!mistake] Reversing the join direction
> `ON e.employee_id = m.manager_id` is also valid SQL, but it flips the roles: now `m` is the *report* and `e` the
> manager, so you get one row per direct report under each person's name. Say the sentence out loud: "the
> employee's `manager_id` equals the manager's `employee_id`", and write exactly that.

## Counting direct reports

Flip the question: how many active people report to each manager? Group by the manager side.

```sql Managers with the most active direct reports
SELECT m.employee_id,
       m.first_name || ' ' || m.last_name AS manager,
       m.job_title,
       COUNT(*) AS direct_reports
FROM employees e
JOIN employees m
  ON e.manager_id = m.employee_id
WHERE e.termination_date IS NULL
GROUP BY m.employee_id, m.first_name, m.last_name, m.job_title
ORDER BY direct_reports DESC, m.employee_id
LIMIT 8;
```

One row per manager. The Head of Sales has 35 active direct reports. The `WHERE` filters the **reports** (`e`),
because the question is about active staff; a filter on `m.termination_date` would answer a different question.

## Customer referrals

`customers.referred_by` is the same pattern: it holds the `customer_id` of the customer who referred them. Who
are Brightcart's best referrers?

```sql Top referrers
SELECT r.customer_id,
       r.first_name || ' ' || r.last_name AS referrer,
       COUNT(*) AS customers_referred
FROM customers c
JOIN customers r
  ON c.referred_by = r.customer_id
GROUP BY r.customer_id, r.first_name, r.last_name
ORDER BY customers_referred DESC, r.customer_id
LIMIT 5;
```

Here `c` is the referred customer and `r` the referrer. Three customers have referred three people each.

## Comparing rows of the same table

A self join also compares rows that have nothing to do with a hierarchy. A data quality check: a referred customer
should sign up **after** the person who referred them.

```sql Referred customers who signed up before their referrer
SELECT c.customer_id,
       c.signup_date        AS customer_signup,
       r.customer_id        AS referrer_id,
       r.signup_date        AS referrer_signup
FROM customers c
JOIN customers r
  ON c.referred_by = r.customer_id
WHERE c.signup_date < r.signup_date
ORDER BY c.customer_id
LIMIT 10;
```

49 of the 117 referrals fail this check. In real work you would report it to the data owner: perhaps
`signup_date` is overwritten when an account is reactivated. A self join that should return zero rows is a cheap,
powerful test.

### Pairs without duplicates

To compare every product with every other product in the same subcategory, join on the subcategory. Joining on
`a.subcategory = b.subcategory` alone pairs each product with itself and lists every pair twice (A with B, then
B with A). Add a condition that keeps each pair once:

```sql Price gaps between products in the same subcategory
SELECT a.subcategory,
       a.product_name AS product_a,
       b.product_name AS product_b,
       ABS(b.unit_price - a.unit_price) AS price_gap
FROM products a
JOIN products b
  ON a.subcategory = b.subcategory
 AND a.product_id < b.product_id
ORDER BY a.subcategory, a.product_id, b.product_id
LIMIT 10;
```

`a.product_id < b.product_id` removes self-pairs (`=`) and mirrored pairs (`>`). With `<>` you would still get
both orderings. The result has 50 pairs; with only the subcategory condition it would have 146 rows. `ABS()` keeps
the gap positive whichever product of the pair is cheaper.

## Climbing more than one level

Each self join climbs one level. To show an employee, their manager, and their manager's manager (the
"skip-level"), join three copies:

```sql Employee, manager and skip-level manager
SELECT e.first_name || ' ' || e.last_name AS employee,
       m.first_name || ' ' || m.last_name AS manager,
       g.first_name || ' ' || g.last_name AS skip_level
FROM employees e
LEFT JOIN employees m ON e.manager_id = m.employee_id
LEFT JOIN employees g ON m.manager_id = g.employee_id
WHERE e.department_id = 9
ORDER BY e.employee_id
LIMIT 10;
```

This works when you know how many levels you need. For a hierarchy of unknown depth, such as a full org chart
or a referral chain of any length, you need a recursive query, covered in
[Recursive CTEs](../06-subqueries-ctes/05-recursive-ctes.html).

> [!dialect] Self joins are standard SQL
> The syntax is identical in PostgreSQL, SQL Server, MySQL and SQLite. Only the string concatenation differs:
> use `CONCAT(e.first_name, ' ', e.last_name)` in SQL Server and MySQL.

```mysql
SELECT CONCAT(e.first_name, ' ', e.last_name) AS employee,
       CONCAT(m.first_name, ' ', m.last_name) AS manager
FROM employees AS e
LEFT JOIN employees AS m ON e.manager_id = m.employee_id;
```

## Practice

```exercise
title: Finance team and their managers
ordered: false
For every employee in department **5** (Finance), return `employee_id`, `first_name`, `last_name` and
`manager_name`, the manager's first and last name separated by one space. One row per Finance employee.
--- hint
Join `employees e` to `employees m` on `e.manager_id = m.employee_id`, filter `e.department_id = 5`, and build the
name with `m.first_name || ' ' || m.last_name`.
--- starter
SELECT e.employee_id, e.first_name, e.last_name
FROM employees e
WHERE e.department_id = 5
--- solution
SELECT e.employee_id,
       e.first_name,
       e.last_name,
       m.first_name || ' ' || m.last_name AS manager_name
FROM employees e
JOIN employees m ON e.manager_id = m.employee_id
WHERE e.department_id = 5;
--- explain
Every Finance employee has a manager, so an inner join keeps all of them. If the CEO were in the filter, you
would need a `LEFT JOIN` to keep her.
```

```exercise
title: Customers who referred two or more people
ordered: true
Return `customer_id`, `first_name`, `last_name` and `referrals` (how many customers they referred) for every
customer who referred **at least 2** customers. Sort by `referrals` highest first, then `customer_id` ascending.
--- hint
Join `customers c` (the referred) to `customers r` (the referrer) on `c.referred_by = r.customer_id`, group by
the referrer, and filter groups with `HAVING`.
--- solution
SELECT r.customer_id,
       r.first_name,
       r.last_name,
       COUNT(*) AS referrals
FROM customers c
JOIN customers r ON c.referred_by = r.customer_id
GROUP BY r.customer_id, r.first_name, r.last_name
HAVING COUNT(*) >= 2
ORDER BY referrals DESC, r.customer_id;
--- explain
Each join row is one referral, labeled with the referrer's details. Grouping by the referrer and counting rows
gives referrals per person.
```

```exercise
title: Electronics price pairs
ordered: true
For products in the **Electronics** category, list every pair of products in the **same subcategory** where the
second is more expensive than the first. Return `subcategory`, `cheaper_product`, `pricier_product` and
`price_gap` (pricier `unit_price` minus cheaper `unit_price`). Sort by `subcategory` A to Z, then `price_gap`
highest first, then `cheaper_product` A to Z.
--- hint
Self join `products a` to `products b` on the same subcategory and `a.unit_price < b.unit_price`, then filter
`a.category = 'Electronics'`.
--- solution
SELECT a.subcategory,
       a.product_name AS cheaper_product,
       b.product_name AS pricier_product,
       b.unit_price - a.unit_price AS price_gap
FROM products a
JOIN products b
  ON a.subcategory = b.subcategory
 AND a.unit_price < b.unit_price
WHERE a.category = 'Electronics'
ORDER BY a.subcategory, price_gap DESC, cheaper_product;
--- explain
Using `<` on price both orients each pair (cheaper first) and keeps it once. Products with exactly equal prices
would form no pair; the Electronics products all have different prices, so none are lost here.
```

## Check your understanding

```check
In `FROM employees e JOIN employees m ON e.manager_id = m.employee_id`, what does each result row represent?
- [x] One employee paired with their manager
- [ ] One manager paired with each of their managers
- [ ] Every possible pair of employees
- [ ] One employee paired with themselves
> `m` is the row whose id equals the employee's `manager_id`, so `m` plays the manager role for `e`.
```

```check
`products a JOIN products b ON a.subcategory = b.subcategory AND a.product_id <> b.product_id` returns each pair how many times?
- [ ] Once
- [x] Twice, once in each order
- [ ] Three times
- [ ] It depends on the prices
> `<>` removes self-pairs but keeps both (A, B) and (B, A). Use `<` to keep one ordering.
```

```check
Why does a plain inner self join on `manager_id` leave out the CEO?
- [ ] SQLite cannot join a table to itself more than once
- [ ] The CEO's `employee_id` is NULL
- [x] Her `manager_id` is NULL, so no row satisfies the join condition
- [ ] Inner joins never return the first row of a table
> NULL never equals anything, so the CEO has no partner row. A LEFT JOIN keeps her with NULL manager columns.
```

## Key takeaways

- A self join is a normal join with the same table on both sides; aliases name the roles.
- Write the condition as "this row's foreign key equals that row's key" (`e.manager_id = m.employee_id`).
- Use `LEFT JOIN` to keep rows at the top of a hierarchy.
- For pairs, `a.id < b.id` removes self-pairs and mirrored duplicates.
- Each self join climbs one level; unknown depth needs a recursive CTE.
