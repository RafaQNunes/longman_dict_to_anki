"""
Multi-backend translation and example-generation service (Google Translate and OpenAI).

Enforces explicit HTTP client timeouts, tracks OpenAI API costs with ``Decimal``
instead of ``float``, and logs external integration failures cleanly.

"""

from __future__ import annotations

import logging
from decimal import Decimal

from deep_translator import GoogleTranslator
from deep_translator.exceptions import BaseError as DeepTranslatorError

from longman_to_anki.config import PLACEHOLDER_API_KEY

try:
    from openai import OpenAI, OpenAIError

    HAS_OPENAI = True
except ImportError:  # pragma: no cover - optional runtime dependency fallback
    OpenAI = None  # type: ignore[assignment]
    OpenAIError = Exception  # type: ignore[assignment,misc]
    HAS_OPENAI = False

logger = logging.getLogger(__name__)

ZERO_USD = Decimal("0")
GPT_35_USD_PER_1K_TOKENS = Decimal("0.002")
THOUSAND_TOKENS = Decimal("1000")
PRICE_QUANTIZE_UNIT = Decimal("0.0000000001")
OPENAI_TIMEOUT_SECONDS = 30.0


def _calculate_token_cost_usd(total_tokens: int) -> Decimal:
    """
    Compute the estimated OpenAI request cost in USD using exact ``Decimal`` arithmetic.

    Args:
        total_tokens: Total prompt and completion tokens billed by OpenAI.

    Returns:
        Decimal: Estimated cost in USD quantized to 10 decimal places.

    """

    if total_tokens <= 0:
        return ZERO_USD
    raw_cost = (Decimal(total_tokens) * GPT_35_USD_PER_1K_TOKENS) / THOUSAND_TOKENS
    return raw_cost.quantize(PRICE_QUANTIZE_UNIT)


class TranslationService:
    """
    Facade over keyless Google Translate and optional OpenAI Chat Completions.

    Attributes:
        api_key: Configured OpenAI API key (empty when disabled).
        target_lang: Target ISO language code for translations.
        openai_client: Initialized ``OpenAI`` client when an API key is configured, else ``None``.

    """

    def __init__(
        self,
        api_key: str = "",
        target_lang: str = "pt",
        timeout_seconds: float = OPENAI_TIMEOUT_SECONDS,
    ) -> None:
        """
        Initialize the translation service and optional OpenAI client.

        Args:
            api_key: OpenAI API key string (ignored when empty or placeholder).
            target_lang: Target language code for translations.
            timeout_seconds: Explicit network timeout for OpenAI API calls.

        """

        self.api_key = api_key
        self.target_lang = target_lang
        self.openai_client: OpenAI | None = None

        cleaned_key = api_key.strip()
        if HAS_OPENAI and OpenAI is not None and cleaned_key and cleaned_key != PLACEHOLDER_API_KEY:
            try:
                self.openai_client = OpenAI(api_key=cleaned_key, timeout=timeout_seconds)
            except (OpenAIError, ValueError, TypeError) as exc:
                logger.warning("Failed to initialize OpenAI client: %s", exc)
                self.openai_client = None

    def translate_google(self, text: str) -> str:
        """
        Translate English text into ``target_lang`` using ``deep_translator.GoogleTranslator``.

        Args:
            text: Source English word or sentence.

        Returns:
            str: Translated string, or ``""`` when empty or translation fails.

        """

        if not text.strip():
            return ""
        try:
            translated = GoogleTranslator(source="en", target=self.target_lang).translate(text=text)
        except (DeepTranslatorError, OSError, ValueError) as exc:
            logger.warning("Google translation failed for %r: %s", text[:60], exc)
            return ""
        return translated.strip() if isinstance(translated, str) else ""

    def translate_word_chatgpt(
        self,
        word: str,
        pos: str,
        meaning: str,
        lang_name: str,
    ) -> tuple[str, int, Decimal]:
        """
        Translate a headword in context (POS + definition) via OpenAI Chat Completions.

        Args:
            word: English headword or expression.
            pos: Part of speech label.
            meaning: English sense definition providing disambiguation context.
            lang_name: Target language code or name.

        Returns:
            tuple[str, int, Decimal]: ``(translated_word, total_tokens, cost_usd)``.

        """

        if self.openai_client is None:
            return "", 0, ZERO_USD

        prompt = (
            f"How do you say '{word}' (part of speech '{pos}' and meaning '{meaning}') "
            f"from English to {lang_name}? Return just the saying."
        )
        try:
            response = self.openai_client.chat.completions.create(
                model="gpt-3.5-turbo",
                temperature=0,
                max_tokens=200,
                messages=[{"role": "user", "content": prompt}],
            )
        except (OpenAIError, OSError, ValueError) as exc:
            logger.warning("OpenAI word translation failed for %r: %s", word, exc)
            return "", 0, ZERO_USD

        raw_content = response.choices[0].message.content or ""
        cleaned_text = raw_content.strip().replace('"', "").replace("'", "").replace(".", "")
        tokens = response.usage.total_tokens if response.usage is not None else 0
        return cleaned_text, tokens, _calculate_token_cost_usd(tokens)

    def translate_phrase_chatgpt(
        self,
        phrase: str,
        lang_name: str,
    ) -> tuple[str, int, Decimal]:
        """
        Translate an English example sentence into ``lang_name`` via OpenAI.

        Args:
            phrase: Source English example sentence.
            lang_name: Target language code or name.

        Returns:
            tuple[str, int, Decimal]: ``(translated_sentence, total_tokens, cost_usd)``.

        """

        if self.openai_client is None or not phrase.strip():
            return "", 0, ZERO_USD

        prompt = (
            f"How do you say the sentence '{phrase}' from English to {lang_name}? "
            "Return just the saying."
        )
        try:
            response = self.openai_client.chat.completions.create(
                model="gpt-3.5-turbo",
                temperature=0,
                max_tokens=200,
                messages=[{"role": "user", "content": prompt}],
            )
        except (OpenAIError, OSError, ValueError) as exc:
            logger.warning("OpenAI phrase translation failed for %r: %s", phrase[:60], exc)
            return "", 0, ZERO_USD

        raw_content = response.choices[0].message.content or ""
        tokens = response.usage.total_tokens if response.usage is not None else 0
        return raw_content.strip(), tokens, _calculate_token_cost_usd(tokens)

    def generate_phrase_chatgpt(
        self,
        word: str,
        definition: str,
    ) -> tuple[str, int, Decimal]:
        """
        Generate a synthetic English example sentence for senses lacking dictionary examples.

        Args:
            word: Target English headword or expression.
            definition: Formatted POS and sense definition block.

        Returns:
            tuple[str, int, Decimal]: ``(generated_sentence, total_tokens, cost_usd)``.

        """

        if self.openai_client is None:
            return "", 0, ZERO_USD

        definition_parts = definition.split()
        pos = definition_parts[0] if definition_parts else ""
        meaning = " ".join(definition_parts[1:]) if len(definition_parts) > 1 else definition
        prompt = (
            f'Generate a creative example phrase with "{word}". '
            f"It's '{pos}' and use its meaning: '{meaning}'."
        )
        try:
            response = self.openai_client.chat.completions.create(
                model="gpt-3.5-turbo",
                temperature=1.0,
                max_tokens=250,
                messages=[{"role": "user", "content": prompt}],
            )
        except (OpenAIError, OSError, ValueError) as exc:
            logger.warning("OpenAI phrase generation failed for %r: %s", word, exc)
            return "", 0, ZERO_USD

        raw_content = response.choices[0].message.content or ""
        tokens = response.usage.total_tokens if response.usage is not None else 0
        return raw_content.strip(), tokens, _calculate_token_cost_usd(tokens)
