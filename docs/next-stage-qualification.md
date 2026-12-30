# QEMU と実機の段階検証

基準は `9952205`。先行の21観点計画を、ホストで判定できるもの、QEMUで判定できるもの、BeagleV-Fireでしか判定できないものに分ける。dev／release／SGLに共通の製品設定を使い、公式SDKと既存のブート・更新形式は変更しない。

## A. カーネルと診断

- 定常時にイベントを無効にしたまま、管理者が必要な区間だけtracefsのsyscallイベントを選べるようにする。既存のsched／IRQイベントとDynamic Debugも使う。BPF syscall、Kprobes、関数トレーサは既存の無効状態を維持する。無効時にイベントの記録は行わないが、コードサイズや配置による影響も含め「オーバーヘッドゼロ」とはみなさない。
- 固定ソースでフラグメントを解決し、最終設定でイベントとPREEMPT_RTの両立を確認する。ユーザーコピー、FORTIFY、アロケータ保護は既存値を確認する。割当時のメモリ初期化は、既定値を変更せず実機の比較試験で割当負荷とRT遅延を測る。ECC／EDAC、故障注入、warm reset、pstore生存は実機で確認する。
- 起動後に `/sys/kernel/tracing/available_events` の `syscalls:sys_enter_openat` と `sched:sched_switch` を確認する。管理者が試験専用のtracefsインスタンスでsyscallイベントを短時間だけ有効にし、記録の有無を検査する。試験後はイベントを無効化してインスタンスを削除する。
- BPF syscallが無効で、今回の固定ソース・ボード用defconfigの解決ではperfイベントも無効のため、対応するsysctlは追加しない。ダンプ保護の既存値を維持し、QEMUと実機で適用ログを採る。

### カーネルと U-Boot のコンパイラ設定

次の設定は RT 製品の dev、release、SGL に適用する。標準 SDK のレイヤー構成は変えない。

| GCC オプション | Linux カーネル | U-Boot |
|---|---|---|
| `-mtune=sifive-5-series` | 既存の `KCFLAGS` を維持。 | `KCFLAGS` に追加。 |
| `-ftrivial-auto-var-init=zero` | `CONFIG_INIT_STACK_ALL_ZERO=y` で明示。対応する GCC では上流既定も有効。 | `KCFLAGS` に追加。 |
| `-fzero-call-used-regs=used-gpr` | `CONFIG_ZERO_CALL_USED_REGS=y` で有効にする。 | `KCFLAGS` に追加。 |
| `-fstrict-flex-arrays=3` | Kbuild がコンパイラの対応を検査して追加するため、重ねて指定しない。 | `KCFLAGS` に追加。 |
| `-fharden-compares`、`-fharden-conditional-branches` | vDSO のビルドは通るが、カーネル全体と RT 遅延を検証するまでは指定しない。 | `KCFLAGS` に追加。 |
| `-fharden-control-flow-redundancy`（CFR） | RISC-V vDSO に `__hardcfr_check` への参照が生じ、動的再配置の検査でビルドが失敗するため指定しない。 | 専用の libgcc 代替を使うため、GCC の検査関数への依存を増やさない。 |
| `-fstrub=relaxed` | 対象を選ばない一律のスタック消去ではないため指定しない。 | 同左。 |
| `-fstack-clash-protection` | Kbuild がスタック位置のランダム化で不要なプローブを生成しないよう明示的に無効にする。その方針を維持。 | 初期スタックと再配置時のプローブを検証するまでは指定しない。 |

実機では HSS から U-Boot に制御が移ること、A/B 環境の読書きと切戻し、同じ負荷でのカーネルの起動時間と RT 遅延を確認する。クロスビルドの成功を実機の合格とはみなさない。

## B. サービスの回復と資源

- CPU／I/O／メモリ／タスクのデフォルト会計を明示する。既存のCPU配置、watchdog、保守優先度は維持する。
- SSH、Unbound、chrony、RAUCには再起動間隔とバースト上限を明示する。RAUCの既存メモリ・タスク枠は維持し、意図的な停止と再起動上限到達も試験する。D-Bus起動と更新途中での停止は別々に確認する。
- Unboundとchronyはサービス内でOOM停止を完結させる。SSHの既存セッションやRAUCの更新子プロセスには同じOOM設定を強制しない。
- 30秒／15秒のマネージャー全体への制限は入れない。デバイス待ち、リカバリー、低速eMMCでの保守や更新に影響するため、起動・停止時間の分布を取ってからユニット単位で決める。DNS／時刻同期の新規ハード上限も、競合試験を通すまで入れない。

## C. 監査・オフライン・電源断

- 監査ルール追加は保留する。上流の `augenrules --load` が生成結果の変更時に読み取り専用ルート上の `/etc/audit/audit.rules` へ書き込むため、ルールを置くだけでは適用を保証できない。次回はビルド時のルール生成と、監査キュー飽和時のRT遅延を先に検証する。対象候補は管理ログイン由来のroot昇格実行とSSH・RAUC設定の変更。`/data/ssh` は初回鍵生成より前の存在を仮定せず、正常・欠損・別マウントそれぞれでロードと記録を確認する。
- AppArmor拒否はカーネルの既存監査経路で検証する。DNSSEC、DoT、NTSの検証はオフラインでも緩めない。ネットワークを切って冷起動し、再接続後にIPv4とIPv6それぞれで名前解決と時刻同期が復帰するか確認する。RTC時刻が大きくずれたときは、失敗の観測と管理復旧の手順を先に確認する。
- journalとcoredumpの既存上限を維持する。QEMUの強制終了でゲストのファイルシステム／アプリの耐性を調べるが、物理電源断時のeMMCキャッシュ、ramoops、書き込み寿命の代用にはしない。

## D. 合格ゲートと証跡

1. **ホスト**: Python／シェル試験、静的監査、systemd構文、ロック照合、dev／releaseのBitBake解析を実行する。カーネルイメージのビルド・起動とは区別する。
2. **QEMU**: `qemu-system-riscv64 -machine help` で利用可能なモデルを記録する。BeagleV-Fireに対応するモデルがなければ、`virt` 用の別カーネル／DTBを使う試験を共通ユーザー空間の代替試験と明記する。製品のDTBやeMMCイメージがそのまま起動するとは仮定しない。4 vCPU・2 GiBで、サービスの初回起動、意図的な異常終了、再試行上限と手動復帰、オフライン／再接続、負荷下のcgroupを確認する。終了試験は使い捨てのディスクコピーで行う。各試験はイメージのビルドID・QEMUモデル・コンソールログ・サービス状態を保存する。既存の `scripts/check-qemu-boot-log.py` は証跡の検査用で、プローブの代わりにはならない。
3. **実機**: シリアルと復旧媒体を先に確保し、開発用スロットで開始する。RT LED GPIO、Ethernet／IRQ、USB、PCIe、eMMC／SDとA/B、watchdog、pstoreを確認する。通常起動・オフライン起動・RAUC更新中・scrub併走の各条件で、起動時間、RT遅延分布と最大値、OOM／監査ロス、ログ回収の成否を同条件の基準と比較する。更新前後にスロットを確認し、試験用電源断後は旧スロットへの復帰とログの読み出しを確認する。起動・更新・管理接続が壊れる、既存機器が使えない、または新たなRT遅延が再現する変更は採用を止める。
