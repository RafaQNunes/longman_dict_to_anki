---
name: anki-card-builder
description >-
  Guide for formatting, validating, and building Anki cards, CSV exports,
  and Anki APKG models from derived data.
---

# Anki Card Builder Skill

This skill provides runbooks and standards for managing Anki decks and CSV formats.

## 1. Anki CSV Fields Schema
The Anki model uses 16 semicolon-separated fields:
1. `ID`: Unique identifier (standard: `<word>__<01int>__<pos>`)
2. `word`: Expression with 'to ' for verbs/0phrasal verbs
3. `word_url`: URL-friendly slug
4. `Translation`: Translated word in context
5. `POS`: Part of speech (noun, verb, adjective, etc.)
6. `Phonetic_Transcription`: Pronunciation slashes (/pron/)
7. `Meaning`: Definition with header signposts and synonyms
8. `Phrase`: Primary example sentence
9. `Translation_Phrase`: Translated primary example (bold word)
10. `Example`: Secondary example sentence
11. `Example_Phrase`: Translated secondary example
12. `sPhrase`: Sound file reference (empty by default)
13. `sExample`: Sound file reference (empty by default)
14. `Image`: Image file reference (empty by default)
15. `Credits`: Source attribution and timestamps
16. `Tags`: Space-separated category tags

## 2. Importing into Anki
1. Open Anki.
2. Import the model from `Anki Models/English-Portuguese__Daily-Learning (empty).apkg`.
3. Import the generated `words_*.csv` file using semicolon (;) delimiter with HTML fields enabled.
