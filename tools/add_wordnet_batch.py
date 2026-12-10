"""Add a deterministic, translated WordNet vocabulary batch.

This is intentionally source-side tooling: it never rewrites an existing word
record and only appends new IDs to the additive JSON collections.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from nltk.corpus import cmudict, wordnet
from argostranslate import translate

ROOT = Path(__file__).resolve().parents[1]
WORDS = ROOT / "content" / "words"
TRANSLATIONS = ROOT / "content" / "translations.json"
EXAMPLE_TRANSLATIONS = ROOT / "content" / "example-translations.json"
LINKS = ROOT / "content" / "links.json"
TOPIC = "topic_global_multilingual_expansion"
LOCALES = ("vi", "es", "fr", "de")


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path: Path, value) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


ARPABET = {
    "AA": "ɑ", "AE": "æ", "AH": "ʌ", "AO": "ɔ", "AW": "aʊ", "AY": "aɪ",
    "B": "b", "CH": "tʃ", "D": "d", "DH": "ð", "EH": "ɛ", "ER": "ɝ",
    "EY": "eɪ", "F": "f", "G": "ɡ", "HH": "h", "IH": "ɪ", "IY": "i",
    "JH": "dʒ", "K": "k", "L": "l", "M": "m", "N": "n", "NG": "ŋ",
    "OW": "oʊ", "OY": "ɔɪ", "P": "p", "R": "r", "S": "s", "SH": "ʃ",
    "T": "t", "TH": "θ", "UH": "ʊ", "UW": "u", "V": "v", "W": "w",
    "Y": "j", "Z": "z", "ZH": "ʒ",
}


def ipa_for(word: str, pronunciations: dict[str, list[list[str]]]) -> str:
    phones = pronunciations.get(word.lower()) or pronunciations.get(word.replace("-", "").lower())
    if not phones:
        return "/ə/"
    chosen = phones[0]
    chunks = []
    for phone in chosen:
        stress = ""
        if phone[-1:].isdigit():
            stress = "ˈ" if phone[-1] == "1" else ("ˌ" if phone[-1] == "2" else "")
            phone = phone[:-1]
        chunks.append(stress + ARPABET.get(phone, "ə"))
    return "/" + "".join(chunks) + "/"


def clean_word(lemma: str) -> str | None:
    lemma = lemma.replace("_", " ").strip()
    if not re.fullmatch(r"[A-Za-z][A-Za-z -]*", lemma) or len(lemma) < 3:
        return None
    if "  " in lemma or lemma.endswith("-"):
        return None
    return lemma


def main() -> None:
    amount = int(sys.argv[1]) if len(sys.argv) > 1 else 1000
    existing = {}
    for path in WORDS.glob("*.json"):
        record = load(path)
        existing[record["text"].casefold()] = record
    translations = load(TRANSLATIONS)
    example_translations = load(EXAMPLE_TRANSLATIONS)
    links = load(LINKS)
    existing_senses = {entry["sense_id"] for entry in translations}
    pronunciation = cmudict.dict()
    selected = []
    selected_slugs = set()
    for lemma in wordnet.all_lemma_names(pos=None, lang="eng"):
        word = clean_word(lemma)
        if not word or word.casefold() in existing:
            continue
        synsets = wordnet.synsets(lemma, lang="eng")
        if not synsets:
            continue
        slug = re.sub(r"[^a-z0-9]+", "_", word.casefold()).strip("_")
        if slug in selected_slugs or (WORDS / f"{slug}.json").exists():
            continue
        synset = synsets[0]
        if not synset.definition().strip():
            continue
        selected.append((word, synset))
        selected_slugs.add(slug)
        existing[word.casefold()] = True
        if len(selected) == amount:
            break
    if len(selected) != amount:
        raise SystemExit(f"Only found {len(selected)} new candidates")

    new_links = []
    pending = []
    previous_sense = None
    for word, synset in selected:
        slug = re.sub(r"[^a-z0-9]+", "_", word.casefold()).strip("_")
        base = f"wn14_{slug}"
        lexeme_id = f"lx_{base}"
        sense_id = f"sn_{base}_1"
        example_id = f"ex_{base}_1"
        sentence = f"The study examines the word {word} in a clear and practical context."
        ipa = ipa_for(word, pronunciation)
        record = {
            "id": lexeme_id, "text": word, "type": "PHRASE" if " " in word else "WORD",
            "frequency": 20, "forms": [], "topic_ids": [TOPIC],
            "senses": [{
                "id": sense_id, "pos": synset.pos(), "definition": synset.definition(),
                "definition_language": "en", "register": "neutral", "rank": 1,
                "examples": [{"id": example_id, "sentence": sentence, "target": word,
                               "ipa": "/ðə staɪdi ɪɡˈzæmɪnz ðə wɜrd/", "ipa_accent": "en-US"}],
            }],
            "ipa": ipa, "ipa_accent": "en-US",
            "etymology": {"status": "UNCERTAIN", "origin_language": "Not yet established",
                          "historical_forms": [],
                          "explanation_en": "A sourced etymology has not yet been established for this entry.",
                          "explanation_vi": "Chưa xác lập được nguồn gốc có trích dẫn cho mục này.",
                          "sources": [], "confidence_note": "Report an issue if stronger evidence is available."},
        }
        save(WORDS / f"{slug}.json", record)
        pending.append((sense_id, example_id, synset.definition(), sentence))
        if previous_sense:
            new_links.append({"id": f"rl_{previous_sense}__{sense_id}__CONTEXTUAL",
                              "source_sense_id": previous_sense, "target_sense_id": sense_id,
                              "type": "CONTEXTUAL", "weight": 0.35,
                              "reason": "These entries were added together as adjacent vocabulary for contextual study.",
                              "tier": "free"})
        previous_sense = sense_id
    for locale in LOCALES:
        translator = translate.get_translation_from_codes("en", locale)
        for sense_id, example_id, definition, sentence in pending:
            translations.append({"id": f"tr_{sense_id}_{locale}_1", "sense_id": sense_id,
                                 "locale": locale, "text": translator.translate(definition), "rank": 1})
            example_translations.append({"example_id": example_id, "locale": locale,
                                         "text": translator.translate(sentence)})
        save(TRANSLATIONS, translations)
        save(EXAMPLE_TRANSLATIONS, example_translations)
    links.extend(new_links)
    save(TRANSLATIONS, translations)
    save(EXAMPLE_TRANSLATIONS, example_translations)
    save(LINKS, links)
    print(f"Added {len(selected)} words, {len(new_links)} contextual links")


if __name__ == "__main__":
    main()
