"""Deterministic datasets for the Excel track's portfolio projects (CSV + XLSX), and the answers each project guide quotes.

    python tools/excel/gen_data.py      # writes excel/data/*.csv, excel/data/*.xlsx, tools/excel/answers.json

All people and companies are fictional. Money is in Indian rupees (INR). The financial year runs April to March.
"""
import csv, json, os, random
from collections import defaultdict
from datetime import date, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(os.path.dirname(os.path.dirname(HERE)), "excel")
DATA = os.path.join(ROOT, "data")
os.makedirs(DATA, exist_ok=True)
rnd = random.Random(2026)

FIRST = "Aarav Vivaan Aditya Arjun Sai Reyansh Krishna Ishaan Rohan Kabir Ananya Diya Aadhya Saanvi Myra Ira Kavya Priya Neha Pooja Rahul Vikram Sneha Meera Tanvi Harsh Abhit Nikhil Varun Ritika".split()
LAST = "Sharma Verma Gupta Singh Patel Reddy Nair Iyer Mehta Joshi Das Khan Bose Rao Kulkarni Chopra Malhotra Tomar Yadav Pillai".split()
REGIONS = {"North": ["Delhi", "Jaipur", "Lucknow", "Chandigarh"], "South": ["Bengaluru", "Chennai", "Hyderabad", "Kochi"],
           "East": ["Kolkata", "Bhubaneswar", "Patna", "Guwahati"], "West": ["Mumbai", "Pune", "Ahmedabad", "Indore"]}
PRODUCTS = {"Electronics": [("Laptop", 52000), ("Smartphone", 18000), ("Headphones", 2500), ("Smartwatch", 6500)],
            "Home": [("Mixer Grinder", 4200), ("Air Fryer", 7800), ("Water Purifier", 11500)],
            "Furniture": [("Office Chair", 8900), ("Study Table", 6400), ("Bookshelf", 4800)],
            "Fashion": [("Kurta Set", 1800), ("Sneakers", 3200), ("Backpack", 1500)]}


def money(x):
    return round(x, 2)


def write_csv(name, header, rows):
    with open(os.path.join(DATA, name), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def write_xlsx(name, sheets):
    from openpyxl import Workbook
    from openpyxl.worksheet.table import Table, TableStyleInfo
    wb = Workbook()
    wb.remove(wb.active)
    for title, header, rows, fmts in sheets:
        ws = wb.create_sheet(title)
        ws.append(header)
        for r in rows:
            ws.append(r)
        ws.freeze_panes = "A2"
        last = ws.cell(row=1, column=len(header)).column_letter
        t = Table(displayName="t" + title.replace(" ", ""), ref=f"A1:{last}{len(rows) + 1}")
        t.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
        ws.add_table(t)
        for col, fmt in fmts.items():
            for c in ws[col][1:]:
                c.number_format = fmt
        for i, h in enumerate(header, 1):
            ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = max(11, len(h) + 4)
    wb.save(os.path.join(DATA, name))


answers = {}

# ---------------------------------------------------------------- P1: sales performance (Kirana Kart, FY 2025-26)
reps = {}
for reg in REGIONS:
    reps[reg] = [f"{rnd.choice(FIRST)} {rnd.choice(LAST)}" for _ in range(3)]
start = date(2025, 4, 1)
rows = []
for i in range(1, 1201):
    d = start + timedelta(days=rnd.randrange(365))
    reg = rnd.choices(list(REGIONS), weights=[30, 28, 17, 25])[0]
    city = rnd.choice(REGIONS[reg])
    rep = rnd.choice(reps[reg])
    cat = rnd.choices(list(PRODUCTS), weights=[40, 25, 15, 20])[0]
    prod, price = rnd.choice(PRODUCTS[cat])
    units = rnd.choices([1, 2, 3, 4, 5], weights=[50, 25, 12, 8, 5])[0]
    disc = rnd.choice([0, 0, 0, 0.05, 0.1, 0.15])
    rev = money(units * price * (1 - disc))
    rows.append([f"KK-{i:05d}", d.isoformat(), reg, city, rep, cat, prod, units, price, disc, rev])
rows.sort(key=lambda r: (r[1], r[0]))
hdr = ["OrderID", "OrderDate", "Region", "City", "SalesRep", "Category", "Product", "Units", "UnitPrice", "Discount", "Revenue"]
write_csv("kirana_kart_sales.csv", hdr, rows)
months = [(start.replace(day=1) + timedelta(days=31 * k)).replace(day=1) for k in range(12)]
targets = []
rep_rev = defaultdict(float)
for r in rows:
    rep_rev[r[4]] += r[10]
for reg, rs in REGIONS.items():
    for rep in reps[reg]:
        annual = round(rep_rev[rep] * rnd.uniform(0.9, 1.15) / 12 / 1000) * 1000
        for m in months:
            targets.append([rep, reg, m.strftime("%Y-%m"), annual])
write_csv("kirana_kart_targets.csv", ["SalesRep", "Region", "Month", "Target"], targets)
xl_rows = [[r[0], date.fromisoformat(r[1])] + r[2:] for r in rows]
write_xlsx("kirana_kart_sales.xlsx", [("Sales", hdr, xl_rows, {"B": "dd-mmm-yyyy", "I": "#,##0", "J": "0%", "K": "#,##0.00"}),
                                      ("Targets", ["SalesRep", "Region", "Month", "Target"], targets, {"D": "#,##0"})])
tot = sum(r[10] for r in rows)
by_reg = defaultdict(float)
by_prod = defaultdict(float)
by_month = defaultdict(float)
for r in rows:
    by_reg[r[2]] += r[10]
    by_prod[r[6]] += r[10]
    by_month[r[1][:7]] += r[10]
tgt = defaultdict(float)
for t in targets:
    tgt[t[0]] += t[3]
att = sorted(((rep, rep_rev[rep] / tgt[rep]) for rep in tgt), key=lambda x: -x[1])
answers["p1"] = {"orders": len(rows), "revenue": round(tot, 2), "units": sum(r[7] for r in rows),
                 "aov": round(tot / len(rows), 2),
                 "by_region": sorted(((k, round(v, 2)) for k, v in by_reg.items()), key=lambda x: -x[1]),
                 "top_products": sorted(((k, round(v, 2)) for k, v in by_prod.items()), key=lambda x: -x[1])[:5],
                 "best_month": max(by_month.items(), key=lambda x: x[1]), "worst_month": min(by_month.items(), key=lambda x: x[1]),
                 "attainment_top": [(a, round(b * 100, 1)) for a, b in att[:3]], "attainment_bottom": [(a, round(b * 100, 1)) for a, b in att[-3:]],
                 "reps_over_target": sum(1 for a, b in att if b >= 1), "reps": len(att),
                 "discounted_share": round(100 * sum(1 for r in rows if r[9] > 0) / len(rows), 1)}

# ---------------------------------------------------------------- P2: HR headcount and attrition (Nimbus Tech, FY 2025-26)
DEPTS = {"Engineering": (900000, 2600000), "Sales": (500000, 1600000), "Operations": (380000, 1100000),
         "Finance": (550000, 1800000), "HR": (450000, 1300000), "Marketing": (500000, 1500000)}
emps = []
for i in range(1, 421):
    dept = rnd.choices(list(DEPTS), weights=[35, 20, 18, 9, 7, 11])[0]
    lo, hi = DEPTS[dept]
    hire = date(2016, 1, 1) + timedelta(days=rnd.randrange((date(2026, 3, 1) - date(2016, 1, 1)).days))
    exit_ = ""
    if rnd.random() < 0.24:
        ed = hire + timedelta(days=rnd.randrange(120, 2400))
        if ed <= date(2026, 3, 31):
            exit_ = ed.isoformat()
    sal = round(rnd.uniform(lo, hi) / 1000) * 1000
    emps.append([f"NT{i:04d}", f"{rnd.choice(FIRST)} {rnd.choice(LAST)}", dept, rnd.choice(["Female", "Male"]),
                 rnd.choice([c for cs in REGIONS.values() for c in cs]), hire.isoformat(), exit_, sal, rnd.choices([1, 2, 3, 4, 5], weights=[4, 12, 45, 29, 10])[0]])
for e in emps:  # typical Indian tech attrition: about 1 in 7 of the people on the books leave during the year
    if not e[6] and date.fromisoformat(e[5]) < date(2025, 4, 1) and rnd.random() < 0.14:
        e[6] = (date(2025, 4, 1) + timedelta(days=rnd.randrange(365))).isoformat()
ehdr = ["EmpID", "Name", "Department", "Gender", "City", "HireDate", "ExitDate", "AnnualSalary", "Rating"]
write_csv("nimbus_hr.csv", ehdr, emps)
write_xlsx("nimbus_hr.xlsx", [("Employees", ehdr, [e[:5] + [date.fromisoformat(e[5]), date.fromisoformat(e[6]) if e[6] else None] + e[7:] for e in emps],
                               {"F": "dd-mmm-yyyy", "G": "dd-mmm-yyyy", "H": "#,##0"})])
fy0, fy1 = date(2025, 4, 1), date(2026, 3, 31)
def active_on(e, d):
    return date.fromisoformat(e[5]) <= d and (not e[6] or date.fromisoformat(e[6]) > d)
hc_start = sum(1 for e in emps if active_on(e, fy0 - timedelta(days=1)))
hc_end = sum(1 for e in emps if active_on(e, fy1))
leavers = [e for e in emps if e[6] and fy0 <= date.fromisoformat(e[6]) <= fy1]
avg_hc = (hc_start + hc_end) / 2
by_dept = {}
for dname in DEPTS:
    act = [e for e in emps if e[2] == dname and active_on(e, fy1)]
    lv = [e for e in leavers if e[2] == dname]
    s = defaultdict(int)
    by_dept[dname] = {"headcount": len(act), "leavers": len(lv), "avg_salary": round(sum(e[7] for e in act) / len(act)) if act else 0}
answers["p2"] = {"employees_ever": len(emps), "headcount_start": hc_start, "headcount_end": hc_end, "leavers_fy": len(leavers),
                 "attrition_pct": round(100 * len(leavers) / avg_hc, 1), "by_dept": by_dept,
                 "avg_salary_active": round(sum(e[7] for e in emps if active_on(e, fy1)) / hc_end)}

# ---------------------------------------------------------------- P3: messy expense claims (cleaning project)
CATS = ["Travel", "Meals", "Hotel", "Software", "Office Supplies", "Client Entertainment"]
clean = []
for i in range(1, 281):
    d = date(2025, 4, 1) + timedelta(days=rnd.randrange(270))
    emp = f"{rnd.choice(FIRST)} {rnd.choice(LAST)}"
    cat = rnd.choice(CATS)
    amt = round(rnd.uniform(150, 9000 if cat != "Hotel" else 18000), 2)
    clean.append([f"EXP{i:04d}", d, emp, cat, amt, rnd.choice(["Approved", "Approved", "Approved", "Pending", "Rejected"])])
raw = []
for c in clean:
    cid, d, emp, cat, amt, st = c
    fmt = rnd.choice(["iso", "dmy", "dmy_text", "mdy_slash"])
    ds = {"iso": d.isoformat(), "dmy": d.strftime("%d-%m-%Y"), "dmy_text": d.strftime("%d %b %Y"), "mdy_slash": d.strftime("%d/%m/%Y")}[fmt]
    name = rnd.choice([emp, emp.upper(), emp.lower(), "  " + emp, emp + "  "])
    catv = rnd.choice([cat, cat.lower(), cat.upper(), " " + cat])
    amts = rnd.choice([f"{amt:.2f}", f"₹{amt:,.2f}", f"Rs. {amt:,.2f}", f"{amt:,.2f}"])
    raw.append([cid, ds, name, catv, amts, rnd.choice([st, st.lower()])])
dups = rnd.sample(raw, 14)
raw += [list(r) for r in dups]
rnd.shuffle(raw)
write_csv("expense_claims_raw.csv", ["ClaimID", "ClaimDate", "Employee", "Category", "Amount", "Status"], raw)
write_xlsx("expense_claims_raw.xlsx", [("Claims", ["ClaimID", "ClaimDate", "Employee", "Category", "Amount", "Status"], raw, {})])
appr = [c for c in clean if c[5] == "Approved"]
by_cat = defaultdict(float)
for c in appr:
    by_cat[c[3]] += c[4]
answers["p3"] = {"raw_rows": len(raw), "duplicates": len(raw) - len(clean), "clean_rows": len(clean),
                 "total_claimed": round(sum(c[4] for c in clean), 2), "approved_total": round(sum(c[4] for c in appr), 2), "approved_count": len(appr),
                 "approved_by_category": sorted(((k, round(v, 2)) for k, v in by_cat.items()), key=lambda x: -x[1]),
                 "pending": sum(1 for c in clean if c[5] == "Pending"), "rejected": sum(1 for c in clean if c[5] == "Rejected")}

counts = {}
for f in sorted(os.listdir(DATA)):
    if f.endswith(".csv"):
        counts[f] = sum(1 for _ in open(os.path.join(DATA, f), encoding="utf-8")) - 1
json.dump(counts, open(os.path.join(HERE, "data_counts.json"), "w"), indent=1)
json.dump(answers, open(os.path.join(HERE, "answers.json"), "w"), indent=1, ensure_ascii=False)
print(json.dumps(counts))
