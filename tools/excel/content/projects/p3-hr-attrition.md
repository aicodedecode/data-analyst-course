---
slug: hr-headcount-attrition
title: HR headcount and attrition report for Nimbus Tech
level: Advanced
datasets: nimbus_hr.csv, nimbus_hr.xlsx
summary: Calculate headcount, leavers and attrition rate for an Indian tech company's financial year, break them down by department, and present salary and tenure insights with a what-if on retention.
hours: 6–8
skills: Date logic, COUNTIFS with dates, AVERAGEIFS, dynamic arrays, PivotTables, LET, Goal Seek
---
## Business problem

The HR head of Nimbus Tech, a 300-person technology company, needs the annual workforce report for FY 2025-26: headcount at the start and end of the year, how many people left, the attrition rate, which departments lose the most people, and salary levels by department.

## The data

{{datasets}}

One row per person who has ever worked there: EmpID, Name, Department, Gender, City, HireDate, ExitDate (blank if still employed), AnnualSalary (₹), Rating (1 to 5).

## Definitions (agree these before calculating)

- **Active on a date**: HireDate on or before that date, and ExitDate blank or after that date.
- **Headcount at start of FY**: active on 31 March 2025. **At end**: active on 31 March 2026.
- **Leavers in FY**: ExitDate between 1 April 2025 and 31 March 2026.
- **Attrition rate** = leavers ÷ average of start and end headcount.

## Tasks

1. Load the data as a table `HR`; make sure HireDate and ExitDate are real dates and blanks are truly empty.
2. Put the period dates in input cells: `Start` = 31-Mar-2025, `End` = 31-Mar-2026.
3. Headcount on a date in G1:
   ```excel
   =COUNTIFS(HR[HireDate], "<="&G1, HR[ExitDate], "") + COUNTIFS(HR[HireDate], "<="&G1, HR[ExitDate], ">"&G1)
   ```
4. Leavers: `=COUNTIFS(HR[ExitDate], ">="&DATE(2025,4,1), HR[ExitDate], "<="&DATE(2026,3,31))`. Attrition rate with LET: `=LET(s, start_hc, e, end_hc, l, leavers, l/AVERAGE(s, e))`.
5. Department table with dynamic arrays: `=SORT(UNIQUE(HR[Department]))`, then headcount at end, leavers and average salary of active staff with COUNTIFS and AVERAGEIFS using the spill reference.
6. Tenure: add `TenureYears` `=DATEDIF([@HireDate], IF([@ExitDate]="", DATE(2026,3,31), [@ExitDate]), "Y")` and summarise with a PivotTable.
7. What-if: with Goal Seek, how many fewer leavers would bring attrition down to 12%?

## Your numbers should match

| Measure | Value |
|---|---|
| People in the file (ever employed) | {{ans_p2_ever}} |
| Headcount on 31 Mar 2025 | {{ans_p2_hc_start}} |
| Headcount on 31 Mar 2026 | {{ans_p2_hc_end}} |
| Leavers in FY 2025-26 | {{ans_p2_leavers}} |
| Attrition rate | {{ans_p2_attrition}} |
| Average salary of active staff | {{ans_p2_avg_salary}} |

{{ans_p2_by_dept}}

:::mistake Blank exit dates
If ExitDate blanks contain a space or a formula returning "", the `""` criteria will not treat them as empty. Clean them first (Go To Special > Blanks shows true blanks), or the headcount comes out too low.
:::

## Insights to present

State the attrition rate against a typical 15 to 20% for Indian tech, the departments with the highest leaver share of their headcount, and one retention idea with its effect from the Goal Seek ("cutting leavers by N brings attrition to 12%").

## README template for your portfolio

```markdown
# Nimbus Tech workforce report FY 2025-26 (Excel)
**Question:** How many people left, from which teams, and what would bring attrition to 12%?
**Build:** Date-based COUNTIFS for headcount, LET, UNIQUE/SORT department table, AVERAGEIFS, DATEDIF tenure, Goal Seek.
**Findings:** Attrition rate, highest-attrition departments and salary bands, with one retention recommendation.
```
