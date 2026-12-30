#!/usr/bin/env python3
"""Generate a mksquashfs sort file from an ordered list of rootfs paths."""

import argparse
from pathlib import Path, PurePosixPath
import sys


def sort_entries(root, order):
    seen = set()
    for raw in order:
        name = raw.strip()
        if not name or name.startswith("#"):
            continue
        path = PurePosixPath(name)
        if not path.is_absolute() or len(path.parts) < 2 or ".." in path.parts:
            raise ValueError(f"expected an absolute rootfs path: {name}")
        if path in seen:
            continue
        seen.add(path)
        source = root.joinpath(*path.parts[1:])
        if source.is_symlink() or not source.is_file() or not source.resolve().is_relative_to(root):
            continue
        priority = 32768 - len(seen)
        if priority <= 0:
            raise ValueError("too many SquashFS sort paths")
        escaped = str(source).replace("\\", "\\\\").replace(" ", "\\ ").replace("\t", "\\\t")
        yield f"{escaped} {priority}\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("order", type=Path, help="absolute rootfs paths, earliest reads first")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        root = args.root.resolve(strict=True)
        if not root.is_dir():
            raise ValueError("root must be a directory")
        args.output.write_text("".join(sort_entries(root, args.order.read_text().splitlines())))
    except (OSError, ValueError) as error:
        sys.exit(f"SquashFS sort: {error}")


if __name__ == "__main__":
    main()
