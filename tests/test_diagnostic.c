#include "diagnostic.h"
#include "check.h"
#include <string.h>

/* Odd width and padding catch assumptions about visible width vs. line length. */
enum { W = 321, H = 201, PITCH = 648 };
static uint8_t pixels[H][PITCH];

int main(void)
{
    GecDiagnostic d;
    GecSurface s;
    GecPoint p;
    const uint16_t bars[] = {0xffff,0xffe0,0x07ff,0x07e0,0xf81f,0xf800,0x001f,0};
    int i;
    CHECK(gec_diagnostic_init(&d, 319, 200) != 0);
    CHECK(gec_diagnostic_init(&d, W, H) == 0);
    CHECK(gec_surface_init(&s, pixels, sizeof pixels, PITCH, W, H, GEC_RGB565) == 0);
    memset(pixels, 0xaa, sizeof pixels);
    gec_diagnostic_draw(&d, &s);
    for (i = 0; i < 8; ++i) {
        int x = ((2 * i + 1) * W / 16) * 2;
        CHECK(pixels[H-1][x] == (uint8_t)bars[i]);
        CHECK(pixels[H-1][x+1] == (uint8_t)(bars[i] >> 8));
    }
    p = d.targets[0];
    p.x += d.radius + 1;
    gec_diagnostic_press(&d, p);
    CHECK(d.count == 0);
    --p.x;
    gec_diagnostic_press(&d, p);
    CHECK(d.count == 1);
    for (i = GEC_TARGETS - 1; i >= 0; --i)
        gec_diagnostic_press(&d, d.targets[i]);
    CHECK(d.count == 5 && d.visited == 31u);
    p.x = W - 1;
    p.y = H - 1;
    gec_diagnostic_press(&d, p);
    gec_diagnostic_draw(&d, &s);
    for (i = 0; i < H; ++i) {
        int j;
        for (j = W * 2; j < PITCH; ++j) CHECK(pixels[i][j] == 0xaa);
    }
    return 0;
}
