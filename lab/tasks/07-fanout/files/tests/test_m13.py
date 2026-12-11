from modules.m13 import normalize


def test_normalize():
    assert normalize("  Hello   World ") == "hello-world"
