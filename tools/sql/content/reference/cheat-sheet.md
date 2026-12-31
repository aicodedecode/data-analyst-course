---
title: SQL cheat sheet
summary: The syntax a working analyst reaches for every day, with runnable examples on the Brightcart database and a translation table for SQLite, PostgreSQL, SQL Server and MySQL.
---

Every `sql` block on this page runs in your browser on the Brightcart database (SQLite). Edit and run them freely; each run starts from a fresh copy. Where other databases write something differently, the [dialect translation table](#dialect-translation-table) at the end has the equivalent.

## Query order

You write the clauses in this order. The database evaluates them in a different one, which is why a `SELECT` alias cannot be used in `WHERE`, but can be used in `ORDER BY`. See [How a query is evaluated](../course/04-aggregation/06-order-of-execution.html).

| Written order | Evaluated | What it does |
|---|---|---|
| `SELECT` | 5 | Picks and computes output columns |
| `FROM` / `JOIN` | 1 | Reads and combines tables |
| `WHERE` | 2 | Keeps rows (no aggregates allowed) |
| `GROUP BY` | 3 | Forms groups |
| `HAVING` | 4 | Keeps groups (aggregates allowed) |
| `ORDER BY` | 6 | Sorts the result |
| `LIMIT` | 7 | Caps the number of rows |

Window functions are computed after `HAVING` and before `ORDER BY`, so you cannot filter on them in `WHERE`; wrap them in a CTE first.

```sql All seven clauses in one query
SELECT region,
       COUNT(*) AS orders_2025
FROM orders
WHERE order_date >= '2025-01-01' AND order_date < '2026-01-01'
  AND status <> 'Cancelled'
GROUP BY region
HAVING COUNT(*) > 100
ORDER BY orders_2025 DESC
LIMIT 5;
```

## Filtering

| Need | Syntax |
|---|---|
| Compare | `=  <>  <  <=  >  >=` |
| Combine | `AND`, `OR`, `NOT` (use parentheses when mixing `AND` and `OR`) |
| List | `region IN ('North', 'South')` |
| Inclusive range | `unit_price BETWEEN 500 AND 1000` |
| Half-open date range | `order_date >= '2025-01-01' AND order_date < '2025-02-01'` |
| Pattern | `email LIKE '%@gmail.com'` (`%` any run, `_` one character) |
| Missing value | `email IS NULL`, `email IS NOT NULL` (never `= NULL`) |

```sql Online orders in January 2025 with a discount code
SELECT order_id, order_date, discount_code
FROM orders
WHERE channel = 'Online'
  AND order_date >= '2025-01-01' AND order_date < '2025-02-01'
  AND discount_code IS NOT NULL
ORDER BY order_date
LIMIT 10;
```

> [!warning] NOT IN and NULL
> `x NOT IN (subquery)` returns no rows at all if the subquery returns a single NULL. Use `NOT EXISTS` instead.

`LIKE` is case-insensitive for ASCII letters in SQLite and case-sensitive in PostgreSQL (which offers `ILIKE`). Lessons: [WHERE](../course/02-filtering/01-where.html), [NULL logic](../course/02-filtering/05-null-logic.html).

## Functions

### String

| Task | SQLite |
|---|---|
| Change case | `UPPER(s)`, `LOWER(s)` |
| Remove spaces | `TRIM(s)`, `LTRIM(s)`, `RTRIM(s)` |
| Length | `LENGTH(s)` |
| Part of a string | `SUBSTR(s, start, length)` (first character is 1) |
| Find position | `INSTR(s, 'x')` (0 when not found) |
| Replace text | `REPLACE(s, 'old', 'new')` |
| Join strings | `a || ' ' || b` |

```sql Clean names and email domains
SELECT customer_id,
       UPPER(SUBSTR(first_name, 1, 1)) || '. ' || last_name AS short_name,
       SUBSTR(email, INSTR(email, '@') + 1) AS email_domain
FROM customers
WHERE email IS NOT NULL
LIMIT 10;
```

### Date

Dates are ISO text in SQLite. `order_date` includes a time, so use `date(order_date)` for the day.

| Task | SQLite |
|---|---|
| Day only | `date(order_date)` |
| Year, month | `strftime('%Y', d)`, `strftime('%Y-%m', d)` |
| First of month | `date(d, 'start of month')` |
| Add time | `date(d, '+7 days')`, `date(d, '+1 month')` |
| Days between | `julianday(b) - julianday(a)` |
| Day of week | `strftime('%w', d)` (0 = Sunday) |

```sql Days from order to shipment
SELECT order_id,
       date(order_date) AS order_day,
       ship_date,
       CAST(julianday(ship_date) - julianday(date(order_date)) AS INTEGER) AS days_to_ship
FROM orders
WHERE ship_date IS NOT NULL
LIMIT 10;
```

### Numeric

| Task | SQLite |
|---|---|
| Round | `ROUND(x, 2)` |
| Avoid integer division | `1.0 * a / b` or `CAST(a AS REAL) / b` |
| Remainder | `a % b` |
| Absolute value | `ABS(x)` |
| Floor, ceiling | `FLOOR(x)`, `CEIL(x)` |

```sql Line revenue and margin
SELECT oi.order_item_id,
       ROUND(oi.quantity * oi.unit_price * (1 - oi.discount), 2) AS line_revenue,
       ROUND(oi.quantity * (oi.unit_price * (1 - oi.discount) - p.unit_cost), 2) AS gross_profit
FROM order_items AS oi
JOIN products AS p ON p.product_id = oi.product_id
LIMIT 10;
```

### NULL handling

| Task | Syntax |
|---|---|
| First non-NULL | `COALESCE(a, b, 'default')` |
| Turn a value into NULL | `NULLIF(x, 0)` |
| Safe division | `a / NULLIF(b, 0)` |

```sql Label missing brands and divide safely
SELECT product_name,
       brand,
       COALESCE(brand, 'Unbranded') AS brand_label,
       ROUND(100.0 * (unit_price - unit_cost) / NULLIF(unit_price, 0), 2) AS margin_pct
FROM products
WHERE category = 'Electronics'
ORDER BY product_id;
```

### CASE

```sql Price bands
SELECT product_name,
       unit_price,
       CASE
         WHEN unit_price >= 20000 THEN 'Premium'
         WHEN unit_price >= 5000 THEN 'Mid'
         ELSE 'Budget'
       END AS price_band
FROM products
ORDER BY unit_price DESC
LIMIT 10;
```

`CASE` returns the first matching branch, so order the conditions from most to least specific. Without `ELSE`, unmatched rows get NULL. Lessons: [string functions](../course/03-functions/01-string-functions.html), [dates](../course/03-functions/03-date-functions.html), [CASE](../course/03-functions/05-case-expressions.html).

## Aggregation

| Function | Counts NULLs? |
|---|---|
| `COUNT(*)` | Yes, counts every row |
| `COUNT(col)` | No |
| `COUNT(DISTINCT col)` | No, counts unique values |
| `SUM`, `AVG`, `MIN`, `MAX` | No, ignore NULLs |

```sql Revenue and order counts by year
SELECT strftime('%Y', o.order_date) AS order_year,
       COUNT(DISTINCT o.order_id) AS orders,
       ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount)), 2) AS revenue
FROM orders AS o
JOIN order_items AS oi ON oi.order_id = o.order_id
WHERE o.status <> 'Cancelled'
GROUP BY order_year
ORDER BY order_year;
```

Conditional aggregation builds several filtered totals in one pass:

```sql Cancellation rate by channel
SELECT channel,
       COUNT(*) AS orders,
       SUM(CASE WHEN status = 'Cancelled' THEN 1 ELSE 0 END) AS cancelled,
       ROUND(100.0 * SUM(CASE WHEN status = 'Cancelled' THEN 1 ELSE 0 END) / COUNT(*), 2) AS cancel_pct
FROM orders
GROUP BY channel
ORDER BY channel;
```

Every column in `SELECT` must be in `GROUP BY` or inside an aggregate. Filter rows with `WHERE`, groups with `HAVING`. Lessons: [GROUP BY](../course/04-aggregation/02-group-by.html), [conditional aggregation](../course/04-aggregation/04-conditional-aggregation.html).

## Joins

| Join | Keeps |
|---|---|
| `INNER JOIN` | Only matching pairs |
| `LEFT JOIN` | Every left row; NULLs where the right has no match |
| `RIGHT JOIN` | Every right row |
| `FULL OUTER JOIN` | Every row from both sides |
| `CROSS JOIN` | Every combination |
| Self join | A table joined to itself under two aliases |

```sql Customers who never ordered (anti join)
SELECT c.customer_id, c.first_name, c.last_name
FROM customers AS c
LEFT JOIN orders AS o ON o.customer_id = c.customer_id
WHERE o.order_id IS NULL
ORDER BY c.customer_id
LIMIT 10;
```

```sql Employees and their managers (self join)
SELECT e.first_name || ' ' || e.last_name AS employee,
       m.first_name || ' ' || m.last_name AS manager
FROM employees AS e
LEFT JOIN employees AS m ON m.employee_id = e.manager_id
ORDER BY e.employee_id
LIMIT 10;
```

> [!mistake] Filtering the right table in WHERE
> `LEFT JOIN orders o ... WHERE o.status = 'Delivered'` drops customers with no orders, turning the join into an inner join. Put the condition in `ON` to keep them.

Before summing after a join, check the grain: joining `orders` to `order_items` repeats each order once per line. Lessons: [outer joins](../course/05-joins/02-outer-joins.html), [join pitfalls](../course/05-joins/07-join-pitfalls.html).

## Subqueries and CTEs

| Form | Returns | Example use |
|---|---|---|
| Scalar subquery | One value | Compare to an overall average |
| `IN (subquery)` | A list | Customers who bought a category |
| `EXISTS (subquery)` | True or false | Semi and anti joins |
| Derived table | A table in `FROM` | Aggregate, then join |
| CTE (`WITH`) | A named step | Multi-step logic |
| Recursive CTE | Rows built in a loop | Hierarchies, date series |

```sql Products above their category average (correlated)
SELECT p.product_name, p.category, p.unit_price
FROM products AS p
WHERE p.unit_price > (SELECT AVG(p2.unit_price)
                      FROM products AS p2
                      WHERE p2.category = p.category)
ORDER BY p.category, p.unit_price DESC
LIMIT 10;
```

```sql CTE: aggregate first, then filter
WITH customer_revenue AS (
  SELECT o.customer_id,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders AS o
  JOIN order_items AS oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
  GROUP BY o.customer_id
)
SELECT customer_id, ROUND(revenue, 2) AS revenue
FROM customer_revenue
ORDER BY revenue DESC
LIMIT 5;
```

```sql Recursive CTE: every month of 2025
WITH RECURSIVE months(month_start) AS (
  SELECT '2025-01-01'
  UNION ALL
  SELECT date(month_start, '+1 month') FROM months WHERE month_start < '2025-12-01'
)
SELECT month_start FROM months;
```

Lessons: [correlated subqueries](../course/06-subqueries-ctes/03-correlated-subqueries.html), [CTEs](../course/06-subqueries-ctes/04-ctes.html), [recursive CTEs](../course/06-subqueries-ctes/05-recursive-ctes.html).

## Set operations

| Operator | Result |
|---|---|
| `UNION` | Rows from both queries, duplicates removed |
| `UNION ALL` | Rows from both queries, duplicates kept (faster) |
| `INTERSECT` | Rows in both |
| `EXCEPT` | Rows in the first but not the second (Oracle: `MINUS`) |

Both queries need the same number of columns with compatible types; columns match by position and take their names from the first query.

```sql Cities with both customers and stores
SELECT city FROM customers
INTERSECT
SELECT city FROM stores
ORDER BY city;
```

Lessons: [UNION](../course/07-set-operations/01-union.html), [INTERSECT and EXCEPT](../course/07-set-operations/02-intersect-except.html).

## Window functions

`function(...) OVER (PARTITION BY ... ORDER BY ... frame)` computes a value per row without collapsing rows.

| Function | Use |
|---|---|
| `ROW_NUMBER()` | 1, 2, 3 with no ties (top N, dedup) |
| `RANK()` | Ties share a rank, gaps after: 1, 2, 2, 4 |
| `DENSE_RANK()` | Ties share a rank, no gaps: 1, 2, 2, 3 |
| `NTILE(n)` | Bucket number 1 to n |
| `LAG(x, k)`, `LEAD(x, k)` | Value k rows before or after |
| `SUM(x) OVER (ORDER BY ...)` | Running total |
| `AVG(x) OVER (... ROWS BETWEEN 6 PRECEDING AND CURRENT ROW)` | Moving average |
| `FIRST_VALUE(x)`, `LAST_VALUE(x)` | First or last value in the frame |
| `PERCENT_RANK()`, `CUME_DIST()` | Relative position, 0 to 1 |

```sql Monthly revenue with running total and month-over-month change
WITH monthly AS (
  SELECT strftime('%Y-%m', o.order_date) AS month,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders AS o
  JOIN order_items AS oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled' AND o.order_date >= '2025-01-01'
  GROUP BY month
)
SELECT month,
       ROUND(revenue, 2) AS revenue,
       ROUND(SUM(revenue) OVER (ORDER BY month ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW), 2) AS running_total,
       ROUND(100.0 * (revenue - LAG(revenue) OVER (ORDER BY month)) / LAG(revenue) OVER (ORDER BY month), 2) AS mom_pct
FROM monthly
ORDER BY month;
```

```sql Top 3 salaries per department
WITH ranked AS (
  SELECT d.department_name, e.first_name, e.last_name, e.salary,
         ROW_NUMBER() OVER (PARTITION BY e.department_id ORDER BY e.salary DESC, e.employee_id) AS rn
  FROM employees AS e
  JOIN departments AS d ON d.department_id = e.department_id
  WHERE e.termination_date IS NULL
)
SELECT department_name, first_name, last_name, salary
FROM ranked
WHERE rn <= 3
ORDER BY department_name, rn;
```

> [!note] The default frame
> With `ORDER BY` and no frame, the frame is `RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`, which includes tied rows. Write `ROWS BETWEEN ...` explicitly for running totals and moving averages.

Lessons: [OVER and PARTITION BY](../course/08-window-functions/01-over-and-partition.html), [ranking](../course/08-window-functions/02-ranking.html), [frames](../course/08-window-functions/03-running-totals-and-frames.html), [LAG and LEAD](../course/08-window-functions/04-lag-lead.html).

## DDL and DML

| Statement | Purpose |
|---|---|
| `CREATE TABLE t (...)` | Define a table, columns, types and constraints |
| `ALTER TABLE t ADD COLUMN c TYPE` | Add a column |
| `DROP TABLE t` | Delete a table and its data |
| `INSERT INTO t (cols) VALUES (...)` | Add rows |
| `UPDATE t SET c = v WHERE ...` | Change rows |
| `DELETE FROM t WHERE ...` | Remove rows |
| `INSERT ... ON CONFLICT (key) DO UPDATE SET ...` | Upsert (SQLite, PostgreSQL) |
| `CREATE VIEW v AS SELECT ...` | Save a query |
| `CREATE INDEX ix ON t (c)` | Speed up lookups on `c` |
| `BEGIN; ... COMMIT;` or `ROLLBACK;` | Group changes into a transaction |

```sql Create, insert, upsert and read back
CREATE TABLE price_list (
  product_id INTEGER PRIMARY KEY,
  list_price REAL NOT NULL CHECK (list_price > 0),
  updated_on TEXT NOT NULL DEFAULT '2025-01-01'
);

INSERT INTO price_list (product_id, list_price)
SELECT product_id, unit_price FROM products WHERE product_id <= 3;

INSERT INTO price_list (product_id, list_price, updated_on)
VALUES (1, 12999, '2025-06-01')
ON CONFLICT (product_id) DO UPDATE
  SET list_price = excluded.list_price,
      updated_on = excluded.updated_on;

SELECT * FROM price_list ORDER BY product_id;
```

Run the `WHERE` of an `UPDATE` or `DELETE` as a `SELECT` first, and wrap risky changes in a transaction. Lessons: [constraints](../course/12-ddl-dml/02-constraints.html), [INSERT, UPDATE, DELETE and UPSERT](../course/12-ddl-dml/03-insert-update-delete.html), [transactions](../course/12-ddl-dml/04-transactions.html).

## Performance tips

| Do | Instead of |
|---|---|
| Select the columns you need | `SELECT *` in production queries |
| Filter on the raw column: `order_date >= '2025-01-01'` | Wrapping it: `strftime('%Y', order_date) = '2025'` |
| Filter early, in `WHERE` or inside a CTE | Filtering after large joins |
| Aggregate each table to the join grain, then join | Joining detail tables and using `DISTINCT` to fix totals |
| `EXISTS` for "has at least one" | `JOIN` plus `DISTINCT` |
| `UNION ALL` when parts cannot overlap | `UNION`, which sorts to remove duplicates |
| Index columns used in joins and filters | Indexing every column |
| Read the plan with `EXPLAIN` | Guessing |

```sql See whether SQLite uses an index
EXPLAIN QUERY PLAN
SELECT order_id, order_date
FROM orders
WHERE order_id BETWEEN 100 AND 120;
```

`SEARCH` in the plan means an index or the primary key is used; `SCAN` means every row is read. Lessons: [EXPLAIN](../course/13-performance/02-explain.html), [index-friendly queries](../course/13-performance/03-sargable-queries.html).

## Analytics patterns

| Pattern | Core technique | Lesson |
|---|---|---|
| Top N per group | `ROW_NUMBER()` in a CTE, filter `rn <= N` | [Top N per group](../course/14-analytics-patterns/01-top-n-per-group.html) |
| Latest record per key | `ROW_NUMBER() ... ORDER BY date DESC`, keep 1 | [Latest record](../course/14-analytics-patterns/04-latest-record-dedup.html) |
| Gaps and islands | `date - ROW_NUMBER()` as a group key | [Gaps and islands](../course/14-analytics-patterns/02-gaps-and-islands.html) |
| Pivot | `SUM(CASE WHEN ... THEN x END)` per column | [Pivoting](../course/14-analytics-patterns/03-pivot-unpivot.html) |
| Share of total | `x / SUM(x) OVER ()` | [Share and growth](../course/14-analytics-patterns/05-share-and-growth.html) |
| Year-over-year | `LAG(x, 12)` on a complete month series, or a self join | [Period over period](../course/10-time-analysis/02-period-over-period.html) |
| Cohorts | First-order month per customer, then months since | [Cohorts](../course/10-time-analysis/03-cohorts.html) |
| Sessions | Flag gaps over 30 minutes, running sum of flags | [Sessionization](../course/10-time-analysis/06-sessionization.html) |
| Median | `ROW_NUMBER()` and `COUNT(*)`, average the middle rows | [Medians](../course/14-analytics-patterns/07-medians-and-percentiles.html) |

```sql Login streaks (gaps and islands)
WITH numbered AS (
  SELECT customer_id, login_date,
         julianday(login_date) - ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY login_date) AS grp
  FROM app_logins
)
SELECT customer_id,
       MIN(login_date) AS streak_start,
       MAX(login_date) AS streak_end,
       COUNT(*) AS days
FROM numbered
GROUP BY customer_id, grp
ORDER BY days DESC, customer_id, streak_start
LIMIT 10;
```

```sql Channel share of 2025 revenue
SELECT o.channel,
       ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount)), 2) AS revenue,
       ROUND(100.0 * SUM(oi.quantity * oi.unit_price * (1 - oi.discount))
             / SUM(SUM(oi.quantity * oi.unit_price * (1 - oi.discount))) OVER (), 2) AS share_pct
FROM orders AS o
JOIN order_items AS oi ON oi.order_id = o.order_id
WHERE o.status <> 'Cancelled'
  AND o.order_date >= '2025-01-01' AND o.order_date < '2026-01-01'
GROUP BY o.channel
ORDER BY revenue DESC;
```

```sql Median order value
WITH order_values AS (
  SELECT o.order_id,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS order_value
  FROM orders AS o
  JOIN order_items AS oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
  GROUP BY o.order_id
),
ranked AS (
  SELECT order_value,
         ROW_NUMBER() OVER (ORDER BY order_value, order_id) AS rn,
         COUNT(*) OVER () AS n
  FROM order_values
)
SELECT ROUND(AVG(order_value), 2) AS median_order_value
FROM ranked
WHERE rn IN ((n + 1) / 2, (n + 2) / 2);
```

The `WHERE` picks the middle row when `n` is odd and the two middle rows when it is even, relying on integer division.

## Dialect translation table

The same task in the four databases you are most likely to meet. SQLite is what this course runs; the other columns follow the current official documentation ([PostgreSQL](https://www.postgresql.org/docs/current/functions.html), [SQL Server](https://learn.microsoft.com/en-us/sql/t-sql/functions/functions), [MySQL 8.4](https://dev.mysql.com/doc/refman/8.4/en/functions.html), [SQLite](https://www.sqlite.org/lang_corefunc.html)).

| Task | SQLite | PostgreSQL | SQL Server | MySQL |
|---|---|---|---|---|
| First 10 rows | `LIMIT 10` | `LIMIT 10` or `FETCH FIRST 10 ROWS ONLY` | `SELECT TOP (10) ...` | `LIMIT 10` |
| Skip 20, take 10 | `LIMIT 10 OFFSET 20` | `LIMIT 10 OFFSET 20` | `ORDER BY ... OFFSET 20 ROWS FETCH NEXT 10 ROWS ONLY` | `LIMIT 10 OFFSET 20` or `LIMIT 20, 10` |
| Concatenate | `a || b`, `concat(a, b)` | `a || b`, `concat(a, b)` | `a + b`, `CONCAT(a, b)`, `a || b` (2025+) | `CONCAT(a, b)` |
| NULL in concatenation | `||` gives NULL; `concat` skips NULLs | `||` gives NULL; `concat` skips NULLs | `CONCAT` treats NULL as empty; `||` gives NULL | `CONCAT` gives NULL; `CONCAT_WS` skips NULLs |
| Add 7 days | `date(d, '+7 days')` | `d + INTERVAL '7 days'` | `DATEADD(day, 7, d)` | `DATE_ADD(d, INTERVAL 7 DAY)` |
| Days between | `julianday(b) - julianday(a)` | `b::date - a::date` | `DATEDIFF(day, a, b)` | `DATEDIFF(b, a)` |
| Current date | `date('now')` (UTC) | `CURRENT_DATE` | `CAST(GETDATE() AS date)`, `CURRENT_DATE` (2025+) | `CURDATE()` |
| Truncate to month | `date(d, 'start of month')` | `date_trunc('month', d)` | `DATETRUNC(month, d)` (2022+) | `DATE_FORMAT(d, '%Y-%m-01')` |
| Convert type | `CAST(x AS REAL)` | `CAST(x AS numeric)` or `x::numeric` | `CAST(x AS decimal(12,2))`, `TRY_CAST(...)` | `CAST(x AS DECIMAL(12,2))`, `CAST(x AS SIGNED)` |
| Replace NULL | `COALESCE(x, 0)`, `IFNULL(x, 0)` | `COALESCE(x, 0)` | `COALESCE(x, 0)`, `ISNULL(x, 0)` | `COALESCE(x, 0)`, `IFNULL(x, 0)` |
| Join values in a group | `string_agg(x, ', ')`, `group_concat(x, ', ')` | `string_agg(x, ', ' ORDER BY x)` | `STRING_AGG(x, ', ') WITHIN GROUP (ORDER BY x)` | `GROUP_CONCAT(x ORDER BY x SEPARATOR ', ')` |
| Boolean | No type; `TRUE` and `FALSE` are 1 and 0 | `boolean` (`true`, `false`) | `bit` (1, 0) | `BOOLEAN` = `TINYINT(1)` |
| Auto-increment key | `id INTEGER PRIMARY KEY` | `id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY` | `id int IDENTITY(1,1) PRIMARY KEY` | `id INT AUTO_INCREMENT PRIMARY KEY` |
| Upsert | `INSERT ... ON CONFLICT (id) DO UPDATE SET c = excluded.c` | `INSERT ... ON CONFLICT (id) DO UPDATE SET c = EXCLUDED.c` | `MERGE t USING src ON ... WHEN MATCHED THEN UPDATE ... WHEN NOT MATCHED THEN INSERT ...;` | `INSERT ... VALUES (...) AS new ON DUPLICATE KEY UPDATE c = new.c` |

Notes on the table:

- SQL Server's `DATEDIFF` counts date boundaries crossed, so `DATEDIFF(year, '2024-12-31', '2025-01-01')` is 1.
- PostgreSQL `date_trunc` returns a timestamp; cast it with `::date` for a date. MySQL `DATE_FORMAT` returns text.
- MySQL's `CAST` cannot target `INT` or `VARCHAR`; use `SIGNED`, `UNSIGNED`, `DECIMAL` or `CHAR`.
- In MySQL, `||` means logical OR unless the `PIPES_AS_CONCAT` SQL mode is on. The `AS new` row alias needs MySQL 8.0.19 or later; the older `VALUES(c)` form is deprecated.
- SQLite added `concat` and `string_agg` in version 3.44. `CURRENT_DATE` also works in SQLite and returns the UTC date.
- `SELECT TOP` and `OFFSET ... FETCH` in SQL Server need an `ORDER BY` to return a defined set of rows; `OFFSET` requires it.
