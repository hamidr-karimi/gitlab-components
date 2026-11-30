#!/usr/bin/env python3
"""Embed the files in open-code-review/assets/ into templates/open-code-review.yml.

A GitLab CI/CD component is only its template file. A consuming pipeline cannot
read other files from this repository while its job runs: CI job tokens are
rejected by this project's job-token allowlist, and the project is not public.
The files the review job needs (post_review.py and the review rules) are
therefore written to disk by the job itself, from heredocs embedded in the
template.

The embedded region sits between these two marker lines in the template and is
rewritten by this script. Edit the files in open-code-review/assets/, never the
region:

    # >>> BEGIN GENERATED ASSETS (open-code-review/scripts/sync-assets.py) >>>
    # <<< END GENERATED ASSETS <<<

Usage:
    python3 open-code-review/scripts/sync-assets.py            rewrite the template in place
    python3 open-code-review/scripts/sync-assets.py --check    verify, change nothing (run in CI)

--check exits 1 when the embedded region is stale or an asset is broken:
post_review.py must parse, ocr-rules.json must be valid JSON, and every rule
file it references must exist under open-code-review/assets/.

Standard library only.
"""

import argparse
import ast
import json
import pathlib
import re
import sys

SCRIPT = pathlib.Path(__file__).resolve()
ROOT = SCRIPT.parents[2]  # open-code-review/scripts/ -> repo root
TEMPLATE = ROOT / "templates" / "open-code-review.yml"
ASSETS = ROOT / "open-code-review" / "assets"
ASSETS_REL = ASSETS.relative_to(ROOT).as_posix()
SCRIPT_REL = SCRIPT.relative_to(ROOT).as_posix()

# Shell variable (set in the job's `variables:`) that names the directory the
# assets are written to, and the heredoc delimiter used for every file.
DEST_VAR = "OCR_COMPONENT_DIR"
HEREDOC_TAG = "OCR_ASSET_EOF"

BEGIN = "# >>> BEGIN GENERATED ASSETS (open-code-review/scripts/sync-assets.py) >>>"
END = "# <<< END GENERATED ASSETS <<<"

# Characters that a YAML parser would alter or reject inside a literal block:
# C0 controls (except tab and LF), DEL, NEL, LS, PS, BOM and CR.
YAML_UNSAFE = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\x85  ﻿\r]")


def fail(message):
    sys.exit("error: %s" % message)


def asset_files():
    files = sorted(p for p in ASSETS.rglob("*") if p.is_file())
    if not files:
        fail("no files found under %s" % ASSETS.relative_to(ROOT))
    return files


def read_asset(path):
    rel = path.relative_to(ASSETS).as_posix()
    try:
        text = path.read_bytes().decode("utf-8")
    except UnicodeDecodeError as e:
        fail("%s/%s is not valid UTF-8: %s" % (ASSETS_REL, rel, e))
    if not text.endswith("\n"):
        fail("%s/%s must end with a newline (the heredoc adds one)" % (ASSETS_REL, rel))
    if "$[[" in text:
        fail("%s/%s contains '$[[', which GitLab would interpolate" % (ASSETS_REL, rel))
    m = YAML_UNSAFE.search(text)
    if m:
        fail("%s/%s contains U+%04X at offset %d, which YAML cannot carry "
             "in a literal block" % (ASSETS_REL, rel, ord(m.group()), m.start()))
    if HEREDOC_TAG in text.split("\n"):
        fail("%s/%s contains a line equal to the heredoc delimiter %s" % (ASSETS_REL, rel, HEREDOC_TAG))
    return rel, text


def render_region(indent):
    """The region's lines, indented to sit inside the template's literal block."""
    assets = [read_asset(p) for p in asset_files()]
    shell = []
    for d in sorted({pathlib.PurePosixPath(rel).parent.as_posix() for rel, _ in assets}):
        target = "${%s}" % DEST_VAR if d == "." else "${%s}/%s" % (DEST_VAR, d)
        shell.append('mkdir -p "%s"' % target)
    for rel, text in assets:
        shell.append("cat > \"${%s}/%s\" <<'%s'" % (DEST_VAR, rel, HEREDOC_TAG))
        shell.extend(text[:-1].split("\n"))  # text ends with "\n": drop the empty tail
        shell.append(HEREDOC_TAG)
    body = [indent + line if line else line for line in shell]
    return "\n".join([indent + BEGIN] + body + [indent + END]) + "\n"


def sync(template_text):
    if template_text.count(BEGIN) != 1 or template_text.count(END) != 1:
        fail("%s must contain exactly one BEGIN and one END marker line"
             % TEMPLATE.relative_to(ROOT))
    region = re.compile(
        r"^(?P<indent>[ ]*)" + re.escape(BEGIN) + r"\n.*?^(?P=indent)" + re.escape(END) + r"\n",
        re.S | re.M,
    )
    m = region.search(template_text)
    if not m:
        fail("the BEGIN and END markers must be on their own lines with the same indentation")
    return template_text[:m.start()] + render_region(m.group("indent")) + template_text[m.end():]


def check_assets():
    """Problems that would only otherwise surface when a consumer's job runs."""
    problems = []
    script = ASSETS / "post_review.py"
    try:
        ast.parse(script.read_text(encoding="utf-8"), filename=str(script))
    except (OSError, SyntaxError) as e:
        problems.append("%s/post_review.py does not parse: %s" % (ASSETS_REL, e))
    rules_file = ASSETS / "ocr-rules.json"
    try:
        rules = json.loads(rules_file.read_text(encoding="utf-8")).get("rules", [])
    except (OSError, ValueError) as e:
        problems.append("%s/ocr-rules.json is not valid JSON: %s" % (ASSETS_REL, e))
        rules = []
    for entry in rules:
        ref = entry.get("rule", "")
        if not (ASSETS / ref).is_file():
            problems.append("%s/ocr-rules.json references %r, which is not under %s/"
                            % (ASSETS_REL, ref, ASSETS_REL))
    return problems


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--check", action="store_true",
                        help="verify only: exit 1 if the template is stale or an asset is broken")
    args = parser.parse_args()

    try:
        current = TEMPLATE.read_bytes().decode("utf-8")
    except OSError as e:
        fail("cannot read %s: %s" % (TEMPLATE.relative_to(ROOT), e))
    updated = sync(current)

    if args.check:
        problems = check_assets()
        if updated != current:
            problems.append("%s is out of date with %s/; run: python3 %s"
                            % (TEMPLATE.relative_to(ROOT), ASSETS_REL, SCRIPT_REL))
        for p in problems:
            print("error: %s" % p, file=sys.stderr)
        if problems:
            return 1
        print("ok: %s embeds the current %s/ (%d files)"
              % (TEMPLATE.relative_to(ROOT), ASSETS_REL, len(asset_files())))
        return 0

    if updated == current:
        print("%s already up to date" % TEMPLATE.relative_to(ROOT))
    else:
        TEMPLATE.write_bytes(updated.encode("utf-8"))
        print("updated %s from %s/ (%d files)"
              % (TEMPLATE.relative_to(ROOT), ASSETS_REL, len(asset_files())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
