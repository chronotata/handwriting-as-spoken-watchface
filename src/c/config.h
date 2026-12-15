/*
 * config.h - every tunable number in one place.
 *
 * IMPORTANT: after changing any FONT_SIZE_* value, run
 *
 *     python3 tools/tune.py
 *
 * That regenerates the font entries in package.json and rebuilds inktable.h to
 * match. The SDK takes a font's rasterised size from the trailing number in its
 * resource name, so if the two drift apart the build silently keeps the old
 * size and nothing will look right.
 */

#pragma once

/* ---------------------------------------------------------------- */
/* Screen (Emery / Pebble Time 2)                                    */
/* ---------------------------------------------------------------- */

#define SCREEN_W 200
#define SCREEN_H 228

/* ---------------------------------------------------------------- */
/* Font sizes - BUILD TIME ONLY. Re-run tools/tune.py after editing. */
/* Maximum recommended size is 48.                                   */
/* ---------------------------------------------------------------- */

#define FONT_SIZE_TIME 44  /* minute number, past/to, hour word */
#define FONT_SIZE_SOLO 50  /* on the hour: the lone midnight/midday, */
                           /* and every "<n> o' clock" and the witching */
                           /* hour, which have the screen to themselves */
#define FONT_SIZE_MINS 27  /* the small "minute(s)" annotation  */
#define FONT_SIZE_HEDGE 27 /* "just gone" / "nearly" - same size as the */
                           /* annotation, but its own family: these have */
                           /* descenders and would double the MINS box   */
#define FONT_SIZE_DATE 24  /* day number and year               */
#define FONT_SIZE_ORD  15  /* the superscript st/nd/rd/th       */

/* ---------------------------------------------------------------- */
/* Vertical offsets - the TUNED BASELINE, baked into the layout.      */
/*                                                                   */
/* These are not the sliders' starting values. They are part of the   */
/* design, like REL_TOP: a slider at 0 means "as tuned here", and     */
/* what the slider carries is a DEVIATION added on top.               */
/*                                                                   */
/* So the tuning lives in this file ONLY. src/pkjs/config.js declares */
/* every slider default as 0 and that is now simply true, rather than */
/* a second copy of these numbers that had to be kept in step by hand.*/
/*                                                                   */
/* SIGN: standard screen coordinates. NEGATIVE moves a row UP,        */
/* POSITIVE moves it DOWN. Offset +1 on the hour row puts every hour  */
/* word one pixel lower.                                             */
/*                                                                   */
/* Offsets are applied at draw time only. They never feed back into   */
/* the gap or anchor calculations, so nudging one row cannot move     */
/* another - but a large offset can push a row into its neighbour,    */
/* because nothing re-flows to compensate.                            */
/* ---------------------------------------------------------------- */

/*
 * The rows above "past"/"to" are nudged independently on purpose.
 *
 * They started as one offset. Pulling "twenty-" clear of the top of the
 * screen dragged the number below it down too, while the inline "minute(s)",
 * pinned to that number's baseline, stayed put - it read as the annotation
 * floating when it was the number that had moved. Every split since has been
 * for the same reason: two things that want different placement should not
 * share a lever.
 */
/*
 * The hedge has TWO offsets, because the two places it appears are not the
 * same problem. Stacked, it occupies the row the minute number would
 * otherwise have - a full row slot filled by small text - so how close it
 * sits to the phrase is worth its own lever. Centred, it hangs off the
 * middle of the screen with the o'clock wording and is a different balance
 * entirely.
 */
#define OFFSET_HEDGE -9      /* stacked: above the minute number  */
#define OFFSET_HEDGE_SOLO 0  /* centred: above the o'clock wording */

/*
 * Moves the whole spoken phrase as one - minute number, "past"/"to" and the
 * hour word together, plus the split head and the "minute(s)" annotation.
 * Everything that hangs off REL_TOP.
 *
 * It does NOT move the hedge, the date, or the centred layouts. Those are
 * anchored elsewhere, and the point of this lever is to shift the phrase
 * relative to them.
 *
 * Applies ONLY in the spoken reading mode. The other two layouts are
 * already balanced and must not shift: this lever exists to rebalance the
 * phrase against the hedge row, which only the spoken mode has.
 *
 * -8 and OFFSET_HEDGE's -4 are a MATCHED PAIR, and the hedge is boxed in on
 * both sides. Above it is the top of the screen: its canvas does not move
 * with this lever, so "nearly" clips at -5 and needs -4 or higher whatever
 * the block does. Below it is the minute number, which DOES move with this
 * lever, so pulling the phrase up closes the gap - at -9 the descender of
 * "just gone" passes INK_OVERLAP_MAX_PCT into the number's ascender.
 *
 * Between them there is no room to spare: at block -9 there is no hedge
 * value at all that clears both, which is how this pair was arrived at.
 * Move either and re-run tools/test/run.sh; the sweep reports both walls.
 */
#define OFFSET_BLOCK -8

/*
 * The same lever for the PLAIN rounded mode, which draws the identical
 * phrase with no hedge above it.
 *
 * Separate from OFFSET_BLOCK because the two modes want the block in two
 * different places: lower in the spoken mode to leave the hedge its room,
 * higher here where nothing sits above it. Sharing one lever would mean
 * every adjustment to one mode dragged the other with it.
 *
 * The phrase itself is the same in both - same words, same rows, same
 * indents, same spacing. Only where the whole thing sits differs, and the
 * harness asserts exactly that: modes 1 and 2 must differ by ONE uniform
 * translation of the block and nothing else.
 */
#define OFFSET_BLOCK_FIVE -12

#define OFFSET_SPLIT_HEAD 8  /* "twenty-", the first half of a split word  */

 /*
  * The minute NUMBER has three levers, because it sits in three situations
  * that want different things and share nothing but the word itself.
  *
  *   OFFSET_MINUTE         "three" with "minutes" stacked underneath it.
  *                         The annotation fills the space down to "past".
  *                         Also carries the o'clock top word and the
  *                         witching hour's "the", both of which are centred
  *                         rather than hung off REL_TOP - separate those out
  *                         if they ever need their own placement.
  *
  *   OFFSET_MINUTE_ALONE   "quarter", "half", or a number with no
  *                         annotation at all. Nothing sits between it and
  *                         "past"/"to", so it reads as floating high with an
  *                         empty gap beneath.
  *
  *   OFFSET_MINUTE_SPLIT   the lower half of a split word - the "one" of
  *                         "twenty-one" - whether or not "minutes" rides
  *                         beside it. Its right position does not depend on
  *                         that, so both cases share one lever.
  *
  * The last two started as copies of OFFSET_MINUTE so that separating them
  * moved nothing on screen; they are independent from here on.
  */
#define OFFSET_MINUTE -12  /* number WITH "minute(s)" stacked below   */
#define OFFSET_MINUTE_ALONE -1  /* number with nothing below it            */
/*
 * 3, not the 4 it was tuned to by eye: at 4, once OFFSET_PAST lifted "past"
 * to -5, the "f" of "four" and "five" reached 9px into "past" against an 8px
 * limit at :24/:25 - the suite's only failures. Up 1px they sit exactly on
 * the limit, and nothing else crosses it (tools/preview_offset.py compared
 * every minute in every mode before the change was made).
 */
#define OFFSET_MINUTE_SPLIT 3  /* the lower half of a split word          */

 /*
  * "minute(s)" gets TWO offsets because it appears in two quite different
  * places. Beside a split number (:21-:29) it has to hold that number's line,
  * so OFFSET_MINUTES normally matches OFFSET_MINUTE_SPLIT - note SPLIT, since
  * that is the row it actually sits beside. On its own line (:01-:20) nothing
  * constrains it and its distance from "past"/"to" is pure taste, so
  * OFFSET_MINUTES_OWN is free.
  */
#define OFFSET_MINUTES 3  /* "minute(s)" beside a split number       */
                          /* = OFFSET_MINUTE_SPLIT, moved with it       */
#define OFFSET_MINUTES_OWN -11  /* "minute(s)" on a line of its own        */

#define OFFSET_RELATION -1  /* "past" / "to", both together      */

/*
 * "past" ALONE, on top of OFFSET_RELATION. "to" is the unadjusted case.
 *
 * The two words share a rung of the staircase and the same baseline, but
 * they are not the same shape: "past" is an ascender and a descender with
 * nothing in between, "to" a tall t over a round o. On the same baseline
 * "past" reads as hanging lower than "to" does. That is a property of the
 * lettering rather than of the layout, so no amount of moving the row fixes
 * it - the row is where both words want to be, and only one of them needs
 * nudging.
 *
 * Negative is higher up the screen. At 0 the two are placed identically,
 * which is exactly how they behaved before this existed.
 *
 * Judged against "to", which is the one that looked right.
 */
#define OFFSET_PAST -5
#define OFFSET_HOUR -9  /* the hour word                     */
#define OFFSET_SOLO      0  /* solo midnight / midday            */
#define OFFSET_DATE      0  /* the date line                     */

#define OFFSET_MIN -15
#define OFFSET_MAX  15

/* ---------------------------------------------------------------- */
/* Layout                                                            */
/* ---------------------------------------------------------------- */

#define MARGIN 10       /* left and right screen margin              */
#define INDENT 9        /* staircase step per row                    */

#define ROW_GAP -1      /* gap between stacked CANVASES.                      */
                        /*                                                    */
                        /* Canvas heights are uniform per size family, so the  */
                        /* row pitch is constant (TIME_BOX_H + ROW_GAP) and    */
                        /* baselines land on the same lines all day. That is   */
                        /* what stops a word's neighbours moving when it is    */
                        /* replaced by a different word.                       */
                        /*                                                    */
                        /* NEGATIVE on purpose: the canvases overlap, so a    */
                        /* descender may reach past the line below's ascender. */
                        /* Script faces read better interwoven than stacked    */
                        /* clear of each other, and the space it buys is what  */
                        /* let the fonts grow. It is no longer a floor on the  */
                        /* visible ink gap - INK_OVERLAP_MAX_PCT is.           */
                        /*                                                    */
                        /* Raising this pushes the worst-case phrase into the  */
                        /* date; tools/tune.py checks and refuses to generate. */
#define MIN_TRAIL 6     /* horizontal gap before an inline "minutes" */

/*
 * How far a descender may reach past the ascender of the line below, as a
 * percentage of that ascender. ROW_GAP is negative, so rows DO interweave;
 * this is what keeps that deliberate rather than accidental.
 *
 * The companion rule, checked alongside it, is that no ink may reach into
 * the neighbouring line's x-height - a descender dropping level with the
 * lowercase bodies below it reads as a collision however the arithmetic is
 * phrased.
 */
#define INK_OVERLAP_MAX_PCT 25

/*
 * Fixed canvas top for the relation row ("past" / "to").
 *
 * Pinning this is what stops the relation and hour rows drifting as the minute
 * ticks - they hold position for a whole half hour and are never redrawn. Only
 * the rows above float, upward into the space reserved for the tallest case
 * ("twenty-" / "eight" / "past" / "midnight" at :28).
 */
#define REL_TOP 100

#define DATE_SPACE 7        /* gap before the month, and before the year   */
#define DATE_TOP_LIMIT 194  /* time rows must stay above this (the date's  */
                            /* ascenders reach up to here). Keep this      */
                            /* 2px above DATE_BASELINE - DATE_BOX_BASE.    */

/*
 * Which entry of kDateFormats (handwritten.c) a fresh install starts on, and
 * what an out-of-range value from the phone falls back to.
 *
 *   0  "10th Aug. 2026"
 *   1  "Mon. 10th Aug."
 *
 * Leave this at 0. Existing watches persist their own choice and never read
 * it; changing it only moves people who have never opened the settings page.
 */
#define DEFAULT_DATE_FORMAT 0

#define ORD_RISE 6           /* how far the ordinal's baseline sits above */
                             /* the day/year baseline                     */
#define DATE_BASELINE 215   /* fixed for every date, so months without    */
                            /* descenders do not sit lower than those with */

/* ---------------------------------------------------------------- */
/* Stroke weight for dark ink on a light background                  */
/* ---------------------------------------------------------------- */

/*
 * Levels 1..BOLD_RING_TOP of every word image hold a slightly bolder outline
 * of that word - see the BOLD_BLEND note in tools/tune.py. Rendering it as
 * paper gives the normal weight, rendering it as ink gives the bold one.
 *
 * Photographs of the real watch put black-on-white strokes 19.7% thinner
 * than white-on-black ones, because light strokes bloom on this panel and
 * dark ones do not. The outline is worth about +15.8%, which was chosen to
 * match the NOMINAL width baked into the bitmaps rather than to match
 * white-on-black - that scheme is itself running ~6% fat.
 *
 * DEFAULT_STROKE_WEIGHT is the LEVEL the outline is rendered at when the ink
 * is darker than the paper, so it lands on the same paper-to-ink ramp as
 * everything else. For black on white the four levels per channel collapse
 * sixteen weights into four visibly different ones:
 *
 *      0-2     off - the outline stays invisible, as it does on dark paper
 *      3-7     a third of the way to ink        ("Light" on the phone)
 *      8-12    two thirds of the way            ("Medium", the default)
 *      13-15   solid ink, hardest edge          ("Solid")
 *
 * The phone offers exactly those four, at 0 / 5 / 10 / 14. It used to be a
 * fifteen-step slider, twelve steps of which changed nothing on screen.
 *
 * Note that the weight changes how solidly the outline is INKED, not how far
 * it extends: the outer edge of the outline sets the apparent stroke width
 * either way. Making the strokes genuinely thicker means raising BOLD_BLEND
 * in tools/tune.py and regenerating.
 */
#define BOLD_RING_TOP 2
#define DEFAULT_STROKE_WEIGHT 10
#define STROKE_WEIGHT_MAX 15

/*
 * The black-and-white watches have no levels to blend: the outline is
 * either inked or not. Any weight from here up is "Bold" there, and below
 * it "Regular". The phone offers Regular / Bold as 0 / 10, so the shared
 * default of 10 means black on white is Bold out of the box, and white on
 * black - which never inks the outline, on any screen - stays Regular.
 * Chosen by eye on a real Pebble 2 Duo (flint-spike/README.md).
 */
#define BW_BOLD_FROM 3

/* ---------------------------------------------------------------- */
/* Animation                                                         */
/* ---------------------------------------------------------------- */

/*
 * Reveal speed, pixels per second. ZERO MEANS NO REVEAL: the face is drawn
 * complete in one frame. That is a SWEEP BUILD, not a shipping one.
 *
 * It exists because of how the emulator has to be driven. emu-set-time does
 * not redraw the face - the firmware only rebuilds it on a minute tick - so
 * tools/date_sweep.sh sets the clock a few seconds early and lets the
 * emulator's own rollover land on the wanted minute. But any `pebble`
 * command resets the emulated clock back to the host's real time, so
 * exactly ONE command may run between setting the clock and taking the
 * shot: the screenshot itself.
 *
 * One screenshot means no way to wait for the reveal to finish, and no way
 * to check afterwards whether it had. Drawing the face complete in a single
 * frame removes the question rather than answering it.
 *
 * Safe to sweep with, because it changes only how the final frame is
 * REACHED, not what it contains - the settled pixels are identical either
 * way, and the settled pixels are the whole point of the sweep. Not safe to
 * ship with: the reveal is the watchface.
 */
#define WRITE_SPEED 260   /* 0 = draw complete, for sweeps only */
#define WRITE_FRAME_MS 33 /* redraw interval                    */

/*
 * The reveal mask covers each row's whole vertical band, bounded by the ink of
 * the rows above and below, rather than a rectangle fitted to the glyphs. That
 * makes it independent of font metrics, which is deliberate: fitting the mask
 * to the text repeatedly let a few pixels of tall letters and descenders show
 * through, because neither Pebble's reported text box nor the generated ink
 * table describes a script face's true extents exactly.
 *
 * There is nothing to tune here as a result. If fragments ever appear again,
 * the cause is the LAYOUT, not the mask - most likely OPTICAL_GAP being small
 * enough that two rows' ink nearly touches.
 */

/* ---------------------------------------------------------------- */
/* Wording                                                           */
/* ---------------------------------------------------------------- */

#define MIDDAY_WORD "midday"
#define WITCHING_HOUR 3   /* easter egg fires at this hour, on the hour */

/*
 * Which entry of kMinutesModes (handwritten.c) a fresh install starts on,
 * and what an out-of-range value from the phone falls back to.
 *
 *   0  "twenty-nine minutes to ten", "five past five"   (only when the
 *      minute is not a multiple of five - how v1 always behaved)
 *   1  "twenty-nine to ten", "five past five"           (never)
 *   2  "twenty-nine minutes to ten", "five minutes past five", but still
 *      "quarter past" and "half past"                   (after numbers)
 *
 * Leave this at 0: it is the behaviour every existing watch already has,
 * and watches that have chosen otherwise persist their own value.
 */
#define DEFAULT_MINUTES_MODE 0

/*
 * How the minute is read off the face - see kRoundingModes in handwritten.c.
 *
 *   0  exact          "six minutes past one"
 *   1  nearest five   "five past one"
 *   2  nearest five,  "just gone five past one", "nearly ten past one"
 *      spoken
 *
 * Mode 1 is how most people read an analogue dial, and it is why the
 * "minute(s)" annotation stops appearing: every minute is a multiple of
 * five, so the AUTO setting never fires. That is intentional, not a bug.
 *
 * Mode 2 adds the hedge that says which way the rounding went. It is the
 * only mode that sets "twenty-five" on one line - it needs the row.
 */
#define DEFAULT_ROUNDING 0

/*
 * There is no typeface setting any more. The watchface shipped both the
 * rendered font and the handwriting, with a switch, so that the two could
 * be compared on the wrist while the handwriting was being drawn a family
 * at a time. All 83 words are drawn now, and carrying the font cost about
 * about 131 kB of a 256 kB resource budget.
 *
 * tools/tune.py still renders it - the family boxes are measured from its
 * ink, and the pages drawn on ARE its images - it is simply not packaged.
 */

/* ---------------------------------------------------------------- */
/* The black-and-white watches                                       */
/* ---------------------------------------------------------------- */

/*
 * Pebble 2 Duo (flint) and Pebble 2 (diorite): 144 x 168, one bit per pixel.
 * config_bw.h #undefs and redefines every number above that has to differ
 * on that screen. It is included LAST, and only there, so this file's own
 * lines - and every tool that reads them - stay exactly Emery's.
 */
#if defined(PBL_BW)
#include "config_bw.h"
#endif
