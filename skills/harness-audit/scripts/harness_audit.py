#!/usr/bin/env python3
"""Deterministic integrity audit of an agent harness (no third-party dependencies).

Usage: harness_audit.py REPO_ROOT

Checks:
  1. paths   relative links (`../../X`) in .claude/**/*.md resolve, unless listed in .claude/harness-optional-paths.txt
  2. skills  every skill folder has a SKILL.md whose `name:` is the folder name
  3. agents  every `skills:` entry of .claude/agents/*.md exists; every hook script they or
             .claude/settings.json register exists and is executable
  4. rules   every .claude/rules/*.md points to a SKILL.md
  5. features feature_list.json: unique ids, boolean `visual`, existing `depends_on`, no cycles
  6. screens  docs/design/screens/*.design.md: frontmatter id matches the file name, status draft|approved,
             format of the tables (design_trace.py --lint, when the repo has it); every visual feature
             not yet accepted whose spec exists names a screen contract in it

The project's own .claude/ (skills, agents, rules) is checked when it exists; with the feature-harness plugin
the skills and agents come from the plugin and only the project files are checked.
Exit codes: 0 ok, 1 problems found, 2 cannot audit (no feature_list.json).
"""
import json
import pathlib
import re
import subprocess
import sys

OPTIONAL_FILE = ".claude/skills/harness-audit/optional-paths.txt"
PROJECT_OPTIONAL_FILE = ".claude/harness-optional-paths.txt"
HERE = pathlib.Path(__file__).resolve().parent
LINK = re.compile(r"`((?:\.\./)+[^`\s<>*]+)`")
SCREENS = "docs/design/screens"
TRACE = ".claude/skills/feature-design-review/scripts/design_trace.py"
PLUGIN_TRACE = HERE.parents[1] / "feature-design-review/scripts/design_trace.py"
HOOK_PATH = re.compile(r'\$CLAUDE_PROJECT_DIR\\?"?/([^"\\\s]+)')
YAML_KEY_VAL = re.compile(r"^([ \t]*)(?:-\s+)?([A-Za-z0-9_-]+):[ \t]+(.+)$")
BLOCK_SCALAR = re.compile(r"^[>|][+-]?[0-9]?(?:\s+#.*)?$")


def optional_paths(root):
    out = set()
    for path in (root / OPTIONAL_FILE, root / PROJECT_OPTIONAL_FILE):
        if not path.exists():
            continue
        for line in path.read_text().splitlines():
            line = line.split("#", 1)[0].strip()
            if line:
                out.add(line)
    return out


def check_paths(root, optional):
    problems = []
    if not (root / ".claude").is_dir():
        return problems
    for md in sorted((root / ".claude").rglob("*.md")):
        for m in LINK.finditer(md.read_text()):
            target = (md.parent / m.group(1)).resolve()
            try:
                rel = target.relative_to(root).as_posix()
            except ValueError:
                rel = str(target)
            if not target.exists() and rel not in optional:
                problems.append(f"paths     {md.relative_to(root)} -> {m.group(1)}")
    return problems


def frontmatter(text):
    m = re.match(r"---\n(.*?)\n---", text, re.S)
    return m.group(1) if m else ""


def check_frontmatter_yaml(fm, rel):
    problems = []
    block_indent = None
    for idx, line in enumerate(fm.splitlines(), start=2):
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip(" \t"))
        if block_indent is not None:
            if indent > block_indent:
                continue
            block_indent = None
        m = YAML_KEY_VAL.match(line)
        if not m:
            continue
        val = m.group(3).strip()
        if BLOCK_SCALAR.match(val):
            block_indent = len(m.group(1))
            continue
        if val[0] in ("'", '"', "[", "{"):
            continue
        plain = val.split(" #", 1)[0].rstrip()
        if ": " in plain or plain.endswith(":"):
            problems.append(f"yaml      {rel}:{idx} unquoted frontmatter value contains ': ' (quote it or use '>-')")
    return problems


def check_skills(root):
    problems = []
    if not (root / ".claude/skills").is_dir():
        return problems
    for d in sorted(p for p in (root / ".claude/skills").iterdir() if p.is_dir()):
        skill = d / "SKILL.md"
        if not skill.exists():
            problems.append(f"skills    {d.relative_to(root)} has no SKILL.md")
            continue
        fm = frontmatter(skill.read_text())
        problems += check_frontmatter_yaml(fm, skill.relative_to(root))
        name = re.search(r"^name:\s*(\S+)", fm, re.M)
        if not name or name.group(1) != d.name:
            problems.append(f"skills    {skill.relative_to(root)} name is not '{d.name}'")
    return problems


def check_hook_script(root, rel, where):
    script = root / rel
    if not script.exists():
        return [f"hooks     {where} registers missing {rel}"]
    if not script.stat().st_mode & 0o111:
        return [f"hooks     {where} registers non-executable {rel}"]
    return []


def check_agents(root):
    problems = []
    for agent in sorted((root / ".claude/agents").glob("*.md")):
        fm = frontmatter(agent.read_text())
        problems += check_frontmatter_yaml(fm, agent.relative_to(root))
        block = re.search(r"^skills:\n((?:\s+-\s*\S+\n?)+)", fm, re.M)
        for skill in re.findall(r"-\s*(\S+)", block.group(1)) if block else []:
            if not (root / ".claude/skills" / skill / "SKILL.md").exists():
                problems.append(f"agents    {agent.relative_to(root)} loads missing skill '{skill}'")
        for rel in HOOK_PATH.findall(fm):
            problems += check_hook_script(root, rel, agent.relative_to(root))
    settings = root / ".claude/settings.json"
    if settings.exists():
        for rel in HOOK_PATH.findall(settings.read_text()):
            problems += check_hook_script(root, rel, ".claude/settings.json")
    return problems


def check_rules(root):
    problems = []
    for r in sorted((root / ".claude/rules").glob("*.md")):
        text = r.read_text()
        problems += check_frontmatter_yaml(frontmatter(text), r.relative_to(root))
        if "SKILL.md" not in text:
            problems.append(f"rules     {r.relative_to(root)} does not point to a SKILL.md")
    return problems


def check_features(features):
    problems, ids = [], {}
    for f in features:
        fid = f.get("id")
        if fid in ids:
            problems.append(f"features  duplicate id '{fid}'")
        ids[fid] = f
        if not isinstance(f.get("visual"), bool):
            problems.append(f"features  '{fid}' has no boolean 'visual'")
        for d in f.get("depends_on", []):
            if d not in ids and d not in {x.get("id") for x in features}:
                problems.append(f"features  '{fid}' depends on missing '{d}'")
    done, cycles = set(), set()

    def visit(fid, stack):
        if fid in done:
            return
        if fid in stack:
            cycle = stack[stack.index(fid):] + [fid]
            key = frozenset(cycle)
            if key not in cycles:
                cycles.add(key)
                problems.append("features  cycle " + " -> ".join(cycle))
            return
        for d in ids.get(fid, {}).get("depends_on", []):
            if d in ids:
                visit(d, stack + [fid])
        done.add(fid)

    for fid in ids:
        visit(fid, [])
    return problems


def check_screens(root, features):
    problems = []
    for path in sorted((root / SCREENS).glob("*.design.md")):
        text = path.read_text()
        meta = dict(re.findall(r"^(id|status):\s*(\S+)", text.split("\n---", 1)[0], re.M))
        rel = path.relative_to(root)
        if meta.get("id", "").lower() != path.name[: -len(".design.md")].replace("-", "_").lower():
            problems.append(f"screens   {rel}: id '{meta.get('id')}' does not match the file name")
        if meta.get("status") not in ("draft", "approved"):
            problems.append(f"screens   {rel}: status must be draft or approved")
    trace = root / TRACE if (root / TRACE).exists() else PLUGIN_TRACE
    if trace.exists() and (root / SCREENS).is_dir():
        result = subprocess.run([sys.executable, "-B", str(trace), "--lint", "--root", str(root)],
                                capture_output=True, text=True)
        if result.returncode != 0:
            lines = [line for line in (result.stdout + result.stderr).splitlines() if "problema" not in line]
            problems += [f"screens   {line}" for line in lines if line.strip()]
    for f in features:
        spec = root / "docs/specs" / f"{f.get('id')}.md"
        if f.get("visual") is True and f.get("status") != "accepted" and spec.exists():
            if SCREENS + "/" not in spec.read_text():
                problems.append(f"screens   visual feature '{f.get('id')}' has a spec that names no {SCREENS}/ contract")
    return problems


def audit(root):
    root = pathlib.Path(root).resolve()
    if not (root / "feature_list.json").exists():
        return 2, ["cannot audit: feature_list.json missing"], 0
    try:
        features = json.loads((root / "feature_list.json").read_text())
    except json.JSONDecodeError as e:
        return 1, [f"features  feature_list.json does not parse: {e}"], 0
    problems = (check_paths(root, optional_paths(root)) + check_skills(root) + check_agents(root)
                + check_rules(root) + check_features(features) + check_screens(root, features))
    return (1 if problems else 0), problems, len(features)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print(__doc__)
        return 2
    code, problems, n = audit(argv[0])
    if code == 2:
        print(problems[0])
        return 2
    print(f"harness-audit: {n} features; paths, skills, agents, hooks, rules, screens")
    for p in problems:
        print("  x", p)
    print("OK" if not problems else f"{len(problems)} problem(s)")
    return code


if __name__ == "__main__":
    sys.exit(main())
