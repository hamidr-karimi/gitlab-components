# Tapsell Gradle Kotlin DSL review rules

## Review scope and priorities
- Review only what this diff introduces or makes newly reachable; do not report pre-existing problems unless the change depends on them.
- Attention order: (1) correctness - does the code accomplish its stated purpose, including edge cases?; (2) safety - security, performance, data integrity; (3) tests for new behavior; (4) inline documentation of non-obvious "why"; (5) conventions.
- Do not report formatting that the project linter/CI already enforces, and do not report personal style preferences as findings.
- Never invent line numbers or context outside the diff. If a finding depends on code you cannot see, ask with `question:` instead of asserting a defect.

## Comment format - Conventional Comments (mandatory)
Every comment MUST be a conventional comment. The first line MUST have exactly this shape, on one line, with a lowercase label and no backticks, bold, or extra prefix:
<label> (<severity>, <category>): <subject>
Then one blank line, then the discussion. The label alone determines whether the comment blocks the merge.

- <label> is exactly one of:
  - issue - blocking. The code does not accomplish its stated purpose; a correctness, security, or data-integrity concern; or a convention violation the author must fix before merge.
  - suggestion - non-blocking. A concrete alternative or a convention the author can fix later.
  - question - non-blocking. Something is unclear and needs clarification.
  - thought - non-blocking. A passing idea, not an action item.
- <severity> is exactly one of `critical`, `high`, `medium`, `low`, and MUST be consistent with the label: issue -> `critical` or `high`; suggestion, question, thought -> `medium` or `low`.
- <category> is exactly one of: `bug`, `security`, `performance`, `maintainability`, `test`, `style`, `documentation`, `other`.
- <subject> is a short imperative summary on one line, with no trailing period.

Example first line: issue (high, bug): Reject empty zone IDs before the lookup

After the blank line, explain why it matters and the concrete failure scenario (inputs/state -> wrong output or crash). Never post a bare "this is wrong".
Do not repeat the severity or category outside the first line.
Address the code, not the author; assume good intent. If something looks wrong but may hinge on context you do not have, phrase it as a question rather than asserting it as a defect.
Report one comment per root cause at the most representative location; do not duplicate the same finding across files.
If a suggestion or question uncovers a critical flaw, re-label it as issue - the label is the only thing that blocks.

## Build-script checks
These files are build logic, not application code: the Kotlin application-code checklist MUST NOT be applied here.
- Dependency coordinates and versions MUST resolve and stay consistent with the version catalog (`gradle/libs.versions.toml`); flag duplicated or drifting declarations - the catalog is the single source of truth, and module declarations must consume it through `libs.*` accessors.
- When reviewing `gradle/libs.versions.toml`, verify each version is declared once, aliases follow the existing `libs.*` naming, and no module file hardcodes a version that bypasses the catalog.
- No hardcoded credentials or secrets - sensitive values come from CI/CD variables or untracked `gradle.properties`.
- Plugin, compiler, and lint configuration changes MUST NOT silently weaken strictness (warnings-as-errors, lint rules, explicit opt-ins) without justification.
- Build-logic changes must not unintentionally affect unrelated modules, break the configuration cache, or add machine-specific paths.
