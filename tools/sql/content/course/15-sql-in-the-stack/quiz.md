---
title: "Module quiz: SQL in the analytics stack"
---

Questions on SQL for BI tools, SQL with Python, documenting and testing SQL, and interview technique.

```check
A Power BI report on a 20-million-row sales table must be fast for users, and data from last night is fresh
enough. Which storage mode fits best?
- [x] Import, with a scheduled daily refresh
- [ ] DirectQuery, so every visual queries the database
- [ ] DirectQuery with no indexes on the source
- [ ] Neither; Power BI cannot handle 20 million rows
> Import compresses the data into Power BI's in-memory engine and is the fastest for users. DirectQuery is for
> data that must be live or is too large to import, at the cost of querying the source on every interaction.
```

```check
What does "query folding" mean in Power Query?
- [ ] Compressing the imported data
- [x] Translating applied steps into a native query (such as SQL) that the source database executes
- [ ] Merging two queries into one table
- [ ] Caching query results in the browser
> When steps fold, filtering and grouping happen in the database and only the result travels to Power BI. A step
> that cannot fold forces it and every later step to run inside Power BI.
```

```check
Which fact view design is best for a Power BI star schema?
- [ ] One row per order with product names, customer names and a margin % column
- [x] One row per order line with integer keys to the dimensions and additive columns (quantity, revenue, cost)
- [ ] One wide table that repeats every dimension attribute on every row, plus pre-averaged ratios
- [ ] A view with ORDER BY so visuals load in order
> Facts carry keys and additive measures at a clear grain; descriptive attributes live in dimensions; ratios are
> DAX measures computed from sums. Row order in a view is never guaranteed.
```

```check
An incremental refresh policy uses `RangeStart` and `RangeEnd`. Which filter is correct?
- [ ] `[order_datetime] >= RangeStart and [order_datetime] <= RangeEnd`
- [x] `[order_datetime] >= RangeStart and [order_datetime] < RangeEnd`
- [ ] `[order_datetime] > RangeStart and [order_datetime] < RangeEnd`
- [ ] `Date.Year([order_datetime]) = Date.Year(RangeStart)`
> The half-open range puts each row in exactly one partition. Using `<=` at both ends duplicates boundary rows,
> `>` at the start drops them, and wrapping the column in a function can prevent folding.
```

```check
Spot the bug in this Python line:

    pd.read_sql_query(f"SELECT * FROM orders WHERE region = '{region}'", con)

- [ ] `read_sql_query` cannot run SELECT *
- [x] The value is pasted into the SQL text, allowing SQL injection and breaking on quotes; pass it with `params=`
- [ ] f-strings are not allowed in Python 3
- [ ] The connection must be closed first
> Values belong in parameters: `pd.read_sql_query("SELECT * FROM orders WHERE region = ?", con, params=(region,))`.
> The database then treats the input strictly as a value.
```

```check
A notebook downloads all 30 million web events to compute daily event counts per device with pandas. What is the
better approach?
- [ ] Download in chunks of one million rows
- [x] Group by day and device in SQL and download only the aggregated rows
- [ ] Convert the table to CSV first
- [ ] Use a Python loop over a database cursor
> Aggregating in the database returns a few hundred rows instead of 30 million. Use pandas for what follows:
> charts, statistics, modeling.
```

```check
A data test query for "`customers.customer_id` is unique" returns 3 rows. What does that mean?
- [ ] The test passed for 3 customers
- [x] The test failed: 3 customer_id values appear more than once
- [ ] There are 3 customers in total
- [ ] The test could not run
> Data tests return failing rows; zero rows is a pass. Each row of a uniqueness test is a duplicated value.
```

```check
In dbt, what does `{{ ref('stg_orders') }}` do inside a model?
- [ ] Runs a test on stg_orders
- [x] Refers to another model, so dbt resolves its table name and builds models in dependency order
- [ ] Creates a reference document in the README
- [ ] Imports a raw table from the source system
> `ref` connects models and drives the build order and lineage graph. Raw tables loaded by other tools are referenced
> with `source()`.
```

```check
Which comment is most useful at the top of a saved query?
- [ ] `-- this query selects from orders`
- [x] `-- Grain: one row per customer per month; cancelled orders excluded per finance policy`
- [ ] `-- written quickly, may have bugs`
- [ ] `-- SELECT, FROM, WHERE, GROUP BY`
> The grain and the business rules are what a reader needs to use the result correctly. Comments that restate the
> code add nothing.
```

```check
In a live interview you are asked for "monthly active customers". What is the best first move?
- [ ] Start typing a GROUP BY on orders
- [x] Clarify what "active" means (ordered, logged in, subscribed), which months, and whether cancelled orders count
- [ ] Say the question is ambiguous and stop
- [ ] Ask the interviewer to write the query
> Clarifying the definition and scope, then stating your interpretation, shows the judgment interviewers look for.
> Different definitions give different numbers.
```

```check
"Return the employee with the second-highest salary in each department." Two people share the top salary in Sales.
Which function returns the next distinct salary as rank 2?
- [ ] ROW_NUMBER
- [ ] RANK
- [x] DENSE_RANK
- [ ] NTILE
> With a shared top salary, ROW_NUMBER gives 2 to the second top earner, RANK jumps from 1 to 3, and DENSE_RANK
> gives the next distinct salary rank 2. Name the choice and the tie behavior in the interview.
```

```check
Your take-home brief suggests about 3 hours. Which submission is strongest?
- [ ] 25 hours of work with a machine-learning model nobody asked for
- [ ] Only the final numbers, without queries
- [x] Findings first, a list of assumptions, commented CTE-based queries, and the validation checks you ran
- [ ] Queries only, with no explanation, to save the reviewer time
> Reviewers grade correctness, then communication and judgment. Clear findings, explicit assumptions and visible
> validation show all three within the expected time.
```
