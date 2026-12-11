from modules.m17 import normalize


def test_normalize():
    assert normalize("  Hello   World ") == "hello-world"
