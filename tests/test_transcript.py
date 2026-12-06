from types import SimpleNamespace as NS

from recap.transcript import format_transcript, split_text, split_words


def msg(name, text):
    return NS(author=NS(display_name=name, name=name), content=text, created_at=None)


def test_format_skips_empty_and_prefixes_speaker():
    out = format_transcript([msg("Gimli", "I swing my axe"), msg("GM", ""), msg("GM", " The orc falls. ")])
    assert out == "Gimli: I swing my axe\nGM: The orc falls."


def test_split_respects_limit_and_loses_nothing():
    text = "\n\n".join(f"Paragraph {i}. " + "word " * 40 for i in range(30))
    blocks = split_text(text, 500)
    assert all(len(b) <= 500 for b in blocks)
    assert " ".join(" ".join(blocks).split()) == " ".join(text.split())


def test_split_hard_cuts_when_no_boundary():
    assert [len(b) for b in split_text("x" * 1200, 500)] == [500, 500, 200]


def test_split_empty():
    assert split_text("  ", 100) == []


def test_split_words_limit_and_order():
    paras = [" ".join(f"p{i}w{j}" for j in range(300)) for i in range(15)]  # 4500 words
    parts = split_words("\n\n".join(paras), 2000)
    assert len(parts) == 3
    assert all(len(p.split()) <= 2000 for p in parts)
    assert " ".join(" ".join(parts).split()) == " ".join(" ".join(paras).split())


def test_split_words_cuts_giant_paragraph():
    parts = split_words(" ".join(["w"] * 4500), 2000)
    assert [len(p.split()) for p in parts] == [2000, 2000, 500]


def test_split_words_short_is_one_part():
    assert split_words("Hello there.\n\nGeneral Kenobi.", 2000) == ["Hello there.\n\nGeneral Kenobi."]
