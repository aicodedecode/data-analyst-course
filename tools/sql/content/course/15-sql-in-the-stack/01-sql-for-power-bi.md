---
title: SQL for Power BI and BI tools
minutes: 40
job: Most analyst dashboards read from SQL; the views you write decide whether the Power BI report refreshes in two minutes or two hours, and whether its numbers match finance.
objectives:
  - Choose between Import and DirectQuery and explain what each means for the SQL the source receives
  - Explain query folding and keep Power Query steps foldable
  - Build star-schema views (facts and dimensions) that a BI model can load directly
  - Filter by date ranges with parameters in a way that folds into the SQL WHERE clause
review: Do heavy shaping in SQL views upstream, give the BI tool a clean star schema, and keep Power Query steps foldable so filters run in the database.
---

The sales director wants a Power BI report of revenue by region, category and month, refreshed every morning.
You could import the raw `orders`, `order_items` and `products` tables and build everything in Power Query and
DAX. Or you could give Power BI a small set of well-designed SQL views. The second option is faster to refresh,
easier to reuse in other reports, and keeps the definition of revenue in one place. This lesson covers what BI
tools do with your SQL and how to prepare data for them.

## Import or DirectQuery

Power BI (and most BI tools) can connect to a database in two main ways:

| Aspect | Import | DirectQuery |
|---|---|---|
| Where the data lives | copied into Power BI's in-memory engine at refresh | stays in the database |
| What the database sees | one big query per table at each refresh | a SQL query for every visual, every time a user filters |
| Speed for users | very fast | as fast as the database answers |
| Freshness | as of the last scheduled refresh (8 a day on Pro, 48 on Premium capacity) | live |
| Limits | model size (1 GB per semantic model on Pro) | each query may return at most 1 million rows to Power BI; some DAX and Power Query features unavailable |

Import is the default and the right choice for most reports. DirectQuery suits very large data, or data that
must be live; it puts the burden on the database, so the views behind it must be fast, typically backed by
indexes, summary tables or a warehouse. **Composite models** mix both: big facts in DirectQuery, small dimensions
in Import or **Dual** mode.

> [!job] SQL you write versus SQL Power BI writes
> With Import, you control the query: usually `SELECT ... FROM` your view. With DirectQuery, Power BI generates
> SQL on the fly from each visual, wrapping your view in subqueries. A view that is slow on its own makes every
> click slow, so test DirectQuery views with realistic filters and read their plans.

## Query folding

Power Query, the data preparation layer in Power BI and Excel, records each step you apply: filter rows, remove
columns, group, merge. With a database source it tries to translate those steps into one SQL statement that the
database runs. That translation is **query folding**. A filter on dates folds into a `WHERE`; removing columns
folds into the `SELECT` list; a group-by folds into `GROUP BY`.

When a step cannot be translated (many custom M functions, an added index column, merging with an Excel file,
some type conversions), folding stops: that step and every step after it run inside Power BI, on all the rows the
database sent. A table of 50 million rows then travels over the network before being filtered.

- Right-click a step and choose **View Native Query**: if it is available, the step folds. If greyed out, it
  probably does not (some connectors never show it).
- Put foldable steps (filters, column selection) first, and non-foldable ones last.
- Better: do the shaping in a SQL view, so Power Query only selects from it.

> [!dialect] Native queries and folding
> Pasting SQL into the connector's **SQL statement** box (a native query) sends it as written. Steps you add
> after it generally do not fold. In Power Query M, `Value.NativeQuery(source, sql, null, [EnableFolding = true])`
> allows later steps to fold on connectors that support it (such as SQL Server and PostgreSQL). Prefer a view in
> the database over long native queries pasted into reports: views are versioned, reusable and visible to DBAs.

## Give the model a star schema

Power BI's engine and DAX work best with a **star schema**: fact tables with numeric columns and keys, joined
to dimension tables with descriptive columns (see [star schema](../11-data-modeling/03-star-schema.html)).
Each table in the model should come from one view, named for the model: `dim_product`, `dim_customer`,
`dim_date`, `fact_sales`.

```sql A product dimension view
CREATE VIEW dim_product AS
SELECT product_id                         AS product_key,
       product_name                       AS "Product",
       category                           AS "Category",
       subcategory                        AS "Subcategory",
       COALESCE(brand, 'Unbranded')       AS "Brand",
       CASE WHEN is_active = 1 THEN 'Active' ELSE 'Discontinued' END AS "Status"
FROM products;

SELECT * FROM dim_product LIMIT 8;
```

Design choices for BI-facing views:

- **Business-friendly names** for the columns users see in the field list ("Category", not `cat_cd`). Keys
  stay technical; you hide them in the model.
- **No NULL in dimension attributes** that people slice by: `'Unbranded'` is a clearer bar label than "(Blank)".
- **Readable flags**: `'Active'`/`'Discontinued'` instead of 1/0.

```sql A fact view at order-line grain
CREATE VIEW fact_sales AS
SELECT oi.order_item_id,
       oi.order_id,
       CAST(strftime('%Y%m%d', o.order_date) AS INTEGER) AS date_key,
       oi.product_id                                     AS product_key,
       o.customer_id                                     AS customer_key,
       COALESCE(o.store_id, 0)                           AS store_key,
       o.channel,
       oi.quantity,
       oi.quantity * oi.unit_price * (1 - oi.discount)   AS net_revenue,
       oi.quantity * p.unit_cost                         AS cost
FROM order_items oi
JOIN orders o   ON o.order_id = oi.order_id
JOIN products p ON p.product_id = oi.product_id
WHERE o.status <> 'Cancelled';

SELECT COUNT(*)                     AS fact_rows,
       COUNT(DISTINCT order_id)     AS orders,
       ROUND(SUM(net_revenue), 2)   AS revenue
FROM fact_sales;
```

The fact view has **one row per order line**, integer keys to every dimension, and only additive numbers
(quantity, revenue, cost). Ratios such as margin % are computed as DAX measures from these sums, not stored per
row, because an average of row-level percentages is wrong at any higher level. `COALESCE(o.store_id, 0)` points
online orders to a "No store" dimension row instead of a NULL key, so relationships never lose rows.

A date dimension is required for time intelligence in DAX (year-to-date, same period last year). Build it once
in SQL with a recursive CTE, covering every day, including days with no sales:

```sql A date dimension for the model
CREATE VIEW dim_date AS
WITH RECURSIVE days(d) AS (
  SELECT '2023-01-01'
  UNION ALL
  SELECT date(d, '+1 day') FROM days WHERE d < '2025-12-31'
)
SELECT CAST(strftime('%Y%m%d', d) AS INTEGER)         AS date_key,
       d                                              AS "Date",
       CAST(strftime('%Y', d) AS INTEGER)             AS "Year",
       'Q' || ((CAST(strftime('%m', d) AS INTEGER) + 2) / 3) AS "Quarter",
       strftime('%Y-%m', d)                           AS "Year Month",
       CAST(strftime('%m', d) AS INTEGER)             AS month_number,
       CASE WHEN strftime('%w', d) IN ('0', '6') THEN 'Weekend' ELSE 'Weekday' END AS "Day Type"
FROM days;

SELECT "Year", COUNT(*) AS days, MIN("Date") AS first_day, MAX("Date") AS last_day
FROM dim_date
GROUP BY "Year"
ORDER BY "Year";
```

In Power BI you then mark `dim_date` as the date table and relate `fact_sales.date_key` to `dim_date.date_key`.
`month_number` is there so "Year Month" or a month name can be sorted correctly ("Sort by column").

> [!mistake] Importing raw tables and fixing everything in Power Query
> Twenty applied steps per table, repeated in every report, are slow to refresh, break folding and drift apart
> between reports. Apply the rule "as far upstream as possible, as far downstream as necessary": cleaning,
> joins, business rules and keys belong in SQL views (or the warehouse); only report-specific presentation and
> DAX measures belong in Power BI.

## Parameterized date filters

Large fact tables are rarely imported whole. Power BI's **incremental refresh** reloads only recent partitions,
using two date/time parameters that must be named `RangeStart` and `RangeEnd`. The filter step must fold, and must
use `>=` on one side and `<` on the other so no row lands in two partitions:

```m
// Power Query (M): the filter step for incremental refresh folds into the SQL WHERE clause
let
    Source   = Sql.Database("brightcart-sql.example.com", "Brightcart"),
    Sales    = Source{[Schema = "dbo", Item = "fact_sales"]}[Data],
    Filtered = Table.SelectRows(Sales, each [order_datetime] >= RangeStart and [order_datetime] < RangeEnd)
in
    Filtered
```

For this to work, the fact view needs a real date/time column (here `order_datetime`) alongside the integer
`date_key`. The SQL the database receives is the same half-open range you have written all course:

```sql What the folded filter amounts to
WITH params AS (
  SELECT '2025-10-01' AS range_start,
         '2025-11-01' AS range_end
)
SELECT o.channel,
       COUNT(*) AS orders
FROM orders o
CROSS JOIN params p
WHERE o.order_date >= p.range_start
  AND o.order_date <  p.range_end
GROUP BY o.channel
ORDER BY o.channel;
```

> [!dialect] Date parameters in the database
> The same pattern appears in stored procedures and parameterized views: `WHERE order_date >= @start AND
> order_date < @end` in SQL Server, `$1`/`$2` placeholders in PostgreSQL client code, and named parameters in
> most BI tools (Tableau, Looker, Metabase). Keep the column bare so the filter can use an index or partition.

```tsql
CREATE OR ALTER FUNCTION dbo.fn_sales_between (@start DATETIME2, @end DATETIME2)
RETURNS TABLE AS RETURN
  SELECT * FROM dbo.fact_sales
  WHERE order_datetime >= @start AND order_datetime < @end;   -- an inline table-valued function
```

## Practice

```exercise
title: A customer dimension view
ordered: true
Create a view `dim_customer` with `customer_key` (the customer id), `"Customer"` (first name, a space, last
name), `"Segment"`, `"City"` and `"State"`, where a NULL state becomes `'Outside India'`. Then return, from the
view, `"State"` and the number of customers as `customers` for the 5 states with the most customers, ties broken
by state name.
--- hint
`first_name || ' ' || last_name` builds the name and `COALESCE(state, 'Outside India')` fills the state. Group the
view by `"State"`, order by `customers DESC, "State"`, `LIMIT 5`.
--- solution
CREATE VIEW dim_customer AS
SELECT customer_id                          AS customer_key,
       first_name || ' ' || last_name       AS "Customer",
       segment                              AS "Segment",
       city                                 AS "City",
       COALESCE(state, 'Outside India')     AS "State"
FROM customers;

SELECT "State", COUNT(*) AS customers
FROM dim_customer
GROUP BY "State"
ORDER BY customers DESC, "State"
LIMIT 5;
--- explain
The view replaces NULL states with a label users understand, so the slicer shows "Outside India" instead of
"(Blank)". Double quotes allow spaces and capitals in column names that appear in the report's field list.
```

```exercise
title: Monthly revenue from the fact view
ordered: true
Create the view `fact_sales` (one row per non-cancelled order line with `date_key` as an integer `YYYYMMDD`,
`product_key` and `net_revenue`), then use it to return monthly revenue for **2025**: `year_month` as `'YYYY-MM'`
and `revenue` rounded to 2 decimals, one row per month, ordered by `year_month`.
--- hint
`CAST(strftime('%Y%m%d', o.order_date) AS INTEGER)` builds the key. To get the month back from the key, use
`date_key / 100` (integer division gives `YYYYMM`) or `substr(CAST(date_key AS TEXT), 1, 4) || '-' || substr(CAST(date_key AS TEXT), 5, 2)`.
Filter with `date_key >= 20250101 AND date_key < 20260101`.
--- solution
CREATE VIEW fact_sales AS
SELECT oi.order_item_id,
       CAST(strftime('%Y%m%d', o.order_date) AS INTEGER) AS date_key,
       oi.product_id                                     AS product_key,
       oi.quantity * oi.unit_price * (1 - oi.discount)   AS net_revenue
FROM order_items oi
JOIN orders o ON o.order_id = oi.order_id
WHERE o.status <> 'Cancelled';

SELECT substr(CAST(date_key AS TEXT), 1, 4) || '-' || substr(CAST(date_key AS TEXT), 5, 2) AS year_month,
       ROUND(SUM(net_revenue), 2) AS revenue
FROM fact_sales
WHERE date_key >= 20250101 AND date_key < 20260101
GROUP BY year_month
ORDER BY year_month;
--- explain
Integer date keys compare and range-filter like dates. In the Power BI model the month would come from
`dim_date`; here you derive it from the key to check the view's totals against the source.
```

```exercise
title: A date dimension for Q1 2025
ordered: true
Using a recursive CTE, generate every day from `'2025-01-01'` to `'2025-03-31'` and return `date_key` (integer
`YYYYMMDD`), `full_date` and `day_type` (`'Weekend'` for Saturday and Sunday, otherwise `'Weekday'`) for the
**weekend days only**, ordered by `full_date`.
--- hint
Start the recursion at `'2025-01-01'`, add a day with `date(d, '+1 day')` while `d < '2025-03-31'`.
`strftime('%w', d)` returns `'0'` for Sunday and `'6'` for Saturday.
--- solution
WITH RECURSIVE days(d) AS (
  SELECT '2025-01-01'
  UNION ALL
  SELECT date(d, '+1 day') FROM days WHERE d < '2025-03-31'
),
dim AS (
  SELECT CAST(strftime('%Y%m%d', d) AS INTEGER) AS date_key,
         d                                      AS full_date,
         CASE WHEN strftime('%w', d) IN ('0', '6') THEN 'Weekend' ELSE 'Weekday' END AS day_type
  FROM days
)
SELECT date_key, full_date, day_type
FROM dim
WHERE day_type = 'Weekend'
ORDER BY full_date;
--- explain
A date dimension lists every day whether or not anything happened, which DAX time intelligence requires. The
first quarter of 2025 has 26 weekend days.
```

## Check your understanding

```check
A report must show orders placed in the last few minutes, on a 400-million-row table. Which storage mode fits?
- [ ] Import with a daily refresh
- [x] DirectQuery, with the source tuned (indexes or aggregations) for the queries visuals send
- [ ] Import, refreshing every minute
- [ ] Exporting the table to Excel
> Live data needs DirectQuery. Import refreshes on a schedule with daily limits. The cost is that every visual
> interaction queries the database, so the views must be fast.
```

```check
In Power Query you filter a SQL Server table to 2025, then add a custom column with a complex M function, then
filter to the South region. What happens with query folding?
- [ ] Every step folds, because the source is SQL Server
- [x] The 2025 filter folds; folding stops at the custom column, so the region filter runs inside Power BI
- [ ] Nothing folds once a custom column exists anywhere in the query
- [ ] Only the last step folds
> Folding proceeds step by step until a step cannot be translated. Moving the region filter before the custom
> column, or doing both in a SQL view, lets the database do the filtering.
```

```check
Where should a "margin %" calculation live for a Power BI report built on `fact_sales`?
- [ ] As a per-row column in the fact view, averaged in visuals
- [x] As a DAX measure computed from SUM of revenue and SUM of cost
- [ ] In a separate table imported from Excel
- [ ] In the date dimension
> Ratios are not additive: averaging row-level percentages gives wrong totals. Store additive columns in the fact
> and compute the ratio from sums at whatever level the visual shows.
```

## Key takeaways

- Import copies data at refresh; DirectQuery sends SQL for every visual, so its views must be fast.
- Keep Power Query steps foldable, filter first, and check with View Native Query.
- Feed the model a star schema of views: integer keys, friendly names, no NULL keys, additive facts, a full date dimension.
- Date-range parameters (`RangeStart`/`RangeEnd`) must fold into a half-open `>=` / `<` filter on a bare column.
