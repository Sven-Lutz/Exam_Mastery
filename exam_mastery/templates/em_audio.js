/* Mastery Audio player: offline, CSP 'self', no network. Data: window.EM_AUDIO_DATA (episodes.js, written by
   exam_mastery/audio/publish.py). Retrieval pauses stop playback and show the question; the answer is revealed only on
   request ("Antwort zeigen") or when playback reaches it. Playback position: localStorage em-audio-v1 (per episode,
   bound to the episode content hash). Listening is never competence evidence: nothing here writes learning events. */
(function () {
'use strict';
const D = window.EM_AUDIO_DATA;
const app = document.getElementById('audio-app');
const KEY = 'em-audio-v1';
const KIND = { narration: '', question: 'Frage', exam_question: 'Prüfungsfrage', pause: 'Pause', answer: 'Antwort',
  explanation: 'Erklärung', rubric: 'Selbstkontrolle' };
const HIDDEN = new Set(['answer', 'explanation', 'rubric']);
const ASK = new Set(['question', 'exam_question']);

function el(tag, attrs, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith('on')) n.addEventListener(k.slice(2), v); else n.setAttribute(k, v === true ? '' : v);
  }
  for (const kid of kids.flat()) if (kid !== null && kid !== undefined && kid !== false) n.append(kid.nodeType ? kid : String(kid));
  return n;
}
function rich(text) {   // **bold** only; everything else stays literal text (no HTML from data)
  return String(text || '').split(/(\*\*[^*]+\*\*)/).map(p => /^\*\*[^*]+\*\*$/.test(p) ? el('strong', {}, p.slice(2, -2)) : p);
}
function fmt(t) { t = Math.max(0, Math.floor(t || 0)); const h = Math.floor(t / 3600), m = Math.floor(t / 60) % 60, s = t % 60;
  return (h ? h + ':' + String(m).padStart(2, '0') : m) + ':' + String(s).padStart(2, '0'); }
function spoken(t) { t = Math.max(0, Math.floor(t || 0)); const m = Math.floor(t / 60), s = t % 60; return (m ? m + ' Minuten ' : '') + s + ' Sekunden'; }

/* ------------------------------------------------------------ local store (position only; no evidence) */
function readStore() {
  try { const o = JSON.parse(localStorage.getItem(KEY) || 'null');
    if (o && o.schema === 1 && o.episodes && typeof o.episodes === 'object') { o.last = o.last && typeof o.last === 'object' ? o.last : {}; return o; }
  } catch (e) { /* unreadable store: start empty, never throw */ }
  return { schema: 1, episodes: {}, last: {} };
}
function writeStore(o) { try { localStorage.setItem(KEY, JSON.stringify(o)); return true; } catch (e) { return false; } }

/* ------------------------------------------------------------ a silent clock when no audio was synthesised */
class Clock extends EventTarget {
  constructor(duration) { super(); this.duration = duration; this._base = 0; this._t0 = 0; this.paused = true; this._rate = 1; this._timer = null;
    setTimeout(() => this._emit('loadedmetadata'), 0); }
  _emit(type) { this.dispatchEvent(new Event(type)); }
  get currentTime() { return this.paused ? this._base : Math.min(this.duration, this._base + (performance.now() - this._t0) / 1000 * this._rate); }
  set currentTime(v) { this._base = Math.max(0, Math.min(this.duration, Number(v) || 0)); this._t0 = performance.now(); this._emit('seeking'); this._emit('seeked'); this._emit('timeupdate'); }
  get playbackRate() { return this._rate; }
  set playbackRate(r) { this._base = this.currentTime; this._t0 = performance.now(); this._rate = r; }
  play() { if (!this.paused) return Promise.resolve(); if (this._base >= this.duration) this._base = 0;
    this.paused = false; this._t0 = performance.now();
    this._timer = setInterval(() => { if (this.currentTime >= this.duration) { this.pause(); this._emit('ended'); } else this._emit('timeupdate'); }, 100);
    this._emit('play'); return Promise.resolve(); }
  pause() { if (this.paused) return; this._base = this.currentTime; this.paused = true; clearInterval(this._timer); this._emit('pause'); this._emit('timeupdate'); }
  remove() { this.pause(); }
}

/* ------------------------------------------------------------ player */
let store = readStore();
let ep = null, media = null, segs = [], gates = [], revealed = new Set(), armed = new Map(), lastT = 0, active = -1,
  tick = null, savedAt = -10, chapterCues = null, openGate = null;
const ui = {};

function chapterStarts() {
  if (chapterCues) return chapterCues;
  const at = new Map(segs.map(s => [s.id, s.start]));
  return ep.chapters.map(c => ({ id: c.id, title: c.title, start: at.get(c.first_segment) || 0 }));
}
function save() {
  if (!ep || !media) return;
  const t = media.currentTime || 0;
  store = readStore();
  store.episodes[ep.episode_id] = { hash: ep.content_hash, position: Math.round(t * 10) / 10, updated: new Date().toISOString() };
  store.last[D.unit_id] = ep.slug;
  writeStore(store); savedAt = t;
}
function questionBefore(i) { for (let j = i - 1; j >= 0; j--) if (ASK.has(segs[j].kind)) return segs[j]; return null; }
function revealAfter(i) { for (let j = i + 1; j < segs.length && HIDDEN.has(segs[j].kind); j++) revealSeg(j); }
function revealSeg(i) {
  const s = segs[i]; if (!HIDDEN.has(s.kind) || revealed.has(s.id)) return;
  revealed.add(s.id);
  const li = ui.transcript.querySelector('[data-seg="' + s.id + '"]');
  if (li) { li.removeAttribute('data-hidden'); li.querySelector('.au-text').replaceChildren(...rich(s.display_text)); }
}
function showGate(g) {
  const i = segs.indexOf(g), q = questionBefore(i);
  openGate = g; app.dataset.gate = g.id;
  ui.gateQ.replaceChildren(...rich(q ? q.display_text : g.display_text));
  ui.gateHint.textContent = g.display_text + ' (' + Math.round(g.duration_hint) + ' s)';
  ui.gate.hidden = false;
  ui.reveal.focus({ preventScroll: true });
}
function hideGate() { openGate = null; delete app.dataset.gate; ui.gate.hidden = true; }
function reveal() {
  if (!openGate) return;
  const g = openGate, i = segs.indexOf(g);
  revealAfter(i); hideGate();
  armed.set(g.id, false);
  media.currentTime = g.end; lastT = g.end;
  const p = media.play(); if (p && p.catch) p.catch(() => {});
}
function seek(t) { hideGate(); t = Math.max(0, Math.min(ep.duration, t)); media.currentTime = t; lastT = t; update(); save(); }
function toggle() {
  if (media.paused) { if (openGate) { hideGate(); } const p = media.play(); if (p && p.catch) p.catch(() => {}); }
  else media.pause();
}
function nextChapter() { const t = media.currentTime; const c = chapterStarts().find(c => c.start > t + 0.5); if (c) seek(c.start); }

function check() {
  const t = media.currentTime;
  for (const g of gates) {
    if (t < g.start - 0.2) armed.set(g.id, true);
    else if (armed.get(g.id) && !media.paused && lastT <= g.start + 0.01 && t >= g.start && t - lastT < 2.5) {
      armed.set(g.id, false); media.pause(); media.currentTime = g.start; lastT = g.start; showGate(g); update(); save(); return;
    }
  }
  lastT = t; update();
  if (Math.abs(t - savedAt) >= 3) save();
}
function update() {
  const t = media.currentTime || 0;
  let idx = -1; for (let i = 0; i < segs.length; i++) if (segs[i].start <= t + 0.001) idx = i; else break;
  if (idx >= 0 && HIDDEN.has(segs[idx].kind)) revealSeg(idx);
  if (idx !== active) {
    const old = ui.transcript.querySelector('[aria-current="true"]'); if (old) { old.removeAttribute('aria-current'); old.classList.remove('au-on'); }
    const li = idx >= 0 ? ui.transcript.querySelector('[data-seg="' + segs[idx].id + '"]') : null;
    if (li) { li.setAttribute('aria-current', 'true'); li.classList.add('au-on'); if (!media.paused) li.scrollIntoView({ block: 'nearest' }); }
    active = idx; app.dataset.segment = idx >= 0 ? segs[idx].id : '';
  }
  const chs = chapterStarts(); let ci = -1; chs.forEach((c, i) => { if (c.start <= t + 0.001) ci = i; });
  for (const [i, b] of [...ui.chapters.querySelectorAll('button')].entries()) b.setAttribute('aria-current', i === ci ? 'true' : 'false');
  ui.time.textContent = fmt(t) + ' / ' + fmt(ep.duration);
  ui.pos.value = String(t); ui.pos.setAttribute('aria-valuetext', spoken(t) + ' von ' + spoken(ep.duration));
  ui.play.textContent = media.paused ? 'Abspielen' : 'Pause';
  ui.play.setAttribute('aria-label', media.paused ? 'Abspielen (Leertaste)' : 'Pause (Leertaste)');
  app.dataset.paused = media.paused ? '1' : '0';
  app.dataset.time = t.toFixed(2);
}
function renderChapters() {
  const chs = chapterStarts();
  ui.chapters.replaceChildren(...chs.map((c, i) => el('li', {}, el('button', { type: 'button', class: 'au-ch', 'data-start': c.start,
    onclick: () => seek(c.start) }, el('span', { class: 'au-ch-n' }, String(i + 1)), el('span', { class: 'au-ch-t' }, c.title),
    el('span', { class: 'au-ch-time' }, fmt(c.start))))));
  ui.chapters.dataset.source = chapterCues ? 'vtt' : 'data';
}
function renderTranscript() {
  const firsts = new Set(ep.chapters.map(c => c.first_segment));
  ui.transcript.replaceChildren(...segs.map(s => {
    const hide = HIDDEN.has(s.kind) && !revealed.has(s.id);
    const links = (s.links || []).map(l => l.href ? el('a', { href: l.href }, l.label) : el('span', { class: 'au-ref' }, l.label));
    const body = s.kind === 'pause' ? 'Pause ' + Math.round(s.duration_hint) + ' s – ' + s.display_text
      : hide ? 'Lösung verdeckt – erst selbst antworten.' : null;
    return el('li', { class: 'au-seg au-' + s.kind + (firsts.has(s.id) && s.kind === 'narration' ? ' au-chstart' : ''), 'data-seg': s.id, 'data-kind': s.kind, 'data-hidden': hide ? '1' : null },
      el('button', { type: 'button', class: 'au-ts', 'aria-label': 'Zu ' + spoken(s.start) + ' springen', onclick: () => seek(s.start) }, fmt(s.start)),
      el('div', { class: 'au-body' },
        KIND[s.kind] || s.speaker ? el('span', { class: 'au-kind' }, [KIND[s.kind], s.speaker].filter(Boolean).join(' · ')) : null,
        el('p', { class: 'au-text' }, ...(body ? [body] : rich(s.display_text))),
        links.length ? el('p', { class: 'au-links' }, ...links.flatMap((a, i) => i ? [' · ', a] : [a])) : null));
  }));
}

function detach() {
  if (!media) return;
  save(); clearInterval(tick); tick = null;
  if (media.remove) media.remove();
  if (media.pause) media.pause();
  media = null;
}
function load(slug) {
  detach(); hideGate();
  ep = D.episodes.find(e => e.slug === slug) || D.episodes[0];
  segs = ep.segments; gates = segs.filter(s => s.kind === 'pause' && s.stop); revealed = new Set(); armed = new Map(gates.map(g => [g.id, true]));
  active = -1; lastT = 0; chapterCues = null;
  for (const b of ui.tabs.querySelectorAll('[role=tab]')) { const on = b.dataset.slug === ep.slug; b.setAttribute('aria-selected', on ? 'true' : 'false'); b.tabIndex = on ? 0 : -1; }
  ui.title.textContent = ep.title;
  ui.meta.textContent = fmt(ep.duration) + ' · ' + ep.chapters.length + ' Kapitel · ' + (ep.audio ? 'Audio' : 'ohne Audio: Lesemodus mit Zeitgeber');
  ui.transcriptLink.href = ep.transcript;
  ui.pos.max = String(ep.duration);
  ui.mediaBox.replaceChildren();
  if (ep.audio) {
    const audio = el('audio', { preload: 'auto', src: ep.audio, class: 'au-audio' });
    const track = el('track', { kind: 'chapters', src: ep.vtt, srclang: 'de', label: 'Kapitel', default: true });
    audio.append(track); ui.mediaBox.append(audio);
    track.track.mode = 'hidden';
    track.addEventListener('load', () => {
      const cues = [...(track.track.cues || [])];
      if (cues.length) { chapterCues = cues.map(c => ({ id: c.id, title: c.text, start: c.startTime })); renderChapters(); update(); }
    });
    media = audio;
  } else {
    media = new Clock(ep.duration);
  }
  media.playbackRate = Number(ui.rate.value) || 1;
  const rec = store.episodes[ep.episode_id];
  media.addEventListener('loadedmetadata', () => {
    if (rec && rec.hash === ep.content_hash && rec.position > 1 && rec.position < ep.duration - 2) {
      media.currentTime = rec.position; lastT = rec.position;
      for (const g of gates) if (g.start < rec.position) armed.set(g.id, false);
      for (let i = 0; i < segs.length; i++) if (segs[i].start < rec.position) revealSeg(i);
      ui.status.textContent = 'Fortgesetzt bei ' + fmt(rec.position) + ' (Position nur in diesem Browser gespeichert).';
    } else {
      ui.status.textContent = rec && rec.hash !== ep.content_hash ? 'Episode wurde geändert – Start am Anfang.' : '';
    }
    app.dataset.loaded = ep.slug; update();
  }, { once: true });
  media.addEventListener('play', () => { clearInterval(tick); tick = setInterval(check, 50); update(); });
  media.addEventListener('pause', () => { clearInterval(tick); tick = null; update(); save(); });
  media.addEventListener('seeking', () => { lastT = media.currentTime; });
  media.addEventListener('ended', () => { update(); save(); });
  renderChapters(); renderTranscript(); update();
}

function build() {
  ui.tabs = el('div', { class: 'au-tabs', role: 'tablist', 'aria-label': 'Episoden' },
    D.episodes.map(e => el('button', { type: 'button', role: 'tab', class: 'au-tab', 'data-slug': e.slug, 'aria-controls': 'au-player',
      onclick: () => { load(e.slug); save(); } }, e.title)));
  ui.tabs.addEventListener('keydown', ev => {
    if (ev.key !== 'ArrowRight' && ev.key !== 'ArrowLeft') return;
    const tabs = [...ui.tabs.querySelectorAll('[role=tab]')], i = tabs.findIndex(t => t.dataset.slug === ep.slug);
    const n = tabs[(i + (ev.key === 'ArrowRight' ? 1 : tabs.length - 1)) % tabs.length]; n.focus(); n.click(); ev.preventDefault();
  });
  ui.title = el('h2', { class: 'au-h2', id: 'au-title' });
  ui.meta = el('p', { class: 'au-meta' });
  ui.play = el('button', { type: 'button', class: 'ds-btn ds-btn-primary au-play', 'data-action': 'play', onclick: () => toggle() }, 'Abspielen');
  ui.pos = el('input', { type: 'range', class: 'au-pos', min: '0', step: '0.1', value: '0', 'aria-label': 'Position in der Episode',
    oninput: e => seek(Number(e.target.value)) });
  ui.time = el('span', { class: 'au-time', 'aria-hidden': 'true' });
  ui.rate = el('select', { class: 'au-rate', 'aria-label': 'Wiedergabegeschwindigkeit', onchange: e => { media.playbackRate = Number(e.target.value); } },
    ['0.8', '1', '1.25', '1.5'].map(r => el('option', { value: r, selected: r === '1' }, r.replace('.', ',') + '×')));
  ui.status = el('p', { class: 'au-status', role: 'status' });
  ui.reveal = el('button', { type: 'button', class: 'ds-btn ds-btn-primary', 'data-action': 'reveal', onclick: () => reveal() }, 'Antwort zeigen');
  ui.gateQ = el('p', { class: 'au-gate-q' });
  ui.gateHint = el('p', { class: 'au-gate-hint' });
  ui.gate = el('section', { class: 'au-gate', role: 'region', 'aria-label': 'Abrufpause', hidden: true },
    el('p', { class: 'ds-eyebrow' }, 'Abrufpause – erst antworten'), ui.gateQ,
    el('p', { class: 'au-gate-how' }, 'Antworten Sie laut oder in Gedanken. Erst dann die Lösung aufdecken.'), ui.gateHint,
    el('div', { class: 'au-row' }, ui.reveal));
  ui.mediaBox = el('div', { class: 'au-media' });
  ui.chapters = el('ol', { class: 'au-chapters', 'aria-label': 'Kapitel' });
  ui.transcript = el('ol', { class: 'au-transcript', 'aria-label': 'Transkript' });
  ui.transcriptLink = el('a', { href: '#', download: true }, 'Transkript (Markdown)');
  app.replaceChildren(
    el('div', { class: 'au-head' }, el('p', { class: 'ds-eyebrow' }, 'Hören · Modalität des Kapitels'),
      el('h1', { class: 'au-h1' }, D.title),
      el('p', { class: 'au-note' }, D.evidence_note)),
    ui.tabs,
    el('section', { class: 'au-player ds-plate', id: 'au-player', role: 'tabpanel', 'aria-labelledby': 'au-title' },
      ui.title, ui.meta, ui.mediaBox,
      el('div', { class: 'au-bar' }, ui.pos, ui.time),
      el('div', { class: 'au-row au-controls' },
        el('button', { type: 'button', class: 'ds-btn', 'data-action': 'back', 'aria-label': '10 Sekunden zurück (J)', onclick: () => seek(media.currentTime - 10) }, '−10 s'),
        ui.play,
        el('button', { type: 'button', class: 'ds-btn', 'data-action': 'forward', 'aria-label': '10 Sekunden vor (L)', onclick: () => seek(media.currentTime + 10) }, '+10 s'),
        el('button', { type: 'button', class: 'ds-btn', 'data-action': 'next', 'aria-label': 'Nächstes Kapitel (N)', onclick: () => nextChapter() }, 'Nächstes Kapitel'),
        ui.rate),
      ui.status, ui.gate),
    el('div', { class: 'au-cols' },
      el('aside', { class: 'au-side' }, el('h3', { class: 'au-h3' }, 'Kapitel'), ui.chapters),
      el('section', { class: 'au-main', 'aria-label': 'Transkript mit Quellen' }, el('h3', { class: 'au-h3' }, 'Transkript'), ui.transcript)),
    el('footer', { class: 'au-foot' },
      el('p', {}, 'Tastatur: Leertaste Abspielen/Pause · J/L 10 Sekunden zurück/vor · N nächstes Kapitel. '), ui.transcriptLink));
  document.addEventListener('keydown', ev => {
    if (!media || ev.altKey || ev.ctrlKey || ev.metaKey) return;
    const tag = (ev.target.tagName || '').toLowerCase();
    if (['input', 'textarea', 'select'].includes(tag) || ev.target.isContentEditable) return;
    const k = ev.key.toLowerCase();
    if (k === ' ' || k === 'spacebar') { if (tag === 'button' || tag === 'a') return; ev.preventDefault(); toggle(); }
    else if (k === 'j') { ev.preventDefault(); seek(media.currentTime - 10); }
    else if (k === 'l') { ev.preventDefault(); seek(media.currentTime + 10); }
    else if (k === 'n') { ev.preventDefault(); nextChapter(); }
  });
  window.addEventListener('pagehide', save);
  document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'hidden') save(); });
  const last = store.last[D.unit_id];
  load(D.episodes.some(e => e.slug === last) ? last : D.episodes[0].slug);
  app.dataset.ready = '1';
}

if (!D || !Array.isArray(D.episodes) || !D.episodes.length) {
  app.replaceChildren(el('p', { class: 'au-note' }, 'Keine Episoden gefunden. Erzeugen mit: mastery audio <kurs> <kapitel>.'));
  return;
}
build();
})();
