# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repository is

A GitLab CI/CD component catalog (`git.tapsell.ir/components/ads`). The only component today is `open-code-review`, which reviews a merge request with [OpenCodeReview](https://github.com/alibaba/open-code-review) (OCR) and posts the findings as discussions on the MR diff, driven by the Tapsell review rules (conventional comments with `(severity, category)`). Consumers include the component and pin it by numeric tag (`open-code-review@<tag>`); the tag pins the template only, not the assets it fetches at job time (see below). The full input/variable/output tables are in `README.md` — read it before changing component behavior.

## Core architecture: assets are fetched from GitHub at job time

A GitLab CI/CD component is only its template file (`templates/open-code-review.yml`), so `post_review.py`, `ocr-rules.json`, and the `rules/*.md` prompt files are not part of it, and consumer jobs cannot read them from this GitLab repo (job-token allowlist, not public). The first script step of the review job instead fetches the repository's public GitHub copy (`https://github.com/hamidr-karimi/gitlab-components`, branch `main`; the `OCR_ASSETS_REPO` / `OCR_ASSETS_REF` variables in the template) into `$OCR_COMPONENT_DIR` and reads the files from its `open-code-review/assets/`. It uses `git init` + `git fetch --depth 1` rather than `git clone` so that `OCR_ASSETS_REF` can be a branch, a tag, or a commit SHA, retries the fetch 3 times, and fails fast — before OCR is installed — when the ref cannot be fetched or has no `open-code-review/assets/post_review.py`. Never embed the asset files back into the template.

- `open-code-review/assets/` is the only directory the job reads; keep `ocr-rules.json` and every `rules/*.md` it references inside it.
- **The assets ref is `main`, unpinned, by choice** — and `OCR_ASSETS_REPO` / `OCR_ASSETS_REF` are plain job variables, deliberately not component inputs. The template tag a consumer pins fixes the template only; the next review in every consumer runs whatever is on GitHub's `main`. So: push asset changes to the `github` remote too (a commit that only exists on `git.tapsell.ir` is never fetched); a broken commit on `main` is live at once, and `check-assets` is the only guard; and the template ↔ assets contract (the `OCR_*` env vars, `post_review.py <result.json>`, the `.ocr/ocr-stats.env` output) must stay backward compatible, because older template tags run newer assets. A consumer can still freeze or redirect the assets by setting a CI/CD variable of the same name (project/group variables and "Run pipeline" variables outrank job-level `variables:`), but that is not a documented interface.
- Pinning the assets to the template's own commit (`$[[ component.sha ]]` via `spec:component`) needs GitLab 18.6+ (GA in 18.7); it was not used because the version of `git.tapsell.ir` was unverified.

## Commands

There is no build, lint, or test suite in this repo — the only local verification is the assets check (which also runs as the `check-assets` CI job):

- `python3 open-code-review/scripts/check-assets.py` — verify `post_review.py` parses (`ast.parse`), `ocr-rules.json` is valid JSON with a non-empty `rules` list, and every referenced rule file exists under `open-code-review/assets/`.

The script and `post_review.py` are Python 3, standard library only, and must stay that way (they run in stock `python:3.11-alpine` / `node:20` images).

## Repository CI and releases

`.gitlab-ci.yml` runs only on tags:

- `check-description` / `check-readme` — GitLab catalog publishing prerequisites.
- `check-assets` — fails when an asset is broken.
- `create-release` — publishes a release on numeric tags (e.g. `1.0.0`); this tag is what consumers pin.

Releasing: update `CHANGELOG.md` (Keep a Changelog, SemVer), then push a numeric tag. Keep the README usage example's `@<tag>` in sync with the released version. Push the branch and the tag to the `github` remote as well, because the assets are fetched from there.

## Non-obvious component internals (do not regress)

- **OCR version is pinned** to `@alibaba-group/open-code-review@1.13.9` and `OCR_NO_UPDATE=1` is set, because the launcher's background self-update races `ocr review` (deletes `bin/ocr.js` mid-run → ENOENT). Keep the pin; bump it deliberately and test.
- **LLM protocol is pinned to `anthropic`** via `ocr config set llm.protocol anthropic` (suits the Metis endpoint). Do not follow it with `ocr config set llm.use_anthropic false` — that mirrors the protocol back to `openai`.
- **Fork MR support**: the diff target is `CI_COMMIT_SHA` (not `CI_MERGE_REQUEST_SHA`), and the target branch is fetched explicitly because the runner only checks out one ref. Fork MR titles are never used as `--background` context (submitter-controlled prompt injection surface).
- **`post_review.py`** is the CI-layer glue: transport-agnostic `publish()` driven by an injectable `Poster` (`GitLabPoster` / `DryRunPoster`), so the pure functions (comment formatting, routing policy, incremental IoU overlap, diff-hunk parsing) are unit-testable without network or sleeps. It is stdlib-only (`json`, `urllib`). Key mechanisms: idempotent posting via per-comment `<!-- ocr-... -->` id tags with reconciliation before retry, rate-limit pacing driven by `RateLimit-Remaining`/`Retry-After`, sticky summary upsert via the `<!-- ocr-summary -->` marker, and a 400-fallback that parses MR diffs to prove a comment out-of-diff before dropping it. Model output is untrusted: free text goes through `escape_quick_actions` (multi-line) or `single_line` (mid-line values) and code through `safe_fence` before it is posted, so it cannot run GitLab quick actions; every request has a socket timeout (`OCR_REQUEST_TIMEOUT`); and `main()` exits non-zero when OCR produced no usable result or the summary note could not be written (`publish()` reports `summary_written`). Do not regress these.
- **Review rules** (`open-code-review/assets/rules/*.md`): entries in `ocr-rules.json` are first-match-wins in declaration order — keep the `**/*` catch-all last. The rule content mirrors the `review-mr` skill's `SKILL.md` (and `kotlin.md` mirrors its `kotlin-checklist.md`); keep them in sync when either changes.
- **Rule resolution** in a consumer job: explicit `OCR_RULE` (fails the job if missing) → the repo's own `ci/ocr-rules.json` → the bundled Tapsell rules. The job fails fast when `OCR_LLM_MODEL` (and URL/token) are unset, and posts OCR stderr to the MR summary before failing on a non-zero OCR exit.

Git/MR/Jira workflows are covered by the `tapsell-git:*` skills — invoke them (not raw `glab`/`git` commands) when creating branches, commits, MRs, or issues for this project.
