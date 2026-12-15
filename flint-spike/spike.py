#!/usr/bin/env python3
"""
Phase 0 spike: what does the handwriting look like on a Pebble 2 Duo?

    python3 flint-spike/spike.py

Throwaway. Not part of the build, writes only into flint-spike/out/.

Cuts every drawn word from the ORIGINAL tablet ink at 72% of its Time 2 size
(144/200), then turns it into pure black and white in a few different ways,
and composites a handful of faces at 144x168.

Placement is the shipping Time 2 layout (tools/test/dump_layout.c) scaled by
0.72, so it is APPROXIMATE. The real flint layout will have its own tuned
constants. This is for judging legibility and stroke weight, not spacing.
"""

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import extract_handwriting as ex                # noqa: E402

OUT = Path(__file__).resolve().parent / "out"
TESTDIR = ROOT / "tools" / "test"

# 144 / 200. The vertical ratio is 0.737, so one uniform factor leaves a
# little spare height, which goes on top as a 2px offset.
K = 0.72
W, H = 144, 168
DY = 2

# Thresholds for the plain cut, on the 0-255 coverage after reduction.
# Lower means more pixels become ink, so a heavier stroke.
THRESHOLDS = [48, 80, 112, 144]

TIMES = ["04:28", "05:21", "06:45", "00:00", "10:59", "03:00"]


def cut_all():
    """-> {word: greyscale image at flint size, baseline aligned}."""
    entries = json.load(ex.MANIFEST.open())
    by_cell = {}
    for e in entries:
        by_cell.setdefault((e["family"], e["page"]), []).append(e)
    boxes = ex.family_boxes()
    found = {}
    pdfs = sorted(ex.DRAWN.glob("*.pdf"), key=lambda f: f.stat().st_mtime)
    for pdf in pdfs:
        layers = ex.annotation_layers(pdf)
        guessed = None
        for page_no in sorted(layers):
            background, alpha = layers[page_no]
            mark = ex.read_mark(background)
            if mark is None:
                guessed = guessed or ex.family_from_name(pdf)
                if guessed is None:
                    continue
                mark = (guessed, page_no - 1)
            fam, page = mark
            box_h, box_base = boxes[fam]
            for e in by_cell.get((fam, page), []):
                img = cut(alpha, e, box_h, box_base)
                if img is not None:
                    found[e["word"]] = img
    return found


def cut(alpha, e, box_h, box_base):
    """The same band extract() takes, reduced by scale/K instead of scale.

    Returned as raw coverage, before any contrast stretch, so each 1-bit
    variant below can make its own decision about where the edge is.
    """
    bx, by, bw, bh = e["box"]
    scale = e["scale"]
    base_page = by + e["baseline"]
    band_top = base_page - box_base * scale
    band_bot = band_top + box_h * scale
    region = alpha.crop((bx, band_top, bx + bw, band_bot))
    if sum(region.histogram()[129:]) < 200:
        return None
    ink = region.point(lambda v: 255 if v > ex.EDGE else 0).getbbox()
    if ink is None:
        return None
    band = region.crop((ink[0], 0, ink[2], region.height))
    # Area-averaging reduction: the right filter for a large downscale, and
    # it gives an honest coverage value per output pixel.
    w = max(1, round(band.width / scale * K))
    h = max(1, round(box_h * K))
    return band.resize((w, h), Image.BOX)


def layouts():
    """-> {time: [(word, x, top)]} from the shipping Time 2 layout."""
    tmp = Path(tempfile.mkdtemp())
    try:
        exe = tmp / "dump_layout"
        subprocess.run(["gcc", "-std=c11", "-I.", "-O1", "-w", "-o", str(exe),
                        "dump_layout.c", "stub.c"], cwd=TESTDIR, check=True)
        import re
        ids = re.findall(r"^#define RESOURCE_ID_(\w+)\s+(\d+)",
                         (TESTDIR / "generated.h").read_text(), re.M)
        res = {int(v): "w_" + n[2:].lower() for n, v in ids
               if n.startswith("H_")}
        out = {}
        for t in TIMES:
            run = subprocess.run([str(exe), "2026-08-22", t],
                                 capture_output=True, text=True, check=True)
            rows = []
            for line in run.stdout.split("\n"):
                if line.strip():
                    rid, x, top, _, _ = (int(v) for v in line.split())
                    rows.append((res[rid], x, top))
            out[t] = rows
        return out
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def to_1bit(img, how):
    """Coverage -> 0/255 ink mask."""
    if how == "dither":
        return img.convert("1", dither=Image.FLOYDSTEINBERG).convert("L")
    return img.point(lambda v: 255 if v >= how else 0)


def face(words, layout, how, dark_paper):
    paper = 0 if dark_paper else 255
    ink = 255 - paper
    canvas = Image.new("L", (W, H), paper)
    for word, x, top in layout:
        if word not in words:
            continue
        mask = to_1bit(words[word], how)
        canvas.paste(ink, (round(x * K), round(top * K) + DY), mask)
    return canvas


def main():
    OUT.mkdir(exist_ok=True)
    print("cutting words from the tablet ink...")
    words = cut_all()
    print("  %d words" % len(words))
    lays = layouts()
    variants = THRESHOLDS + ["dither"]

    # One sheet per time: rows are the two polarities, columns the variants.
    # Each face is shown at 3x with nearest-neighbour, so pixels stay pixels.
    z, gap = 3, 12
    for t, lay in lays.items():
        sheet = Image.new("L", (len(variants) * (W * z + gap) + gap,
                                2 * (H * z + gap) + gap), 128)
        for r, dark in enumerate((True, False)):
            for c, how in enumerate(variants):
                f = face(words, lay, how, dark)
                if c == 1 and dark:
                    f.save(OUT / ("actual-size-%s.png" % t.replace(":", "")))
                f = f.resize((W * z, H * z), Image.NEAREST)
                sheet.paste(f, (gap + c * (W * z + gap),
                                gap + r * (H * z + gap)))
        name = OUT / ("sheet-%s.png" % t.replace(":", ""))
        sheet.save(name)
        print("  %s" % name.relative_to(ROOT))

    # The smallest words on their own, where legibility is most at risk.
    small = ["w_st", "w_nd", "w_rd", "w_th", "w_d2", "w_d8", "w_mon8",
             "w_dow_wed", "w_minutes", "w_nearly", "w_just_gone"]
    # Every word drawn at 4x, one row per variant, cropped to its own ink
    # so the rows stay short.
    z4 = 4
    crops = {w: words[w].crop(words[w].point(
        lambda v: 255 if v > 20 else 0).getbbox()) for w in small}
    row_h = max(c.height for c in crops.values()) * z4 + 12
    row_w = sum(c.width * z4 + 16 for c in crops.values()) + 16
    strip = Image.new("L", (row_w, row_h * len(variants)), 0)
    for r, how in enumerate(variants):
        x = 8
        for w in small:
            m = to_1bit(crops[w], how)
            m = m.resize((m.width * z4, m.height * z4), Image.NEAREST)
            strip.paste(255, (x, r * row_h + 6), m)
            x += m.width + 16
    strip.save(OUT / "small-words.png")
    print("  flint-spike/out/small-words.png")


if __name__ == "__main__":
    main()
