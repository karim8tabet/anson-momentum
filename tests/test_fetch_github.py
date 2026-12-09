from unittest.mock import patch

import pytest

from src.fetch_github import get_paged


class Response:
    def __init__(self, status=200, body=None, headers=None):
        self.status_code, self._body, self.headers = status, body, headers or {}
        self.text = "raw"

    def json(self):
        return self._body


class Session:
    def __init__(self, responses):
        self.responses, self.calls = list(responses), 0

    def get(self, *args, **kwargs):
        self.calls += 1
        result = self.responses.pop(0)
        if isinstance(result, Exception):
            raise result
        return result


def test_paging_cache_statuses_and_retries(tmp_path):
    sess = Session(
        [
            Response(body=[1], headers={"Link": '<https://x/p2>; rel="next"'}),
            Response(body=[2]),
        ]
    )
    got = get_paged(
        sess, "https://x", {}, "application/json", tmp_path / "pages.json", 3
    )
    assert got["body"] == [1, 2] and sess.calls == 2
    assert (
        get_paged(
            Session([]), "https://x", {}, "application/json", tmp_path / "pages.json", 3
        )
        == got
    )
    capped = get_paged(
        Session([Response(body=[1], headers={"Link": '<https://x/p2>; rel="next"'})]),
        "https://x",
        {},
        "application/json",
        tmp_path / "cap.json",
        1,
    )
    assert capped["truncated"] is True
    with patch("src.fetch_github.time.sleep"):
        retry = get_paged(
            Session([Response(500), Response(body=[3])]),
            "https://x",
            {},
            "application/json",
            tmp_path / "retry.json",
            1,
        )
    assert retry["body"] == [3]


def test_special_statuses(tmp_path):
    assert (
        get_paged(
            Session([Response(409)]), "u", {}, "application/json", tmp_path / "a", 1
        )["body"]
        == []
    )
    assert (
        get_paged(
            Session([Response(404)]), "u", {}, "application/json", tmp_path / "b", 1
        )["body"]
        is None
    )
    with pytest.raises(RuntimeError, match="u -> 418"):
        get_paged(
            Session([Response(418)]), "u", {}, "application/json", tmp_path / "c", 1
        )
