# flint-spike — throwaway Phase 0 experiments for Pebble 2 Duo support

Nothing here is part of the watchface build. See CONTEXT.md §8 for the plan.

- `spike.py` — cuts every word from the tablet ink at 72% (144/200) and
  writes black-and-white mock-ups of whole faces to `out/` (gitignored).
- `make_test_image.py` — writes the one test image used by `palette-test/`.
- `palette-test/` — a tiny watchface for flint/diorite that checks:
  1. whether a 3-entry palette (clear / white ring / black core) survives the
     SDK's conversion for a black-and-white platform (logged at start-up);
  2. whether those entries can be recoloured at runtime (four rows on
     screen: rows 2 and 4 should look bolder than 1 and 3);
  3. what the settings page shows on flint with `@rebble/clay`.

Findings so far:

- `pebble-clay` 1.0.4 (the package the watchface uses, last published 2016)
  does not know flint: its black-and-white colour picker and its `BW`
  capability cover aplite and diorite only. `@rebble/clay` 1.1.0 (Rebble
  Foundation, 2026) adds flint and gabbro to both. Plan: switch to it.

Results from palette-test (emulator, 15 Dec 2026):

- The SDK keeps the image as 2BitPalette and keeps all three colours, but
  REORDERS them (clear, black, white, clear) - so decoding by colour rather
  than by index, as tint() already does on Emery, is required here too.
- Runtime recolouring works in both polarities.
- `@rebble/clay` 1.1.0 on flint: black/white-only colour picker, and items
  with `capabilities: ['BW']` show while `['COLOR']` ones are hidden.
- Heap free at start-up: 60,692 bytes (test app with four small bitmaps).
- A ring grown 1px in every direction is far too heavy - it fills the
  counters. Replaced with the faint-edge band (coverage 32-79 over a core
  at 80+), which bolds by roughly half a pixel. Needs a real-watch photo.

Real Pebble 2 Duo, photo `palette-test-duo-photo.jpg` (15 Dec 2026):

- Both polarities read cleanly. No blooming of light strokes the way the
  Time 2's colour panel does (CONTEXT.md §2), so the 19.7% correction does
  not carry over as-is.
- If anything the bias runs the other way: black-on-white at regular weight
  (row 3) reads about as solid as white-on-black at bold (row 2).
- The edge-band bold is a visible but tasteful step on both - counters stay
  open. Worth keeping as a two-step Regular/Bold setting on B/W.
- Defaults, decided by the maintainer on the wrist: white on black
  REGULAR (row 1), black on white BOLD (row 4). That is the same rule
  tint() already applies on Emery - the ring is inked only when the ink is
  darker than the paper - so the existing logic carries straight over.
  (My read of the photo had suggested the reverse; the wrist overrides the
  photo.)
