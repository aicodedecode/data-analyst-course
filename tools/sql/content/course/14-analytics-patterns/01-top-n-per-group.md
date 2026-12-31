---
title: Top N per group
minutes: 35
job: Leaderboards such as best products per category, top customers per region or the strongest store each month are some of the most common requests an analyst gets, and each one is the same three-step pattern.
objectives:
  - Build a top-N-per-group query in three steps (aggregate, rank, filter)
  - Choose ROW_NUMBER, RANK or DENSE_RANK from what the business wants to happen on a tie
  - Write the correlated-subquery alternative and explain when it is acceptable
  - Roll everything outside the top N into an "Other" row for a chart
review: Top N per group is aggregate, then rank with PARTITION BY in a CTE, then filter the rank outside; ROW_NUMBER returns exactly N rows, RANK and DENSE_RANK keep ties at the cut-off.
---

The category managers want "the top 3 products in each category by 2025 revenue" for the annual review. You met the
idea in [ranking functions](../08-window-functions/02-ranking.html). This lesson turns it into a pattern you can
apply without thinking, then deals with what goes wrong in real requests: ties at the cut-off, databases without the
function you want, and charts that need an "Other" bar.

## The three-step pattern

Every top-N-per-group query has the same shape:

1. **Aggregate** to the grain you rank: one row per product, with its revenue.
2. **Rank** inside each group with `PARTITION BY group ORDER BY measure DESC`.
3. **Filter** the rank in an outer query, because a window function cannot appear in `WHERE`.

```sql Top 3 products by 2025 revenue in each category
WITH product_rev AS (                       -- 1. one row per product
  SELECT p.category, p.product_name,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM order_items oi
  JOIN orders o   ON o.order_id = oi.order_id
  JOIN products p ON p.product_id = oi.product_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-01-01'
    AND o.order_date <  '2026-01-01'
  GROUP BY p.category, p.product_name
),
ranked AS (                                 -- 2. number products inside each category
  SELECT category, product_name, revenue,
         ROW_NUMBER() OVER (PARTITION BY category
                            ORDER BY revenue DESC, product_name) AS rn
  FROM product_rev
)
SELECT category, rn, product_name, ROUND(revenue, 2) AS revenue
FROM ranked                                 -- 3. keep the top 3
WHERE rn <= 3
ORDER BY category, rn;
```

The result has 15 rows, three for each of the five categories. Notice where each filter lives: the date and status
filters belong in step 1, because they define *which sales count*. Only the rank filter goes in step 3.

> [!mistake] Using LIMIT for a per-group question
> `ORDER BY revenue DESC LIMIT 3` returns the three best products in the whole catalog, which will all be phones.
> `LIMIT` applies once to the final result; it knows nothing about groups. "Per category", "per region" or
> "per month" in a request means you need `PARTITION BY`.

## Ties decide the function

The three ranking functions only differ when two rows have the same value. That happens far more with counts than
with money. Here is Fashion ranked by **units** sold in 2025:

```sql Units sold in Fashion, three ways to rank
WITH units AS (
  SELECT p.product_name, SUM(oi.quantity) AS units
  FROM order_items oi
  JOIN orders o   ON o.order_id = oi.order_id
  JOIN products p ON p.product_id = oi.product_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-01-01'
    AND o.order_date <  '2026-01-01'
    AND p.category = 'Fashion'
  GROUP BY p.product_name
)
SELECT product_name, units,
       ROW_NUMBER() OVER (ORDER BY units DESC, product_name) AS row_num,
       RANK()       OVER (ORDER BY units DESC)               AS rnk,
       DENSE_RANK() OVER (ORDER BY units DESC)               AS dense_rnk
FROM units
ORDER BY units DESC, product_name;
```

Two products sold 64 units and three sold 62. Ask for the "top 5" and each function gives a different answer:

| Filter | Rows kept | What the reader sees |
|---|---|---|
| `row_num <= 5` | 5 | Exactly five; one of the 64-unit products is dropped, chosen by the tie-breaker (here, alphabetically) |
| `rnk <= 5` | 6 | Both 64-unit products share 5th place |
| `dense_rnk <= 6` | 9 | Six distinct unit values, so all three 62-unit products are in |

There is no universally correct choice; there is the one the stakeholder agreed to. A dashboard tile with five slots
needs `ROW_NUMBER` with a documented tie-breaker. A sales contest where two reps tie for third should use `RANK` so
nobody is unfairly cut. "The three highest *distinct* prices" is `DENSE_RANK`. When the request does not say, ask, or
use `RANK` and mention in your notes that ties made the list longer.

## The correlated-subquery alternative

Before window functions were common (MySQL only gained them in version 8.0), analysts wrote top N per group with a
correlated subquery: keep a row if fewer than N rows in the same group beat it.

```sql Top 3 per category without window functions
WITH product_rev AS (
  SELECT p.category, p.product_name,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM order_items oi
  JOIN orders o   ON o.order_id = oi.order_id
  JOIN products p ON p.product_id = oi.product_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-01-01'
    AND o.order_date <  '2026-01-01'
  GROUP BY p.category, p.product_name
)
SELECT a.category, a.product_name, ROUND(a.revenue, 2) AS revenue
FROM product_rev a
WHERE (SELECT COUNT(*)
       FROM product_rev b
       WHERE b.category = a.category
         AND b.revenue  > a.revenue) < 3
ORDER BY a.category, a.revenue DESC;
```

It returns the same 15 rows. Counting the rows that are *strictly greater* is exactly how `RANK` works (rank = 1 +
number of rows ahead of you), so this version keeps ties at the cut-off, like `RANK() <= 3`. It is worth knowing for
two reasons: you will meet it in older code, and interviewers sometimes ask for it. In production prefer the window
version. The subquery runs once per row, so on a large table it compares every row with every other row in its group.

> [!dialect] Shortcuts in other databases
> Snowflake, BigQuery and Databricks filter windows directly with `QUALIFY`. PostgreSQL and SQL Server can run a
> "top N" subquery once per group with a lateral join, which is fast when an index matches the `ORDER BY`. SQL Server's
> `TOP (n) WITH TIES` and PostgreSQL 13+'s `FETCH FIRST n ROWS WITH TIES` keep ties like `RANK`.

```snowflake
SELECT category, product_name, revenue
FROM product_rev
QUALIFY RANK() OVER (PARTITION BY category ORDER BY revenue DESC) <= 3;
```

```postgres
-- One small "top 3" query per category, run by the lateral join
SELECT c.category, t.product_name, t.revenue
FROM (SELECT DISTINCT category FROM product_rev) AS c
CROSS JOIN LATERAL (
  SELECT r.product_name, r.revenue
  FROM product_rev AS r
  WHERE r.category = c.category
  ORDER BY r.revenue DESC
  FETCH FIRST 3 ROWS WITH TIES
) AS t;
```

```tsql
SELECT c.category, t.product_name, t.revenue
FROM (SELECT DISTINCT category FROM product_rev) AS c
CROSS APPLY (
  SELECT TOP (3) WITH TIES r.product_name, r.revenue
  FROM product_rev AS r
  WHERE r.category = c.category
  ORDER BY r.revenue DESC
) AS t;
```

## Top N plus "Other"

Charts with 46 product bars are unreadable, so a common request is "top 3 per category, everything else as
Other". Rank as before, then relabel instead of filtering:

```sql Top 3 products per category, the rest grouped as Other
WITH product_rev AS (
  SELECT p.category, p.product_name,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM order_items oi
  JOIN orders o   ON o.order_id = oi.order_id
  JOIN products p ON p.product_id = oi.product_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-01-01'
    AND o.order_date <  '2026-01-01'
  GROUP BY p.category, p.product_name
),
ranked AS (
  SELECT category, product_name, revenue,
         ROW_NUMBER() OVER (PARTITION BY category
                            ORDER BY revenue DESC, product_name) AS rn
  FROM product_rev
)
SELECT category,
       CASE WHEN rn <= 3 THEN product_name ELSE 'Other' END AS product_group,
       ROUND(SUM(revenue), 2) AS revenue
FROM ranked
GROUP BY category, CASE WHEN rn <= 3 THEN product_name ELSE 'Other' END
ORDER BY category, MIN(rn);
```

Each category now has four rows, and the revenue still adds up to the category total because nothing was filtered
out. `ORDER BY MIN(rn)` keeps the top 3 in rank order and puts Other last, since its smallest rank is 4. Here
`ROW_NUMBER` is the right function: with `RANK`, a tie at third place would put four named products on the chart.

> [!tip] Rank on the unrounded value
> Round only in the final `SELECT`. If you round in step 1, two products that differ by a fraction of a rupee become
> a tie, and the ranking changes.

## Practice

```exercise
title: Two highest-paid people per department
ordered: false
For each department, return the **two highest-paid active employees** (active means `termination_date IS NULL`).
Return `department_id`, `first_name`, `last_name` and `salary`. If two people earn the same, the one with the lower
`employee_id` ranks higher, so every department returns at most two rows.
--- hint
Rank in a CTE with `ROW_NUMBER() OVER (PARTITION BY department_id ORDER BY salary DESC, employee_id)`, filter active
employees inside the CTE, then keep `rn <= 2` outside.
--- starter
WITH ranked AS (
  SELECT department_id, first_name, last_name, salary,
         ROW_NUMBER() OVER (PARTITION BY department_id ORDER BY salary DESC, employee_id) AS rn
  FROM employees
  WHERE termination_date IS NULL
)
SELECT department_id, first_name, last_name, salary
FROM ranked
--- solution
WITH ranked AS (
  SELECT department_id, first_name, last_name, salary,
         ROW_NUMBER() OVER (PARTITION BY department_id
                            ORDER BY salary DESC, employee_id) AS rn
  FROM employees
  WHERE termination_date IS NULL
)
SELECT department_id, first_name, last_name, salary
FROM ranked
WHERE rn <= 2;
--- explain
The Executive department has a single active employee, so it returns one row: top N per group never invents rows.
The active filter sits inside the CTE so that people who left cannot take a top-2 slot.
```

```exercise
title: Top 3 customers per region in 2025
ordered: true
Find each region's **three biggest customers by 2025 revenue** (line revenue `quantity * unit_price * (1 - discount)`,
cancelled orders excluded, orders placed in 2025). Use the region on the order. Return `region`, `customer_id` and
`revenue` rounded to 2 decimals, at most three rows per region. Break revenue ties by the lower `customer_id`. Sort by
`region`, then revenue from highest to lowest.
--- hint
Aggregate to one row per region and customer, rank with `ROW_NUMBER() OVER (PARTITION BY region ORDER BY revenue DESC,
customer_id)`, filter `rn <= 3`, and sort by `region, rn`.
--- solution
WITH cust_rev AS (
  SELECT o.region, o.customer_id,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-01-01'
    AND o.order_date <  '2026-01-01'
  GROUP BY o.region, o.customer_id
),
ranked AS (
  SELECT region, customer_id, revenue,
         ROW_NUMBER() OVER (PARTITION BY region
                            ORDER BY revenue DESC, customer_id) AS rn
  FROM cust_rev
)
SELECT region, customer_id, ROUND(revenue, 2) AS revenue
FROM ranked
WHERE rn <= 3
ORDER BY region, rn;
--- explain
Sorting by `rn` reproduces the ranking order exactly, including the tie-breaker, which `ORDER BY revenue DESC` alone
would not guarantee. Fifteen rows: three for each of the five regions.
```

```exercise
title: Top 5 by units, ties included
ordered: false
For each product category, list the products in the **top 5 by units sold in 2025** (sum of `quantity`, cancelled
orders excluded, orders placed in 2025), and **keep every product tied at the cut-off**: if two products share 5th
place, both appear. Return `category`, `product_name` and `units`.
--- hint
`ROW_NUMBER` always stops at exactly five. Use a function that gives tied rows the same number, then keep numbers up
to 5.
--- solution
WITH units AS (
  SELECT p.category, p.product_name, SUM(oi.quantity) AS units
  FROM order_items oi
  JOIN orders o   ON o.order_id = oi.order_id
  JOIN products p ON p.product_id = oi.product_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-01-01'
    AND o.order_date <  '2026-01-01'
  GROUP BY p.category, p.product_name
),
ranked AS (
  SELECT category, product_name, units,
         RANK() OVER (PARTITION BY category ORDER BY units DESC) AS rnk
  FROM units
)
SELECT category, product_name, units
FROM ranked
WHERE rnk <= 5;
--- explain
The result has 26 rows, not 25: in Fashion two products tie at 64 units for 5th place and both are kept. Here
`DENSE_RANK() <= 5` happens to return the same rows, because the tie is at the boundary and no earlier ties exist.
After an earlier tie the two would differ: `DENSE_RANK` would then admit more products than `RANK`.
```

## Check your understanding

```check
A stakeholder wants "the 3 best-selling products per category" for a dashboard with exactly three slots per
category. Units sold often tie. What should you use?
- [ ] `RANK()` filtered with `<= 3`
- [ ] `DENSE_RANK()` filtered with `<= 3`
- [x] `ROW_NUMBER()` with a documented tie-breaker in its `ORDER BY`, filtered with `<= 3`
- [ ] `ORDER BY units DESC LIMIT 3`
> Only ROW_NUMBER guarantees exactly three rows per group, and the tie-breaker makes the choice repeatable. RANK and
> DENSE_RANK can return more than three when there are ties, which breaks a fixed layout, and LIMIT ignores the
> categories entirely.
```

```check
What does this correlated filter keep?

    WHERE (SELECT COUNT(*) FROM product_rev b
           WHERE b.category = a.category AND b.revenue > a.revenue) < 3

- [ ] Exactly three products per category
- [x] The same rows as `RANK() OVER (PARTITION BY category ORDER BY revenue DESC) <= 3`
- [ ] The same rows as `DENSE_RANK() OVER (PARTITION BY category ORDER BY revenue DESC) <= 3`
- [ ] The three lowest-revenue products per category
> A product's RANK is one plus the number of products strictly ahead of it, so "fewer than 3 ahead" is "rank 3 or
> better". Tied products have the same count, so ties at the cut-off are all kept, which is why it is not exactly
> three rows. DENSE_RANK would count distinct values ahead instead of rows.
```

```check
You compute the top 3 products per category by 2025 revenue. Where should the condition `o.order_date >= '2025-01-01'`
go?
- [x] In the aggregation step, before ranking
- [ ] In the outer query, next to `rn <= 3`
- [ ] In the window: `OVER (PARTITION BY category WHERE order_date >= '2025-01-01')`
- [ ] It does not matter; the result is the same
> The date filter defines which sales count, so it must be applied before revenue is summed and ranked. The ranked
> CTE no longer has an order date to filter on, and OVER has no WHERE clause. Filtering after ranking would rank on
> all-time revenue and then keep a different set of products.
```

## Key takeaways

- Aggregate, rank with `PARTITION BY`, then filter the rank in an outer query.
- `ROW_NUMBER` returns exactly N rows (add a tie-breaker); `RANK` keeps ties at the cut-off; `DENSE_RANK` counts
  distinct values.
- The correlated "fewer than N rows beat me" filter behaves like `RANK`, but scales poorly.
- For charts, relabel ranks above N as "Other" instead of filtering them out, so totals still add up.
