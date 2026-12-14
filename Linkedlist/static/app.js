const $ = s => document.querySelector(s);
const api = (u, m = 'GET', b) => fetch(u, { method: m, headers: { 'Content-Type': 'application/json' }, body: b && JSON.stringify(b) }).then(r => r.json());
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const SLIDES = ['Dish', 'Overview', 'Ingredients', 'Procedure'];
const names = d => [...SLIDES, ...(d.extra || []).map(x => x.title || 'Untitled slide')];
let S = { dishes: [], cur: null, slide: 0, edit: false, draft: null, q: '' };

function ph(name) { // generated placeholder when no image is uploaded
  let h = 0; for (const c of name) h = (h * 31 + c.charCodeAt(0)) % 40;
  const svg = `<svg xmlns='http://www.w3.org/2000/svg' width='600' height='400'><defs><linearGradient id='g' x1='0' y1='0' x2='1' y2='1'><stop stop-color='hsl(${h + 5},80%,48%)'/><stop offset='1' stop-color='hsl(${h + 30},90%,58%)'/></linearGradient></defs><rect width='600' height='400' fill='url(#g)'/><text x='300' y='225' font-size='120' text-anchor='middle'>🌶️</text></svg>`;
  return 'data:image/svg+xml;utf8,' + encodeURIComponent(svg);
}
const img = d => d.image || ph(d.name);
const icons = () => { try { window.lucide && lucide.createIcons(); } catch (e) { console.warn('Icons unavailable', e); } };

async function loadList() { S.dishes = await api('/api/dishes'); renderSide(); }
async function select(id) {
  S.cur = await api('/api/dishes/' + id); S.slide = 0; S.edit = false; S.draft = null;
  renderSide(); renderAll();
}

function renderSide() {
  const q = S.q.toLowerCase(), hit = d => d.name.toLowerCase().includes(q);
  const li = (d, rev) => `<li class="${S.cur?.id === d.id ? 'on' : ''}" data-id="${d.id}"><img src="${img(d)}" alt=""><span class="nm">${esc(d.name)}</span>${rev ? `<span class="acts"><button class="icon" title="Rename" data-ren="${d.id}"><i data-lucide="pencil"></i></button><button class="icon" title="Delete" data-del="${d.id}"><i data-lucide="trash-2"></i></button></span>` : `<span class="acts"><button class="icon" title="Delete" data-del="${d.id}"><i data-lucide="trash-2"></i></button></span>`}</li>`;
  const o = S.dishes.filter(d => d.kind === 'original' && hit(d)), r = S.dishes.filter(d => d.kind === 'revised' && hit(d));
  $('#originals').innerHTML = o.map(d => li(d, false)).join('') || '<li class="empty">No dishes match.</li>';
  $('#revised').innerHTML = r.map(d => li(d, true)).join('') || '<li class="empty">Open a dish and choose “Revise” to make your own version.</li>';
  icons();
}

function view() { return S.edit ? S.draft : S.cur; }

function slideHTML(d, i, edit) {
  if (i === 0) return edit ? `<h3>Dish</h3>
    <div class="upload"><img src="${img(d)}" alt=""><label class="btn"><i data-lucide="image-up"></i>Upload or replace image<input type="file" accept="image/*" id="file" hidden></label></div>
    <label>Dish name</label><input class="fld" data-f="name" value="${esc(d.name)}">
    <label>Tagline</label><input class="fld" data-f="tagline" value="${esc(d.tagline)}">`
    : `<div class="hero"><img class="big" src="${img(d)}" alt="${esc(d.name)}"><h1>${esc(d.name)}</h1><p class="tag">${esc(d.tagline)}</p></div>`;
  if (i === 1) return edit ? `<h3>Overview</h3><label>Description, background and notable traits</label><textarea class="fld" data-f="overview">${esc(d.overview)}</textarea>
    ${d.kind === 'revised' ? `<label>My twist: describe your modifications</label><textarea class="fld" data-f="note">${esc(d.note)}</textarea>` : ''}`
    : `<h3>Overview</h3><p class="lead">${esc(d.overview)}</p>${d.note ? `<div class="note"><b>My twist</b><br>${esc(d.note)}</div>` : ''}`;
  if (i === 2) return edit ? `<h3>Ingredients</h3>${d.ingredients.map((x, k) => `<div class="row"><input class="q" placeholder="Qty" data-ing="${k}" data-p="0" value="${esc(x[0])}"><input placeholder="Ingredient" data-ing="${k}" data-p="1" value="${esc(x[1])}">${mvBtns('ingredients', k)}</div>`).join('')}<button class="btn" onclick="addRow('ingredients')"><i data-lucide="plus"></i>Add ingredient</button>`
    : `<h3>Ingredients</h3><ul class="ing">${d.ingredients.map(x => `<li><b>${esc(x[0])}</b><span>${esc(x[1])}</span></li>`).join('')}</ul>`;
  if (i >= 4) return extraHTML(d, i - 4, edit);
  return edit ? `<h3>Procedure</h3>${d.steps.map((x, k) => `<div class="row"><textarea data-step="${k}">${esc(x)}</textarea>${mvBtns('steps', k)}</div>`).join('')}<button class="btn" onclick="addRow('steps')"><i data-lucide="plus"></i>Add step</button>`
    : `<h3>Procedure</h3><ol class="steps">${d.steps.map(x => `<li>${esc(x)}</li>`).join('')}</ol>`;
}
const mvBtns = (k, i) => `<button class="icon" title="Move up" onclick="mv('${k}',${i},-1)"><i data-lucide="arrow-up"></i></button><button class="icon" title="Move down" onclick="mv('${k}',${i},1)"><i data-lucide="arrow-down"></i></button><button class="icon" title="Remove" onclick="rm('${k}',${i})"><i data-lucide="trash-2"></i></button>`;

function renderAll() {
  const d = view();
  if (!d) { $('#stage').innerHTML = '<p class="lead">Pick a dish from the list, or add a new one.</p>'; $('#tabs').innerHTML = $('#thumbs').innerHTML = $('#bar').innerHTML = ''; return; }
  S.slide = Math.min(S.slide, names(d).length - 1);
  $('#tabs').innerHTML = names(d).map((n, i) => `<button role="tab" class="${i === S.slide ? 'on' : ''}" data-s="${i}">${i + 1}. ${esc(n)}</button>`).join('') + (S.edit ? '<button class="btn addtab" data-act="add"><i data-lucide="plus"></i>Add slide</button>' : '');
  $('#stage').innerHTML = slideHTML(d, S.slide, S.edit);
  // right-hand slide thumbnails drawn as a linked chain: HEAD → node → node → NULL
  $('#thumbs').innerHTML = '<div class="cap">head</div>' + names(d).map((n, i) => `<button class="thumb ${i === S.slide ? 'on' : ''}" data-s="${i}"><small>Slide ${i + 1}</small><b>${esc(n)}</b></button>${i < names(d).length - 1 ? '<svg class="arrow" width="12" height="22"><path d="M6 0V16M1 11l5 6 5-6" fill="none" stroke="#9aa59d" stroke-width="1.5"/></svg>' : ''}`).join('') + '<div class="cap">null</div>';
  const preview = document.body.classList.contains('preview');
  $('#bar').innerHTML = preview ? `<button class="btn" id="exitPrev"><i data-lucide="eye-off"></i>Exit preview</button><span class="sp"></span>` :
    (S.edit ? `<button class="btn pri" id="save"><i data-lucide="save"></i>Save changes</button><button class="btn" id="cancel">Cancel</button>`
      : `<button class="btn pri" id="edit"><i data-lucide="pencil"></i>Edit</button>${d.kind === 'original' ? '<button class="btn" id="revise"><i data-lucide="chef-hat"></i>Revise this dish</button>' : ''}`)
    + `<button class="btn" id="reset"><i data-lucide="rotate-ccw"></i>Reset</button><span class="sp"></span><button class="btn" id="prev"><i data-lucide="eye"></i>Preview</button>
    <button class="btn" data-x="pdf"><i data-lucide="file-text"></i>Export PDF</button><button class="btn" data-x="pptx"><i data-lucide="presentation"></i>Export PPTX</button>`;
  icons();
}

// --- editing helpers ---
function mv(k, i, dir) { const a = S.draft[k], j = i + dir; if (j < 0 || j >= a.length) return; [a[i], a[j]] = [a[j], a[i]]; renderAll(); }
function rm(k, i) { S.draft[k].splice(i, 1); renderAll(); }
function addRow(k) { S.draft[k].push(k === 'steps' ? '' : ['', '']); renderAll(); }
function extraHTML(d, k, edit) {
  const x = d.extra[k];
  if (!x) return '';
  if (!edit) return `<h3>${esc(x.title)}</h3>${x.image ? `<img src="${x.image}" alt="" style="width:100%;max-height:44vh;object-fit:cover;border-radius:8px;margin-bottom:16px">` : ''}<p class="lead">${esc(x.body)}</p>`;
  return `<h3>Custom slide</h3><div class="upload">${x.image ? `<img src="${x.image}" alt="">` : ''}<label class="btn"><i data-lucide="image-up"></i>Upload or replace image<input type="file" accept="image/*" id="xfile" hidden></label>${x.image ? '<button class="btn" data-act="noimg">Remove image</button>' : ''}</div>
    <label>Slide title</label><input class="fld" data-xf="title" value="${esc(x.title)}">
    <label>Content</label><textarea class="fld" data-xf="body">${esc(x.body)}</textarea>
    <div class="row" style="margin-top:14px"><button class="btn" data-act="left"><i data-lucide="arrow-left"></i>Move earlier</button><button class="btn" data-act="right">Move later<i data-lucide="arrow-right"></i></button><button class="btn" data-act="del"><i data-lucide="trash-2"></i>Delete slide</button></div>`;
}
function slideAct(a) {
  const ex = S.draft.extra, k = S.slide - 4;
  if (a === 'add') { ex.push({ title: 'New slide', body: '', image: '' }); S.slide = 3 + ex.length; }
  else if (k >= 0 && a === 'del') { if (!confirm('Delete this slide?')) return; ex.splice(k, 1); S.slide = Math.max(3 + ex.length, 0); }
  else if (k >= 0 && a === 'noimg') ex[k].image = '';
  else if (k >= 0 && (a === 'left' || a === 'right')) { const j = k + (a === 'left' ? -1 : 1); if (j < 0 || j >= ex.length) return; [ex[k], ex[j]] = [ex[j], ex[k]]; S.slide = j + 4; }
  renderAll();
}
function startEdit() { S.draft = JSON.parse(JSON.stringify(S.cur)); S.edit = true; renderAll(); }

document.addEventListener('input', e => {
  const t = e.target; if (!S.draft) return;
  if (t.dataset.f) S.draft[t.dataset.f] = t.value;
  if (t.dataset.ing) S.draft.ingredients[t.dataset.ing][t.dataset.p] = t.value;
  if (t.dataset.step) S.draft.steps[t.dataset.step] = t.value;
  if (t.dataset.xf) S.draft.extra[S.slide - 4][t.dataset.xf] = t.value;
});
document.addEventListener('change', e => {
  const t = e.target;
  if (t.dataset.xf === 'title') return renderAll();
  if ((t.id !== 'file' && t.id !== 'xfile') || !t.files[0]) return;
  const fr = new FileReader();
  fr.onload = () => { if (t.id === 'file') S.draft.image = fr.result; else S.draft.extra[S.slide - 4].image = fr.result; renderAll(); };
  fr.readAsDataURL(e.target.files[0]);
});

document.addEventListener('click', async e => {
  const t = e.target.closest('button, li[data-id]'); if (!t) return;
  if (t.dataset.del) { e.stopPropagation(); if (!confirm('Delete this dish? This cannot be undone.')) return; await api('/api/dishes/' + t.dataset.del, 'DELETE'); if (S.cur?.id == t.dataset.del || S.cur?.parent_id == t.dataset.del) { S.cur = S.draft = null; S.edit = false; } await loadList(); return renderAll(); }
  if (t.dataset.ren) { e.stopPropagation(); const n = prompt('Rename revised dish'); if (!n) return; const d = await api('/api/dishes/' + t.dataset.ren); d.name = n; const u = await api('/api/dishes/' + d.id, 'PUT', d); if (S.cur?.id === u.id) S.cur = u; await loadList(); return renderAll(); }
  if (t.dataset.id) return select(t.dataset.id);
  if (t.dataset.s !== undefined) { S.slide = +t.dataset.s; return renderAll(); }
  if (t.dataset.x) return location.href = `/api/dishes/${S.cur.id}/export/${t.dataset.x}`;
  if (t.dataset.act) return slideAct(t.dataset.act);
  switch (t.id) {
    case 'edit': return startEdit();
    case 'cancel': S.edit = false; S.draft = null; return renderAll();
    case 'save': S.cur = await api('/api/dishes/' + S.cur.id, 'PUT', S.draft); S.edit = false; S.draft = null; await loadList(); return renderAll();
    case 'reset': if (!confirm('Reset this dish to its original content? Your edits will be lost.')) return; S.cur = await api(`/api/dishes/${S.cur.id}/reset`, 'POST'); S.edit = false; S.draft = null; await loadList(); return renderAll();
    case 'prev': document.body.classList.add('preview'); S.edit = false; return renderAll();
    case 'exitPrev': document.body.classList.remove('preview'); return renderAll();
    case 'revise': { const n = prompt('Name your version', S.cur.name + ' (my twist)'); if (!n) return; const d = await api('/api/dishes', 'POST', { name: n, parent_id: S.cur.id }); await loadList(); await select(d.id); return startEdit(); }
    case 'addDish': { const n = prompt('Name of the new dish'); if (!n) return; const d = await api('/api/dishes', 'POST', { name: n }); await loadList(); await select(d.id); return startEdit(); }
    case 'showChain': return drawChain();
  }
});
$('#q').addEventListener('input', e => { S.q = e.target.value; renderSide(); });
document.addEventListener('keydown', e => { if (e.key === 'Escape' && document.body.classList.contains('preview')) { document.body.classList.remove('preview'); renderAll(); } });

// --- linked list visualization of the dish list (data comes from the Python LinkedList) ---
async function drawChain() {
  const c = await api('/api/chain'), w = 150, g = 50, n = c.nodes.length;
  let s = `<svg width="${Math.max(n * (w + g) + 120, 400)}" height="130"><text x="8" y="22">head</text><path d="M30 30V50" stroke="#14201c"/>`;
  c.nodes.forEach((nd, i) => {
    const x = 10 + i * (w + g);
    s += `<rect x="${x}" y="50" width="${w - 40}" height="50" rx="6" fill="#fff" stroke="#14201c"/><text x="${x + 8}" y="72">${esc(nd.name.slice(0, 15))}</text><text x="${x + 8}" y="90" style="fill:#6b766f">id ${nd.id}</text>
    <rect x="${x + w - 40}" y="50" width="40" height="50" rx="6" fill="#f2b632" stroke="#14201c"/><text x="${x + w - 32}" y="80">next</text>
    <path d="M${x + w} 75H${x + w + g - 8}" stroke="#14201c" stroke-width="1.5"/><path d="M${x + w + g - 14} 70l6 5-6 5" fill="none" stroke="#14201c" stroke-width="1.5"/>`;
  });
  s += `<text x="${10 + n * (w + g)}" y="80">null</text></svg>`;
  $('#chainsvg').innerHTML = s; $('#chain').showModal(); icons();
}

(async () => { await loadList(); icons(); if (S.dishes.length) select(S.dishes[0].id); else renderAll(); })();
