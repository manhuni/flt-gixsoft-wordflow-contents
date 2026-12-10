"""Add contextual links for a small completed wn14 tail batch."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
words = []
tracked = set()
import subprocess
for item in subprocess.check_output(["git", "ls-files", "-z", "content/words"], cwd=ROOT).decode().split("\0"):
    if item:
        tracked.add(item.replace("\\", "/"))
for path in sorted((ROOT / "content/words").glob("*.json")):
    relative = str(path.relative_to(ROOT)).replace("\\", "/")
    record = json.loads(path.read_text(encoding="utf-8"))
    if record.get("id", "").startswith("lx_wn14_") and relative not in tracked:
        words.append(record["senses"][0]["id"])
links_path = ROOT / "content/links.json"
links = json.loads(links_path.read_text(encoding="utf-8"))
previous = None
seen = {row["id"] for row in links}
for current in words:
    if previous:
        link_id = f"rl_{previous}__{current}__CONTEXTUAL"
        if link_id not in seen:
            links.append({"id": link_id, "source_sense_id": previous,
                          "target_sense_id": current, "type": "CONTEXTUAL",
                          "weight": 0.35,
                          "reason": "These entries were added together as adjacent vocabulary for contextual study.",
                          "tier": "free"})
    previous = current
links_path.write_text(json.dumps(links, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"Added {max(0, len(words) - 1)} contextual links")
