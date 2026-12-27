/* ---------------- companies ---------------- */
const openingRows = l => arr(l).length ? `<ul class="rows">${l.map(o => `<li class="row wrap"><span class="grow"><b>${esc(o.title)}</b><span class="small muted">${[place(o.location), o.posted && 'posted ' + esc(fmtDate(o.posted))].filter(Boolean).join(', ')}</span></span>${o.new ? '<span class="pill ok">New</span>' : ''}${extLink(o.url, 'Open', 'btn')}</li>`).join('')}</ul>` : '<p class="muted">No open jobs found.</p>';
function spark(trend) {
  const v = arr(trend).map(t => +t.count || 0); if (v.length < 2) return '';
  const hi = Math.max(1, ...v), pts = v.map((n, i) => `${(i / (v.length - 1) * 96 + 2).toFixed(1)},${(26 - n / hi * 22).toFixed(1)}`).join(' ');
  return `<svg class="spark" viewBox="0 0 100 28" role="img" aria-label="Open jobs over time: ${v.join(', ')}"><polyline class="line" points="${pts}"/></svg>`;
}
function companyForm(c, done) {
  const ov = modal(`<h2>${c?.id ? 'Edit company' : 'Follow a company'}</h2><form><label class="f"><span>Company name</span><input name="name" required maxlength="200" value="${esc(c?.name)}" ${c?.id ? 'readonly' : ''}></label>
    <label class="f"><span>Careers page link (optional)</span><input name="careers_url" type="url" maxlength="500" value="${esc(c?.careers_url)}" placeholder="https://"><small class="muted">Greenhouse, Lever, Ashby and SmartRecruiters links can be checked for new jobs.</small></label>
    <label class="f"><span>Your notes (optional)</span><textarea name="notes" rows="3" maxlength="5000">${esc(c?.notes)}</textarea></label><div class="errbox" role="alert"></div><div class="row wrap end"><button type="button" data-close>Cancel</button><button class="primary">${c?.id ? 'Save' : 'Follow'}</button></div></form>`);
  $('form', ov).onsubmit = e => { e.preventDefault(); const { name, ...rest } = Object.fromEntries(new FormData(e.target));
    sendForm(e.target, e.submitter, async () => { await (c?.id ? api('/me/companies/' + c.id, { method: 'PATCH', body: rest }) : api('/me/companies', { method: 'POST', body: { name, ...rest } })); ov.close(); toast(c?.id ? 'Saved' : 'You now follow ' + name); done(); }); };
}

PAGES.companies = async main => {
  if (state.appId?.report) return companyReport(main, state.appId.report);
  const q = state.companyQ || '', d = await api('/me/companies' + (q ? '?q=' + encodeURIComponent(q) : '')), followed = arr(d.followed), found = arr(d.found);
  const checks = state.companyChecks = state.companyChecks || {}, picked = state.companyPick = state.companyPick || new Set();
  const follows = new Set(followed.map(c => c.name.toLowerCase()));
  const pick = name => `<label class="check small"><input type="checkbox" data-pick="${esc(name)}" ${picked.has(name) ? 'checked' : ''}><span>Compare</span></label>`;
  main.innerHTML = pageHead('Companies', 'Follow employers, see what they hire for and check for new openings.', '<button class="primary" id="c-add">Follow a company</button>') +
    `<form class="row wrap toolrow" id="c-form"><input type="search" name="q" aria-label="Find a company" placeholder="Find a company" value="${esc(q)}"><button>Search</button><button type="button" id="c-cmp" hidden></button></form>
    <h2 class="sec">Companies you follow</h2>${followed.length ? `<div class="cols cardcols">${followed.map(c => `<article class="card"><div class="row spread top"><h3>${esc(c.name)}</h3>${pick(c.name)}</div>
        ${c.supported ? `<div class="row spread"><p><b class="big">${+c.open_count || 0}</b> open${c.new_count ? ` <span class="pill ok">${+c.new_count} new</span>` : ''}</p>${spark(c.trend)}</div><p class="small muted">${c.checked_at ? 'Checked ' + esc(fmtTime(c.checked_at)) : 'Not checked yet'}</p>` : `<p class="small muted">${c.careers_url ? 'This careers page can only be opened by you.' : 'Add a careers page link to check for openings.'}</p>`}
        ${c.notes ? `<p class="small prewrap">${esc(c.notes)}</p>` : ''}
        <div class="row wrap">${c.supported ? `<button class="primary" data-check="${+c.id}">Check now</button>` : extLink(c.careers_url, 'Careers page', 'btn')}<button data-rep="${+c.id}">Report</button><button class="ghost" data-edit="${+c.id}">Edit</button><button class="ghost danger" data-un="${+c.id}">Unfollow</button></div>
        ${checks[c.id] ? `<details open class="section"><summary>${plural(checks[c.id].length, 'opening')}</summary>${openingRows(checks[c.id])}</details>` : ''}</article>`).join('')}</div>`
      : `<div class="card"><p class="muted">${q ? 'None of the companies you follow match that name.' : 'You do not follow any company yet. Pick one below, or add your own.'}</p></div>`}
    <h2 class="sec">In your matches</h2>${found.length ? `<div class="card flush"><ul class="rows">${found.map(c => `<li class="row wrap"><span class="grow"><b>${esc(c.name)}</b><span class="small muted">${plural(+c.open_jobs || 0, 'job')}, average match ${clamp(c.avg_score)}%${arr(c.locations).length ? ', ' + c.locations.slice(0, 2).map(place).join(' and ') : ''}</span>${arr(c.top_skills).length ? `<span class="small">${esc(c.top_skills.slice(0, 5).join(', '))}</span>` : ''}</span>
        ${pick(c.name)}${follows.has(c.name.toLowerCase()) ? '<span class="pill ok">Following</span>' : `<button data-follow="${esc(c.name)}">Follow</button>`}</li>`).join('')}</ul></div>`
      : `<div class="card"><p class="muted">${q ? 'No company in your matches has that name.' : 'Search for jobs and the companies behind them show up here.'}</p></div>`}
    <div id="c-dir"></div>`;
  const done = () => { if (state.page === 'companies') render(); };
  const on = (sel, fn) => main.querySelectorAll(sel).forEach(b => b.onclick = () => fn(b, followed.find(c => c.id === +(b.dataset.check || b.dataset.rep || b.dataset.edit || b.dataset.un))));
  $('#c-add', main).onclick = () => companyForm(null, done);
  $('#c-form', main).onsubmit = e => { e.preventDefault(); state.companyQ = e.target.q.value.trim(); render(); };
  on('[data-check]', (b, c) => busy(b, async () => { const r = await api(`/me/companies/${c.id}/check`, { method: 'POST' }); checks[c.id] = arr(r.openings); toast(`${c.name}: ${plural(+r.open_count || 0, 'open job')}, ${+r.new_count || 0} new`); if (main.isConnected) done(); }));
  on('[data-rep]', (b, c) => go('companies', { report: c.id }));
  on('[data-edit]', (b, c) => companyForm(c, done));
  on('[data-un]', (b, c) => askFirst(`Unfollow ${c.name}?`, 'Your notes about this company are removed too.', 'Unfollow', async () => { await api('/me/companies/' + c.id, { method: 'DELETE' }); picked.delete(c.name); toast('Unfollowed'); done(); }));
  main.querySelectorAll('[data-follow]').forEach(b => b.onclick = () => busy(b, async () => { await api('/me/companies', { method: 'POST', body: { name: b.dataset.follow } }); toast('You now follow ' + b.dataset.follow); done(); }));
  const cmp = $('#c-cmp', main), paintCmp = () => { cmp.hidden = picked.size < 2; cmp.textContent = `Compare ${picked.size} companies`; };
  main.querySelectorAll('[data-pick]').forEach(x => x.onchange = () => { const n = x.dataset.pick;
    if (x.checked && picked.size >= 5) { x.checked = false; return toast('You can compare up to 5 companies.', true); }
    x.checked ? picked.add(n) : picked.delete(n); main.querySelectorAll('[data-pick]').forEach(y => { if (y.dataset.pick === n) y.checked = x.checked; }); paintCmp(); });
  paintCmp();
  cmp.onclick = () => busy(cmp, async () => {
    const r = arr(await api('/me/companies/compare?names=' + encodeURIComponent([...picked].map(n => n.replace(/,/g, ' ')).join(','))));
    modal(`<h2>Compare companies</h2>${compareTable(r.map(c => c.name), [['Jobs in your matches', r.map(c => esc(c.open_jobs))], ['Average match', r.map(c => c.avg_score == null ? '' : clamp(c.avg_score) + '%')],
      ['Skills they ask for', r.map(c => esc(arr(c.top_skills).join(', ')))], ['Locations', r.map(c => arr(c.locations).map(place).join('<br>'))], ['Pay shown', r.map(c => arr(c.pay).map(esc).join('<br>'))]])}<div class="row wrap end"><button data-close>Close</button></div>`, 'xl');
  });
  part($('#c-dir', main), '/companies/directory', 'Company directory', (list, el) => {
    list = arr(list); if (!list.length) return;
    const cats = [...new Set(list.flatMap(c => arr(c.categories)))].sort();
    el.innerHTML = `<h2 class="sec">Directory</h2><div class="card"><p class="small muted">Well-known employers with links to their official job pages.</p><label class="f"><span>Field</span><select id="c-cat"><option value="">All fields</option>${cats.map(c => `<option>${esc(c)}</option>`).join('')}</select></label><ul class="rows" id="c-dl"></ul><button id="c-more" hidden>Show all</button></div>`;
    let all = false;
    const draw = () => {
      const cat = $('#c-cat', el).value, vis = list.filter(c => !cat || arr(c.categories).includes(cat));
      $('#c-dl', el).innerHTML = vis.slice(0, all ? 500 : 8).map(c => `<li class="row wrap"><span class="grow"><b>${esc(c.name)}</b><span class="small muted">${esc(arr(c.categories).join(', '))}</span></span>${extLink(c.careers_url, 'Careers page', 'btn')}${follows.has(c.name.toLowerCase()) ? '<span class="pill ok">Following</span>' : `<button data-df="${esc(c.name)}">Follow</button>`}</li>`).join('');
      $('#c-more', el).hidden = all || vis.length <= 8;
      el.querySelectorAll('[data-df]').forEach(b => b.onclick = () => busy(b, async () => { const c = list.find(x => x.name === b.dataset.df); await api('/me/companies', { method: 'POST', body: { name: c.name, careers_url: c.careers_url } }); toast('You now follow ' + c.name); done(); }));
    };
    $('#c-cat', el).onchange = draw; $('#c-more', el).onclick = () => { all = true; draw(); }; draw();
  });
};
/* One column per item. Cells are HTML that is already escaped. */
const compareTable = (heads, rows) => `<div class="scrollx" tabindex="0" role="region" aria-label="Comparison"><table class="cmp"><thead><tr><td></td>${heads.map(h => `<th scope="col">${esc(h)}</th>`).join('')}</tr></thead><tbody>${rows.map(([t, cells]) => `<tr><th scope="row">${t}</th>${cells.map(c => `<td>${c || '<span class="muted">Not stated</span>'}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;

async function companyReport(main, id) {
  main.innerHTML = `<div class="card"><p class="muted" role="status"><span class="spinner"></span> Building the report. This can take a moment.</p></div>${skeleton(2)}`;
  const r = await api(`/me/companies/${id}/report`), h = r.hiring || {};
  const counts = (o, draw) => barRows(Object.entries(o || {}).sort((a, b) => b[1] - a[1]).slice(0, 8), 0, draw);
  const list = (t, l) => arr(l).length ? `<div class="card"><h2>${t}</h2>${bullets(l)}</div>` : '';
  main.innerHTML = `<button class="linkish" data-back>Back to companies</button><div class="page-head" style="margin-top:8px"><div><h1>${esc(r.name)}</h1><p class="muted">What JobPilot found, with the source of every fact.</p></div></div>
    <div class="card"><h2>Facts</h2>${arr(r.facts).length ? `<dl class="kv facts">${r.facts.map(f => `<dt>${esc(f.label)}</dt><dd>${/location/i.test(f.label) ? place(f.value) : esc(f.value)}<div class="small muted">Source: ${httpUrl(f.url) ? extLink(f.url, f.source) : esc(f.source)}</div></dd>`).join('')}</dl>` : '<p class="muted">No facts found yet.</p>'}
      ${r.about ? `<div class="section"><h3>About</h3><p class="prewrap">${esc(r.about.text)}</p><p class="small muted">${extLink(r.about.source_url, 'Read the source')}</p>${r.about.warning ? `<div class="warnbox">${esc(r.about.warning)}</div>` : ''}</div>` : ''}</div>
    ${r.ai_analysis ? `<div class="card aibox"><div class="row spread"><h2>AI analysis</h2><span class="pill warn">Opinion, not fact</span></div><p class="prewrap">${esc(r.ai_analysis)}</p><p class="small muted">Written by an AI model from the facts on this page. It can be wrong.</p></div>` : ''}
    <div class="cols cardcols">${Object.keys(h.by_category || {}).length ? `<div class="card"><h2>Hiring by field</h2>${counts(h.by_category)}</div>` : ''}${Object.keys(h.by_location || {}).length ? `<div class="card"><h2>Hiring by location</h2>${counts(h.by_location, place)}</div>` : ''}
      ${arr(r.skills_wanted).length ? `<div class="card"><h2>Skills they ask for</h2>${barRows(r.skills_wanted.slice(0, 10).map(s => [s.skill, s.count]))}</div>` : ''}${list('Interview topics', r.interview_topics)}${list('Questions to ask them', r.questions_to_ask)}${list('Similar companies in your matches', r.similar)}</div>
    <div class="card"><h2>Openings</h2>${openingRows(r.openings)}</div>`;
  $('[data-back]', main).onclick = () => go('companies');
}
