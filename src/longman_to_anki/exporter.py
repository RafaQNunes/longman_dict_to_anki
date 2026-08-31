import os
import time
from typing import List, Any
from .utils import (
    replace_special_characters,
    remove_excessive_spaces,
    unique_words_in_string,
    get_complete_datetime,
)

COLUMNS_NAMES = [
    "ID", "word", "word_url", "Translation", "POS",
    "Phonetic_Transcription", "Meaning", "Phrase",
    "Translation_Phrase", "Example", "Example_Phrase",
    "sPhrase", "sExample", "Image", "Credits", "Tags"
]

LOG_COLUMNS_NAMES = ["word", "order_id", "qtd_meanings", "qtd_images", "new_words_to_search"]


def build_credits_string(
    tword: str,
    texamp: str,
    fexamp_gpt: str,
    use_phonetic: bool,
    dt_str: str = ""
) -> str:
    """Construct credits string based on modules enabled."""
    if not dt_str:
        dt_str = get_complete_datetime()

    credits = "Word definitions, meanings, and example sentences sourced from ldoceonline.com, by Pearson"
    if tword == "chatgpt" or texamp == "chatgpt" or fexamp_gpt in ["phrases", "all"]:
        credits += ";\nadditional information and translation provided by ChatGPT, by OpenAI"
    if tword == "gtrans" or texamp == "gtrans":
        credits += ";\nother translations was executed by Google Translator, by deep_translator (Nidhal Baccouri) (https://pypi.org/project/deep-translator/)"
    if use_phonetic:
        credits += ";\nand some phonetic transcriptions were made by eng_to_ipa (https://pypi.org/project/eng-to-ipa/)"
    credits += f"\nWord were taken at {dt_str}."
    return credits


def format_anki_row(
    meaning_dict: dict,
    translation_word: str,
    phonetic_transcription: str,
    example_1: str,
    example_1_trans: str,
    example_2: str,
    example_2_trans: str,
    credits: str
) -> List[str]:
    """Format single meaning into Anki CSV row."""
    word = meaning_dict["word"]
    m_id = meaning_dict["m_id"]
    pos = meaning_dict["pos"]

    row_id = (
        replace_special_characters(word).strip().replace(" ", "_")
        + "__"
        + str(m_id).zfill(2)
        + "__"
        + pos.strip().replace(" ", "_")
    )
    word_display = f"to {word}" if pos in ["verb", "phrasal verb"] else word
    word_url = remove_excessive_spaces(replace_special_characters(word.strip(), " ")).replace(" ", "-").lower()

    return [
        row_id,
        word_display,
        word_url,
        translation_word,
        pos,
        phonetic_transcription,
        meaning_dict["def"],
        example_1,
        example_1_trans,
        example_2,
        example_2_trans,
        "",  # sPhrase
        "",  # sExample
        "",  # Image
        credits,
        unique_words_in_string(meaning_dict["tag"])
    ]


def export_to_csv(data: List[List[Any]], filename: str) -> None:
    """Export matrix of strings to semicolon-delimited quoted CSV."""
    with open(filename, "w", encoding="utf-8") as f:
        for row in data:
            line = ";".join('"' + str(v).replace('"', '""') + '"' for v in row)
            f.write(line + "\n")
