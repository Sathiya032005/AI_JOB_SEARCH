/* ---------------- dashboard: briefing, weekly report, match charts ---------------- */
const baseStats = PAGES.stats, baseSettings = PAGES.settings;
function columnChart(rows, title) {
  const W = 300, H = 150, L = 24, T = 16, B = 24, max = Math.max(1, ...rows.map(r => r[1])), bw = (W - L) / rows.length, every = Math.ceil(rows.length / 5);
  return `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(title)}: ${rows.map(r => r[0] + ' ' + r[1]).map(esc).join(', ')}">${[0, max].map(v => { const y = T + (1 - v / max) * (H - T - B); return `<line class="grid" x1="${L}" x2="${W}" y1="${y}" y2="${y}"/><text x="${L - 6}" y="${y + 3}" text-anchor="end">${v}</text>`; }).join('')}
    ${rows.map(([t, n], i) => { const h = n / max * (H - T - B), x = L + i * bw + bw * .15; return `<rect class="bar" x="${x}" y="${H - B - h}" width="${Math.min(bw * .7, 40)}" height="${h}" rx="3"><title>${esc(t)}: ${n}</title></rect>${i % every === 0 ? `<text x="${x + Math.min(bw * .7, 40) / 2}" y="${H - 7}" text-anchor="middle">${esc(t)}</text>` : ''}`; }).join('')}</svg>`;
}
PAGES.stats = async main => {
  await baseStats(main);
  if (!main.isConnected) return;
  const top = document.createElement('div'), week = document.createElement('div'), more = document.createElement('div');
  $('.page-head', main).after(top, week); main.append(more);
  part(top, '/me/briefing', "Today's briefing", (b, el) => {
    const list = (t, l, draw, page, open) => arr(l).length ? `<div><h3>${t}</h3><ul class="plain">${l.slice(0, 5).map(x => `<li>${draw(x)}</li>`).join('')}</ul>${page ? `<button data-nav="${page}">${open}</button>` : ''}</div>` : '';
    const at = x => `${esc(x.title)} at ${esc(x.company)}`;
    const body = list('Best matches', b.best, x => `${at(x)} <span class="pill info">${clamp(x.score)}%</span>`, 'jobs', 'See matches') + list('Interviews', b.interviews, x => `${at(x)}<div class="small muted">${esc(fmtTime(x.at))}</div>`, 'interview', 'Practise') +
      list('Follow up', b.follow_ups, x => `${at(x)}<div class="small muted">Due ${esc(fmtDate(x.due))}</div>`, 'tracker', 'Open tracker') + list('Companies you follow', b.companies, x => `${esc(x.name)}: ${+x.new || 0} new`, 'companies', 'See companies') + list('Worth learning', b.learn, x => esc(x), 'skills', 'Open skill gap');
    el.innerHTML = `<section class="card brief"><div class="row spread wrap"><h2>Today's briefing</h2><span class="small muted">${esc(fmtDate(b.date))}</span></div><p>${+b.new_jobs ? plural(+b.new_jobs, 'new job') + ' since yesterday.' : 'No new jobs since yesterday.'}</p>${body ? `<div class="cols">${body}</div>` : '<p class="muted">Nothing needs you today.</p>'}</section>`;
  });
  part(week, '/me/reports/weekly', 'Weekly report', (w, el) => {
    const n = [['Found', w.discovered], ['Good matches', w.relevant], ['Saved', w.saved], ['Applied', w.applied], ['Interviews', w.interviews], ['Offers', w.offers], ['Rejections', w.rejections], ['Waiting', w.pending]];
    el.innerHTML = `<section class="card"><div class="row spread wrap"><h2>This week</h2><span class="small muted">${esc(fmtDate(w.from))} to ${esc(fmtDate(w.to))}</span></div><dl class="nums">${n.map(([t, v]) => `<div><dd>${+v || 0}</dd><dt>${t}</dt></div>`).join('')}</dl>
      <div class="cols">${arr(w.next_steps).length ? `<div><h3>Next steps</h3>${bullets(w.next_steps)}</div>` : ''}${arr(w.best_categories).length ? `<div><h3>Where your matches are</h3>${barRows(w.best_categories.slice(0, 5).map(c => [c.name, c.count]))}</div>` : ''}${arr(w.missing_skills).length ? `<div><h3>Skills to work on</h3><div class="chipset">${chips(w.missing_skills, 'bad')}</div></div>` : ''}</div></section>`;
  });
  const c = state.stats?.charts; if (!c || !arr(c.found_by_date).length) return;
  const card = (t, inner) => inner ? `<div class="card"><h2>${t}</h2>${inner}</div>` : '', counts = l => arr(l).length ? barRows(l.map(x => [nice(x.name), x.count])) : '';
  more.innerHTML = `<h2 class="sec">Your matches</h2><div class="cols cardcols">${card('Found per day', columnChart(c.found_by_date.map(x => [toDate(x.date)?.toLocaleDateString(undefined, { day: 'numeric', month: 'short' }) || '', +x.count || 0]), 'Jobs found per day'))}${card('Skills asked for', counts(c.skills))}${card('Locations', counts(c.locations))}${card('Level', counts(c.levels))}${card('Sources', counts(c.sources))}
    ${card('Yearly pay shown', arr(c.salaries).map(s => `<p><b>${cash(s.low, s.currency)} to ${cash(s.high, s.currency)}</b><br><span class="small muted">Middle value ${cash(s.median, s.currency)}, from ${plural(+s.count, 'job')}</span></p>`).join(''))}</div>`;
};
function cash(n, cur) {
  try { return esc(new Intl.NumberFormat(cur === 'INR' ? 'en-IN' : undefined, { style: 'currency', currency: cur || 'INR', maximumFractionDigits: 0 }).format(+n)); } catch { return esc(`${Math.round(+n)} ${cur || ''}`); }
}
