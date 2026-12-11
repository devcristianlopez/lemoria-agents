from modules.m03 import normalize


def test_normalize():
    assert normalize("  Hello   World ") == "hello-world"
