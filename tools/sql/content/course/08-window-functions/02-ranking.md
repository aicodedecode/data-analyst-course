---
title: ROW_NUMBER, RANK, DENSE_RANK and NTILE
minutes: 35
job: Requests such as top 3 products per category, each customer's latest order, or spend quartiles arrive every week, and each one is a ranking function plus a filter.
objectives:
  - Choose between ROW_NUMBER, RANK and DENSE_RANK based on how ties should be numbered
  - Return the top N rows per group by filtering a ranked subquery or CTE
  - Make ROW_NUMBER deterministic with a tie-breaker
  - Split rows into equal-sized buckets with NTILE and explain how it handles remainders
review: ROW_NUMBER gives unique numbers (ties broken arbitrarily unless you add a tie-breaker), RANK leaves gaps after ties, DENSE_RANK does not; to keep the top N, rank in a CTE and filter outside.
---

The merchandising team wants "the three best-selling products in each category for 2025". `ORDER BY revenue DESC
LIMIT 3` gives the top three overall, not per category. You need to number the products inside each category and
keep numbers 1 to 3. Ranking functions do the numbering.

## Three ways to number rows

Ranking functions take no argument; what matters is the `ORDER BY` inside `OVER`, which decides who comes first.
They differ only in how they treat **ties** (rows with the same sort value). Grocery has three products priced at
₹179, which makes the difference visible:

```sql ROW_NUMBER, RANK and DENSE_RANK on the same ordering
SELECT product_name, unit_price,
       ROW_NUMBER() OVER (ORDER BY unit_price DESC) AS row_num,
       RANK()       OVER (ORDER BY unit_price DESC) AS rnk,
       DENSE_RANK() OVER (ORDER BY unit_price DESC) AS dense_rnk
FROM products
WHERE category = 'Grocery'
ORDER BY unit_price DESC, product_name;
```

| Function | Ties get | After a 3-way tie at 5 | Use it when |
|---|---|---|---|
| `ROW_NUMBER()` | different numbers | 5, 6, 7, then 8 | you need exactly one row per position (dedup, latest record) |
| `RANK()` | the same number | 5, 5, 5, then **8** | "competition" ranking: three people tied for 5th, nobody is 6th |
| `DENSE_RANK()` | the same number | 5, 5, 5, then **6** | you want the Nth distinct value (second-highest salary) |

Always give a ranking function an `ORDER BY` inside `OVER`: SQL Server and Oracle reject it without one. The
databases that accept it treat every row as tied, so `ROW_NUMBER` numbers the rows in no guaranteed order and
`RANK` gives every row 1. Use `DESC` when "biggest" should be number 1.

## Ranking inside groups

Add `PARTITION BY` and the numbering restarts at 1 in each partition:

```sql Price rank within each category
SELECT category, product_name, unit_price,
       DENSE_RANK() OVER (PARTITION BY category ORDER BY unit_price DESC) AS price_rank
FROM products
ORDER BY category, price_rank, product_name;
```

## Top N per group: rank in a CTE, filter outside

Window functions run after `WHERE`, so you cannot write `WHERE ROW_NUMBER() OVER (...) <= 3`. The standard
pattern is two steps: compute the rank in a CTE (or subquery), then filter the CTE.

```sql Top 3 products by 2025 revenue in each category
WITH product_rev AS (
  SELECT p.category, p.product_name,
         ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount)), 2) AS revenue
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
         ROW_NUMBER() OVER (PARTITION BY category ORDER BY revenue DESC, product_name) AS rn
  FROM product_rev
)
SELECT category, rn, product_name, revenue
FROM ranked
WHERE rn <= 3
ORDER BY category, rn;
```

Fifteen rows: three per category. Choose the function by what the business wants on a tie. `ROW_NUMBER` always
returns exactly three per category. `RANK() ... WHERE rnk <= 3` returns four or more rows if two products tie for
third, which is often the fairer answer for a leaderboard.

> [!dialect] QUALIFY: filtering windows without a subquery
> Snowflake, BigQuery and Databricks (also DuckDB and Teradata) have a `QUALIFY` clause that filters on window
> results, the way `HAVING` filters on aggregates. PostgreSQL, SQL Server, MySQL and SQLite do not have it, so the
> CTE pattern above is the portable one.

```snowflake
SELECT category, product_name, revenue
FROM product_rev
QUALIFY ROW_NUMBER() OVER (PARTITION BY category ORDER BY revenue DESC) <= 3;
```

## Latest record per key

The same pattern with `ORDER BY ... DESC` and `rn = 1` keeps one row per group: each customer's most recent order,
each employee's current salary row, the newest copy of a duplicated record.

```sql Each customer's most recent order
WITH ranked AS (
  SELECT customer_id, order_id, order_date, status,
         ROW_NUMBER() OVER (PARTITION BY customer_id
                            ORDER BY order_date DESC, order_id DESC) AS rn
  FROM orders
)
SELECT customer_id, order_id, order_date, status
FROM ranked
WHERE rn = 1
ORDER BY customer_id
LIMIT 10;
```

> [!mistake] ROW_NUMBER without a tie-breaker
> If two rows tie on the `ORDER BY` inside `OVER`, `ROW_NUMBER` picks between them arbitrarily, and the choice can
> change between runs, servers or after an index is added. Your "latest order" or "top 3" then silently changes.
> Always end the window's `ORDER BY` with a unique column, such as `order_id DESC` above, so the numbering is
> fully determined.

## NTILE: equal-sized buckets

`NTILE(n)` splits the ordered rows into `n` buckets of (nearly) equal size and returns the bucket number. Analysts
use it for quartiles (`NTILE(4)`), deciles (`NTILE(10)`) and A/B/C segments.

```sql Customers in spend quartiles (1 = top spenders)
WITH spend AS (
  SELECT o.customer_id,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS lifetime_spend
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
  GROUP BY o.customer_id
),
bucketed AS (
  SELECT customer_id, lifetime_spend,
         NTILE(4) OVER (ORDER BY lifetime_spend DESC, customer_id) AS quartile
  FROM spend
)
SELECT quartile,
       COUNT(*)                     AS customers,
       ROUND(MIN(lifetime_spend), 2) AS min_spend,
       ROUND(MAX(lifetime_spend), 2) AS max_spend,
       ROUND(SUM(lifetime_spend), 2) AS total_spend
FROM bucketed
GROUP BY quartile
ORDER BY quartile;
```

530 customers do not split evenly into 4, so the buckets hold 133, 133, 132 and 132: when rows do not divide
evenly, the **first** buckets get one extra row each. The top quartile brings in about 73% of all spend, a typical
finding that leads to a loyalty program discussion.

Two cautions. `NTILE` counts rows, not values, so customers with identical spend can land in different buckets
(add a tie-breaker so at least the split is repeatable). And with fewer rows than buckets, some buckets are simply
empty.

## Practice

```exercise
title: Salary rank within department
ordered: false
For every **active** employee, return `employee_id`, `department_id`, `salary` and `salary_rank`: their position
by salary within their department, highest salary = 1, where employees with equal salaries share a rank and the
next rank follows without a gap. One row per active employee.
--- hint
"Share a rank, no gap" is `DENSE_RANK()`. Partition by department and order by salary descending.
--- starter
SELECT employee_id, department_id, salary
FROM employees
WHERE termination_date IS NULL;
--- solution
SELECT employee_id, department_id, salary,
       DENSE_RANK() OVER (PARTITION BY department_id ORDER BY salary DESC) AS salary_rank
FROM employees
WHERE termination_date IS NULL;
--- explain
`DENSE_RANK` gives tied salaries the same number and continues with the next integer. `RANK` would leave a gap
after a tie, and `ROW_NUMBER` would number tied employees differently.
```

```exercise
title: First order of every customer
ordered: false
Return one row per customer with their **first** order: `customer_id`, `order_id` and `order_date`. If a customer
has two orders at the same timestamp, keep the one with the smaller `order_id`.
--- hint
`ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY order_date, order_id)` in a CTE, then keep `rn = 1`.
--- solution
WITH ranked AS (
  SELECT customer_id, order_id, order_date,
         ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY order_date, order_id) AS rn
  FROM orders
)
SELECT customer_id, order_id, order_date
FROM ranked
WHERE rn = 1;
--- explain
Ascending order puts the earliest order first. `order_id` as the second sort key makes the pick deterministic.
The filter must happen outside the CTE because window results do not exist yet in `WHERE`.
```

```exercise
title: Top 2 stores per region
ordered: true
Using 2025 orders from the **Store** channel (excluding cancelled orders), find the two stores with the highest
revenue in each region. Return `region`, `store_name` and `revenue` rounded to 2 decimals, sorted by region, then
revenue from highest to lowest. Use the store's `region` from the `stores` table.
--- hint
Aggregate revenue per store in a CTE (join `orders`, `order_items` and `stores`), add
`ROW_NUMBER() OVER (PARTITION BY region ORDER BY revenue DESC)` in a second CTE, then keep `rn <= 2`.
--- solution
WITH store_rev AS (
  SELECT s.region, s.store_name,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  JOIN stores s       ON s.store_id = o.store_id
  WHERE o.status <> 'Cancelled'
    AND o.channel = 'Store'
    AND o.order_date >= '2025-01-01'
    AND o.order_date <  '2026-01-01'
  GROUP BY s.region, s.store_name
),
ranked AS (
  SELECT region, store_name, revenue,
         ROW_NUMBER() OVER (PARTITION BY region ORDER BY revenue DESC, store_name) AS rn
  FROM store_rev
)
SELECT region, store_name, ROUND(revenue, 2) AS revenue
FROM ranked
WHERE rn <= 2
ORDER BY region, revenue DESC, store_name;
--- explain
East has only one store, so it returns one row; every other region returns two. Ranking and
filtering happen in separate steps because `WHERE` cannot see window results.
```

## Check your understanding

```check
Salaries in a department are 90, 80, 80, 70. What does `RANK() OVER (ORDER BY salary DESC)` return for the 70?
- [ ] 2
- [ ] 3
- [x] 4
- [ ] 5
> RANK gives both 80s rank 2 and then skips to 4, because three people are ahead of the 70. DENSE_RANK would return 3, and ROW_NUMBER would also return 4 here.
```

```check
You need each customer's single latest subscription, even if two start on the same date. Which window is right?
- [ ] `RANK() OVER (PARTITION BY customer_id ORDER BY start_date DESC)`
- [ ] `DENSE_RANK() OVER (PARTITION BY customer_id ORDER BY start_date DESC)`
- [x] `ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY start_date DESC, subscription_id DESC)`
- [ ] `ROW_NUMBER() OVER (ORDER BY start_date DESC)`
> Only ROW_NUMBER guarantees one row per customer when you keep `= 1`, and the unique tie-breaker makes the choice repeatable. RANK and DENSE_RANK give tied rows the same number, so both would survive. Without PARTITION BY you number all customers together.
```

```check
`NTILE(4)` is applied to 10 rows. How many rows land in each bucket, from bucket 1 to bucket 4?
- [ ] 2, 2, 3, 3
- [x] 3, 3, 2, 2
- [ ] 3, 3, 3, 1
- [ ] 2, 2, 2, 4
> 10 / 4 = 2 with remainder 2, so the first two buckets get one extra row each. NTILE keeps bucket sizes within one row of each other.
```

## Key takeaways

- `ROW_NUMBER` is unique per row, `RANK` ties then gaps, `DENSE_RANK` ties without gaps.
- Top N per group: rank in a CTE, then `WHERE rn <= N` outside (or `QUALIFY` where supported).
- End a `ROW_NUMBER` ordering with a unique column so results are repeatable.
- `NTILE(n)` makes equal-count buckets; the first buckets take the remainder.
