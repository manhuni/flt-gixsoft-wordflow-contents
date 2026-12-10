"""Remove duplicate translation rows while preserving the first row per key."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "content"


def dedupe(path: Path, keys: tuple[str, ...]) -> int:
    rows = json.loads(path.read_text(encoding="utf-8"))
    seen = set()
    result = []
    for row in rows:
        key = tuple(row[key] for key in keys)
        if key in seen:
            continue
        seen.add(key)
        result.append(row)
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return len(rows) - len(result)


removed = dedupe(ROOT / "translations.json", ("sense_id", "locale"))
removed += dedupe(ROOT / "example-translations.json", ("example_id", "locale"))
links_path = ROOT / "links.json"
links = json.loads(links_path.read_text(encoding="utf-8"))
seen_links = set()
clean_links = []
for link in links:
    key = (link["source_sense_id"], link["target_sense_id"], link["type"])
    if link["source_sense_id"] == link["target_sense_id"] or key in seen_links:
        removed += 1
        continue
    seen_links.add(key)
    clean_links.append(link)
links_path.write_text(json.dumps(clean_links, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"Removed {removed} duplicate translation rows")
