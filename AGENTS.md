# Workspace Guidelines & Project Rules

This repository automates the conversion of Longman Dictionary Online (LDOCE) entries into Anki flashcards.

## Architecture
- src/longman_to_anki/: Core modular package
  - config.py: JSON configuration parser and schema validator
  - scraper.py: LDOCE HTML fetcher and parser
  - translator.py: Multi-backend translation service (Google Translate, OpenAI)
  - exporter.py: Anki CSV table and run-log formatting
  - cli.py: Command line runner
- tests/: Automated pytest suite
- Anki Models/: Pre-configured Anki package definitions (.apkg)
- Output Examples Files/: Reference CSV exports

## Standards
- All CSV exports must follow semicolon-delimited quoted values format.
- Tests must pass via pytest tests -v prior to committing changes.
- Avoid hardcoding API credentials; configure in ldoceonline_params.json or environment variables.
