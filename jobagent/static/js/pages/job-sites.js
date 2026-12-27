/* ---------------- accounts ---------------- */
const BOARDS = [['linkedin', 'LinkedIn', 'https://www.linkedin.com/login'], ['naukri', 'Naukri', 'https://www.naukri.com/nlogin/login'],
  ['indeed', 'Indeed', 'https://secure.indeed.com/auth'], ['foundit', 'Foundit', 'https://www.foundit.in/rio/login'],
  ['glassdoor', 'Glassdoor', 'https://www.glassdoor.co.in/profile/login_input.htm'], ['wellfound', 'Wellfound', 'https://wellfound.com/login'],
  ['internshala', 'Internshala', 'https://internshala.com/login']];

async function pageAccounts(main) {
  const all = await api('/me/platforms');
  const st = Object.fromEntries(all.map(s => [s.platform, s]));
  const wds = all.filter(s => s.platform.startsWith('workday'));
  const sess = { active: ['Connected', 'ok'], expired: ['Session expired', 'warn'], none: ['Not saved', ''] };
  main.innerHTML = `
    <div class="page-head"><div><h1>Job sites</h1><p class="muted">These sites don't allow apps to sign in for you, so JobPilot never asks for their passwords. Sign in once in your own browser, then use the links on Find jobs to apply.</p></div></div>
    <div class="card" style="padding:0"><table><tbody>${BOARDS.map(([k, name, url]) => `<tr><td><b>${name}</b></td>
        <td style="text-align:right;white-space:nowrap">${st[k] ? `<button class="ghost danger" data-disc="${k}">Remove saved username</button>` : ''}
          <a class="btn" href="${esc(url)}" target="_blank" rel="noopener">Sign in on ${name}${icon('out', 's')}</a></td></tr>`).join('')}</tbody></table></div>
    <div class="card"><div class="row spread wrap"><div><h2>Workday company sites</h2>
        <p class="muted small" style="margin:4px 0 0">Each company has its own Workday account. Add one for every company you apply to, and JobPilot can sign in to fill its forms.</p></div>
        <button class="primary" data-conn>Add Workday site</button></div>
      ${wds.map(w => `<div class="row spread wrap" style="border-top:1px solid var(--line);margin-top:14px;padding-top:12px">
        <div><b>${esc(w.platform.replace(/^workday:/, ''))}</b><div class="small muted">${esc(w.username)} <span class="pill ${sess[w.session]?.[1]}">${sess[w.session]?.[0]}</span></div></div>
        <div class="row wrap"><button data-conn="${esc(w.platform)}" data-user="${esc(w.username || '')}">Sign in again</button>
          <button class="ghost" data-dsess="${esc(w.platform)}">Delete session</button><button class="ghost danger" data-disc="${esc(w.platform)}">Disconnect</button></div></div>`).join('')}
    </div>`;
  document.querySelectorAll('[data-conn]').forEach(b => b.onclick = () => connectModal(b.dataset.conn ? b.dataset.user : ''));
  document.querySelectorAll('[data-dsess]').forEach(b => b.onclick = () => busy(b, async () => { await api(`/me/platforms/${encodeURIComponent(b.dataset.dsess)}/session`, { method: 'DELETE' }); toast('Saved session deleted'); render(); }));
  document.querySelectorAll('[data-disc]').forEach(b => b.onclick = () => busy(b, async () => { await api(`/me/platforms/${encodeURIComponent(b.dataset.disc)}`, { method: 'DELETE' }); toast('Removed'); render(); }));
}

function connectModal(username = '') {
  const key = 'workday', name = 'Workday';
  const ov = modal(`<h2>Connect ${name}</h2>
    <p class="muted small">JobPilot signs in for you. If ${name} sends a verification code, you'll be asked to enter it here. CAPTCHAs are never bypassed. If one appears, you finish that step yourself.</p>
    <form id="cf">
      <label class="f"><span>Sign-in page URL</span><input name="login_url" type="url" required placeholder="https://company.wd1.myworkdayjobs.com/…"></label>
      <label class="f"><span>Email or username</span><input name="username" value="${esc(username)}" required autocomplete="username"></label>
      <label class="f"><span>Password</span><input name="password" type="password" required autocomplete="current-password"></label>
      <label class="row small" style="gap:8px;margin-bottom:16px"><input type="checkbox" name="store_session" style="width:auto"> Keep me signed in (encrypted session saved on this computer)</label>
      <div class="row" style="justify-content:flex-end"><button type="button" data-close>Cancel</button><button class="primary">Sign in</button></div>
    </form>`);
  $('#cf', ov).onsubmit = async e => {
    e.preventDefault();
    const f = e.target;
    const body = { login_url: f.login_url.value, username: f.username.value, password: f.password.value, store_session: f.store_session.checked };
    f.password.value = '';
    await busy(e.submitter, async () => { await api(`/me/platforms/${key}/connect`, { method: 'POST', body }); ov.remove(); toast(`Signing in to ${name}…`); });
  };
}
