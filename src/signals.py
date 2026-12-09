"""Compute deterministic launch and adoption signals."""

from datetime import UTC, datetime
from typing import Any

from src.config import (
    BOT_LOGINS,
    DAY,
    EARLY_DAYS,
    INSIDER_ASSOCIATIONS,
    ISSUE_TITLE_COUNT,
    NEW_REPO_DAYS,
)


def is_bot(login: str | None) -> bool:
    if not login:
        return False
    login = login.lower()
    return login.endswith("[bot]") or login in BOT_LOGINS


def parse_ts(iso: str | None) -> int | None:
    if not iso:
        return None
    try:
        return int(datetime.fromisoformat(iso).timestamp())
    except ValueError:
        return None


def in_horizon(ts: int | None, t0: int, horizon_days: int) -> bool:
    return ts is not None and t0 <= ts < t0 + horizon_days * DAY


def daily_stars(history: list[dict[str, Any]] | None) -> dict[int, int]:
    """Flatten GitHub's weekly star history into {UTC day start: stars that day}."""
    days: dict[int, int] = {}
    for week in history or []:
        for i, count in enumerate(week.get("days", [])):
            days[week["week"] + i * DAY] = count
    return days


def compute(
    gh: dict[str, Any], record: dict[str, Any], horizon_days: int
) -> dict[str, Any]:
    primary = record.get("primary", {})
    common = {
        "repo": record["repo"],
        "canonical": record.get("canonical"),
        "t0": record["t0"],
        "hn_points": record.get("hn_points", 0),
        "hn_comments": record.get("hn_comments", 0),
        "hn_title": primary.get("title", ""),
        "hn_url": f"https://news.ycombinator.com/item?id={primary.get('objectID', '')}",
        "other_posts": len(record.get("other_posts", [])),
    }
    if gh.get("status") == "unavailable":
        return {"status": "unavailable", **common}
    t0 = record["t0"]
    meta = gh["repo_data"]
    # Star history is per UTC day, so star windows count whole days from launch day.
    launch_day = t0 - t0 % DAY
    days = daily_stars(gh.get("star_history"))

    def stars_in_days(first: int, last: int) -> int:
        start, end = launch_day + first * DAY, launch_day + last * DAY
        return sum(n for day, n in days.items() if start <= day < end)

    early = stars_in_days(0, EARLY_DAYS)
    late = stars_in_days(EARLY_DAYS, horizon_days)
    since_launch = sum(n for day, n in days.items() if day >= launch_day)
    before = max((meta.get("stargazers_count") or 0) - since_launch, 0)
    decay = (
        round((late / (horizon_days - EARLY_DAYS)) / (early / EARLY_DAYS), 2)
        if early and horizon_days > EARLY_DAYS
        else None
    )
    owner = meta.get("owner", {}).get("login", "").lower()
    # Team = owner + anyone who committed before launch. GitHub's author_association
    # alone isn't enough: it labels past committers "CONTRIBUTOR", so core devs look external.
    team = {owner} | {
        login.lower()
        for item in (gh.get("commits_before") or [])
        if (login := (item.get("author") or {}).get("login")) and not is_bot(login)
    }
    outsiders: set[str] = set()
    contributors: set[str] = set()
    outside_issues = outside_prs = merged = 0
    titles: list[tuple[int, str]] = []
    for issue in gh.get("issues") or []:
        ts = parse_ts(issue.get("created_at"))
        if not in_horizon(ts, t0, horizon_days):
            continue
        user = issue.get("user") or {}
        login = (user.get("login") or "").lower()
        if (
            issue.get("author_association") in INSIDER_ASSOCIATIONS
            or is_bot(login)
            or login in team
        ):
            continue
        outsiders.add(login)
        titles.append((ts or 0, issue.get("title", "")))
        if "pull_request" in issue:
            outside_prs += 1
            if issue["pull_request"].get("merged_at"):
                merged += 1
                contributors.add(login)
        else:
            outside_issues += 1
    commit_days: set[str] = set()
    commits = 0
    for item in gh.get("commits") or []:
        commit = item.get("commit", {})
        author = item.get("author") or {}
        login = author.get("login")
        ts = parse_ts((commit.get("committer") or {}).get("date"))
        if ts is not None and not is_bot(login) and in_horizon(ts, t0, horizon_days):
            commits += 1
            commit_days.add(datetime.fromtimestamp(ts, UTC).date().isoformat())
    forks = sum(
        in_horizon(parse_ts(x.get("created_at")), t0, horizon_days)
        for x in (gh.get("forks") or [])
    )
    releases = sum(
        in_horizon(parse_ts(x.get("published_at")), t0, horizon_days)
        for x in (gh.get("releases") or [])
    )
    created = parse_ts(meta.get("created_at"))
    age = (t0 - created) // DAY if created is not None else None
    return {
        "status": "ok",
        **common,
        "stars_before": before,
        "stars_early": early,
        "stars_late": late,
        "star_decay": decay,
        "outside_people": len(outsiders),
        "outside_issues": outside_issues,
        "outside_prs": outside_prs,
        "outside_prs_merged": merged,
        "outside_contributors": len(contributors),
        "outside_titles": [title for _, title in sorted(titles)[:ISSUE_TITLE_COUNT]],
        "commits": commits,
        "active_days": len(commit_days),
        "forks_new": forks,
        "releases_new": releases,
        "repo_age_days": age,
        "cohort": "new" if age is not None and age < NEW_REPO_DAYS else "existing",
        "stars_total": meta.get("stargazers_count"),
        "topics": meta.get("topics", []),
        "language": meta.get("language"),
        "created_at": meta.get("created_at"),
        "archived": meta.get("archived"),
        "truncated": gh.get("truncated", False),
    }
