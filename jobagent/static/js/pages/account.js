/* ---------------- account ---------------- */
async function pageSettings(main) {
  main.innerHTML = `
    <div class="page-head"><div><h1>Settings</h1><p class="muted">Signed in as <b>${esc(state.email)}</b>.</p></div></div>
    <form class="card" id="pw"><h2 style="margin-bottom:12px">Change password</h2>
      <div class="grid2"><label class="f"><span>Current password</span><input name="current_password" type="password" required autocomplete="current-password"></label>
      <label class="f"><span>New password</span><input name="new_password" type="password" required minlength="8" autocomplete="new-password" aria-describedby="pwh"></label></div>
      <p class="small muted" id="pwh" style="margin:0 0 12px">At least 8 characters. Avoid common passwords and your email address. Other devices will be signed out.</p>
      <div class="errbox" id="pwerr" role="alert"></div>
      <div class="row" style="justify-content:flex-end"><button class="primary">Change password</button></div></form>
    <div class="card"><h2>Download your data</h2><p class="muted small">Get a JSON file with your profile, jobs, answers and applications. Passwords and saved sign-in sessions are not included.</p>
      <button id="exp">Download my data</button></div>
    <div class="card dz"><h2>Delete account</h2><p class="muted small">Permanently removes your account, resumes, applications and saved answers. This cannot be undone.</p>
      <button class="danger" id="del">Delete my account</button></div>`;
  $('#pw').onsubmit = async e => {
    e.preventDefault(); const f = e.target; $('#pwerr').textContent = '';
    const btn = e.submitter, html = btn.innerHTML; btn.disabled = true;
    try {
      const r = await api('/me/password', { method: 'POST', body: { current_password: f.current_password.value, new_password: f.new_password.value } });
      if (r.token) { state.token = r.token; localStorage.setItem('token', r.token); }
      f.reset(); toast('Password changed');
    } catch (err) { $('#pwerr').textContent = err.message; }
    btn.disabled = false; btn.innerHTML = html;
  };
  $('#exp').onclick = () => busy($('#exp'), async () => {
    const data = await api('/me/export');
    saveBlob(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' }), 'jobpilot-export-' + new Date().toISOString().slice(0, 10) + '.json');
    toast('Your data was downloaded');
  });
  $('#del').onclick = () => {
    const ov = modal(`<h2>Delete your account?</h2><p class="muted">Everything is erased for good. Type your password to confirm.</p>
      <form id="df"><label class="f"><span>Password</span><input name="password" type="password" required autocomplete="current-password" autofocus></label>
      <div class="errbox" id="derr" role="alert"></div>
      <div class="row" style="justify-content:flex-end"><button type="button" data-close>Keep my account</button><button class="primary" style="background:var(--bad);border-color:var(--bad)">Delete forever</button></div></form>`);
    $('#df', ov).onsubmit = async e => {
      e.preventDefault(); $('#derr', ov).textContent = '';
      const btn = e.submitter; btn.disabled = true;
      try { await api('/me', { method: 'DELETE', body: { password: e.target.password.value } }); ov.close(); leave(); toast('Your account was deleted'); }
      catch (err) { $('#derr', ov).textContent = err.message; btn.disabled = false; }
    };
  };
}
