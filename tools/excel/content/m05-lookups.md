@module 05-lookups
title: Lookups: XLOOKUP, INDEX/MATCH and VLOOKUP
short: Lookups
summary: Bring data from one table into another by a key, handle missing matches, look up in bands, and read the older VLOOKUP and INDEX/MATCH formulas you will inherit.
outcomes: Use XLOOKUP for exact matches, missing values and multiple return columns | Look up a band or tier with approximate match | Write INDEX/MATCH, including two-way lookups | Read and fix VLOOKUP formulas in existing workbooks
@lesson xlookup | XLOOKUP | 20
summary: The modern lookup: find a key in one column and return the matching value from another, in any direction.

```excel
=XLOOKUP(lookup_value, lookup_array, return_array, [if_not_found], [match_mode], [search_mode])
```

XLOOKUP looks for `lookup_value` in `lookup_array` and returns the item in the same position of `return_array`. The default is an exact match, so you do not have to remember a FALSE at the end.

{{xl_xlookup}}

What the example shows:

- **Exact match by default** (G2).
- **if_not_found** (G3) replaces #N/A with your own message.
- **Look left** (G4): the return column can be left of the lookup column, which VLOOKUP cannot do.
- **Several columns at once** (G5): return `B2:D5` and the result spills across three cells.

:::mistake Invisible spaces
"E-102 " (with a trailing space) does not equal "E-102", so the lookup returns #N/A even though the IDs look the same. Clean keys with `TRIM` (module 6) or Power Query before looking up. Numbers stored as text versus real numbers cause the same problem.
:::

## search_mode

`search_mode` 1 searches first to last (default); -1 searches last to first, which returns the **latest** entry when a key appears many times in date order, such as the last price paid for a product.

## Exercise

A Customers table has CustomerID in column A and City in column D. In your Orders sheet, the CustomerID is in B2. Return the city, or "Unknown" when the customer is missing.

+++ Show the solution
`=XLOOKUP(B2, Customers!A:A, Customers!D:D, "Unknown")`. In tables: `=XLOOKUP([@CustomerID], Customers[CustomerID], Customers[City], "Unknown")`.
+++

@lesson approximate-match | Approximate match: bands, tiers and slabs | 16
summary: Commission slabs, tax brackets and grade bands: find the row whose lower limit is just below the value.

When a value falls into a range (₹1,80,000 of sales falls in the ₹1,00,000 to ₹2,49,999 slab), you do not want an exact match. Build a table of **lower limits**, sorted ascending, and use XLOOKUP with `match_mode` **-1**: exact match, or the next smaller item.

{{xl_approx}}

The older equivalent is `VLOOKUP(value, table, column, TRUE)`; with TRUE the first column **must** be sorted ascending, or results are silently wrong. XLOOKUP's -1 mode does not need the table sorted, but sorting it keeps it readable.

:::tip Keep rules in a table, not in formulas
When incentive slabs change next quarter, you edit four cells in the tier table, not every formula. This is also easier for a manager to review than a long IFS.
:::

## Exercise

Late fees: 0 for up to 7 days late, ₹200 from 8 days, ₹500 from 15 days, ₹1,000 from 30 days. Days late is in B2. Set up the table and write the lookup.

+++ Show the solution
Table in E2:F5: days `0, 8, 15, 30`, fees `0, 200, 500, 1000`. Formula: `=XLOOKUP(B2, $E$2:$E$5, $F$2:$F$5, , -1)`. 10 days returns 200; 30 days returns 1,000.
+++

@lesson index-match-vlookup | INDEX/MATCH and VLOOKUP | 18
summary: The two lookups that fill older workbooks and interview questions, and the two-way lookup.

## VLOOKUP

```excel
=VLOOKUP(lookup_value, table_array, col_index_num, [range_lookup])
=VLOOKUP("E-101", A2:D5, 3, FALSE)
```

VLOOKUP searches the **first** column of the table and returns the column at position `col_index_num`. Always pass **FALSE** for an exact match: the default is TRUE (approximate), which returns wrong answers on unsorted data without any error. It cannot look left, and inserting a column inside the table shifts the column number and breaks it.

## INDEX and MATCH

`MATCH(value, range, 0)` returns the **position** of a value in a range (0 means exact). `INDEX(range, n)` returns the **n-th** item of a range. Together they do what XLOOKUP does and work in every Excel version:

```excel
=INDEX(C2:C5, MATCH("E-103", A2:A5, 0))
```

## Two-way lookup

Give INDEX a row position and a column position to pick one cell from a grid:

{{xl_twoway}}

:::note Which one should you use?
New work: XLOOKUP. Shared with people on Excel 2019 or older: INDEX/MATCH. VLOOKUP: understand it to maintain old files and pass interviews, then replace it when you can.
:::

## Exercise

Convert this formula to XLOOKUP: `=VLOOKUP(A2, Products!A:F, 4, FALSE)`.

+++ Show the solution
Column 4 of A:F is column D, so: `=XLOOKUP(A2, Products!A:A, Products!D:D)`. It keeps working if someone inserts a column between A and D.
+++

@quiz
Q: What does XLOOKUP return by default when the lookup value is missing and no if_not_found is given?
* #N/A
- 0
- A blank
- The nearest value
E: Without if_not_found, an unmatched XLOOKUP returns #N/A.
Q: Which XLOOKUP match_mode finds the band whose lower limit is at or just below the value?
- 0
* -1
- 1
- 2
E: -1 means exact match or the next smaller item, ideal for slabs defined by lower limits.
Q: =VLOOKUP("E-101", A2:D5, 3) has no fourth argument. What is the risk?
- It returns column C of the next row
* It uses approximate match, which can return a wrong value silently if column A is not sorted
- It returns #NAME?
- It looks up from the bottom
E: The default range_lookup is TRUE (approximate). Always pass FALSE for exact matches.
Q: What does MATCH("Q3", B1:E1, 0) return when B1:E1 holds Q1, Q2, Q3, Q4?
- Q3
* 3
- D1
- 4
E: MATCH returns the position within the range: Q3 is third.
Q: Two IDs look identical but XLOOKUP returns #N/A. What should you check first?
- Whether calculation is automatic
* Trailing spaces, or numbers stored as text versus real numbers
- Whether the sheet is protected
- The font of the cells
E: Hidden spaces and type mismatches are the most common reason a lookup fails.
Q: Which lookup can return a value from a column to the LEFT of the lookup column?
- VLOOKUP only
* XLOOKUP, and INDEX/MATCH
- HLOOKUP only
- None of them
E: VLOOKUP can only return columns to the right of its first column.
