import httpx
import pytest

from recap import ai
from recap.ai import GeminiClient, GeminiError


def make(handler):
    return GeminiClient("k", client=httpx.AsyncClient(transport=httpx.MockTransport(handler)))


def ok(text):
    return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": text}]}}]})


async def test_single_pass_sends_prompt_and_key():
    seen = []

    def handler(req):
        seen.append(req)
        return ok("Once upon a time\n**TLDR**\n- stuff")

    out = await make(handler).recap("Gimli: hi")
    assert "TLDR" in out
    assert len(seen) == 1
    assert seen[0].headers["x-goog-api-key"] == "k"
    assert b"Gimli: hi" in seen[0].content


async def test_long_transcript_uses_notes_then_final(monkeypatch):
    monkeypatch.setattr(ai, "MAX_SINGLE_PASS_CHARS", 100)
    monkeypatch.setattr(ai, "CHUNK_CHARS", 60)
    calls = []

    def handler(req):
        calls.append(req)
        return ok("notes")

    await make(handler).recap("\n".join(f"A: line number {i}" for i in range(20)))
    assert len(calls) > 2  # several note calls + final


async def test_retries_on_429(monkeypatch):
    async def nosleep(_):
        pass

    monkeypatch.setattr(ai.asyncio, "sleep", nosleep)
    n = {"c": 0}

    def handler(req):
        n["c"] += 1
        return httpx.Response(429) if n["c"] < 3 else ok("done")

    assert await make(handler).recap("A: x") == "done"


async def test_error_status_raises():
    with pytest.raises(GeminiError):
        await make(lambda r: httpx.Response(400, text="bad")).recap("A: x")


async def test_empty_transcript_raises():
    with pytest.raises(GeminiError):
        await make(lambda r: ok("x")).recap("  ")


def test_system_prompt_loaded_with_guardrails():
    p = ai.SYSTEM_PROMPT
    assert "Source accuracy is the highest priority" in p
    assert "Track plans versus completed events" in p
    assert "TL;DR" in p
    assert "swearing" in p
