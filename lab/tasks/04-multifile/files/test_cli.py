from cli import main


def test_greets(capsys):
    main(["Ada"])
    assert capsys.readouterr().out == "Hello, Ada!\n"
