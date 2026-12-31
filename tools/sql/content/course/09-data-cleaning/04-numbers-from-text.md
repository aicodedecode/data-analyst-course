---
title: Numbers stored as text
minutes: 35
job: Deal sizes typed by sales reps, prices scraped from websites and amounts in spreadsheet exports arrive as text with currency symbols, commas and shorthand, and you turn them into numbers before anyone sums them.
objectives:
  - Explain why SUM, AVG, MAX and sorting give wrong answers on numbers stored as text
  - Describe how SQLite's lenient CAST differs from the strict casts of PostgreSQL and SQL Server
  - Convert currency text with symbols, thousands separators, a 'k' suffix and placeholders into numbers
  - Cast only values that pass a pattern check, and count what is left unparsed
review: Strip symbols and separators, turn placeholders ('', 'N/A') into NULL, handle suffixes like 'k' explicitly, cast only values whose pattern you have verified, and count anything left unparsed.
---

The head of sales asks: "What is the total value of the open pipeline in `raw_leads`?" The column `deal_value` holds
text such as `'355000'`, `'₹203,000'`, `'150k'`, `'N/A'` and `''`. SQLite will happily run `SUM(deal_value)` and
give you a number. It is wrong by a factor of almost four. This lesson shows why and how to get the real figure.

## What goes wrong on raw text

```sql Aggregates on the raw text column
SELECT SUM(deal_value) AS naive_sum,
       AVG(deal_value) AS naive_avg,
       MAX(deal_value) AS naive_max
FROM raw_leads;
```

Three wrong answers, three different causes:

- `SUM` and `AVG` convert each text value to a number using only its **leading numeric part**. `'150k'` becomes 150,
  `'₹203,000'` becomes 0 (it starts with `₹`), `'203,000'` would become 203, and `''` and `'N/A'` become 0. The sum is
  about 8.27 million.
- `AVG` divides by every non-NULL value, including the empty strings and `'N/A'`s that turned into zeros.
- `MAX` on text compares alphabetically, so `'₹92,000'` "beats" `'483k'` because `₹` sorts after the digits.

## SQLite's CAST is lenient; others are strict

`CAST(text AS INTEGER)` in SQLite never fails. It reads as many leading characters as form a number and ignores the
rest; if there are none, the result is 0.

```sql How SQLite casts messy text
SELECT CAST('355000'   AS INTEGER) AS plain,
       CAST('150k'     AS INTEGER) AS with_k,
       CAST('₹203,000' AS INTEGER) AS with_symbol,
       CAST('203,000'  AS INTEGER) AS with_comma,
       CAST('N/A'      AS INTEGER) AS placeholder,
       CAST(''         AS INTEGER) AS empty_text,
       CAST(NULL       AS INTEGER) AS null_value;
```

Only `'355000'` and NULL come through correctly. The others turn into a wrong number or a fake zero, and nothing
warns you. MySQL behaves similarly (with a warning). PostgreSQL and SQL Server raise an error on
`CAST('150k' AS INTEGER)`, which stops the query but at least tells you something is wrong.

> [!mistake] Casting before cleaning
> `SUM(CAST(deal_value AS INTEGER))` looks responsible, but in SQLite it is the same wrong 8.27 million: the cast
> silently turns `'₹203,000'` into 0 and `'150k'` into 150. Treating a placeholder like `'N/A'` as 0 also drags
> every average down; "unknown" must become NULL, not zero. Clean first, check the pattern, then cast.

## Step 1: normalize the text and remove placeholders

Remove what is formatting, not value: surrounding spaces, the currency symbol, thousands separators. Lowercase so
`'K'` and `'k'` match. Then map every placeholder to NULL.

```sql Stripped values next to the originals
SELECT deal_value,
       CASE
         WHEN REPLACE(REPLACE(REPLACE(LOWER(TRIM(deal_value)), '₹', ''), ',', ''), ' ', '') IN ('', 'n/a') THEN NULL
         ELSE REPLACE(REPLACE(REPLACE(LOWER(TRIM(deal_value)), '₹', ''), ',', ''), ' ', '')
       END AS stripped
FROM raw_leads
WHERE lead_id IN (1, 2, 5, 8, 11, 4);
```

## Step 2: cast only what you have verified

Now each remaining value should be either all digits or digits followed by `k`. Test the pattern before casting,
so anything unexpected becomes NULL instead of a silent wrong number. In `GLOB`, `[^0-9]` means "any character that
is not a digit", so `x NOT GLOB '*[^0-9]*'` is true when `x` contains only digits.

```sql Pipeline value, cleaned and checked
WITH stripped AS (
  SELECT lead_id, deal_value,
         CASE
           WHEN REPLACE(REPLACE(REPLACE(LOWER(TRIM(deal_value)), '₹', ''), ',', ''), ' ', '') IN ('', 'n/a') THEN NULL
           ELSE REPLACE(REPLACE(REPLACE(LOWER(TRIM(deal_value)), '₹', ''), ',', ''), ' ', '')
         END AS s
  FROM raw_leads
),
converted AS (
  SELECT lead_id, deal_value, s,
         CASE
           WHEN s NOT GLOB '*[^0-9]*' THEN CAST(s AS INTEGER)
           WHEN s GLOB '[0-9]*k' AND substr(s, 1, length(s) - 1) NOT GLOB '*[^0-9]*'
             THEN CAST(substr(s, 1, length(s) - 1) AS INTEGER) * 1000
         END AS deal_value_inr
  FROM stripped
)
SELECT COUNT(*)                                   AS total_leads,
       COUNT(deal_value_inr)                      AS leads_with_value,
       SUM(deal_value_inr)                        AS pipeline_inr,
       ROUND(AVG(deal_value_inr), 2)              AS avg_deal_inr,
       MAX(deal_value_inr)                        AS max_deal_inr,
       SUM(s IS NOT NULL AND deal_value_inr IS NULL) AS unparsed
FROM converted;
```

The real pipeline is ₹3,16,04,000 across 142 leads with a value, an average deal of about ₹2.2 lakh, and the
largest deal is 489,000. `unparsed` is 0: every non-missing value matched one of the two patterns. If next month's
export contains `'1.5L'` or `'25,000.50'`, it shows up there instead of disappearing into a total.

A few details in that query matter:

- The empty-string test happens **before** the pattern test, because `'' NOT GLOB '*[^0-9]*'` is true (an empty
  string contains no non-digits) and `CAST('' AS INTEGER)` is 0.
- `length(s) - 1` drops the final `k`; multiplying by 1000 applies it.
- `AVG` now divides by 142 real values, not by 245 non-NULL strings.

## Keep the original next to the clean value

In a cleaning query or view, output both columns. Reviewers can spot-check conversions, and you can list exactly
which raw values were rejected.

```sql Spot-check conversions
WITH stripped AS (
  SELECT lead_id, deal_value,
         CASE
           WHEN REPLACE(REPLACE(REPLACE(LOWER(TRIM(deal_value)), '₹', ''), ',', ''), ' ', '') IN ('', 'n/a') THEN NULL
           ELSE REPLACE(REPLACE(REPLACE(LOWER(TRIM(deal_value)), '₹', ''), ',', ''), ' ', '')
         END AS s
  FROM raw_leads
)
SELECT lead_id, deal_value,
       CASE
         WHEN s NOT GLOB '*[^0-9]*' THEN CAST(s AS INTEGER)
         WHEN s GLOB '[0-9]*k' AND substr(s, 1, length(s) - 1) NOT GLOB '*[^0-9]*'
           THEN CAST(substr(s, 1, length(s) - 1) AS INTEGER) * 1000
       END AS deal_value_inr
FROM stripped
ORDER BY lead_id
LIMIT 12;
```

> [!dialect] Safe conversion functions
> Other databases offer casts that return NULL instead of failing, which pair well with the strip-then-cast steps
> above: `TRY_CAST` / `TRY_CONVERT` in SQL Server, `TRY_TO_NUMBER` in Snowflake and `SAFE_CAST` in BigQuery.
> PostgreSQL has no try-cast built in, so test the pattern with a regular expression first. In all of them, strip
> symbols and separators yourself: a try-cast turns `'₹203,000'` into NULL, not 203000.

```tsql
SELECT deal_value,
       CASE
         WHEN LOWER(deal_value) LIKE '%k'
           THEN TRY_CAST(REPLACE(LOWER(deal_value), 'k', '') AS int) * 1000
         ELSE TRY_CAST(NULLIF(REPLACE(REPLACE(TRIM(deal_value), N'₹', ''), ',', ''), '') AS int)
       END AS deal_value_inr  -- NULLIF matters: SQL Server casts '' to 0
FROM raw_leads;
```

```postgres
SELECT deal_value,
       CASE
         WHEN s ~ '^[0-9]+$'  THEN s::integer
         WHEN s ~ '^[0-9]+k$' THEN left(s, -1)::integer * 1000
       END AS deal_value_inr
FROM (
  SELECT deal_value,
         replace(replace(lower(trim(deal_value)), '₹', ''), ',', '') AS s
  FROM raw_leads
) AS t;
```

## Practice

```exercise
title: Values in rupee format
ordered: false
For leads whose `deal_value` starts with `₹`, return `lead_id`, `deal_value` and `deal_value_inr`: the number
after removing the `₹` sign and the commas, as an integer.
--- hint
Filter with `LIKE '₹%'`, then `CAST(REPLACE(REPLACE(deal_value, '₹', ''), ',', '') AS INTEGER)`.
--- starter
SELECT lead_id, deal_value, CAST(deal_value AS INTEGER) AS deal_value_inr
FROM raw_leads
WHERE deal_value LIKE '₹%';
--- solution
SELECT lead_id, deal_value,
       CAST(REPLACE(REPLACE(deal_value, '₹', ''), ',', '') AS INTEGER) AS deal_value_inr
FROM raw_leads
WHERE deal_value LIKE '₹%';
--- explain
The starter's plain CAST returns 0 for every row because the text starts with a symbol. Removing the symbol and
the thousands separators leaves pure digits, which cast correctly.
```

```exercise
title: Values with a k suffix
ordered: false
For leads whose `deal_value` ends with `k`, return `lead_id`, `deal_value` and `deal_value_inr`: the digits before
the `k` multiplied by 1000, as an integer.
--- hint
`substr(deal_value, 1, length(deal_value) - 1)` removes the last character. Cast it and multiply by 1000.
--- solution
SELECT lead_id, deal_value,
       CAST(substr(deal_value, 1, length(deal_value) - 1) AS INTEGER) * 1000 AS deal_value_inr
FROM raw_leads
WHERE deal_value LIKE '%k';
--- explain
`'150k'` becomes `'150'`, then 150000. Using `REPLACE(deal_value, 'k', '')` works here too, but cutting the last
character expresses exactly "remove the suffix".
```

```exercise
title: Pipeline by source
ordered: true
Convert every `deal_value` to rupees (digits as they are, `₹` and commas removed, `k` meaning thousands; NULL, `''`
and `'N/A'` meaning no value). Then return one row per cleaned source, `COALESCE(LOWER(TRIM(source)), 'unknown')`
as `source_clean`, with `leads` (all leads), `leads_with_value` and `pipeline_inr` (sum of converted values). Sort by
`pipeline_inr` descending, then `source_clean`.
--- hint
Reuse the `stripped` and `converted` CTEs from the lesson, carrying `source` through, then group by the cleaned
source. `COUNT(deal_value_inr)` counts only leads with a value.
--- solution
WITH stripped AS (
  SELECT source,
         CASE
           WHEN REPLACE(REPLACE(REPLACE(LOWER(TRIM(deal_value)), '₹', ''), ',', ''), ' ', '') IN ('', 'n/a') THEN NULL
           ELSE REPLACE(REPLACE(REPLACE(LOWER(TRIM(deal_value)), '₹', ''), ',', ''), ' ', '')
         END AS s
  FROM raw_leads
),
converted AS (
  SELECT source,
         CASE
           WHEN s NOT GLOB '*[^0-9]*' THEN CAST(s AS INTEGER)
           WHEN s GLOB '[0-9]*k' AND substr(s, 1, length(s) - 1) NOT GLOB '*[^0-9]*'
             THEN CAST(substr(s, 1, length(s) - 1) AS INTEGER) * 1000
         END AS deal_value_inr
  FROM stripped
)
SELECT COALESCE(LOWER(TRIM(source)), 'unknown') AS source_clean,
       COUNT(*)              AS leads,
       COUNT(deal_value_inr) AS leads_with_value,
       SUM(deal_value_inr)   AS pipeline_inr
FROM converted
GROUP BY COALESCE(LOWER(TRIM(source)), 'unknown')
ORDER BY pipeline_inr DESC, source_clean;
--- explain
Cleaning the number and the label in one pipeline gives a report sales can trust. The four source totals plus
'unknown' add up to the ₹3,16,04,000 found in the lesson.
```

## Check your understanding

```check
In SQLite, what does `CAST('₹25,000' AS INTEGER)` return?
- [ ] 25000
- [ ] 25
- [x] 0
- [ ] An error
> SQLite reads the leading numeric part. The text starts with ₹, so there is none, and the result is 0 with no warning. PostgreSQL and SQL Server would raise an error instead.
```

```check
A column uses `'N/A'` for unknown deal values. Why should the cleaning map it to NULL rather than 0?
- [ ] NULL takes less storage
- [x] AVG and other aggregates skip NULL, while a 0 would be averaged in and make deals look smaller
- [ ] SUM fails on zeros
- [ ] 0 cannot be stored in an INTEGER column
> Unknown is not zero. Zeros lower averages and minimums and inflate the count of "deals with a value". NULL keeps unknowns out of the calculation.
```

```check
Why does the cleaning query test `s NOT GLOB '*[^0-9]*'` before casting?
- [ ] GLOB is faster than CAST
- [x] So only values made entirely of digits are cast; anything unexpected becomes NULL and is counted as unparsed instead of turning into a wrong number
- [ ] CAST does not work without GLOB
- [ ] To remove the commas
> SQLite's CAST never fails, so you need your own gate. The pattern check makes surprises visible in the `unparsed` count rather than hiding them in a total.
```

## Key takeaways

- Aggregates on text numbers are silently wrong in SQLite: leading-digit conversion, zeros for junk, text sorting.
- Strip symbols, separators and spaces; map placeholders to NULL; handle suffixes like `k` explicitly.
- Cast only values that pass a pattern check, and count what is left unparsed.
- Elsewhere, use `TRY_CAST`, `TRY_TO_NUMBER`, `SAFE_CAST` or a regex test, still after stripping.
