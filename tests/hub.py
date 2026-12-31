"""Hub checks: learning path, cross-track progress, merged search, glossary filter, full certificate, shared theme.

    python tests/hub.py [BASE_URL]     # default http://127.0.0.1:8765/data-analyst-course/
"""
import json, os, re, sys
from playwright.sync_api import sync_playwright

BASE = next((a for a in sys.argv[1:] if a.startswith("http")), "http://127.0.0.1:8765/data-analyst-course/")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
fails, passes = [], [0]


def check(name, ok, detail=""):
    if ok:
        passes[0] += 1
    else:
        fails.append(f"{name}: {detail}")
        print("FAIL", name, detail)


def hub_data():
    s = open(os.path.join(ROOT, "assets/js/hub-data.js")).read()
    return json.loads(re.search(r"window\.HUB = (.*);", s).group(1))


H = hub_data()
full_sql = {"done": {l: 1 for l in H["sql"]["lessons"]}, "quiz": {q: {"best": 90, "last": 90, "t": "2026-12-31"} for q in H["sql"]["quizzes"]},
            "exam": {"best": 88, "last": 88, "t": "2026-12-31"}, "ex": {}, "chk": {}, "review": {}, "days": {}}
full_xl = {"done": {l: 1 for m in H["excel"]["modules"] for l in m["lessons"]}, "quiz": {m["id"]: 90 for m in H["excel"]["modules"]},
           "exam": {"best": 86, "attempts": []}, "last": None, "name": ""}
full_pbi = {"done": {l: 1 for m in H["powerbi"]["modules"] for l in m["lessons"]}, "quiz": {m["id"]: 85 for m in H["powerbi"]["modules"]},
            "exam": {"best": 80, "attempts": []}, "last": None, "name": ""}

with sync_playwright() as p:
    b = p.chromium.launch()
    for w in (390, 1440):
        ctx = b.new_context(viewport={"width": w, "height": 900})
        page = ctx.new_page()
        errors = []
        page.on("console", lambda m: errors.append(m.text) if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(BASE, wait_until="networkidle")
        steps = page.locator(".path-step")
        check(f"[{w}] four steps on the path", steps.count() == 4, steps.count())
        soon = page.locator(".path-step.is-soon")
        check(f"[{w}] only Career marked coming soon, without links", soon.count() == 1 and soon.locator("a").count() == 0
              and "Career" in soon.nth(0).inner_text())
        check(f"[{w}] Excel step links to the Excel track", steps.nth(0).locator("a").get_attribute("href") == "excel/index.html")
        check(f"[{w}] path order Excel, SQL, Power BI, Career",
              [re.sub(r"\s+", " ", steps.nth(i).locator(".ps-t").inner_text()).split(":")[0] for i in range(4)] ==
              ["Excel for Data Analysts", "SQL for Data Analysts", "Power BI Data Analyst", "Career"])
        check(f"[{w}] fresh progress reads 0", page.locator('[data-kpi="sql-lessons"]').inner_text().startswith("0 /"))
        check(f"[{w}] credit in footer", "Harsh Vardhan Singh (Paytm) and Abhit Tomar" in page.locator("footer").inner_text().replace("\n", " "))
        check(f"[{w}] no horizontal overflow on home", page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"))
        check(f"[{w}] no console errors on home", not errors, errors)
        ctx.close()

    ctx = b.new_context(viewport={"width": 1280, "height": 900})
    page = ctx.new_page()
    errors = []
    page.on("console", lambda m: errors.append(m.text) if m.type in ("error", "warning") else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    # partial progress
    page.goto(BASE, wait_until="networkidle")
    sql_ids = H["sql"]["lessons"][:5]
    pbi_ids = H["powerbi"]["modules"][0]["lessons"][:3]
    page.evaluate("([a, b]) => { localStorage.setItem('sqlc-progress-v1', JSON.stringify({done: Object.fromEntries(a.map(i => [i, 1])), exam: {best: 64}}));"
                  " localStorage.setItem('pbi-course-v1', JSON.stringify({done: Object.fromEntries(b.map(i => [i, 1])), quiz: {}, exam: {best: 72, attempts: []}})); }", [sql_ids, pbi_ids])
    page.reload(wait_until="networkidle")
    check("SQL lessons count", page.locator('[data-kpi="sql-lessons"]').inner_text() == f"5 / {len(H['sql']['lessons'])}", page.locator('[data-kpi="sql-lessons"]').inner_text())
    n_pbi = sum(len(m["lessons"]) for m in H["powerbi"]["modules"])
    check("Power BI lessons count", page.locator('[data-kpi="pbi-lessons"]').inner_text() == f"3 / {n_pbi}")
    check("exam scores shown", page.locator('[data-kpi="sql-exam"]').inner_text() == "Best 64%" and page.locator('[data-kpi="pbi-exam"]').inner_text() == "Best 72%")
    n_xl = sum(len(m["lessons"]) for m in H["excel"]["modules"])
    total = len(H["sql"]["lessons"]) + n_pbi + n_xl
    check("overall percent", page.locator('[data-kpi="overall"]').inner_text() == f"{round(800 / total)}%", page.locator('[data-kpi="overall"]').inner_text())
    check("Excel lessons count", page.locator('[data-kpi="xl-lessons"]').inner_text() == f"0 / {n_xl}")
    # SQL track page reads the same progress (shared storage key)
    page.goto(BASE + "sql/course/index.html", wait_until="networkidle")
    check("SQL track sees the same progress", page.locator("#overall").inner_text().strip() != "")

    # certificate locked, then unlocked
    page.goto(BASE + "certificate/index.html", wait_until="networkidle")
    check("certificate locked with partial progress", page.locator("#hub-cert-form").is_hidden() and page.locator("#hub-cert-list li.ok").count() == 0)
    page.evaluate("([a, b]) => { localStorage.setItem('sqlc-progress-v1', JSON.stringify(a)); localStorage.setItem('pbi-course-v1', JSON.stringify(b)); }", [full_sql, full_pbi])
    page.reload(wait_until="networkidle")
    check("certificate still locked without Excel", page.locator("#hub-cert-form").is_hidden() and page.locator("#hub-cert-list li.ok").count() == 2)
    page.evaluate("(x) => localStorage.setItem('xl-course-v1', JSON.stringify(x))", full_xl)
    page.reload(wait_until="networkidle")
    check("certificate unlocked with all three tracks done", page.locator("#hub-cert-form").is_visible() and page.locator("#hub-cert-list li.ok").count() == 3)
    page.fill("#hub-cert-name", "Priya Sharma")
    page.click("#hub-cert-make")
    page.wait_for_selector("#hub-cert-out:not([hidden])")
    href = page.get_attribute("#hub-cert-dl", "href") or ""
    check("certificate PNG generated", href.startswith("data:image/png") and len(href) > 20000, len(href))

    # search across tracks
    page.goto(BASE + "search.html?q=CALCULATE", wait_until="networkidle")
    links = page.locator("#results a")
    hrefs = [links.nth(i).get_attribute("href") for i in range(links.count())]
    check("search finds Power BI results", any(h.startswith("powerbi/") for h in hrefs), hrefs[:5])
    page.fill("#q", "XLOOKUP")
    page.wait_for_timeout(400)
    xh = [page.locator("#results a").nth(i).get_attribute("href") for i in range(page.locator("#results a").count())]
    check("search finds Excel results", any(h.startswith("excel/") for h in xh), xh[:5])
    page.fill("#q", "window function")
    page.wait_for_timeout(400)
    hrefs = [page.locator("#results a").nth(i).get_attribute("href") for i in range(page.locator("#results a").count())]
    check("search finds SQL results", any(h.startswith("sql/") for h in hrefs), hrefs[:5])
    page.locator("#results a").first.click()
    page.wait_for_load_state("networkidle")
    check("search result opens", page.locator("h1").count() == 1 and "404" not in page.title(), page.url)
    page.goto(BASE + "search.html", wait_until="networkidle")
    page.fill("#q", "zzzzqx")
    page.wait_for_timeout(400)
    check("no-results message", "No results" in page.locator("#search-status").inner_text())

    # glossary
    page.goto(BASE + "glossary.html", wait_until="networkidle")
    total_terms = page.locator(".gl-term").count()
    page.fill("#gl-filter", "measure")
    page.wait_for_timeout(200)
    shown = page.locator(".gl-term:not([hidden])").count()
    check("glossary filter narrows terms", 0 < shown < total_terms, (shown, total_terms))
    check("glossary has terms from both tracks", page.locator(".gl-term .tag", has_text="SQL").count() > 50 and page.locator(".gl-term .tag", has_text="Power BI").count() > 50
          and page.locator(".gl-term .tag", has_text="Excel").count() > 50)

    # theme is shared across hub and tracks
    page.goto(BASE, wait_until="networkidle")
    page.click("#theme-btn")
    theme = page.evaluate("document.documentElement.dataset.theme")
    page.goto(BASE + "powerbi/index.html", wait_until="networkidle")
    check("theme carries from hub to Power BI track", page.evaluate("document.documentElement.getAttribute('data-theme')") == theme, theme)
    page.goto(BASE + "sql/index.html", wait_until="networkidle")
    check("theme carries to SQL track", page.evaluate("document.documentElement.dataset.theme") == theme)
    page.goto(BASE + "excel/index.html", wait_until="networkidle")
    check("theme carries to Excel track", page.evaluate("document.documentElement.getAttribute('data-theme')") == theme)

    # header and footer are the same on every track
    for u in ("", "excel/course/index.html", "sql/course/index.html", "powerbi/course/index.html"):
        page.goto(BASE + u, wait_until="networkidle")
        nav = page.locator("header nav[aria-label=Main] a").all_inner_texts()
        check(f"global nav on /{u}", nav == ["Learning path", "Excel", "SQL", "Power BI", "Glossary", "Certificate"], nav)
        check(f"meta author on /{u}", page.get_attribute('meta[name="author"]', "content") == "Harsh Vardhan Singh (Paytm) and Abhit Tomar")
    check("no console errors in hub flows", not errors, errors[:5])
    b.close()

print(json.dumps({"passed": passes[0], "failed": len(fails)}))
sys.exit(1 if fails else 0)
