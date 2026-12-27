const $ = (s, r = document) => r.querySelector(s);
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const state = { token: localStorage.getItem('token'), email: localStorage.getItem('email'), page: 'jobs', appId: null, unread: 0, otpOpen: false };

async function api(path, opts = {}) {
  const headers = opts.body instanceof FormData ? {} : { 'Content-Type': 'application/json' };
  const used = state.token;
  if (used) headers['Authorization'] = 'Bearer ' + used;
  const res = await fetch(path, { ...opts, headers: { ...headers, ...(opts.headers || {}) },
    body: opts.body && !(opts.body instanceof FormData) ? JSON.stringify(opts.body) : opts.body });
  const data = await res.json().catch(() => ({}));
  if (res.status === 401 && used) { if (used === state.token) signOut(); throw new Error('Your session ended. Please sign in again.'); }
  if (res.status === 429) {
    const s = parseInt(res.headers.get('Retry-After'), 10);
    if (!(s > 0) && typeof data.detail === 'string') throw new Error(data.detail);
    const wait = s > 0 ? (s >= 120 ? 'about ' + Math.ceil(s / 60) + ' minutes' : s + ' seconds') : 'a few minutes';
    throw new Error('Too many attempts. Please wait ' + wait + ' and try again.');
  }
  if (!res.ok) {
    let msg = data.detail ?? (res.statusText || (res.status === 400 ? 'The server refused this address. Add it to DJANGO_ALLOWED_HOSTS in .env.' : 'Request failed (' + res.status + ')'));
    if (typeof msg !== 'string') msg = Array.isArray(msg) ? msg.map(d => d.msg).join('; ') : JSON.stringify(msg);
    try { const o = JSON.parse(msg); if (o && typeof o === 'object') msg = Object.values(o).join('; '); } catch {}
    throw new Error(msg);
  }
  return data;
}

function toast(msg, bad = false) {
  const t = document.createElement('div');
  t.className = 'toast' + (bad ? ' bad' : '');
  t.textContent = msg;
  $('#toasts').append(t);
  while ($('#toasts').children.length > 3) $('#toasts').firstChild.remove();
  setTimeout(() => t.remove(), bad ? 7000 : 4000);
}

function saveBlob(blob, name) {
  if (/; wv\)/.test(navigator.userAgent)) throw new Error("The phone app can't save files. Open JobPilot in your phone's browser to download this.");
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name;
  document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

async function busy(btn, fn) {
  const html = btn.innerHTML; btn.disabled = true; btn.innerHTML = '<span class="spinner"></span> ' + html;
  try { return await fn(); } catch (e) { toast(e.message, true); } finally { btn.disabled = false; btn.innerHTML = html; }
}

const STATUS = {
  queued: ['Queued', ''], auth_required: ['Sign-in needed', 'warn'], awaiting_otp: ['Waiting for code', 'warn'],
  filling: ['Filling', 'info'], awaiting_answers: ['Needs your answers', 'warn'], awaiting_review: ['Ready to review', 'info'],
  draft: ['Draft', ''], approved: ['Approved', 'info'], submitting: ['Submitting…', 'info'], submitted: ['Applied', 'ok'],
  assisted: ['Finish on site', 'warn'], needs_attention: ['Needs attention', 'bad'], failed: ['Failed', 'bad'], cancelled: ['Cancelled', ''],
  manual: ['Tracked by you', ''],
  saved: ['Saved', ''], shortlisted: ['Shortlisted', ''], resume_ready: ['Resume ready', 'info'], in_progress: ['In progress', 'info'],
  applied: ['Applied', 'ok'], assessment: ['Assessment', 'info'], interview_scheduled: ['Interview scheduled', 'info'],
  interview_completed: ['Interview completed', 'info'], offer: ['Offer received', 'ok'], rejected: ['Rejected', 'bad'], withdrawn: ['Withdrawn', ''], archived: ['Archived', ''],
};
const statusText = s => STATUS[s]?.[0] || String(s ?? '').replace(/_/g, ' ').replace(/^./, c => c.toUpperCase());
const pill = s => `<span class="pill ${STATUS[s]?.[1] || ''}">${esc(statusText(s))}</span>`;
// Some sources list a hundred countries as one location. "City, State, Country, Pin" is still one place, so comma lists are only cut from five parts.
const shortPlace = v => {
  const s = String(v ?? '').trim(), multi = /[;|]/.test(s), p = s.split(multi ? /[;|]/ : ',').map(x => x.trim()).filter(Boolean);
  return p.length > (multi ? 2 : 4) ? `${p.slice(0, 2).join(multi ? '; ' : ', ')} and ${p.length - 2} more` : s;
};
const place = v => { const t = shortPlace(v); return t === String(v ?? '').trim() ? esc(t) : `<span title="${esc(v)}">${esc(t)}</span>`; };
