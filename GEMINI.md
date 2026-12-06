# プロジェクト運用ルール（synbai-comfyui）

このファイルは `synbai-comfyui` プロジェクト固有のルールを定義します（`~/.gemini/GEMINI.md` を補完します）。

## Git / GitHub 運用ルール
- **リポジトリ**: `https://github.com/rayout19920527-cmyk/synbai-comfyui`（Private / ブランチ `master`）
- **節目ごとの自動 commit & push**:
  - 機能追加・不具合修正・ノート再生成・Android アプリ改修など、**作業の節目（テスト・ビルド検証完了時）ごとに必ず `git commit` と `git push` を行う**こと。
- **Android アプリソース同期**:
  - Android アプリ（`C:\synbai_h3_app\`）を改修した場合は、ビルド成果物・SDK・署名鍵（`*.jks`, `signing.properties`, `local.properties`, `dist/*.apk`, `build/` 等）を除いたソースコード一式を本リポジトリ内の `android_app/` へ同期してからコミット＆プッシュすること。
- **秘密情報・大容量アセット除外（厳守）**:
  - API キー・認証トークン・署名鍵（`secrets.env`, `.runpod_key`, `token.txt`, `openrouter_key.txt`, `signing.properties`, `*.jks` 等）や大容量モデル・データセット（`*.safetensors`, `_*_dataset/`, `*.apk`, `*.tar.zst` 等）は絶対にコミットしない。
  - コミット前に `git status` と差分を確認し、秘匿情報の混入がないことを検証する。
