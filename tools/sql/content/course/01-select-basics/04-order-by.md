---
title: Sorting with ORDER BY
minutes: 30
job: Stakeholders read results top to bottom, so nearly every list you send, from top products to overdue invoices, needs a deliberate sort order.
objectives:
  - Sort results ascending and descending with ORDER BY
  - Sort by several columns and add a tie-breaker so the order is fully determined
  - Predict where NULLs appear in a sort in SQLite, PostgreSQL, SQL Server and MySQL
  - Control NULL placement with NULLS FIRST and NULLS LAST, or a portable workaround
review: Without ORDER BY a database may return rows in any order; sort with ORDER BY col [ASC|DESC], add a unique tie-breaker, and remember NULLs sort first in SQLite but last in PostgreSQL by default.
---

The pricing team asks for the product catalog, most expensive first. A table has no built-in order, and a query
without `ORDER BY` may return rows in whatever order is fastest for the database, which can change from one run to
the next. `ORDER BY` is the only way to guarantee the order of a result.

## Ascending and descending

`ORDER BY` goes at the end of the query. `ASC` (ascending, smallest first) is the default; `DESC` reverses it.

```sql Most expensive products first
SELECT product_name, category, unit_price
FROM products
ORDER BY unit_price DESC;
```

The Nimbus Smartphone Pro at 27,209 comes first. Remove `DESC` and the cheapest products come first instead.

What "smallest" means depends on the type:

| Type | Ascending order |
|---|---|
| Numbers | 1, 2, 10, 100 |
| Text | A to Z, by character code in SQLite (see below) |
| ISO dates as text (`2025-03-01`) | Oldest to newest, because `YYYY-MM-DD` sorts like a date |

```sql Newest customers first
SELECT customer_id, first_name, signup_date
FROM customers
ORDER BY signup_date DESC
LIMIT 10;
```

## Sorting by several columns

List several columns separated by commas. The database sorts by the first; only rows that tie on it are sorted by the
second, and so on. Each column has its own direction.

```sql Each category, priciest product first
SELECT category, product_name, unit_price
FROM products
ORDER BY category ASC, unit_price DESC;
```

Categories run A to Z (Books, Electronics, Fashion, Grocery, Home), and within each category prices run from high to
low. `DESC` applies only to `unit_price`; writing `ASC` after `category` is optional but makes the intent clear.

## Ties and tie-breakers

Two Books products, *Inkpot The Monsoon Letters* and *Pagewise Panchatantra Tales*, both cost 349. When rows tie on
every sort column, their relative order is **not defined**: it may differ between databases, or between today and
next month in the same database.

```sql A tie at 349
SELECT product_id, product_name, unit_price
FROM products
WHERE category = 'Books'
ORDER BY unit_price DESC, product_id;
```

Adding `product_id`, which is unique, as the last sort column makes the order fully determined. This matters when you
take the "top 10", page through results, or compare two runs of a report.

> [!mistake] Assuming rows come back in the order they were inserted
> A query without `ORDER BY` often *seems* to return rows in ID order, especially on small tables. That is an
> accident of how the data is stored, not a promise. Joins, filters, indexes, parallel execution or a database upgrade
> can change it. If order matters, write `ORDER BY`, and end it with a unique column.

## Sorting by an alias, an expression or a hidden column

You can sort by a calculated column's alias, by an expression, or by a column that is not in the `SELECT` list:

```sql Biggest margins first, using the alias
SELECT product_name,
       unit_price - unit_cost AS margin
FROM products
ORDER BY margin DESC;
```

```sql Sorted by a column you do not show
SELECT first_name, last_name
FROM employees
ORDER BY hire_date
LIMIT 10;
```

The second query lists the ten earliest hires (past or present) without showing their hire dates. One
exception: with `SELECT DISTINCT`, PostgreSQL and SQL Server require every `ORDER BY` expression to appear in the
select list, because a hidden column could have several values per distinct row.

> [!tip] Avoid ORDER BY 2
> `ORDER BY 2 DESC` sorts by the second column in the select list. It works in every major dialect and is handy while
> exploring, but it silently changes meaning when someone adds or moves a column. Use names in saved queries.

## How text sorts

SQLite compares text by character code by default (the `BINARY` collation), so all uppercase letters sort before
lowercase ones, and a leading space sorts before any letter:

```sql Messy city names, sorted
SELECT DISTINCT city
FROM raw_leads
ORDER BY city;
```

Values with a leading space come first, `BENGALURU` sorts before `Bengaluru`, and all-lowercase names such as
`ahmedabad` come after every name that starts with a capital. In SQLite you can sort ignoring case
with `ORDER BY city COLLATE NOCASE`. SQL Server and MySQL usually use case-insensitive collations by default, and
PostgreSQL's order depends on the database's locale, so the same query can sort text differently on different systems.

Numbers stored as text sort as text, character by character:

```sql Why '10' comes before '9'
SELECT column1 AS amount_text
FROM (VALUES ('9'), ('10'), ('100'), ('25'))
ORDER BY amount_text;
```

The result is `10`, `100`, `25`, `9`, because `'1'` sorts before `'2'` and `'9'`. Convert to a number before sorting
(`CAST(amount_text AS INTEGER)`), which you will learn in module 3.

## Where do NULLs go?

`performance_rating` is `NULL` for employees hired too recently to be rated. Sort by it and see where they land:

```sql NULLs in an ascending sort (SQLite)
SELECT employee_id, first_name, performance_rating
FROM employees
ORDER BY performance_rating, employee_id
LIMIT 20;
```

In SQLite, `NULL` counts as smaller than any value, so NULLs come **first** in ascending order and **last** in
descending order. Not every database agrees:

| Database | `ASC` default | `DESC` default | `NULLS FIRST` / `NULLS LAST` |
|---|---|---|---|
| SQLite | NULLs first | NULLs last | Supported (version 3.30 and later) |
| MySQL | NULLs first | NULLs last | Not supported |
| SQL Server | NULLs first | NULLs last | Not supported |
| PostgreSQL | NULLs last | NULLs first | Supported |
| Oracle | NULLs last | NULLs first | Supported |
| Snowflake | NULLs last | NULLs first | Supported |
| BigQuery | NULLs first | NULLs last | Supported |

So the same "lowest rating first" query puts unrated employees at the top in SQLite and at the bottom in PostgreSQL.
Make the choice explicit with `NULLS LAST` or `NULLS FIRST`:

```sql Lowest rating first, unrated at the end
SELECT employee_id, first_name, performance_rating
FROM employees
ORDER BY performance_rating NULLS LAST, employee_id
LIMIT 20;
```

> [!dialect] NULL placement without NULLS LAST
> SQL Server and MySQL do not support `NULLS FIRST`/`NULLS LAST`. Sort by a "is it NULL?" expression first:
> it is 0 for real values and 1 for NULLs, so NULLs go last. This also works in SQLite and PostgreSQL.

```tsql
SELECT employee_id, first_name, performance_rating
FROM employees
ORDER BY CASE WHEN performance_rating IS NULL THEN 1 ELSE 0 END,
         performance_rating,
         employee_id;
```

```mysql
SELECT employee_id, first_name, performance_rating
FROM employees
ORDER BY performance_rating IS NULL, performance_rating, employee_id;
```

## Practice

```exercise
title: Price list, highest first
ordered: true
Return the `product_name` and `unit_price` of every product, sorted by `unit_price` from highest to lowest. Break ties
by `product_name` A to Z.
--- hint
`ORDER BY unit_price DESC, product_name`.
--- starter
SELECT product_name, unit_price
FROM products
ORDER BY unit_price;
--- solution
SELECT product_name, unit_price
FROM products
ORDER BY unit_price DESC, product_name;
--- explain
`DESC` reverses the order for `unit_price` only. The product name breaks the ties at prices such as 349 and 179.
```

```exercise
title: Salaries within each department
ordered: true
Return the `department_id`, `employee_id` and `salary` of every employee, sorted by `department_id` ascending, then by
`salary` from highest to lowest, then by `employee_id` ascending.
--- hint
Three sort columns, each with its own direction: `department_id`, `salary DESC`, `employee_id`.
--- solution
SELECT department_id, employee_id, salary
FROM employees
ORDER BY department_id, salary DESC, employee_id;
--- explain
The second and third columns only decide the order among rows that tie on the earlier ones. `employee_id` is unique,
so the order is fully determined even when two people earn the same.
```

```exercise
title: Unrated employees at the bottom
ordered: true
Return the `employee_id`, `first_name` and `performance_rating` of every employee, sorted by `performance_rating` from
lowest to highest with employees who have no rating (`NULL`) **at the end**. Break ties by `employee_id` ascending.
--- hint
In SQLite, NULLs sort first in ascending order. Add `NULLS LAST` after the column.
--- starter
SELECT employee_id, first_name, performance_rating
FROM employees
ORDER BY performance_rating, employee_id;
--- solution
SELECT employee_id, first_name, performance_rating
FROM employees
ORDER BY performance_rating NULLS LAST, employee_id;
--- explain
`NULLS LAST` overrides SQLite's default of putting NULLs first in ascending order. In SQL Server or MySQL you would sort
by a `CASE WHEN performance_rating IS NULL THEN 1 ELSE 0 END` expression first.
```

## Check your understanding

```check
What order does this query guarantee?

    SELECT product_name, unit_price FROM products;

- [ ] By `product_id`, because it is the primary key
- [ ] Alphabetical by `product_name`
- [x] None: without ORDER BY the order is not defined
- [ ] The order in which products were added
> Only `ORDER BY` guarantees an order. Any order you happen to see without it can change.
```

```check
In `ORDER BY category, unit_price DESC`, what does `DESC` apply to?
- [ ] Both columns
- [x] Only `unit_price`
- [ ] Only `category`
- [ ] Nothing, because `DESC` must come before the column list
> Each sort column has its own direction, defaulting to `ASC`. Here categories run A to Z and prices high to low
> within each category.
```

```check
You run `SELECT employee_id, performance_rating FROM employees ORDER BY performance_rating DESC;` in PostgreSQL. Where
do employees with a NULL rating appear?
- [x] At the top
- [ ] At the bottom
- [ ] They are excluded
- [ ] In random positions
> PostgreSQL treats NULL as larger than any value, so NULLs come last in ascending order and first in descending
> order. SQLite does the opposite. Add `NULLS LAST` to control it.
```

## Key takeaways

- Only `ORDER BY` guarantees row order; `ASC` is the default, `DESC` reverses.
- With several columns, later columns only break ties in earlier ones; finish with a unique tie-breaker.
- You can sort by aliases, expressions and columns you do not select.
- NULLs sort first ascending in SQLite, MySQL and SQL Server, last in PostgreSQL, Oracle and Snowflake; use `NULLS LAST` or a `CASE` expression to choose.
