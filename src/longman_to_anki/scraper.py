import re
import requests
from bs4 import BeautifulSoup
from typing import List, Tuple, Dict, Any, Optional

LIST_GRAM_DEL = ["always", "+", "adverb/preposition", "linking verb", "]", "[", "linking verb"]


def parse_ldoce_html(html_content: str, word: str) -> Tuple[List[Dict[str, Any]], List[str], List[str]]:
    soup = BeautifulSoup(html_content, "html.parser")
    list_meanings: List[Dict[str, Any]] = []
    list_return_words: List[str] = []
    list_return_urls: List[str] = []

    m = 0
    phonetic_transcription = ""

    dictentries = soup.find_all("span", attrs={"class": "dictentry"})
    count_dictentry = len(dictentries)

    for dictentry in dictentries:
        dictlink = dictentry.find("span", {"class": "dictlink"})
        if not dictlink:
            continue

        subclass = None
        if dictlink.find("span", {"class": "ldoceEntry Entry"}):
            subclass = "ldoceEntry Entry"
        elif count_dictentry == 1 and dictlink.find("span", {"class": "bussdictEntry Entry"}):
            subclass = "bussdictEntry Entry"
        else:
            continue

        dict_content = dictlink.find("span", {"class": subclass})
        if not dict_content:
            continue

        pron_html = dict_content.find("span", {"class": "PronCodes"})
        if pron_html:
            phonetic_transcription = pron_html.text.strip()

        topic_1_html = dict_content.find("a", {"class": "topic"})
        topic_str = ""
        if topic_1_html:
            topic_html = topic_1_html.find("a", {"class": "topic"})
            if topic_html:
                topic_str = topic_html.text.lower().replace("topic", "").strip()

        pos_html = dict_content.find("span", {"class": "POS"})
        pos_str = pos_html.text.strip() if pos_html else "expression"

        inflections_html = dict_content.find("span", {"class": "Inflections"})
        inflections_str = inflections_html.text.strip() if inflections_html else ""

        head_html = dict_content.find("span", attrs={"class": "Head"})
        gram_tag_gen = ""
        gram_str_gen = ""
        if head_html:
            gram_html = head_html.find("span", attrs={"class": "GRAM"})
            if gram_html:
                gram_tag_gen = " ".join([
                    w for w in gram_html.text.strip().replace("]", "").replace("[", "").split()
                    if w not in LIST_GRAM_DEL
                ])
                gram_str_gen = gram_html.text.strip() + " "

        header_str = (pos_str + " " + inflections_str + " " + gram_str_gen).strip()

        runon_str = ""
        for tail_html in dict_content.find_all("span", attrs={"class": "Tail"}):
            crossref_span = tail_html.find("span", attrs={"class": "Crossref"})
            if crossref_span:
                for cross_ref in crossref_span.find_all("a", attrs={"class": "crossRef"}):
                    if cross_ref.text and word.strip().upper() in cross_ref.text.upper():
                        title = cross_ref.get("title")
                        href = cross_ref.get("href")
                        if title:
                            list_return_words.append(title.strip())
                        if href:
                            list_return_urls.append("https://www.ldoceonline.com" + href.strip())

            runon_span = tail_html.find("span", attrs={"class": "RunOn"})
            if runon_span:
                for runon in tail_html.find_all("span", attrs={"class": "RunOn"}):
                    deriv_span = runon.find("span", attrs={"class": "DERIV"})
                    text_deriv = deriv_span.text.strip() if deriv_span else ""
                    pos_subspan = runon.find("span", attrs={"class": "POS"})
                    text_pos = pos_subspan.text.strip() if pos_subspan else ""
                    runon_str += "\n" + ("— [" + text_pos + "] " + text_deriv).strip()

        senses = dict_content.find_all("span", attrs={"class": "Sense"})
        m_count = sum(1 for s in senses if not s.find("span", attrs={"class": "Crossref"}))

        for sense in senses:
            def_text, pure_def = "", ""
            example_1, example_2 = "", ""
            tag = ("English " + pos_str + " " + gram_tag_gen + " " + topic_str).strip()

            crossref_span = sense.find("span", attrs={"class": "Crossref"})
            if crossref_span:
                cross_ref = sense.find("a", attrs={"class": "crossRef"})
                if cross_ref and cross_ref.text and word.strip().upper() in cross_ref.text.upper():
                    title = cross_ref.get("title")
                    href = cross_ref.get("href")
                    if title:
                        list_return_words.append(title.strip())
                    if href:
                        list_return_urls.append("https://www.ldoceonline.com" + href.strip())

            if not sense.find("span", attrs={"class": "DEF"}):
                continue

            m += 1

            signpost_html = sense.find("span", attrs={"class": "SIGNPOST"})
            signpost = ""
            if signpost_html:
                signpost_val = signpost_html.get_text().strip().upper()
                if len(signpost_val.replace("/", " ").split()) < 3:
                    tag = tag + " " + signpost_val.replace("/", " ")
                signpost = "\n[" + signpost_val + "]"

            subsenses = sense.find_all("span", attrs={"class": "Subsense"})
            if subsenses:
                for subsense in subsenses:
                    num_html = subsense.find("span", attrs={"class": "sensenum span"})
                    num_str = (num_html.text + " ") if num_html else ""

                    def_html = subsense.find("span", attrs={"class": "DEF"})
                    def_str = def_html.text if def_html else ""

                    gram_html = subsense.find("span", attrs={"class": "GRAM"})
                    gram_str = ""
                    if gram_html:
                        gram_tag = " ".join([
                            w for w in gram_html.text.strip().replace("]", "").replace("[", "").split()
                            if w not in LIST_GRAM_DEL
                        ])
                        tag = tag + " " + gram_tag
                        gram_str = gram_html.text.strip() + " "

                    syn_html = subsense.find("span", attrs={"class": "BREQUIV"}) or subsense.find("span", attrs={"class": "SYN"})
                    syn_str = f" ({syn_html.text.strip()})" if syn_html else ""

                    geo_html = subsense.find("span", attrs={"class": "GEO"})
                    geo_str = ""
                    if geo_html:
                        tag = tag + " " + geo_html.text.lower().replace("english", "").strip().capitalize()
                        geo_str = f"[{geo_html.text.strip()}] "

                    def_content = num_str + gram_str + geo_str + def_str.strip().capitalize() + "." + syn_str
                    if not def_text:
                        def_text = header_str + signpost + "\n" + def_content
                    else:
                        def_text += ";\n" + def_content
                    pure_def += ("; " + def_content).strip()
                def_text += runon_str
            else:
                num_str = ""
                def_html = sense.find("span", attrs={"class": "DEF"})
                def_str = def_html.text if def_html else ""

                gram_html = sense.find("span", attrs={"class": "GRAM"})
                gram_str = ""
                if gram_html:
                    gram_tag = " ".join([
                        w for w in gram_html.text.strip().replace("]", "").replace("[", "").split()
                        if w not in LIST_GRAM_DEL
                    ])
                    tag = tag + " " + gram_tag
                    gram_str = gram_html.text.strip() + " "

                syn_html = sense.find("span", attrs={"class": "BREQUIV"}) or sense.find("span", attrs={"class": "SYN"})
                syn_str = f" ({syn_html.text.strip()})" if syn_html else ""

                geo_html = sense.find("span", attrs={"class": "GEO"})
                geo_str = ""
                if geo_html:
                    tag = tag + " " + geo_html.text.lower().replace("english", "").strip().capitalize()
                    geo_str = f"[{geo_html.text.strip()}] "

                def_content = num_str + gram_str + geo_str + def_str.strip().capitalize() + "." + syn_str
                if not def_text:
                    def_text = header_str + signpost + "\n" + def_content
                else:
                    def_text += ";\n" + def_content
                pure_def += ("; " + def_content).strip()
                def_text += runon_str


            sense_examples = [ex.text.strip().capitalize() for ex in sense.find_all("span", attrs={"class": "EXAMPLE"})]
            if len(sense_examples) > 1:
                example_1, example_2 = sense_examples[0], sense_examples[1]
            elif len(sense_examples) == 1:
                example_1, example_2 = sense_examples[0], ""


            if m_count == 1 and (not example_1 or not example_2):
                for assetlink in dictentry.find_all("span", attrs={"class": "assetlink"}):
                    if assetlink.find("span", attrs={"class": "cexa1g1 exa"}):
                        asset_examples = [
                            ex.text.strip().replace("• ", "")
                            for ex in assetlink.find_all("span", attrs={"class": "cexa1g1 exa"})
                        ]
                        if asset_examples:
                            if not example_1 and not example_2:
                                example_1 = asset_examples[0]
                                if len(asset_examples) > 1:
                                    example_2 = asset_examples[1]
                            elif not example_1:
                                example_1 = asset_examples[0]
                            elif not example_2:
                                example_2 = asset_examples[0]

            list_meanings.append({
                "m_id": m,
                "word": word,
                "pos": pos_str,
                "phonetic": phonetic_transcription,
                "def": def_text,
                "pure_def": pure_def,
                "example_1": example_1,
                "example_2": example_2,
                "tag": tag,
            })


    return list_meanings, list_return_words, list_return_urls


def fetch_word_meanings(word: str, url: str) -> Tuple[List[Dict[str, Any]], List[str], List[str]]:
    headers = {
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/51.0.2704.103 Safari/537.36"
    }
    response = requests.get(url, headers=headers, timeout=15)
    response.raise_for_status()
    return parse_ldoce_html(response.text, word)
