#include "gec/touch.h"

int gec_touch_init(GecTouch *t, int width, int height, GecAxis x, GecAxis y, int held)
{
    if (!t || width <= 0 || height <= 0 || x.max <= x.min || y.max <= y.min)
        return -1;
    t->x = x;
    t->y = y;
    t->width = width;
    t->height = height;
    t->down = t->was_down = held != 0;
    t->dropped = 0;
    return 0;
}

static int map_axis(GecAxis a, int extent)
{
    int64_t range = (int64_t)a.max - a.min;
    if (a.value <= a.min) return 0;
    if (a.value >= a.max) return extent - 1;
    return (int)((((int64_t)a.value - a.min) * (extent - 1) + range / 2) / range);
}

GecResult gec_touch_feed(GecTouch *t, GecEvent event, int32_t value, GecPoint *point)
{
    if (t->dropped)
        return event == GEC_REPORT ? GEC_RESYNC : GEC_NONE;

    switch (event) {
    case GEC_X: t->x.value = value; break;
    case GEC_Y: t->y.value = value; break;
    case GEC_CONTACT:
        if (value == 0 || value == 1) t->down = (int)value;
        break;
    case GEC_DROPPED: t->dropped = 1; break;
    case GEC_REPORT:
        if (t->down && !t->was_down) {
            t->was_down = 1;
            point->x = map_axis(t->x, t->width);
            point->y = map_axis(t->y, t->height);
            return GEC_PRESS;
        }
        t->was_down = t->down;
        break;
    }
    return GEC_NONE;
}
