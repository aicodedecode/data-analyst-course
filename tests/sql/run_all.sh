#!/usr/bin/env bash
# Full quality gate against a local server that mimics GitHub Pages.
# Usage: bash tests/run_all.sh                                                  (local)
#        bash tests/run_all.sh https://aicodedecode.github.io/SQL-Analyst-course/  (live)
set -euo pipefail
cd "$(dirname "$0")/.."
BASE="${1:-http://127.0.0.1:8765/SQL-Analyst-course/}"
if [[ "$BASE" == http://127.0.0.1* ]]; then
  python tests/serve.py 8765 >/dev/null 2>&1 &
  SERVER=$!
  trap 'kill $SERVER' EXIT
  sleep 1
fi
python tools/check_content.py          # every SQL block + solution executed in sql.js (Node)
python tests/validate_html.py
python tests/check_external.py --skip-own-repo
python tests/crawl.py "$BASE"           # 1440px + 390px, links, console, overflow, meta
python tests/a11y.py "$BASE"            # axe-core, light + dark, zero violations
python tests/exercises.py "$BASE"       # every example run + every solution checked in the browser UI
python tests/interactions.py "$BASE"
echo "All checks passed."
