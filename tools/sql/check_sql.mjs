// Execute every SQL sample and exercise solution in the same engine the browser uses (sql.js).
//   node tools/check_sql.mjs blocks.json   -> prints JSON report, exit 1 on any failure
// Each block runs on a FRESH copy of assets/db/course.sqlite (the browser does the same).
import fs from 'fs';
import path from 'path';
import { createRequire } from 'module';
const require = createRequire(import.meta.url);
const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '../../sql');
const initSqlJs = require(path.join(ROOT, 'assets/vendor/sqljs/sql-wasm.js'));
const SQLCheck = require(path.join(ROOT, 'assets/js/sqlcheck.js'));

const blocks = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const bytes = fs.readFileSync(path.join(ROOT, 'assets/db/course.sqlite'));
const SQL = await initSqlJs({ locateFile: f => path.join(ROOT, 'assets/vendor/sqljs', f) });

function run(sql) {
  const db = new SQL.Database(new Uint8Array(bytes));
  try { return { res: db.exec(sql) }; } catch (e) { return { err: e.message }; } finally { db.close(); }
}

const problems = [];
let nSql = 0, nEx = 0;
for (const b of blocks) {
  const at = `${b.file} #${b.index + 1}`;
  if (b.kind === 'sql') {
    if (b.norun) continue;
    nSql++;
    const r = run(b.code);
    if (b.error) { if (!r.err) problems.push(`${at}: block marked 'error' ran without an error`); continue; }
    if (r.err) { problems.push(`${at}: ${r.err}\n    ${b.code.split('\n').slice(0, 3).join(' | ')}`); continue; }
    if (b.mustReturnRows && (!r.res.length || !r.res[r.res.length - 1].values.length)) problems.push(`${at}: sample returned no rows`);
  } else if (b.kind === 'exercise') {
    nEx++;
    const r = run(b.solution);
    if (r.err) { problems.push(`${at}: solution error: ${r.err}\n    ${b.solution.split('\n').slice(0, 3).join(' | ')}`); continue; }
    const out = r.res[r.res.length - 1];
    if (!out || !out.values.length) { problems.push(`${at}: solution returns no rows (exercises must return at least one row)`); continue; }
    if (out.values.length > 2000) problems.push(`${at}: solution returns ${out.values.length} rows (keep results under 2000)`);
    if (b.ordered && !/order\s+by/i.test(b.solution)) problems.push(`${at}: ordered exercise without ORDER BY in solution`);
    const again = run(b.solution);
    const c = SQLCheck.compare(again.res, r.res, b.ordered);
    if (!c.ok) problems.push(`${at}: solution does not pass its own checker: ${c.message}`);
    if (b.starter) {
      const s = run(b.starter);
      if (!s.err) {
        const cs = SQLCheck.compare(s.res, r.res, b.ordered);
        if (cs.ok) problems.push(`${at}: the starter query already passes the checker (make the learner do the work)`);
      }
    }
  }
}
console.log(JSON.stringify({ samples_run: nSql, exercises_checked: nEx, problems: problems.length }));
for (const p of problems) console.log('PROBLEM ' + p);
process.exit(problems.length ? 1 : 0);
