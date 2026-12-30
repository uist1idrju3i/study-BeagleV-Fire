// SPDX-License-Identifier: MIT
#define _GNU_SOURCE
#include <assert.h>
#include <errno.h>
#include <glob.h>
#include <gpiod.h>
#include <pthread.h>
#include <sched.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <systemd/sd-daemon.h>
#include <time.h>
#include <unistd.h>

#define NS_PER_SECOND INT64_C(1000000000)

struct gpiod_chip { bool leds; };
struct gpiod_line_settings { bool output; };
struct gpiod_line_config { bool configured; };
struct gpiod_request_config { bool consumer; };
struct gpiod_line_request {
    bool requested;
    enum gpiod_line_value values[2];
};

static struct gpiod_chip other_chip, led_chip = {.leds = true};
static struct gpiod_line_settings settings;
static struct gpiod_line_config config;
static struct gpiod_request_config request_config;
static struct gpiod_line_request request;
static atomic_bool watchdog_sent;

static _Thread_local int64_t tick;
static _Thread_local unsigned int sleeps;
static _Thread_local bool pinned, page_size_checked, realtime;

int __real_clock_nanosleep(clockid_t, int, const struct timespec *, struct timespec *);
int __real_clock_gettime(clockid_t, struct timespec *);
int __real_fsync(int);
long __real_sysconf(int);

int __wrap_fsync(int fd)
{
    static unsigned int calls;
    const char *fail_at = getenv("BV_LED_FAIL_FSYNC");
    calls++;
    if (fail_at && calls == strtoul(fail_at, NULL, 10)) {
        errno = EIO;
        return -1;
    }
    return __real_fsync(fd);
}

int __wrap_clock_nanosleep(clockid_t clock, int flags, const struct timespec *deadline, struct timespec *remain)
{
    assert(clock == CLOCK_MONOTONIC && flags == TIMER_ABSTIME && !remain);
#ifdef BV_COMPARE_LINE
    assert(!pinned && realtime);
#else
    assert(pinned && realtime);
#endif
    if (getenv("BV_LED_REAL_TIME"))
        return __real_clock_nanosleep(clock, flags, deadline, remain);

    const char *late = getenv("BV_LED_LATE_NS");
    tick = deadline->tv_sec * NS_PER_SECOND + deadline->tv_nsec;
    if (!sleeps++ || (sleeps == 2 && getenv("BV_LED_LATE_TWICE")))
        tick += late ? strtoll(late, NULL, 10) : 25000;
    return 0;
}

int __wrap_clock_gettime(clockid_t clock, struct timespec *now)
{
    if (!tick)
        return __real_clock_gettime(clock, now);
    assert(clock == CLOCK_MONOTONIC);
    *now = (struct timespec){tick / NS_PER_SECOND, tick % NS_PER_SECOND};
    return 0;
}

int __wrap_mlockall(int flags)
{
    assert(flags == (MCL_CURRENT | MCL_FUTURE));
    return 0;
}

int __wrap_pthread_setaffinity_np(pthread_t thread, size_t size, const cpu_set_t *mask)
{
#ifdef BV_COMPARE_LINE
    assert(!"comparison worker must not set CPU affinity");
#endif
    assert(pthread_equal(thread, pthread_self()) && size == sizeof(*mask));
    assert(CPU_COUNT(mask) == 1 && CPU_ISSET(3, mask));
    if (getenv("BV_LED_FAIL_AFFINITY"))
        return EINVAL;
    pinned = true;
    return 0;
}

int __wrap_pthread_setschedparam(pthread_t thread, int policy, const struct sched_param *param)
{
#ifdef BV_COMPARE_LINE
    assert(!pinned);
#else
    assert(pinned);
#endif
    assert(pthread_equal(thread, pthread_self()) && page_size_checked);
    assert(policy == SCHED_FIFO && param->sched_priority == 80);
    if (getenv("BV_LED_FAIL_SCHED"))
        return EPERM;
    realtime = true;
    return 0;
}

long __wrap_sysconf(int name)
{
#ifdef BV_COMPARE_LINE
    assert(name == _SC_PAGESIZE && !pinned && !realtime);
#else
    assert(name == _SC_PAGESIZE && pinned && !realtime);
#endif
    page_size_checked = true;
    return getenv("BV_LED_FAIL_PAGE_SIZE") ? -1 : __real_sysconf(name);
}

int __wrap_glob(const char *pattern, int flags, int (*errfunc)(const char *, int), glob_t *paths)
{
    static char *devices[] = {"/dev/gpiochip1", "/dev/gpiochip9", NULL};
    assert(!strcmp(pattern, "/dev/gpiochip*") && !flags && !errfunc);
    paths->gl_pathc = 2;
    paths->gl_pathv = devices;
    return 0;
}

void __wrap_globfree(glob_t *paths)
{
    assert(paths->gl_pathc == 2);
}

struct gpiod_chip *gpiod_chip_open(const char *path)
{
    if (!strcmp(path, "/dev/gpiochip1"))
        return &other_chip;
    if (!strcmp(path, "/dev/gpiochip9"))
        return &led_chip;
    errno = ENOENT;
    return NULL;
}

void gpiod_chip_close(struct gpiod_chip *chip)
{
    assert(chip == &led_chip || chip == &other_chip);
}

int gpiod_chip_get_line_offset_from_name(struct gpiod_chip *chip, const char *name)
{
    if (!chip->leds)
        return -1;
#ifdef BV_COMPARE_LINE
    if (!strcmp(name, "P8_PIN5_USER_LED_2"))
        return getenv("BV_LED_WRONG_OFFSET") ? 3 : 2;
#else
    if (!strcmp(name, "P8_PIN3_USER_LED_0"))
        return 0;
    if (!strcmp(name, "P8_PIN4_USER_LED_1"))
        return getenv("BV_LED_WRONG_OFFSET") ? 2 : 1;
#endif
    return -1;
}

struct gpiod_line_settings *gpiod_line_settings_new(void) { return &settings; }
void gpiod_line_settings_free(struct gpiod_line_settings *s) { assert(s == &settings); }

int gpiod_line_settings_set_direction(struct gpiod_line_settings *s, enum gpiod_line_direction direction)
{
    assert(s == &settings && direction == GPIOD_LINE_DIRECTION_OUTPUT);
    s->output = true;
    return 0;
}

struct gpiod_line_config *gpiod_line_config_new(void) { return &config; }
void gpiod_line_config_free(struct gpiod_line_config *c) { assert(c == &config); }

int gpiod_line_config_add_line_settings(struct gpiod_line_config *c, const unsigned int *offsets,
                                        size_t count, struct gpiod_line_settings *s)
{
    assert(c == &config && s->output);
#ifdef BV_COMPARE_LINE
    assert(count == 1 && offsets[0] == 2);
#else
    assert(count == 2 && offsets[0] == 0 && offsets[1] == 1);
#endif
    c->configured = true;
    return 0;
}

struct gpiod_request_config *gpiod_request_config_new(void) { return &request_config; }
void gpiod_request_config_free(struct gpiod_request_config *c) { assert(c == &request_config); }

void gpiod_request_config_set_consumer(struct gpiod_request_config *c, const char *consumer)
{
    assert(c == &request_config);
#ifdef BV_COMPARE_LINE
    assert(!strcmp(consumer, "beaglev-rt-led-unpinned-c"));
#else
    assert(!strcmp(consumer, "beaglev-rt-led"));
#endif
    c->consumer = true;
}

struct gpiod_line_request *gpiod_chip_request_lines(struct gpiod_chip *chip, struct gpiod_request_config *c,
                                                   struct gpiod_line_config *lines)
{
    assert(chip->leds && c->consumer && lines->configured);
    request.requested = true;
    return &request;
}

int gpiod_line_request_set_values(struct gpiod_line_request *r, const enum gpiod_line_value *values)
{
    assert(r->requested && !tick);
#ifdef BV_COMPARE_LINE
    fprintf(stderr, "LED offset 2: %d\n", values[0]);
#else
    fprintf(stderr, "LED %d %d\n", values[0], values[1]);
#endif
    return 0;
}

int gpiod_line_request_set_value(struct gpiod_line_request *r, unsigned int offset, enum gpiod_line_value value)
{
    assert(r->requested);
#ifdef BV_COMPARE_LINE
    assert(offset == 2);
#else
    assert(offset < 2);
#endif
    if (getenv("BV_LED_FAIL_GPIO")) {
        errno = EIO;
        return -1;
    }
    if (!offset && getenv("BV_LED_FAIL_GPIO_AFTER_WATCHDOG") &&
        atomic_load_explicit(&watchdog_sent, memory_order_acquire)) {
        fputs("GPIO failed after watchdog\n", stderr);
        errno = EIO;
        return -1;
    }
    if (tick)
        tick += 4000;
#ifdef BV_COMPARE_LINE
    fprintf(stderr, "LED offset 2: %d\n", value);
#else
    r->values[offset] = value;
    if (!offset)
        fprintf(stderr, "LED %d %d\n", r->values[0], r->values[1]);
    else
        fprintf(stderr, "LATCH %d\n", value);
#endif
    return 0;
}

void gpiod_line_request_release(struct gpiod_line_request *r)
{
    assert(r->requested);
    r->requested = false;
}

int sd_watchdog_enabled(int unset, uint64_t *usec)
{
    assert(!unset);
    *usec = 50000;
    return getenv("BV_LED_REAL_TIME") != NULL;
}

#ifdef BV_LED_REAL_NOTIFY
int __real_sd_notify(int unset, const char *state);
#define sd_notify __wrap_sd_notify
#endif

int sd_notify(int unset, const char *state)
{
    assert(!unset && !pinned && !realtime);
    fprintf(stderr, "%s\n", state);
    if (!strcmp(state, "WATCHDOG=1"))
        atomic_store_explicit(&watchdog_sent, true, memory_order_release);
#ifdef BV_LED_REAL_NOTIFY
    return __real_sd_notify(unset, state);
#else
    return 1;
#endif
}
