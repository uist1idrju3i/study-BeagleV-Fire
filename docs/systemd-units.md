# systemd のサービス別設定

この一覧は製品レイヤーから追加する unit と drop-in の指定値です。上流の unit と合成した最終値ではありません。空欄の代入は設定の種類に応じて既存値を消します。パス内の `@...@` はレシピのインストール時に置換されるものです。起動の制限に達すると、時間が経過するだけでは自動再開しません。[ストレージと更新](storage-rauc.md)、[RT と sysctl](rt-and-sysctl.md)も参照してください。

## 配布時に生成する設定

`beaglev-rt-apparmor.bb` の `30-bv-apparmor.conf` は `bv-boot-health.service`、`beaglev-rt-led.service`、`sshd.service`、`rauc.service`、`unbound.service`、`chronyd.service` に配置されます。いずれも `Requires=bv-application-policy.service` と `After=bv-application-policy.service` を指定し、`AppArmorProfile` に拡張子を除いた unit 名を渡します。

## bv-application-policy.service

製品のアプリケーション用 AppArmor プロファイルを読み込む。再読み込みも可能。 [設定ファイル](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/apparmor/files/bv-application-policy.service)

| 節 | ディレクティブ | 値 | 役割 |
|---|---|---|---|
| `Unit` | `Description` | `Load BeagleV-Fire RT application AppArmor profiles` | unit の短い説明。 |
| `Unit` | `Requires` | `apparmor.service` | 必要な unit の起動も要求する。順序は別に指定する。 |
| `Unit` | `After` | `apparmor.service` | 相手も起動するとき、その後に開始する。 |
| `Service` | `Type` | `oneshot` | 起動の完了判定方式。Mount 節ではファイルシステムの型。 |
| `Service` | `RemainAfterExit` | `yes` | 起動コマンド終了後もアクティブとみなす。 |
| `Service` | `ExecStart` | `@BASE_SBINDIR@/apparmor_parser --replace --skip-cache @DATADIR@/beaglev-apparmor/bv-applications.apparmor` | 起動時に実行する。空の設定は既存の一覧を消す。 |
| `Service` | `ExecReload` | `@BASE_SBINDIR@/apparmor_parser --replace --skip-cache @DATADIR@/beaglev-apparmor/bv-applications.apparmor` | 再読み込みで実行する。 |
| `Service` | `ProtectSystem` | `strict` | システム領域を読み取り専用にする範囲を定める。 |
| `Service` | `ReadOnlyPaths` | `/sys` | サービスから読み取り専用に見えるパス。 |
| `Service` | `ReadWritePaths` | `/sys/kernel/security` | サービスに書き込みを許すパス。基になるファイルシステムが読取専用なら変更しない。 |

## 10-bv-firewall.conf

SSH の前にファイアウォールを起動する。 [設定ファイル](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/network/files/10-bv-firewall.conf)

| 節 | ディレクティブ | 値 | 役割 |
|---|---|---|---|
| `Unit` | `Requires` | `bv-firewall.service` | 必要な unit の起動も要求する。順序は別に指定する。 |
| `Unit` | `After` | `bv-firewall.service` | 相手も起動するとき、その後に開始する。 |

## 10-bv-ssh-data.conf

永続領域に SSH ホスト鍵を作成するため、鍵生成だけに書き込みを許可する。 [設定ファイル](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/network/files/10-bv-ssh-data.conf)

| 節 | ディレクティブ | 値 | 役割 |
|---|---|---|---|
| `Unit` | `Requires` | `data.mount` | 必要な unit の起動も要求する。順序は別に指定する。 |
| `Unit` | `After` | `data.mount` | 相手も起動するとき、その後に開始する。 |
| `Service` | `UMask` | `0077` | 新規ファイルの許可から落とすビット。 |
| `Service` | `NoNewPrivileges` | `yes` | exec による権限の追加を禁止する。 |
| `Service` | `PrivateTmp` | `yes` | 独立した一時ファイル領域を使う。 |
| `Service` | `ProtectSystem` | `strict` | システム領域を読み取り専用にする範囲を定める。 |
| `Service` | `ReadWritePaths` | `/data` | サービスに書き込みを許すパス。基になるファイルシステムが読取専用なら変更しない。 |

## 10-bv-ssh-hostkeys.conf

ホスト鍵の生成後に SSH を起動し、永続鍵は読み取り専用で参照する。 [設定ファイル](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/network/files/10-bv-ssh-hostkeys.conf)

| 節 | ディレクティブ | 値 | 役割 |
|---|---|---|---|
| `Unit` | `Requires` | `sshdgenkeys.service` | 必要な unit の起動も要求する。順序は別に指定する。 |
| `Unit` | `After` | `sshdgenkeys.service` | 相手も起動するとき、その後に開始する。 |
| `Unit` | `StartLimitIntervalSec` | `60s` | 起動回数を計数する期間。 |
| `Unit` | `StartLimitBurst` | `3` | 当該期間に受理する起動回数。 |
| `Service` | `Restart` | `on-failure` | 自動再起動の条件。 |
| `Service` | `RestartSec` | `5s` | 再起動までの待ち。 |
| `Service` | `ReadOnlyPaths` | `/data/ssh` | サービスから読み取り専用に見えるパス。 |

## 20-bv-no-chroot.conf

上流 unit の一時ファイルシステム、バインド、書き込みパス設定を解除する。Unbound 自身の chroot も別の設定で無効にする。 [設定ファイル](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/network/files/20-bv-no-chroot.conf)

| 節 | ディレクティブ | 値 | 役割 |
|---|---|---|---|
| `Unit` | `StartLimitIntervalSec` | `60s` | 起動回数を計数する期間。 |
| `Unit` | `StartLimitBurst` | `3` | 当該期間に受理する起動回数。 |
| `Service` | `Restart` | `on-failure` | 自動再起動の条件。 |
| `Service` | `RestartSec` | `5s` | 再起動までの待ち。 |
| `Service` | `OOMPolicy` | `kill` | OOM でプロセスが失われた際の unit の扱い。 |
| `Service` | `TemporaryFileSystem` | 空 | サービスの名前空間に一時ファイルシステムを配置する。 |
| `Service` | `BindReadOnlyPaths` | 空 | パスを読み取り専用でバインドする。 |
| `Service` | `BindPaths` | 空 | パスをバインドする。 |
| `Service` | `ReadWritePaths` | 空 | サービスに書き込みを許すパス。基になるファイルシステムが読取専用なら変更しない。 |

## 20-bv-unbound.conf

chrony を名前解決の後に開始し、異常終了時の再試行を制限する。 [設定ファイル](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/network/files/20-bv-unbound.conf)

| 節 | ディレクティブ | 値 | 役割 |
|---|---|---|---|
| `Unit` | `Wants` | `unbound.service` | 関連 unit の起動を試みる。相手が失敗してもこの unit を必ず停止するわけではない。 |
| `Unit` | `After` | `unbound.service` | 相手も起動するとき、その後に開始する。 |
| `Unit` | `StartLimitIntervalSec` | `60s` | 起動回数を計数する期間。 |
| `Unit` | `StartLimitBurst` | `3` | 当該期間に受理する起動回数。 |
| `Service` | `Restart` | `on-failure` | 自動再起動の条件。 |
| `Service` | `RestartSec` | `5s` | 再起動までの待ち。 |
| `Service` | `OOMPolicy` | `kill` | OOM でプロセスが失われた際の unit の扱い。 |

## bv-ethernet-irq@.service

インターフェースごとに起動し、ネットワーク初期化に先立って IRQ を設定する。 [設定ファイル](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/network/files/bv-ethernet-irq@.service)

| 節 | ディレクティブ | 値 | 役割 |
|---|---|---|---|
| `Unit` | `Description` | `Pin BeagleV-Fire Ethernet interrupts for %I` | unit の短い説明。 |
| `Unit` | `Before` | `systemd-networkd.service` | 相手も起動するとき、その前に開始する。 |
| `Service` | `Type` | `oneshot` | 起動の完了判定方式。Mount 節ではファイルシステムの型。 |
| `Service` | `ExecStart` | `@LIBEXECDIR@/bv-ethernet-irq pin %I /sys /proc/irq` | 起動時に実行する。空の設定は既存の一覧を消す。 |
| `Service` | `NoNewPrivileges` | `yes` | exec による権限の追加を禁止する。 |
| `Service` | `PrivateDevices` | `yes` | 独立した限定的な /dev を使う。 |
| `Service` | `PrivateNetwork` | `yes` | 別のネットワーク名前空間を使う。 |
| `Service` | `PrivateTmp` | `yes` | 独立した一時ファイル領域を使う。 |
| `Service` | `ProtectHome` | `yes` | ホームディレクトリなどへのアクセスを制限する。 |
| `Service` | `ProtectSystem` | `strict` | システム領域を読み取り専用にする範囲を定める。 |
| `Service` | `ProtectKernelModules` | `yes` | カーネルモジュールの操作を制限する。 |
| `Service` | `ProtectKernelLogs` | `yes` | カーネルログへのアクセスを制限する。 |
| `Service` | `ProtectControlGroups` | `yes` | cgroup ファイルシステムを保護する。 |
| `Service` | `RestrictAddressFamilies` | `AF_UNIX` | 作成できるソケットファミリーを制限する。 |
| `Service` | `SystemCallFilter` | `@system-service` | 利用可能または禁止対象のシステムコールを定める。 |
| `Service` | `ReadOnlyPaths` | `/sys /proc/sys` | サービスから読み取り専用に見えるパス。 |
| `Service` | `ReadWritePaths` | `/proc/irq` | サービスに書き込みを許すパス。基になるファイルシステムが読取専用なら変更しない。 |
| `Service` | `CapabilityBoundingSet` | 空 | プロセスが持てる capability の上限。 |

## bv-firewall.service

通信を始める前に nftables を読み込み、再読み込み時も同じ設定を使う。 [設定ファイル](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/network/files/bv-firewall.service)

| 節 | ディレクティブ | 値 | 役割 |
|---|---|---|---|
| `Unit` | `Description` | `BeagleV-Fire dual-stack firewall` | unit の短い説明。 |
| `Unit` | `DefaultDependencies` | `no` | unit 型の暗黙の依存を使うか指定する。 |
| `Unit` | `Wants` | `network-pre.target` | 関連 unit の起動を試みる。相手が失敗してもこの unit を必ず停止するわけではない。 |
| `Unit` | `After` | `local-fs.target` | 相手も起動するとき、その後に開始する。 |
| `Unit` | `Before` | `network-pre.target shutdown.target` | 相手も起動するとき、その前に開始する。 |
| `Unit` | `Conflicts` | `shutdown.target` | 相手との同時稼働を避ける。 |
| `Service` | `Type` | `oneshot` | 起動の完了判定方式。Mount 節ではファイルシステムの型。 |
| `Service` | `RemainAfterExit` | `yes` | 起動コマンド終了後もアクティブとみなす。 |
| `Service` | `ExecStart` | `@SBINDIR@/nft -f @SYSCONFDIR@/bv-firewall.nft` | 起動時に実行する。空の設定は既存の一覧を消す。 |
| `Service` | `ExecReload` | `@SBINDIR@/nft -f @SYSCONFDIR@/bv-firewall.nft` | 再読み込みで実行する。 |
| `Service` | `CapabilityBoundingSet` | `CAP_NET_ADMIN` | プロセスが持てる capability の上限。 |
| `Service` | `NoNewPrivileges` | `yes` | exec による権限の追加を禁止する。 |
| `Service` | `PrivateDevices` | `yes` | 独立した限定的な /dev を使う。 |
| `Service` | `ProtectHome` | `yes` | ホームディレクトリなどへのアクセスを制限する。 |
| `Service` | `ProtectSystem` | `strict` | システム領域を読み取り専用にする範囲を定める。 |
| `Service` | `PrivateTmp` | `yes` | 独立した一時ファイル領域を使う。 |
| `Service` | `ProtectKernelTunables` | `yes` | カーネルのチューニング用インターフェースへの書き込みを制限する。 |
| `Service` | `ProtectKernelModules` | `yes` | カーネルモジュールの操作を制限する。 |
| `Service` | `ProtectKernelLogs` | `yes` | カーネルログへのアクセスを制限する。 |
| `Service` | `ProtectControlGroups` | `yes` | cgroup ファイルシステムを保護する。 |
| `Service` | `SystemCallFilter` | `@system-service` | 利用可能または禁止対象のシステムコールを定める。 |
| `Service` | `RestrictAddressFamilies` | `AF_NETLINK AF_UNIX` | 作成できるソケットファミリーを制限する。 |
| `Install` | `WantedBy` | `multi-user.target` | 有効化時に依存を追加するターゲット。 |

## bv-network-drops-policy.service

通信ドロップ監視専用の AppArmor プロファイルを先に読み込む。 [設定ファイル](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/network/files/bv-network-drops-policy.service)

| 節 | ディレクティブ | 値 | 役割 |
|---|---|---|---|
| `Unit` | `Description` | `Load the BeagleV-Fire network drop collector AppArmor profile` | unit の短い説明。 |
| `Unit` | `Requires` | `apparmor.service` | 必要な unit の起動も要求する。順序は別に指定する。 |
| `Unit` | `After` | `apparmor.service` | 相手も起動するとき、その後に開始する。 |
| `Service` | `Type` | `oneshot` | 起動の完了判定方式。Mount 節ではファイルシステムの型。 |
| `Service` | `RemainAfterExit` | `yes` | 起動コマンド終了後もアクティブとみなす。 |
| `Service` | `ExecStart` | `@BASE_SBINDIR@/apparmor_parser --replace --skip-cache @DATADIR@/beaglev-network/bv-network-drops.apparmor` | 起動時に実行する。空の設定は既存の一覧を消す。 |
| `Service` | `ProtectSystem` | `strict` | システム領域を読み取り専用にする範囲を定める。 |
| `Service` | `ReadOnlyPaths` | `/sys` | サービスから読み取り専用に見えるパス。 |
| `Service` | `ReadWritePaths` | `/sys/kernel/security` | サービスに書き込みを許すパス。基になるファイルシステムが読取専用なら変更しない。 |

## bv-network-drops.service

通信ドロップと受信統計の採取を低い CPU・I/O 優先度で実行する。 [設定ファイル](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/network/files/bv-network-drops.service)

| 節 | ディレクティブ | 値 | 役割 |
|---|---|---|---|
| `Unit` | `Description` | `Log BeagleV-Fire network drop deltas` | unit の短い説明。 |
| `Unit` | `Requires` | `bv-network-drops-policy.service` | 必要な unit の起動も要求する。順序は別に指定する。 |
| `Unit` | `After` | `systemd-networkd.service multi-user.target bv-network-drops-policy.service` | 相手も起動するとき、その後に開始する。 |
| `Service` | `Slice` | `system-bvmaintenance.slice` | サービスを所属させる cgroup の階層。 |
| `Service` | `Type` | `oneshot` | 起動の完了判定方式。Mount 節ではファイルシステムの型。 |
| `Service` | `ExecStart` | `@BINDIR@/busybox.nosuid sh @LIBEXECDIR@/bv-network-drops /sys /proc/net/snmp /proc/net/snmp6 ${RUNTIME_DIRECTORY}/counters` | 起動時に実行する。空の設定は既存の一覧を消す。 |
| `Service` | `DynamicUser` | `yes` | サービスの寿命に合わせてユーザーを割り当てる。 |
| `Service` | `CPUAffinity` | `0 1` | プロセスの初期 CPU マスク。 |
| `Service` | `CPUWeight` | `1` | 競合時の通常スケジューリングの相対配分。 |
| `Service` | `CPUSchedulingPolicy` | `batch` | プロセスの CPU スケジューリング方式。 |
| `Service` | `Nice` | `19` | 通常優先度の調整値。大きいほど低い優先度。 |
| `Service` | `IOSchedulingClass` | `best-effort` | プロセスの I/O 優先度クラス。 |
| `Service` | `IOSchedulingPriority` | `7` | クラス内の I/O 優先度。 |
| `Service` | `IOWeight` | `1` | 競合時のブロック I/O の相対配分。 |
| `Service` | `MemoryAccounting` | `yes` | cgroup のメモリを計測する。 |
| `Service` | `MemoryHigh` | `16M` | メモリ回収を強めるしきい値。 |
| `Service` | `MemoryMax` | `32M` | cgroup のメモリの上限。 |
| `Service` | `TasksMax` | `16` | cgroup 内のタスク数の上限。 |
| `Service` | `RuntimeDirectory` | `beaglev-network-drops` | 実行中に使う /run 配下のディレクトリ。 |
| `Service` | `RuntimeDirectoryMode` | `0700` | 実行時ディレクトリのモード。 |
| `Service` | `RuntimeDirectoryPreserve` | `yes` | 停止や再起動の際の実行時ディレクトリの保持方針。 |
| `Service` | `CapabilityBoundingSet` | 空 | プロセスが持てる capability の上限。 |
| `Service` | `NoNewPrivileges` | `yes` | exec による権限の追加を禁止する。 |
| `Service` | `PrivateDevices` | `yes` | 独立した限定的な /dev を使う。 |
| `Service` | `PrivateIPC` | `yes` | 別の IPC 名前空間を使う。 |
| `Service` | `PrivateTmp` | `yes` | 独立した一時ファイル領域を使う。 |
| `Service` | `ProtectSystem` | `strict` | システム領域を読み取り専用にする範囲を定める。 |
| `Service` | `ProtectHome` | `yes` | ホームディレクトリなどへのアクセスを制限する。 |
| `Service` | `ProtectKernelTunables` | `yes` | カーネルのチューニング用インターフェースへの書き込みを制限する。 |
| `Service` | `ProtectKernelModules` | `yes` | カーネルモジュールの操作を制限する。 |
| `Service` | `ProtectKernelLogs` | `yes` | カーネルログへのアクセスを制限する。 |
| `Service` | `ProtectControlGroups` | `yes` | cgroup ファイルシステムを保護する。 |
| `Service` | `RestrictAddressFamilies` | `AF_UNIX` | 作成できるソケットファミリーを制限する。 |
| `Service` | `RestrictRealtime` | `yes` | RT スケジューリングの利用を制限する。 |
| `Service` | `SystemCallFilter` | `@system-service` | 利用可能または禁止対象のシステムコールを定める。 |
| `Service` | `AppArmorProfile` | `bv-network-drops` | プロセスに適用する AppArmor プロファイル。 |

## bv-network-drops.timer

起動後と前回の監視が終わった後に監視を予約する。 [設定ファイル](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/network/files/bv-network-drops.timer)

| 節 | ディレクティブ | 値 | 役割 |
|---|---|---|---|
| `Unit` | `Description` | `Sample BeagleV-Fire network drops every minute` | unit の短い説明。 |
| `Timer` | `OnBootSec` | `1min` | 起動から最初のタイマー発火までの間隔。 |
| `Timer` | `OnUnitInactiveSec` | `1min` | 対象の停止から次回発火までの間隔。 |
| `Timer` | `AccuracySec` | `5s` | タイマーをまとめて実行できる精度幅。 |
| `Install` | `WantedBy` | `timers.target` | 有効化時に依存を追加するターゲット。 |

## irqbalance.service

通常の IRQ を対象 CPU に分配する。コンテナーでは実行しない。 [設定ファイル](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/network/files/irqbalance.service)

| 節 | ディレクティブ | 値 | 役割 |
|---|---|---|---|
| `Unit` | `Description` | `Balance BeagleV-Fire housekeeping interrupts` | unit の短い説明。 |
| `Unit` | `ConditionVirtualization` | `!container` | 仮想環境の条件に合う場合だけ起動する。 |
| `Unit` | `StartLimitIntervalSec` | `60s` | 起動回数を計数する期間。 |
| `Unit` | `StartLimitBurst` | `3` | 当該期間に受理する起動回数。 |
| `Service` | `ExecStart` | `@SBINDIR@/irqbalance --foreground --policyscript=@LIBEXECDIR@/bv-ethernet-irq` | 起動時に実行する。空の設定は既存の一覧を消す。 |
| `Service` | `Restart` | `on-failure` | 自動再起動の条件。 |
| `Service` | `RestartSec` | `5s` | 再起動までの待ち。 |
| `Service` | `RuntimeDirectory` | `irqbalance` | 実行中に使う /run 配下のディレクトリ。 |
| `Service` | `RuntimeDirectoryMode` | `0700` | 実行時ディレクトリのモード。 |
| `Service` | `NoNewPrivileges` | `yes` | exec による権限の追加を禁止する。 |
| `Service` | `PrivateDevices` | `yes` | 独立した限定的な /dev を使う。 |
| `Service` | `PrivateTmp` | `yes` | 独立した一時ファイル領域を使う。 |
| `Service` | `ProtectHome` | `yes` | ホームディレクトリなどへのアクセスを制限する。 |
| `Service` | `ProtectSystem` | `strict` | システム領域を読み取り専用にする範囲を定める。 |
| `Service` | `ProtectKernelModules` | `yes` | カーネルモジュールの操作を制限する。 |
| `Service` | `ReadOnlyPaths` | `/sys /proc/sys` | サービスから読み取り専用に見えるパス。 |
| `Service` | `ReadWritePaths` | `/proc/irq` | サービスに書き込みを許すパス。基になるファイルシステムが読取専用なら変更しない。 |
| `Service` | `RestrictAddressFamilies` | `AF_UNIX` | 作成できるソケットファミリーを制限する。 |
| `Install` | `WantedBy` | `multi-user.target` | 有効化時に依存を追加するターゲット。 |

## 10-bv-data.conf

RAUC が共有データ領域を使用する。更新中も他サービスの資源を残す。 [設定ファイル](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/rauc/files/10-bv-data.conf)

| 節 | ディレクティブ | 値 | 役割 |
|---|---|---|---|
| `Unit` | `RequiresMountsFor` | `/data` | 対象パスへアクセスするために必要なマウントを起動の依存にする。 |
| `Unit` | `StartLimitIntervalSec` | `60s` | 起動回数を計数する期間。 |
| `Unit` | `StartLimitBurst` | `3` | 当該期間に受理する起動回数。 |
| `Service` | `Restart` | `on-failure` | 自動再起動の条件。 |
| `Service` | `RestartSec` | `5s` | 再起動までの待ち。 |
| `Service` | `CPUWeight` | `50` | 競合時の通常スケジューリングの相対配分。 |
| `Service` | `IOWeight` | `50` | 競合時のブロック I/O の相対配分。 |
| `Service` | `MemoryHigh` | `192M` | メモリ回収を強めるしきい値。 |
| `Service` | `MemoryMax` | `384M` | cgroup のメモリの上限。 |
| `Service` | `TasksMax` | `64` | cgroup 内のタスク数の上限。 |
| `Service` | `NoNewPrivileges` | `yes` | exec による権限の追加を禁止する。 |
| `Service` | `ProtectSystem` | `full` | システム領域を読み取り専用にする範囲を定める。 |
| `Service` | `ProtectHome` | `yes` | ホームディレクトリなどへのアクセスを制限する。 |
| `Service` | `ProtectKernelTunables` | `yes` | カーネルのチューニング用インターフェースへの書き込みを制限する。 |
| `Service` | `ProtectKernelModules` | `yes` | カーネルモジュールの操作を制限する。 |
| `Service` | `ProtectKernelLogs` | `yes` | カーネルログへのアクセスを制限する。 |
| `Service` | `ProtectControlGroups` | `yes` | cgroup ファイルシステムを保護する。 |
| `Service` | `RestrictAddressFamilies` | `AF_UNIX AF_INET AF_INET6 AF_NETLINK` | 作成できるソケットファミリーを制限する。 |

## bv-rauc-mark-good.service

起動と共有領域の条件を満たしたスロットを成功として記録する。 [設定ファイル](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/rauc/files/bv-rauc-mark-good.service)

| 節 | ディレクティブ | 値 | 役割 |
|---|---|---|---|
| `Unit` | `Description` | `Confirm the healthy BeagleV-Fire RAUC boot slot` | unit の短い説明。 |
| `Unit` | `Wants` | `data.mount rauc.service systemd-networkd.service unbound.service chronyd.service sshd.service` | 関連 unit の起動を試みる。相手が失敗してもこの unit を必ず停止するわけではない。 |
| `Unit` | `After` | `data.mount rauc.service systemd-networkd.service unbound.service chronyd.service sshd.service` | 相手も起動するとき、その後に開始する。 |
| `Service` | `Type` | `oneshot` | 起動の完了判定方式。Mount 節ではファイルシステムの型。 |
| `Service` | `ExecStart` | `@LIBEXECDIR@/bv-rauc-mark-good` | 起動時に実行する。空の設定は既存の一覧を消す。 |
| `Service` | `StandardOutput` | `journal+console` | 標準出力の送り先。 |
| `Service` | `StandardError` | `journal+console` | 標準エラーの送り先。 |
| `Service` | `CapabilityBoundingSet` | `CAP_SYS_ADMIN` | プロセスが持てる capability の上限。 |
| `Service` | `NoNewPrivileges` | `yes` | exec による権限の追加を禁止する。 |
| `Service` | `ProtectSystem` | `strict` | システム領域を読み取り専用にする範囲を定める。 |
| `Service` | `ReadWritePaths` | `-/data` | サービスに書き込みを許すパス。基になるファイルシステムが読取専用なら変更しない。 |
| `Service` | `ProtectHome` | `yes` | ホームディレクトリなどへのアクセスを制限する。 |
| `Service` | `PrivateTmp` | `yes` | 独立した一時ファイル領域を使う。 |
| `Service` | `ProtectKernelTunables` | `yes` | カーネルのチューニング用インターフェースへの書き込みを制限する。 |
| `Service` | `ProtectKernelModules` | `yes` | カーネルモジュールの操作を制限する。 |
| `Service` | `ProtectKernelLogs` | `yes` | カーネルログへのアクセスを制限する。 |
| `Service` | `ProtectControlGroups` | `yes` | cgroup ファイルシステムを保護する。 |
| `Service` | `SystemCallFilter` | `@system-service` | 利用可能または禁止対象のシステムコールを定める。 |
| `Service` | `RestrictAddressFamilies` | `AF_UNIX` | 作成できるソケットファミリーを制限する。 |
| `Install` | `WantedBy` | `multi-user.target` | 有効化時に依存を追加するターゲット。 |

## 10-bv-watchdog.conf

systemd 自体の watchdog とサービスごとの資源会計を指定する。 [設定ファイル](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/rt-config/files/10-bv-watchdog.conf)

| 節 | ディレクティブ | 値 | 役割 |
|---|---|---|---|
| `Manager` | `WatchdogDevice` | `/dev/watchdog0` | PID 1 が利用するハードウェア watchdog。 |
| `Manager` | `RuntimeWatchdogSec` | `15s` | 稼働中のハードウェア watchdog の要求時間。 |
| `Manager` | `RebootWatchdogSec` | `25s` | 再起動の後半で使うハードウェア watchdog の要求時間。 |
| `Manager` | `DefaultCPUAccounting` | `yes` | CPU 会計のマネージャー既定値。 |
| `Manager` | `DefaultIOAccounting` | `yes` | I/O 会計のマネージャー既定値。 |
| `Manager` | `DefaultMemoryAccounting` | `yes` | メモリ会計のマネージャー既定値。 |
| `Manager` | `DefaultTasksAccounting` | `yes` | タスク会計のマネージャー既定値。 |

## 20-bv-irqbalance.conf

irqbalance を CPU 0–1 で動かし、IRQ 配置先から CPU 2–3 を除外する。 [設定ファイル](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/rt-config/files/20-bv-irqbalance.conf)

| 節 | ディレクティブ | 値 | 役割 |
|---|---|---|---|
| `Service` | `Environment` | `IRQBALANCE_BANNED_CPULIST=2,3` | 起動時の環境変数。 |
| `Service` | `CPUAffinity` | `0-1` | プロセスの初期 CPU マスク。 |

## 20-housekeeping.conf

一般処理を CPU 0–2 に制限する。 [設定ファイル](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/rt-config/files/20-housekeeping.conf)

| 節 | ディレクティブ | 値 | 役割 |
|---|---|---|---|
| `Slice` | `AllowedCPUs` | `0-2` | cgroup で利用できる CPU の上限。 |

## rt.slice

RT 作業を CPU 3 に置き、資源を優先配分する。 [設定ファイル](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/rt-config/files/rt.slice)

| 節 | ディレクティブ | 値 | 役割 |
|---|---|---|---|
| `Slice` | `AllowedCPUs` | `0-3` | cgroup で利用できる CPU の上限。 |
| `Slice` | `CPUWeight` | `10000` | 競合時の通常スケジューリングの相対配分。 |
| `Slice` | `IOWeight` | `10000` | 競合時のブロック I/O の相対配分。 |
| `Slice` | `MemorySwapMax` | `0` | cgroup に許すスワップの上限。 |

## system-bvmaintenance.slice

共有データの保守を CPU 0–1 に置き、資源の優先度を下げる。 [設定ファイル](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/rt-config/files/system-bvmaintenance.slice)

| 節 | ディレクティブ | 値 | 役割 |
|---|---|---|---|
| `Unit` | `Description` | `BeagleV-Fire background maintenance` | unit の短い説明。 |
| `Slice` | `AllowedCPUs` | `0-1` | cgroup で利用できる CPU の上限。 |
| `Slice` | `CPUWeight` | `1` | 競合時の通常スケジューリングの相対配分。 |
| `Slice` | `IOWeight` | `1` | 競合時のブロック I/O の相対配分。 |

## beaglev-rt-led.service

GPIO device が出現したときに udev の `SYSTEMD_WANTS` で RT デモを開始する。起動 transaction からは外し、GPIO がまだ無い起動直後に dependency failure を残さない。サービス用 watchdog はシステム全体の watchdog とは別。 [設定ファイル](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/rt-led/files/beaglev-rt-led.service)

| 節 | ディレクティブ | 値 | 役割 |
|---|---|---|---|
| `Unit` | `Description` | `BeagleV-Fire real-time LED demo` | unit の短い説明。 |
| `Unit` | `BindsTo` | `dev-bv_rt_led_gpio.device` | 相手が非アクティブになったときにこの unit も停止する。 |
| `Unit` | `After` | `dev-bv_rt_led_gpio.device` | 相手も起動するとき、その後に開始する。 |
| `Unit` | `StartLimitIntervalSec` | `60s` | 起動回数を計数する期間。 |
| `Unit` | `StartLimitBurst` | `3` | 当該期間に受理する起動回数。 |
| `Service` | `Type` | `notify` | 起動の完了判定方式。Mount 節ではファイルシステムの型。 |
| `Service` | `ExecStart` | `@BINDIR@/beaglev-rt-led --chip /dev/bv_rt_led_gpio` | 起動時に実行する。空の設定は既存の一覧を消す。 |
| `Service` | `Slice` | `rt.slice` | サービスを所属させる cgroup の階層。 |
| `Service` | `CPUAffinity` | `0-2` | プロセスの初期 CPU マスク。 |
| `Service` | `CPUWeight` | `10000` | 競合時の通常スケジューリングの相対配分。 |
| `Service` | `IOWeight` | `10000` | 競合時のブロック I/O の相対配分。 |
| `Service` | `Nice` | `-20` | 通常優先度の調整値。大きいほど低い優先度。 |
| `Service` | `IOSchedulingClass` | `realtime` | プロセスの I/O 優先度クラス。 |
| `Service` | `IOSchedulingPriority` | `0` | クラス内の I/O 優先度。 |
| `Service` | `OOMScoreAdjust` | `-1000` | OOM killer の候補としての重みを調整する。 |
| `Service` | `MemorySwapMax` | `0` | cgroup に許すスワップの上限。 |
| `Service` | `User` | `beaglev-rt-led` | サービスを実行するユーザー。 |
| `Service` | `Group` | `beaglev-rt-led` | サービスを実行するグループ。 |
| `Service` | `WatchdogSec` | `5s` | サービス通知の監視時間。 |
| `Service` | `Restart` | `on-failure` | 自動再起動の条件。 |
| `Service` | `RestartSec` | `5s` | 再起動までの待ち。 |
| `Service` | `RuntimeDirectory` | `beaglev-rt-led` | 実行中に使う /run 配下のディレクトリ。 |
| `Service` | `RuntimeDirectoryMode` | `0750` | 実行時ディレクトリのモード。 |
| `Service` | `RuntimeDirectoryPreserve` | `yes` | 停止や再起動の際の実行時ディレクトリの保持方針。 |
| `Service` | `LimitMEMLOCK` | `64M` | メモリを固定できる量。 |
| `Service` | `NoNewPrivileges` | `yes` | exec による権限の追加を禁止する。 |
| `Service` | `PrivateTmp` | `disconnected` | 独立した一時ファイル領域を使う。 |
| `Service` | `ProtectSystem` | `strict` | システム領域を読み取り専用にする範囲を定める。 |
| `Service` | `ProtectHome` | `yes` | ホームディレクトリなどへのアクセスを制限する。 |
| `Service` | `ProtectControlGroups` | `yes` | cgroup ファイルシステムを保護する。 |
| `Service` | `ProtectKernelModules` | `yes` | カーネルモジュールの操作を制限する。 |
| `Service` | `ProtectKernelTunables` | `yes` | カーネルのチューニング用インターフェースへの書き込みを制限する。 |
| `Service` | `ProtectKernelLogs` | `yes` | カーネルログへのアクセスを制限する。 |
| `Service` | `RestrictAddressFamilies` | `AF_UNIX` | 作成できるソケットファミリーを制限する。 |
| `Service` | `CapabilityBoundingSet` | `CAP_SYS_NICE CAP_IPC_LOCK` | プロセスが持てる capability の上限。 |
| `Service` | `AmbientCapabilities` | `CAP_SYS_NICE CAP_IPC_LOCK` | 非特権として起動した後も渡す capability。 |
| `Service` | `MemoryDenyWriteExecute` | `yes` | 書き込み可能な実行メモリの作成などを制限する。 |
| `Service` | `RestrictRealtime` | `no` | RT スケジューリングの利用を制限する。 |
| `Service` | `DevicePolicy` | `closed` | デバイスへのアクセス方針。 |
| `Service` | `DeviceAllow` | `/dev/bv_rt_led_gpio rw` | 方針から例外として許すデバイスと操作。 |


## RT LED 比較サービス

[ユニット生成処理](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/rt-led/rt-led-comparison-units.inc) は、既存の LED ユニットをテンプレートとして各レシピの `do_install` で 4 ファイルを生成します。そのため、比較用の `.service` ファイルはソースツリーにはありません。製品では各サービスを個別に起動・停止できます。GPIO device が出現したとき、比較用の udev rule が `SYSTEMD_WANTS` で各サービスを起動します。

| 方式 | 生成するファイル | 実行時ディレクトリ |
|---|---|---|
| C | `beaglev-rt-led-unpinned-c.service` | `/run/beaglev-rt-led-unpinned-c/` |
| Rust | `beaglev-rt-led-unpinned-rust.service` | `/run/beaglev-rt-led-unpinned-rust/` |
| Wasmi | `beaglev-rt-led-unpinned-wasmi.service` | `/run/beaglev-rt-led-unpinned-wasmi/` |
| WAMR | `beaglev-rt-led-unpinned-wamr.service` | `/run/beaglev-rt-led-unpinned-wamr/` |

実行ファイルはユニットごとに異なります。GPIO の準備待ち、読み書き制限、watchdog、5 秒後の再起動と 60 秒間に 3 回の起動制限は既存版と同じです。

各サービスは、`CPUAffinity=0-2` と cgroup の `AllowedCPUs=0-2` で CPU 0–2 に制限します。起動は `multi-user.target` ではなく GPIO device 出現に結び付けます。AppArmor は unit ごとに別のプロファイルを適用し、Wasm 版にだけ共有モジュールの読み取りを許可します。Wasmi と WAMR はインタープリターを使うので、`MemoryDenyWriteExecute=yes` は維持します。

## fstrim.service

週次 timer から起動される trim 本体。製品側で unit を提供し、詳細な対象と資源制限は `10-bv-fstrim-data.conf` に分ける。 [設定ファイル](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/storage/files/fstrim.service)

| 節 | ディレクティブ | 値 | 役割 |
|---|---|---|---|
| `Unit` | `Description` | `Discard unused blocks on filesystems` | 人間向けの説明。 |
| `Unit` | `Documentation` | `man:fstrim(8)` | 関連する説明文書。 |
| `Unit` | `ConditionVirtualization` | `!container` | コンテナでは実行しない。 |
| `Service` | `Type` | `oneshot` | 短時間で終わる処理として起動する。 |
| `Service` | `ExecStart` | `@BASE_SBINDIR@/fstrim --verbose /data` | 起動時に実行する。 |

## fstrim.timer

週次 trim の発火本体。製品側で unit を提供し、製品固有の時刻条件は `10-bv-fstrim-timer.conf` に分ける。 [設定ファイル](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/storage/files/fstrim.timer)

| 節 | ディレクティブ | 値 | 役割 |
|---|---|---|---|
| `Unit` | `Description` | `Discard unused filesystem blocks once a week` | 人間向けの説明。 |
| `Unit` | `Documentation` | `man:fstrim(8)` | 関連する説明文書。 |
| `Unit` | `ConditionVirtualization` | `!container` | コンテナでは実行しない。 |
| `Unit` | `ConditionPathExists` | `!/etc/initrd-release` | initramfs では実行しない。 |
| `Timer` | `OnCalendar` | `weekly` | カレンダー時刻による発火条件。 |
| `Timer` | `AccuracySec` | `1h` | 発火精度。 |
| `Timer` | `Persistent` | `true` | 電源停止などで逃したカレンダータイマーの実行を補うか指定する。 |
| `Timer` | `RandomizedDelaySec` | `100min` | 複数の処理が重なるのを避けるランダムな遅れの上限。 |
| `Install` | `WantedBy` | `timers.target` | timer 起動対象への所属。 |

## 10-bv-fstrim-data.conf

実際にマウントした /data だけを低い優先度で trim する。 [設定ファイル](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/storage/files/10-bv-fstrim-data.conf)

| 節 | ディレクティブ | 値 | 役割 |
|---|---|---|---|
| `Unit` | `RequiresMountsFor` | `/data` | 対象パスへアクセスするために必要なマウントを起動の依存にする。 |
| `Unit` | `ConditionPathIsMountPoint` | `/data` | 対象がマウントポイントなら実行する。 |
| `Service` | `Slice` | `system-bvmaintenance.slice` | サービスを所属させる cgroup の階層。 |
| `Service` | `ExecStart` | 空 | 起動時に実行する。空の設定は既存の一覧を消す。 |
| `Service` | `ExecStart` | `@BASE_SBINDIR@/fstrim --verbose /data` | 起動時に実行する。空の設定は既存の一覧を消す。 |
| `Service` | `CPUAffinity` | `0 1` | プロセスの初期 CPU マスク。 |
| `Service` | `CPUWeight` | `1` | 競合時の通常スケジューリングの相対配分。 |
| `Service` | `CPUSchedulingPolicy` | `idle` | プロセスの CPU スケジューリング方式。 |
| `Service` | `Nice` | `19` | 通常優先度の調整値。大きいほど低い優先度。 |
| `Service` | `IOSchedulingClass` | `idle` | プロセスの I/O 優先度クラス。 |
| `Service` | `IOWeight` | `1` | 競合時のブロック I/O の相対配分。 |
| `Service` | `OOMScoreAdjust` | `1000` | OOM killer の候補としての重みを調整する。 |
| `Service` | `MemoryHigh` | `32M` | メモリ回収を強めるしきい値。 |
| `Service` | `MemoryMax` | `64M` | cgroup のメモリの上限。 |
| `Service` | `TasksMax` | `16` | cgroup 内のタスク数の上限。 |
| `Service` | `NoNewPrivileges` | `yes` | exec による権限の追加を禁止する。 |
| `Service` | `ProtectSystem` | `strict` | システム領域を読み取り専用にする範囲を定める。 |
| `Service` | `ProtectHome` | `yes` | ホームディレクトリなどへのアクセスを制限する。 |
| `Service` | `ProtectKernelTunables` | `yes` | カーネルのチューニング用インターフェースへの書き込みを制限する。 |
| `Service` | `ProtectKernelModules` | `yes` | カーネルモジュールの操作を制限する。 |
| `Service` | `ProtectKernelLogs` | `yes` | カーネルログへのアクセスを制限する。 |
| `Service` | `ProtectControlGroups` | `yes` | cgroup ファイルシステムを保護する。 |
| `Service` | `ReadWritePaths` | `/data` | サービスに書き込みを許すパス。基になるファイルシステムが読取専用なら変更しない。 |

## 10-bv-fstrim-timer.conf

毎週の処理時刻をずらす。停止中に逃した trim は起動時に取り戻さない。 [設定ファイル](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/storage/files/10-bv-fstrim-timer.conf)

| 節 | ディレクティブ | 値 | 役割 |
|---|---|---|---|
| `Timer` | `OnCalendar` | 空 | カレンダー時刻による発火条件。 |
| `Timer` | `OnCalendar` | `weekly` | カレンダー時刻による発火条件。 |
| `Timer` | `RandomizedDelaySec` | `1h` | 複数の処理が重なるのを避けるランダムな遅れの上限。 |
| `Timer` | `Persistent` | `false` | 電源停止などで逃したカレンダータイマーの実行を補うか指定する。 |

## 10-bv-journal-data.conf

ジャーナルのフラッシュ前に永続ログ用のディレクトリを準備する。 [設定ファイル](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/storage/files/10-bv-journal-data.conf)

| 節 | ディレクティブ | 値 | 役割 |
|---|---|---|---|
| `Unit` | `RequiresMountsFor` | `/data /var/volatile` | 対象パスへアクセスするために必要なマウントを起動の依存にする。 |
| `Service` | `ExecStartPre` | `@BINDIR@/systemd-tmpfiles --create @SYSCONFDIR@/systemd/bv-journal-tmpfiles.conf` | 起動コマンドより前に実行する。 |

## 10-bv-pstore-data.conf

予約 DDR のクラッシュ記録を /data/pstore に回収し、世代を整理する。 [設定ファイル](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/storage/files/10-bv-pstore-data.conf)

| 節 | ディレクティブ | 値 | 役割 |
|---|---|---|---|
| `Unit` | `RequiresMountsFor` | `/data` | 対象パスへアクセスするために必要なマウントを起動の依存にする。 |
| `Unit` | `ConditionDirectoryNotEmpty` | 空 | 対象ディレクトリが空でないとき実行する。空の代入は条件を解除する。 |
| `Unit` | `ConditionVirtualization` | `!container` | 仮想環境の条件に合う場合だけ起動する。 |
| `Unit` | `ConditionPathIsMountPoint` | `/data` | 対象がマウントポイントなら実行する。 |
| `Service` | `CPUAffinity` | `0 1` | プロセスの初期 CPU マスク。 |
| `Service` | `Nice` | `19` | 通常優先度の調整値。大きいほど低い優先度。 |
| `Service` | `IOSchedulingClass` | `best-effort` | プロセスの I/O 優先度クラス。 |
| `Service` | `IOSchedulingPriority` | `7` | クラス内の I/O 優先度。 |
| `Service` | `StateDirectory` | 空 | 永続状態用として systemd が用意するディレクトリ。 |
| `Service` | `ExecStartPre` | `@BASE_BINDIR@/mkdir -p -m 0700 /data/pstore` | 起動コマンドより前に実行する。 |
| `Service` | `ExecStartPre` | `-@LIBEXECDIR@/bv-pstore-count /sys/fs/pstore` | 起動コマンドより前に実行する。 |
| `Service` | `ExecStartPre` | `-@LIBEXECDIR@/bv-pstore-retain --prepare /sys/fs/pstore /data/pstore` | 起動コマンドより前に実行する。 |
| `Service` | `ExecStart` | 空 | 起動時に実行する。空の設定は既存の一覧を消す。 |
| `Service` | `ExecStart` | `@SYSTEMD_LIBEXECDIR@/systemd-pstore /sys/fs/pstore /data/pstore` | 起動時に実行する。空の設定は既存の一覧を消す。 |
| `Service` | `ExecStartPost` | `@LIBEXECDIR@/bv-pstore-retain /data/pstore` | 起動コマンドより後に実行する。 |

## bv-boot-health.service

起動診断を低い優先度と制限した資源で採取する。 [設定ファイル](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/storage/files/bv-boot-health.service)

| 節 | ディレクティブ | 値 | 役割 |
|---|---|---|---|
| `Unit` | `Description` | `Log BeagleV-Fire boot and storage health` | unit の短い説明。 |
| `Unit` | `After` | `systemd-pstore.service` | 相手も起動するとき、その後に開始する。 |
| `Service` | `Type` | `oneshot` | 起動の完了判定方式。Mount 節ではファイルシステムの型。 |
| `Service` | `ExecStart` | `-@BINDIR@/busybox.nosuid sh @LIBEXECDIR@/bv-boot-health` | 起動時に実行する。空の設定は既存の一覧を消す。 |
| `Service` | `CPUAffinity` | `0 1` | プロセスの初期 CPU マスク。 |
| `Service` | `Nice` | `19` | 通常優先度の調整値。大きいほど低い優先度。 |
| `Service` | `IOSchedulingClass` | `best-effort` | プロセスの I/O 優先度クラス。 |
| `Service` | `IOSchedulingPriority` | `7` | クラス内の I/O 優先度。 |
| `Service` | `MemoryMax` | `16M` | cgroup のメモリの上限。 |
| `Service` | `TasksMax` | `16` | cgroup 内のタスク数の上限。 |
| `Service` | `CapabilityBoundingSet` | 空 | プロセスが持てる capability の上限。 |
| `Service` | `NoNewPrivileges` | `yes` | exec による権限の追加を禁止する。 |
| `Service` | `PrivateIPC` | `yes` | 別の IPC 名前空間を使う。 |
| `Service` | `PrivateTmp` | `yes` | 独立した一時ファイル領域を使う。 |
| `Service` | `ProtectSystem` | `strict` | システム領域を読み取り専用にする範囲を定める。 |
| `Service` | `ProtectHome` | `yes` | ホームディレクトリなどへのアクセスを制限する。 |
| `Service` | `ProtectKernelTunables` | `yes` | カーネルのチューニング用インターフェースへの書き込みを制限する。 |
| `Service` | `ProtectKernelModules` | `yes` | カーネルモジュールの操作を制限する。 |
| `Service` | `ProtectControlGroups` | `yes` | cgroup ファイルシステムを保護する。 |
| `Service` | `RestrictRealtime` | `yes` | RT スケジューリングの利用を制限する。 |
| `Install` | `WantedBy` | `multi-user.target` | 有効化時に依存を追加するターゲット。 |

## bv-btrfs-scrub.service

マウントした /data の Btrfs データとメタデータを低い優先度で検査する。 [設定ファイル](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/storage/files/bv-btrfs-scrub.service)

| 節 | ディレクティブ | 値 | 役割 |
|---|---|---|---|
| `Unit` | `Description` | `Scrub BeagleV-Fire persistent Btrfs data` | unit の短い説明。 |
| `Unit` | `RequiresMountsFor` | `/data` | 対象パスへアクセスするために必要なマウントを起動の依存にする。 |
| `Unit` | `ConditionPathIsMountPoint` | `/data` | 対象がマウントポイントなら実行する。 |
| `Service` | `Slice` | `system-bvmaintenance.slice` | サービスを所属させる cgroup の階層。 |
| `Service` | `Type` | `oneshot` | 起動の完了判定方式。Mount 節ではファイルシステムの型。 |
| `Service` | `ExecStart` | `@BINDIR@/btrfs scrub start -B /data` | 起動時に実行する。空の設定は既存の一覧を消す。 |
| `Service` | `CPUAffinity` | `0 1` | プロセスの初期 CPU マスク。 |
| `Service` | `CPUWeight` | `1` | 競合時の通常スケジューリングの相対配分。 |
| `Service` | `CPUSchedulingPolicy` | `idle` | プロセスの CPU スケジューリング方式。 |
| `Service` | `IOSchedulingClass` | `idle` | プロセスの I/O 優先度クラス。 |
| `Service` | `IOWeight` | `1` | 競合時のブロック I/O の相対配分。 |
| `Service` | `Nice` | `19` | 通常優先度の調整値。大きいほど低い優先度。 |
| `Service` | `OOMScoreAdjust` | `1000` | OOM killer の候補としての重みを調整する。 |
| `Service` | `MemoryHigh` | `32M` | メモリ回収を強めるしきい値。 |
| `Service` | `MemoryMax` | `64M` | cgroup のメモリの上限。 |
| `Service` | `TasksMax` | `16` | cgroup 内のタスク数の上限。 |
| `Service` | `NoNewPrivileges` | `yes` | exec による権限の追加を禁止する。 |
| `Service` | `PrivateTmp` | `yes` | 独立した一時ファイル領域を使う。 |
| `Service` | `ProtectSystem` | `strict` | システム領域を読み取り専用にする範囲を定める。 |
| `Service` | `ProtectHome` | `yes` | ホームディレクトリなどへのアクセスを制限する。 |
| `Service` | `ProtectKernelTunables` | `yes` | カーネルのチューニング用インターフェースへの書き込みを制限する。 |
| `Service` | `ProtectKernelModules` | `yes` | カーネルモジュールの操作を制限する。 |
| `Service` | `ProtectKernelLogs` | `yes` | カーネルログへのアクセスを制限する。 |
| `Service` | `ProtectControlGroups` | `yes` | cgroup ファイルシステムを保護する。 |
| `Service` | `StateDirectory` | `btrfs` | 永続状態用として systemd が用意するディレクトリ。 |
| `Service` | `ReadWritePaths` | `/data` | サービスに書き込みを許すパス。基になるファイルシステムが読取専用なら変更しない。 |

## bv-btrfs-scrub.timer

scrub の実行時刻を設定する。 [設定ファイル](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/storage/files/bv-btrfs-scrub.timer)

| 節 | ディレクティブ | 値 | 役割 |
|---|---|---|---|
| `Unit` | `Description` | `Schedule a monthly scrub of BeagleV-Fire persistent data` | unit の短い説明。 |
| `Timer` | `OnCalendar` | `monthly` | カレンダー時刻による発火条件。 |
| `Timer` | `RandomizedDelaySec` | `6h` | 複数の処理が重なるのを避けるランダムな遅れの上限。 |
| `Install` | `WantedBy` | `timers.target` | 有効化時に依存を追加するターゲット。 |

## bv-zram.service

RAM 内スワップを開始・停止する。 [設定ファイル](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/storage/files/bv-zram.service)

| 節 | ディレクティブ | 値 | 役割 |
|---|---|---|---|
| `Unit` | `Description` | `BeagleV-Fire 512 MiB compressed swap` | unit の短い説明。 |
| `Service` | `Type` | `oneshot` | 起動の完了判定方式。Mount 節ではファイルシステムの型。 |
| `Service` | `RemainAfterExit` | `yes` | 起動コマンド終了後もアクティブとみなす。 |
| `Service` | `ExecStart` | `@LIBEXECDIR@/bv-zram start` | 起動時に実行する。空の設定は既存の一覧を消す。 |
| `Service` | `ExecStop` | `@LIBEXECDIR@/bv-zram stop` | 停止時に実行する。 |
| `Service` | `MemoryMax` | `32M` | cgroup のメモリの上限。 |
| `Service` | `TasksMax` | `16` | cgroup 内のタスク数の上限。 |
| `Service` | `CapabilityBoundingSet` | `CAP_SYS_ADMIN` | プロセスが持てる capability の上限。 |
| `Service` | `NoNewPrivileges` | `yes` | exec による権限の追加を禁止する。 |
| `Service` | `ProtectSystem` | `strict` | システム領域を読み取り専用にする範囲を定める。 |
| `Service` | `ProtectHome` | `yes` | ホームディレクトリなどへのアクセスを制限する。 |
| `Service` | `PrivateTmp` | `yes` | 独立した一時ファイル領域を使う。 |
| `Service` | `ProtectKernelLogs` | `yes` | カーネルログへのアクセスを制限する。 |
| `Service` | `ProtectControlGroups` | `yes` | cgroup ファイルシステムを保護する。 |
| `Service` | `ReadWritePaths` | `/sys/block/zram0` | サービスに書き込みを許すパス。基になるファイルシステムが読取専用なら変更しない。 |
| `Service` | `DevicePolicy` | `closed` | デバイスへのアクセス方針。 |
| `Service` | `DeviceAllow` | `/dev/zram0 rw` | 方針から例外として許すデバイスと操作。 |
| `Service` | `SystemCallFilter` | `@system-service @swap` | 利用可能または禁止対象のシステムコールを定める。 |
| `Install` | `WantedBy` | `multi-user.target` | 有効化時に依存を追加するターゲット。 |

## data.mount

スロット間で共有する Btrfs 領域を /data にマウントする。 [設定ファイル](https://github.com/uist1idrju3i/study-BeagleV-Fire/blob/main/meta-beaglev-rt/recipes-core/storage/files/data.mount)

| 節 | ディレクティブ | 値 | 役割 |
|---|---|---|---|
| `Unit` | `Description` | `BeagleV-Fire persistent data` | unit の短い説明。 |
| `Mount` | `What` | `/dev/disk/by-partlabel/bv-data` | マウントする対象。 |
| `Mount` | `Where` | `/data` | マウントする位置。 |
| `Mount` | `Type` | `btrfs` | 起動の完了判定方式。Mount 節ではファイルシステムの型。 |
| `Mount` | `Options` | `noatime,compress=zstd:3,nodev,nosuid` | マウントオプション。 |
| `Install` | `WantedBy` | `local-fs.target` | 有効化時に依存を追加するターゲット。 |
