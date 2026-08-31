import os
import sys
import time
from typing import List, Tuple
import eng_to_ipa

from .config import ScraperConfig
from .scraper import fetch_word_meanings
from .translator import TranslationService
from .exporter import (
    COLUMNS_NAMES,
    LOG_COLUMNS_NAMES,
    build_credits_string,
    format_anki_row,
    export_to_csv,
)
from .utils import (
    list_mark_duplicates,
    replace_special_characters,
    remove_excessive_spaces,
)


def run_pipeline(config_path: str = "ldoceonline_params.json") -> Tuple[str, str]:
    """Execute full scraping, translation, and export pipeline based on config."""
    config = ScraperConfig.load_from_file(config_path)

    # Initialize translation service
    target_lang = config.language_to_translate or "pt"
    translator = TranslationService(
        api_key=config.openai_api_key,
        target_lang=target_lang
    )

    tword = config.trans_word_method if config.language_to_translate else ""
    texamp = config.trans_examples_method if config.language_to_translate else ""
    fexamp_gpt = config.fill_examples_chatgpt if config.flag_use_chatgpt else ""

    credits = build_credits_string(
        tword=tword,
        texamp=texamp,
        fexamp_gpt=fexamp_gpt,
        use_phonetic=config.flag_fill_phonetic_transc
    )

    raw_words = config.words
    urls = [
        "https://www.ldoceonline.com/dictionary/"
        + remove_excessive_spaces(replace_special_characters(w.strip(), " ")).replace(" ", "-")
        for w in raw_words
    ]

    word_list = [raw_words, urls]
    dup_mask = list_mark_duplicates(word_list[0])
    word_list = [[v for v, is_dup in zip(sub, dup_mask) if not is_dup] for sub in word_list]

    list_all_meanings = []
    log_list = []

    i = 0
    i_max = len(word_list[0])

    while i < i_max:
        current_word = word_list[0][i].strip()
        current_url = word_list[1][i]
        print(f"[{i + 1}/{i_max}] Fetching: '{current_word}'")

        meanings_raw, ret_words, ret_urls = fetch_word_meanings(current_word, current_url)

        # Process each meaning
        for m_dict in meanings_raw:
            phon = m_dict["phonetic"]
            if not phon and config.flag_fill_phonetic_transc:
                phon = "/" + eng_to_ipa.convert(current_word) + "/"

            # Word translation
            w_trans = ""
            if tword == "gtrans":
                w_trans = translator.translate_google(current_word)
            elif tword == "chatgpt":
                w_trans, _, _ = translator.translate_word_chatgpt(
                    current_word, m_dict["pos"], m_dict["pure_def"], target_lang
                )

            ex1 = m_dict["example_1"]
            ex2 = m_dict["example_2"]

            # Fill missing examples with ChatGPT if enabled
            if fexamp_gpt in ["phrases", "all"] and not ex1:
                ex1, _, _ = translator.generate_phrase_chatgpt(current_word, m_dict["def"])
            if fexamp_gpt == "all" and not ex2:
                ex2, _, _ = translator.generate_phrase_chatgpt(current_word, m_dict["def"])

            # Example translations
            ex1_t, ex2_t = "", ""
            if texamp == "gtrans":
                ex1_t = translator.translate_google(ex1) if ex1 else ""
                ex2_t = translator.translate_google(ex2) if ex2 else ""
            elif texamp == "chatgpt":
                ex1_t, _, _ = translator.translate_phrase_chatgpt(ex1, target_lang) if ex1 else ("", 0, 0.0)
                ex2_t, _, _ = translator.translate_phrase_chatgpt(ex2, target_lang) if ex2 else ("", 0, 0.0)

            row = format_anki_row(
                meaning_dict=m_dict,
                translation_word=w_trans,
                phonetic_transcription=phon,
                example_1=ex1,
                example_1_trans=ex1_t,
                example_2=ex2,
                example_2_trans=ex2_t,
                credits=credits
            )
            list_all_meanings.append(row)

        word_list[0] += ret_words
        word_list[1] += ret_urls

        dup_mask = list_mark_duplicates([w.lower() for w in word_list[0]])
        word_list = [[v for v, is_dup in zip(sub, dup_mask) if not is_dup] for sub in word_list]

        new_words_count = len(word_list[0]) - i_max
        log_list.append([current_word, i + 1, len(meanings_raw), 0, new_words_count])
        print(f"      Extracted {len(meanings_raw)} meanings, found {new_words_count} cross-references.")

        i_max = len(word_list[0])
        i += 1

    file_ts = time.strftime("%Y%m%d_%H%M%S", time.localtime())
    words_file = f"words_{file_ts}.csv"
    log_file = f"log_{file_ts}.csv"

    export_to_csv([COLUMNS_NAMES] + list_all_meanings, words_file)
    export_to_csv([LOG_COLUMNS_NAMES] + log_list, log_file)

    return words_file, log_file


if __name__ == "__main__":
    words_csv, log_csv = run_pipeline()
    print(f"Generated: {words_csv} and {log_csv}")
