# Memo: Show HN launches, 23–29 November 2026

The week had 1,028 Show HN posts linking to 341 different GitHub projects. I assessed the 180 whose
post got at least 2 points (1 point is only the submitter's own vote). Every project is measured
over the same 9 days after its launch.

Only 1 project had a big launch and was then used by many people outside its team. 6 had a big
launch but almost no outside use. 13 got little attention but were still used by several outside
people. 159 got little attention and no outside use, so they show no momentum yet.

## (a) The most misleading launch: Peat (zabaca/peat)

Peat is a copy of Neon, a well-known open-source database, updated to newer Postgres versions. At
launch it looked like a winner: 92 HN points and 137 GitHub stars in two days, the third-biggest
launch of the week.

Nine days later, almost nobody outside the project had used it. Only 2 outside people opened a bug
report or offered code, and none of their code was accepted. New stars slowed to 13% of the
launch-day pace. The project was created 10 days before the post with 0 stars, so it had no
existing users.

The evidence suggests the attention was for Neon, not Peat. The title led with Neon's name, and
most of the discussion debated Neon's design. The only two people interested in using it were Neon
users. Commenters called it AI slop, and an HN moderator removed some of the author's replies as
AI-generated. No one said they used Peat.

It also fools a check of activity alone. The author made 63 code changes and 4 releases, so the
project looks healthy. What is missing is other people.

## (b) How the approach separates real use from noise

1. Attention and real use are measured separately. Attention is HN points, comments and stars in
   the first two days. Real use is what outside people did: report bugs, get code accepted, copy
   the project to use it. It counts twice as much as the author's own activity, which is easy to
   fake alone.
2. Only people outside the team count. GitHub calls anyone who contributed before a
   "contributor", which made developers look like outsiders (one had opened 527 pull requests).
   Anyone who worked on the project before launch counts as team.
3. Every project gets the same 9 days, and there are fixed bars. A launch only counts as big with
   at least 50 HN points, and a project only counts as used with at least 3 outside people.
   Otherwise a weak week's average project would look like a success.
4. The AI gives a second opinion. It reads the numbers, outside people's bug reports and code
   changes, the README (as advertising) and the HN comments, but never sees my scores. Where it
   disagrees, a person checks. This caught firstcontributions, which seems to have 396 outside
   contributors but is a tutorial where beginners practise by adding their name to a list.

Limits: nine days allows a prediction, not proof. The next step is to run the same method on an
older week and check which projects actually lasted.
