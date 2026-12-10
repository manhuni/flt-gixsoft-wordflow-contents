"""Restore baseline collections and re-apply only the current wn14 additions."""
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTENT = ROOT / "content"


def baseline(name):
    raw = subprocess.check_output(["git", "show", f"HEAD:content/{name}"], cwd=ROOT)
    return json.loads(raw.decode("utf-8"))


def current(name):
    return json.loads((CONTENT / name).read_text(encoding="utf-8"))


def merge(name, predicate, key):
    old = baseline(name)
    additions = [row for row in current(name) if predicate(row)]
    seen = {key(row) for row in old}
    old.extend(row for row in additions if key(row) not in seen and not seen.add(key(row)))
    (CONTENT / name).write_text(json.dumps(old, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


merge("translations.json", lambda row: row["sense_id"].startswith("sn_wn14_"),
      lambda row: (row["sense_id"], row["locale"]))
merge("example-translations.json", lambda row: row["example_id"].startswith("ex_wn14_"),
      lambda row: (row["example_id"], row["locale"]))
merge("links.json", lambda row: row["id"].startswith("rl_sn_wn14_"), lambda row: row["id"])
print("Restored baseline collections and re-applied wn14 rows")
