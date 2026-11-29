/* Simulado da prova prática de Anatomia: sorteia 3 dos 8 sistemas + cronômetro de 10:00.
   O estado fica no localStorage, então o tempo continua contando ao abrir cada sistema
   (nas páginas de anatomia aparece um mini-cronômetro flutuante). Sem bibliotecas. */
(function () {
  var KEY = 'diva-simulado', DUR = 10 * 60 * 1000;
  var st = read();

  function read() { try { return JSON.parse(localStorage.getItem(KEY)) || null; } catch (e) { return null; } }
  function save() { try { if (st) localStorage.setItem(KEY, JSON.stringify(st)); else localStorage.removeItem(KEY); } catch (e) {} }
  function left() { if (!st) return DUR; return st.end ? Math.max(0, st.end - Date.now()) : st.left; }
  function pad(n) { return (n < 10 ? '0' : '') + n; }
  function fmt(ms) { var s = Math.ceil(ms / 1000); return pad(Math.floor(s / 60)) + ':' + pad(s % 60); }
  function running() { return !!(st && st.end); }
  function pause() { if (running()) { st.left = left(); st.end = null; save(); } }
  function resume() { if (st && !st.end && st.left > 0) { st.end = Date.now() + st.left; save(); } }
  function toggle() { running() ? pause() : resume(); }

  var beeped = false;
  function finish() {
    st.end = null; st.left = 0; save();
    if (beeped) return; beeped = true;
    try { if (navigator.vibrate) navigator.vibrate([300, 120, 300]); } catch (e) {}
    try {
      var A = window.AudioContext || window.webkitAudioContext, ctx = new A();
      [0, 0.35, 0.7].forEach(function (t) {
        var o = ctx.createOscillator(), g = ctx.createGain();
        o.frequency.value = 880; o.connect(g); g.connect(ctx.destination);
        g.gain.setValueAtTime(0.0001, ctx.currentTime + t);
        g.gain.exponentialRampToValueAtTime(0.25, ctx.currentTime + t + 0.02);
        g.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + t + 0.28);
        o.start(ctx.currentTime + t); o.stop(ctx.currentTime + t + 0.3);
      });
    } catch (e) {}
  }

  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }

  /* ---------------- Widget da página inicial ---------------- */
  var box = document.getElementById('simulado');
  if (box) {
    var data = [];
    try { data = JSON.parse(document.getElementById('sim-data').textContent); } catch (e) {}
    var $ = function (id) { return document.getElementById(id); };
    var tEl = $('sim-time'), bar = $('sim-bar'), status = $('sim-status'), picks = $('sim-picks');
    var bDraw = $('sim-draw'), bTog = $('sim-toggle'), bReset = $('sim-reset'), bClear = $('sim-clear');

    var draw = function () {
      var pool = data.slice();
      for (var i = pool.length - 1; i > 0; i--) { var j = Math.floor(Math.random() * (i + 1)), x = pool[i]; pool[i] = pool[j]; pool[j] = x; }
      st = { picks: pool.slice(0, 3), end: Date.now() + DUR, left: DUR };
      beeped = false; save(); renderPicks(true); tick();
    };
    var renderPicks = function (anim) {
      picks.textContent = '';
      var list = st ? st.picks : [null, null, null];
      list.forEach(function (p, i) {
        var a;
        if (!p) { a = el('div', 'sim-pick sim-pick-empty', '?'); }
        else {
          a = el('a', 'sim-pick'); a.href = p.href;
          a.appendChild(el('span', 'sim-pick-n', String(i + 1)));
          a.appendChild(el('span', 'sim-pick-icon', p.icon));
          a.appendChild(el('span', 'sim-pick-title', p.title));
          a.appendChild(el('span', 'sim-pick-go', '→'));
          if (anim) { a.classList.add('sim-pop'); a.style.animationDelay = (i * 120) + 'ms'; }
        }
        picks.appendChild(a);
      });
    };
    var tick = function () {
      if (st && st.end && left() <= 0) finish();
      var ms = left(), on = running(), done = !!(st && st.left === 0 && !st.end);
      tEl.textContent = fmt(ms);
      bar.style.width = (ms / DUR * 100) + '%';
      box.classList.toggle('is-done', done);
      box.classList.toggle('is-paused', !!st && !on && !done);
      status.textContent = !st ? 'pronto para sortear' : done ? 'tempo esgotado!' : on ? 'valendo — boa prova' : 'pausado';
      bDraw.textContent = st ? 'Novo sorteio' : 'Sortear 3 sistemas';
      bTog.hidden = bReset.hidden = bClear.hidden = !st;
      bTog.hidden = !st || done;
      bTog.textContent = on ? 'Pausar' : (st && st.left === DUR ? 'Iniciar' : 'Continuar');
    };
    bDraw.addEventListener('click', draw);
    bTog.addEventListener('click', function () { toggle(); tick(); });
    bReset.addEventListener('click', function () { if (!st) return; st.end = null; st.left = DUR; beeped = false; save(); tick(); });
    bClear.addEventListener('click', function () { st = null; save(); renderPicks(false); tick(); });
    window.addEventListener('storage', function () { st = read(); renderPicks(false); tick(); });
    renderPicks(false); tick();
    setInterval(tick, 250);
    return;
  }

  /* ---------------- Mini-cronômetro nas páginas de anatomia ---------------- */
  if (!st || !st.picks) return;
  var slug = document.body.dataset.page;
  var pill = el('div', 'sim-pill');
  var t = el('span', 'sim-pill-time');
  var btn = el('button', 'sim-pill-btn'); btn.type = 'button';
  var link = el('a', 'sim-pill-link', 'Simulado'); link.href = 'index.html#simulado';
  var mine = st.picks.some(function (p) { return p.slug === slug; });
  if (mine) pill.classList.add('is-mine');
  link.title = 'Sorteados: ' + st.picks.map(function (p) { return p.title; }).join(', ');
  pill.appendChild(link); pill.appendChild(t); pill.appendChild(btn);
  btn.addEventListener('click', function () {
    if (st && st.left === 0 && !st.end) { st = null; save(); pill.remove(); return; }
    toggle(); upd();
  });
  function upd() {
    if (!st) return;
    if (st.end && left() <= 0) finish();
    var done = st.left === 0 && !st.end;
    t.textContent = done ? 'Tempo!' : fmt(left());
    pill.classList.toggle('is-done', done);
    btn.textContent = done ? '✕' : running() ? '❚❚' : '▶';
    btn.setAttribute('aria-label', done ? 'Fechar' : running() ? 'Pausar' : 'Continuar');
  }
  // só aparece se o simulado já começou (rodando, pausado no meio ou esgotado)
  if (!running() && st.left === DUR) return;
  document.body.appendChild(pill);
  upd(); setInterval(upd, 250);
  window.addEventListener('storage', function () { st = read(); if (!st) pill.remove(); else upd(); });
})();
