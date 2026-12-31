---
title: "Module quiz: Start here"
---

Questions on how the course works, the analyst's job, relational databases, the Brightcart data and SQL dialects.

```check
You submit an exercise that asks for each store's `store_name` and `city`. Your query returns the right rows but
lists `city` before `store_name`. The task did not ask for a sort. What happens?
- [ ] It fails, because the columns are in the wrong order
- [x] It passes, because the checker compares values and ignores column order
- [ ] It fails, because your column names differ from the solution's
- [ ] It passes only if the rows also come back in the solution's order
> Exercises compare result sets: values must match, column names and order are ignored, and row order matters only
> when the task asks for a specific sort.
```

```check
A marketing manager asks: "How many Corporate customers signed up in each city?" What is the grain of the answer?
- [ ] One row per customer
- [x] One row per city
- [ ] One row per segment
- [ ] A single number
> The answer has one row for each city with a count of Corporate customers. Naming the grain first tells you what
> to group by.
```

```check
Which task is SQL the best tool for?
- [ ] Building an interactive chart that a sales director filters by region
- [ ] A quick what-if model on 50 rows of numbers
- [x] Combining 3 million order lines with the product catalog and totaling revenue per category every week
- [ ] Formatting a table with colors for a slide
> Large data, joins and repeatable logic are SQL's strengths. Charts and formatting belong in a BI tool or
> spreadsheet, fed by the SQL result.
```

```check
Which statement about a primary key is true?
- [ ] It must be the first column in the table
- [ ] It must be a single column
- [x] Its value is unique for every row and never empty
- [ ] It is always a text value
> A primary key identifies each row: unique and not NULL. It can be a combination of columns, such as
> (`employee_id`, `effective_date`) in `salary_history`.
```

```check
`orders.customer_id` contains the value 452. What does that tell you?
- [ ] Order 452 belongs to this customer
- [x] The order was placed by the row in `customers` whose `customer_id` is 452
- [ ] The customer has placed 452 orders
- [ ] Nothing, unless the customer's name is also stored in `orders`
> `orders.customer_id` is a foreign key: it holds the primary key of a row in `customers`. Order IDs and customer
> IDs are unrelated numbers.
```

```check
`employees.manager_id` holds the `employee_id` of each person's manager. What kind of relationship is this?
- [ ] Many-to-many
- [ ] One-to-one
- [x] Self-referencing (a table pointing to itself)
- [ ] Not a relationship, because it is in the same table
> A foreign key can point to its own table. This builds hierarchies: Arjun reports to Sneha, who reports to the CEO,
> whose `manager_id` is NULL.
```

```check
You want total revenue by product. Which table holds the quantity and the price actually charged?
- [ ] `products`
- [ ] `orders`
- [x] `order_items`
- [ ] `returns`
> Each order line in `order_items` has `quantity`, `unit_price` and `discount`. Line revenue is
> `quantity * unit_price * (1 - discount)`. `products.unit_price` is only today's list price.
```

```check
A colleague counts the rows in `web_events` and reports the result as "website visitors". What is wrong?
- [ ] Nothing, each row is a visitor
- [x] The grain is one row per event, so one visitor with many clicks is counted many times
- [ ] `web_events` only contains purchases
- [ ] Visitors are stored in `app_logins`
> Each page view, product view, add to cart, checkout and purchase is a separate row. Visitors must be counted from
> distinct `anonymous_id` values, which you will learn in module 4.
```

```check
You imported a CSV into SQLite and `WHERE email IS NULL` finds nothing, even though some emails were blank in the
file. Which fix is right?
- [ ] `WHERE email = NULL`
- [x] `UPDATE customers SET email = NULLIF(email, '');` then use `IS NULL`
- [ ] Delete the rows with blank emails
- [ ] Re-import the file into Excel first
> SQLite's importers store blank fields as empty strings. `NULLIF(email, '')` turns each empty string into NULL and
> leaves real emails unchanged. `= NULL` never matches anything.
```

```check
Your new employer runs SQL Server, and you find a query online that ends in `LIMIT 10`. What should you expect?
- [ ] It runs the same in every database
- [x] It fails; SQL Server uses `TOP (10)` or `OFFSET ... FETCH` instead
- [ ] It returns 10 random rows
- [ ] It returns everything except 10 rows
> `LIMIT` works in PostgreSQL, MySQL, SQLite, BigQuery and Snowflake, but not in SQL Server. Always check the dialect
> before reusing a query.
```

```check
In which database does `first_name || ' ' || last_name` **not** join the two names by default?
- [ ] PostgreSQL
- [ ] SQLite
- [x] MySQL
- [ ] Snowflake
> In MySQL `||` means logical OR unless the server's SQL mode changes it, so the expression is not a string. Use
> `CONCAT(first_name, ' ', last_name)` there.
```
