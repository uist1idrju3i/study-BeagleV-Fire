# CI と検証範囲

[既存のワークフロー](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/.github/workflows/lint.yml)はワークフローとシェルの検査、ホスト試験、製品設定の解析、kas の固定点照合、文書の検査に分かれています。ホストの試験結果と実機での動作確認は区別します。

| 検査 | 確認すること |
|---|---|
| `workflow-lint`・`shellcheck` | actionlint と ShellCheck で設定、スクリプト、レシピが配布するシェルを検査する。 |
| `product`・`check-product-build.sh` | BitBake で dev と release の依存関係と実効設定を調べる。実機に書き込むイメージは作成しない。 |
| `kas-locks` | SDK、dev、release、SGL の lock を再生成し、登録された lock と比較する。 |
| `docs-lint` | 個人環境のパス、余分な空白、競合マーカーを検出する。 |

## 静的検査とログの検査

| スクリプト | 主な対象 |
|---|---|
| `check-rt-config.py` | カーネル、CPU と IRQ 隔離、SSH とファイアウォール、kas の前提。 |
| `check-build-hardening.py` | 製品のビルド保護と、指定した場合は解決済み Kconfig。 |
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
