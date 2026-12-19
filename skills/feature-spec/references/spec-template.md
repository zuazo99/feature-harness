# Feature Implementation Spec Template

Use this structure for `docs/specs/<feature-id>.md`.

```md
# Feature Implementation Spec: <feature title>

## Source Feature

- `id`: <feature-id>
- `area`: <area>
- `depends_on`: <feature ids this feature depends on>
- `status`: <status at planning time>
- `source`: `feature_list.json`

## Goal

<One or two paragraphs describing the outcome this feature must enable.>

## Non-Goals

- <Behavior or technical work explicitly outside this slice.>
- <Adjacent feature that must not be pulled in.>

## Job Story

When <situation/context>,
I want to <motivation/action>,
so I can <expected outcome>.

## Users And Permissions

- <Actor/role>: <allowed behavior and constraints>

## Acceptance Scenarios

### Scenario 1: <happy path name>

Given <initial state>
When <user/system action>
Then <observable result>

### Scenario 2: <edge/error path name>

Given <initial state>
When <user/system action>
Then <observable result>

## Repository Research

### Files Inspected

- `<path>` — <why it matters>

### Existing Patterns To Follow

- <Pattern, convention, command, or architectural choice found in the repo.>

### Current Gaps

- <Missing app infrastructure, missing command, missing table, unknown integration, etc.>

## Technical Approach

<Describe the implementation strategy at a high enough level that another agent can execute it without re-planning.>

## Expected File Changes

- `<path>` — create/modify; <reason>
- `<path>` — create/modify; <reason>

If paths are provisional because the app is not bootstrapped yet, say so explicitly.

## Visual Design Impact

- UI involved: yes/no (must match `"visual": true/false` for this feature in `feature_list.json`)
- Design source: `DESIGN.md` / existing design asset / not applicable
- Screen contracts: `docs/design/screens/<screen>.design.md` rev <n> (approved | draft: blocks the implementer)
- Delta (IDs): añade <SCREEN.element>, cambia <SCREEN@state>, quita <…>; rows planned as `previsto: <feature-id>`
- Screens or states affected: <list>
- New design artifact required: yes/no — <reason>
- Existing screens or states touched (before-capture needed): <list, or "none: new screen, reviewed against DESIGN.md only">
- Must stay visually unchanged: <screens, components or regions this feature must not alter>
- Capture method: the project's, named in `AGENTS.md`; the spec does not repeat it
- Design review (`feature-design-review`, when UI is involved): design references per screen, primary actions (for the 56 dp touch-target check, when the design doc asks for it) and new colour pairs whose contrast must be checked

If UI is involved, follow `DESIGN.md` and identify any feature-specific visual states the implementer must handle. If `DESIGN.md` is missing but needed, mark it as a planning gap rather than letting the implementer invent a visual style.

## Durable Documentation Impact

- `ARCHITECTURE.md`: create/update/not needed — <reason>
- `CONSTRAINTS.md`: create/update/not needed — <reason>
- `AGENTS.md`: update/not needed — <reason>
- Other docs: <path or none> — <reason>

Use these rules:

- Update `AGENTS.md` only when the agent workflow, startup path, or repo-wide operating rules change.
- Create or update `ARCHITECTURE.md` when this feature establishes or changes domains, layers, runtime surfaces, dependency direction, adapters/providers, or other architectural boundaries.
- Create or update `CONSTRAINTS.md` when this feature introduces a durable MUST/MUST NOT rule that future agents must obey.
- Avoid duplicating product behavior already captured in discovery docs unless the implemented behavior changes the source of truth.

## Implementation Plan

1. <First implementation step.>
2. <Second implementation step.>
3. <Final integration/update step.>

## Implementation Tasks

- [ ] <Small executable task.>
- [ ] <Small executable task.>
- [ ] <Small executable task.>

## Verification Plan

- <Command or manual scenario to run.>
- <Expected result.>
- If the repo has a persistent E2E command such as `pnpm test:e2e` and this feature changes user-visible behavior, authentication, authorization, routing, or API flows, add or update focused E2E coverage and include the E2E command here. If E2E is not appropriate, state why.

For `init.sh`, be explicit:

- `./init.sh` should execute the non-blocking standard gate for the current repo state.
- `./init.sh` must not start long-running processes such as `pnpm dev`.
- It may print manual follow-up commands after the non-blocking checks pass.

## Evidence To Capture

- <Command output, screenshot, test name, log line, or manual result to record in `feature_list.json` or `PROGRESS.md`.>

## Validator Checklist

- [ ] Implementation stays within this feature's scope.
- [ ] Acceptance scenarios pass.
- [ ] Verification evidence is present.
- [ ] Persistent E2E coverage was added/updated when the feature has an observable user/API flow and an E2E harness exists, or the spec explains why it is not needed.
- [ ] If UI changed: E2E ran when the project's rule requires it, and `"visual"` in `feature_list.json` matches this spec.

## Design Review Checklist (only when UI is involved)

- [ ] No change in the regions marked unchanged (before/after comparison), or the visual check was reported as not run with a reason.
- [ ] Touch targets and contrast checks pass for new or changed screens.
- [ ] New or changed screens follow `DESIGN.md`; differences with the design references are reported.
- [ ] `feature_list.json` and `PROGRESS.md` were updated correctly.
- [ ] No unrelated product behavior or extra feature work was added.
```
