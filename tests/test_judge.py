import json

from src.judge import build_prompt, validate


def test_validate_rules():
    prompt = "count 12 1.5"

    def raw(**changes):
        obj = {
            "description": "Tool for 12",
            "verdict": "GENUINE",
            "rationale": "It has 12 users and 1.5 stars.",
            "confidence": "HIGH",
        }
        obj.update(changes)
        return json.dumps(obj)

    assert validate(raw(), prompt)["verdict"] == "genuine"
    for text in (
        raw(verdict="bad"),
        json.dumps({"description": "x", "verdict": "genuine", "rationale": "x"}),
        raw(extra="x"),
        "not json",
        raw(rationale="42 users"),
    ):
        assert validate(text, prompt) is None


def test_prompt_excludes_scores():
    text = build_prompt({"horizon_days": 4, "repo": "a/b"}, "readme", [])
    assert all(
        word not in text.lower()
        for word in ("attention", "substance", "quadrant", "misleading")
    )


def test_validate_allows_numbers_from_system_prompt():
    from src.judge import SYSTEM_PROMPT

    text = json.dumps(
        {
            "description": "x",
            "verdict": "inflated",
            "rationale": "Decay is below 0.2.",
            "confidence": "low",
        }
    )
    assert validate(text, "no numbers here") is None
    assert validate(text, SYSTEM_PROMPT + " no numbers here") is not None


def test_judge_uses_cache_without_key_and_needs_key_otherwise(tmp_path, monkeypatch):
    import hashlib

    import pytest

    from src import judge as j

    monkeypatch.setattr(j, "LLM_DIR", tmp_path)
    row = {"repo": "a/b", "horizon_days": 9}
    prompt = j.build_prompt(row, "", [])
    cached = {
        "description": "d",
        "verdict": "inflated",
        "rationale": "r",
        "confidence": "low",
    }
    (tmp_path / "a__b.json").write_text(
        json.dumps(
            {
                "model": "m",
                "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
                "result": cached,
            }
        ),
        encoding="utf-8",
    )
    assert j.judge(row, "", [], "", "m") == cached
    with pytest.raises(RuntimeError, match="GROQ_API_KEY"):
        j.judge({"repo": "c/d", "horizon_days": 9}, "", [], "", "m")
