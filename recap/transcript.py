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


def split_words(text: str, max_words: int) -> list[str]:
    """Split into parts of at most `max_words` words, breaking on paragraph boundaries
    (a single paragraph longer than the limit is cut at the word limit)."""
    parts: list[str] = []
    cur: list[str] = []
    count = 0

    def flush():
        nonlocal cur, count
        if cur:
            parts.append("\n\n".join(cur))
        cur, count = [], 0

    for para in (p.strip() for p in text.split("\n\n")):
        if not para:
            continue
        words = para.split()
        while len(words) > max_words:
            flush()
            parts.append(" ".join(words[:max_words]))
            words = words[max_words:]
            para = " ".join(words)
        if count + len(words) > max_words:
            flush()
        cur.append(para)
        count += len(words)
    flush()
    return parts
