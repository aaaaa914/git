#ifdef _MSC_VER
#define _CRT_SECURE_NO_WARNINGS
#endif
#include "diagnostic.h"
#include <stdio.h>
#include <stdlib.h>
#include <errno.h>

enum { WIDTH = 800, HEIGHT = 480, STRIDE = WIDTH * 4 };
static uint8_t pixels[HEIGHT * STRIDE];

static void put32(uint8_t *p, uint32_t value)
{
    int i;
    for (i = 0; i < 4; ++i) p[i] = (uint8_t)(value >> (8 * i));
}

static int save_bmp(const char *name)
{
    uint8_t header[54] = {'B','M'};
    int ok;
    FILE *fp = fopen(name, "wb");
    if (!fp) return -1;
    put32(header + 2, (uint32_t)(sizeof header + sizeof pixels));
    put32(header + 10, (uint32_t)sizeof header);
    put32(header + 14, 40);
    put32(header + 18, WIDTH);
    put32(header + 22, (uint32_t)(-HEIGHT)); /* top-down DIB */
    header[26] = 1;
    header[28] = 32;
    ok = fwrite(header, 1, sizeof header, fp) == sizeof header &&
         fwrite(pixels, 1, sizeof pixels, fp) == sizeof pixels;
    if (fclose(fp) != 0) return -1;
    return ok ? 0 : -1;
}

static int coordinate(const char *arg, int limit)
{
    long value;
    char *end;
    errno = 0;
    value = strtol(arg, &end, 10);
    if (errno || end == arg || *end || value < 0 || value >= limit) return -1;
    return (int)value;
}

int main(int argc, char **argv)
{
    GecTouch t;
    GecSurface s;
    GecDiagnostic d;
    GecAxis ax = {0, WIDTH - 1, 0}, ay = {0, HEIGHT - 1, 0};
    int i;
    if (argc < 2 || argc % 2 != 0) {
        fprintf(stderr, "Usage: gec_preview output.bmp [x y ...]\n");
        return 2;
    }
    if (gec_surface_init(&s, pixels, sizeof pixels, STRIDE, WIDTH, HEIGHT, GEC_XRGB8888) ||
        gec_diagnostic_init(&d, WIDTH, HEIGHT) || gec_touch_init(&t, WIDTH, HEIGHT, ax, ay, 0))
        return 1;
    for (i = 2; i < argc; i += 2) {
        int x = coordinate(argv[i], WIDTH), y = coordinate(argv[i + 1], HEIGHT);
        GecPoint p;
        if (x < 0 || y < 0) {
            fprintf(stderr, "Expected x=0..799, y=0..479.\n");
            return 2;
        }
        gec_touch_feed(&t, GEC_CONTACT, 1, &p);
        gec_touch_feed(&t, GEC_X, x, &p);
        gec_touch_feed(&t, GEC_Y, y, &p);
        if (gec_touch_feed(&t, GEC_REPORT, 0, &p) != GEC_PRESS) return 1;
        gec_diagnostic_press(&d, p);
        gec_touch_feed(&t, GEC_CONTACT, 0, &p);
        gec_touch_feed(&t, GEC_REPORT, 0, &p);
    }
    gec_diagnostic_draw(&d, &s);
    if (save_bmp(argv[1])) {
        fprintf(stderr, "Cannot write %s\n", argv[1]);
        return 1;
    }
    printf("Touch targets: %d/%d\n", d.count, GEC_TARGETS);
    return 0;
}
