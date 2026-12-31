---
title: Tables, rows, keys and relationships
minutes: 30
job: Every join you write at work depends on knowing which column identifies a row and which column points to another table.
objectives:
  - Describe a table in terms of rows, columns and grain
  - Identify the primary key of a Brightcart table and explain why it must be unique
  - Follow a foreign key from one table to another by hand
  - Recognize one-to-many, many-to-many and self-referencing relationships
review: A primary key uniquely identifies each row; a foreign key stores another table's primary key so rows can be linked.
---

A customer places an order for running shoes. Where does Brightcart store that fact? Not in one giant spreadsheet,
but across several small tables: one for customers, one for orders, one for the items in each order, one for
products. This lesson explains how those tables are organized and how they point to each other, which is the idea
that makes SQL work.

## Tables, rows and columns

A **relational database** stores data in **tables**. Each table holds one kind of thing.

- A **row** (also called a record) is one instance of that thing: one department, one customer, one order.
- A **column** (also called a field) is one attribute that every row has: a name, a city, a date.
- Every value in a column has the same **data type**, such as integer, decimal number or text.

```sql The departments table
SELECT *
FROM departments;
```

The result has 9 rows, one per department, and 4 columns. The question "one row per what?" is called the table's
**grain**. The grain of `departments` is one row per department; the grain of `orders` is one row per order.
Knowing the grain of every table you touch is the single best protection against wrong totals.

Unlike a spreadsheet, rows in a table have **no built-in order**. If you need a particular order, you ask for it in
the query (you will learn `ORDER BY` in the next module).

## Primary keys: one ID per row

How do you tell two customers apart if both are called Priya Sharma? Every well-designed table has a **primary key**:
a column (or set of columns) whose value is unique for every row and never empty.

```sql customer_id identifies each customer
SELECT customer_id, first_name, last_name, city
FROM customers
LIMIT 10;
```

`customer_id` is the primary key of `customers`. Names, cities and even emails can repeat or change; the ID does not.
The database enforces this: try to add a second department with an ID that already exists and it refuses.

```sql error
INSERT INTO departments (department_id, department_name, annual_budget, location)
VALUES (1, 'Duplicate Team', 1000000, 'Mumbai');
```

The error says the `UNIQUE constraint failed`, because department 1 (Executive) already exists.

Some tables need two columns together to identify a row. In `salary_history`, one employee has many salary rows and
many employees share the same revision date, but the pair (`employee_id`, `effective_date`) is unique. That is a
**composite primary key**.

```sql One employee's salary history
SELECT employee_id, effective_date, salary
FROM salary_history
WHERE employee_id = 1;
```

## Foreign keys: pointing to another table

An order needs to say who placed it. Instead of copying the customer's name and address into every order, the
`orders` table stores just the customer's ID in its `customer_id` column. A column that holds another table's
primary key is a **foreign key**.

```sql Order 1 stores only a customer ID
SELECT order_id, customer_id, order_date, status
FROM orders
WHERE order_id = 1;
```

Order 1 has `customer_id = 452`. To find out who that is, look up 452 in `customers`:

```sql Following the foreign key by hand
SELECT customer_id, first_name, last_name, city
FROM customers
WHERE customer_id = 452;
```

It is Priya Brown from Ahmedabad. Doing this lookup for many rows at once is exactly what a **join** does, which you
will learn in module 5. Storing each fact once and linking by ID means that when Priya changes her email, it changes
in one place, not in 32 orders.

> [!mistake] Assuming an ID means the same thing in every table
> `customer_id = 8` and `order_id = 8` are unrelated rows. A number only links two tables when one column is declared
> as a foreign key to the other. Check the schema before matching columns: `orders.customer_id` points to
> `customers.customer_id`, never to `orders.order_id`.

## Relationships

Keys create three kinds of relationships you will meet constantly.

| Relationship | Meaning | Brightcart example |
|---|---|---|
| One-to-many | One row here, many rows there | One customer has many orders; one department has many employees |
| Many-to-many | Many on both sides, through a linking table | An order contains many products, and a product appears in many orders, linked by `order_items` |
| Self-referencing | A table points to itself | `employees.manager_id` holds another employee's ID; `customers.referred_by` holds another customer's ID |

The many-to-many case is the one beginners find surprising. `order_items` has one row per product line in an order,
with a foreign key to each side:

```sql The lines in order 10
SELECT order_item_id, order_id, product_id, quantity, unit_price, discount
FROM order_items
WHERE order_id = 10;
```

Order 10 has four lines, each pointing to a different product. A table like `order_items` is called a linking,
bridge or junction table.

The self-reference in `employees` builds the company's reporting chain:

```sql Who reports to whom
SELECT employee_id, first_name, job_title, manager_id
FROM employees
WHERE employee_id IN (1, 2, 16);
```

Arjun (16) reports to Sneha (2), who reports to Meera (1). Meera's `manager_id` is empty (`NULL`) because, as CEO,
she reports to no one.

> [!dialect] Are foreign keys enforced?
> PostgreSQL, SQL Server and MySQL (with the default InnoDB engine) reject a row whose foreign key points to a missing
> parent. SQLite, the engine this site runs, only enforces foreign keys after `PRAGMA foreign_keys = ON;`, which is off
> by default. Either way, the declared keys tell you how the tables are meant to connect.

## Practice

```exercise
title: Who placed order 3?
ordered: false
Order 3 was placed by the customer with `customer_id` 8. Return that customer's `first_name`, `last_name` and `city`
(one row).
--- hint
Query the `customers` table and keep the row where `customer_id = 8`.
--- starter
SELECT first_name, last_name, city
FROM customers
WHERE customer_id = 1;
--- solution
SELECT first_name, last_name, city
FROM customers
WHERE customer_id = 8;
--- explain
`customer_id` is the primary key of `customers`, so this filter returns exactly one row. This is the lookup a join
automates.
```

```exercise
title: The other side of one-to-many
ordered: false
Return the `order_id`, `order_date` and `status` of every order placed by customer 452 (one row per order).
--- hint
In `orders`, the foreign key `customer_id` says who placed each order. Filter on it.
--- solution
SELECT order_id, order_date, status
FROM orders
WHERE customer_id = 452;
--- explain
One customer, many orders: filtering the "many" table on its foreign key returns every matching row.
```

```exercise
title: Which product was in order 1?
ordered: false
Order 1 has a single line, for the product with `product_id` 28. Return that product's `product_name` and `category`.
--- hint
Look in `products` and filter on its primary key.
--- solution
SELECT product_name, category
FROM products
WHERE product_id = 28;
--- explain
`order_items.product_id` is a foreign key to `products.product_id`, so the product's details live in `products`.
```

## Check your understanding

```check
Why does `orders` store `customer_id` instead of the customer's name and city?
- [ ] Because text columns are not allowed in the orders table
- [x] So each customer's details are stored once and linked by ID, avoiding duplicates that can drift apart
- [ ] Because names are always unique, so an ID is not needed
- [ ] So the orders table can be sorted by customer
> Storing a foreign key keeps each fact in one place. Names repeat and change; the ID is stable and unique.
```

```check
Which column pair is the primary key of `salary_history`?
- [ ] `salary` alone
- [ ] `employee_id` alone
- [x] `employee_id` and `effective_date` together
- [ ] `effective_date` alone
> One employee has many salary rows and many employees share a revision date, so neither column alone is unique.
> The combination is.
```

```check
An order can contain many products, and a product can appear in many orders. How is this modeled?
- [ ] A `product_id` column in `orders`
- [ ] An `order_id` column in `products`
- [x] A linking table, `order_items`, with a foreign key to each
- [ ] It cannot be modeled in a relational database
> Many-to-many relationships need a linking table. Each row of `order_items` connects one order to one product.
```

## Key takeaways

- A table holds one kind of thing; its grain is "one row per what".
- A primary key is unique and never empty; it can span more than one column.
- A foreign key stores another table's primary key, which is how tables link.
- Linking tables model many-to-many; self-references model hierarchies like managers and referrals.
