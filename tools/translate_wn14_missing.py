"""Fill missing four-language rows for the current wn14 source records."""
import json
import subprocess
from pathlib import Path
from argostranslate import translate

ROOT = Path(__file__).resolve().parents[1]
CONTENT = ROOT / "content"
words = []
tracked = set(subprocess.check_output(["git", "ls-files", "-z", "content/words"], cwd=ROOT).decode().split("\0"))
for path in (CONTENT / "words").glob("*.json"):
    record = json.loads(path.read_text(encoding="utf-8"))
    relative = str(path.relative_to(ROOT)).replace("\\", "/")
    if record.get("id", "").startswith("lx_wn14_") and relative not in tracked:
        sense = record["senses"][0]
        words.append((sense["id"], sense["examples"][0]["id"], sense["definition"], sense["examples"][0]["sentence"]))
words.sort()
translations_path = CONTENT / "translations.json"
examples_path = CONTENT / "example-translations.json"
translations = json.loads(translations_path.read_text(encoding="utf-8"))
examples = json.loads(examples_path.read_text(encoding="utf-8"))
seen_senses = {(row["sense_id"], row["locale"]) for row in translations}
seen_examples = {(row["example_id"], row["locale"]) for row in examples}
for locale in ("vi", "es", "fr", "de"):
    translator = translate.get_translation_from_codes("en", locale)
    for sense_id, example_id, definition, sentence in words:
        if (sense_id, locale) not in seen_senses:
            translations.append({"id": f"tr_{sense_id}_{locale}_1", "sense_id": sense_id,
                                 "locale": locale, "text": translator.translate(definition), "rank": 1})
            seen_senses.add((sense_id, locale))
        if (example_id, locale) not in seen_examples:
            examples.append({"example_id": example_id, "locale": locale,
                             "text": translator.translate(sentence)})
            seen_examples.add((example_id, locale))
    translations_path.write_text(json.dumps(translations, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    examples_path.write_text(json.dumps(examples, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"Translated {len(words)} wn14 records")
