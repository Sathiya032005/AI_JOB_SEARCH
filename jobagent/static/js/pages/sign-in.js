/* ---------------- login ---------------- */
function signOut() { localStorage.removeItem('token'); localStorage.removeItem('email'); state.token = null; state.parsed = null; state.sources = null; render(); }
function leave() { state.dirty = false; state.page = 'jobs'; state.appId = null; history.replaceState(null, '', '/'); signOut(); }

// Made-up jobs, shown on the sign-in page as an example of what a search gives you.
const SAMPLE = [['Software Engineer', 'Bengaluru, on-site', 'You have 7 of 8 main skills', 92], ['Data Analyst', 'Pune, hybrid', 'You have 6 of 8 main skills', 81], ['Digital Marketing Executive', 'Remote', 'You have 5 of 7 main skills', 74]];
// The example plays once: the search types itself, the cards rise and the scores count up. With reduced motion it is simply there.
let played = false;
function playSample() {
  const hero = $('.hero');
  if (played || reduced() || !hero.offsetWidth) return;
  played = true; hero.classList.add('play'); hero.style.setProperty('--wait', $('.splash') ? '1350ms' : '200ms');
  hero.querySelectorAll('li').forEach(li => {
    const el = $('[data-to]', li), to = +el.dataset.to; el.textContent = 0;
    li.addEventListener('animationstart', () => {
      const start = performance.now();
      requestAnimationFrame(function tick(now) {
        const t = Math.max(0, Math.min(1, (now - start) / 1100)); el.textContent = Math.round(to * (1 - (1 - t) ** 3));
        if (t < 1) requestAnimationFrame(tick);
      });
    }, { once: true });
  });
}
function renderLogin(mode = 'login') {
  showTheme('light');  // the first screen is always blue and white
  const reg = mode === 'register';
  $('#app').innerHTML = `
  <div class="login">
    <section class="hero">
      <div><h2>Find the job that fits you.</h2><p>Upload your resume once. JobPilot searches many job sites, puts your best matches first and helps you prepare for the interview.</p></div>
      <div class="sample"><h3>Example search</h3><div class="ask" aria-hidden="true">${icon('jobs')}<span>Search jobs</span></div>
        <ul>${SAMPLE.map(([t, where, why, v], i) => `<li style="--i:${i}"><div><b>${t}</b><span>${where}</span><span>${why}</span></div><strong><span data-to="${v}">${v}</span><small>%</small></strong></li>`).join('')}</ul>
        <p>Nothing is sent to an employer until you approve it.</p></div>
    </section>
    <div class="formside"><div class="form">
    ${BRAND}
    <h1>${reg ? 'Create your account' : 'Welcome back'}</h1>
    <p class="muted">${reg ? 'You approve every application before it is sent.' : 'Sign in to continue your job search.'}</p>
    <form id="lf">
      <label class="f"><span>Email</span><input name="email" type="email" required autofocus autocomplete="email" spellcheck="false"></label>
      <label class="f"><span>Password</span><input name="password" type="password" required minlength="${reg ? 8 : 1}" autocomplete="${reg ? 'new-password' : 'current-password'}" ${reg ? 'aria-describedby="pwhint"' : ''}></label>
      ${reg ? '<p class="small muted" id="pwhint" style="margin:-8px 0 12px">Use at least 8 characters. Avoid common passwords and your email address.</p><div class="strength" style="margin:0 0 14px" aria-hidden="true"><i id="pwbar" style="width:0"></i></div>' : ''}
      <div class="errbox" id="lerr" role="alert"></div>
      <button class="primary">${reg ? 'Create account' : 'Sign in'}</button>
    </form>
    <p class="small muted" style="margin-top:16px">${reg ? 'Already have an account?' : 'New here?'} <a href="#" id="sw">${reg ? 'Sign in' : 'Create an account'}</a></p>
  </div></div></div>`;
  playSample();
  $('#sw').onclick = e => { e.preventDefault(); renderLogin(reg ? 'login' : 'register'); };
  if (reg) $('#lf').password.oninput = e => {
    const p = e.target.value; let s = Math.min(p.length, 12) / 12 * 50 + (/[a-z]/.test(p) && /[A-Z]/.test(p) ? 15 : 0) + (/\d/.test(p) ? 15 : 0) + (/[^A-Za-z0-9]/.test(p) ? 20 : 0);
    $('#pwbar').style.width = Math.min(100, s) + '%';
  };
  $('#lf').onsubmit = async e => {
    e.preventDefault();
    $('#lerr').textContent = '';
    const btn = e.submitter, html = btn.innerHTML; btn.disabled = true; btn.innerHTML = '<span class="spinner"></span> ' + html;
    try {
      const r = await api(reg ? '/auth/register' : '/auth/login', { method: 'POST', body: { email: e.target.email.value, password: e.target.password.value } });
      state.token = r.token; state.email = r.email;
      localStorage.setItem('token', r.token); localStorage.setItem('email', r.email);
      r.new ? go('profile') : go(state.page, state.appId);  // after a session ends, sign-in returns to the same page
    } catch (err) { $('#lerr').textContent = err.message; btn.disabled = false; btn.innerHTML = html; }
  };
}
