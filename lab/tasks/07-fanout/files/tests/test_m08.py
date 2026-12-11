from modules.m08 import normalize


def test_normalize():
    assert normalize("  Hello   World ") == "hello-world"
