#!/usr/bin/env python3
"""Objective before/after image comparison for the visual check of feature-design-review.

Usage:
  compare_images.py BEFORE AFTER [--only BOX]... [--ignore BOX]... [--tolerance N] [--diff OUT.png]
  compare_images.py BEFORE_DIR AFTER_DIR [same options; --diff is a directory]

BOX is "x0,y0,x1,y1" or the form "[x0,y0][x1,y1]" (pixels; Android uiautomator bounds use it).
--only: compare just these regions (use for areas the spec marks "must stay unchanged").
--ignore: mask these regions (clock, data that varies). --tolerance: allowed difference per channel (default 0).
In directory mode the same boxes apply to every file: call it file by file when each screen has its own boxes.

Exit codes: 0 no change in the compared area; 1 changed; 2 not comparable (missing or unreadable file,
different image sizes, empty compared area, Pillow missing, bad arguments). Size mismatch is 2 on purpose:
a different screen size, density or viewport is a bad capture, not a regression.
Requires Pillow: python3 -m pip install --user pillow
"""
import argparse
import os
import re
import sys

try:
    from PIL import Image, ImageChops, ImageDraw
except ImportError:
    print("ERROR: Pillow is not installed. Run: python3 -m pip install --user pillow "
          "(without it, only identical file hashes (shasum) mean 'unchanged').", file=sys.stderr)
    sys.exit(2)


def parse_box(text):
    nums = [int(n) for n in re.findall(r"-?\d+", text)]
    if len(nums) != 4 or nums[2] <= nums[0] or nums[3] <= nums[1]:
        raise argparse.ArgumentTypeError(f"bad box {text!r}: expected x0,y0,x1,y1 or [x0,y0][x1,y1]")
    return tuple(nums)


def compare(before_path, after_path, only, ignore, tolerance, diff_path):
    """Return (status, message) with status 0, 1 or 2."""
    for p in (before_path, after_path):
        if not os.path.isfile(p):
            return 2, f"missing file: {p}"
    try:
        a = Image.open(before_path).convert("RGB")
        b = Image.open(after_path).convert("RGB")
    except (OSError, ValueError) as e:
        return 2, f"unreadable image ({e}): capture again"
    if a.size != b.size:
        return 2, f"different sizes {a.size} vs {b.size}: capture again with the same screen size and density"
    width, height = a.size
    diff = ImageChops.difference(a, b)
    # a pixel changed when any channel differs by more than the tolerance
    r, g, bl = diff.split()
    mx = ImageChops.lighter(ImageChops.lighter(r, g), bl)
    changed = mx.point(lambda v: 255 if v > tolerance else 0)
    mask = Image.new("L", (width, height), 255 if not only else 0)
    draw = ImageDraw.Draw(mask)
    for x0, y0, x1, y1 in only:
        draw.rectangle([x0, y0, x1 - 1, y1 - 1], fill=255)
    for x0, y0, x1, y1 in ignore:
        draw.rectangle([x0, y0, x1 - 1, y1 - 1], fill=0)
    changed = ImageChops.multiply(changed, mask)
    box = changed.getbbox()
    area = sum(mask.histogram()[1:])
    if area == 0:
        return 2, "empty comparison area: check the --only/--ignore boxes against the image size"
    count = changed.histogram()[255]
    if diff_path:
        os.makedirs(os.path.dirname(os.path.abspath(diff_path)), exist_ok=True)
        out = Image.blend(b, Image.new("RGB", b.size, (255, 255, 255)), 0.6)
        out.paste(Image.new("RGB", b.size, (255, 0, 0)), mask=changed)
        out.save(diff_path)
    if count == 0:
        return 0, f"unchanged ({area} pixels compared)"
    pct = 100.0 * count / area
    return 1, (f"CHANGED {count} px ({pct:.3f}% of {area} compared), bbox x0={box[0]} y0={box[1]} "
               f"x1={box[2]} y1={box[3]}" + (f", diff image {diff_path}" if diff_path else ""))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("before")
    ap.add_argument("after")
    ap.add_argument("--only", action="append", type=parse_box, default=[])
    ap.add_argument("--ignore", action="append", type=parse_box, default=[])
    ap.add_argument("--tolerance", type=int, default=0)
    ap.add_argument("--diff")
    try:
        args = ap.parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    if os.path.isdir(args.before) != os.path.isdir(args.after) and (
            os.path.isdir(args.before) or os.path.isdir(args.after)):
        print("ERROR: give two files or two directories", file=sys.stderr)
        return 2
    worst = 0
    if os.path.isdir(args.before):
        names = sorted(f for f in os.listdir(args.before) if f.lower().endswith(".png"))
        extra = sorted(f for f in os.listdir(args.after) if f.lower().endswith(".png") and f not in names)
        if not names:
            print(f"ERROR: no PNG in {args.before}", file=sys.stderr)
            return 2
        for n in names:
            d = os.path.join(args.diff, n) if args.diff else None
            status, msg = compare(os.path.join(args.before, n), os.path.join(args.after, n),
                                  args.only, args.ignore, args.tolerance, d)
            print(f"{n}: {msg}")
            worst = max(worst, status)
        for n in extra:
            print(f"{n}: new screen (no baseline)")
        return worst
    status, msg = compare(args.before, args.after, args.only, args.ignore, args.tolerance, args.diff)
    print(msg)
    return status


if __name__ == "__main__":
    sys.exit(main())
