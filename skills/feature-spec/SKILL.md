---
name: feature-spec
description: Create an implementation-ready specification for one feature from feature_list.json. Use when the user asks to plan a feature, create a feature spec, apply lightweight SDD/spec-driven development, prepare work for another implementation agent, or generate specs/tasks/technical plan from the feature list. If no feature id is provided, select the first dependency-ready feature in feature_list.json order that is neither passing nor accepted.
---

# Feature Spec

> Paths such as `AGENTS.md`, `feature_list.json` or `docs/specs/` are relative to the project root. Scripts of this plugin are under `${CLAUDE_PLUGIN_ROOT}`.

Use this skill to turn one harness feature into an implementation-ready contract for another agent. The output is not a PRD and not implementation code. It is a planning artifact that lets a future implementation session execute with minimal rediscovery, and lets a later validation session judge the result.

## Hard Rules

- Plan exactly one feature per run.
- Do not implement code.
- Do not modify application source files.
- Do not generate specs for every feature unless the user explicitly asks after this skill finishes.
- Create or update only `docs/specs/<feature-id>.md` by default, plus the selected feature's `visual` field in `feature_list.json` (step 3) and, for a visual feature, the screen design contracts it needs (next rule).
- Screen design contracts (`docs/design/screens/<screen>.design.md`, template `references/screen-design-template.md`) belong to the design owner. The planner may: write a new screen's contract as `status: draft`; add to an existing one only rows `previsto: <this feature>` and open questions (`Bloquea: <this feature>`). It never changes or removes other rows, the status or the revision. An element the feature needs that the design owner has not decided is an open question, never an invented row.
- Every feature in `feature_list.json` has a boolean `visual`: `true` when the feature changes or adds anything the user sees on a screen (new screen, changed component, changed state), `false` otherwise. The orchestrator routes on it: `true` means a design review after validation and, for existing screens, a before-capture.
- If the feature id is not provided, select the first feature in `feature_list.json` order whose status is neither `passing` nor `accepted` and whose `depends_on` prerequisites are satisfied.
- If a feature is too broad to plan cleanly, stop and recommend splitting it in `feature_list.json` instead of producing a vague spec. Rough signal: it needs more than one data model plus one user flow, or the spec would clearly exceed the 100-250 line target.
- Treat the spec as a contract between agents: planner -> implementer -> validator.
- Prefer concrete repository findings over assumptions. If something was not inspected, say so.

## Inputs To Read First

1. `AGENTS.md`
2. `PROGRESS.md`
3. `feature_list.json`
4. Existing feature spec if present: `docs/specs/<feature-id>.md`
5. Product/discovery docs as needed:
   - `CONTEXT.md`
   - `docs/product-brief.md`
   - `docs/domain-model.md`
   - `docs/user-and-access-model.md`
   - `docs/technical-discovery.md`
   - `docs/mvp-scope.md`
   - `DESIGN.md` when the selected feature has UI or visual behavior
   - `docs/design/screens/<screen>.design.md` of every screen the feature touches
   - `docs/risks-and-open-questions.md`
   - `docs/adr/*.md`
6. Existing application files relevant to the selected feature. Inspect enough of the repo to identify expected file changes, patterns, commands, and risks.

If `feature_list.json` is missing, stop and tell the user to run the startup harness skill first.

## Workflow

### 1. Select The Feature

Use a user-provided feature id when present. Otherwise, choose the first feature in `feature_list.json` order with status other than `passing` or `accepted` whose `depends_on` prerequisites are satisfied. Prefer an `in_progress` feature over a `not_started` feature if one exists.

A dependency is satisfied when the referenced feature id exists and has status `accepted`. For legacy feature lists, a dependency with status `passing` may be treated as satisfied only when durable evidence shows independent validator acceptance. If `depends_on` is absent in an older feature list, treat it as `[]` for backward compatibility. If the first unfinished features are blocked by dependencies, skip them only when looking for a later dependency-ready feature; report the skipped blockers in the summary.

Before planning, verify the feature has enough scope information: `id`, `title`, `user_visible_behavior`, `depends_on`, and `verification`. If not, improve the feature entry only if the user explicitly asked for feature-list maintenance; otherwise stop and report the missing fields.

### 2. Research The Repository

Investigate how to implement the selected feature in this specific repo:

- current app/framework state,
- existing routes, components, modules, tests, scripts, or conventions,
- relevant data models and migrations,
- relevant API boundaries,
- relevant auth/permission patterns,
- verification commands available today,
- persistent E2E commands available today, such as `pnpm test:e2e`, when the feature has user-facing or API-flow behavior,
- gaps caused by pre-bootstrap or missing infrastructure.

Record inspected files in the spec. Do not pretend to have inspected files that do not exist.

### 3. Write The Feature Implementation Spec

Create or update `docs/specs/<feature-id>.md` using `references/spec-template.md`. For a sense of the right level of detail, look at an existing spec of an `accepted` feature under `docs/specs/`.

The spec must include:

- source feature metadata,
- goal and non-goals,
- job story or user story,
- acceptance scenarios in Given/When/Then style,
- repository research,
- technical approach,
- expected file changes,
- visual design impact when UI is involved, including, for existing screens, what must stay visually unchanged and whether a before-capture is needed (the planner specifies the visual contract; it cannot capture),
- durable documentation impact,
- implementation plan,
- implementation tasks,
- verification plan,
- evidence to capture,
- validator checklist.

Then set the selected feature's `"visual"` in `feature_list.json` (place it right after `area`) so it matches `UI involved` in the spec's `Visual Design Impact`. Change no other field of the feature list unless the user asked for feature-list maintenance.

Keep the spec concise but operational. A good default target is 100-250 lines. If it grows far beyond that, the feature may need splitting.

### 4. Quality Gate

Before finishing, check:

- A future implementer can identify exactly what to build without reading this chat.
- A future validator can decide whether the implementation satisfies the spec.
- The plan names concrete files or directories where possible.
- The tasks are ordered and executable.
- Verification includes commands or manual checks available in the repo's current state.
- If a persistent E2E command exists and the feature changes user-visible behavior, authentication, authorization, routing, or API flows, the verification plan should include adding/updating focused E2E coverage or explicitly justify why unit/integration coverage is enough.
- `"visual"` in `feature_list.json` is a boolean and matches `UI involved` in the spec.
- If UI is involved, the visual contract names the existing screens or states touched and the regions that must stay unchanged, or says explicitly that the screen is new and is reviewed only against `DESIGN.md`.
- If UI is involved, `Visual Design Impact` names each screen contract with the revision it builds on and the delta as IDs (`añade HOME.summary_card`, `cambia HOME@content`), and every ID of the delta is a row of the contract (`construido` or `previsto: <this feature>`). If a contract is `draft` or has an open question that blocks this feature, the spec says so under Unknowns: the implementer cannot start until the design owner approves.
- For shell scripts such as `init.sh`, the spec states whether the script must execute checks, print guidance, start services, or provide modes. The default harness rule is: `init.sh` executes non-blocking startup/verification checks and must not start long-running dev servers.
- Durable documentation impact is explicit: `ARCHITECTURE.md`, `CONSTRAINTS.md`, `AGENTS.md`, and other durable docs are each marked create/update/not needed with a reason.
- Non-goals prevent scope creep.
- Unknowns are explicit and do not hide blocking ambiguity.

If the spec fails this gate, revise it before reporting completion.

## Output Summary

Report:

- selected feature id,
- spec path,
- whether the feature looked correctly sized,
- key implementation risks,
- next suggested action: usually hand the spec to an implementation agent.
