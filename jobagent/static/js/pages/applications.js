/* ---------------- dashboard ---------------- */
async function pageDashboard(main) {
  const apps = await api('/me/applications');
  const count = f => apps.filter(f).length;
  const action = s => ['awaiting_answers', 'awaiting_review', 'auth_required', 'needs_attention', 'failed', 'assisted'].includes(s);
  main.innerHTML = `
    <div class="page-head"><div><h1>Applications</h1><p class="muted">Nothing is submitted until you approve the final review.</p></div>
      <button class="primary" id="add">${icon('plus', 's')}Add job</button></div>
    <div class="stats">
      <div class="stat"><b>${apps.length}</b><span class="muted">Total</span></div>
      <div class="stat"><b>${count(a => action(a.status))}</b><span class="muted">Need you</span></div>
      <div class="stat"><b>${count(a => a.status === 'submitted')}</b><span class="muted">Applied</span></div>
      <div class="stat"><b>${count(a => ['failed', 'needs_attention'].includes(a.status))}</b><span class="muted">Problems</span></div>
    </div>
    <div class="card" style="padding:0">
      ${apps.length ? `<table><thead><tr><th>Role</th><th>Platform</th><th>Status</th><th></th></tr></thead><tbody>
        ${apps.sort((a, b) => action(b.status) - action(a.status) || b.id - a.id).map(a => `
        <tr class="click" data-id="${a.id}">
          <td><a href="${address('application', a.id)}">${esc(a.title)}</a><div class="muted small">${esc(a.company)}${a.location ? ', ' + place(a.location) : ''}</div></td>
          <td class="muted">${esc(a.platform)}</td>
          <td>${pill(a.status)}${a.pending ? ` <span class="small muted">${a.pending} question${a.pending > 1 ? 's' : ''}</span>` : ''}</td>
          <td style="text-align:right">${action(a.status) ? '<span class="small" style="color:var(--accent)">Open</span>' : ''}</td>
        </tr>`).join('')}</tbody></table>`
      : `<div class="empty"><h2>No applications yet</h2><p>Add a job link to start your first application.</p></div>`}
    </div>`;
  $('#add').onclick = addJobModal;
  document.querySelectorAll('tr[data-id]').forEach(r => r.onclick = e => { if (e.ctrlKey || e.metaKey || e.shiftKey) return; e.preventDefault(); go('application', +r.dataset.id); });
}

async function addJobModal() {
  const resumes = await api('/me/resumes');
  const ov = modal(`
    <h2>Add a job</h2><p class="muted small">Paste the link to the job's application page.</p>
    <form id="jf">
      <label class="f"><span>Job link</span><input name="url" type="url" required placeholder="https://boards.greenhouse.io/…"></label>
      <div class="grid2">
        <label class="f"><span>Company</span><input name="company" required></label>
        <label class="f"><span>Job title</span><input name="title" required></label>
      </div>
      <label class="f"><span>Location</span><input name="location"></label>
      <label class="f"><span>Resume</span>${resumes.length
        ? `<select name="resume_path">${resumes.map(r => `<option value="${esc(r.path)}">${esc(r.name)}</option>`).join('')}</select>`
        : `<div class="muted small">No resume uploaded yet. Add one under Profile.</div>`}</label>
      <div class="row" style="justify-content:flex-end"><button type="button" data-close>Cancel</button>
      <button class="primary">Add and prepare</button></div>
    </form>`);
  $('#jf', ov).onsubmit = async e => {
    e.preventDefault();
    const f = Object.fromEntries(new FormData(e.target));
    await busy(e.submitter, async () => {
      const r = await api('/me/applications', { method: 'POST', body: { ...f, location: f.location || null, resume_path: f.resume_path || null } });
      ov.remove();
      go('application', r.id);
      prepare(r.id);
    });
  };
}

function modal(html, cls = '') {
  const ov = document.createElement('div'), prev = document.activeElement;
  ov.className = 'overlay';
  ov.innerHTML = `<div class="modal ${cls}" role="dialog" aria-modal="true" aria-label="Dialog" tabindex="-1">${html}</div>`;
  const box = ov.firstChild, h = box.querySelector('h2'); if (h) box.setAttribute('aria-label', h.textContent);
  const close = () => { ov.remove(); document.removeEventListener('keydown', onkey); if (prev && prev.isConnected) prev.focus(); };
  const onkey = e => {
    if (!ov.isConnected) return document.removeEventListener('keydown', onkey);
    if (e.key === 'Escape') { e.stopPropagation(); close(); }
    else if (e.key === 'Tab') {
      const f = [...box.querySelectorAll('button,a[href],input,select,textarea')].filter(x => !x.disabled && !x.hidden);
      if (!f.length) return; const a = f[0], z = f[f.length - 1];
      if (e.shiftKey && document.activeElement === a) { e.preventDefault(); z.focus(); } else if (!e.shiftKey && document.activeElement === z) { e.preventDefault(); a.focus(); }
    }
  };
  document.addEventListener('keydown', onkey);
  ov.addEventListener('click', e => { if (e.target === ov || e.target.closest('[data-close]')) close(); });
  ov.close = close;
  document.body.append(ov);
  (box.querySelector('[autofocus],input,textarea,select') || box).focus();
  return ov;
}

async function prepare(id) {
  toast('Opening the application form…');
  try {
    const r = await api(`/me/applications/${id}/prepare`, { method: 'POST' });
    toast('Form read: ' + statusText(r.status));
  } catch (e) { toast(e.message, true); }
  if (state.page === 'application' && state.appId === id) render();
}
