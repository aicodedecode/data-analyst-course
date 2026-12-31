---
title: String functions
minutes: 35
job: Analysts reshape text constantly, such as building a full name for a mailing list, pulling the domain out of an email or normalizing messy CRM values before matching them.
objectives:
  - Join text with || and concat(), and explain how each handles NULL
  - Change and measure text with UPPER, LOWER, LENGTH and TRIM
  - Extract parts of a value with SUBSTR and INSTR, and clean characters with REPLACE
  - Translate these functions to PostgreSQL, SQL Server and MySQL
review: Text functions nest from the inside out (for example substr(email, instr(email, '@') + 1) for a domain); || returns NULL if any piece is NULL, while concat() skips NULLs in SQLite and PostgreSQL.
---

The CRM team asks for two things: a mailing list with each customer's full name, and a count of customers by
email provider (Gmail, Outlook and so on). The data has `first_name`, `last_name` and a full `email` column, but
no `full_name` and no `email_domain`. You build those columns in the query itself with string functions.

## Joining text: || and concat()

The `||` operator joins (concatenates) text. Spaces and punctuation are just more text in quotes:

```sql Full names
SELECT customer_id,
       first_name || ' ' || last_name AS full_name,
       city
FROM customers
LIMIT 10;
```

`concat()` does the same with a function call, and `concat_ws()` ("with separator") puts a separator between
the pieces:

```sql concat and concat_ws
SELECT customer_id,
       concat(first_name, ' ', last_name)       AS full_name,
       concat_ws(', ', city, state, country)    AS location
FROM customers
WHERE customer_id IN (1, 39, 80)
ORDER BY customer_id;
```

The difference matters when a piece is NULL. `||` returns NULL if any piece is NULL. SQLite's `concat()` and
`concat_ws()` skip NULL pieces. Customers 39 and 80 live outside India and have no `state`, yet their `location`
still reads cleanly.

```sql || versus concat() with a NULL
SELECT customer_id,
       first_name || ' <' || email || '>'       AS with_pipes,
       concat(first_name, ' <', email, '>')     AS with_concat
FROM customers
WHERE customer_id IN (1, 2)
ORDER BY customer_id;
```

Customer 2 has no email: `with_pipes` is NULL, while `with_concat` is `Aadhya <>`. Neither is automatically
right; decide what the output should say and handle the NULL deliberately (you will use `COALESCE` for that in
[COALESCE, NULLIF and friends](04-null-functions.html)).

> [!mistake] One NULL wipes out a concatenated value
> `first_name || ' ' || middle_name || ' ' || last_name` is NULL for everyone without a middle name. Use
> `concat_ws(' ', first_name, middle_name, last_name)`, which skips the NULL, or wrap the nullable column in
> `COALESCE(middle_name, '')`.

## Case and length: UPPER, LOWER, LENGTH

`UPPER()` and `LOWER()` change letter case. `LENGTH()` counts characters.

```sql Case and length
SELECT product_name,
       UPPER(product_name)  AS shouting,
       LOWER(product_name)  AS quiet,
       LENGTH(product_name) AS name_length
FROM products
ORDER BY name_length DESC
LIMIT 5;
```

Lowercasing is the standard first step before comparing text from different sources, because `'SAI.DESAI@EXAMPLE.COM'`
and `'sai.desai@example.com'` are different strings. `LENGTH()` is a quick format check: Indian phone numbers in
`customers` look like `+91 9805444971` (14 characters), so `WHERE LENGTH(phone) <> 14` surfaces the international
numbers.

> [!note] SQLite only changes the case of ASCII letters
> SQLite's built-in `UPPER()` and `LOWER()` convert A to Z only; accented and non-Latin letters are left as they
> are. PostgreSQL, SQL Server and MySQL convert other alphabets too, based on the column's collation or locale.

## Removing spaces: TRIM, LTRIM, RTRIM

Values typed by people often carry leading or trailing spaces. `TRIM()` removes them from both ends, `LTRIM()`
from the left and `RTRIM()` from the right. Brackets make the spaces visible:

```sql Stray spaces in the raw CRM export
SELECT lead_id,
       '[' || full_name || ']'        AS original,
       '[' || TRIM(full_name) || ']'  AS trimmed,
       LOWER(TRIM(full_name))         AS normalized
FROM raw_leads
LIMIT 8;
```

`TRIM()` does not touch spaces in the middle. In SQLite you can also pass the characters to strip:
`TRIM('--sale--', '-')` returns `sale`, and `LTRIM('007', '0')` returns `7`.

## Extracting parts: SUBSTR and INSTR

`SUBSTR(text, start, length)` returns part of a value. Positions start at **1**. Leave out the length to take
everything to the end:

| Expression | Result |
|---|---|
| `SUBSTR('Brightcart', 1, 6)` | `Bright` |
| `SUBSTR('Brightcart', 7)` | `cart` |
| `SUBSTR('Brightcart', -4)` | `cart` (SQLite: negative start counts from the end) |

`INSTR(text, search)` returns the position of the first occurrence of `search`, or 0 if it is absent.
`INSTR('krishna.mehta1@gmail.com', '@')` is 15.

Combine them to split an email at the `@`. Read nested functions from the inside out: find the `@`, then take
everything after it (or before it):

```sql Splitting an email address
SELECT email,
       SUBSTR(email, 1, INSTR(email, '@') - 1) AS mailbox,
       SUBSTR(email, INSTR(email, '@') + 1)    AS email_domain
FROM customers
WHERE email IS NOT NULL
LIMIT 10;
```

This is the column the CRM team needs. Once you learn [GROUP BY](../04-aggregation/02-group-by.html), counting
customers per `email_domain` is one more line.

## Cleaning characters: REPLACE

`REPLACE(text, find, replacement)` swaps every occurrence of `find`. Replacing with `''` deletes it. Phone numbers
in `raw_leads` come in many formats; nesting `REPLACE` strips the punctuation:

```sql Phone numbers down to digits
SELECT lead_id,
       phone,
       REPLACE(REPLACE(REPLACE(REPLACE(phone, ' ', ''), '-', ''), '(', ''), ')', '') AS phone_digits
FROM raw_leads
WHERE phone <> ''
LIMIT 10;
```

`(+91) 98451 49479` becomes `+919845149479` and `92795-85841` becomes `9279585841`. Each `REPLACE` handles one
character; the innermost runs first. The `raw_leads` export gets a full cleanup in
[Cleaning and standardizing text](../09-data-cleaning/02-cleaning-text.html).

> [!tip] Use functions in WHERE too
> Any function can appear in a filter: `WHERE LOWER(TRIM(city)) = 'bengaluru'` matches `' Bengaluru'`,
> `'BENGALURU'` and `'Bengaluru'` alike. On large tables, a function wrapped around a column can stop the database
> from using an index on it; [Writing index-friendly queries](../13-performance/03-sargable-queries.html) covers
> the trade-off.

## Dialect differences

String functions are where databases differ most. The ones you will trip over:

| Task | SQLite | PostgreSQL | SQL Server | MySQL |
|---|---|---|---|---|
| Concatenate | `a \|\| b`, `concat()` | `a \|\| b`, `concat()` | `a + b`, `CONCAT()` | `CONCAT()` |
| Characters | `length()` | `length()`, `char_length()` | `LEN()` (ignores trailing spaces) | `CHAR_LENGTH()` |
| Find position | `instr(text, search)` | `strpos(text, search)`, `position(search IN text)` | `CHARINDEX(search, text)` | `INSTR(text, search)`, `LOCATE(search, text)` |
| Substring | `substr(t, start, len)` | `substr()`, `substring()` | `SUBSTRING(t, start, len)` (length required) | `SUBSTRING()`, `SUBSTR()` |
| Left / right part | `substr(t, 1, n)`, `substr(t, -n)` | `left()`, `right()` | `LEFT()`, `RIGHT()` | `LEFT()`, `RIGHT()` |

> [!dialect] Traps when you switch databases
> In **MySQL**, `||` means logical OR unless the `PIPES_AS_CONCAT` SQL mode is on, and `LENGTH()` counts
> **bytes**: `LENGTH('₹')` is 3 in UTF-8, so use `CHAR_LENGTH()` for characters. MySQL's `CONCAT()` returns NULL
> if any argument is NULL; its `CONCAT_WS()` skips NULLs. In **SQL Server**, `CONCAT()` treats NULL as an empty
> string, but `+` returns NULL; `LEN()` ignores trailing spaces; and `CHARINDEX` takes the search text **first**.
> In **PostgreSQL**, `concat()` and `concat_ws()` skip NULLs, like SQLite.

```postgres
SELECT first_name || ' ' || last_name           AS full_name,
       split_part(email, '@', 2)                AS email_domain
FROM customers;
```

```tsql
SELECT first_name + ' ' + last_name                         AS full_name,
       SUBSTRING(email, CHARINDEX('@', email) + 1, LEN(email)) AS email_domain
FROM customers;
```

```mysql
SELECT CONCAT(first_name, ' ', last_name)       AS full_name,
       SUBSTRING_INDEX(email, '@', -1)          AS email_domain
FROM customers;
```

## Practice

```exercise
title: Mailing list for Pune
ordered: false
Return the `customer_id` and a column `full_name` (first name, one space, last name) for every customer who lives
in **Pune**.
--- hint
Join the pieces with `||` and a `' '` in the middle, then filter on `city`.
--- starter
SELECT customer_id, first_name, last_name
FROM customers
WHERE city = 'Pune'
--- solution
SELECT customer_id,
       first_name || ' ' || last_name AS full_name
FROM customers
WHERE city = 'Pune';
--- explain
Neither name column allows NULL, so `||` is safe here. `concat(first_name, ' ', last_name)` gives the same result.
```

```exercise
title: Email providers in Kochi
ordered: false
Return the `customer_id`, `email` and a column `email_domain` (everything after the `@`) for every customer in
**Kochi** who has an email address.
--- hint
`INSTR(email, '@')` gives the position of the `@`; `SUBSTR(email, that_position + 1)` returns the rest. Exclude
missing emails with `IS NOT NULL`.
--- starter
SELECT customer_id, email
FROM customers
WHERE city = 'Kochi'
--- solution
SELECT customer_id,
       email,
       SUBSTR(email, INSTR(email, '@') + 1) AS email_domain
FROM customers
WHERE city = 'Kochi'
  AND email IS NOT NULL;
--- explain
Read it from the inside out: `INSTR` finds the `@`, `+ 1` steps past it, and `SUBSTR` without a length takes the
rest of the value.
```

```exercise
title: Lead phone numbers as digits
ordered: false
For every lead in `raw_leads` whose `phone` is **not an empty string**, return `lead_id`, `phone`, a column
`phone_digits` with every space, hyphen, opening parenthesis, closing parenthesis and plus sign removed, and a
column `digit_count` with the length of `phone_digits`.
--- hint
Nest five `REPLACE` calls, one per character, each replacing with `''`. Then wrap the whole expression in
`LENGTH()` for the second column.
--- solution
SELECT lead_id,
       phone,
       REPLACE(REPLACE(REPLACE(REPLACE(REPLACE(phone, ' ', ''), '-', ''), '(', ''), ')', ''), '+', '') AS phone_digits,
       LENGTH(REPLACE(REPLACE(REPLACE(REPLACE(REPLACE(phone, ' ', ''), '-', ''), '(', ''), ')', ''), '+', '')) AS digit_count
FROM raw_leads
WHERE phone <> '';
--- explain
After cleaning, numbers with a country code have 12 digits (`91` plus 10) and numbers without one have 10, which
is the first clue for standardizing them later.
```

## Check your understanding

```check
`email` is NULL for customer 2. What does `first_name || ' ' || email` return for that customer in SQLite?
- [ ] `Aadhya ` (the name and a space)
- [x] NULL
- [ ] `Aadhya NULL`
- [ ] An error
> With `||`, any NULL piece makes the whole result NULL. `concat()` would skip the NULL and return `Aadhya `.
```

```check
What does `SUBSTR('BC-2025-0042', INSTR('BC-2025-0042', '-') + 1, 4)` return?
- [ ] `BC-2`
- [x] `2025`
- [ ] `-202`
- [ ] `0042`
> `INSTR` finds the first `-` at position 3, so `SUBSTR` starts at 4 and takes 4 characters: `2025`.
```

```check
You move a query from SQLite to MySQL. Which line needs to change to keep the same meaning?
- [ ] `UPPER(city)`
- [ ] `REPLACE(phone, ' ', '')`
- [x] `first_name || ' ' || last_name`
- [ ] `TRIM(full_name)`
> In MySQL's default mode, `||` is logical OR, so the expression returns 0 or 1 instead of a name. Use
> `CONCAT(first_name, ' ', last_name)`. `UPPER`, `REPLACE` and `TRIM` work the same way in both.
```

## Key takeaways

- `||` joins text but returns NULL if any piece is NULL; SQLite's `concat()` and `concat_ws()` skip NULLs.
- `LOWER(TRIM(x))` is the standard normalization before comparing text from different sources.
- `SUBSTR` positions start at 1; `INSTR` returns 0 when the search text is absent.
- `REPLACE(x, find, '')` deletes characters; nest it to remove several.
- Function names and NULL handling differ by database; check `||`, `LENGTH` and `CONCAT` when you switch.
