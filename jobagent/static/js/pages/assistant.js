/* ---------------- assistant ---------------- */
const SUGGESTED = ['Which of my matches fit me best?', 'Show remote jobs', 'What skills am I missing most often?', 'How do I answer HR questions?', 'How do I write a better resume?'];
const JOB_SUGGESTED = ['Am I a good fit for this job?', 'How should I prepare for this interview?', 'What does this job ask for?'];

const miniJob = j => `<div class="minijob"><div class="grow"><b>${esc(j.title)}</b><div class="small muted">${esc(j.company)}${j.location ? ', ' + place(j.location) : ''}</div></div><span class="pill info">${clamp(j.score)}%</span>${extLink(j.url, 'Open', 'btn')}</div>`;

PAGES.assistant = async main => {
  const chat = state.chat = state.chat || [];  // memory only: gone after a reload
  if (state.appId?.job) { state.chatJob = state.appId.job; state.appId = null; }
  main.innerHTML = pageHead('Assistant', 'Ask about your matches, your skills or your documents.', '<button id="a-clear">Clear chat</button>') +
    `<div class="chat"><div id="a-log" role="log" aria-live="polite" aria-label="Conversation"></div>
      <form id="a-form"><div id="a-about"></div><div class="row wrap chipbtns" id="a-sug"></div>
        <div class="row bottom"><textarea id="a-q" rows="1" maxlength="1000" aria-label="Your question" placeholder="Ask a question"></textarea><button class="primary" id="a-send">Send</button></div>
        <p class="small muted">This chat is not saved. It ends when you reload the app.</p></form></div>`;
  const log = $('#a-log', main), q = $('#a-q', main), form = $('#a-form', main);
  const origin = m => m.mode === 'ai' ? ['Written by AI: ' + (m.model || 'unknown model'), 'info'] : m.mode === 'search' ? ['From your documents and the guides', ''] : ['From your JobPilot data, by fixed rules', 'ok'];
  const bubble = (m, i) => {
    if (m.role === 'me') return `<div class="msg me"><p class="prewrap">${esc(m.text)}</p></div>`;
    if (m.wait) return '<div class="msg"><p class="muted"><span class="spinner"></span> Looking through your data. An AI model on this computer can take a minute.</p></div>';
    if (m.error) return `<div class="msg"><div class="errbox">${esc(m.error)}</div><button data-again="${i}">Try again</button></div>`;
    const [t, c] = origin(m), known = new Set(arr(m.sources).map(s => +s.n));
    const text = esc(m.answer).replace(/\[(\d{1,3})\]/g, (all, n) => known.has(+n) ? `<a class="cite" href="#" data-cite="s${i}-${+n}" aria-label="Source ${+n}">${+n}</a>` : all);
    return `<div class="msg"><span class="pill ${c}">${esc(t)}</span><p class="prewrap">${text}</p>${m.warning ? `<div class="warnbox">${esc(m.warning)}</div>` : ''}
      ${arr(m.jobs).length ? `<div class="minijobs">${m.jobs.map(miniJob).join('')}</div>` : ''}
      ${known.size ? `<details><summary>${plural(known.size, 'source')}</summary><ol class="sources">${m.sources.map(s => `<li id="s${i}-${+s.n}" value="${+s.n}" tabindex="-1"><b>${esc(s.title)}</b> <span class="small muted">${esc(nice(s.kind))}</span><div class="small muted">${esc(s.snippet)}</div>${extLink(s.url, 'Open', 'small')}</li>`).join('')}</ol></details>` : ''}</div>`;
  };
  const paint = () => {
    log.innerHTML = chat.map(bubble).join('') || '<div class="msg"><p>Ask a question, or start with one of these. Answers use your own profile, matches and documents, and show where they come from.</p></div>';
    const j = state.chatJob;
    $('#a-about', main).innerHTML = j ? `<span class="chip ok">About: ${esc(j.title)} at ${esc(j.company)}</span><button type="button" class="ghost" id="a-drop">Ask about everything</button>` : '';
    if (j) $('#a-drop', main).onclick = () => { state.chatJob = null; paint(); q.focus(); };
    $('#a-sug', main).innerHTML = chat.length && !j ? '' : (j ? JOB_SUGGESTED : SUGGESTED).map(s => `<button type="button" data-s="${esc(s)}">${esc(s)}</button>`).join('');
    main.querySelectorAll('[data-s]').forEach(b => b.onclick = () => send(b.dataset.s));
    log.querySelectorAll('[data-cite]').forEach(a => a.onclick = e => { e.preventDefault(); const li = document.getElementById(a.dataset.cite); li.closest('details').open = true; li.focus(); li.scrollIntoView({ block: 'nearest' }); });
    log.querySelectorAll('[data-again]').forEach(b => b.onclick = () => { const i = +b.dataset.again, text = chat[i - 1].text; chat.splice(i - 1, 2); send(text); });
    $('#a-send', main).disabled = chat.some(m => m.wait);
  };
  async function send(text) {
    text = text.trim(); if (text.length < 2 || chat.some(m => m.wait)) return;
    const wait = { wait: true }; chat.push({ role: 'me', text }, wait); q.value = ''; paint();
    log.lastElementChild.scrollIntoView({ block: 'end' });
    let got; try { got = await api('/me/assistant', { method: 'POST', body: { question: text, match_ids: state.chatJob ? [state.chatJob.id] : [] } }); } catch (e) { got = { error: e.message }; }
    const at = chat.indexOf(wait); if (at >= 0) chat[at] = got;
    if (main.isConnected) { paint(); log.lastElementChild.scrollIntoView({ block: 'nearest' }); } else if (state.page === 'assistant' && at >= 0) render();
  }
  form.onsubmit = e => { e.preventDefault(); send(q.value); };
  q.onkeydown = e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); send(q.value); } };
  $('#a-clear', main).onclick = () => { state.chat = []; state.chatJob = null; render(); };
  paint(); if (chat.length) log.lastElementChild.scrollIntoView({ block: 'end' });
};
