---
title: "Module quiz: Data cleaning"
---

Questions on profiling, cleaning text, parsing dates, numbers stored as text, deduplication and data quality checks.

```check
You profile a `phone` column: `COUNT(*)` is 296, `COUNT(phone)` is 296. What can you conclude?
- [ ] Every row has a usable phone number
- [x] No phone is NULL, but some may still be empty strings or placeholders
- [ ] The column has 296 distinct phone numbers
- [ ] The column is the table's primary key
> COUNT(column) only skips NULL. Empty strings, spaces and text like 'N/A' are counted as present, so check them separately (in raw_leads, 32 phones are '').
```

```check
Which profile query best reveals that a `city` column stores the same city in several spellings?
- [ ] `SELECT COUNT(*) FROM leads WHERE city IS NULL;`
- [ ] `SELECT MAX(LENGTH(city)) FROM leads;`
- [x] `SELECT COUNT(DISTINCT city), COUNT(DISTINCT LOWER(TRIM(city))) FROM leads;`
- [ ] `SELECT COUNT(city) FROM leads;`
> A large gap between the raw and the normalized distinct counts means many values differ only by case or spaces. Synonyms such as Bombay and Mumbai need a separate CASE mapping on top.
```

```check
What does this return for the value `' bangalore '`?

    CASE LOWER(TRIM(city))
      WHEN 'bangalore' THEN 'Bengaluru'
      WHEN 'bombay'    THEN 'Mumbai'
    END

- [x] `'Bengaluru'`
- [ ] `' bangalore '`
- [ ] NULL
- [ ] `'bangalore'`
> TRIM and LOWER turn the value into 'bangalore', which matches the first branch. The danger in this CASE is the missing ELSE: every city other than the two listed would become NULL.
```

```check
In SQLite, `WHERE city = 'Pune'` misses rows stored as `'PUNE'`. The same query in a default SQL Server installation finds them. Why?
- [ ] SQL Server trims values automatically
- [x] SQL Server's default collation is usually case-insensitive; SQLite's `=` is case-sensitive
- [ ] SQLite does not support text comparison
- [ ] SQL Server converts all text to uppercase on insert
> Collation controls text comparison. Normalizing both sides with LOWER(TRIM(...)) gives the same result in every database.
```

```check
`created_at` contains `'24/11/2025'`. Which expression converts it to ISO `'2025-11-24'` in SQLite?
- [ ] `date('24/11/2025')`
- [ ] `substr(created_at, 1, 4) || '-' || substr(created_at, 6, 2) || '-' || substr(created_at, 9, 2)`
- [x] `substr(created_at, 7, 4) || '-' || substr(created_at, 4, 2) || '-' || substr(created_at, 1, 2)`
- [ ] `REPLACE(created_at, '/', '-')`
> Year is at positions 7 to 10, month 4 to 5 and day 1 to 2. date() returns NULL for non-ISO text, the second option assumes the year comes first, and REPLACE gives '24-11-2025', still not ISO.
```

```check
A column of `NN/NN/YYYY` dates has values where the first part goes up to 31 and the second never exceeds 12. A colleague parses it as month first. What happens?
- [ ] Every row fails to parse and returns NULL
- [x] Rows with a first part of 13 or more fail, and the rest parse into wrong but valid-looking dates
- [ ] The dates come out correct, because SQLite detects the order
- [ ] Only the year is wrong
> '24/11/2025' would become month 24 and fail a `date(x) = x` check, but '01/08/2025' becomes 8 January, a valid date in the wrong month. Settle the day order from the data before writing the rule.
```

```check
In SQLite, `SUM(deal_value)` over the values `'100000'`, `'₹50,000'` and `'20k'` returns what?
- [ ] 170000
- [x] 100020
- [ ] An error
- [ ] NULL
> SQLite converts text using its leading numeric part: '100000' is 100000, '₹50,000' is 0 (it starts with ₹) and '20k' is 20. The total is silently wrong, which is why you strip, check the pattern and cast explicitly.
```

```check
Why should `'N/A'` in a deal value column become NULL rather than 0?
- [ ] NULL sorts first
- [ ] SUM fails on zeros
- [x] Unknown is not zero: a 0 would lower averages and inflate the count of deals with a value, while aggregates skip NULL
- [ ] SQLite cannot store 0 in a text column
> Treating missing as zero changes AVG, MIN and COUNT(column). NULL keeps unknowns out of every aggregate.
```

```check
Leads are duplicated by email. Which query keeps exactly one, deterministic row per normalized email, the latest by `created_date`?
- [ ] `SELECT DISTINCT * FROM leads;`
- [ ] `SELECT * FROM leads GROUP BY LOWER(TRIM(email));`
- [ ] Keep `RANK() OVER (PARTITION BY LOWER(TRIM(email)) ORDER BY created_date DESC) = 1`
- [x] Keep `ROW_NUMBER() OVER (PARTITION BY LOWER(TRIM(email)) ORDER BY created_date DESC, lead_id DESC) = 1`
> ROW_NUMBER with a unique tie-breaker gives one repeatable winner. DISTINCT keeps rows that differ in any column, SELECT * with GROUP BY returns arbitrary values in SQLite and fails in most other databases, and RANK keeps every copy tied on the latest date.
```

```check
A scheduler fails the job whenever a check query returns any rows. Which check behaves correctly when the data is healthy?
- [ ] `SELECT COUNT(*) AS orphans FROM orders o LEFT JOIN customers c ON c.customer_id = o.customer_id WHERE c.customer_id IS NULL;`
- [x] `SELECT o.order_id FROM orders o LEFT JOIN customers c ON c.customer_id = o.customer_id WHERE c.customer_id IS NULL;`
- [ ] `SELECT o.order_id FROM orders o JOIN customers c ON c.customer_id = o.customer_id;`
- [ ] `SELECT COUNT(DISTINCT customer_id) FROM orders;`
> The second returns the orphaned orders and nothing when every order has a customer. A COUNT always returns one row, so the first would fail every day. The other two list healthy data.
```

```check
A check for valid discounts is written `WHERE discount < 0 OR discount >= 1`. What does it miss?
- [ ] Discounts of exactly 0
- [x] Rows where discount is NULL
- [ ] Discounts of exactly 1
- [ ] Nothing
> Comparisons with NULL are unknown, so WHERE drops those rows. A completeness rule needs `OR discount IS NULL`. Exactly 1 is caught by `>= 1`, and 0 is a valid discount.
```

```check
Monthly revenue in a report should add up to the yearly total computed directly from `order_items`. Which condition is the right reconciliation test?
- [ ] `WHERE sum_of_months <> direct_total`
- [x] `WHERE abs(sum_of_months - direct_total) > 0.01`
- [ ] `WHERE sum_of_months = direct_total`
- [ ] `WHERE ROUND(sum_of_months) > ROUND(direct_total)`
> Floating-point sums of the same values in a different order can differ in the last digits, so exact inequality raises false alarms. A small tolerance catches real gaps; the last option ignores shortfalls in one direction.
```
