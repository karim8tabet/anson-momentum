from src.fetch_hn import (
    dedupe,
    extract_github_repos,
    merge_by_canonical,
    repo_for_post,
    screen,
)


def test_extract_github_repos_normalizes_and_filters() -> None:
    text = "https://github.com/A/B.git/tree/main/x, www.github.com/c/d#readme?x=1 https:&#x2F;&#x2F;github.com&#x2F;a&#x2F;b)."
    assert extract_github_repos(text) == ["a/b", "c/d"]
    assert (
        extract_github_repos(
            "https://gist.github.com/a/b https://x.github.io/a https://raw.githubusercontent.com/a/b/x https://github.com/orgs/x https://github.com/sponsors/x https://github.com/profile"
        )
        == []
    )


def test_repo_for_post_url_precedence_and_text_guards() -> None:
    base = {
        "author": "x",
        "title": "Show HN: My-Tool",
        "url": "https://github.com/u/url",
        "story_text": "github.com/x/mytool",
    }
    assert repo_for_post(base) == ("u/url", "url")
    base["url"] = ""
    assert repo_for_post(base) == ("x/mytool", "text")
    base["author"] = "other"
    assert repo_for_post(base) == ("x/mytool", "text")
    base["title"] = "unrelated"
    assert repo_for_post(base) == (None, "text_rejected")


def test_dedupe_and_canonical_merge() -> None:
    posts = [
        {
            "repo": "x/a",
            "created_at_i": 2,
            "objectID": "2",
            "points": 9,
            "num_comments": 1,
        },
        {
            "repo": "x/a",
            "created_at_i": 1,
            "objectID": "1",
            "points": 2,
            "num_comments": 5,
        },
    ]
    rows = dedupe(posts)
    assert rows[0]["primary"]["objectID"] == "1"
    assert rows[0]["hn_points"] == 9 and rows[0]["hn_comments"] == 5
    rows[0]["canonical"] = "x/renamed"
    other = {
        "repo": "y/a",
        "canonical": "x/renamed",
        "t0": 3,
        "primary": {"objectID": "3"},
        "other_posts": [],
        "hn_points": 10,
        "hn_comments": 2,
    }
    merged = merge_by_canonical(
        [rows[0], other, {"repo": "z/a", "status": "unavailable"}]
    )
    assert len(merged) == 2 and merged[0]["repo"] == "x/a"
    assert merged[0]["hn_points"] == 10 and len(merged[0]["other_posts"]) == 2


def test_screen_keeps_posts_with_enough_points() -> None:
    rows = [{"repo": "a/a", "hn_points": 1}, {"repo": "b/b", "hn_points": 2}]
    assert [r["repo"] for r in screen(rows, 2)] == ["b/b"]
