# Show HN momentum assessment

This project looks at every GitHub project launched on Show HN between November 23 and 29, 2026,
and tries to tell apart the ones that people actually started using from the ones that only had
a good launch day.

The results are in `ranked_assessment.md` (also as `ranked_assessment.csv`, with every number).
The one-page memo is `memo.md`.


## How to run it

You need Python 3.12.

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python run.py
```

All the data I pulled is saved in the `data` folder, so this reproduces my results exactly, with
no internet and no API keys. To pull fresh data instead, delete `data`, copy `.env.example` to
`.env` and fill in a GitHub token (no permissions needed, it only raises the rate limit) and a
Groq API key. To run the tests, install `requirements-dev.txt` and run `pytest`.


## What it does

1. Gets every Show HN post from the week through the Algolia Hacker News API. There were 1,028.
2. Finds the GitHub repository each post links to and removes duplicates. That leaves 341
   projects.
3. Keeps the 180 projects whose post got at least 2 points. A post with 1 point only has the
   submitter's own vote, so nobody noticed it and there is no launch to judge. The brief allows
   narrowing the list when it is much larger than expected (40 to 90).
4. Gets each project's data from the GitHub API: stars per day, commits, issues and pull
   requests, forks, releases and the README. It also gets the HN comments.
5. Measures every project over the same 9 days after its launch, so projects launched early in
   the week don't get extra time.
6. Gives each project two scores. One is how big the launch was (HN points, comments, stars in
   the first two days). The other is how much it was used afterwards, mostly by people outside
   the team: different people opening issues or pull requests, outside code that got accepted,
   and new forks. The author's own activity (days with commits, releases) counts too, but half
   as much, because it is easy to inflate.
7. Puts each project in one of four groups: big launch and used by outsiders, big launch with
   little outside use, small launch but used by outsiders, small launch with no outside use. A
   launch only counts as big with at least 50 HN points, and a project only counts as used with
   at least 3 different outside people. The group gives the final judgment: used by outsiders is
   genuine, a big launch with little outside use is inflated, and a small launch with no outside
   use is no momentum (there was little attention to inflate).
8. Asks an LLM for a short description of each project and its own verdict, which is shown as a
   second opinion beside the judgment. Then it writes the ranked list. Projects are ranked by how
   much they were used.


## Where I used the LLM and where I used plain code

Everything that has to be exact is plain code: calling the APIs, finding posts in the date
range, matching posts to repositories, removing duplicates, every count, every score and the
ranking. No number in the results comes from the LLM.

The LLM (`openai/gpt-oss-120b` on Groq) is only used for judgment, in `src/judge.py`. For each
project it reads the numbers, the titles of issues and pull requests from outside people, part
of the README and the top HN comments. It writes a one-sentence description and says whether
the attention looks genuine or inflated, why, and how confident it is.

A few rules keep it honest. It never sees my scores, so its verdict is independent, and when it
disagrees with the scores the row is marked for a person to check. It is told the README is
advertising, not proof of use. The code rejects its answer if it is not valid, or if it writes
a number that was not in what it was given. Its confidence is capped when there is little data.
Every prompt and answer is saved in `data/llm`.


## Assumptions

- The brief gives no time zone, so the week is in UTC, which is what HN uses.
- A post counts if its link is a GitHub repository. If the link goes somewhere else, a GitHub
  link in the post text counts only if the poster owns that repository or its name is in the
  title. Otherwise it is usually a tool the project uses ("built with..."). The 15 posts rejected
  this way are listed in `data/window_summary.json`.
- If a repository was posted more than once, the earliest post is the launch.
- People on the project's team don't count as outside users. The team is the owner, anyone
  GitHub lists as a member or collaborator, and anyone who made commits before the launch.
- Since July 2026, only a repository's admins can see who starred it. So star timing comes from
  GitHub's star history, which gives stars per day. "First two days" means the launch day and
  the day after.
- Projects that were deleted or made private are kept at the bottom of the list.


## Limits

Nine days is only enough to make a prediction, not to prove a project will last. The next step
would be to run the same method on an older week and see which projects really lasted. Use that
never touches GitHub, like people using a web app in the browser, can't be seen. Fake stars
can't be detected anymore. The two bars (50 points and 3 outside people) are my judgment, and
they are easy to change in `src/config.py`.
