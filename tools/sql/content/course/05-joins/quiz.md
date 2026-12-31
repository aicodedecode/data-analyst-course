---
title: "Module quiz: Joining tables"
---

Twelve questions on everything in this module. Several show a query a colleague wrote; read it the way the
database would, not the way the author intended.

```check
`orders` has 2,957 rows; 902 have a `store_id`, and each of those matches a store. How many rows does
`SELECT * FROM orders o LEFT JOIN stores s ON o.store_id = s.store_id` return?
- [ ] 902
- [x] 2,957
- [ ] 10
- [ ] 3,859
> A LEFT JOIN keeps every order. Orders with a store get one matching row each (a store id is unique in `stores`),
> and orders without one appear once with NULL store columns. An inner join would return 902.
```

```check
Which query fails with an error rather than returning rows?
- [ ] `SELECT o.region FROM orders o JOIN stores s ON o.store_id = s.store_id`
- [x] `SELECT region FROM orders o JOIN stores s ON o.store_id = s.store_id`
- [ ] `SELECT s.region FROM orders o JOIN stores s ON o.store_id = s.store_id`
- [ ] `SELECT store_id FROM orders o JOIN stores s USING (store_id)`
> Both tables have `region`, so an unqualified `region` is ambiguous. With `USING`, the key column is merged and may
> be named without a prefix.
```

```check
A colleague wants every customer with their 2025 order count, including zeros, and writes:

    SELECT c.customer_id, COUNT(o.order_id)
    FROM customers c
    LEFT JOIN orders o ON o.customer_id = c.customer_id
    WHERE o.order_date >= '2025-01-01'
    GROUP BY c.customer_id;

What is wrong?
- [ ] `COUNT(o.order_id)` should be `COUNT(*)`
- [x] The date filter in `WHERE` removes customers without a 2025 order, so no zeros appear
- [ ] LEFT JOIN cannot be combined with GROUP BY
- [ ] Nothing; the query is correct
> For customers without a 2025 order, `o.order_date` is NULL and the WHERE condition is not true, so their rows are
> dropped. Move the date test into `ON`. Switching to `COUNT(*)` would make zeros show as 1.
```

```check
Which query lists the customers who have **never** placed an order?
- [ ] `SELECT c.* FROM customers c JOIN orders o ON o.customer_id = c.customer_id WHERE o.order_id IS NULL`
- [ ] `SELECT c.* FROM customers c LEFT JOIN orders o ON o.customer_id = c.customer_id WHERE o.discount_code IS NULL`
- [x] `SELECT c.* FROM customers c WHERE NOT EXISTS (SELECT 1 FROM orders o WHERE o.customer_id = c.customer_id)`
- [ ] `SELECT c.* FROM customers c WHERE EXISTS (SELECT 1 FROM orders o WHERE o.customer_id <> c.customer_id)`
> NOT EXISTS is the direct anti join. The inner join can never produce NULL order ids. Testing the nullable
> `discount_code` also keeps every customer who has an order without a code. The last option is true for almost
> everyone, because some other customer's order always exists.
```

```check
`customers.referred_by` is NULL for most customers. What does this return?

    SELECT COUNT(*) FROM customers
    WHERE customer_id NOT IN (SELECT referred_by FROM customers);

- [ ] The number of customers who never referred anyone
- [ ] The number of customers who were not referred
- [x] 0, because the subquery contains NULL
- [ ] An error
> `x NOT IN (..., NULL)` includes `x <> NULL`, which is UNKNOWN, so the condition is never true. Use NOT EXISTS, or
> filter `WHERE referred_by IS NOT NULL` inside the subquery.
```

```check
You need customers who have at least one subscription, each listed once, with only customer columns. Which is the most direct approach?
- [ ] `JOIN subscriptions` and hope each customer has only one
- [x] `WHERE EXISTS (SELECT 1 FROM subscriptions s WHERE s.customer_id = c.customer_id)`
- [ ] `CROSS JOIN subscriptions`
- [ ] `LEFT JOIN subscriptions ... WHERE s.subscription_id IS NULL`
> A semi join returns each customer once regardless of how many subscriptions match. A plain join repeats customers
> who re-subscribed, and the last option is the anti join (no subscription).
```

```check
What does this query return?

    SELECT COUNT(DISTINCT c.customer_id)
    FROM customers c
    LEFT JOIN orders o ON o.customer_id = c.customer_id
    JOIN order_items oi ON oi.order_id = o.order_id;

- [ ] Every customer, because the first join is a LEFT JOIN
- [x] Only customers who have at least one order line
- [ ] Only customers with no orders
- [ ] An error, because inner and outer joins cannot be mixed
> The inner join to `order_items` needs `o.order_id` to match, which fails for the NULLs the left join produced.
> Make the second join a LEFT JOIN too.
```

```check
To show each employee next to their manager's name, which join condition is correct?
- [x] `FROM employees e LEFT JOIN employees m ON e.manager_id = m.employee_id`
- [ ] `FROM employees e LEFT JOIN employees m ON e.employee_id = m.manager_id`
- [ ] `FROM employees e LEFT JOIN employees m ON e.manager_id = m.manager_id`
- [ ] `FROM employees e JOIN managers m ON e.manager_id = m.employee_id`
> The employee's `manager_id` points at the manager's `employee_id`. The second option reverses the roles (it pairs
> each person with their direct reports), and there is no `managers` table.
```

```check
You cross join 12 months with 10 stores and LEFT JOIN `orders` to count orders per cell. What is the row count of the final result, grouped by store and month?
- [ ] The number of store-months that had orders
- [x] 120
- [ ] 22
- [ ] The number of orders
> The grid has 12 x 10 = 120 combinations, and the LEFT JOIN plus GROUP BY returns one row per combination, with 0
> where no order matched.
```

```check
A report joins `customers` to both `orders` and `subscriptions`, then sums `monthly_fee`. The total is far higher than the sum in `subscriptions`. What is the cause?
- [ ] `monthly_fee` contains NULLs
- [x] Fan-out: each subscription row repeats once per order of the same customer
- [ ] SUM ignores duplicates
- [ ] The subscriptions table has duplicate primary keys
> Two one-to-many tables joined to the same parent multiply each other. Aggregate subscriptions to one row per
> customer before joining, or leave orders out of this metric.
```

```check
Your team uses MySQL and needs every row from `a` and from `b`, matched where possible. Which is exact?
- [ ] `SELECT ... FROM a FULL OUTER JOIN b ON a.id = b.id`
- [ ] `SELECT ... FROM a LEFT JOIN b ON a.id = b.id UNION SELECT ... FROM a JOIN b ON a.id = b.id`
- [x] `a LEFT JOIN b`, then `UNION ALL` the rows of `a RIGHT JOIN b` where `a.id IS NULL`
- [ ] `SELECT ... FROM a CROSS JOIN b`
> MySQL has no FULL OUTER JOIN. The left join supplies all of `a`; the filtered right join adds only the `b` rows
> without a match. The second option never adds the unmatched `b` rows (its second half is an inner join), and
> plain `UNION` would also remove genuinely duplicated rows.
```

```check
Which check proves that adding three lookup joins to `order_items` neither dropped nor duplicated lines?
- [ ] The query has no NULLs in the result
- [ ] `SELECT DISTINCT` returns the same number of rows
- [x] Total revenue after the joins equals total revenue computed from `order_items` alone
- [ ] The query finishes in under a second
> A control total measures the same thing before and after the joins. A drop shows as a lower total, fan-out as a
> higher one.
```
