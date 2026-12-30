#!/usr/bin/env python3
"""Generate a mksquashfs sort file from an ordered list of rootfs paths."""

import argparse
from pathlib import Path, PurePosixPath
import sys


def sort_entries(root, order):
    seen = {}
    for raw in order:
        name = raw.strip()
        if not name or name.startswith("#"):
            continue
        required = name.startswith("!")
        path = PurePosixPath(name[1:] if required else name)
        if not path.is_absolute() or len(path.parts) < 2 or ".." in path.parts:
            raise ValueError(f"expected an absolute rootfs path: {name}")
        source = root.joinpath(*path.parts[1:])
        if path in seen:
            if required and not seen[path]:
                raise ValueError(f"required read-order file is missing or unsafe: {path}")
            continue
        usable = not source.is_symlink() and source.is_file() and source.resolve().is_relative_to(root)
        seen[path] = usable
        if not usable:
            if required:
                raise ValueError(f"required read-order file is missing or unsafe: {path}")
            continue
        priority = 32768 - len(seen)
        if priority <= 0:
            raise ValueError("too many SquashFS sort paths")
        escaped = str(source).replace("\\", "\\\\").replace(" ", "\\ ").replace("\t", "\\\t")
        yield f"{escaped} {priority}\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("order", type=Path, help="absolute rootfs paths, earliest reads first; ! marks required files")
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
