/* Learning layer: self-checks, lesson completion, spaced review (1, 3, 7, 14 days), progress displays. */
(function () {
  'use strict';
  var S = window.SQLC;
  if (!S) return;
  var INTERVALS = [1, 3, 7, 14];
  var d = S.data();

  function esc(s) { return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;'); }
  function course() { return window.COURSE ? Promise.resolve(window.COURSE) : S.loadScript('assets/js/course-data.js').then(function () { return window.COURSE; }); }

  // ---------- self-checks ----------
  function answer(box) {
    var picked = box.querySelector('input[type=radio]:checked');
    var fb = box.querySelector('.chk-fb'), verdict = box.querySelector('.chk-verdict');
    fb.hidden = false;
    if (!picked) { fb.className = 'chk-fb'; verdict.textContent = 'Choose an answer first.'; box.querySelector('.chk-why').hidden = true; return; }
    box.querySelector('.chk-why').hidden = false;
    var a = box.getAttribute('data-a');
    var ok = picked.value === a;
    box.querySelectorAll('.opt').forEach(function (o) { o.classList.remove('right', 'wrong'); });
    picked.closest('.opt').classList.add(ok ? 'right' : 'wrong');
    if (!ok) box.querySelector('input[value="' + a + '"]').closest('.opt').classList.add('right');
    fb.className = 'chk-fb ' + (ok ? 'ok' : 'bad');
    verdict.textContent = ok ? 'Correct.' : 'Not quite. The correct answer is highlighted.';
    var id = box.getAttribute('data-chk');
    d.chk[id] = { ok: ok ? 1 : 0, t: S.today() };
    var lesson = document.querySelector('article.lesson[data-page]');
    if (!ok && lesson) schedule(lesson.getAttribute('data-page'), 0);
    S.touch();
  }
  document.addEventListener('click', function (e) {
    var b = e.target.closest('.chk [data-act=answer]');
    if (b && !b.closest('#quiz')) answer(b.closest('.chk'));
  });

  // ---------- spaced review ----------
  function schedule(lessonId, step) {
    var cur = d.review[lessonId];
    if (cur && step === 0 && cur.step > 0) { cur.step = 0; cur.due = S.addDays(S.today(), 1); }
    else if (!cur || step === 0) d.review[lessonId] = { step: 0, due: S.addDays(S.today(), INTERVALS[0]) };
    S.save();
  }
  function due() {
    var t = S.today();
    return Object.keys(d.review).filter(function (k) { return d.review[k] && d.review[k].due <= t; });
  }
  function renderReview() {
    var panel = document.getElementById('review');
    if (!panel) return;
    var ids = due();
    if (!ids.length) { panel.hidden = true; return; }
    course().then(function (C) {
      var map = {};
      C.modules.forEach(function (m) { m.lessons.forEach(function (l) { map[l.id] = l; }); });
      var list = panel.querySelector('.review-list');
      var html = '<p>Recall beats rereading. For each lesson, say the key idea to yourself, then compare.</p>';
      ids.slice(0, 6).forEach(function (id) {
        var l = map[id]; if (!l) return;
        var r = d.review[id];
        html += '<div class="review-item" data-id="' + esc(id) + '"><p><span class="ri-t">' + esc(l.title) + '</span>' +
          '<details><summary>Show the key idea</summary>' + l.review + '</details></p><div class="ri-actions">' +
          '<a class="btn" href="' + S.root + l.url + '#check-your-understanding">Retry its questions</a>' +
          '<button type="button" class="btn btn-primary" data-review="ok">I remembered it</button>' +
          '<button type="button" class="btn btn-quiet" data-review="again">Not yet</button></div>' +
          '<span class="sr-only">Review round ' + (r.step + 1) + ' of 4</span></div>';
      });
      if (ids.length > 6) html += '<p>' + (ids.length - 6) + ' more after these.</p>';
      list.innerHTML = html;
      panel.hidden = false;
    });
  }
  document.addEventListener('click', function (e) {
    var b = e.target.closest('.review-item [data-review]');
    if (!b) return;
    var item = b.closest('.review-item'); if (!item) return; var id = item.getAttribute('data-id'), r = d.review[id];
    if (!r) return;
    if (b.getAttribute('data-review') === 'ok') {
      r.step += 1;
      if (r.step >= INTERVALS.length) delete d.review[id];
      else r.due = S.addDays(S.today(), INTERVALS[r.step]);
    } else { r.step = 0; r.due = S.addDays(S.today(), 1); }
    S.touch();
    renderReview();
    var panel = document.getElementById('review');
    var h = panel && panel.querySelector('h2'); if (h && !panel.hidden) { h.setAttribute('tabindex', '-1'); h.focus(); }
  });

  // ---------- lesson completion ----------
  var done = document.querySelector('.lesson-done');
  function paintDone() {
    if (!done) return;
    var id = done.getAttribute('data-lesson'), btn = done.querySelector('[data-act=complete]');
    var isDone = !!d.done[id];
    done.classList.toggle('is-done', isDone);
    btn.textContent = isDone ? 'Completed. Mark as not done' : 'Mark lesson complete';
    btn.setAttribute('aria-pressed', isDone ? 'true' : 'false');
  }
  if (done) {
    paintDone();
    done.querySelector('[data-act=complete]').addEventListener('click', function () {
      var id = done.getAttribute('data-lesson'), note = done.querySelector('.ld-note');
      if (d.done[id]) { delete d.done[id]; note.textContent = 'Marked as not done.'; }
      else {
        d.done[id] = S.today();
        schedule(id, 0);
        var total = document.querySelectorAll('.ex[data-ex]').length, solved = document.querySelectorAll('.ex.solved').length;
        note.textContent = 'Done. This lesson comes back for a quick review tomorrow, then after 3, 7 and 14 days.' +
          (total && solved < total ? ' You solved ' + solved + ' of ' + total + ' exercises; the rest are worth a try before you move on.' : '');
      }
      S.touch(); paintDone(); paintNav();
    });
  }

  // ---------- progress displays ----------
  function paintNav() {
    document.querySelectorAll('a[data-lesson]').forEach(function (a) {
      var ok = !!d.done[a.getAttribute('data-lesson')];
      a.classList.toggle('done', ok);
      var sr = a.querySelector('.sr-done');
      if (ok && !sr) { sr = document.createElement('span'); sr.className = 'sr-only sr-done'; sr.textContent = ' (completed)'; a.appendChild(sr); }
      if (!ok && sr) sr.remove();
    });
    document.querySelectorAll('a[data-quiz]').forEach(function (a) {
      var q = d.quiz[a.getAttribute('data-quiz')];
      var passed = q && q.best >= ((window.COURSE && window.COURSE.quizPass) || 70);
      a.classList.toggle('done', !!passed);
    });
    var mp = document.querySelector('.mod-progress');
    if (mp) {
      var links = document.querySelectorAll('.mod-lessons a[data-lesson]');
      var n = 0; links.forEach(function (a) { if (d.done[a.getAttribute('data-lesson')]) n++; });
      var q = d.quiz[mp.getAttribute('data-module')];
      if (n || q) {
        mp.innerHTML = '<div class="progress" role="progressbar" aria-label="Lessons completed in this module" aria-valuemin="0" aria-valuemax="' + links.length +
          '" aria-valuenow="' + n + '"><span style="width:' + Math.round(100 * n / links.length) + '%"></span></div><p>' + n + ' of ' + links.length +
          ' lessons done' + (q ? ' · best quiz score ' + q.best + '%' : '') + '</p>';
      }
    }
  }
  function paintCourse() {
    var bars = document.querySelectorAll('.mc-bar[data-module]'), overall = document.getElementById('overall'), resume = document.getElementById('resume');
    if (!bars.length && !overall && !resume) return;
    course().then(function (C) {
      var all = 0, doneN = 0;
      C.modules.forEach(function (m) {
        var n = m.lessons.filter(function (l) { return d.done[l.id]; }).length;
        all += m.lessons.length; doneN += n;
        var bar = document.querySelector('.mc-bar[data-module="' + m.slug + '"]');
        if (bar) bar.firstElementChild.style.width = Math.round(100 * n / m.lessons.length) + '%';
        if (bar && n) {
          var a = bar.closest('a'), sr = a.querySelector('.sr-prog');
          if (!sr) { sr = document.createElement('span'); sr.className = 'sr-only sr-prog'; a.appendChild(sr); }
          sr.textContent = ' ' + n + ' of ' + m.lessons.length + ' lessons done';
        }
      });
      if (overall && doneN) {
        overall.innerHTML = '<div class="progress" role="progressbar" aria-label="Course progress" aria-valuemin="0" aria-valuemax="' + all + '" aria-valuenow="' + doneN +
          '"><span style="width:' + Math.round(100 * doneN / all) + '%"></span></div><p>' + doneN + ' of ' + all + ' lessons done</p>';
      }
      if (resume && d.last && d.last.url) {
        resume.innerHTML = 'Pick up where you left off: <a href="' + esc(d.last.url) + '">' + esc(d.last.title) + '</a>';
        resume.hidden = false;
      }
    });
  }

  // ---------- about page: export / import / reset ----------
  var ex = document.getElementById('export-progress'), im = document.getElementById('import-progress'), rs = document.getElementById('reset-progress'), msg = document.getElementById('progress-msg');
  if (ex) ex.addEventListener('click', function () {
    var a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([JSON.stringify(S.data(), null, 1)], { type: 'application/json' }));
    a.download = 'sql-course-progress.json'; document.body.appendChild(a); a.click();
    setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 500);
    msg.textContent = 'Progress exported.';
  });
  if (im) im.addEventListener('change', function () {
    var f = im.files[0]; if (!f) return;
    f.text().then(function (t) {
      var obj = JSON.parse(t);
      if (!obj || typeof obj !== 'object' || !obj.done) throw new Error('bad file');
      S.replace(obj); d = S.data(); msg.textContent = 'Progress imported.';
    }).catch(function () { msg.textContent = 'That file is not a progress export from this course.'; });
  });
  if (rs) rs.addEventListener('click', function () {
    if (window.confirm('Reset all progress, quiz scores and your review schedule in this browser?')) { S.reset(); d = S.data(); msg.textContent = 'Progress reset.'; }
  });

  // restore answered state of checks (show nothing, just keep it simple and private)
  paintNav(); paintCourse(); renderReview();
  window.SQLCLearn = { schedule: schedule, paintNav: paintNav };
}());
