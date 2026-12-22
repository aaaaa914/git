/* Exercise the Linux entry point with a real mmap and a disconnected pipe.
 * Only the device metadata calls are substituted, in the test target alone. */
#define _POSIX_C_SOURCE 200809L
#include "check.h"
#include <linux/fb.h>
#include <linux/input.h>
#include <signal.h>
#include <stdarg.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

int gec_board_entry(int argc, char **argv);

enum { WIDTH = 320, HEIGHT = 200, STRIDE = WIDTH * 4 + 16, SIZE = STRIDE * (HEIGHT + 2) };
static unsigned char baseline[SIZE], after[SIZE];
static int snapshots;

int gec_test_ioctl(int fd, unsigned long cmd, ...)
{
    va_list args;
    const unsigned len = KEY_MAX / 8 + 1;
    (void)fd;
    va_start(args, cmd);
    if (cmd == FBIOGET_FSCREENINFO) {
        struct fb_fix_screeninfo *f = va_arg(args, struct fb_fix_screeninfo *);
        memset(f, 0, sizeof *f);
        f->type = FB_TYPE_PACKED_PIXELS;
        f->visual = FB_VISUAL_TRUECOLOR;
        f->line_length = STRIDE;
        f->smem_len = SIZE;
    } else if (cmd == FBIOGET_VSCREENINFO) {
        struct fb_var_screeninfo *v = va_arg(args, struct fb_var_screeninfo *);
        memset(v, 0, sizeof *v);
        v->xres = WIDTH; v->yres = HEIGHT;
        v->xres_virtual = WIDTH + 4; v->yres_virtual = HEIGHT + 2;
        v->xoffset = 1; v->yoffset = 1;
        v->bits_per_pixel = 32;
        v->red.offset = 16; v->green.offset = 8;
        v->red.length = v->green.length = v->blue.length = 8;
    } else if (cmd == EVIOCGBIT(EV_KEY, len) || cmd == EVIOCGKEY(len)) {
        unsigned char *keys = va_arg(args, unsigned char *);
        memset(keys, 0, len);
        if (cmd == EVIOCGBIT(EV_KEY, len)) keys[BTN_TOUCH / 8] = 1u << (BTN_TOUCH % 8);
        else ++snapshots;
    } else if (cmd == EVIOCGABS(ABS_X) || cmd == EVIOCGABS(ABS_Y)) {
        struct input_absinfo *a = va_arg(args, struct input_absinfo *);
        memset(a, 0, sizeof *a);
        a->maximum = 1024;
    } else {
        va_end(args);
        return -1;
    }
    va_end(args);
    return 0;
}

static void restored(int fd)
{
    CHECK(pread(fd, after, sizeof after, 0) == (ssize_t)sizeof after);
    CHECK(!memcmp(after, baseline, SIZE));
}

int main(void)
{
    char pattern[] = "/tmp/gec-fb-XXXXXX", fb[64], touch[64];
    char *run[] = {"test", "--run", fb, touch, NULL};
    char *probe[] = {"test", "--probe", fb, touch, NULL};
    struct input_event events[3];
    int fds[2], status, i;
    int fd = mkstemp(pattern);
    pid_t pid;
    CHECK(fd >= 0 && unlink(pattern) == 0);
    memset(baseline, 0xa5, SIZE);
    CHECK(write(fd, baseline, SIZE) == SIZE);
    CHECK(pipe(fds) == 0);
    snprintf(fb, sizeof fb, "/proc/self/fd/%d", fd);
    snprintf(touch, sizeof touch, "/proc/self/fd/%d", fds[0]);
    CHECK(gec_board_entry(4, probe) == 0 && snapshots == 1);
    restored(fd);
    snapshots = 0;
    memset(events, 0, sizeof events);
    events[0].type = EV_SYN; events[0].code = SYN_DROPPED;
    events[1].type = EV_ABS; events[1].code = ABS_X; events[1].value = 777;
    events[2].type = EV_SYN; events[2].code = SYN_REPORT;
    CHECK(write(fds[1], events, sizeof events) == (ssize_t)sizeof events);
    CHECK(close(fds[1]) == 0);
    CHECK(gec_board_entry(4, run) == 1);
    CHECK(snapshots == 2);
    restored(fd);
    close(fds[0]);

    /* Hold the writer open so the diagnostic waits for input until SIGTERM. */
    CHECK(pipe(fds) == 0);
    snprintf(touch, sizeof touch, "/proc/self/fd/%d", fds[0]);
    pid = fork();
    CHECK(pid >= 0);
    if (!pid) _exit(gec_board_entry(4, run));
    for (i = 0; i < 200; ++i) {
        const struct timespec tick = {0, 10000000L};
        unsigned char pixel[4];
        nanosleep(&tick, NULL);
        if (pread(fd, pixel, 4, STRIDE + 4) == 4 && pixel[0] == 0x37 && pixel[3] == 255)
            break;
    }
    CHECK(kill(pid, SIGTERM) == 0);
    CHECK(waitpid(pid, &status, 0) == pid);
    CHECK(i < 200 && WIFEXITED(status) && WEXITSTATUS(status) == 3);
    close(fds[0]);
    close(fds[1]);
    restored(fd);
    close(fd);
    puts("Probe, dropped frame, input hangup and interrupted display restoration passed.");
    return 0;
}
