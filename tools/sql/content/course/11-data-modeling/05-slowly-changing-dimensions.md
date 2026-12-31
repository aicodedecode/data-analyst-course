---
title: Slowly changing dimensions
minutes: 40
job: Whenever a report must show "what was true then" (the salary an employee had last June, the segment a customer was in when they ordered), you depend on a slowly changing dimension and on querying it correctly.
objectives:
  - Describe SCD types 0, 1, 2 and 3 and choose one for a given attribute
  - Build a Type 2 dimension with valid_from, valid_to and is_current from a change history
  - Query a Type 2 dimension at a point in time and join facts to the version valid on their date
  - Validate a Type 2 dimension for overlaps and missing current rows
review: Type 1 overwrites, Type 2 adds a new row per change with valid_from, valid_to and is_current, Type 3 keeps a previous-value column; query Type 2 with valid_from <= date AND date < valid_to, never by natural key alone.
---

HR asks: "What was our salary bill by department on 30 June 2024?" `employees.salary` holds only today's salary,
so a query on it answers a different question: what the people employed then would cost at today's pay. Attributes
in dimensions change slowly (salaries once a year, customer addresses now and then), and a **slowly changing
dimension (SCD)** is a design decision about what to keep when they do.

## The four core types

| Type | On change | History kept | Typical use |
|---|---|---|---|
| 0 | Never change the value | Original value only | Hire date, original signup channel, date of birth |
| 1 | Overwrite the value | None | Corrections (typo in a name), attributes nobody reports historically |
| 2 | Close the current row and add a new row | Full history | Salary, customer segment, product category, sales territory |
| 3 | Move the old value to a "previous" column | One previous value | Before/after a reorganization |

Type 2 is the workhorse of data warehouses. Types 4 and 6 are hybrids you may meet in the wild (6 combines 1, 2
and 3), but they are built from the same ideas.

## Type 1: overwrite

A Type 1 change is an `UPDATE`. The table stays simple and always shows the current value, and the old value is
gone. `employees.salary` is effectively Type 1:

```sql Type 1: an overwrite loses history
CREATE TABLE dim_employee_t1 AS
SELECT employee_id, first_name, last_name, salary
FROM employees
WHERE employee_id = 2;

UPDATE dim_employee_t1 SET salary = 4500000 WHERE employee_id = 2;

SELECT employee_id, first_name, salary FROM dim_employee_t1;
```

After the update, nothing in the table records that Sneha Agarwal ever earned 41,43,000. Any report on past
periods now uses the new salary. That is acceptable for fixing errors and wrong for real changes you report on.

## Type 3: a previous-value column

Type 3 keeps exactly one earlier value in an extra column. It answers "before vs after the last change" and
nothing older. You can build it from `salary_history` with `LAG`:

```sql Type 3: current and previous salary
WITH ranked AS (
  SELECT employee_id,
         effective_date,
         salary,
         LAG(salary) OVER (PARTITION BY employee_id ORDER BY effective_date) AS previous_salary,
         ROW_NUMBER() OVER (PARTITION BY employee_id ORDER BY effective_date DESC) AS rn
  FROM salary_history
)
SELECT employee_id,
       salary          AS current_salary,
       previous_salary,
       effective_date  AS changed_on
FROM ranked
WHERE rn = 1
ORDER BY employee_id
LIMIT 10;
```

`previous_salary` is NULL for anyone who has had no revision since being hired. Type 3 suits a one-off event, such
as "old region" and "new region" during a sales-territory reorganization.

## Type 2: a new row for every version

A Type 2 dimension stores one row per **version** of each employee. Each row says when that version was valid:

- `valid_from`: the first day the version applies.
- `valid_to`: the day the next version starts, or a far-future date such as `'9999-12-31'` for the current row.
- `is_current`: 1 for the latest version, so "today's view" is a simple filter.
- A **surrogate key** per version (here `employee_version_key`), because `employee_id` is no longer unique.

`salary_history` already lists each change, so `LEAD` can fill in when each version ends:

```sql Build a Type 2 salary dimension
CREATE TABLE dim_employee_scd2 AS
SELECT ROW_NUMBER() OVER (ORDER BY sh.employee_id, sh.effective_date) AS employee_version_key,
       sh.employee_id,
       e.first_name || ' ' || e.last_name AS employee_name,
       e.department_id,
       sh.salary,
       sh.effective_date AS valid_from,
       COALESCE(LEAD(sh.effective_date) OVER (PARTITION BY sh.employee_id ORDER BY sh.effective_date),
                '9999-12-31') AS valid_to,
       CASE WHEN LEAD(sh.effective_date) OVER (PARTITION BY sh.employee_id ORDER BY sh.effective_date) IS NULL
            THEN 1 ELSE 0 END AS is_current
FROM salary_history AS sh
JOIN employees AS e ON e.employee_id = sh.employee_id;

SELECT employee_version_key, employee_id, employee_name, salary, valid_from, valid_to, is_current
FROM dim_employee_scd2
WHERE employee_id IN (2, 40)
ORDER BY employee_id, valid_from;
```

Sneha Agarwal has six versions, one per salary change, and only the last has `is_current = 1`. The versions
chain together: each `valid_to` equals the next row's `valid_from`.

This lesson uses **half-open** ranges: a version is valid on day D when `valid_from <= D AND D < valid_to`, the
same habit you use for date filters. Many warehouses instead store an inclusive `valid_to` (the day before the next
version) and query with `BETWEEN`. Both work; mixing them double counts the change day or loses it. Check which one
your warehouse uses before writing a query.

The department here is today's department, copied onto every version, because Brightcart keeps no department
history. In a full HR model, a department transfer would also create a new version.

## Point-in-time queries

"As of" questions filter the Type 2 table to the version valid on the date. For the salary bill on 30 June 2024,
also keep only people employed on that day: a Type 2 salary row says nothing about whether the person still worked
there.

```sql Salary bill by department on 30 June 2024
CREATE TABLE dim_employee_scd2 AS
SELECT sh.employee_id,
       e.department_id,
       sh.salary,
       sh.effective_date AS valid_from,
       COALESCE(LEAD(sh.effective_date) OVER (PARTITION BY sh.employee_id ORDER BY sh.effective_date),
                '9999-12-31') AS valid_to
FROM salary_history AS sh
JOIN employees AS e ON e.employee_id = sh.employee_id;

SELECT d.department_name,
       COUNT(*)      AS employees,
       SUM(v.salary) AS salary_bill_2024_06_30
FROM dim_employee_scd2 AS v
JOIN employees   AS e ON e.employee_id = v.employee_id
JOIN departments AS d ON d.department_id = v.department_id
WHERE v.valid_from <= '2024-06-30' AND '2024-06-30' < v.valid_to
  AND e.hire_date  <= '2024-06-30'
  AND (e.termination_date IS NULL OR e.termination_date > '2024-06-30')
GROUP BY d.department_name
ORDER BY salary_bill_2024_06_30 DESC;
```

151 people were employed that day, and each contributes exactly one row: the salary version valid on 30 June. The
same pattern, with the date taken from a fact row instead of a literal, is how facts join to a Type 2 dimension:
`ON v.employee_id = f.employee_id AND v.valid_from <= f.event_date AND f.event_date < v.valid_to`. Warehouses
usually do that lookup once during loading and store the version's surrogate key on the fact row, so reports join
on a single key.

> [!mistake] Joining a Type 2 dimension on the natural key alone
> `JOIN dim_employee_scd2 v ON v.employee_id = e.employee_id` matches every version of the employee, so each
> person appears once per salary change and every sum multiplies. Always add the date condition (or
> `is_current = 1` for today's view), or join on the version's surrogate key.

```sql What the natural-key-only join does
CREATE TABLE dim_employee_scd2 AS
SELECT sh.employee_id, sh.salary,
       sh.effective_date AS valid_from,
       COALESCE(LEAD(sh.effective_date) OVER (PARTITION BY sh.employee_id ORDER BY sh.effective_date),
                '9999-12-31') AS valid_to,
       CASE WHEN LEAD(sh.effective_date) OVER (PARTITION BY sh.employee_id ORDER BY sh.effective_date) IS NULL
            THEN 1 ELSE 0 END AS is_current
FROM salary_history AS sh;

SELECT (SELECT COUNT(*) FROM employees AS e
          JOIN dim_employee_scd2 AS v ON v.employee_id = e.employee_id)                         AS natural_key_only,
       (SELECT COUNT(*) FROM employees AS e
          JOIN dim_employee_scd2 AS v ON v.employee_id = e.employee_id AND v.is_current = 1)    AS current_versions;
```

## Validating a Type 2 dimension

Two checks catch most Type 2 bugs: every entity has exactly one current row, and no two versions of the same
entity overlap.

```sql Type 2 sanity checks
CREATE TABLE dim_employee_scd2 AS
SELECT sh.employee_id,
       sh.effective_date AS valid_from,
       COALESCE(LEAD(sh.effective_date) OVER (PARTITION BY sh.employee_id ORDER BY sh.effective_date),
                '9999-12-31') AS valid_to,
       CASE WHEN LEAD(sh.effective_date) OVER (PARTITION BY sh.employee_id ORDER BY sh.effective_date) IS NULL
            THEN 1 ELSE 0 END AS is_current
FROM salary_history AS sh;

SELECT (SELECT COUNT(*) FROM (SELECT employee_id FROM dim_employee_scd2
                              GROUP BY employee_id HAVING SUM(is_current) <> 1)) AS bad_current_counts,
       (SELECT COUNT(*) FROM dim_employee_scd2 AS a
          JOIN dim_employee_scd2 AS b
            ON a.employee_id = b.employee_id
           AND a.valid_from < b.valid_from          -- each pair once
           AND b.valid_from < a.valid_to)           AS overlapping_pairs;
```

Both are zero. The overlap test is the standard interval rule: two ranges overlap when each one starts before the
other ends.

> [!dialect] Maintaining Type 2 dimensions
> In production, a nightly load closes changed rows and inserts new versions, usually with `MERGE` (SQL Server,
> PostgreSQL 15+, Snowflake, BigQuery) or an `UPDATE` followed by an `INSERT`. Tools such as dbt generate this
> logic for you as "snapshots". The T-SQL below shows the core idea for a staging table of today's salaries.

```tsql
-- 1. Close the current version for employees whose salary changed
UPDATE d
SET valid_to = CAST(GETDATE() AS date), is_current = 0
FROM dim_employee_scd2 AS d
JOIN stg_employee AS s ON s.employee_id = d.employee_id
WHERE d.is_current = 1 AND d.salary <> s.salary;

-- 2. Insert a new current version for new and changed employees
INSERT INTO dim_employee_scd2 (employee_id, salary, valid_from, valid_to, is_current)
SELECT s.employee_id, s.salary, CAST(GETDATE() AS date), '9999-12-31', 1
FROM stg_employee AS s
LEFT JOIN dim_employee_scd2 AS d
  ON d.employee_id = s.employee_id AND d.is_current = 1
WHERE d.employee_id IS NULL;
```

After step 1, changed employees have no current row, so step 2's anti join inserts them along with brand-new
employees.

## Practice

```exercise
title: Last raise, Type 3 style
ordered: true
For employees with `employee_id` **1 to 10**, return `employee_id`, `current_salary` (latest row in
`salary_history`), `previous_salary` (the row before it, NULL if none) and `raise_pct` (percentage increase from
previous to current, rounded to 1 decimal). One row per employee, sorted by `employee_id`.
--- hint
In a CTE, add `LAG(salary)` and `ROW_NUMBER() ... ORDER BY effective_date DESC` partitioned by employee. Keep
`rn = 1`. Use `NULLIF(previous_salary, 0)` in the division.
--- solution
WITH ranked AS (
  SELECT employee_id,
         salary,
         LAG(salary) OVER (PARTITION BY employee_id ORDER BY effective_date) AS previous_salary,
         ROW_NUMBER() OVER (PARTITION BY employee_id ORDER BY effective_date DESC) AS rn
  FROM salary_history
  WHERE employee_id BETWEEN 1 AND 10
)
SELECT employee_id,
       salary AS current_salary,
       previous_salary,
       ROUND(100.0 * (salary - previous_salary) / NULLIF(previous_salary, 0), 1) AS raise_pct
FROM ranked
WHERE rn = 1
ORDER BY employee_id;
--- explain
LAG is computed over the full history before the `rn = 1` filter, so the latest row still sees the one before it.
Filtering inside the CTE would leave only one row per employee and LAG would return NULL.
```

```exercise
title: Salary bill at the end of 2023
ordered: true
Build a Type 2 salary table from `salary_history` (`valid_from` = `effective_date`, `valid_to` = the next
`effective_date` or `'9999-12-31'`). Return the salary bill on **31 December 2023** by department: `department_name`,
`employees` (people employed that day: hired on or before it and with no `termination_date` or one after it) and
`salary_bill` (sum of the salary version valid that day, using `valid_from <= date < valid_to`). One row per
department, sorted by `department_name`.
--- hint
Build the version table in a CTE with LEAD, then join `employees` (for employment dates and `department_id`) and
`departments`, and filter on both the version range and employment.
--- solution
WITH versions AS (
  SELECT employee_id,
         salary,
         effective_date AS valid_from,
         COALESCE(LEAD(effective_date) OVER (PARTITION BY employee_id ORDER BY effective_date),
                  '9999-12-31') AS valid_to
  FROM salary_history
)
SELECT d.department_name,
       COUNT(*) AS employees,
       SUM(v.salary) AS salary_bill
FROM versions AS v
JOIN employees   AS e ON e.employee_id = v.employee_id
JOIN departments AS d ON d.department_id = e.department_id
WHERE v.valid_from <= '2023-12-31' AND '2023-12-31' < v.valid_to
  AND e.hire_date <= '2023-12-31'
  AND (e.termination_date IS NULL OR e.termination_date > '2023-12-31')
GROUP BY d.department_name
ORDER BY d.department_name;
--- explain
The range condition picks exactly one version per employee, and the employment condition removes people who had
not joined or had already left. Using `employees.salary` instead would value the 2023 workforce at 2025 pay.
```

```exercise
title: Average salary on 1 July each year
ordered: true
Using the Type 2 approach, return for each year **2021 to 2025**: `year`, `employees` (people employed on 1 July of
that year) and `avg_salary` (average of the salary version valid on that day, rounded to 0 decimals). Employed means
hired on or before the date and with no `termination_date` or one after it. One row per year, sorted by `year`.
--- hint
Generate the five snapshot dates with a recursive CTE (`'2021-07-01'` then `date(d, '+1 year')`), build versions
with LEAD, then join versions and employees to the dates with range conditions.
--- solution
WITH RECURSIVE snapshot_dates(d) AS (
  SELECT '2021-07-01'
  UNION ALL
  SELECT date(d, '+1 year') FROM snapshot_dates WHERE d < '2025-07-01'
),
versions AS (
  SELECT employee_id,
         salary,
         effective_date AS valid_from,
         COALESCE(LEAD(effective_date) OVER (PARTITION BY employee_id ORDER BY effective_date),
                  '9999-12-31') AS valid_to
  FROM salary_history
)
SELECT CAST(strftime('%Y', s.d) AS INTEGER) AS year,
       COUNT(*) AS employees,
       ROUND(AVG(v.salary), 0) AS avg_salary
FROM snapshot_dates AS s
JOIN versions  AS v ON v.valid_from <= s.d AND s.d < v.valid_to
JOIN employees AS e ON e.employee_id = v.employee_id
WHERE e.hire_date <= s.d
  AND (e.termination_date IS NULL OR e.termination_date > s.d)
GROUP BY s.d
ORDER BY year;
--- explain
Joining a list of dates to a Type 2 table with a range condition produces a periodic snapshot in one query: one
version per employee per date. This is how "headcount and average pay over time" charts are built.
```

## Check your understanding

```check
A customer moves from Pune to Bengaluru. The business wants past sales to stay under Pune and new sales to go under Bengaluru. Which SCD type fits?
- [ ] Type 0
- [ ] Type 1
- [x] Type 2
- [ ] Type 3
> Type 2 adds a new version valid from the move date, so facts before the move point to the Pune version and facts after it to the Bengaluru version. Type 1 would move all history to Bengaluru; Type 3 keeps only one previous value and does not tie facts to versions by date.
```

```check
With half-open validity ranges, which condition finds the version valid on 1 April 2024?
- [ ] `valid_from = '2024-04-01'`
- [ ] `valid_from <= '2024-04-01' AND valid_to <= '2024-04-01'`
- [x] `valid_from <= '2024-04-01' AND '2024-04-01' < valid_to`
- [ ] `is_current = 1`
> The version started on or before the date and ends after it. `valid_from = ...` only finds versions that start that exact day, and `is_current = 1` gives today's version.
```

```check
A report joins `employees` to a Type 2 salary dimension on `employee_id` only, and the total salary bill is about four times too high. Why?
- [ ] The dimension has NULL salaries
- [x] Each employee matches all of their salary versions, so salaries are summed once per version
- [ ] Type 2 dimensions store salaries in thousands
- [ ] The join should be a LEFT JOIN
> The natural key repeats across versions. Add the point-in-time condition, `is_current = 1`, or join on the version's surrogate key.
```

## Key takeaways

- Type 0 never changes, Type 1 overwrites, Type 2 versions rows, Type 3 keeps one previous value.
- Type 2 rows carry `valid_from`, `valid_to`, `is_current` and a surrogate key; build them from a change history
  with LEAD.
- Point-in-time: `valid_from <= D AND D < valid_to` (or `BETWEEN` if `valid_to` is inclusive); never join on the
  natural key alone.
- Check that each entity has one current row and no overlapping versions.
