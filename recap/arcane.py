"""Optional export of the recap + transcript to Arcane Nebula as session notes."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass

import httpx


class ArcaneError(RuntimeError):
    pass


@dataclass(frozen=True)
class Campaign:
    name: str
    id: str
    token: str


def load_campaigns(path: str) -> dict[str, Campaign]:
    """campaigns.json: {"base_url": "https://...", "campaigns": [{"name","id","token"}, ...]}"""
    if not os.path.isfile(path):
        return {}
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    out = {}
    for c in data.get("campaigns", []):
        out[c["name"]] = Campaign(c["name"], c["id"], c["token"])
    return out


def load_base_url(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return json.load(f)["base_url"].rstrip("/")


async def post_session_note(
    client: httpx.AsyncClient,
    base_url: str,
    campaign: Campaign,
    title: str,
    recap: str,
    transcript: str,
    session_date: str,
) -> list[str]:
    """POST to /api/campaigns/{id}/session-notes. Returns the created note titles."""
    resp = await client.post(
        f"{base_url}/api/campaigns/{campaign.id}/session-notes",
        headers={"Authorization": f"Bearer {campaign.token}"},
        json={"title": title, "recap": recap, "transcript": transcript, "sessionDate": session_date},
    )
    if resp.status_code != 201:
        try:
            detail = resp.json().get("error", resp.text)
        except ValueError:
            detail = resp.text
        raise ArcaneError(f"Arcane Nebula returned {resp.status_code}: {str(detail)[:200]}")
    return [e["title"] for e in resp.json().get("entries", [])]
