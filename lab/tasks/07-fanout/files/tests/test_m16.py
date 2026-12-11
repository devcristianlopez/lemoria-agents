from modules.m16 import normalize


def test_normalize():
    assert normalize("  Hello   World ") == "hello-world"
