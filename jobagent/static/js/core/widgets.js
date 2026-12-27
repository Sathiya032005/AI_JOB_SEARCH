/* Small building blocks that the pages share, next to those in helpers.js and shell.js ($, esc, api, toast, busy, modal, gauge, state, go). Every page is `async main => {}` and only touches its own <main>.
   Server text always goes through esc() or textContent, links through httpUrl(). */

/* ---------------- shared helpers ---------------- */
const arr = v => Array.isArray(v) ? v : [];
const httpUrl = u => /^https?:\/\//i.test(String(u ?? '').trim()) ? String(u).trim() : '';
const extLink = (u, text, cls = '') => httpUrl(u) ? `<a class="${cls}" href="${esc(httpUrl(u))}" target="_blank" rel="noopener noreferrer">${esc(text)}${icon('out', 's')}</a>` : '';
const plural = (n, one, many = one + 's') => `${n} ${+n === 1 ? one : many}`;
const nice = s => String(s ?? '').replace(/_/g, ' ').replace(/^./, c => c.toUpperCase());
const lines = v => v.split('\n').map(s => s.trim()).filter(Boolean);
const commas = v => v.split(',').map(s => s.trim()).filter(Boolean);
const clamp = v => Math.max(0, Math.min(100, Math.round(+v || 0)));
const toDate = v => { if (!v) return null; const d = new Date(/^\d{4}-\d\d-\d\d$/.test(v) ? v + 'T00:00' : v); return isNaN(d) ? null : d; };
const fmtDate = v => toDate(v)?.toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' }) || '';
const fmtTime = v => toDate(v)?.toLocaleString(undefined, { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }) || '';
const dayKey = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
const localInput = v => { const d = toDate(v); return d ? dayKey(d) + 'T' + String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0') : ''; };
const skeleton = (n = 1) => '<div class="skel" aria-hidden="true"></div>'.repeat(n);
const chips = (list, cls = '') => arr(list).map(x => `<span class="chip ${cls}">${esc(x)}</span>`).join('');
const bullets = list => `<ul class="plain">${arr(list).map(x => `<li>${esc(x)}</li>`).join('')}</ul>`;
const pageHead = (title, text, actions = '') => `<div class="page-head"><div><h1>${title}</h1><p class="muted">${text}</p></div>${actions ? `<div class="row wrap">${actions}</div>` : ''}</div>`;
const emptyBox = (title, text, action = '') => `<div class="card empty">${EMPTY}<h2>${title}</h2><p>${text}</p>${action}</div>`;
const barRows = (rows, max, draw = esc) => { const m = max || Math.max(1, ...rows.map(r => +r[1] || 0)); return rows.map(([t, n, shown]) =>
  `<div class="miss"><span>${draw(t)}</span><div class="bar" aria-hidden="true"><i class="calm" style="width:${clamp((+n || 0) / m * 100)}%"></i></div><b class="small">${esc(shown ?? n)}</b></div>`).join(''); };

document.addEventListener('click', e => {
  const nav = e.target.closest('[data-nav]');
  if (nav) { e.preventDefault(); nav.closest('.overlay')?.close(); go(nav.dataset.nav); }
});
addEventListener('beforeunload', e => { if (state.dirty) e.preventDefault(); });

/* Load one part of a page. A missing or failing endpoint only affects its own box. */
async function part(el, path, what, draw) {
  el.innerHTML = skeleton();
  try { const d = await api(path); el.innerHTML = ''; await draw(d, el); return d; } catch (e) {
    el.innerHTML = `<div class="card"><h2>${esc(what)}</h2><p class="muted">This part could not be loaded. ${esc(e.message)}</p><button>Try again</button></div>`;
    $('button', el).onclick = () => part(el, path, what, draw);
  }
}
async function downloadFile(path, fallback) {
  const res = await fetch(path, { headers: { Authorization: 'Bearer ' + state.token } });
  if (!res.ok) { const d = await res.json().catch(() => ({})); throw new Error(typeof d.detail === 'string' ? d.detail : 'The download failed (' + res.status + ')'); }
  const name = /filename="?([^";]+)/.exec(res.headers.get('Content-Disposition') || '')?.[1];
  saveBlob(await res.blob(), name || fallback);
}
function askFirst(title, text, action, fn) {
  const ov = modal(`<h2>${esc(title)}</h2><p class="muted">${esc(text)}</p><div class="row wrap end"><button data-close>Cancel</button><button class="primary stop" data-yes>${esc(action)}</button></div>`);
  $('[data-yes]', ov).onclick = e => busy(e.currentTarget, async () => { await fn(); ov.close(); });
}
/* Send a form; errors show inside the form instead of a toast. */
async function sendForm(form, btn, fn) {
  const err = $('.errbox', form), html = btn.innerHTML; err.textContent = ''; btn.disabled = true; btn.innerHTML = '<span class="spinner"></span> ' + html;
  try { await fn(); } catch (e) { err.textContent = e.message; } finally { btn.disabled = false; btn.innerHTML = html; }
}
async function jobChoices() {
  const rank = { saved: 0, applied: 1, new: 2 };
  return arr(await api('/me/jobs?limit=500')).filter(j => j.status in rank).sort((a, b) => rank[a.status] - rank[b.status] || b.score - a.score).slice(0, 200);
}
const jobOptions = (jobs, picked, none) => `<option value="">${none}</option>` + jobs.map(j =>
  `<option value="${+j.id}" ${j.id === picked ? 'selected' : ''}>${esc(j.title)} at ${esc(j.company)}${j.status === 'saved' ? ' (saved)' : ''}</option>`).join('');
