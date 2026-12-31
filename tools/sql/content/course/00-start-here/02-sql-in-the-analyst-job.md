---
title: SQL in the data analyst job
minutes: 20
job: Most analyst job descriptions list SQL first, because nearly every number a business asks for starts as a query against a database.
objectives:
  - Describe the kinds of requests a data analyst answers with SQL
  - Translate a plain-English business request into the pieces a query needs
  - Choose between SQL, Excel and a BI tool for a given task
review: SQL is how an analyst pulls exactly the rows and totals a question needs from the database; Excel and BI tools are where those results are explored and shown.
---

Before you learn the syntax, it helps to see where SQL fits in the job you are training for. This lesson walks
through a typical week for an analyst at Brightcart, the requests that land in their inbox, and why SQL, rather than
Excel or a dashboard tool, is the first thing they reach for.

## A day in the life

Priya is a data analyst in Brightcart's Data & Analytics team in Bengaluru. A normal Tuesday looks like this:

| Time | Task | Where SQL comes in |
|---|---|---|
| 9:30 | Check the morning sales dashboard; one region looks low | Query yesterday's orders by region to confirm the dip is real, not a data delay |
| 11:00 | Marketing asks how many customers used the code `FESTIVE15` | A filter and a count on `orders` |
| 14:00 | Finance wants monthly revenue against budget for Q3 | Join orders, order lines and budgets, group by month |
| 16:00 | A product manager asks why returns rose | Join `returns` to `order_items` and `products`, count by reason |
| 17:30 | Update the SQL behind a dashboard so it excludes cancelled orders | Edit and test an existing query |

Notice the pattern: someone asks a question in business words, and Priya turns it into a query, checks the numbers
make sense, and hands back an answer with context.

## Typical requests, and the query behind them

Here is the 11:00 request as a query. You will learn every part of it in the coming modules; for now, read it top to
bottom and run it.

```sql How many orders used FESTIVE15?
SELECT COUNT(*) AS festive15_orders
FROM orders
WHERE discount_code = 'FESTIVE15';
```

The answer is a single row with a single number. Most requests are like this: a precise question, a small answer.

The 16:00 request, "why did returns go up?", usually starts with a breakdown:

```sql Returns by reason
SELECT reason, COUNT(*) AS returned_lines
FROM returns
GROUP BY reason
ORDER BY returned_lines DESC;
```

One row per return reason, largest first. A breakdown like this is often the first step of an investigation: it
tells you where to look next.

Requests also come as lists that someone will act on, such as "send me the Corporate customers in Mumbai so the
sales team can call them":

```sql A contact list for the sales team
SELECT first_name, last_name, email, phone
FROM customers
WHERE segment = 'Corporate'
  AND city = 'Mumbai';
```

> [!job] From request to query
> Before writing anything, rewrite the request as four answers: **which table(s)** hold the facts, **which rows**
> count (filters), **what grain** the answer has (one row per what?) and **which measure** (count, sum, average).
> "Monthly revenue by region for 2025, excluding cancellations" becomes: orders and order lines; 2025 and not
> cancelled; one row per month and region; sum of line revenue.

## SQL, Excel or a BI tool?

Analysts use all three, for different jobs.

| Tool | Best at | Weak at |
|---|---|---|
| SQL | Pulling exact rows from millions of records, joining tables, repeatable logic, totals at any grain | Charts, quick what-if edits, sharing with non-technical people |
| Excel / Google Sheets | Small extracts, ad hoc formulas, one-off models, quick charts | Large data (Excel stops at 1,048,576 rows), joining many tables, repeating the same steps reliably |
| BI tools (Power BI, Tableau, Looker) | Interactive dashboards, filters for stakeholders, scheduled refresh | Complex data preparation; slow or wrong when fed messy, unjoined data |

In practice they form a chain: SQL prepares a clean, correct dataset; the BI tool or spreadsheet presents it.
The better your SQL, the simpler and faster everything downstream becomes.

```sql The kind of tidy result a BI tool loves
SELECT channel, status, COUNT(*) AS orders
FROM orders
GROUP BY channel, status
ORDER BY channel, status;
```

One row per channel and status, ready to drop into a chart or a pivot table.

> [!mistake] Exporting everything to Excel first
> A common beginner habit is to download a whole table and filter it in a spreadsheet. It breaks on large tables,
> the steps cannot be repeated or reviewed, and the numbers drift from the database. Filter, join and aggregate in
> SQL, and export only the small result you need.

## What employers test

Analyst interviews and take-home tests check the same skills this course builds, roughly in this order:

1. Selecting, filtering and sorting (modules 1 and 2)
2. Functions, `CASE`, and `NULL` handling (module 3)
3. Aggregation with `GROUP BY` and `HAVING` (module 4)
4. Joins, including spotting double counting (module 5)
5. Subqueries and CTEs (module 6)
6. Window functions for rankings, running totals and period-over-period (module 8)
7. Real-world patterns: cohorts, funnels, deduplication, top N per group (modules 9, 10 and 14)

## Practice

```exercise
title: Change the discount code
ordered: false
Marketing now asks about a different campaign. Return one row with one column: the number of orders that used the
discount code `DIWALI10`.
--- hint
Run the starter, then change the text inside the quotes. Codes are stored in capitals, exactly as written.
--- starter
SELECT COUNT(*) AS orders_with_code
FROM orders
WHERE discount_code = 'FESTIVE15';
--- solution
SELECT COUNT(*) AS orders_with_code
FROM orders
WHERE discount_code = 'DIWALI10';
--- explain
Reusing a working query and changing one value is a real part of the job. The rest of the query stays the same.
```

```exercise
title: A product list for the Books team
ordered: false
The Books category manager wants a list of their products. Return the `product_name` and `unit_price` of every
product in the `Books` category.
--- hint
Start from the starter and change the category value in the `WHERE` line.
--- starter
SELECT product_name, unit_price
FROM products
WHERE category = 'Electronics';
--- solution
SELECT product_name, unit_price
FROM products
WHERE category = 'Books';
--- explain
The `WHERE` line decides which rows appear. Changing `'Electronics'` to `'Books'` switches the whole list.
```

## Check your understanding

```check
A stakeholder asks: "What was our revenue per month in 2025?" What is the grain of the answer?
- [ ] One row per order
- [x] One row per month
- [ ] One row per customer
- [ ] A single number for the whole year
> Grain is "one row per what". Revenue per month means twelve rows, one for each month of 2025.
```

```check
You need a list of 40,000 customers who placed more than three orders in 2025, joined to their subscription status,
refreshed every week. Which tool should do the core work?
- [x] SQL, because it handles large tables, joins and repeatable logic
- [ ] Excel, because it can filter any list
- [ ] A BI dashboard, because it can show tables
- [ ] Email the database administrator each week
> Joining tables, filtering on counts and repeating the same logic every week are what SQL is built for. A spreadsheet
> or BI tool can present the result afterwards.
```

## Key takeaways

- Analysts turn business questions into queries, check the numbers and explain the answer.
- Rewrite every request as tables, filters, grain and measure before writing SQL.
- SQL prepares exact, repeatable datasets; Excel and BI tools explore and present them.
