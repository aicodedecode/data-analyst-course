---
title: Pattern matching with LIKE
minutes: 30
job: Analysts filter on partial text all the time, such as every Gmail address, every product with "Tea" in its name or every job title containing "Analyst", and LIKE is the portable way to do it.
objectives:
  - Write LIKE patterns with the % and _ wildcards
  - Match a literal % or _ with ESCAPE
  - Explain how case sensitivity of LIKE differs between SQLite, PostgreSQL, SQL Server and MySQL
  - Use GLOB in SQLite for case-sensitive and character-class patterns
review: In LIKE, % matches any run of characters (including none) and _ matches exactly one; LIKE is case-insensitive for ASCII in SQLite but case-sensitive in PostgreSQL, where you use ILIKE or LOWER().
---

Marketing asks: "How many of our customers use a Gmail address?" There is no `email_provider` column, only the
full address, such as `krishna.mehta1@gmail.com`. An `=` comparison needs the whole value. You need a filter that
matches part of a text value, and that is what `LIKE` does.

## The two wildcards

`LIKE` compares a value to a **pattern**. Two characters in the pattern have special meaning:

| Wildcard | Matches | Example pattern | Matches | Does not match |
|---|---|---|---|---|
| `%` | any sequence of characters, including none | `'Orbit%'` | `Orbit`, `Orbit Feature Phone` | `The Orbit` |
| `_` | exactly one character | `'_ish'` | `Fish`, `dish` | `ish`, `Swish` |

Every other character must match itself. Without any wildcard, `LIKE` behaves like `=`.

## Starts with, ends with, contains

Where you put `%` decides the kind of match.

```sql Ends with: Gmail addresses
SELECT customer_id, email
FROM customers
WHERE email LIKE '%@gmail.com'
LIMIT 10;
```

```sql Starts with: products from the Orbit brand name
SELECT product_name, unit_price
FROM products
WHERE product_name LIKE 'Orbit%';
```

```sql Contains: any job title with Analyst in it
SELECT DISTINCT job_title
FROM employees
WHERE job_title LIKE '%Analyst%';
```

The last query returns Data Analyst, Financial Analyst and Senior Data Analyst. A `%` at both ends means
"anywhere in the value".

## Contains is broader than you think

"Contains" matches inside words, not just whole words. Ask for products with "Tea" in the name:

```sql Too broad: matches inside words
SELECT product_name
FROM products
WHERE product_name LIKE '%Tea%';
```

Four rows: the two teas, plus Teakwood Study Table and Teakwood Folding Chair. To match "Tea" as a word, include
the spaces around it in the pattern, and add a second pattern for when it is the last word:

```sql Whole word only
SELECT product_name
FROM products
WHERE product_name LIKE '% Tea %'
   OR product_name LIKE '% Tea';
```

> [!tip] Always read the matches
> After writing a `%...%` filter, look at the distinct values it keeps before you count anything. Unwanted
> matches such as "Teakwood" are obvious in a list and invisible in a total.

## The single-character wildcard

`_` is useful when the length or position is fixed. Brightcart's discount codes look like `DIWALI10` and
`WELCOME5`. Codes whose second-to-last character is `1` (a 10% or 15% discount):

```sql Codes ending in 1 followed by one more character
SELECT DISTINCT discount_code
FROM orders
WHERE discount_code LIKE '%1_';
```

This returns DIWALI10, FESTIVE15 and SUMMER10, but not WELCOME5. Another typical use is a fixed format, such as
`budget_month LIKE '2025-__'` for any month of 2025 in a `YYYY-MM` column.

## Negating and combining

`NOT LIKE` keeps rows that do not match. It combines with `AND` and `OR` like any other condition:

```sql Analyst roles that are not senior
SELECT employee_id, first_name, job_title
FROM employees
WHERE job_title LIKE '%Analyst%'
  AND job_title NOT LIKE 'Senior%'
LIMIT 10;
```

As with `=`, a NULL value is neither `LIKE` nor `NOT LIKE` anything: `email NOT LIKE '%@gmail.com'` does not
return the customers whose email is NULL.

## Case sensitivity depends on the database

In SQLite, `LIKE` ignores the case of ASCII letters (A to Z), so `'orbit%'` still finds `Orbit Smartphone 5G`:

```sql SQLite: case-insensitive for ASCII
SELECT product_name
FROM products
WHERE product_name LIKE 'orbit%';
```

Letters outside ASCII, such as `Ä` and `ä`, are compared case-sensitively in SQLite. Other databases differ:

| Database | `LIKE` case behavior | Case-insensitive option |
|---|---|---|
| SQLite | insensitive for ASCII letters only | already the default |
| PostgreSQL | **sensitive** | `ILIKE`, or `LOWER(col) LIKE 'orbit%'` |
| SQL Server | follows the column's collation; the default collations are insensitive | already the default in most installs |
| MySQL | follows the collation; the default `utf8mb4_0900_ai_ci` is case- and accent-insensitive | already the default |

> [!dialect] Portable case-insensitive matching
> `LOWER(col) LIKE 'lowercase pattern%'` works the same in every database. In PostgreSQL, `ILIKE` is the
> idiomatic shortcut. Neither `ILIKE` nor SQLite's behavior exists in SQL Server, where case depends on
> collation.

```postgres
SELECT product_name FROM products WHERE product_name ILIKE 'orbit%';
-- portable version
SELECT product_name FROM products WHERE LOWER(product_name) LIKE 'orbit%';
```

> [!mistake] Assuming LIKE ignores case everywhere
> A query that finds 4 Orbit products in SQLite with `LIKE 'orbit%'` finds 0 in PostgreSQL. When you move a query
> between databases, or when values come in mixed case (as in the `raw_leads` export), normalize both sides with
> `LOWER()` instead of relying on the engine.

## Matching a literal % or _ with ESCAPE

What if the text itself contains `%` or `_`, as in a promo code `SAVE_10` or a label `100%OFF`? The pattern
`'%_%'` matches every non-empty value, because `_` is a wildcard. To treat it as an ordinary character, choose an
escape character and declare it with `ESCAPE`:

```sql Codes containing a real underscore
WITH promo_codes(code) AS (
  VALUES ('SAVE_10'), ('SAVE10'), ('100%OFF'), ('FLAT_50%')
)
SELECT code
FROM promo_codes
WHERE code LIKE '%\_%' ESCAPE '\';
```

The `WITH ... VALUES` part builds a small four-row table that exists only while this query runs, so you can
experiment without changing the database. You will learn `WITH` properly in
[Common table expressions](../06-subqueries-ctes/04-ctes.html); for now, read it as "here is a table called
`promo_codes`".

In the pattern, `\_` now means "a literal underscore", so the result is `SAVE_10` and
`FLAT_50%`. The same trick finds a literal percent sign: `code LIKE '%\%%' ESCAPE '\'` returns `100%OFF` and `FLAT_50%`.

> [!dialect] Default escape characters
> SQLite and SQL Server have no default escape character, so you must write `ESCAPE`. PostgreSQL and MySQL treat
> backslash as the default escape, so `LIKE '%\_%'` works there without the clause. SQL Server also accepts a
> bracket class, `LIKE '%[_]%'`. An explicit `ESCAPE` with a character that is not special in string
> literals, such as `LIKE '%!_%' ESCAPE '!'`, works in all four. Avoid `ESCAPE '\'` in MySQL, where a backslash
> also escapes characters inside the string literal itself, so you would need `ESCAPE '\\'`.

```tsql
SELECT code FROM promo_codes WHERE code LIKE '%[_]%';
```

## GLOB: SQLite's case-sensitive patterns

SQLite also has `GLOB`, which uses Unix file-name wildcards and is **case-sensitive**:

| GLOB | Meaning | LIKE equivalent |
|---|---|---|
| `*` | any sequence of characters | `%` |
| `?` | exactly one character | `_` |
| `[0-9]` | one character from a set or range | none |
| `[^0-9]` | one character not in the set | none |

Character classes make `GLOB` handy for checking formats, such as product names that contain a digit:

```sql Product names that contain a digit
SELECT product_name
FROM products
WHERE product_name GLOB '*[0-9]*';
```

`GLOB` exists only in SQLite. PostgreSQL uses regular expressions (`col ~ '[0-9]'`), MySQL uses
`REGEXP '[0-9]'`, and SQL Server's `LIKE` itself accepts `[0-9]`. You will use these patterns again for data
cleaning in [Cleaning and standardizing text](../09-data-cleaning/02-cleaning-text.html).

> [!note] Leading wildcards are slow on big tables
> A pattern that starts with a fixed prefix (`'Orbit%'`) can use an index on the column. A pattern that starts
> with `%` must check every row. On Brightcart's tables this does not matter; on a billion-row table it does.
> More in [Writing index-friendly queries](../13-performance/03-sargable-queries.html).

## Practice

```exercise
title: Gmail customers
ordered: false
Return the `customer_id` and `email` of every customer whose email address ends in **@gmail.com**.
--- hint
Put `%` before the fixed ending: `LIKE '%@gmail.com'`.
--- starter
SELECT customer_id, email
FROM customers
WHERE email LIKE 'gmail.com'
--- solution
SELECT customer_id, email
FROM customers
WHERE email LIKE '%@gmail.com';
--- explain
Without `%`, `LIKE` behaves like `=` and matches only the exact text `gmail.com`. The leading `%` allows anything
before the domain.
```

```exercise
title: Analysts below senior level
ordered: false
Return the `employee_id`, `first_name` and `job_title` of every employee whose job title contains **Analyst**
but does **not** start with **Senior**.
--- hint
Combine `job_title LIKE '%Analyst%'` with `job_title NOT LIKE 'Senior%'` using `AND`.
--- solution
SELECT employee_id, first_name, job_title
FROM employees
WHERE job_title LIKE '%Analyst%'
  AND job_title NOT LIKE 'Senior%';
--- explain
The first pattern keeps Data Analyst, Financial Analyst and Senior Data Analyst; the second removes the senior role.
```

```exercise
title: Tea, not Teakwood
ordered: false
Return the `product_name` and `unit_price` of every product whose name contains **Tea as a whole word**, either
in the middle of the name or as the last word. Teakwood furniture must not appear.
--- hint
`'%Tea%'` also matches "Teakwood". Require a space before "Tea", and either a space after it or the end of the
value: two patterns joined with `OR`.
--- starter
SELECT product_name, unit_price
FROM products
WHERE product_name LIKE '%Tea%'
--- solution
SELECT product_name, unit_price
FROM products
WHERE product_name LIKE '% Tea %'
   OR product_name LIKE '% Tea';
--- explain
The surrounding spaces turn a substring match into a word match. Check the result: the two teas remain and both
Teakwood items are gone.
```

## Check your understanding

```check
Which values does `LIKE 'B_t%'` match?
- [x] `Bat`, `Bottle` and `Button`, but not `Bt`
- [ ] `Bt`, `Bat` and `Batch`
- [ ] Only values exactly three characters long
- [ ] Any value that starts with `B`
> The pattern needs `B`, then exactly one character (`_`), then `t`, then anything or nothing (`%`). `Bottle` and
> `Button` fit because `%` absorbs the rest. `Bt` has no character between `B` and `t`, so it fails: `_` never
> matches an empty gap.
```

```check
You run `WHERE product_name LIKE 'orbit%'` and get 4 rows in SQLite. A colleague runs the same query on a
PostgreSQL copy of the table. What do they get?
- [ ] The same 4 rows
- [x] 0 rows, because LIKE is case-sensitive in PostgreSQL
- [ ] An error, because PostgreSQL does not support LIKE
- [ ] All products, because PostgreSQL ignores the pattern
> PostgreSQL compares case exactly, so `orbit` does not match `Orbit`. Use `ILIKE` there, or `LOWER(product_name)
> LIKE 'orbit%'` for a version that works everywhere.
```

```check
Which SQLite filter finds codes that contain a literal underscore, such as `SAVE_10`?
- [ ] `WHERE code LIKE '%_%'`
- [ ] `WHERE code LIKE '%[_]%'`
- [x] `WHERE code LIKE '%!_%' ESCAPE '!'`
- [ ] `WHERE code = '%_%'`
> `ESCAPE '!'` makes `!_` mean a literal underscore. Plain `_` is a wildcard and matches any character. Square
> brackets work in SQL Server's `LIKE` but not in SQLite's, and `=` does not treat `%` or `_` specially at all.
```

## Key takeaways

- `%` matches any run of characters (including none); `_` matches exactly one.
- Placement decides the match: `'x%'` starts with, `'%x'` ends with, `'%x%'` contains (also inside words).
- SQLite's `LIKE` ignores case for ASCII letters; PostgreSQL's does not (use `ILIKE` or `LOWER()`).
- Use `ESCAPE` to match a literal `%` or `_`; `GLOB` is SQLite's case-sensitive alternative with `[...]` classes.
