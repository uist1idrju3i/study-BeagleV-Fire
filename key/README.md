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
