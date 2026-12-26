# セキュリティポリシー

## 脆弱性の報告

本リポジトリの脆弱性は公開の Issue、Pull Request、Discussion には書かず、GitHub の [private vulnerability reporting](https://github.com/uist1idrju3i/study-BeagleV-Fire/security/advisories/new) から報告してください。修正または公開の方針が決まるまで、報告内容は非公開で扱います。

報告には対象の commit または tag、再現手順と確認環境（実機かホスト環境か）、想定される影響を含めてください。返信と修正の期限は約束しません。

## 対象

| 対象 | 扱い |
|---|---|
| `main` ブランチ | 対象です |
| 上流のコード（`meta-mchp`、Linux、U-Boot、HSS、Gateware） | 各上流の窓口へ報告してください。本リポジトリの設定や組み込み方が原因の場合はこちらで受け付けます |

## 現在の監視

本リポジトリは開発初期段階であり、署名済みリリースイメージはまだありません。Pull Request と `main` への push ごとに `.github/workflows/lint.yml` でワークフロー構文と文書の静的検査を実行し、`.github/dependabot.yml` で GitHub Actions の更新を週次監視しています。ビルド基盤（`kas` / Yocto イメージ）の整備後に SBOM と脆弱性監視の運用を追加する計画です。
