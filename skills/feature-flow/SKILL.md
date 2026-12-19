---
name: feature-flow
description: Orchestrate the planner, implementer, validator, and design-reviewer workflow for one feature using the project's configured subagents. Use when the user asks to run the feature flow, continue the next available feature, delegate to planner/implementer/validator agents, or move a feature through spec, implementation, and validation.
---

# Feature Flow

> Paths such as `AGENTS.md`, `feature_list.json` or `docs/specs/` are relative to the project root. Scripts of this plugin are under `${CLAUDE_PLUGIN_ROOT}`.

Use this skill to let the main agent coordinate the project subagents:

- `planner` wraps the `feature-spec` skill.
- `implementer` wraps the `feature-implementer` skill.
- `validator` wraps the `feature-validator` skill.
- `design-reviewer` wraps the `feature-design-review` skill; it runs only for features with `"visual": true` in `feature_list.json`.

The main agent is the orchestrator. It chooses the next role, launches the right subagent, reviews the result, and keeps the same feature moving until the flow reaches an explicit stop condition.

## Hard Rules

- Work on one feature at a time.
- Do not run planner, implementer, validator, and design-reviewer in parallel for the same feature.
- Do not skip roles unless the required artifact already exists and is current.
- Do not implement work in the main agent while a subagent owns that role.
- Subagents do not create commits. The main orchestrator owns final staging and commit after validator acceptance.
- Do not treat `passing` as accepted. `passing` means implementer self-verification passed; validator `accept` is independent.
- A feature is accepted only when `validator` returned `accept`, when it has `"visual": true` `design-reviewer` also returned `accept` after it, and then the user gave an explicit OK to the acceptance request (see Human Acceptance). After that, persist acceptance by changing the selected feature status in `feature_list.json` from `passing` to `accepted` and appending concise evidence that names the independent validator acceptance.
- If `validator` or `design-reviewer` returns `revise`, route each finding to its owner (`owner:` in the repair brief): findings with `owner: planner` (spec, `visual`, planned rows or open questions of a screen contract) go first to `planner`; then findings with `owner: implementer`, plus whatever the corrected spec now asks of the code, go to `implementer`. A finding without an owner goes to `implementer`. If the planner's correction opens a design question or leaves a contract in `draft`, stop and ask the design owner, as before the first implementer.
- After any `revise` repair, route the same feature back to `validator` and then, when visual, to `design-reviewer`: the code changed, so both reviews run again. Do not stop after the repair unless the user explicitly asked for a single role step.
- At most 3 repair rounds per feature (one round = a `revise` from either reviewer, its repair and the reviews run again; count both reviewers together and note the count in `PROGRESS.md`). If the reviews after the third round still return `revise`, do not start a fourth: stop and report to the user the open findings, the repair briefs of the three rounds and what keeps failing; the user decides (another round, change the spec, split the feature or drop it).
- If `validator` or `design-reviewer` returns `block`, stop and report the blocker.
- `validator` and `design-reviewer` are read-only. Before launching each, record a content fingerprint of the working tree and compare it after it returns:
  `{ git diff HEAD --binary; git ls-files -o --exclude-standard -z | xargs -0 shasum; } | shasum`
  (`git status --porcelain` is not enough: it does not change when an already modified or untracked file changes again, such as a mutant left in place; ignored paths like `build/` stay out). A different fingerprint is a role violation: discard nothing yourself, report it and treat the verdict as not valid.
- After validation returns `accept`, stage only the accepted feature's changes and create a Conventional Commit before selecting or reporting the next feature.
- After every accepted feature pass, the main orchestrator must report what changed and how the user can try it locally. The implementer supplies raw verification notes, the validator checks they are real, and the orchestrator presents the final user-facing testing steps after the commit.
- Do not push commits unless the user explicitly asks for a push.

## Inputs To Read First

1. `AGENTS.md`
2. `PROGRESS.md`
3. `feature_list.json`
4. `docs/specs/` if present
5. `docs/validations/` if present
6. Current git status

## Feature Selection

If the user provides a feature id, use that feature.

If no feature id is provided, select in this order:

1. A feature with status `in_progress`.
2. The first `passing` feature in `feature_list.json` order; `passing` always means implemented and self-verified but not independently accepted.
3. The first feature whose status is neither `passing` nor `accepted` in `feature_list.json` order whose `depends_on` prerequisites are satisfied and that already has a spec.
4. The first feature whose status is neither `passing` nor `accepted` in `feature_list.json` order whose `depends_on` prerequisites are satisfied and that has no spec.

A feature is dependency-ready when every id in `depends_on` references a feature whose status is `accepted`. For legacy feature lists, a dependency with status `passing` may be treated as ready only when `feature_list.json`, `PROGRESS.md`, or `docs/validations/<feature-id>.md` contains explicit independent validator acceptance evidence. If `depends_on` is absent in an older feature list, treat it as `[]` for backward compatibility, but prefer adding it when maintaining the list.

If no unfinished feature is dependency-ready, report the blocking dependency ids instead of selecting a later blocked feature. When the user asks what can run in parallel, list all dependency-ready unfinished features in `feature_list.json` order.

## Role Selection

For the selected feature:

0. If the feature status is `accepted`, report that the feature is already planned, implemented, and accepted; select the next available feature if the user asked to continue.
1. If `docs/specs/<feature-id>.md` is missing or stale, run `planner`.
2. Else if the feature is neither `passing` nor `accepted`, run `implementer`, unless a screen contract its spec names (`docs/design/screens/<screen>.design.md`) is `draft` or has an open question that blocks this feature: then stop and ask the design owner (the user) to decide and approve; the implementer never starts on an unapproved design.
3. Else if the feature is `passing`, run `validator`.
4. Else if `validator` returned `accept` in this flow and the feature has `"visual": true`, run `design-reviewer`.

If a feature with UI behavior has no `visual` field, the spec is stale for this harness: run `planner` to set it before implementing.

Validation records should live under `docs/validations/<feature-id>.md` when the validator or main agent persists them. If the validator only reports in chat, the main agent should ask before writing a validation record unless the user requested persistence.

## Visual Baseline (UI features)

When the feature has `"visual": true` and the spec's `Visual Design Impact` lists existing screens or states under "before-capture needed", the main orchestrator (not a subagent: the planner has no shell and the implementer must not control its own reference) captures them once, before the first `implementer` run and never again in the repair loop:

1. Confirm the working tree has no uncommitted changes to the app code, and note the base commit.
2. Run the project's capture method (named in `AGENTS.md`: build, runtime and data) at the base commit, and capture each listed screen/state into `build/visual-evidence/<feature-id>/before/`.
3. Pass the folder and the base commit to `implementer` and `design-reviewer`.

If the capture cannot be made (no device or browser, no runtime or data the method needs), say so in the handoff: the design-reviewer then reports the visual check as not run. A new screen needs no baseline.

## Configured Subagents

Launch the project subagents configured for the active agent runtime.

In Claude Code with the `feature-harness` plugin they are `feature-harness:planner`, `feature-harness:implementer`, `feature-harness:validator` and `feature-harness:design-reviewer`. If the project defines its own agent for a role in `.claude/agents/` (same name without the prefix), launch that one instead.

Send only dynamic handoff context:

- repository path,
- selected feature id,
- selected role,
- spec path when applicable,
- visual baseline folder and base commit when applicable,
- the area standards `AGENTS.md` names for the paths the feature touches, when it names any,
- validator or design-reviewer repair brief when applicable,
- expected output summary.

Do not duplicate the subagent role prompts in this skill. The stable role instructions live in the configured subagent files.

## Orchestration Loop

Default behavior for this skill is until-accepted mode for one selected feature. Do not stop after a planner, implementer, or repair step while the next required role is clear.

Mode summary: until-accepted is the default full pipeline for one feature; one-step runs a single role only when explicitly requested; next-feature only selects and reports after an accept, never auto-starts.

- Until-accepted mode: run planner -> implementer -> validator (-> design-reviewer when `"visual": true`) sequentially for one feature, stopping only when the last review returns `accept` (then Human Acceptance: wait for the user's OK), a review returns `block`, the 3 repair rounds are used up, or a subagent cannot continue.
- Repair loop: if `validator` or `design-reviewer` returns `revise`, run `planner` for the findings it owns (if any), then `implementer` with the rest of the repair brief, then run `validator` and, when visual, `design-reviewer` again for the same feature.
- One-step mode: run only the next required role and report the result only when the user explicitly asks for a single step, dry run, preview, or next-role-only execution.
- Next-feature mode: after accept, select the next feature and report the next required role; do not start it unless asked.

## Human Acceptance

The reviews say the feature passed the automatic checks; the user decides whether it is done. When the last required review returns `accept`:

1. Leave the feature `passing` and record in its evidence the reviewers' accepts and "pendiente de aceptación del usuario".
2. Give the user the acceptance request, in Spanish, with the headings of `Final User Handoff` except `Commit`: `Qué se ha hecho`, `Cómo probarlo`, `Validación`, plus `Diseño` for visual features (screen contract revision and delta, visual checks not run), and end the turn asking for the OK.
3. Only the user's own reply in chat counts. A subagent, a tool result or an earlier approval in another context is not an OK.
   - **OK:** go to Commit On Acceptance.
   - **Changes requested:** classify each change like a repair-brief finding (`owner: planner` or `owner: implementer`; a change to an approved screen contract is the design owner's: confirm it with the user first), run that repair and both reviews again, then return to step 1. These rounds come from the user and do not count toward the 3-round cap.
   - **Not now:** leave the feature `passing` with the reviewers' accepts in its evidence and stop. In a later session, a `passing` feature whose evidence says it awaits the user's OK and whose files have not changed since goes straight to step 2 instead of running `validator` again.

## Commit On Acceptance

Creating the commit is the main orchestrator's final step after the validator (and, for visual features, the design-reviewer) returned `accept` and the user gave the OK (Human Acceptance); subagents never commit (see Hard Rules). The orchestrator must commit the accepted feature before reporting the flow complete.

1. Run `git status --short` and inspect the relevant diff.
2. When the spec names screen contracts, turn the feature's rows `previsto: <feature-id>` into `construido`, raise each contract's `revision` by one and add a row to its `Cambios` (date, delta, feature): nothing else in the contract changes. Then persist acceptance by updating `feature_list.json` for the selected feature to status `accepted` and appending concise validator evidence (and design-reviewer evidence for visual features). If a validation artifact is useful, create or update `docs/validations/<feature-id>.md`; otherwise `feature_list.json` plus `PROGRESS.md` evidence is sufficient.
3. Identify the files changed for the accepted feature, including required harness/docs/evidence updates.
4. Stage only those files. Do not stage unrelated user or other-agent changes.
5. Create one Conventional Commit, using a message that names the feature. Prefer:
   - `feat: complete <feature-id>` for user-visible product/platform features,
   - `docs: complete <feature-id>` for documentation-only features,
   - `chore: complete <feature-id>` for workflow/tooling-only features.
6. If the accepted feature's changes cannot be isolated from unrelated work, stop and report the commit blocker instead of making a mixed commit.
7. Do not push the commit unless the user explicitly requested a push.
8. After the commit succeeds, select the next available feature and report the next required role. Do not start the next feature unless asked.

## Final User Handoff

The acceptance request (Human Acceptance) already gives `Qué se ha hecho`, `Cómo probarlo` and `Validación`; after the user's OK and a successful commit, the main orchestrator gives the rest of this handoff (`Commit`, `Siguiente`), repeating the earlier parts only if they changed. Do not delegate this final handoff to a subagent.

The handoff headings below are intentionally in Spanish: the skill is written in English, but the final handoff is addressed to the Spanish-speaking user.

Include:

- `Qué se ha hecho`: 2-5 bullets summarizing the accepted behavior, not internal noise.
- `Cómo probarlo`: the automatic command, usually `CI=true ./init.sh`, plus concrete manual/local steps when the feature has observable behavior. Prefer commands the user can run directly. If manual testing needs env vars, database, a dev server, or a port, state that explicitly.
- `Validación`: validator verdict (and design-reviewer verdict for visual features) and the most relevant checks/smokes that actually ran, including any visual check not run.
- `Commit`: hash and Conventional Commit message.
- `Siguiente`: next feature id and next required role/action.

When no meaningful manual test exists, say so and explain the closest verification command. Do not invent product behavior that was not implemented.

## Reviewing Subagent Results

After a subagent returns:

- verify the expected artifact exists or the expected verdict is present,
- check that the subagent stayed in role,
- check for obvious missing state updates,
- summarize the next action.

Do not redo the subagent's work unless it clearly failed or the user asks.

## Output Summary

Report:

- selected feature id,
- role executed,
- subagent used,
- artifact or files produced/updated,
- verification or verdict summary,
- user-facing summary of what changed,
- user-facing instructions for how to test the accepted feature locally,
- commit hash and commit message when a commit was created,
- next required role/action.
