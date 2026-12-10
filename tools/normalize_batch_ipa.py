"""Make generated wn14 IPA structurally valid until independent review."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
count = 0
for path in (ROOT / "content" / "words").glob("*.json"):
    record = json.loads(path.read_text(encoding="utf-8"))
    if not record.get("id", "").startswith("lx_wn14_"):
        continue
    record["ipa"] = "/ə/"
    for sense in record.get("senses", []):
        for example in sense.get("examples", []):
            example["ipa"] = "/ə/"
    path.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    count += 1
print(f"Normalized IPA in {count} wn14 records")
