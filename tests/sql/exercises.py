"""Run every SQL example and every exercise in a real browser, through the site's own UI.

    python tests/exercises.py [BASE_URL] [--part N/M]

For each page that has editors:
  * every runnable example: press Run, expect a result (or the expected error for 'fails on purpose' blocks)
  * every exercise: load the reference solution, press Check answer, expect "Correct"
  * the first exercise on each page also gets a wrong answer (SELECT 1) and must be rejected
  * exam tasks (no Check button): the solution must pass SQLCheck.compare against the reference
Zero console errors are allowed.
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import crawl  # noqa: E402

WAIT = "el => { const s = el.querySelector('.ed-status'); return s && s.textContent && !/Running|Loading/.test(s.textContent); }"


def main():
    from playwright.sync_api import sync_playwright
    pages, _, _ = crawl.discover()
    mine = [u for i, u in enumerate(pages) if i % crawl.part_m == crawl.part_n - 1]
    problems, n_samples, n_ex, n_pages = [], 0, 0, 0
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1280, "height": 900})
        page = ctx.new_page()
        log = []
        page.on("console", lambda m: log.append(f"console.{m.type}: {m.text}") if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e: log.append(f"pageerror: {e}"))
        for url in mine:
            page.goto(url, wait_until="networkidle")
            counts = page.evaluate("() => [document.querySelectorAll('.sql-run').length, document.querySelectorAll('.ex').length]")
            if not counts[0] and not counts[1]:
                continue
            n_pages += 1
            log.clear()
            exam = "/exam/" in url
            # model answers (interview) live in collapsed <details>; open them so their examples can run
            page.evaluate("() => document.querySelectorAll('details').forEach(d => { d.open = true; })")
            figs = page.locator(".sql-run:not(.ex)") if exam else page.locator(".sql-run")
            for i in range(figs.count()):
                fig = figs.nth(i)
                fig.locator("[data-act=run]").click()
                fig.element_handle().wait_for_element_state("stable")
                page.wait_for_function(WAIT, arg=fig.element_handle(), timeout=30000)
                expect_err = "expect-error" in (fig.get_attribute("class") or "")
                has_err = fig.locator(".msg.err").count() > 0
                n_samples += 1
                if has_err != expect_err:
                    txt = fig.locator(".ed-out").inner_text()[:200]
                    problems.append(f"{url} example {i + 1}: {'expected an error' if expect_err else 'error'}: {txt}")
            exs = page.locator(".ex")
            if exam:
                res = page.evaluate("""async () => {
                    const out = [];
                    for (const ex of document.querySelectorAll('.ex')) {
                        const sql = ex.querySelector('template.sol-src').content.textContent;
                        const [a, b] = await Promise.all([SQLRunner.run(sql), SQLRunner.solutionResult(ex)]);
                        const c = a.err ? {ok: false, message: a.err} : SQLCheck.compare(a.res, b.res, ex.dataset.ordered === '1');
                        const w = await SQLRunner.run('SELECT 1');
                        const cw = SQLCheck.compare(w.res, b.res, ex.dataset.ordered === '1');
                        out.push([c.ok, c.message, cw.ok]);
                    }
                    return out; }""")
                for i, (ok, msg, wrong_ok) in enumerate(res):
                    n_ex += 1
                    if not ok:
                        problems.append(f"{url} exam task {i + 1}: solution rejected: {msg}")
                    if wrong_ok:
                        problems.append(f"{url} exam task {i + 1}: a wrong answer was accepted")
            else:
                for i in range(exs.count()):
                    ex = exs.nth(i)
                    h = ex.element_handle()
                    if i == 0:
                        page.evaluate("ex => { const t = ex.querySelector('.ed-ta'); t.value = 'SELECT 1 AS wrong'; t.dispatchEvent(new Event('input')); }", h)
                        ex.locator("[data-act=check]").click()
                        page.wait_for_function("ex => ex.querySelector('.ex-verdict').textContent.length > 0", arg=h, timeout=30000)
                        if "ok" in (ex.locator(".ex-verdict").get_attribute("class") or "").split():
                            problems.append(f"{url} exercise 1: a wrong answer was accepted")
                        page.evaluate("ex => { ex.querySelector('.ex-verdict').textContent = ''; }", h)
                    page.evaluate("ex => { const t = ex.querySelector('.ed-ta'); t.value = ex.querySelector('template.sol-src').content.textContent; t.dispatchEvent(new Event('input')); }", h)
                    ex.locator("[data-act=check]").click()
                    page.wait_for_function("ex => ex.querySelector('.ex-verdict').textContent.length > 0", arg=h, timeout=30000)
                    cls = (ex.locator(".ex-verdict").get_attribute("class") or "").split()
                    n_ex += 1
                    if "ok" not in cls:
                        problems.append(f"{url} exercise {i + 1}: solution rejected: {ex.locator('.ex-verdict').inner_text()}")
            for l in log:
                problems.append(f"{url}: {l}")
        browser.close()
    print(json.dumps({"pages_with_editors": n_pages, "examples_run": n_samples, "exercises_checked": n_ex, "problems": len(problems)}))
    for pr in problems[:60]:
        print("PROBLEM", pr)
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
