"""Static site generator for the SQL Analyst Course.

The published site is plain HTML/CSS/JS; this script regenerates the HTML from tools/content.

    python tools/gen_data.py        # database + CSVs (deterministic)
    python tools/check_content.py   # validate content, execute all SQL in sql.js
    python tools/build.py           # every HTML page, data files for JS, sitemap
"""
import glob, html, json, os, re, shutil, sys
from datetime import date
import markdown
import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
ROOT = os.path.join(REPO, "sql")
HUB = False  # set by tools/build.py when the same shell renders the hub pages at the site root
CONTENT = os.path.join(HERE, "content")
sys.path.insert(0, HERE)
import mdparse  # noqa: E402

BASE_URL = "https://aicodedecode.github.io/data-analyst-course/"
SITE_URL = BASE_URL + "sql/"
CREDIT = "Harsh Vardhan Singh (Paytm) and Abhit Tomar"
SITE_NAME = "SQL for Data Analysts"
REPO_URL = "https://github.com/aicodedecode/data-analyst-course"
TODAY = date.today().isoformat()
QUIZ_PASS, EXAM_PASS = 70, 75
VERSION = "1"
ALLOW_MISSING = "--allow-missing" in sys.argv

esc = lambda s: html.escape(str(s), quote=True)  # noqa: E731

# ================================================================ highlighter
SQL_KW = set("""SELECT FROM WHERE GROUP BY HAVING ORDER JOIN LEFT RIGHT INNER FULL OUTER CROSS NATURAL ON USING AS AND OR NOT IN IS
NULL CASE WHEN THEN ELSE END DISTINCT TOP LIMIT OFFSET FETCH NEXT FIRST ONLY ROWS ROW OVER PARTITION RANGE GROUPS BETWEEN UNBOUNDED
PRECEDING FOLLOWING CURRENT WITH RECURSIVE UNION ALL INTERSECT EXCEPT MINUS INSERT INTO VALUES UPDATE SET DELETE CREATE ALTER DROP
TABLE VIEW INDEX UNIQUE PRIMARY KEY FOREIGN REFERENCES CHECK DEFAULT CONSTRAINT IF EXISTS LIKE ILIKE GLOB ESCAPE ASC DESC NULLS
BEGIN COMMIT ROLLBACK TRANSACTION SAVEPOINT RELEASE CONFLICT DO NOTHING RETURNING EXPLAIN QUERY PLAN ANALYZE PRAGMA WINDOW FILTER
MATERIALIZED TEMP TEMPORARY REPLACE ADD COLUMN RENAME TO TRUE FALSE INTEGER INT REAL TEXT NUMERIC DECIMAL VARCHAR CHAR DATE
TIMESTAMP BOOLEAN BIGINT FLOAT DOUBLE PRECISION SERIAL IDENTITY AUTOINCREMENT MERGE MATCHED TRUNCATE GRANT REVOKE DECLARE PIVOT
UNPIVOT FOR QUALIFY INTERVAL LATERAL APPLY ANY SOME TIES PERCENT GO EXEC PROCEDURE FUNCTION RETURNS LANGUAGE CASCADE""".split())
SQL_RE = re.compile(r"(?P<c>--[^\n]*|/\*[\s\S]*?\*/)|(?P<s>'(?:[^']|'')*'?)|(?P<q>\"(?:[^\"]|\"\")*\"|`[^`]*`|\[[A-Za-z_ ][^\]\n]*\])"
                    r"|(?P<m>\b\d+(?:\.\d+)?\b)|(?P<w>[A-Za-z_][A-Za-z0-9_]*)")
PY_KW = set("import from as def return if elif else for while in not and or is None True False with try except finally class lambda pass break continue raise yield".split())
PY_RE = re.compile(r"(?P<c>#[^\n]*)|(?P<s>\"\"\"[\s\S]*?\"\"\"|'''[\s\S]*?'''|[rf]?\"(?:[^\"\\\n]|\\.)*\"|[rf]?'(?:[^'\\\n]|\\.)*')|(?P<m>\b\d+(?:\.\d+)?\b)|(?P<w>[A-Za-z_][A-Za-z0-9_]*)")
DAX_RE = re.compile(r"(?P<c>//[^\n]*|--[^\n]*)|(?P<s>\"(?:[^\"]|\"\")*\")|(?P<q>'[^'\n]*'|\[[^\]\n]+\])|(?P<m>\b\d+(?:\.\d+)?\b)|(?P<w>[A-Za-z_][A-Za-z0-9_.]*)")


def highlight(code, lang="sql"):
    if lang in ("python",):
        rx, kws = PY_RE, PY_KW
    elif lang in ("sql", "postgres", "tsql", "mysql", "sqlite", "bigquery", "snowflake", "oracle"):
        rx, kws = SQL_RE, SQL_KW
    elif lang == "dax":
        rx, kws = DAX_RE, set("VAR RETURN EVALUATE DEFINE MEASURE".split())
    else:
        return esc(code)
    out, pos = [], 0
    for m in rx.finditer(code):
        out.append(esc(code[pos:m.start()]))
        k, v = m.lastgroup, m.group(0)
        if k == "w":
            nxt = code[m.end():m.end() + 1]
            if (v.upper() if rx is not PY_RE else v) in kws and not (rx is SQL_RE and nxt == "(" and v.upper() in ("REPLACE", "LEFT", "RIGHT", "IF", "FILTER", "DATE", "CHAR")):
                out.append(f'<span class="k">{esc(v)}</span>')
            elif nxt == "(":
                out.append(f'<span class="f">{esc(v)}</span>')
            else:
                out.append(esc(v))
        else:
            out.append(f'<span class="{k}">{esc(v)}</span>')
        pos = m.end()
    out.append(esc(code[pos:]))
    return "".join(out)


# ================================================================ markdown
MD = markdown.Markdown(extensions=["tables", "sane_lists", "attr_list", "toc"],
                       extension_configs={"toc": {"permalink": False, "toc_depth": "2-3"}})


def md_inline(text):
    h = md_html(text)
    return re.sub(r"^<p>(.*)</p>$", r"\1", h.strip(), flags=re.S)


def md_html(text):
    MD.reset()
    h = MD.convert(text)
    def tw(m):
        TABLE_N[0] += 1
        return f'<div class="table-wrap" tabindex="0" role="region" aria-label="Table {TABLE_N[0]}"><table>'
    h = re.sub(r"<table>", tw, h).replace("</table>", "</table></div>")
    return h


TABLE_N = [0]


CALLOUT_TITLES = {"mistake": "Common mistake", "tip": "Tip", "dialect": "Dialect note", "job": "On the job", "note": "Note", "warning": "Warning"}
CALLOUT_ICON = {"mistake": "!", "tip": "→", "dialect": "≠", "job": "◆", "note": "i", "warning": "!"}


def callouts(h):
    def rep(m):
        inner = m.group(1)
        mm = re.match(r"\s*<p>\[!(\w+)\]\s*([^\n<]*)(?:\n|<br />\n?)?(.*)$", inner, re.S)
        if not mm:
            return m.group(0)
        typ, title, rest = mm.group(1).lower(), mm.group(2).strip(), mm.group(3)
        label = CALLOUT_TITLES.get(typ, typ.title())
        rest = rest.strip()
        if rest and not re.match(r"<(p|ul|ol|pre|div|table|figure|blockquote|h[1-6])[\s>]", rest):
            rest = "<p>" + rest
        if rest.endswith("</p>") is False and rest and not rest.endswith(">"):
            rest += "</p>"
        title_html = f'<span class="co-kind">{esc(label)}</span>' + (f'<span class="co-title">{title}</span>' if title else "")
        return f'<aside class="callout co-{esc(typ)}"><p class="co-head"><span class="co-icon" aria-hidden="true">{CALLOUT_ICON.get(typ, "i")}</span>{title_html}</p>{rest}</aside>'
    return re.sub(r"<blockquote>\s*(.*?)</blockquote>", rep, h, flags=re.S)


# ================================================================ blocks
class Ctx:
    def __init__(self, page_id):
        TABLE_N[0] = 0
        self.ex_h = "h3"
        self.page_id = page_id
        self.n_ed = 0
        self.n_ex = 0
        self.n_chk = 0
        self.checks = []
        self.exercises = []


def editor_html(ctx, code, label, extra_cls=""):
    ctx.n_ed += 1
    eid = f"ed{ctx.n_ed}"
    return (f'<div class="ed {extra_cls}"><label class="sr-only" for="{eid}">{esc(label)}</label>'
            f'<pre class="ed-hl" aria-hidden="true"><code>{highlight(code)}\n</code></pre>'
            f'<textarea id="{eid}" class="ed-ta" spellcheck="false" autocapitalize="off" autocomplete="off" '
            f'rows="{max(3, min(18, code.count(chr(10)) + 2))}">{esc(code)}</textarea></div>')


def render_block(b, ctx, mode="lesson"):
    k = b["kind"]
    if k == "sql":
        cap = b.get("caption") or ""
        if b.get("norun"):
            return f'<figure class="code"><figcaption><span class="lang">SQLite</span>{esc(cap)}</figcaption><pre><code>{highlight(b["code"])}</code></pre></figure>'
        cls = "sql-run" + (" expect-error" if b.get("error") else "")
        head = esc(cap) if cap else ("This query fails on purpose" if b.get("error") else "Try it")
        return (f'<figure class="{cls}" data-kind="sample"><figcaption><span class="lang">SQL</span><span class="cap">{head}</span></figcaption>'
                f'{editor_html(ctx, b["code"], "SQL editor: " + (cap or "example query"))}'
                f'<div class="ed-bar"><button type="button" class="btn btn-run" data-act="run">Run <kbd>Ctrl Enter</kbd></button>'
                f'<button type="button" class="btn btn-quiet" data-act="reset">Reset</button>'
                f'<span class="ed-status" role="status" aria-live="polite"></span></div><div class="ed-out"></div></figure>')
    if k == "dialect" or k == "code":
        lang = b.get("lang", "text")
        label = b.get("label") or {"python": "Python", "dax": "DAX", "bash": "Shell", "json": "JSON", "csv": "CSV", "text": "Text", "yaml": "YAML", "m": "Power Query M", "powerquery": "Power Query M"}.get(lang, lang)
        cap = f'<span class="cap">{esc(b["caption"])}</span>' if b.get("caption") else ""
        cls = "code dialect" if k == "dialect" else "code"
        return (f'<figure class="{cls}"><figcaption><span class="lang">{esc(label)}</span>{cap}'
                f'<button type="button" class="btn-copy" aria-label="Copy {esc(label)} code">Copy</button></figcaption>'
                f'<pre><code>{highlight(b["code"], lang)}</code></pre></figure>')
    if k == "exercise":
        ctx.n_ex += 1
        xid = f"{ctx.page_id}#e{ctx.n_ex}"
        title = b["title"] or f"Exercise {ctx.n_ex}"
        title = re.sub(r"^(\d+)\. ", r"\1\\. ", title)  # "1. Title" must not become a Markdown list inside the heading
        meta = []
        if b.get("level"):
            meta.append(f'<span class="tag tag-{esc(b["level"].lower())}">{esc(b["level"])}</span>')
        if b.get("topic"):
            meta.append(f'<span class="tag">{esc(b["topic"])}</span>')
        if b.get("company"):
            meta.append(f'<span class="tag">{esc(b["company"])}</span>')
        if b["ordered"]:
            meta.append('<span class="tag tag-order">Row order is checked</span>')
        starter = b["starter"] or "-- Write your query here\n"
        ctx.exercises.append({"id": xid, "title": title})
        anchor = f"ex-{ctx.n_ex}"
        hint = (f'<details class="ex-hint"><summary>Hint</summary>{md_html(b["hint"])}</details>' if b["hint"] else "")
        explain = md_html(b["explain"]) if b["explain"] else ""
        sol = (f'<details class="ex-sol"><summary>Solution</summary><pre><code class="sol-code">{highlight(b["solution"])}</code></pre>'
               f'<button type="button" class="btn btn-quiet" data-act="load-solution">Load solution into editor</button>{explain}</details>')
        if mode == "exam":
            hint, sol = "", ""
        sol_src = '<template class="sol-src">' + esc(b["solution"]) + '</template>'
        heading = ctx.ex_h
        return (f'<section class="ex" id="{anchor}" data-ex="{esc(xid)}" data-ordered="{1 if b["ordered"] else 0}">'
                f'<div class="ex-head"><{heading} class="ex-title"><span class="ex-badge" aria-hidden="true">✓</span>{md_inline(title)}</{heading}>'
                f'<div class="ex-meta">{"".join(meta)}</div></div>'
                f'<div class="ex-prompt">{md_html(b["prompt"])}</div>'
                f'{editor_html(ctx, starter, "Your answer for: " + re.sub("<[^>]+>", "", title))}'
                f'<div class="ed-bar"><button type="button" class="btn btn-run" data-act="run">Run</button>'
                + ('' if mode == "exam" else '<button type="button" class="btn btn-check" data-act="check">Check answer</button>')
                + f'<button type="button" class="btn btn-quiet" data-act="reset">Reset</button>'
                f'<span class="ed-status" role="status" aria-live="polite"></span></div>'
                f'<div class="ex-verdict" role="status" aria-live="polite"></div><div class="ed-out"></div>'
                f'{hint}{sol}{sol_src}</section>')
    if k == "check":
        ctx.n_chk += 1
        cid = f"{ctx.page_id}#c{ctx.n_chk}"
        correct = next(i for i, o in enumerate(b["options"]) if o["correct"])
        ctx.checks.append({"id": cid, "q": md_html(b["question"]), "o": [md_inline(o["text"]) for o in b["options"]], "a": correct, "why": md_inline(b["why"])})
        name = f"chk{ctx.n_chk}"
        opts = "".join(
            f'<label class="opt"><input type="radio" name="{name}" value="{i}"><span>{md_inline(o["text"])}</span></label>'
            for i, o in enumerate(b["options"]))
        qhtml = md_inline(b["question"]) if chr(10) not in b["question"] else md_html(b["question"])
        qtag = "p" if chr(10) not in b["question"] else "div"
        return (f'<div class="chk" data-chk="{esc(cid)}" data-a="{correct}"><{qtag} class="chk-q" id="{name}-q">'
                f'<span class="chk-n">Question {ctx.n_chk}</span>{qhtml}</{qtag}>'
                f'<div class="opts" role="radiogroup" aria-labelledby="{name}-q">{opts}</div>'
                f'<div class="chk-bar"><button type="button" class="btn btn-check" data-act="answer">Check</button></div>'
                f'<div class="chk-fb" role="status" aria-live="polite" hidden><p class="chk-verdict"></p><p class="chk-why">{md_inline(b["why"])}</p></div></div>')
    raise ValueError(k)


def render_body(md, blocks, ctx, mode="lesson"):
    if not re.search(r"^## ", md, re.M):
        ctx.ex_h = "h2"
    h = md_html(md)
    h = callouts(h)

    def rep(m):
        return render_block(blocks[int(m.group(1))], ctx, mode)
    h = re.sub(r"<p>@@BLOCK (\d+)@@</p>", rep, h)
    if "@@BLOCK" in h:
        raise ValueError(f"unreplaced block placeholder in {ctx.page_id}")
    return h


# ================================================================ page shell
GLOBAL_NAV = [("index.html", "Learning path", "home"), ("excel/index.html", "Excel", "excel"), ("sql/index.html", "SQL", "sql"), ("powerbi/index.html", "Power BI", "powerbi"),
              ("glossary.html", "Glossary", "glossary"), ("certificate/index.html", "Certificate", "certificate")]
TRACK = "sql"
NAV = [("course/index.html", "Course"), ("projects/index.html", "Case studies"), ("interview/index.html", "Interview prep"),
       ("reference/index.html", "Reference"), ("playground.html", "Playground"), ("exam/index.html", "Final exam")]
SCRIPTS_BASE = ["assets/js/app.js"]


def page(rel_path, title, body, desc, section="", scripts=(), body_class="", crumbs=None, og_title=None, extra_head=""):
    depth = rel_path.count("/")
    r = "../" * depth
    site = r if HUB else r + "../"   # path from this page to the site root
    ar = r + "sql/" if HUB else r    # path from this page to the SQL assets
    cur_g = (section or "home") if HUB else TRACK
    nav = "".join(
        f'<li><a href="{site}{href}"{" aria-current=\"page\"" if key == cur_g else ""}>{label}</a></li>' for href, label, key in GLOBAL_NAV)
    tnav = "".join(
        f'<li><a href="{r}{href}"{" aria-current=\"page\"" if section == href.split("/")[0] else ""}>{label}</a></li>' for href, label in NAV)
    track_bar = "" if HUB else (f'<nav class="track-bar" aria-label="SQL track"><div class="tb-in"><a class="tb-name" href="{r}index.html">SQL track</a>'
                                f'<ul>{tnav}</ul></div></nav>')
    crumb_html = ""
    if crumbs:
        items = "".join(f'<li><a href="{r}{h}">{esc(t)}</a></li>' if h else f'<li aria-current="page">{esc(t)}</li>' for t, h in crumbs)
        crumb_html = f'<nav class="crumbs" aria-label="Breadcrumb"><ol>{items}</ol></nav>'
    full_title = title if title == SITE_NAME else f"{title} | {SITE_NAME}"
    url = SITE_URL + (rel_path[:-10] if rel_path.endswith("index.html") else rel_path)
    js = "".join(f'<script src="{(site + s[1:]) if s.startswith("/") else ar + s}?v={VERSION}" defer></script>' for s in SCRIPTS_BASE + list(scripts))
    return f"""<!doctype html>
<html lang="en" data-root="{ar or './'}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(full_title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="author" content="{CREDIT}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website">
<meta property="og:title" content="{esc(og_title or full_title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE_URL}assets/img/og-image.png">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#f6f3ec" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#11161c" media="(prefers-color-scheme: dark)">
<link rel="icon" href="{ar}favicon.ico" sizes="any">
<link rel="icon" href="{ar}assets/img/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="{ar}assets/img/apple-touch-icon.png">
<link rel="preload" href="{ar}assets/fonts/source-sans-3-normal-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{ar}assets/css/site.css?v={VERSION}">
<script>try{{var t=localStorage.getItem('dac-theme');if(t)document.documentElement.dataset.theme=t}}catch(e){{}}</script>
{extra_head}</head>
<body class="{body_class}">
<a class="skip" href="#main">Skip to content</a>
<header class="site-head">
  <div class="head-in">
    <a class="brand" href="{site}index.html"><span class="brand-mark" aria-hidden="true">&gt;_</span><span class="brand-text">Data Analyst Course</span></a>
    <nav class="main-nav" aria-label="Main"><ul id="nav-list">{nav}</ul></nav>
    <div class="head-tools">
      <a class="icon-btn" href="{site}search.html" aria-label="Search the course (press /)"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/></svg></a>
      <button type="button" class="icon-btn" id="theme-btn" aria-label="Switch to dark theme"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8Z"/></svg></button>
      <button type="button" class="icon-btn" id="menu-btn" aria-label="Menu" aria-expanded="false" aria-controls="nav-list"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg></button>
    </div>
  </div>
</header>
{track_bar}
<main id="main" tabindex="-1">
{crumb_html}
{body}
</main>
<footer class="site-foot">
  <div class="foot-in">
    <p><strong>Data Analyst Course</strong>: Excel, SQL, Power BI and career prep, free from beginner to job-ready. Code under the <a href="{REPO_URL}/blob/main/LICENSE">MIT License</a>, lessons under <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>.</p>
    <p class="credit">Created by <strong>Harsh Vardhan Singh</strong> (Paytm) and <strong>Abhit Tomar</strong>. <a href="{site}about.html">About the creators</a> · <a href="{REPO_URL}">Source on GitHub</a></p>
    <p>Brightcart, Contoso-style companies and every person in the datasets are fictional. Your progress is stored only in this browser.</p>
  </div>
</footer>
{js}
</body>
</html>
"""


def write(rel, text):
    text = text.replace("<pre><code", '<pre tabindex="0"><code')
    path = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    PAGES.append(rel)


PAGES = []
SEARCH = []


def strip_tags(h):
    t = re.sub(r"<(script|template|pre|textarea)[^>]*>.*?</\1>", " ", h, flags=re.S)
    t = re.sub(r"<[^>]+>", " ", t)
    return re.sub(r"\s+", " ", html.unescape(t)).strip()


def add_search(url, title, kind, text, section=""):
    SEARCH.append({"u": url, "t": title, "k": kind, "s": section, "x": text[:600]})


# ================================================================ course
def load_curriculum():
    cur = yaml.safe_load(open(os.path.join(CONTENT, "curriculum.yaml")))
    mods = []
    for i, m in enumerate(cur):
        d = os.path.join(CONTENT, "course", m["slug"])
        if ALLOW_MISSING and not os.path.exists(os.path.join(d, "_module.md")):
            continue
        mm, mmd, mblocks = mdparse.load(os.path.join(d, "_module.md"))
        lessons = []
        for item in m["lessons"]:
            (slug, title), = item.items()
            if ALLOW_MISSING and not os.path.exists(os.path.join(d, slug + ".md")):
                continue
            meta, md, blocks = mdparse.load(os.path.join(d, slug + ".md"))
            if meta.get("title") != title:
                print(f"WARN title mismatch {m['slug']}/{slug}: {meta.get('title')!r} vs {title!r}")
            lessons.append({"slug": slug, "title": title, "meta": meta, "md": md, "blocks": blocks,
                            "id": f"{m['slug']}/{slug}", "url": f"course/{m['slug']}/{slug}.html"})
        if ALLOW_MISSING and (not lessons or not os.path.exists(os.path.join(d, "quiz.md"))):
            continue
        qmeta, qmd, qblocks = mdparse.load(os.path.join(d, "quiz.md"))
        mods.append({"n": len(mods), "slug": m["slug"], "title": m["title"], "meta": mm, "md": mmd, "blocks": mblocks,
                     "lessons": lessons, "quiz_blocks": qblocks, "url": f"course/{m['slug']}/index.html"})
    return mods


def lesson_sidebar(mod, current, r):
    items = []
    for i, l in enumerate(mod["lessons"], 1):
        cur = ' aria-current="page"' if l["slug"] == current else ""
        items.append(f'<li><a href="{r}{l["url"]}"{cur} data-lesson="{esc(l["id"])}"><span class="ls-n">{i}</span><span class="ls-t">{esc(l["title"])}</span></a></li>')
    cur = ' aria-current="page"' if current == "quiz" else ""
    items.append(f'<li><a href="{r}course/{mod["slug"]}/quiz.html"{cur} class="ls-quiz" data-quiz="{esc(mod["slug"])}"><span class="ls-n">Q</span><span class="ls-t">Module quiz</span></a></li>')
    return (f'<nav class="lesson-nav" aria-label="Lessons in this module"><details open class="ln-details"><summary>'
            f'<span class="ln-kicker">Module {mod["n"]:02d}</span><span class="ln-title">{esc(mod["title"])}</span></summary>'
            f'<ol>{"".join(items)}</ol></details></nav>')


def build_course(mods):
    all_lessons = [(m, l) for m in mods for l in m["lessons"]]
    course_data = {"modules": [], "quizPass": QUIZ_PASS, "examPass": EXAM_PASS}
    quiz_bank = {}
    for m in mods:
        course_data["modules"].append({"slug": m["slug"], "n": m["n"], "title": m["title"], "url": m["url"],
                                       "lessons": [{"id": l["id"], "title": l["title"], "url": l["url"], "minutes": l["meta"].get("minutes", 20),
                                                    "review": md_inline(l["meta"].get("review", ""))} for l in m["lessons"]]})
    for idx, (m, l) in enumerate(all_lessons):
        r = "../../"
        ctx = Ctx(l["id"])
        body = render_body(l["md"], l["blocks"], ctx)
        meta = l["meta"]
        objs = "".join(f"<li>{md_inline(o)}</li>" for o in meta.get("objectives", []))
        prev = all_lessons[idx - 1] if idx > 0 else None
        nxt = all_lessons[idx + 1] if idx + 1 < len(all_lessons) else None
        pn = '<nav class="pager" aria-label="Previous and next lesson">'
        if prev:
            pn += f'<a class="pg-prev" href="{r}{prev[1]["url"]}"><span>Previous</span>{esc(prev[1]["title"])}</a>'
        else:
            pn += "<span></span>"
        if l is m["lessons"][-1]:
            pn += f'<a class="pg-next" href="{r}course/{m["slug"]}/quiz.html"><span>Next</span>Module quiz: {esc(m["title"])}</a>'
        elif nxt:
            pn += f'<a class="pg-next" href="{r}{nxt[1]["url"]}"><span>Next</span>{esc(nxt[1]["title"])}</a>'
        pn += "</nav>"
        n_in_mod = m["lessons"].index(l) + 1
        head = (f'<header class="lesson-head"><p class="kicker">Module {m["n"]:02d} · Lesson {n_in_mod} of {len(m["lessons"])} · '
                f'{meta.get("minutes", 20)} min</p><h1>{esc(l["title"])}</h1>'
                f'<p class="job"><span class="job-label">On the job</span> {md_inline(meta.get("job", ""))}</p>'
                f'<div class="objectives"><h2 class="obj-h">By the end you can</h2><ul>{objs}</ul></div>'
                f'<p class="db-note">Every query on this page runs in your browser on a fresh copy of the Brightcart database. '
                f'<button type="button" class="link-btn" data-open-schema>See the tables</button></p></header>')
        done = (f'<div class="lesson-done" data-lesson="{esc(l["id"])}" data-review="{esc(md_inline(meta.get("review", "")))}">'
                f'<p class="ld-review"><strong>Key idea:</strong> {md_inline(meta.get("review", ""))}</p>'
                f'<button type="button" class="btn btn-primary" data-act="complete">Mark lesson complete</button>'
                f'<p class="ld-note" role="status" aria-live="polite"></p></div>')
        content = (f'<div class="lesson-grid">{lesson_sidebar(m, l["slug"], r)}<article class="lesson prose" data-page="{esc(l["id"])}">'
                   f'{head}{body}{done}{pn}</article></div>')
        desc = f'{l["title"]}: a hands-on SQL lesson for data analysts with runnable queries and auto-checked exercises. ' + strip_tags(md_inline(meta.get("job", "")))
        crumbs = [("Course", "course/index.html"), (f'{m["n"]:02d} {m["title"]}', m["url"]), (l["title"], None)]
        write(l["url"], page(l["url"], l["title"], content, desc[:300], section="course", crumbs=crumbs,
                             scripts=["assets/js/sqlcheck.js", "assets/js/sqlrunner.js", "assets/js/learn.js"], body_class="is-lesson"))
        add_search(l["url"], l["title"], "Lesson", strip_tags(body), f'Module {m["n"]:02d}')

        # lesson exercise/check ids for progress
        course_data["modules"][m["n"]]["lessons"][n_in_mod - 1]["ex"] = [e["id"] for e in ctx.exercises]

    # module overview + quiz pages
    for m in mods:
        r = "../../"
        ctx = Ctx(m["slug"] + "/_module")
        intro = render_body(m["md"], m["blocks"], ctx)
        objs = "".join(f"<li>{md_inline(o)}</li>" for o in m["meta"].get("objectives", []))
        rows = "".join(
            f'<li class="mod-lesson"><a href="{r}{l["url"]}" data-lesson="{esc(l["id"])}"><span class="ml-n">{i}</span>'
            f'<span class="ml-t">{esc(l["title"])}</span><span class="ml-m">{l["meta"].get("minutes", 20)} min</span></a></li>'
            for i, l in enumerate(m["lessons"], 1))
        rows += (f'<li class="mod-lesson is-quiz"><a href="{r}course/{m["slug"]}/quiz.html" data-quiz="{esc(m["slug"])}"><span class="ml-n">Q</span>'
                 f'<span class="ml-t">Module quiz</span><span class="ml-m">{len(m["quiz_blocks"])} questions</span></a></li>')
        total = sum(l["meta"].get("minutes", 20) for l in m["lessons"])
        nxt_mod = mods[m["n"] + 1] if m["n"] + 1 < len(mods) else None
        body = (f'<div class="wrap narrow"><header class="mod-head"><p class="kicker">Module {m["n"]:02d} · {len(m["lessons"])} lessons · about {round(total / 60 + 0.4)} h</p>'
                f'<h1>{esc(m["title"])}</h1><p class="lede">{md_inline(m["meta"].get("summary", ""))}</p>'
                f'<div class="mod-progress" data-module="{esc(m["slug"])}"></div></header>'
                f'<div class="prose">{intro}<h2>You will be able to</h2><ul>{objs}</ul></div>'
                f'<h2 class="sec-h">Lessons</h2><ol class="mod-lessons">{rows}</ol>'
                + (f'<p class="next-mod">Next module: <a href="{r}{nxt_mod["url"]}">{nxt_mod["n"]:02d} {esc(nxt_mod["title"])}</a></p>' if nxt_mod else
                   f'<p class="next-mod">Last module. Next: <a href="{r}exam/index.html">the final exam</a>.</p>')
                + '</div>')
        crumbs = [("Course", "course/index.html"), (f'{m["n"]:02d} {m["title"]}', None)]
        write(m["url"], page(m["url"], f'Module {m["n"]:02d}: {m["title"]}', body,
                             strip_tags(md_inline(m["meta"].get("summary", "")))[:300] or m["title"], section="course", crumbs=crumbs,
                             scripts=["assets/js/learn.js"]))
        add_search(m["url"], f'Module {m["n"]:02d}: {m["title"]}', "Module", strip_tags(intro) + " " + strip_tags(md_inline(m["meta"].get("summary", ""))))

        qctx = Ctx(m["slug"] + "/quiz")
        for b in m["quiz_blocks"]:
            if b["kind"] == "check":
                render_block(b, qctx)
        quiz_bank[m["slug"]] = {"n": m["n"], "title": m["title"], "q": qctx.checks}
        url = f'course/{m["slug"]}/quiz.html'
        body = (f'<div class="lesson-grid">{lesson_sidebar(m, "quiz", r)}<article class="lesson quiz-page">'
                f'<header class="lesson-head"><p class="kicker">Module {m["n"]:02d} · Quiz</p><h1>Module quiz: {esc(m["title"])}</h1>'
                f'<p class="lede">{len(qctx.checks)} questions from this module'
                + (", plus 3 review questions from earlier modules" if m["n"] > 0 else "")
                + f'. Questions and options are shuffled each attempt. Pass mark: {QUIZ_PASS}%. You see the explanation after each answer.</p></header>'
                f'<div id="quiz" class="quiz" data-module="{esc(m["slug"])}"><noscript><p>The quiz needs JavaScript.</p></noscript></div>'
                f'<nav class="pager" aria-label="Previous and next">'
                f'<a class="pg-prev" href="{r}{m["lessons"][-1]["url"]}"><span>Previous</span>{esc(m["lessons"][-1]["title"])}</a>'
                + (f'<a class="pg-next" href="{r}{mods[m["n"] + 1]["url"]}"><span>Next module</span>{esc(mods[m["n"] + 1]["title"])}</a>' if m["n"] + 1 < len(mods)
                   else f'<a class="pg-next" href="{r}exam/index.html"><span>Next</span>Final exam</a>')
                + '</nav></article></div>')
        crumbs = [("Course", "course/index.html"), (f'{m["n"]:02d} {m["title"]}', m["url"]), ("Quiz", None)]
        write(url, page(url, f'Quiz: {m["title"]}', body, f'Module quiz for {m["title"]}: {len(qctx.checks)} questions with explanations and interleaved review.',
                        section="course", crumbs=crumbs, scripts=["assets/js/quiz-bank.js", "assets/js/learn.js", "assets/js/quiz.js"], body_class="is-lesson"))

    # course index
    cards = []
    for m in mods:
        mins = sum(l["meta"].get("minutes", 20) for l in m["lessons"])
        cards.append(f'<li class="mod-card"><a href="../{m["url"]}"><span class="mc-n">{m["n"]:02d}</span><span class="mc-body"><span class="mc-t">{esc(m["title"])}</span>'
                     f'<span class="mc-s">{strip_tags(md_inline(m["meta"].get("summary", "")))}</span>'
                     f'<span class="mc-meta">{len(m["lessons"])} lessons · {round(mins / 60 + 0.4)} h</span></span>'
                     f'<span class="mc-bar" data-module="{esc(m["slug"])}" aria-hidden="true"><span></span></span></a></li>')
    n_l = len(all_lessons)
    n_ex = sum(1 for m in mods for l in m["lessons"] for b in l["blocks"] if b["kind"] == "exercise")
    body = (f'<div class="wrap"><header class="page-head"><h1>The course</h1><p class="lede">{len(mods)} modules, {n_l} lessons and {n_ex} auto-checked exercises, '
            f'from your first SELECT to cohort retention and query plans. Work through them in order, or use the '
            f'<a href="../reference/study-plan.html">12-week study plan</a>.</p>'
            f'<div class="overall" id="overall"></div></header>'
            f'<section class="review-panel" id="review" aria-labelledby="review-h" hidden><h2 id="review-h">Review today</h2><div class="review-list"></div></section>'
            f'<ol class="mod-grid">{"".join(cards)}</ol></div>')
    write("course/index.html", page("course/index.html", "Course modules", body,
                                    f"All {len(mods)} modules of the SQL for Data Analysts course: {n_l} lessons with runnable queries, quizzes and spaced review.",
                                    section="course", scripts=["assets/js/learn.js"]))
    with open(os.path.join(ROOT, "assets/js/course-data.js"), "w") as f:
        f.write("window.COURSE=" + json.dumps(course_data, ensure_ascii=False, separators=(",", ":")) + ";\n")
    with open(os.path.join(ROOT, "assets/js/quiz-bank.js"), "w") as f:
        f.write("window.QUIZ_BANK=" + json.dumps(quiz_bank, ensure_ascii=False, separators=(",", ":")) + ";\n")
    return n_l, n_ex


# ================================================================ generic content pages
def wrap_questions(h, collapse=True, level=3):
    """Turn '<h3>Question</h3> answer...' runs into article blocks (interview / glossary)."""
    parts = re.split(r"(?=<h[23][ >])", h)
    out = []
    for p in parts:
        m = re.match(rf'<h{level}( id="[^"]*")>(.*?)</h{level}>(.*)$', p, re.S)
        if not m:
            out.append(p)
            continue
        attrs, q, ans = m.groups()
        if collapse:
            out.append(f'<article class="iq"><h{level}{attrs}>{q}</h{level}><details class="iq-a"><summary>Show model answer</summary>{ans}</details></article>')
        else:
            out.append(f'<div class="term"><h{level}{attrs}>{q}</h{level}>{ans}</div>')
    return "".join(out)


def content_page(src_rel, out_rel, section, crumbs, kind, wrap=None, scripts_extra=(), head_html="", after_html=""):
    meta, md, blocks = mdparse.load(os.path.join(CONTENT, src_rel))
    ctx = Ctx(out_rel[:-5])
    level = 3
    if wrap and not re.search(r"^## ", md, re.M):
        md = re.sub(r"^### ", "## ", md, flags=re.M)
        level = 2
    body = render_body(md, blocks, ctx)
    if wrap == "interview":
        body = wrap_questions(body, True, level)
    elif wrap == "glossary":
        body = wrap_questions(body, False, level)
    has_sql = any(b["kind"] in ("sql", "exercise") for b in blocks)
    has_chk = any(b["kind"] == "check" for b in blocks)
    scripts = list(scripts_extra)
    if has_sql:
        scripts = ["assets/js/sqlcheck.js", "assets/js/sqlrunner.js"] + scripts
    if has_chk or has_sql:
        scripts.append("assets/js/learn.js")
    summary = meta.get("summary", "")
    db_note = ('<p class="db-note">Queries here run in your browser on the Brightcart database. '
               '<button type="button" class="link-btn" data-open-schema>See the tables</button></p>') if has_sql else ""
    html_body = (f'<div class="wrap narrow"><article class="prose page-{kind}" data-page="{esc(ctx.page_id)}"><header class="page-head">'
                 f'<h1>{esc(meta["title"])}</h1>' + (f'<p class="lede">{md_inline(summary)}</p>' if summary else "") + f'{head_html}{db_note}</header>'
                 f'{body}{after_html}</article></div>')
    desc = strip_tags(md_inline(summary)) if summary else f'{meta["title"]} for the SQL for Data Analysts course.'
    write(out_rel, page(out_rel, meta["title"], html_body, desc[:300], section=section, crumbs=crumbs, scripts=scripts))
    add_search(out_rel, meta["title"], kind.title(), strip_tags(body))
    return meta, blocks, body, ctx


def build_interview():
    files = sorted(glob.glob(os.path.join(CONTENT, "interview", "*.md")))
    cards, total = [], 0
    for f in files:
        stem = os.path.basename(f)[:-3]
        meta, blocks, body, ctx = content_page(f"interview/{stem}.md", f"interview/{stem}.html", "interview",
                                               [("Interview prep", "interview/index.html"), (mdparse.load(f)[0]["title"], None)], "interview", wrap="interview")
        n = len(re.findall(r'<article class="iq">', body)) + sum(1 for b in blocks if b["kind"] == "exercise")
        total += n
        for m in re.finditer(r'<h[23] id="([^"]+)">(.*?)</h[23]>', body):
            add_search(f"interview/{stem}.html#{m.group(1)}", strip_tags(m.group(2)), "Interview question", "", meta["title"])
        cards.append(f'<li class="card"><a href="{stem}.html"><span class="card-t">{esc(meta["title"])}</span><span class="card-s">{strip_tags(md_inline(meta.get("summary", "")))}</span>'
                     f'<span class="card-meta">{n} questions</span></a></li>')
    body = (f'<div class="wrap"><header class="page-head"><h1>Interview prep</h1><p class="lede">{total} questions: concepts, business scenarios and hands-on '
            f'coding problems in the style of LeetCode and StrataScratch, solved on the Brightcart data with auto-checked answers and model explanations.</p></header>'
            f'<ul class="card-grid">{"".join(cards)}</ul>'
            f'<div class="prose narrow-block"><h2>How to practise</h2><ol><li>Say your answer out loud before you open the model answer. Interviewers grade the reasoning, not just the query.</li>'
            f'<li>For coding problems, restate the grain of the output ("one row per department") before writing SQL.</li>'
            f'<li>Check edge cases: NULLs, ties, duplicates and empty groups.</li><li>Redo the problems you missed after three days. Spaced practice beats one long session.</li></ol>'
            f'<p>Also read the lesson <a href="../course/15-sql-in-the-stack/04-take-home-and-interviews.html">Take-home tests and live SQL interviews</a>.</p></div></div>')
    write("interview/index.html", page("interview/index.html", "Interview prep", body, f"{total} SQL interview questions for data analysts with model answers and runnable, auto-checked coding problems.", section="interview"))
    return total


def build_projects():
    files = sorted(glob.glob(os.path.join(CONTENT, "projects", "*.md")))
    cards = []
    for f in files:
        stem = os.path.basename(f)[:-3]
        meta0 = mdparse.load(f)[0]
        tables = ", ".join(meta0.get("tables", []))
        head = (f'<dl class="facts"><div><dt>Level</dt><dd>{esc(meta0.get("level", ""))}</dd></div><div><dt>Tables</dt><dd>{esc(tables)}</dd></div>'
                f'<div><dt>Skills</dt><dd>{esc(", ".join(meta0.get("skills", [])))}</dd></div></dl>')
        meta, blocks, body, ctx = content_page(f"projects/{stem}.md", f"projects/{stem}.html", "projects",
                                               [("Case studies", "projects/index.html"), (meta0["title"], None)], "project", head_html=head)
        nex = sum(1 for b in blocks if b["kind"] == "exercise")
        cards.append(f'<li class="card"><a href="{stem}.html"><span class="card-k">{esc(meta.get("level", ""))}</span><span class="card-t">{esc(meta["title"])}</span>'
                     f'<span class="card-s">{strip_tags(md_inline(meta.get("summary", "")))[:220]}</span><span class="card-meta">{nex} tasks · {esc(tables)}</span></a></li>')
    body = (f'<div class="wrap"><header class="page-head"><h1>Portfolio case studies</h1><p class="lede">{len(files)} end-to-end analyses on realistic data. '
            f'Each one has a stakeholder brief, auto-checked tasks, the findings a strong analyst would report, and a README template so you can publish it in your portfolio.</p></header>'
            f'<ul class="card-grid">{"".join(cards)}</ul>'
            f'<div class="prose narrow-block"><h2>Download the data</h2><p>Every table is available as a CSV so you can redo the analysis in PostgreSQL, SQL Server, MySQL or BigQuery. '
            f'See <a href="../reference/datasets.html">the datasets page</a> for the full schema and downloads.</p></div></div>')
    write("projects/index.html", page("projects/index.html", "Portfolio case studies", body, f"{len(files)} SQL portfolio case studies for data analysts with datasets, auto-checked tasks and README templates.", section="projects"))
    return len(files)


def build_reference(schema):
    pages = []
    for stem, wrap in (("cheat-sheet", None), ("glossary", "glossary"), ("study-plan", None)):
        f = os.path.join(CONTENT, "reference", stem + ".md")
        if not os.path.exists(f):
            continue
        meta0 = mdparse.load(f)[0]
        meta, blocks, body, ctx = content_page(f"reference/{stem}.md", f"reference/{stem}.html", "reference",
                                               [("Reference", "reference/index.html"), (meta0["title"], None)], "reference", wrap=wrap)
        if stem == "glossary":
            for m in re.finditer(r'<h[23] id="([^"]+)">(.*?)</h[23]>', body):
                add_search(f"reference/glossary.html#{m.group(1)}", strip_tags(m.group(2)), "Glossary", "", "Glossary")
        pages.append((stem, meta["title"], meta.get("summary", "")))
    # datasets page (generated)
    sections, toc = [], []
    for t in schema:
        cols = "".join(f'<tr><td><code>{esc(c["name"])}</code></td><td>{esc(c["type"])}</td><td>{"PK" if c["pk"] else ""}{" · NOT NULL" if c["notnull"] and not c["pk"] else ""}</td></tr>' for c in t["columns"])
        toc.append(f'<li><a href="#t-{t["name"]}">{t["name"]}</a></li>')
        sections.append(f'<section class="ds" id="t-{t["name"]}"><h2><code>{t["name"]}</code></h2><p>{esc(t["description"])} {t["rows"]:,} rows. '
                        f'<a href="../data/{t["name"]}.csv" download>Download {t["name"]}.csv</a></p>'
                        f'<div class="table-wrap" tabindex="0" role="region" aria-label="Columns of {t["name"]}"><table><thead><tr><th>Column</th><th>Type</th><th>Key</th></tr></thead><tbody>{cols}</tbody></table></div>'
                        f'<details><summary>CREATE TABLE statement</summary><pre><code>{highlight(t["ddl"])}</code></pre></details></section>')
    erd = """customers ─┬─< orders ─┬─< order_items >── products
           │           │        └──< returns
           │           └──> stores ──> employees (manager)
           ├─< subscriptions
           ├─< app_logins
           ├─< web_events >── products
           └── customers (referred_by)

departments ─< employees ─< salary_history
employees ── employees (manager_id)

gl_accounts ─< gl_transactions        gl_accounts ─< budgets
raw_leads   (standalone, messy on purpose)"""
    body = (f'<div class="wrap narrow"><article class="prose"><header class="page-head"><h1>The Brightcart datasets</h1>'
            f'<p class="lede">One SQLite database with {len(schema)} tables covering retail sales, HR, web analytics, subscriptions and finance, '
            f'plus a deliberately messy CRM export. Every editor in the course loads it. Money is in Indian rupees (INR); dates are ISO text.</p></header>'
            f'<h2>How the tables connect</h2><figure class="code"><figcaption><span class="lang">Diagram</span><span class="cap">&lt; means many</span></figcaption><pre><code>{esc(erd)}</code></pre></figure>'
            f'<p>Download the whole database as <a href="../assets/db/course.sqlite" download>course.sqlite</a> (open it in DB Browser for SQLite or DBeaver), or the CSVs below to load into PostgreSQL, SQL Server or MySQL.</p>'
            f'<nav aria-label="Tables"><ul class="chip-list">{"".join(toc)}</ul></nav>{"".join(sections)}</article></div>')
    write("reference/datasets.html", page("reference/datasets.html", "Datasets", body, "Schema, row counts and CSV downloads for the 16 Brightcart tables used in the SQL course.",
                                          section="reference", crumbs=[("Reference", "reference/index.html"), ("Datasets", None)]))
    add_search("reference/datasets.html", "Datasets and schema", "Reference", " ".join(t["name"] + " " + t["description"] + " " + " ".join(c["name"] for c in t["columns"]) for t in schema))
    pages.append(("datasets", "Datasets", "Every table, column and CSV download."))
    # dialects page from content if present
    cards = "".join(f'<li class="card"><a href="{s}.html"><span class="card-t">{esc(t)}</span><span class="card-s">{strip_tags(md_inline(su))}</span></a></li>' for s, t, su in pages)
    cards += '<li class="card"><a href="../playground.html"><span class="card-t">SQL playground</span><span class="card-s">A free editor with the full database, persistent until you reset it.</span></a></li>'
    cards += '<li class="card"><a href="resources.html"><span class="card-t">Official documentation</span><span class="card-s">Where to look things up for PostgreSQL, SQL Server, MySQL, SQLite and BigQuery.</span></a></li>'
    body = f'<div class="wrap"><header class="page-head"><h1>Reference</h1><p class="lede">Look things up fast while you work.</p></header><ul class="card-grid">{cards}</ul></div>'
    write("reference/index.html", page("reference/index.html", "Reference", body, "SQL cheat sheet, glossary, datasets, study plan and documentation links for the SQL for Data Analysts course.", section="reference"))
    res = [("PostgreSQL documentation", "https://www.postgresql.org/docs/current/", "The reference for the most common open-source analytics database."),
           ("PostgreSQL: window functions tutorial", "https://www.postgresql.org/docs/current/tutorial-window.html", "A short official introduction to OVER and PARTITION BY."),
           ("SQL Server T-SQL reference", "https://learn.microsoft.com/en-us/sql/t-sql/language-reference", "Microsoft's language reference for SQL Server and Azure SQL."),
           ("MySQL 8.4 reference manual", "https://dev.mysql.com/doc/refman/8.4/en/", "Functions, syntax and the optimizer for MySQL."),
           ("SQLite SQL language", "https://www.sqlite.org/lang.html", "The engine this course runs in your browser."),
           ("SQLite date and time functions", "https://www.sqlite.org/lang_datefunc.html", "strftime, date() and modifiers used throughout the course."),
           ("SQLite window functions", "https://www.sqlite.org/windowfunctions.html", "Frames, ranking and aggregate windows in SQLite."),
           ("BigQuery standard SQL", "https://cloud.google.com/bigquery/docs/reference/standard-sql/query-syntax", "Query syntax for Google BigQuery."),
           ("Snowflake SQL reference", "https://docs.snowflake.com/en/sql-reference", "Commands and functions for Snowflake."),
           ("sql.js", "https://github.com/sql-js/sql.js", "SQLite compiled to WebAssembly, which powers every editor here.")]
    lis = "".join(f'<li><a href="{u}">{esc(t)}</a>: {esc(d)}</li>' for t, u, d in res)
    body = f'<div class="wrap narrow"><article class="prose"><header class="page-head"><h1>Official documentation</h1><p class="lede">When a lesson says "check your dialect", these are the pages to check.</p></header><ul class="res-list">{lis}</ul></article></div>'
    write("reference/resources.html", page("reference/resources.html", "Official documentation", body, "Official SQL documentation links for PostgreSQL, SQL Server, MySQL, SQLite, BigQuery and Snowflake.",
                                           section="reference", crumbs=[("Reference", "reference/index.html"), ("Official documentation", None)]))
    return res


def build_exam():
    if ALLOW_MISSING and not os.path.exists(os.path.join(CONTENT, "exam.md")):
        return 0, 0
    meta, md, blocks = mdparse.load(os.path.join(CONTENT, "exam.md"))
    ctx = Ctx("exam")
    body = render_body(md, blocks, ctx, mode="exam")
    n_mcq, n_sql = sum(1 for b in blocks if b["kind"] == "check"), sum(1 for b in blocks if b["kind"] == "exercise")
    minutes = meta.get("minutes", 90)
    html_body = (f'<div class="wrap narrow"><article class="prose exam-page"><header class="page-head"><h1>Final exam</h1>'
                 f'<p class="lede">{md_inline(meta.get("summary", ""))}</p>'
                 f'<dl class="facts"><div><dt>Questions</dt><dd>{n_mcq} multiple choice + {n_sql} SQL tasks</dd></div><div><dt>Time</dt><dd>{minutes} minutes</dd></div>'
                 f'<div><dt>Pass mark</dt><dd>{EXAM_PASS}%</dd></div><div><dt>Scoring</dt><dd>1 point per question, 2 per SQL task</dd></div></dl></header>'
                 f'<div class="exam-start" id="exam-start"><p>The timer starts when you press Start and keeps running if you reload. Your answers are saved in this browser. '
                 f'Hints and solutions are hidden until you submit. You can take the exam as often as you like; your best score counts toward the certificate.</p>'
                 f'<button type="button" class="btn btn-primary" id="exam-go">Start the exam</button></div>'
                 f'<div class="exam-bar" id="exam-bar" hidden><span id="exam-timer" role="timer" aria-live="off">--:--</span><span id="exam-count"></span>'
                 f'<button type="button" class="btn btn-primary" id="exam-submit">Submit exam</button></div>'
                 f'<form id="exam-form" class="exam-form" hidden data-minutes="{minutes}" data-pass="{EXAM_PASS}" onsubmit="return false">{body}</form>'
                 f'<section id="exam-result" class="exam-result" hidden tabindex="-1" aria-labelledby="exam-result-h"><h2 id="exam-result-h">Your result</h2><div class="er-body"></div></section>'
                 f'</article></div>')
    write("exam/index.html", page("exam/index.html", "Final exam", html_body, f"Final exam for the SQL for Data Analysts course: {n_mcq} questions and {n_sql} auto-graded SQL tasks, pass mark {EXAM_PASS}%.",
                                  section="exam", scripts=["assets/js/sqlcheck.js", "assets/js/sqlrunner.js", "assets/js/exam.js"], body_class="is-exam"))
    return n_mcq, n_sql


def build_misc(stats, schema):
    # home
    mods = stats["mods"]
    mlist = "".join(f'<li><a href="{m["url"]}"><span class="hm-n">{m["n"]:02d}</span>{esc(m["title"])}</a></li>' for m in mods)
    body = f"""<section class="hero"><div class="wrap hero-in">
  <div class="hero-copy">
    <p class="kicker">Free course · Beginner to job-ready</p>
    <h1>Learn SQL the way data analysts use it at work</h1>
    <p class="lede">{stats['lessons']} lessons, each with a live SQL editor in your browser. Query a realistic retail company's sales, HR, web and finance data, get instant feedback on {stats['exercises']} exercises, and finish with portfolio projects and interview practice.</p>
    <p class="hero-cta"><a class="btn btn-primary btn-lg" id="start-btn" href="course/00-start-here/01-how-this-course-works.html">Start lesson 1</a><a class="btn btn-ghost btn-lg" href="course/index.html">See all modules</a></p>
    <p class="resume" id="resume" hidden></p>
  </div>
  <figure class="hero-demo sql-run" data-kind="sample" aria-label="Try a query">
    <figcaption><span class="lang">SQL</span><span class="cap">Try it now: revenue by region in 2025</span></figcaption>
    {editor_html(Ctx('home'), "SELECT o.region,\n       ROUND(SUM(i.quantity * i.unit_price\n                 * (1 - i.discount))) AS revenue\nFROM orders AS o\nJOIN order_items AS i ON i.order_id = o.order_id\nWHERE o.status <> 'Cancelled'\n  AND o.order_date >= '2025-01-01'\nGROUP BY o.region\nORDER BY revenue DESC;", "SQL editor: revenue by region")}
    <div class="ed-bar"><button type="button" class="btn btn-run" data-act="run">Run <kbd>Ctrl Enter</kbd></button><button type="button" class="btn btn-quiet" data-act="reset">Reset</button><span class="ed-status" role="status" aria-live="polite"></span></div>
    <div class="ed-out"></div>
  </figure>
</div></section>
<div class="wrap">
<section class="review-panel" id="review" aria-labelledby="review-h" hidden><h2 id="review-h">Review today</h2><div class="review-list"></div></section>
<section class="stats" aria-label="What is in the course"><ul>
<li><strong>{len(mods)}</strong> modules</li><li><strong>{stats['lessons']}</strong> lessons</li><li><strong>{stats['exercises']}</strong> auto-checked exercises</li>
<li><strong>{stats['interview']}</strong> interview questions</li><li><strong>{stats['projects']}</strong> case studies</li><li><strong>{len(schema)}</strong> tables of practice data</li></ul></section>
<section class="how"><h2 class="sec-h">How every lesson works</h2><ol class="how-grid">
<li><h3>A real question first</h3><p>Each lesson opens with a request you would get as an analyst, and the objectives you can tick off by the end.</p></li>
<li><h3>Run every example</h3><p>Edit and run each query on the Brightcart database right on the page. Nothing to install, and every run starts from clean data.</p></li>
<li><h3>Practice with feedback</h3><p>Exercises compare your result with the expected one and tell you what differs: a missing row, a wrong column, the wrong order.</p></li>
<li><h3>Remember it later</h3><p>Self-check questions, module quizzes that mix in earlier topics, and a review list that brings lessons back after 1, 3, 7 and 14 days.</p></li>
</ol></section>
<section class="curr"><h2 class="sec-h">The curriculum</h2><ol class="home-mods">{mlist}</ol>
<p>Then prove it: the <a href="exam/index.html">final exam</a>, <a href="projects/index.html">{stats['projects']} portfolio case studies</a>, <a href="interview/index.html">{stats['interview']} interview questions</a> and a <a href="certificate/index.html">certificate of completion</a>.</p></section>
<section class="dialects prose narrow-block"><h2>Which SQL will I learn?</h2><p>Standard SQL, run on SQLite in your browser. Where PostgreSQL, SQL Server or MySQL differ, the lesson shows their version side by side, so what you learn transfers to whatever database your employer uses. The <a href="reference/cheat-sheet.html">cheat sheet</a> has a translation table.</p></section>
</div>"""
    write("index.html", page("index.html", SITE_NAME, body, f"A free, hands-on SQL course for data analysts: {stats['lessons']} lessons with in-browser SQL editors, {stats['exercises']} auto-checked exercises, case studies, interview questions and a final exam.",
                             scripts=["assets/js/sqlcheck.js", "assets/js/sqlrunner.js", "assets/js/learn.js"], body_class="is-home",
                             og_title="SQL for Data Analysts: a free course from beginner to job-ready"))
    # playground
    tables = "".join(f'<li><button type="button" class="chip" data-insert="SELECT * FROM {t["name"]} LIMIT 20;">{t["name"]}</button></li>' for t in schema)
    body = (f'<div class="wrap"><header class="page-head"><h1>SQL playground</h1><p class="lede">A free editor on the full Brightcart database. Unlike lesson editors, changes you make here '
            f'(new tables, updates) persist until you press Reset database or reload the page.</p></header>'
            f'<div class="pg-grid"><aside class="pg-tables" aria-label="Tables"><h2>Tables</h2><p>Select a table to preview it.</p><ul class="chip-list">{tables}</ul>'
            f'<p><a href="reference/datasets.html">Full schema</a></p></aside>'
            f'<figure class="sql-run pg-editor" data-kind="playground"><figcaption><span class="lang">SQL</span><span class="cap">Playground</span></figcaption>'
            f'{editor_html(Ctx("playground"), "-- Write any SQLite query. Ctrl+Enter (Cmd+Enter on Mac) runs it.\nSELECT category, COUNT(*) AS products, ROUND(AVG(unit_price)) AS avg_price\nFROM products\nGROUP BY category\nORDER BY products DESC;", "SQL playground editor")}'
            f'<div class="ed-bar"><button type="button" class="btn btn-run" data-act="run">Run <kbd>Ctrl Enter</kbd></button><button type="button" class="btn btn-quiet" data-act="reset-db">Reset database</button>'
            f'<button type="button" class="btn btn-quiet" data-act="csv">Download result as CSV</button><span class="ed-status" role="status" aria-live="polite"></span></div><div class="ed-out"></div></figure></div></div>')
    write("playground.html", page("playground.html", "SQL playground", body, "Run any SQL query in your browser on the Brightcart practice database: sales, HR, web events, subscriptions and finance.",
                                  section="playground.html", scripts=["assets/js/sqlcheck.js", "assets/js/sqlrunner.js"]))
    # search
    body = ('<div class="wrap narrow"><header class="page-head"><h1>Search the course</h1></header>'
            '<form class="search-form" role="search" onsubmit="return false"><label for="q" class="sr-only">Search lessons, interview questions and terms</label>'
            '<input id="q" type="search" placeholder="Try: window function, LEFT JOIN, cohort" autocomplete="off"></form>'
            '<p id="search-status" class="search-status" role="status" aria-live="polite"></p><ol id="results" class="results"></ol></div>')
    write("search.html", page("search.html", "Search", body, "Search every lesson, case study, interview question and glossary term in the SQL for Data Analysts course.",
                              scripts=["assets/js/search-index.js", "assets/js/search.js"]))
    # certificate
    body = ('<div class="wrap narrow"><header class="page-head"><h1>Certificate of completion</h1><p class="lede">Pass every module quiz (70% or more) and the final exam (75% or more), '
            'then generate your certificate here. It is created in your browser; nothing is sent anywhere.</p></header>'
            '<div id="cert-status" class="cert-status"></div>'
            '<form id="cert-form" class="cert-form" hidden onsubmit="return false"><label for="cert-name">Your name as it should appear</label>'
            '<input id="cert-name" type="text" maxlength="60" autocomplete="name"><button type="button" class="btn btn-primary" id="cert-make">Create certificate</button></form>'
            '<div id="cert-out" class="cert-out" hidden><canvas id="cert-canvas" width="1600" height="1130" role="img" aria-label="Your certificate"></canvas>'
            '<p><a class="btn btn-primary" id="cert-dl" href="#" download="sql-for-data-analysts-certificate.png">Download PNG</a> '
            '<button type="button" class="btn btn-ghost" id="cert-print">Print</button></p></div></div>')
    write("certificate/index.html", page("certificate/index.html", "Certificate", body, "Generate your certificate of completion for the SQL for Data Analysts course after passing all quizzes and the final exam.",
                                         scripts=["assets/js/learn.js", "assets/js/certificate.js"]))
    # about
    body = (f'<div class="wrap narrow"><article class="prose"><header class="page-head"><h1>About this course</h1><p class="lede">A free, open course that takes you from no SQL to the level '
            f'expected in data analyst interviews and on the job.</p></header>'
            f'<h2>How it is built</h2><p>The site is plain HTML, CSS and JavaScript hosted on GitHub Pages. The SQL editors use <a href="https://github.com/sql-js/sql.js">sql.js</a>, '
            f'SQLite compiled to WebAssembly, served from this site, so queries run on your device and nothing you type is sent anywhere.</p>'
            f'<h2>Your progress</h2><p>Completed lessons, exercise results, quiz scores and your review schedule are saved in your browser\'s local storage. Clearing site data resets them. '
            f'<button type="button" class="link-btn" id="export-progress">Export progress</button> · <label class="link-btn" for="import-progress">Import progress</label> '
            f'<input type="file" id="import-progress" accept="application/json" class="sr-only"> · <button type="button" class="link-btn" id="reset-progress">Reset progress</button></p>'
            f'<p id="progress-msg" role="status" aria-live="polite"></p>'
            f'<h2>The data</h2><p>Brightcart is a fictional Indian retailer. Its customers, employees and transactions are generated by a seeded script, so the numbers are realistic but '
            f'nobody in them is real. See <a href="reference/datasets.html">the datasets</a>.</p>'
            f'<h2>Licence</h2><p>Code: MIT License. Lesson text, exercises and datasets: Creative Commons Attribution 4.0 (CC BY 4.0). Fonts: Source Sans 3, Fraunces and JetBrains Mono under the SIL Open Font License. sql.js: MIT License.</p>'
            f'<h2>Found a mistake?</h2><p>Open an issue on <a href="{REPO_URL}/issues">GitHub</a>.</p></article></div>')
    write("about.html", page("about.html", "About", body, "About the SQL for Data Analysts course: how it works, where your progress is stored, the fictional data and licences.",
                             scripts=["assets/js/learn.js"]))


def build_css():
    css = "".join(open(os.path.join(ROOT, "assets/css", n), encoding="utf-8").read() + "\n" for n in ("_fonts.css", "_main.css"))
    open(os.path.join(ROOT, "assets/css/site.css"), "w", encoding="utf-8").write("/* Generated by tools/build.py from _fonts.css and _main.css */\n" + css)


def main():
    build_css()
    schema = json.load(open(os.path.join(HERE, "schema.json")))
    for d in ("course", "interview", "projects", "reference", "exam", "certificate"):
        shutil.rmtree(os.path.join(ROOT, d), ignore_errors=True)
    mods = load_curriculum()
    n_l, n_ex = build_course(mods)
    n_iq = build_interview()
    n_proj = build_projects()
    build_reference(schema)
    n_mcq, n_sql = build_exam()
    n_ex_all = n_ex
    stats = {"mods": mods, "lessons": n_l, "exercises": n_ex_all, "interview": n_iq, "projects": n_proj}
    build_misc(stats, schema)
    with open(os.path.join(ROOT, "assets/js/search-index.js"), "w") as f:
        f.write("window.SEARCH_INDEX=" + json.dumps(SEARCH, ensure_ascii=False, separators=(",", ":")) + ";\n")
    with open(os.path.join(ROOT, "assets/js/schema-data.js"), "w") as f:
        f.write("window.SCHEMA=" + json.dumps([{"n": t["name"], "d": t["description"], "r": t["rows"], "c": [[c["name"], c["type"]] for c in t["columns"]]} for t in schema],
                                              separators=(",", ":")) + ";\n")
    urls = sorted(set(PAGES))
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in urls:
        loc = SITE_URL + (u[:-10] if u.endswith("index.html") else u)
        sm.append(f"  <url><loc>{loc}</loc><lastmod>{TODAY}</lastmod></url>")
    sm.append("</urlset>")
    open(os.path.join(ROOT, "sitemap.xml"), "w").write("\n".join(sm) + "\n")
    open(os.path.join(ROOT, ".nojekyll"), "w").write("")
    n_iq_ex = 0
    st = {"modules": len(mods), "lessons": n_l, "lesson_exercises": n_ex, "interview_questions": n_iq, "projects": n_proj,
          "exam_mcq": n_mcq, "exam_sql": n_sql, "quiz_questions": sum(len(m["quiz_blocks"]) for m in mods), "pages": len(urls) + 1,
          "self_checks": sum(1 for m in mods for l in m["lessons"] for b in l["blocks"] if b["kind"] == "check")}
    json.dump(st, open(os.path.join(HERE, "site_stats.json"), "w"), indent=1)
    print(json.dumps(st))


if __name__ == "__main__":
    main()
