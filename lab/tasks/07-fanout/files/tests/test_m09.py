from modules.m09 import normalize


def test_normalize():
    assert normalize("  Hello   World ") == "hello-world"
