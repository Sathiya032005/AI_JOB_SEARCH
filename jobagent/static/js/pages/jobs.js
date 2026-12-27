/* ---------------- find jobs ---------------- */
const FDEF = { q: '', min: 0, src: '', sort: 'score', skill: '', level: '', type: '', mode: '', pay: '', cur: '', days: '', salary: false };
const PAGE = 20;
const PARTS = Object.entries(WEIGHT_NAMES);
const LEVELS = { internship: 'Internship', fresher: 'Fresher', mid: 'Mid level', senior: 'Senior' };
const MODES = { remote: 'Remote', hybrid: 'Hybrid', onsite: 'On-site' };
const CURRENCIES = ['INR', 'USD', 'EUR', 'GBP', 'AED', 'SGD', 'CAD', 'AUD'];
const kindName = v => nice(String(v ?? '').replace(/-/g, ' '));
function monthly(j) {
  const [a, b] = [j.salary_month_min, j.salary_month_max].map(v => v ? cash(v, j.salary_currency) : ''); if (!a && !b) return '';
  return (a && b && a !== b ? `${a} to ${b}` : b && !a ? `Up to ${b}` : a || b) + ' a month';
}
/* The seven parts of the score. A part the posting says nothing about has no bar. */
function whyScore(j) {
  const d = j.details || {}, p = d.parts || {}, w = d.weights || {};
  if (!Object.keys(p).length) return '<p class="muted small">This job was scored before the breakdown existed. Search again to see it.</p>';
  const used = PARTS.reduce((s, [k]) => s + (p[k] == null ? 0 : +w[k] || 0), 0) || 1, exp = d.experience || {}, edu = d.education || {};
  return `<div class="why">${PARTS.map(([k, t]) => p[k] == null ? `<div class="miss na"><span>${t}</span><span class="small muted">Not mentioned, so not counted</span></div>`
      : `<div class="miss"><span>${t} <small class="muted">${Math.round((+w[k] || 0) / used * 100)}% of the score</small></span><div class="bar" aria-hidden="true"><i class="calm" style="width:${clamp(p[k] * 100)}%"></i></div><b class="small">${clamp(p[k] * 100)}%</b></div>`).join('')}</div>
    ${+d.factor < 1 ? '<p class="small muted">The total is lowered because of the location, the experience asked for, or a very different role.</p>' : ''}
    ${arr(d.reasons).length ? bullets(d.reasons) : ''}
    <p class="small muted">${[exp.required != null && `Asks for ${exp.required}+ years${exp.yours != null ? `, you have ${exp.yours}` : ''}.`, edu.required && `Asks for a ${edu.required}.`, d.salary_ok === false && 'The pay is below your minimum.', d.limited_info && 'The posting says very little, so treat this score as a rough guide.'].filter(Boolean).map(esc).join(' ')}</p>`;
}
/* The score as a chart: one bar for each part. The width is how much the part counts, the height is how well it fits. */
function scoreTape(j) {
  const d = j.details || {}, p = d.parts || {}, w = d.weights || {}, has = PARTS.filter(([k]) => p[k] != null && +w[k] > 0);
  if (!has.length) return `<div class="tape" aria-hidden="true"><i style="flex:1;--v:${clamp(j.score)}"></i></div>`;
  return `<div class="tape" role="img" aria-label="${esc(has.map(([k, t]) => `${t} ${clamp(p[k] * 100)}%`).join(', '))}">${has.map(([k, t]) => `<i style="flex:${+w[k]};--v:${clamp(p[k] * 100)}" title="${esc(t)}: ${clamp(p[k] * 100)}%"></i>`).join('')}</div>`;
}
function jobCard(j) {
  const pay = monthly(j), d = j.details || {}, req = arr(d.missing_required), opt = arr(d.missing_optional), id = +j.id, old = !req.length && !opt.length ? arr(j.missing) : [], url = httpUrl(j.url);
  return `<article class="job" data-jid="${id}" aria-labelledby="jt${id}">
    <div class="fit"><b>${clamp(j.score)}<small>%</small></b><span class="small">${esc(j.category || 'Match')}</span>${scoreTape(j)}</div>
    <div><h2 id="jt${id}">${url ? `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(j.title)}</a>` : esc(j.title)}</h2>
      <div class="facts">${esc(j.company)}${j.location ? ', ' + place(j.location) : ''}</div>
      <div class="small muted">From ${esc(j.source || j.platform || 'an unknown source')}${j.posted ? ', posted ' + esc(fmtDate(j.posted) || j.posted) : ''}</div>
    <div class="tags">${pay ? `<span class="tag s">${pay}</span>` : j.salary ? `<span class="tag s">${esc(j.salary)}</span>` : ''}${j.work_mode ? `<span class="tag r">${esc(MODES[j.work_mode] || nice(j.work_mode))}</span>` : j.remote ? '<span class="tag r">Remote</span>' : ''}${j.level ? `<span class="tag ty">${esc(LEVELS[j.level] || nice(j.level))}</span>` : ''}${j.job_type ? `<span class="tag ty">${esc(kindName(j.job_type))}</span>` : ''}${j.visa === 'yes' ? '<span class="tag n">Visa support</span>' : ''}${arr(j.tags).filter(t => ![MODES[j.work_mode], j.remote && 'Remote', LEVELS[j.level], j.job_type && kindName(j.job_type)].some(x => x && x.toLowerCase() === String(t).toLowerCase())).slice(0, 4).map(t => `<span class="tag">${esc(t)}</span>`).join('')}</div>
    <div class="fits small">${arr(j.matched).length ? `<div><b>You have:</b> ${esc(j.matched.join(', '))}</div>` : ''}${req.length ? `<div><b>Main skills you lack:</b> ${esc(req.join(', '))}</div>` : ''}${opt.length ? `<div class="muted"><b>Optional:</b> ${esc(opt.join(', '))}</div>` : ''}${old.length ? `<div class="muted"><b>Also asks for:</b> ${esc(old.join(', '))}</div>` : ''}
      ${j.note ? `<div style="color:var(--warn)">${esc(j.note)}</div>` : ''}</div>
    <details class="whybox"><summary>Why this score</summary>${whyScore(j)}</details>
    <div class="row wrap acts">${extLink(j.url, 'Apply on site', 'btn apply')}
      ${j.status === 'hidden' || j.status === 'applied' ? `<button data-mark="new" data-id="${id}">Move back to matches</button>` : `<button data-mark="${j.status === 'saved' ? 'new' : 'saved'}" data-id="${id}" aria-pressed="${j.status === 'saved'}">${j.status === 'saved' ? icon('check', 's') + 'Saved' : 'Save'}</button><button data-mark="applied" data-id="${id}">I applied</button>`}
      <div class="menuwrap"><button data-menu="${id}" aria-haspopup="menu" aria-expanded="false" aria-label="More actions for ${esc(j.title)}">More${icon('down', 's')}</button></div>
      <label class="check small cmpbox"><input type="checkbox" data-compare="${id}" ${state.compare?.has(id) ? 'checked' : ''}><span>Compare</span></label></div></div></article>`;
}

/* A small menu under a button, usable with arrow keys. */
function openMenu(btn, items) {
  const wrap = btn.parentElement; if ($('.menu', wrap)) return closeMenu();
  closeMenu();
  const m = document.createElement('div'); m.className = 'menu'; m.setAttribute('role', 'menu');
  items.forEach(([t, fn]) => { const b = document.createElement('button'); b.setAttribute('role', 'menuitem'); b.tabIndex = -1; b.textContent = t; b.onclick = () => { closeMenu(); btn.focus(); fn(); }; m.append(b); });
  wrap.append(m); btn.setAttribute('aria-expanded', true);
  const r = m.getBoundingClientRect(), low = innerHeight - (innerWidth <= 760 ? 70 : 8) - ($('.cmpbar')?.offsetHeight || 0);
  if (r.right > innerWidth - 8) m.classList.add('left');
  if (r.bottom > low && r.top - r.height > 60) m.classList.add('up');
  const all = [...m.children]; all[0].focus({ preventScroll: true });
  m.onkeydown = e => {
    const i = all.indexOf(document.activeElement), to = { ArrowDown: i + 1, ArrowUp: i - 1, Home: 0, End: all.length - 1 }[e.key];
    if (to !== undefined) { e.preventDefault(); all[(to + all.length) % all.length].focus(); } else if (e.key === 'Escape') { e.preventDefault(); closeMenu(); btn.focus(); } else if (e.key === 'Tab') closeMenu();
  };
}
function closeMenu() { document.querySelectorAll('.menu').forEach(m => { m.parentElement.firstElementChild.setAttribute('aria-expanded', false); m.remove(); }); }
document.addEventListener('pointerdown', e => { if (!e.target.closest('.menuwrap')) closeMenu(); });

async function compareJobs() {
  const r = await api('/me/jobs/compare?ids=' + [...state.compare.keys()].join(',')), js = arr(r.jobs), row = (t, fn) => [t, js.map(fn)], join = l => esc(arr(l).join(', '));
  modal(`<h2>Compare jobs</h2>${r.verdict ? `<p>${esc(r.verdict)}</p>` : ''}${compareTable(js.map(j => j.title), [row('Match', j => `<b>${clamp(j.score)}%</b> ${esc(j.category)}`), row('Company', j => esc(j.company)), row('Location', j => place(j.location)), row('Pay', j => monthly(j) || esc(j.salary)),
    row('Work mode', j => esc(MODES[j.work_mode] || '')), row('Level', j => esc(LEVELS[j.level] || '')), row('Years asked for', j => esc(j.details?.experience?.required ?? '')), row('You have', j => join(j.matched)), row('Main skills you lack', j => join(j.details?.missing_required) || 'None'), row('Optional skills', j => join(j.details?.missing_optional) || 'None'), row('Posted', j => esc(fmtDate(j.posted))), row('Link', j => extLink(j.url, 'Open'))])}
    ${arr(r.common_skills).length ? `<p class="small"><b>All of them ask for:</b> ${join(r.common_skills)}</p>` : ''}<div class="row wrap end"><button data-close>Close</button></div>`, 'xl');
}

PAGES.jobs = async main => {
  const soft = (p, d) => p.catch(() => d);
  const [all, links, prefs, cats] = await Promise.all([api('/me/jobs?limit=500'), soft(api('/me/search/links'), []), soft(api('/me/search/preferences'), null), soft(api('/job-categories'), [])]);
  if (!main.isConnected) return;
  const F = state.filters = { ...FDEF, ...(state.filters || {}) }, tab = state.jobTab = state.jobTab || 'new', compare = state.compare = state.compare || new Map(), last = state.lastSearch;
  const inTab = all.filter(j => j.status === tab), uniq = k => [...new Set(all.map(j => j[k]).filter(Boolean))].sort();
  const skillCount = {}; inTab.forEach(j => arr(j.matched).forEach(k => skillCount[k] = (skillCount[k] || 0) + 1));
  const topSkills = Object.entries(skillCount).sort((a, b) => b[1] - a[1]).slice(0, 8).map(e => e[0]);
  const failed = arr(state.sources).filter(s => !s.ok).map(s => s.name);
  const pick = (id, label, any, opts) => `<label class="f0"><span>${label}</span><select id="${id}"><option value="">${any}</option>${opts.map(([v, t]) => `<option value="${esc(v)}">${esc(t)}</option>`).join('')}</select></label>`;
  const tabs = [['new', 'Matches'], ['saved', 'Saved'], ['applied', 'Applied'], ['hidden', 'Hidden']];
  main.innerHTML = `${pageHead('Find jobs', 'Jobs that match your resume, best first. Open one and apply.')}
    <form class="card" id="sf" role="search">
      <div class="row wrap" style="gap:10px"><input id="sq" name="q" type="search" aria-label="Search any job" placeholder="Search jobs" value="${esc(state.searchQ || '')}" maxlength="100" autocomplete="off">
        <button class="primary" id="find">Search for jobs</button></div>
      <p class="small muted">Searches every job source and ranks the results by how well they fit your resume. Leave it empty to search by your resume.<span id="ej"></span></p>
      ${arr(cats).length ? `<div class="chiprow" role="group" aria-label="Search a field">${cats.map(c => `<button type="button" data-cat="${esc(c.query)}">${esc(c.name)}</button>`).join('')}</div>` : ''}
      <label class="check small"><input type="checkbox" id="elsewhere" ${state.elsewhere ? 'checked' : ''}><span>Include jobs limited to other cities or countries</span></label>
      ${last ? `<p class="small" id="sres"><b>${plural(+last.found, 'job')}${last.query ? ' for “' + esc(last.query) + '”' : ' matching your resume'} from ${plural(last.sources, 'source')}</b></p>` : ''}</form>
    ${failed.length ? `<p class="small" style="color:var(--warn)">Could not reach: ${esc(failed.join(', '))}. Results from the other sources are shown.</p>` : ''}
    <div class="row wrap tabrow" role="group" aria-label="Lists">${tabs.map(([k, t]) => `<button data-tab="${k}" aria-pressed="${tab === k}" class="${tab === k ? 'primary' : ''}">${t}</button>`).join('')}</div>
    <div class="card filters"><div class="row wrap"><input id="q" type="search" aria-label="Filter these results" placeholder="Filter by title, company or skill" value="${esc(F.q)}" style="flex:1 1 200px;max-width:340px">
        <select id="f-sort" aria-label="Sort by"><option value="score">Best match first</option><option value="newest">Newest first</option><option value="salary">Highest pay first</option><option value="company">Company A to Z</option></select>
        <button type="button" id="f-more" aria-expanded="false" aria-controls="f-box">More filters</button><span class="small muted" id="count" style="margin-left:auto" aria-live="polite"></span></div>
      <div id="f-box" hidden><div class="fgrid">${pick('f-level', 'Level', 'Any level', uniq('level').map(v => [v, LEVELS[v] || nice(v)]))}${pick('f-type', 'Job type', 'Any type', uniq('job_type').map(v => [v, kindName(v)]))}${pick('f-mode', 'Work mode', 'Any', Object.entries(MODES))}${pick('f-days', 'Date posted', 'Any time', [[1, 'Last 24 hours'], [7, 'Last 7 days'], [14, 'Last 14 days'], [30, 'Last 30 days']])}${pick('f-src', 'Source', 'All sources', uniq('source').map(v => [v, v]))}
          <label class="f0"><span>Yearly pay from</span><input id="f-pay" type="number" min="0" step="1000" inputmode="numeric" placeholder="Any"></label>${pick('f-cur', 'Currency', 'Any currency', CURRENCIES.map(c => [c, c]))}</div>
        <label class="check small"><input type="checkbox" id="f-sal"><span>Only jobs that state their pay</span></label>
        <div class="row wrap chips">${[0, 50, 70, 85].map(n => `<button type="button" data-min="${n}">${n ? n + '%+ match' : 'All scores'}</button>`).join('')}${topSkills.map(k => `<button type="button" data-skill="${esc(k)}">${esc(k)}</button>`).join('')}</div></div>
      <button type="button" class="ghost" id="f-clear" hidden>Clear filters</button></div>
    <p class="small muted listhead" id="key" hidden>Each bar under a score is one part of it. Wider parts count more, taller parts fit you better.</p>
    <div id="list"></div><div class="more" id="more"></div>
    <div class="card"><h2>Search the job boards</h2><p class="muted small">LinkedIn, Naukri and others don't allow apps to collect their listings, so open these ready-made searches and apply there.</p>
      ${arr(links).map(g => `<div style="margin-bottom:10px"><b>${esc(g.query)}</b><div class="row wrap">${arr(g.links).map(l => extLink(l.url, l.name, 'btn')).join('')}</div></div>`).join('') || '<p class="muted">Save your profile to get search links.</p>'}</div>
    ${prefs ? searchSettings(prefs) : '<div class="card"><h2>Search settings</h2><p class="muted">Your settings could not be loaded. Reload the page to change them.</p></div>'}`;

  const list = $('#list', main), el = id => $('#' + id, main);
  let shown = PAGE, items = [], seq = 0;
  const counts = () => tabs.forEach(([k, t]) => { $(`[data-tab="${k}"]`, main).textContent = `${t} (${all.filter(j => j.status === k).length})`; });
  const active = () => Object.keys(FDEF).filter(k => k !== 'sort' && k !== 'q' && F[k] !== FDEF[k] && !(k === 'cur' && !F.pay)).length;
  const paint = () => {
    const vis = items.slice(0, shown), none = last && !+last.found && tab === 'new' && !all.length;
    list.innerHTML = vis.map(jobCard).join('') || (none ? emptyBox('No jobs found' + (last.query ? ` for “${esc(last.query)}”` : ''), 'Try a broader word, such as “engineer” instead of a long title, or include jobs from other countries.')
      : inTab.length ? emptyBox('No jobs match these filters', 'Clear a filter to see more.') : emptyBox('Nothing here yet', { new: 'Upload your resume under Profile, then press Search for jobs.', saved: 'Press Save on a job to keep it here and in your tracker.' }[tab] || 'Jobs you move here will show up in this list.', tab === 'new' ? '<button data-nav="profile">Open profile</button>' : ''));
    el('key').hidden = !vis.length;
    el('count').textContent = inTab.length ? `Showing ${vis.length} of ${items.length}` : '';
    el('more').innerHTML = items.length > shown ? `<button>Show ${Math.min(PAGE, items.length - shown)} more</button>` : '';
    const mb = $('button', el('more')); if (mb) mb.onclick = () => { const at = shown; shown += PAGE; paint(); $(`.job:nth-child(${at + 1}) [data-menu]`, list)?.focus({ preventScroll: true }); };
    counts(); bindCards(); compareBar();
  };
  const load = async () => {
    const my = ++seq, p = new URLSearchParams({ status: tab, sort: F.sort, limit: 500 });
    for (const [k, v] of [['q', F.q.trim()], ['min_score', F.min], ['source', F.src], ['level', F.level], ['job_type', F.type], ['work_mode', F.mode], ['posted_days', F.days], ['min_salary', F.pay], ['currency', F.pay && F.cur]]) if (v) p.set(k, v);
    main.querySelectorAll('[data-min]').forEach(b => { const on = +b.dataset.min === F.min; b.classList.toggle('on', on); b.setAttribute('aria-pressed', on); });
    main.querySelectorAll('[data-skill]').forEach(b => { const on = b.dataset.skill === F.skill; b.classList.toggle('on', on); b.setAttribute('aria-pressed', on); });
    const n = active(); el('f-more').textContent = n ? `More filters (${n})` : 'More filters'; el('f-clear').hidden = !n && !F.q;
    try {
      const r = arr(await api('/me/jobs?' + p)); if (my !== seq) return;
      items = r.filter(j => (!F.salary || j.salary || j.salary_min || j.salary_max) && (!F.skill || arr(j.matched).some(m => m.toLowerCase() === F.skill.toLowerCase())));
      shown = PAGE; if (main.isConnected) paint();
    } catch (e) { if (my !== seq) return; list.innerHTML = `<div class="card" role="alert"><p>The list could not be loaded. ${esc(e.message)}</p><button>Try again</button></div>`; $('button', list).onclick = load; }
  };
  const fields = { 'f-sort': 'sort', 'f-level': 'level', 'f-type': 'type', 'f-mode': 'mode', 'f-days': 'days', 'f-src': 'src', 'f-cur': 'cur' };
  const sync = () => { for (const [id, k] of Object.entries(fields)) el(id).value = F[k]; el('q').value = F.q; el('f-pay').value = F.pay; el('f-sal').checked = F.salary; };
  let timer; const later = () => { clearTimeout(timer); timer = setTimeout(load, 300); };
  for (const [id, k] of Object.entries(fields)) el(id).onchange = e => { F[k] = e.target.value; load(); };
  el('q').oninput = e => { F.q = e.target.value; later(); };
  el('f-pay').oninput = e => { F.pay = +e.target.value > 0 ? String(Math.round(+e.target.value)) : ''; later(); };
  el('f-sal').onchange = e => { F.salary = e.target.checked; load(); };
  main.querySelectorAll('[data-min]').forEach(b => b.onclick = () => { F.min = +b.dataset.min; load(); });
  main.querySelectorAll('[data-skill]').forEach(b => b.onclick = () => { F.skill = F.skill === b.dataset.skill ? '' : b.dataset.skill; load(); });
  el('f-clear').onclick = () => { Object.assign(F, FDEF); sync(); load(); el('q').focus(); };
  const toggle = on => { state.moreFilters = on; el('f-box').hidden = !on; el('f-more').setAttribute('aria-expanded', on); };
  el('f-more').onclick = () => toggle(el('f-box').hidden); toggle(state.moreFilters ?? active() > 0);
  el('elsewhere').onchange = e => { state.elsewhere = e.target.checked; };
  main.querySelectorAll('[data-tab]').forEach(b => b.onclick = () => { state.jobTab = b.dataset.tab; render(); });
  main.querySelectorAll('[data-cat]').forEach(b => b.onclick = () => { if (el('find').disabled) return; el('sq').value = b.dataset.cat; el('sf').requestSubmit(); });

  el('sf').onsubmit = e => {
    e.preventDefault(); const kw = el('sq').value.trim(); state.searchQ = kw;
    busy(el('find'), async () => {
      const names = ['remote job boards', 'company career pages', 'your saved searches'], radar = document.createElement('div'); radar.className = 'card radar rise'; radar.setAttribute('role', 'status');
      radar.innerHTML = `<div class="scope"></div><div><h2>${kw ? 'Searching for ' + esc(kw) + ' jobs' : 'Searching for your matches'}</h2><p class="muted" aria-hidden="true">${kw ? 'Starting the search' : 'Reading your resume'}</p></div>`;
      el('sf').after(radar);
      let k = 0; const iv = setInterval(() => { $('p', radar).textContent = 'Checking ' + names[k++ % 2] + '…'; }, 1200);
      try {
        const r = await api('/me/jobs/search?include_elsewhere=' + !!state.elsewhere + (kw ? '&q=' + encodeURIComponent(kw) : ''), { method: 'POST' }), ok = arr(r.sources).filter(s => s.ok).length;
        state.sources = r.sources; state.jobTab = 'new'; state.filters = null; state.lastSearch = { found: r.found, query: r.query || kw, sources: ok };
        toast(ok ? (kw ? `${r.found} jobs for “${kw}”` : `${r.found} matches`) + ` from ${r.scanned} jobs checked` : 'No job source could be reached. Check your internet connection.', !ok);
        if (state.page === 'jobs') render();
      } finally { clearInterval(iv); radar.remove(); }
    });
  };

  const mark = async (j, status, btn) => {
    const at = items.indexOf(j); await api(`/me/jobs/${j.id}/status`, { method: 'POST', body: { status } });
    if (status === 'applied') { confetti(btn); await new Promise(r => setTimeout(r, reduced() ? 0 : 600)); }
    toast({ saved: 'Saved. It is in your tracker too.', applied: 'Nice work. Marked as applied.', hidden: 'Hidden. You can find it under Hidden.', new: 'Moved back to matches' }[status]);
    (all.find(x => x.id === j.id) || {}).status = j.status = status; items = items.filter(x => x !== j); inTab.splice(inTab.findIndex(x => x.id === j.id), 1);
    if (main.isConnected) { paint(); ($(`.job:nth-child(${Math.min(at, items.length - 1) + 1}) [data-menu]`, list) || $(`[data-tab="${tab}"]`, main)).focus({ preventScroll: true }); }
  };
  function bindCards() {
    const byId = id => items.find(j => j.id === +id);
    list.querySelectorAll('[data-mark]').forEach(b => b.onclick = () => busy(b, () => mark(byId(b.dataset.id), b.dataset.mark, b)));
    list.querySelectorAll('[data-menu]').forEach(b => b.onclick = () => {
      const j = byId(b.dataset.menu), ref = { match_id: j.id, title: j.title, company: j.company };
      openMenu(b, [['Get ready for this job', () => go('ready', ref)], ['Tailor resume', () => go('documents', { create: { kind: 'resume', ...ref } })], ['Cover letter', () => coverLetterModal(j)], ['Resume tips', () => resumeTipsModal(j)], ['Practise interview', () => go('interview', ref)],
        ['Ask assistant', () => go('assistant', { job: { id: j.id, title: j.title, company: j.company } })], ...(j.status === 'hidden' ? [] : [['Not interested', () => busy(b, () => mark(j, 'hidden', b))]])]);
    });
    list.querySelectorAll('[data-compare]').forEach(c => c.onchange = () => {
      const id = +c.dataset.compare; if (c.checked && compare.size >= 4) { c.checked = false; return toast('You can compare up to 4 jobs.', true); }
      c.checked ? compare.set(id, byId(id).title) : compare.delete(id); compareBar();
    });
  }
  function compareBar() {
    let bar = $('.cmpbar'); for (const id of compare.keys()) if (!all.some(j => j.id === id)) compare.delete(id);
    if (!compare.size) return bar?.remove();
    if (!bar) { bar = document.createElement('div'); bar.className = 'cmpbar'; bar.setAttribute('role', 'region'); bar.setAttribute('aria-label', 'Compare jobs'); $('.shell').append(bar); }
    bar.innerHTML = `<span class="grow" role="status">${compare.size === 1 ? 'Pick one more job to compare' : `${compare.size} jobs picked`}</span><button data-c0>Clear</button><button class="primary" data-c1 ${compare.size < 2 ? 'disabled' : ''}>Compare</button>`;
    $('[data-c0]', bar).onclick = () => { compare.clear(); list.querySelectorAll('[data-compare]').forEach(c => c.checked = false); compareBar(); };
    $('[data-c1]', bar).onclick = e => busy(e.currentTarget, compareJobs);
  }
  if (prefs) $('#sp', main).onsubmit = e => {
    e.preventDefault(); const f = e.target;
    const body = { ...prefs, titles: commas(f.titles.value), location: f.location.value.trim(), companies: lines(f.companies.value), min_salary: +f.min_salary.value > 0 ? Math.round(+f.min_salary.value) : null, salary_currency: f.salary_currency.value, work_mode: f.work_mode.value,
      links: lines(f.links.value).map(l => { const i = l.indexOf('|'); return i < 0 ? { url: l } : { name: l.slice(0, i).trim(), url: l.slice(i + 1).trim() }; }) };
    sendForm(f, e.submitter, async () => { await api('/me/search/preferences', { method: 'PUT', body }); toast('Settings saved. They apply from your next search.'); render(); });
  };
  sync(); await load();
  const ej = await soft(api('/me/employer-jobs'), null);  // openings read from employers' own job boards
  if (ej?.enabled && main.isConnected) el('ej').textContent = ej.jobs ? ` Includes ${(+ej.jobs).toLocaleString()} openings straight from ${+ej.companies} employers, updated ${fmtDate(ej.updated_at)}.` : ' Openings from employer career pages are being collected and will appear soon.';
};

function searchSettings(p) {
  const cur = p.salary_currency || 'INR';
  return `<form class="card" id="sp"><h2 style="margin-bottom:12px">Search settings</h2><div class="grid2">
      <label class="f"><span>Job titles (comma separated, replaces the ones in your profile)</span><input name="titles" value="${esc(arr(p.titles).join(', '))}"></label>
      <label class="f"><span>Preferred location</span><input name="location" value="${esc(p.location)}" placeholder="e.g. Hyderabad"></label>
      <div class="grid2 tight"><label class="f"><span>Minimum yearly pay</span><input name="min_salary" type="number" min="0" max="10000000000" step="any" inputmode="numeric" value="${esc(p.min_salary)}" placeholder="No minimum"></label>
        <label class="f"><span>Currency</span><select name="salary_currency">${[...new Set([...CURRENCIES, cur])].map(c => `<option ${c === cur ? 'selected' : ''}>${esc(c)}</option>`).join('')}</select></label></div>
      <label class="f"><span>Work mode</span><select name="work_mode"><option value="">Any</option>${Object.entries(MODES).map(([k, t]) => `<option value="${k}" ${p.work_mode === k ? 'selected' : ''}>${t}</option>`).join('')}</select></label></div>
    <label class="f"><span>Company career pages to check, one per line (Greenhouse, Lever, Ashby or SmartRecruiters)</span><textarea name="companies" rows="3" placeholder="https://job-boards.greenhouse.io/company">${esc(arr(p.companies).join('\n'))}</textarea></label>
    <label class="f"><span>Your own search links, one per line as: Name | URL with {query} and {location}</span><textarea name="links" rows="3" placeholder="My site | https://example.com/jobs?q={query}&l={location}">${esc(arr(p.links).map(l => (l.name ? l.name + ' | ' : '') + l.url).join('\n'))}</textarea></label>
    <div class="errbox" role="alert"></div><div class="row end"><button class="primary">Save settings</button></div></form>`;
}
