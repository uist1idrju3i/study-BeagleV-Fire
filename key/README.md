# 学習用の共通鍵

`beaglev-fire-rt-dev`、`beaglev-fire-rt-release`、`beaglev-fire-rt-sgl` で共用する鍵をこのディレクトリに置きます。

- `dev_ssh_ecdsa_p521` / `dev_ssh_ecdsa_p521.pub`: `beagle-admin` の SSH 鍵
- `dev-ca.key.pem` / `dev-ca.cert.pem`: RAUC の root CA の鍵と証明書
- `dev-rauc.key.pem` / `dev-rauc.cert.pem`: RAUC の署名鍵と署名証明書

ファイル名の `dev` は初期の命名です。現在は SSH 公開鍵、RAUC root CA、RAUC 署名鍵のすべてを全構成で共用します。秘密鍵は Git に追加しません。

このリポジトリは学習用のため鍵管理を簡単にしています。共用鍵が漏洩すると、全構成への SSH ログインや全構成向け更新バンドルの署名に影響します。製品用途では、構成ごとに SSH 鍵、RAUC root CA、署名鍵を分けてください。

## 共通鍵を用意する

RAUC の CA と署名鍵は ML-DSA-87 を使用します。バンドルの CMS ダイジェストは SHA-512 です。鍵の生成には ML-DSA 対応の OpenSSL（3.5 以降）が必要です。SSH 鍵は ECDSA P-521 のままです。

署名証明書には `extendedKeyUsage=codeSigning` だけを指定しないでください。RAUC は OpenSSL の CMS 検証を使い、EKU が code signing だけの証明書を `unsuitable certificate purpose` で拒否します。次の手順では EKU を付けず、`keyUsage=digitalSignature` だけにします。

次のコマンドはリポジトリのルートで一度だけ実行し、秘密鍵にはパスフレーズを設定します。公開鍵と証明書もコミット対象外です。全イメージが同じ SSH 公開鍵を読み込みます。RAUC の CA と署名鍵は[ビルド手順](../docs/storage-rauc.md#ビルドと署名)に従って全構成のビルドに渡してください。

```sh
umask 077
ssh-keygen -t ecdsa -b 521 -f key/dev_ssh_ecdsa_p521
openssl genpkey -algorithm ML-DSA-87 -aes-256-cbc -out key/dev-ca.key.pem
openssl req -new -x509 -days 3650 -key key/dev-ca.key.pem \
  -subj '/CN=BeagleV-Fire Study Root CA' -addext 'basicConstraints=critical,CA:TRUE,pathlen:0' \
  -addext 'keyUsage=critical,keyCertSign,cRLSign' -out key/dev-ca.cert.pem
openssl genpkey -algorithm ML-DSA-87 -aes-256-cbc -out key/dev-rauc.key.pem
openssl req -new -key key/dev-rauc.key.pem -subj '/CN=BeagleV-Fire Study RAUC Signer' |
  openssl x509 -req -days 365 -CA key/dev-ca.cert.pem -CAkey key/dev-ca.key.pem \
    -extfile /dev/fd/3 -out key/dev-rauc.cert.pem 3<<'EOF'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature
EOF
```

## 共通鍵でバンドルを非対話でビルドする

BitBake の `do_bundle` にはパスフレーズを入力する端末がありません。保管用の暗号化鍵を `RAUC_KEY_FILE` に直接指定せず、ビルド開始前に共通署名鍵だけを復号します。復号先には RAM 上の作業ディレクトリを使い、終了時に削除してください。CA の秘密鍵はコンテナに渡しません。

次の例は Linux ホストで実行します。`openssl pkey` がパスフレーズを尋ねるのは BitBake の起動前だけです。

```sh
(
  set -eu
  umask 077
  BV_SIGNING_DIR=$(mktemp -d /dev/shm/bv-signing.XXXXXX)
  trap 'rm -rf -- "$BV_SIGNING_DIR"' EXIT
  trap 'exit 1' HUP INT TERM
  openssl pkey -in key/dev-rauc.key.pem -out "$BV_SIGNING_DIR/signer.key.pem"
  install -m 0644 key/dev-ca.cert.pem "$BV_SIGNING_DIR/keyring.pem"
  install -m 0644 key/dev-rauc.cert.pem "$BV_SIGNING_DIR/signer.cert.pem"
  printf '%s\n' \
    'BV_RAUC_KEYRING_URI = "file:///run/bv-signing/keyring.pem"' \
    'RAUC_CERT_FILE = "/run/bv-signing/signer.cert.pem"' \
    'RAUC_KEY_FILE = "/run/bv-signing/signer.key.pem"' \
    > "$BV_SIGNING_DIR/bv-local.conf"
  ./scripts/kas-container --runtime-args "-v ${BV_SIGNING_DIR}:/run/bv-signing:ro" \
    shell kas/beaglev-fire-rt-dev.yml \
    -c 'bitbake -R /run/bv-signing/bv-local.conf beaglev-rt-bundle'
)
```

release では `kas/beaglev-fire-rt-release.yml`、SGL では `kas/beaglev-fire-rt-sgl.yml` を指定します。署名鍵と CA は同じものを使えます。更新互換名は構成ごとに異なるため、生成したバンドルを間違った構成へ適用することは RAUC が拒否します。ただし、同じ署名鍵を使う以上、compatible 名は鍵漏洩に対する境界ではありません。

この方法は学習用の共通署名鍵だけが対象です。製品用途の署名鍵や CA の秘密鍵には使わないでください。パスフレーズを kas や BitBake の設定、コマンド引数、ログに残さないでください。
