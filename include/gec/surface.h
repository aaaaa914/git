#ifndef GEC_SURFACE_H
#define GEC_SURFACE_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* Little-endian storage. 32-bit writes always set the high byte to 0xff. */
typedef enum { GEC_RGB565, GEC_XRGB8888 } GecFormat;

typedef struct {
    uint8_t *pixels;
    size_t stride;
    int width, height;
    GecFormat format;
} GecSurface;

/* Memory is borrowed. Do not change these fields or release memory while drawing. */
int gec_surface_init(GecSurface *out, void *memory, size_t bytes, size_t stride,
                     int width, int height, GecFormat format);

/* Half-open rectangle, clipped to the viewport. Color is 0x00RRGGBB. */
void gec_fill(const GecSurface *surface, int x, int y, int w, int h, uint32_t rgb);

#ifdef __cplusplus
}
#endif
#endif
