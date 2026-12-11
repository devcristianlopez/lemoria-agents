from modules.m19 import normalize


def test_normalize():
    assert normalize("  Hello   World ") == "hello-world"
