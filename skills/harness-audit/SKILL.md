---
name: harness-audit
description: Audit the integrity of the repository's agent harness (skills, subagents, hooks, rules, feature_list.json) with a deterministic script, then classify and propose fixes for what it finds. Use after changing skills, agents, hooks, rules, AGENTS.md or the shape of feature_list.json, before committing that change, or when the user asks to audit, check or review the harness. Never use it inside feature-flow.
---

# Harness Audit

> Paths such as `AGENTS.md`, `feature_list.json` or `docs/specs/` are relative to the project root. Scripts of this plugin are under `${CLAUDE_PLUGIN_ROOT}`.

The feature workflow validates the product; this skill validates the harness that runs the workflow. A script decides what is broken; you only classify the result and propose fixes.

## Hard Rules

- Run outside `feature-flow`. Inside a feature flow, skills and rules are not edited: harness changes are proposed to the user.
- Do not edit skills, agents, hooks or rules on your own: report and propose. Edit only when the user asked for the fix.
- Do not silence a finding by adding it to `.claude/harness-optional-paths.txt` unless the path is optional on purpose; every entry needs its reason after `#`.

## Run

```bash
python3 ${CLAUDE_PLUGIN_ROOT}/skills/harness-audit/scripts/harness_audit.py .
```

Exit 0 ok, 1 problems found, 2 cannot audit (no `feature_list.json`). The project's own `.claude/` (skills, agents, rules) is checked when it exists. The script's own tests:
`python3 -B -m unittest discover -s ${CLAUDE_PLUGIN_ROOT}/skills/harness-audit/scripts -q`.

What it checks:

| Check | Problem it reports |
|---|---|
| `paths` | a relative link (such as `../../../AGENTS.md`) in the project's own `.claude/**/*.md` that does not resolve and is not in `.claude/harness-optional-paths.txt` |
| `skills` | a skill folder without `SKILL.md`, or whose `name:` is not the folder name |
| `agents` / `hooks` | an agent that loads a missing skill; a hook script registered by an agent or `.claude/settings.json` that is missing or not executable |
| `rules` | a rule in `.claude/rules/` that does not point to its `SKILL.md` |
| `features` | duplicate ids, a feature without a boolean `visual`, a `depends_on` to a missing id, a dependency cycle |
| `screens` | a screen contract (`docs/design/screens/*.design.md`) whose `id` does not match its file name, a status other than draft/approved, a table format `design_trace.py --lint` rejects; a visual feature, not accepted, whose spec names no screen contract |

## Classify

For each problem, say which of these it is and what to do:

1. **Real break**: a renamed or deleted file still cited, a missing hook, a broken dependency. Propose the exact fix (file and line).
2. **Optional on purpose**: a path the skill reads "if present" and this repo does not have by design. Propose an `.claude/harness-optional-paths.txt` line with the reason.
3. **Harness gap**: the check is right but the harness lacks a rule (for example, a new field nobody sets). Propose the rule and where it goes.

## Report

- exit code and number of problems,
- problems grouped by class, each with its proposed fix,
- whether the user's last harness change caused any of them.
