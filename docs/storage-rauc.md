# eMMC 初期書込みと RAUC 更新

RT イメージの格納先は BeagleV-Fire の 16 GB eMMC です。HSS が eMMC 上の U-Boot ペイロードを読み込み、U-Boot が冗長環境の起動順と残り回数を参照して A または B の FIT を起動します。各スロットの FIT に対応する dm-verity ルートハッシュがあり、initramfs は検証済みの SquashFS だけをマウントします。

FIT のカーネルと `cpio.lz4` 形式の initramfs は LZ4 のレベル 12 で圧縮します。ルートファイルシステムの SquashFS も LZ4 で圧縮します。

A/B で共有する `/data` は Btrfs です。新規イメージでは xxhash をチェックサムに使います。RAUC の状態は `/data/rauc` に保存します。起動初期のジャーナルは RAM に記録し、`/data` のマウント後に `/data/journal` へ移します。ジャーナルの容量設定は RAM が 32 MiB、永続側が 128 MiB です。永続側は圧縮し、同期間隔を 5 分に設定します。圧縮スワップは総 RAM の半分を使う zram です。最後のパーティションとバックアップ GPT の間は 512 MiB 以上を未割当てのまま残します。

## ビルドと署名

RAUC の CA と署名鍵には ML-DSA-87、バンドルの CMS ダイジェストには SHA-512 を使います。鍵の生成には OpenSSL 3.5 以降が必要です。手順は [共通鍵の作成](../key/README.md) を参照してください。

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

Space Grade Linux 版は `kas/beaglev-fire-rt-sgl.yml` と `beaglev-rt-image-sgl` を指定します。更新互換名は `beaglev-fire-rt-sgl` です。署名鍵と root CA は開発用・リリース用と同じものを使えます。`auditd` や `tmux` などの診断・保守ツールは RT 3 構成で共通です。SGL は基盤のコンパイル保護、SPDX 出力、カーネル監査の設定を維持します。宇宙用途の認証や適合性を保証するものではありません。

更新互換名は構成ごとに異なるため、誤った構成へのバンドル適用は RAUC が拒否します。ただし、root CA と署名鍵を共用する以上、互換名は鍵漏洩に対する境界ではありません。製品用途では構成ごとに root CA と署名鍵を分けてください。

## 初期書込み

対象 eMMC をルートディスクやスワップとして使っていない Linux から実行します。カーネルがネイティブ eMMC と判別できる `/dev/mmcblkN` のみを受け付けます。USB マスストレージや DFU はこのスクリプトの対象外です。`lsblk`、`sfdisk`、`sgdisk`、`bmaptool`、`blkdiscard` を用意し、対象の自動マウントを停止してください。

```sh
sudo ./scripts/bv-emmc-provision --device /dev/mmcblk0 --image factory.wic --bmap factory.wic.bmap
```

上記は検査のみです。表示された対象デバイスを確認し、同じコマンドに `--erase` を加えると既存の内容を上書きします。信頼できる同一ビルドの `.wic` と `.wic.bmap` を使ってください。完了後にバックアップ GPT を eMMC の末尾へ移し、未割当て領域を discard します。これは安全なデータ消去を保証する操作ではありません。

## 更新と起動確認

```sh
rauc status
rauc install https://updates.example.org/beaglev-rt-bundle.raucb
rauc install /data/updates/beaglev-rt-bundle.raucb
```

オンライン配布には有効な TLS 証明書と HTTP Range リクエストに対応する HTTPS サーバーが必要です。オンラインとオフラインのどちらも、RAUC は署名を検証して非稼働スロットの FIT・ルートファイルシステム・ハッシュツリーを更新します。dm-verity の FEC（24 roots）は SquashFS とハッシュ領域を対象とし、訂正用のデータは SquashFS の直後に格納します。パーティション構成は変わりませんが、SquashFS と訂正用のデータの合計が 2 GiB のスロットに収まる必要があります。更新後に再起動し、`rauc status` で起動スロットを確認します。

起動時は `bv-rauc-mark-good.service` が検証済み rootfs、`/data`、主要サービスを確認してからスロットを確定します。失敗時は `journalctl -u bv-rauc-mark-good.service` で失敗した検査を確認できます。`/data` の保守間隔は Btrfs scrub が月次、TRIM が週次です。

scrub と TRIM は CPU 0–1 上のアイドル優先度で動きます。継続的な負荷やメモリ逼迫では完了が遅れる、または中断されることがあるため、保守結果を journal で確認してください。起動診断と pstore 回収は従来の起動順を保ち、アイドル待ちや OOM 優先停止の対象にはしません。RAUC のオンライン更新と Ethernet IRQ の設定は変更しません。

### クラッシュダンプ

通常起動では crash kernel 用のメモリを予約しません。保守時に kdump を使う場合は、U-Boot の起動引数に、実機で確認したサイズの `crashkernel=` を指定します。信頼できる BeagleV-Fire 用のキャプチャカーネルと専用 initramfs を別途用意し、`kexec -c -p` でロードしてください。キャプチャ環境では `/proc/vmcore` を保護された保存先へ退避します。デバッグ用 FIT を通常の A/B 起動に混ぜたり、通常起動の initramfs をキャプチャ用に再利用したりしないでください。ファイルベースの kexec システムコールおよび自動ロードは無効です。

## クラッシュログ

カーネルのパニック時はウォームリブートを要求します。通常の再起動方式は変更していません。デバイスツリーは上位 DDR の `0x1050000000` から 2 MiB を ramoops 用に予約します。パニック・oops のレコード2個、カーネルコンソール、`/dev/pmsg0` に各 512 KiB を割り当てます。ECC を127バイトにすると各領域のデータ部は約257 KiBです。以前のレイアウトで残ったログは、更新前に `/data/pstore` へ回収してください。

次の起動で `systemd-pstore.service` が `/sys/fs/pstore` の記録を `/data/pstore` に保存します。保存結果は管理者権限で `ls -l /data/pstore` と `journalctl -u systemd-pstore.service` を実行して確認できます。電源断や DDR の内容を消去するリセットでは記録が失われます。ウォッチドッグによるリセット後の保持も保証しません。

## 起動ログの検査

既定では `meta-beaglev-rt/files/bv-emmc-read-order` に記載された順で、ルートファイルシステム内に存在するファイルを優先します。BitBake の `BV_SQUASHFS_READ_ORDER` で順序リストを差し替えられます。無効にするには空文字に設定します。mksquashfs 形式の並べ替えファイルがある場合は、従来どおり `BV_SQUASHFS_SORT_FILE` に絶対パスを指定すると優先されます。

QEMU や実機のシリアルログは `python3 scripts/check-qemu-boot-log.py boot.log` で検査できます。カーネルの数値ログレベルも検査するには、取得時にログレベルを出力する形式を使ってください。別途アクティブプローブを実行して結果をログに追記する場合は、`--require-active-probes` で最新の起動に対応する `BV_ACTIVE_PROBE check=NAME result=ok` の各行を必須にできます。`NAME` は `ssh`、`root-verity`、`btrfs`、`core-services`、`rauc` です。この検査コマンド自体はプローブを実行しません。

dm-verity は信頼済みのルートハッシュに対してルートファイルシステムを検証します。この構成は FIT 自体を認証するセキュアブートを設定しないため、ブート媒体を直接書き換える攻撃への保護は含みません。実機では初期起動、更新後の切替え、起動に失敗した場合の切戻しを別々に確認してください。
