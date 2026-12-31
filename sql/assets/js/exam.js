/* Final exam: timer that survives reloads, saved answers, auto-graded SQL tasks, review after submitting. */
(function () {
  'use strict';
  var S = window.SQLC, form = document.getElementById('exam-form');
  if (!S || !form) return;
  var KEY = 'sqlc-exam-v1', MIN = +form.getAttribute('data-minutes') || 90, PASS = +form.getAttribute('data-pass') || 75;
  var startBox = document.getElementById('exam-start'), bar = document.getElementById('exam-bar'), timer = document.getElementById('exam-timer'),
    count = document.getElementById('exam-count'), result = document.getElementById('exam-result');
  var mcq = Array.prototype.slice.call(form.querySelectorAll('.chk')), tasks = Array.prototype.slice.call(form.querySelectorAll('.ex'));
  var st = load(), tick = null;

  function load() { try { return JSON.parse(localStorage.getItem(KEY) || 'null'); } catch (e) { return null; } }
  function save() { try { localStorage.setItem(KEY, JSON.stringify(st)); } catch (e) { /* ignore */ } }
  function esc(s) { return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;'); }

  mcq.forEach(function (c, i) { c.querySelectorAll('input[type=radio]').forEach(function (r) { r.name = 'x' + i; }); });

  function restore() {
    mcq.forEach(function (c, i) { var v = st.a[i]; if (v !== undefined) { var r = c.querySelector('input[value="' + v + '"]'); if (r) r.checked = true; } });
    tasks.forEach(function (t, i) {
      var v = st.s[i];
      if (typeof v === 'string') { var ta = t.querySelector('.ed-ta'); ta.value = v; ta.dispatchEvent(new Event('input')); }
    });
  }
  function counted() {
    var n = mcq.filter(function (c, i) { return st.a[i] !== undefined; }).length;
    var m = tasks.filter(function (t, i) { return typeof st.s[i] === 'string' && st.s[i].trim() && st.s[i] !== t.querySelector('.ed-ta').defaultValue; }).length;
    count.textContent = n + ' of ' + mcq.length + ' questions, ' + m + ' of ' + tasks.length + ' SQL tasks answered';
  }
  function showTime() {
    var left = Math.max(0, st.start + MIN * 60000 - Date.now()), m = Math.floor(left / 60000), s = Math.floor(left % 60000 / 1000);
    timer.textContent = String(m).padStart(2, '0') + ':' + String(s).padStart(2, '0') + ' left';
    timer.classList.toggle('low', left < 5 * 60000);
    if (left <= 0) { clearInterval(tick); submit(true); }
  }
  function begin() {
    startBox.hidden = true; form.hidden = false; bar.hidden = false; result.hidden = true;
    restore(); counted(); showTime();
    tick = setInterval(showTime, 1000);
  }

  form.addEventListener('change', function (e) {
    if (!st || e.target.type !== 'radio') return;
    var c = e.target.closest('.chk'); st.a[mcq.indexOf(c)] = e.target.value; save(); counted();
  });
  form.addEventListener('input', function (e) {
    if (!st || !e.target.classList.contains('ed-ta')) return;
    st.s[tasks.indexOf(e.target.closest('.ex'))] = e.target.value; save(); counted();
  });

  document.getElementById('exam-go').addEventListener('click', function () {
    st = { start: Date.now(), a: {}, s: {} }; save(); begin();
    var first = form.querySelector('input, textarea'); if (first) first.focus();
  });
  document.getElementById('exam-submit').addEventListener('click', function () {
    var unanswered = mcq.filter(function (c, i) { return st.a[i] === undefined; }).length;
    if (unanswered && !window.confirm(unanswered + ' question' + (unanswered === 1 ? ' is' : 's are') + ' unanswered. Submit anyway?')) return;
    submit(false);
  });

  function submit(timeUp) {
    if (!st || st.done) return;
    st.done = true; save(); clearInterval(tick);
    var btn = document.getElementById('exam-submit'); btn.disabled = true; btn.textContent = 'Grading…';
    var pts = 0, max = mcq.length + tasks.length * 2, rightQ = 0;
    mcq.forEach(function (c, i) {
      var a = c.getAttribute('data-a'), v = st.a[i], ok = v === a;
      if (ok) { pts += 1; rightQ += 1; }
      c.querySelectorAll('input').forEach(function (r) { r.disabled = true; });
      if (v !== undefined) c.querySelector('input[value="' + v + '"]').closest('.opt').classList.add(ok ? 'right' : 'wrong');
      c.querySelector('input[value="' + a + '"]').closest('.opt').classList.add('right');
      var fb = c.querySelector('.chk-fb'); fb.hidden = false; fb.className = 'chk-fb ' + (ok ? 'ok' : 'bad');
      fb.querySelector('.chk-verdict').textContent = ok ? 'Correct.' : (v === undefined ? 'Not answered.' : 'Incorrect.');
    });
    var jobs = tasks.map(function (t, i) {
      var sql = st.s[i] || '', verdict = t.querySelector('.ex-verdict');
      var reveal = function () {
        var src = t.querySelector('template.sol-src'), code = src.content ? src.content.textContent : src.textContent;
        var d = document.createElement('details'); d.className = 'ex-sol';
        d.innerHTML = '<summary>Model solution</summary><pre tabindex="0"><code>' + window.SQLRunner.highlight(code) + '</code></pre>';
        t.appendChild(d);
      };
      if (!sql.trim() || sql === t.querySelector('.ed-ta').defaultValue) { verdict.className = 'ex-verdict bad'; verdict.textContent = 'Not answered.'; reveal(); return Promise.resolve(false); }
      return Promise.all([window.SQLRunner.run(sql), window.SQLRunner.solutionResult(t)]).then(function (r) {
        var ok = false;
        if (r[0].err) { verdict.className = 'ex-verdict bad'; verdict.textContent = 'Your query had an error: ' + r[0].err; }
        else { var c = window.SQLCheck.compare(r[0].res, r[1].res, t.getAttribute('data-ordered') === '1'); ok = c.ok; verdict.className = 'ex-verdict ' + (ok ? 'ok' : 'bad'); verdict.textContent = c.message; }
        reveal();
        return ok;
      });
    });
    Promise.all(jobs).then(function (oks) {
      var rightT = oks.filter(Boolean).length; pts += rightT * 2;
      var pct = Math.round(100 * pts / max), pass = pct >= PASS, d = S.data(), prev = d.exam;
      d.exam = { best: Math.max(pct, prev ? prev.best : 0), last: pct, t: S.today() }; S.touch();
      form.classList.add('reviewing'); bar.hidden = true;
      result.hidden = false; result.className = 'exam-result ' + (pass ? 'pass' : 'fail');
      result.querySelector('.er-body').innerHTML = (timeUp ? '<p><strong>Time is up.</strong> Your answers were submitted automatically.</p>' : '') +
        '<p class="score">' + pct + '%</p><p>' + (pass ? 'Passed. ' : 'Not passed yet (pass mark ' + PASS + '%). ') + rightQ + ' of ' + mcq.length + ' questions and ' + rightT + ' of ' + tasks.length +
        ' SQL tasks correct. Best score: ' + d.exam.best + '%.</p><p>Scroll through the exam to see every explanation and model solution.' +
        (pass ? ' If you have passed every module quiz, <a href="../certificate/index.html">get your certificate</a>.' : ' Review the lessons behind the questions you missed, then retake it.') +
        '</p><p><button type="button" class="btn" id="exam-retake">Retake the exam</button></p>';
      result.focus();
      document.getElementById('exam-retake').addEventListener('click', function () { try { localStorage.removeItem(KEY); } catch (e) { /* ignore */ } location.reload(); });
      st = null; try { localStorage.removeItem(KEY); } catch (e) { /* ignore */ }
    });
  }

  if (st && st.start && !st.done) {
    if (Date.now() < st.start + MIN * 60000) begin();
    else { form.hidden = false; startBox.hidden = true; restore(); submit(true); }
  }
  var best = S.data().exam;
  if (best && startBox) { var p = document.createElement('p'); p.innerHTML = 'Your best score so far: <strong>' + esc(best.best) + '%</strong>.'; startBox.insertBefore(p, startBox.lastElementChild); }
}());
