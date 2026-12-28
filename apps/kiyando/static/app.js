// Kiyando Teacher — attempt runner and checker highlighting. No external libraries.
(function () {
  const csrf = document.querySelector('meta[name=csrf]').content;
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  // ---------- checker: annotate text with marks/issues ----------
  const annot = document.getElementById('annot');
  if (annot) {
    const text = annot.dataset.text, marks = JSON.parse(annot.dataset.marks || '[]');
    const rank = { error: 0, warning: 1, english: 1, proposed: 1, info: 3, unknown: 3, approved: 2, everyday: 4 };
    const best = {};
    marks.forEach(m => {
      const st = m.severity || m.status, k = m.start + ':' + m.end;
      if (!best[k] || (rank[st] ?? 5) < (rank[best[k].st] ?? 5)) best[k] = { st, start: m.start, end: m.end, msg: m.message || '' };
      else if (m.message) best[k].msg += ' · ' + m.message;
    });
    const spans = Object.values(best).sort((a, b) => a.start - b.start);
    let out = '', pos = 0;
    spans.forEach(s => {
      if (s.start < pos) return;
      out += esc(text.slice(pos, s.start)) + `<span class="${s.st}" title="${esc(s.msg)}">${esc(text.slice(s.start, s.end))}</span>`;
      pos = s.end;
    });
    annot.innerHTML = out + esc(text.slice(pos));
  }

  // ---------- attempt runner ----------
  const box = document.getElementById('attempt');
  if (!box) return;
  const aid = box.dataset.aid, kind = box.dataset.kind, L = JSON.parse(box.dataset.l), items = JSON.parse(box.dataset.items);
  const qcard = document.getElementById('qcard'), bar = document.getElementById('bar'), pos = document.getElementById('pos');
  let i = items.findIndex(x => !x.answered); if (i < 0) i = items.length - 1;
  let answered = false;

  function progress() {
    const done = items.filter(x => x.answered).length;
    bar.style.width = (100 * done / items.length) + '%';
    pos.textContent = `${i + 1} / ${items.length}`;
  }

  function render() {
    answered = items[i].answered;
    const it = items[i];
    let h = `<p class="q">${esc(it.prompt)}</p>`;
    if (it.type === 'mc') {
      h += '<div class="choices">' + it.choices.map((c, k) => `<button class="choice" data-k="${k}">${esc(c)}</button>`).join('') + '</div>';
    } else if (it.type === 'order') {
      h += `<div class="built" id="built"></div><div class="tokens">` + it.choices.map((c, k) => `<button class="tok" data-k="${k}">${esc(c)}</button>`).join('') + `</div>`;
    } else {
      h += `<input type="text" id="ans" autocomplete="off" placeholder="${esc(L.type)}">`;
    }
    h += `<div id="fb"></div><div class="qnav"><span></span><span>`;
    if (it.type !== 'mc') h += `<button class="btn" id="go">${esc(L.check)}</button> `;
    h += `<button class="btn ghost" id="next" ${answered ? '' : 'style="display:none"'}>${esc(i + 1 < items.length ? L.next : L.finish)}</button></span></div>`;
    qcard.innerHTML = h;
    progress();
    if (it.type === 'mc') qcard.querySelectorAll('.choice').forEach(b => b.onclick = () => submit(+b.dataset.k, b));
    if (it.type === 'order') {
      const built = qcard.querySelector('#built'); const order = [];
      qcard.querySelectorAll('.tok').forEach(b => b.onclick = () => {
        if (b.classList.contains('used')) return;
        b.classList.add('used'); order.push(it.choices[+b.dataset.k]);
        const s = document.createElement('button'); s.className = 'tok'; s.textContent = b.textContent;
        s.onclick = () => { order.splice(order.indexOf(s.textContent), 1); s.remove(); b.classList.remove('used'); };
        built.appendChild(s);
      });
      qcard.querySelector('#go').onclick = () => { const txt = order.join(' '); if (txt) submit(txt.charAt(0).toUpperCase() + txt.slice(1)); };
    }
    if (it.type === 'text') {
      const inp = qcard.querySelector('#ans'); inp.focus();
      inp.onkeydown = e => { if (e.key === 'Enter') qcard.querySelector('#go').click(); };
      qcard.querySelector('#go').onclick = () => { if (inp.value.trim()) submit(inp.value.trim()); };
    }
    qcard.querySelector('#next').onclick = next;
  }

  async function submit(given, btn) {
    if (answered) return;
    answered = true;
    if (btn) btn.classList.add('sel');
    const r = await fetch(`../api/attempt/${aid}/answer`, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-CSRF': csrf }, body: JSON.stringify({ n: i, given }) });
    const d = await r.json();
    items[i].answered = true;
    progress();
    const fb = qcard.querySelector('#fb');
    if (kind === 'exam') { next(); return; }
    if (items[i].type === 'mc') {
      qcard.querySelectorAll('.choice').forEach((b, k) => { b.disabled = true; if (k === d.answer) b.classList.add('right'); else if (k === given) b.classList.add('wrong'); });
    }
    let h = `<div class="fb ${d.verdict}"><b>${esc(d.label)}</b>`;
    if (d.answer_text && d.verdict !== 'correct') h += `<p>${esc(L.answer)}: <b>${esc(d.answer_text)}</b></p>`;
    if (d.detail && d.detail.diff) h += '<p class="diff">' + d.detail.diff.map(x => `<span class="${x.op}">${esc(x.text)}</span>`).join('') + '</p>';
    h += `<p>${esc(d.explain)}</p>`;
    if (d.checks && d.checks.length) h += '<ul>' + d.checks.map(c => `<li><b>${esc(c.word)}</b>: ${esc(c.message)}</li>`).join('') + '</ul>';
    h += '</div>';
    fb.innerHTML = h;
    const go = qcard.querySelector('#go'); if (go) go.style.display = 'none';
    qcard.querySelector('#next').style.display = '';
  }

  function next() {
    if (i + 1 < items.length) { i++; render(); }
    else document.getElementById('finishform').submit();
  }

  // exam timer
  const dl = box.dataset.deadline;
  if (dl) {
    const end = new Date(dl + 'Z').getTime(), tEl = document.getElementById('timer');
    const tick = () => {
      const s = Math.max(0, Math.round((end - Date.now()) / 1000));
      tEl.textContent = `· ${L.time}: ${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
      if (s <= 0) document.getElementById('finishform').submit(); else setTimeout(tick, 1000);
    };
    tick();
  }
  render();
})();
