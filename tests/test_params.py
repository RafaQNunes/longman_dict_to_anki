"""
Unit tests for ``ScraperConfig`` validation, file loading, and API key resolution.

Verifies default values, JSON dictionary parsing, strict type and range checks,
and environment-variable fallback behavior.

"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from longman_to_anki.config import ScraperConfig


def test_scraper_config_defaults() -> None:
    """
    Verify default values on a freshly constructed ``ScraperConfig``.

    """

    config = ScraperConfig()
    assert config.language_to_translate == "pt"
    assert config.flag_use_chatgpt is False
    assert config.flag_fill_phonetic_transc is True
    assert config.images_per_noun == 0
    assert config.follow_cross_references is False
    assert config.request_delay_seconds == pytest.approx(0.25)
    assert config.words == []


def test_scraper_config_from_dict_valid() -> None:
    """
    Verify ``ScraperConfig.from_dict`` parses a complete valid payload accurately.

    """

    data: dict[str, Any] = {
        "language_to_translate": "es",
        "flag_use_chatgpt": False,
        "openai_api_key": "test_key",
        "flag_fill_phonetic_transc": True,
        "trans_word_method": "gtrans",
        "fill_examples_chatgpt": "None",
        "trans_examples_method": "gtrans",
        "images_per_noun": 3,
        "follow_cross_references": True,
        "request_delay_seconds": 0.5,
        "words": ["apple", "banana"],
    }
    cfg = ScraperConfig.from_dict(data)
    assert cfg.language_to_translate == "es"
    assert cfg.images_per_noun == 3
    assert cfg.follow_cross_references is True
    assert cfg.request_delay_seconds == pytest.approx(0.5)
    assert cfg.words == ["apple", "banana"]


def test_scraper_config_accepts_single_string_word() -> None:
    """
    Verify a scalar string ``words`` entry is normalized into a single-item list.

    """

    cfg = ScraperConfig.from_dict({"words": "set"})
    assert cfg.words == ["set"]


@pytest.mark.parametrize(
    ("invalid_payload", "expected_pattern"),
    [
        ({"language_to_translate": 123}, "language_to_translate"),
        ({"flag_use_chatgpt": "true"}, "flag_use_chatgpt"),
        ({"openai_api_key": 999}, "openai_api_key"),
        ({"flag_fill_phonetic_transc": 1}, "flag_fill_phonetic_transc"),
        ({"trans_word_method": ["gtrans"]}, "trans_word_method"),
        ({"fill_examples_chatgpt": False}, "fill_examples_chatgpt"),
        ({"trans_examples_method": 42}, "trans_examples_method"),
        ({"images_per_noun": "five"}, "images_per_noun"),
        ({"images_per_noun": True}, "images_per_noun"),
        ({"follow_cross_references": "no"}, "follow_cross_references"),
        ({"request_delay_seconds": True}, "request_delay_seconds"),
        ({"request_delay_seconds": -1.0}, "request_delay_seconds"),
        ({"words": 12345}, "words"),
    ],
    ids=[
        "lang-int",
        "chatgpt-str",
        "apikey-int",
        "phonetic-int",
        "tword-list",
        "fill-bool",
        "texamp-int",
        "images-str",
        "images-bool",
        "crossref-str",
        "delay-bool",
        "delay-negative",
        "words-int",
    ],
)
def test_scraper_config_type_errors(
    invalid_payload: dict[str, Any],
    expected_pattern: str,
) -> None:
    """
    Verify invalid field types raise ``TypeError`` mentioning the offending key.

    Args:
        invalid_payload: Dictionary containing one invalid configuration entry.
        expected_pattern: Substring expected in the raised ``TypeError`` message.

    """

    with pytest.raises(TypeError, match=expected_pattern):
        ScraperConfig.from_dict(invalid_payload)


def test_scraper_config_negative_images_raises_value_error() -> None:
    """
    Verify negative ``images_per_noun`` raises ``ValueError``.

    """

    with pytest.raises(ValueError, match="images_per_noun"):
        ScraperConfig.from_dict({"images_per_noun": -2})


def test_scraper_config_load_from_file(tmp_path: Path) -> None:
    """
    Verify ``ScraperConfig.load_from_file`` reads UTF-8 JSON via ``pathlib.Path``.

    Args:
        tmp_path: Temporary pytest directory fixture.

    """

    config_file = tmp_path / "params.json"
    config_file.write_text(
        json.dumps({"language_to_translate": "pt", "words": ["run", "set"]}),
        encoding="utf-8",
    )
    loaded = ScraperConfig.load_from_file(config_file)
    assert loaded.words == ["run", "set"]


def test_resolve_openai_api_key_uses_env_when_placeholder(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Verify ``resolve_openai_api_key`` ignores the placeholder key and reads ``OPENAI_API_KEY``.

    Args:
        monkeypatch: Pytest monkeypatch fixture.

    """

    monkeypatch.setenv("OPENAI_API_KEY", "sk-env-secret")
    cfg = ScraperConfig(openai_api_key="your_openai_api_key")
    assert cfg.resolve_openai_api_key() == "sk-env-secret"
