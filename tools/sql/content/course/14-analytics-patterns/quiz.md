---
title: "Module quiz: Analytics patterns"
---

Questions on top N per group, gaps and islands, pivoting, latest record per key, share and growth, Pareto and RFM
segmentation, and medians and percentiles.

```check
The category manager wants the three best-selling products **in each category**, and two products tie for third place
in one category. She wants both of them shown. Which ranking function should you filter on with `<= 3`?
- [ ] `ROW_NUMBER()`, because it always returns exactly three rows per category
- [x] `RANK()`, because tied products share a rank, so both get 3
- [ ] `NTILE(3)`, because it splits each category into three groups
- [ ] No window function: `ORDER BY units DESC LIMIT 3` is enough
> `RANK()` gives tied rows the same rank, so both third-place products pass `<= 3`. `ROW_NUMBER()` would keep only
> one of them, chosen by the tie-breaker. `LIMIT 3` applies once to the whole result and ignores categories, and
> `NTILE(3)` makes three equal-sized groups, not a top three.
```

```check
Why does the top-N pattern compute the rank in a CTE and filter it in the outer query, instead of writing
`WHERE RANK() OVER (...) <= 3` directly?
- [ ] Because RANK() is slower inside WHERE
- [x] Because WHERE runs before window functions are computed, so a window function cannot appear in WHERE
- [ ] Because the outer query is needed to sort the result
- [ ] It is only a style preference; both forms work
> In the logical order, WHERE filters rows before SELECT computes window functions, so databases reject a window
> function in WHERE. Compute it in a CTE or subquery, then filter on its alias outside. (Some warehouses offer
> `QUALIFY` as a shortcut for exactly this.)
```

```check
For customer 7, logins on `2025-10-03`, `2025-10-04`, `2025-10-05` and `2025-10-08` get `ROW_NUMBER()` values 1, 2,
3 and 4 in date order. What does `date(julianday(login_date) - rn)` return for these four rows?
- [ ] `2025-10-02` for all four rows
- [x] `2025-10-02` for the first three and `2025-10-04` for the last
- [ ] `2025-10-02`, `2025-10-03`, `2025-10-04` and `2025-10-05`
- [ ] NULL, because you cannot subtract from a date
> Inside a run of consecutive days the date and the row number both rise by one, so the difference stays at
> 2025-10-02. The skipped days (6 and 7 October) make the date jump by three while rn rises by one, so the fourth row
> gets a new key, 2025-10-04: a new island.
```

```check
You pivot 2025 revenue into one column per channel with `SUM(CASE WHEN channel = 'Online' THEN revenue END)` and two
similar columns, but write `GROUP BY category, channel`. What do you get?
- [ ] One row per category with three filled columns, as intended
- [x] One row per category and channel, each with a value in one channel column and NULL in the other two
- [ ] An error, because channel is used inside CASE
- [ ] One row in total
> The pivot column belongs only inside the CASE expressions. Grouping by it as well splits every category into one row
> per channel, which produces the staircase of NULLs. Group by the row dimension (category) only.
```

```check
You need each employee's current salary from `salary_history`. A colleague writes
`SELECT employee_id, MAX(effective_date), salary FROM salary_history GROUP BY employee_id`. What is wrong?
- [ ] Nothing; MAX makes the database return the salary from the latest row
- [x] `salary` is neither grouped nor aggregated: PostgreSQL and SQL Server reject it, and other engines may return a salary from any row
- [ ] MAX does not work on text dates
- [ ] It needs ORDER BY effective_date DESC to pick the latest row
> SQLite happens to return the value from the row holding the maximum, but that is SQLite-only behavior. The portable
> pattern is `ROW_NUMBER() OVER (PARTITION BY employee_id ORDER BY effective_date DESC)` in a CTE, keeping `rn = 1`.
```

```check
"What was each employee's salary on 31 December 2024?" Which approach is correct?
- [x] Filter `effective_date <= '2024-12-31'` inside the CTE, then rank newest first and keep `rn = 1`
- [ ] Rank all rows newest first, then keep `rn = 1 AND effective_date <= '2024-12-31'` in the outer query
- [ ] Keep rows with `effective_date = '2024-12-31'`
- [ ] Take `MIN(effective_date)` per employee
> For a point-in-time question, discard the rows that did not exist yet before ranking. Filtering after ranking takes
> each employee's newest row (often from 2025) and then throws it away, so most employees disappear. Few salary
> changes fall exactly on 31 December, so the equality filter returns almost nothing.
```

```check
Electronics revenue went from 40% to 44% of total revenue. How should you describe the change?
- [ ] Electronics share grew by 4%
- [x] Electronics share grew by 4 percentage points, which is a 10% relative increase in share
- [ ] Electronics revenue grew by 10%
- [ ] Electronics share grew by 44%
> The difference between two percentages is measured in percentage points (44 - 40 = 4). "Grew by 4%" would mean
> 40% * 1.04 = 41.6%. The share change says nothing on its own about revenue growth, which depends on the total too.
```

```check
You compute each category's share of revenue with `revenue / SUM(revenue) OVER ()`, and add
`WHERE category IN ('Books', 'Grocery')` so the report shows only those two. What happens to the shares?
- [ ] They stay the shares of total revenue
- [x] They become shares of Books plus Grocery only, so the two add up to 100%
- [ ] The query fails because the window has no PARTITION BY
- [ ] They become NULL
> The window total sees only the rows that survive WHERE, so the denominator shrinks to the two categories. Compute
> shares over all categories in a CTE, then filter in the outer query.
```

```check
In an ABC analysis you compute a running total with `SUM(revenue) OVER (ORDER BY revenue DESC)` and no frame clause.
Two products have identical revenue. What goes wrong, and what fixes it?
- [ ] Nothing goes wrong; running totals ignore ties
- [x] Both tied products get the same running total, already including each other; add a unique tie-breaker and `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`
- [ ] The query fails; add PARTITION BY product_id
- [ ] The second product gets NULL; wrap the sum in COALESCE
> With ORDER BY and no frame, the default frame is RANGE ... CURRENT ROW, which includes all peers (rows with the same
> value). A unique tie-breaker with a ROWS frame makes each product add only its own revenue.
```

```check
In an RFM model where 5 is best, 118 customers have exactly one order. You score frequency with
`NTILE(5) OVER (ORDER BY frequency, customer_id)`, and each bucket holds 106 customers. What is the consequence?
- [ ] All 118 one-order customers get F = 1
- [x] 106 of them get F = 1 and 12 get F = 2, although they behave identically
- [ ] NTILE fails because the values are not distinct
- [ ] The one-order customers are spread evenly across all five scores
> NTILE fills buckets by row count, so tied values can be split across buckets; the customer_id tie-breaker only
> makes the split repeatable. Fixed thresholds or PERCENT_RANK give tied values the same score.
```

```check
A department has 6 active employees. Which query fragment returns its median salary, with the median defined as the
average of the two middle values?
- [ ] `WHERE rn = n / 2`, then the salary
- [ ] `WHERE rn = ceil(0.5 * n)`, then the salary
- [x] `WHERE rn IN ((n + 1) / 2, (n + 2) / 2)`, then `AVG(salary)`
- [ ] `WHERE rn BETWEEN 1 AND n`, then `AVG(salary)`
> With integer n = 6, the two expressions give rows 3 and 4, and AVG returns their midpoint (for an odd n both give the
> same row). `n / 2` and `ceil(0.5 * n)` both return only row 3, the lower middle, which is the discrete median.
> Averaging all rows is the mean.
```

```check
You need the 90th percentile of delivery time in SQL Server and want it to match `PERCENTILE_DISC(0.9)`. A colleague
proposes `MAX(days)` of bucket 9 from `NTILE(10) OVER (ORDER BY days)`. Which statement is correct?
- [ ] The NTILE approach is equivalent; bucket 9 always ends at the 90th percentile
- [ ] SQL Server has no percentile functions, so NTILE is the only option
- [x] `PERCENTILE_DISC(0.9) WITHIN GROUP (ORDER BY days) OVER ()` returns the value at row ceil(0.9 * n); NTILE bucket edges follow row counts and can miss it
- [ ] `PERCENTILE_DISC` interpolates between two rows, so it will not return a real delivery time
> SQL Server supports PERCENTILE_DISC and PERCENTILE_CONT as analytic functions with an OVER clause. The discrete
> version returns an actual value: the first whose cumulative share reaches 0.9. NTILE puts extra rows in the first
> buckets when n does not divide evenly, so its edges are not percentiles. It is PERCENTILE_CONT that interpolates.
```
