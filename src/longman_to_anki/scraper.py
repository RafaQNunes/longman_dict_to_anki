"""
Longman Dictionary Online (LDOCE) HTTP fetcher, disk cache, and HTML parser.

Separates raw HTML fetching and MD5-keyed disk caching from BeautifulSoup DOM
parsing, with exponential backoff retries and graceful handling of missing entries.

"""

from __future__ import annotations

import hashlib
import logging
import re
import secrets
import time
from pathlib import Path
from typing import TypedDict

import httpx
from bs4 import BeautifulSoup, Tag

from longman_to_anki.utils import capitalize_first_character, normalize_scraped_text

logger = logging.getLogger(__name__)

LDOCE_BASE_URL = "https://www.ldoceonline.com"
DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)
RETRYABLE_STATUS_CODES = frozenset({429, 500, 502, 503, 504})
GRAMMAR_STOPWORDS = frozenset({"always", "+", "adverb/preposition", "linking verb", "]", "["})
LIST_GRAM_DEL = list(GRAMMAR_STOPWORDS)


MeaningRecord = TypedDict(
    "MeaningRecord",
    {
        "m_id": int,
        "word": str,
        "pos": str,
        "phonetic": str,
        "def": str,
        "pure_def": str,
        "example_1": str,
        "example_2": str,
        "tag": str,
    },
)


def cache_key_for_url(url: str) -> str:
    """
    Compute a deterministic non-security MD5 cache key for an LDOCE URL.

    Args:
        url: Canonical target URL.

    Returns:
        str: Lowercase hexadecimal MD5 digest.

    """

    return hashlib.md5(url.encode("utf-8"), usedforsecurity=False).hexdigest()


def create_http_client(
    timeout_seconds: float = 15.0,
    connect_timeout_seconds: float = 5.0,
) -> httpx.Client:
    """
    Create a configured ``httpx.Client`` for LDOCE scraping with explicit timeouts.

    Args:
        timeout_seconds: Overall read/write timeout in seconds.
        connect_timeout_seconds: TCP/TLS connection timeout in seconds.

    Returns:
        httpx.Client: Reusable HTTP client with redirect following and browser User-Agent.

    """

    timeout = httpx.Timeout(timeout_seconds, connect=connect_timeout_seconds)
    return httpx.Client(
        timeout=timeout,
        follow_redirects=True,
        headers={
            "User-Agent": DEFAULT_USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        },
    )


def _compute_backoff_delay(
    attempt: int,
    base_backoff_seconds: float,
    retry_after_header: str | None = None,
) -> float:
    """
    Compute exponential backoff delay with cryptographic jitter, honoring ``Retry-After``.

    Args:
        attempt: Zero-based retry attempt index.
        base_backoff_seconds: Initial backoff duration in seconds.
        retry_after_header: Optional ``Retry-After`` HTTP response header value.

    Returns:
        float: Delay in seconds capped at 60 seconds.

    """

    if retry_after_header is not None:
        try:
            parsed_retry_after = float(retry_after_header.strip())
            if parsed_retry_after >= 0:
                return min(60.0, parsed_retry_after)
        except ValueError:
            pass

    jitter_factor = 0.5 + (secrets.randbelow(1001) / 1000.0)
    return min(60.0, base_backoff_seconds * (2**attempt)) * jitter_factor


def _write_cache_atomically(cache_file: Path, html_content: str) -> None:
    """
    Write raw HTML to the cache directory atomically via a temporary sibling file.

    Args:
        cache_file: Destination HTML cache path.
        html_content: Raw UTF-8 HTML payload.

    """

    cache_file.parent.mkdir(parents=True, exist_ok=True)
    temp_file = cache_file.with_suffix(".html.tmp")
    temp_file.write_text(html_content, encoding="utf-8")
    temp_file.replace(cache_file)


def fetch_ldoce_html(
    url: str,
    *,
    client: httpx.Client | None = None,
    cache_dir: Path | None = None,
    max_attempts: int = 3,
    base_backoff_seconds: float = 1.0,
) -> tuple[str, bool]:
    """
    Fetch raw LDOCE HTML from disk cache if present, otherwise via HTTP with retries.

    Gracefully returns an empty HTML payload when LDOCE responds with HTTP 404 or
    redirects to its ``/spellcheck/`` page for unknown words.

    Args:
        url: Target LDOCE entry URL.
        client: Optional shared ``httpx.Client`` instance.
        cache_dir: Optional directory for MD5-keyed raw HTML cache files.
        max_attempts: Maximum HTTP attempts before raising on persistent failures.
        base_backoff_seconds: Initial exponential backoff delay in seconds.

    Returns:
        tuple[str, bool]: Pair of ``(html_content, from_cache)``.

    Raises:
        httpx.HTTPStatusError: On non-404 HTTP error responses after exhausting retries.
        httpx.TransportError: On network transport errors after exhausting retries.

    """

    cache_file: Path | None = None
    if cache_dir is not None:
        cache_file = cache_dir / f"{cache_key_for_url(url)}.html"
        if cache_file.is_file():
            logger.debug("Cache hit for URL %s (%s)", url, cache_file.name)
            return cache_file.read_text(encoding="utf-8"), True

    owns_client = client is None
    active_client = client if client is not None else create_http_client()

    try:
        for attempt in range(max_attempts):
            try:
                response = active_client.get(url)
            except httpx.TransportError as exc:
                if attempt + 1 >= max_attempts:
                    logger.error("Network transport failure fetching %s: %s", url, exc)
                    raise
                delay = _compute_backoff_delay(attempt, base_backoff_seconds)
                logger.warning(
                    "Transient network error for %s (attempt %d/%d); retrying in %.2fs: %s",
                    url,
                    attempt + 1,
                    max_attempts,
                    delay,
                    exc,
                )
                time.sleep(delay)
                continue

            final_url = str(response.url)
            if response.status_code == 404 or "/spellcheck/" in final_url:
                logger.warning("LDOCE entry not found for %s (final URL: %s)", url, final_url)
                return "", False

            if response.status_code in RETRYABLE_STATUS_CODES and attempt + 1 < max_attempts:
                delay = _compute_backoff_delay(
                    attempt,
                    base_backoff_seconds,
                    response.headers.get("Retry-After"),
                )
                logger.warning(
                    "Retryable HTTP %d for %s (attempt %d/%d); retrying in %.2fs",
                    response.status_code,
                    url,
                    attempt + 1,
                    max_attempts,
                    delay,
                )
                time.sleep(delay)
                continue

            response.raise_for_status()
            html_text = response.text
            if cache_file is not None and html_text:
                _write_cache_atomically(cache_file, html_text)
            return html_text, False
    finally:
        if owns_client:
            active_client.close()

    return "", False


def _extract_grammar_tokens(grammar_tag: Tag) -> tuple[str, str]:
    """
    Extract cleaned Anki grammar tags and display bracketed grammar text from a ``GRAM`` span.

    Args:
        grammar_tag: BeautifulSoup ``Tag`` representing ``<span class="GRAM">``.

    Returns:
        tuple[str, str]: Pair of ``(space_separated_anki_tags, formatted_display_prefix)``.

    """

    raw_grammar = normalize_scraped_text(grammar_tag.get_text())
    cleaned_words = [
        token
        for token in raw_grammar.replace("]", "").replace("[", "").replace(",", " ").split()
        if token not in GRAMMAR_STOPWORDS
    ]
    display_prefix = f"{raw_grammar} " if raw_grammar else ""
    return " ".join(cleaned_words), display_prefix


def _matches_whole_word(query_word: str, candidate_text: str) -> bool:
    """
    Check whether ``query_word`` appears as a whole word/phrase inside ``candidate_text``.

    Prevents short headwords like ``"set"`` or ``"go"`` from matching unrelated
    substrings like ``"upset"`` or ``"category"``.

    Args:
        query_word: Target headword or expression.
        candidate_text: Cross-reference anchor text.

    Returns:
        bool: ``True`` if ``query_word`` occurs on word boundaries in ``candidate_text``.

    """

    stripped_word = query_word.strip()
    if not stripped_word:
        return False
    pattern = rf"(?<![A-Za-z0-9]){re.escape(stripped_word)}(?![A-Za-z0-9])"
    return re.search(pattern, candidate_text, flags=re.IGNORECASE) is not None


def _collect_cross_reference(
    anchor_tag: Tag,
    word: str,
    return_words: list[str],
    return_urls: list[str],
) -> None:
    """
    Extract a valid LDOCE cross-reference word and absolute URL from a ``crossRef`` anchor.

    Args:
        anchor_tag: BeautifulSoup ``<a class="crossRef">`` tag.
        word: Current headword used to filter relevant cross-references.
        return_words: Accumulator list for discovered cross-reference titles.
        return_urls: Accumulator list for discovered cross-reference URLs.

    """

    anchor_text = normalize_scraped_text(anchor_tag.get_text())
    if not anchor_text or not _matches_whole_word(word, anchor_text):
        return

    raw_title = anchor_tag.get("title")
    raw_href = anchor_tag.get("href")
    if not isinstance(raw_title, str) or not isinstance(raw_href, str):
        return

    cleaned_title = normalize_scraped_text(raw_title)
    cleaned_href = raw_href.strip()
    if not cleaned_title or not cleaned_href or cleaned_href.startswith("#"):
        return

    full_url = (
        cleaned_href
        if cleaned_href.startswith("http")
        else f"{LDOCE_BASE_URL}/{cleaned_href.lstrip('/')}"
    )
    return_words.append(cleaned_title)
    return_urls.append(full_url)


def _format_definition_clause(
    container: Tag,
    *,
    include_sense_number: bool,
) -> tuple[str, str]:
    """
    Format a single ``Sense`` or ``Subsense`` definition clause and collect extra Anki tags.

    Args:
        container: BeautifulSoup ``Sense`` or ``Subsense`` tag.
        include_sense_number: Whether to prefix sub-sense letters such as ``"a) "``.

    Returns:
        tuple[str, str]: Pair of ``(formatted_definition_clause, extra_tag_tokens)``.

    """

    extra_tags: list[str] = []

    sense_number_prefix = ""
    if include_sense_number:
        number_tag = container.find("span", attrs={"class": "sensenum span"})
        if isinstance(number_tag, Tag):
            number_text = normalize_scraped_text(number_tag.get_text())
            if number_text:
                sense_number_prefix = f"{number_text} "

    lexunit_prefix = ""
    lexunit_tag = container.find("span", attrs={"class": "LEXUNIT"}, recursive=False)
    if isinstance(lexunit_tag, Tag):
        lexunit_text = normalize_scraped_text(lexunit_tag.get_text())
        if lexunit_text:
            lexunit_prefix = f"({lexunit_text}) "

    definition_tag = container.find("span", attrs={"class": "DEF"})
    raw_definition = definition_tag.get_text() if isinstance(definition_tag, Tag) else ""
    formatted_definition = capitalize_first_character(raw_definition).rstrip(".")

    grammar_prefix = ""
    grammar_tag = container.find("span", attrs={"class": "GRAM"})
    if isinstance(grammar_tag, Tag):
        grammar_tokens, grammar_prefix = _extract_grammar_tokens(grammar_tag)
        if grammar_tokens:
            extra_tags.append(grammar_tokens)

    synonym_tag = (
        container.find("span", attrs={"class": "BREQUIV"})
        or container.find("span", attrs={"class": "AMEQUIV"})
        or container.find("span", attrs={"class": "SYN"})
    )
    synonym_suffix = ""
    if isinstance(synonym_tag, Tag):
        synonym_text = normalize_scraped_text(synonym_tag.get_text())
        if synonym_text:
            synonym_suffix = f" ({synonym_text})"

    geography_prefix = ""
    geography_tag = container.find("span", attrs={"class": "GEO"})
    if isinstance(geography_tag, Tag):
        geography_raw = normalize_scraped_text(geography_tag.get_text())
        if geography_raw and any(char.isalpha() for char in geography_raw):
            geography_tag_token = geography_raw.lower().replace("english", "").strip().capitalize()
            if geography_tag_token:
                extra_tags.append(geography_tag_token)
            geography_prefix = f"[{geography_raw}] "

    clause = (
        f"{sense_number_prefix}{grammar_prefix}{geography_prefix}{lexunit_prefix}"
        f"{formatted_definition}.{synonym_suffix}"
    )
    return clause, " ".join(extra_tags)


def _extract_distinct_examples(
    sense_tag: Tag, dictentry_tag: Tag, sense_count: int
) -> tuple[str, str]:
    """
    Extract up to two distinct example sentences for a sense, including corpus fallbacks.

    Args:
        sense_tag: Active ``<span class="Sense">`` element.
        dictentry_tag: Enclosing ``<span class="dictentry">`` element for single-sense assets.
        sense_count: Number of non-crossref senses in the current entry.

    Returns:
        tuple[str, str]: Pair of ``(example_1, example_2)``, using empty strings when absent.

    """

    collected_examples: list[str] = []
    seen_normalized: set[str] = set()

    for example_tag in sense_tag.find_all("span", attrs={"class": "EXAMPLE"}):
        formatted_example = capitalize_first_character(example_tag.get_text())
        comparison_key = formatted_example.casefold()
        if formatted_example and comparison_key not in seen_normalized:
            seen_normalized.add(comparison_key)
            collected_examples.append(formatted_example)
            if len(collected_examples) >= 2:
                return collected_examples[0], collected_examples[1]

    if sense_count == 1 and len(collected_examples) < 2:
        for asset_tag in dictentry_tag.find_all("span", attrs={"class": "assetlink"}):
            for corpus_tag in asset_tag.find_all("span", attrs={"class": "cexa1g1 exa"}):
                cleaned_corpus = normalize_scraped_text(corpus_tag.get_text().replace("•", " "))
                formatted_corpus = capitalize_first_character(cleaned_corpus)
                comparison_key = formatted_corpus.casefold()
                if formatted_corpus and comparison_key not in seen_normalized:
                    seen_normalized.add(comparison_key)
                    collected_examples.append(formatted_corpus)
                    if len(collected_examples) >= 2:
                        return collected_examples[0], collected_examples[1]

    first_example = collected_examples[0] if len(collected_examples) >= 1 else ""
    second_example = collected_examples[1] if len(collected_examples) >= 2 else ""
    return first_example, second_example


def parse_ldoce_html(
    html_content: str,
    word: str,
) -> tuple[list[MeaningRecord], list[str], list[str]]:
    """
    Parse an LDOCE HTML document into structured meanings and related cross-references.

    Args:
        html_content: Raw HTML markup of an LDOCE dictionary page.
        word: Headword or expression associated with the page.

    Returns:
        tuple[list[MeaningRecord], list[str], list[str]]: Extracted sense dictionaries,
        cross-referenced expression titles, and corresponding LDOCE URLs.

    """

    if not html_content.strip():
        return [], [], []

    soup = BeautifulSoup(html_content, "html.parser")
    meanings: list[MeaningRecord] = []
    return_words: list[str] = []
    return_urls: list[str] = []

    meaning_counter = 0
    phonetic_transcription = ""

    dictentries = [
        entry
        for entry in soup.find_all("span", attrs={"class": "dictentry"})
        if isinstance(entry, Tag)
    ]
    dictentry_count = len(dictentries)

    for dictentry in dictentries:
        dictlink = dictentry.find("span", {"class": "dictlink"})
        if not isinstance(dictlink, Tag):
            continue

        entry_subclass: str | None = None
        if dictlink.find("span", {"class": "ldoceEntry Entry"}):
            entry_subclass = "ldoceEntry Entry"
        elif dictentry_count == 1 and dictlink.find("span", {"class": "bussdictEntry Entry"}):
            entry_subclass = "bussdictEntry Entry"
        else:
            continue

        dict_content = dictlink.find("span", {"class": entry_subclass})
        if not isinstance(dict_content, Tag):
            continue

        pron_tag = dict_content.find("span", {"class": "PronCodes"})
        if isinstance(pron_tag, Tag):
            extracted_pron = normalize_scraped_text(pron_tag.get_text())
            if extracted_pron:
                phonetic_transcription = extracted_pron

        topic_tag = dict_content.find("a", {"class": "topic"})
        topic_str = ""
        if isinstance(topic_tag, Tag):
            topic_str = (
                normalize_scraped_text(topic_tag.get_text()).lower().replace("topic", "").strip()
            )

        pos_tag = dict_content.find("span", {"class": "POS"})
        pos_str = (
            normalize_scraped_text(pos_tag.get_text())
            if isinstance(pos_tag, Tag) and normalize_scraped_text(pos_tag.get_text())
            else "expression"
        )

        inflections_tag = dict_content.find("span", {"class": "Inflections"})
        inflections_str = (
            normalize_scraped_text(inflections_tag.get_text())
            if isinstance(inflections_tag, Tag)
            else ""
        )

        head_tag = dict_content.find("span", attrs={"class": "Head"})
        head_grammar_tags = ""
        head_grammar_display = ""
        if isinstance(head_tag, Tag):
            head_gram_tag = head_tag.find("span", attrs={"class": "GRAM"})
            if isinstance(head_gram_tag, Tag):
                head_grammar_tags, head_grammar_display = _extract_grammar_tokens(head_gram_tag)

        header_str = " ".join(
            part for part in (pos_str, inflections_str, head_grammar_display.strip()) if part
        )

        runon_lines: list[str] = []
        for tail_tag in dict_content.find_all("span", attrs={"class": "Tail"}):
            if not isinstance(tail_tag, Tag):
                continue
            crossref_container = tail_tag.find("span", attrs={"class": "Crossref"})
            if isinstance(crossref_container, Tag):
                for cross_anchor in crossref_container.find_all("a", attrs={"class": "crossRef"}):
                    if isinstance(cross_anchor, Tag):
                        _collect_cross_reference(cross_anchor, word, return_words, return_urls)

            for runon_tag in tail_tag.find_all("span", attrs={"class": "RunOn"}):
                if not isinstance(runon_tag, Tag):
                    continue
                deriv_tag = runon_tag.find("span", attrs={"class": "DERIV"})
                deriv_text = (
                    normalize_scraped_text(deriv_tag.get_text())
                    if isinstance(deriv_tag, Tag)
                    else ""
                )
                runon_pos_tag = runon_tag.find("span", attrs={"class": "POS"})
                runon_pos_text = (
                    normalize_scraped_text(runon_pos_tag.get_text())
                    if isinstance(runon_pos_tag, Tag)
                    else ""
                )
                if deriv_text or runon_pos_text:
                    runon_lines.append(f"— [{runon_pos_text}] {deriv_text}".strip())

        runon_suffix = ("\n" + "\n".join(runon_lines)) if runon_lines else ""

        senses = [
            sense
            for sense in dict_content.find_all("span", attrs={"class": "Sense"})
            if isinstance(sense, Tag)
        ]
        non_crossref_sense_count = sum(
            1 for sense in senses if not sense.find("span", attrs={"class": "Crossref"})
        )

        for sense in senses:
            tag_parts = [
                part for part in ("English", pos_str, head_grammar_tags, topic_str) if part
            ]

            sense_crossref = sense.find("span", attrs={"class": "Crossref"})
            if isinstance(sense_crossref, Tag):
                cross_anchor = sense.find("a", attrs={"class": "crossRef"})
                if isinstance(cross_anchor, Tag):
                    _collect_cross_reference(cross_anchor, word, return_words, return_urls)

            if not sense.find("span", attrs={"class": "DEF"}):
                continue

            meaning_counter += 1

            signpost_tag = sense.find("span", attrs={"class": "SIGNPOST"})
            signpost_block = ""
            if isinstance(signpost_tag, Tag):
                signpost_value = normalize_scraped_text(signpost_tag.get_text()).upper()
                if signpost_value:
                    signpost_words = signpost_value.replace("/", " ").split()
                    if len(signpost_words) < 3:
                        tag_parts.append(" ".join(signpost_words))
                    signpost_block = f"\n[{signpost_value}]"

            subsenses = [
                sub
                for sub in sense.find_all("span", attrs={"class": "Subsense"})
                if isinstance(sub, Tag)
            ]
            clauses: list[str] = []
            if subsenses:
                for subsense in subsenses:
                    if not subsense.find("span", attrs={"class": "DEF"}):
                        continue
                    clause_text, extra_tags = _format_definition_clause(
                        subsense,
                        include_sense_number=True,
                    )
                    clauses.append(clause_text)
                    if extra_tags:
                        tag_parts.append(extra_tags)
            else:
                clause_text, extra_tags = _format_definition_clause(
                    sense,
                    include_sense_number=False,
                )
                clauses.append(clause_text)
                if extra_tags:
                    tag_parts.append(extra_tags)

            joined_clauses = ";\n".join(clauses)
            pure_definition = "; ".join(clauses)
            full_definition = f"{header_str}{signpost_block}\n{joined_clauses}{runon_suffix}"

            example_1, example_2 = _extract_distinct_examples(
                sense,
                dictentry,
                non_crossref_sense_count,
            )

            record: MeaningRecord = {
                "m_id": meaning_counter,
                "word": word,
                "pos": pos_str,
                "phonetic": phonetic_transcription,
                "def": full_definition,
                "pure_def": pure_definition,
                "example_1": example_1,
                "example_2": example_2,
                "tag": " ".join(tag_parts).strip(),
            }
            meanings.append(record)

    return meanings, return_words, return_urls


def fetch_word_meanings(
    word: str,
    url: str,
    *,
    client: httpx.Client | None = None,
    cache_dir: Path | None = None,
) -> tuple[list[MeaningRecord], list[str], list[str]]:
    """
    Fetch an LDOCE entry (with optional disk caching) and parse all dictionary senses.

    Args:
        word: Headword or expression being looked up.
        url: Target LDOCE entry URL.
        client: Optional reusable ``httpx.Client`` instance.
        cache_dir: Optional directory for MD5-keyed raw HTML cache files.

    Returns:
        tuple[list[MeaningRecord], list[str], list[str]]: Extracted sense records,
        related cross-reference words, and cross-reference URLs.

    """

    html_content, _ = fetch_ldoce_html(url, client=client, cache_dir=cache_dir)
    return parse_ldoce_html(html_content, word)
