"""Tests for @name@."""

from @name@.main import greeting, main


def test_greeting_has_the_name() -> None:
    assert greeting("you") == "Hello from you"


def test_the_program_prints_the_greeting(capsys) -> None:
    main()
    assert capsys.readouterr().out == "Hello from @name@\n"
