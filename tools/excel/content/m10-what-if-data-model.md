@module 10-what-if-data-model
title: What-if analysis, Solver and the Data Model
short: What-if and Data Model
summary: Answer "what would it take?" with Goal Seek and data tables, optimise a plan with Solver, and analyse several related tables with the Data Model, Power Pivot and DAX measures.
outcomes: Use Goal Seek, one- and two-variable data tables and Scenario Manager | Set up and solve an optimisation with Solver and read its result | Load related tables to the Data Model and create relationships | Write simple DAX measures and use them in a PivotTable
@lesson goal-seek-data-tables | Goal Seek and data tables | 18
summary: Work backwards from a target, and see an output for a whole range of inputs at once.

Every what-if starts with a small **model**: input cells, and formula cells that depend on them. Keep inputs in one block, coloured (blue text is the convention), and never type numbers inside formulas.

## Goal Seek

**Data > What-If Analysis > Goal Seek** changes one input until a formula reaches the value you want. Set cell: the profit formula. To value: 0. By changing cell: units.

{{xl_whatif}}

Goal Seek finds 600 units, which matches the algebra: fixed cost ÷ (price − variable cost) = 2,70,000 ÷ 450.

## Data tables

A **one-variable data table** shows an output for a list of inputs. Put input values down a column, and in the cell above-right reference the output formula. Select the block, **What-If Analysis > Data Table**, and set the *Column input cell* to the model's input. Excel fills the table with `{=TABLE(,B1)}`, which recalculates whenever the model changes.

A **two-variable** table puts one input down the side and another across the top (for example price and units), with the output formula in the top-left corner; set both Row and Column input cells.

:::tip Speed
Large data tables slow a workbook. Formulas > Calculation Options > *Automatic except for Data Tables*, then press F9 when you want them updated.
:::

## Scenario Manager

**What-If Analysis > Scenario Manager** saves named sets of inputs (Best, Base, Worst) and produces a summary sheet comparing their outputs. It is handy for a quick review; for anything bigger, keep scenarios as columns in a table.

## Exercise

A product sells at ₹1,500 with a variable cost of ₹900 and fixed costs of ₹3,00,000 a month. How many units break even, and what does Goal Seek need?

+++ Show the solution
Break-even = 3,00,000 ÷ (1,500 − 900) = **500 units**. Goal Seek: Set cell = the profit formula `=Units*(Price-VarCost)-Fixed`, To value 0, By changing cell = Units.
+++

@lesson solver-scenarios | Solver: find the best plan | 18
summary: When several inputs can change and there are limits, Solver finds the combination that maximises or minimises a result.

Solver is a free add-in: **File > Options > Add-ins > Manage: Excel Add-ins > Go > tick Solver Add-in**. It appears at **Data > Solver**.

## Set up a model

A small factory makes chairs (profit ₹1,200 each) and tables (₹2,000 each). A chair needs 2 hours of carpentry and a table 4 hours; there are 400 carpentry hours a week. At most 120 chairs can be sold. How many of each maximise profit?

| Cell | Holds |
|---|---|
| B2, C2 | Quantities of chairs and tables (the **variable cells**) |
| B5 | Profit: `=B2*1200+C2*2000` (the **objective**) |
| B6 | Hours used: `=B2*2+C2*4` |

In Solver: Set Objective B5, **Max**, By Changing Variable Cells B2:C2. Constraints: B6 <= 400, B2 <= 120, B2:C2 = integer, and tick *Make Unconstrained Variables Non-Negative*. Method: **Simplex LP** (the model is linear). Solve.

Solver returns **120 chairs and 40 tables**, profit ₹2,24,000. Check by hand: 120 × 2 + 40 × 4 = 400 hours, exactly the limit; chairs give ₹600 per hour and tables ₹500 per hour, so it fills the chair limit first and uses the remaining 160 hours for 40 tables.

| Method | Use when |
|---|---|
| Simplex LP | Objective and constraints are linear (sums of inputs times constants) |
| GRG Nonlinear | Smooth non-linear formulas, such as price affecting demand |
| Evolutionary | Lookups, IFs and other non-smooth formulas |

:::mistake Missing constraints
Without non-negativity and integer constraints, Solver may suggest −30 tables or 41.7 chairs. Read every constraint back to the business before you trust the answer.
:::

## Exercise

In the factory model, the carpentry limit rises to 480 hours. Without running Solver, predict the new plan.

+++ Show the solution
Chairs still earn more per hour, so keep 120 chairs (240 hours). The other 240 hours make 60 tables. Profit = 120 × 1,200 + 60 × 2,000 = ₹2,64,000. Running Solver confirms it.
+++

@lesson data-model | The Data Model and Power Pivot basics | 22
summary: Analyse several related tables in one PivotTable, without VLOOKUP columns, and write your first DAX measures.

The **Data Model** is an in-memory database inside the workbook. Load tables into it and relate them, and one PivotTable can use fields from all of them. It handles millions of rows, far beyond a sheet's 1,048,576.

## Load and relate

1. Create each table as an Excel Table (Orders, Customers, Products) or load them with Power Query (*Close & Load To… > Add this data to the Data Model*).
2. **Insert > PivotTable > tick "Add this data to the Data Model"**, or **Data > Relationships > New**: Orders[CustomerID] relates to Customers[CustomerID].
3. In the PivotTable Fields pane, choose **All** to see every table. Put Customers[City] in Rows and Orders[Amount] in Values: the relationship does the lookup.

{{xl_datamodel}}

## Power Pivot and DAX measures

Turn on **Power Pivot** (File > Options > Add-ins > COM Add-ins > Microsoft Power Pivot for Excel; Windows desktop only). Its window shows the model's tables and a **Diagram View** of relationships. **Measures** are calculations written in **DAX** that respond to whatever the PivotTable filters:

```dax
Total Amount := SUM ( Orders[Amount] )
Orders Count := COUNTROWS ( Orders )
Avg Order Value := DIVIDE ( [Total Amount], [Orders Count] )
```

Create them in Power Pivot > Measures > New Measure, or right-click a table in the PivotTable Fields pane > Add Measure. `DIVIDE` returns blank instead of an error when the denominator is zero.

:::note This is Power BI's engine
The Data Model, relationships and DAX are the same technology as Power BI. What you learn here carries straight into the Power BI track, which goes much deeper into modelling and DAX.
:::

## Exercise

Why is a measure better than a calculated "Avg price" column added to each row and then averaged in a PivotTable?

+++ Show the solution
Averaging a row-level ratio weights every row equally, so big and small orders count the same and totals are wrong. A measure such as `DIVIDE(SUM(Orders[Amount]), SUM(Orders[Units]))` calculates the ratio after aggregating, so it is correct at every level, including the grand total.
+++

@quiz
Q: What does Goal Seek change?
* One input cell, until a formula reaches a target value
- Several inputs at once with constraints
- The formula itself
- The data source of a PivotTable
E: Goal Seek works backwards on one input; Solver handles several inputs and constraints.
Q: Fixed cost ₹2,70,000, price ₹1,200, variable cost ₹750. What is break-even volume?
- 225
* 600
- 360
- 1,000
E: 2,70,000 ÷ (1,200 − 750) = 600 units.
Q: Which Solver method suits a model where profit and every constraint are sums of quantities times constants?
* Simplex LP
- GRG Nonlinear
- Evolutionary
- Goal Seek
E: Linear models are solved exactly and fastest by Simplex LP.
Q: What does adding tables to the Data Model with a relationship let you do?
- Edit data in Power Query only
* Use fields from several related tables in one PivotTable without lookup columns
- Exceed the 1,048,576-row limit on a sheet by splitting rows
- Share the workbook online
E: Relationships let PivotTables combine tables; the model also stores far more rows than a sheet.
Q: Why use DIVIDE in a DAX measure instead of the / operator?
- DIVIDE is required in Excel
* DIVIDE returns blank (or an alternate result) instead of an error when the denominator is zero
- / only works on integers
- DIVIDE rounds the result
E: DIVIDE handles division by zero safely.
Q: You want a table showing profit for prices ₹1,000 to ₹1,400 in steps of ₹100. Which tool?
- Scenario Manager
* A one-variable data table
- Solver
- Flash Fill
E: A data table evaluates the model for each input in a list.
