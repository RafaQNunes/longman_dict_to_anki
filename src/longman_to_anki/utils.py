"""
String normalization, deduplication, slug formatting, and UTC timestamp helpers.

Provides deterministic text processing utilities shared across the LDOCE HTML
parser, CLI runner, and Anki CSV exporter.

"""

from __future__ import annotations

import unicodedata
from datetime import UTC, datetime
from typing import Any


def unique_words_in_string(input_string: str) -> str:
    """
    Remove duplicate whitespace-delimited tokens while preserving first-seen order.

    Args:
        input_string: Space-separated input string (such as Anki tags).

    Returns:
        str: Space-separated string containing unique tokens in original order.

    """

    unique_tokens = dict.fromkeys(input_string.strip().split())
    return " ".join(unique_tokens)


def list_mark_duplicates(items: list[Any]) -> list[bool]:
    """
    Return a boolean mask marking subsequent occurrences of duplicate list elements.

    Args:
        items: Sequence of values to inspect for duplicates.

    Returns:
        list[bool]: List where each element is ``True`` if seen earlier, else ``False``.

    """

    if not isinstance(items, list):
        return []

    seen_hashable: set[Any] = set()
    seen_unhashable: list[Any] = []
    duplicate_mask: list[bool] = []

    for value in items:
        try:
            is_duplicate = value in seen_hashable
            if not is_duplicate:
                seen_hashable.add(value)
        except TypeError:
            is_duplicate = value in seen_unhashable
            if not is_duplicate:
                seen_unhashable.append(value)
        duplicate_mask.append(is_duplicate)

    return duplicate_mask


def remove_special_characters(string: str) -> str:
    """
    Strip all characters except alphanumeric characters and ASCII spaces.

    Args:
        string: Raw text to sanitize.

    Returns:
        str: Filtered string containing only letters, digits, and spaces.

    """

    return "".join(char for char in string if char.isalnum() or char == " ")


def replace_special_characters(string: str, replacement: str = "") -> str:
    """
    Replace every non-alphanumeric, non-space character with ``replacement``.

    Args:
        string: Raw text to transform.
        replacement: Replacement substring inserted for each special character.

    Returns:
        str: Transformed text.

    """

    return "".join(char if (char.isalnum() or char == " ") else replacement for char in string)


def remove_excessive_spaces(string: str) -> str:
    """
    Collapse consecutive whitespace characters and trim leading/trailing spaces.

    Args:
        string: Input text with potentially irregular spacing.

    Returns:
        str: Single-space normalized text.

    """

    return " ".join(string.strip().split())


def normalize_scraped_text(text: str) -> str:
    """
    Normalize Unicode compatibility characters and collapse irregular whitespace.

    Args:
        text: Raw text extracted from BeautifulSoup DOM nodes.

    Returns:
        str: Normalized UTF-8 text without non-breaking spaces or repeated spaces.

    """

    normalized = unicodedata.normalize("NFKC", text)
    return remove_excessive_spaces(normalized)


def capitalize_first_character(text: str) -> str:
    """
    Uppercase the first character of a string without lowercasing interior proper nouns.

    Unlike ``str.capitalize()``, this preserves proper nouns and pronouns such as
    ``"I"``, ``"Irish"``, ``"Hawaii"``, and ``"Royal Philharmonic"``.

    Args:
        text: Input sentence or definition fragment.

    Returns:
        str: Whitespace-normalized text with its leading character uppercased.

    """

    cleaned = normalize_scraped_text(text)
    if not cleaned:
        return ""
    return cleaned[0].upper() + cleaned[1:]


def build_ldoce_slug(word: str) -> str:
    """
    Convert a headword or phrase into a lowercase hyphenated LDOCE URL slug.

    Args:
        word: Headword or multi-word expression.

    Returns:
        str: Lowercase hyphen-delimited URL slug.

    """

    sanitized = remove_excessive_spaces(replace_special_characters(word.strip(), " "))
    return sanitized.replace(" ", "-").lower()


def get_complete_datetime(current_datetime: datetime | None = None) -> str:
    """
    Format a timezone-aware UTC timestamp with an English ordinal day suffix.

    Args:
        current_datetime: Optional timezone-aware datetime; defaults to ``datetime.now(UTC)``.

    Returns:
        str: Human-readable timestamp such as ``"December 28th, 2026, 10:53 UTC"``.

    """

    timestamp = current_datetime.astimezone(UTC) if current_datetime else datetime.now(UTC)
    month_name = timestamp.strftime("%B")
    day_number = timestamp.day
    ordinal_suffix = (
        "th" if 11 <= day_number <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(day_number % 10, "th")
    )
    return f"{month_name} {day_number:02d}{ordinal_suffix}, {timestamp:%Y, %H:%M} UTC"


def get_random_values[ItemT](my_list: list[ItemT], num_values: int) -> list[ItemT]:
    """
    Select up to ``num_values`` distinct items deterministically using a linear congruential step.

    Args:
        my_list: Source list of items.
        num_values: Number of distinct items to sample.

    Returns:
        list[ItemT]: Sampled items without replacement.

    """

    if not my_list or num_values <= 0:
        return []
    if len(my_list) <= num_values:
        return list(my_list)

    def generate_pseudo_random(seed_value: int) -> int:
        """
        Advance a 31-bit linear congruential generator state.

        Args:
            seed_value: Current integer seed state.

        Returns:
            int: Next pseudo-random integer state.

        """

        return (1103515245 * seed_value + 12345) % (2**31 - 1)

    seed = hash(id(my_list))
    selected_indices: list[int] = []
    while len(selected_indices) < num_values:
        seed = generate_pseudo_random(seed)
        candidate_index = seed % len(my_list)
        if candidate_index not in selected_indices:
            selected_indices.append(candidate_index)

    return [my_list[index] for index in selected_indices]
