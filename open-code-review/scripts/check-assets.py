#!/usr/bin/env python3
"""Check the files in open-code-review/assets/, which the component fetches at job time.

The review job fetches this repository from GitHub (the main branch; see
OCR_ASSETS_REPO and OCR_ASSETS_REF in templates/open-code-review.yml) and runs
post_review.py and the review rules from its open-code-review/assets/ directory. A
broken file would otherwise only surface when a consumer's job runs, so the
repository CI (the check-assets job) verifies them first:

  - post_review.py must parse;
  - ocr-rules.json must be valid JSON with a non-empty "rules" list;
  - every rule file it references must exist under open-code-review/assets/ (the
    only directory the job reads from).

Usage:
    python3 open-code-review/scripts/check-assets.py

Exits 1 and prints one line per problem when a check fails.

Standard library only.
"""

import ast
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]  # open-code-review/scripts/ -> repo root
ASSETS = ROOT / "open-code-review" / "assets"
ASSETS_REL = ASSETS.relative_to(ROOT).as_posix()


def check_post_review(problems):
    script = ASSETS / "post_review.py"
    try:
        ast.parse(script.read_text(encoding="utf-8"), filename=str(script))
    except (OSError, ValueError, SyntaxError) as e:  # ValueError covers undecodable bytes
        problems.append("%s/post_review.py does not parse: %s" % (ASSETS_REL, e))


def check_rules(problems):
    rules_file = ASSETS / "ocr-rules.json"
    try:
        data = json.loads(rules_file.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        problems.append("%s/ocr-rules.json is not valid JSON: %s" % (ASSETS_REL, e))
        return
    rules = data.get("rules") if isinstance(data, dict) else None
    if not isinstance(rules, list) or not rules:
        problems.append('%s/ocr-rules.json must be an object with a non-empty "rules" list' % ASSETS_REL)
        return
    assets_root = ASSETS.resolve()
    for i, entry in enumerate(rules):
        ref = entry.get("rule") if isinstance(entry, dict) else None
        if not isinstance(ref, str) or not ref:
            problems.append('%s/ocr-rules.json: rules[%d] has no "rule" path' % (ASSETS_REL, i))
            continue
        target = (ASSETS / ref).resolve()
        if not target.is_relative_to(assets_root) or not target.is_file():
            problems.append("%s/ocr-rules.json references %r, which is not a file under %s/"
                            % (ASSETS_REL, ref, ASSETS_REL))


def main():
    if not ASSETS.is_dir():
        print("error: %s/ does not exist" % ASSETS_REL, file=sys.stderr)
        return 1
    problems = []
    check_post_review(problems)
    check_rules(problems)
    for p in problems:
        print("error: %s" % p, file=sys.stderr)
    if problems:
        return 1
    count = sum(1 for p in ASSETS.rglob("*") if p.is_file())
    print("ok: %s/ is valid (%d files)" % (ASSETS_REL, count))
    return 0


if __name__ == "__main__":
    sys.exit(main())
