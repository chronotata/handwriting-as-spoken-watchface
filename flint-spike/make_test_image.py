#!/usr/bin/env python3
"""
Writes flint-spike/palette-test/resources/images/word.png.

"twenty-" cut from the tablet ink at flint size, as a 3-colour palette:
    index 0  transparent
    index 1  white  - the bolder outline: the word's faint edge coverage,
                      between RING_THRESHOLD and CORE_THRESHOLD
    index 2  black  - the word itself
"""

import sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import spike                                    # noqa: E402

# The heavier of the two thresholds that looked best in the mock-ups.
CORE_THRESHOLD = 80
# The first version grew the word by a whole pixel in every direction, and
# on the emulator that filled in the letters' holes. Taking the ring from the
# faint edge coverage instead adds weight only where the pen actually went.
RING_THRESHOLD = 32

words = spike.cut_all()
grey = words["w_twenty"]
core = grey.point(lambda v: 255 if v >= CORE_THRESHOLD else 0)
grown = grey.point(lambda v: 255 if v >= RING_THRESHOLD else 0)

out = Image.new("P", core.size, 0)
out.putpalette([0, 0, 0, 255, 255, 255, 0, 0, 0] + [0] * (256 - 3) * 3)
px, c, g = out.load(), core.load(), grown.load()
for y in range(core.height):
    for x in range(core.width):
        if c[x, y]:
            px[x, y] = 2
        elif g[x, y]:
            px[x, y] = 1
dest = HERE / "palette-test" / "resources" / "images" / "word.png"
out.save(dest, transparency=0)
print("wrote %s (%dx%d)" % (dest, out.width, out.height))
