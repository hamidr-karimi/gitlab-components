# Tapsell Kotlin review rules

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

## Scope of application
- Apply this checklist to production Kotlin under `src/main`. For changes under `src/test`, review test correctness and clarity instead: production-only MUSTs (public immutability, domain purity, DTO/domain separation, no mutable top-level state) do not apply to test fixtures, and `!!` is permitted in tests.

## Core Kotlin
- MUST NOT use `!!` in main code; prefer `?.`, `?:`, `takeIf`/`takeUnless`.
- Scope functions only when they clarify data flow: `let` for nullable transforms, `apply` for object init, `run`/`with` for non-null `this` semantics, `also` for transparent side effects only - no business logic inside `also`.
- PREFER single-expression function syntax for one-expression functions.
- Domain logic MUST be pure: same inputs -> same outputs, dependencies passed explicitly, no hidden state (time, random, globals, env vars), no mutation of inputs or captured state.
- Side effects MUST be isolated at application boundaries - no I/O, repositories, or loggers inside domain logic; app-layer logging/metrics must not alter business outcomes or control flow.
- Use effect verbs (`load`, `save`, `publish`) for side-effecting functions and domain verbs (`calculate`, `validate`, `to...`) for pure logic.
- Extensions MUST stay pure and domain-meaningful - no side effects hidden inside them.
- PREFER `tailrec` for natural recursion; flag non-tail recursion that risks stack overflow.

## State and domain modeling
- Data class properties MUST be `val`; MUST NOT expose `MutableList`/`MutableMap` in public APIs (use backing-property/backing-field patterns instead).
- `val` for all public properties on any class, not just data classes.
- No mutable top-level or `object` properties; shared mutable state must use thread-safe primitives (`AtomicLong`, `StateFlow`).
- PREFER `copy()` over mutation. AVOID `lateinit` - constructor injection preferred, `lazy` as fallback; framework-required `lateinit` is acceptable.
- Local mutation MAY be used when it does not escape the function scope and preserves referential transparency.
- Data classes are value objects: no side effects (I/O, DB calls) inside them.
- Model domain states with sealed types / enums / value classes, not primitives; choose the narrowest fitting type deliberately (sealed interface vs sealed class vs enum are not interchangeable). No `Pair`/`Triple` in domain signatures.
- AVOID operator overloading unless the meaning is clear and consistent with common usage.
- DTOs and domain models MUST be separated with explicit mapping; no transport/persistence concerns leaking into domain models.
- Cross-service IDs, money types, and shared enums MUST NOT be redefined locally: use the shared `domain-types` module when the service depends on it, otherwise define each concept once as a dedicated value class.

## Error handling and boundaries
- Use `T?` for single-failure-mode absence; `Either<SealedError, T>` for named business failures (sealed left types - never raw strings or `Throwable`s); `EitherNel` for accumulated validation.
- PREFER the `either { }` DSL with `.bind()` over nested `flatMap` chains.
- PREFER `Either.catch { }` at I/O boundaries; map exceptions to typed errors immediately - raw `Throwable`s MUST NOT leak past the infrastructure layer.
- Map typed failures to protocol-appropriate responses at application boundaries (controllers, consumers).
- `throw` only for unrecoverable states, programming errors, or framework-required exception flow - exceptions are not business-logic control flow.
- `Either` results MUST NOT be discarded.
- Entry points MUST have a global last-resort exception handler: log the full stack, return a generic response, never expose internal details.
- NEVER swallow or translate coroutine `CancellationException`.

## Concurrency and resource management
- Structured concurrency only - no `GlobalScope`; fire-and-forget from the application-level `ioBackgroundScope` bean (injected as a `CoroutineScope`), concurrent work inside `coroutineScope { }`.
- Suspend, don't block - `delay()` not `Thread.sleep()`; blocking calls wrapped in `withContext(dispatchers.io)`.
- Dispatcher by work type: request-path I/O on `CoroutineDispatchers.io`, CPU-bound work (JSON parsing, scoring, pricing, filtering, ranking) on `CoroutineDispatchers.cpu` (e.g. `withContext(dispatchers.cpu)`), background fire-and-forget via the injected `ioBackgroundScope`.
- Independent I/O MUST run in parallel via `async`/`awaitAll`, not sequential awaits.
- Coroutine exceptions MUST be handled (launch handlers, try/catch around `await()`); timeout-wrap I/O and return a sensible default.

## Performance and collections
- No performance-driven complexity without evidence (profiling, benchmarks, telemetry).
- Collection pipelines use standard operators (`map`, `filter`, `associateBy`, ...) with no external accumulators mutated inside them; pipeline lambdas small and side-effect free.
- `Sequence` only when laziness/short-circuiting is needed - never by default.
- Be allocation-aware in hot paths (boxing, lambda capturing, intermediate collections, string building), but optimize only when measured.
- CPU-vs-memory tradeoffs must be deliberate and evidence-based.
- `parMap` MAY be used for independent items only when parallelism measurably helps - never a default.

## Precedence over the built-in Kotlin rules
These project rules supersede the built-in Kotlin checks where they conflict; report only the project rule. In particular, do NOT report: use of eager collection operators instead of `Sequence` (Sequence only when laziness/short-circuiting is needed), missing `const val`, missing `inline`, missing `@JvmStatic`/`@JvmOverloads`, or other micro-optimizations - performance complexity requires evidence (profiling, benchmarks, telemetry).
