#!/usr/bin/env python3
"""Audit BeagleV-Fire build policy and optionally a target environment, kernel .config, or rootfs ELF files."""

import argparse
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
PRODUCT = ROOT / "kas/product/beaglev-fire-rt.yml"
FRAGMENT = ROOT / "meta-beaglev-rt/recipes-kernel/linux/files/bv-hardening.cfg"
UBOOT_APPEND = ROOT / "meta-beaglev-rt/recipes-bsp/u-boot/u-boot-mchp_%.bbappend"
UBOOT_FRAGMENT = ROOT / "meta-beaglev-rt/recipes-bsp/u-boot/files/bv-hardening.cfg"
FORTIFY = "-D_FORTIFY_SOURCE=3"
STACK_CLASH = "-fstack-clash-protection"
STACK_PROTECTOR = "-fstack-protector-strong"
FORMAT_FLAGS = ("-Wformat", "-Wformat-security", "-Werror=format-security")
FULL_RELRO = "-Wl,-z,relro,-z,now"
NOEXECSTACK = "-Wl,-z,noexecstack"
FLEX = "-fstrict-flex-arrays=3"
HARDCFR = "-fharden-control-flow-redundancy"
C_FLAGS = ("-mtune=sifive-5-series", "-ftrivial-auto-var-init=zero", FLEX)
CXX_FLAGS = ("-D_GLIBCXX_ASSERTIONS",)
COMMON_FLAGS = ("-fzero-call-used-regs=used-gpr", "-fharden-compares", "-fharden-conditional-branches",
                HARDCFR, "-fstrub=relaxed")
UBOOT_FLAGS = (
    "-mtune=sifive-5-series", "-ftrivial-auto-var-init=zero", "-fzero-call-used-regs=used-gpr",
    FLEX, "-fharden-compares", "-fharden-conditional-branches",
)
REMOVALS = {"glibc": {"CFLAGS": HARDCFR, "CXXFLAGS": HARDCFR},
            "busybox": {"CFLAGS": FLEX}, "acl": {"CFLAGS": FLEX}}
LTO_EXCLUSIONS = ("apparmor", "e2fsprogs", "mmc-utils")
ENABLED = {
    "CGROUPS", "BLK_CGROUP", "BLK_CGROUP_IOCOST", "CGROUP_PIDS", "MEMCG",
    "DEBUG_WX", "RANDOMIZE_KSTACK_OFFSET", "RANDOMIZE_KSTACK_OFFSET_DEFAULT", "VMAP_STACK",
    "KFENCE", "INIT_ON_ALLOC_DEFAULT_ON", "INIT_ON_FREE_DEFAULT_ON",
    "SECURITY", "SECURITY_YAMA", "SECURITY_DMESG_RESTRICT", "FORTIFY_SOURCE", "HARDENED_USERCOPY",
    "SLAB_FREELIST_HARDENED", "SLAB_FREELIST_RANDOM", "RANDOM_KMALLOC_CACHES", "LIST_HARDENED",
    "SECCOMP", "SECCOMP_FILTER", "STACKPROTECTOR_STRONG", "INIT_STACK_ALL_ZERO", "ZERO_CALL_USED_REGS",
}
DISABLED = {"BPF_SYSCALL", "IO_URING", "DEVMEM", "DEBUG_FS", "KPROBES", "LEGACY_PTYS",
            "KFENCE_DEFERRABLE", "KFENCE_STATIC_KEYS"}
DIAGNOSTIC_POLICY = {
    "bv-seu-sefi.cfg": dict.fromkeys((
        "RAS", "EDAC", "DEBUG_KERNEL", "SOFTLOCKUP_DETECTOR", "HARDLOCKUP_DETECTOR",
        "DETECT_HUNG_TASK", "BOOTPARAM_SOFTLOCKUP_PANIC", "BOOTPARAM_HARDLOCKUP_PANIC",
        "BOOTPARAM_HUNG_TASK_PANIC", "BUG_ON_DATA_CORRUPTION", "EDAC_SIFIVE",
        "HARDLOCKUP_DETECTOR_BUDDY", "PANIC_ON_OOPS"), "y")
    | {"DEFAULT_HUNG_TASK_TIMEOUT": "120", "PANIC_TIMEOUT": "60"},
    "bv-diagnostics.cfg": dict.fromkeys((
        "FTRACE", "TRACING", "FTRACE_SYSCALLS", "DYNAMIC_DEBUG", "PRINTK_CALLER"), "y")
    | dict.fromkeys(("FUNCTION_TRACER", "FUNCTION_GRAPH_TRACER", "STACK_TRACER",
                     "HWLAT_TRACER", "OSNOISE_TRACER"), "n"),
    "bv-ubsan.cfg": dict.fromkeys(("UBSAN", "UBSAN_BOUNDS", "UBSAN_SHIFT"), "y") | {"UBSAN_ALIGNMENT": "n", "UBSAN_TRAP": "n"},
    "bv-kdump.cfg": dict.fromkeys(("KEXEC", "CRASH_DUMP", "PROC_VMCORE", "RELOCATABLE"), "y")
    | {"KEXEC_FILE": "n"},
    "bv-emmc-io.cfg": dict.fromkeys(("BLK_DEV_THROTTLING", "BLK_CGROUP_IOPRIO",
                                   "IOSCHED_BFQ", "BFQ_GROUP_IOSCHED"), "y"),
}


def assignments(text):
    return dict(re.findall(r'^\s*(?:export )?([\w:-]+)\s*=\s*"([^"\n]*)"$', text, re.MULTILINE))


def require_flags(path, actual, required, forbidden=()):
    tokens = set(re.findall(r"[^\s'\"]+", actual))
    for flag in required:
        if flag not in tokens:
            raise ValueError(f"{path}: missing {flag}")
    for flag in forbidden:
        if flag in tokens:
            raise ValueError(f"{path}: excluded flag {flag} is enabled")


def audit_flags(path, *, resolved=False, expected_recipe=None):
    config = path.read_text()
    settings = assignments(config)
    if resolved:
        if settings.get("MACHINE") != "beaglev-fire":
            raise ValueError(f"{path}: expected a BeagleV-Fire target environment")
        recipe = settings.get("PN", "")
        if expected_recipe is not None and recipe != expected_recipe:
            raise ValueError(f"{path}: expected recipe {expected_recipe}, found {recipe or 'no PN'}")
        exclusions = REMOVALS.get(recipe, {})
        security_disabled = recipe in {"glibc", "glibc-testsuite", "gcc-runtime", "grub", "grub-efi"}
        security = tuple(
            flag for flag in (FORTIFY, STACK_CLASH, STACK_PROTECTOR, *FORMAT_FLAGS)
            if not security_disabled
            and not (flag in FORMAT_FLAGS and recipe in {"busybox", "gcc", "gn"})
            and not (flag == FORTIFY and settings.get("OPTLEVEL") == "-O0")
        )
        for variable, flags in (("CFLAGS", C_FLAGS), ("CXXFLAGS", CXX_FLAGS)):
            excluded = exclusions.get(variable)
            required = [flag for flag in (*flags, *COMMON_FLAGS, *security) if flag != excluded]
            if variable not in settings:
                raise ValueError(f"{path}: missing {variable}")
            effective = " ".join(settings.get(key, "") for key in ("TARGET_CC_ARCH", variable, "CPPFLAGS"))
            require_flags(path, effective, required, (excluded,) if excluded else ())
        linker = " ".join(settings.get(key, "") for key in ("TARGET_LDFLAGS", "LDFLAGS"))
        require_flags(path, linker, (FULL_RELRO, NOEXECSTACK))
        require_flags(path, settings.get("DISTRO_FEATURES", ""), ("lto",))
        if "ptest" in settings.get("DISTRO_FEATURES", "").split():
            raise ValueError(f"{path}: DISTRO_FEATURES must not contain ptest")
        if recipe in LTO_EXCLUSIONS and settings.get("LTO") != "":
            raise ValueError(f"{path}: LTO must be disabled for {recipe}")
        return

    require_flags(path, settings.get("lcl_maybe_fortify", ""), (FORTIFY,))
    require_flags(path, settings.get("SECURITY_STACK_PROTECTOR:append:class-target", ""), (STACK_CLASH,))
    require_flags(path, settings.get("TARGET_LDFLAGS:append:class-target", ""), (NOEXECSTACK,))
    require_flags(path, settings.get("BV_TARGET_HARDENING_FLAGS", ""), COMMON_FLAGS)
    for variable, flags in (("CFLAGS", C_FLAGS), ("CXXFLAGS", CXX_FLAGS)):
        require_flags(path, settings.get(f"TARGET_{variable}:append:class-target:riscv64", ""),
                      (*flags, "${BV_TARGET_HARDENING_FLAGS}"))
    for recipe, flags in REMOVALS.items():
        for variable, flag in flags.items():
            require_flags(path, settings.get(f"TARGET_{variable}:remove:class-target:riscv64:pn-{recipe}", ""), (flag,))
    if "require conf/distro/include/lto.inc" not in {line.strip() for line in config.splitlines()}:
        raise ValueError(f"{path}: LTO include is missing")
    require_flags(path, settings.get("DISTRO_FEATURES:append", ""), ("lto",))
    for recipe in LTO_EXCLUSIONS:
        if settings.get(f"LTO:pn-{recipe}") != "":
            raise ValueError(f"{path}: LTO must be disabled for {recipe}")


def audit_uboot(path, *, resolved=False):
    config = path.read_text()
    variable = "EXTRA_OEMAKE" if resolved else "EXTRA_OEMAKE:append:beaglev-fire"
    if resolved:
        settings = assignments(config)
        if (settings.get("PN"), settings.get("MACHINE")) != ("u-boot-mchp", "beaglev-fire"):
            raise ValueError(f"{path}: expected a BeagleV-Fire u-boot-mchp environment")
    match = re.search(rf'^(?:export )?{re.escape(variable)}\s*=\s*"(.*)"$', config, re.MULTILINE)
    args = shlex.split(match[1].replace(r'\"', '"')) if match else []
    kcflags = [arg.split("=", 1)[1] for arg in args if arg.startswith("KCFLAGS=")]
    if len(kcflags) != 1 or tuple(kcflags[0].split()) != UBOOT_FLAGS:
        raise ValueError(f"{path}: {variable} must pass the qualified U-Boot flags in one KCFLAGS assignment")
    if not resolved:
        if f"file://{UBOOT_FRAGMENT.name}" not in config:
            raise ValueError(f"{path}: missing {UBOOT_FRAGMENT.name}")
        if "CONFIG_STACKPROTECTOR=y" not in UBOOT_FRAGMENT.read_text().splitlines():
            raise ValueError(f"{UBOOT_FRAGMENT}: CONFIG_STACKPROTECTOR must be enabled")


def audit_kconfig(path, expected, *, resolved=False):
    values = {}
    for line in path.read_text().splitlines():
        if line.startswith("CONFIG_") and "=" in line:
            name, value = line[7:].split("=", 1)
        else:
            match = re.fullmatch(r"# CONFIG_(\w+) is not set", line)
            if not match:
                continue
            name, value = match[1], "n"
        values.setdefault(name, set()).add(value)
    for name, value in sorted(expected.items()):
        actual = values.get(name, {"n"} if resolved and value == "n" else set())
        if actual != {value}:
            result = ", ".join(sorted(actual)) or "missing"
            raise ValueError(f"{path}: CONFIG_{name} expected {value}, found {result}")


def elf_hardening(readelf, path):
    result = subprocess.run([readelf, "-Whld", path], capture_output=True, text=True,
                            env={**os.environ, "LC_ALL": "C"})
    kind = re.search(r"^\s*Type:\s+(\w+)", result.stdout, re.MULTILINE)
    if result.returncode or result.stderr or not kind:
        raise ValueError(result.stderr.strip() or "ELF type unavailable")
    if kind[1] not in {"EXEC", "DYN"}:
        return None
    segments = {line.split()[0]: "".join(line.split()[6:-1]) for line in result.stdout.splitlines()
                if line.split() and line.split()[0] in {"GNU_STACK", "GNU_RELRO"}}
    binding = any(
        tag == "BIND_NOW" or "NOW" in flags.split()
        for tag, flags in re.findall(r"^\s*0x[\da-f]+\s+\((FLAGS_1|FLAGS|BIND_NOW)\)[ \t]*(.*)$",
                                     result.stdout, re.MULTILINE)
    )
    missing = []
    if kind[1] == "EXEC":
        missing.append("PIE")
    if "GNU_RELRO" not in segments or not binding:
        missing.append("Full RELRO")
    if "E" in segments.get("GNU_STACK", "E"):
        missing.append("NX stack")
    return missing


def audit_elf(rootfs):
    readelf = shutil.which("readelf")
    if not readelf or not rootfs.is_dir():
        raise ValueError("--elf-dir requires readelf and a rootfs directory")
    errors = []
    audited = 0
    for directory, dirs, files in os.walk(rootfs, onerror=lambda error: errors.append(str(error))):
        dirs.sort()
        for name in sorted(files):
            path = Path(directory) / name
            if path.is_symlink() or not path.is_file():
                continue
            try:
                with path.open("rb") as stream:
                    if stream.read(4) != b"\x7fELF":
                        continue
                missing = elf_hardening(readelf, path)
                if missing is not None:
                    audited += 1
                if missing:
                    errors.append(f"{path.relative_to(rootfs)}: missing {', '.join(missing)}")
            except (OSError, ValueError) as error:
                errors.append(f"{path.relative_to(rootfs)}: {error}")
    if not audited:
        errors.append("no executable or shared-object ELF files checked")
    if errors:
        raise ValueError("\n".join(errors))
    print(f"ELF hardening: {audited} executables and shared objects passed PIE/RELRO/NX policy")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env", type=Path, help="bitbake -e output for a BeagleV-Fire target C recipe")
    parser.add_argument("--recipe-env", action="append", nargs=2, default=[], metavar=("RECIPE", "PATH"),
                        help="audit bitbake -e output and check its recipe identity; may be repeated")
    parser.add_argument("--kconfig", type=Path, help="resolved kernel .config")
    parser.add_argument("--uboot-env", type=Path, help="bitbake -e output for the BeagleV-Fire u-boot-mchp recipe")
    parser.add_argument("--uboot-config", type=Path, help="resolved U-Boot .config")
    parser.add_argument("--elf-dir", type=Path, help="unpacked target rootfs for ELF checks")
    args = parser.parse_args()
    try:
        audit_flags(PRODUCT)
        audit_uboot(UBOOT_APPEND)
        if args.uboot_env:
            audit_uboot(args.uboot_env, resolved=True)
            print("Build environment: BeagleV-Fire U-Boot KCFLAGS passed")
        if args.uboot_config:
            audit_kconfig(args.uboot_config, {"STACKPROTECTOR": "y"}, resolved=True)
            print("Resolved U-Boot config: BeagleV-Fire stack protector passed")
        expected = (dict.fromkeys(ENABLED, "y") | dict.fromkeys(DISABLED, "n")
                    | {"DEFAULT_MMAP_MIN_ADDR": "65536", "KFENCE_SAMPLE_INTERVAL": "100",
                       "KFENCE_NUM_OBJECTS": "255"})
        audit_kconfig(FRAGMENT, expected)
        append = (FRAGMENT.parent.parent / "linux-mchp_%.bbappend").read_text()
        if f"file://{FRAGMENT.name}" not in append:
            raise ValueError(f"{FRAGMENT.name}: missing from kernel recipe")
        for fragment, policy in DIAGNOSTIC_POLICY.items():
            if f"file://{fragment}" not in append:
                raise ValueError(f"{fragment}: missing from kernel recipe")
            audit_kconfig(FRAGMENT.with_name(fragment), policy)
            expected.update(policy)
        if args.env:
            audit_flags(args.env, resolved=True)
            print("Build environment: BeagleV-Fire target compiler flags passed")
        for recipe, path in args.recipe_env:
            audit_flags(Path(path), resolved=True, expected_recipe=recipe)
            print(f"Build environment: {recipe} compiler flags passed")
        if args.kconfig:
            audit_kconfig(args.kconfig, expected, resolved=True)
            print("Resolved Kconfig: BeagleV-Fire kernel hardening passed")
        if args.elf_dir:
            audit_elf(args.elf_dir)
    except (OSError, ValueError) as error:
        sys.exit(f"Build hardening: {error}")
    print("Static hardening: BeagleV-Fire product compiler and kernel policy passed")


if __name__ == "__main__":
    main()
