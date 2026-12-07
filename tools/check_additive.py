"""Compare the local source against a published Git revision without changing either."""
from argparse import ArgumentParser
import json
from pathlib import Path
import subprocess


def git(*args):
    return subprocess.check_output(["git", *args])


def preserves(old, new):
    if type(old) is not type(new):
        return False
    if isinstance(old, dict):
        return all(key in new and preserves(value, new[key]) for key, value in old.items())
    if isinstance(old, list):
        remaining = iter(new)
        return all(any(preserves(item, candidate) for candidate in remaining) for item in old)
    return old == new


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("base", help="Git revision containing the published source")
    args = parser.parse_args()
    paths = git("ls-tree", "-rz", "--name-only", args.base, "--", "content", "media")
    changed = set(git("diff", "--name-only", "-z", args.base, "--", "content", "media").split(b"\0"))
    failures = []
    checked = 0
    for raw in paths.split(b"\0"):
        if not raw:
            continue
        checked += 1
        if raw not in changed:
            continue
        name = raw.decode("utf-8")
        before = git("show", f"{args.base}:{name}")
        path = Path(name)
        after = path.read_bytes() if path.is_file() else None
        if after is None:
            failures.append(f"Missing: {name}")
        elif name.endswith(".json"):
            if not preserves(json.loads(before), json.loads(after)):
                failures.append(f"Old values removed, reordered or overwritten: {name}")
        elif after != before:
            failures.append(f"Existing non-JSON asset changed: {name}")
    print(f"Compared {checked} existing source and media files against {args.base}.")
    for failure in failures:
        print(failure)
    if failures:
        return 1
    print("All existing source values and media preserved.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
