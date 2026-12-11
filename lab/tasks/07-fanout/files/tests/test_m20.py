from modules.m20 import normalize


def test_normalize():
    assert normalize("  Hello   World ") == "hello-world"
