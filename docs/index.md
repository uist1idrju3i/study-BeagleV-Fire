# BeagleV-Fire 向け Yocto Linux（PREEMPT_RT）ドキュメント

BeagleV-Fire（Microchip PolarFire SoC `MPFS025T-FCVG484E`）上で動作する、Yocto Project ベースのリアルタイム組み込み Linux（`PREEMPT_RT`）の設計・構築・検証ドキュメントです。

[DeepWiki でリポジトリの解説を読む](https://deepwiki.com/uist1idrju3i/study-BeagleV-Fire)

## このプロジェクトの目的

Yocto Project 6.0 LTS（Wrynose）と Microchip 公式 BSP（`linux4microchip/meta-mchp`）を `kas` で固定し、再現可能なビルド環境を整えます。カーネルには Linux 6.18 LTS（`linux-mchp` 6.18.54）を採用し、外部 RT パッチに依存せず RISC-V 向け `CONFIG_PREEMPT_RT=y` を有効化する方針です。ビルド設定、起動確認、`cyclictest` の遅延測定、FPGA Gateware との連携手順は条件と生データ付きで `docs/` に記録します。

## 対象ボードの概要

BeagleV-Fire は 4 コアの RV64GC アプリケーションプロセッサ、1 コアの RV64IMAC モニタコア、PolarFire FPGA ファブリックを 1 チップに統合した SBC です。

| 項目 | 仕様 |
|---|---|
| SoC | Microchip PolarFire SoC `MPFS025T-FCVG484E` |
| メモリ | 2 GB LPDDR4（1866 MHz / 3733 Mbps） |
| ストレージ | 16 GB eMMC、microSD スロット、SPI Flash |
| ネットワーク | Gigabit Ethernet（Realtek `RTL8211F-VD-CG`） |
| 拡張・I/O | P8 / P9 Cape ヘッダ（3.3 V）、M.2 Key E、SYZYGY、MIPI CSI、16 bit ADC |
| 書込み・デバッグ | USB-C（5 V / 3 A、DFU 書込み対応）、6 ピン UART、JTAG |

> **ハードウェア上の注意**: P8 / P9 ヘッダの信号電圧は 3.3 V です。5 V 信号の接続や、ボード未通電時の I/O ピンへの電圧印加は SoC を破損させます。

![基板全体](diagrams/01-hardware-block.drawio.svg)

## ソフトウェア構成と起動の流れ

Microchip 公式の `meta-mchp`（`linux4microchip-2026.10.1`）が提供する `MACHINE = "beaglev-fire"` を出発点とします。

```text
HSS (eNVM / SPI Flash)
  -> U-Boot (beaglev_fire_defconfig / boot.scr)
    -> FIT Image (Linux 6.18.54 PREEMPT_RT + mpfs-beaglev-fire.dtb)
      -> Root Filesystem (eMMC Wic イメージ)
```

FPGA ファブリックと MSS（Microprocessor Subsystem）のピン割り当てや APB/AXI ペリフェラルは Gateware が定義します。カーネルは `linux-mchp_6.18.bb`（Linux 6.18.54）に `CONFIG_PREEMPT_RT=y` のフラグメントを適用する計画です。

通信ドロップ監視は `multi-user.target` の到達後に実行します。以降は、前回の計測が終わってから 1 分後に次の計測を予約します。

## 標準 SDK から製品構成への変更

| 文書 | 調べられる内容 |
|---|---|
| [比較の範囲と方法](product-reference-plan.md) | 標準 SDK の定義、調査の順序、実効値と要求値の違い。 |
| [ビルド構成とコンパイラ設定](build-options.md) | SDK・dev・release・SGL の違い、レイヤーとフラグ、パッケージ。 |
| [起動引数と FIT](boot-and-fit.md) | U-Boot、A/B 選択、起動引数、圧縮とチェックサム。 |
| [製品カーネルの設定](kernel-configuration.md) | Kconfig の要求値と用途、ramoops 用メモリの予約。 |
| [RT の CPU 配置と sysctl](rt-and-sysctl.md) | CPU と IRQ の割当て、カーネルの実行時設定。 |
| [systemd のサービス別設定](systemd-units.md) | unit と drop-in の設定値、資源上限、隔離、再起動条件。 |
| [eMMC 初期書込みと RAUC 更新](storage-rauc.md) | 10 区画、更新と切戻し、ログと保守。 |
| [PolarFire SoC の SPI NOR Auto Update](spi-nor-auto-update.md) | FPGA・HSS の更新、SPI NOR の配置、Golden による復旧条件。 |
| [ネットワークとアクセス制御](network-and-security.md) | IPv4・IPv6、SSH、DNS、時刻同期、AppArmor。 |
| [CI と検証範囲](verification-and-ci.md) | 既存の検査、ホストと実機で切り分ける項目。 |
| [QEMU と実機の段階検証](next-stage-qualification.md) | 合格条件、採取するログ、試験の中止条件。 |

## 設計図と開発計画

[BeagleV-Fire 設計図](diagrams/README.md)では、公式回路図に基づく基板・P8/P9 の配線と、このリポジトリの起動・更新・RT・ネットワーク設計を確認できます。

今後のフェーズに合わせて、以下の文書を `docs/` 配下へ順次追加します。

| フェーズ | 内容 | 状態 |
|---|---|---|
| フェーズ 0 | 公式仕様の調査、`README.md` と本トップページの作成 | 進行中 |
| フェーズ 1 | `kas` 構成、Yocto 標準ビルド手順、静的検査 CI | 未着手 |
| フェーズ 2 | `PREEMPT_RT` カーネル構成とドライバ互換性検証 | 未着手 |
| フェーズ 3 | `cyclictest` による遅延測定と CPU 分離・IRQ チューニング | 未着手 |
| フェーズ 4 | [eMMC A/B・RAUC 更新・初期書込み](storage-rauc.md) | 実機検証前 |

## 公式リンク

- [BeagleV-Fire 公式ドキュメント](https://docs.beagleboard.org/boards/beaglev/fire/index.html)
- [BeagleV-Fire デモ・チュートリアル（Gateware / 書込み）](https://docs.beagleboard.org/boards/beaglev/fire/05-demos.html)
- [BeagleV-Fire 設計リポジトリ（OpenBeagle）](https://git.beagleboard.org/beaglev-fire/beaglev-fire)
- [Microchip Yocto Project BSP（`linux4microchip/meta-mchp`）](https://github.com/linux4microchip/meta-mchp)
- [本リポジトリ（GitHub）](https://github.com/uist1idrju3i/study-BeagleV-Fire)
