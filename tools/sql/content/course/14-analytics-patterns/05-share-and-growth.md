---
title: Market share, YoY and contribution
minutes: 35
job: Every business review asks the same three questions about a breakdown (how big is each part, how fast is it growing, and how much of the total growth came from it), and you will answer them for categories, regions, channels and products.
objectives:
  - Compute each group's share of a total, and of a subtotal, with SUM() OVER ()
  - Calculate year-over-year growth per group and the change in share in percentage points
  - Calculate each group's contribution to total growth and check that contributions add up
  - Avoid the filter-before-share and percent-versus-points mistakes
review: Share = value / SUM(value) OVER (), growth = (this year - last year) / last year, and contribution to growth = a group's change / the total change; contributions add up to 100%, growth rates do not.
---

The annual review deck needs one slide per question: "Which categories make up our revenue? Which grew fastest? Where
did the growth come from?" They sound similar but are three different calculations, and mixing them up is how a slide
ends up claiming that a category grew while it was actually losing ground. This lesson builds all three on 2024 and
2025 revenue by category.

## Share of total with SUM() OVER ()

A share divides each group's value by the total of all groups. Grouping gives you the per-group values; a window over
the grouped rows gives you the total on every row, without a second query.

```sql Each category's share of 2025 revenue
SELECT p.category,
       ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount)), 2) AS revenue,
       ROUND(100.0 * SUM(oi.quantity * oi.unit_price * (1 - oi.discount))
             / SUM(SUM(oi.quantity * oi.unit_price * (1 - oi.discount))) OVER (), 1) AS share_pct
FROM order_items oi
JOIN orders o   ON o.order_id = oi.order_id
JOIN products p ON p.product_id = oi.product_id
WHERE o.status <> 'Cancelled'
  AND o.order_date >= '2025-01-01'
  AND o.order_date <  '2026-01-01'
GROUP BY p.category
ORDER BY revenue DESC;
```

`SUM(SUM(...)) OVER ()` reads from the inside out: the inner `SUM` is the ordinary aggregate per category, and the
outer `SUM ... OVER ()` adds those five results together. Window functions run after `GROUP BY`, which is why this
works. Electronics brings in 58.1% of 2025 revenue, Home 26.6%. The shares add up to 100 (give or take rounding).

Most people find the CTE version easier to read, and it avoids repeating the revenue expression:

```sql The same shares from a CTE
WITH cat AS (
  SELECT p.category,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM order_items oi
  JOIN orders o   ON o.order_id = oi.order_id
  JOIN products p ON p.product_id = oi.product_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-01-01'
    AND o.order_date <  '2026-01-01'
  GROUP BY p.category
)
SELECT category,
       ROUND(revenue, 2) AS revenue,
       ROUND(100.0 * revenue / SUM(revenue) OVER (), 1) AS share_pct
FROM cat
ORDER BY revenue DESC;
```

## Share within a group

Add `PARTITION BY` and the denominator becomes the subtotal of each group. "What share of each region's 2025 orders
came through each channel?":

```sql Channel mix within each region, 2025
SELECT region, channel,
       COUNT(*) AS orders,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (PARTITION BY region), 1) AS pct_of_region
FROM orders
WHERE status <> 'Cancelled'
  AND order_date >= '2025-01-01'
  AND order_date <  '2026-01-01'
GROUP BY region, channel
ORDER BY region, channel;
```

Each region's three percentages add up to 100. The `100.0` matters: `COUNT(*)` is an integer, and integer division in
SQLite (and SQL Server and PostgreSQL) would truncate every share to 0.

> [!mistake] Filtering before computing the share
> The window total is computed over the rows that survive `WHERE` (and `HAVING`). Add `AND p.category IN ('Books',
> 'Grocery')` to the share query and Books suddenly holds about 51% "of revenue", because the denominator is now just
> the two categories. If you want the share of the whole business but only display some groups, compute the shares
> over all groups in a CTE and filter in the outer query.

## Year-over-year growth by category

Growth compares the same group across two periods. Put both years on one row with conditional aggregation, then
divide:

```sql 2025 vs 2024 revenue by category
WITH cat AS (
  SELECT p.category,
         SUM(CASE WHEN o.order_date >= '2024-01-01' AND o.order_date < '2025-01-01'
                  THEN oi.quantity * oi.unit_price * (1 - oi.discount) ELSE 0 END) AS rev_2024,
         SUM(CASE WHEN o.order_date >= '2025-01-01' AND o.order_date < '2026-01-01'
                  THEN oi.quantity * oi.unit_price * (1 - oi.discount) ELSE 0 END) AS rev_2025
  FROM order_items oi
  JOIN orders o   ON o.order_id = oi.order_id
  JOIN products p ON p.product_id = oi.product_id
  WHERE o.status <> 'Cancelled'
  GROUP BY p.category
)
SELECT category,
       ROUND(rev_2024, 2) AS rev_2024,
       ROUND(rev_2025, 2) AS rev_2025,
       ROUND(100.0 * (rev_2025 - rev_2024) / NULLIF(rev_2024, 0), 1) AS yoy_pct
FROM cat
ORDER BY yoy_pct DESC;
```

Home grew 123%, Fashion 102%, and Electronics 57%. `NULLIF(rev_2024, 0)` turns a zero base into NULL, so a category
launched in 2025 shows NULL growth instead of a division error (other databases) or a silent NULL you did not plan for.
Here the conditional sums use `ELSE 0` on purpose: a category with no 2024 sales should have 0 revenue that year, not
NULL.

With more than two years, keep one row per category and year and use `LAG` partitioned by category, as in
[period-over-period analysis](../10-time-analysis/02-period-over-period.html):

```sql Growth for every year, one row per category and year
WITH cat_year AS (
  SELECT p.category, strftime('%Y', o.order_date) AS yr,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM order_items oi
  JOIN orders o   ON o.order_id = oi.order_id
  JOIN products p ON p.product_id = oi.product_id
  WHERE o.status <> 'Cancelled'
  GROUP BY p.category, yr
)
SELECT category, yr, ROUND(revenue, 2) AS revenue,
       ROUND(100.0 * (revenue - LAG(revenue) OVER w) / LAG(revenue) OVER w, 1) AS yoy_pct
FROM cat_year
WINDOW w AS (PARTITION BY category ORDER BY yr)
ORDER BY category, yr;
```

## Growth versus share: percentage points

Everything grew, so does that mean everything is doing well? Compare each category's share in both years. The change
in a share is measured in **percentage points** (pp): a share moving from 20.9% to 26.6% is up 5.7 pp, which is a 27%
relative increase. Say which one you mean.

```sql Share in each year and the change in points
WITH cat AS (
  SELECT p.category,
         SUM(CASE WHEN o.order_date >= '2024-01-01' AND o.order_date < '2025-01-01'
                  THEN oi.quantity * oi.unit_price * (1 - oi.discount) ELSE 0 END) AS rev_2024,
         SUM(CASE WHEN o.order_date >= '2025-01-01' AND o.order_date < '2026-01-01'
                  THEN oi.quantity * oi.unit_price * (1 - oi.discount) ELSE 0 END) AS rev_2025
  FROM order_items oi
  JOIN orders o   ON o.order_id = oi.order_id
  JOIN products p ON p.product_id = oi.product_id
  WHERE o.status <> 'Cancelled'
  GROUP BY p.category
),
shares AS (
  SELECT category,
         100.0 * rev_2024 / SUM(rev_2024) OVER () AS share_2024,
         100.0 * rev_2025 / SUM(rev_2025) OVER () AS share_2025
  FROM cat
)
SELECT category,
       ROUND(share_2024, 1) AS share_2024,
       ROUND(share_2025, 1) AS share_2025,
       ROUND(share_2025 - share_2024, 1) AS change_pp
FROM shares
ORDER BY change_pp DESC;
```

Electronics grew 57% yet lost 6.7 points of share, because the business as a whole grew faster (about 76%). Home
gained 5.7 points. A category grows its share only when it grows faster than the total.

## Contribution to growth

The last slide asks where the growth came from. A category's **contribution** is its own change divided by the total
change. Contributions add up to 100%, which makes them ideal for a waterfall or bar chart.

```sql Where the 2025 growth came from
WITH cat AS (
  SELECT p.category,
         SUM(CASE WHEN o.order_date >= '2024-01-01' AND o.order_date < '2025-01-01'
                  THEN oi.quantity * oi.unit_price * (1 - oi.discount) ELSE 0 END) AS rev_2024,
         SUM(CASE WHEN o.order_date >= '2025-01-01' AND o.order_date < '2026-01-01'
                  THEN oi.quantity * oi.unit_price * (1 - oi.discount) ELSE 0 END) AS rev_2025
  FROM order_items oi
  JOIN orders o   ON o.order_id = oi.order_id
  JOIN products p ON p.product_id = oi.product_id
  WHERE o.status <> 'Cancelled'
  GROUP BY p.category
)
SELECT category,
       ROUND(rev_2025 - rev_2024, 2) AS change,
       ROUND(100.0 * (rev_2025 - rev_2024) / SUM(rev_2025 - rev_2024) OVER (), 1) AS contribution_pct,
       ROUND(100.0 * (rev_2025 - rev_2024) / SUM(rev_2024) OVER (), 1) AS growth_points
FROM cat
ORDER BY change DESC;
```

Electronics delivered 49% of the growth and Home 34%, even though Home started from a base less than a third the
size. The `growth_points` column divides each change by the **total 2024 revenue** instead: these values add up to
the company's overall growth rate (75.7%), so you can say "of our 75.7% growth, 37.2 points came from Electronics".

> [!warning] Growth rates do not add up
> You cannot average or add category growth rates to get the company's growth: Books grew 57% but is 2% of revenue.
> The total growth rate is the total change over the total base, which equals the sum of the growth points, not the
> mean of the growth rates. When some groups shrink, contributions can be negative and others can exceed 100%.

> [!dialect] Rounding and division in other databases
> In PostgreSQL, `ROUND(x, 1)` exists only for `numeric`; if your revenue column is `double precision`, cast first:
> `ROUND((100.0 * a / b)::numeric, 1)`. SQL Server truncates integer division like SQLite, and returns a division
> error for a zero denominator, so `NULLIF` is essential there. MySQL's `/` always returns a decimal, so `7 / 2` is
> `3.5000` (use `DIV` for integer division).

```postgres
SELECT category,
       ROUND((100.0 * revenue / SUM(revenue) OVER ())::numeric, 1) AS share_pct
FROM cat;
```

## Practice

```exercise
title: Region share of 2025 revenue
ordered: false
Return each order region's share of total **2025 revenue** (line revenue `quantity * unit_price * (1 - discount)`,
cancelled orders excluded, orders placed in 2025). Return `region`, `revenue` rounded to 2 decimals and `share_pct`
(the percentage of total 2025 revenue, 0 to 100) rounded to 1 decimal. One row per region.
--- hint
Group by `o.region`, then divide each region's revenue by `SUM(...) OVER ()` over the grouped rows. Multiply by `100.0`
before dividing.
--- solution
WITH reg AS (
  SELECT o.region,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-01-01'
    AND o.order_date <  '2026-01-01'
  GROUP BY o.region
)
SELECT region,
       ROUND(revenue, 2) AS revenue,
       ROUND(100.0 * revenue / SUM(revenue) OVER (), 1) AS share_pct
FROM reg;
--- explain
The window total runs over the five grouped rows, so each region is divided by the 2025 total. West and South
together bring in about two thirds of revenue.
```

```exercise
title: Channel growth, 2025 vs 2024
ordered: false
For each order `channel`, compare revenue in **2024** and **2025** (line revenue, cancelled orders excluded, years by
`order_date`). Return `channel`, `rev_2024` and `rev_2025` rounded to 2 decimals, and `yoy_pct`, the growth from 2024
to 2025 as a percentage rounded to 1 decimal. One row per channel.
--- hint
Two conditional sums with half-open date ranges, one per year, grouped by channel; growth is
`100.0 * (rev_2025 - rev_2024) / rev_2024`. Round only in the final SELECT.
--- solution
WITH ch AS (
  SELECT o.channel,
         SUM(CASE WHEN o.order_date >= '2024-01-01' AND o.order_date < '2025-01-01'
                  THEN oi.quantity * oi.unit_price * (1 - oi.discount) ELSE 0 END) AS rev_2024,
         SUM(CASE WHEN o.order_date >= '2025-01-01' AND o.order_date < '2026-01-01'
                  THEN oi.quantity * oi.unit_price * (1 - oi.discount) ELSE 0 END) AS rev_2025
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
  GROUP BY o.channel
)
SELECT channel,
       ROUND(rev_2024, 2) AS rev_2024,
       ROUND(rev_2025, 2) AS rev_2025,
       ROUND(100.0 * (rev_2025 - rev_2024) / NULLIF(rev_2024, 0), 1) AS yoy_pct
FROM ch;
--- explain
Computing the growth from the unrounded sums avoids small rounding errors in the percentage. `NULLIF` protects
against a channel with no 2024 revenue.
```

```exercise
title: Which regions drove the growth?
ordered: true
For each order region, calculate the revenue change from **2024 to 2025** (line revenue, cancelled orders excluded)
and its **contribution to total growth**: the region's change as a percentage of the change summed over all regions.
Return `region`, `revenue_change` rounded to 2 decimals and `contribution_pct` rounded to 1 decimal, sorted by
`revenue_change` from largest to smallest.
--- hint
Build `rev_2024` and `rev_2025` per region in a CTE, then divide `rev_2025 - rev_2024` by
`SUM(rev_2025 - rev_2024) OVER ()`.
--- solution
WITH reg AS (
  SELECT o.region,
         SUM(CASE WHEN o.order_date >= '2024-01-01' AND o.order_date < '2025-01-01'
                  THEN oi.quantity * oi.unit_price * (1 - oi.discount) ELSE 0 END) AS rev_2024,
         SUM(CASE WHEN o.order_date >= '2025-01-01' AND o.order_date < '2026-01-01'
                  THEN oi.quantity * oi.unit_price * (1 - oi.discount) ELSE 0 END) AS rev_2025
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
  GROUP BY o.region
)
SELECT region,
       ROUND(rev_2025 - rev_2024, 2) AS revenue_change,
       ROUND(100.0 * (rev_2025 - rev_2024) / SUM(rev_2025 - rev_2024) OVER (), 1) AS contribution_pct
FROM reg
ORDER BY revenue_change DESC;
--- explain
The contributions add up to 100%. Compare them with each region's share of revenue: a region whose contribution is
larger than its share is gaining ground.
```

## Check your understanding

```check
Category A's share of revenue moved from 20% to 25%. Which statement is correct?
- [ ] Its share grew by 5%
- [x] Its share grew by 5 percentage points, a 25% relative increase
- [ ] Its revenue grew by 25%
- [ ] Its revenue grew by 5 percentage points
> The difference between two percentages is measured in percentage points. 5 points on a base of 20 is a 25% relative
> increase in share. Neither number tells you how much revenue grew, which depends on how the total moved.
```

```check
Electronics revenue grew 57% while total revenue grew 76%. What happened to Electronics' share?
- [ ] It rose, because its revenue grew
- [x] It fell, because it grew more slowly than the total
- [ ] It stayed the same
- [ ] It cannot be known without the other categories' growth rates
> A share is value divided by total. If the value grows by a smaller factor than the total (1.57 versus 1.76), the
> ratio shrinks. Growing in absolute terms and losing share happen together all the time.
```

```check
What does `SUM(SUM(revenue)) OVER ()` return in a query grouped by category?
- [ ] An error, because aggregates cannot be nested
- [ ] Each category's revenue
- [x] The total revenue across all categories, repeated on every row
- [ ] A running total of revenue by category
> The inner SUM is the GROUP BY aggregate, one value per category. The outer SUM is a window function over the grouped
> rows, and the empty OVER () makes its window all rows, so it returns the grand total. A running total would need an
> ORDER BY inside OVER.
```

## Key takeaways

- Share of total: `value / SUM(value) OVER ()`; share within a group: add `PARTITION BY`.
- The window total only sees rows that survive `WHERE`; compute shares before filtering for display.
- YoY growth = (current - prior) / prior, guarded with `NULLIF`; a change in share is in percentage points.
- Contribution to growth = group change / total change, and it adds up to 100%; growth rates never add up.
