---
title: Star schema, facts and dimensions
minutes: 40
job: Power BI models, data warehouses and most reporting tables you will touch are organized as star schemas, and building or querying one is a core analyst skill.
objectives:
  - Distinguish fact tables (measurements) from dimension tables (descriptive context)
  - Build a small star schema from Brightcart source tables with CREATE TABLE ... AS
  - Explain conformed dimensions and combine two fact tables through a shared dimension
  - Compare star and snowflake designs and explain why Power BI works best with a star
review: A star schema has one central fact table of measurements at a declared grain, surrounded by denormalized dimension tables joined one-to-many on keys; facts are combined only through shared (conformed) dimensions, never joined directly.
---

The finance team wants a Power BI report: revenue and margin by month, category, region, store and customer
segment, sliced any way they like. You could hand them the source tables (`orders`, `order_items`, `products`,
`customers`, `stores`), but every chart would need the right four-way join, and they would get the joins wrong.
Instead, you reshape the data into a **star schema**: one table of measurements in the middle, surrounded by
tables that describe them.

## Facts and dimensions

A star schema has two kinds of table.

| Aspect | Fact table | Dimension table |
|---|---|---|
| Holds | Measurements of a business event: quantity, revenue, cost | Descriptive context: who, what, where, when |
| Example rows | One per order line | One per product, customer, store, day |
| Size | Long (thousands to billions of rows) | Short and wide (tens to millions of rows) |
| Columns | Foreign keys to dimensions + numeric measures | A key + many text attributes |
| Used for | `SUM`, `COUNT`, `AVG` | `GROUP BY`, filters, slicers |

The test for a column: if you would add it up, it belongs in the fact table; if you would group or filter by it,
it belongs in a dimension. The design is named for its shape: the fact in the middle, each dimension joined to it
by one line, like the points of a star.

```text
                 dim_date
                    |
   dim_customer -- fact_sales -- dim_product
                    |
                 dim_store
```

## Building a star from Brightcart

The block below creates four dimensions and one fact table, then runs a typical report query. Read it top to
bottom; each `CREATE TABLE ... AS` is one table of the star.

```sql Build a star schema and query it
-- When: one row per calendar day, with ready-made grouping columns
CREATE TABLE dim_date AS
WITH RECURSIVE days(full_date) AS (
  SELECT '2023-01-01'
  UNION ALL
  SELECT date(full_date, '+1 day') FROM days WHERE full_date < '2025-12-31'
)
SELECT CAST(strftime('%Y%m%d', full_date) AS INTEGER)            AS date_key,
       full_date,
       CAST(strftime('%Y', full_date) AS INTEGER)                AS year,
       (CAST(strftime('%m', full_date) AS INTEGER) + 2) / 3      AS quarter,
       strftime('%Y-%m', full_date)                              AS year_month,
       CASE WHEN strftime('%w', full_date) IN ('0', '6') THEN 1 ELSE 0 END AS is_weekend
FROM days;

-- What: products, with category and subcategory flattened in
CREATE TABLE dim_product AS
SELECT product_id AS product_key, product_name, category, subcategory,
       COALESCE(brand, 'Unbranded') AS brand
FROM products;

-- Who: customers
CREATE TABLE dim_customer AS
SELECT customer_id AS customer_key, first_name || ' ' || last_name AS customer_name,
       segment, city, COALESCE(state, 'Outside India') AS state, country
FROM customers;

-- Where: stores, plus one row for orders that have no store
CREATE TABLE dim_store AS
SELECT store_id AS store_key, store_name, city, region FROM stores
UNION ALL
SELECT 0, 'No store (online or marketplace)', 'n/a', 'n/a';

-- The fact: one row per order line
CREATE TABLE fact_sales AS
SELECT oi.order_item_id,
       oi.order_id,                                            -- degenerate dimension
       CAST(strftime('%Y%m%d', o.order_date) AS INTEGER) AS date_key,
       oi.product_id                AS product_key,
       o.customer_id                AS customer_key,
       COALESCE(o.store_id, 0)      AS store_key,
       o.channel,
       o.status,
       oi.quantity,
       oi.quantity * oi.unit_price * (1 - oi.discount) AS net_revenue,
       oi.quantity * p.unit_cost                       AS cost
FROM order_items AS oi
JOIN orders   AS o ON o.order_id = oi.order_id
JOIN products AS p ON p.product_id = oi.product_id;

-- A typical report: revenue and margin by year and category
SELECT d.year,
       p.category,
       ROUND(SUM(f.net_revenue), 2) AS revenue,
       ROUND(100.0 * SUM(f.net_revenue - f.cost) / SUM(f.net_revenue), 1) AS margin_pct
FROM fact_sales AS f
JOIN dim_date    AS d ON d.date_key = f.date_key
JOIN dim_product AS p ON p.product_key = f.product_key
WHERE f.status <> 'Cancelled'
GROUP BY d.year, p.category
ORDER BY d.year, p.category;
```

The report query has the shape every star query has: `FROM` the fact, `JOIN` the dimensions you need on their
keys, filter and group by dimension columns, aggregate fact columns. Whatever slice the finance team wants, only
the dimension in the `GROUP BY` changes.

Design choices worth noticing:

- **Date key as an integer** (`20250314`): compact, sorts correctly and readable by humans. `dim_date` carries
  `year`, `quarter` and `year_month`, so nobody writes date functions in reports.
- **No NULL foreign keys**: online orders point to store key 0, "No store", instead of NULL. Inner joins then keep
  every fact row, and reports show a labelled group instead of a blank.
- **Degenerate dimension**: `order_id` stays in the fact table without a dimension of its own, so you can still
  count orders or trace a line back to its order.
- **Cost captured on the fact**: margin is a fact measure. The fact copies today's `unit_cost` because Brightcart
  does not record historical cost; a production model would capture cost at the time of sale.

> [!note] What CREATE TABLE AS does not copy
> `CREATE TABLE ... AS SELECT` copies column names and rows, not primary keys, foreign keys or indexes. In a real
> warehouse you would create the tables with constraints first and load them with `INSERT INTO ... SELECT`
> (covered in [Creating and changing data](../12-ddl-dml/01-create-table.html)), or let a tool such as dbt manage
> them.

## Conformed dimensions

A **conformed dimension** is one dimension shared, with the same keys and meanings, by several fact tables. Because
both facts speak the same "language", you can compare them side by side. Comparing facts through shared dimensions
is called **drilling across**.

Brightcart's web events and sales both refer to products. With one `dim_product`, you can put product views (from
one fact) next to units sold (from another). The safe method: aggregate each fact to the dimension's grain first,
then join the two results on the dimension key.

```sql Drill across two facts through a conformed product dimension
CREATE TABLE dim_product AS
SELECT product_id AS product_key, product_name, category FROM products;

CREATE TABLE fact_web_events AS
SELECT event_id, product_id AS product_key, event_type, date(event_time) AS event_date
FROM web_events
WHERE product_id IS NOT NULL;

CREATE TABLE fact_sales AS
SELECT oi.order_item_id, oi.product_id AS product_key, date(o.order_date) AS order_date,
       o.status, oi.quantity
FROM order_items AS oi
JOIN orders AS o ON o.order_id = oi.order_id;

WITH views AS (
  SELECT product_key, COUNT(*) AS product_views
  FROM fact_web_events
  WHERE event_type = 'product_view'
  GROUP BY product_key
),
units AS (
  SELECT product_key, SUM(quantity) AS units_sold
  FROM fact_sales
  WHERE status <> 'Cancelled'
    AND order_date BETWEEN '2025-09-01' AND '2025-11-30'
  GROUP BY product_key
)
SELECT p.category,
       SUM(COALESCE(v.product_views, 0)) AS product_views,
       SUM(COALESCE(u.units_sold, 0))    AS units_sold
FROM dim_product AS p
LEFT JOIN views AS v ON v.product_key = p.product_key
LEFT JOIN units AS u ON u.product_key = p.product_key
GROUP BY p.category
ORDER BY p.category;
```

Both measures cover the web data's period (September to November 2025). Each fact is reduced to one row per
product before the join, so neither can multiply the other. `order_date` here holds only the date, so `BETWEEN`
with the last day is safe.

> [!mistake] Joining two fact tables directly
> `fact_sales JOIN fact_web_events ON product_key` pairs every sale of a product with every view of it: a product
> with 200 lines and 300 views produces 60,000 rows, and both sums are inflated. Facts relate through dimensions.
> Aggregate each fact to a shared grain, then join the aggregates (or let the BI tool do it through the shared
> dimension).

## Star vs snowflake

In a **snowflake schema**, dimensions are normalized into further tables: `dim_product` keeps a `category_key`, and
category names live in `dim_category`. It saves a little space and avoids repeating category names, at the cost of
one more join in every query.

```sql A snowflaked product dimension needs an extra join
CREATE TABLE dim_category AS
SELECT ROW_NUMBER() OVER (ORDER BY category) AS category_key, category
FROM (SELECT DISTINCT category FROM products);

CREATE TABLE dim_product_snow AS
SELECT p.product_id AS product_key, p.product_name, c.category_key
FROM products AS p
JOIN dim_category AS c ON c.category = p.category;

SELECT c.category, SUM(oi.quantity) AS units
FROM order_items AS oi
JOIN dim_product_snow AS p ON p.product_key = oi.product_id
JOIN dim_category     AS c ON c.category_key = p.category_key
GROUP BY c.category
ORDER BY c.category;
```

| Aspect | Star | Snowflake |
|---|---|---|
| Dimensions | Denormalized, one table each | Normalized into several tables |
| Joins per query | One per dimension | More |
| Storage | Slightly more repetition | Slightly less |
| Ease of use | Simpler for analysts and BI tools | Harder to navigate |

Dimension tables are small compared to facts, so the space a snowflake saves rarely matters. Most teams default to
a star and snowflake only where a sub-dimension is shared or very large.

## Why Power BI prefers a star

Microsoft's guidance for Power BI is to model data as a star schema
([Understand star schema and the importance for Power BI](https://learn.microsoft.com/en-us/power-bi/guidance/star-schema)).
The main reasons:

- **Filters flow one way, cleanly**: each dimension filters the fact through a single one-to-many relationship.
  Snowflakes create chains, and flat tables or fact-to-fact links create ambiguous or many-to-many paths.
- **Simpler DAX**: measures like `SUM(fact_sales[net_revenue])` work for every slicer automatically, because
  every dimension reaches the fact in one hop.
- **Compression and speed**: the in-memory engine compresses long, narrow fact tables of integer keys and numbers
  very well, while text lives once in small dimension tables.
- **Usability**: report authors see "Product", "Customer", "Date" and one table of numbers, which matches how they
  think about the business.

```dax
Revenue := SUM ( fact_sales[net_revenue] )
Margin % := DIVIDE ( [Revenue] - SUM ( fact_sales[cost] ), [Revenue] )
```

`DIVIDE` is DAX's safe division, the same idea as `NULLIF` in SQL.

> [!job] Where this happens at work
> Analysts often write the SQL views that feed Power BI: one view per dimension and one per fact. If the model
> starts as one wide table, splitting it into a star is usually the single biggest improvement in report speed and
> DAX simplicity.

## Practice

```exercise
title: Weekend vs weekday revenue
ordered: true
The starter builds `dim_date` and `fact_sales`. Add a query that returns `year`, `day_type` (`'Weekend'` when
`is_weekend = 1`, otherwise `'Weekday'`) and `revenue` (sum of `net_revenue` for non-cancelled lines, rounded to
2 decimals). One row per year and day type, sorted by `year`, then `day_type`.
--- hint
Join `fact_sales` to `dim_date` on `date_key`, filter `status <> 'Cancelled'`, and group by `d.year` and a CASE on
`d.is_weekend`.
--- starter
CREATE TABLE dim_date AS
WITH RECURSIVE days(full_date) AS (
  SELECT '2023-01-01'
  UNION ALL
  SELECT date(full_date, '+1 day') FROM days WHERE full_date < '2025-12-31'
)
SELECT CAST(strftime('%Y%m%d', full_date) AS INTEGER) AS date_key,
       CAST(strftime('%Y', full_date) AS INTEGER) AS year,
       CASE WHEN strftime('%w', full_date) IN ('0', '6') THEN 1 ELSE 0 END AS is_weekend
FROM days;

CREATE TABLE fact_sales AS
SELECT CAST(strftime('%Y%m%d', o.order_date) AS INTEGER) AS date_key,
       o.status,
       oi.quantity * oi.unit_price * (1 - oi.discount) AS net_revenue
FROM order_items AS oi
JOIN orders AS o ON o.order_id = oi.order_id;

-- your query here
--- solution
CREATE TABLE dim_date AS
WITH RECURSIVE days(full_date) AS (
  SELECT '2023-01-01'
  UNION ALL
  SELECT date(full_date, '+1 day') FROM days WHERE full_date < '2025-12-31'
)
SELECT CAST(strftime('%Y%m%d', full_date) AS INTEGER) AS date_key,
       CAST(strftime('%Y', full_date) AS INTEGER) AS year,
       CASE WHEN strftime('%w', full_date) IN ('0', '6') THEN 1 ELSE 0 END AS is_weekend
FROM days;

CREATE TABLE fact_sales AS
SELECT CAST(strftime('%Y%m%d', o.order_date) AS INTEGER) AS date_key,
       o.status,
       oi.quantity * oi.unit_price * (1 - oi.discount) AS net_revenue
FROM order_items AS oi
JOIN orders AS o ON o.order_id = oi.order_id;

SELECT d.year,
       CASE WHEN d.is_weekend = 1 THEN 'Weekend' ELSE 'Weekday' END AS day_type,
       ROUND(SUM(f.net_revenue), 2) AS revenue
FROM fact_sales AS f
JOIN dim_date AS d ON d.date_key = f.date_key
WHERE f.status <> 'Cancelled'
GROUP BY d.year, day_type
ORDER BY d.year, day_type;
--- explain
Once `is_weekend` lives in the date dimension, every report can slice by it without date functions. Weekdays bring
in more revenue mainly because there are five of them for every two weekend days.
```

```exercise
title: Revenue by segment and store region
ordered: true
Build `dim_customer` (customer key and `segment`), `dim_store` (store key and `region`, plus a row with key 0 and
region `'No store'`) and `fact_sales` (customer key, store key with 0 for NULL `store_id`, `status` and
`net_revenue`). Then return `segment`, `store_region` and `revenue` (non-cancelled, rounded to 2 decimals). One row
per segment and store region, sorted by `segment`, then `store_region`.
--- hint
`dim_store` is `SELECT store_id AS store_key, region FROM stores UNION ALL SELECT 0, 'No store'`. In the fact, use
`COALESCE(o.store_id, 0)`. The final query joins the fact to both dimensions with inner joins.
--- solution
CREATE TABLE dim_customer AS
SELECT customer_id AS customer_key, segment FROM customers;

CREATE TABLE dim_store AS
SELECT store_id AS store_key, region FROM stores
UNION ALL
SELECT 0, 'No store';

CREATE TABLE fact_sales AS
SELECT o.customer_id AS customer_key,
       COALESCE(o.store_id, 0) AS store_key,
       o.status,
       oi.quantity * oi.unit_price * (1 - oi.discount) AS net_revenue
FROM order_items AS oi
JOIN orders AS o ON o.order_id = oi.order_id;

SELECT c.segment,
       s.region AS store_region,
       ROUND(SUM(f.net_revenue), 2) AS revenue
FROM fact_sales AS f
JOIN dim_customer AS c ON c.customer_key = f.customer_key
JOIN dim_store    AS s ON s.store_key = f.store_key
WHERE f.status <> 'Cancelled'
GROUP BY c.segment, s.region
ORDER BY c.segment, store_region;
--- explain
The "No store" member means inner joins keep online and marketplace sales. With a NULL store key, an inner join
would drop more than two-thirds of the orders without any error.
```

```exercise
title: Views and units by category, through a conformed dimension
ordered: true
For each product **category**, compare web interest with sales during the web data's period. Return `category`,
`product_views` (number of `product_view` events in `web_events`) and `units_sold` (sum of `quantity` on
non-cancelled orders dated **1 September to 30 November 2025**). Aggregate each source to one row per product
first, then join both to `products`. One row per category, sorted by `product_views` descending, then `category`.
--- hint
Two CTEs, `views` and `units`, each grouped by `product_id`. Then `FROM products LEFT JOIN views ... LEFT JOIN
units ...` and `SUM(COALESCE(..., 0))` grouped by category. Use `o.order_date >= '2025-09-01' AND o.order_date <
'2025-12-01'`.
--- solution
WITH views AS (
  SELECT product_id, COUNT(*) AS product_views
  FROM web_events
  WHERE event_type = 'product_view'
  GROUP BY product_id
),
units AS (
  SELECT oi.product_id, SUM(oi.quantity) AS units_sold
  FROM order_items AS oi
  JOIN orders AS o ON o.order_id = oi.order_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-09-01' AND o.order_date < '2025-12-01'
  GROUP BY oi.product_id
)
SELECT p.category,
       SUM(COALESCE(v.product_views, 0)) AS product_views,
       SUM(COALESCE(u.units_sold, 0))    AS units_sold
FROM products AS p
LEFT JOIN views AS v ON v.product_id = p.product_id
LEFT JOIN units AS u ON u.product_id = p.product_id
GROUP BY p.category
ORDER BY product_views DESC, p.category;
--- explain
`products` plays the conformed dimension. Because each source is reduced to one row per product before the joins,
views and units cannot multiply each other. `order_date` has a time part, so the half-open range is required here.
```

## Check your understanding

```check
Which column belongs in a fact table rather than a dimension table?
- [ ] `product_name`
- [ ] `customer_segment`
- [x] `net_revenue` for an order line
- [ ] `store_region`
> Facts hold measurements you aggregate. Names, segments and regions describe the context and belong in dimensions, where you group and filter by them.
```

```check
Why does the star schema in this lesson give online orders store key 0 ("No store") instead of NULL?
- [ ] SQLite cannot store NULL in integer columns
- [x] So inner joins to `dim_store` keep those fact rows and reports show a labelled group instead of losing them
- [ ] Because 0 sorts before other keys
- [ ] To make the store dimension larger
> A NULL foreign key fails every inner join, so those sales would silently vanish from any report that touches the store dimension. A dedicated "unknown / not applicable" member is standard practice.
```

```check
You need product views (from `fact_web_events`) next to units sold (from `fact_sales`) by product. What is the correct approach?
- [ ] Join the two fact tables on `product_key`, then sum both measures
- [x] Aggregate each fact to one row per product, then join the results through the shared product dimension
- [ ] Union the two fact tables and sum everything
- [ ] Copy the views column into fact_sales
> Joining facts directly pairs every sale with every view of the same product and inflates both sums. Drilling across through a conformed dimension keeps each measure at its own correct total.
```

## Key takeaways

- Facts hold measurements at a declared grain; dimensions hold the descriptive attributes you group and filter by.
- Star queries: `FROM` the fact, join dimensions on keys, group by dimension columns, aggregate fact columns.
- Use an "unknown" dimension member instead of NULL foreign keys, and keep identifiers like `order_id` as
  degenerate dimensions.
- Combine facts only through conformed dimensions, after aggregating each to the shared grain.
- Power BI works best with a star: one-hop, one-to-many filters, simple DAX and good compression.
