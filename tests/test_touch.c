#include "gec/touch.h"
#include "check.h"
#include <limits.h>

int main(void)
{
    GecTouch t;
    GecPoint p = {-1, -1};
    GecAxis x = {-100, 100, -100}, y = {20, 420, 420};
    GecAxis bad = {1, 1, 1}, wide = {INT32_MIN, INT32_MAX, 0};
    CHECK(gec_touch_init(&t, 800, 480, bad, y, 0) < 0);
    CHECK(gec_touch_init(&t, 800, 0, x, y, 0) < 0);
    CHECK(gec_touch_init(&t, 800, 480, x, y, 1) == 0);
    CHECK(gec_touch_feed(&t, GEC_REPORT, 0, &p) == GEC_NONE);
    CHECK(gec_touch_feed(&t, GEC_CONTACT, 0, &p) == GEC_NONE);
    CHECK(gec_touch_feed(&t, GEC_REPORT, 0, &p) == GEC_NONE);
    CHECK(gec_touch_feed(&t, GEC_CONTACT, 1, &p) == GEC_NONE);
    CHECK(gec_touch_feed(&t, GEC_X, 0, &p) == GEC_NONE);
    CHECK(p.x == -1 && p.y == -1);
    CHECK(gec_touch_feed(&t, GEC_REPORT, 0, &p) == GEC_PRESS);
    CHECK(p.x == 400 && p.y == 479);
    CHECK(gec_touch_feed(&t, GEC_Y, -10, &p) == GEC_NONE);
    CHECK(gec_touch_feed(&t, GEC_CONTACT, 1, &p) == GEC_NONE);
    CHECK(gec_touch_feed(&t, GEC_REPORT, 0, &p) == GEC_NONE);
    CHECK(gec_touch_feed(&t, GEC_CONTACT, 0, &p) == GEC_NONE);
    CHECK(gec_touch_feed(&t, GEC_REPORT, 0, &p) == GEC_NONE);
    CHECK(gec_touch_feed(&t, GEC_X, 200, &p) == GEC_NONE);
    CHECK(gec_touch_feed(&t, GEC_CONTACT, 1, &p) == GEC_NONE);
    CHECK(gec_touch_feed(&t, GEC_REPORT, 0, &p) == GEC_PRESS);
    CHECK(p.x == 799 && p.y == 0);
    CHECK(gec_touch_feed(&t, GEC_DROPPED, 0, &p) == GEC_NONE);
    CHECK(gec_touch_feed(&t, GEC_X, -100, &p) == GEC_NONE);
    CHECK(gec_touch_feed(&t, GEC_REPORT, 0, &p) == GEC_RESYNC);
    CHECK(gec_touch_feed(&t, GEC_REPORT, 0, &p) == GEC_RESYNC);
    CHECK(gec_touch_init(&t, INT_MAX, 1, wide, wide, 0) == 0);
    CHECK(gec_touch_feed(&t, GEC_X, INT32_MAX - 1, &p) == GEC_NONE);
    CHECK(gec_touch_feed(&t, GEC_CONTACT, 1, &p) == GEC_NONE);
    CHECK(gec_touch_feed(&t, GEC_REPORT, 0, &p) == GEC_PRESS);
    CHECK(p.x == INT_MAX - 1 && p.y == 0);
    return 0;
}
