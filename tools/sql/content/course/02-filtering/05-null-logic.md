---
title: NULL and three-valued logic
minutes: 35
job: Missing values are everywhere in real data (no email, no discount code, no rating yet), and filters that ignore NULL silently drop rows from a report without any error.
objectives:
  - Test for missing values with IS NULL and IS NOT NULL instead of = and <>
  - Evaluate AND, OR and NOT when one side is unknown, using three-valued logic
  - Write NULL-safe "not equal" filters with OR IS NULL, IS NOT (SQLite) or IS DISTINCT FROM
  - Predict what NULL does to arithmetic and string concatenation
review: A comparison with NULL is unknown, not true or false, and WHERE keeps only true rows; test missing values with IS NULL, and remember that <> silently drops NULL rows.
---

Finance asks: "How many orders did **not** use the DIWALI10 code?" There are 2,957 orders and 124 used DIWALI10,
so the answer should be 2,833. Write the obvious query, `WHERE discount_code <> 'DIWALI10'`, and you get 374.
Nothing errors, and the number is off by more than 2,400. The cause is NULL, and this lesson is about thinking
clearly when values are missing.

## What NULL means

NULL is a marker for "no value here": unknown, not applicable or not recorded. It is **not** zero, not an empty
string and not the text `'NULL'`. In Brightcart's data:

- `customers.email` is NULL when the customer did not give one.
- `orders.discount_code` is NULL when no code was used.
- `employees.termination_date` is NULL while the person still works here.
- `employees.performance_rating` is NULL for people hired too recently to be rated.

## IS NULL and IS NOT NULL

To find missing values, use `IS NULL`:

```sql Customers without an email address
SELECT customer_id, first_name, phone
FROM customers
WHERE email IS NULL
LIMIT 10;
```

And `IS NOT NULL` for rows that have a value:

```sql Employees who have a performance rating
SELECT employee_id, first_name, performance_rating
FROM employees
WHERE performance_rating IS NOT NULL
LIMIT 10;
```

## Why = NULL never matches

`email = NULL` asks "is this email equal to an unknown value?" The honest answer is "unknown", for every row,
including rows where email is missing. Compare the two counts:

```sql Two ways to count missing emails
SELECT
  (SELECT COUNT(*) FROM customers WHERE email = NULL)  AS using_equals,
  (SELECT COUNT(*) FROM customers WHERE email IS NULL) AS using_is_null;
```

`using_equals` is 0 and `using_is_null` is 26. SQLite accepts `= NULL` without complaint, and so do most
databases, which is why this bug survives code review.

> [!mistake] Writing = NULL or <> NULL
> `WHERE email = NULL` and `WHERE email <> NULL` both return zero rows, always. Use `IS NULL` and `IS NOT NULL`.
> The same applies inside `CASE` and joins: any `=` against NULL is unknown.

## Three-valued logic

Because comparisons with NULL produce **unknown**, SQL conditions have three possible results: true, false and
unknown. `WHERE` keeps a row only when its condition is **true**; false and unknown are both dropped.

`AND`, `OR` and `NOT` extend to unknown in a way that makes sense if you read unknown as "could be either":

| A | B | A AND B | A OR B |
|---|---|---|---|
| true | unknown | unknown | true |
| false | unknown | false | unknown |
| unknown | unknown | unknown | unknown |

- `false AND unknown` is false: whatever the unknown is, the `AND` fails.
- `true OR unknown` is true: whatever the unknown is, the `OR` succeeds.
- `NOT unknown` is still unknown.

You can see this directly. SQLite shows true as 1, false as 0 and unknown as NULL:

```sql Three-valued logic in action
SELECT
  NULL = NULL  AS null_equals_null,
  1 = NULL     AS one_equals_null,
  NULL AND 0   AS null_and_false,
  NULL AND 1   AS null_and_true,
  NULL OR 1    AS null_or_true,
  NULL OR 0    AS null_or_false,
  NOT NULL     AS not_null;
```

Even `NULL = NULL` is unknown: two missing values are not known to be equal.

## The <> trap

Back to the finance question. For an order with no code, `discount_code <> 'DIWALI10'` becomes
`NULL <> 'DIWALI10'`, which is unknown, so the row is dropped. Only the 374 orders that used some **other** code
survive.

```sql Wrong: drops every order without a code
SELECT COUNT(*) AS orders
FROM orders
WHERE discount_code <> 'DIWALI10';
```

The fix is to say explicitly that a missing code also counts as "not DIWALI10":

```sql Right: include the NULLs explicitly
SELECT COUNT(*) AS orders
FROM orders
WHERE discount_code <> 'DIWALI10'
   OR discount_code IS NULL;
```

2,833, as expected. The same trap hits `NOT (col = x)`, `NOT IN` (see [IN and BETWEEN](03-in-and-between.html))
and `NOT LIKE`.

> [!tip] Ask "what happens to the NULLs?"
> Every time you write `<>`, `NOT`, `NOT IN` or `NOT LIKE` on a column that allows NULL, decide whether the
> missing rows belong in the answer. Check the schema: in Brightcart, `discount_code`, `email`, `brand`, `gender`,
> `store_id` and `utm_source` all allow NULL.

## NULL-safe comparison: IS NOT and IS DISTINCT FROM

Writing `OR col IS NULL` every time is clumsy. The SQL standard has a comparison that treats NULL as an ordinary
value: `IS DISTINCT FROM` (not equal, NULL-safe) and `IS NOT DISTINCT FROM` (equal, NULL-safe). SQLite also has
the shorter `IS` and `IS NOT`, which do the same thing:

```sql SQLite: IS NOT compares NULL safely
SELECT COUNT(*) AS orders
FROM orders
WHERE discount_code IS NOT 'DIWALI10';
```

| Expression | `NULL` vs `'DIWALI10'` | `NULL` vs `NULL` |
|---|---|---|
| `a <> b` | unknown | unknown |
| `a IS NOT b` / `a IS DISTINCT FROM b` | true | false |
| `a = b` | unknown | unknown |
| `a IS b` / `a IS NOT DISTINCT FROM b` | false | true |

> [!dialect] NULL-safe comparison by database
> `IS DISTINCT FROM` works in PostgreSQL, in SQL Server 2022 and later, and in SQLite 3.39 and later.
> SQLite's `IS` / `IS NOT` work with any value, while PostgreSQL's `IS` only accepts `NULL`, `TRUE`, `FALSE` or
> `UNKNOWN` on the right. MySQL does not support `IS DISTINCT FROM`; it has the NULL-safe equality operator
> `<=>`, so "not equal, NULL-safe" is `NOT (a <=> b)`. The `OR col IS NULL` form works everywhere.

```postgres
SELECT COUNT(*) FROM orders WHERE discount_code IS DISTINCT FROM 'DIWALI10';
```

```mysql
SELECT COUNT(*) FROM orders WHERE NOT (discount_code <=> 'DIWALI10');
```

## NULL in arithmetic and text

Any arithmetic with NULL gives NULL, and so does joining text with `||`. One missing piece makes the whole result
missing:

```sql NULL spreads through expressions
SELECT
  customer_id,
  email,
  first_name || ' <' || email || '>' AS contact_line,
  referred_by + 0 AS referred_by_plus_zero
FROM customers
WHERE customer_id IN (1, 2, 3)
ORDER BY customer_id;
```

Customer 2 has no email, so the whole `contact_line` is NULL, not "Aadhya <>". You will replace NULLs with a
default value using `COALESCE` in [COALESCE, NULLIF and friends](../03-functions/04-null-functions.html).

## Empty string is not NULL

An empty string `''` is a real value of length zero, and `IS NULL` does not find it. The `raw_leads` export has
no NULL phone numbers, but 32 phones are empty strings:

```sql NULL and empty strings are different
SELECT
  SUM(phone IS NULL) AS null_phones,
  SUM(phone = '')    AS empty_phones
FROM raw_leads;
```

(`phone IS NULL` evaluates to 1 or 0 per row in SQLite, so `SUM` counts the true rows; you will learn this
pattern properly in [Conditional aggregation](../04-aggregation/04-conditional-aggregation.html).) When you mean
"no phone", test both: `WHERE phone IS NULL OR phone = ''`.

> [!dialect] Oracle treats '' as NULL
> PostgreSQL, SQL Server, MySQL and SQLite keep `''` and NULL distinct. Oracle stores an empty string as NULL, so
> `WHERE phone = ''` never matches there and `IS NULL` finds both.

## Practice

```exercise
title: Employees not yet rated
ordered: false
Return the `employee_id`, `first_name` and `hire_date` of every employee who has **no** performance rating.
--- hint
Missing values are found with `IS NULL`, never `= NULL`.
--- starter
SELECT employee_id, first_name, hire_date
FROM employees
WHERE performance_rating = NULL
--- solution
SELECT employee_id, first_name, hire_date
FROM employees
WHERE performance_rating IS NULL;
--- explain
`performance_rating = NULL` is unknown for every row, so it returns nothing. `IS NULL` is the test for missing values.
```

```exercise
title: Orders that did not use WELCOME5
ordered: false
Return one row with one column, `orders`: the number of orders that did **not** use the discount code
**WELCOME5**. Orders with no discount code at all count as not using it.
--- hint
`discount_code <> 'WELCOME5'` drops the orders whose code is NULL. Add `OR discount_code IS NULL`, or use
SQLite's `IS NOT`.
--- starter
SELECT COUNT(*) AS orders
FROM orders
WHERE discount_code <> 'WELCOME5'
--- solution
SELECT COUNT(*) AS orders
FROM orders
WHERE discount_code <> 'WELCOME5'
   OR discount_code IS NULL;
--- explain
The starter returns only orders that used some other code (366). Including the orders with no code gives 2,825,
which is all 2,957 orders minus the 132 that used WELCOME5.
```

```exercise
title: Current employees who are not recorded as male
ordered: false
Return the `employee_id`, `first_name` and `last_name` of every **current** employee (no termination date) whose
`gender` is **not 'M'**. Employees who did not disclose their gender (NULL) must be included.
--- hint
Two conditions joined by `AND`: `termination_date IS NULL`, and a parenthesized NULL-safe "not M" test such as
`(gender <> 'M' OR gender IS NULL)`.
--- solution
SELECT employee_id, first_name, last_name
FROM employees
WHERE termination_date IS NULL
  AND (gender <> 'M' OR gender IS NULL);
--- explain
`gender <> 'M'` alone drops the employees with NULL gender. The parentheses matter: without them, `AND` would bind
first and former employees with NULL gender would sneak in.
```

## Check your understanding

```check
What does `WHERE NULL = NULL` keep?
- [ ] Every row, because NULL equals NULL
- [x] No rows, because the comparison is unknown
- [ ] Only rows that contain at least one NULL
- [ ] It raises an error
> Comparing two unknowns cannot be proven true, so the result is unknown and `WHERE` drops every row. Use `IS NULL`
> to test for a missing value, or `IS NOT DISTINCT FROM` (`IS` in SQLite) to compare two values NULL-safely.
```

```check
`gender` is 'F', 'M' or NULL. What does `WHERE NOT (gender = 'M')` return?
- [ ] Every employee who is not recorded as male, including NULL
- [x] Only employees with gender 'F'
- [ ] Only employees with gender NULL
- [ ] No rows
> For a NULL gender, `gender = 'M'` is unknown and `NOT unknown` is still unknown, so the row is dropped. Only the
> 'F' rows make the condition true.
```

```check
`a` is 5 and `b` is NULL. Which expression evaluates to **true**?
- [ ] `a > 1 AND b > 1`
- [x] `a > 1 OR b > 1`
- [ ] `NOT (b > 1)`
- [ ] `a + b > 1`
> `true OR unknown` is true. `true AND unknown` is unknown, `NOT unknown` is unknown, and `5 + NULL` is NULL, so
> `NULL > 1` is unknown too.
```

## Key takeaways

- NULL means "no value"; it is not 0, not `''` and not equal to anything, including another NULL.
- Use `IS NULL` / `IS NOT NULL`; `= NULL` and `<> NULL` never match.
- `WHERE` keeps only true rows. `<>`, `NOT`, `NOT IN` and `NOT LIKE` silently drop NULL rows.
- NULL-safe comparison: `OR col IS NULL` everywhere, `IS DISTINCT FROM` in PostgreSQL, SQL Server 2022+ and
  SQLite, `IS NOT` in SQLite, `NOT (a <=> b)` in MySQL.
- Arithmetic and `||` with NULL produce NULL.
