---
title: Finding and removing duplicates
minutes: 35
job: CRM exports, form submissions and repeated data loads all create duplicate records, and before you count customers or leads you find them, decide which copy wins, and keep exactly one.
objectives:
  - Find duplicate keys with GROUP BY and HAVING COUNT(*) > 1 on a normalized key
  - Explain why DISTINCT does not remove near-duplicates
  - Keep the latest record per key with ROW_NUMBER and a deterministic ORDER BY
  - Fill gaps in the surviving record from older copies, and delete duplicates safely
review: Normalize the matching key, find duplicates with GROUP BY key HAVING COUNT(*) > 1, then keep one row per key with ROW_NUMBER() OVER (PARTITION BY key ORDER BY latest DESC, id DESC) = 1.
---

Marketing wants to email every lead in `raw_leads` once. The table has 296 rows, but profiling showed only 216
distinct email addresses once case is ignored. Sending to every row would hit some people five times. You need to
decide what makes two rows "the same lead", find the copies, and keep the best one.

## Decide the matching key

Duplicates are rarely identical rows. Here every row has its own `lead_id`, and copies of the same person differ in
name spacing, email case, phone format, city spelling and date. `DISTINCT` compares whole rows, so it removes
nothing:

```sql DISTINCT does not see near-duplicates
SELECT COUNT(*) AS distinct_rows
FROM (
  SELECT DISTINCT LOWER(TRIM(full_name)), LOWER(email), phone, city, created_at, source, deal_value
  FROM raw_leads
);
```

Still 296. You need a **key**: the column, or normalized expression, that identifies one real-world lead. Email is
the strongest candidate, after `LOWER(TRIM(...))`, because an address belongs to one person. Names are weaker: two
different people can share a name.

## Find duplicates with GROUP BY and HAVING

Group by the key and keep groups with more than one row:

```sql Emails that appear more than once
SELECT LOWER(TRIM(email)) AS email_key,
       COUNT(*)           AS copies,
       MIN(lead_id)       AS first_lead_id,
       MAX(lead_id)       AS last_lead_id
FROM raw_leads
WHERE email IS NOT NULL
GROUP BY LOWER(TRIM(email))
HAVING COUNT(*) > 1
ORDER BY copies DESC, email_key
LIMIT 10;
```

Forty addresses are duplicated, one of them five times. To size the problem in a single row:

```sql How many rows are surplus copies?
SELECT COUNT(*)                                AS rows_with_email,
       COUNT(DISTINCT LOWER(TRIM(email)))      AS distinct_emails,
       COUNT(*) - COUNT(DISTINCT LOWER(TRIM(email))) AS surplus_rows
FROM raw_leads
WHERE email IS NOT NULL;
```

52 rows are extra copies. To inspect one group in full, join back or filter on the key:

```sql All copies of one lead
SELECT lead_id, full_name, email, phone, city, created_at, source, deal_value
FROM raw_leads
WHERE LOWER(TRIM(email)) = 'sara.iyer@example.com'
ORDER BY lead_id;
```

The five rows disagree on city and deal value. Which one is "right" is a business rule, and the usual rule is: the
most recent record wins.

## Keep the latest copy with ROW_NUMBER

Number the rows inside each key, newest first, and keep row 1. "Newest" needs a real date, so the query reuses
the date parsing from the parsing lesson (compact `instr` month lookup).

```sql One row per email, latest record wins
WITH parsed AS (
  SELECT lead_id, full_name, email, city, deal_value,
         LOWER(TRIM(email)) AS email_key,
         CASE
           WHEN created_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]' THEN created_at
           WHEN created_at GLOB '[0-9][0-9][0-9][0-9]/[0-9][0-9]/[0-9][0-9]' THEN REPLACE(created_at, '/', '-')
           WHEN created_at GLOB '[0-9][0-9]/[0-9][0-9]/[0-9][0-9][0-9][0-9]'
             THEN substr(created_at, 7, 4) || '-' || substr(created_at, 4, 2) || '-' || substr(created_at, 1, 2)
           WHEN created_at GLOB '[0-9][0-9]-[A-Z][a-z][a-z]-[0-9][0-9][0-9][0-9]'
             THEN substr(created_at, 8, 4) || '-' ||
                  printf('%02d', (instr('JanFebMarAprMayJunJulAugSepOctNovDec', substr(created_at, 4, 3)) + 2) / 3)
                  || '-' || substr(created_at, 1, 2)
         END AS created_date
  FROM raw_leads
  WHERE email IS NOT NULL
),
ranked AS (
  SELECT *,
         ROW_NUMBER() OVER (PARTITION BY email_key ORDER BY created_date DESC, lead_id DESC) AS rn
  FROM parsed
)
SELECT lead_id, email_key, TRIM(full_name) AS full_name, created_date, city, deal_value
FROM ranked
WHERE rn = 1
ORDER BY email_key
LIMIT 10;
```

216 rows survive, one per address. `lead_id DESC` is the tie-breaker: if two copies share a date, the one loaded
last wins, and the result is the same on every run.

> [!mistake] Deduplicating with an ORDER BY that has ties
> `ROW_NUMBER() OVER (PARTITION BY email_key ORDER BY created_date DESC)` picks arbitrarily between copies created
> on the same day. The "kept" record can change between runs, so a count stays the same while names, cities and
> deal values quietly change in the report. Always finish the `ORDER BY` with a unique column.

## Leads without an email

28 leads have no email, so they cannot join an email group. You have two honest options: keep each of them as its
own lead, or match them on a weaker key such as the normalized name, and flag those matches for review. A common
pattern is a fallback key:

```sql Fallback key: email, else name
SELECT COUNT(*) AS total_rows,
       COUNT(DISTINCT COALESCE(LOWER(TRIM(email)), 'name:' || LOWER(TRIM(full_name)))) AS distinct_leads
FROM raw_leads;
```

244 distinct leads: 216 email keys plus 28 name keys. The `'name:'` prefix keeps a name key from ever colliding with
an email key. Some of those 28 names also appear on rows that do have an email (Gaurav Mukherjee, for example);
merging them is a judgment call to agree with marketing, not something to do silently.

## Fill gaps from older copies

Suppose the most recently loaded copy wins. For ira.fernandes@example.com that is lead 235, whose `deal_value` is
an empty string, while the older lead 13 says `'₹264,000'`. Keeping only row 1 throws that information away. A window over the same partition can take, for each column, the newest **non-missing** value:
sort missing values last, then take the first.

```sql Latest non-missing deal value per lead
WITH ranked AS (
  SELECT lead_id, LOWER(TRIM(email)) AS email_key, deal_value,
         ROW_NUMBER() OVER (PARTITION BY LOWER(TRIM(email)) ORDER BY lead_id DESC) AS rn,
         FIRST_VALUE(deal_value) OVER (
           PARTITION BY LOWER(TRIM(email))
           ORDER BY (deal_value IS NULL OR deal_value IN ('', 'N/A')), lead_id DESC
         ) AS best_deal_value
  FROM raw_leads
  WHERE email IS NOT NULL
)
SELECT email_key, lead_id AS kept_lead_id, deal_value AS kept_deal_value, best_deal_value
FROM ranked
WHERE rn = 1
  AND email_key IN ('sara.iyer@example.com', 'ira.fernandes@example.com', 'harsh.ali@example.com');
```

The expression `(deal_value IS NULL OR deal_value IN ('', 'N/A'))` is 0 for a real value and 1 for a missing one,
so real values sort first. (This example uses `lead_id` as the recency order to keep it short.) This is called
**survivorship**: one surviving record, with each field taken by an agreed rule.

## Removing duplicates from a table

Analysts usually dedupe in a query or view and leave the raw table alone. When you do need to delete, select the
`lead_id`s of every copy except the keeper, then delete those ids. Run the `SELECT` first and check the count.

```sql Delete surplus copies (on this page's copy of the database)
WITH ranked AS (
  SELECT lead_id,
         ROW_NUMBER() OVER (PARTITION BY LOWER(TRIM(email)) ORDER BY lead_id DESC) AS rn
  FROM raw_leads
  WHERE email IS NOT NULL
)
DELETE FROM raw_leads
WHERE lead_id IN (SELECT lead_id FROM ranked WHERE rn > 1);

SELECT COUNT(*) AS rows_left,
       COUNT(DISTINCT LOWER(TRIM(email))) AS distinct_emails,
       COUNT(*) - COUNT(email) AS rows_without_email
FROM raw_leads;
```

296 - 52 = 244 rows remain: 216 with a unique email and the 28 without one, which the `WHERE email IS NOT NULL`
left untouched on purpose.

> [!dialect] Deleting duplicates in other databases
> SQL Server lets you delete straight through a CTE. PostgreSQL usually deletes by key with `USING`. MySQL 8 does
> not allow deleting from a CTE, so use a join to a derived table. In every database, wrap the delete in a
> transaction and compare row counts before committing.

```tsql
WITH ranked AS (
  SELECT ROW_NUMBER() OVER (PARTITION BY LOWER(TRIM(email)) ORDER BY lead_id DESC) AS rn
  FROM raw_leads
  WHERE email IS NOT NULL
)
DELETE FROM ranked WHERE rn > 1;
```

```postgres
DELETE FROM raw_leads r
USING (
  SELECT lead_id,
         ROW_NUMBER() OVER (PARTITION BY LOWER(TRIM(email)) ORDER BY lead_id DESC) AS rn
  FROM raw_leads
  WHERE email IS NOT NULL
) d
WHERE r.lead_id = d.lead_id
  AND d.rn > 1;
```

## Practice

```exercise
title: Duplicated email addresses
ordered: true
Return every normalized email (`LOWER(TRIM(email))`) that appears on more than one lead, with `email_key` and
`copies`. Ignore NULL emails. Sort by `copies` descending, then `email_key`.
--- hint
`GROUP BY LOWER(TRIM(email))` with `HAVING COUNT(*) > 1`, and filter out NULL emails in `WHERE`.
--- starter
SELECT email, COUNT(*) AS copies
FROM raw_leads
GROUP BY email
HAVING COUNT(*) > 1;
--- solution
SELECT LOWER(TRIM(email)) AS email_key,
       COUNT(*)           AS copies
FROM raw_leads
WHERE email IS NOT NULL
GROUP BY LOWER(TRIM(email))
HAVING COUNT(*) > 1
ORDER BY copies DESC, email_key;
--- explain
The starter groups on the raw email, so `'SAI.DESAI@EXAMPLE.COM'` and `'sai.desai@example.com'` stay separate and
it also returns a NULL group. Normalizing the key finds all 40 duplicated addresses.
```

```exercise
title: Keep the most recently loaded copy
ordered: false
Return one row per normalized email (ignore NULL emails), keeping the copy with the **highest** `lead_id`. Return
`email_key` and `lead_id`.
--- hint
`ROW_NUMBER() OVER (PARTITION BY LOWER(TRIM(email)) ORDER BY lead_id DESC)` in a CTE, then `WHERE rn = 1`. (A
`GROUP BY` with `MAX(lead_id)` also works for this simple case.)
--- solution
WITH ranked AS (
  SELECT LOWER(TRIM(email)) AS email_key, lead_id,
         ROW_NUMBER() OVER (PARTITION BY LOWER(TRIM(email)) ORDER BY lead_id DESC) AS rn
  FROM raw_leads
  WHERE email IS NOT NULL
)
SELECT email_key, lead_id
FROM ranked
WHERE rn = 1;
--- explain
216 rows, one per address. `GROUP BY ... MAX(lead_id)` gives the same ids, but ROW_NUMBER extends to keeping every
column of the winning row, which MAX alone cannot do.
```

```exercise
title: Latest lead per email by real date
ordered: false
Parse `created_at` (all four formats) to an ISO `created_date`. Then return one row per normalized email (ignore NULL
emails) for the copy with the latest `created_date`, breaking ties by the higher `lead_id`. Return `email_key`,
`lead_id`, `created_date` and `city_clean`: the city trimmed and lowercased, with `'bangalore'` mapped to
`'bengaluru'` and `'bombay'` to `'mumbai'`.
--- hint
Combine three earlier steps: the date-parsing CASE in a CTE, `ROW_NUMBER() OVER (PARTITION BY email_key ORDER BY
created_date DESC, lead_id DESC)`, and the city CASE from the text-cleaning lesson in the final SELECT.
--- solution
WITH parsed AS (
  SELECT lead_id, city,
         LOWER(TRIM(email)) AS email_key,
         CASE
           WHEN created_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]' THEN created_at
           WHEN created_at GLOB '[0-9][0-9][0-9][0-9]/[0-9][0-9]/[0-9][0-9]' THEN REPLACE(created_at, '/', '-')
           WHEN created_at GLOB '[0-9][0-9]/[0-9][0-9]/[0-9][0-9][0-9][0-9]'
             THEN substr(created_at, 7, 4) || '-' || substr(created_at, 4, 2) || '-' || substr(created_at, 1, 2)
           WHEN created_at GLOB '[0-9][0-9]-[A-Z][a-z][a-z]-[0-9][0-9][0-9][0-9]'
             THEN substr(created_at, 8, 4) || '-' ||
                  printf('%02d', (instr('JanFebMarAprMayJunJulAugSepOctNovDec', substr(created_at, 4, 3)) + 2) / 3)
                  || '-' || substr(created_at, 1, 2)
         END AS created_date
  FROM raw_leads
  WHERE email IS NOT NULL
),
ranked AS (
  SELECT *,
         ROW_NUMBER() OVER (PARTITION BY email_key ORDER BY created_date DESC, lead_id DESC) AS rn
  FROM parsed
)
SELECT email_key, lead_id, created_date,
       CASE LOWER(TRIM(city))
         WHEN 'bangalore' THEN 'bengaluru'
         WHEN 'bombay'    THEN 'mumbai'
         ELSE LOWER(TRIM(city))
       END AS city_clean
FROM ranked
WHERE rn = 1;
--- explain
Sorting by the raw `created_at` text would pick the "latest" copy alphabetically. Parsing first makes "latest"
mean latest in time; for sara.iyer@example.com that is lead 209 from 14 November 2025.
```

## Check your understanding

```check
Two rows describe the same customer but differ only in email case (`A@X.COM` vs `a@x.com`). What does `SELECT DISTINCT * FROM leads` do with them?
- [ ] Keeps one, because DISTINCT ignores case
- [x] Keeps both, because the rows are not identical
- [ ] Removes both
- [ ] Raises an error
> DISTINCT compares whole rows, value by value, and in SQLite text comparison is case-sensitive. Even a different id column alone would keep both. Deduplicate on a normalized key instead.
```

```check
Which query lists keys that occur more than once?
- [ ] `SELECT email FROM leads WHERE COUNT(*) > 1 GROUP BY email;`
- [x] `SELECT LOWER(TRIM(email)) FROM leads GROUP BY LOWER(TRIM(email)) HAVING COUNT(*) > 1;`
- [ ] `SELECT DISTINCT email FROM leads HAVING COUNT(*) > 1;`
- [ ] `SELECT email, ROW_NUMBER() OVER (PARTITION BY email) FROM leads WHERE ROW_NUMBER() > 1;`
> Conditions on aggregates go in HAVING, after GROUP BY. Aggregates are not allowed in WHERE, the DISTINCT version collapses everything into a single group, and window functions cannot be used in WHERE.
```

```check
You keep `ROW_NUMBER() OVER (PARTITION BY email_key ORDER BY created_date DESC) = 1`. Two copies have the same
`created_date`. What happens?
- [ ] Both are kept
- [ ] Neither is kept
- [x] One is kept, but which one is not guaranteed and can change between runs
- [ ] The query fails
> ROW_NUMBER always numbers ties differently, so exactly one gets 1, but the choice between tied rows is arbitrary. Add a unique tie-breaker such as `lead_id DESC`.
```

## Key takeaways

- Decide the matching key first and normalize it (`LOWER(TRIM(email))`); `DISTINCT` will not catch near-duplicates.
- `GROUP BY key HAVING COUNT(*) > 1` finds duplicates; `COUNT(*) - COUNT(DISTINCT key)` sizes the problem.
- `ROW_NUMBER() OVER (PARTITION BY key ORDER BY recency DESC, id DESC) = 1` keeps one deterministic winner.
- Fill gaps from older copies by agreed rules, and delete only after checking the rows you will remove.
