---
title: HR attrition and pay equity review
summary: Brightcart's HR Manager must brief the leadership team on people risk before the April 2026 salary review. You will build headcount and attrition trends, find which departments and tenure bands lose people, compare pay for women and men doing the same job, test whether raises follow performance, and check managers' spans of control. The deliverable is a people-analytics memo with ten supporting queries.
tables: [employees, departments, salary_history]
skills: [aggregation, conditional aggregation, self joins, window functions, CTEs]
level: Intermediate
---

## The brief

**Stakeholder:** Pooja Taylor, HR Manager, presenting to the CEO and department heads.

**The question:** "Before the April salary review I need three answers. Where are we losing people and when in
their tenure? Do we pay women and men fairly for the same job? And are raises rewarding performance? Also flag any
manager whose team is too large or too small."

**Deadline:** a two-page memo for the leadership meeting next Thursday.

**Definitions agreed with HR:**

- An employee is **active** when `termination_date IS NULL`; a **leaver** has a termination date.
- **Headcount at a date** = employees hired on or before that date and not yet terminated on that date.
- **Annual attrition rate** = leavers in the year / average of the headcount at the start and at the end of the
  year * 100.
- **Tenure** runs from `hire_date` to `termination_date`, or to `'2025-12-31'` for active employees, in years of
  365.25 days.
- Pay comparisons use current `salary` of active employees whose `gender` is recorded (`'F'` or `'M'`).
  Three employees have not disclosed gender; they are excluded from gender comparisons only.

## The data

| Table | Grain | Used for |
|---|---|---|
| [employees.csv](../data/employees.csv) | one row per employee, past and present | department, title, manager, dates, salary, gender, rating |
| [departments.csv](../data/departments.csv) | one row per department | department names |
| [salary_history.csv](../data/salary_history.csv) | one row per salary change | raises over time |

The whole database is also available as one SQLite file: [course.sqlite](../assets/db/course.sqlite).

`salary_history` has one row at hire and one row for each April revision. The first row per employee is the hiring
salary, not a raise, so it has no previous salary to compare with. `manager_id` points back to `employees`, so
spans of control need a self join.

```sql Active employees with their department and manager
SELECT e.employee_id, e.first_name, e.job_title, d.department_name,
       m.first_name || ' ' || m.last_name AS manager_name, e.salary
FROM employees AS e
JOIN departments AS d ON d.department_id = e.department_id
LEFT JOIN employees AS m ON m.employee_id = e.manager_id
WHERE e.termination_date IS NULL
LIMIT 10;
```

## Tasks

```exercise
title: 1. Department snapshot
ordered: false
Return one row per department with `department_name`, `active_headcount` (active employees), `leavers` (employees
who have left, at any time) and `avg_active_salary` (average salary of active employees, rounded to 0 decimals).
--- hint
Join `employees` to `departments` and use conditional aggregation: `SUM(CASE WHEN e.termination_date IS NULL THEN
1 ELSE 0 END)`. `AVG(CASE WHEN ... THEN e.salary END)` averages only the active rows because the others are NULL.
--- starter
SELECT d.department_name, COUNT(*) AS employees
FROM employees AS e
JOIN departments AS d ON d.department_id = e.department_id
GROUP BY d.department_name;
--- solution
SELECT d.department_name,
       SUM(CASE WHEN e.termination_date IS NULL THEN 1 ELSE 0 END) AS active_headcount,
       SUM(CASE WHEN e.termination_date IS NOT NULL THEN 1 ELSE 0 END) AS leavers,
       ROUND(AVG(CASE WHEN e.termination_date IS NULL THEN e.salary END), 0) AS avg_active_salary
FROM employees AS e
JOIN departments AS d ON d.department_id = e.department_id
GROUP BY d.department_name;
--- explain
Sales is the largest team (43 active) and also has the most leavers (9). The CASE without ELSE returns NULL for
leavers, and AVG ignores NULLs, so the average covers active staff only.
```

```exercise
title: 2. Hires, leavers and headcount by year
ordered: true
For each year from 2019 to 2025, return `year` (integer), `hires` (employees hired that year), `leavers`
(employees terminated that year) and `year_end_headcount` (employees hired on or before 31 December of that year
and not terminated on or before that date). Sort by `year`.
--- hint
Create the list of years with a recursive CTE or `VALUES`, then use scalar subqueries (or a join with conditional
aggregation) against `employees`. Compare dates as text: `hire_date <= year || '-12-31'`.
--- solution
WITH RECURSIVE years(year) AS (
  SELECT 2019
  UNION ALL
  SELECT year + 1 FROM years WHERE year < 2025
)
SELECT y.year,
       SUM(CASE WHEN e.hire_date >= y.year || '-01-01' AND e.hire_date <= y.year || '-12-31' THEN 1 ELSE 0 END) AS hires,
       SUM(CASE WHEN e.termination_date >= y.year || '-01-01' AND e.termination_date <= y.year || '-12-31' THEN 1 ELSE 0 END) AS leavers,
       SUM(CASE WHEN e.hire_date <= y.year || '-12-31'
                 AND (e.termination_date IS NULL OR e.termination_date > y.year || '-12-31') THEN 1 ELSE 0 END) AS year_end_headcount
FROM years AS y
CROSS JOIN employees AS e
GROUP BY y.year
ORDER BY y.year;
--- explain
The CROSS JOIN pairs every year with every employee (7 x 220 rows), and conditional aggregation decides which
pairs count for each measure. `year || '-12-31'` turns the integer into a date string. Headcount more than doubled
from 89 at the end of 2021 to 191 at the end of 2025.
```

```exercise
title: 3. Annual attrition rate
ordered: true
For 2022 to 2025, return `year`, `start_headcount` (employees hired before 1 January and not terminated before 1
January), `end_headcount` (as in task 2), `leavers` and `attrition_pct` (leavers / average of start and end
headcount * 100, rounded to 1 decimal). Sort by `year`.
--- hint
Reuse the years-by-employees pattern. Start headcount: `hire_date < year || '-01-01'` and termination NULL or on or
after `year || '-01-01'`. Divide by `(start + end) / 2.0` so the division is not integer division.
--- solution
WITH RECURSIVE years(year) AS (
  SELECT 2022
  UNION ALL
  SELECT year + 1 FROM years WHERE year < 2025
),
counts AS (
  SELECT y.year,
         SUM(CASE WHEN e.hire_date < y.year || '-01-01'
                   AND (e.termination_date IS NULL OR e.termination_date >= y.year || '-01-01') THEN 1 ELSE 0 END) AS start_headcount,
         SUM(CASE WHEN e.hire_date <= y.year || '-12-31'
                   AND (e.termination_date IS NULL OR e.termination_date > y.year || '-12-31') THEN 1 ELSE 0 END) AS end_headcount,
         SUM(CASE WHEN e.termination_date >= y.year || '-01-01'
                   AND e.termination_date <= y.year || '-12-31' THEN 1 ELSE 0 END) AS leavers
  FROM years AS y
  CROSS JOIN employees AS e
  GROUP BY y.year
)
SELECT year, start_headcount, end_headcount, leavers,
       ROUND(100.0 * leavers / ((start_headcount + end_headcount) / 2.0), 1) AS attrition_pct
FROM counts
ORDER BY year;
--- explain
Dividing by average headcount is the standard HR convention; dividing by end headcount would understate attrition
in a growing company. Attrition has stayed between 4.0% and 7.3%, low for retail; it peaked in 2023 and fell in 2024 and 2025.
```

```exercise
title: 4. Which departments lose people
ordered: true
Return one row per department that has ever had a leaver, with `department_name`, `ever_employed` (all employees,
past and present), `leavers` and `left_pct` (leavers / ever employed * 100, rounded to 1 decimal). Sort by
`left_pct` descending, then `department_name`.
--- hint
Group by department and keep groups with `HAVING SUM(CASE WHEN termination_date IS NOT NULL THEN 1 ELSE 0 END) > 0`.
--- solution
SELECT d.department_name,
       COUNT(*) AS ever_employed,
       SUM(CASE WHEN e.termination_date IS NOT NULL THEN 1 ELSE 0 END) AS leavers,
       ROUND(100.0 * SUM(CASE WHEN e.termination_date IS NOT NULL THEN 1 ELSE 0 END) / COUNT(*), 1) AS left_pct
FROM employees AS e
JOIN departments AS d ON d.department_id = e.department_id
GROUP BY d.department_name
HAVING SUM(CASE WHEN e.termination_date IS NOT NULL THEN 1 ELSE 0 END) > 0
ORDER BY left_pct DESC, d.department_name;
--- explain
This is a cumulative rate over the company's whole history, not an annual rate, so say so in the memo. Data &
Analytics (5 of 21) and Human Resources (2 of 9) lose the highest share, but the HR number rests on two people:
small denominators make percentages jumpy.
```

```exercise
title: 5. Attrition by tenure band
ordered: true
Put every employee in a tenure band, `'Under 1 year'`, `'1 to 2 years'`, `'2 to 4 years'` or `'4 years or more'`
(lower bound inclusive), using tenure to `termination_date` or to `'2025-12-31'` for active staff. Return
`tenure_band`, `employees`, `leavers` and `left_pct` (rounded to 1 decimal), sorted from the shortest band to the
longest.
--- hint
Compute tenure in years with `(julianday(COALESCE(termination_date, '2025-12-31')) - julianday(hire_date)) /
365.25` in a CTE, band it with CASE, and sort with a CASE that maps each band to 1 to 4.
--- solution
WITH t AS (
  SELECT termination_date,
         (julianday(COALESCE(termination_date, '2025-12-31')) - julianday(hire_date)) / 365.25 AS tenure_years
  FROM employees
),
banded AS (
  SELECT termination_date,
         CASE
           WHEN tenure_years < 1 THEN 'Under 1 year'
           WHEN tenure_years < 2 THEN '1 to 2 years'
           WHEN tenure_years < 4 THEN '2 to 4 years'
           ELSE '4 years or more'
         END AS tenure_band
  FROM t
)
SELECT tenure_band,
       COUNT(*) AS employees,
       SUM(CASE WHEN termination_date IS NOT NULL THEN 1 ELSE 0 END) AS leavers,
       ROUND(100.0 * SUM(CASE WHEN termination_date IS NOT NULL THEN 1 ELSE 0 END) / COUNT(*), 1) AS left_pct
FROM banded
GROUP BY tenure_band
ORDER BY CASE tenure_band
           WHEN 'Under 1 year' THEN 1 WHEN '1 to 2 years' THEN 2
           WHEN '2 to 4 years' THEN 3 ELSE 4 END;
--- explain
Leavers fall in the first four years; nobody with four or more years of tenure has left. The memo should say
"retention risk is concentrated in the first four years" and suggest onboarding and year-two career conversations.
```

```exercise
title: 6. Pay by gender within job title
ordered: true
Compare like with like. For active employees, return one row per `job_title` that has at least 3 women and at
least 3 men, with `job_title`, `women`, `men`, `avg_salary_women`, `avg_salary_men` (both rounded to 0 decimals)
and `gap_pct` ((men's average - women's average) / men's average * 100, rounded to 1 decimal; positive means
women are paid less). Sort by `gap_pct` descending, then `job_title`.
--- hint
Group active employees by `job_title` with `SUM(CASE WHEN gender = 'F' THEN 1 ELSE 0 END)` and
`AVG(CASE WHEN gender = 'F' THEN salary END)`; filter titles in `HAVING`.
--- solution
WITH t AS (
  SELECT job_title,
         SUM(CASE WHEN gender = 'F' THEN 1 ELSE 0 END) AS women,
         SUM(CASE WHEN gender = 'M' THEN 1 ELSE 0 END) AS men,
         AVG(CASE WHEN gender = 'F' THEN salary END) AS avg_f,
         AVG(CASE WHEN gender = 'M' THEN salary END) AS avg_m
  FROM employees
  WHERE termination_date IS NULL
  GROUP BY job_title
  HAVING SUM(CASE WHEN gender = 'F' THEN 1 ELSE 0 END) >= 3
     AND SUM(CASE WHEN gender = 'M' THEN 1 ELSE 0 END) >= 3
)
SELECT job_title, women, men,
       ROUND(avg_f, 0) AS avg_salary_women,
       ROUND(avg_m, 0) AS avg_salary_men,
       ROUND(100.0 * (avg_m - avg_f) / avg_m, 1) AS gap_pct
FROM t
ORDER BY gap_pct DESC, job_title;
--- explain
Comparing within a title removes the effect of job mix. The minimum of three per group keeps one person's salary
from being published as a group average, a common privacy rule in pay reporting. Gaps run in both directions;
the widest against women is Performance Marketer (9.5%, 5 women and 4 men).
```

```exercise
title: 7. Raw gap versus like-for-like gap
ordered: false
Return one row with `raw_gap_pct` (company-wide average salary of active men minus that of active women, divided
by the men's average * 100, rounded to 1 decimal) and `adjusted_gap_pct`: for each active woman whose job title
has at least one active man, divide her salary by the average salary of active men in her title; the adjusted gap
is (1 - the average of those ratios) * 100, rounded to 1 decimal. Positive values mean women are paid less.
--- hint
Build a CTE of active employees with known gender and a second CTE with the men's average per `job_title`. Join
women to it on `job_title`; the inner join drops titles with no men automatically.
--- solution
WITH active AS (
  SELECT job_title, gender, salary
  FROM employees
  WHERE termination_date IS NULL
    AND gender IN ('F', 'M')
),
men_by_title AS (
  SELECT job_title, AVG(salary) AS men_avg
  FROM active
  WHERE gender = 'M'
  GROUP BY job_title
)
SELECT
  (SELECT ROUND(100.0 * (AVG(CASE WHEN gender = 'M' THEN salary END) - AVG(CASE WHEN gender = 'F' THEN salary END))
                / AVG(CASE WHEN gender = 'M' THEN salary END), 1)
   FROM active) AS raw_gap_pct,
  (SELECT ROUND(100.0 * (1 - AVG(a.salary / m.men_avg)), 1)
   FROM active AS a
   JOIN men_by_title AS m ON m.job_title = a.job_title
   WHERE a.gender = 'F') AS adjusted_gap_pct;
--- explain
The raw figure is negative: women earn more on average, because more women hold the senior titles. The
like-for-like figure is close to zero. Both numbers are true; they answer different questions (representation
versus equal pay for equal work), and a good memo reports both.
```

```exercise
title: 8. Raises by year
ordered: true
Using `salary_history`, compute each raise as the percentage change from the previous salary row of the same
employee. Return one row per year of `effective_date` with `year` (text), `raises`, `avg_raise_pct`,
`min_raise_pct` and `max_raise_pct` (each rounded to 2 decimals). Exclude hiring rows, which have no previous
salary. Sort by `year`.
--- hint
`LAG(salary) OVER (PARTITION BY employee_id ORDER BY effective_date)` gives the previous salary. Filter
`previous_salary IS NOT NULL` in the outer query.
--- solution
WITH h AS (
  SELECT employee_id, effective_date, salary,
         LAG(salary) OVER (PARTITION BY employee_id ORDER BY effective_date) AS previous_salary
  FROM salary_history
)
SELECT strftime('%Y', effective_date) AS year,
       COUNT(*) AS raises,
       ROUND(AVG(100.0 * (salary - previous_salary) / previous_salary), 2) AS avg_raise_pct,
       ROUND(MIN(100.0 * (salary - previous_salary) / previous_salary), 2) AS min_raise_pct,
       ROUND(MAX(100.0 * (salary - previous_salary) / previous_salary), 2) AS max_raise_pct
FROM h
WHERE previous_salary IS NOT NULL
GROUP BY year
ORDER BY year;
--- explain
Raises have averaged about 8% every year since 2021, always between roughly 4% and 12%. Note that leavers'
rows stay in `salary_history`, so each year includes everyone employed at that April revision.
```

```exercise
title: 9. Do raises follow performance?
ordered: true
For the April 2025 revision, return one row per `performance_rating` (from `employees`) with `performance_rating`,
`raises` (number of 2025 raises) and `avg_raise_pct` (rounded to 2 decimals). Sort by `performance_rating`
ascending.
--- hint
Compute raises as in task 8, keep rows where `effective_date` starts with `'2025'`, then join `employees` for the
rating, then group by `e.performance_rating`.
--- solution
WITH h AS (
  SELECT employee_id, effective_date, salary,
         LAG(salary) OVER (PARTITION BY employee_id ORDER BY effective_date) AS previous_salary
  FROM salary_history
)
SELECT e.performance_rating,
       COUNT(*) AS raises,
       ROUND(AVG(100.0 * (h.salary - h.previous_salary) / h.previous_salary), 2) AS avg_raise_pct
FROM h
JOIN employees AS e ON e.employee_id = h.employee_id
WHERE h.previous_salary IS NOT NULL
  AND h.effective_date >= '2025-01-01'
  AND h.effective_date <  '2026-01-01'
GROUP BY e.performance_rating
ORDER BY e.performance_rating;
--- explain
Rating 5 gets about 8.6% and rating 2 about 7.5%, but rating 1 gets slightly more than rating 3 and 4: raises
barely track performance. Caveat for the memo: `performance_rating` is the current rating, not necessarily the one
used in April 2025. The 17 employees with no rating were all hired between June and October 2025, after the
April revision, so they have no 2025 raise and no NULL group appears.
```

```exercise
title: 10. Span of control
ordered: true
Return one row per manager who has at least one active direct report, with `manager_id`, `manager_name` (first
and last name separated by a space), `job_title` (the manager's) and `direct_reports` (active employees whose
`manager_id` is that manager). Sort by `direct_reports` descending, then `manager_id`.
--- hint
Self join: `employees AS e JOIN employees AS m ON m.employee_id = e.manager_id`, filter `e.termination_date IS
NULL`, group by the manager's columns.
--- solution
SELECT m.employee_id AS manager_id,
       m.first_name || ' ' || m.last_name AS manager_name,
       m.job_title,
       COUNT(*) AS direct_reports
FROM employees AS e
JOIN employees AS m ON m.employee_id = e.manager_id
WHERE e.termination_date IS NULL
GROUP BY m.employee_id, m.first_name, m.last_name, m.job_title
ORDER BY direct_reports DESC, m.employee_id;
--- explain
The organization is flat at the top: three department heads have 31 to 35 direct reports each, while twelve
managers have exactly one. A common guideline is about 5 to 10 direct reports per manager, so the memo should
recommend adding team leads under the Head of Sales, the CTO and the Head of Operations.
```

## Findings to write up

1. **Growth with low attrition.** Year-end headcount grew from 89 (2021) to 191 (2025). Annual attrition was 4.0%
   in 2022 (4 leavers), 7.3% in 2023 (9), 5.3% in 2024 (8) and 4.5% in 2025 (8, on average headcount of 179).
2. **Where people leave.** Over the company's history Data & Analytics has lost 23.8% of everyone it employed (5 of
   21), Human Resources 22.2% (2 of 9), Customer Support 18.2% (4 of 22) and Sales 17.3% (9 of 52). Technology
   (5.4%) and Marketing (7.7%) retain best. Sales has the most leavers in absolute terms.
3. **When people leave.** All 29 leavers left within four years: the leaver share is 20.5% for tenure under 1
   year, 21.3% for 1 to 2 years and 19.6% for 2 to 4 years, and 0 of 78 for 4 years or more. Leavers stayed 1.65
   years on average.
4. **Pay equity: no like-for-like gap overall.** Active women earn 10.0% **more** than active men on average (raw
   gap -10.0%), because more women hold senior titles (5 of the 7 head and chief roles held by people who disclosed
   gender). Comparing each woman with men in her own title, the adjusted gap is 0.4%: effectively parity.
5. **But check specific titles.** Within titles with at least three women and three men, gaps range from 9.5%
   against women (Performance Marketer) to 14.3% in women's favor (Content Specialist). Performance Marketer,
   Support Agent (5.7%) and QA Engineer (4.8%) should be reviewed individually in the April cycle.
6. **Raises do not follow performance.** The April raise has averaged about 8% every year (8.09% in 2025, range 4.00%
   to 12.04%). In 2025, rating-5 employees averaged 8.60%, rating 4 8.14%, rating 3 8.13%, rating 2 7.48% and
   rating 1 8.16%. Recommend a merit matrix that ties the raise budget to rating.
7. **Spans of control are unbalanced.** 23 managers have active reports, 8.26 on average. The Head of Sales has 35
   direct reports, the CTO 34 and the Head of Operations 31, while 12 managers have only one.

## Portfolio README template

```text
# HR attrition and pay equity review (SQL)

## Business question
Before the April 2026 salary review, Brightcart's HR Manager needed to know where and when
employees leave, whether women and men are paid equally for the same job, whether raises
reward performance, and whether managers' spans of control are reasonable.

## Data
Brightcart HR tables (SQLite): employees (220, past and present), departments, salary_history (787 rows).

## Approach
- Headcount, hires and leavers per year with a generated year list and conditional aggregation
- Annual attrition on average headcount; cumulative attrition by department and tenure band
- Pay comparison within job title (minimum 3 per gender), raw vs like-for-like gap
- Raises from salary history with LAG; raises by performance rating
- Span of control with a self join

## Key findings
- Attrition fell to 4.5% in 2025; all leavers left within their first four years
- Raw gap: women earn 10% more on average (senior mix); like-for-like gap: 0.4% (parity)
- Three titles show 5-10% gaps against women and need individual review
- Raises average ~8% regardless of rating (rating 1: 8.16%, rating 5: 8.60%)
- Three leaders have 31-35 direct reports each

## Recommendations
1. Focus retention on years 1-4: onboarding, year-two career conversations
2. Review pay in Performance Marketer, Support Agent and QA Engineer
3. Introduce a merit matrix for the April raise
4. Add team leads under the three largest teams

## Files
- queries.sql: one section per task
- memo.md: the two-page leadership memo
```
