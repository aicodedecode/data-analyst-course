---
title: SQL and Python (pandas)
minutes: 40
job: Analysts pull data from a database into pandas for statistics, charts and automation every week; doing the filtering and aggregation in SQL first, with parameterized queries, keeps that code fast and safe.
objectives:
  - Run SQL from Python with sqlite3 and pandas.read_sql, and with SQLAlchemy for PostgreSQL
  - Pass values with query parameters instead of string formatting, and explain SQL injection
  - Decide which work belongs in SQL and which in pandas
review: Let SQL filter and aggregate, let pandas analyze and visualize, and always pass values as query parameters, never by pasting them into the SQL string.
---

Every Monday you copy a query result into Excel, add a pivot, make a chart and email it. Python can do all of
that on a schedule. The pattern is always the same: connect to the database, send a SQL query, receive a pandas
DataFrame, analyze it. This lesson shows the connection code, the one security rule that matters most, and how
to split the work between SQL and pandas.

## From SQLite to a DataFrame

Python's standard library includes the `sqlite3` module, so the Brightcart database file can be queried with no
installation beyond pandas. `pandas.read_sql_query` runs a query and returns a DataFrame.

```python
import sqlite3
import pandas as pd

con = sqlite3.connect("course.sqlite")

sql = """
SELECT strftime('%Y-%m', o.order_date) AS month,
       o.channel,
       ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount)), 2) AS revenue
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.status <> 'Cancelled'
  AND o.order_date >= '2025-01-01' AND o.order_date < '2026-01-01'
GROUP BY month, o.channel
ORDER BY month, o.channel
"""

monthly = pd.read_sql_query(sql, con)
print(monthly.head())
print(monthly.dtypes)   # month is object (text): SQLite returns dates as strings

# Reshape for a chart: one column per channel
wide = monthly.pivot(index="month", columns="channel", values="revenue")
wide.plot(title="2025 revenue by channel")
con.close()
```

The SQL part is the same query you would run in the editor. Run it here first to see exactly what the
DataFrame will contain: one row per month and channel.

```sql The query behind the DataFrame
SELECT strftime('%Y-%m', o.order_date) AS month,
       o.channel,
       ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount)), 2) AS revenue
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.status <> 'Cancelled'
  AND o.order_date >= '2025-01-01' AND o.order_date < '2026-01-01'
GROUP BY month, o.channel
ORDER BY month, o.channel
LIMIT 12;
```

SQLite has no date type, so dates arrive as text. Convert them with `parse_dates=["month"]` in `read_sql_query`
or `pd.to_datetime(...)` afterwards. PostgreSQL and SQL Server drivers return real date and timestamp objects.

## SQLAlchemy for server databases

For PostgreSQL, SQL Server, MySQL and warehouses, the usual approach is a SQLAlchemy **engine**, which pandas
accepts in place of a connection. The URL names the dialect and driver; credentials come from environment
variables, never from the script.

```python
import os
import pandas as pd
from sqlalchemy import create_engine, text

engine = create_engine(
    f"postgresql+psycopg://{os.environ['PGUSER']}:{os.environ['PGPASSWORD']}"
    f"@{os.environ['PGHOST']}:5432/brightcart"
)
# SQL Server: "mssql+pyodbc://@server/db?driver=ODBC+Driver+18+for+SQL+Server&trusted_connection=yes"
# MySQL:      "mysql+pymysql://user:password@host:3306/db"

query = text("""
    SELECT region, COUNT(*) AS orders
    FROM orders
    WHERE order_date >= :start AND order_date < :end
    GROUP BY region
""")

with engine.connect() as conn:
    by_region = pd.read_sql(query, conn, params={"start": "2025-10-01", "end": "2025-11-01"})
```

`text()` lets you write SQL with named placeholders (`:start`, `:end`) that work the same on every database
SQLAlchemy supports.

## Parameters, not string formatting

A script often needs a value from outside: a date, a region, a customer id typed by a user. The tempting way is
to paste it into the SQL string with an f-string. Do not:

```python
region = input("Region: ")
sql = f"SELECT * FROM orders WHERE region = '{region}'"   # never do this
```

If someone types `x' OR '1'='1`, the database receives a different query. You can run exactly what it would
receive:

```sql What the f-string produces for a malicious input
SELECT order_id, region, status
FROM orders
WHERE region = 'x' OR '1'='1'
LIMIT 10;
```

The `OR '1'='1'` is always true, so every order comes back instead of none. This is **SQL injection**. With
input like `x'; DROP TABLE orders; --` against a driver that allows several statements, it can destroy data.
Even without an attacker, string formatting breaks on names like `D'Souza` and on dates in the wrong format.

The fix is a **parameterized query**: the SQL contains a placeholder, and the value is sent separately. The
database treats it purely as a value, never as SQL.

```python
# sqlite3: ? placeholders (or :name with a dict)
orders = pd.read_sql_query(
    "SELECT order_id, region, status FROM orders WHERE region = ? AND order_date >= ?",
    con,
    params=("South", "2025-10-01"),
)

# A list of values for IN: one placeholder per value
regions = ["North", "East"]
placeholders = ", ".join("?" for _ in regions)          # "?, ?"
sql = f"SELECT region, COUNT(*) AS orders FROM orders WHERE region IN ({placeholders}) GROUP BY region"
counts = pd.read_sql_query(sql, con, params=regions)
```

Building the placeholder list with an f-string is safe, because only `?` characters are inserted; the values
still travel as parameters.

> [!dialect] Placeholder styles by driver
> `sqlite3` uses `?` or `:name`; `psycopg` (PostgreSQL) uses `%s` or `%(name)s`; `pyodbc` (SQL Server) uses `?`;
> SQLAlchemy `text()` uses `:name` for all of them. Placeholders stand for **values** only: table and column names
> cannot be parameters, so if those come from users, check them against an allowed list.

> [!mistake] Building SQL with f-strings or +
> It works in testing and fails on the first apostrophe, or the first attacker. Every value that comes from a
> user, a file or another system goes in `params=`. The same rule applies in every language: prepared statements
> in Java and C#, parameterized queries in R's DBI, query parameters in BI tools.

## Which work belongs where

Moving data is the slow part. A database can aggregate 50 million order lines in seconds and send back 60 rows;
pulling 50 million rows into pandas first takes minutes and gigabytes of memory.

| Do it in SQL | Do it in pandas (or Python) |
|---|---|
| filtering rows and choosing columns | statistics: regressions, tests, distributions |
| joins between tables in the same database | charts and notebooks |
| aggregation to the grain you need | machine learning, forecasting |
| window functions: ranks, running totals | reshaping for presentation, complex string or row-by-row logic |
| deduplication and data-quality checks shared with others | combining a query result with a CSV, an API or a spreadsheet |

A good rule: let SQL return the smallest result that still answers the question, at the grain your analysis
needs. If you need the top 3 products per category, rank them in SQL rather than downloading every order line:

```sql Top 3 products per category, ranked in the database
WITH product_revenue AS (
  SELECT p.category,
         p.product_name,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM order_items oi
  JOIN orders o   ON o.order_id = oi.order_id
  JOIN products p ON p.product_id = oi.product_id
  WHERE o.status <> 'Cancelled'
  GROUP BY p.category, p.product_name
),
ranked AS (
  SELECT category, product_name, revenue,
         ROW_NUMBER() OVER (PARTITION BY category ORDER BY revenue DESC) AS rnk
  FROM product_revenue
)
SELECT category, product_name, ROUND(revenue, 2) AS revenue, rnk
FROM ranked
WHERE rnk <= 3
ORDER BY category, rnk;
```

Fifteen rows reach Python instead of 5,167. Pandas can do the same with `groupby` and `nlargest`, and for data
that already sits in a DataFrame that is fine; the point is not to download detail just to throw most of it away.

## Writing results back

`DataFrame.to_sql` writes a DataFrame to a table, for example a forecast that a dashboard reads.

```python
forecast.to_sql("revenue_forecast", engine, schema="analytics",
                if_exists="replace",   # or "append"; "fail" is the default
                index=False, chunksize=10_000)
```

`if_exists="replace"` drops and recreates the table with types pandas guesses, losing keys and constraints. For a
table others depend on, create it once with proper DDL and use `"append"`, or delete the period being reloaded
first inside a transaction.

> [!tip] Notebooks are for exploring, scripts are for schedules
> Keep the SQL in `.sql` files or clearly named strings, not scattered across notebook cells, so the same query
> can be reviewed, versioned and reused by the next lesson's practices.

## Practice

```exercise
title: The query for a weekly report
ordered: true
A Python report needs **2025 revenue by region and channel**, excluding cancelled orders. Write the query it will
send: return `region`, `channel` and `revenue` (line revenue rounded to 2 decimals), one row per region and
channel, ordered by `region`, then `channel`.
--- hint
Join `orders` to `order_items`, filter status and a half-open 2025 range, and `GROUP BY o.region, o.channel`.
--- solution
SELECT o.region,
       o.channel,
       ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount)), 2) AS revenue
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.status <> 'Cancelled'
  AND o.order_date >= '2025-01-01'
  AND o.order_date <  '2026-01-01'
GROUP BY o.region, o.channel
ORDER BY o.region, o.channel;
--- explain
The database returns about 15 rows instead of thousands of order lines; pandas then only pivots and plots.
```

```exercise
title: Fill in the parameters
ordered: true
A Python function runs this parameterized query:
`SELECT p.product_name, SUM(oi.quantity) AS units FROM order_items oi JOIN orders o ON o.order_id = oi.order_id JOIN products p ON p.product_id = oi.product_id WHERE p.category = ? AND o.order_date >= ? AND o.order_date < ? AND o.status <> 'Cancelled' GROUP BY p.product_name`
with the parameters `('Home', '2025-10-01', '2026-01-01')`. Write the query with those values in place and
return `product_name` and `units`, one row per product, most units first, ties broken by `product_name`.
--- hint
Replace each `?` in order: the category, the start date, the end date. Add `ORDER BY units DESC, p.product_name`.
--- solution
SELECT p.product_name,
       SUM(oi.quantity) AS units
FROM order_items oi
JOIN orders o   ON o.order_id = oi.order_id
JOIN products p ON p.product_id = oi.product_id
WHERE p.category = 'Home'
  AND o.order_date >= '2025-10-01'
  AND o.order_date <  '2026-01-01'
  AND o.status <> 'Cancelled'
GROUP BY p.product_name
ORDER BY units DESC, p.product_name;
--- explain
Placeholders are filled in order. Testing the query with literal values in a SQL editor is a good way to check
it before wiring up the parameters; in the Python code the values stay in `params=`.
```

```exercise
title: Rank in SQL, not in pandas
ordered: true
Instead of downloading every subscription, return the **two most recent subscriptions per plan** (by
`start_date`, ties broken by `subscription_id` descending): `plan`, `subscription_id`, `customer_id` and
`start_date`, ordered by `plan`, then `start_date` descending, then `subscription_id` descending.
--- hint
`ROW_NUMBER() OVER (PARTITION BY plan ORDER BY start_date DESC, subscription_id DESC)` in a CTE, then keep
row numbers 1 and 2.
--- solution
WITH ranked AS (
  SELECT plan, subscription_id, customer_id, start_date,
         ROW_NUMBER() OVER (PARTITION BY plan
                            ORDER BY start_date DESC, subscription_id DESC) AS rn
  FROM subscriptions
)
SELECT plan, subscription_id, customer_id, start_date
FROM ranked
WHERE rn <= 2
ORDER BY plan, start_date DESC, subscription_id DESC;
--- explain
Six rows travel to Python instead of 302. The tie-breaker in the window makes the choice deterministic, which
matters when a report must give the same answer every run.
```

## Check your understanding

```check
Which line is safe against SQL injection when `city` comes from a web form?
- [ ] `pd.read_sql_query(f"SELECT * FROM customers WHERE city = '{city}'", con)`
- [ ] `pd.read_sql_query("SELECT * FROM customers WHERE city = '" + city + "'", con)`
- [x] `pd.read_sql_query("SELECT * FROM customers WHERE city = ?", con, params=(city,))`
- [ ] `pd.read_sql_query("SELECT * FROM customers WHERE city = '%s'" % city, con)`
> Only the parameterized version sends the value separately from the SQL. The other three build the SQL text from
> the input, so a quote in it changes the query.
```

```check
You need average revenue per customer segment from 40 million order lines in PostgreSQL, then a bar chart. What
is the best split?
- [ ] Load all 40 million lines into pandas, then groupby and plot
- [x] Aggregate by segment in SQL, load the few result rows, and plot in Python
- [ ] Export the table to CSV and open it in Excel
- [ ] Compute the averages row by row in a Python loop over a cursor
> Aggregating in the database moves a handful of rows instead of 40 million. Pandas and matplotlib are then used
> for what they do best: presentation.
```

```check
Why can a table name not be passed as a query parameter (for example `SELECT * FROM ?`)?
- [ ] It can; all drivers support it
- [x] Parameters stand for values only; identifiers must be fixed in the SQL, so validate them against an allowed list
- [ ] Because table names are case-sensitive
- [ ] Because SQLite has no tables
> The database plans the statement before values arrive, so the tables and columns must be known. If a user picks a
> table, map their choice to a known name in code rather than pasting their text.
```

## Key takeaways

- `sqlite3` or a SQLAlchemy engine plus `pandas.read_sql` turn a query into a DataFrame.
- Always pass values through `params=`; f-strings and concatenation invite SQL injection and break on quotes.
- Filter, join and aggregate in SQL; analyze, model and visualize in pandas.
- `to_sql` writes results back; prefer `append` into a properly defined table over `replace`.
