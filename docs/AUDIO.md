# Audio modality

Audio is a *modality* of the four chapter products (PRODUCT_CONTRACT.md, "Modalities, not more products"), not a
fifth product and not a separate app. **Listening is never competence evidence**: the player writes no learning events,
and the ledger (`mastery/ledger.py`, `templates/mastery_ledger.js`) does not read its store.

## What is generated (no model calls)

`exam_mastery/audio/episodes.py` turns a valid `em-experience-v1` unit into episodes. It only transforms content the
unit already holds:

| Format | Built from | Design basis (`knowledge/principles.json`) |
|---|---|---|
| `preview` | section titles, definition blocks, competency descriptions, one card front per competency as a guiding question (no answers) | `multimedia` / `mm.1` (pre-training, segmenting) |
| `recap` | per section: summary blocks, then card question → stopping pause → answer → explanation | `retrieval_practice`, `feedback` |
| `misconceptions` | `misconceptions[]`: "Stimmt das?" + wrong example → pause → corrected example → reason | `feedback`, `retrieval_practice` |
| `oral_exam` | assessments: prompt → long pause (30–180 s by rubric size) → solution approach → rubric points; ends with the no-evidence note | `retrieval_practice`, `self_explanation` |

Every episode records `audio_transfer: DESIGN_HYPOTHESIS`, because the cited evidence comes from text and video
studies, not audio-only learning. Formats that need written dialogue (`deep_dive`, `debate`, `research_podcast`,
`case_study`) exist only as an optional authored `audio` section in the unit. Its schema is in
`exam_mastery/audio/authored.py` and is validated by `learning/experience.py`. The engine never writes dialogue.

Each episode is JSON (`em-audio-episode-v1`). A segment has `id`, `kind`
(`narration|question|pause|answer|explanation|exam_question|rubric`), speakable `text`, `display_text`,
`duration_hint`, `refs` (claims, competencies, cards, assessments, sources, teaching, misconceptions) and an `anchor`
(section title; textbook page and workbook task page when the built PDFs exist).

Each episode also has:
- a deterministic `content_hash`;
- a Markdown transcript with sources;
- a WebVTT chapter file.

Invariant (tested): no answer, explanation or rubric segment comes before the pause after its question.

## Speakable math

`audio/speech.py` turns common LaTeX into German speech: fractions, powers, indices, Greek letters, sums, products,
limits, roots, relations, %, € and $. Anything outside that subset is replaced by "(Formel im Lehrbuch, Abschnitt …)",
plus the author's `alt` text if the mathematics registry has one. Unsupported constructs include integrals, matrices,
`cases` and unknown commands. Unsupported math is never read out half-converted.

## Speech synthesis

| Backend | Behaviour |
|---|---|
| `none` (default) | Writes the scripts, transcripts and player only. The player then runs a silent timer, so the pauses still work. |
| `macos_say` | Runs `say -v <voice> -r <wpm> --file-format=WAVE --data-format=LEI16@22050`, then `afconvert -f m4af -d aac` when available. Works offline on the MacBook. |
| `piper` | Runs only with a local binary (`--piper-binary` or `MASTERY_PIPER_BIN`) and a voice model (`--voice` or `MASTERY_PIPER_MODEL`). **Check the voice model's licence before passing audio on.** |
| `command` | Runs any local program; its template must contain `{text_file}` and `{output}` (WAV). It runs without a shell. |

An unavailable backend is reported (exit code 2) and never faked.

Synthesis is incremental:
- Segment WAVs are cached by `hash(text, voice, backend, rate)` in `chapters/<id>/audio-cache/`.
- Pauses are real silence of the stated length.
- An episode is rewritten only when its content hash or the synthesis settings change, so a second run synthesises
  0 segments.

## Player and CLI

```
mastery audio <kurs> <kapitel> [--format preview|recap|misconceptions|oral_exam|authored]… \
              [--backend none|macos_say|piper|command] [--voice …] [--rate …] [--tts-command …]
mastery build-chapter <kurs> <kapitel> --audio [--audio-backend …]   # audio only when requested
```

Output goes to `courses/<kurs>/chapters/<kapitel>/build/Audio/`: `index.html` with `em_audio.js/css` and
`em_tokens.css`, `episodes.js`, and per episode `.json`, `.md`, `.vtt` and, if synthesised, `.wav` or `.m4a`.

The player is served by `mastery start` (allow-listed). The server answers byte ranges for audio, which is needed for
seeking and for Safari. It works offline with CSP `'self'`, in light and dark mode.

Player features:
- Chapters are read from the WebVTT track.
- The transcript highlights the current segment while it plays.
- **Retrieval pauses stop playback** and show the question. Answers stay hidden until "Antwort zeigen" is pressed or
  playback reaches them.
- Links go to the textbook page, Interaktiv section or task, and workbook task, plus card keys.
- Keyboard: Space (play/pause), J/L (±10 s), N (next chapter).

The playback position is stored in `localStorage` under `em-audio-v1`, bound to the episode content hash. The key is
included in `STORAGE_KEYS`, the server backup and the file import (newer entry wins). It is not an evidence store.

## Not included

- Spoken self-explanation recording (MediaRecorder). Storing it robustly would need IndexedDB plus permission handling,
  so it is left out. The pauses ask the learner to answer aloud instead.
- MathJax rendering in the player. Math is shown as source text there; the textbook remains the place for formulas.
- A link from the Mastery start page to the player.
- Owner listening review of real episodes: pending.
