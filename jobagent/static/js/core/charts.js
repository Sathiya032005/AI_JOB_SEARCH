/* ---------------- charts ---------------- */
/* Line of 0-100 scores over time. */
function scoreChart(points, title) {
  const W = 330, H = 170, L = 28, R = 14, T = 16, B = 26, x = i => L + (points.length < 2 ? .5 : i / (points.length - 1)) * (W - L - R), y = v => T + (1 - clamp(v) / 100) * (H - T - B);
  const every = Math.ceil(points.length / 5), day = p => toDate(p.date)?.toLocaleDateString(undefined, { day: 'numeric', month: 'short' }) || '';
  return `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(title)}: ${points.map(p => clamp(p.score)).join(', ')}">
    ${[0, 50, 100].map(v => `<line class="grid" x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}"/><text x="${L - 6}" y="${y(v) + 3}" text-anchor="end">${v}</text>`).join('')}
    <polyline class="line" points="${points.map((p, i) => x(i) + ',' + y(p.score)).join(' ')}"/>
    ${points.map((p, i) => `<circle class="pt" cx="${x(i)}" cy="${y(p.score)}" r="4"><title>${clamp(p.score)}, ${esc(day(p))}</title></circle>${i === points.length - 1 ? `<text class="val" x="${x(i)}" y="${y(p.score) - 9}" text-anchor="${points.length > 1 ? 'end' : 'middle'}">${clamp(p.score)}</text>` : ''}
      ${i % every === 0 ? `<text x="${x(i)}" y="${H - 7}" text-anchor="${i && i === points.length - 1 ? 'end' : 'middle'}">${esc(day(p))}</text>` : ''}`).join('')}</svg>`;
}
