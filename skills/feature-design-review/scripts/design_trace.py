#!/usr/bin/env python3
"""Traceability between a screen design contract and the code (skill feature-design-review).

A screen contract is docs/design/screens/<screen>.design.md (template in
feature-spec/references/screen-design-template.md). Each element ID (SCREEN.element) must be a
const of the screen's tags object, used in production code and referenced by a test; each state
(SCREEN@state) must have its screenshot references or declare the gap with a cell starting with "—".

Usage:
  design_trace.py SCREEN [--root .] [--feature FEATURE_ID]   traceability matrix of one screen
  design_trace.py --lint [--root .]                          format check of every contract

Rows "construido" are always checked; rows "previsto: <feature>" only with --feature <feature>.
A screen whose code folder does not exist yet passes while no row is checked (a new screen's draft).
Exit codes: 0 complete, 1 gaps or format problems, 2 cannot check (missing file, unreadable input).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SCREENS_DIR = "docs/design/screens"
TEMPLATE_NAME = "_template"
FRONTMATTER_KEYS = ("id", "title", "owner", "status", "revision", "design_source", "design_file",
                    "tags_object", "code", "screenshots")
STATE_COLUMNS = ["ID", "Cuándo", "Qué se ve", "Referencia de diseño", "Captura", "Estado"]
ELEMENT_COLUMNS = ["ID", "Elemento", "Tipo", "Contenido", "Oblig.", "Estados", "Fuente", "Estado"]
BUILT = "construido"
PLANNED = re.compile(r"^previsto:\s*([a-z0-9][a-z0-9-]*)$")
NODE_ID = re.compile(r"^\d+[-:]\d+$")


class CannotCheck(Exception):
    pass


def parse_contract(path: Path) -> dict:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        raise CannotCheck(f"{path}: {error}") from error
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise CannotCheck(f"{path}: falta el frontmatter (--- al principio)")
    try:
        end = lines.index("---", 1)
    except ValueError as error:
        raise CannotCheck(f"{path}: el frontmatter no se cierra con ---") from error
    meta = {}
    for line in lines[1:end]:
        if ":" in line and not line.lstrip().startswith("#"):
            key, value = line.split(":", 1)
            meta[key.strip()] = re.sub(r"\s+#.*$", "", value).strip()
    sections, current = {}, None
    for line in lines[end + 1:]:
        if line.startswith("## "):
            current = line[3:].strip()
            sections[current] = []
        elif current is not None:
            sections[current].append(line)
    return {"path": path, "meta": meta, "sections": sections}


def table(section_lines: list[str]) -> tuple[list[str], list[list[str]]]:
    rows = [line.strip() for line in section_lines if line.strip().startswith("|")]
    if len(rows) < 2:
        return [], []
    split = lambda row: [cell.strip() for cell in row.strip("|").split("|")]
    return split(rows[0]), [split(row) for row in rows[2:]]


def section(contract: dict, word: str) -> list[str] | None:
    for title, body in contract["sections"].items():
        if word in title:
            return body
    return None


def lint(contract: dict, feature_ids: set[str] | None, root: Path) -> list[str]:
    problems, meta = [], contract["meta"]
    name = contract["path"].name
    for key in FRONTMATTER_KEYS:
        if not meta.get(key):
            problems.append(f"{name}: falta '{key}' en el frontmatter")
    screen = meta.get("id", "")
    if screen and not re.fullmatch(r"[A-Z][A-Z0-9_]*", screen):
        problems.append(f"{name}: id '{screen}' no es MAYÚSCULAS")
    if meta.get("status") not in ("draft", "approved"):
        problems.append(f"{name}: status debe ser draft o approved")
    if not str(meta.get("revision", "")).isdigit():
        problems.append(f"{name}: revision debe ser un número")
    source = meta.get("design_source")
    if source not in ("stitch", "figma", "none"):
        problems.append(f"{name}: design_source debe ser stitch, figma o none")
    for word, columns, pattern in (("Estados", STATE_COLUMNS, rf"{re.escape(screen)}@[a-z][a-z0-9_]*"),
                                   ("Elementos", ELEMENT_COLUMNS, rf"{re.escape(screen)}\.[a-z][a-z0-9_]*")):
        body = section(contract, word)
        if body is None:
            problems.append(f"{name}: falta la sección '{word}'")
            continue
        header, rows = table(body)
        if header != columns:
            problems.append(f"{name}: columnas de '{word}' deben ser {' | '.join(columns)}")
            continue
        seen = set()
        for row in rows:
            if len(row) != len(columns):
                problems.append(f"{name}: fila con {len(row)} columnas en '{word}': {row[0]}")
                continue
            row_id, status = row[0], row[-1]
            if not re.fullmatch(pattern, row_id):
                problems.append(f"{name}: ID '{row_id}' no sigue la forma de '{word}'")
            if row_id in seen:
                problems.append(f"{name}: ID repetido '{row_id}'")
            seen.add(row_id)
            planned = PLANNED.match(status)
            if status != BUILT and not planned:
                problems.append(f"{name}: '{row_id}' tiene Estado '{status}' (construido | previsto: <feature>)")
            if planned and feature_ids is not None and planned.group(1) not in feature_ids:
                problems.append(f"{name}: '{row_id}' está previsto para '{planned.group(1)}', que no existe")
            if word == "Estados":
                reference = row[3]
                if reference != "—" and source == "stitch" and not (root / reference).exists():
                    problems.append(f"{name}: referencia de diseño inexistente '{reference}' en {row_id}")
                if reference != "—" and source == "figma" and not NODE_ID.match(reference):
                    problems.append(f"{name}: '{reference}' no es un node-id de Figma (12-345) en {row_id}")
    return problems


def tags_object_consts(code_dir: Path, object_name: str) -> tuple[dict[str, str], Path | None]:
    pattern = re.compile(rf"\bobject\s+{re.escape(object_name)}\s*\{{")
    for path in sorted(code_dir.rglob("*.kt")):
        text = path.read_text(encoding="utf-8")
        match = pattern.search(text)
        if not match:
            continue
        depth, index = 1, match.end()
        while depth and index < len(text):
            depth += {"{": 1, "}": -1}.get(text[index], 0)
            index += 1
        body = text[match.end():index]
        consts = dict((value, name) for name, value in re.findall(r'const\s+val\s+(\w+)\s*=\s*"([^"]*)"', body))
        return consts, path
    return {}, None


def find_usage(roots: list[Path], needle: re.Pattern, skip: Path | None, root: Path) -> str | None:
    for base in roots:
        for path in sorted(base.rglob("*.kt")):
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if needle.search(line) and not (path == skip and "const val" in line):
                    return f"{path.name}:{number}"
    return None


def trace(contract: dict, root: Path, feature: str | None) -> tuple[list[str], bool]:
    meta = contract["meta"]
    screen, object_name = meta["id"], meta["tags_object"]
    code_dir = root / meta["code"]
    shots = root / meta["screenshots"]

    def enforced(status: str) -> bool:
        planned = PLANNED.match(status)
        return status == BUILT or (planned is not None and planned.group(1) == feature)

    if not code_dir.is_dir():
        # A new screen's contract exists before its code (the planner drafts it): nothing to check yet,
        # unless a row is built or planned for the feature being checked.
        rows = [row for name in ("Elementos", "Estados") for row in table(section(contract, name) or [])[1]]
        due = [row[0] for row in rows if enforced(row[-1])]
        if due:
            raise CannotCheck(f"no existe el código '{meta['code']}' y hay filas que comprobar: {', '.join(due)}")
        return [f"sin código todavía en '{meta['code']}': ninguna fila construida"
                + (f" ni prevista para {feature}" if feature else "") + f" ({len(rows)} previstas)"], True
    source_set = code_dir.as_posix()
    main_root = Path(source_set[: source_set.index("/src/main") + len("/src/main")]) if "/src/main" in source_set else code_dir
    test_roots = [main_root.parent / name for name in ("test", "androidTest", "sharedTest") if (main_root.parent / name).is_dir()]
    consts, object_file = tags_object_consts(code_dir, object_name)
    out, ok = [], True

    out.append(f"{'ID':<26} {'Código':<44} {'Test':<52} Estado")
    _, elements = table(section(contract, "Elementos") or [])
    element_ids = {row[0] for row in elements}
    for row in elements:
        element_id, status = row[0], row[-1]
        if not enforced(status):
            out.append(f"{element_id:<26} {'—':<44} {'—':<52} {status} (no se comprueba)")
            continue
        const = consts.get(element_id)
        if const is None:
            ok = False
            out.append(f"{element_id:<26} {'FALTA const en ' + object_name:<44} {'—':<52} {status}")
            continue
        needle = re.compile(rf"\b{re.escape(object_name)}\.{re.escape(const)}\b")
        code = find_usage([main_root], needle, object_file, root)
        test = find_usage(test_roots, needle, None, root)
        ok = ok and bool(code) and bool(test)
        out.append(f"{element_id:<26} {code or 'FALTA uso en código':<44} {test or 'FALTA test':<52} {status}")

    out.append("")
    out.append(f"{'ID':<26} {'Captura':<44} Estado")
    _, states = table(section(contract, "Estados") or [])
    captures = {row[4] for row in states if len(row) == len(STATE_COLUMNS) and not row[4].startswith("—")}

    def capture_files(base: str) -> list[Path]:
        longer = [other for other in captures if other != base and other.startswith(base + "_")]
        files = [path for path in shots.glob(f"{base}_*.png")
                 if not any(path.name.startswith(other + "_") for other in longer)]
        return files + ([shots / f"{base}.png"] if (shots / f"{base}.png").exists() else [])

    for row in states:
        state_id, capture, status = row[0], row[4], row[-1]
        if not enforced(status):
            out.append(f"{state_id:<26} {'—':<44} {status} (no se comprueba)")
        elif capture.startswith("—"):
            out.append(f"{state_id:<26} {'HUECO declarado':<44} {status}")
        elif capture_files(capture):
            count = len(capture_files(capture))
            out.append(f"{state_id:<26} {f'{capture} ({count} png)':<44} {status}")
        else:
            ok = False
            out.append(f"{state_id:<26} {'FALTA ' + capture + '*.png':<44} {status}")

    invented = sorted(value for value in consts if value not in element_ids)
    for value in invented:
        ok = False
        out.append(f"INVENTADO: {object_name}.{consts[value]} = \"{value}\" no está en el contrato")
    for path in sorted(code_dir.rglob("*.kt")):
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if re.search(r'testTag\(\s*"', line):
                ok = False
                out.append(f"LITERAL: {path.relative_to(root)}:{number} usa testTag(\"…\"); usa {object_name}")
    return out, ok


def load_feature_ids(root: Path) -> set[str] | None:
    path = root / "feature_list.json"
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    features = data["features"] if isinstance(data, dict) else data
    return {feature["id"] for feature in features}


def contracts(root: Path) -> list[Path]:
    return sorted(path for path in (root / SCREENS_DIR).glob("*.design.md") if not path.name.startswith(TEMPLATE_NAME))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("screen", nargs="?", help="ID of the screen (HOME)")
    parser.add_argument("--root", default=".", help="repository root")
    parser.add_argument("--feature", help="also check the rows planned for this feature")
    parser.add_argument("--lint", action="store_true", help="only check the format of every contract")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    try:
        feature_ids = load_feature_ids(root)
        if args.lint:
            problems = []
            for path in contracts(root):
                problems += lint(parse_contract(path), feature_ids, root)
            for problem in problems:
                print(problem)
            print("contratos de pantalla: OK" if not problems else f"{len(problems)} problema(s)")
            return 1 if problems else 0
        if not args.screen:
            parser.error("falta SCREEN (o --lint)")
        if args.feature and feature_ids is not None and args.feature not in feature_ids:
            raise CannotCheck(f"la feature '{args.feature}' no está en feature_list.json")
        found = [parse_contract(path) for path in contracts(root)]
        matches = [contract for contract in found if contract["meta"].get("id") == args.screen]
        if not matches:
            raise CannotCheck(f"no hay contrato con id {args.screen} en {SCREENS_DIR}")
        contract = matches[0]
        problems = lint(contract, feature_ids, root)
        if problems:
            for problem in problems:
                print(problem)
            return 1
        lines, ok = trace(contract, root, args.feature)
        print(f"{args.screen} rev {contract['meta']['revision']} ({contract['meta']['status']})")
        print("\n".join(lines))
        print("\nmatriz completa" if ok else "\nhay huecos")
        return 0 if ok else 1
    except (CannotCheck, json.JSONDecodeError, OSError) as error:
        print(f"no se puede comprobar: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
