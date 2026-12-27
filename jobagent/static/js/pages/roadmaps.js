/* ---------------- roadmaps ---------------- */
const progressBar = (n, max, label) => `<div class="strength" role="progressbar" aria-label="${esc(label)}" aria-valuemin="0" aria-valuemax="${+max}" aria-valuenow="${+n}"><i style="width:${clamp(n / Math.max(1, max) * 100)}%"></i></div>`;

PAGES.roadmaps = async main => {
  if (state.appId?.id) return roadmapDetail(main, state.appId.id, state.appId.stage);
  const d = await api('/me/roadmaps'), items = arr(d.items);
  if (!main.isConnected) return;
  main.innerHTML = pageHead('Roadmaps', 'What to learn for a role, in order. A topic you finish counts in every roadmap that has it.') +
    `<div class="row wrap toolrow"><input type="search" id="r-q" aria-label="Find a role" placeholder="Find a role, e.g. robotics" value="${esc(state.roadQ || '')}"><span class="small muted" id="r-n" aria-live="polite"></span></div><div id="r-list"></div>`;
  const card = r => `<li><button class="roadcard" data-road="${esc(r.id)}"><b>${esc(r.title)}</b><span class="small muted">${esc(r.summary)}</span>
    <span class="small muted">${plural(+r.stages, 'stage')}, about ${+r.hours} hours</span>${r.done ? progressBar(r.done, r.topics, r.title) + `<span class="small">${+r.done} of ${plural(+r.topics, 'topic')} done</span>` : ''}</button></li>`;
  const sec = (t, l) => l.length ? `<h2 class="sec">${esc(t)}</h2><ul class="roadgrid">${l.map(card).join('')}</ul>` : '';
  const paint = () => {
    const words = (state.roadQ || '').toLowerCase().split(/\s+/).filter(Boolean);
    const hit = items.filter(r => words.every(w => [r.title, r.field, r.summary, ...arr(r.also)].join(' ').toLowerCase().includes(w)));
    /* One finished topic counts in many roadmaps, so only a real start (a fifth) puts another roadmap here. */
    const mine = hit.filter(r => r.suggested || r.done >= r.topics / 5).sort((a, b) => b.suggested - a.suggested || b.done / b.topics - a.done / a.topics).slice(0, 8), rest = hit.filter(r => !mine.includes(r));
    $('#r-n', main).textContent = words.length ? plural(hit.length, 'roadmap') : '';
    $('#r-list', main).innerHTML = hit.length ? sec('For you', mine) + [...new Set(rest.map(r => r.field))].map(f => sec(f, rest.filter(r => r.field === f))).join('')
      : emptyBox('No roadmap for that yet', 'Try a broader word. The Skill gap page builds a learning plan for any role.', '<button data-nav="skills">Open skill gap</button>');
    main.querySelectorAll('[data-road]').forEach(b => b.onclick = () => go('roadmaps', { id: b.dataset.road }));
  };
  $('#r-q', main).oninput = e => { state.roadQ = e.target.value; paint(); };
  paint();
};

const STEPS = [['', 'Not started'], ['learning', 'Learning'], ['done', 'Done']];
const topicStatus = (id, status, name) => `<select data-topic="${esc(id)}" aria-label="Status of ${esc(name)}" class="st-${status || 'none'}">${STEPS.map(([k, t]) => `<option value="${k}" ${k === (status || '') ? 'selected' : ''}>${t}</option>`).join('')}</select>`;
/* Save a topic when its list changes. The old value comes back if the save fails. */
function bindTopics(root, done) {
  root.querySelectorAll('[data-topic]').forEach(s => {
    let was = s.value;
    s.onchange = async () => {
      s.disabled = true;
      try { await api('/me/roadmaps/topic', { method: 'PUT', body: { topic: s.dataset.topic, status: s.value } }); was = s.value; s.className = 'st-' + (s.value || 'none'); await done(s); }
      catch (e) { s.value = was; toast(e.message, true); } finally { s.disabled = false; }
    };
  });
}

async function roadmapDetail(main, id, openStage) {
  let r = await api('/me/roadmaps/' + encodeURIComponent(id));
  if (!main.isConnected) return;
  const first = r.stages.find(s => s.done < s.total)?.id;
  const summary = () => `<div class="grow"><p style="margin:0 0 8px">${r.done ? `<b>${+r.done} of ${plural(+r.topics, 'topic')} done.</b> ` : ''}${r.next ? `Next: ${esc(r.next.topic)}, in ${esc(r.next.stage)}.` : 'You finished every topic. Time to apply.'}</p>${progressBar(r.done, r.topics, 'Roadmap progress')}</div>${r.next ? '' : '<button class="primary" data-nav="jobs">Find jobs</button>'}`;
  const head = s => `<span class="grow"><b>${esc(s.title)}</b><span class="small muted">About ${+s.hours} hours, ${+s.done} of ${plural(+s.total, 'topic')} done</span></span>${s.check?.passed ? '<span class="pill ok">Check passed</span>' : s.done === s.total ? '<span class="pill ok">Done</span>' : ''}`;
  main.innerHTML = `<button class="linkish" data-back>All roadmaps</button><div class="page-head" style="margin-top:8px"><div><h1>${esc(r.title)}</h1><p class="muted">${esc(r.summary)} ${plural(r.stages.length, 'stage')}, about ${+r.hours} hours.</p></div></div>
    <div class="card row wrap" id="r-sum">${summary()}</div>
    <ol class="stages">${r.stages.map(s => `<li class="card flush ${s.done === s.total ? 'full' : ''}" data-stage="${esc(s.id)}"><details ${s.id === (openStage || first) ? 'open' : ''}><summary>${head(s)}</summary>
      <ul class="rows">${s.topics.map(t => `<li class="row wrap"><span class="grow"><b>${esc(t.title)}</b><span class="small muted">${esc(arr(t.points).join(', '))}</span></span>${topicStatus(t.id, t.status, t.title)}</li>`).join('')}</ul>
      <div class="row wrap stagefoot">${extLink(s.link, 'Where to learn it', 'btn')}${s.check ? `<button data-check="${esc(s.id)}">${s.check.best == null ? 'Check yourself: 5 questions' : `Check again (best ${clamp(s.check.best)}%)`}</button>` : ''}</div></details></li>`).join('')}</ol>
    <p class="small muted">${esc(r.note)}</p>`;
  $('[data-back]', main).onclick = () => go('roadmaps');
  bindTopics(main, async () => {
    r = await api('/me/roadmaps/' + encodeURIComponent(id)); if (!main.isConnected) return;
    $('#r-sum', main).innerHTML = summary();
    r.stages.forEach(s => { const li = $(`[data-stage="${s.id}"]`, main); li.classList.toggle('full', s.done === s.total); $('summary', li).innerHTML = head(s); });
  });
  main.querySelectorAll('[data-check]').forEach(b => b.onclick = () => startCheck(b, b.dataset.check, ['roadmaps', { id, stage: b.dataset.check }]));
}
const startCheck = (btn, stage, back) => busy(btn, async () => { const q = await api('/me/roadmaps/check/' + stage, { method: 'POST' }); go('practice', { round: q.id, back }); });
