@module 03-formulas
title: Formulas, references and conditional totals
short: Formulas and references
summary: Write formulas that are correct when copied, total and count by conditions with SUMIFS and COUNTIFS, and find and fix errors fast.
outcomes: Write formulas with the right operator precedence | Choose relative, absolute and mixed references and use F4 | Total, count, average and find max/min by one or more conditions | Read Excel's error values and trace a formula back to its inputs
@lesson formula-basics | Formula basics and operator order | 12
summary: Every formula starts with =. Know the order Excel calculates in, and the handful of functions you will use every day.

A formula starts with `=` and can mix numbers, cell references, operators and functions:

```excel
=B2*C2                 multiply
=SUM(E2:E9)            add a range
=(B2-C2)/C2            growth: brackets first
=A2&" "&B2             join text with &
```

## Order of operations

Excel calculates `^` (power), then `*` and `/`, then `+` and `-`, left to right within the same level. Comparison operators (`=`, `<>`, `>`, `<`, `>=`, `<=`) come last and return TRUE or FALSE. So `=10+20/10` is 12, not 3. Use brackets to make intent obvious: `=(10+20)/10` is 3.

## The everyday functions

| Function | Returns |
|---|---|
| `SUM(range)` | Total |
| `AVERAGE(range)` | Mean (ignores blanks and text) |
| `COUNT(range)` | How many numbers |
| `COUNTA(range)` | How many non-empty cells |
| `COUNTBLANK(range)` | How many empty cells |
| `MIN(range)`, `MAX(range)` | Smallest, largest |
| `MEDIAN(range)` | Middle value: better than the average for salaries |
| `ROUND(x, n)` | x rounded to n decimals |

**Alt+=** inserts SUM for the column above. Typing `=SU` shows a list of functions: press Tab to accept one.

:::tip Percent change
Growth from last year (B2) to this year (C2) is `=(C2-B2)/B2`, formatted as %. If last year can be zero, wrap it: `=IF(B2=0, "", (C2-B2)/B2)`.
:::

## Exercise

Last year's revenue is in B2 (₹40,00,000) and this year's in C2 (₹46,00,000). Write the growth formula and give the result.

+++ Show the solution
`=(C2-B2)/B2` gives 0.15, shown as **15%** with a percentage format. Without brackets, `=C2-B2/B2` would compute C2 minus 1.
+++

@lesson references | Relative, absolute and mixed references | 16
summary: Why a formula breaks when you copy it, and how one dollar sign fixes it.

When you copy a formula, Excel shifts its references by the same number of rows and columns. That is a **relative** reference, and it is usually what you want: `=B2*C2` in row 2 becomes `=B3*C3` in row 3.

Sometimes one input must stay fixed, such as a commission rate in one cell. Lock it with `$`:

| Reference | Copy down | Copy right |
|---|---|---|
| `H1` relative | changes row | changes column |
| `$H$1` absolute | fixed | fixed |
| `H$1` mixed | row fixed | changes column |
| `$H1` mixed | changes row | column fixed |

Press **F4** (Windows) or **Cmd+T** (Mac) while the cursor is on a reference to cycle through the four types.

{{xl_absolute}}

:::mistake Forgetting the $
With `=B2*H1` in C2, filling down gives `=B3*H2`, `=B4*H3`: empty cells, so every commission after the first is 0. The fix is `=B2*$H$1`.
:::

## Mixed references for a grid

A price-discount grid with prices down column A (A3:A7) and discount rates across row 2 (B2:F2) needs one formula, typed in B3 and filled across and down:

```excel
=$A3*(1-B$2)
```

`$A` keeps every column reading the prices in A; `$2` keeps every row reading the rates in row 2.

## Exercise

Units are in B2:B50 and a GST rate of 18% is in F1. Write the tax formula for C2 that you can fill down.

+++ Show the solution
`=B2*$F$1`. Only F1 is locked; B2 must stay relative so each row uses its own units. (In a table, use a named cell instead: name F1 `GST` and write `=[@Amount]*GST`.)
+++

@lesson conditional-aggregation | SUMIFS, COUNTIFS and AVERAGEIFS | 20
summary: The functions behind most MIS reports: totals and counts that meet one or more conditions.

`SUMIFS` adds numbers whose rows meet every condition:

```excel
=SUMIFS(sum_range, criteria_range1, criteria1, [criteria_range2, criteria2], ...)
```

`COUNTIFS`, `AVERAGEIFS`, `MAXIFS` and `MINIFS` take the same criteria pairs. All ranges must be the same size. Conditions are combined with AND; for OR, add two SUMIFS together.

{{xl_conditional}}

## Writing criteria

| Condition | Criteria argument |
|---|---|
| Equals text | `"North"` (not case-sensitive) |
| Equals a cell | `H2` |
| Greater than a number | `">50000"` |
| Greater than a cell | `">"&H2` |
| Not equal | `"<>Cancelled"` |
| Starts with | `"Lap*"` (`*` any characters, `?` one character) |
| Not blank | `"<>"` |
| Dates in a month | two criteria on the same column: `">="&DATE(2025,4,1)` and `"<"&DATE(2025,5,1)` |

:::mistake Criteria inside the quotes
`">H2"` compares with the text "H2", not the cell. Join the operator and the cell: `">"&H2`.
:::

## A summary table that fills itself

With regions in G2:G5, put `=SUMIFS($E$2:$E$9, $A$2:$A$9, G2)` in H2 and fill down. Locking the data ranges and leaving G2 relative is the pattern behind most management reports. (Module 7 shows a one-formula version with UNIQUE.)

## Exercise

Using the sales sheet above, count the orders by Priya and total her revenue. What are the two results?

+++ Show the solution
`=COUNTIFS(B2:B9, "Priya")` returns **3** and `=SUMIFS(E2:E9, B2:B9, "Priya")` returns **3,09,400** (104,000 + 156,000 + 49,400).
+++

@lesson errors-auditing | Error values and formula auditing | 14
summary: What each error means, how to trace a wrong number to its source, and when (and when not) to hide errors.

| Error | Means | Typical fix |
|---|---|---|
| `#DIV/0!` | Division by zero or a blank | `IF(B2=0, "", A2/B2)` |
| `#N/A` | A lookup found no match | Check spelling and spaces; use XLOOKUP's *if_not_found* |
| `#VALUE!` | Wrong type, such as text in arithmetic | Convert text to numbers; check for spaces |
| `#REF!` | A referenced cell was deleted | Undo, or rebuild the reference |
| `#NAME?` | Unknown function or name, or text without quotes | Fix the spelling; add quotes |
| `#SPILL!` | A dynamic array has no room to spill | Clear the cells in the way |
| `#NUM!` | Impossible number, such as `SQRT(-1)` | Check inputs |
| `#####` | Column too narrow (not an error) | Widen the column |

## Trace a formula

On the **Formulas** tab: **Trace Precedents** draws arrows to the cells a formula uses; **Trace Dependents** shows what uses this cell; **Evaluate Formula** steps through the calculation one part at a time. **Ctrl+`** (grave accent) shows every formula on the sheet instead of its result; press it again to switch back. **Ctrl+[** jumps to the cells a formula refers to.

## Hide errors only on purpose

`IFERROR(formula, value)` replaces any error; `IFNA(formula, value)` replaces only #N/A. Prefer `IFNA` around lookups: a typo that causes `#NAME?` should stay visible, not be hidden as "Not found".

:::warning Do not blanket-wrap with IFERROR
Wrapping every formula in IFERROR hides real mistakes such as a deleted column (#REF!). Fix the cause; hide only the errors you expect.
:::

## Exercise

A margin formula `=C2/B2` shows `#DIV/0!` for new products with no sales yet. Show a blank instead, without hiding other errors.

+++ Show the solution
`=IF(B2=0, "", C2/B2)`. It handles exactly the case you expect; a #REF! or #VALUE! would still show.
+++

@quiz
Q: What does =10+20/10 return?
* 12
- 3
- 30
- 1.2
E: Division happens before addition: 20/10 = 2, then 10 + 2 = 12.
Q: You copy =B2*$H$1 from C2 down to C3. What is the formula in C3?
- =B3*$H$2
* =B3*$H$1
- =B2*$H$1
- =C3*$H$1
E: B2 is relative and moves to B3; $H$1 is absolute and stays fixed.
Q: Which formula totals Revenue (E) for orders where Region (A) is North and Product (C) is Laptop?
- =SUMIF(E:E, "North", "Laptop")
* =SUMIFS(E:E, A:A, "North", C:C, "Laptop")
- =SUM(E:E, A:A="North", C:C="Laptop")
- =SUMIFS(A:A, "North", C:C, "Laptop", E:E)
E: SUMIFS takes the sum range first, then pairs of criteria range and criteria.
Q: The target is in H2. Which criteria counts values greater than the target?
- ">H2"
* ">"&H2
- >H2
- "H2>"
E: The operator is text; join it to the cell with &.
Q: Which error means a lookup found no match?
- #VALUE!
- #REF!
* #N/A
- #NAME?
E: #N/A is "not available", the result of an unmatched lookup.
Q: Why is IFNA usually safer than IFERROR around a lookup?
* IFNA hides only #N/A, so other mistakes such as #NAME? or #REF! stay visible
- IFNA is faster on large sheets
- IFERROR does not work with XLOOKUP
- IFNA also fixes the spelling of the lookup value
E: Hide only the error you expect.
