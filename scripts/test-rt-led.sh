#!/bin/sh
set -eu

root=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT

if [ "${1:-}" = "--real-libs" ] && [ "$#" -eq 1 ]; then
    pkg-config --atleast-version=2.0 libgpiod
    pkg-config --max-version=2.99 libgpiod
    cflags=$(pkg-config --cflags libgpiod libsystemd)
    libs=$(pkg-config --libs libgpiod libsystemd)
    # shellcheck disable=SC2086
    gcc -std=c11 -O2 -Wall -Wextra -Werror -pthread $cflags \
        "$root/meta-beaglev-rt/recipes-core/rt-led/files/beaglev-rt-led.c" \
        $libs -o "$work/beaglev-rt-led"
    printf 'RT LED: linked with libgpiod %s and libsystemd %s\n' \
        "$(pkg-config --modversion libgpiod)" "$(pkg-config --modversion libsystemd)"
    exit 0
fi
if [ "$#" -ne 0 ]; then
    printf 'Usage: %s [--real-libs]\n' "$0" >&2
    exit 2
fi

gcc -std=c11 -O2 -Wall -Wextra -Werror -pthread -I "$root/scripts/rt-led-shim" \
    "$root/meta-beaglev-rt/recipes-core/rt-led/files/beaglev-rt-led.c" \
    "$root/scripts/rt-led-test-shim.c" \
    -Wl,--wrap=clock_gettime,--wrap=clock_nanosleep,--wrap=mlockall,--wrap=glob,--wrap=globfree \
    -Wl,--wrap=pthread_attr_setschedpolicy,--wrap=pthread_attr_setschedparam,--wrap=pthread_attr_setinheritsched \
    -Wl,--wrap=fsync \
    -o "$work/beaglev-rt-led"

python3 - "$work" <<'PY'
import csv
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

work = Path(sys.argv[1])
binary = work / "beaglev-rt-led"


def launch(name, *options, env=None, exit_code=0):
    output = work / name
    result = subprocess.run(
        [binary, "--csv-dir", output, *options], env={**os.environ, **(env or {})},
        capture_output=True, text=True, timeout=4,
    )
    assert result.returncode == exit_code, result.stderr
    return output, result.stderr


def states(log):
    return [line for line in log.splitlines() if line.startswith("LED ")]


def read_csv(directory):
    assert {p.name for p in directory.iterdir()} == {"samples.csv", "histogram.csv"}
    with (directory / "samples.csv").open() as file:
        reader = csv.DictReader(file)
        assert reader.fieldnames == ["deadline_ns", "late_ns", "work_ns", "missed"]
        rows = [tuple(map(int, row.values())) for row in reader]
    with (directory / "histogram.csv").open() as file:
        reader = csv.reader(file)
        assert next(reader) == ["bin_start_ns", "bin_end_ns", "count"]
        histogram = list(reader)
    assert len(histogram) == 101
    for i, (start, end, _) in enumerate(histogram):
        assert int(start) == i * 10000 and end == (str((i + 1) * 10000) if i < 100 else "")
    return rows, [int(row[2]) for row in histogram]


output, log = launch("default", "--iterations", "3")
assert states(log) == ["LED 1 0", "LED 0 0", "LED 1 0", "LED 0 0"], log
assert "READY=1" in log
assert log.splitlines().count("READY=1") == 1 and log.index("LED 1 0") < log.index("READY=1"), log
samples, bins = read_csv(output)
assert len(samples) == 3 and samples[0][0] > 0
start = samples[0][0]
assert samples == [(start, 25000, 4000, 0), (start + 100000000, 0, 4000, 0),
                   (start + 200000000, 0, 4000, 0)]
assert (sum(bins), bins[0], bins[2]) == (3, 2, 1)
print("RT LED: 100 ms deadlines, alternating LED0, and CSV/histogram passed")

output, log = launch("fast", "--chip", "/dev/gpiochip9", "--period-ms", "2",
                     "--threshold-ns", "1", "--iterations", "3")
assert states(log) == ["LED 1 1", "LED 0 1", "LED 1 1", "LED 0 0"], log
assert log.splitlines().count("LATCH 1") == 1, log
samples, _ = read_csv(output)
assert [b[0] - a[0] for a, b in zip(samples, samples[1:])] == [2000000, 2000000]
print("RT LED: 2 ms override, explicit chip, jitter latch, and LED-off passed")

output, log = launch("overrun", "--period-ms", "1", "--iterations", "4100",
                     env={"BV_LED_LATE_NS": "2100000"})
samples, bins = read_csv(output)
assert (len(samples), sum(bins), bins[-1]) == (4096, 4100, 1)
assert samples[-1][0] - samples[0][0] == 4095 * 1000000
output, _ = launch("missed", "--period-ms", "1", "--iterations", "2",
                   env={"BV_LED_LATE_NS": "2100000"})
samples, _ = read_csv(output)
assert samples[0][-1] == 2 and samples[1][0] - samples[0][0] == 3000000
print("RT LED: overrun skips expired deadlines; wrapped ring preserves full histogram")

output, log = launch("gpio-error", "--iterations", "1", exit_code=1, env={"BV_LED_FAIL_GPIO": "1"})
assert "toggle LED0" in log and states(log) == ["LED 0 0"], log
assert "READY=1" not in log and "WATCHDOG=1" not in log, log
samples, bins = read_csv(output)
assert not samples and sum(bins) == 0
_, log = launch("invalid", "--period-ms", "0", exit_code=2)
assert "Usage:" in log
_, log = launch("missing-chip", "--chip", "/dev/missing", exit_code=1)
assert "/dev/missing" in log
print("RT LED: invalid options, missing chip, GPIO error, and empty telemetry passed")

output, log = launch("watchdog-gpio-error", "--period-ms", "2", exit_code=1,
                     env={"BV_LED_REAL_TIME": "1", "BV_LED_FAIL_GPIO_AFTER_WATCHDOG": "1"})
before, after = log.split("GPIO failed after watchdog\n")
assert before.index("LED 1 ") < before.index("READY=1") < before.index("WATCHDOG=1"), log
assert "WATCHDOG=1" not in after and "toggle LED0" in after, log
print("RT LED: readiness follows the first successful write; watchdog stops on subsequent GPIO failure")

for chip, env in (("/dev/gpiochip1", {}), ("/dev/gpiochip9", {"BV_LED_WRONG_OFFSET": "1"})):
    output, log = launch("wrong-chip", "--chip", chip, "--iterations", "1", env=env, exit_code=1)
    assert chip in log and not states(log) and not list(output.iterdir()), log
print("RT LED: explicit chips with missing or misplaced LED lines were rejected")

output, _ = launch("export", "--iterations", "1")
previous = {p.name: p.read_bytes() for p in output.iterdir()}
for failure in ("1", "2"):
    output, log = launch("export", "--iterations", "3", env={"BV_LED_FAIL_FSYNC": failure}, exit_code=1)
    assert "export samples.csv and histogram.csv" in log
    assert {p.name: p.read_bytes() for p in output.iterdir()} == previous
output, _ = launch("export", "--iterations", "3")
samples, bins = read_csv(output)
assert len(samples) == sum(bins) == 3
print("RT LED: failure staging either CSV preserves both previous files")

for signo in (signal.SIGINT, signal.SIGTERM):
    output = work / signo.name
    trace = work / (signo.name + ".log")
    with trace.open("w") as file, subprocess.Popen(
        [binary, "--csv-dir", output, "--period-ms", "2"],
        env={**os.environ, "BV_LED_REAL_TIME": "1"}, stderr=file,
    ) as process:
        try:
            limit = time.monotonic() + 3
            while "WATCHDOG=1" not in trace.read_text():
                assert process.poll() is None and time.monotonic() < limit, trace.read_text()
                time.sleep(0.01)
            process.send_signal(signo)
            assert process.wait(timeout=3) == 0
        finally:
            if process.poll() is None:
                process.kill()
    assert states(trace.read_text())[-1] == "LED 0 0"
    samples, _ = read_csv(output)
    assert samples
print("RT LED: watchdog, SIGTERM/SIGINT cleanup, and published CSV passed")
PY
