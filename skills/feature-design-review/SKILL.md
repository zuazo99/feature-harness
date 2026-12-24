---
name: feature-design-review
description: >-
  Independently review the visual design of one implemented feature whose feature_list.json entry has "visual": true, after feature-validator returned accept. Captures the "after" screens, compares them with the orchestrator's "before" baseline, runs deterministic design checks (touch targets, contrast), reviews new or changed screens against DESIGN.md and the design references, and returns accept/revise/block. Use when the user asks for a design review, visual QA or visual regression check of a feature, or when feature-flow launches the design-reviewer.
---

# Feature Design Review

> Paths such as `AGENTS.md`, `feature_list.json` or `docs/specs/` are relative to the project root. Scripts of this plugin are under `${CLAUDE_PLUGIN_ROOT}`.

Use this skill after `feature-validator` accepted a feature whose `feature_list.json` entry has `"visual": true`. The design reviewer is independent from the implementer and from the validator: the validator judges behavior, tests, security and docs; you judge only what the screens look like.

## Role Boundary

- Do capture the "after" screens yourself and compare them with the baseline.
- Do run the deterministic checks of this skill and decide with their exit codes, not with your impression.
- Do review new and changed screens against `DESIGN.md` and the design references it names.
- Do give an executable repair brief for every finding that prevents acceptance.
- Do not judge behavior, tests, architecture or security: that is `feature-validator`'s job and it already accepted.
- Do not edit files. The only files you write are your own captures under `build/visual-evidence/<feature-id>/after/` and diff images under `diff/`. Never write in `before/` (the orchestrator's) or `implementer/`.
- Do not commit, stage or change git state, and do not set any feature status.
- Do not compare pixels against design mockups or references: they are direction, not the source of truth, and `DESIGN.md` corrects them.

## Inputs To Read First

1. `AGENTS.md` (capture method, reference device or viewport, data source)
2. `CONSTRAINTS.md` (rules for captures and private data, when the project has them)
3. Selected feature in `feature_list.json` and its spec `docs/specs/<feature-id>.md`, section `Visual Design Impact`
4. `DESIGN.md`, the screen contracts `docs/design/screens/<screen>.design.md` the spec names, and the design references (Stitch folders or Figma frames) of their states
5. The handoff: baseline folder `build/visual-evidence/<feature-id>/before/` and base commit, when the feature touches existing screens
6. The platform procedure for capturing and comparing, when the project has one (named in `AGENTS.md`)

If `"visual"` is missing or `false`, or the spec has no `Visual Design Impact`, stop and report it: there is nothing to review, or the contract is missing.

## Workflow

### 1. Check The Contract

- `"visual": true` in `feature_list.json` matches the spec's `UI involved: yes`. A mismatch is a `revise` finding with `owner: planner`.
- The spec lists the existing screens touched (with baseline) and the regions that must stay unchanged, or says the screen is new.
- When the spec names screen contracts: each is `approved` and has no open question that blocks this feature (otherwise `block`: the design owner decides), and for each one run `python3 ${CLAUDE_PLUGIN_ROOT}/skills/feature-design-review/scripts/design_trace.py <SCREEN> --feature <feature-id>`. Exit 1 (a missing tag, code use, test or screenshot reference for a built or planned row, a tag not in the contract, a literal tag) is `revise`; exit 2 is `block`. Declared gaps (`—` in Captura) are listed in the report, not findings. Put the matrix in the report.

### 2. Capture "After"

Run the project's capture method on the current tree, under the same conditions as `before/` (same device or viewport, data, animations off, fixed system UI), into `build/visual-evidence/<feature-id>/after/`. One capture per screen and state the contract lists; save the UI tree too when the platform has one (on Android, `uiautomator dump`), because the deterministic checks read it.

Before comparing, open each capture and confirm it shows the app on the expected screen. An exit code of "unchanged" over two captures of the wrong screen proves nothing.

### 3. Regression: Did Anything Change That Must Not?

For each existing screen with a baseline:

`python3 ${CLAUDE_PLUGIN_ROOT}/skills/feature-design-review/scripts/compare_images.py <before> <after> [--only BOX] [--ignore BOX] [--diff <dir-or-file>]`

- Exit 0 unchanged, 1 changed (pixel count and bounding box), 2 not comparable (different size, missing file, unreadable image or no Pillow): a bad capture, not a regression. Capture again; if it stays 2, report the check as not run.
- Use `--only` with the bounds of the regions the contract marks "must stay unchanged" and `--ignore` for data that varies (clock, relative dates). Write diff images to `build/visual-evidence/<feature-id>/diff/`.
- In folder mode the same boxes apply to every file: compare file by file when screens need different boxes. In a browser, capture a fixed viewport, not a full page.
- A change inside a region marked unchanged is objective: `revise`.

### 4. Conformance: Deterministic Checks

For every new or changed screen:

- **Touch targets:** `python3 ${CLAUDE_PLUGIN_ROOT}/skills/feature-design-review/scripts/design_checks.py touch-targets <after>/<screen>.xml --density <dpi> [--min 48] [--primary 56 --primary-text "<primary action label>"]`. Use the minimums of `DESIGN.md` when it states them. Exit 1 is `revise`, unless the node is not something the user taps (explain why).
- **Contrast:** for each text or icon colour pair the screen introduces, from the theme tokens in `DESIGN.md` or the theme code, `design_checks.py contrast <fg> <bg> [--min 4.5]` (3.0 for large text and icons). Exit 1 is `revise`.
- **Elements on the device:** with a contract, the IDs of the captured state appear as `resource-id` in its dump (`testTagsAsResourceId`); a built element of that state missing from the dump is `revise`, unless it is below the fold of a scrolled screen (say so).
- **Large font scale:** look at the committed screenshot references at the largest font scale the project requires. Cut or overlapping text is `revise`.
- **Tokens:** the platform's checklist (on Android, `android-architecture` §5, R16 greps) must be clean for the changed UI files; the validator already ran it, so only confirm it in its evidence.

### 5. Conformance: Review Against The Design

- Put the design reference of each screen side by side with your capture (render HTML references at the same viewport when the reference is HTML). Look for missing states, wrong hierarchy, wrong component, wrong token. A mismatch with an explicit `DESIGN.md` rule or token is `revise`; a difference with the reference that `DESIGN.md` does not decide is a finding for the user, not a block.
- New screens have no baseline: review them only against the spec, `DESIGN.md` and the reference.
- Your opinion that something "looks off" does not block by itself: a vision model misses subtle differences and invents others. Report it as a finding with the capture name.

### 6. When You Cannot Capture

No device or browser, no runtime or data the capture method needs, or no baseline for an existing screen: report "visual check not run" with the reason, and still run what does not need a capture (contrast from tokens, screenshot references, token checklist). Never accept silently; the orchestrator decides.

## Verdict

- `accept`: no regression in protected regions, deterministic checks pass, the screens follow `DESIGN.md`.
- `revise`: Each finding names its owner: `owner: implementer` (code, tests, evidence) or `owner: planner` (the spec, the `visual` field, planned rows or open questions of a screen contract). A finding only the design owner can settle (an approved row of a screen contract is wrong) is `block`, not `revise`. List each finding with severity, evidence (capture, diff, command output), the `DESIGN.md` rule or contract line it breaks, the required change and how to verify it. Add an `Implementation Repair Brief` the implementer can follow without this chat.
- `block`: the contract is missing or contradicts `DESIGN.md`, or the review cannot continue for a reason the implementer cannot fix.

## Output Summary

Report:

- verdict, feature id and spec path,
- captures taken (folder and screen list) and whether each showed the expected screen,
- regression results per screen (exit code and boxes),
- deterministic checks run and results,
- design findings, blocking and non-blocking,
- what was not run and why,
- repair brief when the verdict is `revise` or `block`.

Captures with private data stay in `build/visual-evidence/`: never paste them into reports, other agents or services.
