import json
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class ScraperConfig:
    language_to_translate: Optional[str] = 'pt'
    flag_use_chatgpt: bool = False
    openai_api_key: str = ''
    flag_fill_phonetic_transc: bool = True
    trans_word_method: str = 'gtrans'
    fill_examples_chatgpt: str = 'None'
    trans_examples_method: Optional[str] = 'None'
    images_per_noun: int = 0
    words: List[str] = field(default_factory=list)


    @classmethod
    def from_dict(cls, data: dict) -> 'ScraperConfig':
        lang = data.get('language_to_translate', 'pt')
        if lang is not None and not isinstance(lang, str):
            raise TypeError("Key 'language_to_translate' must be of type 'str' or None.")


        flag_use_chatgpt = data.get('flag_use_chatgpt', False)
        if not isinstance(flag_use_chatgpt, bool):
            raise TypeError("Key 'flag_use_chatgpt' must be of type 'bool'.")


        openai_key = data.get('openai_api_key', '')
        if not isinstance(openai_key, str):
            raise TypeError("Key 'openai_api_key' must be of type 'str'.")


        flag_fill_phonetic = data.get('flag_fill_phonetic_transc', True)
        if not isinstance(flag_fill_phonetic, bool):
            raise TypeError("Key 'flag_fill_phonetic_transc' must be of type 'bool'.")


        trans_word_method = data.get('trans_word_method', 'None')
        if not isinstance(trans_word_method, str):
            raise TypeError("Key 'trans_word_method' must be of type 'str'.")


        fill_examples_chatgpt = data.get('fill_examples_chatgpt', 'None')
        if not isinstance(fill_examples_chatgpt, str):
            raise TypeError("Key 'fill_examples_chatgpt' must be of type 'str'.")


        trans_examples_method = data.get('trans_examples_method', 'None')
        if trans_examples_method is not None and not isinstance(trans_examples_method, str):
            raise TypeError("Key 'trans_examples_method' must be of type 'str' or None.")


        images_per_noun = data.get('images_per_noun', 0)
        if not isinstance(images_per_noun, int):
            raise TypeError("Key 'images_per_noun' must be of type 'int'.")


        words = data.get('words', [])
        if isinstance(words, str):
            words = [words]
        elif not isinstance(words, list):
            raise TypeError("Key 'words' must be of type 'str' or 'list of strings'.")
        else:
            words = [str(w) for w in words]


        return cls(
            language_to_translate=lang,
            flag_use_chatgpt=flag_use_chatgpt,
            openai_api_key=openai_key,
            flag_fill_phonetic_transc=flag_fill_phonetic,
            trans_word_method=trans_word_method,
            fill_examples_chatgpt=fill_examples_chatgpt,
            trans_examples_method=trans_examples_method,
            images_per_noun=images_per_noun,
            words=words,
        )


    @classmethod
    def load_from_file(cls, filepath: str) -> 'ScraperConfig':
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return cls.from_dict(data)
