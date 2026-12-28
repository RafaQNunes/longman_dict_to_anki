"""
Configuration schema and JSON loader for the Longman-to-Anki pipeline.

Validates user parameters from ``ldoceonline_params.json`` and resolves optional
API credentials from environment variables when omitted from disk.

"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

PLACEHOLDER_API_KEY = "your_openai_api_key"


def _is_strict_int(value: Any) -> bool:
    """
    Check whether a value is an integer but not a boolean.

    Args:
        value: Candidate value to check.

    Returns:
        bool: ``True`` when ``value`` is an ``int`` and not a ``bool``.

    """

    return isinstance(value, int) and not isinstance(value, bool)


def _is_non_negative_number(value: Any) -> bool:
    """
    Check whether a value is a non-negative integer or float (excluding booleans).

    Args:
        value: Candidate numeric value.

    Returns:
        bool: ``True`` when ``value`` is a non-negative real number.

    """

    return isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0


@dataclass
class ScraperConfig:
    """
    Validated runtime configuration for scraping, translation, and Anki export.

    Attributes:
        language_to_translate: Target ISO language code (for example, ``"pt"``) or ``None``.
        flag_use_chatgpt: Whether OpenAI generation/translation features are enabled.
        openai_api_key: Optional OpenAI API key; falls back to ``OPENAI_API_KEY`` env var.
        flag_fill_phonetic_transc: Whether missing IPA transcriptions use ``eng_to_ipa``.
        trans_word_method: Word translation backend (``"gtrans"``, ``"chatgpt"``, or ``"None"``).
        fill_examples_chatgpt: Missing-example generation mode (``"phrases"``, ``"all"``, ``"None"``).
        trans_examples_method: Example sentence translation backend or ``None``.
        images_per_noun: Number of noun images requested (reserved for media pipeline).
        follow_cross_references: Whether discovered LDOCE cross-references are queued for scraping.
        request_delay_seconds: Polite delay in seconds between uncached HTTP requests.
        words: Ordered list of seed words or expressions to scrape.

    """

    language_to_translate: str | None = "pt"
    flag_use_chatgpt: bool = False
    openai_api_key: str = ""
    flag_fill_phonetic_transc: bool = True
    trans_word_method: str = "gtrans"
    fill_examples_chatgpt: str = "None"
    trans_examples_method: str | None = "None"
    images_per_noun: int = 0
    follow_cross_references: bool = False
    request_delay_seconds: float = 0.25
    words: list[str] = field(default_factory=list)

    def resolve_openai_api_key(self) -> str:
        """
        Resolve the active OpenAI API key from config or the ``OPENAI_API_KEY`` variable.

        Returns:
            str: Configured API key, or an empty string when no real key is available.

        """

        cleaned_key = self.openai_api_key.strip()
        if cleaned_key and cleaned_key != PLACEHOLDER_API_KEY:
            return cleaned_key
        return os.environ.get("OPENAI_API_KEY", "").strip()

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ScraperConfig:
        """
        Validate and construct a ``ScraperConfig`` instance from a parsed JSON mapping.

        Args:
            data: Raw configuration dictionary.

        Returns:
            ScraperConfig: Validated configuration object.

        Raises:
            TypeError: If any field has an unexpected type.
            ValueError: If numeric parameters are negative.

        """

        language_to_translate = data.get("language_to_translate", "pt")
        if language_to_translate is not None and not isinstance(language_to_translate, str):
            raise TypeError("Key 'language_to_translate' must be of type 'str' or None.")

        flag_use_chatgpt = data.get("flag_use_chatgpt", False)
        if not isinstance(flag_use_chatgpt, bool):
            raise TypeError("Key 'flag_use_chatgpt' must be of type 'bool'.")

        openai_api_key = data.get("openai_api_key", "")
        if not isinstance(openai_api_key, str):
            raise TypeError("Key 'openai_api_key' must be of type 'str'.")

        flag_fill_phonetic = data.get("flag_fill_phonetic_transc", True)
        if not isinstance(flag_fill_phonetic, bool):
            raise TypeError("Key 'flag_fill_phonetic_transc' must be of type 'bool'.")

        trans_word_method = data.get("trans_word_method", "None")
        if not isinstance(trans_word_method, str):
            raise TypeError("Key 'trans_word_method' must be of type 'str'.")

        fill_examples_chatgpt = data.get("fill_examples_chatgpt", "None")
        if not isinstance(fill_examples_chatgpt, str):
            raise TypeError("Key 'fill_examples_chatgpt' must be of type 'str'.")

        trans_examples_method = data.get("trans_examples_method", "None")
        if trans_examples_method is not None and not isinstance(trans_examples_method, str):
            raise TypeError("Key 'trans_examples_method' must be of type 'str' or None.")

        images_per_noun = data.get("images_per_noun", 0)
        if not _is_strict_int(images_per_noun):
            raise TypeError("Key 'images_per_noun' must be of type 'int'.")
        if images_per_noun < 0:
            raise ValueError("Key 'images_per_noun' must be greater than or equal to 0.")

        follow_cross_references = data.get("follow_cross_references", False)
        if not isinstance(follow_cross_references, bool):
            raise TypeError("Key 'follow_cross_references' must be of type 'bool'.")

        request_delay_seconds = data.get("request_delay_seconds", 0.25)
        if not _is_non_negative_number(request_delay_seconds):
            raise TypeError("Key 'request_delay_seconds' must be a non-negative number.")

        raw_words = data.get("words", [])
        if isinstance(raw_words, str):
            words = [raw_words]
        elif isinstance(raw_words, list):
            words = [str(word) for word in raw_words if str(word).strip()]
        else:
            raise TypeError("Key 'words' must be of type 'str' or 'list of strings'.")

        return cls(
            language_to_translate=language_to_translate,
            flag_use_chatgpt=flag_use_chatgpt,
            openai_api_key=openai_api_key,
            flag_fill_phonetic_transc=flag_fill_phonetic,
            trans_word_method=trans_word_method,
            fill_examples_chatgpt=fill_examples_chatgpt,
            trans_examples_method=trans_examples_method,
            images_per_noun=images_per_noun,
            follow_cross_references=follow_cross_references,
            request_delay_seconds=float(request_delay_seconds),
            words=words,
        )

    @classmethod
    def load_from_file(cls, filepath: Path | str) -> ScraperConfig:
        """
        Read and validate a JSON configuration file from disk using UTF-8 encoding.

        Args:
            filepath: Path to the JSON configuration file.

        Returns:
            ScraperConfig: Parsed and validated configuration instance.

        Raises:
            FileNotFoundError: If ``filepath`` does not exist.
            TypeError: If the root JSON payload is not an object or fields have invalid types.
            json.JSONDecodeError: If the file is not valid JSON.

        """

        config_path = Path(filepath)
        raw_content = config_path.read_text(encoding="utf-8")
        parsed_data = json.loads(raw_content)
        if not isinstance(parsed_data, dict):
            raise TypeError(f"Configuration root in '{config_path}' must be a JSON object.")
        return cls.from_dict(parsed_data)
