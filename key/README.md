# 開発用の鍵

`beaglev-fire-rt-dev` の学習と開発にだけ使う鍵をこのディレクトリに置きます。

- `ssh/`: `beagle-admin` の SSH 鍵
- `rauc/`: RAUC の署名鍵、署名証明書、ルート CA の鍵と証明書

秘密鍵は Git に追加しません。`beaglev-fire-rt-release` では、このディレクトリの鍵や証明書を使いません。

## 開発用の鍵を用意する

次のコマンドはリポジトリのルートで一度だけ実行し、秘密鍵にはパスフレーズを設定します。公開鍵と証明書もコミット対象外です。開発イメージだけが SSH 公開鍵を読み込みます。RAUC の CA と署名鍵は[開発版のビルド手順](../docs/storage-rauc.md#ビルドと署名)に従って開発ビルドにだけ渡してください。リリース版と SGL 版には別の CA を使用します。

```sh
umask 077
ssh-keygen -t ecdsa -b 521 -f key/dev_ssh_ecdsa_p521
openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:secp521r1 -aes-256-cbc -out key/dev-ca.key.pem
openssl req -new -x509 -sha512 -days 3650 -key key/dev-ca.key.pem \
  -subj '/CN=BeagleV-Fire Dev Root CA' -addext 'basicConstraints=critical,CA:TRUE,pathlen:0' \
  -addext 'keyUsage=critical,keyCertSign,cRLSign' -out key/dev-ca.cert.pem
openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:secp521r1 -aes-256-cbc -out key/dev-rauc.key.pem
openssl req -new -sha512 -key key/dev-rauc.key.pem -subj '/CN=BeagleV-Fire Dev RAUC Signer' |
  openssl x509 -req -sha512 -days 365 -CA key/dev-ca.cert.pem -CAkey key/dev-ca.key.pem \
    -extfile /dev/fd/3 -out key/dev-rauc.cert.pem 3<<'EOF'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature
extendedKeyUsage=codeSigning
EOF
```

## 開発用バンドルを非対話でビルドする

BitBake の `do_bundle` にはパスフレーズを入力する端末がありません。保管用の暗号化鍵を `RAUC_KEY_FILE` に直接指定せず、ビルド開始前に開発用署名鍵だけを復号します。復号先には RAM 上の作業ディレクトリを使い、終了時に削除してください。CA の秘密鍵はコンテナに渡しません。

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

この方法は開発用の署名鍵だけが対象です。リリース・SGL の署名鍵や CA の秘密鍵には使わないでください。パスフレーズを kas や BitBake の設定、コマンド引数、ログに残さないでください。
