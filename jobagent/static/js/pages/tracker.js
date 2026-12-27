/* ---------------- tracker ---------------- */
const COLUMNS = [['Saved', ['saved', 'shortlisted']], ['In progress', ['resume_ready', 'in_progress']], ['Applied', ['applied', 'assessment']],
  ['Interview', ['interview_scheduled', 'interview_completed']], ['Offer', ['offer']], ['Closed', ['rejected', 'withdrawn', 'archived']]];
const DROP_STAGE = ['saved', 'in_progress', 'applied', 'interview_scheduled', 'offer'];
const EVENTS = [['interview_at', 'Interview', 'iv'], ['follow_up_at', 'Follow up', 'fu'], ['applied_at', 'Applied', 'ap']];

PAGES.tracker = async main => {
  const data = await api('/me/tracker'), stages = arr(data.stages), items = arr(data.items);
  const label = k => stages.find(s => s.key === k)?.label || nice(k);
  const T = state.tracker = state.tracker || { view: 'board', q: '', month: null };
  const options = it => stages.map(s => `<option value="${esc(s.key)}" ${s.key === it.stage ? 'selected' : ''}>${esc(s.label)}</option>`).join('');
  const stageSelect = it => `<select data-stage="${+it.id}" aria-label="Stage for ${esc(it.title)} at ${esc(it.company)}">${options(it)}</select>`;
  main.innerHTML = pageHead('Tracker', 'Every job you save or apply to, in one place.', '<button id="t-csv">Download CSV</button><button class="primary" id="t-add">Add a job</button>') +
    `<div class="row wrap toolrow"><div class="seg" role="group" aria-label="View">${[['board', 'Board'], ['table', 'Table'], ['calendar', 'Calendar']].map(([k, t]) => `<button data-view="${k}">${t}</button>`).join('')}</div>
      <input type="search" id="t-q" aria-label="Filter by title, company or notes" placeholder="Filter by title, company or notes" value="${esc(T.q)}"><span class="small muted" id="t-n" aria-live="polite"></span></div><div id="t-body"></div>`;
  const box = $('#t-body', main);
  const shown = () => { const q = T.q.toLowerCase().trim(); return items.filter(i => !q || [i.title, i.company, i.location, i.notes, i.recruiter].join(' ').toLowerCase().includes(q)); };

  const card = it => {
    const next = [['interview_at', 'Interview', 'n'], ['follow_up_at', 'Follow up', 's']].filter(([k]) => it[k]).map(([k, t, c]) => `<span class="tag ${c}">${t} ${esc(k === 'interview_at' ? fmtTime(it[k]) : fmtDate(it[k]))}</span>`).join('');
    return `<li class="tcard" draggable="true" data-id="${+it.id}"><button class="linkish" data-open="${+it.id}">${esc(it.title)}</button><div class="small muted">${esc(it.company)}</div>${next ? `<div class="tags">${next}</div>` : ''}${stageSelect(it)}</li>`;
  };
  const board = list => `<p class="small muted hint">Drag a job to another column, or change its stage with the list on the card.</p><div class="board">${COLUMNS.map(([name, keys], c) => {
    const mine = list.filter(i => keys.includes(i.stage) || (c === 1 && !COLUMNS.some(([, ks]) => ks.includes(i.stage))));
    return `<section class="col ${mine.length ? '' : 'none'}" data-col="${c}" aria-label="${name}"><h2>${name} <span class="muted">${mine.length}</span></h2><ul>${mine.map(card).join('')}</ul></section>`; }).join('')}</div>`;
  const table = list => `<div class="card flush"><table class="cards"><thead><tr><th>Job</th><th>Stage</th><th>Applied</th><th>Interview</th><th>Follow up</th><th>Updated</th></tr></thead><tbody>${list.map(it =>
    `<tr><td><button class="linkish" data-open="${+it.id}">${esc(it.title)}</button><div class="small muted">${esc(it.company)}${it.location ? ', ' + place(it.location) : ''}</div></td><td data-l="Stage">${stageSelect(it)}</td>
      ${[['Applied', fmtDate(it.applied_at)], ['Interview', fmtTime(it.interview_at)], ['Follow up', fmtDate(it.follow_up_at)], ['Updated', fmtDate(it.updated_at)]].map(([l, v]) => `<td data-l="${l}" class="${v ? '' : 'nil'}">${esc(v) || '<span class="muted">Not set</span>'}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
  const calendar = list => {
    const now = new Date(), m = T.month ? new Date(T.month[0], T.month[1], 1) : new Date(now.getFullYear(), now.getMonth(), 1);
    const lead = (m.getDay() + 6) % 7, days = {};  // weeks start on Monday
    list.forEach(it => EVENTS.forEach(([k, t, c]) => { const d = toDate(it[k]); if (d) (days[dayKey(d)] = days[dayKey(d)] || []).push({ it, t, c, d }); }));
    Object.values(days).forEach(v => v.sort((a, b) => a.d - b.d));
    const weeks = Math.ceil((lead + new Date(m.getFullYear(), m.getMonth() + 1, 0).getDate()) / 7);
    const cell = n => { const d = new Date(m.getFullYear(), m.getMonth(), 1 - lead + n), evs = days[dayKey(d)] || [];
      return `<td class="${d.getMonth() !== m.getMonth() ? 'out' : ''} ${dayKey(d) === dayKey(now) ? 'today' : ''}"><span class="d">${d.getDate()}</span>${evs.slice(0, 3).map(e =>
        `<button class="ev ${e.c}" data-open="${+e.it.id}" title="${esc(e.t + ': ' + e.it.title + ' at ' + e.it.company)}"><b>${e.t}</b> ${esc(e.it.company)}</button>`).join('')}${evs.length > 3 ? `<span class="small muted">${evs.length - 3} more</span>` : ''}</td>`; };
    const month = Object.entries(days).filter(([k]) => k.startsWith(dayKey(m).slice(0, 7))).sort(([a], [b]) => a < b ? -1 : 1);
    return `<div class="card"><div class="row spread wrap"><h2 aria-live="polite">${esc(m.toLocaleDateString(undefined, { month: 'long', year: 'numeric' }))}</h2><div class="row"><button data-m="-1" aria-label="Previous month">${icon('left', 's')}</button><button data-m="0">Today</button><button data-m="1" aria-label="Next month">${icon('right', 's')}</button></div></div>
      <table class="cal"><thead><tr>${['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'].map(d => `<th scope="col">${d}</th>`).join('')}</tr></thead><tbody>${Array.from({ length: weeks }, (_, w) => `<tr>${Array.from({ length: 7 }, (_, i) => cell(w * 7 + i)).join('')}</tr>`).join('')}</tbody></table>
      <div class="agenda"><h3>This month</h3>${month.map(([k, v]) => `<div class="agrow"><b>${esc(toDate(k).toLocaleDateString(undefined, { weekday: 'short', day: 'numeric' }))}</b><div>${v.map(e => `<button class="ev ${e.c}" data-open="${+e.it.id}"><b>${e.t}</b> ${esc(e.it.title)} at ${esc(e.it.company)}</button>`).join('')}</div></div>`).join('') || '<p class="muted">Nothing is planned this month. Open a job to add an interview or a follow-up date.</p>'}</div></div>`;
  };
  const paint = () => {
    const focus = document.activeElement?.dataset?.stage, list = shown();
    main.querySelectorAll('[data-view]').forEach(b => { const on = b.dataset.view === T.view; b.classList.toggle('on', on); b.setAttribute('aria-pressed', on); });
    $('#t-n', main).textContent = !items.length ? '' : T.q ? `${list.length} of ${items.length} jobs` : plural(items.length, 'job');
    box.innerHTML = !items.length ? emptyBox('Nothing tracked yet', 'Save a job on Find jobs, or add one you found somewhere else.', '<button class="primary" data-nav="jobs">Find jobs</button>')
      : !list.length ? '<div class="card"><p class="muted">No job matches that filter.</p></div>' : { board, table, calendar }[T.view](list);
    bind(); if (focus) $(`[data-stage="${+focus}"]`, box)?.focus();
  };
  const move = async (it, stage) => {
    if (!it || it.stage === stage) return;
    const old = it.stage; it.stage = stage; paint();
    try { Object.assign(it, await api('/me/tracker/' + it.id, { method: 'PATCH', body: { stage } })); toast('Moved to ' + label(stage)); }
    catch (e) { it.stage = old; toast(e.message, true); }
    paint();
  };
  const closeAs = it => {
    const ov = modal(`<h2>Close this job</h2><p class="muted">${esc(it.title)} at ${esc(it.company)}. What happened?</p><div class="row wrap">${COLUMNS[5][1].map(k => `<button data-k="${k}">${esc(label(k))}</button>`).join('')}<button class="ghost" data-close>Cancel</button></div>`);
    ov.querySelectorAll('[data-k]').forEach(b => b.onclick = () => { ov.close(); move(it, b.dataset.k); });
  };
  const byId = id => items.find(i => i.id === +id);
  function bind() {
    box.querySelectorAll('[data-stage]').forEach(s => s.onchange = () => move(byId(s.dataset.stage), s.value));
    box.querySelectorAll('[data-open]').forEach(b => b.onclick = () => edit(byId(b.dataset.open)));
    box.querySelectorAll('[data-m]').forEach(b => b.onclick = () => {
      const n = +b.dataset.m, c = T.month || [new Date().getFullYear(), new Date().getMonth()], d = new Date(c[0], c[1] + n, 1);
      T.month = n ? [d.getFullYear(), d.getMonth()] : null; paint(); $(`[data-m="${n}"]`, box).focus();
    });
    box.querySelectorAll('.tcard').forEach(c => {
      c.ondragstart = e => { e.dataTransfer.setData('text/plain', c.dataset.id); e.dataTransfer.effectAllowed = 'move'; c.classList.add('drag'); };
      c.ondragend = () => c.classList.remove('drag');
    });
    box.querySelectorAll('.col').forEach(col => {
      col.ondragover = e => { e.preventDefault(); col.classList.add('over'); };
      col.ondragleave = e => { if (!col.contains(e.relatedTarget)) col.classList.remove('over'); };
      col.ondrop = e => {
        e.preventDefault(); col.classList.remove('over');
        const it = byId(e.dataTransfer.getData('text/plain')), c = +col.dataset.col;
        if (it && !COLUMNS[c][1].includes(it.stage)) c === 5 ? closeAs(it) : move(it, DROP_STAGE[c]);
      };
    });
  }
  function edit(it) {
    const ov = modal(`<h2>${esc(it.title)}</h2><p class="muted">${esc(it.company)}${it.location ? ', ' + place(it.location) : ''}</p>
      <div class="row wrap" style="margin-bottom:14px">${extLink(it.url, 'Open job page', 'btn')}${it.status !== 'manual' ? '<button data-app>Open application form</button>' : ''}<button data-iv>Practise interview</button></div>
      <form><div class="grid2"><label class="f"><span>Stage</span><select name="stage">${options(it)}</select></label>
        <label class="f"><span>Recruiter or contact</span><input name="recruiter" maxlength="500" value="${esc(it.recruiter)}"></label>
        <label class="f"><span>Interview</span><input name="interview_at" type="datetime-local" value="${localInput(it.interview_at)}"></label>
        <label class="f"><span>Follow up on</span><input name="follow_up_at" type="datetime-local" value="${localInput(it.follow_up_at)}"></label></div>
        <label class="f" data-why hidden><span>Why the stage changed (optional, kept in the history)</span><input name="note" maxlength="1000"></label>
        <label class="f"><span>Notes</span><textarea name="notes" rows="4" maxlength="10000">${esc(it.notes)}</textarea></label>
        <p class="small muted">${it.applied_at ? 'Applied ' + esc(fmtDate(it.applied_at)) + '. ' : ''}${it.resume ? 'Resume: ' + esc(it.resume) + '. ' : ''}${it.has_cover_letter ? 'Has a cover letter.' : ''}</p>
        <div class="errbox" role="alert"></div><div class="row wrap end"><button type="button" data-close>Cancel</button><button class="primary">Save</button></div></form>
      <div class="section"><h3>History</h3><div data-hist><p class="small muted">Loading…</p></div></div>`, 'wide');
    const f = $('form', ov), hist = $('[data-hist]', ov);
    f.stage.onchange = () => { $('[data-why]', ov).hidden = f.stage.value === it.stage; };
    $('[data-iv]', ov).onclick = () => { ov.close(); go('interview', { application_id: it.id, title: it.title, company: it.company }); };
    const ap = $('[data-app]', ov); if (ap) ap.onclick = () => { ov.close(); go('application', it.id); };
    f.onsubmit = e => {
      e.preventDefault();
      const body = {};
      if (f.stage.value !== it.stage) { body.stage = f.stage.value; body.note = f.note.value.trim(); }
      for (const k of ['notes', 'recruiter']) if (f[k].value !== (it[k] || '')) body[k] = f[k].value;
      for (const k of ['interview_at', 'follow_up_at']) if (f[k].value !== localInput(it[k])) body[k] = f[k].value ? new Date(f[k].value).toISOString() : null;
      if (!Object.keys(body).length) return ov.close();
      sendForm(f, e.submitter, async () => { Object.assign(it, await api('/me/tracker/' + it.id, { method: 'PATCH', body })); ov.close(); paint(); toast('Saved'); });
    };
    api(`/me/tracker/${it.id}/history`).then(h => { hist.innerHTML = arr(h).length ? `<ol class="hist">${h.map(x => `<li><b>${esc(label(x.to_stage))}</b> <span class="small muted">${x.from_stage ? 'from ' + esc(label(x.from_stage)) + ', ' : ''}${esc(fmtTime(x.created_at))}</span>${x.note ? `<div class="small">${esc(x.note)}</div>` : ''}</li>`).join('')}</ol>` : '<p class="small muted">No changes yet.</p>'; })
      .catch(() => { hist.innerHTML = '<p class="small muted">The history could not be loaded.</p>'; });
  }
  $('#t-add', main).onclick = () => {
    const ov = modal(`<h2>Add a job</h2><p class="muted small">For a job you found somewhere else. This only tracks it. To have JobPilot read a form, use Applications.</p><form><div class="grid2">
      <label class="f"><span>Job title</span><input name="title" required maxlength="300"></label><label class="f"><span>Company</span><input name="company" required maxlength="200"></label>
      <label class="f"><span>Location (optional)</span><input name="location" maxlength="200"></label><label class="f"><span>Stage</span><select name="stage">${options({})}</select></label></div>
      <label class="f"><span>Job link (optional)</span><input name="url" type="url" maxlength="2000" placeholder="https://"></label><div class="errbox" role="alert"></div><div class="row wrap end"><button type="button" data-close>Cancel</button><button class="primary">Add job</button></div></form>`);
    $('form', ov).onsubmit = e => { e.preventDefault(); const body = Object.fromEntries(new FormData(e.target));
      sendForm(e.target, e.submitter, async () => { items.unshift(await api('/me/tracker', { method: 'POST', body })); ov.close(); paint(); toast('Job added'); }); };
  };
  $('#t-csv', main).onclick = e => busy(e.currentTarget, () => downloadFile('/me/tracker/export.csv', 'applications.csv'));
  $('#t-q', main).oninput = e => { T.q = e.target.value; paint(); };
  main.querySelectorAll('[data-view]').forEach(b => b.onclick = () => { T.view = b.dataset.view; paint(); });
  paint();
};
