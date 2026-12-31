# ビルド構成とコンパイラ設定

比較元は [固定 SDK](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/kas/beaglev-fire.yml) です。三つの製品構成は同じボード向けですが、配布する RAUC バンドルを混用しないように識別子を分けています。

| 構成 | `machine` | `distro` | `target` | `TMPDIR` の末尾 | `BV_RAUC_COMPATIBLE` |
|---|---|---|---|---|---|---|
| SDK | `beaglev-fire` | `mchp-distro` | `mchp-base-image-sdk` | `tmp-sdk` | 製品設定なし |
| dev | 同左 | `mchp-distro` | `beaglev-rt-image-dev` | `tmp-rt-dev` | `beaglev-fire-rt-dev` |
| release | 同左 | `mchp-distro` | `beaglev-rt-image` | `tmp-rt-release` | `beaglev-fire-rt` |
| SGL | 同左 | `sgl` | `beaglev-rt-image-sgl` | `tmp-rt-sgl` | `beaglev-rt-image-sgl` |

固定版 BSP の SDK レシピは開発用の `kernel-dev`、`kernel-devsrc`、`packagegroup-mchp-apps`、`packagegroup-mchp-security`、`packagegroup-core-sdk`、`packagegroup-core-standalone-sdk-target`、`packagegroup-core-tools-debug` を明示します。共通の SDK ベースが指定する機能は `package-management`、`allow-root-login`、`empty-root-password` です。

RT 製品はこの SDK レシピを継承しません。独自のパッケージを指定し、root ファイルシステムを読み取り専用にして root アカウントをロックします。

固定版 BSP の BeagleV-Fire は `UBOOT_MACHINE=beaglev_fire_defconfig`、`HSS_PAYLOAD=uboot`、`RISCV_SBI_FDT=mpfs-beaglev-fire.dtb` を出発点とします。通常の `WKS_FILE` は `mpfs-rootfs.wks` で、FAT の起動区画、HSS payload、ext4 root の 3 区画です。BSP には別の dm-verity レイアウトもありますが、この通常設定とは区別します。製品は [10 区画の設定](storage-rauc.md#emmc-の区画)に置き換え、[U-Boot の起動](boot-and-fit.md)も A/B に合わせます。

参照した BSP は [kas で固定したコミット](https://github.com/linux4microchip/meta-mchp/tree/8ce4faa4a9c4a995672d3ff2bab6533ff6ceae02)です。ここで示す差はレシピと設定から確認したものです。全パッケージの依存を解決した最終マニフェストとは区別します。

`header.version` は `20` です。`includes` で共通設定を先に読み、`local_conf_header` で BitBake の設定を挿入します。`repos` の `path` は取得先、`url` は取得元、`commit` は固定点、`layers` は読み込むレイヤーです。lock ファイルは構成ごとに照合し、dev と release は製品の lock を共有します。

固定点の照合先は SDK が `kas/beaglev-fire.lock.yml`、dev と release が `kas/product/beaglev-fire-rt.lock.yml`、SGL が `kas/beaglev-fire-rt-sgl.lock.yml` です。製品共通設定は `meta-security` と `meta-beaglev-rt` も追加します。

| 設定ファイル | 役割 |
|---|---|
| `kas/yocto/wrynose.yml` | OE-Core、BitBake、meta-openembedded を固定する。BitBake はレイヤーとしては無効。|
| `kas/bsp/mchp.yml` | Microchip の共通・distro・BSP・community レイヤーを固定。SDK 限定の `IMAGE_INSTALL:append:pn-mchp-base-image-sdk:beaglev-fire` は `strace` と `ethtool` の追加。 |
| `kas/buildfix.yml` | SDK と製品の両方で `meta-beaglev-buildfix` を使う。 |
| `kas/product/rauc.yml` | 製品向けに固定済みの RAUC レイヤーを加える。 |
| `kas/product/sgl.yml` | SGL だけに固定済みの meta-sgl-core を加える。 |
| `kas/product/beaglev-fire-rt.yml` | 製品共通のレイヤー、ビルドフラグとパッケージ機能を指定する。 |
| `kas/beaglev-fire-rt-dev.yml` | dev 用ターゲット、ビルド先と更新互換性を指定する。 |
| `kas/beaglev-fire-rt-release.yml` | release 用ターゲットとビルド先を指定する。 |
| `kas/beaglev-fire-rt-sgl.yml` | SGL の distro、イメージ、ビルド先、更新互換性を指定する。 |

## 製品共通のビルド設定

| 設定・スコープ | 役割と理由 |
|---|---|
| `require conf/distro/include/lto.inc` | Yocto の LTO の設定を読み込む。対応する対象ではコンパイルとリンクをまたいで最適化する。 |
| `DISTRO_FEATURES:append` | `ipv6` は IPv6、`systemd-resolved` はリゾルバー連携、`rauc` は更新、`lto` はリンク時最適化、`apparmor` はプロファイル制限を選ぶ。 |
| `DISTRO_FEATURES:remove` | `ptest` を外し、Yocto 既定では選ばれるパッケージテストのビルドとパッケージ化を製品では行わない。`gobject-introspection-data` も外し、GLib の introspection を外す製品選択と各レシピの GIR 生成条件を一致させる。 |
| `SKIP_META_SECURITY_SANITY_CHECK` | `1`。製品の機能選択を使い、meta-security の distro の事前確認を省く。 |
| `LTO:pn-apparmor` | 空にして AppArmor を LTO の対象外にする。 |
| `LTO:pn-e2fsprogs` | 空にして e2fsprogs を LTO の対象外にする。 |
| `LTO:pn-mmc-utils` | 空にして mmc-utils を LTO の対象外にする。 |
| `PACKAGECONFIG:remove:pn-systemd` | 下表の使わない機能を外す。 |
| `PACKAGECONFIG:append:pn-systemd` | 下表の製品で使う機能を加える。 |
| `PACKAGECONFIG:remove:pn-cryptsetup:class-target` | `cryptsetup`、`integritysetup`、`luks2-reencryption`、`ssh-token` を対象側の追加機能から外す。製品の検証経路は dm-verity。 |
| `PACKAGECONFIG:remove:pn-apparmor` | `python` と `aa-decode` を外し、プロファイルに必要なパーサーを使う。 |
| `SYSTEMD_AUTO_ENABLE:pn-apparmor` | `disable`。上流の一括起動ではなく、製品のローダーで対象とモードを選ぶ。 |
| `PACKAGECONFIG:pn-openssh` | `systemd-sshd-service-mode` で systemd サービスを使い、`hostkey-ecdsa` で ECDSA ホスト鍵を選ぶ。 |
| `PACKAGECONFIG:remove:pn-nftables` | `python`、`readline`、`json` を外し、非対話型のルール適用に絞る。ptest は個別指定ではなく製品共通の `DISTRO_FEATURES:remove` で無効にする。 |
| `PACKAGECONFIG:remove:pn-btrfs-tools` | `python`、`convert`、`zoned` を外す。 |
| `PACKAGECONFIG:remove:pn-dbus` | `traditional-activation` と `user-session` を外す。 |
| `PACKAGECONFIG:remove:pn-glib-2.0` | `introspection` を外す。 |
| `GI_DATA_ENABLED:pn-glib-2.0` | `False`。GLib のイントロスペクションデータを生成しない。 |
| `MCHP_FEATURES:remove` | `mchp-autoresize` を外し、製品の GPT 配置を維持する。 |
| `lcl_maybe_fortify` | `OPTLEVEL` が `-O0` でないビルドで `-D_FORTIFY_SOURCE=3` を使う。 |
| `SECURITY_STACK_PROTECTOR:append:class-target` | `-fstack-clash-protection`。大きくスタックを伸ばす際に保護ページを飛び越えにくくする。Yocto 既定の `-fstack-protector-strong` と書式文字列の検査も対象に入る。 |
| `TARGET_LDFLAGS:append:class-target` | `-Wl,-z,noexecstack`。ELF のスタックを明示して非実行にする。Yocto 既定の `-Wl,-z,relro,-z,now` と `--as-needed` も対象に入る。 |
| `BV_TARGET_HARDENING_FLAGS` | 下表の共通フラグ。 |
| `TARGET_CFLAGS:append:class-target:riscv64` | 対象 C への CPU 調整、ローカル変数の初期化、柔軟配列の扱い、共通フラグ。 |
| `TARGET_CXXFLAGS:append:class-target:riscv64` | 対象 C++ への標準ライブラリの検査と共通フラグ。 |
| `TARGET_CFLAGS:remove:class-target:riscv64:pn-glibc` | glibc の C ビルドから `-fharden-control-flow-redundancy` を外す。 |
| `TARGET_CXXFLAGS:remove:class-target:riscv64:pn-glibc` | glibc の C++ ビルドでも同じ例外を適用する。 |
| `TARGET_CFLAGS:remove:class-target:riscv64:pn-busybox` | BusyBox は `-fstrict-flex-arrays=3` の対象外。 |
| `TARGET_CFLAGS:remove:class-target:riscv64:pn-acl` | acl は `-fstrict-flex-arrays=3` の対象外。 |
| `SPDX_INCLUDE_TIMESTAMPS` | `0`。SBOM に時刻を含めない。 |
| `SPDX_INCLUDE_BUILD_VARIABLES` | `0`。SBOM にビルド変数を含めない。 |
| `SPDX_INCLUDE_PACKAGECONFIG` | `1`。SBOM にレシピの機能選択を記録する。 |
| `BV_RAUC_IMAGE` | バンドルの入力元イメージ。各 kas のターゲットに合わせる。 |
| `BV_RAUC_COMPATIBLE` | RAUC のイメージ互換性文字列。表のとおり構成ごとに分ける。 |

| フラグ | 作用 |
|---|---|
| `-mtune=sifive-5-series` | SiFive 5-series 向けの命令選択・配置を調整する。ISA を追加する指定ではない。 |
| `-ftrivial-auto-var-init=zero` | 対象の自動変数の初期値にゼロを入れる。 |
| `-fstrict-flex-arrays=3` | 末尾の真の柔軟配列だけをその形式として扱う。 |
| `-D_GLIBCXX_ASSERTIONS` | libstdc++ の対象操作に検査を追加する。 |
| `-fzero-call-used-regs=used-gpr` | 関数から戻る際、使った呼出側保存の汎用レジスターをクリアする。 |
| `-fharden-compares` | 対象の比較結果を再評価して矛盾を検出する。 |
| `-fharden-conditional-branches` | 対象の条件分岐を再評価する。 |
| `-fharden-control-flow-redundancy` | 関数内で通った制御フローが正しいかを検査する。 |
| `-fstrub=relaxed` | 対応する関数や型にスタック消去を適用できるようにする。全関数の消去指定ではない。 |
| `KERNEL_EXTRA_ARGS:append:beaglev-fire` | `KCFLAGS=-mtune=sifive-5-series` をカーネルにも適用する。 |
| `EXTRA_OEMAKE:append:beaglev-fire` | `KBUILD_RELATIVE_SRCTREE=1` で相対ソースパスを使う。 |

LTO は glibc、GCC ランタイム、libgcc、BusyBox、libxcrypt、curl、libcap、libbsd、sqlite3 などが上流 `lto.inc` で除外されます。低層ライブラリ、ツールチェーン、静的ライブラリの再現性に関わるため、製品側で無理に外しません。製品側の追加除外では、e2fsprogs は fat LTO object が残すパスと staticdev の buildpaths QA を避けます。mmc-utils は `_FORTIFY_SOURCE=3` と LTO を組み合わせた際の誤検出に対応する上流修正を取り込み、対象コンパイラで確認できた段階で再検討します。AppArmor は除外理由の再現と対象コンパイルが必要です。

CFR（制御フローの冗長検査）は、対象の RISC-V ユーザー空間の C/C++ レシピに適用する機能です。RT 共通の `TARGET_CFLAGS` と `TARGET_CXXFLAGS` が `-fharden-control-flow-redundancy` を加えます。ただし glibc では両方のフラグ一覧から CFR を外し、カーネルと U-Boot にも適用しません。

カーネルの Yocto クラスはカーネル本体とモジュールのコンパイル前に `CFLAGS`、`CPPFLAGS`、`CXXFLAGS`、`LDFLAGS` を環境から外します。製品レシピが Kbuild に渡す追加の `KCFLAGS` は `-mtune=sifive-5-series` だけです。カーネル側の保護は [Kconfig の設定](kernel-configuration.md)を参照してください。有効化する対象は `CONFIG_STACKPROTECTOR_STRONG`、`CONFIG_FORTIFY_SOURCE`、`CONFIG_VMAP_STACK`、`CONFIG_KFENCE`、`CONFIG_INIT_ON_ALLOC_DEFAULT_ON`、`CONFIG_INIT_ON_FREE_DEFAULT_ON` です。これらは CFR とは別の機能で、KFENCE と解放時ゼロ化の RT 遅延は実機で別に測定します。

`linux-mchp_%.bbappend` の `FILESEXTRAPATHS:prepend` の探索先はカーネルディレクトリとストレージ設定です。`SRC_URI:append:beaglev-fire` で製品カーネルの設定断片とパッチを登録します。`SRC_URI:append:beaglev-fire:sgl` は SGL の監査断片、`DEPENDS:append:beaglev-fire` は圧縮用の `lz4-native` の追加指定です。

HSS payload のホスト側ジェネレーターは `DEPENDS:append` で `openssl-native` を指定し、`CLEANBROKEN = "1"` で上流の clean を呼ばないようにします。

U-Boot は `bv-hardening.cfg` で `CONFIG_STACKPROTECTOR=y` を追加します。U-Boot の LTO は RISC-V を対象外とする上流の制約があり、`MMU_PGPROT` は RISC-V のページ属性変更と linker script の対応がないため適用しません。

### カーネルと U-Boot のコンパイラ設定

この表の製品設定は dev、release、SGL に適用します。標準 SDK は RT 製品レイヤーを読み込まないため、このレイヤーの設定は追加されません。

| GCC オプション | Linux カーネル | U-Boot |
|---|---|---|
| `-mtune=sifive-5-series` | 既存の `KCFLAGS` を維持。 | `KCFLAGS` に追加。 |
| `-ftrivial-auto-var-init=zero` | `CONFIG_INIT_STACK_ALL_ZERO=y` で明示。検証に使った GCC では標準 SDK の既定値でも有効。 | `KCFLAGS` に追加。 |
| `-fzero-call-used-regs=used-gpr` | `CONFIG_ZERO_CALL_USED_REGS=y` で有効化。 | `KCFLAGS` に追加。 |
| `-fstrict-flex-arrays=3` | Kbuild がコンパイラの対応を検査して追加するため、重ねて指定しない。 | `KCFLAGS` に追加。 |
| `-fharden-compares`、`-fharden-conditional-branches` | vDSO のビルドは通過。カーネル全体と RT 遅延が未検証のため指定しない。 | `KCFLAGS` に追加。 |
| `-fharden-control-flow-redundancy` | RISC-V vDSO から `__hardcfr_check` への参照が生じ、動的再配置の検査に失敗したため指定しない。 | 専用の libgcc 代替を使う構成のため、GCC の検査関数への依存を追加しない。 |
| `-fstrub=relaxed` | 全関数のスタックを消去する指定ではないため見送り。 | 同左。 |
| `-fstack-clash-protection` | Kbuild は `randomize_kstack_offset` で到達不能なスタックプローブが生成されるため `-fno-stack-clash-protection` を指定する。この設定を維持。 | 初期スタックや再配置への影響が未検証のため見送り。 |
| `-fstack-protector-strong` | `CONFIG_STACKPROTECTOR_STRONG=y` で有効。 | `CONFIG_STACKPROTECTOR=y` で有効。RISC-V 対応経路があり、BeagleV-Fire は SPL を使わないため proper の設定で足りる。上流実装の guard は固定値なので、カナリアを知っている攻撃者への効果は限定的だが破壊の検出には使える。 |

### CFR を追加する場合の難しさ

| 対象 | 難しさと確認範囲 |
|---|---|
| ユーザー空間 | 対応する GCC とランタイムを使う既存レシピでは導入済み。対象を広げる際はレシピごとにリンクと動作を確かめる。glibc は対象外のまま。 |
| Linux カーネル | 高い。検証した RISC-V vDSO は一律指定でビルドできなかった。対象を分けた設計、検査関数の扱い、カーネル全体の起動と RT 遅延の検証が必要。 |
| U-Boot | 高い。専用の libgcc 代替を使う構成で検査関数をどう扱うか決め、起動初期、再配置、A/B 起動を実機で検証する必要がある。CFR を付けた U-Boot のビルド成否は未確認。 |
| HSS・組み込み OpenSBI | 高い。Yocto の製品カーネルや U-Boot とは別のビルド。初期スタック、リンク、eNVM の容量、更新・復旧を検証する必要があり、適用可否は未確認。 |
| ホスト用ツール | 対応するホスト GCC とランタイムでビルドできるツールなら比較的低い。対象ごとにリンクと生成物を検証する。FPGA の HDL 合成や生成済みの payload は GCC の適用対象外。 |

## systemd のビルド機能

| 機能 | 方針 |
|---|---|
| `timesyncd` | 時刻同期は chrony を使うため外す。 |
| `rfkill` | systemd による無線状態の保存・復元は使わない。 |
| `xkbcommon` | キーボード配列の扱いを追加しない。 |
| `backlight` | バックライトの保存・復元を使わない。 |
| `binfmt` | 追加の実行形式を自動登録しない。 |
| `hibernate` | ハイバネーションを使わない。 |
| `hostnamed` | ホスト名を管理する D-Bus サービスを外す。 |
| `idn` | systemd の国際化ドメイン名処理を外す。 |
| `localed` | ロケールを管理する D-Bus サービスを外す。 |
| `machined` | 仮想マシンとコンテナーの管理サービスを外す。 |
| `nss-mymachines` | ローカルの仮想マシン名を NSS で解決しない。 |
| `quotacheck` | systemd の quota 検査を外す。 |
| `timedated` | 日時設定を管理する D-Bus サービスを外す。 |
| `userdb` | systemd のユーザーデータベースサービスを外す。 |
| `vconsole` | 仮想コンソールの設定を外す。 |
| `apparmor` | unit と AppArmor を連携させる。 |
| `coredump` | プロセス異常終了を記録する。保存先と上限は別設定。 |
| `default-compression-zstd` | 対応する systemd のデータ圧縮の既定を Zstd にする。 |
| `audit` | Linux 監査サブシステムと連携する。 |
| `no-dns-fallback` | コンパイル時の予備 DNS を設定しない。 |
| `no-ntp-fallback` | コンパイル時の予備 NTP を設定しない。 |
| `pni-names` | 予測可能なインターフェース名を扱う。 |
| `pstore` | 再起動で残った pstore 記録の回収を扱う。 |
| `resolved` | systemd-resolved を組み込む。 |
| `seccomp` | unit にシステムコール制限を適用する。 |
| `zstd` | systemd に Zstd 対応を組み込む。 |

## イメージとパッケージ

主イメージは `beaglev-rt-image.bb`、派生は `beaglev-rt-image-dev.bb` と `beaglev-rt-image-sgl.bb`、検証用の初期 RAM ファイルシステムは `beaglev-verity-initramfs.bb` です。

`SUMMARY` はレシピの説明、`LICENSE` はライセンス宣言です。製品イメージは `inherit core-image extrausers` と `require ../storage/bv-ab-image.inc` で root と A/B 成果物を構築します。 `IMAGE_FEATURES` の `ssh-server-openssh` は SSH、`read-only-rootfs` は読取専用 root を指定します。`NO_RECOMMENDATIONS = "1"` は推奨パッケージの自動追加を抑え、`IMAGE_LINGUAS = ""` は追加のロケールを指定しません。`EXTRA_USERS_PARAMS` は root をロックし `beagle-admin` を作成します。`BV_SHARED_SSH_PUBLIC_KEY`、`ROOTFS_POSTPROCESS_COMMAND:append`、`do_rootfs[file-checksums]` は公開鍵の入力、rootfs への配置、再ビルドの入力追跡を指定します。鍵の形式と行数もビルド時の検査対象です。

| パッケージ | 用途 |
|---|---|
| `auditd` | 監査記録 |
| `beaglev-rt-apparmor` | アプリケーションプロファイル |
| `beaglev-rt-config` | sysctl・watchdog・CPU 配置 |
| `beaglev-rt-led` | RT 動作の LED デモ |
| `beaglev-rt-led-comparison` | CPU 0–2 で動く C 版と WAMR 版 |
| `beaglev-rt-led-rust` | CPU 0–2 で動く Rust 版と Wasmi 版 |
| `beaglev-rt-storage` | 共有領域と起動・保守 |
| `rauc` | 更新クライアント |
| `rauc-conf` | 更新互換性とスロット設定 |
| `rauc-service` | 更新サービス |
| `beaglev-network` | ネットワーク設定と診断 |
| `rt-tests` | RT の診断・計測 |
| `libgpiod` | GPIO へのライブラリアクセス |
| `libgpiod-tools` | GPIO 診断コマンド |
| `nftables` | フィルター管理 |
| `unbound` | DNS |
| `chrony` | 時刻同期 |
| `openssh` | 管理接続 |
| `irqbalance` | 通常の IRQ 配置 |
| `tmux` | 管理セッションの保持 |
| `mmc-utils` | eMMC 診断 |
| `kexec` | 診断カーネルへの切り替え |
| `os-release` | OS 識別情報 |
| `libseccomp` | システムコール制限 |
| `ncurses-terminfo-base` | 基本端末データ |

`IMAGE_INSTALL` と `IMAGE_INSTALL:append` は上表の共通パッケージを指定します。dev は共通レシピをそのまま読みます。SGL は同じ共通レシピがベースです。SGL では `inherit_defer` で `sgl-image-common` を条件付きで継承します。`COMPATIBLE_MACHINE` は通常一致しない設定とし、`COMPATIBLE_MACHINE:sgl` で BeagleV-Fire だけを許可します。製品共通設定が `ptest` を外し、SGL はさらに `zeroconf` を外す構成です。`SGL_DEFAULT_EXTRA_RRECOMMENDS` は空です。`IMAGE_FEATURES:remove` は `debug-tweaks`、`allow-empty-password`、`allow-root-login`、`empty-root-password`、`post-install-logging`、`package-management`、`zeroconf-networking` を外します。共通のパッケージ指定は同じでも、SGL の最終マニフェストが同一であることは別に確認が必要です。

| initramfs 設定 | 値と用途 |
|---|---|
| `PACKAGE_INSTALL` | `beaglev-verity-init`、`base-files`、`base-passwd` に限定する。 |
| `IMAGE_FEATURES`・`IMAGE_LINGUAS` | 空。追加機能とロケールを指定しない。 |
| `NO_RECOMMENDATIONS` | `1`。cryptsetup の推奨パッケージ経由で udev、LVM、Python などの実行不要なパッケージを最小 initramfs へ入れない。 |
| `IMAGE_FSTYPES`・`IMAGE_NAME_SUFFIX` | `cpio.lz4` と空の接尾辞。FIT の入力にする。 |
| `IMAGE_ROOTFS_SIZE` | `8192`。イメージ生成時の基本容量を KiB で指定する。 |
| `IMAGE_ROOTFS_EXTRA_SPACE`・`IMAGE_OVERHEAD_FACTOR` | `0` と `1.0`。追加容量や倍率を上乗せしない。 |
| `CONVERSION_CMD:lz4` | `lz4 -f -12 -z -l`。強制上書き、高圧縮、圧縮モード、legacy 形式を指定する。 |

## レイヤー登録と共有ビルド修正

`meta-beaglev-rt/conf/layer.conf` と `meta-beaglev-buildfix/conf/layer.conf` の `BBPATH` は各レイヤーのパスを設定やクラスの探索対象に追加します。`NO_RECOMMENDATIONS` は製品イメージに推奨パッケージを自動追加するかを決める変数です。

`BBFILES` でレシピを探し、`BBFILE_COLLECTIONS` と `BBFILE_PATTERN_beaglev-rt`／`BBFILE_PATTERN_beaglev-buildfix` で所属を選びます。`BBFILE_PRIORITY_beaglev-rt` と `BBFILE_PRIORITY_beaglev-buildfix` はともに `9`。 `LAYERDEPENDS_beaglev-rt` は OE-Core、meta-oe、ネットワーク、Microchip 共通と BSP、`LAYERDEPENDS_beaglev-buildfix` は OE-Core の依存を宣言します。`LAYERSERIES_COMPAT_beaglev-rt` と `LAYERSERIES_COMPAT_beaglev-buildfix` は `wrynose` です。

SDK と製品に共通の FIT レシピ修正では `KERNEL_PACKAGE_NAME` が未設定なら `kernel`、`PKGV` は `PKGDATA_DIR` のカーネル ABI バージョンにします。`do_compile[depends]` でカーネルの pkgdata を先に生成し、`do_compile[prefuncs]` で欠落または空のバージョンをエラーにします。このため sstate から復元した後にカーネル展開ディレクトリは不要です。

## 個別レシピとパッチ

| 入力 | 変更 |
|---|---|
| `0002-kbuild-relative-source-paths.patch` | 相対ソースパスを選べるようにし、ビルド位置に依存する情報を減らす。 |
| `mmc-utils_git.bbappend`・`0001-Drop-the-fixed-fortify-level.patch` | ソース側が固定した fortify レベルを外し、製品側のビルド指定を使う。 |
| `kexec-tools_%.bbappend` | `SYSTEMD_AUTO_ENABLE:kdump:beaglev-fire` を無効にし、`RDEPENDS:kdump:append:beaglev-fire` で `kexec` と `makedumpfile` を指定する。 |
| `systemd_%.bbappend` | `RDEPENDS:${PN}:append:class-target:beaglev-fire` に `libseccomp libacl libzstd audit` を加え、`PACKAGECONFIG:append:class-target:beaglev-fire` に `coredump` を加える。 |
| `avahi_%.bbappend`・`0001-avoid-type-punned-inet-pton-destination.patch` | fortified libc と strict flexible-array 解析で誤検出される `inet_pton()` 宛先を、IPv4/IPv6 の実体メンバーへ修正する。 |
| `irqbalance_1.9.5.bb` | `EXTRA_OECONF` の `--disable-staticbuild`、`--disable-numa`、`--disable-thermal`、`--without-irqbalance-ui`、`--without-libcap-ng` でそれらの機能を省く。`--with-systemd` と `--with-pkgconfdir=${sysconfdir}/default` は systemd 対応と設定の探索先を指定する。 |
| `hss-payload-generator-native.bbappend` | HSS payload のホスト側ジェネレーターに OpenSSL を追加し、clean タスクの動作を調整する。 |
| `meta-beaglev-buildfix/recipes-kernel/linux/linux-yocto-fitimage.bbappend` | SDK と共通の FIT の ABI バージョン取得修正。 |
| `beaglev-rt-led.bb` | C11 を指定する `-std=c11`、最適化の `-O2`、警告の `-Wall` と `-Wextra`、警告をエラーにする `-Werror`、スレッド用の `-pthread` を使う。リンク時に libgpiod と libsystemd を pkg-config で解決する。 |

RT LED の比較パッケージは dev、release、sgl に共通です。標準 SDK には追加しません。Rust の依存は Cargo.lock と取得時のチェックサムで固定します。WAMR はインタープリターのみをビルドします。

WAMR のソースは upstream が GitHub Release へアップロードした asset ではなく、`vendor/wasm-micro-runtime` の git submodule です。WAMR 2.4.6 の Release asset は x86-64 向けバイナリと WASI extension だけで、RISC-V target へ組み込む source artifact は upstream が公開していません。一方、GitHub が自動生成する `codeload` tar は再生成され得るため、Yocto の `src-uri-bad` 監査では安定した入力として扱えません。そのため、upstream release tag `WAMR-2.4.6` の commit `0fa421193212b3fb45c7f59ec53662cc2851fcc7` を submodule gitlink で固定し、レシピ内の `files/wasm-micro-runtime` symlink 経由で BitBake の unpack へ渡します。`do_fetch[file-checksums]` は vendored source の内容変更をタスクハッシュへ反映します。

このリポジトリを新しく取得したときは、ビルド前に `git submodule update --init --depth 1 vendor/wasm-micro-runtime` を実行してください。再帰 clone では `git clone --recurse-submodules --shallow-submodules` を使います。`--recurse-submodules` だけでは pin commit を追加取得するときに浅い指定が効かず、upstream の履歴を広く取得する場合があります。CI の checkout では `submodules: true` を使います。レシピは fetch 前に superproject の gitlink と submodule の `HEAD` を比較し、古い checkout のままではビルドを停止します。Dependabot は `gitsubmodule` ecosystem で `vendor/wasm-micro-runtime` を週次監視し、`.gitmodules` の `branch = release/2.4.x` に従って upstream の 2.4 保守 branch を追います。Dependabot は release tag だけを選べず branch head を提案するため、更新 PR では upstream release notes と差分を確認し、未リリースの保守 commit を採用するかを個別に判断します。

| 比較サービスの入力 | 役割 |
|---|---|
| [C と WAMR のレシピ](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/rt-led/beaglev-rt-led-comparison.bb)、[CMake](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/rt-led/files/CMakeLists.txt) | C ホストと WAMR ホストをビルドする。 |
| [WAMR の実装](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/rt-led/files/rt-led-wamr.c)、[ヘッダー](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/rt-led/files/rt-led-wamr.h) | Wasm の読み込みと呼び出しを担当する。 |
| [Rust と Wasmi のレシピ](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/rt-led/beaglev-rt-led-rust.bb)、[Rust ホスト](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/rt-led/files/rt-led-rust.rs) | ネイティブ Rust 版と Wasmi 版をビルドする。 |
| [Cargo.toml](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/rt-led/files/Cargo.toml)、[Cargo.lock](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/rt-led/files/Cargo.lock)、[依存の取得情報](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/rt-led/beaglev-rt-led-rust-crates.inc) | ビルド設定と依存の版、チェックサムを固定する。 |
| [Wasm レシピ](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/rt-led/beaglev-rt-led-wasm.bb)、[周期処理の Rust 実装](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/rt-led/files/rt-led-cycle.rs) | 両ランタイムが読み込む共有モジュールを作る。 |
| [systemd ユニット生成](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/rt-led/rt-led-comparison-units.inc)、[AppArmor テンプレート](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/apparmor/files/bv-rt-led-comparison.apparmor) | 比較サービスごとの起動設定とアクセス制限を定義する。 |

`beaglev-rt-led-wasm` は Wasmi と WAMR が使う同じモジュールを作成します。Linux の x86-64 または AArch64 ホスト用 Rust コンパイラと、Wasm 用のライブラリを同じ版に固定します。ビルド手順は取得済みのアーカイブを使い、外部への接続は不要です。

### Rust と Wasm のビルド方針

製品で使う Rust 1.94.1 は固定済みの Yocto レイヤーに依存します。版を決めるのは `openembedded-core/meta/recipes-devtools/rust/rust_1.94.1.bb` です。`Cargo.toml` の `rust-version = "1.94"` はこのコンパイラに合わせた最小対応版です。

共有 Wasm 用の公式コンパイラとターゲットライブラリは別途取得します。`BV_WASM_RUST = "1.94.1"` は Yocto の Rust と同じ版です。Yocto レイヤーを更新したときは両設定の互換性を再確認します。言語エディションはネイティブと Wasm の両方で Rust 2024 です。

#### Cargo のパッケージとリリースプロファイル

| 設定 | 目的と注意点 |
|---|---|
| `edition = "2024"` | Rust 2024 の言語規則を選ぶ。コンパイラの版は固定しない。 |
| `rust-version = "1.94"` | Cargo に最小対応版を示す。製品で使う正確な版は 1.94.1。 |
| `wasmi` | Cargo の機能指定で Wasmi ホストを作る。指定しない場合はネイティブ計算を使う。 |
| `opt-level = 3` | 実行速度を優先する。バイナリやビルド時間は増えることがある。 |
| `lto = "fat"` | クレートをまたいで最適化する。リンク時の負荷が増える。 |
| `codegen-units = 1` | コード生成を一単位にまとめる。最適化の範囲が広がるが並列性は下がる。 |
| `panic = "abort"` | パニック時に巻き戻さず終了する。通常のエラーは `Result` で報告する。 |
| `strip = true` | シンボルとデバッグ情報を除く。エラーメッセージは残るが、詳しい事後解析にはシンボル付きのビルドが必要。 |
| `debug-assertions = false` | デバッグ専用の表明を省く。通常の入力検査は残す。 |
| `overflow-checks = true` | リリースでも整数のオーバーフロー検査を有効にする。周期処理では検査付き演算で異常を報告する。 |
| `incremental = false` | リリースで増分コンパイルを使わない。 |

#### ネイティブ Rust・Wasmi ホストのコンパイラとビルド環境

| 設定 | 目的と注意点 |
|---|---|
| `-C relocation-model=pic` | 位置独立コードを生成する。PIE としてリンクし、ロード先の固定を避ける。 |
| `-C relro-level=full` | Rust 側で Full RELRO を選ぶ。再配置後に対象領域を読み取り専用にする。 |
| `-C link-arg=-Wl,-z,relro,-z,now` | リンカーにも RELRO と即時束縛を明示する。動的シンボルを起動時に解決する。 |
| `-C link-arg=-Wl,-z,noexecstack` | ELF のスタックを非実行にする。 |
| `-C link-arg=-Wl,--as-needed` | 参照しない共有ライブラリを動的依存に含めない。呼び出す GPIO と systemd の API は残る。 |
| `-C link-arg=-Wl,--gc-sections` | 未参照のコードやデータのセクションを除く。 |
| `-C force-frame-pointers=yes` | フレームポインタを残し、スタックの追跡を助ける。除去済みのシンボルは復元しない。 |
| `-C symbol-mangling-version=v0` | Rust シンボルのエンコードに v0 を使う。除去済みの名前は復元しない。 |
| `--remap-path-prefix=${S}=.` | ソースディレクトリの絶対パスを相対表記にする。他のパスの設定は変えない。 |
| `-C target-cpu=sifive-u54` | RISC-V 版を搭載 CPU 向けに生成する。Yocto の ABI を使い、独自の ISA 拡張を追加しない。 |
| `--frozen` | Cargo の `--locked` と `--offline` を兼ねる。依存の更新や通信を禁止する。 |
| `CARGO_NET_OFFLINE=true` | 環境変数でも Cargo の通信を禁止する。依存は BitBake が先に取得する。 |
| `CARGO_INCREMENTAL=0` | 環境変数でも増分コンパイルを無効にする。 |
| `CARGO_BUILD_JOBS=1` | Cargo のジョブ数を 1 にする。BitBake 全体の並列実行には影響しない。 |
| `CARGO_ENCODED_RUSTFLAGS` | 解除する。外部フラグがレシピの `RUSTFLAGS` に優先するのを防ぐ。 |
| `RUSTC_WRAPPER` | 解除する。外部ラッパーを介さず、Yocto が選んだコンパイラを使う。 |
| `RUSTC_WORKSPACE_WRAPPER` | 解除する。ワークスペース用の外部ラッパーも使わない。 |

#### Rust と Clippy の静的検査

以下の違反はエラーになります。共有 Wasm は Cargo を経由しませんが、周期処理はネイティブ実装の一部としても検査します。

| 設定 | 目的と注意点 |
|---|---|
| `unsafe_op_in_unsafe_fn` | `unsafe fn` の中でも危険な操作を明示的な `unsafe` ブロックに隔離する。 |
| `dbg_macro` | 調査用の `dbg!` が残るのを防ぐ。運用時のエラー出力には影響しない。 |
| `redundant_clone` | 不要な複製を検出し、無駄な処理を防ぐ。 |
| `unwrap_used` | 失敗や欠損でパニックする `unwrap()` を禁止する。 |
| `expect_used` | メッセージ付きでもパニックする `expect()` を禁止する。 |
| `panic` | 明示的な `panic!` を禁止する。すべてのパニックがなくなることは保証しない。 |
| `indexing_slicing` | 範囲外でパニックし得る添字やスライスを検出する。 |
| `arithmetic_side_effects` | オーバーフローなどを起こし得る演算を検出する。周期計算には検査付き演算を使う。 |
| `cast_possible_truncation` | 値を切り詰め得る型変換を検出する。 |
| `cast_sign_loss` | 符号を失い得る型変換を検出する。 |

#### 共有 Wasm の Rust コンパイラ

| 設定 | 目的と注意点 |
|---|---|
| `--sysroot` | 固定版のターゲットライブラリを置いたディレクトリを指定する。 |
| `--target wasm32v1-none` | WebAssembly Core 1.0 の `no_std` 向け出力を選ぶ。WASI や拡張命令に依存しない。 |
| `--edition=2024` | Cargo を経由せず Rust 2024 の言語規則を適用する。 |
| `--crate-type=cdylib` | ホストから公開関数を呼べる Wasm モジュールを生成する。 |
| `-C opt-level=3` | 実行速度を優先して最適化する。 |
| `-C lto=fat` | リンク時に利用可能なコードをまとめて最適化する。 |
| `-C codegen-units=1` | コード生成を一単位にまとめる。 |
| `-C panic=abort` | パニックハンドラーは巻き戻さずトラップする。検査で扱える不正入力はエラー値を返す。 |
| `-C strip=symbols` | デバッグ情報と内部シンボルを除く。呼び出しに必要な公開名は残す。 |
| `-C overflow-checks=yes` | 整数のオーバーフロー検査を有効にする。 |
| `-C debug-assertions=no` | デバッグ専用の表明を無効にする。通常の入力検査は残す。 |
| `--remap-path-prefix=${S}=.` | ソースディレクトリの絶対パスを相対表記にする。 |
| `-C link-arg=--gc-sections` | リンカーで未参照のセクションを除く。 |
| `-C link-arg=--strip-all` | リンカーでもシンボルとデバッグ情報を除く。公開名とトラップは残るが、内部関数の名前やソース行は製品ファイルから復元できない。 |
| `-C linker=…/rust-lld` | 固定版コンパイラに同梱されたリンカーを使う。ホストのシステムリンカーには依存しない。 |
| `-o` | 中間の `rt-led-cycle.raw.wasm` を出力する。中間ファイルは製品に収録しない。 |

#### Binaryen による共有 Wasm の後処理

Linux の x86-64 と AArch64 用の Binaryen 133 はアーカイブごとに SHA-256 を固定します。トラップが発生しないという仮定は使いません。

| 設定 | 目的と注意点 |
|---|---|
| `--mvp-features` | WebAssembly Core 1.0 の機能に限定して処理する。拡張命令は追加しない。 |
| `-O4` | 強い最適化を適用する。サイズの削減は入力に依存する。 |
| `--converge` | 収束するまで最適化を繰り返す。ビルド時間が増える場合がある。 |
| `--strip-debug` | 残っているデバッグ情報を除く。公開関数やトラップは除かない。 |
| `--strip-producers` | 生成ツールのメタデータを除く。使用ツールの版はレシピで確認する。 |
| `--strip-target-features` | ターゲット機能のメタデータを除く。命令自体を変換する設定ではない。 |
| `-o` | 最適化済みの `rt-led-cycle.wasm` を出力する。製品にはこのファイルだけを収録する。 |

C の fortify、スタックカナリア、スタック衝突対策、分岐の二重化、レジスタの消去には、同等の安定版 Rust オプションがありません。`-Z stack-protector` などの nightly オプションや、内部 LLVM オプションでの代用は行いません。初期化と参照の検査は Rust の規則に従い、FFI は別途検査します。

#### Wasm ターゲットの比較

| Rust ターゲット | この比較での判断 |
|---|---|
| `wasm32v1-none` | 採用。WebAssembly Core 1.0 に限定する `no_std` 用ターゲット。ホストの API を取り込まず、同じモジュールを二つの処理系で直接呼び出せる。 |
| `wasm32-unknown-unknown` | 次点。WASI なしでも動くが、既定では bulk memory、参照型、複数値などを許す。`core` も対象の既定の機能でビルド済み。 |
| `wasm32-wasip1` | WASI Preview 1 用のコアモジュール。時刻や GPIO をホスト側で扱うため、WASI は不要。 |
| `wasm32-wasip1-threads` | Preview 1 に共有メモリとスレッドを加える。単一タスクには不要。 |
| `wasm32-wasip2`・`wasm32-wasip3` | WASI のコンポーネント向け。コアモジュールの関数を直接呼ぶ構成とは異なる。 |
| `wasm32-unknown-emscripten` | Emscripten のツールチェーンと実行環境を前提とする。今回のホストに不要。 |
| `wasm32-wali-linux-musl` | Linux のシステム呼び出しを使う実行環境向け。今回のモジュールには不要。 |
| `wasm64-unknown-unknown` | 64 ビットのメモリアドレスを扱う。このモジュールには不要。 |

Rust 1.94.1 の公式配布には、`wasm32v1-none` 用の `core` があります。レシピはこの配布物を固定して取得するため、Yocto のターゲット追加や nightly によるライブラリの再ビルドは不要です。二つの処理系では同じモジュールを読み込みます。実機での速度差は測定していません。
