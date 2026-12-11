"""Ask Groq for an independent qualitative assessment."""

import hashlib
import html
import json
import re
import time
from typing import Any

import requests

from src.config import COMMENT_CHARS, COMMENT_COUNT, LLM_DIR, README_CHARS

SYSTEM_PROMPT = "You judge whether a new open-source project's launch attention reflects genuine, durable adoption. Use only the facts given. The README is the author's marketing, not evidence of adoption. Adoption evidence is what OTHER people did (outside issues/PRs, forks) and the kind of engagement outside issue titles show (real usage problems vs. typo fixes or list additions); star_decay is the daily star rate after the first 2 days divided by the launch rate (about 1 = held its launch pace, above 1 = accelerating, below 0.2 = faded fast, which suggests launch-day hype). Explain WHY momentum is or is not likely to be durable. Any number you write must appear in the input. Return JSON with exactly: description (one sentence: what it is and the problem it solves), verdict (genuine | inflated | unclear), rationale (2-3 sentences), confidence (high | medium | low)."
FIELDS = [
    "horizon_days",
    "cohort",
    "repo_age_days",
    "stars_before",
    "hn_points",
    "hn_comments",
    "stars_early",
    "stars_late",
    "star_decay",
    "outside_people",
    "outside_issues",
    "outside_prs",
    "outside_prs_merged",
    "outside_contributors",
    "forks_new",
    "commits",
    "active_days",
    "releases_new",
    "topics",
    "language",
]

MAX_RATE_WAITS = 20
FALLBACK = {
    "description": "",
    "verdict": "unclear",
    "rationale": "LLM output could not be validated.",
    "confidence": "low",
}


def build_prompt(
    row: dict[str, Any], readme: str, comments: list[dict[str, Any]]
) -> str:
    lines = [f"{key}: {row.get(key)}" for key in FIELDS]
    lines += ["Outside issue/PR titles:"]
    lines.extend(f"- {title}" for title in row.get("outside_titles", []))
    lines += ["README:", readme[:README_CHARS], "HN comments:"]
    for comment in comments[:COMMENT_COUNT]:
        raw = re.sub(r"<[^>]+>", " ", str(comment.get("text", "")))
        lines.append(html.unescape(raw)[:COMMENT_CHARS])
    return "\n".join(lines)


def validate(text: str, prompt: str) -> dict[str, str] | None:
    try:
        value = json.loads(text)
    except (ValueError, TypeError):
        return None
    if (
        not isinstance(value, dict)
        or set(value) != {"description", "verdict", "rationale", "confidence"}
        or not all(isinstance(v, str) for v in value.values())
    ):
        return None
    value["verdict"] = value["verdict"].lower()
    value["confidence"] = value["confidence"].lower()
    if (
        value["verdict"] not in {"genuine", "inflated", "unclear"}
        or value["confidence"] not in {"high", "medium", "low"}
        or len(value["description"]) > 300
    ):
        return None
    tokens = set(re.findall(r"\d+(?:\.\d+)?", prompt))
    if any(
        number not in tokens
        for number in re.findall(
            r"\d+(?:\.\d+)?", value["description"] + " " + value["rationale"]
        )
    ):
        return None
    return value


def judge(
    row: dict[str, Any],
    readme: str,
    comments: list[dict[str, Any]],
    api_key: str,
    model: str,
) -> dict[str, str]:
    prompt = build_prompt(row, readme, comments)
    digest = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
    repo = row["repo"].replace("/", "__")
    path = LLM_DIR / f"{repo}.json"
    if path.exists():
        cached = json.loads(path.read_text(encoding="utf-8"))
        if (
            cached.get("model") == model
            and cached.get("prompt_sha256") == digest
            # Failed answers are re-asked, but only if there is a key to ask with.
            and (cached["result"] != FALLBACK or not api_key)
        ):
            return cached["result"]
    if not api_key:
        raise RuntimeError(
            f"GROQ_API_KEY is needed to judge {row['repo']} (no saved answer)."
        )
    attempts: list[str] = []
    result = dict(FALLBACK)
    attempt = rate_waits = 0
    while attempt < 3:
        try:
            response = requests.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": model,
                    "temperature": 0,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": prompt},
                    ],
                },
                timeout=60,
            )
            # Groq's free tier allows ~8,000 tokens/minute: wait it out, don't
            # count it as a failed attempt.
            if response.status_code == 429 and rate_waits < MAX_RATE_WAITS:
                rate_waits += 1
                time.sleep(float(response.headers.get("retry-after", 30)) + 1)
                continue
            attempt += 1
            if response.status_code == 429 or response.status_code >= 500:
                attempts.append(f"HTTP {response.status_code}")
            else:
                response.raise_for_status()
                raw = response.json()["choices"][0]["message"]["content"]
                attempts.append(raw)
                # Numbers may come from either message the model saw.
                checked = validate(raw, SYSTEM_PROMPT + " " + prompt)
                if checked:
                    result = checked
                    break
        except (requests.RequestException, ValueError, KeyError, IndexError) as exc:
            attempt += 1
            attempts.append(str(exc))
        time.sleep(5)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "model": model,
                "prompt_sha256": digest,
                "prompt": prompt,
                "attempts": attempts,
                "result": result,
            },
            indent=2,
            ensure_ascii=False,
            sort_keys=True,
        ),
        encoding="utf-8",
    )
    return result
