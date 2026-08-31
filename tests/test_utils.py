from longman_to_anki.utils import (
    unique_words_in_string,
    list_mark_duplicates,
    remove_special_characters,
    replace_special_characters,
    remove_excessive_spaces,
    get_random_values,
)


def test_unique_words_in_string():
    assert unique_words_in_string("hello world hello again world") == "hello world again"
    assert unique_words_in_string("") == ""


def test_list_mark_duplicates():
    items = ["a", "b", "a", "c", "b"]
    assert list_mark_duplicates(items) == [False, False, True, False, True]


def test_remove_special_characters():
    assert remove_special_characters("Hello, World! 123") == "Hello World 123"


def test_replace_special_characters():
    assert replace_special_characters("apple-pie_test 123", "_") == "apple_pie_test 123"


def test_remove_excessive_spaces():
    assert remove_excessive_spaces("   this   is   a   test   ") == "this is a test"


def test_get_random_values():
    items = ["item1", "item2", "item3", "item4"]
    selected = get_random_values(items, 2)
    assert len(selected) == 2
    for s in selected:
        assert s in items
