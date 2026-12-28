"""
Longman Dictionary Online (LDOCE) scraper and Anki flashcard exporter package.

Provides configuration loading, HTML caching and parsing, optional multi-backend
translation, and semicolon-delimited CSV export compatible with Anki models.

"""

from longman_to_anki.config import ScraperConfig
from longman_to_anki.exporter import build_credits_string, export_to_csv, format_anki_row
from longman_to_anki.scraper import MeaningRecord, fetch_word_meanings, parse_ldoce_html

__version__ = "1.1.0"

__all__ = [
    "MeaningRecord",
    "ScraperConfig",
    "__version__",
    "build_credits_string",
    "export_to_csv",
    "fetch_word_meanings",
    "format_anki_row",
    "parse_ldoce_html",
]
