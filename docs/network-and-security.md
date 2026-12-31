# ネットワークとアクセス制御

製品は DHCP とルーター広告を使いますが、ネットワークが通知する DNS、NTP、検索ドメインには切り替えません。次の図は IPv4 と IPv6 の通信経路と、各サービスの保護境界を示します。

![ネットワークと AppArmor](diagrams/07-network-security-apparmor.drawio.svg)

## インターフェースと名前解決

| ファイル・設定 | 製品での動作 |
|---|---|
| `10-bv-ethernet.link` | `Driver=macb`、`Type=ether` に一致する NIC が対象。 `NamePolicy` は既存名、カーネル名、データベース、オンボード、スロット、パスの順。 |
| `AlternativeNamesPolicy`・`MACAddressPolicy` | データベース、オンボード、スロット、パス、MAC を別名に利用できる。MAC は `persistent` 方針。 |
| `RxBufferSize`・`TxBufferSize` | ドライバーへ受信 8192、送信 4096 を要求する。実効値は実機で確認する。 |
| `10-bv-ethernet.network` | 同じ NIC に `DHCP=yes`、`IPv6AcceptRA=yes`、`LinkLocalAddressing=ipv6` を設定する。 |
| `UseDNS`・`UseNTP`・`UseDomains` | DHCPv4 と DHCPv6 ではすべて `no`。IPv6 のルーター広告でも DNS とドメインを使わない。 |
| `LLMNR=no`・`MulticastDNS=no` | リンク内の名前解決方式を無効にする。 |
| `90-bv-resolved.conf` | `DNS=127.0.0.1 ::1` と `Domains=~.` で Unbound を使う。 `FallbackDNS` は空、`DNSSEC=no`・`DNSOverTLS=no` はローカル区間の設定。LLMNR と mDNS も無効。 |
| `unbound.conf` | `interface` で IPv4・IPv6 のループバックだけにバインドし、`access-control` でもループバックだけ許可する。 |
| `username`・`chroot` | `unbound` ユーザーを使う。chroot は空で、サービス側の既存の一時ファイルシステム・バインド設定も解除する。 |
| `tls-cert-bundle` | 上流への TLS 接続にシステムの CA バンドルを使う。 |
| `harden-dnssec-stripped`・`trust-anchor` | DNSSEC を剥がした応答を拒否する方針。ルート DS の ID `20326` と `38696` を設定する。 |
| `forward-zone`・`forward-first`・`forward-tls-upstream` | 全ドメインを TLS で転送し、転送失敗時に再帰解決へ切り替えない。 |
| `forward-addr` | Cloudflare Security は `1.1.1.2`、`1.0.0.2`、`2606:4700:4700::1112`、`2606:4700:4700::1002`。Quad9 は `9.9.9.9`、`149.112.112.112`、`2620:fe::fe`。すべて TCP 853 で対応する TLS 名を検証する。 |

## nftables

`bv-firewall.nft` は `inet bv_firewall` テーブルを置き換えます。 `input`、`forward`、`output` はすべて既定で drop です。

| 対象 | ルールの理由 |
|---|---|
| loopback | ローカル DNS とプロセス間通信を許す。 |
| 接続状態 | `invalid` を破棄し、`established,related` を許す。 |
| SSH | IPv4 の `ssh_v4` と IPv6 の `ssh_v6` で、送信元ごとに TCP 22 の新規通信を毎分 6、バースト 10 パケットに制限する。両セットともタイムアウトは 2 分、上限 4096 件。後続の TCP 22 は計数して破棄する。 |
| DHCPv4・DHCPv6 | IPv4 は UDP 67 と 68、IPv6 は UDP 547 と 546 のクライアント方向だけ許す。 |
| ICMPv4 と ICMPv6 | IPv4 は型 3、11、12、IPv6 は型 1–4 のエラー通知を許す。 |
| IPv6 のローカル制御 | Hop Limit 255 の型 133–136 と、Hop Limit 1 の MLD を許す。 |
| DNS の外向き通信 | TCP・UDP 53 を拒否し、DoT 用 TCP 853 を許す。 |
| HTTPS と時刻同期 | TCP 443、TCP 4460、UDP 123 を許す。HTTPS、NTS 鍵交換、NTP にそれぞれ使う。 |
| 転送 | `forward` に許可規則を置かない。 |

## 管理 SSH

`90-bv-hardening.conf` は OpenSSH の設定です。同名の sysctl ファイルとは別です。鍵生成とサービスの起動順・権限は[サービス別設定](systemd-units.md)に記載しています。

| 設定 | 値と用途 |
|---|---|
| `AllowUsers` | `beagle-admin` だけ。 |
| `PermitRootLogin` | `no`。root のログインを禁止する。 |
| `PasswordAuthentication` | `no`。パスワード認証を無効にする。 |
| `KbdInteractiveAuthentication` | `no`。キーボード対話認証も無効にする。 |
| `PubkeyAuthentication` | `yes`。公開鍵認証を使う。 |
| `AuthenticationMethods` | `publickey` を必須にする。 |
| `HostKeyAlgorithms` | `ecdsa-sha2-nistp521`。ホスト鍵の形式。 |
| `PubkeyAcceptedAlgorithms` | `ecdsa-sha2-nistp521`。ユーザーの公開鍵署名形式。 |
| `Ciphers` | `chacha20-poly1305@openssh.com`、`aes256-gcm@openssh.com`、`aes256-ctr`。 |
| `MACs` | `hmac-sha2-512-etm@openssh.com`。別の MAC が必要な暗号で使う。 |
| `KexAlgorithms` | `mlkem768x25519-sha256`、`sntrup761x25519-sha512`、`sntrup761x25519-sha512@openssh.com`。ハイブリッド鍵交換の指定で、ホスト鍵形式とは別。 |
| `DisableForwarding` | `yes`。転送機能をまとめて無効にする。 |
| `AllowTcpForwarding` | `no`。TCP 転送を無効にする。 |
| `AllowAgentForwarding` | `no`。エージェント転送を無効にする。 |
| `X11Forwarding` | `no`。X11 転送を無効にする。 |
| `PermitTunnel` | `no`。トンネルを許さない。 |
| `PermitUserEnvironment` | `no`。ユーザー指定の環境変数の入力を許さない。 |
| `PermitEmptyPasswords` | `no`。空パスワードを許さない。 |
| `LoginGraceTime` | `20` 秒。認証が済まない接続を閉じる。 |
| `MaxAuthTries` | 1 接続の認証試行は `3` 回まで。 |
| `MaxStartups` | `10:30:100`。未認証接続が 10 に達すると 30% から拒否を始め、100 で全拒否。 |
| `PerSourceMaxStartups` | 送信元ごとの未認証接続を `3` に制限する。 |
| `PerSourceNetBlockSize` | `32:128`。IPv4 と IPv6 ともアドレス単位。 |
| `Subsystem` | `sftp internal-sftp`。組み込み SFTP。 |

## 時刻同期と通信診断

`chrony.conf` は `time.cloudflare.com`、`nts.netnod.se`、`ptbtime1.ptb.de`、`ntppool1.time.nl` を `server` とし、すべて `nts iburst` を指定します。`minsources 3` は同期に使えるソースの最低数です。`port 0` は NTP サーバー用ポート、`cmdport 0` は UDP 管理ポートを無効にします。

`makestep 1.0 3` は最初の 3 回の更新でずれが 1 秒を超える場合に時刻のステップ補正を許す指定です。`rtcsync` により同期したシステム時刻を RTC に反映できます。名前解決と同期がオフラインから復帰することは別の試験項目です。

`bv-network-drops` はネットワーク統計を採取し、前回の状態と比較します。診断用の状態はサービス固有の実行時ディレクトリに置き、タイマーで監視を繰り返します。廃棄原因を統計だけで断定しません。

## AppArmor

`bv-application-policy.service` が `bv-applications.apparmor` を読み込み、`beaglev-rt-apparmor.bb` が対象サービスの `30-bv-apparmor.conf` を生成します。通信診断の `bv-network-drops.apparmor` は別のローダーで読み込みます。上流 AppArmor パッケージのデスクトップやサーバー向け例示プロファイルはインストール時に外し、製品で使う小さなプロファイルだけを読み込みます。`abi`、`abstractions`、`tunables` などプロファイルの解析に必要な共通部分は残します。sshd は `ReadOnlyPaths` によるサービス専用 mount namespace を使うため、プロファイルに `attach_disconnected` を付けて systemd 通知ソケットの経路を解決できるようにします。complain は許可リストから外れたアクセスを調べる段階で、enforce と同じ制限を保証しません。

| プロファイル | モード | 主なアクセス |
|---|---|---|
| `bv-boot-health` | enforce | 起動引数、pstore、EDAC、eMMC の寿命情報を読む。 |
| `beaglev-rt-led` | enforce | GPIO と結果ファイル、systemd 通知。スケジューリングとメモリ固定の capability。 |
| `bv-network-drops` | enforce | 監視スクリプト、通信統計、サービス固有の状態ファイル。 |
| `sshd` | complain | SSH の設定、`/data/ssh` のホスト鍵、systemd 通知。 |
| `rauc` | complain | `/etc/rauc` の設定と `/data/rauc` の状態。 |
| `unbound` | complain | `/etc/unbound` の設定。 |
| `chronyd` | complain | chrony の設定と `/data/chrony` の状態。 |

監査ログの取得やモードの有効化は、対象の起動環境でも確認してください。

## 設定を配布するレシピ

| レシピ | 標準 SDK に重ねる設定 |
|---|---|
| `beaglev-network.bb` | networkd、nftables、Unbound、chrony、OpenSSH、AppArmor を依存に加え、ネットワーク設定と診断ファイルを配置する。 |
| `openssh_%.bbappend` | ECDSA ホスト鍵を 521 ビットで作る設定に変更する。上流の SFTP 宣言を外し、製品の `internal-sftp` を使う。sshd の起動失敗を無視する既存の接頭辞も外す。 |
| `unbound_%.bbappend` | リゾルバー設定を置き換え、起動用の drop-in を配置する。 |
| `chrony_%.bbappend` | `PACKAGECONFIG:append` で NTS を選び、名前解決サービスとの起動順を指定する。 |
| `avahi_%.bbappend` | `inet_pton()` へ generic union member を渡さず、fortified libc の object-size 検査と両立する 上流ソースへの修正パッチを適用する。 |
