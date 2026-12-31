@module 09-pivots-charts
title: PivotTables, charts and dashboards
short: PivotTables and charts
summary: Summarise thousands of rows in seconds with PivotTables, choose the right chart for the question, and assemble a one-page interactive dashboard with slicers.
outcomes: Build PivotTables with rows, columns, values and filters, and group dates | Use Show Values As, calculated fields, slicers, timelines and GETPIVOTDATA | Choose a chart type that matches the question and format it cleanly | Lay out a one-page dashboard with KPIs, charts and slicers that work together
@lesson pivottables | PivotTables | 22
summary: Drag fields into four boxes and get a summary that would take dozens of SUMIFS formulas.

Click a cell in your table (ideally an Excel Table, so the source grows), then **Insert > PivotTable** (or **Alt, N, V, T**). Choose *New Worksheet*. In the **PivotTable Fields** pane, drag fields into:

| Area | Does | Example |
|---|---|---|
| Rows | One row per distinct value | Region |
| Columns | One column per distinct value | Product |
| Values | Aggregates a field (Sum, Count, Average, Max…) | Sum of Revenue |
| Filters | Filters the whole PivotTable | Financial year |

{{xl_pivot}}

The check formula in the example is the habit to keep: verify one cell of every new PivotTable with a SUMIFS or the filtered status bar before you send it.

## Things to set straight away

- **Value Field Settings** (right-click a value): change Sum to Count or Average, and set a **Number Format** so it sticks.
- **Group dates**: right-click a date in Rows > Group > Months and Years (or Quarters).
- **Design > Report Layout > Show in Tabular Form** and **Repeat All Item Labels** make the PivotTable easy to copy or use as data.
- **Refresh**: PivotTables do not update automatically. Right-click > Refresh, or Data > Refresh All. When the source is an Excel Table, new rows are included on refresh.

:::mistake Counting with Sum
If a field holds text or blanks, the PivotTable defaults to **Count** instead of Sum. If a numbers column defaults to Count, some cells are text: fix the source, not the PivotTable.
:::

## Exercise

From the Kirana Kart sales data, build a PivotTable of revenue by month (rows) and region (columns), with a grand total.

+++ Show the solution
Insert > PivotTable from the table. OrderDate to Rows, then right-click a date > Group > Months and Years. Region to Columns. Revenue to Values (Sum), number format `#,##0`. Grand totals are on by default (Design > Grand Totals).
+++

@lesson pivot-advanced | Show Values As, slicers and GETPIVOTDATA | 18
summary: Percent of total, running totals, interactive filters, and pulling one PivotTable number into a report.

## Show Values As

Right-click a value > **Show Values As**:

| Option | Answers |
|---|---|
| % of Grand Total | Each region's share of all revenue |
| % of Column Total / % of Row Total | Mix within a month or product |
| Difference From / % Difference From (previous) | Month-on-month change |
| Running Total In | Year-to-date revenue |
| Rank Largest to Smallest | Rank of each rep |

Add the same field to Values twice to show the amount and its share side by side.

## Calculated fields

**PivotTable Analyze > Fields, Items & Sets > Calculated Field** creates a field from other fields, such as `Avg price = Revenue / Units`. A calculated field works on the **sums**, so ratios come out right at every level. (In the Data Model you write DAX measures instead: module 10.)

## Slicers and timelines

**PivotTable Analyze > Insert Slicer** adds clickable filter buttons; **Insert Timeline** adds a date slider. Right-click a slicer > **Report Connections** to connect one slicer to several PivotTables built on the same source. This is how a dashboard's filters work.

## GETPIVOTDATA

Typing `=` and clicking a PivotTable cell creates a formula like:

```excel
=GETPIVOTDATA("Revenue", $A$3, "Region", "South", "Product", "Laptop")
```

It keeps returning the South-Laptop value even when the layout changes. Replace "South" with a cell reference to build report tables. If you prefer plain references, turn it off in PivotTable Analyze > Options > Generate GetPivotData.

## Exercise

Show each sales rep's revenue and their share of total revenue in one PivotTable, ranked from highest.

+++ Show the solution
SalesRep in Rows; Revenue in Values twice. Second one: Show Values As > % of Grand Total. Then sort Rows by Sum of Revenue, largest to smallest (right-click a value > Sort).
+++

@lesson charts | Choose and format the right chart | 18
summary: Pick the chart from the question, not from the gallery, and remove everything that does not help the reader.

| The question | Chart |
|---|---|
| How do categories compare? | Bar (long labels) or column |
| How did it change over time? | Line (many periods) or column (few) |
| Actual versus target over time | Combo: columns for actual, line for target |
| What is the share of a whole? | 100% stacked bar; a pie only for 2 or 3 slices |
| How do two measures relate? | Scatter |
| What made up the change from A to B? | Waterfall |
| How is a value distributed? | Histogram |

**Insert > Recommended Charts** (or select data and press **Alt+F1**) is a good start. Then:

1. Write the **title as the takeaway**: "South overtook North in Q3", not "Revenue by region".
2. Delete gridlines, borders and legends you do not need; label bars directly instead.
3. Sort bars from largest to smallest.
4. Start bar and column axes at zero. Line charts may start elsewhere if you label the axis.
5. Use one highlight colour for the point you are making and grey for the rest.
6. No 3-D effects: they distort sizes.

:::tip Sparklines
**Insert > Sparklines > Line** puts a tiny trend chart inside a cell, ideal next to each row of a KPI table.
:::

## Exercise

A manager asks: "Are we hitting monthly targets?" You have Month, Revenue and Target. Which chart, and what title?

+++ Show the solution
A combo chart: clustered columns for Revenue, a line for Target (Insert > Combo). Title with the answer, for example "Revenue beat target in 7 of 12 months; missed every month of Q3".
+++

@lesson dashboards | Build a one-page dashboard | 22
summary: KPIs on top, the main trend, the breakdowns, and slicers that drive everything: a layout managers can read in ten seconds.

A dashboard answers a few recurring questions on one screen. Build it from PivotTables and PivotCharts that share one source, so a single set of slicers filters everything.

## A layout that works

1. **Top row: 3 to 5 KPI cards**: Revenue, Orders, Average order value, % of target. Each card is a cell linked to a PivotTable value (`=GETPIVOTDATA(...)`) or a SUMIFS, formatted large.
2. **Middle: the main trend**: revenue by month, actual versus target.
3. **Bottom: breakdowns**: revenue by region and top 5 products.
4. **Left or top: slicers** for Region, Category and a timeline for date.

## Build steps

1. Keep data on a `Data` sheet as an Excel Table; build PivotTables on a hidden `Calc` sheet.
2. Insert PivotCharts from each PivotTable (PivotTable Analyze > PivotChart), cut and paste them onto a `Dashboard` sheet.
3. Add slicers from one PivotTable, then connect each slicer to every PivotTable with **Report Connections**.
4. Turn off gridlines (View > Gridlines), align charts with the Alt key held while dragging (snaps to cells), and use one colour palette.
5. Hide field buttons on charts (PivotChart Analyze > Field Buttons).
6. Test: click each slicer and check that every visual and KPI changes together.

:::note Excel dashboard or Power BI?
An Excel dashboard is perfect for a team that lives in Excel and for data up to a few hundred thousand rows. When many people need secure, refreshed, shared reports, the same design moves to Power BI (the next track after SQL).
:::

## Exercise

Write the four KPI definitions for a sales dashboard as formulas on the Sales table, for the whole dataset.

+++ Show the solution
Revenue `=SUM(Sales[Revenue])`; Orders `=COUNTA(Sales[OrderID])`; Average order value `=SUM(Sales[Revenue])/COUNTA(Sales[OrderID])`; Units `=SUM(Sales[Units])`. For the Kirana Kart project data these give {{ans_p1_revenue}}, {{ans_p1_orders}}, {{ans_p1_aov}} and {{ans_p1_units}}.
+++

@quiz
Q: In a PivotTable, which area creates one row per distinct value of a field?
* Rows
- Values
- Filters
- Columns
E: Rows lists each distinct item down the side; Values aggregates.
Q: You add new rows to the source table. What must you do for the PivotTable to include them?
- Nothing; it updates instantly
* Refresh the PivotTable
- Rebuild it from scratch
- Press F9
E: PivotTables update on Refresh. If the source is an Excel Table, new rows are included automatically on refresh.
Q: Which Show Values As option gives year-to-date revenue by month?
- % of Grand Total
* Running Total In
- Difference From
- Rank Largest to Smallest
E: Running Total In accumulates values along the chosen field.
Q: How do you make one slicer filter three PivotTables built on the same source?
- Copy the slicer three times
* Use the slicer's Report Connections to tick all three PivotTables
- Group the PivotTables
- Use a timeline instead
E: Report Connections links a slicer to several PivotTables that share a cache.
Q: Which chart best shows actual revenue against a monthly target?
- Pie
- 3-D column
* Combo: columns for actual, a line for target
- Scatter
E: A combo chart compares two series of different kinds on the same months.
Q: A Revenue field lands in Values as Count of Revenue. What does that usually mean?
* Some cells in the source column are text or blank
- The PivotTable is corrupted
- Revenue has negative values
- The workbook is in manual calculation
E: Excel defaults to Count when a field contains non-numeric cells. Fix the source data.
