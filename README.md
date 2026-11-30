# Mastery (formerly Exam Mastery)

**Status: engine and Mastery app imported and under active development — no learning product is approved.**

*From any source to lasting mastery.* Mastery is a local-first, evidence-based learning and knowledge system that turns
course material into a living scientific textbook, a workbook with complete solutions, an Anki deck (Anki/FSRS as the
only scheduler), interactive explanations and an Obsidian knowledge vault — one coherent ecosystem.

- Constitution and binding decisions: [`docs/PRODUCT_CONTRACT.md`](docs/PRODUCT_CONTRACT.md)
- Roadmap (work results A–G): [`docs/ROADMAP.md`](docs/ROADMAP.md)
- Agent rules: [`AGENTS.md`](AGENTS.md), [`CLAUDE.md`](CLAUDE.md); current checkpoint: [`NEXT_ACTION.json`](NEXT_ACTION.json)

All previously generated products remain **HUMAN_REJECTED** or pending human review; the earlier NLP material was rated
**1/5 overall** and rejected.

## Product goal

Support deep understanding, durable retention, independent problem-solving and preparation for top exam performance. This is a target, **not a guaranteed grade**.

The intended output includes:
- A precise textbook with definitions, assumptions, proofs/derivations, worked examples and verified external scholarly references.
- Workbook, complete solutions and realistic exam preparation with unassisted assessment.
- Correct mathematical typesetting and pedagogically useful original visualizations (including interactive, mathematical visual explanations where appropriate).
- A local-first learning environment for retrieval practice, spaced repetition, interleaving, gradual fading of scaffolding, feedback and competence tracking.
- Source provenance separating official lecture content, verified external extensions and uncertainty.
- Incremental, resource-efficient generation across course domains.

## Current release gate

`HUMAN_REJECTED` — the existing generated outputs are **not** approved. Passing automated checks or generating PDFs does not constitute approval.

## Repository boundary

This is a **public code repository**, not a storage destination for private or copyrighted study materials.

**Allowed (after inspection):** source code, tests, reusable templates, architectural decisions, synthetic fixtures, documentation, CI and small redistributable examples.

**Not allowed:** original lecture PDFs without redistribution rights, scanned books, personal notes or study data, credentials, provider logs containing secrets, large course-specific outputs, or unreviewed generated content.

Do not commit the current local project wholesale without a secret/license audit.

## Migration

See [migration and retention policy](docs/MIGRATION_AND_RETENTION.md). The engine was imported as a curated snapshot (PR #2, `docs/migration/IMPORT_RECORD.md`).

## Development

Work should happen through short-lived feature branches and reviewed pull requests. Maintain deterministic tests for correctness, integrity, rendering and offline behaviors. Human acceptance remains mandatory for learning-product release.

**Documentation is not evidence of implementation.** Update this README only when the corresponding code and end-to-end evidence exist.

## Engine and app

Mastery app: `bin/mastery` (start page at `http://127.0.0.1:8765`; `bin/mastery --help` for import, author, build-chapter, quality, obsidian, card-feedback). Target platform macOS (Apple silicon) and Linux; on Windows use WSL. Setup:

```bash
python3.12 -m venv .venv && .venv/bin/pip install -e '.[qa]' pytest
.venv/bin/python -m playwright install chromium
.venv/bin/python -m pytest -q
.venv/bin/exam-mastery <course-folder>
```

Details: `ENGINE_README.md`, import record `docs/migration/IMPORT_RECORD.md`. Status of previously generated learning products: **HUMAN_REJECTED**.
