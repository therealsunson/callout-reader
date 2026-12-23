import pytest

from callout_reader.rule import agreed, label_of


@pytest.mark.parametrize(
    "text, label",
    [
        ("7", "7"),
        (" 12 ", "12"),
        ("(3)", "3"),
        ("4.", "4"),
        ("12a", "12A"),
        ("007", "7"),
        ("0", "0"),
        ("128", "128"),
    ],
)
def test_text_that_is_an_item_number(text, label):
    assert label_of(text) == label


@pytest.mark.parametrize("text", ["", "1234", "A", "3/8", "1-2", "M10", "24 V", "1 2", "7 8", "²"])
def test_text_that_is_not(text):
    assert label_of(text) is None


def test_both_reads_agree():
    assert agreed(("4", 0.99), ("444", 0.97)) == ("4", 0.99)


def test_three_copies_settle_a_digit_that_is_unclear_alone():
    # A lone 7 is often read as a 1. Three of them are not.
    assert agreed(("1", 0.85), ("777", 1.0)) == ("7", 1.0)


def test_two_sure_reads_that_disagree_are_no_number():
    assert agreed(("1", 0.98), ("777", 0.99)) is None


def test_a_sure_read_alone_needs_copies_that_say_nothing_else():
    assert agreed(("11", 1.0), ("11", 0.97)) == ("11", 1.0)
    assert agreed(("1", 0.99), ("1", 0.64)) == ("1", 0.99)
    assert agreed(("5", 0.99), ("666", 0.7)) is None


def test_unsure_reads_are_no_number():
    assert agreed(("4", 0.9), ("444", 0.9)) is None
    assert agreed(("", 0.0), ("", 0.0)) is None


def test_copies_of_a_number_with_two_digits():
    assert agreed(("28", 0.99), ("282828", 1.0)) == ("28", 1.0)
