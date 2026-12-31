---
slug: expense-claims-cleaning
title: Clean a messy expense-claims export
level: Beginner
datasets: expense_claims_raw.csv, expense_claims_raw.xlsx
summary: Turn a messy finance export (mixed date formats, ₹ symbols, stray spaces, inconsistent case, duplicates) into a clean table and an approvals summary, first with formulas and then with a refreshable Power Query.
hours: 4–6
skills: TRIM, PROPER, VALUE, SUBSTITUTE, date conversion, Remove Duplicates, Power Query, SUMIFS
---
## Business problem

The finance team of a mid-sized company exports employee expense claims every month from its claims portal. The export is messy, and every month someone spends half a day fixing it by hand before they can report approved spend by category. Your job: clean it once, report the numbers, and hand over a Power Query that does the cleaning on refresh.

## The data

{{datasets}}

| Column | What is wrong with it |
|---|---|
| ClaimID | Fine, but some rows appear twice (exact duplicates) |
| ClaimDate | Four formats mixed: `2025-06-14`, `14-06-2025`, `14 Jun 2025`, `14/06/2025` (all day first) |
| Employee | Extra spaces, UPPER and lower case |
| Category | Extra spaces and mixed case |
| Amount | Text such as `₹1,234.50`, `Rs. 1,234.50` and `1,234.50` |
| Status | `Approved`, `approved`, `Pending`, `Rejected` in mixed case |

## Tasks

1. **Profile.** Load the CSV, count rows, and list the problems you see (use `UNIQUE` on Category and Status, and `ISNUMBER` on the date column).
2. **Remove duplicates** on all columns and record how many rows went.
3. **Clean with formulas** in helper columns: `=PROPER(TRIM(C2))` for names and categories, `=PROPER(F2)` for status, and for amounts `=VALUE(SUBSTITUTE(SUBSTITUTE(SUBSTITUTE(E2,"Rs.",""),"₹",""),",",""))`.
4. **Convert dates.** Text to Columns with *Date: DMY* handles `14-06-2025` and `14/06/2025`; for the other formats use Power Query (step 6) or `DATEVALUE` after checking your regional settings.
5. **Report** approved spend by category with SUMIFS or a PivotTable, plus counts of Approved, Pending and Rejected claims.
6. **Rebuild it in Power Query**: Remove Duplicates, Trim and Capitalize Each Word on text, Replace Values for "Rs." "₹" and ",", type Decimal Number on Amount, type Date *Using Locale* English (India) on ClaimDate. Load as a table and build the PivotTable on it.

## Your numbers should match

| Check | Value |
|---|---|
| Rows in the raw export | {{ans_p3_raw}} |
| Exact duplicate rows removed | {{ans_p3_dupes}} |
| Clean claims | {{ans_p3_clean}} |
| Total claimed (all statuses) | {{ans_p3_total}} |
| Approved claims | {{ans_p3_approved_n}}, totalling {{ans_p3_approved}} |
| Pending / Rejected claims | {{ans_p3_pending}} / {{ans_p3_rejected}} |

Approved spend by category:

{{ans_p3_by_cat}}

:::tip If your totals are a little off
Check that every amount converted (no `#VALUE!` left), that Status was standardised before counting, and that duplicates were removed before summing.
:::

## Present it

Three bullet points for the finance manager: rows cleaned and duplicates removed, approved spend and its biggest categories, and how many claims are still pending. Add one recommendation, such as making the claims portal export dates and amounts in one fixed format.

## README template for your portfolio

```markdown
# Expense claims cleaning (Excel, Power Query)
**Problem:** Monthly claims export with mixed date formats, currency text, inconsistent case and duplicates.
**What I did:** Profiled the data, removed 14 duplicate rows, standardised text, converted amounts and dates, and built a refreshable Power Query.
**Result:** Approved spend by category in one click of Refresh; manual cleaning time cut from half a day to minutes.
**Skills:** TRIM, PROPER, SUBSTITUTE, VALUE, Remove Duplicates, Power Query, PivotTables.
```
