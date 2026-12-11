from textutil import slugify


def test_lowercases_and_joins():
    assert slugify("Hello World") == "hello-world"


def test_strips_accents():
    assert slugify("Café Ñandú") == "cafe-nandu"


def test_collapses_separators():
    assert slugify("  a -- b  ") == "a-b"
