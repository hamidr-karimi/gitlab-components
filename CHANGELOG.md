# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).
Each version matches a numeric tag on `git.tapsell.ir/components/ads`; consumers
pin the component by that tag (`open-code-review@<tag>`).

## [1.0.0]

### Added

- Initial version of the `open-code-review` CI/CD component, which reviews a
  merge request with [OpenCodeReview](https://github.com/alibaba/open-code-review)
  and posts the findings as discussions on the MR diff.
- Tapsell review rules — conventional comments with `(severity, category)` —
  for common, Gradle, and Kotlin code, bundled with the component.
- Component inputs: `job_name`, `stage`, `job_image`, and `rules`. The review
  job is `when: manual` with `allow_failure: true` by default and never blocks
  the pipeline.
- LLM provider configuration: `anthropic` API protocol (pinned), custom auth
  header, extra request headers and body, and request timeout.
- Review behavior: background context, output language, review concurrency,
  and custom rules via `OCR_RULE`.
- GitLab API retry and pacing with exponential backoff and
  `RateLimit-Remaining` awareness, and a per-request timeout
  (`OCR_REQUEST_TIMEOUT`).
- Publication behavior: sticky summary note, incremental reviews, routing
  low-severity findings or selected categories to the summary, and
  `OCR_FAIL_ON_SEVERITY`.
- Failure handling: an OCR failure posts an error note (OCR's message and
  stderr) to the MR summary, and the job fails when OCR fails or when the
  review cannot be published to the MR.
- Model output is escaped so that it is not interpreted as GitLab quick
  actions (`/approve`, `/merge`, ...).
- Job outputs: raw `ocr review` JSON, stderr log, and an `ocr-stats.env`
  dotenv report with `OCR_COMMENTS_*` counts and `OCR_SUMMARY_URL`.
- Fork MR support via the `CI_COMMIT_SHA` diff target.
- The review job fetches `post_review.py` and the review rules from
  `open-code-review/assets/` in the `main` branch of the repository's GitHub
  copy when it runs, instead of embedding them in the template.
- `check-assets.py`, which verifies that `post_review.py` parses, that
  `ocr-rules.json` is valid, and that every rule file it references exists.
- Repository CI: `check-description`, `check-readme`, and `check-assets` jobs,
  plus `create-release` on numeric tags.

