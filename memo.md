# Memo: Show HN launches, 23–29 November 2026

**Scope.** 1,028 Show HN posts in the window; 341 unique GitHub repos. I assessed the 180 whose
post reached at least 2 HN points (a 1-point post is only the submitter's own vote). Data pulled
9 December; every repo is measured over the same 9 days after its launch. Result: 1 genuine
momentum, 6 inflated, 13 quiet builders, 159 noise, 1 deleted.

## (a) Most misleading launch: Peat (`zabaca/peat`)

Peat is a copy of Neon's open-source serverless Postgres, updated to Postgres 18/19 with a
Kubernetes operator added. On launch it looked like a clear winner: **92 HN points and 137 GitHub
stars in its first two days**, the third-largest launch burst of the week.

Nine days later, almost no one outside the project has used it:

- **2 outside people** opened anything (1 issue, 2 PRs); **no outside PR was merged**.
- Stars fell to **13% of their launch pace** (64 over the next 7 days).
- The repo was created 10 days before the post with 0 stars: there was no existing user base.

The attention was largely borrowed. People upvoted Neon's design and the idea of self-hosting it,
not evidence that Peat works for anyone. The HN comments confirm this: one person said they would
use it to stop paying Neon, while others called it AI-generated and asked the author to write the
README in their own words. A debate inflates the comment count; it does not indicate usage.

Why Peat rather than a smaller collapse (e.g. `clanker-rkqemu`, whose stars fell to 2% of launch
pace)? Because the size of the gap matters: Peat is the loudest inflated launch whose activity lives on GitHub (`vibe-japanese` had more points
but was a web app; see Limits), so it is the one most likely to mislead someone reading launch numbers. It is also misleading *inside* a naive model: the author shipped 63 commits and 4
releases, so activity-based scores look healthy. What is missing is other people.

## (b) How the approach separates signal from noise

1. **Attention and substance are scored separately.** Attention = HN points, comments and launch
   stars. Substance = adoption (what *other people* did: distinct outsiders opening issues/PRs,
   outsiders with merged PRs, new forks), weighted 2× over maintenance (the author's active days
   and releases). Others' actions are much harder to fake than your own commits.
2. **"Outside" means outside the team.** GitHub labels anyone who has committed before as a
   "contributor", which made core developers look external (one "outsider" had 527 PRs). The team
   is the owner plus everyone who committed before launch.
3. **Fair and absolute comparisons.** Every repo gets the same 9-day horizon. Scores are
   within-week percentiles, but labels also need absolute floors (≥ 50 HN points to count as loud,
   ≥ 3 outside people to count as adopted), so a weak week's median project isn't called genuine.
4. **The LLM judges independently.** It reads raw signals, the titles of outsiders' issues and PRs,
   the README (told to treat it as marketing) and HN comments, but never the code's scores. Code
   flags disagreements for review and rejects any number it writes that is not in its input. This
   caught `firstcontributions`: 396 "outsiders" who were beginners adding their name in a tutorial,
   activity that looks like adoption but isn't.

**Limits.** Nine days is a forecast, not proof of durability; the natural next step is a backtest
on an older Show HN week. Usage that never touches GitHub is invisible: `vibe-japanese` (216 points)
linked to a web app, so few GitHub stars says little about its real users.
