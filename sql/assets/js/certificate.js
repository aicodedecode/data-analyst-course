/* Certificate: drawn on a canvas in the browser once every module quiz and the final exam are passed. */
(function () {
  'use strict';
  var S = window.SQLC, statusBox = document.getElementById('cert-status');
  if (!S || !statusBox) return;
  function esc(s) { return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;'); }
  S.loadScript('assets/js/course-data.js').then(function () {
    var C = window.COURSE, d = S.data();
    var items = C.modules.map(function (m) {
      var q = d.quiz[m.slug], ok = q && q.best >= C.quizPass;
      return { ok: ok, html: (ok ? '✓ ' : '') + '<a href="../' + m.url.replace('index.html', 'quiz.html') + '">Module ' + String(m.n).padStart(2, '0') + ' quiz: ' + esc(m.title) + '</a>' + (q ? ' (best ' + q.best + '%)' : ' (not taken)') };
    });
    var exOk = d.exam && d.exam.best >= C.examPass;
    items.push({ ok: exOk, html: (exOk ? '✓ ' : '') + '<a href="../exam/index.html">Final exam</a>' + (d.exam ? ' (best ' + d.exam.best + '%)' : ' (not taken)') });
    var all = items.every(function (i) { return i.ok; });
    var n = items.filter(function (i) { return i.ok; }).length;
    statusBox.innerHTML = '<p><strong>' + n + ' of ' + items.length + ' requirements met.</strong>' + (all ? ' You can create your certificate.' : '') + '</p><ul>' +
      items.map(function (i) { return '<li class="' + (i.ok ? 'ok' : '') + '">' + i.html + (i.ok ? '<span class="sr-only"> passed</span>' : '') + '</li>'; }).join('') + '</ul>';
    if (!all) return;
    var form = document.getElementById('cert-form'); form.hidden = false;
    document.getElementById('cert-make').addEventListener('click', function () {
      var name = document.getElementById('cert-name').value.trim();
      if (!name) { document.getElementById('cert-name').focus(); return; }
      draw(name, d);
    });
  });

  function draw(name, d) {
    var cv = document.getElementById('cert-canvas'), x = cv.getContext('2d'), W = cv.width, H = cv.height;
    var go = function () {
      x.fillStyle = '#fbf8f1'; x.fillRect(0, 0, W, H);
      x.strokeStyle = '#0b5d57'; x.lineWidth = 6; x.strokeRect(40, 40, W - 80, H - 80);
      x.strokeStyle = '#c9bfa8'; x.lineWidth = 1.5; x.strokeRect(62, 62, W - 124, H - 124);
      x.fillStyle = '#172029'; x.fillRect(W / 2 - 52, 120, 104, 64);
      x.fillStyle = '#f2ae6b'; x.font = '600 34px "JetBrains Mono", monospace'; x.textAlign = 'center'; x.fillText('>_', W / 2, 165);
      x.fillStyle = '#9c4510'; x.font = '600 26px "Source Sans 3", sans-serif'; x.fillText('CERTIFICATE OF COMPLETION', W / 2, 260);
      x.fillStyle = '#1d232b'; x.font = '600 44px Fraunces, Georgia, serif'; x.fillText('This certifies that', W / 2, 360);
      var size = 92; x.font = '700 ' + size + 'px Fraunces, Georgia, serif';
      while (x.measureText(name).width > W - 300 && size > 40) { size -= 4; x.font = '700 ' + size + 'px Fraunces, Georgia, serif'; }
      x.fillStyle = '#0b5d57'; x.fillText(name, W / 2, 490);
      x.strokeStyle = '#c9bfa8'; x.beginPath(); x.moveTo(W / 2 - 420, 530); x.lineTo(W / 2 + 420, 530); x.stroke();
      x.fillStyle = '#1d232b'; x.font = '400 36px "Source Sans 3", sans-serif';
      x.fillText('has completed SQL for Data Analysts, a 16-module course', W / 2, 610);
      x.fillText('from SQL fundamentals to window functions, cohorts and query performance,', W / 2, 660);
      x.fillText('passing every module quiz and the final exam (best score ' + d.exam.best + '%).', W / 2, 710);
      var dt = new Date().toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' });
      x.font = '600 30px "Source Sans 3", sans-serif'; x.fillText(dt, W / 2 - 330, 900); x.fillText('aicodedecode.github.io/SQL-Analyst-course', W / 2 + 250, 900);
      x.fillStyle = '#535c67'; x.font = '400 24px "Source Sans 3", sans-serif'; x.fillText('Date', W / 2 - 330, 940); x.fillText('Course website', W / 2 + 250, 940);
      x.font = '400 20px "Source Sans 3", sans-serif'; x.fillText('Self-paced course. Generated in the learner\u2019s browser; not an accredited qualification.', W / 2, 1030);
      document.getElementById('cert-out').hidden = false;
      var a = document.getElementById('cert-dl'); a.href = cv.toDataURL('image/png');
      cv.setAttribute('aria-label', 'Certificate of completion for ' + name);
    };
    if (document.fonts && document.fonts.load) Promise.all([document.fonts.load('700 40px Fraunces'), document.fonts.load('400 30px "Source Sans 3"'), document.fonts.load('600 30px "JetBrains Mono"')]).then(go, go); else go();
  }
  document.getElementById('cert-print').addEventListener('click', function () { document.body.classList.add('printing-cert'); window.print(); document.body.classList.remove('printing-cert'); });
}());
