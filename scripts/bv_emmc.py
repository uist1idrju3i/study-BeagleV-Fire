#!/usr/bin/env python3
"""Validate and write a BeagleV-Fire factory image to native eMMC."""

import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET
import zlib

MIB = 1024**2
SECTOR = 512
MIN_DISK = 15_000_000_000
MAX_DISK = 16_200_000_000
MIN_TAIL = 512 * MIB
HSS_TYPE = "21686148-6449-6e6f-744e-656564454649"
LAYOUT = (
    ("bv-boot", 4, 64), ("bv-hss", 68, 8), ("bv-env", 80, 4),
    ("bv-boot-a", 84, 64), ("bv-root-a", 148, 2048), ("bv-verity-a", 2196, 64),
    ("bv-boot-b", 2260, 64), ("bv-root-b", 2324, 2048), ("bv-verity-b", 4372, 64),
    ("bv-data", 4436, 9200),
)


def need(condition, message):
    if not condition:
        raise ValueError(message)


def run(*args, capture=False):
    result = subprocess.run(
        args, check=True, text=True, stdout=subprocess.PIPE if capture else None,
        env={**os.environ, "LC_ALL": "C"},
    )
    return result.stdout


def layout(table, disk_bytes, min_tail=0):
    need(table["label"] == "gpt" and table["unit"] == "sectors"
         and table.get("sectorsize", SECTOR) == SECTOR, "expected 512-byte GPT")
    usable_end = (table["lastlba"] + 1) * SECTOR
    need(usable_end == disk_bytes - 33 * SECTOR, "backup GPT is not at the disk end")
    partitions = table["partitions"]
    need(len(partitions) == len(LAYOUT), "wrong GPT partition count")
    for part, (name, start, size) in zip(partitions, LAYOUT):
        need((part["name"], part["start"] * SECTOR, part["size"] * SECTOR)
             == (name, start * MIB, size * MIB), f"wrong GPT extent: {name}")
        if name == "bv-hss":
            need(part["type"].lower() == HSS_TYPE, "wrong HSS partition type")
    _, start, size = LAYOUT[-1]
    end = (start + size) * MIB
    need(usable_end - end >= min_tail, "insufficient unallocated eMMC tail")
    return end, usable_end


def read_gpt(node):
    verified = run("sgdisk", "--verify", node, capture=True)
    need("No problems found." in verified, f"GPT verification failed: {node}")
    return json.loads(run("sfdisk", "--json", node, capture=True))["partitiontable"]


def verify_backup_gpt(disk, capacity):
    final = capacity // SECTOR - 1
    sector = os.pread(disk, SECTOR, final * SECTOR)
    need(len(sector) == SECTOR and sector[:8] == b"EFI PART", "backup GPT missing at final LBA")
    revision, size, checksum, reserved, current, alternate, first, last = struct.unpack_from("<4I4Q", sector, 8)
    need(revision == 0x10000 and 92 <= size <= SECTOR and reserved == 0
         and current == final and alternate == 1 and 34 <= first <= last == final - 33,
         "invalid backup GPT header geometry")
    need(zlib.crc32(sector[:16] + bytes(4) + sector[20:size]) == checksum, "backup GPT header CRC mismatch")
    entries, count, entry_size, entry_crc = struct.unpack_from("<QIII", sector, 72)
    need(entries == final - 32 and count == 128 and entry_size == 128,
         "invalid backup GPT entry geometry")
    array = os.pread(disk, count * entry_size, entries * SECTOR)
    need(len(array) == count * entry_size and zlib.crc32(array) == entry_crc, "backup GPT entry CRC mismatch")


def bmap_holes(image, bmap, size):
    contents = bmap.read_bytes()
    root = ET.fromstring(contents)
    need(root.tag == "bmap" and root.get("version", "").startswith("2.")
         and root.findtext("ChecksumType", "").strip() == "sha256", "expected SHA256 bmap v2")
    stamp = re.search(rb"<BmapFileChecksum>\s*([0-9a-f]{64})\s*</BmapFileChecksum>", contents)
    need(stamp is not None, "missing bmap checksum")
    a, b = stamp.span(1)
    need(hashlib.sha256(contents[:a] + b"0" * 64 + contents[b:]).hexdigest().encode()
         == stamp[1], "bmap checksum mismatch")
    block = int(root.findtext("BlockSize"))
    blocks = (size + block - 1) // block if block > 0 else 0
    need(SECTOR <= block <= MIB and block % SECTOR == 0 and size % SECTOR == 0
         and int(root.findtext("ImageSize")) == size
         and int(root.findtext("BlocksCount")) == blocks, "bmap image geometry mismatch")
    next_block = mapped = 0
    holes = []
    with image.open("rb") as source:
        for item in root.findall("BlockMap/Range"):
            match = re.fullmatch(r"([0-9]+)(?:-([0-9]+))?", (item.text or "").strip())
            need(match is not None, "invalid bmap range")
            start, end = int(match[1]), int(match[2] or match[1]) + 1
            need(next_block <= start < end <= blocks, "unordered or out-of-bounds bmap range")
            if start > next_block:
                holes.append((next_block * block, (start - next_block) * block))
            mapped += end - start
            next_block = end
            source.seek(start * block)
            digest = hashlib.sha256()
            remaining = min(size, end * block) - start * block
            while remaining:
                data = source.read(min(remaining, MIB))
                need(data, "short image read")
                digest.update(data)
                remaining -= len(data)
            need(digest.hexdigest() == item.get("chksum"), "image range checksum mismatch")
    need(mapped and mapped == int(root.findtext("MappedBlocksCount")), "invalid bmap block count")
    if next_block < blocks:
        holes.append((next_block * block, size - next_block * block))
    return holes


def device_tree(node):
    return json.loads(run(
        "lsblk", "--json", "--bytes", "--output",
        "NAME,PATH,MAJ:MIN,TYPE,RM,RO,SIZE,LOG-SEC,DISC-GRAN,MOUNTPOINTS",
        node, capture=True,
    ))["blockdevices"]


def target_info(tree, node, device_id, sys_block):
    need(len(tree) == 1, "cannot identify one eMMC disk")
    disk = tree[0]
    need(disk["path"] == node and disk["maj:min"] == device_id and disk["type"] == "disk"
         and disk["rm"] is False and disk["ro"] is False
         and disk["log-sec"] == SECTOR, "target must be a writable native 512-byte eMMC disk")
    size, gran = disk["size"], disk["disc-gran"]
    need(MIN_DISK <= size <= MAX_DISK, "target is not a 16 GB eMMC")
    need(gran >= SECTOR and gran % SECTOR == 0, "target does not report discard support")
    need((sys_block / disk["name"] / "device/type").read_text().strip() == "MMC",
         "target is not an eMMC")
    children = disk.get("children", [])
    need(all(entry["type"] == "part" and not entry.get("children") for entry in children),
         "target has stacked devices")
    for entry in [disk, *children]:
        need("mountpoints" in entry and not any(entry["mountpoints"] or []),
             f"target is mounted or swap is active: {entry['path']}")
        need(not any((sys_block / entry["name"] / "holders").iterdir()),
             f"target has holders: {entry['path']}")
    return size, gran


def ensure_inactive(node, rdev):
    identity = f"{os.major(rdev)}:{os.minor(rdev)}"
    need(os.stat(node).st_rdev == rdev, "target identity changed")
    return target_info(device_tree(node), node, identity, Path("/sys/class/block"))


def normalize_cid(value):
    cid = value.strip().lower()
    need(re.fullmatch(r"[0-9a-f]{32}", cid), "eMMC CID must be 32 hexadecimal digits")
    return cid


def verify_cid(rdev, expected, sys_devices=Path("/sys/dev/block")):
    expected = normalize_cid(expected)
    identity = f"{os.major(rdev)}:{os.minor(rdev)}"
    try:
        actual = normalize_cid((sys_devices / identity / "device/cid").read_text(encoding="ascii"))
    except (OSError, ValueError) as error:
        raise ValueError("cannot read a valid CID for target eMMC") from error
    need(actual == expected, "target eMMC CID mismatch")


def discard_extent(start, end, granularity):
    offset = (start + granularity - 1) // granularity * granularity
    limit = end // granularity * granularity
    need(limit > offset, "no aligned eMMC discard range")
    return offset, limit - offset


def provision(node, image, bmap, erase, cid=None):
    need(re.fullmatch(r"/dev/mmcblk[0-9]+", node), "use a whole native eMMC device (/dev/mmcblkN)")
    need(image.is_file() and bmap.is_file() and image != bmap, "image and bmap must be regular files")
    size = image.stat().st_size
    need(0 < size < MAX_DISK, "invalid Wic image size")
    image_end, _ = layout(read_gpt(str(image)), size)
    need(size < image_end + MIB, "unexpected padding after the Wic image")
    disk = os.open(node, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        st = os.fstat(disk)
        need(stat.S_ISBLK(st.st_mode), "target is not a block device")
        fcntl.flock(disk, fcntl.LOCK_EX | fcntl.LOCK_NB)
        capacity, granularity = ensure_inactive(node, st.st_rdev)
        need(capacity - 33 * SECTOR - image_end >= MIN_TAIL, "insufficient unallocated eMMC tail")
        tail = discard_extent(image_end, capacity - 33 * SECTOR, granularity)
        holes = bmap_holes(image, bmap, size)
        if erase:
            ensure_inactive(node, st.st_rdev)
        if cid is not None:
            verify_cid(st.st_rdev, cid)
        if not erase:
            print(f"Dry run: {node}; tail={capacity - 33 * SECTOR - image_end} bytes; no writes")
            return

        pinned = f"/proc/{os.getpid()}/fd/{disk}"
        # bmaptool skips unmapped sectors; discard alone need not make them read as zero.
        for offset, length in holes:
            run("blkdiscard", "--zeroout", "--offset", str(offset), "--length", str(length), pinned)
        run("bmaptool", "copy", "--bmap", str(bmap), str(image), pinned)
        ensure_inactive(node, st.st_rdev)
        run("sgdisk", "--move-second-header", pinned)
        os.fsync(disk)
        verify_backup_gpt(disk, capacity)
        layout(read_gpt(pinned), capacity, MIN_TAIL)
        ensure_inactive(node, st.st_rdev)
        run("blkdiscard", "--offset", str(tail[0]), "--length", str(tail[1]), pinned)
        os.fsync(disk)
        verify_backup_gpt(disk, capacity)
        print(f"Provisioned {node}; discarded {tail[1]} unallocated tail bytes")
    finally:
        os.close(disk)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--erase", action="store_true", help="destroy target contents; default is dry run")
    parser.add_argument("--device", required=True, help="whole native eMMC, e.g. /dev/mmcblk0")
    parser.add_argument("--image", required=True, type=Path, help="uncompressed factory .wic")
    parser.add_argument("--bmap", required=True, type=Path, help="matching .wic.bmap")
    parser.add_argument("--cid", help="verify the target eMMC's 32-hex-digit CID before provisioning")
    args = parser.parse_args()
    try:
        if args.erase:
            need(os.geteuid() == 0, "--erase requires root")
            for tool in ("bmaptool", "blkdiscard"):
                need(shutil.which(tool), f"missing host tool: {tool}")
        provision(args.device, args.image.resolve(), args.bmap.resolve(), args.erase, args.cid)
    except (OSError, ValueError, KeyError, TypeError, ET.ParseError, subprocess.CalledProcessError) as error:
        sys.exit(f"bv-emmc-provision: {error}")


if __name__ == "__main__":
    main()
