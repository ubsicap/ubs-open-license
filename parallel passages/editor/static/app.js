"use strict";
const $ = id => document.getElementById(id);
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const button = (text, title, run) => { const b = el("button", "", text); b.title = title; b.onclick = run; return b; };
const TEXT_NAMES = { MACULA: "Hebrew · MACULA", LXX: "Septuagint", UBSGNT5: "Greek NT" };
let all = [], checks = {}, current = null, hover = null, queue = Promise.resolve();

function status(text, bad) { $("status").textContent = text; $("status").className = bad ? "bad" : ""; }
async function api(path, body) {
  let r;
  try {
    r = await fetch(path, body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  } catch { throw new Error("The editor is not running (no connection)."); }
  const j = await r.json();
  if (!r.ok) throw new Error(j.error || r.statusText);
  return j;
}
// Everything that reaches the server goes one after the other, so that saves arrive in order.
function run(work) {
  queue = queue.then(work).catch(e => status(e.message, true));
  return queue;
}

/* ---- list ---- */
async function loadList() {
  const j = await api("/api/list");
  all = j.passages; checks = j.checks; $("undo").disabled = !j.undo;
  showList();
}
function finds(ref, q) {
  if (!q) return true;
  const m = q.match(/^(\S+)(?: (\d+)(?::(\d+))?)?$/);
  if (!m) return ref.startsWith(q);
  const [, book, ch, verses] = ref.match(/^(\S+) (\d+):(.*)$/);
  if (!book.startsWith(m[1]) || (m[2] && ch !== m[2])) return false;
  return !m[3] || verses.split(",").some(p => { const [a, z] = p.split("-").map(Number); return a <= +m[3] && +m[3] <= (z || a); });
}
function shown() {
  const q = $("find").value.trim().toUpperCase().replace(/\s+/g, " "), k = $("kind").value, c = $("check").value;
  return all.filter(p => (!k || p.kind === k) && (!c || (c === "any" ? p.check.length : p.check.includes(c))) && p.refs.some(r => finds(r, q)));
}
function showList() {
  const list = shown();
  $("count").textContent = `${list.length} of ${all.length} passages`;
  $("list").replaceChildren(...list.map(p => {
    const li = el("li", current && p.id === current.id ? "on" : "");
    li.dataset.id = p.id;
    if (p.check.length) { const t = el("span", "todo", "●"); t.title = p.check.map(c => checks[c]).join("\n"); li.append(t); }
    li.append(p.refs.slice(0, 4).join(" · ") + (p.refs.length > 4 ? ` · +${p.refs.length - 4}` : ""));
    li.onclick = () => open(p.id);
    return li;
  }));
}
function updateEntry(p) {
  const i = all.findIndex(x => x.id === p.id);
  if (i >= 0) all[i] = { id: p.id, refs: p.refs, kind: p.kind, check: p.check };
  const top = $("list").scrollTop; showList(); $("list").scrollTop = top;
}
function step(n) {
  const list = shown(), i = list.findIndex(p => current && p.id === current.id);
  const next = list[i < 0 ? 0 : i + n];
  if (next) open(next.id);
}

/* ---- passage ---- */
const open = id => run(async () => {
  current = await api("/api/passage?id=" + id);
  current.base = current.rows.map(r => r.ref);
  hover = null; draw(); status("");
  showList();
  document.querySelector("#list .on")?.scrollIntoView({ block: "nearest" });
  $("passage").scrollTop = 0;
});
function save() {
  const p = current;
  const rows = p.rows.map(({ ref, text, scores, breaks, check }) => ({ ref, text, scores: { ...scores }, breaks: { ...breaks }, check: [...check] }));
  status("Saving…");
  return run(async () => {
    try {
      const v = await api("/api/save", { id: p.id, base: p.base, rows });
      p.base = v.rows.map(r => r.ref);
      updateEntry(v); $("undo").disabled = !v.undo; status("Saved");
    } catch (e) {
      // show what is really in the file, and why the change was refused
      if (current === p) {
        try { current = await api("/api/passage?id=" + p.id); current.base = current.rows.map(r => r.ref); draw(); } catch { /* the first error says enough */ }
      }
      throw e;
    }
  });
}
function draw() {
  const box = $("passage");
  if (!current) { box.replaceChildren(el("p", "empty", "Choose a passage on the left.")); return; }
  const p = current, bar = el("div", "bar");
  bar.append(el("h2", "", "Passage " + p.id),
    button("Add verse…", "Add a verse to this passage", addVerse),
    button("Move up", "Move this passage up in the file", () => change("/api/move", { id: p.id, step: -1 }, p.id)),
    button("Move down", "Move this passage down in the file", () => change("/api/move", { id: p.id, step: 1 }, p.id)),
    button("Delete passage", "Delete this passage", () => confirm(`Delete passage ${p.id} (${p.rows.map(r => r.ref).join(", ")})?`) && change("/api/delete", { id: p.id }, null)));
  const info = el("div", "info"); info.id = "info";
  box.replaceChildren(bar, info, ...p.rows.map(drawRow));
}
function drawRow(row, n) {
  const box = el("div", "row"), head = el("div", "head"), rows = current.rows;
  const up = button("↑", "Move this verse up", () => { rows.splice(n - 1, 0, ...rows.splice(n, 1)); draw(); save(); });
  const down = button("↓", "Move this verse down", () => { rows.splice(n + 1, 0, ...rows.splice(n, 1)); draw(); save(); });
  up.disabled = n === 0; down.disabled = n === rows.length - 1;
  const cut = button("Remove", "Remove this verse from the passage", () => { rows.splice(n, 1); draw(); save(); });
  cut.disabled = rows.length < 2;
  head.append(el("strong", "", row.ref), el("span", "src", TEXT_NAMES[row.text]), el("span", "grow"), up, down, cut);
  box.append(head);
  if (row.error) { const e = el("div", "note"); e.append(el("span", "", row.error)); box.append(e); }
  for (const c of row.check) {
    const note = el("div", "note");
    note.append(el("span", "", checks[c]));
    if (c === "partial") note.append(button("Suggest", "Compare the parts of each partial word with the other verses: same form is full, same lemma partial", () => suggest(n)));
    note.append(button("Reviewed", "The scores are right; remove this note", () => { row.check = row.check.filter(x => x !== c); draw(); save(); }));
    box.append(note);
  }
  const text = el("div", "text" + (row.text === "MACULA" ? " he" : ""));
  text.lang = row.text === "MACULA" ? "he" : "grc";
  for (const unit of row.units) {
    const u = el("span", "unit");
    for (const t of unit) {
      const b = row.breaks[t.id];
      if (b) { text.append(el("br")); if (b === 2) text.append(el("span", "gap")); }
      const s = el("span", t.id ? `tok s${row.scores[t.id] || 0}` : "tok none", t.text);
      if (t.id) {
        s.onmouseenter = () => enter(s, row, unit, t);
        s.onmouseleave = () => { hover = null; same(null); };
        s.onclick = e => set(row, e.shiftKey ? unit : [t], ((row.scores[t.id] || 0) + 1) % 3);
        s.token = t;
      }
      u.append(s, t.after);
    }
    text.append(u, " ");
  }
  box.append(text);
  return box;
}
const plain = s => s.normalize("NFD").replace(/[^\p{L}]/gu, "").toLowerCase().replace(/ς/g, "σ")
  .replace(/[ךםןףץ]/g, c => ({ ך: "כ", ם: "מ", ן: "נ", ף: "פ", ץ: "צ" })[c]);
const alike = (a, b) => (a.lemma && a.lemma === b.lemma) || plain(a.text) === plain(b.text);
function same(t) { document.querySelectorAll(".tok").forEach(s => s.classList.toggle("same", !!t && !!s.token && s.token !== t && alike(s.token, t))); }
function enter(span, row, unit, t) {
  hover = { row, unit, t }; same(t);
  $("info").textContent = [t.lemma, t.gloss, t.id].filter(Boolean).join("  ·  ");
}
function set(row, tokens, score) {
  for (const t of tokens) if (t.id) { if (score) row.scores[t.id] = score; else delete row.scores[t.id]; }
  redraw(); save();
}
function redraw() { const top = $("passage").scrollTop, info = $("info").textContent; draw(); $("info").textContent = info; $("passage").scrollTop = top; }
function suggest(n) {
  const row = current.rows[n], others = current.rows.filter((_, i) => i !== n).flatMap(r => r.units.flat());
  let changed = 0;
  for (const unit of row.units) {
    if (unit.length < 2) continue;
    // the parts that share a partial score, word by word (a maqqef group holds several words)
    const parts = unit.filter(t => row.scores[t.id] === 1);
    if (parts.length < 2) continue;
    if (!parts.some(t => others.some(o => alike(o, t)))) continue;   // e.g. a synonym: nothing to go by
    for (const t of parts) {
      const hits = others.filter(o => alike(o, t));
      const s = hits.some(o => plain(o.text) === plain(t.text)) ? 2 : hits.length ? 1 : 0;
      if (s !== 1) { changed++; if (s) row.scores[t.id] = s; else delete row.scores[t.id]; }
    }
  }
  redraw();
  if (changed) save().then(() => status(`${changed} parts changed by the suggestion; check them, then click Reviewed`));
  else status("The suggestion changes nothing here");
}
function addVerse() {
  const ref = prompt("Reference (for example 1CH 1:5, GEN 1:1-3 or MRK 1:32,34):");
  if (!ref) return;
  const p = current;
  run(async () => {
    const greek = p.kind !== "ot" ? "1" : "0";
    const row = await api(`/api/verse?greek=${greek}&ref=${encodeURIComponent(ref)}`);
    p.rows.push(row); if (current === p) draw();
  }).then(() => { if (p.rows.length !== p.base.length) save(); });
}
const change = (path, body, id) => run(async () => {
  const j = await api(path, body);
  if (id === null) current = null;
  await loadList(); draw();
  const target = id ?? j.id;
  if (target) open(target);
  document.querySelector("#list .on")?.scrollIntoView({ block: "nearest" });
  status("Saved");
});

/* ---- top bar and keys ---- */
$("new").onclick = () => {
  const refs = prompt("References of the new passage, separated by semicolons (for example GEN 10:2; 1CH 1:5):");
  if (refs) run(async () => {
    const j = await api("/api/new", { refs: refs.split(";"), after: current && current.id });
    $("find").value = $("kind").value = $("check").value = "";
    await loadList(); open(j.id);
  });
};
const undo = () => run(async () => {
  const j = await api("/api/undo", {});
  await loadList();
  if (current && all.some(p => p.id === current.id)) open(current.id); else { current = null; draw(); }
  run(async () => status("Undone: " + j.undone));
});
$("undo").onclick = undo;
$("reload").onclick = () => run(async () => {
  await api("/api/reload", {}); await loadList();
  if (current && all.some(p => p.id === current.id)) open(current.id); else { current = null; draw(); }
  run(async () => status("File read again"));
});
$("export").onclick = () => run(async () => {
  status("Exporting…");
  const j = await api("/api/export", {});
  status(`${j.passages} passages written to ${j.file}` + (j.skipped.length ? `; left out, fewer than two verses: ${j.skipped.join(", ")}` : ""));
});
for (const id of ["find", "kind", "check"]) $(id).addEventListener("input", showList);
document.addEventListener("keydown", e => {
  if (/INPUT|SELECT/.test(e.target.tagName)) return;
  if ((e.ctrlKey || e.metaKey) && e.key === "z") { e.preventDefault(); if (!$("undo").disabled) undo(); return; }
  if (e.altKey && (e.key === "ArrowUp" || e.key === "ArrowDown")) { e.preventDefault(); step(e.key === "ArrowUp" ? -1 : 1); return; }
  if (e.ctrlKey || e.metaKey || e.altKey || !hover) return;
  const { row, unit, t } = hover;
  if ("012".includes(e.key)) set(row, e.shiftKey ? unit : [t], +e.key);
  else if (e.key.toLowerCase() === "l") { if (row.breaks[t.id]) delete row.breaks[t.id]; else row.breaks[t.id] = 1; redraw(); save(); }
});
run(loadList);
