"""Validate editable WordFlow content or generate the next live pack."""
from argparse import ArgumentParser
from collections import Counter
from contextlib import closing
from csv import DictReader
from datetime import date
import json
from pathlib import Path
import re
import shutil
from sqlite3 import Error as SqliteError, connect
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from build_pack import build
from ipa_validator import BLOCKING, load_references, validate

ROOT = Path(__file__).resolve().parents[1]
CONTENT = ROOT / "content"
MANIFEST = "wordflow_core_en.manifest.json"
DATABASE = "wordflow_core_en.sqlite"
LANGUAGE_TAG = re.compile(r"[a-z]{2,8}(?:-[a-z0-9]{1,8})*")

LINK_TYPES = set("""
SYNONYM ANTONYM COLLOCATION PHRASAL_VERB IDIOM INFLECTION DERIVATION WORD_FAMILY
HYPERNYM HYPONYM CONTEXTUAL TOPIC PARAPHRASE COMMON_CONFUSION GRAMMAR_PATTERN
""".split())


def read(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError) as error:
        raise ValueError(f"{path.relative_to(ROOT)}: {error}") from error


def validate_life_topics(corpus):
    """Check that every outline entry still resolves to complete offline content."""
    topics = {topic["id"]: topic for topic in corpus["topics"]}
    words = {word["id"]: word for word in corpus["lexemes"]}
    senses = {sense["id"]: sense for sense in corpus["senses"]}
    examples = {example["id"]: example for example in corpus["examples"]}
    translations = {(entry["sense_id"], entry["locale"], entry["text"])
                    for entry in corpus["translations"]}
    connected = {edge[key] for edge in corpus["relations"]
                 for key in ("source_sense_id", "target_sense_id")}
    with (CONTENT / "life-topic-coverage.tsv").open(encoding="utf-8", newline="") as source:
        rows = list(DictReader(source, delimiter="\t"))
    expected = (20, 20, 20, 25, 25, 25, 25, 25, 30, 30, 28, 25, 22,
                26, 26, 24, 26, 27, 25, 20, 22, 28, 20, 25, 20)
    positions = {(int(row["chapter"]), int(row["position"])) for row in rows}
    required = {(chapter, position)
                for chapter, count in enumerate(expected, 1)
                for position in range(1, count + 1)}
    if positions != required or len(rows) != len(positions):
        raise ValueError("Life topic coverage must contain all 609 unique outline positions")
    readings = Counter()
    for row in rows:
        word = words[row["lexeme_id"]]
        sense = senses[row["sense_id"]]
        example = examples[row["example_id"]]
        topic = topics[row["topic_id"]]
        if (topic["name"] != row["chapter_title"] or topic["id"] not in word["topic_ids"]
                or sense["lexeme_id"] != word["id"] or example["sense_id"] != sense["id"]
                or not word.get("ipa") or not example.get("ipa") or sense["id"] not in connected
                or (sense["id"], "vi", row["translation_vi"]) not in translations):
            raise ValueError(f"{row['outline_term']}: incomplete life topic content")
        if row["reading_id"]:
            reading = examples[row["reading_id"]]
            if (reading["sense_id"] != sense["id"] or not reading.get("ipa")
                    or len(reading["sentence"].split()) < 30):
                raise ValueError(f"{row['outline_term']}: incomplete reading context")
            readings[int(row["chapter"])] += 1
    if any(readings[chapter] < 1 for chapter in range(1, len(expected) + 1)):
        raise ValueError("Every life chapter requires a reading with IPA")


def validate_pronunciations(corpus):
    references = load_references(ROOT / "tools" / "ipa_references.json")
    audit = []
    invalid = []
    for kind, text_key in (("lexemes", "text"), ("examples", "sentence")):
        for entry in corpus[kind]:
            ipa = entry.get("ipa")
            accent = entry.get("ipa_accent")
            if not isinstance(ipa, str) or not ipa or not isinstance(accent, str):
                invalid.append(f"{entry['id']}: IPA and an explicit ipa_accent are required")
                continue
            result = validate(entry[text_key], accent, ipa, references,
                              original=entry.get("ipa_original"), context=kind == "examples")
            audit.append({"id": entry["id"], **result})
            for issue in result["validation_errors"]:
                if issue["status"] in BLOCKING:
                    invalid.append(f"{entry['id']}: {issue['status']} at {issue['position']}: "
                                   f"{issue['sequence']!r} {' '.join(issue['code_points'])}: "
                                   f"{issue['reason']}. Original input: {ipa!r}")
    if invalid:
        report = "\n".join(invalid[:40])
        raise ValueError(f"{len(invalid)} IPA records blocked publication:\n{report}")
    corpus["ipa_validation"] = audit


def validate_resources(entry):
    resources = entry.get("resources", [])
    if not isinstance(resources, list):
        raise ValueError(f"{entry['id']}: resources must be an array")
    seen = set()
    for resource in resources:
        kind, title, href = (resource[key] for key in ("kind", "title", "url"))
        if not all(isinstance(item, str) for item in (kind, title, href)):
            raise ValueError(f"{entry['id']}: resource kind, title and URL must be strings")
        url = urlsplit(href)
        if (kind not in {"link", "image", "audio", "video", "pdf"}
                or not title.strip() or url.scheme != "https" or not url.hostname
                or url.username is not None or any(char.isspace() for char in href)
                or (kind, href) in seen):
            raise ValueError(f"{entry['id']}: invalid or duplicate resource")
        seen.add((kind, href))


def validate_lexical_details(entry, base, *, sense=False):
    def check(condition, message):
        if not condition:
            raise ValueError(f"{entry['id']}: {message}")

    def strings(value):
        return isinstance(value, list) and all(isinstance(item, str) and item.strip() for item in value) \
            and len({item.casefold() for item in value}) == len(value)

    if "grammar" in entry:
        grammar = entry["grammar"]
        check(isinstance(grammar, dict) and bool(grammar), "grammar must be a nonempty object")
        check(not (grammar.keys() - {"countability", "transitivity", "register", "inflections",
                                     "patterns", "collocations"}), "unknown grammar key")
        for field, allowed in {
            "countability": {"countable", "uncountable", "both", "not_applicable"},
            "transitivity": {"transitive", "intransitive", "both", "not_applicable"},
            "register": {"neutral", "formal", "informal", "technical", "archaic", "literary"},
        }.items():
            if field in grammar:
                check(isinstance(grammar[field], str) and grammar[field] in allowed, f"invalid {field}")
        for field in ("patterns", "collocations"):
            if field in grammar:
                check(strings(grammar[field]), f"{field} must contain distinct text values")
        inflections = grammar.get("inflections", {})
        check(isinstance(inflections, dict), "inflections must be an object")
        for field, forms in inflections.items():
            check(field in {"singular", "plural", "third_person_singular", "past_simple",
                            "past_participle", "present_participle", "comparative",
                            "superlative", "irregular"}, f"unknown inflection: {field}")
            check(strings(forms), f"{field}: invalid or duplicate inflection")
            if field == "singular":
                check(not forms or any(form.casefold() == base.casefold() for form in forms),
                      "singular must include the base form")
    if "etymology" in entry:
        origin = entry["etymology"]
        check(not sense and isinstance(origin, dict), "etymology belongs to a word")
        check(origin.get("status") in ("VERIFIED", "PROBABLE", "HYPOTHESIS", "UNCERTAIN"),
              "etymology confidence label is required")
        for field in ("origin_language", "explanation_en", "explanation_vi", "confidence_note"):
            if field in origin or field == "explanation_en":
                check(isinstance(origin.get(field), str) and origin[field].strip(), f"invalid {field}")
        check(strings(origin.get("historical_forms", [])), "invalid historical forms")
        sources = origin.get("sources", [])
        check(isinstance(sources, list), "sources must be an array")
        check(bool(sources), "etymology claims must have a source, including hypotheses")
        for source in sources:
            check(isinstance(source, dict), "source must be an object")
            check(isinstance(source.get("title"), str) and source["title"].strip(), "source needs a title")
            url = urlsplit(source.get("url", ""))
            check(url.scheme == "https" and url.hostname and not url.username and not url.password,
                  "source needs a public HTTPS URL")
            accessed_at = source.get("accessed_at", "")
            check(isinstance(accessed_at, str) and bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", accessed_at)),
                  "source needs accessed_at in YYYY-MM-DD format")
            date.fromisoformat(accessed_at)


LEARNING_AREAS = {
    "grammar", "phrases", "sentences", "pronunciation",
    "reading", "listening", "writing", "speaking",
}
LEARNING_LEVELS = ("A1", "A2", "B1", "B2", "C1", "C2")


def validate_learning_annotations(record, fields, lesson_id):
    for field in fields:
        key = f"{field}_annotations"
        if field not in record:
            if key in record:
                raise ValueError(f"{lesson_id}: unexpected {key}")
            continue
        annotations = record.get(key)
        if not isinstance(annotations, dict) or set(annotations) != {"translations", "ipa"}:
            raise ValueError(f"{lesson_id}: invalid {key}")
        for kind, values in annotations.items():
            if kind not in {"translations", "ipa"} or not isinstance(values, dict) or not values:
                raise ValueError(f"{lesson_id}: invalid {key}.{kind}")
            required_tags = {"vi", "es", "fr", "de"} if kind == "translations" else {"us", "uk"}
            if required_tags - values.keys():
                raise ValueError(f"{lesson_id}: missing locales in {key}.{kind}")
            pattern = r"[a-z]{2,3}(?:-[a-z0-9]{2,8})*" if kind == "translations" else r"us|uk"
            for tag, text in values.items():
                if not re.fullmatch(pattern, tag) or not isinstance(text, str) or not text.strip():
                    raise ValueError(f"{lesson_id}: invalid {key}.{kind}.{tag}")
                if kind == "ipa" and not re.fullmatch(r"/[^/]+/", text):
                    raise ValueError(f"{lesson_id}: expected IPA between slashes in {key}.{tag}")


def read_learning_lessons():
    lessons = []
    seen = set()
    coverage = {area: set() for area in LEARNING_AREAS}
    required = {"id", "area", "level", "order", "title", "summary", "sections"}
    for path in sorted((CONTENT / "learning").glob("*.json")):
        records = read(path)
        if not isinstance(records, list):
            raise ValueError(f"{path}: expected a list of lessons")
        for lesson in records:
            if not isinstance(lesson, dict) or required - lesson.keys():
                raise ValueError(f"{path}: invalid lesson record")
            lesson_id = lesson["id"]
            if not re.fullmatch(r"[a-z][a-z0-9_]+", lesson_id) or lesson_id in seen:
                raise ValueError(f"{path}: invalid or duplicate lesson ID {lesson_id}")
            seen.add(lesson_id)
            if {"prompt", "answer"} & lesson.keys():
                raise ValueError(f"{lesson_id}: remove exercise prompt and answer fields")
            if lesson["area"] not in LEARNING_AREAS or lesson["area"] != path.stem:
                raise ValueError(f"{lesson_id}: wrong lesson area")
            if lesson["level"] not in LEARNING_LEVELS:
                raise ValueError(f"{lesson_id}: invalid CEFR level")
            if type(lesson["order"]) is not int or lesson["order"] < 1:
                raise ValueError(f"{lesson_id}: invalid display order")
            for field in ("title", "summary"):
                if not isinstance(lesson[field], str) or not lesson[field].strip():
                    raise ValueError(f"{lesson_id}: missing {field}")
            sections = lesson["sections"]
            if not isinstance(sections, list) or len(sections) < 2:
                raise ValueError(f"{lesson_id}: add two or more sections")
            for section in sections:
                if not isinstance(section, dict) or any(
                    not isinstance(section.get(field), str) or not section[field].strip()
                    for field in ("heading", "text")
                ):
                    raise ValueError(f"{lesson_id}: incomplete section")
                validate_learning_annotations(section, ("heading", "text"), lesson_id)
            if "transcript" in lesson or lesson["area"] == "listening":
                transcript = lesson.get("transcript")
                if not isinstance(transcript, str) or not transcript.strip():
                    raise ValueError(f"{lesson_id}: missing transcript")
            validate_learning_annotations(lesson, ("title", "summary", "transcript"), lesson_id)
            lessons.append(lesson)
            coverage[lesson["area"]].add(lesson["level"])
    for area, levels in sorted(coverage.items()):
        missing = [level for level in LEARNING_LEVELS if level not in levels]
        if missing:
            raise ValueError(f"{area}: missing lessons for {', '.join(missing)}")
    return lessons


def assemble(version):
    reviewed = read(CONTENT / "reviewed-lexical-details.json")
    if not isinstance(reviewed, dict):
        raise ValueError("Reviewed lexical details must be keyed by ID")
    for owner_id, payload in reviewed.items():
        if not isinstance(payload, dict) or not payload or payload.keys() - {"grammar", "etymology"}:
            raise ValueError(f"{owner_id}: invalid reviewed lexical details")

    def apply_reviewed(entry, base, *, sense=False):
        # Working notes in existing source records are not reviewed dictionary data.
        for key in ("grammar", "etymology"):
            entry.pop(key, None)
        entry.update(reviewed.pop(entry["id"], {}))
        validate_lexical_details(entry, base, sense=sense)

    corpus = read(CONTENT / "pack.json")
    corpus["learning_lessons"] = read_learning_lessons()
    # Keep existing generated alias IDs stable across publication and OSes.
    baseline = (ROOT / DATABASE).as_uri() + "?mode=ro"
    with closing(connect(baseline, uri=True)) as db:
        corpus["published_intent_alias_ids"] = {
            (group, alias): alias_id
            for alias_id, group, alias in db.execute(
                "SELECT id, group_id, normalized_en FROM intent_alias ORDER BY id DESC"
            )
        }
    corpus.update(content_version=version, lexemes=[], senses=[], examples=[])
    for path in sorted((CONTENT / "words").glob("*.json")):
        word = read(path)
        senses = word.pop("senses")
        if not senses or not word["text"].strip():
            raise ValueError(f"{path.name}: a word needs text and at least one meaning")
        if word["type"] not in {"WORD", "PHRASE", "IDIOM"}:
            raise ValueError(f"{word['id']}: unsupported word type")
        apply_reviewed(word, word["text"])
        for sense in senses:
            apply_reviewed(sense, word["text"], sense=True)
            validate_resources(sense)
            if not sense["definition"].strip():
                raise ValueError(f"{sense['id']}: definition is required")
            language = sense.get("definition_language", "en")
            if not LANGUAGE_TAG.fullmatch(language):
                raise ValueError(f"{sense['id']}: invalid definition_language")
            for example in sense.pop("examples"):
                validate_resources(example)
                ipa = example.get("ipa")
                if ipa is not None and (not isinstance(ipa, str) or not ipa.strip()):
                    raise ValueError(f"{example['id']}: ipa must contain a transcription")
                target = example.get("target")
                if not isinstance(target, str) or not target or target not in example["sentence"]:
                    raise ValueError(f"{example['id']}: target must appear verbatim in sentence")
                corpus["examples"].append({**example, "sense_id": sense["id"]})
            corpus["senses"].append({**sense, "lexeme_id": word["id"]})
        corpus["lexemes"].append(word)
    for key, filename in {
        "topics": "topics", "relations": "links", "expressions": "expressions",
        "usage_notes": "usage-notes", "comparisons": "comparisons",
        "translations": "translations",
        "example_translations": "example-translations",
    }.items():
        corpus[key] = read(CONTENT / f"{filename}.json")
    if reviewed:
        raise ValueError(f"Unknown reviewed lexical detail IDs: {', '.join(sorted(reviewed))}")
    if not corpus["lexemes"]:
        raise ValueError("Content must have words")
    sense_ids = {sense["id"] for sense in corpus["senses"]}
    seen_translations = set()
    for translation in corpus["translations"]:
        sense_id = translation["sense_id"]
        locale = translation["locale"]
        text = translation["text"].strip()
        rank = translation.get("rank", 1)
        key = (sense_id, locale, text.casefold())
        if (sense_id not in sense_ids or not LANGUAGE_TAG.fullmatch(locale)
                or not text or type(rank) is not int or rank < 1
                or key in seen_translations):
            raise ValueError(f"{translation['id']}: invalid or duplicate translation")
        seen_translations.add(key)
    example_ids = {example["id"] for example in corpus["examples"]}
    seen_examples = set()
    for translation in corpus["example_translations"]:
        example_id = translation["example_id"]
        locale = translation["locale"]
        key = (example_id, locale)
        if (example_id not in example_ids or not LANGUAGE_TAG.fullmatch(locale)
                or not translation["text"].strip() or key in seen_examples):
            raise ValueError(f"{key}: invalid or duplicate example translation")
        seen_examples.add(key)
    published_locales = ("vi", "es", "fr", "de")
    sense_translation_keys = {(sense_id, locale) for sense_id, locale, _ in seen_translations}
    for ids, keys in ((sense_ids, sense_translation_keys), (example_ids, seen_examples)):
        missing = sorted({(entry_id, locale) for entry_id in ids for locale in published_locales} - keys)
        if missing:
            raise ValueError(f"Missing {len(missing)} translations, starting with {missing[:5]}")
    for edge in corpus["relations"]:
        start, end = edge["source_sense_id"], edge["target_sense_id"]
        if start not in sense_ids or end not in sense_ids or start == end:
            raise ValueError(f"{edge['id']}: link must connect two distinct existing sense IDs")
        if edge["type"] not in LINK_TYPES or not 0 <= edge["weight"] <= 1:
            raise ValueError(f"{edge['id']}: unsupported link type or weight outside 0–1")
        if edge.get("tier", "free") not in {"free", "premium"}:
            raise ValueError(f"{edge['id']}: invalid tier")
    validate_life_topics(corpus)
    validate_pronunciations(corpus)
    return corpus


def main():
    parser = ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--publish", action="store_true", help="Regenerate live files with the next version")
    args = parser.parse_args()
    try:
        previous = read(ROOT / MANIFEST)["version"]
        if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", previous):
            raise ValueError(f"Unexpected published version: {previous}")
        major, minor, patch = map(int, previous.split("."))
        version = f"{major}.{minor}.{patch + 1}"
        with TemporaryDirectory(prefix="wordflow-pack-") as directory:
            output = Path(directory)
            if build(assemble(version), output) != 0:
                raise ValueError("SQLite integrity check failed")
            if args.publish:
                for name in (DATABASE, f"{DATABASE}.gz", MANIFEST):
                    shutil.copyfile(output / name, ROOT / name)
    except (AttributeError, ValueError, KeyError, TypeError, OSError, SqliteError) as error:
        parser.exit(1, f"Content validation failed: {error}\n")
    print(f"Content {version}: {'generated' if args.publish else 'validation passed'}")


if __name__ == "__main__":
    main()
