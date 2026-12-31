@module 08-cleaning-power-query
title: Data cleaning and Power Query in Excel
short: Cleaning and Power Query
summary: A repeatable checklist for messy exports, then Power Query: import, clean, reshape, merge and append data with steps that replay every month at the press of Refresh.
outcomes: Profile a dataset and fix duplicates, spaces, types and blanks | Import CSV and Excel files with Power Query and apply cleaning steps | Merge (join) and append queries, and unpivot wide data | Load results to a table or the Data Model and refresh them
@lesson cleaning-checklist | A data-cleaning checklist | 18
summary: What to check before you analyse anything, and the Excel tools for each problem.

Analysts spend a large share of their time cleaning. Work through the same checklist every time and write down what you changed.

| Check | How to find it | Fix |
|---|---|---|
| Duplicates | `COUNTIF` flag, conditional formatting | Data > Remove Duplicates (choose the key columns) |
| Extra spaces, odd case | `LEN(A2)<>LEN(TRIM(A2))` | `TRIM`, `PROPER`, or Power Query Format > Trim |
| Numbers stored as text | Left-aligned, green triangles, `ISTEXT` | Text to Columns > Finish, `VALUE`, `--` |
| Dates as text or mixed formats | `ISNUMBER(A2)` is FALSE | Text to Columns (Date: DMY), `DATE`, Power Query with locale |
| Blanks | Filter (Blanks), `COUNTBLANK` | Fill from above (Go To Special > Blanks, `=A2`, Ctrl+Enter), or leave and document |
| Inconsistent categories | `UNIQUE` on the column | Find & Replace, a mapping table with XLOOKUP |
| Outliers and impossible values | Sort, `MIN`/`MAX`, a quick chart | Check the source; flag rather than delete |

{{xl_dupes}}

:::warning Keep the raw data
Never clean in the only copy. Keep the export untouched on a `Raw` sheet (or file) and clean in a separate sheet or in Power Query, so every step can be checked and redone.
:::

## Remove Duplicates, carefully

**Data > Remove Duplicates** deletes rows in place. Tick only the columns that define a duplicate (usually the ID). Count rows before and after, and report the difference: "294 rows in the export, 14 exact duplicates removed, 280 claims analysed."

## Exercise

A column of dates arrived as text like "15/01/2026" (day first). Convert it to real dates without Power Query.

+++ Show the solution
Select the column, **Data > Text to Columns**, Delimited, Next, untick all delimiters, Next, Column data format: **Date: DMY**, Finish. Or with a formula: `=DATE(RIGHT(A2,4), MID(A2,4,2), LEFT(A2,2))`.
+++

@lesson power-query-basics | Power Query basics | 22
summary: Record your cleaning once as steps, then refresh it every month instead of repeating it by hand.

Power Query (Data > Get & Transform) imports data and applies transformation **steps** that it remembers. Next month you drop the new file in the same place and press **Refresh**.

1. **Data > Get Data > From File > From Text/CSV** (or From Workbook, From Folder). Pick the file, then **Transform Data** to open the Power Query Editor.
2. Each change you make is added to **Applied Steps** on the right. Click a step to see the data at that point; delete or reorder steps freely.
3. **Home > Close & Load To…** loads the result as a table on a sheet, a PivotTable, or only a connection (and optionally the Data Model).
4. **Data > Refresh All** (Ctrl+Alt+F5) reruns every step on the latest data.

## The cleaning steps you will use most

| Step | Where in the editor |
|---|---|
| Set data types | Click the type icon in a column header; for dates in day-month order use *Using Locale…* English (India) |
| Trim and clean text | Transform > Format > Trim / Clean / Capitalize Each Word |
| Remove duplicates | Select key columns > Home > Remove Rows > Remove Duplicates |
| Remove blank or error rows | Home > Remove Rows |
| Replace values | Transform > Replace Values (e.g. "₹" with nothing) |
| Split a column | Home > Split Column > By Delimiter |
| Fill down blanks | Transform > Fill > Down |
| Add a column | Add Column > Custom Column, or Column From Examples |
| Filter rows | The filter button on a column header |

:::tip From Folder for monthly files
Put each month's export in one folder and use **Get Data > From Folder > Combine & Transform**. Power Query appends every file with the same steps; a new month's file is included on the next refresh.
:::

Behind each step Power Query writes code in the **M** language (View > Advanced Editor). You do not need to write M to use Power Query, but reading it helps; the Power BI track covers M in depth, and the same Power Query engine runs in both tools.

## Exercise

Your monthly expense export has amounts like "Rs. 1,250.00" and "₹980.50". List the Power Query steps to turn the column into numbers.

+++ Show the solution
Select the Amount column: Replace Values "Rs." with nothing; Replace Values "₹" with nothing; Replace Values "," with nothing; Transform > Format > Trim; then set the data type to Decimal Number. Five steps in Applied Steps, replayed on every refresh.
+++

@lesson power-query-combine | Merge, append and unpivot | 20
summary: Join tables on a key, stack tables with the same columns, and turn wide month columns into a tidy list.

## Append: stack rows

**Home > Append Queries** stacks tables with the same columns, such as North, South, East and West sales files, into one. Columns are matched by name, so check the headers are spelled the same.

## Merge: join on a key

**Home > Merge Queries** is a lookup for whole tables. Pick the two queries and click the key column in each (for example Orders[CustomerID] and Customers[CustomerID]), then choose the **join kind**:

| Join kind | Keeps |
|---|---|
| Left outer (default) | All rows of the first table, matches from the second |
| Inner | Only rows that match in both |
| Left anti | Rows of the first table with **no** match: perfect for "orders with an unknown customer" |
| Full outer | Everything from both |

After merging, click the expand icon on the new column and tick the fields you want (City, Segment). This replaces thousands of XLOOKUP formulas and refreshes with the data.

## Unpivot: wide to long

Budgets often arrive with one column per month (Apr, May, … Mar). PivotTables, charts and Power BI want one row per item per month. Select the ID columns, then **Transform > Unpivot Other Columns**: you get *Attribute* (the month) and *Value* (the amount). Rename them Month and Budget.

:::mistake Merging on dirty keys
If keys have trailing spaces or different case, the merge finds fewer matches. Trim and clean both key columns before merging, then check the row count: a left join should never have more rows than the left table unless the right table has duplicate keys.
:::

## Exercise

You have Orders (OrderID, CustomerID, Amount) and Customers (CustomerID, City). Find orders whose CustomerID does not exist in Customers.

+++ Show the solution
Merge Queries: Orders first, Customers second, key CustomerID in both, Join Kind **Left Anti**. The result lists only unmatched orders; load it as a check table and keep it at zero rows.
+++

@quiz
Q: Where do the cleaning steps you apply in Power Query appear?
* In the Applied Steps list, which replays on every refresh
- In a macro that you must run manually
- As formulas in the worksheet cells
- Nowhere; they are applied once
E: Applied Steps are saved and rerun on refresh, which is the main reason to use Power Query.
Q: Which merge join kind returns orders that have no matching customer?
- Inner
- Left outer
* Left anti
- Full outer
E: An anti join keeps rows from the first table with no match in the second.
Q: Budget data has one column per month. Which Power Query step makes it one row per item per month?
- Transpose
* Unpivot Other Columns
- Group By
- Append
E: Unpivoting turns column headers into values in an Attribute column.
Q: You need to combine 12 monthly CSV files with identical columns and include next month's file automatically. What is the best approach?
- Copy and paste each file into one sheet
* Get Data > From Folder > Combine & Transform
- VLOOKUP across 12 workbooks
- Merge Queries 11 times
E: From Folder appends every file in the folder and picks up new files on refresh.
Q: Before analysing an export, what should you do with the raw data?
* Keep an untouched copy and clean in a separate sheet or in Power Query
- Clean it in place to save space
- Delete rows with any blank cell
- Sort it so duplicates disappear
E: Keeping the raw data makes every cleaning step checkable and repeatable.
Q: After a left outer merge, the result has more rows than the left table. Why?
- Power Query added blank rows
* The right table has duplicate keys, so some left rows matched more than once
- The left table had blanks
- The join kind was anti
E: Duplicate keys on the lookup side multiply matching rows. Deduplicate the right table first.
