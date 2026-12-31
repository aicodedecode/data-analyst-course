---
title: Pivoting and unpivoting
minutes: 35
job: Finance and management want grids, with years or months across the top and categories down the side, while BI tools and further SQL want long tables; moving data between the two shapes is routine analyst work.
objectives:
  - Pivot rows into columns with conditional aggregation
  - Add total columns and a total row to a pivoted report
  - Unpivot wide columns back into rows with UNION ALL or a cross join to a list of labels
  - Recognize PIVOT and UNPIVOT in SQL Server and crosstab in PostgreSQL, and their limits
review: Pivot with one SUM(CASE WHEN pivot_value = ... THEN measure END) per output column, grouped by the row dimension only; unpivot with one SELECT per column glued together with UNION ALL.
---

The CFO wants one small table for the board pack: "revenue by category, with 2023, 2024 and 2025 side by side". Your
query naturally produces a **long** table, one row per category and year. The board wants a **wide** one, one row per
category with a column per year. Turning row values into columns is a **pivot**; turning columns back into rows is an
**unpivot**.

| Shape | Example | Good for |
|---|---|---|
| Long | `category, year, revenue` (15 rows) | BI tools, charts, joins, further SQL |
| Wide | `category, y2023, y2024, y2025` (5 rows) | reading, slides, spreadsheets, comparing across columns |

## Pivot with conditional aggregation

The portable pivot is the conditional aggregation you learned in
[module 4](../04-aggregation/04-conditional-aggregation.html): group by the row dimension, and write one aggregate
per output column, each counting only the rows that belong to that column.

```sql Revenue by category, one column per year
SELECT p.category,
       ROUND(SUM(CASE WHEN strftime('%Y', o.order_date) = '2023'
                      THEN oi.quantity * oi.unit_price * (1 - oi.discount) END), 2) AS y2023,
       ROUND(SUM(CASE WHEN strftime('%Y', o.order_date) = '2024'
                      THEN oi.quantity * oi.unit_price * (1 - oi.discount) END), 2) AS y2024,
       ROUND(SUM(CASE WHEN strftime('%Y', o.order_date) = '2025'
                      THEN oi.quantity * oi.unit_price * (1 - oi.discount) END), 2) AS y2025
FROM order_items oi
JOIN orders o   ON o.order_id = oi.order_id
JOIN products p ON p.product_id = oi.product_id
WHERE o.status <> 'Cancelled'
GROUP BY p.category
ORDER BY p.category;
```

Five rows, one per category. Each `CASE` returns the line revenue for rows of its year and NULL otherwise, and `SUM`
skips NULLs. If a category had no sales in a year, that cell would be NULL rather than 0, which is honest ("no data")
but may need `COALESCE(..., 0)` before it goes into a spreadsheet.

> [!mistake] Grouping by the pivot column too
> `GROUP BY p.category, strftime('%Y', o.order_date)` returns 15 rows in a staircase: each row has a value in one year
> column and NULL in the other two. The pivot column must appear **only inside the CASE expressions**, never in
> `GROUP BY`. Group by the dimension you want down the side, and nothing else.

```sql The staircase you get from the extra GROUP BY column
SELECT p.category,
       ROUND(SUM(CASE WHEN strftime('%Y', o.order_date) = '2024'
                      THEN oi.quantity * oi.unit_price * (1 - oi.discount) END), 2) AS y2024,
       ROUND(SUM(CASE WHEN strftime('%Y', o.order_date) = '2025'
                      THEN oi.quantity * oi.unit_price * (1 - oi.discount) END), 2) AS y2025
FROM order_items oi
JOIN orders o   ON o.order_id = oi.order_id
JOIN products p ON p.product_id = oi.product_id
WHERE o.status <> 'Cancelled'
GROUP BY p.category, strftime('%Y', o.order_date)
ORDER BY p.category
LIMIT 6;
```

## Pivoting by quarter or month

The pivot column can be any expression. Finance thinks in quarters, and the general ledger stores revenue as positive
and costs as negative amounts:

```sql 2025 P&L lines by quarter
SELECT a.account_type,
       ROUND(SUM(CASE WHEN t.txn_date < '2025-04-01' THEN t.amount END), 2) AS q1,
       ROUND(SUM(CASE WHEN t.txn_date >= '2025-04-01' AND t.txn_date < '2025-07-01' THEN t.amount END), 2) AS q2,
       ROUND(SUM(CASE WHEN t.txn_date >= '2025-07-01' AND t.txn_date < '2025-10-01' THEN t.amount END), 2) AS q3,
       ROUND(SUM(CASE WHEN t.txn_date >= '2025-10-01' THEN t.amount END), 2) AS q4,
       ROUND(SUM(t.amount), 2) AS full_year
FROM gl_transactions t
JOIN gl_accounts a ON a.account_id = t.account_id
WHERE t.txn_date >= '2025-01-01' AND t.txn_date < '2026-01-01'
GROUP BY a.account_type
ORDER BY a.account_type;
```

The `WHERE` limits the data to 2025 once, so each `CASE` only has to split the year. The `full_year` column is a plain
`SUM` over the same rows, and it equals the sum of the four quarters, which is a quick check that no row fell between
the quarter conditions. Q4 revenue is far above the other quarters: the festive season.

Twelve monthly columns work the same way, `CASE WHEN strftime('%m', t.txn_date) = '01' THEN ...`, one per month. SQL
cannot create columns from data on its own: every output column is written in the query.

## Totals in both directions

Reports usually need a total column and a total row. The total column is one more aggregate; the total row is a second
query with no `GROUP BY`, stacked underneath with `UNION ALL`.

```sql Orders by year and channel, with totals
WITH grid AS (
  SELECT strftime('%Y', order_date) AS order_year,
         COUNT(CASE WHEN channel = 'Online'      THEN 1 END) AS online,
         COUNT(CASE WHEN channel = 'Store'       THEN 1 END) AS store,
         COUNT(CASE WHEN channel = 'Marketplace' THEN 1 END) AS marketplace,
         COUNT(*) AS total
  FROM orders
  GROUP BY strftime('%Y', order_date)
)
SELECT order_year, online, store, marketplace, total FROM grid
UNION ALL
SELECT 'Total', SUM(online), SUM(store), SUM(marketplace), SUM(total) FROM grid
ORDER BY order_year;
```

`'Total'` sorts after `'2025'` because digits come before letters, so the total row lands last. When the labels do
not sort that conveniently, add a helper column (0 for detail rows, 1 for the total) and sort by it first.

> [!tip] Pivot last
> Keep data long for as long as possible and pivot in the final step. A long table can be filtered, joined and charted;
> a wide one has to be rewritten every time a new year or category appears. If the report lives in Power BI or Excel,
> hand over the long table and let the matrix visual or pivot table do the pivot.

## Unpivot with UNION ALL

Unpivoting is the reverse: data arrives wide, often from a spreadsheet, and you need it long to analyze it. Write one
`SELECT` per column, each returning the same three things (the key, a label saying which column it came from, and the
value), and stack them with `UNION ALL`.

```sql A spreadsheet-style budget turned into rows
CREATE TABLE budget_wide (
  cost_center TEXT, q1 REAL, q2 REAL, q3 REAL, q4 REAL
);
INSERT INTO budget_wide VALUES
  ('HQ',        1200000, 1250000, 1250000, 1400000),
  ('Retail',    3300000, 3100000, 3400000, NULL),
  ('Warehouse',  800000,  820000,  850000,  990000);

SELECT cost_center, 'Q1' AS quarter, q1 AS budget FROM budget_wide
UNION ALL
SELECT cost_center, 'Q2', q2 FROM budget_wide
UNION ALL
SELECT cost_center, 'Q3', q3 FROM budget_wide
UNION ALL
SELECT cost_center, 'Q4', q4 FROM budget_wide
ORDER BY cost_center, quarter;
```

Three rows with four value columns become 12 rows. Column names come from the first `SELECT`. Use `UNION ALL`, not
`UNION`: two quarters with the same budget for the same cost center are two real rows, and `UNION` would also spend
time sorting to remove duplicates. Retail's missing Q4 stays as a row with a NULL budget; add `WHERE q4 IS NOT NULL`
to that branch if blanks should disappear.

The UNION ALL version reads the table once per column. With many columns, cross join the table to a small list of
labels instead and pick the matching column with `CASE`, which reads it once:

```sql Unpivot with a list of labels
CREATE TABLE budget_wide (
  cost_center TEXT, q1 REAL, q2 REAL, q3 REAL, q4 REAL
);
INSERT INTO budget_wide VALUES
  ('HQ',        1200000, 1250000, 1250000, 1400000),
  ('Retail',    3300000, 3100000, 3400000, NULL),
  ('Warehouse',  800000,  820000,  850000,  990000);

WITH quarters(quarter) AS (VALUES ('Q1'), ('Q2'), ('Q3'), ('Q4'))
SELECT b.cost_center, q.quarter,
       CASE q.quarter WHEN 'Q1' THEN b.q1 WHEN 'Q2' THEN b.q2
                      WHEN 'Q3' THEN b.q3 WHEN 'Q4' THEN b.q4 END AS budget
FROM budget_wide b
CROSS JOIN quarters q
ORDER BY b.cost_center, q.quarter;
```

Same 12 rows. Each wide row is paired with each label, and the `CASE` picks the column that matches the label.

## PIVOT, UNPIVOT and crosstab in other databases

> [!dialect] Built-in pivot syntax
> SQL Server, Oracle, Snowflake, BigQuery and DuckDB have `PIVOT` and `UNPIVOT` operators. PostgreSQL has the
> `crosstab` function in the `tablefunc` extension. MySQL and SQLite have neither, so conditional aggregation is the
> answer there, and it works everywhere. Whichever you use, the output columns are fixed in the query; a pivot whose
> columns follow the data needs dynamic SQL (a query that builds and runs another query).

SQL Server's `PIVOT` groups by every source column that is not the pivot or the value column, so feed it a derived
table with exactly the columns you want:

```tsql
SELECT category, [2023], [2024], [2025]
FROM (
  SELECT p.category, YEAR(o.order_date) AS order_year,
         oi.quantity * oi.unit_price * (1 - oi.discount) AS revenue
  FROM order_items AS oi
  JOIN orders   AS o ON o.order_id = oi.order_id
  JOIN products AS p ON p.product_id = oi.product_id
  WHERE o.status <> 'Cancelled'
) AS src
PIVOT (SUM(revenue) FOR order_year IN ([2023], [2024], [2025])) AS pvt;
```

`UNPIVOT` silently drops rows whose value is NULL, unlike the UNION ALL version, and all the unpivoted columns must
have the same data type:

```tsql
SELECT cost_center, quarter, budget
FROM budget_wide
UNPIVOT (budget FOR quarter IN (q1, q2, q3, q4)) AS u;
```

PostgreSQL's two-argument `crosstab` takes a query returning row label, column label and value (sorted by row label),
plus a query listing the column labels. You declare the output columns and their types yourself:

```postgres
CREATE EXTENSION IF NOT EXISTS tablefunc;

SELECT *
FROM crosstab(
  $$SELECT p.category, EXTRACT(YEAR FROM o.order_date)::int,
           SUM(oi.quantity * oi.unit_price * (1 - oi.discount))
    FROM order_items oi
    JOIN orders o   ON o.order_id = oi.order_id
    JOIN products p ON p.product_id = oi.product_id
    WHERE o.status <> 'Cancelled'
    GROUP BY 1, 2
    ORDER BY 1, 2$$,
  $$VALUES (2023), (2024), (2025)$$
) AS ct(category text, y2023 numeric, y2024 numeric, y2025 numeric);
```

In PostgreSQL, many analysts skip `crosstab` and use conditional aggregation with `FILTER`:
`SUM(revenue) FILTER (WHERE order_year = 2024) AS y2024`. To unpivot, PostgreSQL pairs each row with a `VALUES` list
through a lateral join:

```postgres
SELECT b.cost_center, v.quarter, v.budget
FROM budget_wide AS b
CROSS JOIN LATERAL (VALUES ('Q1', b.q1), ('Q2', b.q2), ('Q3', b.q3), ('Q4', b.q4)) AS v(quarter, budget);
```

## Practice

```exercise
title: Orders by region and channel
ordered: false
Count orders (any status) by region, with **one column per channel**. Return `region`, `online_orders`,
`store_orders` and `marketplace_orders`, one row per region. A region with no orders in a channel shows 0.
--- hint
Group by `region` only. Use `COUNT(CASE WHEN channel = 'Online' THEN 1 END)` (no ELSE) or
`SUM(CASE WHEN ... THEN 1 ELSE 0 END)` for each channel.
--- starter
SELECT region,
       COUNT(CASE WHEN channel = 'Online' THEN 1 END) AS online_orders
FROM orders
GROUP BY region;
--- solution
SELECT region,
       COUNT(CASE WHEN channel = 'Online'      THEN 1 END) AS online_orders,
       COUNT(CASE WHEN channel = 'Store'       THEN 1 END) AS store_orders,
       COUNT(CASE WHEN channel = 'Marketplace' THEN 1 END) AS marketplace_orders
FROM orders
GROUP BY region;
--- explain
`COUNT` counts non-NULL values, and a CASE without ELSE is NULL for the other channels, so each column counts only
its own channel. COUNT returns 0, not NULL, for a group with no matches.
```

```exercise
title: 2025 revenue by category and quarter
ordered: false
Build a grid of **2025 revenue** (line revenue `quantity * unit_price * (1 - discount)`, cancelled orders excluded,
quarters by `order_date`) with one row per product `category` and columns `q1`, `q2`, `q3` and `q4` (January to
March, April to June, July to September, October to December). Round each value to 2 decimals.
--- hint
Filter the year in `WHERE` with a half-open range, then write four `SUM(CASE WHEN ... THEN revenue END)` columns, each
with its own date range. Group by category only.
--- solution
SELECT p.category,
       ROUND(SUM(CASE WHEN o.order_date < '2025-04-01'
                      THEN oi.quantity * oi.unit_price * (1 - oi.discount) END), 2) AS q1,
       ROUND(SUM(CASE WHEN o.order_date >= '2025-04-01' AND o.order_date < '2025-07-01'
                      THEN oi.quantity * oi.unit_price * (1 - oi.discount) END), 2) AS q2,
       ROUND(SUM(CASE WHEN o.order_date >= '2025-07-01' AND o.order_date < '2025-10-01'
                      THEN oi.quantity * oi.unit_price * (1 - oi.discount) END), 2) AS q3,
       ROUND(SUM(CASE WHEN o.order_date >= '2025-10-01'
                      THEN oi.quantity * oi.unit_price * (1 - oi.discount) END), 2) AS q4
FROM order_items oi
JOIN orders o   ON o.order_id = oi.order_id
JOIN products p ON p.product_id = oi.product_id
WHERE o.status <> 'Cancelled'
  AND o.order_date >= '2025-01-01'
  AND o.order_date <  '2026-01-01'
GROUP BY p.category;
--- explain
Comparing full timestamps against the first day of the next quarter keeps every order, including those placed late on
the last day of a quarter. `(CAST(strftime('%m', o.order_date) AS INTEGER) + 2) / 3` is another way to compute the
quarter number.
```

```exercise
title: One row per contact point
ordered: false
The CRM team wants customers' contact details in long form. For customers with `customer_id` 1 to 20, return one row
per **non-NULL** email or phone: `customer_id`, `contact_type` (the text `'email'` or `'phone'`) and `contact_value`
(the email address or phone number). Customers missing one of the two get only one row.
--- hint
Write one SELECT for emails and one for phones, each with `WHERE ... IS NOT NULL` and the customer-id filter, and
combine them with UNION ALL.
--- solution
SELECT customer_id, 'email' AS contact_type, email AS contact_value
FROM customers
WHERE customer_id <= 20 AND email IS NOT NULL
UNION ALL
SELECT customer_id, 'phone', phone
FROM customers
WHERE customer_id <= 20 AND phone IS NOT NULL;
--- explain
40 possible values, minus 5 missing emails and 3 missing phones, leaves 32 rows. Each branch needs its own WHERE,
because a WHERE applies only to the SELECT it belongs to, not to the whole UNION.
```

## Check your understanding

```check
This query should return one row per category with a column per year, but it returns 15 rows with mostly NULLs. Why?

    SELECT category,
           SUM(CASE WHEN yr = '2024' THEN revenue END) AS y2024,
           SUM(CASE WHEN yr = '2025' THEN revenue END) AS y2025
    FROM sales
    GROUP BY category, yr;

- [ ] The CASE expressions need `ELSE 0`
- [x] `yr` is in the GROUP BY, so each year gets its own row
- [ ] SUM cannot be used with CASE
- [ ] The year must be compared as a number, not text
> Grouping by `yr` makes one group per category and year, and in each group only one CASE matches. Group by the row
> dimension only; the pivot column belongs inside the CASE expressions. Adding `ELSE 0` would turn the NULLs into
> zeros but keep the 15 rows.
```

```check
You unpivot a table with columns `q1` to `q4` using four SELECTs. Why use `UNION ALL` rather than `UNION`?
- [ ] `UNION` cannot combine more than two SELECTs
- [x] `UNION` removes duplicate rows, which can silently merge real rows and costs extra work; an unpivot needs every row kept
- [ ] `UNION ALL` sorts the output by quarter
- [ ] `UNION` drops NULL values
> UNION removes duplicate rows. If the quarter label is in each row the risk is small, but forget it once and real
> data disappears; UNION ALL keeps every row and skips the de-duplication work. Neither sorts or drops NULLs.
```

```check
In SQL Server, a wide table has a NULL in `q4` for one cost center. What happens to that value with `UNPIVOT`
compared with the UNION ALL method?
- [x] UNPIVOT drops the row; UNION ALL keeps it with a NULL value
- [ ] Both keep it with a NULL value
- [ ] Both drop it
- [ ] UNPIVOT fails with an error
> UNPIVOT silently removes NULL values, which can make a missing budget look like a quarter that was never planned.
> The UNION ALL method returns a row for every column unless you filter NULLs yourself, so you decide.
```

## Key takeaways

- Pivot: `GROUP BY` the row dimension, one `SUM(CASE WHEN ... THEN measure END)` per output column.
- Every pivot column is written in the query; columns that follow the data need dynamic SQL.
- Total row: a second aggregate with `UNION ALL`; total column: one more aggregate.
- Unpivot: one SELECT per column with `UNION ALL`, or a cross join to a list of labels with `CASE`.
- SQL Server's `PIVOT`/`UNPIVOT` and PostgreSQL's `crosstab` are shortcuts, not requirements; `UNPIVOT` drops NULLs.
