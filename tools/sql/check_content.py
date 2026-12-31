"""Validate course content and execute every SQL block in sql.js.

    python tools/check_content.py                 # everything
    python tools/check_content.py course/05-joins # only files under tools/content/course/05-joins
    python tools/check_content.py interview       # any path prefix under tools/content

Checks structure (front matter, required blocks per page type) and then runs, on a fresh copy of the
course database in Node + sql.js (the browser engine): every runnable ```sql block, every exercise
solution (must return rows, must pass its own checker, starter must NOT already pass).
Exit 1 on any problem.
"""
import glob, json, os, re, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(os.path.dirname(os.path.dirname(HERE)), "sql")
CONTENT = os.path.join(HERE, "content")
sys.path.insert(0, HERE)
import mdparse  # noqa: E402


def kind_of(rel):
    if rel.startswith("course/"):
        base = os.path.basename(rel)
        return "module" if base == "_module.md" else "quiz" if base == "quiz.md" else "lesson"
    for k in ("projects", "interview", "reference"):
        if rel.startswith(k + "/"):
            return k
    if rel == "exam.md":
        return "exam"
    return "page"


def structure(rel, meta, md, blocks):
    p = []
    k = kind_of(rel)
    n = {x: sum(1 for b in blocks if b["kind"] == x) for x in ("sql", "exercise", "check", "dialect")}
    if not meta.get("title"):
        p.append("missing title in front matter")
    if k == "lesson":
        for f in ("minutes", "objectives", "job"):
            if not meta.get(f):
                p.append(f"missing '{f}' in front matter")
        if not isinstance(meta.get("objectives"), list) or len(meta.get("objectives") or []) < 2:
            p.append("objectives must be a list of at least 2")
        for k in ("objectives", "review"):
            if any(not isinstance(o, str) for o in (meta.get(k) or [])):
                p.append(f"{k} items must be plain strings (quote items containing ': ')")
        if n["check"] < 2:
            p.append(f"lessons need >= 2 check questions (has {n['check']})")
        if n["exercise"] < 1:
            p.append("lessons need >= 1 exercise")
        if n["sql"] + n["exercise"] < 2:
            p.append("lessons need runnable SQL (>= 2 sql/exercise blocks)")
        if "[!mistake]" not in md:
            p.append("lessons need a '> [!mistake]' common-mistake callout")
        if not meta.get("review"):
            p.append("missing 'review' (one-sentence key takeaway for spaced review)")
    if k == "module":
        for f in ("summary", "objectives"):
            if not meta.get(f):
                p.append(f"missing '{f}'")
    if k == "quiz" and n["check"] < 10:
        p.append(f"module quiz needs >= 10 questions (has {n['check']})")
    if k == "projects":
        if n["exercise"] < 6:
            p.append(f"case study needs >= 6 exercises (has {n['exercise']})")
        for f in ("summary", "tables", "skills"):
            if not meta.get(f):
                p.append(f"missing '{f}'")
    if "@@BLOCK" in md.replace("\n@@BLOCK", "") and False:
        pass
    for m in re.finditer(r"\]\(([^)]+)\)", md):
        url = m.group(1)
        if url.startswith(("http://",)):
            p.append(f"use https links: {url}")
    return p


def main():
    prefix = sys.argv[1].strip("/") if len(sys.argv) > 1 else ""
    files = sorted(glob.glob(os.path.join(CONTENT, "**", "*.md"), recursive=True))
    files = [f for f in files if os.path.basename(f) not in ("FORMAT.md", "SCHEMA.md") and os.path.relpath(f, CONTENT).startswith(prefix)]
    problems, all_blocks = [], []
    import sqlite3
    con = sqlite3.connect(f"file:{os.path.join(ROOT, 'assets/db/course.sqlite')}?mode=ro", uri=True)
    have = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    want = {t["name"] for t in json.load(open(os.path.join(HERE, "schema.json")))}
    if have != want:
        problems.append(f"assets/db/course.sqlite was modified: unexpected tables {sorted(have - want)}, missing {sorted(want - have)}. Run python3 tools/gen_data.py")
    for f in files:
        rel = os.path.relpath(f, CONTENT)
        try:
            meta, md, blocks = mdparse.load(f)
        except Exception as e:  # noqa: BLE001
            problems.append(f"{rel}: {e}")
            continue
        for s in structure(rel, meta, md, blocks):
            problems.append(f"{rel}: {s}")
        for i, b in enumerate(blocks):
            if b["kind"] in ("sql", "exercise"):
                all_blocks.append({**b, "file": rel, "index": i})
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as t:
        json.dump(all_blocks, t)
    proc = subprocess.run(["node", os.path.join(HERE, "check_sql.mjs"), t.name], capture_output=True, text=True)
    os.unlink(t.name)
    out = proc.stdout.strip().split("\n")
    summary = out[0] if out else proc.stderr
    problems += [l[8:] for l in out[1:] if l.startswith("PROBLEM ")]
    if proc.returncode not in (0, 1):
        problems.append("node runner crashed: " + proc.stderr[-800:])
    print(f"files: {len(files)} | {summary}")
    for p in problems:
        print("PROBLEM", p)
    print("OK" if not problems else f"{len(problems)} problem(s)")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
