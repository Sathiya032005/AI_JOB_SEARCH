/* ---------------- insights dashboard ---------------- */
async function pageStats(main) {
  const s = state.stats = await api('/me/stats');
  const pct = v => v == null ? 'None yet' : Math.round(v * 100) + '%';
  const f = s.funnel, m = s.matches, weeks = s.per_week || [];
  const empty = !f.found && !s.applications.total;
  const fun = [['Jobs found', f.found], ['Marked applied', f.applied_marked], ['Started in app', f.queued], ['Submitted', f.submitted], ['Heard back', f.responded]];
  const max = Math.max(1, ...fun.map(x => x[1]));
  // weekly bar chart: only numbers and ISO dates go into the SVG
  const W = 460, H = 190, L = 28, B = 26, T = 18, wmax = Math.max(1, ...weeks.map(w => w.applications));
  const bw = weeks.length ? (W - L) / weeks.length : 0, ph = H - B - T;
  const ticks = [0, Math.ceil(wmax / 2), wmax].filter((v, i, a) => a.indexOf(v) === i);
  const chart = `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Applications submitted per week, last ${weeks.length} weeks: ${weeks.map(w => w.applications).join(', ')}">
    ${ticks.map(t => { const y = T + ph - t / wmax * ph; return `<line class="grid" x1="${L}" x2="${W}" y1="${y}" y2="${y}"/><text x="${L - 6}" y="${y + 3}" text-anchor="end">${t}</text>`; }).join('')}
    ${weeks.map((w, i) => { const h = w.applications / wmax * ph, x = L + i * bw + bw * .18, y = T + ph - h, last = i === weeks.length - 1, d = new Date(w.week_start + 'T00:00');
      return `<rect class="bar${last ? ' now' : ''}" x="${x}" y="${y}" width="${bw * .64}" height="${Math.max(h, w.applications ? 2 : 0)}" rx="4"><title>${w.applications} application${w.applications === 1 ? '' : 's'}, week of ${esc(w.week_start)}</title></rect>
        ${w.applications ? `<text class="val" x="${x + bw * .32}" y="${y - 4}" text-anchor="middle">${w.applications}</text>` : ''}
        ${i % Math.ceil(weeks.length / 6) === 0 || last ? `<text x="${x + bw * .32}" y="${H - 8}" text-anchor="middle">${isNaN(d) ? '' : d.toLocaleDateString(undefined, { month: 'short', day: 'numeric' })}</text>` : ''}`; }).join('')}
  </svg>`;
  const miss = s.top_missing_skills || [], mmax = Math.max(1, ...miss.map(x => x.count));
  main.innerHTML = `
    <div class="page-head"><div><h1>Dashboard</h1><p class="muted">How your job search is going.</p></div><button id="rf2">Refresh</button></div>
    ${empty ? `<div class="card empty">${EMPTY}<h2>Nothing to show yet</h2><p>Search for jobs and mark the ones you apply to. Your numbers will show up here.</p><button class="primary" data-go-jobs>Find jobs</button></div>` : `
    <div class="kpis">
      <div class="kpi"><b data-n="${f.submitted}">${f.submitted}</b><span class="muted">Applications sent</span></div>
      <div class="kpi"><b>${pct(s.response_rate)}</b><span class="muted">Heard back</span></div>
      <div class="kpi"><b>${pct(s.completion_rate)}</b><span class="muted">Finished once started</span></div>
      <div class="kpi"><b data-n="${m.total}">${m.total}</b><span class="muted">Jobs matched</span></div>
      <div class="kpi"><b>${m.avg_score == null ? 'None yet' : Math.round(m.avg_score) + '%'}</b><span class="muted">Average match</span></div>
      <div class="kpi"><b data-n="${m.strong}">${m.strong}</b><span class="muted">Strong matches (70%+)</span></div>
    </div>
    <div class="dgrid">
      <div class="card"><h2>From job to reply</h2><div class="funnel">${fun.map(([t, n]) => `<div class="fr"><span class="small">${t}</span><div class="bar" role="img" aria-label="${t}: ${n}"><i style="width:${Math.round(n / max * 100)}%"></i></div><b>${n}</b></div>`).join('')}</div></div>
      <div class="card"><h2>Applications per week</h2>${chart}</div>
    </div>
    <div class="card" style="margin-top:16px"><h2>Skills your matches ask for that you don't list</h2>
      ${miss.length ? `<p class="muted small">Learn the ones you are missing most often, or add them to your profile if you already know them.</p>
        <div style="margin-top:8px">${miss.map(x => `<div class="miss"><span>${esc(x.skill)}</span><div class="bar" aria-hidden="true"><i style="width:${Math.round(x.count / mmax * 100)}%"></i></div><b class="small">${x.count}</b></div>`).join('')}</div>`
        : '<p class="muted">No gaps found. Your profile covers what your matches ask for.</p>'}
    </div>`}`;
  
  $('#rf2').onclick = () => render();
  const gj = $('[data-go-jobs]'); if (gj) gj.onclick = () => go('jobs');
}
