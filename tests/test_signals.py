from datetime import UTC

from src.signals import compute, in_horizon, is_bot, parse_ts


def test_bot_time_and_horizon():
    assert is_bot("foo[bot]") and not is_bot(None)
    assert parse_ts("bad") is None
    assert in_horizon(10, 10, 2) and not in_horizon(10 + 2 * 86400, 10, 2)


def test_compute_boundaries_and_external_activity():
    t0, day = 1_800_000_000, 86400
    # Use unix-relative ISO timestamps for exact event boundaries.
    from datetime import datetime

    def iso(ts):
        return datetime.fromtimestamp(ts, UTC).isoformat()

    gh = {
        "status": "ok",
        "repo": "u/r",
        "canonical": "u/r",
        "repo_data": {
            "created_at": iso(t0 - 30 * day),
            "stargazers_count": 4,
            "topics": [],
            "language": "Py",
            "archived": False,
        },
        "star_history": [],
        "commits": [],
        # "insider" committed before launch, so they are team even though GitHub calls them CONTRIBUTOR.
        "commits_before": [{"author": {"login": "Insider"}}],
        "issues": [],
        "forks": [],
        "releases": [],
        "readme": "",
        "truncated": False,
    }
    launch_day = t0 - t0 % day
    # One star on launch day, day 2 and day 5; day 5 is outside a 5-day horizon.
    gh["star_history"] = [
        {"week": launch_day, "total": 3, "days": [1, 0, 1, 0, 0, 1, 0]}
    ]
    gh["issues"] = [
        {
            "created_at": iso(t0 + day),
            "author_association": "CONTRIBUTOR",
            "user": {"login": "insider"},
            "title": "team PR",
            "pull_request": {"merged_at": iso(t0 + day)},
        },
        {
            "created_at": iso(t0 + day),
            "author_association": "CONTRIBUTOR",
            "user": {"login": "a"},
            "title": "usage",
        },
        {
            "created_at": iso(t0 + day),
            "author_association": "CONTRIBUTOR",
            "user": {"login": "a"},
            "title": "PR",
            "pull_request": {"merged_at": iso(t0)},
        },
        {
            "created_at": iso(t0 + day),
            "author_association": "OWNER",
            "user": {"login": "owner"},
            "title": "internal",
        },
        {
            "created_at": iso(t0 - day),
            "author_association": "CONTRIBUTOR",
            "user": {"login": "b"},
            "title": "old",
        },
    ]
    gh["commits"] = [
        {"commit": {"committer": {"date": iso(t0 + day)}}},
        {"commit": {"committer": {"date": iso(t0 + day + 3600)}}},
    ]
    row = compute(
        gh,
        {
            "repo": "u/r",
            "canonical": "u/r",
            "t0": t0,
            "primary": {"objectID": "1", "title": "Hi"},
            "hn_points": 3,
            "hn_comments": 1,
            "other_posts": [],
        },
        5,
    )
    assert (
        row["stars_early"] == 1 and row["stars_late"] == 1 and row["stars_before"] == 1
    )
    assert (
        row["outside_people"] == 1
        and row["outside_issues"] == 1
        and row["outside_prs"] == 1
        and row["outside_prs_merged"] == 1
        and row["outside_contributors"] == 1
    )
    assert (
        row["active_days"] == 1
        and row["repo_age_days"] == 30
        and row["cohort"] == "existing"
    )
