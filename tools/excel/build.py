"""Static site generator for the Excel track of the Data Analyst Course (same engine as the Power BI track).

The published site is plain HTML/CSS/JS and needs no build step to run. This script only
regenerates the HTML from the Markdown sources in tools/content. Requires: pip install markdown

    python tools/gen_data.py   # datasets + dashboard aggregates (deterministic)
    python tools/build.py      # all HTML pages, search index, sitemap
"""
import html, json, os, re, sys, csv, shutil
from datetime import date
import markdown

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
ROOT = os.path.join(REPO, "excel")
sys.path.insert(0, HERE)
import examples  # noqa: E402  worked examples with results computed in Python
CONTENT = os.path.join(HERE, "content")
BASE_URL = "https://aicodedecode.github.io/data-analyst-course/"
SITE_URL = BASE_URL + "excel/"
CREDIT = "Harsh Vardhan Singh (Paytm) and Abhit Tomar"
REPO_URL = "https://github.com/aicodedecode/data-analyst-course"
SITE_NAME = "Excel for Data Analysts"
TODAY = date.today().isoformat()
PASS = 70

esc = lambda s: html.escape(str(s), quote=True)

# =====================================================================  highlighter
KW = {
    "dax": set("VAR RETURN DEFINE EVALUATE MEASURE COLUMN TABLE ORDER BY ASC DESC START AT IN NOT AND OR TRUE FALSE FUNCTION".split()),
    "m": set("let in each if then else try otherwise and or not type meta null true false as is section shared error catch".split()),
    "sql": set("""SELECT FROM WHERE GROUP BY HAVING ORDER JOIN LEFT RIGHT INNER FULL OUTER ON AS AND OR NOT IN IS NULL CASE WHEN THEN ELSE END
               DISTINCT TOP LIMIT OVER PARTITION ROWS RANGE BETWEEN UNBOUNDED PRECEDING FOLLOWING CURRENT ROW WITH UNION ALL INSERT INTO VALUES
               UPDATE SET DELETE CREATE VIEW TABLE DESC ASC LIKE EXISTS CROSS APPLY OFFSET FETCH NEXT ONLY INT VARCHAR DATE DECIMAL PRIMARY KEY
               FOREIGN REFERENCES INTERSECT EXCEPT ANY""".split()),
    "python": set("import from as def return if elif else for while in not and or is None True False with try except class lambda pass break continue print".split()),
    "tmdl": set("table column measure partition relationship role model database expression annotation hierarchy level calculationGroup calculationItem".split()),
}
TMDL_PROPS = set("dataType formatString lineageTag sourceColumn summarizeBy mode source fromColumn toColumn crossFilteringBehavior isHidden displayFolder modelPermission filterExpression".split())

def _tok(cls, s):
    return f'<span class="tok-{cls}">{esc(s)}</span>' if cls else esc(s)

def highlight(code, lang):
    lang = (lang or "").lower()
    if lang in ("powerquery", "pq", "m"):
        lang = "m"
    if lang in ("excel", "formula", "xl"):
        pat = re.compile(r'(?P<str>"(?:[^"]|"")*")|(?P<col>\$?[A-Z]{1,3}\$?\d+(?::\$?[A-Z]{1,3}\$?\d+)?#?|\[[^\]\n]+\])|(?P<num>\b\d+(?:\.\d+)?%?)|(?P<id>[A-Za-z_][A-Za-z0-9_.]*)')
        out, pos = [], 0
        for m in pat.finditer(code):
            out.append(esc(code[pos:m.start()]))
            k, v = m.lastgroup, m.group(0)
            if k == "id":
                k = "fn" if code[m.end():m.end() + 1] == "(" else ("kw" if v.upper() in ("TRUE", "FALSE") else None)
            out.append(_tok(k, v))
            pos = m.end()
        out.append(esc(code[pos:]))
        return "".join(out)
    if lang in ("text", "plaintext", "txt", "csv", "bash", "shell", "", "markdown", "md", "yaml", "powershell"):
        return esc(code)
    if lang == "dax":
        pat = re.compile(r'(?P<com>//[^\n]*|--[^\n]*|/\*[\s\S]*?\*/)|(?P<str>"(?:[^"]|"")*")|(?P<tbl>\'(?:[^\']|\'\')+\')|(?P<col>\[[^\]\n]+\])|(?P<num>\b\d+(?:\.\d+)?\b)|(?P<id>[A-Za-z_][A-Za-z0-9_.]*)')
    elif lang == "m":
        pat = re.compile(r'(?P<com>//[^\n]*|/\*[\s\S]*?\*/)|(?P<qid>#"(?:[^"]|"")*")|(?P<str>"(?:[^"]|"")*")|(?P<hash>#[a-z]+)|(?P<col>\[[^\]\n]+\])|(?P<num>\b\d+(?:\.\d+)?\b)|(?P<id>[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*)')
    elif lang == "sql":
        pat = re.compile(r'(?P<com>--[^\n]*|/\*[\s\S]*?\*/)|(?P<str>\'(?:[^\']|\'\')*\')|(?P<col>\[[^\]\n]+\])|(?P<num>\b\d+(?:\.\d+)?\b)|(?P<id>[A-Za-z_][A-Za-z0-9_]*)')
    elif lang == "python":
        pat = re.compile(r'(?P<com>#[^\n]*)|(?P<str>"""[\s\S]*?"""|\'\'\'[\s\S]*?\'\'\'|f?"(?:[^"\\\n]|\\.)*"|f?\'(?:[^\'\\\n]|\\.)*\')|(?P<num>\b\d+(?:\.\d+)?\b)|(?P<id>[A-Za-z_][A-Za-z0-9_]*)')
    elif lang == "json":
        pat = re.compile(r'(?P<str>"(?:[^"\\]|\\.)*")|(?P<num>-?\b\d+(?:\.\d+)?\b)|(?P<id>true|false|null)')
    elif lang == "tmdl":
        pat = re.compile(r'(?P<com>///[^\n]*|//[^\n]*)|(?P<str>"(?:[^"]|"")*")|(?P<tbl>\'(?:[^\']|\'\')+\')|(?P<col>\[[^\]\n]+\])|(?P<num>\b\d+(?:\.\d+)?\b)|(?P<id>[A-Za-z_][A-Za-z0-9_.]*)')
    else:
        return esc(code)
    out, pos = [], 0
    for m in pat.finditer(code):
        out.append(esc(code[pos:m.start()]))
        kind, val = m.lastgroup, m.group(0)
        rest = code[m.end():m.end() + 40]
        if kind == "id":
            nxt = rest.lstrip(" ")
            if lang == "json":
                cls = "kw"
            elif lang == "dax":
                if nxt.startswith("("):
                    cls = "fn"
                elif val.upper() in KW["dax"]:
                    cls = "kw"
                elif nxt.startswith("[") and not rest.startswith(" "):
                    cls = "tbl"
                else:
                    cls = None
            elif lang == "m":
                if nxt.startswith("(") or ("." in val and val[0].isupper()):
                    cls = "fn"
                elif val in KW["m"]:
                    cls = "kw"
                else:
                    cls = None
            elif lang == "sql":
                cls = "kw" if val.upper() in KW["sql"] else ("fn" if nxt.startswith("(") else None)
            elif lang == "python":
                cls = "kw" if val in KW["python"] else ("fn" if nxt.startswith("(") else None)
            elif lang == "tmdl":
                cls = "kw" if val in KW["tmdl"] else ("fn" if val in TMDL_PROPS or nxt.startswith("(") else None)
            else:
                cls = None
        elif kind == "qid":
            cls = "col"
        elif kind == "hash":
            cls = "fn" if code[m.end():m.end() + 1] == "(" else "kw"
        elif kind == "str" and lang == "json":
            cls = "col" if code[m.end():].lstrip().startswith(":") else "str"
        else:
            cls = kind
        out.append(_tok(cls, val))
        pos = m.end()
    out.append(esc(code[pos:]))
    return "".join(out)

LANG_LABEL = {"excel": "Excel formula", "formula": "Excel formula", "dax": "DAX", "m": "Power Query M", "powerquery": "Power Query M", "sql": "SQL", "python": "Python", "json": "JSON",
              "tmdl": "TMDL", "text": "Text", "csv": "CSV", "bash": "Shell", "markdown": "Markdown", "yaml": "YAML", "powershell": "PowerShell"}

def code_block(code, lang):
    lang = (lang or "text").lower()
    label = LANG_LABEL.get(lang, lang.upper())
    cls = "m" if lang in ("powerquery", "pq") else lang
    return (f'<div class="code-block"><span class="code-lang" aria-hidden="true">{esc(label)}</span>'
            f'<pre tabindex="0"><code class="language-{esc(cls)}" translate="no">{highlight(code, lang)}</code></pre></div>')

# =====================================================================  markdown
FENCE = re.compile(r"^(?P<indent>[ \t]*)```(?P<lang>[\w+-]*)[^\n]*\n(?P<code>.*?)^(?P=indent)```[ \t]*$", re.S | re.M)
CALLOUT = re.compile(r"^:::(?P<kind>tip|note|warning|mistake|exam|example)(?:[ \t]+(?P<title>[^\n]*))?\n(?P<body>.*?)^:::[ \t]*$", re.S | re.M)
SOLUTION = re.compile(r"^\+\+\+(?:[ \t]+(?P<title>[^\n]*))?\n(?P<body>.*?)^\+\+\+[ \t]*$", re.S | re.M)
CALLOUT_TITLES = {"tip": "Tip", "note": "Note", "warning": "Watch out", "mistake": "Common mistake", "exam": "Exam focus", "example": "Worked example"}
CALLOUT_ICON = {"tip": "→", "note": "i", "warning": "!", "mistake": "!", "exam": "◆", "example": "="}

class Renderer:
    def __init__(self):
        self.md = markdown.Markdown(extensions=["tables", "md_in_html", "smarty", "toc", "sane_lists", "attr_list", "def_list"],
                                    extension_configs={"toc": {"toc_depth": "2-3", "permalink": False}})

    def render(self, text, root, tokens=None):
        blocks = []
        def stash(htm):
            blocks.append(htm)
            return f"\n\nXBLOCKX{len(blocks) - 1}XBLOCKX\n\n"
        def fence(m):
            code = m.group("code")
            ind = m.group("indent")
            if ind:
                code = "\n".join(l[len(ind):] if l.startswith(ind) else l for l in code.split("\n"))
            return ind + stash(code_block(code.rstrip("\n"), m.group("lang"))).strip() + "\n"
        text = FENCE.sub(fence, text)
        def callout(m):
            kind = m.group("kind")
            label = CALLOUT_TITLES[kind]
            title = (m.group("title") or "").strip()
            if title.lower().startswith(label.lower()):
                title = title[len(label):].lstrip(" :").strip()
            extra = f'<span class="co-title">{esc(title)}</span>' if title else ""
            head = f'<p class="callout-title co-head"><span class="co-icon" aria-hidden="true">{CALLOUT_ICON[kind]}</span><span class="co-kind">{esc(label)}</span>{extra}</p>'
            return f'<div class="callout callout-{kind}" markdown="1">\n{head}\n\n{m.group("body")}\n</div>\n'
        text = CALLOUT.sub(callout, text)
        def sol(m):
            title = (m.group("title") or "Show solution").strip()
            return f'<details markdown="1">\n<summary>{esc(title)}</summary>\n\n{m.group("body")}\n</details>\n'
        text = SOLUTION.sub(sol, text)
        text = text.replace("](@/", f"]({root}").replace('href="@/', f'href="{root}').replace('src="@/', f'src="{root}')
        self.md.reset()
        out = self.md.convert(text)
        toc = self.md.toc_tokens
        def unstash(m):
            return blocks[int(m.group(1))]
        out = re.sub(r"<p>\s*XBLOCKX(\d+)XBLOCKX\s*</p>", unstash, out)
        out = re.sub(r"XBLOCKX(\d+)XBLOCKX", unstash, out)
        n = [0]
        def wrap(m):
            n[0] += 1
            return f'<div class="table-wrap" role="region" tabindex="0" aria-label="Table {n[0]} (scrolls sideways on small screens)"><table>'
        out = re.sub(r"<table>", wrap, out)
        out = out.replace("</table>", "</table></div>")
        out = out.replace('<figure class="diagram">', '<figure class="diagram" tabindex="0">')
        if tokens:
            for k, v in tokens.items():
                out = out.replace(f"<p>{{{{{k}}}}}</p>", v).replace(f"{{{{{k}}}}}", v)
        return out, toc

R = Renderer()

def plain(htm):
    t = re.sub(r"<(script|style)[\s\S]*?</\1>", " ", htm)
    t = re.sub(r"<svg[\s\S]*?</svg>", " ", t)
    t = re.sub(r"<[^>]+>", " ", t)
    t = html.unescape(t)
    return re.sub(r"\s+", " ", t).strip()

def inline_md(s, root="./", smart=True):
    s = s.replace("](@/", f"]({root}")
    if s.startswith("#"):
        s = "\\" + s  # "#N/A" is an Excel error, not a heading
    out = markdown.markdown(s, extensions=["smarty"] if smart else [])
    out = re.sub(r"^<p>|</p>$", "", out.strip())
    return out

# =====================================================================  content parsing
def parse_quiz(text, root="./"):
    qs, cur = [], None
    for raw in text.split("\n"):
        line = raw.rstrip()
        if line.startswith("Q:"):
            if cur: qs.append(cur)
            cur = {"q": line[2:].strip(), "options": [], "answer": [], "explain": "", "domain": ""}
        elif cur is None:
            continue
        elif line.startswith("D:"):
            cur["domain"] = line[2:].strip()
        elif line.startswith("* "):
            cur["answer"].append(len(cur["options"])); cur["options"].append(line[2:].strip())
        elif line.startswith("- "):
            cur["options"].append(line[2:].strip())
        elif line.startswith("E:"):
            cur["explain"] = line[2:].strip()
        elif line.strip() and cur["explain"]:
            cur["explain"] += " " + line.strip()
    if cur: qs.append(cur)
    for q in qs:
        assert q["answer"], f"question without answer: {q['q']}"
        assert len(q["options"]) >= 2, f"question with <2 options: {q['q']}"
        assert q["explain"], f"question without explanation: {q['q']}"
        q["q"] = inline_md(q["q"], root, False); q["explain"] = inline_md(q["explain"], root, False)
        q["options"] = [inline_md(o, root, False) for o in q["options"]]
    return qs

def parse_module(path):
    txt = open(path, encoding="utf-8").read()
    parts = re.split(r"^@(module|lesson|quiz)\b", txt, flags=re.M)
    mod, lessons, quiz_txt = None, [], ""
    i = 1
    while i < len(parts):
        kind, body = parts[i], parts[i + 1]
        i += 2
        if kind == "module":
            head, _, rest = body.partition("\n")
            meta = {"slug": head.strip()}
            for line in rest.split("\n"):
                if ":" in line and not line.startswith(" "):
                    k, v = line.split(":", 1); meta[k.strip()] = v.strip()
            mod = meta
        elif kind == "lesson":
            head, _, rest = body.partition("\n")
            slug, title, mins = [x.strip() for x in head.split("|")]
            summary = ""
            if rest.startswith("summary:"):
                summary, _, rest = rest.partition("\n")
                summary = summary[len("summary:"):].strip()
            lessons.append({"slug": slug, "title": title, "minutes": int(mins), "summary": summary, "md": rest})
        else:
            quiz_txt = body
    mod["lessons"] = lessons
    mod["quiz_txt"] = quiz_txt
    return mod

def parse_frontmatter(path):
    txt = open(path, encoding="utf-8").read()
    meta = {}
    if txt.startswith("---\n"):
        fm, _, txt = txt[4:].partition("\n---\n")
        for line in fm.split("\n"):
            if ":" in line:
                k, v = line.split(":", 1); meta[k.strip()] = v.strip()
    return meta, txt

# ---------------------------------------------------------------------  learning layer
LEARN_KEYS = ("why", "goals", "hint", "mistake", "faded", "answer")

def parse_learning(path, root="../../"):
    """tools/content/learning/mNN.txt: per-lesson objectives, job hook, hint, common mistake,
    faded example and 2-3 self-check questions (quiz format)."""
    out = {}
    if not os.path.exists(path):
        return out
    txt = open(path, encoding="utf-8").read()
    for chunk in re.split(r"^@@[ \t]+", txt, flags=re.M)[1:]:
        slug, _, body = chunk.partition("\n")
        slug = slug.strip()
        qpos = re.search(r"^Q:", body, flags=re.M)
        head, checks = (body[:qpos.start()], body[qpos.start():]) if qpos else (body, "")
        d, key = {}, None
        for line in head.split("\n"):
            m = re.match(r"^(why|goals|hint|mistake|faded|answer):[ \t]?(.*)$", line)
            if m:
                key = m.group(1); d[key] = m.group(2)
            elif key:
                d[key] += "\n" + line
        d = {k: v.strip() for k, v in d.items()}
        rec = {"why": d.get("why", ""), "goals": [g.strip() for g in d.get("goals", "").split("|") if g.strip()],
               "hint": d.get("hint", ""), "mistake": None, "faded": None,
               "checks": parse_quiz(checks, root) if checks.strip() else []}
        if d.get("mistake"):
            t, _, b = d["mistake"].partition("::")
            rec["mistake"] = (t.strip(), b.strip())
        if d.get("faded"):
            rec["faded"] = (d["faded"], d.get("answer", ""))
        for q in rec["checks"]:
            assert len(q["answer"]) == 1, f"{slug}: self-check questions must have one answer: {q['q']}"
        assert rec["why"] and rec["goals"] and rec["hint"] and 2 <= len(rec["checks"]) <= 3, f"incomplete learning data for {slug}"
        out[slug] = rec
    return out

def inject_learning(md, rec):
    """Put the common-mistake box and the faded example before the lesson's exercise
    (worked example, then faded example, then practice)."""
    if not rec:
        return md
    add = ""
    if rec["mistake"]:
        t, b = rec["mistake"]
        add += f"\n:::mistake Common mistake: {t}\n{b}\n:::\n"
    if rec["faded"]:
        faded, answer = rec["faded"]
        instr, _, f_code = faded.partition("\n")
        a_text, _, a_code = answer.partition("\n")
        add += (f"\n## Your turn: finish it\n\n{instr} Replace each `___`, then compare with the completed version.\n\n{f_code.strip()}\n\n"
                f"+++ Show the completed version\n{a_text}\n\n{a_code.strip()}\n+++\n")
    m = re.search(r"^## Exercise", md, flags=re.M)
    return (md[:m.start()] + add.lstrip("\n") + "\n" + md[m.start():]) if m else (md.rstrip() + "\n" + add)

FORUM = "https://techcommunity.microsoft.com/category/microsoft365/discussions/excelgeneral"
REDDIT = "https://www.reddit.com/r/excel/"

def checks_html(lesson_id, rec, root):
    qs = rec["checks"]
    items = []
    for qi, q in enumerate(qs):
        opts = "".join(
            f'<label class="opt" for="ck-{qi}-{oi}"><input type="radio" id="ck-{qi}-{oi}" name="ck-{qi}" value="{oi}"><span class="opt-text">{o}</span><span class="opt-flag" aria-hidden="true"></span></label>'
            for oi, o in enumerate(q["options"]))
        items.append(f'<div class="q-card check" data-q="{qi}"><fieldset><legend><span class="q-num">{qi + 1}.</span>{q["q"]}</legend>{opts}</fieldset><div class="q-explain" hidden></div></div>')
    data = json.dumps([{"a": q["answer"][0], "e": q["explain"]} for q in qs], ensure_ascii=False).replace("</", "<\\/")
    return f"""<section class="checks" id="check-yourself" aria-labelledby="checks-title" data-checks="{lesson_id}">
<h2 id="checks-title">Check yourself</h2>
<p class="checks-intro">Answer from memory, without scrolling up. Each answer is checked straight away. These questions come back in your <a href="{root}#review">Review today</a> list after 1, 3, 7 and 14 days.</p>
<noscript><p>The quick checks need JavaScript.</p></noscript>
{''.join(items)}
<div class="checks-foot"><p class="checks-summary" role="status" aria-live="polite"></p><button type="button" class="btn btn-ghost checks-reset" hidden>Try these again</button></div>
<script type="application/json" class="checks-data">{data}</script>
</section>"""

def stuck_html(rec, root):
    return f"""<details class="stuck" id="stuck">
<summary>Stuck? How to get moving again</summary>
<div class="stuck-body">
<p><strong>Hint for this lesson:</strong> {inline_md(rec["hint"], root)}</p>
<ol>
<li>Go back to the worked example, open the course sample files and type it yourself in Excel. Copying by hand shows you exactly where you get lost.</li>
<li>Look up any word you are unsure of in the <a href="{root}reference/glossary.html">glossary</a>, or a function in the <a href="{root}reference/functions.html">function cheat sheet</a>.</li>
<li>Take a ten-minute break, then try once more. Most people need two or three attempts at a new function; the attempt that fails is part of how it sticks.</li>
</ol>
<p><strong>Still stuck? Ask people who use Excel every day:</strong></p>
<ul>
<li><a href="{FORUM}">Microsoft Tech Community, Excel</a>: the official forum, answered by experienced users and Microsoft staff.</li>
<li><a href="{REDDIT}">r/excel on Reddit</a>: fast answers; mark your post solved when it is.</li>
</ul>
<p class="muted">To get a fast answer, say what you want to calculate, paste the formula you tried, and describe what you expected and what you got. Share a few rows of made-up data, never real company data.</p>
</div>
</details>"""

def brief_html(rec, root):
    goals = "".join(f"<li>{inline_md(g, root)}</li>" for g in rec["goals"])
    return f"""<section class="brief" aria-label="Lesson overview">
<div class="brief-why job"><h2 class="brief-h job-label">On the job</h2><p>{inline_md(rec["why"], root)}</p></div>
<div class="brief-goals objectives"><h2 class="brief-h obj-h">By the end you can</h2><ul>{goals}</ul></div>
</section>"""

ONBOARD_QS = [
    ("excel", "How comfortable are you with Excel?", ["I rarely use it", "Formulas and sorting", "Pivot tables and lookups"]),
    ("pbi", "Lookups like VLOOKUP or XLOOKUP?", ["Never used them", "VLOOKUP now and then", "XLOOKUP and INDEX/MATCH"]),
    ("dax", "Dynamic arrays and Power Query?", ["New to both", "Tried one of them", "Use both regularly"]),
    ("goal", "What is your main goal?", ["My first analyst job", "Pass an employer Excel test", "Use it in my current job"]),
    ("hours", "Time you can give each week?", ["3 to 5 hours", "6 to 10 hours", "More than 10 hours"]),
]

def onboard_html(prefix, heading_level=2):
    h = f"h{heading_level}"
    fs = []
    for qi, (key, label, opts) in enumerate(ONBOARD_QS, 1):
        radios = "".join(f'<label class="seg"><input type="radio" name="{prefix}-{key}" value="{oi}"><span>{esc(o)}</span></label>' for oi, o in enumerate(opts))
        fs.append(f'<fieldset class="ob-q" data-key="{key}"><legend>{qi}. {esc(label)}</legend><div class="seg-row">{radios}</div></fieldset>')
    return f"""<section class="onboard" aria-labelledby="{prefix}-title" data-onboard="{prefix}">
<{h} id="{prefix}-title" class="onboard-title">Find your starting point</{h}>
<p class="onboard-intro">Five quick questions. You get a suggested first module and a weekly pace you can keep. Your answers stay in this browser.</p>
<form class="ob-form" novalidate>
{''.join(fs)}
<p class="ob-error" role="alert"></p>
<div class="btn-row"><button type="submit" class="btn btn-primary">Show my starting point</button></div>
</form>
<div class="ob-result" hidden tabindex="-1"></div>
<noscript><p>The starting-point check needs JavaScript. Without it, begin with <a href="@/course/00-start-here/">module 0</a>.</p></noscript>
</section>"""

def review_html():
    return """<section class="review" id="review" aria-labelledby="review-title" data-review>
<div class="review-head"><h2 id="review-title">Review today</h2><p class="review-status" role="status" aria-live="polite">Loading your review questions…</p></div>
<div class="review-layout"><div class="review-body"></div><dl class="review-counts" aria-label="Review schedule"></dl></div>
</section>"""

# =====================================================================  layout
ICON_SEARCH = '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/></svg>'
ICON_SUN = '<svg class="sun" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"><circle cx="12" cy="12" r="4.5"/><path d="M12 2v2.5M12 19.5V22M2 12h2.5M19.5 12H22M4.9 4.9l1.8 1.8M17.3 17.3l1.8 1.8M4.9 19.1l1.8-1.8M17.3 6.7l1.8-1.8"/></svg>'
ICON_MOON = '<svg class="moon" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linejoin="round"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8Z"/></svg>'
ICON_MENU = '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"><path d="M4 7h16M4 12h16M4 17h16"/></svg>'
# Same chip as the SQL course's ">_" mark: a dark code-coloured tile; here three rising bars, the tallest in Power BI yellow.
BRAND_MARK_PBI = ('<span class="brand-mark" aria-hidden="true"><svg viewBox="0 0 20 20"><rect x="2" y="11" width="4" height="7" rx="1" fill="#e8e3d7"/>'
              '<rect x="8" y="7" width="4" height="11" rx="1" fill="#e8e3d7"/><rect x="14" y="2" width="4" height="16" rx="1" fill="#f2c811"/></svg></span>')

GLOBAL_NAV = [("Learning path", "", "home"), ("Excel", "excel/", "excel"), ("SQL", "sql/", "sql"), ("Power BI", "powerbi/", "powerbi"),
              ("Glossary", "glossary.html", "glossary"), ("Certificate", "certificate/", "certificate")]
NAV = [("Course", "course/", "course"), ("Projects", "projects/", "projects"), ("Final exam", "exam/", "exam"),
       ("Interview prep", "interview.html", "interview"), ("Reference", "reference/", "reference")]

BRAND_MARK = ('<span class="brand-mark" aria-hidden="true"><svg viewBox="0 0 20 20"><rect x="2" y="2" width="16" height="16" rx="2" fill="none" stroke="#e8e3d7" stroke-width="1.6"/>'
              '<path d="M2 8h16M2 13h16M8 2v16" stroke="#e8e3d7" stroke-width="1.4"/><rect x="8.7" y="8.7" width="8.6" height="3.6" fill="#5ec8bc"/></svg></span>')

def head(title, desc, path, root, extra=""):
    full = title if title == SITE_NAME else f"{title} | {SITE_NAME}"
    canon = SITE_URL + (path[:-10] if path.endswith("index.html") else path)
    return f"""<!doctype html>
<html lang="en" data-root="{root}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(full)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="author" content="{CREDIT}">
<link rel="canonical" href="{canon}">
<meta name="theme-color" content="#11161c">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{SITE_NAME}">
<meta property="og:title" content="{esc(full)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{canon}">
<meta property="og:image" content="{SITE_URL}assets/img/og-image.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{root}assets/img/favicon.svg" type="image/svg+xml">
<link rel="icon" href="{root}favicon.ico" sizes="32x32">
<link rel="apple-touch-icon" href="{root}assets/img/apple-touch-icon.png">
<link rel="preload" href="{root}assets/fonts/source-sans-3-normal-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="{root}assets/fonts/fraunces-normal-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{root}assets/css/site.css">
<script>(function(){{var d=document.documentElement;try{{var t=localStorage.getItem("dac-theme");if(t!=="dark"&&t!=="light"){{t=window.matchMedia&&window.matchMedia("(prefers-color-scheme: light)").matches?"light":"dark";}}d.setAttribute("data-theme",t);}}catch(e){{d.setAttribute("data-theme","dark");}}var r=false;try{{var p=JSON.parse(localStorage.getItem("xl-course-v1")||"{{}}"),l=JSON.parse(localStorage.getItem("xl-learn-v1")||"{{}}");r=!!((p.done&&Object.keys(p.done).length)||(p.quiz&&Object.keys(p.quiz).length)||l.plan||(l.review&&Object.keys(l.review).length));}}catch(e){{}}d.setAttribute("data-learner",r?"returning":"new");}})();</script>
{extra}</head>"""

def header(root, active):
    site = root + "../"
    links = "".join(f'<li><a href="{site}{u}"{" aria-current=\"true\"" if key == "excel" else ""}>{esc(n)}</a></li>' for n, u, key in GLOBAL_NAV)
    mlinks = "".join(f'<li><a href="{site}{u}">{esc(n)}</a></li>' for n, u, key in GLOBAL_NAV)
    tlinks = "".join(f'<li><a href="{root}{u}"{" aria-current=\"true\"" if key == active else ""}>{esc(n)}</a></li>' for n, u, key in NAV)
    return f"""<a class="skip-link" href="#main">Skip to content</a>
<header class="site-header">
<div class="header-inner">
<a class="brand" href="{site}">{BRAND_MARK}<span class="brand-name">Data Analyst Course</span></a>
<nav class="main-nav" aria-label="Main"><ul>{links}</ul></nav>
<div class="header-tools">
<form class="search-form" role="search" aria-label="Site search" action="{site}search.html" method="get">
<label class="sr-only" for="site-search">Search the course</label>
{ICON_SEARCH}<input id="site-search" type="search" name="q" placeholder="Search…" autocomplete="off" spellcheck="false">
</form>
<a class="icon-btn search-link" href="{site}search.html" aria-label="Search the course">{ICON_SEARCH}</a>
<button type="button" class="icon-btn theme-toggle" aria-label="Dark theme" aria-pressed="false">{ICON_SUN}{ICON_MOON}</button>
<button type="button" class="icon-btn nav-toggle" aria-label="Menu" aria-expanded="false" aria-controls="mobile-nav">{ICON_MENU}</button>
</div>
</div>
</header>
<nav id="mobile-nav" class="mobile-nav" aria-label="Mobile" hidden>
<form class="mobile-search" role="search" aria-label="Mobile site search" action="{site}search.html" method="get">
<label class="sr-only" for="mobile-search-input">Search the course</label>
<input id="mobile-search-input" type="search" name="q" placeholder="Search lessons…" autocomplete="off" spellcheck="false">
<button class="btn btn-primary" type="submit">Search</button>
</form>
<ul>{mlinks}</ul>
</nav>
<nav class="track-bar" aria-label="Excel track"><div class="tb-in"><a class="tb-name" href="{root}">Excel track</a><ul>{tlinks}</ul></div></nav>"""

def footer(root):
    return f"""<footer class="site-footer">
<div class="footer-inner">
<div class="foot-about"><p><strong>Data Analyst Course</strong>: Excel, SQL, Power BI and career prep, free from beginner to job-ready. This is the {SITE_NAME} track. Code under the MIT License, lessons under CC BY 4.0.</p>
<p class="credit">Created by <strong>Harsh Vardhan Singh</strong> (Paytm) and <strong>Abhit Tomar</strong>. <a href="{root}../about.html">About the creators</a></p><p>Not affiliated with or endorsed by Microsoft; Excel is a Microsoft trademark. Your progress is stored only in this browser.</p></div>
<nav aria-label="Footer"><ul>
<li><a href="{root}course/">Curriculum</a></li><li><a href="{root}projects/">Portfolio projects</a></li><li><a href="{root}exam/">Final exam</a></li>
<li><a href="{root}certificate/">Certificate</a></li><li><a href="{root}interview.html">Interview prep</a></li><li><a href="{root}reference/glossary.html">Glossary</a></li>
<li><a href="{root}reference/functions.html">Function cheat sheet</a></li><li><a href="{root}reference/shortcuts.html">Shortcuts</a></li>
<li><a href="{REPO_URL}">Source on GitHub</a></li>
</ul></nav>
</div>
</footer>
<div id="live-region" class="sr-only" aria-live="polite"></div>"""

def scripts(root, extra=()):
    base = [f"{root}assets/js/course-data.js", f"{root}assets/js/charts.js", f"{root}assets/js/app.js", f"{root}assets/js/learn.js"] + [f"{root}assets/js/{x}" for x in extra]
    return "\n".join(f'<script src="{s}"></script>' for s in base)

def page(path, title, desc, body, active="", body_attrs="", extra_js=(), head_extra=""):
    depth = path.count("/")
    root = "../" * depth if depth else "./"
    body = body.replace("@/", root) if "@/" in body else body
    htm = (head(title, desc, path, root, head_extra) + f"\n<body{body_attrs}>\n" + header(root, active) + "\n" + body + "\n" +
           footer(root) + "\n" + scripts(root, extra_js) + "\n</body>\n</html>\n")
    out = os.path.join(ROOT, path)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(htm)
    PAGES.append(path)
    return root

PAGES = []
SEARCH = []

# =====================================================================  build
def load_modules():
    files = sorted(f for f in os.listdir(CONTENT) if re.match(r"m\d\d-.*\.md$", f))
    mods = [parse_module(os.path.join(CONTENT, f)) for f in files]
    for m in mods:
        m["num"] = str(int(m["slug"][:2]))
        m["url"] = f"course/{m['slug']}/"
        for l in m["lessons"]:
            l["id"] = f"{m['slug']}/{l['slug']}"
            l["url"] = f"course/{m['slug']}/{l['slug']}.html"
        m["quiz_url"] = f"course/{m['slug']}/quiz.html"
        m["learning"] = parse_learning(os.path.join(CONTENT, "learning", f"m{m['slug'][:2]}.txt"))
        for l in m["lessons"]:
            l["learn"] = m["learning"].get(l["slug"])
            assert l["learn"], f"no learning data for {l['id']}"
    return mods

def _lesson_items(m, root, cur_lesson=None, cur_quiz=False, track=True):
    out = []
    for i, l in enumerate(m["lessons"], 1):
        cur = ' aria-current="page"' if l["id"] == cur_lesson else ""
        lid = f' data-lesson-id="{l["id"]}"' if track else ""
        out.append(f'<li><a href="{root}{l["url"]}"{lid}{cur}><span class="ls-n" aria-hidden="true">{i}</span><span>{esc(l["title"])}</span></a></li>')
    cur = ' aria-current="page"' if cur_quiz else ""
    out.append(f'<li><a href="{root}{m["quiz_url"]}" class="is-quiz"{cur}><span class="ls-n" aria-hidden="true">Q</span><span>Module quiz</span></a></li>')
    return "".join(out)

def sidebar(mods, root, cur_mod=None, cur_lesson=None, cur_quiz=False, toc=""):
    """Left column, as in the SQL course: the current module's lessons first (kicker, title, numbered list),
    then this page's contents, then every other module, folded away."""
    cm = next((m for m in mods if m["slug"] == cur_mod), None)
    head = ""
    if cm:
        head = f"""<div class="side-current">
<p class="ln-kicker">Module {cm["num"]}</p>
<a class="ln-title" href="{root}{cm["url"]}">{esc(cm["title"])}</a>
<p class="ln-prog"><span data-module-pct="{cm["slug"]}">0%</span> of this module done</p>
<ol class="side-lessons side-cur">{_lesson_items(cm, root, cur_lesson, cur_quiz)}</ol>
</div>"""
    items = []
    for m in mods:
        if cm is not None and m["slug"] == cm["slug"]:
            items.append(f'<li class="side-module is-current"><a class="side-mod-link" href="{root}{m["url"]}" aria-current="true"><span class="m-num">{m["num"]}</span><span>{esc(m["short"])}</span><span class="m-here">You are here</span></a></li>')
            continue
        items.append(f'<li class="side-module"><details><summary><span class="m-num">{m["num"]}</span><span>{esc(m["short"])}</span><span class="m-pct" data-module-pct="{m["slug"]}">0%</span></summary><ol class="side-lessons">{_lesson_items(m, root)}</ol></details></li>')
    return f"""<aside class="sidebar" aria-label="Course contents"><div class="side-inner">
{head}
{toc}
<details class="side-all"{"" if cm else " open"}>
<summary class="side-title">All modules<span class="side-overall"><span data-overall-pct>0%</span> done</span></summary>
<div class="bar side-bar" aria-hidden="true"><span data-overall-bar></span></div>
<ul class="side-modules">{''.join(items)}</ul>
<ul class="side-extra">
<li><a href="{root}course/">Curriculum overview</a></li>
<li><a href="{root}projects/">Portfolio projects</a></li>
<li><a href="{root}exam/">Final exam</a></li>
<li><a href="{root}certificate/">Certificate</a></li>
<li><a href="{root}reference/">Reference and cheat sheets</a></li>
</ul>
</details>
</div></aside>"""

def menu_btn(m):
    return (f'<button type="button" class="course-menu-btn" aria-expanded="false">' + ICON_MENU.replace('viewBox', 'width="18" height="18" viewBox')
            + f'<span class="ln-kicker">Module {m["num"]}</span><span class="ln-title">{esc(m["short"])}</span></button>')

def crumbs(items, root):
    lis = []
    for name, url in items:
        lis.append(f'<li><a href="{root}{url}">{esc(name)}</a></li>' if url is not None else f'<li><span aria-current="page">{esc(name)}</span></li>')
    return f'<nav class="crumbs" aria-label="Breadcrumb"><ol>{"".join(lis)}</ol></nav>'

def toc_html(toc):
    items = []
    for t in toc:
        items.append(f'<li><a href="#{t["id"]}">{esc(html.unescape(re.sub("<[^>]+>", "", t["name"])))}</a></li>')
    if len(items) < 2:
        return ""
    return f'<nav class="toc" aria-label="On this page"><p class="toc-title">On this page</p><ul>{"".join(items)}</ul></nav>'

def build_course(mods, tokens):
    flat = [(m, l) for m in mods for l in m["lessons"]]
    total_min = sum(l["minutes"] for m, l in flat)
    # lesson pages
    for idx, (m, l) in enumerate(flat):
        path = l["url"]
        root = "../../"
        rec = l["learn"]
        body_html, toc = R.render(inject_learning(l["md"], rec), root, tokens)
        toc = list(toc) + [{"id": "check-yourself", "name": "Check yourself"}, {"id": "stuck", "name": "Stuck?"}]
        prev_ = flat[idx - 1] if idx > 0 else None
        # after the last lesson of a module, "next" is the module quiz
        if idx + 1 < len(flat) and flat[idx + 1][0]["slug"] == m["slug"]:
            nxt = ("Next lesson", flat[idx + 1][1]["title"], flat[idx + 1][1]["url"])
        else:
            nxt = ("Next: module quiz", f"Module {m['num']} quiz", m["quiz_url"])
        if prev_ and prev_[0]["slug"] == m["slug"]:
            prv = ("Previous lesson", prev_[1]["title"], prev_[1]["url"])
        elif prev_:
            prv = ("Previous module quiz", f"Module {prev_[0]['num']} quiz", prev_[0]["quiz_url"])
        else:
            prv = None
        pos = m["lessons"].index(l) + 1
        pager = '<nav class="pager" aria-label="Lesson navigation">'
        if prv:
            pager += f'<a class="prev" href="{root}{prv[2]}" rel="prev"><span class="pg-dir">{prv[0]}</span><span class="pg-title">{esc(prv[1])}</span></a>'
        pager += f'<a class="next" href="{root}{nxt[2]}" rel="next"><span class="pg-dir">{nxt[0]}</span><span class="pg-title">{esc(nxt[1])}</span></a></nav>'
        main = f"""<div class="shell">
{sidebar(mods, root, m["slug"], l["id"], toc=toc_html(toc))}
<main id="main" tabindex="-1">
{menu_btn(m)}
{crumbs([("Course", "course/"), (f"Module {m['num']}: {m['short']}", m["url"]), (l["title"], None)], root)}
<div class="lesson-head">
<p class="lesson-meta kicker"><span>Module {m["num"]}</span><span>Lesson {pos} of {len(m["lessons"])}</span><span>{l["minutes"]} min</span><span class="done-badge" hidden>Completed</span></p>
<h1>{esc(l["title"])}</h1>
<p class="lede">{esc(l["summary"])}</p>
</div>
{brief_html(rec, root)}
<article class="prose">
{body_html}
</article>
<div class="lesson-after">
{checks_html(l["id"], rec, root)}
{stuck_html(rec, root)}
</div>
<div class="lesson-foot">
<div class="complete-box"><p class="complete-msg">Done with the lesson and the checks? Mark it complete to update your progress.</p><button type="button" class="btn btn-primary complete-btn" data-id="{l["id"]}" aria-pressed="false">Mark lesson complete</button></div>
{pager}
</div>
</main>
</div>"""
        page(path, l["title"], l["summary"] or m["summary"], main, "course",
             body_attrs=f' data-lesson-id="{l["id"]}" data-path="{path}" data-title="{esc(l["title"])}"')
        SEARCH.append({"t": l["title"], "u": path, "s": f"Module {m['num']}: {m['short']}", "h": " ".join(html.unescape(re.sub("<[^>]+>", "", t["name"])) for t in toc), "x": plain(body_html)[:7000]})

    # module index + quiz
    for mi, m in enumerate(mods):
        root = "../../"
        outcomes = "".join(f"<li>{inline_md(o.strip(), root)}</li>" for o in m.get("outcomes", "").split("|") if o.strip())
        lessons = "".join(
            f'<li><a href="{root}{l["url"]}" data-lesson-id="{l["id"]}"><span class="ls-n" aria-hidden="true">{i}</span><span class="ml-main"><span class="ml-title">{esc(l["title"])}</span><span class="ml-sum">{esc(l["summary"])}</span></span><span class="ml-min">{l["minutes"]} min</span></a></li>'
            for i, l in enumerate(m["lessons"], 1))
        mins = sum(l["minutes"] for l in m["lessons"])
        qs = parse_quiz(m["quiz_txt"], root)
        m["quiz_count"] = len(qs)
        m["quiz_qs"] = qs
        # interleaving: a pool of earlier modules' questions; quiz.js mixes three of them in per attempt
        mixed = []
        for pm in mods[:mi]:
            pq = pm["quiz_qs"]
            for k in sorted({0, len(pq) // 2, len(pq) - 1}):
                mixed.append(dict(pq[k], **{"from": f"Module {pm['num']}: {pm['short']}", "fromUrl": root + pm["url"]}))
        main = f"""<div class="shell">
{sidebar(mods, root, m["slug"])}
<main id="main" tabindex="-1">
{menu_btn(m)}
{crumbs([("Course", "course/"), (f"Module {m['num']}", None)], root)}
<div class="lesson-head">
<p class="lesson-meta kicker"><span>Module {m["num"]}</span><span>{len(m["lessons"])} lessons</span><span>About {round(mins / 60, 1)} hours</span><span>{len(qs)}-question quiz</span></p>
<h1>Module {m["num"]}: {esc(m["title"])}</h1>
<p class="lede">{esc(m["summary"])}</p>
</div>
<div class="prose">
<div class="bar-label"><span data-module-count="{m["slug"]}">0 of {len(m["lessons"])} lessons</span><span data-module-quiz="{m["slug"]}">Quiz not taken</span></div>
<div class="bar" aria-hidden="true"><span data-module-bar="{m["slug"]}"></span></div>
<h2 id="outcomes">What you will be able to do</h2>
<ul>{outcomes}</ul>
<h2 id="lessons">Lessons</h2>
</div>
<ol class="module-lessons">{lessons}</ol>
<div class="btn-row next-mod"><a class="btn btn-primary" href="{root}{m["lessons"][0]["url"]}">Start the first lesson</a><a class="btn btn-secondary" href="{root}{m["quiz_url"]}">Take the module quiz</a></div>
</main>
</div>"""
        page(m["url"] + "index.html", f"Module {m['num']}: {m['title']}", m["summary"], main, "course")
        SEARCH.append({"t": f"Module {m['num']}: {m['title']}", "u": m["url"], "s": "Module overview", "h": " ".join(l["title"] for l in m["lessons"]), "x": m["summary"]})
        nxt = None
        if mi + 1 < len(mods):
            nxt = {"title": f"Module {mods[mi + 1]['num']}: {mods[mi + 1]['title']}", "url": root + mods[mi + 1]["url"]}
        else:
            nxt = {"title": "the Excel final exam", "url": root + "exam/"}
        data = json.dumps({"module": m["slug"], "questions": qs, "mixed": mixed, "next": nxt}, ensure_ascii=False).replace("</", "<\\/")
        main = f"""<div class="shell">
{sidebar(mods, root, m["slug"], cur_quiz=True)}
<main id="main" tabindex="-1">
{menu_btn(m)}
{crumbs([("Course", "course/"), (f"Module {m['num']}: {m['short']}", m["url"]), ("Quiz", None)], root)}
<div class="lesson-head">
<p class="kicker">Module {m["num"]} · Quiz</p>
<h1>Module {m["num"]} quiz</h1>
<p class="lede">{len(qs)} questions on {esc(m["title"])}{", plus 3 mixed-review questions from earlier modules" if mi else ""}. Score 70% or more on this module's questions to pass. Every answer comes with an explanation, and each retake shows the questions in a new order.</p>
<p class="muted" id="quiz-prior"></p>
</div>
<div id="quiz"><noscript><p>The quiz needs JavaScript. Turn it on to take the quiz.</p></noscript></div>
<script type="application/json" id="quiz-data">{data}</script>
</main>
</div>"""
        page(m["quiz_url"], f"Module {m['num']} quiz: {m['title']}", f"Test yourself on {m['title']} with {len(qs)} questions and explanations.", main,
             "course", extra_js=("quiz.js",), body_attrs=f' data-track data-path="{m["quiz_url"]}" data-title="Module {m["num"]} quiz"')

    # course index
    root = "../"
    rows = []
    for m in mods:
        mins = sum(l["minutes"] for l in m["lessons"])
        rows.append(f'<li class="mod-card"><a href="{root}{m["url"]}"><span class="mc-n" aria-hidden="true">{m["slug"][:2]}</span><span class="mc-body"><span class="mc-t"><span class="sr-only">Module {m["num"]}: </span>{esc(m["title"])}</span><span class="mc-s">{esc(m["summary"])}</span><span class="mc-meta">{len(m["lessons"])} lessons · {round(mins / 60, 1)} h · <span data-module-pct="{m["slug"]}">0%</span> done</span></span><span class="mc-bar" aria-hidden="true"><span data-module-bar="{m["slug"]}"></span></span></a></li>')
    main = f"""<main id="main" tabindex="-1" class="page">
<div class="page-head">
<h1>The curriculum</h1>
<p class="lede">{len(mods)} modules, {len(flat)} lessons and about {round(total_min / 60)} hours of reading and hands-on practice, ordered so each module builds on the last. Your progress is saved in this browser.</p>
</div>
<div class="overall">
<div class="bar-label"><span data-overall-count>0 of {len(flat)} lessons</span><span data-overall-pct>0%</span></div>
<div class="bar" aria-hidden="true"><span data-overall-bar></span></div>
<div class="btn-row"><a class="btn btn-primary" data-resume href="{root}{flat[0][1]['url']}"><span data-resume-label>Start with module 0</span></a>
<button type="button" class="btn btn-ghost" id="reset-progress">Reset my progress</button></div>
<div id="reset-confirm" class="notice warn" hidden role="alertdialog" aria-labelledby="reset-msg"><p id="reset-msg">Clear every completed lesson, quiz and exam score, quick-check answer, review schedule and study plan saved in this browser? This cannot be undone.</p>
<div class="btn-row"><button type="button" class="btn btn-primary" id="reset-yes">Clear my progress</button><button type="button" class="btn btn-secondary" id="reset-no">Keep my progress</button></div></div>
</div>
<div class="course-review">{review_html()}</div>
<ol class="mod-grid">{''.join(rows)}</ol>
<div class="section-head after-mods"><h2>After the modules</h2>
<p>Build the <a href="{root}projects/">portfolio projects</a>, sit the <a href="{root}exam/">final exam</a>, practise the <a href="{root}interview.html">interview questions</a>, then claim your <a href="{root}certificate/">certificate of completion</a>.</p></div>
</main>"""
    page("course/index.html", "Curriculum", f"All {len(mods)} modules and {len(flat)} lessons of the Excel for Data Analysts track, from data entry to Power Query, PivotTables, dashboards and the data model.", main, "course")
    return flat

def course_data_js(mods):
    data = {"modules": [{"id": m["slug"], "num": m["num"], "title": m["title"], "short": m["short"], "url": m["url"], "quiz": m["quiz_url"],
                         "lessons": [{"id": l["id"], "title": l["title"], "url": l["url"], "min": l["minutes"]} for l in m["lessons"]]} for m in mods]}
    with open(os.path.join(ROOT, "assets", "js", "course-data.js"), "w", encoding="utf-8") as f:
        f.write("/* Generated by tools/build.py */\nwindow.COURSE = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n")

def checks_data_js(mods):
    data = {}
    for m in mods:
        for l in m["lessons"]:
            data[l["id"]] = {"t": l["title"], "u": l["url"], "m": m["num"],
                             "q": [{"q": q["q"], "o": q["options"], "a": q["answer"][0], "e": q["explain"]} for q in l["learn"]["checks"]]}
    with open(os.path.join(ROOT, "assets", "js", "checks-data.js"), "w", encoding="utf-8") as f:
        f.write("/* Generated by tools/build.py: lesson self-check questions, used by the Review today panel */\nwindow.PBI_CHECKS = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n")
    return sum(len(v["q"]) for v in data.values())

# ---------------------------------------------------------------------  dashboards
def fmt_val(v, f):
    if f == "pct": return f"{v * 100:.1f}%"
    if f == "pctd": return f"{v * 100:+.1f}%".replace("-", "−")
    if f == "int": return f"{round(v):,}"
    if f == "dec": return f"{v:.1f}"
    if f == "x": return f"{v:.1f}×"
    if f == "usd2": return f"${v:,.2f}"
    if f == "usd":
        a = abs(v)
        return ("-" if v < 0 else "") + (f"${a / 1e6:.2f}M" if a >= 1e6 else f"${a / 1e3:.1f}K")
    if f == "inr":
        a = abs(v)
        return ("-" if v < 0 else "") + (f"₹{a / 1e7:.2f} Cr" if a >= 1e7 else f"₹{a / 1e5:.1f} L")
    return str(v)

def datasets_html(files, root):
    counts = json.load(open(os.path.join(HERE, "data_counts.json")))
    rows = []
    for f in files:
        size = os.path.getsize(os.path.join(ROOT, "data", f))
        if f.endswith(".xlsx"):
            from openpyxl import load_workbook
            wb = load_workbook(os.path.join(ROOT, "data", f), read_only=True)
            sheets = ", ".join(f"{ws.title} ({ws.max_row - 1:,} rows)" for ws in wb.worksheets)
            rows.append(f'<tr><td><a href="{root}data/{f}" download>{f}</a></td><td class="num">Workbook</td><td class="num">{size / 1024:.0f} KB</td><td>Excel Tables: {esc(sheets)}</td></tr>')
            continue
        with open(os.path.join(ROOT, "data", f), encoding="utf-8") as fh:
            cols = next(csv.reader(fh))
        rows.append(f'<tr><td><a href="{root}data/{f}" download>{f}</a></td><td class="num">{counts[f]:,}</td><td class="num">{size / 1024:.0f} KB</td><td>{esc(", ".join(cols))}</td></tr>')
    return ('<div class="table-wrap" role="region" tabindex="0" aria-label="Dataset files"><table><thead><tr><th scope="col">File</th><th scope="col" class="num">Rows</th><th scope="col" class="num">Size</th><th scope="col">Columns</th></tr></thead><tbody>'
            + "".join(rows) + "</tbody></table></div>")

def build_projects():
    pdir = os.path.join(CONTENT, "projects")
    projs = []
    for f in sorted(os.listdir(pdir)):
        meta, md = parse_frontmatter(os.path.join(pdir, f))
        meta["md"] = md
        projs.append(meta)
    root = "../"
    for p in projs:
        files = [x.strip() for x in p["datasets"].split(",")]
        tokens = dict(TOKENS, datasets=datasets_html(files, root))
        body_html, toc = R.render(p["md"], root, tokens)
        path = f"projects/{p['slug']}.html"
        main = f"""<main id="main" tabindex="-1" class="page-narrow page-project">
{crumbs([("Projects", "projects/"), (p["title"], None)], root)}
<div class="lesson-head lesson-head-wide">
<p class="kicker">Portfolio project</p>
<h1>{esc(p["title"])}</h1>
<p class="lede">{esc(p["summary"])}</p>
<dl class="facts"><div><dt>Level</dt><dd>{esc(p["level"])}</dd></div><div><dt>Time</dt><dd>About {p["hours"]} hours</dd></div><div class="facts-wide"><dt>Skills</dt><dd>{esc(p["skills"])}</dd></div></dl>
</div>
<article class="prose prose-wide">
{body_html}
</article>
</main>"""
        page(path, p["title"], p["summary"], main, "projects", extra_js=(), body_attrs=f' data-track data-path="{path}" data-title="{esc(p["title"])}"')
        SEARCH.append({"t": p["title"], "u": path, "s": f"Portfolio project ({p['level']})", "h": " ".join(html.unescape(re.sub("<[^>]+>", "", t["name"])) for t in toc), "x": plain(body_html)[:7000]})
    cards = []
    for p in projs:
        cards.append(f'<article class="project-card"><div class="pc-body"><span class="level level-{p["level"].lower()}">{esc(p["level"])}</span><h2 class="pc-title"><a href="{root}projects/{p["slug"]}.html">{esc(p["title"])}</a></h2><p>{esc(p["summary"])}</p><p class="pc-meta">About {p["hours"]} hours · {esc(p["skills"])}</p></div></article>')
    main = f"""<main id="main" tabindex="-1" class="page">
<div class="page-head">
<h1>Portfolio projects</h1>
<p class="lede">{len(projs)} end-to-end projects with realistic data you can download as CSV or XLSX. Each one gives you the business problem, a data dictionary, step-by-step tasks, the exact numbers your workbook should show, the insights to present and a README template for your portfolio.</p>
<p>Do them in order: cleaning first, then analysis, then a dashboard.</p>
</div>
<div class="project-grid">{''.join(cards)}</div>
<div class="section-head after-mods"><h2>All datasets</h2><p>Every CSV is generated by a deterministic script (<a href="https://github.com/aicodedecode/data-analyst-course/blob/main/tools/excel/gen_data.py">tools/gen_data.py</a>), so the numbers in each guide always match your results. The data is synthetic and contains no real people or companies.</p></div>
{datasets_html(sorted(os.listdir(os.path.join(ROOT, "data"))), root)}
</main>"""
    page("projects/index.html", "Portfolio projects", f"{len(projs)} end-to-end Excel portfolio projects with realistic Indian datasets (CSV and XLSX), answers to check against and README templates.", main, "projects", extra_js=())
    return projs

# ---------------------------------------------------------------------  reference data blocks
def glossary_block():
    items = []
    for line in open(os.path.join(CONTENT, "data", "glossary.txt"), encoding="utf-8"):
        if "::" not in line: continue
        term, d = [x.strip() for x in line.split("::", 1)]
        items.append((term, d))
    items.sort(key=lambda x: x[0].lower())
    groups = {}
    for t, d in items:
        k = t[0].upper() if t[0].isalpha() else "#"
        groups.setdefault(k, []).append((t, d))
    out = ['<div data-filter="#glossary-list" class="filter-bar"><label class="sr-only" for="gl-filter">Filter terms</label><input id="gl-filter" type="search" data-filter-input placeholder="Filter terms, for example “context”…" autocomplete="off"><span class="filter-count" data-filter-count aria-live="polite"></span></div><div id="glossary-list">']
    for k in sorted(groups):
        out.append(f'<section data-filter-group><h2 id="g-{k.lower() if k != "#" else "num"}">{k}</h2><dl>')
        for t, d in groups[k]:
            out.append(f'<div data-filter-item><dt><strong>{esc(t)}</strong></dt><dd>{inline_md(d)}</dd></div>')
        out.append("</dl></section>")
    out.append("</div>")
    return "".join(out), len(items)

def cheat_block(fname, list_id, code_lang):
    rows, cats = [], []
    for line in open(os.path.join(CONTENT, "data", fname), encoding="utf-8"):
        line = line.rstrip("\n")
        if not line.strip() or line.startswith("#"): continue
        parts = [p.strip() for p in line.split(" | ")]
        if len(parts) != 4:
            raise SystemExit(f"bad cheat line in {fname}: {line}")
        name, cat, syntax, desc = parts
        rows.append((name, cat, syntax, desc))
        if cat not in cats: cats.append(cat)
    chips = '<button type="button" class="chip" data-filter-cat="all" aria-pressed="true">All</button>' + "".join(f'<button type="button" class="chip" data-filter-cat="{esc(c)}" aria-pressed="false">{esc(c)}</button>' for c in cats)
    out = [f'<div data-filter="#{list_id}" class="filter-bar"><label class="sr-only" for="{list_id}-in">Filter functions</label><input id="{list_id}-in" type="search" data-filter-input placeholder="Search by name or purpose, for example “previous year”…" autocomplete="off"><span class="filter-count" data-filter-count aria-live="polite"></span><div class="btn-row" role="group" aria-label="Category">{chips}</div></div>',
           f'<div id="{list_id}">']
    for c in cats:
        out.append(f'<section data-filter-group><h2 id="{list_id}-{re.sub("[^a-z0-9]+", "-", c.lower()).strip("-")}">{esc(c)}</h2><div class="fn-grid">')
        for name, cat, syntax, desc in rows:
            if cat != c: continue
            out.append(f'<div class="fn-card" data-filter-item data-cat="{esc(cat)}"><p class="fn-head"><span class="fn-name" translate="no">{esc(name)}</span></p>'
                       f'<p class="fn-desc">{inline_md(desc)}</p><code class="inline-code" translate="no">{highlight(syntax, code_lang)}</code></div>')
        out.append("</div></section>")
    out.append("</div>")
    return "".join(out), len(rows)

def interview_block():
    txt = open(os.path.join(CONTENT, "data", "interview.txt"), encoding="utf-8").read()
    cats, qs, cur_cat = [], [], None
    for chunk in re.split(r"^(## .*|Q: .*)$", txt, flags=re.M):
        if not chunk.strip(): continue
        if chunk.startswith("## "):
            cur_cat = chunk[3:].strip(); cats.append(cur_cat)
        elif chunk.startswith("Q: "):
            qs.append({"cat": cur_cat, "q": chunk[3:].strip(), "a": ""})
        elif qs:
            qs[-1]["a"] += chunk
    chips = '<button type="button" class="chip" data-filter-cat="all" aria-pressed="true">All</button>' + "".join(f'<button type="button" class="chip" data-filter-cat="{esc(c)}" aria-pressed="false">{esc(c)}</button>' for c in cats)
    out = [f'<div data-filter="#iq-list" class="filter-bar"><label class="sr-only" for="iq-in">Filter questions</label><input id="iq-in" type="search" data-filter-input placeholder="Filter questions, for example “RLS” or “window”…" autocomplete="off"><span class="filter-count" data-filter-count aria-live="polite"></span><div class="btn-row" role="group" aria-label="Category">{chips}</div></div><div id="iq-list">']
    for i, q in enumerate(qs, 1):
        a = q["a"].strip()
        a = re.sub(r"^A:\s*", "", a)
        body, _ = R.render(a, "./")
        out.append(f'<details class="qa" id="iq-{i}" data-filter-item data-cat="{esc(q["cat"])}"><summary><span class="qa-n">{i}.</span><span>{inline_md(q["q"])}</span><span class="qa-cat">{esc(q["cat"])}</span></summary><div class="qa-body">{body}</div></details>')
        SEARCH.append({"t": plain(inline_md(q["q"])), "u": f"interview.html#iq-{i}", "s": f"Interview question ({q['cat']})", "h": "", "x": plain(body)[:1200]})
    out.append("</div>")
    return "".join(out), len(qs), {c: sum(1 for q in qs if q["cat"] == c) for c in cats}

def build_pages(tokens):
    pdir = os.path.join(CONTENT, "pages")
    for f in sorted(os.listdir(pdir)):
        meta, md = parse_frontmatter(os.path.join(pdir, f))
        path = meta["path"]
        depth = path.count("/")
        root = "../" * depth if depth else "./"
        body_html, toc = R.render(md, root, tokens)
        wide = meta.get("wide") == "yes"
        crumb = crumbs([("Reference", "reference/"), (meta["title"], None)], root) if path.startswith("reference/") and not path.endswith("index.html") else ""
        main = f"""<main id="main" tabindex="-1" class="page-narrow{' page-wide' if wide else ''}">
{crumb}
<div class="lesson-head lesson-head-wide"><h1>{esc(meta["title"])}</h1><p class="lede">{esc(meta["lede"])}</p></div>
<article class="prose{' prose-wide' if wide else ''}">
{body_html}
</article>
</main>"""
        page(path, meta["title"], meta["description"], main, meta.get("active", "reference"))
        SEARCH.append({"t": meta["title"], "u": path[:-10] if path.endswith("index.html") else path, "s": "Reference", "h": " ".join(html.unescape(re.sub("<[^>]+>", "", t["name"])) for t in toc), "x": plain(body_html)[:7000]})

# ---------------------------------------------------------------------  home, exam, cert, search, 404
def build_home(mods, flat, projs, counts):
    root = "./"
    path_rows = "".join(f'<li><a href="{root}{m["url"]}"><span class="hm-n" aria-hidden="true">{m["slug"][:2]}</span><span class="hm-t"><span class="sr-only">Module {m["num"]}: </span>{esc(m["title"])}</span><span class="hm-m">{len(m["lessons"])} lessons, <span data-module-pct="{m["slug"]}">0%</span> done</span></a></li>' for m in mods)
    prow = "".join(f'<li class="pl-{p["level"].lower()}"><a href="{root}projects/{p["slug"]}.html"><span class="pl-n">{i}</span><span class="pl-main"><span class="pl-title">{esc(p["title"])}</span><span class="pl-skills">{esc(p["skills"])}</span></span><span class="pl-meta"><span class="level level-{p["level"].lower()}">{esc(p["level"])}</span><span class="pl-hours">{esc(p["hours"])} h</span></span></a></li>' for i, p in enumerate(projs, 1))
    hours = round(sum(l["minutes"] for m, l in flat) / 60)
    main = f"""<main id="main" tabindex="-1">
<section class="hero" aria-labelledby="hero-title">
<div class="hero-in">
<div class="hero-copy">
<p class="kicker">Step 1 of the path · Beginner to job-ready</p>
<h1 id="hero-title">Excel the way analysts use it at work.</h1>
<p class="lede">From your first formula to XLOOKUP, dynamic arrays, Power Query, PivotTables, dashboards, what-if analysis and the data model. Every worked example shows the exact result, computed from the data on the page.</p>
<div class="btn-row hero-cta"><a class="btn btn-primary btn-lg" data-resume href="{root}{flat[0][1]['url']}"><span data-resume-label>Start with module 0</span></a><a class="btn btn-secondary btn-lg" href="{root}course/">See the curriculum</a></div>
</div>
<div class="hero-panel">
<div class="report hero-progress" role="region" aria-label="Your progress">
<div class="report-bar"><span class="file">My progress</span><span>Saved in this browser</span></div>
<div class="report-body">
<div class="tile"><p class="tile-title">Lessons done</p><div class="kpi-value" data-kpi="lessons">0 / {len(flat)}</div></div>
<div class="tile"><p class="tile-title">Quizzes passed</p><div class="kpi-value" data-kpi="quizzes">0 / {len(mods)}</div></div>
<div class="tile"><p class="tile-title">Final exam best</p><div class="kpi-value" data-kpi="exam">Not taken</div></div>
<div class="tile"><p class="tile-title">Track complete</p><div class="kpi-value" data-kpi="overall">0%</div></div>
<div class="tile tile-wide"><p class="tile-title">Lessons completed by module</p><div class="chart" id="home-progress-chart"></div></div>
</div>
</div>
</div>
</div>
</section>
<section class="stats" aria-label="What the track includes"><ul>
<li><strong>{len(mods)}</strong> modules</li><li><strong>{len(flat)}</strong> lessons</li><li><strong>{counts["examples"]}</strong> worked examples</li><li><strong>{counts["checks"]}</strong> self-check questions</li><li><strong>{len(projs)}</strong> portfolio projects</li><li><strong>{counts["interview"]}</strong> interview questions</li>
</ul></section>
<section class="section home-review" aria-label="Spaced review">{review_html()}</section>
<section class="section" aria-labelledby="path-title">
<div class="section-head"><h2 id="path-title">The path, in order</h2>
<p>About {hours} hours of lessons, and about the same again for practice. Keep Excel open as you read: Microsoft 365 or Excel for the web (free with a Microsoft account) has every function used here. Each lesson ends with quick checks; each module ends with a quiz that mixes in earlier modules.</p></div>
<ol class="home-mods">{path_rows}</ol>
</section>
<section class="section" aria-labelledby="proj-title">
<div class="section-head"><h2 id="proj-title">Portfolio projects</h2><p>Realistic Indian business data as CSV and XLSX, with the numbers your finished workbook should show.</p></div>
<ol class="proj-list">{prow}</ol>
<p class="proj-more"><a href="{root}projects/">Datasets and full guides</a> · <a href="{root}exam/">Final exam</a> · <a href="{root}interview.html">{counts["interview"]} interview questions</a> · <a href="{root}reference/functions.html">{counts["functions"]}-function cheat sheet</a></p>
</section>
</main>"""
    page("index.html", SITE_NAME, "Free Excel course for data analysts: formulas, XLOOKUP, dynamic arrays, Power Query, PivotTables, dashboards, what-if analysis, projects and interview questions.", main, "")

def build_exam(mods):
    root = "../"
    qs = parse_quiz(open(os.path.join(CONTENT, "data", "exam.txt"), encoding="utf-8").read(), root)
    for q in qs:
        assert q["domain"], "exam question missing domain: " + q["q"]
    revise = {k: [(f"Module {int(v[:2])}", f"course/{v}/")] for k, v in EXAM_DOMAINS.items()}
    _unused = {
        "Prepare the data": [("Module 2: Power BI basics", "course/02-powerbi-basics/"), ("Module 3: Power Query", "course/03-power-query/")],
        "Model the data": [("Module 4: Data modeling", "course/04-data-modeling/"), ("Module 5: DAX fundamentals", "course/05-dax-fundamentals/"), ("Module 6: Advanced DAX", "course/06-advanced-dax/")],
        "Visualize and analyze the data": [("Module 7: Visualization", "course/07-visualization/"), ("Module 9: Advanced topics", "course/09-advanced-topics/")],
        "Manage and secure Power BI": [("Module 8: Service and Fabric", "course/08-service-fabric/")],
    }
    revise = {k: [{"t": t, "u": root + u} for t, u in v] for k, v in revise.items()}
    data = json.dumps({"minutes": 45, "questions": qs, "revise": revise}, ensure_ascii=False).replace("</", "<\\/")
    doms = {}
    for q in qs:
        doms[q["domain"]] = doms.get(q["domain"], 0) + 1
    drows = "".join(f'<tr><td>{esc(k)}</td><td class="num">{v}</td></tr>' for k, v in doms.items())
    main = f"""<main id="main" tabindex="-1" class="page-narrow">
<div class="lesson-head lesson-head-wide">
<h1>Excel final exam</h1>
<p class="lede">A timed exam across the whole Excel track, in the style of the Excel tests employers give analyst candidates. Every question has a full explanation, and your score per skill area points to the module to revise.</p>
</div>
<div id="exam"><noscript><p>The exam needs JavaScript. Turn it on to start.</p></noscript></div>
<h2>How the questions are spread</h2>
<div class="table-wrap" role="region" tabindex="0" aria-label="Questions per skill area"><table><thead><tr><th scope="col">Skill area</th><th scope="col" class="num">Questions</th></tr></thead><tbody>{drows}</tbody></table></div>
<p class="muted">Pass mark: 70%. Microsoft's own Excel certification is the MO-200 (Excel Associate) exam; this exam is a practice benchmark for this course, not that certification.</p>
<script type="application/json" id="exam-data">{data}</script>
</main>"""
    page("exam/index.html", "Excel final exam", f"Timed {len(qs)}-question Excel exam for data analysts with review, explanations and a score per skill area.", main, "exam", extra_js=("quiz.js",))
    for q in qs:
        SEARCH.append({"t": "Final exam question", "u": "exam/", "s": f"Excel final exam ({q['domain']})", "h": "", "x": plain(q["q"])[:300]})
    return len(qs)

def build_cert():
    main = """<main id="main" tabindex="-1" class="page-narrow">
<div class="lesson-head lesson-head-wide">
<h1>Certificate of completion</h1>
<p class="lede">Complete every module (all lessons marked done and the module quiz passed at 70% or more) and pass the final exam at 70% or more. Your certificate is then generated right here in your browser.</p>
</div>
<div id="certificate">
<h2>Your checklist</h2>
<ul class="checklist" id="cert-checklist"></ul>
<div id="cert-locked" class="notice warn" hidden><p><strong>Not unlocked yet.</strong> Finish the items without a tick above. Your progress is stored in this browser, so use the same browser and device you studied on.</p>
<p><a class="btn btn-primary" data-resume href="@/course/"><span data-resume-label>Continue the course</span></a></p></div>
<div id="cert-open" hidden>
<form id="cert-form" class="cert-form" novalidate>
<div class="field"><label for="cert-name">Your full name, as it should appear</label><input id="cert-name" name="name" type="text" autocomplete="name" placeholder="e.g. Priya Sharma…" spellcheck="false" aria-describedby="cert-error" maxlength="60"></div>
<button type="submit" class="btn btn-primary">Create certificate</button>
</form>
<p id="cert-error" class="form-error" role="alert"></p>
<div id="cert-preview" hidden>
<div class="cert-canvas-wrap"><canvas id="cert-canvas" width="1600" height="1130" role="img" aria-label="Certificate preview"></canvas></div>
<div class="btn-row cert-actions"><button type="button" class="btn btn-primary" id="cert-download">Download PNG</button><button type="button" class="btn btn-secondary" id="cert-print">Print or save as PDF</button></div>
</div>
</div>
</div>
<p class="muted cert-note">This certificate shows you completed the Excel track of this free course. It is not a Microsoft credential.</p>
</main>"""
    page("certificate/index.html", "Certificate of completion", "Unlock a printable Excel track certificate after completing every module and passing the final exam.", main, "", extra_js=("certificate.js",))

def build_search():
    main = """<main id="main" tabindex="-1" class="page-narrow">
<h1>Search</h1>
<form id="search-page-form" role="search" aria-label="Search all pages" class="cert-form" action="search.html" method="get">
<div class="field"><label for="search-page-input">Search lessons, projects, interview questions and reference pages</label><input id="search-page-input" type="search" name="q" autocomplete="off" spellcheck="false" placeholder="e.g. XLOOKUP, PivotTable, Power Query…"></div>
<button class="btn btn-primary" type="submit">Search</button>
</form>
<p id="search-status" class="muted" role="status" aria-live="polite"></p>
<ol id="search-page-results" class="plain-list search-page"></ol>
</main>"""
    page("search.html", "Search", "Search every lesson, project, interview question and reference page in the Excel track.", main, "")

def build_404_unused():
    # 404 is served from any depth on GitHub Pages, so it uses absolute site paths
    global PAGES
    base = "/powerbi-analyst-course/"
    main = f"""<main id="main" tabindex="-1" class="page-narrow">
<p class="big404" aria-hidden="true">404</p>
<h1>This page is not in the report</h1>
<p class="lede">The link may be old, or the address may have a typo. Try one of these instead, or search for what you need.</p>
<form class="cert-form" role="search" aria-label="Search from the not-found page" action="{base}search.html" method="get"><div class="field"><label for="nf-q">Search the course</label><input id="nf-q" type="search" name="q" autocomplete="off" placeholder="e.g. date table…"></div><button class="btn btn-primary" type="submit">Search</button></form>
<ul class="plain-list"><li><a href="{base}">Home</a></li><li><a href="{base}course/">Curriculum</a></li><li><a href="{base}projects/">Portfolio projects</a></li><li><a href="{base}exam/">Mock exam</a></li><li><a href="{base}reference/">Reference</a></li></ul>
</main>"""
    htm = (head("Page not found", "The page you were looking for does not exist.", "404.html", base) + "\n<body>\n" + header(base, "") + "\n" + main + "\n" + footer(base) + "\n" + scripts(base) + "\n</body>\n</html>\n")
    htm = htm.replace('<link rel="canonical" href="https://aicodedecode.github.io/powerbi-analyst-course/404.html">\n', '<meta name="robots" content="noindex">\n')
    with open(os.path.join(ROOT, "404.html"), "w", encoding="utf-8") as f:
        f.write(htm)

def build_meta():
    urls = []
    for p in PAGES:
        if p in ("search.html",): continue
        u = SITE_URL + (p[:-10] if p.endswith("index.html") else p)
        pr = "1.0" if p == "index.html" else ("0.8" if p.count("/") <= 1 else "0.6")
        urls.append(f"<url><loc>{u}</loc><lastmod>{TODAY}</lastmod><priority>{pr}</priority></url>")
    with open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(urls) + "\n</urlset>\n")
    with open(os.path.join(ROOT, "assets", "js", "search-index.js"), "w", encoding="utf-8") as f:
        f.write("/* Generated by tools/build.py */\nwindow.SEARCH_INDEX = " + json.dumps(SEARCH, ensure_ascii=False, separators=(",", ":")) + ";\n")
    open(os.path.join(ROOT, ".nojekyll"), "w").close()

def check_links():
    """Fail the build if any relative link/asset points at a file that does not exist."""
    bad = []
    for p in PAGES:
        src = open(os.path.join(ROOT, p), encoding="utf-8").read()
        base = os.path.dirname(os.path.join(ROOT, p))
        for m in re.finditer(r'(?:href|src)="([^"#?]+)', src):
            u = m.group(1)
            if re.match(r"^(https?:|mailto:|data:|/)", u): continue
            target = os.path.normpath(os.path.join(base, u))
            if u.endswith("/"): target = os.path.join(target, "index.html")
            if not target.startswith(ROOT + os.sep): continue  # hub pages and the SQL track are checked by tests/crawl.py
            if not os.path.exists(target):
                bad.append((p, u))
        if "@/" in src.replace("aicodedecode@", ""):
            for m in re.finditer(r'.{30}@/.{30}', src):
                bad.append((p, "unresolved @/ near: " + m.group(0)))
    return bad

def build_css():
    """assets/css/site.css is generated from _fonts.css and _main.css, the same split the SQL course uses."""
    css = "".join(open(os.path.join(ROOT, "assets/css", n), encoding="utf-8").read().rstrip("\n") + "\n" for n in ("_fonts.css", "_main.css"))
    with open(os.path.join(ROOT, "assets/css/site.css"), "w", encoding="utf-8") as f:
        f.write("/* Generated by tools/build.py from _fonts.css and _main.css */\n" + css)

EXAM_DOMAINS = {"Formulas and functions": "03-formulas", "Logic and lookups": "05-lookups", "Text, dates and dynamic arrays": "07-dynamic-arrays",
                "Data preparation": "08-cleaning-power-query", "Analysis and visualisation": "09-pivots-charts", "Modelling and what-if": "10-what-if-data-model"}
TOKENS = {}

def main():
    build_css()
    mods = load_modules()
    course_data_js(mods)
    n_checks = checks_data_js(mods)
    glossary, n_gl = glossary_block()
    fns, n_fn = cheat_block("functions.txt", "fn-list", "excel")
    iq, n_iq, iq_cats = interview_block()
    TOKENS.update(examples.tokens())
    TOKENS.update({"glossary": glossary, "functions": fns, "interview": iq, "interview_count": str(n_iq), "function_count": str(n_fn)})
    ans = json.load(open(os.path.join(HERE, "answers.json"), encoding="utf-8"))
    TOKENS.update(answer_tokens(ans))
    flat = build_course(mods, TOKENS)
    projs = build_projects()
    n_exam = build_exam(mods)
    build_pages(TOKENS)
    build_home(mods, flat, projs, {"exam": n_exam, "interview": n_iq, "functions": n_fn, "glossary": n_gl, "checks": n_checks, "examples": len(examples.EX)})
    build_cert()
    build_search()
    build_meta()
    bad = check_links()
    unused = [k for k in examples.EX if not any(f"{{{{xl_{k}}}}}" in open(os.path.join(CONTENT, f), encoding="utf-8").read() for f in os.listdir(CONTENT) if f.endswith(".md"))]
    stats = {"pages": len(PAGES), "modules": len(mods), "lessons": len(flat), "quiz_questions": sum(m["quiz_count"] for m in mods), "exam_questions": n_exam,
             "interview_questions": n_iq, "self_check_questions": n_checks, "projects": len(projs), "functions": n_fn, "glossary_terms": n_gl,
             "worked_examples": len(examples.EX), "words": sum(len(plain(R.render(l["md"], "./")[0]).split()) for m, l in flat)}
    with open(os.path.join(HERE, "site_stats.json"), "w") as f:
        json.dump(stats, f, indent=1)
    print(json.dumps(stats, indent=1))
    if unused:
        print("WORKED EXAMPLES NOT USED IN ANY LESSON:", unused)
        sys.exit(1)
    if bad:
        print("BROKEN LINKS:")
        for b in bad: print("  ", b)
        sys.exit(1)

def inr(v):
    """Indian digit grouping: 25606080 -> 2,56,06,080."""
    neg, v = v < 0, abs(v)
    whole, frac = f"{v:.2f}".split(".")
    head, tail = whole[:-3], whole[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:]); head = head[:-2]
    if head: parts.insert(0, head)
    out = ",".join(parts + [tail]) if parts else tail
    return ("-" if neg else "") + "₹" + out + ("" if frac == "00" else "." + frac)

def answer_tokens(a):
    """{{ans_*}} tokens: the numbers each project guide quotes, from tools/excel/answers.json (written by gen_data.py)."""
    t = {}
    p1, p2, p3 = a["p1"], a["p2"], a["p3"]
    t["ans_p1_orders"] = f'{p1["orders"]:,}'; t["ans_p1_revenue"] = inr(p1["revenue"]); t["ans_p1_units"] = f'{p1["units"]:,}'; t["ans_p1_aov"] = inr(p1["aov"])
    t["ans_p1_discounted"] = f'{p1["discounted_share"]}%'; t["ans_p1_over"] = f'{p1["reps_over_target"]} of {p1["reps"]}'
    t["ans_p1_best_month"] = f'{p1["best_month"][0]} ({inr(p1["best_month"][1])})'; t["ans_p1_worst_month"] = f'{p1["worst_month"][0]} ({inr(p1["worst_month"][1])})'
    def tbl(rows, h1, h2, f=inr):
        body = "".join(f"<tr><td>{esc(r[0])}</td><td class=\"num\">{esc(f(r[1]))}</td></tr>" for r in rows)
        return f'<div class="table-wrap" role="region" tabindex="0" aria-label="{esc(h1)} and {esc(h2)}"><table><thead><tr><th scope="col">{esc(h1)}</th><th scope="col" class="num">{esc(h2)}</th></tr></thead><tbody>{body}</tbody></table></div>'
    t["ans_p1_by_region"] = tbl(p1["by_region"], "Region", "Revenue")
    t["ans_p1_top_products"] = tbl(p1["top_products"], "Product", "Revenue")
    t["ans_p1_attainment"] = tbl(p1["attainment_top"] + p1["attainment_bottom"], "Sales rep (top 3, bottom 3)", "Attainment", lambda v: f"{v}%")
    t["ans_p2_hc_start"] = str(p2["headcount_start"]); t["ans_p2_hc_end"] = str(p2["headcount_end"]); t["ans_p2_leavers"] = str(p2["leavers_fy"])
    t["ans_p2_attrition"] = f'{p2["attrition_pct"]}%'; t["ans_p2_avg_salary"] = inr(p2["avg_salary_active"]); t["ans_p2_ever"] = str(p2["employees_ever"])
    body = "".join(f'<tr><td>{esc(d)}</td><td class="num">{v["headcount"]}</td><td class="num">{v["leavers"]}</td><td class="num">{esc(inr(v["avg_salary"]))}</td></tr>' for d, v in p2["by_dept"].items())
    t["ans_p2_by_dept"] = ('<div class="table-wrap" role="region" tabindex="0" aria-label="Headcount by department"><table><thead><tr><th scope="col">Department</th><th scope="col" class="num">Headcount on 31 Mar 2026</th>'
                           f'<th scope="col" class="num">Leavers in FY 2025-26</th><th scope="col" class="num">Average salary (active)</th></tr></thead><tbody>{body}</tbody></table></div>')
    t["ans_p3_raw"] = str(p3["raw_rows"]); t["ans_p3_dupes"] = str(p3["duplicates"]); t["ans_p3_clean"] = str(p3["clean_rows"])
    t["ans_p3_total"] = inr(p3["total_claimed"]); t["ans_p3_approved"] = inr(p3["approved_total"]); t["ans_p3_approved_n"] = str(p3["approved_count"])
    t["ans_p3_pending"] = str(p3["pending"]); t["ans_p3_rejected"] = str(p3["rejected"])
    t["ans_p3_by_cat"] = tbl(p3["approved_by_category"], "Category", "Approved amount")
    return t

if __name__ == "__main__":
    main()
