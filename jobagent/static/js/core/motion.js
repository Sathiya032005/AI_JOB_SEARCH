/* ---------------- motion helpers ---------------- */
const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
const EMPTY = '<svg viewBox="0 0 96 96" aria-hidden="true"><circle cx="48" cy="48" r="38" fill="none" stroke="var(--line)" stroke-width="3"/><circle cx="48" cy="48" r="24" fill="none" stroke="var(--line)" stroke-width="3"/><path d="M48 48 L48 10" stroke="var(--course)" stroke-width="3" stroke-linecap="round"><animateTransform attributeName="transform" type="rotate" from="0 48 48" to="360 48 48" dur="3s" repeatCount="indefinite"/></path><circle cx="48" cy="48" r="4" fill="var(--accent)"/></svg>'.replace(/<animateTransform[^>]*>/, m => reduced() ? '' : m);
function gauge(v, what = 'match', cls = '') {
  v = Math.max(0, Math.min(100, Math.round(+v || 0)));
  return `<div class="gauge ${cls}" style="--v:${v}" role="img" aria-label="${v} percent ${esc(what)}"><b>${v}<small>%</small></b><i></i></div>`;
}
function confetti(from) {
  if (reduced()) return;
  const r = from.getBoundingClientRect(), colors = ['#a9c8f5', '#34548a', '#0071e3', '#7f899a', '#4da6ff'];
  for (let i = 0; i < 26; i++) {
    const c = document.createElement('i'); c.className = 'confetti';
    c.style.left = (r.left + r.width / 2) + 'px'; c.style.top = (r.top + r.height / 2) + 'px'; c.style.background = colors[i % colors.length];
    c.style.setProperty('--dx', (Math.random() * 280 - 140) + 'px'); c.style.setProperty('--dy', (Math.random() * -200 - 20) + 'px'); c.style.setProperty('--r', (Math.random() * 720 - 360) + 'deg');
    document.body.append(c); setTimeout(() => c.remove(), 1200);
  }
}
const LOGO = '<svg class="logo" viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="7.5" fill="#0b5bcf"/><path d="M6 26 15 17" stroke="#bfdbff" stroke-width="2.6" stroke-linecap="round" stroke-dasharray="3.2 4.2"/><path d="M26 6 11.5 11.8l6.2 2.5 2.5 6.2z" fill="#fff" stroke="#fff" stroke-width="1.4" stroke-linejoin="round"/></svg>';
const BRAND = `<div class="brand" translate="no">${LOGO} JobPilot</div>`;
function splash() {
  if (sessionStorage.getItem('splash') || reduced()) return;
  sessionStorage.setItem('splash', 1);
  const d = document.createElement('div'); d.className = 'splash';
  d.innerHTML = `<div class="stage"><svg viewBox="0 0 460 130" aria-hidden="true"><path class="route" pathLength="1" d="M20 110 C 130 110, 150 40, 250 50 S 380 30, 440 24"/><circle class="stop" cx="20" cy="110" r="6"/>
    <path d="M16 0 L-12 -11 L-6 0 L-12 11 Z" fill="#fff"><animateMotion dur=".9s" fill="freeze" rotate="auto" calcMode="spline" keyTimes="0;1" keySplines=".2 .8 .2 1" path="M20 110 C 130 110, 150 40, 250 50 S 380 30, 440 24"/></path></svg>
    <div class="word" translate="no">JobPilot</div></div><div class="skip">Click anywhere to skip</div>`;
  document.body.append(d);
  const close = () => { d.classList.add('out'); setTimeout(() => d.remove(), 260); document.removeEventListener('keydown', close); };
  d.onclick = close; document.addEventListener('keydown', close); setTimeout(close, 1300);
}
splash();
