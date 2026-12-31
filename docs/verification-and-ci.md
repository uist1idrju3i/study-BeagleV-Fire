# CI と検証範囲

[既存のワークフロー](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/.github/workflows/lint.yml)はワークフローとシェルの検査、ホスト試験、製品設定の解析、kas の固定点照合、文書の検査に分かれています。ホストの試験結果と実機での動作確認は区別します。

| 検査 | 確認すること |
|---|---|
| `workflow-lint`・`shellcheck` | actionlint と ShellCheck で設定、スクリプト、レシピが配布するシェルを検査する。 |
| `product`・`check-product-build.sh` | BitBake で dev と release の依存関係と実効設定を調べ、ptest の task と `ptest-runner` が依存グラフにないことを確かめる。実機に書き込むイメージは作成しない。 |
| `kas-locks` | SDK、dev、release、SGL の lock を再生成し、登録された lock と比較する。 |
| `docs-lint` | 個人環境のパス、余分な空白、競合マーカーを検出する。 |

## 静的検査とログの検査

| スクリプト | 主な対象 |
|---|---|
| `check-rt-config.py` | カーネル、CPU と IRQ 隔離、SSH とファイアウォール、kas の前提。 |
| `check-build-hardening.py` | 製品のコンパイラとリンカー保護、ptest の除外、U-Boot 設定断片と、指定した場合は解決済み Kconfig。 |
| `check-fitimage-version.py` | sstate 復元後も FIT がカーネル ABI 版を参照できる設定。 |
| `check-image-packages.py` | イメージへのパッケージ指定の照合。実際のインストール結果とは別。 |
| `check-package-policy.py` | イメージで指定するパッケージの許可・禁止条件。 |
| `check-sgl-config.py` | SGL の distro、イメージと製品設定の適用。 |
| `check-storage-layout.py` | GPT、起動の前提、更新、ログ、保守の設定。 |
| `check-rauc-env-copies.py` | U-Boot の主・副環境の記録と整合性を観測する。 |
| `check-qemu-boot-log.py` | 与えられたシリアルログを検査する。QEMU やアクティブプローブを起動するコマンドではない。 |
| `check-doc-reference.py` | Kconfig、sysctl、systemd、ビルド変数、起動引数と文書の対応を照合する。 |

## ホスト試験

| スクリプト | 主な対象 |
|---|---|
| `test-apparmor-profiles.sh` | AppArmor プロファイルの構文。 |
| `test-build-hardening.py` | ビルド保護とカーネル設定検査の正常・異常系。 |
| `test-emmc-provision.py` | 初期書込みツールのデバイス検査と実行条件。 |
| `test-fitimage-version.py` | FIT 用 ABI バージョンの取得と欠落時の扱い。 |
| `test-image-packages.py` | イメージのパッケージ指定の抽出と比較。 |
| `test-kas-container.py` | kas ラッパーの引数処理。 |
| `test-network-syntax.sh` | IPv4・IPv6 用 nftables と OpenSSH の構文。 |
| `test-qemu-boot-log.py` | シリアルログとプローブ結果の判定。 |
| `test-rauc-bundle.sh` | ML-DSA-87 バンドルを信頼する CA と、信頼しない CA の判定。 |
| `test-rauc-env-copies.py` | 冗長環境の検査と読み取りエラー時の扱い。 |
| `test-rt-led.sh` | LED デモの処理。ホストでは模擬デバイスを使い、実ライブラリーとのリンク試験も別に行う。 |
| `test-runtime-maintenance.py` | 通信統計、zram、ランタイム保守の異常時の扱い。 |
| `test-storage-layout.py` | ストレージ構成と検査の異常系。 |
| `test-verity-fec.sh` | ホスト上での検証用画像の読み出しと FEC の機能。 |

## 再照合と段階検証

リポジトリ直下で `python3 scripts/check-doc-reference.py` を実行すると文書の項目表を照合できます。この検査の対象は文書にある値と識別子です。説明の正しさ、BitBake の実効値、GitHub Pages での公開状態は判定しません。

QEMU の汎用 `virt` モデルと BeagleV-Fire の実機では、確かめられる項目が異なります。[段階検証](next-stage-qualification.md)に示すとおり、サービスの起動順、再起動制限、名前解決は QEMU の対象です。Auto Update、Golden 領域の実状態、GPIO と IRQ、RTL のピン割当て、eMMC の電源断、負荷下の RT 遅延は実機で確認します。

## 設定の出典パス

各文書がファイル名だけで参照する設定の出典です。同名の設定を区別するため、リポジトリ直下からのパスを示します。

- `meta-beaglev-rt/recipes-bsp/hss-payload-generator-native/hss-payload-generator-native.bbappend`
- `meta-beaglev-rt/recipes-bsp/u-boot/files/bv-hardening.cfg`
- `meta-beaglev-rt/recipes-bsp/u-boot/u-boot-mchp_%.bbappend`
- `meta-beaglev-rt/recipes-core/apparmor/beaglev-rt-apparmor.bb`
- `meta-beaglev-rt/recipes-core/apparmor/files/bv-applications.apparmor`
- `meta-beaglev-rt/recipes-core/images/beaglev-rt-image-dev.bb`
- `meta-beaglev-rt/recipes-core/images/beaglev-rt-image-sgl.bb`
- `meta-beaglev-rt/recipes-core/images/beaglev-rt-image.bb`
- `meta-beaglev-rt/recipes-core/images/beaglev-verity-initramfs.bb`
- `meta-beaglev-rt/recipes-core/network/beaglev-network.bb`
- `meta-beaglev-rt/recipes-core/network/chrony_%.bbappend`
- `meta-beaglev-rt/recipes-core/network/files/10-bv-ethernet.link`
- `meta-beaglev-rt/recipes-core/network/files/10-bv-ethernet.network`
- `meta-beaglev-rt/recipes-core/network/files/70-bv-ethernet-irq.rules`
- `meta-beaglev-rt/recipes-core/network/files/90-bv-hardening.conf`
- `meta-beaglev-rt/recipes-core/network/files/90-bv-resolved.conf`
- `meta-beaglev-rt/recipes-core/network/files/bv-ethernet-irq`
- `meta-beaglev-rt/recipes-core/network/files/bv-firewall.nft`
- `meta-beaglev-rt/recipes-core/network/files/bv-network-drops`
- `meta-beaglev-rt/recipes-core/network/files/bv-network-drops.apparmor`
- `meta-beaglev-rt/recipes-core/network/files/chrony.conf`
- `meta-beaglev-rt/recipes-core/network/files/unbound.conf`
- `meta-beaglev-rt/recipes-core/network/irqbalance_1.9.5.bb`
- `meta-beaglev-rt/recipes-core/network/openssh_%.bbappend`
- `meta-beaglev-rt/recipes-core/network/unbound_%.bbappend`
- `meta-beaglev-rt/recipes-core/rauc/beaglev-rt-bundle.bb`
- `meta-beaglev-rt/recipes-core/rauc/files/0001-signature-use-sha512-for-mldsa.patch`
- `meta-beaglev-rt/recipes-core/rauc/files/bv-rauc-mark-good`
- `meta-beaglev-rt/recipes-core/rauc/files/fw_env.config`
- `meta-beaglev-rt/recipes-core/rauc/files/system.conf`
- `meta-beaglev-rt/recipes-core/rauc/rauc-conf.bbappend`
- `meta-beaglev-rt/recipes-core/rauc/rauc-native_%.bbappend`
- `meta-beaglev-rt/recipes-core/rauc/rauc_%.bbappend`
- `meta-beaglev-rt/recipes-core/rt-config/beaglev-rt-config.bb`
- `meta-beaglev-rt/recipes-core/rt-config/files/90-bv-hardening.conf`
- `meta-beaglev-rt/recipes-core/rt-config/files/91-bv-memory.conf`
- `meta-beaglev-rt/recipes-core/rt-config/files/91-bv-rt.conf`
- `meta-beaglev-rt/recipes-core/rt-config/files/bv-boot-metrics`
- `meta-beaglev-rt/recipes-core/rt-led/beaglev-rt-led.bb`
- `meta-beaglev-rt/recipes-core/rt-led/files/70-bv-rt-led-gpio.rules`
- `meta-beaglev-rt/recipes-core/rt-led/files/beaglev-rt-led.c`
- `meta-beaglev-rt/recipes-core/storage/beaglev-ab-boot.bb`
- `meta-beaglev-rt/recipes-core/storage/beaglev-rt-storage.bb`
- `meta-beaglev-rt/recipes-core/storage/beaglev-verity-init.bb`
- `meta-beaglev-rt/recipes-core/storage/bv-ab-image.inc`
- `meta-beaglev-rt/recipes-core/storage/files/10-bv-persistent.conf`
- `meta-beaglev-rt/recipes-core/storage/files/60-bv-emmc-scheduler.rules`
- `meta-beaglev-rt/recipes-core/storage/files/bv-boot-health`
- `meta-beaglev-rt/recipes-core/storage/files/bv-coredump.conf`
- `meta-beaglev-rt/recipes-core/storage/files/bv-journal-tmpfiles.conf`
- `meta-beaglev-rt/recipes-core/storage/files/bv-pstore-count`
- `meta-beaglev-rt/recipes-core/storage/files/bv-pstore-retain.c`
- `meta-beaglev-rt/recipes-core/storage/files/bv-slot.py`
- `meta-beaglev-rt/recipes-core/storage/files/bv-verity-init`
- `meta-beaglev-rt/recipes-core/storage/files/bv-zram`
- `meta-beaglev-rt/recipes-core/systemd/systemd_%.bbappend`
- `meta-beaglev-rt/recipes-devtools/mmc/files/0001-Drop-the-fixed-fortify-level.patch`
- `meta-beaglev-rt/recipes-devtools/mmc/mmc-utils_git.bbappend`
- `meta-beaglev-rt/recipes-kernel/kexec/kexec-tools_%.bbappend`
- `meta-beaglev-rt/recipes-kernel/linux/files/0002-kbuild-relative-source-paths.patch`
- `meta-beaglev-rt/recipes-kernel/linux/linux-mchp_%.bbappend`
- `meta-beaglev-rt/recipes-kernel/linux/linux-yocto-fitimage.bbappend`
- `meta-beaglev-rt/scripts/bv-squashfs-sort.py`
