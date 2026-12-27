/* ---------------- shell ---------------- */
// Each page gets its own <main>, so a slow answer can't overwrite the page opened after it. The files in js/pages add more pages.
const PAGES = { stats: pageStats, settings: pageSettings, dashboard: pageDashboard, application: pageApplication, profile: pageProfile, answers: pageAnswers, accounts: pageAccounts };
const NAV = [
  ['Find', [['jobs', 'Find jobs'], ['companies', 'Companies']]],
  ['Apply', [['tracker', 'Tracker'], ['dashboard', 'Applications'], ['documents', 'Documents']]],
  ['Prepare', [['assistant', 'Assistant'], ['interview', 'Interview'], ['practice', 'Practice'], ['roadmaps', 'Roadmaps'], ['skills', 'Skill gap'], ['knowledge', 'Knowledge']]],
  ['Me', [['stats', 'Dashboard'], ['profile', 'Profile'], ['answers', 'Saved answers'], ['accounts', 'Job sites'], ['settings', 'Settings']]],
];
const TABS = ['jobs', 'tracker', 'documents', 'assistant'];  // phone bottom bar; the rest is under More
const ICON = {
  jobs: 'M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM16 16l4 4', companies: 'M4 20V6l8-3v17M12 9h8v11M3 20h18M7 9h2M7 13h2M15 13h2',
  tracker: 'M4 5h4v14H4zM10 5h4v9h-4zM16 5h4v6h-4z', dashboard: 'M5 4h14v16H5zM9 9h6M9 13h6', documents: 'M6 3h8l4 4v14H6zM14 3v5h4M9 13h6M9 17h6',
  assistant: 'M4 5h16v11H10l-5 4v-4H4zM8 10h8', interview: 'M12 3a3 3 0 0 0-3 3v5a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3zM6 11a6 6 0 0 0 12 0M12 17v4',
  practice: 'M12 6a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM12 9v4l3 2M10 3h4', roadmaps: 'M6 20a2 2 0 1 0 0-4 2 2 0 0 0 0 4zM18 8a2 2 0 1 0 0-4 2 2 0 0 0 0 4zM8 18h7a3 3 0 0 0 0-6H9a3 3 0 0 1 0-6h7',
  skills: 'M4 19h16M6 19v-5M11 19V9M16 19V5', knowledge: 'M4 5c3-1 6-1 8 1 2-2 5-2 8-1v13c-3-1-6-1-8 1-2-2-5-2-8-1zM12 6v13',
  stats: 'M4 13a8 8 0 0 1 16 0M12 13l4-4M4 17h16', profile: 'M12 4a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM4 20c1-4 4-6 8-6s7 2 8 6', answers: 'M5 4h14v12H9l-4 4zM9 10l2 2 4-4',
  accounts: 'M10 14a4 4 0 0 0 6 0l3-3a4 4 0 0 0-6-6l-1 1M14 10a4 4 0 0 0-6 0l-3 3a4 4 0 0 0 6 6l1-1', settings: 'M4 7h9M17 7h3M4 17h3M11 17h9M15 5v4M9 15v4',
  out: 'M9 6h9v9M18 6 7 17', check: 'm5 12.5 4.5 4.5L19 7.5', cross: 'M6 6l12 12M18 6 6 18', down: 'm6 9 6 6 6-6', left: 'm15 6-6 6 6 6', right: 'm9 6 6 6-6 6', plus: 'M12 5v14M5 12h14',
  star: 'm12 4 2.5 5.2 5.7.8-4.1 4 1 5.7-5.1-2.7-5.1 2.7 1-5.7-4.1-4 5.7-.8z', lock: 'M6 11h12v9H6zM8.5 11V8a3.5 3.5 0 0 1 7 0v3',
  sun: 'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM12 2v2.5M12 19.5V22M2 12h2.5M19.5 12H22M5 5l1.7 1.7M17.3 17.3 19 19M5 19l1.7-1.7M17.3 6.7 19 5', moon: 'M19.5 14.5A8 8 0 0 1 9.5 4.5a8 8 0 1 0 10 10z', exit: 'M14 4H5v16h9M10 12h10M16.5 8.5 20 12l-3.5 3.5',
  more: 'M5 12h.01M12 12h.01M19 12h.01', bell: 'M6 16V11a6 6 0 0 1 12 0v5l2 2H4zM10 21h4',
};
const icon = (k, cls = '') => `<svg class="ic ${cls}" viewBox="0 0 24 24" aria-hidden="true"><path d="${ICON[k] || ''}"/></svg>`;
const isDark = () => document.documentElement.dataset.theme === 'dark', themeName = () => isDark() ? 'Light mode' : 'Dark mode', themeIcon = () => icon(isDark() ? 'sun' : 'moon');

/* Every page has its own address (#/jobs, #/documents/12, #/interview?session=4), so Back, reload, bookmarks and "open in new tab" work.
   Arguments that are more than an id travel in history.state. A one-time request, such as creating a document, is never kept. */
const SHORT = ['id', 'round', 'session', 'report', 'match_id', 'application_id', 'stage'];
function address(page, arg) {
  if (page === 'application') return `#/application/${+arg}`;
  const a = arg && typeof arg === 'object' ? arg : {}, q = new URLSearchParams(SHORT.filter(k => k !== 'id' && a[k] != null && typeof a[k] !== 'object').map(k => [k, a[k]]));
  return '#/' + page + (a.id != null ? '/' + encodeURIComponent(a.id) : '') + (String(q) ? '?' + q : '');
}
function readAddress() {
  const m = /^#\/([a-z]+)(?:\/([^?]+))?(?:\?(.*))?$/.exec(location.hash); if (!m || !Object.hasOwn(PAGES, m[1])) return null;
  const val = v => /^\d{1,15}$/.test(v) ? +v : v;
  let id = null; try { id = m[2] ? val(decodeURIComponent(m[2])) : null; } catch {}
  if (m[1] === 'application') return id ? { page: m[1], arg: id } : null;
  const arg = Object.fromEntries([...new URLSearchParams(m[3] || '')].filter(([k]) => SHORT.includes(k)).map(([k, v]) => [k, val(v)])); if (id != null) arg.id = id;
  return { page: m[1], arg: Object.keys(arg).length ? arg : null };
}
const mayLeave = () => !state.dirty || confirm('You have changes that are not saved. Leave this page?');
function go(page, appId = null) {
  if (!mayLeave()) return;
  const to = address(page, appId), keep = appId?.create ? null : appId;
  if (to === location.hash) history.replaceState({ arg: keep }, '', to);
  else { history.replaceState({ ...history.state, y: scrollY }, ''); history.pushState({ arg: keep }, '', to); }
  state.dirty = false; state.page = page; state.appId = appId; state.quiet = false; render(); scrollTo(0, 0);
}
function fromAddress() {
  const at = readAddress(); state.page = at?.page || 'jobs'; state.appId = history.state?.arg ?? at?.arg ?? null;
}
history.scrollRestoration = 'manual';
addEventListener('popstate', () => {
  if (!state.token) return;
  if (!mayLeave()) return history.pushState({ arg: state.appId }, '', address(state.page, state.appId));
  document.querySelectorAll('.overlay').forEach(o => o.close?.());
  state.dirty = false; state.quiet = false; fromAddress(); render(history.state?.y || 0);
});
const chosenTheme = () => localStorage.getItem('look') === 'dark' ? 'dark' : 'light';  // blue and white, unless dark is chosen with the button
function showTheme(d) {
  document.documentElement.dataset.theme = d; $('meta[name=theme-color]').content = d === 'dark' ? '#0b4aa6' : '#0a66d6';
}
function toggleTheme() {
  const d = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
  localStorage.setItem('look', d); showTheme(d);
  document.querySelectorAll('.theme').forEach(b => { const small = b.classList.contains('iconbtn'); b.innerHTML = themeIcon() + (small ? '' : themeName()); if (small) b.title = b.ariaLabel = themeName(); });
}
function navLinks() {
  const here = state.page === 'application' ? 'dashboard' : state.page;
  return NAV.map(([group, items]) => [group, items.filter(([k]) => PAGES[k])]).filter(g => g[1].length).map(([group, items]) =>
    `<div class="navgroup" role="group" aria-label="${group}"><span aria-hidden="true">${group}</span>${items.map(([k, t]) => `<a href="#/${k}" data-go="${k}" ${here === k ? 'aria-current="page" class="active"' : ''}>${icon(k)}${t}</a>`).join('')}</div>`).join('');
}
function bindNav(root, before = () => {}) {
  root.querySelectorAll('[data-go]').forEach(a => a.onclick = e => { if (e.ctrlKey || e.metaKey || e.shiftKey) return; e.preventDefault(); before(); go(a.dataset.go); });
  root.querySelectorAll('[data-logout]').forEach(a => a.onclick = e => { e.preventDefault(); before(); leave(); });
  root.querySelectorAll('.theme').forEach(b => b.onclick = toggleTheme);
}
function moreSheet() {
  const ov = modal(`<div class="row spread"><h2>All pages</h2><button data-close>Close</button></div><nav class="sheetnav" aria-label="All pages">${navLinks()}</nav>
    <div class="row wrap section"><button class="theme">${themeIcon()}${themeName()}</button><button data-logout>${icon('exit')}Sign out</button></div><p class="small muted">${esc(state.email)}</p>`, 'sheet');
  bindNav(ov, () => ov.close());
}

function render(y = null) {
  if (!state.token) return renderLogin();
  showTheme(chosenTheme());
  if (!PAGES[state.page]) state.page = 'jobs';
  const names = Object.fromEntries(NAV.flatMap(g => g[1])), here = state.page === 'application' ? 'dashboard' : state.page;
  const bell = `<button class="bell iconbtn" data-bell aria-label="Notifications">${icon('bell')}<span class="count" data-unread hidden></span></button>`;
  const tabs = TABS.filter(k => PAGES[k]);
  document.title = (names[here] || 'JobPilot') + ' - JobPilot';
  $('#app').innerHTML = `
  <a class="skip-link" href="#main">Skip to content</a>
  <div class="shell ${state.quiet ? 'quiet' : ''}">
    <header class="topbar">${BRAND}${bell}</header>
    <nav class="side" aria-label="Main">
      <div class="row spread brandrow">${BRAND}${bell}</div>
      <div class="navscroll">${navLinks()}</div>
      <div class="foot"><span class="em" title="${esc(state.email)}">${esc(state.email)}</span><button class="theme iconbtn" title="${themeName()}" aria-label="${themeName()}">${themeIcon()}</button><button class="iconbtn" data-logout title="Sign out" aria-label="Sign out">${icon('exit')}</button></div>
    </nav>
    <main id="main" tabindex="-1" class="p-${state.page}"><div class="skel"></div><div class="skel"></div><div class="skel"></div></main>
    <nav class="tabs" aria-label="Main">${tabs.map(k => `<a href="#/${k}" data-go="${k}" ${here === k ? 'aria-current="page"' : ''}>${icon(k)}<span>${names[k]}</span></a>`).join('')}
      <button data-more aria-haspopup="dialog" ${tabs.includes(here) ? '' : 'class="active"'}>${icon('more')}<span>More</span></button></nav>
  </div>`;
  bindNav($('#app'));
  $('[data-more]').onclick = moreSheet;
  document.querySelectorAll('[data-bell]').forEach(b => { b.hidden = !window.inboxPanel; b.onclick = () => window.inboxPanel(); });
  if (window.paintUnread) paintUnread();
  const main = $('#main'), moved = !state.quiet;
  state.quiet = true;
  const page = PAGES[state.page] || (async () => { throw new Error('Part of the app did not load. Check your connection and reload.'); });
  page(main).then(() => { if (moved && main.isConnected && document.activeElement === document.body) main.focus({ preventScroll: true }); if (y != null && main.isConnected) scrollTo(0, y); })
    .catch(e => { main.innerHTML = `<div class="card" role="alert"><b>Something went wrong.</b><p class="muted">${esc(e.message)}</p><button data-again>Try again</button></div>`; $('[data-again]', main).onclick = () => render(); });
}
