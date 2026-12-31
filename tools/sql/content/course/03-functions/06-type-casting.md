---
title: Data types and CAST
minutes: 35
job: Numbers stored as text sort wrongly and refuse to add up, and dates arrive as strings, so converting types deliberately is part of almost every data-cleaning and reporting task.
objectives:
  - Check a value's type with typeof() and explain SQLite's storage classes and type affinity
  - Convert values with CAST and predict the result, including for invalid input
  - Explain how SQLite's flexible typing differs from the strict types of PostgreSQL, SQL Server and MySQL
review: SQLite stores each value with its own type and CAST never fails (bad text becomes 0), while PostgreSQL and SQL Server reject invalid casts; check that text really is numeric before you CAST it.
---

Sales ops sends a question about the `raw_leads` export: "What are our ten biggest deals?" You sort by `deal_value`
descending and the first rows are values like `₹92,000`; among the plain numbers, 98000 ranks above a 456000 deal.
The column holds text, and text sorts character by character. Before you can compare, add or round values, they have to be the right type.
This lesson covers how SQLite thinks about types, how to convert with `CAST`, and why the same query can behave
differently in a stricter database.

## Five storage classes

Every value in SQLite belongs to one of five storage classes. `typeof()` tells you which:

| Storage class | Examples |
|---|---|
| `integer` | `42`, `-7`, `customer_id` |
| `real` | `3.5`, `unit_price` |
| `text` | `'Pune'`, `'2025-01-03 08:09:03'` |
| `blob` | raw bytes (rare in analytics) |
| `null` | NULL |

```sql What type is each value?
SELECT typeof(product_id)  AS id_type,
       typeof(unit_price)  AS price_type,
       typeof(launch_date) AS date_type,
       typeof(brand)       AS brand_type,
       typeof('42')        AS quoted_number,
       typeof(42)          AS bare_number
FROM products
WHERE product_id = 11;
```

Dates are `text`: SQLite has no date type, which is why [Dates and times](03-date-functions.html) works with ISO
strings. `brand` is `null` for the Screen Guard, and `'42'` in quotes is text even though it looks like a number.

## Type affinity: SQLite's flexible columns

In most databases a column's declared type is a rule: an `INTEGER` column holds only integers. In SQLite the
declared type is a **preference**, called type affinity. When you insert a value, SQLite converts it to the
column's preferred type if it can do so without losing information, and otherwise stores it as it is. One column
can therefore hold values of different types.

`raw_leads.deal_value` is declared `TEXT`, so everything in it is text, including values that look numeric:

```sql A column of numbers stored as text
SELECT lead_id,
       deal_value,
       typeof(deal_value) AS stored_as
FROM raw_leads
WHERE deal_value IS NOT NULL
LIMIT 10;
```

Affinity also affects comparisons. When one side is a column with numeric affinity and the other is text, SQLite
converts the text: `WHERE customer_id = '5'` finds customer 5. When neither side is a column (two literals, or the
output of a function such as `strftime`), nothing is converted, and text never equals a number:

```sql Text and numbers compared
SELECT '10' = 10     AS text_vs_number,
       '100' < '9'   AS text_order,
       100 < 9       AS number_order;
```

`'10' = 10` is false (0), and `'100' < '9'` is true (1) because text compares character by character and `'1'`
comes before `'9'`. That is exactly why the deal values sorted wrongly.

## CAST: convert explicitly

`CAST(expression AS type)` converts a value. The types you will use in SQLite are `INTEGER`, `REAL`, `TEXT` and
`NUMERIC`:

```sql CAST examples
SELECT CAST('42' AS INTEGER)       AS text_to_int,
       CAST('3.75' AS REAL)        AS text_to_real,
       CAST(42 AS TEXT) || ' units' AS int_to_text,
       CAST(7 AS REAL) / 2         AS real_division,
       CAST(2.9 AS INTEGER)        AS real_to_int,
       CAST(-2.9 AS INTEGER)       AS negative_to_int;
```

Two results to remember: `CAST(7 AS REAL) / 2` is 3.5, a way to avoid integer division (see
[Numbers, rounding and division](02-numeric-functions.html)), and `CAST(2.9 AS INTEGER)` is 2. Converting a decimal
to an integer **truncates** toward zero; it does not round.

Now sort the deals numerically. Only some values are plain digits, so filter those first (more on that below):

```sql Ten biggest deals, sorted as numbers
SELECT lead_id,
       deal_value,
       CAST(deal_value AS INTEGER) AS deal_amount
FROM raw_leads
WHERE deal_value GLOB '[0-9]*'
  AND deal_value NOT GLOB '*[^0-9]*'
ORDER BY deal_amount DESC, lead_id
LIMIT 10;
```

The top deal is now 456000. The two `GLOB` tests keep values that start with a digit and contain no character
other than digits, which excludes `''`, `'N/A'`, `'150k'` and `'₹203,000'`.

## CAST never fails in SQLite

SQLite's `CAST` does its best and never raises an error. Text that is not a number becomes 0, or the number at its
start:

```sql Lenient casts: silent wrong answers
SELECT CAST('150k' AS INTEGER)     AS from_150k,
       CAST('₹203,000' AS INTEGER) AS from_rupee_text,
       CAST('N/A' AS INTEGER)      AS from_na,
       CAST('' AS INTEGER)         AS from_empty,
       CAST(NULL AS INTEGER)       AS from_null;
```

`'150k'` becomes 150 (not 150000), `'₹203,000'` and `'N/A'` become 0, and only NULL stays NULL. If you summed
`CAST(deal_value AS INTEGER)` over the whole column, you would get a confident, wrong total.

> [!mistake] Casting dirty text and trusting the result
> In SQLite, `CAST(x AS INTEGER)` turns anything unparseable into 0 or a partial number, with no warning. Before
> casting, check that the text is clean (for example with `GLOB` as above), or clean it first with `REPLACE` and
> `TRIM`. You will build a full parser for values like `'₹25,000'` and `'25k'` in
> [Numbers stored as text](../09-data-cleaning/04-numbers-from-text.html).

> [!note] STRICT tables
> Since version 3.37, SQLite also supports `STRICT` tables (`CREATE TABLE t (...) STRICT`), which reject a value
> that does not match the column type, as other databases do. Brightcart's tables are ordinary, flexible tables.

## Strict types in other databases

PostgreSQL, SQL Server and MySQL check types when data is inserted, so a numeric column cannot hold `'N/A'`. Casts
are stricter too:

| Expression | SQLite | PostgreSQL | SQL Server | MySQL |
|---|---|---|---|---|
| `CAST('150k' AS ...integer...)` | 150 | error | error | 150 with a warning |
| `CAST(2.9 AS ...integer...)` | 2 (truncates) | 3 (rounds) | 2 (truncates) | 3 (rounds) |
| `'10' = 10` | false | true (the quoted literal is read as a number) | true (text converted) | true (text converted) |
| Safe cast that returns NULL on failure | none | none built in | `TRY_CAST` | none |

The integer type is written differently in each: `INTEGER` in SQLite and PostgreSQL, `INT` in SQL Server, and
`SIGNED` in MySQL's `CAST` (`CAST(x AS INTEGER)` is a syntax error in MySQL).

```postgres
SELECT CAST('42' AS INTEGER)            AS standard_syntax,
       '42'::integer                    AS postgres_shorthand,
       CAST(unit_price AS NUMERIC(10, 2)) AS price_exact
FROM products;

SELECT CAST(deal_value AS INTEGER) FROM raw_leads;
-- ERROR: invalid input syntax for type integer: "₹203,000"
```

```tsql
SELECT TRY_CAST(deal_value AS INT)        AS deal_amount,  -- NULL instead of an error
       CONVERT(VARCHAR(10), GETDATE(), 23) AS today_iso    -- style 23 = yyyy-mm-dd
FROM raw_leads;
```

```mysql
SELECT CAST(deal_value AS SIGNED)          AS deal_amount  -- '150k' gives 150, with a warning
FROM raw_leads;

SELECT CAST(unit_price AS DECIMAL(10, 2))  AS price_exact,
       CAST('2025-03-09' AS DATE)          AS a_real_date
FROM products;
```

> [!dialect] Common types by database
> Whole numbers: `INTEGER`/`BIGINT` (PostgreSQL), `INT`/`BIGINT` (SQL Server, MySQL). Exact decimals for money:
> `NUMERIC(p, s)` or `DECIMAL(p, s)` everywhere except SQLite, which stores decimals as binary floating point. Text:
> `TEXT` or `VARCHAR(n)` (PostgreSQL), `VARCHAR(n)`/`NVARCHAR(n)` (SQL Server), `VARCHAR(n)`/`TEXT` (MySQL). Dates:
> `DATE` and `TIMESTAMP` (PostgreSQL), `DATE` and `DATETIME2` (SQL Server), `DATE` and `DATETIME` (MySQL).
> Booleans: `BOOLEAN` (PostgreSQL), `BIT` (SQL Server), `TINYINT(1)` behind `BOOLEAN` (MySQL). Types in depth:
> [CREATE TABLE and data types](../12-ddl-dml/01-create-table.html).

## Practice

```exercise
title: Biggest clean deals
ordered: true
From `raw_leads`, consider only rows whose `deal_value` consists of **digits only** (at least one digit, nothing
else). Return `lead_id`, `deal_value` and `deal_amount` (the value converted to an integer) for the **10 largest
amounts**, largest first, breaking ties by `lead_id`.
--- hint
Filter with `deal_value GLOB '[0-9]*' AND deal_value NOT GLOB '*[^0-9]*'`, then sort by
`CAST(deal_value AS INTEGER)`, not by the text column.
--- starter
SELECT lead_id, deal_value, CAST(deal_value AS INTEGER) AS deal_amount
FROM raw_leads
WHERE deal_value GLOB '[0-9]*'
  AND deal_value NOT GLOB '*[^0-9]*'
ORDER BY deal_value DESC, lead_id
LIMIT 10;
--- solution
SELECT lead_id,
       deal_value,
       CAST(deal_value AS INTEGER) AS deal_amount
FROM raw_leads
WHERE deal_value GLOB '[0-9]*'
  AND deal_value NOT GLOB '*[^0-9]*'
ORDER BY deal_amount DESC, lead_id
LIMIT 10;
--- explain
The starter sorts the text, so `'98000'` beats `'456000'` because `'9'` comes after `'4'`. Sorting the converted
integer gives the real ranking.
```

```exercise
title: December sign-ups with numeric date parts
ordered: false
Return `customer_id`, `signup_date`, `signup_year` and `signup_month` for every customer who signed up in
**December** of any year. `signup_year` and `signup_month` must be **integers** (for example 2024 and 12).
--- hint
`strftime('%m', signup_date)` returns the text `'12'`. Wrap it in `CAST(... AS INTEGER)` both in the `SELECT` list
and in the filter (or compare the text with `'12'`).
--- starter
SELECT customer_id, signup_date,
       strftime('%Y', signup_date) AS signup_year,
       strftime('%m', signup_date) AS signup_month
FROM customers
WHERE strftime('%m', signup_date) = 12
--- solution
SELECT customer_id,
       signup_date,
       CAST(strftime('%Y', signup_date) AS INTEGER) AS signup_year,
       CAST(strftime('%m', signup_date) AS INTEGER) AS signup_month
FROM customers
WHERE CAST(strftime('%m', signup_date) AS INTEGER) = 12;
--- explain
The starter compares text with a number and returns nothing. Casting gives real integers that compare and sort
as numbers.
```

```exercise
title: Monthly salary in whole rupees
ordered: false
For every employee in department **9** (Data & Analytics), return `employee_id`, `salary` and `monthly_salary`:
the annual salary divided by 12, **truncated** to a whole number of rupees (drop the fraction, do not round).
--- hint
`CAST(... AS INTEGER)` truncates; `ROUND` would round 311916.67 up to 311917.
--- starter
SELECT employee_id, salary, ROUND(salary / 12) AS monthly_salary
FROM employees
WHERE department_id = 9
--- solution
SELECT employee_id,
       salary,
       CAST(salary / 12 AS INTEGER) AS monthly_salary
FROM employees
WHERE department_id = 9;
--- explain
`salary` is REAL, so `salary / 12` keeps its fraction, and `CAST` to `INTEGER` drops it. In PostgreSQL or MySQL the
same `CAST` would round instead; there you would use `TRUNC` or `FLOOR` (`TRUNCATE` in MySQL) to truncate.
```

## Check your understanding

```check
What does `SELECT CAST('25k' AS INTEGER)` return in SQLite?
- [ ] 25000
- [x] 25
- [ ] NULL
- [ ] An error
> SQLite reads the longest numeric prefix and ignores the rest, so `'25k'` becomes 25. It never raises an error,
> which is why you must validate text before casting it. PostgreSQL and SQL Server would raise an error here.
```

```check
`deal_value` is a TEXT column holding `'98000'`, `'456000'` and `'120000'`. In what order does
`ORDER BY deal_value DESC` return them?
- [ ] `'456000'`, `'120000'`, `'98000'`
- [x] `'98000'`, `'456000'`, `'120000'`
- [ ] `'120000'`, `'456000'`, `'98000'`
- [ ] The order is random
> Text sorts character by character: `'9'` > `'4'` > `'1'`. Sort by `CAST(deal_value AS INTEGER)` to get numeric order.
```

```check
`CAST(2.9 AS INTEGER)` returns 2 in SQLite. What does the same expression return in PostgreSQL?
- [ ] 2, because every database truncates
- [x] 3, because PostgreSQL rounds when converting to an integer
- [ ] 2.9, because PostgreSQL keeps the decimal
- [ ] An error, because PostgreSQL cannot convert decimals
> SQLite and SQL Server truncate toward zero; PostgreSQL and MySQL round. To truncate everywhere, use `FLOOR` for
> positive numbers or the dialect's truncation function before casting.
```

## Key takeaways

- `typeof()` shows a value's storage class: integer, real, text, blob or null. SQLite dates are text.
- SQLite columns have a type preference (affinity), not a rule; a TEXT column of numbers sorts as text.
- `CAST(x AS INTEGER | REAL | TEXT)` converts; decimal to integer truncates in SQLite.
- SQLite's `CAST` never fails: dirty text becomes 0 or a partial number. Validate first.
- PostgreSQL and SQL Server reject bad casts (SQL Server has `TRY_CAST`), MySQL warns, and integer type names differ.
