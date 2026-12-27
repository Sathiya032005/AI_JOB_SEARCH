/* ---------------- skill gap ---------------- */
PAGES.skills = async main => {
  const target = state.gapTarget || '';
  const g = await api('/me/skill-gap' + (target ? '?target=' + encodeURIComponent(target) : ''));
  const rows = l => arr(l).map(x => [x.skill, x.demand]), max = Math.max(1, ...[...rows(g.have), ...rows(g.missing_required), ...rows(g.missing_optional)].map(r => +r[1] || 0));
  const box = (t, l, none) => `<div class="card"><h2>${t}</h2>${arr(l).length ? barRows(rows(l), max) : `<p class="muted">${none}</p>`}</div>`;
  const any = arr(g.have).length || arr(g.missing_required).length || arr(g.missing_optional).length;
  main.innerHTML = pageHead('Skill gap', 'What your target role asks for, next to what you have.') +
    `<form class="card row wrap" id="g-form"><label class="grow f0"><span>Target role</span><input name="target" maxlength="100" value="${esc(g.target)}" placeholder="e.g. Data Analyst"></label><button class="primary">Compare</button></form>` +
    (!any ? emptyBox('Not enough to compare yet', 'Enter a target role, or search for jobs so JobPilot can count what they ask for.', '<button class="primary" data-nav="jobs">Find jobs</button>') : `
    <p class="small muted">Based on ${esc(g.based_on)}. Bars show how often each skill is asked for.</p>
    <div class="cols cardcols">${box('Main skills to learn', g.missing_required, 'None. Your profile covers the main skills.')}${box('Nice to have', g.missing_optional, 'Nothing extra is asked for.')}${box('Skills you have', g.have, 'None of the skills asked for are in your profile yet.')}</div>
    ${arr(g.transferable).length ? `<div class="card"><h2>What carries over</h2><ul class="plain">${g.transferable.map(t => `<li>Your <b>${esc(t.have)}</b> helps with <b>${esc(t.helps_with)}</b></li>`).join('')}</ul></div>` : ''}
    ${arr(g.roadmap).length ? `<div class="card"><h2>Learning plan</h2><ol class="road">${g.roadmap.map(r => `<li><h3>${esc(r.skill)}</h3><p class="small muted">${esc(r.why)}</p><p><b>Learn:</b> ${esc(r.learn)}</p><p><b>Build:</b> ${esc(r.project)}</p></li>`).join('')}</ol></div>` : ''}
    ${g.note ? `<p class="small muted">${esc(g.note)}</p>` : ''}`);
  $('#g-form', main).onsubmit = e => { e.preventDefault(); state.gapTarget = e.target.target.value.trim(); render(); };
};
