---
title: SELECT and FROM
minutes: 25
job: Every query you write at work, from a quick check to the SQL behind a dashboard, starts by choosing columns from a table.
objectives:
  - Write a query that returns chosen columns from one table
  - Explain when SELECT * is useful and when to avoid it
  - Read and fix the errors caused by a misspelled column or a misplaced comma
review: SELECT lists the columns you want, separated by commas, and FROM names the table they come from; name columns explicitly instead of using * in work you share.
---

The customer support team asks for a list of customers with their email and phone number. The `customers` table has
11 columns, but they need only a few. The most basic SQL statement, `SELECT ... FROM ...`, returns exactly the
columns you ask for from one table.

## The shape of a query

A query has two required parts for now:

- `SELECT` followed by the columns you want, separated by commas.
- `FROM` followed by the table that holds them.

```sql Contact details for support
SELECT first_name, last_name, email, phone
FROM customers
LIMIT 10;
```

The result has one row per customer and the four columns you listed, in the order you listed them. (`LIMIT 10`
shows only the first 10 rows; you will learn it in lesson 5 of this module.)

A query **reads** data. It never changes the table: run it a hundred times and `customers` stays the same.

## Choosing and ordering columns

You can list columns in any order, and the result follows your order, not the table's:

```sql Columns in the order you choose
SELECT city, segment, first_name
FROM customers
LIMIT 10;
```

You can even list the same column twice, which is occasionally useful when you will transform one copy later.

```sql The product catalog, key columns only
SELECT product_name, category, unit_price
FROM products;
```

This returns all 46 products, one row each, with three of the nine columns.

## SELECT * returns every column

`*` means "every column, in table order". It is the quickest way to see what a table holds:

```sql Every column of every store
SELECT *
FROM stores;
```

Use `*` for exploring. In queries you save, share or put behind a dashboard, list the columns by name instead:

- The reader can see exactly what the query returns.
- If someone adds a column to the table later, your result does not silently change shape.
- On large tables, fetching only the columns you need is faster, especially in column-oriented warehouses such as
  BigQuery and Snowflake, which charge or slow down by the columns they scan.

## Keywords, case and semicolons

SQL keywords are not case-sensitive: `SELECT`, `select` and `Select` all work. The convention, which this course
follows, is uppercase keywords and lowercase table and column names.

A semicolon ends a statement. With a single statement it is often optional, but it is required to separate two
statements in one script, so make it a habit.

```sql Two statements in one block
SELECT department_name FROM departments;
SELECT store_name FROM stores;
```

The editor shows the result of the last statement, the store names.

Line breaks and extra spaces do not matter to the database. `SELECT first_name FROM customers` on one line is the
same query as the formatted version; you format for people, not for the engine.

## SELECT without a table

`SELECT` can also evaluate expressions without reading any table. This is handy for testing a calculation or a
function before you use it on real columns:

```sql A quick calculator
SELECT 1250 * 3 AS three_units, 'Brightcart' AS company;
```

> [!dialect] Selecting without FROM
> PostgreSQL, SQL Server, MySQL, SQLite, BigQuery and Snowflake all accept `SELECT` without `FROM`. Oracle requires
> a table, so it provides a one-row dummy table called `DUAL`.

```oracle
SELECT 1250 * 3 AS three_units FROM dual;
```

## When a query goes wrong

A misspelled column name stops the query with an error that names the problem:

```sql error
SELECT first_name, emial
FROM customers;
```

SQLite reports `no such column: emial`. PostgreSQL says `column "emial" does not exist`, SQL Server says
`Invalid column name 'emial'`. Read the message: it nearly always tells you which word is wrong.

A comma right before `FROM` is also an error, because the database expects another column after it:

```sql error
SELECT first_name, last_name,
FROM customers;
```

> [!mistake] A missing comma does not cause an error
> Forget the comma between two columns and the query still runs, but wrongly. In `SELECT first_name last_name`, the
> database treats `last_name` as a new name (an alias) for `first_name`. You get one column, labeled `last_name`,
> full of first names. Run the block below and look at the header.

```sql The missing-comma trap
SELECT first_name last_name, city
FROM customers
LIMIT 5;
```

Two columns came back, not three, and the one labeled `last_name` holds first names. When a result has fewer columns
than you expected, look for a missing comma.

## Practice

```exercise
title: Product list for the website team
ordered: false
Return the `product_name`, `brand` and `unit_price` of every product (one row per product).
--- hint
List the three columns after `SELECT`, separated by commas, then `FROM products`.
--- starter
SELECT product_name
FROM products;
--- solution
SELECT product_name, brand, unit_price
FROM products;
--- explain
`SELECT` returns only the columns you name. Every product appears because there is no filter.
```

```exercise
title: Employee directory
ordered: false
HR needs a directory. Return the `first_name`, `last_name`, `job_title` and `email` of every employee (one row per
employee, current and former).
--- hint
All four columns are in the `employees` table. Check each comma.
--- solution
SELECT first_name, last_name, job_title, email
FROM employees;
--- explain
The table also contains salaries and ratings. Selecting only the columns the request needs avoids sharing sensitive
data by accident, which matters at work.
```

```exercise
title: Fix the broken query
ordered: false
The starter query was meant to return each store's `store_id`, `store_name` and `city` (one row per store), but it
returns only two columns. Fix it.
--- hint
Look at the header of the result. One column is missing because a comma is missing.
--- starter
SELECT store_id, store_name city
FROM stores;
--- solution
SELECT store_id, store_name, city
FROM stores;
--- explain
Without the comma, `city` became an alias for `store_name`. Adding the comma makes it a column again.
```

## Check your understanding

```check
What does this query return?

    SELECT city, first_name FROM customers;

- [ ] Every column of `customers`, sorted by city
- [x] Two columns, `city` then `first_name`, with one row per customer
- [ ] One row per city
- [ ] An error, because `city` comes after `first_name` in the table
> The result follows the column order in your SELECT list. There is no filter or grouping, so every customer appears once.
```

```check
`SELECT first_name last_name FROM customers;` runs without an error. What does it return?
- [ ] Two columns, first name and last name
- [x] One column labeled `last_name` that contains first names
- [ ] One column with first and last names joined
- [ ] No rows
> Without a comma, `last_name` is read as an alias for `first_name`. This silent mistake is easy to miss in a long query.
```

```check
Why should a query behind a dashboard list column names instead of using `SELECT *`?
- [ ] `SELECT *` is not standard SQL
- [ ] `SELECT *` returns the rows in random order
- [x] The output stays the same shape if columns are added to the table, and readers can see what it returns
- [ ] `SELECT *` only works on small tables
> `*` is fine for exploring, but named columns make a query predictable, readable and cheaper to run on wide tables.
```

## Key takeaways

- `SELECT` lists columns, separated by commas; `FROM` names the table.
- The result follows the column order you write; a query never changes the data.
- Use `*` to explore, named columns for anything you save or share.
- Fewer columns than expected usually means a missing comma.
