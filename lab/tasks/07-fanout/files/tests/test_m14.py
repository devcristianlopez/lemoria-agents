from modules.m14 import normalize


def test_normalize():
    assert normalize("  Hello   World ") == "hello-world"
