---
title: Meet the Brightcart datasets
minutes: 30
job: The first thing you do at a new analyst job is learn the company's tables, what each one holds, its grain and how it joins to the others.
objectives:
  - Name the Brightcart tables and the business area each one serves
  - State the grain of each table and its primary key
  - Peek at a new table safely with SELECT and LIMIT
  - Name the foreign keys that connect the sales tables
review: Brightcart has sales, people, digital, finance and raw-data tables; always learn a table's grain and keys before you query it.
---

Brightcart is a fictional Indian retailer that sells electronics, fashion, home goods, groceries and books through
its website, a marketplace and ten physical stores. Its database is the one you will query for the entire course.
This lesson is a guided tour: for each table you will see what it is for, its grain, and a short peek query.

## How to peek at a table

When you meet a new table, look at a few rows before writing anything serious. `SELECT *` returns every column, and
`LIMIT` keeps the result short:

```sql A safe first look
SELECT *
FROM customers
LIMIT 5;
```

You will learn `LIMIT` properly in module 1. For now, add `LIMIT 5` to any peek so a large table does not flood your
screen. This query counts the rows in every table at once (you do not need to understand it yet):

```sql How big is each table?
SELECT 'customers' AS table_name, COUNT(*) AS row_count FROM customers
UNION ALL SELECT 'orders', COUNT(*) FROM orders
UNION ALL SELECT 'order_items', COUNT(*) FROM order_items
UNION ALL SELECT 'products', COUNT(*) FROM products
UNION ALL SELECT 'returns', COUNT(*) FROM returns
UNION ALL SELECT 'stores', COUNT(*) FROM stores
UNION ALL SELECT 'departments', COUNT(*) FROM departments
UNION ALL SELECT 'employees', COUNT(*) FROM employees
UNION ALL SELECT 'salary_history', COUNT(*) FROM salary_history
UNION ALL SELECT 'web_events', COUNT(*) FROM web_events
UNION ALL SELECT 'app_logins', COUNT(*) FROM app_logins
UNION ALL SELECT 'subscriptions', COUNT(*) FROM subscriptions
UNION ALL SELECT 'gl_accounts', COUNT(*) FROM gl_accounts
UNION ALL SELECT 'gl_transactions', COUNT(*) FROM gl_transactions
UNION ALL SELECT 'budgets', COUNT(*) FROM budgets
UNION ALL SELECT 'raw_leads', COUNT(*) FROM raw_leads;
```

The tables range from 9 rows (`departments`) to over 7,000 (`web_events`). Real company tables are often millions
of rows, which is why the `LIMIT` habit matters.

## Sales: customers, orders, order lines and products

These six tables answer "who bought what, when, where and for how much".

| Table | Grain (one row per) | Primary key | Points to |
|---|---|---|---|
| `customers` | customer | `customer_id` | `referred_by` → another customer |
| `orders` | order (2023 to 2025) | `order_id` | `customer_id` → customers, `store_id` → stores |
| `order_items` | product line within an order | `order_item_id` | `order_id` → orders, `product_id` → products |
| `products` | product in the catalog | `product_id` | |
| `stores` | physical store | `store_id` | `manager_employee_id` → employees |
| `returns` | returned order line | `return_id` | `order_item_id` → order_items |

```sql orders: one row per order
SELECT order_id, customer_id, order_date, status, channel, store_id, region
FROM orders
LIMIT 5;
```

`status` is one of Delivered, Shipped, Processing, Cancelled or Returned. `channel` is Online, Store or Marketplace,
and `store_id` is filled only for Store orders. `order_date` includes a time, such as `2023-01-03 08:09:03`.

```sql order_items: the money lives here
SELECT order_item_id, order_id, product_id, quantity, unit_price, discount
FROM order_items
LIMIT 5;
```

Prices and discounts are on the order line, not the order. Throughout the course, **line revenue** is
`quantity * unit_price * (1 - discount)`, and sales figures exclude cancelled orders.

```sql products: the catalog
SELECT product_id, product_name, category, subcategory, brand, unit_price, unit_cost, is_active
FROM products
LIMIT 5;
```

`unit_price` is today's list price; the price actually charged on each order is `order_items.unit_price`. `unit_cost`
lets you compute profit. `is_active` is 1 for products still sold and 0 for discontinued ones.

```sql stores: ten physical stores
SELECT store_id, store_name, city, region, opened_date
FROM stores;
```

`returns` records each returned line with a `reason` and the `refund_amount` paid.

## People: departments, employees and salary history

| Table | Grain | Primary key | Points to |
|---|---|---|---|
| `departments` | department | `department_id` | |
| `employees` | employee, past or present | `employee_id` | `department_id` → departments, `manager_id` → another employee |
| `salary_history` | salary change | (`employee_id`, `effective_date`) | `employee_id` → employees |

```sql employees: staff past and present
SELECT employee_id, first_name, job_title, department_id, manager_id, hire_date, termination_date, salary
FROM employees
LIMIT 5;
```

An empty `termination_date` means the person still works at Brightcart. These tables power HR questions: headcount,
attrition, pay bands and the reporting hierarchy.

## Digital: web events, app logins and subscriptions

| Table | Grain | Primary key | Notes |
|---|---|---|---|
| `web_events` | website event (Sep to Nov 2025) | `event_id` | `event_type` runs page_view → product_view → add_to_cart → checkout → purchase |
| `app_logins` | customer per day they opened the app (Oct to Dec 2025) | (`customer_id`, `login_date`) | For streaks and active-user counts |
| `subscriptions` | Brightcart Plus membership period | `subscription_id` | An empty `end_date` means still active |

```sql web_events: the clickstream
SELECT event_id, customer_id, anonymous_id, event_time, event_type, page, device, utm_source
FROM web_events
LIMIT 5;
```

`customer_id` is empty when the visitor was not logged in; `anonymous_id` (a cookie ID) is always present. There is
no session ID: in module 10 you will build sessions yourself, which is a classic interview task.

```sql subscriptions: plans and fees
SELECT subscription_id, customer_id, plan, monthly_fee, start_date, end_date, status
FROM subscriptions
LIMIT 5;
```

## Finance: accounts, transactions and budgets

| Table | Grain | Primary key | Notes |
|---|---|---|---|
| `gl_accounts` | general-ledger account | `account_id` | `account_type` is Revenue, COGS or Expense |
| `gl_transactions` | ledger posting (2024 and 2025) | `txn_id` | Revenue is positive, costs negative |
| `budgets` | month, account and cost center | (`budget_month`, `account_id`, `cost_center`) | Budgets are positive for every account type |

```sql The chart of accounts
SELECT account_id, account_name, account_type
FROM gl_accounts;
```

These tables support profit and loss statements and budget-versus-actual reports, a staple request from finance teams.
Watch the sign convention: actual costs are negative in `gl_transactions` but positive in `budgets`.

## Raw data: raw_leads

`raw_leads` is a messy export from a sales CRM, kept messy on purpose for the data cleaning module: names with stray
spaces, cities spelled two ways (Bangalore and Bengaluru), four date formats and deal values like `₹25,000` or `25k`.

```sql raw_leads: real-world mess
SELECT *
FROM raw_leads
LIMIT 8;
```

> [!mistake] Querying before checking the grain
> Summing `order_items` and calling it "orders", or counting `web_events` rows and calling them "visitors", gives
> numbers that look reasonable and are wrong. Before you aggregate, say the grain out loud: "one row per order
> line", "one row per event". Then decide what you are really counting.

> [!tip] Keep the table list open
> Keep this page open in another tab while you work through the course. Professional analysts do the same with their
> company's data dictionary.

## Practice

```exercise
title: Look at the chart of accounts
ordered: false
Return **every column** of the `gl_accounts` table (one row per account).
--- hint
`SELECT *` returns all columns. No `LIMIT` is needed: the table has only 10 rows.
--- solution
SELECT *
FROM gl_accounts;
--- explain
Small reference tables like this are worth reading in full once, so you know the values other tables refer to.
```

```exercise
title: One customer's memberships
ordered: false
Customer 4 cancelled a membership and later re-subscribed. Return **every column** of the `subscriptions` rows for
`customer_id` 4 (one row per subscription).
--- hint
Filter `subscriptions` with `WHERE customer_id = 4`.
--- solution
SELECT *
FROM subscriptions
WHERE customer_id = 4;
--- explain
`subscriptions` has one row per membership period, so one customer can appear more than once. Its grain is not
"one row per customer".
```

```exercise
title: Where are the stores?
ordered: false
Return the `store_name`, `city` and `region` of every store (one row per store).
--- hint
Name the three columns after `SELECT` and use the `stores` table.
--- solution
SELECT store_name, city, region
FROM stores;
--- explain
Listing only the columns you need, instead of `*`, keeps results readable. You will use this habit in every lesson.
```

## Check your understanding

```check
Where do you find the price a customer actually paid for a product on a given order?
- [ ] `products.unit_price`
- [x] `order_items.unit_price`, with `order_items.discount`
- [ ] `orders.discount_code`
- [ ] `returns.refund_amount`
> `products.unit_price` is the current list price. The price charged at the time of the order, and its discount, are
> stored on each order line.
```

```check
What is the grain of `web_events`?
- [ ] One row per visitor
- [ ] One row per session
- [x] One row per event (a page view, product view, add to cart, checkout or purchase)
- [ ] One row per customer per day
> Each click-level action is its own row. Visitors and sessions must be derived from these events.
```

```check
In `employees`, what does an empty `termination_date` mean?
- [x] The employee still works at Brightcart
- [ ] The employee left on an unknown date
- [ ] The row is an error and should be deleted
- [ ] The employee was never hired
> Throughout the course, an active employee is one with `termination_date` empty (`NULL`).
```

## Key takeaways

- Sales tables: `customers`, `orders`, `order_items`, `products`, `stores`, `returns`.
- People tables: `departments`, `employees`, `salary_history`; digital: `web_events`, `app_logins`, `subscriptions`.
- Finance tables: `gl_accounts`, `gl_transactions`, `budgets`; messy data: `raw_leads`.
- Line revenue is `quantity * unit_price * (1 - discount)` from `order_items`, excluding cancelled orders.
