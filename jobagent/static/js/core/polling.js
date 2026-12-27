/* ---------------- notifications & OTP ---------------- */
async function poll() {
  if (state.token) try {
    const n = await api('/me/notifications');
    for (const it of n.items) {
      if (['input_required', 'questions'].includes(it.kind)) continue;
      toast(it.message, ['failed', 'login_failed', 'human_action', 'session_expired'].includes(it.kind));
      const editing = document.querySelector('#qf, .overlay form');
      if (!editing && ['submitted', 'failed', 'human_action', 'assisted'].includes(it.kind)
          && it.application_id && state.page === 'application' && state.appId === it.application_id) render();
      if (it.kind === 'connected' && state.page === 'accounts') render();
    }
    if (n.waiting_for.length && !state.otpOpen) otpModal(n.waiting_for[0]);
  } catch {}
  setTimeout(poll, 3000);
}

function otpModal(key) {
  state.otpOpen = true;
  const site = key.split(':')[1] || 'the site';
  const ov = modal(`<h2>Verification code needed</h2><p class="muted">${esc(site)} sent you a verification code. Enter it to continue signing in.</p>
    <form id="of"><label class="f"><span>Code</span><input name="code" inputmode="numeric" autocomplete="one-time-code" required autofocus></label>
    <div class="row" style="justify-content:flex-end"><button class="primary">Continue</button></div></form>`);
  const obs = new MutationObserver(() => { if (!document.body.contains(ov)) { state.otpOpen = false; obs.disconnect(); } });
  obs.observe(document.body, { childList: true });
  $('#of', ov).onsubmit = async e => {
    e.preventDefault();
    await busy(e.submitter, async () => { await api('/me/input/' + encodeURIComponent(key), { method: 'POST', body: { value: e.target.code.value } }); ov.remove(); toast('Code sent. Continuing…'); });
  };
}
