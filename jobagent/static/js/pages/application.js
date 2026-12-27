/* ---------------- application detail ---------------- */
async function pageApplication(main) {
  const id = state.appId;
  const apps = await api('/me/applications');
  const a = apps.find(x => x.id === id);
  if (!main.isConnected) return;
  if (!a) return go('dashboard');
  const order = ['queued', 'awaiting_answers', 'awaiting_review', 'approved', 'submitted'];
  const idx = { draft: 2, assisted: 4, submitting: 3 }[a.status] ?? order.indexOf(a.status);
  const steps = ['Read form', 'Your answers', 'Review', 'Submit', 'Done'];
  let body = '';

  if (a.status === 'queued' || a.status === 'auth_required') {
    body = `<div class="card"><h2>${a.status === 'queued' ? 'Ready to read the form' : 'Sign-in required'}</h2>
      <p class="muted">${a.status === 'queued' ? 'JobPilot opens the application page, finds every field, and fills in what it already knows.'
        : `This site needs you to be signed in. Connect your ${esc(a.platform)} account, then try again.`}</p>
      <div class="row">${a.status === 'auth_required' ? '<button data-go2="accounts">Connect account</button>' : ''}
      <button class="primary" id="prep">Read application form</button></div></div>`;
  } else if (a.status === 'awaiting_answers') {
    const qs = await api(`/me/applications/${id}/questions`);
    body = `<div class="card"><h2>${qs.length} question${qs.length > 1 ? 's' : ''} need your answer</h2>
      <p class="muted small">Answers are saved for future applications. Sensitive answers (work authorisation, visa, personal declarations) are saved but always confirmed with you again.</p>
      <form id="qf">${qs.map(q => `
        <div class="q"><div class="row spread"><b>${esc(q.question.replace(/\s*\*\s*$/, ''))}${q.required ? ' <span style="color:var(--bad)">*</span>' : ''}</b>
          ${q.sensitive ? '<span class="pill warn">Sensitive</span>' : ''}</div>
          ${q.suggestion ? `<div class="small muted">Your earlier answer: <b>${esc(q.suggestion)}</b></div>` : ''}
          ${q.options?.length
            ? `<div class="opts">${q.options.filter(o => o && o !== '--').map(o => `<label><input type="radio" name="${esc(q.field_id)}" value="${esc(o)}" ${q.suggestion === o ? 'checked' : ''}> ${esc(o)}</label>`).join('')}</div>`
            : `<input name="${esc(q.field_id)}" value="${esc(q.suggestion || '')}" style="margin-top:8px">`}
          <label class="small muted row" style="margin-top:6px;gap:6px"><input type="checkbox" data-save="${esc(q.field_id)}" checked style="width:auto"> Remember for future applications</label>
        </div>`).join('')}
        <div class="sticky-actions row" style="justify-content:flex-end"><button class="primary">Save answers & continue</button></div>
      </form></div>`;
  } else if (['awaiting_review', 'draft', 'approved'].includes(a.status)) {
    body = await reviewHtml(id, a.status);
  } else if (a.status === 'submitted') {
    body = `<div class="card" style="text-align:center;padding:40px"><div style="color:var(--ok)">${icon('check', 'huge')}</div><h2>Application submitted</h2>
      <p class="muted">${a.confirmation ? 'Confirmation: <b>' + esc(a.confirmation) + '</b><br>' : ''}${a.submitted_at ? new Date(a.submitted_at).toLocaleString() : ''}</p>
      <a class="btn" href="${esc(a.url)}" target="_blank" rel="noopener">View job posting</a></div>`;
  } else if (a.status === 'assisted') {
    body = await reviewHtml(id, a.status, `<div class="card" style="background:var(--warn-soft);border-color:transparent">
      <h3>Finish this one on the site</h3><p>${esc(a.failure || a.platform + ' does not allow automated applications.')} Your answers are prepared below. Open the job and paste them in.</p>
      <a class="btn primary" href="${esc(a.url)}" target="_blank" rel="noopener">Open job page${icon('out', 's')}</a></div>`);
  } else if (['failed', 'needs_attention'].includes(a.status)) {
    body = `<div class="card" style="border-color:var(--bad)"><h2>${a.status === 'failed' ? 'Submission failed' : 'Needs attention'}</h2>
      <p>${esc(a.failure || 'Unknown problem')}</p><p class="muted small">This application was not marked as submitted.</p>
      <div class="row"><a class="btn" href="${esc(a.url)}" target="_blank" rel="noopener">Open job page${icon('out', 's')}</a><button class="primary" id="prep">Try again</button></div></div>`;
  } else if (a.status === 'manual') {
    body = `<div class="card"><h2>You track this job yourself</h2><p class="muted">JobPilot does not fill in a form for it. Change its stage, notes and dates in the tracker.</p><button class="primary" data-go2="tracker">Open tracker</button></div>`;
  } else {
    body = `<div class="card"><p>${pill(a.status)}</p></div>`;
  }

  main.innerHTML = `
    <a href="#" data-go2="dashboard" class="small">All applications</a>
    <div class="page-head" style="margin-top:8px"><div><h1>${esc(a.title)}</h1><p class="muted">${esc(a.company)}${a.location ? ', ' + place(a.location) : ''}, through ${esc(a.platform)}</p></div>${pill(a.status)}</div>
    ${['cancelled', 'manual'].includes(a.status) ? '' : `<div class="steps">${steps.map((s, i) => `<div class="${i < idx ? 'done' : i === idx ? 'now' : ''}">${s}</div>`).join('')}</div>`}
    ${body}`;

  document.querySelectorAll('[data-go2]').forEach(b => b.onclick = e => { e.preventDefault(); go(b.dataset.go2); });
  const prep = $('#prep'); if (prep) prep.onclick = () => busy(prep, async () => {
    if (['failed', 'needs_attention'].includes(a.status)) await api('/me/applications', { method: 'POST', body: { company: a.company, title: a.title, location: a.location, url: a.url } }).catch(() => {});
    await prepare(id);
  });
  const qf = $('#qf'); if (qf) qf.onsubmit = async e => {
    e.preventDefault();
    const fd = new FormData(qf), answers = {};
    for (const [k, v] of fd) answers[k] = { value: v, save: qf.querySelector(`[data-save="${CSS.escape(k)}"]`)?.checked ?? true };
    await busy(e.submitter, async () => { await api(`/me/applications/${id}/answers`, { method: 'POST', body: answers }); toast('Answers saved'); render(); });
  };
  bindReview(id);
}

async function reviewHtml(id, status, banner = '') {
  const r = await api(`/me/applications/${id}/review`);
  state.review = r;
  const v = r.validation, ap = r.application, p = r.personal;
  const kv = o => Object.entries(o).map(([k, x]) => `<dt>${esc(k.replace(/_/g, ' ').replace(/^./, c => c.toUpperCase()))}</dt><dd>${x == null || x === '' ? '<span class="muted">—</span>' : esc(Array.isArray(x) ? x.join(', ') : typeof x === 'object' ? JSON.stringify(x) : x)}</dd>`).join('');
  const checks = [
    [!v.missing_information.length, 'All questions answered', v.missing_information.join(', ')],
    [!v.unanswered_mandatory.length, 'All required fields filled', v.unanswered_mandatory.join(', ')],
    [v.resume_status !== 'missing', 'Resume ' + v.resume_status, ''],
    [!v.invalid_information.length, 'No invalid information', v.invalid_information.join(', ')],
  ];
  const assisted = r.mode === 'assisted';
  return `${banner}<div class="card">
    <div class="row spread"><h2>Final review</h2><span class="pill ${v.complete ? 'ok' : 'bad'}">${v.complete ? 'Complete' : 'Incomplete'}</span></div>
    <p class="muted small">Check everything below. ${assisted ? '' : 'JobPilot submits exactly this, and only after you approve.'}</p>
    <div class="section"><h3>Job</h3><dl class="kv">${kv({ company: r.job.company, title: r.job.title })}<dt>Location</dt><dd>${place(r.job.location) || '<span class="muted">—</span>'}</dd>${kv({ platform: r.job.platform })}<dt>Link</dt><dd><a href="${esc(r.job.url)}" target="_blank" rel="noopener">${esc(r.job.url)}</a></dd></dl></div>
    <div class="section"><h3>Personal</h3><dl class="kv">${kv(p)}</dl></div>
    <div class="section"><h3>Professional</h3><dl class="kv">${kv(r.professional)}</dl></div>
    <div class="section"><div class="row spread"><h3>Application</h3>${['awaiting_review', 'draft', 'approved'].includes(status) ? '<button class="ghost small" id="chres">Change resume</button>' : ''}</div>
      <dl class="kv">${kv({ resume: ap.resume?.split(/[\\/]/).pop(), salary_expectation: ap.salary_expectation, notice_period: ap.notice_period, relocation: ap.relocation })}</dl></div>
    ${ap.screening_answers.length ? `<div class="section"><div class="row spread"><h3>Form answers</h3>${['awaiting_review', 'draft', 'approved'].includes(status) ? '<button class="ghost small" id="edans">Edit answers</button>' : ''}</div>
      <dl class="kv">${ap.screening_answers.map(q => `<dt>${esc(q.question.replace(/\s*\*\s*$/, ''))}${q.required ? ' *' : ''}</dt><dd>${q.answer ? esc(q.answer) : '<span style="color:var(--bad)">Not answered</span>'}${q.sensitive ? ' <span class="pill warn">Sensitive</span>' : ''}</dd>`).join('')}</dl></div>` : ''}
    <div class="section"><h3>Checks</h3>${checks.map(([ok, t, d]) => `<div class="check"><span style="color:var(${ok ? '--ok' : '--bad'})">${icon(ok ? 'check' : 'cross', 's')}<span class="sr">${ok ? 'Done' : 'Missing'}: </span></span><span>${esc(t)}${!ok && d ? `<div class="small muted">${esc(d)}</div>` : ''}</span></div>`).join('')}</div>
    ${['awaiting_review', 'draft', 'approved'].includes(status) ? `
    <div class="sticky-actions row spread wrap">
      <button class="danger" data-dec="cancel">Cancel application</button>
      <div class="row">
        ${status !== 'draft' ? '<button data-dec="draft">Save as draft</button>' : ''}
        ${status === 'approved' ? `<button class="primary" id="submit">${assisted ? 'Finish on the job site' : 'Submit application now'}</button>`
          : assisted ? '<button class="primary" data-dec="approve">Approve answers</button>'
          : `<button class="primary" data-dec="approve" ${v.complete ? '' : 'disabled title="Fix the checks first"'}>Approve & submit</button>`}
      </div></div>` : ''}
  </div>`;
}

function bindReview(id) {
  document.querySelectorAll('[data-dec]').forEach(b => b.onclick = () => {
    const d = b.dataset.dec;
    if (d === 'cancel') {
      const ov = modal(`<h2>Cancel this application?</h2><p class="muted">It will not be submitted. Your saved answers are kept.</p>
        <div class="row" style="justify-content:flex-end"><button data-close>Keep it</button><button class="primary" id="yes" style="background:var(--bad);border-color:var(--bad)">Cancel application</button></div>`);
      $('#yes', ov).onclick = () => busy($('#yes', ov), async () => { await decide(id, 'cancel'); ov.remove(); render(); });
      return;
    }
    if (d === 'approve' && state.review.mode !== 'assisted') {
      const r = state.review;
      const ov = modal(`<h2>Submit this application?</h2>
        <p>JobPilot will submit your application for <b>${esc(r.job.title)}</b> at <b>${esc(r.job.company)}</b> with the answers you just reviewed.</p>
        <p class="muted small">You can't undo this after it's sent.</p>
        <div class="row" style="justify-content:flex-end"><button data-close>Go back</button><button class="primary" id="yes">Yes, submit</button></div>`);
      $('#yes', ov).onclick = () => busy($('#yes', ov), async () => {
        await decide(id, 'approve');
        ov.remove();
        toast('Approved. Submitting…');
        const s = await api(`/me/applications/${id}/submit`, { method: 'POST' });
        toast(s.status === 'submitted' ? 'Application submitted' : 'Submission result: ' + statusText(s.status), s.status !== 'submitted');
        render();
      });
      return;
    }
    busy(b, async () => { await decide(id, d); render(); });
  });
  const sb = $('#submit'); if (sb) sb.onclick = () => busy(sb, async () => {
    const s = await api(`/me/applications/${id}/submit`, { method: 'POST' });
    toast(s.status === 'submitted' ? 'Application submitted' : 'Submission result: ' + statusText(s.status), s.status !== 'submitted');
    render();
  });
  const cr = $('#chres'); if (cr) cr.onclick = async () => {
    const resumes = await api('/me/resumes');
    const ov = modal(`<h2>Change resume</h2>${resumes.length ? `<select id="rs">${resumes.map(r => `<option value="${esc(r.path)}">${esc(r.name)}</option>`).join('')}</select>` : '<p class="muted">Upload a resume under Profile first.</p>'}
      <div class="row" style="justify-content:flex-end;margin-top:16px"><button data-close>Cancel</button>${resumes.length ? '<button class="primary" id="ok">Use this resume</button>' : ''}</div>`);
    const ok = $('#ok', ov); if (ok) ok.onclick = () => busy(ok, async () => { await api(`/me/applications/${id}`, { method: 'PATCH', body: { resume_path: $('#rs', ov).value } }); ov.remove(); render(); });
  };
  const ea = $('#edans'); if (ea) ea.onclick = () => {
    const qs = state.review.application.screening_answers;
    const ov = modal(`<h2>Edit answers</h2><form id="ef" style="max-height:60vh;overflow:auto">${qs.map(q => `<label class="f"><span>${esc(q.question.replace(/\s*\*\s*$/, ''))}</span><input name="${esc(q.field_id)}" value="${esc(q.answer || '')}"></label>`).join('')}
      <div class="row" style="justify-content:flex-end"><button type="button" data-close>Cancel</button><button class="primary">Save</button></div></form>`);
    $('#ef', ov).onsubmit = async e => {
      e.preventDefault();
      const values = Object.fromEntries([...new FormData(e.target)].filter(([, v]) => v.trim()));
      await busy(e.submitter, async () => { await api(`/me/applications/${id}`, { method: 'PATCH', body: { values } }); ov.remove(); toast('Answers updated. Please review again.'); render(); });
    };
  };
}

const decide = (id, decision) => api(`/me/applications/${id}/decision`, { method: 'POST', body: { decision, snapshot_hash: state.review.snapshot_hash } });
