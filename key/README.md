# 開発用の鍵

`beaglev-fire-rt-dev` の学習と開発にだけ使う鍵をこのディレクトリに置きます。

- `ssh/`: `beagle-admin` の SSH 鍵
- `rauc/`: RAUC の署名鍵、署名証明書、ルート CA の鍵と証明書

秘密鍵は Git に追加しません。`beaglev-fire-rt-release` では、このディレクトリの鍵や証明書を使いません。
