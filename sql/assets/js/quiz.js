/* Module quiz: this module's questions + 3 interleaved questions from earlier modules, shuffled per attempt. */
(function () {
  'use strict';
  var S = window.SQLC, box = document.getElementById('quiz');
  if (!S || !box || !window.QUIZ_BANK) return;
  var slug = box.getAttribute('data-module'), bank = window.QUIZ_BANK, mod = bank[slug];
  var PASS = 70;
  if (!mod) return;

  function shuffle(a) { a = a.slice(); for (var i = a.length - 1; i > 0; i--) { var j = Math.floor(Math.random() * (i + 1)); var t = a[i]; a[i] = a[j]; a[j] = t; } return a; }

  function build() {
    var qs = mod.q.map(function (q) { return { q: q, from: null }; });
    var earlier = [];
    Object.keys(bank).forEach(function (k) { if (bank[k].n < mod.n) bank[k].q.forEach(function (q) { earlier.push({ q: q, from: bank[k] }); }); });
    qs = shuffle(qs).concat(shuffle(earlier).slice(0, 3));
    qs = shuffle(qs);
    var html = '<div class="quiz-top"><span id="quiz-progress" aria-live="polite">0 of ' + qs.length + ' answered</span><span>Pass mark ' + PASS + '%</span></div>';
    qs.forEach(function (item, i) {
      var q = item.q, order = shuffle(q.o.map(function (_, k) { return k; }));
      html += '<div class="chk" data-i="' + i + '" data-a="' + order.indexOf(q.a) + '"><div class="chk-q" id="qq' + i + '"><span class="chk-n">Question ' + (i + 1) + ' of ' + qs.length +
        (item.from ? ' <span class="tag">Review: module ' + String(item.from.n).padStart(2, '0') + '</span>' : '') + '</span>' + q.q.replace(/<pre>/g, '<pre tabindex="0">') + '</div><div class="opts" role="radiogroup" aria-labelledby="qq' + i + '">' +
        order.map(function (k, j) { return '<label class="opt"><input type="radio" name="q' + i + '" value="' + j + '"><span>' + q.o[k] + '</span></label>'; }).join('') +
        '</div><div class="chk-bar"><button type="button" class="btn btn-check" data-act="answer">Check</button></div>' +
        '<div class="chk-fb" role="status" aria-live="polite" hidden><p class="chk-verdict"></p><p class="chk-why">' + q.why + '</p></div></div>';
    });
    html += '<div id="quiz-end"><button type="button" class="btn btn-primary" id="quiz-finish">See my score</button></div><div id="quiz-result" class="quiz-result" hidden tabindex="-1"></div>';
    box.innerHTML = html;
    box._n = qs.length;
  }

  box.addEventListener('click', function (e) {
    var b = e.target.closest('[data-act=answer]');
    if (b) {
      var c = b.closest('.chk');
      if (c.hasAttribute('data-done')) return;
      var picked = c.querySelector('input:checked'), fb = c.querySelector('.chk-fb'), v = c.querySelector('.chk-verdict'), why = c.querySelector('.chk-why');
      fb.hidden = false;
      if (!picked) { v.textContent = 'Choose an answer first.'; why.hidden = true; fb.className = 'chk-fb'; return; }
      why.hidden = false;
      var a = c.getAttribute('data-a'), ok = picked.value === a;
      picked.closest('.opt').classList.add(ok ? 'right' : 'wrong');
      if (!ok) c.querySelector('input[value="' + a + '"]').closest('.opt').classList.add('right');
      c.querySelectorAll('input').forEach(function (i) { i.disabled = true; });
      b.disabled = true;
      c.setAttribute('data-done', ok ? '1' : '0');
      fb.className = 'chk-fb ' + (ok ? 'ok' : 'bad');
      v.textContent = ok ? 'Correct.' : 'Not quite. The correct answer is highlighted.';
      var n = box.querySelectorAll('.chk[data-done]').length;
      document.getElementById('quiz-progress').textContent = n + ' of ' + box._n + ' answered';
      return;
    }
    if (e.target.id === 'quiz-finish') finish();
    if (e.target.id === 'quiz-retry') { build(); box.querySelector('.chk input').focus(); }
  });

  function finish() {
    var answered = box.querySelectorAll('.chk[data-done]').length, right = box.querySelectorAll('.chk[data-done="1"]').length;
    var res = document.getElementById('quiz-result');
    if (answered < box._n) {
      res.hidden = false; res.className = 'quiz-result';
      res.innerHTML = '<p>You have answered ' + answered + ' of ' + box._n + ' questions. Unanswered questions count as wrong. <button type="button" class="btn btn-primary" id="quiz-force">Score it anyway</button></p>';
      res.focus();
      document.getElementById('quiz-force').addEventListener('click', function () { score(right); });
      return;
    }
    score(right);
  }
  function score(right) {
    var pct = Math.round(100 * right / box._n), pass = pct >= PASS, res = document.getElementById('quiz-result');
    var d = S.data(), prev = d.quiz[slug];
    d.quiz[slug] = { best: Math.max(pct, prev ? prev.best : 0), last: pct, t: S.today() };
    S.touch();
    res.hidden = false;
    res.className = 'quiz-result ' + (pass ? 'pass' : 'fail');
    res.innerHTML = '<h2>' + (pass ? 'Passed' : 'Not passed yet') + '</h2><p class="score">' + pct + '%</p><p>' + right + ' of ' + box._n + ' correct. ' +
      (pass ? 'This module counts toward your certificate.' : 'You need ' + PASS + '%. Reread the explanations above, revisit the lessons they point to, and try again: the questions are reshuffled.') +
      ' Best score: ' + d.quiz[slug].best + '%.</p><p><button type="button" class="btn" id="quiz-retry">Take it again</button></p>';
    res.focus();
    if (window.SQLCLearn) window.SQLCLearn.paintNav();
  }
  build();
}());
