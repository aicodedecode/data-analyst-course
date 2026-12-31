---
title: "Module quiz: Functions and expressions"
---

Twelve questions covering text, numbers, dates, NULL handling, CASE and types. Unless a question names another
database, assume SQLite, the engine this course runs on.

```check
`active` is 39 and `total` is 46, both integers. What does `SELECT active / total * 100` return?
- [x] 0
- [ ] 84.78
- [ ] 85
- [ ] NULL
> `39 / 46` is integer division and gives 0, and `0 * 100` is 0. Write `100.0 * active / total` so the first
> operation is already decimal.
```

```check
Which expression extracts the domain, such as `gmail.com`, from `email`?
- [ ] `SUBSTR(email, INSTR(email, '@'))`
- [x] `SUBSTR(email, INSTR(email, '@') + 1)`
- [ ] `SUBSTR(email, 1, INSTR(email, '@') - 1)`
- [ ] `REPLACE(email, '@', '')`
> `INSTR` gives the position of the `@`; adding 1 starts just after it, and leaving out the length takes the rest.
> Without `+ 1` the result keeps the `@`. The third option returns the part before the `@`.
```

```check
`middle_name` is NULL for most customers. Which expression builds a full name without returning NULL for them?
- [ ] `first_name || ' ' || middle_name || ' ' || last_name`
- [x] `concat_ws(' ', first_name, middle_name, last_name)`
- [ ] `first_name + ' ' + middle_name + ' ' + last_name`
- [ ] `UPPER(first_name || middle_name || last_name)`
> `concat_ws` skips NULL arguments and puts the separator only between the values that exist. `||` returns NULL if
> any piece is NULL, and `+` is SQL Server's concatenation (in SQLite it attempts arithmetic).
```

```check
A colleague filters 2025 orders with `WHERE strftime('%Y', order_date) = 2025` and gets 0 rows. What is the fix?
- [ ] Use `%y` instead of `%Y`
- [x] Compare with the text `'2025'`, or better, use `order_date >= '2025-01-01' AND order_date < '2026-01-01'`
- [ ] Wrap `order_date` in `julianday()`
- [ ] Add `ORDER BY order_date`
> `strftime` returns text, and in SQLite text never equals a number. Quoting fixes the comparison; a range on the raw
> column is even better because it can use an index.
```

```check
What does `julianday('2025-03-10') - julianday('2025-03-01 12:00:00')` return?
- [ ] 9
- [x] 8.5
- [ ] 9.5
- [ ] `+0000-00-09`
> The second value is noon on 1 March, so 8.5 days pass until midnight on 10 March. Strip the time with `date()`
> first if you want whole calendar days.
```

```check
Which expression gives the **last day of the month** of `order_date` in SQLite?
- [ ] `date(order_date, '+1 month', '-1 day')`
- [x] `date(order_date, 'start of month', '+1 month', '-1 day')`
- [ ] `date(order_date, 'end of month')`
- [ ] `strftime('%Y-%m-31', order_date)`
> Go to the first of the month, add a month, step back a day. The first option starts from the order's own day, so
> it lands mid-month. SQLite has no `'end of month'` modifier, and not every month has a 31st.
```

```check
In SQL Server, `DATEDIFF(month, '2025-01-31', '2025-02-01')` returns 1. Why?
- [ ] SQL Server rounds 1 day up to a month
- [x] `DATEDIFF` counts month boundaries crossed, not elapsed time
- [ ] The arguments are in the wrong order
- [ ] SQL Server months are 30 days long
> SQL Server's `DATEDIFF` counts how many unit boundaries lie between the two values. One month boundary (1 February)
> is crossed, so the result is 1 even though only a day passed.
```

```check
`unit_price` is 2500. What does this return?

    CASE WHEN unit_price >= 500   THEN 'Mid-range'
         WHEN unit_price >= 2000  THEN 'Premium'
         WHEN unit_price >= 10000 THEN 'Flagship'
         ELSE 'Budget' END

- [x] `Mid-range`
- [ ] `Premium`
- [ ] `Flagship`
- [ ] `Budget`
> `CASE` returns the first true branch, and `>= 500` is true for 2500. With `>=` thresholds, list them from the
> highest down so the most specific band is tested first.
```

```check
Marketing wants a conversion rate that never fails on a campaign with 0 clicks, in any database. Which expression
should you write?
- [ ] `orders / clicks`
- [ ] `COALESCE(orders / clicks, 0)`
- [x] `1.0 * orders / NULLIF(clicks, 0)`
- [ ] `IFNULL(orders, 0) / clicks`
> `NULLIF(clicks, 0)` turns a zero divisor into NULL, so the result is NULL instead of an error, and `1.0 *` avoids
> integer division. `COALESCE` outside the division is too late: PostgreSQL and SQL Server raise the error before
> `COALESCE` runs.
```

```check
Why is `AVG(COALESCE(performance_rating, 0))` usually the wrong way to average employee ratings?
- [ ] `AVG` cannot take a function as its argument
- [ ] `COALESCE` only works on text
- [x] It counts unrated employees as a rating of 0, pulling the average down
- [ ] It returns NULL whenever any rating is NULL
> NULL means "not rated yet", not zero. `AVG(performance_rating)` already ignores NULLs and gives the average of rated
> employees. Replace NULL with 0 only when missing really means zero.
```

```check
What does `CAST('₹25,000' AS INTEGER)` return in SQLite, and in PostgreSQL?
- [ ] 25000 in both
- [x] 0 in SQLite; an error in PostgreSQL
- [ ] NULL in both
- [ ] 25 in SQLite; 25000 in PostgreSQL
> SQLite's `CAST` never fails: text that does not start with a number becomes 0. PostgreSQL rejects invalid input.
> Clean the text (remove `₹` and commas) before casting, in either database.
```

```check
You move this line from SQLite to SQL Server: `SELECT ROUND(salary / 1000.0) * 1000`. What do you need to change?
- [ ] Nothing, it works the same in SQL Server
- [x] Add the second argument: `ROUND(salary / 1000.0, 0)`, or simply `ROUND(salary, -3)`
- [ ] Replace `ROUND` with `CEILING`
- [ ] Replace `1000.0` with `1000`, because SQL Server has no decimals
> SQL Server's `ROUND` requires the number of places. It also accepts negative places, so `ROUND(salary, -3)` rounds
> to the nearest thousand directly, something SQLite's `ROUND` cannot do (it treats negative places as 0).
```
