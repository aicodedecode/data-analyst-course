---
title: CROSS JOIN and generating combinations
minutes: 30
job: Dashboards need a row for every store and every month, even months with no sales, and building that complete grid before joining the facts is what CROSS JOIN is for.
objectives:
  - Produce every combination of two sets with CROSS JOIN and predict the row count
  - Build a complete dimension grid (month x store, month x category) and left join facts onto it
  - Zero-fill missing combinations with COUNT and COALESCE
  - Recognize an accidental cross join from a missing join condition
review: CROSS JOIN pairs every row of one table with every row of another (rows = m x n); use it to build a complete grid, then LEFT JOIN the facts so missing combinations show as zero.
---

The retail director looks at a chart of monthly orders per store and asks why Ahmedabad has no bar for March.
Did the store sell nothing, or is the data missing? A `GROUP BY` over `orders` cannot tell you, because a month
with zero orders produces **no row** at all. To show zeros, you first need a row for every store and every month,
and only then count the orders that fall into each. Building that grid is the job of `CROSS JOIN`.

## Every combination

`CROSS JOIN` has no `ON` clause. It pairs every row of the left table with every row of the right table, a
**Cartesian product**. If one side has *m* rows and the other *n*, the result has *m x n* rows.

```sql Every store paired with every sales channel
SELECT s.store_name,
       ch.channel
FROM stores s
CROSS JOIN (SELECT DISTINCT channel FROM orders) ch
ORDER BY s.store_id, ch.channel;
```

10 stores x 3 channels = 30 rows. The parenthesized `SELECT DISTINCT` builds a one-column list of channels and is
used like a table (a derived table; see
[Subqueries in FROM and IN](../06-subqueries-ctes/02-subqueries-in-from-and-in.html)).

Always predict the size before running a cross join. 10 x 3 is harmless; `orders` x `order_items` would be
2,957 x 5,167, more than 15 million rows.

## Building a month list

The grid needs a list of months. Brightcart's `budgets` table happens to have exactly one entry per month for
2024 and 2025 in `budget_month`, so its distinct values make a reliable calendar:

```sql The 12 months of 2025
SELECT DISTINCT budget_month AS month
FROM budgets
WHERE budget_month LIKE '2025-%'
ORDER BY month;
```

Do **not** build the calendar from the fact table itself (`SELECT DISTINCT strftime('%Y-%m', order_date) FROM orders`):
a month with no orders anywhere would be missing from the calendar too, which is the very gap you are trying to
expose. Real warehouses keep a calendar (date dimension) table for this purpose, and you can generate one with a
recursive query, covered in [Recursive CTEs](../06-subqueries-ctes/05-recursive-ctes.html).

## Grid first, then facts: zero-filling

The pattern has two steps:

1. `CROSS JOIN` the dimensions to get every combination (store x month).
2. `LEFT JOIN` the facts onto the grid, so combinations without facts survive with NULLs, and count the fact key.

```sql Non-cancelled orders per store per month in 2025, zeros included
SELECT s.store_name,
       m.month,
       COUNT(o.order_id) AS orders
FROM stores s
CROSS JOIN (SELECT DISTINCT budget_month AS month
            FROM budgets
            WHERE budget_month LIKE '2025-%') m
LEFT JOIN orders o
  ON o.store_id = s.store_id
 AND strftime('%Y-%m', o.order_date) = m.month
 AND o.status <> 'Cancelled'
GROUP BY s.store_id, s.store_name, m.month
ORDER BY orders, s.store_id, m.month
LIMIT 12;
```

The full result has 120 rows (10 stores x 12 months), and 9 of them are 0. Ahmedabad had no non-cancelled
orders in March, April, May or July 2025, which is now a fact on the chart rather than a missing bar. Everything
you learned about outer joins applies: the order conditions sit in `ON`, and you count `o.order_id`, not `*`.

For sums, wrap the aggregate in `COALESCE` so an empty cell shows 0 instead of NULL:

```sql Revenue per category per month, East region, 2025
SELECT m.month,
       p.category,
       ROUND(COALESCE(SUM(oi.quantity * oi.unit_price * (1 - oi.discount)), 0), 2) AS revenue
FROM (SELECT DISTINCT budget_month AS month
      FROM budgets
      WHERE budget_month LIKE '2025-%') m
CROSS JOIN (SELECT DISTINCT category FROM products) p
LEFT JOIN orders o
  ON strftime('%Y-%m', o.order_date) = m.month
 AND o.region = 'East'
 AND o.status <> 'Cancelled'
LEFT JOIN order_items oi
  ON oi.order_id = o.order_id
 AND oi.product_id IN (SELECT product_id FROM products WHERE category = p.category)
GROUP BY m.month, p.category
ORDER BY revenue, m.month, p.category
LIMIT 8;
```

60 rows, four of them 0. This version works but is awkward: every East order is joined to every category, and the
`IN` filter throws most lines away. In the next module you will pre-aggregate the facts in a subquery or CTE and
join the small summary onto the grid, which is the cleaner habit.

> [!tip] Zero-fill in the database, not the chart
> BI tools can sometimes "show items with no data", but only for values they already know. A grid built in SQL
> makes zeros explicit, keeps averages honest (a month with 0 orders lowers the average; a missing month does not)
> and lets the next step, such as month-over-month change, compare the right months.

## When a cross join is an accident

A join with a missing or always-true condition behaves like a cross join. The old comma syntax makes this easy to
do by mistake:

```sql A forgotten join condition multiplies rows
SELECT COUNT(*) AS row_count
FROM stores s, departments d;
```

90 rows: 10 stores x 9 departments, with no relationship between them. On large tables this is how a query
"hangs" or a total comes out thousands of times too big.

> [!mistake] Reading a huge row count as real data
> If a join's row count is close to the product of the two table sizes, you almost certainly lost or mistyped a
> join condition. Compare `COUNT(*)` after the join with the row count of the table at your intended grain.

> [!dialect] CROSS JOIN syntax
> `CROSS JOIN` and the comma form `FROM a, b` are standard and work in PostgreSQL, SQL Server, MySQL, Oracle and
> SQLite. MySQL and SQLite also accept `CROSS JOIN ... ON` and treat it as an inner join; PostgreSQL, SQL Server
> and Oracle reject `ON` after `CROSS JOIN`. Do not rely on it. SQLite treats `CROSS JOIN` as a hint and never reorders its tables, which you can use to steer the
> query planner. SQL Server's `CROSS APPLY` is a different feature (a lateral join), not a Cartesian product.
> PostgreSQL can generate a calendar directly with `generate_series`:

```postgres
SELECT m::date AS month, s.store_name
FROM generate_series(DATE '2025-01-01', DATE '2025-12-01', INTERVAL '1 month') AS m
CROSS JOIN stores AS s;
```

## Practice

```exercise
title: Region and category grid
ordered: false
Return every combination of the distinct store `region` values (from `stores`) and the distinct product
`category` values (from `products`). Return `region` and `category`, one row per combination.
--- hint
Cross join two `SELECT DISTINCT` derived tables. Expect 4 regions x 5 categories = 20 rows.
--- starter
SELECT DISTINCT region
FROM stores
--- solution
SELECT r.region, c.category
FROM (SELECT DISTINCT region FROM stores) r
CROSS JOIN (SELECT DISTINCT category FROM products) c;
--- explain
Cross joining the full tables (10 stores x 46 products) and then using DISTINCT would also work, but reducing each
side to its distinct values first keeps the intermediate result small.
```

```exercise
title: Store orders per month with zeros
ordered: false
For each store and each month of **2025**, count the store's **non-cancelled** orders. Return `store_name`,
`month` (text `YYYY-MM`) and `orders`, one row per store and month (120 rows), with 0 where a store had no such
order. Use `SELECT DISTINCT budget_month FROM budgets` for the list of months.
--- hint
`stores CROSS JOIN` the 2025 months, then `LEFT JOIN orders` with the store, month and status conditions in `ON`.
Count `o.order_id`.
--- starter
SELECT s.store_name, strftime('%Y-%m', o.order_date) AS month, COUNT(*) AS orders
FROM orders o
JOIN stores s ON o.store_id = s.store_id
WHERE o.status <> 'Cancelled'
  AND o.order_date >= '2025-01-01'
GROUP BY s.store_name, month
--- solution
SELECT s.store_name,
       m.month,
       COUNT(o.order_id) AS orders
FROM stores s
CROSS JOIN (SELECT DISTINCT budget_month AS month
            FROM budgets
            WHERE budget_month LIKE '2025-%') m
LEFT JOIN orders o
  ON o.store_id = s.store_id
 AND strftime('%Y-%m', o.order_date) = m.month
 AND o.status <> 'Cancelled'
GROUP BY s.store_id, s.store_name, m.month;
--- explain
The starter only returns store-months that had orders (111 rows). The grid guarantees all 120, and the LEFT JOIN
with `COUNT(o.order_id)` turns empty cells into 0.
```

```exercise
title: Signups by month and segment
ordered: true
For every month of **2025** and every customer `segment`, count the customers whose `signup_date` falls in that
month. Return `month` (text `YYYY-MM`), `segment` and `signups`, with 0 for empty combinations. Use the 2025
values of `budgets.budget_month` for months and the distinct `customers.segment` values for segments. Sort by
`month`, then `segment`, both ascending.
--- hint
Cross join the months with the distinct segments, then `LEFT JOIN customers` on the segment and
`strftime('%Y-%m', signup_date) = month`.
--- solution
SELECT m.month,
       sg.segment,
       COUNT(c.customer_id) AS signups
FROM (SELECT DISTINCT budget_month AS month
      FROM budgets
      WHERE budget_month LIKE '2025-%') m
CROSS JOIN (SELECT DISTINCT segment FROM customers) sg
LEFT JOIN customers c
  ON c.segment = sg.segment
 AND strftime('%Y-%m', c.signup_date) = m.month
GROUP BY m.month, sg.segment
ORDER BY m.month, sg.segment;
--- explain
12 months x 3 segments gives 36 rows. Month and segment together are unique in the grid, so the sort is fully
determined.
```

## Check your understanding

```check
`products` has 46 rows and `stores` has 10. How many rows does `SELECT * FROM products CROSS JOIN stores` return?
- [ ] 56
- [ ] 46
- [x] 460
- [ ] 10
> A cross join returns every pairing: 46 x 10 = 460.
```

```check
You cross join stores with months and then write `JOIN orders o ON ...` (an inner join) to count orders. What happens to store-months with no orders?
- [ ] They show 0
- [ ] They show NULL
- [x] They disappear, so the grid no longer guarantees every combination
- [ ] The query fails
> An inner join needs a matching order, so empty cells are dropped. The facts must be LEFT JOINed onto the grid.
```

```check
Why is `SELECT DISTINCT strftime('%Y-%m', order_date) FROM orders` a poor calendar for zero-filling monthly order counts?
- [ ] `strftime` cannot produce months
- [x] A month with no orders at all would be missing from the calendar itself
- [ ] DISTINCT is not allowed inside a cross join
- [ ] It returns dates in the wrong order
> The calendar must come from an independent source (a date table, a generated series or another complete list),
> or the gaps you want to show are already gone.
```

## Key takeaways

- `CROSS JOIN` returns every combination: rows = m x n. Predict the size first.
- Zero-fill in two steps: cross join the dimensions into a grid, then left join the facts and count the fact key.
- Build calendars from an independent list, never from the fact table you are measuring.
- A row count near the product of two table sizes means a missing join condition.
