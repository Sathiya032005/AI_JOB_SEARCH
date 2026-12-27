/* ---------------- speaking ---------------- */
/* Reading aloud happens on the device. Dictation is done by the browser, and most browsers send the sound to their maker,
   so the person is told and asked first. JobPilot itself only ever receives the text. */
const speech = {
  Rec: window.SpeechRecognition || window.webkitSpeechRecognition, canRead: 'speechSynthesis' in window, rec: null,
  lang: () => /^en/i.test(navigator.language) ? navigator.language : 'en-IN',
  read(text) { if (!this.canRead) return; speechSynthesis.cancel(); const u = new SpeechSynthesisUtterance(text); u.lang = this.lang(); u.rate = .95; speechSynthesis.speak(u); },
  hush() { if (this.canRead) speechSynthesis.cancel(); if (this.rec) { const r = this.rec; this.rec = null; r.onend = r.onresult = r.onerror = null; r.abort(); } },
};
/* A Speak button for a text box. Returns stop(). */
function micButton(btn, box, status) {
  if (!speech.Rec) { btn.disabled = true; status.textContent = 'This browser can’t turn speech into text. Chrome, Edge and Safari can.'; return () => {}; }
  let on = false, base = '';
  const label = () => { btn.textContent = on ? 'Stop' : 'Speak'; btn.classList.toggle('live', on); btn.setAttribute('aria-pressed', on); };
  const stop = () => { on = false; const r = speech.rec; speech.rec = null; if (r) { r.onend = null; r.stop(); } label(); if (/^Listening/.test(status.textContent)) status.textContent = ''; };
  const start = () => {
    speech.hush(); const r = speech.rec = new speech.Rec(); r.lang = speech.lang(); r.continuous = true; r.interimResults = true;
    base = box.value.trimEnd(); on = true; label(); status.textContent = 'Listening. Speak as you would in the interview.';
    r.onresult = e => {
      if (!box.isConnected) return speech.hush();
      let fixed = '', loose = '';
      for (const x of e.results) x.isFinal ? fixed += x[0].transcript : loose += x[0].transcript;
      box.value = [base, (fixed + loose).trim()].filter(Boolean).join(' ').slice(0, +box.maxLength > 0 ? box.maxLength : 8000); box.dispatchEvent(new Event('input', { bubbles: true }));
    };
    r.onerror = e => { const said = { 'not-allowed': 'The microphone is blocked. Allow it for this site in your browser, or type your answer.', 'service-not-allowed': 'This browser does not allow speech to text here. Type your answer.',
      'audio-capture': 'No microphone was found. Type your answer.', network: 'Speech to text could not be reached. Check your connection, or type your answer.', 'no-speech': 'Nothing was heard. Press Speak and try again.' }[e.error]; if (e.error !== 'aborted') { stop(); status.textContent = said || 'Speech to text stopped. Press Speak to go on.'; } };
    r.onend = () => { if (on && box.isConnected && !box.disabled) { try { base = box.value.trimEnd(); r.start(); } catch { stop(); } } else stop(); };  // browsers end after a pause
    try { r.start(); } catch { stop(); status.textContent = 'Speech to text could not start. Type your answer.'; }
  };
  btn.onclick = () => {
    if (on) return stop();
    if (localStorage.getItem('voiceOk')) return start();
    const ov = modal(`<h2>Use your microphone?</h2><p>Your browser turns your speech into text. Chrome and Edge send the sound to Google or Microsoft to do this, and Safari may send it to Apple.</p><p>JobPilot never receives or stores the sound. It gets only the text, which you can edit before you submit it.</p>
      <div class="row wrap end"><button data-close>Keep typing</button><button class="primary" data-yes>Use the microphone</button></div>`);
    $('[data-yes]', ov).onclick = () => { localStorage.setItem('voiceOk', '1'); ov.close(); start(); };
  };
  label(); return stop;
}
{ const base = go; go = (page, arg) => { base(page, arg); if (!state.dirty) speech.hush(); }; }
addEventListener('pagehide', () => speech.hush());
