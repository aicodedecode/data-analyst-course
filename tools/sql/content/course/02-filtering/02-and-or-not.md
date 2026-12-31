---
title: Combining conditions with AND, OR and NOT
minutes: 30
job: Real requests rarely have one condition ("cancelled or returned orders from the South in 2025"), and a missing pair of parentheses is one of the most common reasons an analyst's number is wrong.
objectives:
  - Combine conditions with AND, OR and NOT and predict which rows they keep
  - Explain operator precedence (NOT, then AND, then OR) and use parentheses to control it
  - Rewrite a negated condition with De Morgan's laws
review: AND binds tighter than OR, so whenever a WHERE clause mixes them, wrap each OR group in parentheses.
---

The returns team asks: "How many orders from the South region were cancelled or returned?" That question has
three conditions: one about region and two about status. `WHERE` takes a single condition, so you need a way to
join several into one. SQL gives you three logical operators: `AND`, `OR` and `NOT`.

## AND: every condition must be true

`AND` keeps a row only when the conditions on **both** sides are true. Each extra `AND` narrows the result.

```sql Corporate customers in Mumbai
SELECT customer_id, first_name, last_name, city, segment
FROM customers
WHERE segment = 'Corporate'
  AND city = 'Mumbai'
LIMIT 10;
```

Every row is both Corporate **and** in Mumbai. A Corporate customer in Pune fails the second condition and is
dropped.

You can chain as many as you need. This finds active Electronics products under ₹5,000:

```sql
SELECT product_name, unit_price, is_active
FROM products
WHERE category = 'Electronics'
  AND unit_price < 5000
  AND is_active = 1
ORDER BY unit_price;
```

## OR: at least one condition must be true

`OR` keeps a row when **either** side is true (or both). Each extra `OR` widens the result.

```sql Orders that were cancelled or returned
SELECT order_id, status, region
FROM orders
WHERE status = 'Cancelled'
   OR status = 'Returned'
LIMIT 10;
```

A common slip is to read the business sentence literally: "cancelled and returned orders" means orders that are
cancelled **or** returned, because no single order can have both statuses. `WHERE status = 'Cancelled' AND
status = 'Returned'` returns zero rows.

## Truth tables

Each condition evaluates to true or false for a row (the third value, unknown, arrives with NULL in
[NULL and three-valued logic](05-null-logic.html)).

| A | B | A AND B | A OR B |
|---|---|---|---|
| true | true | true | true |
| true | false | false | true |
| false | true | false | true |
| false | false | false | false |

`NOT` flips a single condition: `NOT true` is false, `NOT false` is true.

## Precedence: AND is evaluated before OR

When a condition mixes `AND` and `OR`, SQL does not read it left to right. Like multiplication before addition in
arithmetic, the order is:

1. `NOT`
2. `AND`
3. `OR`

So `A AND B OR C` means `(A AND B) OR C`, not `A AND (B OR C)`. Here is the returns team's question written
without parentheses:

```sql Wrong: missing parentheses
SELECT COUNT(*) AS orders
FROM orders
WHERE region = 'South'
  AND status = 'Cancelled'
   OR status = 'Returned';
```

This returns 178. SQL read it as "(South **and** cancelled) **or** returned", so it counts South cancellations
plus every returned order in **every** region. Group the two statuses with parentheses:

```sql Right: the OR is grouped
SELECT COUNT(*) AS orders
FROM orders
WHERE region = 'South'
  AND (status = 'Cancelled' OR status = 'Returned');
```

The answer is 109. Same words, two different numbers, and nothing in the first result looks wrong at a glance.

> [!mistake] Mixing AND and OR without parentheses
> `WHERE region = 'South' AND status = 'Cancelled' OR status = 'Returned'` silently includes returned orders from
> every region. Whenever a `WHERE` clause contains both `AND` and `OR`, put parentheses around each `OR` group,
> even when you believe the default order happens to be what you want. The next reader should not need to know
> the precedence rules to trust your query.

> [!tip] Lay out OR groups on their own lines
> Put each `AND` at the start of a line and keep a parenthesized `OR` group together. A reviewer can then see the
> structure of the filter without reading every word.

## NOT: negate a condition

`NOT` reverses the condition that follows it. These two filters keep the same rows:

```sql Orders not placed online
SELECT order_id, channel
FROM orders
WHERE NOT channel = 'Online'
LIMIT 10;
```

For a single comparison, `channel <> 'Online'` is easier to read. `NOT` earns its place in front of a
parenthesized group, where it negates the whole thing:

```sql Products outside Books and Grocery
SELECT product_name, category
FROM products
WHERE NOT (category = 'Books' OR category = 'Grocery')
ORDER BY category, product_name;
```

## De Morgan's laws

Negating a group flips every `AND` to `OR` (and back) and negates each part:

| This | Means the same as |
|---|---|
| `NOT (A OR B)` | `NOT A AND NOT B` |
| `NOT (A AND B)` | `NOT A OR NOT B` |

So the previous query can also be written as `category <> 'Books' AND category <> 'Grocery'`. The tempting
version `category <> 'Books' OR category <> 'Grocery'` keeps **every** product: a Book is not Grocery, so it
passes the second test.

```sql Same rows as NOT (... OR ...)
SELECT product_name, category
FROM products
WHERE category <> 'Books'
  AND category <> 'Grocery'
ORDER BY category, product_name;
```

> [!note] NOT and missing values
> `NOT (discount_code = 'DIWALI10')` does not return orders that have no discount code at all, because a
> comparison with NULL is neither true nor false. You will see why, and how to fix it, in
> [NULL and three-valued logic](05-null-logic.html).

## Boolean columns and flags

`products.is_active` stores 1 for true and 0 for false. In SQLite and MySQL you can write `WHERE is_active`
as a shortcut, but `is_active = 1` is clearer and works everywhere.

> [!dialect] Flags in other databases
> PostgreSQL has a real `BOOLEAN` type, so `WHERE is_active` and `WHERE NOT is_active` are idiomatic there.
> SQL Server has no boolean column type (flags are usually `BIT`), and its `WHERE` needs a comparison such as
> `is_active = 1`. MySQL accepts `&&` and `||` as logical operators, but both are non-standard and deprecated,
> and `||` means string concatenation in most other databases. Use `AND` and `OR` everywhere.

```postgres
SELECT product_name
FROM products
WHERE is_active AND category = 'Electronics';
```

```tsql
SELECT product_name
FROM products
WHERE is_active = 1 AND category = 'Electronics';
```

## Practice

```exercise
title: Affordable active Home products
ordered: false
Return the `product_name` and `unit_price` of every product in the **Home** category that is still active
(`is_active = 1`) and costs **less than ₹2,000** (2000).
--- hint
You need three conditions, all joined with `AND`.
--- starter
SELECT product_name, unit_price
FROM products
WHERE category = 'Home'
--- solution
SELECT product_name, unit_price
FROM products
WHERE category = 'Home'
  AND is_active = 1
  AND unit_price < 2000;
--- explain
Every condition must hold, so each one is joined with `AND`. Discontinued items and items at ₹2,000 or more drop out.
```

```exercise
title: Cancellations in the North and East, 2025
ordered: false
Return the `order_id`, `region` and `order_date` of every **Cancelled** order from the **North or East** region
placed in **2025**. Remember that `order_date` includes a time of day.
--- hint
Group the two regions in parentheses with `OR`, then add the status and a half-open date range with `AND`:
`order_date >= '2025-01-01' AND order_date < '2026-01-01'`.
--- starter
SELECT order_id, region, order_date
FROM orders
WHERE region = 'North' OR region = 'East'
--- solution
SELECT order_id, region, order_date
FROM orders
WHERE (region = 'North' OR region = 'East')
  AND status = 'Cancelled'
  AND order_date >= '2025-01-01'
  AND order_date <  '2026-01-01';
--- explain
Without the parentheses, `AND` would bind to `region = 'East'` only, and every North order from any year and
any status would be included.
```

```exercise
title: International business customers who joined in 2024
ordered: false
Return the `customer_id`, `first_name`, `country` and `segment` of customers whose segment is **Corporate or
Small Business**, who live **outside India**, and who signed up during **2024** (`signup_date` has no time part).
--- hint
Three groups joined by `AND`: a parenthesized `OR` for the segment, `country <> 'India'`, and a date range.
--- solution
SELECT customer_id, first_name, country, segment
FROM customers
WHERE (segment = 'Corporate' OR segment = 'Small Business')
  AND country <> 'India'
  AND signup_date >= '2024-01-01'
  AND signup_date <  '2025-01-01';
--- explain
Only the segment test needs `OR`, so only it needs parentheses. Writing it without them would let in every
Small Business customer regardless of country or signup year.
```

## Check your understanding

```check
How does SQL read `WHERE a = 1 OR b = 2 AND c = 3`?
- [ ] `(a = 1 OR b = 2) AND c = 3`
- [x] `a = 1 OR (b = 2 AND c = 3)`
- [ ] Left to right, one condition at a time
- [ ] It raises an error until you add parentheses
> `AND` has higher precedence than `OR`, so `b = 2 AND c = 3` is grouped first. SQL accepts the query without
> parentheses, which is exactly why the bug goes unnoticed.
```

```check
You want products that are neither Books nor Grocery. Which filter is **wrong**?
- [ ] `WHERE NOT (category = 'Books' OR category = 'Grocery')`
- [ ] `WHERE category <> 'Books' AND category <> 'Grocery'`
- [x] `WHERE category <> 'Books' OR category <> 'Grocery'`
- [ ] `WHERE NOT category = 'Books' AND NOT category = 'Grocery'`
> Every category differs from at least one of the two values, so the `OR` version keeps all products. By De
> Morgan's laws, `NOT (A OR B)` equals `NOT A AND NOT B`.
```

```check
A stakeholder asks for "orders that are Shipped and Processing". What should you write?
- [ ] `WHERE status = 'Shipped' AND status = 'Processing'`
- [x] `WHERE status = 'Shipped' OR status = 'Processing'`
- [ ] `WHERE NOT status = 'Delivered'`
- [ ] `WHERE status = 'Shipped' AND NOT status = 'Processing'`
> One row has one status, so the `AND` version returns nothing. In business English "X and Y orders" usually
> means the set of both kinds, which is `OR` (or `IN`, next lesson). `NOT status = 'Delivered'` also includes
> Cancelled and Returned orders.
```

## Key takeaways

- `AND` narrows (all conditions true); `OR` widens (any condition true); `NOT` flips a condition.
- Precedence is `NOT`, then `AND`, then `OR`. Parenthesize every `OR` group in a mixed clause.
- `NOT (A OR B)` is `NOT A AND NOT B`; `NOT (A AND B)` is `NOT A OR NOT B`.
- Translate business English carefully: "cancelled and returned orders" is an `OR`.
