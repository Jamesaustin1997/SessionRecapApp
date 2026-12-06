"""Turn Discord messages into a plain-text transcript, and split text into blocks."""
from __future__ import annotations

from typing import Iterable, Protocol


class MessageLike(Protocol):
    content: str
    created_at: object

    @property
    def author(self): ...


def speaker_name(message) -> str:
    author = message.author
    return getattr(author, "display_name", None) or getattr(author, "name", "Unknown")


def format_transcript(messages: Iterable) -> str:
    """One line per message: 'Name: text'. Skips empty messages (images/embeds only)."""
    lines = []
    for m in messages:
        text = (m.content or "").strip()
        if not text:
            continue
        lines.append(f"{speaker_name(m)}: {text}")
    return "\n".join(lines)


def split_text(text: str, limit: int) -> list[str]:
    """Split into blocks of at most `limit` chars, preferring paragraph, line, then
    sentence/word boundaries so story text is not cut mid-word."""
    text = text.strip()
    if not text:
        return []
    blocks: list[str] = []
    while len(text) > limit:
        window = text[:limit]
        cut = -1
        for sep in ("\n\n", "\n", ". ", " "):
            idx = window.rfind(sep)
            if idx >= limit // 2:
                cut = idx + len(sep)
                break
        if cut == -1:
            cut = limit
        blocks.append(text[:cut].strip())
        text = text[cut:].strip()
    if text:
        blocks.append(text)
    return blocks
