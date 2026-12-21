#include "gec/surface.h"

int gec_surface_init(GecSurface *out, void *memory, size_t bytes, size_t stride,
                     int width, int height, GecFormat format)
{
    size_t row, bpp;
    if (!out || !memory || width <= 0 || height <= 0 ||
        (format != GEC_RGB565 && format != GEC_XRGB8888))
        return -1;
    bpp = format == GEC_RGB565 ? 2u : 4u;
    if ((size_t)width > SIZE_MAX / bpp)
        return -1;
    row = (size_t)width * bpp;
    /* The mapped view may start mid-line. Last-line padding is not required. */
    if (row > stride || row > bytes || (size_t)(height - 1) > (bytes - row) / stride)
        return -1;

    out->pixels = memory;
    out->stride = stride;
    out->width = width;
    out->height = height;
    out->format = format;
    return 0;
}

void gec_fill(const GecSurface *s, int x, int y, int w, int h, uint32_t rgb)
{
    int end_x, end_y, j;
    size_t bpp;
    uint8_t pixel[4];
    if (!s || w <= 0 || h <= 0 || x >= s->width || y >= s->height)
        return;
    end_x = (int64_t)x + w > s->width ? s->width : x + w;
    end_y = (int64_t)y + h > s->height ? s->height : y + h;
    if (x < 0) x = 0;
    if (y < 0) y = 0;
    if (x >= end_x || y >= end_y)
        return;

    if (s->format == GEC_RGB565) {
        uint32_t packed = ((rgb >> 8) & 0xf800u) | ((rgb >> 5) & 0x7e0u) | ((rgb >> 3) & 31u);
        pixel[0] = (uint8_t)packed;
        pixel[1] = (uint8_t)(packed >> 8);
        bpp = 2;
    } else {
        pixel[0] = (uint8_t)rgb;
        pixel[1] = (uint8_t)(rgb >> 8);
        pixel[2] = (uint8_t)(rgb >> 16);
        pixel[3] = 255;
        bpp = 4;
    }
    for (j = y; j < end_y; ++j) {
        uint8_t *p = s->pixels + (size_t)j * s->stride + (size_t)x * bpp;
        int i;
        for (i = x; i < end_x; ++i, p += bpp) {
            p[0] = pixel[0];
            p[1] = pixel[1];
            if (bpp == 4) {
                p[2] = pixel[2];
                p[3] = pixel[3];
            }
        }
    }
}
