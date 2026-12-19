#!/usr/bin/env python3
"""PreToolUse hook (plugin hooks.json) that acts only inside the subagents planner, implementer, validator and
design-reviewer, identified by agent_type ("<plugin>:planner" or "planner"); the main session passes.

Only the orchestrator (feature-flow, main session) may set a feature to "accepted" in feature_list.json.
Denies a Write/Edit/MultiEdit that would add an accepted feature, and any Bash command that names
feature_list.json and "accepted" together. Fails closed: any error blocks the call (exit 2).
"""
import json
import os
import re
import sys
from pathlib import Path

ROLES = {"planner", "implementer", "validator", "design-reviewer"}
REASON = ("Bloqueado por no-accepted-status: solo el orquestador marca una feature como accepted "
          "en feature_list.json; un subagente deja passing con su evidencia.")


def deny(reason=REASON):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                             "permissionDecisionReason": reason}}))
    sys.exit(0)


def accepted(text):
    data = json.loads(text)
    features = data["features"] if isinstance(data, dict) else data
    return {feature["id"] for feature in features if feature.get("status") == "accepted"}


def main():
    event = json.load(sys.stdin)
    if (event.get("agent_type") or "").rsplit(":", 1)[-1] not in ROLES:
        return
    tool, args = event.get("tool_name", ""), event.get("tool_input", {}) or {}
    if tool == "Bash":
        command = args.get("command", "")
        if "feature_list.json" in command and re.search(r"accepted", command):
            deny(REASON + " (comando de shell que nombra feature_list.json y accepted; usa Read para consultarlo)")
        return
    path = args.get("file_path", "")
    if Path(path).name != "feature_list.json":
        return
    current_path = Path(path) if os.path.isabs(path) else Path(event.get("cwd", ".")) / path
    current = current_path.read_text(encoding="utf-8") if current_path.exists() else '{"features": []}'
    if tool == "Write":
        new = args.get("content", "")
    elif tool in ("Edit", "MultiEdit"):
        new = current
        for edit in args.get("edits") or [args]:
            old, replacement = edit.get("old_string", ""), edit.get("new_string", "")
            new = new.replace(old, replacement) if edit.get("replace_all") else new.replace(old, replacement, 1)
    else:
        return
    try:
        added = accepted(new) - accepted(current)
    except (ValueError, KeyError, TypeError):
        deny(REASON + " (el resultado no es un feature_list.json válido)")
    if added:
        deny(REASON + f" (marcaría accepted: {', '.join(sorted(added))})")


try:
    main()
except SystemExit:
    raise
except Exception as error:  # fail closed
    print(f"no-accepted-status: el hook falló ({error}); llamada bloqueada.", file=sys.stderr)
    sys.exit(2)
