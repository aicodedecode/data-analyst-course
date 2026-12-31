---
title: Unique values with DISTINCT
minutes: 25
job: When you meet a new column, listing its distinct values is the fastest way to learn what it contains and to spot typos before they break a report.
objectives:
  - List the unique values of a column with SELECT DISTINCT
  - Explain that DISTINCT applies to the whole row, not to one column
  - Predict how DISTINCT treats NULL
  - Use DISTINCT to profile a column for inconsistent labels
review: SELECT DISTINCT removes duplicate rows from the result, judging the combination of all selected columns; NULLs count as one value.
---

A new stakeholder asks: "Which regions do we sell to?" The `orders` table has almost 3,000 rows, and `region` repeats
on every one of them. You do not want 3,000 rows; you want each region once. `SELECT DISTINCT` returns each unique
row only once.

## One column, each value once

Put `DISTINCT` straight after `SELECT`:

```sql Every region we sell to
SELECT DISTINCT region
FROM orders;
```

Five rows: East, International, North, South and West. Compare it with the same query without `DISTINCT`, which
returns one row per order:

```sql Without DISTINCT: one row per order
SELECT region
FROM orders
LIMIT 10;
```

`DISTINCT` does not change the table. It removes duplicate rows from the result after the columns are chosen.
The order of the distinct values is not guaranteed; add `ORDER BY` (next lesson) when you need them sorted:

```sql Categories, alphabetically
SELECT DISTINCT category
FROM products
ORDER BY category;
```

## Several columns: unique combinations

With more than one column, `DISTINCT` keeps each unique **combination** of values:

```sql Every category and subcategory pair
SELECT DISTINCT category, subcategory
FROM products
ORDER BY category, subcategory;
```

The result has 15 rows. `Books` appears three times, once for each of its subcategories, because each
(category, subcategory) pair is different. This is the catalog's structure at a glance.

Unique combinations answer real questions. Which channels use a store, and which stores?

```sql Channel and store combinations
SELECT DISTINCT channel, store_id
FROM orders
ORDER BY channel, store_id;
```

Marketplace and Online appear once each with an empty `store_id`, and Store appears ten times, once per store. In
one small result you have confirmed a rule from the schema: only Store orders have a store.

> [!mistake] Expecting DISTINCT to apply to one column
> `SELECT DISTINCT city, first_name FROM customers` does **not** give one row per city. It gives one row per unique
> (city, first_name) pair, 387 rows. `DISTINCT` always looks at every selected column together, and writing
> `DISTINCT(city), first_name` changes nothing: the parentheses just wrap `city` as an ordinary expression. If you want
> one row per city with some value from each, you need `GROUP BY` (module 4).

## DISTINCT and NULL

Normally `NULL` is not equal to anything, not even another `NULL`. `DISTINCT` is an exception: it treats all `NULL`s
as the same value and keeps one of them.

```sql Traffic sources, including unknown
SELECT DISTINCT utm_source
FROM web_events
ORDER BY utm_source;
```

Six rows: five named sources plus one `NULL` row for visits with an unknown source. In SQLite the `NULL` sorts first.
When you report "the sources we see", decide whether the unknown row belongs in the list.

## Expressions work too

`DISTINCT` applies to whatever the `SELECT` list produces, including calculations:

```sql Discount rates in use, as percentages
SELECT DISTINCT discount * 100 AS discount_pct
FROM order_items
ORDER BY discount_pct;
```

Brightcart uses only five discount levels: 0, 5, 10, 15 and 20 percent.

## Profiling a messy column

At work, `DISTINCT` is often the first query you run on a column you do not trust. The `raw_leads` table comes from a
CRM export:

```sql How many ways can one label be written?
SELECT DISTINCT source
FROM raw_leads
ORDER BY source;
```

You will see `LinkedIn` and `linkedin ` (lowercase, with a trailing space), and `Website` and `website`. To the
database these are different values, so a report grouped by `source` would split LinkedIn leads into two rows. You
will clean labels like this in module 9; spotting them is the first step.

> [!tip] Counting distinct values
> To know *how many* unique values a column has without listing them, use `COUNT(DISTINCT column)`:
> `SELECT COUNT(DISTINCT city) FROM customers;` returns 17. Note that `COUNT(DISTINCT ...)` ignores `NULL`, unlike
> `SELECT DISTINCT`. Module 4 covers this properly.

```sql How many cities and segments?
SELECT COUNT(DISTINCT city)    AS cities,
       COUNT(DISTINCT segment) AS segments
FROM customers;
```

> [!warning] DISTINCT is not a fix for duplicates you do not understand
> If a query returns the same row twice when it should not, adding `DISTINCT` hides the symptom but not the cause,
> which is often a join that matched more rows than expected (module 5). Find out why the duplicates appear before
> you remove them, or your totals may still be wrong.

> [!dialect] DISTINCT ON in PostgreSQL
> PostgreSQL also has `DISTINCT ON (column)`, which keeps the first row for each value of that column according to
> `ORDER BY`. It is handy for "latest order per customer", but it is not available in SQL Server, MySQL or SQLite.
> You will learn the portable way, with `ROW_NUMBER()`, in module 8.

```postgres
SELECT DISTINCT ON (customer_id) customer_id, order_id, order_date
FROM orders
ORDER BY customer_id, order_date DESC;
```

## Practice

```exercise
title: Customer segments
ordered: false
Return each customer `segment` once (one row per segment).
--- hint
Put `DISTINCT` right after `SELECT`.
--- starter
SELECT segment
FROM customers;
--- solution
SELECT DISTINCT segment
FROM customers;
--- explain
Without `DISTINCT`, the segment repeats once per customer (600 rows). With it, each of the three segments appears once.
```

```exercise
title: Countries and cities
ordered: true
Return every unique combination of `country` and `city` from `customers`, one row per combination, sorted by
`country` and then `city`, both A to Z.
--- hint
`SELECT DISTINCT country, city`, then `ORDER BY country, city`.
--- solution
SELECT DISTINCT country, city
FROM customers
ORDER BY country, city;
--- explain
`DISTINCT` keeps each (country, city) pair once. Sorting by both columns makes the order fully determined because the
pairs are unique.
```

```exercise
title: Job titles in each department
ordered: false
HR wants to know which job titles exist in each department. Return every unique combination of `department_id` and
`job_title` from `employees` (one row per combination).
--- hint
List both columns after `SELECT DISTINCT`.
--- solution
SELECT DISTINCT department_id, job_title
FROM employees;
--- explain
Most titles belong to one department, but "Store Manager" appears in two, so it shows up twice. With 220 employees,
the result shrinks to 29 combinations.
```

## Check your understanding

```check
`products` has 46 rows in 5 categories. How many rows does `SELECT DISTINCT category, product_name FROM products;` return?
- [ ] 5
- [x] 46
- [ ] 51
- [ ] 230
> Every product name is unique, so every (category, product_name) pair is unique. `DISTINCT` judges the whole row.
```

```check
The `state` column contains several Indian states and some NULLs. How does `SELECT DISTINCT state FROM customers;`
treat the NULLs?
- [ ] It drops them
- [ ] It returns one NULL row for each customer with no state
- [x] It returns a single NULL row
- [ ] It raises an error
> `DISTINCT` treats all NULLs as one value, so they collapse into a single row. `COUNT(DISTINCT state)`, by contrast,
> ignores NULLs.
```

```check
`SELECT DISTINCT source FROM raw_leads;` returns both `LinkedIn` and `linkedin `. What does this tell you?
- [ ] DISTINCT is case-insensitive and failed
- [x] The values differ in case and spacing, so the column needs cleaning before you group by it
- [ ] The table has duplicate rows that should be deleted
- [ ] There are two different lead sources called LinkedIn
> To the database, different case or a trailing space makes a different value. DISTINCT reveals the variants; cleaning
> them is a separate step.
```

## Key takeaways

- `SELECT DISTINCT` returns each unique row once; with several columns, each unique combination.
- It applies to all selected columns together, never to just the first one.
- All NULLs count as one value in `DISTINCT`.
- Use it to learn and profile columns, not to hide duplicates you cannot explain.
