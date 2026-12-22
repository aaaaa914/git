#include "gec/text.h"
#include "check.h"
#include <string.h>
#include <limits.h>

/* 40x20 XRGB8888 viewport with row padding, surrounded by 0xaa guard bytes. */
enum { TW = 40, TH = 20, TSTRIDE = TW * 4 + 8, TMARGIN = 16 };
static uint8_t frame[(TH + 2) * TSTRIDE + TMARGIN * 2];

/* 10x2 cell in 2 bytes per row: row 0 lights columns 0 and 9; row 1 sets only
 * column 10, which lies beyond width and must be ignored. */
static const uint8_t wide_glyphs[] = {
    0x80, 0x40,
    0x00, 0x20
};
static const GecFont wide = { wide_glyphs, 'A', 1, 10, 2, 12 };

static uint32_t rgb32_at(const GecSurface *s, int x, int y)
{
    const uint8_t *p = s->pixels + (size_t)y * s->stride + (size_t)x * 4u;
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static int in_view(size_t index)
{
    size_t row = index / TSTRIDE, col = index % TSTRIDE;
    return row >= 1 && row <= TH && col >= TMARGIN && col < TMARGIN + TW * 4;
}

static void reset_view(GecSurface *s)
{
    memset(frame, 0xaa, sizeof frame);
    CHECK(gec_surface_init(s, frame + TSTRIDE + TMARGIN, sizeof frame - TSTRIDE - TMARGIN,
                           TSTRIDE, TW, TH, GEC_XRGB8888) == 0);
}

/* Guard bytes cover the frame borders, inter-row padding and stride padding. */
static void check_outside(void)
{
    size_t i;
    for (i = 0; i < sizeof frame; ++i)
        if (!in_view(i))
            CHECK(frame[i] == 0xaa);
}

int main(void)
{
    GecSurface s, s16;
    GecFont bad;
    uint8_t px16[16 * 18];
    int i, j;

    reset_view(&s);
    CHECK(gec_text_draw_glyph(&s, &wide, 0, 0, 0x123456, 'A') == 1);
    CHECK(rgb32_at(&s, 0, 0) == 0xff123456u);
    CHECK(rgb32_at(&s, 9, 0) == 0xff123456u);
    for (i = 0; i < TW; ++i) {
        if (i != 0 && i != 9) CHECK(rgb32_at(&s, i, 0) == 0xaaaaaaaau);
        CHECK(rgb32_at(&s, i, 1) == 0xaaaaaaaau);
    }
    check_outside();

    reset_view(&s);
    CHECK(gec_text_draw_glyph(&s, &wide, 0, 0, 0xffffff, 'B') == 0);
    CHECK(rgb32_at(&s, 0, 0) == 0xaaaaaaaau);
    check_outside();

    reset_view(&s);
    CHECK(gec_text_draw_glyph(&s, &wide, -4, 0, 0xffffff, 'A') == 1);
    CHECK(rgb32_at(&s, 5, 0) == 0xffffffffu);
    CHECK(rgb32_at(&s, 0, 0) == 0xaaaaaaaau);
    check_outside();

    reset_view(&s);
    CHECK(gec_text_draw_glyph(&s, &wide, TW - 3, TH - 1, 0xffffff, 'A') == 1);
    CHECK(rgb32_at(&s, TW - 3, TH - 1) == 0xffffffffu);
    for (i = 0; i < TH; ++i)
        CHECK(rgb32_at(&s, TW - 1, i) == 0xaaaaaaaau);
    check_outside();

    CHECK(gec_text_width(&wide, "A?A") == 36);
    CHECK(gec_text_width(&wide, "") == 0);
    CHECK(gec_text_width(&wide, NULL) == 0);
    CHECK(gec_text_width(NULL, "A") == 0);
    bad = wide;
    bad.width = 0;
    CHECK(gec_text_width(&bad, "A") == 0);

    reset_view(&s);
    CHECK(gec_text_draw(&s, &wide, 0, 0, 0x00ff00, "A?A") == 36);
    CHECK(rgb32_at(&s, 0, 0) == 0xff00ff00u);
    CHECK(rgb32_at(&s, 9, 0) == 0xff00ff00u);
    CHECK(rgb32_at(&s, 24, 0) == 0xff00ff00u);
    CHECK(rgb32_at(&s, 33, 0) == 0xff00ff00u);
    for (i = 10; i < 24; ++i)
        CHECK(rgb32_at(&s, i, 0) == 0xaaaaaaaau);
    check_outside();
    CHECK(gec_text_draw(&s, &wide, 0, 0, 0xffffff, "") == 0);
    CHECK(gec_text_draw(NULL, &wide, 0, 0, 0xffffff, "A?A") == 36);
    CHECK(gec_text_draw(&s, NULL, 0, 0, 0xffffff, "A") == 0);

    CHECK(gec_font_ascii8x16.first == 0x20 && gec_font_ascii8x16.count == 95);
    CHECK(gec_font_ascii8x16.width == 8 && gec_font_ascii8x16.height == 16);
    CHECK(gec_font_ascii8x16.advance == 8);
    CHECK(gec_text_width(&gec_font_ascii8x16, "PANEL TEST") == 80);
    CHECK(gec_text_width(&gec_font_ascii8x16, "0/5") == 24);
    CHECK(gec_text_width(&gec_font_ascii8x16, "\x80") == 8);

    reset_view(&s);
    CHECK(gec_text_draw_glyph(&s, &gec_font_ascii8x16, 0, 0, 0xffffff, ' ') == 1);
    for (j = 0; j < 16; ++j)
        for (i = 0; i < 8; ++i)
            CHECK(rgb32_at(&s, i, j) == 0xaaaaaaaau);
    check_outside();

    /* Extreme layout values must not wrap sizes or skip visible characters. */
    bad = wide;
    bad.count = bad.height = bad.width = INT_MAX;
    bad.first = 0;
    CHECK(gec_text_width(&bad, "A") == 0);
    bad = wide;
    bad.advance = INT_MAX;
    reset_view(&s);
    CHECK(gec_text_draw(&s, &bad, -INT_MAX, 0, 0x123456, "AA") == INT_MAX);
    CHECK(gec_text_width(&bad, "AA") == INT_MAX);
    CHECK(rgb32_at(&s, 0, 0) == 0xff123456u);
    CHECK(gec_text_draw_glyph(&s, &wide, INT_MIN, INT_MIN, 0, 'A') == 1);
    CHECK(gec_text_draw_glyph(&s, &wide, INT_MAX, INT_MAX, 0, 'A') == 1);
    check_outside();
    for (i = 33; i <= 126; ++i) {
        int ink = 0;
        reset_view(&s);
        CHECK(gec_text_draw_glyph(&s, &gec_font_ascii8x16, 0, 0, 0, i) == 1);
        for (j = 0; j < 8 * 16; ++j)
            ink += rgb32_at(&s, j % 8, j / 8) == 0xff000000u;
        CHECK(ink > 0);
        check_outside();
    }
    /* Project glyph A has a three-pixel cap in columns 2 through 4. */
    reset_view(&s);
    CHECK(gec_text_draw(&s, &gec_font_ascii8x16, 2, 1, 0xffffff, "A") == 8);
    CHECK(rgb32_at(&s, 2 + 3, 1 + 1) == 0xffffffffu);
    CHECK(rgb32_at(&s, 2 + 4, 1 + 1) == 0xffffffffu);
    CHECK(rgb32_at(&s, 2 + 1, 1 + 1) == 0xaaaaaaaau);
    CHECK(rgb32_at(&s, 2 + 5, 1 + 1) == 0xaaaaaaaau);
    check_outside();

    memset(px16, 0xaa, sizeof px16);
    CHECK(gec_surface_init(&s16, px16, sizeof px16, 18, 8, 16, GEC_RGB565) == 0);
    CHECK(gec_text_draw(&s16, &gec_font_ascii8x16, 0, 0, 0xffffff, "A") == 8);
    CHECK(px16[18 + 3 * 2] == 0xff && px16[18 + 3 * 2 + 1] == 0xff);
    CHECK(px16[18 + 1 * 2] == 0xaa && px16[18 + 1 * 2 + 1] == 0xaa);
    CHECK(px16[0] == 0xaa && px16[17] == 0xaa);
    return 0;
}
