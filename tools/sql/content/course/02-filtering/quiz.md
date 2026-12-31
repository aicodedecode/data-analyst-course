---
title: "Module quiz: Filtering rows"
---

Twelve questions on everything in this module. Several show a query a colleague wrote; read it the way the
database would, not the way the author intended.

```check
`order_date` holds values like `2025-06-30 19:12:44`. Which filter returns every order placed in **June 2025**?
- [ ] `WHERE order_date BETWEEN '2025-06-01' AND '2025-06-30'`
- [x] `WHERE order_date >= '2025-06-01' AND order_date < '2025-07-01'`
- [ ] `WHERE order_date >= '2025-06-01' AND order_date <= '2025-06-30'`
- [ ] `WHERE order_date LIKE '2025-6%'`
> The half-open range covers all of 30 June whatever the time. `BETWEEN` and `<=` stop at midnight at the start of
> 30 June. The `LIKE` pattern fails because the month is stored with a leading zero (`2025-06`).
```

```check
A colleague wants South-region orders that were cancelled or returned, and writes:

    WHERE region = 'South' AND status = 'Cancelled' OR status = 'Returned'

What does the query actually return?
- [ ] Exactly what the colleague wanted
- [x] South cancellations plus returned orders from every region
- [ ] Only orders that are both cancelled and returned
- [ ] An error, because AND and OR cannot be mixed
> `AND` binds before `OR`, so this reads `(South AND Cancelled) OR Returned`. Wrap the status test in parentheses,
> or write `status IN ('Cancelled', 'Returned')`.
```

```check
Which filter keeps products that are **neither** Books **nor** Grocery?
- [ ] `WHERE category <> 'Books' OR category <> 'Grocery'`
- [x] `WHERE category NOT IN ('Books', 'Grocery')`
- [ ] `WHERE NOT category = 'Books' OR category = 'Grocery'`
- [ ] `WHERE category NOT LIKE 'Books' OR 'Grocery'`
> `NOT IN` expands to `<> 'Books' AND <> 'Grocery'` (and `category` never contains NULL). The first option keeps
> every product. In the third, `NOT` applies only to the first comparison, so Grocery products are kept. In the last,
> `'Grocery'` stands alone as a value instead of being compared with `category`, so it never tests the column.
```

```check
`referred_by` is NULL for customers who signed up on their own. What does this return?

    SELECT COUNT(*) FROM customers
    WHERE customer_id NOT IN (SELECT referred_by FROM customers);

- [ ] The number of customers who have never referred anyone
- [ ] The number of customers who signed up on their own
- [x] 0
- [ ] An error
> The subquery's list contains NULL, so `customer_id <> NULL` is unknown for every row and `NOT IN` can never be
> true. Add `WHERE referred_by IS NOT NULL` inside the subquery, or use `NOT EXISTS`.
```

```check
Online orders have `store_id` NULL. How many of them does `WHERE store_id NOT IN (1, 2)` return?
- [x] None of them
- [ ] All of them
- [ ] Only those placed after store 2 opened
- [ ] It depends on whether the list is sorted
> For a NULL `store_id`, `NULL <> 1` is unknown, so the row is dropped. Add `OR store_id IS NULL` if online orders
> belong in the answer.
```

```check
Which value does `LIKE '%Tea%'` match that you probably did **not** want when looking for tea products?
- [ ] `Chaiwala Assam Tea 500g`
- [x] `Teakwood Study Table`
- [ ] `Annapurna Green Tea 100 bags`
- [ ] None, because `%` only matches whole words
> `%...%` matches the text anywhere, including inside a word. Use `'% Tea %' OR '% Tea'` (with spaces) for a whole
> word, and always look at the distinct values a pattern keeps.
```

```check
In SQLite, `WHERE product_name LIKE 'orbit%'` finds the Orbit products. Which statement is true?
- [ ] LIKE is case-insensitive in every database
- [x] In PostgreSQL the same query finds nothing; use ILIKE or LOWER()
- [ ] In SQLite, LIKE is case-insensitive for every alphabet, including accented letters
- [ ] GLOB is the case-insensitive version of LIKE in SQLite
> SQLite's `LIKE` ignores case only for the ASCII letters A to Z. PostgreSQL's `LIKE` is case-sensitive and offers
> `ILIKE`. `GLOB` is SQLite's case-**sensitive** pattern operator.
```

```check
You need promo codes that contain a literal underscore, such as `SAVE_10`, in SQLite. Which filter is correct?
- [ ] `WHERE code LIKE '%_%'`
- [x] `WHERE code LIKE '%\_%' ESCAPE '\'`
- [ ] `WHERE code GLOB '%_%'`
- [ ] `WHERE code LIKE '%\_%'` (no ESCAPE clause)
> In `LIKE`, `_` is a wildcard for any one character, so `'%_%'` matches every non-empty code. SQLite has no
> default escape character, so the backslash only works with `ESCAPE '\'`. In `GLOB`, `%` and `_` are ordinary
> characters, so that pattern matches only the exact text `%_%`.
```

```check
`b` is NULL. Which expression is **true**?
- [ ] `b = NULL`
- [ ] `b <> 5`
- [x] `b IS NULL OR b > 5`
- [ ] `NOT (b = 5)`
> `b IS NULL` is true, and `true OR unknown` is true. `b = NULL`, `b <> 5` and `b = 5` are all unknown, and `NOT
> unknown` is still unknown.
```

```check
Finance wants the number of orders that did **not** use code DIWALI10, counting orders with no code. In SQLite,
which filter is correct?
- [ ] `WHERE discount_code <> 'DIWALI10'`
- [ ] `WHERE NOT discount_code = 'DIWALI10'`
- [x] `WHERE discount_code IS NOT 'DIWALI10'`
- [ ] `WHERE discount_code != 'DIWALI10'`
> `IS NOT` is SQLite's NULL-safe not-equal, so orders with a NULL code count as different. `<>`, `!=` and
> `NOT ... =` all evaluate to unknown for NULL codes and drop them. The portable spelling is
> `discount_code <> 'DIWALI10' OR discount_code IS NULL`.
```

```check
What does `BETWEEN 1000 AND 500` return for `unit_price` values from 100 to 30,000?
- [ ] Prices from 500 to 1000
- [x] Nothing
- [ ] Prices below 500 or above 1000
- [ ] An error, because the bounds are in the wrong order
> `BETWEEN low AND high` means `>= low AND <= high`. No price is at least 1000 and at most 500, so no row matches.
> SQL does not swap the bounds for you (PostgreSQL's `BETWEEN SYMMETRIC` does).
```

```check
The `raw_leads` export has phones that are NULL in some systems and empty strings `''` in others. Which filter
finds every lead with **no usable phone**?
- [ ] `WHERE phone IS NULL`
- [ ] `WHERE phone = ''`
- [x] `WHERE phone IS NULL OR phone = ''`
- [ ] `WHERE phone = NULL OR phone = ''`
> An empty string is a real value, so `IS NULL` misses it, and `= ''` misses true NULLs. You need both tests.
> `phone = NULL` never matches anything.
```
