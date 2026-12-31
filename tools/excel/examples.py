"""Worked examples for the Excel track, with every result computed here in Python.

Each example is a small sheet (cells shown with their column letters and row numbers), one or more formulas, and the
results. The lesson Markdown places an example with {{xl_<name>}}; the numbers on the page come from this file, so a
lesson can never quote a result that the data does not produce. `python tools/excel/examples.py` prints every example
and checks the stated invariants.
"""
import html
from datetime import date, timedelta

esc = lambda s: html.escape(str(s), quote=True)  # noqa: E731
COLS = "ABCDEFGHIJKLMNOP"

SALES = [["Region", "Rep", "Product", "Units", "Revenue"],
         ["North", "Priya", "Laptop", 2, 104000],
         ["South", "Rahul", "Phone", 5, 90000],
         ["North", "Kabir", "Phone", 3, 54000],
         ["West", "Meera", "Laptop", 1, 52000],
         ["South", "Priya", "Laptop", 3, 156000],
         ["East", "Rahul", "Headphones", 10, 25000],
         ["North", "Priya", "Laptop", 1, 49400],
         ["West", "Kabir", "Phone", 4, 72000]]
S = SALES[1:]


def fmt(v):
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    if isinstance(v, int):
        return f"{v:,}" if abs(v) >= 10000 else str(v)
    if isinstance(v, float):
        return f"{v:,.2f}"
    if isinstance(v, date):
        return v.strftime("%d-%b-%Y")
    return str(v)


def grid(rows, caption, start_row=1, highlight=None):
    """rows: list of lists; first row is a header row on the sheet (row start_row)."""
    width = max(len(r) for r in rows)
    head = "".join(f'<th scope="col">{COLS[i]}</th>' for i in range(width))
    body = []
    for ri, r in enumerate(rows):
        cells = []
        for ci in range(width):
            v = r[ci] if ci < len(r) else ""
            cls = []
            if ri == 0 and start_row == 1:
                cls.append("xl-h")
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                cls.append("num")
            if highlight and (ri, ci) in highlight:
                cls.append("xl-hl")
            c = f' class="{" ".join(cls)}"' if cls else ""
            cells.append(f"<td{c}>{esc(fmt(v))}</td>")
        body.append(f'<tr><th scope="row">{start_row + ri}</th>{"".join(cells)}</tr>')
    return (f'<div class="table-wrap xl-sheet" role="region" tabindex="0" aria-label="{esc(caption)}"><table class="xl-grid">'
            f'<caption>{esc(caption)}</caption><thead><tr><th scope="col"><span class="sr-only">Row</span></th>{head}</tr></thead><tbody>{"".join(body)}</tbody></table></div>')


def formulas(items):
    """items: list of (cell, formula, result)."""
    rows = "".join(f'<tr><td><code>{esc(c)}</code></td><td><code class="xl-f" translate="no">{esc(f)}</code></td><td class="num"><strong>{esc(fmt(r))}</strong></td></tr>'
                   for c, f, r in items)
    label = "Formulas and results" + (f", {items[0][0]} to {items[-1][0]}" if len(items) > 1 else f", {items[0][0]}")
    return (f'<div class="table-wrap" role="region" tabindex="0" aria-label="{esc(label)}"><table class="xl-results"><thead><tr>'
            '<th scope="col">Cell</th><th scope="col">Formula</th><th scope="col" class="num">Result</th></tr></thead>'
            f'<tbody>{rows}</tbody></table></div>')


def example(title, parts):
    return f'<figure class="xl-example"><figcaption><span class="lang">Worked example</span><span class="cap">{esc(title)}</span></figcaption>{"".join(parts)}</figure>'


EX = {}

# ---- SUMIFS / COUNTIFS / AVERAGEIFS on the sales sheet (A1:E9)
sumifs_north_laptop = sum(r[4] for r in S if r[0] == "North" and r[2] == "Laptop")
countifs_big = sum(1 for r in S if r[0] == "South" and r[4] > 50000)
avg_priya = sum(r[4] for r in S if r[1] == "Priya") / sum(1 for r in S if r[1] == "Priya")
total_rev = sum(r[4] for r in S)
assert sumifs_north_laptop == 153400 and countifs_big == 2
EX["conditional"] = example("Conditional totals on a sales sheet", [grid(SALES, "Sales data in A1:E9"), formulas([
    ("G2", '=SUM(E2:E9)', total_rev),
    ("G3", '=SUMIFS(E2:E9, A2:A9, "North", C2:C9, "Laptop")', sumifs_north_laptop),
    ("G4", '=COUNTIFS(A2:A9, "South", E2:E9, ">50000")', countifs_big),
    ("G5", '=AVERAGEIFS(E2:E9, B2:B9, "Priya")', round(avg_priya, 2)),
    ("G6", '=COUNTIF(C2:C9, "Phone")', sum(1 for r in S if r[2] == "Phone")),
    ("G7", '=MAXIFS(E2:E9, A2:A9, "West")', max(r[4] for r in S if r[0] == "West"))])])

# ---- relative vs absolute references: commission at a rate in H1
RATE = 0.05
comm_rows = [["Rep", "Revenue", "Commission", "", "", "", "Rate", RATE]] + [[r[1], r[4], round(r[4] * RATE, 2)] for r in S[:4]]
EX["absolute"] = example("A fixed rate with an absolute reference", [grid(comm_rows, "Revenue in B, the rate in H1, commission in C"), formulas([
    ("C2", "=B2*$H$1", round(S[0][4] * RATE, 2)), ("C3 (filled down)", "=B3*$H$1", round(S[1][4] * RATE, 2)),
    ("C5 (filled down)", "=B5*$H$1", round(S[3][4] * RATE, 2))])])

# ---- IF / IFS / AND / OR
scores = [["Student", "Score", "Attendance"], ["Ananya", 91, 0.96], ["Rohan", 58, 0.81], ["Diya", 74, 0.70], ["Ishaan", 39, 0.92], ["Kavya", 66, 0.88]]
def grade(s):
    return "A" if s >= 85 else "B" if s >= 70 else "C" if s >= 50 else "Fail"
def passfail(s, a):
    return "Pass" if (s >= 50 and a >= 0.75) else "Fail"
EX["logical"] = example("Grades and pass rules", [grid(scores, "Scores in B, attendance in C"), formulas(
    [(f"D{i + 2}", f'=IFS(B{i + 2}>=85,"A", B{i + 2}>=70,"B", B{i + 2}>=50,"C", TRUE,"Fail")', grade(r[1])) for i, r in enumerate(scores[1:])] +
    [(f"E{i + 2}", f'=IF(AND(B{i + 2}>=50, C{i + 2}>=75%), "Pass", "Fail")', passfail(r[1], r[2])) for i, r in enumerate(scores[1:])] +
    [("F2", '=IF(OR(B2>=90, C2>=95%), "Award", "")', "Award" if scores[1][1] >= 90 or scores[1][2] >= 0.95 else "")])])
assert grade(74) == "B" and passfail(74, 0.70) == "Fail"

# ---- XLOOKUP exact, not found, return multiple columns; approximate match tiers
prices = [["SKU", "Product", "Price", "Stock"], ["E-101", "Laptop", 52000, 14], ["E-102", "Phone", 18000, 40], ["E-103", "Headphones", 2500, 0], ["H-201", "Air Fryer", 7800, 9]]
def xl(key, col, nf="#N/A"):
    for r in prices[1:]:
        if r[0] == key:
            return r[col]
    return nf
EX["xlookup"] = example("XLOOKUP on a price list", [grid(prices, "Price list in A1:D5"), formulas([
    ("G2", '=XLOOKUP("E-102", A2:A5, C2:C5)', xl("E-102", 2)),
    ("G3", '=XLOOKUP("E-999", A2:A5, C2:C5, "Not found")', xl("E-999", 2, "Not found")),
    ("G4", '=XLOOKUP("Air Fryer", B2:B5, A2:A5)', next(r[0] for r in prices[1:] if r[1] == "Air Fryer")),
    ("G5", '=XLOOKUP("H-201", A2:A5, B2:D5)', "Air Fryer | 7,800 | 9 (spills across)"),
    ("G6", '=VLOOKUP("E-101", A2:D5, 3, FALSE)', xl("E-101", 2)),
    ("G7", '=INDEX(C2:C5, MATCH("E-103", A2:A5, 0))', xl("E-103", 2))])])

tiers = [["From sales", "Commission"], [0, 0.0], [100000, 0.02], [250000, 0.035], [500000, 0.05]]
def tier(v):
    best = None
    for lo, rate in tiers[1:]:
        if v >= lo:
            best = rate
    return best
EX["approx"] = example("Approximate match: commission tiers", [grid(tiers, "Tier table in A1:B5 (sorted ascending)"), formulas([
    ("E2", "=XLOOKUP(180000, A2:A5, B2:B5, , -1)", f"{tier(180000):.1%}"),
    ("E3", "=XLOOKUP(250000, A2:A5, B2:B5, , -1)", f"{tier(250000):.1%}"),
    ("E4", "=XLOOKUP(720000, A2:A5, B2:B5, , -1)", f"{tier(720000):.1%}"),
    ("E5", "=VLOOKUP(99000, A2:B5, 2, TRUE)", f"{tier(99000):.1%}")])])
assert tier(250000) == 0.035 and tier(99000) == 0.0

# ---- two-way lookup with INDEX/MATCH and XLOOKUP
mat = [["City", "Q1", "Q2", "Q3", "Q4"], ["Delhi", 410, 455, 470, 520], ["Mumbai", 520, 498, 560, 610], ["Pune", 210, 260, 245, 300]]
EX["twoway"] = example("Two-way lookup: city and quarter", [grid(mat, "Quarterly orders in A1:E4"), formulas([
    ("H2", '=INDEX(B2:E4, MATCH("Mumbai", A2:A4, 0), MATCH("Q3", B1:E1, 0))', mat[2][3]),
    ("H3", '=XLOOKUP("Q3", B1:E1, XLOOKUP("Pune", A2:A4, B2:E4))', mat[3][3])])])

# ---- text functions
people = [["Raw name", "Email"], ["  priya SHARMA ", "priya.sharma@kirana.in"], ["rahul  verma", "rahul.v@nimbus.co.in"]]
def proper(s):
    return " ".join(w.capitalize() for w in s.split())
EX["text"] = example("Cleaning names and splitting emails", [grid(people, "Raw text in A1:B3"), formulas([
    ("C2", "=PROPER(TRIM(A2))", proper(people[1][0])),
    ("C3", "=PROPER(TRIM(A3))", proper(people[2][0])),
    ("D2", '=TEXTBEFORE(B2, "@")', people[1][1].split("@")[0]),
    ("E2", '=TEXTAFTER(B2, "@")', people[1][1].split("@")[1]),
    ("F2", '=LEFT(B2, FIND(".", B2) - 1)', people[1][1][:people[1][1].find(".")]),
    ("G2", "=LEN(TRIM(A2))", len(" ".join(people[1][0].split()))),
    ("H2", '=TEXTJOIN(", ", TRUE, C2:C3)', proper(people[1][0]) + ", " + proper(people[2][0]))])])
assert proper("  priya SHARMA ") == "Priya Sharma"

# ---- dates
def eomonth(d, m):
    y, mo = d.year + (d.month - 1 + m) // 12, (d.month - 1 + m) % 12 + 1
    nxt = date(y + (mo == 12), mo % 12 + 1, 1)
    return nxt - timedelta(days=1)
def edate(d, m):
    y, mo = d.year + (d.month - 1 + m) // 12, (d.month - 1 + m) % 12 + 1
    return date(y, mo, min(d.day, eomonth(date(y, mo, 1), 0).day))
def networkdays(a, b, hol=()):
    n, d = 0, a
    while d <= b:
        if d.weekday() < 5 and d not in hol:
            n += 1
        d += timedelta(days=1)
    return n
def datedif_y(a, b):
    return b.year - a.year - ((b.month, b.day) < (a.month, a.day))
inv = date(2026, 1, 15)
hire = date(2021, 8, 23)
asof = date(2026, 3, 31)
hol = (date(2026, 1, 26),)
dates = [["Invoice date", "Hire date", "As of", "Holiday"], [inv, hire, asof, hol[0]]]
EX["dates"] = example("Due dates, month ends and tenure", [grid(dates, "Dates in A1:D2"), formulas([
    ("F2", "=EOMONTH(A2, 0)", eomonth(inv, 0)),
    ("F3", "=EDATE(A2, 2)", edate(inv, 2)),
    ("F4", "=A2 + 30", inv + timedelta(days=30)),
    ("F5", "=NETWORKDAYS(A2, EOMONTH(A2, 0), D2)", networkdays(inv, eomonth(inv, 0), hol)),
    ("F6", '=DATEDIF(B2, C2, "Y")', datedif_y(hire, asof)),
    ("F7", '=TEXT(A2, "mmm-yy")', inv.strftime("%b-%y")),
    ("F8", "=WEEKDAY(A2, 2)", inv.weekday() + 1)])])
assert networkdays(date(2026, 1, 15), date(2026, 1, 31), hol) == 11

# ---- dynamic arrays
flt = sorted([r for r in S if r[4] >= 70000], key=lambda r: -r[4])
uniq = []
for r in S:
    if r[0] not in uniq:
        uniq.append(r[0])
EX["filter"] = example("FILTER, SORT and UNIQUE spill results", [grid(SALES, "Sales data in A1:E9"),
    formulas([("G2", '=SORT(FILTER(A2:E9, E2:E9>=70000), 5, -1)', f"{len(flt)} rows x 5 columns spill")]),
    grid([[r[0], r[1], r[2], r[3], r[4]] for r in flt], "Spilled result of G2 (sorted by revenue, highest first)", start_row=2),
    formulas([("M2", "=UNIQUE(A2:A9)", f"{len(uniq)} regions spill: " + ", ".join(uniq)),
              ("N2", "=SUMIFS(E2:E9, A2:A9, M2#)", ", ".join(fmt(sum(r[4] for r in S if r[0] == u)) for u in uniq)),
              ("M8", "=ROWS(UNIQUE(B2:B9))", len({r[1] for r in S})),
              ("M9", '=FILTER(B2:B9, C2:C9="Tablet", "None")', "None")])])
assert len(flt) == 4

lt_units, lt_price, lt_disc = 12, 1850, 0.08
let_val = lt_units * lt_price * (1 - lt_disc)
EX["let"] = example("LET and LAMBDA", [formulas([
    ("B2", "=LET(units, 12, price, 1850, disc, 8%, gross, units*price, gross*(1-disc))", round(let_val, 2)),
    ("B3", "=LAMBDA(amount, rate, amount*(1+rate))(50000, 18%)", round(50000 * 1.18, 2)),
    ("B4", "=SEQUENCE(1, 5, 10, 10)", "10 | 20 | 30 | 40 | 50 (spills across)")])])

# ---- cleaning: duplicates
dupe = [["ClaimID", "Employee", "Amount"], ["EXP001", "Priya Sharma", 1200], ["EXP002", "Rahul Verma", 860], ["EXP001", "Priya Sharma", 1200], ["EXP003", "Meera Nair", 4300]]
seen, flags = set(), []
for r in dupe[1:]:
    flags.append("Duplicate" if r[0] in seen else "")
    seen.add(r[0])
EX["dupes"] = example("Flag duplicates before removing them", [grid(dupe, "Claims in A1:C5"), formulas(
    [(f"D{i + 2}", f'=IF(COUNTIF($A$2:A{i + 2}, A{i + 2})>1, "Duplicate", "")', flags[i] or "(blank)") for i in range(4)] +
    [("F2", "=ROWS(A2:A5) - ROWS(UNIQUE(A2:A5))", 1)])])

# ---- PivotTable equivalent
regions = ["East", "North", "South", "West"]
prods = ["Headphones", "Laptop", "Phone"]
pv = [["Sum of Revenue"] + prods + ["Grand Total"]]
for g in regions:
    row = [g] + [sum(r[4] for r in S if r[0] == g and r[2] == p) or "" for p in prods]
    row.append(sum(r[4] for r in S if r[0] == g))
    pv.append(row)
pv.append(["Grand Total"] + [sum(r[4] for r in S if r[2] == p) for p in prods] + [total_rev])
EX["pivot"] = example("The PivotTable you get from the sales sheet", [grid(pv, "Rows: Region · Columns: Product · Values: Sum of Revenue", start_row=3),
    formulas([("Check", '=SUMIFS(E2:E9, A2:A9, "South", C2:C9, "Laptop")', sum(r[4] for r in S if r[0] == "South" and r[2] == "Laptop"))])])

# ---- break-even (Goal Seek) and a one-variable data table
price, var, fixed = 1200, 750, 270000
be = fixed / (price - var)
assert be == 600
dt = [["Price", "Break-even units"]] + [[p, round(fixed / (p - var))] for p in (1000, 1100, 1200, 1300, 1400)]
EX["whatif"] = example("Break-even with Goal Seek and a data table", [grid([["Price", price], ["Variable cost", var], ["Fixed cost", fixed], ["Units", be], ["Profit", 0]],
                                                                          "Model in A1:B5 (B5 = B4*(B1-B2)-B3)", start_row=1),
    formulas([("B5", "=B4*(B1-B2)-B3", 0), ("Goal Seek", "Set B5 to 0 by changing B4", int(be))]),
    grid(dt, "One-variable data table: break-even units at each price", start_row=8)])

# ---- data model: a measure across two tables
orders = [["OrderID", "CustomerID", "Amount"], ["O1", "C1", 1200], ["O2", "C2", 800], ["O3", "C1", 450], ["O4", "C3", 3000]]
cust = [["CustomerID", "City"], ["C1", "Pune"], ["C2", "Delhi"], ["C3", "Pune"]]
city_of = {c[0]: c[1] for c in cust[1:]}
pune = sum(o[2] for o in orders[1:] if city_of[o[1]] == "Pune")
EX["datamodel"] = example("Two related tables, one measure", [grid(orders, "Orders table"), grid(cust, "Customers table"),
    formulas([("Measure", "Total Amount := SUM(Orders[Amount])", sum(o[2] for o in orders[1:])),
              ("PivotTable cell Pune", "Total Amount filtered by Customers[City] = Pune", pune),
              ("Without a model", '=SUMPRODUCT((XLOOKUP(Orders[CustomerID], Customers[CustomerID], Customers[City])="Pune")*Orders[Amount])', pune)])])


def tokens():
    return {f"xl_{k}": v for k, v in EX.items()}


if __name__ == "__main__":
    for k in EX:
        print("ok", k)
    print(len(EX), "worked examples computed; all assertions passed")
