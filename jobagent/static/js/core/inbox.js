/* ---------------- notification bell ---------------- */
// Page names used by the server that differ from the ones here.
const PAGE_ALIAS = { dashboard: 'stats', applications: 'dashboard', interviews: 'interview', skill_gap: 'skills', 'skill-gap': 'skills', account: 'settings' };
const inbox = { unread: 0, at: 0, timer: null };
function paintUnread() {
  document.querySelectorAll('[data-unread]').forEach(el => { el.textContent = inbox.unread > 99 ? '99+' : inbox.unread; el.hidden = !inbox.unread;
    el.closest('button').setAttribute('aria-label', inbox.unread ? plural(inbox.unread, 'unread notification') : 'Notifications'); });
}
async function pollInbox() {
  clearTimeout(inbox.timer);
  if (document.hidden) return;  // visibilitychange starts it again
  if (state.token) try { inbox.at = Date.now(); inbox.unread = +(await api('/me/inbox')).unread || 0; paintUnread(); } catch {}
  clearTimeout(inbox.timer); inbox.timer = setTimeout(pollInbox, 60000);
}
document.addEventListener('visibilitychange', () => {
  clearTimeout(inbox.timer);
  if (!document.hidden) inbox.timer = setTimeout(pollInbox, Math.max(0, 60000 - (Date.now() - inbox.at)));
});
setTimeout(pollInbox, 1200);

window.inboxPanel = async () => {
  const ov = modal(`<div class="row spread"><h2>Notifications</h2><button data-close>Close</button></div><div id="ib" aria-live="polite">${skeleton()}</div>`, 'wide');
  const box = $('#ib', ov);
  try {
    const d = await api('/me/inbox'), items = arr(d.items);
    box.innerHTML = items.map(n => { const page = PAGE_ALIAS[n.page] || n.page, open = Object.hasOwn(PAGES, page) && page !== 'application';
      return `<article class="note ${n.read ? '' : 'unread'}"><div class="row spread top"><h3>${n.read ? '' : '<span class="dot" role="img" aria-label="New"></span>'}${esc(n.title)}</h3><span class="small muted nowrap">${esc(fmtTime(n.created_at))}</span></div>
        ${n.body ? `<p class="prewrap">${esc(n.body)}</p>` : ''}${open ? `<button data-nav="${esc(page)}">Open</button>` : ''}</article>`; }).join('')
      || '<p class="muted">Nothing here yet. Turn on Automation in Settings to get new matches and reminders.</p>';
    if (d.unread) { await api('/me/inbox/read', { method: 'POST', body: {} }); inbox.unread = 0; paintUnread(); }
  } catch (e) { box.innerHTML = `<div class="errbox" role="alert">${esc(e.message)}</div>`; }
};
