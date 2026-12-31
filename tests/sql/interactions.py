"""Exercise the interactive features end to end in a real browser.

    python tests/interactions.py [BASE_URL]

Covers: theme toggle (persists), mobile menu, schema dialog, copy button, self-check feedback, lesson completion
and the Review today panel, module quiz (pass), interleaved review questions, final exam (start, resume after reload,
submit, score), search (results + ?q=), playground (persistent table, reset, CSV), certificate (seeded progress),
about page export/reset, 404 page, keyboard shortcut Ctrl+Enter. Zero console errors allowed.
"""
import json, re, sys

BASE = next((a for a in sys.argv[1:] if a.startswith("http")), "http://127.0.0.1:8765/SQL-Analyst-course/")
results, errors = [], []


def ok(name, cond, detail=""):
    results.append((name, bool(cond), detail))


def main():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 1280, "height": 900}, accept_downloads=True)
        page = ctx.new_page()
        page.on("console", lambda m: errors.append(f"{page.url} console.{m.type}: {m.text}") if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e: errors.append(f"{page.url} pageerror: {e}"))
        L = BASE + "course/02-filtering/01-where.html"

        # theme
        page.goto(BASE, wait_until="networkidle")
        page.click("#theme-btn")
        ok("theme toggles to dark", page.evaluate("document.documentElement.dataset.theme") == "dark")
        page.reload(wait_until="networkidle")
        ok("theme persists after reload", page.evaluate("document.documentElement.dataset.theme") == "dark")
        page.click("#theme-btn")
        ok("theme toggles back", page.evaluate("document.documentElement.dataset.theme") == "light")

        # home demo editor with Ctrl+Enter
        page.focus(".hero-demo .ed-ta")
        page.keyboard.press("Control+Enter")
        page.wait_for_selector(".hero-demo .ed-out table", timeout=30000)
        ok("Ctrl+Enter runs the home demo query", page.locator(".hero-demo .ed-out tbody tr").count() == 5)
        ok("highlight overlay painted", page.locator(".hero-demo .ed-hl .k").count() > 3)

        # editor: typing keeps highlight in sync, Tab inserts spaces, Escape releases Tab
        page.goto(L, wait_until="networkidle")
        ta = page.locator(".sql-run .ed-ta").first
        ta.click()
        page.keyboard.press("Control+End")
        page.keyboard.press("Tab")
        ok("Tab inserts two spaces", ta.input_value().endswith("  "))
        page.keyboard.press("Escape")
        page.keyboard.press("Tab")
        ok("Escape then Tab leaves the editor", page.evaluate("document.activeElement.classList.contains('ed-ta')") is False)
        ta.fill("SELECT COUNT(*) AS n FROM orders WHERE status = 'Cancelled';")
        ok("overlay mirrors typed text", page.locator(".sql-run .ed-hl").first.inner_text().strip().startswith("SELECT COUNT(*)"))
        page.locator(".sql-run [data-act=run]").first.click()
        page.wait_for_selector(".sql-run .ed-out td", timeout=30000)
        ok("edited query runs", page.locator(".sql-run .ed-out td").first.inner_text().strip() == "211")
        page.locator(".sql-run [data-act=reset]").first.click()
        ok("reset restores the example", "LIMIT 10" in ta.input_value())
        # error message
        ta.fill("SELECT nope FROM orders;")
        page.locator(".sql-run [data-act=run]").first.click()
        page.wait_for_selector(".sql-run .msg.err", timeout=30000)
        ok("SQL error is shown", "no such column" in page.locator(".sql-run .msg.err").first.inner_text())

        # exercise: wrong then right, solved state persists
        ex = page.locator(".ex").first
        ex.locator(".ed-ta").fill("SELECT customer_id, first_name, city FROM customers;")
        ex.locator("[data-act=check]").click()
        page.wait_for_function("() => document.querySelector('.ex .ex-verdict').textContent.length > 0")
        ok("wrong exercise answer rejected with a reason", "row" in ex.locator(".ex-verdict").inner_text())
        ex.locator(".ex-sol summary").click()
        ex.locator("[data-act=load-solution]").click()
        ex.locator("[data-act=check]").click()
        page.wait_for_selector(".ex.solved", timeout=30000)
        ok("correct answer accepted", "Correct" in ex.locator(".ex-verdict").inner_text())
        page.reload(wait_until="networkidle")
        ok("solved state persists", page.locator(".ex").first.get_attribute("class").find("solved") >= 0)

        # column order ignored
        ex = page.locator(".ex").first
        ex.locator(".ed-ta").fill("SELECT city, first_name, customer_id FROM customers WHERE segment = 'Corporate';")
        ex.locator("[data-act=check]").click()
        page.wait_for_function("() => /Correct/.test(document.querySelector('.ex .ex-verdict').textContent)", timeout=30000)
        ok("column order and names are ignored by the checker", True)

        # self-check
        chk = page.locator(".chk").first
        chk.locator("[data-act=answer]").click()
        ok("check without choice asks to choose", "Choose" in chk.locator(".chk-verdict").inner_text())
        a = int(chk.get_attribute("data-a"))
        wrong = 0 if a != 0 else 1
        chk.locator(f"input[value='{wrong}']").check()
        chk.locator("[data-act=answer]").click()
        ok("wrong choice marked", chk.locator(".opt.wrong").count() == 1 and chk.locator(".opt.right").count() == 1)
        chk.locator(f"input[value='{a}']").check()
        chk.locator("[data-act=answer]").click()
        ok("right choice confirmed", "Correct" in chk.locator(".chk-verdict").inner_text())

        # schema dialog
        page.locator("[data-open-schema]").first.click()
        page.wait_for_selector("dialog.schema-dlg[open]")
        ok("schema dialog lists 16 tables", page.locator("dialog.schema-dlg details").count() == 16)
        page.keyboard.press("Escape")
        ok("schema dialog closes with Escape", page.locator("dialog.schema-dlg[open]").count() == 0)

        # lesson completion -> review panel (simulate tomorrow by editing the due date)
        page.click(".lesson-done [data-act=complete]")
        ok("lesson marked complete", "Completed" in page.locator(".lesson-done [data-act=complete]").inner_text())
        ok("sidebar shows the lesson done", page.locator(".lesson-nav a.done").count() >= 1)
        page.evaluate("""() => { const k='sqlc-progress-v1'; const d=JSON.parse(localStorage.getItem(k)); for (const id in d.review) d.review[id].due='2000-01-01'; localStorage.setItem(k, JSON.stringify(d)); }""")
        page.goto(BASE + "course/index.html", wait_until="networkidle")
        page.wait_for_selector("#review:not([hidden]) .review-item", timeout=10000)
        ok("Review today shows the due lesson", page.locator("#review .review-item").count() >= 1)
        ok("overall progress shown", "lessons done" in page.locator("#overall").inner_text())
        page.locator("#review [data-review=ok]").first.click()
        step = page.evaluate("() => Object.values(JSON.parse(localStorage.getItem('sqlc-progress-v1')).review)[0].step")
        ok("I remembered it advances the interval", step == 1)

        # quiz
        page.goto(BASE + "course/02-filtering/quiz.html", wait_until="networkidle")
        n = page.locator("#quiz .chk").count()
        ok("quiz renders module questions plus 3 interleaved", n >= 13 and page.locator("#quiz .tag").count() == 3, f"{n} questions")
        for i in range(n):
            c = page.locator("#quiz .chk").nth(i)
            a = c.get_attribute("data-a")
            c.locator(f"input[value='{a}']").check()
            c.locator("[data-act=answer]").click()
        page.click("#quiz-finish")
        page.wait_for_selector("#quiz-result.pass")
        ok("quiz scores 100% and passes", "100%" in page.locator("#quiz-result").inner_text())
        page.click("#quiz-retry")
        ok("quiz can be retaken", page.locator("#quiz .chk[data-done]").count() == 0)

        # exam
        page.goto(BASE + "exam/index.html", wait_until="networkidle")
        page.click("#exam-go")
        ok("exam starts with timer", re.match(r"\d\d:\d\d left", page.locator("#exam-timer").inner_text()) is not None)
        cks = page.locator("#exam-form .chk")
        for i in range(cks.count()):
            c = cks.nth(i)
            c.locator(f"input[value='{c.get_attribute('data-a')}']").check()
        exs = page.locator("#exam-form .ex")
        for i in range(exs.count()):
            h = exs.nth(i).element_handle()
            page.evaluate("ex => { const t = ex.querySelector('.ed-ta'); t.value = ex.querySelector('template.sol-src').content.textContent; t.dispatchEvent(new Event('input', {bubbles: true})); }", h)
        page.reload(wait_until="networkidle")
        ok("exam resumes after reload with answers", not page.locator("#exam-form").is_hidden() and page.locator("#exam-form .chk input:checked").count() == cks.count())
        page.once("dialog", lambda d: d.accept())
        page.click("#exam-submit")
        page.wait_for_selector("#exam-result:not([hidden])", timeout=60000)
        ok("exam scores 100% with all correct answers", "100%" in page.locator("#exam-result").inner_text(), page.locator("#exam-result").inner_text()[:120])
        ok("model solutions revealed after submit", page.locator("#exam-form .ex details.ex-sol").count() == exs.count())

        # certificate with all quizzes passed
        page.evaluate("""() => { const k='sqlc-progress-v1'; const d=JSON.parse(localStorage.getItem(k)); for (const m of ['00-start-here','01-select-basics','02-filtering','03-functions','04-aggregation','05-joins','06-subqueries-ctes','07-set-operations','08-window-functions','09-data-cleaning','10-time-analysis','11-data-modeling','12-ddl-dml','13-performance','14-analytics-patterns','15-sql-in-the-stack']) d.quiz[m]={best:90,last:90,t:'2026-12-30'}; localStorage.setItem(k, JSON.stringify(d)); }""")
        page.goto(BASE + "certificate/index.html", wait_until="networkidle")
        page.wait_for_selector("#cert-form:not([hidden])", timeout=10000)
        page.fill("#cert-name", "Asha Verma")
        page.click("#cert-make")
        page.wait_for_selector("#cert-out:not([hidden])", timeout=10000)
        ok("certificate drawn", page.evaluate("document.getElementById('cert-dl').href.startsWith('data:image/png')"))

        # search
        page.goto(BASE + "search.html?q=window", wait_until="networkidle")
        ok("search with ?q= shows results", page.locator("#results li").count() > 3)
        page.fill("#q", "zzzzqqq")
        page.wait_for_timeout(300)
        ok("search with no match says so", "No results" in page.locator("#search-status").inner_text())
        page.goto(L, wait_until="networkidle")
        page.keyboard.press("/")
        page.wait_for_url(re.compile(r"search\.html"))
        ok("/ key opens search", "search.html" in page.url)

        # playground
        page.goto(BASE + "playground.html", wait_until="networkidle")
        ta = page.locator(".pg-editor .ed-ta")
        ta.fill("CREATE TABLE t (x INTEGER); INSERT INTO t VALUES (1),(2);")
        page.click(".pg-editor [data-act=run]")
        page.wait_for_function("() => /Done/.test(document.querySelector('.pg-editor .ed-status').textContent)")
        ta.fill("SELECT SUM(x) AS s FROM t;")
        page.click(".pg-editor [data-act=run]")
        page.wait_for_selector(".pg-editor .ed-out td")
        ok("playground keeps tables between runs", page.locator(".pg-editor .ed-out td").first.inner_text().strip() == "3")
        with page.expect_download() as dl:
            page.click(".pg-editor [data-act=csv]")
        ok("CSV download works", dl.value.suggested_filename == "query-result.csv")
        page.click(".pg-editor [data-act=reset-db]")
        page.click(".pg-editor [data-act=run]")
        page.wait_for_selector(".pg-editor .msg.err")
        ok("reset database drops playground tables", "no such table" in page.locator(".pg-editor .msg.err").inner_text())
        page.locator(".chip[data-insert]").first.click()
        page.wait_for_selector(".pg-editor .ed-out table")
        ok("table chip previews a table", page.locator(".pg-editor .ed-out tbody tr").count() > 0)

        # copy button
        ctx.grant_permissions(["clipboard-read", "clipboard-write"])
        page.goto(L, wait_until="networkidle")
        if page.locator(".btn-copy").count():
            page.locator(".btn-copy").first.click()
            try:
                page.wait_for_function("() => document.querySelector('.btn-copy').textContent.trim() === 'Copied'", timeout=3000)
                copied = True
            except Exception:
                copied = False
            ok("copy button confirms", copied)

        # mobile menu + lesson nav collapsed
        m = b.new_context(viewport={"width": 390, "height": 844})
        mp = m.new_page()
        mp.on("pageerror", lambda e: errors.append(f"mobile pageerror: {e}"))
        mp.goto(L, wait_until="networkidle")
        ok("mobile lesson nav collapsed", mp.locator(".ln-details[open]").count() == 0)
        mp.click("#menu-btn")
        ok("mobile menu opens", mp.locator("#nav-list.open").is_visible() and mp.get_attribute("#menu-btn", "aria-expanded") == "true")
        mp.keyboard.press("Escape")
        ok("mobile menu closes with Escape", mp.locator("#nav-list.open").count() == 0)
        m.close()

        # about: export + reset
        page.goto(BASE + "about.html", wait_until="networkidle")
        with page.expect_download() as dl:
            page.click("#export-progress")
        ok("progress export downloads JSON", dl.value.suggested_filename.endswith(".json"))
        page.once("dialog", lambda d: d.accept())
        page.click("#reset-progress")
        ok("progress reset", page.evaluate("Object.keys(JSON.parse(localStorage.getItem('sqlc-progress-v1')).done).length") == 0)

        # 404
        r = page.goto(BASE + "no-such-page.html", wait_until="networkidle")
        ok("404 page served with status 404", r.status == 404 and "Page not found" in page.content())
        ok("404 page styled (CSS loaded)", page.evaluate("getComputedStyle(document.body).fontFamily").find("Source Sans") >= 0)
        b.close()

    # the deliberate 404 navigation logs one expected resource error
    errors[:] = [e for e in errors if not ("no-such-page.html" in e and "status of 404" in e)]
    failed = [r for r in results if not r[1]]
    for name, good, detail in results:
        print(("PASS " if good else "FAIL ") + name + (f"  [{detail}]" if detail and not good else ""))
    for e in errors:
        print("ERROR", e)
    print(json.dumps({"checks": len(results), "failed": len(failed), "console_errors": len(errors)}))
    sys.exit(1 if failed or errors else 0)


if __name__ == "__main__":
    main()
