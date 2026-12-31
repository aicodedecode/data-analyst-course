---
title: Profiling a new dataset
minutes: 30
job: Before you build anything on a new extract, such as a CRM export, a vendor file or a table someone just added, you spend twenty minutes profiling it so its problems surface before they reach a dashboard.
objectives:
  - Measure row counts, key uniqueness and missing values (NULL and empty string) per column
  - Use distinct counts and normalized distinct counts to reveal spelling variants
  - Read MIN, MAX and LENGTH profiles to spot mixed formats in text columns
  - Build value-frequency tables with counts and percentages
review: Profile before you analyze. Count rows and distinct keys, count NULLs and empty strings per column, compare COUNT(DISTINCT col) with COUNT(DISTINCT LOWER(TRIM(col))), and look at MIN, MAX, LENGTH and value frequencies.
---

Sales operations sends you a CRM export, `raw_leads`, and asks: "How many leads did we get per city and source
this year, and what is the pipeline worth?" You could write that query in two minutes. It would be wrong, because
you have not yet looked at what is in the table. Profiling is the short, systematic look that tells you what needs
cleaning before any number leaves your desk.

## Step 1: size and key

Start with how many rows there are and whether the supposed key is unique.

```sql Row count and key uniqueness
SELECT COUNT(*)                AS total_rows,
       COUNT(DISTINCT lead_id) AS distinct_lead_ids,
       COUNT(DISTINCT email)   AS distinct_emails_as_stored
FROM raw_leads;
```

296 rows and 296 distinct `lead_id` values, so the technical key is unique. But only 227 distinct emails: either
many leads have no email, or the same person appears more than once. Both turn out to be true, and the next steps
separate them.

## Step 2: missing values, NULL and empty

`COUNT(column)` counts non-NULL values, so `COUNT(*) - COUNT(column)` is the number of NULLs. Exports also use the
**empty string** `''` for "missing", and `COUNT` counts those as present. Check both.

```sql Missing values per column
SELECT COUNT(*)                         AS total_rows,
       COUNT(*) - COUNT(email)          AS email_null,
       COUNT(*) - COUNT(phone)          AS phone_null,
       SUM(phone = '')                  AS phone_empty,
       COUNT(*) - COUNT(source)         AS source_null,
       COUNT(*) - COUNT(deal_value)     AS deal_value_null,
       SUM(deal_value = '')             AS deal_value_empty,
       SUM(deal_value = 'N/A')          AS deal_value_na
FROM raw_leads;
```

`SUM(condition)` works because a comparison returns 1 or 0 in SQLite (a NULL comparison gives NULL, which `SUM`
skips). The phone column has no NULLs at all, yet 32 phones are empty. And `deal_value` has three different
spellings of "missing": NULL, `''` and `'N/A'`, 154 rows in total, more than half the table.

> [!mistake] Trusting COUNT(column) to measure completeness
> `COUNT(phone)` returns 296 here, which reads as "every lead has a phone". Thirty-two of those values are `''`.
> Always check for empty strings, whitespace-only strings (`TRIM(col) = ''`) and placeholder text such as `'N/A'`,
> `'-'` or `'unknown'` next to the NULL count.

## Step 3: distinct counts reveal variants

Comparing the raw distinct count with the count after normalizing case and spaces shows how much inconsistency a
column holds.

```sql Raw versus normalized distinct values
SELECT COUNT(DISTINCT city)               AS cities_as_stored,
       COUNT(DISTINCT LOWER(TRIM(city)))   AS cities_normalized,
       COUNT(DISTINCT source)              AS sources_as_stored,
       COUNT(DISTINCT LOWER(TRIM(source))) AS sources_normalized
FROM raw_leads;
```

52 stored spellings collapse to 18 once case and spaces are removed, and the 18 still include both `bangalore` and
`bengaluru`, `bombay` and `mumbai`. A "leads per city" chart on the raw column would have 52 bars.
`COUNT(DISTINCT ...)` ignores NULL, so `source` also has a NULL group not counted here.

## Step 4: MIN, MAX and LENGTH expose formats

On a text column, `MIN` and `MAX` sort alphabetically. For ISO dates that is chronological, so a strange minimum
is a strong hint that the formats are mixed. `LENGTH` profiles do the same for codes and phone numbers.

```sql Range and length profile
SELECT MIN(created_at)          AS min_created_at,
       MAX(created_at)          AS max_created_at,
       MIN(LENGTH(created_at))  AS min_len_created_at,
       MAX(LENGTH(created_at))  AS max_len_created_at,
       MIN(LENGTH(phone))       AS min_len_phone,
       MAX(LENGTH(phone))       AS max_len_phone
FROM raw_leads;
```

The "earliest" date is `'01-Apr-2025'` and the "latest" `'31/10/2025'`: neither is a real boundary, so `created_at`
holds several formats. Phone lengths run from 0 to 17 characters for what should be a 10-digit number.

Grouping by length shows the patterns behind those numbers, with one example of each:

```sql Phone formats by length
SELECT LENGTH(phone) AS phone_length,
       COUNT(*)      AS leads,
       MIN(phone)    AS example
FROM raw_leads
GROUP BY LENGTH(phone)
ORDER BY phone_length;
```

Five shapes: empty, 10 digits, `98451-49479`, `+91 9998337444` and `(+91) 98451 49479`. Each needs a rule in the
text cleaning lesson.

## Step 5: value frequencies

For any low-cardinality column, a frequency table with percentages is the single most useful profile. It shows
the variants, the NULLs and how much each matters.

```sql Frequency of source labels
SELECT source,
       COUNT(*) AS leads,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct
FROM raw_leads
GROUP BY source
ORDER BY leads DESC;
```

`'LinkedIn'` and `'linkedin '` (with a trailing space) are the same channel split in two, as are `'Website'` and
`'website'`, and 19% of leads have no source. Run the same query on `city`, and on any status or category column
you meet.

You can also classify values by pattern to profile a column you cannot simply list. SQLite's `GLOB` is
case-sensitive and uses `*`, `?` and `[0-9]`-style character classes:

```sql Date formats in created_at
SELECT CASE
         WHEN created_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]' THEN 'YYYY-MM-DD'
         WHEN created_at GLOB '[0-9][0-9][0-9][0-9]/[0-9][0-9]/[0-9][0-9]' THEN 'YYYY/MM/DD'
         WHEN created_at GLOB '[0-9][0-9]/[0-9][0-9]/[0-9][0-9][0-9][0-9]' THEN 'DD/MM/YYYY or MM/DD/YYYY'
         WHEN created_at GLOB '[0-9][0-9]-[A-Z][a-z][a-z]-[0-9][0-9][0-9][0-9]' THEN 'DD-Mon-YYYY'
         ELSE 'other'
       END AS date_format,
       COUNT(*) AS leads,
       MIN(created_at) AS example
FROM raw_leads
GROUP BY date_format
ORDER BY leads DESC;
```

Four formats and no `'other'` rows, which means the parsing lesson can handle every row with four rules.

> [!dialect] Listing columns and types
> In SQLite, `SELECT name, type FROM pragma_table_info('raw_leads');` lists the columns and `typeof(col)` shows the
> storage type of each value. PostgreSQL and SQL Server use `information_schema.columns`, and PostgreSQL's
> `pg_typeof(col)` is the closest match to `typeof`. In SQL Server, `GLOB` does not exist; `LIKE '[0-9][0-9]%'`
> supports character classes there, while PostgreSQL uses regular expressions (`created_at ~ '^\d{4}-\d{2}-\d{2}$'`).

```postgres
SELECT column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_name = 'raw_leads'
ORDER BY ordinal_position;
```

> [!job] Write the profile down
> Keep the profile queries and a few lines of findings ("deal_value: 52% missing in three spellings") with the
> analysis. When a stakeholder asks why your lead count differs from the CRM screen, that note is your answer.

## Practice

```exercise
title: Completeness of contact fields
ordered: false
Return one row with `total_rows`, `email_missing` (rows where `email` is NULL), `phone_missing` (rows where
`phone` is NULL or an empty string) and `contactable` (rows with a non-NULL email **or** a non-empty phone).
--- hint
`COUNT(*) - COUNT(email)` counts NULLs. For phone use `SUM(phone IS NULL OR phone = '')`. For `contactable`, sum
a condition combining both with OR.
--- starter
SELECT COUNT(*) AS total_rows
FROM raw_leads;
--- solution
SELECT COUNT(*)                                        AS total_rows,
       COUNT(*) - COUNT(email)                         AS email_missing,
       SUM(phone IS NULL OR phone = '')                AS phone_missing,
       SUM(email IS NOT NULL OR (phone IS NOT NULL AND phone <> '')) AS contactable
FROM raw_leads;
--- explain
Empty strings must be treated as missing for phone. A lead is contactable if either channel is usable, so the
conditions are combined with OR inside one SUM.
```

```exercise
title: City spelling variants
ordered: true
For each normalized city (`LOWER(TRIM(city))`), return `city_key`, `variants` (the number of distinct raw
spellings of `city`) and `leads`. Return only city keys with **more than one** raw spelling, sorted by `variants`
descending, then `city_key`.
--- hint
Group by `LOWER(TRIM(city))`, count `DISTINCT city`, and filter groups with `HAVING`.
--- solution
SELECT LOWER(TRIM(city))    AS city_key,
       COUNT(DISTINCT city) AS variants,
       COUNT(*)             AS leads
FROM raw_leads
GROUP BY LOWER(TRIM(city))
HAVING COUNT(DISTINCT city) > 1
ORDER BY variants DESC, city_key;
--- explain
Grouping by the normalized value and counting raw spellings shows which cities are split by case and stray spaces.
Bangalore and Bengaluru still appear as separate keys; mapping synonyms needs a CASE rule, covered next lesson.
```

```exercise
title: Deal value shapes
ordered: true
Classify every `deal_value` into one of these labels and count the rows in each: `'null'` (NULL), `'empty'` (`''`),
`'n/a'` (exactly `'N/A'`), `'rupee'` (starts with `₹`), `'k suffix'` (ends with `k`), and `'digits'` (anything else).
Return `shape` and `leads`, sorted by `leads` descending, then `shape`.
--- hint
A `CASE` with the NULL test first (`WHEN deal_value IS NULL`), then `= ''`, `= 'N/A'`, `LIKE '₹%'`, `LIKE '%k'`, and
`ELSE 'digits'`. Group by the CASE result.
--- solution
SELECT CASE
         WHEN deal_value IS NULL  THEN 'null'
         WHEN deal_value = ''     THEN 'empty'
         WHEN deal_value = 'N/A'  THEN 'n/a'
         WHEN deal_value LIKE '₹%' THEN 'rupee'
         WHEN deal_value LIKE '%k' THEN 'k suffix'
         ELSE 'digits'
       END AS shape,
       COUNT(*) AS leads
FROM raw_leads
GROUP BY shape
ORDER BY leads DESC, shape;
--- explain
Six shapes of roughly 50 rows each. Only the 'digits' rows can be cast to a number as they are, which is why the
numbers-from-text lesson needs a rule per shape.
```

## Check your understanding

```check
A column has 300 rows: 20 NULL, 30 `''` and 250 real values. What does `COUNT(column)` return?
- [ ] 250
- [x] 280
- [ ] 300
- [ ] 270
> COUNT(column) skips only NULL. The 30 empty strings are non-NULL values and are counted, which is why you check `= ''` separately.
```

```check
`COUNT(DISTINCT city)` is 52 and `COUNT(DISTINCT LOWER(TRIM(city)))` is 18. What does that tell you?
- [ ] There are 52 different cities
- [x] Many cities are stored in several spellings that differ only by case or surrounding spaces
- [ ] 34 rows have a NULL city
- [ ] The column needs to be cast to a number
> Normalizing case and spaces merged 52 spellings into 18 keys, so the raw column would split each city into several groups. Synonyms like Bombay and Mumbai can remain even after this step.
```

```check
`MIN(created_at)` on a text column returns `'01-Apr-2025'`. What is the most likely explanation?
- [ ] The first lead was created on 1 April 2025
- [x] The column holds dates in more than one format, and text sorts character by character
- [ ] MIN does not work on text columns
- [ ] The column contains NULLs
> MIN on text compares character by character, so '01-...' sorts before '2025-...'. A minimum that is not a plausible earliest date is a sign of mixed formats.
```

## Key takeaways

- Count rows and distinct keys first; then NULLs, empty strings and placeholders per column.
- Compare raw and normalized distinct counts to measure inconsistency.
- `MIN`, `MAX` and `LENGTH` on text quickly expose mixed formats.
- Frequency tables with percentages show variants and how much each one matters.
