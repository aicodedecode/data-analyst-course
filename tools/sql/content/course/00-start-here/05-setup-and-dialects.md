---
title: Set up a real database and know your dialect
minutes: 45
job: On day one of an analyst job you get access to a database and a SQL client, and you need to know which dialect it speaks before you copy any query from the internet.
objectives:
  - Load the Brightcart CSV files into SQLite or PostgreSQL on your own computer
  - Check that an import worked by counting rows and spotting empty strings that should be NULL
  - Name the main SQL dialects and the most common syntax differences between them
review: Standard SQL is shared by every database, but each dialect differs in details like row limits, string concatenation and date functions; this site runs SQLite.
---

Everything in this course runs in your browser, so you never have to install anything. But at work you will use a
real database server and a desktop SQL client, and a portfolio project is more convincing when it runs on PostgreSQL.
This lesson shows you how to load the Brightcart data on your own computer, and how the SQL dialects you will meet at
work differ from the SQLite this site runs.

## What runs on this site

The editor on every page runs **SQLite**, a small, fast database engine compiled to run inside your browser. You can
ask it which version it is:

```sql Which engine am I using?
SELECT sqlite_version() AS sqlite_version;
```

SQLite follows standard SQL closely, so almost everything you learn here works unchanged in PostgreSQL, SQL Server
and MySQL. Where a dialect differs, lessons show the alternative in a labeled block like the ones below.

Every database also keeps a catalog of its own tables. In SQLite it is a table called `sqlite_master`:

```sql List the tables in the database
SELECT name
FROM sqlite_master
WHERE type = 'table'
ORDER BY name;
```

PostgreSQL, SQL Server, MySQL and Snowflake expose the same information through the standard `information_schema`
views, for example `SELECT table_name FROM information_schema.tables;`.

## The data files

Every Brightcart table is available as a CSV file with a header row. Download the ones you need:

| Sales | People | Digital | Finance and raw |
|---|---|---|---|
| [customers.csv](../../data/customers.csv) | [departments.csv](../../data/departments.csv) | [web_events.csv](../../data/web_events.csv) | [gl_accounts.csv](../../data/gl_accounts.csv) |
| [orders.csv](../../data/orders.csv) | [employees.csv](../../data/employees.csv) | [app_logins.csv](../../data/app_logins.csv) | [gl_transactions.csv](../../data/gl_transactions.csv) |
| [order_items.csv](../../data/order_items.csv) | [salary_history.csv](../../data/salary_history.csv) | [subscriptions.csv](../../data/subscriptions.csv) | [budgets.csv](../../data/budgets.csv) |
| [products.csv](../../data/products.csv) | | | [raw_leads.csv](../../data/raw_leads.csv) |
| [stores.csv](../../data/stores.csv) | | | |
| [returns.csv](../../data/returns.csv) | | | |

In these files an empty value (for example a customer with no email) is an empty field between two commas.

## Option A: SQLite with a desktop client (easiest)

SQLite needs no server: a whole database is one file on your disk. Pick one client:

- **DB Browser for SQLite** ([sqlitebrowser.org](https://sqlitebrowser.org/)): free, simple, made only for SQLite.
- **DBeaver Community** ([dbeaver.io](https://dbeaver.io/)): free, works with SQLite, PostgreSQL, SQL Server, MySQL
  and more, so it is worth learning if you will use several databases.

In DB Browser, choose **New Database**, save it as `brightcart.db`, then for each file use
**File > Import > Table from CSV file**, tick **Column names in first line**, and keep the file name as the table name.
If the table does not exist yet, the importer creates it and may store numbers as text; running the `CREATE TABLE`
statements from the course's schema first, then importing into those tables, keeps the right types.
In DBeaver, create a new SQLite connection to a new file, then right-click the connection and choose **Import Data**.

If you prefer the command line, the `sqlite3` program from [sqlite.org](https://sqlite.org/download.html) does the
same. Create each table first (copy the `CREATE TABLE` statements from the course's schema), then import, skipping the
header row:

```bash
sqlite3 brightcart.db
# then, at the sqlite> prompt, after running the CREATE TABLE statements:
.import --csv --skip 1 data/customers.csv customers
.import --csv --skip 1 data/orders.csv orders
SELECT COUNT(*) FROM customers;   -- expect 600
```

> [!mistake] Empty strings that should be NULL
> SQLite's importers store an empty CSV field as an empty string `''`, not as `NULL` (missing). Then
> `WHERE email IS NULL` finds nothing, and counts of "customers without an email" come out as zero. After importing,
> convert empty strings back with `NULLIF`, as in the example below, for every column that can be empty.

You can see the difference, and the fix, right here. This block builds a tiny table the way a careless import would:

```sql Empty string versus NULL after an import
CREATE TEMP TABLE imported_customers (customer_id INTEGER, email TEXT);  -- TEMP: a scratch table that disappears when the connection closes
INSERT INTO imported_customers VALUES (1, 'a@example.com'), (2, ''), (3, '');

UPDATE imported_customers
SET email = NULLIF(email, '');   -- '' becomes NULL, real emails stay

SELECT customer_id, email, email IS NULL AS is_missing
FROM imported_customers;
```

Customers 2 and 3 now have a real `NULL` email, so `IS NULL` works as expected. You will meet `NULLIF` properly in
module 3.

## Option B: PostgreSQL (best for a portfolio)

PostgreSQL is free, open source and widely used by analytics teams. Install it from
[postgresql.org/download](https://www.postgresql.org/download/); the installer includes **psql** (command line) and
usually **pgAdmin** (a graphical client). DBeaver also connects to it.

PostgreSQL has real date and time types, so declare them when you create the tables:

```postgres
CREATE TABLE customers (
  customer_id INTEGER PRIMARY KEY,
  first_name  TEXT NOT NULL,
  last_name   TEXT NOT NULL,
  email       TEXT,
  phone       TEXT,
  city        TEXT NOT NULL,
  state       TEXT,
  country     TEXT NOT NULL,
  signup_date DATE NOT NULL,
  segment     TEXT NOT NULL,
  referred_by INTEGER REFERENCES customers (customer_id)
);

CREATE TABLE orders (
  order_id      INTEGER PRIMARY KEY,
  customer_id   INTEGER NOT NULL REFERENCES customers (customer_id),
  order_date    TIMESTAMP NOT NULL,
  ship_date     DATE,
  status        TEXT NOT NULL,
  channel       TEXT NOT NULL,
  store_id      INTEGER,          -- add REFERENCES stores (store_id) once stores exists
  region        TEXT NOT NULL,
  discount_code TEXT
);
```

Use `NUMERIC(12, 2)` for money columns such as `unit_price` and `amount`. Then load each file from psql with
`\copy`, which reads the file from your computer:

```bash
psql -d brightcart
# at the brightcart=# prompt:
\copy customers FROM 'data/customers.csv' WITH (FORMAT csv, HEADER true)
\copy orders FROM 'data/orders.csv' WITH (FORMAT csv, HEADER true)
```

In CSV format PostgreSQL reads an unquoted empty field as `NULL`, so the empty-string problem does not arise.
Because foreign keys are enforced, load parent tables before the tables that point to them: `departments`, then
`employees`, `stores`, `customers` and `products`, then `orders`, `order_items` and `returns`, and the rest after.

> [!tip] Check every import
> After loading, run `SELECT COUNT(*)` on each table and compare with the row counts in the previous lesson. Then
> count `NULL`s in a column you know has gaps, such as `customers.email` (26 of 600 are missing). A mismatch means
> the import went wrong.

## SQL dialects at a glance

SQL is an ISO standard, and the core you will spend most of your time on (`SELECT`, `WHERE`, `GROUP BY`, joins,
window functions) is the same everywhere. Each product, or **dialect**, adds its own functions and differs in a
few common places:

| Feature | PostgreSQL | SQL Server (T-SQL) | MySQL | SQLite (this site) | BigQuery | Snowflake |
|---|---|---|---|---|---|---|
| Typical use | Product and analytics databases | Corporate, Microsoft stack, Power BI | Web applications | Embedded apps, local files | Google Cloud data warehouse | Cloud data warehouse |
| First N rows | `LIMIT n` or `FETCH FIRST n ROWS ONLY` | `TOP (n)` or `OFFSET ... FETCH` | `LIMIT n` | `LIMIT n` | `LIMIT n` | `LIMIT n`, `TOP n` or `FETCH` |
| Join text | double pipe | `+` or `CONCAT(a, b)` | `CONCAT(a, b)` | double pipe | double pipe or `CONCAT` | double pipe or `CONCAT` |
| Quote a column name | `"order date"` | `[order date]` or `"order date"` | `` `order date` `` | `"order date"` | `` `order date` `` | `"order date"` |
| Today's date | `CURRENT_DATE` | `CAST(GETDATE() AS date)` | `CURDATE()` | `date('now')` (UTC) | `CURRENT_DATE()` | `CURRENT_DATE()` |
| Date types | `DATE`, `TIMESTAMP` | `date`, `datetime2` | `DATE`, `DATETIME` | stored as `TEXT` here | `DATE`, `DATETIME`, `TIMESTAMP` | `DATE`, `TIMESTAMP_NTZ` |
| Free way to try it | Open source | Developer and Express editions | Community Server | Built in everywhere | Free sandbox | 30-day trial |

"Double pipe" is the standard concatenation operator, written `first_name || ' ' || last_name`. In MySQL `||` means
logical OR unless the server is configured otherwise, so use `CONCAT()` there.

Here is the same request, "the five most expensive products", in four dialects. In SQLite:

```sql Five most expensive products (SQLite)
SELECT product_name, unit_price
FROM products
ORDER BY unit_price DESC
LIMIT 5;
```

```postgres
SELECT product_name, unit_price
FROM products
ORDER BY unit_price DESC
LIMIT 5;
```

```tsql
SELECT TOP (5) product_name, unit_price
FROM products
ORDER BY unit_price DESC;
```

```mysql
SELECT product_name, unit_price
FROM products
ORDER BY unit_price DESC
LIMIT 5;
```

In BigQuery a table is named `project.dataset.table`; `my_project` below stands for your own project ID.

```bigquery
SELECT product_name, unit_price
FROM `my_project.brightcart.products`
ORDER BY unit_price DESC
LIMIT 5;
```

> [!dialect] Things that surprise people moving between dialects
> - **Text comparison:** `LIKE` is case-insensitive for English letters in SQLite and, with default settings, in
>   SQL Server and MySQL, but case-sensitive in PostgreSQL.
> - **Division:** `7 / 2` is `3` in SQLite, PostgreSQL and SQL Server (integer division) but `3.5000` in MySQL.
> - **Unquoted names:** PostgreSQL folds them to lowercase, Snowflake and Oracle to uppercase. Use lowercase names
>   with underscores and you will rarely notice.
> - **Dates:** SQLite stores dates as text and uses `strftime()` and `date()`; the others have date types and
>   functions such as `DATE_TRUNC` (PostgreSQL, Snowflake, BigQuery) or `DATEADD` (SQL Server, Snowflake).

When you start a job, find out the dialect first, and when you search for help online, include its name:
"PostgreSQL first day of month", not just "SQL first day of month".

## Practice

```exercise
title: Ask the engine its version
ordered: false
Return one row with one column: the SQLite version this site runs, using the function `sqlite_version()`.
--- hint
A `SELECT` does not need a table: `SELECT some_function();` is a complete query.
--- solution
SELECT sqlite_version();
--- explain
Functions such as `sqlite_version()` are dialect-specific. In PostgreSQL the equivalent is `SELECT version();`,
and in SQL Server it is `SELECT @@VERSION;`.
```

```exercise
title: Verify an import
ordered: false
You have just loaded `order_items` into a new database and want to compare its size with the source. Return one row
with one column: the number of rows in `order_items`.
--- hint
`COUNT(*)` counts rows. Look back at the "How big is each table?" query in the previous lesson.
--- starter
SELECT COUNT(*) AS row_count
FROM orders;
--- solution
SELECT COUNT(*) AS row_count
FROM order_items;
--- explain
Counting rows after every import is the quickest check that nothing was lost or duplicated. `order_items` should
have 5,167 rows.
```

## Check your understanding

```check
You imported `customers.csv` into SQLite with DB Browser, and `SELECT COUNT(*) FROM customers WHERE email IS NULL`
returns 0, although some customers have no email. What is the most likely cause?
- [ ] SQLite does not support NULL
- [x] The importer stored the missing emails as empty strings `''` instead of NULL
- [ ] The CSV file has no header row
- [ ] `IS NULL` only works in PostgreSQL
> SQLite's importers turn empty CSV fields into empty strings. Convert them with `UPDATE customers SET email = NULLIF(email, '')`.
```

```check
Which query returns the five most expensive products in SQL Server?
- [ ] `SELECT product_name FROM products ORDER BY unit_price DESC LIMIT 5;`
- [x] `SELECT TOP (5) product_name FROM products ORDER BY unit_price DESC;`
- [ ] `SELECT product_name FROM products ORDER BY unit_price DESC FETCH 5;`
- [ ] `SELECT FIRST 5 product_name FROM products ORDER BY unit_price DESC;`
> SQL Server does not support `LIMIT`. It uses `TOP (n)` after `SELECT`, or `OFFSET 0 ROWS FETCH NEXT 5 ROWS ONLY`
> after an `ORDER BY`.
```

```check
In SQLite and PostgreSQL, what does `SELECT 7 / 2;` return?
- [ ] 3.5
- [x] 3
- [ ] 4
- [ ] An error
> Both values are integers, so the division is integer division and the fraction is dropped. MySQL returns 3.5000.
> Write `7.0 / 2` or `CAST(7 AS REAL) / 2` to keep the decimals.
```

## Key takeaways

- This site runs SQLite in the browser; nothing to install, and every run starts from fresh data.
- To practice locally, load the CSVs into SQLite (DB Browser or DBeaver) or PostgreSQL (psql `\copy`).
- After any import, count rows and check that missing values are `NULL`, not empty strings.
- The core of SQL is shared; dialects differ in row limits, text concatenation, quoting, dates and division.
