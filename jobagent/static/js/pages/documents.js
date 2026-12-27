/* ---------------- documents ---------------- */
const DOC_KINDS = [['resume', 'Resume', 'Your profile, reordered for one job'], ['cover_letter', 'Cover letter', 'One page for the hiring team'], ['recruiter_email', 'Email to a recruiter', 'Short, with your best proof'],
  ['linkedin_message', 'LinkedIn message', 'Under 300 characters'], ['follow_up', 'Follow-up', 'For after you applied'], ['statement_of_purpose', 'Statement of purpose', 'For courses and research roles']];

function newDocumentModal(preset = {}) {
  const ov = modal(`<h2>Create a document</h2><p class="muted small">Written only from your saved profile. You review it before it can be used.</p><form>
    <fieldset class="kinds"><legend>What do you need?</legend>${DOC_KINDS.map(([k, t, d]) => `<label><input type="radio" name="kind" value="${k}" ${(preset.kind || 'resume') === k ? 'checked' : ''}><span><b>${t}</b><small>${d}</small></span></label>`).join('')}</fieldset>
    <label class="f"><span>Job</span><select name="match_id" disabled><option value="">Loading your jobs…</option></select></label>
    <label class="check"><input type="checkbox" name="use_ai" checked><span>Let AI improve the wording <small class="muted">Uses the model chosen in Settings, if there is one. Lines with facts that are not in your profile are rejected.</small></span></label>
    <div class="errbox" role="alert"></div><div class="row wrap end"><button type="button" data-close>Cancel</button><button class="primary">Create draft</button></div></form>`, 'wide');
  const f = $('form', ov), sel = f.match_id;
  let jobs = preset.match_id ? [{ id: preset.match_id, title: preset.title, company: preset.company }] : [];
  const paint = () => {
    const resume = f.kind.value === 'resume', keep = +sel.value || preset.match_id;
    sel.innerHTML = jobOptions(jobs, keep, resume ? 'No specific job (general resume)' : 'Choose a job'); sel.required = !resume; sel.disabled = false;
  };
  jobChoices().then(j => { jobs = j.some(x => x.id === preset.match_id) || !preset.match_id ? j : [...jobs, ...j]; }, e => { $('.errbox', ov).textContent = 'Your jobs could not be loaded. ' + e.message; }).then(paint);
  f.querySelectorAll('[name=kind]').forEach(r => r.onchange = () => { if (!sel.disabled) paint(); });
  f.onsubmit = e => {
    e.preventDefault();
    sendForm(f, e.submitter, async () => {
      const d = await api('/me/documents', { method: 'POST', body: { kind: f.kind.value, match_id: +sel.value || null, use_ai: f.use_ai.checked } });
      if (ov.isConnected) { ov.close(); go('documents', { id: d.id }); } else toast('Your draft is ready under Documents');
    });
  };
}

PAGES.documents = async main => {
  if (state.appId?.id) return documentEditor(main, state.appId.id);
  const preset = state.appId?.create; if (preset) state.appId = null;
  const docs = arr(await api('/me/documents'));
  main.innerHTML = pageHead('Documents', 'Tailored resumes, letters and messages. Nothing can be downloaded or used until you approve it.', docs.length ? '<button class="primary" data-new>Create a document</button>' : '') +
    (docs.length ? `<div class="card flush"><ul class="rows">${docs.map(d => `<li><button class="rowbtn" data-doc="${+d.id}"><span class="grow"><b>${esc(d.title)}</b><span class="small muted">${esc(d.kind_label)}, updated ${esc(fmtDate(d.updated_at))}${d.source === 'ai' ? ', wording improved with AI' : ''}</span></span>
      <span class="pill ${d.approved ? 'ok' : 'warn'}">${d.approved ? 'Approved' : 'Needs your review'}</span></button></li>`).join('')}</ul></div>`
      : emptyBox('No documents yet', 'Pick a job and JobPilot drafts a resume or letter from your profile. You edit and approve it.', '<button class="primary" data-new>Create a document</button>'));
  $('[data-new]', main).onclick = () => newDocumentModal();
  main.querySelectorAll('[data-doc]').forEach(b => b.onclick = () => go('documents', { id: +b.dataset.doc }));
  if (preset && main.isConnected) newDocumentModal(preset);
};

async function documentEditor(main, id) {
  let doc = await api('/me/documents/' + id);
  const isResume = doc.kind === 'resume';
  const field = (name, label, value, rows, hint = '') => `<label class="f"><span>${label}</span>${rows ? `<textarea name="${name}" rows="${rows}">${esc(value)}</textarea>` : `<input name="${name}" value="${esc(value)}">`}${hint ? `<small class="muted">${hint}</small>` : ''}</label>`;
  const entry = e => `<div class="entry"><div class="grid2">${field('heading', 'Role, company, dates (one per line)', arr(e.heading).join('\n'), 3)}${field('bullets', 'What you did (one point per line)', arr(e.bullets).join('\n'), Math.max(3, arr(e.bullets).length + 1))}</div>
    <div class="row wrap end"><button type="button" class="ghost" data-up>Move up</button><button type="button" class="ghost danger" data-rm>Remove</button></div></div>`;
  const group = (key, title, list, add) => `<fieldset class="group" data-group="${key}"><legend>${title}</legend><div data-list>${arr(list).map(entry).join('')}</div><button type="button" data-add>${add}</button></fieldset>`;
  const paint = () => {
    const c = doc.content || {}, k = doc.check, kw = c.keywords || {};
    main.innerHTML = `<button class="linkish" data-back>Back to documents</button><div class="page-head" style="margin-top:8px"><div><h1>${esc(doc.title)}</h1><p class="muted">${esc(doc.kind_label)}${doc.source === 'ai' ? ', wording improved with AI. Check every line.' : ', built from your profile.'}</p></div><span class="pill" id="d-pill"></span></div>
      <div class="split"><form class="card" id="d-form">${isResume ? `<div class="grid2">${field('name', 'Name', c.name)}${field('headline', 'Headline', c.headline)}</div>
        ${field('contact', 'Contact details (one per line)', arr(c.contact).join('\n'), 3)}${field('summary', 'Summary', c.summary, 4)}${field('skills', 'Skills (separated by commas)', arr(c.skills).join(', '), 3)}
        ${group('experience', 'Experience', c.experience, 'Add a role')}${group('projects', 'Projects', c.projects, 'Add a project')}${field('education', 'Education', c.education, 2)}${field('certifications', 'Certifications', c.certifications, 2)}`
        : field('text', 'Text', c.text, 18, 'Replace anything in [square brackets] with your own words.')}
        <div class="row wrap spread"><button class="ghost danger" type="button" data-del>Delete</button><button class="primary" id="d-save">Save changes</button></div></form>
      <aside><div class="card" id="d-act" aria-live="polite"></div>${isResume ? '<div id="d-fix"></div>' : ''}
        ${k ? `<div class="card"><h2>Quality check</h2><div class="row" style="gap:16px;margin:12px 0">${gauge(k.score, 'complete')}<p class="small muted" style="margin:0">Checks layout and content. It does not predict whether you get hired.</p></div>
          <ul class="ticks">${arr(k.checks).map(x => `<li class="${x.ok ? 'ok' : 'no'}"><span>${icon(x.ok ? 'check' : 'cross', 's')}</span> ${esc(x.name)}<span class="sr">${x.ok ? ' done' : ' missing'}</span></li>`).join('')}</ul>${arr(k.tips).length ? `<h3>To improve</h3>${bullets(k.tips)}` : ''}</div>` : ''}
        ${isResume && (arr(kw.covered).length || arr(kw.missing).length) ? `<div class="card"><h2>Words from the job</h2>${k?.keyword_coverage != null ? `<p class="small muted">Your resume covers ${clamp(k.keyword_coverage)}% of them.</p>` : ''}<h3>Covered</h3><div class="chipset">${chips(kw.covered, 'ok') || '<span class="muted small">None yet</span>'}</div><h3>Not in your resume</h3><div class="chipset">${chips(kw.missing, 'bad') || '<span class="muted small">None</span>'}</div><p class="small muted">Add one only if you really have the skill.</p></div>` : ''}</aside></div>`;
    actions(); bind();
    if (isResume) fixesCard($('#d-fix', main), id, () => state.dirty, d => { if (main.isConnected) { doc = d; paint(); } });
  };
  const actions = () => {
    const ready = doc.approved && !state.dirty, p = $('#d-pill', main);
    p.textContent = state.dirty ? 'Not saved' : doc.approved ? 'Approved' : 'Needs your review'; p.className = 'pill ' + (ready ? 'ok' : 'warn');
    $('#d-act', main).innerHTML = ready ? `<h2>Approved</h2><p class="muted small">Any edit you save cancels the approval.</p><div class="stack"><button class="primary" data-x="pdf">Download PDF</button><button data-x="docx">Download Word file</button>${isResume ? '<button data-attach>Use for applications</button><button data-style>Choose a style</button>' : '<button data-copy>Copy text</button>'}</div>${isResume ? '<p class="small muted">Use for applications saves the PDF with your resumes, so you can pick it when you apply.</p>' : ''}`
      : `<h2>Review, then approve</h2><p class="muted small">Read every line and check that it is true. Download${isResume ? ' and Use for applications' : ''} open up after you approve.</p><div class="stack"><button class="primary" data-approve>${state.dirty ? 'Save and approve' : 'Approve this document'}</button>${isResume ? '<button data-style>Choose a style</button>' : ''}</div>`;
    const on = (s, fn) => { const b = $(s, main); if (b) b.onclick = () => busy(b, fn); };
    main.querySelectorAll('[data-x]').forEach(b => b.onclick = () => busy(b, () => downloadFile(`/me/documents/${id}/export?format=${b.dataset.x}${isResume ? '&style=' + resumeStyle() : ''}`, 'document.' + b.dataset.x)));
    on('[data-approve]', async () => { if (state.dirty) await save(); doc = { ...doc, ...await api(`/me/documents/${id}/approve`, { method: 'POST' }), approved: true }; toast('Approved'); if (main.isConnected) { paint(); $('[data-x]', main).focus(); } });
    on('[data-attach]', async () => { const r = await api(`/me/documents/${id}/attach?style=${resumeStyle()}`, { method: 'POST' }); toast(`Saved as ${r.name}. Pick it when you add or review an application.`); });
    on('[data-style]', () => stylePicker(id));
    on('[data-copy]', async () => { try { await navigator.clipboard.writeText(doc.content.text); } catch { throw new Error('Could not copy. Select the text and copy it.'); } toast('Text copied'); });
  };
  const read = () => {
    const f = $('#d-form', main), v = n => f.elements[n].value; if (!isResume) return { text: v('text') };
    const entries = key => [...f.querySelectorAll(`[data-group=${key}] .entry`)].map(e => ({ heading: lines($('[name=heading]', e).value), bullets: lines($('[name=bullets]', e).value) })).filter(e => e.heading.length || e.bullets.length);
    return { ...doc.content, name: v('name').trim(), headline: v('headline').trim(), contact: lines(v('contact')), summary: v('summary').trim(), skills: commas(v('skills')), experience: entries('experience'), projects: entries('projects'), education: v('education').trim(), certifications: v('certifications').trim() };
  };
  const save = async () => { doc = { ...doc, ...await api('/me/documents/' + id, { method: 'PUT', body: { content: read() } }) }; if (main.isConnected) state.dirty = false; };
  const dirty = () => { if (!state.dirty) { state.dirty = true; actions(); } };
  function bind() {
    const f = $('#d-form', main); f.oninput = dirty;
    f.onsubmit = e => { e.preventDefault(); busy($('#d-save', main), async () => { await save(); toast('Saved. Approve it when you are happy with it.'); if (main.isConnected) paint(); }); };
    f.onclick = e => {
      const b = e.target.closest('button'), en = b?.closest('.entry'); if (!b) return;
      if (b.matches('[data-add]')) { const l = $('[data-list]', b.closest('.group')); l.insertAdjacentHTML('beforeend', entry({})); $('textarea', l.lastElementChild).focus(); dirty(); }
      else if (b.matches('[data-rm]')) { const g = en.closest('.group'); en.remove(); $('[data-add]', g).focus(); dirty(); }
      else if (b.matches('[data-up]') && en.previousElementSibling) { en.parentElement.insertBefore(en, en.previousElementSibling); b.focus(); dirty(); }
    };
    $('[data-back]', main).onclick = () => go('documents');
    $('[data-del]', main).onclick = () => askFirst('Delete this document?', 'This cannot be undone.', 'Delete', async () => { await api('/me/documents/' + id, { method: 'DELETE' }); state.dirty = false; toast('Document deleted'); go('documents'); });
  }
  paint();
}
