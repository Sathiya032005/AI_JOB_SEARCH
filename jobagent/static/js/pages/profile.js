/* ---------------- profile ---------------- */
async function pageProfile(main) {
  const [{ profile: p }, resumes] = await Promise.all([api('/me/profile'), api('/me/resumes')]);
  const fields = [['full_name', 'Full legal name'], ['email', 'Email', 'email'], ['phone', 'Phone', 'tel'], ['location', 'Current location'],
    ['linkedin_url', 'LinkedIn URL', 'url'], ['github_url', 'GitHub URL', 'url'], ['portfolio_url', 'Portfolio URL', 'url'], ['years_experience', 'Years of experience', 'number'],
    ['education_summary', 'Highest education']];
  const found = state.parsed || {};
  const val = k => { const v = p[k] ?? found[k] ?? ''; return Array.isArray(v) ? v.join(', ') : v; };
  main.innerHTML = `
    <div class="page-head"><div><h1>Profile</h1><p class="muted">Used to fill applications automatically. JobPilot never makes up details you haven't given.</p></div></div>
    <div class="card"><h2>Resume</h2>
      <label class="drop" style="display:block;margin-top:12px"><input type="file" id="rf" accept=".pdf,.doc,.docx" hidden>
        <b>Upload a resume</b><div class="muted small">PDF or Word</div></label>
      ${resumes.length ? `<div style="margin-top:12px">${resumes.map(r => `<div class="row" style="padding:6px 0">${icon('documents')}${esc(r.name)}</div>`).join('')}</div>` : ''}
    </div>
    ${state.parsed ? `<div class="card" style="background:var(--accent-soft);border-color:transparent"><b>Read from your resume.</b> Check the details below, then press Save profile. Fields you had already filled were kept.</div>` : ''}
    <form class="card" id="pf"><h2 style="margin-bottom:14px">Your details</h2>
      <div class="grid2">${fields.map(([k, l, t]) => `<label class="f"><span>${l}</span><input name="${k}" type="${t || 'text'}" value="${esc(val(k))}" ${t === 'number' ? 'step="any"' : ''}></label>`).join('')}</div>
      <label class="f"><span>Job titles to search for (comma separated)</span><input name="job_titles" value="${esc(val('job_titles'))}" placeholder="e.g. Python Developer, Data Analyst"></label>
      <label class="f"><span>Skills (comma separated)</span><input name="skills" value="${esc(val('skills'))}"></label>
      <label class="f"><span>Work experience</span><textarea name="experience" rows="3">${esc(val('experience'))}</textarea></label>
      <label class="f"><span>Projects</span><textarea name="projects" rows="2">${esc(val('projects'))}</textarea></label>
      <label class="f"><span>Certifications</span><input name="certifications" value="${esc(val('certifications'))}"></label>
      <div class="row" style="justify-content:flex-end"><button class="primary">Save profile</button></div>
    </form>`;
  $('#rf').onchange = async e => {
    const f = e.target.files[0]; if (!f) return;
    const fd = new FormData(); fd.append('file', f);
    try {
      const r = await api('/me/resume', { method: 'POST', body: fd });
      state.parsed = r.warning ? null : r.parsed;
      toast(r.warning || 'Resume read. Check your details and save.', !!r.warning);
      render();
    } catch (err) { toast(err.message, true); }
  };
  $('#pf').onsubmit = async e => {
    e.preventDefault();
    const d = Object.fromEntries([...new FormData(e.target)].filter(([, v]) => v.trim()));
    for (const k of ['skills', 'job_titles']) if (d[k]) d[k] = d[k].split(',').map(s => s.trim()).filter(Boolean);
    if (d.full_name) { const parts = d.full_name.trim().split(/\s+/); d.first_name = parts[0]; if (parts.length > 1) d.last_name = parts.slice(1).join(' '); }
    d.education = d.education_summary;
    await busy(e.submitter, async () => { await api('/me/profile', { method: 'PUT', body: d }); state.parsed = null; toast('Profile saved'); go('jobs'); });
  };
}
