#!/usr/bin/env python3

import argparse
from pathlib import Path
import re
import sys


ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
KERNEL = re.compile(
    r"^\s*(?:<(\d+)>\s*)?(?:\[\s*\d+\.\d+\s*\](?:\s*\[\s*[TC]\d+\])?\s*)?(?:kernel:\s*)?"
    r"(?:<(\d+)>\s*)?(.*)$", re.I,
)
KERNEL_WARNING = re.compile(r"^(?:warn(?:ing)?|err(?:or)?|BUG|Oops|Kernel panic)\b", re.I)
BOOT_START = re.compile(r"^(?:Linux version|Booting Linux|OpenSBI)\b", re.I)
CYCLE = re.compile(r"ordering cycle|cyclic ordering dependency|transaction order is cyclic", re.I)
FAILED_UNIT = re.compile(
    r"\[\s*FAILED\s*\]|systemd\[\d+\]:.*(?:Failed to (?:start|mount)|"
    r"\S+\.(?:service|mount|socket|device|target): Failed with result)", re.I,
)
RAUC = re.compile(r"\bBV_RAUC_MARK_GOOD result=(ok|failed)\b")
PROBES = ("ssh", "root-verity", "btrfs", "core-services", "rauc")
PROBE = re.compile(r"BV_ACTIVE_PROBE check=([a-z-]+) result=(ok|failed)")


def inspect_log(content, require_active_probes=False):
    issues = []
    confirmed = False
    boot_line = 0
    probes = {}
    for number, raw in enumerate(content.splitlines(), 1):
        line = ANSI.sub("", raw).strip()
        if not line:
            continue
        priority, inner_priority, message = KERNEL.fullmatch(line).groups()
        if BOOT_START.match(message):
            confirmed = False
            boot_line = number
            probes.clear()
        if require_active_probes and (probe := PROBE.fullmatch(message)) and probe[1] in PROBES:
            previous = probes.get(probe[1])
            if previous is None or previous[1] == "ok":
                probes[probe[1]] = (number, probe[2])
        result = RAUC.search(line)
        if result:
            confirmed |= result[1] == "ok"
            if result[1] == "failed":
                issues.append((number, "RAUC health check failed", line))
        if CYCLE.search(line):
            issues.append((number, "systemd ordering cycle", line))
        if FAILED_UNIT.search(line):
            issues.append((number, "failed unit", line))
        severity = priority or inner_priority
        if (severity is not None and int(severity) % 8 <= 4) or (
            (line.startswith("[") or line.lower().startswith("kernel:")) and KERNEL_WARNING.match(message)
        ):
            issues.append((number, "kernel error or warning", line))
    if not confirmed:
        issues.append((boot_line, "RAUC mark-good not confirmed", ""))
    if require_active_probes:
        for name in PROBES:
            if name not in probes:
                issues.append((boot_line, f"missing active probe: {name}", ""))
            elif probes[name][1] == "failed":
                issues.append((probes[name][0], f"active probe failed: {name}", ""))
    return issues


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check a QEMU or serial boot log")
    parser.add_argument("log", type=Path)
    parser.add_argument("--require-active-probes", action="store_true",
                        help="require 'BV_ACTIVE_PROBE check=NAME result=ok' markers in the latest boot: "
                             + ", ".join(PROBES))
    args = parser.parse_args(argv)
    try:
        issues = inspect_log(args.log.read_text(errors="replace"), args.require_active_probes)
    except OSError as error:
        print(f"QEMU boot log: {error}", file=sys.stderr)
        return 2
    for line, issue, detail in issues:
        print(f"QEMU boot log:{line}: {issue}{': ' + detail if detail else ''}", file=sys.stderr)
    if issues:
        return 1
    print("QEMU boot log: no kernel warnings or failed units; RAUC mark-good confirmed")
    if args.require_active_probes:
        print("QEMU boot log: SSH, root verity, Btrfs, core services and RAUC active probes passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
