"""
Unit tests for LDOCE HTML parsing and Anki CSV row/credits formatting.

Covers single senses, subsenses, signposts, topics, run-on derivatives, proper-noun
capitalization preservation, duplicate example deduplication, and whole-word
cross-reference filtering.

"""

from __future__ import annotations

from pathlib import Path

from longman_to_anki.exporter import build_credits_string, export_to_csv, format_anki_row
from longman_to_anki.scraper import parse_ldoce_html

SAMPLE_HTML = """
<span class="dictentry">
    <span class="dictlink">
        <span class="ldoceEntry Entry">
            <span class="Head">
                <span class="PronCodes">/test_pron/</span>
                <span class="POS">noun</span>
                <span class="GRAM">[countable]</span>
            </span>
            <span class="Sense">
                <span class="DEF">A procedure intended to establish the quality.</span>
                <span class="EXAMPLE">This is an example test sentence.</span>
            </span>
        </span>
    </span>
</span>
"""

COMPLEX_POLYSEMOUS_HTML = """
<span class="dictentry">
    <span class="dictlink">
        <span class="ldoceEntry Entry">
            <span class="Head">
                <span class="PronCodes">/set/</span>
                <a class="topic" href="/topic/music">Music topic</a>
                <span class="POS">verb</span>
                <span class="Inflections">(past tense set)</span>
                <span class="GRAM">[transitive]</span>
            </span>
            <span class="Sense">
                <span class="SIGNPOST">put in place</span>
                <span class="Subsense">
                    <span class="sensenum span">a)</span>
                    <span class="DEF">to put something in a particular place in Dublin</span>
                    <span class="SYN">SYN place</span>
                </span>
                <span class="Subsense">
                    <span class="sensenum span">b)</span>
                    <span class="GEO">British English</span>
                    <span class="DEF">to arrange plates on a table</span>
                </span>
                <span class="EXAMPLE">He had a strong Irish accent when I met him in Hawaii.</span>
                <span class="EXAMPLE">He had a strong Irish accent when I met him in Hawaii.</span>
                <span class="EXAMPLE">She set the tray down on the table.</span>
            </span>
            <span class="Sense">
                <span class="Crossref">
                    <a class="crossRef" title="set up" href="/dictionary/set-up">set up</a>
                </span>
            </span>
            <span class="Tail">
                <span class="Crossref">
                    <a class="crossRef" title="upset" href="/dictionary/upset">upset</a>
                    <a class="crossRef" title="set off" href="/dictionary/set-off">set off</a>
                </span>
                <span class="RunOn">
                    <span class="POS">noun</span>
                    <span class="DERIV">setter</span>
                </span>
            </span>
        </span>
    </span>
</span>
"""


def test_parse_ldoce_html() -> None:
    """
    Verify basic single-sense LDOCE HTML parsing extracts POS, IPA, definition, and example.

    """

    meanings, ret_words, ret_urls = parse_ldoce_html(SAMPLE_HTML, "test")
    assert len(meanings) == 1
    assert ret_words == []
    assert ret_urls == []

    first_meaning = meanings[0]
    assert first_meaning["pos"] == "noun"
    assert first_meaning["phonetic"] == "/test_pron/"
    assert "procedure intended" in first_meaning["def"]
    assert first_meaning["example_1"] == "This is an example test sentence."


def test_parse_ldoce_html_subsenses_proper_nouns_and_crossrefs() -> None:
    """
    Verify subsenses, topics, proper-noun casing, duplicate example filtering, and cross-refs.

    """

    meanings, ret_words, ret_urls = parse_ldoce_html(COMPLEX_POLYSEMOUS_HTML, "set")
    assert len(meanings) == 1
    record = meanings[0]

    assert record["pos"] == "verb"
    assert "[PUT IN PLACE]" in record["def"]
    assert "a) To put something in a particular place in Dublin. (SYN place)" in record["def"]
    assert "b) [British English] To arrange plates on a table." in record["def"]
    assert "— [noun] setter" in record["def"]

    assert record["example_1"] == "He had a strong Irish accent when I met him in Hawaii."
    assert record["example_2"] == "She set the tray down on the table."

    assert "music" in record["tag"]
    assert "British" in record["tag"]

    assert ret_words == ["set off", "set up"]
    assert ret_urls == [
        "https://www.ldoceonline.com/dictionary/set-off",
        "https://www.ldoceonline.com/dictionary/set-up",
    ]


def test_format_anki_row() -> None:
    """
    Verify ``format_anki_row`` produces the 16-column Anki flashcard layout.

    """

    meaning = {
        "word": "test",
        "m_id": 1,
        "pos": "noun",
        "def": "A procedure intended to establish the quality.",
        "tag": "English noun countable noun",
    }
    credits = build_credits_string(
        tword="gtrans",
        texamp="gtrans",
        fexamp_gpt="None",
        use_phonetic=True,
        dt_str="Jan 01, 2026",
    )
    row = format_anki_row(
        meaning_dict=meaning,
        translation_word="teste",
        phonetic_transcription="/test/",
        example_1="This is a test.",
        example_1_trans="Isto é um teste.",
        example_2="",
        example_2_trans="",
        credits=credits,
    )

    assert len(row) == 16
    assert row[0] == "test__01__noun"
    assert row[1] == "test"
    assert row[2] == "test"
    assert row[3] == "teste"
    assert row[4] == "noun"
    assert row[5] == "/test/"
    assert row[7] == "This is a test."
    assert row[8] == "Isto é um teste."
    assert "Jan 01, 2026" in row[14]
    assert row[15] == "English noun countable"


def test_export_to_csv_escapes_quotes_and_uses_semicolons(tmp_path: Path) -> None:
    """
    Verify ``export_to_csv`` writes semicolon-delimited UTF-8 rows with doubled quotes.

    Args:
        tmp_path: Temporary pytest directory fixture.

    """

    csv_path = tmp_path / "cards.csv"
    written_path = export_to_csv([["ID", "Phrase"], ["run__01__verb", 'Say "hello"']], csv_path)
    assert written_path == csv_path
    content = csv_path.read_text(encoding="utf-8")
    assert content == '"ID";"Phrase"\n"run__01__verb";"Say ""hello"""\n'


def test_parse_ldoce_html_filters_numeric_geo_and_extracts_amequiv_and_lexunit() -> None:
    """
    Verify corrupted numeric ``GEO`` placeholders are ignored while ``AMEQUIV`` and ``LEXUNIT`` parse.

    """

    quirky_html = """
    <span class="dictentry">
        <span class="dictlink">
            <span class="ldoceEntry Entry">
                <span class="Head"><span class="PronCodes">/lid/</span><span class="POS">noun</span></span>
                <span class="Sense">
                    <span class="GEO">000000</span>
                    <span class="LEXUNIT">on a lead</span>
                    <span class="DEF">a long thin piece of leather attached to a dog's collar</span>
                    <span class="AMEQUIV">AmE leash</span>
                </span>
            </span>
        </span>
    </span>
    """
    meanings, _, _ = parse_ldoce_html(quirky_html, "lead")
    assert len(meanings) == 1
    record = meanings[0]
    assert "000000" not in record["def"]
    assert "000000" not in record["tag"]
    assert "(on a lead)" in record["def"]
    assert "(AmE leash)" in record["def"]
