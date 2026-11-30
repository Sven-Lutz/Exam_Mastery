/* Mastery "Lösung abgeben": written and handwritten submissions (em-submission-v1), offline, no model calls.
   Task -> own attempt (timestamp before rubric and model solution) -> files (PDF export from Goodnotes/Notability,
   photos, scans) -> separate layers (typed transcription, deterministic number check, self-assessment, pasted external
   review, human review) -> feedback -> next activity. The local server stores everything in ~/Mastery/submissions and
   computes checks, feedback and the next step (exam_mastery/mastery/submissions.py). No layer changes a competency
   state; whether the attempt was assisted comes from the ledger (assets/mastery_ledger.js, CD-9 help window). */
(() => {
'use strict';
const el = (tag, attrs, ...kids) => { const e = document.createElement(tag); for (const [k, v] of Object.entries(attrs || {})) { if (v === null || v === undefined || v === false) continue; if (k === 'class') e.className = v; else if (k.startsWith('on')) e.addEventListener(k.slice(2), v); else e.setAttribute(k, v === true ? '' : v); } for (const c of kids.flat()) if (c !== null && c !== undefined && c !== false) e.append(c.nodeType ? c : document.createTextNode(String(c))); return e; };
const when = t => { const d = new Date(t); return Number.isFinite(d.getTime()) ? d.toLocaleString('de-DE', { dateStyle: 'medium', timeStyle: 'short' }) : '–'; };
const readJSON = k => { try { return JSON.parse(localStorage.getItem(k) || 'null'); } catch (e) { return null; } };
const MAX_BYTES = 25000000;
const ACCEPT = '.pdf,.png,.jpg,.jpeg,.heic,.heif,application/pdf,image/png,image/jpeg,image/heic,image/heif';
const ROLE = { core: 'Kernaufgabe', transfer: 'Transfer (Nachweisaufgabe)', similar: 'ähnliche Aufgabe (Nachweisaufgabe)', retest: 'spätere Prüfung (Nachweisaufgabe)', contrast: 'Kontrastaufgabe', harder: 'schwerere Aufgabe', diagnostic: 'Diagnose', prereq_retry: 'Voraussetzung' };
const RATING = [['met', 'erfüllt'], ['partial', 'teilweise'], ['not_met', 'nicht erfüllt']];
const CONF = [['low', 'unsicher'], ['medium', 'eher sicher'], ['high', 'sicher']];
const VERDICT = { PASS: 'stimmt', FAIL: 'stimmt nicht', NOT_TESTED: 'nicht geprüft' };
const SOURCE_KEYS = ['em-tutor-v1', 'em-practice-v1', 'em-motion-v1', 'em-learn-v2'];

let PICK_OPEN = false, STORE = null, LIB = null, HOOKS = {}, SEL = { unit: '', task: '' }, TASK = null, CUR = null, MSG = '', MSG_STATE = '', BUSY = false, ROOT = null;

function api(path, body) {
  const opts = body === undefined ? { cache: 'no-store' } : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), cache: 'no-store' };
  return fetch(path, opts).then(r => r.json().catch(() => ({})).then(j => r.ok ? j : Promise.reject(new Error(j.error || ('HTTP ' + r.status)))));
}
function load() { return api('api/submissions').then(s => { STORE = s; }).catch(() => { STORE = null; }); }
function changed() { return load().then(() => { draw(); if (HOOKS.onChange) HOOKS.onChange(); }); }
function say(text, state) { MSG = text; MSG_STATE = state || ''; const m = document.getElementById('sub-msg'); if (m) { m.textContent = text; m.dataset.state = MSG_STATE; } }
function act(job, okText) {
  if (BUSY) return Promise.resolve();
  BUSY = true; say('Wird gespeichert …', 'busy');
  return job().then(d => { if (d && d.record) CUR = d; BUSY = false; say(okText || '', okText ? 'done' : ''); return changed(); })
    .catch(e => { BUSY = false; say('Nicht möglich: ' + e.message, 'error'); });
}

/* whether the attempt was assisted: ledger over all stores of this browser plus the server's submissions (CD-9) */
function assistOf(id) {
  if (!window.MasteryLedger || !STORE || !LIB) return null;
  const storage = Object.fromEntries(SOURCE_KEYS.map(k => [k, readJSON(k)]));
  storage['em-submission-v1'] = STORE;
  try {
    const led = window.MasteryLedger.buildLedger(storage, LIB);
    const e = led.events.find(x => x.id === 'em-submission-v1#' + id + '#layers#1');
    return e ? e.assist : null;
  } catch (err) { return null; }
}

/* ------------------------------------------------------------ picker */
const unitLabel = u => u.course ? u.course.title + ' · Kapitel ' + u.chapter.order + ': ' + u.title : u.title;
function pickTask(unit, task) {
  SEL = { unit, task }; TASK = null; draw();
  if (!unit || !task) return;
  api('api/submissions/task?unit=' + encodeURIComponent(unit) + '&task=' + encodeURIComponent(task)).then(t => { if (SEL.task === task) { TASK = t; draw(); } }).catch(e => say('Aufgabe nicht lesbar: ' + e.message, 'error'));
}
function picker() {
  const units = LIB.units;
  const u = units.find(x => x.slug === SEL.unit);
  const card = el('article', { class: 'm-card', id: 'sub-pick' }, el('p', { class: 'ds-eyebrow' }, 'Schritt 1'), el('h2', { class: 'm-h2' }, 'Aufgabe wählen'),
    el('div', { class: 's-pick' },
      el('label', { class: 'm-field', for: 'sub-unit' }, 'Kurs, Kapitel oder Einheit'),
      el('select', { class: 'm-input m-wide', id: 'sub-unit', onchange: e => { const x = units.find(v => v.slug === e.target.value); pickTask(e.target.value, x && x.assessments[0] ? x.assessments[0].id : ''); } },
        units.map(x => el('option', { value: x.slug, selected: x.slug === SEL.unit ? true : null }, unitLabel(x)))),
      el('label', { class: 'm-field', for: 'sub-task' }, 'Aufgabe'),
      el('select', { class: 'm-input m-wide', id: 'sub-task', onchange: e => pickTask(SEL.unit, e.target.value) },
        (u ? u.assessments : []).map(a => el('option', { value: a.id, selected: a.id === SEL.task ? true : null }, a.title + ' – ' + (ROLE[a.role] || a.role))))));
  if (TASK) {
    card.append(el('div', { class: 's-task', id: 'sub-task-view', 'data-task': TASK.task },
      el('p', { class: 's-prompt', id: 'sub-prompt' }, TASK.prompt),
      el('p', { class: 'm-note' }, 'Kompetenz: ' + TASK.competencies.map(c => c.label).join('; ') + ' · ' + (ROLE[TASK.role] || TASK.role) + ' · ' + TASK.criteria + ' Bewertungskriterien'),
      el('p', { class: 'm-note' }, TASK.numeric_check ? 'Diese Aufgabe hat eine Kontrollzahl: Ihr eingetipptes Endergebnis wird regelbasiert geprüft.' : 'Diese Aufgabe hat keine Kontrollzahl. Ihre Lösung vergleichen Sie nach der Abgabe selbst mit dem Bewertungsschema.')),
      el('div', { class: 'm-row' }, el('button', { type: 'button', class: 'ds-btn ds-btn-primary', id: 'sub-start', onclick: () => act(() => api('api/submissions', { unit: SEL.unit, task: SEL.task }).then(r => api('api/submissions/' + r.id)), 'Versuch begonnen.') }, 'Versuch beginnen'),
        el('a', { class: 'ds-btn', href: TASK.interactive }, 'Im Interaktiv ansehen')),
      el('p', { class: 'm-note' }, 'Mit „Versuch beginnen“ wird die Uhrzeit vermerkt; Bewertungsschema und Musterlösung bleiben bis zur Abgabe verborgen. Hinweise, Lösungen oder ein Tutor-Brief zu dieser Aufgabe – oder bis 20 Stunden vorher zur selben Kompetenz – machen die Abgabe zu „mit Hilfe“.'));
  } else if (SEL.task) card.append(el('p', { class: 'm-loading' }, 'Aufgabe wird geladen …'));
  return card;
}

function history() {
  const recs = Object.values((STORE || {}).submissions || {}).sort((a, b) => String(b.started_at).localeCompare(String(a.started_at)));
  if (!recs.length) return null;
  const title = r => { const u = LIB.units.find(x => x.slug === r.unit), a = u && u.assessments.find(x => x.id === r.task); return (a ? a.title : r.task) + (u ? ' · ' + u.title : ''); };
  return el('article', { class: 'm-card', id: 'sub-history' }, el('h2', { class: 'm-h2' }, 'Ihre Abgaben'),
    el('ul', { class: 's-list' }, recs.slice(0, 30).map(r => el('li', { 'data-sub': r.id, 'data-status': r.status },
      el('button', { type: 'button', class: 's-link', onclick: () => open(r.id) }, title(r)),
      el('span', { class: 'ds-chip ' + (r.status === 'submitted' ? 'ds-chip-accent' : 'ds-chip-warn') }, r.status === 'submitted' ? 'abgegeben ' + when(r.submitted_at) : 'begonnen ' + when(r.started_at)),
      r.files.length ? el('span', { class: 'm-note' }, r.files.length + ' Datei' + (r.files.length === 1 ? '' : 'en')) : null))),
    el('p', { class: 'm-note' }, 'Gespeichert nur auf diesem Rechner (Ordner ~/Mastery/submissions). Keine Abgabe ändert Ihren Kompetenzstand.'));
}
function open(id) { say(''); api('api/submissions/' + id).then(d => { CUR = d; draw(); const t = document.getElementById('sub-current'); if (t) t.scrollIntoView({ block: 'start' }); }).catch(e => say('Abgabe nicht lesbar: ' + e.message, 'error')); }

/* ------------------------------------------------------------ files */
const fileUrl = (id, f, thumb) => 'api/submissions/' + id + '/files/' + f.sha256 + (thumb ? '.p1.png' : '.' + f.ext);
function fileCard(rec, f, editable) {
  const pic = f.ext === 'heic' ? el('div', { class: 's-noprev' }, 'HEIC', el('small', {}, 'Vorschau im Browser nicht möglich – Datei ist gespeichert.'))
    : el('img', { src: fileUrl(rec.id, f, f.ext === 'pdf'), alt: f.ext === 'pdf' ? 'Seite 1 von ' + f.name : 'Vorschau ' + f.name, loading: 'lazy' });
  return el('li', { class: 's-file', 'data-sha': f.sha256, 'data-ext': f.ext, 'data-pages': String(f.pages) },
    el('a', { class: 's-thumb', href: fileUrl(rec.id, f, false), target: '_blank', rel: 'noopener' }, pic),
    el('div', { class: 's-cap' }, el('strong', {}, f.name), el('small', {}, f.ext.toUpperCase() + ' · ' + (f.ext === 'pdf' ? 'Seite 1 von ' + f.pages : '1 Bild') + ' · ' + (f.bytes / 1e6).toFixed(1).replace('.', ',') + ' MB')),
    editable ? el('button', { type: 'button', class: 'ds-btn s-small', onclick: () => act(() => api('api/submissions/' + rec.id + '/remove-file', { sha256: f.sha256 }), 'Datei entfernt.') }, 'Entfernen') : null);
}
function upload(rec, files) {
  const list = Array.from(files || []);
  const tooBig = list.find(f => f.size > MAX_BYTES);
  if (tooBig) return say('„' + tooBig.name + '“ ist größer als 25 MB. Bitte kleiner exportieren (z. B. PDF ohne Hintergrundvorlage).', 'error');
  return list.reduce((p, f) => p.then(() => new Promise((ok, bad) => {
    const r = new FileReader(); r.onerror = () => bad(new Error('Datei nicht lesbar'));
    r.onload = () => ok(String(r.result).split(',')[1] || ''); r.readAsDataURL(f);
  }).then(b64 => api('api/submissions/' + rec.id + '/files', { filename: f.name, mime: f.type || '', data_base64: b64 }))), Promise.resolve())
    .then(() => api('api/submissions/' + rec.id));
}

/* ------------------------------------------------------------ current attempt */
function attempt(d) {
  const rec = d.record, t = d.task;
  const input = el('input', { type: 'file', id: 'sub-file', multiple: true, accept: ACCEPT, class: 's-hidden-input',
    onchange: e => { const fs = e.target.files; act(() => upload(rec, fs), 'Hochgeladen.'); } });
  const drop = el('label', { class: 's-drop', for: 'sub-file', id: 'sub-drop' }, el('strong', {}, 'Dateien wählen oder hierher ziehen'),
    el('small', {}, 'PDF (Goodnotes/Notability: Teilen → Exportieren → PDF), Fotos (JPEG, HEIC, PNG) oder Scans; mehrere Dateien und Seiten möglich, je höchstens 25 MB.'));
  drop.addEventListener('dragover', e => { e.preventDefault(); drop.classList.add('s-over'); });
  drop.addEventListener('dragleave', () => drop.classList.remove('s-over'));
  drop.addEventListener('drop', e => { e.preventDefault(); drop.classList.remove('s-over'); const fs = e.dataTransfer.files; act(() => upload(rec, fs), 'Hochgeladen.'); });
  return el('article', { class: 'm-card m-accent', id: 'sub-current', 'data-sub': rec.id, 'data-status': rec.status },
    el('p', { class: 'ds-eyebrow' }, 'Schritt 2 · Versuch begonnen ' + when(rec.started_at)), el('h2', { class: 'm-h2' }, 'Eigene Lösung abgeben'),
    el('p', { class: 's-prompt' }, t.prompt),
    el('p', { class: 'm-note' }, 'Lösen Sie die Aufgabe zuerst vollständig selbst – auf Papier oder im iPad. Bewertungsschema und Musterlösung erscheinen erst nach der Abgabe.'),
    input, drop,
    el('ul', { class: 's-files', id: 'sub-files' }, rec.files.map(f => fileCard(rec, f, true))),
    el('details', { class: 's-typed', open: t.numeric_check ? true : null }, el('summary', {}, 'Optional: Endergebnis und Schritte eintippen (regelbasierte Zahlenprüfung)'),
      el('label', { class: 'm-field', for: 'sub-final' }, 'Endergebnis' + (t.numeric_check ? ' (Kontrollzahl laut Aufgabe)' : '')),
      el('input', { type: 'text', class: 'm-input', id: 'sub-final', inputmode: 'decimal', maxlength: '200', autocomplete: 'off' }),
      el('p', { class: 'm-note' }, t.numeric_check ? 'Wird mit der hinterlegten Kontrollzahl verglichen (Toleranz, bekannte Fehlermuster).' : 'Diese Aufgabe hat keine Kontrollzahl: Die Eingabe wird gespeichert, aber nicht geprüft.'),
      el('label', { class: 'm-field', for: 'sub-steps' }, 'Wichtige Rechenschritte (eine Gleichung je Zeile)'),
      el('textarea', { class: 'm-input m-wide', id: 'sub-steps', rows: '4', maxlength: '8000' }),
      el('p', { class: 'm-note' }, 'Geprüft wird nur, ob die Arithmetik Ihrer getippten Gleichungen in sich stimmt – nicht, ob der Ansatz richtig ist. Ob das Getippte Ihrer Handschrift entspricht, prüft Mastery nicht.')),
    el('div', { class: 'm-row' }, el('button', { type: 'button', class: 'ds-btn ds-btn-primary', id: 'sub-submit', onclick: () => {
      const final = document.getElementById('sub-final').value, steps = document.getElementById('sub-steps').value;
      act(() => api('api/submissions/' + rec.id + '/submit', { final_result: final, steps }), 'Abgegeben. Jetzt vergleichen und einschätzen.');
    } }, 'Abgeben'), el('span', { class: 'm-note' }, 'Danach sind die Dateien unveränderlich.')));
}

function layerBox(key, title, body, state) {
  return el('section', { class: 's-layer', 'data-layer': key, 'data-state': state || 'empty' }, el('h4', { class: 'm-h4' }, title), body);
}
function layers(d) {
  const L = d.record.layers, tr = L.transcription, mc = L.math_check, sa = L.self_assessment, mr = L.model_review;
  const verdict = v => el('span', { class: 'ds-chip ' + (v === 'PASS' ? 'ds-chip-ok' : v === 'FAIL' ? 's-chip-bad' : ''), 'data-verdict': v }, VERDICT[v] || v);
  return el('div', { class: 's-layers', id: 'sub-layers' },
    layerBox('transcription', 'Transkription', tr.source === 'learner_typed'
      ? [el('p', {}, 'Von Ihnen eingetippt: ', tr.final_result ? el('code', {}, tr.final_result) : '–'), tr.steps.length ? el('ul', {}, tr.steps.map(s => el('li', {}, el('code', {}, s)))) : null, el('p', { class: 'm-note' }, tr.note)]
      : el('p', { class: 'm-note' }, 'Nicht transkribiert. ' + tr.note), tr.source),
    layerBox('math_check', 'Zahlenprüfung (regelbasiert)', [
      mc.final_result ? el('p', { id: 'sub-final-verdict' }, 'Endergebnis ', el('code', {}, mc.final_result.observed), ': ', verdict(mc.final_result.verdict), mc.final_result.detail ? el('small', { class: 'm-note' }, ' ' + mc.final_result.detail) : null) : null,
      mc.steps.length ? el('ul', { class: 's-steps' }, mc.steps.map(s => el('li', {}, el('code', {}, s.equation), ' ', verdict(s.verdict)))) : null,
      el('p', { class: 'm-note' }, 'Zahlen geprüft, Handschrift nicht gelesen. ' + (mc.final_result || mc.steps.length ? '' : mc.note))], mc.status),
    layerBox('self_assessment', 'Selbsteinschätzung', sa ? [el('ul', {}, sa.criteria.map(c => el('li', {}, c.criterion + ': ', el('strong', {}, (RATING.find(r => r[0] === c.rating) || [])[1])))),
      el('p', { class: 'm-note' }, 'Sicherheit: ' + (CONF.find(c => c[0] === sa.confidence) || [])[1] + ' · nicht geprüft, kein Kompetenznachweis')] : el('p', { class: 'm-note' }, 'Noch nicht abgegeben (unten).'), sa ? 'self_report' : 'empty'),
    layerBox('model_review', 'Externe Modell-Rückmeldung', mr ? [el('p', {}, el('span', { class: 'ds-chip ds-chip-warn' }, mr.label), ' ', when(mr.at)), el('div', { class: 's-review-text', id: 'sub-review-text' }, mr.text), el('p', { class: 'm-note' }, mr.note)]
      : el('p', { class: 'm-note' }, 'Keine. Optional unten: Brief kopieren, Antwort einfügen.'), mr ? 'agent_judgement' : 'empty'),
    layerBox('human_review', 'Bewertung durch einen Menschen', el('p', { class: 'm-note' }, L.human_review ? 'Vorhanden.' : 'Keine. Mastery bewertet Handschrift nicht selbst.'), L.human_review ? 'human' : 'empty'));
}

function selfForm(d) {
  const sa = d.record.layers.self_assessment, prev = sa ? sa.criteria.map(c => c.rating) : [];
  const rows = d.reveal.rubric.map((r, i) => el('fieldset', { class: 's-crit', 'data-crit': String(i) }, el('legend', {}, 'K' + (i + 1) + ': ' + r.criterion + ' (' + r.points + ' P.)'),
    el('div', { class: 's-radios' }, RATING.map(([v, label]) => el('label', { class: 's-radio' }, el('input', { type: 'radio', name: 'crit-' + i, value: v, checked: prev[i] === v ? true : null }), label)))));
  const conf = el('select', { class: 'm-input', id: 'sub-confidence' }, el('option', { value: '' }, 'bitte wählen'), CONF.map(([v, l]) => el('option', { value: v, selected: sa && sa.confidence === v ? true : null }, l)));
  return el('div', { class: 's-self', id: 'sub-self' }, el('h3', { class: 'm-h3' }, 'Ihre Einschätzung je Kriterium'),
    el('p', { class: 'm-note' }, 'Vergleichen Sie Ihre Lösung Kriterium für Kriterium mit der Musterlösung. Ihre Einschätzung steuert den Vorschlag unten – sie ist kein Nachweis.'),
    rows, el('label', { class: 'm-field', for: 'sub-confidence' }, 'Wie sicher sind Sie bei dieser Einschätzung?'), conf,
    el('div', { class: 'm-row' }, el('button', { type: 'button', class: 'ds-btn ds-btn-primary', id: 'sub-sa-save', onclick: () => {
      const crit = d.reveal.rubric.map((_, i) => { const c = document.querySelector('input[name="crit-' + i + '"]:checked'); return c ? c.value : null; });
      if (crit.includes(null) || !conf.value) return say('Bitte jedes Kriterium und die Sicherheit einschätzen.', 'error');
      act(() => api('api/submissions/' + d.record.id + '/self-assessment', { criteria: crit, confidence: conf.value }), 'Einschätzung gespeichert.');
    } }, sa ? 'Einschätzung aktualisieren' : 'Einschätzung speichern')));
}

function feedbackCard(d) {
  const fb = d.feedback, nx = d.next;
  const link = (href, text) => href ? el('a', { href }, text) : text;
  const stepEl = s => {
    if (s.kind === 'task') return el('li', { 'data-step': 'task' }, el('strong', {}, 'Aufgabe: '), s.title, ' – ', s.why, ' ', el('span', { class: 's-inline' }, el('a', { href: s.href }, 'im Interaktiv'), ' · ',
      el('button', { type: 'button', class: 's-link', onclick: () => { CUR = null; pickTask(d.record.unit, s.task); const p = document.getElementById('sub-pick'); if (p) p.scrollIntoView({ block: 'start' }); } }, 'hier abgeben')));
    if (s.kind === 'criteria') return el('li', { 'data-step': 'criteria' }, el('strong', {}, s.title), el('ul', {}, s.items.map(x => el('li', {}, x))));
    if (s.kind === 'misconception') return el('li', { 'data-step': 'misconception' }, el('strong', {}, 'Fehlvorstellung: ' + s.title), el('p', {}, s.text));
    return el('li', { 'data-step': s.kind }, el('strong', {}, s.kind === 'lesson' ? 'Voraussetzung: ' : 'Abschnitt: '), link(s.href, s.title), s.why ? ' – ' + s.why : '', s.text ? el('p', { class: 'm-note' }, s.text) : null);
  };
  return el('article', { class: 'm-card', id: 'sub-feedback' }, el('p', { class: 'ds-eyebrow' }, 'Schritt 4'), el('h2', { class: 'm-h2' }, 'Rückmeldung und nächster Schritt'),
    el('div', { class: 's-next', id: 'sub-next', 'data-rule': nx.rule }, el('h3', { class: 'm-h3' }, nx.title), el('p', {}, nx.why),
      nx.steps.length ? el('ol', { class: 's-steplist' }, nx.steps.map(stepEl)) : null,
      el('p', { class: 'm-rule' }, 'Regel ', el('code', {}, nx.rule), ' · ', nx.basis)),
    fb.open_criteria.length ? el('div', { id: 'sub-open' }, el('h3', { class: 'm-h3' }, 'Noch nicht (ganz) erfüllt'), el('ul', {}, fb.open_criteria.map(c => el('li', {}, c.criterion + ' – ' + (c.rating === 'partial' ? 'teilweise' : 'nicht erfüllt'))))) : null,
    fb.misconceptions.length ? el('details', { id: 'sub-miscon', open: fb.misconceptions[0].matched ? true : null }, el('summary', {}, 'Typische Fehlvorstellungen zu dieser Kompetenz (' + fb.misconceptions.length + ')'),
      el('ul', {}, fb.misconceptions.map(m => el('li', { 'data-miscon': m.id, 'data-matched': String(m.matched) }, el('strong', {}, m.label), m.matched ? el('span', { class: 'ds-chip ds-chip-warn' }, 'passt zu Ihrer Zahl') : null,
        el('p', {}, m.feedback), m.worked_example ? el('p', {}, 'Durchgerechnetes Beispiel: ', el('a', { href: m.worked_example.href }, m.worked_example.title)) : null)))) : null,
    fb.sections.length ? el('details', { id: 'sub-sections' }, el('summary', {}, 'Abschnitte zur Kompetenz (' + fb.sections.length + ')'), el('ul', {}, fb.sections.map(s => el('li', {}, el('a', { href: s.href }, s.title))))) : null,
    fb.lessons.length ? el('details', { id: 'sub-lessons' }, el('summary', {}, 'Voraussetzungen (' + fb.lessons.length + ')'), el('ul', {}, fb.lessons.map(l => el('li', {}, el('strong', {}, l.title), el('p', {}, l.explain), l.formula ? el('p', { class: 's-formula' }, l.formula) : null, l.href ? el('a', { href: l.href }, 'Zum Abschnitt') : null)))) : null,
    el('p', { class: 'm-note' }, fb.note + ' Keine dieser Angaben ändert Ihren Kompetenzstand; „beherrscht“ zeigt erst eine spätere, selbstständige, geprüfte Lösung einer neuen Aufgabe.'));
}

function reviewCard(d) {
  const pre = el('pre', { class: 's-brief', id: 'sub-brief', hidden: true }, d.brief);
  const ta = el('textarea', { class: 'm-input m-wide', id: 'sub-review', rows: '5', maxlength: '20000', placeholder: 'Antwort des Modells hier einfügen …' });
  return el('details', { class: 'm-card', id: 'sub-review-card' }, el('summary', { class: 's-sum' }, 'Optional: Rückmeldung eines Sprachmodells einholen'),
    el('p', {}, 'Kopieren Sie den Brief in Claude oder ChatGPT und hängen Sie Ihre Dateien dort selbst an. Mastery sendet nichts und ruft kein Modell auf.'),
    el('p', { class: 'm-note' }, d.record.task_role === 'transfer' || d.record.task_role === 'similar' || d.record.task_role === 'retest'
      ? 'Nachweisaufgabe: Der Brief enthält bewusst keine Musterlösung (CD-7).' : 'Der Brief enthält Bewertungsschema und Musterlösung als Referenz für die Prüfung.'),
    el('div', { class: 'm-row' }, el('button', { type: 'button', class: 'ds-btn', id: 'sub-brief-copy', onclick: () => {
      pre.hidden = false;
      (navigator.clipboard ? navigator.clipboard.writeText(d.brief) : Promise.reject(new Error('Zwischenablage nicht verfügbar'))).then(() => say('Brief kopiert.', 'done')).catch(() => say('Bitte den Brief unten markieren und kopieren.', ''));
    } }, 'Brief kopieren')), pre,
    el('label', { class: 'm-field', for: 'sub-review' }, 'Antwort einfügen (wird als ', el('code', {}, 'FEEDBACK_UNVERIFIED'), ' gespeichert)'), ta,
    el('div', { class: 'm-row' }, el('button', { type: 'button', class: 'ds-btn', id: 'sub-review-save', onclick: () => {
      if (!ta.value.trim()) return say('Bitte zuerst eine Antwort einfügen.', 'error');
      act(() => api('api/submissions/' + d.record.id + '/model-review', { text: ta.value }), 'Rückmeldung gespeichert (nicht geprüft).');
    } }, 'Rückmeldung speichern')),
    el('p', { class: 'm-note' }, 'Eine Modellantwort ist eine Einschätzung, keine Korrektur. Sie wird getrennt gespeichert und ändert keinen Lernstand.'));
}

function submitted(d) {
  const rec = d.record, assist = assistOf(rec.id), rv = d.reveal;
  return el('div', { id: 'sub-current', 'data-sub': rec.id, 'data-status': rec.status },
    el('article', { class: 'm-card m-accent' }, el('p', { class: 'ds-eyebrow' }, 'Schritt 3 · abgegeben ' + when(rec.submitted_at)),
      el('h2', { class: 'm-h2' }, 'Vergleichen und einschätzen'), el('p', { class: 's-prompt' }, d.task.prompt),
      el('p', { class: 'm-row' }, el('span', { class: 'ds-chip ' + (assist === 'unassisted' ? 'ds-chip-ok' : 'ds-chip-warn'), id: 'sub-assist', 'data-assist': assist || 'unknown' },
        assist === 'unassisted' ? 'ohne Hilfe begonnen und abgegeben' : assist === 'assisted' ? 'mit Hilfe (Hilfe vor der Abgabe beobachtet)' : 'Hilfe nicht bestimmbar'),
        el('span', { class: 'm-note' }, 'Begonnen ' + when(rec.started_at) + (d.stale ? ' · Aufgabe wurde seither geändert' : ''))),
      rec.files.length ? el('ul', { class: 's-files', id: 'sub-files' }, rec.files.map(f => fileCard(rec, f, false))) : null,
      el('details', { class: 's-reveal', id: 'sub-reveal', open: true }, el('summary', {}, 'Bewertungsschema und Musterlösung'),
        el('ol', { class: 's-rubric' }, rv.rubric.map(r => el('li', {}, r.criterion + ' (' + r.points + ' P.)'))),
        el('h4', { class: 'm-h4' }, 'Musterlösung'), el('p', { class: 's-solution' }, rv.solution),
        rv.solution_steps.length ? el('ol', {}, rv.solution_steps.map(s => el('li', {}, s[0], s[1] ? el('small', { class: 'm-note' }, ' – ' + s[1]) : null))) : null,
        rv.typical_errors.length ? [el('h4', { class: 'm-h4' }, 'Typische Fehler'), el('ul', {}, rv.typical_errors.map(x => el('li', {}, x)))] : null),
      selfForm(d),
      el('h3', { class: 'm-h3' }, 'Ebenen der Bewertung – getrennt, nie verrechnet'), layers(d)),
    feedbackCard(d), reviewCard(d));
}

/* ------------------------------------------------------------ view */
function draw() {
  if (!ROOT || !LIB) return;
  const kids = [el('h1', { id: 'h-abgabe', class: 'm-h1' }, 'Lösung abgeben'),
    el('p', { class: 'm-lead' }, 'Aufgabe wählen, selbst lösen – auf Papier, im iPad oder als Foto –, abgeben, dann mit Bewertungsschema und Musterlösung vergleichen. Mastery liest keine Handschrift: Geprüft werden nur Zahlen, die Sie eintippen. Alles bleibt auf diesem Rechner.'),
    el('p', { class: 'm-status', id: 'sub-msg', role: 'status', 'aria-live': 'polite', 'data-state': MSG_STATE }, MSG)];
  if (!STORE) kids.push(el('p', { class: 'm-card m-note' }, 'Der lokale Server antwortet nicht. Abgaben brauchen `mastery start`.'));
  else if (!LIB.units.length) kids.push(el('p', { class: 'm-card' }, 'Noch keine Einheit gebaut.'));
  else {
    if (CUR && CUR.record.status === 'started') kids.push(attempt(CUR));
    else if (CUR) kids.push(submitted(CUR));
    if (CUR) kids.push(el('details', { class: 'm-card s-more', id: 'sub-pick-more', open: PICK_OPEN ? true : null, ontoggle: e => { PICK_OPEN = e.target.open; } },
      el('summary', { class: 's-sum' }, 'Andere Aufgabe wählen'), picker()));
    else kids.push(picker());
    const h = history(); if (h) kids.push(h);
  }
  ROOT.replaceChildren(...kids);
}
function view(lib, hooks) {
  LIB = lib; HOOKS = hooks || {};
  if (CUR && STORE && !(CUR.record.id in (STORE.submissions || {}))) CUR = null;
  ROOT = el('section', { id: 'abgabe', class: 'm-view', 'aria-labelledby': 'h-abgabe' });
  if (!lib.units.some(u => u.slug === SEL.unit) && lib.units.length) { const u = lib.units[0]; pickTask(u.slug, (u.assessments[0] || {}).id || ''); }
  else draw();
  return ROOT;
}
window.MasterySubmit = { view, load, store: () => STORE };
})();
