from src.rank import (
    final_confidence,
    needs_review,
    order,
    percentile,
    quadrant,
    score_rows,
    write_outputs,
)


def test_scoring_and_rules():
    assert percentile([1, 1, 2]) == [100 / 3, 100 / 3, 250 / 3]
    rows = [
        {
            "status": "ok",
            "repo": "a",
            "hn_points": 50,
            "hn_comments": 1,
            "stars_early": 5,
            "outside_people": 1,
            "outside_contributors": 1,
            "forks_new": 1,
            "active_days": 1,
            "releases_new": 0,
            "stars_late": 5,
        },
        {"status": "unavailable", "repo": "z"},
    ]
    score_rows(rows)
    assert rows[0]["substance"] == round(
        (2 * rows[0]["adoption"] + rows[0]["maintenance"]) / 3, 1
    )
    assert quadrant({"status": "unavailable"}) == "Deleted or private"
    loud = {"attention": 90, "hn_points": 60, "substance": 80}
    assert quadrant({**loud, "outside_people": 2}) == "Big launch, little outside use"
    assert quadrant({**loud, "outside_people": 3}) == "Big launch, used by outsiders"
    assert final_confidence("high", "medium") == "medium"
    assert needs_review("genuine", "inflated") and not needs_review(
        "genuine", "skipped"
    )
    assert order(rows)[-1]["repo"] == "z"


def test_write_outputs(tmp_path):
    rows = [
        {
            "rank": 1,
            "repo": "a/b",
            "hn_url": "https://hn/x",
            "hn_title": "A",
            "status": "ok",
            "topics": [],
            "description": "d",
            "quadrant": "Small launch, no outside use",
            "judgment": "no momentum",
            "llm_verdict": "unclear",
            "confidence": "low",
            "rationale": "r",
        },
        {
            "rank": 2,
            "repo": "z/b",
            "status": "unavailable",
            "topics": [],
            "quadrant": "Deleted or private",
            "judgment": "unavailable",
            "llm_verdict": "unavailable",
            "confidence": "low",
        },
    ]
    write_outputs(
        rows,
        {
            "posts_in_window": 2,
            "github_linked_posts": 2,
            "text_rejected": 0,
            "unique_repos": 2,
            "unavailable": 1,
            "as_of": 0,
            "horizon_days": 3,
        },
        tmp_path / "o.md",
        tmp_path / "o.csv",
    )
    assert len((tmp_path / "o.csv").read_text(encoding="utf-8").splitlines()) == 3
    md = (tmp_path / "o.md").read_text(encoding="utf-8")
    assert "a/b" in md and "z/b" in md
    assert "| Judgment |" in md and "Judgment: no momentum" in md


def test_small_launch_without_use_is_no_momentum():
    from src.rank import code_label

    assert code_label("Small launch, no outside use") == "no momentum"
    assert needs_review("no momentum", "genuine")
    assert not needs_review("no momentum", "inflated")
