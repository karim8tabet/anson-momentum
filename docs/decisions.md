# Decisions

- **2026-12-08 · UTC window, one Algolia query per day.** Brief gives no time zone; HN uses UTC. Per-day queries avoid Algolia's 1,000-hit cap (week = 1,028 posts). Alt: one query (would silently drop posts).
- **2026-12-08 · Attention and substance scored separately; rank by substance.** Brief asks genuine vs inflated; mixing them hides the gap. Alt: single combined score.
- **2026-12-08 · Adoption weighted 2× maintenance.** Others' actions are harder to fake than the author's commits. Alt: equal weights across all metrics.
- **2026-12-08 · Fixed horizon for all repos.** Fair comparison across launch days with plain counts. Alt: per-day rates (noisier, harder to audit).
- **2026-12-08 · LLM never sees scores/quadrant; numbers in its text must appear in its input.** Keeps its verdict independent so ⚑ disagreements mean something; prevents invented figures. Alt: give it the scores (it would just agree).
- **2026-12-08 · Text-only GitHub links need author = owner or repo name in title.** Avoids assessing dependencies ("built on react"). Alt: accept first link (wrong matches).
- **2026-12-08 · Screen to ≥ 2 HN points (341 → 180).** Brief allows narrowing to ~200 when large; 1-point posts had no attention to judge. Alt: assess all 341 (no signal, exceeds Groq free tier).
- **2026-12-09 · Star timing from `/stargazers/history` (daily).** Stargazer listing became admin-only in July 2026. Alt: none public at finer granularity.
- **2026-12-09 · Team = owner + pre-launch committers, on top of author_association.** GitHub labels past committers CONTRIBUTOR, so core devs looked external (527 PRs from one "outsider"). Alt: author_association only.
- **2026-12-09 · Adoption counts distinct merged-PR authors, not PR count.** One prolific person shouldn't dominate. Alt: merged PR count.
- **2026-12-09 · High substance needs ≥ 3 outside people; misleading candidates limited to ≥ 50 HN points.** With most repos at zero adoption, 1 stranger beat the median and collapsed launches looked genuine. Alt: floor of 1.
