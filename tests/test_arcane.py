import json

import httpx
import pytest

from recap.arcane import ArcaneError, Campaign, load_base_url, load_campaigns, post_session_note

C = Campaign("Lost Mines", "cid-1", "an_secret")


def client(handler):
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


async def test_posts_expected_request():
    seen = {}

    def handler(req):
        seen["url"] = str(req.url)
        seen["auth"] = req.headers["authorization"]
        seen["body"] = json.loads(req.content)
        return httpx.Response(201, json={"entries": [{"id": "a", "title": "T1"}, {"id": "b", "title": "T2"}]})

    titles = await post_session_note(client(handler), "https://an.example", C, "Session 3", "story", "A: hi", "2026-12-06")
    assert titles == ["T1", "T2"]
    assert seen["url"] == "https://an.example/api/campaigns/cid-1/session-notes"
    assert seen["auth"] == "Bearer an_secret"
    assert seen["body"] == {"title": "Session 3", "recap": "story", "transcript": "A: hi", "sessionDate": "2026-12-06"}


async def test_error_status_raises_with_message():
    with pytest.raises(ArcaneError, match="401"):
        await post_session_note(client(lambda r: httpx.Response(401, json={"error": "bad token"})), "https://x", C, "t", "r", "x", "2026-01-01")


def test_load_campaigns(tmp_path):
    p = tmp_path / "c.json"
    p.write_text(json.dumps({"base_url": "https://x/", "campaigns": [{"name": "A", "id": "1", "token": "t"}]}))
    assert load_campaigns(str(p)) == {"A": Campaign("A", "1", "t")}
    assert load_base_url(str(p)) == "https://x"
    assert load_campaigns(str(tmp_path / "missing.json")) == {}
