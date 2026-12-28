"""
Unit tests for string sanitization, deduplication, slug building, and UTC timestamps.

Covers edge cases for special-character handling, proper-noun preservation,
URL slug normalization, and timezone-aware timestamp formatting.

"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from longman_to_anki.utils import (
    build_ldoce_slug,
    capitalize_first_character,
    get_complete_datetime,
    get_random_values,
    list_mark_duplicates,
    remove_excessive_spaces,
    remove_special_characters,
    replace_special_characters,
    unique_words_in_string,
)


def test_unique_words_in_string() -> None:
    """
    Verify duplicate tokens are removed while preserving original token order.

    """

    assert unique_words_in_string("hello world hello again world") == "hello world again"
    assert unique_words_in_string("") == ""


def test_list_mark_duplicates() -> None:
    """
    Verify subsequent duplicate occurrences are marked ``True``.

    """

    items = ["a", "b", "a", "c", "b"]
    assert list_mark_duplicates(items) == [False, False, True, False, True]


def test_remove_special_characters() -> None:
    """
    Verify punctuation is stripped while letters, digits, and spaces remain.

    """

    assert remove_special_characters("Hello, World! 123") == "Hello World 123"


def test_replace_special_characters() -> None:
    """
    Verify non-alphanumeric characters are replaced with the specified token.

    """

    assert replace_special_characters("apple-pie_test 123", "_") == "apple_pie_test 123"


def test_remove_excessive_spaces() -> None:
    """
    Verify consecutive whitespace runs collapse to single spaces.

    """

    assert remove_excessive_spaces("   this   is   a   test   ") == "this is a test"


@pytest.mark.parametrize(
    ("raw_text", "expected"),
    [
        ("he had a strong Irish accent.", "He had a strong Irish accent."),
        ("  i blew money in Hawaii  ", "I blew money in Hawaii"),
        ("", ""),
    ],
    ids=["preserves-proper-noun", "uppercases-leading-pronoun", "empty-string"],
)
def test_capitalize_first_character(raw_text: str, expected: str) -> None:
    """
    Verify leading capitalization preserves interior uppercase proper nouns.

    Args:
        raw_text: Raw scraped text fragment.
        expected: Expected normalized and leading-capitalized result.

    """

    assert capitalize_first_character(raw_text) == expected


@pytest.mark.parametrize(
    ("word", "expected_slug"),
    [
        ("Take Off", "take-off"),
        ("  behind   closed-doors! ", "behind-closed-doors"),
        ("SET", "set"),
    ],
    ids=["mixed-case-phrasal", "punctuation-and-spaces", "all-caps"],
)
def test_build_ldoce_slug(word: str, expected_slug: str) -> None:
    """
    Verify words and expressions normalize to lowercase hyphenated LDOCE slugs.

    Args:
        word: Raw user headword or phrase.
        expected_slug: Expected URL slug component.

    """

    assert build_ldoce_slug(word) == expected_slug


def test_get_complete_datetime_formats_utc_ordinal() -> None:
    """
    Verify ``get_complete_datetime`` produces ordinal day suffixes in UTC.

    """

    sample_dt = datetime(2026, 12, 21, 14, 5, tzinfo=UTC)
    assert get_complete_datetime(sample_dt) == "December 21st, 2026, 14:05 UTC"


def test_get_random_values() -> None:
    """
    Verify ``get_random_values`` returns the requested count of distinct items.

    """

    items = ["item1", "item2", "item3", "item4"]
    selected = get_random_values(items, 2)
    assert len(selected) == 2
    assert len(set(selected)) == 2
    for item in selected:
        assert item in items
