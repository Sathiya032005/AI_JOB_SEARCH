/* ---------------- get ready for one job ---------------- */
PAGES.ready = async main => {
  const id = +state.appId?.match_id; if (!id) return go('jobs');
  const p = await api(`/me/jobs/${id}/ready`);
  if (!main.isConnected) return;
  const j = p.job, ref = { match_id: id, title: j.title, company: j.company }, by = Object.fromEntries(p.steps.map(s => [s.key, s])), here = ['ready', { match_id: id }];
  const box = (k, n, body) => { const s = by[k]; return `<li class="card pstep ${s.done ? 'full' : ''} ${p.next === k ? 'now' : ''}"><div class="row spread wrap"><h2><span class="num" aria-hidden="true">${s.done ? icon('check', 's') : n}</span> ${esc(s.title)}</h2><span class="small muted">${s.percent == null ? 'Not counted' : `${clamp(s.percent)}% done, counts for ${+s.weight}%`}</span></div><p class="muted">${esc(s.status)}</p>${body}</li>`; };
  const skill = s => `<li class="row wrap"><span class="grow"><b>${esc(s.skill)}</b><span class="small muted">${esc(s.learn)}</span><span class="small muted">To prove it: ${esc(s.project)}</span></span>${s.link ? extLink(s.link, 'Learn', 'btn') : ''}${s.stage?.check ? `<button data-check="${esc(s.stage.id)}">Check yourself</button>` : ''}${topicStatus(s.id, s.status, s.skill)}</li>`;
  const r = by.resume, l = by.learn;
  main.innerHTML = `<button class="linkish" data-nav="jobs">Back to jobs</button><div class="page-head" style="margin-top:8px"><div><h1>Get ready: ${esc(j.title)}</h1><p class="muted">${esc(j.company)}, ${clamp(j.score)}% match</p></div></div>
    <div class="card row wrap" style="gap:18px">${gauge(p.ready, 'prepared', 'lg')}<div class="grow wide"><h2>${p.ready >= 100 ? 'You are prepared' : 'How prepared you are'}</h2><p class="small muted" style="margin:4px 0 0">${esc(p.note)}</p></div>
      ${extLink(j.url, 'Apply on site', 'btn' + (r.done ? ' primary' : ''))}</div>
    ${r.done || p.stage === 'applied' ? '' : '<p class="small muted">Your tailored resume comes first, because you need it to apply. You can do the rest while you wait for an answer.</p>'}
    <ol class="psteps">
      ${box('resume', 1, `<div class="row wrap">${r.document_id ? `<button class="${p.next === 'resume' ? 'primary' : ''}" data-doc="${+r.document_id}">${r.done ? 'Open the resume' : 'Review the draft'}</button>` : '<button class="primary" data-make>Tailor my resume</button>'}</div>`)}
      ${box('interview', 2, `<div class="row wrap"><button class="${p.next === 'interview' ? 'primary' : ''}" data-iv>Start a practice interview</button></div>`)}
      ${box('aptitude', 3, `<div class="row wrap"><button class="${p.next === 'aptitude' ? 'primary' : ''}" data-apt>Start a 10-minute round</button></div>`)}
      ${box('learn', 4, `${arr(l.skills).length ? `<ul class="rows">${l.skills.map(skill).join('')}</ul>` : ''}${l.more ? `<p class="small muted">${plural(+l.more, 'more skill')} in the advert. Start with these.</p>` : ''}${l.roadmap ? `<div class="row wrap"><button data-road="${esc(l.roadmap.id)}">Open the ${esc(l.roadmap.title)} roadmap</button></div>` : ''}`)}
    </ol>`;
  const on = (s, fn) => main.querySelectorAll(s).forEach(b => b.onclick = () => fn(b));
  on('[data-doc]', b => go('documents', { id: +b.dataset.doc })); on('[data-make]', () => go('documents', { create: { kind: 'resume', ...ref } }));
  on('[data-iv]', () => go('interview', ref)); on('[data-road]', b => go('roadmaps', { id: b.dataset.road }));
  on('[data-apt]', b => busy(b, () => startRound({ kind: 'aptitude', section: 'mixed', count: 10, difficulty: 2 }, here)));
  on('[data-check]', b => startCheck(b, b.dataset.check, here));
  bindTopics(main, async () => { if (main.isConnected) { const y = scrollY; await PAGES.ready(main); scrollTo(0, y); } });
};
