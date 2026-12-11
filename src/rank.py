"""Score, rank, and write assessment results."""

import csv
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from src.config import MIN_HN_POINTS_HIGH_ATTENTION, MIN_OUTSIDE_PEOPLE_HIGH_SUBSTANCE

ATTENTION = ["hn_points", "hn_comments", "stars_early"]
# outside_contributors = distinct people (not PR count), so one prolific person cannot dominate.
ADOPTION = ["outside_people", "outside_contributors", "forks_new"]
MAINTENANCE = ["active_days", "releases_new"]
CSV_COLUMNS = [
    "rank",
    "repo",
    "hn_url",
    "hn_title",
    "cohort",
    "description",
    "quadrant",
    "judgment",
    "llm_verdict",
    "confidence",
    "needs_review",
    "attention",
    "adoption",
    "maintenance",
    "substance",
    "misleading",
    "hn_points",
    "hn_comments",
    "stars_before",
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
    "repo_age_days",
    "stars_total",
    "created_at",
    "topics",
    "truncated",
    "other_posts",
    "rationale",
]


def percentile(values: list[float]) -> list[float]:
    n = len(values)
    return (
        [
            100 * (sum(x < v for x in values) + 0.5 * sum(x == v for x in values)) / n
            for v in values
        ]
        if n
        else []
    )


def score_rows(rows: list[dict[str, Any]]) -> None:
    available = [r for r in rows if r.get("status") != "unavailable"]
    for group, metrics in (
        ("attention", ATTENTION),
        ("adoption", ADOPTION),
        ("maintenance", MAINTENANCE),
    ):
        if not available:
            continue
        for metric in metrics:
            vals = percentile([r.get(metric) or 0 for r in available])
            for row, val in zip(available, vals):
                row.setdefault("_pct", {}).setdefault(metric, val)
        for row in available:
            row[group] = round(sum(row["_pct"][m] for m in metrics) / len(metrics), 1)
    for row in available:
        row["substance"] = round((2 * row["adoption"] + row["maintenance"]) / 3, 1)
        row["misleading"] = round(row["attention"] - row["adoption"], 1)


def quadrant(row: dict[str, Any]) -> str:
    if row.get("status") == "unavailable":
        return "Deleted or private"
    high_att = (
        row.get("attention", 0) >= 50
        and row.get("hn_points", 0) >= MIN_HN_POINTS_HIGH_ATTENTION
    )
    high_sub = (
        row.get("substance", 0) >= 50
        and row.get("outside_people", 0) >= MIN_OUTSIDE_PEOPLE_HIGH_SUBSTANCE
    )
    return (
        "Big launch, used by outsiders"
        if high_att and high_sub
        else "Big launch, little outside use"
        if high_att
        else "Small launch, used by outsiders"
        if high_sub
        else "Small launch, no outside use"
    )


def code_label(value: str) -> str:
    return {
        "Big launch, used by outsiders": "genuine",
        "Small launch, used by outsiders": "genuine",
        "Big launch, little outside use": "inflated",
        "Small launch, no outside use": "no momentum",
        "Deleted or private": "unavailable",
    }[value]


def evidence_cap(row: dict[str, Any]) -> str:
    if row.get("status") == "unavailable":
        return "low"
    count = row.get("stars_early", 0) + row.get("stars_late", 0)
    return (
        "low"
        if count < 25 and row.get("outside_people", 0) == 0
        else "medium"
        if count < 100
        else "high"
    )


def final_confidence(llm_conf: str, cap: str) -> str:
    order = {"low": 0, "medium": 1, "high": 2}
    return min((llm_conf, cap), key=lambda x: order[x])


def needs_review(label: str, verdict: str) -> bool:
    if verdict in {"skipped", "unavailable"}:
        return False
    return (
        label in {"genuine", "inflated"}
        and verdict != label
        or label == "no momentum"
        and verdict == "genuine"
    )


def order(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result = sorted(
        (r for r in rows if r.get("status") != "unavailable"),
        key=lambda r: (-r.get("substance", 0), -r.get("attention", 0), r["repo"]),
    ) + sorted(
        (r for r in rows if r.get("status") == "unavailable"), key=lambda r: r["repo"]
    )
    for i, row in enumerate(result, 1):
        row["rank"] = i
    return result


def write_outputs(
    rows: list[dict[str, Any]], meta: dict[str, Any], md_path: Path, csv_path: Path
) -> None:
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({**row, "topics": ";".join(row.get("topics", []))})
    start = datetime.fromtimestamp(1795392000, UTC).strftime("%Y-%m-%d")
    end = datetime.fromtimestamp(1795996800, UTC).strftime("%Y-%m-%d")
    asof = datetime.fromtimestamp(meta.get("as_of", 0), UTC).isoformat()
    lines = [
        f"# Momentum assessment: {start} to {end} UTC",
        "",
        f"Data pull: {asof}; horizon: {meta.get('horizon_days', 0)} days",
        "",
        f"Posts: {meta.get('posts_in_window', 0)}; GitHub-linked: {meta.get('github_linked_posts', 0)}; text rejected: {meta.get('text_rejected', 0)}; unique repos: {meta.get('unique_repos', len(rows))}; screened out (< 2 HN points): {meta.get('screened_out', 0)}; assessed: {meta.get('assessed', len(rows))}; unavailable: {meta.get('unavailable', 0)}",
        "",
        "## Most misleading candidates (launches with >= 50 HN points)",
        "",
    ]
    for row in sorted(
        # Only launches that were actually loud (same HN floor as "high attention").
        (
            r
            for r in rows
            if r.get("status") != "unavailable"
            and r.get("hn_points", 0) >= MIN_HN_POINTS_HIGH_ATTENTION
        ),
        key=lambda r: (-r.get("misleading", 0), r["repo"]),
    )[:5]:
        lines.append(
            f"- {row['repo']}: attention {row.get('attention')}, adoption {row.get('adoption')}, points {row.get('hn_points')}, outside people {row.get('outside_people')}, star decay {row.get('star_decay')}"
        )
    lines += [
        "",
        "| Rank | Repo | HN | Cohort | Judgment | Category | AI second opinion | Confidence | Review | Attention | Substance | Pts | ★ first 2d | ★ decay | Outside people | Outside contributors |",
        "|---:|---|---|---|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        lines.append(
            f"| {r.get('rank')} | [{r['repo']}](https://github.com/{r['repo']}) | [HN]({r.get('hn_url', '')}) | {r.get('cohort', '')} | {r.get('judgment', '')} | {r.get('quadrant', '')} | {r.get('llm_verdict', '')} | {r.get('confidence', '')} | {'⚑' if r.get('needs_review') else ''} | {r.get('attention', '')} | {r.get('substance', '')} | {r.get('hn_points', '')} | {r.get('stars_early', '')} | {r.get('star_decay', '')} | {r.get('outside_people', '')} | {r.get('outside_contributors', '')} |"
        )
    for r in rows:
        lines += [
            "",
            f"### {r.get('rank')}. {r['repo']}",
            "",
            f"{r.get('description', '')}",
            "",
            f"Judgment: {r.get('judgment', '')} ({r.get('quadrant', '')}). Confidence: {r.get('confidence', '')}.",
            "",
            f"AI second opinion: {r.get('llm_verdict', '')}",
            "",
            str(r.get("rationale", "")),
        ]
        lines.append(
            "; ".join(
                f"{key}={';'.join(value) if isinstance(value, list) else value}"
                for key, value in r.items()
                if key in CSV_COLUMNS and key not in {"description", "rationale"}
            )
        )
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
