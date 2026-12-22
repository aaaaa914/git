#ifndef GEC_TEXT_H
#define GEC_TEXT_H

#include "gec/surface.h"
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* Bitmap font made of fixed-width glyph cells.
 * Glyphs are stored row-major, most significant bit first: bit 7 of the first
 * byte of a row is its leftmost pixel, and row_bytes = (width + 7) / 8 bytes
 * describe one row. Bits beyond width in a row's last byte are ignored.
 * The glyph for code c starts at glyphs + (c - first) * height * row_bytes.
 * The caller owns the array and supplies at least count * height * row_bytes
 * bytes. The descriptor cannot validate the actual backing allocation. */
typedef struct {
    const uint8_t *glyphs;
    int first, count;
    int width, height;
    int advance;
} GecFont;

/* Printable ASCII 0x20..0x7e in 8x16 cells, advance 8 pixels. */
extern const GecFont gec_font_ascii8x16;

/* Draw the glyph for code with its cell at (x, y), clipped to the surface.
 * Color is 0x00RRGGBB. Returns 1 when the code is covered by the font, 0 otherwise. */
int gec_text_draw_glyph(const GecSurface *surface, const GecFont *font,
                        int x, int y, uint32_t rgb, int code);

/* Draw the bytes of text left to right. Bytes outside the font range advance
 * the pen without drawing. Returns the pen advance saturated to INT_MAX. */
int gec_text_draw(const GecSurface *surface, const GecFont *font, int x, int y,
                  uint32_t rgb, const char *text);

/* Pen advance in pixels that gec_text_draw returns for text. */
int gec_text_width(const GecFont *font, const char *text);

#ifdef __cplusplus
}
#endif
#endif
