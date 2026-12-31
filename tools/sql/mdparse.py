"""Parse course Markdown files: front matter, special fenced blocks, callouts.

Shared by tools/build.py (renders HTML) and tools/check_content.py (validates content).
See tools/content/FORMAT.md for the authoring format.
"""
import re
import yaml

FENCE = re.compile(r"^```([A-Za-z0-9_-]*)([^\n]*)\n(.*?)^```[ \t]*$", re.S | re.M)
RUNNABLE = {"sql"}
STATIC_DIALECTS = {"postgres": "PostgreSQL", "tsql": "SQL Server (T-SQL)", "mysql": "MySQL", "sqlite": "SQLite",
                   "bigquery": "BigQuery", "snowflake": "Snowflake", "oracle": "Oracle"}
OTHER_CODE = {"python", "dax", "m", "text", "bash", "json", "yaml", "csv", "powerquery"}


class ContentError(Exception):
    pass


def split_front_matter(src, path=""):
    if not src.startswith("---\n"):
        return {}, src
    end = src.find("\n---\n", 4)
    if end < 0:
        raise ContentError(f"{path}: unterminated front matter")
    meta = yaml.safe_load(src[4:end]) or {}
    return meta, src[end + 5:]


def _sections(body):
    """Split an exercise body into header dict, prompt and '--- name' sections."""
    lines = body.split("\n")
    head, i = {}, 0
    while i < len(lines) and re.match(r"^(title|ordered|id|level|topic|company|points):\s*", lines[i]):
        k, v = lines[i].split(":", 1)
        head[k.strip()] = v.strip()
        i += 1
    parts, cur, buf = {}, "prompt", []
    for line in lines[i:]:
        m = re.match(r"^---\s*(hint|starter|solution|explain|expected)\s*$", line)
        if m:
            parts[cur] = "\n".join(buf).strip("\n")
            cur, buf = m.group(1), []
        else:
            buf.append(line)
    parts[cur] = "\n".join(buf).strip("\n")
    return head, parts


def parse_exercise(body, where=""):
    head, parts = _sections(body)
    if not parts.get("solution", "").strip():
        raise ContentError(f"{where}: exercise without '--- solution'")
    if not parts.get("prompt", "").strip():
        raise ContentError(f"{where}: exercise without a prompt")
    ordered = str(head.get("ordered", "false")).lower() in ("true", "yes", "1")
    return {"kind": "exercise", "title": head.get("title", ""), "ordered": ordered, "level": head.get("level", ""),
            "topic": head.get("topic", ""), "company": head.get("company", ""),
            "prompt": parts["prompt"].strip(), "hint": parts.get("hint", "").strip(), "starter": parts.get("starter", "").strip(),
            "solution": parts["solution"].strip(), "explain": parts.get("explain", "").strip()}


def parse_check(body, where=""):
    lines = [l for l in body.strip("\n").split("\n")]
    q, opts, why, i = [], [], [], 0
    while i < len(lines) and not re.match(r"^- \[[ xX]\] ", lines[i]):
        q.append(lines[i]); i += 1
    while i < len(lines) and re.match(r"^- \[[ xX]\] ", lines[i]):
        m = re.match(r"^- \[([ xX])\] (.*)$", lines[i])
        opts.append({"text": m.group(2).strip(), "correct": m.group(1) in "xX"})
        i += 1
    for l in lines[i:]:
        if l.startswith(">"):
            why.append(l[1:].strip())
        elif l.strip():
            raise ContentError(f"{where}: unexpected line in check block: {l!r}")
    question = "\n".join(q).strip()
    if not question or len(opts) < 2:
        raise ContentError(f"{where}: check needs a question and at least 2 options")
    if sum(o["correct"] for o in opts) != 1:
        raise ContentError(f"{where}: check needs exactly one correct option (question: {question[:60]})")
    if not why:
        raise ContentError(f"{where}: check needs an explanation line starting with '>'")
    return {"kind": "check", "question": question, "options": opts, "why": " ".join(why)}


def extract(body, where=""):
    """Return (markdown_with_placeholders, blocks). Placeholders are lines '@@BLOCK n@@'."""
    blocks = []

    def repl(m):
        lang, info, code = m.group(1).lower(), m.group(2).strip(), m.group(3).rstrip("\n")
        n = len(blocks)
        w = f"{where} block {n + 1}"
        if lang == "exercise":
            b = parse_exercise(code, w)
        elif lang == "check":
            b = parse_check(code, w)
        elif lang in RUNNABLE:
            b = {"kind": "sql", "code": code, "norun": "norun" in info, "error": "error" in info,
                 "caption": re.sub(r"\b(norun|error)\b", "", info).strip()}
        elif lang in STATIC_DIALECTS:
            b = {"kind": "dialect", "lang": lang, "label": STATIC_DIALECTS[lang], "code": code, "caption": info}
        elif lang in OTHER_CODE or lang == "":
            b = {"kind": "code", "lang": lang or "text", "code": code, "caption": info}
        else:
            raise ContentError(f"{w}: unknown fence language {lang!r}")
        blocks.append(b)
        return f"\n@@BLOCK {n}@@\n"

    out = FENCE.sub(repl, body)
    if "```" in out:
        raise ContentError(f"{where}: unbalanced ``` fence")
    return out, blocks


def load(path):
    src = open(path, encoding="utf-8").read()
    meta, body = split_front_matter(src, path)
    md, blocks = extract(body, path)
    return meta, md, blocks
