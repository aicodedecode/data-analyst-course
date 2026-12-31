"""Generate the course datasets deterministically.

    python tools/gen_data.py

Writes:
  assets/db/course.sqlite   the database every in-browser editor loads (sql.js)
  data/<table>.csv          one CSV per table (for learners using their own SQL tool)
  tools/schema.json         tables, columns, types and row counts (used by build.py)

Everything is seeded, so re-running produces byte-identical data.
Dates are ISO-8601 TEXT ('YYYY-MM-DD' or 'YYYY-MM-DD HH:MM:SS'), money is REAL in Indian rupees (INR).
"""
import csv, datetime as dt, json, os, random, sqlite3

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "sql")
DB = os.path.join(ROOT, "assets", "db", "course.sqlite")
R = random.Random(20261230)
D0 = dt.date(2023, 1, 1)
D1 = dt.date(2025, 12, 31)


def d(x):
    return x.isoformat()


def rand_date(a=D0, b=D1, rng=R):
    return a + dt.timedelta(days=rng.randint(0, (b - a).days))


FIRST = ["Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Sai", "Reyansh", "Ayaan", "Krishna", "Ishaan",
         "Ananya", "Diya", "Aadhya", "Saanvi", "Pari", "Anika", "Navya", "Myra", "Sara", "Ira",
         "Rohan", "Kabir", "Meera", "Priya", "Neha", "Rahul", "Karan", "Pooja", "Sneha", "Vikram",
         "Farah", "Imran", "Zoya", "Joseph", "Maria", "Liam", "Emma", "Noah", "Olivia", "Chen",
         "Wei", "Yuki", "Hana", "Omar", "Leila", "Tanvi", "Harsh", "Nikhil", "Riya", "Gaurav"]
LAST = ["Sharma", "Verma", "Gupta", "Iyer", "Nair", "Reddy", "Patel", "Shah", "Mehta", "Joshi",
        "Kulkarni", "Desai", "Banerjee", "Das", "Mukherjee", "Singh", "Kaur", "Khan", "Ali", "Fernandes",
        "D'Souza", "Pillai", "Menon", "Rao", "Chopra", "Malhotra", "Kapoor", "Bose", "Sen", "Ghosh",
        "Smith", "Brown", "Wilson", "Taylor", "Lee", "Wang", "Tanaka", "Hassan", "Agarwal", "Bhat"]
CITIES = [  # city, state, country, region, weight
    ("Mumbai", "Maharashtra", "India", "West", 14), ("Pune", "Maharashtra", "India", "West", 9),
    ("Ahmedabad", "Gujarat", "India", "West", 6), ("Delhi", "Delhi", "India", "North", 13),
    ("Jaipur", "Rajasthan", "India", "North", 5), ("Lucknow", "Uttar Pradesh", "India", "North", 5),
    ("Chandigarh", "Chandigarh", "India", "North", 3), ("Bengaluru", "Karnataka", "India", "South", 13),
    ("Chennai", "Tamil Nadu", "India", "South", 9), ("Hyderabad", "Telangana", "India", "South", 9),
    ("Kochi", "Kerala", "India", "South", 4), ("Kolkata", "West Bengal", "India", "East", 8),
    ("Bhubaneswar", "Odisha", "India", "East", 3), ("Guwahati", "Assam", "India", "East", 2),
    ("Dubai", None, "UAE", "International", 2), ("Singapore", None, "Singapore", "International", 2),
    ("London", None, "UK", "International", 1)]
CITY_W = [c[4] for c in CITIES]


def pick_city(rng=R):
    return rng.choices(CITIES, CITY_W)[0]


TABLES = {}  # name -> (create_sql, rows, description)


def table(name, ddl, rows, desc):
    TABLES[name] = (ddl, rows, desc)


# ---------------------------------------------------------------- retail ----
CATALOG = {
    "Electronics": {"Phones": ["Nimbus", "Kestrel", "Orbit"], "Audio": ["Sonora", "Kestrel", "Pulse"],
                    "Accessories": ["Orbit", "Pulse", None]},
    "Home": {"Kitchen": ["Tulsi", "Hearth", "Copperline"], "Decor": ["Hearth", "Indigo Loom", None],
             "Furniture": ["Teakwood", "Hearth"]},
    "Fashion": {"Men": ["Indigo Loom", "Urban Khadi"], "Women": ["Indigo Loom", "Urban Khadi", "Saffron"],
                "Footwear": ["Stride", "Urban Khadi"]},
    "Grocery": {"Staples": ["Tulsi", "Annapurna"], "Beverages": ["Chaiwala", "Annapurna"],
                "Snacks": ["Chaiwala", "Crunchery"]},
    "Books": {"Fiction": ["Inkpot"], "Non-fiction": ["Inkpot", "Pagewise"], "Kids": ["Pagewise"]},
}
NOUNS = {
    "Phones": ["Smartphone 5G", "Smartphone Lite", "Smartphone Pro", "Feature Phone"],
    "Audio": ["Wireless Earbuds", "Bluetooth Speaker", "Over-Ear Headphones"],
    "Accessories": ["USB-C Charger", "Power Bank 10000mAh", "Phone Case", "Screen Guard"],
    "Kitchen": ["Pressure Cooker 5L", "Mixer Grinder", "Steel Tiffin Set", "Non-stick Tawa"],
    "Decor": ["Cotton Cushion Cover", "Brass Diya Set", "Wall Clock"],
    "Furniture": ["Study Table", "Bookshelf", "Folding Chair"],
    "Men": ["Linen Shirt", "Cotton Kurta", "Slim Chinos"],
    "Women": ["Block Print Kurti", "Silk Dupatta", "Palazzo Pants"],
    "Footwear": ["Running Shoes", "Leather Sandals", "Canvas Sneakers"],
    "Staples": ["Basmati Rice 5kg", "Toor Dal 1kg", "Cold-pressed Oil 1L"],
    "Beverages": ["Assam Tea 500g", "Filter Coffee 250g", "Green Tea 100 bags"],
    "Snacks": ["Masala Peanuts", "Banana Chips", "Millet Cookies"],
    "Fiction": ["The Monsoon Letters", "City of Lamps"],
    "Non-fiction": ["Data Stories", "Practical Statistics", "Money Basics"],
    "Kids": ["Panchatantra Tales", "Learn to Count"],
}
PRICE = {"Phones": (6000, 45000), "Audio": (900, 9000), "Accessories": (199, 2500), "Kitchen": (350, 4500),
         "Decor": (250, 2500), "Furniture": (1800, 12000), "Men": (600, 2500), "Women": (500, 3500),
         "Footwear": (700, 4500), "Staples": (120, 900), "Beverages": (150, 700), "Snacks": (60, 250),
         "Fiction": (250, 600), "Non-fiction": (300, 900), "Kids": (150, 450)}

products = []
pid = 1
for cat, subs in CATALOG.items():
    for sub, brands in subs.items():
        for noun in NOUNS[sub]:
            brand = R.choice(brands)
            lo, hi = PRICE[sub]
            price = round(R.uniform(lo, hi) / 10) * 10 - 1
            margin = R.uniform(0.18, 0.55)
            cost = round(price * (1 - margin), 2)
            name = f"{brand} {noun}" if brand else noun
            launch = rand_date(dt.date(2021, 1, 1), dt.date(2025, 6, 30))
            active = 0 if R.random() < 0.08 else 1
            products.append((pid, name, cat, sub, brand, float(price), cost, d(launch), active))
            pid += 1
table("products", """CREATE TABLE products (
  product_id   INTEGER PRIMARY KEY,
  product_name TEXT NOT NULL,
  category     TEXT NOT NULL,
  subcategory  TEXT NOT NULL,
  brand        TEXT,            -- NULL for unbranded items
  unit_price   REAL NOT NULL,   -- current list price, INR
  unit_cost    REAL NOT NULL,   -- INR
  launch_date  TEXT NOT NULL,
  is_active    INTEGER NOT NULL -- 1 = still sold, 0 = discontinued
)""", products, "Product catalogue with list price and cost.")

SEGMENTS = ["Consumer", "Consumer", "Consumer", "Small Business", "Corporate"]
customers = []
used_emails = set()
for cid in range(1, 601):
    fn, ln = R.choice(FIRST), R.choice(LAST)
    city, state, country, region, _ = pick_city()
    base = f"{fn}.{ln}".lower().replace("'", "")
    email = f"{base}{cid}@{R.choice(['gmail.com', 'yahoo.in', 'outlook.com', 'rediffmail.com'])}"
    if R.random() < 0.04:
        email = None
    phone = None if R.random() < 0.15 else f"+91 9{R.randint(100000000, 999999999)}" if country == "India" else f"+{R.randint(10, 99)} {R.randint(1000000, 9999999)}"
    signup = rand_date(dt.date(2022, 6, 1), dt.date(2025, 11, 30))
    referred = R.randint(1, cid - 1) if cid > 20 and R.random() < 0.2 else None
    customers.append([cid, fn, ln, email, phone, city, state, country, d(signup), R.choice(SEGMENTS), referred])
table("customers", """CREATE TABLE customers (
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
)""", customers, "Brightcart customers (B2C and B2B).")

# HR first (stores need managers)
DEPTS = [(1, "Executive", 9000000, "Mumbai"), (2, "Sales", 42000000, "Mumbai"), (3, "Operations", 38000000, "Pune"),
         (4, "Marketing", 21000000, "Bengaluru"), (5, "Finance", 16000000, "Mumbai"), (6, "Technology", 55000000, "Bengaluru"),
         (7, "Human Resources", 9500000, "Pune"), (8, "Customer Support", 18000000, "Hyderabad"), (9, "Data & Analytics", 14000000, "Bengaluru")]
TITLES = {1: [("Chief Executive Officer", 9500000)], 2: [("Head of Sales", 4200000), ("Store Manager", 1300000), ("Sales Associate", 420000), ("Key Account Manager", 1500000)],
          3: [("Head of Operations", 3900000), ("Warehouse Lead", 900000), ("Logistics Coordinator", 600000), ("Store Manager", 1300000)],
          4: [("Head of Marketing", 3600000), ("Marketing Manager", 1800000), ("Content Specialist", 750000), ("Performance Marketer", 1100000)],
          5: [("Chief Financial Officer", 6000000), ("Financial Analyst", 1100000), ("Accountant", 700000)],
          6: [("Chief Technology Officer", 7000000), ("Software Engineer", 1800000), ("Senior Software Engineer", 2800000), ("QA Engineer", 1100000)],
          7: [("HR Manager", 1700000), ("HR Executive", 650000), ("Recruiter", 800000)],
          8: [("Support Manager", 1400000), ("Support Agent", 380000)],
          9: [("Head of Data", 4000000), ("Data Analyst", 1000000), ("Senior Data Analyst", 1600000), ("Data Engineer", 1900000)]}
employees = []
eid = 1
heads = {}
employees.append([1, "Meera", "Kulkarni", "meera.kulkarni@brightcart.in", 1, "Chief Executive Officer", None, "2019-04-01", None, 9500000.0, "F", "Mumbai", 5])
heads[1] = 1
eid = 2
for dep in range(2, 10):
    title, sal = TITLES[dep][0]
    fn, ln = R.choice(FIRST), R.choice(LAST)
    hire = rand_date(dt.date(2019, 6, 1), dt.date(2021, 12, 31))
    employees.append([eid, fn, ln, f"{fn}.{ln}.{eid}@brightcart.in".lower().replace("'", ""), dep, title, 1, d(hire), None,
                      float(round(sal * R.uniform(0.9, 1.15), -3)), R.choice("MF"), DEPTS[dep - 1][3], R.randint(3, 5)])
    heads[dep] = eid
    eid += 1
mid_managers = {}
while eid <= 220:
    dep = R.choices(range(2, 10), [30, 26, 14, 8, 28, 6, 22, 12])[0]
    title, sal = R.choice(TITLES[dep][1:])
    fn, ln = R.choice(FIRST), R.choice(LAST)
    hire = rand_date(dt.date(2019, 9, 1), dt.date(2025, 10, 31))
    is_mgr = "Manager" in title or "Lead" in title
    mgr = heads[dep]
    if not is_mgr and mid_managers.get(dep) and R.random() < 0.6:
        mgr = R.choice(mid_managers[dep])
    term = None
    if R.random() < 0.2:
        t = hire + dt.timedelta(days=R.randint(120, 1300))
        if t < dt.date(2025, 12, 15):
            term = d(t)
    city, *_ = pick_city() if dep in (2, 3, 8) else (DEPTS[dep - 1][3],)
    if city in ("Dubai", "Singapore", "London"):
        city = "Mumbai"
    gender = R.choice("MF") if R.random() > 0.02 else None
    salary = float(round(sal * R.uniform(0.82, 1.25), -3))
    if gender == "F" and R.random() < 0.35:
        salary = float(round(salary * 0.93, -3))  # an equity gap the case study surfaces
    rating = R.choices([1, 2, 3, 4, 5], [3, 12, 45, 30, 10])[0]
    if hire > dt.date(2025, 6, 1):
        rating = None  # too new to be rated
    employees.append([eid, fn, ln, f"{fn}.{ln}.{eid}@brightcart.in".lower().replace("'", ""), dep, title, mgr, d(hire), term, salary, gender, city, rating])
    if is_mgr and term is None:
        mid_managers.setdefault(dep, []).append(eid)
    eid += 1
table("departments", """CREATE TABLE departments (
  department_id   INTEGER PRIMARY KEY,
  department_name TEXT NOT NULL UNIQUE,
  annual_budget   REAL NOT NULL,   -- INR
  location        TEXT NOT NULL
)""", DEPTS, "Departments with annual people budget.")
table("employees", """CREATE TABLE employees (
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
)""", employees, "Brightcart staff, past and present.")

salary_history = []
for e in employees:
    hire = dt.date.fromisoformat(e[7])
    end = dt.date.fromisoformat(e[8]) if e[8] else dt.date(2025, 12, 31)
    sal = e[9]
    points = []
    y = hire
    while True:
        points.append(y)
        y = dt.date(y.year + 1, 4, 1)
        if y > end:
            break
    s = sal
    hist = []
    for p in reversed(points):
        hist.append((e[0], d(p), float(round(s, -3))))
        s = s / R.uniform(1.04, 1.12)
    salary_history.extend(sorted(hist, key=lambda r: r[1]))
table("salary_history", """CREATE TABLE salary_history (
  employee_id    INTEGER NOT NULL REFERENCES employees(employee_id),
  effective_date TEXT NOT NULL,
  salary         REAL NOT NULL,
  PRIMARY KEY (employee_id, effective_date)
)""", salary_history, "One row per salary change (hire, then each April revision).")

STORE_CITIES = ["Mumbai", "Pune", "Delhi", "Bengaluru", "Chennai", "Hyderabad", "Kolkata", "Ahmedabad", "Jaipur", "Kochi"]
stores = []
sales_staff = [e for e in employees if e[5] == "Store Manager"]
for i, c in enumerate(STORE_CITIES, start=1):
    region = next(x[3] for x in CITIES if x[0] == c)
    mgr = sales_staff[i - 1][0] if i - 1 < len(sales_staff) else None
    stores.append((i, f"Brightcart {c}", c, region, d(rand_date(dt.date(2018, 1, 1), dt.date(2023, 3, 1))), mgr))
table("stores", """CREATE TABLE stores (
  store_id            INTEGER PRIMARY KEY,
  store_name          TEXT NOT NULL,
  city                TEXT NOT NULL,
  region              TEXT NOT NULL,
  opened_date         TEXT NOT NULL,
  manager_employee_id INTEGER REFERENCES employees(employee_id)
)""", stores, "Physical stores. Online orders have store_id NULL.")

orders, items = [], []
oid, iid = 1, 1
seasonal = {10: 1.6, 11: 1.8, 12: 1.4, 3: 1.1, 8: 1.15}
cust_weights = [R.paretovariate(1.6) for _ in customers]
CODES = ["DIWALI10", "WELCOME5", "FESTIVE15", "SUMMER10"]
day = D0
while day <= D1:
    growth = 1 + (day - D0).days / 1095 * 0.6
    n = int(R.gauss(3.0, 1.1) * growth * seasonal.get(day.month, 1.0) * (1.25 if day.weekday() >= 5 else 1))
    for _ in range(max(0, n)):
        c = R.choices(customers, cust_weights)[0]
        if dt.date.fromisoformat(c[8]) > day:
            continue
        channel = R.choices(["Online", "Store", "Marketplace"], [55, 30, 15])[0]
        store = None
        if channel == "Store":
            near = [s for s in stores if s[2] == c[5]]
            store = (near[0] if near else R.choice(stores))[0]
        status = R.choices(["Delivered", "Shipped", "Cancelled", "Returned", "Processing"], [82, 4, 7, 4, 3])[0]
        if day < dt.date(2025, 12, 10) and status in ("Shipped", "Processing"):
            status = "Delivered"
        ship = None if status in ("Cancelled", "Processing") else d(day + dt.timedelta(days=0 if channel == "Store" else R.randint(1, 6)))
        code = R.choice(CODES) if R.random() < 0.18 else None
        ts = f"{d(day)} {R.randint(8, 22):02d}:{R.randint(0, 59):02d}:{R.randint(0, 59):02d}"
        region = next(x[3] for x in CITIES if x[0] == c[5])
        orders.append((oid, c[0], ts, ship, status, channel, store, region, code))
        for p in R.sample(products, R.choices([1, 2, 3, 4], [50, 30, 14, 6])[0]):
            qty = R.choices([1, 2, 3, 5], [70, 20, 7, 3])[0] if p[2] in ("Grocery", "Books") else R.choices([1, 2], [90, 10])[0]
            price = round(p[5] * (1 + (day.year - 2025) * 0.04), 0)
            disc = 0.0
            if code:
                disc = {"DIWALI10": 0.10, "WELCOME5": 0.05, "FESTIVE15": 0.15, "SUMMER10": 0.10}[code]
            elif R.random() < 0.1:
                disc = R.choice([0.05, 0.1, 0.2])
            items.append((iid, oid, p[0], qty, float(price), disc))
            iid += 1
        oid += 1
    day += dt.timedelta(days=1)
table("orders", """CREATE TABLE orders (
  order_id      INTEGER PRIMARY KEY,
  customer_id   INTEGER NOT NULL REFERENCES customers(customer_id),
  order_date    TEXT NOT NULL,   -- 'YYYY-MM-DD HH:MM:SS', local time
  ship_date     TEXT,            -- NULL when cancelled or still processing
  status        TEXT NOT NULL,   -- Delivered / Shipped / Processing / Cancelled / Returned
  channel       TEXT NOT NULL,   -- Online / Store / Marketplace
  store_id      INTEGER REFERENCES stores(store_id),  -- NULL unless channel = 'Store'
  region        TEXT NOT NULL,   -- customer's region
  discount_code TEXT
)""", orders, "One row per order, 2023-01-01 to 2025-12-31.")
table("order_items", """CREATE TABLE order_items (
  order_item_id INTEGER PRIMARY KEY,
  order_id      INTEGER NOT NULL REFERENCES orders(order_id),
  product_id    INTEGER NOT NULL REFERENCES products(product_id),
  quantity      INTEGER NOT NULL CHECK (quantity > 0),
  unit_price    REAL NOT NULL,    -- price charged per unit before discount, INR
  discount      REAL NOT NULL DEFAULT 0  -- fraction, 0.10 = 10% off
)""", items, "Order lines. Line revenue = quantity * unit_price * (1 - discount).")

returns = []
rid = 1
ret_orders = {o[0] for o in orders if o[4] == "Returned"}
odate = {o[0]: o[2][:10] for o in orders}
REASONS = ["Damaged", "Wrong size", "Not as described", "Changed mind", "Late delivery"]
for it in items:
    if it[1] in ret_orders and (R.random() < 0.7 or it is None):
        rd = dt.date.fromisoformat(odate[it[1]]) + dt.timedelta(days=R.randint(3, 20))
        returns.append((rid, it[0], d(rd), R.choice(REASONS), round(it[3] * it[4] * (1 - it[5]), 2)))
        rid += 1
table("returns", """CREATE TABLE returns (
  return_id     INTEGER PRIMARY KEY,
  order_item_id INTEGER NOT NULL REFERENCES order_items(order_item_id),
  return_date   TEXT NOT NULL,
  reason        TEXT NOT NULL,
  refund_amount REAL NOT NULL
)""", returns, "Returned order lines and the refund paid.")

# ---------------------------------------------------------- web events ------
events = []
evid = 1
SOURCES = ["google", "instagram", "email", "direct", "affiliate", None]
PAGES = ["/", "/search", "/category", "/product", "/cart", "/checkout", "/thank-you"]
day = dt.date(2025, 9, 1)
while day <= dt.date(2025, 11, 30):
    for _ in range(int(R.gauss(26, 6))):
        user = R.choice(customers)[0] if R.random() < 0.7 else None
        anon = f"a{R.randint(10000, 99999)}"
        device = R.choices(["mobile", "desktop", "tablet"], [62, 31, 7])[0]
        src = R.choices(SOURCES, [30, 20, 12, 22, 6, 10])[0]
        t = dt.datetime.combine(day, dt.time(R.randint(7, 23), R.randint(0, 59), R.randint(0, 59)))
        sessions = R.choices([1, 2], [80, 20])[0]
        for s in range(sessions):
            if s:
                t += dt.timedelta(minutes=R.randint(45, 300))
            prod = R.choice(products)[0]
            steps = ["page_view", "product_view"]
            if R.random() < (0.38 if device == "desktop" else 0.30):
                steps.append("add_to_cart")
                if R.random() < 0.55:
                    steps.append("checkout")
                    if R.random() < (0.72 if device == "desktop" else 0.6):
                        steps.append("purchase")
            for k, et in enumerate(steps):
                page = {"page_view": R.choice(PAGES[:3]), "product_view": "/product", "add_to_cart": "/cart",
                        "checkout": "/checkout", "purchase": "/thank-you"}[et]
                events.append((evid, user, anon, t.strftime("%Y-%m-%d %H:%M:%S"), et, page,
                               prod if et != "page_view" else None, device, src))
                evid += 1
                t += dt.timedelta(seconds=R.randint(15, 420))
    day += dt.timedelta(days=1)
events.sort(key=lambda e: e[3])
events = [(i + 1,) + e[1:] for i, e in enumerate(events)]
table("web_events", """CREATE TABLE web_events (
  event_id     INTEGER PRIMARY KEY,
  customer_id  INTEGER REFERENCES customers(customer_id),  -- NULL when not logged in
  anonymous_id TEXT NOT NULL,  -- cookie id, stable per visitor
  event_time   TEXT NOT NULL,  -- 'YYYY-MM-DD HH:MM:SS'
  event_type   TEXT NOT NULL,  -- page_view / product_view / add_to_cart / checkout / purchase
  page         TEXT NOT NULL,
  product_id   INTEGER REFERENCES products(product_id),
  device       TEXT NOT NULL,  -- mobile / desktop / tablet
  utm_source   TEXT            -- NULL = unknown
)""", events, "Website clickstream, 2025-09-01 to 2025-11-30. No session id: you build sessions yourself.")

# --------------------------------------------------------- subscriptions ----
subs = []
sid = 1
PLANS = [("Basic", 199.0), ("Plus", 399.0), ("Family", 699.0)]
for c in customers:
    if R.random() < 0.45:
        start = rand_date(dt.date(2024, 1, 1), dt.date(2025, 11, 30))
        plan, fee = R.choices(PLANS, [55, 33, 12])[0]
        months = int(R.expovariate(1 / 7)) + 1
        end = start + dt.timedelta(days=30 * months)
        status = "Active"
        if end <= dt.date(2025, 12, 31):
            status = "Cancelled"
        else:
            end = None
        subs.append((sid, c[0], plan, fee, d(start), d(end) if end else None, status))
        sid += 1
        if status == "Cancelled" and R.random() < 0.18:  # some come back
            s2 = dt.date.fromisoformat(subs[-1][5]) + dt.timedelta(days=R.randint(20, 120))
            if s2 < dt.date(2025, 12, 1):
                subs.append((sid, c[0], plan, fee, d(s2), None, "Active"))
                sid += 1
table("subscriptions", """CREATE TABLE subscriptions (
  subscription_id INTEGER PRIMARY KEY,
  customer_id     INTEGER NOT NULL REFERENCES customers(customer_id),
  plan            TEXT NOT NULL,   -- Basic / Plus / Family
  monthly_fee     REAL NOT NULL,
  start_date      TEXT NOT NULL,
  end_date        TEXT,            -- NULL while active
  status          TEXT NOT NULL    -- Active / Cancelled
)""", subs, "Brightcart Plus membership (free delivery). A customer can cancel and re-subscribe.")

logins = []
for c in customers[:180]:
    day = rand_date(dt.date(2025, 10, 1), dt.date(2025, 10, 20))
    while day <= dt.date(2025, 12, 31):
        logins.append((c[0], d(day)))
        day += dt.timedelta(days=1 if R.random() < 0.7 else R.randint(2, 9))
table("app_logins", """CREATE TABLE app_logins (
  customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
  login_date  TEXT NOT NULL,
  PRIMARY KEY (customer_id, login_date)
)""", logins, "One row per customer per day they opened the mobile app (Oct to Dec 2025). Used for streaks and gaps-and-islands.")

# --------------------------------------------------------------- finance ----
ACCOUNTS = [(4000, "Product Revenue", "Revenue"), (4100, "Membership Revenue", "Revenue"), (5000, "Cost of Goods Sold", "COGS"),
            (6000, "Salaries", "Expense"), (6100, "Rent", "Expense"), (6200, "Marketing", "Expense"), (6300, "Logistics", "Expense"),
            (6400, "Software & Cloud", "Expense"), (6500, "Travel", "Expense"), (6600, "Utilities", "Expense")]
table("gl_accounts", """CREATE TABLE gl_accounts (
  account_id   INTEGER PRIMARY KEY,
  account_name TEXT NOT NULL,
  account_type TEXT NOT NULL   -- Revenue / COGS / Expense
)""", ACCOUNTS, "Chart of accounts (general ledger).")
COST_CENTERS = ["HQ", "Retail", "Online", "Warehouse"]
gl, budget = [], []
tid = 1
BASE = {4000: 9.5e6, 4100: 4.5e5, 5000: 6.1e6, 6000: 3.0e6, 6100: 8.0e5, 6200: 9.0e5, 6300: 5.5e5, 6400: 3.2e5, 6500: 1.1e5, 6600: 1.4e5}
for y in (2024, 2025):
    for m in range(1, 13):
        season = seasonal.get(m, 1.0)
        for acc, name, typ in ACCOUNTS:
            for cc in COST_CENTERS:
                share = {"HQ": 0.15, "Retail": 0.35, "Online": 0.4, "Warehouse": 0.1}[cc]
                b = BASE[acc] * share * (1.12 if y == 2025 else 1.0) * (season if typ in ("Revenue", "COGS") or acc in (6200, 6300) else 1)
                budget.append((f"{y}-{m:02d}", acc, cc, round(b, -2)))
                actual = b * R.uniform(0.82, 1.16)
                if acc == 6200 and y == 2025 and m in (10, 11):
                    actual *= 1.35  # festive marketing overspend
                nlines = R.randint(2, 5)
                parts = [R.random() for _ in range(nlines)]
                for p in parts:
                    day = R.randint(1, 28)
                    amt = round(actual * p / sum(parts), 2)
                    gl.append((tid, f"{y}-{m:02d}-{day:02d}", acc, cc, amt if typ == "Revenue" else -amt,
                               f"{name} - {cc}"))
                    tid += 1
gl.sort(key=lambda r: (r[1], r[0]))
gl = [(i + 1,) + r[1:] for i, r in enumerate(gl)]
table("gl_transactions", """CREATE TABLE gl_transactions (
  txn_id      INTEGER PRIMARY KEY,
  txn_date    TEXT NOT NULL,
  account_id  INTEGER NOT NULL REFERENCES gl_accounts(account_id),
  cost_center TEXT NOT NULL,   -- HQ / Retail / Online / Warehouse
  amount      REAL NOT NULL,   -- revenue positive, costs negative (INR)
  description TEXT NOT NULL
)""", gl, "General-ledger postings for 2024 and 2025.")
table("budgets", """CREATE TABLE budgets (
  budget_month  TEXT NOT NULL,   -- 'YYYY-MM'
  account_id    INTEGER NOT NULL REFERENCES gl_accounts(account_id),
  cost_center   TEXT NOT NULL,
  budget_amount REAL NOT NULL,   -- positive for every account type
  PRIMARY KEY (budget_month, account_id, cost_center)
)""", budget, "Monthly budget per account and cost centre.")

# -------------------------------------------------------- dirty CRM data ----
leads = []
DATE_FMTS = ["%Y-%m-%d", "%d/%m/%Y", "%d-%b-%Y", "%Y/%m/%d"]
lid = 1
base_people = []
for _ in range(240):
    fn, ln = R.choice(FIRST), R.choice(LAST)
    city = pick_city()[0]
    base_people.append((fn, ln, city))
for fn, ln, city in base_people:
    copies = R.choices([1, 2, 3], [80, 15, 5])[0]
    for k in range(copies):
        name = f"{fn} {ln}"
        if R.random() < 0.25:
            name = name.upper() if R.random() < 0.5 else name.lower()
        if R.random() < 0.2:
            name = "  " + name + " "
        email = f"{fn}.{ln}@example.com".lower().replace("'", "")
        if R.random() < 0.2:
            email = email.upper()
        if R.random() < 0.08:
            email = None
        phone_digits = f"9{R.randint(100000000, 999999999)}"
        phone = R.choice([phone_digits, f"+91 {phone_digits}", f"{phone_digits[:5]}-{phone_digits[5:]}", f"(+91) {phone_digits[:5]} {phone_digits[5:]}"])
        if R.random() < 0.1:
            phone = ""
        cty = R.choice([city, city.upper(), city.lower(), " " + city]) if R.random() < 0.3 else city
        if city == "Bengaluru" and R.random() < 0.4:
            cty = "Bangalore"
        if city == "Mumbai" and R.random() < 0.3:
            cty = "Bombay"
        when = rand_date(dt.date(2025, 1, 1), dt.date(2025, 12, 20))
        created = when.strftime(R.choice(DATE_FMTS))
        src = R.choice(["Website", "website", "Referral", "Trade Show", "LinkedIn", "linkedin ", None])
        val = R.choice([None, "", f"{R.randint(5, 500) * 1000}", f"₹{R.randint(5, 500) * 1000:,}", f"{R.randint(5, 500)}k", "N/A"])
        leads.append((lid, name, email, phone, cty, created, src, val))
        lid += 1
R.shuffle(leads)
leads = [(i + 1,) + l[1:] for i, l in enumerate(leads)]
table("raw_leads", """CREATE TABLE raw_leads (
  lead_id    INTEGER PRIMARY KEY,
  full_name  TEXT,   -- inconsistent case and stray spaces
  email      TEXT,   -- mixed case, some NULL
  phone      TEXT,   -- many formats, some empty strings
  city       TEXT,   -- spelling variants (Bangalore/Bengaluru, Bombay/Mumbai)
  created_at TEXT,   -- FOUR different date formats, stored as text
  source     TEXT,   -- inconsistent labels
  deal_value TEXT    -- '25000', '₹25,000', '25k', 'N/A', '' or NULL
)""", leads, "Messy CRM export for the data-cleaning module. Duplicates included on purpose.")

# ------------------------------------------------------------ write out -----
os.makedirs(os.path.dirname(DB), exist_ok=True)
os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
if os.path.exists(DB):
    os.remove(DB)
con = sqlite3.connect(DB)
con.execute("PRAGMA page_size=4096")
schema = []
for name, (ddl, rows, desc) in TABLES.items():
    con.execute(ddl)
    ncol = len(rows[0])
    con.executemany(f"INSERT INTO {name} VALUES ({','.join('?' * ncol)})", rows)
    cols = [(r[1], r[2], not r[3] == 0, r[5] > 0) for r in con.execute(f"PRAGMA table_info({name})")]
    schema.append({"name": name, "description": desc, "rows": len(rows), "ddl": ddl,
                   "columns": [{"name": c[0], "type": c[1], "notnull": c[2], "pk": c[3]} for c in cols]})
    with open(os.path.join(ROOT, "data", f"{name}.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([c[0] for c in cols])
        w.writerows(rows)
# helpful indexes (lesson on EXPLAIN shows their effect)
for ix in ["CREATE INDEX idx_orders_customer ON orders(customer_id)", "CREATE INDEX idx_order_items_order ON order_items(order_id)",
           "CREATE INDEX idx_order_items_product ON order_items(product_id)", "CREATE INDEX idx_web_events_time ON web_events(event_time)"]:
    con.execute(ix)
con.commit()
con.execute("VACUUM")
con.close()
with open(os.path.join(ROOT, "tools", "schema.json"), "w") as f:
    json.dump(schema, f, indent=1)
os.chmod(DB, 0o444)  # read-only: nothing may write to the shipped database
print(json.dumps({t["name"]: t["rows"] for t in schema}), os.path.getsize(DB) // 1024, "KB")
