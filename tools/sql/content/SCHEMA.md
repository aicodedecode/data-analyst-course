# Course database schema (assets/db/course.sqlite)

Generated from tools/gen_data.py. Fictional retailer **Brightcart** (India + a few international customers). Money in INR. Dates are TEXT in ISO format.

## products (46 rows)

Product catalogue with list price and cost.

```
CREATE TABLE products (
  product_id   INTEGER PRIMARY KEY,
  product_name TEXT NOT NULL,
  category     TEXT NOT NULL,
  subcategory  TEXT NOT NULL,
  brand        TEXT,            -- NULL for unbranded items
  unit_price   REAL NOT NULL,   -- current list price, INR
  unit_cost    REAL NOT NULL,   -- INR
  launch_date  TEXT NOT NULL,
  is_active    INTEGER NOT NULL -- 1 = still sold, 0 = discontinued
)
```

Sample rows:

```
product_id | product_name | category | subcategory | brand | unit_price | unit_cost | launch_date | is_active
1 | Orbit Smartphone 5G | Electronics | Phones | Orbit | 13479.0 | 6798.42 | 2024-11-22 | 1
2 | Orbit Smartphone Lite | Electronics | Phones | Orbit | 12409.0 | 6604.25 | 2023-07-26 | 1
3 | Nimbus Smartphone Pro | Electronics | Phones | Nimbus | 27209.0 | 20036.06 | 2025-06-01 | 1
```

## customers (600 rows)

Brightcart customers (B2C and B2B).

```
CREATE TABLE customers (
  customer_id INTEGER PRIMARY KEY,
  first_name  TEXT NOT NULL,
  last_name   TEXT NOT NULL,
  email       TEXT,             -- NULL when not provided
  phone       TEXT,
  city        TEXT NOT NULL,
  state       TEXT,             -- NULL outside India
  country     TEXT NOT NULL,
  signup_date TEXT NOT NULL,
  segment     TEXT NOT NULL,    -- Consumer / Small Business / Corporate
  referred_by INTEGER REFERENCES customers(customer_id)  -- self-reference, NULL if organic
)
```

Sample rows:

```
customer_id | first_name | last_name | email | phone | city | state | country | signup_date | segment | referred_by
1 | Krishna | Mehta | krishna.mehta1@gmail.com | +91 9805444971 | Chennai | Tamil Nadu | India | 2023-12-10 | Consumer | None
2 | Aadhya | Ali | None | +91 9558972185 | Hyderabad | Telangana | India | 2023-03-28 | Consumer | None
3 | Anika | Shah | anika.shah3@yahoo.in | +91 9266493606 | Hyderabad | Telangana | India | 2024-06-27 | Consumer | None
```

## departments (9 rows)

Departments with annual people budget.

```
CREATE TABLE departments (
  department_id   INTEGER PRIMARY KEY,
  department_name TEXT NOT NULL UNIQUE,
  annual_budget   REAL NOT NULL,   -- INR
  location        TEXT NOT NULL
)
```

Sample rows:

```
department_id | department_name | annual_budget | location
1 | Executive | 9000000.0 | Mumbai
2 | Sales | 42000000.0 | Mumbai
3 | Operations | 38000000.0 | Pune
```

## employees (220 rows)

Brightcart staff, past and present.

```
CREATE TABLE employees (
  employee_id        INTEGER PRIMARY KEY,
  first_name         TEXT NOT NULL,
  last_name          TEXT NOT NULL,
  email              TEXT NOT NULL UNIQUE,
  department_id      INTEGER NOT NULL REFERENCES departments(department_id),
  job_title          TEXT NOT NULL,
  manager_id         INTEGER REFERENCES employees(employee_id),  -- NULL for the CEO
  hire_date          TEXT NOT NULL,
  termination_date   TEXT,            -- NULL = still employed
  salary             REAL NOT NULL,   -- current annual salary, INR
  gender             TEXT,            -- 'F', 'M' or NULL (not disclosed)
  location           TEXT NOT NULL,
  performance_rating INTEGER          -- 1..5, NULL if hired too recently
)
```

Sample rows:

```
employee_id | first_name | last_name | email | department_id | job_title | manager_id | hire_date | termination_date | salary | gender | location | performance_rating
1 | Meera | Kulkarni | meera.kulkarni@brightcart.in | 1 | Chief Executive Officer | None | 2019-04-01 | None | 9500000.0 | F | Mumbai | 5
2 | Sneha | Agarwal | sneha.agarwal.2@brightcart.in | 2 | Head of Sales | 1 | 2020-07-12 | None | 4143000.0 | F | Mumbai | 4
3 | Sneha | Hassan | sneha.hassan.3@brightcart.in | 3 | Head of Operations | 1 | 2019-12-02 | None | 4191000.0 | F | Pune | 3
```

## salary_history (787 rows)

One row per salary change (hire, then each April revision).

```
CREATE TABLE salary_history (
  employee_id    INTEGER NOT NULL REFERENCES employees(employee_id),
  effective_date TEXT NOT NULL,
  salary         REAL NOT NULL,
  PRIMARY KEY (employee_id, effective_date)
)
```

Sample rows:

```
employee_id | effective_date | salary
1 | 2019-04-01 | 5779000.0
1 | 2020-04-01 | 6321000.0
1 | 2021-04-01 | 6981000.0
```

## stores (10 rows)

Physical stores. Online orders have store_id NULL.

```
CREATE TABLE stores (
  store_id            INTEGER PRIMARY KEY,
  store_name          TEXT NOT NULL,
  city                TEXT NOT NULL,
  region              TEXT NOT NULL,
  opened_date         TEXT NOT NULL,
  manager_employee_id INTEGER REFERENCES employees(employee_id)
)
```

Sample rows:

```
store_id | store_name | city | region | opened_date | manager_employee_id
1 | Brightcart Mumbai | Mumbai | West | 2019-04-23 | 16
2 | Brightcart Pune | Pune | West | 2018-12-10 | 25
3 | Brightcart Delhi | Delhi | North | 2019-04-03 | 29
```

## orders (2957 rows)

One row per order, 2023-01-01 to 2025-12-31.

```
CREATE TABLE orders (
  order_id      INTEGER PRIMARY KEY,
  customer_id   INTEGER NOT NULL REFERENCES customers(customer_id),
  order_date    TEXT NOT NULL,   -- 'YYYY-MM-DD HH:MM:SS', local time
  ship_date     TEXT,            -- NULL when cancelled or still processing
  status        TEXT NOT NULL,   -- Delivered / Shipped / Processing / Cancelled / Returned
  channel       TEXT NOT NULL,   -- Online / Store / Marketplace
  store_id      INTEGER REFERENCES stores(store_id),  -- NULL unless channel = 'Store'
  region        TEXT NOT NULL,   -- customer's region
  discount_code TEXT
)
```

Sample rows:

```
order_id | customer_id | order_date | ship_date | status | channel | store_id | region | discount_code
1 | 452 | 2023-01-03 08:09:03 | 2023-01-08 | Delivered | Online | None | West | None
2 | 106 | 2023-01-07 17:30:03 | 2023-01-11 | Delivered | Online | None | West | None
3 | 8 | 2023-01-09 08:37:03 | None | Cancelled | Online | None | West | None
```

## order_items (5167 rows)

Order lines. Line revenue = quantity * unit_price * (1 - discount).

```
CREATE TABLE order_items (
  order_item_id INTEGER PRIMARY KEY,
  order_id      INTEGER NOT NULL REFERENCES orders(order_id),
  product_id    INTEGER NOT NULL REFERENCES products(product_id),
  quantity      INTEGER NOT NULL CHECK (quantity > 0),
  unit_price    REAL NOT NULL,    -- price charged per unit before discount, INR
  discount      REAL NOT NULL DEFAULT 0  -- fraction, 0.10 = 10% off
)
```

Sample rows:

```
order_item_id | order_id | product_id | quantity | unit_price | discount
1 | 1 | 28 | 1 | 2584.0 | 0.0
2 | 2 | 42 | 2 | 560.0 | 0.0
3 | 3 | 6 | 1 | 3412.0 | 0.05
```

## returns (126 rows)

Returned order lines and the refund paid.

```
CREATE TABLE returns (
  return_id     INTEGER PRIMARY KEY,
  order_item_id INTEGER NOT NULL REFERENCES order_items(order_item_id),
  return_date   TEXT NOT NULL,
  reason        TEXT NOT NULL,
  refund_amount REAL NOT NULL
)
```

Sample rows:

```
return_id | order_item_id | return_date | reason | refund_amount
1 | 24 | 2023-02-03 | Late delivery | 2500.0
2 | 126 | 2023-06-01 | Changed mind | 2741.0
3 | 127 | 2023-06-10 | Changed mind | 21932.0
```

## web_events (7315 rows)

Website clickstream, 2025-09-01 to 2025-11-30. No session id: you build sessions yourself.

```
CREATE TABLE web_events (
  event_id     INTEGER PRIMARY KEY,
  customer_id  INTEGER REFERENCES customers(customer_id),  -- NULL when not logged in
  anonymous_id TEXT NOT NULL,  -- cookie id, stable per visitor
  event_time   TEXT NOT NULL,  -- 'YYYY-MM-DD HH:MM:SS'
  event_type   TEXT NOT NULL,  -- page_view / product_view / add_to_cart / checkout / purchase
  page         TEXT NOT NULL,
  product_id   INTEGER REFERENCES products(product_id),
  device       TEXT NOT NULL,  -- mobile / desktop / tablet
  utm_source   TEXT            -- NULL = unknown
)
```

Sample rows:

```
event_id | customer_id | anonymous_id | event_time | event_type | page | product_id | device | utm_source
1 | 112 | a31685 | 2025-09-01 07:03:55 | page_view | /search | None | mobile | google
2 | 112 | a31685 | 2025-09-01 07:09:59 | product_view | /product | 14 | mobile | google
3 | None | a89041 | 2025-09-01 08:38:26 | page_view | / | None | mobile | direct
```

## subscriptions (302 rows)

Brightcart Plus membership (free delivery). A customer can cancel and re-subscribe.

```
CREATE TABLE subscriptions (
  subscription_id INTEGER PRIMARY KEY,
  customer_id     INTEGER NOT NULL REFERENCES customers(customer_id),
  plan            TEXT NOT NULL,   -- Basic / Plus / Family
  monthly_fee     REAL NOT NULL,
  start_date      TEXT NOT NULL,
  end_date        TEXT,            -- NULL while active
  status          TEXT NOT NULL    -- Active / Cancelled
)
```

Sample rows:

```
subscription_id | customer_id | plan | monthly_fee | start_date | end_date | status
1 | 1 | Plus | 399.0 | 2025-07-16 | 2025-10-14 | Cancelled
2 | 4 | Basic | 199.0 | 2024-01-28 | 2024-06-26 | Cancelled
3 | 4 | Basic | 199.0 | 2024-08-04 | None | Active
```

## app_logins (6456 rows)

One row per customer per day they opened the mobile app (Oct to Dec 2025). Used for streaks and gaps-and-islands.

```
CREATE TABLE app_logins (
  customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
  login_date  TEXT NOT NULL,
  PRIMARY KEY (customer_id, login_date)
)
```

Sample rows:

```
customer_id | login_date
1 | 2025-10-14
1 | 2025-10-15
1 | 2025-10-21
```

## gl_accounts (10 rows)

Chart of accounts (general ledger).

```
CREATE TABLE gl_accounts (
  account_id   INTEGER PRIMARY KEY,
  account_name TEXT NOT NULL,
  account_type TEXT NOT NULL   -- Revenue / COGS / Expense
)
```

Sample rows:

```
account_id | account_name | account_type
4000 | Product Revenue | Revenue
4100 | Membership Revenue | Revenue
5000 | Cost of Goods Sold | COGS
```

## gl_transactions (3367 rows)

General-ledger postings for 2024 and 2025.

```
CREATE TABLE gl_transactions (
  txn_id      INTEGER PRIMARY KEY,
  txn_date    TEXT NOT NULL,
  account_id  INTEGER NOT NULL REFERENCES gl_accounts(account_id),
  cost_center TEXT NOT NULL,   -- HQ / Retail / Online / Warehouse
  amount      REAL NOT NULL,   -- revenue positive, costs negative (INR)
  description TEXT NOT NULL
)
```

Sample rows:

```
txn_id | txn_date | account_id | cost_center | amount | description
1 | 2024-01-01 | 4000 | HQ | 246442.65 | Product Revenue - HQ
2 | 2024-01-01 | 4100 | Online | 46070.79 | Membership Revenue - Online
3 | 2024-01-01 | 4100 | Online | 35503.16 | Membership Revenue - Online
```

## budgets (960 rows)

Monthly budget per account and cost centre.

```
CREATE TABLE budgets (
  budget_month  TEXT NOT NULL,   -- 'YYYY-MM'
  account_id    INTEGER NOT NULL REFERENCES gl_accounts(account_id),
  cost_center   TEXT NOT NULL,
  budget_amount REAL NOT NULL,   -- positive for every account type
  PRIMARY KEY (budget_month, account_id, cost_center)
)
```

Sample rows:

```
budget_month | account_id | cost_center | budget_amount
2024-01 | 4000 | HQ | 1425000.0
2024-01 | 4000 | Retail | 3325000.0
2024-01 | 4000 | Online | 3800000.0
```

## raw_leads (296 rows)

Messy CRM export for the data-cleaning module. Duplicates included on purpose.

```
CREATE TABLE raw_leads (
  lead_id    INTEGER PRIMARY KEY,
  full_name  TEXT,   -- inconsistent case and stray spaces
  email      TEXT,   -- mixed case, some NULL
  phone      TEXT,   -- many formats, some empty strings
  city       TEXT,   -- spelling variants (Bangalore/Bengaluru, Bombay/Mumbai)
  created_at TEXT,   -- FOUR different date formats, stored as text
  source     TEXT,   -- inconsistent labels
  deal_value TEXT    -- '25000', '₹25,000', '25k', 'N/A', '' or NULL
)
```

Sample rows:

```
lead_id | full_name | email | phone | city | created_at | source | deal_value
1 | Maria Shah | maria.shah@example.com | (+91) 98451 49479 | dubai | 2025-12-20 | Referral | ₹203,000
2 |   Gaurav Wang  | gaurav.wang@example.com | 9536075103 |  Bengaluru | 2025-05-18 | LinkedIn | 355000
3 | sai desai | SAI.DESAI@EXAMPLE.COM | (+91) 96601 07418 | Delhi | 2025-07-24 | None | 14000
```

## Handy facts

- orders by status: [('Delivered', 2628), ('Cancelled', 211), ('Returned', 106), ('Processing', 9), ('Shipped', 3)]
- orders by channel: [('Marketplace', 456), ('Online', 1599), ('Store', 902)]
- revenue by year (delivered+shipped+returned+processing, excl cancelled): [('2023', 2034603.45), ('2024', 5619172.75), ('2025', 9873277.7)]
- product categories: [('Books', 7), ('Electronics', 11), ('Fashion', 9), ('Grocery', 9), ('Home', 10)]
- employees active vs left: [(0, 29), (1, 191)]
- web event types: [('product_view', 2819), ('page_view', 2819), ('add_to_cart', 882), ('checkout', 493), ('purchase', 302)]
- raw_leads created_at examples: [('2025-12-20',), ('2025-05-18',), ('2025-07-24',), ('02-May-2025',), ('2025-12-05',), ('16-Jun-2025',)]
- raw_leads deal_value examples: [('₹203,000',), ('355000',), ('14000',), (None,), ('150k',), ('120000',), ('',), ('252000',)]
