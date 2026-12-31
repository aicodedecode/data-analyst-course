---
title: UNION and UNION ALL
minutes: 30
job: Stacking results from similar sources, such as this year's and last year's extracts, customers and employees in one contact list, or several event types in one timeline, is a weekly task, and choosing UNION ALL over UNION is often the difference between a correct count and a silently wrong one.
objectives:
  - Stack the results of two or more queries with UNION and UNION ALL
  - Choose UNION ALL by default and explain when UNION's de-duplication is worth its cost
  - Apply the column-count, column-type, naming and ORDER BY rules of set operations
review: UNION ALL stacks rows as they are; UNION also removes duplicate rows, which costs a sort or hash and can merge rows you meant to keep.
---

The operations team asks for "one list of every city where Brightcart has customers, a store or staff". The answer
lives in three columns of three tables: `customers.city`, `stores.city` and `employees.location`. A join puts
tables side by side; here you need them **on top of each other**. That is what set operations do, starting with
`UNION` and `UNION ALL`.

## Stacking two queries

Write two complete `SELECT` statements and put `UNION ALL` between them. The rows of the second are appended below
the rows of the first.

```sql Store cities and staff locations, stacked
SELECT city FROM stores
UNION ALL
SELECT location FROM employees;
```

That returns 230 rows: 10 store cities followed by 220 employee locations, with plenty of repeats.

`UNION` (without `ALL`) does the same stacking and then removes duplicate rows from the combined result:

```sql Every city where Brightcart is present
SELECT city FROM customers
UNION
SELECT city FROM stores
UNION
SELECT location FROM employees
ORDER BY city;
```

The 830 stacked rows collapse to 17 distinct cities. You can chain as many queries as you like.

| Operator | Keeps duplicates | Typical use |
|---|---|---|
| `UNION ALL` | yes | stacking data, counting, totals, logs |
| `UNION` | no, every output row is unique | building a list of distinct values |

## UNION ALL is the default choice

To remove duplicates, the database must sort or hash the **entire** combined result and compare whole rows. On
millions of rows that is real work and memory. `UNION ALL` just appends. Use `UNION` only when you actually want a
distinct list.

More importantly, de-duplication can change the answer. `UNION` compares entire rows, so two different people
with the same name become one row:

```sql Two ways to build a name list
SELECT 'UNION ALL' AS method, COUNT(*) AS name_rows
FROM (SELECT first_name, last_name FROM customers
      UNION ALL
      SELECT first_name, last_name FROM employees) AS t
UNION ALL
SELECT 'UNION', COUNT(*)
FROM (SELECT first_name, last_name FROM customers
      UNION
      SELECT first_name, last_name FROM employees) AS t;
```

`UNION` returns 688 rows, 132 fewer than the 820 people in the two tables, because Brightcart has many repeated
first-and-last-name pairs. A mailing list built that way silently loses people.

> [!mistake] Using UNION when you mean "stack everything"
> If the rows represent separate events, transactions or people, two identical-looking rows are still two
> things. `UNION` merges them and undercounts. Use `UNION ALL`, and include a key column (an id) when you do want
> to de-duplicate, so only true duplicates collapse.

## The rules every set operation follows

1. **Same number of columns.** Each `SELECT` must return the same number of columns, or the query fails:

```sql error
SELECT city FROM stores
UNION ALL
SELECT location, department_id FROM employees;
```

SQLite reports `SELECTs to the left and right of UNION ALL do not have the same number of result columns`.

2. **Columns match by position, not by name.** The first column of each query goes into the first output
   column, whatever it is called. Swapping two columns in one branch does not raise an error; it puts emails under
   the name heading.

3. **Output names come from the first query.** Aliases in later branches are ignored, so name the columns in the
   first `SELECT`.

4. **Types must be compatible.** SQLite is permissive and happily stacks a number on top of text. Other databases
   are not:

```sql SQLite accepts mixed types (most databases do not)
SELECT store_id AS value FROM stores WHERE store_id = 1
UNION ALL
SELECT store_name FROM stores WHERE store_id = 1;
```

> [!dialect] Type rules in other databases
> **PostgreSQL** rejects it: `UNION types integer and text cannot be matched`. **SQL Server** converts every branch
> to the type with the highest precedence (here `int`) and fails at run time when `'Brightcart Mumbai'` cannot be
> converted. **MySQL** quietly converts to a common type. Make types match yourself with `CAST` so the query behaves
> the same everywhere.

```postgres
SELECT CAST(store_id AS TEXT) AS value FROM stores WHERE store_id = 1
UNION ALL
SELECT store_name FROM stores WHERE store_id = 1;
```

## Labeling where each row came from

Once rows are stacked, you usually need to know their source. Add a constant column to each branch:

```sql Contact list for Kochi, with a person type
SELECT first_name, last_name, email, 'Customer' AS person_type
FROM customers
WHERE city = 'Kochi'
UNION ALL
SELECT first_name, last_name, email, 'Employee'
FROM employees
WHERE location = 'Kochi'
  AND termination_date IS NULL
ORDER BY person_type, last_name, first_name;
```

Each branch has its own `WHERE`; the filters can differ completely. The label column also stops `UNION` from
merging a customer and an employee who share a name, which is one more reason to add it.

## ORDER BY and LIMIT apply to the whole result

A set operation has **one** `ORDER BY`, written at the very end, and it sorts the combined result. It refers to the
output column names (from the first branch) or their positions. The same goes for `LIMIT`.

```sql Sorting the stacked result
SELECT city AS place, 'Store' AS kind FROM stores
UNION ALL
SELECT DISTINCT location, 'Staff' FROM employees
ORDER BY place, kind
LIMIT 10;
```

`DISTINCT` inside a branch is allowed; it de-duplicates that branch only, before stacking.

> [!dialect] Sorting branches and parentheses
> An `ORDER BY` in the middle of a set operation is an error in every major database. PostgreSQL and MySQL let you
> wrap a branch in parentheses to give it its own `ORDER BY ... LIMIT`; SQLite does not accept parentheses around
> branches at all. The way that works in SQLite is to put the branch in a subquery:
> `SELECT * FROM (SELECT ... ORDER BY ... LIMIT 3)`. SQL Server allows `ORDER BY` inside such a subquery only
> together with `TOP` (or `OFFSET ... FETCH`). In SQLite the final `ORDER BY` must also name output
> columns exactly: `ORDER BY upper(place)` fails with `1st ORDER BY term does not match any column in the result set`.

## NULLs count as duplicates

In `WHERE`, `NULL = NULL` is not true. Set operations instead treat two NULLs as the same value, so `UNION` keeps
one row of NULLs, not two. That makes set operations convenient for comparing rows that contain NULLs, which you
will use for reconciliation in this module.

```sql Two NULL rows become one
SELECT NULL AS brand
UNION
SELECT NULL;
```

## Practice

```exercise
title: Every city on the map
ordered: true
Return one column, `city`, listing each distinct city that appears in `customers.city`, `stores.city` or
`employees.location`, sorted alphabetically.
--- hint
Chain three SELECTs with UNION (not UNION ALL), then put a single ORDER BY at the end.
--- solution
SELECT city FROM customers
UNION
SELECT city FROM stores
UNION
SELECT location FROM employees
ORDER BY city;
--- explain
UNION removes duplicates across all three branches. The output column takes its name, `city`, from the first query.
```

```exercise
title: Kochi contact list
ordered: false
Build a contact list of everyone in **Kochi**: customers whose `city` is Kochi and **active** employees
(`termination_date IS NULL`) whose `location` is Kochi. Return four columns: `first_name`, `last_name`, `email` and
`person_type` (the text `Customer` or `Employee`). Keep every person, even if two share a name.
--- hint
Two SELECTs with a constant label in each, joined with UNION ALL so nobody is merged.
--- solution
SELECT first_name, last_name, email, 'Customer' AS person_type
FROM customers
WHERE city = 'Kochi'
UNION ALL
SELECT first_name, last_name, email, 'Employee'
FROM employees
WHERE location = 'Kochi'
  AND termination_date IS NULL;
--- explain
UNION ALL keeps every row. The label tells the reader which table each person came from.
```

```exercise
title: One customer's timeline
ordered: true
Build an activity timeline for customer **4**. Return two columns: `activity_date` and `activity`. Include one row
per order (`activity_date` = the date part of `order_date`, `activity` = `'Order '` followed by the `order_id`, for
example `Order 2318`), one row per subscription start (`start_date`, `'Subscribed: '` followed by the `plan`) and one
row per subscription end where `end_date` is not NULL (`end_date`, `'Cancelled: '` followed by the `plan`). Sort by
`activity_date`, then `activity`.
--- hint
Three SELECTs joined with UNION ALL. Use `date(order_date)` and the `||` operator to build the text. The ORDER BY goes once, at the end.
--- solution
SELECT date(order_date) AS activity_date, 'Order ' || order_id AS activity
FROM orders
WHERE customer_id = 4
UNION ALL
SELECT start_date, 'Subscribed: ' || plan
FROM subscriptions
WHERE customer_id = 4
UNION ALL
SELECT end_date, 'Cancelled: ' || plan
FROM subscriptions
WHERE customer_id = 4
  AND end_date IS NOT NULL
ORDER BY activity_date, activity;
--- explain
Each branch turns a different table into the same two-column shape, so they can be stacked into one event log.
```

## Check your understanding

```check
Query A returns 10 rows and query B returns 8 rows; 3 rows appear in both, and neither query has duplicates of its own. How many rows do `A UNION ALL B` and `A UNION B` return?
- [ ] 18 and 18
- [x] 18 and 15
- [ ] 15 and 18
- [ ] 15 and 12
> UNION ALL keeps all 10 + 8 = 18 rows. UNION removes the 3 duplicates: 18 - 3 = 15.
```

```check
What is the column name of this query's result?

    SELECT city AS place FROM stores
    UNION ALL
    SELECT location AS office FROM employees;

- [x] `place`
- [ ] `office`
- [ ] `city`
- [ ] Two columns, `place` and `office`
> The output columns take their names from the first SELECT. Later aliases are ignored, and rows are stacked into one column.
```

```check
Where may the ORDER BY of a UNION ALL query go in standard SQL?
- [ ] After each SELECT, to sort each branch
- [ ] Only after the first SELECT
- [x] Once, at the end, where it sorts the whole combined result
- [ ] Nowhere; set operations cannot be sorted
> A single ORDER BY at the end sorts the final result. To sort or limit one branch, put that branch in a subquery.
```

## Key takeaways

- `UNION ALL` appends rows; `UNION` also removes duplicate rows across the whole result.
- Prefer `UNION ALL`: it is faster and never merges separate events or people by accident.
- Branches need the same number of columns, matched by position; names come from the first branch; cast types to match.
- One `ORDER BY` at the end sorts everything; set operations treat NULLs as equal.
