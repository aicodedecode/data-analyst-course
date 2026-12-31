/* Site shell: progress store, theme, menu, copy buttons, schema dialog, keyboard shortcut. Loaded first on every page. */
(function () {
  'use strict';
  var KEY = 'sqlc-progress-v1';
  var root = document.documentElement.getAttribute('data-root') || './';

  function load() {
    try { var d = JSON.parse(localStorage.getItem(KEY) || '{}'); return d && typeof d === 'object' ? d : {}; } catch (e) { return {}; }
  }
  var data = load();
  ['done', 'ex', 'chk', 'quiz', 'review', 'days'].forEach(function (k) { if (!data[k] || typeof data[k] !== 'object') data[k] = {}; });
  function save() { try { localStorage.setItem(KEY, JSON.stringify(data)); } catch (e) { /* storage full or blocked */ } }
  function today() { var d = new Date(); return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0'); }
  function addDays(iso, n) { var p = iso.split('-').map(Number); var d = new Date(p[0], p[1] - 1, p[2] + n); return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0'); }

  window.SQLC = {
    root: root,
    data: function () { return data; },
    save: save,
    today: today,
    addDays: addDays,
    touch: function () { data.days[today()] = 1; save(); },
    replace: function (obj) { data = obj; ['done', 'ex', 'chk', 'quiz', 'review', 'days'].forEach(function (k) { if (!data[k] || typeof data[k] !== 'object') data[k] = {}; }); save(); },
    reset: function () { data = { done: {}, ex: {}, chk: {}, quiz: {}, review: {}, days: {} }; save(); },
    loadScript: function (src) {
      return new Promise(function (resolve, reject) {
        var s = document.createElement('script'); s.src = root + src; s.onload = resolve; s.onerror = function () { reject(new Error('Could not load ' + src)); };
        document.head.appendChild(s);
      });
    }
  };

  // theme
  var tbtn = document.getElementById('theme-btn');
  function isDark() {
    var t = document.documentElement.dataset.theme;
    return t ? t === 'dark' : window.matchMedia('(prefers-color-scheme: dark)').matches;
  }
  function syncThemeBtn() { if (tbtn) tbtn.setAttribute('aria-label', isDark() ? 'Switch to light theme' : 'Switch to dark theme'); }
  if (tbtn) {
    syncThemeBtn();
    tbtn.addEventListener('click', function () {
      var next = isDark() ? 'light' : 'dark';
      document.documentElement.dataset.theme = next;
      try { localStorage.setItem('dac-theme', next); } catch (e) { /* ignore */ }
      syncThemeBtn();
    });
  }

  // mobile menu
  var mbtn = document.getElementById('menu-btn'), list = document.getElementById('nav-list');
  if (mbtn && list) {
    mbtn.addEventListener('click', function () {
      var open = list.classList.toggle('open');
      mbtn.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && list.classList.contains('open')) { list.classList.remove('open'); mbtn.setAttribute('aria-expanded', 'false'); mbtn.focus(); }
    });
  }

  // lesson sidebar collapsed by default on small screens
  var ln = document.querySelector('.ln-details');
  if (ln && window.matchMedia('(max-width: 900px)').matches) ln.removeAttribute('open');
  if (ln) {
    ln.querySelector('summary').addEventListener('click', function (e) { if (!window.matchMedia('(max-width: 900px)').matches) e.preventDefault(); });
  }

  // copy buttons
  document.addEventListener('click', function (e) {
    var b = e.target.closest('.btn-copy');
    if (!b) return;
    var code = b.closest('figure').querySelector('pre code');
    var text = code ? code.textContent : '';
    var done = function () { var t = b.textContent; b.textContent = 'Copied'; setTimeout(function () { b.textContent = t; }, 1400); };
    if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(text).then(done, function () {});
    else {
      var ta = document.createElement('textarea'); ta.value = text; ta.setAttribute('readonly', ''); ta.style.position = 'fixed'; ta.style.opacity = '0';
      document.body.appendChild(ta); ta.select();
      try { document.execCommand('copy'); done(); } catch (err) { /* ignore */ }
      document.body.removeChild(ta);
    }
  });

  // schema dialog
  var dlg = null;
  function openSchema(opener) {
    var show = function () {
      if (!dlg) {
        dlg = document.createElement('dialog');
        dlg.className = 'schema-dlg';
        dlg.setAttribute('aria-labelledby', 'sd-title');
        var html = '<div class="sd-head"><h2 id="sd-title">Brightcart tables</h2><button type="button" class="btn btn-quiet" data-close>Close</button></div><div class="sd-body">';
        (window.SCHEMA || []).forEach(function (t) {
          html += '<details><summary>' + t.n + '<span>' + t.r.toLocaleString('en-IN') + ' rows</span></summary><p>' + t.d.replace(/</g, '&lt;') + '</p><ul>' +
            t.c.map(function (c) { return '<li>' + c[0] + ' <span>' + c[1] + '</span></li>'; }).join('') + '</ul></details>';
        });
        html += '<p><a href="' + root + 'reference/datasets.html">Full schema and CSV downloads</a></p></div>';
        dlg.innerHTML = html;
        document.body.appendChild(dlg);
        dlg.addEventListener('click', function (e) { if (e.target === dlg || e.target.hasAttribute('data-close')) dlg.close(); });
        dlg.addEventListener('close', function () { if (dlg._opener) dlg._opener.focus(); });
      }
      dlg._opener = opener;
      dlg.showModal();
    };
    if (window.SCHEMA) show(); else window.SQLC.loadScript('assets/js/schema-data.js').then(show);
  }
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-open-schema]');
    if (b) openSchema(b);
  });

  // "/" focuses search
  document.addEventListener('keydown', function (e) {
    if (e.key !== '/' || e.ctrlKey || e.metaKey || e.altKey) return;
    var t = e.target; if (t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.isContentEditable)) return;
    var q = document.getElementById('q');
    e.preventDefault();
    if (q) q.focus(); else location.href = root + 'search.html';
  });

  // remember the last lesson visited
  var art = document.querySelector('article.lesson[data-page]');
  if (art && document.body.classList.contains('is-lesson')) { data.last = { url: location.pathname, title: (document.querySelector('h1') || {}).textContent || '' }; save(); }
}());
