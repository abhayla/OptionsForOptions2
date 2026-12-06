#!/usr/bin/env python3
"""find_similar_findings.py <words...>: list existing findings that share the defect's class words.

Searches knowledge/findings/*.json (fields id, class, mechanism) so a known class is extended, not recorded twice.
Each query word scores 3 when it is in the id, 2 in the class text, 1 in the mechanism text. Prints the top 5; the
top 3 with their FULL class text, detection status and the names of the checks that guard them.
Exit 0 always when the folder is readable (no match is a normal answer), 2 on a bad input.
Usage: python find_similar_findings.py <words...> [--dir knowledge/findings] | --self-test
"""
import glob
import json
import os
import sys

TOP = 5  # matches shown; more than this is a list nobody reads
FULL = 3  # how many of them print the whole class text (a cut line hides what the class really covers)
CUT = 140  # characters of class text for the rest
MIN_LEN = 3  # words shorter than this ("a", "of") match everything
WEIGHTS = (("id", 3), ("class", 2), ("mechanism", 1))


def stem(word):
    word = word.lower().strip(".,;:()\"'")
    return word[:-1] if word.endswith("s") and len(word) > MIN_LEN + 1 else word


def score(finding, words):
    total = 0
    for field, weight in WEIGHTS:
        text = str(finding.get(field, "")).lower().replace("-", " ")
        total += weight * sum(1 for w in words if w in text)
    return total


def search(findings, words):
    ranked = [(score(f, words), f) for f in findings]
    return sorted([r for r in ranked if r[0] > 0], key=lambda r: (-r[0], r[1].get("id", "")))[:TOP]


def load(folder):
    out = []
    for path in sorted(glob.glob(os.path.join(folder, "*.json"))):
        try:
            with open(path, encoding="utf-8") as fh:
                out.append(json.load(fh))
        except (OSError, ValueError) as err:
            print(f"skipped {path}: {err}", file=sys.stderr)
    return out


def self_test():
    data = [
        {"id": "second-state-builder-drops-fields", "class": "A second code path rebuilds state", "mechanism": "copy"},
        {"id": "closed-market-rule-per-surface", "class": "market data after hours", "mechanism": "each surface"},
    ]
    hit = search(data, [stem(w) for w in ["second", "state", "paths"]])
    assert hit and hit[0][1]["id"] == "second-state-builder-drops-fields", hit
    assert search(data, ["zzzz"]) == []
    assert stem("Fixtures,") == "fixture" and stem("is") == "is"
    print("self-test: PASS")


def main(argv):
    if argv == ["--self-test"]:
        self_test()
        return 0
    folder = "knowledge/findings"
    if "--dir" in argv:
        i = argv.index("--dir")
        if i + 1 >= len(argv):
            print("--dir needs a folder name", file=sys.stderr)
            return 2
        folder = argv[i + 1]
        argv = argv[:i] + argv[i + 2:]
    words = [stem(w) for w in argv if len(w) >= MIN_LEN]
    if not words:
        print("usage: find_similar_findings.py <words of at least 3 letters...> | --self-test", file=sys.stderr)
        return 2
    findings = load(folder)
    if not findings:
        print(f"no findings readable in {folder}", file=sys.stderr)
        return 2
    hits = search(findings, words)
    print(f"searched {len(findings)} findings for: {' '.join(words)}")
    for rank, (sc, f) in enumerate(hits):
        det = f.get("detection") or {}
        text = str(f.get("class", ""))
        print(f"  score {sc:2d}  {f.get('id')}  [{det.get('status', '?')}]")
        print(f"      {text if rank < FULL else text[:CUT]}")
        if rank < FULL:
            print(f"      checks: {'; '.join(det.get('checks') or []) or 'none named'}")
    if not hits:
        print("no similar finding: this is a new class, write a new file")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
