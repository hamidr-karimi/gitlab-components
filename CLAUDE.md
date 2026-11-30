# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repository is

A GitLab CI/CD component catalog (`git.tapsell.ir/components/ads`). The only component today is `open-code-review`, which reviews a merge request with [OpenCodeReview](https://github.com/alibaba/open-code-review) (OCR) and posts the findings as discussions on the MR diff, driven by the Tapsell review rules (conventional comments with `(severity, category)`). Consumers include the component and pin it by numeric tag (`open-code-review@<tag>`). The full input/variable/output tables are in `README.md` — read it before changing component behavior.

## Core architecture: assets are embedded in the template

A GitLab CI/CD component is only its template file (`templates/open-code-review.yml`). Consumer jobs cannot read other files from this repo (job-token allowlist, not public), so everything the job needs at runtime — `post_review.py`, `ocr-rules.json`, and the `rules/*.md` prompt files — is embedded as shell heredocs in a generated region at the bottom of the template (between `# >>> BEGIN GENERATED ASSETS ... >>>` and `# <<< END GENERATED ASSETS <<<`), and written to `$OCR_COMPONENT_DIR` by the job before it runs.

- `open-code-review/assets/` is the **source of truth**. Never hand-edit the generated region in `templates/open-code-review.yml`.
- After editing any asset, regenerate the region: `python3 open-code-review/scripts/sync-assets.py` (rewrites the template in place).
- `sync-assets.py` enforces invariants at embed time: assets must be valid UTF-8, end with a newline, contain no `$[[` (GitLab interpolation), no YAML-unsafe control characters, and no line equal to the `OCR_ASSET_EOF` heredoc delimiter.

## Commands

There is no build, lint, or test suite in this repo — the only local verification is the sync check (which also runs as the `check-assets` CI job):

- `python3 open-code-review/scripts/sync-assets.py` — regenerate the embedded region after editing `open-code-review/assets/`.
- `python3 open-code-review/scripts/sync-assets.py --check` — verify the template is current, `post_review.py` parses (`ast.parse`), `ocr-rules.json` is valid JSON, and every referenced rule file exists.

Both scripts and `post_review.py` are Python 3, standard library only, and must stay that way (they run in stock `python:3.11-alpine` / `node:20` images).

## Repository CI and releases

`.gitlab-ci.yml` runs only on tags:

- `check-description` / `check-readme` — GitLab catalog publishing prerequisites.
- `check-assets` — fails when the template's embedded region is stale or an asset is broken.
- `create-release` — publishes a release on numeric tags (e.g. `1.0.0`); this tag is what consumers pin.

Releasing: update `CHANGELOG.md` (Keep a Changelog, SemVer), then push a numeric tag. Keep the README usage example's `@<tag>` in sync with the released version.

## Non-obvious component internals (do not regress)

- **OCR version is pinned** to `@alibaba-group/open-code-review@1.13.9` and `OCR_NO_UPDATE=1` is set, because the launcher's background self-update races `ocr review` (deletes `bin/ocr.js` mid-run → ENOENT). Keep the pin; bump it deliberately and test.
- **LLM protocol is pinned to `anthropic`** via `ocr config set llm.protocol anthropic` (suits the Metis endpoint). Do not follow it with `ocr config set llm.use_anthropic false` — that mirrors the protocol back to `openai`.
- **Fork MR support**: the diff target is `CI_COMMIT_SHA` (not `CI_MERGE_REQUEST_SHA`), and the target branch is fetched explicitly because the runner only checks out one ref. Fork MR titles are never used as `--background` context (submitter-controlled prompt injection surface).
- **`post_review.py`** is the CI-layer glue: transport-agnostic `publish()` driven by an injectable `Poster` (`GitLabPoster` / `DryRunPoster`), so the pure functions (comment formatting, routing policy, incremental IoU overlap, diff-hunk parsing) are unit-testable without network or sleeps. It is stdlib-only (`json`, `urllib`). Key mechanisms: idempotent posting via per-comment `<!-- ocr-... -->` id tags with reconciliation before retry, rate-limit pacing driven by `RateLimit-Remaining`/`Retry-After`, sticky summary upsert via the `<!-- ocr-summary -->` marker, and a 400-fallback that parses MR diffs to prove a comment out-of-diff before dropping it. Model output is untrusted: free text goes through `escape_quick_actions` (multi-line) or `single_line` (mid-line values) and code through `safe_fence` before it is posted, so it cannot run GitLab quick actions; every request has a socket timeout (`OCR_REQUEST_TIMEOUT`); and `main()` exits non-zero when OCR produced no usable result or the summary note could not be written (`publish()` reports `summary_written`). Do not regress these.
- **Review rules** (`open-code-review/assets/rules/*.md`): entries in `ocr-rules.json` are first-match-wins in declaration order — keep the `**/*` catch-all last. The rule content mirrors the `review-mr` skill's `SKILL.md` (and `kotlin.md` mirrors its `kotlin-checklist.md`); keep them in sync when either changes.
- **Rule resolution** in a consumer job: explicit `OCR_RULE` (fails the job if missing) → the repo's own `ci/ocr-rules.json` → the bundled Tapsell rules. The job fails fast when `OCR_LLM_MODEL` (and URL/token) are unset, and posts OCR stderr to the MR summary before failing on a non-zero OCR exit.

Git/MR/Jira workflows are covered by the `tapsell-git:*` skills — invoke them (not raw `glab`/`git` commands) when creating branches, commits, MRs, or issues for this project.
