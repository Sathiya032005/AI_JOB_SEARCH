/* ---------------- practice ---------------- */
const starRow = (n, max = 3) => `<span class="stars" role="img" aria-label="${plural(+n, 'star')} of ${max}">${Array.from({ length: max }, (_, i) => icon('star', i < n ? 'on' : '')).join('')}</span>`;
const ROUND = { gym: r => `Level ${+r.level}`, check: r => r.stage ? 'Check: ' + r.stage : 'Stage check', aptitude: r => 'Aptitude: ' + ({ mixed: 'mixed', quant: 'quantitative', reasoning: 'reasoning', verbal: 'verbal', data: 'data reading' }[r.topic] || 'mixed') };
const roundName = r => (ROUND[r.kind] || ROUND.aptitude)(r);
const clockText = s => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;

PAGES.practice = async main => {
  const arg = state.appId || {};
  if (arg.round) return practiceRound(main, arg.round, arg.back);
  const d = await api('/me/practice');
  if (!main.isConnected) return;
  const seasons = [...new Set(d.levels.map(l => l.season))], next = +d.next_level, now = d.levels[next - 1];
  const level = l => `<li><button class="lvl ${l.stars ? 'won' : ''} ${l.level === next && !l.stars ? 'next' : ''}" data-level="${+l.level}" ${l.open ? '' : 'disabled'} aria-label="Level ${+l.level}, ${l.open ? plural(+l.stars, 'star') : 'locked'}"><b>${+l.level}</b>${l.open ? starRow(l.stars) : icon('lock', 's')}</button></li>`;
  const measured = d.sections.filter(s => s.asked);
  main.innerHTML = pageHead('Practice', 'Short, timed rounds. The clock keeps running if you leave the page.') +
    `${d.running ? `<div class="card row wrap spread"><span><b>A round is still running:</b> ${esc(roundName(d.running))}</span><button class="primary" data-resume="${+d.running.id}">Continue</button></div>` : ''}
    <div class="dgrid gap"><div class="card"><h2>Interview gym</h2><p class="muted">${now.stars ? 'Every level is open. Replay any level for more stars.' : `Next is level ${next}, ${esc(now.season)}. Six questions${arr(d.skills).length ? ', half of them on your skills: ' + esc(d.skills.slice(0, 4).join(', ')) : ''}.`}</p>
        <button class="primary" data-level="${next}">Play level ${next}</button><p class="small muted">${+d.stars} of ${plural(+d.max_stars, 'star')}. Half right earns one star, 75% two, all right three.</p></div>
      <div class="card"><h2>${d.streak ? plural(+d.streak, 'day') + ' in a row' : 'Start a streak'}</h2><ol class="week">${d.week.map(w => `<li class="${w.done ? 'on' : ''}"><span aria-hidden="true">${w.done ? icon('check', 's') : ''}</span><small>${esc(toDate(w.date).toLocaleDateString(undefined, { weekday: 'short' }))}<span class="sr">${w.done ? ' practised' : ' not practised'}</span></small></li>`).join('')}</ol>
        <p class="small muted">${d.practised_today ? 'Today counts already.' : d.streak ? 'Practise today to keep it going.' : 'One round or practice interview a day counts.'} Longest so far: ${plural(+d.longest_streak, 'day')}.</p></div></div>
    <div class="card gym">${seasons.map(s => `<h3>${esc(s)}</h3><ol class="lvls">${d.levels.filter(l => l.season === s).map(level).join('')}</ol>`).join('')}</div>
    <div class="dgrid gap"><form class="card" id="p-form"><h2>Aptitude round</h2><p class="muted">One minute per question, as in most company tests.</p>
        <label class="f"><span>Section</span><select name="section">${d.sections_available.map(s => `<option value="${esc(s.key)}">${esc(s.name)}</option>`).join('')}</select></label>
        <div class="grid2"><label class="f"><span>Questions</span><select name="count">${[5, 10, 20, 30].map(n => `<option ${n === 10 ? 'selected' : ''}>${n}</option>`).join('')}</select></label>
        <label class="f"><span>Difficulty</span><select name="difficulty">${['Easy', 'Medium', 'Hard', 'Very hard'].map((t, i) => `<option value="${i + 1}" ${i === 1 ? 'selected' : ''}>${t}</option>`).join('')}</select></label></div>
        <div class="errbox" role="alert"></div><div class="row end"><button class="primary">Start round</button></div></form>
      <div class="card"><h2>Your accuracy</h2>${measured.length ? barRows(measured.map(s => [s.name, s.percent, `${clamp(s.percent)}%`]), 100) + (arr(d.weakest).length ? `<h3>Practise next</h3><div class="chipset">${chips(d.weakest.map(w => `${w.topic} ${clamp(w.percent)}%`), 'bad')}</div>` : '') : '<p class="muted">Finish a round to see how you do in each section.</p>'}</div></div>
    <div class="card"><h2>Badges</h2><ul class="badges">${d.badges.map(b => `<li class="${b.earned ? 'on' : ''}"><b>${esc(b.name)}</b><span class="small muted">${esc(b.how)}</span>${b.earned ? '<span class="pill ok">Earned</span>' : `<span class="small">${+b.have} of ${+b.need}</span>`}</li>`).join('')}</ul></div>
    ${arr(d.recent).length ? `<div class="card flush"><h2 class="cardtitle">Recent rounds</h2><ul class="rows">${d.recent.map(r => `<li class="row wrap"><span class="grow"><b>${esc(roundName(r))}</b><span class="small muted">${esc(fmtTime(r.finished_at))}</span></span><span>${+r.correct} of ${+r.total} right</span><button data-resume="${+r.id}">Review</button></li>`).join('')}</ul></div>` : ''}`;
  main.querySelectorAll('[data-level]').forEach(b => b.onclick = () => busy(b, () => startRound({ kind: 'gym', level: +b.dataset.level })));
  main.querySelectorAll('[data-resume]').forEach(b => b.onclick = () => go('practice', { round: +b.dataset.resume }));
  $('#p-form', main).onsubmit = e => { e.preventDefault(); const f = e.target; sendForm(f, e.submitter, () => startRound({ kind: 'aptitude', section: f.section.value, count: +f.count.value, difficulty: +f.difficulty.value })); };
};
async function startRound(body, back) { const r = await api('/me/practice', { method: 'POST', body }); go('practice', { round: r.id, back }); }

async function practiceRound(main, id, back) {
  const r = await api('/me/practice/' + id);
  if (!main.isConnected) return;
  if (r.finished) return roundResult(main, r, back);
  const answers = [...r.answers], ends = Date.now() + r.seconds_left * 1000; let at = Math.max(0, answers.findIndex(a => a == null)), over = false, saving = Promise.resolve();
  main.innerHTML = `<div class="page-head"><div><h1>${esc(roundName(r))}</h1><p class="muted" id="q-n"></p></div><div class="clock" id="q-t" role="timer"></div></div><div class="qnav" role="group" aria-label="Questions"></div><form class="card" id="q-box"></form><p class="sr" aria-live="assertive" id="q-say"></p>`;
  const finish = async () => { if (over) return; over = true; clearInterval(tick); try { await saving; roundResult(main, await api(`/me/practice/${id}/finish`, { method: 'POST' }), back); } catch (e) { over = false; toast(e.message, true); } };
  const nav = () => {
    $('#q-n', main).textContent = `Question ${at + 1} of ${r.total}`;
    $('.qnav', main).innerHTML = answers.map((a, i) => `<button data-q="${i}" class="${i === at ? 'on' : ''} ${a != null ? 'filled' : ''}" aria-label="Question ${i + 1}, ${a != null ? 'answered' : 'not answered'}" ${i === at ? 'aria-current="true"' : ''}>${i + 1}</button>`).join('');
    main.querySelectorAll('[data-q]').forEach(b => b.onclick = () => { at = +b.dataset.q; ask(); });
  };
  const ask = () => {
    const q = r.questions[at], last = at === r.total - 1; nav();
    $('#q-box', main).innerHTML = `<span class="pill info">${esc(q.topic)}</span><h2 class="question prewrap" id="q-q" tabindex="-1">${esc(q.text)}</h2>
      <div class="opts" role="radiogroup" aria-labelledby="q-q">${q.options.map(o => `<label><input type="radio" name="a" value="${esc(o)}" ${answers[at] === o ? 'checked' : ''}> ${esc(o)}</label>`).join('')}</div>
      <div class="row wrap spread"><button type="button" data-prev ${at ? '' : 'disabled'}>Back</button><div class="row wrap">${last ? '' : '<button type="button" class="ghost" data-end>Finish now</button>'}<button class="primary">${last ? 'Finish' : 'Next'}</button></div></div>`;
    $('#q-q', main).focus({ preventScroll: true });
    main.querySelectorAll('[name=a]').forEach(x => x.onchange = () => {
      const i = at, choice = x.value; answers[i] = choice; nav();
      // Answers are sent one after another, so the last choice for a question is the one that stays.
      saving = saving.then(() => api(`/me/practice/${id}/answer`, { method: 'POST', body: { index: i, choice } })).then(s => { if (s.finished) finish(); }).catch(e => { answers[i] = null; if (main.isConnected && !over) { nav(); toast('That answer was not saved. ' + e.message, true); } });
    });
    $('[data-prev]', main).onclick = () => { at--; ask(); };
    const end = $('[data-end]', main); if (end) end.onclick = leave;
  };
  const leave = () => { const open = answers.filter(a => a == null).length; open ? askFirst('Finish now?', `${plural(open, 'question')} without an answer will count as wrong.`, 'Finish', finish) : finish(); };
  $('#q-box', main).onsubmit = e => { e.preventDefault(); if (at === r.total - 1) leave(); else { at++; ask(); } };
  const show = () => {
    if (!main.isConnected) return clearInterval(tick);
    const s = Math.max(0, Math.round((ends - Date.now()) / 1000)), t = $('#q-t', main);
    if (t) { t.textContent = clockText(s); t.classList.toggle('low', s <= 30); t.setAttribute('aria-label', `${s} seconds left`); }
    if (s === 30) $('#q-say', main).textContent = '30 seconds left';
    if (s === 0) finish();
  };
  const tick = setInterval(show, 500); show(); ask();
}

function roundResult(main, r, back) {
  if (!main.isConnected) return;
  const gym = r.kind === 'gym', check = r.kind === 'check', won = gym && r.stars > 0;
  const say = gym ? (won ? (r.level < 40 ? `Level ${r.level + 1} is open.` : 'That was the last level.') : 'Get half of the questions right to open the next level.')
    : check ? (r.passed ? 'You know this stage well. Mark its topics as done if you agree.' : 'Aim for 80%. Read the explanations, then try again.') : 'Read the explanations for the ones you missed.';
  main.innerHTML = `<div class="page-head"><div><h1>${esc(roundName(r))}</h1><p class="muted">${+r.correct} of ${+r.total} right in ${clockText(+r.used)}</p></div></div>
    <div class="card row wrap" style="gap:18px">${gauge(r.percent, 'right', 'lg')}<div class="grow">${gym ? `<div class="bigstars">${starRow(r.stars)}</div>` : ''}<p style="margin:0">${esc(say)}</p></div>
      <div class="row wrap">${back ? '<button data-return>Go back</button>' : '<button data-all>All practice</button>'}<button class="${won || r.passed ? '' : 'primary'}" data-again>Try again</button>${won && r.level < 40 ? `<button class="primary" data-next>Play level ${+r.level + 1}</button>` : ''}</div></div>
    <div class="card flush"><h2 class="cardtitle">Questions and answers</h2>${r.items.map((q, i) => `<details class="qa" ${q.ok ? '' : 'open'}><summary><span class="grow">${i + 1}. ${esc(q.text.length > 110 ? q.text.slice(0, 107) + '…' : q.text)}</span><span class="pill ${q.ok ? 'ok' : 'bad'}">${q.ok ? 'Right' : q.chosen == null ? 'Skipped' : 'Wrong'}</span></summary>
      ${q.text.length > 110 ? `<p class="prewrap">${esc(q.text)}</p>` : ''}${q.chosen != null && !q.ok ? `<p>Your answer: <b class="badtext">${esc(q.chosen)}</b></p>` : ''}<p>Right answer: <b class="good">${esc(q.correct)}</b></p><p class="muted">${esc(q.why)}</p></details>`).join('')}</div>`;
  scrollTo(0, 0); $('#main')?.focus({ preventScroll: true });
  const on = (s, fn) => { const b = $(s, main); if (b) b.onclick = () => fn(b); };
  on('[data-all]', () => go('practice')); on('[data-return]', () => go(...back));
  on('[data-next]', b => busy(b, () => startRound({ kind: 'gym', level: r.level + 1 }, back)));
  on('[data-again]', b => check ? startCheck(b, r.topic, back) : busy(b, () => startRound(gym ? { kind: 'gym', level: r.level } : { kind: 'aptitude', section: r.topic || 'mixed', count: Math.max(5, r.total), difficulty: r.level || 2 }, back)));
  if (r.stars === 3 || r.passed) confetti($('.gauge', main));
}
