# BeagleV-Fire 設計図

基板とこのリポジトリの RT イメージは別の設計対象です。01–03・08–13 は公式資料、04–07 はこのリポジトリの設定を中心に図示しています。各図は SVG として表示でき、同じファイルを [diagrams.net](https://app.diagrams.net/) で開いて編集できます。

## 設計の見方

全体ブロック図で SoC と基板外の境界を確認できます。電源の供給経路、クロックとリセットの分配経路、外部端子の信号経路はそれぞれ別図に示し、共有バスの分岐点と物理ピンの位置を区別しています。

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
| [12 SPI NOR と Auto Update](12-spi-nor-autoupdate-layout.drawio.svg) | 128 Mbit の区画帯、Golden と Upgrade の容量、FPGA／HSS の更新 | [Microchip SPI Directory][spi-directory]、[Auto Update][auto-update]、[Linux ドライバー][auto-driver]、[公式配布物][gate-package] |
| [13 不揮発性メモリ](13-nonvolatile-memory-map.drawio.svg) | SoC 内部と基板上の媒体、各メモリの中身、起動・書き替え経路 | [MSS TRM][mss-trm]、[Fabric Guide][fabric-guide]、[Security Guide][security-guide]、[回路図][schematic] 7・8・16頁、[BOM][bom]、[固定 BSP DTS][dts] |
| [14 Auto Update の動作順序](14-autoupdate-sequence.drawio.svg) | SPI NOR への書込み、System Controller の選択と復旧、通常起動への移行 | [PolarFire SoC プログラミングガイド][programming]、[Linux 更新手順][mchp-linux]、[製品での扱い](../spi-nor-auto-update.md) |

## 図の一覧

### 図 01 基板全体

![基板全体](01-hardware-block.drawio.svg)

### 図 02 電源ツリー

![電源ツリー](02-power-tree.drawio.svg)

### 図 03 クロック・リセット分配

![クロック・リセット分配](03-clock-reset-distribution.drawio.svg)

### 図 04 起動と DDR の予約

![起動と DDR の予約](04-boot-chain-memory-map.drawio.svg)

### 図 05 eMMC の区画と RAUC 更新

![eMMC の区画と RAUC 更新](05-storage-ab-rauc-layout.drawio.svg)

### 図 06 RT の CPU・IRQ 配置と cgroup

![RT の CPU・IRQ 配置と cgroup](06-rt-cpu-irq-resource-isolation.drawio.svg)

### 図 07 ネットワークと AppArmor

![ネットワークと AppArmor](07-network-security-apparmor.drawio.svg)

### 図 08 Cape P8 全ピン

![Cape P8 全ピン](08-cape-p8.drawio.svg)

### 図 09 Cape P9 全ピン

![Cape P9 全ピン](09-cape-p9.drawio.svg)

### 図 10 Gateware と復旧

![ゲートウェアと復旧](10-gateware-recovery.drawio.svg)

### 図 11 信号とバスの配線

![信号とバスの配線](11-signal-bus-routing.drawio.svg)

### 図 12 SPI NOR と Auto Update

![SPI NOR と Auto Update](12-spi-nor-autoupdate-layout.drawio.svg)

### 図 13 不揮発性メモリ

![不揮発性メモリ](13-nonvolatile-memory-map.drawio.svg)

### 図 14 Auto Update の動作順序

![Linux の書込みから System Controller の更新・復旧と通常起動まで](14-autoupdate-sequence.drawio.svg)

## 図 12 の容量計算

- 物理容量: Rev A の U4 は回路図と BOM に基づく 128 Mbit の SPI NOR（16 MiB＝16,777,216 B）。[固定 BSP の DTS][dts] は `jedec,spi-nor` を指定し、区画や容量を固定しません。部品名のコメントは BeagleV-Fire の実装根拠にしていません。
- ファイル実測: BeagleBoard.org が配布する [`bbb.io-gateware` 1.20250721.0-0~trixie+20250721][gate-package] の `default/LinuxProgramming/` を展開し、`wc -c` で計測しました。`mpfs_bitstream.spi` は 2,382,112 B（FPGA と HSS を書く eNVM を含む。HSS を別ファイルとして加算しない）、`mpfs_dtbo.spi` は 4,924 B（別領域）。Microchip の[プログラミングガイド][programming] 表 1-5 の MPFS025T 用 2,361 KB は機種の参考値であり、この配布物の正確なバイト数としては使っていません。
- 論理配置: 4 KiB 消去単位を前提に、[固定 BSP の Auto Update ドライバー][auto-driver] が用いるスロット容量は `min(20 MiB, floor((16,777,216 − 1,024 − 1,048,576) / (3 × 4,096)) × 4,096)`＝5,238,784 B。Directory とデザイン情報の後、Golden は `0x00100400`（Microchip の[Linux 手順の配置例][mchp-linux]）、Upgrade は `0x005FF400`、IAP 予約は `0x00AFE400`、末尾余りは `0x00FFD400` からです。終端の `0x01000000` は含みません。これは DTS の固定 MTD パーティション表ではなく、実機には別の配置があり得ます。
- 収容判定: Golden にも実測した更新ファイルと同じサイズを見込むと、各スロットで 2,856,672 B、DTBO 用領域で 1,043,652 B の論理上の余裕があります。Directory 1,024 B と合わせて使用量は `1,024 + 4,924 + 2 × 2,382,112`＝4,770,172 B。容量との差 12,007,044 B には IAP 予約・整列の余りも含まれ、すべてが自由に割り当てられるわけではありません。
- 運用上の区別: 測定したパッケージの Linux 更新スクリプトは Golden を書かず、先頭から複数の消去ブロックを消去して Directory の先頭ポインターを 0 にします。したがって図の二重イメージは容量比較であり、公式パッケージが Golden を設置・維持するという意味ではありません。図の境界は論理オフセットで、消去ブロック境界とは一致しません。別の Golden を用意する場合は、実際のファイルサイズ・対象ボード・バージョン条件を確認し、実機の消去単位、更新時に保存すべき領域、Directory と復旧動作も検証してください。

## 図 13 の格納内容と書き替え

| メモリ | 中身・読み出し | 書き替え経路 |
|---|---|---|
| MPFS025T の eNVM（128 KiB） | 起動時に E51 が実行する HSS。eMMC 上の HSS payload とは別。 | FlashPro/JTAG、または SPI NOR から Microchip Auto Update で eNVM を含むイメージを反映。 |
| FPGA 構成セル（[SONOS][sonos]） | ファブリックの回路設定。通常起動のたびに外部からビットストリームを転送する必要はない。 | FlashPro/JTAG、または SPI NOR から Microchip Auto Update でファブリックをプログラム。 |
| μPROM | ファブリックが読む定数・初期化データ用。搭載機能であり、この基板の内容は未確認。 | 対象のビットストリームを FPGA にプログラムする際に書き替え。 |
| sNVM（56 KiB、256 B × 224 ページ） | [221 ページがユーザー用][snvm]。初期化・セキュリティ関連データ用で、対応デバイスでは USK による認証を選択可能。基板の格納内容は未確認。 | 対象のビットストリームで初期設定、または実行時に System Services。ROM 指定ページは実行時には書けない。 |
| Factory / User Security Segments | 工場・ユーザーのアクセス制御ロックを保持。この基板の設定値や鍵の投入状況は未確認。 | 工場領域は工場設定。ユーザー領域の永続変更は権限・ロック条件を満たす対応ビットストリーム。 |
| U4 SPI NOR（128 Mbit／16 MiB） | Directory、DTBO、FPGA＋HSS 更新イメージ。Golden は用意した場合のみ（図 12）。 | Linux の firmware upload／MTD で書き込む。その後 Auto Update が SoC 内部に反映する。 |
| U3 eMMC（16 GB） | 製品 GPT 10 区画に次段起動用 payload、U-Boot 冗長環境、Boot/Root/Verity A/B、Btrfs `/data` など（図 05）。 | HSS の USB MSC 経由でホストから全体展開。Linux の RAUC は非稼働スロットへ更新し、通常データは `/data` へ書く。 |
| J2 microSD | カード次第。復旧用ファイルや任意のデータを置けるが、製品の通常起動媒体とは区別する。 | カード差し替え、外部カードリーダー、または Linux の SPI 経由のブロックデバイス。 |
| U22 EEPROM（FT24C32A-ELRT、4 KiB） | I²C1 の `0x50` にある基板上の EEPROM。工場出荷時の内容は未確認で、基板 ID や Cape ID 専用とは断定しない。 | Linux の AT24 ドライバーによる I²C 書き込み。書き込み保護と権限に従う。 |

本リポジトリの dev・release・SGL は共通カーネル断片で `CONFIG_POLARFIRE_SOC_AUTO_UPDATE=y` を指定し、固定 BSP の DTS が System Controller に SPI NOR を関連付けています。公式の BeagleV-Fire 更新手順もこの経路を利用します。ただし Kconfig だけで実機への設定済みを保証するものではありません。ドライバーは現在のGatewareが Auto Update 対応と応答した場合にのみ `/sys/class/firmware/mpfs-auto-update` を登録します。実機の現在値と Golden の有無は未確認です。

## 読み方と検証範囲

- 根拠は [公式ガイド][guide] の基板・設計・拡張・起動・Gateware・サポートと、基板 Rev A の[公式回路図全17頁][schematic]。図は設計を説明するもので、製造用回路図や実測結果を置き換えません。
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
[spi-directory]: https://onlinedocs.microchip.com/oxy/GUID-65832D2D-A20D-4181-ADDB-EA51D3338D9A-en-US-4/GUID-228E386E-14AD-42A9-8CEE-2E6BD39EC14E.html
[auto-update]: https://onlinedocs.microchip.com/oxy/GUID-65832D2D-A20D-4181-ADDB-EA51D3338D9A-en-US-4/GUID-E5FE29AD-82A1-4F8C-9971-25CA40BD5D97.html
[auto-driver]: https://github.com/linux4microchip/linux/blob/67291e4c8d402f37a4f9e92a029d150f0c432380/drivers/firmware/microchip/mpfs-auto-update.c
[mchp-linux]: https://github.com/polarfire-soc/polarfire-soc-documentation/blob/master/how-to/re-programming-the-fpga-from-linux.md
[programming]: https://ww1.microchip.com/downloads/aemDocuments/documents/FPGA/ProductDocuments/UserGuides/PolarFire_FPGA_and_PolarFire_SoC_FPGA_Programming_User_Guide_VB.pdf
[mss-trm]: https://www.microchip.com/content/dam/mchp/documents/FPGA/ProductDocuments/ReferenceManuals/PolarFire_SoC_FPGA_MSS_Technical_Reference_Manual_VC.pdf
[fabric-guide]: https://onlinedocs.microchip.com/oxy/GUID-A24E5843-5F7D-4E27-982B-8490F03A92EB-en-US-8/GUID-DC1A5C65-31D8-412E-986E-4660D12FA9D2.html
[security-guide]: https://onlinedocs.microchip.com/oxy/GUID-DF33D7C4-5604-4C6B-92AF-8C864323C016-en-US-14/GUID-87759E8C-9D51-49FE-8F47-203A2F2B75D2.html
[snvm]: https://www.microchip.com/content/dam/mchp/documents/FPGA/ProductDocuments/UserGuides/Microchip_PolarFire_FPGA_and_PolarFire_SoC_FPGA_Security_User_Guide_VA%20%282%29.pdf
[sonos]: https://www.microchip.com/content/dam/mchp/documents/FPGA/ApplicationNotes/ApplicationNotes/Microchip_PolarFire_FPGAs_for_Safety_Critical__AC478_Application_Note.pdf
[gate-package]: https://debian.beagle.cc/riscv64/pool/main/b/bbb.io-gateware/bbb.io-gateware_1.20250721.0-0~trixie+20250721_all.deb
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
