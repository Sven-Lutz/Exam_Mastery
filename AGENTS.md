# Agent instructions: Mastery (formerly Exam Mastery)

These are persistent project instructions for Claude Code, Codex, Gemini and other agents. The **Mastery Constitution and all binding product decisions** are in `docs/PRODUCT_CONTRACT.md` (Part I is owner text: never edit it); the only roadmap is `docs/ROADMAP.md`. Read the repository implementation and actual course artifacts before claiming anything is working.

Roles (owner decision 2026-11-30): Claude Code is lead developer (architecture, UI/UX, product, integration). Codex takes small, clearly bounded tasks and independent reviews. Gemini does independent scientific research and isolated audits. Coordinate through issues and separate branches/worktrees; never overwrite another agent's branch; no agent committees.

## Mission and priorities

The objective is not document generation for its own sake. Produce **independently usable, book-quality, academically precise learning resources** and a real learning environment that develops deep understanding, independent transfer and long-term retention while preparing for top exam performance. No grade guarantee. A passing test suite is not an academic release.

**Existing human acceptance: FAIL.** Previous NLP, RL and Attention outputs were rejected or are pending; no automation can promote them to an approved learning product. Reference courses: I Entrepreneurship (top priority), II Reinforcement Learning, III Patent law.

Priorities: correctness and user learning > depth and representation > source provenance > interaction/UX > cost efficiency > automation breadth > quantity of output.

## Non-negotiable content standards

- Start from actual lecture sources, learning objectives and past-exam evidence; expand beyond slides using verified standard textbooks, authoritative papers and useful instructional websites (e.g. GeeksforGeeks for selected introductory CS explanations). Do not confuse an accessible tutorial with primary scientific authority.
- Explain *why* each idea matters, define all symbols and assumptions, derive mathematics rigorously, distinguish theorems from heuristics, include limitations, counterexamples, examples and edge cases.
- Write in final textbook prose. No vague LLM filler, no invented focus of a lecturer, no unresolved placeholders masquerading as content.
- Visual explanations should be **original**, mathematically linked and pedagogically valuable. The communicative standard may draw on 3Blue1Brown-style intuition and animation, not copy its assets or claim its endorsement. Favor meaningful vector graphics, plots, animated transitions and interactions where they increase comprehension; never add decoration as a substitute.
- Implement learning science as actual learner workflows, not labels: retrieval practice with feedback, spaced reviews, interleaving when appropriate, worked examples with fading, stepwise hints and delayed *unassisted* competence checks. Calibrate claims to evidence and limitations.
- Separate official source facts, verified external sources, interpretation and uncertainty. Record precise provenance. Respect copyright and licensing.
- Course-adaptive requirements for mathematics, CS/ML, economics/finance and law; never force the same diagram, proof or grading format onto all courses.
- Keep outputs readable in PDF, HTML, Anki and offline interactive contexts; verify mathematical and visual rendering.

## Engineering constraints

- **Use existing code and research**: inventory before redesign. Implement fixes, not only write plans and gates.
- Avoid costly agent committees, repeated scans and broad regeneration. Prefer a strong author pass, targeted independent high-risk verification and deterministic checks. Rebuild only affected units when possible. Track model calls, tokens and human-approved learning outcomes.
- Maintain one canonical implementation, clear module boundaries, reproducible builds and representative end-to-end tests. Do not claim tests ran if they did not.
- GitHub is public. Do not commit raw lecture content, textbooks, learning records, secrets, logs or generated mass artifacts. Follow `docs/MIGRATION_AND_RETENTION.md`.
- Work autonomously on routine decisions; do not ask users to approve each intermediate step. Stop for irreversible ambiguous deletion, unauthorized spending or human academic sign-off.
- Prioritize **real, independently learnable learning flows** (first: Entrepreneurship) over additional generic engine infrastructure; never special-case the engine for one course.
- Reuse before rebuild: check the reference registries in `docs/research/` and existing modules before writing new ones.
- Preserve previously rejected outputs as compact benchmark evidence, not as approved material.

## Required report when doing product work

Give: working artifact entrypoint, implemented changes, evidence and failing checks, measured cost, storage before/after when applicable, commit/PR, precise blockers and whether human acceptance remains pending. Never claim 100% success solely from tools or model reviewers.
