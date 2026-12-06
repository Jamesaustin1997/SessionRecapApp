from types import SimpleNamespace as NS

from recap.transcript import format_transcript, split_text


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
