/* Interaktiv: views for the business models and the authored case renderer (interactive_business.py).
   Loaded before the main runtime. Every number shown here is preformatted by the Python reference model;
   this file formats nothing and judges nothing. Author feedback of a case is shown as written. */
(function () {
"use strict";
function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined && text !== null) e.textContent = String(text);
  return e;
}
function table(s) {
  const wrap = el("div", "bm-table-wrap");
  wrap.tabIndex = 0;
  const t = el("table", "bm-table");
  if (s.caption) t.append(el("caption", "", s.caption));
  const head = el("thead"), hr = el("tr");
  s.columns.forEach((c, i) => { const th = el("th", (s.numeric || []).includes(i) ? "num" : "", c); th.scope = "col"; hr.append(th); });
  head.append(hr); t.append(head);
  const body = el("tbody");
  s.rows.forEach((row, r) => {
    const tr = el("tr", r === s.highlight ? "is-focus" : "");
    row.forEach((cell, i) => {
      const td = el(i === 0 ? "th" : "td", ((s.numeric || []).includes(i) ? "num" : "")
        + (/^−/.test(String(cell)) ? " neg" : ""), cell);
      if (i === 0) td.scope = "row";
      tr.append(td);
    });
    body.append(tr);
  });
  t.append(body); wrap.append(t);
  return wrap;
}
function stack(s) {
  const box = el("figure", "bm-stack");
  const bar = el("div", "bm-stack-bar");
  bar.setAttribute("role", "img");
  bar.setAttribute("aria-label", s.caption + ": " + s.parts.map(p => p.label + " " + p.text).join(", "));
  const legend = el("ul", "bm-legend");
  s.parts.forEach((p, i) => {
    const seg = el("span", "bm-seg bm-" + p.role + " bm-k" + (i % 4));
    seg.style.flexGrow = String(p.value);
    seg.title = p.label + ": " + p.text;
    bar.append(seg);
    const li = el("li");
    li.append(el("span", "bm-swatch bm-" + p.role + " bm-k" + (i % 4)), el("span", "", p.label + " " + p.text));
    legend.append(li);
  });
  box.append(el("figcaption", "", s.caption), bar, legend);
  return box;
}
function bars(s) {
  const box = el("figure", "bm-bars");
  const max = Math.max(1, ...s.bars.map(b => Math.abs(b.value)));
  const hasNeg = s.bars.some(b => b.value < 0), hasPos = s.bars.some(b => b.value > 0);
  const list = el("ol", "bm-bar-list" + (hasNeg && hasPos ? " two-sided" : hasNeg ? " neg-only" : ""));
  s.bars.forEach((b, i) => {
    const li = el("li", (b.value < 0 ? "neg" : "pos") + (i === s.highlight ? " is-focus" : ""));
    const track = el("span", "bm-track"), fill = el("span", "bm-fill");
    fill.style.width = (100 * Math.abs(b.value) / max / (hasNeg && hasPos ? 2 : 1)) + "%";
    track.append(fill);
    li.append(el("span", "bm-bar-label", b.label), track, el("span", "bm-bar-value", b.text));
    li.setAttribute("aria-label", b.label + ": " + b.text + (i === s.highlight ? ", erster negativer Monat" : ""));
    list.append(li);
  });
  box.append(el("figcaption", "", s.caption), list);
  return box;
}
function draw(visual, s) {
  if (s.kind === "table") { visual.append(table(s)); return true; }
  if (s.kind === "stack") { visual.append(stack(s)); return true; }
  if (s.kind === "bars") { visual.append(bars(s)); return true; }
  if (s.kind === "group") { (s.items || []).forEach(x => draw(visual, x)); return true; }
  return false;
}

const LABEL = {best: "Beste Option (Autorensicht)", defensible: "Vertretbar (Autorensicht)", weak: "Schwach (Autorensicht)"};
function setupCase(spec, api) {
  const root = document.getElementById("interaction-" + spec.id.replace(/[^a-z0-9_-]/g, "-"));
  const picker = root.querySelector(".variant-picker");
  const situation = root.querySelector(".case-situation");
  const pathList = root.querySelector(".case-path");
  const fieldset = root.querySelector(".case-node");
  const legend = root.querySelector(".case-prompt");
  const options = root.querySelector(".case-options");
  const commit = root.querySelector(".case-commit");
  const next = root.querySelector(".case-next");
  const restart = root.querySelector(".case-restart");
  const feedback = root.querySelector(".case-feedback");
  const final = root.querySelector(".case-final");
  const text = root.querySelector(".case-justification");
  const saveButton = root.querySelector(".case-save");
  const status = root.querySelector(".case-status");
  const rubricBox = root.querySelector(".case-rubric");
  const store = api.record.cases = api.record.cases || {};
  let vi = 0, c = null, nodeId = null, chosen = null, path = [];
  spec.variants.forEach((v, i) => { const o = document.createElement("option"); o.value = String(i); o.textContent = v.label; picker.add(o); });
  const key = () => spec.id + "#" + vi;
  const nodeOf = id => c.nodes.find(n => n.id === id);
  function persist(extra) {
    store[key()] = Object.assign({path: path.slice(), justification: (store[key()] || {}).justification || ""}, extra || {});
    api.save();
  }
  function drawPath() {
    pathList.replaceChildren();
    path.forEach(step => {
      const n = nodeOf(step.node), o = n.options.find(x => x.id === step.option);
      const li = el("li", "case-step d-" + o.defensibility);
      li.append(el("span", "case-step-q", n.prompt), el("span", "case-step-a", "→ " + o.label),
                el("span", "badge case-badge d-" + o.defensibility, LABEL[o.defensibility]));
      pathList.append(li);
    });
    pathList.classList.toggle("hidden", !path.length);
  }
  function showFeedback(o) {
    feedback.replaceChildren();
    const box = el("div", "case-fb d-" + o.defensibility);
    box.append(el("strong", "", LABEL[o.defensibility] + ". "), el("span", "", o.feedback));
    const meta = el("ul", "case-links");
    const rub = c.rubric.find(r => r.id === o.rubric_ref);
    if (rub) meta.append(el("li", "", "Bewertungskriterium: " + rub.criterion));
    (o.misconception_ids || []).forEach(id => meta.append(el("li", "", "Mögliche Fehlvorstellung: " + ((api.misconceptions || {})[id] || id))));
    (o.competency_ids || []).forEach(id => meta.append(el("li", "", "Kompetenz: " + ((api.competencies || {})[id] || id))));
    if (meta.children.length) box.append(meta);
    feedback.append(box);
  }
  function showNode(id) {
    nodeId = id; chosen = null;
    const n = nodeOf(id);
    legend.textContent = n.prompt;
    options.replaceChildren();
    n.options.forEach((o, i) => {
      const lab = el("label", "case-option"), input = document.createElement("input");
      input.type = "radio"; input.name = "case-" + spec.id.replace(/[^a-z0-9_-]/g, "-") + "-" + vi; input.value = o.id;
      input.id = input.name + "-" + i;
      input.addEventListener("change", () => { chosen = o.id; commit.disabled = false; });
      lab.htmlFor = input.id;
      lab.append(input, el("span", "", o.label));
      options.append(lab);
    });
    fieldset.classList.remove("hidden"); fieldset.disabled = false;
    commit.disabled = true; commit.classList.remove("hidden");
    next.classList.add("hidden");
    feedback.replaceChildren();
  }
  function showFinal() {
    fieldset.classList.add("hidden");
    commit.classList.add("hidden"); next.classList.add("hidden");
    final.classList.remove("hidden");
    const saved = (store[key()] || {}).justification || "";
    text.value = saved; text.readOnly = !!saved; saveButton.disabled = !!saved || !text.value.trim();
    rubricBox.classList.toggle("hidden", !saved);
    status.textContent = saved ? "Begründung in diesem Browser gespeichert – unbewertet (UNVERIFIED)." : "";
  }
  function load() {
    vi = Number(picker.value); c = spec.variants[vi];
    situation.textContent = c.situation;
    final.querySelector("label").textContent = c.justification_prompt;
    rubricBox.querySelectorAll(".case-criterion").forEach(x => x.remove());
    c.rubric.forEach((r, i) => {
      const lab = el("label", "case-criterion"), box = document.createElement("input");
      box.type = "checkbox"; box.id = "case-rub-" + spec.id.replace(/[^a-z0-9_-]/g, "-") + "-" + vi + "-" + i;
      lab.htmlFor = box.id; lab.append(box, el("span", "", r.criterion)); rubricBox.append(lab);
    });
    final.classList.add("hidden");
    path = []; feedback.replaceChildren();
    const saved = store[key()];
    // Restore the walked path from this browser without logging it again.
    let at = c.start, ok = true;
    for (const step of (saved && Array.isArray(saved.path)) ? saved.path : []) {
      const n = nodeOf(step.node), o = n && step.node === at ? n.options.find(x => x.id === step.option) : null;
      if (!o) { ok = false; break; }
      path.push({node: step.node, option: step.option}); at = o.next;
      if (at === null) break;
    }
    if (!ok) path = [];
    drawPath();
    if (path.length && at === null) showFinal(); else showNode(path.length ? at : c.start);
  }
  picker.addEventListener("change", load);
  commit.addEventListener("click", () => {
    if (!chosen) return;
    const n = nodeOf(nodeId), o = n.options.find(x => x.id === chosen);
    fieldset.disabled = true; commit.disabled = true; commit.classList.add("hidden");
    api.recordPractice({type: "case_choice", interaction_id: spec.id, variant: vi, node_id: n.id, option_id: o.id});
    path.push({node: n.id, option: o.id}); persist();
    drawPath(); showFeedback(o);
    feedback.focus();
    if (o.next) { next.classList.remove("hidden"); next.dataset.target = o.next; }
    else { commit.classList.add("hidden"); fieldset.classList.add("hidden"); final.classList.remove("hidden"); text.readOnly = false; text.value = "";
      saveButton.disabled = true; rubricBox.classList.add("hidden"); status.textContent = ""; }
  });
  next.addEventListener("click", () => {
    showNode(next.dataset.target);
    const first = options.querySelector("input"); if (first) first.focus();
  });
  restart.addEventListener("click", () => {
    path = []; store[key()] = {path: [], justification: ""}; api.save();
    drawPath(); final.classList.add("hidden"); showNode(c.start);
    status.textContent = "";
    feedback.textContent = "Fall neu begonnen. Frühere Entscheidungen bleiben im Protokoll.";
  });
  text.addEventListener("input", () => { if (!text.readOnly) saveButton.disabled = !text.value.trim(); });
  saveButton.addEventListener("click", () => {
    const answer = text.value.trim();
    if (!answer || answer.length > 20000 || text.readOnly) return;
    api.recordPractice({type: "case_justification", interaction_id: spec.id, variant: vi, response_chars: answer.length});
    persist({justification: answer});
    text.readOnly = true; saveButton.disabled = true;
    rubricBox.classList.remove("hidden");
    status.textContent = "Begründung gespeichert – unbewertet (UNVERIFIED). Prüfe sie mit dem Selbstcheck; "
      + "das Ankreuzen wird nicht gespeichert und ist kein Kompetenznachweis.";
  });
  picker.value = "0"; load();
}
window.EMI = {draw, setupCase};
})();
