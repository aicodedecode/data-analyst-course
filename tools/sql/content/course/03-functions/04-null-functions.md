---
title: COALESCE, NULLIF and friends
minutes: 30
job: Reports need a readable label instead of a blank, a fallback contact when the email is missing and ratios that do not crash on a zero, and COALESCE and NULLIF handle all three.
objectives:
  - Replace NULL with a fallback value using COALESCE (and recognize IFNULL, ISNULL and NVL)
  - Turn sentinel values such as empty strings or zero into NULL with NULLIF
  - Write safe division with NULLIF and decide whether the result should be NULL or 0
review: COALESCE returns its first non-NULL argument and NULLIF(a, b) returns NULL when a equals b; together, x / NULLIF(y, 0) is the portable safe division.
---

The sales team wants a contact list where every customer has something in the contact column: their email, or
their phone if there is no email, or the words "No contact". Marketing wants a conversion rate per campaign that
does not break when a campaign got no clicks. Both requests are about handling missing or troublesome values,
and two small functions do most of the work: `COALESCE` and `NULLIF`.

## COALESCE: the first value that is not NULL

`COALESCE(a, b, c, ...)` checks its arguments from left to right and returns the first one that is not NULL. If
all of them are NULL, it returns NULL.

The simplest use is a default label. One product has no brand:

```sql A label instead of a blank
SELECT product_name,
       brand,
       COALESCE(brand, 'Unbranded') AS brand_label
FROM products
WHERE category = 'Electronics'
ORDER BY brand_label, product_name;
```

With more arguments, `COALESCE` is a chain of fallbacks:

```sql Best available contact for each customer
SELECT customer_id,
       email,
       phone,
       COALESCE(email, phone, 'No contact') AS contact
FROM customers
WHERE city = 'Kolkata'
ORDER BY customer_id
LIMIT 15;
```

Customers with an email get the email; those without one get their phone; the one Kolkata customer with neither
gets `No contact`. All arguments should be the same kind of value (here all text).

`COALESCE` also fixes the concatenation problem from [String functions](01-string-functions.html):

```sql Concatenation that survives a missing email
SELECT customer_id,
       first_name || ' <' || COALESCE(email, 'no email') || '>' AS contact_line
FROM customers
WHERE customer_id IN (1, 2, 3)
ORDER BY customer_id;
```

## When not to replace NULL

Replacing NULL changes the meaning of the data. A NULL `performance_rating` means "not rated yet", not "rated
zero". Watch what happens to the average if you fill the gaps with 0:

```sql Filling NULL with 0 distorts an average
SELECT AVG(performance_rating)              AS avg_of_rated,
       AVG(COALESCE(performance_rating, 0)) AS avg_with_zeros
FROM employees;
```

The real average of rated employees is 3.28. Counting the 17 unrated people as zeros drags it to 3.02, as if they
had all scored below the lowest possible rating of 1. (`AVG` ignores NULLs; more in
[COUNT, SUM, AVG, MIN and MAX](../04-aggregation/01-aggregate-functions.html).)

> [!mistake] COALESCE(x, 0) when NULL means unknown
> Use `COALESCE(x, 0)` only when a missing value really means zero, such as "no refunds recorded, so refunds are
> 0" in a sum. When NULL means unknown or not applicable (a rating, a price not yet set, a missing survey answer),
> leave it NULL, or replace it with a label such as `'Not rated'` for display only.

## NULLIF: turn a value into NULL

`NULLIF(a, b)` returns NULL if `a` equals `b`, and `a` otherwise. It is the reverse of `COALESCE`: instead of
removing NULLs, it creates them where a placeholder value really means "missing".

The `raw_leads` export stores missing phone numbers as empty strings. `NULLIF(TRIM(phone), '')` turns empty and
all-space values into a true NULL, and `COALESCE` can then supply a label:

```sql Empty strings become NULL, then a label
SELECT lead_id,
       '[' || phone || ']'                         AS original,
       NULLIF(TRIM(phone), '')                     AS phone_or_null,
       COALESCE(NULLIF(TRIM(phone), ''), 'missing') AS phone_label
FROM raw_leads
WHERE lead_id BETWEEN 1 AND 15;
```

Lead 9 has an empty phone: `phone_or_null` is NULL and `phone_label` says `missing`. This
`COALESCE(NULLIF(TRIM(x), ''), ...)` pattern is the standard way to normalize blanks before you count or join.

## Safe division with NULLIF

Dividing by zero is an error in PostgreSQL and SQL Server and returns NULL in SQLite and MySQL (see
[Numbers, rounding and division](02-numeric-functions.html)). `x / NULLIF(y, 0)` makes the behavior explicit and
identical everywhere: when `y` is 0, the divisor becomes NULL and so does the result.

The block below builds a small campaigns table inside the query (`WITH ... VALUES`, covered in
[Common table expressions](../06-subqueries-ctes/04-ctes.html)), including one campaign that got no clicks:

```sql Conversion rate that cannot divide by zero
WITH campaigns(campaign, clicks, orders) AS (
  VALUES ('Diwali email', 1200, 54),
         ('Instagram reel', 3400, 61),
         ('Paused banner', 0, 0)
)
SELECT campaign,
       clicks,
       orders,
       ROUND(100.0 * orders / NULLIF(clicks, 0), 2)              AS conversion_pct,
       COALESCE(ROUND(100.0 * orders / NULLIF(clicks, 0), 2), 0) AS conversion_pct_or_zero
FROM campaigns;
```

Which column is right depends on the question. NULL says "no rate can be computed", which is honest and keeps the
campaign out of averages. Zero says "it converted nobody", which reads naturally in a table for a manager but
pulls averages down. Decide deliberately, and label it in the report.

> [!tip] Make it a habit
> Write every ratio as `numerator / NULLIF(denominator, 0)`, even when you believe the denominator can never be
> zero. Data changes, and the query then fails safely instead of crashing a dashboard refresh in PostgreSQL or
> SQL Server.

## IFNULL, ISNULL, NVL: the two-argument cousins

Every database also has a two-argument shortcut. Prefer `COALESCE`: it is standard SQL, it takes any number of
arguments, and it means the same thing everywhere.

| Database | Shortcut | Notes |
|---|---|---|
| SQLite | `IFNULL(a, b)` | same as `COALESCE(a, b)` |
| MySQL | `IFNULL(a, b)` | `ISNULL(a)` in MySQL is a **test** that returns 1 or 0 |
| SQL Server | `ISNULL(a, b)` | result takes the data type of `a` |
| Oracle | `NVL(a, b)` | |
| PostgreSQL | none | use `COALESCE` |

```sql IFNULL in SQLite
SELECT order_id,
       IFNULL(discount_code, 'NONE') AS code
FROM orders
LIMIT 10;
```

> [!dialect] Same name, different function
> SQL Server's `ISNULL(code, 'NONE')` replaces NULL. MySQL's `ISNULL(code)` takes one argument and returns 1 if it
> is NULL, so `ISNULL(code, 'NONE')` is an error in MySQL. SQL Server's `ISNULL` also converts the fallback to the
> first argument's type: if `code` is `VARCHAR(4)`, `ISNULL(code, 'Unknown')` returns `'Unkn'`. `COALESCE` avoids
> both traps.

```tsql
SELECT COALESCE(discount_code, 'NONE') AS code_portable,
       ISNULL(discount_code, 'NONE')   AS code_sql_server_only
FROM orders;
```

```mysql
SELECT COALESCE(discount_code, 'NONE') AS code_portable,
       IFNULL(discount_code, 'NONE')   AS code_mysql,
       ISNULL(discount_code)           AS is_missing   -- 1 or 0
FROM orders;
```

## Practice

```exercise
title: Brand labels for electronics
ordered: false
For every product in the **Electronics** category, return `product_name` and `brand_label`: the `brand`, or the
text **Unbranded** when the brand is missing.
--- hint
`COALESCE(brand, 'Unbranded')`.
--- starter
SELECT product_name, brand AS brand_label
FROM products
WHERE category = 'Electronics'
--- solution
SELECT product_name,
       COALESCE(brand, 'Unbranded') AS brand_label
FROM products
WHERE category = 'Electronics';
--- explain
`COALESCE` returns the brand when there is one and falls back to the label for the Screen Guard, which has none.
```

```exercise
title: Contact list for Kolkata
ordered: false
For every customer in **Kolkata**, return `customer_id` and `contact`: the `email` if there is one, otherwise the
`phone`, otherwise the text **No contact**.
--- hint
`COALESCE` accepts more than two arguments and uses the first non-NULL one, in the order you list them.
--- solution
SELECT customer_id,
       COALESCE(email, phone, 'No contact') AS contact
FROM customers
WHERE city = 'Kolkata';
--- explain
The order of the arguments is the order of preference. Swapping `email` and `phone` would give a different column.
```

```exercise
title: Referral leads with a usable phone label
ordered: false
For every lead in `raw_leads` whose `source` is exactly **Referral**, return `lead_id` and `phone_label`: the
`phone` with spaces trimmed from both ends, or the text **missing** when the phone is NULL, empty or only spaces.
--- hint
`COALESCE(phone, 'missing')` is not enough, because the export uses empty strings, not NULL. Turn blanks into NULL
first with `NULLIF(TRIM(phone), '')`.
--- starter
SELECT lead_id, COALESCE(phone, 'missing') AS phone_label
FROM raw_leads
WHERE source = 'Referral'
--- solution
SELECT lead_id,
       COALESCE(NULLIF(TRIM(phone), ''), 'missing') AS phone_label
FROM raw_leads
WHERE source = 'Referral';
--- explain
`TRIM` reduces an all-space value to `''`, `NULLIF` turns `''` into NULL, and `COALESCE` replaces that NULL with
the label. A NULL phone passes straight through `TRIM` and `NULLIF` as NULL, so it is labeled too.
```

```exercise
title: Conversion rate with zero for no clicks
ordered: false
Using the campaigns table built in the starter, return `campaign` and `conversion_pct`: orders as a percentage of
clicks, rounded to **2 decimals**. A campaign with **0 clicks must show 0**, not NULL.
--- hint
Protect the division with `NULLIF(clicks, 0)`, round it, then wrap the whole thing in `COALESCE(..., 0)`.
--- starter
WITH campaigns(campaign, clicks, orders) AS (
  VALUES ('Diwali email', 1200, 54),
         ('Instagram reel', 3400, 61),
         ('Paused banner', 0, 0)
)
SELECT campaign,
       ROUND(100.0 * orders / clicks, 2) AS conversion_pct
FROM campaigns;
--- solution
WITH campaigns(campaign, clicks, orders) AS (
  VALUES ('Diwali email', 1200, 54),
         ('Instagram reel', 3400, 61),
         ('Paused banner', 0, 0)
)
SELECT campaign,
       COALESCE(ROUND(100.0 * orders / NULLIF(clicks, 0), 2), 0) AS conversion_pct
FROM campaigns;
--- explain
`NULLIF` makes the division safe in every database, and `COALESCE` then applies the business rule that no clicks
means a 0% rate. The starter returns NULL in SQLite and would fail outright in PostgreSQL or SQL Server.
```

## Check your understanding

```check
What does `COALESCE(NULL, '', 'n/a')` return?
- [ ] NULL
- [x] `''` (an empty string)
- [ ] `'n/a'`
- [ ] An error, because the arguments mix NULL and text
> `COALESCE` returns the first argument that is not NULL. An empty string is a value, not NULL, so it wins. To skip
> blanks too, wrap them: `COALESCE(NULLIF('', ''), 'n/a')`.
```

```check
`returns_count` is 0 for a product. What does `refund_total / NULLIF(returns_count, 0)` return for it?
- [ ] 0
- [x] NULL
- [ ] `refund_total`
- [ ] A division-by-zero error in every database
> `NULLIF(0, 0)` is NULL, and dividing by NULL gives NULL, in every database. Wrap the expression in
> `COALESCE(..., 0)` only if zero is the right business answer.
```

```check
A colleague moves this line from SQL Server to MySQL: `ISNULL(discount_code, 'NONE')`. What happens?
- [ ] It works the same way
- [x] It fails, because MySQL's ISNULL takes one argument and only tests for NULL
- [ ] It returns `'NONE'` for every row
- [ ] It returns the code in upper case
> In MySQL, `ISNULL(x)` returns 1 or 0. The portable replacement for SQL Server's `ISNULL(a, b)` is
> `COALESCE(a, b)`, which works in every major database.
```

## Key takeaways

- `COALESCE(a, b, ...)` returns the first non-NULL argument; use it for labels and fallback chains.
- Only replace NULL with 0 when missing really means zero; otherwise you distort averages and counts.
- `NULLIF(a, b)` returns NULL when `a = b`: use it to turn `''` or other placeholders into NULL.
- `x / NULLIF(y, 0)` is portable safe division; add `COALESCE(..., 0)` only if zero is the right answer.
- `IFNULL`, `ISNULL` and `NVL` are dialect-specific; `COALESCE` works everywhere.
