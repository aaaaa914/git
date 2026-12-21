#ifndef GEC_TOUCH_H
#define GEC_TOUCH_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef struct {
    int32_t min, max, value;
} GecAxis;

typedef struct {
    GecAxis x, y;
    int width, height;
    int down, was_down, dropped;
} GecTouch;

typedef struct { int x, y; } GecPoint;
typedef enum { GEC_X, GEC_Y, GEC_CONTACT, GEC_REPORT, GEC_DROPPED } GecEvent;
typedef enum { GEC_NONE, GEC_PRESS, GEC_RESYNC } GecResult;

/* Initialize from an actual snapshot. A held contact must lift before a new press. */
int gec_touch_init(GecTouch *out, int width, int height, GecAxis x, GecAxis y, int held);

/* Non-null initialized state and point required. Only GEC_PRESS writes point.
 * After GEC_RESYNC obtain a fresh snapshot and call gec_touch_init again. */
GecResult gec_touch_feed(GecTouch *t, GecEvent event, int32_t value, GecPoint *point);

#ifdef __cplusplus
}
#endif
#endif
