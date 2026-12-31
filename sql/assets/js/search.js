/* Client-side search over lessons, case studies, interview questions, glossary and reference. */
(function () {
  'use strict';
  var input = document.getElementById('q'), list = document.getElementById('results'), status = document.getElementById('search-status');
  var IDX = window.SEARCH_INDEX || [], root = (window.SQLC && window.SQLC.root) || './';
  if (!input) return;
  function esc(s) { return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;'); }
  function norm(s) { return String(s).toLowerCase(); }
  IDX.forEach(function (e) { e._t = norm(e.t); e._x = norm(e.x + ' ' + e.s); });
  function mark(text, terms) {
    var out = esc(text);
    terms.forEach(function (t) { if (t.length > 1) out = out.replace(new RegExp('(' + t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + ')', 'ig'), '<mark>$1</mark>'); });
    return out;
  }
  function snippet(x, terms) {
    var lx = norm(x), i = -1;
    terms.some(function (t) { i = lx.indexOf(t); return i >= 0; });
    if (i < 0) return x.slice(0, 160);
    var s = Math.max(0, i - 60);
    return (s ? '…' : '') + x.slice(s, s + 180) + '…';
  }
  function run() {
    var q = norm(input.value.trim());
    var url = new URL(location.href); if (q) url.searchParams.set('q', input.value.trim()); else url.searchParams.delete('q'); history.replaceState(null, '', url);
    if (q.length < 2) { list.innerHTML = ''; status.textContent = q ? 'Type at least 2 characters.' : ''; return; }
    var terms = q.split(/\s+/).filter(Boolean);
    var hits = [];
    IDX.forEach(function (e) {
      var score = 0, all = true;
      terms.forEach(function (t) {
        var inT = e._t.indexOf(t) >= 0, inX = e._x.indexOf(t) >= 0;
        if (!inT && !inX) all = false;
        score += (inT ? 10 : 0) + (inX ? 1 : 0);
      });
      if (e._t === q) score += 30;
      if (e._t.indexOf(q) === 0) score += 8;
      if (all) hits.push({ e: e, s: score + (e.k === 'Lesson' ? 2 : 0) });
    });
    hits.sort(function (a, b) { return b.s - a.s; });
    hits = hits.slice(0, 40);
    status.textContent = hits.length ? hits.length + (hits.length === 40 ? '+' : '') + ' result' + (hits.length === 1 ? '' : 's') : 'No results. Try a shorter or different term.';
    list.innerHTML = hits.map(function (h) {
      var e = h.e;
      return '<li><span class="r-k">' + esc(e.k) + '</span><a href="' + root + e.u + '">' + mark(e.t, terms) + '</a>' + (e.s ? ' <span class="r-k">' + esc(e.s) + '</span>' : '') +
        (e.x ? '<p>' + mark(snippet(e.x, terms), terms) + '</p>' : '') + '</li>';
    }).join('');
  }
  var t = null;
  input.addEventListener('input', function () { clearTimeout(t); t = setTimeout(run, 120); });
  var p = new URLSearchParams(location.search).get('q');
  if (p) { input.value = p; run(); }
  input.focus();
}());
