#!/usr/bin/env python3
import re
import subprocess
import unicodedata
from collections import Counter
from pathlib import Path
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
SOURCE_URL = "https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/"
BUILD_RE = re.compile(r"^\s*([\w:$\{\}.-]+(?:\[[\w-]+\])?)\s*[:?+.]*=")
BUILD_FLAGS_RE = re.compile(r"(?<![\w/.-])-(?:[fDmwWO][\w=.-]+|std=[\w+.-]+|pthread)(?![\w=.+/-])")
PACKAGES_RE = re.compile(r'^\s*(?:IMAGE_INSTALL(?::[^ =]+)?|PACKAGE_INSTALL)\s*[+?:]?=\s*"([^"]*)"', re.M)
KCONFIG_RE = re.compile(r"^(?:(CONFIG_\w+)=(.+)|# (CONFIG_\w+) is not set)$")
SYSCTL_RE = re.compile(r"^-?(\w+(?:\.\w+)+)\s*=\s*(.+)$")
SYSTEMD_SECTIONS = {"Unit", "Service", "Mount", "Timer", "Slice", "Manager", "Install"}
UNIT_SUFFIXES = {".service", ".mount", ".timer", ".slice", ".socket", ".path", ".target"}
MARKDOWN_LINK_RE = re.compile(r"\]\(([^\s)]+)\)")
ATX_HEADING_RE = re.compile(r"^ {0,3}#{1,6}[ \t]+(.+?)[ \t]*#*[ \t]*$")
FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")


def tracked_sources():
    names = subprocess.check_output(
        ["git", "ls-files", "-z", "kas", "meta-beaglev-rt", "meta-beaglev-buildfix"],
        cwd=ROOT, text=True,
    )
    return [ROOT / name for name in names.split("\0") if name]


def table_rows(markdown, heading=None, *, systemd=False):
    if heading is not None:
        sections = re.split(r"^## (.+)$", markdown, flags=re.M)
        markdown = dict(zip(sections[1::2], sections[2::2])).get(heading, "")
    rows = Counter()
    for line in markdown.splitlines():
        if not line.startswith("| "):
            continue
        if systemd and (match := re.match(r"^\| `([^`]+)` \| `([^`]+)` \| 空 \|", line)):
            row = (*match.groups(), "")
        else:
            row = tuple(re.findall(r"`([^`]+)`", line))
        rows[row] += 1
    return rows


def systemd_rows(content):
    section = ""
    for line in content.splitlines():
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1]
        if section in SYSTEMD_SECTIONS and re.match(r"^\w+=", line):
            key, value = line.split("=", 1)
            yield section, key, value.replace("|", r"\|")


def heading_anchors(markdown):
    anchors = set()
    fence = None
    previous = ""
    for line in markdown.splitlines():
        if match := FENCE_RE.fullmatch(line):
            marker, suffix = match.groups()
            if fence is None:
                fence = marker
            elif marker.startswith(fence) and not suffix.strip():
                fence = None
            previous = ""
            continue
        if fence:
            continue
        if match := ATX_HEADING_RE.fullmatch(line):
            heading = match[1]
        elif previous and re.fullmatch(r" {0,3}(?:=+|-+)[ \t]*", line):
            heading = previous
        else:
            previous = line.strip() if not line.startswith(("    ", "\t")) else ""
            continue
        previous = ""
        heading = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", heading)
        heading = re.sub(r"<[^>]+>", "", heading)
        slug = "".join(
            char for char in heading.lower().replace(" ", "-")
            if char in "-_" or unicodedata.category(char)[0] in "LMN"
        )
        anchor = slug
        suffix = 1
        while anchor in anchors:
            anchor = f"{slug}-{suffix}"
            suffix += 1
        anchors.add(anchor)
    return anchors


def build_inputs(source, content):
    relative = source.relative_to(ROOT)
    if relative.parts[0] == "kas":
        if ".lock." in source.name:
            return set()
        return {match[1] for line in content.splitlines() if (match := BUILD_RE.match(line))}
    if not (
        source.name == "layer.conf" or "images" in relative.parts
        or source.name in {"linux-mchp_%.bbappend", "linux-yocto-fitimage.bbappend", "bv-ab-image.inc"}
    ):
        return set()
    variables = set()
    for line in content.splitlines():
        if line[:1].isspace() or not (match := BUILD_RE.match(line)):
            continue
        if match[1].islower() and "[" not in match[1]:
            continue
        variables.add(match[1])
    return variables


def check():
    counts = Counter()
    missing = []
    kernel = (DOCS / "kernel-configuration.md").read_text()
    boot = (DOCS / "boot-and-fit.md").read_text()
    runtime = (DOCS / "rt-and-sysctl.md").read_text()
    units = (DOCS / "systemd-units.md").read_text()
    build = "\n".join((DOCS / name).read_text() for name in (
        "build-options.md", "boot-and-fit.md", "storage-rauc.md",
    ))
    references = "\n".join(doc.read_text() for doc in DOCS.glob("*.md"))
    source_paths = {
        unquote(urlsplit(link).path.removeprefix(urlsplit(SOURCE_URL).path))
        for link in MARKDOWN_LINK_RE.findall(references) if link.startswith(SOURCE_URL)
    }
    documented_flags = set(BUILD_FLAGS_RE.findall(build))

    def require(group, label, found):
        counts[group] += 1
        if not found:
            missing.append(f"{group}: {label}")

    for source in tracked_sources():
        content = source.read_text()
        relative = source.relative_to(ROOT).as_posix()
        require("configuration files", relative,
                relative in source_paths or bool(re.search(
                    rf"(?<![\w./%-]){re.escape(relative)}(?![\w./%-])", references)))
        if source.suffix == ".cfg":
            rows = table_rows(
                boot if source.name == "bv-ab-env.cfg" else kernel,
                "U-Boot の設定断片" if source.name == "bv-ab-env.cfg" else source.name,
            )
            for line in content.splitlines():
                if match := KCONFIG_RE.fullmatch(line):
                    key, value = match[1] or match[3], match[2] or "n"
                    require("Kconfig", f"{source.name}: {key}={value}",
                            any(row[:2] == (key, value) for row in rows))
        if source.suffix == ".conf" and "rt-config" in source.parts:
            rows = table_rows(runtime, source.name)
            for line in content.splitlines():
                if match := SYSCTL_RE.fullmatch(line):
                    key, value = match.groups()
                    require("sysctl", f"{source.name}: {key}={value}", (key, value) in rows)
        if source.suffix in UNIT_SUFFIXES | {".conf"}:
            expected = Counter(systemd_rows(content))
            if expected or source.suffix in UNIT_SUFFIXES:
                require("systemd files", relative, SOURCE_URL + relative in units)
                rows = table_rows(units, source.name, systemd=True)
                for row, count in expected.items():
                    require("systemd directives", f"{source.name}: {row}",
                            sum(n for candidate, n in rows.items() if candidate[:len(row)] == row) >= count)
        for name in sorted(build_inputs(source, content)):
            require("build variables", f"{source.name}: {name}", f"`{name}`" in build)
        if source.suffix == ".bb" and "images" in source.parts:
            for package in {
                word for value in PACKAGES_RE.findall(content) for word in value.split() if word != "\\"
            }:
                require("image packages", f"{source.name}: {package}", f"`{package}`" in build)
        if source.name in {"beaglev-fire-rt.yml", "linux-mchp_%.bbappend", "beaglev-rt-led.bb"}:
            for flag in set(BUILD_FLAGS_RE.findall(content)):
                require("build flags", f"{source.name}: {flag}", flag in documented_flags)
        if source.name == "bv-rt.cfg":
            line = next(line for line in content.splitlines() if line.startswith("CONFIG_CMDLINE="))
            for arg in line.split("=", 1)[1].strip('"').split():
                require("boot arguments", arg, f"`{arg}`" in boot)
        if source.name == "bv-ab-boot.cmd":
            line = re.search(r'setenv bootargs "\$\{bv_baseargs\} (.+)"', content)
            require("boot arguments", "U-Boot bootargs assignment", line is not None)
            if line:
                for arg in line[1].split():
                    require("boot arguments", arg, f"`{arg}`" in boot)

    for doc in DOCS.rglob("*.md"):
        markdown = doc.read_text()
        for link in MARKDOWN_LINK_RE.findall(markdown):
            parsed = urlsplit(link)
            if parsed.scheme or parsed.netloc:
                if link.startswith(SOURCE_URL):
                    target = ROOT / unquote(link.removeprefix(SOURCE_URL).split("#")[0])
                    require("source links", f"{doc.name}: {link}", target.is_file())
                continue
            if not parsed.path and not parsed.fragment:
                continue
            target = (doc.parent / unquote(parsed.path)).resolve() if parsed.path else doc
            require("relative links", f"{doc.name}: {link}", target.is_relative_to(DOCS) and target.exists())
            if parsed.fragment and target.is_relative_to(DOCS) and target.suffix.lower() == ".md" and target.is_file():
                require("heading anchors", f"{doc.name}: {link}",
                        unquote(parsed.fragment) in heading_anchors(markdown if target == doc else target.read_text()))

    for group, total in sorted(counts.items()):
        print(f"{group}: {total} checked")
    for entry in missing:
        print(f"Missing or unresolved: {entry}")
    print(f"Missing entries: {len(missing)}")
    return bool(missing)


if __name__ == "__main__":
    raise SystemExit(check())
