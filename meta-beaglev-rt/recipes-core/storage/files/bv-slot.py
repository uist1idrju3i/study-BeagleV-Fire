#!/usr/bin/env python3

import ctypes
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory


BLOCK_SIZE = 4096
HASH_SIZE = 64 * 1024**2
ROOT_SIZE = 2048 * 1024**2


def publish(stage, destination):
    if not destination.exists():
        stage.rename(destination)
        return
    # Swap the two directories in one operation; cleanup removes the old set.
    rename = ctypes.CDLL(None, use_errno=True).renameat2
    rename.argtypes = (ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint)
    at_fdcwd, rename_exchange = -100, 2
    if rename(at_fdcwd, os.fsencode(stage), at_fdcwd, os.fsencode(destination), rename_exchange):
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error), destination)


def build_slot(squashfs, fit, destination):
    with TemporaryDirectory(prefix=f".{destination.name}-", dir=destination.parent.parent) as temporary:
        stage = Path(temporary) / "slot"
        stage.mkdir()
        root, verity, boot = (stage / name for name in ("rootfs.img", "verity.img", "boot.img"))
        shutil.copyfile(squashfs, root)
        fec_offset = (root.stat().st_size + BLOCK_SIZE - 1) // BLOCK_SIZE * BLOCK_SIZE
        if not 0 < fec_offset < ROOT_SIZE:
            raise ValueError("SquashFS leaves no room for FEC")
        salt = hashlib.sha256()
        with root.open("r+b") as stream:
            stream.truncate(fec_offset)
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                salt.update(chunk)
        with verity.open("wb") as stream:
            stream.truncate(HASH_SIZE)
        options = [
            "--hash=sha256", f"--data-block-size={BLOCK_SIZE}", f"--hash-block-size={BLOCK_SIZE}",
            f"--fec-device={root}", f"--fec-offset={fec_offset}", "--fec-roots=24",
        ]
        env = {**os.environ, "LC_ALL": "C"}
        formatted = subprocess.check_output(
            ["veritysetup", "format", f"--salt={salt.hexdigest()}", *options, root, verity],
            text=True, env=env,
        )
        if root.stat().st_size > ROOT_SIZE or verity.stat().st_size != HASH_SIZE:
            raise ValueError("SquashFS, FEC or verity tree exceeds its slot")
        digest = re.search(r"^Root hash:\s+([0-9a-f]{64})$", formatted, re.MULTILINE)
        if not digest:
            raise ValueError("Invalid verity root hash")
        digest = digest[1]
        subprocess.run(["veritysetup", "verify", *options, root, verity, digest], check=True, env=env)
        shutil.copyfile(fit, boot)
        subprocess.run(["fdtput", "-t", "s", boot, "/", "bv,root-hash", digest], check=True)
        if boot.stat().st_size > HASH_SIZE:
            raise ValueError("FIT exceeds its slot")
        publish(stage, destination)


if __name__ == "__main__":
    build_slot(*map(Path, sys.argv[1:]))
