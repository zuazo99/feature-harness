#!/usr/bin/env bash
# PreToolUse hook (plugin hooks.json, matcher Write|Edit). Acts only inside the planner subagent: plugin agents
# cannot carry their own hooks, so the hook reads agent_type ("<plugin>:planner" or "planner") and ignores the rest.
# The planner may only write docs/specs/*, docs/design/screens/*.design.md and feature_list.json; any other path is denied.
set -euo pipefail
# Fail closed: if anything here errors (jq missing, bad input), exit 2 so Claude Code blocks the write.
trap 'echo "planner-write-scope: el hook falló; escritura bloqueada." >&2; exit 2' ERR

input="$(cat)"
role="$(jq -r '.agent_type // ""' <<<"$input")"
[[ "${role##*:}" == "planner" ]] || exit 0
target="$(jq -r '.tool_input.file_path // ""' <<<"$input")"
project="${CLAUDE_PROJECT_DIR:-$(jq -r '.cwd // ""' <<<"$input")}"
project="${project%/}"

deny() {
  jq -n --arg reason "Bloqueado por planner-write-scope: el planner solo puede escribir docs/specs/*, docs/design/screens/*.design.md y feature_list.json (intentó: $1)." \
    '{hookSpecificOutput: {hookEventName: "PreToolUse", permissionDecision: "deny", permissionDecisionReason: $reason}}'
  exit 0
}

rel="${target#"$project"/}"
case "$rel" in
  */../*|../*|*/..) deny "$target" ;;
  docs/specs/?*|docs/design/screens/?*.design.md|feature_list.json) exit 0 ;;
  *) deny "$target" ;;
esac
