# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- `pyproject.toml` configuration for `uv`, `hatchling`, `pytest`, and `longman-to-anki` CLI entry point.
- `logging_setup.py` for structured console and rotating UTF-8 file logging.
- Raw HTML disk cache (`data/raw/`) keyed by non-security MD5 URL digest so re-parsing never re-hits LDOCE.
- Configurable `follow_cross_references` option and CLI flags (`--config`, `--output-dir`, `--cache-dir`, `--no-cache`, `--follow-cross-references`, `--dry-run`, `--log-level`).
- Comprehensive multi-line English docstrings across all modules, classes, and functions.
- Expanded `pytest` unit test suite covering parser edge cases (subsenses, homographs, topics, cross-references, signposts), caching, HTTP mock transport, and CLI execution.

### Changed
- Migrated HTTP fetching from one-off `requests.get` calls to reusable `httpx.Client` with explicit timeouts, modern User-Agent, polite rate-limiting, and exponential backoff with jitter on `429`/`5xx`/network errors.
- Switched OpenAI token cost tracking from `float` arithmetic to `Decimal` to avoid floating-point money representation errors.
- Updated all file I/O to `pathlib.Path` with explicit `encoding="utf-8"` and atomic CSV writes.
- Standardized timestamps on timezone-aware `datetime.now(UTC)`.
- Replaced relative imports and legacy `typing` aliases (`List`, `Tuple`, `Dict`, `Optional`) with absolute package imports and modern Python 3.12 type syntax.

### Fixed
- Fixed `ty` static type errors on BeautifulSoup attributes, nullable OpenAI message content, and optional translation method parameters.
- Fixed nested `<a class="topic">` lookup bug in `parse_ldoce_html` where topic tags were never extracted.
- Fixed homograph pronunciation leakage where subsequent `dictentry` blocks inherited a previous homograph's `PronCodes` when missing their own.
- Fixed substring cross-reference false positives (for example, matching `"set"` inside `"upset"`) by matching whole-word boundaries.
- Fixed uppercase word URL slug generation and pipeline resilience when individual LDOCE entries return HTTP 404.
