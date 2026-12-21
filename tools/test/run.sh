#!/usr/bin/env bash
#
# Build and run the layout tests. No Pebble SDK needed - just gcc.
#
#     tools/test/run.sh
#
# Requires tools/test/generated.h, which tools/tune.py writes. If it is
# missing or stale, run tune.py first.
#
# The sanitisers are not optional decoration: the ":20 shows one instead of
# twenty" bug was an out-of-bounds read of kOnes[19], which is undefined
# behaviour rather than a crash. Without -fsanitize=address the sweep would
# have passed while the watch drew the wrong word.

set -euo pipefail

cd "$(dirname "$0")"

if [ ! -f generated.h ]; then
  echo "tools/test/generated.h is missing - run: python3 tools/tune.py" >&2
  exit 1
fi

if [ ../../src/c/geometry.h -nt generated.h ]; then
  echo "warning: geometry.h is newer than generated.h; re-run tools/tune.py" >&2
fi

# The handwriting has its own staleness to catch, and it is the quiet kind:
# words that were extracted after the last tune.py run are simply absent from
# geometry.h, and the watchface draws them in the font without complaint.
INK=../../handwriting-templates/ink/index.json
if [ -f "$INK" ] && [ "$INK" -nt ../../src/c/geometry.h ]; then
  echo "warning: handwriting was extracted after geometry.h was written." >&2
  echo "         Those words will silently draw in the font."             >&2
  echo "         Re-run: python3 tools/tune.py"                           >&2
fi

# A size mismatch between geometry.h and the images is a hard failure, not a
# warning: the watchface draws a bitmap into whatever rect WORDS[] declares,
# and a rect that is not the image's size repeats it. That reads as a smeared
# letter rather than as an error, so nothing downstream will ever complain.
if ! python3 ../check_resources.py; then
  exit 1
fi

OUT=$(mktemp -d)
trap 'rm -rf "$OUT"' EXIT

gcc -std=c11 -I. \
    -Wall -Wextra -Werror \
    -Wno-unused-function -Wno-unused-parameter \
    -fsanitize=address,undefined \
    -fno-omit-frame-pointer \
    -g -O1 \
    -o "$OUT/harness" harness.c stub.c

ASAN_OPTIONS=detect_leaks=1 UBSAN_OPTIONS=halt_on_error=1 "$OUT/harness"

# The black-and-white watches - Pebble 2 Duo (flint) and Pebble 2 (diorite).
# The SAME handwritten.c, built the way the SDK builds it for them: PBL_BW
# set, so config.h pulls in config_bw.h and the geometry is geometry_bw.h.
# Every check above runs again on 144x168, plus the B/W palette and the
# BwScheme key in place of their colour versions.
if [ -f generated_bw.h ]; then
  echo ""
  echo "== black and white: Pebble 2 Duo (flint), Pebble 2 (diorite) =="
  gcc -std=c11 -I. -DPBL_BW \
      -Wall -Wextra -Werror \
      -Wno-unused-function -Wno-unused-parameter \
      -fsanitize=address,undefined \
      -fno-omit-frame-pointer \
      -g -O1 \
      -o "$OUT/harness_bw" harness.c stub.c
  ASAN_OPTIONS=detect_leaks=1 UBSAN_OPTIONS=halt_on_error=1 "$OUT/harness_bw"

  # One settings page serves every watch, so which controls it greys out
  # must not depend on the screen. If this ever fails, a layout rule differs
  # between the two in a way the page cannot express.
  if ! cmp -s reachability.json reachability_bw.json; then
    echo "FAIL: the settings page's reachability differs between Emery and" >&2
    echo "      black and white - see reachability_bw.json" >&2
    exit 1
  fi
  rm -f reachability_bw.json
  echo "  reachability         identical on both screens"
fi

# The settings page is JavaScript running in the phone's browser, so it needs
# a different runner. Node is NOT a build dependency of this project and must
# not become one - if it is absent, say so and carry on rather than failing.
if command -v node >/dev/null 2>&1; then
  node clay-slider.test.js
else
  echo "  clay slider          skipped (no node)"
fi
