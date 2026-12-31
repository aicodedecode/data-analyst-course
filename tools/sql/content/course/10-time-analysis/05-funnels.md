---
title: Conversion funnels
minutes: 35
job: Product and marketing teams ask where visitors drop off between landing and buying, and which devices or campaigns convert best; a funnel query answers both.
objectives:
  - Count distinct visitors reaching each funnel step and calculate step and overall conversion
  - Build an ordered funnel in which each step must happen after the previous one
  - Attribute each visitor to one device and one traffic source and compare conversion
review: A funnel counts distinct visitors per step (not events), in order, from one consistent population; conversion = visitors at a step / visitors at the previous step (or at the first step for overall conversion).
---

The e-commerce manager asks: "Of the people who look at a product, how many add it to the cart, how many start
checkout, and how many buy? And is mobile really converting worse than desktop?" The `web_events` table records
every step a visitor takes, identified by a cookie, `anonymous_id`. A **funnel** turns those events into a few
numbers that show where people drop off.

## Step counts: visitors, not events

The first instinct is to count events per type. That answers the wrong question: one visitor who adds three items
to the cart produces three `add_to_cart` events.

```sql Events vs distinct visitors per step
SELECT event_type,
       COUNT(*)                     AS events,
       COUNT(DISTINCT anonymous_id) AS visitors
FROM web_events
GROUP BY event_type
ORDER BY visitors DESC;
```

There are 882 `add_to_cart` events but only 838 visitors who added to cart. Funnels are always about **people**
(visitors, users, customers), so use `COUNT(DISTINCT ...)`.

> [!mistake] Counting events instead of visitors
> A conversion rate built from event counts (purchases / product views) mixes up "how many people" with "how many
> times". Repeat views inflate the bottom, repeat purchases inflate the top, and the rate drifts whenever behavior
> changes. Count distinct visitors at every step.

## A funnel in one row

The standard shape is one row per visitor with a 1/0 flag per step, then one summary row. `MAX(CASE ...)` gives
1 if the visitor did the step at least once.

```sql Visitor funnel with step and overall conversion
WITH visitor_steps AS (
  SELECT anonymous_id,
         MAX(CASE WHEN event_type = 'product_view' THEN 1 ELSE 0 END) AS viewed,
         MAX(CASE WHEN event_type = 'add_to_cart'  THEN 1 ELSE 0 END) AS carted,
         MAX(CASE WHEN event_type = 'checkout'     THEN 1 ELSE 0 END) AS checked_out,
         MAX(CASE WHEN event_type = 'purchase'     THEN 1 ELSE 0 END) AS purchased
  FROM web_events
  GROUP BY anonymous_id
)
SELECT SUM(viewed)      AS viewed,
       SUM(carted)      AS carted,
       SUM(checked_out) AS checked_out,
       SUM(purchased)   AS purchased,
       ROUND(100.0 * SUM(carted)      / SUM(viewed), 1)      AS view_to_cart_pct,
       ROUND(100.0 * SUM(checked_out) / SUM(carted), 1)      AS cart_to_checkout_pct,
       ROUND(100.0 * SUM(purchased)   / SUM(checked_out), 1) AS checkout_to_purchase_pct,
       ROUND(100.0 * SUM(purchased)   / SUM(viewed), 1)      AS overall_pct
FROM visitor_steps;
```

Two kinds of rate appear in every funnel report:

- **Step conversion**: visitors at a step / visitors at the previous step. It shows where the biggest leak is.
  Here, only about 36% of product viewers add to cart, while about 62% of checkouts become purchases.
- **Overall conversion**: visitors at a step / visitors at the first step. About 12.9% of product viewers buy.

Writing the steps in one row also makes it easy to present as a bar chart or to UNPIVOT later.

## Ordered funnels: steps must happen in sequence

The flag version only asks "did the visitor ever do this step?". A visitor who bought something, and three weeks
later viewed a product, counts as converting from that view. A strict funnel requires each step to happen **after**
the previous one. The small example below builds three visitors inline, so you can see the difference.

```sql Unordered vs ordered on a toy dataset
WITH events(anonymous_id, event_time, event_type) AS (
  VALUES ('v1', '2025-10-01 10:00:00', 'product_view'),
         ('v1', '2025-10-01 10:05:00', 'add_to_cart'),
         ('v1', '2025-10-01 10:09:00', 'purchase'),
         ('v2', '2025-10-02 09:00:00', 'add_to_cart'),   -- cart before any view
         ('v2', '2025-10-03 18:00:00', 'product_view'),
         ('v3', '2025-10-04 12:00:00', 'product_view')
),
first_view AS (
  SELECT anonymous_id, MIN(event_time) AS viewed_at
  FROM events
  WHERE event_type = 'product_view'
  GROUP BY anonymous_id
),
cart_after_view AS (
  SELECT v.anonymous_id, MIN(e.event_time) AS carted_at
  FROM first_view AS v
  JOIN events AS e
    ON e.anonymous_id = v.anonymous_id
   AND e.event_type = 'add_to_cart'
   AND e.event_time > v.viewed_at
  GROUP BY v.anonymous_id
)
SELECT (SELECT COUNT(DISTINCT anonymous_id) FROM events WHERE event_type = 'add_to_cart') AS carted_any_order,
       (SELECT COUNT(*) FROM cart_after_view) AS carted_after_view;
```

Visitor `v2` added to cart before viewing, so the unordered count says 2 and the ordered count says 1. Each step's
CTE starts from the visitors who reached the previous step and keeps only events after that step's time. Chaining
the CTEs builds the full ordered funnel:

```sql Ordered funnel on web_events
WITH s1 AS (
  SELECT anonymous_id, MIN(event_time) AS t
  FROM web_events
  WHERE event_type = 'product_view'
  GROUP BY anonymous_id
),
s2 AS (
  SELECT s1.anonymous_id, MIN(e.event_time) AS t
  FROM s1
  JOIN web_events AS e
    ON e.anonymous_id = s1.anonymous_id AND e.event_type = 'add_to_cart' AND e.event_time > s1.t
  GROUP BY s1.anonymous_id
),
s3 AS (
  SELECT s2.anonymous_id, MIN(e.event_time) AS t
  FROM s2
  JOIN web_events AS e
    ON e.anonymous_id = s2.anonymous_id AND e.event_type = 'checkout' AND e.event_time > s2.t
  GROUP BY s2.anonymous_id
),
s4 AS (
  SELECT s3.anonymous_id, MIN(e.event_time) AS t
  FROM s3
  JOIN web_events AS e
    ON e.anonymous_id = s3.anonymous_id AND e.event_type = 'purchase' AND e.event_time > s3.t
  GROUP BY s3.anonymous_id
)
SELECT 'product_view' AS step, COUNT(*) AS visitors FROM s1
UNION ALL SELECT 'add_to_cart', COUNT(*) FROM s2
UNION ALL SELECT 'checkout',    COUNT(*) FROM s3
UNION ALL SELECT 'purchase',    COUNT(*) FROM s4;
```

On Brightcart's tracking data the ordered and unordered counts match (2320, 838, 484, 300), which is itself a
useful data-quality finding: events arrive in a sensible order. On real sites they often differ, because of
tracking bugs, back-button behavior and visitors who return days later. Production funnels usually add a time
limit too, for example `AND e.event_time <= datetime(s1.t, '+1 day')`, or require all steps within one
[session](06-sessionization.html).

## Conversion by device and traffic source

To compare segments, each visitor must belong to exactly one segment. A visitor who browsed on mobile and
returned on desktop would otherwise be counted in both. A common rule is **first touch**: use the device and
`utm_source` of the visitor's first event.

```sql Conversion by device (first-touch)
WITH first_touch AS (
  SELECT anonymous_id, device, utm_source
  FROM (
    SELECT anonymous_id, device, utm_source,
           ROW_NUMBER() OVER (PARTITION BY anonymous_id ORDER BY event_time, event_id) AS rn
    FROM web_events
  ) AS ranked
  WHERE rn = 1
),
visitor_steps AS (
  SELECT anonymous_id,
         MAX(CASE WHEN event_type = 'add_to_cart' THEN 1 ELSE 0 END) AS carted,
         MAX(CASE WHEN event_type = 'purchase'    THEN 1 ELSE 0 END) AS purchased
  FROM web_events
  GROUP BY anonymous_id
)
SELECT f.device,
       COUNT(*)           AS visitors,
       SUM(v.carted)      AS carted,
       SUM(v.purchased)   AS purchased,
       ROUND(100.0 * SUM(v.purchased) / COUNT(*), 1) AS conversion_pct
FROM first_touch AS f
JOIN visitor_steps AS v ON v.anonymous_id = f.anonymous_id
GROUP BY f.device
ORDER BY conversion_pct DESC;
```

Desktop converts at about 18.5% against about 10.3% on mobile, even though mobile brings twice as many visitors.
That is the kind of finding a product team acts on. `event_id` in the ROW_NUMBER order is a tie-breaker so that
"first event" is always well defined.

> [!tip] Say which attribution you used
> First touch credits the source that brought the visitor in; last touch credits the source of the visit that
> converted. They can rank channels differently. Name the rule in the chart title or a footnote.

> [!dialect] Conditional counts in other dialects
> PostgreSQL and SQLite accept `COUNT(DISTINCT anonymous_id) FILTER (WHERE event_type = 'purchase')`. SQL Server
> and MySQL do not support `FILTER`; use `COUNT(DISTINCT CASE WHEN ... THEN anonymous_id END)`. BigQuery also has
> `COUNTIF(condition)`.

```postgres
SELECT COUNT(DISTINCT anonymous_id) FILTER (WHERE event_type = 'product_view') AS viewed,
       COUNT(DISTINCT anonymous_id) FILTER (WHERE event_type = 'purchase')     AS purchased
FROM web_events;
```

```tsql
SELECT COUNT(DISTINCT CASE WHEN event_type = 'product_view' THEN anonymous_id END) AS viewed,
       COUNT(DISTINCT CASE WHEN event_type = 'purchase'     THEN anonymous_id END) AS purchased
FROM web_events;
```

## Practice

```exercise
title: Funnel step counts
ordered: true
Return one row per funnel step with the number of **distinct visitors** (`anonymous_id`) who reached it. Return
`event_type` and `visitors`, sorted by `visitors` descending, then `event_type`.
--- hint
`COUNT(DISTINCT anonymous_id)` grouped by `event_type`.
--- starter
SELECT event_type, COUNT(*) AS visitors
FROM web_events
GROUP BY event_type
ORDER BY visitors DESC, event_type;
--- solution
SELECT event_type,
       COUNT(DISTINCT anonymous_id) AS visitors
FROM web_events
GROUP BY event_type
ORDER BY visitors DESC, event_type;
--- explain
The starter counts events. page_view and product_view both have 2320 visitors, so the second sort key makes the
order fully defined.
```

```exercise
title: Conversion by traffic source
ordered: true
Attribute each visitor to the `utm_source` of their **first event** (earliest `event_time`, ties broken by
`event_id`), showing NULL sources as `'(unknown)'`. For each source return `utm_source`, `visitors`, `purchasers`
(visitors with at least one `purchase` event) and `conversion_pct` (purchasers / visitors in percent, rounded to
1 decimal). One row per source, sorted by `conversion_pct` descending, then `utm_source`.
--- hint
Pick the first event per visitor with `ROW_NUMBER() OVER (PARTITION BY anonymous_id ORDER BY event_time,
event_id)`, build a purchased flag per visitor with `MAX(CASE ...)`, join them, and use `COALESCE(utm_source,
'(unknown)')`.
--- solution
WITH first_touch AS (
  SELECT anonymous_id, utm_source
  FROM (
    SELECT anonymous_id, utm_source,
           ROW_NUMBER() OVER (PARTITION BY anonymous_id ORDER BY event_time, event_id) AS rn
    FROM web_events
  ) AS ranked
  WHERE rn = 1
),
visitor_steps AS (
  SELECT anonymous_id,
         MAX(CASE WHEN event_type = 'purchase' THEN 1 ELSE 0 END) AS purchased
  FROM web_events
  GROUP BY anonymous_id
)
SELECT COALESCE(f.utm_source, '(unknown)') AS utm_source,
       COUNT(*) AS visitors,
       SUM(v.purchased) AS purchasers,
       ROUND(100.0 * SUM(v.purchased) / COUNT(*), 1) AS conversion_pct
FROM first_touch AS f
JOIN visitor_steps AS v ON v.anonymous_id = f.anonymous_id
GROUP BY COALESCE(f.utm_source, '(unknown)')
ORDER BY conversion_pct DESC, utm_source;
--- explain
Affiliate traffic is small but converts best (about 16.9%). Grouping by the raw column would also work, but
grouping by the COALESCE expression keeps the label and the group identical.
```

```exercise
title: Ordered cart-to-purchase by device
ordered: true
Using first-touch `device` (device of the visitor's earliest event, ties broken by `event_id`), count for each device
the visitors who added to cart (`carted`, using each visitor's first `add_to_cart` time) and the visitors who made a
`purchase` **after** that first add-to-cart (`purchased_after_cart`). Return `device`, `carted`,
`purchased_after_cart` and `cart_conversion_pct` (purchased_after_cart / carted in percent, rounded to 1 decimal).
One row per device, sorted by `device`.
--- hint
Build `first_touch`, a `carts` CTE with `MIN(event_time)` of add_to_cart per visitor, and a `buys` CTE that joins
carts to purchase events with `e.event_time > c.t`. LEFT JOIN buys onto carts so non-buyers stay.
--- solution
WITH first_touch AS (
  SELECT anonymous_id, device
  FROM (
    SELECT anonymous_id, device,
           ROW_NUMBER() OVER (PARTITION BY anonymous_id ORDER BY event_time, event_id) AS rn
    FROM web_events
  ) AS ranked
  WHERE rn = 1
),
carts AS (
  SELECT anonymous_id, MIN(event_time) AS t
  FROM web_events
  WHERE event_type = 'add_to_cart'
  GROUP BY anonymous_id
),
buys AS (
  SELECT DISTINCT c.anonymous_id
  FROM carts AS c
  JOIN web_events AS e
    ON e.anonymous_id = c.anonymous_id
   AND e.event_type = 'purchase'
   AND e.event_time > c.t
)
SELECT f.device,
       COUNT(*) AS carted,
       COUNT(b.anonymous_id) AS purchased_after_cart,
       ROUND(100.0 * COUNT(b.anonymous_id) / COUNT(*), 1) AS cart_conversion_pct
FROM carts AS c
JOIN first_touch AS f ON f.anonymous_id = c.anonymous_id
LEFT JOIN buys AS b ON b.anonymous_id = c.anonymous_id
GROUP BY f.device
ORDER BY f.device;
--- explain
COUNT(b.anonymous_id) counts only carts with a matching later purchase, because the LEFT JOIN leaves NULL for the
rest. Desktop carts convert better than mobile carts, so the mobile gap is not only about adding to cart.
```

## Check your understanding

```check
Why does a funnel count `COUNT(DISTINCT anonymous_id)` rather than `COUNT(*)` per step?
- [ ] COUNT(*) does not work with GROUP BY
- [x] A visitor can trigger a step several times, and the funnel measures people, not repetitions
- [ ] DISTINCT makes the query faster
- [ ] anonymous_id contains NULLs that COUNT(*) would include
> Repeat events inflate event counts unevenly across steps. Distinct visitors keep every step measured on the same unit.
```

```check
In an unordered funnel, a visitor who purchased on Monday and viewed a product on Friday counts as having viewed and purchased. What fixes this?
- [ ] Counting events instead of visitors
- [ ] Using first-touch attribution
- [x] Requiring each step's event to occur after the previous step's time, for example with chained CTEs joined on `event_time > previous_time`
- [ ] Filtering out visitors who purchased
> An ordered funnel only credits a step when it happens after the step before it. Attribution decides which segment a visitor belongs to, which is a different problem.
```

```check
A visitor's events come from both mobile and desktop. What does first-touch attribution do?
- [ ] Counts the visitor in both segments
- [ ] Drops the visitor from the analysis
- [x] Assigns the visitor to the device of their earliest event, so each visitor is in exactly one segment
- [ ] Assigns the visitor to the device used for the purchase
> Each visitor must sit in exactly one segment, or segment totals exceed the overall total. Using the purchase device would be last-touch attribution.
```

## Key takeaways

- Count distinct visitors at every step, never events.
- One row per visitor with `MAX(CASE ...)` flags, then sum the flags, is the standard funnel shape.
- Ordered funnels chain one CTE per step, each requiring a later timestamp than the step before.
- Assign each visitor to one segment (first touch is common) before comparing conversion, and say which rule you used.
