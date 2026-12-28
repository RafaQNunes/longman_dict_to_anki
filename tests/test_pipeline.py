"""
Unit tests for HTTP fetching, MD5 raw HTML caching, ``Decimal`` token costs, and CLI flows.

Uses ``httpx.MockTransport`` and ``tmp_path`` so tests run deterministically offline
without hitting external servers.

"""

from __future__ import annotations

import csv
import json
from decimal import Decimal
from pathlib import Path

import httpx

from longman_to_anki.cli import main, run_pipeline
from longman_to_anki.scraper import cache_key_for_url, fetch_ldoce_html
from longman_to_anki.translator import ZERO_USD, TranslationService, _calculate_token_cost_usd

MOCK_SET_HTML = """
<span class="dictentry">
    <span class="dictlink">
        <span class="ldoceEntry Entry">
            <span class="Head">
                <span class="PronCodes">/set/</span>
                <span class="POS">verb</span>
            </span>
            <span class="Sense">
                <span class="DEF">to put something in a particular place</span>
                <span class="EXAMPLE">She set the cup on the desk.</span>
            </span>
            <span class="Tail">
                <span class="Crossref">
                    <a class="crossRef" title="set up" href="/dictionary/set-up">set up</a>
                </span>
            </span>
        </span>
    </span>
</span>
"""


def test_fetch_ldoce_html_caches_response_and_reuses_cache(tmp_path: Path) -> None:
    """
    Verify ``fetch_ldoce_html`` writes raw HTML by MD5 key and serves subsequent reads offline.

    Args:
        tmp_path: Temporary pytest directory fixture.

    """

    call_count = 0

    def handler(request: httpx.Request) -> httpx.Response:
        """
        Return mocked LDOCE HTML while counting network calls.

        Args:
            request: Incoming ``httpx.Request``.

        Returns:
            httpx.Response: Synthetic 200 OK HTML response.

        """

        nonlocal call_count
        call_count += 1
        return httpx.Response(200, text=MOCK_SET_HTML, request=request)

    url = "https://www.ldoceonline.com/dictionary/set"
    cache_dir = tmp_path / "raw"

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        html_first, from_cache_first = fetch_ldoce_html(url, client=client, cache_dir=cache_dir)
        html_second, from_cache_second = fetch_ldoce_html(url, client=client, cache_dir=cache_dir)

    assert call_count == 1
    assert from_cache_first is False
    assert from_cache_second is True
    assert html_first == MOCK_SET_HTML
    assert html_second == MOCK_SET_HTML
    expected_cache_file = cache_dir / f"{cache_key_for_url(url)}.html"
    assert expected_cache_file.is_file()


def test_fetch_ldoce_html_handles_404_and_spellcheck_gracefully() -> None:
    """
    Verify HTTP 404 and ``/spellcheck/`` redirects return empty HTML instead of crashing.

    """

    def handler(request: httpx.Request) -> httpx.Response:
        """
        Simulate a 404 for ``unknown`` and a spellcheck page for ``typo``.

        Args:
            request: Incoming ``httpx.Request``.

        Returns:
            httpx.Response: Synthetic 404 or spellcheck response.

        """

        url_text = str(request.url)
        if "unknown" in url_text:
            return httpx.Response(404, text="Not Found", request=request)
        if "/dictionary/typo" in url_text:
            return httpx.Response(
                302,
                headers={"Location": "https://www.ldoceonline.com/spellcheck/english/?q=typo"},
                request=request,
            )
        return httpx.Response(200, text="Did you mean?", request=request)

    with httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True) as client:
        html_404, cached_404 = fetch_ldoce_html(
            "https://www.ldoceonline.com/dictionary/unknown",
            client=client,
        )
        html_spell, cached_spell = fetch_ldoce_html(
            "https://www.ldoceonline.com/dictionary/typo",
            client=client,
        )

    assert html_404 == ""
    assert cached_404 is False
    assert html_spell == ""
    assert cached_spell is False


def test_calculate_token_cost_uses_exact_decimal() -> None:
    """
    Verify OpenAI token pricing uses ``Decimal`` arithmetic rather than ``float``.

    """

    cost = _calculate_token_cost_usd(1500)
    assert isinstance(cost, Decimal)
    assert cost == Decimal("0.0030000000")
    assert _calculate_token_cost_usd(0) == ZERO_USD

    service = TranslationService(api_key="", target_lang="pt")
    text, tokens, zero_cost = service.translate_word_chatgpt("set", "verb", "put", "pt")
    assert text == ""
    assert tokens == 0
    assert isinstance(zero_cost, Decimal)
    assert zero_cost == ZERO_USD


def test_cli_dry_run_does_not_write_exports(tmp_path: Path) -> None:
    """
    Verify ``--dry-run`` validates config and exits with ``0`` without creating CSV files.

    Args:
        tmp_path: Temporary pytest directory fixture.

    """

    config_file = tmp_path / "params.json"
    output_dir = tmp_path / "exports"
    output_dir.mkdir()
    config_file.write_text(
        json.dumps(
            {
                "language_to_translate": "pt",
                "trans_word_method": "None",
                "trans_examples_method": "None",
                "words": ["set", "SET", "run"],
            }
        ),
        encoding="utf-8",
    )

    exit_code = main(
        [
            "--config",
            str(config_file),
            "--output-dir",
            str(output_dir),
            "--dry-run",
        ]
    )
    assert exit_code == 0
    assert list(output_dir.glob("*.csv")) == []


def test_run_pipeline_reads_from_cache_without_following_crossrefs(
    tmp_path: Path,
) -> None:
    """
    Verify ``run_pipeline`` exports Anki cards from cached HTML without crawling cross-refs.

    Args:
        tmp_path: Temporary pytest directory fixture.

    """

    cache_dir = tmp_path / "cache"
    cache_dir.mkdir()
    set_url = "https://www.ldoceonline.com/dictionary/set"
    (cache_dir / f"{cache_key_for_url(set_url)}.html").write_text(
        MOCK_SET_HTML,
        encoding="utf-8",
    )

    config_file = tmp_path / "params.json"
    config_file.write_text(
        json.dumps(
            {
                "language_to_translate": "pt",
                "flag_use_chatgpt": False,
                "trans_word_method": "None",
                "trans_examples_method": "None",
                "follow_cross_references": False,
                "request_delay_seconds": 0,
                "words": ["set"],
            }
        ),
        encoding="utf-8",
    )

    output_dir = tmp_path / "out"
    words_csv, log_csv = run_pipeline(
        config_path=config_file,
        output_dir=output_dir,
        cache_dir=cache_dir,
    )

    assert words_csv.is_file()
    assert log_csv.is_file()

    with words_csv.open(encoding="utf-8", newline="") as handle:
        words_rows = list(csv.reader(handle, delimiter=";"))
    with log_csv.open(encoding="utf-8", newline="") as handle:
        log_rows = list(csv.reader(handle, delimiter=";"))

    assert len(words_rows) == 2
    assert words_rows[1][:6] == ["set__01__verb", "to set", "set", "", "verb", "/set/"]
    assert len(log_rows) == 2
    assert log_rows[1] == ["set", "1", "1", "0", "1"]


def test_cli_returns_nonzero_on_missing_config(tmp_path: Path) -> None:
    """
    Verify ``cli.main`` returns exit code ``1`` when the configuration file is missing.

    Args:
        tmp_path: Temporary pytest directory fixture.

    """

    missing_path = tmp_path / "does_not_exist.json"
    assert main(["--config", str(missing_path)]) == 1
