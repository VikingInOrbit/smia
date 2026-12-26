"""Tests for the shared code."""

from common.example import double


def test_double() -> None:
    assert double(2) == 4
