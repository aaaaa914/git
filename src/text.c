#include "gec/text.h"
#include <limits.h>
#include <stddef.h>

/* Project-drawn 5x7 strokes in 8x16 cells. Vertical doubling leaves a
 * one-row margin on both sides. Keep the bytes in a single flat array. */
#define ROW(r) ((r) << 2), ((r) << 2)
#define CELL(a,b,c,d,e,f,g) 0, ROW(a), ROW(b), ROW(c), ROW(d), ROW(e), ROW(f), ROW(g), 0
static const uint8_t ascii8x16_glyphs[] = {
    CELL( 0, 0, 0, 0, 0, 0, 0), /*   */
    CELL( 4, 4, 4, 4, 4, 0, 4), /* ! */
    CELL(10,10,10, 0, 0, 0, 0), /* " */
    CELL(10,10,31,10,31,10,10), /* # */
    CELL( 4,15,20,14, 5,30, 4), /* $ */
    CELL(25,25, 2, 4, 8,19,19), /* % */
    CELL(12,18,20, 8,21,18,13), /* & */
    CELL( 4, 4, 8, 0, 0, 0, 0), /* ' */
    CELL( 2, 4, 8, 8, 8, 4, 2), /* ( */
    CELL( 8, 4, 2, 2, 2, 4, 8), /* ) */
    CELL( 0,21,14,31,14,21, 0), /* * */
    CELL( 0, 4, 4,31, 4, 4, 0), /* + */
    CELL( 0, 0, 0, 0, 6, 4, 8), /* , */
    CELL( 0, 0, 0,31, 0, 0, 0), /* - */
    CELL( 0, 0, 0, 0, 0, 6, 6), /* . */
    CELL( 1, 1, 2, 4, 8,16,16), /* / */
    CELL(14,17,19,21,25,17,14), /* 0 */
    CELL( 4,12, 4, 4, 4, 4,14), /* 1 */
    CELL(14,17, 1, 2, 4, 8,31), /* 2 */
    CELL(30, 1, 1,14, 1, 1,30), /* 3 */
    CELL( 2, 6,10,18,31, 2, 2), /* 4 */
    CELL(31,16,16,30, 1, 1,30), /* 5 */
    CELL( 6, 8,16,30,17,17,14), /* 6 */
    CELL(31, 1, 2, 4, 8, 8, 8), /* 7 */
    CELL(14,17,17,14,17,17,14), /* 8 */
    CELL(14,17,17,15, 1, 2,12), /* 9 */
    CELL( 0, 6, 6, 0, 6, 6, 0), /* : */
    CELL( 0, 6, 6, 0, 6, 4, 8), /* ; */
    CELL( 2, 4, 8,16, 8, 4, 2), /* < */
    CELL( 0, 0,31, 0,31, 0, 0), /* = */
    CELL( 8, 4, 2, 1, 2, 4, 8), /* > */
    CELL(14,17, 1, 2, 4, 0, 4), /* ? */
    CELL(14,17,23,21,23,16,14), /* @ */
    CELL(14,17,17,31,17,17,17), /* A */
    CELL(30,17,17,30,17,17,30), /* B */
    CELL(15,16,16,16,16,16,15), /* C */
    CELL(30,17,17,17,17,17,30), /* D */
    CELL(31,16,16,30,16,16,31), /* E */
    CELL(31,16,16,30,16,16,16), /* F */
    CELL(15,16,16,23,17,17,14), /* G */
    CELL(17,17,17,31,17,17,17), /* H */
    CELL(14, 4, 4, 4, 4, 4,14), /* I */
    CELL( 7, 2, 2, 2, 2,18,12), /* J */
    CELL(17,18,20,24,20,18,17), /* K */
    CELL(16,16,16,16,16,16,31), /* L */
    CELL(17,27,21,21,17,17,17), /* M */
    CELL(17,25,21,19,17,17,17), /* N */
    CELL(14,17,17,17,17,17,14), /* O */
    CELL(30,17,17,30,16,16,16), /* P */
    CELL(14,17,17,17,21,18,13), /* Q */
    CELL(30,17,17,30,20,18,17), /* R */
    CELL(15,16,16,14, 1, 1,30), /* S */
    CELL(31, 4, 4, 4, 4, 4, 4), /* T */
    CELL(17,17,17,17,17,17,14), /* U */
    CELL(17,17,17,17,17,10, 4), /* V */
    CELL(17,17,17,21,21,21,10), /* W */
    CELL(17,17,10, 4,10,17,17), /* X */
    CELL(17,17,10, 4, 4, 4, 4), /* Y */
    CELL(31, 1, 2, 4, 8,16,31), /* Z */
    CELL(14, 8, 8, 8, 8, 8,14), /* [ */
    CELL(16,16, 8, 4, 2, 1, 1), /* \ */
    CELL(14, 2, 2, 2, 2, 2,14), /* ] */
    CELL( 4,10,17, 0, 0, 0, 0), /* ^ */
    CELL( 0, 0, 0, 0, 0, 0,31), /* _ */
    CELL( 8, 4, 2, 0, 0, 0, 0), /* ` */
    CELL( 0, 0,14, 1,15,17,15), /* a */
    CELL(16,16,30,17,17,17,30), /* b */
    CELL( 0, 0,15,16,16,16,15), /* c */
    CELL( 1, 1,15,17,17,17,15), /* d */
    CELL( 0, 0,14,17,31,16,14), /* e */
    CELL( 6, 9, 8,28, 8, 8, 8), /* f */
    CELL( 0,15,17,17,15, 1,14), /* g */
    CELL(16,16,30,17,17,17,17), /* h */
    CELL( 4, 0,12, 4, 4, 4,14), /* i */
    CELL( 2, 0, 6, 2, 2,18,12), /* j */
    CELL(16,16,18,20,24,20,18), /* k */
    CELL(12, 4, 4, 4, 4, 4,14), /* l */
    CELL( 0, 0,26,21,21,21,21), /* m */
    CELL( 0, 0,30,17,17,17,17), /* n */
    CELL( 0, 0,14,17,17,17,14), /* o */
    CELL( 0,30,17,17,30,16,16), /* p */
    CELL( 0,15,17,17,15, 1, 1), /* q */
    CELL( 0, 0,22,25,16,16,16), /* r */
    CELL( 0, 0,15,16,14, 1,30), /* s */
    CELL( 8, 8,30, 8, 8, 9, 6), /* t */
    CELL( 0, 0,17,17,17,17,15), /* u */
    CELL( 0, 0,17,17,17,10, 4), /* v */
    CELL( 0, 0,17,17,21,21,10), /* w */
    CELL( 0, 0,17,10, 4,10,17), /* x */
    CELL( 0,17,17,17,15, 1,14), /* y */
    CELL( 0, 0,31, 2, 4, 8,31), /* z */
    CELL( 2, 4, 4, 8, 4, 4, 2), /* { */
    CELL( 4, 4, 4, 4, 4, 4, 4), /* | */
    CELL( 8, 4, 4, 2, 4, 4, 8), /* } */
    CELL( 0, 0, 8,21, 2, 0, 0), /* ~ */
};
#undef CELL
#undef ROW

const GecFont gec_font_ascii8x16 = {
    ascii8x16_glyphs, 0x20, (int)(sizeof ascii8x16_glyphs / 16), 8, 16, 8
};

static int font_valid(const GecFont *font)
{
    size_t stride;
    if (!font || !font->glyphs || font->first < 0 || font->count <= 0 ||
        font->count - 1 > INT_MAX - font->first || font->width <= 0 ||
        font->height <= 0 || font->advance <= 0)
        return 0;
    stride = ((size_t)font->width + 7u) / 8u;
    return (size_t)font->count <= SIZE_MAX / stride / (size_t)font->height;
}

static int glyph_draw(const GecSurface *surface, const GecFont *font, int64_t x, int y,
                      uint32_t rgb, int code)
{
    const uint8_t *bitmap;
    size_t row_bytes;
    int row, rows, first, limit;

    if (code < font->first || code - font->first >= font->count)
        return 0;
    if (!surface)
        return 1;
    if (x >= surface->width || y >= surface->height ||
        x + font->width <= 0 || (int64_t)y + font->height <= 0)
        return 1;

    row_bytes = ((size_t)font->width + 7u) / 8u;
    bitmap = font->glyphs + (size_t)(code - font->first) * (size_t)font->height * row_bytes;
    rows = font->height;
    if ((int64_t)y + rows > surface->height) rows = surface->height - y;
    first = x < 0 ? (int)-x : 0;
    limit = x + font->width > surface->width ? (int)(surface->width - x) : font->width;
    for (row = y < 0 ? -y : 0; row < rows; ++row) {
        int64_t py = (int64_t)y + row;
        const uint8_t *bits = bitmap + (size_t)row * row_bytes;
        int col = first;
        while (col < limit) {
            int start;
            while (col < limit && !(bits[col / 8] & (0x80u >> (col % 8)))) ++col;
            start = col;
            while (col < limit && (bits[col / 8] & (0x80u >> (col % 8)))) ++col;
            if (col > start)
                gec_fill(surface, (int)(x + start), (int)py, col - start, 1, rgb);
        }
    }
    return 1;
}

int gec_text_draw_glyph(const GecSurface *surface, const GecFont *font,
                        int x, int y, uint32_t rgb, int code)
{
    if (!font_valid(font))
        return 0;
    return glyph_draw(surface, font, x, y, rgb, code);
}

int gec_text_draw(const GecSurface *surface, const GecFont *font, int x, int y,
                  uint32_t rgb, const char *text)
{
    int64_t pen = x;
    int64_t advance = 0;
    if (!font_valid(font) || !text)
        return 0;
    for (; *text; ++text) {
        glyph_draw(surface, font, pen, y, rgb, (unsigned char)*text);
        if (advance > (int64_t)INT_MAX - font->advance)
            return INT_MAX;
        pen += font->advance;
        advance += font->advance;
    }
    return (int)advance;
}

int gec_text_width(const GecFont *font, const char *text)
{
    size_t count = 0;
    if (!font_valid(font) || !text)
        return 0;
    while (text[count]) {
        if (count == (size_t)INT_MAX / (size_t)font->advance)
            return INT_MAX;
        ++count;
    }
    return (int)(count * (size_t)font->advance);
}
