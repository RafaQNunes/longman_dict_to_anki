---
name: longman-scraper
description: >-
  Run, test, debug, and extend the Longman Dictionary Online web scraper pipeline.
  Use when fetching words, parsing LDOCE HTML, testing phonetic transcription,
  or configuring translations.
---

# Longman Scraper Skill

This skill provides step-by-step procedures for running and extending the dictionary scraper.

## 1. Running the Scraper

To scrape words configured in `ldoceonline_params.json`:
```powershell
python -m longman_to_anki.cli
```
Or execute the root launcher script:
```powershell
python main.py
```

## 2. Configuration Options (`ldoceonline_params.json`)
- `language_to_translate`: Target language code (e.g. "pt", "es", "fr").
- `trans_word_method`: "gtrans" (Google Translate), "chatgpt", or "None".
- `trans_examples_method`: "gtrans", "chatgpt", or "None".
- `flag_fill_phonetic_transc`: Fill missing phonetic transcriptions via `eng_to_ipa`.
- `images_per_noun`: Count of Google Images to download for noun entries.
- `follow_cross_references`: Whether to recursively queue discovered LDOCE cross-references (`false` by default).
- `request_delay_seconds`: Polite delay in seconds between uncached HTTP requests (`0.25` by default).
- `words`: List of vocabulary words to fetch.

## 3. Running Unit and Integration Tests
```powershell
python -m pytest tests/ -v
```
