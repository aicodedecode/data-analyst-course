---
title: Retail sales performance review
summary: Brightcart's Head of Sales is preparing the 2026 plan and wants a fact base first. You will size revenue growth from 2023 to 2025, break it down by month, category, region and channel, measure what discounts cost in margin, find which categories get returned most, and show how concentrated revenue is in a handful of customers. The output is a short written review backed by ten queries.
tables: [orders, order_items, products, customers, stores]
skills: [joins, aggregation, conditional aggregation, CTEs, window functions]
level: Intermediate
---

## The brief

**Stakeholder:** Sneha Agarwal, Head of Sales.

**The question:** "Before we set 2026 targets, I need to know where 2025 revenue came from. Which categories,
regions and channels drove growth, are discounts paying for themselves, what are we losing to returns, and how
dependent are we on our biggest customers?"

**Deadline:** a one-page review with supporting queries by Friday.

**Definitions agreed with Finance** (use them in every task):

- Revenue = `quantity * unit_price * (1 - discount)` summed over `order_items`.
- Cancelled orders are excluded from revenue: `o.status <> 'Cancelled'`. Returned orders stay in revenue; returns
  are measured separately in task 8.
- Gross profit = revenue minus `products.unit_cost * quantity`. Gross margin % = gross profit / revenue * 100.
- Average order value (AOV) = revenue / number of distinct orders.
- A year or month is taken from `order_date`, which includes a time part.

## The data

| Table | Grain | Used for |
|---|---|---|
| [orders.csv](../data/orders.csv) | one row per order | dates, status, channel, region, discount code |
| [order_items.csv](../data/order_items.csv) | one row per order line | quantity, price charged, line discount |
| [products.csv](../data/products.csv) | one row per product | category and unit cost |
| [customers.csv](../data/customers.csv) | one row per customer | name and segment |
| [stores.csv](../data/stores.csv) | one row per physical store | store names for the Store channel |
| [returns.csv](../data/returns.csv) | one row per returned order line | return rate and refunds |

You can also download the whole database as one SQLite file: [course.sqlite](../assets/db/course.sqlite).
It opens in DB Browser for SQLite, DBeaver, or Python's `sqlite3` module.

Revenue lives on `order_items`, but dates, status and channel live on `orders`, so almost every query joins the
two. Joining one order to many lines is safe for sums of line revenue; it is **not** safe for counting orders,
so count orders with `COUNT(DISTINCT o.order_id)`.

```sql The core join every task builds on
SELECT o.order_id, o.order_date, o.status, o.channel, o.region,
       p.category, oi.quantity, oi.unit_price, oi.discount,
       oi.quantity * oi.unit_price * (1 - oi.discount) AS line_revenue
FROM orders AS o
JOIN order_items AS oi ON oi.order_id = o.order_id
JOIN products AS p ON p.product_id = oi.product_id
WHERE o.status <> 'Cancelled'
LIMIT 10;
```

## Tasks

Work through the tasks in order. Each one adds a piece of the final review.

```exercise
title: 1. Sanity-check order statuses
ordered: false
Before measuring revenue, check what you are excluding. Return one row per order `status` with `orders` (the
number of orders) and `pct_of_orders` (that count as a percentage of all orders, rounded to 1 decimal).
--- hint
Group `orders` by `status`. For the percentage, divide by the total count, which `SUM(COUNT(*)) OVER ()` gives you
on every row, and multiply by 100.0 so the division is not integer division.
--- starter
SELECT status, COUNT(*) AS orders
FROM orders
GROUP BY status;
--- solution
SELECT status,
       COUNT(*) AS orders,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct_of_orders
FROM orders
GROUP BY status;
--- explain
`SUM(COUNT(*)) OVER ()` sums the per-group counts across all groups, so every row can be divided by the grand
total without a second query. Cancelled orders are about 7% of all orders: worth knowing before you exclude them.
```

```exercise
title: 2. Revenue, orders and AOV by year
ordered: false
Return one row per calendar year with `year` (text such as `'2025'`), `orders` (distinct non-cancelled orders),
`revenue` (rounded to 2 decimals) and `aov` (revenue / orders, rounded to 2 decimals).
--- hint
Join `orders` to `order_items`, exclude cancelled orders, group by `strftime('%Y', o.order_date)`. Count orders
with `COUNT(DISTINCT o.order_id)` because the join repeats each order once per line.
--- starter
SELECT strftime('%Y', o.order_date) AS year,
       COUNT(*) AS orders
FROM orders AS o
JOIN order_items AS oi ON oi.order_id = o.order_id
GROUP BY year;
--- solution
SELECT strftime('%Y', o.order_date) AS year,
       COUNT(DISTINCT o.order_id) AS orders,
       ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount)), 2) AS revenue,
       ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) / COUNT(DISTINCT o.order_id), 2) AS aov
FROM orders AS o
JOIN order_items AS oi ON oi.order_id = o.order_id
WHERE o.status <> 'Cancelled'
GROUP BY year;
--- explain
`COUNT(*)` after the join counts order lines, not orders, which would understate AOV. Revenue almost doubled each
year while AOV stayed near 6,200 to 6,600, so growth came from more orders, not bigger baskets.
```

```exercise
title: 3. Monthly revenue in 2025 against 2024
ordered: true
Show seasonality and growth together. Return one row per month of 2025 with `month` (`'YYYY-MM'`), `revenue`
(rounded to 2 decimals), `revenue_prev_year` (the same month of 2024, rounded to 2 decimals) and `yoy_pct`
(percentage change from the 2024 month to the 2025 month, rounded to 1 decimal). Sort by `month`.
--- hint
Build monthly revenue for every month in a CTE, then use `LAG(revenue, 12) OVER (ORDER BY month)` to fetch the
value twelve rows earlier. Filter to 2025 in an outer query, after the window function has run.
--- solution
WITH monthly AS (
  SELECT strftime('%Y-%m', o.order_date) AS month,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders AS o
  JOIN order_items AS oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
  GROUP BY month
),
with_prev AS (
  SELECT month, revenue,
         LAG(revenue, 12) OVER (ORDER BY month) AS revenue_prev_year
  FROM monthly
)
SELECT month,
       ROUND(revenue, 2) AS revenue,
       ROUND(revenue_prev_year, 2) AS revenue_prev_year,
       ROUND(100.0 * (revenue - revenue_prev_year) / revenue_prev_year, 1) AS yoy_pct
FROM with_prev
WHERE month >= '2025-01'
ORDER BY month;
--- explain
`LAG(revenue, 12)` is only correct when every month is present; check that first (all 36 months have orders here).
If you filtered to 2025 inside the CTE, the 2024 rows would be gone before LAG could see them and every
`revenue_prev_year` would be NULL. October and November, the festive season, are roughly double a normal month.
```

```exercise
title: 4. Category mix and margin in 2025
ordered: false
For orders placed in 2025, return one row per product `category` with `revenue`, `gross_profit` (revenue minus
`unit_cost * quantity`), both rounded to 2 decimals, `margin_pct` (gross profit / revenue * 100, rounded to 1
decimal) and `revenue_share_pct` (the category's share of 2025 revenue, rounded to 1 decimal).
--- hint
Join `products` for `category` and `unit_cost`. Filter 2025 with a half-open range on `order_date`. The share
needs the total across categories: divide by `SUM(SUM(revenue_expression)) OVER ()`, or compute totals in a CTE.
--- solution
WITH cat AS (
  SELECT p.category,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue,
         SUM(oi.quantity * p.unit_cost) AS cost
  FROM orders AS o
  JOIN order_items AS oi ON oi.order_id = o.order_id
  JOIN products AS p ON p.product_id = oi.product_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-01-01'
    AND o.order_date <  '2026-01-01'
  GROUP BY p.category
)
SELECT category,
       ROUND(revenue, 2) AS revenue,
       ROUND(revenue - cost, 2) AS gross_profit,
       ROUND(100.0 * (revenue - cost) / revenue, 1) AS margin_pct,
       ROUND(100.0 * revenue / SUM(revenue) OVER (), 1) AS revenue_share_pct
FROM cat;
--- explain
Electronics is well over half of revenue at a margin close to the company average; Home is the second engine with
the best margin. Grocery and Books are small and Grocery has the thinnest margin.
```

```exercise
title: 5. Regional growth from 2024 to 2025
ordered: false
Return one row per `region` (from `orders.region`) with `revenue_2024` and `revenue_2025` (each rounded to 2
decimals) and `growth_pct` (percentage change from 2024 to 2025, rounded to 1 decimal).
--- hint
Use conditional aggregation: `SUM(CASE WHEN o.order_date >= '2025-01-01' AND o.order_date < '2026-01-01' THEN
<revenue> END)`. Restrict the WHERE clause to 2024 and 2025 orders.
--- solution
WITH r AS (
  SELECT o.region,
         SUM(CASE WHEN o.order_date < '2025-01-01'
                  THEN oi.quantity * oi.unit_price * (1 - oi.discount) END) AS revenue_2024,
         SUM(CASE WHEN o.order_date >= '2025-01-01'
                  THEN oi.quantity * oi.unit_price * (1 - oi.discount) END) AS revenue_2025
  FROM orders AS o
  JOIN order_items AS oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2024-01-01'
    AND o.order_date <  '2026-01-01'
  GROUP BY o.region
)
SELECT region,
       ROUND(revenue_2024, 2) AS revenue_2024,
       ROUND(revenue_2025, 2) AS revenue_2025,
       ROUND(100.0 * (revenue_2025 - revenue_2024) / revenue_2024, 1) AS growth_pct
FROM r;
--- explain
Conditional aggregation puts two years side by side in one pass, which is easier to read than a self-join.
International more than quadrupled from a tiny base: report the absolute numbers next to the percentage so a
small base does not look like the biggest story. West overtook South as the largest region.
```

```exercise
title: 6. Channel performance in 2025
ordered: false
For orders placed in 2025, return one row per `channel` with `orders` (distinct non-cancelled orders), `revenue`
(rounded to 2 decimals), `aov` (rounded to 2 decimals) and `revenue_share_pct` (rounded to 1 decimal).
--- hint
Same pattern as task 2, grouped by `o.channel` and filtered to 2025. For the share, wrap the aggregates in a CTE
and divide by `SUM(revenue) OVER ()`.
--- solution
WITH ch AS (
  SELECT o.channel,
         COUNT(DISTINCT o.order_id) AS orders,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders AS o
  JOIN order_items AS oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-01-01'
    AND o.order_date <  '2026-01-01'
  GROUP BY o.channel
)
SELECT channel,
       orders,
       ROUND(revenue, 2) AS revenue,
       ROUND(revenue / orders, 2) AS aov,
       ROUND(100.0 * revenue / SUM(revenue) OVER (), 1) AS revenue_share_pct
FROM ch;
--- explain
Online carries more than half of revenue. AOV is similar across channels, so channel mix is about volume, not basket size.
```

```exercise
title: 7. What discounts cost in margin
ordered: false
Using all non-cancelled orders (2023 to 2025), return one row per line-level `discount` value (0, 0.05, 0.1, 0.15,
0.2) with `lines` (number of order lines), `revenue` (rounded to 2 decimals), `discount_given` (the list value given
away, `quantity * unit_price * discount`, rounded to 2 decimals) and `margin_pct` (gross margin %, rounded to 1 decimal).
--- hint
Group by `oi.discount`. Gross profit is revenue minus `oi.quantity * p.unit_cost`, so you need `products`.
--- solution
SELECT oi.discount,
       COUNT(*) AS lines,
       ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount)), 2) AS revenue,
       ROUND(SUM(oi.quantity * oi.unit_price * oi.discount), 2) AS discount_given,
       ROUND(100.0 * SUM(oi.quantity * oi.unit_price * (1 - oi.discount) - oi.quantity * p.unit_cost)
             / SUM(oi.quantity * oi.unit_price * (1 - oi.discount)), 1) AS margin_pct
FROM orders AS o
JOIN order_items AS oi ON oi.order_id = o.order_id
JOIN products AS p ON p.product_id = oi.product_id
WHERE o.status <> 'Cancelled'
GROUP BY oi.discount;
--- explain
Margin falls steadily with depth of discount, from about 38% at full price to about 21% at 20% off. Compute margin
as a ratio of sums, not an average of per-line percentages, so large lines carry their real weight.
```

```exercise
title: 8. Return rate by category
ordered: false
Using all non-cancelled orders, return one row per product `category` with `lines_sold` (order lines),
`lines_returned` (lines that appear in `returns`), `return_rate_pct` (returned / sold * 100, rounded to 2
decimals) and `refunds` (total `refund_amount`, rounded to 2 decimals; 0 if none).
--- hint
LEFT JOIN `returns` on `order_item_id` so lines without a return stay in the count. `COUNT(r.return_id)` counts
only matched rows. Wrap the refund sum in `COALESCE(..., 0)`.
--- solution
SELECT p.category,
       COUNT(oi.order_item_id) AS lines_sold,
       COUNT(r.return_id) AS lines_returned,
       ROUND(100.0 * COUNT(r.return_id) / COUNT(oi.order_item_id), 2) AS return_rate_pct,
       ROUND(COALESCE(SUM(r.refund_amount), 0), 2) AS refunds
FROM orders AS o
JOIN order_items AS oi ON oi.order_id = o.order_id
JOIN products AS p ON p.product_id = oi.product_id
LEFT JOIN returns AS r ON r.order_item_id = oi.order_item_id
WHERE o.status <> 'Cancelled'
GROUP BY p.category;
--- explain
An INNER JOIN to `returns` would keep only returned lines and every rate would be 100%. Return rates are close
(about 2 to 3%), but Electronics accounts for most of the money refunded because its items are expensive.
```

```exercise
title: 9. Top 10 customers by revenue
ordered: true
Return the ten customers with the highest revenue across 2023 to 2025: `customer_id`, `customer_name` (first and
last name separated by one space), `segment`, `orders` (distinct non-cancelled orders), `revenue` (rounded to 2
decimals) and `revenue_share_pct` (share of all customers' revenue, rounded to 2 decimals). Sort by revenue
descending, then `customer_id`.
--- hint
Aggregate per customer in a CTE, compute the share with `SUM(revenue) OVER ()` before you limit to ten rows
(otherwise the total is only the top ten), then join `customers` for the name.
--- solution
WITH c AS (
  SELECT o.customer_id,
         COUNT(DISTINCT o.order_id) AS orders,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders AS o
  JOIN order_items AS oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
  GROUP BY o.customer_id
),
shared AS (
  SELECT customer_id, orders, revenue,
         100.0 * revenue / SUM(revenue) OVER () AS share
  FROM c
)
SELECT s.customer_id,
       cu.first_name || ' ' || cu.last_name AS customer_name,
       cu.segment,
       s.orders,
       ROUND(s.revenue, 2) AS revenue,
       ROUND(s.share, 2) AS revenue_share_pct
FROM shared AS s
JOIN customers AS cu ON cu.customer_id = s.customer_id
ORDER BY s.revenue DESC, s.customer_id
LIMIT 10;
--- explain
Window functions run before `LIMIT`, so the share is of all 530 buying customers. One consumer account alone is
almost 9% of three years of revenue, with 240 orders: an outlier worth checking with the business (a reseller
buying on a consumer account is a common explanation).
```

```exercise
title: 10. Revenue concentration in the top 10% of customers
ordered: false
Split buying customers into ten equal groups by total revenue (2023 to 2025, cancelled excluded) and return one
row with `customers` (number of buying customers), `top_decile_customers` (customers in the highest group) and
`top_decile_share_pct` (that group's share of revenue, rounded to 1 decimal). Use `NTILE(10)` ordered by revenue
descending, then `customer_id`.
--- hint
Aggregate revenue per customer, assign `NTILE(10) OVER (ORDER BY revenue DESC, customer_id)` in a second CTE, then
use conditional aggregation where the tile equals 1.
--- solution
WITH c AS (
  SELECT o.customer_id,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders AS o
  JOIN order_items AS oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
  GROUP BY o.customer_id
),
tiled AS (
  SELECT customer_id, revenue,
         NTILE(10) OVER (ORDER BY revenue DESC, customer_id) AS decile
  FROM c
)
SELECT COUNT(*) AS customers,
       SUM(CASE WHEN decile = 1 THEN 1 ELSE 0 END) AS top_decile_customers,
       ROUND(100.0 * SUM(CASE WHEN decile = 1 THEN revenue ELSE 0 END) / SUM(revenue), 1) AS top_decile_share_pct
FROM tiled;
--- explain
NTILE deals 530 customers into ten groups of 53. Just over half of all revenue comes from those 53 customers, so
retention of the top accounts matters more than any single acquisition campaign.
```

## Findings to write up

These are the numbers the queries above return. A strong review states each finding in one sentence, gives the
number, and says what to do about it.

1. **Revenue is growing fast, driven by order volume.** Revenue was 2,034,603.45 in 2023, 5,619,172.75 in 2024 and
   9,873,277.70 in 2025 (+75.7% year over year). Orders rose from 852 to 1,565 while AOV moved only from 6,595.27
   to 6,308.80. Cancelled orders are 211 of 2,957 (7.1%).
2. **The festive season is the year.** October (1,486,353.25) and November (1,572,241.40) 2025 together are 31% of
   2025 revenue and roughly double a normal month. Every 2025 month grew over the same month of 2024, from +34.2%
   (March) to +203.3% (June); the peak months grew +71.4% (October) and +54.7% (November). Inventory and staffing
   plans should be built around this peak.
3. **Electronics carries the business; Home carries the margin.** In 2025 Electronics was 58.1% of revenue
   (5,734,961.80) at 38.2% margin; Home was 26.6% at 39.7% margin, the best of the five. Grocery is 2.2% of revenue
   at only 26.9% margin.
4. **West is now the largest region.** West revenue grew from 1,723,027.90 to 3,473,251.15 (+101.6%) and overtook
   South (3,278,186.85, +54.3%). International grew +377.0% but from 58,056.15 to 276,925.80, so it is still under
   3% of revenue.
5. **Online is the main channel.** In 2025 Online brought 55.0% of revenue (845 orders), Store 30.3% and Marketplace
   14.7%. AOV is similar across channels (6,132 to 6,429).
6. **Discounts cost real margin.** Full-price lines earn a 37.7% gross margin; 10% off earns 29.3% and 20% off only
   20.7%. Over three years Brightcart gave away 505,211.10 in line discounts. Recommend capping routine discounts
   at 10% and testing whether 15% and 20% offers bring incremental orders.
7. **Returns are small, but Electronics refunds dominate.** Return rates range from 1.82% (Home) to 3.16% (Grocery);
   Electronics returns 3.12% of lines but accounts for 338,246.00 of the 482,259.10 refunded (70%). The top reason
   across all returns is "Changed mind" (32 of 126).
8. **Revenue is concentrated.** The top 10% of buying customers (53 of 530) generate 52.2% of revenue. The single
   largest account (customer 126, a Consumer-segment customer in Mumbai) generated 1,549,095.20, 8.84% of all
   revenue, from 240 orders. Treat this account as a key-account risk and confirm whether it is a reseller.

## Portfolio README template

```text
# Retail sales performance review (SQL)

## Business question
Brightcart's Head of Sales asked where 2025 revenue came from before setting 2026 targets:
which categories, regions and channels drove growth, what discounts and returns cost,
and how concentrated revenue is in the largest customers.

## Data
Brightcart sample retail database (SQLite): orders, order_items, products, customers,
stores, returns. 2,957 orders from 2023 to 2025. Revenue = quantity * unit_price * (1 - discount),
cancelled orders excluded.

## Approach
- Validated statuses and the order-to-line grain before aggregating (COUNT DISTINCT for orders)
- Yearly and monthly revenue with year-over-year change (LAG over a monthly CTE)
- Category, region and channel mix with window-function shares
- Margin by discount depth; return rate by category with a LEFT JOIN
- Customer concentration with NTILE deciles

## Key findings
- Revenue grew 75.7% in 2025 to 9.87M, driven by order volume; AOV was flat
- October and November are 31% of annual revenue
- 20% discounts cut gross margin from 37.7% to 20.7%
- The top 10% of customers generate 52.2% of revenue; one account is 8.8%

## Recommendations
1. Plan inventory and staffing around the October-November peak
2. Cap routine discounts at 10% and A/B test deeper offers
3. Set up a key-account program for the top decile of customers

## Files
- queries.sql: all queries, one section per task
- findings.md: the one-page review
```
