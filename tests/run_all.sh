#!/usr/bin/env bash
# Full quality gate against a local server that mimics GitHub Pages.
# Usage: bash tests/run_all.sh                                                    (local)
#        bash tests/run_all.sh https://aicodedecode.github.io/data-analyst-course/  (live)
set -euo pipefail
cd "$(dirname "$0")/.."
BASE="${1:-http://127.0.0.1:8765/data-analyst-course/}"
if [[ "$BASE" == http://127.0.0.1* ]]; then
  python tests/serve.py 8765 >/dev/null 2>&1 &
  SERVER=$!
  trap 'kill $SERVER' EXIT
  sleep 1
fi
python tools/sql/check_content.py               # every SQL block + solution executed in sql.js (Node)
python tests/powerbi/check_code.py              # DAX / M / SQL code blocks in the Power BI track
python tests/validate_html.py                   # Nu HTML Checker (if java + vnu.jar) + html5lib
python tests/check_external.py --skip-own-repo
python tests/crawl.py "$BASE"                   # every page: links, console, overflow at 390 + 1440 px
python tests/a11y.py "$BASE"                    # axe-core, light + dark
python tests/sql/exercises.py "${BASE}sql/"     # every SQL example run + every solution checked in the UI
python tests/sql/interactions.py "${BASE}sql/"
python tests/powerbi/interactions.py "${BASE}powerbi/"
python tests/powerbi/learning.py "${BASE}powerbi/"
python tests/excel/interactions.py "${BASE}excel/"
python tests/excel/learning.py "${BASE}excel/"
python tests/hub.py "$BASE"                     # hub: learning path, progress, search, glossary, certificate
echo "All checks passed."
