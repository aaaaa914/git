#include "diagnostic.h"

#define INK 0x122437u
#define TEAL 0x006b69u
#define GREEN 0x00845au
#define PAPER 0xf1f5f8u
#define WHITE 0xffffffu

int gec_diagnostic_init(GecDiagnostic *d, int w, int h)
{
    int i;
    if (!d || w < 320 || h < 200 || w > 16384 || h > 16384) return -1;
    for (i = 0; i < 4; ++i) {
        d->targets[i].x = (i % 2 ? 7 : 1) * w / 8;
        d->targets[i].y = (i < 2 ? 1 : 3) * h / 4;
    }
    d->targets[4].x = w / 2;
    d->targets[4].y = h / 2;
    d->last.x = d->last.y = -1;
    d->radius = (w < h ? w : h) / 14;
    d->count = 0;
    d->visited = 0;
    return 0;
}

void gec_diagnostic_press(GecDiagnostic *d, GecPoint p)
{
    int i;
    d->last = p;
    for (i = 0; i < GEC_TARGETS; ++i) {
        int dx = p.x - d->targets[i].x, dy = p.y - d->targets[i].y;
        if ((d->visited & (1u << i)) || dx < -d->radius || dx > d->radius ||
            dy < -d->radius || dy > d->radius) continue;
        if (dx * dx + dy * dy <= d->radius * d->radius) {
            d->visited |= 1u << i;
            ++d->count;
            return;
        }
    }
}

/* Minimal 5x7 letter set shared by the host and the board. */
static const char letters[] = "PANELTSOK/012345";
static const uint8_t glyphs[][7] = {
    {30,17,17,30,16,16,16}, {14,17,17,31,17,17,17}, {17,25,25,21,19,19,17},
    {31,16,16,30,16,16,31}, {16,16,16,16,16,16,31}, {31,4,4,4,4,4,4},
    {15,16,16,14,1,1,30}, {14,17,17,17,17,17,14}, {17,18,20,24,20,18,17},
    {1,1,2,4,8,16,16}, {14,17,19,21,25,17,14}, {4,12,4,4,4,4,14},
    {14,17,1,2,4,8,31}, {30,1,1,14,1,1,30}, {2,6,10,18,31,2,2}, {31,16,16,30,1,1,30}
};

static void label(const GecSurface *s, int x, int y, int scale, const char *text, uint32_t color)
{
    for (; *text; ++text, x += 6 * scale) {
        int k = 0, row, col;
        while (letters[k] && letters[k] != *text) ++k;
        if (!letters[k]) continue;
        for (row = 0; row < 7; ++row)
            for (col = 0; col < 5; ++col)
                if (glyphs[k][row] & (16 >> col))
                    gec_fill(s, x + col * scale, y + row * scale, scale, scale, color);
    }
}

static void disc(const GecSurface *s, GecPoint p, int r, uint32_t color)
{
    int x = r, y;
    for (y = 0; y <= r; ++y) {
        while (x * x + y * y > r * r) --x;
        gec_fill(s, p.x - x, p.y - y, x * 2 + 1, 1, color);
        if (y) gec_fill(s, p.x - x, p.y + y, x * 2 + 1, 1, color);
    }
}

void gec_diagnostic_draw(const GecDiagnostic *d, const GecSurface *s)
{
    const uint32_t bars[] = {0xffffff,0xffff00,0x00ffff,0x00ff00,0xff00ff,0xff0000,0x0000ff,0};
    int w = s->width, h = s->height, r = d->radius, i;
    int scale = r / 8, band = h / 8, top = (band - scale * 7) / 2;
    char progress[] = "0/5";
    int complete = d->count == GEC_TARGETS;
    progress[0] = (char)('0' + d->count);

    gec_fill(s, 0, 0, w, h, PAPER);
    for (i = w / 2 % r; i < w; i += r)
        gec_fill(s, i, 0, 1, h, 0xdfe7ed);
    for (i = h / 2 % r; i < h; i += r)
        gec_fill(s, 0, i, w, 1, 0xdfe7ed);

    gec_fill(s, 0, 0, w, band, complete ? TEAL : INK);
    label(s, 5 * scale, top, scale, complete ? "TAPS OK" : "PANEL TEST", WHITE);
    label(s, w - 22 * scale, top, scale, progress, WHITE);
    for (i = 0; i < GEC_TARGETS; ++i) {
        int hit = (d->visited & (1u << i)) != 0;
        GecPoint p = d->targets[i];
        char number[] = "1";
        number[0] = (char)('1' + i);
        gec_fill(s, w - (53 - 6 * i) * scale, top + 2 * scale, 5 * scale, 3 * scale,
                 hit ? 0x44efbd : 0x496172);
        disc(s, p, r, hit ? GREEN : TEAL);
        if (!hit) disc(s, p, r - scale, WHITE);
        label(s, p.x - 5 * scale / 2, p.y - 7 * scale / 2, scale, number, hit ? WHITE : TEAL);
    }
    for (i = 0; i < 8; ++i)
        gec_fill(s, i * w / 8, h - band, (i + 1) * w / 8 - i * w / 8, band, bars[i]);

    if (d->last.x >= 0) {
        int x = d->last.x, y = d->last.y;
        gec_fill(s, x - 3 * scale, y, 6 * scale + 1, 1, 0xff6600);
        gec_fill(s, x, y - 3 * scale, 1, 6 * scale + 1, 0xff6600);
    }
}
