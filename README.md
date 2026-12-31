# Data Analyst Course

A free, self-paced path from beginner to job-ready data analyst: **Excel → SQL → Power BI → Career**, in plain English.

**Live site: https://aicodedecode.github.io/data-analyst-course/**

Created by **Harsh Vardhan Singh** (Paytm) and **Abhit Tomar**.

## What is inside

| Track | Status | What you get |
|---|---|---|
| Excel for analysts | Coming soon | Formulas, lookups, dynamic arrays, Power Query, PivotTables, dashboards |
| [SQL for Data Analysts](https://aicodedecode.github.io/data-analyst-course/sql/) | Live | 16 modules, 87 lessons, 259 auto-checked exercises in an in-browser SQL editor (sql.js), module quizzes, final exam, 6 case studies, 115 interview questions |
| [Power BI Data Analyst](https://aicodedecode.github.io/data-analyst-course/powerbi/) | Live | 12 modules, 78 lessons, annotated interface diagrams, quizzes, a 59-question PL-300 mock exam, 7 portfolio projects with datasets, 115 interview questions, job-readiness module |
| Career: resume builder and job description analyzer | Coming soon | Client-side resume builder and JD keyword match |

Shared across the site: one learning-path home page with progress across tracks, a merged glossary, search across every track, per-track certificates and a full Data Analyst certificate. Progress is stored only in your browser.

## Layout

```
index.html, about.html, glossary.html, search.html, certificate/, 404.html   hub pages (generated)
sql/        SQL track (generated HTML + hand-written assets/js, assets/css/_main.css, database, CSVs)
powerbi/    Power BI track (generated HTML + assets, CSV datasets)
assets/js/  hub scripts (hub.js hand-written; hub-data.js and search-index.js generated)
tools/      the single build pipeline
  build.py          builds both tracks, then the hub
  sql/              SQL track generator, content (Markdown) and data generator
  powerbi/          Power BI track generator, content and data generator
tests/      quality gate (Playwright, axe-core, Nu HTML Checker)
```

## Build

```bash
pip install markdown pyyaml
python tools/build.py            # every page of both tracks and the hub, search index, sitemap
```

Datasets are generated once and committed: `python tools/sql/gen_data.py` and `python tools/powerbi/gen_data.py` (deterministic).

## Test

```bash
pip install -r tests/requirements.txt && python -m playwright install chromium
bash tests/run_all.sh            # local server under /data-analyst-course/, full gate
```

The gate checks: every SQL example and solution runs (tools/sql/check_content.py), HTML validity (Nu HTML Checker + html5lib), every internal link and asset, console errors, horizontal overflow at 390 px and 1440 px, axe-core in light and dark themes, SQL exercises in the browser, and the interactive features of both tracks.

## Deploy

GitHub Actions (`.github/workflows/pages.yml`) publishes the repository root to GitHub Pages on every push to `main`. One-time setting: Settings → Pages → Build and deployment → Source: **GitHub Actions**.

## Licence

Code: MIT License. Lesson text, exercises and datasets: CC BY 4.0 (see LICENSE-CONTENT.md). Not affiliated with Microsoft; Power BI and Excel are Microsoft trademarks. All companies and people in the datasets are fictional.
