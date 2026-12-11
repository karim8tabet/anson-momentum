"""Run the Show HN momentum assessment."""

import argparse
import json
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

from src.config import DATA_DIR, EARLY_DAYS, MIN_HN_POINTS_SCREEN
from src.fetch_github import fetch_repo, make_session
from src.fetch_hn import (
    dedupe,
    load_or_fetch,
    merge_by_canonical,
    repo_for_post,
    screen,
)
from src.judge import judge
from src.rank import (
    code_label,
    evidence_cap,
    final_confidence,
    needs_review,
    order,
    quadrant,
    score_rows,
    write_outputs,
)
from src.signals import compute


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Assess momentum among Show HN repositories."
    )
    parser.add_argument("--refresh-hn", action="store_true")
    parser.add_argument("--skip-llm", action="store_true")
    args = parser.parse_args()
    load_dotenv()
    token = os.getenv("GITHUB_TOKEN")
    api_key = os.getenv("GROQ_API_KEY")
    if not token or not api_key:
        print(
            "Note: no GITHUB_TOKEN or GROQ_API_KEY set. Saved data in data/ will be used,"
            " and the run stops if anything new has to be fetched.",
            file=sys.stderr,
        )
    DATA_DIR.mkdir(exist_ok=True)
    meta_path = DATA_DIR / "pull_meta.json"
    if meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    else:
        meta = {"as_of": int(time.time())}
        meta_path.write_text(
            json.dumps(meta, indent=2, ensure_ascii=False, sort_keys=True),
            encoding="utf-8",
        )
    print("Deleting data/ resets the pull.")
    print("Fetching HN posts")
    posts = load_or_fetch(args.refresh_hn)["posts"]
    audit = []
    matched = []
    rejected = 0
    for post in posts:
        repo, source = repo_for_post(post)
        audit.append(
            {
                "objectID": post["objectID"],
                "title": post.get("title"),
                "url": post.get("url"),
                "repo": repo,
                "source": source,
            }
        )
        if source == "text_rejected":
            rejected += 1
        if repo:
            matched.append({**post, "repo": repo})
    all_records = dedupe(matched)
    records = screen(all_records, MIN_HN_POINTS_SCREEN)
    print(
        f"{len(all_records)} unique repos; {len(records)} kept with >= {MIN_HN_POINTS_SCREEN} HN points"
    )
    session = make_session(token)
    fetched = []
    for i, record in enumerate(records, 1):
        print(f"Fetching GitHub {i}/{len(records)} {record['repo']}")
        gh = fetch_repo(
            session, record["repo"], str(record["primary"]["objectID"]), record["t0"]
        )
        fetched.append({**record, **gh})
    records = merge_by_canonical(fetched)
    latest = max((r["t0"] for r in records), default=0)
    horizon = (meta["as_of"] - latest) // 86400
    if horizon <= EARLY_DAYS:
        print(
            f"Horizon is {horizon} days; it must exceed {EARLY_DAYS} days.",
            file=sys.stderr,
        )
        return 2
    print("Computing signals and scores")
    rows = [compute(r, r, horizon) for r in records]
    score_rows(rows)
    for row in rows:
        row["quadrant"] = quadrant(row)
        row["code_label"] = code_label(row["quadrant"])
    print("Judging repositories")
    for row, record in zip(rows, records):
        if row["status"] == "unavailable":
            judged = {
                "description": "",
                "verdict": "unavailable",
                "rationale": "GitHub returned 404 at pull time (deleted, private, or renamed without redirect).",
                "confidence": "low",
            }
        elif args.skip_llm:
            judged = {
                "description": "",
                "verdict": "skipped",
                "rationale": "LLM skipped (--skip-llm).",
                "confidence": "low",
            }
        else:
            item = record.get("hn_item") or {}
            judged = judge(
                row,
                record.get("readme", ""),
                item.get("children", []),
                api_key or "",
                os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
            )
        row.update(
            {
                "description": judged["description"],
                "llm_verdict": judged["verdict"],
                "rationale": judged["rationale"],
                "confidence": final_confidence(judged["confidence"], evidence_cap(row)),
            }
        )
        row["needs_review"] = needs_review(row["code_label"], row["llm_verdict"])
    rows = order(rows)
    output_meta = {
        **meta,
        "horizon_days": horizon,
        "posts_in_window": len(posts),
        "github_linked_posts": len(matched),
        "text_rejected": rejected,
        "unique_repos": len(all_records),
        "screened_out": len(all_records) - len(records),
        "assessed": len(rows),
        "unavailable": sum(r["status"] == "unavailable" for r in rows),
    }
    write_outputs(
        rows, output_meta, Path("ranked_assessment.md"), Path("ranked_assessment.csv")
    )
    (DATA_DIR / "window_summary.json").write_text(
        json.dumps(
            {**output_meta, "posts": audit},
            indent=2,
            ensure_ascii=False,
            sort_keys=True,
        ),
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
