#define _POSIX_C_SOURCE 200809L
#include "diagnostic.h"
#include <errno.h>
#include <fcntl.h>
#include <linux/fb.h>
#include <linux/input.h>
#include <poll.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <unistd.h>

static volatile sig_atomic_t stop;

static void on_signal(int sig)
{
    (void)sig;
    stop = 1;
}

static int matches(struct fb_bitfield channel, unsigned offset, unsigned length)
{
    return channel.offset == offset && channel.length == length && !channel.msb_right;
}

/* This diagnostic never changes the display mode or virtual page. */
static int screen(int fd, struct fb_fix_screeninfo *f, struct fb_var_screeninfo *v,
                  GecFormat *format, size_t *offset)
{
    const uint16_t one = 1;
    uint64_t start, row_end, last;
    if (ioctl(fd, FBIOGET_FSCREENINFO, f) < 0 || ioctl(fd, FBIOGET_VSCREENINFO, v) < 0) {
        perror("framebuffer query");
        return -1;
    }
    printf("fb %ux%u virtual=%ux%u offset=%u,%u bpp=%u stride=%u bytes=%u "
           "R%u/%u G%u/%u B%u/%u A%u/%u\n", v->xres, v->yres, v->xres_virtual,
           v->yres_virtual, v->xoffset, v->yoffset, v->bits_per_pixel, f->line_length,
           f->smem_len, v->red.offset, v->red.length, v->green.offset, v->green.length,
           v->blue.offset, v->blue.length, v->transp.offset, v->transp.length);
    if (!*(const uint8_t *)&one || f->type != FB_TYPE_PACKED_PIXELS ||
        f->visual != FB_VISUAL_TRUECOLOR || v->nonstd || v->grayscale || v->rotate)
        return -1;
    if (v->bits_per_pixel == 16 && matches(v->red, 11, 5) && matches(v->green, 5, 6) &&
        matches(v->blue, 0, 5) && !v->transp.length)
        *format = GEC_RGB565;
    else if (v->bits_per_pixel == 32 && matches(v->red, 16, 8) && matches(v->green, 8, 8) &&
             matches(v->blue, 0, 8) && (!v->transp.length || matches(v->transp, 24, 8)))
        *format = GEC_XRGB8888;
    else
        return -1;

    if (!v->xres || !v->yres || (uint64_t)v->xoffset + v->xres > v->xres_virtual ||
        (uint64_t)v->yoffset + v->yres > v->yres_virtual) return -1;
    row_end = ((uint64_t)v->xoffset + v->xres) * (v->bits_per_pixel / 8u);
    if (row_end > f->line_length) return -1;
    start = (uint64_t)v->yoffset * f->line_length + (uint64_t)v->xoffset * (v->bits_per_pixel / 8u);
    last = ((uint64_t)v->yoffset + v->yres - 1) * f->line_length + row_end;
    if (last > f->smem_len) return -1;
    *offset = (size_t)start;
    return 0;
}

static int snapshot(int fd, GecTouch *t, int width, int height)
{
    unsigned char keys[KEY_MAX / 8 + 1] = {0};
    struct input_absinfo x, y;
    GecAxis ax, ay;
    const int index = BTN_TOUCH / 8, mask = 1 << (BTN_TOUCH % 8);
    if (ioctl(fd, EVIOCGBIT(EV_KEY, sizeof keys), keys) < 0 ||
        !(keys[index] & mask) || ioctl(fd, EVIOCGKEY(sizeof keys), keys) < 0 ||
        ioctl(fd, EVIOCGABS(ABS_X), &x) < 0 || ioctl(fd, EVIOCGABS(ABS_Y), &y) < 0) {
        fprintf(stderr, "Expected readable BTN_TOUCH + ABS_X + ABS_Y device.\n");
        return -1;
    }
    ax.min = x.minimum; ax.max = x.maximum; ax.value = x.value;
    ay.min = y.minimum; ay.max = y.maximum; ay.value = y.value;
    printf("touch x=[%d,%d] y=[%d,%d]\n", x.minimum, x.maximum, y.minimum, y.maximum);
    return gec_touch_init(t, width, height, ax, ay, keys[index] & mask);
}

static GecResult consume(GecTouch *t, const struct input_event *e, GecPoint *p)
{
    GecEvent event;
    if (e->type == EV_SYN && e->code == SYN_DROPPED) event = GEC_DROPPED;
    else if (e->type == EV_SYN && e->code == SYN_REPORT) event = GEC_REPORT;
    else if (e->type == EV_KEY && e->code == BTN_TOUCH) event = GEC_CONTACT;
    else if (e->type == EV_ABS && e->code == ABS_X) event = GEC_X;
    else if (e->type == EV_ABS && e->code == ABS_Y) event = GEC_Y;
    else return GEC_NONE;
    return gec_touch_feed(t, event, e->value, p);
}

static int interact(int fd, GecTouch *t, GecDiagnostic *d, const GecSurface *s)
{
    struct pollfd device = {fd, POLLIN, 0};
    gec_diagnostic_draw(d, s);
    while (!stop) {
        struct input_event e;
        GecPoint p;
        GecResult result;
        ssize_t size;
        int ready = poll(&device, 1, 250);
        if (ready == 0 || (ready < 0 && errno == EINTR)) continue;
        if (ready < 0 || !(device.revents & POLLIN)) {
            fprintf(stderr, "Touch device unavailable.\n");
            return 1;
        }
        size = read(fd, &e, sizeof e);
        if (size < 0 && (errno == EINTR || errno == EAGAIN)) continue;
        if (size != (ssize_t)sizeof e) {
            fprintf(stderr, "Incomplete input event.\n");
            return 1;
        }
        result = consume(t, &e, &p);
        if (result == GEC_RESYNC) {
            if (snapshot(fd, t, s->width, s->height)) return 1;
        } else if (result == GEC_PRESS) {
            gec_diagnostic_press(d, p);
            printf("press %d,%d  %d/%d\n", p.x, p.y, d->count, GEC_TARGETS);
            gec_diagnostic_draw(d, s);
        }
    }
    return d->count == GEC_TARGETS ? 0 : 3;
}

int main(int argc, char **argv)
{
    int fb, input = -1, rc = 1, run;
    struct fb_fix_screeninfo f;
    struct fb_var_screeninfo v;
    GecFormat format;
    size_t offset, row, y;
    GecTouch touch;
    GecSurface s;
    GecDiagnostic d;
    uint8_t *map = MAP_FAILED, *saved = NULL;
    struct sigaction action;

    if (argc != 4 || (strcmp(argv[1], "--probe") && strcmp(argv[1], "--run"))) {
        fprintf(stderr, "Usage: gec_board --probe|--run FB_DEVICE TOUCH_DEVICE\n");
        return 2;
    }
    run = !strcmp(argv[1], "--run");
    fb = open(argv[2], run ? O_RDWR : O_RDONLY);
    if (fb < 0) { perror(argv[2]); return 1; }
    if (screen(fb, &f, &v, &format, &offset) || v.xres > 16384 || v.yres > 16384 ||
        gec_diagnostic_init(&d, (int)v.xres, (int)v.yres)) {
        fprintf(stderr, "Unsupported framebuffer. No pixels written.\n");
        goto done;
    }
    input = open(argv[3], O_RDONLY | O_NONBLOCK);
    if (input < 0) { perror(argv[3]); goto done; }
    if (snapshot(input, &touch, (int)v.xres, (int)v.yres)) goto done;
    if (!run) { rc = 0; goto done; }

    memset(&action, 0, sizeof action);
    action.sa_handler = on_signal;
    sigemptyset(&action.sa_mask);
    if (sigaction(SIGINT, &action, NULL) || sigaction(SIGTERM, &action, NULL) ||
        sigaction(SIGHUP, &action, NULL)) { perror("sigaction"); goto done; }
    map = mmap(NULL, f.smem_len, PROT_READ | PROT_WRITE, MAP_SHARED, fb, 0);
    if (map == MAP_FAILED) { perror("mmap"); goto done; }
    if (gec_surface_init(&s, map + offset, f.smem_len - offset, f.line_length,
                         (int)v.xres, (int)v.yres, format)) goto done;
    row = (size_t)v.xres * (v.bits_per_pixel / 8u);
    saved = malloc(row * v.yres);
    if (!saved) { perror("screen backup"); goto done; }
    for (y = 0; y < v.yres; ++y)
        memcpy(saved + y * row, s.pixels + y * s.stride, row);
    puts("Tap each target. Ctrl+C restores the previous image.");
    rc = interact(input, &touch, &d, &s);
    for (y = 0; y < v.yres; ++y)
        memcpy(s.pixels + y * s.stride, saved + y * row, row);
done:
    free(saved);
    if (map != MAP_FAILED && munmap(map, f.smem_len)) { perror("munmap"); rc = 1; }
    if (input >= 0) close(input);
    close(fb);
    return rc;
}
