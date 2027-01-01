# 製品カーネルの設定

この表は製品の設定断片が要求する値を示します。`n` は無効の指定です。SDK の解決済み設定との差を個別に測った表ではありません。Kconfig の依存関係で実効値が変わるため、対象構成の生成済み `.config` と照合してください。起動引数は[起動と FIT](boot-and-fit.md)、回路上の接続は[基板全体図](diagrams/01-hardware-block.drawio.svg)に記載しています。

## bv-apparmor.cfg

[設定断片](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-kernel/linux/files/bv-apparmor.cfg)

| 設定 | 要求値 | 製品で指定する理由 |
|---|---|---|
| `CONFIG_AUDIT` | `y` | 監査イベントの基盤。AppArmor のイベントを記録する。 |
| `CONFIG_SECURITY_APPARMOR` | `y` | AppArmor の LSM を組み込む。プロファイルによる制限に使う。 |
| `CONFIG_LSM` | `"yama,apparmor"` | Yama と AppArmor を LSM の順序に明示する。 |

## bv-diagnostics.cfg

[設定断片](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-kernel/linux/files/bv-diagnostics.cfg)

| 設定 | 要求値 | 製品で指定する理由 |
|---|---|---|
| `CONFIG_FTRACE` | `y` | カーネルトレースの選択肢を有効にする。 |
| `CONFIG_TRACING` | `y` | イベントの収集とトレースバッファを使う。 |
| `CONFIG_FTRACE_SYSCALLS` | `y` | システムコールの呼び出しと復帰を必要時に記録する。 |
| `CONFIG_FUNCTION_TRACER` | `n` | 関数の呼び出しを追跡する機能は組み込まず、イベント診断に限定する。 |
| `CONFIG_FUNCTION_GRAPH_TRACER` | `n` | 関数の呼び出しと復帰を追跡する機能を外す。 |
| `CONFIG_STACK_TRACER` | `n` | スタック使用量を追跡するトレーサーを外す。 |
| `CONFIG_HWLAT_TRACER` | `n` | 長い割り込み禁止区間を使う遅延トレーサーを外す。 |
| `CONFIG_OSNOISE_TRACER` | `n` | CPU 上の干渉時間を測るトレーサーを外す。 |
| `CONFIG_DYNAMIC_DEBUG` | `y` | 対応するデバッグメッセージを必要時だけ有効にする。 |
| `CONFIG_PRINTK_CALLER` | `y` | カーネルログに呼び出し元の識別子を付ける。 |

## bv-emmc-io.cfg

[設定断片](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-kernel/linux/files/bv-emmc-io.cfg)

| 設定 | 要求値 | 製品で指定する理由 |
|---|---|---|
| `CONFIG_BLK_DEV_THROTTLING` | `y` | cgroup ごとのブロック I/O 帯域制限を使えるようにする。 |
| `CONFIG_BLK_CGROUP_IOPRIO` | `y` | cgroup ごとに I/O 優先度を調整できるようにする。 |
| `CONFIG_IOSCHED_BFQ` | `y` | eMMC に適用する BFQ スケジューラーを組み込む。 |
| `CONFIG_BFQ_GROUP_IOSCHED` | `y` | BFQ で cgroup ごとに重みを配分する。 |

## bv-hardening.cfg

[設定断片](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-kernel/linux/files/bv-hardening.cfg)

| 設定 | 要求値 | 製品で指定する理由 |
|---|---|---|
| `CONFIG_NETFILTER` | `y` | ネットワークフィルターの基盤を組み込む。 |
| `CONFIG_NETFILTER_ADVANCED` | `y` | 製品のフィルターに必要な個別機能を選べるようにする。 |
| `CONFIG_NF_CONNTRACK` | `y` | 接続状態を追跡して応答パケットを扱う。 |
| `CONFIG_NF_TABLES` | `y` | 製品の nftables ルールを適用する。 |
| `CONFIG_NF_TABLES_INET` | `y` | IPv4 と IPv6 のルールを同じ inet テーブルで扱う。 |
| `CONFIG_NFT_CT` | `y` | nftables から接続追跡の状態を照合する。 |
| `CONFIG_NFT_LIMIT` | `y` | nftables のレート制限を使う。 |
| `CONFIG_NET_SCHED` | `y` | ネットワークのキュー制御基盤を有効にする。 |
| `CONFIG_NET_SCH_FQ` | `y` | 通信フローごとに送信を調整する fq を使う。 |
| `CONFIG_TCP_CONG_ADVANCED` | `y` | 既定以外の TCP 輻輳制御を選べるようにする。 |
| `CONFIG_TCP_CONG_BBR` | `y` | sysctl から BBR を選ぶため組み込む。 |
| `CONFIG_NF_NAT` | `n` | 製品はアドレス変換を行わないため NAT を外す。 |
| `CONFIG_NETFILTER_XTABLES` | `n` | nftables を使い、旧 xtables を外す。 |
| `CONFIG_BRIDGE` | `n` | 製品で使わないカーネルの L2 ブリッジを外す。 |
| `CONFIG_BPF_SYSCALL` | `n` | ユーザー空間から BPF プログラムをロードするシステムコールを外す。 |
| `CONFIG_IO_URING` | `n` | 製品で使わない非同期 I/O のインターフェースを外す。 |
| `CONFIG_DEBUG_FS` | `n` | 製品に debugfs を公開しない。tracefs とは別。 |
| `CONFIG_KPROBES` | `n` | 任意のカーネル命令位置に動的プローブを設定する機能を外す。 |
| `CONFIG_SYN_COOKIES` | `y` | SYN 待ち行列があふれた場合の対策を使えるようにする。 |
| `CONFIG_SECURITY` | `y` | LSM の共通基盤を組み込む。 |
| `CONFIG_SECURITY_YAMA` | `y` | ptrace を制限する Yama を組み込む。 |
| `CONFIG_DEFAULT_MMAP_MIN_ADDR` | `65536` | 既定で 64 KiB 未満のユーザー空間マッピングを制限する。 |
| `CONFIG_RANDOMIZE_KSTACK_OFFSET` | `y` | システムコールが開始するときのカーネルスタックオフセットをランダム化できるようにする。 |
| `CONFIG_RANDOMIZE_KSTACK_OFFSET_DEFAULT` | `y` | 対応するカーネルでスタックオフセットのランダム化を既定にする。 |
| `CONFIG_VMAP_STACK` | `y` | カーネルスタックを仮想マッピングに置き、guard page でスタックオーバーフローを早期に検出する。RISC-V 64 ビットは対応している。 |
| `CONFIG_KFENCE` | `y` | 低負荷の標本化で heap の範囲外アクセス、use-after-free、不正な free を検出する。KASAN の代替ではなく製品での検出用。 |
| `CONFIG_KFENCE_SAMPLE_INTERVAL` | `100` | KFENCE の標本間隔を既定の 100 ms にする。起動引数 `kfence.sample_interval` で変更できる。 |
| `CONFIG_KFENCE_NUM_OBJECTS` | `255` | 既定の 255 個を使う。guard page を含む pool は約 2 MiB で、検出密度と常駐メモリの均衡にする。 |
| `CONFIG_KFENCE_DEFERRABLE` | `n` | アイドル時の起床抑制より標本間隔の予測可能性を優先する。 |
| `CONFIG_KFENCE_STATIC_KEYS` | `n` | 標本ごとの static key 切り替えで全 CPU への IPI が発生するのを避け、RT 遅延への影響を抑える。 |
| `CONFIG_INIT_ON_ALLOC_DEFAULT_ON` | `y` | page allocator と slab allocator のメモリを確保時にゼロ化し、未初期化 heap の内容露出を減らす。 |
| `CONFIG_INIT_ON_FREE_DEFAULT_ON` | `y` | 解放時にもゼロ化し、解放済みデータがメモリに残る期間を短くする。キャッシュへの負荷は確保時のゼロ化より大きい。 |
| `CONFIG_CGROUPS` | `y` | CPU、メモリ、I/O などをサービス単位で管理する。 |
| `CONFIG_BLK_CGROUP` | `y` | グループ単位でブロック I/O を管理する。 |
| `CONFIG_BLK_CGROUP_IOCOST` | `y` | I/O コストに基づく配分を選べるようにする。BFQ の選択とは別。 |
| `CONFIG_CGROUP_PIDS` | `y` | cgroup のタスク数制限を使う。 |
| `CONFIG_MEMCG` | `y` | メモリの使用量を cgroup 単位で集計し制限する。 |
| `CONFIG_SECURITY_DMESG_RESTRICT` | `y` | カーネルログの閲覧を既定で制限する。 |
| `CONFIG_PSTORE` | `y` | クラッシュ記録を再起動後に回収するための基盤。 |
| `CONFIG_PSTORE_RAM` | `y` | 予約 DDR の ramoops を記録先にする。 |
| `CONFIG_PSTORE_CONSOLE` | `y` | pstore にコンソール出力を記録する。 |
| `CONFIG_PSTORE_PMSG` | `y` | ユーザー空間から pstore にメッセージを記録できるようにする。 |
| `CONFIG_PSTORE_COMPRESS` | `y` | pstore のダンプに圧縮を使用できるようにする。 |
| `CONFIG_FORTIFY_SOURCE` | `y` | 既知のバッファ長を使って対象のカーネル文字列・メモリ操作を検査する。 |
| `CONFIG_HARDENED_USERCOPY` | `y` | カーネルとユーザー空間間でコピーする範囲を検査する。 |
| `CONFIG_SLAB_FREELIST_HARDENED` | `y` | slab の空きリストを保護する。 |
| `CONFIG_SLAB_FREELIST_RANDOM` | `y` | slab の空きオブジェクトの順序をランダム化する。 |
| `CONFIG_RANDOM_KMALLOC_CACHES` | `y` | 呼び出し元に応じて異なる kmalloc キャッシュを使えるようにする。 |
| `CONFIG_LIST_HARDENED` | `y` | 連結リストの基本的な整合性を操作時に検査する。 |
| `CONFIG_DEBUG_WX` | `y` | 書き込みと実行を同時に許したマッピングを検査する。 |
| `CONFIG_SECCOMP` | `y` | プロセスがシステムコールを制限する基盤。 |
| `CONFIG_SECCOMP_FILTER` | `y` | systemd などがフィルターでシステムコールを制限する。 |
| `CONFIG_STACKPROTECTOR_STRONG` | `y` | 対象関数でスタック破壊を検出する範囲を広げる。 |
| `CONFIG_INIT_STACK_ALL_ZERO` | `y` | 自動変数をゼロで初期化する方針を明示する。対応する GCC では Kbuild が `-ftrivial-auto-var-init=zero` を付ける。 |
| `CONFIG_ZERO_CALL_USED_REGS` | `y` | 関数復帰時に、使用した呼び出し側保存の汎用レジスタを消去する。対応する GCC では Kbuild が `-fzero-call-used-regs=used-gpr` を付ける。 |
| `CONFIG_DEVMEM` | `n` | 物理アドレスに直接アクセスする /dev/mem を外す。 |
| `CONFIG_LEGACY_PTYS` | `n` | 旧式の BSD 擬似端末を外す。UNIX 98 擬似端末とは別。 |
| `CONFIG_NET_9P` | `n` | 製品で使わない 9P のトランスポートを外す。 |
| `CONFIG_9P_FS` | `n` | 製品で使わない 9P のファイルシステムを外す。 |

## bv-kdump.cfg

[設定断片](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-kernel/linux/files/bv-kdump.cfg)

| 設定 | 要求値 | 製品で指定する理由 |
|---|---|---|
| `CONFIG_KEXEC` | `y` | 障害後の診断用カーネルへ移るため kexec を用意する。 |
| `CONFIG_KEXEC_FILE` | `n` | ファイル記述子を使う別のロード経路は要求しない。 |
| `CONFIG_CRASH_DUMP` | `y` | クラッシュカーネルから障害時のメモリを調べられるようにする。 |
| `CONFIG_PROC_VMCORE` | `y` | クラッシュカーネルがメモリ像を /proc/vmcore として提供する。 |
| `CONFIG_RELOCATABLE` | `y` | クラッシュカーネルを予約メモリの位置で起動できるようにする。 |

## bv-peripherals.cfg

[設定断片](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-kernel/linux/files/bv-peripherals.cfg)

| 設定 | 要求値 | 製品で指定する理由 |
|---|---|---|
| `CONFIG_MMC` | `y` | eMMC と SD の共通サブシステムを使う。 |
| `CONFIG_MMC_SPI` | `y` | 基板の着脱式 microSD を SPI 経由で使う。 |
| `CONFIG_SPI` | `y` | SPI のコントローラーと機器を扱う。 |
| `CONFIG_SPI_MICROCHIP_CORE_SPI` | `y` | Microchip CoreSPI のコントローラードライバー。 |
| `CONFIG_SPI_MICROCHIP_CORE_QSPI` | `y` | Microchip CoreQSPI のコントローラードライバー。 |
| `CONFIG_MTD` | `y` | SPI NOR を扱う MTD サブシステム。 |
| `CONFIG_MTD_SPI_NOR` | `y` | SPI NOR の識別、読出し、消去、書込みを扱う。 |
| `CONFIG_I2C` | `y` | 基板の EEPROM と I²C 周辺機器を使う。 |
| `CONFIG_EEPROM_AT24` | `y` | U22 の 24C32 互換 EEPROM を扱う。 |
| `CONFIG_IIO` | `y` | 基板 ADC の測定値を扱う。 |
| `CONFIG_MCP3564` | `y` | MCP3464R 系 ADC を扱うドライバー。 |
| `CONFIG_PCI` | `y` | M.2 の PCIe 機器を列挙する基盤。 |
| `CONFIG_PCI_MSI` | `y` | PCI 機器のメッセージ割り込みを使う。 |
| `CONFIG_PCIE_MICROCHIP_HOST` | `y` | PolarFire SoC の PCIe ホストを駆動する。 |
| `CONFIG_UIO` | `y` | 対応するファブリック周辺機器をユーザー空間から扱えるようにする。 |
| `CONFIG_UIO_PDRV_GENIRQ` | `y` | 汎用プラットフォーム UIO の割り込み処理を用意する。 |
| `CONFIG_MEDIA_SUPPORT` | `y` | カメラなどのメディアドライバーを選べるようにする。 |
| `CONFIG_IPV6` | `y` | IPv4 に加えて IPv6 も使用する。 |
| `CONFIG_POLARFIRE_SOC_AUTO_UPDATE` | `y` | ゲートウェアが対応する場合に SPI NOR 更新を受け付ける。 |

## bv-rt.cfg

[設定断片](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-kernel/linux/files/bv-rt.cfg)

| 設定 | 要求値 | 製品で指定する理由 |
|---|---|---|
| `CONFIG_EXPERT` | `y` | 製品が必要なカーネル選択肢を明示できるようにする。 |
| `CONFIG_PREEMPT_RT` | `y` | 割り込みなどをプリエンプト可能な文脈に移し、RT タスクの待ち時間を抑える。 |
| `CONFIG_HIGH_RES_TIMERS` | `y` | 周期処理に高分解能タイマーを使う。 |
| `CONFIG_NO_HZ_FULL` | `y` | 対象 CPU の条件を満たすときに周期 tick を止められるようにする。 |
| `CONFIG_HZ_250` | `y` | 通常動作時の周期 tick を 250 Hz に選ぶ。 |
| `CONFIG_HZ` | `250` | 上の選択を数値で指定する。 |
| `CONFIG_RCU_NOCB_CPU` | `y` | 対象 CPU の RCU コールバックをオフロードする。 |
| `CONFIG_CPUSETS` | `y` | 動かす CPU を cgroup の cpuset で制限する。 |
| `CONFIG_GPIO_CDEV` | `y` | libgpiod が使う GPIO キャラクターデバイスを用意する。 |
| `CONFIG_GPIO_POLARFIRE_SOC` | `y` | 基板の PolarFire SoC GPIO を扱う。 |
| `CONFIG_WATCHDOG` | `y` | 停止したシステムを再起動するための基盤。 |
| `CONFIG_MPFS_WATCHDOG` | `y` | PolarFire SoC の watchdog を使う。 |
| `CONFIG_RTC_CLASS` | `y` | RTC を標準インターフェースで扱う。 |
| `CONFIG_RTC_DRV_POLARFIRE_SOC` | `y` | PolarFire SoC の RTC を扱う。 |
| `CONFIG_RTC_HCTOSYS` | `y` | 起動時に RTC の値をシステム時刻へ反映する。 |
| `CONFIG_RTC_HCTOSYS_DEVICE` | `"rtc0"` | 起動時に読む RTC を rtc0 に指定する。 |
| `CONFIG_RTC_SYSTOHC` | `y` | 同期したシステム時刻を RTC へ反映できるようにする。 |
| `CONFIG_RTC_SYSTOHC_DEVICE` | `"rtc0"` | 書き込み先の RTC を rtc0 に指定する。 |
| `CONFIG_CPU_FREQ` | `y` | CPU 周波数のポリシーを扱う。 |
| `CONFIG_CPU_FREQ_DEFAULT_GOV_PERFORMANCE` | `y` | 対応ドライバーでは性能を優先するガバナーを既定にする。 |
| `CONFIG_CMDLINE` | `"isolcpus=domain,managed_irq,3 irqaffinity=0-2 nohz_full=3 rcu_nocbs=3 workqueue.unbound_cpus=0-2 reboot=panic_warm trace_buf_size=64K"` | CPU 3 を RT 用に隔離する引数などを組み込む。項目は起動の表を参照。 |
| `CONFIG_CMDLINE_EXTEND` | `y` | U-Boot などの引数に組み込み引数を追加できるようにする。 |
| `CONFIG_CPU_IDLE` | `n` | アイドル遷移の待ち時間を避けるため cpuidle を使わない。 |
| `CONFIG_SCHEDSTATS` | `n` | スケジューラー統計の測定コストを避ける。 |
| `CONFIG_PROVE_LOCKING` | `n` | ロック依存関係の診断を製品イメージでは使わない。 |
| `CONFIG_LOCK_STAT` | `n` | ロック内容の統計を製品では取らない。 |
| `CONFIG_DEBUG_PREEMPT` | `n` | プリエンプション関連の追加診断を外す。 |
| `CONFIG_DEBUG_ATOMIC_SLEEP` | `n` | アトミック文脈の sleep 検出を外す。 |

## bv-seu-sefi.cfg

[設定断片](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-kernel/linux/files/bv-seu-sefi.cfg)

| 設定 | 要求値 | 製品で指定する理由 |
|---|---|---|
| `CONFIG_RAS` | `y` | ハードウェアの信頼性に関する報告の基盤を用意する。 |
| `CONFIG_EDAC` | `y` | 対応ハードウェアの誤り報告を扱う。 |
| `CONFIG_EDAC_SIFIVE` | `y` | SiFive の対応するキャッシュ誤り報告を扱う。DDR の訂正保証ではない。 |
| `CONFIG_BUG_ON_DATA_CORRUPTION` | `y` | 対応する整合性検査で重大な破損を検出した場合に異常終了させる。 |
| `CONFIG_PANIC_ON_OOPS` | `y` | oops の後に処理を続けず panic へ移る。 |
| `CONFIG_PANIC_TIMEOUT` | `60` | panic 後の再起動待ちを 60 秒にする。 |
| `CONFIG_DEBUG_KERNEL` | `y` | 製品で選ぶ一部の障害診断機能に必要な選択肢を開く。 |
| `CONFIG_SOFTLOCKUP_DETECTOR` | `y` | CPU が長時間スケジュールできない状態を検出する。 |
| `CONFIG_BOOTPARAM_SOFTLOCKUP_PANIC` | `y` | ソフトロックアップ時は既定で panic へ移る。 |
| `CONFIG_HARDLOCKUP_DETECTOR` | `y` | CPU が割り込み処理を進めない状態を検出する。 |
| `CONFIG_HARDLOCKUP_DETECTOR_BUDDY` | `y` | 対応時、別の CPU から進行を監視する。 |
| `CONFIG_BOOTPARAM_HARDLOCKUP_PANIC` | `y` | ハードロックアップ時は既定で panic へ移る。 |
| `CONFIG_DETECT_HUNG_TASK` | `y` | 長く中断不能状態に留まるタスクを検出する。 |
| `CONFIG_DEFAULT_HUNG_TASK_TIMEOUT` | `120` | 検出の既定待ち時間を 120 秒にする。 |
| `CONFIG_BOOTPARAM_HUNG_TASK_PANIC` | `y` | 該当タスクを検出した場合は既定で panic へ移る。 |

## bv-sgl-audit.cfg

[設定断片](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-kernel/linux/files/bv-sgl-audit.cfg)

| 設定 | 要求値 | 製品で指定する理由 |
|---|---|---|
| `CONFIG_AUDIT` | `y` | SGL でも監査の基盤を要求する。 |
| `CONFIG_AUDITSYSCALL` | `y` | SGL でシステムコール監査を使えるようにする。 |

## bv-ubsan.cfg

[設定断片](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-kernel/linux/files/bv-ubsan.cfg)

| 設定 | 要求値 | 製品で指定する理由 |
|---|---|---|
| `CONFIG_UBSAN` | `y` | カーネルの未定義動作を検査する。 |
| `CONFIG_UBSAN_BOUNDS` | `y` | 配列の範囲外アクセスを検査する。 |
| `CONFIG_UBSAN_SHIFT` | `y` | 不正なビットシフトを検査する。 |
| `CONFIG_UBSAN_ALIGNMENT` | `n` | cacheline 境界を意図した構造体と通常の allocator/list walk の組合せで実害のない誤報が多く、WARN taint が恒久化するため無効にする。 |
| `CONFIG_UBSAN_TRAP` | `n` | 検出時に即トラップへ置き換えず、診断の報告を残す。 |

## bv-storage.cfg

[設定断片](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/storage/files/bv-storage.cfg)

| 設定 | 要求値 | 製品で指定する理由 |
|---|---|---|
| `CONFIG_SQUASHFS` | `y` | 製品の読取専用 root をマウントする。 |
| `CONFIG_SQUASHFS_LZ4` | `y` | LZ4 の SquashFS を展開できるようにする。 |
| `CONFIG_SQUASHFS_ZLIB` | `n` | 製品の SquashFS は LZ4 のため、gzip 形式の SquashFS は展開しない。 |
| `CONFIG_SQUASHFS_LZO` | `n` | 製品で使わない LZO 形式の SquashFS は展開しない。 |
| `CONFIG_SQUASHFS_XZ` | `n` | 製品で使わない XZ 形式の SquashFS は展開しない。 |
| `CONFIG_SQUASHFS_ZSTD` | `n` | RT 製品のルートは LZ4 の SquashFS を使うため、Zstd 形式の SquashFS は展開しない。Btrfs や zram の Zstd には影響しない。 |
| `CONFIG_SQUASHFS_FILE_DIRECT` | `y` | 展開した内容を可能な場合にページキャッシュへ直接読む。 |
| `CONFIG_SQUASHFS_COMPILE_DECOMP_MULTI_PERCPU` | `y` | CPU ごとに展開を並行化できる方式を用意する。 |
| `CONFIG_SQUASHFS_DECOMP_MULTI_PERCPU` | `y` | CPU ごとの展開方式を既定にする。 |
| `CONFIG_BLK_DEV_DM` | `y` | device-mapper の基盤を組み込む。 |
| `CONFIG_DM_VERITY` | `y` | root のブロック整合性を読み出し時に検証する。 |
| `CONFIG_BLK_DEV_LOOP` | `y` | ファイルをブロック機器に見せ、更新バンドルなどを扱う。 |
| `CONFIG_BLK_DEV_NBD` | `y` | ネットワーク越しのブロック機器を使う RAUC の構成に備える。 |
| `CONFIG_BTRFS_FS` | `y` | 共有 /data を Btrfs として使う。 |
| `CONFIG_BTRFS_FS_POSIX_ACL` | `y` | 共有領域で POSIX ACL を使えるようにする。 |
| `CONFIG_ZRAM` | `y` | RAM 内の圧縮スワップを使用する。 |
| `CONFIG_ZRAM_BACKEND_ZSTD` | `y` | zram の Zstd 圧縮方式を組み込む。 |
| `CONFIG_ZRAM_DEF_COMP_ZSTD` | `y` | zram の既定方式を Zstd にする。 |
| `CONFIG_ZRAM_WRITEBACK` | `n` | 圧縮 RAM のデータを eMMC に書き戻さない。 |
| `CONFIG_ZSWAP` | `n` | スワップ前段の圧縮キャッシュを重ねず zram を使う。 |
| `CONFIG_DEVTMPFS` | `y` | initramfs からブロックデバイスを開くため /dev を用意する。 |
| `CONFIG_BLK_DEV_INITRD` | `y` | FIT に格納した initramfs を展開できるようにする。 |
| `CONFIG_RD_GZIP` | `n` | 製品の外部 initramfs は LZ4 のため、gzip 形式は展開しない。 |
| `CONFIG_RD_BZIP2` | `n` | 製品で使わない bzip2 形式の外部 initramfs は展開しない。 |
| `CONFIG_RD_LZMA` | `n` | 製品で使わない LZMA 形式の外部 initramfs は展開しない。 |
| `CONFIG_RD_XZ` | `n` | 製品で使わない XZ 形式の外部 initramfs は展開しない。 |
| `CONFIG_RD_LZO` | `n` | 製品で使わない LZO 形式の外部 initramfs は展開しない。 |
| `CONFIG_RD_LZ4` | `y` | 製品の LZ4 initramfs を展開する。 |
| `CONFIG_RD_ZSTD` | `n` | 製品の外部 initramfs は LZ4 のため、Zstd 形式は展開しない。 |
| `CONFIG_ATA` | `n` | 製品のストレージ経路で使わない ATA を外す。 |
| `CONFIG_EXT4_FS` | `n` | 製品の root と共有領域に使わない ext4 を外す。 |
| `CONFIG_EXFAT_FS` | `n` | 製品で使わない exFAT を外す。 |
| `CONFIG_NFS_FS` | `n` | 製品で使わない NFS クライアントを外す。 |
| `CONFIG_NFSD` | `n` | 製品で使わない NFS サーバーを外す。 |
| `CONFIG_DM_VERITY_FEC` | `y` | FEC データから訂正可能な破損ブロックを回復する。 |
| `CONFIG_SQUASHFS_XATTR` | `y` | 読取専用 root でも拡張属性を扱う。 |
| `CONFIG_CRYPTO_MD5` | `y` | 既存の dm-verity フォーマットを読めるようにする。 |
| `CONFIG_CRYPTO_SHA256` | `y` | カーネルで SHA-256 を要求する機能に組み込み実装を提供する。 |
| `CONFIG_MD` | `y` | device-mapper を選択するブロックデバイスのメニューを有効にする。 |

## DTS の ramoops 予約

[RAM 予約パッチ](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-kernel/linux/files/0001-riscv-dts-beaglev-fire-reserve-ramoops.patch)は、HSS が使う領域より上で U-Boot の低位 DDR 別名範囲外に、カーネルのクラッシュ記録用メモリを確保します。[DDR マップ](diagrams/04-boot-chain-memory-map.drawio.svg)も参照してください。

| プロパティ | 値と用途 |
|---|---|
| `compatible` | `ramoops` ドライバーに関連付ける。 |
| `reg` | `0x1050000000` から `0x200000` B（2 MiB）を確保する。 |
| `no-map` | 通常の線形マッピングへの組み込みを防ぐ。 |
| `record-size` | `0x80000` B（512 KiB）をダンプレコードの単位にする。 |
| `console-size` | コンソール用に `0x80000` B を確保する。 |
| `pmsg-size` | ユーザー空間メッセージ用に `0x80000` B を確保する。 |
| `ecc-size` | ramoops の ECC 設定に `127` を渡す。 |

DDR による保持であり、電源断後の保持は保証しません。永続化は Linux が記録を `/data` へ回収してからです。
