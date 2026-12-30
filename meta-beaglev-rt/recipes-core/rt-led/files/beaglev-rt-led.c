// SPDX-License-Identifier: MIT
#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include <errno.h>
#include <getopt.h>
#include <glob.h>
#include <gpiod.h>
#include <inttypes.h>
#include <limits.h>
#include <pthread.h>
#include <sched.h>
#include <signal.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <systemd/sd-daemon.h>
#include <time.h>
#include <unistd.h>

#ifdef BV_WAMR
#include "rt-led-wamr.h"
#endif

#define NS_PER_MS INT64_C(1000000)
#define NS_PER_SECOND INT64_C(1000000000)
#define RING_SIZE 4096
#define BIN_NS INT64_C(10000)
#define BIN_COUNT 100
#define RT_CPU 3
#define PREFAULT_BYTES (128 * 1024)

#ifdef BV_COMPARE_LINE
static const unsigned int offsets[] = {BV_COMPARE_LINE};
#else
static const unsigned int offsets[] = {0, 1};
#endif

struct options {
    int64_t period_ns;
    int64_t threshold_ns;
    uint64_t iterations;
    const char *csv_dir;
    const char *chip;
#ifdef BV_COMPARE_LINE
    bool simulate;
#endif
};

struct sample {
    int64_t deadline_ns, late_ns, work_ns, missed;
};

struct demo {
    struct options opt;
    struct gpiod_line_request *request;
    pthread_t supervisor;
    atomic_int_fast64_t deadline;
    atomic_int_fast64_t max_latency;
    atomic_uint_fast64_t consecutive_misses;
    atomic_uint_fast64_t max_consecutive_misses;
    atomic_bool completed_cycle;
    atomic_bool finished;
    int error;
    const char *failed_at;
    size_t head, count;
    struct sample samples[RING_SIZE];
    uint64_t histogram[BIN_COUNT + 1];
};

static struct demo demo;

static void usage(FILE *out, const char *name)
{
    fprintf(out, "Usage: %s [--period-ms MS] [--threshold-ns NS] [--iterations N]"
                 " [--csv-dir DIR] [--chip PATH]"
#ifdef BV_COMPARE_LINE
                 " [--simulate]"
#endif
                 "\n", name);
}

static bool number(const char *text, uint64_t max, uint64_t *value)
{
    char *end;
    if (text[0] < '0' || text[0] > '9')
        return false;
    errno = 0;
    uintmax_t parsed = strtoumax(text, &end, 10);
    if (errno || *end || parsed > max)
        return false;
    *value = parsed;
    return true;
}

static int parse_options(int argc, char **argv, struct options *opt)
{
    static const struct option options[] = {
        {"period-ms", required_argument, NULL, 'p'},
        {"threshold-ns", required_argument, NULL, 't'},
        {"iterations", required_argument, NULL, 'i'},
        {"csv-dir", required_argument, NULL, 'd'},
        {"chip", required_argument, NULL, 'c'},
        {"help", no_argument, NULL, 'h'},
#ifdef BV_COMPARE_LINE
        {"simulate", no_argument, NULL, 's'},
#endif
        {NULL, 0, NULL, 0},
    };
#ifdef BV_COMPARE_LINE
    *opt = (struct options){.period_ns = 100 * NS_PER_MS, .threshold_ns = 100000,
                            .csv_dir = "/run/" BV_VARIANT};
#else
    *opt = (struct options){100 * NS_PER_MS, 100000, 0, "/run/beaglev-rt-led", NULL};
#endif
    int c;
    uint64_t n;
    while ((c = getopt_long(argc, argv, "", options, NULL)) != -1) {
        switch (c) {
        case 'p':
            if (!number(optarg, UINT32_MAX, &n) || !n)
                return -1;
            opt->period_ns = (int64_t)n * NS_PER_MS;
            break;
        case 't':
            if (!number(optarg, INT64_MAX, &n))
                return -1;
            opt->threshold_ns = (int64_t)n;
            break;
        case 'i':
            if (!number(optarg, UINT64_MAX, &opt->iterations))
                return -1;
            break;
        case 'd':
        case 'c':
            if (!*optarg)
                return -1;
            if (c == 'd')
                opt->csv_dir = optarg;
            else
                opt->chip = optarg;
            break;
        case 'h':
            usage(stdout, argv[0]);
            return 1;
#ifdef BV_COMPARE_LINE
        case 's':
            opt->simulate = true;
            break;
#endif
        default:
            return -1;
        }
    }
#ifdef BV_COMPARE_LINE
    if (opt->simulate && !opt->iterations)
        return -1;
#endif
    return optind == argc ? 0 : -1;
}

static struct gpiod_chip *open_led_chip(const char *path)
{
    struct gpiod_chip *chip = gpiod_chip_open(path);
    if (!chip)
        return NULL;
#ifdef BV_COMPARE_LINE
    if (gpiod_chip_get_line_offset_from_name(chip, BV_LINE_NAME) == (int)offsets[0])
#else
    if (gpiod_chip_get_line_offset_from_name(chip, "P8_PIN3_USER_LED_0") == (int)offsets[0] &&
        gpiod_chip_get_line_offset_from_name(chip, "P8_PIN4_USER_LED_1") == (int)offsets[1])
#endif
        return chip;
    gpiod_chip_close(chip);
    errno = ENODEV;
    return NULL;
}

static struct gpiod_chip *open_chip(const char *path)
{
    if (path)
        return open_led_chip(path);

    glob_t devices = {0};
    struct gpiod_chip *found = NULL;
    int status = glob("/dev/gpiochip*", 0, NULL, &devices);
    if (!status) {
        for (size_t i = 0; i < devices.gl_pathc; i++) {
            found = open_led_chip(devices.gl_pathv[i]);
            if (found)
                break;
        }
    }
    globfree(&devices);
    if (!found)
        errno = status == GLOB_NOSPACE ? ENOMEM : ENODEV;
    return found;
}

static struct gpiod_line_request *request_leds(const char *path)
{
    struct gpiod_chip *chip = open_chip(path);
    if (!chip)
        return NULL;

    struct gpiod_line_settings *settings = gpiod_line_settings_new();
    struct gpiod_line_config *lines = gpiod_line_config_new();
    struct gpiod_request_config *config = gpiod_request_config_new();
    struct gpiod_line_request *request = NULL;
    int error = ENOMEM;

    if (settings && lines && config) {
        if (!gpiod_line_settings_set_direction(settings, GPIOD_LINE_DIRECTION_OUTPUT) &&
            !gpiod_line_config_add_line_settings(lines, offsets, sizeof(offsets) / sizeof(offsets[0]), settings)) {
#ifdef BV_COMPARE_LINE
            gpiod_request_config_set_consumer(config, BV_VARIANT);
#else
            gpiod_request_config_set_consumer(config, "beaglev-rt-led");
#endif
            request = gpiod_chip_request_lines(chip, config, lines);
        }
        error = errno;
    }

    gpiod_request_config_free(config);
    gpiod_line_config_free(lines);
    gpiod_line_settings_free(settings);
    gpiod_chip_close(chip);
    if (!request)
        errno = error;
    return request;
}

static int64_t now_ns(void)
{
    struct timespec now;
    if (clock_gettime(CLOCK_MONOTONIC, &now))
        return -1;
    return now.tv_sec * NS_PER_SECOND + now.tv_nsec;
}

static struct timespec ns_to_time(int64_t ns)
{
    return (struct timespec){ns / NS_PER_SECOND, ns % NS_PER_SECOND};
}

static void record(struct demo *d, struct sample sample, size_t bin)
{
    d->samples[d->head] = sample;
    d->head = (d->head + 1) % RING_SIZE;
    if (d->count < RING_SIZE)
        d->count++;
    d->histogram[bin]++;
}

static int prepare_worker(const char **failed_at)
{
#ifndef BV_COMPARE_LINE
    cpu_set_t mask;
    CPU_ZERO(&mask);
    CPU_SET(RT_CPU, &mask);
    *failed_at = "pin worker to CPU3";
    int error = pthread_setaffinity_np(pthread_self(), sizeof(mask), &mask);
    if (error)
        return error;
#endif

    *failed_at = "get stack page size";
    long page_size = sysconf(_SC_PAGESIZE);
    if (page_size <= 0)
        return EINVAL;
    volatile unsigned char stack[PREFAULT_BYTES];
    for (size_t i = 0; i < sizeof(stack); i += (size_t)page_size)
        stack[i] = 0;
    stack[sizeof(stack) - 1] = 0;

    const struct sched_param sched = {.sched_priority = 80};
    *failed_at = "set worker SCHED_FIFO priority";
    return pthread_setschedparam(pthread_self(), SCHED_FIFO, &sched);
}

static void *run_leds(void *arg)
{
    struct demo *d = arg;
    enum gpiod_line_value led0 = GPIOD_LINE_VALUE_INACTIVE;
#ifndef BV_COMPARE_LINE
    bool latched = false;
#endif
    int64_t max_latency = 0;
    uint64_t consecutive = 0, max_consecutive = 0;
    pthread_setcancelstate(PTHREAD_CANCEL_DISABLE, NULL);
#ifdef BV_COMPARE_LINE
    if (!d->opt.simulate)
#endif
        d->error = prepare_worker(&d->failed_at);
    if (d->error)
        goto done;
    int64_t start = now_ns();
    if (start < 0) {
        d->failed_at = "clock_gettime";
        d->error = errno;
        goto done;
    }
    int64_t deadline = start + d->opt.period_ns;

    for (uint64_t i = 0; !d->opt.iterations || i < d->opt.iterations; i++) {
        struct timespec when = ns_to_time(deadline);
        int error;

        // Only the sleep is cancellable; the supervisor owns GPIO cleanup.
        pthread_setcancelstate(PTHREAD_CANCEL_ENABLE, NULL);
        do {
            error = clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &when, NULL);
        } while (error == EINTR);
        pthread_setcancelstate(PTHREAD_CANCEL_DISABLE, NULL);
        if (error) {
            d->failed_at = "clock_nanosleep";
            d->error = error;
            break;
        }

        int64_t started = now_ns();
        if (started < 0) {
            d->failed_at = "clock_gettime";
            d->error = errno;
            break;
        }
        int64_t late = started > deadline ? started - deadline : 0;
#ifdef BV_WAMR
        int next = bv_wamr_flip(led0 == GPIOD_LINE_VALUE_ACTIVE);
        if (next < 0) {
            d->failed_at = "WAMR flip";
            d->error = EIO;
            break;
        }
        led0 = next ? GPIOD_LINE_VALUE_ACTIVE : GPIOD_LINE_VALUE_INACTIVE;
#else
        led0 = led0 == GPIOD_LINE_VALUE_ACTIVE ?
               GPIOD_LINE_VALUE_INACTIVE : GPIOD_LINE_VALUE_ACTIVE;
#endif
#ifndef BV_COMPARE_LINE
        if (!latched && late > d->opt.threshold_ns) {
            if (gpiod_line_request_set_value(d->request, offsets[1], GPIOD_LINE_VALUE_ACTIVE)) {
                d->failed_at = "latch LED1";
                d->error = errno;
                break;
            }
            latched = true;
        }
#endif
        if (d->request && gpiod_line_request_set_value(d->request, offsets[0], led0)) {
            d->failed_at = "toggle LED0";
            d->error = errno;
            break;
        }
        int64_t finished = now_ns();
        if (finished < 0) {
            d->failed_at = "clock_gettime";
            d->error = errno;
            break;
        }

#ifdef BV_WAMR
        int64_t result = bv_wamr_finish(late, finished - deadline, d->opt.period_ns);
        if (result < 0 || (result & 127) > BIN_COUNT) {
            d->failed_at = "WAMR finish";
            d->error = EIO;
            break;
        }
        int64_t missed = result >> 7;
        size_t bin = (size_t)(result & 127);
#else
        int64_t missed = (finished - deadline) / d->opt.period_ns;
        int64_t raw_bin = late / BIN_NS;
        size_t bin = (size_t)(raw_bin < BIN_COUNT ? raw_bin : BIN_COUNT);
#endif
        record(d, (struct sample){deadline, late, finished - started, missed}, bin);
        consecutive = missed ? consecutive + (uint64_t)missed : 0;
        if (consecutive > max_consecutive) {
            max_consecutive = consecutive;
            atomic_store_explicit(&d->max_consecutive_misses, max_consecutive, memory_order_relaxed);
        }
        if (late > max_latency) {
            max_latency = late;
            atomic_store_explicit(&d->max_latency, max_latency, memory_order_relaxed);
        }
        atomic_store_explicit(&d->consecutive_misses, consecutive, memory_order_relaxed);
        deadline += (missed + 1) * d->opt.period_ns;
        atomic_store_explicit(&d->deadline, deadline, memory_order_relaxed);
        if (!i) {
            atomic_store_explicit(&d->completed_cycle, true, memory_order_release);
            pthread_kill(d->supervisor, SIGUSR1);
        }
    }

done:
    atomic_store_explicit(&d->finished, true, memory_order_release);
    pthread_kill(d->supervisor, SIGUSR1);
    return NULL;
}

#ifdef BV_WAMR
static void *run_wamr_leds(void *arg)
{
    struct demo *d = arg;
    pthread_setcancelstate(PTHREAD_CANCEL_DISABLE, NULL);
    if (bv_wamr_enter()) {
        d->failed_at = "initialize WAMR worker";
        d->error = EIO;
        atomic_store_explicit(&d->finished, true, memory_order_release);
        pthread_kill(d->supervisor, SIGUSR1);
        return NULL;
    }
    pthread_cleanup_push(bv_wamr_leave, NULL);
    run_leds(d);
    pthread_cleanup_pop(1);
    return NULL;
}
#endif

static int start_worker(pthread_t *thread, struct demo *d)
{
    pthread_attr_t attr;
    int error = pthread_attr_init(&attr);
    if (error)
        return error;
    if (!(error = pthread_attr_setstacksize(&attr, 256 * 1024)))
        error = pthread_create(thread, &attr,
#ifdef BV_WAMR
                               run_wamr_leds,
#else
                               run_leds,
#endif
                               d);
    pthread_attr_destroy(&attr);
    return error;
}

static int notify_status(const struct demo *d)
{
    char status[160];
    snprintf(status, sizeof(status),
             "STATUS=RT LED: max_latency_ns=%" PRIdFAST64 " consecutive_misses=%" PRIuFAST64
             " max_consecutive_misses=%" PRIuFAST64,
             atomic_load_explicit(&d->max_latency, memory_order_relaxed),
             atomic_load_explicit(&d->consecutive_misses, memory_order_relaxed),
             atomic_load_explicit(&d->max_consecutive_misses, memory_order_relaxed));
    int result = sd_notify(0, status);
    return result < 0 ? -result : 0;
}

static int supervise(const sigset_t *signals, const struct demo *d)
{
    uint64_t usec;
    int enabled = sd_watchdog_enabled(0, &usec);
    if (enabled < 0)
        return -enabled;
    int64_t interval = enabled ? (int64_t)(usec > INT64_MAX / 1000 ? INT64_MAX / 1000 : usec) * 500 : 0;
    struct timespec timeout = ns_to_time(interval);
    bool ready = false;
    for (;;) {
        bool finished = atomic_load_explicit(&d->finished, memory_order_acquire);
        if (!ready && atomic_load_explicit(&d->completed_cycle, memory_order_acquire)) {
            int result = sd_notify(0, "READY=1");
            if (result < 0)
                return -result;
            ready = true;
        }
        if (finished)
            break;
        int signo = enabled && ready ? sigtimedwait(signals, NULL, &timeout) : sigwaitinfo(signals, NULL);
        if (signo == SIGINT || signo == SIGTERM)
            break;
        if (signo >= 0 || errno == EINTR)
            continue;
        if (errno != EAGAIN)
            return errno;

        int64_t now = now_ns();
        if (now < 0)
            return errno;
        // Don't feed the watchdog once the worker stops advancing its deadlines.
        if (now - atomic_load_explicit(&d->deadline, memory_order_relaxed) <= interval &&
            !atomic_load_explicit(&d->finished, memory_order_acquire)) {
            int result = notify_status(d);
            if (result)
                return result;
            result = sd_notify(0, "WATCHDOG=1");
            if (result < 0)
                return -result;
        }
    }
    return 0;
}

static void write_samples(FILE *file, const struct demo *d)
{
    fputs("deadline_ns,late_ns,work_ns,missed\n", file);
    for (size_t i = 0; i < d->count; i++) {
        const struct sample *s = &d->samples[(d->head + RING_SIZE - d->count + i) % RING_SIZE];
        fprintf(file, "%" PRId64 ",%" PRId64 ",%" PRId64 ",%" PRId64 "\n",
                s->deadline_ns, s->late_ns, s->work_ns, s->missed);
    }
}

static void write_histogram(FILE *file, const struct demo *d)
{
    fputs("bin_start_ns,bin_end_ns,count\n", file);
    for (int64_t i = 0; i < BIN_COUNT; i++)
        fprintf(file, "%" PRId64 ",%" PRId64 ",%" PRIu64 "\n",
                i * BIN_NS, (i + 1) * BIN_NS, d->histogram[i]);
    fprintf(file, "%" PRId64 ",,%" PRIu64 "\n", BIN_COUNT * BIN_NS, d->histogram[BIN_COUNT]);
}

struct csv_file {
    char path[PATH_MAX];
    char temp[PATH_MAX];
};

static int stage_csv(const struct demo *d, struct csv_file *csv, const char *name,
                     void (*write_rows)(FILE *, const struct demo *))
{
    if (snprintf(csv->path, sizeof(csv->path), "%s/%s.csv", d->opt.csv_dir, name) >= (int)sizeof(csv->path) ||
        snprintf(csv->temp, sizeof(csv->temp), "%s/.%s.XXXXXX", d->opt.csv_dir, name) >= (int)sizeof(csv->temp))
        return ENAMETOOLONG;

    int fd = mkstemp(csv->temp);
    if (fd < 0)
        return errno;
    int error = 0;
    FILE *file = fdopen(fd, "w");
    if (!file) {
        error = errno;
        close(fd);
    } else {
        write_rows(file, d);
        if (ferror(file) || fflush(file) || fsync(fd))
            error = errno ? errno : EIO;
        if (fclose(file) && !error)
            error = errno;
    }
    if (error)
        unlink(csv->temp);
    return error;
}

static int write_csv(const struct demo *d)
{
    struct csv_file samples, histogram;
    int error = stage_csv(d, &samples, "samples", write_samples);
    if (error)
        return error;

    error = stage_csv(d, &histogram, "histogram", write_histogram);
    if (!error) {
        if (rename(samples.temp, samples.path) || rename(histogram.temp, histogram.path))
            error = errno;
        if (error)
            unlink(histogram.temp);
    }
    if (error)
        unlink(samples.temp);
    return error;
}

static int report(const char *operation, int error)
{
    fprintf(stderr, "beaglev-rt-led: %s: %s\n", operation, strerror(error));
    return EXIT_FAILURE;
}

int main(int argc, char **argv)
{
    struct demo *d = &demo;
    int parsed = parse_options(argc, argv, &d->opt);
    if (parsed) {
        if (parsed > 0)
            return EXIT_SUCCESS;
        usage(stderr, argv[0]);
        return 2;
    }

    sigset_t signals;
    sigemptyset(&signals);
    sigaddset(&signals, SIGINT);
    sigaddset(&signals, SIGTERM);
    sigaddset(&signals, SIGUSR1);
    int error = pthread_sigmask(SIG_BLOCK, &signals, NULL);
    if (error)
        return report("block shutdown signals", error);

    if (mkdir(d->opt.csv_dir, 0750) && errno != EEXIST)
        return report(d->opt.csv_dir, errno);
    struct stat dir;
    if (stat(d->opt.csv_dir, &dir))
        return report(d->opt.csv_dir, errno);
    if (!S_ISDIR(dir.st_mode))
        return report(d->opt.csv_dir, ENOTDIR);

#ifdef BV_COMPARE_LINE
    if (!d->opt.simulate)
#endif
    {
        d->request = request_leds(d->opt.chip);
        if (!d->request)
            return report(d->opt.chip ? d->opt.chip : "find and request GPIO LED lines", errno);
    }

    pthread_t worker;
    int status = EXIT_FAILURE;
    bool started = false;
#ifdef BV_WAMR
    if (bv_wamr_open(BV_WASM_FILE)) {
        report("initialize WAMR", EIO);
        goto off;
    }
#endif
    if (d->request && mlockall(MCL_CURRENT | MCL_FUTURE)) {
        report("mlockall", errno);
        goto off;
    }
    d->supervisor = pthread_self();
    error = start_worker(&worker, d);
    if (error) {
        report("start worker", error);
        goto off;
    }

    started = true;
    int supervisor_error = supervise(&signals, d);
    if (!atomic_load_explicit(&d->finished, memory_order_acquire))
        pthread_cancel(worker);
    pthread_join(worker, NULL);
    if (!supervisor_error && atomic_load_explicit(&d->completed_cycle, memory_order_relaxed))
        supervisor_error = notify_status(d);
    status = supervisor_error ? report("supervise worker", supervisor_error) : EXIT_SUCCESS;
    if (d->error)
        status = report(d->failed_at, d->error);

off:;
    if (d->request) {
        const enum gpiod_line_value inactive[sizeof(offsets) / sizeof(offsets[0])] = {GPIOD_LINE_VALUE_INACTIVE};
        if (gpiod_line_request_set_values(d->request, inactive))
            status = report("turn off LEDs", errno);
        gpiod_line_request_release(d->request);
        munlockall();
    }
#ifdef BV_WAMR
    bv_wamr_close();
#endif
    if (started) {
        error = write_csv(d);
        if (error)
            status = report("export samples.csv and histogram.csv", error);
    }
    return status;
}
