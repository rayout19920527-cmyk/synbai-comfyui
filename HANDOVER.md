# SYNBAI Unified Colab & Android アプリ 引き継ぎドキュメント（HANDOVER）

最終更新: **2026-12-06**  
対象リポジトリ: `https://github.com/rayout19920527-cmyk/synbai-comfyui`（Private / ブランチ `master`）

---

## 1. このセッションでやったこと

### 1.1 Google Colab 3 エンジン統合サーバー & ノートブックの構築
ローカル PC 用 `h3_server/` には一切手を入れず、Google Colab 単体（L4 24GB / A100 等）で **MiniMax-H3-Image（16MP・6step・Edit）／Krea2（高速・NSFW リバランス）／MiniMax-H3 動画（I2V・T2V・音声付き MP4）** の 3 エンジンを 1 セッションで使える統合環境を構築した。

- **スタンドアロン H3-Image API サーバー**: `h3_image_app_server.py`
  - Bearer 認証（`hmac.compare_digest`）、ワンタイム `/dl/{fp}/pair.json`、16MP 解像度スナップ、`SamplerLCM(0.9/0.9)` + `SamplerCustomAdvanced` + `VAEDecodeTiled` 自動配線（L4 OOM 回避）、H3 動画 LoRA 転用、`<Picture 1>` 参照 Edit、`1280px` サムネ配信、検品 `finalize` 契約準拠。
  - OpenRouter 会話 LLM クライアント（`:free` 保護 + 有料モデル切替 + `GET/PUT /v1/krea2/llm` + `app_data/openrouter_key.txt` 永続化）。
  - Google Drive 暗号化ポインタ読み書き（`encrypt_endpoint_payload` / `decrypt_endpoint_payload` / `write_endpoint_pointer`、AES-256-GCM + AAD、インプレース上書きで File ID 維持）。
- **3 エンジン統合 API サーバー**: `synbai_unified_colab_server.py`
  - `h3_image_app_server.py` を基底に、H3-Image / Krea2 / H3 動画（I2V・T2V）を単一 `GPU_LOCK` で直列化＋レーン切替時の ComfyUI `POST /free` 自動実行。
  - 画像エンジン切替 API（`GET/PUT /v1/krea2/engine`）とエンジン別設定永続化（チェックポイント・LoRA・チューニング・システムプロンプト自動連動）。
  - H3 動画（`MiniMaxH3ImageToVideo`, `17k+5` フレームグリッド, `MiniMaxH3SigmaShift(shift_video=12, shift_audio=5)`, drbaph 8-step Turbo LoRA, 日本語台詞＋英語化 `/v1/preview`, `ffmpeg` ポスター抽出, ExoPlayer 向け HTTP Range `206 Partial Content` / 不正 `416`）。
- **ノートブック自動生成（真実のソース）**:
  - `_gen_unified_colab.py` → `synbai_unified_colab_setup.ipynb`（8 セル・初回）＆ `synbai_unified_colab.ipynb`（4 セル・毎セッション日常起動）
  - `_gen_minimax_h3_image_setup.py` → `synbai_minimax_h3_image_setup.ipynb` ＆ `synbai_minimax_h3_image.ipynb`
  - 日常起動ノート（`synbai_unified_colab.ipynb`）Cell 2 で `bundle` 展開直後に最新 `app_server/*.py` を自動上書き同期する仕組みを導入（サーバー修正のたびに Setup / bundle を作り直す必要を撤廃）。
  - 既存キャッシュ `MyDrive/synbai/minimax_h3_image/models_cache/`（Heretic TE 26.4GB・H3-Image w4a8・VAE）を Drive 二重コピーせず自動再利用。
  - 3 層総合監査を実施し、Critical / High の不具合（`cloudflared` URL 誤マッチ、ゾンビプロセス、`JobStore` ロック競合、16MP VAE OOM、16MP サムネ化、`CIVITAI_TOKEN` `curl -K -` 秘匿化、ローカル SSD 15GB 空き保護 symlink 等）を一括修正。

### 1.2 Android アプリ `SYNBAI H3 Colab` の完全再構築 & 段階的アップデート（v2.0.0 → v2.5.1）
旧 PC 破棄により失われていた Android ビルド環境を `C:\synbai_h3_app\` にポータブル構築（OpenJDK 17 / Android SDK 35 / Build-Tools 35.0.0 / Gradle 8.11.1・システム環境変数無変更）し、リリース署名 APK を継続ビルド・更新した。

- **v2.0.0-colab (`versionCode=10`)**: `jp.synbai.h3.colab` として再構築・Colab プロファイル枠追加・H3-Image 16MP 対応。
- **v2.1.0-colab (`versionCode=11`)**: 1280px サムネ検品による OOM 対策、Android 15 Edge-to-Edge `.imePadding()`、画像ジョブ履歴＆ギャラリー保存対応。
- **v2.2.0-colab (`versionCode=12`)**: 不要な「作品 / Studio / シナリオ」機能を完全削除し、4 タブ（`画像` / `動画` / `履歴` / `設定`）のモダンダークスタジオ UI へ刷新。
- **v2.3.0-colab (`versionCode=13`)**: 統合サーバー向け `H3 IMAGE` ⇄ `KREA2` ワンタップ切替 UI を追加。
- **v2.4.0-colab (`versionCode=14`)**: アプリ内から **Grok 4.7 / Hermes 4 / Grok 4.3 / Skyfall 36B / 無料枠** をワンタップ切替できる UI（`画像` タブ横スクロールチップ＆`画像の設定` カード）を追加。
- **v2.5.0-colab (`versionCode=15`)**: **Google Drive 暗号化ポインタ（`endpoint.enc`）による Colab URL 自動同期**を実装（`EndpointSync.kt`）。毎回のペアリング URL 貼り直しを不要化（Python↔Kotlin AES-256-GCM 実ベクタ相互運用テスト済み）。
- **v2.5.1-colab (`versionCode=16`)**: Colab Secrets トグル OFF による「LLM キー未設定」問題を恒久修正。サーバー側での `app_data/openrouter_key.txt` 自動キャッシュ＋アプリ側からのキー状態表示（`キー設定済み / キー未設定`）＆直接登録フォームを追加。

### 1.3 Google Drive（`synbai311`）連携 & GitHub 統合
- `rclone` リモート `gdrive311:` を `synbai311`（5 TB）へ接続し、Colab ノート・最新 APK・`endpoint.enc` を配置・検証。
- `C:\synbai_h3_app\` のソースコード一式（署名鍵・SDK・APK・ビルド成果物除外）を本リポジトリの `android_app/` へ同期。
- 既存 GitHub Private リポジトリ `rayout19920527-cmyk/synbai-comfyui` の 2026-07-14 履歴（`8b052be`）を保持したまま最新状態をコミット＆プッシュ（`3d87d90`）。
- 今後の作業運用ルールを `GEMINI.md` に記録。

---

## 2. 決めたこと（設計・運用方針）

1. **Google Drive アカウント分離（厳守）**
   - **使う Drive**: `rclone` リモート **`gdrive311:`**（`synbai311` / 5 TB / Colab アカウント）→ `MyDrive/synbai/unified_colab/`
   - **絶対に触らない Drive**: `G:\マイドライブ`（別業務アカウント）
2. **ノートブックは必ずジェネレータ経由で生成**
   - `.ipynb` を手編集せず、必ず `_gen_unified_colab.py` / `_gen_minimax_h3_image_setup.py` を編集して再生成する。
3. **既存ローカル資産の非破壊**
   - `h3_server/` および `_compat_block.py` は原則無変更で維持する。
4. **LLM モデル構成（OpenRouter ライブカタログ 2026-12-03 確認済み）**
   - 既定は `LLM_FREE_ONLY = False`・`OPENROUTER_MODEL = "x-ai/grok-4.7"`（`OPENROUTER_API_KEY` 1 本で Grok / Hermes ともに利用可、`XAI_API_KEY` 不要）。
   - アプリ切替プリセット（5 種）:
     1. `x-ai/grok-4.7`（Grok 4.7・既定）
     2. `nousresearch/hermes-4-405b`（Hermes 4・現在 OpenRouter 上で稼働中の唯一の NousResearch モデル）
     3. `x-ai/grok-4.3`（Grok 4.3・コスパ版）
     4. `thedrummer/skyfall-36b-v2`（Skyfall 36B・NSFW/創作向け格安）
     5. `free`（OpenRouter `:free` ローテーション・残高消費 $0）
   - OpenRouter API キーは Colab Secrets（`OPENROUTER_API_KEY` / `OPENROUTER_KEY` / `OPENROUTER_TOKEN`）またはアプリ「画像の設定」から取得し、非公開 `app_data/openrouter_key.txt`（`0600`）へ永続保存。
5. **URL 自動同期方式（ゼロ貼り付け・帯域無制限）**
   - トンネルは無料・帯域無制限の `cloudflared`（フォールバック `localhost.run`）を継続。
   - `MyDrive/synbai/unified_colab/endpoint.enc`（File ID: `1ZEQVvlcuOuWcTbgidbiro9g6dwjUoDCy`）の 1 ファイルのみリンク共有し、中身は既存 `token.txt` 由来の鍵で **AES-256-GCM 暗号化**（トークン自体は含めない）。
   - Colab 側は File ID を壊さないよう必ず `"r+"` インプレース上書きする。
   - Android アプリ側は起動時・接続エラー時（15 秒クールダウン）および手動ボタンで自動復号・再接続する。
6. **Android アプリ方針**
   - パッケージ ID `jp.synbai.h3.colab`・表示名 `SYNBAI H3 Colab`・Studio/シナリオ機能は完全廃止・4 タブ構成（`画像` / `動画` / `履歴` / `設定`）。
   - 署名鍵（`C:\synbai_h3_app\tools\synbai_h3_colab.jks`, `signing.properties`）は同一鍵を使い続けて上書きアップデート互換を維持し、**絶対に Git へコミットしない**。
7. **Git / GitHub 運用ルール（`GEMINI.md` に明記）**
   - 作業の節目（テスト・ビルド検証完了時）ごとに `git commit` & `git push` を行う。
   - Android アプリ改修時は `C:\synbai_h3_app\` → `android_app/` へソース同期してからコミット＆プッシュ。
   - 秘密情報・大容量モデル・データセット・APK は `.gitignore` で厳格に除外。

---

## 3. 現在の状態

### 3.1 リポジトリ & ローカル環境
- **Git リポジトリ**: `C:\Users\user\OneDrive\Desktop\synbai-comfyui-20260828T131834Z-1-001\synbai-comfyui`
  - リモート `origin`: `https://github.com/rayout19920527-cmyk/synbai-comfyui.git`（Private / `master`）
  - 最新コミット（本ファイル追加前）: `3d87d90`（`gh auth status` で `rayout19920527-cmyk` ログイン済み）
  - ステージ済み全ファイル秘密情報スキャン: `SECRET_HITS=0`
- **Android ローカルビルド環境**: `C:\synbai_h3_app\`
  - 最新ビルド済み APK: `C:\synbai_h3_app\dist\synbai-h3-colab.apk`（`v2.5.1-colab`, `versionCode=16`, 4.6 MB, `v2 signature=true`, `SHA256=A1D0F84D0EA8B34BE67A7C17554242003187390565ACA0DC6D50D3A1E5B16184`）
  - ビルドコマンド: `powershell -ExecutionPolicy Bypass -File C:\synbai_h3_app\tools\build_local.ps1`
- **自動テスト状況（すべて最新コードで PASS 確認済み）**:
  - Python: `_tests/t_unified_colab_server.py` / `_tests/t_minimax_h3_image.py` / `_tests/t_h3_image_app_server.py` / `_tests/t_krea2_wf_golden.py`（19/19）— **ALL PASS**
  - Android JVM: `:api:test`（`ModelsTest`: API 契約・`rangeIsInt()`・Python 実出力 AES-256-GCM 復号相互運用・Drive URL 正規化）— **PASS**
  - Android Release Build: `:app:assembleRelease` + `minifyReleaseWithR8` + `lintVitalRelease` + `aapt2` + `apksigner verify` — **PASS**

### 3.2 Google Drive（`gdrive311:synbai/unified_colab/`）の実配置状態
- **ノート & アプリ & 同期ファイル**:
  - `synbai-h3-colab.apk`（`v2.5.1-colab`, 2026-12-05 07:54）
  - `synbai_unified_colab.ipynb`（最新, 2026-12-05 07:47）
  - `synbai_unified_colab_setup.ipynb`（最新, 2026-12-05 07:47）
  - `unified_colab_bundle.tar.zst`（15.2 MB）
  - `endpoint.enc`（287 B, 2026-12-05 19:21 に Colab 実機から暗号化更新済み）
- **`app_data/`（非公開）**:
  - `token.txt`（永続認証トークン）
  - `openrouter_key.txt`（2026-12-05 19:21 に Colab 実機で自動保存済み）
  - `state.json`（エンジン・モデル・LLM `x-ai/grok-4.7` 等の状態永続化）
- **`models_cache/`（自動 DL 済み・計 21 ファイル）**:
  - チェックポイント（3 本）:
    - H3-Image: `minimax_h3_image_pruned_w4a8.safetensors`（12.5 GB・`synbai/minimax_h3_image/models_cache/` から再利用）
    - Krea2: `krea2_turbo_fp8_scaled.safetensors`（13.1 GB）
    - H3 動画: `MiniMax_H3_FL2VA_pruned_mixed_int4_int8_convrot.safetensors`（15.9 GB）
  - TE / VAE: Heretic 32B TE（26.4 GB 再利用）, Qwen3VL 4B（5.2 GB）, H3-Image VAE, H3 Video/Audio VAE, Qwen Image VAE
  - LoRA（11 本）:
    - H3 動画 / H3-Image 転用（9 本）: Civitai NSFW 7 本全成功（`HMNSFW_AIO_V2`, `vagassist_e40`, `HMPenis_v2_e35`, `HMBreasts_085e0750_e40`, `H3_Motion_Booster`, `NaughtyTimes_pruned_r128_v2`, `H3_Mis_Insrt_v07`）＋ HF 2 本（`PinkFluffyBunny`, `H3 Video Turbo 8step`）
    - Krea2 用（2 本）: `Krea2-realism-V1`, `k2-herpov-v2`
- **実機稼働確認（2026-12-05 19:35）**:
  - Colab NVIDIA L4 上で `colab-unified` 稼働（`H3=up`, `Krea2=up`, `heretic` TE, `models_missing: []`）、`openrouter_key.txt` 自動保存および `endpoint.enc` 自動更新を確認済み。

---

## 4. 残っている作業（未検証・任意改善）

1. **実 Android 端末での最新機能 E2E 実地確認**
   - `v2.5.1-colab` 上書きインストール後の以下 4 点の実機確認がまだ未実施（単体テスト・モック E2E・Colab 側書き込みまでは確認済み）:
     1. Colab 再起動後にアプリを開くだけで `endpoint.enc` から新 URL へ自動接続されるか
     2. `画像` タブ／`画像の設定` で `キー設定済み` 表示になり、Grok 4.7 / Hermes 4 を切り替えて日本語→英語プロンプト展開＆16MP 画像生成が通るか
     3. Krea2 エンジン切替・H3 動画（I2V / T2V）の生成・ExoPlayer Range 再生・ギャラリー保存が通るか
     4. LoRA チェーン適用時の生成品質確認
2. **Civitai から取得失敗／スキップされた 3 本のモデル対応（ユーザー要望次第）**
   - `RedCraft Hybrid H3 A2A beta2`（version `3262321`・21GB・Civitai 上で `💰H3 RED-MAAS(ToB)` 扱いで API DL 失敗）
   - `RedCraft KREA2 RedMix`（Civitai タイトルがスペース入り `KREA 2 ... Red Mix` で自動検索不一致。なお検索ヒット `2735524` は GGUF 版のみのため safetensors 版 ID 確認 or GGUF ローダー対応が必要）
   - `krea2 nud3`（Civitai 検索に存在せずスキップ。代替候補として `Krea 2 NSFW V5` (`3431552`) / `[KREA 2] Mystic XXX` (`3482796`) 等がある）
3. **UX 改善アイデア（任意）**
   - 下部 `設定` タブ（`SettingsScreen.kt`）にも「会話 LLM モデル」へのショートカット／表示を追加すると見つけやすい（現在は `画像` タブ上部チップと `画像` タブ右上 ≡「画像の設定」に配置）。
   - リリース署名鍵（`C:\synbai_h3_app\tools\synbai_h3_colab.jks` & `signing.properties`）の安全なオフラインバックアップ（紛失すると同一アプリ ID での上書き更新ができなくなる）。

---

## 5. 次にやるべきこと（優先順）

1. **実機スモークテスト（最優先）**
   - スマホに `MyDrive/synbai/unified_colab/synbai-h3-colab.apk`（`v2.5.1-colab`）が入っていることを確認し、Colab 起動後に自動接続 → Grok 4.7 / Hermes 4 切替 → H3-Image・Krea2・H3 動画の生成を 1 回ずつ通す。
   - 不具合や使いにくさが出たら修正 → テスト → APK ビルド → `gdrive311:` アップロード → `android_app/` 同期 → `git commit & push`。
2. **追加チェックポイント / LoRA の整備（必要時）**
   - ユーザーから要望があれば、Krea2 用の追加 NSFW LoRA（`Krea 2 NSFW V5` / `Mystic XXX` 等）や RedMix safetensors 版の正確な version ID を `_gen_unified_colab.py` へ組み込む（または手動で `MyDrive/synbai/unified_colab/checkpoints/`・`loras/` へ配置すればホット同期される）。
3. **作業時の必須コマンド・注意点（次セッション担当者向け）**
   - **Windows サンドボックス制約**:
     - `rclone.exe`（DLL Relocation）、`C:\synbai_h3_app\` への書き込み・Gradle ビルド、FastAPI `TestClient`（`socketpair()`）、OneDrive 配下の `.git` 操作、外部ネットワーク（`gh` / `git push`）は `BypassSandbox: true` が必要。
   - **Python パス**: `C:\Users\user\AppData\Local\Python\bin\python.exe`
   - **テスト一括実行**:
     ```powershell
     C:\Users\user\AppData\Local\Python\bin\python.exe -W error::SyntaxWarning _gen_unified_colab.py
     C:\Users\user\AppData\Local\Python\bin\python.exe -W error::SyntaxWarning _gen_minimax_h3_image_setup.py
     C:\Users\user\AppData\Local\Python\bin\python.exe -W error::SyntaxWarning _tests\t_unified_colab_server.py
     C:\Users\user\AppData\Local\Python\bin\python.exe -W error::SyntaxWarning _tests\t_minimax_h3_image.py
     C:\Users\user\AppData\Local\Python\bin\python.exe -W error::SyntaxWarning _tests\t_h3_image_app_server.py
     C:\Users\user\AppData\Local\Python\bin\python.exe -W error::SyntaxWarning _tests\t_krea2_wf_golden.py
     ```
   - **Android ビルド & 署名検証**:
     ```powershell
     powershell -ExecutionPolicy Bypass -File C:\synbai_h3_app\tools\build_local.ps1
     ```
   - **Drive 配置**:
     ```powershell
     rclone copy synbai_unified_colab.ipynb gdrive311:synbai/unified_colab/
     rclone copy synbai_unified_colab_setup.ipynb gdrive311:synbai/unified_colab/
     rclone copy C:\synbai_h3_app\dist\synbai-h3-colab.apk gdrive311:synbai/unified_colab/
     ```
   - **絶対禁止事項**:
     - ユーザーの `/dl/.../pair.json` URL を絶対に GET しない（1 回限りで消費される。疎通確認は `/v1/health` のみ）。
     - `G:\マイドライブ` を触らない（必ず `gdrive311:`）。
     - 署名鍵・トークン・API キーをコミットやログに出さない。
