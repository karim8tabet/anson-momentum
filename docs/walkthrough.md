# Code walkthrough (interview prep)

## The whole pipeline in one picture

```
run.py
 1. fetch_hn      Algolia → 1,028 Show HN posts (23–29 Nov 2026 UTC)
 2. fetch_hn      find the GitHub repo in each post → 343 posts → 341 unique repos
 3. fetch_hn      screen: keep repos whose post got ≥ 2 HN points → 180 repos
 4. fetch_github  for each repo: metadata, stars (with timestamps), commits, issues/PRs,
                  forks, releases, README, HN comments → saved to data/raw/
 5. fetch_hn      merge repos that turned out to be the same (renamed on GitHub)
 6. signals       count everything inside the same N-day window after each launch
 7. rank          turn counts into scores, quadrants, confidence caps, ranking
 8. judge         Groq reads raw facts + README + comments → description + verdict
 9. rank          compare code label vs LLM verdict (⚑ if they disagree), write outputs
```

Rule of thumb you can quote: **everything that is a number or a match is code; the only
thing the model produces is words** (description, verdict, rationale, confidence), and
even its confidence is capped by code.

---

## `src/config.py` — all the knobs in one place

Constants only, so every threshold is visible and easy to change.

| Constant | Value | Why |
|---|---|---|
| `WINDOW_START` / `WINDOW_END` | 2026-11-23 00:00 → 2026-11-30 00:00 UTC | The brief says "23–29 Nov inclusive" with no time zone; UTC is the HN/Algolia standard. End is *exclusive* (midnight of the 30th), which makes the 29th fully included. |
| `EARLY_DAYS = 2` | | "Launch burst" = first 48h after the post. |
| `BOT_LOGINS` | dependabot, github-actions… | Bots aren't people; they must not count as adoption. Anything ending in `[bot]` is also a bot. |
| `INSIDER_ASSOCIATIONS` | OWNER, MEMBER, COLLABORATOR | GitHub's own label for insiders. |
| `PRE_LAUNCH_COMMIT_PAGES = 3` | | Anyone among the last ~300 pre-launch committers is also team. |
| `MIN_OUTSIDE_PEOPLE_HIGH_SUBSTANCE = 3` | | High substance needs ≥ 3 distinct strangers engaging. |
| `MIN_HN_POINTS_SCREEN = 2` | | The narrowing rule (341 → 180). |
| `MIN_HN_POINTS_HIGH_ATTENTION = 50` | | Absolute floor: a repo can't be "loud" unless ≥ 50 points, even if it beats the week's median. |
| `NEW_REPO_DAYS = 30` | | Repo < 30 days old at launch = "new"; else "existing project". |
| `README_CHARS`, `COMMENT_*`, `ISSUE_TITLE_COUNT` | | Keep LLM prompts short (Groq free-tier token budget). |

---

## `src/fetch_hn.py` — get the window and match posts to repos

**`fetch_window_posts`** (line 59). Queries Algolia's `search_by_date` with
`tags=show_hn` and a `created_at_i` range. Two details to defend:
- It queries **one day at a time**. Algolia returns at most 1,000 hits per query; the week
  has 1,028 posts, so a single query would have silently lost some. Per-day slices stay
  well under the cap.
- It **re-checks the time range in code** and dedupes by `objectID`, so the window is
  exact even if the API misbehaves.

**`extract_github_repos`** (line 39). A regex that finds `github.com/<owner>/<repo>` in a URL
or in the post's HTML text, then normalizes it: lowercase, strip `.git`, drop
`/tree/...`, `#readme`, `?tab=...`, trailing punctuation. It rejects gists,
`*.github.io`, `raw.githubusercontent.com`, and non-repo pages like `github.com/orgs/...`
or `github.com/sponsors/...`. Lowercasing matters because GitHub names are
case-insensitive: `Foo/Bar` and `foo/bar` are the same repo.

**`repo_for_post`** (line 101). Decides which repo a post is about:
1. If the post's **link** is a GitHub repo → that's it (`source = "url"`).
2. Otherwise look in the **post text**, but only accept the repo if the HN author is the
   GitHub owner, or the repo's name appears in the title. Why: a post linking to
   `myapp.com` whose text says "built on github.com/facebook/react" would otherwise make us
   assess React. Rejected ones are kept in `data/window_summary.json` as `text_rejected`
   for manual review (15 of them in this window).

**`dedupe`** (line 117). Groups posts by repo. The **earliest** post is the "primary" (its
time is the launch time `t0`); later posts are listed under `other_posts`. HN points and
comments use the **max** across posts, i.e. the loudest version of that launch.

**`screen`** (line 146). Keeps repos with ≥ 2 points. The brief allows narrowing when the
set is unusually large (341 vs the expected 40–90), as long as we say how. Defence: a
1-point post is only the submitter's own vote, so there was no launch attention to judge
as genuine or inflated.

**`merge_by_canonical`** (line 151). After GitHub tells us each repo's real current name
(`full_name`), two HN posts that used the old and new name of a renamed repo are merged,
keeping the earliest.

**`load_or_fetch`** (line 171). Saves the posts to `data/hn_posts.json`; reruns read the
file, so results don't change if HN scores change later.

---

## `src/fetch_github.py` — GitHub API with caching

**`make_session`** (line 18). Sends the token on every GitHub request. A token raises the
limit from 60 to 5,000 requests/hour.

**`get_paged`** (line 30). The one function every API call goes through:
- **Cache first**: if `data/raw/<owner>__<repo>/<name>.json` exists, return it and make
  no request. This makes reruns free and the results reproducible.
- **Pagination**: GitHub returns 100 items per page and a `Link: rel="next"` header;
  we follow it up to a cap (10 pages; 400 for stars). If the cap is hit, `truncated=True`
  is recorded and shown in the output, so nothing is silently cut.
- **Errors**: 404 = repo gone (kept, marked unavailable); 409 = empty repo (no commits);
  rate limit hit → sleep until GitHub's reset time; 5xx → retry 3× with backoff; anything
  else → stop with a clear error instead of producing wrong numbers.

**`fetch_repo`** (line 122). For each repo it calls: repo metadata, **stargazers with
history** (`/stargazers/history`: stars per UTC day. Since July 2026 GitHub only lets a
repo's admins list individual stargazers, so per-day counts are the finest public timing),
commits since launch, commits *before* launch (to identify the team), issues+PRs since launch, forks (newest first, stops once
older than the launch), releases, README, and the HN thread (from Algolia, without the
GitHub token).

---

## `src/signals.py` — the deterministic measurements

**`in_horizon`** (line 32). The **fixed horizon** idea: every repo is measured over the
same N days after its own launch, where N = days between the latest launch in the window
and the data pull date. Without this, a Nov 23 launch would get ~6 more days to collect
issues than a Nov 29 launch. Same window for everyone = fair comparison, plain counts, no
per-day rates needed.

**`compute`** (line 36) produces, per repo:

| Signal | Meaning | Why it matters |
|---|---|---|
| `stars_before` | total stars − stars since launch day | old project vs brand-new one |
| `stars_early` | stars on launch day + next day (whole UTC days) | launch burst (attention) |
| `stars_late` | stars from day 2 to day N | did interest continue? |
| `star_decay` | late daily rate ÷ launch daily rate | 0.02 = interest fell to 2% of launch pace (hype); 0.5 = kept half its pace |
| `outside_people` | distinct people who opened an issue or PR, excluding bots, the owner, GitHub-labelled insiders, and anyone who committed before launch | **the core adoption signal**: strangers using it hard enough to report problems |
| `outside_contributors` | distinct outsiders with a merged PR | the maintainer accepted a stranger's work; counted as people so one prolific person can't dominate |
| `outside_issues` / `outside_prs` / `outside_prs_merged` | breakdown | a *merged* outside PR means the maintainer accepted a stranger's work |
| `forks_new` | forks created in the horizon | people copying it to use or modify |
| `commits`, `active_days` | author's work (bots excluded) | is it maintained? `active_days` (distinct days) beats raw commits, which are easy to inflate |
| `releases_new` | releases in the horizon | shipping versions people can depend on |
| `repo_age_days`, `cohort` | age at launch | new demo vs existing project |

One subtle detail worth mentioning in an interview: GitHub's `issues?since=` filter is
by **last updated** time, not creation time. So an old issue with a new comment would
sneak in. The code re-filters by `created_at` itself.

---

## `src/rank.py` — scores, quadrants, ranking, output

**`percentile`** (line 54). Raw counts are extremely skewed (one repo with 2,000 stars,
most with 5). So each metric is turned into "what % of this week's repos it beats"
(ties count half). Deterministic and tie-safe.

**`score_rows`** (line 66). Three groups, each = average of its metric percentiles:
- **Attention** = HN points, HN comments, stars in first 2 days.
- **Adoption** = outside people, outside contributors, new forks: *what other people did.*
- **Maintenance** = active days, releases: *what the author did.*
- **Substance** = (2 × adoption + maintenance) / 3. Adoption counts double because other
  people's actions are much harder to fake than your own commits.
- **Misleading** = attention − adoption. Big positive = loud launch, little real use.
  The top 5 are printed as candidates for the memo.

**`quadrant`** (line 86). High attention = attention ≥ 50 **and** ≥ 50 HN points. High
substance = substance ≥ 50 **and** at least 3 outside people. The absolute floors stop a
weak week's median project from being called "loud" or "genuine".

| | low substance | high substance |
|---|---|---|
| **high attention** | Big launch, little outside use | Big launch, used by outsiders |
| **low attention** | Small launch, no outside use | Small launch, used by outsiders |

**`code_label`** maps those to the brief's words: genuine / inflated / neither.

**`evidence_cap` + `final_confidence`** (lines 115, 128). Confidence is the *lower* of the
LLM's confidence and a code cap: almost no stars and no outside people → at most "low";
under 100 stars → at most "medium". The model can't be confident without evidence.

**`needs_review`** (line 133). ⚑ when the LLM's independent verdict disagrees with the
code's label. These rows are where your own judgment goes.

**`order`** (line 144). Rank by substance, then attention, then name (deterministic tie
break). Unavailable (404) repos go last but stay listed: a vanished repo is itself a
signal.

**`write_outputs`** (line 156). Writes `ranked_assessment.csv` (every metric, for
checking) and `ranked_assessment.md` (header with window, pull date, horizon and counts;
misleading candidates; summary table; one section per repo with rationale).

---

## `src/judge.py` — the only file that calls the LLM

**`SYSTEM_PROMPT`** (line 14). Tells the model to: use only the facts given; treat the
README as marketing; treat other people's actions (issues, PRs, forks) as adoption
evidence; read the *titles* of outside issues to tell real usage ("crashes on large
files") from noise ("fix typo"); explain *why* momentum will or won't last; return JSON.

**`build_prompt`** (line 38). Gives the model raw signals, outside issue titles, a short
README excerpt and the top HN comments, but **never** the code's scores or quadrant.
Why: if it saw the code's answer it would just agree, and the ⚑ disagreement check would
be meaningless. It judges independently.

**`validate`** (line 51). Deterministic checks on the model's answer: valid JSON, exactly
the four keys, verdict ∈ {genuine, inflated, unclear}, confidence ∈ {high, medium, low},
and **every number in its text must appear in what the model was given** (system + user prompt), so it can't invent figures.
Fails → retry (3 attempts) → fallback "unclear / low".

**`judge`**. Calls Groq (`openai/gpt-oss-120b`; Groq retired the Llama models) at temperature 0. Groq's free tier allows ~8,000 tokens/minute, so on HTTP 429 it waits for the limit to reset instead of failing. Saves prompt, every raw response and
the result to `data/llm/<repo>.json`. If the same prompt and model were already answered,
it reuses the saved answer: reruns are identical and cost nothing.

---

## `run.py` — the conductor

Checks `.env` for keys, fixes the **data pull time** in `data/pull_meta.json` (all
"since launch" numbers are relative to it; delete `data/` to start fresh), then runs the
steps above in order and writes the outputs plus `data/window_summary.json`, an audit
trail of every post in the window and how it was matched.

`--skip-llm` runs everything except Groq (useful to check the numbers first).

---

## Tests (`tests/`)

12 offline tests (no network) on the parts that must be exact: URL extraction and
normalization, post→repo matching rules, dedupe, screen, renamed-repo merge, pagination
and caching and error codes, star/issue boundaries in the horizon, outsider and bot
filtering, percentile ties, the weighting, quadrant floors, LLM output validation
(including the invented-number check), and that the prompt never leaks the scores.

---

## Questions they'll likely ask, with short answers

- **Why not just rank by stars?** Stars measure attention, and launch stars mostly come from
  the HN post itself. We separate attention from adoption and rank by adoption-weighted
  substance.
- **Why percentiles?** Counts are skewed; percentiles make metrics comparable and stop one
  huge repo from dominating. Floors keep the labels meaningful in absolute terms.
- **Why weight adoption 2×?** Strangers filing issues and getting PRs merged is the hardest
  signal to fake and the closest to real use.
- **Why a fixed horizon?** Fairness across launch days; plain counts are easier to audit.
- **What can't this catch?** Bought or fake stars, usage that never touches GitHub (people
  just installing it), package download counts, work on non-default branches. And with
  ~10 days of data, "durable" is a prediction, not an observation.
- **How would you validate it?** Backtest: GitHub timestamps let you rebuild the same day-10
  signals for an older Show HN week and check whether they predict where those repos are
  a year later.
- **Why did you narrow to 180?** 341 repos is far above the expected 40–90; 161 had a single
  point (only the submitter's vote), so they had no launch attention to judge.

- **Why not trust GitHub's CONTRIBUTOR label for "outside"?** It marks anyone who has
  committed before, so core developers looked external (one "outsider" had 527 PRs). The
  team is the owner plus everyone who committed before launch.
- **Why ≥ 3 outside people?** Most repos this week had none, so one stranger already beat
  the median and launches whose stars collapsed looked "genuine". Three distinct strangers
  in ~9 days is a small but real absolute bar.
