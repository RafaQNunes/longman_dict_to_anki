import re
import time
from typing import List, Any


def unique_words_in_string(input_string: str) -> str:
    cleaned_words = []
    for word in input_string.strip().split():
        if word not in cleaned_words:
            cleaned_words.append(word)
    return " ".join(cleaned_words)


def list_mark_duplicates(items: list) -> list:
    if not isinstance(items, list):
        return []
    return [True if v in items[:i] else False for i, v in enumerate(items)]


def remove_special_characters(string: str) -> str:
    return "".join([char if (char.isalnum() or char == " ") else "" for char in string])


def replace_special_characters(string: str, replacement: str = "") -> str:
    return "".join([char if (char.isalnum() or char == " ") else replacement for char in string])


def remove_excessive_spaces(string: str) -> str:
    return " ".join(string.strip().split())


def get_complete_datetime() -> str:
    current_time = time.localtime()
    month = time.strftime("%B", current_time)
    day = time.strftime("%d", current_time)
    year = time.strftime("%Y", current_time)
    hour = time.strftime("%H", current_time)
    minute = time.strftime("%M", current_time)

    day_int = int(day)
    ordinal_suffix = "th" if 11 <= day_int <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(day_int % 10, "th")
    return f"{month} {day_int:02d}{ordinal_suffix}, {year}, {hour}:{minute}"


def get_random_values(my_list: list, num_values: int) -> list:
    if not my_list:
        return []
    if len(my_list) <= num_values:
        return list(my_list)

    def generate_pseudo_random(seed: int) -> int:
        return (1103515245 * seed + 12345) % (2**31 - 1)

    seed = hash(id(my_list))
    indices = []
    i = 1
    while i <= num_values:
        seed = generate_pseudo_random(seed)
        index = seed % len(my_list)
        if index in indices:
            continue
        indices.append(index)
        i += 1

    return [my_list[index] for index in indices]
