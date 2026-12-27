# study-BeagleV-Fire

[![Ask DeepWiki](https://deepwiki.com/badge.svg)](https://deepwiki.com/uist1idrju3i/study-BeagleV-Fire)

BeagleV-Fire 向けに、Yocto Project でリアルタイム Linux（`PREEMPT_RT`）を構築・検証するプロジェクトです。

ドキュメントは [GitHub Pages（`docs/`）](docs/index.md) で公開します。

## 対象ハードウェア

BeagleV-Fire（Rev A）は Microchip PolarFire SoC `MPFS025T-FCVG484E` を搭載した RISC-V + FPGA シングルボードコンピュータです。

| 項目 | 仕様 |
|---|---|
| SoC | Microchip PolarFire SoC `MPFS025T-FCVG484E`（RV64GC x4 + RV64IMAC x1 + PolarFire FPGA） |
| メモリ | 2 GB LPDDR4（1866 MHz / 3733 Mbps） |
| ストレージ | 16 GB eMMC（Kingston）、microSD スロット、SPI Flash（Gateware / HSS 用） |
| 有線ネットワーク | Gigabit Ethernet（Realtek `RTL8211F-VD-CG` PHY、RJ-45） |
| 拡張インターフェース | P8 / P9 Cape ヘッダ（各 46 ピン、3.3 V）、M.2 Key E（PCIe）、SYZYGY、22 ピン MIPI CSI、16 bit ADC |
| 電源・書込み・デバッグ | USB-C（5 V / 3 A、DFU / USB マスストレージ書込み対応）、バレルジャック、6 ピン UART、JTAG |

## 採用するソフトウェア基盤（計画）

旧 `polarfire-soc/meta-polarfire-soc-yocto-bsp` はアーカイブ済みのため、Microchip 公式の現行 BSP である `linux4microchip/meta-mchp` を基盤とします。

| 要素 | 採用予定 | 備考 |
|---|---|---|
| Yocto Project | Wrynose 6.0 LTS | `kas` / `kas-container` でレイヤーのコミットを固定 |
| BSP レイヤー | `linux4microchip/meta-mchp`（`linux4microchip-2026.10.1`） | `meta-mchp-polarfire-soc-bsp` + `meta-mchp-polarfire-soc-community` |
| マシン定義 | `MACHINE = "beaglev-fire"` | `mpfs-beaglev-fire.dtb`、`beaglev_fire_defconfig` |
| Linux カーネル | `linux-mchp` 6.18.54 + `CONFIG_PREEMPT_RT=y` | Linux 6.12 以降で RISC-V の `PREEMPT_RT` はメインライン化済み |
| ブート構成 | HSS -> U-Boot（2026.07-mchp） -> FIT Image | 標準イメージは BSP の Wic、RT イメージは [eMMC A/B 構成](docs/storage-rauc.md) |

## 開発計画

| フェーズ | 内容 |
|---|---|
| フェーズ 0 | 公式仕様の調査、`README.md` と `docs/` トップページの整備 |
| フェーズ 1 | `kas` による `beaglev-fire` 標準イメージのビルド基盤と静的検査 CI の構築 |
| フェーズ 2 | `CONFIG_PREEMPT_RT=y` カーネルフラグメントと `rt-tests` を含む RT イメージの構築 |
| フェーズ 3 | 実機での `cyclictest` 遅延測定と CPU 分離・IRQ チューニングの記録 |
| フェーズ 4 | eMMC A/B・dm-verity・RAUC オンライン／オフライン更新と初期書込み |

## ドキュメントと出典

ドキュメント本体は [GitHub Pages トップページ（`docs/index.md`）](docs/index.md) から参照します。仕様の出典は [BeagleV-Fire 公式ドキュメント](https://docs.beagleboard.org/boards/beaglev/fire/index.html)、[OpenBeagle ハードウェア設計リポジトリ](https://git.beagleboard.org/beaglev-fire/beaglev-fire)、[Microchip Yocto Project BSP（`linux4microchip/meta-mchp`）](https://github.com/linux4microchip/meta-mchp) です。

## ライセンス

[BSD 3-Clause License](LICENSE)
