---
title: "Module quiz: Data modeling"
---

```check
A flat table repeats each customer's city on every order line. A customer moves, and only some rows are updated. What is this called?
- [ ] An insert anomaly
- [x] An update anomaly
- [ ] A delete anomaly
- [ ] A partial dependency
> When one fact is stored many times, changing it requires changing every copy. Missing one leaves the table contradicting itself. Normalization stores the city once, in the customers table.
```

```check
A table keyed by `(order_id, product_id)` stores `quantity`, `unit_price` and `category`. Which column breaks second normal form?
- [ ] `quantity`, because it is a number
- [ ] `unit_price`, because products already have a price
- [x] `category`, because it depends only on `product_id`, part of the key
- [ ] None of them
> 2NF forbids non-key columns that depend on part of a composite key. Quantity and the charged price depend on the whole line; the category depends on the product alone. The line price is a separate fact from the current list price.
```

```check
Which query tests whether `city` determines `region` in a table?
- [ ] `SELECT city, region FROM t ORDER BY city`
- [x] `SELECT city FROM t GROUP BY city HAVING COUNT(DISTINCT region) > 1`
- [ ] `SELECT COUNT(DISTINCT city) = COUNT(DISTINCT region) FROM t`
- [ ] `SELECT DISTINCT city FROM t WHERE region IS NOT NULL`
> The GROUP BY ... HAVING query lists every city that maps to more than one region. An empty result means the dependency holds. Comparing distinct counts proves nothing, since several cities share a region.
```

```check
Why do most source systems use a surrogate key such as `customer_id` instead of email as the primary key?
- [ ] Email columns cannot be indexed
- [x] Emails can be missing or change, while a surrogate key is always present and never changes
- [ ] Surrogate keys carry business meaning
- [ ] Primary keys must be integers
> A primary key must be unique, non-NULL and stable. Natural keys like email fail at least one of those in practice, so they are kept as ordinary columns, often with a UNIQUE constraint.
```

```check
What does this query return if `(employee_id, effective_date)` is a valid key of `salary_history`?

    SELECT COUNT(*) - (SELECT COUNT(*) FROM
             (SELECT DISTINCT employee_id, effective_date FROM salary_history))
    FROM salary_history;

- [x] 0
- [ ] The number of employees
- [ ] The number of salary changes
- [ ] NULL
> Rows minus distinct key combinations is the number of duplicate rows. For a valid key there are none.
```

```check
You join `orders` to `subscriptions` on `customer_id` and count orders with `COUNT(*)`. The count is higher than the number of orders. Why?
- [ ] Some orders have NULL customer_id
- [x] Customers can hold several subscriptions, so each order repeats once per subscription (fan-out)
- [ ] The join should use `USING` instead of `ON`
- [ ] Subscriptions contain duplicate primary keys
> Joining to the many side of a one-to-many relationship multiplies rows. Use EXISTS for a yes/no question, or aggregate subscriptions to one row per customer before joining.
```

```check
In a star schema, which statement is true?
- [ ] Dimensions hold numeric measures and facts hold descriptive text
- [ ] Fact tables are joined to each other directly on shared keys
- [x] The fact table holds measures and foreign keys; dimensions hold descriptive attributes and join to the fact one-to-many
- [ ] Every dimension must be normalized into several tables
> Facts are measured, dimensions describe. Facts are combined only through shared dimensions, and normalizing dimensions further turns a star into a snowflake.
```

```check
Why is a "No store" row with key 0 added to `dim_store` for online orders?
- [x] So fact rows never have NULL foreign keys, and inner joins to the dimension keep online sales
- [ ] Because the store dimension must have at least 11 rows
- [ ] To make store keys start at zero
- [ ] Because online orders belong to store 0 in the source system
> A NULL foreign key fails an inner join and the sale disappears from any report that uses the dimension. An explicit "unknown" or "not applicable" member keeps it visible under a clear label.
```

```check
What does Microsoft's guidance recommend as the model shape for Power BI, and why?
- [ ] One flat table, because it avoids relationships
- [ ] A fully normalized 3NF model, because it avoids redundancy
- [x] A star schema, because one-to-many filters from dimensions to facts keep DAX simple and the engine efficient
- [ ] A snowflake, because it uses the least memory
> Stars give each dimension a single filter path to the fact, which makes measures behave predictably and compress well. Flat tables and normalized models both make reports slower and DAX harder.
```

```check
`budgets` has one row per month, account and cost center. `gl_transactions` has one row per posting. What is the safe way to compare them?
- [ ] Join on month, account and cost center, then SUM both amount columns
- [x] Aggregate `gl_transactions` to month, account and cost center first, then join to `budgets`
- [ ] UNION the two tables and SUM the amounts
- [ ] Join on account only
> Joining at mixed grains repeats each budget row once per posting and overstates the budget. Bringing the finer table to the coarser grain first makes the join one-to-one.
```

```check
A dashboard sums "active members at the start of each month" over a year and shows 1,165. Brightcart never had more than about 110 members at once. What went wrong?
- [ ] Cancelled subscriptions were included
- [x] Active members is semi-additive: it can be summed across plans within a month, but not across months
- [ ] The snapshot should have used end dates instead of start dates
- [ ] Nothing; 1,165 is the yearly membership
> Snapshot measures describe a state at a moment. Across time, report the average or the closing value instead.
```

```check
In a Type 2 dimension with half-open ranges, an employee has versions valid from 2024-04-01 to 2025-04-01 (salary 30 lakh) and from 2025-04-01 to 9999-12-31 (salary 33 lakh). Which salary does a point-in-time query for 2025-04-01 return?
- [ ] 30 lakh
- [x] 33 lakh
- [ ] Both rows
- [ ] Neither row
> With `valid_from <= D AND D < valid_to`, the first version ends just before 1 April 2025 and the second starts on it. Mixing conventions breaks the boundary: `BETWEEN` on half-open ranges returns both rows on the change day, and half-open logic on inclusive ranges returns neither row on the day before it.
```
