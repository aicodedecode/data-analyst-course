@module 11-job-ready
title: Job-ready Excel: speed, standards and interview tests
short: Job-ready Excel
summary: Work at the speed employers expect, build workbooks other people can trust, and pass the Excel tests in analyst interviews.
outcomes: Use the 25 shortcuts that save the most time | Structure a workbook with inputs, calculations and outputs, and document it | Check your own work before you send it | Approach timed Excel tests and case tasks in interviews
@lesson shortcuts-speed | Shortcuts and speed | 14
summary: The keyboard moves that make the biggest difference, grouped by what you are doing.

You do not need hundreds of shortcuts. These cover most of a working day (Windows; on a Mac, Cmd usually replaces Ctrl). The full list is on the [shortcuts page](@/reference/shortcuts.html).

| Doing | Keys |
|---|---|
| Move to / select the edge of data | Ctrl+Arrow / Ctrl+Shift+Arrow |
| Make a table / turn filters on | Ctrl+T / Ctrl+Shift+L |
| Format cells | Ctrl+1 |
| Toggle absolute reference | F4 |
| AutoSum | Alt+= |
| Fill down / right | Ctrl+D / Ctrl+R |
| Same entry in all selected cells | Ctrl+Enter |
| Flash Fill | Ctrl+E |
| Paste Special (values, formats) | Ctrl+Alt+V |
| Today's date | Ctrl+; |
| Show formulas | Ctrl+` |
| Insert / delete rows or columns | Ctrl+Shift++ / Ctrl+- |
| Quick chart | Alt+F1 |
| Refresh all queries and PivotTables | Ctrl+Alt+F5 |
| Ribbon by keyboard | Alt, then the letters shown |

:::tip Paste values, the safe way
To freeze formula results as numbers: copy, then **Ctrl+Alt+V, V, Enter**. Do it on a copy of the sheet if the formulas may be needed again.
:::

## Exercise

Without the mouse: select a 5,000-row list from A1, turn it into a table and add filters. Which keys?

+++ Show the solution
Click A1, then **Ctrl+T**, Enter (the table comes with filters on). Or Ctrl+Shift+End to select, then Ctrl+Shift+L for filters only.
+++

@lesson excel-at-work | Workbooks people trust, and Excel interview tests | 22
summary: The standards that make your files easy to review, and how to approach a timed Excel test.

## Structure

Keep three kinds of sheet apart:

1. **Inputs**: raw data (as tables) and assumptions (rates, targets), clearly labelled.
2. **Calculations**: formulas only, no typed numbers.
3. **Outputs**: the report, dashboard or summary that people read.

Add a **README** sheet: purpose, data source and date, who owns it, and what each sheet does. Use clear table and sheet names (`Sales`, `Targets`, not `Sheet3`).

## Check before you send

| Check | How |
|---|---|
| Totals reconcile | Grand total of the report = SUM of the raw column |
| Counts make sense | Rows in = rows out, minus documented removals |
| Spot-check | Recalculate two numbers by hand or with a filter |
| No hard-coded numbers in formulas | Ctrl+` and scan, or Go To Special > Constants |
| Errors | Ctrl+F for "#" in values, or `=SUMPRODUCT(--ISERROR(range))` |
| Units and labels | ₹ or ₹ lakh? FY or calendar year? |

## Excel tests in interviews

Many analyst hiring processes in India include a 30 to 60 minute Excel test: a dataset and five to ten questions. Typical tasks:

- clean a column (TRIM, text to numbers, dates);
- add a lookup column with XLOOKUP or VLOOKUP;
- answer totals and counts with SUMIFS/COUNTIFS or a PivotTable;
- build a PivotTable with grouping and % of total;
- make one clear chart with a takeaway title;
- write two or three insights in plain words.

:::tip How to approach it
Read all questions first. Convert the data to a table. Answer the quick ones, then the harder ones. Put each answer on a clearly labelled sheet, leave formulas visible (graders check method, not just numbers), and finish with a short summary of insights and any data issues you found.
:::

Practise with the three [portfolio projects](@/projects/) under time pressure and with the [interview questions](@/interview.html).

## Exercise

You are asked: "Which region grew fastest from Q1 to Q2?" List the steps you would take in a timed test.

+++ Show a model answer
1. Convert the data to a table; check dates are real dates. 2. Add an FY quarter column (module 6) or group dates by quarter in a PivotTable. 3. PivotTable: Region in Rows, Quarter in Columns, Sum of Revenue. 4. Add growth `=(Q2-Q1)/Q1` next to it (or Show Values As % Difference From previous). 5. Sort by growth and state the answer with the number: "West grew fastest, +18% from Q1 to Q2."
+++

@quiz
Q: Which shortcut opens Format Cells?
* Ctrl+1
- Ctrl+F
- Alt+F1
- Ctrl+Shift+F
E: Ctrl+1 opens Format Cells on Windows (Cmd+1 on a Mac).
Q: Which is the safest workbook structure for a report others will review?
- Everything on one sheet so nothing is missed
* Separate inputs, calculations and outputs, plus a README sheet
- Typed numbers in formulas so they are visible
- Hidden sheets with no labels
E: Separation and documentation make workbooks checkable.
Q: How do you quickly find typed numbers inside calculation sheets that should be formulas?
- Sort the sheet
* Home > Find & Select > Go To Special > Constants (Numbers)
- Ctrl+E
- Format Painter
E: Go To Special selects constants so you can spot hard-coded values.
Q: In a timed Excel test, why leave formulas visible rather than pasting values?
* Graders check your method as well as the answer
- Values are not allowed in tests
- Formulas make the file smaller
- Excel cannot save values
E: Visible formulas show how you reached each answer.
Q: What does Ctrl+Alt+V, V, Enter do after copying cells?
- Pastes formats only
* Pastes values only
- Pastes a link
- Transposes the data
E: Paste Special > Values freezes results as constants.
