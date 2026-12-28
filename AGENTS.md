# Workspace Guidelines & Project Rules

This repository automates the conversion of Longman Dictionary Online (LDOCE) entries into Anki flashcards.

## Architecture
- src/longman_to_anki/: Core modular package
  - config.py: JSON configuration parser and schema validator
  - logging_setup.py: Console and rotating UTF-8 file logging setup
  - scraper.py: LDOCE HTML fetcher, MD5 raw HTML disk cache, and parser
  - translator.py: Multi-backend translation service (Google Translate, OpenAI)
  - exporter.py: Anki CSV table and run-log atomic UTF-8 formatting
  - utils.py: Text normalization, URL slug, and UTC timestamp utilities
  - cli.py: Command line runner (`longman-to-anki`)
- tests/: Automated pytest suite
- Anki Models/: Pre-configured Anki package definitions (.apkg)
- Output Examples Files/: Reference CSV exports

## Standards
- All CSV exports must follow semicolon-delimited quoted values format.
- Tests must pass via pytest tests -v prior to committing changes.
- Avoid hardcoding API credentials; configure in ldoceonline_params.json or environment variables.
