from modules.m18 import normalize


def test_normalize():
    assert normalize("  Hello   World ") == "hello-world"
