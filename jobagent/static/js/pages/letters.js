/* ---------------- cover letter and resume tips ---------------- */
function coverLetterModal(job) {
  const tones = [['professional', 'Professional'], ['enthusiastic', 'Enthusiastic'], ['concise', 'Concise']];
  const ov = modal(`<h2>Cover letter</h2><p class="muted small">${esc(job.title)} at ${esc(job.company)}. Review and edit before you use it.</p>
    <div class="seg" role="group" aria-label="Tone" style="margin:6px 0 12px">${tones.map(([k, t], i) => `<button data-tone="${k}" aria-pressed="${i === 0}" class="${i === 0 ? 'on' : ''}">${t}</button>`).join('')}</div>
    <div id="cl-warn"></div><div id="cl-err" class="errbox" role="alert"></div>
    <label class="f"><span>Your letter <span id="cl-src" class="muted"></span></span><textarea id="cl-text" class="letter" placeholder="Writing your letter…"></textarea></label>
    <div id="cl-skills" class="small muted" style="margin-bottom:12px"></div>
    <div class="row wrap" style="justify-content:flex-end"><button data-close>Close</button><button id="cl-copy" disabled>Copy</button><button id="cl-dl" disabled>Download</button><button class="primary" id="cl-regen">Regenerate</button></div>`, 'wide');
  let tone = 'professional';
  const gen = async () => {
    const ta = $('#cl-text', ov), regen = $('#cl-regen', ov);
    $('#cl-err', ov).textContent = ''; regen.disabled = true; ta.disabled = true; ta.value = '';
    try {
      const r = await api(`/me/jobs/${job.id}/cover-letter`, { method: 'POST', body: { tone } });
      ta.value = r.cover_letter || '';
      $('#cl-src', ov).textContent = r.source ? '(' + (r.source === 'ai' ? 'written with AI' : 'built from your profile') + ')' : '';
      const w = $('#cl-warn', ov); w.innerHTML = '';
      (r.warnings || []).forEach(t => { const d = document.createElement('div'); d.className = 'warnbox'; d.textContent = t; w.append(d); });
      $('#cl-skills', ov).textContent = r.matched_skills?.length ? 'Skills it mentions: ' + r.matched_skills.join(', ') : '';
      $('#cl-copy', ov).disabled = $('#cl-dl', ov).disabled = !ta.value;
    } catch (e) { $('#cl-err', ov).textContent = e.message; }
    regen.disabled = false; ta.disabled = false;
  };
  ov.querySelectorAll('[data-tone]').forEach(b => b.onclick = () => {
    tone = b.dataset.tone; ov.querySelectorAll('[data-tone]').forEach(x => { x.classList.toggle('on', x === b); x.setAttribute('aria-pressed', x === b); }); gen();
  });
  $('#cl-regen', ov).onclick = gen;
  $('#cl-copy', ov).onclick = async () => { try { await navigator.clipboard.writeText($('#cl-text', ov).value); toast('Letter copied'); } catch { $('#cl-text', ov).select(); toast('Press Ctrl+C to copy the selected text.', true); } };
  $('#cl-dl', ov).onclick = () => {
    const safe = (job.company + '-' + job.title).replace(/[^\w]+/g, '-').slice(0, 60);
    try { saveBlob(new Blob([$('#cl-text', ov).value], { type: 'text/plain' }), 'cover-letter-' + safe + '.txt'); } catch (e) { toast(e.message, true); }
  };
  gen();
}

async function resumeTipsModal(job) {
  const ov = modal(`<h2>Resume tips</h2><p class="muted small">${esc(job.title)} at ${esc(job.company)}</p><div id="rt"><div class="skel" style="height:120px"></div></div>
    <div class="row" style="justify-content:flex-end"><button data-close>Close</button></div>`, 'wide');
  try {
    const r = await api(`/me/jobs/${job.id}/resume-tips`);
    const chip = (k, cls) => `<span class="chip ${cls}${k.priority === 'high' ? ' hi' : ''}" title="${esc((k.priority || '') + (k.found_in ? ', found in ' + k.found_in : ''))}">${esc(k.keyword)}</span>`;
    const list = (title, arr) => arr?.length ? `<div class="section"><h3>${title}</h3><ul style="margin:6px 0 0;padding-left:20px">${arr.map(s => `<li>${esc(typeof s === 'string' ? s : JSON.stringify(s))}</li>`).join('')}</ul></div>` : '';
    $('#rt', ov).innerHTML = `<div class="row" style="gap:18px;margin:8px 0 14px">${gauge(r.score)}<div><b style="font-size:16px">${esc(r.verdict || '')}</b><div class="small muted">How well your resume covers what this job asks for.</div></div></div>
      <h3>Already on your resume</h3><div style="margin-top:8px">${(r.matched || []).map(k => chip(k, 'ok')).join('') || '<span class="muted small">Nothing matched yet.</span>'}</div>
      <h3 style="margin-top:12px">Missing from your resume</h3><div style="margin-top:8px">${(r.missing || []).map(k => chip(k, 'bad')).join('') || '<span class="muted small">Nothing important is missing.</span>'}</div>
      ${r.add_to_skills?.length ? `<div class="section"><h3>Add to your skills (if true for you)</h3><div style="margin-top:8px">${r.add_to_skills.map(k => `<span class="chip">${esc(typeof k === 'string' ? k : k.keyword)}</span>`).join('')}</div></div>` : ''}
      ${r.title && r.title.closest_yours ? `<div class="section"><h3>Job title</h3><p style="margin:4px 0 0">Your closest title is <b>${esc(r.title.closest_yours)}</b> (${Math.round((+r.title.similarity || 0) * 100)}% similar to "${esc(r.title.job)}").</p></div>` : ''}
      ${r.experience && r.experience.required_years != null ? `<div class="section"><h3>Experience</h3><p style="margin:4px 0 0">The job asks for ${esc(r.experience.required_years)}+ years. ${r.experience.your_years != null ? 'Your profile shows ' + esc(r.experience.your_years) + '.' : 'Add your years of experience to your profile.'} ${r.experience.ok === true ? 'That is close enough.' : r.experience.ok === false ? 'There is a gap.' : ''}</p></div>` : ''}
      ${list('Suggestions', r.suggestions)}
      ${r.note ? `<p class="small muted" style="margin-top:12px">${esc(r.note)}</p>` : ''}`;
  } catch (e) { $('#rt', ov).innerHTML = `<div class="errbox" role="alert">${esc(e.message)}</div>`; }
}
