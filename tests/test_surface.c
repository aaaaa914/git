#include "gec/surface.h"
#include "check.h"
#include <limits.h>
#include <string.h>

int main(void)
{
    GecSurface s;
    uint8_t pixels[32];
    const uint8_t expected[] = {
        0xff,0xff,0xff,0xff, 0x51,0x34,0x12,0xff, 0xaa,0xaa,0xaa,0xaa,
        0x51,0x34,0x12,0xff, 0,0,0,0xff
    };
    const uint8_t rgb[] = {0x00,0xf8,0xe0,0x07,0x1f,0x00,0xff,0xff};
    memset(pixels, 0xaa, sizeof pixels);
    CHECK(gec_surface_init(NULL, pixels, 32, 8, 2, 2, GEC_RGB565) < 0);
    CHECK(gec_surface_init(&s, NULL, 32, 8, 2, 2, GEC_RGB565) < 0);
    CHECK(gec_surface_init(&s, pixels, 32, 0, 1, 2, GEC_RGB565) < 0);
    CHECK(gec_surface_init(&s, pixels, 32, 8, 0, 2, GEC_RGB565) < 0);
    CHECK(gec_surface_init(&s, pixels, 32, 8, 1, -1, GEC_RGB565) < 0);
    CHECK(gec_surface_init(&s, pixels, 32, 8, 3, 2, GEC_XRGB8888) < 0);
    CHECK(gec_surface_init(&s, pixels, 19, 12, 2, 2, GEC_XRGB8888) < 0);
    CHECK(gec_surface_init(&s, pixels, 32, SIZE_MAX, 2, 2, GEC_RGB565) < 0);
    CHECK(gec_surface_init(&s, pixels, 32, 8, 1, 1, (GecFormat)99) < 0);
    CHECK(gec_surface_init(&s, pixels + 1, 20, 12, 2, 2, GEC_XRGB8888) == 0);
    gec_fill(&s, 0, 0, 2, 2, 0x123451);
    gec_fill(&s, -1, -1, 2, 2, 0xffffff);
    gec_fill(&s, 1, 1, INT_MAX, INT_MAX, 0);
    gec_fill(&s, INT_MIN, INT_MIN, INT_MAX, INT_MAX, 0xcccccc);
    gec_fill(&s, 0, 0, 0, 2, 0);
    gec_fill(&s, 2, 1, 1, 1, 0);
    CHECK(memcmp(pixels + 1, expected, sizeof expected) == 0);
    CHECK(pixels[0] == 0xaa && pixels[21] == 0xaa);
    CHECK(gec_surface_init(&s, pixels, 8, 8, 4, 1, GEC_RGB565) == 0);
    gec_fill(&s, 0, 0, 1, 1, 0xff0000);
    gec_fill(&s, 1, 0, 1, 1, 0x00ff00);
    gec_fill(&s, 2, 0, 1, 1, 0x0000ff);
    gec_fill(&s, 3, 0, 1, 1, 0xffffff);
    CHECK(memcmp(pixels, rgb, sizeof rgb) == 0);
    return 0;
}
