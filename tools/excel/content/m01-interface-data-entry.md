@module 01-interface-data-entry
title: The workbook, data entry and sorting
short: Interface and data entry
summary: Find your way around a workbook, enter data that formulas can use, move fast with the keyboard, and sort and filter a list.
outcomes: Name the parts of a workbook and navigate with the keyboard | Enter numbers, dates and text so Excel stores the right type | Use Fill Handle, Flash Fill and Ctrl+Enter to enter data fast | Sort by several columns and filter a list without breaking it
@lesson workbook-basics | Workbooks, sheets, cells and ranges | 12
summary: The vocabulary every other lesson uses, and the keyboard moves that make you fast.

A **workbook** is the file (.xlsx). It holds **worksheets** (tabs). A worksheet is a grid of **cells**, each addressed by column letter and row number: `C7` is column C, row 7. A **range** is a rectangle of cells written with a colon: `A1:E9` is columns A to E, rows 1 to 9. A whole column is `A:A`; a whole row is `5:5`.

| Part | What it does |
|---|---|
| Ribbon | Commands grouped in tabs: Home, Insert, Formulas, Data, Review, View |
| Name Box (left of the formula bar) | Shows the active cell; type `D500` and press Enter to jump there |
| Formula bar | Shows what is really in the cell: the formula, not the displayed result |
| Status bar (bottom) | Select numbers to see their Sum, Average and Count without a formula |
| Sheet tabs | Right-click to rename, colour, move or copy a sheet |

## Move like an analyst

| Keys (Windows) | Does |
|---|---|
| Ctrl+Arrow | Jump to the edge of the data block |
| Ctrl+Shift+Arrow | Select to the edge of the data block |
| Ctrl+Home / Ctrl+End | First cell / last used cell |
| Ctrl+Page Down / Up | Next / previous sheet |
| Ctrl+Space / Shift+Space | Select the column / the row |
| F2 | Edit the active cell |

:::tip Check the last row in one second
Click any cell in column A of a list and press Ctrl+Down. The row number tells you how many records there are (minus the header). If it stops early, there is a blank cell in the column.
:::

## Exercise

In a new sheet, type numbers in A1:A10 and select them. Without writing a formula, where can you see their total and average?

+++ Show the answer
In the status bar at the bottom right. Right-click the status bar to add Minimum, Maximum and Numerical Count.
+++

@lesson data-entry | Enter data that formulas can use | 16
summary: Numbers, dates and text are different types. Enter them correctly and fill long columns fast.

Excel stores three main kinds of value. **Numbers** align right and can be added. **Text** aligns left. **Dates** are numbers underneath: Excel counts days from 1 January 1900 (day 1), so 1 April 2025 is stored as 45748 and only *displayed* as a date. That is why you can subtract one date from another to get days between them.

:::mistake Numbers stored as text
A CSV export often brings numbers in as text (left-aligned, with a green triangle). SUM ignores them silently, so totals come out too low. Select the column, click the warning icon and choose *Convert to Number*, or use **Data > Text to Columns > Finish**.
:::

## Type dates Excel understands

Type dates in a format your regional settings accept, such as `2025-04-01` (always safe) or `01-04-2025` on Indian settings. If the cell aligns left after you press Enter, Excel stored text, not a date.

## Fill fast

- **Fill Handle**: drag the small square at the bottom right of a selection. `Jan` fills Feb, Mar…; `1, 2` (two cells selected) fills 3, 4…. Double-click the handle to fill down as far as the column next to it has data.
- **Ctrl+D** fills the cell above down into the selection; **Ctrl+Enter** puts what you typed into every selected cell.
- **Flash Fill (Ctrl+E)**: type the result you want for one or two rows (for example the first name from "Priya Sharma") and press Ctrl+E. Excel spots the pattern and fills the rest. It is a one-off fill, not a formula: it will not update if the source changes.
- **Alt+Enter** starts a new line inside a cell.

## Exercise

Column A holds full names like "Priya Sharma". Get first names into column B for 500 rows in under ten seconds.

+++ Show the solution
Type `Priya` in B2, press Enter, then press **Ctrl+E** in B3. Flash Fill completes the column. Check a few rows with middle names; if the source will change later, use a formula instead (`=TEXTBEFORE(A2, " ")`, taught in module 6).
+++

@lesson sort-filter | Sort and filter a list safely | 14
summary: Sort by several levels, filter by value, colour and condition, and avoid the mistake that scrambles a dataset.

## Sort

Click one cell inside the list, then **Data > Sort**. Add levels: for example Region A to Z, then Revenue largest to smallest. Excel detects the header row and sorts whole rows together.

:::mistake Sorting one column alone
If you select only one column and sort, Excel asks whether to expand the selection. Choosing *Continue with the current selection* sorts that column on its own and breaks every row. Always click a single cell in the list (or select the whole table) before sorting. If it happens, press Ctrl+Z immediately.
:::

## Filter

**Ctrl+Shift+L** turns filter buttons on and off. Each button offers:

- tick boxes for values, and a search box;
- **Number Filters** (greater than, top 10, above average) and **Date Filters** (this month, last quarter, between);
- filter by cell or font colour.

Filtered rows are hidden, not deleted. The status bar shows "12 of 1,200 records found". Use `SUBTOTAL(109, E2:E1201)` or `AGGREGATE` if you need a total that respects the filter; SUM counts hidden rows too.

## Freeze the header

**View > Freeze Panes > Freeze Top Row** keeps headers visible as you scroll. Freeze Panes (with a cell selected) freezes rows above and columns left of that cell.

## Exercise

From a sales list, show only North region orders above ₹50,000, sorted by revenue from largest to smallest.

+++ Show the solution
Ctrl+Shift+L, then Region: tick only North. Revenue button: Number Filters > Greater Than > 50000. Then Revenue button again: Sort Largest to Smallest. The sort applies to the visible rows and keeps rows intact.
+++

@quiz
Q: Which reference means columns A to E and rows 1 to 9?
* A1:E9
- A1-E9
- A:E,1:9
- E9:A1 only
E: A colon joins the top-left and bottom-right cells of a range. (E9:A1 also works, but A1:E9 is the standard way to write it.)
Q: A column of amounts aligns to the left and SUM gives 0. What is the likely cause?
- Calculation is manual
* The numbers are stored as text
- The column is hidden
- SUM only works on tables
E: Text values align left by default and SUM ignores them. Convert them to numbers first.
Q: What does Flash Fill (Ctrl+E) produce?
- A formula that updates when the source changes
* Static values that follow the pattern you typed
- A PivotTable
- A Power Query step
E: Flash Fill writes values once; it does not recalculate.
Q: You select only the Revenue column and sort it, choosing "Continue with the current selection". What happens?
- Nothing, Excel refuses
* Revenue is sorted on its own and no longer matches the other columns of each row
- The whole table is sorted correctly
- Only filtered rows are sorted
E: Sorting one column alone breaks row integrity. Undo with Ctrl+Z.
Q: You filter a list to 12 rows. Which formula totals only the visible rows of E2:E1201?
- =SUM(E2:E1201)
* =SUBTOTAL(109, E2:E1201)
- =SUMIF(E2:E1201, "visible")
- =TOTAL(E2:E1201)
E: SUBTOTAL with function number 109 sums visible cells only; SUM includes hidden rows.
Q: How does Excel store the date 1 April 2025?
- As the text "01-04-2025"
* As a serial number counting days since 1 January 1900, shown with a date format
- As three separate numbers
- As seconds since 1970
E: Dates are numbers underneath, which is why date arithmetic works.
