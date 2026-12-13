# Open Code Review

CI/CD component that reviews a merge request with [OpenCodeReview](https://github.com/alibaba/open-code-review)
(OCR) and posts the findings as discussions on the MR diff, driven by the
Tapsell review rules (conventional comments with `(severity, category)`).

## Usage

Add the component to an existing `.gitlab-ci.yml`:

```yaml
include:
  - component: git.tapsell.ir/components/ads/open-code-review@1
    inputs:
      stage: review
```

The review job runs on merge request events, is started by hand and never
blocks the pipeline. The pipeline must define the stage the input points at (`review` by default).

The job fetches its own `post_review.py` and review rules from this
repository's GitHub copy when it runs, so a consumer repository only adds the
`include:` above and the variables below. The runner needs outbound HTTPS access
to `github.com`. The assets come from the `main` branch there, not from the
component tag a consumer pins, so every review runs the latest
`open-code-review/assets/`.

## Inputs

| Input          | Default                                                                          | Description                                                                                                                                                                                        |
|----------------|----------------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `job_name`     | `review`                                                                         | Name of the review job.                                                                                                                                                                            |
| `stage`        | `review`                                                                         | Pipeline stage of the review job. The stage must exist in the pipeline.                                                                                                                            |
| `job_image`    | `node:20`                                                                        | Image the review job runs in. It needs bash, git, Node.js with npm (installs OpenCodeReview) and Python 3 (runs `post_review.py`).                                                                 |
| `rules`        | Any MR event, `when: manual`, `allow_failure: true`                              | Job rules. Override to change when the review runs.                                                                                                                                                |

## Required CI/CD variables

Set these in the consumer project: Settings → CI/CD → Variables.

| Variable             | Description                                                                   |
|----------------------|-------------------------------------------------------------------------------|
| `OCR_LLM_URL`        | LLM API endpoint (e.g. `https://api.openai.com/v1/chat/completions`).         |
| `OCR_LLM_AUTH_TOKEN` | Authentication token for the LLM API (mark as "Masked").                      |
| `OCR_LLM_MODEL`      | Model name. OCR has no built-in default; the job fails fast if this is unset. |

## Optional CI/CD variables

### LLM provider configuration

| Variable                | Description                                                                                 |
|-------------------------|---------------------------------------------------------------------------------------------|
| `OCR_LANGUAGE`          | Review output language (e.g. `English`, `Chinese`). Default: OCR's built-in default.        |
| `OCR_LLM_AUTH_HEADER`   | Custom auth header name (e.g. `x-api-key`).                                                 |
| `OCR_LLM_EXTRA_HEADERS` | Extra request headers, `K=V,K=V`.                                                           |
| `OCR_LLM_EXTRA_BODY`    | Extra request-body JSON object. Overrides the default `{"thinking": {"type": "disabled"}}`. |
| `OCR_LLM_TIMEOUT`       | LLM request timeout in seconds. Unset = OCR's default.                                      |

### Review behavior

| Variable                 | Description                                                                                                                                                                                              |
|--------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `OCR_REVIEW_CONCURRENCY` | Max concurrent file reviews (default: `8`).                                                                                                                                                              |
| `OCR_BACKGROUND`         | Background context for the LLM. When unset, the MR title is used for same-project MRs; fork MR titles are never trusted.                                                                                 |
| `OCR_RULE`               | Path to a custom rules JSON file. Defaults to the repo's `ci/ocr-rules.json` when present, else the Tapsell rules bundled with this component. An explicit `OCR_RULE` that does not exist fails the job. |

### GitLab token

| Variable           | Description                                                                                                                                                                                            |
|--------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `GITLAB_API_TOKEN` | GitLab Project/Group Access Token with `api` scope and the Reporter role (enough to comment; it cannot approve or merge). Falls back to `CI_JOB_TOKEN` if not set; if nothing can post, the job fails. |

### Retry / pacing

| Variable                         | Default | Description                                                                      |
|----------------------------------|---------|----------------------------------------------------------------------------------|
| `OCR_RETRY_BASE_DELAY`           | `2000`  | Base delay (ms) for exponential backoff on rate-limit retries.                   |
| `OCR_MAX_RETRIES`                | `3`     | Max retry attempts per comment on rate-limit or transient errors.                |
| `OCR_MAX_RETRY_DELAY`            | `60000` | Maximum delay (ms) per single retry.                                             |
| `OCR_REQUEST_TIMEOUT`            | `30000` | Per-request timeout (ms) for GitLab API calls, so a stall cannot hang the job.   |
| `OCR_SUCCESS_DELAY`              | `2000`  | Delay (ms) after a successful comment post.                                      |
| `OCR_FAILURE_DELAY`              | `1000`  | Delay (ms) after a non-rate-limit failure.                                       |
| `OCR_RATE_LIMIT_THRESHOLD`       | `10`    | Slow down proactively when `RateLimit-Remaining` is at/below this. `0` disables. |
| `OCR_READ_SUCCESS_DELAY`         | `500`   | Delay (ms) after each successful read API call.                                  |
| `OCR_READ_LOW_REMAINING_SPACING` | `5000`  | Longer read spacing (ms) when at/below the threshold.                            |

### Publication behavior

| Variable                            | Default | Description                                                                      |
|-------------------------------------|---------|----------------------------------------------------------------------------------|
| `OCR_STICKY_SUMMARY`                | `true`  | Update the summary note in place across runs.                                    |
| `OCR_INCREMENTAL`                   | `false` | Skip comments whose line range overlaps prior bot discussions.                   |
| `OCR_INCREMENTAL_OVERLAP_THRESHOLD` | `0.6`   | IoU threshold (0–1) for multi-line overlap.                                      |
| `OCR_ROUTE_SEVERITY_BELOW`          | unset   | Route findings at/below this severity to the summary note (e.g. `low`).          |
| `OCR_ROUTE_CATEGORIES`              | unset   | Comma-separated categories to route to the summary (e.g. `style,documentation`). |
| `OCR_FAIL_ON_SEVERITY`              | unset   | Fail the job when a comment's severity is at/above this level (e.g. `critical`). |

## Review rules

Resolution order when the job starts:

1. `OCR_RULE` when set — fails the job if the file does not exist.
2. `ci/ocr-rules.json` in the consumer repository, when present. A repo that
   already ships its rules keeps them.
3. The Tapsell rules bundled with this component (`open-code-review/assets/ocr-rules.json` and
   `open-code-review/assets/rules/*.md`).

## Outputs

Written under `.ocr/` and uploaded as artifacts (also exposed to downstream
jobs via the dotenv report):

| Output                 | Description                                                                                       |
|------------------------|---------------------------------------------------------------------------------------------------|
| `.ocr/ocr-result.json` | Raw `ocr review --format json` output.                                                            |
| `.ocr/ocr-stderr.log`  | OCR stderr — also posted to the MR summary when OCR crashes.                                      |
| `.ocr/ocr-stats.env`   | Dotenv report: `OCR_COMMENTS_{TOTAL,INLINE,SUMMARY,ROUTED,SKIPPED,FAILED}` and `OCR_SUMMARY_URL`. |

## Job behavior

- `when: manual` with `allow_failure: true` by default: the review never blocks
  the pipeline, and it can be started by hand.
- `interruptible: true` and a per-MR `resource_group`, so re-running supersedes
  an in-flight review of the same MR.
- Fork MR support: the diff target is `CI_COMMIT_SHA`, which resolves the
  source commit of forked MRs. Some GitLab versions also need Project Settings
  → CI/CD → General pipelines → "Run pipelines in the parent project for merge
  requests from forked projects".
- When OCR fails (a non-zero exit, with or without a JSON result), the MR
  summary becomes an error note with OCR's message and stderr, and the job
  then fails with OCR's exit code. `OCR_FAIL_ON_SEVERITY` additionally fails
  the job when a finding is severe enough.
- The job also fails when the review cannot be published to the MR (no token,
  an expired or under-privileged token, GitLab unreachable) instead of
  passing silently. The output of `post_review.py` in the job log says why.
- Text written by the model is untrusted: lines that start with `/` and a
  command name are escaped before posting, so a prompt-injected review is not
  interpreted as GitLab quick actions such as `/approve` or `/merge`.

## How the component is built

A CI/CD component is only its template file, so `post_review.py` and the review
rules are not part of it. The first step of the review job fetches this
repository's GitHub copy (the `OCR_ASSETS_REPO` and `OCR_ASSETS_REF` variables
in the template: the `main` branch of
`https://github.com/hamidr-karimi/gitlab-components`) into `$OCR_COMPONENT_DIR`
and runs them from its `open-code-review/assets/` directory. The job log prints
the commit it fetched.

- The template is served by GitLab at the tag a consumer pins; the assets are
  served by GitHub's `main`. Push every change to `open-code-review/assets/` to
  GitHub too: the `main` branch on GitHub is what the next review in every
  consumer runs, and a commit that only exists on `git.tapsell.ir` is never
  fetched.
- `python3 open-code-review/scripts/check-assets.py` verifies the assets are
  valid: `post_review.py` parses, `ocr-rules.json` is valid JSON and every rule
  file it references exists (also runs as the `check-assets` CI job).

## Repository CI

- Runs on the default branch, MRs, and tags.
- `check-description` requires a project description (Settings → General).
- `check-readme` requires this file.
- `check-assets` fails when an asset is broken.
- `create-release` publishes a release on numeric tags (e.g. `1.0.0`).

## Contribute

- [CHANGELOG.md](CHANGELOG.md) — release notes.
- CI/CD components: https://docs.gitlab.com/ee/ci/components/
- OpenCodeReview: https://github.com/alibaba/open-code-review
