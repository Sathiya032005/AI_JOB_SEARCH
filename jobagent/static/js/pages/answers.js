/* ---------------- saved answers ---------------- */
async function pageAnswers(main) {
  const rows = await api('/me/answers');
  const reuse = { auto: ['Auto-fill', 'Fill this answer in without asking'], suggest: ['Suggest', 'Fill it in, but flag it for you to check'], ask: ['Ask me', 'Always ask me again'] };
  const SRC = { resume: 'From your resume', user_prompt: 'You answered', manual_edit: 'Edited by you' };
  const nice = c => c.replace(/_/g, ' ').replace(/^./, m => m.toUpperCase());
  const ago = d => { const m = Math.floor((Date.now() - Date.parse(d)) / 6e4); if (isNaN(m)) return ''; return m < 2 ? 'just now' : m < 60 ? m + ' min ago' : m < 1440 ? Math.floor(m / 60) + ' h ago' : Math.floor(m / 1440) + ' days ago'; };
  const cats = [...new Set(rows.map(r => r.category))].sort();
  const F = state.ansF = state.ansF || { q: '', cat: '' };
  main.innerHTML = `
    <div class="page-head"><div><h1>Saved answers</h1><p class="muted">Answers you've given in applications. JobPilot reuses them so you never type the same thing twice.</p></div></div>
    ${rows.length ? `
    <div class="stats" style="grid-template-columns:repeat(3,1fr)">
      <div class="stat"><b>${rows.length}</b><span class="muted">Saved answers</span></div>
      <div class="stat"><b>${rows.filter(r => r.reuse === 'auto').length}</b><span class="muted">Filled for you</span></div>
      <div class="stat"><b>${rows.filter(r => r.reuse === 'ask').length}</b><span class="muted">Ask me every time</span></div>
    </div>
    <div class="card filters"><div class="row wrap"><input id="aq" placeholder="Search questions and answers" value="${esc(F.q)}" style="max-width:300px"><span class="small muted" id="acount" style="margin-left:auto"></span></div>
      <div class="row wrap chips" style="margin-top:10px"><button data-cat="">All</button>${cats.map(c => `<button data-cat="${esc(c)}">${esc(nice(c))}</button>`).join('')}</div></div>
    <div id="alist">${rows.map(r => `
      <div class="card ans" data-id="${r.id}" data-cat="${esc(r.category)}" data-text="${esc((r.question + ' ' + r.answer + ' ' + r.category).toLowerCase())}">
        <div class="row spread" style="align-items:flex-start;gap:16px">
          <div style="min-width:0"><div class="small muted">${esc(nice(r.category))}</div><div style="margin:2px 0 6px">${esc(r.question)}</div>
            <div class="answer">${esc(r.answer)}</div></div>
          <div class="row" style="flex:none"><button class="ghost" data-copy="${r.id}" title="Copy answer">Copy</button><button class="ghost" data-edit="${r.id}">Edit</button><button class="ghost danger" data-del="${r.id}">Delete</button></div></div>
        <div class="row wrap spread" style="margin-top:12px">
          <div class="seg" role="group" aria-label="When this question comes up">${Object.entries(reuse).map(([k, [t, tip]]) => `<button data-r="${k}" data-id="${r.id}" title="${tip}" class="${r.reuse === k ? 'on' : ''}">${t}</button>`).join('')}</div>
          <span class="small muted">${SRC[r.source] || esc(r.source)}${r.updated_at ? ', updated ' + ago(r.updated_at) : ''}</span></div>
      </div>`).join('')}</div>`
    : `<div class="card empty">${EMPTY}<h2>No saved answers yet</h2>
      <p>When an application asks you a question, your answer is saved here and reused next time. Here is how it will look:</p>
      <div class="card ans" style="text-align:left;max-width:520px;margin:16px auto;opacity:.75"><div class="small muted">Work authorization</div>
        <div style="margin:2px 0 6px">Are you legally allowed to work in India?</div><div class="answer">Yes</div>
        <div class="seg" style="margin-top:12px"><button class="on">Auto-fill</button><button>Suggest</button><button>Ask me</button></div></div>
      <button class="primary" data-go-jobs>Find jobs to apply for</button></div>`}`;
  const gj = $('[data-go-jobs]'); if (gj) gj.onclick = () => go('jobs');
  if (rows.length) {
    const apply = () => {
      let n = 0; document.querySelectorAll('#alist .ans').forEach(c => { const ok = c.dataset.text.includes(F.q.toLowerCase()) && (!F.cat || c.dataset.cat === F.cat); c.hidden = !ok; if (ok) n++; });
      $('#acount').textContent = `Showing ${n} of ${rows.length}`;
      document.querySelectorAll('[data-cat]').forEach(b => b.classList.toggle('on', b.dataset.cat === F.cat));
    };
    $('#aq').oninput = e => { F.q = e.target.value; apply(); };
    document.querySelectorAll('[data-cat]').forEach(b => b.onclick = () => { F.cat = b.dataset.cat; apply(); });
    apply();
    document.querySelectorAll('[data-copy]').forEach(b => b.onclick = async () => {
      try { await navigator.clipboard.writeText(rows.find(x => x.id === +b.dataset.copy).answer); toast('Answer copied'); } catch { toast('Could not copy. Select the text and copy it.', true); } });
    document.querySelectorAll('[data-r]').forEach(b => b.onclick = async () => {
      const r = rows.find(x => x.id === +b.dataset.id); if (r.reuse === b.dataset.r) return;
      try { await api('/me/answers/' + r.id, { method: 'PUT', body: { answer: r.answer, reuse_permission: b.dataset.r } });
        r.reuse = b.dataset.r; b.parentElement.querySelectorAll('button').forEach(x => x.classList.toggle('on', x === b)); toast('Saved'); } catch (e) { toast(e.message, true); } });
  }
  document.querySelectorAll('[data-del]').forEach(b => b.onclick = () => busy(b, async () => { await api('/me/answers/' + b.dataset.del, { method: 'DELETE' }); toast('Answer deleted'); render(); }));
  document.querySelectorAll('[data-edit]').forEach(b => b.onclick = () => {
    const r = rows.find(x => x.id === +b.dataset.edit);
    const ov = modal(`<h2>Edit answer</h2><p class="muted small">${esc(r.question)}</p><form id="af">
      <label class="f"><span>Answer</span><textarea name="answer" rows="3" required>${esc(r.answer)}</textarea></label>
      <label class="f"><span>When a similar question appears</span><select name="reuse_permission">
        ${Object.entries(reuse).map(([k, [t, tip]]) => `<option value="${k}" ${r.reuse === k ? 'selected' : ''}>${t}: ${tip}</option>`).join('')}</select></label>
      <div class="row" style="justify-content:flex-end"><button type="button" data-close>Cancel</button><button class="primary">Save answer</button></div></form>`);
    $('#af', ov).onsubmit = async e => {
      e.preventDefault();
      await busy(e.submitter, async () => { await api('/me/answers/' + r.id, { method: 'PUT', body: Object.fromEntries(new FormData(e.target)) }); ov.remove(); toast('Saved'); render(); });
    };
  });
}
