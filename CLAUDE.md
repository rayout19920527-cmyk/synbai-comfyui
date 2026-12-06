# SYNBAI ComfyUI Notebook — CLAUDE.md

> Claude Code でノートブック群を開発・保守するための仕様書。
> このファイルをプロジェクトルートに置いて `claude` コマンドで編集作業を行う。

---

## プロジェクト概要

Google Colab 上で ComfyUI を起動し、ブラウザから使えるようにするノートブック群。SYNBAI の画像生成ワークフローで使用する。メインモデルは **Z-Image Turbo** (Alibaba Tongyi Lab, 6B parameters, 8-step inference)。SDXL / Flux など他モデルも後から追加可能な拡張設計。

### ノートブック構成

| ファイル | 用途 | 実行頻度 | GPU |
|---|---|---|---|
| `synbai_comfyui_setup.ipynb` | 初回セットアップ・構成変更時（Z-Image Turbo） | たまに（初回 or 変更時のみ） | T4/L4 |
| `synbai_comfyui.ipynb` | 日常的な ComfyUI 起動（Z-Image Turbo 画像生成） | Colab を開くたびに毎回 | T4/L4 |
| `synbai_video_studio_setup.ipynb` | Video Studio 初回セットアップ・構成変更時 | たまに（初回 or 変更時のみ） | **L4 専用** |
| `synbai_video_studio.ipynb` | Wan 2.2 I2V 動画生成（Single / Chain / FLF の 3 モード） | 動画生成時 | **L4 専用** |
| `synbai_hidream_setup.ipynb` | HiDream Studio 初回セットアップ・構成変更時 | たまに（初回 or 変更時のみ） | **L4 専用** |
| `synbai_hidream.ipynb` | HiDream-I1 Dev FP8 画像生成（LoRA 対応） | 画像生成時 | **L4 専用** |
| `synbai_ltx_hakase_setup.ipynb` | **Hakase setup ノート**（参考WF `LTX23_OmniNFT_ID-LoRA_SI2V_3Pass_Qwen36VL_Hakase` をノード18パック明示clone+モデル事前DL+品質WFパッチ。モデルを Drive cache に永続+ノードを bundle 化して bridge に渡す。UI で動作確認も可） | モデル/ノードの導入・更新時 | **A100 推奨** |
| `synbai_krea2_lora_train_setup.ipynb` | **Krea2 顔 LoRA 学習**（musubi-tuner で 25 枚前後の顔写真から rank=32 LoRA を学習。Krea2 RAW ベース、Qwen-Image アーキ専用 `krea2_train_network.py`、**Optimizer=Automagic V3 + timestep=sigmoid + 3000 steps（HARUKI 2026-07-05 確定レシピ、最適 ckpt は 2000〜2750 から選別）**、Claude Haiku 自動キャプション、state resume、統合 Bridge へ自動配置） | Krea2 用の顔 LoRA を学習したいとき | **A100 推奨** |
| `synbai_ltx_v2v_setup.ipynb` | **LTX2.3 V2V 検証ノート（Route B）**（Wan で作った無音動画に LTX2.3 V2V で音声付加/長尺化。RuneXX 実 WF 7 本をネイティブ実行: Foley 音付け / Extend_Multi 4セグ長尺 / CustomAudio 参照音声+ID-LoRA / JustTalk リップシンク / JustDub 吹き替え。モデル/WF は 2026-07-02 に HF 実 API で全確定） | 長尺 15s+ や V2V 音声付加を検証したいとき | **A100 推奨** |
| `synbai_upscale.ipynb` | **アップスケール専用ノート**（ESRGAN モデルで生成済み画像を高解像度化。`input/` に画像を置く→セルを回す→`output/` に出るバッチ方式。**ComfyUI サーバーを立てず `spandrel` でモデル直ロード + タイル処理**。Discord bot も UI トンネルも無し。顔LoRA学習ノートと同じ操作感） | 生成画像を出品前に高解像度化したいとき | L4/RTX4000 帯（8GB+）でOK |
| `synbai_video_unified_setup.ipynb` | **統合動画 setup（RunPod 版）**（Wan 2.2 I2V + Hakase LTX + LTX V2V の 3 系統を 1 つの ComfyUI に統合。ノード union 22 パック + モデル ~130GB を network volume に配置、bundle 廃止、起動スモークで必須ノード assert） | 統合動画ノートの初回/構成変更時 | **A100 + volume 250GB** |

**実行順 (Z-Image Turbo)**: 初回は setup → 以降は使用ノートのみ。
**実行順 (Video Studio)**: 初回は `synbai_video_studio_setup.ipynb` → 以降は `synbai_video_studio.ipynb` のみ。
**実行順 (HiDream)**: 初回は `synbai_hidream_setup.ipynb` → 以降は `synbai_hidream.ipynb` のみ。
**実行順 (Krea2 LoRA 学習)**: 統合 Bridge の setup が完了済みであること（ベースモデル `krea2_turbo_fp8_scaled.safetensors` を参照）→ `synbai_krea2_lora_train_setup.ipynb` のセル1〜7 を順次実行。学習済み LoRA は自動で `synbai/unified_bridge/loras/krea2/` に配置され `/lora` コマンドで使用可能。
**実行順 (アップスケール)**: `synbai_upscale.ipynb` を開く → `synbai/upscale/input/` に画像を置く → cell1〜4 を順に実行 → `synbai/upscale/output/` に結果が出る。setup ノート不要（単体完結）。
**実行順 (統合動画 RunPod)**: 初回は `synbai_video_unified_setup.ipynb`（cell1〜6、モデル DL 数十分〜）→ 以降は `synbai_discord_bridge_video_unified.ipynb` のみ（presence チェック + pip で数十秒起動）。専用 Pod（Pod-3、A100 + network volume 250GB）で実行し、画像 bridge の Pod-1/2 とは分離する。
**排他注意**: Z-Image Turbo / Video Studio / HiDream / Hakase setup / LTX V2V / 統合動画 setup / MiniMax H3 setup はすべて ComfyUI が 8188 を占有するため**同時に 1 本のみ**。Krea2 LoRA 学習ノートとアップスケールノートは ComfyUI を起動しないため同時実行可（GPU は共有）。
**ローカル GPU との排他**: ローカルの `h3_server`（Krea2 8188 / H3 8288）が動いている間は、これらのノートを同じ PC で動かさない。
**Discord Bridge は 2026-09-18 に全廃**（bridge ノート 8 本・generator 11 本・`local/`・`local_h3/` を削除）。画像生成は `h3_server` + Android アプリへ移植済み。残っているのは **setup 系ノートだけ**で、UI から手動で使う用途になった。

### 設計原則

1. **役割分離**: 重いセットアップ（clone / pip / DL）はセットアップノートに隔離。使用ノートは 3〜5 分で起動完了。
2. **冪等性**: 何度セルを実行しても安全。既存ファイルは自動スキップ。
3. **宣言的モデル管理**: `MODELS` 辞書を書き換えるだけでモデル追加可能。コード変更不要。
4. **Drive 永続化（モデル・画像）**: モデルと生成画像は `/MyDrive/SYNBAI_ComfyUI/` 配下に永続保存。ComfyUI のコードは `comfyui_bundle.tar.zst` として Drive に保存し、使用時に `/content/` へ展開（1 ファイルの sequential read で Drive I/O ボトルネックを回避）。
5. **Cloudflare Tunnel**: `cloudflared tunnel` で URL を発行。全行ログ出力で Colab idle 切断を回避。

---

## 技術スタック

| 要素 | 採用 |
|---|---|
| 実行環境 | Google Colab (Python 3 / T4 GPU 以上) |
| 画像生成 | ComfyUI ([comfyanonymous/ComfyUI](https://github.com/comfyanonymous/ComfyUI)) |
| メインモデル | Z-Image Turbo BF16 (Alibaba Tongyi Lab) |
| ノード管理 | ComfyUI-Manager (ltdrdata) |
| ファイル DL | aria2 (16 並列) |
| UI アクセス | Cloudflare Tunnel (`cloudflared`) |
| 永続化 | Google Drive マウント |

### ComfyUI バージョンピンニング

**重要**: Z-Image Turbo 用ノートは ComfyUI を `COMFYUI_COMMIT = "873de5f"` で固定する。

- 2026-01-31 の commit `f8acd9c40` で `comfy_aimdo` モジュール依存が混入し、Colab 環境で `ModuleNotFoundError` が発生するようになった。
- `873de5f` はそれ以前かつ Z-Image Turbo 対応後(2025年11月末以降)の安定コミット。
- 新コミットに上げる場合は、Colab T4 環境で `python main.py` が起動することを必ず確認する。

**Video Studio 用**: `synbai_video_studio.ipynb` は `COMFYUI_COMMIT = "HEAD"` で始める（Wan 2.2 native ノードが `873de5f` より新しい commit で追加されたため）。実機テスト後に安定 commit を確認して固定すること。Z-Image Turbo の `873de5f` には Wan 2.2 の native ノード（`WanImageToVideo`、`WanFirstLastFrameToVideo`）が含まれないため、Video Studio に `873de5f` を指定してはいけない。

**HiDream Studio 用**: `synbai_hidream.ipynb` は `COMFYUI_COMMIT = "HEAD"` で始める（`QuadrupleCLIPLoader` 等の HiDream native ノードは commit `9ad792f` 以降に含まれる）。Z-Image の `873de5f` は HiDream native ノードが存在しないため使用不可。

### HiDream Studio

HiDream Studio (`synbai_hidream.ipynb`) 固有の技術スタック:

| 要素 | 採用 |
|---|---|
| 実行環境 | Google Colab **L4 GPU 専用** (24GB VRAM 必須) |
| メインモデル | HiDream-I1 Dev FP8 (Comfy-Org repackaged, `hidream_i1_dev_fp8.safetensors`) |
| Text encoder × 4 | CLIP-L, CLIP-G, T5-XXL fp8, Llama-3.1 8B fp8 (合計 ~15GB) |
| VAE | `ae.safetensors`（Flux と共用） |
| サンプラー | `KSampler` — sampler=`lcm`, steps=28, cfg=1.0, shift=6.0 (`ModelSamplingSD3`) |
| LoRA | ComfyUI native `LoraLoader` — Python API で最大 3 枚を動的直列構築 |
| カスタムノード | **なし**（HiDream native + LoraLoader で完結） |
| モデル取得 | `hf_hub_download` → Drive `models_cache/` → `shutil.copy2` |
| UI アクセス | **localhost.run** (SSH リバーストンネル `*.lhr.life`) |
| 画像出力 | `SaveImage` (PNG) → Drive `synbai/hidream/outputs/` 直接書き込み |
| Drive 保存先 | `synbai/hidream/` (Z-Image の `SYNBAI_ComfyUI/` や Video Studio の `synbai/video_studio/` とは別ツリー) |
| LoRA 配置先 | `synbai/hidream/loras/` — ユーザーが手動で `.safetensors` を置く |
| bundle 名 | `hidream_bundle.tar.zst` |
| ComfyUI パス | `/content/synbai_hidream/ComfyUI` |

**HiDream の必須ファイル構成:**

```
ComfyUI/models/
├── diffusion_models/hidream_i1_dev_fp8.safetensors   (~17 GB)
├── text_encoders/clip_l_hidream.safetensors           (~246 MB)
├── text_encoders/clip_g_hidream.safetensors           (~1.4 GB)
├── text_encoders/t5xxl_fp8_e4m3fn_scaled.safetensors (~5 GB)
├── text_encoders/llama_3.1_8b_instruct_fp8_scaled.safetensors (~8 GB)
└── vae/ae.safetensors                                  (Flux VAE と同一)
```

**注意**: text encoder は必ず `text_encoders` サブディレクトリ（`clip` ではない）。`QuadrupleCLIPLoader` は `models/text_encoders/` を参照する。

**LoRA API 設計**: 静的な多スロットワークフローではなく、`_build_lora_workflow(loras)` で使用する枚数分だけ `LoraLoader` ノードを動的に直列連結する。ファイルが存在しない LoRA をスロットに入れると ComfyUI がエラーを返すため、この動的構築方式を採用。

**cfg=1.0 で negative が事実上無効**: Dev バリアントは cfg=1.0 固定でトレーニングされており、negative prompt の効果はほぼない。negative を効かせたい場合は cfg=2.0〜4.5、steps=40 に変更する（品質は低下する可能性あり）。

**プロンプトは自然言語推奨**: HiDream-I1 は text encoder を 4 つ使う設計で、特に **Llama-3.1 8B Instruct** が instruction-tuned LLM そのものを encoder として使うため、短いタグ列挙よりも **「何を／どこに／どう描くか」を文章で書く** ほうがプロンプト追従が大幅に良くなる。T5-XXL も長文の関係性把握を得意とする一方、CLIP-L/CLIP-G はタグにも対応するため、**自然文 + 末尾にスタイル/品質タグを少量** が現状のベストプラクティス（Comfy-Org 公式 README 準拠）。Z-Image のような指示応答プレフィックス（`You are an assistant...<Prompt Start>`）は **付けない**（Llama-3.1 Instruct 側で内部処理されるため、明示プレフィックスは逆効果になる）。

例（推奨）:
```
A young woman in a white summer dress stands by a sunlit window, looking gently toward the camera with a soft smile. Warm afternoon light filters through sheer curtains, casting subtle shadows on the wooden floor. Photorealistic, cinematic lighting, 8k.
```

例（非推奨、SDXL 系のタグ列挙）:
```
1girl, white dress, window, sunlight, smile, photorealistic, 8k
```

タグ列挙でも生成自体は動くが、Llama-3.1 が文脈を組み立てられず、構図・光の方向・表情の細かい指示が反映されにくくなる。

### Krea2 Turbo

Krea2 Turbo は**現在の画像生成エンジン**。ローカル GPU（RTX 5090 / ComfyUI 8188）で動き、`h3_server/krea2_core.py` が WF を組んで投入する。以下の表は生成コアの仕様で、**`krea2_core.py` の実装がこのとおり**。
（出自: 2026-06 に統合 Discord Bridge の第 2 エンジンとして HiDream を置換 → 2026-08 にローカル GPU へ移設 →
2026-09-18 に Discord を廃して `h3_server` + Android アプリへ移植。`/tune krea2_*` とあるのは今は `PUT /v1/krea2/tuning` で、キー名はそのまま。）

| 要素 | 採用 |
|---|---|
| 実行環境 | Google Colab **L4 GPU 専用** (24GB VRAM 必須) |
| メインモデル | Krea2 Turbo fp8 (12B DiT, 12-step, `krea2_turbo_fp8_scaled.safetensors` ~6GB) |
| NSFW チェックポイント | RedMix (`redcraftKREA2RedMix_krea2Edition.safetensors` ~12.5GB, 存在ベース自動選択) |
| Text encoder | Qwen3-VL 4B fp8 (`qwen3vl_4b_fp8_scaled.safetensors` ~3.5GB) |
| VAE | `qwen_image_vae.safetensors` (~300MB, Krea2 専用。Z-Image の ae.safetensors / Flux VAE とは別) |
| サンプラー | `KSampler` — sampler=`euler`(既定)/`er_sde`, steps=12（`/tune krea2_steps` で 4-20 調整可）, cfg=1.0 固定 |
| Negative prompt | `_KREA2_NEGATIVE` 定数: `blurry, lowres, ..., plastic skin, old, aged, mature, elderly, middle-aged, wrinkles, wrinkled skin, sagging skin, old face`（老け系は 2026-06-29 追加。**体型禁止語 `Fat, heavy, plus-size, overweight, curvy` は 2026-07-02 に撤去**＝ユーザー体型指定と矛盾していた。なお cfg=1.0 では negative は評価されず inert、`/tune krea2_cfg 1.1+` で live 化）。`generate_krea2_discord()` が `_build_krea2_wf(negative=_KREA2_NEGATIVE)` で毎回渡す |
| 若さアンカー | ※`_KREA2_YOUTH_ANCHOR`（`a youthful Japanese girl ... early 20s, smooth youthful skin, `）は**現在デッド定数（参照ゼロ、2026-07-03 監査で確定）**。実際の年齢アンカーは `_krea2_age_anchor(krea2_age)` が動的生成し `generate_krea2_discord()` がプロンプト先頭に前置する（`krea2_age` 18-45・既定 21、`/tune krea2_age` で調整、`/tune krea2_youth 0` で off）。`_CHAT_SYSTEM_KREA2`/few-shot も girl 表現で統一 |
| 2-pass リファイン | **既定 ON（常時有効、2026-06-29 ユーザー指示で OFF→ON）**。`int(t.get('krea2_2pass', 1))`＝デフォルト 1。`/tune krea2_2pass 0` で無効化可。Pass 1 生成 → VAEDecode → ImageScaleBy(lanczos, 既定 1.5x) → VAEEncode → Pass 2 KSampler(既定 4 steps, denoise=0.15) で高解像度リファイン。参考 WF `Krea2_VLM_2Pass_AutoWorkflow_20260626.json` の Subgraph 4 "Run" 由来。チューニング: `krea2_upscale`(1.0-2.0) / `krea2_pass2_denoise`(0.05-0.5) / `krea2_pass2_steps`(2-12) |
| NSFW 制御 | `ConditioningKrea2Rebalance` (nova452) — 12 タイムステップ重み (`1.0,1.0,1.0,1.0,1.0,1.0,1.0,2.5,5.0,1.1,4.0,1.0`) |
| Seed 多様性 | `SeedVarianceEnhancerKrea2Turbo` (自作カスタムノード) — CFG=1 環境で conditioning にノイズ注入、switchover=25% |
| LoRA チェーン | **既定 LoRA なし（2026-07-16 固定 LoRA 全廃）**。`/lora` でスタックに積んだ分だけ `LoraLoaderModelOnly` で追加順に直列連結（品質系/NSFW 系の default strength は全て 0.0） |
| カスタムノード | `ComfyUI-ConditioningKrea2Rebalance` (nova452) + `ComfyUI-SeedVarianceEnhancer` (自作) + `ComfyUI-Impact-Pack`/`Impact-Subpack` (FaceDetailer、Z-Image と共有) + `spacepxl/ComfyUI-VAE-Utils` (Wan VAE 精細化、既定 OFF トグル) |
| 後処理（2026-07-04） | FaceDetailer（顔再サンプリング、既定 ON、`krea2_fd_denoise` 0.5/range 0.4-0.8）→ Wan2.1 VAE 2x 精細化（髪/肌質感、既定 OFF `krea2_hair_vae`、`Wan2.1_VAE_upscale2x_imageonly_real_v1.safetensors` + VAEUtils_VAEDecodeTiled → ImageScaleBy 0.5）。両者とも models 実在ゲートで graceful skip |
| latent | `EmptyLatentImage`（`EmptySD3LatentImage` ではない。Z-Image とは異なる） |
| 解像度 | 既定 1024×1536（高品質縦画面、2:3）、最大 2048px |
| プロンプト形式 | **自然言語そのまま**（Z-Image の instruction prefix `You are an assistant... <Prompt Start>` は不要。Qwen3-VL が直接処理） |
| LoRA 互換性 | ZIT（Lumina2）LoRA は**非互換**。Krea2 専用 LoRA のみ使用可 |
| 会話エンジン | `_CHAT_SYSTEM_KREA2` にフルアダルト対応セクション（コンテンツポリシー/売れ筋ガイド/衣装リアリティ指針/性行為構図/体型バリエーション/アングル等）を搭載。Z-Image と同水準のアダルト最適化。`_KREA2_TOOL_XML` に 7 ツール（generate_krea2 + set_tuning/bulk_save/show_selection/select_matching/run_market_research/ask_clarification）。count 上限 200。**おまかせ多彩化（2026-06-29）**: 「Krea2 は 1 本の prompt で生成」という旧指針が「単一 prompt×count＝全部同じ衣装・背景」の使い回しを招いていた → 【count とバリエーションの判断指針（使い回し防止）】に転換。おまかせ/「いろいろ」/枚数曖昧 → `prompt_pool` に互いに異なる衣装・背景・ポーズを入れて多彩化（count_per_prompt=1）。テーマ固定で同じ服のまま N 枚＝単一 prompt+count。【自律提案の判断指針】（季節連動/売れ筋優先/多様化/コンセプト化/使い回し禁止）追加。売れ筋ガイドを「衣装+背景+小物」セット表記で 22 衣装に拡充。few-shot の variety/おまかせ例を単一 prompt→prompt_pool 多彩化に書換 + 地雷系 single-theme 例を追加。**日本サブカル系衣装（2026-06-29）**: 【日本サブカル系衣装】節を新設し 地雷系(jirai-kei)/量産型(ryousangata)/y2k/ロリータ/ギャル を素材+小物+髪型+メイク+背景の具体記述で例示。これらは実在のストリートファッション＝コスプレ禁止の対象外（リアリティ指針に明示）。地雷系=黒×ピンクのフリル+リボン+厚底+ツインテ+病みかわメイク。**指示追従度改修（2026-07-04）**: ユーザー明示指定（衣装・背景・ポーズ・小物含む）は多様化/売れ筋/リアリティ変換より優先＝置換禁止、修正指示は直前 prompt の最小差分編集、生成 prompt はスポイラーで毎回可視化（`krea2_show_prompt` 既定1）、tool result に prompt 先頭200字エコー、`krea2_variance_strength` 既定 20→10（詳細は「してはいけないこと」の同日エントリ参照） |

**Krea2 の LoRA チェーン設計:**

Z-Image bridge の LoRA 動的直列（node33→46→48→49）と同じ方式。`LoraLoaderModelOnly` を条件付きで直列連結し、末尾の model 出力を KSampler に接続する。

| 区分 | ファイル | サイズ | 用途 | 既定 strength | PROMPT_TUNING キー | 条件 |
|---|---|---|---|---|---|---|
**2026-07-16 ユーザー要望で固定 LoRA を全廃**: 下表の default は全て **0.0**（＝既定で一切乗らない）。使いたい時だけ `/lora add krea2/<file> strength` でスタックに積む（複数積むと直列チェーン）か `/tune krea2_<name>_strength` で明示的に ON。

| 区分 | ファイル | サイズ | 用途 | 既定 strength | PROMPT_TUNING キー | 条件 |
|---|---|---|---|---|---|---|
| 品質系 (既定OFF) | `Krea2-realism-V1.safetensors` | 1.49GB | リアリズム品質 | **0.0** | `krea2_realism_strength` | `/tune krea2_realism_strength 0.7` or `/lora` で有効化 |
| 品質系 (既定OFF) | `igbadie-krea2-turbo.safetensors` | 218MB | 品質向上 | 0.0 | `krea2_igbadie_strength` | `/tune krea2_igbadie_strength 0.7` で有効化 |
| 品質系 (既定OFF) | `Detailer-KREA2.safetensors` | 11MB | ディテール強化 | 0.0 | `krea2_detailer_strength` | `/tune krea2_detailer_strength 0.7` で有効化 |
| NSFW系 (条件付き) | `k2-herpov-v2.safetensors` | 218MB | POV/アングル | **0.0** | `krea2_herpov_strength` | scene_type=oral/sex かつ strength>0 かつ ファイル存在 |
| NSFW系 (条件付き) | `krea2_nud3.safetensors` | 218MB | ヌード強化 | **0.0** | `krea2_nud3_strength` | **scene_type=oral/sex/lesbian（`_gate_scenes`、2026-07-10 lesbian 追加）またはヌードプロンプト検出（`_krea2_prompt_is_nude`、`krea2_nud3_auto=1` 既定、2026-07-06）** かつ strength>0 かつ ファイル存在 |

LoRA 配置先: `loras/krea2/`（setup の `MODELS` で DL→Drive cache→copy）。strength=0 のときはノード非挿入（ComfyUI がファイル存在を要求するため）。全 strength は `/tune` で Discord からチャンネル別に調整可能。

**`/lora` スタック式（2026-07-16、ユーザー要望「固定を全部外して都度自分で入れる／複数入れたらチェーンになる？」）**: `_lora_by_channel[cid][engine]` は **LoRA のリスト（スタック）**（旧＝単一 dict）。`/lora add name strength`=チェーンに追加（同名は strength 更新）・`/lora_list`=積んでるチェーン表示・**`/lora_clear`=全外し（新規、スラッシュ 46→47）**。krea2 は積んだ全 LoRA を `_krea2_channel_loras(cid)` で取り `_build_krea2_wf(face_lora=<list>)` が `LoraLoaderModelOnly` で**追加順に直列チェーン**（`face_lora` は list でも dict でも可）。トリガーは全 LoRA 分プロンプト先頭に注入（`generate_krea2_discord` の reversed ループ）。z_image は WF が顔スロット 1 枚のため `_engine_face_lora(cid,'z_image')` で先頭 1 枚のみ（`_add_channel_lora` が z_image は置換）。session 永続化は `unified_lora_by_channel` を list で保存（旧 dict 形式も後方互換で読む）。**Pod-1 デプロイ+起動確認済み（8188/8189/4040 up）、Discord 実機テスト残・Pod-2/Colab 未反映。**

**Seed Variance Enhancer の仕組み:**

CFG=1.0 では KSampler の seed 変更だけでは出力の多様性が不十分（conditioning が固定のため生成が収束しやすい）。`SeedVarianceEnhancerKrea2Turbo` は conditioning テンソルに seed ベースのランダムノイズを注入し、`start_percent` / `end_percent` メタデータでタイムステップ範囲を制御する。ファイルは `Krea2/ComfyUI-SeedVarianceEnhancer/`（setup で bundle に同梱）。

**RedMix NSFW チェックポイント:**

Z-Image の `_DIFFUSION_MODEL_PREFERRED` と同設計。`_KREA2_MODEL_PREFERRED='redcraftKREA2RedMix_krea2Edition.safetensors'` が `diffusion_models/` に在れば使い、無ければ `krea2_turbo_fp8_scaled.safetensors` に自動フォールバック。RedMix は NSFW に特化した fine-tune で、`ConditioningKrea2Rebalance` と組み合わせて使用。

**Krea2 チェックポイント Discord 選択（`/checkpoint` エンジン別ルーティング）:**

Z-Image と同方式で Krea2 もチェックポイントを Discord から切替可能。`_KREA2_CKPT_PATTERNS = ('krea2', 'redmix', 'redcraft')` でファイル走査し `_KREA2_AVAILABLE_CKPTS` を構築。`/checkpoint` と `/checkpoint_reset` は `_resolve_engine(channel_id)` で Z-Image / Krea2 を自動分岐（autocomplete 候補もエンジン別）。`_krea2_checkpoint_by_channel`（揮発・チャンネル別）で管理し、`_build_krea2_wf(ckpt_override=)` → node '1' `UNETLoader` の `unet_name` を差替。会話エンジン（`chat_turn_krea2`）には `_ckpt_inject`（Z-Image と同方式）で実在ファイル一覧を毎ターン注入し捏造防止。NL ツール `set_checkpoint` も Krea2 用に実装済み。セッション永続化は `session_state.json` の `'krea2_checkpoint'` キーで `_KREA2_AVAILABLE_CKPTS` バリデーション付きロード。

**Krea2 と Z-Image の主な差異:**
- **instruction prefix**: Z-Image は `You are an assistant... <Prompt Start>` が必須、Krea2 は不要
- **LoRA 互換なし**: jp_idol_kira / zitpussy / uncutpenis / Breast-Slider は Lumina2 専用。Krea2 は独自 LoRA エコシステム
- **latent タイプ**: Krea2 は `EmptyLatentImage`、Z-Image は `EmptySD3LatentImage`
- **NSFW 方式**: Z-Image は negative prompt + cfg>1 で制御、Krea2 は `ConditioningKrea2Rebalance` のタイムステップ重み付け
- **VAE**: Z-Image は `ae.safetensors`（Flux VAE）、Krea2 は `qwen_image_vae.safetensors`

### Wan 2.2 Video Studio

Video Studio (`synbai_video_studio.ipynb`) 固有の技術スタック:

| 要素 | 採用 |
|---|---|
| 実行環境 | Google Colab **L4 GPU 専用** (24GB VRAM 必須) |
| メインモデル | Wan 2.2 I2V A14B GGUF Q5_K_M (High Noise + Low Noise の MoE 二段サンプリング) |
| サブモデル | TI2V-5B fp16 (Comfy-Org repackaged 単一ファイル、not found の場合自動無効化) |
| VAE 使い分け | A14B → `wan_2.1_vae.safetensors`、5B → `wan2.2_vae.safetensors` (混同不可) |
| FLF ノード | `WanFirstLastFrameToVideo` — ComfyUI **native** ノード (`comfy_extras/nodes_wan.py`) |
| カスタムノード | ComfyUI-GGUF, ComfyUI-VideoHelperSuite, ComfyUI-KJNodes, ComfyUI-WanVideoWrapper |
| モデル取得 | `huggingface_hub.hf_hub_download` → Drive `models_cache/` → `shutil.copy2` |
| UI アクセス | **localhost.run** (SSH リバーストンネル `*.lhr.life`) — anonymous、URL クリックのみで開ける、時間無制限 |
| 動画出力 | `VHS_VideoCombine` (MP4 h264, 24fps) |
| Drive 保存先 | `synbai/video_studio/` (Z-Image の `SYNBAI_ComfyUI/` とは別ツリー) |

**ComfyUI-WanVideoWrapper (Kijai) の位置づけ**: カスタムノードとしてインストールするが、現在の 3 モードはすべて ComfyUI native ノードを使用。Kijai ラッパーは将来の BlockSwap / LoRA 適用のために同居させるのみ。

### Hybrid Video (Wan 2.2 × LTX2.3) — 【廃止・2026-06-11 にノート削除済み】

`synbai_video_hybrid_setup.ipynb` / `synbai_discord_bridge_hybrid_video.ipynb` は **ファイル自体が存在しない**（Hakase ノートに置換）。
仕様・セル構造・禁止事項の詳細は**すべて Hakase 側に移植済み**なのでそちらを参照する（Hybrid を復活させない）。

**系譜として残す要点**（Hakase が Hybrid から継承したもの）:
- **single-graph 設計**（Wan 2.2 と LTX2.3 を 1 グラフに。Wan ガイド → LTX 音声/lipsync）＋ WF→API 変換（`/workflow/convert`）
- **`/prompt` 400 の多層防御**: 孤立ローダーの物理削除 → `_assert_patched_executable` → `_repair_and_assert_api`（dangling 張替え・GLSL 迂回・scheduler 矯正）→ `_submit_api_prompt` の 400 ボディ surface → `dry_run_*()` の段階切り分け
- **`'unipc'` は sampler であって scheduler ではない**（scheduler は `simple` 固定）
- 会話エンジン（XML `<tool_call>`・1 ターン 1 生成ガード・`media_inj` の実測注入）と Claude 補助の graceful degrade
- Drive/bundle/ポートはノートごとに分離（8188 排他）

### VRAM プロファイル

使用ノート セル3 は **GPU を自動判定** して `--lowvram` を出し分ける（`nvidia-smi` で VRAM ≥ 22GB ならデフォルト、未満なら `--lowvram`）。

| GPU | VRAM | 自動判定結果 | 推奨モデル |
|---|---|---|---|
| T4 (Colab Pro) | 16 GB | `--lowvram` | BF16（不安定なら FP8 へ切替） |
| **L4 (Colab Pro+)** | **24 GB** | **デフォルト（推奨）** | BF16（高速モード） |
| A100 (Colab Pro+) | 40 GB | デフォルト | BF16 |

**推奨は L4**: T4 では VRAM 4GB 不足で `--lowvram` の swap オーバーヘッドが入る。L4 24GB ならデフォルトで動き、Z-Image Turbo の 8 ステップ高速生成が本来の速度で動作する。

**T4 + BF16 が頻繁にクラッシュする場合の FP8 切替手順:**
1. setup.ipynb セル1 で `z_image_turbo` を `enabled=False`、`z_image_turbo_fp8` を `enabled=True` に変更
2. セル3 を実行（既存の text encoder / VAE はスキップされ、FP8 diffusion model のみ DL）
3. usage.ipynb を再実行
4. ComfyUI UI の UNETLoader で `z_image_turbo_fp8_e4m3fn.safetensors` を選択して生成

### Z-Image Turbo の必須ファイル構成

Z-Image Turbo は **3ファイル分離型** (SDXL のような1ファイル型ではない):

```
ComfyUI/models/
├── diffusion_models/z_image_turbo_bf16.safetensors   (12.3 GB)
├── text_encoders/qwen_3_4b.safetensors                (~7 GB)
└── vae/ae.safetensors                                  (Flux VAE と同じ)
```

ComfyUI ノード構成 (公式テンプレ準拠):
- `UNETLoader`: `z_image_turbo_bf16.safetensors`
- `CLIPLoader`: `qwen_3_4b.safetensors` / **type は `lumina2` を指定**
- `VAELoader`: `ae.safetensors`
- **`EmptySD3LatentImage`**: 1024×1024 (通常の `EmptyLatentImage` ではない、S3-DiTアーキテクチャのため)
- `ModelSamplingAuraFlow`: shift=3
- `KSampler`: steps=9, cfg=1.0, sampler=`euler`, scheduler=`simple`, denoise=1
- `CLIPTextEncode` ×2 (positive / negative)

### プロンプト形式の注意

Z-Image Turbo は Qwen3 ベースの text encoder を使うため、**指示応答プレフィックスが推奨**:

```
You are an assistant designed to generate high-quality images based on user prompts. <Prompt Start> [実際のプロンプト]
```

このプレフィックスを付けないとプロンプト追従が大幅に悪化する。公式テンプレートにもこの形式で記載されている。

### 同梱ワークフロー

セル4 (ワークフロー配置セル) で以下2本を `ComfyUI/user/default/workflows/` に自動配置する。
両方ともノート内に JSON 文字列として埋め込まれており、外部ファイルは不要。

| ファイル | 変数名 | 用途 |
|---|---|---|
| `z_image_turbo_official.json` | `Z_IMAGE_WORKFLOW` | 公式の最小構成テンプレ（動作確認用） |
| `yahuoku2.json` | `YAHUOKU2_WORKFLOW` | 案件用（LoRA 3枚 + ImpactWildcardProcessor ×2 + Text Concatenate + ModelSamplingAuraFlow shift=3）。Node 42: 職業系 26 シチュ × Node 100: 露出ポーズ 13 種 = 338 パターン |
| `yahuoku3.json` | `YAHUOKU3_WORKFLOW` | yahuoku2 のバリエーション。Node 42 の衣装+背景のみ差し替え（エレガントカジュアル/浴衣/ストリート/フェミニン/アクティブ/オフィス/リラックス/チアガール/弓道/客室乗務員/保育士 の 11 シチュ）、Node 100 (ポーズ 13 種)・LoRA・KSampler 等は yahuoku2 と完全一致。11 × 13 = 143 パターン。SaveImage prefix は `ヤフオク3/image` |

起動後 UI の `Workflow → Open` から読み込み可能。

**`yahuoku2.json` を更新したい時:**
1. ローカル ComfyUI でワークフローを編集 → Export（`yahuoku2.json` 上書き）
2. Claude Code に「yahuoku2 更新したからノート更新して」と依頼（セル4 の `YAHUOKU2_WORKFLOW` を再埋め込み）
3. Drive に `synbai_comfyui_setup.ipynb` を再アップロード → セル4（+ 必要ならセル3）を再実行

**`yahuoku3.json` の Node 42 (costume+bg) プロンプトを更新したい時:**
1. `_gen_yahuoku3.py` の `SCENES` リストを編集して再実行（`yahuoku3.json` + `synbai_comfyui_setup.ipynb` セル4 が自動更新される）
2. または Claude Code に依頼（新しいシーンリストを渡して `_gen_yahuoku3.py` を更新 → 実行）

**`YAHUOKU2_WORKFLOW` 埋め込みの正しい方法（必ずアンカーベースで行う）:**

```python
BEFORE_ANCHOR = "YAHUOKU2_WORKFLOW = '"
AFTER_ANCHOR  = "'\nwf2_path"

wf_compact = json.dumps(wf, ensure_ascii=False, separators=(",", ":"))
assert "'" not in wf_compact, "wildcard_text などにアポストロフィが含まれている"

src = "".join(nb["cells"][4]["source"])
part_before = src[: src.index(BEFORE_ANCHOR) + len(BEFORE_ANCHOR)]
part_after  = src[src.index(AFTER_ANCHOR):]
nb["cells"][4]["source"] = [part_before + wf_compact + part_after]
```

**`YAHUOKU3_WORKFLOW` 埋め込みの正しい方法（アンカーは except body の直後に挿入）:**

```python
# yahuoku2 の except body 末尾を INSERT 位置アンカーとして使う
EXCEPT_BODY = "    print(f'⚠️  yahuoku2.json が壊れています: {e}')\n"
insert_idx = src.index(EXCEPT_BODY) + len(EXCEPT_BODY)

wf3_compact = json.dumps(wf3, ensure_ascii=False, separators=(",", ":"))
assert "'" not in wf3_compact

INSERT_BLOCK = (
    "\n# yahuoku3.json: ...\n"
    "YAHUOKU3_WORKFLOW = '" + wf3_compact + "'\n"
    "wf3_path = ...\n"
    # ... (write + try/except 同パターン)
)
new_src = src[:insert_idx] + INSERT_BLOCK + src[insert_idx:]
ast.parse(new_src)  # 構文確認必須
```

正規表現 (`re.sub` + `[^']*`) による置換は **禁止**。wildcard_text にアポストロフィが混入すると部分マッチになり、セル内に壊れた文字列が残り `SyntaxError: unmatched ')'` が発生する（2026-04-29 実証済み）。`_gen_yahuoku3.py` が上記処理を実装しており、実行結果に `ast.parse` + `json.loads` の二重確認が含まれる。

---

## ファイル構成

```
project_root/
├── CLAUDE.md                              # このファイル
├── synbai_comfyui_setup.ipynb             # Z-Image Turbo セットアップノート（初回・構成変更時）
├── synbai_comfyui.ipynb                   # Z-Image Turbo 使用ノート（毎セッション）
├── z_image_turbo_official.json            # Z-Image 公式最小構成 WF（setup セル4 に埋め込み）
├── yahuoku2.json                          # 案件用 WF ソース（setup セル4 に埋め込み、26シチュ×13ポーズ）
├── yahuoku3.json                          # yahuoku2 派生 WF ソース（Node42 のみ差替、_gen_yahuoku3.py で生成）
├── _gen_yahuoku3.py                       # yahuoku3.json + setup セル4 埋め込みを生成するスクリプト
├── synbai_video_studio_setup.ipynb        # Video Studio セットアップノート（初回・構成変更時）
├── synbai_video_studio.ipynb              # Video Studio 使用ノート（動画生成時、毎セッション）
├── synbai_video_workflow_a14b.json        # A14B GGUF 二段サンプリングワークフロー
├── synbai_video_workflow_5b.json          # TI2V-5B 単段ワークフロー
├── synbai_video_workflow_flf.json         # First-Last Frame 補間ワークフロー
├── synbai_video_studio_README.md          # Video Studio 利用者向けガイド
├── synbai_hidream_setup.ipynb             # HiDream Studio セットアップノート（初回・構成変更時）
├── synbai_hidream.ipynb                   # HiDream Studio 使用ノート（画像生成時、毎セッション）
├── synbai_hidream_official.json           # HiDream 公式最小構成 WF（UI 参照用、bundle に同梱）
├── synbai_hidream_lora.json               # HiDream LoRA 3 段直列 WF（UI 参照用、bundle に同梱）
├── synbai_ltx_hakase_setup.ipynb          # Hakase setup（ノード18パック明示clone+モデルDrive永続+bundle化+品質WFパッチ）
├── _gen_hakase_setup.py                    # synbai_ltx_hakase_setup.ipynb を生成するスクリプト（真実のソース）
├── synbai_ltx_v2v_setup.ipynb              # LTX2.3 V2V 検証ノート（Route B: Wan無音動画→音声付加/長尺化、RuneXX WF 7本）
├── _gen_ltx_v2v_setup.py                   # synbai_ltx_v2v_setup.ipynb を生成するスクリプト（真実のソース）
├── synbai_video_unified_setup.ipynb        # 統合動画 setup（RunPod 版。Wan+Hakase+V2V を 1 ComfyUI に、bundle 廃止・起動スモーク）
├── synbai_upscale.ipynb                    # アップスケール専用ノート（ESRGAN・spandrel 直ロード・input/→output/ バッチ、ComfyUI 非起動）
├── _gen_upscale.py                         # synbai_upscale.ipynb を生成するスクリプト（真実のソース）
├── synbai_krea2_lora_train_setup.ipynb     # Krea2 顔 LoRA 学習ノート（musubi-tuner, Krea2 RAW ベース, A100 推奨）
├── _gen_krea2_lora_train.py                # synbai_krea2_lora_train_setup.ipynb を生成するスクリプト（真実のソース）
├── _compat_block.py                        # Colab/RunPod 両対応 互換ブロックの単一ソース（COMPAT_SECRETS/COMPAT_DRIVE、2026-07-07）
├── synbai_e2e_smoke.ipynb                   # Colab/RunPod 互換レイヤー E2E 自己診断（環境/同期/復元/生成の4層を ✅/❌ 判定、Phase 1 信頼#C）
├── _gen_e2e_smoke.py                        # synbai_e2e_smoke.ipynb を生成するスクリプト（真実のソース）
└── ab_orientation/                          # **縦/横 A/B 出品**（ヤフオク実験。scenes.tsv 60 シーン / make_listing_plan.py / match_images.py / collect_results.js / analyze.py / README.md）
```

> **フォルダ整理（2026-07-22）**: 一度きりの `_patch_*.py` 適用スクリプト（計42本＝`_patch_*.py` 41 + `_apply_r1r4_all.py`）と `__pycache__/` / 古い成果物（`research-tool-deploy.tgz`・`session_memory_2026-07-06.md`・`swipe_demo.html`）を整理削除した。パッチの効果は各ノート/generator に反映済みで機能に影響なし。以降の各機能記述（「してはいけないこと」等）に残るパッチ名は**適用履歴＝changelog** として保持する（ファイル自体はもう無い）。真実のソースは `_gen_*.py`（再生成可）と base ノート本体。

### セットアップノート (`synbai_comfyui_setup.ipynb`) のセル構造

| # | 種類 | 役割 |
|---|---|---|
| 0 | Markdown | タイトル・実行タイミング・手順 |
| 1 | Code | **設定**: `DRIVE_KIND` / `PROJECT_DIR="SYNBAI_ComfyUI"`（Z-Image Turbo と共有）/ `COMFY_PORT=8188` / **`REVIEW_PORT=8189`** / Discord・LLM Secrets 読み込み |
| 2 | Code | GPU 確認 + Drive マウント + ComfyUI clone (`-f` checkout) + カスタムノード 11個 clone |
| 3 | Code | モデル DL (aria2、既存スキップ・再開対応) |
| 4 | Code | ワークフロー JSON 配置（`Z_IMAGE_WORKFLOW` + `YAHUOKU2_WORKFLOW` + `YAHUOKU3_WORKFLOW` 埋め込み）+ **tar bundle 作成**（`comfyui_bundle.tar.zst`）+ 完了レポート |

### 使用ノート (`synbai_comfyui.ipynb`) のセル構造

| # | 種類 | 役割 |
|---|---|---|
| 0 | Markdown | タイトル・使い方（setup.ipynb の案内あり） |
| 1 | Code | **設定**: `DRIVE_KIND` / `PROJECT_DIR="SYNBAI_ComfyUI"`（Z-Image Turbo と共有）/ `COMFY_PORT=8188` / **`REVIEW_PORT=8189`** / Discord・LLM Secrets 読み込み |
| 2 | Code | GPU 確認 + Drive マウント + **bundle 展開**（`comfyui_bundle.tar.zst` → `/content/`、rsync 廃止）+ **pip install 統合1回** + **モデル copy（Drive → /content/）** |
| 3 | Code | **GPU 自動判定**（`nvidia-smi` で VRAM 検出 → `--lowvram` 自動 ON/OFF）+ ComfyUI 起動 (`/content/ComfyUI`) + Cloudflare Tunnel |

セルの追加・削除・順序変更は慎重に。ユーザーは「上から順に実行する」前提で使う。

### Video Studio セットアップノート (`synbai_video_studio_setup.ipynb`) のセル構造

| # | 種類 | 役割 |
|---|---|---|
| 0 | Markdown | タイトル・実行タイミング・手順（終わったら usage ノートを開く案内） |
| 1 | Code | **設定**（usage ノートの cell1 と完全一致）: `DRIVE_KIND` / `PROJECT_DIR="synbai/video_studio"` / `MODELS` / `CUSTOM_NODES` / `COMFYUI_COMMIT="HEAD"` 等 |
| 2 | Code | GPU 確認 + Drive マウント + ComfyUI 独立 clone（`/content/synbai_video_studio/ComfyUI`）+ pip install + カスタムノード 4 個 clone + **WF JSON 3 本を ComfyUI/user/default/workflows/ に書き出し**（bundle に同梱） |
| 3 | Code | モデル DL（`hf_hub_download` → `MODELS_CACHE`）。**ComfyUI/models へのコピーは行わない**（usage ノートで実施） |
| 4 | Code | **bundle 作成**（`video_studio_bundle.tar.zst`、`--exclude=ComfyUI/models`、`-C /content/synbai_video_studio`）+ 完了レポート |

### Video Studio 使用ノート (`synbai_video_studio.ipynb`) のセル構造

| # | 種類 | 役割 |
|---|---|---|
| 0 | Markdown | タイトル・「初回は setup を先に実行」案内・3モード概要・毎回の手順 |
| 1 | Code | **設定**（setup ノートの cell1 と完全一致させること） |
| 2 | Code | GPU 確認 + Drive マウント + **bundle 存在チェック**（未発見なら setup 実行案内）+ 鮮度チェック（>30日警告）+ `/content` 空き容量チェック + **bundle 展開**（`-C /content/synbai_video_studio/`）+ **uv pip install**（ComfyUI + 全カスタムノード）+ **モデル copy**（`MODELS_CACHE` → `COMFY_DIR/models/{subdir}/`、`_copy_with_progress` 並列2）+ `TI2V_5B_AVAILABLE` 判定 |
| 3 | Code | WF_A14B / WF_5B / WF_FLF Python 辞書定義（API 投入用）+ ComfyUI Popen 起動 + `_wait_port` + **`/object_info` `/system_stats` を Colab 内から pre-warm**（カスタムノード初回ロードを済ませる）+ cloudflared トンネル（`*.trycloudflare.com`）+ `comfy_proc.wait()` でブロック |
| 4 | Code | `generate_video()` / `generate_chained_video()` / `generate_video_flf()` / `generate_storyboard_flf()` 定義 + テスト（`RUN_TESTS=False` デフォルト） |

**Video Studio の bundle / モデルに関する設計差異（Z-Image との違い）:**
- bundle 名: `video_studio_bundle.tar.zst`（Z-Image の `comfyui_bundle.tar.zst` と別名・別 Drive ツリー）
- モデル配置: `MODELS_CACHE/{hf_path}/{filename}`（HuggingFace のディレクトリ構造維持）→ usage ノートが `shutil.copy2` で `ComfyUI/models/{subdir}/` にコピー
- Z-Image の `DRIVE_BASE/ComfyUI/models/{subdir}/` 直配置とは異なるが、`hf_hub_download` の仕様に沿った設計のため揃えない

### HiDream Studio セットアップノート (`synbai_hidream_setup.ipynb`) のセル構造

| # | 種類 | 役割 |
|---|---|---|
| 0 | Markdown | タイトル・実行タイミング・手順（終わったら usage ノートを開く案内） |
| 1 | Code | **設定**（usage ノートの cell1 と完全一致）: `DRIVE_KIND` / `PROJECT_DIR="synbai/hidream"` / `MODELS`（6件）/ `CUSTOM_NODES=[]` / `COMFYUI_COMMIT="HEAD"` / `USER_LORA_DIR` / `HIDREAM_ROOT` |
| 2 | Code | GPU 確認（L4 チェック）+ Drive マウント + ComfyUI 独立 clone（`/content/synbai_hidream/ComfyUI`）+ pip install + **WF JSON 2 本を ComfyUI/user/default/workflows/ に書き出し**（bundle に同梱） |
| 3 | Code | モデル DL（`hf_hub_download` → `MODELS_CACHE`）。**ComfyUI/models へのコピーは行わない**（usage ノートで実施） |
| 4 | Code | **bundle 作成**（`hidream_bundle.tar.zst`、`--exclude=ComfyUI/models`、`-C /content/synbai_hidream`）+ 完了レポート |

### HiDream Studio 使用ノート (`synbai_hidream.ipynb`) のセル構造

| # | 種類 | 役割 |
|---|---|---|
| 0 | Markdown | タイトル・「初回は setup を先に実行」案内・LoRA 使い方・毎回の手順 |
| 1 | Code | **設定**（setup ノートの cell1 と完全一致させること） |
| 2 | Code | GPU 確認（L4 チェック）+ Drive マウント + **bundle 存在チェック**（未発見なら setup 実行案内）+ 鮮度チェック（>30日警告）+ `/content` 空き容量チェック + **bundle 展開**（`-C /content/synbai_hidream/`）+ **uv pip install** + **モデル copy**（`MODELS_CACHE` → `COMFY_DIR/models/{subdir}/`、`_copy_with_progress` 並列2）+ **`_copy_user_loras()`**（Drive `loras/` → `models/loras/`、アポストロフィスキップ）+ `USER_LORAS` 変数設定 |
| 3 | Code | `WF_HIDREAM_DEV` Python 辞書定義（API 投入用、LoRA なし）+ `_build_lora_workflow(loras)` + `_submit_workflow()` + `_wait_for_completion_image()` + `generate_image()` + `generate_image_with_lora()` 公開 API。**即時完了。** |
| 4 | Code | ComfyUI Popen 起動（`--listen 0.0.0.0 --port 8188 --enable-cors-header "*" --verbose DEBUG`）+ `_wait_port` + **`/system_stats` `/object_info` pre-warm** + localhost.run SSH トンネル + URL 表示後に **`comfy_proc.wait()` でブロック継続**（Colab idle 切断防止）。Stop ボタンで graceful 停止 → ComfyUI はバックグラウンド継続 → その後 `generate_image()` 呼び出し可能。 |

**HiDream Studio の設計差異（Video Studio との違い）:**
- bundle 名: `hidream_bundle.tar.zst`（他 2 本と別名）
- ComfyUI パス: `/content/synbai_hidream/ComfyUI`（他 2 本と独立）
- Drive ツリー: `synbai/hidream/`（Video Studio の `synbai/video_studio/` とは別）
- LoRA: `_build_lora_workflow()` で使用枚数分のノードを動的構築（静的スロットではない）
- `USER_LORAS` がセル間で消えた場合のガード (`if 'USER_LORAS' not in globals(): USER_LORAS = []`) をセル3/4 冒頭に配置（セル3 = ヘルパー定義、セル4 = ComfyUI 起動）

> **Discord Bridge（Hakase・画像・HiDream・Video Studio・統合）のノートは 2026-09-18 に全廃した。**
> 画像生成は `h3_server` + Android アプリへ移植済み（下の「Krea2 画像生成の h3_server 移植」節）。
> 動画の Discord bot も同時に廃止し、H3 は `h3_server` に一本化した。setup ノートだけが残っている。


---

## Colab / Drive 前提

### Colab / RunPod 両対応 互換レイヤー（2026-07-07）

主要ノート（base bridge / 統合 Bridge ペア / Krea2 LoRA 学習 / Hakase setup・bridge / LTX V2V）は **Colab と RunPod（Pod + JupyterLab）の両方で同じノートがそのまま動く**。フォークせず、cell1/cell2 に薄い互換レイヤーを挿入する設計。

| 要素 | 実装 |
|---|---|
| 真実のソース | **`_compat_block.py`**（canonical 定数 `COMPAT_SECRETS` / `COMPAT_DRIVE` の単一定義。各 generator が import して埋め込み、base はパッチ `_patch_env_compat_base.py` で適用済み） |
| 環境判定 | `IS_COLAB = importlib.util.find_spec('google.colab') is not None`（cell1） |
| Secrets | `_secret(name, default="")` に統一（Colab=`userdata.get` / RunPod=環境変数 + `/workspace/secrets.env`）。base の `_get_secret` 等の既存関数名・raise 挙動は不変（内部だけ `_secret` 経由） |
| Drive | Colab=従来の `drive.mount`。RunPod=`/content` を `RUNPOD_PERSIST_ROOT`（既定 `/workspace`）配下へ symlink（＝`/content/...` ハードコード約 60 箇所が無変更で永続化）+ **rclone 同期**（FUSE mount ではない。RunPod Pod は非特権で /dev/fuse 不可の前提） |
| rclone 同期 | 起動時 pull（session_state.json / loras / learned_examples 等の軽量メタ=`--update`、models_cache=`--ignore-existing` で初回のみ）+ バックグラウンド push デーモン（outputs/approved を 30-60 秒間隔 `rclone copy --update`、`if not IS_COLAB:` のみ起動）。remote 相対パスは `DRIVE_BASE.replace('/content/drive/MyDrive/', '')`（rclone drive remote の root=MyDrive のため） |
| 8MB 超共有リンク | `_drive_share_link` の先頭に非 Colab 分岐: 対象 1 ファイルを単発 rclone copy → `rclone link` で URL 発行。失敗時は従来どおり機能低下のみ。Colab 経路（Drive API）は不変 |
| session_state | RunPod では `_save_session_state_sync` 直後に単一ファイルを fire-and-forget push。**Colab と RunPod で会話 bridge を同時起動しない**（8188 排他運用と同じ） |
| 未対応 | `DRIVE_KIND="shareddrive"` は RunPod では pull スキップ（mydrive のみ対応）。レガシー/ロールバック用ノート（synbai_comfyui / hidream 系 / video studio / video bridge）は Colab 専用のまま（必要になったら同パターンを適用） |

**RunPod Runbook（初回セットアップ）**（初心者向けの詳細クリック手順は **`RUNPOD_SETUP.md`** 参照）:
1. Pod: `runpod/pytorch` 系イメージ / container disk ~80GB / **network volume ~100GB を `/workspace` にマウント（必須）**。GPU は画像系=L4/RTX 4000 Ada/A5000（24GB 帯）、学習・動画=A100
2. rclone: PC で `rclone config`（Google Drive remote 名 `gdrive`、OAuth）→ `rclone.conf` を network volume へアップロード → Pod 環境変数 `RCLONE_CONFIG=/workspace/rclone.conf` / `RCLONE_REMOTE=gdrive`
3. Secrets: DISCORD_BOT_TOKEN 等 10 個を Pod 環境変数 or `/workspace/secrets.env`（600 権限。git・セル出力に出さない）
4. JupyterLab にノートをアップロードし Colab と同じく上から実行。初回のみ models pull で数十分。スマホの Drive アプリでの画像閲覧は push 間隔ぶん（数十秒）遅延
5. RunPod は 12〜24h 切断が無いので bot 常駐可。ブラウザを閉じてもカーネルは生きる

**してはいけないこと（互換レイヤー）:**
- `from google.colab import ...` を**トップレベル（列 0）に書かない**（RunPod で ImportError 即死。必ず `if IS_COLAB:` ガード内）
- 互換ブロックのテキストを手で複製しない（`_compat_block.py` が単一ソース。変更はそこ → 各 generator 再実行 / base はパッチで再適用）
- **`COMPAT_SECRETS`/`COMPAT_DRIVE` の中に `/content/ComfyUI` という文字列を書かない**（`_gen_unified_bridge.py` の `repl_all('/content/ComfyUI', ...)` に巻き込まれて壊れる。`/content` と `{_PERSIST}/content` のみ使用）
- rclone 系の実行コードを `if not IS_COLAB:` ガードの外に出さない（Colab の挙動を 1 バイトも変えない原則）
- rclone link は対象ファイルの push 完了後に発行（未 push だと空 URL）
- **実機未検証（2026-07-07 時点）**: Colab リグレッション確認と RunPod E2E（生成→スマホ Drive 反映→再起動で session_state 復元）が次の手順
- **E2E 自己診断ハーネス `synbai_e2e_smoke.ipynb`（生成: `_gen_e2e_smoke.py`、2026-07-14 Phase 1 信頼#C）**: 互換レイヤーの回帰ゲート。対象環境（RunPod/Colab）で cell1〜6 を回すと **環境層（IS_COLAB/必須secrets存在/`/content` symlink/rclone remote 到達）・同期層（DRIVE_BASE 書込→rclone push→remote 出現→pull バイト一致＝スマホ Drive 反映の代理）・復元層（session_state 風 JSON を push→退避→pull→load 一致＝再起動復元の代理）・生成層（ComfyUI 8188 到達性・任意）** を ✅/❌ 判定し総合 PASS/FAIL を出す。**既存 bridge に一切触れない独立ノート**（ComfyUI を自前起動しない＝生成層は到達性のみ）。`COMPAT_SECRETS`/`COMPAT_DRIVE` は `_compat_block.py` から verbatim 埋め込み。**PASS したら上記「実機未検証」を「検証済み（日付）」に更新してよい**。互換レイヤーを触ったら毎回これを回す。

### Drive の選択（セル1 の `DRIVE_KIND` で切替）

| `DRIVE_KIND` | 保存先パス | 用途 |
|---|---|---|
| `"mydrive"`（デフォルト） | `/content/drive/MyDrive/{PROJECT_DIR}/` | 自分の MyDrive |
| `"shareddrive"` | `/content/drive/Shareddrives/{SHARED_DRIVE_NAME}/{PROJECT_DIR}/` | Google 共有ドライブ（Workspace） |
| `"custom"` | 任意（直接 `DRIVE_BASE` を書く） | rclone マウント等 |

**共有ドライブ利用時の注意:**
- Colab のマウントパスは `Shareddrives`（一語、スペースなし）。`Shared drives` と書くとパスが通らない。
- 共有ドライブのメンバー登録 + 編集権限が必須。
- `DRIVE_KIND` / `SHARED_DRIVE_NAME` / `PROJECT_DIR` は **setup と usage の両方のセル1 を同じ値**にすること。片方だけ変えると別 Drive/フォルダに分裂する。
- マウント直後に共有ドライブの存在チェックを実行し、失敗時は利用可能なドライブ一覧を表示する。

### ファイル保存場所

- **Drive ルート**: `DRIVE_BASE`（= `{Drive種別}/{PROJECT_DIR}/`）。デフォルトは `/content/drive/MyDrive/SYNBAI_ComfyUI/`
- **ComfyUI コード**: セットアップ後は Drive に永続保存（`DRIVE_BASE/ComfyUI/`）。また `comfyui_bundle.tar.zst` としても保存。使用時は bundle を `/content/` に展開（rsync 廃止）。
- **モデル**: Drive の `DRIVE_BASE/ComfyUI/models/` に永続保存。使用時は `shutil.copy2` で `/content/ComfyUI/models/` にコピー（symlink だと推論時に Drive FUSE 経由で読み込み、Z-Image の高速性が活かせないため）。
- **output 永続化**: 使用ノートの起動コマンドで `--output-directory` を Drive の `outputs/YYYY-MM-DD/` に指定。直接 Drive に書き込まれる。
- **GPU 前提**: **L4 (24GB) を推奨**。T4 (16GB) でも `--lowvram` で動作するが swap で遅い。usage セル3 が `nvidia-smi` で VRAM を見て自動判定する。
- **無料 Colab 不可**: Stable Diffusion 系の実行は Colab 無料枠で制限されている。Colab Pro / Pro+ が実質必須。

---

## 専門エージェント活用ルール（必須）

Claude Code は `.claude/agents/` に定義された専門エージェントを**必ず分担して使うこと**。単一スレッドで全てを直列処理せず、独立タスクは並列起動で効率化する。

### モデル使い分け（必須・2026-07-04 ユーザー指示）

作業の性質に応じて Claude モデルを使い分ける。エージェント起動時（Agent tool の `model` 引数）およびメインループの判断で以下を守る:

| 作業 | モデル | 該当例 |
|---|---|---|
| **発案・計画** | **Fable 5**（`fable`） | 要件の解釈、アプローチ設計、Plan フェーズ、監査 findings の統合・優先度判断、会話エンジン等の最難関ロジックの読解 |
| **重い作業** | **Opus**（`opus`） | WF ノードグラフ改修、会話エンジン（`chat_turn`/`chat_turn_krea2`）修正、複雑なパッチ実装、生成経路の整合が致命的な修正 |
| **軽い作業** | **Sonnet 5**（`sonnet`） | 定数突合、ドキュメント追記、単純な文字列置換パッチ、機械的な grep 検証、設定整合チェック |

- 迷ったら安全側（重め）に倒す。致命的な誤りが許されない箇所（WF リンク・LoRA チェーン・session 永続化）は Opus 以上。
- 純粋な調査（読み取り専用の Explore）は難度に応じて割当（構造把握＝sonnet、最難関ロジック＝fable）。
- ドキュメント同期のような「判断を伴う正確な転記」は軽いモデルに丸投げしない（過去に haiku が別内容を捏造した実績あり）。文面は計画側（Fable 5）が確定してから軽いモデルに機械適用させる。

### 定義済みエージェント一覧

**`.claude/agents/` に実在するのは動画系 4 つだけ**（`video-code-analyst` / `video-wf-engineer` /
`video-wf-researcher` / `video-fix-verifier`）。以前ここに載せていた `notebook-patcher` /
`discord-llm` / `wf-architect` / `colab-ops` / `qa-pipeline` は**定義ファイルが無く**、
Discord 廃止（2026-09-18）で用途も消えた。汎用は `Explore`（読み取り専用の調査）と
`general-purpose` を使う。

| エージェント | 用途 |
|---|---|
| `Explore` | コード検索・ファイル特定（読み取り専用、調査フェーズ専用） |
| `video-code-analyst` | 動画ノートのコード分析（読み取り専用） |
| `video-wf-engineer` | ComfyUI ノードグラフ・WF JSON の実装 |
| `video-wf-researcher` | モデル/ノードの実在確認・パス衝突チェック |
| `video-fix-verifier` | compile / grep 計数 / verbatim 差分の検証と修正 |

### 分担ルール

1. **タスク開始時**: 最低 1 つの Explore エージェントで調査してから実装に入る（いきなりコードを書かない）
2. **複数セル・複数ファイル修正**: セルやファイルが独立なら専門エージェントを**並列起動**する（例: cell 4 修正 + cell 5 修正 + CLAUDE.md 更新）
3. **依存関係がある場合のみ順次**: パッチ適用 → unified 再生成（`_gen_unified_bridge.py`）のように出力が入力になる場合
4. **trivial な修正**（1 行変更等）: エージェント不要、直接実行 OK

### 並列パターン例

| フェーズ | 並列数 | 内容 |
|---|---|---|
| 調査 | Explore × 2-3 | cell 4 構造 + cell 5 会話ロジック + CLAUDE.md 既存記述 |
| パッチ | notebook-patcher × 2-3 | cell 4 修正 + cell 5 修正（独立箇所）|
| 検証 | エージェント × 2 | AST 検証 + grep 計数検証 |

---

## 開発コマンド (Claude Code 想定)

Claude Code で編集後、動作確認は Colab 上で行う必要がある(ローカルでは GPU が無い前提)。

### ノートブック JSON のバリデーション

```bash
python -X utf8 -c "
import json
import glob
for name in sorted(glob.glob('synbai_*.ipynb')):
    json.load(open(name, encoding='utf-8'))
    print(f'valid: {name}')
for name in ['synbai_video_workflow_a14b.json', 'synbai_video_workflow_5b.json', 'synbai_video_workflow_flf.json', 'synbai_hidream_official.json', 'synbai_hidream_lora.json']:
    json.load(open(name, encoding='utf-8'))
    print(f'valid: {name}')
"
```

### テスト（h3_server・**変更のたびに回す**）

```bash
# 21 スイート一括（Discord 資産の削除後もこれが全 PASS であること）
"C:/synbai_h3/venv/Scripts/python.exe" -X utf8 _tests/run_all.py

# 画質の砦だけを見たいとき（WF と最終プロンプトのゴールデン比較）
"C:/synbai_h3/venv/Scripts/python.exe" -X utf8 _tests/t_krea2_wf_golden.py

# 実機（GPU を使う）。ComfyUI を起こして同じ seed で prompt だけ変えた 2 枚のハッシュ差まで見る
"C:/synbai_h3/venv/Scripts/python.exe" -X utf8 h3_server/tools/smoke_krea2.py
"C:/synbai_h3/venv/Scripts/python.exe" -X utf8 h3_server/tools/smoke_krea2_chat.py   # 本物の Grok + GPU
```

`__pycache__` が原因で古い挙動が残ることがある（同一秒・同サイズで書き戻すと `.pyc` が再利用される）。
テストの結果が腑に落ちないときは `rm -rf h3_server/__pycache__` を先に試す。**実際に一度踏んだ。**

### セル内容の一覧表示 (debug 用)

```bash
python -X utf8 -c "
import json
for name in ['synbai_comfyui_setup.ipynb', 'synbai_comfyui.ipynb']:
    nb = json.load(open(name, encoding='utf-8'))
    print(f'=== {name} ({len(nb[\"cells\"])} cells) ===')
    for i, c in enumerate(nb['cells']):
        src = ''.join(c['source'])[:60].replace('\n', ' ')
        print(f'{i:2d} [{c[\"cell_type\"][:2]}] {src}')
"
```

### Colab 上での実機テスト手順

**初回:**
1. `synbai_comfyui_setup.ipynb` と `synbai_comfyui.ipynb` を Google Drive にアップロード
2. Colab で `synbai_comfyui_setup.ipynb` を開く → T4 GPU に設定
3. セル1〜4 を順次実行（15〜30 分）
4. Drive に `ComfyUI/` と `models/` が作成されていることを確認

**毎回（2回目以降）:**
1. Colab で `synbai_comfyui.ipynb` を開く → T4 GPU に設定
2. セル1〜3 を順次実行（3〜5 分）
3. Cloudflare URL が表示されたら開く
4. UI 上で `z_image_turbo_official.json` を読み込み → Queue Prompt → 画像生成成功を確認

---

## 拡張パターン

### 新しいモデルを追加する

**setup.ipynb** のセル1の `MODELS` 辞書にエントリを追加して、セル5を再実行。コード本体の変更は不要。

#### パターン A: separated 型 (Z-Image, Flux)

UNET / text encoder / VAE が別ファイル:

```python
"flux_dev_fp8": {
    "enabled": True,
    "type": "separated",
    "description": "Flux.1 Dev FP8",
    "files": [
        {"url": "https://huggingface.co/.../flux1-dev-fp8.safetensors",
         "dest": "diffusion_models/flux1-dev-fp8.safetensors"},
        {"url": "https://huggingface.co/.../t5xxl_fp8_e4m3fn.safetensors",
         "dest": "text_encoders/t5xxl_fp8_e4m3fn.safetensors"},
        {"url": "https://huggingface.co/.../clip_l.safetensors",
         "dest": "text_encoders/clip_l.safetensors"},
        {"url": "https://huggingface.co/.../ae.safetensors",
         "dest": "vae/ae.safetensors"},
    ],
},
```

#### パターン B: checkpoint 型 (SDXL, SD1.5)

1ファイルに全部入ってる:

```python
"juggernaut_xl": {
    "enabled": True,
    "type": "checkpoint",
    "description": "Juggernaut XL v9",
    "files": [
        {"url": "https://huggingface.co/.../juggernaut_xl.safetensors",
         "dest": "checkpoints/juggernaut_xl.safetensors"},
    ],
},
```

### LoRA の追加

```python
"dest": "loras/mystyle_v1.safetensors"
```

`loras/` 配下に置けば ComfyUI が自動認識する。

### カスタムノードの追加

**setup.ipynb** のセル1の `CUSTOM_NODES` リストに GitHub URL を追加 → setup.ipynb のセル2を再実行。

### Civitai モデルの DL

Civitai は API トークンが必要な場合がある。aria2 のヘッダに `Authorization: Bearer <TOKEN>` を追加する拡張が必要。現状の `dl()` 関数を拡張して `headers` 引数を受け取れるようにする。

---

### Hakase WF 探索ノート (`synbai_ltx_hakase_setup.ipynb`)

hybrid bridge は「X のスクショから再現した single-graph」だが、note.com「ai-hakase」記事から入手した**本物の参考WF JSON**（`LTX23_OmniNFT_ID-LoRA_SI2V_3Pass_Qwen36VL_Hakase.json`, 79 nodes / 9 subgraphs）を、リバースエンジニアせず **ComfyUI でネイティブに動かして検証する**ための探索ノート。動作確認後に Discord bot 統合（hybrid bridge の知見流用）という段取り。**生成は `_gen_hakase_setup.py`（真実のソース、`_gen_yahuoku3.py` と同じジェネレータ方式）→ ノートを直接編集せずスクリプトを編集して再生成する。**

**設計（2026-06-11 改訂、ネイティブ完全再現版）**: 当初は「Manager の Install Missing 手押し + WF 内 Downloader 任せ」だったが、A100 実機で**不足ノード17パック（うち2=`Fast Groups Bypasser` が「不明」表示）+ 不足モデル12**でグラフが赤くなり破綻。→ プロジェクトの他 setup ノートと同じ **`CUSTOM_NODES` 明示 git-clone + `MODELS` 事前 `hf_hub_download`** 方式に全面改訂。UI で参考WFを開けば**不足ノード0・不足モデル0**で Queue Prompt まで手押しゼロで到達する。

| # | Type | Role |
|---|---|---|
| 0 | Markdown | 目的・手順（A100・参考WF配置・手押し不要） |
| 1 | Markdown | **参考WF 構成インベントリ**（必要17パック・11モデル+VLM・Colab 注意） |
| 2 | Code | 設定 + **`CUSTOM_NODES`(17 repo) + `MODELS`(11) + `VLM_MODELS`(35B) + `REUSE_CACHE_DIR` + `INSTALL_VLM_35B`** を宣言 |
| 3 | Code | GPU確認（VRAM ベース）+ Drive マウント |
| 4 | Code | ComfyUI(HEAD) clone + Manager + **17パック clone + 各 requirements best-effort（OK/FAILサマリ）+ apt ffmpeg + extra-deps(deep-translator/openai-whisper/soundfile) + 任意 opencv-fix + llama-cpp-python(JamePeng フォーク wheel 明示)** + 参考WF配置 + **WF パッチ（Wan NSFW Remix 名・VLM chat_handler、top-level+subgraph 走査）** |
| 5 | Code | **モデル事前DL**: `hf_hub_download` → `models/{dest}`（dest はローダー widget の正確な相対パス、`split_files/` プレフィックス含む）。Wan high/low は NSFW Remix。`REUSE_CACHE_DIR`(=`synbai/video_hybrid/models_cache`)に同名があれば再利用。presence チェック出力 |
| 6 | Code | ComfyUI 起動（`--enable-cors-header "*"`）+ localhost.run（`*.lhr.life` strict regex / ANSI strip）+ `comfy_proc.wait()` ブロック |

**必要カスタムノード 17 パック（cell4 が git-clone、cnr_id/aux_id で全特定済み）**: `Kosinkadink/ComfyUI-VideoHelperSuite` / `kijai/ComfyUI-KJNodes` / `rgthree/rgthree-comfy`(← 不明2の Fast Groups Bypasser を解決) / `pythongosssss/ComfyUI-Custom-Scripts` / `TinyTerra/ComfyUI_tinyterraNodes`(ttN×55) / `yolain/ComfyUI-Easy-Use` / `M1kep/ComfyLiterals` / `scofano/comfy-audio-duration`(要ffmpeg) / **`yuvraj108c/ComfyUI-Whisper`(lipsync ASR)** / `Suzie1/ComfyUI_Comfyroll_CustomNodes` / `AlekPet/ComfyUI_Custom_Nodes_AlekPet`(DeepTranslator) / **`chflame163/ComfyUI_LayerStyle`(重依存=最も壊れやすい)** / `TenStrip/10S-Comfy-nodes`(LTXTiledSampler=3Pass、GLSL無し) / `kk8bit/kaytool` / `SKBv0/ComfyUI_SKBundle` / **`ciri/comfyui-model-downloader`(HF Downloaderノード=VLM GGUF 用、出力未接続)** / **`lihaoyun6/ComfyUI-llama-cpp_vlm`(非検閲VLM・要CUDAビルド)**。GLSLShader は本WFに無し（hybrid bridge のあれは別 TenStrip グラフ）。

**必要モデル 11 個（cell5 が `hf_hub_download`、★は実装時に repo 確定済み）**: **🔞Wan2.2 i2v high/low = NSFW(非検閲)に差し替え**（`WAN_NSFW_REMIX=True` 既定、`FX-FeiHou/wan2.2-Remix` の `NSFW/Wan2.2_Remix_NSFW_i2v_14b_high/low_lighting_fp8_e4m3fn_v3.0.safetensors`、各~14GB fp8、UNETLoader 互換。cell4 が WF の UNETLoader widget 847=high/846=low を Remix 名に自動書換。`False` で公式検閲版 `Comfy-Org/Wan_2.2_ComfyUI_Repackaged` に戻せる) + t2v lightx2v 4step **v1.1** high/low(`Comfy-Org/Wan_2.2_ComfyUI_Repackaged`) + wan_2.1_vae + umt5_xxl fp8(`Comfy-Org/Wan_2.1_ComfyUI_repackaged`) / gemma_3_12B_it_fp8_scaled(`Comfy-Org/ltx-2`) / **★10Eros_v1-fp8mixed_learned(29GB, `TenStrip/LTX2.3-10Eros`, checkpoint)** / **★ltx-2.3-22b-distilled-lora-fro90_ceil72(`TenStrip/LTX2.3_Distilled_Lora_1.1_Experiments`、Lightricks には無い)** / ltx-2.3-spatial-upscaler-x2-1.1(`Lightricks/LTX-2.3`, `latent_upscale_models/`) / LTX-2.3-OmniNFT-RL-Lora_bf16(`Kijai/LTX2.3_comfy`)。**VLM(4ファイル=35B active + 9B alternative)**: 参考WF は `llama_cpp_model_loader`×3 があり 35B(node 7858/7905) と 9B(node 7621) の両方を参照＝両方の GGUF を置かないと「不足モデル」が残る（bypass でも検出に出る）。35B=`Qwen3.6-35B-A3B-Uncensored.IQ4_NL.gguf`(~20GB)+`mmproj-...f16.gguf`(`LuffyTheFox/Qwen3.6-35B-A3B-Uncensored-Wasserstein-GGUF`)、9B=`Qwen3.5-9B-Q8_0.gguf`+`mmproj-BF16.gguf`(`unsloth/Qwen3.5-9B-GGUF`) → 全て `models/LLM/`。**dest は widget の値に一致**（9B は repo が dash `Qwen3.5-9B-Q8_0.gguf` だが widget は dot `Qwen3.5-9B.Q8_0.gguf` → dest は dot 名）。

**Hakase ノートの注意点:**
- **dest は widget の正確な相対パスに置く**: ローダー widget が `split_files/diffusion_models/...` 等のプレフィックス付きなので、`models/diffusion_models/split_files/diffusion_models/file`（OmniNFT は `models/loras/loras/...`）のように**二重ネストでも widget 文字列どおり**に配置しないとローダーが「missing」表示になる。clean path に置き換えない。
- **既存 hybrid bridge とは独立**: Drive=`synbai/ltx_hakase/`、ComfyUI=`/content/synbai_ltx_hakase/ComfyUI`、ログ=`/content/comfyui_hakase.log`。bundle 方式ではなく毎回 HEAD clone（探索用）。Z-Image/Video/HiDream/Hybrid と **8188 ポート排他**。
- **生成物は `--output-directory OUTPUT_BASE`(=`synbai/ltx_hakase/outputs/`) で Drive 永続化**: 未指定だと ComfyUI は VM の `{COMFY_DIR}/output/` に出して Drive から見えない（2026-06-11 「動画が見当たらない」で判明＝実は **`output/{YYYYMMDD}/` 日付サブフォルダ内に出ていた**）。cell6 launch に `--output-directory OUTPUT_BASE` を付与。VHS_VideoCombine prefix `%date:yyyyMMdd%/%date:hhmmss%_` なので `outputs/{日付}/{時刻}_*.mp4`。終端の保存ノード=8094(本編、音声接続時は無音 `__00001.mp4` と `__00001-audio.mp4` の2本)/8199(`Video Stichi Cmpare`=Source↔Result 比較)が ACTIVE で保存、8098 は Wan ガイドで save_output=False→`temp/`、780 SaveVideo と 8092 は BYPASS。`--output-directory` を外さない。
- **cell6 は ComfyUI を `start_new_session=True` で起動（Stop で ComfyUI を道連れにしない）**: これが無いと cell の Stop(SIGINT) が子プロセス ComfyUI に伝播して一緒に死に、port 8188 が Connection refused になる（2026-06-11 実証）。別セッション起動なら Stop してもセルだけ止まり ComfyUI はバックグラウンド継続（ファイル確認・再キューが可能）。`start_new_session=True` を外さない。
- **`llama-cpp_vllm`(VLM ランタイム) は JamePeng フォーク wheel 必須（abetlen 標準版で上書きしない）**: ノード `lihaoyun6/ComfyUI-llama-cpp_vlm` は `image_max_tokens` 等の拡張を持つ **JamePeng/llama-cpp-python** wheel が必要。標準 abetlen 版/ソースビルドだと実行時に `Llava15ChatHandler.__init__() got an unexpected keyword argument 'image_max_tokens'` で落ちる（2026-06-11 実機）。cell4 は Colab(Linux/cu128)の cp タグ wheel を明示 force-reinstall（`.../v0.3.35-cu128-Basic-linux-20260406/llama_cpp_python-0.3.35+cu128.basic-cp{XY}-cp{XY}-linux_x86_64.whl`、cp312 で HTTP200 確認）。pack の requirements.txt もマーカーで同 wheel を入れるので**それを abetlen/ソースビルドで上書きしてはいけない**。どうしても VLM が動かなければ UI で VLM Prompt グループを bypass して手書きプロンプトで LTX/Wan を先に確認（生成自体は VLM 無しでも回る＝VLM は日→英プロンプト自動生成の補助）。
- **`comfyui_layerstyle` が二番目のリスク**: SAM/Florence2/YOLO/transformers/API 等の重依存。cell4 が requirements を best-effort install。import 失敗時は LayerUtility ノード（PurgeVRAM/ImageScale 等）が赤になるためサマリで該当を提示。なお起動時の `guidedFilter` import 警告は opencv 二重 install 由来で**使用3ノード(PurgeVRAM/BooleanOperatorV2/ImageScaleByAspectRatio V2)には無害**（guidedFilter は未使用の MaskEdgeUltraDetail 系のみ）。消したい場合のみ cell1 `FIX_LAYERSTYLE_OPENCV=True`（opencv 系を opencv-contrib-python-headless に統一。既定 OFF＝生成経路への波及回避）。
- **ノード互換 先回り監査（2026-06-11、chat_handler 以外に enum 地雷なし）**: 参考WF の全 enum widget を最新ノードソースと照合済み。`llama_cpp_instruct_adv` の `'Empty - Nothing'`(=`preset_prompt` 有効値)・`'fixed'`(=seed の auto-added `control_after_generate`、INPUT_TYPES に無いのは正常＝ComfyUI 自動付与) は**正常＝書き換えない**。`LTXTiledSampler`(auto/first/tile_carrying)・`Apply Whisper`(large-v3-turbo/auto)・`ImageResizeKJv2`・`VHS_VideoCombine`(video/h264-mp4・yuv420p)・`DeepTranslatorTextNode`(GoogleTranslator [free]/japanese/english)・Comfyroll・easy-use・kaytool・skbundle すべて最新ソースで valid。憶測でこれらの widget を書き換えない。**実機で `Value not in list` が出るのは chat_handler のみ**（cell4 で対処済み）。
- **Whisper 実行時依存**: `Apply Whisper` は `openai-whisper`/`soundfile` が必要（cell4 extra-deps で `deep-translator` と共に明示 install）。モデル `large-v3-turbo` は**初回 Queue Prompt 時に ~1.6GB を `models/stt/whisper` へ自動DL**（事前DLはしない）。DeepTranslator は `deep-translator` + 実行時ネットワークで日→英翻訳。
- **lipsync 本家実装**: WF の `Apply Whisper`(音声タイミング) + `LTXVReferenceAudio`/`LTXVConcatAVLatent`(音声条件付け) が、hybrid bridge で未確認だった**音声駆動 lipsync 配線の本家**。ここの結線を読むのが Phase 2（口パク）の参考になる。
- **3Pass = `LTXTiledSampler`×2 + `SamplerCustomAdvanced` + `ManualSigmas`×2**（`10S-Comfy-nodes` 由来）。hybrid のっぺり問題の本家解（レンダリング時間ゼロ増で動きダイナミック化）。
- **VRAM**: 35B VLM(IQ4_NL ~20GB) + LTX 22B + Wan 14B×2 は A100 40GB でも同時常駐は厳しい。WF は使用後 `llama_cpp_unload_model`(6個) で VLM をアンロードする設計＝同時常駐は避けられる想定。ComfyUI 順次ロード任せで `--highvram` は付けない。
- **総DL ~75GB**: `REUSE_CACHE_DIR` で hybrid キャッシュの同名（wan系/gemma/umt5/OmniNFT 等）を `shutil.copy2` 再利用して削減。Colab session 寿命に注意（ブラウザ Colab + Drive 永続前提）。
- **setup の役割 = bridge への受け渡し（2026-06-11 強化）**: モデルを Drive `models_cache/` に永続DL→VM copy（cell4）、ComfyUI+18ノードを `ltx_hakase_bundle.tar.zst` に圧縮（cell5、`--exclude=ComfyUI/models`）→ Discord bridge がこれを復元。converter ノード `comfyui-workflow-to-api-converter-endpoint` を CUSTOM_NODES に追加（bridge の UI→API 変換に必須、bundle に含める）。cell6 が UI 起動（任意）。品質WFパッチ（音声passthrough/字幕抑制）は cell1 `AUDIO_PASSTHROUGH`/`SUPPRESS_SUBTITLES` 既定 True で適用。

### LTX2.3 V2V 検証ノート (`synbai_ltx_v2v_setup.ipynb`) — Route B（2026-07-02 確定版）

Hakase（画像+音声→動画、1-10s）の先にある**長尺 15s+ と V2V 音声付加**を検証するノート。**Route B = Wan2.2/DaSiWa で無音の自然な動きクリップを作る（既存スタック）→ LTX2.3 V2V で音/声を付加・延長する**。**生成は `_gen_ltx_v2v_setup.py`（真実のソース）→ ノート直編集しない。** RuneXX/LTX-2.3-Workflows の実 WF 7 本をネイティブ実行（リバースしない = Hakase と同じ教訓）。

| 項目 | 内容 |
|---|---|
| WF 7 本（HF 実在確認済み・パス完全一致） | `V2V_Foley_Add_Sound`（無音動画に音/SFX、低デノイズで動き保持）/ `V2V_Extend_Multi_long`（**525ノード・4セグ overlap 連結 = 長尺 15s+ の本命**）/ `V2V_Extend_base` / `V2V_Extend_lastframe` / `CustomAudio_ID-LoRA`（**参照音声で声駆動 + TalkVid-3K ID-LoRA = クリーン台詞の本命**）/ `V2V_JustTalk_lipsync`（SAM3 マスク口パク、プロンプト合成声=弱）/ `V2V_JustDubIt_lipdub`（IC-LoRA 多言語吹き替え） |
| UNET 3 バリアント | **distilled**（WF1-4,6 必須 23.5GB）/ **dev**（WF5 用 23.5GB、`INSTALL_UNET_DEV=True` 既定）/ **distilled-1.1**（WF7 用 25.2GB、`INSTALL_UNET_D11=False` 既定・lipdub IC-LoRA 連動）。全て `Kijai/LTX2.3_comfy` の `diffusion_models/` |
| モデル確定（2026-07-02、HF 実 API + WF widget 実測） | gemma fp8（Comfy-Org/ltx-2）/ text projection（**WF6 用に `text_encoders/VIDEO/LTX/LTX-2/` にも extra_dests 配置**）/ VAE は repo 実ファイル `_KJ なし` → **widget の `_KJ` 名にリネーム配置** / taeltx2_3 は **Kijai repo の vae/ から取得**（madebyollin/taehv は HF に無い=GitHub のみ）→ `vae/vae_approx/` + WF7 用 `vae/` 直下 / lipdub IC-LoRA は**専用 repo `Lightricks/LTX-2.3-22b-IC-LoRA-LipDub`** / MelBandRoFormer 重み=`Kijai/MelBandRoFormer_comfy` → **`diffusion_models/MelBandRoformer/`**（ローダーが diffusion_models を列挙）/ ~~vocoder~~ 削除（HF に無い・WF も参照しない） |
| WF パッチ（cell3、DL 後自動） | ① **widget の Windows `\` 区切りを `/` に正規化**（RuneXX WF は全て `LTXVideo\v2\...` 形式 → Linux で `Value not in list` になるため必須。実 WF 7 本で単体テスト済み・残ゼロ）② **WF6 の作者残骸 `ANIMATEDIFF\v3_sd15_adapter.ckpt`（LTX2LoraLoaderAdvanced、linked）を bypass(mode=4)**（実行時エラー源）③ **未導入パック由来ノードの自動 bypass**（`_BYPASS_TYPES`: `NormalizeAudioLoudness`=WanVideoWrapper 由来・WF2/3/4 の音声ライブパス上＝音量正規化 skip は無害 / `easy showAnything`=easy-use 由来・WF1/3/7 のデバッグ表示のみ。2026-07-02 構造監査で発見） |
| gated | **SAM3 重み（facebook/sam3、WF6 JustTalk 用）のみ gated** — HF アクセス承認 + Colab Secrets `HF_TOKEN`（cell2 が環境に設定）。他 6 WF は token 不要 |
| インフラ | Drive=`synbai/ltx_v2v/`、ComfyUI=`/content/synbai_ltx_v2v/ComfyUI`、port 8188 排他、A100 推奨。`REUSE_CACHE_DIRS` で hakase/hybrid の models_cache から同名再利用（gemma/VAE 等の再 DL 回避）。ノードパック 7（LTXVideo/KJNodes/VHS/rgthree/GGUF/**RMBG**（`1038lab/ComfyUI-RMBG`＝WF6 `SAM3Segment` の実提供パック。WF ノードの cnr_id=comfyui-rmbg で確定、旧候補 PozzettiAndrea 版は別実装で不使用）/**MelBandRoFormer**） |

**してはいけないこと（V2V）:**
- ノート直編集しない（`_gen_ltx_v2v_setup.py` を編集→再生成）。
- cell3 の **widget `\`→`/` 正規化パッチと ANIMATEDIFF 残骸 bypass を外さない**（外すと Linux で全ローダー `Value not in list` / WF6 実行時エラー）。
- VAE の dest リネーム（`_KJ` 名）と extra_dests（WF6 text projection / WF7 taeltx）を「クリーンなパスに統一」しない — **dest は WF widget 値が正**（Hakase と同じ原則）。
- `_reuse_lookup` は **repo_file の basename** で検索する（dest はリネーム済みのため。dest basename に戻すと hakase/hybrid キャッシュの再利用が効かなくなる）。
- **実機未検証（2026-07-02 時点）**: Colab A100 で cell1→5 → UI で Foley WF から順に検証が次の手順。RMBG の SAM3 重み DL（gated）と Extend_Multi（525ノード）が最大リスク。
- **WF7 JustDub は既定フラグ OFF**（`INSTALL_UNET_D11=False`）— 使う時だけ cell1 で ON にして cell4 再実行（distilled-1.1 UNET 25.2GB + lipdub IC-LoRA を DL）。

### 統合動画ノート（RunPod 版）(`synbai_video_unified_setup.ipynb` / `synbai_discord_bridge_video_unified.ipynb`) — 2026-07-22 新規

> **【2026-09-18】bot 側は廃止**: `synbai_discord_bridge_video_unified.ipynb` と生成器
> （`_gen_video_unified.py` / `_gen_video_unified_setup.py` / `_gen_video_mosaic.py`）は削除した。
> 残っているのは `synbai_video_unified_setup.ipynb` **だけ**で、**再生成はできない**（真実のソースが無い）＝
> 触るならノートを直接編集する。動画生成は `h3_server`（H3）に一本化した。
> 以下は **setup 資材・モデル配置・実機で踏んだ地雷の記録**として読む（bot・スラッシュ・長尺・
> モザイク・商品化パイプラインの記述は実体が無い）。

動画 3 系統（Wan 2.2 I2V Single/Chain/FLF + Hakase LTX 口パク + LTX V2V）を **1 つの ComfyUI（8188）に統合**した RunPod 専用ペア。**生成は `_gen_video_unified_setup.py` / `_gen_video_unified.py`（真実のソース）→ ノート直編集しない。** 骨格は Hakase ジェネレータの fork で、Hakase 由来コード（`generate_hakase_video` / `_patch_hakase_ui` / `_inject_inputs` / `_repair_and_assert_api` / `chat_turn` 等）は**関数単位 verbatim 維持**（ジェネレータ末尾で fork 元との完全一致を機械 assert）。

| 項目 | 設計 |
|---|---|
| 実行環境 | **RunPod 専用 Pod-3（A100 + network volume 250GB）**。`_compat_block.py`（COMPAT_SECRETS/COMPAT_DRIVE）流用のため Colab でも構造上は動くが運用は RunPod。既存 Pod-1/2（画像 bridge）とは Pod・volume・Drive tree・bot token すべて分離 |
| Drive tree | `synbai/video_unified/`（models_cache / outputs / workflows / audio_presets） |
| ComfyUI | `/content/synbai_video_unified/ComfyUI`、ログ `/content/comfyui_video_unified.log`、8188 排他 |
| bundle | **廃止**（RunPod 永続 volume 前提）。bridge cell2 は presence チェック（ComfyUI 不在なら setup 案内 raise）のみ |
| カスタムノード | union 22 パック + Manager（Hakase 18 + V2V 4。KJNodes/VHS/rgthree/GGUF は重複統合）。**union は常時 clone**（Wan の `UnetLoaderGGUF` が ComfyUI-GGUF 依存のため INSTALL フラグでゲートしない） |
| モデル | `MODELS`(Hakase) + `VLM_MODELS` + `MODELS_WAN`(7) + `MODELS_V2V`(13) を dest で dedupe（spatial upscaler は 1 エントリ化）。ユニーク合計 ~130GB。**配置は hardlink 優先（`os.link`、失敗時 copy2）**＝models_cache と ComfyUI/models の二重保持を回避。`_fetch`/`_reuse_lookup`/`_place_extras` は V2V 版を共通採用（basename 検索・extra_dests・リネーム dest 対応）。`REUSE_CACHE_DIRS` = ltx_hakase / ltx_v2v / video_studio / video_hybrid の各 models_cache |
| 系統フラグ | `INSTALL_WAN=True` / `INSTALL_V2V=True`（MODELS/WF のみゲート）+ 既存 `WAN_NSFW_REMIX` / `INSTALL_VLM` / `INSTALL_UNET_DEV` / `INSTALL_UNET_D11` |
| setup 新規安全策 | ①torch ガード（requirements から torch 系行を除外 install + 事後 `torch.cuda.is_available()` 検査 + snapshot 復元）②`kornia==0.6.12` pin（ComfyUI-LTXVideo 直後）③`numpy<2` pin（全パック後）④JamePeng llama-cpp wheel は**全パック処理後の最後に** force-reinstall ⑤volume 実書込テスト（df は MooseFS で当てにならない）⑥cell6 起動スモーク（一時起動→`/object_info` 必須ノード assert→terminate。bundle 作成の代替） |
| WF 実行層 | 2 レーン。レーン A（API dict）= Wan の `WF_A14B/WF_5B/WF_FLF`（scheduler 全て `simple`）+ `generate_video_discord`/`generate_chained_discord`/`generate_video_flf_discord`。**衝突回避リネームは `_submit_workflow_wan` / `_wait_for_completion_wan` の 2 関数のみ**（Hakase 同名関数を温存）。レーン B（UI→API 変換）= Hakase の `generate_hakase_video` / `dry_run_hakase` 一式 verbatim |
| Discord bot | Hakase C6 verbatim + `/single /chain /flf` + 長尺 `/longform /longform_stop` + 連結 `/compile_list /compile` ＝スラッシュ **19 個**（`/hakase /free /ref /learn /distill /chat_reset /model /set /reset /show /queue /cancel /single /chain /flf /longform /longform_stop /compile_list /compile`）。会話（`chat_turn`）は Hakase 専用のまま。`/queue /cancel /_reply_video/_drive_share_link` は Hakase 側を全系統共用（Wan の google.auth 版 `_drive_share_link` は捨てた）。`GROK_MODEL` 既定は **`grok-4.3`**（EU Pod で grok-4.5 が 403 のため。secrets.env `GROK_MODEL` で上書き可） |
| 長尺パイプライン（v1・2026-07-23 実装/実機検証済） | **`/longform image scene seconds audio`**＝シーンの自然文を会話 LLM（`_expand_scene_to_segments`→Grok/Hermes）が **4〜8 フェーズ JSON→決定的に N 本の段階プロンプト**へ展開（表情強度 0→1 の4段 `_LF_INTENSITY` を**全体位置基準**で注入＝前戯→絶頂の表情アーク。男性明示で futanari 防止）→ Wan A14B で N 本量産→**フレーム精度連結 `_concat_reencode`**（各2本目以降 `trim=start_frame=1`＝seam 1フレーム除去・50本超は階層連結）→ **効果音/BGM 上乗せ `_mux_audio_track`**（`-stream_loop -1 -t {動画長}` でループtrim・`-map 0:v:0 -map 1:a:0 -c:v copy`）。**per-seg try/except+1リトライ+スキップ継続+部分連結**、**manifest.json レジューム**（`{OUTPUT_BASE}/longform/{sid}/`、同 sid 再実行で ok をスキップ）、進捗 60秒/10% 間引き、`/longform_stop` で協調中断。返却は `itx.channel.send`/`_reply_video`（followup 15分失効回避）。**Wan-only（音声=効果音上乗せ）。Hakase 口パク混在は v1.5・未実装**。全て `WAN_LANE`/`WAN_COMMANDS`（append-only、C5_HK/C6_HK verbatim 非改変） |
| bridge cell2 強化 | pip `--no-cache-dir` + キャッシュ削除 + `typing_extensions>=4.14` + hot-reload ガード（画像 bridge の実機判例を移植）。`TI2V_5B_AVAILABLE` は copy 後の存在ベース判定 |
| V2V | **setup 資材のみ**（ノード + MODELS_V2V + RuneXX WF 7 本配置 + `\`→`/` 正規化 / `_BYPASS_TYPES` bypass パッチ）。bot 統合（`/foley /extend /v2v_audio /talk /dub`）は**実機 UI 検証（P-C1）通過後の後続作業** |

**実機検証ゲート**: P0 = Pod-3 + volume 作成 + e2e smoke PASS → P-A = `dry_run_hakase()` + `/hakase` E2E（既存 Hakase bridge と挙動一致）→ P-B = `/single /chain /flf` E2E + `/hakase` 回帰 → `COMFYUI_COMMIT` をハッシュピン → P-C1 = V2V WF を UI で手動 Queue（Foley → Extend_Multi → CustomAudio）。**旧 6 ノートの削除はこのゲート通過後**。

**実機進捗（2026-07-22〜23、Claude 遠隔自動実行）**: **P0 完了 + P-A/P-B の関数レベル E2E 全 PASS**。Pod-3 = `synbai-pod-3-video`（**現 ID `iik3yajkdint38`**、RTX PRO 6000 Blackwell 96GB $1.99/hr、EU-RO-1、volume `synbai-video` 265GB、現在停止中。初代 A100 Pod `imnar09qmgxseg` は stop 中に GPU を他ユーザーに取られ terminate 済み＝**A100 は stop すると失う**）。実績: ①setup 完走 + 起動スモーク PASS ②モデル **34/34 完備**（消滅した VLM 35B は `gdrive:synbai/ltx_hakase/models_cache/LLM` の Drive キャッシュから回収）③rclone.conf + secrets.env を Pod-2 から移送済み（`RCLONE_REMOTE=gdrive`＝動画は rayout Drive。ただし **DISCORD_BOT_TOKEN/CHANNEL_IDS は画像 bot のコピー＝動画用に要差し替え**）④sync 層実証（pull=WF/VLM 回収、push=outputs が cloud に反映）⑤**`dry_run_hakase()` PASS → 実生成 E2E 全系統 PASS**: generate_hakase_video 258s（native VLM 込み）/ wan single 370s / flf 291s / chain 2seg 584s。テスト出力は `gdrive:synbai/video_unified/outputs/`。**残タスク**: ①Discord bot 層（secrets.env の DISCORD_BOT_TOKEN を動画 bot に、DISCORD_CHANNEL_IDS を動画チャンネルに差し替え → bridge cell1〜6 Run All で bot 起動確認）② P-C1（V2V WF を UI 手動 Queue）③ `COMFYUI_COMMIT` ピン。ログは volume `/workspace/logs/`。

**してはいけないこと（統合動画）:**
- ノート直編集しない（`_gen_video_unified_setup.py` / `_gen_video_unified.py` を編集→再生成。末尾の compile + verbatim assert が通ること）
- **Colab/RunPod 両対応（2026-07-29）の設計を崩さない**: 単一ソースの `IS_COLAB` 分岐で両対応（フォーク禁止）。①**Colab=bundle 方式**（setup cell6 スモーク PASS 後に `video_unified_bundle.tar.zst` を Drive 作成〔`--exclude=ComfyUI/models` 等 + **`--exclude=ComfyUI/custom_nodes/ComfyUI-LatentSyncWrapper/checkpoints`**＝~6GB 排除・/av 初回に wrapper 自動 DL〕、bridge C2 が展開）/ **RunPod=presence チェック**（bundle 不使用）②bridge の core pin は `.git` 存在ガード付き（bundle は .git 除外＝skip が正常）③`ENABLE_HAKASE=False` で Wan-only 軽量セッション（VLM/V2V/基本 MODELS の copy 省略。**Colab かつ VRAM<39GB は自動 False**・`ENABLE_HAKASE_FORCE=True` で override）④idle 自動停止は Colab では `runtime.unassign()`（RunPod は runpodctl stop）⑤**bridge `MODELS_WAN` の lightx2v/SVI LoRA 4 エントリ（2026-07-29 バグ修正）を削らない**（無いと Colab で FAST/SVI が無言 FULL 退避）⑥cupy 自己修復（GIMM-VFI 依存・bridge C2）と numpy<2 再 pin（IS_COLAB ガード内）を外さない⑦RunPod bridge と Colab bridge の**同時起動禁止**（同一 bot token・排他運用）⑧**Colab 容量ゲート（2026-07-29 実機根治）を外さない**: `if IS_COLAB: INSTALL_V2V=False; INSTALL_VLM=False`（setup/bridge 両 cell1）。Colab はローカル 236GB + Drive 残量に全レーンの二重保持（Drive cache + /content 物理コピー）が入らず、実機で SEEDVR2 配置時 ENOSPC・Drive 残 36GB まで逼迫した。V2V は bot 未統合の UI 検証資材（~60GB）、VLM 35B は native モード専用（bridge 既定 VLM_BYPASS=True の高速経路では不要、~21GB）。RunPod はフル維持⑨**cupy は `cupy-cuda12x<14` に pin + 実 import 検査**（setup cell4 / bridge C2 とも）: Colab 同梱 cupy14 は numpy>=2 専用で numpy<2 pin と ABI 非互換（`numpy.core.multiarray failed to import` → GIMM-VFI 2 ノード MISS でスモーク FAIL、2026-07-29 実機）。find_spec は「入っているが壊れている」を検出できないため必ずサブプロセス実 import で検査し、NG なら `--force-reinstall --no-deps` で <14 を入れ直す。**Colab 実機実績（2026-07-29）**: setup 完走（G4=RTX PRO 6000 95GB・スモーク PASS・bundle 0.12GB 作成）、drive.mount は初回 OAuth 許可後は新 VM でもポップアップなしで通る
- **SageAttention（2026-07-29）は sm_80（A100）限定**: Blackwell(sm_120) は Linux wheel 不在+RTX PRO 6000 ソースビルド失敗が未解決（thu-ml/SageAttention#311）＝`_sage_ok()`（capability==(8,0) + import 可 + `SAGE_ATTENTION`）で **graceful skip を外さない**。ノード名は KJNodes の実登録名 **`PathchSageAttentionKJ`（"Pathch" タイポが正**＝正しい綴りに「修正」すると /prompt 400）。`--use-sage-attention` グローバルフラグは Wan で黒画面化する既知不具合＝使わない。`_sage_ok()=False` で WF dict が従来と完全一致（機械検証済み）
- **NSFW モーション LoRA 非対称配線（2026-07-31・実写級の動き根治）を崩さない**: ユーザー診断「動画がスムーズに作れない」の実体=①動き遅い(騎乗位~1Hz)②AIっぽい③破綻。根本原因=**素 Wan2.2 A14B に性行為モーションの prior が無い**（参考WF「SVI 2 PRO NSFW」がうちとほぼ同一構成で唯一の差が行為別 NSFW LoRA 層と判明）。**採用 LoRA=HF `UnifiedHorusRA/TheWan2.2I2V`**（token 不要・全 dim5120=A14B 検証済・high/low ペア・ComfyUI LoraLoaderModelOnly 互換）を 5 act（cowgirl=Assertive/back=Doggy/sex+climax=Missionary/cunni=K3NK/oral=Better_BlowJob）。**配線の核=非対称**（`_svi_wf` の 3 経路: 動きの軌道を作る段①〔非蒸留cfg3.5〕に強め `MOTION_LORA_STRENGTH_S1=1.0`、仕上げ段②③〔蒸留cfg1〕に弱め `S23=0.5`〔必ず S1 未満〕＝cfg1 下で強い motion LoRA は毎step高周波デルタで boiling/flicker/接合部沸き。挿入位置は SVI LoRA〔ls〕の後・ModelSamplingSD3〔msd3〕の前）。**act ゲート `_mot_lora_ok(act)`（high ファイル実在＋`MOTION_LORA_ENABLE`）が False なら挿入も pos/neg 書換も一切通さず現行 WF と byte 一致**（機械検証済み＝後方互換 assert の根拠。gate=false で ml ノード 0・pos/neg 不変）。gate 時のみ trigger を pos 先頭 prepend + `MOTION_LORA_SEAM_NEG` を neg 付加。**守ること**: ①S23 < S1 を保つ（flicker 抑制の核）②`_mot_lora_ok` の実在ゲートを外さない（未配置で byte 一致＝現行動作にフォールバック）③配置名は basename 一意 `motion_{act}_{high,low}.safetensors`（`_reuse_lookup` 整合）④DL は setup `MODELS_WAN`（`INSTALL_MOTION_LORA`）+ **bridge C2 self-heal**（models/loras に無ければ HF 直 DL→models_cache 永続+local。~4.5GB・setup がこの機能より前のセッションでも bridge 起動だけで揃う）⑤`_svi_wf(act=)` 呼び出しは `generate_svi_longform` が `_rec["act"]` を渡す⑥strength は A/B ノブ（S1 0.6/1.0/1.4 を実機スイープ）。**Colab/RunPod 実機未検証**（配線は byte 一致 + gate=true 挿入を机上検証済み、実生成 A/B が次）
- **FANZA 商品化パイプライン（2026-07-30・スラッシュ 24→28）の設計を崩さない**: 目的=FANZA 同人の短編詰合せ動画商品（1分×5-10シーン・無音・毎日量産）。①**モーション根治**: `/longform` に `motion`（auto 既定=行為で自動 soft→strong、`_act_to_motion`）+ `style`（auto/arc/**sustain**=同一行為持続・参考商品型、`_expand_single_act_to_segments`）を追加。motion≠normal は quality 自動 ON（/single と同ポリシー）。`MOTION_PRESETS` に `max`（5.0/6/3・明示選択のみ・480p実写限定）— **normal 値は不変・auto は max を選ばない**（平面イラスト×strong で latent 崩壊の実績）②**動画用自動追従モザイク**（真実のソース **`_gen_video_mosaic.py`** の `MOSAIC_LANE`、cell5 注入）: YOLO（`Pussy.pt`+`Penis.pt`、Drive `models_cache/ultralytics/bbox/`→bridge C2 が copytree+ultralytics pip 自己修復）全フレーム検出 → IoU 軌跡リンク+線形補間+端ホールド+15%拡大（`_temporal_fill`）→ **固定領域フォールバック**（下部中央帯を常時カバー=検出漏れ1フレームの審査NG防止）→ pixelate（FANZA 粗さ=長辺÷100 最低4px、strict=÷50）→ h264 再エンコード+音声再mux。`_mosaic_qc` が覆い漏れ疑いフレームを列挙（出荷前チェック）。**外部トラッカー(CSRT/contrib)は使わない**（headless 依存回避）③**順序の絶対制約 enhance→mosaic→加飾**（SeedVR2 はディテール復元=モザイクを剥がす。`run_product` が順序を固定）④**商品化**（PRODUCT_LANE・cell5）: `run_product`（画像→sustain 長尺→enhance→モザイク→QC→`_brand_video`〔drawtext は textfile= 方式=エスケープ地獄回避・Noto CJK 自動導入〕→sample/cover/meta.json〔ai_flag=true〕）+ `run_product_batch`（Drive `products/_queue/` の画像を古い順・1バッチ最大8本・失敗継続・done/ へ移動）+ `package_products`（pid 複数→詰合せ master）。スラッシュ `/mosaic /product /product_batch /package`。`_age_guard`（ロリ/JK/未成年等で生成前拒否）を外さない⑤中断は `/longform_stop` に集約（`_longform_cancel` の `prod_{pid}` キー登録 + `_product_cancel['batch']`）⑥YOLO モデルは gdrive/gdrive311 両方の `synbai/video_unified/models_cache/ultralytics/bbox/` に配置済み（unified_bridge からサーバーサイドコピー）。**実機未検証（2026-07-30 実装のみ）**: Phase 0 計測（strong A/B・SeedVR2 実測）と /product E2E が次の手順
- **`/enhance`（SeedVR2 品質スタック・2026-07-29）の設計を崩さない**: mode=quality は SeedVR2（`numz/ComfyUI-SeedVR2_VideoUpscaler` **tag v2.5.23 ピン**・モデルは `models/SEEDVR2/` に 7B fp8/3B fp8/vae、VRAM≥80GB で 7B 自動選択・batch は **4n+1 制約で 5 固定**・V3 schema ノードが core f6d30bc で登録されるかは実機未検証＝smoke は `_warn` 扱い）/ mode=fast は 4x-UltraSharp ESRGAN（core ノードのみ＝確実）。ノード I/O は IMAGE のみ＝fps は ffprobe 実測で VHS に渡し音声は ffmpeg 再 mux。**「AI 生成 720p を過剰シャープ化する傾向」の公式警告あり**＝初回は目視確認（結果メッセージに注意文言入り）。grain は任意 ffmpeg 後処理。`SVIQ_SCHEDULER="simple"` 定数は sgm_uniform A/B 用＝既定を変えるときは A/B 検証後
- **Hakase 由来 verbatim 関数を「改善」しない**（実機実績の保存が最優先。ジェネレータの verbatim assert を外さない・弱めない）
- bundle 機構を復活させない（RunPod 永続 volume が前提。Colab 常用に戻すなら bundle 再設計が必要＝別判断）
- **モデル配置は「RunPod=symlink / Colab=hardlink→copy2」の分岐（2026-07-22 実機根治）を崩さない**: RunPod network volume（MooseFS）の quota は**ハードリンクをパス毎に全長二重計上**する（du は inode 単位 137GB でも quota 計上 `du -sbl` は 266GB になり EDQUOT で全書込死。console でサイズ拡張しても解決しない＝quota 巻き戻りに見えるが実体はパス計上）。このため `_link_or_copy` は非 Colab で **dest→cache の symlink**（同一 volume なので読取速度同等）、Colab では従来どおり hardlink→copy2（symlink だと Drive FUSE 経由読みで 3-5 倍遅化）。copy2 単独にも hardlink 単独にも戻さない。**volume 拡張は Pod 稼働中に行い、直後に実書込テストで検証する**（コンソール表示は当てにならない）。なお EDQUOT でスクリプトが死ぬと **dest 側に partial ファイルが残り、以後の「exists && size>0」skip 判定をすり抜ける**（gemma 0.5GB 等 3 件を実機で修復）— 疑わしいときは cache と dest のサイズ突合をする
- setup 再実行時の apt ハングに注意: RunPod EU で `apt-get -qq update` が 20 分超無応答ハングする（2026-07-22 実機）。ffmpeg ブロックは `shutil.which("ffmpeg")` ガード + johnvansickle 静的バイナリのフォールバック付き（generator 反映済み）— このガードを外さない
- **Blackwell GPU（RTX PRO 系、compute cap 12.x）の torch cu128 自動昇格ガードを外さない（2026-07-23 実機根治）**: RunPod テンプレ（Pytorch 2.4.0/cu124）の torch は sm_120 カーネルを持たず、`torch.cuda.is_available()=True` のまま**実行時 `no kernel image is available` で全 CUDA 演算が死ぬ**＝既存 torch guard の is_available 検査もすり抜ける。setup/bridge の cell2 末尾に「サブプロセスで実 matmul 検査 → 失敗かつ `no kernel image` のときだけ cu128 へ `--upgrade`」ガードを実装済み（バージョン指定なし `pip install torch --index-url cu128` は **already satisfied で no-op になる**ため必ず `--upgrade`）。torch 2.11.0+cu128 で RTX PRO 6000 実機生成 PASS。**⚠️ Pod-1/Pod-2（画像 bridge）も RTX PRO 4000 Blackwell 上で cu124 のまま＝migration 以降の画像生成は同じ地雷を踏んでいる可能性大**（07-08 の生成確認は旧 GPU 時代・以後は bot 起動確認のみ）— 画像 bridge 側にも同ガードの移植が必要
- gemma fp8 等の大物は**サイズを HF の実サイズと突合してから信用する**: 旧 V2V 遺産の gemma は 0.5GB 切詰め破損しており（12,683,575,296 vs 正 13,205,434,827）、`exists && size>0` の skip 判定を通過して実行時に `shape [15360,3840] invalid for input of size N` で発覚した。HEAD リクエストの `x-linked-size` で突合できる
- setup の torch ガード / `kornia==0.6.12` pin / `numpy<2` pin / JamePeng wheel 最後尾 / 起動スモークの `/object_info` assert を外さない（23 パック一括 install は torch CUDA 汚染事故の発生条件を最も強く満たす）
- **/single の追従・動き改修 3 点（2026-07-27）を崩さない**: ユーザー報告「動きが少ない・追従しない」の根治（真因= FAST cfg1 蒸留の既知仕様 + 日本語 prompt の素通し）。①**プロンプト自動英語化 `_translate_motion_prompt(prompt, channel_id)`**（WAN_LANE）＝非 ASCII のときだけ `_resolve_llm`+`_strip_thinking`（C6_HK 由来・実行時グローバル解決）で英語・動作/カメラ中心に変換。出力検証（非空・500字・ASCII率90%+）で拒否文を弾き**原文フォールバック**。`/single /chain /flf` の defer 直後に適用し変換後 prompt を開始メッセージに表示する（可視化を外さない）。/longform・chat は既に LLM 整形済み＝二重変換しない ②**motion ノブ `MOTION_PRESETS`**（soft=cfg3.0/s1_end3/latents1・normal=従来定数と同値・strong=cfg4.5/s1_end5/latents2）を `_svi_wf(motion=)`/`generate_svi_longform(motion=)` の**末尾 keyword** で伝播（既存呼び出しは位置引数＝末尾追加以外はシグネチャを変えない）。`sampler_q.end_at_step` と `sampler_high.start_at_step` は**必ず同値**（`_mp["s1_end"]`）。normal が従来定数と byte 同一である後方互換 assert（新旧 dict 一致）を検証済み＝プリセット値変更時も normal は触らない ③**/single の quality 既定 ON**（`quality: bool = True`）+ motion≠normal かつ quality:false は **quality 自動 ON**（FAST では motion が no-op になる silent 事故防止）。FAST に戻したいときは `quality:false` 明示（describe に明記済み）。
- **bridge C2 の依存自己修復ガード 3 点（2026-07-26 実機根治）を外さない**: pod stop/start でコンテナディスクの pip 修正が全て消えるため、bridge cell2 が毎起動で自己修復する設計。①**ComfyUI core ピン**＝旧 `_run(["git","-C",COMFY_DIR,"pull","--ff-only"])` は **detached HEAD の f6d30bc を master 最新へ fast-forward** して `interleaved_freqs_cis` 削除→ComfyUI-LTXVideo import 死を毎 Restart で再発させていた（07-26 実機で 806e092 へドリフト確認）→「rev-parse で f6d30bc 確認→違えば checkout f6d30bc」に置換済み（カスタムノードの pull は温存）。core への素の git pull に戻さない ②**Foley 依存自己修復**＝`audiotools` 不在なら descript-audiotools/descript-audio-codec を pip（/av /foley の必須依存）③**transformers shim 自己修復**＝`find_pruneable_heads_and_indices` import 失敗なら pytorch_utils.py へ追記（transformers 5.x で削除・Foley synchformer が必要）。kornia==0.6.12 再pin・torch cu128 昇格は既存ガード。**注意: カーネル内 `import kornia` 等でディスク状態を診断しない**（sys.modules キャッシュで古い版が見える＝必ずサブプロセスで確認）。ComfyUI の停止は queue 空確認→SIGTERM（killpg）のみ＝SIGKILL 禁止（GPU リーク）
- Wan WF の scheduler に `unipc` を使わない（`simple` 固定）。Wan レーンのリネームは `_submit_workflow_wan` / `_wait_for_completion_wan` の 2 つだけ＝これ以外の Wan 関数改変をしない
- setup↔bridge の cell1 共有設定（PROJECT_DIR / COMFY_DIR / MODELS_* / フラグ群）を片方だけ変えない
- 実機検証ゲート通過前に旧 6 ノートを削除しない / `COMFYUI_COMMIT` をピンしない
- **fps 是正（2026-07-23 実機確認済）を戻さない**: Wan 2.2 A14B/FLF はネイティブ **16fps**、TI2V-5B は 24fps（`NATIVE_FPS` 定数）。従来 `_duration_to_frames` が 16 基準なのに VHS `frame_rate` を 24 固定で書き出していたため「5秒指定→実3.375秒・モーション1.5倍速」だった。`generate_video_discord`/`_flf` は実行時に `video_combine.frame_rate = NATIVE_FPS[model]` を注入し、`_duration_to_frames(sec, native_fps)`・`_stitch_videos(..., fps=NATIVE_FPS[model])`（seam `inpoint=1/fps`）も fps 連動。**VHS を 24 固定に戻さない・`_duration_to_frames` の 16 ハードコードに戻さない**（実機で 5.06s・16fps に是正済）。テンプレの `frame_rate:24` はランタイム注入で上書きされる（A14B/5B の video_combine 行が同一で個別 Edit 不可のため注入方式が正）
- **長尺 `/longform` v1（2026-07-23 実機検証済）の設計を崩さない**: ①連結は `_concat_reencode`（`trim=start_frame=1` でフレーム精度 seam 除去・50本超は階層連結）＝`_stitch_videos` の `-c copy`+inpoint はキーフレームスナップで1フレーム精度が出ないため長尺は再エンコード必須。`-c copy` demuxer に戻さない ②`_mux_audio_track` は `-shortest` でなく `-t {動画長}` 明示 trim（`-c:v copy` で `-shortest` 不安定）③`generate_longform` の per-seg try/except+リトライ+スキップ継続+部分連結、manifest レジューム（同 sid で ok スキップ）、`/tmp` 都度掃除を外さない ④`_expand_phases_to_prompts` の強度は**全体位置 global t=g/(N-1) 基準**（各フェーズ先頭で 0 リセットしない＝絶頂フェーズが subtle にならない）・N≤フェーズ数はアーク等間隔サンプリング（末尾=絶頂を必ず含む・truncate しない）⑤返却は `itx.channel.send`/`_reply_video`（followup トークン ~15分失効のため interaction 経由で返さない）⑥全て `WAN_LANE`/`WAN_COMMANDS` に append（C5_HK/C6_HK verbatim 非改変）。**Hakase 口パク混在（v1.5）は未実装＝解像度/fps/音声正規化＋concat filter 再エンコードが必要**。**既知の運用注意**: 各セグメントで ComfyUI がモデルを毎回再ロードし 1本 ~7-8分＝30分動画(360本)は当初見積り30hより延びる(~45h)。モデル常駐化の最適化は将来課題（v1 は正しさ優先）
- **アーク連動 喘ぎ声トラック自動生成 `_build_arc_audio`（2026-07-24 実装・実機未検証）を崩さない**: `/longform` で audio 未添付時、`_mux_audio_track` の「1本ループ」ではなく **声パック（行為別命名の音声素材）を強度4段に分類→動画のアーク(前戯→絶頂)に沿って並べ、後半(35%〜)にバックピストン効果音を amix で重ねた"全長トラック"を自動生成**して mux する。実装: `_find_voice_pack_dir`（AUDIO_PRESETS_DIR 直下で wav 最多の非「効果音/ピストン」サブフォルダを声パックとみなす＝パック名非依存）/ `_find_sfx_dir`（名前に「ピストン/効果音」を含むフォルダ）/ `_classify_voice_level`（`吐息/極小/キス→0` `小/中/フェラ→1` `大/激しめ/イマラチオ→2` `オホ声/絶頂/中出し/特大/3P/凌辱→3`、未知命名は1）/ `_norm_audio`（44100/stereo/pcm_s16le 正規化＝distinct サンプルを1回だけ・concat/amix 均一化）/ 声は「正規化済み+無音(息継ぎ0.18s)」を `-c copy` concat→`-t {動画長}` trim / ピストンは `-stream_loop -1` + `adelay`(35%地点) + `volume=0.5` を `amix=duration=first:normalize=0` で重ね。**素材が無ければ None→無音で継続（graceful）**。明示 audio 添付時は従来どおり単一ループ（アーク不使用）。**声パックは `AUDIO_PRESETS_DIR/<声パック>/` にサブフォルダで置く**（三上さつきパック=63トラック行為別・`【効果音】バックピストン`=7本を配置済み）。日本語/空白/絵文字を含むパス問題は「distinct サンプルを ASCII 名 `arc_norm/nNNNN.wav` に正規化してから concat list に載せる」ことで回避＝この正規化キャッシュ方式を「元パスを直接 concat」に戻さない。`_classify_voice_level` のキーワードはこのパック命名前提だが未知命名は level1 に degrade する
- **既定解像度 720p 化（2026-07-24・実機未検証）**: `/single /chain /flf /longform` と生成関数（`generate_video_discord`/`_chained`/`_flf`/`generate_longform`）の既定 `resolution` を `832x480`→**`1280x720`**（ユーザー「高画質にしたい」）。`RESOLUTIONS.get(resolution, (832,480))` の無効値フォールバック 480 は安全用に据置。720p は生成が ~2倍遅い（96GB VRAM は余裕）＝長尺は時間が跳ねるので、速度優先なら都度 `resolution:832x480` を指定。両解像度とも `RESOLUTIONS` に定義済み・切替可
- **FAST モード＝4step 蒸留 LoRA 高速化（2026-07-24 実装・実機未検証）を崩さない**: 律速は「14B×20step×cfg6.0 の二段MoE＝40 UNET eval」＝**GPU変更でなく step 削減が本命**。setup の `MODELS_WAN` に i2v lightx2v 4step LoRA（`Comfy-Org/Wan_2.2_ComfyUI_Repackaged` の `wan2.2_i2v_lightx2v_4steps_lora_v1_{high,low}_noise.safetensors`・各1.23GB・dest `loras/`・T2V版とは別物）を追加。bridge cell5 に **`_wan_wf_variant(model, fast)`**（deepcopy に `unet_{high,low}`→`LoraLoaderModelOnly`(strength1.0)→`ModelSamplingSD3`(shift=`WAN_FAST_SHIFT`=5.0) を挿入し `sampler_{high,low}.model` を張替え、steps 20→`WAN_FAST_STEPS`=4〔high 0-2/low 2-4〕・cfg 6.0→`WAN_FAST_CFG`=1.0）+ **`_wan_fast_ok()`**（LoRA 2本が `models/loras` に実在するときだけ FAST・未DLは自動 FULL）。`generate_video_discord`/`_flf`/`_chained`/`generate_longform` と `/single /chain /flf /longform` に `fast`（既定 True＝`WAN_FAST_MODE`）を伝播。**GGUF+LoRA は city96 experimental＝本プロジェクトGGUF側の実績無し**＝品質NG時は `/single fast:false` で FULL(20step) に即退避（`_wan_fast_ok` 自動 fallback もある）。効果=40→4 eval で ~5-8倍、720p でも現480p/20stepより速い見込み。**`_wan_fast_ok` ゲート/FASTトグル/ModelSamplingSD3 の挿入順(LoRA→MSD3)を外さない。cfg=1 で negative は inert（蒸留仕様）＝想定内。5B は FAST 対象外（素通し）**
- **行為連動音声 `_build_scene_audio`（2026-07-24 実装・実機未検証）を崩さない**: `_build_arc_audio`（time-ramp・非改変）に加え、**行為(action)に応じて声カテゴリ＋ピストン有無を選ぶ**別経路。`_act_category`（声トラック名→`kiss/oral/oral_hard/breath/moan/climax`）+ `_ACT_AUDIO`（シーン行為→{使う声カテゴリ, piston 有無}: foreplay/oral/cunnilingus=ピストン無し、sex/back/cowgirl/climax=ピストン有り）+ `_detect_act`（英/日プロンプト→行為、未検出は `_ACT_FALLBACK="sex"`）。`_build_scene_audio(total, out, act_plan)` の `act_plan` は **str(単一シーン=定常)** or **list[str](区間別)**＝各区間で act の声カテゴリから並べ、**ピストンは挿入/バック/絶頂の区間だけ区間整合トラックで amix**（time-ramp の「冒頭キス→末尾絶頂」弱点を解消）。**longform**: `_expand_phases_to_prompts` が `(prompts, seg_acts)` の2値返しに（`_expand_scene_to_segments` も透過的に2値）、`generate_longform` は manifest record に `act` を保存し concat 後 `_ok_acts` が全て揃えば `_build_scene_audio(_ok_acts)`、揃わなければ従来 time-ramp（後方互換）。**単一シーン**: `_apply_scene_audio_to_video(video, act_plan, out, audio_file)` を `/single`(単一act)/`/chain`(act list)/`/flf`(単一act) ハンドラが生成後に呼ぶ（生成関数は汚さない）。audio 添付時は添付ループ優先、素材無→無音 graceful。「バックだけ5秒」→ `_detect_act="back"`→moan+ピストン定常が全長に乗る。**`_build_arc_audio` を改変しない・act_plan 無し経路の time-ramp を壊さない・`_ok_acts` を concat と同じ idx 順で作る・生成関数に音声mux を混ぜない（ハンドラ側でやる）**
- **クリップ連結 `/compile`（いろんなシチュを1本に、2026-07-24 実装・実機未検証）を崩さない**: `/single /chain /flf` が生成後に `_record_clip(cid, path, label, act)` で**直近クリップをチャンネル別に登録**（`_recent_clips_by_channel`・揮発・直近30本、返却済み＝行為連動音声付きの `_out` パスを記録）。**`/compile_list`** で番号付き一覧、**`/compile pick:"1,3,5"`** で番号＝連結順に選び **`_compile_clips`**（各クリップを共通 WxH/fps/音声44100stereo aac に正規化 scale+pad+setsar+fps → `concat` filter `v=1:a=1` でハードカット再エンコード。**各クリップの既存音声を保持**＝Part B の行為連動音声がそのまま乗る／音声無しクリップは anullsrc 無音補填）で 1 本に。解像度混在も正規化で吸収（既定=1本目に合わせる、`resolution` で指定可）。`audio` 添付時は連結後に `_mux_audio_track` で全長ループ差し替え。出力 `OUTPUT_BASE/compiled/`。**`_record_clip` の記録は返却パス（音声付き `_out`）にする・`_compile_clips` の a/v 正規化（音声保持＋無音補填）を崩さない・pick は番号カンマ区切りで連結順＝順序を保つ・選択上限20**。スラッシュ計 **17→19**（`/compile_list /compile` 追加。verbatim assert の `_expected` も 19 に同期）

### アップスケール専用ノート (`synbai_upscale.ipynb`) — ESRGAN バッチ（2026-07-10）

生成済み画像を出品前に高解像度化する **アップスケール専用** バッチノート。顔LoRA学習ノートと同じ「入力フォルダに画像を置く → セルを回す → 出力フォルダに出る」方式。**ComfyUI サーバーを立てず**、`spandrel`（ComfyUI 自身が ESRGAN 系モデルのロードに使うライブラリ）でモデルを直接ロードし、セル内でタイル処理（feather ブレンド）する。**Discord bot も UI トンネルも無し**。**生成は `_gen_upscale.py`（真実のソース）→ ノート直編集しない。** Colab/RunPod 両対応（`_compat_block.py` 踏襲）。

| # | 種類 | 役割 |
|---|---|---|
| 0 | Markdown | タイトル・使い方（`input/` に画像→cell1〜4→`output/`）・特徴 |
| 1 | Markdown | モデル一覧表 + パラメータ説明 |
| 2 | Code | **設定**（`COMPAT_SECRETS` 前置）: `DRIVE_KIND`/`PROJECT_DIR="synbai/upscale"`/`INPUT_DIR`/`OUTPUT_DIR`/`MODELS_CACHE`/`MODELS_LOCAL`/`REUSE_CACHE_DIRS`。`UPSCALE_MODELS`（`_fetch` 互換 dict: key/repo_id/repo_file/dest/enabled）+ `UPSCALE_MODELS_BY_KEY`。`SELECTED_MODEL`（既定 `4x-UltraSharp`）。`TARGET_LONG_EDGE`（0=倍率のまま/N>0 で長辺 N へ lanczos 縮小）/`TILE_SIZE`(512)/`TILE_OVERLAP`(32)/`OUTPUT_FORMAT`(png/jpg)/`JPG_QUALITY`/`OVERWRITE`(冪等)/`USE_FP16` |
| 3 | Code | GPU確認（8GB+ でOK・CPU も可）+ `COMPAT_DRIVE`（Colab mount / RunPod rclone）+ `os.makedirs`(input/output/caches) + **入力画像枚数レポート**（0 枚なら案内） |
| 4 | Code | `pip install spandrel pillow tqdm` + `_fetch`/`_reuse_lookup` Drive-cache DL（`hf_hub_download`→`models_cache`→`MODELS_LOCAL`、`uwg/upscaler` 等）+ presence チェック + RunPod `rclone copy models_cache`（`--ignore-existing`）push |
| 5 | Code | **バッチ実行**: `ModelLoader().load_from_file` → `ImageModelDescriptor` assert → `_upscale`（`TILE_SIZE` タイル分割 + `_feather` オーバーラップブレンド、`USE_FP16` は `torch.autocast`）→ `input/` 全画像ループ（1枚ずつ try/except・冪等 skip・`_x{scale}` 命名）→ 任意 `_lanczos_fit` 縮小 → 保存 → RunPod `rclone copy output`（`--update`）push でスマホ Drive へ反映 |

**モデル（cell2 `UPSCALE_MODELS`、HF 実在確認済み 2026-07-10）**: `4x-UltraSharp`（既定、`uwg/upscaler::ESRGAN/4x-UltraSharp.pth`）/ `4x_NMKD-Siax_200k`（実写向き、同 repo）/ `4x_foolhardy_Remacri`（既定 OFF、`creaoy/upscaler`）。dest は `MODELS_LOCAL` 直下のフラット `.pth` 名（ComfyUI 非依存）。`SELECTED_MODEL` を書き換えて cell4→5 再実行で切替（DL 済みは再取得なし）。

**してはいけないこと（アップスケール）:**
- ノート直編集しない（`_gen_upscale.py` を編集→再生成、末尾 `ast.parse` 検証が通ること）。
- ComfyUI サーバーを立てる方式に作り替えない（純 ESRGAN に不要。`spandrel` 直ロード + 自前タイラーが本設計）。生成系アップスケール（SUPIR 等）が要るなら別ノートで追加する。
- `spandrel` の対象は **ESRGAN 系の画像→画像モデルのみ**（`isinstance(model, ImageModelDescriptor)` assert を外さない）。拡散モデル等は非対応。
- `_fetch`/`_reuse_lookup` の Drive-cache パターン（`hf_hub_download`→`models_cache`→ローカル copy + presence チェック）を崩さない。`_reuse_lookup` は `repo_file` の basename で検索する（LTX V2V と同原則）。
- `COMPAT_SECRETS`/`COMPAT_DRIVE` は `_compat_block.py` を import して埋め込む（テキストを手で複製しない）。cell3 の RunPod rclone push（models_cache / output）と `if not IS_COLAB` ガードを外さない。
- タイル処理（`_upscale` の feather ブレンド + `torch.cuda.empty_cache()`）を「全体一括推論」に戻さない（大画像で OOM する）。
- **実機未検証（2026-07-10 時点）**: Colab/RunPod で `input/` に画像を置いて cell1→4 実行 → `output/` に `_x4` 生成 → 冪等 skip → RunPod は Drive 反映、を確認するのが次の手順。

### MiniMax H3 Studio（専用スタンドアロンノート・新規 2026-08-04）

> **【2026-09-18】bot 側は廃止**: `synbai_discord_bridge_minimax_h3.ipynb` と生成器
> （`_gen_minimax_h3.py` / `_gen_minimax_h3_setup.py` / `_h3_chat_lane.py`）は削除した。
> 残るのは `synbai_minimax_h3_setup.ipynb` のみ（**再生成不可**）。H3 の運用は
> **ローカル GPU + `h3_server` + Android アプリ**に移っている（下の 2 節）。
> ここは **モデル・ライセンス・プロンプト書式・参照スロットの仕様**の記録として読む。
> とくに「参照キーはドット付き `ref_images.ref_image_0` が正」「台詞は公式書式」
> 「プロンプトは英訳してから構造化する」は **h3_server でも現役**。

MiniMax H3（Hailuo 3.0、2026-08-03 オープンウェイト、ComfyUI Day-0 PR #15224）= omni-modal 動画モデル（text/image/video/audio → **native ステレオ音声つき動画**、r2v で顔・動き・声を同時転写）。**必要 ComfyUI ≥ 0.30.0**（現行 unified core `f6d30bc` 非互換）＋32B テキストエンコーダで重いため、**既存 unified 動画スタックとは完全隔離した専用ノート＋専用Pod**で運用（ユーザー決定: ①専用新ノート ②Reference-to-Video 主軸 ③NSFW適性は組んでから実機判断）。詳細・確定事実・してはいけないことは `.claude/plans/gentle-zooming-sunrise.md`（承認プラン）とメモリ `project_minimax_h3.md` を参照。

- **真実のソース（ipynb 直編集禁止）**: `_gen_minimax_h3_setup.py` → `synbai_minimax_h3_setup.ipynb`（7セル）/ `_gen_minimax_h3.py` → `synbai_discord_bridge_minimax_h3.ipynb`（6セル）。**setup は実機スモーク PASS（2026-08-05 Colab RTX PRO 6000 96GB "G4"＝PR #15224 ノード全登録を実証）・生成 E2E は未実施**。実機で直した 2 バグ（Heretic TE 実ファイル名は `qwen3vl_32b_h3_ultra...`＝`minimax_` 無し / 参照スロットは autogrow prefix 展開 `ref_image_0..8` で解決）と、コミュニティ実証反映（camera=fixed 既定＋`_H3_FIXED_CAMERA_CLAUSE`・`/h3ref` 性器参照画像ガイド・**Colab L4 24GB offload 経路**〔15s ~720p 完走報告〕・Colab で Heretic stall 時は `INSTALL_H3_HERETIC=False` で stock TE に切替可〔ゲートは `IS_COLAB and INSTALL_H3_HERETIC` 条件〕）は両ジェネレータ反映・再生成・検証済（2026-08-06）。流用: `_compat_block.py`（COMPAT_SECRETS/COMPAT_DRIVE）・`_gen_video_unified_setup.py`/`_gen_video_unified.py`（雛形・Blackwell ガード・watchdog）・`_gen_video_mosaic.py` の `MOSAIC_LANE`（読み取り流用のみ）。Drive=`synbai/minimax_h3/`、ComfyUI=`/content/synbai_minimax_h3/ComfyUI`、bundle=`minimax_h3_bundle.tar.zst`、port 8188。
- **モデル（HF `Comfy-Org/MiniMax-H3` 非gated）**: r2v/fl2va diffusion `pruned_int8_convrot`(各21GB) + **decensored TE 既定 `ethanfel/Qwen3-VL-32B-Ultra-Heretic-MiniMax-H3`**(26.4GB、拒否4/100 vs 純正99/100)＋純正 fallback(`_h3_pick_te()` 存在ベース) + video/audio VAE。**拒否ゲートは TE のみ、diffusion に安全分類器なし**。NSFW 既定 ~54GB＝Blackwell 96GB / A100 80GB 両対応（GPU非依存、NVFP4 は Blackwell 専用だが Heretic-int8 使用で回避）。
- **r2v = `WF_H3_R2V` 手書き API dict（Lane A・変換器不要）**: 核 `MiniMaxH3ReferenceToVideo(136)`、`CLIPLoader type="minimax"`、sampler `res_multistep`/scheduler `simple`/steps20/denoise1、**`BasicGuider`（cfg・negative なし＝蒸留ガイダンスフリー）**、dual VAE decode（video `VAEDecode`+audio `VAEDecodeAudio`）→`CreateVideo`(fps24)→`SaveVideo`。既定 768p/24fps、`_h3_length(sec)=n+(5-n%17)%17`（5s→124）、~15s。i2v/t2v は `MiniMaxH3ImageToVideo`(fl2va)。
- **★★参照スロットの API 形式＝フラット展開名を直置き（2026-08-08 に ComfyUI ソースで確定。下の「ネスト dict」記述は誤りだったので破棄）**: `io.Autogrow.TemplatePrefix` は **`ref_image_0..8` を個別の optional 入力として `INPUT_TYPES` に登録**し、実行時に `build_nested_inputs()` が `dynamic_paths` を見て `execute(ref_images={名前: tensor})` の dict に組み立て直す。したがって API prompt には **`node136.inputs` 直下にフラット名で `"ref_image_0": ["200", 0]`** と置くのが正。**グループ名 `"ref_images"` を置くと `INPUT_TYPES` に無いキーなので ComfyUI が黙って捨て、`ref_images=None` のまま生成される**＝**エラーは出ないのに参照画像が完全に無視され、プロンプトだけ効いた別物の動画が出る**（2026-08-07/08 の実機症状の真因。08-07 の「生成が通った」は“動画が出た”だけで参照が効いた検証にはなっていなかった）。`ref_videos`/`ref_video_audios`/`ref_audios` も同じくフラット名（`ref_video_0` / `ref_video_audio_0` / `ref_audio_0`）。`_h3_ref_slot_names()` は **`/object_info` に実在するフラットキーを完全一致で拾う**のを最優先にする（`ref_video_audio_N` が `ref_video_` に前方一致で混ざるため `re.fullmatch` 必須）。`dry_run_h3()` に **`ref_keys_sent` / `ref_group_keys_leaked` / `ref_keys_not_in_schema`** を追加＝送ったキーがスキーマに実在するかを submit 前に検査する（この検査が無かったせいで silent 無視を 2 回見逃した）。
- ~~**参照スロットの API 形式＝ネスト dict（2026-08-07）**~~（**誤り・上の行が正**）: node136 の参照入力は Autogrow（`io.Autogrow.Input("ref_images", template=TemplatePrefix(prefix="ref_image_", min=0, max=9))` 他）で、**API prompt では「グループ名 → {展開名: link}」のネスト dict**を渡す＝`"ref_images": {"ref_image_0": ["200", 0]}`。`execute(cls, ..., ref_images=None, ...)` が `(ref_images or {}).values()` で受けるため、**フラットな `ref_image_0` を node136.inputs 直下に置くと `TypeError: execute() got an unexpected keyword argument 'ref_image_0'` で実行時に落ちる**（08-05 の「実キーは prefix 展開のフラット名」という記録は誤り＝この行が正）。`ref_videos`/`ref_video_audios`/`ref_audios` も同形式。`_h3_ref_slot_names()` の prefix 展開（`ref_image_0..8`）は**ネスト dict のキー生成用として維持**。`dry_run_h3()` に自己検査 `ref_images_nested_ok` / `flat_ref_keys_leaked` を追加済み。
- **参照ロール = 型付きスロット + プロンプトタグ `<Picture N>/<Video N>/<Audio N>`**（接続順、自然文で顔/動き/声/カメラを明示）。テンプレは LoadImage 2枚のみ＝LoadVideo/LoadAudio は自前追加。**ランタイム未確定（ref スロット名/video-loader/CreateVideo widget/SaveVideo arg/TE名）は `/object_info` ゲートで吸収**（`_build_h3_r2v_wf`/`_h3_ref_slot_names`/`_h3_video_loader`/`_h3_fill_missing_widgets`）＝顔画像+prompt+native音声は常に動作、motion動画/voice音声は検証成功時のみ点灯(graceful skip)。**`dry_run_h3()`＝submit 前の第一ゲート**。
- **スラッシュ8個**: `/h3ref`(主軸: 顔画像1-9+任意motion動画+任意voice音声+prompt+seconds+seed+resolution) / `/h3`(i2v) / `/h3t2v` / **`/h3long`(長尺・クリップ連結) / `/h3long_stop`** / `/queue` / `/cancel` / `/idle`。
- **★長尺（クリップ連結）＋ INT4 化（2026-08-09 実装・実機未検証）**: 1 本 15 秒の壁を破り FANZA の「1分×5-10シーン」に届かせる。①**`NikoDemon80/ComfyUI-H3-Motion-Context`**（GPL-3.0・pip 依存ゼロ・追加モデル 0）を `H3_CHAIN=True` で clone。前クリップの末尾を「参照」ではなく**そのクリップ自身の時間軸に載った続き**としてピン留めするので継ぎ目で動きが 0 に戻らず音も切れない（`audio_mode="timeline"` で相関 0.95+／`"ref"` は 0.45 でクリック音）。ノードは 4 種（`MiniMaxH3MotionContext` / `Trim` / `SaveLatent` / `LoadLatent`）。**対応は `MiniMaxH3ImageToVideo`(=/h3) と t2v で r2v は非対応**。②**配線**（cell4 `_h3_apply_chain`、id は LoRA=300/cache=320/Turbo=330 に続く **340 番台**）: `136:0(cond)`+`136:1(latent)`+`350/351`(末尾クリップを 1 回ロードして IMAGE と AUDIO の両方を取る)+`342 LoadLatent(prev)` → `340` → `126.conditioning=[340,0]` / `341 Trim(images=122, audio=121, trim_frames=[340,1])` → `130 CreateVideo` / `331 SaveLatent(clip k)`。**`chain=None`（1本目）なら WF は現行と 1 バイトも変わらない**（後方互換 assert + 単体テストで担保）。③**長尺本体 `generate_h3_longform`**（設計は `_gen_video_unified.py` の実績 `generate_longform` から判断のみ流用）: manifest レジューム（`{OUTPUT_BASE}/h3long/{sid}/manifest.json`・原子書き込み・**ok かつファイル実在のみ skip**）／セグメント 2 回リトライ→失敗は `fail` のまま次へ→**成功分だけ部分連結**（全滅時のみ例外）／協調中断 `_h3long_cancel`（`/h3long_stop` は全 sid に True、中断後は部分連結の通常ルートに合流）／進捗は「60 秒経過 or 10% 刻み」の OR ／**返却は `itx.channel.send`**（followup トークンは約 15 分で失効）。**後処理（モザイク等）は連結後に 1 回だけ**（中間クリップは `postchain=False`）。④**INT4 化**（`H3_QUANT="int4"`、`"int8"` で復帰）: `Abiray/Minimax-H3-nvfp4-INT4-INT8-Convrot` から r2v 15.09GB / fl2va 15.90GB / **TE 14.95GB**（stock 27GB の約半分）＝合計 **74→約 47GB**。`_h3_pick_te()` は heretic→int4→stock の存在ベース選択、Colab 既定 `H3_TE_MODE="int4"`。**nvfp4 は Blackwell 専用なので採らない**。
- **★bridge の自己完結化（2026-08-07・毎回新規 Colab セッション運用に対応。実装/検証済・実機未起動）**: ユーザー決定＝①毎回新規 Colab セッション ②既存 bot トークン流用（**同トークンの他 bot は停止＝排他**） ③Heretic TE 入手もスコープ。実装（すべて `_gen_minimax_h3.py`。RunPod 経路と bundle 経路は不変）:
  - **A. bundle 無しでも起動**: cell2 の「bundle 無し→即 raise」を `_clone_comfyui()` フォールバックへ（core clone + `COMFYUI_COMMIT` pin ロジック）。**カスタムノードは 1 個も不要**（H3 ノードは core、bridge の `_h3_vfi` は ffmpeg minterpolate 実装＝GIMM-VFI/cupy 非依存）。ffmpeg 不在時は apt→静的バイナリ。setup から `_snap_torch`/`_filter_torch_req`/`_pip_req` を lift し **requirements の torch/torchvision/torchaudio 行を除外**して install（fresh clone で Colab の CUDA torch が置換され `is_available()=False` の静かな死を防ぐ。既存 cu128 ガードは "no kernel image" しか拾わない）→ 事後 `cuda.is_available()` 検査で snapshot 復元。
  - **B. DL 53GB + TE 多段取得 + 必須ゲート**: `H3_ENABLE_FL2VA=False`（fl2va 21GB は `/h3`・`/h3t2v` 専用＝主軸 `/h3ref` は r2v のみ）+ `INSTALL_VFI=False` で 74→**53GB**。`/h3`・`/h3t2v` は `_h3_fl2va_ready()` で ephemeral 案内。TE は `_h3_fetch_te()` の **4 段: ①aria2c `-x16 -s16 -c` ②`HF_HUB_DISABLE_XET=1` + watchdog ③`curl -L -C -` ④stock TE 自動退避**（stall の主因は転送方式＝Xet と判断。**段を替える前に必ず partial purge**〔aria2 分割 ⇔ hf blob はレジューム非互換〕、**同一ツール再試行では purge しない**、`x-linked-size` で LFS 実サイズ突合）。purge は **TE 専用ステージ `.hf_stage/te` 限定**＝並行 DL 中の r2v partial を巻き添えにしない。copy ループ後に**必須モデルゲート**（r2v / 実在 TE / video VAE / audio VAE が無ければ raise）＝「bot は上がったが生成が 400」を構造的に排除。
  - **C. >上限の動画配信**: cell3 でトンネル URL を `COMFY_TUNNEL_URL` に保持。`_reply_video` を **①直送（<`H3_DISCORD_MAX_MB`=10）→②ffmpeg 再エンコードで収めて添付（Discord 内ネイティブ再生が効く唯一の手）→③ComfyUI `/view?filename=…&subfolder=…&type=output` で原品質 URL** の 3 段に。RunPod は `_drive_share_link`（rclone link）のまま。
  - **検証**: 再生成 assert 追加（clone/torch 保護・Xet 無効/aria2c/x-linked-size/purge・必須ゲート・`COMFY_TUNNEL_URL`/`type=output`）+ 単体テスト 19 件 PASS（torch 行除外・purge 隔離・サイズ検証・`/view` URL・TE 4 段の順序/purge/stock 退避/完全失敗）。**所要 20〜35 分**（律速＝Heretic TE 26.4GB）。
- **★プロンプト構造・速度・NSFW の三本立て強化（2026-08-07・実装/検証済・実機未起動）**: 公開 4 日で外部エコシステムが急拡大したのを受け、一次ソース確認のうえ 3 レバーを実装。承認プラン=`.claude/plans/tranquil-dreaming-journal.md`。すべて `_gen_minimax_h3.py`（setup は変更不要＝共有設定に非互換変更なし・fl2va は元から setup 側 ON）。
  - **0. 土台バグ修正**: **`H3_STEPS=20` はデッド定数だった**（`BasicScheduler`(124) が `"steps": 20` のリテラルで変数を読んでいない＝**steps を変えられず Turbo が構造的に不可能**）→ R2V/I2V/T2V の 3 箇所を `H3_STEPS` 参照に実配線し、`_build_*_wf(steps=)` を追加。**LoRA ローダーがコードベースに 1 つも無かった**（`Lora` grep 0 件）→ `_h3_apply_loras()` を新設（`UNETLoader(127)` → `LoraLoaderModelOnly` を**追加順に直列** → **`124` と `126` の両方**の model を差し替え。node id 300〜）。
  - **1. 公式 skill 準拠の構造化プロンプト（最大レバー・追加 DL/VRAM ゼロ）**: `MiniMax-AI/MiniMax-H3` の `skills/h3-prompt-writing` で確定＝**Ref2VA は 6 節**（`subject_definitions` / `summary` / `retention_analysis` / `detailed_description` / `overall_soundscape` / `non_diegetic_music`、順序固定）、**Base(T2VA/I2VA/FL2VA) は 3 節**（`integrated_multimodal_description` / `overall_soundscape` / `non_diegetic_music`）。ラベルは `<Subject N>`/`<Picture N>`/`<Video N>`/`<Audio N>` で全節一貫。`retention_analysis` は各ラベル 1 行＋マーカー（映像 `fully_preserved`/`partially_preserved`/`attribute_transfer`/`weak_reference`、音声 `fully_copy`/`partially_copy`/`reference`/`weak_reference`）。旧 `_build_r2v_prompt` は `<Picture 1> + 平文 + カメラ節` の連結だけ＝**学習形式と大きく乖離していた**。→ `_h3_structured_prompt()` で機械生成（`H3_PROMPT_STRUCTURED=1` 既定、`0` で従来の平文に戻る）。既定マーカー割当は Picture1=`fully_preserved` / Picture2+=`attribute_transfer` / Video=`attribute_transfer` / Audio=`fully_copy`。**ユーザーが自分で節名を書いたら `_h3_prompt_is_structured()` が検出して無改変で素通し**（明示指定尊重の既存原則）。公式 skill は `.claude/skills/h3-prompt-writing/`（`SKILL.md` + `references/` 無改変 + 出典/ライセンスの `SOURCE.md`）に配置。
  - **2. fl2va 既定 ON に復帰**（`H3_ENABLE_FL2VA=True`、DL 53→**74GB**）: **Turbo LoRA も NSFW LoRA も公式対応は fl2va 側**のため。主軸が r2v なのは不変。`/h3`・`/h3t2v` も復活。
  - **3. ブロックキャッシュ（既定 off・排他）**: `H3_CACHE = "off"|"firstblock"|"easycache"|"spectrum"`。**3 種とも同じ double_block を置換するので併用不可**＝bool 3 つでなく**文字列 1 個**。第一候補は **`firstblock`**（`duckyshell/ComfyUI-MiniMaxH3-FirstBlockCache`・ノード `ApplyMiniMaxH3FirstBlockCache`・**MIT/依存ゼロ/モデル DL 不要**・**RTX5090 の INT8 ConvRot 20 steps で 90.64→60.82 秒＝1.49 倍**の実測）。`easycache` は ComfyUI core 内蔵（`comfy_extras/nodes_easycache.py`・clone 不要・H3 検証記述なし）。`spectrum`（`xmarre`・`SpectrumApplyMiniMaxH3`）は **reference 埋め込みを認識＝r2v 前提の設計**だが作者が「reference mode 未検証」と明記。**いずれも lossless ではない**（速い動き・指・目が劣化しうる）。ノート不在なら **graceful skip**。widget は既存 `_h3_fill_missing_widgets` が `/object_info` の default で埋めるので model 配線だけ行う。
  - **4. Turbo（蒸留 LoRA で 20→4〜8 step・opt-in）**: **`H3_TURBO=True` の 1 フラグで「LoRA DL + ノード clone + steps 切替 + WF 挿入」まで一括**（`H3_TURBO_STEPS=8` 既定 / `H3_TURBO_STRENGTH=1.0` / `H3_TURBO_LOW_VRAM` / `H3_TURBO_SAMPLER`）。**MiniMax 公式が 2026-08-07 に本 LoRA を名指しで称賛**（「20→4-8 step の蒸留 LoRA をコミュニティが作った、これがオープンソース化した理由」）。
    - **★汎用 `LoraLoaderModelOnly` では代替できない — 必ず専用ノード `MiniMaxH3TurboLoRA` を使う**: pruned/int8 ベースでは LoRA delta が collapsed embedding 空間にあり、ノードが同梱の `h3_silu_temb_grid.safetensors` から `silu(t_emb)` を補間して adaln 出力に毎 forward 再注入して初めて効く（`B @ A @ silu(t_emb)`）。省くと「プラグイン無しだと画質が落ちる」（node issue #6 コメント）。inputs = `model` / `lora_name`(loras フォルダ) / `strength`(既定 1.0) / `low_vram`(BOOLEAN)。sampler は `MiniMaxH3TurboSampler`（入力なし・SAMPLER を返す）で node `123` を置換。
    - **★ノードは `v1.2.3` にピン（2026-08-07 リリース）**。**旧プランの `v1.1.0` ピンは誤り**＝ComfyUI に `ModelSamplingAV`（`bdcb886`）が入った後の環境と噛み合わず音声が歪み、さらに **int8 の fc2 LoRA が skip される**（v1.2.3 が両方修正・「Recent ComfyUI now handles the dual video/audio flow schedule natively」）。うちは int8_convrot なので後者は直撃する。
    - **ノード or LoRA 実体が無ければ通常 `H3_STEPS` にフォールバック**（黙って 8 step で回して劣化させない）。適用順は **汎用 LoRA → Turbo → キャッシュ** の直列。
  - **4b. NSFW LoRA（opt-in）**: `H3_INSTALL_NSFW_LORA`（`SexGod1979/PinkFluffyBunny-MiniMax-H3` 2.31GB・**fl2va**・strength 0.5・apache-2.0）。`H3_LORAS=[{"file":..., "strength":...}]` に積む（実在しないファイル・strength 0 は skip）。**Turbo LoRA は `H3_LORAS` に入れない**（`_h3_apply_turbo` が専用ノードで扱うため二重適用になる）。
  - **5. 計測**: `bench_h3(image_paths, prompt, cases=[{label,steps,cache,loras}], ...)` が同一 seed で条件を振り **1 本ごとに JSON 追記保存**（ブラウザが固まっても結果が残る）。`dry_run_h3()` の report に `steps`/`cache_mode`/`cache_applied`/`lora_chain`/`prompt_structured`/`sampler_model_src` を追加。
  - **検証**: assert 追加（`"steps": 20` リテラルの再発禁止・3 箇所の `H3_STEPS` 参照・LoRA が 124/126 両方を差し替え・キャッシュ 3 候補・6+3 節のキー名・retention マーカー・`v1.1.0` ピン・`bench_h3`）+ **単体テスト 25 件 PASS**（6 節の順序/マーカー割当/Base 3 節/構造化素通し/フラグ 0 の後方互換/**LoRA 空+cache off で WF が 1 バイトも変わらないこと**/直列チェーン/不在 skip/cache が LoRA 後段に入る/graceful skip）。
  - **★Colab 実機セッション（2026-08-07 夜）で判明した事実と修正**: G4（RTX PRO 6000 Blackwell 95GB）で cell1〜5 まで到達。**動いたもの**: bundle 無し clone フォールバック / drive.mount no-op パッチ / torch 保護（`2.11.0+cu128` を維持・CUDA 有効）/ モデル DL **300MB/s**（Comfy-Org）/ 必須モデルゲート（5/5 OK）/ ComfyUI 起動（`Starting server` 8188）/ **Discord bot ログイン成功（トークン競合なし）**。**修正した実バグ**: ①**`/h3ref` の description が 103 文字**で Discord の 100 文字上限を超え `tree.sync` が `CommandSyncFailure` → **スラッシュコマンドが 1 つも登録されない**（`prompt` の describe も 117 文字）。両方短縮し、**再生成 assert（`@tree.command` の description と `app_commands.describe` の各引数が 100 文字以内）を追加**＝再発を機械的に防止 ②**セル中断で `hf_hub_download` の子プロセスが孤児化**して DL を続け `.hf_stage` が 29GB まで膨張（過去の 109GB 枯渇と同じ罠）→ `_watch_child()` に切り出して `finally` で必ず子を kill ③aria2c が即失敗（rc 未記録だった）→ `--auto-file-renaming=false --allow-overwrite=true` 追加＋**rc をログに残す** ④**TE の段順を実測で組み替え**＝`hf(xet)` を第 1 段に（Comfy-Org は Xet 経路が 300MB/s で最速。ethanfel だけが遅い）。
  - **★Colab 既定を「Drive 無し + stock TE」に変更（2026-08-08。手作業のパッチセルを恒久的に不要化）**: `H3_USE_DRIVE = False if IS_COLAB else True`（False で cell2 が **COMPAT_DRIVE の直前に `drive.mount` を no-op 化**＝OAuth クリックも Drive 容量も不要、`/content` だけで完結。共有ブロック `_compat_block.py` は触らない）/ `H3_TE_MODE = "stock" if IS_COLAB else "heretic"`。**RunPod は従来どおり Drive(rclone) + heretic** で挙動不変（分岐を両方 exec して検証済み）。これで Colab は**セルを 1 つも足さずに Run All だけ**で立ち上がる（毎回フル DL ~5 分）。NSFW を Colab で詰めたいときだけ手動で `H3_TE_MODE="heretic"` + `H3_USE_DRIVE=True`（キャッシュを残さないと毎回 40 分）。
  - **★Heretic TE は Colab から実測 ~12MB/s（26.4GB で約 40 分）**＝ Comfy-Org の 300MB/s と比べて 25 倍遅い。**stall ではなく純粋に遅い**（watchdog は正常に「成長中」と判定）。しかも `drive.mount` を no-op にする運用ではキャッシュが残らず**毎セッション同じ待ちが発生**する。→ **Colab では stock TE が実用解**（`H3_TE_MODE="stock"`）。Heretic を使うなら Drive マウントを本物にして `models_cache` を永続させる設計変更が要る（Drive に 74GB の空きが前提）。
  - **一次ソースで確認した外部状況（2026-08-07 時点）**: Turbo は**今まさに不安定**（node issue **#6 音声破損**〔本日起票〕/ **#5 v1.2.0+ で発色異常・v1.1.0 は正常** / #3 ref2va は音声参照時に破綻 / #4 OOM）。ComfyUI 側は kijai の `bdcb886`（08-06・PR #15243・`ModelSamplingAV` 新設で少 step の audio 累積誤差を修正）が**タグ未収録**＝`COMFYUI_COMMIT="HEAD"` 維持が必要。**Turbo の公式対応は fl2va で ref2va は "Not yet but planned."**。R2V 専用の `Mamad8/MiniMaxH3_R2V-PDD-Turbo-LoRA`（08-07）は model card 無し・HEADS bank 要＝**同梱 WF を読んで仕様を確定してからでないと着手しない**。**X で紹介された NSFW 2 件（`Blackfrost-Research/MINIMAX-H3-NSFW` / `SexGod1979/NaughtyTimes_MiniMax-H3`）は既に両方配布停止**（前者は安全機構回避＝ライセンス違反によるテイクダウンと整合、後者は作者の公開 22 件に無く HF 検索 0 件）。R2V 用 NSFW は `EllaPriest45/MinimaxH3_Actions`（ファイル名に R2V 混在）が候補。SageAttention の Blackwell は公式に未解決（第三者 wheel のみ）＝**採らない**。
- **プロ非検出戦略**: `<Video1>`実写モーション転写+`<Picture N>`顔同一性+`<Audio N>`本物の声で AI tell 回避 → 後処理チェーン（VFI 24→48 `H3_VFI` 既定OFF / loudnorm -24LUFS 既定ON / **短辺/56 追従モザイク** `H3_MOSAIC` 既定ON / grain 既定OFF、順序 **enhance→mosaic→加飾 厳守**）。VFI/grain/2K は Phase 0 で効くと確定してから有効化。
- **Phase 0 = 実機測定ゲート（新Pod or Colab・ユーザー起動、私は起動しない）**: per-clip 時間（768p 5s/15s・2K）/ TE A/B（純正 vs Heretic 拒否率・解剖品質）/ モーション A/B（H3 r2v vs Wan 盲検）→ 採用 quant/TE/後処理を確定 → `COMFYUI_COMMIT` を #15224 含む安定 commit にピン。**残＝生成計測のみ**（setup スモークは PASS 済。生成は `dry_run_h3()`→`/h3ref`。安価経路として Colab L4 offload も可）。ethanfel Heretic TE 26GB はこの Colab から DL stall 実績あり→ setup cell4 の `_hf_download_watchdog`（stall 検知 kill+リトライ×6）で再試行、それでも駄目なら stock TE 切替。
- **ライセンス（MiniMax H3 Community）**: **除外地域 EU/UK/韓国/米国（使用も出力販売も禁止・日本は全面OK＝Hollywood訴訟 carve-out）**、UI に "MiniMax H3" 帰属表示必須、H3 出力で別AI学習禁止、hard line は**未成年搾取のみ**（既存 `_age_guard`/no-minor を H3 経路にも適用）。

- **★会話 UX（Grok 主体）＋ 行為プリセット ＋ SigmaShift（2026-08-09 実装・机上検証のみ）**: 操作がスラッシュ手打ちのみだったのを解消。真実のソースは `_gen_minimax_h3.py` と **新規 `_h3_chat_lane.py`**（`MOSAIC_LANE` と同じ「レーンを別ファイルで持ち generator が concat する」方式）。①**会話エンジン**＝既定 **grok（xAI・native FC）**／`XAI_API_KEY` 無しは hermes（OpenRouter・XML）／両方無しは会話無効でスラッシュのみ。**Claude は会話に使わない**（explicit で refusal 多発の既存規律）。system は **2,984 字**（Krea2 の 14,258 字に対し 1/5。衣装カタログ・LoRA・checkpoint・市場リサーチは持ち込まない）。Krea2 の信頼性機構 12 個を移植（1ターン1生成 / hop 5 / 生成意図 3 層〔強=明示語+数量→forced tool_choice、bot コミット=**visible_text 限定 regex**、弱=nudge のみ〕/ preamble 必須 / think 内 tool_call 救出 / native・XML 履歴分離＋ペア整合サニタイザ＋400 フラット化リトライ / parse_errors 可視化 / 空応答フォールバック / 原子書込永続化 / 添付の実測注入 / `H3_CHAT=0` キルスイッチ）。②**★生成はロックの外**（Krea2 との最大の設計差）＝ロックは LLM ターンのみ保護し、`_h3_enqueue` が deque に積んで即返り、per-channel ワーカーが直列実行。**ツール結果は「完了」ではなく「キュー M 番目・推定 T 分」の着手報告**。60 秒ハートビート、キュー上限 3、完了は `_reply_video`。H3 は 1 本 6 分超なので Krea2 のロック意味論をそのまま持ち込むと**会話が 6 分固まる**。③**行為プリセット**＝`H3_ACT_PRESETS`（統合動画 `_ACT_AUDIO` と同キーの 7 種 foreplay/oral/cunnilingus/sex/back/cowgirl/climax。各 `ja`/`body_en`/`sound_en`）+ `H3_INTENSITY`（soft/normal〔空〕/strong）。`/h3` `/h3long` に Choice。**H3 は音声ネイティブなので行為ごとに `overall_soundscape` も差し替わる**のが最大の価値（統合動画は声パックを ffmpeg 後乗せなので移植不能）。動きの強さは **H3 に相当ノブが無く文言でしか制御できない**（Wan の `MOTION_PRESETS` より効きが弱い可能性＝実機で要確認）。④**SigmaShift**＝ComfyUI コア `comfy_extras/nodes_minimax_h3.py` の **`MiniMaxH3SigmaShift`**（`shift_video` 既定 12.0 / `shift_audio` 既定 3.0・min 0.01・max 100.0）を node **360** に挿入。**うちの WF は今まで一度も使っていなかった**。Turbo 別版 README が「音声の歪みは scheduler 不一致が原因」と名指しする箇所で、追加 DL ゼロ。⑤**英訳の Grok フォールバック**＝`_h3_to_english` が Claude 単独だと explicit を拒否され原文フォールバック→台詞化が再発するため、拒否/失敗/空で Grok にリトライ（画像 bridge の `_analyze_image_via_grok` と同設計）。スラッシュは 8 個のまま（`act`/`intensity`/`shift_video`/`shift_audio` は引数として追加）。**144 テスト＋新規 assert 全 PASS・実機未検証**。
**[MiniMax H3] してはいけないこと**: ①ipynb 直編集しない（`_gen_minimax_h3*.py` 編集→再生成、末尾 compile+json 検証が通ること）②既存 unified 動画（`_gen_video_unified*.py`・core `f6d30bc`・C5_HK/C6_HK verbatim）を触らない・`_gen_video_mosaic.py` は読み取り流用のみ ③scheduler に `unipc` を使わない（`simple` 固定）・`BasicGuider` に cfg/negative を足さない（蒸留） ④`/object_info` ゲートを外して固定配線にしない（公開直後でノード API 変わりうる）・`dry_run_h3()` を submit 前に必ず通す ⑤VFI/grain/2K を Phase 0 実測前に既定 ON にしない ⑥米/EU/英/韓へ出力を販売・配信しない ⑦Pod 起動＝課金はユーザー側（私は起動しない）・Blackwell は torch cu128 ガード維持。**setup 実機スモーク PASS（2026-08-05 Colab G4）＋生成 E2E 初成功（2026-08-07 Colab G4=RTX PRO 6000 96GB、768p/5s=441s〔初回・モデルロード込み〕、`out_00001.mp4` 出力確認）**。⑧Colab で回すときは先頭に drive.mount no-op patch セルを入れる（Chrome 自動操作では Drive OAuth ポップアップを完了できない）。⑨**参照スロットをグループ名（`ref_images` 等）に戻さない**（フラット展開名 `ref_image_0..` の直置きが正。グループ名だと**エラーも出ずに参照が無視される**）。**「動画が出た」を参照が効いた証拠にしない** — 参照画像を変えて出力が変わることまで確認する。⑩**Colab の HF ステージング `models_cache/.hf_stage` を放置しない**: ethanfel Heretic TE の stall→watchdog リトライで `*.incomplete` の巨大 partial が複数残り 109GB を占有してディスクを枯渇させた（2026-08-07 実機）。`find .../.hf_stage -name '*.incomplete' -delete` で回収可（完成済みモデル本体は別実体なので安全）。Heretic が stall する環境では stock TE（`Comfy-Org/MiniMax-H3` の `text_encoders/qwen3vl_32b_minimax_h3_int8_convrot.safetensors` 27GB）が実績ある代替＝timing 計測は TE 非依存。⑪**bridge 自己完結化（上記★）を巻き戻さない**: bundle 無し時の clone フォールバック / torch 除外 install / TE 多段 DL の **purge 規律**（段替え時のみ・TE 専用ステージ限定）/ 必須モデルゲート / `_reply_video` の 3 段配信。特に **purge を全ステージ横断にしない**（並行 DL 中の r2v partial を消す）・**同一ツール再試行で purge しない**（レジュームが死んで 26GB を再取得）。⑫**同じ Bot トークンで画像/動画 bridge を同時起動しない**（Discord は 1 トークン 1 セッション＝後発が弾かれる）。8188 も排他。⑬**`"steps"` をリテラルに戻さない**（`H3_STEPS` 参照＝デッド定数の再発防止。assert で担保）。⑭**LoRA は必ず `124`(BasicScheduler) と `126`(BasicGuider) の両方**を差し替える（片方だけだと sigmas と guider でモデルが食い違う）。**`H3_LORAS=[]` かつ `H3_CACHE="off"` のとき WF が従来と 1 バイトも変わらないこと**を後方互換の砦として維持する。⑮**ブロックキャッシュ 3 種を同時に有効化しない**（同じ double_block を置換＝壊れる。だからフラグは文字列 1 個）。**キャッシュは lossless ではない**ので、FANZA 用途（顔と手が命）では速度が出ても品質で棄却する判断を持つ。⑯**構造化プロンプトでユーザーが自分で書いた節を上書きしない**（`_h3_prompt_is_structured()` の素通しを外さない）。⑰**Turbo は `v1.2.3` 以降にピンする**（`v1.1.0` に戻さない＝ModelSamplingAV 後の ComfyUI と非互換 + int8 fc2 LoRA が skip される）。**Turbo LoRA を汎用 `LoraLoaderModelOnly` で適用しない**（pruned/int8 では time-conditioning 再注入が要るので専用 `MiniMaxH3TurboLoRA` 必須）。**`H3_LORAS` に Turbo LoRA を入れない**（二重適用）。既定 OFF のまま置き、有効化したら**音声を実際に聴いて**判定する。⑱NSFW モデルは**再配布しない**（DL して使うだけ。Blackfrost はライセンス違反でテイクダウンされた）。⑲**台詞抑止 `H3_NO_SPEECH`（既定 1）を外さない・soundscape 側に書き戻さない（2026-08-09 実機事象）**: H3 は音声ネイティブで、台詞の指定が無いと **prompt 文をそのまま台詞として喋る**（Turbo/非 Turbo 問わず発生）。公式 `base-en.txt` §4.4/§4.6/§4.7 準拠で ①台詞の有無は **description 側**（`detailed_description` / `integrated_multimodal_description`）に書く ②`overall_soundscape` は **ambient・動作音・非言語の人間音（呼吸/喘ぎ）専用**で、台詞への言及（旧実装の `No narration.`）は**仕様外＝効かない** ③音楽が無いときの `non_diegetic_music` は自由文でなく **`N/A`**。`_H3_NO_SPEECH_CLAUSE` は **voice 参照 `<Audio N>` があるとき / ユーザーが台詞を書いたとき（`_h3_wants_speech()`）は自動で付けない**＝この抑止条件を外さない。喘ぎ・呼吸は非言語なので soundscape に残り、no-speech 節では消えない（`breathing, panting` を消さない）。台詞を出したいときは公式書式 `(S1) says: <d>[Japanese] ...</d>` を prompt に書く。㉑**連結と ブロックキャッシュ を併用しない**（`H3_CHAIN=True` のとき cell1 が `H3_CACHE` を強制 off にする分岐を外さない。ステップスキップ最適化はピン留めされた〔進化しない〕行を扱えず連結を壊す＝README 明記）。**`audio_mode` を `"ref"` にしない**（継ぎ目の相関が 0.95→0.45 に落ちクリック音が入る）。**`context_length` は 5/22/39 のみ有効**（VAE 制約）。**連結の ffmpeg 側で `trim=start_frame=1` を入れない**（重複除去は `MotionContextTrim` が済ませており二重に削れる＝Wan レーンとの違い。assert で禁止済み）。**`-c copy` の demuxer concat に戻さない**（キーフレームスナップでフレーム精度が出ない）。**サンプラー出力を同一グラフで `context_latent` に直挿ししない**（循環参照。必ず Save/Load を跨ぐ）。**レジュームを `status` だけで判定しない**（`ok` かつファイル実在の両方）。㉒**連結ノードは生きた ComfyUI コードにパッチを当て、上流が変わると実行を拒否する** — `COMFYUI_COMMIT="HEAD"` のままだとセッションごとに壊れうる。連結が通ったコミットを控えてピンする。㉓**INT4 は品質未検証**（作者が「int8 に近い」と言っているだけ）。とくに **TE を INT4 にするとプロンプト追従が落ちる**可能性があり構造化プロンプトの効きに直結する。切り替えたら同一 seed で必ず A/B し、劣化したら `H3_QUANT="int8"` に戻す。㉕**4系統監査（2026-08-09・サブエージェント並列）で潰した不具合を戻さない**: ①**latent の clip_index は 1 始まり**（ノードは `clip_index==0` を counter ベースの別名で保存し Load と噛み合わない）②**長尺 1 本目にも ctx を渡して SaveLatent を挿す**（渡さないと 2 本目の Load が必ず失敗し、以降「1 本おきに失敗し連結も効かない」壊れ方をする）③**LoadLatent の `latent_path` は Save の `filename_prefix` ではなくディレクトリ**（ノードは file か directory を解決する）④**latent はセッション別ディレクトリ**（固定 prefix だと前セッションの latent を読んで「前の動画の動きが混ざる」）⑤**前クリップ latent の実在ゲート**（不在時は context_latent を張らず映像・音声だけで続行＝生成を止めない）⑥**レジューム起点は「0 から連続して ok な末尾」**（`max(_done)` だと虫食い時に未来のフレームから過去のクリップを作り時系列が壊れる）⑦**本数変更で manifest を捨てない**（`shots` 省略で既定 3 に落ちて数時間分の記録が消える）⑧**session はホワイトリスト検証**（`../` で `shutil.rmtree` が `/tmp` や `/` を消せた）＋同一 session の二重起動を拒否⑨**連結の ffmpeg は全クリップに音声がある時だけ `a=1`**（1 本でも欠けると `matches no streams` で全滅）⑩**seed はクリップ・リトライごとに派生**（固定 seed 指定で全クリップ同一ノイズ＋リトライが同条件になる）⑪**`_h3_fill_missing_widgets` は INT/FLOAT/STRING/BOOLEAN も埋める**（`"INT".isupper()` が True のためスカラが 1 つも埋まらず、VHS 経路で `Required input is missing` になっていた既存バグ）⑫**連結時はビルダ側でもキャッシュを挿さない**（cell1 の一度きりの判定だけでは `bench_h3` 等の実行時書き換えを防げない）⑬**TE の優先順は cell1 に一元定義**（cell2 の存在判定と cell4 の実選択が別順だと「ログは heretic・実際は stock」の乖離が出る）⑭**setup の Colab 既定は bridge に合わせて int4 TE**（Heretic だけ落とすと bridge が int4 を取りに行き二重 DL）。**杞憂と確定したもの（再調査しない）**: SaveLatent は `OUTPUT_NODE=True` なので pruning されない／ノードは `context_frames` の**末尾** N フレームを採る（`_h3_tail_clip` の余裕分は無害）／生成物に制御文字混入なし・Discord の 100 文字制限は全件 OK・既存 6 コマンドに回帰なし。㉔**長尺は実質 Turbo が前提**（20 steps では 5 秒に 381 秒＝10 秒×10 本で約 2 時間）。ただし Turbo には音声破損の未解決 issue があり、「ネイティブ音声を活かす」方針と正面衝突する。実機で音を聴いて判断する。㉗**会話エンジンのセルを bot セルより後ろに置かない（2026-08-09・構造的制約）**: bot セルは `await bot.start()` で**ブロックする**ため、その後ろのセルは**永久に実行されない**。`code(CHAT_LANE)` は必ず `code(C4 + MOSAIC_LANE)` と `code(C5)` の間に置く（現状 code index: 会話=4 / bot=5、ノート全体では 5 と 6）。末尾 assert がこの順序を検査している。㉘**生成をロックの中に戻さない**（H3 は 1 本 6 分超。Krea2 のロック意味論は生成が数十秒だから成立している）。`generate_h3` ツールは**キュー投入で即返る**契約で、system と few-shot も「着手報告」で書かれている。ここを「完了」に戻すと LLM の発話と実挙動がズレる。㉙**行為プリセットを `_h3_to_english` の判定に混ぜない（実装済みの `judge` 引数を外さない）**: 短い日本語プロンプト（7 字）に英語プリセット（約 150 字）を前置すると**合成後の ASCII 率が 0.955 になり翻訳が skip され、日本語が description に残って台詞化が再発する**。`_h3_to_english(prompt, judge=None)` の `judge` には**前置する前のユーザー文だけ**を渡す（`_judge = user` を前置より前で確保）。`judge` 既定は `prompt` 自身＝完全後方互換。㉚**`/h3` の SigmaShift を globals 書き換えで実装しない**: 書き換えは生成（~6-7 分）を跨いで残り、その間に飛んだ別の `/h3` が他人の shift 値を拾う。`generate_h3_i2v(..., shift_video=, shift_audio=)` の**引数で渡す**（ビルダ 3 本と `_h3_apply_sigma_shift(wf, sv, sa)` まで貫通済み。None なら globals 参照＝後方互換）。㉛**高速化 LoRA の別版を README だけで採用しない**: `Abiray/MiniMax-H3-Turbo-Lora-Pruned-ComfyUI` は README が「専用ノード不要」と書きながら**同梱 WF が `MiniMaxH3TurboLoRA`/`MiniMaxH3TurboSampler` を使用**し、しかも WF が参照する `ema_ckpt500` が repo に無い。`lightx2v/Minimax-h3-Turbo`（ModelTC）は公式 README が **fl2v 専用・Ref2V は今後の課題・diffusers 前提・v0.1 で画質要改善**と自認。**現行 larryvrh 版のまま**。㉖**プロンプトの英語化 `H3_AUTO_EN`（既定 1）を外さない（2026-08-09 実機・台詞化の真因）**: 公式 `SKILL.md` の Output Rules は **"Write rewrite sections in English; preserve dialogue, lyrics, and visible scene text in their original language."** ＝ 説明文は英語で書き、**原語のまま置いてよいのは 台詞・歌詞・画面内の文字だけ**。日本語プロンプトを `detailed_description` に直置きすると H3 はそれを**「原語で置かれた＝台詞」と読んで音声化する**。**英語の no-speech 節を足しても打ち消せない**（㉕以前の対策が効かなかった理由。実機で確認済み）。`_h3_to_english()` が `_build_r2v_prompt` の**単一チョークポイント**で非 ASCII を Claude Haiku 英訳し（台詞がある場合は公式書式 `(S1) says: <d>[Japanese] …</d>` で保持）、`ANTHROPIC_API_KEY` 不在・失敗・検証 NG のときは**原文フォールバック＋警告**で生成を止めない。この choke point を迂回して原語のまま構造化しない。また **no-speech 節は肯定形**（`Everyone stays silent … lips remain closed`）にする — `no dialogue / voiceover / narrates` のような否定文は content word に引っ張られて逆効果になりうる（公式が voiceover で使う `lips remain completely closed` の言い回しに寄せた）。⑳**正規表現の `\b` を cell4/cell5 の非 raw 文字列にそのまま書かない**（Python がバックスペース 0x08 に変換し単語境界が黙って壊れる。`\d` は影響を受けないので気付きにくい）。必ず二重エスケープし、生成物に 0x08 が無いことを assert で担保する。

### ローカル GPU 版（RTX 5090 / Windows 常駐）— 画像 Krea2（2026-08-29 新規）

> **【2026-09-18】この Discord bot は廃止した**。画像生成は `h3_server`（`krea2_core.py` /
> `krea2_chat.py`）+ Android アプリの IMAGE タブに移植済み（「Krea2 画像生成の h3_server 移植」節）。
> `_gen_local_bridge.py` / `local/` / `C:/synbai/bridge_body.py` / `run_bridge.py` / `push_outputs.py` /
> ngrok / localhost.run のトンネル / 検品 SPA は**すべて削除済み**。
> 以下は **ComfyUI Desktop の構成・モデル配置・rclone・実測速度・Drive アカウントの罠**の記録として読む
> （ここは今も同じ ComfyUI〔8188〕を `h3_server` が起動して使っている）。
> **生成画像の Drive 送信も廃止**した（アプリ経由で端末に保存する方針）＝`C:/synbai/data` は残っている。

画像生成（統合 Discord Bridge / Krea2）を **Colab・RunPod からローカル GPU の常駐サービスへ移した版**。
Colab/RunPod 構成の大半は「実行環境が毎回消える」ことへの回避策（Drive マウント / rclone 同期 / bundle
展開 / モデルコピー / 容量ガード / 毎起動 pip install / torch ガード / typing_extensions hot-reload /
SSH 恒久化）で、CLAUDE.md の事故記録の多くもここに由来する（900 秒タイムアウト、ENOSPC、Drive 同名
フォルダ衝突、writeback 遅延、quota 二重計上）。**ローカルではこの層を丸ごと捨てる。**

| 項目 | 内容 |
|---|---|
| 生成 | **`_gen_local_bridge.py`（真実のソース）**。`synbai_discord_bridge_unified.ipynb`（**無改変**）を読み、Windows/ローカル用パッチを当てて `local/` に出力する。改修は `python _gen_unified_bridge.py` → `python _gen_local_bridge.py` の順で再生成（**フォークしない**＝engine の改修が両方に流れる。ipynb 側は無改変なのでロールバック経路も残る） |
| 実行機 | RTX 5090 32GB (Blackwell sm_120) / Core Ultra 7 270K Plus 24C / RAM 63GB / C: 空き 1.77TB |
| ComfyUI | **ComfyUI Desktop が入れた本体と Python を bot が直接起動して制御**（起動・再起動・出力先を bot が握る）。`installations.json` の `installPath` 配下＝Python 3.13.12 / torch 2.12.1+cu130（**Blackwell 対応済み＝手動セットアップの最大の難所が解決済み**）/ ComfyUI v0.34.2 |
| 起動引数 | `{Desktop の python} {install}/main.py --base-directory {ComfyUI-Shared} --output-directory {data}/outputs/{today} --listen 127.0.0.1 --port 8188 --enable-cors-header *`（`CREATE_NEW_PROCESS_GROUP` 付き / cwd=install） |
| パス | モデル・custom_nodes は Desktop の共有 `ComfyUI-Shared`（**`--base-directory` は custom_nodes/input/output/user を移し、models は `{base}/models` になる**＝ComfyUI ソースで確認済み）。出力・session_state・learn/scene_pool は `C:\synbai\data`（`DRIVE_BASE` 相当） |
| 実行方式 | **top-level await を関数化しない**。`run_bridge.py` が Jupyter と同じ `PyCF_ALLOW_TOP_LEVEL_AWAIT` でコンパイルし `asyncio.run(eval(code, g))` する（`async def _main()` に包むと module-level global が全部ローカル変数になって壊れる）。**生成ロジック 9,800 行への変更ゼロ** |
| セル構成 | ノート 9 セルのうち **cell1/3/4/5/6/8 を連結**。cell0(md)・**cell2(環境準備 785 行)**・cell7(診断) は破棄。cell2 は ~30 行のローカル初期化（Drive API スタブ + 存在チェック + モデル数レポート）に置換 |
| 常駐 | `install_autostart.ps1` がタスクスケジューラに「ログオン時起動」を登録。`run_bridge.py` が指数バックオフで自動再起動（1 時間 5 回上限）。**Windows サービス化はしない**（WDDM 配下の GPU 利用に制約があるため） |
| モデル | `pull_models.py` が `models_manifest.txt` に沿って rclone で Drive から pull（想定 40〜80GB）。**一度置いたら二度と動かさない**（コピーも DL もしない） |
| 検品 | ngrok 継続（外出先からも使う）。`ENABLE_TUNNEL=False`（ComfyUI UI は `http://127.0.0.1:8188` で直接開ける） |
| 出力同期 | bridge 自身は Drive に書かない（Drive push は `globals().get('_drive_mount_mode')` 参照なので**未定義＝自動的に no-op**）。生成画像の Drive 同期は**別プロセス** `push_outputs.py` が担う（下記） |
| テスト | ~~`_tests/t_local.py`~~ **2026-09-18 に削除**（対象の `local/` が消えたため）。以下の検査項目は記録。現在の回帰は `t_krea2_wf_golden.py` / `t_krea2_core.py` / `t_krea2_chat.py` が担う。旧内容＝Windows 非互換の残存ゼロ / パッチ適用 / スタブ / **cell1+ローカル初期化を実際に exec するスモーク** / 元ノート無改変 / manifest を検証 |

**cell2 を捨てられる根拠（実測）**: cell2 のトップレベル定義 32 個のうち後続セルが使うのは `free_gb`/`rc`
（別物の同名ローカル変数）のみ。Drive push 系は全て `globals().get` 参照＝未定義で no-op。唯一 bare 参照
される `_DRIVE_API_OK` / `_drive_service` はスタブ 2 行で足りる。

**生成画像の Drive 同期 `push_outputs.py`（2026-08-31 追加）**: ローカル移設で Drive への保存が
止まっていた（Drive 側の最終更新は **2026-08-27**＝移設前日）。監査 P0-1 で入れた
「bridge は Drive に書かない」ガードは**維持したまま**、宛先を明示する**別プロセス**を足して
復活させた。`_gen_local_bridge.py` が `local/push_outputs.py` を生成する。

| 項目 | 値 |
|---|---|
| 送るもの | `approved/{label}/**` → `{push_remote}:{drive_outputs_path}/approved/{label}/` ／ raw `outputs/{直近 N 日}/**` → `.../by_channel/{label}/` |
| raw のチャンネル帰属 | `session_state.json` の `pending_images[].channel_id` が**唯一の根拠**（raw はチャンネルで分かれない場所に出るため）。帰属不明は既定で送らない |
| 設定 | `local_paths.json` の `push_remote` / `push_labels` / `push_raw` / `push_raw_days` / `push_unattributed_to` / `push_interval_sec` / `drive_outputs_path`。watcher は毎周回読み直すので**再起動なしで反映**される |
| 起動 | `run_bridge.py` が起動時に `push_outputs.py --watch` を子プロセスで起こす（失敗しても bridge は落とさない）。手動 `--watch` と重なっても `.push_outputs.lock` で二重転送にならない |
| 手動 | `python push_outputs.py`（1 回）／`--watch`（常駐）／`--dry-run`（対象表示のみ） |
| 対象ラベル | **`["suzuki", "daisuke"]`（2026-09-05 に daisuke を追加）**。`masa` は対象外のまま。ラベルごとに `approved/{label}/` と `by_channel/{label}/` へ分かれるので**混ざらない**。`_gen_local_bridge.py` の既定（`push_outputs.py` の fallback と `setup_local.py` の setdefault の 2 箇所）も同時に更新済み＝再セットアップで消えない |
| 宛先の実体 | **`synbai311:` remote**（`rclone.conf` に追加。rayout のトークンを流用しつつ `root_folder_id = 1LzsdqXHuFlqr-Qt_PZ1Urowjm59izvUo` で固定）= **synbai311 所有**の `synbai`（マイドライブ直下）。スマホは synbai311 でログインしているので**「マイドライブ」に出る**。rayout 所有の `synbai`（id `1xFVRoQYEKLC5qRfktV2P4xJu6T5E8Vc9`、`drive_remote` が指すモデル置き場）とは**別フォルダ**。名前が同じなので混同しない |

**回線は非対称**（2026-08-31 実測）: モデル取得の**下り 2.5MB/s** に対し **上り 0.41MB/s**。
初回バックフィル（approved 730MB + raw 2.1GB ≒ 2.8GB）は **約 1.9 時間**の見込み
（0.41MB/s は 174MiB / 428 秒の実測値。完走は未確認）。
以降は日次 raw ~900MB ＝ 1 日あたり約 37 分の上りで追いつく。上りと下りは別方向なので、
H3 のモデル取得（下り 72GB）と同時に走らせても大きくは競合しない。

**★remote の名前は認証アカウントを保証しない（2026-09-03・「スズキの画像が Drive に上がらない」の真因）**: `push_remote = synbai311` は**名前だけ synbai311 で、トークンの中身は rayout のアカウント**だった。Google Drive は**アップロードしたアカウントが所有者になり、そのアカウントの容量を消費する**ので、保存先フォルダ（`1LzsdqXH…`、owner=synbai311）が正しくても消費されるのは rayout の容量で、**rayout が上限超過（Total 15 GiB / Used 1.098 TiB＝Google One 失効）していたため 2026-09-01 14:22 以降2 日間 1 枚も上がらなかった**（`storageQuotaExceeded` 403 が毎周回 638〜708 件）。**判別方法（重要）**: ①`rclone.conf` のトークン文字列を比べても分からない（同一アカウントの別 OAuth 付与でも文字列は変わる。実際 3 remote とも指紋は別だったのに `synbai` と `synbai311` は同じ rayout だった）②`rclone about` の数値が複数 remote で**バイト単位まで一致**したら同一アカウントを疑う③**決定打＝その remote が作ったフォルダ／ファイルの `owner` を見る**（Drive MCP の `get_file_metadata`）。**復旧手順**: `rclone config reconnect synbai311: --auto-confirm` を実行し、ブラウザで**正しいアカウントでログイン**（`root_folder_id` は変更不要）→ `rclone about` が別の数値（synbai311 は 2 TiB プラン・1.499 TiB 空き）になることと、**1 ファイル書き込んで owner が synbai311 になること**を確認 → 旧トークンで走行中の rclone を kill して次の周回へ。bot の再起動は不要（`push_outputs.py` は毎周回 rclone を起動し直すので `rclone.conf` の更新を自動で拾う）。**してはいけないこと**: ①remote 名を根拠に「このアカウントに保存されている」と判断しない（必ず owner で確認）②アップロード先フォルダの所有者と、アップロードする資格のアカウントを混同しない③容量エラーが出たときにローカルの画像を消さない（**ローカルは無傷で、容量が空けば次の周回で自動送信される**）。**なお rayout 側は依然 15 GiB 上限に対し 1.098 TiB 使用のまま**＝rayout の資格での新規アップロードは全て失敗する。モデル取得（`synbai:`＝rayout・読み取りのみ）は quota の影響を受けないので動く。

**★モデル取得と画像送信で Drive アカウントが違う（2026-08-31 に誤送信して学んだ）**:
`drive_remote`（モデル取得）は **rayout 所有**の `synbai`、`push_remote`（生成画像）は
**synbai311 所有**の `synbai`。名前が同じなので、`drive_remote` をそのまま画像の送り先に
流用すると **rayout 側へ送ってしまう**（実際に 1.6GB 送ってしまい purge で回収した）。
`push_remote` を省略すると `drive_remote` にフォールバックする実装なので、
**`local_paths.json` に `push_remote` を必ず書く**。実行ログの 1 行目に送り先 remote を
出しているので、起動直後にそこを見る。

**実機で確認済み（2026-08-31）**: **synbai311 へのバックフィル完走**
（approved 416 件 1.42GiB ＋ raw 872 件 2.95GiB ＝ 計 4.37GiB、14:41→18:2x の約 3.7 時間。
実効 0.25〜0.43MB/s）／生成中の増分が次の周回で拾われること（approved 210→323→416）／
二重起動の拒否／ログが行バッファで実時間に出ること／rayout の資格で synbai311 の
フォルダへ書けること／誤送信分の purge が Colab 時代の 59 フォルダを巻き込まないこと。
**未確認はスマホの Drive アプリでの見え方だけ**。

**1 周が長い**: 初回は 1 パスに 3.7 時間かかった（`push_interval_sec` は「パスとパスの間隔」で
あってパス自体の長さではない）。ローカルの approved と Drive の件数がずれて見えるときは
**まだ同じパスの中**の可能性が高いので、`logs/push_outputs.log` の `--- 日時 ---` 行が
いくつ出ているかで周回数を見る。なお approved の件数が Drive のほうが 3 多いのは
日付フォルダごとの `manifest.jsonl`（在庫台帳）で、png は一致している。

**raw の「帰属不明」は正常な一時状態**: 画像は生成直後ではなく**検品セッション開始時**に
`_register_image` で登録されるため、長いバッチの実行中は `session_state.json` に載らず
帰属が取れない（実測: バッチ中に 87 件）。バッチ完了で解決するので、既定の「不明は送らない」で
取りこぼしは自然に回収される。恒久的に孤児のまま残るのは、`pending_images` から落ちた
古い分だけ（実測 20 件）。全部送りたいときだけ `"push_unattributed_to": "suzuki"` を設定する
（daisuke の画像を suzuki 側へ混ぜる可能性を承知のうえで）。

- **[ローカル GPU 版] 検品トンネルは ngrok → localhost.run（ssh）へ退避。チャンネル別 URL は鍵登録が必須（2026-09-06 実測）**:
  Smart App Control が **EV 署名済みの正規 ngrok すら実行拒否**するようになった（`WinError 4556`、
  CodeIntegrity ID 3077）。**Defender の除外は SAC には効かない**し、再ダウンロードも無意味
  （署名は Valid のままブロックされる＝ツール自体が評価対象）。代替は **Windows 内蔵 `ssh.exe` →
  localhost.run**（OS 同梱なので SAC の対象外）。cloudflared の quick tunnel は匿名アクセスが 403（既記載）、
  serveo は無料枠にブラウザ警告ページが出て SPA の fetch が壊れるので採らない。
  - **「急に」拒否された理由**: ngrok は 8/29 の起動以降ずっと動きっぱなしで、SAC は**新規起動しか判定しない**。
    8/29〜9/6 の間に起動試行が 1 度も無かったので、9/6 の再起動が 8/29 以来はじめての判定機会だった。
    CodeIntegrity ログ（5/28 まで 460 件）で ngrok 関連は 88 件・**最古が 2026-09-06 08:45:44＝その再起動**。
    再起動が原因ではなく再起動で発覚しただけ。評価がいつ変わったかは記録が無いので特定できない。
  - **★匿名の localhost.run は同一 IP に同じサブドメインを返す（実測）**: 3 本同時に張ると 2 本が同一 URL になり、
    別の回では 1 本目と 2 本目が同一かつ**前回の実行と同じドメイン**だった。つまり
    **匿名のままではチャンネル別 URL にできない**。`_start_review_tunnel_ssh` は重複時に張り直すが、
    3 回とも重複したらそのチャンネルは共有 URL に degrade する（＝壊れずに従来動作へ落ちる）。
  - **チャンネル別・固定 URL の唯一の手段＝鍵登録（2026-09-06 に登録済み・稼働確認済み）**（1 鍵＝1 サブドメイン）:
    `C:/synbai/.ssh/lhr_ed25519_{0,1,2}` を `DISCORD_CHANNEL_ID_LIST` の並び順で割り当てる
    （**0=daisuke / 1=suzuki / 2=masa**）。https://admin.localhost.run/ に 3 つの .pub を登録し
    `C:/synbai/.lhr_key_registered`（空ファイル）で有効化する。
    **マーカーが無い間は鍵を使わない**（未登録の鍵で繋ぐと `Permission denied (publickey)` になり、
    動いている匿名接続まで壊れる）。この「マーカーでゲートする」設計を外さない。
    実測: 3 本とも**別ドメイン**になり、3 本とも検品サーバに到達する。
  - **★★訂正（2026-09-07）: 鍵を登録してもドメインは固定されない。** 09-06 に「再接続しても同一ドメイン＝固定」と
    書いたが、**確認が約 1 分の窓しかなく誤りだった**。翌日つなぐと `authn: user … authenticated` と出て
    鍵は効いているのに**ドメインは毎回変わる**（実測: 09-06 の 3 本 → 09-07 は全て別ドメイン、
    さらに同日中の再起動でも変わる）。localhost.run の**無料枠は毎回ランダム**で、
    **固定ドメインは有料（$9/月・年払い、5 本同時・独自ドメイン or lhr.rocks サブドメイン）**。
    短時間の再接続でたまたま同じ値が返ることがあるので、**「2 回続けて同じ」を固定の証拠にしない**。
  - **ドメインが変わっても復帰できる形にした（2026-09-07・無料のまま）**: 再起動でドメインが変わると
    Discord に貼った検品リンクは必ず死ぬ。しかも `_review_sessions` が揮発だったので
    **セッションごと消えて `/review_link` も「進行中のレビューはありません」**になっていた（二重に死ぬ）。
    → ①**レビューセッションを session_state に永続化**（token とキューだけ。URL は `_review_base_url()` で
    読むたび作り直すので、ドメインが変わっても token は生きる）②**on_ready で未完了レビューの
    新しい URL をそのチャンネルへ貼り直す** ③**`/review`（新規・スラッシュ base 36 / unified 45）**で
    滞留している未判定画像からレビューを開き直せる（生成直後の自動レビューを待たなくてよい）。
    CLAUDE.md の旧記述「`_review_sessions` は保存しない（揮発）」はこの変更で**撤回**（無効になるのは
    URL であって token ではない、が理由）。
  - **孤児 ssh の掃除**: bot を強制終了すると `finally` が走らず ssh が残ってトンネルを掴み続ける。
    `_start_review_tunnel_ssh` の冒頭で psutil を使い、`localhost.run` かつ `-R 80:127.0.0.1:{port}` の
    ssh.exe を掃除する（ngrok 側の孤児掃除と同じ趣旨）。single-instance ロックがあるので
    他の bot のトンネルを巻き添えにすることはない。
  - **守ること**: ①ssh の stdout を読み捨てるスレッドを外さない（読まないとパイプが詰まって ssh が固まる）
    ②重複時の張り直し（最大 3 回）と共有 URL への degrade を外さない
    ③ウォッチドッグは `_review_ssh_procs` が全部生きている間 ngrok を叩かない（SAC に弾かれ続けるのを防ぐ）
    ④終了時の `finally` の ssh kill は `from pyngrok import` **より前**に置く
    （pyngrok の import が失敗しても ssh が残らないように）。

**[ローカル GPU 版] してはいけないこと:**
- **`local/` の生成物を手で編集しない**（`_gen_local_bridge.py` を編集して再生成。`repl_once` の件数 assert が壊れた箇所を教えてくれる）。
- **ノート（`synbai_discord_bridge_unified.ipynb`）をローカル対応で書き換えない**。ローカル化は下流の 2 段目でやる＝Colab/RunPod 版のロールバック経路を潰さない（`t_local.py` の N* が無改変を検査する）。
- **`pkill` / `apt-get` / `which` / `ln` / `fusermount` / `/content` / Jupyter マジックを local 側に戻さない**（`t_local.py` の W* が検出する）。とくに **`pkill` は Windows で `FileNotFoundError` になり `_launch_comfy()` が一度も成功しない**（`check=False` は実行ファイル欠如を防げない）ので、ポート基準の `_kill_stale_comfy()` を維持する。
- **`proc.send_signal(signal.SIGINT)` に戻さない**（Windows は SIGTERM / CTRL_C_EVENT / CTRL_BREAK_EVENT しか受け付けず `ValueError`＝常にハードキルに落ちる）。`_stop_proc_win()` の CTRL_BREAK → terminate → kill の 3 段を維持し、`CREATE_NEW_PROCESS_GROUP` 付き起動も外さない。
- **`--base-directory` を外さない / モデルを install 配下に置かない**（Desktop の更新で消える）。custom_nodes も `ComfyUI-Shared/custom_nodes` に置く。
- **top-level await を `async def` に包み直さない**（global が壊れる）。`run_bridge.py` の `PyCF_ALLOW_TOP_LEVEL_AWAIT` 実行方式を維持する。
- **ノード未導入時の案内文を bundle 前提に戻さない**（ローカルに bundle は無く「setup ノートを再実行して bundle を作り直せ」は実行不能な誤指示）。`GUIDANCE_REWRITES` が `setup_local.py` を指すよう書き換えている。
- **Discord トークンと 8188 の排他**: 同じトークンで Colab/RunPod の bot を同時に動かせない（後発が弾かれる）。**ComfyUI Desktop のアプリと bot も同時起動不可**。
- **rclone は `--drive-skip-shortcuts` を必ず付ける**（付け忘れると別アカウントのツリーを掴む＝過去の生成漏洩と同型の事故）。pull 後にサイズ照合する（0.5GB 切り詰め破損が `exists && size>0` をすり抜けた実績あり）。
- **Z-Image のモデルを引かない**（`z_image_turbo_bf16` / `qwen_3_4b` / `ae.safetensors`。2026-08-27 に廃止済み）。ComfyUI Desktop の `image_z_image_turbo` テンプレート（19GB）も**ダウンロードしない**。
- **Desktop の `autoUpdateComfyUI` を true に戻さない**（勝手に ComfyUI が上がって WF が壊れる。「動いたコミットをピンする」規律）。
- PC がスリープすると当然止まる（電源設定でスリープ無効化が必要）。
- **bridge 側の P0-1 ガード（`_drive_mount_mode == 'rclone'`）を復活させて Drive 同期の代用にしない**。
  あれは remote パスが `DRIVE_BASE` 由来になるため **Drive 直下に `C:` フォルダが生え**、
  `_drive_share_link` は `rclone link`（リンクを知る全員が閲覧できる公開リンク）を発行する。
  宛先を明示する `push_outputs.py` が正しい経路。
- **画像の送り先に `drive_remote` を流用しない**（それは rayout のモデル置き場）。
  必ず `push_remote`（synbai311）を使う。**両アカウントに同名の `synbai` があるので
  フォルダ名では判別できない** — `root_folder_id` で固定した remote を使うこと。
- **`push_outputs.py` で `rclone sync` / `move` / `delete` を使わない**（宛先を消す）。`copy` だけ。
  **`rclone link` も使わない**（公開リンク）。**`--drive-skip-shortcuts` を外さない**
  （rayout の root には同名 `synbai` が 2 つあり、付け忘れると別アカウントのツリーを掴む）。
- **`setup_local.py` の「既存 `local_paths.json` を土台にする」を戻さない**（2026-08-31 に発見した潜在バグ）。
  `detect_desktop()` の戻り値だけを `json.dump` すると、後から足した `drive_remote` /
  `drive_models_path` / `push_*` が**再セットアップで消え**、`pull_models.py` と
  `push_outputs.py` が黙って動かなくなる。

**実機の進捗（2026-08-29 稼働開始・E2E 完了）**:
- **稼働中**: bot（`Start-Process` で切り離し）+ ComfyUI + ngrok 2 エージェント。
  常駐タスク `SYNBAI Image Bridge` は State=Ready（**次回サインインが初検証**）。
- **速度（実測）**: 1024×1536 / 12 steps / 2-pass・FaceDetailer 込みで
  **初回 22-24 秒（モデルロード込み）→ 2 枚目以降 12.1 秒**。
  Pod（RTX PRO 4000 Blackwell）の実測 35-44 秒/枚（しかも `krea2_fast=1` で 2-pass と
  FaceDetailer を切った 8 steps）に対し **3 倍以上速い**。GPU 使用率は単発で既に 100%
  ＝**同時に 2 本流しても速くならない**（実測: 別ストリームを足すと合計が落ちる）。
  batch=2/4 は 1.10/1.13 倍にしかならず、改修コストに見合わない。
  **チェックポイント切替は毎回 +7.5 秒**（12GB の積み替え。2 チャンネルで違う ckpt を
  交互に使うと約 2 倍遅くなる。同じ ckpt に揃えるのが最大の効率化）。
- **モデル**: Drive から 26 ファイル取得。`rclone check --size-only` で
  **25 一致・サイズ不一致ゼロ**（差分 7 件は意図的に引いていないもの）。
  ckpt 3 本 / TE 1 / VAE 3 / Krea2 LoRA 15 / YOLO 4（**segm も入れて Detailer 二段が有効**）。
- **保存先**: 生成 `C:\synbai\data\outputs\{日付}\krea2\`、
  振り分け `...\approved\{daisuke|suzuki}\`（チャンネル別フォルダが実際に生成されている）。
  **bridge 自身は Drive に一切書かない**（`rclone lsd` で確認済み。監査 P0-1 のガードが効いている）。
  生成画像だけは別プロセス `push_outputs.py` が Drive へ送る（2026-08-31 追加・下記）。
- **検品**: ngrok 2 本で **チャンネルごとに別 URL**。両方とも外部到達を確認。
- **ComfyUI は 0.28.0（commit `700821e` / 2026-07-15）** — Desktop の standalone 同梱版。
  以前の記述「v0.34.2」は `installations.json` の `comfyVersionTag` を鵜呑みにした誤りで、
  実体は `comfyui_version.py` のとおり 0.28.0。**Pod との差として残っている変数**なので、
  画質の差が LoRA で説明できないときはここを疑う（git リポジトリなので切替・ロールバック可）。
- **未検証**: ログオン自動起動（タスクは `LastTaskResult 267011` ＝一度も走っていない）／
  長時間の連続稼働／watchdog による ComfyUI 自動復帰。

**Pod との画質差は LoRA で説明できた（2026-08-29）**: 「同じ条件なのに破綻する」の切り分けは
**生成画像の PNG に埋まっているワークフロー**（`Image.open(p).info['prompt']`）を読むのが速い。
実機で比較したところ **KSampler・2-pass・FaceDetailer・解像度は完全一致**で、
違うのは LoRA だけだった（Pod = `rank32_s3000_260812_101619` @0.7 + `rank32_s3000_260705_090544` @0.4 の
**2 枚チェーン**／ローカル = `3273399_epoch_9` @0.8 の 1 枚）。
**「前は良かった」と言われたらまず PNG のメタデータを突き合わせる**。推測で設定を触らない。

**2 チャンネル分離運用（Colab 2 アカウント運用のローカル再現・2026-08-29）**: Colab では
daisuke（synbai311 → rayout Drive）/ suzuki（rayout → synbai311 Drive）の 2 セッションに分けていたが、
その分離の実体は「①チャンネルごとに独立した会話・設定 ②保存先が分かれる ③2 GPU で並列」の 3 つ。
**①②はローカルの 1 bot で再現でき、③だけは GPU が 1 枚なので再現できない**（生成は直列になる）。
設定は `secrets.env` の 3 キーで完結する:

| キー | 書き方 | 効果 |
|---|---|---|
| `DISCORD_CHANNEL_IDS` | `111,222`（カンマ区切り） | 会話履歴・LoRA スタック・`/tune`・checkpoint・選択状態が**チャンネルごとに独立**（元から per-channel 設計） |
| `DISCORD_CHANNEL_LABELS` | `111=daisuke,222=suzuki` | 振り分け保存が `approved/{ラベル}/{日付}/{variant}/` に分かれる。**未設定なら従来どおり** `approved/{日付}/{variant}/` |
| `DISCORD_GUILD_ID` | `999`（別サーバーなら `999,888`） | 2 つ目以降のギルドにもスラッシュコマンドを複製同期する |

実装は `_gen_local_bridge.py`（ローカル 2 段目）にのみ入れてあり、**ノートと Colab/RunPod 経路は無改変**。
`_save_approved(..., label='')` は末尾追加の任意引数で、空なら 1 バイトも挙動が変わらない（`t_local.py` の C1〜C16 が検証）。
**してはいけないこと**: ラベル未設定時のフォールバック（`approved/{日付}/{variant}/`）を消さない／
ラベルのサニタイズ（パス区切り・改行の除去、40 字上限）を外さない（`..` や `/` で任意ディレクトリに書けてしまう）／
複数ギルド同期の `try/except` を外さない（片方のサーバーで失敗しても bot を落とさない）。
**生の生成画像（`data/outputs/{日付}/`）はチャンネルで分かれない** — ComfyUI が 1 プロセス 1 出力先のため。
分離されるのは検品後の `approved/` ツリー。

**振り分け（スワイプ検品）URL もチャンネルごとに分かれる（既存挙動・実装確認済み）**: ngrok のホスト名は
1 本だが、`_review_sessions` は **channel_id キー**でセッションを持ち、URL は `{base}/r/{token}` の
**セッション固有トークン**。`_h_img` / `_h_verdict` が `sid not in sess['queue']` で弾くので
**別チャンネルの画像は覗けず判定もできない**。進行中判定（`active`）も channel 単位なので
**2 チャンネルのレビューを同時進行できる**。Colab の「2 ngrok アカウント＝2 ホスト名」と同じ分離が
1 トンネルで成立する（違いはホスト名が同じという見た目だけ）。`t_local.py` の C17〜C21 が回帰で守る。
**ホスト名（ドメイン）も分けられる（2026-08-29 実装）**: `NGROK_AUTHTOKEN` / `NGROK_DOMAIN` を
**カンマ区切り**で複数書くと、`DISCORD_CHANNEL_IDS` に書いた**並び順で i 番目のドメインを i 番目のチャンネル**へ割り当てる
（`_review_tunnels: dict[channel_id, base_url]` + `_review_base_url(channel_id)`）。
ngrok 公式 pricing で確認した Free の実際の上限は **静的ドメイン 1 個 / アカウント・同時 3 エンドポイント・3 エージェント**
なので、**2 ドメイン運用は 2 アカウント分の authtoken が前提**（1 本しか書かなければ従来どおり全チャンネル同じ URL＝後方互換）。
pyngrok 8.1.2 は `connect` / `kill` / `get_ngrok_process` / `get_tunnels` が `pyngrok_config` を受けるので、
**`config_path` をトンネルごとに分けてエージェントを別プロセスで立てる**（旧記述の「`ngrok.kill()` が全部殺すので 2 本立ては壊れる」は
`pyngrok_config` を渡さない実装での話＝解決済み）。死活監視・後始末も全エージェントを走査する。
**してはいけないこと**: `_review_base_url()` の 1 本目フォールバックを外さない（割当漏れのチャンネルで URL が空になる）／
`ngrok.kill()` を `pyngrok_config` 無しの 1 回だけに戻さない（片方のエージェントが残る）／
`DISCORD_CHANNEL_ID_LIST`（順序付き）を set の `DISCORD_CHANNEL_IDS` で置き換えない（**set は順序を失いドメイン割当がずれる**）。
**注意**: ドメインを分けても**セキュリティ境界は token のまま**（ドメイン B の URL にチャンネル A の token を付ければ開ける）。
分離の実体は `sess['queue']` 照合であって、ドメインは見た目の分離。

**全体監査で潰した不具合（2026-08-29・Explore×3 + 実機確認）— 巻き戻さない**:
移設当日の修正が「実機で踏んだものへの後追い」だったため、
Windows 移植性 / 破棄セルとパッチ健全性 / 運用と失敗モード の 3 方向で全体監査した。
**すべて `_gen_local_bridge.py` の `repl_once` で入れてあり、ノートは無改変**（md5 不変を毎回確認）。
回帰テストは `_tests/t_local.py` の **U1〜U29**。

| # | 症状 | 直し方（外さない） |
|---|---|---|
| **P0-1** | `IS_COLAB=False` かつ `DRIVE_KIND="mydrive"` で **session_state の rclone push が常に真**。`_mark_session_dirty()` は 30 箇所超から呼ばれる。**rclone を PATH に入れた時点で Drive 直下に `C:` というゴミ階層が生える**。`_drive_share_link` も同型で、24MB 超の画像に **`rclone link`（リンクを知る全員が閲覧可）** を発行する | 両方に `and globals().get('_drive_mount_mode') == 'rclone'` を足す。ローカルは `'plain'` なので必ず skip。**この 2 つのガードを外さない** |
| **P0-2** | `await bot.start()` の例外を print するだけで**再送出していない**ため、`run_bridge.py` からは「正常終了」に見え、**指数バックオフが一度も発動しない**。守れていたのは起動シーケンスの失敗だけで、運用で最も起きる Discord 接続断では黙ってプロセスが消えていた | bridge が `globals()['_bridge_restart_needed']` に理由を入れ、`run_once()` がそれを見て `RuntimeError` を投げる。**intent 不足と KeyboardInterrupt は従来どおり正常終了扱い**（再起動しても直らない設定ミスで無限再起動させない） |
| **P0-3** | `Popen(text=True)` に `encoding=` が無く既定が **cp932**。ComfyUI が吐く UTF-8 でデコード/エンコードに失敗すると `_pump` スレッドが死に、**パイプが詰まって ComfyUI が write でブロック（無言ハング）**。プロセスは生きて HTTP も応答するので watchdog も検知できない | `encoding='utf-8', errors='replace'` を明示し、**`_pump` のループ本体全体を try で包む**。`run_bridge.bat` の `PYTHONUTF8=1` だけに頼らない（直接起動で即武装する） |
| **P0-4** | `/pose` が `f'/tmp/pose_{cid}.png'` 決め打ちで **Windows では 100% 失敗**。仮に `C:	mp` を作っても ComfyUI の `LoadImage` は **input からの相対名しか受け付けない**ので直らない | `os.path.join(COMFY_DIR, 'input')` へ置いて**相対名を返す**（同ファイルの `_krea2_resolve_ref_image` と同じ作法）。**`/tmp` を復活させない** |
| **P1-1** | `_launch_comfy` は毎回 `_kill_stale_comfy(8188)` で**無条件 kill** するため、タスク起動と手動起動が重なると **ComfyUI を相互に殺し合い**、約 5 分で両方が再起動を諦める。Discord も同一トークン 2 接続で **1 メッセージに 2 回反応** | `run_bridge.py` に PID ロック（`.bridge.lock`）。既存 PID が生きた python なら**即終了**（kill も再起動もしない）。**psutil で名前まで見て PID 再利用を弾く**。psutil 不在なら通す（ロックで起動を止めない） |
| **P1-2/3** | 常駐起動のログがどこにも残らない／ログオン直後はネットワーク未準備で Discord 接続に失敗しうる | `run_bridge.bat` が `logs/bridge_stdout.log` に追記（前回分は `.1` に退避）。トリガーに `$trigger.Delay = 'PT1M'` |
| **P1-4** | `log_f` を `_launch_comfy` のたびに開いて**閉じていない**。Windows では稼働中のログを削除・ローテートできなくなる | 再代入の直前に旧ハンドルを close |
| **P2-1** | **krea2 の学習 JSON だけ `open()` の encoding が抜けていた**（z_image 側は明示済み＝書き漏らし）。読み込み失敗は `except: []` で握られるため、**蓄積した学習例が黙って全消失する** | 4 箇所に `encoding='utf-8'`（`_LEARN_JSON_PATH_KREA2` / `_DISTILL_JSON_PATH_KREA2` の読み書き） |
| **P2-2** | ユーザー LoRA の `copytree` が `_kill_stale_comfy` より**先**に走る。Windows は mmap 中のファイルを上書きできず `PermissionError` で**途中まで**しかコピーされない（LoRA 一覧が欠ける） | サイズ比較の**差分コピー**に変更（毎起動の全上書きも解消） |
| **P2-3/4** | 検品サムネイル（`_review_thumb`）に**削除経路が皆無**で画像 1 枚につき 1 ファイルが永久に残る／ログにローテーションが無い | 起動時に 7 日より古いサムネを掃除。`comfyui.log` が 50MB 超なら `.1` へ退避 |
| **P3-1** | `_gen_local_bridge.py` の**スライス置換に件数検査が無い**。`_review_watchdog_stop = False` は cell8 に 2 回出現し、順序が入れ替わると `c8[大:小]` が空文字列 → `replace('', NEW, 1)` が**先頭に挿入して古い関数を残す**（エラーにならない） | 先頭一致・行数・`def` の個数を assert |
| **P3-2** | `/content/drive/MyDrive/` 置換と `GUIDANCE_REWRITES` が素の `.replace()` で、上流の文言が 1 文字変われば**黙って no-op** | `_replace_checked()` で件数を数え、**一度も当たらなかった置換を生成時に警告**する |

**実機検証で追加で踏んだ 2 件（bat 固有・2026-08-29）**:
| 症状 | 直し方 |
|---|---|
| `run_bridge.bat` に**日本語コメントを足したら `'に退避して' は認識されていません`** で行が壊れた。cmd は .bat を **OEM コードページ（cp932）で読む**ため UTF-8 の日本語が化け、化けた結果に区切り文字が現れると行が割れる | **bat に足す行は ASCII だけにする**（既存の日本語行は以前から動いているので触らない） |
| bat で `>> bridge_stdout.log` すると、**2 つ目のインスタンスがログを開けず bat 段階で落ち、単一インスタンスガードに到達できなかった**（Windows は同一ファイルへの追記リダイレクトを共有できない） | **bat ではリダイレクトしない**。`run_bridge.py` が**ロックを取れた後に** `_Tee` でコンソールとログの両方へ流す。**この設計を bat のリダイレクトに戻さない** |

**検証で確認できたこと**: 二重起動は「既に bridge が起動しています (PID …)」で即終了し、
**1 つ目の ComfyUI(8188) も検品サーバ(8189) も無傷**／Drive 直下に `C:` フォルダは生えない／
`[comfy] Prompt executed in 10.46 seconds` が流れ続ける（pump 生存）／
**生成ハッシュが監査前と完全一致**（`2b1b3b19af9fc0e8` / `bdc3047b9edeb904`）＝修正が生成経路を変えていない。
`ultralytics/segm/` を manifest に追加して **Detailer 二段が「無効」→「有効」に**（Pod との差がもう 1 つ解消）。
Drive 全モデルの `rclone check --size-only` は **25 一致・サイズ不一致ゼロ**（差分 7 件は意図的に引いていないもの）。

**監査で「問題なし」と確定した項目**（再調査しない）: 破棄した cell2/cell7 からの取りこぼしはゼロ
（symtable で未定義グローバルを厳密抽出。残る 4 件は `globals().get` ガード済みか、
ノート由来の既存バグ〔`cmd_generate_krea2` の `channel` 誤記・try で握られる〕）／
`os.symlink` の使用なし／`shell=True` なし／Linux 専用コマンドの呼び出しなし／
`os.replace` の使い方は正しい／`/content` の残存ゼロ。

**意図的に直していないもの**: `Failed to initialize database`（sqlite。生成経路は使わない。ただし
ComfyUI 自身が「将来 DB は必須になる」と警告＝版を上げるときに再評価）／
`person_yolov8m-seg.pt` 不在（股間 Detailer の二段目が片肺）／
yahuoku 用 LoRA 3 本の不在（z_image は廃止済みで既定は krea2）。

**モデル取得（rclone）の実機知見（2026-08-29）**:
- **回線が約 2.5 MB/s で飽和している**（実測: rclone 単独 2.67MB/s → 別ストリームを足すと合計 1.84MB/s に低下）。
  **並列化しても増えない**ので `--transfers` を上げる意味は無い。全 51GB で約 5.5 時間。
  そのため `models_manifest.txt` は **第1陣（本体+TE+VAE 18.6GB）→ 第2陣（LoRA/YOLO/Wan VAE 6.0GB）→
  第3陣（差し替え ckpt 26.4GB）** の順に並べてある。**この順序を崩さない**（第1陣だけで生成できる）。
- **★`gdrive:synbai` は 2 つの別フォルダに解決した（既知の罠が実際に発生）**。rayout の Drive ルートに
  `synbai` が 2 つあり、当たりは `1xFVRoQYEKLC5qRfktV2P4xJu6T5E8Vc9`（`unified_bridge` を持つ方）、
  外れは `1pkqu69S-Px7ePRQ75rHTvnRaxNqfcf-y`（`krea2_lora_train` のみ）。`--drive-skip-shortcuts` は
  **実フォルダの同名重複には無力**。→ 当たりの `root_folder_id` を固定した remote **`synbai`** を作り
  （既存 `gdrive` は無傷・token 流用・`rclone.conf` はバックアップ済み）、`local_paths.json` の
  `drive_remote` / `drive_models_path` で指す。**フォルダ名で参照する運用に戻さない。**
- **manifest に書いてあった `harukiMIX_kr2V20Int8Convrot.safetensors` は Drive に存在しなかった**。
  実在は krea2_turbo / RedMix / 1125AsianUtopian / graamJuicyMerge / darkBeast / redcraft22ernieRedmix の 6 本。
  **manifest には実在するものだけを書く**（存在しない名前は pull が失敗する）。
- **行末インラインコメントで pull が全滅した**（パスが `...safetensors   # 12.24 GB` になった）。
  `load_manifest()` が `' #'` 以降を落とすよう修正済み。`t_local.py` の **M6/M7 が manifest を実際に
  パースして検査する**（コメント・空白の混入と項目数）。
- **`find_rclone()`（PATH 非依存の解決）を外さない**: winget は User PATH に登録するが、
  開いているターミナル（VS Code 統合ターミナル等）には反映されず `rclone` が見つからない。
  `shutil.which` → `C:/synbai/rclone.exe` → WinGet Packages → WinGet Links → Program Files の順に探す。
- rclone が「**共有 client_id は 2026 年中に停止する**」と警告する。いずれ自前 client_id が必要。
- pull 後は必ず `rclone check --size-only --one-way` でサイズ照合する（0.5GB 切り詰め破損が
  「存在するしサイズ>0」をすり抜けた実績があるため）。

**★ngrok を複数本立てるときの罠（2026-08-29 実機・半日溶かした）**:
チャンネルごとに別の検品 URL を出すため authtoken 2 本で 2 エージェントを立てたが、
**必ず 1 本目が起動直後に死ぬ**（片方の URL が `ERR_NGROK_3200 オフライン`）。
`Your account is limited to 3 simultaneous ngrok agent sessions` が出るので
アカウント側の問題に見えるが、**それは症状であって原因ではない**。
token 単体で試すと問題なく張れる ＝ **アカウントは無実**。真因は pyngrok の実装:

```python
_current_processes[pyngrok_config.ngrok_path] = ngrok_process   # pyngrok/process.py:422
```

**pyngrok はエージェントを `ngrok_path`（実行ファイルのパス）でキーにする**。`config_path` を
分けても同じ `ngrok.exe` を指す限りキーが衝突し、**2 本目の前に呼ぶ `ngrok.kill(pyngrok_config=cfg1)`
が 1 本目を殺す**。対処は **トンネルごとに `ngrok.exe` を複製して `ngrok_path` を分ける**
（`agent0.exe` / `agent1.exe`）＋ エージェント API の既定ポート 4040 も衝突するので
config に `web_addr: 127.0.0.1:404{i}` を書き分ける。**この複製と web_addr 分離を外さない。**
- **複製先は Defender の除外対象と同じフォルダ配下（`%LOCALAPPDATA%
grok\`）に置く**。
  別の場所（`C:\synbai\logs
grok0\`）に置いた瞬間 PUA 保護に消され、除外を入れた意味が無くなる（実機で踏んだ）。
- **Defender の PUA 保護が `ngrok.exe` を削除する**。管理者で
  `Add-MpPreference -ExclusionPath "$env:LOCALAPPDATA
grok"` を 1 回。
  bridge は削除を検知すると `.ngrok_blocked` マーカーを書いて**以後 ngrok に触らない**
  （毎回 50MB 落として毎回消される無限ループを防ぐ）。除外を入れたらこのマーカーを消す。
- **`NGROK_AUTHTOKEN` と `NGROK_DOMAIN` は同じ並び順で同一アカウントのペア**にする。
  ずれると `This domain is reserved for another account`（ERR_NGROK_320）。
  `.ngrok.app` は**有料プラン専用**で Free では拒否される（Free は `.ngrok-free.dev`）。
- **強制終了すると `ngrok.exe` が孤児として残る**（`finally` の kill は正常終了時のみ）。
  溜まると Free 枠を食い潰すので、起動時に親 PID で除外しつつ掃除する。
- **ウォッチドッグの再接続は 1 時間 5 回まで**。無制限だと失敗のたびに新セッションを作って
  枠を食い潰し、永久に張れなくなる（実機で 45 秒ごとに 11 回リトライした）。
- **エージェントは起動に成功した後で死ぬことがある**。`_review_base_url` は配る直前に
  `_live_review_urls()` で生存を確認し、死んでいれば生きている方へ寄せる
  （**オフラインの URL を Discord に投稿しない**ため）。

**孤児掃除は `agent<数字>.exe` も対象にする（2026-08-30 実機）**: トンネルごとに `ngrok.exe` を`agent0.exe`/`agent1.exe` として複製したのに、起動時の孤児掃除は実行ファイル名を `ngrok.exe` と完全一致で見ていたため**複製したものを一切掃除できなかった**。bot を強制終了すると旧エージェントが4040/4041 を握ったままになり、新 bot が「ngrok を 1 本も張れませんでした」になる（実機で発生）。名前を `ngrok.exe` 完全一致に戻さない。誤爆防止に実行ファイルのパスも確認する（取れない環境では名前だけで判定）。

**bot を「私のシェルの子」として起動しない（2026-08-29）**: `cmd /c run_bridge.bat` を
バックグラウンドで起こすと、**親のタスクが終わった時点で bot も道連れ**になる
（ロックは正常解放されるので事故に見えない）。常駐させるなら `Start-Process` で切り離すか、
タスクスケジューラから起こす。

**常駐化（2026-08-29 実機・登録済み）**: `install_autostart.ps1` でタスク `SYNBAI Image Bridge`
（ログオン時トリガー・State=Ready）を登録済み。**`schtasks /Query` を存在確認に使わない** —
タスクが無いだけで stderr を出し `$ErrorActionPreference='Stop'` に引っかかってスクリプトごと止まる
（実機で踏んだ）。`Get-ScheduledTask -ErrorAction SilentlyContinue` で判定する。
電源は **AC のスリープが既に「なし」**（`STANDBYIDLE` AC=0）なので追加設定は不要。

**生成スモーク `C:\synbai\smoke_generate.py`（2026-08-29 追加）**: Discord を介さず ComfyUI へ直接
最小 Krea2 WF（`_build_krea2_wf` と同じ骨格・2-pass/FaceDetailer/LoRA なし）を投げる。
**「画像が出た」で終わらせず、プロンプトを変えて出力ハッシュが変わることまで確認する**
（同一なら異常終了）。`--bench` で定常時の 1 枚あたり秒数を測る＝ここで初めて速度を数値で言える。

**Desktop インストーラは当てにしない（2026-08-29 実機）**: Desktop v1.0.46 の環境ダウンロードが
1.89GB/2.31GB で停止し（20 秒で 0 バイト・CDN 側は 2.2MB/s で範囲取得可＝回線ではなくダウンローダの問題）、
その後 **`installations.json` からローカルインストールのエントリごと消えた**（残るのは Comfy Cloud のみ）。
復旧は ①`curl -C -` でキャッシュの 7z を再開ダウンロード（`dl-meta` の `expectedSize` とバイト一致を確認）
②Desktop 同梱の `7za.exe`（`resources/app.asar.unpacked/node_modules/7zip-bin/win/x64/`）で
`ComfyUI-Installs/synbai` へ展開（中身は `ComfyUI/`＝main.py と `standalone-env/`＝python.exe）。
この経緯を踏まえ **`setup_local.py` の install ルート解決は 3 段**にしてある
（`SYNBAI_COMFY_INSTALL` 環境変数 → `installations.json` の `installPath` → `ComfyUI-Installs/` 直下の走査）。
**この 3 段を `installations.json` 一本に戻さない**（Desktop がエントリを落とすと検出不能になる）。
なお起動ログに `Failed to initialize database ... unable to open database file`（sqlite）が出るが、
**サーバは起動し `/object_info` も生成も通る**。将来 ComfyUI が DB を必須化したら対処が要る。

### ローカル GPU 版（RTX 5090 / Windows）— MiniMax H3 動画（2026-08-30 新規）

> **【2026-09-18】この Discord bot も廃止した**。H3 動画は `h3_server`（`h3_core.py`）+ アプリに移植済み。
> `_gen_local_h3.py` / `local_h3/` / `C:/synbai_h3/bridge_body_h3.py` / `run_bridge_h3.*` /
> `install_autostart_h3.ps1` / `g2_dry_run.py` は削除済み。
> 以下は **ComfyUI v0.34.0 のピン・venv・モデル・LoRA の経路・連結（長尺）の配線・実測速度**の記録として読む。
> `C:/synbai_h3/{ComfyUI, comfy_base, venv, models_cache, data, bin}` と `local_paths_h3.json` は**現役**。

MiniMax H3 の Discord bridge を **Colab / RunPod からローカル GPU へ移した版**。画像 Krea2 の
`local/`（2026-08-29）と同じ「2 段生成」方式で、`synbai_discord_bridge_minimax_h3.ipynb` は**無改変**のまま
下流で機械変換する。

**なぜローカルにしたか**（RunPod と比較して決めた・順に重い）:
1. **ライセンスの地域制限** — H3 Community License は **EU / UK / 韓国 / 米国を除外**（使用も出力販売も）。日本は全面 OK。手持ち Pod-3 は EU-RO-1 で、RunPod の主力リージョンは US と EU。
2. **コスト構造** — 画像 Krea2 は 12.1 秒/枚だが H3 は分オーダー。時間課金 $1.99/hr が最も刺さる。
3. **永続性** — C: 空き 1,693GB。Colab は毎セッション再取得、RunPod は volume quota と「A100 は stop すると失う」。
4. **最大の難所が解決済み** — Desktop 同梱の **torch 2.12.1+cu130 / capability (12,0)** を実測確認（`MATMUL_OK`）。RunPod で毎回踏む cu124→cu128 昇格ガードが要らない。

**H3 は RunPod で一度も動かしていない**（実機記録 3 件はすべて Colab の RTX PRO 6000）ので、どちらへ行っても新規構築だった。

| 項目 | 値 |
|---|---|
| 生成 | **`_gen_local_h3.py`（真実のソース）** → `local_h3/` 7 ファイル。配備先は `C:/synbai_h3/` |
| 採用セル | ノート 7 セルのうち **cell1/3/4/5/6**。cell0(md) と **cell2（688 行の環境準備）は破棄** |
| cell2 破棄の根拠 | **AST で機械検証**（`assert_cell2_droppable`）。cell2 のトップレベル束縛 169 個が後続セルから 1 つも読まれていないことを**生成時に**確認する。将来 cell2 のヘルパーを呼び始めたら実行時 NameError ではなく**生成が落ちる** |
| ComfyUI | **H3 専用 clone**（`C:/synbai_h3/ComfyUI`・**タグ `v0.34.0` でピン**）。Desktop の v0.28.0（画像 Krea2 が 1,041 ノードで実機検証済み）には触らない |
| Python | `C:/synbai_h3/venv` を `uv venv --system-site-packages` で作る＝**torch 2.12.1+cu130 を継承**（3.5GB 再取得なし）。追加パッケージは venv 側だけに入り base を汚さない |
| base-directory | `C:/synbai_h3/comfy_base`（**ComfyUI-Shared と分ける**）。共有すると 0.28.0 側が H3 用ノードをロードしてしまう |
| ポート | **8288**（8188 は画像 Krea2）。`_kill_stale_comfy(8288)` はポート基準なので構造的に相手へ届かない |
| モデル | **RedCraft Hybrid H3 A2A beta2**（Civitai 22.0GB int8・fl2va）+ 素の r2v int4 15.1GB + **Heretic TE 26.4GB** + video/audio VAE ＝ **約 72GB / 回線 2.5MB/s で約 8.2 時間** |
| sampler | **euler + beta**（元ノートの `res_multistep` + `simple` から変更）。`local_paths_h3.json` で戻せる |
| Turbo | 既定 ON。**drbaph の変換済み LoRA**（`models/loras` に置くだけ・専用ノード不要）を経路別に選ぶ。実体が無ければ自動で 20 step に戻る |
| LoRA | `/lora lane:<fl2va\|r2v> name: strength:` のスタック（セッション横断・JSON 永続）。**経路に合うものだけ候補に出す** |
| スラッシュ | **11 個**（元の 8 + `/lora` `/lora_list` `/lora_clear`） |
| 常駐 | `run_bridge_h3.py`（PID ロック `.bridge_h3.lock` / 指数バックオフ / `_bridge_restart_needed`）+ `install_autostart_h3.ps1`（タスク名 `SYNBAI H3 Video Bridge`） |
| テスト | ~~`_tests/t_local_h3.py`~~ **2026-09-18 に削除**（対象の `local_h3/` が消えたため）。現在の H3 の回帰は `t_h3_core.py` / `t_h3_server.py` / `t_studio_gpu.py`。 |

**RedCraft の Beta1 と Beta2**: Beta1「众神归位」(8/13) が A2A の土台（首帧・尾帧・上下文参考の「三通」＋マルチモーダル出力、kijai Ref2V / LightX2V Turbo / sexgod1979 の FL2V NSFW チューニングを取り込み）。**Beta2 (8/24) は そこに LTX2.5 distilled を 2K 高精細化として融合し、音声バグを解消**したもの＝上位互換。作者実測は **RTX 5090D で 2K 8 秒 ≒ 120 秒**、CFG 1.0–1.5 / H3 6–8 steps + LTX 8–15 steps。

**int8 ConvRot は ComfyUI core ネイティブ**（PR #14636）— 「標準の `adaln_t_table` レイアウトで**未改変の ComfyUI でロードでき、core パッチもカスタムノードも不要**」。→ RedCraft は `UNETLoader` で読むだけで、`ComfyUI-MiniMax-ContextIR` も GGUF ローダーも要らない。カスタムノードは**長尺連結の `ComfyUI-H3-Motion-Context` 1 個だけ**。

**LoRA の経路（今回の設計の肝）**: 作者が混用を明確に禁じている。AfterMidnight(ref2va) は "use only ref2va trained loras"、NaughtyTimes(fl2va) は "use the pruned int8 … first frame last frame model"（ref モデルではない）＋"dont go over 0.5 strength"。

| 経路 | コマンド | 主な LoRA | ライセンス |
|---|---|---|---|
| `r2v` | `/h3ref` | AfterMidnight sexytime v1.2（strength 1.0） | apache-2.0 |
| `fl2va` | `/h3` `/h3t2v` `/h3long` | NaughtyTimes pruned r128 v2（≤0.5）/ PinkFluffyBunny（0.5） | 商用可 / apache-2.0 |
| Turbo | 両方（`H3_TURBO` が扱う・`/lora` には積まない） | drbaph の ref2v 4step / lightx2v の fl2v 8step | apache-2.0 |

**[H3 ローカル版] してはいけないこと:**
- **`local_h3/` の生成物を手で編集しない**（`_gen_local_h3.py` を編集して再生成。`repl_once` の件数 assert が壊れた箇所を教える）。**元ノート `synbai_discord_bridge_minimax_h3.ipynb` もローカル対応で書き換えない**（`t_local_h3.py` の N* が無改変を検査する）。
- **Desktop の ComfyUI（v0.28.0）と `ComfyUI-Shared` を H3 に共有させない**。`ComfyUI-H3-Motion-Context` は**生きた ComfyUI コードにパッチを当てる**設計なので、0.28.0 側にロードされると間違った core を書き換える。
- **`COMFYUI_COMMIT` を HEAD に戻さない**。H3 ノードは `57500fc`(8/3 初出) → `bdcb886`(8/6 音声サンプラー修正) → `e01fb4c`(8/13 `MiniMaxH3AddGuide`) の 3 コミットで、**タグ `v0.34.0`(8/26) が 3 つとも含む**。G1〜G3 が通ったら `--freeze` で SHA に固定する。
- **ポートを 8188 に戻さない**（画像 Krea2 と殺し合う）。生成物に `8188` が 1 つも無いことを `t_local_h3.py` の W14 が検査する。
- **`/tmp` の書き込み側と rmtree ガード側は必ず対で直す**（片方だけだと掃除が黙って止まる。X1/X2 が両方を検査する）。
- **必須モデルゲートを bridge から外さない**（「bot は上がったが生成が 400」を構造的に潰すのが目的なので、pull 側にあっても意味がない）。
- **`--lowvram` を既定にしない**（全モジュール offload で生成が壊滅する）。`--reserve-vram 1.0` だけを入れてある。Heretic TE 26.4GB が 31.8GB に載らなかったときは `local_paths_h3.json` の `te_mode` を `int4` にする（ログに `CUDA out of memory` が出れば bridge が自動で降格して再起動する）。**int4 TE は stock の量子化＝検閲版**（拒否 99/100）なので、載るなら Heretic のまま使う。
- **Turbo LoRA を `H3_LORAS` に入れない**（`H3_TURBO` 系が扱う＝二重適用になる）。**larryvrh の生 LoRA と Civitai 2838852 は専用ローダーが要るので採らない**。
- **RIFE TensorRT を採らない** — **CC BY-NC-SA 4.0＝非商用のみ**。加えて RTX 5090 で「2 回目以降 flicker」の issue #16 がワークアラウンドのまま close、engine は GPU アーキ固有で毎回ビルド。既存の ffmpeg minterpolate 実装のままにする。
- **NSFW LoRA を再配布しない**（DL して使うだけ。Blackfrost はライセンス違反でテイクダウンされた）。`EllaPriest45/MinimaxH3_Actions` は**ライセンス宣言が無いミラー**なので一次ソースにしない。Cowgirl Position (Civitai 2882639) は **allowDerivatives=false・商用は RentCivit のみ**。
- **画像 bridge と同時に起動しない**（GPU 1 枚）。`run_bridge_h3.py` が `C:/synbai/.bridge.lock` を見て、画像 bridge が生きていたら起動せずに終了する（**相手を自動 kill はしない**）。**Discord トークンも別の Bot アプリにする**（1 トークン 1 セッション。setup がトークン一致を検出したら停止する）。
- **`_compat_block.py` を編集しない**（6 ノートが依存）。`SECRETS_ENV_FILE` を `C:/synbai_h3/secrets.env` に向けるだけにする。
- **★Autogrow（参照スロット）は `/object_info` と実行時スキーマが違う（2026-09-01 実機・v0.34.0 でソース確定）**。
  `/object_info` が返すのは `INPUT_TYPES()` の **展開前**＝グループ名 1 個
  （`"ref_images": ["COMFY_AUTOGROW_V3", {"template": {"prefix": "ref_image_", "max": 9}}]`）。
  実行と検証では `execution.py:165 / :883` が `get_finalized_class_inputs(INPUT_TYPES(), inputs)`
  を呼び、`_expand_schema_for_dynamic` が **prompt の実キーを見て** `ref_image_0..` を
  `optional` に展開する。→ **フラット名の直置きが正**（⑨ のとおり）で、`/object_info` に
  無くても通る。**この非対称を知らずに突合すると検査が逆に働く**:
  正しいフラット名を `unknown_inputs` と誤報し、黙って捨てられるグループ名は
  スキーマに在るので素通しする。`_h3_schema_issues` と `dry_run_h3` の
  `ref_keys_not_in_schema` は **Autogrow を理解する実装（`_autogrow_ok` / `_n136_known`）を外さない**。
- **`_h3_ref_slot_names` の fallback は `spec[1]["template"]["prefix"]` を読む**（同日）。
  `spec[1]["prefix"]` だけ見ると prefix が取れず、**`ref_videos` / `ref_audios` が空リスト**になり
  motion 動画と voice 音声の参照が**黙って落ちる**（画像だけハードコードの保険で救われていた）。
- **`MiniMaxH3MotionContext` の入力名は版で違う（2026-09-01 実機・要対処）**。v0.34.0 同梱版の実スキーマは
  required=`conditioning`/`vae`/`latent`/`context_length`(COMBO 22,5,39,56)/`audio_context_length`(INT)、
  optional=`context_frames`/`context_latent`/`audio_vae`/`context_audio`。
  こちらが送っている `encode_mode` / `anchor_mode` / `audio_mode` / `crop` は**どれも存在しない**。
  つまり ㉑ の「`audio_mode` を `"ref"` にしない」という指針は**この版では no-op**（設定しても効かない）。
  `/h3long` を触るときに実スキーマへ合わせること。`/h3ref` には影響しない。
- **`pull_models_h3.py` の curl / aria2c からブラウザ UA を外さない**（2026-09-01 実機）。
  **Civitai の Cloudflare は curl / urllib の既定 UA を 403 で弾く**。トークンが正しくても
  落ちるので、**403 を見てトークンを疑う前に UA を疑う**（実機では query 方式・Bearer 方式・
  無認証の 3 通りとも 403 → UA を付けたら 3 通りとも 200 だった）。
  CLAUDE.md には Discord トークン検査で同じ罠の記録が既にあった＝**このバグクラスは繰り返している**。
- **`dl_hf` の `DL_PATH=` 取り出しを部分一致に戻さない**（2026-09-01 実機）。
  子プロセスが失敗するとトレースバックに**ソース行 `print("DL_PATH=" + p)` が出力され**、
  部分一致だとそれを結果パスと誤認して `os.path.getsize('" + p)')` で
  **スクリプト全体が落ちる**（実機で残り 11 件を取り逃がした）。
  行頭一致 + `os.path.exists()` の二重確認にすること。
- **モデル取得ループの per-file try/except を外さない**（同日）。
  8 時間の DL の途中で 1 本が例外を出すと残り全部を失う。失敗は集計して最後に列挙し、
  再実行で続きから再開できる状態を保つ。
- **`pull_models_h3.py` の CIVITAI_TOKEN 解決を環境変数だけに戻さない**（2026-09-01 に発見）。
  設定ヘッダ（`bridge_body_h3.py` の前半）に `CIVITAI_TOKEN` という**変数は存在しない**ので
  `cfg.get('CIVITAI_TOKEN')` は必ず None になる。環境変数任せだと **RedCraft（主モデル 22GB）が
  警告 1 行で skip され、8 時間かけた最後に「/h3 が動かない」と分かる**。
  `read_secrets_env()` で `C:/synbai_h3/secrets.env` を読むこと。
  **Civitai を予定していてトークンが無ければ 1 バイトも落とす前に落ちる**ガードも外さない。
- **`setup_local_h3.py` の共有キー引き継ぎを「末尾に追記」に戻さない**（2026-09-01 実機）。
  `_secret()` は `os.environ.setdefault()` で読むので **先に出た行が勝つ**。
  テンプレートの空行（`XAI_API_KEY=`）が先にあるところへ実値を追記すると、
  **引き継いだキーが 4 件とも無効になる**。「空の行をその場で埋める」＋
  「重複キー行を畳む」方式でしか直らない。実機で 4 件とも `読めた` を確認済み。
- **venv に紛れ込んだ torch を剥がすステップを外さない**（2026-09-01 実機）。
  **uv も pip も `--system-site-packages` の継承を依存解決に使わない**ので、
  requirements から torch 系 3 行を除外しても `kornia` 等の依存経由で
  venv 内に torch が入る（実機で `torch==2.13.0` / `torchvision==0.28.0` が侵入）。
  venv 側に実体ができると継承した 2.12.1+cu130 を shadow し、
  **PyPI の Windows 版 torch は CPU ビルドなので Blackwell で CUDA が死ぬ**。
  依存導入の直後・CUDA 再検査の**前**に剥がすこと（順序が逆だと意味がない）。
- **`setup_local_h3.py` の共有キー引き継ぎを `else:` に戻さない**（同日発見）。
  `secrets.env` が既にある場合だけ引き継ぐ実装だと、**初回はテンプレートを書くだけで
  CIVITAI_TOKEN が空のまま**になり、上のガードに引っかかって pull が始まらない。
  引き継ぐのは `ANTHROPIC_API_KEY` / `OPENROUTER_API_KEY` / `XAI_API_KEY` / `HF_TOKEN` /
  `CIVITAI_TOKEN` の 5 つだけで、**Discord 系は写さない**（1 トークン 1 セッション）。

**実機の進捗（2026-08-30）**:
- **済**: `_gen_local_h3.py` から `local_h3/` 7 ファイルを生成（`bridge_body_h3.py` 4,668 行）／禁止パターン 0・`CO_COROUTINE` 検出・スラッシュ 11 個・description 100 文字上限の検査／**`_tests/run_all.py` 13 スイート全 PASS**（既存 12 本に回帰なし）／`_check_risky_patterns.py` ALL OK／**実機で seed python 解決・uv 検出・torch 実 matmul PASS**（RTX 5090 / 2.12.1+cu130）／`pull_models_h3.py` が設定未作成時に正しい案内で停止することを確認。
- **G0/G1/G2 まで通過（2026-09-01）**: setup 完走（ComfyUI v0.34.0 / venv が torch 2.12.1+cu130 を継承・MATMUL_OK / ffmpeg の loudnorm・minterpolate 実在確認 / 共有キー 4 件引き継ぎ）→ **G1 スモーク PASS**（904 ノード・必須全あり）→ モデル 15 件 50.83GB 取得 → **G2 `dry_run_h3()` PASS**（`ref_keys_sent=['ref_image_0']` / `ref_group_keys_leaked=[]` / `ref_keys_not_in_schema=[]` / `missing_class_types=[]` / TE=Heretic / Turbo(plain) 有効 steps=8 / SigmaShift video=12 audio=5）。
- **fl2va は Beta1 で稼働（2026-09-01）**: Beta2 は Civitai で **Buzz 必要**（実測: Beta2=`text/html` にリダイレクト、Beta1=`binary/octet-stream`。nsfwLevel は無関係で、NSFW LoRA 7 件は全部無料で落ちた）。Beta1（19.53GB・`adaln_t_table` あり＝int8 ConvRot・932 テンソル）を配置し `local_paths_h3.json` の `fl2va_model` を Beta1 に。**失うのは LTX2.5 2K 段（もともと後回し）と Beta2 の音声バグ修正**。差し替えは同ファイル 1 行。
- **G2 を Discord なしで回すハーネス `C:/synbai_h3/g2_dry_run.py`**: `bridge_body_h3.py` を `intents = discord.Intents.default()` の手前まで exec して `dry_run_h3()` を呼ぶ（bot 部は末尾で `await bot.start()` するので丸ごとは実行できない）。ComfyUI の起動も前半に含まれる。停止はポート基準の `_kill_stale_comfy(8288)`。
- **★G3 初回 実生成 成功（2026-09-02・UI 経路）**: Beta1 + Heretic TE + Turbo(plain) + euler/beta/8step、
  参照画像 1 枚（Krea2 出力 1536x2304）で 5 秒。ユーザー評価は **音質良好・動きスムーズ**。
  **Beta1 の「音声バグ」は実用上問題として現れなかった**＝Buzz を払って Beta2 に上げる必要は薄い。
  残課題は **喋った音声が日本語でなかった**こと（下記）。
- **★★参照キーは「ドット付き」が正（2026-09-02・実 API で実証。⑨ の記述はこの版では誤り）**:
  `finalize_prefix(prefix_list, id) = ".".join(prefix_list + [id])` なので Autogrow の実キーは
  **`ref_images.ref_image_0`**。`get_finalized_class_inputs` を直接叩いた結果は
  `ref_image_0` → **受理されない**／`ref_images.ref_image_0` → **受理**／`ref_images` → 受理されない。
  UI テンプレートはドット形式なので **UI 実行は正しく参照が効く**が、
  **bot 経路（`_build_h3_r2v_wf`）はフラット名を送っており参照が黙って無視される**（要修正）。
  「フラット名が正」と読んだのは `out_dict["optional"]` に入るキーが *finalized id* である点の読み違い。
- **日本語の発話に成功（2026-09-02 実機・ユーザー評価「完璧」）**: 公式書式で
  `(S1) says: <d>[Japanese] ちょっとだけ、休憩。</d>` と書き、声の 6 要素
  （年齢 / 性別 / 画面内か / 音域 / 声質+話速 / 訛り）を `<d>` の外に置いたところ、
  18 歳の日本人女性の声で日本語を喋った。`Her mouth movements match the Japanese
  syllables exactly.` も併記している。**動作プロンプトは
  `C:/synbai_h3/prompt_templates/` に保存**（量産時はここを土台にする）。
  **量産で声を揃えるならプロンプト指定ではなく `<Audio 1>` 参照音声を使う**
  （プロンプト指定は生成ごとに声が揺れる）。
- **台詞は公式書式で書く（2026-09-02 実機）**: 何も指定しないと **英語で喋る**。日本語で喋らせるには
  `detailed_description` の中に `（話者の声質・年齢・話速は <d> の外）(S1) says: <d>[Japanese] …</d>` と書く。
  `<d>` の中は **言語タグ + 台詞そのものだけ**（翻訳・書き換えをしない）。
  ボイスオーバーは `says in an off-screen voiceover` を使い、直後に「唇は閉じたまま」を明記する。
- **★i2v/NSFW 経路が実用水準に到達（2026-09-02 実機・UI）**: RedCraft **Beta1** + Heretic TE +
  euler/beta + 9:16 縦 0.4MP、開始フレームは Krea2 出力。
  **15 秒 1 本の実測 793 秒（13.2 分＝実時間の約 53 倍）。ただしこれは
  `turbo_mode=false` すなわち「Turbo LoRA 無し・steps 20」の数字**
  （テンプレートの `ComfySwitchNode` が `turbo_mode` で model と steps を切り替える。
  UI に見えている `turbo_steps 8` / `turbo_model_strength 1.00` は false のとき**未使用**。
  ここを「8 steps で 793 秒」と誤読しないこと）。**素の 20 steps で品質は合格判定**なので、
  Turbo を有効にすれば 8 steps になり 2.5 倍前後の高速化余地がある（未計測）。ユーザー確認で
  ①15 秒間 顔・体型・衣装の一貫性が保つ ②**Beta1 の素の NSFW 表現で足りる**（NaughtyTimes 等の
  追加 LoRA 不要）③台詞なし＋息づかいの音が意図どおり、の 3 点とも良好。
  → **90 秒 = 15 秒 × 6 クリップ ≒ 80 分/本**。12 時間稼働で 1 日 9 本が上限。
- **★Turbo LoRA の strength は 1.0（2026-09-02 実機の失敗例）**: 一度 **4.56** で回して
  画と動きが破綻した。蒸留 LoRA なので推奨値から外すと即座に壊れる。
  **`SYNBAI_H3_r2v` に fl2va の Beta1 を挿すのも誤り**（Beta1 は first/last-frame 用）。
  NSFW は **`SYNBAI_H3_i2v`（fl2va）** を使う。r2v 用モデルは NSFW チューニングされていない素の公式版。
- **i2v のプロンプトは「開始フレームに実際に写っているもの」を書く**（2026-09-02）。
  i2v は開始フレームからの補間なので、写っていない要素（別の姿勢・別の髪型）を書くと
  画とプロンプトが競合して崩れる。3 節形式（`integrated_multimodal_description` /
  `overall_soundscape` / `non_diegetic_music`）で、動きは「何がどう変わるか」を書く。
- **★連結（長尺）の実装メモ（2026-09-02 実機）**: 公式の `video_minimax_h3_i2v_continuation`
  テンプレートには **MotionContext ノードが入っていない**（i2v と同じサブグラフのみ＝
  前クリップの最終フレームを次の開始画像にするだけの想定）。本物の連結
  （動きの速度と音が継続する）には `ComfyUI-H3-Motion-Context` を自分で配線する必要がある。
  **API 直投入スクリプト `C:/synbai_h3/chain_h3.py`** がそれを行う
  （土台は UI で成功した API を保存した `base_i2v_api.json`）。
  - **1 本目に MotionContext を挿してはいけない**。`context_latent` も `context_frames` も
    無いと `h3_motion_context: nothing to pin` で落ちる（実機で確認）。1 本目は素で生成し
    `SaveLatent` だけ挿す。**CLAUDE.md ㉕② の「1 本目にも ctx を渡して SaveLatent を挿す」は
    このノード版では誤り**（渡す ctx が存在しない）。
  - `context_length` の有効値は **22 / 5 / 39 / 56 のみ**（COMBO・VAE 制約）。
  - latent は **セッション別ディレクトリ**に置く（固定 prefix だと前セッションの latent を
    読んで「前の動画の動きが混ざる」）。`clip_index` は 1 始まり。
  - latent は映像と音声が同居した joint latent（同じ LATENT を `VAEDecode` と
    `VAEDecodeAudio` が食う）なので、`context_latent` だけで音も継続する想定。
- **★連結 2 リンク検証 通過（2026-09-02 実機）**: `chain_h3.py --clips 2 --seconds 5` で
  latent 受け渡し成立（`clip_00001` → `clip_00002`）。ユーザー確認で
  **繋ぎ目が見えない／音が継続する／Turbo で品質が落ちていない** の 3 点とも良好。
  **Turbo の効果は実測でちょうど 2 倍**（20 steps 13.2 分/15 秒 → 8 steps 約 6.6 分/15 秒）。
  → **90 秒（15 秒 × 6）が約 40 分**。12 時間稼働で 1 日 18 本。
- **`SaveLatent` / `LoadLatent` のパスは output ディレクトリからの相対**（2026-09-02 実機）。
  絶対パスを渡すと `Saving image outside the output directory` で拒否される。
  `filename_prefix` は `h3_context/<session>/clip` の「フォルダ/接頭辞」形式、
  `latent_path` はフォルダを渡す。`clip_index` は Save=生成中のクリップ番号 /
  Load=continue 元のクリップ番号。**`0` は使わない**（Save=実行ごとの新連番、
  Load=フォルダ内の最新＝撮り直すと自分の没テイクを読む）。
- **未実施**: `setup_local_h3.py` 本実行（ComfyUI clone + venv + 依存 + ffmpeg）／`--smoke`（H3 ノード登録）／モデル取得 約 72GB・約 8.2 時間／`secrets.env` の Discord 欄記入（**H3 用の別 Bot アプリが要る。共有キーは setup が画像 bridge から自動で引き継ぐ**）／**生成 E2E・速度実測**／`--freeze`。
- **GPU 排他の実務**: ①setup ②`--smoke` ④モデル取得 は **GPU をほぼ使わない**ので画像生成中でも走らせられる（`--smoke` だけは ComfyUI を一瞬起こすが**モデル 0 個**なので CUDA コンテキスト分の数百 MB のみ）。GPU が要るのは⑤の生成ゲートだけ。⑥`--freeze` は G3 通過後。
- **断定しないこと**: **Heretic TE 26.4GB が 31.8GB に載るかは未実測**（VRAM 二段構えは全て仮説）。**H3 の生成は Blackwell/Windows で一度も走っていない**（既存 E2E は Linux の RTX PRO 6000 96GB）。**RedCraft beta2 が fl2va であることは beta1 からの推定**（beta2 は HF 未ミラー＋Civitai 認証必須で中身未確認・+1.44GiB の差分理由も不明）。**NSFW LoRA × Turbo の音声品質は未確認**。`uv venv --system-site-packages` で ComfyUI 0.34 の requirements が通るかも未検証。
- **検証ゲート**: G1 ノード登録（モデル 0 個で回せる）→ G2 `dry_run_h3()` → **G3 参照画像が実際に効くこと（画像を変えて出力が変わる／戻して一致する／グループ名形式では参照が無視されることの負のコントロール）＋ `nvidia-smi -l 1` で Heretic の実ピーク VRAM 実測** → G4 LoRA（経路違いが弾かれること・音を実際に聴く）→ G5 量産のレジューム → G6 速度実測。**「動画が出た」を「参照が効いた」の証拠にしない。**
- **既知の地雷**: ComfyUI issue #15529/#15494 — **H3 + int8-convrot を高速 attention バックエンドで使うとクラッシュ**（`quant_qk_per_thread_int8: … 4-element alignment`）。落ちたらバックエンドを疑う。

### H3 Android アプリ化 — `h3_server`（2026-09-11 新規・Phase 1 実機通過）

Discord の H3 bot を**廃止**し、Android ネイティブアプリ（Kotlin + Compose）から使う。裏側は
**`h3_server/`（aiohttp・PC と RunPod Pod で同一コード・port 8388）**。設計と調査は
`~/.claude/plans/minimax-h3-gpu-dapper-sonnet.md` にあり、決定事項は ①生成先は PC と Pod を同じ API で切替
②利用者は本人だけ（APK 直接インストール） ③外出先からも使う（本命 Tailscale・退避 localhost.run＋待ち合わせ JSON）
④v1 は 生成 4 種 / 仕上げ / 編集 / Krea2 開始フレーム の全部（フェーズで刻む）。

| 項目 | 内容 |
|---|---|
| 真実のソース | **`h3_server/`（手書き保守）**。`h3_core.py` は `C:/synbai_h3/bridge_body_h3.py`（09-01 配備版）から `h3_server/tools/extract_h3_core.py` で**一度だけ**切り出したもの＝以後は直接編集する。生成器 `_gen_local_h3.py` は動画側では退役（再生成不能のまま・触らない） |
| 配備 | `python h3_server/tools/deploy_h3_server.py`（先に 2 スイートを回し、落ちたら配備しない）→ `C:/synbai_h3/server/h3_server`。起動 `cd C:/synbai_h3/server && venv/Scripts/python -m h3_server.server`（8288 が生きていれば attach・無ければ ComfyUI を起動）。自動起動は `tools/install_autostart_server.ps1`（タスク `SYNBAI H3 Server`・旧 Discord タスクを無効化）—**未登録**（画像 bridge と GPU を取り合うので broker 導入まで片方運用） |
| 認証 | `secrets.env` の `H3_APP_TOKEN`（`--init-token` で生成、fp のみログ）。`/v1/health` 以外は Bearer、WS は `?token=` |
| API | `/v1/{health,capabilities,preview,assets,jobs,jobs/{id}/{video,poster.jpg,cancel},outputs,lora,diag/dry-run,openapi.json,ws}`。契約は `models.py`（pydantic）。**サーバー内パスは外に出さない**（`Job.public()` が `video_url` に置換）。動画は `FileResponse`＝Range/ETag 対応（実測 206 / 416） |
| ジョブ | `jobs.py`: GPU ワーカー **1 本直列**・`data/jobs/{id}.json` に原子書き込み・起動時に running→failed(再起動)／queued 再投入・中断は `threading.Event` → `_wait_h3` が `/interrupt` → `H3Cancelled`。進捗は経過時間 ÷ `_h3_eta_min` の線形近似（WS `job.progress`） |
| テスト | `_tests/t_h3_core.py`（抽出不変条件・**元コードと AST 単位で突合し allowlist 外の差分は FAIL**・dotted/`<d>`/cancel）＋ `_tests/t_h3_server.py`（**偽 ComfyUI** で 44 検査: 401・素材・寿命・Range 206/416・中断・再起動永続・preview byte 一致・LoRA 経路・WS）。`run_all.py` に登録済み＝21 スイート PASS |

**`h3_core.py` で元コードから意図的に変えたもの（allowlist＝これ以外の差分はテストが赤くなる）**:
①**参照キーをドット付き `ref_images.ref_image_0` に**（`H3_REF_FORMAT="dotted"` 既定、`_h3_ref_key()`、`_h3_schema_issues`/`dry_run_h3` もドットを既知扱い。実機 dry-run で `ref_keys_not_in_schema=[]` を確認）②`_wait_h3(cancel, on_progress)` ③`_h3_to_english` が `<d>…</d>` をプレースホルダで守る ④import 時の副作用を関数化（`start_comfy()` / `stop_comfy()` / `preflight()` / `check_required_models()`。**torch の import は削除**＝サーバープロセスが CUDA コンテキストを握らない）⑤`generate_h3_*` に `cancel / on_progress / postchain_opts` を末尾追加（既定 None で挙動不変）⑥`_h3_eta_min` を bot 部から移した。

**Android アプリ本体は `C:/synbai_h3_app/`（OneDrive の外・GitHub Actions で APK ビルド。**「別 git リポジトリ」と書いていたが 2026-09-22 時点で `.git` は無い**＝下の訂正参照）**: `:api`（DTO＋Retrofit、`src/test/resources/fixtures/` は `_tests/fixtures/h3_api/` と同一のサーバー実応答）＋ `:app`（Compose・DI 無し・3 秒/15 秒ポーリング土台）。契約を変えたら fixture を取り直して**両方**に置く。静的レビュー済み（`PlayerView` の自己代入バグを修正）だが **CI 初回ビルドは未実施**。

**アプリの見た目＝ダークルーム（2026-09-22 に全面刷新。旧インベーダー風アーケードを置換）**: `app/.../ui/theme/{Theme,Components,Icons,Sfx}.kt`（旧 `ui/arcade/` はパッケージごとリネーム）。**主役は生成した画像・動画で、UI はその判断を邪魔しない**というのが唯一の方針。①**色は無彩色＋アクセント 1 色**（`object Ink`。`Bg #0D0D0E` / `Surface #161618` / `SurfaceAlt #1E1E21` / `Line #2A2A2E` / `Text #E8E8EA` / `TextMute #9A9AA2` / `TextFaint #5C5C64` / `Accent #5C9CE6` / 意味色は `Ok #3FB950` `Warn #D6A343` `Danger #E5534B` の 3 つだけ）。**アクセントを青にしたのは肌の色（橙寄り）の補色で作品と最も混ざらないから**。旧 Cyan/Magenta/Yellow(ボタン)/Green(選択中) は全部 Accent に畳んだ＝画面ごとに見出し色が違う問題も同時に解消。②**トークンは色名でなく役割名**（旧 `Arcade.Green` は「成功」と「既定の枠線」、`Arcade.Dim` は「弱い文字」と「枠線」を兼ねていて、配色を変えた瞬間に名前が嘘になる）。移行は 259 箇所を役割ごとに振り分けた。③**フォントは端末標準**（`FontFamily.Default`）＝日本語は OS の CJK に自動で落ちる。同梱していた DotGothic16（2.0MB）は削除し、ピクセルフォントの下限 13sp から解放された分だけ本来の情報密度に戻した。④**角丸は 4/6/10/14/20dp**。ただし `PixelPanel`/`ArcadeButton` は `border()`+`background()` の直描きで `MaterialTheme.shapes` が一切届いていなかったので、`Panel`/`Btn` 側で `clip(shape)` するよう書き換えた。⑤**スキャンラインとビネットを撤去**（`MainActivity` の `.scanlines()`）。**これは趣味の問題ではなく実害で、半径 75% からの alpha 0.35 のビネットがアプリ内の画像の四隅を常に暗くしており、露出の判断を歪めていた**。検品画面の画像の背面も `Surface` から最暗の `Bg` に変えた。⑥**ドット絵スプライト 9 種を線画アイコンに置換**（`Icons.kt` の `Glyph` + `Icon()`）。画像素材も Material Icons 依存も持たず Canvas で描く方針（R8 の影響を受けず色を実行時に差せる）は旧実装から引き継いだ。⑦**インベーダー行進の進捗を `ProgressBar` に**、`Marquee`(1UP/SCORE) と `BlinkingText` は削除（`Hint`/`Loading` に置換）。状態→表現の対応表は `jobVisual()` が唯一（旧 `arcadeState()`）で、文言も 待機中/準備中/生成中 N%/仕上げ中/完了/失敗/中断 へ。⑧**効果音は API 名を据え置いたまま波形だけ差し替え**（矩形波→正弦波・振幅 0.3→0.22・操作音は 0.07）。`Sfx.tick/shoot/clear/gameover/abort` の 56 箇所を無編集で運ぶための措置。用があるのは「7 分かかる生成が終わった」と画面を見ずに分かることで、操作のたびに主張することではない。⑨`ArcadeField` は `NewJobScreen.kt` に居座って 13 箇所から使われていたので `ui/theme/Components.kt` の `Field` に移設。`res/values/themes.xml` の `#111111`（`Arcade.Bg #000000` と既にズレていた）と `strings.xml` のタブ名も同期。**実測: release（R8）5,610,625 → 4,786,361 bytes（824KB 減・フォント削除分）／`:api:test` 35 件 PASS／APK 内に dotgothic・GAME OVER・STAGE CLEAR・Invader の出現 0**。外出先の配布は **`SendUserFile` で会話に添付**が最速（トンネル経由の APK DL はスマホ側で途中キャンセルされた）。

**[ダークルーム] してはいけないこと**: ①**`scanlines()` を復活させない**（画像の四隅を暗くする＝検品の判断が狂う）②**トークンを色名に戻さない**（`Ink.Accent` を `Cyan` 等に戻すと役割が読めなくなる）③**アクセントを 2 色以上にしない**（1 色に畳んだのが今回の設計の核。意味色 Ok/Warn/Danger は状態表示専用でボタンの飾りに使わない）④**`Panel`/`Btn`/`Chip` から `clip(shape)` を外さない**（`border()` 直描きなので外すと角丸が効かない）⑤**DotGothic16 を再同梱しない**（CJK フォントは 2MB 級。端末標準で足りる）⑥**`Sfx` の関数名を変えない**（56 箇所が呼んでいる。鳴り方を変えたいときは波形だけ差し替える）⑦**検品画面の画像の背面を `Surface` に戻さない**（最暗の `Bg` が正）。

**Phase 1 実機（2026-09-11）**: `/v1/diag/dry-run` OK（missing 0・dotted 受理・Heretic・Turbo 8 steps）→ API 経由の 5 秒 I2V（768x1344・seed 424242）が **157 秒で完了**、loudnorm＋モザイク後段まで通り 3.0MB・5.17 秒、Range 206・full 200・poster 200。**未実施**: Android アプリ本体（PC に開発環境が無く SAC ON ＝ GitHub Actions でビルドする方針）・Phase 2 以降（R2V 負のコントロール・長尺 chain_h3 移植・仕上げ/編集・Krea2 lane＋GPU broker・Pod・外部到達）。

**配布とペアリング（2026-09-12・外出先からのセットアップ用）**: `GET /dl/{指紋}/{name}.apk`（`data/apk/` だけ・無認証だがパスにトークンの sha256 先頭 10 桁が要る）と `GET /dl/{指紋}/pair.json`（**`data/pair_once` ファイルがある間だけ 1 回**トークンを返して消す）。アプリの設定画面「ペアリング URL から取り込む」がこれを読む。テスト S44–S49。

**RAM の実測（2026-09-12）**: 5 秒 I2V を 1 本流した後の ComfyUI(8288) は **RAM 41GB / コミット 76GB** を握り続ける（GPU から降ろした重みが CPU 側に残る）。`POST /free {"unload_models":true,"free_memory":true}` で **1.9GB まで戻り、空き RAM 6GB→51GB**。GPU ブローカー（Phase 4）が使う手はそのまま RAM の解放にも効く。ローカル APK ビルド（Gradle）はこの解放なしではメモリ不足で OS に殺された。

**ローカル APK ビルド（GitHub が使えないときの代替・2026-09-12）**: `C:/synbai_h3_app/tools/`（ポータブル JDK 17〔Microsoft 署名・SAC 通過〕/ cmdline-tools / Gradle 8.11.1、システムには何も入れない）＋ `tools/build_local.ps1`（**PowerShell 7 で実行**。5.1 だと BOM 無し UTF-8 の日本語コメントで構文が壊れる）。

**ComfyUI の stdout はパイプにしない（2026-09-12 実機・`_launch_comfy` を変更＝allowlist に追加）**: 旧版は `Popen(stdout=PIPE)`＋中継スレッドで、サーバーを差し替える（親を kill）と読み手が消え、**サンプリング中の進捗バー出力で `OSError [Errno 22]` になり生成が落ちた**（アプリからの 1 本目が GAME OVER）。現行はログファイルへ直接（`stdout=open(LOG_PATH,"ab")`、`PYTHONUTF8=1`/`PYTHONUNBUFFERED=1`）。`server.py` は `data/comfy_owner.json` の `mode=="file"` を見て attach 可否を決める（旧版が起動した個体は立て直す）。エラー文は `_h3_format_exec_error()` で `ノード(#id): 例外: 1 行` に整形してアプリへ。

**STUDIO MODE（企画→台本→キャラ→声→動画→連結を段階確認で 1 作品に。2026-09-13 開始）**: `h3_server/studio.py`。作品は `data/projects/{pid}/project.json`（素の dict・原子書き込み・状態機械 plan→script→character→voice→scenes→assemble）。企画/台本は **Grok（xAI・`grok-4.3`）に JSON のみ返させる**（`_grok_json`、拒否検出は `h3_core._h3_looks_refusal` 流用、未成年語 `_AGE_NG` は投入前拒否）。API `/v1/studio`（一覧/作成/取得/削除）＋ `/{pid}/{stage}/{propose,edit,approve}`。承認で次段を開き下流を draft に戻す。`XAI_API_KEY` 未設定なら 501（`server.py` が `ProjectStore` を作るかで分岐）。**S1 実機通過（2026-09-13、実 Grok で 6 シーンの連続構成＝talk/action 振り分け・声記述まで返る）**。`models.py` に S2〜S4 用の型（Character/Clip/Scene/Plan/Project）を用意（studio.py は dict で扱うので当面は文書用）。**S2 実機通過（2026-09-13）**: `gpu_broker.py`（`GpuBroker.ensure(lane)`＝相手 ComfyUI に `/free` してから lane 切替。`image` lane で 8188 が閉じていれば `C:/synbai/local_paths.json` を読んで **サーバーが Krea2 ComfyUI をファイル出力で自動起動**。画像 Discord bot が `.bridge.lock` の PID で生存なら起動せず attach）＋`krea2_lane.py`（`build_krea2_wf` 最小核＝UNETLoader/CLIPLoader(type=krea2)/VAELoader/EmptyLatent/CLIPTextEncode×2/KSampler(euler/beta)/VAEDecode/SaveImage、img2img は LoadImage→VAEEncode で latent 差替、`generate_image()` が 8188 へ submit/wait。ckpt: 健全=`krea2_turbo_fp8_scaled`／NSFW=`redcraftKREA2RedMix_krea2Edition`）。`jobs.GpuWorker(broker=)` は動画ジョブ先頭で `ensure("video")`。**実測: H3 退避→Krea2 起動 16s→顔シート 3 案（初回 17s/以降 3s）→H3 復帰で空き 30GB・dry-run が Heretic TE のまま**（int4 への無言降格なし）。設計は `~/.claude/plans/minimax-h3-gpu-dapper-sonnet.md`。**注意**: `<Audio N>`（声参照）は R2V 専用・NSFW は I2V＝シーンを talk(R2V) と action(I2V連結) に分ける。

**S3〜S5 完了（2026-09-13）**:
- **S3 long（連結）**: `models.SUPPORTED_KINDS` に `long` を追加、`jobs.py` の `_dispatch` に long 分岐（`core.generate_h3_longform` を直接呼ぶ・cancel は `GpuWorker.cancel()` が立てる `core._h3long_cancel` dict をそのまま渡す＝旧・漏れる番人スレッドは撤去）。`generate_h3_longform` の戻り `clips` は**本数の int**（クリップ別パスではない）＝`_run` の `clips=list(...)` は型ガードで list のときだけ採用。**実機で 2×5 秒の chain 連結が done（9.4 秒・manifest 再開も確認）**。
- **S4 h3_edit.py（ffmpeg・GPU 不要）**: `concat`（再エンコード連結・混在解像度/無音クリップ吸収）/ `extract_audio`（声参照 wav）/ `title_card`（黒地カード前置・**DotGothic16 同梱 `h3_server/fonts/`**・drawtext は textfile= 方式）/ `poster`。実 ffmpeg で検証（3 クリップ 6.0s→タイトルで 8.5s）。
- **S4 image ジョブ種別**: `jobs.py` に `image` kind を追加（`_run` が `broker.ensure("image")` で 8288↔8188 lane 切替、`_dispatch` が `krea2_lane.generate_image`）。GenParams に `width/height/ckpt/negative/ref_denoise` を追加。
- **S4 studio runners**: `studio.py` の `ProjectStore` に `bind(store, worker, assets)`（`worker.on_done = on_job_done` を差し、既存 job_roles から索引復元）+ character/voice/scenes/assemble の runner + 完了回収 `on_job_done`。character=顔シート 3 image ジョブ→候補、voice=talk 台詞クリップ 1 本の r2v→voice_ref.wav 抽出、scenes=各シーン frame(image)→talk は r2v クリップ列 / action は long→concat、assemble=全 scene_videos 連結+タイトル+poster→master.mp4/cover.jpg。approve ゲートは LLM 段(plan/script)=ai/user 必須・GPU 段=status draft/done 許可に分岐。`server.py` が `projects.bind(...)` を呼ぶ。api に `/v1/studio/{pid}/{stage}/run` と `/v1/studio/{pid}/assets/{name}` を追加。**偽ワーカー+実 ffmpeg の統合テスト `_tests/t_studio_gpu.py`（U1〜U24）で状態機械を検証、character 段は実機でも顔シート 3 案生成を確認**。フル多シーン E2E（40〜60 分 GPU）は未実施＝各部品（image/r2v/long/連結）は個別に実機・実 ffmpeg 済み。
- **I2V 台詞の分岐判断**: 同 seed・同プロンプトで台詞あり/なしを実機比較＝台詞ありが mean +11dB/peak +13dB＝**I2V(fl2va) でも台詞が音声を駆動する**（intelligibility は要人手確認）。行為シーンを「台詞なし固定」にする必要はない。
- **S5 アプリ STUDIO**: `:api` に Studio DTO 5 種（`ProjectSummary`/`StudioStage`〔段別 ai/user は `JsonElement`〕/`Project`/`ProjectCreate`/`StageEdit`）+ 8 エンドポイント + fixture(`studio_list.json`/`studio_project.json`)+ `ModelsTest` 3 件。`:app` に `StudioViewModel`（一覧/作成/watch ポーリング/propose・run・approve・pickIdentity/master 保存）+ `StudioScreen`（作品一覧）+ `StageBoardScreen`（6 段ボード・現在段のアクション・キャラ候補サムネ選択・master 保存）+ MainActivity に STUDIO タブ(UFO)+`studio`/`board/{pid}` ルート。**`:api:test` 通過 + release APK ビルド成功（R8・5.1MB・`app-release.apk`）→ SendUserFile で配布**。Discord 実機での STUDIO 通し操作は未確認。
- **配備**: h3_server の変更（models/jobs/studio/api/server/h3_edit/fonts）は `C:/synbai_h3/server/h3_server` に同期し**サーバー再起動済み**（deployed==repo をハッシュ照合）。`/v1/capabilities.kinds` に `long` が出る。

**[STUDIO S3-S5] してはいけないこと**: ①`jobs.py` の long 分岐で漏れる番人スレッドを復活させない（`core._h3long_cancel` を直接渡す）②`_run` の `clips` は型ガード必須（long は int を返す）③`image` kind の lane は `broker.ensure("image")`（8188）＝video と取り違えない④studio approve のゲート分岐（LLM 段は ai/user 必須・GPU 段は status）を単一化しない⑤`h3_edit.title_card` の font は `default_font()`（同梱 DotGothic16→Windows CJK フォールバック）＝無ければカード省略で工程を止めない⑥`worker.on_done` フックは例外を握って worker を止めない⑦アプリの Studio DTO の段別 ai/user は `JsonElement` のまま（段ごとに形が違う）。

**後段の既定は `local_paths_h3.json` で上書き**（`"mosaic": false` を 2026-09-12 に設定＝ユーザー「モザイク機能はいらない」。`loudnorm`/`vfi`/`grain` も同様に書ける。`server.py` 起動時に `H3_*` を上書き、`/v1/capabilities.finishing_default` に反映）。ジョブ単位の `finishing` はこれより優先。

**★Smart App Control が起動のたびに別の DLL を弾く（2026-09-22 実測・起動はリトライで通す）**: サーバーが落ちていたので起こし直したところ、**起動のたびに違う拡張モジュールが**`アプリケーション制御ポリシーによってこのファイルがブロックされました` で止まった — 1 回目 `unicodedata`（venv）→ 2 回目 `torch/lib/shm.dll`（`WinError 4551`）→ 3 回目 `scipy/linalg/_internal_matfuncs` → 4 回目 `_flow`。**いずれも直後に単体で import すると通る**＝SAC の判定は恒久ブロックではなく「初回接触時に評価が間に合わない」挙動で、**リトライすれば進む**。実際 2 回目の起動で 8388 LISTEN まで到達した。対処は ①**起動を最大 4 回リトライする**（1 回失敗で諦めない）②事前に `torch` / `scipy.linalg` / `scipy.special` / `cv2` / `transformers` 等を**別プロセスで 1 回 import して評価を通しておく**と 1 発で起動する。**Defender の除外は SAC には効かない**（既記載）ので、これが現実的な唯一の回避策。SAC は `VerifiedAndReputablePolicyState = 1`（ON・強制）で、**切ると Windows 再インストールなしでは戻せない**＝勝手に切らない。venv の base は ComfyUI Desktop の `standalone-env` なので、Desktop が更新されると再評価が起きうる。

**`C:/synbai_h3_app/` は git リポジトリではない（2026-09-22 訂正）**: CLAUDE.md は「別 git リポジトリ」と書いていたが、実際には `.github/` と `.gitignore` はあるのに **`.git` が無い**＝**バージョン管理が効いていない**。大きめの改修をするときは先に `_bak_*/` へソースと現行 APK を退避する（ダークルーム化のときはそうした）。

**してはいけないこと（h3_server）**: ①`h3_core.py` を extract_h3_core.py で**再生成して上書きしない**（手編集が失われる。抽出器は監査用）②`_wait_h3` 等の同期 `requests` を呼ぶ関数を**イベントループ上で直接呼ばない**（`asyncio.to_thread` へ。`/capabilities` で実際にデッドロックした）③`Job.public()` の `video`/`raw_video` 削除を外さない（絶対パス漏洩）④`H3_REF_FORMAT` を flat に戻さない⑤画像 bridge の `.bridge.lock` を見て起動拒否する規則は**引き継がない**（共存は GPU broker の仕事。ただし broker が入るまで両方の自動起動を登録しない）⑥`strength>2.0` は 400（黙ってクランプしない契約）。

### Krea2 画像生成の h3_server 移植 ＋ Discord 全廃（2026-09-18・Phase 1-5 完了）

画像生成（Krea2）を Discord bot（`C:/synbai/bridge_body.py`）から h3_server + Android アプリへ移し、
Discord を完全に畳む。承認プランは `~/.claude/plans/atomic-sauteeing-jellyfish.md`。
**ユーザー決定**: 会話＋検品まで全部アプリに載せる／削除はローカル＋プロジェクト全部／即完全削除／
**生成画像はスマホ内に保存**（Drive 送信は廃止）／**チャンネルは統合**（会話・LoRA・チューニング各 1 セット）。
**削除は移植が実機で動いてから**の順で進め、2026-09-18 に Phase 5（全廃）まで完了した（下記）。

**なぜ必要だったか**: `h3_server/krea2_lane.py`（135 行）は STUDIO の顔シート用の最小核で、
**本番の画質を決める要素が 1 つも無かった**（LoRA チェーン・2-pass リファイン・FaceDetailer・
ConditioningKrea2Rebalance・SeedVarianceEnhancer・年齢アンカー・艶語サニタイザ・カメラ注入）。
しかも `_PHOTOREAL` 定数は 2026-08-20 に本番側で差し替えた旧版（`amateur smartphone photo`）のままだった。
`kind="image"` は `SUPPORTED_KINDS` に無く外部から投げられず、画像を取り出す経路も無かった。

**移植の方法（`h3_core.py` と同じ作法）**:
- `h3_server/tools/extract_krea2_core.py` … `bridge_body.py` から**行の先頭一致で N 件ちょうど**を assert しつつ
  10 ブロックを切り出し、意図的な変更だけ `repl_once` で当てる。**一度だけ走らせる道具**（以後は手で保守）。
- `h3_server/krea2_core.py`（2,176 行・62 関数）… 生成コア。**`_build_krea2_wf` と
  `generate_krea2_discord` は bridge と 1 バイト同じ**（Discord に触っていなかったので無改変で運べた）。
- **`KREA2_DEFAULTS`（37 キー）は抽出時にソースの `.get(key, 既定)` から機械生成**する。
  Krea2 の既定は `PROMPT_TUNING` に 1 つも無く各所に散らばっているので、手で表を書くと必ずズレる。
  式や別 dict が既定のもの（LoRA 強度・`krea2_camera`）は実オブジェクトから導出する。

**意図的に変えた 4 関数（allowlist。これ以外の差分は `t_krea2_core.py` が FAIL にする）**:
`_node_ok`（import 時の 8188 プローブ 8 秒を初回呼び出しへ遅延）/ `_submit_workflow_krea2`（client_id）/
`_mark_session_dirty`（no-op フック）/ `_resolve_engine`（チャンネル統合で krea2 固定）。
`_krea2_resolve_ref_image(channel_id)`（/pose 依存）は `_krea2_stage_ref_image(src_path)` に置換。

**テスト 2 本（`run_all.py` に登録。当時 24 スイート → Discord 廃止で用済み 3 本を削除して現在 22）**:
- `t_krea2_core.py` … 抽出の不変条件（A*）＋ **bridge_body.py と AST 単位で突合**（B*）＋ 実 import の挙動（C*）。
  bridge を消したら B* は自動 SKIP に落ちる。
- **`t_krea2_wf_golden.py`（bridge 削除後の唯一の砦）** … `_build_krea2_wf` の WF dict（W* 9 件）と
  `generate_krea2_discord` の最終プロンプト（P* 10 件）を `_tests/golden/krea2_wf.json` に凍結し、
  バイト一致を検証する。`--update` で意図的に凍結し直す。
- `h3_server/tools/smoke_krea2.py` … **実機スモーク**（GPU を使う）。ComfyUI を起こして同じ seed で
  prompt だけ変えた 2 枚を生成し、**ハッシュが違うこと**（＝入力を変えたら出力が変わる）と、
  生成 PNG に埋まっている実ワークフローを確認する。「画像が出た」を証拠にしない。

**サーバー側の変更**: `models.py`（`SUPPORTED_KINDS` に `image`・`GenParams` に count/scene_type/
prompt_pool/count_per_prompt/user_text/allow_gloss/tuning・`JobResult` に images/seeds/failed/notes・
`public()` が `image_urls`/`thumb_urls` に置換）/ `jobs.py`（`_dispatch_image` で N 枚バッチ。
**中断条件は bridge の実績値を移植**＝初動 2 連続・成功後 3 連続の失敗で打ち切り、一過性は別勘定で 5 連続）/
`api.py`（`/v1/jobs/{id}/images` ×3・`/v1/capabilities` の `image` に checkpoint・tuning 既定と範囲）/
`assets.py`（`make_image_thumb`）/ `gpu_broker.py`（設定探索を `krea2_core._krea2_paths_file()` に一本化）/
`studio.py`（`_out_path` で image は `result.images[0]` を読む）。`krea2_lane.py` は削除。

**出力先は `core.OUTPUT_BASE` に一本化した**: ComfyUI の `--output-directory` / `krea2_core.output_dir` /
api の配信パス検査 の 3 つが同じ値でないと「生成は成功したのに画像が 404」になる。
`C:/synbai_h3/local_paths_krea2.json` を新設して `C:/synbai/local_paths.json` への依存を切った
（Drive push 設定は持ち込まない＝画像はアプリ経由で端末に保存する方針）。

**してはいけないこと（Krea2 移植）**: ①`krea2_core.py` を抽出器で**再生成して上書きしない**（手編集が失われる。
抽出器は監査用）②`_build_krea2_wf` / `generate_krea2_discord` を「改善」しない（画質がこの移植の合否。
変えたくなったら先に `t_krea2_wf_golden.py` を見る）③`KREA2_DEFAULTS` を手で書き換えない
④`KREA2_POD_PROMPT = True` の既定を変えない（2026-08-30 に「全生成が同じ構図になる」原因として切った）
⑤バッチの中断条件（2/3 連続・一過性 5 連続）を緩めない（2026-07-16 に同一エラー 60 連投で GPU を
2 時間空回しした）⑥`jobs.krea2_notes` を消さない（LoRA 未適用・顔補正 skip の無言スキップが見えなくなる）
⑦**`bridge_body.py` は削除済み**＝AST 差分テスト（B*）は自動 SKIP に落ちており、**`t_krea2_wf_golden.py` が唯一の砦**（`--update` で凍結し直すときは、変える理由を先に決める）⑧出力先 3 箇所の一致を崩さない。

**Phase 1 は実機検証済み（2026-09-18）**: `smoke_krea2.py` が ALL OK。Krea2 ComfyUI 起動 →
中核ノード 4 種すべて ON（FaceDetailer / Rebalance / SeedVariance / VAE-Utils）→ 同じ seed で prompt だけ
変えた 2 枚を生成（初回 34.2s〔モデルロード込み〕/ 2 枚目 20.1s）→ **ハッシュが違う**＝入力が効いている →
生成 PNG に埋まった実ワークフローが期待どおり（2-pass あり・pass2 は SeedVariance を通さない・
年齢アンカー先頭・写真品質句末尾・vignette なし）→ FaceDetailer 適用 → 後始末で ComfyUI 停止。

**Phase 3/4（会話エンジンと設定）もサーバー側は実装済み（2026-09-18）**:

`h3_server/tools/extract_krea2_chat.py` が **AST で依存閉包を自動計算**して `krea2_chat.py`（3,051 行）を作る。
会話は依存が深く枝分かれする（会話 → 画像分析 → 市場リサーチ → 学習 → LLM）ので、生成コアのように
行番号を手で追うと必ず取りこぼす。種（会話ブロック）から未定義の名前を辿って 31 ブロックを引っ張り、
**Discord 本体（bot / discord.*）に到達したら止めて落ちる**ようにしてある（気付かず混ぜない）。

**Discord の外し方は `channel.send(...)` → `sink.send(...)` の機械置換 48 箇所だけ**。
`chat_turn_krea2` は Discord に `channel.send` でしか触っていなかったので、**本体は逐語のまま運べた**。
`_tests/t_krea2_chat.py` の B3 が「sink を channel に戻すと元と AST 完全一致」を機械証明する。
寸法も元のまま（system 18,379 字 / ツール XML 15,715 字 / ツール 9 個 / few-shot 14 例 / シチュ種 38 /
履歴 4 ターン上限 / 既定 grok-4.3 / `KREA2_POD_PROMPT=True`）。

**新規モジュール**: `krea2_state.py`（チューニング / LoRA / checkpoint / 会話履歴を
`{data}/krea2/state.json` に原子書き込み。**チャンネル統合で `channel_id = 0` 固定**。
per-channel dict の形は bridge のまま＝移植の差分を最小にしている）/
`krea2_review.py`（`_save_approved` は `.part` → **サイズ検証** → `os.replace` → `manifest.jsonl` を踏襲。
Drive への単発 push は移植しない＝画像は端末に保存する方針に変わったため。スワイプ検品は
HTML SPA と ngrok をやめて **JSON API** に）/ `krea2_api.py`（ルート 22 本）。

**GPU の取り合いを塞いだ**: bridge には GPU 利用者が 1 つしか居なかったのでロックが無かったが、
h3_server では **会話ターン中の生成**と **GpuWorker（動画・画像ジョブ）**が衝突しうる。
`jobs.GPU_LOCK` を新設し、ワーカーの dispatch と会話の生成ラッパの両方が取る。
`krea2_api.add_routes` が `krea2_chat.generate_krea2_discord` を「ロック + `broker.ensure('image')` +
`krea2_core.generate_krea2`」のラッパに束ね直す（抽出コードは素の名前を呼ぶので差し替えが効く）。

**テストは当時 25 スイート**（`t_krea2_core` / `t_krea2_chat` / `t_krea2_wf_golden` を追加）。
`t_h3_server.py` に `[K]`（画像バッチ 19 件）と `[K2]`（会話・設定・検品 22 件）を足し、
**偽 LLM で「チャット → 生成 → 検品 → approved + 台帳」まで E2E で通している**。

**実機スモーク 2 本**: `smoke_krea2.py`（生成コア・PASS 済み）と
`smoke_krea2_chat.py`（本物の Grok と本物の GPU で会話を 2 ターン。最小差分編集まで見る）。

**実機の状況（2026-09-18）**: Discord bot は画像・H3 とも停止中（画像 bot は 21:12:58 に自動起動タスクが
走って即異常終了 `0xC000013A`、`chat.log` は 9/8 で停止）。生きているのは Drive 同期の `push_outputs.py` のみ。
**Smart App Control が Krea2 側 ComfyUI の `torch/lib/shm.dll` を一度ブロックした**（`WinError 4551`、
ngrok の `WinError 4556` と同じ系統）。直後の再試行では通ったので**一時的**だったが、SAC は新規起動でしか
判定しないため再発しうる。起動できないときはこのエラーを疑う（`logs/comfyui_krea2.log` に出る）。

**アプリ側 IMAGE タブ（2026-09-18・`C:/synbai_h3_app/`）**: サーバーの画像レーンに繋ぐ 5 つ目のタブ。
`:api` に DTO 30 種（`ImageCaps`/`Krea2*`/`JobImages`）+ `GenParams` と `JobResult` の image フィールド +
エンドポイント 21 本、`:app` に `ImageViewModel` + `ImageChatScreen`（会話・折りたたみのバッチ投入・
添付画像の構図参照）/ `ImageReviewScreen`（ネイティブのスワイプ検品）/ `ImageSettingsScreen`
（LoRA スタック・checkpoint・チューニング・シチュ）。MainActivity は追加のみ（`image` /
`image_review` / `image_settings`）。会話は WebSocket ではなく `GET /v1/krea2/chat/history` の
ポーリング（busy=2 秒 / 待機=10 秒）＝トンネル越しで落ちないことを優先。
**`ModelsTest` 28 件通過・release APK（R8・5.4MB）ビルド成功。実機での通し操作は未確認。**
- **チューニング範囲の整数 / 小数を潰さない**: `_TUNE_RANGE` は `(0, 1)`（トグル）と `(1.0, 2.0)`（連続）を
  **JSON の型で区別して出している**。アプリ側で `List<Double>` に受けるとこの区別が消え、
  **krea2_cfg が 1 か 2 にしか置けなくなる**。`List<JsonElement>` で持ち `rangeIsInt()` で判定する
  （`ModelsTest.tuningRangeKeepsIntVsFloat` が守る）。
- **`effective` / `defaults` / `tuning_default` を `Map<String, Double>` にしない**:
  `KREA2_DEFAULTS` には `krea2_scheduler: 'simple'` という**文字列**が混ざっており、Double で受けると
  レスポンス全体のデコードが落ちる。`Map<String, JsonElement>` + `asDoubles()` で数値だけ使う。
- **検品で端末に保存するのは合格ぶんだけ**（1 回に 100〜200 枚作るので全件入れると写真アプリが埋まる）。
  `finalize_review` は**不合格だけ** pending から外すので、合格画像は finalize 後も
  `/v1/krea2/images/{sid}` で取れる＝この順序（finalize → 保存）を入れ替えない。
- **会話レーンの生成はジョブを作らない**（`krea2_api` が GPU ロックの下で直接 `generate_krea2` を呼ぶ）
  ＝進捗 % が無いので InvaderMarch は使わず点滅表示にしてある。% を出したくなったらサーバー側から。
  逆に**フォームの `kind="image"` は検品キューに入らない**（`jobs.py` は `_register_image` を呼ばない）
  ので、そちらはジョブ結果のサムネから直接端末に保存する。
- **Kotlin のブロックコメントは入れ子になる**。`/**  */` の中に「`/`＋`*`」を書くと（例: `/v1/krea2/*`）
  コメントが閉じず `Unclosed comment` になる。実際に踏んだ。

**Phase 5 ＝ Discord 全廃を実施（2026-09-18）**:

`h3_server/tools/retire_discord.py`（既定は dry-run・実行は `--yes`）で畳んだ。**列挙方式**で、
走査して消すことは一切しない（生成物 38GB・モデル・ComfyUI 本体・venv を巻き込まないため）。
実行前に **移植先 7 点の存在を検査**し、1 つでも欠けたら 1 バイトも消さない。bot が生きていたら中止する。

- **消したもの（59 件）**: `C:/synbai/` の bot 一式（`bridge_body.py` と `.bak` 19 個 / `run_bridge.*` /
  `install_autostart.ps1` / `setup_local.py` / `push_outputs.py` / `.ssh/` / 各種 lock）、
  `C:/synbai_h3/` の旧 H3 bot（`bridge_body_h3.py` / `run_bridge_h3.*` / `g2_dry_run.py`）、
  プロジェクトの `synbai_discord_bridge*.ipynb` 8 本・`_gen_*bridge*.py` / `_gen_local*.py` /
  `_gen_minimax_h3*.py` / `_gen_video_unified*.py` / `_gen_video_mosaic.py` / `_h3_chat_lane.py`、
  `local/` と `local_h3/`（この 2 つだけ Windows の `WinError 5` で残り、PowerShell の
  `Remove-Item -Recurse -Force` で除去）。
- **秘密**: 両 `secrets.env` から **`DISCORD_` で始まる行だけ**外した（`.pre-retire` にバックアップ）。
  HF / Civitai / Anthropic / OpenRouter / xAI / `H3_APP_TOKEN` は**残す**（h3_server が使う）。
- **常駐**: タスクスケジューラの「SYNBAI Image Bridge」を登録解除。
- **消さなかったもの**: `C:/synbai/data`（生成画像 38GB）・`models`・`local_paths.json`・
  `pull_models.py`・`models_manifest.txt`（モデル取得の道具で Discord ではない）、
  `C:/synbai_h3/{ComfyUI, comfy_base, venv, data, bin, models_cache, server}`。
- **テスト**: 削除の影響で落ちないことを**先に退避して確認**してから消した。
  19 本のうち 16 本は移植先（`h3_server/krea2_*.py`）へ向け直し済みで、用済みの 3 本
  （`t_local` / `t_local_h3` / `t_zimage_removed`）は削除した。**削除後に 22 スイート全 PASS**
  （AST 差分テストは `SKIP 元ファイルが無いので B* を省略` と正しく劣化した）。
- **削除後の実機スモーク（`smoke_krea2.py`）も ALL OK**: ComfyUI 起動 → 中核ノード 4 種 ON →
  同じ seed で prompt だけ変えた 2 枚（34.2s / 20.2s）の**ハッシュが違う** → 2-pass・SeedVariance の
  配線・年齢アンカー・写真品質句・vignette なし まで PNG の実ワークフローで確認。

**まだ残っている手作業**: ①**実機のアプリでの通し操作が未確認**（スワイプの感触・`Pictures/SynbaiH3` への
保存・会話の往復）。APK は release 5.4MB でビルド済み。②**xAI のキーが失効している**
（`Incorrect API key provided`）。会話は OpenRouter 経由の hermes で動くが、Grok を戻すなら
console.x.ai で再発行して `C:/synbai_h3/secrets.env` の `XAI_API_KEY` を差し替える。
なお bridge は**キーが空のときしか**フォールバックしなかったので、移植版には
`_llm_key_alive` / `_LLM_DEAD`（**無効キーを検出したら自動で hermes に落ちる**）を足してある。

---

## 既知の制約・注意点

- **Z-Image Turbo で画像が真っ黒になる**: CLIPLoader の type が `lumina2` になっているか確認する。デフォルトのままだと失敗する。
- **T4 で ComfyUI が起動中にクラッシュ・セルが勝手に止まる**: VRAM 不足による OOM。`--lowvram` はデフォルト有効。それでも落ちる場合は FP8 に切替（VRAM プロファイル節参照）。ログは `/content/comfyui.log` に保存される（`!tail -80 /content/comfyui.log` で確認）。
- **BF16 が動かない環境**: T4 16GB では Z-Image Turbo BF16 + Qwen3 encoder (~20GB 合計) で常に OOM 境界。`--lowvram` + FP8 の組み合わせが最も安定する。
- **初回 DL の所要時間**: Z-Image Turbo の全ファイルで約 20GB。aria2 16 並列でも 15〜30 分かかる。2回目以降は Drive から即ロード。
- **Colab セッション制限**: Pro でも 12 時間で切断される。長時間ジョブには不向き。
- **Drive 容量**: モデルを増やすと簡単に 50GB を超える。Drive の空き容量に注意。
- **進捗バーが 56% 付近で停滞して見える**: ComfyUI のキュー進捗バーは「完了ノード数/全ノード数」で計算される。yahuoku2/yahuoku3 のノード構成で、KSampler 開始時点で前段ノードが完了するため停滞して見える。KSampler は 1 ノード扱いで内部 step 進行中は外側バーが更新されないだけで、生成は正常に完了する。複数枚生成時は停滞時間が長く感じられるが ComfyUI の仕様で、ワークフロー側の問題ではない。
- **[Video Studio] TI2V-5B は sharded 版不可**: Wan-AI 公式の TI2V-5B は 3 ファイル分割のため `CheckpointLoaderSimple` / `UNETLoader` に対応しない。Comfy-Org repackaged の単一 fp16 ファイルのみサポート。ファイルが存在しない場合は `TI2V_5B_AVAILABLE=False` にして A14B のみで動作する。
- **[Video Studio] A14B VAE と 5B VAE は別ファイル**: A14B は `wan_2.1_vae.safetensors`、5B は `wan2.2_vae.safetensors`。間違えるとデコードが完全に失敗する。
- **[Video Studio] 初回モデル DL は約 30GB**: Drive キャッシュ後の 2 回目以降は `shutil.copy2` でローカルにコピーするだけ（Drive FUSE 経由の読み込みより約 3〜5 倍高速）。
- **[Video Studio] 8188 ポートは Z-Image Turbo と排他**: ComfyUI を 2 つ同時起動することは不可。Video Studio 使用中は Z-Image Turbo ノートを停止する。
- **[Video Studio] L4 GPU 以外では動作不保証**: A14B GGUF 二段で最大 22GB VRAM を使用する。T4 (16GB) では OOM になる。
- **[Video Studio] UI アクセスは localhost.run (SSH リバーストンネル)**: `*.lhr.life` URL をクリックするだけで ComfyUI が開ける。Tunnel Password 入力は不要。cloudflared は 2026.5 時点で `*.trycloudflare.com` の anonymous アクセスを全バージョン（`2024.12.2` 含む）で 403 ブロックするため使用不可（実機検証済み）。ComfyUI 0.20.1 以降はリモートドメイン（`*.lhr.life`）からのアクセスを CORS でブロックするため、起動コマンドに `--enable-cors-header "*"` が必須（ないと URL は取得できるがブラウザで 403 になる）。
- **[Video Studio] TI2V-5B の可用性は usage ノート cell2 のモデルコピー時に決まる**: `TI2V_5B_AVAILABLE` フラグは usage cell2 がコピー完了後に `wan2.2_ti2v_5B_fp16.safetensors` の存在とサイズ > 0 で判定する。setup cell3 の DL が失敗しても bundle 自体には影響せず、usage 実行時に `TI2V_5B_AVAILABLE=False` となるだけで A14B は引き続き使用可能。
- **[HiDream] L4 GPU 専用**: Llama 3.1 8B fp8 text encoder 単体で ~8GB、4 encoder 合計 ~15GB + diffusion 17GB で L4 24GB がほぼ満杯。T4 (16GB) は text encoder ロード段階で OOM になる。
- **[HiDream] セル4 は `comfy_proc.wait()` でブロックし Colab idle 切断を防ぐ**: `_url_event.wait()` で URL 確定を待機し URL 表示後に `comfy_proc.wait()` へ移行。Colab は「セル実行中」の間 idle 切断しないため、長時間 UI で使い続けても切断されない（2026-05-14 設計変更）。ComfyUI は OS 別プロセスなので Stop ボタン（kernel への SIGINT → `KeyboardInterrupt`）でセルだけ止まり ComfyUI はバックグラウンド継続。Stop 後は `generate_image()` が呼び出せる。
- **[HiDream] URL は ComfyUI 起動から約 1〜3 分後に表示される**: セル4 実行後、`⏳ URL を待機中です...` → `[wait] ComfyUI 起動待ち...` → `[setup] pre-warm 完了` → `[setup] localhost.run 接続中...` の順で進捗ログが流れ、その後 URL が出て「✅ URL が表示されました。セルは稼働継続中です」が表示される。セル4 は Stop まで実行し続ける（セル3 は先行して即時完了済みであること）。
- **[HiDream] localhost.run URL は ANSI 装飾されることがある**: `_run_tunnel` 内で ANSI エスケープ除去 + 単独 regex `[a-z0-9-]+\.lhr\.life` で URL を抽出（Video Studio と同じ実装）。localhost.run free/anonymous の tunnel URL は必ず `*.lhr.life` であり、welcome バナーに含まれる `admin.localhost.run` / `x.com/localhost_run` 等の他 URL を構造的に除外する（フォールバック regex は 2026-05-13 に段階的撤去）。URL が取れない場合は `⚠️ localhost.run から URL を取得できませんでした (ssh exit=N)` と ssh 出力末尾 20 行が表示される。
- **[HiDream] cfg=1.0 では negative が事実上無効**: Dev バリアントは cfg=1.0 固定設計。negative を効かせたい場合は cfg=2.0〜4.5, steps=40（品質低下の可能性あり）。
- **[HiDream] Llama 3.1 Community License**: `llama_3.1_8b_instruct_fp8_scaled.safetensors` は Meta の Community License に従う。商用利用可能だが月間アクティブユーザー 700M 超の場合は別途ライセンスが必要。
- **[HiDream] 初回モデル DL は約 32GB**: HF リポジトリから約 32GB（diffusion 17GB + text encoder 15GB）ダウンロードする。Drive キャッシュ後の 2 回目以降は `shutil.copy2` でローカルにコピーするだけ。
- **[HiDream] 3 LoRA 同時使用の強度に注意**: 3 枚同時に `strength=1.0` で使用すると過学習的な効果が累積する。2 枚以上同時使用時は `strength=0.6〜0.8` を推奨。
- **[HiDream] UI 用 WF JSON の KSampler `widgets_values` には `"randomize"` を入れる**: ComfyUI 0.20 系以降で KSampler ノードに `control_after_generate` widget が追加されたため、`[seed, steps, cfg, sampler_name, scheduler, denoise]` の 6 要素配列だと widget が 1 つずつ右にシフトして「cfg='lcm', sampler_name='normal', scheduler=1」というエラー 3 連を起こす（2026-05-13 実証）。正しい並びは `[seed, "randomize", steps, cfg, sampler_name, scheduler, denoise]` の 7 要素。cell3 の Python `_submit_workflow()` はキー名 dict 管理なので影響を受けない（UI 経由のみ問題）。
- **[Video Studio] cell3 が `Database upgraded → Stopped server` で即終了する**: ComfyUI が DB マイグレーション直後に silent crash している状態。cell3 が自動で `[diag]` ブロック（ログ末尾 150 行 + 復旧ガイド）を出力するのでエラー内容を確認する。`ImportError` / `ModuleNotFoundError` → setup 再実行。それ以外のエラーなしで `Stopped server` だけ → `COMFYUI_COMMIT` を HEAD → 特定ハッシュにピン止め（Colab で `!git -C /content/synbai_video_studio/ComfyUI rev-parse HEAD` で現在値を確認）。全ログは `!cat /content/comfyui_video_studio.log`。

---

## してはいけないこと

> **見出しの読み方（2026-09-18）**: `[Discord Bridge]` / `[Unified Bridge]` / `[Unified Bridge / Krea2]` は
> **出典の表示**であって、現在の置き場所ではない。Discord 資産は全廃したが、**Krea2 の生成品質と
> 会話エンジンの知見は `h3_server/krea2_core.py` / `krea2_chat.py` / `krea2_state.py` / `krea2_review.py` へ
> 逐語移植済みで今も現役**。`/tune` → `PUT /v1/krea2/tuning`、`channel.send` → `ChatSink`、
> `channel_id` → 単一セッション（0 固定）と読み替える（対応表は末尾の
> 「Krea2 画像生成の禁止事項」節）。`[Video Studio]` / `[HiDream]` / `[Hakase]` / `[LTX V2V setup]` /
> `[Krea2 LoRA 学習]` は**ノートが残っている**のでそのまま有効。

- **[Unified Bridge / Krea2] 履歴の閾値が下がって再発（2026-09-06 実測）＝履歴 4 ターン（8 件）へ**: suzuki で「生成キューが入らない」。`chat.log` の失敗シグネチャは 08-31 と同一（`hops=3 forced=True queued=なし`、生成は 07:02 で停止・ComfyUI は正常）。**実 API で再現**（実機と同じ system＝`_CHAT_SYSTEM_KREA2` 18,379 字 + `_KREA2_FEWSHOT` 10,580 字 ＝ 28,961 字、実履歴、tool_choice 強制、grok-4.3、reasoning_effort=high）:
  | 履歴 | ツールを呼んだ回数 |
  |---|---|
  | 12 件（実機の状態） | **0/4** |
  | 8 件 | 3/3 |
  | 4 件 | 3/3 |
  | 2 件 | 3/3 |
  | 0 件 | 4/4 |
  | 約束のみ除去（7 件） | **1/3** |
  | 12 件・few-shot 無し system(18k) | **1/3** |
→ 08-31 に「12 件までは ✅」と測ったが、**system が育って閾値が 12 件を割った**。`_prune_history_krea2(max_turns=6→4)`（12→8 件）と保存側 `_k2_pairsafe_trim`（12→8 件、`_gen_local_bridge.py` の repl）を**揃えて**下げた。**守ること**: ①ランタイム側と保存側を必ず同じ件数にする（片方だけ伸ばすと再起動で長い履歴が復元されて再発）②**「tool_calls の無い assistant を履歴から除く」対策を採らない**＝7 件に減らしても 1/3 と**悪化**した（user が連続して alternation が壊れるため。件数だけの問題ではない）③system を伸ばしたら履歴の上限を見直す（今回は私が同日に濡れ肌・明るさ・oily highlights の追記をしており、それも数百字ぶん寄与）。
**切り分けで踏んだ罠（繰り返さない）**: 最初の再現で system を `_CHAT_SYSTEM_KREA2` だけ（18,379 字）で組んだところ **12 件でも 3/3 成功**し、危うく「問題なし」と報告しかけた。**実機ログの `syslen`（33,177）と突き合わせて再現が甘いと気づいた**のが分かれ目。**再現は必ず `syslen` を合わせてから判断する**。なお 18k + 12 件は effort 無しで 3/3・effort=high で 1/3 だった（n=3 ずつ）＝`reasoning_effort` が悪化させる可能性はあるが**未確定**（08-31 には差無しと測っている）。**即時の回復手段は `/chat_reset`**（履歴 0 件 → 4/4）。`GROK_MODEL=grok-4.6` にすれば長い履歴でも呼ぶが 1 応答 20〜41 秒（08-31 実測）。
- **[Unified Bridge / Krea2] 会話履歴の長さがツール呼び出しを殺す（2026-08-31、「生成キューが入らない」根治）＝履歴 6 ターン上限を戻さない**: 実機で「お任せ5枚」が 3 hop とも本文だけ・0 枚になった。`logs/chat.log` に `forced=True hops=3 syslen=35949 queued=なし` が残り、**tool_choice で generate_krea2 を強制しているのにモデルが content しか返していない**ことが判明。bot と同じ OpenAI SDK・同じ system・実履歴で xAI を直接叩いて切り分けた。
  - **実測（grok-4.3・tool_choice 強制・実 system）**: 履歴 0/4/8/12 件 → ✅ 呼ぶ ／ 16 件 → △1/2 ／ **20・30・48・60 件 → ★0/2（強制してすら呼ばない）**。総文字数ではなく**メッセージ件数**が効く（27,557 字/12 件は通り、21,946 字/30 件は通らない）。**本文だけの assistant を送信から除いても効果なし（53 件で 0/3）**＝件数の上限が唯一効く手。
  - **引き金は自分の 08-30 の変更**: 「Pod 時代は 30 ターン」を理由に `_prune_history_krea2` を 20→30 ターン（60 メッセージ）へ戻したこと。Pod 当時より system も few-shot も大きいため、その組み合わせが限界を越えた。**→ 6 ターン（12 メッセージ）に詰め、保存側 `_k2_pairsafe_trim` も 60→12 件に揃えた**（長い履歴を復元して再発させない）。
  - **モデル差（重要）**: 同じ実履歴 60 件で **grok-4.3 は 0/2、grok-4.6 は 2/2** で呼ぶ。4.6 なら長い履歴を保ったまま動く（ただし 1 応答 20〜41 秒）。`GROK_MODEL` の 1 行でいつでも切替可能＝**「短い記憶で速い 4.3」か「長い記憶で遅い 4.6」かの選択**。
  - **併せて入れたもの**: ①`_krea2_strip_nudges`＝リトライの催促（`⚠️ いまの応答は本文だけで…`）とそれに対する tool_calls なし assistant を**ターン終了時に履歴から落とす**（`chat_turn_krea2` の finally。放置すると履歴が失敗ペアで埋まり件数を無駄に食う）②明示的な生成依頼（`_gen_strong`）は **hop0 から tool_choice を強制**（`_force_now`。従来はリトライの hop1 まで強制されなかった）③`logs/chat.log` に `hops / forced / syslen / effort / queued` を追加（今回この情報が無く実 API を叩く羽目になった）。
  - **外れた仮説（記録・繰り返さない）**: ①「`reasoning_effort=high` が原因」→ n=1 で断定したが、回数を増やすと effort の有無で差は無かった ②「system が 27k 字に育ったのが原因」→ 同じ system でも履歴なしなら呼ぶ ③「bot 自身の失敗が手本になる自己強化ループ」→ **健全な履歴（tool_calls 10 件を含む前半 30 件）でも 0/2** で、内容ではなく件数が支配的だった。**n=1 で原因を断定しない**。
  - **守ること**: ①`_prune_history_krea2` の 6 ターンと保存側 12 件を**揃えたまま**にする（片方だけ伸ばすと再起動で長い履歴が復元されて再発）②履歴を伸ばしたくなったら**先に `GROK_MODEL=grok-4.6` にしてから**伸ばす（4.3 では 20 件で壊れる）③`_krea2_strip_nudges` を外さない④`chat.log` の追加フィールドを消さない。
  - **検証**: 17 スイート PASS・`_check_risky_patterns.py` ALL OK・稼働中の `bridge_body.py` で `max_turns=6` / 保存 12 件 / 催促掃除 / hop0 強制 を確認。汚染された履歴（41 件・60 件）はデプロイ時にクリア済み。**実機で生成成功を確認（2026-08-31 09:01・19 枚）**。**健全時の `chat.log` の形＝`hops=1 forced=True queued=<依頼枚数> syslen≈32,000`**（修正前は `hops=3 queued=なし` だった）。`hops` が 2 以上になる／`queued` が空のときは同じ事故を疑い、まず履歴の件数を見る。
- **[Unified Bridge / Krea2] `KREA2_POD_PROMPT`＝Pod 時代のプロンプト整形に戻すモード（2026-08-30、「指示に対して違った解釈をして生成する」「理解度はランポッド時代が一番よかった」の根治）を巻き戻さない**: ユーザー証言と、**生成済み PNG 586 枚の埋め込みワークフロー**・`logs/chat.log`・実会話 33 発話・**Pod 時代のスナップショット `_bak_remote3/`** の実測が完全に一致した。**LLM は指示に忠実で、壊していたのは Pod 以降に足した機械注入だった。**真実のソースは `_gen_unified_bridge.py` の `KREA2_ENGINE`（`_patch_pod_mode.py`）。
  - **実測（主犯＝カメラ機械注入）**: `_krea2_camera_spec` は framing を user_text →無ければ**LLM の英語プロンプト**の順で検出し、`close` なら `_KREA2_CAM_CLOSE_LEAD`（**her face filling most of the frame**）をプロンプト先頭に前置する。**顔アップ lead が入った 152 枚のうち 106 枚（70%）で、LLM 自身は顔以外に寄れと書いていた**（性器 51／オーラル 40／尻 10／陰唇 5）。しかも**ユーザーが日本語で寄りを指定した回数は 33 発話中 0 回**＝`_CAM_CLOSE_JP` が一度も一致しておらず、**152 枚すべてが英文からの誤検出**で、ユーザー指示を守った例は 1 件も無かった。実例: LLM が `Extreme close-up of her plump detailed buttocks, camera focused on her rear` と書いたのに、先頭に「顔で画面を埋めろ」、末尾に `crisp focus on the face` が付いていた。
  - **Pod 版との実差分（`_bak_remote3`）**: カメラ注入**無し** / `_fidelity_inject`**無し** / 学習・市場・蒸留の注入は**常時**（現在は 08-19 で「おまかせ時のみ」に条件化）/ `reasoning_effort` は**常時 high**（現在は生成ターンのみ）/ few-shot **11 例**（現在 10）/ system 14,298 字（現在 17,200）/ モデル grok-4.3。
  - **P1 単一フラグ `KREA2_POD_PROMPT`（既定 True）**: Pod 以降の「プロンプト整形」だけを一括で止める。①`krea2_camera` の既定を 1→0（`_cam_default`。`_krea2_camera_spec` が `None` を返し lead も neg も focus swap も不発）②`_act_scene = (not KREA2_POD_PROMPT) and _krea2_is_act_scene(...)`（行為シーン由来の解剖句・多体分離句も止める）③`_fidelity_inject = '' if KREA2_POD_PROMPT else (...)` ④`_inject_all = _omakase_pure or KREA2_POD_PROMPT`（学習/市場/蒸留/ビジュアルを常時注入へ）⑤grok の `reasoning_effort` を `(KREA2_POD_PROMPT or _gen_strong or ...)` で常時 high。**コードは 1 行も消していない**＝`KREA2_POD_PROMPT=False` で 2026-08-30 までの実装がそのまま戻る（`_tests/t_pod_mode.py` の R 系が `_bak_pod/unified.before_pod.ipynb` と byte 一致で担保）。個別復帰は `/tune krea2_camera 1` 等で可能。
  - **P2 few-shot に Pod の 3 例を逐語で復帰**: 「ぽっちゃり体型で日焼け跡残ったギャルを3枚」（体型・肌の指定属性は全要素に必ず入れる）／「陰毛濃いめ・腋毛ありのヌードを2枚」（身体ディテール指定は必ず英語で prompt に入れる）／「同棲彼氏目線でエッチなの3枚」（pov の生活導線）。**3 例とも「ユーザーが指定した属性を全プロンプトに落とさず写す」ことを教える教材**で、08-17 の速度対策（few-shot 9,830→6,702 字）で削られ Pod には未反映だった。few-shot は 9,000 字超に回復（`_KREA2_FEWSHOT` は `Example (` 以降の自動抽出なので native FC にも自動で届く）。
  - **モデルを grok-4.3 に戻した**（`secrets.env` の `GROK_MODEL`・再起動のみ）。08-30 朝に 4.6 へ上げたが、実機ログで 1 応答 122〜521 秒・最長 72 分。Pod 時代は 4.3。
  - **P3（system prompt の削減）は実施しなかった**: 計画時に「【光の語彙】が 3 回ある＝重複」と見立てたが、**確認したら定義は 1 箇所で残り 2 つは「詳細は【光の語彙】」という参照**だった。残る増分（【アングル・構図】【ユーザー指定属性の絶対維持】）はどちらも**忠実性・構図に効く方向**なので、字数を Pod に合わせるためだけに削るのは逆効果と判断して見送った。
  - **守ること**: ①`KREA2_POD_PROMPT=False` で今日までの実装（カメラ注入・act 分岐・忠実翻訳）が**byte 一致で戻る**状態を保つ（`t_pod_mode.py` の R 系）②カメラ関連の定数・関数を**削除しない**（日本語で「顔アップで」と言われたときに強制する手段。`/tune krea2_camera 1` で復帰）③`_ask_inject`（質問ターン）と `_gen_long`（長文の生成意図）は**画像プロンプトを変えない**ので Pod モードでも残す④安全系（`/stop`・保存の原子化と検証・嘘の成功の修正・ngrok 孤児掃除・torch/Blackwell ガード）はどのモードでも維持⑤`t_camera.py` / `t_act_camera.py` は `build_ns` が `KREA2_POD_PROMPT=False` を注入して**カメラ機能そのもの**を検証する（Pod モードの既定は `t_pod_mode.py` が検証）。
  - **検証**: 赤テスト先行で `_tests/t_pod_mode.py` を新設（P 系＝機械注入の停止 / R 系＝可逆性の byte 一致 / S 系＝各ゲートと few-shot の静的検査）。`run_all.py` に登録（**17 スイート**）。`t_fidelity.py`（`_inject_all` と三項化に追従）と `t_long_intent.py`（reasoning_effort の条件）も更新。`_check_risky_patterns.py` ALL OK。稼働中の `bridge_body.py` で 「英語の寄り→`None`」「日本語の顔アップ→`None`」「`/tune krea2_camera 1`→復帰」を実機確認。**ただし実際の生成 A/B は未実施**（デプロイと起動確認まで）。
- **[Unified Bridge / Krea2] 行為シーンの構図修正（2026-08-30、「クンニの構図が出ない」根治）を巻き戻さない**: ユーザー報告を、生成済み PNG **249 枚に埋め込まれたワークフロー**・実会話・コード経路・Civitai の実測で調べた。**モデルの限界ではなく、自前のカメラ注入がプロンプトを書き換えていたのが主因**で、クンニ系の生成 **94 枚すべて**が同じ壊れ方をしていた。真実のソースは `_gen_unified_bridge.py` の `KREA2_ENGINE`（`_patch_act_camera.py` / `_patch_act_sysprompt.py`）。
  - **原因A（主犯）＝「行為のアップ」が「顔のアップ」に化ける**: LLM が英語プロンプトに `Close-up shot ... focusing on the oral sex` と書く → `_CAM_CLOSE_EN_RE` の `close[ -]?up` にマッチ → `framing=close` → `_KREA2_CAM_CLOSE_LEAD`（**her face filling most of the frame**）を**プロンプト先頭（Krea2 で最も効く位置）**に前置。実プロンプト 1,120 字のうち先頭 ~185 字が機械注入で、そのうち 3 つ（顔アップ lead / 年齢アンカーの `fresh young face` / 末尾の `crisp focus on the face`）が顔を指し、行為の核心 `tongue extended licking her clit and labia` は 450 字目付近＝最も効かない場所にあった。
  - **原因B〜G**: focus swap は `full`/`low` でしか発火せず `crisp focus on the face` が残る ／ **解剖句も `full`/`low` でしか入らない**＝2 体が絡む＝融合が最も起きやすい条件で補強ゼロ（ユーザーが手で `bodies clearly separated with no merging` と書いて補っていた）／ 解像度ガードが縦 1024×1536 を強制（2 人が横に並ぶ構図に不利）／ `_KREA2_QUALITY_LORAS`・`_KREA2_NSFW_LORAS` の **5 本すべて default 0.0**（07-16 の固定 LoRA 全廃）で `scene_type` を何にしても 1 本も乗らない ／ cfg=1.0 で negative は inert。
  - **P1 close-up の意味を分岐**: `_KREA2_ACT_RE`（cunnilingus/licking/between her legs/two … women/クンニ/レズ/舐め/挿入 等）＋ `_krea2_is_act_scene(prompt, user_text)` を新設。行為シーンの `close` では `_KREA2_CAM_CLOSE_LEAD_ACT`（**point of contact between them, keeps both of their bodies inside the frame**）を使い、`_KREA2_CAM_NEG_CLOSE`（`full body, wide shot…`＝2 体を収める枠の否定）は**足さない**。`swap_focus` を行為×close でも True にし、`_KREA2_CAM_FOCUS_SWAPS_ACT` で `crisp focus on the face` → `crisp focus on the point of contact between them` に置換。戻り値に `act` と `focus_swaps` を追加し、消費側は `_cam.get('focus_swaps') or _KREA2_CAM_FOCUS_SWAPS`（キーが無ければ従来表＝後方互換）。
  - **P2 解剖補強を行為シーンにも**: ゲートを `_act_scene or (_cam and (framing==full or height==low))` に拡張し、**カメラ語が 1 つも無い行為プロンプトでも入る**ようにした（従来は `_cam` が無いと素通り）。行為時は `_KREA2_MULTI_BODY_CLAUSE`（two distinct separate bodies / no merging or fusing of limbs or torsos / correct number of arms and legs for each person）も付加＝ユーザーが毎回手で書いていた分をコードへ移した。
  - **P3 行為シーンは横長を既定に**: 解像度ガードで、`scene_type in (oral/sex/lesbian)` か `_krea2_is_act_scene` が真、かつユーザーがサイズ未指定なら既定を **1536×1024**（画素数は同じで向きだけ反転）。通知文に「行為シーンなので横長」と理由を出す。「縦で」と言えば従来どおり。
  - **P1b LLM 側**: 【アングル・構図】節に「複数人の行為シーンで寄るときは `close-up shot` とだけ書かず `close framing on the point of contact, both bodies still in frame` と**何に寄るか**を書く」「2 人の位置関係を先に書きカメラは最後」の 2 行。機械側（P1）が主で補助。
  - **取得した LoRA（`C:\synbai\models\loras\krea2\`・検証済み）**: `lezpovlicking_v1.safetensors`（Lesbian POV Licking / トリガー `lezpovlicking` / 推奨 1.2 / **1024×576 の横長で学習**）／ `Mountfront_768_KREA.safetensors`（`MountFront`）／ `Mountback_768_KREA.safetensors`（`MountBack` / `facesitting`）。**ただし「舐める側の一人称 POV」の専用 LoRA は Krea 2 に存在しない**（cunnilingus / pov licking / eating pussy / face between legs / muff diving 等で Civitai を検索して該当なし）。`lezpovlicking` は**受け側**の POV で向きが逆＝補助であって解ではない。舐める側 POV は **P1〜P3 の構図修正 + `/pose` の img2img（`krea2_ref_denoise` 0.5〜0.65）**が本命。
  - **運用ノブ（コード変更なし）**: `/lora add krea2/krea2_nud3 0.6`（**既にディスクにあるのに既定 0.0 で死んでいる**）／ `/tune krea2_cfg 1.3`（1.0 では negative が評価されない）／ `/tune krea2_face_strength 0.6` か 2 人シーンでは `/lora_clear`（顔 LoRA は単一人物に引っ張る）／ `/tune krea2_camera 0`（カメラ注入を丸ごと停止＝切り分け用）。
  - **守ること**: ①`_KREA2_CAM_CLOSE_LEAD`（顔アップ）は**削除しない**（単独人物のバストアップでは正しい挙動。行為時だけ分岐する）②`_KREA2_ACT_RE` に**単語境界 `\b` を使わない**（非 raw 文字列に落ちるとバックスペースに化ける既知の罠）③行為シーンでないときは**1 バイトも変わらない**ゲート型を維持（`_tests/t_act_camera.py` の G1 が `_bak_act/unified.before_act.ipynb` と突き合わせて守る）④`t_camera.py` の G3 は行為検体を対象外にした（**意図した差分**。弱体化ではなく不変条件の精密化）。
  - **検証**: 赤テスト先行で `_tests/t_act_camera.py` を新規作成（**修正前 10 FAIL → 修正後 0**）。`run_all.py` に登録（**16 スイート**）。`t_camera.py` の `build_ns` に行為ノードの抽出を追加。`_check_risky_patterns.py` ALL OK。**実機での生成 A/B は未実施**（デプロイと起動確認まで）。
- **[Unified Bridge / Krea2] 会話の理解度回復（2026-08-30、「複雑なプロンプトや長文の理解度が落ちた」根治）を巻き戻さない**: ユーザー報告を Pod 時代のスナップショット（`_bak_remote3/` 等）・**実会話 27 件**・**xAI 実 API** で実測比較して原因を特定した。**移設の不具合ではなく、08-16〜08-19 に入れた「速度のために理解度を削る」変更が Pod へ未デプロイのままで、ローカル移設で初めて効いた**もの。Pod=履歴 30 ターン / reasoning_effort 常時 high / few-shot 9,830 字 → 現行=20 / 生成ターンのみ / 8,015 字。真実のソースは `_gen_unified_bridge.py` の `KREA2_ENGINE`（`_patch_comprehension{,2,3}.py` で適用）。
  - **実測（推測ではない）**: ①実会話 27 件のうち **10 件（37%）** が `_gen_strong`/`_gen_soft` のどちらにも当たらない＝**長い英語プロンプトの貼り付け**（705/673/399 文字・ASCII ほぼ 100%）と**短い日本語の修正指示**。forced tool_choice も high 思考も付かず、履歴には**ユーザー自身の**「画像は1枚も生成されていません」という指摘が残っていた＝**長い入力ほど検出から漏れる逆転構造** ②`reasoning_effort='high' は長文で実際に効く（実システムプロンプト 24,772 字＋実ツール 9 個で、長い英語プロンプトのツール呼び出しが 4/5 → 5/5。grok-4.5 は effort 無しだと**「生成するね！」と言って呼ばない**＝ユーザー報告の症状そのもの）③システムプロンプト自体は Pod 比 +1,231 字・節 38→40 でほぼ同じ＝**主因ではない**。
  - **P2 会話履歴 20→30 ターン**: `_prune_history_krea2(hist, max_turns=30)`。保存側 `_k2_pairsafe_trim` の 60 件と揃う。**CLAUDE.md は 07-08 から「両者を不一致に戻さない」と書いていたが、prune 側は一度も 30 になっていなかった**（08-17 の速度対策で 20 のまま）。「そのポーズを固定したまま」のような直前参照の修正指示は履歴が命なので 20 に戻さない。
  - **P3 `_gen_long`（長文の生成意図）**: 120 字以上かつ ASCII 率 80% 以上かつ画像記述語を含む英文 ／ 150 字以上かつ衣装・背景・光・ポーズのカテゴリを 2 つ以上含む和文 → `_gen_soft` に合流し `reasoning_effort` の条件も `_gen_strong or _force_gen_tool or _gen_long` に拡張。**forced tool_choice には載せない**（「取りこぼしは直すが勝手に生成は増やさない」既存の非対称を維持）。`_explicit_gen` の行は **1 バイトも変えない**（`t_gate.py` の終端アンカー）。
  - **P4 `_convo_ask` の部分一致を 4 モード化**: 旧実装は `教えて|なんで|理由|説明|どう思う` 等を**裸の部分一致**で見ており、「なんでもいいから5枚作って」「背景は何でもいいから3枚」「説明的なポーズじゃなくて…作って」等**現実的な言い回し 8 件中 6 件で誤爆**し、`tool_choice='none' で generate を**構造的に呼べなく**していた（`ENABLE_TOOL_GATING=False` でも回避不能）。→ **HARD**（`生成する前に`/`生成しないで`＝明示 no-gen のみ `tool_choice='none'`）／**SOFT**（質問の手がかりだけ＝生成語を落とすだけ・gating 経由で逃げ道あり）／**BOTH**（質問＋明確な生成指示＝答えて、かつ生成）／通常 に分離。誤爆語（`なんでも`/`何でも`/`どうでもいい`/`説明的`/**`作り物`**）を**先にマスク**し、疑問詞は**同じ文に疑問の終わり**がある時だけ質問扱い。**`_no_gen_now` もマスク後の `_ask_text` で判定する**（「作り物っぽくしないでほしい」＝フォトリアル指示を "生成しないで" と誤読していた。新テストが検出）。質問ターンでは `_gen_edit` も解除し、`_bot_commit` は `and not _ask_turn`。
  - **モデル grok-4.6**（`secrets.env` の `GROK_MODEL` 1 行・コード変更なし・再起動で反映）: **EU Pod で 403 だった grok-4.5/4.6 が日本からは使える**（`/v1/models` に出て実際に応答する）。実システムプロンプト＋ツールで 4 ケースとも正しくツールを呼び前置きも出す。**ただし 1 応答 20〜41 秒（4.3 は 3〜16 秒）**＝生成 1 枚 12 秒より会話の待ちが長い。合わなければ `secrets.env` を 4.3 に戻して再起動。
  - **P5 会話ログ `logs/chat.log`**（`_gen_local_bridge.py`・ローカル運用のみ・`ENABLE_CHAT_LOG` で停止可）: 1 ターン 1 行の JSONL（判定・モデル・入力長・所要秒）。**発話本文は先頭 40 字だけ**（NSFW を平文で残さない）。今回の切り分けに丸一日かかった最大の理由が「以前の挙動がどこにも残っていない」ことだったので、次は推測しない。
  - **回帰テスト**: `_tests/t_convo_ask.py`（21 ケース＋静的検査。**修正前は 13 FAIL**）/ `_tests/t_long_intent.py`（7 ケース＋静的検査）。`run_all.py` に登録（**15 スイート**）。`t_fidelity.py` の (i) は旧実装の形を検査していたので新アーキテクチャに更新した。
  - **やらないこと**: few-shot を 9,830 字に戻す（一度に変数を増やさない）／z_image 側 `chat_turn` の修正（`_resolve_engine` が常に krea2 を返すため到達しない）／システムプロンプトの大改修（主因ではない）。**Discord 実機での体感確認は未実施**（机上・実 API 実測・全スイート PASS まで）。
- **[Unified Bridge] Z-Image エンジン廃止＝Krea2 専用化（2026-08-27、ユーザー要望「もう Z-Image 使わない・チェックポイント/LoRA もいらない」）を巻き戻さない**: **Z-Image を「コード物理削除」してはいけない**＝統合 Bridge は **Z-Image がベース**で、bot 本体（`on_message`/`on_ready`/`bot.start`/`chat_turn`）は Z-Image 側（base `synbai_discord_bridge.ipynb`）にあり、Krea2 は `_gen_unified_bridge.py` がそこへ文字列注入している。base から Z-Image を抜くと generator の `repl_once` アンカーが全滅し再生成が AssertionError で止まる（base はロールバック用に温存・触らない）。**実際にやった安全な廃止（真実のソース `_gen_unified_bridge.py` / `_gen_unified_bridge_setup.py`）**: ①**`_resolve_engine(channel_id)` を `return 'krea2'` に固定**（旧 `_engine_by_channel.get(...)` ルーティングを撤去。`_engine_by_channel` と session 永続化は互換のため残置＝実質未使用）②**`/engine` スラッシュコマンド（`cmd_engine`）を完全削除**（Krea2 一択で無意味。unified スラッシュ **45→44**、`_check_risky_patterns.py` の期待値も 44 に更新）③**`AVAILABLE_CKPTS = []` に空固定**（`/checkpoint` の Z-Image 一覧を空に。`_pick_default_ckpt` は休眠だが base の `if not files: return _DIFFUSION_MODEL_FALLBACK` 空ガードがあるので z_image ckpt ゼロでもクラッシュしない）④**setup `MODELS` から Z-Image 専用 4 エントリを削除**（`z_image_turbo`〔本体 bf16 + TE `qwen_3_4b` + VAE `ae.safetensors`〕/ `zimage_nsfw` / `zit_adult_loras`〔`uncutpenis_ZIT`・`(ZIT)_Breast-Slider`〕/ `zimage_controlnet_union`）＝今後 DL しない。**守ること／消してはいけない共有物**: ①**`_ckpt_arch_probe` / `_scan_ckpts_by_arch` は Krea2 判定（`_KREA2_AVAILABLE_CKPTS`）にも使う＝関数ごと削除しない**（Z-Image 側スキャンの呼び出しを止めるだけ）②`LORA_TRIGGERS`（**`kira-krea2-face.safetensors`→`kira_krea2,` を含む**）を残す③共有ノード/モデル（Impact-Pack/Subpack・ultralytics・`face_yolov8m.pt`・VAE-Utils・ConditioningKrea2Rebalance・SeedVarianceEnhancer）と `MODEL_SUBDIRS` の `ultralytics`/`model_patches`/`loras/krea2` copytree を残す④**`krea2_harukimix`（`harukiMIX_kr2V20Int8Convrot.safetensors`）は名前が紛らわしいが Krea2 checkpoint＝Z-Image と誤認して消さない**⑤`comfyui_controlnet_aux` 等 CUSTOM_NODES は「Z-Image 専用と断定できるノードが無い」ため触らない（安価な clone）⑥**cell2 Fix C にアーキ除外フィルタは入れない**（`_ckpt_arch_probe` は cell4 定義で cell2 では未定義＝順序問題。既存 Drive の Z-Image ckpt 回収は Drive 側削除で対応するので冗長）。**休眠のまま残る（無害・触らない）**: Z-Image の `chat_turn`/`generate_yahuoku`/`_make_yahuoku_wf`/`_pick_default_ckpt`/`_TRIGGERS` の `zitpussy,`/`anus,`・setup の WF JSON 埋め込み（`yahuoku2/3.json`・`z_image_turbo_official.json`＝UI 参照用の休眠ファイル・DL されない・生成物にモデル名 `z_image_turbo_bf16.safetensors` が 3 件残るがこれは埋め込み WF 内の UNETLoader 参照であって DL 経路ではない）。**回帰防止テスト `_tests/t_zimage_removed.py`**（`_resolve_engine`=krea2・AVAILABLE_CKPTS 空・`/engine` 不在・setup の Z-Image DL 5 文字列不在・共有物/Krea2 資産温存）。**検証**: 両 generator 再生成（bridge 9 cells / setup 5 cells）→ `_tests/run_all.py`（**11 スイート PASS**）→ `_check_risky_patterns.py`（ALL OK・**slash 44**）。**既存 Drive の Z-Image モデル回収**はユーザー選択で実施（実行時・1 件ずつ確認・ゴミ箱経由。`ae.safetensors`/`qwen_3_4b` は Z-Image 専用なので削除可だが**名前で二重確認**＝Krea2 の `qwen_image_vae`/`qwen3vl_4b_fp8_scaled` を巻き込まない。トークン期限切れ/2 アカウント重複 synbai に注意）。**Colab/RunPod 実機未検証（机上まで）＝要再デプロイ**。

- **[Unified Bridge] Colab クロス構成の outputs/approved を Drive へ明示 push（2026-08-18、「生成/振り分けした画像が Drive に保存されない」根治）を外さない**: suzuki（rayout Colab → synbai311 Drive をクロス保存）で **08-18 に生成・振り分けした画像が Drive に 1 枚も無い**（rclone 実測 `outputs/2026-08-18`=0）。ただし 08-17 23:23 までは正常保存。原因（コード逐語＋ユーザー回答で確定）＝**Colab のクロス保存は rclone マウントの非同期 writeback に完全依存**し、明示 push も終了時 flush も無い。`_save_approved`（base `synbai_discord_bridge.ipynb`）は `shutil.copy2` で `OUTPUT_BASE/approved/…`（＝`/content/drive/MyDrive/synbai/unified_bridge/outputs` の rclone マウント点）に書くだけ＝**ローカル vfs キャッシュ（`/root/.cache/rclone/vfs/gdrive/…`）には成功する（bot が「保存成功」とパス表示するのはこれ）が、裏の writeback が止まると Drive に出ない**。マウントは `--vfs-cache-mode full`（`--vfs-write-back` 未指定=既定5s・`--rc` なし・`--daemon` でない Popen・atexit/flush なし）。writeback 停止の本命は**共有 client_id のレート制限**（`gdrive` remote が rclone 共有 client_id 使用＝低 quota・403 で延々リトライ。日次 quota 依存で「08-17 は上がり 08-18 は止まる」ムラを説明。実機 `/content/rclone_mount.log` で確定）。真実のソース `_gen_unified_bridge.py`（`_patch_savepush.py` で適用）。**恒久対策（Part 2）**: ①**cell2 のマウント成功分岐（`if _rclone_conf:`）内**に `_outputs_autopush` デーモン（60 秒毎に **当日フォルダ + approved だけ** を `rclone copy --update --drive-skip-shortcuts --retries 5`＝writeback を迂回して明示 push、二重起動ガード `_outputs_autopush_started`、mount マウント確認付き）②**bot の finally**（c8・`await bot.close()` の repl と同ブロック）に最終 flush（`_rclone_push_remote` が有れば 1 回 `rclone copy` を timeout 180s で）。**守ること**: ①push は**当日+approved に絞る**（全 outputs を毎分なめない）②`--drive-skip-shortcuts` を付ける（マウントと同じ実フォルダ B に書く＝ズレ防止）③`IS_COLAB and _rclone_conf`（クロス構成）でだけ発火＝通常 Colab（drive.mount）/RunPod（`not IS_COLAB`）は**一切不変**（daemon は `_rclone_push_remote` が未設定なら起動しない）④base ノート・`_compat_block.py` は触らない⑤マウントを `--vfs-cache-mode` off/minimal に変えない（読みが Drive 直＝生成激遅）。**回収（Part 1・セッション生存中のみ）**: suzuki の Colab で `rclone copy /content/drive/MyDrive/synbai/unified_bridge/outputs/{当日|approved} gdrive:同 --retries 10`（マウント→remote 直 copy で writeback 迂回）。**根本（Part 3・推奨）**: 共有 client_id を個人 client_id に置換（quota 跳ね上げ・共有版は 2026 中に停止予定）。**Colab 実機未検証**（机上: 再生成・8 スイート・risky ALL OK・daemon がクロス分岐内であることを構造確認）。**Part 2 は再デプロイ後に有効**（suzuki の稼働ノートは旧版なので、まず Part 1 で今日の分を回収）。

- **[Unified Bridge] 保存パイプライン堅牢化（2026-08-22、「勝手に synbai フォルダに保存」＋「振り分けた画像が Drive に入らない」の根治）を巻き戻さない**: ユーザー報告 ①daisuke だけ Drive に勝手に `synbai` フォルダを作って保存する ②振り分け保存した画像が Drive に入っていないことがある。**Drive 実測で確定した物証**: synbai311 の `approved/2026-08-20/krea2/` は `manifest.jsonl`（台帳）に記録があるのに**画像が `image_00002/00007/00008/00009` と連番が飛んでいた**＝台帳に載ったのに実体が Drive に届いていない。**症状を完全に説明する経路（サブエージェント2本で逐語確認）**: (a) **rclone mount 失敗 → `drive.mount` へサイレント切替**（print 1 行だけで Discord 通知も中断も無し）。このとき**マウント点は `/content/drive` になり `/content/drive/MyDrive` はマウント点でなくなる**ため **`os.path.ismount('/content/drive/MyDrive')` が False** → **08-18 に入れた保険（`_outputs_autopush` と終了時 final flush）のガードが両方とも永久に空振り**。しかも `_rclone_push_remote` は**マウント成否判定より前**にセットされ「push 先はある」ように見えていた。(b) **`_save_approved` に検証が皆無**＝`copy2` は rclone FUSE の**ローカルキャッシュに書けた時点で成功**を返すので**必ず「✅ 保存しました」と表示**される。**対処（3 層）**: 【層1・generator】`_drive_mount_mode`（`'rclone'`/`'fallback'`/`'plain'`）を**マウント成否判定の後**に記録し、**fallback 時は `_rclone_push_remote` を pop**（誤認防止）＋`on_ready` で**1 回だけ** Discord 警告（cell2 時点は bot 未起動なので通知不可能）＋`/status`・`/panel` に保存先を表示。**生成は止めない**。【層2・base cell5】`_save_approved` を**空き容量チェック→`.part`(pid+乱数のユニーク名)→サイズ検証→`os.replace`**（同ノートの `_ensure_model_local` の作法に統一）。不一致は `.part` 削除して**1 回リトライ→再失敗で `OSError`**。**`manifest.jsonl` 追記を `os.replace` 成功後へ移動**（台帳と実体の乖離＝今回の物証を再発させない）。`_drive_mount_mode=='rclone'` のとき**その 1 ファイルを `rclone copyto` で単発 push**し returncode 検査（失敗しても保存は成功扱い＝デーモンが拾う・`_LAST_SAVE_PUSH_FAIL` に記録）。`_pending_images` 欠落時に **`errors` を積む**（従来は print も errors も無いのに UI は「コンソールログ参照」と言っていた）＋`_finalize_review` 戻り値に **`errors` キーを追加**（`{ok,saved,summary}` は不変）＋`/bulk_save` に `_miss` 表示。【層3・generator】autopush と final flush のガードを **`ismount` → `_drive_mount_mode=='rclone'`** に置換（fallback 時は push 先が無いので起動しない）＋**`subprocess.run` の returncode を検査**し stderr を握り潰さない＋**連続 3 回失敗で 1 回だけ通知**（10 分クールダウン・成功で 0 リセット・`_outputs_push_fail_streak`）＋**final flush の嘘を修正**（従来は returncode 未検査で「push しました」と出ていた）＋対象を**当日＋前日＋approved**に（日跨ぎで前日の raw outputs が漏れていた）。**守ること**: ①**`os.path.ismount('/content/drive/MyDrive')` を「マウントできている」判定に使わない**（`drive.mount` 時に必ず False＝今回のバグ本体。なお cell2 の rclone mount 成否判定〔:401,:406〕での使用は**正しい用途なので残す**）②`_save_approved` の戻り値契約（`dst` str）と `_bulk_save` の `{ok_count,fail_count,saved_by_variant,errors,album}` を壊さない（キー追加は可）③単発 push の失敗で**保存を失敗扱いにしない**（デーモンと flush が拾う）④push は**当日＋前日＋approved に限定**（全 outputs を毎分なめない）⑤`_compat_block.py` を触らない（他 6 ノートに波及。**RunPod push の returncode 未検査はここ由来なので今回未対応**）⑥`RCLONE_CONF` 未設定の通常 Colab / RunPod は **`_drive_mount_mode='plain'` でデーモンが起動せず挙動不変**。**Drive 側の構造問題（コードでは直せない）**: rayout ルートに `synbai` が 2 つあり **`gdrive:synbai/unified_bridge` と `gdrive311:synbai/unified_bridge` が同一フォルダに解決**する（`--drive-skip-shortcuts` は実フォルダの重複には無力）。synbai311 の `synbai` 内に owner=rayout の `upscale` が出来ているのはこれ＝**フォルダ整理でしか直らない**。**運用対処**: ローカルで両 remote が `invalid_grant`（トークン期限切れ）を実測＝**`rclone config reconnect` で作り直した conf を `RCLONE_CONF` Secret に貼り直す**のが最有力。**検証**: 赤テスト先行で `_tests/t_savepath.py` を新規作成し**修正前 13 FAIL → 修正後 FAILS=0**、run_all **10 スイート PASS**、risky ALL OK、slash 45。**Colab 実機未検証（机上まで）＝要再デプロイ**。

- **[Unified Bridge / Krea2] カメラアングル/ポーズの機械注入 + img2img 構図制御（2026-08-18、「低アングル全身が効かない」根治）を巻き戻さない**: ユーザー報告「低アングルのフルポーズ指定なのに上からのアングル・前のめりばかり／以前より LLM の理解度が低い」。サブエージェント 5 系統で全数調査し、**主因はコード側**（LLM はアングルを prompt に書けていた＝スポイラーで確認済み）と確定。真実のソースは `_gen_unified_bridge.py` の `KREA2_ENGINE`（`_patch_camera_a1/a1_wire/a3/a6/phaseB.py` で適用）。**Colab/RunPod 実機未検証**（机上: 全 code cell compile・slash unified=45 不変・8 スイート PASS・**t_camera の G3 で 58 検体 byte 一致を機械保証**）。
  - **原因①（主犯）**: コードが常時 629 字（年齢アンカー64+顔句161＋末尾仕上げ句402）でユーザー本文を挟み、TE が qwen3vl（言語モデル）なので文全体が「顔のアップ写真の説明」として解決される。しかも `crisp focus on the face`×`full body` の物理矛盾で全身が捨てられる。system prompt 自身が「Krea2 は先頭ほど効く」と書くのに先頭を顔で埋めていた。
  - **A1 カメラ機械注入（None ゲート型）**: `_krea2_camera_spec(prompt, user_text, tuning)` が日本語/英語のアングル・フレーミングを検出（`_krea2_cam_height`/`_krea2_cam_framing`。英語はカメラ文脈必須の正規表現で `light from above`/`water from below`/`flushed face looking down at the viewer`〔被写体が見下ろす＝逆〕を誤爆しない・打ち消し「じゃなくて」先剥がし・低↔高競合は後勝ち）。定数 `_KREA2_CAM_{LOW,HIGH,FULL,CLOSE}_LEAD(2)`/`_FOCUS_SWAPS`/`_NEG_*`。**LLM に教える語（`shot from a low angle …`）とコード注入語（`photographed from below at floor level …`）は逐語重複ゼロ**＝将来マーカーに使える。配線 C1-C5（`generate_krea2_discord`）で `_cam['lead']` を**年齢アンカーより前**に前置（最終順 `[LoRA][カメラ][年齢][顔][本文]…[仕上げ]`）、`swap_focus`（全身 or 低アングル時）で `crisp focus on the face`→全身版に**置換**（削除でなく `.replace()`＝08-16 I-1 の「必ず残す」を破壊しない・no-op は fail-safe）、`neg` を検出方向に応じて追加（cfg=1.0 では inert・`/tune krea2_cfg 1.2` で live）。可視化 `_KREA2_LAST_CAMERA`（print＋結果 dict `camera`＋Discord `🎥 カメラ注入:`）。
  - **A2 解剖アンカー移植（速度ゼロコスト）**: Krea2 は解剖破綻の抑制機構を 1 つも持たない（`_ANATOMY_CLAUSE`・解剖 negative・手/足 Detailer が全て無い）と判明。`krea2_anatomy`（既定1）かつ**全身検出時だけ** `globals().get('_ANATOMY_CLAUSE')`＋手指句を末尾付近に付与（顔アップには足さない＝プロンプトを薄めない）。
  - **A3 LLM 側**: 要素3 を 23→約400字に格上げ／`【アングル・構図（毎件必ず prompt に書く・ユーザー明示は最優先）】` 節に義務条項＋6行訳語表＋混在禁止／【絶対維持】に「カメラアングル」明記＋訳語例／`prompt` param desc に構図・アングル復活（`< > & **` を入れない）／few-shot 2 例追加（低アングル全身＋俯瞰を prompt_pool 全件に写す＝08-16 に消えたデモの復活）／`_idol_inject` にアングル 1 行。
  - **A4 ポーズ偏り是正（削除ゼロ）**: 売れ筋ポーズ先頭の `四つん這い` を中盤へ＋「並び順は優先度ではない・前のめり系 2 連続禁止」注記／pov 定義を「見下ろす固定」から「体位に合わせて明示・既定で見下ろしに固定しない」へ／`_SCENE_POOL_SEED` に見上げ全身・床から等 8 件追加＋`_load_scene_pool` に **union マージ**（種の未収録分を既存プールへ追加＝ユーザー自作は消さない。`if not pool['scenes']:` だけだと既存チャンネルに届かない）。
  - **A5**: `_gen_kw_soft` にアングル語追加（`reasoning_effort='high'` 回復。実測 6 発話中 5 件が非該当で high が落ちていた＝「理解度低下」の実体。`_gen_kw_strong`〔forced tool_choice〕には載せない＝「勝手に生成」再発防止の非対称を維持）。
  - **A6 `/tune`**: `krea2_camera(0,1)`/`krea2_camera_strength(0.0,2.0)`/`krea2_camera_focus_swap(0,1)`/`krea2_anatomy(0,1)`/`krea2_ref_denoise(0.3,0.9)`。`_SAMPLING_PRESETS` の `prompt` の `krea2_variance_strength` 6.0→2.0、新 `angle` プリセット（cfg1.4/variance0/camera_strength2、label にコスト明記＝cfg>1 で uncond パスが走り step 約 2 倍）、`_SAMPLING_TUNE_KEYS` に `krea2_camera_strength` 登録（無いと `/sampling_reset` で消えず固着）。
  - **B img2img 構図制御（`ref_image_path` None ゲート型）**: `_build_krea2_wf(ref_image_path, ref_denoise=0.65)` が ref 有時だけ `LoadImage→ImageScale→VAEEncode(vae=['3',0])` を足し node10 の `latent_image` を `['4',0]→['img2img_enc',0]`・`denoise` を `1.0→ref_denoise` に張替え。**None なら現行と WF byte 一致**（2-pass〔30-33〕/FaceDetailer〔fd〕/Rebalance〔6〕/SeedVariance〔8〕には非接触＝直接検証済み）。`/pose` で貼った参照を `_krea2_resolve_ref_image(cid)` が `{COMFY_DIR}/input/krea2_ref_{cid}` へ copy2 して chat/`/krea2`/`/krea2_jp`/`/ref` の 4 経路に配線（Krea2 で死んでいた `/pose` を生かす。copy 失敗は graceful）。**cfg=1.0 で追従が弱い Krea2 で低アングル全身を決定論的に固定する唯一の確実な手**。
  - **守ること**: ①`_krea2_camera_spec` / `ref_image_path` の **None ゲートを外さない**（gate=false で WF byte 一致・t_camera G3 で機械保証。以前の「機械検証済み」はアドホックで再実行不能だったが、**このカメラ機能の byte 一致は t_camera で再実行可能な初のケース**）②**重複ガード/マーカーに LLM 推奨語を使わない**（`_KREA2_CAM_*` はコードしか書かない語＝マーカー流用可）③`_KREA2_CAM_FOCUS_SWAPS` は削除でなく置換（`_KREA2_IDOL_CLAUSE` の該当語が変わると G6 が FAIL する）④売れ筋ポーズ/`_SCENE_POOL_SEED` は削除せず追加/順序/注記で調整⑤`_gen_kw_soft` のアングル語を strong に昇格させない⑥img2img の latent 張替えは node10 の `latent_image` だけ（他ノード配線に触れない）。**やらないこと（今回スコープ外・将来オプション）**: 手/足 Detailer 移植（`hand_yolov8s.pt` は DL 済み・Z-Image に完動実装＝「出品用の勝負枚だけ品質優先」にするとき）／Krea2 ネイティブ ControlNet（thedeoxen pose 229MB + ostris ノード / Patil depth 862MB＝実在確認済みだが conditioning 置換の侵襲度大で img2img を優先）／`krea2_cfg` 既定を上げる（step 約 2 倍＋inert 前提 negative が live 化＋Turbo 蒸留の破綻）。
  - **プロ非検出 1 枚ゲート（静止画版・バッチ前に必ず）**: プロンプト層＝`/tune krea2_show_prompt 1` で光学語 in・艶語 not-in／画像層 9 項目＝毛穴/テカリ/白飛び/生え際/**手指（全身時は最重要）**/生活感/粒状感/本人性/背景のボケ・光の方向。**「出た」を証拠にしない**＝アングルを変えて出力が変わることまで同一 seed A/B で確認。効かないとき順＝`krea2_camera_strength 1→2`→`variance_strength 0`→`/pose`（img2img）→`krea2_cfg 1.2`→ckpt 比較。

- **[Unified Bridge / Krea2] Grok 変換忠実度＋全生成同一構図＋生成発火＋写真品質可視化＋system 整理（2026-08-19、修正0-5）を巻き戻さない**: ユーザー報告「生成キューが入らない／『生成するよ』で止まる／プロンプト変換の精度が落ちた／写真品質が効いてるか不明／全生成が以前貼った参照画像のポーズ・カメラアングル（四つん這い＋俯瞰）だけになる」。サブエージェント 6 本で実コードの gate まで調査。真実のソースは `_gen_unified_bridge.py` の KREA2_ENGINE（パッチ `_patch_krea2_fidelity.py`＝修正0/1/2/3、`_patch_krea2_tidy.py`＝修正5）。**Colab/RunPod 実機未検証**（机上: 再生成 9 cells・**9 スイート PASS**〔既存8＋新規 `_tests/t_fidelity.py`〕・`_check_risky_patterns.py` ALL OK・slash 45 不変・tools/Example byte 一致）。
  - **修正0＝Grok を忠実翻訳器にする（主軸）**: (A) おまかせ判定 `_omakase` を inject 組み立て前に hoist ＋ strict 版 `_omakase_pure`（`セット|種類|なんか` を除外＝「黒ワンピ5枚セット」を忠実側へ）。(B) **混入 inject を明示ターンで断つ**＝`_market_inject`（「売れ筋を最優先で衣装に反映」の誘導が最大混入源）／`_learn_inject`（`if _omakase_pure and _good_examples_krea2:` の2行ガード）／`_distill_inject`／`_visual_distill_inject` を **`_omakase_pure` のときだけ注入**（明示ターンは空）。`_ckpt_inject`/`_tune_inject`（捏造防止・中立）は常時。(C) **忠実ディレクティブ `_fidelity_inject` を system 最後尾**（`_idol_inject` の後・few-shot より後＝最強位置）に常時付加＝「明示指定は追加/置換/省略/多様化/売れ筋変換せず英語へ忠実翻訳・明示ターンは prompt_pool 多様化しない・few-shot の多様化例はおまかせ時だけ真似る」。(E) **年齢の忠実化**＝age anchor 前置を `if not re.search(r'\b(1[89]|[2-4]\d)[\s-]*(?:year|years|yo)\b', prompt, re.I):` でガード＝Grok が prompt に「30 years old」と書けば 21 で上書きしない（`krea2_age` 明示 tune は不変）。(F) reasoning_effort='high' を `_gen_strong or _force_gen_tool` 限定（旧: 広域 `_explicit_gen`＝おまかせ/カメラ/構図まで発火して数分遅延）。
  - **修正1＝参照画像は「生成1回で自動解除」（全生成同一構図の根治）**: `_recent_image_by_channel` にクリア手段が無く、一度貼った画像の `prompt_en` が `_img_desc_inj` として**テキストのみターンでも毎ターン**注入され「構図・ポーズ維持」を命令していた。`_chat_turn_krea2_locked` の hop ループ後、**`_gen_calls >= 1` のときだけ** `_ribc.pop(channel_id, None)`（`globals().get`+`isinstance` の防御形）＋`_img_desc_inj` 非空時のみ「🖼️ 参照画像を構図に反映（この生成で解除）」を送信。貼っただけ/生成しなかったターンでは残す。camera コード `_krea2_camera_spec`・`/pose` img2img は不変。
  - **修正2＝生成発火**: (R7) forced tool_choice `:3840` の `_force_gen_tool and _explicit_gen` → `_force_gen_tool`（bot が「生成するよ」とコミットした次 hop で強制が効く＝「返答はあるが生成されない」根治）。(R6・担当A の防御的追加) tools 掲載条件にも `_force_gen_tool` を追加（gating=True かつ bot コミット時に「tools 未掲載の generate_krea2 を強制」して 400 になる穴を塞ぐ・`_force_gen_tool` は hop ループ前に `= False` 初期化済＝ランタイム安全・現行 gating=False では no-op）。**`t_runpod_mode` の gating 真理値表 eval に `_force_gen_tool` を追加**（R6 で式に変数が増えたため。弱体化でなく「gating=True でも force なら掲載」を検証する行を追加して強化）。scene-pool async 修正の再デプロイと合わせて「heartbeat 切断」も解消。
  - **修正3＝写真品質の可視化**: `generate_krea2_discord` が `_KREA2_LAST_FINISH_STATUS`（idol/photoreal どちらの仕上げ句が乗ったか）を記録→結果 dict `finish_status`＋スポイラーに「✅ 写真品質: 仕上げ句 ON/OFF」1 行。**プロンプト内容・順序・マーカー・gloss sanitizer は不変（表示だけ追加）**。写真品質 clause 自体は既定 ON で元から効いていた（不可視だっただけ）。
  - **修正5＝system 整理整頓（意味保存・逐語カット&参照化のみ）**: (S-1) デッド定数 `_KREA2_YOUTH_ANCHOR`（参照0）・`_KREA2_IDOL_NEG_SWAP`（参照0）を削除（grep で参照0 再確認済）。(S-2＋0-D) 分断された 売れ筋衣装/ポーズ/構図の 3 ブロックを**逐語のまま**連続配置し【売れ筋ガイド（おまかせ・自律提案で使う。ユーザーが衣装を指定したら使わない）】に統一＋市場リサーチ行に「（おまかせ・自律提案時のみ）」付与。(S-4) カメラ訳語の二重を参照化。(S-6 一部)「時間かかるよ」二重を1本化。**カタログ語彙は1語も削らない**（`_CHAT_SYSTEM_KREA2` 17,039→16,987字＝控えめ）。
  - **★担当が誠実に見送った項目（嘘を織り交ぜない＝据え置きが正）**: **S-3（決定木一本化）は未実施**＝プランが「補強エコー」と見た箇所は実測すると scene_type ガード・既参照化済み・操作的ルール（「②は指定なし要素にのみ・衣装固定/背景ポーズだけ変化」）を含み**純粋な重複ではない**（参照化すると忠実性ルールが失われる）。**S-5（肌の事実集約）も未実施**＝既定 idol モードの `_KREA2_IDOL_CLAUSE` は `photorealistic`/`natural daylight` を**含まない**ため「system 側で自動付与」に集約すると既定モードで事実が不正確になる。目標 12-14k 字には未到達だが、意味を壊す/嘘を織り込むより据え置きを優先した。
  - **修正6＝質問・説明ターンで生成を発火させない（会話優先。2026-08-19、実機スクショで根治／`_patch_krea2_convo_intent.py`）**: 実機で「**生成する前に**なんで上からのアングルになるか**教えて**」（＝質問）に対しボットが質問を無視して 5 枚生成した＝「返事はするが話を聞いてない」の正体。真因＝`'生成'` が `_gen_kw_strong` にマッチして `_gen_strong→_force_gen_tool` で generate を強制（修正2 の forced tool_choice 強化はこれを悪化させる方向だった）。対策（`_chat_turn_krea2_locked`・`_gen_soft` 算出直後）: **`_convo_ask`（教えて/おしえて/なんで/何で/なぜ/どうして/どうやって/理由/説明/仕組み/どうなって/おかしくない/変じゃない/どう思う）** と **`_no_gen_now`（生成/作る/描く…前に・生成/作ら…しないで/ないで/せず/するな）** を検出→`_force_no_gen` なら `_gen_strong=False`/`_gen_soft=False`＋**native は `tool_choice='none'`（生成ツール禁止＝会話に答える）**＋`_bot_commit` を `and not _force_no_gen` で抑止（bot が本文で「生成する」と言っても再発火させない）＋`_ask_inject`（「このターンは質問・説明の要求＝生成せず日本語で答えよ」）を system 最後尾に付加（hermes/非 native もカバー）。**守ること**: 通常の生成指示（「黒ワンピで3枚」「おまかせで色々5枚」「低アングルの全身で作って」）を抑止しない高精度に保つ（`t_fidelity` (i) が実 regex を SRC から抽出して 8 ケースの真理値表を検証）。`_convo_ask` に生成指示語（作って/描いて等）を入れない・tool_choice の `'none' if _force_no_gen` 分岐を外さない。**Colab/RunPod 実機未検証（机上: 9 スイート PASS）＝要再デプロイ**。
  - **修正7＝高速モード `/tune krea2_fast 1`（per-image 短縮。2026-08-19／`_patch_krea2_fast_mode.py`）**: ユーザー要望「1 枚 1 枚の生成速度も上げたい」。Krea2 の per-image は 本サンプリング(12step)＋2-pass リファイン(+4step+1.5x upscale+VAE)＋FaceDetailer(顔再サンプリング) で構成。`_TUNE_RANGE` に `krea2_fast: (0,1)` 登録＋`_build_krea2_wf` 冒頭（`t = tuning or {}` 直後）で **`krea2_fast=1` なら `t` を shallow-copy して `krea2_2pass=0`／`krea2_face_detailer=0`／`krea2_steps=min(現在値,8)` に上書き**（全生成経路〔chat/`/generate`/`/free`/`/ref`〕に自動適用）。**既定 0＝従来挙動と完全一致**（2-pass ON・FaceDetailer ON・steps 12）。ユーザーが `krea2_steps` を 8 未満に明示済みならその低い値を維持（min）。速度と品質のトレードオフ＝品質を残したいなら個別 `/tune krea2_2pass 0` 等で調整。**守ること**: 既定 0 で WF が 1 バイトも変わらない後方互換を保つ（`t_fidelity` (j) が fast=0 不変・fast=1 で 3 キー切替・低 steps 維持を検証）。`cfg` を上げる高速化はしない（uncond パスが増えて逆に約2倍遅くなる）。SageAttention は A100 専用で Blackwell(G4) では効かない。**Colab/RunPod 実機未検証（机上: 9 スイート PASS）＝要再デプロイ**。

- **[Unified Bridge / Krea2] idol を既定 OFF 化＝「全生成が同じポーズ/アングルになる」の根本原因根治（2026-08-20／`_patch_krea2_idol_default_off.py`）を巻き戻さない**: ユーザー実機報告「M字開脚・下からのアングル・お尻強調と明示しても、**全生成が同じ『上からのアイドルグラビア構図』になり衣装だけ変わる**」。`/pose_clear`（img2img 解除）は無効＝参照画像は無関係。サブエージェント精査で**単一の根本原因を確定**＝**`krea2_idol`（アイドル作風・2026-08-13 追加・既定 ON）**。ON だと衣装・本文と無関係に**毎回同一の固定文**——先頭に `_KREA2_IDOL_FACE_CLAUSE`（161字・"large expressive eyes … youthful rounded face"）を前置＋末尾に `_KREA2_IDOL_CLAUSE`（402字・"idol gravure photobook … crisp focus on the face"）——が入り、**Krea2 は先頭が最も効く**ため「顔正面のグラビア構図」を毎回強制し、本文中盤のユーザーのポーズ/アングルを押し潰していた（本文前の機械テキスト計 225〜391字＝CLAUDE.md「~380字」裏取り済み）。**カメラ機械注入（08-18）は無罪＝むしろ正常**（user_text「下から」を `_krea2_cam_height` が `low` と正しく検出し低アングル lead を前置）。ポーズ（M字/お尻/I字）は機械検出が無く LLM 本文頼み。**対処＝ユーザー決定「idol だけ剥がす（安全）」**: `krea2_idol` を既定 ON で読む **3 箇所の default を 1→0**（`_idol_on`＝生成本体の顔句前置/仕上げ句選択ゲート／`_idol_inject` の system 注入ゲート／`krea2_show_prompt` 表示）。これで既定で顔句前置スキップ＋仕上げ句が `_KREA2_PHOTOREAL_CLAUSE` 経路＋idol 指示注入なし＝**ポーズ/アングルが素直に出る**。**守ること**: ①`_KREA2_IDOL_*` 定数・`krea2_idol` tune キー・camera（下から検出＝味方）・写真品質・FaceDetailer・顔 LoRA・年齢アンカーは**触らない**（idol=0 で自然に不活性・`/tune krea2_idol 1` で復帰可＝ただし構図固定も戻る既知トレードオフ）②即時確認は再デプロイ不要の **`/tune krea2_idol 0`**（本改修はそれを既定化するだけ）③`t_camera` の G3（camera no-op の byte 一致）は idol 既定変更で OLD(idol ON)≠NEW(idol OFF) になるため、**比較の `_one()` で `krea2_idol` を両者 1 に固定して camera だけを分離**（弱体化でなく変数分離・`t_fidelity` (k) が既定 0×3 件/定数温存/tune キー温存/camera 温存を検証）④ユーザーのプロンプトの「アイドル顔・童顔」は LLM が英語本文に書くので **idol OFF でも顔はアイドル寄りのまま・ポーズだけ自由**（両立）。**代替案として 07-07 版（Drive `1GLrb8ex…`・542KB・pre-idol）への完全ロールバックも実在したが、8月の全改修喪失＋Drive 保存先変更＋起動手当てのため不採用**。**Colab/RunPod 実機未検証（机上: 9 スイート PASS・slash 45）＝要再デプロイ**。→ **実機で「直った！」を確認済み（2026-08-20）**。

- **[Unified Bridge / Krea2] 「AIっぽい」の 2 原因（油テカ語のサニタイザー穴／仕上げ句の方向違い）を巻き戻さない（2026-09-06 実測）**: ユーザーが「添付画像くらいのフォトリアルにしたい」と**フラットな実写のオフィス写真**を提示。実機の生成と並べて同一 seed で A/B した結果、原因は 2 つだった。**① `oily highlights` がサニタイザーを素通りしていた**: LLM が `glistening skin with strong oily highlights` と書き、`glistening` は「濡れ」語として意図的に温存・`highlights` は `specular/rim/bokeh` を巻き添えにしないため肌名詞リストから外していた（08-17 F11）ので、**両方の隙間に落ちて丸ごと残っていた**＝プラスチック肌の主因。→ **`_KREA2_GLOSS_LIGHT_RE`** を新設し `oily|greasy|waxy|plastic` × `highlights|sheen|glow|shine|gleam` **だけ**除去する（`specular/rim/bokeh highlights` と、髪の色味を指しうる `glossy/shiny highlights` は対象外）。**② 仕上げ句が参照と逆方向**: 08-20 に入れた `shot on a fast prime lens` / `soft background bokeh` / `filmic tonality` は「プロが単焦点で撮った作品」＝高コントラスト・強いハイライト・背景が溶ける絵で、今回の参照（フラット光・低コントラスト・背景が残る・マット肌）と逆。→ **`_KREA2_PHOTOREAL_CLAUSE_FLAT`** と **`/tune krea2_photoreal_style`**（0=従来 / 1=フラット実写、**既定 0**）を追加。**守ること**: ①`_KREA2_GLOSS_LIGHT_RE` の対象を `glossy/shiny` に広げない（髪の highlights を壊す）②`specular/rim/bokeh highlights`・`wet skin`・`oiled body` の温存を崩さない③FLAT 句にも `true-to-life skin texture`（`_KREA2_PHOTOREAL_MARKERS`）を必ず入れる（無いと重複ガードで仕上げ句が黙って skip）④`krea2_photoreal_style` の既定を 1 にしない（他チャンネルの絵が一斉に変わる）⑥**「暗い」の主因は本文側の時間帯語**（実測: `at dusk` を `in bright afternoon daylight` に替えるだけで平均輝度 110.5→130.7・暗部率 21.2%→13.1%、参照は 120.5／15.4%）。**仕上げ句をいくら明るくしても前方の `at dusk` に勝てない**（Krea2 は前方優先）ので、システムプロンプトの**「明るさの既定＝昼の明るい光。`at dusk`/`at night`/`dim`/`dark`/`moody` はユーザーが指定したときだけ」**を外さない。光源語の置換（`natural side light`→順光）は単独ではほぼ無効（輝度 +2.8・暗部はむしろ増）、先頭への光の前置は効きすぎ（輝度 144.3＝白飛び）＝どちらも採らない。⑤システムプロンプトの**「濡れ肌の語は濡れる文脈があるときだけ書く」**を外さない（教室・オフィス等の乾いた場面に LLM が `glistening wet skin` を足すのが油テカの入口だった）。**checkpoint は RedMix のまま**＝A/B で turbo にすると肌はマットになるが**露出・脱衣が出なくなる**（09-04 の結論を再確認）。残る照りは RedMix 由来で、顔LoRA strength・2-pass・FaceDetailer はほぼ無関係だった。回帰テストは `_tests/t_silent.py` に 13 件追加。**実機の再生成での最終確認は未実施（bot 再起動が必要）**。
- **[Unified Bridge / Krea2] P1: 光学語を photoreal 句へ回収（idol OFF の副作用の埋め合わせ。2026-08-20／`_patch_krea2_optics.py`）を巻き戻さない**: ユーザー要望「参考画像（3072×4096 の実写グラビア＝強い逆光＋レンズフレア／濡れ肌に水滴／浅い被写界深度と玉ボケ／フィルム調の柔らかいハイライト）のクオリティにしたい」。サブエージェント 3 本（解像度/写実プロンプト/モデル資産）＋ Drive・PNG ヘッダ実測で調査。**判明した最大の問題＝idol 既定 OFF 化の副作用**: 光学語（`shot on a fast prime lens` / `shallow depth of field with soft background bokeh` / `natural vignette` / `filmic tonality with gently rolled-off highlights`）は **`_KREA2_IDOL_CLAUSE` にしか無く**、idol OFF で**丸ごと消えた**（2026-08-16 の「I-1 光学語追加」が実質ロールバック）。しかも既定で毎回入る `_KREA2_PHOTOREAL_CLAUSE` は **`amateur smartphone photo` / `candid everyday atmosphere`＝素人のスマホスナップ寄せ**で、参考画像（プロ撮影）と**正反対の指示**だった。**対処（P1 のみ・ユーザー決定）**: 光学語を **idol ではなく photoreal 句側**に持たせる＝素人スナップ語と方向を持たない `natural daylight` を外し、写実の核（`photorealistic`/`true-to-life skin texture`/`visible pores`/`slight sensor noise`/`realistic fabric texture`/`not illustration`/`not airbrushed`）は残し、光学語 4 種＋`crisp focus on the face` を追加（231→331字）。**副次効果＝`_KREA2_CAM_FOCUS_SWAPS` の swap 元 2 つが新句に実在するようになり、idol OFF でも全身/低アングル時の focus swap が復活**（それまで常時 no-op だった）。**実装中に検出して直した地雷**: `not studio-retouched` は gloss sanitizer のハイフン語バグ（既知 F6）で `not studio-` に壊れるため **`no studio retouching`** に置換（実 sanitizer に通して不変を機械検証）。**守ること**: ①**光学語は idol ではなく photoreal 句側に置く**（idol を既定 ON に戻さない＝ポーズ固定が再発する）②`_KREA2_PHOTOREAL_MARKERS`（`true-to-life skin texture`）が**新句に実在すること**を必ず検証（マーカーが新句に無いと重複ガードで仕上げ句が黙って skip される既知バグ）③新句に **sanitizer で壊れる語（ハイフン付き否定形）を入れない**（`t_fidelity` (l) が実 sanitizer に通して検証）④`_KREA2_IDOL_CLAUSE` を削らない（`/tune krea2_idol 1` で戻せる状態を維持）⑤**`krea2_fast` の既定 0 を変えない**（ユーザー決定＝量産優先のまま・画質が要る勝負枚だけ `/tune krea2_fast 0`）＝本改修はプロンプト文字列のみで **WF ノード構成不変＝速度は変わらない**。**今回スコープ外（P1 の実機効果を見てから判断）**: P2 few-shot の光を逆光へ（現状 10 例すべて平板光で `backlit`/`bokeh` が 1 件も無い）／P3 手指クローズを常時付与（現状は `_cam` 検出＝全身 or 低アングル時のみ・negative に手指語ゼロ）／P4 FaceDetailer の `guide_size:512`・`max_size:1024` を tune 可能に（**解像度を上げるほど顔 crop が縮小され顔が甘くなる逆転**がある）／P5 `RealisticSnapshotKrea2`(228MB・Drive 実在) を `_KREA2_QUALITY_LORAS` に登録。**実測メモ（Drive/PNG ヘッダ）**: 現状の最終出力は 1024×1536 → 2-pass 1.5x = **1536×2304（3.5MP）**、参考画像 3072×4096（12.6MP）＝3.5 倍差。8/19 16:39〜18:00 は 1536×2304・**220 秒/枚**、23:17 以降は 1024×1536・**35〜44 秒/枚**（`krea2_fast=1` が効いた状態）。画質を上げる `/tune` は `krea2_fast 0` →`krea2_pass2_denoise 0.3`+`krea2_pass2_steps 8`（**精細感の本丸**＝lanczos は補間のみでディテールを作らない）→`krea2_upscale 2.0`（→2048×3072）→`krea2_variance_strength 2`→`/lora add krea2/Krea2-realism-V1 0.6`。**Colab/RunPod 実機未検証（机上: 9 スイート PASS・slash 45・sanitizer 不変を実検証）＝要再デプロイ**。
- **[Unified Bridge / Krea2] `natural vignette` を既定 OFF 化（2026-08-31、「カメラ穴から覗いたような感じ」の根治）を巻き戻さない**: ユーザー報告「`/tune krea2_photoreal 1` を入れると四隅が落ちてカメラ穴から覗いたような絵になる」。原因＝2026-08-20 の P1 で `_KREA2_PHOTOREAL_CLAUSE` に足した光学語 4 種のうち **`natural vignette`**（`_KREA2_IDOL_CLAUSE` にも同語あり）。ユーザーが「このクオリティにしたい」と挙げた参考画像にも vignette 語は入っていたが、そちらは**低アングル+全身のカメラ注入で focus 句が `shallow depth of field with soft background bokeh` → `moderate depth of field that keeps her entire body sharp` に swap されていた**ため四隅落ちが目立たなかった（PNG 埋め込み WF で実測）。現在は Pod モードでカメラ注入 OFF＝浅い被写界深度がそのまま残り、vignette と重なってトンネル感が強く出る。**対処**: `_finish_clause` を選んだ直後に `krea2_vignette`（`_TUNE_RANGE (0,1)`・既定 **0**）が 0 なら `, natural vignette` だけを `.replace()` で除去。**質感語（`visible pores`/`slight sensor noise`/`shot on a fast prime lens`/`filmic tonality`/`not airbrushed`/`no studio retouching`）は 1 語も触らない**（AI っぽさ対策の本体）。`/tune krea2_vignette 1` で従来どおりに戻せる。**守ること**: ①除去は `, natural vignette` の 1 語のみ（句ごと差し替えない＝`_KREA2_PHOTOREAL_MARKERS` の `true-to-life skin texture` が消えると重複ガードで仕上げ句が黙って skip される既知バグを踏む）②`_KREA2_IDOL_CLAUSE` 側にも同じ除去が効く（idol ON でも同症状のため）③byte 一致テスト 3 本（`t_camera` G3 / `t_act_camera` G1 / `t_pod_mode` R）は比較時に `krea2_vignette: 1` を固定して**変数分離**する（2026-08-20 の `krea2_idol` と同手法＝弱体化ではない）。**検証**: 17 スイート PASS・`_check_risky_patterns.py` ALL OK・`C:/synbai/bridge_body.py` 配置済み。**実機未検証（画で確認するのは bot 再起動後）**。
  - **守ること**: ①混入 inject の gate は `_omakase_pure`（strict）で・`_scene_inject` の元 `_omakase` は不変。②`_fidelity_inject` は **few-shot の後（最後尾）** に置く（前方だと few-shot #4/#9 と market に薄まる）。③年齢 anchor skip は「prompt に明示年齢があるとき」だけ・無指定で 21 を外さない。④`_ribc.pop` は生成したターンのみ（`_gen_calls>=1`）。⑤camera・`/pose` img2img・`_krea2_strip_gloss` を変えない。⑥reasoning を `_gen_soft` に戻さない・forced の `and _explicit_gen` を復活させない。⑦写真品質は表示だけ・clause/順序/マーカーを触らない。⑧**S-1〜S-6 は逐語カット&参照化のみ＝規則を削除/緩和/言い換え/要約しない**。⑨**grok は tool XML ヘッダ（`_KREA2_TOOL_XML` の `Example (` より前）を受け取らない**（`_KREA2_FEWSHOT` は `Example (` 以降のみ抽出）＝body 側の「返事必須・1ターン1生成・A/B/C 禁止」は grok の唯一の情報源＝削らない。⑩`<tools>…</tools>` スキーマ・`Example (` 書式・adult 許可文言・futanari/scene_type ガード・決定木の完全宣言（`:2807-2811`）を byte/意味で保持。⑪`t_fidelity` の (a)混入gate/(c)fidelity最後尾/(d)年齢skip/(e)キーフレーズ全残存/(f)tools・Example byte一致/(g)fewshot非空/(h)デッド0 を回帰ゲートに使う。

- **[保守点検 2026-09-06] Discord bridge 全体点検で入れた 9 点を巻き戻さない**: ユーザー「生成キューが入らないなど不具合が続いてるからこの際ディスコード全体の保守点検をして」。3 方向（生成経路のゲート全数 / system と履歴の実測 / 実運用ログ）を並列調査し、**点検中に進行中の障害も捕捉**した。テストは **17 → 19 スイート**（新規 `t_budget` / `t_genpath`）。
  - **★停止ジョブ（今回の主症状の片割れ・実機で捕捉）**: ComfyUI が 4 step 中 2 step で **90 分完全停止**（GPU 1% / 32W）、`running=1 pending=1` で後続が全部その後ろに詰まっていた。**ユーザーから見える症状は「キューが入らない」と同じ**。watchdog は**プロセス死と HTTP 無応答しか見ていない**ので沈黙（ComfyUI は HTTP に応答し続ける）。履歴上も `got prompt` 7,798 に対し `Prompt executed` 7,790＝**8 件が未完了**。→ `_comfy_watchdog` に **停止検知**（`/queue` の running が同一 prompt_id のまま `stuck_secs=600` 進まない → `/interrupt` → 効かなければもう 600 秒で再起動）。**`/interrupt` は 200 を返してもハングしたワーカーには効かない**（実機確認）ので再起動段を外さない。閾値 600 秒は**1 枚の実測 p99 31 秒の 19 倍**（`t_local` D8-D13 が守る）。真実のソースは **base `synbai_discord_bridge.ipynb` cell3**。
  - **★診断ログが壊れていた（測る前に測定器を直す）**: `_chat_stats` が**チャンネル共用の単一グローバル**で、3 チャンネルが並行すると互いに上書きし **37 ターンが「中身の無いログ」**になっていた（今日だけで 10 件）。このため「生成が入らなかった 18.4%」という数字自体が信用できない。→ **`_chat_stats_by_ch`（チャンネル別）**に変更＋書き出しは `pop`。あわせて **`queued` を 0 で明示**（キー無しで推定しない）、**生成失敗を `gen_fail`/`gen_err`、中断を `abort` で chat.log に記録**（従来は Discord にしか出ず、全履歴で `err` 0 件・traceback 0 件＝**失敗の実数が測定不能**だった）。単一グローバルに戻さない（`t_local` D1-D7）。
  - **★「おまかせ」系が機械的に何もしていなかった（キューが入らないの本命）**: `_gen_kw_soft`（おまかせ/いろいろ/見せて/ちょうだい/お願い/アングル/構図/全身…）で `_gen_soft` を立てているのに、**`_gen_retry` に入っておらず nudge が飛ばない**。`ENABLE_TOOL_GATING=False` なので tools 掲載も無関係、`KREA2_POD_PROMPT=True` なので reasoning_effort も無関係＝**完全な死に変数**だった。コメント（`:8290`「soft＝tools 掲載 + hop0 で 1 回 nudge のみ」）と実装が食い違い、**z_image 側（`:5479`）には入っている**片側の回帰。実測でも **hops≥3 は 7/7 で生成ゼロ**、一方 **`forced` は失敗率と無相関**（6.1% vs 6.9%）＝効くのは強制ではなく nudge。→ `_gen_retry = ((_gen_strong or _gen_edit) and _hop < 2) or ((_bot_commit or _gen_soft or _gen_long) and _hop == 0)`。**`_force_gen_tool` には soft/long を入れない**（「生成に到達しない」は直すが「勝手に生成する」は増やさない非対称。`t_gate` R1-R9 が真理値表で守る）。
  - **★system 予算テスト `_tests/t_budget.py`（再発防止の本体）**: 実測 system **34,019 字**（静的 29,074 ＋ 実行時 inject）＋ツール定義 9,411 字。17 スイート全部に**長さを見るアサーションが 1 件も無く**、`max_turns` に言及するテストも 0 件だった（30→6→4 のどの変更も無検証）。バックアップから再構成した履歴が「**system が先に育ち、壊れてから履歴を削る**」順序を裏づけた。→ 静的合計に上限（`_BUDGET=29,500`）を置き、**`max_turns` と対で検査**する。**赤くなったら黙って上限を上げず、system を削るか、履歴を下げて実機で確かめてから表を更新する**。1,000 字足すと実際に赤くなることを確認済み。定数の取り出しは**他の定数を連結して組む書き方でも 0 字と誤測しない**よう名前空間を作って評価する（誤測すると予算テストが無意味になる）。
  - **★生成経路の動的テスト `_tests/t_genpath.py`**: `chat_turn_krea2` / generate ディスパッチ / `_submit_workflow_krea2` を**実行しているテストは 1 本も無かった**。`t_honesty` と同じ「ブロックを切り出してスタブで exec」方式で、スロット会計（消費・返却・`_fatal_abort` では返さない）・連続失敗の中断・一過性エラーの別勘定・解像度ガード・2 件目 skip の通知を検証（G1-G13）。**元は `for _ci, _call in …` の中なので `continue` を含む＝ダミーループで包む**、`_gen_calls` と `_scene_pick_pending` は**読んでから代入するので `global` 宣言が要る**。
  - **起動時セルフチェック**: `system 字数 + few-shot / 履歴上限 / 注入ファイルの欠損 / VRAM` を 1 画面に。加えて**既定と違うチューニングを毎回列挙**する。実測で `krea2_photoreal` が既定 1 に対し **suzuki・masa で 0** のまま数日気づかれず「肌が蝋・背景が平板」の原因になっていた（9/4 に同一 seed で差を実測済みだったのに直っていなかった）→ 3ch とも 1 に是正。`krea2_distilled_knowledge.json` と `visual_distilled_knowledge.json` は**実機に存在せず該当 inject は常に空**（欠損が見えるようになった）。
  - **session_state の構造修復**: `tool_call_id` が `krea2_{ch}_{hop}_{ci}` で、**1 hop 1 call のターンは全部 `_0_0`** になり履歴内で重複していた → **time 由来の連番**を足して一意化。保存時に**末尾の未応答 `tool_calls` を落とす**（実機 masa で発生。次ターンにそのまま送られる）。
  - **偽の警告を止めた**: 起動ごとに出ていた `⚠️ LoRA 不在` 3 件は**全て Z-Image 用**（yahuoku2/3 の顔 LoRA と Node46）。Z-Image は 2026-08-27 に廃止済みで Krea2 の生成に影響しないため、⚠️ 3 本 → 情報行 1 本に。**本物の警告を埋もれさせない**のが目的。`.crdownload` 残骸も削除。
  - **`t_local_h3` を 4 日ぶりに緑に**: `_gen_local_h3.py` の `LORA_COMMANDS = '''` の**開き 6 行が 09-02 の機械復元で失われ**、以降の三重引用符のパリティが反転して全体が SyntaxError → `run_all` が 4 日間赤＝新しい失敗が埋もれていた。09-01 の正常な生成物から逐語復元。**ただし generator を実行すると別のアンカー不一致（`cell4/_h3_default_loras stack`）で止まる**＝H3 の `local_h3/` は再生成できないままで、これは未解決（今回は構文修復に留めた）。
  - **H3 の ComfyUI が VRAM を占有していた（数字を訂正）**: 9/1 21:02 起動のまま 5 日間アイドルで常駐。停止で **7,815 → 1,859 MiB**＝**実占有は約 5.8GB**（点検途中に「11.7GB」と報告したのは 2 つの `/system_stats` の差から出した推定で**誤り**。実測は停止前後の差）。bot は動いておらず（`C:/synbai_h3/secrets.env` の `DISCORD_BOT_TOKEN` が空）、キューも空だったので停止に失うものは無い。**ComfyUI 本体は健全**（7,790 枚を中央値 19.62 秒・OOM 0・例外 0・watchdog 発火 0）＝遅延の原因は ComfyUI ではない。
  - **やらなかったこと（意図的）**: `ENABLE_TOOL_GATING` / `ENABLE_RUNAWAY_GUARD` は False のまま（08-17 に意図的に切ったもの。🛑 中断分岐は到達不能なデッドコードだが今回は触らない）／`pending_images` 1,626 件の滞留は別作業／`max_turns` はこれ以上下げない。

- **モザイク機能の撤去記録（2026-07-07）— ノートにモザイク機能を復活させない**: base `synbai_discord_bridge.ipynb` と unified `synbai_discord_bridge_unified.ipynb` から**モザイク機能を完全撤去**した（両ノートで `mosaic`/`モザイク` の grep = 0。パッチ `_patch_remove_mosaic.py` + setup 側 `_patch_remove_yolo_nsfw_setup.py`）。撤去内容: `MOSAIC_CONFIG` dict / 外部モザイクワーカー（`mosaic_worker.py`）/ 検出モデル自動学習（`mosaic_train.py`）/ SAM2・GrabCut マスク / 露出ゲート・口ガード・training_pool / `_mosaic_and_approve`・`_build_mosaic_image`・`_bulk_mosaic`・`test_mosaic`・`InspectButton`（🔍検査ボタン）/ スラッシュ 6 個（`/bulk_mosaic` `/mosaic_tune` `/mosaic_tune_show` `/mosaic_tune_reset` `/mosaic_test` `/mosaic_train_cmd`）/ `synbai_comfyui_setup.ipynb` cell3 の `Pussy.pt`/`Penis.pt` DL ブロック。**守るべきこと**: ①**モザイク機能をノートに復活させない**（出品用のわいせつ部位モザイク＝刑法175条は出品前に外部ツールで手動処理する。必要になったら独立した外部ツールとして設計する）②`MOSAIC_CONFIG` から `PIPELINE_CONFIG` に移したキーのうち **`approved_subdir` / `selection_status_ttl_hours` を削らない**（`rejected_subdir` / `qa_concurrency` は 2026-07-21 の自動検品撤去でさらに削除済み。現在 `PIPELINE_CONFIG` はこの 2 キー） ③`_bulk_save` の**戻り値契約 `{ok_count, fail_count, saved_by_variant, errors, album}` を崩さない**（unified の KREA2_ENGINE が依存）④cell4 の**生成用局部 Detailer（Pass 3 股間 Detailer / 男性器 Detailer nodes 82/84/85、`bbox/Pussy.pt`・`bbox/Penis.pt` 参照）はモザイクではない**（画像品質用・`os.path.exists` ゲート + person-seg フォールバックで graceful degrade）＝巻き添え削除しない。cell2 の ultralytics pip / `models/ultralytics` copytree も FaceDetailer・この Detailer が使うので残す。**Colab 実機未検証**（撤去は机上のみ）。
- **`COMFYUI_COMMIT` を確認なしに master / HEAD に戻さない**: `comfy_aimdo` バグ再発の可能性。
- **`yahuoku2.json` を Drive に直置きする運用に戻さない**: セル4 の `YAHUOKU2_WORKFLOW` 埋め込みが正。外部ファイル参照に戻すと Drive にアップロード忘れ・古いバージョン参照のリスクが復活する。更新時は必ずノートに再埋め込みする。
- **`DRIVE_KIND` / `SHARED_DRIVE_NAME` / `PROJECT_DIR` を setup と usage の片方だけ書き換えない**: 両ノートのセル1 は常に同じ値にする。不一致になると setup と usage が別 Drive/フォルダを参照し、ComfyUI が見つからないエラーになる。
- **ComfyUI フォルダ内のファイルを Python から書き換える**: カスタムノードや ComfyUI 本体のコードは Manager 経由で管理する。ノートブックからパッチを当てる処理は入れない。
- **API キー・認証トークンをノートブックにハードコード**: Civitai / HuggingFace のトークンが必要になったら Colab Secrets (`google.colab.userdata`) 経由で読む。
- **無断で `google.colab.output.serve_kernel_port_as_iframe` 以外のトンネル方式を追加しない**: ユーザーは iframe 方式を希望している。Cloudflare Tunnel / ngrok を足すなら明示的な指示があったときのみ。
- **不適切コンテンツ生成向けのデフォルトワークフロー・LoRA・wildcards をコミットしない**: このノートブックは商用ポスター・一般ビジュアル生成用途。
- **ComfyUI-Manager UI の「pip install -U --pre comfyui-manager と `--enable-manager` で再起動」誘導メッセージに従わない**: commit `873de5f` では pip 方式の Manager は動作しない。問題のあるノードは `custom_nodes/{name}` を削除して setup.ipynb セル2 を再実行する。
- **`YAHUOKU2_WORKFLOW` / `YAHUOKU3_WORKFLOW` 埋め込みに正規表現置換を使わない**: `re.sub(r"YAHUOKU2_WORKFLOW\s*=\s*'[^']*'", ...)` はアポストロフィで部分マッチになりセルが壊れる。必ずアンカーベース置換（上記「埋め込みの正しい方法」参照）を使う。
- **`yahuoku3.json` を Drive に直置きする運用にしない**: セル4 の `YAHUOKU3_WORKFLOW` 埋め込みが正。更新は `_gen_yahuoku3.py` を編集・実行して `synbai_comfyui_setup.ipynb` ごと Drive に再アップロードする。
- **yahuoku3 の SaveImage prefix `ヤフオク3/image` を変えない**: `ヤフオク2/image` と同じにすると出力が混在し後から区別不能になる。
- **yahuoku3 の PREFIX 先頭の `jp_idol_kira,` を勝手に削除しない**: ユーザーの独自顔 LoRA のトリガーワード（2026-05-19 追加）。`_gen_yahuoku3.py` の PREFIX を編集する際も必ず残すこと。別の顔 LoRA に切り替える場合のみ先頭トークンを差し替えて `_gen_yahuoku3.py` を再実行する。yahuoku2 には入れない（独立した顔を使う場合は yahuoku2 側も個別に対応する）。
- **yahuoku3 の Node 100（ポーズ側）を yahuoku2 と独立して編集しない**: yahuoku3 は yahuoku2 をコピーして Node 42 のみ差し替えた設計。Node 100 を変えたい場合は yahuoku2 を先に更新してから `_gen_yahuoku3.py` で再生成する（Node 100 を yahuoku3 だけ変えると二本のワークフロー間でポーズが乖離して混乱する）。
- **yahuoku2 の PREFIX (Qwen3 指示) を Node 100 (pose+camera) にも書かない**: PREFIX は Node 42 (costume+bg) の wildcard_text 先頭のみ。yahuoku3 も同様。二重化するとプロンプトが重複し画質が劣化する。逆に SUFFIX は Node 100 の wildcard_text 末尾のみに置く（全シチュ共通の体テカリ表現は SUFFIX に書かれているが、Discord Bridge runtime に `_strip_skin_tokens()` で剥がされる。UI 経由は従来通り SUFFIX が適用される）。
- **yahuoku2 の Pose 3 をさっぱりした表現に戻さない**: 「お尻つかみ」ポーズ（Pose 3）は肉感強化版（`Both of her hands reach back to firmly grip and squeeze the soft plump flesh...fingers sinking deep...bulge and deform visibly`）で固定。`gently spread` の表現に戻すと意図したムチッと感が失われる（2026-05-06 強化）。
- **yahuoku2 の Text Concatenate (Node 101) の delimiter を改変しない**: delimiter は `" "` (半角スペース1文字)。これを変えると costume+bg の末尾ピリオドと pose の先頭が直結・あるいは余分な句読点が混入する。
- **[Video Studio] `synbai_comfyui.ipynb` と `synbai_video_studio.ipynb` の ComfyUI ディレクトリを共有しない**: video_studio は `/content/synbai_video_studio/ComfyUI` に独立 clone する。`/content/ComfyUI` (Z-Image Turbo 用) と同じディレクトリを使うと commit の不整合でカスタムノードが壊れる。
- **[Video Studio] `WanFirstLastFrameToVideo` を Kijai ラッパーノードと混同しない**: FLF で使用するのは ComfyUI 本体 `comfy_extras/nodes_wan.py` に含まれる native ノード。Kijai の `ComfyUI-WanVideoWrapper` には同名の別ノード (`WanVideoImageToVideoEncode` + 独自引数) があるが、現在は使用しない。
- **[Video Studio] チェーン生成のセグメント動画を途中で削除しない**: `generate_chained_video()` は最後のフレームを抽出して次入力に使用する。中間ファイルが消えると連結が再開不能になる。
- **[Video Studio] Drive モデルキャッシュを symlink で繋がない**: `shutil.copy2` で `/content/` にコピーすること。symlink 経由で Drive FUSE を通した読み込みは推論速度が 3〜5 倍低下する（Z-Image Turbo ノートと同様の理由）。
- **[Video Studio] `COMFYUI_COMMIT = "873de5f"` を video_studio に使わない**: `873de5f` は 2025 年 11 月末時点の commit で、Wan 2.2 の native ノード（`WanImageToVideo`、`WanFirstLastFrameToVideo`）が追加される前のバージョン。video_studio はより新しい commit が必要（実機テストで確認・固定する）。
- **[Video Studio] cloudflared / `*.trycloudflare.com` に戻さない**: 2026.5 時点で Cloudflare が anonymous trycloudflare アクセスを全バージョン（`2024.12.2` 含む）でブラウザ 403 ブロック（実機検証済み）。Video Studio は localhost.run (SSH ベース) に統一済み。代替が必要な場合は ngrok (authtoken 必須) か Cloudflare named tunnel (アカウント必須) を検討すること。
- **[Z-Image] cloudflared を `releases/latest` に戻さない**: Z-Image ノートはまだ `2024.12.2` 固定で運用中。`releases/latest` に戻すと 2026.3.0+ が入り即 403。Video Studio と同じ 403 問題が出たら localhost.run 方式へ移行する。
- **[Video Studio] UI アクセスを `serve_kernel_port_as_iframe` / `proxyPort` に変更しない**: iframe は描画されず、`*.prod.colab.dev` は 403 のため動作不能（2026-05-04 確認）。cloudflared が動作している限り変更不要。
- **[Video Studio] bundle 名を `comfyui_bundle.tar.zst` と同名にしない**: Video Studio の bundle ファイル名は `video_studio_bundle.tar.zst`。Z-Image Turbo の `comfyui_bundle.tar.zst` と Drive ルートも別（`synbai/video_studio/` vs `SYNBAI_ComfyUI/`）。同名にすると Z-Image usage ノートが Video Studio の bundle を展開してクラッシュする。
- **[Video Studio] setup ノートと usage ノートの cell1 を片方だけ書き換えない**: `DRIVE_KIND` / `PROJECT_DIR` / `COMFYUI_COMMIT` / `MODELS` / `CUSTOM_NODES` は両方のセル1 を必ず同じ値にする。不一致になると bundle が見つからない・モデルパスがズレるエラーになる。
- **[Video Studio] `tar -C` のディレクトリ整合を崩さない**: setup cell4 は `-C /content/synbai_video_studio ComfyUI`（`ComfyUI` を bundle ルートにする）、usage cell2 は `-C /content/synbai_video_studio/`（展開先を指定）。どちらかを変えると展開後のパスが `/content/synbai_video_studio/ComfyUI/` からズレて全パスが壊れる。
- **[Video Studio] setup でモデルを `ComfyUI/models/` にコピーして bundle に含めない**: setup cell3 は `MODELS_CACHE` までで停止する設計。`ComfyUI/models/` にコピーすると bundle が 30GB 超になり Drive 転送・展開が実用不可になる。モデルコピーは usage cell2 のみで行う。
- **[Video Studio] cell3 の起動コマンドに `--dont-print-server` を戻さない**: `Starting server` ログが消え silent crash の判別が困難になる（2026-05-06 削除済み）。`--use-pytorch-cross-attention` も同様に不要（HEAD 0.20.1 でデフォルト pytorch、不明 arg でクラッシュのリスクがあるため削除済み）。
- **[Video Studio] cell3 の起動コマンドから `--enable-cors-header "*"` を外さない**: ComfyUI 0.20.1 以降、リモートドメイン（`*.lhr.life`）からのアクセスが CORS でブロックされ 403 になる。このオプションがない場合 URL は取得できるがブラウザでは開けない。
- **[Video Studio] サンプラーの `scheduler` を `"unipc"` に戻さない（2026-07-02 修正、`_patch_video_scheduler.py`）**: `unipc`（正しくは `uni_pc`）は **sampler の名前であって scheduler ではない**。ComfyUI の有効な scheduler は `simple`/`normal`/`karras`/... で、scheduler スロットに `unipc` を入れると `/prompt` が実行時エラーになる（hybrid/hakase で 2026-06-09 に根治済みの既知の地雷。Video Studio ペアには未適用だったため修正）。対象は `synbai_video_workflow_a14b.json`(2) / `_5b.json`(1) / `_flf.json`(2) の UI JSON と、`synbai_video_studio.ipynb` cell3 の `WF_A14B`/`WF_5B`/`WF_FLF`・`synbai_discord_bridge_video.ipynb` cell3 の WF dict（各 5 箇所）。全て `"scheduler": "simple"` に矯正済み。`sampler_name` は全て `"euler"` で正しいので触らない。
- **[HiDream] `comfy_subdir` を `clip` にしない**: 全 4 text encoder は `text_encoders` 必須。`clip` にすると `QuadrupleCLIPLoader` がモデルを見つけられない。
- **[HiDream] `COMFYUI_COMMIT` を Z-Image の `873de5f` にしない**: `873de5f` は HiDream native ノード（`QuadrupleCLIPLoader`、`ModelSamplingSD3` の shift 対応等）が追加される前のコミット。HiDream は必ず `HEAD` または `9ad792f` 以降を使用する。
- **[HiDream] `EmptySD3LatentImage` を `EmptyLatentImage` に置換しない**: HiDream は SD3 アーキテクチャのため `EmptySD3LatentImage` が必須。通常の `EmptyLatentImage` では生成が失敗する。
- **[HiDream] sampler を `lcm` 以外にしない**: Dev バリアントの 28 step は `lcm` 前提でトレーニングされている。他の sampler では品質が大幅に低下する。
- **[HiDream] bundle 名を他ノートと同名にしない**: HiDream の bundle は `hidream_bundle.tar.zst`。`comfyui_bundle.tar.zst`（Z-Image）や `video_studio_bundle.tar.zst`（Video Studio）と同名にすると互いの bundle を誤って展開する。
- **[HiDream] usage ノートと setup ノートの cell1 を片方だけ書き換えない**: `DRIVE_KIND` / `PROJECT_DIR` / `COMFYUI_COMMIT` / `MODELS` / `CUSTOM_NODES` は両セル1 を必ず同じ値にする。
- **[HiDream] `_build_lora_workflow()` を静的スロット方式（`strength=0.0` の空スロット）に戻さない**: ComfyUI は `strength=0.0` であってもファイルの存在を確認しエラーを返す。使用枚数分だけノードを動的生成する現在の設計を維持すること。
- **[HiDream] LoRA ファイル名にアポストロフィを含めない**: `_copy_user_loras()` でスキップされ USER_LORAS に登録されない。`generate_image_with_lora()` で `FileNotFoundError` になる。
- **[HiDream] usage cell2 を実行せず cell4 だけ再実行しない**: LoRA を後から追加した場合は必ず cell2 を再実行して `USER_LORAS` を更新すること。cell3/4 冒頭のガード (`if 'USER_LORAS' not in globals(): USER_LORAS = []`) は空リストにフォールバックするだけで新しい LoRA は反映されない。
- **[HiDream] セル4 の `comfy_proc.wait()` ブロックを削除してセル4 を即完了させない**: 即完了させると Colab が idle 判定して切断する（2026-05-14 実証）。`comfy_proc.wait()` → `KeyboardInterrupt` の設計を維持すること。セル3（ヘルパー定義）とセル4（ComfyUI 起動）の順序も変えないこと。セル4 を先に実行するとヘルパー関数が未定義になる。
- **[HiDream] `_run_tunnel` の URL regex に `*.lhr.life` 以外のパターンを追加しない**: localhost.run の welcome バナーには `https://admin.localhost.run/`、`https://x.com/localhost_run`、`https://localhost.run/about/hiring/` 等の ComfyUI と無関係な URL が含まれており、`*.localhost.run` を許可すると `admin.localhost.run` を誤マッチし、greedy フォールバック（`https://...{8,}`）を足すと `x.com/localhost_run` を誤マッチする（2026-05-13 両方実証済み）。localhost.run free/anonymous の tunnel URL は構造上必ず `*.lhr.life` であり、単独パターンで十分かつ唯一安全。Video Studio cell3 と同じ `_URL_RE = re.compile(r'https://[a-z0-9-]+\\.lhr\\.life')` 実装を維持すること。
- **[HiDream] HiDream の ComfyUI を Video Studio や Z-Image の ComfyUI ディレクトリと共有しない**: HiDream は `/content/synbai_hidream/ComfyUI` に独立 clone する。
- **[HiDream] プロンプトに Z-Image 系の指示応答プレフィックス（`You are an assistant... <Prompt Start>`）を付けない**: HiDream の Llama-3.1 8B **Instruct** encoder は内部で指示理解を行うため、外部プレフィックスは二重指示になり追従が劣化する。HiDream は自然な文章プロンプトをそのまま投入する（CLAUDE.md HiDream Studio セクション「プロンプトは自然言語推奨」参照）。
- **[HiDream] `synbai_hidream_*.json` の KSampler `widgets_values` から `"randomize"` を削除しない**: 削除すると widget が 1 つずつシフトし `cfg='lcm'` / `sampler_name='normal'` / `scheduler=1` のエラーが UI 経由で再発する（2026-05-13 実証）。`control_after_generate` widget を含めるかは ComfyUI のバージョンで異なるが、HiDream の `COMFYUI_COMMIT="HEAD"` 想定では必ず含める。
- **[Discord Bridge] `_lora_overrides_by_channel` / `_chat_history_by_channel` を単一グローバル dict に戻さない**: 複数チャンネルで LoRA 設定と会話文脈が混線する。チャンネル別 dict + `_get_lora_overrides(channel_id)` / `_get_history(channel_id)` ヘルパー経由の設計を維持すること。
- **[Discord Bridge] 複数チャンネル運用は同一 `DISCORD_GUILD_ID` 内を前提とする**: 複数サーバー対応が必要な場合は `DISCORD_GUILD_IDS` のセット化が別途必要（現状未対応）。
- **[Discord Bridge] `_ui_to_api()` 汎用変換で yahuoku WF を生成しない**: KSampler の `control_after_generate` 等の hidden widget を `inputs` 配列に含めない ComfyUI の仕様上、自動変換は破綻する。`_make_yahuoku_wf()` の手書き API dict + wildcard_text の runtime 読み込み方式を維持すること。
- **[Discord Bridge] `PROJECT_DIR` を Z-Image Turbo と異なる値にしない（デフォルト構成）**: `SYNBAI_ComfyUI` を共有することで `comfyui_bundle.tar.zst` とモデルを再利用できる。完全分離したい場合のみ別名にする（その場合 setup ノートの再実行が必要になる）。
- **[Discord Bridge 会話モード] `on_message` の 4 ガード（bot 自身・チャンネル ID・`/` 始まり・空文字）を外さない**: 外すとエコー暴走・他チャンネル誤起動・スラッシュコマンド二重実行・空文字 Claude 課金が発生する。
- **[Discord Bridge 会話モード] `_SafeTyping`（typing インジケータ失敗の無視）を `async with message.channel.typing():` 直呼びに戻さない（2026-07-17、`_patch_safe_typing.py`）**: Discord 障害（API Errors incident 2026-07-16〜）で POST /typing だけが Cloudflare HTML 付き 500 を返し、on_message の typing コンテキストが毎回 HTTPException で落ちて**チャット全体が「❌ 会話エラー: 500 Internal Server Error (error code: 0): \<html\>...」になる**事象が実機発生（エラー通知の channel.send は毎回届く＝messages エンドポイントは正常、という非対称が診断の決め手）。`_SafeTyping` は typing の開始失敗を print 警告のみで無視して chat_turn を続行する（成功時は従来どおりインジケータ表示＝挙動不変）。真実のソースは base cell7 → `_gen_unified_bridge.py` 再生成で unified へ伝播（generator の routing アンカー `await chat_turn(_text, ...)` は不変なので repl_once と非干渉）。エラー形式 `{status} {reason} (error code: {code}): {text}` は discord.py `HTTPException`＝Discord API 側の問題（LLM の openai SDK は `Error code: 500 - {...}` 形式で判別可能）。
- **[Discord Bridge 会話モード] NL 会話エンジンのツールに `claude_generate_yahuoku_scenes` / `claude_generate_items` を含めない**: 例示ベースの自動生成は前回ユーザー判断で除外決定済み。チャット経由でも復活させない。
- **[Discord Bridge 会話モード] `_CHAT_SYSTEM` から「ポーズの新規提案禁止」「既存プール中身を参照しない」「ユーザー明示外の語を add 系に流さない」を外さない**: 外すと explicit 拒否問題の再発と Grok によるプール暴走改変が起きる。**肌質感・髪型・髪色は 2026-05-24 に解禁済み** — costume_pool 内での記述を禁止しない（`_CHAT_SYSTEM` の【肌・髪の自由度】節を参照）。
- **[Discord Bridge 会話モード] `_prune_history()` のガード（孤立 tool_result 削除）を外さない**: 孤立した tool_result が履歴先頭に残ると Anthropic API が 400 を返す。
- **[Discord Bridge 会話モード] agentic loop の上限 5 周を解除しない**: 暴走時の Claude 課金とユーザー待ち時間を抑える。5 周で打ち切って警告する設計。
- **[Discord Bridge 会話モード] `chat_turn` の `_gen_calls_this_turn` / `tool_choice='none'` 切替を削除しない**: 1 ターン 1 生成のための物理ガード。プロンプト追従だけに任せると agentic loop が暴走する（2026-05-25 実証）。
- **[Discord Bridge 会話モード] `_execute_tool` の count 上限 5 を解除しない**: Grok が count=20 等の大量生成を渡すと内部ループで 1 ターン 20 枚生成する暴走経路（2026-05-25 実証）。物理ガードとして必須。
- **[Discord Bridge 会話モード] `chat_turn` の並列 `tool_calls` 内 2 回目以降の `generate_yahuoku` スキップガードを外さない**: Grok-4 が 1 message 内で `generate_yahuoku` を並列 tool_calls として複数返した場合、`_gen_calls_this_turn` の事後インクリメントだけでは止められない（2026-05-25 追加）。
- **[Discord Bridge 会話モード] `_CHAT_SYSTEM` から「count は 1〜5 の範囲で渡す」「並列 tool_calls 禁止」の節を削除しない**: 物理ガードに加えてプロンプト側でも明示することで Grok の暴走頻度を下げる。物理ガード単独では「ガードに弾かれた → 再投入」のループが理論上残る（2026-05-25 追加）。
- **[Discord Bridge 会話モード] `_CHAT_SYSTEM` 冒頭の【1 ターン 1 生成の鉄則】節を削除しない**: 削除すると Grok が「次提案」を text ではなく次ツール呼びにすり替えて連投する（2026-05-25 実証）。
- **[Discord Bridge 会話モード] `_CHAT_SYSTEM` から「3 案を順番に generate_yahuoku で連投」「差分指示は即実行（連続）」の旧表現に戻さない**: 連投許可の温床。複数案は必ずテキスト提案 → ユーザー次発話のサイクルで行う。
- **[Discord Bridge 会話モード] チャット経由の refine は `grok_refine_*` を使う。`chat_turn` / `_execute_tool` から `claude_refine_*` を呼び戻さない。スラッシュコマンドからの refine は Claude のまま温存（`/yahuoku2 prompt:` 等の動作を変えないため）**
- **[Discord Bridge 会話モード] `_chat_history` の OpenAI 形式（`assistant.tool_calls` / `role:'tool'` / `tool_call_id` ペア）を崩さない。Anthropic 形式の content block 配列に戻すと `chat.completions.create` が 400 を返す**
- **[Discord Bridge 会話モード] `_prune_history` の「`tool_calls` 付き assistant 削除時に対応する `role:'tool'` を連続削除」ガードと「末尾の先頭孤立 tool 一掃ループ」の両方を外さない。前者はループ内の孤立 tool 除去、後者はループ後に先頭が `role:'tool'` になる edge case への対処。どちらが欠けても xAI API が 400 を返す（2026-05-24 後者を追加）**
- **[Discord Bridge 会話モード] `_chat_history` の Drive 永続化はセッション状態永続化（`_patch_session_persist.py`）で実装済み**: `_save_session_state_sync` が `session_state.json` に 10 秒デバウンスで自動保存し、`_load_session_state` が起動時にバリデーション付きで復元する。手動で別ファイルに書き出す仕組みを追加しない。
- **[Discord Bridge 会話モード] 既定エンジン（`_DEFAULT_LLM_KEY`）を検閲が強いモデル（GPT-4 / Claude 等）に変えない**: Hermes 4 は steerable 設計で `_CHAT_SYSTEM` の explicit 許可文言が確実に効く。OpenAI / Anthropic 系モデルを既定にすると costume_pool / pose_pool 生成で refusal が多発する。**Grok 4 は 2026-06-08 にユーザー要望で `/model grok`（xAI 直 `api.x.ai`、`XAI_API_KEY`）として明示オプションに復活**。**base 標準 bridge（`synbai_discord_bridge.ipynb`）の既定は hermes のまま**（過去に Grok の refusal が散発したため。ただし GPT/Claude 系を既定にするのは禁止という趣旨）。**統合 Bridge（`synbai_discord_bridge_unified.ipynb`）は 2026-06-30 ユーザー要望で既定 grok**（`_gen_unified_bridge.py` が c5 の `_DEFAULT_LLM_KEY = 'hermes'`→`'grok'` を repl_once。`XAI_API_KEY` 未設定なら `_resolve_llm` が hermes に graceful fallback するので安全）。`_LLM_REGISTRY` / `_resolve_llm` / `_model_key_by_channel` の構造を単一 `_LLM_MODEL` 固定に戻さない。**hermes(openrouter) には `tools=` を絶対に渡さない（hermes-4-405b は `tools` 非対応で 404。XML `<tool_call>` を維持）。grok(xai) は 2026-07-01 からネイティブ function-calling（xai は tools 対応）を使う**（Z-Image=`tools=_NL_TOOLS` / Krea2=`tools=_NL_TOOLS_KREA2` + `tool_choice='auto'` → `message.tool_calls` を直接 parse）。これは「Grok が XML `<tool_call>` を出さず preamble だけ返して**キューが入らない**」問題の根治。**判定は必ず `_resolve_llm` の grok→hermes graceful fallback 後の実 key（base `_model_key=='grok'` / Krea2 `_k_k2=='grok'`）で行う**（fallback で hermes に落ちたのに tools を渡すと 404 になる）。native 時は tools XML を system に前置しない（Z=`_to_hermes_messages(..., include_tools_xml=not _native_fc)` / Krea2=`_full_system` に `_KREA2_TOOL_XML` を付けない）。parse は既存 dispatch と同じ要素形状（Z=`{id,name,arguments_str}` / Krea2=`{name,arguments}`）に正規化して吸収し、**native 時 `tool_calls` が空なら XML parse にフォールバック**（Grok が稀に XML を出す場合の安全網）。`_NL_TOOLS_KREA2` は `_krea2_build_openai_tools()` が `_KREA2_TOOL_XML` を正規表現でパースして OpenAI tools 形式に自動変換（手書きせず XML と自動同期、11 ツール）。`_resolve_llm` の grok→hermes graceful fallback（`XAI_API_KEY` 未設定時）を外さない。
- **[Discord Bridge 会話モード] 生成ターン信頼性改修（2026-07-02）を巻き戻さない**: ①generate 系ツール（`generate_yahuoku`/`generate_krea2`）の **validation 失敗・実行エラーで生成スロット（`_gen_calls*`）を消費させない**・validation エラーは必ず `channel.send` で表示する（無言 return に戻すと「生成しますと言って何も出ない」が再発） ②`_strip_thinking`（両エンジン）の**完結 `<tool_call>` ブロック救出を外さない**（外すと truncation 時に tool_call ごと消えて空応答） ③生成意図リトライを単層キーワード判定に戻さない — **強（user_text 明示語+数量 regex、`_hop<2`、native は forced tool_choice）/ 弱（user_text カジュアル依頼語、`_hop==0` 1回のみ）/ bot コミットメント（visible_text 明示宣言 regex のみ、`_hop==0` 限定）の 3 層**を維持。bot visible_text の汎用語マッチ復活は 07-01 誤爆の再発、user_text 単層 8 語への縮小は「おまかせで10個」取りこぼしの再発 ④**native FC（grok）の履歴は `_to_native_messages`/`_to_native_messages_krea2`（ペア整合サニタイザ + create 失敗時のフラット化 1 回フォールバック `_native_retry_done`）で渡す** — XML フラット化（`_to_hermes_messages*`）は hermes 専用に戻った。native 側をフラット化に戻すと Grok が XML 模倣を学習して tool_call を出さなくなる悪循環が再発。サニタイザ（未応答 tool_call を `(結果なし)` で閉じる/孤立 tool drop）とフォールバックを外すと xAI 400 リスク ⑤`_force_gen_tool` の forced `tool_choice` は native 分岐（`if _native_fc*`）内のみ — hermes に tools/tool_choice を渡さない ⑥session_state の `engine_by_channel` save/load と `cmd_engine` の `_mark_session_dirty()` を外さない（外すと再起動で /engine 選択が無言リセット） ⑦履歴 trim のペア安全化（先頭孤立 tool 除去、Krea2 は `_k2_pairsafe_trim`）と `_safe_int` 引数変換を外さない。
- **[Unified Bridge] 連載（キャラIP）モードは 2026-07-14 に撤去済み。再追加しない**: `CHARACTER_PROFILES` / `/chara` / `/vol` / `_chara_inject`（プロフィール注入）/ 連載 Vol 体裁 / 出品タイトルフォルダ / これらの session 永続化（`character_by_channel`/`series_vol_by_channel`）を全て削除（真実のソース `_gen_unified_bridge.py`。ノート再生成の compile/json.load 検証・`@tree.command` 計 40 を確認済み）。選択保存（`/bulk_save`・スワイプ合格）は `approved/{date}/{variant}/` の日付フォルダに固定（unified の `c1` で `ENABLE_AUTO_TITLE=False` に上書き）。**守るべきこと**: ①連載モードを再追加しない ②きら本人の顔 LoRA `kira-krea2-face.safetensors`（`LORA_TRIGGERS['kira-krea2-face.safetensors']='kira_krea2,'`）と z_image の `jp_idol_kira` は**残す**＝きら生成は `/lora` 手動選択で継続（連載モード削除≠きら生成不可）③session 永続化の repl_once アンカーは撤去時に `series_vol_by_channel` → `engine_by_channel` へ張り替え済み＝`/lora`・Krea2 checkpoint の永続化を壊さない（生成 ipynb に `unified_lora_by_channel`/`krea2_checkpoint_by_channel` の save/load が残存することを確認）④`_bulk_save` の戻り値契約 `{ok_count, fail_count, saved_by_variant, errors, album}` は維持（`album` は常に None、表示側は `if result.get('album'):` ガードで `📦 出品タイトル` 行が出ないだけ）⑤`_scene_char_key` は常に `'default'` を返す（シチュ・ストックは全チャンネル共有）⑥few-shot 内の「きら」フレーバー語は汎用被写体（彼女/同棲彼女）へ置換済み。Colab/RunPod 実機未検証。
- **[Unified Bridge] 統合 Bridge の既定エンジンは Krea2 + Grok（2026-06-30 ユーザー要望、コマンド切替を不要に）**: `_gen_unified_bridge.py` の `_DEFAULT_ENGINE = 'krea2'`（generator 直書き、line 100 付近）+ c5 repl で `_DEFAULT_LLM_KEY = 'grok'`。チャンネルに明示オーバーライド（`/engine`・`/model` で設定し session 永続化されたもの）が無ければこの既定が効く。`/engine z_image`・`/model hermes` でいつでも切替可。`_DEFAULT_ENGINE` を z_image に戻さない（ユーザーが毎回 `/engine krea2` する手間を無くすための既定）。XAI 無し環境では会話は hermes に自動 fallback（生成エンジンは krea2 のまま）。
- **[Discord Bridge 会話モード] `_llm_client()` の `base_url` を `https://openrouter.ai/api/v1` 以外に勝手に変えない**: Nous 直 API (`api.nousresearch.com`) や Together AI 等へ切替時はモデル ID 体系が異なる（例: Together は `meta-llama/Meta-Llama-3.1-405B` 形式）。変更時はモデル ID と headers も同時に更新すること。
- **[Discord Bridge 会話モード] `_strip_thinking()` を外さない / 外して生ストリームを Discord に送らない**: Hermes 4 の hybrid reasoning が `<think>...</think>` ブロックを出力した場合、Discord に思考ログが 1900 文字送信されてノイズになる。履歴保存も `_strip_thinking` 後のテキストを使うことで context 節約。
- **[Discord Bridge] cell-5 ヘッダから `import random` を削除しない**: `generate_yahuoku` 内で `random.choice` / `random.randint` を 7 箇所使用しているため必須。削除すると即 `NameError: name 'random' is not defined` でツール実行が完全失敗する（2026-05-28 実証）。
- **[Discord Bridge] cell-5 ヘッダから `import copy` を削除しない**: `_submit_workflow` 内で `copy.deepcopy(wf_api)` を使用。削除すると即 NameError で seed/wildcard override 全失敗 → ComfyUI が WF テンプレ既定値で同一画像を量産する事象に直結（2026-05-28 実証、Drive に「同じ変な画像 4 枚」発生）。
- **[Discord Bridge] cell-5 ヘッダから `import time` / `import requests` / `import traceback` を削除しない**: `_submit_workflow` / `_wait_for_completion_images` / `_get_queue_count` の HTTP I/O とポーリングに使用。Colab/Jupyter の `__main__` 名前空間共有で間接的に届くこともあるが、明示 import が信頼できる唯一の方法（2026-05-28 根治）。
- **[Discord Bridge] `OPENROUTER_API_KEY` のクレジット残高を 0 のまま運用しない**: OpenRouter は前払いクレジット制。0 残高で API が即 402 を返す。最低 $10 以上のクレジットを事前入金して運用すること。
- **[Discord Bridge] `_llm_client()` の `HTTP-Referer` / `X-Title` ヘッダを削除しない**: OpenRouter の app identification 用。削除しても動くが free-tier rate limit の影響を受けやすくなる可能性がある。
- **[Discord Bridge 会話モード] `chat_turn` の `max_tokens=8192` を引き下げない**: Hermes 4 は `<think>` + `<tool_call>` + pool 複数件で長文化しやすく、2048 では truncation で閉じタグ欠落が頻発（2026-05-28 実証）。8192 で truncation はほぼ消える。
- **[Discord Bridge 会話モード] `chat_turn` の `temperature=0.7` を 1.0 に戻さない**: Hermes 4 instruct は 0.7 でも品質維持し、`<tool_call>` XML 形式の崩れ頻度が顕著に低下（2026-05-28 設計）。
- **[Discord Bridge 会話モード] `_TOOL_CALL_OPEN_RE`（閉じタグ無しフォールバック）を削除しない**: max_tokens=8192 でも長文 pool 複数件で truncation 発生時のラストリゾート。これがないと bot が無反応 silent fail に陥る（2026-05-28 設計）。
- **[Discord Bridge 会話モード] `_parse_hermes_tool_calls` の戻り値を `(calls, errors)` 2 値タプルから単一 list に戻さない**: JSON パース失敗を握り潰すと Discord に何のフィードバックも出ず「bot が動いてない」体感を生む（2026-05-28 設計）。
- **[Discord Bridge 会話モード] `_to_hermes_messages` の `</tool_response>` エスケープを外さない**: tool 結果に `</tool_response>` 文字列を含むテキストが来ると XML がリークしモデルが混乱（2026-05-28 設計）。
- **[Discord Bridge 会話モード] `chat_turn` の「空応答握り潰し対処」分岐を削除しない**: `visible_text` 空 + `parsed_calls` 空 + `parse_errors` 空の三重ゼロケースで黙って return すると bot が無反応に見える（2026-05-28 設計）。
- **[Discord Bridge 会話モード] `_build_hermes_tools_xml` の few-shot 例を削除しない**: Hermes は instruct だが `<tool_call>` 出力の安定性に明示例が貢献する（2026-05-28 設計）。
- **[Discord Bridge 会話モード] `_strip_thinking` の閉じタグ欠落フォールバック（`<think>.*$` 行）を削除しない**: max_tokens 到達で `<think>` が閉じない場合に本文が think 残骸として Discord にリークする（2026-05-28 設計）。
- **[Discord Bridge 会話モード] `_llm_client_instance` キャッシュを毎呼び出し new instance 方式に戻さない**: agentic loop 5 hop × 複数チャンネル並行運用で性能影響あり（2026-05-28 設計）。
- **[Discord Bridge 会話モード] `chat_turn` に `tools=_NL_TOOLS, tool_choice=_tool_choice` パラメータを足さない**: OpenRouter の Hermes 4 405B を配信する Nebius プロバイダは `supported_parameters` に `tools` / `tool_choice` を含まない（2026-05-28 API 検証）。XML `<tool_call>` 形式が構造的に唯一の選択肢。
- **[Discord Bridge 会話モード] `_CHAT_SYSTEM` のコンテンツポリシー節（【コンテンツポリシー（必読）】）を削除しない**: 運用者は成人・プライベート Discord 前提の explicit 許可文言。削除すると Grok が costume_pool / pose_pool 生成で refusal する問題が再発する（2026-05-23 追加）。
- **[Discord Bridge 会話モード] `_CHAT_SYSTEM` の【会話モード（即実行 + 楽しい相棒）】節を旧モード A/B/C 設計（特に C の「3 案 A/B/C 提示してユーザーに選ばせる」）に戻さない**: ユーザーが Grok 時代のテンポを希望し提案ステップ撤廃を明示指示（2026-05-27）。楽しいトーン + 自然な次提案 1〜2 件はむしろ歓迎するが、選択肢列挙形式 A)/B)/C) は禁止。
- **[Discord Bridge 会話モード] `_NL_TOOLS[0].generate_yahuoku.description` 末尾の「即このツールを呼ぶ（A/B/C で選ばせず自分で仮決定）」指示を「テキストで返し次発話を待つ」に戻さない**: Grok 時代の即実行テンポを維持するため。
- **[Discord Bridge 会話モード] `_build_hermes_tools_xml` ヘッダから "you MUST immediately reply with a <tool_call>" および "do NOT present a list of A/B/C proposals" 命令文を削除しない**: 削除するとヘッダが控えめになり Hermes が提案テキストを優先して画像を出さなくなる。
- **[Discord Bridge 会話モード] 結果メッセージで A) ... / B) ... / C) ... 形式の選択肢列挙を使わない**: 1 行カジュアルな一言 + 1〜2 件の自然な提案文（選択肢列挙ではない一言）だけ。
- **[Discord Bridge] `/yahuoku2` `/yahuoku3` の prompt 引数で日本語のまま wildcard_text に投入しない**: 必ず `claude_refine_yahuoku_scene()` で英文化してから Node 42 に投入する。Claude API が失敗した場合はコマンドをエラー終了させ、生成は実行しない（Qwen3 エンコーダで日本語をそのまま処理すると品質が大幅劣化する）。
- **[Discord Bridge] Grok が生成する `costume_pool` / `pose_pool` の各要素に `{` `}` `|` `"` を含めない**: dynamic prompts 構文を壊しランタイムエラーや意図しないシーン展開を招く。`_sanitize_pool_item()` がサニタイズするが、入力段でも避けること。
- **[Discord Bridge] `_extract_prefix()` の `{` 検出失敗時は黙ってフォールバックしない**: yahuoku2/3.json の Node 42 が破損している兆候なので必ず RuntimeError で停止すること。
- **[Discord Bridge] `_make_yahuoku_wf()` の Text Concatenate node に `clean_whitespace` を入れる**: WAS Node Suite v2.x 以降で `clean_whitespace` が必須入力になった（旧バージョンで保存した yahuoku2/3.json の `widgets_values` には含まれていない）。cell4 の `'101'` ノードには `'clean_whitespace': 'true'` を明示的に追加すること。ない場合 `/prompt` が 400 `Required input is missing: clean_whitespace` を返す（2026-05-20 実機検証）。
- **[Discord Bridge] PREFIX / SUFFIX / トリガーワードを Grok 出力に重複させない**: `costume_pool` の各要素に「Japanese woman」「DISUKE」「jp_idol_kira」等を書かない。PREFIX/SUFFIX は `_make_yahuoku_wf()` が自動付与するため重複すると画質が劣化する。なお `oily sheen` 等の肌テカリ表現は Bridge runtime に SUFFIX から剥がされているため costume_pool への記述は重複しない（解禁済み）。また `anus visible` / `puckered anus` / `anal exposure` / `spread cheeks` 等の肛門系解剖学的詳細は SUFFIX 非カバーのため pose_pool への記述 OK（2026-05-24 解禁）。SUFFIX 既存の `breasts exposed` / `vulva visible` のみ重複禁止。
- **[Discord Bridge] `_TRIGGERS[variant]` から Node 46 LoRA トリガーワード `zitpussy,` / `anus,` を削除しない**: Node 46 (`spread legs v1-1.safetensors` = ZIT Asian spread_pussy v2) のトリガーワードとして 2026-05-24 に追加。削除すると LoRA の効きが弱くなる。Node 46 を別の LoRA に差し替える場合は `_TRIGGERS` のトリガーワードも同期して変更すること。
- **[Discord Bridge] `_strip_skin_tokens()` のターゲット文字列を勝手に減らさない**: `pale fair skin, ` / `, and smooth uncensored skin` / `natural skin texture, ` / oily sheen 文全体（`Her bare skin glistens...body.`）が除去対象。`yahuoku2.json` / `yahuoku3.json` の PREFIX/SUFFIX からこれらのトークンを除去する場合は `_strip_skin_tokens()` 側も同期して削減すること（多重剥がしは害なしだが意図が混乱する）。逆に PREFIX/SUFFIX に新たな肌固定トークンを追加した場合は `_strip_skin_tokens()` への追記も必要。
- **[Discord Bridge] `_make_yahuoku_wf` の生成方式は「1 枚 1 抽選・単一文字列渡し」**：`generate_yahuoku` 側で `random.choice` 済みの単一文字列を受け取り WF を組み立てる（`{A|B|C}` ガチャ構文は撤廃済み。CLAUDE.md 旧記述に混在していたが実コードは 2026-05-27 以前から単一文字列方式）。Node 42/100 の `ImpactWildcardProcessor` には `mode='populate'` で単一文字列を投入し、中括弧ガチャは行わない。
- **[Discord Bridge] yahuoku2.json / yahuoku3.json の wildcard_text 中身を直接書き戻さない**: 事前プールは撤廃済み。プール内容は毎回チャット経由で Grok が生成する。JSON を手で編集してワイルドカード内容を復活させても `_extract_prefix()` / `_extract_suffix()` が PREFIX/SUFFIX のみを読むため無視されるが、フォーマットを壊して起動失敗する可能性がある。
- **[Discord Bridge] `_execute_tool` / `cmd_cancel` 内の `requests.post` を素のまま呼ばない**: async コンテキストで同期 HTTP 呼び出しをするとイベントループをブロックし discord.py のハートビートが詰まる。必ず `await asyncio.to_thread(requests.post, ...)` 経由にする（cell-5 は `_asyncio.to_thread`、cell-7 は `asyncio.to_thread`）。
- **[Discord Bridge] `on_message` の bot 判定を `message.author == bot.user` に戻さない**: 自分自身しか弾けず、別 bot / webhook が `chat_turn` を無限起動する。`if message.author.bot: return` を維持する（2026-05-24 修正）。
- **[Discord Bridge] `_extra_scenes` / `discord_extra_scenes.json` 関連コードを復活させない**: pool 拡張概念は撤廃済み。`_load_extra_scenes()` / `_save_extra_scenes()` / `add_yahuoku_scenes()` / `add_pool_items()` 等のシンボルはすべて削除済み。再追加する場合は pool-less 設計との整合性を慎重に検討すること。
- **[Discord Bridge] `MODEL_SUBDIRS` に `'ultralytics'` を flat に追加するだけで修正しない**: `MODEL_SUBDIRS` ループは `os.listdir(drive_sub)` で 1 段だけ走査するため、`ultralytics/bbox/face_yolov8m.pt` の 2 階層構造を扱えない。`ultralytics` 専用の再帰コピーブロック（`shutil.copytree`）を維持すること。
- **[Discord Bridge] Vision の拒否検出（2026-08-17 Phase 4・`_patch_vision_refusal.py`・D1/D3/D4）を外さない**: 「空かどうかだけ」で成否を判定していたため、モデルが**内容として断ってきた場合**に拒否文が下流へ流れていた。**D1** `analyze_image_for_prompt` は `not _result.get('prompt_en')` しか見ておらず、`{"prompt_en": "I cannot describe this image"}` のような **JSON 形式の拒否**では Grok にフォールバックせず、拒否文が「構図分析結果」として会話 LLM に注入され「prompt_en を土台にそのまま使え」と指示されていた。**D3** `analyze_reference_image` は JSON 抽出も Grok も駄目なとき `return {'costume': raw[:300], ...}` ＝**Claude の生テキスト（＝拒否文）をそのまま生成プロンプトにしていた**。**D4** `/ref` は costume が非空かだけを見るため**「✅ 分析完了」と表示して拒否文で生成**していた（最悪の経路）。修正: **`_REFUSAL_MARKERS`（英日 25 語）+ `_is_refusal_text()` + `_analysis_is_usable()`** を新設（cell5・`_analyze_image_via_grok` の直前）。判定は**先頭 200 字だけ**を見る（長い正常な分析文に markers が偶然含まれる誤判定を避ける）。`analyze_image_for_prompt` は `_analysis_is_usable` でフォールバックし、**Claude/Grok 両方が使えなければ空 dict を返す**（拒否文を返すと下流でプロンプトに混入する）。`analyze_reference_image` は JSON 内の拒否・Grok 結果の拒否も検査し、**拒否なら空 dict**（拒否でなく単に JSON でなかった場合のみ生テキストを costume に使う）。`/ref` は `_is_refusal_text(costume)` も見て ❌ を出す。**守ること**: ①空判定だけに戻さない（`if not _result or not _result.get('prompt_en')` は禁止）②拒否文を costume/prompt_en として下流に渡さない③判定は先頭 200 字（全文にすると explicit な正常分析文を誤って拒否扱いする）④MiniMax H3 で同型（拒否文が英訳結果として採用され台詞化）を経験済み＝**このバグクラスは繰り返している**ので新しく LLM 応答を扱うときは必ず内容ベースの拒否検出を付ける。**検証**: 単体テスト **28/28 PASS**（拒否 8 例・explicit を含む正常分析 3 例を誤判定しない・usable 5 例・配線 12 点）。**Colab 実機未検証**。
- **[Unified Bridge] 会話制御レイヤーは `ENABLE_TOOL_GATING` / `ENABLE_RUNAWAY_GUARD` で切れる（2026-08-17 Part B・既定 False＝初期 Colab/RunPod 時代の挙動）**: ユーザー要望「RunPod の時の問題ない時のノートに戻して」への対応。**08-15 スナップショット（`_bak_remote/`）の丸ごと配送はしない**（`diffusion_models`/`text_encoders` を **dir 丸ごと symlink** にする Fix C 状態＝900 秒タイムアウト事故の側に戻るため。実測で確認済み）。代わりに base cell1 のフラグ 2 つで**原因だけを無効化**する。`ENABLE_TOOL_GATING=False`＝非明示メッセージでも `generate` をツール一覧に載せる（「おまかせで」「見せて」で生成に到達しない事故の解消）。`ENABLE_RUNAWAY_GUARD=False`＝`_dup_loop`/`_flood`/`_nongen_hops` の**ターン中断をやめ警告のみ**（設定を繰り返すと画像が 1 枚も出ない事故の解消。参照は 4 箇所＝Krea2 dup/flood・Krea2 nongen・z_image dup/flood・z_image nongen、いずれも `globals().get('ENABLE_RUNAWAY_GUARD', True)` 経由で base standalone でも壊れない）。**`True` に戻せば従来動作**（cell1 の編集のみ・再配送不要）。**切っても残る安全網（一緒に外さない）**: 1 応答 4 件上限＋generate 優先残置／1 ターン 1 生成の per-call skip／**hop 上限 5（＝1 ターン最大 20 呼び出しで必ず終わる）**／`/stop`／生成バッチの `_fail_streak`・`_transient_streak` 中断／ComfyUI watchdog。**なぜ切れるか**: 元の暴走の根本原因は「`set_tuning` が戻り値を捨てて成功と嘘を返していたこと」で Phase 2 で塞いだ（無効キーは ❌ を返すので LLM が別名でリトライしない）。**併せて `.gguf` を Colab のコピー候補から除外（Part B-3）**: 両 WF のローダーは `UNETLoader` 固定で `UnetLoaderGGUF` はコード全体に 0 件・`ComfyUI-GGUF` は setup の `CUSTOM_NODES`（14 リポジトリ）に無い＝**読めない**のに `_BIG_EXTS` に含まれており **15GiB の予約枠を無駄に消費**していた（`selforaKrea2Realistic_v10Q4KM.gguf` 6.72GB×2 アカウント）。**検証**: `_tests/t_runpod_mode.py` **31/31 PASS**（フラグ既定値・gating 条件の真理値表を実評価・OFF 分岐 4 箇所・ON 側 elif の残存・`.gguf` 除外・安全網 8 項目）＋ 7 スイート全 PASS ＋ `_check_risky_patterns.py` ALL OK。**Colab 実機未検証**。
- **[運用] モデル棚卸しの実施結果と rclone の必須フラグ（2026-08-17 実施）**: 上記の「確定した無駄」を**ユーザー承認のうえ削除**（すべて Drive のゴミ箱・30 日復元可）。**回収 52.8GB** — daisuke diffusion_models 119.5→100.5GB／suzuki diffusion_models 142.3→123.3GB／suzuki text_encoders 27.2→**12.4GB**。削除したのは `*.safetensors.crdownload` ×2・`selforaKrea2Realistic_v10Q4KM.gguf` ×2（daisuke フォルダ内の 1 本は owner が rayout）・HiDream 用 TE 4 本（llama/t5xxl/clip_g/clip_l）。**残した必須 TE を実測で確認**: 両アカウントとも `qwen3vl_4b_fp8_scaled`（Krea2）と `qwen_3_4b`（Z-Image）の 2 本のみ。Z-Image 系 checkpoint と Krea2 の重複は運用判断のため**この時は触っていない**（後にユーザーが自身で整理）。**手段の使い分け（重要）**: claude.ai の **Drive MCP は synbai311 アカウントに紐づく**ため、**owner が rayout のファイルは MCP では削除できない**（`The caller does not have permission`）。ローカル PC の `rclone`（`C:/Users/user/AppData/Roaming/rclone/rclone.conf`）に **`gdrive` = rayout / `gdrive311` = synbai311** の 2 remote があり、`rclone deletefile <remote>:<path> --drive-skip-shortcuts --drive-use-trash=true` で所有者側の権限で削除できる（rclone の Drive backend は既定でゴミ箱行き）。**★rayout のルートにも `synbai` が 2 つある（実フォルダ＋ショートカット）**＝synbai311 側で 08-15 に根治した重複名問題の**鏡像がそのまま残っている**。実測で `rclone` は **`--drive-skip-shortcuts` 無しだとショートカット側（synbai311 のツリー）を返した**（rayout の実ツリーは 13 件、ショートカット経由は 10 件）。**守ること**: ①**手作業で rclone を使うときは必ず `--drive-skip-shortcuts` を付ける**（付け忘れると「rayout を見ているつもりで synbai311 を操作する」＝過去の生成漏洩と同型の事故）②`deletefile`（単一ファイル）を使い `delete`（ディレクトリ配下一括）を使わない ③削除前に `lsl --drive-skip-shortcuts` で対象と**残すファイル**を目視する（今回は `qwen3vl_4b_fp8_scaled`/`qwen_3_4b` を残すことを事前確認した）④rayout ルートの重複 `synbai` は未リネーム＝**次に触るときの既知の罠**。
- **[Unified Bridge] Colab の 900 秒タイムアウトの根本原因は「モデル総量」（2026-08-17 Drive 実測）**: Colab で「1 枚も生成できない」事故の連鎖は、**モデルが 330.3GB まで膨れて Colab のローカルディスクに入らなくなったこと**が起点だった（初期 Colab は「Z-Image Turbo の全ファイルで約 20GB」＝CLAUDE.md の初期記述どおり全部ローカルに入っていた）。実測: daisuke `マイドライブ/synbai/unified_bridge/ComfyUI/models/` **137.9GB**（diffusion_models 119.5）／suzuki `(rayout)/…` **192.4GB**（diffusion_models 142.3・text_encoders 27.2）。**daisuke 側の全 title は suzuki 側にも同名同サイズで存在＝丸ごと二重保有**（ただし md5 は API から取れないので内容同一の証明ではない）。→ 入らない → **Fix C（dir 丸ごと symlink・08-14）** → symlink 経由の推論が Drive FUSE で 15 分 → **900 秒タイムアウト（08-16 実機）** → **Part 1（優先コピー）→ Part H（入るだけコピー）** と回避策が積み上がった。**確定した無駄**: `.gguf` 6.72GB×2（読めない・上記 Part B-3）／`*.safetensors.crdownload` 12.24GB×2（拡張子が全フィルタ対象外＝モデルとして使われず、`.part` 掃除にも含まれないので Drive に残り続ける。**ローカルディスクは食わない**）／suzuki の HiDream 用 text_encoders 4 本 14.8GB（unified が使う TE は Krea2=`qwen3vl_4b_fp8_scaled` / Z-Image=`qwen_3_4b` のみ。しかも **text_encoders は優先度が diffusion_models より高く、使わない 14.8GB が使う checkpoint より先に枠を消費する**）／`DAISUKE_MIX_epoch_1〜12` 11 本・`kira_krea2_krea2_rank32*` 5 版＋別フォルダ 2 重・`checkpoints/zImageTurbo_turbo`（`diffusion_models/z_image_turbo_bf16` と同サイズ）。**守ること**: ①**モデルを絞れば回避策の連鎖ごと不要になり元設計（`shutil.copy2`・CLAUDE.md:878）に戻る**＝新しい回避策を積む前にまず総量を見る ②**モデルを dir 丸ごと symlink に戻さない** ③削除はユーザー判断（Drive のゴミ箱経由で 30 日復元可）。**その他の実測所見**: `Pussy.pt` が 2 アカウントでサイズ違い（22.5MB / 6.2MB＝片方破損の可能性）／**`_ensure_model_local` は Z-Image 経路から一度も呼ばれない**（Krea2 の 2 箇所のみ）＝Z-Image では 900 秒事故が未対策／**`/stop` は Krea2 専用**（z_image のループは `_abort_requested_krea2` を見ていない）。
- **[Unified Bridge] 残存していた無音失敗の可視化（2026-08-17 Phase 6・G2-1〜G2-5）を巻き戻さない**: 監査で残っていた「失敗が見えない」箇所を刈り取った。**G2-1 `/free` の英語整形失敗が完全に無音**（`_eng_prompt = _resp.content[0].text.strip()` の直後が `except Exception: pass`）で、**そのまま日本語プロンプトで生成が走っていた**＝機能そのものが失敗しているのに成功として続行する唯一の箇所 → 失敗時は元プロンプトへ明示フォールバックし「⚠️ 英語整形に失敗したため日本語プロンプトのまま生成します（品質が落ちます）」を通知。**併せて Claude の拒否文を英語プロンプトとして採用しない**（Phase 4 の `_is_refusal_text` を再利用＝Vision と同じバグクラス）。**G2-2** `_save_learned_examples_krea2()` / `add_good_example_krea2()` が **成否を bool で返す**ように（旧実装は `except: pass` で無音、`/learn` は保存に失敗しても「✅ 保存しました」）。**G2-3** `_save_scene_pool` の保存失敗を警告（旧: 無音。メモリ上は増えるので再起動まで消失に気づけない）＋**tmp をプロセス固有名**に（二重マウント時の衝突回避・C-6 と同方針）。**G2-4** 待ち行列上限で 3 件目以降を**丸ごと破棄していた**（履歴にも残らず「無かったこと」になる）→ **捨てた発言の内容を提示**して `/stop` を案内。**G2-5** `_prompt_jobs[:200]` の**無言切り詰め**を通知（上限自体は維持）。**F12 は意図的に変更しない**: 連続失敗の打ち切り `_fail_streak >= (2 if not _results else 3)` を緩めると、2026-07-16 実機の**「同一エラー 60 連投・GPU 2 時間空回し」が再発する**（一過性エラーは `_transient_streak` 側で別勘定にしてあるので、これ以上緩める必要はない）。**検証**: `_tests/t_phase6.py` **15/15 PASS**（runner は 6 スイートに）＋既存 5 スイートと `_check_risky_patterns.py` ALL OK。**Colab 実機未検証**。
- **[開発フロー] 変更のたびに `_tests/run_all.py` を必ず回す（2026-08-17 Phase 5・再発防止の本体。`_check_risky_patterns.py` は Discord ノート専用で 2026-09-18 に役目を終え、対象ゼロなら 1 を返すようにした）**: 「RunPod の頃よりバグが多い」の原因は**大量の変更を実機未検証でまとめ出荷したこと**だった。以後の規律: ①**赤いテスト先行**（バグの実在を証明してから直す。Phase 1 では修正前 13 FAIL → 修正後 21/21 PASS を確認した）②`_tests/`（5 スイート・`run_all.py` で一括。**生成物 ipynb からロジックを実抽出して exec** するので、ノートと乖離しない）③`_check_risky_patterns.py`（compile／slash 数 base 35・unified 45／制御文字 0x08／`except: pass` 件数／**ターン中断を伴うガードの一覧**／マーカー健在）④**Phase 単位で刻んで出荷**する（まとめ出荷をしない）⑤**実機未検証のまま「直りました」と言わない**。**ジェネレータ編集時の既知の罠**: `_gen_unified_bridge.py` の KREA2_ENGINE 等に**生の `
` を含む文字列を挿入すると実改行になって生成が壊れる**（Phase 3 で踏んだ。`chr(10).join([...])` を使う）／パッチスクリプトの置換文字列に `\"\"\"` を入れると外側の三重引用符と衝突する（Phase 4 で踏んだ。コメントか単引用符にする）。
- **[Unified Bridge] 無言の品質劣化を可視化（2026-08-17 Phase 3・E1/E2/E4/F6/F11）を巻き戻さない**: 「`/tune` は成功と言うのに絵が変わらない」の直接原因群。既存の `_KREA2_LAST_FACE_LORA_STATUS` / `_KREA2_LAST_FD_STATUS` と同じ **status グローバル方式**に統一した（同期関数からは Discord に送れないため、WF ビルド側が status に記録し generate 側が Discord と **tool 結果〔hist〕の両方**に載せる）。**E1**（base cell4/cell5・`_patch_silent_skip.py`）＝`oral`/`sex` で男性器 LoRA 不在時の **solo 降格が print すら無い完全な無言**だったため `_LAST_SCENE_DEMOTION` に記録し 生成後に Discord 通知＋tool 結果に併記（**降格そのものは futanari 防止なので維持**）。**E2**＝品質/NSFW LoRA が `strength>0` なのにファイル不在で**無通知スキップ**だったのを `_KREA2_LAST_LORA_SKIPPED`（file/tune_key/strength/reason）に集約し、結果 dict `lora_skipped` 経由で**3 経路（chat/`/generate`/`/free`）すべてで通知**。**E4**＝`_ensure_model_local` の失敗（`symlink_broken`/`low_disk`/`copy_failed`）が無通知で**成功時だけ通知する非対称**だったのを `_KREA2_LAST_MATERIALIZE_FAIL` に記録し「Drive 直読みのまま＝1 枚に十数分かかる」ことを明示（**900 秒タイムアウト事故の早期発見**が目的）。**F6**＝`_KREA2_PHOTOREAL_MARKERS` の `'not studio-retouched'` が**自分の gloss sanitizer に壊されて `'not studio-'` になる**（否定先読みがハイフン語を守れない）ことを実測で確認し、マーカーから外して `('true-to-life skin texture',)` 単独に（マーカーが壊れると重複ガードが働かず仕上げ句の残骸が再投入プロンプトに残る）。**F11**＝`_krea2_user_wants_gloss()` を新設し、ユーザーが「つやつや/ツヤ肌/オイル/glossy」等を**明示したときは sanitizer を通さない**（`generate_krea2_discord(..., allow_gloss=)` は末尾 keyword＝後方互換。明示指定 > 一律の AI 感対策、という既存原則に合わせる）。**守ること**: ①status パターンを外して print だけに戻さない（Discord と hist の両方に出す）②**マーカーは sanitizer を通しても不変な語だけ**を使う（`_check_risky_patterns.py` とは別に 単体テストで全マーカーを sanitizer に通して検証している）③`scene_type` の solo 降格・`_KREA2_LAST_*_STATUS` の既存キーを消さない④`lora_skipped`/`materialize_fail` の通知は 3 経路すべてに入れる（1 経路だけだと「chat では出るのに /generate では出ない」非対称が再発する）。**検証**: 単体テスト **37/37 PASS**（降格記録・LoRA 未適用 3 経路・実体化失敗 3 理由・**全マーカーを実 sanitizer に通す**・艶語の明示検出 5 例と誤検出 3 例）＋ gate 21/21・guard 10/10・honesty 22/22・`_check_risky_patterns.py` ALL OK。**Colab 実機未検証**。
- **[Discord Bridge] z_image `_execute_tool` の「嘘の成功」是正（2026-08-17 Phase 2・`_patch_zimage_honesty.py` + `_patch_zimage_honesty2.py`）を巻き戻さない**: Krea2 に 2026-08-17 P2 で入れた正直化が **z_image にほぼ未移植**で、とくに `set_checkpoint` は実機で暴走を起こした `set_tuning` と**構造が同一**（無効入力を成功と誤報 → LLM が別名でリトライ → 暴走）だった。修正: **A1 `set_checkpoint`**＝一覧が空でも**実ファイルで検証**・空名/パス区切り(`/` `\` 先頭`.`)を拒否・**全例外を捕捉して必ず結果を返す**・失敗時は有効値一覧を返す・**一覧に無くても実ファイルがあれば通し `AVAILABLE_CKPTS` に足す**（F9＝起動後に Drive へ置いた ckpt が永久に選べない問題も同時解決）。**A2 `run_market_research`**＝`_create_sub_agent` の戻り値と例外を検査してから「開始しました」。**A3 `cancel_queue`**＝`/queue` と `/interrupt` の `resp.ok` を見る（接続失敗も ❌）。**A4 `bulk_delete`**＝`fail_count` を返す＋**`drive_fail` を新設**（`drive_ok or discord_ok` で ok 計上する仕様は互換のため維持しつつ、**Drive に残った件数を別勘定で返して警告**＝「削除完了なのに容量が減らない」の可視化）。**A5 `bulk_save`**＝ok/fail どちらにも入らない「消えた枚数」を `_miss` として表示＋`errors` を 3 件まで添付。**A8 `set_lora_strength`**＝`node_id` を既知ノード `('33','46','48','49')` で検証し strength の型も検査（不正 node で以後の全生成が `wf[nid]` の KeyError になるのを防ぐ）。**D5 `_post_generation_pipeline` の 0 枚**＝戻り値を `'{label}: 0 ファイル'` から **`'❌ {label}: 生成 0 枚…'`** に（呼び出し側は `result.startswith('❌')` で成否判定するため、旧実装は**0 枚が成功計上され「できたよ！上に貼った画像チェックしてみてね 🎨」が出ていた**）。`ask_clarification`＝空 question を拒否（旧は「?」だけ送って「送信済み」）。`select_matching`＝母数を併記し **API エラーと 0 件マッチを区別**。**守ること**: これらの検証を「戻り値を捨てて成功を返す」形に戻さない／`_bulk_delete` の戻り値契約は `{ok_count, fail_count, drive_fail}`（`ok_count` の意味は変えない）／`_post_generation_pipeline` の 0 枚は必ず `❌` で始める（判定が文字列プレフィックスなので、ここを変えると 0 枚成功が復活する）。真実のソースは base cell5 → generator 再生成で unified へ伝播（`_execute_tool` 内の各ハンドラは generator の repl_once アンカー外＝非衝突を grep で確認済み）。**検証**: 生成物から実抽出した単体テスト **22/22 PASS**（架空 ckpt 拒否・空名・パス区切り・実ファイル通過・不明 node 拒否・空 question・interrupt 失敗・0 枚 ❌・drive_fail 集計）＋`_check_risky_patterns.py` ALL OK。**Colab 実機未検証**。
- **[Unified Bridge] 会話ゲートの誤爆/取りこぼし是正（2026-08-17 Phase 1・F1〜F8）を巻き戻さない**: ユーザー指摘「RunPod の頃よりバグが多い」を受けサブエージェント3系統（ガード誤爆 / 嘘の成功 / 差分の危険パターン）で全数監査し、**直近3日で自分が入れたコード**に同じバグクラスが複数残存していたのを刈り取った。**F1 取りこぼし**: `_gen_strong` に依頼系の語が無く（z_image の `_z_gen_kw_soft_pre` とは非対称）、**「おまかせで」「見せて」「ちょうだい」「お願い」で tool gating が `generate_krea2` を tools から外し、何を言っても生成に到達しなかった**（実測）→ `_gen_kw_soft` を新設し `_explicit_gen` に載せる。**ただし forced tool_choice には載せない**（強制は `_gen_strong`／bot コミット限定のまま＝「生成に到達しない」は直すが「勝手に生成する」は増やさない、というこの非対称を崩さない）。**F2 誤爆**: 数量正規表現の助数詞に `つ`/`人` があり `出して` を裸で持っていたため、**「一つ聞きたい」「3人で話そう」「元気出して」「思い出して」で生成が強制発火**していた→ `つ`/`人` を除去、`点` は画像語（画像/写真/絵/カット/イラスト）との共起時のみ、`出して` は `(画像|写真|…)を?出して` の文脈付きに。**F3**: `_gen_attr_words` に 可愛/かわい/エッチ/美人/綺麗/若く/アップ/全身 等を追加（「もっと可愛くして」が修正指示と認識されず再生成できなかった）＋ `_EDIT_RECENT_WINDOW_SEC` を 1800→**7200 秒**（取りこぼしのほうが実害大）。**F4**: `set_tuning` 等の**軽量ツールを総数カウントから除外**し上限 12→**24**（設定を12個まとめて変えるとターンごと中断＝1枚も出なかった）。**F5**: `_dup_loop` の署名カウントから **`generate_*` を除外**（同一 args の分割生成は正常。判定が dispatch より前なので per-call skip に到達せず実行0件で死んでいた）。**F7**: `_scene_pool_take`（注入時に消費）を **`_scene_pool_peek` / `_scene_pool_commit` に分離**し、**実際に生成へ入ったときだけ used にする**（「なんかいい感じのある？」でストックだけ減って画像が出ない事故。`_scene_pool_take` は後方互換 shim として残す）。**F8**: `_size_kw` に比率 `\d:\d`・ワイド・横に を追加し、**既定サイズへ矯正したら必ず1行通知**（「16:9で作って」が無言で縦長になっていた）。**設計原則（新設・以後これを守る）**: ①**ガードの既定は per-call skip、ターン中断は最終手段**（生成に到達する前にターンを殺すガードを新設しない）②**判定語・マーカーに、LLM へ推奨している語や日常語を使わない**③**部分一致で判定しない**（単語境界か文脈を伴わせる。既知: `print(`⊂`fingerprint(`、`出して`⊂`思い出して`、`つ`⊂`一つ`）。**検証**: 赤いテスト先行で `_explicit_gen` を実発話 21 例（修正前 13 FAIL → 修正後 21/21 PASS）、ガード新旧比較 10/10 PASS、**回帰チェック `_check_risky_patterns.py` を新規作成**（compile／slash 数 base 35・unified 45／0x08／`except: pass` 件数／ターン中断ガード一覧／マーカー健在を一括検査。**パッチ適用・再生成のたびに実行して差分を目視する**）。ガードは `_gen_unified_bridge.py` にのみ存在＝base は無傷。**Colab 実機未検証**。
- **[Unified Bridge] 暴走ガードは「ツール名だけ」で数えない（2026-08-17 G1・実機の誤爆根治）**: 反復ガードが `_sig = str(_c.get('name',''))` と**ツール名のみ**で数え 6 回で中断していたため、**`set_tuning` を 4 つの別キー（`krea2_age`/`krea2_youth`/`krea2_face_strength`/`krea2_realism_strength`）に設定する正常操作**が 4 カウントされ、次ホップで閾値に達して**ターンごと中断＝生成に一度も到達しない**事故が発生（実機 daisuke、添付画像の分析後・「低アングルにして」の修正指示のいずれでも再現）。しかも**元の暴走（`krea2_turbo_2pass_2pass_...`）は毎回キーが違った**ので、名前だけのカウントは暴走検知としても筋が悪かった。修正: ①**署名に引数を含める**（Krea2 = `name + '|' + json.dumps(arguments, sort_keys=True)[:200]`、z_image = `name + '|' + arguments_str[:200]`）し、**完全に同一の呼び出しが 3 回**で中断 ②**ターン内の総ツール呼び出し数 `_tool_calls_total` / `_z_tool_calls_total` が 12** で中断（引数が毎回変わる型の暴走＝キー増殖はこちらで受ける。5 hop × 4 件 = 最大 20 なので余裕を残しつつ backstop になる）③中断メッセージに理由を明示（`🛑 中断しました（暴走ガード: 同一の呼び出しを繰り返しています / ツール呼び出しが多すぎます（N 回））`）。**守ること**: ツール名だけの署名に戻さない／閾値 3（同一連打）と 12（総数）を下げすぎない（正常系＝設定 4〜6 件＋生成 1 件が通る余地を残す）／`generate_krea2`・`generate_yahuoku` を 4 件上限の安定ソートで先頭に残す E10 の措置は維持（生成が黙って捨てられる事故の再発防止）。ガードは **`_gen_unified_bridge.py` にのみ存在**（base ノートは無傷＝修正はジェネレータ 1 ファイル）。赤テスト付き単体テスト 9/9 PASS（旧ガードが正常系を中断すること・新ガードが暴走 2 種を捕らえること・境界 11/12 を検証）。**Colab 実機未検証**。
- **[Discord Bridge] トークン診断強化（2026-08-17、`_patch_token_diag.py`）を外さない**: suzuki の Colab Secrets が**新しい値に更新したつもりでも旧トークンを返し続ける**事象で、起動ログが `⚠️ Discord token 確認失敗: HTTP Error 401` しか出さないため「値が古い／前後空白混入／別アプリ／ノートブックアクセスのトグル OFF」を一切区別できず、原因究明に数時間を要した（実測 `userdata.get` 直読みで旧 fp=`65648d2fce` を確認し、コード側は無罪と確定。`DISCORD_BOT_TOKEN` の代入は cell1 の1箇所のみでcell1 以降の上書きはゼロ・`_secret()` は base/unified/`_compat_block.py` でバイト一致・Drive 上の2ノートに monkey-patch 痕跡なし、をサブエージェント3系統で確認済み）。対策 3 点を維持すること: ①**`_get_secret()` の `.strip()`**（Colab 経路は `_secret()` で strip されない＝`secrets.env` 経路だけ strip 済みという不整合があった。落ちた時だけ `⚠️ {name}: 前後の空白/改行を除去しました` を print）②**`_print_discord_token_identity()` が成功・失敗どちらでも `fp=sha256(token)[:10] len=N` を出す**（**トークン本体は絶対に出さない**。401 のときは「値が古い／別アプリ／文字化け」の切り分け手順、403 のときは Cloudflare の可能性を添える。UA も discord.py 相当にした＝素の urllib UA は Cloudflare に `error code: 1010` で弾かれ 403 になり、トークンの正否と無関係な誤診を招く）③**`_secret_probe()`**（`_secret()` は `userdata.get` の例外を `except Exception: pass` で**無音**で握り潰すため、`RuntimeError` を出す前に「例外だったのか／登録済みだが空なのか」を判別してメッセージに含める）。**`_compat_block.py` は変更しない**（他6ノートへ波及するためbase 固有の `_get_secret` 側で補う設計）。真実のソースは base cell1/cell7 → `_gen_unified_bridge.py` 再生成で unified へ伝播（`_get_secret`/`_print_discord_token_identity`/`Discord token 確認失敗`/`v = _secret(name)` はいずれも generator 内 0 件＝repl_once アンカーと非衝突）。**運用の教訓**: Colab Secrets を変えても効かないときは ①値欄の外をクリックして保存を確定 ②**ブラウザのページを再読み込み**（Secrets はフロントエンドが保持しており、別タブ/別ノートで編集すると実行中タブは旧値を配り続ける）③Secret を削除して同名で作り直す ④アカウント（Secrets はアカウント単位）を確認する。**Reset Token は1回だけ押す**（Copy 後にもう一度押すと、コピー済みの値が即死する＝今回の初手の事故）。Colab/RunPod 実機未検証（パッチは compile + 単体テスト 10/10 PASS で検証）。
- **[Discord Bridge] yahuoku WF の KSampler steps を 9 以外に変えない**: Z-Image Turbo は 8〜9 step 前提でトレーニングされている公式テンプレ準拠（Node 3 KSampler steps=9）。16 step 等に上げても品質は向上せず推論時間が線形に伸びるだけ（2026-05-25 検証）。
- **[Discord Bridge R3.1] `/tune`（数値チューニング）の range クランプ / チャンネル分離 / generate への伝播を外さない（2026-06-16）**: `_set_tuning` の `_TUNE_RANGE` クランプ（暴走値防止）と `_tuning_by_channel`（揮発・Ch別）を維持。`generate_yahuoku` は `_eff=_get_effective_tuning(channel_id)` を `_make_yahuoku_wf(tuning=_eff)` に使う。`generate_yahuoku` 呼び出しを変えたら generator の call アンカー（`tuning=_eff`+`face_lora`）も同期。`set_tuning`/`set_checkpoint` を `_CHAT_SYSTEM` 例外リストから外さない（1ターン1生成ガードに巻き込むと設定変更が弾かれる）。
- **[Discord Bridge] `_HEAVY_TOOLS` に `run_market_research` を追加しない（2026-06-19）**: `_HEAVY_TOOLS`（1 ターン 1 回制限。モザイク撤去後は `{'generate_yahuoku'}`）にクエリ系ツール `run_market_research` を入れると、generation スロットを消費させて同ターンで `generate_yahuoku` が呼べなくなる（2026-06-19 にバグ発見・修正）。
- **[Discord Bridge 会話モード] `chat_turn` のテキストのみ生成意図リトライ（`_gen_kw` キーワード検出 + `continue`）を外さない（2026-06-19）**: Hermes が `<tool_call>` を省略して「20枚生成します」等とテキストだけ出力した場合、`_hop < 2` かつ `_gen_calls_this_turn == 0` なら correction message を history に追加して agentic loop を `continue` する。このリトライを外すと「会話は成立するがキューに何も入らない」バグが再発する。
- **[Discord Bridge 会話モード] `_execute_tool` の `run_market_research` でキャッシュ有効時にインラインで結果を返す設計を外さない（2026-06-19）**: `_market_cache_fresh()` が True ならキャッシュの `combined_insights` を tool result として直接返し、sub-agent を起動しない。外すと Hermes が「結果が返ってこない→再度呼ぶ」のループに陥る（2026-06-19 ユーザー報告のバグ原因）。キャッシュ無効時の tool result にも「再度呼ぶな」の指示を含める。
- **[Discord Bridge R3] ControlNet 順序 `61(MSA)→96(ZImageFunControlnet)→sampler` は参考 ZIT.json と一致＝正しい（変えない）。`ZImageFunControlnet.vae` は optional で省略が正**。
- **[Discord Bridge] `_JAPANESE_STYLE_CLAUSE` / `japanese_style` チューニングを外さない（2026-06-20）**: `_JAPANESE_STYLE_CLAUSE`（realistic everyday Japanese clothing with visible fabric texture such as cotton weave or wool knit…not cosplay, not shiny synthetic fabric）を `_PHOTOREAL_CLAUSE` 直後に注入する positive プロンプト。`PROMPT_TUNING['japanese_style']=1`（既定 ON）/ `_TUNE_RANGE['japanese_style']=(0,1)` → `/tune japanese_style 0` で off。`_CHAT_SYSTEM` の【衣装のリアリティ指針（最重要・必読）】セクションも削除しない（カテゴリ別 NG→OK 変換表で Hermes が素材感・フィット感を具体記述するガイダンス）。`_strip_skin_tokens` に通さない（Python 直書き定数）。
- **[Discord Bridge] `_build_hermes_tools_xml` の few-shot costume_pool 例文をコスプレ風に戻さない（2026-06-20）**: v2 で全差替済み。旧例文（cheerleader outfit with pom-poms / maid cafe outfit with frilled cap / kunoichi ninja outfit with mesh underlayer / bartender with bowtie 等）は LLM が模倣してコスプレ風衣装を量産する根本原因だった。新例文は全て fabric（cotton/silk/polyester/wool/linen）+ fit（tailored/loose/oversized）+ 日本地名（Marunouchi/Shimokitazawa/Omotesando）入り。5-count と 30-count の両方を同時に戻さないこと。
- **[Discord Bridge] 売れ筋衣装（`_CHAT_SYSTEM`）にバニーガール/チアガール/メイドを復活させない（2026-06-20）**: v2 で弓道着/旅館の仲居/カフェ店員に差替済み。コスプレ系は【衣装のリアリティ指針】の絶対禁止リストに入っている。代替案あり（チア→体操部レオタード、メイド→旅館の仲居、忍者→弓道着）。
- **[Discord Bridge] `_ANATOMY_CLAUSE` から "exactly five fingers with correct length graduation" / "no extra or fused body parts" を外さない（2026-06-20）**: 解剖学的破綻（指の異常・体パーツ融合）を抑制する具体的な正の記述。cfg=1.0 では negative が効かないため positive での明示が唯一の手段。指の長さ序列（`thumb shortest, middle finger longest`）は Z-Image の指破綻対策の核心。衣装記述は `_JAPANESE_STYLE_CLAUSE` に分離済みのため `_ANATOMY_CLAUSE` には含めない。
- **[Discord Bridge] `_validate_and_fix_costume()` のコスプレ除去 regex / 衣装置換辞書を外さない（2026-06-20 追加、2026-06-21 制服解禁で sailor 除去）**: Hermes/Grok が生成する costume_pool にナースキャップ/ロゴ/バッジ等のコスプレアクセサリが混入する問題への runtime バリデーション。`_COSPLAY_REMOVE`（~30 語の regex）/ `_COSPLAY_REPLACE`（cheerleader→gymnastics 等 5 件。**sailor uniform エントリは制服解禁に伴い削除済み**）/ `_FABRIC_TERMS`（素材語がなければ cotton 自動追加）を外さない。`generate_yahuoku` の `_sanitize_pool_item` 直後に呼ばれる。
- **[Discord Bridge] node 7 negative を空文字に戻さない（2026-06-20）**: `deformed anatomy, extra fingers, missing fingers, fused digits, extra limbs, missing limbs, futanari, woman with penis` が入っている。cfg=1.0 では効果小だが `/tune cfg 1.2` で有効化可能。空文字に戻すと cfg>1 時の破綻抑制レバーが消える。
- **[Discord Bridge] `generate_yahuoku` の `progress_fn` パラメータを削除しない（2026-06-18）**: 大量生成時（count≥10）に Discord へリアルタイム進捗（`⏳ N/total 完了`）を報告する。`_execute_tool` が `asyncio.run_coroutine_threadsafe` で sync worker thread から async channel.send を呼ぶ。interval は count≤10=毎枚、<50=10枚毎、≥50=20枚毎。削除すると 200 枚生成で数十分間 Discord が無反応になる。
- **[Discord Bridge] `generate_yahuoku` の `count_per_costume` 確定配分を外さない / random 単独に戻さない（2026-06-29）**: `count_per_costume>0` のとき `costume_jobs` で各 costume を**ちょうど N 枚ずつ**生成する分岐（`for _c in costumes: costume_jobs.extend([_c]*N)`）を消すと「各シチュ3枚ずつ」が再びランダム抽選に戻り 1 シチュ偏重が再発する。`_execute_tool` の `cpc` 取得・`_eff_total=len×cpc` 検証・label 表示・`progress_fn=_pfn, count_per_costume=cpc` の伝播、`_NL_TOOLS` の `count_per_costume` プロパティ、`_CHAT_SYSTEM` の per-シチュ固定枚数ルール、few-shot の「3シチュ各2枚」実例をセットで維持する。`_make_yahuoku_wf(... tuning=_eff, control_image=_get_pose(channel_id))` 呼び出し行は generator の T2 アンカーなので**この1行は変えない**（`count_per_costume` 対応はその上の costume 抽選部だけ）。
- **[Discord Bridge 会話モード] `chat_turn` の生成後 `return`（5周警告の誤発火修正）を `break` 単独に戻さない（2026-06-29）**: hop loop は生成後 `break` で抜けるが、その直後の `await channel.send('⚠️ ツール呼び出しが 5 周を超えました…')` は for-else でも return でもない素の後続文なので、`break` だけだと**生成の度に誤警告が出る**。生成完了時は「`if not _visible_sent: 締めの一言` → `_mark_session_dirty()` → `return`」で抜ける。`_visible_sent`（`visible_text` 送信時 True）と締めの一言フォールバックを外さない（「返事がない」体感の再発防止）。「5周警告」は本来の 5 hop 枯渇時専用に残す。
- **[Discord Bridge 会話モード] `_build_hermes_tools_xml` ヘッダの「tool_call 直前に preamble 一言を必須」と `_CHAT_SYSTEM` の【返事の鉄則】を外さない / 任意（can）に戻さない（2026-06-29）**: bare `<tool_call>`（本文ゼロ）を許すと「いきなり生成・返事なし」が再発する。preamble は `visible_text` として生成前に送信される唯一の会話返信。「text-only intent is INVALID」（生成意図のテキストのみは無効）の規律は維持しつつ、テキスト+tool_call の併記を**必須**にする。
- **[Discord Bridge] `_post_generation_pipeline` の 30 枚超サマリーフォールバックを外さない（2026-06-18）**: スワイプレビュー無効時に 30 枚超を個別投稿するとチャンネル氾濫。30 超は Drive パス付きサマリーメッセージ 1 件で完了（スワイプレビュー有効時はこの分岐に入らない）。
- **[Discord Bridge アダルト最適化] `_auto_tune_for_ckpt()` を外さない（2026-06-18、2026-06-20 diving 追加）**: `_pick_default_ckpt()` 直後に呼ばれ、ハルキミックスや diving 等の顔特徴が強い checkpoint（`'haruki' in low or 'diving' in low`）を検出すると `PROMPT_TUNING['lora33_strength']` を 1.0 に自動ブーストする。ハルキ/diving の強い日本人顔特徴が LoRA(0.7) を圧倒する問題の対策。素モデル（z_image_turbo_bf16）では発火しない。`/tune lora33_strength` で手動上書き可。`/checkpoint` でハルキに切替後も `_get_effective_tuning` の `PROMPT_TUNING` 反映で効く。この関数を削除しない。
- **[Discord Bridge 会話モード] `_CHAT_SYSTEM` の【自律提案の判断指針】を復活させない（2026-06-18 統合済み）**: 【季節連動】【売れ筋優先度】【シーン多様化】【コンセプト化】は【売れ筋ガイド】と重複しており、29→~24 セクションに削減済み。おまかせロジックは【会話モード】冒頭の 1 行（「季節連動 + 売れ筋ガイドから選び、選択理由を1行で先に伝えて即実行」）に集約。プールサイズテーブル（count=10→10+10 等の 6 行）も `min(count,15)` の 1 行ルールに簡素化。削除したセクションを独立ヘッダで復活させない。
- **[Unified Bridge] Krea2 生成の `_reply_image_krea2` 直返信に戻さない（2026-06-18）**: `_gen_unified_bridge.py` の `_execute_tool_krea2` 生成ループは `_post_generation_pipeline()` 経由に修正済み。Krea2 結果を Z-Image 互換 `list[dict]`（`variant:'krea2'`）に正規化して渡す。`_reply_image_krea2` 直返信に戻すとスワイプレビュー URL・approved フォルダ分けが Krea2 で無効化される。
- **[Unified Bridge] Krea2 後処理は base `_post_generation_pipeline` を bare 呼び出しにする（silent except の生ファイル直送 bypass を復活させない、2026-06-30）**: `_post_generation_pipeline` は完全エンジン非依存（全キー `.get` デフォルト読み）で、Krea2 result dict（`files/seed/variant='krea2'/costume_used/pose_used/prompt_id/scene_type`）は既に互換。approved フォルダ作成（無加工保存）はスワイプレビュー→`_finalize_review`（`_save_approved` が `approved/{...}/krea2/` に無加工保存）で実行される＝Z-Image と同一フロー。**かつて Krea2 だけ 3 箇所（`chat_turn_krea2` / `cmd_generate_krea2`(/generate) / `cmd_free_krea2`(/free)）で pipeline を `try/except Exception: 生ファイル直送` で包んでおり、pipeline が例外を投げると QA・スワイプレビュー・approved フォルダを全部黙ってスキップして画像だけ直送していた＝「Krea2 はフォルダ分けが効かない」の真因**。修正＝3 箇所とも base（cell5 `_execute_tool` は bare、cell7 `/ref` は `except ... send('❌ ...エラー')`）と同方針にし、**例外時は握り潰さず Discord にエラーを出すだけ（生ファイル直送 bypass は削除）**。この bare 化を戻さない／silent except 直送を復活させない。ついでに `/generate`・`/free` の `generate_krea2_discord` 呼び出しにも `tuning=_get_effective_tuning(itx.channel_id)` / `ckpt_override=_get_krea2_checkpoint(itx.channel_id)` を渡して `/tune`・`/checkpoint` をスラッシュ経路でも効かせる（chat 経路と統一）。
- **[Discord Bridge R2] futanari 防止の scene_type 降格を外さない（2026-06-16）**: `_make_yahuoku_wf` 冒頭の「scene_type=oral/sex かつ uncutpenis LoRA 不在 → solo 降格」を消さない。これが無いと LoRA 未配置/copy 漏れ時に男性器の主語/トリガーだけ入って女性に男性器が合成される（futanari）。`_CHAT_SYSTEM`/`_NL_TOOLS` の「曖昧依頼で oral/sex を推測しない・既定 solo」規律も削らない（会話 LLM の誤 oral/sex が futanari の主因）。cfg=1.0 据置のため negative では消せない＝この positive 規律が唯一の抑制。
- **[Discord Bridge R2] ControlNet ノードの availability gate / `_sampler_model` 分岐を外さない（2026-06-16）**: `_cn_on = control_image and controlnet_strength>0 and _CONTROLNET_AVAILABLE` の三条件 gate を維持。`ZImageFunControlnet`/`ModelPatchLoader` は 2026 新ノードで `873de5f`(base) に無い→`_CONTROLNET_AVAILABLE`(=/object_info 判定)が False なら skip（base を壊さない）。node名は確定値（ModelPatchLoader `name`、ZImageFunControlnet `model/model_patch/image/strength`、DWPreprocessor `image/detect_hand/detect_body/detect_face/resolution/bbox_detector/pose_estimator/scale_stick_for_xinsr_cn`）。`_sampler_model`（cn on=`['96',0]`/off=`['61',0]`）は node3 KSampler に適用。`model_patches` を `MODEL_SUBDIRS`/setup makedirs から外さない。
- **[Discord Bridge R2] `_make_yahuoku_wf` 署名・generate_yahuoku 呼び出しを変えたら `_gen_unified_bridge.py` の T1(sig)/call アンカーを同期**: 現署名 `(variant, costume, pose, *, tuning, scene_type, control_image)`、呼び出し `..., control_image=_get_pose(channel_id)`。generator が末尾に `face_lora` を足す（sig）/`face_lora=_engine_face_lora(...)` を足す（call）。不一致で repl_once assert 失敗。
- **[Discord Bridge R2] `/checkpoint` の checkpoint override は `overrides['16.unet_name']`**: `_checkpoint_by_channel`/`_get_checkpoint_override`（揮発）+ `AVAILABLE_CKPTS`(cell4 scan)。`/checkpoint` autocomplete は `AVAILABLE_CKPTS` 動的。`ENABLE_TUNNEL` 既定 True を勝手に False 固定にしない（URL 自動表示が消える）。
- **[Discord Bridge アダルト最適化] `_DIFFUSION_MODEL` の存在ベース自動選択を外さない（2026-06-15 実機エラー対策 / R4 haruki 優先 / 2026-06-20 スコアベース拡張）**: `_DIFFUSION_MODEL` は **`_pick_default_ckpt()`**（`AVAILABLE_CKPTS` を `_score(name)` でスコアリング。haruki fp16 > diving fp16 > haruki fp8 > diving fp8 > NSFW > base > 他 ZIT。ファイルサイズ 8GB 境界で fp16/fp8 自動判定）で解決する。これを `_DIFFUSION_MODEL='<固定名>'` ハードコードに戻すと、未配置環境で全生成が `UNETLoader Value not in list: unet_name` で停止する（素生成すらできなくなる）。`_NON_ZIT_PATTERNS = ('hidream',)` で非 ZIT モデルを `AVAILABLE_CKPTS` から除外する設計も外さない。`_pick_default_ckpt` のスコアベース優先順を変えない。同様に **男性器 LoRA(node48)/爆乳 LoRA(node49) の `os.path.exists(loras/...)` ゲートも外さない**（ファイル未配置でも oral/sex 生成が `/prompt` で落ちないための graceful skip。主語/SUFFIX/トリガーで絡みは継続）。`CheckpointLoaderSimple` 分岐は不要（VAE/CLIP 別ファイル流用）。
- **[Discord Bridge アダルト最適化] 男性器トリガー(`uncutpenis`)/男性器 LoRA(node48) を solo・pov に入れない**: `scene_type in ('oral','sex')` のときだけ。`_inject_trigger` の scene_type 分岐・node48 の挿入条件を外さない（ソロ画像に男性器が混入する）。**男性絡みは scene_type=oral/sex を必ず指定**。
- **[Discord Bridge アダルト最適化] `male_lora_strength=0`（node48 をノード非挿入）を strength=0 ノード残しに戻さない**: ComfyUI は strength=0 でもファイル存在を要求する。`breast_slider_strength` も同様に 0 でノード非挿入（HiDream `_build_lora_workflow` と同方針）。既定 `breast_slider_strength=0.0`/`cfg=1.0` を勝手に底上げしない（既存挙動維持・opt-in）。
- **[Discord Bridge アダルト最適化] LoRA チェーン末尾 `_model_out`/`_clip_out` を `['46',...]` 直書きに戻さない**: node48/49 挿入時に node61(model)/node6(clip) が末尾 LoRA を読むための配線。直書きに戻すと男性器/爆乳 LoRA が効かない。
- **[Discord Bridge アダルト最適化] Flux/Illustrious/SDXL/Pony の男性器・爆乳 LoRA を入れない**: Z-Image は Lumina2 系でアーキ非互換＝ロード不可。`ss_base_model_version=zimage` の LoRA（uncutpenis_ZIT 等）のみ。
- **[Discord Bridge アダルト最適化] ControlNet（Phase 2）を base bridge の `873de5f` のまま入れない**: `ZImageFunControlnet`/`ModelPatchLoader`(model_patch) は 2026 新ノードで `873de5f` に無い。Phase 2 は `COMFYUI_COMMIT` 更新（実機ゲート）が前提。control union は `models/model_patches/`。
- **[Discord Bridge] Text Concatenate (Node 101) の delimiter を `". "` から変えない**: Qwen3 の文区切り解釈安定化のため。`" "` に戻すと costume+pose が 1 文として読まれ attention が拡散する（2026-05-25 検証）。
- **[Discord Bridge 会話モード] `_CHAT_SYSTEM` の「instruction prefix を pool に書かない」「自然文 1 センテンスで書く」を削除しない**: Grok が `<Prompt Start>` を pool 要素に書き戻すと `_make_yahuoku_wf()` 出力で PREFIX が二重化し Qwen3 追従が劣化する。タグ羅列も Qwen3 で品質低下（2026-05-25 追加）。
- **[Discord Bridge] `_pending_images` / `_selection_by_channel` は `session_state.json` で Drive 永続化済み（`_patch_session_persist.py`）**: `_status_message_by_channel` は Discord メッセージ ID がセッション跨ぎで無効になるため復元時に `None` 化する。`_pending_images` は復元時に `os.path.exists(path)` でファイル存在を検証し、削除済みエントリはスキップする。別の永続化経路を追加しない。
- **[Unified Bridge] 全機能監査（2026-07-03、10エージェント並列）で修正した19バグを回帰させない（`_patch_audit_fixes_base.py` + generator 直接編集）**: 真実のソースは base `synbai_discord_bridge.ipynb` と `_gen_unified_bridge.py`。B1/B2/B3/B4/B6-B19 の監査修正は既存方針どおり維持（旧 B5 のモザイク警告表示は 2026-07-07 のモザイク撤去で失効）。
- **[Discord Bridge] 出品タイトル自動命名フォルダ振り分け（2026-07-06）を崩さない**: `_finalize_review`（スワイプ合格）と `_bulk_save`（選択保存）はループ前に `_generate_listing_title(paths, channel_id)`（cell5、代表画像最大 2 枚を Vision `_VISION_MODEL` に送る・**バッチ 1 回だけ課金**）を呼び、`_save_approved(..., album=)` に伝播して `approved/{出品タイトル}/` へ（無加工のまま）振り分け保存する（`ENABLE_AUTO_TITLE`＝cell1 既定 True）。①**自動タイトルはキャラモードのチャンネル限定（2026-07-08 ユーザー要望で変更）**＝`_generate_listing_title` は冒頭で `_character_by_channel`→`CHARACTER_PROFILES` を引き、**キャラ未設定（非キャラモード / base standalone）なら Vision を呼ばず即 None を返して `approved/{date}/{variant}/`（日付フォルダ）へ振り分ける**（旧挙動の `【AIグラビア】{キャッチ}` タイトルフォルダは廃止＝非キャラ時の Vision 課金も無くなる）。**タイトル書式は code 合成**＝Vision には情景キャッチ 1 文（例「バイト終わりの制服のまま。」）だけを返させ、キャラモード ON のときのみ `【{name} {age}歳】{キャッチ} Vol.{N}` を code が組む。Vision にタイトル全文を生成させない（書式ブレ）。この「非キャラ＝日付フォルダ / キャラ＝タイトル」分岐を戻さない②**失敗時（ANTHROPIC_API_KEY 無し/refusal/エラー/空/40字超）は None を返し従来の `approved/{date}/{variant}/` にフォールバック**＝保存を絶対にブロックしない。この graceful degrade を外さない ③Vol は `_series_vol_by_channel`（`/vol` 手動更新）を読むだけ＝自動インクリメントしない（2026-07-02 決定の維持）④`_sanitize_album_name`（`\/:*?"<>|` と改行除去・末尾ドット除去・60 字上限）を通してからフォルダ名にする ⑤生成タイトルは `📦 出品タイトル:` 行で Discord に表示（finalize サマリ + NL/スラッシュ/Krea2 の bulk_save 表示、`_bulk_save` 戻り値 `album` キー）＝ユーザーがそのまま出品タイトルにコピペする用途なので表示を外さない。**（2026-07-14 更新）unified Bridge は連載モード撤去に伴い `ENABLE_AUTO_TITLE=False` 上書き＋キャラ globals 消失で `_generate_listing_title` が常に None を返す＝選択保存は常に `approved/{date}/{variant}/` の日付フォルダに固定。上記のキャラ ON 時タイトル分岐は base standalone 専用の残置（unified では発火しない）。base `_generate_listing_title`/`_save_approved`/`_bulk_save` の dict・`saved_by_variant` パス表示は無変更で保護対象のまま。**
- **[Discord Bridge] approved 在庫台帳 manifest.jsonl（2026-07-14、Phase 0 商用#1、`_patch_manifest.py`）を外さない**: `_save_approved(src_path, sid, variant, album=None, meta=None, source='')` が保存成功後に**保存先ディレクトリへ `manifest.jsonl` を 1 行 append**（`_rec` = prompt_meta 丸ごと + sid/file/variant/album/source/saved_at）。呼び出し 2 箇所＝`_finalize_review`（`source='swipe'`）/ `_bulk_save`（`source='bulk_save'`）が `meta=info.get('prompt_meta')` を渡す。cell7 の prompt_meta に `scene_type` を追加済み（構図別集計用）。**守ること**: ①manifest 追記は try/except で**保存を絶対に止めない**（graceful degrade を外さない）②meta は prompt_meta を**丸ごと**記録＝将来 checkpoint/LoRA を prompt_meta に足せば自動で台帳へ流れる設計を崩さない（個別キー列挙にしない）③日付フォルダ運用・`_save_approved` の album 分岐・`_bulk_save` 戻り値契約 `{ok_count,fail_count,saved_by_variant,errors,album}` は不変④これは後続の出品ドラフト自動生成/売上フィードバック/在庫ダッシュボード（ロードマップ Phase 2-3）の**土台データ**＝後から遡れないので消さない。真実のソースは base cell5/cell7 → generator 再生成で unified 伝播。Colab/RunPod 実機未検証。**（2026-09-06 追記）prompt_meta に `width` / `height` を追加**（base cell7 の `_reply_results` に 2 行 + `_gen_unified_bridge.py` の `generate_krea2_discord` 戻り値に 2 キー）。縦/横 A/B 出品（`ab_orientation/`）で「どの画像がどの向きで作られたか」を台帳から辿るため。z_image 経路は戻り値に width/height を持たないので `r.get('width', 0)` → 0 になるだけで無害。**この 2 キーを消さない**（消すと A/B の突き合わせが手作業に戻る）。なお PNG 側には ComfyUI のワークフローが tEXt チャンクで埋まっており、`Image.open(p).info['prompt']` から latent の width/height・投入プロンプト・seed を復元できる（`ab_orientation/match_images.py` がこれを使う。**保存ファイルは 2-pass 1.5x 後のサイズ〔例 1536×2304〕なので、生成時の指定解像度はワークフロー側の `EmptyLatentImage` を見る**）。
- **[Discord Bridge] Phase 1 信頼#A（ComfyUI 三層スーパーバイザ＝自動再起動、2026-07-14、`_patch_supervisor_base.py`）を崩さない**: base cell3 の ComfyUI 起動を **`_launch_comfy(force_lowvram=False)`** に関数化（既存 pkill→Popen→ログpump→port待ちの冪等シーケンスをそのまま関数に）。`_comfy_watchdog(loop)`（`_review_watchdog` と同型 daemon thread・**cell7 の bot.start 直前に `_start_comfy_watchdog(asyncio.get_running_loop())` で起動**）が 30 秒毎に ①`comfy_proc.poll()` 死 ②`_get_queue_count()<0`（HTTP 応答不能）③`_comfy_oom_flag`（`_pump` が `CUDA out of memory`/`OutOfMemoryError` を検知）を見て、閾値 2 or OOM で `_launch_comfy` 再起動＋`_ops_notify` 通知。**OOM は `force_lowvram=True` で lowvram 降格**、**指数バックオフ＋1時間 5 回上限で諦め**（GPU 課金暴走防止）。`cell1 ENABLE_COMFY_WATCHDOG=True`（opt-out）。finally で `_comfy_watchdog_stop=True`。**守ること**: ①**generator の cell3 repl アンカー同期が必須**＝`_gen_unified_bridge.py` の cell3 launch repl は関数化で `] + vram_args`→`] + _va`（8スペース字下げ）に変わったのでアンカーを更新済み。base cell3 の launch 構造（`_args` の `--listen 127.0.0.1`/`--port`/`] + _va` の3行）を変えるときは generator repl も同期（不一致で再生成が assert 失敗）。unified はこの repl で `--listen 0.0.0.0 + --enable-cors-header *` を注入する＝再起動時も CORS/tunnel が効く ②`_wait_port` は `globals().get('comfy_proc')` 参照（再起動で proc 差替に追従）＝ローカル束縛に戻さない ③バックオフ/上限（`max_restarts_per_hour=5`）を外さない（無限再起動＝GPU 課金暴走）④watchdog は daemon thread なので `_ops_notify` は `run_coroutine_threadsafe(_fn, loop)` で bot ループに投げる（loop は cell7 起動時に捕捉）⑤日跨ぎ対策＝`_launch_comfy` が起動のたび `output_dir` を再計算（前日フォルダに書き続けるバグ回避）。真実のソース base cell1/3/7 → 再生成で unified。**生成前自己修復（submit 直前の再起動）は未実装＝follow-on**（watchdog が 30 秒以内にカバー）。Colab/RunPod 実機未検証。
- **[Discord Bridge] `_make_yahuoku_wf` を `{A|B|C}` ガチャ構文に戻さない**: 1 枚 1 抽選結果方式を維持しないと `prompt_meta` が記録できず `select_matching` が機能しない。
- **[Discord Bridge] `select_matching` の Grok 呼出で画像メタを無制限送信しない**: 100 枚超は警告 + メタを `id/variant/costume 80字/pose 80字` に圧縮して送信。
- **[Discord Bridge 会話モード] `chat_turn` の hop loop で `for call in parsed_calls` 完了後の `if _gen_calls_this_turn >= 1: break` 分岐を削除しない**: 削除すると generate_yahuoku 成功後も hop 2〜5 で Hermes が他ツール（get_queue_count / show_selection 等）を連投し「暴走して止まらない」体感が再発する（2026-05-28 実証）。`extra_system` での text-only 制約だけでは Hermes が従わないことが多いため物理 break が必須。
- **[Discord Bridge 会話モード] `_CHAT_SYSTEM` の【count とプールサイズの判断指針】で「おまかせ系 → costume_pool=5, pose_pool=5」「テーマ固定 + 枚数指定 → costume_pool=1, pose_pool=min(N,5)」「count しか指示無し → 5+5」の既定値を縮小しない**: Grok 時代のテンポ（衣装 5 種 × ポーズ 5 のバラエティ）復元の核（2026-05-28 設計）。小さくすると「おまかせ」で 5 枚とも似たような構図になる。
- **[Discord Bridge 会話モード] `_CHAT_SYSTEM` の【count とプールサイズの判断指針】から「大量生成（count >= 10）時はプールも線形拡大」テーブル（count=10→10+10 / count=30→15+15 / count=50→20+20）を削除しない**: pool=count にせず上限 20 で止めるのは Hermes 出力長による XML 崩れ多発リスクを回避するため（2026-05-28 設計）。
- **[Discord Bridge 会話モード] `_build_hermes_tools_xml` few-shot 例の `costume_pool` / `pose_pool` を 1 要素に減らさない**: 5+5 を明示する模範例として機能。減らすと Hermes が「1 要素で OK なんだ」と学習し判断指針に従わなくなる。count=30 example も同様に 15+15 で維持すること（2026-05-28 設計）。
- **[Discord Bridge 会話モード] `_try_parse_one` の "Extra data" 再帰分割（split-head + split-rest）と list 形式対応を削除しない**: Hermes 4 は長文 pool 出力時に 1 `<tool_call>` 内へ複数 JSON を連結する挙動があり、単純 `json.loads` だと `JSONDecodeError(msg='Extra data')` で生成が空振りする（2026-05-28 実証）。`body[:e.pos]` で先頭を切り出し残りを再帰 parse する分岐と `_register_call` ヘルパーは 5+5 デフォルトを安定運用するための核。
- **[Discord Bridge] `_NL_TOOLS[0].parameters.count.maximum` を 200 未満に戻さない**: 大量生成（100〜200 枚）要望対応（2026-06-18 に 50→200 拡大）。`_execute_tool` の `1 <= count <= 200` 検証・`_CHAT_SYSTEM` の `count は 1〜200`・`_build_hermes_tools_xml` ヘッダの `max count=200 per call` も同期して維持すること。
- **[Discord Bridge] `_execute_tool.bulk_save` / `/bulk_save` の完了通知から保存先 full path（`saved_by_variant` 由来の approved/{date}/{variant}/ ディレクトリ）を削除しない**: 「振り分けされていない」体感の根本原因はパスが見えていないこと。完了通知に絶対パスを表示することでユーザーが確認できる（2026-05-28 設計、2026-07-03 に保存先を selected/ → approved/{date}/{variant}/ へ変更したためパス表示元も `saved_by_variant` に追従）。- **[Discord Bridge] `PROMPT_TUNING` の各キーを直接 `_make_yahuoku_wf` 内にハードコードに戻さない**: チューニングは `PROMPT_TUNING` dict 経由でのみ管理し、cell4→5 再実行で即反映できる設計を維持する（bundle 再ビルド不要のメリットを失わない）。
- **[Discord Bridge] `_SUFFIX_COSTUME_SAFE` / `_SUFFIX_MINIMAL` / `_REALISM_SKIN_CLAUSE` / `_ANATOMY_CLAUSE` / `_SUFFIX_POV` / `_SUFFIX_ORAL` / `_SUFFIX_SEX` を `_strip_skin_tokens` に通さない**: これら定数は Python 直書きのため肌記述・解剖語彙を意図的に残す設計。`_strip_skin_tokens` を通すと除去されて元に戻る。
- **[Discord Bridge] `_LEAN_PREFIX_BODY` と `_SCENE_SUBJECTS` から variant 3 の `jp_idol_kira,` を削除しない**: 顔 LoRA トリガーワード（既存ルール）。lean モードでも必ず保持する。
- **[Discord Bridge] `_LEAN_SUBJECT_2/3` と `_SCENE_SUBJECTS` に `young` / `in her early 20s` を復活させない（2026-06-21 削除）**: 年齢固定は生成の多様性を制限するため削除。`_JAPANESE_ANCHOR` の ethnicity 記述（East Asian descent 等）は維持。
- **[Discord Bridge] `_REALISM_SKIN_CLAUSE` に `natural glow` / `translucent` / `fair` を復活させない（2026-06-21 削除）**: テカリ肌はユーザー要望で削除。現在は `realistic skin texture, realistic pores, not plastic, not airbrushed, photorealistic.` のみ。
- **[Discord Bridge] `_CHAT_SYSTEM` の制服許可文（「制服は成人女性のコスチュームとして許可」）を削除しない（2026-06-21 追加）**: 削除すると Hermes/Grok がセーラー服・ブレザー等の学校制服を「未成年＝拒否」と自己検閲する。モデルは全員成人の前提。
- **[Discord Bridge] `_COSPLAY_REPLACE` に `sailor uniform` エントリを復活させない（2026-06-21 削除）**: 制服解禁に伴い削除。復活すると `sailor uniform` が別の衣装に強制変換され制服生成が不能になる。
- **[Discord Bridge] `scene_type` は `generate_yahuoku` と `_make_yahuoku_wf` 両方に渡す** — どちらかだけでは機能しない。`_execute_tool` で `params.get('scene_type', 'solo')` を取得して渡す。
- **[Discord Bridge] `scene_type='solo'` 以外では PREFIX の「alone in frame」が外れる** — ソロ撮影には必ず solo を指定すること。solo 以外でソロ画像が必要な場合は costume_pool/pose_pool で単独被写体を明示する。
- **[Discord Bridge] `/ref` の `analyze_reference_image` は `asyncio.to_thread` 経由** — Anthropic SDK は同期なので必須。
- **[Discord Bridge] `_good_examples` はセッション揮発 + Drive 永続化（50 件ローテート）** — 無限増殖防止。`_LEARN_JSON_PATH` は `_init_learn_path()` で `OUTPUT_BASE + '/learned_examples.json'` にセット。`OUTPUT_BASE` が定義されていない場合は空文字列のまま（保存スキップ）。
- **[Discord Bridge] `/learn` は直近 5 件上限** — 1 コマンドで全履歴を保存させない。
- **[Discord Bridge] `_learn_inject` を `_CHAT_SYSTEM` 定数に永続追記しない** — chat_turn 内で動的に extra_system に追加する方式を維持（定数汚染防止）。
- **[Discord Bridge] `/distill` コマンドの蒸留知識は `_distilled_knowledge` dict + Drive 永続化（`distilled_knowledge.json`）**。injection 優先度: 蒸留知識 > 生の成功例 > extra_system の順（`_distill_inject` が `_learn_inject` より先）。
- **[Discord Bridge] `distill_learned_examples()` の Claude モデルは `claude-haiku-4-5-20251001`**（ANTHROPIC_API_KEY 利用・asyncio.to_thread 経由）。最小 5 件以上の成功例が必要。
- **[Discord Bridge] 蒸留後も `_good_examples` は削除しない** — 蒸留知識が更新されても元の生データは保持して次回蒸留時に使う。
- **[Discord Bridge] `PROMPT_TUNING` の `prefix_mode='lean'` を `'json'` に戻す前に A/B で確認する**: `'json'` は長い固定文（≈432 chars）でユーザー content を希釈する元の設計。`lean` のほうが追従が良い場合は `'lean'` を維持する。
- **[Discord Bridge] `_CHAT_SYSTEM` の【売れ筋ガイド】ブロックを削除しない**: おまかせ時の衣装・ポーズ・背景の引き出し。削除すると Hermes がランダムな平板な衣装/背景を生成しヤフオク売れ筋から外れる（2026-06-01 追加）。
- **[Discord Bridge] 日本国内で販売する画像は出品前に外部ツールで必ずモザイク処理する（2026-07-07 にノート内モザイク機能を撤去）**: 刑法175条によりわいせつ部位のモザイク（ガウスぼかし等）が必須。ノート内の自動モザイク（旧 `/bulk_mosaic` 等）は 2026-07-07 に完全撤去済み。現在は `/bulk_save` → `approved/` に**無加工のまま**保存し、出品前に手動確認のうえ**外部のモザイクツールで処理**する運用。ノート内にモザイク機能を復活させない（必要になったら独立した外部ツールとして設計する）。
- **[Discord Bridge 自動検品撤去記録（2026-07-21）] 自動検品（Auto QA / Claude Vision の衣類破綻チェック）をノートに復活させない**: base `synbai_discord_bridge.ipynb` と unified `synbai_discord_bridge_unified.ipynb` から Auto QA を**跡形なく撤去**した（両ノートで `_inspect_one_image` / `_inspect_batch` / `_run_qa` / `_reject_image` / `_QA_PROMPT` / `_QA_REJECT_TYPES` / `_QA_ALLOWED*` / `ENABLE_AUTO_QA` / `qa_concurrency` / `clothing_only` の grep = 0。パッチ `_patch_remove_auto_qa.py` + `_patch_remove_auto_qa_2.py`、`_gen_unified_bridge.py` 再生成で unified へ伝播）。撤去内容: cell1 の `ENABLE_AUTO_QA` フラグ・起動 print・`PIPELINE_CONFIG` の `qa_concurrency`/`rejected_subdir` キー、cell5 の `_QA_PROMPT`/`_QA_REJECT_TYPES`/`_QA_ALLOWED_DEFECT_TYPES`/`_QA_ALLOWED_CONFIDENCE` 定数と `_inspect_one_image`/`_inspect_batch`/`_reject_image`/`_run_qa` 関数、`_post_generation_pipeline` 内の QA ブロック（`if ENABLE_AUTO_QA and ANTHROPIC_API_KEY:` 〜 全滅時の reject 送信 return）。**守るべきこと**: ①Auto QA をノートに復活させない（生成画像の破綻チェックは**人間がスワイプレビューで左スワイプして弾く**運用に一本化）②**`_post_generation_pipeline` の関数名・存在を維持**（Krea2 が5箇所・/ref がアンカーで依存。QA ステップだけ除去し `survivors = flat` を残したので後段のスワイプレビュー/`_reply_results` は無変更で成立）③スワイプレビュー（`_start_review_session`/`_finalize_review`/`_REVIEW_HTML`/`_review_thumb`/ngrok/`REVIEW_PORT`/`ENABLE_SWIPE_REVIEW`）と保存（`_save_approved`/`_bulk_save`）は QA ではないので温存④`_bulk_save` の戻り値契約 `{ok_count, fail_count, saved_by_variant, errors, album}` を崩さない⑤`_QA_REJECT_KW` 等の文字列キーワード方式や `ENABLE_AUTO_QA=False` 分岐も復活させない（フラグごと削除済み）⑥`_VISION_MODEL` は構図抽出/`/ref` 用で不変。**Colab/RunPod 実機未検証**（撤去は机上のみ・grep/compile 検証済み）。
- **[Discord Bridge 保存] `_save_approved`/`_bulk_save` は `copy2`（原本を残す）**: 合格画像は元の `outputs/{date}/` からコピーして `approved/` へ保存し原本を残す（move しない）。
- **[Discord Bridge レビュー] 画像は `_review_thumb` でローカル `/content/review_cache/` の JPEG（長辺 1080px）に変換して配信する**: Drive FUSE 上の生 PNG（1〜4MB）を直接配信すると遅い。`_h_img` の `Cache-Control: max-age=3600`（sid 単位で不変）と SPA の 3 枚先読みも維持。- **[Discord Bridge レビュー] `/finalize` は background task（`_finalize_review_safe`）で実行する**: `_h_finalize` で `await _finalize_review` を直接待つと、合格多数枚（最大 50）の保存＋出品タイトル生成でトンネル/ブラウザのリクエストタイムアウトを超え SPA がエラー表示になる。`sess['finalizing']` ガード + `asyncio.create_task` で即応答し、完了は Discord サマリで通知する設計を維持。
- **[Discord Bridge] 生成完了後の投稿は必ず `_post_generation_pipeline` を経由する**: `_execute_tool` の generate_yahuoku と `/ref`、Krea2 生成は `_reply_results` を直接呼ばず `_post_generation_pipeline` に通す（スワイプレビュー or フォールバックの単一チョークポイント）。新しい生成経路を足す場合も同様にパイプライン経由にする。
- **コード・設定・ワークフローを変更したら必ず CLAUDE.md を同時更新する**: 「実装する際は CLAUDE.md も同時に更新する」はすべての変更に適用される。セル構造・ノード構成・CUSTOM_NODES・既知の制約・してはいけないことなど、変更内容に応じた節を追記・修正する。
- **変更・修正・追加するたびに全体のエラー/バグを検査し予想される現象を考えてから実施する**: 単発の変更でも (1) 影響範囲の洗い出し、(2) edge case（特殊文字・アポストロフィ・改行・空文字列・Unicode 等）の予想、(3) 既存セル/スクリプトとの相互作用、(4) Colab 実行時の挙動、(5) 同期対象ファイル間の整合性、を必ず確認する。例: `YAHUOKU2_WORKFLOW` を更新する際は「wildcard_text に Python 文字列を壊す文字が含まれていないか」「yahuoku2.json と setup.ipynb 埋め込みの両方で同じ JSON か」「セル4 の他のセクションを破壊していないか」を毎回チェックする。対症療法的な部分修正で先に進めず、根本原因を追って恒久対策を入れる。
- **[Discord Bridge セッション永続化] `_mark_session_dirty()` 呼び出し（計 14 箇所）を削除しない（2026-06-21）**: 状態変更を行うミューテーション関数（`_register_image` / `_toggle_selection` / `_set_tuning` / `chat_turn` 完了 / cell7 のスラッシュコマンドハンドラ 7 個）の直後にある `_mark_session_dirty()` を消すと、その変更が Drive に保存されずランタイム切断時に失われる。新しいミューテーション関数を追加した場合も `_mark_session_dirty()` を呼ぶこと。
- **[Discord Bridge セッション永続化] `finally` ブロックの `_save_session_state_sync()` 同期保存を削除しない**: bot 終了時（Stop ボタン / Colab 切断 / 例外）の最終保存。これが無いと最後の 10 秒間のデバウンス未書き込み分が消える。`_session_saver_task.cancel()` → `_save_session_state_sync()` の順序を崩さない（cancel しないと saver がキャンセル済みファイルを上書きする可能性）。
- **[Discord Bridge セッション永続化] `_save_session_state_sync` の原子書き込み（`.tmp` → `os.replace`）を `open(path, 'w')` 直書きに戻さない**: 書き込み中のクラッシュで JSON が壊れる。`os.replace` は Linux/Colab でアトミック（途中状態が見えない）。
- **[Discord Bridge セッション永続化] `_load_session_state` のバリデーション（ファイル存在チェック / `AVAILABLE_CKPTS` 照合 / `_TUNE_RANGE` キー検証）を外さない**: 前セッションで存在したモデルや画像が削除されている場合にバリデーション無しで復元すると `/prompt` 400 や `FileNotFoundError` になる。破損 JSON の `.corrupt` リネームも外さない（無限エラーループ防止）。
- **[Discord Bridge セッション永続化] `_session_saver_loop` の 10 秒デバウンスを 1 秒未満に縮めない**: Drive FUSE 書き込みは 0.5〜2 秒かかる。高頻度書き込みは Drive I/O を圧迫して生成速度に影響する。逆に 60 秒以上に延ばすと切断時のデータ損失が大きくなる。
- **[Discord Bridge セッション永続化] `session_state.json` に `_review_sessions` / `_img_desc_cache` / `_recent_image_by_channel` / ランタイムオブジェクト（YOLO モデル / LLM クライアント / サブエージェント）を保存しない**: これらはシリアライズ不可能（バイト列・プロセスハンドル・asyncio オブジェクト）または ngrok URL/token がセッション跨ぎで無効になるため。

---

- **[Hybrid Video] Hybrid ノート（`synbai_video_hybrid_setup.ipynb` / `synbai_discord_bridge_hybrid_video.ipynb`）を復活させない（2026-06-11 削除済み・ファイル不在）**: ここにあった禁止事項 27 件は**すべて Hakase 側のエントリに移植済み**なのでそちらを守る。系譜として要点だけ残す＝①`/prompt` 400 の多層防御（孤立ローダー物理削除 → convert 前 preflight → convert 後 `_repair_and_assert_api`〔dangling 張替え・GLSL 迂回・scheduler 矯正〕→ 400 ボディ surface → `dry_run_*()`）を弱めない ②`unipc` は sampler で scheduler ではない（`simple` 固定）③single-graph を 2 ジョブに戻さない ④WF→API 変換を経ずに UI グラフを `/prompt` に投げない ⑤入力画像の効き（IC guide 強度）を Wan ガイド経路切替と再結合しない ⑥会話の 1 ターン 1 生成ガード・`media_inj` の実測注入・Claude 補助の graceful degrade を外さない。**LTX2.3 22B の bf16（~42GB）は A100 40GB に載らない**＝高品質経路は Q8_0 GGUF + gemma fp8。
- **[Hakase] `synbai_ltx_hakase_setup.ipynb` はノート直編集せず `_gen_hakase_setup.py` を編集して再生成する**: `_gen_yahuoku3.py` と同じジェネレータ方式。再生成後は `ast.parse` + `json.load` の二重確認（スクリプト末尾に実装済み）が通ることを確認する。
- **[Hakase] ノードは `CUSTOM_NODES`(17 repo) 明示 git-clone、モデルは `MODELS`/`VLM_MODELS` 事前 `hf_hub_download`。Manager 手押し「Install Missing」頼みに戻さない**: 2026-06-11 に A100 実機で不足17パック+不明2+不足モデル12 で破綻したため明示方式に改訂。他 setup ノートと同じ堅牢設計。cell4 の per-pack OK/FAIL サマリ・cell5 の presence チェックを残す。
- **[Hakase] モデル dest はローダー widget の正確な相対パスに置く（clean path に直さない）**: 参考WF のローダー widget が `split_files/diffusion_models/...`（OmniNFT は `loras/...`）プレフィックス付きのため、`models/diffusion_models/split_files/diffusion_models/file`・`models/loras/loras/...` のように**二重ネストでも widget 文字列どおり**に配置する。clean path に置くとローダーが「missing」表示になる。`MODELS[].dest` を勝手に短縮しない。
- **[Hakase] Wan 2.2 high/low は NSFW(非検閲)に差し替え済み（`WAN_NSFW_REMIX=True` 既定）**: `FX-FeiHou/wan2.2-Remix` の i2v fp8 v3.0(high/low 別ファイル) を `models/diffusion_models/Wan2.2_Remix_NSFW_i2v_14b_{high,low}_lighting_fp8_e4m3fn_v3.0.safetensors` に置き、cell4 が WF の UNETLoader(847=high/846=low) widget を Remix 名に書換（`MODELS[].wf_replace`/`wf_to` で駆動、実WFで2箇所一致を確認済み）。**Remix は lightning 込み**＝WF の lightx2v 4step LoRA(850/851) と二重適用になり得る→過加速/破綻時は LoRA strength を下げる。公式検閲版に戻すなら `WAN_NSFW_REMIX=False`（MODELS が公式 split_files パスに戻り、widget 書換も無効化）。GGUF NSFW や AllInOne 単一統合ファイルは二段(high/low)UNETLoader 構成に合わないので使わない（LoRA 方式は「差し替え」ではないので別物）。
- **[Hakase] VLM `chat_handler` を WF パッチで `Qwen2.5-VL` に書き換える（`VLM_CHAT_HANDLER`）**: 参考WF は `llama_cpp_model_loader` の chat_handler に `'Qwen3.5'` を指定するが、導入版 `lihaoyun6/ComfyUI-llama-cpp_vlm` の選択肢は `Qwen2.5-VL` までで ComfyUI が `Value not in list` エラーを出す（Qwen3.x-VL は Qwen2.5-VL と同じ VL フォーマット系＝互換）。cell4 の WF パッチが **top-level(7858/7905) + subgraph "VLM Prompt"(7621) の全3ノード** の widget[2] を `Qwen2.5-VL` に書換（実WFで3箇所確認）。**WF パッチは top-level だけでなく `definitions.subgraphs[].nodes` も走査する**（VLM ノードは subgraph 内にもある）。これを top-level のみに戻さない。
- **[Hakase] ★repo（実機解決済み）を勝手に差し替えない**: `10Eros_v1-fp8mixed_learned`=`TenStrip/LTX2.3-10Eros`(29GB checkpoint)、`ltx-2.3-22b-distilled-lora-fro90_ceil72`=`TenStrip/LTX2.3_Distilled_Lora_1.1_Experiments`(Lightricks には無い)、VLM 35B=`LuffyTheFox/Qwen3.6-35B-A3B-Uncensored-Wasserstein-GGUF`(`IQ4_NL.gguf`+`mmproj-...f16.gguf`)、**VLM 9B=`unsloth/Qwen3.5-9B-GGUF`(`Qwen3.5-9B-Q8_0.gguf`+`mmproj-BF16.gguf`)**→全て`models/LLM/`。`llama-cpp_vllm` の GGUF 参照フォルダは `models/LLM`。**9B も必須**（node 7621 が参照、欠けると「不足モデル」が残る）。`INSTALL_VLM`(旧 INSTALL_VLM_35B) で VLM 全 4 ファイルの DL を gate。
- **[Hakase] Hakase は探索ノート＝既存 hybrid bridge を置き換えない**: hybrid bridge（再現 single-graph）の active path（`generate_hybrid_video → _run_single_graph_hybrid`）はそのまま維持。Hakase で本家 WF の動作・lipsync 配線を確認した上で、必要な知見だけを bridge に反映する。Hakase を bridge に統合する指示が出るまで bridge のコードを Hakase 由来で書き換えない。
- **[Hakase] Drive/ComfyUI は専用ツリー**: Drive=`synbai/ltx_hakase/`、ComfyUI=`/content/synbai_ltx_hakase/ComfyUI`、ログ=`/content/comfyui_hakase.log`。他ノート（video_hybrid 等）のディレクトリ・bundle を共有しない。8188 ポート排他。
- **[Hakase] `llama-cpp_vllm`（VLM）が動かなくても LTX/Wan 検証を止めない**: `llama-cpp-python` の CUDA ビルド失敗時は VLM Prompt サブグラフを bypass して手書きプロンプトで先に進める。VLM は「プロンプト自動生成」補助であり LTX/Wan 生成の必須ではない。
- **[Hakase] localhost.run URL regex は `https://[a-z0-9-]+\.lhr\.life` を維持**: 他ノートと同じく welcome バナーの `admin.localhost.run` 等を誤マッチしないため広げない。`--enable-cors-header "*"` を外さない（remote から 403 になる）。
### Krea2 顔 LoRA 学習ノート (`synbai_krea2_lora_train_setup.ipynb`)

Krea2 用の顔 LoRA を **kohya-ss/musubi-tuner** で学習するセットアップノート。Civitai は Krea2 のオンライン学習に未対応のため、ローカル学習が必要。**生成は `_gen_krea2_lora_train.py`（真実のソース）→ ノートを直接編集せずスクリプトを編集して再生成する。**

**ai-toolkit から musubi-tuner へ切替（2026-06-29、根本原因）**: 当初 ai-toolkit + `is_flux: true` で実装したが、**Krea2 は Flux ではなく Qwen-Image アーキテクチャ**（Qwen3-VL テキストエンコーダ + Qwen Image VAE、VAE/latent 正規化は Qwen-Image と同一）。`FluxTransformer2DModel.from_single_file()` では state dict キーが一致せず**構造的に絶対読めず**、cell 6 の diffusers 変換が毎回 exit 1 で失敗していた。musubi-tuner は Krea2 専用スクリプト `krea2_train_network.py`（`networks.lora_krea2`）を持ち、**単一 safetensors を diffusers 変換なしで直接**学習する。出典: [musubi krea2.md](https://github.com/kohya-ss/musubi-tuner/blob/main/docs/krea2.md)。

| 要素 | 採用 |
|---|---|
| 実行環境 | Google Colab **A100 推奨**（40GB VRAM、RAW 12B DiT + fp8 学習） |
| 学習フレームワーク | **kohya-ss/musubi-tuner**（`krea2_train_network.py` / `networks.lora_krea2`、`MUSUBI_COMMIT="HEAD"` で krea2 experimental サポート取得） |
| ベースモデル | **Krea2 RAW**（`krea/Krea-2-Raw` の `raw.safetensors` ~24GB bf16、cell5 で Drive にDL）。公式が「RAW で学習→Turbo に適用」を推奨。Turbo fp8 は使わない |
| テキストエンコーダ | **bf16 必須** `qwen3vl_4b_bf16.safetensors`（`Comfy-Org/Qwen3-VL` を cell5 で Drive にDL ~8GB）。ComfyUI の fp8_scaled は musubi のローダーで読めず exit 1 になるため流用不可 |
| VAE | 統合 Bridge の既存 `qwen_image_vae.safetensors` を流用（DL/コピー不要） |
| 学習方式 | `accelerate launch krea2_train_network.py --network_module networks.lora_krea2 --fp8_base --fp8_scaled`（ペア必須・実効 ~12.5GB）`--timestep_sampling sigmoid`（**既定、HARUKI 2026-07-05 レシピ**。cell1 `TIMESTEP_SAMPLING="shift"` に戻すと旧挙動＝`--discrete_flow_shift 2.5`。shift 系（shift/krea2_shift/flux_shift）選択時のみ `--discrete_flow_shift` を付与し、sigmoid には渡さない） |
| Optimizer | **Automagic V3 既定**（HARUKI 2026-07-05 確定レシピで V2 から変更。cell1 `OPTIMIZER="automagic3"`）: ostris/ai-toolkit の `Automagic3`（torch のみ依存・pin commit `55ce6570f2e45f16cc5f5ade256e5537bfac53f3`＝2026-06-12 "Stable in my testing"）を cell3 が `{MUSUBI_DIR}/src/musubi_tuner/automagic3.py` に vendoring → `--optimizer_type musubi_tuner.automagic3.Automagic3 --max_grad_norm 0 --learning_rate 1e-4`（**`--optimizer_args` は渡さない＝V3 に lr_bump/min_lr/max_lr は存在しない（渡すと TypeError）**。グループ単位の適応 LR・backward-fused hook 方式＝grad clip は no-op なので 0、grad accum は 1 固定、進捗バーの lr 表示は実 LR を反映しない）。`OPTIMIZER="automagic2"`（旧既定、pin `f63221e`・lr_bump 系 args あり）/`"adamw8bit"` に切替可。DL 失敗/ファイル欠落時は adamw8bit に自動フォールバック |
| LoRA | rank=32（network_dim=alpha=32）。**`TARGET_STEPS=3000`（HARUKI 2026-07-05: 3000 で回し**最適 ckpt は 2000〜2750 の間**）を `--max_train_steps` で直接指定**。保存は `--save_every_n_steps 250`（`SAVE_EVERY_STEPS`、HARUKI の Save Every 250）+ `--save_last_n_steps_state`（巨大な state dir は最新付近のみ保持、LoRA 本体 ckpt 12 個は全部残る）。**best 選別フロー: cell8 比較生成（同一プロンプト・同一 seed で step 別）→ cell1 `EXPORT_STEP` に記入 → cell7 のみ再実行** |
| 事前キャッシュ | cell5 で TE 出力 + latents をディスクキャッシュ（`krea2_cache_text_encoder_outputs.py` / `krea2_cache_latents.py`）→ 学習は純粋 DiT forward/backward |
| キャプション | Claude Haiku Vision 自動（`CAPTION_MODE='claude'`）or 手動テンプレ。dataset_config.toml で `caption_extension=".txt"` |
| チェックポイント | `--save_state` で `{OUTPUT_DIR}/*-state` 保存、Colab 切断後は cell6 再実行で `--resume {最新-state}` 自動付与 |
| 出力先 | `synbai/krea2_lora_train/output/` → エクスポート先 `synbai/unified_bridge/loras/krea2/` |
| Drive ツリー | `synbai/krea2_lora_train/`（dataset/dataset_processed/output/models_cache/dataset_config.toml） |

| # | 種類 | 役割 |
|---|---|---|
| 0 | Markdown | タイトル・「なぜ musubi-tuner か」（Qwen-Image アーキ）・前提条件・必要モデル表・画像準備ガイド・実行手順 |
| 1 | Code | **設定**: `DRIVE_KIND` / `PROJECT_DIR="SYNBAI_ComfyUI"`（Z-Image Turbo と共有）/ `COMFY_PORT=8188` / **`REVIEW_PORT=8189`** / Discord・LLM Secrets 読み込み |
| 2 | Code | GPU 確認（VRAM ベース）+ Drive マウント + ディレクトリ作成 + **TE/VAE を統合 Bridge から検出**（`_find_model` で primary→models_cache 走査）+ RAW DiT 有無チェック + 画像数レポート |
| 3 | Code | **musubi-tuner clone（`--recursive`、`MUSUBI_COMMIT`）+ krea2 サポート存在 assert + `pip install -e .`（musubi の pin: transformers==4.57.6 等）+ `anthropic` 追加 + `lycoris-lora==2.2.0.post3` を `--no-deps` 固定（3.x は kohya 削除で import 不可）+ `numpy<2` 固定（Colab の 1.x コンパイル済み scipy/sklearn と整合）+ accelerate デフォルト設定 + import スモークテスト（numpy/scipy/sklearn/transformers/lycoris.kohya/krea2_train_network を fast-fail で検証）** + CUDA 確認 |
| 4 | Code | **データ準備**: 画像リサイズ（長辺 RESOLUTION px, PNG）+ キャプション生成（Claude Haiku 自動 or 手動、トリガーワード先頭付与）+ **`dataset_config.toml` 生成**（`[general]` resolution/caption_extension/enable_bucket + `[[datasets]]` image_directory/num_repeats） |
| 5 | Code | **RAW DiT（`krea/Krea-2-Raw/raw.safetensors`）+ bf16 TE（`Comfy-Org/Qwen3-VL/qwen3vl_4b_bf16.safetensors`）を `hf_hub_download`→Drive cache** + `krea2_cache_text_encoder_outputs.py`（TE 出力キャッシュ）+ `krea2_cache_latents.py`（latents キャッシュ）。`_run_step` がサブプロセス stderr を表示してから raise（原因隠蔽防止） |
| 6 | Code | **学習実行**: 既存 `*-state` 検出で自動 resume → `accelerate launch krea2_train_network.py`（`--dit RAW --vae --dataset_config --fp8_base --fp8_scaled --network_module networks.lora_krea2 --network_dim/alpha=RANK **--max_train_steps TARGET_STEPS** --timestep_sampling {TIMESTEP_SAMPLING}（shift 系のみ --discrete_flow_shift 付与）**--save_every_n_steps SAVE_EVERY_STEPS --save_last_n_steps_state** --save_state`）。Popen ライブ表示 + 失敗時 stderr 末尾を必ず出す |
| 7 | Code | **エクスポート**: 最新 `{OUTPUT_NAME}*.safetensors`（-state 除外）検出 → key prefix 検証（musubi/kohya `lora_unet`/`lora_krea2`/`.lora_down.`）→ `.lora_down.weight` shape から実 rank 検証 → 既存メタ保持しつつ `ss_base_model_version=krea2`/`ss_network_module=networks.lora_krea2` 注入 → **`{TRIGGER}_krea2_rank{RANK}_s{TARGET_STEPS}_{YYMMDD_HHMMSS}.safetensors` にリネーム（step + タイムスタンプで毎回ユニーク＝同 TARGET_STEPS の再学習でも同名上書きにならず、Bridge の "同名 skip" 回避。トリガーワードは `TRIGGER_WORD` のまま不変）** → `synbai/unified_bridge/loras/krea2/`（=`USER_LORA_DIR/krea2`、Bridge cell2 が `ComfyUI/models/loras/krea2/` へコピーする staging）にコピー → `LAST_EXPORT_NAME`/`LAST_EXPORT_PATH` を globals に残す（cell8 が拾う）→ `LORA_TRIGGERS` 追記案。**ckpt 選択は `EXPORT_STEP`**（0=最終、N=`-step{N:08d}` を選択・無ければ候補一覧 print + raise）。**エクスポート名の `s{...}` は実 step**（step ckpt はファイル名から抽出、最終は TARGET_STEPS。`ss_max_train_steps` メタも実 step） |
| 8 | Code | **テスト画像生成**（任意）: 学習中はサンプル生成を無効にしているため、学習済み LoRA を `krea2_generate_image.py` で数枚生成して似具合を確認。テスト対象 LoRA は cell7 が残す `LAST_EXPORT_PATH` を最優先、無ければ `DEPLOY_DIR`/`OUTPUT_DIR` から **更新時刻が最新**のものを `max(key=os.path.getmtime)` で選ぶ（タイムスタンプ名のため名前固定検索はしない）。`TEST_BASE`（`raw`=学習と同土台28step・確実／`turbo`=8step・実運用同条件）/ `TEST_LORA_MULT`(0.8) / `TEST_PROMPTS`（`kira_krea2` トリガー入り）→ `output/test_samples/` に保存。`--lora_weight`+`--lora_multiplier`、RAW は `--fp8_scaled`、Turbo は doc 準拠で `--mu 1.15`・fp8 flag 無し。stderr surface 付き。**比較モード `TEST_COMPARE=True`（既定）**: `TEST_COMPARE_MIN_STEP`(1750) 以上の step ckpt + 最終を同一プロンプト・同一 seed で各 1 枚生成し `test_samples/compare_{stamp}/` へ＝HARUKI「最適は 2000〜2750」の目視選別用。best を cell1 `EXPORT_STEP` に記入して cell7 を再実行する |

**Krea2 LoRA 学習の注意点:**
- **ComfyUI を起動しない**: 8188 ポートは使わない。他ノートと同時実行可能（GPU 共有）
- **Krea2 は Qwen-Image アーキ。`is_flux`/`FluxTransformer2DModel`/diffusers 変換に戻さない**: 構造的に読めず必ず失敗する。musubi `networks.lora_krea2` が唯一の正しい経路
- **ベースは Krea2 RAW（Turbo fp8 ではない）**: musubi 公式が「RAW で学習→Turbo に適用」を推奨。`krea/Krea-2-Raw/raw.safetensors` を cell5 でDL（gated なら HF_TOKEN + ライセンス同意）
- **TE/VAE は統合 Bridge 共有**: `qwen3vl_4b_fp8_scaled.safetensors` / `qwen_image_vae.safetensors` を参照（コピーしない）
- **`--fp8_base --fp8_scaled` はペア必須**: plain fp8 は musubi に拒否される。RAW 12B を ~12.5GB に圧縮して A100 で学習
- **Z-Image/Lumina2 LoRA とは非互換**: Krea2 用に学習した LoRA は Z-Image では使えない（逆も同様）
- **A100 推奨**: RAW 12B + fp8 で rank=32 学習。L4(24GB) は厳しく rank≤16 + epoch 減で要検証。T4 は不可
- **キャプションは自然言語**: Krea2 の text encoder（Qwen3-VL）は自然文で最適（タグ列挙より）
- **HARUKI 2026-07-05 確定レシピ準拠**（出典 https://x.com/ai_haruki3/status/2073542073735959027 ）: 25 枚前後 / Krea 2 Raw / automagic3 / Timestep=Sigmoid / Steps 3000（**最適は 2000〜2750 の中間 ckpt**）/ Save Every 250 / **Resolutions 1024 のみ（本人強調）** / Batch 1 / LR 1e-4 / rank 32。RTX5090 で ~3h → A100 目安 3〜5h。**返信の「Resolutions 256 のみ×800 step でも良結果」報告は HARUKI 本人がテスト中＝未採用**。caption dropout 0.05（AI Toolkit 設定）は musubi の dataset toml が dropout キー非対応のため見送り（スキーマ確認済み）
- **Colab / RunPod 両対応（2026-07-07 Phase 2）**: cell1 の `_secret()` は canonical `COMPAT_SECRETS`（`_compat_block.py`）に統一（IS_COLAB 判定 + secrets.env フォールバック、呼び出し側は 1 引数呼び出しのまま変更不要）。cell2 の `drive.mount(...)` は canonical `COMPAT_DRIVE` に置換（RunPod は `/content` を `RUNPOD_PERSIST_ROOT`(既定 `/workspace`) 配下へ symlink + rclone で Google Drive を橋渡し）。本ノート固有の重量物 pull/push（models_cache=RAW DiT/TE ~32GB は cell2 で `--ignore-existing` pull、output/=学習 state は cell2 で `--update` pull・cell6 学習開始前に 60 秒間隔の push デーモン、cell7 のエクスポート先 `loras/krea2/` へは配置後に単発 push）を `if not IS_COLAB:` ガード付きで追加。Colab 経路（IS_COLAB=True）は従来と 1 バイトも挙動が変わらない。
- **実機未検証（2026-06-29 初版 / 2026-07-05 レシピ改訂 / 2026-07-07 Colab-RunPod 互換化とも）**: Colab A100 で cell1→8 の動作確認待ち。RunPod 経路も未検証（`rclone config` で `gdrive` remote 設定 + `RCLONE_REMOTE`/`RUNPOD_PERSIST_ROOT` 環境変数が前提）。`MUSUBI_COMMIT="HEAD"` は krea2 成功確認後にハッシュへピン

### スマホ撮り（krea2_phone）と「AI 感」の切り分け（2026-10-04〜05・実測）

**きっかけ**: ユーザーが実物の自撮り写真を見せて「この画質の LoRA はあるか」→「画質を荒くしてスマホで撮った感じに」→（適用後）「AI 感が強い」。この 3 段で、**別々の原因を切り分けられた**。

**原因は 2 つあり、効く手が違う**。ここを混同しないこと:

| 症状 | 原因 | 効く手 |
|---|---|---|
| 画が「作品写真」っぽい（きれいすぎる・硬い） | **2-pass リファイン**が 1.5x で描き直している | `krea2_phone`（2-pass OFF ＋ 後処理で劣化） |
| **AI 感**（顔が整いすぎ・肌が均一） | モデルの描く顔そのもの | **RealisticSnapshot LoRA**。後処理では直らない |

**`krea2_phone`（既定 ON・2026-10-04）**: `krea2_core` の tune キー。1 で
①2-pass OFF ②FaceDetailer の denoise を 0.25 に抑える（完全 OFF だと引きの絵で顔が壊れるので残す）
③生成後に `_krea2_phone_degrade` で **縮小 → センサーノイズ（輝度+色）→ JPEG 圧縮 → 戻す**。
ノブは `krea2_phone_scale`(0.6) / `krea2_phone_noise`(4.0) / `krea2_phone_jpeg`(70)。`krea2_phone 0` で従来に戻る。
**副産物として 1 枚 19.6 秒 → 3.5 秒（5.6 倍）**。2-pass が時間の大半を食っていた。

**★ 後処理は PNG の埋め込みワークフローを引き継ぐこと**: 再保存で tEXt チャンクが消えると、このプロジェクトが毎回使っている「生成済み PNG から実 WF を読んで切り分ける」手が失われる。`prompt` / `workflow` / `parameters` を `PngInfo` で引き継ぎ、劣化パラメータを `krea2_phone` チャンクに残す。

**★ AI 感の本体は LoRA（2026-10-05 実測・同一 seed の A/B）**:
- A LoRA なし ＝ 整いすぎた顔・均一な肌（ユーザーが「AI 感が強い」と言った状態）
- B **`RealisticSnapshotKrea2` 0.8 のみ → 激変**。顔が普通の人になり、レンズにフラッシュが反射し、姿勢の不自然さも抜けた
- C B＋生々しさ句（非対称・肌ムラ・クマ・後れ毛）→ さらにリアルだが**顔が未成年に見える**
- D C＋`krea2_youth 0`（年齢アンカー OFF）→ 若さは改善せず、歯止めだけ無くなる

**[スマホ撮り] してはいけないこと**: ①**`krea2_phone` を「AI 感」の対策だと思わない**（表面の処理。顔の造作には届かない）②**後処理で埋め込み WF を消さない**（診断の一次資料）③**生々しさ句の `plain everyday face` / `unremarkable features` / `no makeup retouching` をそのまま使わない** — 「素朴＝幼い」方向に強く引っ張り、**アダルト用途で未成年に見える出力になる**（実測）。使うなら年齢アンカーを 25〜27 に上げ、肌のムラ・クマ・後れ毛だけに絞る④**年齢アンカー（`krea2_youth`）を外さない** — D で確認したとおり外しても若さは改善せず、歯止めだけ消える⑤`_build_krea2_wf` 内のフォールバックは `KREA2_DEFAULTS` を読む（経路で既定が食い違うと「サーバー経由では効くのに直接呼び出しでは効かない」になる。一度踏んだ）。

**定数表の LoRA パスが全滅していた（2026-10-05・同時に発見）**: `_KREA2_QUALITY_LORAS` / `_KREA2_NSFW_LORAS` の 5 本すべてが `krea2/xxx.safetensors` のままで、実ファイルは 2026-09-01 のカテゴリ整理で `krea2/{quality,nsfw,pose}/` へ移っていた。strength>0 でも `os.path.exists` が False になり**無通知スキップ**。品質系 3 本だけでなく、**NSFW 系の `krea2_nud3`（ヌード強化）と `k2-herpov-v2`（POV）も scene_type ゲートが開いても一度も乗っていなかった**。チャンネルのスタックにある自己修復 `_lora_fix_path`（basename で引き直す）を定数表にも通す `_krea2_lora_path` を新設して解決。**次にフォルダを組み替えても追従する**ので、定数の文字列を手で書き換える運用に戻さない。

### ショットパック＝画角 × 画質のセット（`krea2_shot_pack`・2026-10-06）

**きっかけ**: ユーザーが実物の自撮り 4 枚を見せて「この画角と画質をパッケージにして」。
4 枚の共通項は **4:5 / 試着室か洗面所（白い壁・白い扉・床が少しだけ）/ 天井光のフラットな当たりで白い生地が軽く白飛び / ボケ皆無の全面ピント / わずかな手ブレとノイズ**、そして何より
**「同じ服のまま、体の部位を順に撮った 1 セッションの連作」**だったこと。

**分担（ここが設計の肝）**:

| 半分 | どこで決めるか | 理由 |
|---|---|---|
| **画質** | コードで強制（`_krea2_apply_shot_pack` が tuning を上書き） | 決定論的にしたい |
| **画角** | 会話エンジンの system へ runtime 注入して LLM に書かせる | ①静的 system は予算 29,500 字が埋まっている ②**コードで画角句をプロンプトに前置すると 2026-08-18 のカメラ機械注入と同じ事故になる**（ユーザー本文を機械テキストで挟んで全生成が同じ構図になった） |

**`krea2_shot_pack`（`_TUNE_RANGE` (0,1)・既定 0）**: 1 で `_KREA2_SHOT_PACKS[1]`（`fitroom`＝試着室スナップ）。
画質は `krea2_phone=1` / `scale 0.72` / `noise 3.0` / `jpeg 80` / `photoreal_style=1`（FLAT）。
**既定（0.6 / 4 / 70）より荒さを戻している**のは、参照 4 枚が「いいスマホで撮った」程度の解像感だったから。
注入は 4 ショット（胸元見下ろし / 腰尻の寄り / 腰尻の引き / 煽り顔）＋場所＋画質の英語句＋
**「1 セット＝衣装・髪型・場所を全件で固定し画角だけ変える（このターンは多様化より優先）」**。
整数キーなので `/tune` 相当（`PUT /v1/krea2/tuning`）で切り替わり、**アプリの設定画面にも自動で出る**
（`ImageSettingsScreen` が `range` の全キーを動的に描く＝アプリ改修もビルドも不要。実測 42 本目）。

**実機 A/B（2026-10-06・同一 seed・同一プロンプト）**: pack=0 → `scale=0.6 noise=4 jpeg=70`、
pack=1 → `scale=0.72 noise=3 jpeg=80` / `shot_pack=fitroom`、**md5 が別**（＝入力を変えたら出力が変わる）。
両方とも KSampler 1 個（2-pass OFF）・FaceDetailer denoise 0.25・1024×1280・埋め込み WF 13 ノード健在。
**正直に書くと、既定が既に `krea2_phone=1` / `photoreal_style=1` なので画質側の差は「荒さを少し戻す」だけ。
パックの主役は画角と連作縛りで、ここが丸ごと欠けていた。**

**[ショットパック] してはいけないこと**: ①**画角をコードでプロンプトへ前置しない**（注入は会話エンジンの system まで。`generate_krea2_discord` 側に `_krea2_shot_pack_inject` を呼ぶ経路が無いことを `t_camera` D1 が検査する）②**`_krea2_apply_shot_pack` は WF 構築と後処理の両方に通す**（片方だけだと「2-pass は切れたのに劣化が掛からない」＝経路で既定が食い違う。`krea2_phone` で一度踏んだのと同じ形）③**`_build_krea2_wf` では phone ブロックより前に置く**（ここで `krea2_phone=1` を立ててから phone 側が 2-pass を切る）④**既定を 1 にしない**（全チャンネルの絵が一斉に変わる。`krea2_photoreal_style` と同じ理由）⑤**AI 感は依然 LoRA でしか消えない** — パックは画角と表面の処理で、顔の造作には届かない。`RealisticSnapshotKrea2` 0.8 を `/lora` で積むこと（既定 LoRA 全廃の原則があるので自動では積まない）。

**テストの名前空間（`_tests/t_camera.py`）**: `build_ns` に `_KREA2_SHOT_PACKS` / `_krea2_shot_pack` / `_krea2_apply_shot_pack` を**本物のまま**入れてある（素通しスタブにしない）。`KREA2_DEFAULTS` が空 dict なのでパックは 0 扱いになり、**「パック未使用時に OLD と byte 一致」を実装そのもので確かめられる**。
将来パックの既定を 1 にしたら G3 が赤くなるのが正しい挙動。

### ヤフオク撤退 → SNS 裏垢運用への切り替え（2026-09-23・ユーザー指示）

**なぜ**: ユーザーが「ヤフオク販売から撤退して SNS の裏垢女子運用の画像や動画生成に使いたい」と方針転換。
ヤフオク（印刷ポスター）と SNS フィードでは最適解が違う。**投稿先は X 主・Instagram も**。

**いちばん効いた発見**: 「自撮り」がシステム全体に **1 語も無かった**（`自撮り`/`selfie`/`mirror` の出現 0）。
構図の指針は全部グラビア視点（全身／ローアングル／真上／クローズ）で、裏垢の顔である
「鏡越し」「腕伸ばし」「寝転び俯瞰」が存在しなかった。ここが最大のギャップだった。

**変えたもの**

| # | 旧（ヤフオク） | 新（SNS） | 理由 |
|---|---|---|---|
| 1 | 画像 1024×1536（2:3） | **1024×1280（4:5）** | X / Instagram のフィードは縦 4:5 が上限。2:3 は上下が切れる |
| 2 | 行為シーン 1536×1024（横） | **1024×1024（1:1）** | 2 体を収める幅は要るが、横長は縦フィードで切れる |
| 3 | 動画 1344×768（16:9） | **768×1344（9:16）** | `H3_DEFAULT_RES` を新設し、既定はそこ 1 箇所で変える |
| 4 | 写真品質 `krea2_photoreal_style` 既定 0（プロ単焦点） | **既定 1（FLAT＝スマホ寄り）** | `shot on a fast prime lens, shallow depth of field` は作品写真の指定。裏垢はスマホ・フラッシュ・パンフォーカス |
| 5 | 【売れ筋ガイド】＝ポスター映えカタログ 40 衣装 | **【SNS 運用ガイド】＋【自撮り構図】節を新設** | 価値は「同じ人物の日常が連続して見えること」。1 枚で映えるコスチュームは主役ではない |
| 6 | （無し） | **`krea2_sfw`（0=X / 1=Instagram）** | IG は性的な露骨さを禁じている。1 で行為シーンを solo に落とし、着衣を肯定形で指定する |
| 7 | `approved/{出品タイトル}/` ／ `ab_orientation/` | **`{投稿セット名}` に改称／ab_orientation は退避** | 出品単位の名残。A/B 実験は用済み |

**予算の扱い（重要）**: 自撮り節を足すと static が予算（29,500 字）を超えた。CLAUDE.md の規律どおり**上限は上げず system を削って捻出**した — ポスター専用の衣装 16 件（弓道着/巫女/CA/婦人警官/新体操/居酒屋店員 等）、ポスター専用ポーズ（全身立ち/S字立ち/見上げ全身）、【職業制服の日本仕様】621 字を原則 1 行に圧縮。結果 **29,265 / 29,500**。
※途中で「【ユーザー指定属性の絶対維持】が 2 つある＝重複」と見立てたが、確認したら 2 つ目はカメラ節の続き（節の分割の誤検出）で**重複ではなかった**。消さずに済んだ。

**そのまま活きるもの（消さない）**: AI っぽさの排除（毛穴・センサーノイズ・ビネット撤去・艶語サニタイザ）は 「AI バレ」が最大の失敗要因になる SNS では**重要度が上がる**。`_age_guard` も同様（プラットフォーム BAN の筆頭理由）。STUDIO のキャラ/声の一貫性、顔 LoRA も、同一人物を続けるぶん価値が上がる。

**実機検証（2026-09-23）**: `_tests/run_all.py` 21 スイート全 PASS。配備・再起動後、「おまかせで1枚」→ 前置きが「おまかせ1枚、自撮りでいくね！ベッドで寝そべりスマホ構図」、生成 PNG の埋め込み WF で **1024×1280（4:5）/ `taking a high-angle selfie` / `holding the phone above her face` / `on-camera flash` / `candid amateur photo`** を確認。`fast prime lens` と `bokeh` は消えている。
**1 回目は自撮りが出なかった**（見出しが「おまかせ時は過半数」で count=1 だと噛まなかった）ので、「★おまかせは枚数に関係なく既定が自撮り。1 枚のときも自撮りにする」を足して再検証した。

**[SNS 切替] してはいけないこと**: ①**既定解像度を 2:3 / 16:9 に戻さない**（フィードで切れる）②**【自撮り構図】節を消さない**。とくに「1 枚でも既定が自撮り」の行は、消すと count=1 で効かなくなる（実測）③**`krea2_photoreal_style` の既定を 0 に戻さない**（プロ単焦点の画は裏垢に見えない）④**`krea2_sfw` を既定 1 にしない**（X 向けが主。IG に出すときだけ 1）⑤**byte 一致テスト（t_camera G3 / t_act_camera G1 / t_pod_mode R）の変数分離**（`krea2_photoreal_style: 0` と `width/height` の固定）**を外さない** — これは弱体化ではなく、意図した既定変更を打ち消して「カメラ注入の no-op だけ」を見るための措置（`krea2_idol`・`krea2_vignette` と同じ手法）⑥**ゴールデンは意図的に凍結し直した**（4:5 + FLAT）。次に赤くなったら、まず「意図した変更か」を確かめる。

**未確認**: 動画（9:16）の実生成はしていない（1 本 6 分超のため既定値の確認まで）。アプリ側の解像度 UI は触っていないので、フォームから明示指定すれば従来どおり任意の値が通る。

### 構図分析 / 蒸留 / 売れ筋リモート の撤去（2026-09-23・ユーザー指示）

**なぜ**: 外部 API の課金と依存を減らすため。ユーザーが「画像の構図分析と蒸留、売れ筋リモート機能削除して」と指示。
撤去前の実測では、サーバーが叩く外部 API は xAI（会話・**キー失効中**）/ OpenRouter（会話・実際に動いている方）/ Anthropic（構図分析 Vision・翻訳・蒸留・市場統合）/ Civitai（売れ筋）の 4 つだった。

**撤去したもの（`h3_server/krea2_chat.py` -565 行 / `krea2_state.py` -12 / `krea2_api.py` -15）**:
- **構図分析（Vision）** — `_VISION_MODEL` / `_IMG_ANALYSIS_SCHEMA_PROMPT` / `_REFUSAL_MARKERS` / `_is_refusal_text` / `_analysis_is_usable` / `_analyze_image_via_grok` / `analyze_image_for_prompt`、system への `_img_desc_inj` 注入、生成後の参照画像クリア、`krea2_state` の `_recent_image_by_channel` / `_img_desc_cache` / `_img_desc_cache_put`、`krea2_api` の `image_asset` 受け口。
- **蒸留** — `_visual_distilled` / `_format_visual_distilled_for_injection` / `_DISTILL_JSON_PATH_KREA2` / `_distilled_knowledge_krea2` / `_init_distill_path_krea2` / `_load_distilled_krea2` / `_save_distilled_krea2` / `_format_distilled_for_injection_krea2` / `distill_learned_examples_krea2` と 2 つの注入。
- **売れ筋リモート** — `_market_cache` 一式 / `_fetch_civitai_nsfw_trends` / `_research_adult_market_via_grok` / `_research_fashion_trends_via_grok` / `_combine_market_insights` / `_run_market_research` / `_format_market_for_injection`、ツール `run_market_research`（LLM ツールは **9 → 8 個**）、それ専用だった `_sub_agents` / `_create_sub_agent` / `_cleanup_old_agents`。
- **アプリの添付 UI** — `ImageChatScreen` の「画像」ボタン・プレビュー・ピッカー・`readImageUri`、`ImageViewModel.send` の `imageAsset` と未使用になった `uploadAsset`、`Krea2ChatRequest.image_asset`。

**残したもの（消さない）**:
- **learn（`_good_examples_krea2` / `add_good_example_krea2`）** — 蒸留の材料だが、それ自体は無料で有用。
- **静的な衣装/ポーズ/構図のカタログ** — ネットを叩かないので「リモート」ではない。（2026-09-23 の SNS 切替で【SNS 運用ガイド】に改称し、ポスター専用の 16 衣装を整理した）
- **img2img の構図参照**（`ref_asset` / `set_ref_image` / `_krea2_stage_ref_image` / `ref_image_path`）— ローカル GPU で完結し課金ゼロ。アプリからは今のところ使っていないが、サーバーと生成コアには生きている。
- **翻訳 `_h3_to_english`（H3 動画レーン）** — ユーザー選択で Claude 優先のまま。Grok 単体化も可能（`_h3_to_english_via_grok` が既にある）が、**xAI キーが失効中なので今切り替えると日本語が description に残って「プロンプトを読み上げる動画」が再発する**（既知事故㉖）。
- **H3 動画の `image_asset`**（開始フレーム）— Krea2 チャットの同名フィールドとは別物。巻き添えで消さない。

**検証**: `_tests/run_all.py` **21 スイート全 PASS**（`t_vision` は対象機能ごと廃止、`t_krea2_chat` の寸法を system 18,379→18,263 字 / ツール XML 15,715→15,533 字 / ツール 9→8 個 に更新、`t_fidelity` の (a)(b) を learn のみに、`t_pod_mode` S6 から市場注入を外し、`t_camera` G11 に撤去 allowlist を追加）。**`t_krea2_wf_golden` が無改変で PASS ＝ 生成物は 1 バイトも変わっていない**。アプリ release ビルド成功（`:api:test` 35 件 PASS・APK 内に「この構図を参考にします」の出現 0）。実機で会話 1 ターン（「黒のワンピースで2枚お願い」）→ `generate_krea2` ×2 まで到達を確認。

**[撤去] してはいけないこと**: ①**learn を巻き添えで消さない**（蒸留とは別）②**静的な売れ筋ガイドを消さない**（撤去したのはネットを叩く層だけ）③**`ref_asset` / `ref_image_path`（img2img）を Vision と混同して消さない**④**H3 の `image_asset`（開始フレーム）を Krea2 の添付と混同しない**⑤Vision を戻したくなったら `_bak_rm_vision_*/` に撤去直前の 3 ファイルがある。

### Krea2 画像生成の禁止事項（h3_server へ移植済み／出典は旧 Discord 統合 Bridge）

以下は 2026-05〜09 に **Discord 統合 Bridge（`synbai_discord_bridge_unified.ipynb` / `bridge_body.py`）で実機の事故から得た対策**で、
2026-09-18 に **`h3_server/krea2_core.py` / `krea2_chat.py` / `krea2_state.py` / `krea2_review.py` へ機械抽出で逐語移植した**。
Discord 資産は削除済みだが **中身は今も現役**なので、見出しの `[Discord Bridge]` / `[Unified Bridge]` は**出典表示**として読み、
内容はそのまま守る。ただし **2026-09-23 に 3 機能を撤去**した（下の「撤去記録」参照）＝**添付画像の構図分析（Vision）/ 蒸留 / 売れ筋リモートリサーチ**。自動ビジュアル学習はもともと移植していない。

**読み替え表（旧 Discord → 現 h3_server / アプリ）**:

| 旧 | 現 |
|---|---|
| `_gen_unified_bridge.py` を編集して再生成 | `h3_server/krea2_*.py` を**直接編集**（抽出器 `tools/extract_krea2_*.py` は監査用。再生成して上書きしない） |
| `bridge_body.py` / ノートの cell4・cell5 | `krea2_core.py`（WF・生成）/ `krea2_chat.py`（会話） |
| `channel.send(...)` | `ChatSink`（WebSocket ＋ `messages.jsonl`） |
| `channel_id` / per-channel dict 25 個 | **単一セッション**（`channel_id = 0` 固定。チャンネル統合） |
| `/tune` `/tune_show` `/tune_reset` | `GET/PUT /v1/krea2/tuning` |
| `/lora` `/lora_list` `/lora_clear` | `GET/PUT/DELETE /v1/krea2/loras` |
| `/checkpoint` `/checkpoint_reset` | `GET/PUT /v1/krea2/checkpoint`（**単数**。複数形は 404） |
| `/stop` `/cancel` | `POST /v1/krea2/chat/stop` |
| `/chat_reset` | `POST /v1/krea2/chat/reset` |
| `/scenes` `/scenes_add` `/scenes_reset` | `GET/POST /v1/krea2/scenes` |
| `/bulk_save`・ngrok のスワイプ SPA | `GET /v1/krea2/review` / `POST /v1/krea2/review/{verdict,finalize,cancel}` / `POST /v1/krea2/bulk_save`（アプリがネイティブにスワイプ） |
| `session_state.json`（Drive） | `data/krea2/state.json`（ローカル・原子書き込み） |
| Colab / RunPod / Drive / bundle / ngrok / トンネル | **すべて不要**（ローカル GPU 常駐 + `h3_server`） |

**回帰の砦**: `_tests/t_krea2_wf_golden.py`（WF を 19 ケースで JSON 固定）と `_tests/t_krea2_chat.py`。
WF やプロンプト注入を触ったらこの 2 本を必ず回す。`bridge_body.py` は削除済みなので、
抽出元との AST 差分テスト（`t_krea2_core.py` の B 系）は**自動 SKIP に劣化する**＝ゴールデンが唯一の砦になる。

してはいけないこと:
- **[Discord Bridge 画像分析] Vision-in-chat の注入チェーンを外さない（2026-06-17）**: `on_message` の画像キャプチャ（`_recent_image_by_channel`）・`chat_turn` の `+ _img_desc_inj`（Krea2 は `+ _img_desc_inj_krea2`）・`analyze_image_for_prompt` を削らない。会話エンジンはテキスト専用＝画像を直接渡せないため、Sonnet Vision の抽出を system 注入する以外に画像認識の手段がない。`_img_desc_cache`（hash キャッシュ）は再課金防止＝per-turn で消さない。`on_message` の「画像のみ投稿を破棄しない（既定文で渡す）」緩和を旧 `if not content.strip(): return` に戻さない。
- **[Discord Bridge 画像分析] `_VISION_MODEL` は Sonnet 4.6（2026-07-30 コスト削減で Opus 4.8 から降格、ユーザー指示）**: 構図抽出/`/ref`/蒸留/市場統合が参照。`claude_refine_*` は Haiku 据え置き。base の `analyze_reference_image` を Haiku ハードコードに戻さない（`_VISION_MODEL` 参照が正）。確認なしに Opus へ再昇格しない（コスト方針転換済み）。
- **[Discord Bridge 画像分析] Vision 精度改修（2026-07-02）を巻き戻さない**: ①chat_turn/chat_turn_krea2 の **populate-on-miss 配線**（キャッシュミス時に `analyze_image_for_prompt` を実行して `_img_desc_cache` に書き込む）を外さない — これが無いとキャッシュは読み専用＝画像分析がデッドコードに戻り、会話 LLM に画像情報が渡らなくなる（2026-07-02 に発見した実バグ）。②`_IMG_ANALYSIS_SCHEMA_PROMPT` の **prompt_en**（再現用英語プロンプト草稿）キーと、注入文の「prompt_en を土台に被写体・衣装だけ差し替え」指示を削らない（会話 LLM の希釈防止の核）。③**`_analyze_image_via_grok` フォールバック**を外さない — Claude が NSFW 参考画像を拒否したとき Grok Vision（grok-4）が唯一の解析経路。ゲートは `ANTHROPIC_API_KEY or XAI_API_KEY`（ANTHROPIC 単独条件に戻さない）。④`/ref` の krea2 エンジン分岐（`_resolve_engine`→`generate_krea2_discord`→`_post_generation_pipeline`）を Z-Image 固定に戻さない。⑤分析中/失敗の channel.send 通知を外さない（無言だと「読めていないのに読めたふり」体感が再発）。
- **[Discord Bridge] フォトリアル画質固定 `_PHOTOREAL_CLAUSE` を外さない（2026-06-17）**: `_make_yahuoku_wf` の `_JAPANESE_ANCHOR` 直後（`_inject_trigger` 前）注入と、Krea2 `generate_krea2_discord` のプロンプト前半に前置を削らない。`PROMPT_TUNING['photoreal']=1` 既定 ON（実質固定）/`_TUNE_RANGE['photoreal']=(0,1)`/`/tune photoreal 0` で off。`_REALISM_SKIN_CLAUSE`（肌）と統合・二重化しない（役割分離）。`_strip_skin_tokens` に通さない（Python 直書き定数）。standalone HiDream（`synbai_discord_bridge_hidream.ipynb`＝ロールバック用）は不変で、`_VISION_MODEL`/`_PHOTOREAL_CLAUSE` を持たない（unified は Z cell1/cell4 のグローバルを共用）。
- **[Unified Bridge] ルーティング方式を「単一 chat_turn にマージ」へ作り替えない**: `chat_turn`（Z-Image）と `chat_turn_krea2`（Krea2）は別物として温存し `on_message` で `_resolve_engine` 振り分け。マージすると 91KB の実績エンジンを壊すリスク。`_engine_by_channel`/`_resolve_engine` を単一固定に戻さない。
- **[Unified Bridge] Krea2 注入の `_krea2` リネームを崩さない / bot 部を二重注入しない**: Krea2 セルの `_ch_ok` 以降（intents/bot/tree/on_message/on_ready/bot.start）は注入しない（Z-Image 側に一本化）。`_submit_workflow`→`_submit_workflow_krea2` 等の衝突リネーム一覧（`_gen_unified_bridge.py` の `RENAMES`）を削らない。learn/distill の Drive ファイルはエンジン別（`learned_examples.json` vs `krea2_*`）を維持。
- **[Unified Bridge] 顔 LoRA 配線（cell4 の face_lora）を消さない**: `_make_yahuoku_wf(face_lora=)` の file 差替と `_inject_trigger(face_trigger=)` の trigger 同期はセット。`zitpussy,`/`anus,`（Node46 トリガー）を常に残す分岐を消さない。Krea2 側は ZIT LoRA 非互換のため Krea2 専用 LoRA のみ使用可（`LoraLoaderModelOnly` 直列連結）。エンジン間の LoRA 漏れ防止（`_lora_by_channel` のネスト `{engine: [{file,strength}, ...]}`＝2026-07-16 でスタック list 化）を単層に潰さない。
- **[Unified Bridge] `_inject_trigger` の `scene_type` と `face_trigger` 共存を壊さない（2026-06-15）**: base 由来の `_inject_trigger(prefix, variant, scene_type='solo')`（scene_type=oral/sex で `_MALE_TRIGGERS` 注入）に `_gen_unified_bridge.py` の T3/T3b/T4 が `face_trigger` を足して `(prefix, variant, scene_type='solo', face_trigger=None)` に統合する。base 側で `_inject_trigger` 署名/本体（`triggers = list(_TRIGGERS[variant])` 行）/呼び出し（`_inject_trigger(prefix, variant, scene_type)`）を変える場合は generator の T3/T3b/T4 アンカーも同期更新する（不一致で `repl_once` assert 失敗）。アダルト最適化（NSFW ベース/cfg/男性器 LoRA/ControlNet）は base から自動伝播するので unified を直接いじらない。
- **[Unified Bridge] Krea2 生成エラーを握り潰さない（2026-06-12 修正を継承）**: `_execute_tool_krea2` の `generate_krea2` は失敗時に例外を投げず error 文字列を return するが、`chat_turn_krea2` は生成ツール後「1ターン1生成」で即 `break` するためその文字列を Discord に送らず**「⏳ の後 沈黙」＝無反応**になる。generate ループの try/except 化で失敗を `❌ Krea2 生成失敗: …` で必ず送信、`on_message` のエンジン分岐も try/except 化し `❌ 会話エラー…` を送信。この 2 つの try/except を消さない（消すと無反応バグ再発）。Krea2 生成失敗の真因は通常 **Krea2 モデル未配置（`synbai/unified_bridge/ComfyUI/models/` に diffusion_models/text_encoders/vae が無い）** か **commit に Krea2 ノードが無い**で、このエラー表示で切り分ける。
- **[Unified Bridge] Krea2 画像パスは `output_dir`（=`OUTPUT_BASE/{today}`）で組む（2026-06-12 実機修正を継承）**: ComfyUI は cell3 で `--output-directory {OUTPUT_BASE}/{today}` 起動するため、`_wait_for_completion_image_krea2` のフォールバックパスを `OUTPUT_BASE/...` → `output_dir/...`（Z-Image cell5 と同じ）に修正。`OUTPUT_BASE` 直下で組むと **「画像ファイルがありません」**になる。`output_dir` を `OUTPUT_BASE` に戻さない。
- **[Unified Bridge] Krea2 会話の tool_call タグ無し JSON を拾う（2026-06-12 実機修正を継承）**: Hermes が `generate_krea2` を `<tool_call>` タグ無しの生 JSON で出力し `_parse_hermes_tool_calls_krea2` が拾えず**「会話で⏳が出ず生成されない」**バグ。対策 3 点を消さない: ① パーサに裸 JSON フォールバック（最初の `{` から `_try_parse_one_krea2` の Extra-data 分割で本体抽出、`"name"`+`"arguments"` 条件）② `_strip_tool_calls_krea2` で本文から裸 JSON 除去 ③ few-shot に「必ず `<tool_call>` で囲む・提案/選択肢禁止・即 generate_krea2」追加。
- **[Unified Bridge] Krea2 の submit/wait 堅牢化を巻き戻さない（2026-06-29、「キューが入らず途中で止まる」根治）**: 旧 `_submit_workflow_krea2` は `raise_for_status()` だけで JSON の `error`/`node_errors` を無視し、`prompt_id` 欠落でも空文字を返して wait が無限ポーリングに陥った。旧 `_wait_for_completion_image_krea2(timeout=300)` は **ComfyUI 実行エラーを検知せず**（`except Exception: pass` で全握り潰し・`status` を見ず `images` だけ探す）、OOM/ノード失敗時に **timeout 300 秒フルでブロック**＝「途中で止まる」の主因だった。修正（base Z-Image の `_submit_workflow`/`_wait_for_completion_images` に合わせる）を外さない: ①`_submit_workflow_krea2` は HTTP 非 ok の body を surface + `error`/`node_errors` raise + 空 `prompt_id` を即 raise（`client_id='synbai_discord_krea2'`）②`_wait_for_completion_image_krea2` は **timeout=900** + `status_str=='error'` 即 raise + `status.completed` 確認 + 画像0で raise + `except requests.RequestException` のみ（bare except に戻さない）+ timeout で `TimeoutError` raise。③`chat_turn_krea2` の生成ループに **進捗送信**（`⏳ N/total 枚 完了`、<50 は 10 枚毎・≥50 は 20 枚毎）+ 失敗 `channel.send` の try/except ガード + **連続初動失敗（`_fail_streak>=2` かつ成功 0）でバッチ中断**（同一 WF/モデルなので全失敗確定＝N 枚エラー連投を防ぐ）+ 全失敗サマリ。2-pass 既定 ON で 1 枚が遅くなったため 300→900 への延長は必須。`timeout=300`・bare except・raise_for_status 単独に戻さない。
- **[Unified Bridge / Krea2] 途中失敗の中断ガード + 実行エラー本文抽出を巻き戻さない（2026-07-16、ディスク枯渇 60 連投の実機根治）**: Pod-2 で network volume（`/workspace`、100GB）のクォータ枯渇により **SaveImage(node 12) が全滅**し、100 枚バッチの 40 枚目以降で同一エラーを 60 回 Discord に連投しながら GPU を約 2 時間空回しした。原因 2 つを修正: ①旧中断条件 `if not _results and _fail_streak >= 2`（成功ゼロのときだけ発動）は**成功後の途中失敗（ディスク満杯等）で効かない** → `if _fail_streak >= (2 if not _results else 3)` に変更（初動全滅=2 連続 / 成功後=3 連続で `_fatal_abort` 中断、`_done_note` で成功済み枚数を表示、`_echo` に「途中で中断」を追記）。この条件を `not _results` 単独に戻さない。②`_wait_for_completion_image_krea2` の raise が生 `messages` を str() 丸ごと渡すため、呼び出し側の 400 字切り詰めで**肝心の `exception_message` が届く前に切れていた** → **`_krea2_format_exec_error(messages)`** が `execution_error` ペイロードから `node_id`/`node_type`/`exception_type`/`exception_message` を抽出して 1 行整形し、SaveImage / no space left / disk quota / errno 122・28 検出時は「ディスク容量不足の可能性大 → df -h /workspace」ヒントを添える。このヘルパーを外して生 messages raise に戻さない。**運用対処**: RunPod network volume はコンソール Storage → Edit でデータ無損失のオンライン拡張可（縮小不可・$0.07/GB/月）。2026-07-16 に Pod-2 の `synbai2` を 100→150GB へ拡張（即時反映・Pod 再起動不要、1GB dd 書込テストで QUOTA_OK 確認）。**df は MooseFS クラスタ全体（2.1PB）を表示しボリュームクォータは見えない**＝残量確認は du か書込テストで行う。真実のソースは `_gen_unified_bridge.py` の KREA2_ENGINE。
- **[Unified Bridge] LoRA はエンジン別 autocomplete（ボタン式）選択 + トリガーマップ（2026-06-13、2026-06-29 にエンジン別リスト + autocomplete 化）**: cell1 の **`LORA_TRIGGERS`（filename→trigger）** + `_lora_by_channel`（ch→{engine:{file,strength}}）+ ヘルパー（**`_list_lora_files(engine=None)` エンジン別**/`_match_lora_file(name, engine=None)` 部分一致最短/`_resolve_lora_trigger` basename で完全or stem/`_set_channel_lora`/`_get_channel_lora`/`_engine_face_lora`）で一般化。**`/lora` は `/checkpoint` と同じ autocomplete（ボタン式）でチャンネルの現在エンジンに応じた候補を出す**（`@cmd_lora.autocomplete('name')` が `_resolve_engine` で z_image/krea2 を判定して別リストを返す。表示は basename、value は `krea2/` プレフィックス付き）。**`/lora_list`** も現在エンジン用の一覧のみ表示。**`_list_lora_files('krea2')` は `models/loras/krea2/` を走査し `krea2/` プレフィックス付きで返す**（ComfyUI の `lora_name` は `models/loras/` からの相対パスのため必須。Krea2 WF builder `_build_krea2_wf` の `face_lora['file']` も `krea2/...` 前提）。z_image は `models/loras/` 直下。選択 LoRA が `LORA_TRIGGERS` に在ればプロンプトへトリガー自動注入（`_resolve_lora_trigger` は `krea2/` プレフィックスを除去した basename で照合）。Z-Image は `_make_yahuoku_wf(face_lora=)`（node33 file 差替+`_inject_trigger`、zitpussy/anus 維持）、Krea2 は `generate_krea2_discord(face_lora=)`（LoRA チェーンに追加 + trigger をプロンプト注入、`_execute_tool_krea2` が channel の選択を解決して渡す＝Krea2 も per-channel 化）。ZIT LoRA は Krea2 非互換のため、Krea2 エンジン選択時に ZIT LoRA を指定するとエラーになる点に注意。**`_list_lora_files` のエンジン引数・autocomplete・`_resolve_lora_trigger` の basename 照合を外さない**（外すと Krea2 で LoRA リストが空・選択不可に戻る。2026-06-29 にこの不具合を修正）。`/face`/`/face_list`/`FACE_LORAS`/`_face_*` には戻さない。**Krea2 顔トリガーは常時注入（2026-06-29、ユーザー指示「常にトリガーワードを入れる」）**: `generate_krea2_discord` が `_krea2_resolve_face_trigger(face_lora)` で解決したトリガーを毎生成・全プロンプト（おまかせ/prompt_pool 含む）で先頭注入する。`LORA_TRIGGERS` 登録済みはそれを使い、**未登録の学習済み顔 LoRA（学習ノート出力 `{trigger}_krea2_rank{R}_s{S}.safetensors` 等）はファイル名から導出**（`_krea2_rank`/`_rank`/`_krea2` マーカー前の語＋カンマ）。重複時はスキップ（`_ftrg.rstrip(', ').lower() not in prompt.lower()`）。注入順は「顔トリガー → 若さアンカー → 本文」で顔トリガーが最前。旧 `if face_lora and face_lora.get('trigger')` の条件注入には戻さない（未登録 LoRA でトリガーが落ちる）。`_krea2_resolve_face_trigger` を削除しない。**（2026-07-04 バグ修正）`_krea2_resolve_face_trigger` は `face_lora.get('trigger')` が空のとき、ファイル名導出の前に必ず `_resolve_lora_trigger(face_lora['file'])` で `LORA_TRIGGERS` を照合する**。この照合が抜けていたため、`LORA_TRIGGERS` に `kira-krea2-face.safetensors→kira_krea2,` が登録済みでも、`_set_channel_lora` が dict に `trigger` キーを入れない（file/strength のみ）ので誤ってファイル名から `kira-krea2-face,` を導出注入していた（ユーザー報告「勝手に違うトリガーワードが入る」の実体）。この `_resolve_lora_trigger` 照合を外さない。**（2026-07-16 更新）`_set_channel_lora` は撤去。`_get_channel_lora`（単数）は `/panel` 等向けの後方互換 shim として残す（スタックを 1 行サマリ dict で返す）。下の `/lora` スタック式エントリを正とする。**
- **[Unified Bridge] `/lora` スタック式（固定 LoRA 全廃）を巻き戻さない（2026-07-16、ユーザー要望「固定を全部外して都度自分で入れる／複数入れたらチェーンになる？」）**: 真実のソース `_gen_unified_bridge.py`。**Pod-1 デプロイ+起動確認済み（8188/8189/4040 up・selfora 継続）、Discord 実機テスト残・Pod-2/Colab 未反映。** ①**固定 LoRA 全廃**＝`_KREA2_QUALITY_LORAS`（realism）と `_KREA2_NSFW_LORAS`（herpov/nud3）の `default` を全て **0.0**（既定で一切乗らない）に。0.7 に戻さない。②**`_lora_by_channel[cid][engine]` は LoRA のリスト（スタック）**（旧＝単一 dict）。ヘルパーは `_lora_dict`（trigger 解決）/`_get_channel_loras`（list）/`_add_channel_lora`（krea2=追加・同名は strength 更新／**z_image=置換で顔 1 枚**）/`_clear_channel_loras`/`_engine_face_lora`（z_image 用に先頭 1 枚）/`_krea2_channel_loras`（生成用 dict の list）。`_set_channel_lora` は削除、`_get_channel_lora`（単数）は `/panel` 等向けの後方互換 shim（スタックを 1 行サマリ dict で返す）として残す。③**`_build_krea2_wf(face_lora=)` は list でも dict でも可**＝スタック全 LoRA を `LoraLoaderModelOnly` で**追加順に直列チェーン**。`generate_krea2_discord` は全 LoRA のトリガーを先頭注入（reversed）。`_KREA2_LAST_FACE_LORA_STATUS` に `loras`/`missing` を記録。krea2 の全 face_lora 呼び出し（chat dispatch/`/generate`/`/free`/`/ref` の 5 箇所）は `_krea2_channel_loras()` を渡す。z_image は `_engine_face_lora(cid,'z_image')` のまま（WF が顔スロット 1 枚）。④**スラッシュ 46→47**: `/lora`=スタックに**追加**（旧=選択）・`/lora_list`=チェーン表示＋利用可能一覧・**`/lora_clear`=全外し（新規）**。⑤**session 永続化 list 対応**: save は `unified_lora_by_channel={cid:{eng:[dict...]}}`、load は**旧 dict 形式も後方互換で list に復元**（実在検証付き）。この list 化・スタック・default 0.0・47 コマンドを単一 dict/常時 ON に戻さない。
- **[Unified Bridge / Krea2] 脱衣指示（パンツを下げる/脱がす）が効くかは【checkpoint がすべて】（2026-09-04 実測）**: ユーザー報告「パンツを脱がしてと指示しても脱がない」を、実機で失敗した WF そのものを使い**同一 seed で 9 条件**振って切り分けた。**プロンプトは正しかった**（`panties pulled down to her knees, clearly exposing her bare pussy` が入っていたのに画は下着を完全着用）。**プロンプト側の対策は 6 通り全滅**: ①cfg 1.0→1.3 + negative に `wearing panties / covered crotch / bloomers` 追加（cfg=1.0 では negative が完全に inert なのでこれが本命だと思ったが**外れ**）②`krea2_variance_strength` 0 ③脱衣記述をプロンプト先頭へ前寄せ+具体化（バック構図で効いた手だが**ここでは無力**）④③+① ⑤`krea2_nud3` LoRA 0.6。**効いたのは checkpoint だけ**: **`redcraftKREA2RedMix` は他を一切変えずに脱げた**（U7）。`1125Krea2AsianUtopian_v20` は 6 レバー全部でも脱げず、`krea2_turbo_fp8_scaled` も全部盛りで脱げなかった（U9）。RedMix は CLAUDE.md 記載どおり **NSFW 特化 fine-tune** で、露出の prior が他と根本的に違う。**運用**: 脱衣・露出が要る生成は `/checkpoint redcraftKREA2RedMix_krea2Edition` に切り替える。なお「膝まで下げた状態」を狙うなら RedMix + 脱衣記述の前寄せ（U8）が最も近く、RedMix 単体（U7）は下着ごと消える傾向。**教訓**: cfg や negative や語順は**モデルが描ける絵の範囲を広げない**。「モデルがその状態を知らない」ときはプロンプト工学では解けず、checkpoint か LoRA か img2img でしか動かない。**プロンプト側を何通り試しても駄目なら、早めに checkpoint を振る**（今回は 6 条件を無駄に消費した）。
- **[Unified Bridge / Krea2] チャンネル別チューニングのドリフトが「理解度が落ちた」に化ける（2026-09-04 実測）**: suzuki チャンネルの品質低下報告を調べた結果、**コードでも会話エンジンでもなくチャンネル設定**だった。`session_state.json` の `tuning` を見ると **suzuki と masa は `krea2_photoreal: 0`**（daisuke だけ 1）で、**写真品質の仕上げ句（毛穴/センサーノイズ/レンズ感/被写界深度/フィルム調/not airbrushed）が丸ごと付いていなかった**。同一 seed・同一プロンプトで仕上げ句あり/なしを生成して比較すると、**なし＝肌が滑らかで蝋のよう・背景が平板、あり＝肌の質感と水滴・背景の自然なボケ**と明確な差が出た（＝「AI っぽい」の実体）。**切り分けの手順（次も同じ順でやる）**: ①`session_state.json` の `tuning` / `krea2_checkpoint_by_channel` / `unified_lora_by_channel` を**チャンネル横断で並べて差分を見る**（他チャンネルが正常なら設定差が犯人）②`krea2_chat_history` の user → tool_calls を読んで**会話エンジンが原文を改変していないか**を確認（今回は英語プロンプトを一字一句そのまま渡していた＝無罪）③生成済み PNG の埋め込み WF から**プロンプト末尾を時系列で比べる**（仕上げ句の有無・LoRA・checkpoint が一目で分かる。今回は 15:37=仕上げ句あり → 20:22=なし と変化点が特定できた）。**教訓**: ユーザーの「理解度が落ちた」は *プロンプト解釈* ではなく *画の質感* を指していることがある。LLM 側を疑う前に**チャンネル設定の差分**と**プロンプト末尾の実物**を見る。`/tune` はチャンネル別・セッション永続なので、一度切ると気づかないまま残り続ける。
- **[Unified Bridge / Krea2] 顔 LoRA が行為シーンの構図を支配する（2026-09-03 実測・本命の原因）を巻き戻さない**: ユーザー報告「バックにならない」を語順の問題だと思い込んで system prompt を何度も直したが、**真因は顔 LoRA だった**。実機で失敗した WF そのもの（PNG 埋め込みから復元）を使い、**同一 seed・同一プロンプトで LoRA だけ**振ったところ: **顔 0.6 → 正面向きの手コキ構図（＝失敗の再現）／顔を外す → 正しい男性目線バック＋結合部／顔 0.3 → 同じく正しい**。顔 LoRA は顔を正面から写した素材で学習されているため、強いとポーズより顔の向きが勝つ。**対策（2 段構え。構図と本人性を両立させる）**: ①`_build_krea2_wf` の顔 LoRA 強度に、`scene_type in (oral/sex/pov/lesbian)` のときだけ `krea2_act_face_scale`（既定 0.5）を掛ける＝**構図を決める本サンプリングだけ弱める**。solo は係数を掛けないので**従来と完全に同じ**。②弱めた分（残差）を **FaceDetailer の直前に 1 ノード足して顔パスだけ元の強さに戻す**（`fd_face{i}` / `krea2_act_face_fd_restore` 既定 1）。LoRA の重みは線形加算なので 0.3 + 残差 0.3 = 顔パスで 0.6 と厳密に一致する。構図は本サンプリングが、顔は FaceDetailer が決めるという**役割分担を利用した設計**＝どちらも犠牲にしない。実測 solo=0.6／sex=0.3+0.3／`/tune krea2_act_face_scale 1.0` で 0.6。**守ること**: ①solo に係数を掛けない（グラビアの回帰を作らない）②`/tune` で 1.0 に戻せる逃げ道を残す③新しい LoRA ノードを足したら `_lora_wf_name` を必ず通す（`t_local` の R6 は件数で漏れを検知する。今回 3→4 に更新した＝**この件数を「テストが落ちたから」と機械的に上げない。通っているか中身を見る**）。**もう 1 つの真因＝会話履歴（重要）**: 語順の few-shot を入れて**履歴なしでは 2/2 成功**したのに実機は直らなかった。本番と同じ system・モデルに**実機の履歴を積んで**再現したところ、**履歴あり 3/3 で失敗（行為 47%・男性の体なし・外見 4%）／履歴なし 2/2 で成功（行為 16%・男性の体 20%・外見 64%）**。【修正指示＝最小差分編集】の規則により、履歴に残った**古い語順の prompt を毎回コピー**していた。**system prompt に「語順は引き継ぐな」を足しても 3/3 で変化ゼロ**だったので撤去した（＝効果を測れないテキストを system に残さない）。**対処は `/chat_reset`**。**教訓**: ①**会話まわりの検証は必ず履歴込みで行う**（履歴なしの検証で「直った」と報告して外した）②**system prompt を足す前に、その変更が効くかを LLM 直叩きで測る**（画像生成は不要・数十秒で済む）。**向き指定のガード配置バグ**: 「縦で」は `_size_kw` の語彙に無いため `if not _size_kw:` 側へ流れる。向き強制を `else:` の中に置いていたので一度も到達せず、行為シーン既定の横長に潰されていた。**if/else の外**（インデント 24）へ移して両経路で必ず走るようにした＝この位置を else の中に戻さない。
- **[Unified Bridge / Krea2] 男性目線バックの A/B 実測（2026-09-03、ローカル RTX 5090・同一 seed）**: ユーザー報告「バックセックスのプロンプトが通らない」を、**推測せず 6 条件を実生成して比較**した（本番の `_build_krea2_wf` をノートから切り出して ComfyUI に直接投入。出力 `data/outputs/2026-09-03/_ab_pov/`）。**結論①：パイプラインは何も阻害していない。効いていたのはプロンプトの構造**。A=当時のプロンプトそのまま → **バックですらない**（上半身のみ・着衣・肩を掴まれているだけ）。B=**前寄せ**（「誰が・どこから見て・何をしているか」を先頭に、女性の外見描写を後ろへ）→ **男性目線バックの構図になる**（画面下に彼の太もも、彼女の尻がこちらを向き肩越しに振り返る／結合部は描かれない）。A と B の差は**プロンプトの語順だけ**＝**Krea2 は先頭ほど効く**という既存の記述が実測で裏づけられた。当時のプロンプトは行為句が 1387 字中 ~900 字目にあり、先頭は顔・体型・肌・衣装で占められていた。**結論②：`k2-herpov-v2`（0.8）を積むと結合部まで描かれる**（B→C で明確に変化。E＝別 seed でも再現）。**結論③：顔 LoRA と重ねると行為が消える**（D＝顔 0.6 で挿入されなくなった）が、**0.35 まで下げると両立する**（F＝同 seed で挿入が戻る）＝LoRA チェーンの希釈は strength で調整できる。**結論④：結合部が描かれた 3 枚（C/E/F）は全てモザイクが焼き込まれた**。**LoRA 由来か checkpoint 由来かは未分離**（B は挿入自体が描かれずモザイクの観察機会が無かった）。FANZA 出品には都合が良いが、**動画素材として無修正が要るなら herpov は使えない**可能性がある＝要追試。**検証手法として残すこと**: ①**生成済み PNG の埋め込みワークフロー**（tEXt チャンク `prompt`）を読めば、実際に何が投入されたかが確定する＝「プロンプトが悪いのか阻害されているのか」は推測せず読めば分かる②**同一 seed で 1 変数ずつ振る**（LoRA 有無 / 語順 / strength）③**「出た」を根拠にしない**（今回も 1 回目は LoRA が全スキップされ C が B のキャッシュ再利用で 2.0 秒だったのを、所要時間の差〔20.0s vs 26.1s〕で気づいた）。**検証スクリプトの罠（実際に踏んだ）**: Windows の ComfyUI は入れ子 LoRA を `krea2\pose\x.safetensors`（バックスラッシュ）で列挙し**文字列完全一致で検証**するため、`krea2/pose/x` を送ると 400 `value_not_in_list` になる。**本番は無事**＝ローカル版は `_gen_local_bridge.py` が LoRA 3 箇所すべてを`_lora_wf_name()`（ComfyUI の実一覧と basename で突き合わせ）で包んでおり、ノート版は Linux なので `/` で正しい。**ローカル版から `_lora_wf_name` を外すと全 LoRA が即 400 になる**。ノートから関数を切り出して Windows で直接動かす検証をするときは、投入前に `lora_name` を自分で正規化する。
- **[Unified Bridge / Krea2] 向き指定（縦/横長/正方形）を強制 + ポーズ LoRA のトリガー登録（2026-09-03、「バックセックスのプロンプトが通らない」調査の副産物）を巻き戻さない**: 真実のソース `_gen_unified_bridge.py`。**①解像度ガードの向き無視（実バグ）**＝「画像サイズ縦にして」と言ったのに 1536x1024（横）で出ていた（実機 PNG の埋め込み WF で確認。09:45 の発話→09:51-52 の 4 枚が全て横）。原因は**ガードの条件が逆**だったこと＝`_size_kw`（サイズ語に言及したか）が真だと**ガードが手を引いて LLM の値をそのまま通す**設計で、LLM が行為シーン扱いで 1536x1024 を渡すと素通りしていた。**ユーザーが明示したときこそ LLM に主導権を渡す**という逆転。→ `512-2048` クランプの直後に**向き強制**を追加: 数値（`\d{3,4}x\d{3,4}`）も比率（`a:b`）も無く「縦/縦長/縦向き/縦サイズ/縦で/縦に/portrait/vertical」「横長/横向き/ワイド/landscape」「正方形/スクエア/square」だけを言ったときは、**LLM が選んだ画素数を保ったまま w/h を入れ替える**（square は長辺に揃える）。変更時は Discord に 1 行通知。**`横に` を landscape の語彙に入れない**（「横になってる感じで」＝体勢が誤爆する。既存 `_size_kw` には残っているがそれはガード発動判定用で向きは決めない）。単体テスト 12 ケース PASS（実発話 4 件＋負のコントロール＝数値/比率/体勢/無指定は不変）。**②ポーズ LoRA 4 本を `LORA_TRIGGERS` に登録**＝`k2-herpov-v2`→`herpov,`（safetensors メタの`ss_tag_frequency={"1_herpov":{"herpov":1}}` で確定）/ `lezpovlicking_v1`→`lezpovlicking,` / `Mountback_768_KREA`→`MountBack,` / `Mountfront_768_KREA`→`MountFront,`。**未登録だと `/lora` で積んでもトリガー語が注入されない**（`_krea2_resolve_face_trigger` は学習命名〔`*_krea2_rank*` 等〕からしか導出せず、それ以外は捏造を避けて None を返す設計のため）＝LoRA は載るのに効きが落ちる状態だった。**「バックセックスが通らない」の診断結果（阻害要因は無し）**: 実機 PNG の埋め込みプロンプトを読むと**行為の記述自体は入っていた**（`her boyfriend taking her from behind ... penetrating her pussy`）。negative は品質・年齢語のみで性行為を禁じる語はゼロ、`cfg=1.0` で negative は inert、NSFW LoRA は既定 0.0 で未挿入＝**パイプラインは何も止めていない**。実際の原因は**プロンプトが一人称 POV だったこと**＝`First-person view from behind` + `a pair of hands from the viewer perspective` で**男性は「視点＋手」しか存在せず、体も結合部も描く指示が無い**。しかも行為句は 1387 字中の ~900 字目（Krea2 は先頭ほど効く）。ユーザーが 09:40 に貼った POV カメラ指定を最小差分編集で引き継いだ結果。**対処は「三人称視点に変える」「男性の体を先頭寄りに明示」「pose LoRA を積む」**であって、ガードやフィルタを緩める話ではない。**実機の生成 A/B は未実施**（デプロイ・再起動まで）。
- **[Unified Bridge] LoRA カテゴリ（サブフォルダ）で分類（2026-09-01、ユーザー要望「LoRA が増えて見づらい・顔/ポーズで分けたい」）を巻き戻さない**: 真実のソース `_gen_unified_bridge.py`（`ENGINE_FACE_BLOCK` / `NEW_COMMANDS`）→ 2 段目 `_gen_local_bridge.py`。**分類は「サブフォルダに入れるだけ」＝コードにファイル名を書かない**（ファイル名からの機械推測は誤分類するので採らない）。①`_LORA_CATEGORIES`＝`face 顔・人物👤 / pose ポーズ・行為🤸 / body 体型・部位🍑 / style 画風・雰囲気🎨 / quality 品質・質感✨ / nsfw 🔞` の順序付きリスト。フォルダに入っていないものは **📦 未分類**（末尾・動作は従来どおり）。②`_lora_category(path)` は**パスのどこかに既知のカテゴリフォルダがあれば採用**（`krea2/face/x` でも `face/x` でも効く）。③`_list_lora_files` を **`os.walk` で再帰化**（ComfyUI の `lora_name` は `models/loras/` からの相対パス＝サブフォルダ可）。**z_image は直下のみ**（`loras/krea2/` を巻き込まないガードを外さない）。④`/lora` の autocomplete は `👤顔・人物｜kira-krea2-face` 表示 + カテゴリ順ソート、**検索対象にラベルとフォルダ名を含める**ので「顔」「pose」で絞り込める。⑤`/lora_list` は**カテゴリ別に見出し付きでまとめて表示**（1500 字で省略）。⑥**`_lora_fix_path(filename, engine)`＝basename でパスを引き直す自己修復**をセッション復元に配線＝**フォルダを移動しても選択が消えない**（後からカテゴリを組み替えても壊れない設計。この自己修復を外さない）。**同時に修正した実バグ**: `/lora_list` の出力が `'\\n'`（バックスラッシュ 2 つ + n）で組まれており、Discord に改行ではなく `\n` がそのまま出て**一覧が 1 行に潰れていた**（実機 `bridge_body.py` の 3 箇所をバイト単位で確認）。`'\n'` に修正済み＝**戻さない**。なお `LOCALAPPDATA\ngrok` の 2 箇所は `\n` を意図的にエスケープしている**正しい**記述なので触らない。**ファイル配置（2026-09-01 実施）**: ローカル `ComfyUI-Shared/models/loras/krea2/` と Drive `synbai:unified_bridge/ComfyUI/models/loras/krea2/` の**両方**を同じ構成に整理（Drive を放置すると `pull_models.py` の `loras/krea2/` 再帰コピーでフラットな重複が復活する）。分類根拠は **safetensors のメタデータ**（`ss_output_name` / `modelspec.title` / `ss_tag_frequency`）＝`k2-herpov-v2` は tag `herpov`→pose、`onoffcrea` は tag `clothes on and off collage`→style。**`lenovo_krea2.safetensors` はメタが `krea2_raw_lora_v1` のみで用途を特定できないため未分類のまま**（推測で動かさない）。**守ること**: ①カテゴリ判定をファイル名パターンのハードコードに変えない（フォルダが唯一の真実）②`_lora_fix_path` の自己修復を外さない③ローカルだけ整理して Drive を放置しない④`/lora_list` の改行を `\\n` に戻さない。**デプロイ済み・実機で自己修復を確認（2026-09-01 00:31）**: 再起動時に既存 6 件の選択が`🔁 LoRA のパスを付け替えました（カテゴリ整理）: krea2/mai_… -> krea2/face/mai_…` と自動で付け替わり、チャンネルの LoRA スタックは 1 件も失われなかった（bot ログイン・44 コマンド同期・3 チャンネル対象を確認）。**Discord 上での `/lora` 候補と `/lora_list` の見え方は未確認**。**Drive 同名フォルダの罠（実際に踏んだ・2026-09-01）**: `rclone moveto` を 1 ファイルずつ回すと**移動先フォルダが重複作成される**ことがある（`pose` が 2 つ、片方は空）。Google Drive は同名フォルダを許すため`rclone` はパスで一意に指せず、`rmdirs` も `rmdir --drive-root-folder-id`（`can-t purge root directory`）も空の方を消せない。**Drive MCP も所有者が rayout のため権限エラー**。解決手順＝**①中身を親へ `moveto` で退避 → ②`rmdirs --leave-root` で空になった同名フォルダを一括削除 → ③`moveto` で入れ直す**（フォルダが 1 つに再生成される）。**次に同種の整理をするときは、1 ファイルずつの `moveto` ではなく先にフォルダを 1 回だけ作るか、この 3 手順で後始末する。**
- **[Unified Bridge / Krea2] アイドル/グラビア作風モード `krea2_idol`（2026-08-13・既定 ON。ユーザー要望「アイドル作風にしたい・既定をそれに」）を巻き戻さない**: ユーザーが自分の生成（成熟・毛穴・素人スナップ・30代前後）と目標のマーケット商品 SAMPLE（大きな瞳・小さな鼻・小さめの微笑・チーク・陶器肌・20歳前後）を提示。監査で判明した根因は **LoRA ではなく「素人スマホ写真のリアリズム」の固定配線**: ①`_KREA2_PHOTOREAL_CLAUSE`（`amateur smartphone photo, visible pores, not airbrushed, candid`）が常時末尾付与され、**FaceDetailer(512px crop) と 2pass の条件付けにも流れて顔を毛穴つきで描き直す**（最大の犯人）②**年齢アンカーに顔立ちの語彙がゼロ**（`fresh young face` のみ＝瞳/鼻/口/チークを指定する箇所がコード上どこにも無い構造的欠落）③`_CHAT_SYSTEM_KREA2` 本文指針と **few-shot 12 個が realism 語を強制**＝定数を変えても LLM が書き戻す ④cfg=1.0 で negative が inert＝`old, aged, wrinkles` が一切効いていない。**実装（`_gen_unified_bridge.py` KREA2_ENGINE・全て `krea2_idol` ゲート）**: (1)`_TUNE_RANGE` に `krea2_idol: (0,1)`（既定1）(2)仕上げクローズを **`_KREA2_IDOL_CLAUSE`**（`idol gravure photobook quality, flawless poreless skin, soft airbrushed finish, …`）へ分岐差し替え (3)**`_KREA2_IDOL_FACE_CLAUSE`**（瞳/鼻/口/チーク）を**年齢アンカーの直後**に前置（アンカー前置より先に本文へ足して順序を作る）(4)negative の `plastic skin` を `_KREA2_IDOL_NEG_SWAP`（`visible pores, skin blemishes, freckles…`）へ差し替え（cfg=1.0 では inert＝既定無害・`/tune krea2_cfg 1.2` で live）(5)`chat_turn_krea2` の `_full_system` **最後尾（extra_system 直前）** に `_idol_inject`＝「realism 語を書くな・few-shot 例の realism 語は無視・顔立ちは自動付与なので重複して書くな・衣装リアリティと生活感の背景は維持・ユーザー明示指定が最優先」。**守ること**: ①**positive に否定形（`no visible pores` 等）を書かない**（拡散モデルは否定を取りこぼし逆に描く＝実装中にテストで検出。平滑さは肯定形 `flawless poreless`、抑制は negative 側）②**スコープは顔と肌の仕上げだけ**＝衣装のコスプレ禁止/素材記述・日常シーンの生活感・`studio` 語の非導入は維持（SAMPLE も日常シーンで違うのは顔と肌だけ）③顔立ちクローズに**髪型/前髪・肌の色・体型・年齢の語を入れない**（ユーザー指定/年齢アンカーと競合）④few-shot（`_KREA2_TOOL_XML`）は書き換えない（native FC 抽出 `_KREA2_FEWSHOT` と連動＝破壊リスク）＝注入で上書きする方式 ⑤**`krea2_idol 0` で現行のリアル作風に完全復帰**（日常アダルトの生々しさが要る時用。機械検証済み: finish/顔クローズ/negative が従来と一致）。**単体テスト 12/12 PASS**（後方互換・順序・冪等・否定形ゼロ・realism 語ゼロ含む）。**Pod-1 デプロイ済み（md5 `8db3e1b4…` 一致）・Run All/Discord 実機未検証。Pod-2 据え置き。**
- **[Unified Bridge / Krea2] 顔LoRA 本人性の3ノブ（2026-08-13、ユーザー要望「顔LoRAが学習素材の顔にならない」）を外さない**: 診断（Pod-1 実データ）＝LoRA は正しく適用（s3000・HARUKIレシピ・Krea2キー `lora_unet_blocks_*_attn_gate`）だが本人性を打ち消す3要素＝①理想顔/量子化 ckpt（`1125 Asian Utopian INT8` 等）が顔を上書き＆効き低下 ②強度 0.8 ③FaceDetailer denoise 0.5 が顔を作り直し（`LoraLoaderModelOnly` は model のみ＝CLIP 非適用）。**最大の効きは操作**＝`/checkpoint krea2_turbo_fp8_scaled`（学習ベースに戻す）。コード（`_gen_unified_bridge.py` KREA2_ENGINE・全て gate 付き後方互換）: ①**`krea2_face_strength`**（既定 1.0・range 0.5-2.0）＝`_build_krea2_wf` の顔LoRA 強度 `_fl_s` に乗算（0.05-1.5 クランプ）＝積んだ顔LoRA全部を `/tune krea2_face_strength 1.3` で一括ブースト（`/lora add` 個別再設定が不要）②**`krea2_fd_preserve_face`**（既定 1）＝顔/追加 LoRA 適用時（`_applied_loras` 非空）に FaceDetailer denoise を **`krea2_fd_face_denoise`（既定 0.3）上限にクランプ**して顔の作り直しを弱め本人性保持（`/tune krea2_fd_preserve_face 0` で従来 0.5）③顔LoRA中に turbo 以外の ckpt だとプロンプトスポイラーに `/checkpoint krea2_turbo_fp8_scaled` 誘導ヒント（表示のみ・生成不変）。**守ること**: 既定 checkpoint を自動切替しない（RedMix/1125 は per-channel 選択・NSFW 用途あり）／`LoraLoaderModelOnly` の CLIP 非適用は Krea2 スタック設計＝WF 改造しない／**`_applied_loras` 空・`krea2_face_strength=1.0` で WF は現行と不変**（後方互換の砦）。`_TUNE_RANGE` に 3 キー追加（`/tune` autocomplete 自動列挙）。**Pod-1 デプロイ済み（md5 `ce418915…` 一致）・Run All/Discord 実機未検証。学習自体が浅い場合は別途 `synbai_krea2_lora_train_setup.ipynb` cell8 で 2000-2750 の最良 step を選別（現状 s1200 学習不足 / s3000 最終のみ）。**
- **[Unified Bridge / Krea2] 顔 LoRA 適用状態の可視化 3 点セットを外さない（2026-07-05、「顔 LoRA が効いてない」診断改修）**: ユーザー報告を調査した結果、**WF 配線は正常**（顔 LoRA は `_model_out` チェーンに入り、FaceDetailer/2-pass も顔 LoRA 込み `_model_out` を参照＝07-04 改修に順序バグなし。musubi 学習 LoRA の `lora_unet_*` キーは ComfyUI の Krea2 実装とモジュール名完全一致＝`blocks.N.attn.wq` 等、kohya 汎用マッピングで適用可能と一次ソース突合済み）だが、①`/lora` 選択が再起動で無言消失（B3/B4 再実装で解決）②顔 LoRA ファイル欠落時に `_build_krea2_wf` が**無言スキップ**（トリガーだけ入る）③適用有無が不可視、の 3 つが「効いていない/分からない」を生んでいた。対策: `_KREA2_LAST_FACE_LORA_STATUS`（applied/file_not_found/not_selected の 3-way、`_build_krea2_wf` が毎回設定 + 欠落時 print）→ `generate_krea2_discord` 戻り値 `face_lora_status` → chat/`/generate`/`/free` で file_not_found を Discord 警告（`⚠️ 顔LoRA が ...loras/krea2/ に見つからず未適用`）+ prompt スポイラーに `顔LoRA: {file} (strength s)` / `⚠️未適用（ファイル欠落）` / `なし` を常時表示。この status 設定・警告・スポイラー行を外さない（外すと無言スキップが再発し診断不能に戻る）。なお「載っているのに似ない」場合は LoRA 自体が浅い（06-29 の 320 step 相当）可能性＝HARUKI 07-05 レシピ（3000 step）で再学習が本命。切り分けは `/lora strength 2.0` A/B（変化あり=浅い / 変化なし=未適用）＋ ComfyUI ログ `lora key not loaded` 確認。
- **[Unified Bridge / Krea2] ZIT/Lumina2 LoRA を Krea2 エンジンで使わない**: `jp_idol_kira` / `zitpussy` / `uncutpenis` / `Breast-Slider` は Lumina2 アーキテクチャ専用で Krea2 にロード不可。Krea2 は独自 LoRA エコシステム（`Krea2-realism-V1` / `igbadie-krea2-turbo` / `Detailer-KREA2` / `k2-herpov-v2` / `krea2_nud3` 等）のみ使用。エンジン切替時に LoRA 互換を混同しない。
- **[Unified Bridge / Krea2] instruction prefix（`You are an assistant... <Prompt Start>`）を Krea2 プロンプトに付けない**: Krea2 は Qwen3-VL 4B text encoder が自然言語を直接処理する設計。Z-Image の Qwen3 向け指示応答プレフィックスを付けると追従が劣化する（HiDream と同じ理由）。
- **[Unified Bridge / Krea2] `EmptySD3LatentImage` を Krea2 WF に使わない**: Krea2 は通常の `EmptyLatentImage` を使用する。Z-Image の `EmptySD3LatentImage`（S3-DiT アーキ）とは異なる。混同すると生成が失敗する。
- **[Unified Bridge / Krea2] CLIPLoader の type は `krea2` を指定する（`lumina2` にしない）**: Krea2 の text encoder `qwen3vl_4b_fp8_scaled.safetensors` は `type="krea2"` で読む。Z-Image の `lumina2` を指定すると encoder ロードが失敗する。
- **[Unified Bridge / Krea2] Krea2 の既定ステップ数 12 を確認なしに変えない**: v2.0 参考WF に基づきステップ数を 8→12 に変更済み（2026-06-28）。`/tune krea2_steps` で 4-20 の範囲で調整可能だが、既定値 12 を勝手に戻さない。
- **[Unified Bridge / Krea2] `ConditioningKrea2Rebalance` を WF から削除しない**: NSFW 生成に必須の 12 タイムステップ重み付け（`1.0,1.0,1.0,1.0,1.0,1.0,1.0,2.5,5.0,1.1,4.0,1.0`）。削除すると explicit コンテンツの生成品質が大幅に低下する。`nova452/ComfyUI-ConditioningKrea2Rebalance` を CUSTOM_NODES から外さない。
- **[Unified Bridge / Krea2] setup で `ConditioningKrea2Rebalance` のソース1行修正（`per_layer_weights=plw`→`weights=plw`）を外さない（2026-06-30、node 6 TypeError 根治）**: このノードは `main()` が `scale_conditioning(conditioning, multiplier, per_layer_weights=plw)` を呼ぶのに関数定義は `scale_conditioning(structure, scale, weights=None)` ＝**引数名不一致**で、node 6 が**どの入力でも `TypeError: scale_conditioning() got an unexpected keyword argument 'per_layer_weights'` で必ず落ちる**。バグは `main()` 内で無条件＝WF 入力（`conditioning`/`multiplier`/`per_layer_weights` はノード仕様どおりで正しい）では回避不能。**`git update` だけでは不十分**（upstream `main` 自体が壊れている版があり、`reset --hard origin/main` しても直らない実機事象あり）。`_gen_unified_bridge_setup.py` は clone ループ後に `conditioning_rebalance.py` の `per_layer_weights=plw`→`weights=plw` を**直接書き換える**（該当1箇所のみ・冪等・最新 main が修正済みなら no-op）。この source patch を外さない。clone ループ自体も「既存なら `git fetch`→`reset --hard origin/{デフォルトブランチ}` で更新」（旧 `⏭️` スキップは壊れた commit を固着させ bundle にも残すため戻さない）。**bridge も自己修復する（2026-06-30 強化）**: `_gen_unified_bridge.py` の cell 2 が bundle 展開直後に同じ source patch（`_rebal_py` の `per_layer_weights=plw`→`weights=plw`）を適用する。これにより **古い bundle（patch 前に作られた版）を復元しても、bridge cell 2→cell 3（ComfyUI 再起動）で node 6 が必ず正しくなる**＝bundle の鮮度・アカウント・古い setup ノートに依存しない。**従って live 修復の正攻法は「bridge cell 2→cell 3→bot を再実行」**（旧注記「cell 2 を再実行しない」は self-heal 導入で撤回。再実行しても bridge が即 patch するので安全）。setup を回し直して bundle を作り直すのも有効だが必須ではない。診断は ComfyUI サーバーログ `/content/comfyui_unified.log` の `!!! Exception during processing !!!` 以降（bot kernel の `_wait_for_completion_image_krea2` トレースバックは messages を再 raise しているだけで真因は出ない）。**bridge cell 2 の self-heal ブロック（`_rebal_py` 書き換え、bundle 展開直後）を外さない**（外すと古い bundle で node 6 TypeError が再発する）。
- **[Unified Bridge / Krea2] `SeedVarianceEnhancerKrea2Turbo` を WF から削除しない**: CFG=1.0 環境では seed を変えても conditioning が同一のため出力が類似する。このノードが conditioning テンソルにノイズを注入して seed 多様性を確保する。削除すると同一プロンプトで同じような画像しか出ない。`Krea2/ComfyUI-SeedVarianceEnhancer/` を bundle から外さない。
- **[Unified Bridge / Krea2] 2-pass の Pass 2 positive は `['6', 0]`（ConditioningKrea2Rebalance 出力）を使う。SeedVarianceEnhancer `['8', 0]` に変えない（2026-06-27）**: Pass 2 はリファインなので SeedVariance のランダムノイズが入ると出力がブレる。`_model_out`（LoRA チェーン末尾）は Pass 2 にも使う（LoRA 効果維持）。2-pass ノード ID は '30'-'33'（LoRA チェーン '20'-'25' と非衝突）。**`krea2_2pass` は 2026-06-29 にユーザー指示で既定 OFF→ON（`int(t.get('krea2_2pass', 1))`）。常時 2-pass リファインが走る。確認なしに既定 OFF（0）へ戻さない**（`/tune krea2_2pass 0` でチャンネル別に無効化は可能）。
- **[Unified Bridge / Krea2] FaceDetailer 復活（2026-07-04、ユーザー指示で 06-28 の削除を撤回）+ Wan2.1 VAE 精細化を外さない**: リアルフォト×フルアダルト強化。**真実のソースは `_gen_unified_bridge.py` の `_build_krea2_wf`**、後処理チェーンを最終 `VAEDecode(node '11')` と `SaveImage(node '12')` の間に注入（`_img_out` 変数で最終画像ソースを管理し `wf['12']['inputs']['images']` を張り替え）。順序 = **node11 decode → FaceDetailer → [Wan VAE encode→VAEUtils_VAEDecodeTiled 2x→ImageScaleBy 0.5]→ SaveImage**。
  - **B. FaceDetailer（既定 ON、`krea2_face_detailer`/`krea2_fd_denoise`）**: `UltralyticsDetectorProvider`（`bbox/face_yolov8m.pt`）+ `FaceDetailer`（SAM 不要設計、Z-Image node70/71 と同パラメータ: steps 9 / cfg=krea2_cfg 継承 / feather 40 / guide_size 512 / bbox_threshold 0.5 / bbox_dilation 10 / bbox_crop_factor 3.0）。配線 image=_img_out / model=`_model_out` / clip=`['2',0]` / vae=`['3',0]` / positive=`['6',0]` / negative=`['7',0]`。**denoise = `krea2_fd_denoise` 既定 0.5（ユーザー実測で Krea2 は 0.4〜0.8 が良い、range 0.0-0.8）**。`krea2_face_detailer=0` or denoise=0 で非挿入。**必要な Impact-Pack/Subpack と face_yolov8m.pt は既存共有（新規 DL なし）。ただし `face_yolov8m.pt` の実在ゲートあり＝未配置なら graceful skip（/prompt を落とさない）＝このゲートを外さない**。
  - **A. Wan2.1 VAE 2x 精細化（既定 OFF トグル `krea2_hair_vae`、`krea2_hair_vae_keep2x`）**: HARUKI（HARUKI_MIX 作者）の知見＝Krea2 の髪質感の弱点は Qwen VAE のせい。spacepxl の `ComfyUI-VAE-Utils`（`VAEUtils_CustomVAELoader` + `VAEUtils_VAEDecodeTiled` upscale=-1 auto 2x, tile 512/overlap 64）+ VAE `Wan2.1_VAE_upscale2x_imageonly_real_v1.safetensors`（508MB、`huggingface.co/spacepxl/Wan2.1-VAE-upscale2x`、setup の CUSTOM_NODES/MODELS に追加済み・**要 setup 再実行**）。配線 = 現画像を core `VAEEncode`（Wan VAE）で再エンコード → `VAEUtils_VAEDecodeTiled` で 2x デコード → `ImageScaleBy` 0.5 で元サイズ（`krea2_hair_vae_keep2x=1` で 2x 維持）。**VAE ファイル実在ゲートあり＝未配置なら graceful skip**。**core ノードでは代替不可（latent 空間ニューラルアップスケーラー）＝ComfyUI-VAE-Utils が必須**。**配線は spacepxl 未文書の cross-model 適用（推論）＝実機で1回検証要**。既定 OFF なのは配線未検証のため、`/tune krea2_hair_vae 1` で opt-in。
  - **negative は cfg=1.0 で inert のまま（ユーザー選択で cfg 据置）**。破綻抑制は positive 規律（scene_type 降格・photoreal clause）に依存。既存 good 設計（2-pass / SeedVariance / 年齢アンカー / realism LoRA / RedMix）は不変。Colab 実機未検証。
- **[Unified Bridge / Krea2] エラー根治3系統（2026-07-08、RunPod 実機エラー多発への恒久対応）を巻き戻さない**: RunPod 2本立て運用で FaceDetailer 400・コンテナディスク満杯・生成失敗時 UX 悪化が連続発生 → 根治。**真実のソース＝base `synbai_discord_bridge.ipynb`（cell2/cell4）+ `_gen_unified_bridge.py`（KREA2_ENGINE）+ `_compat_block.py`。generator 再生成で unified に伝播**。Colab/RunPod 実機未検証。
  - **A. ノード実在ゲート（`missing_node_type` 400 の根治）**: base cell4 に `/object_info` を1回叩く共有プローブ `_AVAILABLE_NODE_TYPES = set(...)` + `_node_ok(nt)`（**プローブ失敗＝空集合時は True を返し従来挙動を壊さない**）を追加（Z-Image の `_CONTROLNET_AVAILABLE` を一般化）。`_build_krea2_wf` の全動的ノード挿入をゲート: FaceDetailer/UltralyticsDetectorProvider（`face_yolov8m.pt` 実在ゲートに `_node_ok('FaceDetailer')` を AND）/ VAEUtils_*（VAE ファイル実在ゲートに AND）/ **中核の ConditioningKrea2Rebalance(node'6')・SeedVarianceEnhancerKrea2Turbo(node'8')**（現状ゲート皆無だった）。**中核ノード skip 時は positive 配線を上流へ張り替える**: `_rebalance_src`（Rebalance あり=`['6',0]`／無し=前段`['5',0]`）・`_pos_src`（SeedVariance あり=`['8',0]`／無し=`_rebalance_src`）を持ち回り、KSampler'10'/Pass2'33'/FaceDetailer'fd' の positive を張り替える（skip/非skip 両経路で dangling 0 を検証済み）。起動レポートに `[Krea2 nodes] ...=ON/OFF` print。**この node-gate と再配線を外すと bundle が古い Pod で全生成が 400 に戻る**。`_node_ok` を「空集合で False」にしない（プローブ失敗で全生成停止する）。
  - **B. RunPod 環境堅牢化（ディスク満杯・apt 索引空の根治）**: base cell2 の uv/pip install 全6件に `--no-cache-dir`、install 前に `rm -rf /root/.cache/pip /root/.cache/uv`（pip キャッシュ実測3.1GB が 5GB コンテナディスクを圧迫 → `No module named 'discord'`+保存不可の根治）。`_compat_block.py` COMPAT_DRIVE の rclone apt install に update リトライ（zstd と同パターン、curl-first 経路は不変）。setup generator cell2 の pip 2件にも `--no-cache-dir`。**これらを外すと 5GB コンテナディスクで再発**。既存の zstd update リトライ・`typing_extensions>=4.14`・torch guard は維持。**注意: uv の `--no-cache-dir` はフラグ受理を RunPod 実機で要確認**（拒否時は uv 系のみ `--no-cache` に差し替え。`rm -rf` 掃除が保険）。
  - **C. 生成 UX / エラー処理**: (1)**致命エラーで hop ループを止める** — `chat_turn_krea2` 生成ループで `_fatal_abort` を初期化し、連続失敗中断（`if not _results and _fail_streak>=2`）で `True`、`if not _results:` のスロット返却 `_gen_calls -= 1` を `not _fatal_abort` でガード。→ `_gen_calls>=1` のまま hop break、「ツール呼び出しが5周を超えました」の誤発火とリトライが消える（回復可能な引数ミス失敗は従来どおりスロット返却）。(2)**エラー文言変換** — `_submit_workflow_krea2` の raise で `_krea2_explain_prompt_error()`+`_KREA2_NODE_HINTS` が `missing_node_type`/`node_errors` からノード名を抽出し「○○ ノード未導入 → `/tune krea2_face_detailer 0` で回避 or setup 再実行」の案内に変換（生 JSON 先頭200字も添付、OOM 等は従来 raise）。(3)**`/tune` autocomplete のエンジン別フィルタ** — generator の repl_once で unified 側のみ `_resolve_engine` で krea2 チャンネルは `krea2_` キー・z_image は非 krea2 キーに絞る（`globals().get('_resolve_engine')` ガードで base standalone は全表示フォールバック、`[:25]` 上限維持）。`_fatal_abort`・`_krea2_explain_prompt_error`・autocomplete フィルタを外さない。
- **[Unified Bridge / Krea2 + base] 生成発火・会話・トリガー根治（2026-07-08、「キューが入らない/会話がかみ合わない/トリガーが違う」の一括根治）を巻き戻さない**: 4エージェント並列調査で 3 症状が判明。**真実のソース＝`_gen_unified_bridge.py`（KREA2_ENGINE, A/B/C/D1krea2/D2）+ base `synbai_discord_bridge.ipynb`（cell4 `_inject_trigger` の D1z/D3、`_to_native_messages` の B1）。generator 再生成で unified に伝播。Colab/RunPod 実機未検証**。
  - **A. 生成発火の確実化（`chat_turn_krea2` の tool-call 無しブロック）**: 旧実装は生成意図リトライが**キーワード・ホワイトリスト方式**で狭く、「水着」「おまかせ」「一枚（漢数字）」「エロいの」等が素通り→キューが入らなかった。修正: `_gen_kw_strong` を明示生成語＋依頼語に拡張＋数量正規表現に**漢数字**（`[一二三四五六七八九十百]`）追加、`_gen_kw_signal`（水着/おまかせ/エロ/裸/制服/ポーズ 等の名詞シグナル）を新設して `_hop==0` で 1 回 nudge（名詞だけは native forced しない＝雑談誤爆回避）、強語/bot コミットは `_hop<2`＋native forced。この意図判定の拡張を狭いホワイトリストに戻さない（戻すと弱い依頼でキューが入らない再発）。native forced が効かない Hermes(XAI 無し)経路でも nudge で発火させる。
  - **B. 会話の巻き戻り・繰り返し根治**: (B1) native FC 履歴の孤立 tool_call プレースホルダを `(結果なし)`→**「(前回のツール呼び出しは処理済み。失敗ではないので同じ生成を繰り返さないでください)」**に変更（`(結果なし)` は「失敗した」と読めて巻き戻り＝同じ生成の繰り返しを誘発していた）。`_to_native_messages_krea2`（generator）と base `_to_native_messages`（Z-Image、3 箇所）の両方。`(結果なし)` に戻さない。(B2) `_prune_history_krea2` を 20→**30 ターン**、`_k2_pairsafe_trim` を 40→**60 件**に統一（長い生成バッチで古いユーザー指示がすぐ押し出され「さっき言ったのに忘れる」を緩和・相棒の文脈継続）。両者を不一致に戻さない。
  - **C. `_CHAT_SYSTEM_KREA2` 再構成（指示追従・相棒感の改善）**: 旧実装は実効約2.5万字で「最優先/最重要/必読」が 8 個あり相互に優先を主張して矛盾（多様化 vs 指定維持、提案 OK vs 提案抑制の三重矛盾）→ LLM の指示追従が低下。修正: **冒頭に【判断の優先順位】決定木を単一権威として追加**（①明示指定=忠実 ＞ ②修正指示=最小差分 ＞ ③おまかせ=日常フルアダルト多様化、④生成依頼は必ず generate+相棒コメント1行。「矛盾したらこの順位が最優先」）、最重複の【会話モード】＋【返事の鉄則】を1つの【会話ルール（即実行・返事・提案）】に統合（提案の三重矛盾を解消）。**冗長な instructional 節のみ圧縮し、カタログ系（40衣装売れ筋/サブカル/プチプラ/ポーズ/構図/日常アダルトシーン/表情/訳語例/身体ディテール）＝多様化素材は「消すな」指定のため保全**。`_KREA2_TOOL_XML` few-shot は保護外で冗長な 2 例（pov 単体・もう5枚）のみ間引き（おまかせ10種/きらとの朝/身体ディテール/修正指示/地雷系 の保護 few-shot は温存）。決定木・会話ルール統合を戻さない。generate_krea2 の tool description に「呼ぶ前に相棒コメント1行＝bare tool_call 禁止」を追記（native FC は `_KREA2_FEWSHOT`＝`Example (` 以降しか受け取らず MANDATORY 行が届かないため、tool description と決定木の両方で担保）。
  - **D. トリガー誤注入修正（3種）**: (D1) 重複ガードを**部分一致→トークン境界一致**に（krea2 は `_trigger_present` ヘルパー、z_image base は `_inject_trigger` 内 `_tok_present`）。部分一致だと `kira,` が本文の `akira`/`manuscript` に誤マッチして注入がスキップされ「指定トリガーが入らない」事故になっていた。(D2) `/lora` 確定メッセージと生成 prompt スポイラーに**実際に注入するトリガー語**を表示（未登録 krea2 LoRA はファイル名から導出＝`_krea2_resolve_face_trigger` と同じ解決を `/lora` でも使う。表示と実注入の食い違いを解消）。(D3) z_image は `/lora` で顔トリガーを選んだとき **variant 既定の顔トリガー（`DISUKE,`/`jp_idol_kira,`）を除去して置換**（`triggers = [t for t in triggers if t in ('zitpussy,', 'anus,')]` で `zitpussy,`/`anus,`＝Node46 は必ず残す）。旧実装は顔 LoRA を変えても variant 固定トリガーが居座り「間違ったトリガーが注入される」原因だった。standalone base bridge は face_trigger=None なので D3 分岐は発火せず挙動不変。トークン境界一致・トリガー可視化・variant 置換（zitpussy/anus 保全）を戻さない。
  - **未対応（意図的）**: base Z-Image `chat_turn` の生成発火拡張と `_CHAT_SYSTEM`（z_image）圧縮は本改修では未適用（既定エンジンは Krea2 のため）。
- **[Unified Bridge / Krea2] シチュ・ストック（Phase 2、2026-07-08）を崩さない**: 「おまかせの被り防止＋100パターン蓄積＋『新しいシチュ考えて』で追加」の要望対応。**真実のソース＝`_gen_unified_bridge.py` の KREA2_ENGINE（cell5）＋ NEW_COMMANDS（c8）。Colab/RunPod 実機未検証**。設計:
  - **永続化**: キャラ別 Drive JSON `scene_pool_{char}.json`（`{scenes:[str], used:[str]}`、`market_cache` と同じ atomic write パターン）。char キー = `_scene_char_key(channel_id)` = 常に `'default'`（連載モード撤去・2026-07-14 で全チャンネル共有プールに簡略化）。揮発キャッシュ `_scene_pool_cache`。空プールは `_SCENE_POOL_SEED`（30 件・日常アダルト主軸＋衣装バリエ）で自動初期化＝おまかせが即使える。FIFO 上限 `_SCENE_POOL_CAP=120`。
  - **pick（被り防止の核）**: `_scene_pool_take(char, n)` が**未使用**シチュを n 件ランダムに取り出し `used` にマーク（セッション横断で被らない）。未使用が n 未満になったら `used` をリセットして再循環。おまかせ検出時だけ発火（`chat_turn_krea2` で `_omakase` 正規表現＝おまかせ/いろいろ/色々/バリエ/なんか/適当/ランダム 等）→ 数量指定があれば pick 数に反映（8〜25）→ `_scene_inject` を `_full_system` に注入（`_CHAT_SYSTEM_KREA2` の直後。連載モード撤去前は `_chara_inject` の直後だった）。**明示テーマ指定（「地雷系で5枚」等）はストックを引かない**＝優先順位①明示指定を尊重（`_omakase` に該当しないため）。
  - **追加**: `_scene_pool_add(char, scenes)`（正規化・**重複排除**（case-insensitive）・4 文字未満スキップ・FIFO 120）。LLM ツール **`add_scene_ideas`**（`_KREA2_TOOL_XML` に array パラメータ `scenes` で追加、非生成＝1ターン1生成ガード対象外、`_krea2_build_openai_tools` が native tools に自動同期）＝「新しいシチュ考えて/ストック増やして/◯個考えて」で LLM が呼ぶ。dispatch は `elif _name == 'add_scene_ideas'`（生成スロット非消費）。
  - **スラッシュ 3 個追加（39→42）**: `/scenes`（状況+サンプル表示）/ `/scenes_add ideas:`（; か改行で手動追加）/ `/scenes_reset [all]`（既定=使用済みリセット / all=True で種に戻す）。NEW_COMMANDS（raw 文字列 c8）内・実行順は cell5→c8 なので `_scene_pool_*` 参照可。
  - **守る**: pick の「未使用優先＋一巡リセット」を「毎回全体からランダム」に戻さない（被り防止が消える）。おまかせ以外でストックを引かない分岐（明示指定尊重）を外さない。`_SCENE_POOL_SEED` の 30 件は空プール救済＝空配列にしない。`add_scene_ideas` を生成ガード対象（`_HEAVY_TOOLS`）に入れない（クエリ系）。単体テスト済み（char keying/種30/take非重複/rotation/dedup/永続化/FIFO 120 全 pass）。**将来**: 未使用が低下したら自動でバックグラウンド LLM 補充（現状は手動「新しいシチュ考えて」）は未実装。
- **[Unified Bridge] ckpt アーキ自動判定（2026-08-11、「Drive に入れた ckpt/LoRA を新しいものも認識」対応）を外さない**: 従来の名前パターン判定（`_KREA2_CKPT_PATTERNS` 包含 / `_NON_ZIT_PATTERNS` 除外）は ①名前に krea2 等を含まない新規 Krea2 系 ckpt が `/checkpoint` に出ない ②ZIT版 harukiMIX_zit2603 が 'haruki' マッチで Krea2 側に誤表示 ③hidream が Z-Image リストに混入（unified の `_NON_ZIT_PATTERNS=('krea2',)` 置換で hidream 除外が消えていた）という穴があった。修正（真実のソース `_gen_unified_bridge.py`）: cell4 に **`_ckpt_arch_probe(path)`**（safetensors ヘッダのキー構造で判定。**ZIT/Lumina2=`cap_embedder.`/`adaLN_modulation`、Krea2/Qwen-Image=`.attn.gate.`/`attn.qknorm`＝Pod-2 実機ヘッダ7本で確定した signature**）+ **`_scan_ckpts_by_arch(arch)`**（判定不能は名前フォールバック・hidream 除外）を注入し、`_pick_default_ckpt` の files / `AVAILABLE_CKPTS` / KREA2 の `_KREA2_AVAILABLE_CKPTS`（try/except フォールバック付き）を全てこれ経由に。**LoRA は元々 `/lora` autocomplete が都度 listdir＝新規自動認識**、モデルコピー（cell2）も全走査＝Drive に置けば次回 Run All で自動反映。signature を変える時は実ヘッダで再確認。稼働中に Drive へ足した分は Run All（コピー）が必要な仕様は不変。Colab/RunPod 実機未検証。
- **[Unified Bridge] 2 アカウント運用 / Colab 全ローカルコピー / 安定化・品質・停止機構（2026-08-15〜17 の一連）を巻き戻さない**: daisuke（synbai311 Colab → rayout Drive）と suzuki（rayout Colab → synbai311 Drive）の 2 セッション運用で起きた事故と対処。

  **(1) Drive の同名衝突（08-15 に真因確定）**: synbai311 root に同名「synbai」が 2 つ（実フォルダ **B `1Lzsdq…`** + rayout を指すショートカット **A `1D5OLPKo…`**）あり、rclone が非決定的に解決して **suzuki の生成がショートカット経由で rayout 側に着地**していた（物証: rayout 側 `C/unified_bridge/outputs` に synbai311 所有の `2026-08-10`/`08-11` が混入）。rclone 公式（https://rclone.org/drive/）どおり **`--drive-skip-shortcuts` は既定 false でショートカットを辿り、mount 経由の削除はリンク先を消す**。対処＝①ショートカット A を **`_rayout_link`** にリネーム（同名衝突の解消。ショートカットを作るコードは存在しないので復活しない）②両 generator の rclone mount flags に **`--drive-skip-shortcuts`** を追加（`_gen_unified_bridge.py` / `_gen_unified_bridge_setup.py`）③`SYNBAI_PROJECT_DIR` env override で `PROJECT_DIR` を切り替えられるようにした（先頭に `os.environ['SYNBAI_PROJECT_DIR']=...` の config セル 1 個。**base cell1 は `_secret` 定義が override より後なので `_secret` 化しない**）。当初案の「空フォルダ rename + `rclone copy --drive-server-side-across-configs` で 225GB 複製」は**誤診で不要**（B が既にモデル一式を持つ）。
  **⚠️ 現況（2026-08-17 に rclone で実測・要対処）**: synbai311 の実フォルダは **`synbai` に戻されており**（`synbai_suzuki` ではない）、**rayout root には `synbai` が 2 つ**（B が共有で入っている + rayout 自身のフォルダ）。その結果 **`gdrive:synbai/unified_bridge` と `gdrive311:synbai/unified_bridge` が同一フォルダ（B）に解決する**（`outputs` の 38 件 listing が完全一致）＝**Drive レベルの分離は現在効いていない**。よって過去に記録した「`PROJECT_DIR="synbai_suzuki/unified_bridge"`」「分離成功」は**現況と不一致**。恒久対処は **rayout 側の重複 root フォルダ名の解消**（未実施・ユーザー判断）。
  **してはいけない**: B と `unified_bridge` を勝手に rename/削除しない（`PROJECT_DIR` とズレて全滅）／**rclone mount 経由でショートカット配下を削除しない**（リンク先の実体が消える）／2 セッションを同一フォルダのまま同時起動しない（`outputs/{date}/` の連番衝突・`session_state.json` の奪い合いで設定消失/JSON 破損が再発）。

  **(2) Colab のモデル配置＝「入るだけ全部ローカル実コピー」（Part H・08-16 実機根治）**: 08-14 の容量対策で `diffusion_models`/`text_encoders` を **dir 丸ごと symlink** にしたため、`/checkpoint` で選んだ ckpt が symlink のままだと rclone FUSE 越しの読み込みが 15 分を超え **`_wait_for_completion_image_krea2` の 900 秒タイムアウトで 1 枚も生成できない**事故になった（症状は `⏳ ComfyUI 応答待ちで失敗 [N/5]` の 15 分間隔連発。原因は hot コピー対象を「`RedMix があれば RedMix、無ければ turbo`」と決め打ちしていたことで、ユーザーが `/checkpoint` で選んでいた `1125Krea2AsianUtopian_v20.safetensors` が symlink のまま残っていた）。現行＝cell2 が優先順（①`{DRIVE_BASE}/outputs/session_state.json` の `krea2_checkpoint_by_channel`/`krea2_checkpoint`/`checkpoint` の全値＝前回使った ckpt を最優先・JSON 破損は try/except で無視 →②RedMix/turbo →③`text_encoders` 全部 →④残り `diffusion_models` をサイズ昇順）で**ファイル単位に実コピー**し、`free - size < RESERVE(15GB)` のときだけ per-file symlink にフォールバックする。冪等（サイズ一致 skip）／旧 dir 丸ごと symlink は `islink` 検出で実 dir に昇格／コピー失敗は symlink フォールバック／symlink に残った名前を起動時に列挙。加えて **`_ensure_model_local(name, subdir)`**（旧 `_ensure_ckpt_local(name)` を E12 で汎用化。`diffusion_models` だけだと text_encoders が symlink 残りで 900 秒事故が再発するため）が生成直前（`_build_krea2_wf` の前）に `ckpt_override or _KREA2_MODEL` を実体化する（`.part` はユニーク名＋ファイル単位ロック＋サイズ検証、孤児 `.part` は cell2 起動時に掃除、空き不足なら skip して続行し生成を止めない）。通知は `_KREA2_LAST_CKPT_MATERIALIZED` → 結果 dict `ckpt_materialized` → 「📦 初回のみモデルをローカル展開しました（次回から高速）」＋**開始時にも 1 行**。
  **してはいけない**: **hot 決め打ち（`_hot_ckpt`/`_HOT`）に戻さない**／**RESERVE 15GiB の予約を外さない**（ENOSPC でセッションごと壊れる）／`_ensure_model_local` の呼び出しを外さない（cell2 で入り切らなかった分の保険。**Z-Image 経路からは呼ばれない**ので Z-Image を使うなら未対策のまま）／**dir 丸ごと symlink に戻さない**（元設計はローカル実コピー）／RunPod（`not IS_COLAB`）は全コピーのまま不変。**根本原因はモデル総量**（2 アカウント計 330GB）で、減らせばこの回避策の連鎖ごと不要になる。

  **(3) 安定化 C-1〜C-6（`_patch_remote_stability.py`）**: **C-1** `_scan_ckpts_by_arch` は probe=None かつ名前が曖昧なら **`'both'` 扱いで両アーキ候補に含める**（z_image への誤分類で Krea2 の `/checkpoint` から脱落するのを防ぐ）+ 名前 hint に `haruki`/`darkbeast`。**C-2** `_submit_workflow`/`_submit_workflow_krea2` は **timeout 30→300 + Timeout/ConnectionError のみ 3 回リトライ（backoff 10/30s）+ client_id にナンス（pid+ms）**、タイムアウト後は `_find_queued_pid`/`_krea2_find_queued_pid` が **/queue+/history を client_id 照合して二重投入を防ぐ**（ComfyUI は POST の client_id を extra_data に持つ＝5 要素タプルの [3]）。**C-3** `_comfy_watchdog` は**プロセス死（閾値 2）と HTTP 無応答（閾値 8＝約 4 分・cold load を殺さない）を別勘定**にし再起動理由を明示、`_get_queue_count` の timeout 5→20。**C-4** Krea2 生成ループは Timeout/ConnectionError を `_fail_streak` に数えず `_transient_streak` で別管理（未成功で 5 連続のみ中断）＝一過性でバッチを落とさない。**C-5** cell2 の ultralytics を**依存ごと導入**（torch/torchvision/torchaudio は現行版に constraints 固定＝CUDA を壊さない）+ `numpy<2` 再 pin + サブプロセス実 import 検査（`--no-deps` だと Impact-Subpack import 失敗 → `UltralyticsDetectorProvider` 未登録 → **FaceDetailer が無言 OFF**）+ `_KREA2_LAST_FD_STATUS`（applied/disabled/node_missing/model_missing）→ 結果 dict `fd_status` → 「顔補正なしで生成」1 行通知。**C-6** `_save_session_state_sync` の `.tmp` を **`.{os.getpid()}.tmp`**（二重マウント時の衝突/破損回避）。**これらを戻さない。** base 編集は `_gen_unified_bridge.py` の repl_once アンカー（`'chat_history': hist,` / `'model_key': {...}` / `def _save_session_state_sync():` / `_ultra_drive=` / cell3 launch `--listen`）と**非衝突**を保つ（衝突すると再生成が assert 失敗）。

  **(4) 写真クオリティ（AI 感の除去・追記③⑤）**: ①`_KREA2_NEGATIVE_BASE` から **`noise, grain, compression, chromatic aberration` を撤去**（写真の実在感そのものを消しており positive の `slight sensor noise` と自己矛盾。`krea2_cfg` を上げると live になる）②idol の negative swap（`plastic skin`→`visible pores, freckles, amateur snapshot`）を廃止し `plastic skin` を negative に戻す（`_KREA2_IDOL_NEG_SWAP` は**未使用のまま残置**＝ロールバック用）③`_KREA2_IDOL_CLAUSE` の `flawless poreless skin`/`soft airbrushed finish`/`glossy` 等を**実在感語**（`natural skin texture with visible fine pores, subtle skin tone unevenness, slight sensor noise, not airbrushed, not retouched`）に置換＝**顔の可愛さは維持・肌はフォトリアル**のハイブリッド ④`_KREA2_IDOL_FACE_CLAUSE` から `doll-like` 撤去 ⑤**光学・ライティング語を新設**（`backlit`/`rim light`/`lens flare`/`bokeh`/`depth of field`/`vignette`/`film grain` が**コードに 1 語も無く**、常時付く光の指示が `soft flattering light`（平板な順光）だけだった）→ `_KREA2_IDOL_CLAUSE` に `shot on a fast prime lens, shallow depth of field with soft background bokeh, natural vignette, filmic tonality with gently rolled-off highlights` を追加、`soft flattering light`→**`soft directional light`**（`crisp focus on the face` と実在感語は維持）、光の語彙を逆光/半逆光（`strong backlight with hair rim light and lens flare`／`backlit haze with veiling glare`／`rim-lit silhouette`）を筆頭に自然光 6（golden hour/overcast/window side light/dappled/midday hard/north-facing）+ 室内夜 7 へ拡張（**「方向＋硬さをセットで書く」「逆光は光源が背後に来る場面のみ」の場面適合ガード付き＝逆光を全生成に強制しない**）、多様化軸に「カメラアングル×ライティング」を追加＋同じアングル・光の 2 連続禁止 ⑥**濡れ肌の書き方を明示**（`wet skin with water droplets`/`beads of water running down`/`damp skin`/`glistening wet skin` を使い、`glossy/oily/shiny skin`・`airbrushed` は書かない）⑦**ランタイム gloss sanitizer `_krea2_strip_gloss`**（LLM が艶語を書いても物理除去。**艶形容詞は肌系名詞に係るときだけ**除去し `lip gloss`/`oiled body`/`glistening sweat`/生地の shiny は保護。`glistening`/`dewy` を艶 ADJ から外して `_KREA2_WET_ADJ` に分離し「加工の艶だけ消し濡れている事実は残す」（`shiny glistening oily skin`→`glistening skin`）。`_KREA2_SKIN_NOUN` から `sheen`/`highlights?` を外し `skin sheen` の肌明示形のみ対象に＝`specular highlights`/`rim highlights`/`bokeh highlights` を巻き添えにしない。否定形 lookbehind で `not airbrushed skin`→`not skin` の破壊も修正。除去時はスポイラーに `🧽 艶語を除去`）⑧`_idol_inject` は「realism 語を書くな」→「**肌はフォトリアルで書け・艶語禁止・写真語推奨**」に反転し、**few-shot の後ろ**に置く（`_full_system` 側だと few-shot の `photorealistic` 連発に打ち消される構造バグ）⑨顔 LoRA は `/checkpoint krea2_turbo_fp8_scaled`（学習ベース）が最大の効き。`_krea2_resolve_face_trigger` がマーカー非該当ファイル（`Krea2-realism-V1.safetensors` 等）の**ファイル名をトリガーとして prompt 先頭に注入**していたのを None 返しに修正 ⑩~~`low angle`/`M-leg` はコード内 0 箇所＝アングル偏りはユーザー明示指示由来でシステム起因ではない（売れ筋構図のローアングル比と売れ筋ポーズ順だけ均等化）。~~**【2026-08-18 訂正・この⑩は誤り】**: 実測（バックアップ 5 世代照合）で **売れ筋構図/カメラ行は一度も変わっておらず、変わったのは売れ筋ポーズ順だけ**（08-16 に M字開脚を 5 番目へ移動→先頭が `四つん這い(背面+お尻突き出し)` になった）。「均等化した」は不正確。しかも**アングル偏りはシステム起因だった**（コードが常時 629 字の顔句でユーザーの本文を挟み、`crisp focus on the face`×`full body` の矛盾で全身が捨てられていた）。→ 2026-08-18 のカメラアングル機械注入エントリ（下記）で根治。**守ること**: 場面適合ガードを外さない／sanitizer は加工の艶のみ除去し `specular/rim highlights`・濡れ肌は残す（保護語を外さない）／`luster`/`radiant complexion` は sanitizer が消すので禁止リストに残す（外すと「書いて黙って消される」矛盾が復活）／`<tools>...</tools>` スキーマと `Example (` 書式を壊さない（`_krea2_build_openai_tools` が壊れると native FC が死ぬ）。**効かないときの A/B 順**＝`krea2_cfg` 1.0↔1.2 → negative の `blurry, out of focus` を被写体限定へ（未実装）→ `krea2_2pass 0` → ckpt 比較。**即効ノブ**＝`/checkpoint krea2_turbo_fp8_scaled`・`/tune krea2_cfg 1.0`（2.0 は焼き付き・推奨 1.0-1.3）・`/lora_clear`・`/tune krea2_fd_denoise 0.3`・`/tune krea2_variance_strength 0`・`/engine z_image`。なお FaceDetailer 既定 `krea2_fd_denoise` は **0.5→0.35**、preserve-face クランプは条件から `_applied_loras and` を外して **LoRA 無しでも適用**（別人化の常時要因）、LoRA チェーン合計 strength>2.0 or 4 本超はスポイラーに警告（silent クランプしない）、`/checkpoint` で非 Krea2 arch を選んだら警告。

  **(4b) 生成発火の判定（tool gating の系譜）**: 「勝手に生成する」対策として grok の自発生成（`tool_choice='auto'` で毎 hop `tools=_NL_TOOLS_KREA2` 常時）を**tool gating**（hop 前に `_explicit_gen=_gen_strong` を計算し、非明示メッセージでは tools から `generate_krea2` を除外）で止めた。その後**修正指示まで非明示判定になり再生成できない**リグレッションが出たため **`_explicit_gen = (明示語 or 数量) or (修正語 and 直近生成あり)`** に拡張（修正語 17 語・`その` は誤爆のため不採用／直近生成は `_pending_images` の当該 channel + `hist` の `generate_krea2` tool_calls の 2 経路＝**30 枚超サマリー分岐で `_register_image` を通らない穴**も塞ぐ／**修正語は tools 掲載＋nudge のみで forced tool_choice は広げない**＝precision 維持）。`_gen_retry` は `_gen_strong`/`_bot_commit` のみを見る（汎用語の `_gen_kw_signal`/`_gen_signal` は廃止）。**現在この gating と後述のターン中断ガードは `ENABLE_TOOL_GATING` / `ENABLE_RUNAWAY_GUARD` の 2 フラグで既定 OFF**（別エントリ参照）＝**明示生成語の forced は残す**（取りこぼし＝キューが入らない再発防止）。破綻の主因は WF/プロンプト層＝**ノート本体の再配送で直る**（bundle 更新は品質ノードが丸ごと欠落したとき、つまり起動時に `[Krea2 nodes] OFF` が出たときだけ setup 再実行）。

  **(5) 停止機構と「嘘の成功」の根絶（追記⑥ P0〜P5・スラッシュ 45）**:事故＝**LLM が `krea2_turbo_2pass_2pass_…` と伸びる存在しないキーで `set_tuning` を連打し `/cancel` も Colab Stop も効かない**。真因は **`_set_tuning` は不明キーを拒否していたのにハンドラが戻り値を捨てて「設定しました」と嘘の成功を返していた**こと＝**バグクラス「ツールの実行結果を検証せず LLM に成功を返す」**。**P0**: `/stop` 新設＋`/cancel` も中断フラグ（`_abort_by_channel`）を立て、hop ループ先頭と生成バッチの各枚先頭で確認して break（生成済みは捨てず後処理へ・フラグはターン開始時クリア・通知は 1 ターン 1 回）／**sanitizer の O(n²) を同時修正**（87,500 字で 55 秒→0.000 秒。`re` は GIL を離さず **bot 全体を止める**＝イベントループが塞がると `/stop` すら届かないので P0 と不可分。4000 字超は**サニタイズせず原文を返す**＝内容非破壊）／ロック待ち行列に上限（`_waiting_by_channel`。「止めようとするほど新ターンが積まれる」構造の解消）／`finally` に `await bot.close()`／transient 中断の `not _results` 条件を撤去（1 枚でも成功していると永久に中断せず最大 200 通スパムしていた）。**P1**: 重複ガードのマーカーが `amateur smartphone photo`/`sensor noise` を見ていて `_idol_inject` が**その語を LLM に推奨**していた＝**LLM が書くと仕上げ句が丸ごと skip し (4) の光学語が無言で全部消える** → マーカーを**コードしか書かない語**（`filmic tonality`/`rolled-off highlights`/`fast prime lens` 等）に変え `_KREA2_IDOL_MARKERS`/`_PHOTOREAL_MARKERS`/`_FACE_MARKERS` に定数化（副次で顔句がコード同士で衝突して消えるバグと adherence の `[:40]` 巻き添えも修正）／4 件上限が種類を見ず `generate_krea2` を黙って捨てていた → **生成ツールを安定ソートで優先残置**／`_nongen_hops>=2` が「設定→設定→生成」を殺していた → **同一ツール＋同一引数が 2 連続のときだけ**打ち切り（`_last_nongen_sig`）／`_gen_edit` が「静かにして」等に部分一致し `_has_recent_gen()` が事実上ずっと True → strong/weak に分割（weak は属性語との共起が必要）＋**30 分の時間窓**。**P2**: `set_checkpoint` は**一覧が空だとガードが無効**で架空名を受理していた → 空名/パス区切り拒否＋**実ファイル存在で検証**＋全例外捕捉＋失敗時に有効値一覧／`set_tuning` は**クランプ後の実値**（`_res_t`）を Discord と hist の両方にそのまま流す（`krea2_steps 40`→「20 に設定」）／**`_TUNE_RANGE` を system に注入（`_tune_inject`、実効値は `globals()` 経由＝2 箇所定義の後勝ちに追従）**＝根本原因の残り半分（checkpoint 一覧は注入済みなのに tuning キーは一度も注入されず LLM が推測していた）／`ask_clarification`（空質問で「送信済み」＝無音ターン）・`bulk_save`（fail/errors を hist に）・`select_matching`（母数併記）・`run_market_research`（生成成否を確認）・**不明ツールに有効ツール名一覧**／孤児 tool の穴埋めを「**結果不明（実行されなかった可能性）**」に（従来「失敗ではない」と断言していた）。**P3**: `prompt_pool` が文字列だと 1 文字ずつ最大 200 枚のゴミ生成（37 字→37 ジョブ）→ `_krea2_norm_prompt_pool` で **str は 1 要素に畳む**＋件数/長さ上限、`_args` が dict でない場合の防御。**P4**: 上記ガードを z_image にも移植（**base は汚さず generator の repl_once で unified のみ**）。**P5**: `_img_desc_cache` に上限（FIFO 200）／`_think_task` をレジストリ化し `on_message` の `finally` で確実に cancel／参照を保持しない `create_task` を **`_spawn_bg`** に（GC 消失）／トリガー導出を大小文字非依存。**守ること**: **重複ガードのマーカーに LLM へ推奨している語を使わない**（原則）／件数上限では生成ツールを優先残置／非生成 hop は「同一呼び出し 2 連続」のみ（正常な多段操作を殺さない）／sanitizer のキャップを外さない／`_spawn_bg` の参照保持／base ノートを編集しない。また速度・無音対策として `reasoning_effort='high'` は**生成ターン限定**、無言で hop を食う分岐に 1 行フィードバック、5 周警告に呼ばれたツール名を添付、15 秒無応答で 1 回だけ「⏳ 考え中…」、few-shot 9,830→6,702 字・履歴 30→20 ターン、`on_message` に `message.id` の LRU デデュープ（500 件）、起動時のインスタンス ID を preamble に付与（二重起動の判別）。

  **検証と未検証**: 机上は全て PASS（base/unified/setup の全 code cell compile・slash base=35 / unified=45・9 cells 再生成・**`_tests/` は 8 スイート**〔2026-08-18 訂正: 旧「13 スイート」は誤記。実体は t_gate/t_guard2/t_honesty/t_silent/t_vision/t_phase6/t_runpod_mode/t_camera の 8 本〕・全マーカー伝播・base ノート md5 不変）。**赤テストで実害を証明してから直す**手順を踏んでいる。ただし **Colab/RunPod いずれも実機未検証**で、**静的検証では `/stop` の実効・`bot.close()` の効果・Colab Stop 時の `finally` 到達は確認できない**＝デプロイ後に**わざと長いバッチを投げて `/stop` する受け入れテスト**と、**バッチ前の 1 枚ゲート**（`/tune krea2_show_prompt 1` で光学語が入り艶語が無いことを確認 → 毛穴/テカリ/白飛び/生え際/手指/生活感/粒状感/本人性 + 背景のボケ・光の方向）を必ず行う。**断定しない（未確認）**: Colab の KeyboardInterrupt 配送先／xAI の孤児 tool_call 挙動／`_KREA2_AVAILABLE_CKPTS` が実機で空になるか／Grok が `prompt_pool` を文字列で返す頻度／ReDoS の実機到達。詳細プランは `.claude/plans/synbai-rayout19920527-synbai311-velvety-harbor.md`。
- **[Unified Bridge / Krea2] `_KREA2_AVAILABLE_CKPTS` / `_krea2_checkpoint_by_channel` / `_get_krea2_checkpoint` / `_set_krea2_checkpoint` を外さない（2026-06-28）**: Krea2 エンジンのチェックポイント Discord 選択（`/checkpoint` エンジン別ルーティング）に必須。`_KREA2_CKPT_PATTERNS = ('krea2', 'redmix', 'redcraft')` のパターンを勝手に縮小しない。`/checkpoint` / `/checkpoint_reset` の `_resolve_engine` 分岐を Z-Image 固定に戻さない。`_build_krea2_wf` の `ckpt_override` パラメータを削除しない。`chat_turn_krea2` の `_ckpt_inject`（実在ファイル一覧注入）を外さない。セッション永続化（`_patch_session_persist.py`）の `'krea2_checkpoint'` キー save/load を削除しない。
- **[Unified Bridge / Krea2] `_KREA2_DEFAULT_FACE_LORA` は削除済み（2026-06-28）。復活させない**: ユーザー指示で固定解除。Krea2 顔 LoRA は `/lora kira-krea2-face` で手動選択のみ。`_engine_face_lora()` は `/lora` 選択があれば返し、未選択なら None を返す簡素化済み設計。
- **[Unified Bridge / Krea2] `_KREA2_NEGATIVE` 定数を削除しない（2026-06-28、06-29 老け系追加、07-02 体型禁止語撤去）**: v2.0 参考WF から導入した negative prompt。`generate_krea2_discord` が `_build_krea2_wf(negative=_KREA2_NEGATIVE)` で渡す。**2026-06-29 に老け系を追記**（「woman」で顔が老ける対策）。**2026-07-02 に体型禁止語（`Fat, heavy, plus-size, overweight, curvy`）を撤去** — システムプロンプトが「curvy/ぽっちゃりを書け」と指示しているのに negative で禁止する矛盾があった（cfg=1.0 では inert だが `krea2_cfg` 可変化で live になるため恒久撤去）。体型禁止語を戻さない。
- **[Unified Bridge / Krea2] プロンプト追従性改善（2026-07-02、「体型・日焼け跡が効かない」根治）を巻き戻さない**: 監査で確定した 2 主因への対応。①**年齢アンカーから肌記述を除去** — 旧 `_krea2_age_anchor` の `smooth youthful skin`/`smooth clear skin`/`healthy skin` は全プロンプト先頭（最強位置）に常時注入され、日焼け跡・オイル肌等のユーザー肌指定と正面衝突していた。アンカーは年齢・顔の語のみ（肌はユーザー/LLM の自由領域）。肌記述をアンカーに戻さない。②**`_CHAT_SYSTEM_KREA2` の【ユーザー指定属性の絶対維持（最重要）】節を削除しない** — ユーザー明示の身体特徴（体型/肌/日焼け跡/胸/髪等）を全 prompt / prompt_pool 全要素に英語で必ず含める規律 + 訳語例（日焼け跡→"distinct bikini tan lines on sun-tanned skin" 等）+ 体型・肌は文頭近く配置 + おまかせ多様化でもユーザー指定属性は固定。few-shot のぽっちゃり+日焼け跡例も維持。③新ノブ `krea2_cfg`（1.0-2.0、既定 1.0=無変化。1.1+ で negative が効き始める）/ `krea2_variance_strength`（0-40、既定 20=無変化。日焼け跡等の微細属性が出ない場合 10 前後に下げて A/B。下げすぎは seed 多様性減）— 既定値は現行挙動維持なので勝手に変えない。
- **[Unified Bridge / Krea2] Krea2 の年齢制御 `krea2_age` + 動的アンカー/negative を外さない（2026-06-29 youth anchor → 2026-06-30 年齢可変化）**: Krea2 は「woman」単体だと老け・顔 LoRA だと童顔化する両極の問題があるため、`generate_krea2_discord` が `_krea2_age_anchor(krea2_age)` で**年齢に応じた先頭アンカー文 + negative** を作りプロンプト先頭へ常時前置する（face_lora トリガーより前）。被写体は全員成人。`/tune krea2_age <18-45>`（既定 21＝早期20代＝従来挙動）・会話「30歳くらいで/もっと大人っぽく/童顔すぎる」→ `set_tuning krea2_age` で調整。**数字を上げると大人顔（若年抑制 negative `_KREA2_NEG_YOUNG` を外し童顔抑制 `_KREA2_NEG_MATURE` を足す）、下げると童顔**。`_KREA2_NEGATIVE` は base/young/mature に分割（`_KREA2_NEGATIVE_BASE` + `_KREA2_NEG_YOUNG`/`_KREA2_NEG_MATURE`）。`/tune krea2_youth 0` で年齢アンカー自体を無効化（`_TUNE_RANGE` に `krea2_age:(18,45)` / `krea2_youth:(0,1)` 両登録、既定 youth=1）。**プロンプト本文（LLM 生成・few-shot）には年齢/若さ語（youthful/young/early 20s）を書かない**（アンカーと競合して年齢調整が効かなくなるため、`_CHAT_SYSTEM_KREA2` の被写体要素1 を「a Japanese woman + 体型、年齢はアンカーが付与」に変更済み、few-shot の `young Japanese girl` は全て `Japanese woman` に置換済み）。`girl` 固定や本文への年齢語復活に戻さない。`_krea2_age_anchor`・`krea2_age` tune キー・分割 negative・guidance・few-shot の age-word 除去を同時に維持する。
- **[Unified Bridge / Krea2] おまかせ衣装カタログ拡充 + ジャンル横断ルールを縮小しない（2026-06-30）※多様化の軸は 2026-07-06 に「衣装ジャンル」→「場所×時間帯×濃淡×構図」へ変更（下記 07-06 bullet 参照。使い回し防止の意図は不変・衣装カタログはエロ導線として存続）**: 「おまかせの衣装レパートリーが少ない」対策で `_CHAT_SYSTEM_KREA2` の【売れ筋ガイド】売れ筋衣装を 22→40 種超に拡充（チャイナドレス/バスケ部/テニス/新体操/居酒屋店員/図書委員/ジャージ/パーカー部屋着/パンツスーツ/パーティドレス/オーバーオール/ニットワンピ/和装ランジェリー/シースルーキャミ 等を追加）。【自律提案の判断指針】3) 多様化を「prompt_pool は和装/制服・職業/ストリート・サブカル/スポーツ/部屋着・下着/フォーマル の 4 ジャンル以上に散らし同ジャンル連続禁止・直前使い回し禁止」に強化。この拡充カタログとジャンル横断ルールを縮小しない（縮小するとおまかせが少数衣装に収束する）。コスプレ調（アニメ/PVC/latex）は不可・サブカル実在ファッションは可、の方針は維持。
- **[Unified Bridge / Krea2] 衣装×背景の整合 + 職業制服の日本仕様（2026-07-13）を外さない**: ユーザー報告「衣装と背景がマッチしない」「日本の警察官/CA が表現できない」への恒久対応。原因＝①07-06 の多様化軸（場所×時間帯×濃淡×構図）が場所を衣装と独立にローテーションさせ不整合な組み合わせ（弓道着×台所等）を誘発 ②"police officer"/"flight attendant" 単語だけでは Krea2 の西洋バイアスで欧米風制服になる（禁止リストには元々該当しない＝明示指定は通る設計だった）。修正（`_CHAT_SYSTEM_KREA2`、真実のソースは `_gen_unified_bridge.py` の KREA2_ENGINE verbatim）: ①【衣装×背景の整合（必須・全生成共通）】新設＝衣装と背景は生活文脈が繋がるセット・職業衣装は職場か通勤/帰宅動線・prompt 内で衣装の直後に背景を「in / at」で1文接続 ②【自律提案の判断指針】に 6) 整合ルール追加（場所ローテを衣装と独立に回さない）③【プロンプト形式】要素4に整合参照追記 ④【職業制服の日本仕様】新設＝婦人警官/CA の日本仕様英語記述例（light blue uniform shirt + navy peaked cap with gold badge + koban 等）をそのまま使える形で例示 ⑤売れ筋ガイドに 婦人警官(水色制服シャツ+紺タイトスカート+紺制帽+交番前) を追加・CA の背景に空港を追記。**Z-Image エンジン側の注意**: `_validate_and_fix_costume`（badge/emblem/cap with を物理削除）と `_JAPANESE_STYLE_CLAUSE` の「without caps or badges」は Z-Image 限定＝Z-Image チャンネルでは警察帽・記章が構造的に潰れる（Krea2 は非適用）。Z-Image で制服記章が要る場合は `/tune japanese_style 0` + バリデータ調整が別途必要。即効ノブ: 背景・衣装の細部が流れるときは `/tune krea2_variance_strength 0`、追従を上げるなら `/tune krea2_cfg 1.2`。Colab/RunPod 実機未検証。
- **[Unified Bridge / Krea2] 【日常アダルトシーン（生活導線）】セクションと関連改修を削除しない（2026-07-03、07-06 に「おまかせの主軸」へ昇格+濃淡フルレンジ拡充=起床自慰/事後もう一回/裸エプロン挿入/玄関押し倒し/窓際 等 11 シチュ）**: ユーザー要望「日常でキャラとのアダルトなリアルな場面を想像させたい」対応。① `_CHAT_SYSTEM_KREA2` の【性行為構図】直後に【日常アダルトシーン（生活導線）】新設（起床/朝チュン・事後/入浴/風呂上がり/部屋着でだらける/同棲彼氏POV/台所/洗面所 の 8 シチュを衣装+背景+光+scene_type 付きで列挙 + 「生活感小物+自然光+スマホ写真風・スタジオ感を出さない」指針）② 【自律提案の判断指針】ジャンルに 7 番目「同棲・日常性愛系」追加 ③ `_KREA2_TOOL_XML` に日常アダルト few-shot 2 件（「同棲彼女との朝5枚」prompt_pool / 「同棲彼氏目線3枚」pov。`_KREA2_FEWSHOT` 自動抽出で native FC にも反映。※2026-07-14 に few-shot の「きら」名は汎用被写体〈彼女/同棲彼女〉へ置換済み）④（旧）`_chara_inject` のシチュ例拡張句は連載（キャラIP）モード撤去（2026-07-14）で削除。真実のソースは `_gen_unified_bridge.py` の KREA2_ENGINE（verbatim 出力・repl_once アンカー非使用）。
- **[Unified Bridge / Krea2] `_KREA2_PHOTOREAL_CLAUSE` の末尾付加と `_TUNE_RANGE` の新キー 6 個を外さない（2026-07-03）**: `krea2_photoreal (0,1)` 既定 1（`/tune krea2_photoreal 0` で off）+ LoRA strength 5 キー `krea2_realism_strength / krea2_igbadie_strength / krea2_detailer_strength / krea2_herpov_strength / krea2_nud3_strength`（各 `(0.0, 1.5)`）。**従来 LoRA strength キーは `_TUNE_RANGE` 未登録＝`/tune` で変更不可（既定値固定）だった**のを登録し実機 A/B を可能にした。注入は先頭でなく**末尾**（先頭の 顔トリガー→年齢アンカー→本文 の順序と、ユーザー属性維持規律に干渉させない）。フォトリアル不足時の A/B レシピ: `/tune krea2_realism_strength 0.9` → `/tune krea2_detailer_strength 0.4` → 顔 LoRA 選択中なら strength 0.6。
- **[Unified Bridge] リアル系プチプラコーデ（静的カタログ + ネット自動リサーチ）を外さない（2026-06-30）**: 「最近流行りのプチプラコーデをネットでリサーチして反映・リアルな服装ほど良い」要望対応。**(静的)** `_CHAT_SYSTEM_KREA2` に【リアル系プチプラ普段着コーデ（実在ブランド準拠）】節（GU/UNIQLO/しまむら/SHEIN/WEGO/GRL + 季節別の素材・シルエット・色を明記、コスプレ生地禁止）を追加＝XAI 無しでも常時効く。**(動的)** `_gen_unified_bridge.py` が c5（base cell5）に repl_once で `_research_fashion_trends_via_grok()`（既存 Grok ウェブ検索基盤を流用、プチプラ/トレンドコーデを取得）を追加し、`_run_market_research` が `_market_cache['fashion_trends']` に保存、`_format_market_for_injection` が【リアル流行プチプラコーデ（ネット自動取得）】節を **combined（アダルト要約）が空でも単独で**注入する。`_market_inject` は Z-Image / Krea2 両 chat の `_full_system` に流れる＝両エンジンのおまかせに反映。**XAI_API_KEY 未設定時は graceful degrade（fashion 注入されないだけ・静的カタログは効く）**。初回は cache が adult のみで fresh だと fashion 未取得のことがある → `/research`（force）で fashion も取得される。これらは unified 側 generator repl（base 標準 bridge には未適用）。`_research_fashion_trends_via_grok` / fashion_trends キャッシュ / 注入節 / 静的カタログを外さない。
- **[Unified Bridge / Krea2] Krea2 の既定解像度 1024×1536 を確認なしに変えない（2026-06-28）**: v2.0 参考WF に基づき 768×1344→1024×1536 に変更済み。`_build_krea2_wf` / `generate_krea2_discord` / `_CHAT_SYSTEM_KREA2` / `_KREA2_TOOL_XML` / スラッシュコマンド default / `chat_turn_krea2` の全箇所を同期して変更した。一部だけ戻すと不整合になる。
- **[Unified Bridge / Krea2] `SeedVarianceEnhancerKrea2Turbo` の switchover を 25% から変えない（2026-06-28）**: v2.0 参考WF に基づき 20→25 に変更済み。これ以上下げると多様性が不足し、上げすぎるとノイズが増える。
- **[Unified Bridge / Krea2] `_KREA2_TOOL_XML` の few-shot 例 5 件を減らさない（2026-06-28）**: Z-Image と同水準の会話品質を保つため。2 件では会話の意図を汲み取れない問題があった（ユーザー報告）。5 件に増やして改善。
- **[Unified Bridge / Krea2] `_HEAVY_TOOLS` から `'generate_krea2'` を外さない（2026-06-26）**: 1 ターン 1 生成ガードの対象。外すと `chat_turn_krea2` の agentic loop で Hermes が `generate_krea2` を連投する暴走が発生する。`set_tuning`/`ask_clarification` は設定系のため `_HEAVY_TOOLS` に含めない。
- **[Unified Bridge / Krea2] `chat_turn_krea2` の共有ツールハンドラ 5 個を削除しない（2026-06-26、2026-07-07 更新）**: `set_tuning`/`bulk_save`/`show_selection`/`select_matching`/`run_market_research` は Z-Image base の共有関数を呼ぶ。削除するとチャット経由で一括保存・市場リサーチ等が Krea2 エンジンで使えなくなる（旧 `set_mosaic_tuning`/`test_mosaic`/`bulk_mosaic` の 3 ハンドラは 2026-07-07 のモザイク撤去で削除）。
- **[Unified Bridge / Krea2] `_CHAT_SYSTEM_KREA2` のアダルトセクション（コンテンツポリシー/売れ筋ガイド/衣装リアリティ指針/性行為構図/体型バリエーション等）を削除しない（2026-06-26）**: Z-Image と同水準のフルアダルト対応。削除すると Hermes が explicit 生成を refusal する。Krea2 固有の注意（instruction prefix 不要・単一 prompt・scene_type パラメータなし）も含む。
- **[Unified Bridge / Krea2] Krea2 の count 上限を 200 未満に戻さない（2026-06-26）**: `_KREA2_TOOL_XML` の `generate_krea2` schema `maximum` / `chat_turn_krea2` dispatch の `min(200, ...)` / `_CHAT_SYSTEM_KREA2` の count 範囲をすべて 200 に統一済み。Z-Image と同じ大量生成対応。
- **[Unified Bridge / Krea2] `generate_krea2` の `prompt_pool` + `count_per_prompt` 確定配分を外さない / 単一 prompt 専用に戻さない（2026-06-29）**: `chat_turn_krea2` の generate ディスパッチで `_ppool=_args.get('prompt_pool')` / `_cpp=count_per_prompt` のとき `_prompt_jobs=[p for p in _ppool for _ in range(_cpp)]` で**各シチュちょうど N 枚**生成する分岐を消すと「各シチュ3枚ずつ」が表現不能に戻る（Krea2 は単一 prompt 設計のため、これが無いと 7 シチュ各 3 枚を 1 ターンで作れない）。`_KREA2_TOOL_XML` の `prompt_pool`/`count_per_prompt` パラメータ・few-shot（3シチュ各2枚）・`_CHAT_SYSTEM_KREA2` の per-シチュルールをセットで維持。`_prompt_jobs[:200]` の安全上限も外さない。base 側は `costume_pool`+`count_per_costume`（語が異なるのは Krea2 が単一 prompt、Z-Image が costume/pose 分割のため）。
- **[Unified Bridge / Krea2] おまかせ多彩化（`prompt_pool` でバリエーション）を単一 prompt×count に戻さない（2026-06-29）**: `_CHAT_SYSTEM_KREA2` の【count とバリエーションの判断指針（使い回し防止）】が核。「単一 prompt+count=N＝全部同じ衣装・背景（seed 違いだけ）」を明示し、おまかせ/「いろいろ」/枚数曖昧では `prompt_pool` に互いに異なる衣装・背景・ポーズを入れて多彩化（count_per_prompt=1）させる。「Krea2 は 1 本の prompt で生成する」旧文言に戻さない（これが使い回しの元凶だった）。【会話モード】おまかせ行・【自律提案の判断指針】（季節連動/売れ筋優先/多様化/コンセプト化/使い回し禁止）・few-shot の variety/おまかせ例（`お任せで10種いくよ`＝prompt_pool 10件・全部違うシチュ）をセットで維持。few-shot を単一 prompt の高 count 例（旧 `count=30, variety` / `何か作って count=10`）に戻さない（LLM が使い回しを学習する）。
- **[Unified Bridge / Krea2] 日本サブカル系衣装（地雷系/量産型/y2k/ロリータ/ギャル）を「コスプレ禁止」で潰さない（2026-06-29）**: `_CHAT_SYSTEM_KREA2` の【日本サブカル系衣装】節と、【衣装のリアリティ指針】の「★例外（許可・むしろ歓迎）: 地雷系/量産型/y2k/ロリータ/ギャル は実在の日本ストリートファッション＝コスプレ禁止の対象外」を削除しない。これらは実在の日常ファッションで、cheerleader/maid cafe/ninja/bunny 等のコスプレ臭とは別物。地雷系=黒×ピンクの frilled blouse+pink ribbon+pleated mini skirt+oversized cardigan+platform mary-jane+heart choker+twin-tails+病みかわメイク を素材+小物+髪型+メイク+背景で具体記述。`anime-inspired/PVC/latex` 禁止は維持しつつ「地雷系の黒フリル・量産型のパステルは布なので OK」の注記を消さない。few-shot の地雷系 single-theme 例（`地雷系5枚いっとく！`）も維持。
- **[Unified Bridge / Krea2] `chat_turn_krea2` の preamble 必須化と生成後フォールバック返信を外さない（2026-06-29）**: `_KREA2_TOOL_XML` ヘッダの「tool_call 直前に相棒コメント1行を必須・bare tool_call 禁止」と、generate 後の `if _results and not visible_text: 締めの一言` を消すと「返事がない・いきなり生成」が Krea2 で再発する。base の `chat_turn` と同方針。
- **[Unified Bridge / Krea2] tool_call 無しの hop で visible_text(preamble)を Discord に送らない＝1ターン1回だけ送る（2026-07-01、Grok 既定化で「同じ返事を繰り返す」根治）**: `chat_turn_krea2` の no-tool-call 末尾は、**リトライする hop では preamble を channel.send せず history に積むだけ**にし、**リトライしない最終応答のときだけ visible_text を1回送る**。旧実装は parsed_calls 空のとき毎 hop 先頭で `await channel.send(visible_text)` していたため、Grok（2026-06-30 に既定化）が「preamble だけ返して `<tool_call>` を出さない」と hop0/1/2 で同じ preamble を 3 連投（かつ画像0枚）になった。リトライ nudge は「同じ説明を繰り返すな・今すぐ `<tool_call>` だけ出せ」と強め、`_hop < 4`（最大4リトライ）+ 生成意図 keyword に `シチュ/衣装/いって/やる` を追加。**preamble の send を retry 判定より前に戻さない**（戻すと repeat 再発）。Grok が XML tool_call を出さない根本対策が要る場合は native function-calling（xai provider 限定で `tools=` + `message.tool_calls` parse）を検討（Hermes は OpenRouter で `tools` 非対応＝XML 維持）。
- **[Unified Bridge / Krea2] `chat_turn_krea2` の no-tool-call 末尾を base `chat_turn` パリティに保つ（2026-06-30、「キューが入らない／同じ会話を繰り返す」根治）**: parsed_calls 空のとき (1) `parse_errors` があれば `⚠️ ...壊れています` を送り **壊れた assistant+user ターンを pop**、(2) visible_text も空なら `（空応答...）` を送り user を pop、(3) それ以外で生成意図語（`['生成','作成','枚','generate','いっとく','実行','いくよ','いきます','作る','描く','出す','つく']`）が **visible_text か user_text** に在れば（`_hop<2 and _gen_calls==0`）tool_call 強制リトライの user 注記を append して `continue`。**この parse_errors 表示・空応答フォールバック・pop・visible_text 基準の広いリトライを削らない**。欠けると Hermes が壊れた/空の tool_call を返したとき**黙って終了＝生成が走らない（キューが入らない）**、壊れたターンが履歴に残って**同じ会話を繰り返す**。**ただし retry の「生成意図判定」だけは 2026-07-01 に精緻化した（下記の 2026-07-01 ルール参照）＝`parse_errors` 表示・空応答フォールバック・pop（上記 (1)(2)）は温存しつつ、(3) の判定を `user_text` のみ・明示生成語・`_hop<2` に絞った**（native FC で tool_call が確実に返るようになり広域 retry が不要化＋bot 自身の visible_text を generic 語で拾って雑談が「生成しろループ」に乗っ取られる不具合の除去）。(1)(2) の pop/表示を消す方向には戻さない。
- **[Unified Bridge / Krea2] 会話品質改善（few-shot native 配送 + retry 誤爆是正 + 空 preamble、2026-07-01）を巻き戻さない**: ユーザー報告「使い回すな指示が効かない・会話が成立しない」の根治。**真実のソースは `_gen_unified_bridge.py` の KREA2_ENGINE。**
  - **① variety few-shot を native 経路にも配送**: native FC（grok 既定）は `_KREA2_TOOL_XML` を system に付けないため、その中の prompt_pool を使う variety few-shot が LLM に届かず使い回しが悪化していた。対策＝`_KREA2_FEWSHOT`（`_KREA2_TOOL_XML` の `'Example ('` 以降を実行時抽出＋`<tool_call>` タグ剥がし＝ゼロ転記・自動同期）を定義し、`api_msgs` を `_full_system + (('\n\n'+_KREA2_FEWSHOT) if _native_fc_k2 else ('\n\n'+_KREA2_TOOL_XML))` にした。native はツール定義を `tools=` で渡すので XML 全文は不要、必要なのは「発話→単一 prompt か prompt_pool かの判断デモ」だけ。`_KREA2_FEWSHOT` の抽出ロジック（`'Example ('` 起点・タグ剥がし）と api_msgs の三項分岐を外さない。
  - **② `generate_krea2` の description に variety 誘導**: 「おまかせ/いろいろ/複数シチュ希望は必ず prompt_pool を使う（単一 prompt の count 倍は全部同じ衣装・背景になる）」を追記。`_krea2_build_openai_tools()` が description を抽出するため native の `_NL_TOOLS_KREA2` schema にも自動反映。この一文を消さない。
  - **③ 生成意図 retry の誤爆是正**: `_gen_kw` を 16 語（`つく/やる/出す/いって/作る/シチュ/衣装` 等の generic 語を含む）→ 明示生成語 8 語 `['生成','作成','描いて','描く','枚','作って','出して','いっとく']` に絞り、判定を **`user_text` のみ**（bot 自身の `visible_text` は見ない）、`_hop < 4`→`< 2` に。bot のチャット返答が generic 語で誤マッチして雑談が「生成しろループ」に乗っ取られる不具合の除去。`visible_text` をキーワード判定に**戻さない**・generic 語を**戻さない**（native FC で tool_call は確実に返るので広域 retry は不要）。retry 本文の assistant append は `if visible_text:` でガード（空 content assistant を積まない）。
  - **④ native FC の空 preamble をコード側で一言**: grok-4 は tool_call 時に `content`（=`visible_text`）を空にしがち→無言で画像だけ出る体感。generate 分岐の `if visible_text: send(...)` に `else: await channel.send(f'🎨 生成するね（{_total_k2}枚）！')` を追加。生成後の締め一言（`if _results and not visible_text:`）は別途温存。
  - **スコープ**: Krea2 エンジンのみ（既定）。base Z-Image `chat_turn` は retry が元々穏当（8 語・`_hop<2`）だが `visible_text` 判定は残存＝同種の誤爆余地あり（今回は対象外、必要時に同様の user_text 化を検討）。runtime での使い回し機械強制・system prompt スリム化は今回スコープ外（ユーザー選択）。**Colab 実機未検証。**
- **[Unified Bridge / Krea2] おまかせ＝日常フルアダルト既定（2026-07-06 ユーザー指示）を巻き戻さない**: 従来おまかせが着衣グラビアに留まっていたストッパー 3 層（①scene_type 保守規律「曖昧なら oral/sex を推測しない・既定 solo」②ジャンル分散で性愛系が 7 ジャンル中 1 に希釈 ③おまかせ few-shot が全件 solo 着衣）を反転済み。現行: おまかせの既定は【日常アダルトシーン】主軸のフルアダルト（prompt_pool 過半数が日常エロ、多様化軸=場所×時間帯×濃淡(半脱ぎ→全裸→自慰→pov→挿入)×構図）、曖昧なアダルト依頼で oral/sex/pov を自発使用可。**厳守 3 条件を外さない**: ①oral/sex prompt には男性パートナーの身体を英文で必ず明示（futanari 事故防止）②**prompt_pool に男性絡みが 1 件でもあれば scene_type="sex"（フェラ主体は "oral"）を指定＝NSFW LoRA（herpov/nud3）と cell4 の男性器局部 Detailer のゲートを有効にする必須ルール**（solo のままだと男性絡みの LoRA/Detailer が効かない）③「ソフトで/着衣で/健全に」と明示されたときだけ solo 着衣に留めるエスケープを残す。few-shot（おまかせ10種/きらとの朝5枚）は scene_type="sex" の日常フルアダルト例に差し替え済み＝着衣グラビア例に戻さない。**スコープは Krea2（unified）のみ**: base Z-Image の `_CHAT_SYSTEM`/`_NL_TOOLS` の scene_type 保守規律と `_make_yahuoku_wf` の futanari 降格は不変（LoRA 実在ゲートが前提のため移植しない）。真実のソースは `_gen_unified_bridge.py` の KREA2_ENGINE（ノートと両方に同一適用済み）。副作用の把握: scene_type=sex バッチでは pool 内の solo 画像にも cell4 の男性器局部 Detailer のゲートが開く（Detailer は `os.path.exists` + person-seg フォールバックで graceful degrade するため無害）。
- **[Unified Bridge / Krea2] lesbian scene_type 新設 + 明示指定優先の系統的ハードニング（2026-07-10）を巻き戻さない**: ユーザー報告「クンニ・レズなどの指示が通らない／何か直すと別が通らなくなる」の根治。調査結論＝**禁止が原因ではない**（全エンジン共通の禁止は `未成年・実在人物・非合意暴力` の3項目のみ）。真因は **Krea2 の scene_type taxonomy が男女前提で、値に副作用が結合し、過去の futanari 対策ガード（2026-07-06 のルール①男性必須・②女性のみ→solo）が正当なレズ・クンニ・女性のみの行為を潰す**構造（モグラ叩きの本体）。**真実のソースは `_gen_unified_bridge.py` の KREA2_ENGINE。base Z-Image（`synbai_discord_bridge.ipynb`）は今回不変（同種欠陥＋男性器強制注入があるが別タスク）**。修正（3本柱）: **柱1（最大レバー・明示指定優先）** ①【ユーザー指定属性の絶対維持】の保護対象に**参加者（人数・相手の性別）・行為の種類**を追加 ②`【性行為構図（scene_type パラメータ）】`冒頭に「scene_type はラベルにすぎない・参加者/人数/相手の性別/行為は prompt 本文に必ず書く・ユーザー明示は既定規則①②より優先」を追加 ③ルール①②を**「おまかせ時のみの既定」に格下げ**（① hetero の oral/sex/pov のみ男性必須、女性同士/女だけ明示 or lesbian 選択時は男性を一切足さない ② おまかせ時のみ scene 推定、女性同士の性行為は lesbian、ユーザー明示構成を最優先＝女性のみを勝手に solo 降格しない）。**柱2（枠追加）** `lesbian` scene_type 新設（女性同士・男性/男性器なし・女性2人以上を prompt 明示）＋ `oral` 定義をフェラ**＋クンニ（受け・相手は男性）**に拡張（女性同士のクンニは lesbian へ）＋ tool schema description に lesbian 追記（`_krea2_build_openai_tools` の native FC に自動同期）＋ few-shot に**クンニ受け(oral)例**と**レズ(lesbian)例**を各1追加（`Example (` 領域内＝`_KREA2_FEWSHOT` 抽出で native FC にも届く）。**柱3（participant-aware WF ゲート）** `_build_krea2_wf` の NSFW LoRA ゲートを `_gate_scenes = ('oral','sex','lesbian') if _is_nud3 else ('oral','sex')` に分離＝**nud3（ヌード強化）は女性同士(lesbian)でも発火・herpov（男性POV）は hetero oral/sex のみ**（将来 lesbian 専用 LoRA は `_KREA2_NSFW_LORAS` に追加し gate に含める）＋ `_KREA2_NUDE_MARKER_RE` に `cunnilingus/cunni/lesbian/クンニ/レズ` 追加（solo 経路でも nud3 が確実に発火）。**非回帰**: hetero の oral/sex は**明示が無ければ従来どおり男性必須**＝futanari 防止は維持（壊したのは「明示指定まで①②で上書きする」挙動だけ＝属性で採用済みの非対称〈明示=忠実／おまかせ=ガード適用〉を行為・参加者へ拡張）。Krea2 `_build_krea2_wf` には男性器の自動注入が**元々無い**ため WF 手術は LoRA ゲート1箇所のみ。**診断**: `krea2_show_prompt`（既定1）の prompt スポイラーで「行為が prompt に有るか」を確認＝**行為が prompt に無い→パイプライン問題（本改修対象）／prompt にあるのに画に出ない→モデル限界（LoRA・参照画像の話で prompt では直らない）**の切り分け。**外さない**: lesbian scene_type / oral のクンニ拡張 / `_gate_scenes` の nud3=+lesbian・herpov=oral/sex 分離 / 明示指定優先（①②のおまかせ限定化）/ few-shot 2例。ルール①②を「無条件適用」に戻さない（レズ・クンニ・女性のみが再び潰れる）。**Colab 実機未検証**。
- **[Unified Bridge / Krea2] 身体ディテール柔軟性改善（2026-07-06、`_patch_body_detail_flex.py`）を巻き戻さない**: ユーザー要望「体型・肌・陰毛などの細かい指示に柔軟に応えたい」への対応。調査結論＝**システムプロンプトは身体指示を禁止していない**が、①陰毛/体毛の「生やす」方向の支援ゼロ（訳語例・adherence とも除去方向のみ）②`krea2_nud3`（ヌード強化 LoRA）が scene_type=oral/sex でしか挿入されず **solo ヌードで一切効かない** ③身体ディテール指針が2行のみ、の3つが構造的障害だった。修正: (A1) 訳語例に身体ディテール系追加（陰毛濃いめ→"thick natural dark pubic hair, full bush" / 腋毛 / 乳輪 / 貧乳 / 垂れ乳 / 妊娠線）(A2)【肌・髪の自由度】→**【身体ディテールの自由度（肌・髪・体毛・乳首等）】**に拡張（体毛は生やす/無くす両方向とも英語で prompt に必ず含める・自主規制禁止）(A3) few-shot に「陰毛濃いめ・腋毛ありヌード」例追加（`'Example (もう5枚'` の直前＝`_KREA2_FEWSHOT` 抽出・`_krea2_build_openai_tools` の両方に安全な位置）(C) **nud3 のプロンプト連動ゲート**: `_krea2_prompt_is_nude(prompt)`（`_KREA2_NUDE_NEG_RE` で否定形 no nudity/fully clothed/sfw/着衣のまま等を除去→`_KREA2_NUDE_MARKER_RE` 日英マーカー判定）が True なら solo でも nud3 を挿入（**herpov は oral/sex 限定のまま**）。`krea2_nud3_auto`（既定1、`_TUNE_RANGE` (0,1)）で prompt ゲート無効化可 (B) `_prompt_adherence_clauses` **双方向化**（base/unified cell4 共通＝Z-Image にも波及）: 追加系マーカー（'full bush'/'陰毛濃'/'剛毛' 等）+ 腋毛マーカー対応。**add-first elif 排他を崩さない**（'unshaved pubic' が除去系 'shaved pubic' に部分一致するため add を先に評価）。**陰毛判定は `raw_pubic`（腋毛語を除去した文字列）で行う**（「腋毛なし」が広い除去マーカー '毛なし' に誤マッチして陰毛 hairless 句が入るのを防ぐ＝机上テストで検出した境界バグ）。**再生成注意: unified cell6 の album 2 行（📦 出品タイトル表示）は generator へバックポート済み＝再生成は lossless に復帰**（残差は cell5 の worker embed 内フォールバックパス 2 hunks のみ＝機能等価）。既存ノブ案内: 微細指定が消えるときは `/tune krea2_variance_strength 0`、熟女肌は `/tune krea2_age 30` + `/tune krea2_cfg 1.2`。机上ユニットテスト済み・Colab 実機未検証。
- **[Unified Bridge / Krea2] 解像度ガード（2026-08-09、「Discord の画像が小さくなった」根治）を外さない**: 実機（Pod-2/gdrive311）で 08-08 18:27 以降、会話 LLM（Grok）が `generate_krea2` に勝手な width/height を渡し始め、出力が 1536×2304（既定 1024×1536×2-pass1.5x）→ 1536×1536（正方形）→ 3072×3072（2048×2048 指定、1枚 11MB・生成 6分/枚）に変動した（Drive 実測で確定）。dispatch の `_w/_h` にはクランプが皆無で LLM の値が素通しだった。修正（真実のソース `_gen_unified_bridge.py` の KREA2_ENGINE）: ①dispatch に**解像度ガード**＝`user_text` にサイズ/形状の明示（`\d{3,4}x\d{3,4}`/正方形/スクエア/横長/縦長/横向き/解像度/画像サイズ/サイズを/高解像/square/landscape/portrait/resolution/aspect）が無ければ **1024×1536 を強制**（強制時は print で可視化）、明示時も **512〜2048 クランプ** ②tool XML の width/height description を「★通常は省略。ユーザー明示時だけ指定（未明示の指定は無視される）」に強化（`_krea2_build_openai_tools` で native tools に自動同期）。**注意**: Krea2 会話履歴は session_state 永続のため、ガード導入前の正方形指定の癖が履歴に残っていても物理遮断される（`/chat_reset` で履歴クリアも可）。キーワードに「大きく/小さく」を入れない（胸を大きく等と誤マッチする）。`/generate` スラッシュの width/height 明示指定はガード対象外（ユーザー直接入力のため）。このガード・クランプ・description 強化を外さない。
- **[Unified Bridge / Krea2] 指示追従度改修（2026-07-04）を巻き戻さない**: ユーザー報告「『○○にして』に返事はあるが生成画像に反映されない（衣装・背景・ポーズ、特に直前画像の修正指示）」の根治。原因は ①【衣装のリアリティ指針】の NG→OK 置換（メイド→仲居等）が**ユーザー明示指定にも無条件適用**されていた ②「絶対維持」の保護が身体特徴のみで衣装・背景・ポーズは多様化/売れ筋/季節連動に上書きされ放題 ③修正指示（「さっきのを○○にして」）に対する「最小差分編集」ルールが無く「使い回し厳禁」が正面衝突して毎回作り直し ④LLM が組んだ prompt がどこにも表示されず検証不能。**真実のソースは `_gen_unified_bridge.py` の KREA2_ENGINE（base Z-Image 側は未対応＝Krea2 で効果確認後に移植判断）**。修正: (A1)【ユーザー指定属性の絶対維持（最重要・多様化より優先）】に拡張＝衣装・背景・ポーズ・シチュ・構図・小物・色・照明も保護対象、優先順位「①明示指定 ＞ ②多様化・売れ筋・季節連動・リアリティ変換、②は未指定要素にのみ適用」を明文化 (A2)【衣装のリアリティ指針（おまかせ/自律提案時のみ・必読）】＝NG→OK 置換・コスプレ禁止リストをおまかせ時限定に（明示指定は忠実、素材描写の追加のみ常時可） (A3)【修正指示＝直前画像の最小差分編集（最重要）】新設＝直前 generate_krea2 の arguments を土台に指示要素だけ変更・使い回し禁止の対象外（count 節・自律提案節にも例外注記） (A4) tool description に明示指定の温存 + 最小差分編集を追記（native tools に自動伝播） (A5) 修正指示 few-shot 1 例追加（`</tools>` より後方＝`_krea2_build_openai_tools` 非破壊・`_KREA2_FEWSHOT` 抽出には含まれる） (B) **prompt 可視化**: dispatch が生成開始時に WF 投入前の LLM prompt をスポイラー表示（pool は 1 メッセージ集約・1880 字切詰・`||`→`│` エスケープ）。`krea2_show_prompt`（既定 1、`_TUNE_RANGE (0,1)`）で `/tune krea2_show_prompt 0` チャンネル別オフ (C) tool result を `生成完了: N 枚 / prompt= "<先頭200字>"` に拡張（trim 後の差分編集参照源） (D) `krea2_variance_strength` 既定 **20.0→10.0**（positive conditioning への直列ノイズを抑え衣装/背景/微細指定を通す。seed 多様性が要る量産は `/tune krea2_variance_strength 20`）。**ガードレール: おまかせ時の多彩化・使い回し禁止・実在感変換の意図は維持し、壊したのは「明示指定まで置換する」「修正指示まで作り直す」挙動だけ。この非対称（明示=忠実／おまかせ=多彩）を巻き戻さない。prompt スポイラー表示と tool result エコーを外さない（外すと追従不良が再びブラックボックス化する）。Colab 実機未検証。**
- **[Unified Bridge / Krea2] Krea2 会話履歴 `_chat_history_krea2` をセッション永続化から外さない（2026-06-30）**: `_gen_unified_bridge.py` が c5（base cell5）の save 辞書に `'krea2_chat_history'`（`globals().get('_chat_history_krea2',{})` を 40 ターンに trim）を、load に `_k2h = globals().get('_chat_history_krea2')` 経由の復元ループを repl_once で注入する。これが無いと **Krea2 だけ Colab 再起動のたびに文脈を失い、毎回同じ挨拶/提案を繰り返す**（Z-Image の `_chat_history_by_channel` は保存されるが Krea2 は別 dict）。`_chat_history_krea2` は cell6 定義のため save/load は `globals().get` で参照する（c5 定義時には未定義・実行時には存在）。
- **[Unified Bridge / Krea2] VAE は `qwen_image_vae.safetensors` を使う（`ae.safetensors` にしない）**: Krea2 は Qwen-Image 専用 VAE。Z-Image の `ae.safetensors`（Flux VAE）を使うとデコードが破綻する。- **[Discord Bridge 自動学習] `_finalize_review` / `_bulk_save`（NL tool `bulk_save` / `/bulk_save` スラッシュ共通）にある自動学習フック（`_create_sub_agent('auto_learn', _auto_learn_batch(...), channel_id)`）を外さない（2026-06-19、2026-07-03 に `_bulk_save` 内へ集約）**: 承認画像の自動分析が無効化され、ビジュアル学習が蓄積されなくなる。`ENABLE_AUTO_LEARN=False` で無効化するのが正しい方法。
- **[Discord Bridge 市場リサーチ] `_market_cache` の Drive 永続化（`market_cache.json`）を削除しない**: 3 日キャッシュで API 呼び出し頻度を抑える設計。削除すると毎セッション起動時に Civitai API + Grok を叩いてレート制限に当たる。
- **[Discord Bridge 市場リサーチ] Civitai API の `nsfw=true` パラメータを外さない**: アダルト市場リサーチ専用。外すと一般画像トレンドを取得して【売れ筋ガイド】の補完にならない。
- **[Discord Bridge 市場リサーチ] `_research_adult_market_via_grok` のクエリからアダルトキーワードを削除しない**: ヤフオク/FANZA/DLsite の AI グラビア売れ筋調査はアダルト市場特化のユーザー方針。一般化すると調査結果が薄まる。`XAI_API_KEY` 未設定なら graceful degrade（日本市場部分が空 dict）。
- **[Discord Bridge 実売リサーチ撤去記録（2026-07-21）] ヤフオク実売リサーチ 層1-3 をノートに復活させない**: 毎朝 JST 07:30 の自動スケジューラでヤフオク落札相場を分析・投稿していた層1-3（2026-07-14 追加）は**ユーザー要望で全撤去**した（両ノートで `_run_yahoo_sold_research`/`_analyze_sold_market`/`_run_market_daily`/`_scheduler_loop`/`MarketApplyView`/`SCHEDULE_CONFIG`/`APIFY_TOKEN`/`sold_insights`/`_market_scan_lock`/`_normalize_sold_item`/`_SOLD_VISION_SCHEMA_PROMPT` 等の grep = 0。パッチ `_patch_remove_market_research.py`、`_gen_unified_bridge.py` 再生成で unified 伝播）。**守るべきこと**: ①毎朝勝手にレポート投稿する自動リサーチをノートに再追加しない（不要とユーザー判断）②**手動の Civitai/Grok 市場リサーチ（`_run_market_research`・`/research`・`/research_show`・`_market_cache`・`_market_cache_fresh`・`_combine_market_insights`・`_research_adult_market_via_grok`・`_fetch_civitai_nsfw_trends`）と会話エンジンへの売れ筋注入（`_format_market_for_injection`）は残すので消さない**③`_format_market_for_injection` の末尾（`combined = (globals().get('_market_cache' ...` 〜 `return _out`）は generator の repl_once アンカーなので字句を変えない④`analyze_image_for_prompt` の `schema_prompt=None` デフォルト（後方互換）と `_analyze_image_via_grok` の schema 引数は残す⑤`_compat_block.py` の `_pull_items` から実売4ファイル（`yahoo_sold_data.json`/`sold_insights.json`/`sold_img_analysis_cache.json`/`sold_cost_ledger.json`）を再追加しない。旧パッチ `_patch_yahoo_sold_base.py`/`_patch_sold_vision_base.py`/`_patch_market_daily_base.py` は適用履歴として残るが機能は撤去済み。Colab/RunPod 実機未検証（撤去は机上・grep/compile 検証済み）。
- **[Discord Bridge] Grok エキスパート（会話 = `_GROK_MODEL`（secrets.env `GROK_MODEL` 上書き・既定 `grok-4.3`・provider xai）+ `reasoning_effort='high'` 常時、2026-07-14）を巻き戻さない**: `_GROK_MODEL` の env 上書き・動的 label/Choice（`f'Grok ({_GROK_MODEL})'`）を固定文字列に戻さない。**既定を `grok-4.5` にしない**（RunPod Pod は EU-RO-1 で xAI が EU に grok-4.5 API 未開放＝403 `not available in your region`。**OpenRouter 経由 `x-ai/grok-4.5` も同じ 403**＝OpenRouter は接続元情報を転送するため迂回不能、両方 2026-07-14 実機確認）。EU 開放後は secrets.env に `GROK_MODEL=grok-4.5` を足して再起動（コード変更不要）。`chat_turn`/`chat_turn_krea2` の grok 経路のみ `reasoning_effort='high'` を付与（ユーザー指示「グロックは常時エキスパート」）。**リトライで `_create_kw.pop('reasoning_effort', None)` する安全網を外さない**（非対応 400 のとき native→フラット化リトライで回復）。Vision フォールバック（`_analyze_image_via_grok`）/select-matching/市場リサーチは **xai 直 `grok-4` 固定**（Live Search は xai 専用 + EU で動作実績）で reasoning_effort を付けない（NSFW 画像解析・補助呼び出しの安定優先）。
- **[Discord Bridge サブエージェント] `_sub_agents` レジストリの 1 時間クリーンアップを外さない**: 完了/失敗タスクが無限蓄積してメモリリーク。`_sub_agents` は揮発設計（Drive 永続化しない）。
- **[Discord Bridge 自動学習] `chat_turn` の `_full_system` に `_visual_distill_inject` + `_market_inject` を注入する順序を変えない**: `_distill_inject`（手動蒸留）→ `_learn_inject`（手動学習例）→ `_visual_distill_inject`（自動ビジュアル蒸留）→ `_market_inject`（市場リサーチ）の優先順位。手動 > 自動を維持。
- **[Krea2 LoRA 学習] `synbai_krea2_lora_train_setup.ipynb` はノート直編集せず `_gen_krea2_lora_train.py` を編集して再生成する**: `_gen_hakase_setup.py` と同じジェネレータ方式。末尾に `ast.parse` + `json.load` + 退行チェック（code セルに `FluxTransformer2DModel`/`is_flux`/`ai-toolkit`/`CONFIG_PATH`/`TOOLKIT_DIR` が残っていないこと）+ Colab/RunPod 互換チェック（`from google.colab import` トップレベル 0 件 / `IS_COLAB` 存在 / `rclone` 実行呼び出しが全て column 0（無ガード）に無いこと）あり。
- **[Krea2 LoRA 学習] cell1/cell2 の Colab/RunPod 互換ブロックは `_compat_block.py` の `COMPAT_SECRETS`/`COMPAT_DRIVE` を import して埋め込む。テキストを手で複製しない**: 単一ソース（`_compat_block.py`）を書き換えれば全ノートに伝播する設計。cell1 の旧防御的 `_secret()`（`import os` + try/except の簡易版）は完全に COMPAT_SECRETS に置換済み（1 引数呼び出し `_secret("KEY")` は `default=""` で互換）。cell2/6/7 の RunPod 専用コード（models_cache/output の重量物 pull、cell6 の 60 秒 push デーモン、cell7 の単発 push）はこのノート固有のためベタ書きで良いが、必ず `if not IS_COLAB:` でガードし、二重起動ガード（`globals().get("_krea2_push_started")`）を外さない。
- **[Krea2 LoRA 学習] ai-toolkit / `is_flux` / `FluxTransformer2DModel` / diffusers 変換に戻さない（2026-06-29 切替）**: Krea2 は Qwen-Image アーキで、Flux 系クラスでは state dict キーが一致せず**構造的に絶対読めない**（cell6 diffusers 変換が毎回 exit 1 で失敗していた真因）。学習は必ず musubi-tuner の `krea2_train_network.py` + `--network_module networks.lora_krea2`。
- **[Krea2 LoRA 学習] `MUSUBI_COMMIT` を実機検証前にピンしない / krea2 サポート無し commit にしない**: krea2 は musubi で experimental・新しめ commit にのみ存在。`HEAD` で最新取得し、cell3 の `krea2_train_network.py` 存在 assert を外さない。実機成功後にハッシュへピン。
- **[Krea2 LoRA 学習] cell3 で numpy を force-reinstall（2.x 化）しない**: Colab の scipy/sklearn は numpy 1.x コンパイルで、numpy 2.x が入ると `compiled using NumPy 1.x cannot be run in NumPy 2.x` で transformers→musubi import がクラッシュする（2026-06-29 実機事象）。cell3 は `pip install "numpy<2"` で 1.x に固定する。musubi は numpy を pin せず 1.x で動くので互換。`--force-reinstall numpy` に戻さない。
- **[Krea2 LoRA 学習] `pip install -e .` の後に pinned 依存を unpinned で上書きしない**: musubi は `accelerate==1.6.0`/`safetensors==0.4.5`/`huggingface-hub==0.34.3`/`transformers==4.57.6`/`diffusers==0.32.1` を pin する。`-e .` の後に `pip install accelerate safetensors huggingface_hub ...`（unpinned）を流すと pin を壊す。cell3 で別途入れるのは `anthropic`（cell4 のキャプション用、musubi 非依存）のみにする。
- **[Krea2 LoRA 学習] cell3 で `lycoris-lora==2.2.0.post3` を `--no-deps` で固定する**: musubi の `hv_generate_video.py`（学習 import チェーン上）が `from lycoris.kohya import create_network_from_weights` を import するが、**lycoris-lora 3.x は kohya モジュールを削除済み**（LyCORIS main で 404 確認、Colab 同梱は 3.2.0.post2）。3.x だと cell6 が `cannot import name 'create_network_from_weights'` で落ちる（2026-06-29 実機）。2.x 最終版 `2.2.0.post3` が当該関数を持つ（`kohya/__init__.py:153`）。`--no-deps` 必須＝lycoris 2.x の install_requires が musubi の pin（transformers==4.57.6 / diffusers==0.32.1）を巻き戻すのを防ぐ。lycoris 3.x / 削除に戻さない。
- **[Krea2 LoRA 学習] cell3 の import スモークテストを外さない**: `import numpy, scipy, sklearn, transformers; from lycoris.kohya import create_network_from_weights; from musubi_tuner.krea2 import krea2_utils; import musubi_tuner.krea2_train_network` をサブプロセスで実行し、**学習 import チェーン全体**を **RAW(24GB)/TE(9GB) のDLや cache を始める前（cell3）に** 検証する。これが無いと lycoris/numpy 等の import エラーが cell6 まで遅延して時間を浪費する（実際 numpy→lycoris と 2 段で踏んだ）。`krea2_train_network` の import を smoke から外さない（cell6 と同じ import 経路）。
- **[Krea2 LoRA 学習] ベースは Krea2 RAW（`krea/Krea-2-Raw/raw.safetensors`）。Turbo fp8 で学習しない**: musubi 公式が「RAW で学習→Turbo に適用」を推奨。RAW を cell5 で Drive cache にDL（gated なら HF_TOKEN + ライセンス同意）。`--fp8_base --fp8_scaled` で実効 ~12.5GB に圧縮。
- **[Krea2 LoRA 学習] `--fp8_base --fp8_scaled` はペアで指定する（片方だけにしない）**: musubi は plain fp8（scaled 無し）を拒否する。
- **[Krea2 LoRA 学習] Automagic V2/V3 の vendoring / フォールバック / 制約セットを崩さない（2026-07-02 V2 導入、2026-07-05 V3 既定化）**: ①cell3 の `automagic{2,3}.py` DL は **pin 済み commit の raw URL** を使う（unpin すると ostris 側の breaking change を直撃。V3 は pin `55ce6570f2e45f16cc5f5ade256e5537bfac53f3`＝"Stable in my testing"、V2 は pin `f63221e`。V1 `automagic.py` は optimum.quanto 依存で持ち出し不可。**旧記述「V3 は実験的＝使わない」は HARUKI 2026-07-05 実績レシピを受けて撤回＝pin 運用で採用**）②**V3 に `--optimizer_args`（lr_bump/min_lr/max_lr）を渡さない**＝`Automagic3.__init__` にこれらの引数は存在せず TypeError で即死する（lr_bump 系は V2 専用）③automagic2/3 とも **`--max_grad_norm 0` 必須**（backward-fused hook が grad を解放済み＝clip は無意味な no-op）+ **gradient_accumulation_steps は 1 固定**（hook が backward 毎に発火するため >1 と非互換）④`--learning_rate` は開始 LR（V3 はグループ単位で自動適応する「出発点」。1e-3 超は警告される）⑤DL 失敗時の adamw8bit 自動フォールバック分岐を消さない（ネットワーク要因で学習が止まるのを防ぐ）⑥generator 末尾の退行チェックの ai-toolkit allowlist（automagic/ostris 行）を消さない（pin URL が誤検出される）⑦**optimizer 変更検出の resume ガードを外さない（2026-07-02 実機バグ）**: 別 optimizer の state（例: 旧 automagic2/adamw8bit 時代の `*-state`）を `--resume` すると state 初期化がスキップされ **`KeyError: 'exp_avg_sq_row'` 等で 1 step 目に即死**する（V2↔V3 も state キーが異なり非互換＝切替時はこのガードが自動退避する）。cell6 は `.last_optimizer` マーカーで state の出自を追跡し、不一致なら state を `*.bak_{旧opt}_{ts}` に退避して新規学習する（マーカー無し state は adamw8bit 時代とみなす）。マーカー書き込みは退避後（stale state の再 resume を構造的に防止）。この検出・退避・マーカーの 3 点セットを崩さない。
- **[Krea2 LoRA 学習] HARUKI 2026-07-05 レシピ（sigmoid / 3000 steps / 250 step 毎保存 / EXPORT_STEP 選別）を確認なしに巻き戻さない**: ①`TIMESTEP_SAMPLING="sigmoid"` が既定（musubi の `--timestep_sampling` choices に `sigmoid` あり＝"sigmoid of random normal"）。**sigmoid 選択時に `--discrete_flow_shift` を渡さない**（shift 系専用オプション）。旧挙動に戻すのは cell1 で `"shift"` を選ぶだけ（コード改変不要）②保存は `--save_every_n_steps {SAVE_EVERY_STEPS=250}`＝旧 `--save_every_n_epochs`（epoch 換算）に戻さない（HARUKI の「最適は 2000〜2750」は 250 step 刻みの中間 ckpt 比較が前提）③`--save_last_n_steps_state` を外さない（12 個の state dir が Drive を数十 GB 圧迫する。LoRA 本体 ckpt は全数残る設計）④step ckpt の命名は musubi 仕様 `{output_name}-step{step:08d}.safetensors`（state は `-step{step:08d}-state`、最終は `{output_name}.safetensors`）＝cell7 の `EXPORT_STEP` 照合・cell8 比較モードの step 抽出はこの形式に依存するため変えない。
- **[Krea2 LoRA 学習] テキストエンコーダは bf16（`Comfy-Org/Qwen3-VL/qwen3vl_4b_bf16.safetensors`）を cell5 でDLして使う。統合 Bridge の fp8_scaled を流用しない**: ComfyUI の `qwen3vl_4b_fp8_scaled.safetensors` は musubi のローダーで読めず TE キャッシュが exit 1 で失敗する（`--fp8_vl` フラグも存在しない）。VAE は統合 Bridge の `qwen_image_vae.safetensors` をそのまま流用可。
- **[Krea2 LoRA 学習] cell5 の TE/latents 事前キャッシュを学習(cell6)にマージしない**: `krea2_cache_text_encoder_outputs.py` / `krea2_cache_latents.py` でディスクキャッシュ → cell6 は純粋 DiT 学習。cell6 再実行の resume を速くするための分離。
- **[Krea2 LoRA 学習] cell6 の `--save_state` と `*-state` 自動 resume を外さない**: Colab 切断（12〜24h）後に cell6 再実行で `--resume {最新-state}` を自動付与して続行する。
- **[Krea2 LoRA 学習] エクスポートのメタデータ `ss_base_model_version=krea2` / `ss_network_module=networks.lora_krea2` を外さない**: `/lora` での互換性判定や将来のモデル管理に使用。既存メタを保持しつつ追記する設計。
- **[Krea2 LoRA 学習] 出力先 `synbai/unified_bridge/loras/krea2/` を他のパスに変えない**: 統合 Bridge の `loras/krea2/` ディレクトリを `_gen_unified_bridge_setup.py` がコピーする設計。別パスに置くと `/lora` コマンドで見つからない。
- **[Krea2 LoRA 学習] T4 (16GB) で学習を試みない**: VRAM 不足で OOM。RAW 12B + fp8 で rank=32 は A100 (40GB) 推奨。L4 (24GB) は rank≤16 + epoch 減で要検証。
- **[Krea2 LoRA 学習] Z-Image/Lumina2 の顔 LoRA（`jp_idol_kira` 等）を Krea2 に流用しない**: アーキテクチャ非互換。逆も同様（Krea2 用 LoRA は Z-Image に使えない）。
- **[LTX V2V setup] `SAM3Segment`（WF6 JustTalk）の提供パックは `1038lab/ComfyUI-RMBG` に固定する（`PozzettiAndrea/ComfyUI-SAM3` に戻さない、2026-07-02）**: RuneXX WF ノードの `properties.cnr_id=comfyui-rmbg` で実提供パックを確定。`PozzettiAndrea/ComfyUI-SAM3` は別実装で使わない。重み `facebook/sam3` は gated（`HF_TOKEN` 要）。真実のソースは `_gen_ltx_v2v_setup.py`（ノート直編集しない）。
- **[LTX V2V setup] cell3 の `_BYPASS_TYPES` type ベース bypass を外さない（2026-07-02）**: 未導入パック由来ノード `NormalizeAudioLoudness`（WF2/3/4、WanVideoWrapper 由来・音量正規化 skip は無害）と `easy showAnything`（WF1/3/7、easy-use 由来・デバッグ表示のみ）を top-level + subgraph 走査で `mode=4` にする。`SAM3Segment`（WF6）は RMBG で導入するので bypass しない。ANIMATEDIFF 残骸 bypass とパス正規化（`\\`→`/`）も同関数 `_norm_widget_paths` で維持。
- **各エージェントで分担して必ず作業する（上記「専門エージェント活用ルール」参照）**: 複雑なタスクは `.claude/agents/` の専門エージェント（notebook-patcher、discord-llm、wf-architect、colab-ops、qa-pipeline、Explore）を**必ず分担して並列起動**する。1 エージェントで全てを直列処理しない。調査は Explore、パッチは notebook-patcher、会話ロジックは discord-llm のように専門に振り分ける。
- **同じ間違い・エラー・バグを繰り返さない**: 過去に修正したバグ（インデント不整合、アンカー不一致、repl_once 不整合等）を再発させない。修正箇所は検証（AST parse、grep 計数、JSON validate）で必ず確認する。

## 今後の拡張候補 (アイデア)

- [ ] Civitai API トークン対応 (`google.colab.userdata` 経由)
- [ ] 起動時に VRAM 使用量を nvidia-smi でモニタリングするセル
- [ ] SYNBAI ThPilot からの画像生成 API 連携 (ComfyUI の `/prompt` エンドポイント叩く)
- [ ] 生成画像を AWS S3 (`synbai-thpilot-uploads`) に自動アップロードするオプション
- [x] ワークフロー JSON をバージョン管理（`Z_IMAGE_WORKFLOW` / `YAHUOKU2_WORKFLOW` としてノートに埋め込み済み）
- [ ] Prompt テンプレートの外部ファイル化 (`prompts/*.txt`)

**実装・修正・追加のたびに、この CLAUDE.md を必ず同時に更新する。**

---

## 参考リンク

- LTX2.3-10Eros GGUF: https://huggingface.co/vantagewithai/LTX2.3-10Eros-GGUF
- TenStrip LTX2.3-10Eros workflows: https://huggingface.co/TenStrip/LTX2.3-10Eros_Workflows
- LTX2.3 Comfy assets (Kijai): https://huggingface.co/Kijai/LTX2.3_comfy
- LTX-2 / Gemma text encoder assets: https://huggingface.co/Comfy-Org/ltx-2
- ComfyUI workflow-to-API converter endpoint: https://github.com/SethRobinson/comfyui-workflow-to-api-converter-endpoint

- ComfyUI: https://github.com/comfyanonymous/ComfyUI
- Z-Image Turbo (公式): https://github.com/Tongyi-MAI/Z-Image
- Z-Image Turbo (ComfyUI 配布): https://huggingface.co/Comfy-Org/z_image_turbo
- ComfyUI 公式 Z-Image 例: https://comfyanonymous.github.io/ComfyUI_examples/z_image/
- ComfyUI-Manager: https://github.com/ltdrdata/ComfyUI-Manager
- comfy_aimdo バグ Issue: https://github.com/Comfy-Org/ComfyUI/issues/13182
