---
title: "Coding problems: easy"
summary: Twenty warm-up problems of the kind screening rounds open with, covering filtering, aggregation, joins, self joins, anti-joins, NULL handling and simple subqueries on the Brightcart database.
---

These are the problems an interviewer uses in the first ten minutes to check that you can write clean SQL
without help: one or two tables, a join or a GROUP BY, and one trap (a NULL, a tie, a duplicate). Aim to solve
each in under five minutes. Read the prompt twice, name the output columns exactly as asked, and say your
assumptions out loud before you type.

Unless a problem says otherwise, revenue is `quantity * unit_price * (1 - discount)` from `order_items`, and
cancelled orders are excluded. A current employee has `termination_date IS NULL`.

```exercise
title: Second-highest salary
level: Easy
topic: Subqueries
company: HR tech
ordered: false
Return the **second-highest distinct salary** among current employees, as one column named
`second_highest_salary`. If several people share the top salary, the answer is the next lower distinct value.
--- hint
Find the maximum salary first, then the maximum of everything strictly below it.
--- starter
SELECT MAX(salary) AS second_highest_salary
FROM employees
WHERE termination_date IS NULL;
--- solution
SELECT MAX(salary) AS second_highest_salary
FROM employees
WHERE termination_date IS NULL
  AND salary < (SELECT MAX(salary)
                FROM employees
                WHERE termination_date IS NULL);
--- explain
The inner query finds the top salary; the outer `MAX` over salaries strictly below it is the second-highest
distinct value. This form also returns one row with `NULL` when no second value exists, which interviewers often
ask about.

The common alternative `ORDER BY salary DESC LIMIT 1 OFFSET 1` is wrong without `DISTINCT`: if two people share
the top salary, it returns the top salary again. `SELECT DISTINCT salary ... LIMIT 1 OFFSET 1` fixes that but
returns zero rows instead of `NULL` when there is no second value. Forgetting the current-employee filter in the
subquery is the other frequent slip: the two filters must match.
```

```exercise
title: Duplicate lead emails
level: Easy
topic: GROUP BY and HAVING
company: SaaS
ordered: false
The CRM export `raw_leads` stores the same email in different cases and with stray spaces. Normalize each email
with `LOWER(TRIM(email))` and return every normalized email that appears **more than once**, with the number of
leads that share it. Ignore leads with no email. Return `email` (the normalized value) and `lead_count`.
--- hint
Group by the normalized expression, not the raw column, and filter the groups with HAVING.
--- starter
SELECT email, COUNT(*) AS lead_count
FROM raw_leads
GROUP BY email;
--- solution
SELECT LOWER(TRIM(email)) AS email,
       COUNT(*) AS lead_count
FROM raw_leads
WHERE email IS NOT NULL
GROUP BY LOWER(TRIM(email))
HAVING COUNT(*) > 1;
--- explain
Grouping by the cleaned value makes `Emma.Kapoor@example.com` and `emma.kapoor@example.com` one group, and `TRIM`
guards against stray spaces. `HAVING` filters groups
after counting; `WHERE` cannot, because the count does not exist yet when WHERE runs.

Grouping by the raw `email` misses most duplicates. Leaving out `WHERE email IS NOT NULL` adds a NULL group
(GROUP BY puts all NULLs together), which is not a duplicate email.
```

```exercise
title: Customers who never ordered
level: Easy
topic: Anti-joins
company: E-commerce
ordered: false
Return the `customer_id`, `first_name` and `last_name` of every customer who has **never placed an order** of any
status.
--- hint
Keep customers for which no matching row exists in `orders`. `NOT EXISTS` or `LEFT JOIN ... IS NULL` both work.
--- starter
SELECT c.customer_id, c.first_name, c.last_name
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.customer_id;
--- solution
SELECT c.customer_id, c.first_name, c.last_name
FROM customers AS c
WHERE NOT EXISTS (
  SELECT 1
  FROM orders AS o
  WHERE o.customer_id = c.customer_id
);
--- explain
`NOT EXISTS` keeps a customer when the correlated subquery finds no order. The equivalent `LEFT JOIN orders o ...
WHERE o.order_id IS NULL` keeps customers whose join found nothing; test a column that is never NULL in a matched
row, such as the primary key.

`WHERE customer_id NOT IN (SELECT customer_id FROM orders)` happens to work here because `orders.customer_id` is
NOT NULL, but if the subquery ever returns a NULL, `NOT IN` returns no rows at all. Say this in an interview: it
is the classic follow-up question.
```

```exercise
title: Largest department
level: Easy
topic: Joins and aggregation
company: HR tech
ordered: false
Which department has the most **current** employees? Return one row with `department_name` and `headcount`.
--- hint
Join employees to departments, filter to current staff, count per department, then keep the top row.
--- solution
SELECT d.department_name,
       COUNT(*) AS headcount
FROM employees AS e
JOIN departments AS d ON d.department_id = e.department_id
WHERE e.termination_date IS NULL
GROUP BY d.department_name
ORDER BY headcount DESC
LIMIT 1;
--- explain
Count per department, sort descending and keep one row. This is fine when the top count is unique, as it is
here. If the interviewer asks "what about ties?", switch to a ranking:
`RANK() OVER (ORDER BY COUNT(*) DESC)` in a CTE, then keep rank 1, which returns every department tied for first.

Forgetting `termination_date IS NULL` counts former staff and can change the answer.
```

```exercise
title: Employees hired before their manager
level: Easy
topic: Self joins
company: HR tech
ordered: false
Find every employee (current or former) whose `hire_date` is **earlier** than their manager's `hire_date`.
Return `employee_id`, `employee_hire_date`, `manager_id` and `manager_hire_date`.
--- hint
Join `employees` to itself: one alias for the employee, one for the manager, matched on `e.manager_id = m.employee_id`.
--- solution
SELECT e.employee_id,
       e.hire_date AS employee_hire_date,
       m.employee_id AS manager_id,
       m.hire_date AS manager_hire_date
FROM employees AS e
JOIN employees AS m ON m.employee_id = e.manager_id
WHERE e.hire_date < m.hire_date;
--- explain
A self join treats one table as two roles. The inner join drops the CEO, who has no manager, which is what you
want here. ISO date text compares correctly with `<`.

The usual mistake is reversing the join (`e.employee_id = m.manager_id`), which pairs each person with their
reports instead of their manager.
```

```exercise
title: Orders by status in 2025
level: Easy
topic: GROUP BY
company: E-commerce
ordered: true
Count the orders placed in **2025** by `status`. Return `status` and `order_count`, sorted by `order_count`
descending, then `status` ascending.
--- hint
Use a half-open date range on `order_date`, which includes a time part.
--- solution
SELECT status,
       COUNT(*) AS order_count
FROM orders
WHERE order_date >= '2025-01-01'
  AND order_date <  '2026-01-01'
GROUP BY status
ORDER BY order_count DESC, status;
--- explain
The half-open range keeps every order placed on 31 December. `order_date <= '2025-12-31'` would drop them,
because `'2025-12-31 18:00:00'` sorts after `'2025-12-31'`. `strftime('%Y', order_date) = '2025'` also works but
prevents an index on `order_date` from being used.
```

```exercise
title: Monthly orders in 2025
level: Easy
topic: Dates
company: E-commerce
ordered: true
Count all orders (every status) placed in each month of **2025**. Return `month` as `YYYY-MM` text and
`orders`, sorted by `month`.
--- hint
`strftime('%Y-%m', order_date)` turns a timestamp into its month.
--- solution
SELECT strftime('%Y-%m', order_date) AS month,
       COUNT(*) AS orders
FROM orders
WHERE order_date >= '2025-01-01'
  AND order_date <  '2026-01-01'
GROUP BY strftime('%Y-%m', order_date)
ORDER BY month;
--- explain
Truncating the date to a month and grouping by it gives one row per month. In PostgreSQL you would write
`DATE_TRUNC('month', order_date)`, in SQL Server `DATETRUNC(month, order_date)` (2022+) or
`FORMAT(order_date, 'yyyy-MM')`, and in MySQL `DATE_FORMAT(order_date, '%Y-%m')`.
```

```exercise
title: Top five customers by revenue
level: Easy
topic: Joins and aggregation
company: E-commerce
ordered: true
Return the five customers with the highest lifetime revenue (all years, cancelled orders excluded). Return
`customer_id`, `first_name`, `last_name` and `revenue` rounded to 2 decimals, highest revenue first, ties broken
by `customer_id`.
--- hint
Join customers, orders and order_items, sum line revenue per customer, then sort and limit.
--- solution
SELECT c.customer_id, c.first_name, c.last_name,
       ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount)), 2) AS revenue
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.customer_id
JOIN order_items AS oi ON oi.order_id = o.order_id
WHERE o.status <> 'Cancelled'
GROUP BY c.customer_id, c.first_name, c.last_name
ORDER BY revenue DESC, c.customer_id
LIMIT 5;
--- explain
Revenue lives at the order-line grain, so you join down to `order_items` and sum there. Group by the key
(`customer_id`) plus the name columns you select; grouping by name alone would merge two different customers who
share a name.

Wrong answers usually use `products.unit_price` (today's list price) instead of the price actually charged, or
forget to exclude cancelled orders.
```

```exercise
title: Average list price by category
level: Easy
topic: GROUP BY
company: Retail
ordered: true
For **active** products only (`is_active = 1`), return each `category` with `product_count` and `avg_price`
(average `unit_price`, rounded to 2 decimals). Sort by `avg_price` descending.
--- hint
Filter rows with WHERE first, then group by category.
--- solution
SELECT category,
       COUNT(*) AS product_count,
       ROUND(AVG(unit_price), 2) AS avg_price
FROM products
WHERE is_active = 1
GROUP BY category
ORDER BY avg_price DESC;
--- explain
`WHERE` removes discontinued products before grouping, so they affect neither the count nor the average. Putting
`is_active = 1` in `HAVING` is an error in PostgreSQL and SQL Server, because `is_active` is neither grouped
nor aggregated, and it filters the wrong thing even where it runs.
```

```exercise
title: Missing emails by segment
level: Easy
topic: NULL handling
company: E-commerce
ordered: false
For each customer `segment`, return `customers` (total customers), `missing_email` (customers with a NULL
`email`) and `pct_missing` (missing as a percentage of the segment, rounded to 1 decimal).
--- hint
`COUNT(email)` skips NULLs while `COUNT(*)` counts every row, so the difference is the number of NULLs.
--- solution
SELECT segment,
       COUNT(*) AS customers,
       COUNT(*) - COUNT(email) AS missing_email,
       ROUND(100.0 * (COUNT(*) - COUNT(email)) / COUNT(*), 1) AS pct_missing
FROM customers
GROUP BY segment;
--- explain
`COUNT(*) - COUNT(email)` is a compact NULL counter. `SUM(CASE WHEN email IS NULL THEN 1 ELSE 0 END)` is the
explicit version and works everywhere.

Writing `100 * missing / total` with integers truncates to a whole number in SQLite, PostgreSQL and SQL Server;
multiply by `100.0` first. `email = NULL` in a CASE never matches.
```

```exercise
title: Referred customers and their referrers
level: Easy
topic: Self joins
company: E-commerce
ordered: false
List every customer who was referred by another customer. Return `customer_id`, `customer_name` (first and last
name separated by one space) and `referrer_name` (the referrer's first and last name, same format).
--- hint
`referred_by` points at another row of `customers`. Join the table to itself.
--- solution
SELECT c.customer_id,
       c.first_name || ' ' || c.last_name AS customer_name,
       r.first_name || ' ' || r.last_name AS referrer_name
FROM customers AS c
JOIN customers AS r ON r.customer_id = c.referred_by;
--- explain
The inner self join keeps only customers with a non-NULL `referred_by` that matches a real customer. `||` is the
standard concatenation operator (PostgreSQL, SQLite, Oracle); SQL Server uses `+` or `CONCAT()`, and MySQL needs
`CONCAT()` because `||` means OR there by default.
```

```exercise
title: Returns by reason
level: Easy
topic: GROUP BY
company: E-commerce
ordered: true
Summarize the `returns` table by `reason`. Return `reason`, `return_count` and `total_refund` (sum of
`refund_amount`, rounded to 2 decimals). Sort by `return_count` descending, then `reason` ascending.
--- hint
One GROUP BY, two aggregates, and a two-column ORDER BY.
--- solution
SELECT reason,
       COUNT(*) AS return_count,
       ROUND(SUM(refund_amount), 2) AS total_refund
FROM returns
GROUP BY reason
ORDER BY return_count DESC, reason;
--- explain
The second sort key makes the order fully defined when two reasons have the same count. Interviewers notice when
you add a tie-breaker without being asked.
```

```exercise
title: Store orders in 2025
level: Easy
topic: Joins and aggregation
company: Retail
ordered: true
For each store, count its **non-cancelled** orders placed in 2025. Return `store_name`, `city` and `order_count`
for all 10 stores, sorted by `order_count` descending, then `store_name`.
--- hint
Join `stores` to `orders` on `store_id`. Online and marketplace orders have no store, so they drop out of an
inner join.
--- solution
SELECT s.store_name, s.city,
       COUNT(o.order_id) AS order_count
FROM stores AS s
LEFT JOIN orders AS o
  ON o.store_id = s.store_id
 AND o.status <> 'Cancelled'
 AND o.order_date >= '2025-01-01'
 AND o.order_date <  '2026-01-01'
GROUP BY s.store_id, s.store_name, s.city
ORDER BY order_count DESC, s.store_name;
--- explain
The filters sit in the `ON` clause of a LEFT JOIN so that a store with no qualifying orders would still appear
with 0; `COUNT(o.order_id)` counts only matched orders. Moving the order filters to `WHERE` turns the LEFT JOIN
into an inner join. In this data every store has 2025 orders, so both versions return 10 rows, but only the
LEFT JOIN version keeps that promise when a store has a quiet year.
```

```exercise
title: Membership revenue by plan
level: Easy
topic: GROUP BY
company: Subscription
ordered: false
For **active** subscriptions (`end_date IS NULL`), return each `plan` with `active_subscriptions` and `mrr`
(monthly recurring revenue: the sum of `monthly_fee`, rounded to 2 decimals).
--- hint
Filter to active rows, then group by plan.
--- solution
SELECT plan,
       COUNT(*) AS active_subscriptions,
       ROUND(SUM(monthly_fee), 2) AS mrr
FROM subscriptions
WHERE end_date IS NULL
GROUP BY plan;
--- explain
MRR is the sum of the monthly fees of subscriptions active right now. Using `status = 'Active'` gives the same
result in this table, but the course defines active as `end_date IS NULL`; in an interview, say which column you
trust and why.
```

```exercise
title: Overall cancellation rate
level: Easy
topic: Conditional aggregation
company: E-commerce
ordered: false
What percentage of **all** orders were cancelled? Return one row with `cancelled_pct`, rounded to 2 decimals.
--- hint
Average a 1/0 flag, or divide a conditional count by the total. Avoid integer division.
--- solution
SELECT ROUND(100.0 * SUM(CASE WHEN status = 'Cancelled' THEN 1 ELSE 0 END) / COUNT(*), 2) AS cancelled_pct
FROM orders;
--- explain
Conditional aggregation computes the numerator and the denominator in one pass over the same rows, so they can
never disagree. `AVG(CASE WHEN status = 'Cancelled' THEN 100.0 ELSE 0 END)` is an equivalent one-liner.

`COUNT(CASE WHEN status = 'Cancelled' THEN 1 END)` also works, because COUNT skips the NULL from the missing
ELSE. `COUNT(CASE ... ELSE 0 END)` does not: it counts every row.
```

```exercise
title: Products priced above their category average
level: Easy
topic: Correlated subqueries
company: Retail
ordered: false
Return the `product_name`, `category` and `unit_price` of every product whose `unit_price` is higher than the
average `unit_price` of all products in the same category.
--- hint
A correlated subquery can compute the average for the outer row's category.
--- solution
SELECT p.product_name, p.category, p.unit_price
FROM products AS p
WHERE p.unit_price > (
  SELECT AVG(p2.unit_price)
  FROM products AS p2
  WHERE p2.category = p.category
);
--- explain
The subquery runs (logically) once per outer row, using that row's category. A window version is equally good
and often faster: compute `AVG(unit_price) OVER (PARTITION BY category)` in a CTE and filter on it.

Comparing to the overall average (no correlation) answers a different question.
```

```exercise
title: Last order date for corporate customers
level: Easy
topic: GROUP BY
company: B2B
ordered: false
For every customer in the **Corporate** segment who has placed at least one order (any status), return
`customer_id` and `last_order_date`, the date of their most recent order as `YYYY-MM-DD` text.
--- hint
`MAX(order_date)` gives the latest timestamp; `date()` strips the time.
--- solution
SELECT c.customer_id,
       date(MAX(o.order_date)) AS last_order_date
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.customer_id
WHERE c.segment = 'Corporate'
GROUP BY c.customer_id;
--- explain
`MAX` works on ISO date text because it sorts chronologically. Taking `date()` of the maximum, rather than the
maximum of `date()`, gives the same day either way here. If you also needed the order id of that last order,
`MAX` is not enough: use `ROW_NUMBER()` partitioned by customer.
```

```exercise
title: Discount code usage in 2025
level: Easy
topic: NULL handling
company: E-commerce
ordered: true
Count **non-cancelled** orders placed in 2025 by `discount_code`, showing orders without a code as `NONE`.
Return `discount_code` and `orders`, sorted by `orders` descending, then `discount_code`.
--- hint
`COALESCE(discount_code, 'NONE')` replaces NULL with a label. Group by the same expression.
--- solution
SELECT COALESCE(discount_code, 'NONE') AS discount_code,
       COUNT(*) AS orders
FROM orders
WHERE status <> 'Cancelled'
  AND order_date >= '2025-01-01'
  AND order_date <  '2026-01-01'
GROUP BY COALESCE(discount_code, 'NONE')
ORDER BY orders DESC, discount_code;
--- explain
GROUP BY already puts NULLs in one group, but a report should label it. Note that `status <> 'Cancelled'` would
also drop rows whose status is NULL; `status` is NOT NULL here, so that is safe.
```

```exercise
title: High-paying departments
level: Easy
topic: GROUP BY and HAVING
company: HR tech
ordered: true
Return the departments whose **current** employees earn an average salary above 15,00,000 (1500000). Return
`department_name` and `avg_salary` (rounded to 0 decimals), highest average first.
--- hint
Filter rows (current staff) with WHERE, filter groups (average above the threshold) with HAVING.
--- solution
SELECT d.department_name,
       ROUND(AVG(e.salary), 0) AS avg_salary
FROM employees AS e
JOIN departments AS d ON d.department_id = e.department_id
WHERE e.termination_date IS NULL
GROUP BY d.department_name
HAVING AVG(e.salary) > 1500000
ORDER BY avg_salary DESC;
--- explain
This is the WHERE-versus-HAVING question in code form. Compare the unrounded average in HAVING; filtering on the
rounded value can include or exclude a department sitting right at the threshold.
```

```exercise
title: Customers who used every channel
level: Easy
topic: GROUP BY and HAVING
company: E-commerce
ordered: false
Return the `customer_id` of every customer who has **non-cancelled** orders in all three channels (Online, Store
and Marketplace).
--- hint
Count the distinct channels per customer.
--- solution
SELECT customer_id
FROM orders
WHERE status <> 'Cancelled'
GROUP BY customer_id
HAVING COUNT(DISTINCT channel) = 3;
--- explain
`COUNT(DISTINCT channel) = 3` is the relational-division pattern: "has all of the set". Hard-coding 3 is fine
for a fixed list; for a changing list, compare to `(SELECT COUNT(DISTINCT channel) FROM orders)`.

`COUNT(channel) = 3` is wrong: it counts orders, so a customer with three online orders passes.
```
