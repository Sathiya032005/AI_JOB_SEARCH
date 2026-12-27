/* ---------------- settings ---------------- */
const WEIGHT_NAMES = { skills: 'Skills', responsibilities: 'Role and responsibilities', experience: 'Years of experience', education: 'Education', semantic: 'Overall similarity to your resume', location: 'Location', salary: 'Pay' };
const WEIGHT_DEFAULTS = { skills: 25, responsibilities: 25, experience: 15, education: 10, semantic: 10, location: 10, salary: 5 };

PAGES.settings = async main => {
  await baseSettings(main);
  const head = $('.page-head', main), pw = $('#pw', main);
  const ids = [['ai', 'Assistant and AI'], ['weights', 'Match weights'], ['auto', 'Automation'], ['mcp', 'Connect an AI assistant'], ['account', 'Account'], ['log', 'Activity log']];
  head.insertAdjacentHTML('afterend', `<nav class="row wrap chipbtns jump" aria-label="Settings sections">${ids.map(([k, t]) => `<button data-jump="s-${k}">${t}</button>`).join('')}</nav>` + ['ai', 'weights', 'auto', 'mcp'].map(k => `<section id="s-${k}" tabindex="-1"></section>`).join('') + '<h2 class="sec" id="s-account" tabindex="-1">Account</h2>');
  main.insertAdjacentHTML('beforeend', `<section id="s-log" tabindex="-1"><details class="card" id="log"><summary><h2>Activity log</h2></summary><div id="logbox"></div></details></section>`);
  main.querySelectorAll('[data-jump]').forEach(b => b.onclick = () => { const el = document.getElementById(b.dataset.jump); if (b.dataset.jump === 's-log') $('#log', main).open = true; el.focus({ preventScroll: true }); el.scrollIntoView({ behavior: reduced() ? 'auto' : 'smooth' }); });
  $('#log', main).ontoggle = e => { if (e.target.open) part($('#logbox', main), '/me/audit', 'Activity log', (l, el) => {
    el.innerHTML = arr(l).length ? `<ul class="rows">${l.map(x => `<li class="row wrap"><span class="grow"><b>${esc(nice(x.action))}</b><span class="small muted">${esc(x.detail)}</span></span><span class="small muted">${esc(fmtTime(x.created_at))}</span></li>`).join('')}</ul>` : '<p class="muted">Nothing recorded yet.</p>'; }); };
  part($('#s-ai', main), '/me/ai', 'Assistant and AI', drawAi);
  part($('#s-weights', main), '/me/match-weights', 'Match weights', drawWeights);
  part($('#s-auto', main), '/me/automation', 'Automation', drawAutomation);
  drawMcp($('#s-mcp', main));
};

function drawAi(d, el) {
  const byName = Object.fromEntries(arr(d.providers).map(p => [p.name, p])), off = d.disabled_by_server;
  const opts = [['auto', 'Automatic', 'Uses a model on this computer when there is one'], ['off', 'Off', 'Fixed rules and search only. Everything still works.'], ...arr(d.providers).map(p => [p.name, p.label, p.detail])];
  el.innerHTML = `<form class="card"><div class="row spread wrap"><h2>Assistant and AI</h2><span class="pill ${d.active ? 'ok' : ''}">${d.active ? 'Using ' + esc(d.active.model) + (d.active.local ? ', on this computer' : ', online') : 'No AI model in use'}</span></div>
    <p class="muted small">AI improves wording, answers open questions and can refine the similarity part of the match score. Everything works without it.</p>${off ? '<div class="warnbox">AI is switched off for this server by whoever runs it.</div>' : ''}
    <fieldset class="kinds" ${off ? 'disabled' : ''}><legend>Which AI should JobPilot use?</legend>${opts.map(([k, t, info]) => `<label><input type="radio" name="choice" value="${esc(k)}" ${d.choice === k ? 'checked' : ''}><span><b>${esc(t)}</b><small>${esc(byName[k]?.model ? String(info).replace(/\.$/, '') + '. Model: ' + byName[k].model : info)}</small></span></label>`).join('')}</fieldset>
    <div class="warnbox" data-cloud hidden></div>
    <details><summary>Models on this computer (${arr(d.installed).length})</summary>${arr(d.installed).length ? `<ul class="plain">${d.installed.map(m => `<li>${esc(m.name)} <span class="small muted">${m.size_gb != null ? esc(m.size_gb) + ' GB' : ''}${m.embedding ? ', used for search' : ''}</span></li>`).join('')}</ul>` : '<p class="muted small">None found. Install Ollama to run a model privately on this computer.</p>'}<p class="small muted">${d.embedding_model ? 'Search model: ' + esc(d.embedding_model) + '. ' : ''}${esc(d.requirements)}</p></details>
    <p id="ai-test" class="small" role="status"></p><div class="errbox" role="alert"></div><div class="row wrap end"><button type="button" data-test>Test the saved choice</button><button class="primary" ${off ? 'disabled' : ''}>Save</button></div></form>`;
  const f = $('form', el), warn = $('[data-cloud]', el);
  const show = () => { const p = byName[f.choice.value]; warn.hidden = !p || p.local; if (p && !p.local) warn.textContent = `This sends your resume text, your questions and job details to ${p.label} over the internet.` + (p.ready ? '' : ' It is not set up yet, so nothing is sent until it is.'); };
  f.querySelectorAll('[name=choice]').forEach(r => r.onchange = show); show();
  f.onsubmit = e => { e.preventDefault(); sendForm(f, e.submitter, async () => { const r = await api('/me/ai', { method: 'PUT', body: { choice: f.choice.value } }); toast('AI choice saved'); drawAi(r, el); }); };
  $('[data-test]', el).onclick = e => busy(e.currentTarget, async () => { const out = $('#ai-test', el); out.textContent = 'Testing…'; try { const r = await api('/me/ai/test', { method: 'POST' }); out.textContent = (r.ok ? 'It works. ' : 'Not working. ') + (r.detail || '') + (r.ms ? ` (${(r.ms / 1000).toFixed(1)} seconds)` : ''); out.className = 'small ' + (r.ok ? 'good' : 'badtext'); } catch (err) { out.textContent = ''; throw err; } });
}

function drawWeights(w, el) {
  const keys = Object.keys(WEIGHT_NAMES);
  el.innerHTML = `<form class="card"><h2>Match weights</h2><p class="muted small">Choose what matters most in the match score. A part is skipped when a job does not mention it. New weights apply from your next search.</p>
    ${keys.map(k => `<div class="slider"><label for="w-${k}">${WEIGHT_NAMES[k]}</label><input type="range" id="w-${k}" name="${k}" min="0" max="100" step="5" value="${clamp(w[k])}"><output for="w-${k}"></output></div>`).join('')}
    <div class="errbox" role="alert"></div><div class="row wrap end"><button type="button" data-reset>Use the defaults</button><button class="primary">Save weights</button></div></form>`;
  const f = $('form', el), val = k => +f.elements[k].value;
  const show = () => { const sum = keys.reduce((a, k) => a + val(k), 0); keys.forEach(k => { const t = sum ? Math.round(val(k) / sum * 100) + '%' : '0%'; f.elements[k].nextElementSibling.textContent = t; f.elements[k].setAttribute('aria-valuetext', t + ' of the score'); }); };
  f.oninput = show; show();
  $('[data-reset]', el).onclick = () => { keys.forEach(k => { f.elements[k].value = WEIGHT_DEFAULTS[k]; }); show(); };
  f.onsubmit = e => { e.preventDefault(); sendForm(f, e.submitter, async () => { await api('/me/match-weights', { method: 'PUT', body: Object.fromEntries(keys.map(k => [k, val(k)])) }); toast('Weights saved'); }); };
}

const TASKS = { daily_search: 'Search now', briefing: 'Write a briefing now', weekly_report: 'Write a weekly report now' };
function drawAutomation(a, el) {
  const box = (k, t, hint, dis) => `<label class="check"><input type="checkbox" name="${k}" ${a[k] ? 'checked' : ''} ${dis ? 'disabled' : ''}><span>${t}${hint ? `<small class="muted">${hint}</small>` : ''}</span></label>`;
  let zones = []; try { zones = Intl.supportedValuesOf('timeZone'); } catch {}
  el.innerHTML = `<form class="card"><h2>Automation</h2><p class="muted small">JobPilot can search, remind and report for you. It never applies for a job, and never sends an application on its own.</p>
    ${box('enabled', '<b>Turn automation on</b>')}
    <fieldset class="autos"><legend>What to do</legend>${box('daily_search', 'Search for new jobs every day')}${box('briefing', 'Write a daily briefing')}${box('weekly_report', 'Write a weekly report')}${box('follow_ups', 'Remind me about follow-ups and interviews')}${box('watch_companies', 'Watch the companies I follow for new openings')}</fieldset>
    <div class="grid2"><label class="f"><span>Time of day</span><select name="hour">${Array.from({ length: 24 }, (_, h) => `<option value="${h}" ${h === +a.hour ? 'selected' : ''}>${String(h).padStart(2, '0')}:00</option>`).join('')}</select></label>
      <label class="f"><span>Time zone</span><input name="timezone" required maxlength="64" list="zones" value="${esc(a.timezone)}"><datalist id="zones">${zones.map(z => `<option value="${esc(z)}">`).join('')}</datalist></label>
      <label class="f"><span>Tell me about new jobs with at least this match (%)</span><input name="min_score" type="number" min="0" max="100" required value="${clamp(a.min_score)}"></label>
      <label class="f"><span>Telegram chat ID (optional)</span><input name="telegram_chat_id" inputmode="numeric" pattern="-?[0-9]{1,20}" value="${esc(a.telegram_chat_id)}" ${a.telegram_available ? '' : 'disabled'}><small class="muted">${a.telegram_available ? 'Numbers only. Leave empty to turn it off.' : 'Telegram is not set up on this server.'}</small></label></div>
    ${box('email', 'Also send messages by email', a.email_available ? '' : 'Email is not set up on this server. Messages go to the bell instead.', !a.email_available)}
    <div class="errbox" role="alert"></div><div class="row wrap end"><button class="primary">Save automation</button></div>
    <div class="section"><h3>Run once now</h3><div class="row wrap" style="margin-top:8px">${Object.entries(TASKS).map(([k, t]) => `<button type="button" data-run="${k}">${t}</button>`).join('')}</div><p class="small" id="run-out" role="status"></p></div>
    ${arr(a.last_runs).length ? `<div class="section"><h3>Last runs</h3><ul class="rows">${a.last_runs.slice(0, 8).map(r => `<li class="row wrap"><span class="grow"><b>${esc(nice(r.task))}</b><span class="small muted">${esc(r.result)}</span></span><span class="small muted">${esc(fmtTime(r.created_at))}</span></li>`).join('')}</ul></div>` : ''}</form>`;
  const f = $('form', el);
  f.onsubmit = e => {
    e.preventDefault(); const body = { hour: +f.hour.value, timezone: f.timezone.value.trim(), min_score: +f.min_score.value, telegram_chat_id: f.telegram_chat_id.value.trim() };
    for (const k of ['enabled', 'daily_search', 'briefing', 'weekly_report', 'follow_ups', 'watch_companies', 'email']) body[k] = f.elements[k].checked;
    sendForm(f, e.submitter, async () => { drawAutomation(await api('/me/automation', { method: 'PUT', body }), el); toast('Automation saved'); });
  };
  el.querySelectorAll('[data-run]').forEach(b => b.onclick = () => busy(b, async () => { const out = $('#run-out', el); out.textContent = 'Working…'; try { out.textContent = (await api('/me/automation/run', { method: 'POST', body: { task: b.dataset.run } })).result; pollInbox(); } catch (err) { out.textContent = ''; throw err; } }));
}

function drawMcp(el) {
  const conf = JSON.stringify({ mcpServers: { jobpilot: { command: 'python', args: ['-m', 'jobagent.mcp_server'], env: { JOBPILOT_URL: location.origin, JOBPILOT_TOKEN: 'paste your token here', PYTHONPATH: 'path to your JobPilot folder' } } } }, null, 2);
  el.innerHTML = `<details class="card"><summary><h2>Connect an AI assistant (MCP)</h2></summary><p class="muted small">Lets an assistant such as Claude search jobs, read your matches and draft documents in your account. It can't apply for a job, approve a document or delete anything.</p>
    <p class="small">Add this to the assistant's MCP settings:</p><pre class="snippet" tabindex="0"><code></code></pre>
    <div class="warnbox">Your token gives access to your account. Only paste it into software you trust. It lasts 7 days unless this server is set up differently, and changing your password cancels it.</div>
    <div class="row wrap"><button data-c="conf">Copy the settings</button><button data-c="token">Copy my token</button></div></details>`;
  $('code', el).textContent = conf;
  el.querySelectorAll('[data-c]').forEach(b => b.onclick = async () => { const token = b.dataset.c === 'token';
    try { await navigator.clipboard.writeText(token ? state.token : conf); toast(token ? 'Token copied. Keep it private.' : 'Settings copied'); } catch { toast('Could not copy. Your browser blocks the clipboard on this address.', true); } });
}
