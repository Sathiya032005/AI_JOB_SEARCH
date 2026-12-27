/* ---------------- interview ---------------- */
const IV_KINDS = [['mixed', 'Mixed', 'A bit of everything'], ['technical', 'Technical', 'Skills from the job or your profile'], ['hr', 'HR', 'Motivation, teamwork, salary'],
  ['project', 'Projects', 'What you built and why'], ['aptitude', 'Aptitude', 'Multiple choice'], ['coding', 'Coding', 'Write or explain a solution']];
const ivKind = k => IV_KINDS.find(x => x[0] === k)?.[1] || nice(k);
const jobLine = j => j ? `${esc(j.title)} at ${esc(j.company)}` : 'General practice';

function feedbackHtml(f) {
  const part = [['Accuracy', f.accuracy], ['Communication', f.communication], ['Confident wording', f.confidence?.score]].filter(x => x[1] != null);
  return `<div class="row" style="gap:16px;margin-bottom:10px">${gauge(f.score, 'score')}<div><b>${f.correct === true ? 'Correct' : f.correct === false ? 'Not the right answer' : f.score >= 75 ? 'Strong answer' : f.score >= 50 ? 'Good start' : 'Needs more detail'}</b>${part.length ? '' : '<div class="small muted">Scored as right or wrong.</div>'}</div></div>
    ${barRows(part.map(([t, v]) => [t, v, clamp(v)]), 100)}
    ${arr(f.covered).length ? `<h3>You covered</h3><div class="chipset">${chips(f.covered, 'ok')}</div>` : ''}${arr(f.missing).length ? `<h3>You could add</h3><div class="chipset">${chips(f.missing, 'bad')}</div>` : ''}
    ${f.better_answer ? `<h3>A stronger answer</h3><p class="prewrap quote">${esc(f.better_answer)}</p>` : ''}
    ${arr(f.tips).length ? `<h3>Tips</h3>${bullets(f.tips)}` : ''}${arr(f.confidence?.notes).length ? `<h3>Wording</h3>${bullets(f.confidence.notes)}` : ''}
    ${f.ai_feedback ? `<h3>Comment from the AI model</h3><p class="prewrap quote">${esc(f.ai_feedback)}</p>` : ''}`;
}

PAGES.interview = async main => {
  const arg = state.appId || {};
  if (arg.session) return interviewSession(main, arg.session);
  if (arg.report) return interviewReport(main, arg.report);
  main.innerHTML = pageHead('Interview practice', 'Answer one question at a time and get feedback after each.') +
    `<div class="split"><form class="card" id="i-form"><h2>Start a practice interview</h2>
      <fieldset class="kinds"><legend>Kind of questions</legend>${IV_KINDS.map(([k, t, d], i) => `<label><input type="radio" name="kind" value="${k}" ${i ? '' : 'checked'}><span><b>${t}</b><small>${d}</small></span></label>`).join('')}</fieldset>
      <div class="grid2"><label class="f"><span>Job</span><select name="match_id"><option value="">No specific job</option></select></label>
      <label class="f"><span>Number of questions</span><select name="count">${[3, 6, 10, 15].map(n => `<option ${n === 6 ? 'selected' : ''}>${n}</option>`).join('')}</select></label></div>
      <div class="errbox" role="alert"></div><div class="row wrap end"><button type="button" id="i-prep">See likely questions</button><button class="primary">Start</button></div></form>
      <div id="i-prog"></div></div><div id="i-prepbox" aria-live="polite"></div><div id="i-list"></div>`;
  const f = $('#i-form', main), sel = f.match_id;
  if (arg.application_id) sel.innerHTML += `<option value="app" selected>${esc(arg.title)} at ${esc(arg.company)}</option>`;
  jobChoices().then(js => { const app = $('[value=app]', sel); sel.innerHTML = jobOptions(js, arg.match_id, 'No specific job'); if (app) { sel.options[0].after(app); sel.value = 'app'; } }).catch(() => {});
  f.onsubmit = e => {
    e.preventDefault(); const body = { kind: f.kind.value, count: +f.count.value };
    if (sel.value === 'app') body.application_id = arg.application_id; else if (sel.value) body.match_id = +sel.value;
    sendForm(f, e.submitter, async () => { const s = await api('/me/interviews', { method: 'POST', body }); if (main.isConnected) go('interview', { session: s.id }); });
  };
  $('#i-prep', main).onclick = () => {
    const box = $('#i-prepbox', main);
    part(box, '/me/interviews/prep' + (+sel.value ? '?match_id=' + sel.value : ''), 'Likely questions', p => {
      const sec = (t, l) => arr(l).length ? `<div><h3>${t}</h3>${bullets(l)}</div>` : '';
      box.innerHTML = `<div class="card"><h2 tabindex="-1">Prepare: ${p.job ? jobLine(p.job) : 'your target role'}</h2>${arr(p.likely_questions).length ? `<h3>Questions you may get</h3><ul class="plain">${p.likely_questions.map(x => `<li>${esc(x.text)}${x.why ? `<div class="small muted">${esc(x.why)}</div>` : ''}</li>`).join('')}</ul>` : ''}
        <div class="cols">${sec('Stories to have ready', p.star_prompts)}${sec('Questions to ask them', p.questions_to_ask)}${sec('Topics to study', p.study)}</div></div>`;
      $('h2', box).focus();
    });
  };
  part($('#i-prog', main), '/me/interviews/progress', 'Your progress', (p, el) => {
    const t = arr(p.trend);
    el.innerHTML = `<div class="card"><h2>Your progress</h2>${t.length ? `<p class="small muted">${plural(p.sessions, 'finished session')}. Average score per session.</p>${scoreChart(t, 'Interview scores over time')}
      ${Object.keys(p.by_type || {}).length ? `<h3>By type</h3>${barRows(Object.entries(p.by_type).map(([k, v]) => [ivKind(k), v, clamp(v)]), 100)}` : ''}${arr(p.weakest).length ? `<h3>Practise next</h3><div class="chipset">${chips(p.weakest, 'bad')}</div>` : ''}`
      : '<p class="muted">Finish one session to see your scores here.</p>'}</div>`;
  });
  part($('#i-list', main), '/me/interviews', 'Past sessions', (list, el) => {
    if (!arr(list).length) return;
    el.innerHTML = `<div class="card flush"><h2 class="cardtitle">Past sessions</h2><ul class="rows">${list.map(s => `<li class="row wrap"><span class="grow"><b>${jobLine(s.job)}</b><span class="small muted">${esc(ivKind(s.kind))}, ${esc(fmtDate(s.created_at))}, ${+s.answered} of ${+s.total} answered</span></span>
      ${s.finished && s.score != null ? `<span class="pill info">Score ${clamp(s.score)}</span>` : ''}<button data-o="${+s.id}">${s.finished ? 'Report' : 'Continue'}</button><button class="ghost danger" data-d="${+s.id}" aria-label="Delete this session">Delete</button></li>`).join('')}</ul></div>`;
    el.querySelectorAll('[data-o]').forEach(b => b.onclick = () => { const s = list.find(x => x.id === +b.dataset.o); go('interview', s.finished ? { report: s.id } : { session: s.id }); });
    el.querySelectorAll('[data-d]').forEach(b => b.onclick = () => askFirst('Delete this session?', 'Its answers and feedback are removed.', 'Delete', async () => { await api('/me/interviews/' + b.dataset.d, { method: 'DELETE' }); toast('Session deleted'); render(); }));
  });
};

async function interviewSession(main, id) {
  const s = await api('/me/interviews/' + id);
  if (!main.isConnected) return;
  if (s.finished || !s.question) return go('interview', { report: id });
  let q = s.question, answered = +s.answered;
  const ask = () => {
    const opts = arr(q.options);
    main.innerHTML = `<div class="page-head"><div><h1>${jobLine(s.job)}</h1><p class="muted">Question ${answered + 1} of ${+s.total}</p></div><button data-end>End now</button></div>
      <div class="strength" role="progressbar" aria-label="Progress" aria-valuemin="0" aria-valuemax="${+s.total}" aria-valuenow="${answered}"><i style="width:${answered / s.total * 100}%"></i></div>
      <form class="card" style="margin-top:16px"><span class="pill info">${esc(ivKind(q.type))}</span><h2 class="question" id="i-q" tabindex="-1">${esc(q.text)}</h2>
        ${q.hint ? `<details><summary>Show a hint</summary><p class="muted">${esc(q.hint)}</p></details>` : ''}
        ${opts.length ? `<div class="opts" role="radiogroup" aria-labelledby="i-q">${opts.map(o => `<label><input type="radio" name="a" value="${esc(o)}" required> ${esc(o)}</label>`).join('')}</div>`
          : `<textarea name="a" class="${q.type === 'coding' ? 'code' : ''}" rows="9" maxlength="8000" required aria-labelledby="i-q" placeholder="${q.type === 'coding' ? 'Write code, or explain your approach' : 'Answer as you would say it out loud'}"></textarea>${q.type === 'coding' ? '' : speakRow('Speak')}`}
        <div class="errbox" role="alert"></div><div class="row wrap end"><button class="primary">Submit answer</button></div></form><div id="i-fb" aria-live="polite"></div>`;
    $('#i-q', main).focus({ preventScroll: true });
    const f = $('form', main), quiet = bindSpeak(f, q.text); f.oninput = () => { state.dirty = true; };
    f.onsubmit = e => {
      e.preventDefault(); const btn = e.submitter; quiet();
      sendForm(f, btn, async () => {
        const r = await api(`/me/interviews/${id}/answer`, { method: 'POST', body: { index: q.index, answer: f.elements.a.value } });
        if (!main.isConnected) return;
        state.dirty = false; answered++; f.querySelectorAll('input,textarea').forEach(x => x.disabled = true); btn.hidden = true;
        const last = r.finished || !r.next;
        const box = $('#i-fb', main), show = () => box.scrollIntoView({ block: 'nearest', behavior: reduced() ? 'auto' : 'smooth' });
        const feedback = (fb, note = '') => {
          box.innerHTML = `<div class="card"><h2 style="margin-bottom:12px">Feedback</h2>${note ? `<p>${esc(note)}</p>` : ''}${feedbackHtml(fb || {})}<div class="row wrap end section"><button class="primary" data-next>${last ? 'See the report' : 'Next question'}</button></div></div>`;
          const n = $('[data-next]', main); n.focus({ preventScroll: true }); show();
          n.onclick = () => { if (last) go('interview', { report: id }); else { q = r.next; ask(); scrollTo(0, 0); } };
        };
        if (!r.follow_up) return feedback(r.feedback);
        // As in a real interview, the follow-up comes before any feedback.
        f.querySelectorAll('.speak button').forEach(x => x.disabled = true);
        box.innerHTML = `<form class="card follow"><h2 tabindex="-1" id="i-fq">${esc(r.follow_up)}</h2><textarea name="more" rows="4" maxlength="8000" required aria-labelledby="i-fq"></textarea>${speakRow('Speak')}<div class="errbox" role="alert"></div>
          <div class="row wrap end"><button type="button" data-skip>Skip to feedback</button><button class="primary">Answer</button></div></form>`;
        const g = $('form', box), hush = bindSpeak(g, r.follow_up); $('h2', g).focus({ preventScroll: true }); show();
        $('[data-skip]', g).onclick = () => { hush(); state.dirty = false; feedback(r.feedback); };
        g.oninput = () => { state.dirty = true; };
        g.onsubmit = ev => { ev.preventDefault(); hush(); sendForm(g, ev.submitter, async () => {
          const x = await api(`/me/interviews/${id}/follow-up`, { method: 'POST', body: { index: q.index, answer: g.elements.more.value } }); state.dirty = false;
          if (main.isConnected) feedback(x.feedback, x.feedback.score > x.before ? `Your follow-up raised the score from ${clamp(x.before)} to ${clamp(x.feedback.score)}.` : 'Your follow-up did not change the score.'); }); };
      });
    };
    $('[data-end]', main).onclick = () => askFirst('End this interview?', 'You get a report on the questions you answered so far.', 'End and see report', async () => { await api(`/me/interviews/${id}/finish`, { method: 'POST' }); state.dirty = false; go('interview', { report: id }); });
  };
  ask();
}

/* Buttons to hear a question and to speak the answer (see core/speech.js). */
const speakRow = label => `<div class="row wrap speak"><button type="button" data-mic>${label}</button><button type="button" data-hear ${speech.canRead ? '' : 'hidden'}>Read the question aloud</button><label class="check small" ${speech.canRead ? '' : 'hidden'}><input type="checkbox" data-auto ${localStorage.getItem('readAloud') ? 'checked' : ''}><span>Always read aloud</span></label><span class="small muted" data-mics role="status"></span></div>`;
function bindSpeak(form, question) {
  const mic = $('[data-mic]', form); if (!mic) return () => speech.hush();
  const stop = micButton(mic, $('textarea', form), $('[data-mics]', form)), auto = $('[data-auto]', form);
  $('[data-hear]', form).onclick = () => { stop(); speech.read(question); };
  auto.onchange = () => { auto.checked ? localStorage.setItem('readAloud', '1') : localStorage.removeItem('readAloud'); if (auto.checked) speech.read(question); else speech.hush(); };
  if (auto.checked) speech.read(question);
  return () => { stop(); speech.hush(); };
}

async function interviewReport(main, id) {
  const r = await api(`/me/interviews/${id}/report`), types = Object.entries(r.by_type || {});
  main.innerHTML = `<button class="linkish" data-back>Back to practice</button><div class="page-head" style="margin-top:8px"><div><h1>Interview report</h1><p class="muted">${jobLine(r.job)}, ${esc(ivKind(r.kind).toLowerCase())} questions, ${+r.answered} of ${+r.total} answered</p></div><button class="primary" data-back>Practise again</button></div>
    <div class="dgrid"><div class="card"><div class="row" style="gap:18px">${r.score == null ? '' : gauge(r.score, 'score', 'lg')}<div class="grow">${types.length ? barRows(types.map(([k, v]) => [ivKind(k), v, clamp(v)]), 100) : '<p class="muted">You have not answered any question in this session.</p>'}</div></div>${r.note ? `<p class="small muted">${esc(r.note)}</p>` : ''}</div>
      <div class="card">${arr(r.strengths).length ? `<h2>What went well</h2>${bullets(r.strengths)}` : ''}${arr(r.improve).length ? `<h2>Work on this</h2>${bullets(r.improve)}` : ''}${arr(r.strengths).length || arr(r.improve).length ? '' : '<p class="muted">Answer more questions to see your strengths here.</p>'}</div></div>
    ${arr(r.items).length ? `<div class="card flush" style="margin-top:16px"><h2 class="cardtitle">Your answers</h2>${r.items.map(x => `<details class="qa"><summary><span class="grow">${esc(typeof x.question === 'string' ? x.question : x.question?.text)}</span><span class="pill">${clamp(x.feedback?.score)}</span></summary><h3>Your answer</h3><p class="prewrap quote">${esc(x.answer) || 'No answer'}</p>${x.follow_up ? `<h3>${esc(x.follow_up.question)}</h3><p class="prewrap quote">${esc(x.follow_up.answer)}</p>` : ''}${feedbackHtml(x.feedback || {})}</details>`).join('')}</div>` : ''}`;
  main.querySelectorAll('[data-back]').forEach(b => b.onclick = () => go('interview'));
}
