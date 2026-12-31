# eMMC 初期書込みと RAUC 更新

RT イメージの格納先は BeagleV-Fire の 16 GB eMMC です。HSS が eMMC 上の U-Boot ペイロードを読み込み、U-Boot が冗長環境の起動順と残り回数を参照して A または B の FIT を起動します。各スロットの FIT に対応する dm-verity ルートハッシュがあり、initramfs は検証済みの SquashFS だけをマウントします。

FIT のカーネルと `cpio.lz4` 形式の initramfs は LZ4 のレベル 12 で圧縮します。ルートファイルシステムの SquashFS と RAUC バンドルを包む SquashFS も LZ4 で圧縮します。

A/B で共有する `/data` は Btrfs です。新規イメージでは xxhash をチェックサムに使います。RAUC の状態は `/data/rauc` に保存します。起動初期のジャーナルの保存先は RAM です。`/data` のマウント後に `/data/journal` へ移します。ジャーナルの容量設定は RAM が 32 MiB、永続側が 128 MiB です。永続側は圧縮し、同期間隔を 5 分に設定します。圧縮スワップは総 RAM の半分を使う zram です。最後のパーティションとバックアップ GPT の間は 512 MiB 以上を未割当てのまま残します。

## ビルドと署名

RAUC の CA と署名鍵には ML-DSA-87、バンドルの CMS ダイジェストには SHA-512 を使います。鍵の生成には OpenSSL 3.5 以降が必要です。手順は [共通鍵の作成](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/key/README.md) を参照してください。

このリポジトリは学習用のため、RAUC の root CA・署名鍵・SSH 公開鍵を開発版・リリース版・SGL 版で共用します。署名鍵は Git や対象イメージに含めません。ビルドに使うローカルディレクトリには、公開 CA の `keyring.pem`、署名証明書の `signer.cert.pem`、署名用の `signer.key.pem` と、次の `bv-local.conf` を用意します。

```bitbake
BV_RAUC_KEYRING_URI = "file:///run/bv-signing/keyring.pem"
RAUC_CERT_FILE = "/run/bv-signing/signer.cert.pem"
RAUC_KEY_FILE = "/run/bv-signing/signer.key.pem"
```

`BV_SIGNING_DIR` にそのディレクトリの絶対パスを設定し、読み取り専用でコンテナに渡します。

```sh
./scripts/kas-container --runtime-args "-v ${BV_SIGNING_DIR}:/run/bv-signing:ro" \
  shell kas/beaglev-fire-rt-dev.yml \
  -c 'bitbake -R /run/bv-signing/bv-local.conf beaglev-rt-image-dev beaglev-rt-bundle'
```

リリース用は `kas/beaglev-fire-rt-release.yml` と `beaglev-rt-image` を指定します。更新互換名は開発用が `beaglev-fire-rt-dev`、リリース用が `beaglev-fire-rt` です。署名鍵と root CA は開発用と同じものを使えます。

Space Grade Linux 版は `kas/beaglev-fire-rt-sgl.yml` と `beaglev-rt-image-sgl` を指定します。更新互換名も `beaglev-rt-image-sgl` です。署名鍵と root CA は開発用・リリース用と同じものを使えます。`auditd` や `tmux` などの診断・保守ツールは RT 3 構成で共通です。SGL は基盤のコンパイル保護、SPDX 出力、カーネル監査の設定を維持します。宇宙用途の認証や適合性を保証するものではありません。

更新互換名は構成ごとに異なるため、誤った構成へのバンドル適用は RAUC が拒否します。ただし、root CA と署名鍵を共用する以上、互換名は鍵漏洩に対する境界ではありません。製品用途では構成ごとに root CA と署名鍵を分けてください。

## 初期書込み

対象 eMMC をルートディスクやスワップとして使っていない Linux から実行します。カーネルがネイティブ eMMC と判別できる `/dev/mmcblkN` のみを受け付けます。USB マスストレージや DFU はこのスクリプトの対象外です。`lsblk`、`sfdisk`、`sgdisk`、`bmaptool`、`blkdiscard` を用意し、対象の自動マウントを停止してください。

```sh
sudo ./scripts/bv-emmc-provision --device /dev/mmcblk0 --image factory.wic --bmap factory.wic.bmap
```

上記は検査のみです。表示された対象デバイスを確認し、同じコマンドに `--erase` を加えると既存の内容を上書きします。信頼できる同一ビルドの `.wic` と `.wic.bmap` を使ってください。完了後にバックアップ GPT を eMMC の末尾へ移し、未割当て領域を discard します。これは安全なデータ消去を保証する操作ではありません。

### bv-emmc-provision の処理

`scripts/bv-emmc-provision` は受け取った引数を `scripts/bv_emmc.py` に渡します。通常実行では次の表の 1–3 だけを行い、対象には書き込みません。手順 4 以降を実行するのは管理者権限で `--erase` を指定した場合だけです。

| 順序 | 処理 |
|---|---|
| 1. Wic の検査 | `sgdisk --verify` と `sfdisk --json` で GPT を読み、10 区画の名前・位置・サイズ、HSS 区画の種別、バックアップ GPT の位置を照合します。 |
| 2. eMMC の検査 | デバイスを開いて排他ロックを取り、書込み可能な 16 GB のネイティブ eMMC であることを確認します。論理セクターは 512 B が条件です。使用中のマウントやスワップ、上位のブロックデバイスがないこと、discard が可能で未割当て末尾が 512 MiB 以上あることも確認します。 |
| 3. bmap と対象の照合 | bmap 自体と記録された Wic の各範囲を SHA-256 で照合し、未マップ範囲を求めます。`--cid` を指定した場合は eMMC の CID も照合します。チェックサムは配布元の認証ではありません。 |
| 4. 書込み | bmaptool が飛ばす範囲を先にゼロで埋めてから、`bmaptool copy` でマップ済みの範囲を書き込みます。書込み先は最初に開いたデバイスを指すファイル記述子のパスです。 |
| 5. GPT の再検査 | `sgdisk --move-second-header` でバックアップ GPT を実デバイスの末尾に移します。同期した後、ヘッダーと区画配列の CRC、全区画の配置、未割当て領域のサイズを確認します。 |
| 6. 末尾の処理 | デバイスが使用中でないことを再確認し、GPT と区画を除いた、境界のそろった未割当て末尾だけを `blkdiscard` で解放します。これにより、eMMC コントローラーがウェアレベリングに使える空きブロックを確保しやすくなります。同期後にバックアップ GPT をもう一度検査します。 |

検査やコマンドが失敗すると処理を打ち切ります。書込み開始後の失敗で元の内容に戻る仕組みはありません。

## 更新と起動確認

```sh
rauc status
rauc install https://updates.example.org/beaglev-rt-bundle.raucb
rauc install /data/updates/beaglev-rt-bundle.raucb
```

オンライン配布には有効な TLS 証明書と HTTP Range リクエストに対応する HTTPS サーバーが必要です。オンラインとオフラインのどちらも、RAUC は署名を検証して非稼働スロットの FIT・ルートファイルシステム・ハッシュツリーを更新します。

dm-verity の FEC（24 roots）は SquashFS とハッシュ領域が対象です。訂正用のデータを SquashFS の直後に格納します。パーティション構成は変えないため、SquashFS と訂正用のデータを合わせて 2 GiB のスロットに収める必要があります。更新後に再起動し、`rauc status` で起動スロットを確認してください。

起動時は `bv-rauc-mark-good.service` が検証済み rootfs、`/data`、主要サービスを確認してからスロットを確定します。失敗時は `journalctl -u bv-rauc-mark-good.service` で失敗した検査を確認できます。`/data` の保守間隔は Btrfs scrub が月次、TRIM が週次です。

scrub と TRIM は CPU 0–1 上のアイドル優先度で動きます。継続的な負荷やメモリ逼迫では完了が遅れる、または中断されることがあるため、保守結果を journal で確認してください。起動診断と pstore 回収は従来の起動順を保ち、アイドル待ちや OOM 優先停止の対象にはしません。RAUC のオンライン更新と Ethernet IRQ の設定は変更しません。

### クラッシュダンプ

通常起動では crash kernel 用のメモリを予約しません。保守時に kdump を使う場合は、U-Boot の起動引数に、実機で確認したサイズの `crashkernel=` を指定します。信頼できる BeagleV-Fire 用のキャプチャカーネルと専用 initramfs を別途用意し、`kexec -c -p` でロードしてください。キャプチャ環境では `/proc/vmcore` を保護された保存先へ退避します。デバッグ用 FIT を通常の A/B 起動に混ぜたり、通常起動の initramfs をキャプチャ用に再利用したりしないでください。ファイルベースの kexec システムコールおよび自動ロードは無効です。

## クラッシュログ

カーネルのパニック時はウォームリブートを要求します。通常の再起動方式は変更していません。デバイスツリーは上位 DDR の `0x1050000000` から 2 MiB を ramoops 用に予約します。パニック・oops のレコード2個、カーネルコンソール、`/dev/pmsg0` に各 512 KiB を割り当てます。ECC を127バイトにすると各領域のデータ部は約257 KiBです。以前のレイアウトで残ったログは更新前に `/data/pstore` へ回収してください。

次の起動で `systemd-pstore.service` が `/sys/fs/pstore` の記録を `/data/pstore` に保存します。保存結果は管理者権限で `ls -l /data/pstore` と `journalctl -u systemd-pstore.service` を実行して確認してください。

電源断や DDR の内容を消去するリセットでは記録が失われます。ウォッチドッグによるリセット後の保持も保証しません。

## 起動ログの検査

既定では `meta-beaglev-rt/files/bv-emmc-read-order` に記載された順で、ルートファイルシステム内に存在するファイルを優先します。BitBake の `BV_SQUASHFS_READ_ORDER` で順序リストを差し替えられます。空文字にすると無効です。mksquashfs 形式の並べ替えファイルがある場合は、従来どおり `BV_SQUASHFS_SORT_FILE` に絶対パスを指定すると優先されます。

QEMU や実機のシリアルログは `python3 scripts/check-qemu-boot-log.py boot.log` で検査できます。カーネルの数値ログレベルも検査するには、取得時にログレベルを出力する形式を使ってください。別途アクティブプローブを実行して結果をログに追記する場合は、`--require-active-probes` で最新の起動に対応する `BV_ACTIVE_PROBE check=NAME result=ok` の各行を必須にできます。`NAME` は `ssh`、`root-verity`、`btrfs`、`core-services`、`rauc` です。この検査コマンド自体はプローブを実行しません。

dm-verity は信頼済みのルートハッシュに対してルートファイルシステムを検証します。この構成は FIT 自体を認証するセキュアブートを設定しないため、ブート媒体を直接書き換える攻撃への保護は含みません。実機では初期起動、更新後の切替え、起動に失敗した場合の切戻しを別々に確認してください。

## eMMC の区画

[Wic の設定](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/storage/wic/beaglev-fire-emmc-ab.wks.in)で区画ごとの固定サイズを指定します。次の図は区画の配置と RAUC の更新経路を示します。

![eMMC の区画と RAUC 更新](diagrams/05-storage-ab-rauc-layout.drawio.svg)

| 番号 | 区画名・領域 | 開始位置 | 容量 | 内容 |
|---|---|---:|---:|---|
| — | 先頭領域 | 0 MiB | 4 MiB | 保護 MBR、主 GPT（Primary GPT）、最初の区画までの境界調整用の余白。 |
| 1 | `bv-boot` | 4 MiB | 64 MiB | FAT の `/boot`。起動スクリプトを含む。 |
| 2 | `bv-hss` | 68 MiB | 8 MiB | HSS が読む `payload.bin`。 |
| — | 区画間の余白 | 76 MiB | 4 MiB | `bv-hss` と、80 MiB（`0x5000000`）に固定した `bv-env` を分ける未割当て領域。現行構成では用途を割り当てていない。 |
| 3 | `bv-env` | 80 MiB | 4 MiB | U-Boot の主環境は 80 MiB（`0x5000000`）、副環境は 81 MiB（`0x5100000`）から各 8 KiB。位置は eMMC の先頭からのオフセット。 |
| 4 | `bv-boot-a` | 84 MiB | 64 MiB | A の FIT。 |
| 5 | `bv-root-a` | 148 MiB | 2048 MiB | A の SquashFS と FEC データ。 |
| 6 | `bv-verity-a` | 2196 MiB | 64 MiB | A の dm-verity ハッシュツリー。 |
| 7 | `bv-boot-b` | 2260 MiB | 64 MiB | B の FIT。 |
| 8 | `bv-root-b` | 2324 MiB | 2048 MiB | B の SquashFS と FEC データ。 |
| 9 | `bv-verity-b` | 4372 MiB | 64 MiB | B の dm-verity ハッシュツリー。 |
| 10 | `bv-data` | 4436 MiB | 9200 MiB | A/B が共有する Btrfs の `/data`。 |
| — | 未割当て末尾 | 13636 MiB | 512 MiB 以上 | `bv-data` の直後からバックアップ GPT の手前まで。初期書込み時の discard で、eMMC がウェアレベリングに使える空き領域を確保しやすくする。 |
| — | バックアップ GPT | 総セクター数 − 33 | 16.5 KiB | 最終 33 セクターに区画配列とヘッダーを置く。論理セクターは 512 B。 |

10 区画の開始位置はすべて 4 MiB 境界にそろえます。Wic では `--align 4096`（KiB）を指定し、`bv-env` だけは `--offset=80M` で開始位置を固定します。境界をそろえる目的は、フラッシュの消去単位をまたぐ書込みを減らし、書込み増幅を抑えることです。実際の消去単位と効果は eMMC の実装に依存します。

A と B の初期内容は同じスロット成果物です。RAUC が更新するのは非稼働側の 3 区画です。dm-verity のハッシュは既存の `md5`、FEC は 24 roots、FIT には `crc32` と LZ4 を使います。これらを署名の代わりにはしません。更新用バンドルには ML-DSA-87 / SHA-512 の CMS 署名を使います。

## イメージの生成設定

| 設定 | 内容 |
|---|---|
| `IMAGE_FSTYPES` | `squashfs-lz4 wic wic.bmap` を生成する。 |
| `IMAGE_BOOT_FILES` | `bv-ab-boot.scr;boot.scr` で起動スクリプトを所定の名前にする。 |
| `WKS_FILE`・`WKS_SEARCH_PATH:prepend` | `beaglev-fire-emmc-ab.wks.in` をストレージの Wic ディレクトリから読む。 |
| `WKS_FILE_DEPENDS:append` | 作成時に必要な `btrfs-tools-native` を追加する。 |
| `WIC_CREATE_EXTRA_ARGS:append` | `--no-fstab-update` で Wic による fstab 更新を行わない。 |
| `BV_SQUASHFS_READ_ORDER_DEFAULT`・`BV_SQUASHFS_READ_ORDER` | `bv-emmc-read-order` を既定の優先順として指定する。 |
| `BV_SQUASHFS_SORT_FILE`・`BV_SQUASHFS_SORT_INPUT` | 既成の sort ファイルを先に選び、なければ優先順を使う。 |
| `BV_SQUASHFS_SORT_SCRIPT` | `bv-squashfs-sort.py` が root 内に存在するファイルの sort データを生成する。 |
| `EXTRA_IMAGECMD:squashfs-lz4` | `-Xhc` で高圧縮を指定し、入力がある場合は `-sort` を加える。 |
| `BUNDLE_ARGS` | RAUC バンドルを包む SquashFS に `-comp lz4` を指定し、製品カーネルがマウントできる形式にする。 |
| `do_image_squashfs_lz4[file-checksums]`・`do_image_squashfs_lz4[prefuncs]` | sort 入力とスクリプトを追跡し、圧縮前に sort ファイルを用意する。 |
| `do_image_wic[depends]` | 起動スクリプト、U-Boot、ホスト用 util-linux を先に用意する。 |
| `do_bv_slot[depends]` | FIT、ホスト用 cryptsetup と dtc を先に用意する。 |
| `BV_SLOT_SCRIPT`・`do_bv_slot[file-checksums]` | `bv-slot.py` のパスと入力変更の検知を設定する。 |

## 配置と電源断時の扱い

| ファイル | 役割 |
|---|---|
| `bv-ab-image.inc`・`beaglev-ab-boot.bb` | A/B イメージのタスクを追加し、U-Boot 用のスクリプトを生成する。 |
| `bv-slot.py` | ルート、ハッシュ、FIT を容量内に収めて検証し、Wic と RAUC の入力を作る。 |
| `beaglev-verity-init.bb`・`bv-verity-init` | initramfs に検証処理を入れる。PARTUUID とルートハッシュを使って読み取り専用 root を開き、検証に失敗した場合は起動を続けない。 |
| `beaglev-rt-storage.bb` | マウント、診断、ログ、保守、eMMC udev ルールを配置する。 |
| `bv-rauc-mark-good` | 起動後の検査に通った場合に稼働スロットを確定する。 |
| `bv-boot-health` | 起動引数、pstore、EDAC、eMMC の診断情報を採取する。 |
| `bv-pstore-count`・`bv-pstore-retain.c` | 回収前に記録数を確認し、回収前後の保持範囲を管理する。 |
| `bv-zram` | RAM の約半分を論理容量とし、Zstd と優先度 100 で圧縮スワップを作る。開始失敗や停止時にはデバイスをリセットする。 |
| `60-bv-emmc-scheduler.rules` | `add` と `change` の際、MMC と識別できるディスクだけに BFQ を適用する。 |
| `data.mount` | `noatime,compress=zstd:3,nodev,nosuid` で `/data` をマウントする。 |
| `bv-journal-tmpfiles.conf` | ジャーナルの永続保存先を準備する。 |
| `10-bv-persistent.conf` | `Storage=persistent`、`Compress=yes`。 `SystemMaxUse=128M`、`SystemMaxFileSize=16M`、`SystemKeepFree=512M`、`MaxRetentionSec=7day`。RAM に対して `RuntimeMaxUse=32M` と `RuntimeKeepFree=64M`。 `SyncIntervalSec=5m`。 |
| `bv-coredump.conf` | `Storage=external`、`Compress=yes`。 `ProcessSizeMax=64M`、`ExternalSizeMax=32M`、`MaxUse=64M`、`KeepFree=64M`。 |

RAUC の `system.conf` は `bootloader=uboot`、`boot-attempts=3`、`boot-attempts-primary=3`、`activate-installed=true`、`data-directory=/data/rauc`、`bundle-formats=verity` を指定します。`compatible` の値は構成ごとに異なります。`keyring.path` はバンドル署名用、`streaming.tls-ca` は配布サーバー認証用の設定です。root、boot、verity はすべて `type=raw` で、boot と verity の `parent` は対応する root です。

`fw_env.config` は同じ GPT 区画内のオフセット `0x000000` と `0x100000` にある 8 KiB の環境を指定します。U-Boot のオフセット表現は eMMC 全体を基準にしています。[起動と FIT](boot-and-fit.md)を参照してください。

| RAUC のレシピ・ファイル | 役割 |
|---|---|
| `beaglev-rt-bundle.bb` | `RAUC_BUNDLE_COMPATIBLE` で製品の互換名、`RAUC_BUNDLE_FORMAT` で `verity`、`RAUC_BUNDLE_SLOTS` で `rootfs verity boot` を指定する。 |
| `RAUC_SLOT_rootfs[file]`・`RAUC_SLOT_verity[file]`・`RAUC_SLOT_boot[file]` | 選んだ製品イメージの `rootfs.img`、`verity.img`、`boot.img` を使う。 |
| `rauc-conf.bbappend` | 設定、鍵束、U-Boot 環境の設定、確定用サービスを製品 root に入れる。 |
| `rauc_%.bbappend`・`rauc-native_%.bbappend` | 対象イメージとホストの双方に `0001-signature-use-sha512-for-mldsa.patch` を適用する。製品側はネットワークとストリーミング機能を追加する。 |
| `meta-beaglev-rt/recipes-core/rauc/files/.gitattributes` | 上記パッチに対して Git のパッチ空白検査の対象を調整する。 |

各 unit の依存順、上限とサンドボックスは [systemd 設定](systemd-units.md)に記載しています。A/B 選択とログの永続化は電源断時のデータ保持を保証するものではありません。切断点を変えた更新・再起動試験は[段階検証](next-stage-qualification.md)で扱います。
