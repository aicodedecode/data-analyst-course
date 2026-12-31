---
title: Parsing messy dates
minutes: 35
job: Exports from CRMs, spreadsheets and vendors arrive with dates as text in whatever format the source used, and you convert them to ISO dates before any monthly trend or date filter can work.
objectives:
  - Explain why non-ISO date text breaks sorting, filtering and date functions
  - Detect each date format with GLOB patterns
  - Convert DD/MM/YYYY, YYYY/MM/DD and DD-Mon-YYYY text to ISO YYYY-MM-DD with CASE, substr and a month-name mapping
  - Validate parsed dates and decide day-first versus month-first from the data
review: Convert every date format to ISO YYYY-MM-DD with one CASE branch per detected pattern (substr to rearrange, a CASE or instr lookup for month names), then check that date(x) = x for every row.
---

Sales operations wants leads per month for 2025. `raw_leads.created_at` is text in four formats: `2025-05-18`,
`2025/03/22`, `24/11/2025` and `02-May-2025`. Date functions understand only the first one, so a monthly count on
the raw column quietly drops most of the table. This lesson converts every row to one ISO date.

## Why the raw column fails

SQLite's date functions accept ISO text (`YYYY-MM-DD`, optionally with a time). Anything else returns NULL:

```sql What strftime does with each format
SELECT created_at,
       strftime('%Y-%m', created_at) AS month
FROM raw_leads
WHERE lead_id IN (1, 4, 8, 12);
```

Only `2025-12-20` produces a month. Count how much a naive monthly report would lose:

```sql Rows a naive monthly report drops
SELECT COUNT(*)                                  AS total_rows,
       COUNT(strftime('%Y-%m', created_at))      AS rows_with_month,
       COUNT(*) - COUNT(strftime('%Y-%m', created_at)) AS rows_lost
FROM raw_leads;
```

211 of 296 leads would vanish from the report without any error. Sorting and range filters fail the same way,
because text compares character by character: with `created_at >= '2025-06-01'`, `'01/08/2025'` (1 August) counts
as before June because `'0'` sorts before `'2'`, while `'31/01/2025'` (31 January) counts as after it.

## Step 1: detect the formats

The profiling lesson classified the column with `GLOB`. In a `GLOB` pattern, `[0-9]` matches one digit and `[A-Z]`
one uppercase letter; the match is case-sensitive and must cover the whole value.

| Example | Pattern | Format |
|---|---|---|
| `2025-05-18` | `[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]` | YYYY-MM-DD (already ISO) |
| `2025/03/22` | `[0-9][0-9][0-9][0-9]/[0-9][0-9]/[0-9][0-9]` | YYYY/MM/DD |
| `24/11/2025` | `[0-9][0-9]/[0-9][0-9]/[0-9][0-9][0-9][0-9]` | DD/MM/YYYY (to be confirmed) |
| `02-May-2025` | `[0-9][0-9]-[A-Z][a-z][a-z]-[0-9][0-9][0-9][0-9]` | DD-Mon-YYYY |

## Step 2: day first or month first?

`01/08/2025` could be 1 August (Indian and British style) or 8 January (US style). Do not guess; ask the data. If
the first part ever exceeds 12, it must be the day.

```sql Which part of NN/NN/YYYY is the day?
SELECT MAX(CAST(substr(created_at, 1, 2) AS INTEGER)) AS max_first_part,
       MAX(CAST(substr(created_at, 4, 2) AS INTEGER)) AS max_second_part
FROM raw_leads
WHERE created_at GLOB '[0-9][0-9]/[0-9][0-9]/[0-9][0-9][0-9][0-9]';
```

The first part reaches 31 and the second never exceeds 12, so the format is DD/MM/YYYY. If both stayed at or below
12, the data could not settle it, and you would ask the system owner which format the export uses.

## Step 3: rearrange with substr

`substr(text, start, length)` cuts out a piece (positions start at 1). For `24/11/2025`: the year is
`substr(x, 7, 4)`, the month `substr(x, 4, 2)` and the day `substr(x, 1, 2)`. Join them with `||` in ISO order.
For `2025/03/22` only the separators differ, so `REPLACE(x, '/', '-')` is enough.

Month names need a lookup. A `CASE` on the three letters is the clearest:

```sql Parsing one example of each format
SELECT created_at,
       CASE
         WHEN created_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]' THEN created_at
         WHEN created_at GLOB '[0-9][0-9][0-9][0-9]/[0-9][0-9]/[0-9][0-9]' THEN REPLACE(created_at, '/', '-')
         WHEN created_at GLOB '[0-9][0-9]/[0-9][0-9]/[0-9][0-9][0-9][0-9]'
           THEN substr(created_at, 7, 4) || '-' || substr(created_at, 4, 2) || '-' || substr(created_at, 1, 2)
         WHEN created_at GLOB '[0-9][0-9]-[A-Z][a-z][a-z]-[0-9][0-9][0-9][0-9]'
           THEN substr(created_at, 8, 4) || '-' ||
                CASE substr(created_at, 4, 3)
                  WHEN 'Jan' THEN '01' WHEN 'Feb' THEN '02' WHEN 'Mar' THEN '03'
                  WHEN 'Apr' THEN '04' WHEN 'May' THEN '05' WHEN 'Jun' THEN '06'
                  WHEN 'Jul' THEN '07' WHEN 'Aug' THEN '08' WHEN 'Sep' THEN '09'
                  WHEN 'Oct' THEN '10' WHEN 'Nov' THEN '11' WHEN 'Dec' THEN '12'
                END || '-' || substr(created_at, 1, 2)
       END AS created_date
FROM raw_leads
WHERE lead_id IN (1, 4, 8, 12);
```

Rows that match no pattern get NULL from the outer `CASE`, which is what you want: a value you could not parse
should be visibly missing, not silently wrong.

> [!tip] A compact month lookup
> `instr('JanFebMarAprMayJunJulAugSepOctNovDec', m)` returns 1 for `'Jan'`, 4 for `'Feb'`, 7 for `'Mar'` and so on.
> `(instr(...) + 2) / 3` turns that into 1 to 12 (integer division), and `printf('%02d', ...)` pads it to two
> digits. It is shorter than the 12-branch `CASE`, but harder to read; pick the one your team will maintain.

```sql The instr month lookup
SELECT m,
       printf('%02d', (instr('JanFebMarAprMayJunJulAugSepOctNovDec', m) + 2) / 3) AS month_number
FROM (SELECT 'Jan' AS m UNION ALL SELECT 'May' UNION ALL SELECT 'Oct' UNION ALL SELECT 'Dec');
```

## Step 4: validate every row

Parsing can produce text that looks like a date but is not one, such as `2025-02-30`. SQLite's `date()` returns NULL
for malformed text but rolls impossible days forward (`date('2025-02-30')` is `'2025-03-02'`), so the reliable
test is `date(x) = x`: true only for a real date in exact ISO form.

```sql Parse the whole column and check it
WITH parsed AS (
  SELECT lead_id, created_at,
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
)
SELECT COUNT(*)                                 AS total_rows,
       COUNT(created_date)                      AS parsed_rows,
       SUM(date(created_date) = created_date)   AS valid_dates,
       MIN(created_date)                        AS first_lead,
       MAX(created_date)                        AS last_lead
FROM parsed;
```

All 296 rows parse to valid dates between 1 January and 20 December 2025. Now `MIN` and `MAX` mean something,
and every date function works on `created_date`.

> [!mistake] Parsing ambiguous dates with the wrong day order
> Reading `01/08/2025` as January 8 instead of 1 August produces valid-looking dates, so no check fails, and every
> monthly figure is wrong. Establish the order from the data (a part above 12 must be the day) or from the source
> system's documentation before writing the `substr` rule, and write the decision in a comment next to it.

> [!dialect] Parsing functions in other databases
> Other databases have format-driven parsers, but the detect-then-convert pattern stays the same. Use the "try"
> versions in SQL Server and Snowflake (`TRY_CONVERT`, `TRY_TO_DATE`) so one bad value returns NULL instead of
> failing the whole query. SQL Server style 103 is dd/mm/yyyy, 111 is yyyy/mm/dd and 106 is "dd mon yyyy" (with
> spaces).

```postgres
SELECT CASE
         WHEN created_at ~ '^\d{4}-\d{2}-\d{2}$' THEN TO_DATE(created_at, 'YYYY-MM-DD')
         WHEN created_at ~ '^\d{4}/\d{2}/\d{2}$' THEN TO_DATE(created_at, 'YYYY/MM/DD')
         WHEN created_at ~ '^\d{2}/\d{2}/\d{4}$' THEN TO_DATE(created_at, 'DD/MM/YYYY')
         WHEN created_at ~ '^\d{2}-[A-Za-z]{3}-\d{4}$' THEN TO_DATE(created_at, 'DD-Mon-YYYY')
       END AS created_date
FROM raw_leads;
```

```tsql
SELECT CASE
         WHEN created_at LIKE '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'
           THEN TRY_CONVERT(date, created_at, 23)                        -- yyyy-mm-dd
         WHEN created_at LIKE '[0-9][0-9][0-9][0-9]/[0-9][0-9]/[0-9][0-9]'
           THEN TRY_CONVERT(date, created_at, 111)                       -- yyyy/mm/dd
         WHEN created_at LIKE '[0-9][0-9]/[0-9][0-9]/[0-9][0-9][0-9][0-9]'
           THEN TRY_CONVERT(date, created_at, 103)                       -- dd/mm/yyyy
         WHEN created_at LIKE '[0-9][0-9]-[A-Z][a-z][a-z]-[0-9][0-9][0-9][0-9]'
           THEN TRY_CONVERT(date, REPLACE(created_at, '-', ' '), 106)    -- dd mon yyyy
       END AS created_date
FROM raw_leads;
```

```mysql
SELECT CASE
         WHEN created_at REGEXP '^[0-9]{4}-[0-9]{2}-[0-9]{2}$' THEN STR_TO_DATE(created_at, '%Y-%m-%d')
         WHEN created_at REGEXP '^[0-9]{4}/[0-9]{2}/[0-9]{2}$' THEN STR_TO_DATE(created_at, '%Y/%m/%d')
         WHEN created_at REGEXP '^[0-9]{2}/[0-9]{2}/[0-9]{4}$' THEN STR_TO_DATE(created_at, '%d/%m/%Y')
         WHEN created_at REGEXP '^[0-9]{2}-[A-Za-z]{3}-[0-9]{4}$' THEN STR_TO_DATE(created_at, '%d-%b-%Y')
       END AS created_date
FROM raw_leads;
```

Every branch tests the pattern before it parses. A shorter-looking alternative chains the parsers with
`COALESCE`, trying one format after another, but that is only safe when no value can be read in two formats: a
chain that tried `%m/%d/%Y` before `%d/%m/%Y` would happily read `01/08/2025` as 8 January, and lenient parsers
such as MySQL's `STR_TO_DATE` can accept part of a value in the wrong format instead of returning NULL. Keep one
explicit pattern test per branch.

## Practice

```exercise
title: Convert DD/MM/YYYY dates
ordered: false
For leads whose `created_at` matches the pattern `NN/NN/YYYY` (two digits, slash, two digits, slash, four digits),
return `lead_id`, `created_at` and `created_date` in ISO format `YYYY-MM-DD`. The format is day first.
--- hint
Filter with `GLOB '[0-9][0-9]/[0-9][0-9]/[0-9][0-9][0-9][0-9]'` and build
`substr(created_at, 7, 4) || '-' || substr(created_at, 4, 2) || '-' || substr(created_at, 1, 2)`.
--- solution
SELECT lead_id, created_at,
       substr(created_at, 7, 4) || '-' || substr(created_at, 4, 2) || '-' || substr(created_at, 1, 2) AS created_date
FROM raw_leads
WHERE created_at GLOB '[0-9][0-9]/[0-9][0-9]/[0-9][0-9][0-9][0-9]';
--- explain
Positions 7 to 10 hold the year, 4 to 5 the month and 1 to 2 the day. Note that the pattern for YYYY/MM/DD starts
with four digits, so it does not match this GLOB.
```

```exercise
title: Convert DD-Mon-YYYY dates
ordered: false
For leads whose `created_at` looks like `02-May-2025`, return `lead_id`, `created_at` and `created_date` in ISO
format `YYYY-MM-DD`.
--- hint
Filter with `GLOB '[0-9][0-9]-[A-Z][a-z][a-z]-[0-9][0-9][0-9][0-9]'`. The year is `substr(created_at, 8, 4)`, the
month name `substr(created_at, 4, 3)` (map it with CASE or the instr trick) and the day `substr(created_at, 1, 2)`.
--- solution
SELECT lead_id, created_at,
       substr(created_at, 8, 4) || '-' ||
       CASE substr(created_at, 4, 3)
         WHEN 'Jan' THEN '01' WHEN 'Feb' THEN '02' WHEN 'Mar' THEN '03'
         WHEN 'Apr' THEN '04' WHEN 'May' THEN '05' WHEN 'Jun' THEN '06'
         WHEN 'Jul' THEN '07' WHEN 'Aug' THEN '08' WHEN 'Sep' THEN '09'
         WHEN 'Oct' THEN '10' WHEN 'Nov' THEN '11' WHEN 'Dec' THEN '12'
       END || '-' || substr(created_at, 1, 2) AS created_date
FROM raw_leads
WHERE created_at GLOB '[0-9][0-9]-[A-Z][a-z][a-z]-[0-9][0-9][0-9][0-9]';
--- explain
The month name is mapped to a two-digit number, so the result sorts and works with date functions. Any month
abbreviation outside the list would make the whole expression NULL, which a validation check would catch.
```

```exercise
title: Leads per month, all formats
ordered: true
Parse all four `created_at` formats to ISO dates and return one row per month with `month` (`YYYY-MM`) and `leads`,
sorted by month. Every one of the 296 leads must be counted.
--- hint
Put the four-branch CASE from the lesson in a CTE as `created_date`, then `GROUP BY strftime('%Y-%m', created_date)`.
Check that the leads add up to 296.
--- solution
WITH parsed AS (
  SELECT CASE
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
)
SELECT strftime('%Y-%m', created_date) AS month,
       COUNT(*) AS leads
FROM parsed
GROUP BY strftime('%Y-%m', created_date)
ORDER BY month;
--- explain
Twelve months, adding up to 296. September 2025 has the most leads (32). On the raw column, `strftime` would have
returned NULL for 211 rows and put them in a single NULL group.
```

## Check your understanding

```check
In SQLite, what does `strftime('%Y-%m', '24/11/2025')` return?
- [ ] `'2025-11'`
- [ ] `'2025-24'`
- [x] NULL
- [ ] An error
> SQLite date functions only understand ISO-style text. Anything else returns NULL without an error, which is why unparsed dates silently drop out of reports.
```

```check
Values in a `NN/NN/YYYY` column have a first part between 01 and 12 and a second part between 01 and 31. What format is it most likely?
- [ ] DD/MM/YYYY
- [x] MM/DD/YYYY
- [ ] YYYY/MM/DD
- [ ] It is impossible to say anything
> A second part above 12 cannot be a month, so the second part is the day: month first. If both parts stayed at 12 or below, the data alone could not decide.
```

```check
Why is `date(created_date) = created_date` a better validity check than `date(created_date) IS NOT NULL` in SQLite?
- [ ] They are equivalent
- [x] `date()` rolls an impossible day like `2025-02-30` forward to `2025-03-02` instead of returning NULL, and the equality catches that
- [ ] `IS NOT NULL` does not work on text
- [ ] The equality is faster
> date() returns NULL only for text it cannot read at all. For an out-of-range day it returns a different, normalized date, so comparing it with the input catches both cases.
```

## Key takeaways

- Non-ISO date text breaks sorting, range filters and date functions, usually without an error.
- Detect formats with patterns, then write one CASE branch per format.
- Rearrange with `substr` and `||`; map month names with CASE or an `instr` lookup.
- Settle day-first versus month-first from the data, and validate with `date(x) = x`.
