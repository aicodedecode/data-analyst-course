---
title: CASE expressions
minutes: 35
job: Analysts use CASE every day to bucket numbers into bands, relabel codes for a stakeholder, flag rows and impose a business sort order that alphabetical sorting cannot give.
objectives:
  - Write searched and simple CASE expressions with WHEN, THEN, ELSE and END
  - Order WHEN branches correctly, knowing that the first true branch wins
  - Handle NULL inside CASE and use CASE for custom sort orders
review: CASE returns the THEN of the first WHEN that is true and NULL if none is true and there is no ELSE; order the WHEN branches from most specific to least.
---

The merchandising team wants every product tagged as Budget, Mid-range, Premium or Flagship by price, and they
want reports sorted North, West, South, East rather than alphabetically. Neither label nor sort order exists in
the data. `CASE` lets you write if-then-else logic inside a query and return a new value for each row.

## Searched CASE

The general form tests a list of conditions:

```text
CASE
  WHEN condition_1 THEN result_1
  WHEN condition_2 THEN result_2
  ...
  ELSE fallback_result
END
```

The database checks the `WHEN` conditions from top to bottom and returns the `THEN` of the **first** one that is
true. Price bands:

```sql Price bands
SELECT product_name,
       unit_price,
       CASE
         WHEN unit_price < 500   THEN 'Budget'
         WHEN unit_price < 2000  THEN 'Mid-range'
         WHEN unit_price < 10000 THEN 'Premium'
         ELSE 'Flagship'
       END AS price_band
FROM products
ORDER BY unit_price;
```

A product priced at 1,209 fails the first test and passes the second, so it is Mid-range; the later branches are
never checked. That is why the second branch can say `< 2000` without also writing `>= 500`: anything under 500
has already been claimed.

A `CASE` expression is a value like any other: you can alias it, put it in `WHERE` or `ORDER BY`, wrap it in a
function or compare it.

## The order of WHEN branches matters

Because the first true branch wins, put the narrowest conditions first. Here are the same bands written from the
bottom up with `>=`, in the wrong order:

```sql Wrong: the broad condition comes first
SELECT product_name,
       unit_price,
       CASE
         WHEN unit_price >= 500   THEN 'Mid-range'
         WHEN unit_price >= 2000  THEN 'Premium'
         WHEN unit_price >= 10000 THEN 'Flagship'
         ELSE 'Budget'
       END AS price_band
FROM products
ORDER BY unit_price DESC
LIMIT 8;
```

The ₹27,209 Nimbus Smartphone Pro comes out as Mid-range, because `>= 500` is true for it and is tested first.
With `>=`, list the thresholds from highest to lowest; with `<`, from lowest to highest.

> [!mistake] Overlapping WHEN branches in the wrong order
> `CASE` never looks for the best match, only the first. If a row could satisfy two branches, the earlier one
> wins. Order thresholds so each branch only sees the rows the previous ones rejected, then test the boundary
> values (499, 500, 1999, 2000) to be sure.

## ELSE, and what happens without it

If no `WHEN` is true and there is no `ELSE`, the result is NULL:

```sql No ELSE means NULL
SELECT product_name,
       unit_price,
       CASE
         WHEN unit_price >= 10000 THEN 'Flagship'
       END AS flag
FROM products
ORDER BY unit_price DESC
LIMIT 6;
```

The four flagship phones get a label; everything else is NULL. Sometimes that is what you want (a flag column),
but usually you should write an explicit `ELSE` so no row ends up unlabeled by accident. A common habit is
`ELSE 'Other'` or `ELSE 'Check'`, which makes unexpected values visible instead of silently blank.

## Simple CASE

When every branch compares the **same** expression with `=`, the shorter simple form reads better:

```sql Simple CASE: relabel status codes
SELECT order_id,
       status,
       CASE status
         WHEN 'Delivered'  THEN 'Completed'
         WHEN 'Shipped'    THEN 'In progress'
         WHEN 'Processing' THEN 'In progress'
         WHEN 'Returned'   THEN 'Returned'
         ELSE 'Lost sale'
       END AS status_group
FROM orders
LIMIT 10;
```

`CASE status WHEN 'Shipped' THEN ...` means `CASE WHEN status = 'Shipped' THEN ...`. Simple CASE only tests
equality; for ranges, `LIKE` or `IS NULL`, use the searched form.

Simple CASE is also how you turn codes into readable names, such as the weekday number from
[Dates and times](03-date-functions.html):

```sql Weekday names
SELECT order_id,
       order_date,
       CASE strftime('%w', order_date)
         WHEN '0' THEN 'Sun' WHEN '1' THEN 'Mon' WHEN '2' THEN 'Tue'
         WHEN '3' THEN 'Wed' WHEN '4' THEN 'Thu' WHEN '5' THEN 'Fri'
         WHEN '6' THEN 'Sat'
       END AS weekday
FROM orders
LIMIT 10;
```

## CASE and NULL

Simple CASE compares with `=`, and `= NULL` is never true (see
[NULL and three-valued logic](../02-filtering/05-null-logic.html)). So this branch never fires:

```sql Wrong: WHEN NULL never matches
SELECT employee_id,
       gender,
       CASE gender
         WHEN 'F'  THEN 'Female'
         WHEN 'M'  THEN 'Male'
         WHEN NULL THEN 'Not disclosed'
       END AS gender_label
FROM employees
WHERE gender IS NULL;
```

Every row shows NULL instead of `Not disclosed`. Use the searched form with `IS NULL`, or catch it with `ELSE`:

```sql Right: test NULL with IS NULL
SELECT employee_id,
       gender,
       CASE
         WHEN gender IS NULL THEN 'Not disclosed'
         WHEN gender = 'F'   THEN 'Female'
         WHEN gender = 'M'   THEN 'Male'
         ELSE 'Check'
       END AS gender_label
FROM employees
WHERE employee_id <= 10 OR gender IS NULL
ORDER BY employee_id;
```

## Custom sort orders

`ORDER BY region` sorts the stores alphabetically (East, North, South, West). To impose a business order, sort
by a `CASE` that maps each value to a number:

```sql Stores in the order the regional teams use
SELECT store_id, store_name, region
FROM stores
ORDER BY CASE region
           WHEN 'North' THEN 1
           WHEN 'West'  THEN 2
           WHEN 'South' THEN 3
           WHEN 'East'  THEN 4
           ELSE 5
         END,
         store_name;
```

The `CASE` does not need to appear in the `SELECT` list. `store_name` breaks ties inside each region.

> [!tip] CASE inside aggregates
> `CASE` becomes even more useful inside `SUM` and `COUNT`, for example counting cancelled and delivered orders
> side by side in one row. That technique has its own lesson:
> [Conditional aggregation](../04-aggregation/04-conditional-aggregation.html).

## Shortcuts: iif() and IF()

For a single condition with two outcomes, several databases have a shortcut. They are all equivalent to
`CASE WHEN condition THEN a ELSE b END`:

```sql iif() in SQLite
SELECT order_id,
       order_date,
       iif(strftime('%w', order_date) IN ('0', '6'), 'Weekend', 'Weekday') AS day_type
FROM orders
LIMIT 10;
```

> [!dialect] CASE is portable, the shortcuts are not
> `CASE` works identically in every database. SQL Server has `IIF(condition, a, b)` (2012 and later) and SQLite has
> `iif()` (3.32 and later). MySQL uses `IF(condition, a, b)`. PostgreSQL has no shortcut, so use `CASE`. SQL Server
> also has `CHOOSE(index, a, b, c)` for mapping 1, 2, 3 to values. Keep the branch results the same type (all
> text or all numbers): PostgreSQL and SQL Server raise an error or convert unexpectedly when branches mix types.

```mysql
SELECT order_id,
       IF(DAYOFWEEK(order_date) IN (1, 7), 'Weekend', 'Weekday') AS day_type
FROM orders;
```

```tsql
SELECT order_id,
       IIF(DATEPART(weekday, order_date) IN (1, 7), 'Weekend', 'Weekday') AS day_type  -- assumes DATEFIRST 7
FROM orders;
```

## Practice

```exercise
title: Price bands for the catalogue
ordered: false
Return `product_name`, `unit_price` and `price_band` for every product, where the band is **Budget** below 500,
**Mid-range** from 500 up to but not including 2000, **Premium** from 2000 up to but not including 10000, and
**Flagship** at 10000 or more.
--- hint
Searched `CASE` with `<` thresholds from lowest to highest, and `ELSE 'Flagship'`.
--- starter
SELECT product_name, unit_price,
       CASE
         WHEN unit_price >= 500 THEN 'Mid-range'
         WHEN unit_price >= 2000 THEN 'Premium'
         WHEN unit_price >= 10000 THEN 'Flagship'
         ELSE 'Budget'
       END AS price_band
FROM products
--- solution
SELECT product_name,
       unit_price,
       CASE
         WHEN unit_price < 500   THEN 'Budget'
         WHEN unit_price < 2000  THEN 'Mid-range'
         WHEN unit_price < 10000 THEN 'Premium'
         ELSE 'Flagship'
       END AS price_band
FROM products;
--- explain
The starter's first branch catches every product at 500 or more, so Premium and Flagship never appear. Ordering
the branches from the lowest threshold up (or flipping to `>=` from the highest down) fixes it.
```

```exercise
title: Performance labels in Technology
ordered: false
For every employee in department **6** (Technology), return `employee_id`, `performance_rating` and
`rating_label`: **Exceeds** for ratings 4 or 5, **Meets** for 3, **Below** for 1 or 2, and **Not rated** when the
rating is NULL.
--- hint
Use the searched form so you can write `performance_rating IS NULL`. `IN (4, 5)` keeps the branches short.
--- starter
SELECT employee_id, performance_rating,
       CASE performance_rating
         WHEN 5 THEN 'Exceeds' WHEN 4 THEN 'Exceeds'
         WHEN 3 THEN 'Meets'
         WHEN NULL THEN 'Not rated'
         ELSE 'Below'
       END AS rating_label
FROM employees
WHERE department_id = 6
--- solution
SELECT employee_id,
       performance_rating,
       CASE
         WHEN performance_rating IS NULL     THEN 'Not rated'
         WHEN performance_rating IN (4, 5)   THEN 'Exceeds'
         WHEN performance_rating = 3         THEN 'Meets'
         ELSE 'Below'
       END AS rating_label
FROM employees
WHERE department_id = 6;
--- explain
In the starter, `WHEN NULL` never matches, so unrated employees fall through to `ELSE` and are wrongly labeled
Below. Testing `IS NULL` first gives them their own label.
```

```exercise
title: Stores in regional order
ordered: true
Return `store_id`, `store_name` and `region` for every store, sorted by region in the order **North, West,
South, East**, and by `store_name` (A to Z) within each region.
--- hint
`ORDER BY CASE region WHEN 'North' THEN 1 ... END, store_name`.
--- starter
SELECT store_id, store_name, region
FROM stores
ORDER BY region, store_name
--- solution
SELECT store_id, store_name, region
FROM stores
ORDER BY CASE region
           WHEN 'North' THEN 1
           WHEN 'West'  THEN 2
           WHEN 'South' THEN 3
           WHEN 'East'  THEN 4
           ELSE 5
         END,
         store_name;
--- explain
The `CASE` maps each region to its position in the business order. Store names are unique, so the order is fully
determined.
```

## Check your understanding

```check
`unit_price` is 2500. What does this return?

    CASE WHEN unit_price > 1000 THEN 'A'
         WHEN unit_price > 2000 THEN 'B'
         ELSE 'C' END

- [x] `A`
- [ ] `B`
- [ ] `C`
- [ ] `A` and `B`
> `CASE` returns the result of the first true branch. 2500 is greater than 1000, so it returns `A` and never checks
> the second branch, even though it is also true and more specific.
```

```check
`gender` is NULL. What does `CASE gender WHEN NULL THEN 'Unknown' ELSE 'Known' END` return?
- [ ] `Unknown`
- [x] `Known`
- [ ] NULL
- [ ] An error
> Simple CASE tests `gender = NULL`, which is never true, so the row falls through to `ELSE`. Write
> `CASE WHEN gender IS NULL THEN 'Unknown' ELSE 'Known' END`.
```

```check
A `CASE` has three `WHEN` branches and no `ELSE`. A row matches none of them. What is the result for that row?
- [ ] An empty string
- [ ] The row is removed from the result
- [x] NULL
- [ ] The value of the last THEN
> Without `ELSE`, an unmatched `CASE` returns NULL. The row stays in the result; `CASE` never filters rows.
```

## Key takeaways

- Searched `CASE WHEN condition THEN ...` handles ranges, patterns and NULL; simple `CASE x WHEN value` only tests equality.
- The first true `WHEN` wins: order thresholds so each branch sees only the rows earlier branches rejected.
- No `ELSE` means NULL; an explicit `ELSE` makes unexpected values visible.
- `WHEN NULL` never matches in simple CASE; use `WHEN x IS NULL`.
- `ORDER BY CASE ... END` imposes a business sort order.
