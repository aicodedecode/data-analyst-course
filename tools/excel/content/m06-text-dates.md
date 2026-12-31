@module 06-text-dates
title: Text and date functions
short: Text and dates
summary: Clean and split text, build labels, and calculate with dates: month ends, due dates, working days, tenure and financial years.
outcomes: Clean text with TRIM, PROPER, UPPER and CLEAN | Extract parts of text with LEFT, RIGHT, MID, FIND, TEXTBEFORE, TEXTAFTER and TEXTSPLIT | Join text with & and TEXTJOIN, and format numbers as text with TEXT | Calculate month ends, due dates, working days, tenure and the Indian financial year
@lesson text-functions | Text functions | 20
summary: Exports are full of extra spaces, mixed case and combined fields. These functions fix them.

| Function | Does | Example result |
|---|---|---|
| `TRIM(x)` | Removes leading/trailing spaces and repeated inner spaces | "priya  sharma " → "priya sharma" |
| `PROPER(x)`, `UPPER(x)`, `LOWER(x)` | Change case | "PRIYA" → "Priya" |
| `CLEAN(x)` | Removes non-printing characters | Line breaks from copied text |
| `LEN(x)` | Number of characters | Checks PIN codes have 6 |
| `LEFT(x, n)`, `RIGHT(x, n)`, `MID(x, start, n)` | Characters from the left, right, middle | `LEFT("KK-00042", 2)` → "KK" |
| `FIND(find, x)`, `SEARCH(find, x)` | Position of text (FIND is case-sensitive; SEARCH allows wildcards) | `FIND("@", email)` |
| `SUBSTITUTE(x, old, new)` | Replace text | Remove "₹" and "," from amounts |
| `TEXTBEFORE(x, delim)`, `TEXTAFTER(x, delim)` | Text before/after a delimiter | user name and domain of an email |
| `TEXTSPLIT(x, col_delim)` | Splits into a spilled row | "a,b,c" → three cells |
| `TEXTJOIN(delim, ignore_empty, range)` | Joins a range with a delimiter | "Delhi, Pune" |
| `VALUE(x)` | Text that looks like a number → number | "1,250" → 1250 |

{{xl_text}}

:::mistake Non-breaking spaces from web pages
Text copied from a website often contains a non-breaking space (character 160) that TRIM does not remove. Use `=TRIM(SUBSTITUTE(A2, CHAR(160), " "))`.
:::

## Turning "₹1,250.00" into a number

```excel
=VALUE(SUBSTITUTE(SUBSTITUTE(A2, "₹", ""), ",", ""))
```

## Exercise

Column A holds product codes like "ELEC-LAPTOP-0042". Extract the category ("ELEC") and the number (42 as a number).

+++ Show the solution
Category: `=TEXTBEFORE(A2, "-")`. Number: `=VALUE(TEXTAFTER(A2, "-", -1))`; `-1` means "after the last hyphen". Without TEXTAFTER: `=VALUE(RIGHT(A2, 4))` when the number always has 4 digits.
+++

@lesson date-functions | Date functions and the financial year | 20
summary: Dates are numbers, so you can add, subtract and group them. These functions handle month ends, working days and tenure.

| Function | Returns |
|---|---|
| `TODAY()`, `NOW()` | Today's date; date and time (recalculate on every change) |
| `DATE(y, m, d)` | A date from parts; `DATE(2026, 3, 31)` |
| `YEAR(d)`, `MONTH(d)`, `DAY(d)` | Parts of a date |
| `EOMONTH(d, n)` | Last day of the month n months away (0 = this month) |
| `EDATE(d, n)` | Same day n months later or earlier |
| `NETWORKDAYS(start, end, [holidays])` | Working days (Mon to Fri) including both ends, minus holidays |
| `WORKDAY(start, days, [holidays])` | The date after n working days |
| `DATEDIF(start, end, "Y")` | Complete years ("M" months, "D" days) |
| `WEEKDAY(d, 2)` | 1 for Monday to 7 for Sunday |
| `TEXT(d, "mmm-yy")` | The date as text, for labels |

{{xl_dates}}

## The Indian financial year

FY 2025-26 runs from 1 April 2025 to 31 March 2026. For a date in A2:

```excel
=IF(MONTH(A2)>=4, YEAR(A2), YEAR(A2)-1)          start year of the FY: 2025
="FY "&F2&"-"&RIGHT(F2+1, 2)                      label: FY 2025-26 (F2 holds the start year)
=INT(MOD(MONTH(A2)-4, 12)/3)+1                    FY quarter: April-June = Q1
```

Check the quarter formula on a few months: April gives MOD(0, 12) = 0, so INT(0/3)+1 = 1; June gives INT(2/3)+1 = 1; July gives INT(3/3)+1 = 2; January gives MOD(-3, 12) = 9, so INT(9/3)+1 = 4; March gives MOD(-1, 12) = 11, so INT(11/3)+1 = 4.

:::warning TEXT returns text
`TEXT(A2, "mmm-yy")` is great for chart labels but sorts alphabetically (Apr, Aug, Dec…). For grouping and sorting, keep a real date such as `=EOMONTH(A2, -1)+1` (first of the month) and format it as mmm-yy.
:::

## Exercise

An invoice dated in A2 is due 45 days later. Return the due date, and how many working days remain from today until the due date.

+++ Show the solution
Due date: `=A2+45`. Working days left: `=NETWORKDAYS(TODAY(), A2+45)`. Add a holiday range as the third argument for public holidays.
+++

@quiz
Q: Which function removes the extra spaces from "  priya   sharma "?
* TRIM
- CLEAN
- PROPER
- SUBSTITUTE
E: TRIM removes leading and trailing spaces and reduces inner runs of spaces to one.
Q: What does =TEXTAFTER("priya.sharma@kirana.in", "@") return?
- priya.sharma
* kirana.in
- @kirana.in
- in
E: TEXTAFTER returns everything after the first occurrence of the delimiter.
Q: What does =EOMONTH(DATE(2026,1,15), 0) return?
- 15-Jan-2026
* 31-Jan-2026
- 01-Feb-2026
- 28-Feb-2026
E: EOMONTH with 0 returns the last day of the same month.
Q: For a date in February 2026, which formula returns 2025, the start year of the Indian financial year?
* =IF(MONTH(A2)>=4, YEAR(A2), YEAR(A2)-1)
- =YEAR(A2)
- =YEAR(A2)+1
- =IF(MONTH(A2)<4, YEAR(A2), YEAR(A2)-1)
E: January to March belong to the FY that started the previous April.
Q: Why should you avoid TEXT(date, "mmm-yy") as the field you sort months by?
- TEXT is slow
* It returns text, which sorts alphabetically rather than in date order
- It only works for the current year
- It removes the day permanently from the source
E: Keep a real date for sorting and grouping; use TEXT for labels.
Q: Which function counts Monday-to-Friday working days between two dates, excluding listed holidays?
- WORKDAY
* NETWORKDAYS
- DATEDIF
- DAYS
E: NETWORKDAYS counts working days, including both end dates, minus holidays.
