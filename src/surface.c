#include "gec/surface.h"
#include <string.h>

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
    if (!s || w <= 0 || h <= 0 || x >= s->width || y >= s->height)
        return;
    end_x = (int64_t)x + w > s->width ? s->width : x + w;
    end_y = (int64_t)y + h > s->height ? s->height : y + h;
    if (x < 0) x = 0;
    if (y < 0) y = 0;
    if (x >= end_x || y >= end_y)
        return;

    /* One constant-size memcpy per pixel lets the compiler emit full pixel stores
     * without requiring pixel rows to be aligned. */
    if (s->format == GEC_RGB565) {
        uint16_t packed = (uint16_t)(((rgb >> 8) & 0xf800u) | ((rgb >> 5) & 0x7e0u) | ((rgb >> 3) & 31u));
        uint8_t pixel[2];
        pixel[0] = (uint8_t)packed;
        pixel[1] = (uint8_t)(packed >> 8);
        for (j = y; j < end_y; ++j) {
            uint8_t *p = s->pixels + (size_t)j * s->stride + (size_t)x * 2u;
            int i;
            for (i = x; i < end_x; ++i, p += 2)
                memcpy(p, pixel, 2);
        }
    } else {
        uint8_t pixel[4];
        pixel[0] = (uint8_t)rgb;
        pixel[1] = (uint8_t)(rgb >> 8);
        pixel[2] = (uint8_t)(rgb >> 16);
        pixel[3] = 255;
        for (j = y; j < end_y; ++j) {
            uint8_t *p = s->pixels + (size_t)j * s->stride + (size_t)x * 4u;
            int i;
            for (i = x; i < end_x; ++i, p += 4)
                memcpy(p, pixel, 4);
        }
    }
}
