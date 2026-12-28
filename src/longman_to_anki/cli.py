"""
Command-line interface and orchestration pipeline for Longman-to-Anki extraction.

Coordinates configuration loading, HTTP caching/scraping, optional IPA fallback,
optional translations, and atomic CSV exports with structured logging.

"""

from __future__ import annotations

import argparse
import json
import logging
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import eng_to_ipa
import httpx

from longman_to_anki.config import ScraperConfig
from longman_to_anki.exporter import (
    COLUMNS_NAMES,
    LOG_COLUMNS_NAMES,
    build_credits_string,
    export_to_csv,
    format_anki_row,
)
from longman_to_anki.logging_setup import setup_logging
from longman_to_anki.scraper import (
    LDOCE_BASE_URL,
    create_http_client,
    fetch_ldoce_html,
    parse_ldoce_html,
)
from longman_to_anki.translator import TranslationService
from longman_to_anki.utils import build_ldoce_slug

logger = logging.getLogger(__name__)

DEFAULT_CONFIG_PATH = Path("ldoceonline_params.json")
DEFAULT_CACHE_DIR = Path("data/raw")


def _resolve_safe_output_path(root_dir: Path, filename: str) -> Path:
    """
    Resolve an output file inside ``root_dir`` and guard against path traversal.

    Args:
        root_dir: Intended output root directory.
        filename: Relative file name to place inside ``root_dir``.

    Returns:
        Path: Verified resolved target path inside ``root_dir``.

    Raises:
        ValueError: If the resolved target escapes ``root_dir``.

    """

    resolved_root = root_dir.resolve()
    resolved_target = (resolved_root / filename).resolve()
    resolved_target.relative_to(resolved_root)
    return resolved_target


def _deduplicate_word_urls(
    words: list[str],
    urls: list[str],
    seen_lower: set[str],
) -> list[tuple[str, str]]:
    """
    Filter ``(word, url)`` pairs case-insensitively while mutating ``seen_lower`` in order.

    Args:
        words: Candidate headwords or cross-reference expressions.
        urls: Corresponding LDOCE URLs.
        seen_lower: Mutable set tracking casefolded headwords already queued.

    Returns:
        list[tuple[str, str]]: Newly accepted ``(word, url)`` pairs.

    """

    accepted: list[tuple[str, str]] = []
    for raw_word, raw_url in zip(words, urls, strict=True):
        cleaned_word = raw_word.strip()
        if not cleaned_word:
            continue
        normalized_key = cleaned_word.casefold()
        if normalized_key in seen_lower:
            continue
        seen_lower.add(normalized_key)
        accepted.append((cleaned_word, raw_url))
    return accepted


def run_pipeline(
    config_path: Path | str = DEFAULT_CONFIG_PATH,
    *,
    output_dir: Path | None = None,
    cache_dir: Path | None = DEFAULT_CACHE_DIR,
    follow_cross_references: bool | None = None,
    dry_run: bool = False,
) -> tuple[Path, Path]:
    """
    Execute the full scraping, phonetic fallback, translation, and CSV export pipeline.

    Args:
        config_path: Path to the JSON configuration file.
        output_dir: Destination directory for ``words_*.csv`` and ``log_*.csv`` (defaults to CWD).
        cache_dir: Optional directory for MD5-keyed raw HTML cache files (``None`` disables cache).
        follow_cross_references: Optional override controlling whether cross-references are crawled.
        dry_run: When ``True``, log planned URLs and output paths without writing CSV files.

    Returns:
        tuple[Path, Path]: Paths to the generated (or planned, under ``dry_run``) words and log CSVs.

    """

    config = ScraperConfig.load_from_file(config_path)
    destination_root = (output_dir if output_dir is not None else Path.cwd()).resolve()
    should_follow_crossrefs = (
        config.follow_cross_references
        if follow_cross_references is None
        else follow_cross_references
    )

    file_timestamp = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
    words_file = _resolve_safe_output_path(destination_root, f"words_{file_timestamp}.csv")
    log_file = _resolve_safe_output_path(destination_root, f"log_{file_timestamp}.csv")

    seed_words = [word.strip() for word in config.words if word.strip()]
    seed_urls = [f"{LDOCE_BASE_URL}/dictionary/{build_ldoce_slug(word)}" for word in seed_words]

    seen_words: set[str] = set()
    scrape_queue = _deduplicate_word_urls(seed_words, seed_urls, seen_words)

    if dry_run:
        logger.info(
            "Dry run enabled: %d unique seed words queued; would write '%s' and '%s'.",
            len(scrape_queue),
            words_file,
            log_file,
        )
        for index, (queued_word, queued_url) in enumerate(scrape_queue, start=1):
            logger.info(
                "[DRY-RUN %d/%d] %s -> %s", index, len(scrape_queue), queued_word, queued_url
            )
        return words_file, log_file

    target_language = config.language_to_translate or "pt"
    resolved_api_key = config.resolve_openai_api_key() if config.flag_use_chatgpt else ""
    translator = TranslationService(
        api_key=resolved_api_key,
        target_lang=target_language,
    )

    word_translation_method = config.trans_word_method if config.language_to_translate else "None"
    example_translation_method = (
        (config.trans_examples_method or "None") if config.language_to_translate else "None"
    )
    chatgpt_example_fill_mode = config.fill_examples_chatgpt if config.flag_use_chatgpt else "None"

    credits = build_credits_string(
        tword=word_translation_method,
        texamp=example_translation_method,
        fexamp_gpt=chatgpt_example_fill_mode,
        use_phonetic=config.flag_fill_phonetic_transc,
    )

    all_anki_rows: list[list[str]] = []
    run_log_rows: list[list[Any]] = []

    with create_http_client() as http_client:
        cursor = 0
        while cursor < len(scrape_queue):
            current_word, current_url = scrape_queue[cursor]
            logger.info(
                "[%d/%d] Fetching '%s' (%s)",
                cursor + 1,
                len(scrape_queue),
                current_word,
                current_url,
            )

            html_content, from_cache = fetch_ldoce_html(
                current_url,
                client=http_client,
                cache_dir=cache_dir,
            )
            extracted_meanings, crossref_words, crossref_urls = parse_ldoce_html(
                html_content,
                current_word,
            )

            for meaning_record in extracted_meanings:
                phonetic = meaning_record["phonetic"]
                if not phonetic and config.flag_fill_phonetic_transc:
                    phonetic = f"/{eng_to_ipa.convert(current_word)}/"

                word_translation = ""
                if word_translation_method == "gtrans":
                    word_translation = translator.translate_google(current_word)
                elif word_translation_method == "chatgpt" and config.flag_use_chatgpt:
                    word_translation, _, _ = translator.translate_word_chatgpt(
                        current_word,
                        meaning_record["pos"],
                        meaning_record["pure_def"],
                        target_language,
                    )

                example_1 = meaning_record["example_1"]
                example_2 = meaning_record["example_2"]

                if chatgpt_example_fill_mode in {"phrases", "all"} and not example_1:
                    example_1, _, _ = translator.generate_phrase_chatgpt(
                        current_word,
                        meaning_record["def"],
                    )
                if chatgpt_example_fill_mode == "all" and not example_2:
                    example_2, _, _ = translator.generate_phrase_chatgpt(
                        current_word,
                        meaning_record["def"],
                    )

                example_1_translation = ""
                example_2_translation = ""
                if example_translation_method == "gtrans":
                    if example_1:
                        example_1_translation = translator.translate_google(example_1)
                    if example_2:
                        example_2_translation = translator.translate_google(example_2)
                elif example_translation_method == "chatgpt" and config.flag_use_chatgpt:
                    if example_1:
                        example_1_translation, _, _ = translator.translate_phrase_chatgpt(
                            example_1,
                            target_language,
                        )
                    if example_2:
                        example_2_translation, _, _ = translator.translate_phrase_chatgpt(
                            example_2,
                            target_language,
                        )

                anki_row = format_anki_row(
                    meaning_dict=meaning_record,
                    translation_word=word_translation,
                    phonetic_transcription=phonetic,
                    example_1=example_1,
                    example_1_trans=example_1_translation,
                    example_2=example_2,
                    example_2_trans=example_2_translation,
                    credits=credits,
                )
                all_anki_rows.append(anki_row)

            discovered_pairs = _deduplicate_word_urls(crossref_words, crossref_urls, seen_words)
            if should_follow_crossrefs and discovered_pairs:
                scrape_queue.extend(discovered_pairs)

            run_log_rows.append(
                [current_word, cursor + 1, len(extracted_meanings), 0, len(discovered_pairs)]
            )
            logger.info(
                "Extracted %d meanings for '%s' (%d unique cross-references%s).",
                len(extracted_meanings),
                current_word,
                len(discovered_pairs),
                ", queued" if (should_follow_crossrefs and discovered_pairs) else "",
            )

            cursor += 1
            if not from_cache and cursor < len(scrape_queue) and config.request_delay_seconds > 0:
                time.sleep(config.request_delay_seconds)

    export_to_csv([COLUMNS_NAMES, *all_anki_rows], words_file)
    export_to_csv([LOG_COLUMNS_NAMES, *run_log_rows], log_file)
    logger.info(
        "Exported %d flashcards to '%s' and %d log rows to '%s'.",
        len(all_anki_rows),
        words_file,
        len(run_log_rows),
        log_file,
    )
    return words_file, log_file


def build_argument_parser() -> argparse.ArgumentParser:
    """
    Construct the ``argparse`` CLI parser with default-value help formatting.

    Returns:
        argparse.ArgumentParser: Configured command-line argument parser.

    """

    parser = argparse.ArgumentParser(
        prog="longman-to-anki",
        description="Scrape Longman Dictionary Online (LDOCE) entries into Anki CSV flashcards.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "-c",
        "--config",
        type=Path,
        default=DEFAULT_CONFIG_PATH,
        help="Path to the JSON configuration file.",
    )
    parser.add_argument(
        "-o",
        "--output-dir",
        type=Path,
        default=Path(),
        help="Directory where words_*.csv and log_*.csv exports will be written.",
    )
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=DEFAULT_CACHE_DIR,
        help="Directory used to cache raw LDOCE HTML responses by MD5 URL hash.",
    )
    parser.add_argument(
        "--no-cache",
        action="store_true",
        help="Disable raw HTML disk caching and fetch all entries directly from LDOCE.",
    )
    parser.add_argument(
        "--follow-cross-references",
        action="store_true",
        default=None,
        help="Recursively queue LDOCE cross-references discovered during scraping.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate config and log planned URLs and output paths without scraping or writing files.",
    )
    parser.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        default="INFO",
        help="Minimum console logging severity.",
    )
    parser.add_argument(
        "--log-file",
        type=Path,
        default=None,
        help="Optional path for a rotating UTF-8 diagnostic log file.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """
    CLI entry point for ``longman-to-anki``.

    Args:
        argv: Optional list of CLI arguments (defaults to ``sys.argv[1:]``).

    Returns:
        int: Process exit code (``0`` on success, ``1`` on failure).

    """

    parser = build_argument_parser()
    args = parser.parse_args(argv)
    setup_logging(level=getattr(logging, args.log_level), log_file=args.log_file)

    effective_cache_dir = None if args.no_cache else args.cache_dir
    try:
        run_pipeline(
            config_path=args.config,
            output_dir=args.output_dir,
            cache_dir=effective_cache_dir,
            follow_cross_references=args.follow_cross_references,
            dry_run=args.dry_run,
        )
    except (
        FileNotFoundError,
        json.JSONDecodeError,
        TypeError,
        ValueError,
        httpx.HTTPError,
        OSError,
    ) as exc:
        logger.error("Pipeline execution failed: %s", exc)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
