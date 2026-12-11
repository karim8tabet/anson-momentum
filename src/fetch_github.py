"""Fetch and cache GitHub API data."""

import base64
import json
import re
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import requests

from src.config import (
    DAY,
    MAX_PAGES,
    MAX_RATE_LIMIT_WAITS,
    PRE_LAUNCH_COMMIT_PAGES,
    RAW_DIR,
)
from src.signals import parse_ts


def make_session(token: str | None) -> requests.Session:
    session = requests.Session()
    session.headers.update(
        {"X-GitHub-Api-Version": "2022-11-28", "User-Agent": "momentum-assessment"}
    )
    if token:  # not needed when every response is already cached in data/
        session.headers["Authorization"] = f"Bearer {token}"
    return session


def get_paged(
    session: requests.Session,
    url: str,
    params: dict[str, Any] | None,
    accept: str,
    cache_path: Path,
    max_pages: int,
    stop: Callable[[list[Any]], bool] | None = None,
) -> dict[str, Any]:
    if cache_path.exists():
        return json.loads(cache_path.read_text(encoding="utf-8"))
    current = url
    query = params
    body: Any = []
    status = 200
    truncated = False
    page = 0
    while current and page < max_pages:
        attempts = 0
        waits = 0
        while True:
            try:
                response = session.get(
                    current, params=query, headers={"Accept": accept}, timeout=30
                )
            except requests.RequestException:
                attempts += 1
                if attempts >= 4:
                    raise RuntimeError(f"{url} -> connection error")
                time.sleep(2**attempts)
                continue
            status = response.status_code
            if (
                status in (403, 429)
                and response.headers.get("X-RateLimit-Remaining") == "0"
                and waits < MAX_RATE_LIMIT_WAITS
            ):
                waits += 1
                time.sleep(
                    max(
                        0,
                        int(response.headers.get("X-RateLimit-Reset", time.time()))
                        - int(time.time())
                        + 1,
                    )
                )
                continue
            if status >= 500 and attempts < 3:
                attempts += 1
                time.sleep(2**attempts)
                continue
            break
        if status == 404:
            body = None
            break
        if status == 409:
            body = []
            break
        if status != 200:
            raise RuntimeError(f"{current} -> {status}")
        if "raw" in accept:
            page_body = response.text
        else:
            try:
                page_body = response.json()
            except (ValueError, json.JSONDecodeError) as exc:
                raise RuntimeError(f"{current} -> {status}") from exc
        if page == 0 and not isinstance(page_body, list):
            body = page_body
            break
        if not isinstance(body, list):
            body = []
        items = page_body if isinstance(page_body, list) else [page_body]
        body.extend(items)
        link = response.headers.get("Link", "")
        match = re.search(r'<([^>]+)>;\s*rel="next"', link)
        current = match.group(1) if match else ""
        query = None
        page += 1
        if stop and stop(items):
            current = ""
    else:
        truncated = bool(current)
    result = {"status": status, "body": body, "truncated": truncated}
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(
        json.dumps(result, indent=2, ensure_ascii=False, sort_keys=True),
        encoding="utf-8",
    )
    return result


def fetch_repo(
    session: requests.Session, repo: str, objectID: str, t0: int
) -> dict[str, Any]:
    owner, name = repo.split("/", 1)
    cache = RAW_DIR / f"{owner}__{name}"
    base = "https://api.github.com/repos/" + repo
    repo_data = get_paged(
        session, base, None, "application/vnd.github+json", cache / "repo.json", 1
    )
    if repo_data["status"] == 404:
        return {"status": "unavailable"}
    meta = repo_data["body"]
    canonical = meta["full_name"].lower()
    canonical_path = "https://api.github.com/repos/" + canonical
    since = datetime.fromtimestamp(t0, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    specs: dict[
        str,
        tuple[str, dict[str, Any] | None, str, int, Callable[[list[Any]], bool] | None],
    ] = {
        # Daily star counts, newest week first. (Listing individual stargazers is
        # admin-only since July 2026.) Stop once we have the week before launch.
        "star_history": (
            "/stargazers/history",
            {"per_page": 30},
            "application/vnd.github+json",
            MAX_PAGES,
            lambda items: not items or items[-1]["week"] < t0 - 7 * DAY,
        ),
        "commits": (
            "/commits",
            {"since": since, "per_page": 100},
            "application/vnd.github+json",
            MAX_PAGES,
            None,
        ),
        # Who worked on it before launch = the team (not outside adoption).
        "commits_before": (
            "/commits",
            {"until": since, "per_page": 100},
            "application/vnd.github+json",
            PRE_LAUNCH_COMMIT_PAGES,
            None,
        ),
        "issues": (
            "/issues",
            {"state": "all", "since": since, "per_page": 100},
            "application/vnd.github+json",
            MAX_PAGES,
            None,
        ),
        "forks": (
            "/forks",
            {"sort": "newest", "per_page": 100},
            "application/vnd.github+json",
            MAX_PAGES,
            lambda items: (
                bool(items) and (parse_ts(items[-1].get("created_at")) or 0) < t0
            ),
        ),
        "releases": (
            "/releases",
            {"per_page": 100},
            "application/vnd.github+json",
            1,
            None,
        ),
        "readme": ("/readme", None, "application/vnd.github.raw", 1, None),
    }
    results: dict[str, Any] = {}
    truncated = False
    for key, (suffix, params, accept, pages, stop) in specs.items():
        result = get_paged(
            session,
            canonical_path + suffix,
            params,
            accept,
            cache / f"{key}.json",
            pages,
            stop,
        )
        truncated |= result["truncated"]
        value = result["body"]
        if key == "readme" and value is None:
            value = ""
        if key == "readme" and isinstance(value, dict):
            value = base64.b64decode(value.get("content", "")).decode(
                "utf-8", errors="replace"
            )
        results[key] = value
    hn_item = get_paged(
        requests.Session(),
        f"https://hn.algolia.com/api/v1/items/{objectID}",
        None,
        "application/json",
        cache / "hn_item.json",
        1,
    )
    results["hn_item"] = hn_item["body"]
    truncated |= hn_item["truncated"]
    return {
        "status": "ok",
        "canonical": canonical,
        "repo_data": meta,
        **results,
        "truncated": truncated,
    }
