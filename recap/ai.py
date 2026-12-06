"""Gemini (free tier) client that writes the storybook recap + TLDR."""
from __future__ import annotations

import asyncio

import httpx

from .transcript import split_text

API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

# Transcripts larger than this are summarised in pieces first (Gemini Flash handles ~1M tokens,
# this keeps us well inside limits and request-size caps).
MAX_SINGLE_PASS_CHARS = 300_000
CHUNK_CHARS = 200_000

SYSTEM_PROMPT = """You are a storyteller who turns tabletop RPG session transcripts into storybook recaps.
The transcript is a Discord chat log. Each line is "Speaker: message". Speakers may be players
(talking in character or describing their actions) or the Game Master (narrating the world).

Write the recap as a warm, vivid storybook told in the past tense, as if a narrator is retelling the
adventure to listeners around a fire. Follow these rules:
- Tell events in the order they happened; use the speakers' names for characters/players.
- Keep it faithful: do not invent major events, characters or outcomes that are not in the log.
- Skip out-of-game chatter (scheduling, rules lookups, dice mechanics) unless it shaped the story.
- Use short chapter headings in bold if the session has clear scenes.
- Keep the players' own language, including swearing, when you quote or paraphrase what they said; do not censor or soften it.
- End with a section headed exactly "**TLDR**" containing 3-6 short bullet points giving a
  high-level overview of what happened in the whole session."""

NOTES_PROMPT = """Below is one part of a long tabletop RPG session transcript ("Speaker: message").
Write detailed, chronological notes of everything important that happened (who did what, where,
what was discovered, decisions, fights, outcomes). Plain bullet points, no storytelling yet."""

FINAL_FROM_NOTES = "The following are chronological notes covering the full session. Write the storybook recap and TLDR from them:\n\n"


class GeminiError(RuntimeError):
    pass


class GeminiClient:
    def __init__(self, api_key: str, model: str = "gemini-3.5-flash-lite", client: httpx.AsyncClient | None = None):
        self.api_key = api_key
        self.model = model
        self._client = client or httpx.AsyncClient(timeout=180)

    async def _generate(self, system: str, user: str, retries: int = 4) -> str:
        body = {
            "system_instruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
        }
        headers = {"x-goog-api-key": self.api_key}
        url = API_URL.format(model=self.model)
        for attempt in range(retries):
            resp = await self._client.post(url, json=body, headers=headers)
            if resp.status_code in (429, 500, 503) and attempt < retries - 1:
                await asyncio.sleep(2 ** (attempt + 2))  # 4s, 8s, 16s
                continue
            if resp.status_code != 200:
                raise GeminiError(f"Gemini returned {resp.status_code}: {resp.text[:300]}")
            data = resp.json()
            try:
                parts = data["candidates"][0]["content"]["parts"]
                return "".join(p.get("text", "") for p in parts).strip()
            except (KeyError, IndexError):
                raise GeminiError(f"Unexpected Gemini response: {str(data)[:300]}")
        raise GeminiError("Gemini kept rate-limiting; try again in a minute.")

    async def recap(self, transcript: str) -> str:
        if not transcript.strip():
            raise GeminiError("The transcript is empty.")
        if len(transcript) <= MAX_SINGLE_PASS_CHARS:
            return await self._generate(SYSTEM_PROMPT, transcript)
        notes = []
        for part in split_text(transcript, CHUNK_CHARS):
            notes.append(await self._generate(NOTES_PROMPT, part))
        return await self._generate(SYSTEM_PROMPT, FINAL_FROM_NOTES + "\n\n".join(notes))
