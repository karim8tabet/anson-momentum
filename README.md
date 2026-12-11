# Show HN momentum assessment (23–29 Nov 2026)

Which GitHub projects launched on Show HN in one week show **genuine, durable momentum**,
and which only had **inflated, short-lived attention**?

- **Ranked assessment:** [`ranked_assessment.md`](ranked_assessment.md) (readable) and
  [`ranked_assessment.csv`](ranked_assessment.csv) (every metric)
- **Memo:** [`memo.md`](memo.md)
- **Code walkthrough:** [`docs/walkthrough.md`](docs/walkthrough.md)

## How to run

Requires Python 3.12.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
Copy-Item .env.example .env   # then fill in GITHUB_TOKEN and GROQ_API_KEY
.venv\Scripts\python run.py
```

- `GITHUB_TOKEN`: a classic personal access token with **no scopes** (public data only).
  It raises the GitHub rate limit from 60 to 5,000 requests/hour.
- `GROQ_API_KEY`: from console.groq.com. `GROQ_MODEL` defaults to `openai/gpt-oss-120b` (the largest model on Groq at pull time; the Llama models were retired).
- `--skip-llm` computes everything except the LLM judgments.
- Tests: `.venv\Scripts\python -m pip install -r requirements-dev.txt` then
  `.venv\Scripts\python -m pytest`.

**Reproducibility.** Every API response is cached under `data/` (committed), along with
the data pull time (`data/pull_meta.json`) and every LLM prompt and response
(`data/llm/`). Rerunning `run.py` reproduces the outputs exactly, with no network access and
no API keys needed. Keys are only needed to pull fresh data: delete `data/` and run again.

## What it does

1. **Window:** queries Algolia's HN Search API for `show_hn` stories with
   `created_at_i` in [2026-11-23 00:00, 2026-11-30 00:00) UTC, one day per query (Algolia
   caps a query at 1,000 hits and the week has 1,028 posts).
2. **Match:** extracts the GitHub repo from each post's link, or from its text when the
   repo is plausibly the author's own (see assumptions). Normalizes to lowercase
   `owner/repo`, dedupes (earliest post = launch; later posts listed), then merges repos
   GitHub reports under the same canonical name (renames).
3. **Screen:** 341 unique repos is far above the expected 40–90, so only repos whose post
   reached **≥ 2 HN points** are assessed (180). A 1-point post is only the submitter's own
   vote: there was no launch attention to judge.
4. **Fetch (GitHub REST):** repo metadata and topics, daily star history, commits before
   and after launch, issues and PRs, forks, releases, README; plus the HN thread.
5. **Signals:** every repo is measured over the **same horizon** after its launch
   (9 days: the time from the window's last launch to the data pull), so early-week
   launches don't get extra days.
6. **Score and label:** see below.
7. **Judge:** an LLM writes a description and an independent verdict for each repo.
8. **Output:** ranked by substance; ⚑ marks rows where the LLM disagrees with the code.

## How signal is separated from noise

Attention and substance are scored **separately**, each as the average of within-week
percentiles (counts are very skewed):

| Score | Metrics | Measures |
|---|---|---|
| Attention | HN points, HN comments, stars on launch day + next day | how loud the launch was |
| Adoption | distinct outside people opening issues/PRs, distinct outside people with a merged PR, new forks | what **other people** did |
| Maintenance | days with commits, releases | what the author kept doing |
| **Substance** | (2 × adoption + maintenance) / 3 | adoption counts double: it is the hardest signal to fake |

"Outside" excludes bots, the owner, GitHub-labelled owners/members/collaborators, and
**anyone who committed before the launch**. (GitHub labels past committers
"CONTRIBUTOR", which would make core developers look external.)

Quadrants use percentiles **plus absolute floors**, so a weak week's median project isn't
called loud or genuine:

| | substance < 50 or < 3 outside people | substance ≥ 50 and ≥ 3 outside people |
|---|---|---|
| **attention ≥ 50 and ≥ 50 HN points** | Big launch, little outside use | Big launch, used by outsiders |
| **otherwise** | Small launch, no outside use | Small launch, used by outsiders |

Also reported: **star decay** (daily star rate after the first 2 days as a fraction of
the launch rate), cohort (repo < 30 days old at launch = "new"), and a
**misleadingness** score (attention − adoption) whose top 5 loud launches are listed as
candidates for the memo.

## Where the LLM is used vs deterministic code

| Step | Done by | Why |
|---|---|---|
| Fetching HN posts, date filtering, pagination | Code | must be exact and complete |
| Finding and normalizing GitHub URLs, dedupe, matching repo ↔ post | Code | must be exact |
| All GitHub API calls, counts, time windows, star history | Code | must be exact |
| Percentiles, scores, quadrants, ranking, confidence cap | Code | must be exact and reproducible |
| One-sentence description of the project | LLM | interpretation of README and thread |
| Verdict (genuine / inflated / unclear), rationale, confidence | LLM | judgment: e.g. whether outside issue titles show real usage or noise, whether HN comments show skepticism |
| Final review and the "most misleading" pick | Human | the judgment that matters most |

Guardrails on the LLM (`src/judge.py`, the only file that calls it):
- It sees raw signals, outside issue/PR titles, a README excerpt and top HN comments,
  but **never** the code's scores or quadrant, so its verdict is independent. ⚑ marks
  disagreements for human review.
- The prompt tells it to treat the README as marketing, not evidence of adoption.
- Output is validated in code: valid JSON, exact keys, allowed values, and **every number
  in its text must appear in its input** (otherwise retried, then marked "unclear").
- Its confidence is capped by a code rule based on how much evidence exists.
- Its verdict is limited to genuine / inflated / unclear. For repos in the "Small launch, no outside use" category
  (little attention, little adoption), "inflated" just means the small attention they got was not
  backed by use; the quadrant is the more precise label there.
- The check is deliberately strict: `cerulion-inc/cerulion` stays "unclear" because the model
  kept restating a 0.06 star decay as "6%", and 6 is not in its input.
- No number in the output tables comes from the model. Temperature 0, and every prompt
  and response is saved.

## Assumptions

- **Time zone:** the brief gives none, so the window is UTC (HN's own timestamps).
- **"Links to a GitHub repository":** the post's URL is a repo, or (if the URL isn't
  GitHub) its text links a repo owned by the HN poster or whose name appears in the
  title. Other text links are usually dependencies ("built on …") and are rejected;
  the 15 rejected posts are listed in `data/window_summary.json` for review. If a post
  links several repos, the first is used. Gists, `*.github.io` and non-repo GitHub pages
  are excluded.
- **Duplicates:** the earliest post is the launch time. HN points and comments use the
  maximum across that repo's posts.
- **Star timing:** since July 2026 GitHub only lets repo admins list individual
  stargazers, so star timing comes from `/stargazers/history` (stars per UTC day).
  "First 2 days" therefore means launch day + the next UTC day.
- **Team:** the owner plus authors of the ~300 most recent commits before launch.
- **Unavailable repos** (404 at pull time) are kept at the bottom of the ranking: a
  vanished repo is itself a signal.

## Limitations

- ~9 days of data: "durable" is a prediction, not an observation. A natural validation
  is a backtest: rebuild the same day-9 signals for an older Show HN week from GitHub
  timestamps and check them against where those repos are a year later.
- Usage that never touches GitHub (web apps, package installs) is invisible; e.g. a
  web-app launch can have real users and few stars.
- Fake or purchased stars are not detected (individual stargazers are no longer visible).
- Only the default branch's commits are counted; the bot list is not exhaustive.
- Algolia may omit dead or flagged posts.
- Absolute floors (50 HN points, 3 outside people) are judgment calls, tuned once after
  inspecting this week's distribution; they are constants in `src/config.py`.
