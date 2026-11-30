"""Anki deck v2 (B9): authored cards, two note types, semantic identities, a calm design that works in light and dark mode.

Identity model (rule C5):
- The note GUID is derived from course slug + chapter slug + the card's semantic key (e.g. "insolvency/reasons"),
  never from a generated item number or the card text. Re-exports update the same notes; Anki keeps their cards,
  scheduling and review history.
- The note types have fixed ids and fixed field/template ids, so a new export never creates a parallel note type.
- Every export stamps note modification times later than the previous export (state file next to the deck), so
  Anki's importer treats changed notes as newer and updates them.
- Removed cards are reported as retirement candidates and never deleted by the engine.

Card kinds (shown as a small label): Begriff, Zusammenhang, Vergleich, Bedingung, Rechnen, Abbildung, Denkfehler, Lückentext.

Rich cards (third note type "Mastery · Ausführlich", own frozen ID seed): focused front (one retrieval demand plus
kind-specific givens), prominent core answer, reasoning/formula/figure visible, depth, typical errors, sources and links
behind <details> (progressive disclosure). Which note type a card uses is a pure function of the card (note_role);
build_deck refuses to move an already exported key to another note type, because Anki would skip that note on import
(or, with merged note types, re-map its fields and add cards) instead of updating it.
"""
import hashlib
from html import escape as _esc
import json
import re
import shutil
import tempfile
import time
from pathlib import Path

from .common import ContractError, write_json

KIND_LABEL = {'concept': 'Begriff', 'mechanism': 'Zusammenhang', 'compare': 'Vergleich', 'condition': 'Bedingung',
              'math': 'Rechnen', 'visual': 'Abbildung', 'misconception': 'Denkfehler', 'cloze': 'Lückentext', 'fact': 'Kennzahl'}
BASIC_FIELDS = ['Key', 'Front', 'Context', 'Answer', 'Explanation', 'Example', 'Pitfall', 'Source', 'Kind']
CLOZE_FIELDS = ['Key', 'Text', 'Extra', 'Source', 'Kind']
# Rich card kinds (owner card-type candidates). Atomic/conceptual/mathematical/visual cards keep the existing kinds
# fact/concept/math/visual and may opt into the rich note type with layout='rich'.
RICH_KIND_LABEL = {'derivation': 'Herleitung', 'prediction': 'Vorhersage', 'application': 'Anwendung',
                   'mini_case': 'Fallbeispiel', 'code_trace': 'Code-Ablauf', 'research_recall': 'Forschung',
                   'discrimination': 'Unterscheidung', 'error_detection': 'Fehlersuche', 'image_occlusion': 'Bildverdeckung'}
KIND_LABEL.update(RICH_KIND_LABEL)
RICH_KINDS = frozenset(RICH_KIND_LABEL)
RICH_FIELDS = ['Key', 'Front', 'Context', 'Answer', 'Reasoning', 'Formula', 'Figure', 'Example', 'Depth', 'Errors',
               'Sources', 'Links', 'Kind']
# Card fields that only the rich note type can show; on a basic card they would be dropped silently.
RICH_ONLY = ('reasoning', 'formula', 'depth', 'errors', 'links', 'setup', 'start', 'target', 'situation', 'code',
             'flawed', 'options', 'occlude')
LINK_HREF = re.compile(r'(https?|obsidian)://[^\s"<>]+')

CSS = r"""
@font-face{font-family:"EM Sans";src:url("_em-sans-400.woff2") format("woff2");font-weight:400}
@font-face{font-family:"EM Sans";src:url("_em-sans-600.woff2") format("woff2");font-weight:600}
@font-face{font-family:"EM Sans";src:url("_em-sans-700.woff2") format("woff2");font-weight:700}
.card{font-family:"EM Sans","Source Sans 3","Helvetica Neue","Segoe UI",Roboto,Arial,sans-serif;font-size:19px;line-height:1.5;
 color:#18212b;background:#fbfbfa;text-align:left;margin:0;padding:0}
.em{max-width:620px;margin:0 auto;padding:22px 20px 26px;border-top:3px solid #1f5673}
.em-kind{display:inline-block;font-size:11px;border:1px solid #c9d6de;border-radius:2px;padding:1px 6px;font-weight:700;letter-spacing:.1em;text-transform:uppercase;color:#1f5673;margin-bottom:10px}
.em-q{font-size:22px;font-weight:600;line-height:1.36;color:#18212b;letter-spacing:-.005em}
.em-ctx{margin-top:12px;font-size:16.5px;color:#46525f}
.em-ctx img,.em-x img{max-width:100%;height:auto;display:block;margin:10px auto;border-radius:6px;background:#fff}
hr#answer{border:none;border-top:1px solid #d5dce4;margin:20px 0 16px}
.em-a{font-size:19px;font-weight:600;color:#18212b;border-left:3px solid #1f5673;padding:2px 0 2px 12px}
.em-x{margin-top:14px;font-size:16.5px;color:#2c3a4b}
.em-ex{margin-top:12px;font-size:16px;color:#2c3a4b;background:#fbf3e8;border-radius:6px;padding:9px 12px}
.em-pit{margin-top:12px;font-size:16px;color:#2c3a4b;border-left:3px solid #a8641c;padding:2px 0 2px 12px}
.em-lab{display:block;font-size:11.5px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:#5b6878;margin-bottom:2px}
.em-src{margin-top:18px;font-size:12.5px;color:#7a8592}
.em ul,.em ol{margin:6px 0 6px;padding-left:22px}.em li{margin:3px 0}
.em table{border-collapse:collapse;width:100%;font-size:15px;margin:8px 0;display:block;overflow-x:auto}
.em th{text-align:left;border-bottom:1.5px solid #18212b;padding:4px 8px}.em td{border-bottom:1px solid #d5dce4;padding:4px 8px;vertical-align:top}
.cloze{font-weight:700;color:#1f5673}
mjx-container{overflow-x:auto;overflow-y:hidden;max-width:100%}
.nightMode.card,.night_mode.card,.card.nightMode,.card.night_mode{background:#16191d;color:#dbe2ea}
.nightMode .em-q,.night_mode .em-q,.nightMode .em-a,.night_mode .em-a{color:#e8edf2}
.nightMode .em-kind,.night_mode .em-kind{color:#8fb4dc}
.nightMode .em-ctx,.night_mode .em-ctx,.nightMode .em-x,.night_mode .em-x{color:#c3ccd5}
.nightMode .em-a,.night_mode .em-a{border-left-color:#8fb4dc}
.nightMode .em-ex,.night_mode .em-ex{background:#20262d;color:#c3ccd5}
.nightMode .em-pit,.night_mode .em-pit{color:#c3ccd5;border-left-color:#d08a62}
.nightMode hr#answer,.night_mode hr#answer{border-top-color:#2d3640}
.nightMode .em th,.night_mode .em th{border-bottom-color:#c3ccd5}.nightMode .em td,.night_mode .em td{border-bottom-color:#2d3640}
.nightMode .cloze,.night_mode .cloze{color:#8fb4dc}
.nightMode .em-ctx img,.night_mode .em-ctx img,.nightMode .em-x img,.night_mode .em-x img{background:#f6f7f9;padding:4px}
@media (max-width:480px){.card{font-size:17px}.em{padding:16px 14px 20px}.em-q{font-size:19px}.em-a{font-size:17.5px}}
"""

BASIC_Q = ('<div class="em"><div class="em-kind">{{Kind}}</div><div class="em-q">{{Front}}</div>'
           '{{#Context}}<div class="em-ctx">{{Context}}</div>{{/Context}}</div>')
BASIC_A = ('<div class="em"><div class="em-kind">{{Kind}}</div><div class="em-q">{{Front}}</div>'
           '{{#Context}}<div class="em-ctx">{{Context}}</div>{{/Context}}<hr id="answer"><div class="em-a">{{Answer}}</div>'
           '{{#Explanation}}<div class="em-x">{{Explanation}}</div>{{/Explanation}}'
           '{{#Example}}<div class="em-ex"><span class="em-lab">Beispiel</span>{{Example}}</div>{{/Example}}'
           '{{#Pitfall}}<div class="em-pit"><span class="em-lab">Typischer Denkfehler</span>{{Pitfall}}</div>{{/Pitfall}}'
           '{{#Source}}<div class="em-src">{{Source}}</div>{{/Source}}</div>')
# Rich note type: only appended to its own CSS, so the basic/cloze note types (and their template hashes) stay as they were.
RICH_CSS = r"""
.em-rich .em-a{font-size:20px;line-height:1.45;padding:4px 0 4px 14px}
.em-rich .em-a p,.em-dc p,.em-x p{margin:0 0 6px}.em-rich .em-a p:last-child,.em-dc p:last-child,.em-x p:last-child{margin-bottom:0}
.em-f{margin:14px 0 2px;padding:10px 12px;background:#f1f4f7;border-radius:6px;overflow-x:auto;text-align:center;font-size:18px}
.em-f+.em-f{margin-top:6px}
.em-fig{margin:16px 0 0}.em-fig img{max-width:100%;height:auto;display:block;margin:0 auto;border-radius:6px;background:#fff}
.em-given{margin-top:12px;font-size:16.5px;color:#2c3a4b;background:#f1f4f7;border-radius:6px;padding:9px 12px}
.em-route{display:flex;flex-wrap:wrap;align-items:center;gap:4px 14px}
.em-route>span{min-width:0}.em-arrow{color:#1f5673;font-weight:700;font-size:20px}
.em-flawed{background:#fbf3e8}
.em-code{margin:12px 0 0;padding:10px 12px;background:#f1f4f7;border-radius:6px;font:14.5px/1.5 ui-monospace,"SF Mono",Menlo,Consolas,monospace;
 overflow-x:auto;white-space:pre;color:#18212b;tab-size:4}
.em .em-opts{list-style:none;padding:0;margin:12px 0 0;display:flex;flex-wrap:wrap;gap:8px}
.em .em-opts li{border:1px solid #c9d6de;border-radius:4px;padding:3px 10px;font-size:16px;margin:0}
.em-d{margin-top:10px;border-top:1px solid #d5dce4}
.em-d>summary{cursor:pointer;list-style:none;padding:10px 0 8px;font-size:12px;font-weight:700;letter-spacing:.08em;
 text-transform:uppercase;color:#1f5673;-webkit-user-select:none;user-select:none}
.em-d>summary::-webkit-details-marker{display:none}
.em-d>summary::before{content:"+";display:inline-block;width:1.3em;font-size:15px;line-height:1}
.em-d[open]>summary::before{content:"\2212"}
.em-d>summary:focus-visible{outline:2px solid #1f5673;outline-offset:2px;border-radius:2px}
.em-dc{font-size:16px;color:#2c3a4b;padding:0 0 6px}
.em-d-err>summary{color:#9a5a17}
.em-dc a{color:#1f5673;text-underline-offset:2px}
.em-rich .em-src{margin-top:0;font-size:14px;color:#5b6878}
.nightMode .em-f,.night_mode .em-f,.nightMode .em-given,.night_mode .em-given,.nightMode .em-code,.night_mode .em-code{background:#20262d;color:#c3ccd5}
.nightMode .em-flawed,.night_mode .em-flawed{background:#2a2520}
.nightMode .em-arrow,.night_mode .em-arrow{color:#8fb4dc}
.nightMode .em .em-opts li,.night_mode .em .em-opts li{border-color:#3a4652}
.nightMode .em-d,.night_mode .em-d{border-top-color:#2d3640}
.nightMode .em-d>summary,.night_mode .em-d>summary{color:#8fb4dc}
.nightMode .em-d-err>summary,.night_mode .em-d-err>summary{color:#d9a06f}
.nightMode .em-dc,.night_mode .em-dc{color:#c3ccd5}
.nightMode .em-dc a,.night_mode .em-dc a{color:#8fb4dc}
.nightMode .em-rich .em-src,.night_mode .em-rich .em-src{color:#9aa6b2}
.nightMode .em-fig img,.night_mode .em-fig img{background:#f6f7f9;padding:4px}
.nightMode .em-rich .em-lab,.night_mode .em-rich .em-lab{color:#94a0ad}
.em-rich .em-kind{font-kerning:none}
@media (max-width:480px){.em-rich .em-a{font-size:18px}.em-f{font-size:16.5px;padding:8px}.em-code{font-size:13px;padding:8px 10px}}
"""
RICH_Q = ('<div class="em em-rich"><div class="em-kind">{{Kind}}</div><div class="em-q">{{Front}}</div>'
          '{{#Context}}<div class="em-ctx">{{Context}}</div>{{/Context}}</div>')
RICH_A = ('<div class="em em-rich"><div class="em-kind">{{Kind}}</div><div class="em-q">{{Front}}</div>'
          '{{#Context}}<div class="em-ctx">{{Context}}</div>{{/Context}}<hr id="answer">'
          '<div class="em-a" role="region" aria-label="Kernantwort">{{Answer}}</div>'
          '{{#Formula}}<div class="em-f-wrap">{{Formula}}</div>{{/Formula}}'
          '{{#Reasoning}}<div class="em-x"><span class="em-lab">Begründung</span>{{Reasoning}}</div>{{/Reasoning}}'
          '{{#Figure}}<figure class="em-fig">{{Figure}}</figure>{{/Figure}}'
          '{{#Example}}<div class="em-ex"><span class="em-lab">Beispiel</span>{{Example}}</div>{{/Example}}'
          '{{#Depth}}<details class="em-d"><summary>Vertiefung</summary><div class="em-dc">{{Depth}}</div></details>{{/Depth}}'
          '{{#Errors}}<details class="em-d em-d-err"><summary>Typische Fehler</summary><div class="em-dc">{{Errors}}</div></details>{{/Errors}}'
          '{{#Links}}<details class="em-d"><summary>Weiterführend</summary><div class="em-dc">{{Links}}</div></details>{{/Links}}'
          '{{#Sources}}<details class="em-d"><summary>Quellen</summary><div class="em-dc em-src">{{Sources}}</div></details>{{/Sources}}'
          '</div>')
CLOZE_Q = '<div class="em"><div class="em-kind">{{Kind}}</div><div class="em-q" style="font-weight:500">{{cloze:Text}}</div></div>'
CLOZE_A = ('<div class="em"><div class="em-kind">{{Kind}}</div><div class="em-q" style="font-weight:500">{{cloze:Text}}</div>'
           '{{#Extra}}<hr id="answer"><div class="em-x">{{Extra}}</div>{{/Extra}}{{#Source}}<div class="em-src">{{Source}}</div>{{/Source}}</div>')


def _id(*parts, n=8, signed=True):
    return int.from_bytes(hashlib.sha256('|'.join(parts).encode()).digest()[:n], 'big', signed=signed)


def slug(s):
    s = re.sub(r'[^a-z0-9äöüß]+', '-', str(s).lower()).strip('-')
    return s or 'x'


def guid(course_slug, chapter_slug, key):
    from anki.utils import base91
    return base91(int.from_bytes(hashlib.sha256(f'em-card-v2|{course_slug}|{chapter_slug}|{key}'.encode()).digest()[:8], 'big'))


def _html(s):
    """Card text: same light markup as the books (bold, italics, lists, line breaks); math stays as \\( \\)."""
    from .typeset import md
    out = md(s)
    return out[3:-4] if out.startswith('<p>') and out.count('<p>') == 1 and out.endswith('</p>') else out


# Note-type, field and template IDs are derived from these frozen seeds, never from the display name, so a later
# display rename (Mastery brand) keeps the learner's note types and their notes (CD-8, R8 EF-1). The seeds are the
# historical display names: IDs stay bit-identical to every earlier export.
# 'rich' was added later with its own frozen seed; the two historical seeds are untouched.
NOTETYPE_ID_SEED = {'basic': 'Exam Mastery · Basis (v2)', 'cloze': 'Exam Mastery · Lückentext (v2)',
                    'rich': 'Mastery · Ausführlich (rich v1)'}
NOTETYPE_NAME = {'basic': 'Exam Mastery · Basis (v2)', 'cloze': 'Exam Mastery · Lückentext (v2)',
                 'rich': 'Mastery · Ausführlich'}  # display names; may change without changing identity


def note_role(c):
    """Which note type a card uses: a pure function of kind and layout, so it is the same in every version."""
    if c.get('kind') == 'cloze':
        return 'cloze'
    return 'rich' if c.get('kind') in RICH_KINDS or c.get('layout') == 'rich' else 'basic'


def _notetype(col, name, fields, qfmt, afmt, cloze=False, id_seed=None, css=None):
    mm = col.models
    seed = id_seed or name
    nt = mm.new(name)
    nt['id'] = _id('em-notetype-v2', seed, n=6, signed=False) or 1
    if cloze:
        nt['type'] = 1
    for f in fields:
        fld = mm.new_field(f); fld['id'] = _id('em-field-v2', seed, f); mm.add_field(nt, fld)
    t = mm.new_template('Karte'); t['id'] = _id('em-template-v2', seed); t['qfmt'] = qfmt; t['afmt'] = afmt
    mm.add_template(nt, t)
    nt['css'] = CSS if css is None else css; nt['sortf'] = 1
    mm.update(nt, preserve_usn=True)
    return mm.get(nt['id'])


def card_lint(c):
    """Rules C1-C3 and C5 for one authored card. Returns problems."""
    p = []
    key = c.get('key') or ''
    if not re.fullmatch(r'[a-z0-9][a-z0-9/_-]{2,80}', key):
        p.append('C5: semantic key missing or malformed')
    if c.get('kind') == 'cloze':
        gaps = re.findall(r'\{\{c(\d+)::', c.get('text') or '')
        if not gaps:
            p.append('C3: cloze without gaps')
        if len(set(gaps)) > 3:
            p.append('C3: more than 3 cloze numbers')
        if len((c.get('text') or '').split()) > 70:
            p.append('C3: cloze text too long (> 70 words)')
        return p
    if c.get('layout', 'basic') not in ('basic', 'rich') or (c.get('layout') == 'basic' and c.get('kind') in RICH_KINDS):
        p.append("R0: layout must be 'basic' or 'rich'; the new card kinds need the rich note type")
    if note_role(c) == 'rich':
        return p + _rich_check(c)[0]
    extra = [f for f in RICH_ONLY if c.get(f)]
    if extra:
        p.append(f"R0: fields {', '.join(extra)} are shown only by the rich note type (layout 'rich')")
    f = re.sub(r'\\\(.*?\\\)', 'X', c.get('front') or '')
    if len(f.split()) > 30:
        p.append('C1: front longer than 30 words')
    if f.count('?') != 1:
        p.append('C1: front must ask exactly one question')
    if re.search(r'(Gehen Sie|Erläutern Sie .* und .* Sie|insbesondere darauf)', f):
        p.append('C1: essay-style assignment instead of a retrieval question')
    a = re.sub(r'\\\(.*?\\\)', 'X', c.get('answer') or '')
    if len(a.split()) > 35:
        p.append('C2: direct answer longer than 35 words')
    if c.get('kind') not in KIND_LABEL:
        p.append(f'unknown kind {c.get("kind")!r}')
    from .didactic_rules import meta_language
    for fld in ('front', 'answer', 'explanation', 'example', 'pitfall', 'context'):
        if meta_language(c.get(fld) or ''):
            p.append(f'T6: production meta language in {fld}')
    return p


_STOP = frozenset('''der die das den dem des ein eine einer eines einem einen und oder ist sind war wird werden wurde
hat haben mit von vom zu zum zur im in an am auf aus bei für fur über unter durch nach vor als wie wenn dann weil
dass daß nicht kein keine nur auch noch sich es er sie wir ihr man so sehr mehr weniger welche welcher welches was
wer wo warum wieso weshalb wann wozu dieser diese dieses jede jeder jedes alle immer the a an of to is are be and or
in on for with by as that this it its not what why how which when'''.split())
_ALTERNATIVES = re.compile(r'\b(oder|or|vs\.?|versus|gegenüber)\b', re.I)
_ABBREV = re.compile(r'\b(z|d|u|s|o|v|bzw|ca|vgl|bspw|ggf|inkl|evtl|Abb|Kap|Nr|Gl|Def|Bsp|etc)\.(?:\s?[a-zA-Z]\.)?', re.I)


def _plain(s):
    """Text as the learner reads it: markup and math delimiters removed (math content kept as tokens)."""
    s = re.sub(r'<[^>]+>', ' ', str(s or ''))
    s = re.sub(r'\\[()\[\]]|\\[a-zA-Z]+|[*_`{}^$]', ' ', s)
    return s


def _tokens(s):
    return re.findall(r'\w+', _plain(s).lower())


def _texts(v):
    return [x for x in v if isinstance(x, str)] if isinstance(v, list) else ([v] if isinstance(v, str) else [])


def answer_leak(answer, front_texts, offers_alternatives=False):
    """Does the front already give the core answer away? Two signals: the normalized answer occurs verbatim on the
    front, or every distinctive answer token (no stop word, >= 3 letters, or a number) is already on the front.
    When the front offers explicit alternatives ('A oder B?'), naming the right one is the retrieval act, so only an
    answer that repeats >= 3 distinctive front tokens and nothing else counts as a leak."""
    a = _tokens(answer)
    front = [t for s in front_texts for t in _tokens(s)]
    if not a or not front:
        return False
    stem = lambda t: t[:6] if len(t) > 6 else t     # noqa: E731 - light inflection tolerance (Monate/Monaten)
    have = {stem(t) for t in front}
    distinct = [stem(t) for t in dict.fromkeys(a) if t not in _STOP and (len(t) >= 3 or t.isdigit())]
    if offers_alternatives:
        return len(distinct) >= 3 and all(t in have for t in distinct)
    seq = ' ' + ' '.join(front) + ' '
    if len(''.join(a)) >= 3 and (' ' + ' '.join(a) + ' ') in seq:
        return True
    return bool(distinct) and all(t in have for t in distinct)


def _demands(front):
    """Number of retrieval demands on a front: questions, or sentences when it is phrased as an instruction."""
    f = _ABBREV.sub('X', re.sub(r'\\\(.*?\\\)|\\\[.*?\\\]', 'X', front or ''))
    f = re.sub(r'(\d)[.,](\d)', r'\1\2', f)
    q = f.count('?')
    sentences = [x for x in re.split(r'(?<=[.!?])\s+', f.strip()) if x.strip()]
    enum = len(re.findall(r'(?:^|\s)\(?[a-d]\)\s', f))
    return max(q, len(sentences), enum)


def _rich_check(c):
    """Rules R1-R4 for a card on the rich note type. Returns (errors, warnings).
    Word counts are soft here: the core answer stays focused, depth belongs into the optional sections."""
    err, warn = [], []
    kind = c.get('kind')
    if kind not in KIND_LABEL or kind == 'cloze':
        err.append(f'unknown kind {kind!r}')
    front, answer = c.get('front') or '', c.get('answer') or ''
    if not front.strip() or not answer.strip():
        err.append('R1: front and core answer required')
    nf = len(re.sub(r'\\\(.*?\\\)', 'X', front).split())
    na = len(re.sub(r'\\\(.*?\\\)', 'X', answer).split())
    if nf > 60:
        err.append('R1: front longer than 60 words (move givens to context or setup)')
    elif nf > 30:
        warn.append(f'R1: front has {nf} words (aim for <= 30)')
    if na > 90:
        err.append('R2: core answer longer than 90 words (move the rest to reasoning or depth)')
    elif na > 35:
        warn.append(f'R2: core answer has {na} words (aim for <= 35; depth goes to optional sections)')
    if front.strip() and _demands(front) != 1:
        err.append('R1: front must contain exactly one retrieval demand (givens belong in context/setup)')
    if re.search(r'(Gehen Sie|Erläutern Sie .* und .* Sie|insbesondere darauf)', front):
        err.append('C1: essay-style assignment instead of a retrieval question')
    # kind-specific givens (R3)
    req = {'prediction': ('setup',), 'derivation': ('start', 'target'), 'mini_case': ('situation',),
           'code_trace': ('code',), 'error_detection': ('flawed',), 'image_occlusion': ('figure', 'occlude')}
    for fld in req.get(kind, ()):
        if not (isinstance(c.get(fld), str) and c[fld].strip()):
            err.append(f'R3: {kind} requires {fld}')
    if kind == 'prediction' and isinstance(c.get('setup'), str) and c['setup'].strip():
        s = c['setup']
        if not (re.search(r'\d|\\\(', s) or len(s.split()) >= 8):
            err.append('R3: prediction setup must be concrete (values, a formula or a described situation)')
    if kind == 'mini_case' and isinstance(c.get('situation'), str) and c['situation'].strip():
        if len(c['situation'].split()) < 12:
            err.append('R3: mini_case situation needs at least 12 words')
        if front.count('?') != 1:
            err.append('R3: mini_case front must ask one question about the situation')
    if kind == 'research_recall':
        ids = c.get('source_ids')
        if not (isinstance(ids, list) and ids and all(isinstance(x, str) and x for x in ids)):
            err.append('R3: research_recall requires source_ids naming the unit sources it recalls')
    opts = c.get('options')
    if opts is not None and not (isinstance(opts, list) and len(opts) >= 2 and all(isinstance(o, str) and o.strip() for o in opts)):
        err.append('R3: options must list at least two alternatives')
    if kind == 'discrimination' and not opts and not _ALTERNATIVES.search(front):
        err.append('R3: discrimination needs options or explicit alternatives on the front')
    if kind == 'application' and not any(isinstance(c.get(f), str) and c[f].strip() for f in ('context', 'setup', 'situation')):
        err.append('R3: application needs a concrete context to apply the idea to')
    if kind == 'image_occlusion' and isinstance(c.get('occlude'), str) and len(c['occlude']) > 80:
        err.append('R3: occluded label longer than 80 characters')
    # optional sections
    errors_f = c.get('errors')
    if errors_f is not None and not _texts(errors_f):
        err.append('R4: errors must be text or a list of texts')
    for ln in c.get('links') or []:
        href = ln.get('href') if isinstance(ln, dict) else None
        if isinstance(ln, dict) and not (isinstance(ln.get('label'), str) and ln['label'].strip() and isinstance(href, str)
                                         and LINK_HREF.fullmatch(href)):
            err.append('R4: links need a label and an http(s):// or obsidian:// href')
        elif not isinstance(ln, (dict, str)):
            err.append('R4: links must be texts or {label, href}')
    # R1 answer leak: the front side (question, context, kind-specific givens) must not give the core answer away.
    # A derivation's target is shown on purpose and therefore not part of the leak check.
    front_side = [front, c.get('context') or '', c.get('setup') or '', c.get('situation') or '', c.get('start') or '',
                  c.get('code') or '', c.get('flawed') or ''] + _texts(opts)
    alt = bool(opts) or bool(_ALTERNATIVES.search(front))
    if answer.strip() and answer_leak(answer, front_side, alt):
        err.append('R1: front side gives the core answer away (answer leak)')
    if kind == 'image_occlusion' and isinstance(c.get('occlude'), str) and c['occlude'].strip():
        if any(c['occlude'].strip().lower() in _plain(s).lower() for s in front_side):
            err.append('R1: occluded label appears in the front text (answer leak)')
    from .didactic_rules import meta_language
    for fld in ('front', 'answer', 'context', 'reasoning', 'explanation', 'example', 'depth', 'setup', 'situation'):
        if meta_language(c.get(fld) or ''):
            err.append(f'T6: production meta language in {fld}')
    return err, warn


def card_warnings(c):
    """Soft findings that do not block a build (word counts of rich cards, possible answer leaks on basic cards)."""
    if c.get('kind') == 'cloze':
        return []
    if note_role(c) == 'rich':
        return _rich_check(c)[1]
    front_side = [c.get('front') or '', c.get('context') or '']
    if (c.get('answer') or '').strip() and answer_leak(c['answer'], front_side, bool(_ALTERNATIVES.search(c.get('front') or ''))):
        return ['R1: front side may give the core answer away (answer leak)']
    return []


def _given(label, body, cls=''):
    return f'<div class="em-given{cls}"><span class="em-lab">{label}</span>{body}</div>'


def _mask_label(svg, label):
    """Image occlusion without client scripts: the figure's own text label is replaced by a visible '?' mask."""
    lab = re.escape(_esc(label.strip()))
    pat = re.compile(r'(<(text|tspan)\b[^>]*>)\s*' + lab + r'\s*(</\2>)')
    out, n = pat.subn(r'\1<tspan fill="#b4531b" font-weight="700">[ ? ]</tspan>\3', svg)
    if not n:
        return None
    out = re.sub(r'(<title>[^<]*</title>|aria-label="[^"]*")', lambda m: m[0].replace(_esc(label.strip()), '…'), out)
    return out


def _rich_values(c, chapter_slug, figures):
    """Field values of a rich note. figures: {figure_id: svg}; returns (values, extra media {name: svg})."""
    kind = c['kind']
    media = {}
    ctx = []
    if kind == 'prediction':
        ctx.append(_given('Ausgangslage', _html(c['setup'])))
    elif kind == 'derivation':
        ctx.append(f'<div class="em-given em-route"><span><span class="em-lab">Ausgangspunkt</span>{_html(c["start"])}</span>'
                   f'<span class="em-arrow" aria-hidden="true">→</span>'
                   f'<span><span class="em-lab">Ziel</span>{_html(c["target"])}</span></div>')
    elif kind == 'mini_case':
        ctx.append(_given('Situation', _html(c['situation'])))
    elif kind == 'error_detection':
        ctx.append(_given('Zu prüfen', _html(c['flawed']), ' em-flawed'))
    if kind == 'code_trace':
        lang = f' class="language-{slug(c["language"])}"' if c.get('language') else ''
        code = _esc(c['code'].strip('\n'), quote=False)
        ctx.append(f'<pre class="em-code"><code{lang}>{code}</code></pre>')
    if c.get('context'):
        ctx.append(_html(c['context']))
    if c.get('options'):
        ctx.append('<ul class="em-opts">' + ''.join(f'<li>{_html(o)}</li>' for o in c['options']) + '</ul>')
    img = back_img = ''
    if c.get('figure'):
        fid = c['figure']; name = f'em-{chapter_slug}-{slug(fid)}.svg'
        alt = _esc(c.get('figure_alt', 'Abbildung'), quote=True)
        back_img = f'<img src="{name}" alt="{alt}">'
        if kind == 'image_occlusion':
            svg = (figures or {}).get(fid)
            masked = _mask_label(svg, c['occlude']) if svg else None
            if masked is None:
                raise ContractError(f'CARD_LINT: {c["key"]}: occluded label {c["occlude"]!r} is not a text label of figure {fid!r}')
            mname = f'em-{chapter_slug}-{slug(fid)}-verdeckt-{hashlib.sha256(c["occlude"].encode()).hexdigest()[:8]}.svg'
            media[mname] = masked
            img = f'<img src="{mname}" alt="Abbildung mit einer verdeckten Beschriftung">'
        elif c.get('figure_side') == 'front':
            img, back_img = back_img, ''
    if img:
        ctx.append(img)
    formulas = _texts(c.get('formula'))
    formula = ''.join('<div class="em-f">' + _esc(f if re.search(r'\\[(\[]', f) else f'\\[{f}\\]', quote=False) + '</div>'
                      for f in formulas if f.strip())
    errs = [e for e in _texts(c.get('errors')) if e.strip()]
    if c.get('pitfall'):
        errs = [c['pitfall']] + errs
    errors = _html(errs[0]) if len(errs) == 1 else ('<ul>' + ''.join(f'<li>{_html(e)}</li>' for e in errs) + '</ul>' if errs else '')
    links = []
    for ln in c.get('links') or []:
        if isinstance(ln, dict):
            links.append(f'<a href="{_esc(ln["href"], quote=True)}">{_esc(ln["label"], quote=False)}</a>')
        else:
            links.append(_html(ln))
    vals = {'Key': c['key'], 'Front': _html(c['front']), 'Context': ''.join(ctx), 'Answer': _html(c['answer']),
            'Reasoning': _html(c.get('reasoning') or c.get('explanation', '')), 'Formula': formula, 'Figure': back_img,
            'Example': _html(c.get('example', '')), 'Depth': _html(c.get('depth', '')), 'Errors': errors,
            'Sources': _html(c.get('source', '')),
            'Links': ('<ul class="em-links">' + ''.join(f'<li>{x}</li>' for x in links) + '</ul>') if links else '',
            'Kind': KIND_LABEL[kind]}
    return vals, media


def build_deck(cards, deck_name, course_slug, chapter_slug, out_dir, figures=None, state_dir=None):
    """Write <out_dir>/Anki_Karten.apkg. figures: {figure_id: svg_text} referenced by cards via 'figure'.
    Returns a report with counts, identities and the update delta against the previous export."""
    from anki.collection import Collection, ExportAnkiPackageOptions
    probs = {c.get('key', '?'): card_lint(c) for c in cards}
    probs = {k: v for k, v in probs.items() if v}
    if probs:
        raise ContractError(f'CARD_LINT: {json.dumps(probs, ensure_ascii=False)[:1500]}')
    keys = [c['key'] for c in cards]
    if len(keys) != len(set(keys)):
        raise ContractError('CARD_IDENTITY: duplicate semantic keys')
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    state_p = Path(state_dir or out_dir) / f'.anki-v2-state-{course_slug}-{chapter_slug}.json'
    prev = json.loads(state_p.read_text()) if state_p.exists() else {}
    roles = {c['key']: note_role(c) for c in cards}
    # A key keeps its note type forever. Anki skips an incoming note whose GUID exists with another note type
    # ('conflicting', content never arrives); with merged note types it re-maps fields and adds cards. Both are
    # silent damage, so a switch is refused. States from before the rich type only knew basic and cloze.
    prev_roles = dict(prev.get('roles') or {})
    switched = []
    for k, r in roles.items():
        before = prev_roles.get(k) or ('legacy' if k in prev.get('seen', []) or k in prev.get('hashes', {}) else None)
        if before and before != r and not (before == 'legacy' and r != 'rich'):
            switched.append(f'{k}: {before} -> {r}')
    if switched:
        raise ContractError('CARD_IDENTITY: an exported card cannot change its note type (Anki would not update it '
                            'and its review history would be at risk). Keep the old kind/layout, or retire the key '
                            'and add a new one: ' + '; '.join(switched))
    stamp = max(int(time.time()), int(prev.get('last_export', 0)) + 1)
    with tempfile.TemporaryDirectory(prefix='em-anki2-') as td:
        col = Collection(str(Path(td) / 'c.anki2'))
        try:
            basic = _notetype(col, NOTETYPE_NAME['basic'], BASIC_FIELDS, BASIC_Q, BASIC_A, id_seed=NOTETYPE_ID_SEED['basic'])
            cloze = _notetype(col, NOTETYPE_NAME['cloze'], CLOZE_FIELDS, CLOZE_Q, CLOZE_A, cloze=True, id_seed=NOTETYPE_ID_SEED['cloze'])
            types = {'basic': basic, 'cloze': cloze}
            if 'rich' in roles.values():   # only decks with rich cards bring the third note type into a collection
                types['rich'] = _notetype(col, NOTETYPE_NAME['rich'], RICH_FIELDS, RICH_Q, RICH_A,
                                          id_seed=NOTETYPE_ID_SEED['rich'], css=CSS + RICH_CSS)
            did = col.decks.id(deck_name)
            media = []
            from .typeset import NODE
            for w in ('400', '600', '700'):
                f = NODE / f'@fontsource/source-sans-3/files/source-sans-3-latin-{w}-normal.woff2'
                if f.exists():
                    shutil.copy2(f, Path(col.media.dir()) / f'_em-sans-{w}.woff2'); media.append(f'_em-sans-{w}.woff2')
            for fid, svg in (figures or {}).items():
                name = f'em-{chapter_slug}-{slug(fid)}.svg'
                (Path(col.media.dir()) / name).write_text(svg, encoding='utf-8'); media.append(name)
            hashes, nids = {}, {}
            for c in cards:
                n = col.new_note(types[roles[c['key']]])
                n.guid = guid(course_slug, chapter_slug, c['key'])
                if roles[c['key']] == 'rich':
                    vals, extra = _rich_values(c, chapter_slug, figures)
                    for name, svg in extra.items():
                        if name not in media:
                            (Path(col.media.dir()) / name).write_text(svg, encoding='utf-8'); media.append(name)
                elif c['kind'] == 'cloze':
                    vals = {'Key': c['key'], 'Text': _html(c['text']), 'Extra': _html(c.get('extra', '')),
                            'Source': _html(c.get('source', '')), 'Kind': KIND_LABEL['cloze']}
                else:
                    ctx = _html(c.get('context', ''))
                    img = (f'<img src="em-{chapter_slug}-{slug(c["figure"])}.svg" alt="{_esc(c.get("figure_alt","Abbildung"), quote=True)}">'
                           if c.get('figure') else '')
                    # rule C1: a figure that shows the answer belongs on the back; only figures that ARE the question go on the front
                    front_fig = c.get('figure_side') == 'front'
                    ctx += img if front_fig else ''
                    vals = {'Key': c['key'], 'Front': _html(c['front']), 'Context': ctx, 'Answer': _html(c['answer']),
                            'Explanation': ('' if front_fig else img) + _html(c.get('explanation', '')), 'Example': _html(c.get('example', '')),
                            'Pitfall': _html(c.get('pitfall', '')), 'Source': _html(c.get('source', '')),
                            'Kind': KIND_LABEL[c['kind']]}
                for k, v in vals.items():
                    n[k] = v
                n.tags = [f'em::{chapter_slug}', f'em::typ::{KIND_LABEL[c["kind"]].lower()}'] + [f'em::{t}' for t in c.get('tags', [])]
                col.add_note(n, did); nids[c['key']] = n.id
                hashes[c['key']] = hashlib.sha256(json.dumps(vals, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
            # Only content that changed gets a new modification time. Anki's default import ('update if newer')
            # then leaves unchanged notes and note types alone, so the learner's own edits survive a re-import (CD-8).
            # Earlier states had no per-key times: every note of that export carried 'last_export'.
            old_h = prev.get('hashes', {})
            old_m = prev.get('mods') or {k: int(prev['last_export']) for k in old_h if prev.get('last_export')}
            mods = {k: (old_m[k] if old_h.get(k) == h and old_m.get(k) else stamp) for k, h in hashes.items()}
            for k, nid in nids.items():
                col.db.execute('update notes set mod=? where id=?', mods[k], nid)
            nt_state = {}
            for role, nt in types.items():
                h = hashlib.sha256(json.dumps([nt['name'], [f['name'] for f in nt['flds']], [(t['qfmt'], t['afmt']) for t in nt['tmpls']],
                                               nt['css'], nt.get('type', 0)], ensure_ascii=False).encode()).hexdigest()
                before = (prev.get('notetypes') or {}).get(role) or {}
                nt['mod'] = before['mod'] if before.get('hash') == h and before.get('mod') else stamp
                col.models.update(nt, preserve_usn=True); nt_state[role] = {'hash': h, 'mod': nt['mod']}
            pkg = out_dir / 'Anki_Karten.apkg'
            col.export_anki_package(out_path=str(pkg), options=ExportAnkiPackageOptions(
                with_scheduling=False, with_deck_configs=False, with_media=True, legacy=True), limit=None)
            notes, n_cards = col.note_count(), col.card_count()
        finally:
            col.close()
    old = prev.get('hashes', {})
    delta = {'new': sorted(set(hashes) - set(old)), 'changed': sorted(k for k in hashes if k in old and old[k] != hashes[k]),
             'unchanged': sorted(k for k in hashes if old.get(k) == hashes[k]),
             'retirement_candidates': sorted(set(old) - set(hashes)), 'automatic_deletion': False}
    write_json(state_p, {'schema': 'em-anki-v2-state', 'last_export': stamp, 'hashes': hashes, 'mods': mods, 'notetypes': nt_state,
                         'seen': sorted(set(prev.get('seen', [])) | set(hashes)), 'roles': {**prev_roles, **roles}})
    rep = {'package': str(pkg), 'notes': notes, 'cards': n_cards, 'media': media, 'deck': deck_name,
           'note_types': [NOTETYPE_NAME[r] for r in nt_state],
           'restamped': sorted(k for k in mods if mods[k] == stamp),
           'kinds': {k: sum(1 for c in cards if c['kind'] == k) for k in sorted({c['kind'] for c in cards})},
           'identity': 'GUID = hash(course slug, chapter slug, semantic key)', 'update_delta': delta}
    write_json(out_dir / 'anki_report.json', rep)
    return rep


def preview_html(pkg, out_dir, limit_keys=None, *, card_index=None):
    """Render the real card HTML (Anki's own template engine) to standalone pages: light/dark × question/answer."""
    from anki.collection import Collection, ImportAnkiPackageRequest, ImportAnkiPackageOptions
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    from .typeset import NODE
    shutil.copy2(NODE / 'mathjax-full/es5/tex-svg-full.js', out_dir / 'tex-svg-full.js')
    # Native Anki delimiters are supported by the bundled MathJax defaults.
    config = '<script>window.MathJax={tex:{inlineMath:[["\\\\(","\\\\)"]]},svg:{fontCache:"global"}};</script>' if card_index is None else ""
    pages = []
    with tempfile.TemporaryDirectory() as td:
        col = Collection(str(Path(td) / 'p.anki2'))
        try:
            col.import_anki_package(ImportAnkiPackageRequest(package_path=str(pkg), options=ImportAnkiPackageOptions()))
            for f in Path(col.media.dir()).iterdir():
                if card_index is None or f.suffix.lower() in {'.svg', '.png', '.jpg', '.jpeg', '.webp', '.gif', '.woff2'}:
                    shutil.copy2(f, out_dir / f.name)
            for cid in col.db.list('select id from cards order by id'):
                card = col.get_card(cid); note = card.note()
                key = note['Key']
                if limit_keys and key not in limit_keys:
                    continue
                prefix = f'{slug(key)}-{card.ord}'
                if card_index is not None:
                    prefix = hashlib.sha256(key.encode()).hexdigest() + f'-{card.ord}'
                    card_index.append({'key': key, 'ordinal': card.ord, 'prefix': prefix})
                css = card.note_type()['css']
                for side, body in (('q', card.question()), ('a', card.answer())):
                    for mode in ('light', 'dark'):
                        cls = 'card' + (' nightMode night_mode' if mode == 'dark' else '')
                        page = (f'<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
                                f'<style>{css}</style>{config}'
                                f'<script src="tex-svg-full.js"></script></head><body class="{cls}">{body}</body></html>')
                        name = f'{prefix}-{side}-{mode}.html'
                        (out_dir / name).write_text(page, encoding='utf-8'); pages.append(name)
        finally:
            col.close()
    return pages


def screenshot(pages_dir, names, out_dir, width=900, height=None):
    from playwright.sync_api import sync_playwright
    out = []
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={'width': width, 'height': height or 700})
        for n in names:
            pg.goto((Path(pages_dir) / n).resolve().as_uri())
            pg.wait_for_function('window.MathJax && MathJax.startup && MathJax.startup.promise', timeout=30000)
            pg.evaluate('MathJax.startup.promise')
            png = Path(out_dir) / (Path(n).stem + f'-{width}.png')
            pg.screenshot(path=str(png), full_page=True)
            sw = pg.evaluate('document.documentElement.scrollWidth')
            out.append({'file': str(png), 'horizontal_overflow': sw > width})
        b.close()
    return out


def verify_package(pkg):
    """Import into a throw-away collection: counts, note types, media; the user's collection is never touched."""
    from anki.collection import Collection, ImportAnkiPackageRequest, ImportAnkiPackageOptions
    with tempfile.TemporaryDirectory() as td:
        col = Collection(str(Path(td) / 'v.anki2'))
        try:
            opts = ImportAnkiPackageOptions(merge_notetypes=False, with_scheduling=False, with_deck_configs=False)
            col.import_anki_package(ImportAnkiPackageRequest(package_path=str(pkg), options=opts))
            n1, c1 = col.note_count(), col.card_count()
            col.import_anki_package(ImportAnkiPackageRequest(package_path=str(pkg), options=opts))
            return {'notes': n1, 'cards': c1, 'reimport': col.note_count() == n1 and col.card_count() == c1,
                    'note_types': sorted(x.name for x in col.models.all_names_and_ids() if x.name.startswith(('Exam Mastery', 'Mastery'))),
                    'media_missing': list(col.media.check().missing)}
        finally:
            col.close()
