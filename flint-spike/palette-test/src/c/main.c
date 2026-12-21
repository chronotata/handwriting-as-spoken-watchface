/*
 * Flint palette test - throwaway, see flint-spike/README.md.
 *
 * Questions this answers, on a 1-bit platform:
 *   1. Does a 3-entry palette (clear / white ring / black core) survive the
 *      SDK's resource conversion?  -> the log lines "palette[i]"
 *   2. Can those entries be recoloured at runtime, the way tint() does on
 *      Emery?  -> the four rows on screen
 *
 * Rows, top to bottom:
 *   white on black, ring OFF      white on black, ring ON (bolder)
 *   black on white, ring OFF      black on white, ring ON (bolder)
 * If rows 2 and 4 look bolder than 1 and 3, the stroke-weight setting can
 * live on in black and white.
 */
#include <pebble.h>

#define ROWS 4

static Window *s_window;
static Layer *s_layer;
static GBitmap *s_bmp[ROWS];

static void recolour(GBitmap *bmp, GColor paper, GColor ink, bool ring_on) {
  GColor *pal = gbitmap_get_palette(bmp);
  if (!pal) {
    APP_LOG(APP_LOG_LEVEL_ERROR, "no palette at all");
    return;
  }
  for (int i = 0; i < 4; i++) {
    GColor c = pal[i];
    if (c.a == 0) {
      pal[i] = GColorClear;
    } else if (c.r == 3 && c.g == 3 && c.b == 3) {
      /* White in the source = the bolder outline. */
      pal[i] = ring_on ? ink : GColorClear;
    } else {
      /* Black in the source = the word itself. */
      pal[i] = ink;
    }
  }
  (void)paper;
}

static void update_proc(Layer *layer, GContext *ctx) {
  GRect b = layer_get_bounds(layer);
  int row_h = b.size.h / ROWS;
  for (int r = 0; r < ROWS; r++) {
    bool dark = r < 2;
    GRect band = GRect(0, r * row_h, b.size.w, row_h);
    graphics_context_set_fill_color(ctx, dark ? GColorBlack : GColorWhite);
    graphics_fill_rect(ctx, band, 0, GCornerNone);
    if (!s_bmp[r]) {
      continue;
    }
    GRect img = gbitmap_get_bounds(s_bmp[r]);
    graphics_context_set_compositing_mode(ctx, GCompOpSet);
    graphics_draw_bitmap_in_rect(
        ctx, s_bmp[r],
        GRect(8, r * row_h + (row_h - img.size.h) / 2,
              img.size.w, img.size.h));
  }
}

static void window_load(Window *window) {
  Layer *root = window_get_root_layer(window);
  for (int r = 0; r < ROWS; r++) {
    s_bmp[r] = gbitmap_create_with_resource(RESOURCE_ID_WORD);
    if (!s_bmp[r]) {
      APP_LOG(APP_LOG_LEVEL_ERROR, "bitmap %d failed to load", r);
      continue;
    }
    if (r == 0) {
      GBitmapFormat f = gbitmap_get_format(s_bmp[r]);
      APP_LOG(APP_LOG_LEVEL_INFO, "format %d (1Bit=0 8Bit=1 1BitPal=2 "
              "2BitPal=3 4BitPal=4)", (int)f);
      GColor *pal = gbitmap_get_palette(s_bmp[r]);
      for (int i = 0; pal && i < 4; i++) {
        APP_LOG(APP_LOG_LEVEL_INFO, "palette[%d] = argb 0x%02x", i,
                pal[i].argb);
      }
    }
    bool dark = r < 2;
    recolour(s_bmp[r], dark ? GColorBlack : GColorWhite,
             dark ? GColorWhite : GColorBlack, r % 2 == 1);
  }
  APP_LOG(APP_LOG_LEVEL_INFO, "heap free %d bytes", (int)heap_bytes_free());
  s_layer = layer_create(layer_get_bounds(root));
  layer_set_update_proc(s_layer, update_proc);
  layer_add_child(root, s_layer);
}

static void window_unload(Window *window) {
  layer_destroy(s_layer);
  for (int r = 0; r < ROWS; r++) {
    if (s_bmp[r]) {
      gbitmap_destroy(s_bmp[r]);
    }
  }
}

int main(void) {
  s_window = window_create();
  window_set_window_handlers(s_window, (WindowHandlers){
      .load = window_load, .unload = window_unload});
  window_stack_push(s_window, true);
  app_event_loop();
  window_destroy(s_window);
}
