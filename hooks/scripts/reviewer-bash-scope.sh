#!/usr/bin/env bash
# PreToolUse hook (plugin hooks.json, matcher Bash). Acts only inside the read-only reviewer subagents (validator,
# design-reviewer), identified by agent_type ("<plugin>:validator" or "validator"); any other caller passes.
# They may run checks, builds, tests and captures, but they never change git state and never write into another
# role's evidence: before/ (orchestrator) and implementer/ (implementer) under build/visual-evidence/.
# The orchestrator also checks that `git status` did not change while a reviewer ran (feature-flow).
set -euo pipefail
# Fail closed: if anything here errors (jq missing, bad input), exit 2 so Claude Code blocks the command.
trap 'echo "reviewer-bash-scope: el hook falló; comando bloqueado." >&2; exit 2' ERR

input="$(cat)"
role="$(jq -r '.agent_type // ""' <<<"$input")"
case "${role##*:}" in validator|design-reviewer) ;; *) exit 0 ;; esac
cmd="$(jq -r '.tool_input.command // ""' <<<"$input")"

deny() {
  jq -n --arg reason "Bloqueado por reviewer-bash-scope: $1. Los revisores no cambian git ni la evidencia de otros papeles." \
    '{hookSpecificOutput: {hookEventName: "PreToolUse", permissionDecision: "deny", permissionDecisionReason: $reason}}'
  exit 0
}

GIT_WRITE_RE='(^|[;&|(`[:space:]])git([[:space:]]+-[^[:space:]]+([[:space:]]+[^-[:space:]][^[:space:]]*)?)*[[:space:]]+(add|commit|push|pull|fetch|reset|checkout|switch|restore|stash|rebase|merge|cherry-pick|revert|rm|mv|clean|tag|apply|am|branch|worktree|update-index|update-ref|config)([[:space:]]|$)'
OTHER_EVIDENCE_RE='visual-evidence/[^/[:space:]]+/(before|implementer)(/|[[:space:]]|$)'
WRITE_RE='(>|(^|[^[:alnum:]_.-])(tee|cp|mv|rm|mkdir|touch|ln|rsync|install)[[:space:]]|sed[[:space:]]+-i|compare_images\.py[^;&|]*--diff)'

if [[ "$cmd" =~ $GIT_WRITE_RE ]]; then
  deny "comando git que cambia el estado del repositorio"
fi
if [[ "$cmd" =~ $OTHER_EVIDENCE_RE ]] && [[ "$cmd" =~ $WRITE_RE ]]; then
  # Reading before/ (as the first argument of compare_images.py) is allowed; writing into it is not.
  stripped="$(sed -E 's#compare_images\.py[[:space:]]+[^[:space:]]*visual-evidence/[^/[:space:]]+/before[^[:space:]]*##g' <<<"$cmd")"
  if [[ "$stripped" =~ $OTHER_EVIDENCE_RE ]]; then
    deny "escritura en before/ o implementer/ de build/visual-evidence"
  fi
fi
exit 0
