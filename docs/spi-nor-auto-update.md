# PolarFire SoC の SPI NOR Auto Update

Auto Update は、PolarFire SoC の System Controller が外部 SPI NOR に置いたプログラミングイメージを読み、FPGA の構成と、イメージに含まれる eNVM の内容を書き替える機能です。BeagleV-Fire では eNVM に HSS（Hart Software Services）が入ります。eMMC 上の U-Boot ペイロード、FIT、Linux のルートファイルシステムはこの更新の対象外です。RT 製品でこれらのうち FIT とルートファイルシステムなどを更新する仕組みは、[RAUC の A/B 更新](storage-rauc.md)です。

![SoC 内外の不揮発性メモリと書込み経路](diagrams/13-nonvolatile-memory-map.drawio.svg)

## いつ更新するか

[Microchip の PolarFire FPGA and PolarFire SoC FPGA Programming User Guide][guide]（DS50003191L、3.4.3 節）は、空のデバイスと設定済みデバイスを区別しています。空のデバイスでは、SPI Master モードで電源投入またはリセット時に自動プログラミングが始まります。設定済みデバイスからの更新は、アプリケーションによる Auto Update の System Service 要求が起点です。Linux の `reboot` を更新のきっかけにする [Microchip の手順][linux] では、HSS の `COLDREBOOT_TRY_AUTO_UPDATE` が必要です。すべてのリセットで常に再プログラムするわけではありません。

System Controller は SPI Directory の先頭 2 エントリが指す候補を読み、ビットストリームの Bits/Version と現在の Design Version を比較します。更新する候補があれば認証し、条件を満たすイメージをプログラムします。SPI NOR 上の候補同士では新しいものを優先しますが、稼働中より新しい版だけを許可するとは限りません。Microchip の表 3-12 には、Back Level Protection が無効の場合に旧版を選ぶ例もあります。更新に成功すると、再起動後に新しい構成で HSS、U-Boot、Linux の順に進みます。

プログラミング失敗時は新しい候補を 1 回再試行し、それでも失敗すると、利用できる古い候補（Golden Image 運用では Golden）を試します。Golden がない場合や復旧後もデバイスが未設定のままの場合、正常起動は保証されません。JTAG と FlashPro から復旧できるように備えます。実行中のプログラミングが電源断で中断された場合の再試行と、SPI NOR へのファイル転送中の電源断は別です。後者では Directory や更新ファイルが不完全な場合があります。

![Linux の書込みと System Controller の更新・復旧シーケンス](diagrams/14-autoupdate-sequence.drawio.svg)

## SPI NOR の容量と配置

BeagleV-Fire Rev A の U4 は [回路図][schematic] と [BOM][bom] で確認できる 128 Mbit（16 MiB）の SPI NOR です。アドレスは `0x000000` から `0xFFFFFF` までです。ガイドの 11.2 節によると、SPI Directory は先頭の 1 KiB で、各 4 B のエントリにプログラミングイメージの開始アドレスを置きます。Design Version は Directory ではなくイメージに入ります。ガイドのレイアウト例や IAP（In-Application Programming）用の空エントリの扱いを、この基板固有の配置と混同しないでください。

下表は [固定 BSP のドライバー][driver] の配置計算を 16 MiB・消去単位 4 KiB の条件に当てはめた例です。開始位置はイメージの論理配置で、消去ブロック境界や実機から読み取った MTD の区画ではありません。

| 開始位置 | 領域 | 役割 |
|---|---|---|
| `0x000000` | SPI Directory（1 KiB） | Linux ドライバーはエントリ 1（オフセット `0x04`）を Upgrade に設定し、エントリ 2（`0x08`）を空にします。 |
| `0x000400` | デザイン情報（1 MiB） | DTBO など、プログラミングイメージとは別のデータ。 |
| `0x100400` | Golden の配置例 | エントリ 0 が指す復旧イメージ。別途準備した場合だけ利用できます。 |
| `0x5FF400` | Upgrade | 固定 BSP のドライバーが更新イメージを書き込む位置。 |
| `0xAFE400` | IAP 用の予約枠 | 3 枠目の計算上の位置。通常の Linux アップロードでは選択しません。 |
| `0xFFD400` | 末尾余り | `0x1000000` の直前まで。 |

1 KiB と 1 MiB を除いた容量を 3 等分し、消去単位に切り下げます。ドライバーは 1 枠を最大 20 MiB に制限しますが、この計算例では **5,238,784 B/枠**です。図 12 の確認に使った BeagleBoard.org の配布物では `mpfs_bitstream.spi` が 2,382,112 B、`mpfs_dtbo.spi` が 4,924 B です。HSS 向け eNVM の内容は前者に含まれます。同寸法の Golden を仮定すると各イメージは 1 枠に収まり、DTBO も 1 MiB の領域に収まります。配布物の版と測定方法は[図 12 の容量計算](diagrams/README.md#図-12-の容量計算)を参照してください。

![16 MiB の SPI NOR の論理配置](diagrams/12-spi-nor-autoupdate-layout.drawio.svg)

## Linux からの書込み

RT 製品の dev、release、SGL のカーネル設定は `CONFIG_POLARFIRE_SOC_AUTO_UPDATE=y` です。[固定 BSP の DTS][dts] は System Controller を SPI NOR に関連付けます。ドライバーは SPI NOR に接続でき、System Controller への照会で現在の構成が対応していると確認できた場合だけ、`/sys/class/firmware/mpfs-auto-update` を登録します。

Microchip の手順では、ファームウェアアップロード用の `loading` に `1`、`data` に対象ボード用のイメージ、最後に `loading` に `0` を渡します。ドライバーは MTD 経由で Directory と Upgrade を更新し、System Controller にイメージの検証を依頼します。これは SPI NOR への書込みであり、FPGA や eNVM をこの場で更新する処理ではありません。書込み完了と検証結果をログで確認してから、対応する再起動経路で適用します。

通常のアップロードは Golden を作りません。BeagleBoard.org の配布スクリプトには、更新前に SPI NOR の先頭を消去して Golden のポインターを消す版があります。Golden を使う構成では、そのポインターとイメージの両方が保持される手順かを確認してください。

## 実機で確認すること

1. Libero の SPI Flash 設定で `Enable Auto Update` を確認し、Design Version と Back Level Protection の設定を記録します。Linux から再起動で適用するなら、HSS の設定も確認します。
2. SPI NOR の検出容量、消去単位、Directory、アップロード用のパスを確認します。Golden を使う場合は、対象基板で起動確認したイメージを事前に用意し、FlashPro と JTAG の復旧経路を確保します。
3. 正常更新と同一版で更新しない場合を確認します。更新の前後で、アップロード結果、起動時のシリアルログ、FPGA と HSS の版、Linux の起動結果を記録します。
4. 復旧を確認する場合は、書き直せる試験機で、更新失敗からの再試行と Golden の適用を確認します。Linux のサービスが失敗しただけでは、Auto Update の復旧試験になりません。

この文書は固定 BSP と公式資料に基づく説明です。実機の設定、Golden の有無、書込みや復旧の成否は確認していません。

[guide]: https://ww1.microchip.com/downloads/aemDocuments/documents/FPGA/ProductDocuments/UserGuides/PolarFire_FPGA_and_PolarFire_SoC_FPGA_Programming_User_Guide_VB.pdf
[linux]: https://github.com/polarfire-soc/polarfire-soc-documentation/blob/master/how-to/re-programming-the-fpga-from-linux.md
[schematic]: https://openbeagle.org/beaglev-fire/beaglev-fire/-/blob/7bde456f5fc8be4a3f52ff5f23989ed080291504/BeagleV-Fire_sch.pdf
[bom]: https://openbeagle.org/beaglev-fire/beaglev-fire/-/blob/7bde456f5fc8be4a3f52ff5f23989ed080291504/design/BeagleV-Fire_BOM.csv
[driver]: https://github.com/linux4microchip/linux/blob/67291e4c8d402f37a4f9e92a029d150f0c432380/drivers/firmware/microchip/mpfs-auto-update.c
[dts]: https://github.com/linux4microchip/linux/blob/67291e4c8d402f37a4f9e92a029d150f0c432380/arch/riscv/boot/dts/microchip/mpfs-beaglev-fire.dts
