#!/usr/bin/env python3

from configparser import ConfigParser
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent.parent
LAYER = ROOT / "meta-beaglev-rt"
KERNEL = LAYER / "recipes-kernel/linux/files"
NETWORK = LAYER / "recipes-core/network/files"
RT = LAYER / "recipes-core/rt-config/files"
LED = LAYER / "recipes-core/rt-led/files"
RAUC = LAYER / "recipes-core/rauc/files"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def contains(path, *lines):
    present = {line.strip() for line in path.read_text().splitlines()}
    for line in lines:
        require(line in present, f"{path.name}: missing {line!r}")


def read_ini(path):
    config = ConfigParser(interpolation=None)
    with path.open() as source:
        config.read_file(source)
    return config


def check_led_comparisons():
    recipes = LED.parent
    variants = ("c", "rust", "wasmi", "wamr")
    names = [f"beaglev-rt-led-unpinned-{v}" for v in variants]
    contains(recipes / "rt-led-comparison-units.inc", 'RDEPENDS:${PN} += "beaglev-rt-led"',
             "-e '/^CPUAffinity=/a AllowedCPUs=0-2' \\")
    for recipe, selected in (("beaglev-rt-led-comparison", (0, 3)),
                             ("beaglev-rt-led-rust", (1, 2))):
        contains(recipes / f"{recipe}.bb", "require rt-led-comparison-units.inc",
                 'RDEPENDS:${PN} += "beaglev-rt-led-wasm"')
        contains(LAYER / "recipes-core/images/beaglev-rt-image.bb", recipe + " \\")
    contains(LED / "CMakeLists.txt", "comparison(c 2 P8_PIN5_USER_LED_2)",
             "comparison(wamr 5 P8_PIN8_USER_LED_5)", "set(WAMR_BUILD_AOT 0)",
             "set(WAMR_BUILD_JIT 0)", "set(WAMR_BUILD_FAST_JIT 0)")
    contains(LED / "rt-led-rust.rs",
             'const LINE: (u32, &std::ffi::CStr) = (3, c"P8_PIN6_USER_LED_3");',
             'const LINE: (u32, &std::ffi::CStr) = (4, c"P8_PIN7_USER_LED_4");')

    wamr_worker = (recipes / "files/beaglev-rt-led.c").read_text().split('static void *run_wamr_leds', 1)[1]
    wamr_worker = wamr_worker.split('#endif', 1)[0]
    require("pthread_cleanup_push" not in wamr_worker and 'bv_wamr_leave(NULL);' in wamr_worker,
            "WAMR worker: avoid pthread cleanup frames unsupported by control-flow hardening")
    contains(LAYER / "recipes-core/apparmor/beaglev-rt-apparmor.bb",
             'comparisons="' + " ".join(names) + '"')

    comparison = (recipes / "beaglev-rt-led-comparison.bb").read_text()
    require("file://wasm-micro-runtime" in comparison,
            "WAMR: recipe must use the vendored submodule")
    require("codeload.github.com" not in comparison,
            "WAMR: generated codeload archives are not stable build inputs")
    require("-DWAMR_ROOT_DIR=${S}/wasm-micro-runtime" in comparison,
            "WAMR: CMake must use the unpacked vendored source")
    require("python do_fetch:prepend()" in comparison and "ls-files" in comparison and "rev-parse" in comparison,
            "WAMR: fetch must compare the submodule checkout with the pinned gitlink")
    require("${THISDIR}/../../../.git/index:True" in comparison,
            "WAMR: gitlink changes must retrigger fetch validation")
    link = LED / "wasm-micro-runtime"
    require(link.is_symlink() and str(link.readlink()) == "../../../../vendor/wasm-micro-runtime",
            "WAMR: recipe symlink must select vendor/wasm-micro-runtime")
    require((ROOT / "vendor/wasm-micro-runtime/LICENSE").is_file(),
            "WAMR: initialize vendor/wasm-micro-runtime before building")
    modules = (ROOT / ".gitmodules").read_text()
    require('branch = release/2.4.x' in modules and 'shallow = true' in modules,
            "WAMR: submodule must track the upstream 2.4 maintenance branch shallowly")
    dependabot = (ROOT / ".github/dependabot.yml").read_text()
    require('package-ecosystem: "gitsubmodule"' in dependabot,
            "WAMR: Dependabot must monitor git submodules")


def check_cpu_and_kernel():
    contains(
        KERNEL / "bv-rt.cfg",
        *("CONFIG_" + symbol + "=y" for symbol in (
            "EXPERT", "PREEMPT_RT", "HIGH_RES_TIMERS", "NO_HZ_FULL", "HZ_250",
            "RCU_NOCB_CPU", "CPUSETS", "GPIO_CDEV", "GPIO_POLARFIRE_SOC",
            "MPFS_WATCHDOG", "RTC_CLASS", "RTC_DRV_POLARFIRE_SOC", "RTC_HCTOSYS",
            "RTC_SYSTOHC", "CPU_FREQ_DEFAULT_GOV_PERFORMANCE", "CMDLINE_EXTEND",
        )),
        'CONFIG_RTC_HCTOSYS_DEVICE="rtc0"', "CONFIG_HZ=250",
        'CONFIG_CMDLINE="isolcpus=domain,managed_irq,3 irqaffinity=0-2 nohz_full=3 '
        'rcu_nocbs=3 workqueue.unbound_cpus=0-2 reboot=panic_warm trace_buf_size=64K"',
        *("# CONFIG_" + symbol + " is not set" for symbol in (
            "CPU_IDLE", "SCHEDSTATS", "PROVE_LOCKING", "LOCK_STAT",
            "DEBUG_PREEMPT", "DEBUG_ATOMIC_SLEEP",
        )),
    )
    contains(
        KERNEL / "bv-peripherals.cfg",
        *("CONFIG_" + symbol + "=y" for symbol in (
            "MMC_SPI", "SPI_MICROCHIP_CORE_SPI", "SPI_MICROCHIP_CORE_QSPI",
            "MTD_SPI_NOR", "EEPROM_AT24", "IIO", "MCP3564", "PCI", "PCI_MSI",
            "PCIE_MICROCHIP_HOST", "UIO", "UIO_PDRV_GENIRQ",
            "MEDIA_SUPPORT", "IPV6",
        )),
    )
    contains(KERNEL / "bv-hardening.cfg", "CONFIG_NF_TABLES_INET=y", "CONFIG_NFT_CT=y")
    for fragment in KERNEL.glob("*.cfg"):
        contents = fragment.read_text().splitlines()
        require("# CONFIG_IPV6 is not set" not in contents and "CONFIG_IPV6=n" not in contents,
                f"{fragment.name}: IPv6 is disabled")

    for name, cpus in (("20-housekeeping.conf", "0-2"), ("rt.slice", "0-3")):
        require(read_ini(RT / name)["Slice"]["AllowedCPUs"] == cpus, f"{name}: wrong CPU set")
    contains(RT / "rt.slice", "CPUWeight=10000", "IOWeight=10000", "MemorySwapMax=0")
    contains(RT / "system-bvmaintenance.slice", "AllowedCPUs=0-1", "CPUWeight=1", "IOWeight=1")
    led = LED / "beaglev-rt-led.service"
    contains(led, "Slice=rt.slice", "CPUAffinity=0-2",
             "CPUWeight=10000", "IOWeight=10000", "Nice=-20", "IOSchedulingClass=realtime",
             "IOSchedulingPriority=0", "OOMScoreAdjust=-1000", "MemorySwapMax=0",
             "User=beaglev-rt-led", "Group=beaglev-rt-led", "DevicePolicy=closed",
             "DeviceAllow=/dev/bv_rt_led_gpio rw", "BindsTo=dev-bv_rt_led_gpio.device",
             "After=dev-bv_rt_led_gpio.device",
             "ExecStart=@BINDIR@/beaglev-rt-led --chip /dev/bv_rt_led_gpio",
             "CapabilityBoundingSet=CAP_SYS_NICE CAP_IPC_LOCK",
             "AmbientCapabilities=CAP_SYS_NICE CAP_IPC_LOCK",
             "NoNewPrivileges=yes", "ProtectKernelTunables=yes", "RestrictAddressFamilies=AF_UNIX",
             "MemoryDenyWriteExecute=yes")
    require("[Install]" not in led.read_text(), "RT LED: device activation must not start before the GPIO controller")
    for path in (led, NETWORK / "irqbalance.service", NETWORK / "10-bv-ssh-hostkeys.conf",
                 NETWORK / "20-bv-unbound.conf", NETWORK / "20-bv-no-chroot.conf",
                 RAUC / "10-bv-data.conf"):
        daemon = read_ini(path)
        require(daemon["Unit"]["StartLimitIntervalSec"] == "60s"
                and daemon["Unit"].getint("StartLimitBurst") == 3
                and daemon["Service"]["Restart"] == "on-failure"
                and daemon["Service"]["RestartSec"] == "5s",
                f"{path.name}: retry failures without an unlimited restart loop")
    gpio = (LED / "70-bv-rt-led-gpio.rules").read_text()
    require(all(term in gpio for term in ('KERNELS=="20122000.gpio"', 'GROUP="beaglev-rt-led"',
                                          'MODE="0660"', 'SYMLINK+="bv_rt_led_gpio"',
                                          'ENV{SYSTEMD_ALIAS}="/dev/bv_rt_led_gpio"',
                                          'ENV{SYSTEMD_WANTS}+="beaglev-rt-led.service"')),
            "RT LED: GPIO group, device alias and service activation must apply only to the LED controller")
    activation_rules = {
        "71-bv-rt-led-comparison.rules": ("beaglev-rt-led-unpinned-c.service", "beaglev-rt-led-unpinned-wamr.service"),
        "72-bv-rt-led-rust.rules": ("beaglev-rt-led-unpinned-rust.service", "beaglev-rt-led-unpinned-wasmi.service"),
    }
    for name, services in activation_rules.items():
        rule = (LED / name).read_text()
        require('KERNELS=="20122000.gpio"' in rule and 'TAG+="systemd"' in rule
                and all(service in rule for service in services),
                f"{name}: comparison services must be activated by the LED GPIO device")
    packaged_units = {
        "beaglev-rt-led.bb": ("beaglev-rt-led.service",),
        "beaglev-rt-led-comparison.bb": ("beaglev-rt-led-unpinned-c.service", "beaglev-rt-led-unpinned-wamr.service"),
        "beaglev-rt-led-rust.bb": ("beaglev-rt-led-unpinned-rust.service", "beaglev-rt-led-unpinned-wasmi.service"),
    }
    for recipe, units in packaged_units.items():
        text = (LED.parent / recipe).read_text()
        require("SYSTEMD_SERVICE" not in text,
                f"{recipe}: RT LED units must be device-activated rather than boot-enabled")
        require(all(unit in text for unit in units),
                f"{recipe}: device-activated units must still be packaged")
    mark_good = (RAUC / "bv-rauc-mark-good.service").read_text()
    require("beaglev-rt-led.service" not in mark_good,
            "RAUC health must not pull the RT LED service into the boot transaction")
    mark_good_script = (RAUC / "bv-rauc-mark-good").read_text()
    require(mark_good_script.count('systemctl is-active --quiet "$service"') == 2,
            "RAUC health must recheck required services after waiting for the RT LED")
    check_led_comparisons()
    contains(RT / "10-bv-watchdog.conf", "WatchdogDevice=/dev/watchdog0",
             "RuntimeWatchdogSec=15s", "RebootWatchdogSec=25s",
             *(f"Default{resource}Accounting=yes" for resource in ("CPU", "IO", "Memory", "Tasks")))
    contains(RT / "90-bv-hardening.conf", "vm.stat_interval = 120", "kernel.randomize_va_space = 2",
             "kernel.watchdog_cpumask = 0-2", "kernel.softlockup_panic = 1",
             "kernel.hardlockup_panic = 1", "kernel.hung_task_panic = 1",
             "kernel.hung_task_timeout_secs = 120", "kernel.panic = 60", "vm.panic_on_oom = 0",
             "fs.protected_hardlinks = 1", "fs.protected_symlinks = 1",
             "fs.protected_fifos = 2", "fs.protected_regular = 2", "fs.suid_dumpable = 0")
    contains(RT / "90-bv-hardening.conf",
             *("net.ipv4.conf." + scope + ".accept_source_route = 0" for scope in ("all", "default", "*")),
             *("net.ipv6.conf." + scope + ".accept_redirects = 0" for scope in ("all", "default")))
    contains(RT / "91-bv-memory.conf", "vm.swappiness = 10", "vm.dirty_ratio = 10",
             "vm.dirty_background_ratio = 5")
    contains(KERNEL / "bv-apparmor.cfg", "CONFIG_SECURITY_APPARMOR=y",
             'CONFIG_LSM="yama,apparmor"')
    contains(RT / "91-bv-rt.conf", "kernel.sched_rt_runtime_us = -1")
    contains(RT / "20-bv-irqbalance.conf", "Environment=IRQBALANCE_BANNED_CPULIST=2,3", "CPUAffinity=0-1")


def check_network():
    link = read_ini(NETWORK / "10-bv-ethernet.link")
    require(link["Match"]["Driver"] == "macb" and link["Match"]["Type"] == "ether"
            and link["Link"]["RxBufferSize"] == "8192" and link["Link"]["TxBufferSize"] == "4096",
            "networkd: MACB rings must request RX 8192 and TX 4096")
    net = read_ini(NETWORK / "10-bv-ethernet.network")
    require(net["Match"]["Driver"] == "macb", "networkd: expected MACB driver")
    require(net["Network"]["DHCP"] == "yes" and net["Network"].getboolean("IPv6AcceptRA"),
            "networkd: DHCP or IPv6 RA is disabled")
    for section in ("DHCPv4", "DHCPv6", "IPv6AcceptRA"):
        require(not net[section].getboolean("UseDNS"), f"{section}: peer DNS is enabled")
        if section.startswith("DHCP"):
            require(not net[section].getboolean("UseNTP"), f"{section}: peer NTP is enabled")

    contains(
        NETWORK / "unbound.conf",
        "interface: 127.0.0.1", "interface: ::1", "name: \".\"",
        "forward-first: no", "forward-tls-upstream: yes", "harden-dnssec-stripped: yes",
        'tls-cert-bundle: "/etc/ssl/certs/ca-certificates.crt"',
    )
    unbound = (NETWORK / "unbound.conf").read_text().splitlines()
    require({line.strip() for line in unbound if line.lstrip().startswith("interface:")} ==
            {"interface: 127.0.0.1", "interface: ::1"}, "Unbound: non-loopback listener")
    expected = {
        f"forward-addr: {ip}@853#{host}"
        for host, ips in (
            ("security.cloudflare-dns.com",
             ("1.1.1.2", "1.0.0.2", "2606:4700:4700::1112", "2606:4700:4700::1002")),
            ("dns.quad9.net", ("9.9.9.9", "149.112.112.112", "2620:fe::fe")),
        )
        for ip in ips
    }
    require({line.strip() for line in unbound if line.lstrip().startswith("forward-addr:")} == expected,
            "Unbound: unexpected DoT forwarder")
    require(sum(line.lstrip().startswith("trust-anchor:") for line in unbound) >= 1,
            "Unbound: DNSSEC trust anchor is missing")
    contains(NETWORK / "90-bv-resolved.conf", "DNS=127.0.0.1 ::1", "FallbackDNS=")

    chrony = [line.split() for line in (NETWORK / "chrony.conf").read_text().splitlines()
              if line.strip() and not line.lstrip().startswith("#")]
    sources = [line for line in chrony if line[0] in ("server", "pool", "peer")]
    require(
        len(sources) == 4 and all(line[0] == "server" and "nts" in line[2:] for line in sources)
        and {line[1] for line in sources} ==
        {"time.cloudflare.com", "nts.netnod.se", "ptbtime1.ptb.de", "ntppool1.time.nl"},
        "chrony: missing NTS source or unexpected fallback",
    )
    require(["minsources", "3"] in chrony and ["port", "0"] in chrony
            and all(line[0] not in ("include", "confdir", "sourcedir", "nocerttimecheck") for line in chrony),
            "chrony: expected quorum 3, client-only operation and certificate time checks")

    firewall = NETWORK / "bv-firewall.nft"
    contains(
        firewall, "table inet bv_firewall {",
        *(f"type filter hook {hook} priority filter; policy drop;" for hook in ("input", "forward", "output")),
        "icmp type { 3, 11, 12 } accept", "icmpv6 type { 1, 2, 3, 4 } accept",
        "ip6 hoplimit 255 icmpv6 type { 133, 134, 135, 136 } accept",
        "ip6 hoplimit 1 icmpv6 type { mld-listener-query, mld-listener-report, mld-listener-done, mld2-listener-report } accept",
        "meta nfproto ipv4 udp sport 67 udp dport 68 accept", "meta nfproto ipv4 udp sport 68 udp dport 67 accept",
        "meta nfproto ipv6 udp sport 547 udp dport 546 accept",
        "meta nfproto ipv6 udp sport 546 udp dport 547 accept",
        "tcp dport { 443, 853, 4460 } accept", "udp dport 123 accept", "udp dport 53 drop", "tcp dport 53 drop",
    )
    output = firewall.read_text().split("chain output {", 1)[1]
    incoming = firewall.read_text().split("chain input {", 1)[1].split("chain forward", 1)[0]
    ssh_rules = [line.strip() for line in incoming.splitlines() if "tcp dport 22" in line]
    require(ssh_rules == [
        "tcp dport 22 ct state new update @ssh_v4 { ip saddr limit rate 6/minute burst 10 packets } accept",
        "tcp dport 22 ct state new update @ssh_v6 { ip6 saddr limit rate 6/minute burst 10 packets } accept",
        "tcp dport 22 counter drop",
    ], "nftables: expected per-source SSH limits for both address families")
    require(all("mld2-listener-report } accept" in chain.split("ct state invalid drop", 1)[0]
                for chain in (incoming, output)), "nftables: allow MLD before conntrack drops in both directions")
    require(output.index("tcp dport 53 drop") < output.index("ct state established,related accept")
            and output.index("udp dport 53 drop") < output.index("ct state established,related accept"),
            "nftables: plaintext DNS must be dropped before accepting established traffic")

    ssh = NETWORK / "90-bv-hardening.conf"
    contains(
        ssh, "AllowUsers beagle-admin", "PermitRootLogin no", "PasswordAuthentication no",
        "KbdInteractiveAuthentication no", "PubkeyAuthentication yes", "AuthenticationMethods publickey",
        "HostKeyAlgorithms ecdsa-sha2-nistp521", "PubkeyAcceptedAlgorithms ecdsa-sha2-nistp521",
        "Ciphers chacha20-poly1305@openssh.com,aes256-gcm@openssh.com,aes256-ctr",
        "MACs hmac-sha2-512-etm@openssh.com",
        "KexAlgorithms mlkem768x25519-sha256,sntrup761x25519-sha512,sntrup761x25519-sha512@openssh.com",
        "DisableForwarding yes", "AllowTcpForwarding no", "AllowAgentForwarding no",
        "X11Forwarding no", "PermitTunnel no", "PermitUserEnvironment no", "PermitEmptyPasswords no",
        "LoginGraceTime 20", "MaxAuthTries 3", "MaxStartups 10:30:100",
        "PerSourceMaxStartups 3", "PerSourceNetBlockSize 32:128", "Subsystem sftp internal-sftp",
    )
    require("ed25519" not in ssh.read_text().lower(), "sshd: Ed25519 is enabled")
    openssh = NETWORK.parent / "openssh_%.bbappend"
    contains(LAYER.parent / "kas/product/beaglev-fire-rt.yml",
             'PACKAGECONFIG:pn-openssh = "systemd-sshd-service-mode hostkey-ecdsa"')
    contains(NETWORK.parent / "beaglev-network.bb", "for unit in systemd-networkd.service sshd.service; do")
    contains(openssh,
             'OPENSSH_HOST_KEY_DIR_READONLY_CONFIG = "/data/ssh"',
             "sed -i 's|^ExecStart=-|ExecStart=|' ${D}${systemd_system_unitdir}/sshd.service",
             '${D}${systemd_system_unitdir}/sshdgenkeys.service.d/10-bv-ssh-data.conf',
             '${D}${systemd_system_unitdir}/sshd.service.d/10-bv-ssh-hostkeys.conf')
    keygen = read_ini(NETWORK / "10-bv-ssh-data.conf")
    require(keygen["Unit"]["Requires"] == keygen["Unit"]["After"] == "data.mount"
            and keygen["Service"]["UMask"] == "0077",
            "sshd: key generation must follow the data mount")
    connection = read_ini(NETWORK / "10-bv-ssh-hostkeys.conf")["Unit"]
    require(connection["Requires"] == connection["After"] == "sshdgenkeys.service",
            "sshd: the service must wait for successful host key generation")
    for name in ("20-bv-unbound.conf", "20-bv-no-chroot.conf"):
        require(read_ini(NETWORK / name)["Service"]["OOMPolicy"] == "kill",
                f"{name}: isolate an OOM failure to the service")

    drops = read_ini(NETWORK / "bv-network-drops.service")
    require(set(drops["Unit"]["After"].split())
            == {"systemd-networkd.service", "multi-user.target", "bv-network-drops-policy.service"}
            and drops["Service"]["RuntimeDirectoryPreserve"] == "yes",
            "network drops: sample after normal boot and preserve the previous counters")
    contains(NETWORK / "bv-network-drops.service",
             "Slice=system-bvmaintenance.slice", "CPUAffinity=0 1",
             "CPUWeight=1", "CPUSchedulingPolicy=batch", "Nice=19", "IOSchedulingPriority=7",
             "IOSchedulingClass=best-effort", "IOWeight=1", "MemoryHigh=16M", "MemoryMax=32M",
             "TasksMax=16", "ProtectSystem=strict", "RuntimeDirectory=beaglev-network-drops",
             "PrivateIPC=yes", "RestrictRealtime=yes",
             "Requires=bv-network-drops-policy.service", "AppArmorProfile=bv-network-drops",
             "ExecStart=@BINDIR@/busybox.nosuid sh @LIBEXECDIR@/bv-network-drops /sys /proc/net/snmp /proc/net/snmp6 ${RUNTIME_DIRECTORY}/counters")
    contains(NETWORK / "bv-network-drops-policy.service", "Requires=apparmor.service",
             "After=apparmor.service", "RemainAfterExit=yes",
             "ExecStart=@BASE_SBINDIR@/apparmor_parser --replace --skip-cache "
             "@DATADIR@/beaglev-network/bv-network-drops.apparmor")
    contains(NETWORK / "bv-network-drops.apparmor", "@{PROC}/net/{snmp,snmp6} r,",
             "@{PROC}/@{pid}/net/{snmp,snmp6} r,",
             "owner /run/beaglev-network-drops/counters rw,",
             "owner /run/beaglev-network-drops/counters.?????? rw,")
    contains(NETWORK / "bv-firewall.service",
             "PrivateDevices=yes", "ProtectKernelTunables=yes", "ProtectKernelModules=yes",
             "CapabilityBoundingSet=CAP_NET_ADMIN", "RestrictAddressFamilies=AF_NETLINK AF_UNIX")
    timer = read_ini(NETWORK / "bv-network-drops.timer")
    require(timer["Timer"]["OnBootSec"] == timer["Timer"]["OnUnitInactiveSec"] == "1min"
            and timer["Install"]["WantedBy"] == "timers.target",
            "network drops: use the one-minute timer without directly enabling the service")


def check_irq():
    mac = "20110000.ethernet"
    script = NETWORK / "bv-ethernet-irq"
    with TemporaryDirectory() as fixture:
        root = Path(fixture)
        sysfs, proc = root / "sys", root / "proc/irq"
        interrupts = sysfs / "bus/platform/devices" / mac / "of_node/interrupts"
        interrupts.parent.mkdir(parents=True)
        command = [script, "pin", mac, sysfs, proc]

        result = run(command, capture_output=True, text=True)
        require(result.returncode == 1 and "cannot read MAC" in result.stderr,
                "IRQ helper: missing device tree property must fail")

        interrupts.write_bytes(b"".join(number.to_bytes(4, "big") for number in (64, 65, 66)))
        for irq, line, chip, actions in (
            (14, 64, "SiFive PLIC", "eth0"),
            (20, 65, "SiFive PLIC", "eth0"),
            (21, 44, "SiFive PLIC", "unrelated"),
            (22, 64, "Other chip", "unrelated"),
            (23, 66, "SiFive PLIC", ""),
        ):
            irq_dir = sysfs / "kernel/irq" / str(irq)
            irq_dir.mkdir(parents=True)
            (irq_dir / "hwirq").write_text(f"{line}\n")
            (irq_dir / "chip_name").write_text(f"{chip}\n")
            (irq_dir / "actions").write_text(f"{actions}\n")
            affinity = proc / str(irq) / "smp_affinity_list"
            affinity.parent.mkdir(parents=True)
            affinity.write_text("0-2\n")

        result = run(command, capture_output=True, text=True)
        require(result.returncode == 0 and "assigned 2 IRQ(s)" in result.stdout,
                f"IRQ helper: expected two pinned IRQs, got {result.stderr.strip()}")
        for irq in (14, 20, 21, 22, 23):
            value = (proc / str(irq) / "smp_affinity_list").read_text().strip()
            require(value == ("2" if irq in (14, 20) else "0-2"), f"IRQ {irq}: wrong affinity")

        (sysfs / "kernel/irq/20/actions").write_text("eth0,unrelated\n")
        (proc / "20/smp_affinity_list").write_text("0-2\n")
        result = run(command, capture_output=True, text=True)
        require(result.returncode == 1 and "IRQ 20 is shared" in result.stderr
                and (proc / "20/smp_affinity_list").read_text().strip() == "0-2",
                "IRQ helper: shared IRQ must fail without changing affinity")


def check_kas():
    kas = ROOT / "kas"
    check_ramoops(kas / "product/beaglev-fire-rt.yml")
    contains(kas / "product/beaglev-fire-rt.yml",
             'DISTRO_FEATURES:remove = "ptest gobject-introspection-data"')
    image = LAYER / "recipes-core/images/beaglev-rt-image.bb"
    contains(image, 'NO_RECOMMENDATIONS = "1"',
             'IMAGE_INSTALL:append = " libseccomp ncurses-terminfo-base"',
             'BV_SHARED_SSH_PUBLIC_KEY := "${THISDIR}/../../../key/dev_ssh_ecdsa_p521.pub"',
             'ROOTFS_POSTPROCESS_COMMAND:append = " bv_install_shared_ssh_key;"',
             'do_rootfs[file-checksums] += "${BV_SHARED_SSH_PUBLIC_KEY}:True"')
    initramfs = LAYER / "recipes-core/images/beaglev-verity-initramfs.bb"
    contains(initramfs, 'PACKAGE_INSTALL = "beaglev-verity-init base-files base-passwd"',
             'NO_RECOMMENDATIONS = "1"')
    dev_image = LAYER / "recipes-core/images/beaglev-rt-image-dev.bb"
    contains(dev_image, "require beaglev-rt-image.bb")
    dev_text = dev_image.read_text()
    require("chronyc" not in dev_text, "dev image must not include chronyc")
    require("BV_DEV_SSH_PUBLIC_KEY" not in dev_text and "bv_install_dev_ssh_key" not in dev_text,
            "dev image must use the shared SSH key hook from the base image")
    for variant, image in (("dev", "beaglev-rt-image-dev"), ("release", "beaglev-rt-image")):
        contains(kas / f"beaglev-fire-rt-{variant}.yml", "target: " + image,
                 "- kas/product/beaglev-fire-rt.yml", 'TMPDIR = "${TOPDIR}/tmp-rt-' + variant + '"')
    official = (kas / "beaglev-fire.lock.yml").read_text().splitlines()
    rt = (kas / "product/beaglev-fire-rt.lock.yml").read_text().splitlines()
    require(rt[:len(official)] == official, "kas: RT and official base commits differ")


def check_ramoops(product):
    contains(KERNEL / "bv-hardening.cfg", *(
        "CONFIG_" + symbol + "=y" for symbol in (
            "PSTORE", "PSTORE_RAM", "PSTORE_CONSOLE", "PSTORE_PMSG", "PSTORE_COMPRESS",
        )
    ))
    patch = "0001-riscv-dts-beaglev-fire-reserve-ramoops.patch"
    contains(KERNEL.parent / "linux-mchp_%.bbappend", f'SRC_URI:append:beaglev-fire = " file://{patch}"')
    dt = (KERNEL / patch).read_text().split('+\t\tramoops@1050000000 {\n', 1)
    require(len(dt) == 2, "ramoops: missing board memory reservation")
    node = {line[1:].strip() for line in dt[1].split('+\t\t};', 1)[0].splitlines()}
    require({'compatible = "ramoops";', 'reg = <0x10 0x50000000 0x0 0x200000>;',
             'no-map;', 'record-size = <0x80000>;', 'console-size = <0x80000>;',
             'pmsg-size = <0x80000>;', 'ecc-size = <127>;'} <= node,
            "ramoops: unexpected memory or record layout")
    require(any(line.strip().startswith('PACKAGECONFIG:append:pn-systemd = "')
                and "pstore" in line.split('"')[1].split() for line in product.read_text().splitlines()),
            "ramoops: systemd-pstore is not enabled")
    storage = LAYER / "recipes-core/storage/files"
    contains(storage / "10-bv-pstore-data.conf", "RequiresMountsFor=/data", "StateDirectory=", "ExecStart=",
             "ExecStartPre=@BASE_BINDIR@/mkdir -p -m 0700 /data/pstore",
             "ExecStart=@SYSTEMD_LIBEXECDIR@/systemd-pstore /sys/fs/pstore /data/pstore")


if __name__ == "__main__":
    try:
        check_cpu_and_kernel()
        check_network()
        check_irq()
        check_kas()
    except (OSError, ValueError, KeyError) as error:
        sys.exit(f"RT config: {error}")
    print("RT config: kernel, CPU isolation, network, IRQ and kas checks passed")
