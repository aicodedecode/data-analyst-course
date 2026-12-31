@module 07-dynamic-arrays
title: Dynamic arrays: FILTER, SORT, UNIQUE, LET and LAMBDA
short: Dynamic arrays
summary: One formula that returns a whole table: filtered lists, sorted rankings, unique values and summaries that resize themselves, plus LET and LAMBDA for readable, reusable logic.
outcomes: Explain spilling, the # spill reference and #SPILL! | Filter and sort data with formulas using FILTER, SORT and SORTBY | Build self-updating summaries with UNIQUE and SUMIFS | Name steps with LET and write reusable functions with LAMBDA
@lesson filter-sort-unique | FILTER, SORT and UNIQUE | 22
summary: Formulas that return many rows, and reports that update when the data changes.

In Excel 365, 2021 and the web version, a formula can return many values. They **spill** into the cells below and to the right. The top-left cell holds the formula; the rest show a faint border. Refer to the whole spilled result with `#` after the first cell: `M2#`.

```excel
=FILTER(array, include, [if_empty])
=SORT(array, [sort_index], [sort_order], [by_col])     sort_order 1 ascending, -1 descending
=SORTBY(array, by_array1, [order1], ...)
=UNIQUE(array, [by_col], [exactly_once])
```

{{xl_filter}}

## Several conditions

Multiply conditions for AND, add them for OR:

```excel
=FILTER(A2:E9, (A2:A9="North")*(E2:E9>50000))          North AND above 50,000
=FILTER(A2:E9, (A2:A9="North")+(A2:A9="West"))          North OR West
```

## Top N

```excel
=TAKE(SORT(A2:E9, 5, -1), 3)          the top 3 orders by revenue (365 and Excel 2024)
```

:::mistake #SPILL!
A spilled result needs empty cells to land in. If anything is in the way (even a space), the formula shows #SPILL!. Click the error icon and *Select Obstructing Cells*, then clear them. Spills also cannot go inside an Excel Table: put dynamic array formulas next to tables, not in them.
:::

## Exercise

From the sales sheet, list every rep exactly once, sorted A to Z, with their total revenue next to them, using two formulas that update when data is added.

+++ Show the solution
In G2: `=SORT(UNIQUE(B2:B9))`. In H2: `=SUMIFS(E2:E9, B2:B9, G2#)`. The `G2#` reference makes H2 spill to the same length. With the sample data the reps are Kabir, Meera, Priya, Rahul with 1,26,000; 52,000; 3,09,400; 1,15,000.
+++

@lesson let-lambda | LET, LAMBDA and helper functions | 18
summary: Name the steps of a long formula, and turn a calculation you repeat into your own function.

## LET: name the parts

```excel
=LET(name1, value1, [name2, value2, ...], calculation)
```

LET calculates each value once, gives it a name, and uses the names in the final calculation. Long formulas become readable and faster, because a repeated part is calculated once.

{{xl_let}}

A real use: margin % from a table without repeating the lookups.

```excel
=LET(rev, SUMIFS(Sales[Revenue], Sales[Region], G2),
     cost, SUMIFS(Sales[Cost], Sales[Region], G2),
     IF(rev=0, "", (rev-cost)/rev))
```

## LAMBDA: your own function

Write the logic once, test it in a cell by passing values in brackets, then save it in **Formulas > Name Manager > New** with a name such as `GSTINCL` and *Refers to*:

```excel
=LAMBDA(amount, rate, amount*(1+rate))
```

Now `=GSTINCL(B2, 18%)` works anywhere in the workbook. LAMBDA needs Microsoft 365, Excel 2024 or the web version.

:::note Helper functions you will see
`BYROW`, `MAP`, `REDUCE` and `SCAN` apply a LAMBDA to each row or item. `VSTACK` and `HSTACK` stack ranges, which is handy to combine monthly sheets: `=VSTACK(Apr!A2:E500, May!A2:E500)`. `SEQUENCE(rows, [cols], [start], [step])` generates numbers, such as 12 month numbers.
:::

## Exercise

Rewrite this with LET so the SUMIFS is calculated once: `=IF(SUMIFS(E:E, A:A, G2)>500000, SUMIFS(E:E, A:A, G2)*2%, 0)`.

+++ Show the solution
`=LET(s, SUMIFS(E:E, A:A, G2), IF(s>500000, s*2%, 0))`.
+++

@quiz
Q: What does the reference M2# mean?
- Cell M2 formatted as a number
* The whole spilled range that starts at M2
- Row 2 to the end of column M
- An error in M2
E: The # spill operator refers to every cell a dynamic array formula in M2 returns.
Q: Which formula returns North orders whose revenue is above 50,000?
* =FILTER(A2:E9, (A2:A9="North")*(E2:E9>50000))
- =FILTER(A2:E9, A2:A9="North", E2:E9>50000)
- =FILTER(A2:E9, (A2:A9="North")+(E2:E9>50000))
- =SORT(A2:E9, "North", 50000)
E: Multiplying conditions gives AND; adding them gives OR. The third argument of FILTER is the if_empty value, not a second condition.
Q: A FILTER formula shows #SPILL!. What is the most likely cause?
- No rows matched
* A cell in the area where results would spill is not empty
- The data is not sorted
- FILTER needs a table
E: Clear the obstructing cells. If no rows match, FILTER returns #CALC! unless you give if_empty.
Q: What is the main benefit of LET?
- It makes a formula volatile
* It names intermediate results so they are calculated once and the formula is easier to read
- It creates a named range automatically
- It converts a formula to values
E: LET improves readability and avoids repeating the same calculation.
Q: How do you make a LAMBDA available as =GSTINCL(B2, 18%) across a workbook?
- Type it in cell A1 of a sheet called GSTINCL
* Save the LAMBDA in Name Manager under the name GSTINCL
- Record a macro
- Add it to the Quick Access Toolbar
E: A named LAMBDA behaves like a built-in function in that workbook.
Q: What does =SORT(UNIQUE(B2:B9)) return?
* Each distinct value of B2:B9 once, in ascending order
- B2:B9 sorted, with duplicates kept
- The count of unique values
- Only values that appear exactly once
E: UNIQUE removes duplicates and SORT orders the result. UNIQUE's third argument TRUE would return values that appear exactly once.
