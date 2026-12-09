"""Fetch and normalize Show HN posts from Algolia."""

import html
import json
import re
import time
from pathlib import Path
from typing import Any

import requests

from src.config import WINDOW_END, WINDOW_START

BLOCKED = {
    "orgs",
    "sponsors",
    "features",
    "topics",
    "marketplace",
    "apps",
    "settings",
    "login",
    "about",
    "collections",
    "trending",
    "explore",
    "enterprise",
    "pricing",
    "users",
    "site",
    "customer-stories",
    "readme",
    "security",
    "solutions",
    "notifications",
}


def extract_github_repos(text: str | None) -> list[str]:
    if not text:
        return []
    value = html.unescape(text)
    pattern = re.compile(
        r"(?<![\w.-])(?:https?://)?(?:www\.)?github\.com/([^/\s?#<>]+)/([^/\s?#<>]+)",
        re.IGNORECASE,
    )
    repos: list[str] = []
    for owner, name in pattern.findall(value):
        owner = owner.lower().rstrip(".,;:)'\">")
        name = name.lower().rstrip(".,;:)'\">").removesuffix(".git")
        if owner in BLOCKED or not owner or not name:
            continue
        repo = f"{owner}/{name}"
        if repo not in repos:
            repos.append(repo)
    return repos


def fetch_window_posts(start: int, end: int) -> list[dict[str, Any]]:
    posts: dict[str, dict[str, Any]] = {}
    fields = (
        "objectID",
        "title",
        "url",
        "story_text",
        "points",
        "num_comments",
        "created_at_i",
        "author",
    )
    for day_start in range(
        start, end, 86400
    ):  # one day per query keeps each under 1000 hits
        day_end = min(day_start + 86400, end)
        page = 0
        while True:
            params: dict[str, str | int] = {
                "tags": "show_hn",
                "numericFilters": f"created_at_i>={day_start},created_at_i<{day_end}",
                "hitsPerPage": 1000,
                "page": page,
            }
            response = requests.get(
                "https://hn.algolia.com/api/v1/search_by_date",
                params=params,
                timeout=30,
            )
            response.raise_for_status()
            hits = response.json().get("hits", [])
            for hit in hits:
                if start <= int(hit.get("created_at_i", 0)) < end:
                    posts[str(hit["objectID"])] = {key: hit.get(key) for key in fields}
            if not hits:
                break
            page += 1
    return sorted(
        posts.values(), key=lambda p: (int(p["created_at_i"]), int(p["objectID"]))
    )


def repo_for_post(post: dict[str, Any]) -> tuple[str | None, str]:
    repos = extract_github_repos(post.get("url"))
    if repos:
        return repos[0], "url"
    repos = extract_github_repos(post.get("story_text"))
    if not repos:
        return None, "none"
    repo = repos[0]
    norm = lambda value: re.sub(r"[-_.\s]", "", value.lower())
    if repo.split("/")[0] == str(post.get("author", "")).lower() or norm(
        repo.split("/")[1]
    ) in norm(str(post.get("title", ""))):
        return repo, "text"
    return None, "text_rejected"


def dedupe(posts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[str, list[dict[str, Any]]] = {}
    for post in posts:
        groups.setdefault(post["repo"], []).append(post)
    out = []
    for repo, items in sorted(groups.items()):
        ordered = sorted(
            items, key=lambda p: (int(p["created_at_i"]), int(p["objectID"]))
        )
        primary = ordered[0]
        out.append(
            {
                "repo": repo,
                "primary": primary,
                "other_posts": [
                    {
                        k: p.get(k)
                        for k in ("objectID", "created_at_i", "points", "num_comments")
                    }
                    for p in ordered[1:]
                ],
                "t0": int(primary["created_at_i"]),
                "hn_points": max(int(p.get("points") or 0) for p in items),
                "hn_comments": max(int(p.get("num_comments") or 0) for p in items),
            }
        )
    return out


def screen(records: list[dict[str, Any]], min_points: int) -> list[dict[str, Any]]:
    """Keep repos whose best HN post reached min_points."""
    return [r for r in records if r["hn_points"] >= min_points]


def merge_by_canonical(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    indexed: dict[str, dict[str, Any]] = {}
    for record in sorted(records, key=lambda r: (r.get("t0", 0), r.get("repo", ""))):
        canonical = record.get("canonical")
        if not canonical or canonical not in indexed:
            result.append(record)
            if canonical:
                indexed[canonical] = record
            continue
        keep = indexed[canonical]
        keep["other_posts"].append(record.get("primary", {}))
        keep["other_posts"].extend(record.get("other_posts", []))
        keep["hn_points"] = max(keep.get("hn_points", 0), record.get("hn_points", 0))
        keep["hn_comments"] = max(
            keep.get("hn_comments", 0), record.get("hn_comments", 0)
        )
    return sorted(result, key=lambda r: r.get("repo", ""))


def load_or_fetch(refresh: bool = False) -> dict[str, Any]:
    path = Path("data/hn_posts.json")
    if path.exists() and not refresh:
        return json.loads(path.read_text(encoding="utf-8"))
    posts = fetch_window_posts(WINDOW_START, WINDOW_END)
    result = {"fetched_at": int(time.time()), "posts": posts}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(result, indent=2, ensure_ascii=False, sort_keys=True),
        encoding="utf-8",
    )
    return result
