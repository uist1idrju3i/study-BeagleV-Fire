# 起動引数と FIT

HSS は eNVM の初期ファームウェアです。eMMC の `bv-hss` にある payload が次段の U-Boot を渡し、U-Boot が FIT と initramfs を読みます。eMMC の詳細は[区画と更新の説明](storage-rauc.md#emmc-の区画)を参照してください。

![起動と DDR の予約](diagrams/04-boot-chain-memory-map.drawio.svg)

## U-Boot のコンパイラ設定

RT 製品の `u-boot-mchp_%.bbappend` は `EXTRA_OEMAKE:append:beaglev-fire` で、U-Boot の Kbuild に `KCFLAGS` を一つの make 引数として渡す設定です。`bv-hardening.cfg` は `CONFIG_STACKPROTECTOR=y` を追加し、スタック破壊の検査を有効にします。適用する 6 オプションと CFR などを見送った理由は、[カーネルと U-Boot のコンパイラ設定](build-options.md#カーネルと-u-boot-のコンパイラ設定)にまとめています。この設定は起動引数や FIT の圧縮・検査方式を変えません。

## スロット選択

[起動スクリプト](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/storage/files/bv-ab-boot.cmd)は未設定の場合に `BOOT_ORDER` を `A B`、`BOOT_A_LEFT` と `BOOT_B_LEFT` をそれぞれ `3` にします。スロットの試行には残数の減算と `saveenv` での保存が必要です。保存できなければ起動を打ち切ります。

| 項目 | 値と用途 |
|---|---|
| `bv_baseargs` | 元の `bootargs` を保持し、試行のたびに戻す。 |
| `bv_fitaddr` | `0x90000000`。FIT を受け取るメモリアドレス。kernel は上位 cached DDR `0x1022000000` へ展開するため、既存の起動スクリプトと同じ低位 staging を保ちながら kernel・initramfs・FDT の範囲と重ならない。 |
| `bv_part` | eMMC 0 上の起動区画番号。A は `4`、B は `7`。 |
| `bv_rootpart`・`bv_hashpart` | 起動区画番号にそれぞれ `1`、`2` を加える。 |
| `bv_root`・`bv_hash` | root とハッシュ区画の GPT PARTUUID。 |
| `bv_start`・`bv_size` | 起動区画の開始ブロックとブロック数。サイズが `20000`（16 進表記）でなければ試行しない。 |
| `bv_roothash` | FIT ルートノードの `bv,root-hash` を読む。 |
| `bootm start`・`bootm loados`・`bootm ramdisk`・`bootm prep` | FIT の解析、OS と ramdisk の準備、起動前処理を順に実行する。 |
| `design_overlays`・`bootm go` | BSP のオーバーレイ処理を呼び出し、カーネルへ制御を渡す。 |

hardening 済み kernel は 64 MiB の `memory@80000000` には収まりません。そこで連続した上位 cached DDR `memory@1022000000` の先頭を kernel に使い、`UBOOT_ENTRYPOINT` と `UBOOT_LOADADDRESS` を FIT の 64 bit 形式 `0x10 0x22000000`（物理アドレス `0x1022000000`）にします。HSS 予約領域 `0x103fc00000` より前に約 476 MiB あるため、現在の展開後 kernel 約 92 MiB を十分に配置できます。U-Boot がこの bank を `bootm` の配置先として使えるよう、U-Boot 用 DTB にも上位 cached DDR を追加します。FIT staging は従来どおり `0x90000000` に置くため、RAUC で更新されない共有起動スクリプトとの互換性を保ちます。

## U-Boot が渡す引数

| 引数 | 製品で指定する理由 |
|---|---|
| `ro` | root を読取専用で扱う。 |
| `panic=60` | panic 後のカーネル再起動まで 60 秒待つ。ハードウェア watchdog の時間とは別。 |
| `quiet` | コンソールの通常ログを減らす。 |
| `earlycon` | 通常のコンソールが使える前からログを得られるようにする。 |
| `printk.time=1` | カーネルログに時刻を付ける。 |
| `swiotlb=16384` | DMA のバウンスバッファを 16,384 スロットで指定する。 |
| `init_fatal_reboot=1` | systemd が致命的な初期化エラーを扱うときの再起動を指定する。 |
| `systemd.show_status=auto` | 通常は状態表示を抑え、問題時などに表示する。 |
| `rd.udev.log_level=3` | initramfs 側の udev ログをエラー以上に絞る。 |
| `systemd.ssh_auto=0` | systemd による SSH の自動構成を無効にし、製品の OpenSSH 設定を別に適用する。 |
| `rauc.slot=${slot}` | 実行中のスロットを RAUC に伝える。 |
| `bv.root=${bv_root}` | initramfs に root 区画の PARTUUID を渡す。 |
| `bv.hash=${bv_hash}` | initramfs にハッシュ・FEC 区画の PARTUUID を渡す。 |
| `bv.roothash=${bv_roothash}` | initramfs に dm-verity のルートハッシュを渡す。 |

## 組み込みの引数

| 引数 | 製品で指定する理由 |
|---|---|
| `isolcpus=domain,managed_irq,3` | CPU 3 をスケジューラー領域から分け、条件を満たす管理対象 IRQ も避ける。 |
| `irqaffinity=0-2` | 通常の IRQ の初期マスクから CPU 3 を外す。 |
| `nohz_full=3` | 条件を満たす間は CPU 3 の周期 tick を止める。 |
| `rcu_nocbs=3` | CPU 3 の RCU コールバックをオフロードする。 |
| `workqueue.unbound_cpus=0-2` | 非束縛ワークキューの対象から CPU 3 を外す。 |
| `reboot=panic_warm` | パニック時の再起動方式にウォーム再起動を指定する。 |
| `trace_buf_size=64K` | トレースバッファの要求サイズを CPU ごとに 64 KiB にする。 |

## U-Boot の設定断片

[設定断片](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-bsp/u-boot/files/bv-ab-env.cfg)は `u-boot-mchp_%.bbappend` の `FILESEXTRAPATHS:prepend` と `SRC_URI:append:beaglev-fire` で探索・追加します。

| 設定 | 要求値 | 製品で指定する理由 |
|---|---|---|
| `CONFIG_LZ4` | `y` | LZ4 圧縮の FIT を扱う。 |
| `CONFIG_SYS_BOOTM_LEN` | `0x8000000` | 展開後カーネルを 128 MiB まで扱う。64 MiB の既定値では hardening 済み kernel の展開に不足する。実際の配置は上位 cached DDR の先頭で検査し、FIT は kernel 展開範囲と重ならない `bv_fitaddr` に配置する。 |
| `CONFIG_ENV_IS_IN_FAT` | `n` | FAT ファイルに環境を書かない。 |
| `CONFIG_ENV_IS_IN_MMC` | `y` | 環境を eMMC の固定オフセットへ保存する。 |
| `CONFIG_ENV_MMC_DEVICE_INDEX` | `0` | eMMC の番号を指定する。 |
| `CONFIG_ENV_MMC_EMMC_HW_PARTITION` | `0` | eMMC のユーザー領域を使う。 |
| `CONFIG_ENV_SIZE` | `0x2000` | 各環境を 8 KiB とする。 |
| `CONFIG_ENV_OFFSET` | `0x5000000` | 主環境を 80 MiB 地点に置く。 |
| `CONFIG_ENV_REDUNDANT` | `y` | 冗長環境を使用する。 |
| `CONFIG_ENV_OFFSET_REDUND` | `0x5100000` | 副環境を 81 MiB 地点に置く。 |
| `CONFIG_CMD_SAVEENV` | `y` | 起動回数の減算を永続化する。 |
| `CONFIG_CMD_PART` | `y` | GPT の UUID・開始位置・サイズを取得する。 |
| `CONFIG_CMD_FDT` | `y` | FIT のルートハッシュ属性を読む。 |
| `CONFIG_CMD_SETEXPR` | `y` | 残り回数と区画番号を計算する。 |

## FIT を作る設定

製品の `linux-yocto-fitimage.bbappend` と `linux-mchp_%.bbappend` が次の値を指定します。

| 変数 | 値と用途 |
|---|---|
| `FIT_ADDRESS_CELLS:beaglev-fire` | `2`。FIT のアドレスを 64 bit の 2 セル形式で表す。 |
| `UBOOT_ENTRYPOINT:beaglev-fire` | `0x10 0x22000000`。上位 cached DDR `0x1022000000` の kernel エントリ。 |
| `UBOOT_LOADADDRESS:beaglev-fire` | `0x10 0x22000000`。上位 cached DDR `0x1022000000` の kernel 展開先。 |
| `INITRAMFS_IMAGE:beaglev-fire` | `beaglev-verity-initramfs`。root の検証と切り替えを担当する。 |
| `FIT_SUPPORTED_INITRAMFS_FSTYPES:beaglev-fire` | `cpio.lz4`。FIT に入れる initramfs の形式。 |
| `FIT_HASH_ALG:beaglev-fire` | `crc32`。転送・保存時の破損検出用で、署名ではない。 |
| `FIT_KERNEL_COMP_ALG:beaglev-fire` | `lz4`。カーネルの圧縮方式。 |
| `FIT_KERNEL_COMP_ALG_EXTENSION:beaglev-fire` | `.lz4`。圧縮済みのファイル拡張子。 |

`uboot_prep_kimage` は `INITRAMFS_IMAGE_BUNDLE` の状態で入力 ELF を選びます。`KERNEL_OBJCOPY` で `.note`、`.comment` とシンボルを外し、`lz4 -f -12 -BI` で圧縮します。CRC32 と RAUC バンドルの署名は別の検査です。
