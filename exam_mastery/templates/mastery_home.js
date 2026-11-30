/* Mastery V1 home: start / continue / study. Reads library.json and the learner state of this origin (localStorage).
   Decisions come from the tested runtime (assets/em_tutor.js: EMT.decide, EMT.kcStatus, EMT.kcEvidenceBasis); this file
   only orders them (rules M1-M3) and never computes a score. No network beyond this local server. */
(() => {
'use strict';
const EMT = window.EMT;
const TKEY = 'em-tutor-v1', PKEY = 'em-practice-v1', MKEY = 'em-motion-v1', LKEY = 'em-learn-v2', HKEY = 'em-home-v1';
const app = document.getElementById('app');
const el = (tag, attrs, ...kids) => { const e = document.createElement(tag); for (const [k, v] of Object.entries(attrs || {})) { if (v === null || v === undefined || v === false) continue; if (k === 'class') e.className = v; else if (k.startsWith('on')) e.addEventListener(k.slice(2), v); else e.setAttribute(k, v === true ? '' : v); } for (const c of kids.flat()) if (c !== null && c !== undefined && c !== false) e.append(c.nodeType ? c : document.createTextNode(String(c))); return e; };
const readJSON = k => { try { return JSON.parse(localStorage.getItem(k) || 'null'); } catch (e) { return null; } };
const writeJSON = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); return true; } catch (e) { return false; } };
const when = t => { const d = new Date(t); return Number.isFinite(d.getTime()) ? d.toLocaleString('de-DE', { dateStyle: 'medium', timeStyle: 'short' }) : '–'; };
const STATUS = { NOT_ASSESSED: 'noch nicht geprüft', INDEPENDENT_PARTIAL: 'begonnen, noch nicht gelöst', ASSISTED: 'mit Hilfe gelöst', INDEPENDENT_PASS: 'ohne Hilfe gelöst (noch kein späterer Nachweis)', RETEST_DUE: 'spätere Prüfung fällig', RETAINED_ON_LATER_DAY: 'später erneut ohne Hilfe gelöst (≥ 20 h, andere Aufgabe)' };
const BASIS = { none: 'keine selbstständige richtige Lösung', recognition_only: 'nur Wiedererkennen (Auswahl) geprüft', production: 'selbst erzeugte Lösung geprüft' };
const PRODUCTS = [['interactive', 'Interaktiv', 'Erklären, vorhersagen, experimentieren, üben – im Browser'], ['textbook', 'Lehrbuch (PDF)', 'Herleitungen und Erklärungen zum Lesen'], ['workbook', 'Arbeitsbuch (PDF)', 'Aufgaben mit Lösungen zum Ausdrucken'], ['anki', 'Anki-Paket', 'Karten für Anki – Anki plant die Wiederholung']];

/* ------------------------------------------------------------ Lernraum preferences (em-home-v1: mode, theme, focus view; never evidence) */
const MODES = {
  adaptive: ['Adaptiv', 'Mastery schlägt den nächsten Schritt nach den Regeln M1–M3 vor und begründet ihn. Sie können jederzeit etwas anderes wählen.'],
  free: ['Freies Lernen', 'Kein Vorschlag, kein Anschieben: Sie wählen frei, Mastery zeichnet nur auf.'],
  exam: ['Prüfungsvorbereitung', 'Zuerst fällige spätere Prüfungen, dann prüfungsnahe Aufgaben ohne Hilfe, dann das Arbeitsbuch unter Prüfungsbedingungen – Kurse mit dem nächsten Prüfungstermin zuerst.'] };
const THEMES = { auto: 'automatisch', light: 'hell', dark: 'dunkel' };
function prefs() {
  const p = readJSON(HKEY), out = { schema: 1, mode: 'adaptive', theme: 'auto', focus: false };
  if (p && p.schema === 1) { if (MODES[p.mode]) out.mode = p.mode; if (THEMES[p.theme]) out.theme = p.theme; out.focus = p.focus === true; if (typeof p.updated_at === 'string') out.updated_at = p.updated_at; }
  return out;
}
function setPref(key, value) { const p = prefs(); p[key] = value; p.updated_at = new Date().toISOString(); writeJSON(HKEY, p); applyPrefs(); return p; }
function applyPrefs() {
  const p = prefs(), root = document.documentElement;
  if (p.theme === 'auto') root.removeAttribute('data-theme'); else root.setAttribute('data-theme', p.theme);
  root.dataset.focus = p.focus ? 'on' : 'off';
  const t = document.getElementById('theme-toggle');
  if (t) { t.textContent = 'Darstellung: ' + THEMES[p.theme]; t.dataset.theme = p.theme; t.title = 'Wechselt automatisch → hell → dunkel'; }
  const f = document.getElementById('focus-toggle');
  if (f) { f.setAttribute('aria-pressed', p.focus ? 'true' : 'false'); f.textContent = p.focus ? 'Fokus beenden' : 'Fokus'; f.title = 'Fokus: Navigation und Nebenspalten ausblenden'; }
}

/* ------------------------------------------------------------ learner state of this origin */
const workbenchEvents = tr => (((readJSON(TKEY) || {}).tracks || {})[tr.store_key] || { events: [] }).events.filter(e => e.type !== 'decision');
function practiceRecord(u) {
  const rec = (((readJSON(PKEY) || {}).units) || {})[u.practice_store.unit_id];
  return rec && rec.assessment_revision === u.practice_store.assessment_revision ? rec : { events: [], policy: [] };
}
const cmpStr = (a, b) => a < b ? -1 : a > b ? 1 : 0;
/* Where a ledger record lives in this library: a practice track (em-tutor-v1) or a unit's explorable (em-practice-v1). */
function scopeIndex(lib) {
  const tracks = {}, units = {};
  for (const u of lib.units) { for (const tr of u.tracks) tracks[tr.store_key] = { u, tr }; units[u.practice_store.unit_id] = u; }
  return { tracks, units, motion: Object.fromEntries((lib.motion_demos || []).map(d => [d.id, d])) };
}
function taskRef(idx, store, record, task) {
  if (store === 'em-tutor-v1' && idx.tracks[record]) {
    const { u, tr } = idx.tracks[record], t = tr.data.tasks.find(x => x.id === task);
    return { unit: u, where: tr.label, title: t ? t.title : task, href: tr.href, role: t ? t.role : null, product: 'workbench' };
  }
  if (store === 'em-practice-v1' && idx.units[record]) {
    const u = idx.units[record], a = u.assessments.find(x => x.id === task);
    return { unit: u, where: u.title + ' · Interaktiv', title: a ? a.title : task, href: u.products.interactive + (a ? '#' + a.anchor : ''), role: a ? a.role : null, product: 'explorable' };
  }
  return null;
}

/* ------------------------------------------------------------ where the learner stopped: every task with activity that is
   not yet solved without help. Pure function of the ledger: no date, no quota, no reset – an item stays until it is solved. */
const OPEN_STATE = { assisted: 'mit Hilfe gelöst – ohne Hilfe noch offen', partial: 'versucht, noch nicht gelöst', unverified: 'Freitext abgegeben, nicht automatisch bewertet – mit der Musterlösung vergleichen', started: 'begonnen', help_only: 'Hilfe geöffnet, noch kein eigener Versuch', scene: 'Szene begonnen, Auftrag noch nicht erreicht' };
function inProgress(lib, led, prog) {
  const idx = scopeIndex(lib), by = new Map();
  for (const e of led.events) {
    if (e.archived || !e.task || !e.at || e.t_quality === 'future' || e.t_quality === 'invalid' || !['attempt', 'help'].includes(e.kind) || !['em-tutor-v1', 'em-practice-v1'].includes(e.store)) continue;
    const key = e.store + '|' + e.record + '|' + e.task;
    const it = by.get(key) || { key, store: e.store, record: e.record, task: e.task, attempts: 0, wrong: 0, unverified: 0, assisted_ok: 0, solved: false, helps: 0, last: '' };
    if (e.kind === 'attempt') {
      it.attempts++;
      if (e.result === 'correct' && e.assist === 'unassisted') it.solved = true;
      else if (e.result === 'correct') it.assisted_ok++;
      else if (e.result === 'unverified') it.unverified++;
      else if (e.result && e.result !== 'invalid') it.wrong++;
    } else it.helps++;
    if (e.at > it.last) it.last = e.at;
    by.set(key, it);
  }
  const out = [];
  for (const it of by.values()) {
    if (it.solved) continue;
    const ref = taskRef(idx, it.store, it.record, it.task); if (!ref) continue;
    const state = it.assisted_ok ? 'assisted' : it.wrong ? 'partial' : it.unverified ? 'unverified' : it.attempts ? 'started' : 'help_only';
    out.push(Object.assign({}, it, ref, { state }));
  }
  for (const m of prog.motion) {
    const ids = m.predictions.concat(m.reveals, m.missions), demo = idx.motion[m.scene];
    if (!ids.length || m.missions_met.length || !demo) continue;
    const last = led.events.filter(e => ids.includes(e.id) && e.at && e.t_quality !== 'future').map(e => e.at).sort().pop();
    if (last) out.push({ key: 'motion|' + m.scene, store: 'em-motion-v1', last, where: 'Mastery Motion', title: demo.title, href: demo.href, state: 'scene', attempts: m.missions.length, helps: 0 });
  }
  return out.sort((a, b) => cmpStr(b.last, a.last) || cmpStr(a.key, b.key));
}

/* ------------------------------------------------------------ observed gaps: competencies whose observed state is
   "begonnen" or "nur mit Hilfe", each with the observation that produced it (latest attempt, error category). */
const GENERIC_CAT = { sign_error: 'Vorzeichen', unit_scale: 'Einheit / Größenordnung', rounding: 'Rundung', constant_factor: 'konstanter Faktor', unclassified: 'Ursache nicht erkannt' };
function lastCategory(idx, c) {
  let raw = [], track = null;
  if (c.scope.startsWith('workbench:')) { const x = idx.tracks[c.scope.slice(10)]; if (x) { raw = workbenchEvents(x.tr); track = x.tr.data; } }
  else if (c.scope.startsWith('explorable:')) { const u = idx.units[c.scope.slice(11)]; if (u) { raw = practiceRecord(u).policy; track = u.adaptive_track; } }
  if (!track) return null;
  const T = Object.fromEntries(track.tasks.map(t => [t.id, t]));
  for (let i = raw.length - 1; i >= 0; i--) {
    const e = raw[i], d = e && e.diagnosis;
    if (e && e.type === 'attempt' && T[e.task] && T[e.task].kc_id === c.competency && d && d.error_category && d.result !== 'correct')
      return { id: d.error_category, label: ((track.categories || {})[d.error_category] || {}).label || GENERIC_CAT[d.error_category] || d.error_category, t: e.t };
  }
  return null;
}
function observedGaps(lib, led, prog) {
  const idx = scopeIndex(lib), byId = Object.fromEntries(led.events.map(e => [e.id, e])), out = [];
  for (const c of prog.competencies) {
    if (c.status !== 'INDEPENDENT_PARTIAL' && c.status !== 'ASSISTED') continue;
    const evs = c.refs.assisted.concat(c.refs.unassisted).map(id => byId[id]).filter(e => e && e.at).sort((a, b) => cmpStr(a.at, b.at));
    const last = evs[evs.length - 1] || null, ref = last ? taskRef(idx, last.store, last.record, last.task) : null;
    out.push({ c, last, ref, cat: lastCategory(idx, c), helps: ['hint', 'solution', 'tutor', 'guided', 'support'].reduce((n, h) => n + c.counts[h], 0) });
  }
  return out.sort((a, b) => cmpStr(b.last ? b.last.at : '', a.last ? a.last.at : ''));
}

/* ------------------------------------------------------------ exams and goals (course.json 'goal'; information only) */
let GOALS = {};
function daysUntil(isoDate, now) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(isoDate || ''); if (!m) return null;
  return Math.round((Date.UTC(+m[1], +m[2] - 1, +m[3]) - Date.UTC(now.getFullYear(), now.getMonth(), now.getDate())) / 864e5);
}
const dateDE = isoDate => { const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(isoDate || ''); return m ? new Date(Date.UTC(+m[1], +m[2] - 1, +m[3], 12)).toLocaleDateString('de-DE', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' }) : '–'; };
function distance(days) { return days === null ? '' : days > 1 ? 'noch ' + days + ' Tage' : days === 1 ? 'noch 1 Tag' : days === 0 ? 'Prüfungstag' : 'liegt ' + (-days) + (days === -1 ? ' Tag' : ' Tage') + ' zurück'; }
function examNote(u, now) {
  if (!u.course) return ' Diese Einheit gehört zu keinem Kurs; Prüfungstermine stehen je Kurs (unter Kurse).';
  const g = GOALS[u.course.slug], d = g && g.exam_date ? daysUntil(g.exam_date, now) : null;
  return d === null ? ' Für „' + u.course.title + '“ ist kein Prüfungstermin hinterlegt (unter Kurse eintragen).' : ' Prüfung „' + u.course.title + '“: ' + dateDE(g.exam_date) + ' (' + distance(d) + ').';
}
function examOrder(lib, now) {
  const days = u => { const g = u.course && GOALS[u.course.slug], d = g && g.exam_date ? daysUntil(g.exam_date, now) : null; return d !== null && d >= 0 ? d : 1e9; };
  return lib.units.map((u, i) => [u, i]).sort((a, b) => (days(a[0]) - days(b[0])) || a[1] - b[1]).map(x => x[0]);
}

/* ------------------------------------------------------------ recommendation per mode (ordering only; decisions are EMT.decide).
   Rule ids are stable: M1-M3 adaptive, P1-P3 exam preparation, F0 free study. */
const DONE = ['INDEPENDENT_PASS', 'RETEST_DUE', 'RETAINED_ON_LATER_DAY'];
function recommendAdaptive(lib) {
  for (const u of lib.units) {
    for (const tr of u.tracks.filter(t => t.relation === 'prerequisite')) {
      const ev = workbenchEvents(tr), st = EMT.kcStatus(tr.data, ev), d = EMT.decide(tr.data, ev);
      const open = Object.values(st).some(s => !DONE.includes(s));
      const task = d.next_task && tr.data.tasks.find(t => t.id === d.next_task);
      if (open && task && task.role !== 'retest') return { rule: 'M1', engine_rule: d.rule, href: tr.href, title: tr.label, task: task.title,
        why: 'Die Voraussetzung (Übungsstrecke) ist noch nicht ohne Hilfe gelöst. Die Übungsstrecke prüft regelbasiert und wählt die nächste Aufgabe selbst.', rationale: d.rationale };
    }
    const rec = practiceRecord(u), d = EMT.decide(u.adaptive_track, rec.policy);
    const tried = new Set(rec.policy.filter(e => e.type === 'attempt').map(e => e.task));
    let next = d.next_task && !tried.has(d.next_task) ? d.next_task : null, rule = d.rule;
    if (!next) { const open = u.adaptive_track.flow.find(id => !tried.has(id)); if (open) { next = open; rule = 'M2-Reihenfolge'; } }
    if (next) { const a = u.assessments.find(x => x.id === next); return { rule: 'M2', engine_rule: rule, href: u.products.interactive + '#' + a.anchor, title: u.title, task: a.title,
      why: 'Voraussetzung gelöst; weiter im Explorable mit der nächsten noch nicht bearbeiteten Aufgabe. Freitext wird nicht automatisch bewertet – vergleichen Sie danach selbst mit der Musterlösung.', rationale: d.rationale }; }
  }
  return { rule: 'M3', engine_rule: 'RE', href: '#lernstand', title: 'Lernstand', task: 'Alle Aufgaben einmal bearbeitet',
    why: 'Alles einmal bearbeitet. Behalten zeigt erst ein späterer Abruf: Anki-Karten wiederholen; fällige Prüfaufgaben stehen unten (nur zur Information).', rationale: '' };
}
function recommendExam(lib, now) {
  const order = examOrder(lib, now);
  for (const u of order) {   // P1: a delayed check is due – the strongest evidence Mastery can observe
    for (const tr of u.tracks) {
      const st = EMT.kcStatus(tr.data, workbenchEvents(tr));
      for (const kc of tr.data.kcs) if (st[kc.id] === 'RETEST_DUE') {
        const task = tr.data.tasks.find(t => t.role === 'retest' && t.kc_id === kc.id) || tr.data.tasks.find(t => t.role === 'retest');
        return { rule: 'P1', engine_rule: 'RETEST_DUE', href: tr.href, title: tr.label, task: task ? 'Prüfaufgabe „' + task.title + '“' : kc.label,
          why: 'Eine spätere Prüfung ist fällig: Ihre erste selbstständige Lösung liegt mindestens 20 Stunden zurück. Eine neue Aufgabe jetzt ohne Hinweise zu lösen ist der stärkste Nachweis, den Mastery beobachten kann.' + examNote(u, now), rationale: '' };
      }
    }
    const rec = practiceRecord(u), st = EMT.kcStatus(u.adaptive_track, rec.policy), tried = new Set(rec.policy.filter(e => e.type === 'attempt').map(e => e.task));
    for (const kc of u.adaptive_track.kcs) if (st[kc.id] === 'RETEST_DUE') {
      const a = u.assessments.find(x => x.competency_ids[0] === kc.id && !tried.has(x.id));
      if (a) return { rule: 'P1', engine_rule: 'RETEST_DUE', href: u.products.interactive + '#' + a.anchor, title: u.title + ' · Interaktiv', task: a.title,
        why: 'Eine spätere Prüfung ist fällig (≥ 20 Stunden nach der ersten selbstständigen Lösung). Diese noch nicht bearbeitete Aufgabe derselben Kompetenz ohne Hinweise lösen.' + examNote(u, now), rationale: '' };
    }
  }
  for (const u of order) {   // P2: exam-near tasks (transfer, contrast, evidence tasks) not yet attempted / not yet solved without help
    const rec = practiceRecord(u), tried = new Set(rec.policy.filter(e => e.type === 'attempt').map(e => e.task));
    const a = u.assessments.find(x => (x.role === 'transfer' || x.role === 'contrast') && !tried.has(x.id));
    if (a) return { rule: 'P2', engine_rule: a.role, href: u.products.interactive + '#' + a.anchor, title: u.title + ' · Interaktiv', task: a.title,
      why: 'Prüfungsnah: eine Transfer- oder Kontrastaufgabe, noch nicht bearbeitet. Unter Prüfungsbedingungen lösen – ohne Hinweis, ohne Lösung, ohne Tutor.' + examNote(u, now), rationale: '' };
    for (const tr of u.tracks) {
      const ev = workbenchEvents(tr), st = EMT.kcStatus(tr.data, ev);
      if (Object.values(st).some(s => !DONE.includes(s))) { const d = EMT.decide(tr.data, ev), t = d.next_task && tr.data.tasks.find(x => x.id === d.next_task);
        return { rule: 'P2', engine_rule: d.rule, href: tr.href, title: tr.label, task: t ? t.title : tr.label,
          why: 'Prüfungsnah: In dieser Übungsstrecke ist noch eine Kompetenz nicht ohne Hilfe gelöst. Versuchen Sie es zuerst ohne Hinweise.' + examNote(u, now), rationale: d.rationale }; }
    }
  }
  const u = order[0];
  return { rule: 'P3', engine_rule: 'mock', href: u ? u.products.workbook : '#lernstand', title: u ? u.title : 'Lernstand', task: 'Arbeitsbuch unter Prüfungsbedingungen',
    why: 'Prüfungsnahe Aufgaben sind bearbeitet und keine spätere Prüfung ist fällig. Eine Probeklausur gibt es für diese Einheit nicht; nächster Ersatz: das Arbeitsbuch (PDF) mit Zeitlimit, ohne Lösungsteil, auf Papier. Mastery bewertet Papierlösungen nicht.' + (u ? examNote(u, now) : ''), rationale: '' };
}
function recommend(lib, mode, now) {
  mode = MODES[mode] ? mode : 'adaptive'; now = now || new Date();
  if (mode === 'free') return { mode, rule: 'F0', engine_rule: '–', href: null, title: 'Freies Lernen', task: 'Kein Vorschlag – Sie wählen',
    why: 'Im freien Lernen schiebt Mastery nichts an. Wählen Sie unten unter „Selbst wählen“ eine beliebige Aufgabe, Übungsstrecke, ein Produkt oder eine Szene; Ihre Handlungen werden wie immer aufgezeichnet und im Lernstand ausgewiesen.', rationale: '' };
  return Object.assign({ mode }, mode === 'exam' ? recommendExam(lib, now) : recommendAdaptive(lib));
}

function dueRetests(lib) {
  const out = [];
  for (const u of lib.units) for (const tr of u.tracks) {
    const st = EMT.kcStatus(tr.data, workbenchEvents(tr));
    for (const kc of tr.data.kcs) if (st[kc.id] === 'RETEST_DUE') {
      const task = tr.data.tasks.find(t => t.role === 'retest' && t.kc_id === kc.id) || tr.data.tasks.find(t => t.role === 'retest');
      out.push({ kc: kc.label, task: task ? task.title : null, href: tr.href, where: tr.label });
    }
  }
  return out;
}

/* ------------------------------------------------------------ Anki due data (scheduling data from the learner's own export) */
let ANKI_STATS = undefined;
/* Same rule as anki_stats.due_counts: due once the due instant has passed, overdue when it passed more than a day ago. */
function ankiDue(st, nowMs) {
  const out = { due: 0, overdue: 0, later: 0, without_due: 0, known: false, decks: {} };
  for (const c of (st && st.cards) || []) {
    const d = out.decks[c.deck] = out.decks[c.deck] || { due: 0, overdue: 0 };
    if (!c.due_at) { out.without_due++; continue; }
    out.known = true; const t = Date.parse(c.due_at);
    if (t > nowMs) out.later++; else if (nowMs - t >= 864e5) { out.overdue++; d.overdue++; } else { out.due++; d.due++; }
  }
  return out;
}

/* ------------------------------------------------------------ evidence present / missing per course (contract "Evidence levels") */
const LEVELS = [
  ['consumed', 'Inhalte geöffnet', 'Einträge', 'Lesen, Hören, Ansehen – nie ein Kompetenznachweis.'],
  ['retrieval', 'Abruf in Anki', 'Wiederholungen', 'Abruf aus Ihrem Anki-Export; kein Nachweis komplexer Anwendung.'],
  ['assisted', 'mit Hilfe richtig', 'Kompetenzen', 'Richtig nach Hinweis, Lösung, Tutor-Brief oder Beispiel.'],
  ['independent', 'selbstständig richtig', 'Kompetenzen', 'Regelbasiert geprüft, ohne Hilfe, sofort.'],
  ['delayed', 'später selbstständig richtig', 'Kompetenzen', 'Andere Aufgabe, ≥ 20 Stunden nach der ersten selbstständigen Lösung.'],
  ['transfer', 'Transfer selbstständig richtig', 'Kompetenzen', 'Transferaufgabe ohne Hilfe regelbasiert richtig.'],
  ['unverified', 'ungeprüfte Urteile', 'Einträge', 'Freitext, Selbsteinschätzung, Probeklausur-Selbstbewertung: nicht geprüft.']];
const COMPETENCE_LEVELS = ['independent', 'delayed', 'transfer'];   // only missing competence evidence is flagged
function evidenceByCourse(lib, led, prog, anki) {
  const idx = scopeIndex(lib), byId = Object.fromEntries(led.events.map(e => [e.id, e])), groups = [];
  for (const u of lib.units) {
    const key = u.course ? 'course:' + u.course.slug : 'unit:' + u.slug;
    let g = groups.find(x => x.key === key);
    if (!g) groups.push(g = { key, title: u.course ? u.course.title : u.title, kind: u.course ? 'Kurs' : 'Einheit', units: [], comps: new Set(), sets: { assisted: new Set(), independent: new Set(), delayed: new Set(), transfer: new Set() }, consumed: 0, retrieval: anki ? 0 : null, unverified: 0 });
    g.units.push(u.slug);
    if (anki) for (const d of anki.decks || []) if (d.name === u.anki.deck || d.name.startsWith(u.anki.deck + '::')) g.retrieval += d.reviews;
  }
  const groupOf = slug => groups.find(g => g.units.includes(slug));
  for (const c of prog.competencies) {
    const g = groupOf(c.unit); if (!g) continue; const id = c.unit + '|' + c.competency; g.comps.add(id);
    if (c.counts.assisted && c.refs.assisted.some(r => byId[r] && byId[r].result === 'correct')) g.sets.assisted.add(id);
    if (c.counts.independent) g.sets.independent.add(id);
    if (c.delayed) g.sets.delayed.add(id);
    if (c.refs.independent.some(r => { const e = byId[r], ref = e && taskRef(idx, e.store, e.record, e.task); return ref && ref.role === 'transfer'; })) g.sets.transfer.add(id);
  }
  for (const e of led.events) {
    const g = e.unit && groupOf(e.unit); if (!g || e.archived) continue;
    if (e.kind === 'view') g.consumed++;
    if (e.result === 'unverified' || e.kind === 'self_rating' || e.kind === 'exam') g.unverified++;
  }
  return groups.map(g => ({ key: g.key, title: g.title, kind: g.kind, total: g.comps.size,
    counts: { consumed: g.consumed, retrieval: g.retrieval, assisted: g.sets.assisted.size, independent: g.sets.independent.size, delayed: g.sets.delayed.size, transfer: g.sets.transfer.size, unverified: g.unverified } }));
}

/* ------------------------------------------------------------ views */
const ACT = { attempt: 'Versuch', hint: 'Hinweis', solution: 'Lösung angesehen', tutor: 'Tutor-Brief', guided: 'Geführte Hilfe (Voraussetzung)' };
function modeSwitch(mode) {
  const note = el('p', { class: 'm-mode-note', id: 'mode-note' }, MODES[mode][1]);
  return el('fieldset', { class: 'm-modes', id: 'mode', 'data-mode': mode }, el('legend', { class: 'm-label' }, 'Lernmodus'),
    el('div', { class: 'm-seg' }, Object.entries(MODES).map(([k, [label]]) => el('label', { class: 'm-seg-opt' },
      el('input', { type: 'radio', name: 'mode', value: k, checked: k === mode ? true : null, onchange: e => { if (e.target.checked) { setPref('mode', k); rerenderStart(); } } }), el('span', {}, label)))), note);
}
function recWhy(rec) {
  return el('details', { class: 'm-why-rec', id: 'next-why' }, el('summary', {}, 'Warum?'),
    el('dl', { class: 'm-dl' }, el('dt', {}, 'Modus'), el('dd', { 'data-why-mode': rec.mode }, MODES[rec.mode][0]),
      el('dt', {}, 'Begründung'), el('dd', {}, rec.why),
      el('dt', {}, 'Regel'), el('dd', {}, el('code', {}, rec.rule), rec.engine_rule && rec.engine_rule !== '–' ? [' · Engine-Regel ', el('code', {}, rec.engine_rule)] : null),
      rec.rationale ? [el('dt', {}, 'Übungslogik'), el('dd', {}, rec.rationale)] : null,
      el('dt', {}, 'Grundlage'), el('dd', {}, 'Beobachtete Lernhandlungen in diesem Browser; keine Punktzahl, keine Prognose. Der Vorschlag ist unverbindlich.')));
}
function nextCard(rec) {
  return el('article', { class: 'm-card m-next', id: 'next', 'data-rule': rec.rule, 'data-engine-rule': rec.engine_rule, 'data-mode': rec.mode, 'aria-labelledby': 'h-next' },
    el('p', { class: 'm-kicker' }, rec.mode === 'free' ? 'Freies Lernen' : 'Empfohlene nächste Lernhandlung', el('span', { class: 'm-mode-chip' }, MODES[rec.mode][0])),
    el('h2', { class: 'm-h2 m-next-task', id: 'h-next' }, rec.task), el('p', { class: 'm-next-where' }, rec.title),
    el('p', { class: 'm-next-why' }, rec.why),
    recWhy(rec),
    el('div', { class: 'm-row' }, rec.href ? el('a', { class: 'ds-btn ds-btn-primary', href: rec.href, id: 'next-link' }, 'Öffnen') : null,
      el('button', { type: 'button', class: 'ds-btn', id: 'override', onclick: () => { const h = document.getElementById('h-choose'); if (h) { h.setAttribute('tabindex', '-1'); h.focus(); h.scrollIntoView({ block: 'start' }); } } }, 'Selbst wählen')));
}
function continueCard(items) {
  const shown = items.slice(0, 6), rest = items.slice(6);
  const li = (it, i) => el('li', { class: 'm-item', 'data-item': it.key, 'data-state': it.state },
    el('a', { class: 'm-item-title', href: it.href, id: i === 0 ? 'continue-link' : null }, it.title),
    el('span', { class: 'm-item-where' }, it.where),
    el('span', { class: 'm-item-state m-st-' + it.state }, OPEN_STATE[it.state]),
    el('span', { class: 'm-item-when' }, 'zuletzt ' + when(it.last) + (it.attempts ? ' · ' + it.attempts + (it.attempts === 1 ? ' Versuch' : ' Versuche') : '') + (it.helps ? ' · ' + it.helps + (it.helps === 1 ? ' Hilfe' : ' Hilfen') : '')));
  return el('article', { class: 'm-card', id: 'continue', 'aria-labelledby': 'h-continue' },
    el('p', { class: 'm-kicker' }, 'Weiter, wo Sie aufgehört haben'),
    items.length ? [el('h2', { class: 'm-h2', id: 'h-continue' }, items.length === 1 ? 'Eine offene Aufgabe' : items.length + ' offene Aufgaben'),
      el('p', { class: 'm-note' }, 'Begonnen, aber noch nicht ohne Hilfe gelöst – neueste zuerst. Nichts verfällt über Nacht: Eine Aufgabe bleibt hier, bis Sie sie selbstständig lösen.'),
      el('ol', { class: 'm-items', id: 'in-progress' }, shown.map(li)),
      rest.length ? el('details', { class: 'm-more' }, el('summary', {}, rest.length + ' weitere'), el('ol', { class: 'm-items' }, rest.map((it, i) => li(it, i + 6)))) : null]
      : [el('h2', { class: 'm-h2', id: 'h-continue' }, 'Noch nichts bearbeitet'), el('p', {}, 'Beginnen Sie mit dem empfohlenen Schritt oder wählen Sie selbst.')]);
}
function gapsCard(gaps) {
  return el('article', { class: 'm-card', id: 'gaps', 'aria-labelledby': 'h-gaps' }, el('p', { class: 'm-kicker' }, 'Beobachtete Lücken'),
    el('h2', { class: 'm-h2', id: 'h-gaps' }, gaps.length ? gaps.length + (gaps.length === 1 ? ' Kompetenz' : ' Kompetenzen') + ' noch nicht ohne Hilfe gelöst' : 'Keine beobachteten Lücken'),
    gaps.length ? el('ul', { class: 'm-gaps' }, gaps.map(g => el('li', { 'data-gap': g.c.competency, 'data-status': g.c.status, 'data-unit': g.c.unit },
      el('p', { class: 'm-gap-head' }, el('strong', {}, g.c.label), el('span', { class: 'm-state-chip m-st-' + g.c.status }, STATUS[g.c.status])),
      el('p', { class: 'm-gap-obs' }, el('span', { class: 'm-label' }, 'Beobachtung: '),
        (g.last ? 'zuletzt ' + (g.last.result === 'correct' ? 'richtig mit Hilfe' : RESULT[g.last.result] || g.last.result || 'Versuch') + ' bei „' + (g.ref ? g.ref.title : g.last.task) + '“ am ' + when(g.last.at) : 'Versuche ohne lesbaren Zeitpunkt') +
        (g.c.counts.unassisted + g.c.counts.assisted > 1 ? ' · ' + (g.c.counts.unassisted + g.c.counts.assisted) + ' Versuche' : '') + (g.helps ? ' · ' + g.helps + (g.helps === 1 ? ' Hilfe' : ' Hilfen') : '') + '.',
        g.cat ? el('span', { class: 'm-gap-cat', 'data-category': g.cat.id }, ' Fehlerkategorie: „' + g.cat.label + '“.') : null),
      el('p', { class: 'm-gap-links' }, g.ref ? el('a', { href: g.ref.href }, 'Daran arbeiten') : null, g.ref ? ' · ' : null, el('a', { href: '#lernstand' }, 'Woher? (Lernstand)')))))
      : el('p', { class: 'm-note' }, 'Gezeigt werden nur Kompetenzen mit Versuchen, die noch nicht ohne Hilfe richtig waren. Nicht Bearbeitetes ist keine Lücke, sondern fehlender Nachweis (rechts).'));
}
function goalsCard(now) {
  const list = COURSES || [], body = list.length ? el('ul', { class: 'm-goals' }, list.map(c => {
    const g = c.goal || {}, d = g.exam_date ? daysUntil(g.exam_date, now) : null;
    return el('li', { 'data-course-goal': c.slug, 'data-days': d === null ? '' : String(d) }, el('p', { class: 'm-goal-title' }, c.title),
      g.exam_date ? el('p', { class: 'm-goal-date' }, el('span', { class: 'm-goal-days' }, distance(d)), ' · ' + dateDE(g.exam_date)) : el('p', { class: 'm-note' }, 'Kein Prüfungstermin hinterlegt.'),
      g.exam_format ? el('p', { class: 'm-goal-line' }, el('span', { class: 'm-label' }, 'Format: '), g.exam_format) : null,
      g.target ? el('p', { class: 'm-goal-line' }, el('span', { class: 'm-label' }, 'Ziel: '), g.target) : null);
  })) : el('p', { class: 'm-note' }, 'Noch kein Kurs importiert. Prüfungstermin, Format und Ziel tragen Sie je Kurs unter Kurse ein.');
  return el('article', { class: 'm-card m-side-card', id: 'goals', 'aria-labelledby': 'h-goals' }, el('h2', { class: 'm-h3', id: 'h-goals' }, 'Prüfungen und Ziele'), body,
    el('p', { class: 'm-note' }, 'Nur Information. Mastery leitet daraus keine Tagesquote, keine Erinnerung und keinen Plan ab. ', el('a', { href: '#kurse' }, 'Bearbeiten unter Kurse')));
}
function ankiDueCard(now) {
  const st = ANKI_STATS, card = el('article', { class: 'm-card m-side-card', id: 'anki-due', 'aria-labelledby': 'h-anki-due' }, el('h2', { class: 'm-h3', id: 'h-anki-due' }, 'Anki'));
  if (!st) { card.append(el('p', { class: 'm-note' }, 'Keine Anki-Planungsdaten geladen. Optional: Export der Mastery-Stapel unter ', el('a', { href: '#lernstand' }, 'Lernstand'), ' freigeben. Anki plant die Wiederholungen.')); return card; }
  const n = ankiDue(st, now.getTime());
  card.dataset.due = String(n.due); card.dataset.overdue = String(n.overdue);
  card.append(el('p', { class: 'm-badge', id: 'anki-due-label' }, 'Planungsdaten aus Anki, kein Kompetenznachweis'));
  if (!n.known) card.append(el('p', { class: 'm-note' }, 'Dieser Export enthält keine Fälligkeiten (älterer Stand). Bitte erneut exportieren und unter Lernstand laden.'));
  else card.append(el('dl', { class: 'm-figures' }, el('div', {}, el('dt', {}, 'fällig'), el('dd', { 'data-anki': 'due' }, String(n.due))), el('div', {}, el('dt', {}, 'überfällig'), el('dd', { 'data-anki': 'overdue' }, String(n.overdue))), el('div', {}, el('dt', {}, 'später'), el('dd', { 'data-anki': 'later' }, String(n.later)))),
    el('p', { class: 'm-note' }, 'Stand Ihres Exports vom ' + when(st.imported_at) + '; was Sie seitdem in Anki wiederholt haben, fehlt hier. Wiederholen Sie in Anki – Mastery plant nichts.'));
  return card;
}
function evidenceCard(groups) {
  return el('article', { class: 'm-card m-side-card', id: 'evidence', 'aria-labelledby': 'h-evidence' }, el('h2', { class: 'm-h3', id: 'h-evidence' }, 'Nachweise: vorhanden und fehlend'),
    groups.map(g => el('section', { class: 'm-ev', 'data-evidence-group': g.key }, el('h3', { class: 'm-h4' }, g.kind + ': ' + g.title),
      el('table', { class: 'm-evtable' }, el('caption', { class: 'ds-sr' }, 'Nachweisstufen für ' + g.title),
        el('tbody', {}, LEVELS.map(([k, label, unit, note]) => { const v = g.counts[k], missing = v === 0 && COMPETENCE_LEVELS.includes(k);
          return el('tr', { 'data-level': k, 'data-count': v === null ? '' : String(v), class: missing ? 'm-missing' : v === null ? 'm-unknown' : '' },
            el('th', { scope: 'row', title: note }, label), el('td', {}, v === null ? '–' : String(v), unit === 'Kompetenzen' && g.total ? el('small', {}, ' von ' + g.total) : el('small', {}, ' ' + unit)),
            el('td', {}, missing ? el('span', { class: 'm-miss' }, 'fehlt') : v === null ? el('small', {}, 'keine Daten') : '')); }))))),
    el('p', { class: 'm-note' }, 'Stufen streng getrennt; Geöffnetes und Selbsteinschätzungen sind nie Kompetenznachweis. Behalten gilt erst nach einer späteren selbstständigen Lösung einer neuen Aufgabe. ', el('a', { href: '#lernstand' }, 'Herkunft jeder Zahl im Lernstand')));
}
function chooseCard(lib) {
  return el('section', { class: 'm-card m-choose', id: 'choose', 'aria-labelledby': 'h-choose' }, el('p', { class: 'm-kicker' }, 'Immer möglich'),
    el('h2', { class: 'm-h2', id: 'h-choose' }, 'Selbst wählen'),
    el('p', { class: 'm-note' }, 'Jede Aufgabe, jede Übungsstrecke, jedes Produkt – unabhängig vom Vorschlag und vom Modus.'),
    el('div', { class: 'm-choose-grid' }, lib.units.map(u => el('div', { class: 'm-choose-unit', 'data-choose-unit': u.slug },
      el('h3', { class: 'm-h4' }, u.course ? u.course.title + ' · ' + u.title : u.title),
      el('ul', { class: 'm-choose-list' }, u.tracks.map(tr => el('li', {}, el('a', { href: tr.href, 'data-choose': 'track' }, tr.label))),
        el('li', {}, el('a', { href: u.products.interactive, 'data-choose': 'interactive' }, 'Interaktiv (alle Abschnitte)')),
        el('li', {}, el('a', { href: u.products.textbook, 'data-choose': 'textbook' }, 'Lehrbuch (PDF)'), ' · ', el('a', { href: u.products.workbook, 'data-choose': 'workbook' }, 'Arbeitsbuch (PDF)'))),
      el('details', { class: 'm-more' }, el('summary', {}, u.assessments.length + ' Aufgaben im Interaktiv'),
        el('ul', { class: 'm-choose-list' }, u.assessments.map(a => el('li', {}, el('a', { href: u.products.interactive + '#' + a.anchor, 'data-choose': 'task', 'data-task': a.id }, a.title), el('small', { class: 'm-note' }, ' ' + (ROLE_DE[a.role] || a.role))))))))),
    (lib.motion_demos || []).length ? el('p', { class: 'm-choose-motion' }, el('span', { class: 'm-label' }, 'Mastery Motion: '), lib.motion_demos.flatMap((d, i) => [i ? ' · ' : '', el('a', { href: d.href, 'data-choose': 'motion' }, d.title)])) : null);
}
const ROLE_DE = { core: 'Kernaufgabe', transfer: 'Transfer', contrast: 'Kontrast', similar: 'ähnliche Aufgabe', retest: 'spätere Prüfung', practice: 'Übung' };
function libraryCards(lib) {
  const out = [];
  let lastCourse = null;
  const ordered = lib.units.slice().sort((a, b) => (a.course ? 1 : 0) - (b.course ? 1 : 0) || String((a.course || {}).title || '').localeCompare(String((b.course || {}).title || '')) || ((a.chapter || {}).order || 0) - ((b.chapter || {}).order || 0));
  for (const u of ordered) {
    if (u.course && u.course.slug !== lastCourse) { lastCourse = u.course.slug; out.push(el('h3', { class: 'm-h3 m-course-head', 'data-course-head': u.course.slug }, 'Kurs: ' + u.course.title, ' ', el('a', { class: 'm-note', href: '#kurse' }, 'Kursübersicht'))); }
    const card = el('article', { class: 'm-card m-unit', 'data-unit': u.slug, 'data-course': u.course ? u.course.slug : null },
      el('p', { class: 'ds-eyebrow' }, u.course ? 'Kapitel ' + u.chapter.order + ' · ' + u.course.title + ' (privat, nur auf diesem Rechner)' : u.private ? 'Private Einheit (nur auf diesem Rechner)' : 'Einheit'), el('h3', { class: 'm-h2' }, u.title),
      el('p', { class: 'm-badge' }, u.source_mode === 'synthetic' ? 'Synthetische Referenzeinheit' : 'Quellengebundene Einheit', ' · fachliche Prüfung durch Menschen ausstehend'));
    const plist = el('ul', { class: 'm-products' }, PRODUCTS.map(([k, label, note]) => el('li', {},
      el('a', { href: u.products[k], 'data-product': k, download: k === 'anki' ? 'Anki.apkg' : null }, label), el('small', {}, note))));
    card.append(plist);
    // Audio is a modality of the same unit (docs/AUDIO.md); it exists only after `mastery audio` (listed by /api/audio).
    const audioHref = String(u.products.interactive || '').replace(/Interaktiv\/index\.html$/, 'Audio/index.html');
    if (AUDIO.has(audioHref)) plist.append(el('li', {}, el('a', { href: audioHref, 'data-product': 'audio' }, 'Hören (Audio)'),
      el('small', {}, 'Vorschau, Wiederholung mit Abrufpausen, Fehlvorstellungen, mündliche Prüfung – Zuhören allein ist kein Nachweis')));
    if (u.tracks.length) card.append(el('h4', { class: 'm-h4' }, 'Üben mit Rückmeldung'), el('ul', { class: 'm-products' }, u.tracks.map(tr => el('li', {},
      el('a', { href: tr.href, 'data-product': 'workbench' }, tr.label), el('small', {}, 'Regelbasierte Prüfung von Zahlen, Ausdrücken und Rechenschritten; Hinweise; Tutor-Brief.')))));
    out.push(card);
  }
  return out;
}
function viewStart(lib) {
  const now = new Date(), p = prefs(), [led, prog] = ledgerNow(lib), rec = recommend(lib, p.mode, now), due = dueRetests(lib);
  GOALS = Object.fromEntries((COURSES || []).filter(c => c.goal).map(c => [c.slug, c.goal]));
  const s = el('section', { id: 'start', class: 'm-view m-space', 'aria-labelledby': 'h-start', 'data-mode': p.mode },
    el('header', { class: 'm-space-head' }, el('div', {}, el('h1', { id: 'h-start', class: 'm-h1 m-display' }, 'Lernraum'),
      el('p', { class: 'm-lead' }, 'Ihr durchgehender Arbeitsplatz: offene Aufgaben, beobachtete Lücken, Nachweise und Prüfungen an einem Ort. Kein Tagesziel, kein Zurücksetzen um Mitternacht – eine Aufgabe darf Stunden, Tage oder Wochen dauern.')),
      modeSwitch(p.mode)));
  s.append(el('div', { class: 'm-space-grid' },
    el('div', { class: 'm-space-main' }, nextCard(rec), continueCard(inProgress(lib, led, prog)), gapsCard(observedGaps(lib, led, prog))),
    el('aside', { class: 'm-side', 'aria-label': 'Prüfungen, Anki und Nachweise' }, goalsCard(now), ankiDueCard(now), evidenceCard(evidenceByCourse(lib, led, prog, ANKI_STATS)))));
  s.append(chooseCard(lib));
  const library = el('section', { class: 'm-library', 'aria-labelledby': 'h-library' }, el('h2', { class: 'm-h2 m-section-head', id: 'h-library' }, 'Bibliothek'), libraryCards(lib));
  if ((lib.motion_demos || []).length) library.append(el('article', { class: 'm-card', id: 'motion-demos' }, el('p', { class: 'ds-eyebrow' }, 'Mastery Motion (Demo-Szenen, synthetische Zahlen)'),
    el('h3', { class: 'm-h2' }, 'Mathematik in Bewegung'),
    el('p', { class: 'm-note' }, 'Schritt für Schritt oder an der Zeitachse ziehen; an Wendepunkten zuerst vorhersagen, dann aufdecken. Formelterme und Bildobjekte sind farbgleich gekoppelt.'),
    el('ul', { class: 'm-products' }, lib.motion_demos.map(d => el('li', {}, el('a', { href: d.href, 'data-motion': d.id }, d.title), el('small', {}, d.claim))))));
  library.append(el('article', { class: 'm-card', id: 'due' }, el('p', { class: 'ds-eyebrow' }, 'Fällige spätere Prüfungen (nur zur Information)'),
    due.length ? el('ul', {}, due.map(d => el('li', { 'data-due': d.kc }, d.kc + (d.task ? ' – Prüfaufgabe „' + d.task + '“' : '') + ' in ', el('a', { href: d.href }, d.where))))
      : el('p', {}, 'Keine. Eine Prüfaufgabe wird frühestens 20 Stunden nach einer selbstständigen Lösung fällig.'),
    el('p', { class: 'm-note' }, 'Mastery erinnert nicht und plant keine Wiederholungen. Die Wiederholung plant allein Anki (FSRS).')));
  library.append(ankiCard(lib), limitsCard());
  s.append(library);
  return s;
}
function rerenderStart() {
  const old = document.getElementById('start'); if (!old || !LIB) return;
  const fresh = viewStart(LIB); fresh.hidden = old.hidden; old.replaceWith(fresh);
  const r = fresh.querySelector('#mode input[name="mode"]:checked'); if (r) r.focus();
}

function ankiCard(lib) {
  const box = el('article', { class: 'm-card', id: 'anki' }, el('p', { class: 'ds-eyebrow' }, 'Anki'), el('h2', { class: 'm-h2' }, 'Karten importieren – sicher'));
  for (const u of lib.units) {
    const changed = el('div', { class: 'm-anki-report', 'data-unit': u.slug }, el('p', { class: 'm-note' }, 'Änderungsbericht wird geladen …'));
    box.append(el('p', {}, el('a', { class: 'ds-btn', href: u.products.anki, download: 'Anki.apkg', 'data-product': 'anki' }, 'Anki.apkg herunterladen'), ' ', u.anki.deck, ' · ', String(u.anki.notes), ' Notizen'), changed);
    fetch(u.anki.report, { cache: 'no-store' }).then(r => r.json()).then(rep => {
      const last = (rep.history || []).slice(-1)[0];
      changed.replaceChildren(...[
        el('p', { 'data-restamped': String(rep.restamped.length) }, rep.restamped.length ? 'Letzte Erstellung: ' + rep.restamped.length + ' Notiz(en) neu oder geändert – nur diese aktualisiert der Import.' : 'Letzte Erstellung: keine Notiz geändert – ein erneuter Import ändert nichts.'),
        last ? el('details', {}, el('summary', {}, 'Zuletzt geänderte Notizen (' + when(last.built_at) + ')'), el('ul', {}, last.restamped.slice(0, 40).map(k => el('li', {}, el('code', {}, k))))) : null,
        rep.update_delta.retirement_candidates.length ? el('p', { class: 'm-note' }, rep.update_delta.retirement_candidates.length + ' Notiz(en) gibt es nicht mehr; Anki löscht sie beim Import nicht – bei Bedarf selbst löschen.') : null].filter(Boolean));
    }).catch(() => changed.replaceChildren(el('p', { class: 'm-note' }, 'Kein Änderungsbericht gefunden.')));
  }
  box.append(el('ol', { class: 'm-steps' },
    el('li', {}, 'Anki am Computer öffnen (vorher synchronisieren, falls Sie AnkiWeb nutzen).'),
    el('li', {}, 'Datei → Importieren … → die heruntergeladene Anki.apkg wählen.'),
    el('li', {}, 'Im Importdialog die Voreinstellungen lassen: Notizen aktualisieren „falls neuer“, Notiztypen aktualisieren „falls neuer“. Nichts auf „immer“ stellen.'),
    el('li', {}, 'Importieren. Ihre Wiederholungshistorie und Fälligkeiten bleiben erhalten: Das Paket enthält keine Planungsdaten, Karten werden über stabile IDs wiedererkannt, unveränderte Notizen bleiben unberührt.'),
    el('li', {}, 'Wiederholen in Anki. Mastery plant nichts selbst.')),
    el('p', { class: 'm-note' }, 'Geprüft wurde der Import automatisch gegen eine Wegwerf-Sammlung (Anki 26.9.3, Python-Bibliothek), nicht in der Desktop-App oder auf dem Handy.'));
  return box;
}

function limitsCard() {
  return el('article', { class: 'm-card m-limits', id: 'limits' }, el('p', { class: 'ds-eyebrow' }, 'Ehrliche Grenzen'), el('ul', {},
    el('li', {}, 'Ob Mastery Lernen verbessert, ist nicht gemessen (Lernwirkungsstudie: NOT_RUN). Zustände hier sind Näherungsanzeigen im Produkt.'),
    el('li', {}, 'Die Attention-Einheit ist fachlich nicht unabhängig geprüft; Zahlen sind synthetisch. Quellen stehen im Explorable.'),
    el('li', {}, 'Freitext wird nicht bewertet. Regelbasiert geprüft werden nur Zahlen, Ausdrücke und Rechenschritte der Übungsstrecke.'),
    el('li', {}, 'Ein Lernender, ein Browser: Der Lernstand liegt im Browser dieser Adresse (Port 8765). Anderer Browser oder Port = anderer Lernstand. Regelmäßig sichern.'),
    el('li', {}, 'Nicht getestet: Handy/Tablet, Screenreader im Detail, Import in die Anki-Desktop-App.'),
    el('li', {}, 'Der Tutor ist kein Live-Tutor: Mastery kopiert nur einen Brief. Was Claude oder ChatGPT antworten, prüft Mastery nicht.'),
    el('li', {}, 'Kurse: Import, Inventar, Vollständigkeit, Kapitelplan, Pakete und Bau laufen offline und ohne Modell. Das Erarbeiten eines Kapitels braucht eine Claude-Code-Sitzung (Ihr Abo) oder einen Menschen – Mastery ruft selbst kein Modell auf.')));
}

/* ------------------------------------------------------------ Lernstand: one evidence ledger, every number explains itself */
/* The ledger (assets/mastery_ledger.js, parity-tested with mastery/ledger.py) merges all learner stores of this browser.
   This view only presents it: every number is a button that names its rule, the events behind it and what it does not
   measure. No percentage, no score, no streak. */
const PRODUCT = { workbench: 'Übungsstrecke', explorable: 'Interaktiv', motion: 'Mastery Motion', chapter_app: 'Kapitel-App', submission: 'Abgabe' };
const LKIND = { attempt: 'Versuch', prediction: 'Vorhersage', reveal: 'Aufgedeckt', mission: 'Auftrag geprüft', view: 'Abschnitt geöffnet', self_rating: 'Selbsteinschätzung (Karte)', exam: 'Probeklausur', attempt_start: 'Versuch begonnen', submission: 'Lösung abgegeben', check: 'Zahlenprüfung', review: 'Rückmeldung', unknown: 'unbekannter Eintrag' };
const HELPNAME = { hint: 'Hinweis', solution: 'Lösung angesehen', tutor: 'Tutor-Brief', guided: 'Geführte Hilfe', support: 'Beispiel/Kontrast gezeigt' };
const RESULT = { pass: 'stimmt', fail: 'stimmt nicht', not_tested: 'nicht geprüft', correct: 'richtig', incorrect: 'nicht richtig', partial: 'teilweise', invalid: 'nicht lesbar', unverified: 'unbewertet (Freitext)', wrong: 'falsch', met: 'erreicht', not_met: 'nicht erreicht', skipped_prediction: 'ohne Vorhersage' };
const SOURCE = { deterministic: 'regelbasiert', unjudged: 'nicht bewertet', self_report: 'Selbstauskunft', agent_judgement: 'Sprachmodell außerhalb von Mastery', human_rubric: 'Mensch' };
const ROLE = { practice: 'Übung', evidence: 'Nachweisaufgabe', retest: 'spätere Prüfung' };
const TQ = { date_only: 'nur Datum bekannt', invalid: 'Zeitangabe unlesbar', missing: 'ohne Zeitangabe', future: 'Zeit liegt in der Zukunft – nicht gewertet' };
const NOT_GENERAL = 'Gezählt werden beobachtete Handlungen in diesem Browser. Lernwirkung ist nicht gemessen (NOT_RUN); was Sie außerhalb von Mastery können, sieht Mastery nicht.';
const WHY = {
  unassisted: ['Versuche ohne Hilfe', 'Alle geprüften oder unbewerteten Versuche dieser Kompetenz (nicht lesbare Eingaben ausgenommen), vor denen es weder zu derselben Aufgabe eine Hilfe gab noch in den 20 Stunden davor eine Hilfe zu einer Aufgabe derselben Kompetenz. Richtig oder falsch spielt hier keine Rolle.', 'Ob der Versuch richtig war; ob Sie die Aufgabe jetzt ohne Mastery lösen könnten.'],
  assisted: ['Versuche mit Hilfe', 'Versuche dieser Kompetenz, vor denen zur selben Aufgabe ein Hinweis, die Lösung, ein Tutor-Brief, eine geführte Hilfe oder ein automatisch gezeigtes Beispiel lag – oder in den 20 Stunden davor eine solche Hilfe zu einer Aufgabe derselben Kompetenz.', 'Wie viel die Hilfe beigetragen hat. Jede Hilfe macht den Versuch „mit Hilfe“, auch eine kleine.'],
  unverified: ['davon Freitext, unbewertet', 'Versuche, deren Antwort Freitext war. Mastery bewertet Freitext nicht; diese Versuche ändern keinen Zustand.', 'Ob die Antwort fachlich stimmt.'],
  retries: ['wiederholte Versuche', 'Versuche an einer Aufgabe, an der es vorher schon einen Versuch gab (Wiederholung derselben Aufgabe).', 'Ob die Wiederholung besser war.'],
  hint: ['Hinweise', 'Geöffnete Hinweise zu Aufgaben dieser Kompetenz (jede Stufe einzeln).', 'Ob der Hinweis verstanden wurde.'],
  solution: ['Lösung angesehen', 'Wie oft die Musterlösung einer Aufgabe dieser Kompetenz geöffnet wurde.', 'Ob die Lösung nachvollzogen wurde.'],
  tutor: ['Tutor-Briefe', 'Erstellte oder gesendete Tutor-Briefe zu Aufgaben dieser Kompetenz. Was der Tutor (ein Sprachmodell außerhalb von Mastery) antwortet, sieht Mastery nicht.', 'Inhalt und Qualität des Tutor-Gesprächs.'],
  guided: ['Geführte Hilfen', 'Geöffnete Voraussetzungs-Lektionen, Kontrollfragen dazu und Fehlstrategie-Beispiele für Aufgaben dieser Kompetenz.', 'Ob die Voraussetzung jetzt sitzt.'],
  support: ['Beispiele/Kontraste', 'Nach einer falschen Antwort automatisch gezeigte durchgerechnete Beispiele, Kontraste oder Schrittfokus für diese Kompetenz.', 'Ob das Beispiel gelesen wurde.'],
  independent: ['selbstständig richtig', 'Regelbasiert als richtig geprüfte Versuche ohne Hilfe (gleiche Regel wie oben), mit lesbarer Zeit, nicht in der Zukunft, aus der aktuellen Aufgabenfassung.', 'Behalten über die Zeit und Transfer auf neue Aufgabentypen.'],
  first_independent: ['erste selbstständige Lösung', 'Zeitpunkt des frühesten selbstständig richtigen Versuchs dieser Kompetenz.', 'Wie sicher die Lösung war.'],
  latest_independent: ['letzte selbstständige Lösung', 'Zeitpunkt des jüngsten selbstständig richtigen Versuchs dieser Kompetenz.', 'Ob Sie es jetzt noch können.'],
  delayed: ['späterer Nachweis', 'Erste selbstständig richtige Lösung einer anderen Aufgabe derselben Kompetenz, mindestens 20 Stunden nach einer früheren selbstständigen Lösung (echte verstrichene Zeit, keine Kalendertage). Die Stunden zählen ab der frühesten passenden Lösung.', 'Langfristiges Behalten; eine einzelne spätere Lösung ist eine Stichprobe.'],
  status: ['Zustand', 'Regel der Übungslogik (policy.kc_status, im Browser EMT.kcStatus): kein Versuch → noch nicht geprüft; nur falsch → begonnen; nur mit Hilfe richtig → mit Hilfe gelöst; selbstständig richtig → ohne Hilfe gelöst; ≥ 20 h danach → spätere Prüfung fällig; zwei selbstständige Lösungen verschiedener Aufgaben ≥ 20 h auseinander → später erneut ohne Hilfe gelöst.', 'Ein Zustand ist keine Note und keine Wahrscheinlichkeit, dass Sie es können.'],
  basis: ['Evidenzbasis', 'Woraus die selbstständigen Lösungen bestehen: nur Auswahl-/Ankreuzaufgaben → nur Wiedererkennen; mindestens eine selbst erzeugte Zahl, ein Ausdruck oder Rechenschritte → Produktion.', 'Ob ein Beweis oder eine Begründung selbst konstruiert werden kann (Freitext wird nicht bewertet).'],
  store_read: ['gelesene Einträge', 'Alle Einträge dieses Speichers in diesem Browser (localStorage), unverändert gelesen.', 'Einträge in anderen Browsern, auf anderen Geräten oder unter anderen Ports.'],
  store_included: ['in der Zeitleiste', 'Einträge, die als Lernhandlung in die Zeitleiste eingehen – auch unbekannte oder alte, dann gekennzeichnet.', 'Ob die Handlung lernwirksam war.'],
  store_excluded: ['ausgelassen', 'Einträge, die keine eigene Lernhandlung sind: Entscheidungen der Übungslogik (engine_decision), doppelte Einträge des Aktionsprotokolls im Explorable (mirror_duplicate, dieselbe Handlung steht im Entscheidungsprotokoll) und unlesbare Einträge (malformed).', 'Nichts davon wird gelöscht; der Speicher bleibt unverändert.'],
  coverage_with: ['mit selbst erzeugter Lösung', 'Kompetenzen dieses Kapitels, für die es mindestens eine selbstständig richtige, regelbasiert geprüfte Lösung mit Produktion (Zahl, Ausdruck, Rechenschritte) gibt – in Übungsstrecke oder Interaktiv.', 'Ob die Kompetenz vollständig beherrscht wird; eine Lösung ist eine Stichprobe.'],
  coverage_without: ['ohne selbst erzeugte Lösung', 'Kompetenzen dieses Kapitels ohne selbstständig richtige Produktion: nicht bearbeitet, nur mit Hilfe, nur Wiedererkennen oder nur unbewerteter Freitext.', 'Was Sie außerhalb von Mastery dazu schon können.'],
  motion_predictions: ['Vorhersagen', 'Abgegebene Vorhersagen vor dem Aufdecken in dieser Szene (aktuelle Szenenfassung).', 'Können: Vorhersagen sind Lernhandlungen, kein Nachweis.'],
  motion_correct: ['davon zutreffend', 'Vorhersagen, die der Szenen-Prüfer als zutreffend erkannt hat (regelbasiert).', 'Verständnis; eine Vorhersage kann geraten sein.'],
  motion_reveals: ['aufgedeckt', 'Aufgedeckte Schritte, auch ohne Vorhersage.', 'Ob der Schritt verstanden wurde.'],
  motion_missions: ['Aufträge geprüft', 'Abgegebene Regler-Aufträge dieser Szene.', 'Können außerhalb der Szene.'],
  motion_met: ['davon erreicht', 'Aufträge, deren Zielbedingung der Szenen-Prüfer als erfüllt erkannt hat.', 'Ob der Weg dorthin verstanden wurde.'],
  timeline: ['Einträge', 'Lernhandlungen in der Zeitleiste nach den gewählten Filtern.', 'Lernzeit oder Aufmerksamkeit.'],
  anki_cards: ['Karten', 'Karten aus Mastery-Stapeln („Exam Mastery::…“) in der von Ihnen exportierten Anki-Datei.', 'Karten außerhalb der Mastery-Stapel; Können.'],
  anki_reviews: ['Wiederholungen', 'Einträge der Anki-Wiederholungshistorie (revlog) zu diesen Karten mit Antwortknopf; manuelle Umplanungen nicht mitgezählt.', 'Lernerfolg. Anki-Planungsdaten sind kein Kompetenznachweis.'],
  anki_lapses: ['Lapses', 'Anki-Zähler „lapses“ der Karte: wie oft eine gelernte Karte vergessen wurde (Taste „Nochmal“ in der Wiederholung).', 'Ob Sie die Kompetenz beherrschen.'],
  anki_interval: ['aktuelles Intervall', 'Anki-Feld „ivl“: Abstand bis zur nächsten Wiederholung in Tagen, von Anki/FSRS geplant.', 'Behalten: das Intervall ist eine Planungsgröße.'],
};
let LEDGER = null, PROGRESS = null, TL_FILTER = { course: '', unit: '', product: '' }, TL_LIMIT = 100;
function ledgerNow(lib) {
  const storage = { [TKEY]: readJSON(TKEY), [PKEY]: readJSON(PKEY), [MKEY]: readJSON(MKEY), [LKEY]: readJSON(LKEY), 'em-submission-v1': window.MasterySubmit ? window.MasterySubmit.store() : null };
  LEDGER = window.MasteryLedger.buildLedger(storage, lib); PROGRESS = window.MasteryLedger.summarize(LEDGER, lib);
  return [LEDGER, PROGRESS];
}
function taskTitles(lib) {
  const out = {};
  for (const u of lib.units) {
    for (const tr of u.tracks) for (const t of tr.data.tasks) out['em-tutor-v1\u0000' + tr.store_key + '\u0000' + t.id] = t.title;
    for (const a of u.assessments) out['em-practice-v1\u0000' + u.practice_store.unit_id + '\u0000' + a.id] = a.title;
  }
  return out;
}
/* A number with its "Woher?" button: data-num, data-why = rule key; refs = ledger ids behind it. */
function num(value, why, refs, box) {
  const b = el('button', { type: 'button', class: 'm-n', 'data-num': String(value), 'data-why': why, 'aria-label': value + ' – Woher?', title: 'Woher?' }, String(value));
  b.addEventListener('click', () => explain(box, why, refs || [], value, b)); return b;
}
function stampText(iso) { return iso ? when(iso) : '–'; }
function dateCell(iso, why, refs, box) {
  if (!iso) return '–';
  const b = el('button', { type: 'button', class: 'm-n m-date', 'data-num': iso, 'data-why': why, title: 'Woher?' }, stampText(iso));
  b.addEventListener('click', () => explain(box, why, refs || [], stampText(iso), b)); return b;
}
function explain(box, why, refs, value, anchor) {
  const [title, rule, not] = WHY[why], byId = Object.fromEntries((LEDGER ? LEDGER.events : []).map(e => [e.id, e]));
  const host = anchor && anchor.closest('.m-scroll'); if (host && host.nextElementSibling !== box) host.after(box);   // explanation right below the table that holds the number
  box.hidden = false;
  box.replaceChildren(el('p', { class: 'm-why-h' }, el('strong', {}, 'Woher? '), title + ': ' + value),
    el('p', {}, el('strong', {}, 'Regel: '), rule),
    refs.length ? el('details', { open: refs.length <= 8 ? true : null }, el('summary', {}, 'Daten: ' + refs.length + ' Einträge aus Ihrem Browser'),
      el('ul', { class: 'm-why-refs' }, refs.slice(0, 50).map(id => { const e = byId[id]; return el('li', {}, e ? stampText(e.at) + ' · ' + (e.kind === 'help' ? HELPNAME[e.help] : LKIND[e.kind] || e.type) + (e.result ? ' · ' + (RESULT[e.result] || e.result) : '') + ' · ' : '', el('code', {}, id)); })))
      : el('p', {}, el('strong', {}, 'Daten: '), 'keine passenden Einträge.'),
    el('p', { class: 'm-not' }, el('strong', {}, 'Was das nicht misst: '), not + ' ' + NOT_GENERAL),
    el('button', { type: 'button', class: 'ds-btn m-why-close', onclick: () => { box.hidden = true; } }, 'Schließen'));
  box.focus();
}
const whyBox = () => el('div', { class: 'm-why', role: 'region', 'aria-label': 'Woher? Erklärung', tabindex: '-1', hidden: true });
const unitHead = u => u.course ? 'Kurs ' + u.course.title + ' · Kapitel ' + u.chapter.order + ': ' + u.title : 'Einheit: ' + u.title;

function storesCard(led) {
  const box = whyBox(), NAMES = { 'em-tutor-v1': ['Übungsstrecken', 'Versuche, Hinweise, Lösungen, Tutor-Briefe, geführte Hilfen je Übungsstrecke'], 'em-practice-v1': ['Interaktiv (Explorable)', 'Entscheidungsprotokoll mit Prüfergebnis und datensparsames Aktionsprotokoll (Export em-practice-evidence-v1)'],
    'em-motion-v1': ['Mastery Motion', 'Vorhersagen, Aufdecken, Regler-Aufträge'], 'em-learn-v2': ['Kapitel-App', 'Lernhandlungen der älteren Kapitel-App, falls unter dieser Adresse genutzt'],
    'em-submission-v1': ['Abgaben', 'Lösung abgeben: Versuch, Abgabe, Zahlenprüfung, Selbsteinschätzung, eingefügte Rückmeldung – vom lokalen Server in ~/Mastery/submissions gespeichert, nie Kompetenznachweis'] };
  const byStore = s => led.events.filter(e => e.store === s.store).map(e => e.id);
  return el('div', { class: 'm-card', id: 'sources' }, el('h2', { class: 'm-h2' }, 'Woher kommen die Daten?'),
    el('p', {}, 'Mastery speichert jede Lernhandlung dort, wo sie passiert – getrennt nach Produkt, alle im Browser dieser Adresse. Diese Seite liest alle Speicher, ändert keinen und führt sie zu einem Verlauf zusammen (Lernstand-Register ', el('code', {}, led.schema), '). Jede Zahl ist anklickbar: „Woher?“ nennt Regel, Einträge und was sie nicht misst.'),
    el('p', { class: 'm-note', id: 'mirror-note' }, 'Warum ist ein exportiertes Explorable-Protokoll (em-practice-evidence-v1) manchmal leer, obwohl Sie geübt haben? Übungsstrecken wie Backpropagation speichern ihren Verlauf getrennt (em-tutor-v1). Das Explorable führt zwei Protokolle derselben Handlungen: das Entscheidungsprotokoll mit Prüfergebnis und ein Aktionsprotokoll ohne Antworten für den Export. Hier zählt jede Handlung genau einmal.'),
    el('div', { class: 'm-scroll' }, el('table', { class: 'm-table' }, el('thead', {}, el('tr', {}, ['Speicher', 'Inhalt', 'gelesen', 'in der Zeitleiste', 'ausgelassen'].map(h => el('th', { scope: 'col' }, h)))),
      el('tbody', {}, led.stores.map(s => el('tr', { 'data-store': s.store }, el('th', { scope: 'row' }, NAMES[s.store][0], el('div', {}, el('code', {}, s.store))), el('td', {}, s.present ? NAMES[s.store][1] : 'in diesem Browser nicht vorhanden'),
        el('td', {}, num(s.read, 'store_read', [], box)), el('td', {}, num(s.included, 'store_included', byStore(s), box)),
        el('td', {}, num(Object.values(s.excluded).reduce((a, b) => a + b, 0), 'store_excluded', [], box), Object.keys(s.excluded).length ? el('small', { class: 'm-note' }, ' (' + Object.entries(s.excluded).map(([k, v]) => k + ': ' + v).join(', ') + ')') : null)))))),
    box);
}
function competencyCards(lib, prog) {
  const out = el('div', { id: 'competencies' }, el('h2', { class: 'm-h2' }, 'Je Kompetenz'));
  const HEAD = ['Kompetenz', 'Zustand', 'Evidenzbasis', 'ohne Hilfe', 'mit Hilfe', 'davon Freitext (unbewertet)', 'wiederholt', 'Hilfen', 'selbstständig richtig', 'erste / letzte selbstständige Lösung', 'späterer Nachweis (≥ 20 h)'];
  for (const u of lib.units) {
    const rows = prog.competencies.filter(c => c.unit === u.slug);
    const scopes = [...new Set(rows.map(c => c.scope))];
    const card = el('div', { class: 'm-card', 'data-unit': u.slug, 'data-course': u.course ? u.course.slug : null }, el('h3', { class: 'm-h3' }, unitHead(u)));
    const box = whyBox();
    for (const sc of scopes) {
      const rs = rows.filter(c => c.scope === sc), first = rs[0], src = first.product;
      card.append(el('h4', { class: 'm-h4' }, (PRODUCT[src] || src) + ': ' + first.scope_title),
        el('p', { class: 'm-note' }, src === 'explorable' ? 'Interaktiv: Zahlenaufgaben werden regelbasiert geprüft, Freitext nicht. Zuordnung über die erste Kompetenz der Aufgabe.' : 'Übungsstrecke: Zahl, Ausdruck und Rechenschritte werden regelbasiert geprüft.'),
        el('div', { class: 'm-scroll' }, el('table', { class: 'm-table m-kc' }, el('thead', {}, el('tr', {}, HEAD.map(h => el('th', { scope: 'col' }, h)))),
          el('tbody', {}, rs.map(c => { const n = c.counts, r = c.refs;
            const helps = ['hint', 'solution', 'tutor', 'guided', 'support'].filter(h => n[h]).map(h => el('span', { class: 'm-help' }, num(n[h], h, r[h], box), ' ' + WHY[h][0]));
            return el('tr', { 'data-kc': c.competency, 'data-source': src, 'data-status': c.status, 'data-basis': c.basis, 'data-assisted': String(n.assisted), 'data-unassisted': String(n.unassisted), 'data-unverified': String(n.unverified), 'data-independent': String(n.independent), 'data-delayed': c.delayed ? c.delayed.at : '' },
              el('th', { scope: 'row' }, c.label),
              el('td', {}, el('button', { type: 'button', class: 'm-n m-state', 'data-num': c.status, 'data-why': 'status', onclick: e => explain(box, 'status', r.independent.concat(r.assisted), STATUS[c.status] || c.status, e.currentTarget) }, STATUS[c.status] || c.status)),
              el('td', {}, el('button', { type: 'button', class: 'm-n m-state', 'data-num': c.basis, 'data-why': 'basis', onclick: e => explain(box, 'basis', r.independent, BASIS[c.basis] || c.basis, e.currentTarget) }, BASIS[c.basis] || c.basis)),
              el('td', {}, num(n.unassisted, 'unassisted', r.unassisted, box)), el('td', {}, num(n.assisted, 'assisted', r.assisted, box)),
              el('td', {}, num(n.unverified, 'unverified', r.unverified, box)), el('td', {}, num(n.retries, 'retries', r.retries, box)),
              el('td', {}, helps.length ? helps : 'keine'), el('td', {}, num(n.independent, 'independent', r.independent, box)),
              el('td', {}, dateCell(c.first_independent, 'first_independent', r.independent.slice(0, 1), box), c.latest_independent && c.latest_independent !== c.first_independent ? [' / ', dateCell(c.latest_independent, 'latest_independent', r.independent.slice(-1), box)] : null),
              el('td', {}, c.delayed ? [dateCell(c.delayed.at, 'delayed', [c.delayed.ref], box), el('small', { class: 'm-note' }, ' nach ', num(c.delayed.after_hours, 'delayed', [c.delayed.ref], box), ' Stunden')] : 'noch keiner'));
          })))));
    }
    card.append(box); out.append(card);
  }
  return out;
}
function coverageCard(lib, prog) {
  const box = whyBox(), card = el('div', { class: 'm-card', id: 'coverage' }, el('h2', { class: 'm-h2' }, 'Abdeckung je Kapitel'),
    el('p', { class: 'm-note' }, 'Welche Kompetenzen eines Kapitels haben mindestens eine selbst erzeugte, regelbasiert geprüfte Lösung ohne Hilfe – und welche nicht. Keine Quote: Eine Kompetenz ohne Nachweis ist ein Hinweis, wo Sie als Nächstes üben können.'));
  const why = it => it.basis === 'recognition_only' ? 'nur Wiedererkennen geprüft' : it.attempted ? 'nur mit Hilfe, falsch oder unbewertet' : 'noch nicht bearbeitet';
  for (const ch of prog.chapters) {
    const u = lib.units.find(x => x.slug === ch.unit), refsOf = ids => prog.competencies.filter(c => c.unit === ch.unit && ids.includes(c.competency)).flatMap(c => c.refs.independent);
    const withIt = ch.items.filter(i => i.basis === 'production'), without = ch.items.filter(i => i.basis !== 'production');
    card.append(el('section', { class: 'm-cov', 'data-unit': ch.unit, 'data-course': ch.course, 'data-with': String(withIt.length), 'data-without': String(without.length) }, el('h3', { class: 'm-h3' }, unitHead(u)),
      el('p', {}, el('strong', {}, 'Mit selbst erzeugter Lösung: '), num(withIt.length, 'coverage_with', refsOf(ch.with_production), box), withIt.length ? ' – ' + withIt.map(i => i.label).join(', ') : ''),
      el('p', {}, el('strong', {}, 'Ohne: '), num(without.length, 'coverage_without', [], box)),
      without.length ? el('ul', { class: 'm-cov-list' }, without.map(i => el('li', { 'data-competency': i.competency }, i.label, el('small', { class: 'm-note' }, ' – ' + why(i))))) : null));
  }
  card.append(box);
  return card;
}
const SUBTYPE = { solution_reveal: 'Bewertungsschema und Musterlösung gezeigt', self_assessment: 'Selbsteinschätzung je Kriterium', model_review: 'eingefügte Modell-Rückmeldung (FEEDBACK_UNVERIFIED)', human_review: 'Bewertung durch einen Menschen' };
const subTitle = (lib, e) => { if (e.product !== 'submission') return null; const u = lib.units.find(x => x.slug === e.unit), a = u && u.assessments.find(x => x.id === e.task); return a ? a.title : null; };
function timelineCard(lib, led) {
  const titles = taskTitles(lib), box = whyBox(), list = el('ol', { class: 'm-tl', id: 'timeline-list', reversed: true }), count = el('span', { id: 'timeline-count' });
  const courses = [...new Map(lib.units.filter(u => u.course).map(u => [u.course.slug, u.course.title]))];
  const sel = (id, label, opts, key) => el('label', { class: 'm-field-inline' }, label + ' ', el('select', { class: 'm-input', id, onchange: e => { TL_FILTER[key] = e.target.value; TL_LIMIT = 100; draw(); } },
    el('option', { value: '' }, 'alle'), opts.map(([v, t]) => el('option', { value: v, selected: TL_FILTER[key] === v ? true : null }, t))));
  const more = el('button', { type: 'button', class: 'ds-btn', id: 'timeline-more', onclick: () => { TL_LIMIT += 100; draw(); } }, 'Ältere anzeigen');
  const unitName = slug => { const u = lib.units.find(x => x.slug === slug); return u ? (u.course ? u.course.title + ' · ' : '') + u.title : null; };
  function draw() {
    const f = TL_FILTER, evs = led.events.filter(e => (!f.course || e.course === f.course) && (!f.unit || e.unit === f.unit) && (!f.product || e.product === f.product)).slice().reverse();
    count.replaceChildren(num(evs.length, 'timeline', [], box), ' Einträge');
    list.replaceChildren(...evs.slice(0, TL_LIMIT).map(e => {
      const title = titles[e.store + '\u0000' + e.record + '\u0000' + e.task] || titles[e.store + '\u0000' + e.record.replace(/@[^@]*$/, '') + '\u0000' + e.task] || subTitle(lib, e) || e.task, what = SUBTYPE[e.type] && e.product === 'submission' ? SUBTYPE[e.type] : e.kind === 'help' ? HELPNAME[e.help] || e.type : LKIND[e.kind] || e.type;
      return el('li', { class: 'm-tl-item', 'data-id': e.id, 'data-product': e.product, 'data-kind': e.kind, 'data-course': e.course, 'data-unit': e.unit },
        el('div', { class: 'm-tl-when' }, e.at ? stampText(e.at) : '–', e.t_quality !== 'exact' ? el('small', { class: 'm-badge' }, TQ[e.t_quality]) : null),
        el('div', { class: 'm-tl-what' }, el('strong', {}, what), title ? ' · ' + title : '', e.result ? ' → ' + (RESULT[e.result] || e.result) : '',
          el('div', { class: 'm-tl-tags' }, el('span', { class: 'm-tag' }, PRODUCT[e.product] || e.product), e.unit ? el('span', { class: 'm-tag' }, unitName(e.unit)) : null,
            e.assist ? el('span', { class: 'm-tag ' + (e.assist === 'assisted' ? 'm-tag-help' : 'm-tag-ind') }, e.assist === 'assisted' ? 'mit Hilfe' : 'ohne Hilfe') : null,
            e.source ? el('span', { class: 'm-tag' }, e.kind === 'help' && e.source === 'deterministic' ? 'vorbereitete Hilfe' : SOURCE[e.source] || e.source) : null,
            e.role ? el('span', { class: 'm-tag' }, ROLE[e.role]) : null, e.archived ? el('span', { class: 'm-tag' }, 'frühere Fassung') : null),
          e.note ? el('small', { class: 'm-note' }, e.note) : null,
          el('small', { class: 'm-prov' }, 'Herkunft: ', el('code', {}, e.id))));
    }));
    more.hidden = evs.length <= TL_LIMIT;
    if (!evs.length) list.replaceChildren(el('li', { class: 'm-note' }, 'Keine Lernhandlungen für diese Auswahl.'));
  }
  draw();
  return el('div', { class: 'm-card', id: 'timeline' }, el('h2', { class: 'm-h2' }, 'Zeitleiste'),
    el('p', { class: 'm-note' }, 'Alle Lernhandlungen dieses Browsers, neueste zuerst. Jeder Eintrag nennt Produkt, Prüfweg (regelbasiert, Selbstauskunft, nicht bewertet, Sprachmodell) und seine Herkunft im Speicher.'),
    el('div', { class: 'm-row m-filters' }, sel('tl-course', 'Kurs', courses, 'course'), sel('tl-unit', 'Kapitel/Einheit', lib.units.map(u => [u.slug, unitName(u.slug)]), 'unit'),
      sel('tl-product', 'Produkt', Object.entries(PRODUCT), 'product'), count), list, more, box);
}
function motionCard(lib, prog) {
  if (!prog.motion.length) return null;
  const box = whyBox();
  return el('div', { class: 'm-card', id: 'motion-progress' }, el('h2', { class: 'm-h2' }, 'Mastery Motion: Vorhersagen'),
    el('p', { class: 'm-note' }, 'Vorhersagen sind Lernhandlungen vor dem Aufdecken, kein Nachweis von Können. Sie ändern keinen Kompetenzzustand und keinen Wert oben.'),
    el('div', { class: 'm-scroll' }, el('table', { class: 'm-table' }, el('thead', {}, el('tr', {}, ['Szene', 'Vorhersagen', 'davon zutreffend', 'aufgedeckt', 'Aufträge geprüft', 'davon erreicht'].map(h => el('th', { scope: 'col' }, h)))),
      el('tbody', {}, prog.motion.map(m => { const d = (lib.motion_demos || []).find(x => x.id === m.scene);
        return el('tr', { 'data-motion-scene': m.scene, 'data-predictions': String(m.predictions.length) }, el('th', { scope: 'row' }, d ? el('a', { href: d.href }, d.title) : m.scene),
          el('td', {}, num(m.predictions.length, 'motion_predictions', m.predictions, box)), el('td', {}, num(m.predictions_correct.length, 'motion_correct', m.predictions_correct, box)),
          el('td', {}, num(m.reveals.length, 'motion_reveals', m.reveals, box)), el('td', {}, num(m.missions.length, 'motion_missions', m.missions, box)), el('td', {}, num(m.missions_met.length, 'motion_met', m.missions_met, box))); })))), box);
}
/* Optional Anki statistics: only from an export file the learner makes and chooses, only after an explicit consent. */
function ankiStatsTable(st, box) {
  const label = el('p', { class: 'm-badge', id: 'anki-stats-label' }, st.label);
  return [label, el('p', { class: 'm-note' }, 'Datei ', el('code', {}, st.file.name), ' · gelesen ' + when(st.imported_at) + ' · Karten anderer Stapel nicht ausgewertet: ', num(st.other_cards_ignored, 'anki_cards', [], box)),
    el('div', { class: 'm-scroll' }, el('table', { class: 'm-table', id: 'anki-stats-decks' }, el('thead', {}, el('tr', {}, ['Stapel', 'Karten', 'Wiederholungen', 'Lapses'].map(h => el('th', { scope: 'col' }, h)))),
      el('tbody', {}, st.decks.map(d => el('tr', { 'data-deck': d.name }, el('th', { scope: 'row' }, d.name), el('td', {}, num(d.cards, 'anki_cards', [], box)), el('td', {}, num(d.reviews, 'anki_reviews', [], box)), el('td', {}, num(d.lapses, 'anki_lapses', [], box))))))),
    el('details', {}, el('summary', {}, 'Je Karte'), el('div', { class: 'm-scroll' }, el('table', { class: 'm-table', id: 'anki-stats-cards' },
      el('thead', {}, el('tr', {}, ['Karte (Vorderseite)', 'Stapel', 'Status in Anki', 'Wiederholungen', 'Lapses', 'Intervall (Tage)', 'zuletzt wiederholt', 'fällig ab (Stand Export)'].map(h => el('th', { scope: 'col' }, h)))),
      el('tbody', {}, st.cards.map(c => el('tr', { 'data-guid': c.note_guid }, el('th', { scope: 'row' }, c.front || '–'), el('td', {}, c.deck), el('td', {}, c.queue),
        el('td', {}, num(c.reviews, 'anki_reviews', [], box)), el('td', {}, num(c.lapses, 'anki_lapses', [], box)), el('td', {}, num(c.interval_days, 'anki_interval', [], box)), el('td', {}, c.last_review ? when(c.last_review) : '–'), el('td', {}, c.due_at ? when(c.due_at) : '–'))))))),
    el('p', { class: 'm-not' }, el('strong', {}, 'Was das nicht misst: '), st.not_measured)];
}
function ankiStatsCard() {
  const box = whyBox(), out = el('div', { id: 'anki-stats-body' }), msg = el('p', { class: 'm-note', role: 'status', id: 'anki-stats-status' });
  const consent = el('input', { type: 'checkbox', id: 'anki-consent', onchange: () => { pick.disabled = !consent.checked; } });
  const pick = el('input', { type: 'file', id: 'anki-file', accept: '.apkg,.colpkg', disabled: true, onchange: e => {
    const f = e.target.files[0]; if (!f || !consent.checked) return;
    if (f.size > 30e6) { msg.textContent = 'Die Datei ist größer als 30 MB. Bitte nur die Mastery-Stapel ohne Medien exportieren.'; return; }
    msg.textContent = 'Datei wird lokal gelesen …';
    f.arrayBuffer().then(buf => { const b = new Uint8Array(buf); let s = ''; for (let i = 0; i < b.length; i += 32768) s += String.fromCharCode.apply(null, b.subarray(i, i + 32768));
      return api('api/anki-stats', { consent: true, filename: f.name, data_base64: btoa(s) }); })
      .then(r => { ANKI_STATS = r.stats; msg.textContent = 'Gelesen. Die temporäre Kopie ist gelöscht; gespeichert sind nur die Zahlen unten.'; draw(); rerenderStart(); })
      .catch(err => { msg.textContent = 'Nicht gelesen: ' + err.message; });
  } });
  const forget = el('button', { type: 'button', class: 'ds-btn', id: 'anki-forget', onclick: () => api('api/anki-stats/forget').then(() => { ANKI_STATS = null; msg.textContent = 'Anki-Statistik entfernt.'; draw(); rerenderStart(); }).catch(err => { msg.textContent = 'Nicht möglich: ' + err.message; }) }, 'Anki-Statistik entfernen');
  function draw() { out.replaceChildren(...(ANKI_STATS ? ankiStatsTable(ANKI_STATS, box) : [el('p', { class: 'm-note' }, 'Keine Anki-Statistik geladen.')])); forget.hidden = !ANKI_STATS; }
  if (ANKI_STATS === undefined) loadAnkiStats().then(draw);
  draw();
  return el('div', { class: 'm-card', id: 'anki-stats' }, el('h2', { class: 'm-h2' }, 'Anki-Statistik (optional, nur mit Ihrer Freigabe)'),
    el('p', {}, 'Mastery öffnet Ihre Anki-Sammlung nie. Wenn Sie möchten, exportieren Sie selbst die Mastery-Stapel aus Anki und geben Mastery genau diese Datei. Sie wird lokal in einem temporären Ordner gelesen und danach gelöscht; nur Zählwerte der Stapel „Exam Mastery::…“ bleiben in Ihrer Bibliothek (anki-stats/), bis Sie sie entfernen.'),
    el('ol', { class: 'm-steps' }, el('li', {}, 'Anki: Datei → Exportieren …'), el('li', {}, 'Format „Anki-Stapelpaket (.apkg)“, Stapel „Exam Mastery::…“ wählen, „Planungsdaten einschließen“ ankreuzen, Medien weglassen.'),
      el('li', {}, 'Falls Mastery das Format nicht lesen kann: zusätzlich „Unterstützung für ältere Anki-Versionen“ ankreuzen.'), el('li', {}, 'Hier zustimmen und die Datei wählen.')),
    el('label', { class: 'm-check' }, consent, ' Ich erlaube Mastery, diese von mir exportierte Datei einmal lokal zu lesen.'),
    el('div', { class: 'm-row' }, el('label', { class: 'm-field-inline', for: 'anki-file' }, 'Anki-Export wählen: '), pick, forget), msg, out, box);
}
function viewProgress(lib) {
  const [led, prog] = ledgerNow(lib);
  const s = el('section', { id: 'lernstand', class: 'm-view', 'aria-labelledby': 'h-ls' }, el('h1', { id: 'h-ls', class: 'm-h1' }, 'Lernstand'),
    el('p', { class: 'm-statement', id: 'proximal' }, 'Was Sie hier sehen, sind beobachtete Lernhandlungen in diesem Browser – Näherungsanzeigen innerhalb von Mastery, keine Messung von Lernen oder Können. Es gibt bewusst keinen Prozentwert, keine Punktzahl und keine Serien. „Mit Hilfe“ heißt: Hinweis, Lösung, Tutor-Brief, geführte Hilfe oder gezeigtes Beispiel zu dieser Aufgabe oder (bis 20 Stunden davor) zur selben Kompetenz. Behalten zeigt erst eine selbstständige Lösung nach echter verstrichener Zeit.'),
    el('p', { class: 'm-not', id: 'not-measured' }, el('strong', {}, 'Was das nicht misst: '), 'ob Mastery Ihr Lernen verbessert (nicht untersucht, NOT_RUN); was Sie außerhalb von Mastery, in Anki oder auf Papier können; Lernstände in anderen Browsern, Geräten oder unter anderen Ports; die fachliche Qualität von Freitext.'));
  s.append(storesCard(led), competencyCards(lib, prog), coverageCard(lib, prog));
  const mc = motionCard(lib, prog); if (mc) s.append(mc);
  s.append(timelineCard(lib, led), ankiStatsCard());
  return s;
}

function viewTutor(lib) {
  return el('section', { id: 'tutor', class: 'm-view', 'aria-labelledby': 'h-tu' }, el('h1', { id: 'h-tu', class: 'm-h1' }, 'Tutor'),
    el('div', { class: 'm-card' }, el('p', {}, 'Bei jeder Aufgabe – in der Übungsstrecke und im Explorable (nach einem eigenen Versuch) – gibt es „Tutor-Brief kopieren“. Der Brief enthält die verbindlichen Tutor-Regeln (R9), die Aufgabe, Ihre Versuche, genutzte Hinweise, die Quellen und Ihre Frage. Fügen Sie ihn in Claude oder ChatGPT ein; erst dann verlässt er den Rechner.'),
      el('ul', {}, el('li', {}, 'Bei Nachweisaufgaben (ähnliche Aufgabe ohne Hinweise, Transfer, spätere Prüfung) enthält der Brief keine Musterlösung.'),
        el('li', {}, 'Ein Tutor-Brief zählt als Hilfe: Die Aufgabe gilt danach als „mit Hilfe“ bearbeitet. Die Lösung zu sehen bleibt Ihre Entscheidung und wird ebenso vermerkt.'),
        el('li', {}, 'Urteile des Tutors über Freitext sind Modelleinschätzungen, keine Korrektur.')),
      el('ul', { class: 'm-products' }, lib.units.flatMap(u => [el('li', {}, el('a', { href: u.products.interactive }, 'Explorable: ' + u.title)), ...u.tracks.map(tr => el('li', {}, el('a', { href: tr.href }, 'Übungsstrecke: ' + tr.label)))]))));
}

/* ------------------------------------------------------------ courses: import wizard (local server API, no model calls) */
const PIPE = { NICHT_ERARBEITET: 'Nicht erarbeitet', PAKET_BEREIT: 'Paket bereit', ERARBEITET: 'Erarbeitet', GEBAUT: 'Gebaut', 'PRÜFUNG_AUSSTEHEND': 'Prüfung ausstehend' };
const QSTAT = { BLOCKERS: 'Blocker – nicht zur Prüfung geben', MAJOR_FINDINGS: 'schwere Befunde – vor der Prüfung beheben', MINOR_FINDINGS: 'nur leichte Befunde', NO_MACHINE_FINDINGS: 'ohne maschinellen Befund' };
function qualityLine(ch) {
  const q = ch.quality; if (!q) return null; const n = q.counts || {};
  return el('p', { class: 'm-quality', 'data-quality': q.status },
    el('strong', {}, 'Maschinelle Qualitätsprüfung: '), (QSTAT[q.status] || q.status) + ' (' + (n.blocker || 0) + ' Blocker, ' + (n.major || 0) + ' schwer, ' + (n.minor || 0) + ' leicht)' + (q.current ? '' : ', Stand des letzten Baus') + '. ',
    el('a', { href: q.report, 'data-quality-report': ch.id }, 'Qualitätsbericht öffnen'), el('span', { class: 'm-note' }, ' Ersetzt nicht Ihre fachliche Prüfung.'));
}
const KIND = { lecture_slides: 'Vorlesungsfolien', script: 'Skript', exercise: 'Übung', solution: 'Lösung', exam: 'Klausur', literature: 'Literatur', notebook: 'Notebook', other: 'Sonstiges' };
const FSTAT = { ok: 'gelesen', no_text: 'ohne Textebene', not_local: 'nicht lokal verfügbar', unsupported: 'nicht unterstützt', unreadable: 'nicht lesbar', ignored: 'ignoriert', symlink_skipped: 'Verknüpfung übersprungen' };
let COURSES = null, COURSE_ERR = null;
function api(path, body) {
  return fetch(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body || {}), cache: 'no-store' })
    .then(r => r.json().catch(() => ({})).then(j => r.ok ? j : Promise.reject(new Error(j.error || ('HTTP ' + r.status)))));
}
function busy(btn, msg, text, job) {
  btn.disabled = true; msg.textContent = text; msg.dataset.state = 'busy';
  return job().then(() => reload('#kurse')).then(() => { const m = document.getElementById(msg.id); if (m) { m.textContent = 'Fertig.'; m.dataset.state = 'done'; } })
    .catch(e => { btn.disabled = false; msg.textContent = 'Nicht möglich: ' + e.message; msg.dataset.state = 'error'; });
}
function pipeline(ch) {
  const order = Object.keys(PIPE), at = order.indexOf(ch.status);
  return el('ol', { class: 'm-pipe', 'aria-label': 'Status' }, order.map((k, i) => el('li', { class: i < at ? 'done' : i === at ? 'now' : '', 'aria-current': i === at ? 'step' : null },
    PIPE[k] + (k === 'ERARBEITET' && ch.author_label && i <= at ? ' (' + ch.author_label + ')' : ''))));
}
function chapterAction(c, ch) {
  const msg = el('p', { class: 'm-note', role: 'status', id: 'msg-' + c.slug + '-' + ch.id });
  const base = 'api/courses/' + c.slug + '/chapters/' + ch.id + '/';
  const packetBtn = label => { const b = el('button', { type: 'button', class: 'ds-btn', 'data-action': 'packet', onclick: () => busy(b, msg, 'Paket wird geschrieben …', () => api(base + 'packet')) }, label); return b; };
  const box = el('div', { class: 'm-action' });
  if (ch.products) box.append(el('a', { class: 'ds-btn', href: '/cards/' + c.slug + '/' + ch.id + '/' }, 'Anki-Karten und Feedback'));
  if (ch.stale) box.append(el('p', { class: 'm-badge m-stale', 'data-stale': '1' }, 'Quellen geändert seit dem Paket: ' + ch.stale.sources.slice(0, 4).join(', ') + ' – Paket erneuern und Kapitel überarbeiten.'));
  if (ch.status === 'NICHT_ERARBEITET') box.append(packetBtn('Paket erstellen'));
  if (ch.status === 'PAKET_BEREIT' && ch.instruction) {
    const copy = el('button', { type: 'button', class: 'ds-btn', onclick: () => { try { navigator.clipboard.writeText(ch.instruction.prompt); copy.textContent = 'Kopiert'; } catch (e) { copy.textContent = 'Bitte markieren und kopieren'; } } }, 'Auftrag kopieren');
    box.append(el('div', { class: 'm-instr', 'data-instruction': ch.id },
      el('p', {}, el('strong', {}, 'Erarbeiten: '), ch.instruction.statement),
      el('ol', { class: 'm-steps' }, el('li', {}, 'Terminal öffnen: ', el('code', {}, ch.instruction.command)),
        el('li', {}, 'Diesen Auftrag in die Claude-Code-Sitzung geben: ', el('code', { class: 'm-prompt' }, ch.instruction.prompt), ' ', copy),
        el('li', {}, 'Danach bauen (hier mit „Bauen“ oder im Terminal): ', el('code', {}, ch.instruction.then))),
      el('p', { class: 'm-note' }, 'Ein Mensch kann unit.json und authoring.json ebenso schreiben. Ohne diesen Schritt entsteht kein Kapitel – Mastery erfindet keine Inhalte.')), packetBtn('Paket erneuern'));
  }
  if (ch.status === 'ERARBEITET' || ch.rebuild_needed) { const b = el('button', { type: 'button', class: 'ds-btn ds-btn-primary', 'data-action': 'build', onclick: () => busy(b, msg, 'Vier Produkte werden gebaut (offline) …', () => api(base + 'build')) }, 'Bauen (vier Produkte)'); box.append(b); }
  if (ch.products) box.append(el('ul', { class: 'm-links' }, PRODUCTS.map(([k, label]) => el('li', {}, el('a', { href: ch.products[k], 'data-product': k, download: k === 'anki' ? 'Anki.apkg' : null }, label)))),
    el('p', { class: 'm-note' }, 'Fachliche Prüfung durch Menschen ausstehend; Lernwirkung nicht gemessen.'), qualityLine(ch));
  box.append(msg);
  return box;
}
const JOBST = { READY: 'bereit', RUNNING: 'läuft', PAUSED_LIMIT: 'pausiert (Nutzungslimit des Anbieters)', NEEDS_AUTHORIZATION: 'wartet auf Ihre Freigabe', STOPPED: 'angehalten', INTERRUPTED: 'unterbrochen', DONE: 'fertig', DONE_WITH_BLOCKERS: 'fertig, mit offenen Kapiteln', FAILED: 'fehlgeschlagen' };
const STEPST = { pending: 'offen', running: 'läuft', done: 'fertig', failed: 'fehlgeschlagen', blocked_quality: 'Qualitätsblocker', needs_human: 'Mensch erarbeitet' };
const AUTHOR_ACT = { author: 'erarbeiten', update: 'aktualisieren (Quellen geändert)', revise: 'überarbeiten (Qualitätsbefunde)', build: 'bauen' };
let AUTHOR_POLL = null;
function authorPanel(c) {
  const a = c.authoring || {}, job = a.job, auth = a.authorization, base = 'api/courses/' + c.slug + '/author';
  const msg = el('p', { class: 'm-note', role: 'status', id: 'msg-author-' + c.slug });
  const box = el('section', { class: 'm-author', 'data-author': c.slug, 'aria-labelledby': 'h-author-' + c.slug },
    el('h3', { class: 'm-h3', id: 'h-author-' + c.slug }, 'Kurs erarbeiten (KI)'),
    el('p', { class: 'm-note' }, 'Mastery erarbeitet Kapitel für Kapitel: Paket → Entwurf durch das freigegebene Modell → automatische Prüfung (Schema, Qualitätsgates) mit Rückmeldung an den Autor → Vorversion archivieren → übernehmen → vier Produkte bauen. Kapitel mit geänderten Quellen werden aktualisiert, Kapitel mit Blockern einmal überarbeitet. Ergebnisse bleiben „fachliche Prüfung ausstehend“.'));
  const todo = c.chapters.filter(ch => !ch.skip && (ch.status === 'NICHT_ERARBEITET' || ch.status === 'PAKET_BEREIT')).length;
  const stale = c.chapters.filter(ch => !ch.skip && ch.stale).length;
  box.append(el('p', { 'data-author-todo': String(todo) }, todo + ' Kapitel nicht erarbeitet, ' + stale + ' mit geänderten Quellen.'));
  if (auth) box.append(el('p', { class: 'm-note', 'data-author-auth': auth.provider }, el('strong', {}, 'Freigabe: '), auth.statement + ' Verbraucht: ' + auth.runs_used + ' von ' + auth.max_runs + '.'));
  const form = el('div', { class: 'm-row' });
  const runs = el('input', { type: 'number', class: 'm-input m-num', min: '1', max: '500', value: String(Math.max(2, todo * 2)), 'aria-label': 'Höchstzahl der Modellaufrufe', id: 'author-runs-' + c.slug });
  const prov = el('select', { class: 'm-input', 'aria-label': 'Anbieter', id: 'author-provider-' + c.slug },
    el('option', { value: 'claude_code_cli', disabled: a.providers && !a.providers.claude_code_cli, selected: !auth || auth.provider === 'claude_code_cli' }, 'Claude Code (Ihr Abo, kein API-Schlüssel)'), el('option', { value: 'manual', selected: !!auth && auth.provider === 'manual' }, 'Manuell (Mensch erarbeitet)'));
  const consent = el('input', { type: 'checkbox', id: 'author-consent-' + c.slug });
  const grant = el('button', { type: 'button', class: 'ds-btn', 'data-action': 'author-authorize', onclick: () => {
    if (!consent.checked) { msg.textContent = 'Bitte die Zustimmung ankreuzen.'; msg.dataset.state = 'error'; return; }
    busy(grant, msg, 'Freigabe wird gespeichert …', () => api(base, { action: 'authorize', consent: true, provider: prov.value, max_runs: parseInt(runs.value, 10) || 0 }));
  } }, auth ? 'Freigabe erneuern' : 'Freigeben');
  form.append(el('label', {}, 'Anbieter ', prov), el('label', {}, ' höchstens ', runs, ' Aufrufe'),
    el('label', { class: 'm-check' }, consent, ' Ich erlaube Mastery, mit meiner Anmeldung so viele Erarbeitungsaufrufe zu starten. Kursinhalte gehen dabei an den Anbieter; keine Websuche.'), grant);
  box.append(form);
  const running = a.running || (job && job.status === 'RUNNING');
  const row = el('div', { class: 'm-row' });
  const label = !job || ['DONE', 'DONE_WITH_BLOCKERS', 'STOPPED', 'FAILED'].includes(job.status) ? (stale && !todo ? 'Kurs aktualisieren' : 'Kurs erarbeiten') : 'Fortsetzen';
  const start = el('button', { type: 'button', class: 'ds-btn ds-btn-primary', 'data-action': 'author-start', disabled: !auth || running, onclick: () => busy(start, msg, 'Erarbeitung startet im Hintergrund …', () => api(base, { action: 'start' })) }, label);
  const halt = el('button', { type: 'button', class: 'ds-btn', 'data-action': 'author-stop', disabled: !running, onclick: () => busy(halt, msg, 'Wird angehalten …', () => api(base, { action: 'stop' })) }, 'Anhalten');
  row.append(start, halt); box.append(row);
  if (job) {
    box.append(el('p', { 'data-job-status': job.status }, el('strong', {}, 'Lauf: '), (JOBST[job.status] || job.status) + (job.message ? ' – ' + job.message : '') + ' (' + (job.runs_used || 0) + ' Modellaufrufe in diesem Lauf)'),
      el('ol', { class: 'm-steps' }, job.steps.map(st => el('li', { 'data-step': st.chapter, 'data-step-status': st.status },
        st.chapter + ': ' + (AUTHOR_ACT[st.action] || st.action) + ' – ' + (STEPST[st.status] || st.status) + (st.attempts ? ' (' + st.attempts + ' Versuch' + (st.attempts > 1 ? 'e' : '') + ')' : '') + (st.last_error ? ' – ' + st.last_error : '')))));
  }
  box.append(msg);
  clearTimeout(AUTHOR_POLL);
  if (running) AUTHOR_POLL = setTimeout(() => { if (location.hash === '#kurse') reload('#kurse'); }, 8000);
  return box;
}
/* Optional course goal: exam date, format, target. Information in the Lernraum only – no quota, reminder or plan. */
function goalForm(c) {
  const g = c.goal || {}, msg = el('p', { class: 'm-note', role: 'status', id: 'msg-goal-' + c.slug });
  const date = el('input', { type: 'date', class: 'm-input', id: 'goal-date-' + c.slug, value: g.exam_date || '' });
  const format = el('input', { type: 'text', class: 'm-input m-wide', id: 'goal-format-' + c.slug, value: g.exam_format || '', maxlength: '120', placeholder: 'z. B. 90 Minuten schriftlich, Fallaufgaben' });
  const target = el('input', { type: 'text', class: 'm-input m-wide', id: 'goal-target-' + c.slug, value: g.target || '', maxlength: '200', placeholder: 'z. B. Fallstudien selbstständig lösen' });
  const save = el('button', { type: 'button', class: 'ds-btn', id: 'goal-save-' + c.slug, 'data-action': 'goal', onclick: () => busy(save, msg, 'Ziel wird gespeichert …',
    () => api('api/courses/' + c.slug + '/goal', { goal: { exam_date: date.value, exam_format: format.value.trim(), target: target.value.trim() } })) }, 'Prüfung und Ziel speichern');
  return el('section', { class: 'm-goal', 'data-goal': c.slug, 'aria-labelledby': 'h-goal-' + c.slug }, el('h3', { class: 'm-h3', id: 'h-goal-' + c.slug }, 'Prüfung und Ziel (optional)'),
    el('p', { class: 'm-note' }, 'Erscheint im Lernraum mit den verbleibenden Tagen. Mastery leitet daraus keine Tagesquote, keine Erinnerung und keinen Plan ab; im Modus Prüfungsvorbereitung kommt der Kurs mit dem nächsten Termin zuerst.'),
    el('div', { class: 'm-goal-grid' }, el('label', { class: 'm-field', for: date.id }, 'Prüfungstermin', date), el('label', { class: 'm-field', for: format.id }, 'Prüfungsformat', format),
      el('label', { class: 'm-field m-span2', for: target.id }, 'Ihr Ziel', target)), el('div', { class: 'm-row' }, save), msg);
}
function coursePanel(c) {
  const n = c.counts, card = el('article', { class: 'm-card m-course', 'data-course': c.slug });
  card.append(el('p', { class: 'ds-eyebrow' }, 'Kurs · importiert ' + when(c.imported_at)), el('h2', { class: 'm-h2' }, c.title),
    el('p', { class: 'm-note' }, 'Quelle (nur gelesen): ', el('code', {}, c.source_root)),
    el('p', { class: 'm-counts', 'data-files': String(n.files), 'data-pages': String(n.pages) }, n.files + ' Dateien · ' + n.pages + ' Seiten/Folien (' + n.text_pages + ' mit Text, ' + n.vision_pages + ' brauchen Bildverständnis) · ' +
      Object.entries(n.kinds).map(([k, v]) => v + ' ' + (KIND[k] || k)).join(', ')));
  const msg = el('p', { class: 'm-note', role: 'status', id: 'msg-course-' + c.slug });
  const row = el('div', { class: 'm-row' });
  if (n.not_local) {
    const b = el('button', { type: 'button', class: 'ds-btn ds-btn-primary', id: 'materialize-' + c.slug, onclick: () => busy(b, msg, 'Dateien werden aus iCloud geladen …', () => api('api/courses/' + c.slug + '/materialize', { consent: true })) }, n.not_local + ' Datei(en) aus iCloud herunterladen');
    card.append(el('div', { class: 'm-icloud', 'data-not-local': String(n.not_local) }, el('p', {}, el('strong', {}, n.not_local + ' Datei(en) nicht lokal verfügbar. '), 'Sie liegen nur als iCloud-Platzhalter vor; Mastery hat sie nicht geöffnet. Auf Ihren Klick lädt macOS sie herunter (brctl download); nichts wird gelöscht oder verändert.'), b));
  }
  const re = el('button', { type: 'button', class: 'ds-btn', 'data-action': 'reimport', onclick: () => busy(re, msg, 'Kursordner wird neu eingelesen …', () => api('api/courses/' + c.slug + '/reimport')) }, 'Neu einlesen (Änderungen erkennen)');
  row.append(re); card.append(row, msg, goalForm(c), authorPanel(c));
  const main = c.warnings.filter(w => w.severity !== 'info'), info = c.warnings.filter(w => w.severity === 'info');
  card.append(el('h3', { class: 'm-h3' }, 'Vollständigkeit (' + main.length + ' Warnungen, ' + info.length + ' Hinweise)'),
    main.length ? el('ul', { class: 'm-warn' }, main.map(w => el('li', { 'data-code': w.code, class: 'sev-' + w.severity }, w.message))) : el('p', {}, 'Keine Warnungen.'),
    info.length ? el('details', {}, el('summary', {}, info.length + ' Hinweise'), el('ul', { class: 'm-warn' }, info.map(w => el('li', { 'data-code': w.code }, w.message)))) : null);
  card.append(el('details', { class: 'm-inv' }, el('summary', {}, 'Inventar: ' + c.files.length + ' Dateien'), el('div', { class: 'm-scroll' }, el('table', { class: 'm-table' },
    el('thead', {}, el('tr', {}, ['Datei', 'Art', 'Seiten', 'mit Text', 'Bildverständnis', 'Status'].map(h => el('th', { scope: 'col' }, h)))),
    el('tbody', {}, c.files.map(f => el('tr', { 'data-file': f.rel_path, 'data-status': f.status, 'data-kind': f.kind },
      el('th', { scope: 'row' }, f.rel_path), el('td', { title: f.kind_basis || '' }, KIND[f.kind] || f.kind), el('td', {}, f.pages == null ? '–' : String(f.pages)),
      el('td', {}, f.text_pages == null ? '–' : String(f.text_pages)), el('td', {}, f.pages == null ? '–' : String(f.vision_pages)),
      el('td', {}, (FSTAT[f.status] || f.status) + (f.duplicate_of ? ' · Duplikat' : '')))))))));
  const ids = c.chapters.map(ch => ch.id), planMsg = el('p', { class: 'm-note', role: 'status', id: 'msg-plan-' + c.slug });
  const rows = c.chapters.map(ch => {
    const title = el('input', { type: 'text', class: 'm-input', value: ch.title, 'aria-label': 'Titel von ' + ch.id, 'data-field': 'title', maxlength: '120' });
    const skip = el('input', { type: 'checkbox', 'data-field': 'skip', 'aria-label': 'Kapitel überspringen', checked: ch.skip });
    const order = el('input', { type: 'number', class: 'm-input m-num', value: String(ch.order), 'aria-label': 'Reihenfolge', 'data-field': 'order', min: '1' });
    const merge = el('select', { class: 'm-input', 'data-field': 'merge_into', 'aria-label': 'Zusammenführen mit' }, el('option', { value: '' }, '—'), ids.filter(x => x !== ch.id).map(x => el('option', { value: x }, x)));
    return el('tr', { 'data-chapter': ch.id, 'data-status': ch.status, class: ch.skip ? 'm-skip' : '' },
      el('td', {}, order), el('td', {}, title, el('div', { class: 'm-note' }, ch.sources.length + ' Quelle(n) · ' + ch.exercises.length + ' Übung(en) · ' + ch.solutions.length + ' Lösung(en)' + (ch.merged.length ? ' · zusammengeführt: ' + ch.merged.join(', ') : '')),
        ch.competencies_proposed.length ? el('details', {}, el('summary', {}, ch.competencies_proposed.length + ' Kompetenzen (Vorschlag)'), el('ul', {}, ch.competencies_proposed.map(k => el('li', { 'data-competency': k.id }, k.text, el('small', { class: 'm-note' }, ' – ' + k.basis + ', ' + k.provenance.map(p => p.rel_path.split('/').pop() + (p.page ? ' S. ' + p.page : '')).join('; ')))))) : null),
      el('td', {}, el('label', { class: 'm-check' }, skip, ' überspringen'), el('div', {}, merge)),
      el('td', {}, pipeline(ch), ch.skip ? el('p', { class: 'm-note' }, 'Übersprungen') : chapterAction(c, ch)));
  });
  const save = el('button', { type: 'button', class: 'ds-btn', id: 'plan-save-' + c.slug, onclick: () => {
    const ov = {};
    for (const tr of rows) { const id = tr.dataset.chapter, ch = c.chapters.find(x => x.id === id), o = {};
      const v = f => tr.querySelector('[data-field="' + f + '"]');
      if (v('title').value.trim() && v('title').value.trim() !== ch.title) o.title = v('title').value.trim();
      if (v('skip').checked !== !!ch.skip) o.skip = v('skip').checked;
      if (Number(v('order').value) !== ch.order) o.order = Number(v('order').value);
      if (v('merge_into').value) o.merge_into = v('merge_into').value;
      if (Object.keys(o).length) ov[id] = o; }
    busy(save, planMsg, 'Plan wird gespeichert …', () => api('api/courses/' + c.slug + '/plan', { overrides: { chapters: ov } }));
  } }, 'Planänderungen speichern');
  card.append(el('h3', { class: 'm-h3' }, 'Kapitelplan (Vorschlag – bearbeitbar)'),
    el('p', { class: 'm-note' }, 'Ein Kapitel pro Vorlesung; Übungen nach Titel, Inhalt oder Nummer zugeordnet; Klausuren gehören zu allen Kapiteln. Kompetenzen sind Vorschläge aus Folientiteln und Lernziel-Folien – deterministisch, ohne Modell.'),
    el('div', { class: 'm-scroll' }, el('table', { class: 'm-table m-plan' }, el('thead', {}, el('tr', {}, ['Nr.', 'Kapitel', 'Bearbeiten', 'Status und nächster Schritt'].map(h => el('th', { scope: 'col' }, h)))), el('tbody', {}, rows))),
    el('div', { class: 'm-row' }, save), planMsg);
  return card;
}
function viewCourses() {
  const msg = el('p', { class: 'm-note', role: 'status', id: 'import-status' });
  const path = el('input', { type: 'text', class: 'm-input m-wide', id: 'import-path', placeholder: '/Users/…/Studium/Kursordner', 'aria-describedby': 'import-help', autocomplete: 'off', spellcheck: 'false' });
  const title = el('input', { type: 'text', class: 'm-input', id: 'import-title', placeholder: 'optional', maxlength: '120' });
  const consent = el('input', { type: 'checkbox', id: 'import-materialize' });
  const run = el('button', { type: 'button', class: 'ds-btn ds-btn-primary', id: 'import-run', onclick: () => {
    if (!path.value.trim()) { msg.textContent = 'Bitte einen Ordnerpfad eingeben.'; return; }
    busy(run, msg, 'Kursordner wird gelesen (das kann bei großen Kursen eine Minute dauern) …', () => api('api/import', { path: path.value.trim(), title: title.value.trim() || null, materialize: consent.checked }));
  } }, 'Importieren');
  const s = el('section', { id: 'kurse', class: 'm-view', 'aria-labelledby': 'h-ku' }, el('h1', { id: 'h-ku', class: 'm-h1' }, 'Kurse'),
    el('p', { class: 'm-lead' }, 'Lehrveranstaltung importieren: Mastery liest Ihren Kursordner (Folien, Skripte, Übungen, Lösungen, Literatur, Altklausuren), zeigt, was erkannt wurde, prüft die Vollständigkeit, schlägt Kapitel und Kompetenzen vor und bereitet für jedes Kapitel ein Authoring-Paket vor.'),
    el('div', { class: 'm-card m-accent', id: 'import' }, el('h2', { class: 'm-h2' }, 'Kurs importieren'),
      el('label', { class: 'm-field', for: 'import-path' }, 'Ordnerpfad (Finder: Ordner wählen, ⌥⌘C kopiert den Pfad)'), path,
      el('label', { class: 'm-field', for: 'import-title' }, 'Titel des Kurses'), title,
      el('div', {}, el('label', { class: 'm-check' }, consent, ' iCloud-Platzhalter in diesem Ordner herunterladen (Ihre Zustimmung; sonst werden sie nur aufgelistet)')),
      el('div', { class: 'm-row' }, run), msg,
      el('p', { class: 'm-note', id: 'import-help' }, 'Nur Ordner in Ihrem Benutzerordner. Mastery liest nur und schreibt nichts in den Kursordner; Inventar, Pakete und Produkte liegen in Ihrer Bibliothek unter courses/. Erneuter Import desselben Ordners erkennt Änderungen.')));
  if (COURSE_ERR) s.append(el('p', { class: 'm-card' }, 'Kursdaten nicht verfügbar (' + COURSE_ERR + '). Bitte Mastery mit `mastery start` öffnen.'));
  for (const c of COURSES || []) s.append(coursePanel(c));
  if (COURSES && !COURSES.length) s.append(el('p', { class: 'm-note', id: 'no-courses' }, 'Noch kein Kurs importiert.'));
  return s;
}
function loadCourses() { return fetch('api/courses', { cache: 'no-store' }).then(r => r.ok ? r.json() : Promise.reject(new Error('HTTP ' + r.status))).then(j => { COURSES = j.courses; COURSE_ERR = null; }).catch(e => { COURSES = []; COURSE_ERR = e.message; }); }
let AUDIO = new Set();
function loadAudio() { return fetch('api/audio', { cache: 'no-store' }).then(r => r.ok ? r.json() : { players: [] }).then(j => { AUDIO = new Set(j.players || []); }).catch(() => { AUDIO = new Set(); }); }
function loadAnkiStats() { return fetch('api/anki-stats', { cache: 'no-store' }).then(r => r.ok ? r.json() : { stats: null }).then(j => { ANKI_STATS = j.stats || null; }).catch(() => { ANKI_STATS = null; }); }
function reload(hash) {
  return Promise.all([ANKI_STATS === undefined ? loadAnkiStats() : null, fetch('library.json', { cache: 'no-store' }).then(r => r.json()).then(async lib => { for (const u of lib.units) for (const tr of u.tracks) tr.data = await fetch(tr.json, { cache: 'no-store' }).then(r => r.json()); LIB = lib; }), loadCourses(), loadAudio(), window.MasterySubmit ? window.MasterySubmit.load() : null])
    .then(() => { const y = window.scrollY; render(); if (hash && location.hash !== hash) location.hash = hash; window.scrollTo(0, y); });
}

/* ------------------------------------------------------------ backup: file export/import and local server copy */
function snapshot() { const home = readJSON(HKEY), a = readJSON('em-audio-v1'); return { schema: 'mastery-state-v1', saved_at: new Date().toISOString(), origin: location.origin, storage: Object.assign({ [TKEY]: readJSON(TKEY), [PKEY]: readJSON(PKEY), [MKEY]: readJSON(MKEY), [LKEY]: readJSON(LKEY) }, home ? { [HKEY]: prefs() } : {}, a && a.schema === 1 ? { 'em-audio-v1': a } : {}) }; }
/* File export: the raw stores (re-importable) plus the derived ledger and summary for reading; import ignores `derived`. */
function exportFile() { const snap = snapshot(), led = window.MasteryLedger.buildLedger(snap.storage, LIB); return Object.assign(snap, { derived: { note: 'Abgeleitet aus storage, beim Import ignoriert und neu berechnet.', ledger: led, progress: window.MasteryLedger.summarize(led, LIB) } }); }
function mergeState(o) {
  if (!o || o.schema !== 'mastery-state-v1' || !o.storage) throw new Error('Keine Mastery-Sicherung (mastery-state-v1).');
  let n = 0; const key = (e, a, b) => [e[a], e.type, e[b] || ''].join('|');
  const merge = (cur, add, a, b) => { const have = new Set(cur.map(e => key(e, a, b))); for (const e of add || []) if (e && typeof e === 'object' && typeof e[a] === 'string' && typeof e.type === 'string' && Date.parse(e[a]) <= Date.now() + 3e5 && !have.has(key(e, a, b))) { cur.push(e); have.add(key(e, a, b)); n++; } cur.sort((x, y) => x[a] < y[a] ? -1 : x[a] > y[a] ? 1 : 0); };
  const t = o.storage[TKEY]; if (t && t.schema === 1 && t.tracks) { const d = readJSON(TKEY) || { schema: 1, tracks: {} }; for (const [k, r] of Object.entries(t.tracks)) { const c = (d.tracks[k] = d.tracks[k] || { events: [] }); merge(c.events, r.events, 't', 'task'); } writeJSON(TKEY, d); }
  const p = o.storage[PKEY]; if (p && p.schema === 1 && p.units) { const d = readJSON(PKEY) || { schema: 1, units: {} }; d.units = d.units || {};
    for (const [k, r] of Object.entries(p.units)) { const c = d.units[k]; if (!c) { d.units[k] = { assessment_revision: r.assessment_revision, events: [], policy: [] }; }
      const cur = d.units[k]; if (cur.assessment_revision !== r.assessment_revision) { (d.archived = d.archived || {})[k + '@' + r.assessment_revision] = r; continue; }
      merge(cur.events, r.events, 'at', 'task_id'); merge(cur.policy, r.policy, 't', 'task'); }
    writeJSON(PKEY, d); }
  const m = o.storage[MKEY]; if (m && m.schema === 1 && m.scenes) { const d = readJSON(MKEY) || { schema: 1, scenes: {} }; d.scenes = d.scenes || {};
    for (const [k, r] of Object.entries(m.scenes)) { if (!r || typeof r.revision !== 'string') continue; const cur = d.scenes[k] = d.scenes[k] || { revision: r.revision, events: [] };
      if (cur.revision !== r.revision) { (d.archived = d.archived || {})[k + '@' + r.revision] = r; continue; }
      merge(cur.events, (r.events || []).filter(e => e && ['predict', 'reveal', 'task_attempt'].includes(e.type)), 't', 'question'); }
    writeJSON(MKEY, d); }
  const l = o.storage[LKEY]; if (l && l.schema === 2 && Array.isArray(l.events)) { const d = readJSON(LKEY) || { schema: 2, created: new Date().toISOString(), events: [], prefs: {} }; d.events = Array.isArray(d.events) ? d.events : [];
    const key = e => [e.t, e.type, e.item || '', e.section || '', e.card || '', e.result || ''].join('|'), have = new Set(d.events.map(key));
    for (const e of l.events) if (e && typeof e === 'object' && typeof e.t === 'string' && typeof e.type === 'string' && Date.parse(e.t) <= Date.now() + 3e5 && !have.has(key(e))) { d.events.push(e); have.add(key(e)); n++; }
    d.events.sort((x, y) => x.t < y.t ? -1 : x.t > y.t ? 1 : 0); writeJSON(LKEY, d); }
  const au = o.storage['em-audio-v1']; if (au && au.schema === 1 && au.episodes && typeof au.episodes === 'object') { const d = readJSON('em-audio-v1') || { schema: 1, episodes: {}, last: {} }; d.episodes = d.episodes || {};   /* playback positions only: newer wins, no evidence */
    for (const [k, r] of Object.entries(au.episodes)) { const c = d.episodes[k]; if (r && typeof r.hash === 'string' && typeof r.position === 'number' && (!c || String(r.updated || '') > String(c.updated || ''))) d.episodes[k] = r; }
    writeJSON('em-audio-v1', d); }
  const h = o.storage[HKEY]; if (h && h.schema === 1 && !readJSON(HKEY)) { writeJSON(HKEY, { schema: 1, mode: MODES[h.mode] ? h.mode : 'adaptive', theme: THEMES[h.theme] ? h.theme : 'auto', focus: h.focus === true }); applyPrefs(); }   // preferences: only adopted when this browser has none
  return n;
}
function postState(msg) {
  const body = JSON.stringify(snapshot());
  return fetch('api/state', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body, cache: 'no-store' })
    .then(r => r.ok ? r.json() : Promise.reject(new Error('HTTP ' + r.status)))
    .then(r => { if (msg) { msg.textContent = 'Am lokalen Server gesichert: ' + when(r.received_at) + '.'; msg.dataset.saved = r.received_at; } return r; })
    .catch(e => { if (msg) msg.textContent = 'Server-Sicherung nicht möglich (' + e.message + '). Datei-Sicherung nutzen.'; });
}
function viewBackup() {
  const msg = el('p', { class: 'm-note', role: 'status', id: 'backup-status' }, 'Noch keine Sicherung in dieser Sitzung.');
  const file = el('input', { type: 'file', accept: '.json,application/json', id: 'backup-import', class: 'ds-sr', onchange: e => { const f = e.target.files[0]; if (!f || f.size > 4e6) return;
    f.text().then(t => { const n = mergeState(JSON.parse(t)); msg.textContent = n + ' Einträge übernommen; vorhandene bleiben erhalten.'; render(); }).catch(err => { msg.textContent = 'Import abgelehnt: ' + err.message; }); } });
  return el('section', { id: 'sicherung', class: 'm-view', 'aria-labelledby': 'h-si' }, el('h1', { id: 'h-si', class: 'm-h1' }, 'Sicherung'),
    el('div', { class: 'm-card' }, el('p', {}, 'Ihr Lernstand liegt im Browser (localStorage) unter dieser Adresse. Die Startseite schickt bei jedem Öffnen eine geprüfte Kopie an den lokalen Mastery-Server (Ordner state/ in Ihrer Bibliothek); `mastery export` schreibt daraus eine Sicherungsdatei. Nichts verlässt den Rechner.'),
      el('div', { class: 'm-row' },
        el('button', { type: 'button', class: 'ds-btn ds-btn-primary', id: 'backup-server', onclick: () => postState(msg) }, 'Jetzt am Server sichern'),
        el('button', { type: 'button', class: 'ds-btn', id: 'backup-export', onclick: () => { const a = el('a', { href: URL.createObjectURL(new Blob([JSON.stringify(exportFile(), null, 1)], { type: 'application/json' })), download: 'mastery-lernstand-' + new Date().toISOString().slice(0, 10) + '.json' }); document.body.append(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 500); } }, 'Als Datei exportieren'),
        el('label', { class: 'ds-btn', for: 'backup-import' }, 'Datei importieren'), file), msg,
      el('p', { class: 'm-note' }, 'Die Sicherung enthält Ihre eigenen Antworten und Diagnosen. Import ergänzt nur; vorhandene Einträge bleiben. Aufgaben in geänderter Fassung übernehmen keinen alten Verlauf.')));
}

/* ------------------------------------------------------------ boot */
let LIB = null;
const VIEWS = ['start', 'kurse', 'lernstand', 'tutor', 'abgabe', 'sicherung'];
/* Route change: show one view, mark the nav, name the page after its h1 and (on a real navigation) move focus to the h1. */
function route(moveFocus) {
  const raw = (location.hash || '#start').slice(1), id = VIEWS.includes(raw) ? raw : 'start';
  for (const v of app.querySelectorAll('.m-view')) v.hidden = v.id !== id;
  for (const a of document.querySelectorAll('.m-nav a')) a.setAttribute('aria-current', a.getAttribute('href') === '#' + id ? 'page' : 'false');
  const h1 = document.querySelector('#' + id + ' h1');
  document.title = (h1 ? h1.textContent : 'Mastery') + ' – Mastery';
  if (moveFocus === true && h1) { h1.setAttribute('tabindex', '-1'); h1.focus(); }
}
function render() { app.replaceChildren(viewStart(LIB), viewCourses(), viewProgress(LIB), viewTutor(LIB), viewSubmit(), viewBackup()); route(); app.dataset.ready = '1'; }
function viewSubmit() {   // "Lösung abgeben" lives in assets/mastery_submit.js; a change there refreshes the Lernstand view
  return window.MasterySubmit ? window.MasterySubmit.view(LIB, { onChange: () => { const old = document.getElementById('lernstand'); if (old) { old.replaceWith(viewProgress(LIB)); route(); } } }) : el('section', { id: 'abgabe', class: 'm-view' });
}
window.addEventListener('hashchange', () => route(true));
document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible' && LIB) { render(); postState(document.getElementById('backup-status')); } });
applyPrefs();
(() => {
  const theme = document.getElementById('theme-toggle'), focus = document.getElementById('focus-toggle'), skip = document.getElementById('skip-link');
  if (theme) theme.addEventListener('click', () => { const order = Object.keys(THEMES), p = prefs(); setPref('theme', order[(order.indexOf(p.theme) + 1) % order.length]); });
  if (focus) focus.addEventListener('click', () => setPref('focus', !prefs().focus));
  if (skip) skip.addEventListener('click', e => { e.preventDefault(); const v = app.querySelector('.m-view:not([hidden]) h1'); if (v) { v.setAttribute('tabindex', '-1'); v.focus(); } });
})();
reload().then(() => postState(document.getElementById('backup-status'))).catch(e => { app.replaceChildren(el('p', { class: 'm-card' }, 'Bibliothek nicht lesbar (' + e.message + '). Bitte mit `mastery start` öffnen – nicht als Datei.')); });
})();
