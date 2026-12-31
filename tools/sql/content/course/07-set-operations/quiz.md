---
title: "Module quiz: Set operations"
---

Eleven questions on UNION, INTERSECT, EXCEPT and set-based reporting. Each explanation says why the right answer is
right and why the tempting wrong one is wrong.

```check
You stack this year's and last year's order extracts to compute total revenue. Which operator should you use?
- [ ] UNION, because it removes errors
- [x] UNION ALL, because every order row must be kept and it avoids an unnecessary de-duplication step
- [ ] INTERSECT, because both years share columns
- [ ] EXCEPT, because the years do not overlap
> UNION ALL appends rows unchanged. UNION would sort or hash the whole result and merge any identical-looking rows, undercounting revenue and costing time.
```

```check
`stores` has 10 rows with 10 different cities. `employees` has 220 rows with 13 different locations, and all 10 store cities are among them. How many rows does `SELECT city FROM stores UNION SELECT location FROM employees` return?
- [ ] 230
- [ ] 23
- [x] 13
- [ ] 10
> UNION returns the distinct values of the combined result. The 10 store cities are already among the 13 employee locations, so 13 distinct values remain. UNION ALL would return 230.
```

```check
Spot the bug.

    SELECT first_name, last_name, email FROM customers
    UNION ALL
    SELECT email, first_name, last_name FROM employees;

- [ ] UNION ALL requires the same table on both sides
- [x] Columns are matched by position, so employee emails land in the `first_name` column
- [ ] The second SELECT needs aliases matching the first
- [ ] The query fails because the column names differ
> Set operations match columns by position, not by name. The query runs without error and produces a scrambled result. List columns in the same order in every branch.
```

```check
Which statement about a set operation's output column names is true?
- [ ] They come from the last SELECT
- [x] They come from the first SELECT; aliases in later branches are ignored
- [ ] Each branch keeps its own names
- [ ] They are always generic names such as column1
> The first branch defines the output columns' names. Put meaningful aliases there.
```

```check
In PostgreSQL, what happens with `SELECT store_id FROM stores UNION ALL SELECT store_name FROM stores;`?
- [ ] It returns 20 rows, mixing numbers and text
- [x] It fails with `UNION types integer and text cannot be matched`
- [ ] It returns only the 10 numeric rows
- [ ] It converts the names to NULL
> PostgreSQL requires compatible types per column. SQLite would accept the query, and SQL Server would try converting the text to int and fail at run time. Cast explicitly so the query behaves the same everywhere.
```

```check
297 customers ordered in 2024. `INTERSECT` with 2025 buyers returns 239 customers. How many does `2024 buyers EXCEPT 2025 buyers` return?
- [ ] 239
- [x] 58
- [ ] 297
- [ ] It cannot be known without running it
> Every distinct 2024 buyer either ordered in 2025 (in the INTERSECT) or did not (in the EXCEPT), so 297 - 239 = 58. Checks like this confirm your queries agree.
```

```check
You need customers who have a membership but have never ordered. Which query is correct?
- [ ] `SELECT customer_id FROM orders EXCEPT SELECT customer_id FROM subscriptions;`
- [x] `SELECT customer_id FROM subscriptions EXCEPT SELECT customer_id FROM orders;`
- [ ] `SELECT customer_id FROM subscriptions INTERSECT SELECT customer_id FROM orders;`
- [ ] `SELECT customer_id FROM subscriptions UNION SELECT customer_id FROM orders;`
> EXCEPT keeps rows of the first query that are missing from the second, so the population (members) goes first. The first option answers the reverse question: buyers without a membership.
```

```check
Two queries each return the row `('Dubai', NULL)`. You compare them with EXCEPT. What happens?
- [x] The row is treated as matching, so it is not in the EXCEPT result
- [ ] The row is in the result, because NULL never equals NULL
- [ ] The query fails, because EXCEPT cannot handle NULL
- [ ] The row appears twice
> Set operations treat NULLs as equal when comparing rows. That makes EXCEPT a reliable way to compare tables with optional columns, unlike a join on `a.state = b.state`.
```

```check
In SQLite, what does `SELECT 1 UNION SELECT 2 INTERSECT SELECT 3;` return, and what would PostgreSQL return?
- [ ] Both return 1
- [ ] Both return no rows
- [x] SQLite returns no rows; PostgreSQL returns 1
- [ ] SQLite returns 1 and 2; PostgreSQL returns 1
> SQLite evaluates set operators left to right: (1 UNION 2) INTERSECT 3 is empty. PostgreSQL gives INTERSECT higher precedence: 1 UNION (2 INTERSECT 3) is {1}. Make grouping explicit with subqueries.
```

```check
You add a total row to a regional revenue report with UNION ALL. How do you make sure it is always the last row?
- [ ] Write the total branch last; UNION ALL preserves branch order
- [ ] `ORDER BY revenue DESC`
- [x] Add a sort key column (1 for regions, 2 for the total), wrap the stack in a subquery, and `ORDER BY sort_key, revenue DESC`
- [ ] Use UNION instead of UNION ALL
> Without ORDER BY, row order is not guaranteed, and sorting by revenue descending puts the total (the largest value) first. A sort key states the intended order; the wrapper lets you sort by it without displaying it.
```

```check
Your company runs Oracle 19c, and you need rows of `staging` missing from `production`. Which do you write?
- [ ] `SELECT * FROM staging EXCEPT SELECT * FROM production;`
- [x] `SELECT * FROM staging MINUS SELECT * FROM production;`
- [ ] `SELECT * FROM staging EXCEPT ALL SELECT * FROM production;`
- [ ] `SELECT * FROM staging NOT IN production;`
> Oracle names this operator MINUS. EXCEPT is accepted only from Oracle 21c, and to prove the tables match you would also run the reverse direction.
```
