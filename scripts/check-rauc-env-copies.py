#!/usr/bin/env python3
"""Inspect the two redundant U-Boot environments in a bv-env partition."""

import argparse
import json
from pathlib import Path
import sys
import zlib


CONFIG = (Path(__file__).resolve().parents[1] /
          "meta-beaglev-rt/recipes-core/rauc/files/fw_env.config")
PARTITION = "/dev/disk/by-partlabel/bv-env"
HEADER_SIZE = 5


def geometry(config):
    entries = [line.split("#", 1)[0].split() for line in config.read_text().splitlines()]
    entries = [entry for entry in entries if entry]
    if len(entries) != 2 or any(len(entry) != 3 or entry[0] != PARTITION for entry in entries):
        raise ValueError("fw_env.config must specify exactly two copies in bv-env")
    regions = tuple((int(offset, 0), int(size, 0)) for _, offset, size in entries)
    (first, size), (second, redundant_size) = sorted(regions)
    if first < 0 or size <= HEADER_SIZE or size != redundant_size or first + size > second:
        raise ValueError("invalid or overlapping redundant environment regions")
    return regions


def read_copy(source, offset, size):
    source.seek(offset)
    region = source.read(size)
    if len(region) != size:
        raise ValueError(f"short read for environment copy at offset {offset:#x}")
    expected = int.from_bytes(region[:4], "little")
    actual = zlib.crc32(region[HEADER_SIZE:])
    return {"offset": offset, "flag": region[4], "crc_ok": expected == actual}


def active_copy(copies):
    primary, redundant = copies
    if not primary["crc_ok"]:
        return 1 if redundant["crc_ok"] else None
    if not redundant["crc_ok"]:
        return 0
    first, second = primary["flag"], redundant["flag"]
    if {first, second} == {0, 255}:
        return 0 if first == 0 else 1
    return 0 if first >= second else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("partition", nargs="?", type=Path, default=Path(PARTITION),
                        help="bv-env partition device or raw partition image (not a whole-disk image)")
    parser.add_argument("--config", type=Path, default=CONFIG, help="path to fw_env.config")
    args = parser.parse_args()
    try:
        regions = geometry(args.config)
        with args.partition.open("rb") as source:
            copies = [read_copy(source, *region) for region in regions]
    except (OSError, ValueError) as error:
        print(f"Environment read error: {error}", file=sys.stderr)
        return 2
    active = active_copy(copies)
    print(json.dumps({"active_copy": active, "copies": copies}))
    if active is None:
        print("No CRC-valid environment copy", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
