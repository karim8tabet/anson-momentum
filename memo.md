# Memo: Show HN launches, 23–29 November 2026

There were 1,028 Show HN posts that week, linking to 341 different GitHub projects. I assessed the
180 whose post got at least 2 points (a post with 1 point only has the submitter's own vote, so
nobody else noticed it). Data was pulled on 9 December, and every project is measured over the
same 9 days after its launch.

Only 1 project had a big launch and was then used by many people outside its team. 6 had a big
launch but almost no outside use afterwards. 13 got little attention but were still used by
several outside people. 159 got little attention and no outside use. 1 was deleted.

## (a) The most misleading launch: Peat (zabaca/peat)

Peat is a copy of Neon, a well-known open-source database, updated to newer Postgres versions and
with a tool added for running it on Kubernetes. At launch it looked like a winner, with 92 HN
points and 137 GitHub stars in its first two days, the third-biggest launch of the week.

Nine days later, almost nobody outside the project had used it. Only 2 outside people opened a bug
report or offered code, and none of their code was accepted. New stars slowed to 13% of their
launch-day pace. The project was created 10 days before the post with 0 stars, so there were no
existing users.

No one can know why people upvoted, but the evidence suggests the attention was for Neon, not
Peat. The title led with Neon's name. Most of the HN discussion debated Neon's core design, not
Peat. The only two people interested in using it were Neon users who wanted Neon self-hosted or
cheaper. The rest was skepticism. Commenters called it AI slop, and an HN moderator removed some of
the author's replies as AI-generated. No one in the thread said they used Peat, and the follow-up
data agrees.

It is also misleading if you only check whether a project is active. The author made 63 code
changes and released 4 versions, so the project looks healthy. What is missing is other people.

## (b) How the approach separates real use from noise

1. Launch attention and real use are measured separately. Attention is HN points, comments and
   stars in the first two days. Real use is what outside people did: report bugs, get code
   accepted, copy the project to use it. This counts twice as much as the author's own activity,
   because it is much harder to fake.
2. Only people outside the team count. GitHub marks anyone who has contributed before as a
   "contributor", which made the projects' own developers look like outsiders (one "outsider" had
   opened 527 pull requests). Anyone who worked on the project before launch counts as team.
3. Every project gets the same 9 days, and there are fixed bars. A launch only counts as big with
   at least 50 HN points, and a project only counts as used with at least 3 different outside
   people. Without these bars, a weak week's average project would look like a success.
4. The AI judges on its own. It reads the numbers, the titles of outside people's bug reports and
   code changes, the README (which it is told to treat as advertising) and the HN comments, but
   never sees my scores. Where it disagrees with the scores, a person checks. This caught
   firstcontributions, which seems to have 396 outside contributors but is a tutorial where
   beginners practise by adding their name to a list.

Limits: nine days only allows a prediction, not proof that a project will last. The next step would
be to run the same method on an older week and check which projects actually lasted.
