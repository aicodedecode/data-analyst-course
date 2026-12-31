/* In-browser SQL editors and exercise checker (sql.js, self-hosted).
   Every Run in a lesson uses a FRESH copy of the database, so examples never affect each other.
   The playground keeps one database until "Reset database". */
(function () {
  'use strict';
  var root = (window.SQLC && window.SQLC.root) || './';
  var SQLp = null, bytesP = null, playDb = null;
  var MAX_ROWS = 500;

  function engine() {
    if (!SQLp) {
      SQLp = window.SQLC.loadScript('assets/vendor/sqljs/sql-wasm.js').then(function () {
        return window.initSqlJs({ locateFile: function (f) { return root + 'assets/vendor/sqljs/' + f; } });
      });
      bytesP = fetch(root + 'assets/db/course.sqlite').then(function (r) {
        if (!r.ok) throw new Error('Could not load the database (HTTP ' + r.status + ')');
        return r.arrayBuffer();
      }).then(function (b) { return new Uint8Array(b); });
    }
    return Promise.all([SQLp, bytesP]);
  }

  function runFresh(sql) {
    return engine().then(function (x) {
      var db = new x[0].Database(new Uint8Array(x[1]));
      try { return { res: db.exec(sql), changed: db.getRowsModified() }; } catch (e) { return { err: e.message || String(e) }; } finally { db.close(); }
    });
  }
  function runPlay(sql) {
    return engine().then(function (x) {
      if (!playDb) playDb = new x[0].Database(new Uint8Array(x[1]));
      try { return { res: playDb.exec(sql), changed: playDb.getRowsModified() }; } catch (e) { return { err: e.message || String(e) }; }
    });
  }

  // ---------- highlighter (mirrors tools/build.py) ----------
  var KW = ('SELECT FROM WHERE GROUP BY HAVING ORDER JOIN LEFT RIGHT INNER FULL OUTER CROSS NATURAL ON USING AS AND OR NOT IN IS NULL CASE WHEN THEN ELSE END ' +
    'DISTINCT TOP LIMIT OFFSET FETCH NEXT FIRST ONLY ROWS ROW OVER PARTITION RANGE GROUPS BETWEEN UNBOUNDED PRECEDING FOLLOWING CURRENT WITH RECURSIVE UNION ALL ' +
    'INTERSECT EXCEPT MINUS INSERT INTO VALUES UPDATE SET DELETE CREATE ALTER DROP TABLE VIEW INDEX UNIQUE PRIMARY KEY FOREIGN REFERENCES CHECK DEFAULT CONSTRAINT ' +
    'IF EXISTS LIKE ILIKE GLOB ESCAPE ASC DESC NULLS BEGIN COMMIT ROLLBACK TRANSACTION SAVEPOINT RELEASE CONFLICT DO NOTHING RETURNING EXPLAIN QUERY PLAN ANALYZE ' +
    'PRAGMA WINDOW FILTER MATERIALIZED TEMP TEMPORARY REPLACE ADD COLUMN RENAME TO TRUE FALSE INTEGER INT REAL TEXT NUMERIC DECIMAL VARCHAR CHAR DATE TIMESTAMP ' +
    'BOOLEAN BIGINT FLOAT DOUBLE PRECISION SERIAL IDENTITY AUTOINCREMENT MERGE MATCHED TRUNCATE GRANT REVOKE DECLARE PIVOT UNPIVOT FOR QUALIFY INTERVAL LATERAL ' +
    'APPLY ANY SOME TIES PERCENT GO EXEC PROCEDURE FUNCTION RETURNS LANGUAGE CASCADE').split(' ');
  var KWS = {}; KW.forEach(function (k) { KWS[k] = 1; });
  var FN_OK = { REPLACE: 1, LEFT: 1, RIGHT: 1, IF: 1, FILTER: 1, DATE: 1, CHAR: 1 };
  var RX = /(--[^\n]*|\/\*[\s\S]*?\*\/)|('(?:[^']|'')*'?)|("(?:[^"]|"")*"|`[^`]*`|\[[A-Za-z_ ][^\]\n]*\])|(\b\d+(?:\.\d+)?\b)|([A-Za-z_][A-Za-z0-9_]*)/g;
  function esc(s) { return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;'); }
  function highlight(code) {
    var out = '', pos = 0, m;
    RX.lastIndex = 0;
    while ((m = RX.exec(code))) {
      out += esc(code.slice(pos, m.index));
      var v = m[0];
      if (m[1]) out += '<span class="c">' + esc(v) + '</span>';
      else if (m[2]) out += '<span class="s">' + esc(v) + '</span>';
      else if (m[3]) out += '<span class="q">' + esc(v) + '</span>';
      else if (m[4]) out += '<span class="m">' + v + '</span>';
      else {
        var nxt = code.charAt(RX.lastIndex), up = v.toUpperCase();
        if (KWS[up] && !(nxt === '(' && FN_OK[up])) out += '<span class="k">' + esc(v) + '</span>';
        else if (nxt === '(') out += '<span class="f">' + esc(v) + '</span>';
        else out += esc(v);
      }
      pos = RX.lastIndex;
    }
    return out + esc(code.slice(pos));
  }

  // ---------- editor behaviour ----------
  function setupEditor(box) {
    var ta = box.querySelector('.ed-ta'), hl = box.querySelector('.ed-hl code');
    if (!ta || ta._ready) return;
    ta._ready = true;
    var releaseTab = false;
    function paint() { hl.innerHTML = highlight(ta.value) + '\n'; }
    function fit() {
      ta.style.height = 'auto';
      var h = Math.min(Math.max(ta.scrollHeight + 2, 88), 520);
      ta.style.height = h + 'px';
    }
    function sync() { var pre = hl.parentNode; pre.scrollTop = ta.scrollTop; pre.scrollLeft = ta.scrollLeft; }
    ta.addEventListener('input', function () { paint(); fit(); sync(); });
    ta.addEventListener('scroll', sync);
    ta.addEventListener('keydown', function (e) {
      if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
        e.preventDefault();
        var fig = ta.closest('.sql-run, .ex');
        var btn = fig && fig.querySelector('[data-act=run]');
        if (btn) btn.click();
        return;
      }
      if (e.key === 'Escape') { releaseTab = true; return; }
      if (e.key === 'Tab' && !e.shiftKey && !releaseTab && !e.ctrlKey && !e.altKey && !e.metaKey) {
        e.preventDefault();
        var s = ta.selectionStart, en = ta.selectionEnd;
        ta.setRangeText('  ', s, en, 'end');
        paint(); sync();
        return;
      }
      if (e.key !== 'Tab') releaseTab = false;
    });
    ta.addEventListener('blur', function () { releaseTab = false; });
    paint(); fit();
    ta.setAttribute('aria-describedby', ensureHelp());
  }
  var helpId = null;
  function ensureHelp() {
    if (!helpId) {
      helpId = 'ed-help';
      var p = document.createElement('p');
      p.id = helpId; p.className = 'sr-only';
      p.textContent = 'SQL editor. Ctrl plus Enter runs the query. Tab inserts spaces; press Escape, then Tab, to move to the next control.';
      (document.getElementById('main') || document.body).appendChild(p);
    }
    return helpId;
  }

  function fmt(v) {
    if (v === null || v === undefined) return '<td class="null">NULL</td>';
    if (typeof v === 'number') {
      var s = Number.isInteger(v) ? String(v) : String(Math.round(v * 1e6) / 1e6);
      return '<td class="num">' + s + '</td>';
    }
    if (v instanceof Uint8Array) return '<td class="null">[' + v.length + ' bytes]</td>';
    return '<td>' + esc(String(v)) + '</td>';
  }
  function renderResult(out, r, expectError) {
    if (r.err) {
      out.innerHTML = '<p class="msg err"><strong>' + (expectError ? 'Error, as expected: ' : 'Error: ') + '</strong><code>' + esc(r.err) + '</code></p>';
      return;
    }
    var res = r.res;
    if (!res.length) {
      out.innerHTML = '<p class="msg">The statement ran. It returned no rows' + (r.changed ? ' and changed ' + r.changed + ' row' + (r.changed === 1 ? '' : 's') : '') + '.</p>';
      return;
    }
    var t = res[res.length - 1];
    var h = '<table><thead><tr>' + t.columns.map(function (c) { return '<th scope="col">' + esc(c) + '</th>'; }).join('') + '</tr></thead><tbody>';
    var n = Math.min(t.values.length, MAX_ROWS);
    for (var i = 0; i < n; i++) h += '<tr>' + t.values[i].map(fmt).join('') + '</tr>';
    h += '</tbody></table>';
    if (!t.values.length) h += '<p class="more">0 rows</p>';
    else if (t.values.length > MAX_ROWS) h += '<p class="more">Showing the first ' + MAX_ROWS + ' of ' + t.values.length.toLocaleString('en-US') + ' rows.</p>';
    out.innerHTML = h;
    out.setAttribute('tabindex', '0');
    out.setAttribute('role', 'region');
    out.setAttribute('aria-label', 'Query result');
  }
  function status(fig, text) { var s = fig.querySelector('.ed-status'); if (s) s.textContent = text; }
  function lastRows(r) { var t = r.res && r.res.length ? r.res[r.res.length - 1] : null; return t ? t.values.length : 0; }

  var solCache = {};
  function solutionResult(fig) {
    var id = fig.getAttribute('data-ex');
    if (!solCache[id]) {
      var src = fig.querySelector('template.sol-src');
      var sql = src ? (src.content ? src.content.textContent : src.textContent) : '';
      if (!sql && src) sql = src.innerHTML.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&#x27;/g, "'").replace(/&amp;/g, '&');
      solCache[id] = runFresh(sql);
    }
    return solCache[id];
  }

  function markSolved(fig) {
    fig.classList.add('solved');
    var id = fig.getAttribute('data-ex');
    if (window.SQLC && id) { var d = window.SQLC.data(); d.ex[id] = 1; window.SQLC.touch(); }
    document.dispatchEvent(new CustomEvent('sqlc:solved', { detail: { id: id } }));
  }

  function act(fig, what, btn) {
    var ta = fig.querySelector('.ed-ta');
    var out = fig.querySelector('.ed-out');
    var playground = fig.getAttribute('data-kind') === 'playground';
    if (what === 'reset') {
      ta.value = ta.defaultValue; ta.dispatchEvent(new Event('input'));
      out.innerHTML = ''; status(fig, '');
      var v = fig.querySelector('.ex-verdict'); if (v) { v.textContent = ''; v.className = 'ex-verdict'; }
      ta.focus();
      return;
    }
    if (what === 'reset-db') { if (playDb) { playDb.close(); playDb = null; } out.innerHTML = '<p class="msg">Database reset to the original data.</p>'; status(fig, ''); return; }
    if (what === 'load-solution') {
      var code = fig.querySelector('.sol-code');
      ta.value = code.textContent; ta.dispatchEvent(new Event('input')); ta.focus();
      return;
    }
    if (what === 'csv') {
      if (!fig._last || !fig._last.res || !fig._last.res.length) { status(fig, 'Run a query that returns rows first.'); return; }
      var t = fig._last.res[fig._last.res.length - 1];
      var q = function (x) { if (x === null || x === undefined) return ''; var s = String(x); return /[",\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s; };
      var csv = [t.columns.map(q).join(',')].concat(t.values.map(function (r) { return r.map(q).join(','); })).join('\n');
      var a = document.createElement('a');
      a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv' })); a.download = 'query-result.csv';
      document.body.appendChild(a); a.click(); setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 500);
      return;
    }
    if (what !== 'run' && what !== 'check') return;
    var sql = ta.value;
    if (!sql.trim() || /^\s*(--[^\n]*\s*)*$/.test(sql)) { status(fig, 'Write a query first.'); return; }
    if (btn) btn.disabled = true;
    status(fig, SQLp ? 'Running…' : 'Loading the database…');
    var t0 = performance.now();
    var p = playground ? runPlay(sql) : runFresh(sql);
    p.then(function (r) {
      fig._last = r;
      var ms = Math.round(performance.now() - t0);
      renderResult(out, r, fig.classList.contains('expect-error'));
      status(fig, r.err ? 'Error' : (r.res.length ? lastRows(r).toLocaleString('en-US') + ' row' + (lastRows(r) === 1 ? '' : 's') + ' · ' + ms + ' ms' : 'Done · ' + ms + ' ms'));
      if (what === 'check' && fig.classList.contains('ex')) {
        var verdict = fig.querySelector('.ex-verdict');
        if (r.err) { verdict.className = 'ex-verdict bad'; verdict.textContent = 'Your query has an error. Fix it, then check again.'; return; }
        return solutionResult(fig).then(function (s) {
          if (s.err) { verdict.className = 'ex-verdict bad'; verdict.textContent = 'The checker could not run the reference solution.'; return; }
          var c = window.SQLCheck.compare(r.res, s.res, fig.getAttribute('data-ordered') === '1');
          verdict.className = 'ex-verdict ' + (c.ok ? 'ok' : 'bad');
          verdict.textContent = c.message;
          if (c.ok) markSolved(fig);
        });
      }
    }).catch(function (e) {
      out.innerHTML = '<p class="msg err"><strong>Could not start the SQL engine: </strong>' + esc(e.message || String(e)) + '</p>';
      status(fig, '');
    }).then(function () { if (btn) btn.disabled = false; });
  }

  function init() {
    document.querySelectorAll('.ed').forEach(setupEditor);
    var d = window.SQLC ? window.SQLC.data() : { ex: {} };
    document.querySelectorAll('.ex[data-ex]').forEach(function (fig) { if (d.ex[fig.getAttribute('data-ex')]) fig.classList.add('solved'); });
    document.addEventListener('click', function (e) {
      var b = e.target.closest('[data-act]');
      if (!b) return;
      var fig = b.closest('.sql-run, .ex');
      if (fig) act(fig, b.getAttribute('data-act'), b);
    });
    document.querySelectorAll('[data-insert]').forEach(function (b) {
      b.addEventListener('click', function () {
        var fig = document.querySelector('.pg-editor');
        var ta = fig.querySelector('.ed-ta');
        ta.value = b.getAttribute('data-insert'); ta.dispatchEvent(new Event('input'));
        act(fig, 'run', fig.querySelector('[data-act=run]'));
      });
    });
    // warm up the engine when the first editor is about to be used
    var warm = function () { engine().catch(function () {}); document.removeEventListener('focusin', onFocus); };
    var onFocus = function (e) { if (e.target.classList && e.target.classList.contains('ed-ta')) warm(); };
    document.addEventListener('focusin', onFocus);
  }

  window.SQLRunner = { run: runFresh, highlight: highlight, setupEditor: setupEditor, solutionResult: solutionResult, renderResult: renderResult };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
}());
