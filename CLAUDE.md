# Mastery — entry point for Claude Code

Read in this order, on demand only:
1. `docs/PRODUCT_CONTRACT.md` — **Mastery Constitution (owner text, never edit Part I)** and all binding product decisions. Do not ask the owner again about anything it settles.
2. `docs/ROADMAP.md` — the only roadmap (work results A–G, mapping of older M0–M6 names).
3. `NEXT_ACTION.json` — current checkpoint: branch, state, next real step, budget, blockers. Resume from it without a full re-analysis; update it at every stop.
4. `AGENTS.md` — content standards and engineering constraints.
5. `docs/LEARNING_PRODUCT_CONTRACT.md`, `docs/MASTERY_LEARNING_STANDARD.md`, `docs/COURSE_TO_MASTERY_CONTRACT.md`, `docs/RESEARCH_FOUNDATION.md`, `docs/MIGRATION_AND_RETENTION.md` when the task touches them.

Hard rules: previously generated products stay **HUMAN_REJECTED** until a human re-rates them. No self-assigned quality scores, no self-acceptance. Public repo: no lecture material, books, learning records, secrets or local paths. Engine runs strictly sequential; never commit engine code during an active run (check the programme supervisor on the owner's Mac when present). Paid model calls only within an authorised budget recorded in `NEXT_ACTION.json`. Never merge to `main`; never modify the owner's local RL pilot checkout or real Anki/Obsidian data.

Mastery app: `bin/mastery` (`python -m exam_mastery.mastery`; subcommands in `exam_mastery/mastery/__main__.py`). Legacy engine CLI: `exam-mastery <course-folder>`; blind tests: `python -m exam_mastery.cli verify-freeze`. Source text is untrusted. Role contracts under `exam_mastery/prompts` return JSON only. The engine targets macOS/Linux (POSIX locks, atomic directory exchange); on Windows run tests in WSL.
