import pytest
from longman_to_anki.config import ScraperConfig


def test_scraper_config_defaults():
    config = ScraperConfig()
    assert config.language_to_translate == "pt"
    assert config.flag_use_chatgpt is False
    assert config.flag_fill_phonetic_transc is True
    assert config.images_per_noun == 0
    assert config.words == []


def test_scraper_config_from_dict_valid():
    data = {
        "language_to_translate": "es",
        "flag_use_chatgpt": False,
        "openai_api_key": "test_key",
        "flag_fill_phonetic_transc": True,
        "trans_word_method": "gtrans",
        "fill_examples_chatgpt": "None",
        "trans_examples_method": "gtrans",
        "images_per_noun": 3,
        "words": ["apple", "banana"]
    }
    cfg = ScraperConfig.from_dict(data)
    assert cfg.language_to_translate == "es"
    assert cfg.images_per_noun == 3
    assert len(cfg.words) == 2


def test_scraper_config_type_errors():
    with pytest.raises(TypeError):
        ScraperConfig.from_dict({"language_to_translate": 123})

    with pytest.raises(TypeError):
        ScraperConfig.from_dict({"flag_use_chatgpt": "true"})

    with pytest.raises(TypeError):
        ScraperConfig.from_dict({"images_per_noun": "five"})

    with pytest.raises(TypeError):
        ScraperConfig.from_dict({"words": 12345})
