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
