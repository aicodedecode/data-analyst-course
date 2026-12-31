---
title: Pareto (ABC) and RFM segmentation
minutes: 40
job: Inventory planners ask which products matter most (ABC analysis) and CRM teams ask which customers to reward or win back (RFM); both are standard deliverables built from a running total or NTILE.
objectives:
  - Build a Pareto table with a cumulative share of revenue using a running SUM with an explicit ROWS frame
  - Classify products into A, B and C classes at 80% and 95% of cumulative revenue
  - Score customers on recency, frequency and monetary value with NTILE(5) and label segments with CASE
  - Explain the tie and threshold choices behind both methods
review: Pareto/ABC sorts items by value and classifies them by cumulative share (running SUM with ROWS and a tie-breaker, divided by the total); RFM scores each customer 1 to 5 on recency, frequency and money with NTILE(5) and maps score combinations to segments.
---

Two requests land in the same week. The supply chain lead asks: "Which products deserve the tightest stock control?"
The CRM manager asks: "Who are our best customers, and who are we about to lose?" Both are segmentation questions, and
both have a standard answer that the business already knows by name: **ABC analysis**, based on the Pareto principle,
and **RFM** scoring. You will build each from window functions you already know.

## The Pareto table: cumulative share of revenue

The Pareto principle says a small share of items usually produces most of the value ("80/20"). To test it, sort
products from highest to lowest revenue and add a running share: how much of total revenue the products up to this
one bring in.

```sql 2025 revenue by product with its cumulative share
WITH product_rev AS (
  SELECT p.product_id, p.product_name,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM order_items oi
  JOIN orders o   ON o.order_id = oi.order_id
  JOIN products p ON p.product_id = oi.product_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-01-01'
    AND o.order_date <  '2026-01-01'
  GROUP BY p.product_id, p.product_name
)
SELECT product_name,
       ROUND(revenue, 2) AS revenue,
       ROUND(100.0 * revenue / SUM(revenue) OVER (), 1) AS share_pct,
       ROUND(100.0 * SUM(revenue) OVER (ORDER BY revenue DESC, product_id
                                        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
             / SUM(revenue) OVER (), 1) AS cumulative_pct
FROM product_rev
ORDER BY revenue DESC, product_id
LIMIT 15;
```

The first product alone is 16.8% of revenue, and the cumulative share passes 80% at the 13th product of 46. That curve
is the Pareto chart: bars for each product's revenue, a line for the cumulative percentage.

> [!mistake] Running total with the default frame
> With `ORDER BY` and no frame, the window defaults to `RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`, which
> treats rows with the same value as one step: two products with equal revenue get the **same** cumulative share,
> already including each other. With a unique tie-breaker and `ROWS`, each product adds exactly its own revenue. Write
> both: `ORDER BY revenue DESC, product_id ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`.

## ABC classes at 80% and 95%

The usual rule: **A** items make up the first 80% of revenue, **B** items the next 15% (up to 95%), and **C** items
the last 5%. One detail needs a decision: the product that crosses 80%. A common convention, used here, looks at the
cumulative share **before** the product: if less than 80% was covered before it, it is still an A item. That way the
A class always reaches at least 80%.

```sql ABC class for every product
WITH product_rev AS (
  SELECT p.product_id, p.product_name,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM order_items oi
  JOIN orders o   ON o.order_id = oi.order_id
  JOIN products p ON p.product_id = oi.product_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-01-01'
    AND o.order_date <  '2026-01-01'
  GROUP BY p.product_id, p.product_name
),
running AS (
  SELECT product_id, product_name, revenue,
         SUM(revenue) OVER (ORDER BY revenue DESC, product_id
                            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS running_rev,
         SUM(revenue) OVER () AS total_rev
  FROM product_rev
),
classified AS (
  SELECT product_id, product_name, revenue,
         (running_rev - revenue) / total_rev AS share_before,
         CASE WHEN (running_rev - revenue) / total_rev < 0.80 THEN 'A'
              WHEN (running_rev - revenue) / total_rev < 0.95 THEN 'B'
              ELSE 'C' END AS abc_class
  FROM running
)
SELECT abc_class,
       COUNT(*) AS products,
       ROUND(100.0 * SUM(revenue) / (SELECT SUM(revenue) FROM product_rev), 1) AS revenue_pct
FROM classified
GROUP BY abc_class
ORDER BY abc_class;
```

13 A products (28% of the range) bring in 81.5% of revenue, 15 B products 13.6%, and 18 C products 4.9%. That is the
finding the supply chain lead needs: count A items weekly and never let them run out; review C items for
discontinuation. `running_rev - revenue` is the running total up to the previous product; `SUM(...) ROWS BETWEEN
UNBOUNDED PRECEDING AND 1 PRECEDING` gives the same value (NULL for the first row instead of 0).

> [!note] Thresholds are a business choice
> 80/95 is a convention, not a law; some companies use 70/90 or classify by units or margin instead of revenue.
> Classifying by "cumulative share including the product is at most 80%" moves the crossing product into B (12 A
> products here). State the rule you used in the output's notes, and products that never sold need a decision too:
> they are absent from `order_items`, so they appear only if you start from `products` with a LEFT JOIN.

## RFM: three scores per customer

RFM describes each customer with three numbers:

| Letter | Measure | Better when |
|---|---|---|
| **R**ecency | days since the last order | smaller |
| **F**requency | number of orders | larger |
| **M**onetary | total revenue | larger |

First build one row per customer. Recency needs a fixed analysis date; using 1 January 2026, the day after the data
ends, keeps results reproducible (`date('now')` would change every day).

```sql The RFM inputs per customer
SELECT o.customer_id,
       CAST(julianday('2026-01-01') - julianday(date(MAX(o.order_date))) AS INTEGER) AS recency_days,
       COUNT(DISTINCT o.order_id) AS frequency,
       ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount)), 2) AS monetary
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.status <> 'Cancelled'
GROUP BY o.customer_id
ORDER BY monetary DESC
LIMIT 10;
```

Frequency uses `COUNT(DISTINCT o.order_id)` because the join to `order_items` repeats each order once per line; plain
`COUNT(*)` would count lines.

## Scoring with NTILE(5)

`NTILE(5)` splits the customers into five equal groups. Order each window so that **5 is best**: recency descending
(the longest-ago customers land in group 1), frequency and monetary ascending (the biggest values land in group 5).

```sql R, F and M scores from 1 to 5
WITH rfm AS (
  SELECT o.customer_id,
         julianday('2026-01-01') - julianday(date(MAX(o.order_date))) AS recency_days,
         COUNT(DISTINCT o.order_id) AS frequency,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS monetary
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
  GROUP BY o.customer_id
)
SELECT customer_id,
       CAST(recency_days AS INTEGER) AS recency_days, frequency, ROUND(monetary, 2) AS monetary,
       NTILE(5) OVER (ORDER BY recency_days DESC, customer_id) AS r_score,
       NTILE(5) OVER (ORDER BY frequency,         customer_id) AS f_score,
       NTILE(5) OVER (ORDER BY monetary,          customer_id) AS m_score
FROM rfm
ORDER BY customer_id
LIMIT 10;
```

530 customers split into five groups of exactly 106. The `customer_id` tie-breaker makes the split repeatable, but it
cannot make it fair: 118 customers have exactly one order, so 106 of them get F = 1 and the other 12 get F = 2 for
identical behavior. When a measure has few distinct values, many teams score it with fixed thresholds instead
(`CASE WHEN frequency >= 6 THEN 5 ...`) or with `PERCENT_RANK`, which gives tied values the same score.

## From scores to segments

Scores become useful when they map to actions. A `CASE` evaluates its branches from top to bottom and stops at the
first match, so put the most specific segments first:

```sql RFM segments and what they are worth
WITH rfm AS (
  SELECT o.customer_id,
         julianday('2026-01-01') - julianday(date(MAX(o.order_date))) AS recency_days,
         COUNT(DISTINCT o.order_id) AS frequency,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS monetary
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
  GROUP BY o.customer_id
),
scored AS (
  SELECT customer_id, monetary,
         NTILE(5) OVER (ORDER BY recency_days DESC, customer_id) AS r,
         NTILE(5) OVER (ORDER BY frequency,         customer_id) AS f,
         NTILE(5) OVER (ORDER BY monetary,          customer_id) AS m
  FROM rfm
),
segmented AS (
  SELECT customer_id, monetary,
         CASE WHEN r >= 4 AND f >= 4 AND m >= 4 THEN 'Champions'
              WHEN r >= 3 AND f >= 3             THEN 'Loyal'
              WHEN r >= 4 AND f <= 2             THEN 'New or promising'
              WHEN r <= 2 AND f >= 3             THEN 'At risk'
              ELSE 'Hibernating' END AS segment
  FROM scored
)
SELECT segment,
       COUNT(*) AS customers,
       ROUND(AVG(monetary), 2) AS avg_revenue,
       ROUND(100.0 * SUM(monetary) / SUM(SUM(monetary)) OVER (), 1) AS revenue_pct
FROM segmented
GROUP BY segment
ORDER BY revenue_pct DESC;
```

Champions are under a fifth of the customers but bring in more than half of all revenue. "At risk" customers used to
buy often but have not ordered for months: that is the win-back list for the CRM manager. The segment names and rules
vary between companies; what matters is that they are written down and applied the same way every month.

> [!dialect] Recency in other databases
> Date subtraction differs. PostgreSQL: `DATE '2026-01-01' - MAX(order_date)::date` returns an integer number of
> days. SQL Server: `DATEDIFF(day, MAX(order_date), '2026-01-01')`. MySQL: `DATEDIFF('2026-01-01', MAX(order_date))`
> (note the reversed argument order). `NTILE`, `PERCENT_RANK` and running sums work the same in all of them.

```tsql
SELECT customer_id,
       DATEDIFF(day, MAX(order_date), '2026-01-01') AS recency_days,
       COUNT(DISTINCT order_id) AS frequency
FROM orders
WHERE status <> 'Cancelled'
GROUP BY customer_id;
```

## Practice

```exercise
title: How many customers make 80% of revenue?
ordered: false
Using **2025 revenue** per customer (line revenue `quantity * unit_price * (1 - discount)`, cancelled orders excluded,
orders placed in 2025), sort customers from highest to lowest revenue (ties broken by lower `customer_id`). Count the
customers needed to reach 80% of 2025 revenue: a customer counts if the cumulative share **before** them is less than
80%. Return one row with `customers_for_80pct` and `total_customers` (customers with any 2025 revenue).
--- hint
Compute each customer's running revenue with `SUM(revenue) OVER (ORDER BY revenue DESC, customer_id ROWS BETWEEN
UNBOUNDED PRECEDING AND CURRENT ROW)`, subtract their own revenue to get the share before them, then count with a
conditional aggregate.
--- solution
WITH cust AS (
  SELECT o.customer_id,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-01-01'
    AND o.order_date <  '2026-01-01'
  GROUP BY o.customer_id
),
running AS (
  SELECT customer_id, revenue,
         SUM(revenue) OVER (ORDER BY revenue DESC, customer_id
                            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS running_rev,
         SUM(revenue) OVER () AS total_rev
  FROM cust
)
SELECT SUM(CASE WHEN (running_rev - revenue) / total_rev < 0.80 THEN 1 ELSE 0 END) AS customers_for_80pct,
       COUNT(*) AS total_customers
FROM running;
--- explain
Comparing the two numbers tells you how concentrated revenue is: here well under half of the customers bring in 80%
of revenue, so losing a few large customers would hurt.
```

```exercise
title: ABC class for every product, all years
ordered: false
Classify every product that has sold by its **all-time revenue** (line revenue, cancelled orders excluded, all years).
Sort products by revenue from highest to lowest (ties broken by lower `product_id`) and compute the cumulative share
of revenue **before** each product. Class `'A'` if that share is below 0.80, `'B'` if below 0.95, otherwise `'C'`.
Return `product_id`, `product_name` and `abc_class`.
--- hint
Same structure as the lesson: product revenue, then a running SUM with `ROWS` and the tie-breaker, then a CASE on
`(running_rev - revenue) / total_rev`.
--- solution
WITH product_rev AS (
  SELECT p.product_id, p.product_name,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM order_items oi
  JOIN orders o   ON o.order_id = oi.order_id
  JOIN products p ON p.product_id = oi.product_id
  WHERE o.status <> 'Cancelled'
  GROUP BY p.product_id, p.product_name
),
running AS (
  SELECT product_id, product_name, revenue,
         SUM(revenue) OVER (ORDER BY revenue DESC, product_id
                            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS running_rev,
         SUM(revenue) OVER () AS total_rev
  FROM product_rev
)
SELECT product_id, product_name,
       CASE WHEN (running_rev - revenue) / total_rev < 0.80 THEN 'A'
            WHEN (running_rev - revenue) / total_rev < 0.95 THEN 'B'
            ELSE 'C' END AS abc_class
FROM running;
--- explain
The share before a product is the running total minus its own revenue, divided by the total. Writing the thresholds
as fractions (0.80) or percentages (80 after multiplying by 100) both work, as long as both sides use the same scale.
```

```exercise
title: RFM scores
ordered: false
Score every customer with at least one non-cancelled order. Recency is the number of days from the date of their last
non-cancelled order to `'2026-01-01'` (use `julianday('2026-01-01') - julianday(date(MAX(order_date)))`), frequency is
their number of distinct non-cancelled orders, and monetary is their total line revenue on those orders. Then:
`r_score = NTILE(5) OVER (ORDER BY recency_days DESC, customer_id)`,
`f_score = NTILE(5) OVER (ORDER BY frequency, customer_id)` and
`m_score = NTILE(5) OVER (ORDER BY monetary, customer_id)`.
Return `customer_id`, `r_score`, `f_score`, `m_score` and `segment`, where segment is `'Champions'` if all three scores
are at least 4, `'At risk'` if `r_score` is at most 2 and `f_score` is at least 3, and `'Other'` otherwise.
--- hint
Aggregate per customer in one CTE (count `DISTINCT order_id`, because the join to `order_items` repeats orders), add
the three NTILEs in a second CTE, then build the CASE in the final SELECT.
--- solution
WITH rfm AS (
  SELECT o.customer_id,
         julianday('2026-01-01') - julianday(date(MAX(o.order_date))) AS recency_days,
         COUNT(DISTINCT o.order_id) AS frequency,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS monetary
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
  GROUP BY o.customer_id
),
scored AS (
  SELECT customer_id,
         NTILE(5) OVER (ORDER BY recency_days DESC, customer_id) AS r_score,
         NTILE(5) OVER (ORDER BY frequency,         customer_id) AS f_score,
         NTILE(5) OVER (ORDER BY monetary,          customer_id) AS m_score
  FROM rfm
)
SELECT customer_id, r_score, f_score, m_score,
       CASE WHEN r_score >= 4 AND f_score >= 4 AND m_score >= 4 THEN 'Champions'
            WHEN r_score <= 2 AND f_score >= 3 THEN 'At risk'
            ELSE 'Other' END AS segment
FROM scored;
--- explain
530 rows. Because NTILE depends on the exact order, the tie-breakers are part of the definition: without
`customer_id`, customers with equal frequency could swap scores between runs.
```

## Check your understanding

```check
Two products have exactly the same revenue. You compute `SUM(revenue) OVER (ORDER BY revenue DESC)` with no frame
clause. What happens?
- [ ] An error, because the ordering is not unique
- [x] Both get the same running total, which already includes both of them
- [ ] The first gets the running total including only itself, the second including both
- [ ] Both get NULL
> The default frame is RANGE ... CURRENT ROW, which includes all rows tied with the current one (its peers). Use ROWS
> with a unique tie-breaker so each row adds only its own value.
```

```check
In an RFM model where 5 is best, which window gives the most recent customers a recency score of 5?
- [ ] `NTILE(5) OVER (ORDER BY recency_days, customer_id)`
- [x] `NTILE(5) OVER (ORDER BY recency_days DESC, customer_id)`
- [ ] `NTILE(5) OVER (ORDER BY last_order_date DESC, customer_id)`
- [ ] `NTILE(5) OVER (PARTITION BY recency_days ORDER BY customer_id)`
> NTILE gives bucket 1 to the first rows in the window order. Sorting days-since-last-order descending puts the
> longest-absent customers first (score 1) and the most recent last (score 5). Sorting by the last order date
> descending does the opposite. Partitioning by recency would restart the buckets for every value.
```

```check
13 of 46 products produce 81.5% of revenue. Under the "share before the product is below 80%" rule, why can the A
class hold more than 80%?
- [ ] Because of rounding errors in the running sum
- [x] The product that crosses the 80% line is included in A, carrying the class past 80%
- [ ] Because C products are counted twice
- [ ] It cannot; the class must hold exactly 80%
> Products are indivisible, so the class boundary rarely lands exactly on 80%. Counting the crossing product as A
> guarantees A reaches at least 80%; the alternative rule (share including the product at most 80%) keeps A at or
> below 80%.
```

## Key takeaways

- Pareto table: running `SUM` ordered by value descending with a unique tie-breaker and `ROWS`, divided by the total.
- ABC classes by cumulative share (commonly 80% and 95%); document how the crossing item is classified.
- RFM: one row per customer, `NTILE(5)` per measure ordered so 5 is best, then a top-down `CASE` for segments.
- `NTILE` splits tied values across buckets; use fixed thresholds or `PERCENT_RANK` when that matters.
