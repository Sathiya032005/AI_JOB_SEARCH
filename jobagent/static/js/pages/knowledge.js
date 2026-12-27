/* ---------------- knowledge ---------------- */
PAGES.knowledge = async main => {
  const K = state.know = state.know || { q: '', category: '' };
  const p = new URLSearchParams(Object.entries(K).filter(([, v]) => v)), d = await api('/me/knowledge' + (String(p) ? '?' + p : '')), docs = arr(d.documents), guides = arr(d.guides);
  const cats = state.knowCats = [...new Set([...(state.knowCats || []), ...docs.map(x => x.category), ...guides.map(x => x.category)].filter(Boolean))].sort();
  main.innerHTML = pageHead('Knowledge', 'Career guides and your own files. The assistant reads them when it answers you.', '<button id="k-note">Write a note</button><button class="primary" id="k-up">Upload a file</button>') +
    `<form class="row wrap toolrow" id="k-form"><input type="search" name="q" aria-label="Search guides and documents" placeholder="Search guides and documents" value="${esc(K.q)}"><select name="category" aria-label="Category"><option value="">All categories</option>${cats.map(c => `<option ${c === K.category ? 'selected' : ''}>${esc(c)}</option>`).join('')}</select><button>Search</button></form>
    <h2 class="sec">Your documents</h2>${docs.length ? `<div class="card flush"><ul class="rows">${docs.map(x => `<li class="row wrap"><span class="grow"><b>${esc(x.title)}</b><span class="small muted">${esc(nice(x.category))}, added ${esc(fmtDate(x.created_at))}${x.published_on ? ', published ' + esc(fmtDate(x.published_on)) : ''}</span>${arr(x.tags).length ? `<span class="tags">${x.tags.map(t => `<span class="tag">${esc(t)}</span>`).join('')}</span>` : ''}</span>
        ${extLink(x.source_url, 'Source', 'btn')}<button data-view="${+x.id}">Read</button><button class="ghost danger" data-del="${+x.id}">Delete</button></li>`).join('')}</ul></div>` : `<div class="card"><p class="muted">${K.q || K.category ? 'None of your documents match.' : 'Add course notes, job adverts or company research. Only you can see them.'}</p></div>`}
    <h2 class="sec">Guides</h2>${guides.length ? `<div class="card flush">${guides.map(g => `<details class="qa" ${K.q && guides.length < 3 ? 'open' : ''}><summary><span class="grow">${esc(g.title)}</span><span class="small muted">${esc(g.category)}</span></summary>${String(g.text ?? '').split('\n').map(t => `<p>${esc(t)}</p>`).join('')}</details>`).join('')}</div>` : '<div class="card"><p class="muted">No guide matches that search.</p></div>'}`;
  $('#k-form', main).onsubmit = e => { e.preventDefault(); K.q = e.target.q.value.trim(); K.category = e.target.category.value; render(); };
  $('#k-form', main).category.onchange = () => $('#k-form', main).requestSubmit();
  main.querySelectorAll('[data-del]').forEach(b => b.onclick = () => askFirst('Delete this document?', 'The assistant will no longer use it.', 'Delete', async () => { await api('/me/knowledge/' + b.dataset.del, { method: 'DELETE' }); toast('Document deleted'); render(); }));
  main.querySelectorAll('[data-view]').forEach(b => b.onclick = () => busy(b, async () => { const x = await api('/me/knowledge/' + b.dataset.view); modal(`<h2>${esc(x.title)}</h2><p class="prewrap reader" tabindex="0">${esc(x.text)}</p><div class="row wrap end"><button data-close>Close</button></div>`, 'wide'); }));
  const add = file => {
    const ov = modal(`<h2>${file ? 'Upload a file' : 'Write a note'}</h2><form>${file ? '<label class="f"><span>File (PDF, Word .docx, Markdown or text)</span><input type="file" name="file" required accept=".pdf,.docx,.md,.txt"></label>' : ''}
      <label class="f"><span>Title${file ? ' (optional, the file name is used)' : ''}</span><input name="title" maxlength="200" ${file ? '' : 'required'}></label>${file ? '' : '<label class="f"><span>Text</span><textarea name="text" rows="8" required maxlength="200000"></textarea></label>'}
      <div class="grid2"><label class="f"><span>Category (optional)</span><input name="category" maxlength="40" list="k-cats" placeholder="notes"></label><label class="f"><span>Tags (optional, separated by commas)</span><input name="tags"></label>
      <label class="f"><span>Source link (optional)</span><input name="source_url" type="url" maxlength="2000" placeholder="https://"></label><label class="f"><span>Published on (optional)</span><input name="published_on" type="date"></label></div>
      <datalist id="k-cats">${cats.map(c => `<option value="${esc(c)}">`).join('')}</datalist><div class="errbox" role="alert"></div><div class="row wrap end"><button type="button" data-close>Cancel</button><button class="primary">${file ? 'Upload' : 'Save note'}</button></div></form>`, 'wide');
    $('form', ov).onsubmit = e => {
      e.preventDefault(); const fd = new FormData(e.target); for (const [k, v] of [...fd]) if (v === '') fd.delete(k);
      const body = file ? fd : { ...Object.fromEntries(fd), tags: commas(fd.get('tags') || '') };
      sendForm(e.target, e.submitter, async () => { await api('/me/knowledge', { method: 'POST', body }); ov.close(); toast(file ? 'File added' : 'Note saved'); if (state.page === 'knowledge') render(); });
    };
  };
  $('#k-note', main).onclick = () => add(false); $('#k-up', main).onclick = () => add(true);
};
