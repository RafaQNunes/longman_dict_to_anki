from longman_to_anki.scraper import parse_ldoce_html
from longman_to_anki.exporter import format_anki_row, build_credits_string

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


def test_parse_ldoce_html():
    meanings, ret_words, ret_urls = parse_ldoce_html(SAMPLE_HTML, "test")
    assert len(meanings) == 1
    m = meanings[0]
    assert m["pos"] == "noun"
    assert m["phonetic"] == "/test_pron/"
    assert "procedure intended" in m["def"]
    assert m[
        "example_1"
    ] == "This is an example test sentence."



def test_format_anki_row():
    meaning = {
        "word": "test",
        "m_id": 1,
        "pos": "noun",
        "def": "A procedure intended to establish the quality.",
        "tag": "English noun countable"
    }
    credits = build_credits_string(
        tword="gtrans", texamp="gtrans", fexamp_gpt="None",
        use_phonetic=True, dt_str="Jan 01, 2026"
    )
    row = format_anki_row(
        meaning_dict=meaning,
        translation_word="teste",
        phonetic_transcription="/test/",
        example_1="This is a test.",
        example_1_trans="Isto é um teste.",
        example_2="",
        example_2_trans="",
        credits=credits
    )

    assert row[0] == "test__01__noun"
    assert row[1] == "test"
    assert row[3] == "teste"
    assert row[4] == "noun"
    assert row[5] == "/test/"
    assert row[7] == "This is a test."
    assert row[8] == "Isto é um teste."
    assert "Jan 01, 2026" in row[14]
