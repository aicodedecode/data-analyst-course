/* Data Analyst Course hub: progress across tracks, merged search, glossary filter, full certificate.
   Reads the progress each track saves in this browser (Excel: xl-course-v1, SQL: sqlc-progress-v1, Power BI: pbi-course-v1). */
(function () {
  'use strict';
  function esc(s) { return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;'); }
  function read(key) { try { var d = JSON.parse(localStorage.getItem(key) || '{}'); return d && typeof d === 'object' ? d : {}; } catch (e) { return {}; } }
  function $(sel) { return document.querySelector(sel); }
  function setText(sel, v) { var el = $(sel); if (el) el.textContent = v; }

  /* ---------------- progress */
  function status() {
    var H = window.HUB;
    if (!H) return null;
    var s = read('sqlc-progress-v1'), p = read('pbi-course-v1');
    var sDone = s.done || {}, sQuiz = s.quiz || {};
    var sqlDone = H.sql.lessons.filter(function (id) { return sDone[id]; }).length;
    var sqlQuizzes = H.sql.quizzes.filter(function (q) { return sQuiz[q] && sQuiz[q].best >= H.sql.quizPass; }).length;
    var sqlExam = s.exam && typeof s.exam.best === 'number' ? s.exam.best : null;
    function modTrack(store, T) {
      var done = store.done || {}, quiz = store.quiz || {}, r = { done: 0, total: 0, mods: 0, modTotal: T.modules.length };
      T.modules.forEach(function (m) {
        var d = m.lessons.filter(function (id) { return done[id]; }).length;
        r.total += m.lessons.length; r.done += d;
        if (d === m.lessons.length && typeof quiz[m.id] === 'number' && quiz[m.id] >= T.quizPass) r.mods++;
      });
      r.exam = store.exam && typeof store.exam.best === 'number' ? store.exam.best : null;
      r.cert = r.mods === r.modTotal && r.exam !== null && r.exam >= T.examPass;
      return r;
    }
    var pb = modTrack(p, H.powerbi), xl = modTrack(read('xl-course-v1'), H.excel);
    return {
      sql: { done: sqlDone, total: H.sql.lessons.length, quizzes: sqlQuizzes, quizTotal: H.sql.quizzes.length, exam: sqlExam,
             cert: sqlQuizzes === H.sql.quizzes.length && sqlExam !== null && sqlExam >= H.sql.examPass },
      powerbi: pb,
      excel: xl
    };
  }
  function pct(a, b) { return b ? Math.round(100 * a / b) : 0; }

  var st = status();
  if (st && $('[data-kpi="sql-lessons"]')) {
    setText('[data-kpi="sql-lessons"]', st.sql.done + ' / ' + st.sql.total);
    setText('[data-kpi="pbi-lessons"]', st.powerbi.done + ' / ' + st.powerbi.total);
    setText('[data-kpi="sql-exam"]', st.sql.exam === null ? 'Not taken' : 'Best ' + st.sql.exam + '%');
    setText('[data-kpi="pbi-exam"]', st.powerbi.exam === null ? 'Not taken' : 'Best ' + st.powerbi.exam + '%');
    setText('[data-kpi="xl-lessons"]', st.excel.done + ' / ' + st.excel.total);
    setText('[data-kpi="xl-exam"]', st.excel.exam === null ? 'Not taken' : 'Best ' + st.excel.exam + '%');
    var all = pct(st.excel.done + st.sql.done + st.powerbi.done, st.excel.total + st.sql.total + st.powerbi.total);
    setText('[data-kpi="overall"]', all + '%');
    var ob = $('[data-overall-bar]'); if (ob) ob.style.width = all + '%';
    [['excel', st.excel], ['sql', st.sql], ['powerbi', st.powerbi]].forEach(function (t) {
      var v = pct(t[1].done, t[1].total);
      setText('[data-track-pct="' + t[0] + '"]', v + '%');
      var b = $('[data-track-bar="' + t[0] + '"]'); if (b) b.style.width = v + '%';
    });
  }

  /* ---------------- full certificate */
  var certList = document.getElementById('hub-cert-list');
  if (certList && st) {
    var items = [
      { ok: st.excel.cert, html: '<a href="../excel/certificate/index.html">Excel track certificate</a>: ' + st.excel.mods + ' of ' + st.excel.modTotal + ' modules complete, final exam ' + (st.excel.exam === null ? 'not taken' : 'best ' + st.excel.exam + '%') + ' (70% needed)' },
      { ok: st.sql.cert, html: '<a href="../sql/certificate/index.html">SQL track certificate</a>: ' + st.sql.quizzes + ' of ' + st.sql.quizTotal + ' module quizzes passed, final exam ' + (st.sql.exam === null ? 'not taken' : 'best ' + st.sql.exam + '%') + ' (75% needed)' },
      { ok: st.powerbi.cert, html: '<a href="../powerbi/certificate/index.html">Power BI track certificate</a>: ' + st.powerbi.mods + ' of ' + st.powerbi.modTotal + ' modules complete, mock exam ' + (st.powerbi.exam === null ? 'not taken' : 'best ' + st.powerbi.exam + '%') + ' (70% needed)' }
    ];
    certList.innerHTML = items.map(function (i) { return '<li class="' + (i.ok ? 'ok' : '') + '">' + (i.ok ? '✓ ' : '') + i.html + '<span class="sr-only">' + (i.ok ? ' earned' : ' not earned yet') + '</span></li>'; }).join('');
    if (st.excel.cert && st.sql.cert && st.powerbi.cert) {
      var form = document.getElementById('hub-cert-form'); form.hidden = false;
      document.getElementById('hub-cert-make').addEventListener('click', function () {
        var inp = document.getElementById('hub-cert-name'), name = inp.value.trim();
        if (!name) { inp.focus(); return; }
        drawCert(name, st);
      });
    }
  }
  function drawCert(name, st) {
    var cv = document.getElementById('hub-cert-canvas'), x = cv.getContext('2d'), W = cv.width, H = cv.height;
    var go = function () {
      x.fillStyle = '#fbf8f1'; x.fillRect(0, 0, W, H);
      x.strokeStyle = '#0b5d57'; x.lineWidth = 6; x.strokeRect(40, 40, W - 80, H - 80);
      x.strokeStyle = '#c9bfa8'; x.lineWidth = 1.5; x.strokeRect(62, 62, W - 124, H - 124);
      x.textAlign = 'center';
      x.fillStyle = '#9c4510'; x.font = '600 26px "Source Sans 3", sans-serif'; x.fillText('CERTIFICATE OF COMPLETION', W / 2, 220);
      x.fillStyle = '#1d232b'; x.font = '600 44px Fraunces, Georgia, serif'; x.fillText('This certifies that', W / 2, 330);
      var size = 92; x.font = '700 ' + size + 'px Fraunces, Georgia, serif';
      while (x.measureText(name).width > W - 300 && size > 40) { size -= 4; x.font = '700 ' + size + 'px Fraunces, Georgia, serif'; }
      x.fillStyle = '#0b5d57'; x.fillText(name, W / 2, 460);
      x.fillStyle = '#1d232b'; x.font = '400 34px "Source Sans 3", sans-serif';
      x.fillText('completed the Data Analyst Course: the Excel track (exam ' + st.excel.exam + '%),', W / 2, 560);
      x.fillText('the SQL track (exam ' + st.sql.exam + '%) and the Power BI track (mock exam ' + st.powerbi.exam + '%)', W / 2, 610);
      var d = new Date();
      x.font = '400 28px "Source Sans 3", sans-serif'; x.fillStyle = '#5b6470';
      x.fillText('Issued ' + d.toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' }), W / 2, 720);
      x.fillText('Created by Harsh Vardhan Singh (Paytm) and Abhit Tomar', W / 2, 900);
      x.fillText('aicodedecode.github.io/data-analyst-course', W / 2, 950);
      document.getElementById('hub-cert-out').hidden = false;
      var dl = document.getElementById('hub-cert-dl');
      try { dl.href = cv.toDataURL('image/png'); } catch (e) { /* canvas blocked */ }
      document.getElementById('hub-cert-print').onclick = function () { window.print(); };
    };
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(go); else go();
  }

  /* ---------------- glossary filter */
  var gf = document.getElementById('gl-filter');
  if (gf) {
    var terms = Array.prototype.slice.call(document.querySelectorAll('[data-filter-item]'));
    var groups = Array.prototype.slice.call(document.querySelectorAll('[data-filter-group]'));
    var count = document.getElementById('gl-count');
    gf.addEventListener('input', function () {
      var q = gf.value.trim().toLowerCase(), n = 0;
      terms.forEach(function (t) { var show = !q || t.textContent.toLowerCase().indexOf(q) >= 0; t.hidden = !show; if (show) n++; });
      groups.forEach(function (g) { g.hidden = !g.querySelector('[data-filter-item]:not([hidden])'); });
      count.textContent = q ? n + (n === 1 ? ' term' : ' terms') + ' match' : '';
    });
  }

  /* ---------------- merged search */
  var input = document.getElementById('q'), list = document.getElementById('results'), sstat = document.getElementById('search-status');
  if (input && list && window.SEARCH_INDEX) {
    var IDX = window.SEARCH_INDEX;
    IDX.forEach(function (e) { e._t = e.t.toLowerCase(); e._x = (e.x + ' ' + e.s).toLowerCase(); });
    var mark = function (text, ts) {
      var out = esc(text);
      ts.forEach(function (t) { if (t.length > 1) out = out.replace(new RegExp('(' + t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + ')', 'ig'), '<mark>$1</mark>'); });
      return out;
    };
    var run = function () {
      var raw = input.value.trim(), q = raw.toLowerCase();
      var url = new URL(location.href); if (raw) url.searchParams.set('q', raw); else url.searchParams.delete('q'); history.replaceState(null, '', url);
      if (q.length < 2) { list.innerHTML = ''; sstat.textContent = q ? 'Type at least 2 characters.' : ''; return; }
      var ts = q.split(/\s+/).filter(Boolean), hits = [];
      IDX.forEach(function (e) {
        var score = 0, ok = true;
        ts.forEach(function (t) { var a = e._t.indexOf(t) >= 0, b = e._x.indexOf(t) >= 0; if (!a && !b) ok = false; score += (a ? 10 : 0) + (b ? 1 : 0); });
        if (e._t === q) score += 30;
        if (ok) hits.push({ e: e, s: score });
      });
      hits.sort(function (a, b) { return b.s - a.s; });
      hits = hits.slice(0, 50);
      sstat.textContent = hits.length ? hits.length + (hits.length === 50 ? '+' : '') + ' result' + (hits.length === 1 ? '' : 's') : 'No results. Try a shorter or different term.';
      list.innerHTML = hits.map(function (h) {
        var e = h.e, lx = e.x.toLowerCase(), i = -1;
        ts.some(function (t) { i = lx.indexOf(t); return i >= 0; });
        var sn = i < 0 ? e.x.slice(0, 160) : (i > 60 ? '…' : '') + e.x.slice(Math.max(0, i - 60), i + 120) + '…';
        return '<li><a href="' + esc(e.u) + '">' + mark(e.t, ts) + '</a> <span class="r-k">' + esc(e.s) + '</span>' + (e.x ? '<p>' + mark(sn, ts) + '</p>' : '') + '</li>';
      }).join('');
    };
    var timer = null;
    input.addEventListener('input', function () { clearTimeout(timer); timer = setTimeout(run, 120); });
    var q0 = new URLSearchParams(location.search).get('q');
    if (q0) { input.value = q0; run(); }
  }
})();
