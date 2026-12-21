#!/usr/bin/env python3
"""Render every word the watchface can show, and emit the geometry the C needs.

Why images rather than a font
-----------------------------
Drawing text meant asking Pebble to place glyphs, then separately guessing where
they had landed in order to reveal them a slice at a time. The two never agreed
to the pixel and the reveal animation leaked fragments for three iterations.
With images the geometry is exact: the reveal draws a sub-rectangle, so nothing
unrevealed is ever drawn at all.

ONE TYPEFACE PER BUILD: THE HANDWRITING, OR THE FONT
----------------------------------------------------
    python3 tools/tune.py            # the handwriting (default)
    python3 tools/tune.py --font     # the rendered font instead

A build packages exactly one of the two. They used to ship side by side,
with a setting to swap them on the wrist, so the handwriting could be
compared against the font while it was drawn a family at a time. Carrying
both came to 263 kB of resources against a 256 kB limit, so once every word was drawn
the comparison stopped earning its keep.

The font is RENDERED on every run regardless, and has to be: the family
boxes are measured from its ink, extract_handwriting.py cuts the drawn pages
to those boxes, and handwriting-templates/ holds these same images as the
pages to draw over. --font only changes what is PACKAGED and what WORDS[]
points at. Height and baseline come from the family box either way, so the
layout is identical in both; only the word widths differ.

Without --font, every word must be drawn - there is no per-word fallback
between the two any more, and main() refuses to write a geometry.h with a
hole in it. With --font the handwriting is not read at all, so a fresh clone
with no ink builds fine, and so does someone who has changed the font and
wants to see it before drawing anything. That is the whole point of keeping
the TTF in the repo.


Canvas heights are UNIFORM PER SIZE FAMILY
------------------------------------------
Every word in a family gets the same canvas height - the union of the family's
ink extents, ascender line to descender line - with the baseline at the same
offset in every one. Widths stay tight to each word's own ink.

That means the layout's row pitch is constant, so a word's neighbours never
move when it is replaced by a different word: "twenty-" holds still as "three"
becomes "four", and baselines land on the same lines all day, like ruled paper.

It costs the property the tight-canvas version had - that every visual ink gap
was exactly ROW_GAP. Now ROW_GAP is only the MINIMUM gap, reached when a full
descender sits above a full ascender; elsewhere the gap opens up by whatever
ink the two words do not use. That trade was made deliberately: even baselines
matter more than even ink gaps, both on screen and as a substrate to draw real
handwriting over in version 2.

The padding also exists to be drawn into. A tight "one" was 16px tall and left
nowhere to put a flourish; on the family box it is 47px with room above and
below the baseline.

    python3 tools/tune.py            # requires Pillow
    python3 tools/tune.py --rebox    # when a family box has changed size

The family boxes are measured from real ink, so they move when a word is
added and they differ by a pixel between machines. When one moves, the
handwriting cut against the old one no longer fits, and this tool and
extract_handwriting.py deadlock waiting on each other. --rebox is the way
out; see drop_stale_handwriting() and UPGRADING.md 11c.
"""

import json
import re
import sys
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
except ImportError:
    sys.exit("Pillow is required:  "
             "pip install Pillow --break-system-packages")

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "src" / "c" / "config.h"
GEOM = ROOT / "src" / "c" / "geometry.h"
TESTGEN = ROOT / "tools" / "test" / "generated.h"
PACKAGE = ROOT / "package.json"
TTF = ROOT / "resources" / "fonts" / "watchface.ttf"
IMGDIR = ROOT / "resources" / "images"
EXPORT = ROOT / "handwriting-templates"
INKINDEX = ROOT / "handwriting-templates" / "ink" / "index.json"

# The black-and-white watches - Pebble 2 Duo (flint) and Pebble 2 (diorite),
# 144x168 at one bit per pixel. See bw_pass() at the bottom of this file.
CONFIG_BW = ROOT / "src" / "c" / "config_bw.h"
GEOM_BW = ROOT / "src" / "c" / "geometry_bw.h"
TESTGEN_BW = ROOT / "tools" / "test" / "generated_bw.h"
INKINDEX_BW = ROOT / "handwriting-templates" / "ink" / "index_bw.json"

SS = 4          # supersample factor, for antialiasing
LEVELS = 16     # 4-bit palette
PAD = 80

# Contrast stretch applied after downsampling.
#
# Pebble has only four levels per channel, so a normal antialiased edge - which
# a desktop renders across dozens of shades - lands on two or three chunky greys
# instead. Half of every stroke ended up grey and the words read as grey rather
# than white, even though the cores were correct.
#
# Coverage below INK_LO becomes background, above INK_HI becomes full ink, and
# the narrow band between keeps a one-pixel softened edge. At 70/150 about 84%
# of each stroke is full ink.
#
# Lower INK_LO and raise INK_HI for softer, greyer edges; narrow the gap toward
# a hard threshold for crisper, more aliased ones.
INK_LO = 70
INK_HI = 150

# Emboldening for dark ink on a light background.
#
# Measured from photographs of the real watch: black-on-white strokes come out
# 19.7% thinner than white-on-black ones (2.22 vs 2.75 device px on "three",
# and the same 0.77-0.83 ratio on three other rows). Light strokes bloom on
# this panel and dark ones do not, and the effect is worst where the strokes
# are thinnest.
#
# It cannot be fixed by making every word bolder, because it is a RATIO: doing
# that lifts both schemes and leaves the gap exactly where it was. It cannot be
# fixed from the palette either - that can only move where the perceived edge
# sits among the levels, which is worth at most +5.7%, a quarter of the gap.
#
# So a second, slightly bolder outline is baked into LEVELS 1 AND 2, which the
# light-on-dark palette renders as paper and the dark-on-light palette renders
# as ink. Levels 3-15 are untouched, so white-on-black is pixel-for-pixel what
# it has always been. Costs no extra images and no extra memory.
#
# The blend is a fraction of a one-supersample-pixel dilation, so 0.26 is about
# 0.065 device px of extra outline on each side. That measured +15.8% across
# all 69 words, which was the target: it matches the NOMINAL stroke width baked
# into the bitmaps rather than matching white-on-black, since white-on-black is
# itself running ~6% fat from bloom.
BOLD_BLEND = 0.26
RING_TOP = 2      # levels 1..RING_TOP carry the bolder outline

ONES = ["one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
        "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen",
        "sixteen", "seventeen", "eighteen", "nineteen"]
MONTHS = ["Jan.", "Feb.", "Mar.", "Apr.", "May", "Jun.",
          "Jul.", "Aug.", "Sep.", "Oct.", "Nov.", "Dec."]

# SUNDAY FIRST, to match struct tm's tm_wday. handwritten.c indexes
# kWeekdays[] with tm_wday directly, so this order is load-bearing: rotating
# it silently shifts every weekday by a day rather than failing to build.
WEEKDAYS = ["Sun.", "Mon.", "Tue.", "Wed.", "Thu.", "Fri.", "Sat."]


def words():
    """(C enum name, size family, text). '|' means half a space."""
    out = [("W_" + w.upper(), "TIME", w) for w in ONES]
    out.append(("W_TWENTY", "TIME", "twenty"))
    out.append(("W_TWENTYDASH", "TIME", "twenty-"))
    for w in ("quarter", "half", "past", "to", "midnight", "midday", "noon"):
        out.append(("W_" + w.upper(), "TIME", w))
    out.append(("W_MINUTE", "MINS", "minute"))
    out.append(("W_MINUTES", "MINS", "minutes"))
    out.append(("W_SOLO_MIDNIGHT", "SOLO", "midnight"))
    out.append(("W_SOLO_MIDDAY", "SOLO", "midday"))
    out += [("W_D%d" % d, "DATE", str(d)) for d in range(10)]
    out += [("W_MON%d" % (i + 1), "DATE", m) for i, m in enumerate(MONTHS)]
    out += [("W_" + o.upper(), "ORD", o) for o in ("st", "nd", "rd", "th")]
    # Appended LAST on purpose. Resource ids are this list's index + 1, so
    # adding anywhere earlier would renumber every word after it and churn
    # geometry.h and package.json for no reason.
    out += [("W_DOW_" + d[:3].upper(), "DATE", d) for d in WEEKDAYS]
    # On the hour there is no minute to speak, so the phrase is two or three
    # short words with the whole screen to themselves. They are rendered in
    # the SOLO family for that reason - the same size the lone "midnight"
    # has always used - which is why one..eleven appear twice, once as a
    # minute number and once as an hour.
    out += [("W_SOLO_" + w.upper(), "SOLO", w) for w in ONES[:11]]
    out.append(("W_SOLO_OCLOCK", "SOLO", "o'|clock"))
    for w in ("the", "witching", "hour"):
        out.append(("W_SOLO_" + w.upper(), "SOLO", w))
    # "twenty-five" set on ONE line. Only the spoken rounding mode uses it,
    # where it frees the row the hedge needs; the exact mode still splits,
    # because "twenty-seven" is 206px and would run off the screen.
    out.append(("W_TWENTYFIVE", "TIME", "twenty-five"))
    # The hedges get their own family rather than joining MINS: they carry
    # descenders ("just gone" has a j and a g, "nearly" a y) which would push
    # the MINS box from 16px to 32 and shift every stacked layout in the
    # other modes.
    out.append(("W_JUST_GONE", "HEDGE", "just|gone"))
    out.append(("W_NEARLY", "HEDGE", "nearly"))
    return out


def read_sizes(path=CONFIG):
    text = path.read_text()
    out = {}
    for key in ("TIME", "SOLO", "MINS", "DATE", "ORD", "HEDGE"):
        m = re.search(r"^\s*#define\s+FONT_SIZE_%s\s+(\d+)" % key, text, re.M)
        if not m:
            sys.exit("could not find FONT_SIZE_%s in %s" % (key, path.name))
        out[key] = int(m.group(1))
    return out


def read_layout(path=CONFIG):
    """The layout constants needed for the vertical budget check."""
    text = path.read_text()
    out = {}
    for key in ("ROW_GAP", "REL_TOP", "DATE_BASELINE", "SCREEN_H",
                "OFFSET_SPLIT_HEAD", "OFFSET_HOUR", "OFFSET_BLOCK",
                "OFFSET_BLOCK_FIVE"):
        m = re.search(r"^\s*#define\s+%s\s+(-?\d+)" % key, text, re.M)
        if not m:
            sys.exit("could not find %s in %s" % (key, path.name))
        out[key] = int(m.group(1))
    return out


def half_space(font):
    return max(1, round((font.getbbox("x x")[2] - font.getbbox("xx")[2]) / 2))


def draw_word(d, xy, text, font, scale, base_font):
    """'|' inserts half a space - "o' clock" reads better than "o'clock",
    but a full space is too wide."""
    if "|" not in text:
        d.text(xy, text, font=font, fill=255, anchor="ls")
        return
    a, b = text.split("|")
    x, y = xy
    d.text((x, y), a, font=font, fill=255, anchor="ls")
    adv = (base_font.getbbox(a)[2] - base_font.getbbox(a)[0]
           + half_space(base_font))
    d.text((x + adv * scale, y), b, font=font, fill=255, anchor="ls")


def _downsample(big):
    """Supersampled 8-bit coverage -> device resolution, contrast stretched."""
    img = big.resize((PAD * 2 + 320, PAD * 2 + 140), Image.LANCZOS)
    return img.point([0 if v < INK_LO else
                      (255 if v > INK_HI else
                       int(255 * (v - INK_LO) / (INK_HI - INK_LO)))
                      for v in range(256)])


def render_word(text, size):
    """-> (ink cropped tight, baseline offset from its top, bolder outline)

    The third image is the same word grown by a fraction of a pixel, cropped
    to the SAME box as the first. Clipping it to the normal word's box rather
    than its own is deliberate: it keeps every canvas size, baseline and
    family box exactly as it was, so adding the emboldening does not move a
    single word on screen. The cost is that the outline is missing at the
    glyph's outermost extremity, which is a few pixels per word.
    """
    big_font = ImageFont.truetype(str(TTF), size * SS)
    small = ImageFont.truetype(str(TTF), size)
    big = Image.new("L", ((PAD * 2 + 320) * SS, (PAD * 2 + 140) * SS), 0)
    draw_word(ImageDraw.Draw(big), (PAD * SS, (PAD + 70) * SS), text, big_font,
              SS, small)

    img = _downsample(big)
    box = img.point(lambda v: 255 if v > 12 else 0).getbbox()
    if box is None:
        sys.exit("nothing rendered for %r" % text)

    if BOLD_BLEND > 0:
        grown = big.filter(ImageFilter.MaxFilter(3))     # 1 supersample px
        bold = _downsample(Image.blend(big, grown, BOLD_BLEND))
    else:
        bold = img

    return img.crop(box), (PAD + 70) - box[1], bold.crop(box)


# Pebble has 64 colours - two bits per channel - so the only greys that exist
# are 0, 85, 170 and 255. A 16-step GREY palette therefore collapses to four
# distinct colours during conversion, and the SDK re-indexes the pixels to
# match. That silently destroys the index->intensity mapping the watchface
# relies on, and every word renders as near-black.
#
# So the source palette uses 16 colours that stay distinct after quantisation,
# encoding the level in the red and green channels. What they look like does
# not matter: the C overwrites the whole palette at load with a paper-to-ink
# ramp. Only distinctness matters.
CH = [0, 85, 170, 255]


def level_colour(i):
    return CH[i & 3], CH[(i >> 2) & 3], 0


def family_boxes(rendered):
    """-> {family: (max ascent, max descent)} over every word in that family.

    Font metrics are deliberately NOT used here. A script face's declared
    ascent/descent are far larger than any glyph it actually draws, and padding
    to them would waste 20-odd pixels a row that this layout cannot spare. The
    union of real ink extents is the tightest box that still holds every word.
    """
    box = {}
    for _name, fam, _text, crop, baseline, _bold in rendered:
        asc, desc = baseline, crop.height - baseline
        a, d = box.get(fam, (0, 0))
        box[fam] = (max(a, asc), max(d, desc))
    return box


def pad_to_box(crop, baseline, box):
    """Place a tight crop on its family box, aligned by BASELINE - which is the
    whole point: every word in a family then shares one baseline offset, so
    swapping one for another moves nothing."""
    asc, desc = box
    out = Image.new("L", (crop.width, asc + desc), 0)
    out.paste(crop, (0, asc - baseline))
    return out


def check_fit(rendered, box, layout):
    """Does the tallest possible phrase still clear the screen and the date?

    The worst case is a split minute word: four TIME rows stacked
    ("twenty-" / "eight" / "past" / "midnight" at :28). This checks the
    vertical budget only - pure arithmetic over the boxes and the config
    constants. It is a guard rail, NOT verification: the layout itself is
    verified by compiling handwritten.c against a Pebble stub and sweeping all
    1440 minutes, per CONTEXT.md section 5.
    """
    A, D = box["TIME"]
    H, G = A + D, layout["ROW_GAP"]
    rel_top = layout["REL_TOP"]
    date_ink_top = layout["DATE_BASELINE"] - box["DATE"][0]

    asc = {t: b for _n, f, t, _c, b, _bd in rendered if f == "TIME"}

    # Row 0 of a split phrase is always "twenty-"; its unused ascent is the
    # only slack at the top of the screen.
    # The row offsets are applied at DRAW time, so the budget has to include
    # them or it measures a layout nobody ever sees. Leaving them out made
    # this refuse a configuration that fits perfectly well on screen: the
    # hour row is drawn OFFSET_HOUR above where the bare stack puts it.
    # Only the two extreme rows bound the phrase, so only their offsets
    # appear here.
    top_canvas = rel_top - 2 * (H + G) + layout["OFFSET_SPLIT_HEAD"]
    ink_top = top_canvas + (A - asc["twenty-"])
    # The hour row's descent is fully used by "midnight", so no slack below.
    # Neither block lever applies in the exact mode, so they can only make
    # the bottom worse, never better - hence max(0, ...) rather than adding
    # one outright, which would excuse the exact mode a collision it would
    # actually have. The worse of the two bounds all three modes.
    ink_bottom = (rel_top + 2 * H + G + layout["OFFSET_HOUR"]
                  + max(0, layout["OFFSET_BLOCK"],
                        layout["OFFSET_BLOCK_FIVE"]))

    problems = []
    if ink_top < 0:
        problems.append("top row is clipped by %dpx (lower REL_TOP or ROW_GAP)"
                        % -ink_top)
    if ink_bottom > date_ink_top - 1:
        problems.append("hour row collides with the date by %dpx "
                        "(raise DATE_BASELINE, or lower REL_TOP/ROW_GAP)"
                        % (ink_bottom - date_ink_top + 1))

    print("\nvertical budget (worst case, :28 'twenty-eight past midnight')")
    print("  TIME box      %dpx  (ascent %d / descent %d)" % (H, A, D))
    print("  phrase ink    %d..%d" % (ink_top, ink_bottom))
    print("  date ink top  %d          clearance %dpx"
          % (date_ink_top, date_ink_top - ink_bottom))
    print("  min visible gap between rows: %dpx (= ROW_GAP)" % G)
    if problems:
        sys.exit("\nDOES NOT FIT:\n  - " + "\n  - ".join(problems))


def write_test_header(rendered, box, hand, font=False, path=TESTGEN,
                      sizes=None, render=None):
    """Scaffolding for tools/test/harness.c. Never compiled into the watchface.

    Two things the SDK or the watchface would otherwise provide:

      RESOURCE_ID_*  - normally generated by the Pebble build from
                       package.json; the harness builds without the SDK.
      WORD_INK[]     - each word's REAL ink extents. The shipping WORDS[]
                       table carries the family box instead, so a canvas is
                       routinely taller than the letters inside it and
                       bounds-checking against it would be meaningless. The
                       harness needs the ink to know what is actually visible.
    """
    if not path.parent.is_dir():
        return
    out = ["/* GENERATED by tools/tune.py - do not edit. */",
           "/* Test scaffolding only. Not compiled into the watchface. */",
           "", "#pragma once", "#include <stdint.h>", ""]
    n = len(rendered)
    for i, (name, _fam, _text, _crop, _base, _bold) in enumerate(rendered):
        out.append("#define RESOURCE_ID_%s %d" % (name.upper(), i + 1))
    # Handwriting ids continue past the font's, in the same order the media
    # list puts them, so the two agree without either having to be sorted.
    nxt = n + 1
    for name, _fam, _text, _crop, _base, _bold in rendered:
        if name in hand:
            out.append("#define RESOURCE_ID_H_%s %d" % (name.upper()[2:], nxt))
            nxt += 1
    out += ["", "typedef struct { uint8_t asc, desc; } WordInk;", "",
            "/* Ink above and below the baseline, per word, in whichever",
            "   typeface this build carries. The shipping WORDS[] has the family",
            "   BOX, which is routinely taller than the letters in it, so",
            "   bounds-checking against that would pass anything. This is what",
            "   is really visible - for the handwriting, measured off the drawn",
            "   page; for the font, off its own render. */",
            "static const WordInk WORD_INK[%d] = {" % n]
    for name, fam, text, crop, baseline, _bold in rendered:
        asc, desc = ((baseline, crop.height - baseline) if font
                     else (hand[name]["asc"], hand[name]["desc"]))
        out.append("  {%d, %d},%s/* %s */"
                   % (asc, desc, " " * max(1, 10 - len(str(asc))), text))
    out += ["};", ""]

    # Which words exist in the second typeface, recorded SEPARATELY from
    # WORDS[]. The harness needs to check that an undrawn word falls back to
    # the font exactly and a drawn one does not, and it cannot ask WORDS[]
    # that question - comparing the table against itself would pass whatever
    # the table happened to say.
    # The words as text, so harness diagnostics can name what collided
    # rather than printing two integers and leaving the reader to count
    # through the enum.
    out += ["/* The words themselves, for readable failure messages. */",
            "static const char *const WORD_TEXT[] = {"]
    for name, _fam, text, _c, _b, _bold in rendered:
        out.append('  "%s",' % text.replace("|", " "))
    out += ["};", ""]

    out += ["/* Has this word been drawn by hand? Independent of WORDS[]. */",
            "static const uint8_t WORD_DRAWN[] = {"]
    for name, _fam, text, _c, _b, _bold in rendered:
        out.append("  %d,   /* %s */" % (1 if name in hand else 0, text))
    out += ["};", ""]

    # x-height per family, so the harness can tell a descender reaching into
    # the lowercase bodies below it from one merely passing an ascender. It
    # has to be per FAMILY: "minutes" is set at a different size from the
    # number above it, and using the number's x-height for it produced
    # failures on a layout that is actually fine.
    sizes = sizes or read_sizes()
    render = render or render_word
    xh = {}
    for fam in ("TIME", "SOLO", "MINS", "DATE", "ORD", "HEDGE"):
        # "on" has neither an ascender nor a descender, so its ink height is
        # the x-height outright.
        xh[fam] = render("on", sizes[fam])[0].height
    # One table for both typefaces, and that is not a shortcut: the template
    # drawn over carries the font's mean line, so handwriting drawn to it has
    # the font's x-height by construction. If that ever stops being true the
    # templates changed, and this needs splitting too.
    out += ["/* x-height of each word's family - the lowercase body height.",
            "   Shared by both typefaces: the drawing template's mean line IS",
            "   this number, so anything drawn to it matches by construction. */",
            "static const uint8_t WORD_XHEIGHT[] = {"]
    for name, fam, text, _c, _b, _bold in rendered:
        out.append("  %d,%s/* %-9s %s */" % (xh[fam], " " * 3, fam, text))
    out += ["};", ""]

    path.write_text("\n".join(out))


def to_palette(img, bold=None):
    """Quantise to LEVELS levels. Index 0 is transparent; the C rewrites the
    palette at load so ink and paper colours stay configurable.

    LEVEL LAYOUT
        0           transparent
        1..RING_TOP the emboldening outline (see BOLD_BLEND). Paper for light
                    ink on a dark background, ink for dark ink on a light one.
        RING_TOP+1  the word itself, exactly as it has always been quantised.
          ..15

    Levels 1 and 2 used to hold the faintest edge of the word, and both
    already rendered as plain paper in every colour scheme - 3.4% of the ink
    pixels doing nothing at all. Reusing them for the outline is free, and
    means levels 3-15 keep their old meaning to the pixel.
    """
    q = img.point(lambda v: min(LEVELS - 1, v * LEVELS // 256))
    data = list(q.getdata())
    data = [0 if v <= RING_TOP else v for v in data]

    if bold is not None:
        grown = list(bold.getdata())
        for i, v in enumerate(data):
            if v == 0 and grown[i] > 0:
                data[i] = 2 if grown[i] >= 128 else 1

    out = Image.new("P", q.size)
    out.putdata(data)
    pal = []
    for i in range(LEVELS):
        pal += list(level_colour(i))
    pal += [0, 0, 0] * (256 - LEVELS)
    out.putpalette(pal)
    return out


def png_size(path):
    """(width, height) straight out of the PNG header.

    Read from the file rather than from whatever object wrote it, because
    the whole point is to catch a file that is not the size its geometry
    row claims. Asking Pillow to re-render it, or trusting the size the
    caller thinks it saved, would just agree with the mistake.
    """
    b = path.read_bytes()
    if b[:8] != b"\x89PNG\r\n\x1a\n" or b[12:16] != b"IHDR":
        sys.exit("%s is not a PNG" % path)
    import struct
    return struct.unpack(">II", b[16:24])


def check_declared_sizes(rows, hand, box, rebox=False):
    """Every WORDS[] row must match the image on disk, to the pixel.

    This is the check that was missing when the DATE canvas grew from 28px
    to 29. geometry.h duly said 29, because it computes the box from the
    font; the handwritten images were still being cut to 28, because the
    tool that cut them took its height from a stale template. Nothing
    compared the two. On the watch, a bitmap drawn into a rect a pixel
    taller than itself repeats a row, so every weekday - the only DATE words
    whose ink reaches the top of the box - grew a smear underneath.

    It is worth doing here rather than in the harness: the harness never
    sees the images, only the numbers, and the numbers agreed with each
    other perfectly. The disagreement was between a number and a file.
    """
    problems = []
    for name, w, h, _base, _text in rows:
        got = png_size(IMGDIR / ("%s.png" % name.lower()))
        if got != (w, h):
            problems.append("  %-16s font   declared %dx%d, image is %dx%d"
                            % (name, w, h, got[0], got[1]))
    for name, fam, _text in words():
        if name not in hand:
            continue
        want = (hand[name]["w"], box[fam][0] + box[fam][1])
        got = png_size(IMGDIR / ("h_%s.png" % name.lower()[2:]))
        if got != want:
            problems.append("  %-16s hand   declared %dx%d, image is %dx%d"
                            % (name, want[0], want[1], got[0], got[1]))
    if problems and rebox and all("hand" in x for x in problems):
        return          # --rebox has already said its piece above
    if problems:
        sys.exit("the images on disk do not match the geometry about to be "
                 "written:\n" + "\n".join(problems) +
                 "\n\nA 'font' row is this run disagreeing with images this "
                 "run just wrote, which\nis a bug in tune.py rather than "
                 "anything to fix in the tree.\n"
                 "A 'hand' row should have been caught earlier by "
                 "--rebox; see\ndrop_stale_handwriting().")


def drop_stale_handwriting(hand, box, rebox):
    """Handwriting cut against a DIFFERENT family box than the one about to
    be written. Returns the subset that still fits; the rest fall back to the
    font, which is a state the watchface already supports.

    WHY THIS CANNOT JUST BE AN ERROR
    --------------------------------
    The two tools depend on each other in a circle. extract_handwriting.py
    cuts each word to the family box it reads out of geometry.h; tune.py
    writes geometry.h, and refuses to write it while the images disagree. So
    the moment a family box changes size, neither tool can run: the ink is
    stale until geometry.h moves, and geometry.h will not move until the ink
    is re-cut. That is a dead end with no way out except editing a generated
    file by hand, which is exactly what these guards exist to prevent.

    The box changes for two reasons, and both are ordinary. Adding a word
    can widen a family - the weekdays did. And the box is measured from real
    ink, so a machine whose FreeType rasterises one descender a row shorter
    measures a box one pixel shorter. That second one bites whenever the
    generated files were last written somewhere else, which makes this a
    thing that happens to anyone picking the project up.

    So --rebox breaks the circle in the safe direction: write the new
    geometry, leave the mis-cut words on the font, and say loudly which ones
    and what to run next. A word on the font is legible and correct, just
    not yet handwritten. Silence is what would be dangerous, so this never
    happens without being asked for.
    """
    stale = []
    for name in sorted(hand):
        want = (hand[name]["w"], box[hand[name]["family"]][0]
                + box[hand[name]["family"]][1])
        path = IMGDIR / ("h_%s.png" % name.lower()[2:])
        if not path.exists() or png_size(path) != want:
            stale.append((name, want, png_size(path) if path.exists() else None))
    if not stale:
        return hand

    fams = sorted({hand[n]["family"] for n, _w, _g in stale})
    detail = "\n".join(
        "  %-16s geometry wants %dx%d, the image is %s"
        % (n, w[0], w[1], "missing" if g is None else "%dx%d" % g)
        for n, w, g in stale)
    if not rebox:
        sys.exit(
            "%d handwritten word(s) were cut against a different box than "
            "the one\nthis run measures - %s:\n\n%s\n\n"
            "extract_handwriting.py cuts to whatever geometry.h says, and "
            "this refuses\nto write geometry.h while they disagree, so "
            "neither tool can go first.\nBreak the circle:\n\n"
            "    python3 tools/tune.py --rebox          # new geometry, "
            "those words on the font\n"
            "    python3 tools/extract_handwriting.py   # re-cut them to it\n"
            "    python3 tools/tune.py                  # embed them again\n\n"
            "Nothing is lost; the ink lives in handwriting-templates/drawn/ "
            "and is\nre-cut from the PDFs every time."
            % (len(stale), ", ".join(fams), detail))

    # They are KEPT, not dropped. Parking them on the font was the old way
    # out, and the font is no longer in the table to park them on - so this
    # writes the new geometry describing images that do not match it yet,
    # which is only safe because the very next step re-cuts them to it.
    print("--rebox: writing the new geometry for %d word(s) whose images do "
          "not fit\nit yet - %s:\n%s\n"
          % (len(stale), ", ".join(fams), detail))
    print("*** THE TREE IS INCONSISTENT UNTIL BOTH OF THESE HAVE RUN ***\n"
          "    python3 tools/extract_handwriting.py   # re-cut to the new box\n"
          "    python3 tools/tune.py                  # no flag\n\n"
          "Do not build in between. A bitmap drawn into a rect that is not "
          "its own\nsize repeats to fill it, which reads as a smeared letter "
          "rather than an\nerror - check_resources.py refuses, and so do "
          "run.sh and the sweeps.\n")
    return hand


def handwriting():
    """-> {word name: metrics} for every word that has been drawn.

    Written by tools/extract_handwriting.py, which does the PDF work. This
    only needs the numbers: the images are already sitting in
    resources/images/h_*.png, at the right size, on the right family box.

    Missing entirely is the normal state for most of the vocabulary, and a
    word that is missing simply keeps the font in both typefaces - see
    build_rows(). That is what lets the handwriting be drawn a family at a
    time while the watchface stays usable throughout.
    """
    if not INKINDEX.exists():
        return {}

    # An index older than the pages it was made from is a silent way to ship
    # half the handwriting: the images sit in resources/images/ looking
    # complete, geometry.h points at only the ones the index knew about, and
    # nothing anywhere says so. That is exactly what happened the first time -
    # 83 images on disk, 50 in geometry.h, and the date drawn in the font
    # with no error from any tool.
    drawn = ROOT / "handwriting-templates" / "drawn"
    if drawn.is_dir():
        newest = max((f.stat().st_mtime for f in drawn.glob("*.pdf")),
                     default=0)
        if newest > INKINDEX.stat().st_mtime:
            sys.exit("handwriting-templates/ink/index.json is older than the "
                     "drawn pages.\nRun this first, or the new words will be "
                     "left out silently:\n"
                     "    python3 tools/extract_handwriting.py")
    # Keyed by the C enum name, because that is what everything downstream
    # has. The index is written from the template PNG stems, which are the
    # same names lowercased - matching the two by eye rather than upper()ing
    # meant every lookup silently missed and no handwriting was emitted at
    # all, with tune.py reporting complete success.
    out = {}
    for r in json.loads(INKINDEX.read_text()):
        # Images cut before the crop was anchored on the baseline are the
        # correct SIZE and sit two thirds of a pixel low, so neither the
        # size check below nor anything on the watch would flag them.
        if r.get("anchor") != "baseline":
            sys.exit("handwriting-templates/ink/index.json was written by an "
                     "older tools/extract_handwriting.py.\nThose images sit "
                     "slightly low. Re-cut them:\n"
                     "    python3 tools/extract_handwriting.py")
        out[r["word"].upper()] = r
    known = {name for name, _f, _t in words()}
    for name in sorted(set(out) - known):
        sys.exit("the ink index has %s, which is not a word this build knows. "
                 "Re-run tools/make_templates.py and redraw." % name)
    return out


def main():
    if not TTF.exists():
        sys.exit("missing font: %s" % TTF)
    sizes = read_sizes()
    layout = read_layout()
    IMGDIR.mkdir(parents=True, exist_ok=True)
    EXPORT.mkdir(parents=True, exist_ok=True)

    # Pass 1: render tight, so the family boxes can be measured.
    rendered = []
    for name, fam, text in words():
        crop, baseline, bold = render_word(text, sizes[fam])
        rendered.append((name, fam, text, crop, baseline, bold))

    box = family_boxes(rendered)
    check_fit(rendered, box, layout)
    # Which images ship: the handwriting by default, the font with --font.
    # In font mode the handwriting is not merely unused but not READ - so a
    # fresh clone with no ink at all, or ink that is out of date, or a box
    # change that would normally deadlock (see drop_stale_handwriting), none
    # of it can stop a font build. See SHIPPING THE FONT INSTEAD, above.
    font = "--font" in sys.argv[1:]
    if font and "--rebox" in sys.argv[1:]:
        sys.exit("--rebox re-cuts handwriting to a new box; --font does not use "
                 "the handwriting\nat all, so there is nothing for it to do. "
                 "Run --font on its own.")
    hand = {} if font else drop_stale_handwriting(
        handwriting(), box, rebox="--rebox" in sys.argv[1:])

    # Pass 2: pad every word onto its family box and write it out.
    rows, media, total = [], [], 0
    for name, fam, text, crop, baseline, bold in rendered:
        img = pad_to_box(crop, baseline, box[fam])
        ring = pad_to_box(bold, baseline, box[fam])
        stem = name.lower()
        path = IMGDIR / ("%s.png" % stem)
        to_palette(img, ring).save(path, transparency=0)
        total += path.stat().st_size
        img.save(EXPORT / ("%s.png" % stem))   # template to draw over for v2

        rows.append((name, img.width, img.height, box[fam][0], text))
        # Rendered every run, packaged only with --font. The rendering is
        # not optional: the family boxes are measured from this ink,
        # extract_handwriting.py cuts to those boxes, and handwriting-
        # templates/ carries these very images as the pages to draw over.
        if font:
            media.append({"type": "bitmap", "name": name.upper(),
                          "file": "images/%s.png" % stem,
                          "memoryFormat": "4BitPalette",
                          "storageFormat": "pbi"})

    # The handwriting, unless --font: then `hand` is empty and this adds
    # nothing.
    hand_media = []
    for name, _fam, _text, _crop, _base, _bold in rendered:
        if name not in hand:
            continue
        stem = "h_" + name.lower()[2:]
        if not (IMGDIR / ("%s.png" % stem)).exists():
            sys.exit("%s is in the ink index but %s.png is missing - "
                     "re-run tools/extract_handwriting.py" % (name, stem))
        hand_media.append({"type": "bitmap", "name": "H_" + name.upper()[2:],
                           "file": "images/%s.png" % stem,
                           "memoryFormat": "4BitPalette",
                           "storageFormat": "pbi"})
    media += hand_media

    # The watch launcher's own icon: 25x25, "menuIcon": true, made by
    # tools/make_icons.py from the drawn pages. Listed here rather than by
    # hand because this function writes the WHOLE media list, so anything
    # added to package.json directly is gone on the next run. Last, so no
    # word's resource id moves because of it, and the same in both builds -
    # it is the face's icon, not a word in either typeface.
    menu_icon = IMGDIR / "menu_icon.png"
    if menu_icon.exists():
        media.append({"type": "bitmap", "name": "MENU_ICON",
                      "file": "images/menu_icon.png", "menuIcon": True})
    else:
        print("note: no resources/images/menu_icon.png, so the watch will show "
              "the default\n      icon in its list. Make one with: "
              "python3 tools/make_icons.py")

    # Before a single number is written down, make sure the numbers describe
    # the files that are actually there.
    check_declared_sizes(rows, hand, box, rebox="--rebox" in sys.argv[1:])

    out = ["/* GENERATED by tools/tune.py - do not edit. */",
           "/* Canvas HEIGHT and BASELINE are uniform within a size family, so */",
           "/* swapping one word for another moves nothing around it. Widths   */",
           "/* stay tight to each word's own ink. */",
           "", "#pragma once", "#include <stdint.h>", ""]
    # Every word must be drawn: there is no second table to fall back to,
    # so a gap would be a resource id that does not exist and a word that
    # draws as nothing on the watch, at runtime, silently.
    missing = [] if font else [nm for nm, _f, _t in words() if nm not in hand]
    if missing:
        sys.exit("%d word(s) have no handwriting, and there is no fallback "
                 "between the two -\na build is one or the other:\n  %s\n\n"
                 "Draw them (UPGRADING.md 7b), or build with the font "
                 "instead:\n    python3 tools/tune.py --font"
                 % (len(missing), ", ".join(missing[:8])
                    + (", ..." if len(missing) > 8 else "")))

    out.append("/* Marks a geometry.h new enough to contain the weekday words.")
    out.append("   handwritten.c #errors without it, so a stale file cannot be")
    out.append("   built against silently - the same trick as TIME_BOX_H. */")
    out.append("#define GEOMETRY_HAS_WEEKDAYS 1")
    out.append("")
    out.append("/* Marks a geometry.h with ONE table. The font and the")
    out.append("   handwriting used to ship side by side as two, with a")
    out.append("   setting between them; handwritten.c #errors without this,")
    out.append("   so a file from that era cannot be built against. */")
    out.append("#define GEOMETRY_ONE_TABLE 1")
    out.append("")
    out.append("/* Which of the two this build carries. Informational - nothing")
    out.append("   in the watchface branches on it, because WORDS[] already")
    out.append("   names the resources. tools/sync.sh reads it to know which")
    out.append("   images should be packaged. */")
    out.append("#define GEOMETRY_TYPEFACE_%s 1" % ("FONT" if font else "HANDWRITING"))
    out.append("")
    out.append("/* Family boxes: ascent + descent, and the shared baseline offset. */")
    for fam in ("TIME", "SOLO", "MINS", "DATE", "ORD", "HEDGE"):
        a, d = box[fam]
        out.append("#define %s_BOX_H %d" % (fam, a + d))
        out.append("#define %s_BOX_BASE %d" % (fam, a))
    out.append("")
    out.append("/* Ink ascent of \"twenty-\", the top row of the tallest phrase. The")
    out.append("   difference from TIME_BOX_BASE is the only slack at the top of the")
    out.append("   screen, so config.h's budget assertion needs it. */")
    # The WORSE of the two typefaces, because the budget has to hold for
    # whichever one is showing - and a taller ascender is the tighter case.
    split_asc = next(b for _n, f, t, _c, b, _bd in rendered
                     if f == "TIME" and t == "twenty-")
    if "w_twentydash" in hand:
        split_asc = max(split_asc, hand["w_twentydash"]["asc"])
    out.append("#define SPLIT_HEAD_ASC %d" % split_asc)
    out += ["",
            "typedef struct {",
            "  uint32_t res;   /* resource id            */",
            "  uint8_t w, h;   /* canvas size in pixels  */",
            "  uint8_t base;   /* canvas top -> baseline */",
            "} WordGeom;", "", "typedef enum {"]
    for name, w, h, base, text in rows:
        out.append("  %s,%s/* %s */" % (name, " " * max(1, 18 - len(name)), text))
    out += ["  W_COUNT", "} WordId;", ""]
    out += ["/* One row per word, in %s. Height and baseline are the" % (
                "the rendered font" if font else "handwriting"),
            "   family box's either way, so the layout is identical whichever",
            "   typeface is built - only widths differ. */",
            "static const WordGeom WORDS[W_COUNT] = {"]
    for name, w, h, base, text in rows:
        if font:
            out.append("  {RESOURCE_ID_%s, %d, %d, %d},"
                       % (name.upper(), w, h, base))
        else:
            out.append("  {RESOURCE_ID_H_%s, %d, %d, %d},"
                       % (name.upper()[2:], hand[name]["w"], h, base))
    out += ["};", ""]
    GEOM.write_text("\n".join(out))

    # Words can leave the list as well as join it - "o' clock" and friends
    # moved from TIME to SOLO under new names - and a file this script no
    # longer writes would otherwise sit in the folder forever, get committed,
    # and eventually be wired up again by someone reading the directory
    # rather than the word list.
    wanted = {("%s.png" % name.lower()) for name, _f, _t in words()}
    orphans = 0
    for folder in (IMGDIR, EXPORT):
        for stale in sorted(folder.glob("w_*.png")):
            # The B/W variants (w_one~bw.png) are bw_pass()'s to manage.
            if "~" in stale.name:
                continue
            if stale.name not in wanted:
                stale.unlink()
                orphans += 1

    pkg = json.loads(PACKAGE.read_text())
    pkg["pebble"]["resources"]["media"] = split_media_by_screen(media)
    PACKAGE.write_text(json.dumps(pkg, indent=2) + "\n")

    write_test_header(rendered, box, hand, font)

    widest = max(rows, key=lambda r: r[1])
    print("\nwrote %d images, %.1f kB -> resources/images/" % (len(rows), total / 1024))
    print("wrote src/c/geometry.h and package.json")

    # Report the handwriting per family, and how much of each is still the
    # font. A bare total hides the case that actually bit: every TIME word
    # drawn, every DATE word missing, and a single number that looked
    # plausible either way.
    counts = {}
    for name, fam, _text in words():
        got, want = counts.get(fam, (0, 0))
        counts[fam] = (got + (1 if name in hand else 0), want + 1)
    if hand:
        print("handwriting embedded:  " + "  ".join(
            "%s %d/%d" % (f, counts[f][0], counts[f][1])
            for f in ("TIME", "SOLO", "MINS", "DATE", "ORD", "HEDGE")))
        short = [f for f in counts if counts[f][0] and
                 counts[f][0] < counts[f][1]]
        if short:
            print("  part-drawn, so those families mix the two: %s"
                  % ", ".join(sorted(short)))
    elif font:
        print("typeface:  the rendered FONT (--font) - the handwriting is not "
              "packaged.\n           Run without --font to build the "
              "handwriting again.")
    else:
        print("handwriting embedded:  none")
    print("wrote %d templates -> handwriting-templates/  (draw over these for v2)"
          % len(rows))
    if orphans:
        print("removed %d file(s) for words that are no longer in the list"
              % orphans)
    print("widest  %-12r %3dpx" % (widest[4], widest[1]))
    print("family boxes  " + "  ".join(
        "%s %dpx/base %d" % (f, box[f][0] + box[f][1], box[f][0])
        for f in ("TIME", "SOLO", "MINS", "DATE", "ORD")))
    bw_pass(font, rebox="--rebox" in sys.argv[1:])

    print("\nnext:  pebble build && pebble install --emulator emery")




# ====================================================================== #
# THE BLACK-AND-WHITE WATCHES: Pebble 2 Duo (flint) and Pebble 2 (diorite)
# ====================================================================== #
#
# 144x168 at ONE BIT per pixel. Everything above this line is Emery's, and
# is left exactly as it was: the B/W pass reads its own config
# (src/c/config_bw.h), renders at its own sizes, and writes its own outputs,
# so an Emery build is byte-for-byte what it was before this existed.
#
# Outputs:
#   resources/images/w_<word>~bw.png  the font, at the B/W sizes
#   resources/images/h_<word>~bw.png  the handwriting - written by
#                                     extract_handwriting.py, not here
#   src/c/geometry_bw.h               boxes and WORDS[] for 144x168
#   tools/test/generated_bw.h         harness scaffolding, as generated.h
#
# The "~bw" in the filename is a Pebble SDK resource tag. package.json
# declares each word ONCE, as images/h_one.png; when building for a B/W
# platform the SDK picks images/h_one~bw.png instead if it exists. So the
# media list and every RESOURCE_ID are shared with Emery, and the C needs no
# per-platform resource names.
#
# WHY THE IMAGES ARE DIFFERENT, NOT JUST SMALLER
# ----------------------------------------------
# On a B/W platform the SDK maps every palette colour to black, white or
# clear when it converts the image - the same kind of collapse that blanked
# Emery's screen once (CONTEXT.md section 6). The 16-level encoding above
# cannot survive that. So a B/W word carries exactly three colours:
#
#     index 0  clear
#     index 1  white  the bolder outline (coverage BW_RING..BW_CORE-1)
#     index 2  black  the word itself    (coverage BW_CORE and over)
#
# and the C recolours them at load, deciding by COLOUR not by index, because
# the SDK reorders them (it was seen to, on the emulator). Tested on the
# emulator and on a real Pebble 2 Duo in flint-spike/palette-test/.
#
# The outline is the word's own faint edge coverage rather than a dilation:
# a one-pixel dilation filled the counters of "e" and "n" at this size.

# Coverage, 0-255, after an area-averaging reduction. Shared with
# extract_handwriting.py so the font and the ink are cut alike.
BW_CORE = 80
BW_RING = 32

# Every name config_bw.h must override. A forgotten one would not fail to
# build: it would silently use Emery's value on a screen 72% the size.
BW_KEYS = ["SCREEN_W", "SCREEN_H",
           "FONT_SIZE_TIME", "FONT_SIZE_SOLO", "FONT_SIZE_MINS",
           "FONT_SIZE_HEDGE", "FONT_SIZE_DATE", "FONT_SIZE_ORD",
           "OFFSET_HEDGE", "OFFSET_HEDGE_SOLO", "OFFSET_BLOCK",
           "OFFSET_BLOCK_FIVE", "OFFSET_SPLIT_HEAD", "OFFSET_MINUTE",
           "OFFSET_MINUTE_ALONE", "OFFSET_MINUTE_SPLIT", "OFFSET_MINUTES",
           "OFFSET_MINUTES_OWN", "OFFSET_RELATION", "OFFSET_PAST",
           "OFFSET_HOUR", "OFFSET_SOLO", "OFFSET_DATE",
           "MARGIN", "INDENT", "ROW_GAP", "MIN_TRAIL", "REL_TOP",
           "DATE_SPACE", "DATE_TOP_LIMIT", "ORD_RISE", "DATE_BASELINE",
           "WRITE_SPEED"]

BW_TAG = "~bw"


# Which watches each half of the media list is for. See
# split_media_by_screen().
EMERY_PLATFORMS = ["emery"]
BW_PLATFORMS = ["flint", "diorite"]


def split_media_by_screen(media):
    """Declare every word image twice: once per kind of screen.

    The first B/W build failed with "H_FOUR: can't use more than two bits on
    a black-and-white platform". A media entry's memoryFormat applies to
    every platform it is built for, and Emery's words are 4BitPalette (16
    levels) while a B/W platform accepts at most 2 bits. One entry cannot be
    both.

    So each word gets two entries with the SAME name: Emery's, exactly as it
    always was plus "targetPlatforms": ["emery"], and a B/W one restricted to
    flint and diorite with "memoryFormat": "2BitPalette". Same file name too:
    the SDK resolves images/h_four.png to h_four~bw.png on a B/W platform by
    its tag. Sharing a name across platforms is safe because the SDK drops
    every entry not for the platform being built BEFORE it looks at names
    (process_sdk_resources.py: is_in_target_platform, then append) - so each
    platform sees each name once, and the C keeps one RESOURCE_ID per word.

    The B/W entries go on the END. Emery's build skips them, so its list -
    and therefore every resource id and byte it packs - is what it was.

    Without config_bw.h there are no B/W images, and the list is returned
    untouched.
    """
    if not CONFIG_BW.exists():
        return media
    emery, bw = [], []
    for m in media:
        if m.get("menuIcon"):
            continue
        e = dict(m)
        e["targetPlatforms"] = list(EMERY_PLATFORMS)
        emery.append(e)
        b = dict(m)
        b["memoryFormat"] = "2BitPalette"
        b["targetPlatforms"] = list(BW_PLATFORMS)
        bw.append(b)
    # The launcher icon stays one shared entry, in the place it always had.
    icon = [m for m in media if m.get("menuIcon")]
    return emery + icon + bw


def check_bw_overrides():
    """Every BW_KEYS name must be #undef'd and #defined in config_bw.h."""
    text = CONFIG_BW.read_text()
    missing = []
    for key in BW_KEYS:
        has_undef = re.search(r"^\s*#undef\s+%s\s*$" % key, text, re.M)
        has_def = re.search(r"^\s*#define\s+%s\s+-?\d+" % key, text, re.M)
        if not (has_undef and has_def):
            missing.append(key)
    if missing:
        sys.exit("src/c/config_bw.h does not override: %s\n\nEach needs an "
                 "#undef and a #define. Without one the B/W build silently\n"
                 "takes Emery's value from config.h." % ", ".join(missing))
    return int(re.search(r"^\s*#define\s+DATE_TOP_LIMIT\s+(-?\d+)",
                         text, re.M).group(1))


def render_coverage(text, size):
    """-> (coverage cropped tight, baseline offset from its top)

    The B/W counterpart of render_word(): the same supersampled drawing,
    reduced by AREA AVERAGING so each pixel's value is honestly how much of
    it the letter covers, and NOT contrast stretched - the thresholds in
    to_palette_bw() are the B/W pipeline's only decision about where an
    edge is. Cropped to whatever will actually be drawn (BW_RING and over).
    """
    big_font = ImageFont.truetype(str(TTF), size * SS)
    small = ImageFont.truetype(str(TTF), size)
    big = Image.new("L", ((PAD * 2 + 320) * SS, (PAD * 2 + 140) * SS), 0)
    draw_word(ImageDraw.Draw(big), (PAD * SS, (PAD + 70) * SS), text, big_font,
              SS, small)
    cov = big.resize((PAD * 2 + 320, PAD * 2 + 140), Image.BOX)
    box = cov.point(lambda v: 255 if v >= BW_RING else 0).getbbox()
    if box is None:
        sys.exit("nothing rendered for %r at %dpx" % (text, size))
    return cov.crop(box), (PAD + 70) - box[1]


def to_palette_bw(cov):
    """Coverage -> the three-colour B/W word image. See the block comment
    above for the layout and why it is decoded by colour on the watch."""
    out = Image.new("P", cov.size, 0)
    out.putdata([2 if v >= BW_CORE else (1 if v >= BW_RING else 0)
                 for v in cov.getdata()])
    out.putpalette([0, 0, 0, 255, 255, 255, 0, 0, 0] + [0, 0, 0] * 253)
    return out


def bw_handwriting():
    """-> {word name: metrics} from index_bw.json, or None if there is none.

    None is not an error: it is the state of a fresh tree, before the B/W
    cut has ever run, and bw_pass() bootstraps out of it. An index that
    exists but is stale IS an error, for the same reason as handwriting().
    """
    if not INKINDEX_BW.exists():
        return None
    drawn = ROOT / "handwriting-templates" / "drawn"
    if drawn.is_dir():
        newest = max((f.stat().st_mtime for f in drawn.glob("*.pdf")),
                     default=0)
        if newest > INKINDEX_BW.stat().st_mtime:
            sys.exit("handwriting-templates/ink/index_bw.json is older than "
                     "the drawn pages.\nRun this first, or the new words will "
                     "be left out silently:\n"
                     "    python3 tools/extract_handwriting.py")
    out = {}
    for r in json.loads(INKINDEX_BW.read_text()):
        if r.get("anchor") != "baseline":
            sys.exit("index_bw.json was not cut baseline-anchored - re-run "
                     "tools/extract_handwriting.py")
        out[r["word"].upper()] = r
    known = {name for name, _f, _t in words()}
    for name in sorted(set(out) - known):
        sys.exit("index_bw.json has %s, which is not a word this build knows."
                 % name)
    return out


def bw_pass(font, rebox):
    """Generate everything the B/W watches need. See the block comment."""
    if not CONFIG_BW.exists():
        print("\nno src/c/config_bw.h - skipping the black-and-white watches")
        return
    print("\n" + "=" * 70)
    print("black and white: Pebble 2 Duo (flint), Pebble 2 (diorite)")
    print("=" * 70)
    date_top_limit = check_bw_overrides()
    sizes = read_sizes(CONFIG_BW)
    layout = read_layout(CONFIG_BW)

    rendered = []
    for name, fam, text in words():
        crop, baseline = render_coverage(text, sizes[fam])
        rendered.append((name, fam, text, crop, baseline, None))
    box = family_boxes(rendered)
    check_fit(rendered, box, layout)

    # The same rule config.h states for Emery, checked here rather than left
    # to a _Static_assert, because here is where the number becomes known.
    want_limit = layout["DATE_BASELINE"] - box["DATE"][0] - 2
    if date_top_limit != want_limit:
        sys.exit("config_bw.h: DATE_TOP_LIMIT is %d but DATE_BASELINE - "
                 "DATE_BOX_BASE - 2 = %d.\nSet DATE_TOP_LIMIT to %d."
                 % (date_top_limit, want_limit, want_limit))

    # The font, always written: the boxes are measured from it, and a --font
    # build packages it.
    rows, total = [], 0
    for name, fam, text, crop, baseline, _bold in rendered:
        img = pad_to_box(crop, baseline, box[fam])
        path = IMGDIR / ("%s%s.png" % (name.lower(), BW_TAG))
        to_palette_bw(img).save(path, transparency=0)
        total += path.stat().st_size
        rows.append((name, img.width, img.height, box[fam][0], text))

    wanted = {"%s%s.png" % (name.lower(), BW_TAG) for name, _f, _t in words()}
    for stale in sorted(IMGDIR.glob("w_*%s.png" % BW_TAG)):
        if stale.name not in wanted:
            stale.unlink()

    for name, w, h, _base, _text in rows:
        got = png_size(IMGDIR / ("%s%s.png" % (name.lower(), BW_TAG)))
        if got != (w, h):
            sys.exit("B/W font image %s is %dx%d, declared %dx%d - a bug in "
                     "tune.py" % (name, got[0], got[1], w, h))

    # The handwriting. Three states:
    #   font      - not read at all, exactly as for Emery
    #   None      - never cut. Bootstrap: write the geometry anyway, so
    #               extract_handwriting.py has boxes to cut to, but make it
    #               refuse to compile until the loop has been closed.
    #   a dict    - the normal case; must cover every word and match the box.
    hand = {} if font else bw_handwriting()
    unfinished = None
    if hand is None:
        hand = {}
        unfinished = ("first run: no B/W handwriting has been cut yet")
    elif not font:
        stale = []
        for name in sorted(hand):
            fam = hand[name]["family"]
            want = (hand[name]["w"], box[fam][0] + box[fam][1])
            path = IMGDIR / ("h_%s%s.png" % (name.lower()[2:], BW_TAG))
            got = png_size(path) if path.exists() else None
            if got != want:
                stale.append("  %-16s geometry wants %dx%d, the image is %s"
                             % (name, want[0], want[1],
                                "missing" if got is None else "%dx%d" % got))
        missing = [nm for nm, _f, _t in words() if nm not in hand]
        if stale and not rebox:
            sys.exit("%d B/W handwritten word(s) were cut against a different "
                     "box than this run\nmeasures:\n%s\n\nBreak the circle "
                     "exactly as for Emery:\n"
                     "    python3 tools/tune.py --rebox\n"
                     "    python3 tools/extract_handwriting.py\n"
                     "    python3 tools/tune.py"
                     % (len(stale), "\n".join(stale)))
        if stale:
            unfinished = "--rebox: %d word(s) need re-cutting" % len(stale)
        elif missing:
            sys.exit("%d word(s) have B/W handwriting missing: %s\n"
                     "Run python3 tools/extract_handwriting.py"
                     % (len(missing), ", ".join(missing[:8])))

    out = ["/* GENERATED by tools/tune.py - do not edit. */",
           "/* The black-and-white watches: Pebble 2 Duo (flint) and Pebble 2",
           "   (diorite), 144x168. Same layout as geometry.h, smaller numbers;",
           "   see bw_pass() in tools/tune.py. */",
           "", "#pragma once", "#include <stdint.h>", ""]
    if unfinished:
        # Written so extract_handwriting.py has the boxes to cut to. Refuses
        # to compile, because WORDS[] below points at images that do not
        # exist yet, or are the wrong size.
        out += ["#error \"geometry_bw.h is unfinished (%s). Run:"
                " python3 tools/extract_handwriting.py && python3 tools/tune.py\""
                % unfinished, ""]
    out += ["#define GEOMETRY_HAS_WEEKDAYS 1",
            "#define GEOMETRY_ONE_TABLE 1",
            "#define GEOMETRY_BW 1",
            "#define GEOMETRY_TYPEFACE_%s 1" % ("FONT" if font else "HANDWRITING"),
            "", "/* Family boxes: ascent + descent, and the shared baseline offset. */"]
    for fam in ("TIME", "SOLO", "MINS", "DATE", "ORD", "HEDGE"):
        a, d = box[fam]
        out.append("#define %s_BOX_H %d" % (fam, a + d))
        out.append("#define %s_BOX_BASE %d" % (fam, a))
    split_asc = next(b for _n, f, t, _c, b, _bd in rendered
                     if f == "TIME" and t == "twenty-")
    if "W_TWENTYDASH" in hand:
        split_asc = max(split_asc, hand["W_TWENTYDASH"]["asc"])
    out += ["", "#define SPLIT_HEAD_ASC %d" % split_asc, "",
            "typedef struct {",
            "  uint32_t res;   /* resource id            */",
            "  uint8_t w, h;   /* canvas size in pixels  */",
            "  uint8_t base;   /* canvas top -> baseline */",
            "} WordGeom;", "", "typedef enum {"]
    for name, w, h, base, text in rows:
        out.append("  %s,%s/* %s */" % (name, " " * max(1, 18 - len(name)), text))
    out += ["  W_COUNT", "} WordId;", "",
            "/* Resource ids are shared with Emery: the SDK resolves each one",
            "   to the \"~bw\" variant of the image when building for B/W. */",
            "static const WordGeom WORDS[W_COUNT] = {"]
    for name, w, h, base, text in rows:
        if font:
            out.append("  {RESOURCE_ID_%s, %d, %d, %d},"
                       % (name.upper(), w, h, base))
        else:
            hw = hand[name]["w"] if name in hand else w
            out.append("  {RESOURCE_ID_H_%s, %d, %d, %d},"
                       % (name.upper()[2:], hw, h, base))
    out += ["};", ""]
    GEOM_BW.write_text("\n".join(out))

    if not unfinished:
        write_test_header(rendered, box, hand, font, path=TESTGEN_BW,
                          sizes=sizes,
                          render=lambda t, sz: render_coverage(t, sz))

    print("\nwrote %d B/W font images, %.1f kB -> resources/images/*%s.png"
          % (len(rows), total / 1024, BW_TAG))
    print("wrote src/c/geometry_bw.h%s"
          % ("" if unfinished else " and tools/test/generated_bw.h"))
    print("family boxes  " + "  ".join(
        "%s %dpx/base %d" % (f, box[f][0] + box[f][1], box[f][0])
        for f in ("TIME", "SOLO", "MINS", "DATE", "ORD")))
    widest = max(rows, key=lambda r: r[1])
    print("widest font word  %-12r %3dpx of %d" % (widest[4], widest[1],
                                                  layout.get("SCREEN_W", 144)))
    if unfinished:
        print("\n*** B/W NOT FINISHED (%s) ***\n"
              "geometry_bw.h has the boxes but #errors until these run:\n"
              "    python3 tools/extract_handwriting.py\n"
              "    python3 tools/tune.py" % unfinished)


if __name__ == "__main__":
    main()
