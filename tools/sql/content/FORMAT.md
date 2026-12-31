# Authoring format for the SQL Analyst Course

Read this whole file before writing. Read `SCHEMA.md` (same folder) for every table and column. A finished
example lesson is `course/02-filtering/01-where.md`: match its depth, tone and structure.

Validate as you go (it executes every query in sql.js, the exact browser engine):

```bash
cd /workspace/projects/38a83ca8-a285-4620-8cd3-1d253654ef34/sql-analyst-course
python3 tools/check_content.py course/05-joins      # any path prefix under tools/content
```

Your work is done only when the checker prints `OK` for your files.

## Audience and voice

- Learner: complete beginner at the start, job-ready data analyst at the end. English, plain words, short paragraphs.
- Second person ("you"), active voice, concrete business questions from Brightcart ("Which region's
  cancellations rose in 2025?"), not foo/bar.
- No filler, no hype, no emoji, no "Let's dive in", "In today's data-driven world", "delve", "leverage",
  "robust", "seamless", "unlock", "game-changer", "In conclusion". No exclamation marks.
- Explain *why* before *how*; one idea per section; show the result shape ("one row per region").
- British/Indian or US spelling: use US spelling consistently (analyze, color, normalize).
- Money is INR; write amounts like `₹1,25,000` only in prose if needed, but prefer plain numbers.

## The engine: SQLite 3.49 in the browser (sql.js)

Every runnable block runs in SQLite. Keep runnable SQL valid SQLite; show other dialects in static blocks.

- Supported: window functions, CTEs incl. recursive, RIGHT/FULL OUTER JOIN, UPSERT (`ON CONFLICT`),
  `RETURNING`, `FILTER (WHERE ...)` on aggregates, `iif()`, `concat()`, `format()/printf()`, `string_agg`/`group_concat`,
  JSON functions, `strftime`, `date()`, `julianday()`, `unixepoch()`.
- Math available: `abs round sqrt power floor ceil log(=natural log) log10 exp pi sign`. NOT available: `ln`, `mod()`
  (use `%`), `trunc`, `ceiling`, `percentile_cont`, `date_trunc`, `datediff`, `extract`, `ilike`, `::` casts, `TOP`.
- Do NOT use `median`, `stdev`, `variance`, `mode`, `lower_quartile` in runnable SQL: they exist only as sql.js
  extras and would teach something that does not exist elsewhere.
- Integer division truncates: `7/2 = 3`. Use `1.0 * a / b` or `CAST(a AS REAL)`.
- Dates are TEXT. Truncate with `strftime('%Y-%m', order_date)`, `date(order_date, 'start of month')`.
  `order_date` and `event_time` include a time part (`YYYY-MM-DD HH:MM:SS`); use `date(order_date)` for the day.
- `LIKE` is case-insensitive for ASCII in SQLite (it is case-sensitive in PostgreSQL). Say so where relevant.
- Each runnable block and each exercise runs on a FRESH copy of the database. A block must be self-contained:
  if you `CREATE TABLE` or `INSERT`, do it in the same block as the `SELECT` that uses it. Multiple statements
  in one block are fine; the editor shows the result of the last statement that returns rows.
- Keep results small enough to read: add `LIMIT` to exploratory samples (10 to 20 rows is plenty).

## Revenue and other definitions (use consistently)

- Line revenue = `quantity * unit_price * (1 - discount)` from `order_items`.
- "Sales/revenue" excludes cancelled orders: `WHERE o.status <> 'Cancelled'` unless the lesson says otherwise.
- Gross profit uses `products.unit_cost * quantity`.
- Active employee: `termination_date IS NULL`. Active subscription: `end_date IS NULL`.

## File types and front matter

All files are Markdown with YAML front matter between `---` lines.

### Lesson (`course/<module>/<lesson-slug>.md`, slugs from `curriculum.yaml`)

```yaml
---
title: Filtering with WHERE            # exactly the title in curriculum.yaml
minutes: 25                            # realistic study time incl. exercises
job: One sentence on where this shows up in a real analyst's week.
objectives:                            # 2-4, start with a verb learners can check
  - Filter rows with comparison operators
  - Explain why text values need quotes
review: One-sentence key takeaway, shown again in spaced review (1, 3, 7, 14 days later).
---
```

Body, in this order (use `##` headings; never `#`, the page title is the h1):

1. A short hook: the business question this lesson answers (2-4 sentences).
2. Concept sections, each with at least one runnable example and a sentence on what the result shows.
3. A `> [!mistake]` callout with the most common error (required).
4. Dialect notes where they differ, using `> [!dialect]` and static dialect blocks.
5. `## Practice`: 2-4 exercises, easy to harder. Lessons need at least 1 exercise; aim for 3.
6. `## Check your understanding`: 2-3 `check` blocks (required >= 2).
7. Optional `## Key takeaways`: 3-5 bullets.

Concept-only lessons (module 00, 11, 15) still need >= 1 exercise and >= 2 runnable blocks total.

### Module overview (`course/<module>/_module.md`)

```yaml
---
title: Filtering rows
summary: One or two sentences on what the module covers and why it matters.
objectives:
  - 3-5 module-level outcomes
---
```
Body: 1-2 short paragraphs (what you will be able to do, which datasets the module uses).

### Module quiz (`course/<module>/quiz.md`)

Front matter `title: Module quiz: <module title>`. Body: 10-12 `check` blocks. Mix recall, reading a query and
predicting its result, spotting a bug, and choosing the right approach for a business question.
Explanations must teach (why the right answer is right and the tempting wrong one is wrong).

### Case study (`projects/<NN-slug>.md`)

```yaml
---
title: Retail sales performance review
summary: One paragraph business brief.
tables: [orders, order_items, products, customers, stores]
skills: [joins, aggregation, window functions]
level: Intermediate
---
```
Body: `## The brief` (stakeholder, question, deadline), `## The data`, `## Tasks` (6-10 exercises building to the
final answer), `## Findings to write up` (what a good analyst would conclude, with the numbers your queries return),
`## Portfolio README template` (a `text` code block they can copy).

### Interview questions (`interview/*.md`)

Front matter: `title`, `summary`. Each conceptual question is an `### ` heading (the question, ending with `?`),
followed by the model answer (1-3 short paragraphs, may include static or runnable code). Coding problems are
`exercise` blocks with `title`, `level: Easy|Medium|Hard`, `topic`, and `company:` style tag if useful
(e.g. `company: E-commerce`, never a real company name), plus `--- explain` with the reasoning.

## Special blocks

### Runnable SQL (editable, with a Run button)

````markdown
```sql
SELECT first_name, last_name, city
FROM customers
WHERE city = 'Pune'
LIMIT 10;
```
````

- Info string flags: ```` ```sql norun ```` shows a read-only SQLite example that is not executed (avoid; prefer
  runnable). ```` ```sql error ```` marks a block that is SUPPOSED to fail (for showing an error); the checker
  asserts it fails.
- Anything after the language that is not a flag is a caption: ```` ```sql Customers in Pune ````.

### Other dialects (static, labelled)

````markdown
```postgres
SELECT DATE_TRUNC('month', order_date) AS month, COUNT(*) FROM orders GROUP BY 1;
```
````
Languages: `postgres`, `tsql`, `mysql`, `bigquery`, `snowflake`, `oracle`. Also `python`, `dax`, `text`, `bash`, `json`, `csv`.

### Exercise (auto-checked against the solution's result set)

````markdown
```exercise
title: Customers in Pune
ordered: false
Return the `first_name` and `last_name` of every customer who lives in Pune.
--- hint
The city is stored in the `city` column. Text values need single quotes.
--- starter
SELECT first_name, last_name
FROM customers
--- solution
SELECT first_name, last_name
FROM customers
WHERE city = 'Pune';
--- explain
WHERE keeps only rows where the condition is true.
```
````

- Header lines (`title:`, `ordered:`, `level:`, `topic:`, `company:`) come first, then the prompt (Markdown).
- The checker compares the learner's result to the solution's: column names and column order are ignored,
  numbers compare to 2 decimals, NULL equals NULL, row order matters only if `ordered: true`.
- The prompt must specify every column to return and any rounding (`rounded to 2 decimals`), so a correct
  learner query cannot be rejected. Say "one row per ...".
- `ordered: true` only when order is part of the task; then the solution needs an ORDER BY with a unique
  tie-breaker so the expected order is fully determined, and the prompt must state the sort.
- The solution must return at least 1 row (under 2000). The starter must not already pass.
- Hint is required in lessons; starter is optional but helpful for beginners; explain is encouraged.

### Self-check (multiple choice, exactly one correct)

````markdown
```check
Which clause removes rows **before** grouping?
- [x] WHERE
- [ ] HAVING
- [ ] ORDER BY
- [ ] LIMIT
> WHERE filters individual rows before GROUP BY runs. HAVING filters the groups afterwards.
```
````

Options 3-4, plausible distractors, one `[x]`. The `>` line(s) are the explanation shown after answering.
Code in a question: use inline backticks, or a short indented 4-space block on its own lines before the options.

### Callouts

```markdown
> [!mistake] Comparing to NULL with =
> `WHERE email = NULL` never matches. Use `WHERE email IS NULL`.
```
Types: `mistake` (required once per lesson), `tip`, `dialect`, `job` (how it is used at work), `note`, `warning`.
The first line after `[!type]` is the callout title.

### Other Markdown

Tables, lists, inline code, links (`https://` only; prefer official docs: postgresql.org/docs, learn.microsoft.com,
dev.mysql.com, sqlite.org). Link to other lessons with a relative path from the lesson page, e.g.
`[GROUP BY](../04-aggregation/02-group-by.html)` (pages are `course/<module>/<lesson-slug>.html`).
Do not use images or raw HTML.
