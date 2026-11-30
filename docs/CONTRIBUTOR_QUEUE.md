# Contributor queue — start here

Snapshot: 2026-11-30. The [live issues](https://github.com/Sven-Lutz/Exam_Mastery/issues) and [live PRs](https://github.com/Sven-Lutz/Exam_Mastery/pulls) take precedence over this snapshot. This is a lightweight index, not a second task tracker.

## Pick a task

Read the [Constitution and product contract](PRODUCT_CONTRACT.md), the [roadmap](ROADMAP.md) and the [contribution workflow](../CONTRIBUTING.md). Check comments/PRs and claim a free issue. The base is the branch named in `NEXT_ACTION.json` (2026-11-30: `feat/mastery-consolidation-20261130`); record the exact SHA. Do not use `main` as the implementation baseline.

| Priority | Issue | Type / deliverable | Queue advice |
|---|---|---|---|
| P0 | [#61](https://github.com/Sven-Lutz/Exam_Mastery/issues/61) | Numerical solution verification | Implemented in PR #66 and merged into the consolidation branch; an independent reproduction/review is welcome. |
| P1 | [#62](https://github.com/Sven-Lutz/Exam_Mastery/issues/62) | Learning-science full-text audit | Research only, separate report. Audio learning evidence (roadmap E) is a welcome scoped addition. |
| P1 | [#63](https://github.com/Sven-Lutz/Exam_Mastery/issues/63) | Tutor workflow and adoption audit | Research only, separate report. |
| P1 | [#64](https://github.com/Sven-Lutz/Exam_Mastery/issues/64) | Explorable learning sequence benchmark + storyboard | Separate report, no shared fixture edits. |
| delegated | [#54](https://github.com/Sven-Lutz/Exam_Mastery/issues/54) | Attention academic/visual review | Check existing review/PR before claiming. |
| delegated | [#53](https://github.com/Sven-Lutz/Exam_Mastery/issues/53) | Security and data integrity | Check existing review/PR before claiming. |
| delegated | [#55](https://github.com/Sven-Lutz/Exam_Mastery/issues/55) | Anki feedback / analytics | Card-feedback journal (#56) exists; the open part is feeding it into authoring. |

The lead stream (Claude Code) works on roadmap D (Entrepreneurship) and E. PR #59 Obsidian export is integrated; do not start another implementation. Research workstreams #21–#31 have reports; pick a specific unverified gap rather than rerunning the programme. Historic NLP issues #4–#10 are quality evidence. #1, #34, #49, #51, #57, #58 are context/umbrella tasks superseded in planning by [`ROADMAP.md`](ROADMAP.md): do not claim the whole epic. No automatic closure or reassignment.

## Status and prioritization

Use issue-title prefixes [BACKLOG] or [READY] for newly scoped work, existing labels where available, and issue comments/assignees and linked PRs for actual progress. [help wanted](https://github.com/Sven-Lutz/Exam_Mastery/issues?q=is%3Aissue+is%3Aopen+label%3A%22help+wanted%22) is the live discovery view. A READY title is not a lock: check claims. P0 correctness/security/release blockers precede P1 delivery/research gaps, then P2 improvements and P3 future ideas. Reviews and independent evidence checks can proceed alongside product code with non-overlapping files. Do not promote work to accepted without maintainer review.

## Universal entry prompt

> You are a Mastery contributor. Read README.md, AGENTS.md, CONTRIBUTING.md and the linked vision and queue. Read live issues, comments, active PRs and the specified base. Claim a free highest-value scoped issue, work on an isolated branch or fork, verify against its acceptance criteria, document actual evidence and limits, and submit a draft PR. Repeat for another independent task while useful and within your authorized quota. Never merge, disclose private inputs, invent research or test results, or spend unauthorized credits. If tools or quota are unavailable, leave a safe checkpoint or report for a human.

If onboarding files are not yet on the V1 base, use the current default-branch documentation (or the proposed contributor-readiness branch before its merge) as context. Do not merge that branch into your task just to get instructions.
