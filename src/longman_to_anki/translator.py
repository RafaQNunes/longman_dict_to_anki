import time
from typing import Tuple, Optional
from deep_translator import GoogleTranslator

try:
    from openai import OpenAI
    HAS_OPENAI = True
except ImportError:
    HAS_OPENAI = False


class TranslationService:
    def __init__(self, api_key: str = "", target_lang: str = "pt"):
        self.api_key = api_key
        self.target_lang = target_lang
        self.openai_client = None
        if HAS_OPENAI and api_key and api_key != "your_openai_api_key":
            try:
                self.openai_client = OpenAI(api_key=api_key)
            except Exception:
                self.openai_client = None

    def translate_google(self, text: str) -> str:
        if not text:
            return ""
        try:
            return GoogleTranslator(source="en", target=self.target_lang).translate(text=text)
        except Exception:
            return ""

    def translate_word_chatgpt(self, word: str, pos: str, meaning: str, lang_name: str) -> Tuple[str, int, float]:
        if not self.openai_client:
            return "", 0, 0.0
        prompt = f"How do you say '{word}' (part of speech '{pos}' and meaning '{meaning}') from English to {lang_name}? Return just the saying."
        try:
            response = self.openai_client.chat.completions.create(
                model="gpt-3.5-turbo",
                temperature=0,
                max_tokens=200,
                messages=[{"role": "user", "content": prompt}]
            )
            text = response.choices[0].message.content.strip().replace('"', '').replace("'", "").replace(".", "")
            tokens = response.usage.total_tokens if response.usage else 0
            price = round(tokens * (0.002 / 1000), 10)
            return text, tokens, price
        except Exception:
            return "", 0, 0.0

    def translate_phrase_chatgpt(self, phrase: str, lang_name: str) -> Tuple[str, int, float]:
        if not self.openai_client or not phrase:
            return "", 0, 0.0
        prompt = f"How do you say the sentence '{phrase}' from English to {lang_name}? Return just the saying."
        try:
            response = self.openai_client.chat.completions.create(
                model="gpt-3.5-turbo",
                temperature=0,
                max_tokens=200,
                messages=[{"role": "user", "content": prompt}]
            )
            text = response.choices[0].message.content.strip()
            tokens = response.usage.total_tokens if response.usage else 0
            price = round(tokens * (0.002 / 1000), 10)
            return text, tokens, price
        except Exception:
            return "", 0, 0.0

    def generate_phrase_chatgpt(self, word: str, definition: str) -> Tuple[str, int, float]:
        if not self.openai_client:
            return "", 0, 0.0
        def_parts = definition.split()
        pos = def_parts[0] if def_parts else ""
        meaning = " ".join(def_parts[1:]) if len(def_parts) > 1 else definition
        prompt = f"Generate a creative example phrase with \"{word}\". It's '{pos}' and use its meaning: '{meaning}'."
        try:
            response = self.openai_client.chat.completions.create(
                model="gpt-3.5-turbo",
                temperature=1.0,
                max_tokens=250,
                messages=[{"role": "user", "content": prompt}]
            )
            text = response.choices[0].message.content.strip()
            tokens = response.usage.total_tokens if response.usage else 0
            price = round(tokens * (0.002 / 1000), 10)
            return text, tokens, price
        except Exception:
            return "", 0, 0.0
