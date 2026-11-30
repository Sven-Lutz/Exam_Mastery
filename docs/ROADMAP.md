# Mastery roadmap (canonical, 2026-11-30)

The only roadmap. It replaces the conflicting milestone schemes M0–M6 of issue #57 and M0–M6 of issue #58, the
"product-first milestones" of #49, the (A)–(F) work packages of the #58 owner comment (28.11), the P0–P5 list of #51,
and the delivery steps in `docs/LEARNING_PLATFORM_DELIVERY_MAP.md`. Those sources stay readable as history; their
progress is credited below only where a commit, PR or test proves it. Constitution and binding decisions:
[`PRODUCT_CONTRACT.md`](PRODUCT_CONTRACT.md). Live checkpoint: [`../NEXT_ACTION.json`](../NEXT_ACTION.json).

Work results are **not strictly sequential**: vertical, actually usable learning flows come first, and Entrepreneurship
(D) does not wait for every platform capability (E). Status words: `DONE` (merged into the integration line with tests),
`PARTIAL`, `OPEN`, `OWNER` (needs the owner). Nothing in this table is a quality rating; **no product is accepted**.

| | Work result | Status | Evidence / remaining |
|---|---|---|---|
| **A** | Constitution and product contracts consolidated | DONE on `feat/mastery-consolidation-20261130` | Constitution verbatim in `PRODUCT_CONTRACT.md`; this roadmap; `LEARNING_PRODUCT_CONTRACT.md`, `AGENTS.md`, `CLAUDE.md`, `README.md`, `NEXT_ACTION.json` aligned. OWNER: approve `MASTERY_LEARNING_STANDARD.md` (still "Entwurf"); comment on #57/#58 that this file supersedes them. |
| **B** | Engine, research, branches, skills, integrations merged safely | PARTIAL | Engine stack #11–#47, research R0–R9/R6, CD-2/7/8/9/10/11 fixes, #52, #56, #60 in `integration/mastery-v1-20261127` (PR #50, CI green); this branch adds #67 uplift, #66 numeric check (fixes #61), #59 Obsidian. Not merged, by decision: #33 programme control (private references to scrub first), #3 NLP unit (superseded), `feat/rl-engine-pilot` (newest state only on the owner's Mac — port per module once pushed). OWNER: PR #50/consolidation → `main`. |
| **C** | Shared design system and coherent user journeys | PARTIAL | Tokens `em_tokens.css`, Mastery Motion, tutor UI, Lernstand. Remaining: Study Space home with three modes, exam goals, design-system documentation, a11y pass, real-screenshot review. |
| **D** | **Entrepreneurship as first complete real course** | OPEN — top priority | Generic readiness first (no private data needed): business subject profile in gates and author prompt, business interactives (cap table, unit economics, cash flow, pricing), case-reasoning tasks, business card types, a source-free synthetic Entrepreneurship unit exercising all four products, Obsidian and audio. Then, on the owner's Mac: `mastery import <Entrepreneurship folder>` → pilot chapter → all chapters by exam weight. BLOCKER: course folder is not on the development machine. |
| **E** | Anki feedback, Obsidian, written assessment, adaptive steering, incremental updates, audio modality | PARTIAL | DONE: stable GUIDs and history-preserving re-import (#46), consent-gated Anki statistics, card-feedback journal (#56), Obsidian vault with protected personal notes (#59), reimport/STALE, staged publishing, evidence bound to assessment revision. OPEN: submission workflow (handwriting), card-feedback → authoring loop, personalised cards, missing card types, rich back-side fields, meaning-level diff. PARTIAL: audio modality ([`AUDIO.md`](AUDIO.md): generated episodes, speakable math, local TTS backends, offline player; owner listening review pending). |
| **F** | Cross-domain validation with RL and patent law | PARTIAL (RL) / OPEN (law) | RL chapter pilot and authored chapters (#60, #67; local pilot on the owner's Mac). Patent law: R3 research only; needs legal-status date, norm/case sources, subsumption tasks. |
| **G** | Mastery 1.0 for human product acceptance | OPEN | Owner acceptance of a complete course experience (textbook, workbook, Anki, interactive, Obsidian, audio) per `LEARNING_PRODUCT_CONTRACT.md` §6. Learning-effect studies (ADR G5/G6) are separate and `NOT_RUN`. |

After 1.0 (Constitution II order): Research Mastery workflow (e.g. a paper such as *Attention Is All You Need*
end to end), Language Mastery (#57 M5), General Knowledge & Skill Mastery (#57 M6).

## Mapping of earlier milestone names

| Earlier label | Meaning there | Now |
|---|---|---|
| #57 M0 / #58 M0 / #49 steps 1–2 | integrated foundation, critical-defect fixes | B |
| #58 M1 Course Intelligence, #57 M1 pipeline | real course import | D (and F for other courses) |
| #58 M2 authoring orchestration (PR #60) | Generate / Continue / Update course | B (done), used by D/F |
| #58 M3 academic content, #57 M2 | RL + LinA content | F (RL); LinA = regression holdout |
| #58 M4 learning experience / tutor, #57 M3 | tutor, analytics, daily UX | C + E |
| #58 M5 Anki / Obsidian / analytics | | E |
| #58 M6 / #57 M4 Mastery 1.0 acceptance | two courses + owner acceptance | G (courses now Entrepreneurship, RL, patent law) |
| #57 M5 Language, M6 Knowledge & Skills | | post-1.0 tracks |
| #58 owner comment (A)–(F) of 28.11 | consolidate, RL batch, RL, LinA, daily UX, RC | B, F, F, holdout, C, G |
| ADR M0–M6 (`ARCHITECTURE_SYNTHESIS_ADR.md`) | **schema migration steps**, not milestones — read as S0–S6 | B/E internals |
| ADR gates G0–G7 | architecture/acceptance gates | G0–G2 → A/B, G3–G4 → G, G5–G6 study (separate), G7 → F |
| `MASTERY_V1.md` rules M1–M3 | start-page recommendation rules (code identifiers) | unchanged identifiers, C |
| CD-1…CD-11, OD-01…OD-31 | critical defects, owner decisions | unchanged identifiers |
