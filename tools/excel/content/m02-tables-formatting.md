@module 02-tables-formatting
title: Tables, formatting and data validation
short: Tables and formatting
summary: Turn ranges into Excel Tables, format numbers so they read correctly, highlight what matters with conditional formatting, and stop bad data at entry with validation.
outcomes: Create an Excel Table and use structured references | Apply number, date and custom formats without changing the values | Write conditional formatting rules, including formula-based rules | Build drop-down lists and validation rules that prevent bad entries
@lesson excel-tables | Excel Tables and structured references | 16
summary: Ctrl+T is the single most useful habit in Excel: ranges that grow, formulas that fill themselves, and names you can read.

Select any cell in a list and press **Ctrl+T** (Insert > Table). Confirm *My table has headers*. You now have an **Excel Table** with:

- banded rows and filter buttons;
- automatic growth: a new row typed underneath joins the table, and every formula, chart, PivotTable and Power Query that uses it picks it up;
- calculated columns: a formula typed in one cell fills the whole column;
- a **Total Row** (Table Design > Total Row) that uses `SUBTOTAL`, so it respects filters.

Rename it straight away in **Table Design > Table Name**, for example `Sales`.

## Structured references

Inside a table, formulas use names instead of cell addresses:

```excel
=SUM(Sales[Revenue])                 total of the Revenue column
=[@Units]*[@UnitPrice]               this row's Units times this row's UnitPrice
=SUMIFS(Sales[Revenue], Sales[Region], "North")
=COUNTA(Sales[OrderID])              number of orders
```

`[@Column]` means "this row". These formulas read like sentences and never need to be extended when data grows.

:::mistake Blank rows and merged cells
A table, a PivotTable and Power Query all expect one header row, no blank rows and no merged cells. Unmerge (Home > Merge & Center > Unmerge) and use *Center Across Selection* (Format Cells > Alignment) for headings instead.
:::

## Exercise

Your Sales table has Units and UnitPrice. Add a Revenue column that fills itself and keeps working when new rows are added.

+++ Show the solution
Type `Revenue` in the first empty header cell to the right; the table expands. In the first data row type `=[@Units]*[@UnitPrice]` and press Enter. The calculated column fills down for every row, including rows added later.
+++

@lesson number-formats-conditional | Number formats and conditional formatting | 18
summary: Show values the way readers expect, and let colour point to what needs attention.

**Formatting changes how a value looks, not the value.** A cell showing 12% still holds 0.12; a cell showing ₹1.2L may hold 120000. Press **Ctrl+1** for Format Cells.

| You want | Format code | 1234567.891 shows as |
|---|---|---|
| Thousands separator, no decimals | `#,##0` | 1,234,568 |
| Indian grouping | `[>=10000000]##\,##\,##\,##0;[>=100000]##\,##\,##0;##,##0` | 12,34,568 |
| Millions with one decimal | `#,##0.0,,"M"` (each comma after the digits divides by 1,000) | 1.2M |
| Percentage | `0.0%` | 123456789.1% |
| Negative in brackets | `#,##0;(#,##0)` | 1,234,568 |
| Date | `dd-mmm-yyyy` | (for a date) 01-Apr-2025 |

:::note Rounding for display versus ROUND
A format with no decimals *shows* 1,234,568 but the cell still holds 1234567.891, and totals use the full value. Use `=ROUND(A1, 0)` when the stored value itself must be rounded, as in invoices.
:::

## Conditional formatting

**Home > Conditional Formatting** colours cells by rule:

- **Highlight Cells Rules**: greater than, between, duplicate values, text that contains.
- **Top/Bottom Rules**: top 10 items, above average.
- **Data Bars, Colour Scales, Icon Sets**: quick visual comparison in a column.
- **New Rule > Use a formula**: the most flexible. To shade the whole row of every order above ₹1,00,000 in A2:K1201, select A2:K1201 and use:

```excel
=$K2>100000
```

The `$` before K locks the column so every cell in the row checks column K; row 2 stays relative so each row checks itself.

## Exercise

Highlight every duplicate OrderID in column A of an export.

+++ Show the solution
Select column A's data, Home > Conditional Formatting > Highlight Cells Rules > Duplicate Values. To flag only the second and later copies, use a formula rule on A2:A1201: `=COUNTIF($A$2:A2, A2)>1`.
+++

@lesson data-validation | Drop-downs and data validation | 14
summary: Stop typos and impossible values before they get into the sheet.

**Data > Data Validation** restricts what can be typed in a cell.

| Allow | Use it for | Example setting |
|---|---|---|
| List | Fixed choices | Source: `North,South,East,West` or `=Regions` (a named range or table column) |
| Whole number | Counts | between 1 and 100 |
| Decimal | Rates | between 0 and 1 |
| Date | Dates in a window | between 01-04-2025 and 31-03-2026 |
| Text length | IDs, PIN codes | equal to 6 |
| Custom | Any formula | `=COUNTIF($A:$A, A2)=1` (no duplicates) |

Add an **Input Message** (a tip when the cell is selected) and an **Error Alert** (Stop, Warning or Information) so people know the rule.

:::tip Lists that grow
Point the list source at a table column through a name: create a table `Regions`, then Formulas > Name Manager > New, name `RegionList`, refers to `=Regions[Region]`. Use `=RegionList` as the source. New regions appear in the drop-down automatically.
:::

Validation only checks new typing. To find bad values already in a sheet, use **Data Validation > Circle Invalid Data**. Pasting over a cell also replaces its validation, so protect input sheets that others fill in.

## Exercise

Make B2:B500 accept only dates in FY 2025-26 (1 April 2025 to 31 March 2026), with a clear error message.

+++ Show the solution
Select B2:B500, Data > Data Validation. Allow: Date; Data: between; Start: 01-04-2025; End: 31-03-2026. Error Alert tab: Style Stop, message "Enter a date between 1 April 2025 and 31 March 2026."
+++

@quiz
Q: What happens when you type a value in the row directly below an Excel Table?
* The row joins the table and calculated columns fill into it
- Nothing; you must resize the table manually
- Excel creates a second table
- The value is rejected
E: Tables expand automatically, which is why charts and PivotTables built on them keep up with new data.
Q: In a table named Sales, what does =[@Units]*[@UnitPrice] calculate?
- The total of all units times all prices
* Units times UnitPrice for the same row
- An error, because @ is not allowed
- The average price
E: [@Column] refers to the value in the current row.
Q: A cell shows 12% after formatting. What value does it hold?
- 12
* 0.12
- "12%" as text
- 0.0012
E: Percentage format multiplies the stored value by 100 for display only.
Q: You select A2:K1201 and add the conditional formatting rule =$K2>100000. What is shaded?
- Only column K
* Entire rows where column K is above 100,000
- Only cell K2
- Every row, because K2 is fixed
E: The $ locks the column so every cell checks K; the relative row lets each row check itself.
Q: Which setting gives a drop-down list of choices in a cell?
- Conditional Formatting > Icon Sets
* Data Validation with Allow: List
- Format Cells > Custom
- Flash Fill
E: Data Validation lists create in-cell drop-downs.
Q: Why are merged cells a problem in a data table?
- They make the file larger
* Sorting, filtering, tables, PivotTables and Power Query expect one value per cell and one header row
- They cannot be printed
- They disable formulas in the workbook
E: Merged cells break the one-row-one-record structure; use Center Across Selection instead.
