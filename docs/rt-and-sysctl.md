# RT の CPU 配置と sysctl

一般処理は CPU 0–2、保守は CPU 0–1、Ethernet の MAC IRQ は CPU 2、RT LED の作業スレッドは CPU 3 に置きます。設定だけでは遅延の上限を保証しません。

![RT の CPU・IRQ 配置と cgroup](diagrams/06-rt-cpu-irq-resource-isolation.drawio.svg)

`beaglev-rt-config.bb` が以下の設定を配布します。キーの前のハイフンは書き込みエラーを致命的に扱わない指定です。`all`、`default` と個別インターフェースの値の関係はキーごとに異なります。

## 90-bv-hardening.conf

| キー | 値 | 役割と理由 |
|---|---|---|
| `kernel.dmesg_restrict` | `1` | 非特権ユーザーのカーネルログ参照を制限する。 |
| `kernel.kptr_restrict` | `2` | 対象インターフェースでカーネルポインターを表示しない。 |
| `kernel.yama.ptrace_scope` | `1` | デバッグ対象を原則として親子関係などに限定する。 |
| `kernel.randomize_va_space` | `2` | ヒープを含めてユーザー空間の配置をランダム化する。 |
| `kernel.panic` | `60` | panic から再起動まで 60 秒待つ。 |
| `kernel.panic_on_oops` | `1` | oops を panic にする。 |
| `kernel.timer_migration` | `0` | アイドル CPU のタイマーを別の CPU へまとめる動作を止める。 |
| `kernel.watchdog_cpumask` | `0-2` | ロックアップ監視から CPU 3 を外す。 |
| `kernel.softlockup_panic` | `1` | ソフトロックアップを panic にする。 |
| `kernel.hardlockup_panic` | `1` | ハードロックアップを panic にする。 |
| `kernel.hung_task_panic` | `1` | ハングタスク検出時に panic へ移る。 |
| `kernel.hung_task_timeout_secs` | `120` | 中断不能で進まないタスクを検出する時間。 |
| `vm.stat_interval` | `120` | VM 統計の更新間隔を 120 秒にする。 |
| `vm.panic_on_oom` | `0` | 通常の OOM 処理を使う。 |
| `net.core.default_qdisc` | `fq` | フロー別の送信キュー制御を選ぶ。 |
| `net.ipv4.tcp_congestion_control` | `bbr` | TCP の既定輻輳制御に BBR を選ぶ。 |
| `net.ipv4.ip_forward` | `0` | 機器を IPv4 ルーターとして使わない。 |
| `net.ipv4.conf.all.rp_filter` | `1` | 受信元への逆方向経路をインターフェースと照合する。 |
| `net.ipv4.conf.default.rp_filter` | `1` | 新規インターフェースにも厳格な逆方向確認を指定する。 |
| `net.ipv4.conf.all.accept_source_route` | `0` | 受信した送信元経路指定を使わない。 |
| `net.ipv4.conf.default.accept_source_route` | `0` | 新規インターフェースでも送信元経路指定を使わない。 |
| `net.ipv4.icmp_echo_ignore_broadcasts` | `1` | ブロードキャストなどへの ICMP echo に応答しない。 |
| `net.ipv4.icmp_ignore_bogus_error_responses` | `1` | 不正なブロードキャスト宛 ICMP エラーに関するログを抑える。 |
| `fs.suid_dumpable` | `0` | 権限が変わるプロセスのコアダンプを既定で禁止する。 |
| `fs.protected_hardlinks` | `1` | 他人のファイルへのハードリンク作成を制限する。 |
| `fs.protected_symlinks` | `1` | sticky ディレクトリでシンボリックリンク追跡を制限する。 |
| `fs.protected_fifos` | `2` | グループまたは全員が書ける sticky ディレクトリで、他人の FIFO を対象にした作成操作を制限する。 |
| `fs.protected_regular` | `2` | 同じ共有ディレクトリで、他人の通常ファイルを対象にした作成操作を制限する。 |
| `net.ipv4.conf.all.accept_redirects` | `0` | IPv4 Redirect を受け入れない方針。 |
| `net.ipv4.conf.default.accept_redirects` | `0` | 新規インターフェースでも IPv4 Redirect を受け入れない。 |
| `net.ipv4.conf.all.send_redirects` | `0` | IPv4 Redirect を送らない方針。 |
| `net.ipv4.conf.default.send_redirects` | `0` | 新規インターフェースでも IPv4 Redirect を送らない。 |
| `net.ipv4.tcp_syncookies` | `1` | SYN キューがあふれた場合に SYN cookies を使う。 |
| `net.ipv4.tcp_keepalive_time` | `600` | keepalive を有効にした TCP の最初の送信まで 600 秒待つ。 |
| `net.ipv4.tcp_keepalive_intvl` | `10` | keepalive の再送を 10 秒間隔にする。 |
| `net.ipv4.tcp_keepalive_probes` | `6` | keepalive の試行を 6 回までにする。 |
| `net.core.netdev_max_backlog` | `4096` | 処理が追いつかないときの受信キューの最大パケット数。 |
| `net.core.rmem_default` | `1048576` | ソケット受信バッファの既定を 1 MiB にする。 |
| `net.core.rmem_max` | `33554432` | ソケット受信バッファの上限を 32 MiB にする。 |
| `net.core.wmem_default` | `262144` | ソケット送信バッファの既定を 256 KiB にする。 |
| `net.core.wmem_max` | `4194304` | ソケット送信バッファの上限を 4 MiB にする。 |
| `net.ipv6.conf.all.accept_redirects` | `0` | IPv6 Redirect を受け入れない方針。 |
| `net.ipv6.conf.default.accept_redirects` | `0` | 新規インターフェースでも IPv6 Redirect を受け入れない。 |

## 91-bv-memory.conf

| キー | 値 | 役割と理由 |
|---|---|---|
| `vm.swappiness` | `10` | スワップの相対的な使用傾向を低くする。 |
| `vm.dirty_ratio` | `10` | 書き込み中のプロセス自身が書き戻しを始める割合。 |
| `vm.dirty_background_ratio` | `5` | バックグラウンド書き戻しを始める割合。 |

## 91-bv-rt.conf

| キー | 値 | 役割と理由 |
|---|---|---|
| `kernel.sched_rt_runtime_us` | `-1` | RT スケジューリングの時間枠による抑制を無効にする。CPU 隔離と組み合わせる。 |

## IRQ と RT LED

`70-bv-ethernet-irq.rules` は `bv-ethernet-irq@.service` の起動元です。`bv-ethernet-irq` はデバイスツリーの `20110000.ethernet` と SiFive PLIC の情報から MAC の IRQ を判定します。共有中でない IRQ を CPU 2 に設定して読み戻す一方、共有 IRQ は変更しません。割当てが不完全ならエラーです。

`20-bv-irqbalance.conf` は irqbalance 自体を CPU 0–1 に置き、IRQ の再配置先から CPU 2–3 を除外します。`bv-ethernet-irq` はポリシースクリプトとして呼ばれた場合、MAC IRQ を再分配の対象から外すよう指示します。

`beaglev-rt-led.c` は GPIO を操作する作業スレッドを CPU 3 に置き、`SCHED_FIFO` の優先度 80 とメモリ固定を使います。GPIO にアクセスできる範囲は `70-bv-rt-led-gpio.rules` と unit のデバイス設定で制限します。

| 引数 | 指定値と作用 |
|---|---|
| `--period-ms` | 既定は 100 ms。作業スレッドの周期。 |
| `--threshold-ns` | 既定は 100000 ns。期限からの遅れを判定するしきい値。 |
| `--iterations` | 既定は `0` で回数を制限しない。 |
| `--csv-dir` | 既定は `/run/beaglev-rt-led`。計測結果の出力先。 |
| `--chip` | unit は `/dev/bv_rt_led_gpio` を指定する。 |
| `--help` | 引数の一覧を表示する。 |

`bv-boot-metrics` の起動計測と RT の遅延測定は別です。[段階検証](next-stage-qualification.md)に実機で測定する負荷条件を掲載しています。
