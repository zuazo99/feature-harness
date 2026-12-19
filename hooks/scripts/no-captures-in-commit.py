#!/usr/bin/env python3
"""PreToolUse hook (Bash, every session): no captures, device dumps or data dumps in a commit.

Before `git commit`, looks at the staged paths (and, with -a/--all, the modified tracked files) and denies
the commit if any is a capture outside the screenshot references, a UI dump or a data dump
(CONSTRAINTS.md, Capturas visuales). Fails closed: any error blocks the call (exit 2).
"""
import json
import os
import re
import subprocess
import sys

COMMIT = re.compile(r"(^|[;&|(]\s*|\s)git(\s+-C\s+\S+|\s+-c\s+\S+)*\s+commit\b")
IMAGE = re.compile(r"\.(png|jpe?g|webp|gif)$", re.I)
# Images may be committed only under these folders (screenshot references, app resources, design files).
# Override with HARNESS_IMAGE_DIRS="dir1/,dir2/" (path prefixes, relative to the repository root).
IMAGE_SEGMENTS = {"screenshots", "res", "design", "assets", "public", "static", "images", "img", "docs"}


def image_allowed(path):
    prefixes = [d.strip() for d in os.environ.get("HARNESS_IMAGE_DIRS", "").split(",") if d.strip()]
    if prefixes:
        return path.startswith(tuple(prefixes))
    return bool(IMAGE_SEGMENTS & set(path.split("/")[:-1])) and "visual-evidence" not in path
FORBIDDEN = [
    (re.compile(r"(^|/)visual-evidence/"), "evidencia de captura"),
    (re.compile(r"(window_dump|uiautomator|ui-dump|_dump)[^/]*\.xml$", re.I), "volcado de UI"),
    (re.compile(r"\.(dump|backup|sql\.gz|pgdump)$", re.I), "volcado de datos"),
]


def deny(paths):
    reason = ("Bloqueado por no-captures-in-commit: el commit incluye " + "; ".join(paths) +
              ". Las capturas y volcados se quedan en build/visual-evidence/ y nunca se versionan: "
              "quítalos del índice con git restore --staged <ruta>.")
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                             "permissionDecisionReason": reason}}))
    sys.exit(0)


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout.split("\0")


def main():
    event = json.load(sys.stdin)
    if event.get("tool_name") != "Bash":
        return
    command = (event.get("tool_input") or {}).get("command", "")
    if not COMMIT.search(command):
        return
    cwd = event.get("cwd") or "."
    paths = set(git(cwd, "diff", "--cached", "--name-only", "-z"))
    if re.search(r"\scommit\b[^;&|]*\s(-a|--all|-[a-zA-Z]*a[a-zA-Z]*)\b", command):
        paths |= set(git(cwd, "diff", "--name-only", "-z"))
    bad = []
    for path in sorted(p for p in paths if p):
        if IMAGE.search(path) and not image_allowed(path):
            bad.append(f"{path} (imagen fuera de las referencias)")
        for pattern, label in FORBIDDEN:
            if pattern.search(path):
                bad.append(f"{path} ({label})")
    if bad:
        deny(bad)


try:
    main()
except SystemExit:
    raise
except Exception as error:  # fail closed
    print(f"no-captures-in-commit: el hook falló ({error}); commit bloqueado.", file=sys.stderr)
    sys.exit(2)
