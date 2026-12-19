#!/usr/bin/env python3
"""Deterministic design checks for feature-design-review (no third-party dependencies).

Usage:
  design_checks.py touch-targets DUMP.xml --density DPI [--min DP] [--primary DP --primary-text TEXT]...
  design_checks.py contrast FOREGROUND BACKGROUND [--min RATIO]

touch-targets reads an Android `uiautomator dump` and reports every clickable node smaller than --min dp
(default 48) in width or height. A node whose text or content-desc contains a --primary-text value must reach
--primary dp (default 56). dp = px * 160 / density (`adb shell wm density`).

contrast prints the WCAG 2 contrast ratio of two #RRGGBB colours and fails under --min (default 4.5).

Exit codes: 0 ok, 1 findings, 2 not checkable (unreadable dump, bad colour, nothing clickable).
"""
import argparse
import re
import sys
import xml.etree.ElementTree as ET

BOUNDS = re.compile(r"\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]")


def touch_targets(dump, density, minimum, primary, primary_texts):
    try:
        # `uiautomator dump /dev/tty` appends a status line after the XML: keep up to </hierarchy>.
        text = open(dump, encoding="utf-8", errors="replace").read()
        end = text.rfind("</hierarchy>")
        root = ET.fromstring(text[text.find("<"):end + len("</hierarchy>")] if end >= 0 else text)
    except (OSError, ET.ParseError) as e:
        return 2, [f"unreadable dump ({e}): dump again with `adb exec-out uiautomator dump /dev/tty`"]
    nodes = [n for n in root.iter("node")
             if n.get("clickable") == "true" or n.get("long-clickable") == "true" or n.get("checkable") == "true"]
    if not nodes:
        return 2, ["no clickable node in the dump: wrong screen or the app was not in front"]
    findings = []
    for n in nodes:
        m = BOUNDS.fullmatch(n.get("bounds", ""))
        if not m:
            continue
        x0, y0, x1, y1 = map(int, m.groups())
        w, h = (x1 - x0) * 160 / density, (y1 - y0) * 160 / density
        label = n.get("text") or n.get("content-desc") or n.get("resource-id") or n.get("class", "?")
        own = f"{n.get('text', '')} {n.get('content-desc', '')}".lower()
        need = primary if any(t.lower() in own for t in primary_texts) else minimum
        if w < need or h < need:
            findings.append(f"'{label}' {w:.0f}x{h:.0f} dp < {need:.0f} dp at {n.get('bounds')}")
    return (1 if findings else 0), findings or [f"{len(nodes)} clickable node(s), all >= {minimum:.0f} dp"]


def luminance(hex_colour):
    h = hex_colour.lstrip("#")
    if not re.fullmatch(r"[0-9a-fA-F]{6}", h):
        raise ValueError(f"bad colour {hex_colour!r}: use #RRGGBB")
    def channel(c):
        c = c / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (channel(int(h[i:i + 2], 16)) for i in (0, 2, 4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(fg, bg, minimum):
    try:
        a, b = sorted((luminance(fg), luminance(bg)), reverse=True)
    except ValueError as e:
        return 2, [str(e)]
    ratio = (a + 0.05) / (b + 0.05)
    ok = ratio >= minimum
    return (0 if ok else 1), [f"{fg} on {bg}: {ratio:.2f}:1 ({'ok' if ok else 'below'} {minimum}:1)"]


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("touch-targets")
    t.add_argument("dump")
    t.add_argument("--density", type=float, required=True)
    t.add_argument("--min", type=float, default=48)
    t.add_argument("--primary", type=float, default=56)
    t.add_argument("--primary-text", action="append", default=[])
    c = sub.add_parser("contrast")
    c.add_argument("foreground")
    c.add_argument("background")
    c.add_argument("--min", type=float, default=4.5)
    a = p.parse_args(argv)
    if a.cmd == "touch-targets":
        code, lines = touch_targets(a.dump, a.density, a.min, a.primary, a.primary_text)
    else:
        code, lines = contrast(a.foreground, a.background, a.min)
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main())
