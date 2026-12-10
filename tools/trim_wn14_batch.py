"""Keep exactly the first 1,000 newly generated wn14 records and their rows."""
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORDS = ROOT / "content" / "words"
tracked = set(subprocess.check_output(["git", "ls-files", "-z", "content/words"], cwd=ROOT).decode().split("\0"))
new = []
for path in WORDS.glob("*.json"):
    record = json.loads(path.read_text(encoding="utf-8"))
    if record.get("id", "").startswith("lx_wn14_") and str(path.relative_to(ROOT)).replace("\\", "/") not in tracked:
        new.append((record["id"], path, record))
new.sort()
keep = {record["id"] for _, _, record in new[:1000]}
for _, path, _ in new[1000:]:
    path.unlink()

def merge(name, field):
    path = ROOT / "content" / name
    baseline = json.loads(subprocess.check_output(["git", "show", f"HEAD:content/{name}"], cwd=ROOT).decode("utf-8"))
    current = json.loads(path.read_text(encoding="utf-8"))
    allowed = {f"sn_{item[3:]}" if field == "sense_id" else f"ex_{item[3:]}" for item in keep}
    seen = {(row[field], row["locale"]) for row in baseline}
    for row in current:
        if row.get(field) in allowed and (row[field], row["locale"]) not in seen:
            baseline.append(row)
            seen.add((row[field], row["locale"]))
    path.write_text(json.dumps(baseline, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

merge("translations.json", "sense_id")
merge("example-translations.json", "example_id")
path = ROOT / "content" / "links.json"
baseline = json.loads(subprocess.check_output(["git", "show", "HEAD:content/links.json"], cwd=ROOT).decode("utf-8"))
current = json.loads(path.read_text(encoding="utf-8"))
allowed = {f"sn_{item[3:]}" for item in keep}
seen_ids = {row["id"] for row in baseline}
for row in current:
    if ((row["source_sense_id"] in allowed or row["target_sense_id"] in allowed)
            and row["id"] not in seen_ids
            and row["source_sense_id"] != row["target_sense_id"]):
        baseline.append(row)
        seen_ids.add(row["id"])
path.write_text(json.dumps(baseline, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"Kept {len(keep)} new wn14 records; removed {len(new) - len(keep)} excess records")
