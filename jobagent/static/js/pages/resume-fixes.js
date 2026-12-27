/* ---------------- resume fixes and styles ---------------- */
async function fixesCard(el, id, isDirty, applied) {
  await part(el, `/me/documents/${id}/fixes`, 'Quick fixes', d => {
    const l = arr(d.fixes), row = f => `<li><div class="grow"><b>${esc(f.title)}</b><span class="small muted">${esc(f.detail)}</span>${f.before ? `<span class="small"><s>${esc(f.before)}</s></span>` : ''}${f.after && f.kind !== 'keyword' ? `<span class="small">${esc(f.after)}</span>` : ''}</div><button data-fix="${esc(f.id)}">${f.confirm ? 'I have used it' : 'Apply'}</button></li>`;
    const safe = l.filter(f => !f.confirm), ask = l.filter(f => f.confirm);
    el.innerHTML = l.length ? `<div class="card"><h2>Quick fixes</h2>${safe.length ? `<p class="small muted">These use only what you already wrote.</p><ul class="fixes">${safe.map(row).join('')}</ul>${safe.length > 1 ? '<button data-allfix>Apply all of these</button>' : ''}` : ''}
      ${ask.length ? `<h3>Skills the job asks for</h3><p class="small muted">Add one only if you have really used it. Expect a question about it.</p><ul class="fixes">${ask.map(row).join('')}</ul>` : ''}</div>` : '';
    const send = (btn, ids, confirmed) => busy(btn, async () => {
      if (isDirty()) throw new Error('Save your changes first, then apply a fix.');
      const r = await api(`/me/documents/${id}/fixes`, { method: 'POST', body: { ids, confirmed } }); toast(`${plural(r.applied, 'fix', 'fixes')} applied. Approve the resume again when you are done.`); applied(r.document);
    });
    el.querySelectorAll('[data-fix]').forEach(b => b.onclick = () => { const f = l.find(x => x.id === b.dataset.fix); send(b, [f.id], f.confirm); });
    const all = $('[data-allfix]', el); if (all) all.onclick = () => send(all, safe.map(f => f.id), false);
  });
}
async function stylePicker(id) {
  const styles = await api('/me/documents/styles'); let pick = localStorage.getItem('resumeStyle') || 'classic'; if (!styles.some(s => s.key === pick)) pick = 'classic';
  const ov = modal(`<div class="row spread"><h2>Choose a style</h2><button data-close>Done</button></div><p class="muted">Every style has the same text in one column, so applicant tracking systems read them alike.</p>
    <div class="kinds" role="radiogroup" aria-label="Style">${styles.map(s => `<label><input type="radio" name="style" value="${esc(s.key)}" ${s.key === pick ? 'checked' : ''}><span><b>${esc(s.name)}</b><small>${esc(s.about)}</small></span></label>`).join('')}</div>
    <iframe class="paper" sandbox title="Preview of your resume"></iframe>`, 'xl');
  const show = async () => { try { $('iframe', ov).srcdoc = (await api(`/me/documents/${id}/preview?style=${pick}`)).html.replace('<style>', '<style>body{padding:16mm}'); } catch (e) { toast(e.message, true); } };
  ov.querySelectorAll('[name=style]').forEach(x => x.onchange = () => { pick = x.value; localStorage.setItem('resumeStyle', pick); show(); });
  await show();
}
const resumeStyle = () => localStorage.getItem('resumeStyle') || 'classic';
