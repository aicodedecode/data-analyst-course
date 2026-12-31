@module 04-logical
title: Logical functions: IF, IFS, AND, OR and SWITCH
short: Logical functions
summary: Turn business rules into formulas: grades, bands, flags, pass rules and incentive eligibility.
outcomes: Write IF with a clear test and two outcomes | Replace nested IFs with IFS and SWITCH | Combine conditions with AND, OR and NOT | Build flag columns that feed counts and filters
@lesson if-ifs | IF and IFS | 18
summary: One test with IF, several ordered tests with IFS, and how to avoid the classic gaps and overlaps.

`IF` checks a condition and returns one value if it is TRUE and another if it is FALSE:

```excel
=IF(logical_test, value_if_true, value_if_false)
=IF(E2>=100000, "Large", "Small")
```

When there are several bands, `IFS` checks conditions in order and returns the value for the **first** TRUE one. End with `TRUE, ...` as a catch-all, otherwise anything that matches nothing returns #N/A.

{{xl_logical}}

:::mistake Bands in the wrong order
`=IFS(B2>=50,"C", B2>=70,"B", B2>=85,"A")` gives 91 a "C", because 91 >= 50 is checked first and wins. Put the strictest test first, or test from highest to lowest as in the example above.
:::

## Nested IF, when you meet it

Older workbooks write the same rule as nested IFs: `=IF(B2>=85,"A",IF(B2>=70,"B",IF(B2>=50,"C","Fail")))`. It works, but every extra band adds a bracket. Use IFS in new work, or a lookup table with approximate match (module 5) when the bands change often.

## Exercise

Delivery days are in D2. Label each order "On time" if delivered in 3 days or fewer, "Late" if 4 to 7 days, and "Very late" above 7.

+++ Show the solution
`=IFS(D2<=3, "On time", D2<=7, "Late", TRUE, "Very late")`. Because IFS stops at the first TRUE, the second test only sees values above 3.
+++

@lesson and-or-switch | AND, OR, NOT and SWITCH | 14
summary: Combine conditions, and map codes to labels without long IF chains.

`AND(...)` is TRUE when every condition is TRUE; `OR(...)` is TRUE when at least one is; `NOT(x)` flips TRUE and FALSE. Use them inside IF:

```excel
=IF(AND(B2>=50, C2>=75%), "Pass", "Fail")        both conditions
=IF(OR(B2>=90, C2>=95%), "Award", "")            either condition
=IF(NOT(ISBLANK(F2)), "Exited", "Active")        F2 has a value
```

## Flags count easily

A comparison on its own returns TRUE or FALSE, and `--` turns those into 1 and 0. So a flag column can be summed:

```excel
=--AND(E2>50000, J2>0)          1 for discounted orders above ₹50,000
=SUM(--(E2:E9>50000))           how many orders above ₹50,000 (dynamic arrays)
```

## SWITCH maps one value to many results

```excel
=SWITCH(A2, "N", "North", "S", "South", "E", "East", "W", "West", "Unknown")
```

SWITCH compares one expression with a list of values and returns the matching result, with an optional default at the end. It is cleaner than four nested IFs, but for long or changing lists a lookup table is better.

:::tip IF returning a blank
`""` returns an empty-looking text value. COUNTA counts it, but COUNTBLANK also counts it as blank. Keep that in mind when you count results.
:::

## Exercise

A rep earns a bonus if sales (E2) are at least the target (F2) **and** returns (G2) are under 5% of sales. Write the formula that returns "Bonus" or "".

+++ Show the solution
`=IF(AND(E2>=F2, G2<5%*E2), "Bonus", "")`. Both conditions must hold, so AND is the right combiner.
+++

@quiz
Q: What does =IFS(B2>=50,"C", B2>=70,"B", B2>=85,"A") return when B2 is 91?
* C
- A
- B
- #N/A
E: IFS returns the first TRUE condition, and 91 >= 50 is checked first.
Q: Why end an IFS with TRUE, "Other"?
- It speeds up calculation
* It gives a result when no earlier condition is TRUE, instead of #N/A
- It is required syntax
- It makes the comparison case-sensitive
E: Without a catch-all, IFS returns #N/A when nothing matches.
Q: Which formula returns "Pass" only when score B2 is at least 50 and attendance C2 is at least 75%?
- =IF(OR(B2>=50, C2>=75%), "Pass", "Fail")
* =IF(AND(B2>=50, C2>=75%), "Pass", "Fail")
- =AND(IF(B2>=50, C2>=75%), "Pass")
- =IF(B2>=50, "Pass", C2>=75%)
E: AND requires both conditions.
Q: What does =--(E2>50000) return when E2 is 60000?
* 1
- TRUE
- 60000
- -1
E: The comparison returns TRUE and the double negative converts it to 1.
Q: Which function maps "N", "S", "E" and "W" to region names in one formula, with a default?
- CHOOSE
* SWITCH
- IFERROR
- INDEX
E: SWITCH compares one value with a list and returns the matching result or a default.
