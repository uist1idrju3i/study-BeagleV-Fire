# BeagleV-Fire 設計図

基板とこのリポジトリの RT イメージは別の設計対象です。01–03・08–11 は公式資料、04–07 はこのリポジトリの設定を中心に図示しています。各図は SVG として表示でき、同じファイルを [diagrams.net](https://app.diagrams.net/) で開いて編集できます。

## 設計の見方

まず全体ブロック図で SoC と基板外の境界を確認します。次に電源の**供給経路**、クロックとリセットの**分配経路**、外部端子の**信号経路**を別図で追います。共有バスの分岐点と物理ピンの位置も区別します。

製品側では、起動側の試行と更新側の書き込みを別のフローにし、DDR と GPT の順序は帯で示します。CPU 番号は4本のレーンに分け、ネットワークではパケットが通る境界と、サービスに適用される AppArmor ポリシーの関係を分けます。通常の更新・eMMC 再展開・JTAG 復旧は同じフローではありません。

赤は電源、紫はクロック、青は高速信号や通信、緑はストレージやデータ、茶は制御・低速信号、灰色の破線枠は境界です。各図に使用色の凡例を掲載しています。起動・更新図の矢印は実行順序、ピン配置図の引出線は実端子と表記の対応であり、電流の向きや新たな配線を表すものではありません。

## 図の構成と出典

| 図 | 確認すること | 主な出典 |
|---|---|---|
| [01 基板全体](01-hardware-block.drawio.svg) | SoC、RAM、eMMC、ネットワーク、USB、拡張、操作・デバッグの境界 | [Overview][intro]、[Design][design]、[回路図][schematic] 2、6–17頁、[BOM][bom] |
| [02 電源ツリー](02-power-tree.drawio.svg) | 5 V 入力保護、レギュレータ、電源レールと代表負荷、PG/EN | [回路図][schematic] 3、5–17頁、[BOM][bom] |
| [03 クロック・リセット分配](03-clock-reset-distribution.drawio.svg) | 基準クロック、手動リセット、電源投入時のリセット、watchdog の境界 | [回路図][schematic] 5、8–12、15–17頁、[Gateware Design][gateware]、[watchdog 設定][watchdog] |
| [04 起動・DDR 予約](04-boot-chain-memory-map.drawio.svg) | HSS、A/B 選択、initramfs、検証済みルート、クラッシュログの寿命 | [Quick Start][quick]、[U-Boot][boot]、[initramfs][verity]、[固定 BSP DTS][dts]、[ramoops パッチ][ramoops] |
| [05 eMMC・RAUC 更新](05-storage-ab-rauc-layout.drawio.svg) | 全10区画、署名済み更新、失敗時の切戻し、共有データ | [Wic][wic]、[RAUC 設定][rauc]、[製品ストレージ説明][storage] |
| [06 RT・IRQ・cgroup](06-rt-cpu-irq-resource-isolation.drawio.svg) | CPU・IRQ の担当、LED プロセスとワーカーの違い、保守の優先度 | [RT 設定][rt]、[IRQ スクリプト][irq]、[LED 設定と実装][led]、[slice 設定][slices] |
| [07 ネットワーク・保護境界](07-network-security-apparmor.drawio.svg) | IPv4/IPv6 通信、PQC 鍵交換、DNS・時刻、AppArmor と更新署名 | [ネットワーク設定][network]、[AppArmor][apparmor]、[RAUC 設定][rauc]、[製品ストレージ説明][storage] |
| [08 Cape P8 全ピン](08-cape-p8.drawio.svg) | 全46端子の番号、SoC ボールまたは固定信号、公式 DEFAULT の用途 | [Expansion: P8][expansion]、[回路図][schematic] 17頁 |
| [09 Cape P9 全ピン](09-cape-p9.drawio.svg) | 全46端子の番号、SoC ボールまたは固定信号、公式 DEFAULT の用途 | [Expansion: P9][expansion]、[回路図][schematic] 16–17頁 |
| [10 ゲートウェア・復旧](10-gateware-recovery.drawio.svg) | MSS と Fabric の接点、ゲートウェアと DT overlay の組、復旧経路 | [Demos and Tutorials][demos]、[Gateware Design][gateware]、[Quick Start][quick] |
| [11 信号・バス配線](11-signal-bus-routing.drawio.svg) | MSS/Fabric 境界、I²C/SPI の共有ネット、差動ペアと拡張配線 | [Expansion][expansion]、[回路図][schematic] 4、7–17頁 |

## 読み方と検証範囲

- 根拠は [公式ガイド][guide] の基板・設計・拡張・起動・ゲートウェア・サポートと、基板 Rev A の[公式回路図全17頁][schematic]。図は設計を説明するもので、製造用回路図や実測結果を置き換えません。
- 公式概要と回路図の記載が一致しない箇所では、現物の版を別途確認してください。たとえば J1 は概要では「Barrel jack」ですが、Rev A の回路図と BOM は2ピン端子台です。Ethernet PHY は概要と型番が異なるため、図には回路図9頁と BOM の部品を記載しています。M.2 ソケットの端子名だけでは基板に当該バスが配線済みとは判断しません。
- P8/P9 は物理端子をすべて表示し、論理用途は公式表の DEFAULT のみを併記します。GPIOS・ROBOTICS・カスタムゲートウェアの機能は公式表と実際のビットストリームで確認してください。電源ピンは 3.3 V ロジックという規則の対象外です。
- メモリ範囲・eMMC 区画は縮尺なし。FIT の CRC32 と dm-verity は起動媒体自体の認証ではありません。RAUC のバンドル署名とは別の保護境界です。RT 遅延、電源断耐性、実際のピン多重化やデバイス列挙は実機で検証してください。

図 08・09 は BeagleBoard.org の [Expansion][expansion] の表から、端子番号・固定信号・SoC ボール・DEFAULT の列を抽出して並べ直したものです。同図は原資料と同じ [CC BY-SA 4.0][cc] で提供します。

[guide]: https://docs.beagleboard.org/boards/beaglev/fire/index.html
[cc]: https://creativecommons.org/licenses/by-sa/4.0/
[intro]: https://docs.beagleboard.org/boards/beaglev/fire/01-introduction.html
[quick]: https://docs.beagleboard.org/boards/beaglev/fire/02-quick-start.html
[design]: https://docs.beagleboard.org/boards/beaglev/fire/03-design.html
[expansion]: https://docs.beagleboard.org/boards/beaglev/fire/04-expansion.html
[demos]: https://docs.beagleboard.org/boards/beaglev/fire/05-demos.html
[gateware]: https://docs.beagleboard.org/boards/beaglev/fire/demos-and-tutorials/gateware/index.html
[schematic]: https://openbeagle.org/beaglev-fire/beaglev-fire/-/blob/7bde456f5fc8be4a3f52ff5f23989ed080291504/BeagleV-Fire_sch.pdf
[bom]: https://openbeagle.org/beaglev-fire/beaglev-fire/-/blob/7bde456f5fc8be4a3f52ff5f23989ed080291504/design/BeagleV-Fire_BOM.csv
[dts]: https://github.com/linux4microchip/linux/blob/67291e4c8d402f37a4f9e92a029d150f0c432380/arch/riscv/boot/dts/microchip/mpfs-beaglev-fire.dts
[watchdog]: https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/rt-config/files/10-bv-watchdog.conf
[boot]: https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/storage/files/bv-ab-boot.cmd
[verity]: https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/storage/files/bv-verity-init
[ramoops]: https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-kernel/linux/files/0001-riscv-dts-beaglev-fire-reserve-ramoops.patch
[wic]: https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/storage/wic/beaglev-fire-emmc-ab.wks.in
[rauc]: https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/rauc/files/system.conf
[storage]: ../storage-rauc.md
[rt]: https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-kernel/linux/files/bv-rt.cfg
[irq]: https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/network/files/bv-ethernet-irq
[led]: https://github.com/uist1idrju3i/study-BeagleV-Fire/tree/main/meta-beaglev-rt/recipes-core/rt-led/files
[slices]: https://github.com/uist1idrju3i/study-BeagleV-Fire/tree/main/meta-beaglev-rt/recipes-core/rt-config/files
[network]: https://github.com/uist1idrju3i/study-BeagleV-Fire/tree/main/meta-beaglev-rt/recipes-core/network/files
[apparmor]: https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/apparmor/files/bv-applications.apparmor
