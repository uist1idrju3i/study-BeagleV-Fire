# BeagleV-Fire 設計図

基板とこのリポジトリの RT イメージは別の設計対象です。01–03・08–10 は公式資料、04–07 はこのリポジトリの設定を中心に図示しています。各図は SVG として表示でき、同じファイルを [diagrams.net](https://app.diagrams.net/) で開いて編集できます。

## 図の構成と出典

| 図 | 確認すること | 主な出典 |
|---|---|---|
| [01 基板全体](01-hardware-block.drawio.svg) | SoC、RAM、eMMC、ネットワーク、USB、拡張、操作・デバッグの境界 | [Overview][intro]、[Design][design]、[回路図][schematic] 2、6–17頁、[BOM][bom] |
| [02 電源・クロック・リセット](02-power-clock-reset.drawio.svg) | 入力保護、電源レールと起動順、基準クロック、リセットと watchdog の区別 | [回路図][schematic] 3、5、8–12、16–17頁、[Gateware Design][gateware]、[watchdog 設定][watchdog] |
| [03 拡張 I/O・I²C](03-expansion-io-pinout.drawio.svg) | コネクタ配線と論理機能の区別、共有バスと電圧境界 | [Expansion][expansion]、[回路図][schematic] 4、8–17頁 |
| [04 起動・DDR 予約](04-boot-chain-memory-map.drawio.svg) | HSS、A/B 選択、initramfs、検証済みルート、クラッシュログの寿命 | [Quick Start][quick]、[U-Boot][boot]、[initramfs][verity]、[固定 BSP DTS][dts]、[ramoops パッチ][ramoops] |
| [05 eMMC・RAUC 更新](05-storage-ab-rauc-layout.drawio.svg) | 全10区画、署名済み更新、失敗時の切戻し、共有データ | [Wic][wic]、[RAUC 設定][rauc]、[製品ストレージ説明][storage] |
| [06 RT・IRQ・cgroup](06-rt-cpu-irq-resource-isolation.drawio.svg) | CPU・IRQ の担当、LED プロセスとワーカーの違い、保守の優先度 | [RT 設定][rt]、[IRQ スクリプト][irq]、[LED 設定と実装][led]、[slice 設定][slices] |
| [07 ネットワーク・保護境界](07-network-security-apparmor.drawio.svg) | IPv4/IPv6 通信、PQC 鍵交換、DNS・時刻、AppArmor と更新署名 | [ネットワーク設定][network]、[AppArmor][apparmor]、[RAUC 設定][rauc]、[製品ストレージ説明][storage] |
| [08 Cape P8 全ピン](08-cape-p8.drawio.svg) | 全46端子の番号、SoC ボールまたは固定信号、公式 DEFAULT の用途 | [Expansion: P8][expansion]、[回路図][schematic] 17頁 |
| [09 Cape P9 全ピン](09-cape-p9.drawio.svg) | 全46端子の番号、SoC ボールまたは固定信号、公式 DEFAULT の用途 | [Expansion: P9][expansion]、[回路図][schematic] 16–17頁 |
| [10 ゲートウェア・復旧](10-gateware-recovery.drawio.svg) | MSS と Fabric の接点、ゲートウェアと DT overlay の組、復旧経路 | [Demos and Tutorials][demos]、[Gateware Design][gateware]、[Quick Start][quick] |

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
[watchdog]: ../../meta-beaglev-rt/recipes-core/rt-config/files/10-bv-watchdog.conf
[boot]: ../../meta-beaglev-rt/recipes-core/storage/files/bv-ab-boot.cmd
[verity]: ../../meta-beaglev-rt/recipes-core/storage/files/bv-verity-init
[ramoops]: ../../meta-beaglev-rt/recipes-kernel/linux/files/0001-riscv-dts-beaglev-fire-reserve-ramoops.patch
[wic]: ../../meta-beaglev-rt/recipes-core/storage/wic/beaglev-fire-emmc-ab.wks.in
[rauc]: ../../meta-beaglev-rt/recipes-core/rauc/files/system.conf
[storage]: ../storage-rauc.md
[rt]: ../../meta-beaglev-rt/recipes-kernel/linux/files/bv-rt.cfg
[irq]: ../../meta-beaglev-rt/recipes-core/network/files/bv-ethernet-irq
[led]: ../../meta-beaglev-rt/recipes-core/rt-led/files/
[slices]: ../../meta-beaglev-rt/recipes-core/rt-config/files/
[network]: ../../meta-beaglev-rt/recipes-core/network/files/
[apparmor]: ../../meta-beaglev-rt/recipes-core/apparmor/files/bv-applications.apparmor
