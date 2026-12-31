---
title: Join pitfalls, fan-out and double counting
minutes: 40
job: The most expensive SQL mistakes analysts make are numbers that look plausible but are inflated by a join, so checking grain and row counts is part of every query you hand to a stakeholder.
objectives:
  - Explain fan-out and spot it when two one-to-many tables are joined to the same parent
  - Fix double counting by aggregating each table to the shared grain before joining
  - Check whether a join key is unique and whether two tables share a grain
  - Verify a join with row counts and control totals before reporting the result
review: Joining a parent to two one-to-many children multiplies rows (fan-out); aggregate each child to the parent's grain first, and verify every join with row counts and a control total.
---

Finance sends a message: "Your report says Product Revenue was budgeted at 514 million for 2025. The plan was
149 million. Where did the extra 365 million come from?" The query ran without errors. Every join condition was
logically correct. The number was still wrong by a factor of more than three, because of **fan-out**. This lesson
is about the joins that return wrong answers silently, and the habits that catch them.

## Grain: the one question to ask before every join

The **grain** of a table is what one row represents. `orders`: one row per order. `order_items`: one row per order
line. `budgets`: one row per month, account and cost center. `gl_transactions`: one row per posting.

Joining to a table whose key is unique for your join columns (many-to-one, such as order line to product) keeps
your grain. Joining to a table with several rows per key (one-to-many, such as order to order lines) changes the
grain to the finer table. That is fine if you meant it. It is a bug if you then sum a column from the coarser table.

## Fan-out: one parent, two children

A customer has many orders and many subscriptions. Join both to `customers` and every order is paired with every
subscription of the same customer:

```sql One customer, 35 orders, 2 subscriptions
SELECT COUNT(*)                          AS joined_rows,
       COUNT(DISTINCT o.order_id)        AS orders,
       COUNT(DISTINCT s.subscription_id) AS subscriptions
FROM customers c
JOIN orders        o ON o.customer_id = c.customer_id
JOIN subscriptions s ON s.customer_id = c.customer_id
WHERE c.customer_id = 53;
```

35 orders x 2 subscriptions = 70 rows. Any `COUNT(*)` or `SUM` over this result counts each order twice and each
subscription 35 times. Across all customers by segment, the damage looks like this:

```sql Fan-out inflates both sides
SELECT c.segment,
       COUNT(o.order_id)                 AS orders_naive,
       COUNT(DISTINCT o.order_id)        AS orders_true,
       COUNT(s.subscription_id)          AS subs_naive,
       COUNT(DISTINCT s.subscription_id) AS subs_true
FROM customers c
LEFT JOIN orders        o ON o.customer_id = c.customer_id
LEFT JOIN subscriptions s ON s.customer_id = c.customer_id
GROUP BY c.segment
ORDER BY c.segment;
```

Consumer subscriptions come out as 829 instead of 185. The two child tables have nothing to do with each other;
joining them through the parent creates a meaningless "every order with every subscription" product.

`COUNT(DISTINCT ...)` rescues counts, but not sums: `SUM(DISTINCT monthly_fee)` would add each **distinct fee
value** once, so two different subscriptions at ₹399 would count as one. Sums need a real fix.

### The fix: aggregate each child to the parent grain, then join

Summarize each child table to one row per customer (or per segment) separately, and only then join the summaries.
The summaries are derived tables, which you will study properly in
[Subqueries in FROM and IN](../06-subqueries-ctes/02-subqueries-in-from-and-in.html).

```sql Pre-aggregate, then join: one row per segment
SELECT c.segment,
       SUM(COALESCE(oa.orders, 0))  AS orders,
       SUM(COALESCE(sa.subs, 0))    AS subscriptions,
       SUM(COALESCE(sa.active_fees, 0)) AS active_monthly_fees
FROM customers c
LEFT JOIN (SELECT customer_id, COUNT(*) AS orders
           FROM orders
           GROUP BY customer_id) oa
  ON oa.customer_id = c.customer_id
LEFT JOIN (SELECT customer_id,
                  COUNT(*) AS subs,
                  SUM(CASE WHEN end_date IS NULL THEN monthly_fee ELSE 0 END) AS active_fees
           FROM subscriptions
           GROUP BY customer_id) sa
  ON sa.customer_id = c.customer_id
GROUP BY c.segment
ORDER BY c.segment;
```

Each derived table has exactly one row per customer, so both joins are one-to-one and nothing multiplies. The
order and subscription counts match the `COUNT(DISTINCT ...)` columns above, and the fee total is correct too.

> [!mistake] Adding DISTINCT until the number looks right
> `SELECT DISTINCT` or `SUM(DISTINCT x)` hides the symptom, not the cause, and `SUM(DISTINCT x)` silently drops
> genuine repeated values. When a total is inflated, find the join that changed the grain and pre-aggregate
> before it.

## Joining at the wrong grain

The opening story. `budgets` has one row per month, account and cost center; `gl_transactions` has many postings
for each of those combinations. Joining them directly repeats each budget row once per posting:

```sql Budget inflated by the join
SELECT ROUND(SUM(b.budget_amount), 2) AS budget_after_join,
       ROUND(SUM(t.amount), 2)        AS actual
FROM budgets b
JOIN gl_transactions t
  ON t.account_id  = b.account_id
 AND t.cost_center = b.cost_center
 AND strftime('%Y-%m', t.txn_date) = b.budget_month
WHERE b.account_id = 4000
  AND b.budget_month LIKE '2025-%';
```

The actual (about 150.5 million) is right, because transactions are the finer grain. The budget (514 million) is
wrong; the true figure is 149.49 million. The fix is to bring the actuals up to the budget's grain first:

```sql Aggregate actuals to the budget grain, then join
SELECT b.cost_center,
       ROUND(SUM(b.budget_amount), 2) AS budget,
       ROUND(SUM(a.actual), 2)        AS actual
FROM budgets b
LEFT JOIN (SELECT strftime('%Y-%m', txn_date) AS month,
                  account_id,
                  cost_center,
                  SUM(amount) AS actual
           FROM gl_transactions
           GROUP BY month, account_id, cost_center) a
  ON a.month       = b.budget_month
 AND a.account_id  = b.account_id
 AND a.cost_center = b.cost_center
WHERE b.account_id = 4000
  AND b.budget_month LIKE '2025-%'
GROUP BY b.cost_center
ORDER BY b.cost_center;
```

Both sides are now one row per month, account and cost center, so the join is one-to-one. The `LEFT JOIN` keeps a
budget line even in a month with no postings.

## Duplicate keys you did not expect

A join key you **believe** is unique sometimes is not. `salary_history` has one row per salary change, so this
"add the salary to each employee" join returns 787 rows for 220 employees:

```sql Joining on a non-unique key multiplies employees
SELECT COUNT(*)                      AS joined_rows,
       COUNT(DISTINCT e.employee_id) AS employees
FROM employees e
JOIN salary_history h ON h.employee_id = e.employee_id;
```

Before trusting a lookup join, prove the key is unique on the lookup side. For a true key, this query returns no
rows:

```sql Uniqueness check: keys that appear more than once
SELECT employee_id, COUNT(*) AS rows_per_key
FROM salary_history
GROUP BY employee_id
HAVING COUNT(*) > 1
ORDER BY rows_per_key DESC
LIMIT 5;
```

It returns rows, so `employee_id` alone is not a key of `salary_history`. Its key is
`(employee_id, effective_date)`; to get one salary per employee you must also say **which** date, such as the hire
row (`h.effective_date = e.hire_date`) or the latest one (a pattern covered in
[Latest record per key](../14-analytics-patterns/04-latest-record-dedup.html)).

The same trap appears with text keys: joining `stores` to `customers` on `city` matches each store to 25 to 87
customers. City is an attribute, not a key.

## A verification routine

Run these checks on any join that feeds a number someone will act on:

1. **Row count at each step.** Note `COUNT(*)` before and after every join. Many-to-one joins should not change it.
2. **Distinct keys.** `COUNT(DISTINCT grain_key)` should equal `COUNT(*)` when you expect one row per key.
3. **Uniqueness of the lookup key.** `GROUP BY key HAVING COUNT(*) > 1` on the "one" side should return nothing.
4. **Control total.** Compute a total from the base table alone and compare it after the join.

```sql Control total: revenue before and after adding lookups
SELECT
  (SELECT ROUND(SUM(quantity * unit_price * (1 - discount)), 2)
   FROM order_items) AS base_total,
  (SELECT ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount)), 2)
   FROM order_items oi
   JOIN orders    o ON oi.order_id   = o.order_id
   JOIN products  p ON oi.product_id = p.product_id
   JOIN customers c ON o.customer_id = c.customer_id) AS after_joins;
```

The two totals match, which proves the three lookups neither dropped nor duplicated order lines. If they differed,
you would add the joins back one at a time to find the culprit.

> [!job] Say how you checked
> When you send a number, add one line such as "Reconciled to the order_items total; 0 lines dropped by joins."
> Reviewers trust analysts who show their checks, and the habit catches your own mistakes first.

> [!dialect] Same pitfalls everywhere
> Fan-out is a property of the data, not of the database: PostgreSQL, SQL Server, MySQL and SQLite all return the
> inflated numbers without a warning. BI tools have the same problem; Power BI relationships and Looker "symmetric
> aggregates" exist largely to protect you from it.

## Practice

```exercise
title: True counts by segment
ordered: true
For each customer `segment`, return `orders` (number of distinct orders, any status) and `subscriptions`
(number of distinct subscriptions), joining `customers` to both `orders` and `subscriptions`. One row per segment,
sorted by `segment` A to Z.
--- hint
The double join fans out, so count distinct keys: `COUNT(DISTINCT o.order_id)` and `COUNT(DISTINCT s.subscription_id)`.
Use LEFT JOINs so customers missing one side still count on the other.
--- starter
SELECT c.segment,
       COUNT(o.order_id) AS orders,
       COUNT(s.subscription_id) AS subscriptions
FROM customers c
LEFT JOIN orders o ON o.customer_id = c.customer_id
LEFT JOIN subscriptions s ON s.customer_id = c.customer_id
GROUP BY c.segment
--- solution
SELECT c.segment,
       COUNT(DISTINCT o.order_id) AS orders,
       COUNT(DISTINCT s.subscription_id) AS subscriptions
FROM customers c
LEFT JOIN orders o ON o.customer_id = c.customer_id
LEFT JOIN subscriptions s ON s.customer_id = c.customer_id
GROUP BY c.segment
ORDER BY c.segment;
--- explain
Each order is repeated once per subscription of its customer and vice versa. Counting distinct keys removes the
repeats. For sums you would pre-aggregate instead.
```

```exercise
title: 2025 Product Revenue, budget versus actual
ordered: true
For account **4000** (Product Revenue) in **2025**, return `cost_center`, `budget` (sum of `budget_amount`) and
`actual` (sum of `gl_transactions.amount`), both rounded to 2 decimals. One row per cost center, sorted by
`cost_center` A to Z. The budget must equal the sum in `budgets` alone.
--- hint
Aggregate each table to one row per cost center in its own derived table, then join the two summaries on
`cost_center`.
--- starter
SELECT b.cost_center,
       ROUND(SUM(b.budget_amount), 2) AS budget,
       ROUND(SUM(t.amount), 2) AS actual
FROM budgets b
JOIN gl_transactions t
  ON t.account_id = b.account_id
 AND t.cost_center = b.cost_center
 AND strftime('%Y-%m', t.txn_date) = b.budget_month
WHERE b.account_id = 4000
  AND b.budget_month LIKE '2025-%'
GROUP BY b.cost_center
--- solution
SELECT b.cost_center,
       ROUND(b.budget, 2) AS budget,
       ROUND(a.actual, 2) AS actual
FROM (SELECT cost_center, SUM(budget_amount) AS budget
      FROM budgets
      WHERE account_id = 4000
        AND budget_month LIKE '2025-%'
      GROUP BY cost_center) b
LEFT JOIN (SELECT cost_center, SUM(amount) AS actual
           FROM gl_transactions
           WHERE account_id = 4000
             AND txn_date >= '2025-01-01'
             AND txn_date <  '2026-01-01'
           GROUP BY cost_center) a
  ON a.cost_center = b.cost_center
ORDER BY b.cost_center;
--- explain
The starter repeats every monthly budget row once per posting, inflating the budget. Summarizing both sides to
one row per cost center first makes the join one-to-one.
```

```exercise
title: Salary at hire versus today
ordered: false
For employees in department **9** (Data & Analytics), return `employee_id`, `first_name`, `hire_salary` (the
`salary_history.salary` on the row whose `effective_date` equals the employee's `hire_date`) and
`current_salary` (`employees.salary`). One row per employee.
--- hint
`salary_history` has several rows per employee. Add `h.effective_date = e.hire_date` to the join condition so
exactly one row matches.
--- starter
SELECT e.employee_id, e.first_name, h.salary AS hire_salary, e.salary AS current_salary
FROM employees e
JOIN salary_history h ON h.employee_id = e.employee_id
WHERE e.department_id = 9
--- solution
SELECT e.employee_id,
       e.first_name,
       h.salary AS hire_salary,
       e.salary AS current_salary
FROM employees e
JOIN salary_history h
  ON h.employee_id    = e.employee_id
 AND h.effective_date = e.hire_date
WHERE e.department_id = 9;
--- explain
`(employee_id, effective_date)` is the key of `salary_history`, so joining on both columns returns one row per
employee. The starter returns one row per salary change.
```

## Check your understanding

```check
You join `customers` to `orders` and to `subscriptions` and compute `SUM(s.monthly_fee)` per customer. A customer has 4 orders and 1 subscription at ₹399. What does the query report for them?
- [ ] 399
- [x] 1,596
- [ ] 0
- [ ] 2,000
> The subscription row is repeated once per order: 4 x 399 = 1,596. Pre-aggregate subscriptions per customer before
> joining, or do not join orders at all for this metric.
```

```check
Which check best proves that joining three lookup tables onto `order_items` did not drop or duplicate lines?
- [ ] The query runs without an error
- [ ] The result has no NULLs
- [x] The revenue total after the joins equals the total from `order_items` alone
- [ ] Adding `SELECT DISTINCT` does not change the row count
> A control total compares the same measure before and after. Errors and NULLs say nothing about multiplied rows.
```

```check
`budgets` is one row per month, account and cost center. `gl_transactions` is one row per posting. What is the safest way to compare them?
- [ ] Join on account only, then sum both columns
- [ ] Join on month, account and cost center, then sum both columns
- [x] Aggregate transactions to month, account and cost center first, then join
- [ ] Use `SUM(DISTINCT budget_amount)` after joining
> Joining at different grains repeats each budget row per posting. Bring the finer table up to the coarser grain
> first; `SUM(DISTINCT)` would also merge different budget lines that happen to share an amount.
```

## Key takeaways

- Know the grain of every table, and ask what one row represents after each join.
- Two one-to-many children joined to the same parent multiply each other; pre-aggregate each child first.
- `COUNT(DISTINCT)` can fix counts; nothing fixes sums except joining at the right grain.
- Prove lookup keys are unique and reconcile a control total before reporting.
