---
title: CRM lead data cleaning
summary: Brightcart's B2B sales team exported its 2025 leads from an old CRM before moving to a new one, and the file is a mess - stray spaces, mixed case, phone numbers in five formats, dates in four formats, deal values typed as text, inconsistent source labels and duplicate leads. You will profile the export, standardize every column with SQL string and date functions, parse amounts, remove duplicates by normalized email, add validity flags, and hand over one clean table with a short data-quality report.
tables: [raw_leads]
skills: [data profiling, string functions, CASE, date parsing, window functions, deduplication]
level: Intermediate
---

## The brief

**Stakeholder:** Kavya Reddy, Sales Operations Manager, who owns the CRM migration.

**The question:** "The new CRM goes live next month and I do not want to import garbage. Clean the lead export so
every lead appears once, with a usable email or phone, a proper date and a numeric deal value. Then tell me how bad
the old data was, how many leads we really have, and which sources bring the most pipeline."

**Deadline:** the clean table and a one-page data-quality note before the import dry run on Wednesday.

**Cleaning rules agreed with Sales Ops** (use them in every task):

- Trim leading and trailing spaces from every text column.
- **Names** in title case: first letter of each word upper case, the rest lower case (`'  ira fernandes '` becomes
  `'Ira Fernandes'`).
- **Emails** in lower case. Email is the identity of a lead.
- **Phones** as the last 10 digits after removing spaces, hyphens, brackets and `+` (`'(+91) 98451 49479'` becomes
  `'9845149479'`). An empty phone becomes NULL. A valid Indian mobile number has 10 digits and starts with 6, 7, 8
  or 9.
- **Cities** in title case, with `Bangalore` mapped to `Bengaluru` and `Bombay` to `Mumbai`.
- **Dates** as ISO `YYYY-MM-DD`. The export mixes `YYYY-MM-DD`, `YYYY/MM/DD`, `DD/MM/YYYY` and `DD-Mon-YYYY`
  (`02-May-2025`). Slash dates that start with the day are day first: `13/11/2025` is 13 November.
- **Sources** mapped to `LinkedIn`, `Website`, `Referral` or `Trade Show`; anything missing becomes `Unknown`.
- **Deal values** as numbers in rupees: `'₹25,000'`, `'25000'` and `'25k'` all become 25000. `''`, `'N/A'` and NULL
  become NULL (unknown, not zero).
- **Duplicates:** leads with the same normalized email are one lead. Keep the most recent `created_at`, and if two
  rows share that date keep the higher `lead_id`. Leads without an email cannot be matched and are all kept.

## The data

| Table | Grain | Used for |
|---|---|---|
| [raw_leads.csv](../data/raw_leads.csv) | one row per exported CRM record (duplicates included) | everything |

The whole database is also available as one SQLite file: [course.sqlite](../assets/db/course.sqlite).

Every column in `raw_leads` is TEXT, including `created_at` and `deal_value`, because the old CRM stored whatever
the sales rep typed. Look at the raw rows before you change anything:

```sql A first look at the raw export
SELECT lead_id,
       '[' || full_name || ']' AS full_name_brackets,
       email, phone,
       '[' || city || ']' AS city_brackets,
       created_at, source, deal_value
FROM raw_leads
LIMIT 15;
```

Wrapping a value in brackets makes leading and trailing spaces visible; `'[  Gaurav Wang ]'` would look like an
ordinary name without them. NULL shows as NULL even inside the brackets, because `'[' || NULL` is NULL.

Never overwrite the raw table. Every task below reads `raw_leads` and builds the cleaned columns in a query, so you
can always compare the clean value with the original. In a real project you would save the final query as a view or
a new table.

> [!mistake] Treating blank, 'N/A' and NULL as different things
> `COUNT(deal_value)` counts the 52 empty strings and 51 `'N/A'` values as if they were real deal values, because
> only NULL is skipped. Decide what "missing" means for each column (here: NULL, `''` after trimming, or `'N/A'`)
> and test for all of them, or convert them to NULL first with `NULLIF(trim(col), '')`.

## Tasks

Work through the tasks in order. Tasks 1 and 2 measure the problems, tasks 3 to 7 fix one column each, and tasks 8
to 10 deduplicate and deliver.

```exercise
title: 1. Profile completeness
ordered: false
Return one row with `total_rows`, `missing_email` (NULL or blank after trimming), `missing_phone` (NULL or blank
after trimming), `missing_source` (NULL or blank after trimming), `missing_deal_value` (NULL, blank after trimming,
or `'N/A'`), `distinct_emails_raw` (distinct `email` values exactly as stored) and `distinct_emails_normalized`
(distinct emails after `lower(trim(email))`).
--- hint
Count conditionally with `SUM(CASE WHEN ... THEN 1 ELSE 0 END)`. `COUNT(DISTINCT expr)` ignores NULLs, which is what
you want for the two distinct counts.
--- starter
SELECT COUNT(*) AS total_rows,
       SUM(CASE WHEN email IS NULL THEN 1 ELSE 0 END) AS missing_email
FROM raw_leads;
--- solution
SELECT COUNT(*) AS total_rows,
       SUM(CASE WHEN email IS NULL OR trim(email) = '' THEN 1 ELSE 0 END) AS missing_email,
       SUM(CASE WHEN phone IS NULL OR trim(phone) = '' THEN 1 ELSE 0 END) AS missing_phone,
       SUM(CASE WHEN source IS NULL OR trim(source) = '' THEN 1 ELSE 0 END) AS missing_source,
       SUM(CASE WHEN deal_value IS NULL OR trim(deal_value) IN ('', 'N/A') THEN 1 ELSE 0 END) AS missing_deal_value,
       COUNT(DISTINCT email) AS distinct_emails_raw,
       COUNT(DISTINCT lower(trim(email))) AS distinct_emails_normalized
FROM raw_leads;
--- explain
Of 296 rows, 28 have no email, 32 have no phone, 56 have no source and 154 (more than half) have no usable deal value.
There are 227 distinct emails as stored but only 216 after lower-casing, so lower-casing merges 11 values that only looked different, and
the 268 rows with an email collapse to 216 people.
```

```exercise
title: 2. Measure the formatting problems
ordered: false
Return one row counting each kind of formatting problem: `untrimmed_names` (rows where `full_name` differs from
`trim(full_name)`), `names_not_two_words` (rows whose trimmed name does not match the pattern word, one space,
word), `mixed_case_emails` (non-NULL emails that differ from `lower(email)`), `untrimmed_cities` and
`untrimmed_sources` (non-NULL values that differ from their trimmed version).
--- hint
In SQLite `=` and `<>` on text are case-sensitive, so `email <> lower(email)` finds emails with any upper-case
letter. For the two-word check use `GLOB '[A-Za-z]* [A-Za-z]*'` together with `NOT GLOB '* * *'`; a comparison with
NULL is never true, so non-NULL is handled for you.
--- solution
SELECT SUM(CASE WHEN full_name <> trim(full_name) THEN 1 ELSE 0 END) AS untrimmed_names,
       SUM(CASE WHEN trim(full_name) GLOB '[A-Za-z]* [A-Za-z]*'
                 AND trim(full_name) NOT GLOB '* * *' THEN 0 ELSE 1 END) AS names_not_two_words,
       SUM(CASE WHEN email <> lower(email) THEN 1 ELSE 0 END) AS mixed_case_emails,
       SUM(CASE WHEN city <> trim(city) THEN 1 ELSE 0 END) AS untrimmed_cities,
       SUM(CASE WHEN source <> trim(source) THEN 1 ELSE 0 END) AS untrimmed_sources
FROM raw_leads;
--- explain
64 names have stray spaces, 47 emails contain capitals, 19 cities and 38 sources have stray spaces. Every name is
exactly two words, which matters: the title-case expression in task 3 splits on the single space and would be wrong
for a three-word name. Profiling first tells you which shortcuts are safe.
```

```exercise
title: 3. Standardize cities
ordered: true
Apply the city rule (trim, title case, `Bangalore` to `Bengaluru`, `Bombay` to `Mumbai`) to every raw row. Return
one row per cleaned `city` with `raw_spellings` (the number of distinct raw `city` values that map to it) and
`leads` (raw rows, before deduplication). Sort by `leads` descending, then `city`.
--- hint
Use `CASE lower(trim(city)) WHEN 'bangalore' THEN 'Bengaluru' WHEN 'bombay' THEN 'Mumbai' ELSE ... END`. Title case
for a one-word city is `upper(substr(x, 1, 1)) || lower(substr(x, 2))`. Compute it in a CTE, then group.
--- solution
WITH c AS (
  SELECT city AS raw_city,
         CASE lower(trim(city))
           WHEN 'bangalore' THEN 'Bengaluru'
           WHEN 'bombay' THEN 'Mumbai'
           ELSE upper(substr(trim(city), 1, 1)) || lower(substr(trim(city), 2))
         END AS city
  FROM raw_leads
)
SELECT city,
       COUNT(DISTINCT raw_city) AS raw_spellings,
       COUNT(*) AS leads
FROM c
GROUP BY city
ORDER BY leads DESC, city;
--- explain
52 raw spellings collapse into 16 cities. Bengaluru alone had five (`Bangalore`, `Bengaluru`, `BENGALURU`,
`bengaluru` and a leading-space version), and Mumbai had four. Without this step a "leads by city" chart would show
Bangalore and Bengaluru as two separate markets. The title-case shortcut works because every city here is one word;
check that before you reuse it.
```

```exercise
title: 4. Normalize and validate phone numbers
ordered: false
Strip spaces, hyphens, brackets and `+` from `phone`, keep the last 10 digits, and classify each raw row: `'Missing'`
when nothing is left, `'Valid'` when the result is 10 digits starting with 6, 7, 8 or 9, otherwise `'Invalid'`.
Return one row per `phone_status` with `leads` (raw rows).
--- hint
Nest `replace()`: `replace(replace(replace(replace(replace(phone, ' ', ''), '-', ''), '(', ''), ')', ''), '+', '')`.
`substr(x, -10)` takes the last 10 characters. Check the first character with `substr(clean, 1, 1) IN ('6', '7',
'8', '9')`, and check that the string has no non-digit left with `NOT GLOB '*[^0-9]*'`.
--- solution
WITH p AS (
  SELECT replace(replace(replace(replace(replace(phone, ' ', ''), '-', ''), '(', ''), ')', ''), '+', '') AS digits
  FROM raw_leads
),
c AS (
  SELECT CASE WHEN digits IS NULL OR digits = '' THEN NULL ELSE substr(digits, -10) END AS phone_clean
  FROM p
)
SELECT CASE
         WHEN phone_clean IS NULL THEN 'Missing'
         WHEN length(phone_clean) = 10
          AND phone_clean NOT GLOB '*[^0-9]*'
          AND substr(phone_clean, 1, 1) IN ('6', '7', '8', '9') THEN 'Valid'
         ELSE 'Invalid'
       END AS phone_status,
       COUNT(*) AS leads
FROM c
GROUP BY phone_status;
--- explain
The export used five formats (`9536075103`, `92795-85841`, `+91 9998337444`, `(+91) 96601 07418` and empty). After
stripping, 136 numbers had 12 digits with the `91` country code and 128 had 10; taking the last 10 digits handles
both. All 264 non-empty phones are valid and 32 are missing. Do not strip a leading `91` by pattern: a 10-digit
number such as `9135654309` legitimately starts with 91.
```

```exercise
title: 5. Parse four date formats
ordered: true
Convert `created_at` to an ISO date (`YYYY-MM-DD`) using the four formats in the brief. Return one row per
`created_month` (`'YYYY-MM'`, taken from the parsed date) with `leads` (raw rows) and `unparsed` (rows where the
parsed date is NULL or not a real date). Sort by `created_month`.
--- hint
Detect each format with `GLOB`, for example `created_at GLOB '[0-9][0-9]/[0-9][0-9]/[0-9][0-9][0-9][0-9]'`, and
rebuild it with `substr()`. For month names, `instr('JanFebMarAprMayJunJulAugSepOctNovDec', 'Mar')` returns 7, and
`(7 + 2) / 3` is 3. `date(x)` returns NULL when `x` is not a valid date, which makes a good test.
--- solution
WITH d AS (
  SELECT CASE
           WHEN created_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]' THEN created_at
           WHEN created_at GLOB '[0-9][0-9][0-9][0-9]/[0-9][0-9]/[0-9][0-9]' THEN replace(created_at, '/', '-')
           WHEN created_at GLOB '[0-9][0-9]/[0-9][0-9]/[0-9][0-9][0-9][0-9]'
             THEN substr(created_at, 7, 4) || '-' || substr(created_at, 4, 2) || '-' || substr(created_at, 1, 2)
           WHEN created_at GLOB '[0-9][0-9]-[A-Z][a-z][a-z]-[0-9][0-9][0-9][0-9]'
             THEN substr(created_at, 8, 4) || '-'
                  || printf('%02d', (instr('JanFebMarAprMayJunJulAugSepOctNovDec', substr(created_at, 4, 3)) + 2) / 3)
                  || '-' || substr(created_at, 1, 2)
         END AS created_date
  FROM raw_leads
)
SELECT strftime('%Y-%m', created_date) AS created_month,
       COUNT(*) AS leads,
       SUM(CASE WHEN date(created_date) IS NULL THEN 1 ELSE 0 END) AS unparsed
FROM d
GROUP BY created_month
ORDER BY created_month;
--- explain
All 296 dates parse into real 2025 dates (85 were ISO, 62 `YYYY/MM/DD`, 63 `DD/MM/YYYY`, 86 `DD-Mon-YYYY`), so every
month's `unparsed` is 0; if a format were missed, its rows would appear under a NULL month. Integer division makes
`(instr(...) + 2) / 3` an exact month number, and `printf('%02d', ...)` pads it to two digits so the result sorts and
compares as a date.
```

```exercise
title: 6. Parse deal values
ordered: false
Classify each raw `deal_value` as `'Missing'` (NULL, blank after trimming, or `'N/A'`), `'Thousands (k)'` (ends in
`k`), `'Rupee symbol'` (starts with `₹`) or `'Plain number'` (anything else), and parse it to a number with the rule
in the brief. Return one row per `value_format` with `leads` (raw rows) and `total_value` (sum of parsed values,
rounded to 2 decimals; NULL for Missing).
--- hint
Test for missing first, then `deal_value LIKE '%k'`, then `deal_value LIKE '₹%'`. Parse with
`CAST(replace(deal_value, 'k', '') AS REAL) * 1000` and `CAST(replace(replace(deal_value, '₹', ''), ',', '') AS REAL)`.
`SUM` of only NULLs is NULL.
--- solution
WITH v AS (
  SELECT CASE
           WHEN deal_value IS NULL OR trim(deal_value) IN ('', 'N/A') THEN 'Missing'
           WHEN deal_value LIKE '%k' THEN 'Thousands (k)'
           WHEN deal_value LIKE '₹%' THEN 'Rupee symbol'
           ELSE 'Plain number'
         END AS value_format,
         CASE
           WHEN deal_value IS NULL OR trim(deal_value) IN ('', 'N/A') THEN NULL
           WHEN deal_value LIKE '%k' THEN CAST(replace(deal_value, 'k', '') AS REAL) * 1000
           ELSE CAST(replace(replace(deal_value, '₹', ''), ',', '') AS REAL)
         END AS deal_value_num
  FROM raw_leads
)
SELECT value_format,
       COUNT(*) AS leads,
       ROUND(SUM(deal_value_num), 2) AS total_value
FROM v
GROUP BY value_format;
--- explain
Order matters in the CASE: the missing test runs first so `'N/A'` never reaches CAST. `CAST('₹25,000' AS REAL)` would
quietly return 0 instead of failing, which is why the symbol and commas are removed first; a silent 0 is worse than
an error because it looks like data. 142 raw rows carry a deal value and 154 are missing.
```

```exercise
title: 7. Map source labels
ordered: true
Apply the source rule (trim, case-insensitive match to `LinkedIn`, `Website`, `Referral`, `Trade Show`, everything
else including NULL to `Unknown`). Return one row per cleaned `source` with `leads` (raw rows). Sort by `leads`
descending, then `source`.
--- hint
`CASE lower(trim(source)) WHEN 'linkedin' THEN 'LinkedIn' ... ELSE 'Unknown' END`. A NULL source does not match any
WHEN, so it falls through to ELSE.
--- solution
SELECT CASE lower(trim(source))
         WHEN 'linkedin' THEN 'LinkedIn'
         WHEN 'website' THEN 'Website'
         WHEN 'referral' THEN 'Referral'
         WHEN 'trade show' THEN 'Trade Show'
         ELSE 'Unknown'
       END AS source,
       COUNT(*) AS leads
FROM raw_leads
GROUP BY 1
ORDER BY leads DESC, source;
--- explain
`'linkedin '` (lower case with a trailing space, 38 rows) and `'website'` (37 rows) are folded into the proper
labels, giving LinkedIn 85, Website 84, Unknown 56, Referral 41 and Trade Show 30 raw rows. Mapping to a fixed list,
rather than just changing case, guarantees the new CRM's picklist accepts every value.
```

```exercise
title: 8. Size the duplicate problem
ordered: false
Using the normalized email (`lower(trim(email))`), return one row with `emails_with_duplicates` (emails that appear on
more than one row), `duplicate_rows_to_remove` (rows beyond the first for those emails), `max_copies` (the most rows
any single email has) and `unique_leads_after_dedup` (unique emails plus rows with no email).
--- hint
Group by the normalized email in a CTE with `COUNT(*) AS copies`, excluding NULL emails. Rows to remove are
`SUM(copies - 1)`. For the last column, add the number of rows where `email IS NULL` with a scalar subquery.
--- solution
WITH e AS (
  SELECT lower(trim(email)) AS email, COUNT(*) AS copies
  FROM raw_leads
  WHERE email IS NOT NULL
  GROUP BY lower(trim(email))
)
SELECT SUM(CASE WHEN copies > 1 THEN 1 ELSE 0 END) AS emails_with_duplicates,
       SUM(copies - 1) AS duplicate_rows_to_remove,
       MAX(copies) AS max_copies,
       COUNT(*) + (SELECT COUNT(*) FROM raw_leads WHERE email IS NULL) AS unique_leads_after_dedup
FROM e;
--- explain
40 emails appear more than once, adding 52 surplus rows; one lead appears 5 times. After deduplication the export
holds 216 matched leads plus 28 without an email: 244 leads, not 296. Reporting 296 leads to the sales team would
overstate the pipeline by 21%.
```

```exercise
title: 9. Build the clean lead table
ordered: true
Combine tasks 3 to 8 into the final table. Return one row per lead after deduplication with `lead_id`, `full_name`
(trimmed, title case), `email` (lower case), `phone` (last 10 digits, NULL when missing), `city`, `created_date`
(ISO text), `source`, `deal_value` (number or NULL), `has_valid_email` (1 when the email is not NULL and matches
`LIKE '%_@_%._%'`, else 0) and `has_valid_phone` (1 when the phone is 10 digits starting with 6 to 9, else 0). Keep the
row the brief's duplicate rule selects. Sort by `lead_id`.
--- hint
Put every cleaned column in one CTE (`std`). In a second CTE add `ROW_NUMBER() OVER (PARTITION BY COALESCE(email,
'no-email-' || lead_id) ORDER BY created_date DESC, lead_id DESC)`; the COALESCE gives each email-less row its own
partition so it is always kept. Then keep `rn = 1`. Sort on the parsed ISO date, not the raw text.
--- solution
WITH std AS (
  SELECT lead_id,
         upper(substr(trim(full_name), 1, 1))
           || lower(substr(trim(full_name), 2, instr(trim(full_name), ' ') - 1))
           || upper(substr(trim(full_name), instr(trim(full_name), ' ') + 1, 1))
           || lower(substr(trim(full_name), instr(trim(full_name), ' ') + 2)) AS full_name,
         lower(trim(email)) AS email,
         NULLIF(substr(replace(replace(replace(replace(replace(phone, ' ', ''), '-', ''), '(', ''), ')', ''), '+', ''), -10), '') AS phone,
         CASE lower(trim(city))
           WHEN 'bangalore' THEN 'Bengaluru'
           WHEN 'bombay' THEN 'Mumbai'
           ELSE upper(substr(trim(city), 1, 1)) || lower(substr(trim(city), 2))
         END AS city,
         CASE
           WHEN created_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]' THEN created_at
           WHEN created_at GLOB '[0-9][0-9][0-9][0-9]/[0-9][0-9]/[0-9][0-9]' THEN replace(created_at, '/', '-')
           WHEN created_at GLOB '[0-9][0-9]/[0-9][0-9]/[0-9][0-9][0-9][0-9]'
             THEN substr(created_at, 7, 4) || '-' || substr(created_at, 4, 2) || '-' || substr(created_at, 1, 2)
           WHEN created_at GLOB '[0-9][0-9]-[A-Z][a-z][a-z]-[0-9][0-9][0-9][0-9]'
             THEN substr(created_at, 8, 4) || '-'
                  || printf('%02d', (instr('JanFebMarAprMayJunJulAugSepOctNovDec', substr(created_at, 4, 3)) + 2) / 3)
                  || '-' || substr(created_at, 1, 2)
         END AS created_date,
         CASE lower(trim(source))
           WHEN 'linkedin' THEN 'LinkedIn'
           WHEN 'website' THEN 'Website'
           WHEN 'referral' THEN 'Referral'
           WHEN 'trade show' THEN 'Trade Show'
           ELSE 'Unknown'
         END AS source,
         CASE
           WHEN deal_value IS NULL OR trim(deal_value) IN ('', 'N/A') THEN NULL
           WHEN deal_value LIKE '%k' THEN CAST(replace(deal_value, 'k', '') AS REAL) * 1000
           ELSE CAST(replace(replace(deal_value, '₹', ''), ',', '') AS REAL)
         END AS deal_value
  FROM raw_leads
),
ranked AS (
  SELECT *,
         ROW_NUMBER() OVER (PARTITION BY COALESCE(email, 'no-email-' || lead_id)
                            ORDER BY created_date DESC, lead_id DESC) AS rn
  FROM std
)
SELECT lead_id, full_name, email, phone, city, created_date, source, deal_value,
       CASE WHEN email LIKE '%_@_%._%' THEN 1 ELSE 0 END AS has_valid_email,
       CASE WHEN length(phone) = 10
             AND phone NOT GLOB '*[^0-9]*'
             AND substr(phone, 1, 1) IN ('6', '7', '8', '9') THEN 1 ELSE 0 END AS has_valid_phone
FROM ranked
WHERE rn = 1
ORDER BY lead_id;
--- explain
The result has 244 rows, one per lead. `NULLIF(..., '')` turns an empty phone into NULL in one step. `email LIKE ...`
is NULL when the email is NULL, and a CASE treats NULL as not true, so email-less leads get 0 without a separate
test. Ordering the window by `created_date` only works because the dates are ISO text by then; ordering by the raw
`created_at` would compare `'31/10/2025'` with `'2025-12-20'` as strings and keep the wrong row. In production, save
this query as a view (`CREATE VIEW clean_leads AS ...`) so the import always reads the latest rules.
```

```exercise
title: 10. Data-quality and pipeline summary by source
ordered: true
Sales Ops wants one table for the handover note. Using the clean, deduplicated leads from task 9, return one row per
`source` with `leads`, `contactable` (leads with a valid email or a valid phone), `with_deal_value` (leads whose
deal value is not NULL), `pipeline_value` (sum of deal values, rounded to 2 decimals) and `avg_deal_value` (average of
known deal values, rounded to 2 decimals). Sort by `pipeline_value` descending.
--- hint
Reuse the `std` and `ranked` CTEs from task 9 and add the two validity flags in a third CTE, then group by `source`.
`AVG` ignores NULLs, so it averages only known deal values, which is the correct reading of "unknown, not zero".
--- solution
WITH std AS (
  SELECT lead_id,
         lower(trim(email)) AS email,
         NULLIF(substr(replace(replace(replace(replace(replace(phone, ' ', ''), '-', ''), '(', ''), ')', ''), '+', ''), -10), '') AS phone,
         CASE
           WHEN created_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]' THEN created_at
           WHEN created_at GLOB '[0-9][0-9][0-9][0-9]/[0-9][0-9]/[0-9][0-9]' THEN replace(created_at, '/', '-')
           WHEN created_at GLOB '[0-9][0-9]/[0-9][0-9]/[0-9][0-9][0-9][0-9]'
             THEN substr(created_at, 7, 4) || '-' || substr(created_at, 4, 2) || '-' || substr(created_at, 1, 2)
           WHEN created_at GLOB '[0-9][0-9]-[A-Z][a-z][a-z]-[0-9][0-9][0-9][0-9]'
             THEN substr(created_at, 8, 4) || '-'
                  || printf('%02d', (instr('JanFebMarAprMayJunJulAugSepOctNovDec', substr(created_at, 4, 3)) + 2) / 3)
                  || '-' || substr(created_at, 1, 2)
         END AS created_date,
         CASE lower(trim(source))
           WHEN 'linkedin' THEN 'LinkedIn'
           WHEN 'website' THEN 'Website'
           WHEN 'referral' THEN 'Referral'
           WHEN 'trade show' THEN 'Trade Show'
           ELSE 'Unknown'
         END AS source,
         CASE
           WHEN deal_value IS NULL OR trim(deal_value) IN ('', 'N/A') THEN NULL
           WHEN deal_value LIKE '%k' THEN CAST(replace(deal_value, 'k', '') AS REAL) * 1000
           ELSE CAST(replace(replace(deal_value, '₹', ''), ',', '') AS REAL)
         END AS deal_value
  FROM raw_leads
),
ranked AS (
  SELECT *,
         ROW_NUMBER() OVER (PARTITION BY COALESCE(email, 'no-email-' || lead_id)
                            ORDER BY created_date DESC, lead_id DESC) AS rn
  FROM std
),
clean AS (
  SELECT source, deal_value,
         CASE WHEN email LIKE '%_@_%._%' THEN 1 ELSE 0 END AS has_valid_email,
         CASE WHEN length(phone) = 10
               AND phone NOT GLOB '*[^0-9]*'
               AND substr(phone, 1, 1) IN ('6', '7', '8', '9') THEN 1 ELSE 0 END AS has_valid_phone
  FROM ranked
  WHERE rn = 1
)
SELECT source,
       COUNT(*) AS leads,
       SUM(CASE WHEN has_valid_email = 1 OR has_valid_phone = 1 THEN 1 ELSE 0 END) AS contactable,
       COUNT(deal_value) AS with_deal_value,
       ROUND(SUM(deal_value), 2) AS pipeline_value,
       ROUND(AVG(deal_value), 2) AS avg_deal_value
FROM clean
GROUP BY source
ORDER BY pipeline_value DESC;
--- explain
LinkedIn brings the most leads and the most pipeline; Referral brings fewer leads but the highest average deal.
Treating missing deal values as 0 (`COALESCE(deal_value, 0)` inside AVG) would roughly halve every average and make
sources with patchy data look worse than they are.
```

Two checks a careful analyst runs before signing off. Both reuse the cleaning logic; run them and read the counts.

```sql Survivorship and possible unmatched duplicates
WITH std AS (
  SELECT lead_id,
         lower(trim(full_name)) AS name_key,
         lower(trim(email)) AS email,
         CASE
           WHEN deal_value IS NULL OR trim(deal_value) IN ('', 'N/A') THEN NULL
           WHEN deal_value LIKE '%k' THEN CAST(replace(deal_value, 'k', '') AS REAL) * 1000
           ELSE CAST(replace(replace(deal_value, '₹', ''), ',', '') AS REAL)
         END AS deal_value,
         CASE
           WHEN created_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]' THEN created_at
           WHEN created_at GLOB '[0-9][0-9][0-9][0-9]/[0-9][0-9]/[0-9][0-9]' THEN replace(created_at, '/', '-')
           WHEN created_at GLOB '[0-9][0-9]/[0-9][0-9]/[0-9][0-9][0-9][0-9]'
             THEN substr(created_at, 7, 4) || '-' || substr(created_at, 4, 2) || '-' || substr(created_at, 1, 2)
           ELSE substr(created_at, 8, 4) || '-'
                || printf('%02d', (instr('JanFebMarAprMayJunJulAugSepOctNovDec', substr(created_at, 4, 3)) + 2) / 3)
                || '-' || substr(created_at, 1, 2)
         END AS created_date
  FROM raw_leads
),
ranked AS (
  SELECT *,
         ROW_NUMBER() OVER (PARTITION BY COALESCE(email, 'no-email-' || lead_id)
                            ORDER BY created_date DESC, lead_id DESC) AS rn
  FROM std
)
SELECT
  (SELECT COUNT(*) FROM ranked AS k
   WHERE k.rn = 1 AND k.deal_value IS NULL
     AND EXISTS (SELECT 1 FROM ranked AS o
                 WHERE o.email = k.email AND o.rn > 1 AND o.deal_value IS NOT NULL)) AS kept_rows_losing_a_deal_value,
  (SELECT COUNT(*) FROM ranked AS k
   WHERE k.rn = 1 AND k.email IS NULL
     AND EXISTS (SELECT 1 FROM ranked AS o
                 WHERE o.name_key = k.name_key AND o.email IS NOT NULL)) AS emailless_leads_matching_a_named_lead;
```

The first count shows leads where "keep the latest row" threw away a deal value that an older copy had. The second
shows email-less leads whose name matches a lead that does have an email: possible duplicates that the email rule
cannot catch. A name alone is weak evidence (two people can share a name), so these go to Sales Ops for manual review
rather than being merged automatically.

## Findings to write up

These are the numbers the queries above return. The data-quality note should state each problem, its size, and the
rule that fixed it.

1. **The export overstates the lead count by 21%.** 296 rows hold 244 unique leads: 40 emails appear on more than one
   row (52 surplus rows, one email five times), and lower-casing the email merges 11 values that only looked different.
2. **Almost every column needed fixing.** 64 names and 19 cities had stray spaces, 47 emails had capital letters, 38
   source labels had trailing spaces or lower case, cities came in 52 spellings for 16 real cities (Bengaluru alone
   had five), phones came in five formats and dates in four (85 ISO, 62 `YYYY/MM/DD`, 63 `DD/MM/YYYY`, 86
   `DD-Mon-YYYY`). After cleaning, all 296 dates parse, all 264 non-empty phones are valid 10-digit mobile numbers,
   and every email matches the basic pattern.
3. **Deal value is the weakest field.** Only 142 of 296 raw rows (and 119 of 244 clean leads) have a usable deal
   value; the rest are blank, `'N/A'` or NULL and are kept as NULL, not zero. Known clean deal values total
   26,257,000 with an average of 220,647.06, ranging from 12,000 to 489,000.
4. **Contactability is high.** Of 244 clean leads, 216 have a valid email and 221 a valid phone; only 5 have neither
   and cannot be contacted.
5. **LinkedIn and Website drive the pipeline, Referral the deal size.** LinkedIn has 72 leads and 8,420,000 of known
   pipeline, Website 67 leads and 6,876,000. Referral has only 34 leads but the highest average deal (289,812.50
   against 215,897.44 for LinkedIn). 48 leads (20%) have an Unknown source, which the new CRM should prevent by
   making source a required picklist.
6. **Two caveats for Sales Ops.** Keeping the latest row dropped a deal value that an older duplicate carried for 7
   leads; a better survivorship rule would take the latest non-NULL value per column. And 13 email-less leads share a
   name with a lead that has an email: send them for manual review before the import.

## Portfolio README template

```text
# CRM lead data cleaning (SQL)

## Business question
Brightcart's Sales Operations team needed a clean, deduplicated lead list before
migrating to a new CRM, plus a data-quality note on how bad the old export was.

## Data
raw_leads: a 296-row CRM export (2025) where every column is text: stray spaces,
mixed case, five phone formats, four date formats, deal values typed as
'₹25,000', '25k', 'N/A' or blank, inconsistent source labels and duplicate leads.

## Approach
- Profiled completeness and formatting problems before changing anything
- Standardized names, emails, cities and sources with trim, lower/upper, substr and CASE
- Normalized phones to 10 digits and flagged valid Indian mobile numbers
- Parsed four date formats to ISO with GLOB pattern tests and substr
- Parsed text amounts to numbers, keeping unknown values as NULL rather than zero
- Deduplicated by normalized email with ROW_NUMBER, keeping the most recent record
- Added validity flags and a by-source quality and pipeline summary

## Key findings
- 296 rows held only 244 unique leads (21% overstatement)
- 52 raw city spellings collapsed into 16 cities
- Only 119 of 244 leads have a known deal value; known pipeline is 26.26M
- 5 leads have neither a valid email nor a valid phone
- Referral leads have the highest average deal value (289,812.50)

## Recommendations
1. Make source and deal value required fields in the new CRM
2. Use picklists for city and source instead of free text
3. Manually review 13 possible duplicates that have no email

## Files
- cleaning.sql: profiling queries and the final clean_leads view
- data_quality_note.md: the one-page note for Sales Ops
```
