/*
 * config_bw.h - the black-and-white watches: Pebble 2 Duo (flint) and
 * Pebble 2 (diorite). 144 x 168, one bit per pixel.
 *
 * Every number here REPLACES the one of the same name in config.h. config.h
 * holds Emery's values and the reasoning behind each; read it there. This
 * file only carries the values that have to differ on a smaller screen.
 *
 * HOW IT IS WIRED
 * ---------------
 * config.h includes this file at its very end, on B/W platforms only, and
 * each entry here #undefs the Emery value before defining its own. Doing it
 * that way round leaves config.h's own lines exactly as they were - Emery
 * reads the same file it always has, and every tool that reads config.h
 * with a regex still gets Emery's numbers from it.
 *
 * tools/tune.py reads this file for the B/W pass, and refuses to run if any
 * name in BW_KEYS (tune.py) is missing here: a forgotten override would not
 * fail to build, it would silently use Emery's value on a screen 72% the
 * size.
 *
 * WHERE THE NUMBERS CAME FROM
 * ---------------------------
 * A uniform 0.72 (144/200) of Emery's tuned design, rounded. The screen is
 * 0.737 of Emery's height, so a little vertical room is left over. These
 * are a STARTING POINT, to be tuned on the Duo the same way Emery's were:
 * the phone's sliders, then baked in here.
 *
 * IMPORTANT: after changing any FONT_SIZE_* here, run python3 tools/tune.py,
 * exactly as for config.h.
 */

#pragma once

/* ---------------------------------------------------------------- */
/* Screen                                                            */
/* ---------------------------------------------------------------- */

#undef SCREEN_W
#define SCREEN_W 144
#undef SCREEN_H
#define SCREEN_H 168

/* ---------------------------------------------------------------- */
/* Font sizes - BUILD TIME ONLY. Re-run tools/tune.py after editing. */
/* ---------------------------------------------------------------- */

#undef FONT_SIZE_TIME
#define FONT_SIZE_TIME 32   /* 44 x 0.72 */
#undef FONT_SIZE_SOLO
#define FONT_SIZE_SOLO 36   /* 50 x 0.72 */
#undef FONT_SIZE_MINS
#define FONT_SIZE_MINS 19   /* 27 x 0.72 */
#undef FONT_SIZE_HEDGE
#define FONT_SIZE_HEDGE 19  /* 27 x 0.72 */
#undef FONT_SIZE_DATE
#define FONT_SIZE_DATE 17   /* 24 x 0.72 */
/*
 * 15 x 0.72 is 11. At this size, in one bit per pixel, the cursive ordinals
 * do not read - and neither do they at 13 or at Emery's full 15 (tried:
 * flint-spike/out/ordinal-sizes.png). A 10-12px box with no grey edges is
 * simply too few pixels for "th" in a script hand.
 *
 * LEFT AS-IS, deliberately (maintainer's decision, Dec 2026): the ordinal
 * is decoration, and the day number beside it already says the date. Do
 * not "fix" this by raising the size - that was tried and does not help.
 * The options if it is ever revisited: drop the ordinal on B/W, redraw the
 * four in a simpler upright hand, or set them on the baseline at DATE size.
 */
#undef FONT_SIZE_ORD
#define FONT_SIZE_ORD 11

/* ---------------------------------------------------------------- */
/* Vertical offsets - the tuned baseline, x0.72 of Emery's            */
/* ---------------------------------------------------------------- */

#undef OFFSET_HEDGE
#define OFFSET_HEDGE -6
#undef OFFSET_HEDGE_SOLO
#define OFFSET_HEDGE_SOLO 0
#undef OFFSET_BLOCK
#define OFFSET_BLOCK -6
#undef OFFSET_BLOCK_FIVE
#define OFFSET_BLOCK_FIVE -9
#undef OFFSET_SPLIT_HEAD
#define OFFSET_SPLIT_HEAD 6
#undef OFFSET_MINUTE
#define OFFSET_MINUTE -9
#undef OFFSET_MINUTE_ALONE
#define OFFSET_MINUTE_ALONE -1
#undef OFFSET_MINUTE_SPLIT
#define OFFSET_MINUTE_SPLIT 2
#undef OFFSET_MINUTES
#define OFFSET_MINUTES 2     /* = OFFSET_MINUTE_SPLIT, as on Emery */
#undef OFFSET_MINUTES_OWN
#define OFFSET_MINUTES_OWN -8
#undef OFFSET_RELATION
#define OFFSET_RELATION -1
#undef OFFSET_PAST
#define OFFSET_PAST -4
#undef OFFSET_HOUR
#define OFFSET_HOUR -6
#undef OFFSET_SOLO
#define OFFSET_SOLO 0
#undef OFFSET_DATE
#define OFFSET_DATE 0

/* ---------------------------------------------------------------- */
/* Layout                                                            */
/* ---------------------------------------------------------------- */

#undef MARGIN
#define MARGIN 7
#undef INDENT
#define INDENT 6
#undef ROW_GAP
#define ROW_GAP -1
#undef MIN_TRAIL
#define MIN_TRAIL 4
#undef REL_TOP
#define REL_TOP 74
#undef DATE_SPACE
#define DATE_SPACE 5
/* Keep 2px above DATE_BASELINE - DATE_BOX_BASE, as in config.h. */
#undef DATE_TOP_LIMIT
#define DATE_TOP_LIMIT 143
#undef ORD_RISE
#define ORD_RISE 4
#undef DATE_BASELINE
#define DATE_BASELINE 158

/* ---------------------------------------------------------------- */
/* Animation                                                         */
/* ---------------------------------------------------------------- */

/* 260 x 0.72: the same reveal DURATION over words 72% the width. */
#undef WRITE_SPEED
#define WRITE_SPEED 187
