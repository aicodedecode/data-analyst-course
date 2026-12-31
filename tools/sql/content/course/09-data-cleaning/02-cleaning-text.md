---
title: Cleaning and standardizing text
minutes: 35
job: Before any count by city, source or name is trustworthy, you trim, recase and map the text values so one real-world thing has exactly one spelling.
objectives:
  - Remove stray spaces and normalize case with TRIM, LOWER and UPPER
  - Strip formatting characters with nested REPLACE and keep a fixed-length tail with substr
  - Map synonyms and inconsistent labels to one standard value with CASE or a mapping table
  - Explain how case sensitivity of = and LIKE differs between databases
review: Standardize text in a fixed order, TRIM then LOWER then map synonyms with CASE (or a mapping table), and only then group or join; = is case-sensitive in SQLite and PostgreSQL but usually not in SQL Server or MySQL.
---

Profiling showed that `raw_leads` spells Bengaluru five ways, splits LinkedIn into `'LinkedIn'` and
`'linkedin '`, and stores phone numbers in five formats. Sales operations wants leads per city and per source.
Grouping the raw columns would give 52 cities and 7 sources. This lesson turns each messy column into one clean
column you can group and join on.

## TRIM: remove surrounding spaces

`TRIM(text)` removes spaces from both ends; `LTRIM` and `RTRIM` remove them from the left or right only. Spaces
inside the value are kept.

```sql Names before and after TRIM
SELECT lead_id,
       '[' || full_name || ']'       AS raw_name,
       '[' || TRIM(full_name) || ']' AS trimmed_name
FROM raw_leads
WHERE full_name <> TRIM(full_name)
LIMIT 8;
```

The brackets make the invisible spaces visible, a useful trick while cleaning. `WHERE full_name <> TRIM(full_name)`
finds every value that needs trimming: 64 names here.

`TRIM` removes only the space character by default. Tabs, line breaks and non-breaking spaces from copy-pasted data
survive it. SQLite and PostgreSQL accept a second argument listing the characters to strip, such as
`TRIM(x, ' ' || char(9))` for spaces and tabs in SQLite.

## LOWER and UPPER: one case

Comparisons with `=` in SQLite are case-sensitive: `'Pune' = 'pune'` is false. Converting to one case makes
values comparable. Use `LOWER` for keys you group or join on, and produce a display label afterwards.

```sql Raw sources versus normalized sources
SELECT source,
       LOWER(TRIM(source)) AS source_key,
       COUNT(*)            AS leads
FROM raw_leads
GROUP BY source
ORDER BY source_key, source;
```

Seven raw values become four keys plus NULL. The order matters: `TRIM` first, then `LOWER`, then any mapping, so
that `'linkedin '` and `'LinkedIn'` both arrive at `'linkedin'` before the mapping looks at them.

## CASE: map synonyms to one standard

Trimming and recasing cannot know that Bangalore and Bengaluru, or Bombay and Mumbai, are the same city. A `CASE`
expression on the normalized key maps synonyms, and a final step produces a tidy label.

```sql Standard city names
WITH keyed AS (
  SELECT lead_id,
         CASE LOWER(TRIM(city))
           WHEN 'bangalore' THEN 'bengaluru'
           WHEN 'bombay'    THEN 'mumbai'
           ELSE LOWER(TRIM(city))
         END AS city_key
  FROM raw_leads
)
SELECT UPPER(substr(city_key, 1, 1)) || substr(city_key, 2) AS city,
       COUNT(*) AS leads
FROM keyed
GROUP BY city_key
ORDER BY leads DESC, city;
```

52 spellings become 16 cities. `UPPER(substr(x, 1, 1)) || substr(x, 2)` capitalizes the first letter, which is
enough for single-word city names. Note that the `ELSE` branch keeps every value the `CASE` does not mention;
without it, every other city would become NULL.

The same pattern standardizes the lead source, with NULL turned into an explicit label so it shows up in reports:

```sql Standard source labels
SELECT CASE LOWER(TRIM(source))
         WHEN 'linkedin'   THEN 'LinkedIn'
         WHEN 'website'    THEN 'Website'
         WHEN 'referral'   THEN 'Referral'
         WHEN 'trade show' THEN 'Trade Show'
         ELSE 'Unknown'
       END AS source_clean,
       COUNT(*) AS leads
FROM raw_leads
GROUP BY source_clean
ORDER BY leads DESC;
```

`CASE x WHEN NULL` never matches (NULL is not equal to anything), so NULL sources fall through to `ELSE 'Unknown'`.
Here every non-NULL key is listed; if a new label appeared in next month's export it would also become `'Unknown'`,
so rerun the profile from the last lesson before reusing the query.

## A mapping table instead of a long CASE

When the list of synonyms grows, or several queries need it, keep the mapping as data. A CTE with `VALUES` works in
one query; in a warehouse it would be a small permanent table that the business can maintain.

```sql City mapping as data
WITH city_map(raw_key, city) AS (
  VALUES ('bangalore', 'Bengaluru'),
         ('bengaluru', 'Bengaluru'),
         ('bombay',    'Mumbai'),
         ('mumbai',    'Mumbai')
)
SELECT COALESCE(m.city, TRIM(r.city)) AS city,
       COUNT(*) AS leads
FROM raw_leads r
LEFT JOIN city_map m ON m.raw_key = LOWER(TRIM(r.city))
WHERE LOWER(TRIM(r.city)) IN ('bangalore', 'bengaluru', 'bombay', 'mumbai')
GROUP BY COALESCE(m.city, TRIM(r.city))
ORDER BY city;
```

The `LEFT JOIN` keeps unmapped values, and `COALESCE` falls back to the trimmed original. (The `WHERE` only narrows
the demo to the mapped cities.)

## REPLACE: strip formatting characters

`REPLACE(text, find, replacement)` replaces every occurrence. Nest it to remove several characters, then keep the
last 10 characters with `substr(x, -10)` (a negative start counts from the end). That turns all five phone formats
into a bare 10-digit number:

```sql One phone format
SELECT phone,
       NULLIF(substr(REPLACE(REPLACE(REPLACE(REPLACE(REPLACE(phone,
              ' ', ''), '-', ''), '(', ''), ')', ''), '+', ''), -10), '') AS phone_clean
FROM raw_leads
LIMIT 12;
```

`(+91) 98451 49479` becomes `919845149479` after the replacements and `9845149479` after `substr`. `NULLIF(..., '')`
turns empty phones into NULL, so "missing" has a single spelling. Check the result: every non-NULL `phone_clean`
should be exactly 10 digits (`GLOB '[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]'`).

> [!mistake] Comparing or joining text before normalizing it
> `WHERE city = 'Bengaluru'` finds 15 of the 33 Bengaluru leads; the rest are `' Bengaluru'`, `'BENGALURU'`,
> `'bengaluru'` or `'Bangalore'`. The same silent loss happens in joins. Normalize both sides first:
> `WHERE LOWER(TRIM(city)) IN ('bengaluru', 'bangalore')`, or join on the cleaned key. Note that SQLite's `LIKE` is
> case-insensitive for ASCII, which can hide the problem in one query and expose it in the next.

> [!dialect] Case sensitivity and text functions elsewhere
> PostgreSQL compares case-sensitively like SQLite (`ILIKE` is its case-insensitive `LIKE`). SQL Server and MySQL
> usually install with a case-insensitive collation, so `'Pune' = 'pune'` is true there and the spelling problem
> stays hidden until the data moves to another system. PostgreSQL, Oracle and Snowflake have `INITCAP` for proper
> case. SQL Server added `TRIM` in 2017 (use `LTRIM(RTRIM(x))` before that). PostgreSQL, MySQL 8 and Snowflake have
> `REGEXP_REPLACE`, which strips every non-digit in one call.

```postgres
SELECT INITCAP(TRIM(full_name))                AS full_name_clean,
       REGEXP_REPLACE(phone, '[^0-9]', '', 'g') AS phone_digits
FROM raw_leads;
```

```tsql
SELECT LTRIM(RTRIM(full_name)) AS full_name_clean,
       city
FROM raw_leads
WHERE city COLLATE Latin1_General_CS_AS = 'Bengaluru';  -- force a case-sensitive comparison
```

## Practice

```exercise
title: Leads per standard source
ordered: true
Return `source_clean` and `leads` for `raw_leads`, where `source_clean` is the source trimmed and lowercased, with
NULL shown as `'unknown'`. One row per cleaned source, sorted by `leads` descending, then `source_clean`.
--- hint
`COALESCE(LOWER(TRIM(source)), 'unknown')`. TRIM and LOWER of NULL are NULL, so COALESCE catches it.
--- starter
SELECT source, COUNT(*) AS leads
FROM raw_leads
GROUP BY source;
--- solution
SELECT COALESCE(LOWER(TRIM(source)), 'unknown') AS source_clean,
       COUNT(*) AS leads
FROM raw_leads
GROUP BY COALESCE(LOWER(TRIM(source)), 'unknown')
ORDER BY leads DESC, source_clean;
--- explain
Trimming and lowercasing merge 'LinkedIn' with 'linkedin ' and 'Website' with 'website'. Any function applied to
NULL returns NULL, so COALESCE supplies the label at the end.
```

```exercise
title: Leads per standard city
ordered: true
Return `city` and `leads`, where `city` is the trimmed, lowercased city with `'bangalore'` mapped to `'bengaluru'`
and `'bombay'` mapped to `'mumbai'` (keep the result lowercase). One row per city, sorted by `leads` descending,
then `city`.
--- hint
`CASE LOWER(TRIM(city)) WHEN 'bangalore' THEN 'bengaluru' WHEN 'bombay' THEN 'mumbai' ELSE LOWER(TRIM(city)) END`,
then group by it.
--- solution
SELECT CASE LOWER(TRIM(city))
         WHEN 'bangalore' THEN 'bengaluru'
         WHEN 'bombay'    THEN 'mumbai'
         ELSE LOWER(TRIM(city))
       END AS city,
       COUNT(*) AS leads
FROM raw_leads
GROUP BY 1
ORDER BY leads DESC, city;
--- explain
Delhi (44), Mumbai (41) and Bengaluru (33) lead. Without the mapping, Mumbai would show 28 and Bengaluru 20, and
Bombay and Bangalore would appear as extra cities.
```

```exercise
title: Clean contact list
ordered: false
For every lead, return `lead_id`, `full_name` trimmed, `email` trimmed and lowercased, and `phone` as the last 10
digits after removing spaces, hyphens, parentheses and `+`, with empty results returned as NULL. One row per lead.
Name the columns `lead_id`, `full_name`, `email` and `phone`.
--- hint
`TRIM(full_name)`, `LOWER(TRIM(email))`, and
`NULLIF(substr(REPLACE(REPLACE(REPLACE(REPLACE(REPLACE(phone, ' ', ''), '-', ''), '(', ''), ')', ''), '+', ''), -10), '')`.
--- solution
SELECT lead_id,
       TRIM(full_name)    AS full_name,
       LOWER(TRIM(email)) AS email,
       NULLIF(substr(REPLACE(REPLACE(REPLACE(REPLACE(REPLACE(phone,
              ' ', ''), '-', ''), '(', ''), ')', ''), '+', ''), -10), '') AS phone
FROM raw_leads;
--- explain
Each column gets the rule its profile called for. Removing `+` and the brackets leaves the 91 country code in front,
and keeping the last 10 characters drops it. Empty phones become NULL so missing values have one spelling.
```

## Check your understanding

```check
In SQLite, which condition matches `'  Pune '`, `'PUNE'` and `'pune'`?
- [ ] `city = 'Pune'`
- [ ] `TRIM(city) = 'Pune'`
- [x] `LOWER(TRIM(city)) = 'pune'`
- [ ] `LOWER(city) = 'pune'`
> `=` is case-sensitive in SQLite, so both trimming and lowercasing are needed. LOWER alone leaves the spaces in '  pune '.
```

```check
What does this return for a NULL source?

    CASE LOWER(TRIM(source)) WHEN 'linkedin' THEN 'LinkedIn' END

- [ ] `'LinkedIn'`
- [ ] `''`
- [x] NULL
- [ ] An error
> LOWER and TRIM of NULL are NULL, nothing matches, and a CASE without ELSE returns NULL. The same CASE also turns every other non-matching source into NULL, which is why you need an ELSE.
```

```check
A query written for SQL Server, `WHERE city = 'Bengaluru'`, returned all 'BENGALURU' rows. After moving to PostgreSQL it misses them. Why?
- [ ] PostgreSQL does not support the = operator on text
- [x] SQL Server's default collation is usually case-insensitive, while PostgreSQL compares case-sensitively
- [ ] PostgreSQL trims values automatically
- [ ] The data must have changed during the move
> Collation decides how text compares. Normalizing with LOWER(TRIM(...)) makes the query behave the same in every database.
```

## Key takeaways

- Order of operations: `TRIM`, then `LOWER`, then map synonyms, then group or join.
- `CASE` maps known variants; always include an `ELSE`. Move long mappings into a table.
- Nested `REPLACE` plus `substr(x, -n)` standardizes codes and phone numbers; `NULLIF(x, '')` unifies missing values.
- Case sensitivity depends on the database and collation, so normalize explicitly.
