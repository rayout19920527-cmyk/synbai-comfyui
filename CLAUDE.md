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
| `synbai_discord_bridge.ipynb` | **Discord 経由スマホ運用**（Z-Image Turbo、yahuoku2/3） | Discord で画像生成したいとき | T4/L4 |
| `synbai_discord_bridge_hidream.ipynb` | **Discord 経由スマホ運用**（HiDream-I1 Dev FP8、LoRA 対応） | Discord で HiDream 生成したいとき | **L4 専用** |
| `synbai_discord_bridge_video.ipynb` | **Discord 経由スマホ運用**（Wan 2.2 I2V 動画生成、Single / Chain / FLF） | Discord で動画生成したいとき | **L4 専用** |
| `synbai_ltx_hakase_setup.ipynb` | **Hakase setup ノート**（参考WF `LTX23_OmniNFT_ID-LoRA_SI2V_3Pass_Qwen36VL_Hakase` をノード18パック明示clone+モデル事前DL+品質WFパッチ。モデルを Drive cache に永続+ノードを bundle 化して bridge に渡す。UI で動作確認も可） | モデル/ノードの導入・更新時 | **A100 推奨** |
| `synbai_discord_bridge_ltx_hakase.ipynb` | **Discord Bridge — Hakase WF**（画像+台詞音声+意図で LTX 動画生成。Hermes 会話 + スラッシュ12個、画像/ハイブリッド bridge と同構造） | Discord で Hakase 動画を生成したいとき | **A100 推奨** |
| `synbai_discord_bridge_unified_setup.ipynb` | **統合 Bridge セットアップ**（Z-Image Turbo + Krea2 Turbo を 1 本の ComfyUI に。両モデル DL + カスタムノード + WF JSON + bundle 化） | 統合 Bridge の初回/構成変更時 | **L4 専用** |
| `synbai_discord_bridge_unified.ipynb` | **統合 Discord Bridge**（Z-Image Turbo × Krea2 Turbo を `/engine` でチャンネル別切替。顔 LoRA は `/lora` 選択。会話は現エンジンに自動ルーティング） | Z-Image と Krea2 を 1 本で使い分けたいとき | **L4 専用** |
| `synbai_krea2_lora_train_setup.ipynb` | **Krea2 顔 LoRA 学習**（musubi-tuner で 25 枚前後の顔写真から rank=32 LoRA を学習。Krea2 RAW ベース、Qwen-Image アーキ専用 `krea2_train_network.py`、**Optimizer=Automagic V3 + timestep=sigmoid + 3000 steps（HARUKI 2026-07-05 確定レシピ、最適 ckpt は 2000〜2750 から選別）**、Claude Haiku 自動キャプション、state resume、統合 Bridge へ自動配置） | Krea2 用の顔 LoRA を学習したいとき | **A100 推奨** |
| `synbai_ltx_v2v_setup.ipynb` | **LTX2.3 V2V 検証ノート（Route B）**（Wan で作った無音動画に LTX2.3 V2V で音声付加/長尺化。RuneXX 実 WF 7 本をネイティブ実行: Foley 音付け / Extend_Multi 4セグ長尺 / CustomAudio 参照音声+ID-LoRA / JustTalk リップシンク / JustDub 吹き替え。モデル/WF は 2026-07-02 に HF 実 API で全確定） | 長尺 15s+ や V2V 音声付加を検証したいとき | **A100 推奨** |
| `synbai_upscale.ipynb` | **アップスケール専用ノート**（ESRGAN モデルで生成済み画像を高解像度化。`input/` に画像を置く→セルを回す→`output/` に出るバッチ方式。**ComfyUI サーバーを立てず `spandrel` でモデル直ロード + タイル処理**。Discord bot も UI トンネルも無し。顔LoRA学習ノートと同じ操作感） | 生成画像を出品前に高解像度化したいとき | L4/RTX4000 帯（8GB+）でOK |

**実行順 (Z-Image Turbo)**: 初回は setup → 以降は使用ノートのみ。
**実行順 (Video Studio)**: 初回は `synbai_video_studio_setup.ipynb` → 以降は `synbai_video_studio.ipynb` のみ。
**実行順 (HiDream)**: 初回は `synbai_hidream_setup.ipynb` → 以降は `synbai_hidream.ipynb` のみ。
**実行順 (Discord Bridge Z-Image)**: Z-Image Turbo の setup が完了済みであること → `synbai_discord_bridge.ipynb` を実行。
**実行順 (Discord Bridge HiDream)**: HiDream の setup が完了済みであること → `synbai_discord_bridge_hidream.ipynb` を実行。
**実行順 (Discord Bridge Video)**: Video Studio の setup が完了済みであること → `synbai_discord_bridge_video.ipynb` を実行。
**実行順 (Krea2 LoRA 学習)**: 統合 Bridge の setup が完了済みであること（ベースモデル `krea2_turbo_fp8_scaled.safetensors` を参照）→ `synbai_krea2_lora_train_setup.ipynb` のセル1〜7 を順次実行。学習済み LoRA は自動で `synbai/unified_bridge/loras/krea2/` に配置され `/lora` コマンドで使用可能。
**実行順 (アップスケール)**: `synbai_upscale.ipynb` を開く → `synbai/upscale/input/` に画像を置く → cell1〜4 を順に実行 → `synbai/upscale/output/` に結果が出る。setup ノート不要（単体完結）。
**排他注意**: Z-Image Turbo / Video Studio / HiDream / Discord Bridge (Z-Image) / Discord Bridge (HiDream) / Discord Bridge (Video) / Discord Bridge (Hybrid Video) / Hakase setup (`synbai_ltx_hakase_setup.ipynb`) / Hakase Bridge (`synbai_discord_bridge_ltx_hakase.ipynb`) / LTX V2V (`synbai_ltx_v2v_setup.ipynb`) はすべて ComfyUI が 8188 ポートを占有するため同時起動不可。これらのノートは同時に 1 本のみ起動すること。Krea2 LoRA 学習ノート・**アップスケールノート（`synbai_upscale.ipynb`）**は ComfyUI を起動しないため他ノートと同時実行可能（ただし GPU は共有）。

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

Krea2 Turbo は統合 Discord Bridge の第2エンジンとして使用する（HiDream を完全置換）。standalone HiDream ノート群はロールバック用に温存。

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
| LoRA チェーン | 品質系 3 本常時 ON + NSFW 系 2 本条件付き (`LoraLoaderModelOnly` 直列連結) |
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
| 品質系 (常時ON) | `Krea2-realism-V1.safetensors` | 1.49GB | リアリズム品質 | 0.7 | `krea2_realism_strength` | 常時 |
| 品質系 (既定OFF) | `igbadie-krea2-turbo.safetensors` | 218MB | 品質向上 | 0.0 | `krea2_igbadie_strength` | `/tune krea2_igbadie_strength 0.7` で有効化 |
| 品質系 (既定OFF) | `Detailer-KREA2.safetensors` | 11MB | ディテール強化 | 0.0 | `krea2_detailer_strength` | `/tune krea2_detailer_strength 0.7` で有効化 |
| NSFW系 (条件付き) | `k2-herpov-v2.safetensors` | 218MB | POV/アングル | 0.7 | `krea2_herpov_strength` | scene_type=oral/sex かつ strength>0 かつ ファイル存在 |
| NSFW系 (条件付き) | `krea2_nud3.safetensors` | 218MB | ヌード強化 | 0.7 | `krea2_nud3_strength` | **scene_type=oral/sex/lesbian（`_gate_scenes`、2026-07-10 lesbian 追加）またはヌードプロンプト検出（`_krea2_prompt_is_nude`、`krea2_nud3_auto=1` 既定、2026-07-06）** かつ strength>0 かつ ファイル存在 |

LoRA 配置先: `loras/krea2/`（setup の `MODELS` で DL→Drive cache→copy）。strength=0 のときはノード非挿入（ComfyUI がファイル存在を要求するため）。全 strength は `/tune` で Discord からチャンネル別に調整可能。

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

### Hybrid Video (Wan 2.2 x LTX2.3) — 【廃止 / archived 2026-06-11】

> **注記（2026-06-11）**: Hybrid Video ノート（`synbai_video_hybrid_setup.ipynb` / `synbai_discord_bridge_hybrid_video.ipynb`）は **Hakase ノートに置き換えて削除済み**。以下の技術記述は **Hakase が移植したガード（`/prompt` 400 多層ガード・WF→API 変換・会話エンジン等）の系譜・出典として残す**（ファイル自体はもう無い）。新規作業は Hakase 側（`synbai_ltx_hakase_setup.ipynb` / `synbai_discord_bridge_ltx_hakase.ipynb`）で行う。

Hybrid Video (`synbai_video_hybrid_setup.ipynb` / `synbai_discord_bridge_hybrid_video.ipynb`) is a separate validation stack. It does not modify Video Studio behavior.

| Item | Design |
|---|---|
| Runtime | Google Colab **A100 40GB 推奨**（`QUALITY_PROFILE="a100"`）または L4 24GB（`QUALITY_PROFILE="l4"`）。GPU チェックは VRAM ベース（≥39GB=A100 ◎ / ≥22GB=L4 最低ライン / <22GB=OOM 警告） |
| 品質プロファイル | `QUALITY_PROFILE`（cell 1、setup/bridge 同値）。`"a100"` = **LTX 10Eros Q8_0 GGUF (22.8GB, bf16 相当)** + **gemma fp8 `gemma_3_12B_it_fp8_scaled.safetensors` (13.2GB)**。`"l4"` = LTX Q5_K_M (16GB) + gemma fp4 (9.45GB)。`DEFAULT_LTX_QUANT` / `GEMMA_ENCODER_FILE` がプロファイルから導出され、MODELS の `enabled` も `(QUALITY_PROFILE=="a100"/"l4")` で切替（プロファイルの分だけ DL）。**bf16 は不可**: LTX2.3 は 22B、bf16 は ~42GB で A100 40GB にも収まらないため Q8_0 が実用最高品質 |
| Goal | Reproduce a practical Wan2.2 + LTX2.3 hybrid flow from the X reference screenshots in a Discord-operated notebook |
| Discord operation | `/hybrid image audio prompt duration_sec resolution seed wan_strength ltx_quant face_lora face_lora_strength identity_source`; normal messages are also supported when `OPENROUTER_API_KEY` is set |
| Input | Discord image attachment + audio attachment + prompt; natural chat reuses the latest image/audio attachments remembered per channel |
| UI access | Cell 3 starts localhost.run by default and prints `ComfyUI debug URL: https://*.lhr.life`; no Discord `/ui` command is added |
| Discord channel secret | Accepts `DISCORD_CHANNEL_ID` or existing `DISCORD_CHANNEL_IDS`; when multiple IDs are provided all are enabled and `DISCORD_CHANNEL_ID` remains the first ID for compatibility |
| Architecture | **Single graph** (Wan 2.2 + LTX2.3 in one ComfyUI workflow), not two separate jobs. Wan nodes are injected into the TenStrip LTX UI workflow and the Wan decode output feeds the LTX image-conditioning path. The whole pipeline runs as one `/prompt` submission. |
| Workflow file | `synbai_hybrid_wan_ltx_single_graph.json` (the TenStrip LTX template with Wan 2.2 nodes injected by setup cell 2) |
| Workflow persistence | Edited UI workflow is stored at `synbai/video_hybrid/workflows/synbai_hybrid_wan_ltx_single_graph.json`; bridge cell 2 restores Drive first, cell 4 syncs local UI saves back to Drive with archive backup |
| Wan stage (in-graph) | Wan 2.2 I2V A14B GGUF Q5_K_M High/Low noise injected nodes; `SYNBAI Wan Guide Decode` (`VAEDecode`) output is rewired into LTX node 530 via link 1598 |
| LTX stage (in-graph) | TenStrip `10Eros_10SNodes_TripleSample_Custom-Audio-Music-Video.json` base, patched for LTX2.3-10Eros GGUF (audio/lipsync final) |
| Default LTX model | プロファイル依存: a100 → `10Eros_v1-Q8_0.gguf` / l4 → `10Eros_v1-Q5_K_M.gguf`（both `vantagewithai/LTX2.3-10Eros-GGUF`、`LTX_QUANT_FILES` に q8/q5/q4。`/hybrid ltx_quant` で都度選択可、既定 `DEFAULT_LTX_QUANT`） |
| LTX text encoder | プロファイル依存: a100 → `gemma_3_12B_it_fp8_scaled.safetensors` / l4 → `gemma_3_12B_it_fp4_mixed.safetensors`（`GEMMA_ENCODER_FILE`、`Comfy-Org/ltx-2`）+ `ltx-2.3_text_projection_bf16.safetensors` |
| LTX VAE | `LTX23_video_vae_bf16.safetensors` + `LTX23_audio_vae_bf16.safetensors` |
| LTX LoRA | TenStrip distilled LoRA + `ltx23_edit_anything_global_rank128_v1_9000steps_adamw.safetensors` + **OmniNFT RL LoRA** (`Kijai/LTX2.3_comfy` → `loras/LTX-2.3-OmniNFT-RL-Lora_bf16.safetensors`, comfy name `ltx23/...`, default strength `0.65`, `OMNINFT_LORA_ENABLED=True`); optional LTX-compatible face LoRA from `loras/ltx23/face/` |
| Conversational LLM (Hermes) | 会話制御 = **Hermes 4 405B** via OpenRouter (`VIDEO_LLM_MODEL = _get_secret_optional("VIDEO_LLM_MODEL", "nousresearch/hermes-4-405b")`, secret 上書き可)。ネイティブ `<tool_call>` XML、ツール = `generate_hybrid_video` / `set_video_tuning` / `ask_clarification`。1 ターン 1 生成。**フルアダルト方針**（explicit 許可、refusal/置換/警告禁止、未成年・実在人物・非合意暴力のみ拒否） |
| Claude 補助 (Anthropic) | `claude-haiku-4-5-20251001` で 4 機能: プロンプト整形/翻訳 (`video_refine_prompt` / `/free`)・参照画像分析 (`analyze_reference_image_video` / `/ref`)・代表フレーム Vision QA (`_inspect_video_frame`、生成後フックで通知)・学習/蒸留 (`add_video_good_example` / `distill_video_examples` / `/learn` `/distill`)。`ANTHROPIC_API_KEY` 未設定なら graceful degrade |
| 数値チューニング (3 層) | `VIDEO_TUNING` dict (cell 1 既定値) + `/video_set`・`/video_show`・`/video_reset` (チャンネル別、`_video_tuning_by_channel`/`_get_video_tuning`) + 会話 `set_video_tuning` ツール。露出: Wan サンプラー(`wan_steps`/`wan_cfg`/`wan_sampler`/`wan_scheduler`) / LTX LoRA 強度(`ltx_distilled_1_strength`/`ltx_distilled_2_strength`/`ltx_edit_anything_strength`/`omninft_strength`) / 顔・ID(`face_lora_strength`/`wan_strength`/`identity_source`) / 出力(`crf`/`fps`)。型・範囲は `VIDEO_TUNING_SPEC` で検証し、`_merge_tuning(tuning)` で `generate_hybrid_video → _patch_*` に伝播。再ビルド不要 |
| UI-to-API conversion | Requires `comfyui-workflow-to-api-converter-endpoint` and its `/workflow/convert` endpoint |
| Custom nodes | ComfyUI-GGUF, VideoHelperSuite, KJNodes, WanVideoWrapper, LTXVideo, 10S-Comfy-nodes, rgthree, ComfyMath, RES4LYF, workflow converter |
| Drive tree | `synbai/video_hybrid/` |
| Outputs | `outputs/ltx_audio/` (input audio copy), `outputs/final/` (single-graph final video). `outputs/wan_guides/` is legacy and only written by the unused two-job helpers |
| Bundle | `video_hybrid_bundle.tar.zst` |
| ComfyUI path | `/content/synbai_video_hybrid/ComfyUI` |

Design note: the exact X-post graph is not fully recoverable from screenshots alone. The implemented workflow is a reproducible **single-graph Wan-guide → LTX audio-final** design based on public TenStrip 10Eros Custom-Audio workflow assets, with Wan 2.2 I2V nodes injected so guide generation and audio/lipsync run in one graph.

Single-graph link note: in the TenStrip base, link `1598` originally routes `663:0 (ImageResizeKJv2) → 530:0 (ResizeImageMaskNode) IMAGE`. Setup cell 2 injects the Wan node chain ending in `SYNBAI Wan Guide Decode` (`VAEDecode`) and moves link `1598`'s source to that decode node, so the LTX reference-image path consumes the Wan output. At runtime, `wan_strength > 0` keeps link 1598 sourced from the Wan decode; `wan_strength <= 0` reverts it to original source `663` (the raw input image).

Legacy two-job note: `_run_wan_guide()` and `_run_ltx_audio()` (separate Wan-then-LTX jobs) still exist in bridge cell 5 as defined-but-unused helpers. The active path is `generate_hybrid_video() → _run_single_graph_hybrid()`. Do not re-route generation back through the legacy helpers without explicit instruction.

GGUF patching note: the original TenStrip graph uses `CheckpointLoaderSimple`, `LTXAVTextEncoderLoader`, and `LTXVAudioVAELoader` for a bf16 checkpoint path. Bridge cell 5 (`_patch_10eros_ui` / `_patch_single_graph_ui`) rewires those UI graph links to `UnetLoaderGGUF` (node 513), video/audio `VAELoader` (514/515), and `DualCLIPLoader` (516), inserts the OmniNFT/face LoRA chain, then converts the patched UI graph through `/workflow/convert`.

/prompt 400 根治の三重ガード（2026-06-09）: 過去に `/hybrid` が `/prompt` 400 で連続失敗していた（① ローダー 513-516 が converter から bypass に見え clip/vae/audio_vae/model 欠落、② Wan サンプラー scheduler が `'unipc'`＝scheduler ではなく sampler）。対策:
1. **`_patch_10eros_ui`**: 既存の `mode=0` 化（513-516）に加え、**出力リンク無しの孤立/重複ローダー（UnetLoaderGGUF/DualCLIPLoader/VAELoader/Checkpoint/LTXV* 系、例 646/616/617）を物理削除**して converter の混乱を排除（wired な 513-516 は削除されず、削除後に存在 assert）。
2. **`'unipc'` を全廃**: bridge/setup 両ノートの Wan サンプラー widgets（`"euler", "unipc"`）と `WAN_WORKFLOW_API` の `"scheduler": "unipc"` を `"simple"` に置換。`VIDEO_TUNING['wan_scheduler']='simple'` と一致。
3. **`_run_single_graph_hybrid` の二段 preflight**: `_assert_patched_executable(patched)`（convert 前＝513-516 mode==0 と Wan scheduler valid を検査、NG なら原因 node を明示 raise）+ `_repair_and_assert_api(api)`（convert 後＝KSampler(Advanced) の無効 scheduler を `'simple'` に強制矯正し、`/object_info` の required 入力欠落を `/prompt` 前に検出）。converter 非依存の最終安全網。
4. **デバッグ/緊急スイッチ**（cell1）: `DEBUG_DUMP_WORKFLOW`（既定 True、`patched` UI と変換後 `api` を `OUTPUT_BASE/debug/` に保存）/ `FORCE_RESEED_WORKFLOW`（既定 False、True で bridge cell2 の Drive-first 復元を skip し bundle/seed のクリーン WF を使用）。
5. **`dry_run_hybrid()`**（cell5）: Discord を介さず load→patch→preflight→convert→repair→api preflight を実行（`/prompt` は投げない）。連続失敗時の高速切り分け用。問題解決後は `DEBUG_DUMP_WORKFLOW=False` 推奨。

`wan_strength` (single-graph semantics): `> 0` keeps link 1598 sourced from `SYNBAI Wan Guide Decode`, so the LTX reference-image path consumes the Wan-generated guide. `<= 0` reverts link 1598 to original source `663`, passing the raw input image directly to LTX (no Wan guide influence). This is a guide-routing switch, not an LTX denoise strength. `_validate_runtime_single_graph_ui(..., require_wan_link = wan_strength > 0)` enforces the expected wiring per request.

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
├── synbai_discord_bridge.ipynb            # Discord Bridge — Z-Image Turbo スマホ運用（既存ノートと排他）
├── synbai_discord_bridge_hidream.ipynb    # Discord Bridge — HiDream Studio スマホ運用（既存ノートと排他）
├── synbai_discord_bridge_video.ipynb      # Discord Bridge - Video Studio smartphone workflow (exclusive)
├── synbai_ltx_hakase_setup.ipynb          # Hakase setup（ノード18パック明示clone+モデルDrive永続+bundle化+品質WFパッチ）
├── _gen_hakase_setup.py                    # synbai_ltx_hakase_setup.ipynb を生成するスクリプト（真実のソース）
├── synbai_discord_bridge_ltx_hakase.ipynb # Discord Bridge — Hakase WF（画像+音声+意図で動画、Hermes会話+スラッシュ12）
├── _gen_hakase_bridge.py                   # synbai_discord_bridge_ltx_hakase.ipynb を生成するスクリプト（真実のソース）
├── synbai_ltx_v2v_setup.ipynb              # LTX2.3 V2V 検証ノート（Route B: Wan無音動画→音声付加/長尺化、RuneXX WF 7本）
├── _gen_ltx_v2v_setup.py                   # synbai_ltx_v2v_setup.ipynb を生成するスクリプト（真実のソース）
├── synbai_upscale.ipynb                    # アップスケール専用ノート（ESRGAN・spandrel 直ロード・input/→output/ バッチ、ComfyUI 非起動）
├── _gen_upscale.py                         # synbai_upscale.ipynb を生成するスクリプト（真実のソース）
├── synbai_discord_bridge_unified_setup.ipynb # 統合 Bridge セットアップ（Z-Image + Krea2 Turbo を 1 ComfyUI に）
├── _gen_unified_bridge_setup.py            # synbai_discord_bridge_unified_setup.ipynb を生成（真実のソース）
├── synbai_discord_bridge_unified.ipynb     # 統合 Discord Bridge（Z-Image × Krea2 Turbo を /engine 切替・/lora 顔LoRA）
├── _gen_unified_bridge.py                  # synbai_discord_bridge_unified.ipynb を生成（真実のソース）
├── synbai_krea2_lora_train_setup.ipynb     # Krea2 顔 LoRA 学習ノート（musubi-tuner, Krea2 RAW ベース, A100 推奨）
├── _gen_krea2_lora_train.py                # synbai_krea2_lora_train_setup.ipynb を生成するスクリプト（真実のソース）
├── _patch_bulk_speed.py                    # 大量生成(200枚)+速度最適化パッチスクリプト
├── _patch_auto_learn.py                    # 自動学習+アダルト市場リサーチ+サブエージェントパッチスクリプト
├── _patch_ckpt_anatomy.py                  # チェックポイントスコアベース選択+解剖精度向上パッチスクリプト
├── _patch_session_persist.py               # セッション状態 Drive 永続化パッチスクリプト
├── _patch_torch_guard.py                   # cell2 torch保護（requirements から torch 系除外+CUDA事後検査+自動復元）パッチスクリプト（2026-07-03）
├── _patch_audit_fixes_base.py              # 全機能監査19バグ修正のbase部（B2/B11/B12/B14-B19、2026-07-03）
├── _patch_remove_mosaic.py                 # base/unified からモザイク機能を完全撤去するパッチスクリプト（2026-07-07）
├── _patch_remove_yolo_nsfw_setup.py        # setup の Pussy.pt/Penis.pt DL ブロックを撤去するパッチスクリプト（2026-07-07）
├── _compat_block.py                        # Colab/RunPod 両対応 互換ブロックの単一ソース（COMPAT_SECRETS/COMPAT_DRIVE、2026-07-07）
├── synbai_e2e_smoke.ipynb                   # Colab/RunPod 互換レイヤー E2E 自己診断（環境/同期/復元/生成の4層を ✅/❌ 判定、Phase 1 信頼#C）
├── _gen_e2e_smoke.py                        # synbai_e2e_smoke.ipynb を生成するスクリプト（真実のソース）
├── _patch_env_compat_base.py               # base bridge に互換レイヤーを適用するパッチスクリプト（2026-07-07）
├── _patch_yahoo_sold_base.py               # ヤフオク実売リサーチ 層1（データ取得＆セラーリサーチ）base パッチ（2026-07-14）
├── _patch_sold_vision_base.py              # ヤフオク実売リサーチ 層2（落札画像 Vision 要素分析 + schema 引数化）base パッチ（2026-07-14）
├── _patch_market_daily_base.py             # ヤフオク実売リサーチ 層3（スケジューラ/レポート/生成還流 + /market_*）base パッチ（2026-07-14）
└── _patch_grok_expert_base.py              # Grok を grok-4.5 + 会話 reasoning_effort='high' 常時化する base パッチ（2026-07-14）
```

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

### Discord Bridge ノート (`synbai_discord_bridge.ipynb`) のセル構造

| # | 種類 | 役割 |
|---|---|---|
| 0 | Markdown | タイトル・**既存ノートとの排他注意**・Discord Bot セットアップ手順（Bot 作成 / Token 取得 / Colab Secrets 登録）・コマンドリファレンス |
| 1 | Code | **設定**: `DRIVE_KIND` / `PROJECT_DIR="SYNBAI_ComfyUI"`（Z-Image Turbo と共有）/ `COMFY_PORT=8188` / **`REVIEW_PORT=8189`** / Discord・LLM Secrets 読み込み + **`PIPELINE_CONFIG`** dict（4 キー: `approved_subdir` / `rejected_subdir` / `qa_concurrency`（Vision QA 並列数）/ `selection_status_ttl_hours`（選択ステータス TTL）。**旧 `MOSAIC_CONFIG` のモザイク機能は 2026-07-07 に完全撤去**） |
| 2 | Code | GPU 確認 + Drive マウント + **bundle 存在チェック**（`comfyui_bundle.tar.zst` を再利用、未発見なら setup ノート実行案内）+ bundle 展開 + **uv pip install**（ComfyUI 依存 + `discord.py` + `anthropic` + `google-api-python-client` + `pyngrok` + `typing_extensions>=4.14`。typing_extensions は openai SDK が `Sentinel` を要求し RunPod イメージの古い版で `ImportError: cannot import name 'Sentinel'` になるため明示（2026-07-07 実機）。**zstd インストールは apt 索引が空でも `apt-get update` してリトライ**＝RunPod のコンテナ再作成で毎回発火する）+ モデル copy（parallel 2）+ Drive API 認証 |
| 3 | Code | ComfyUI **非ブロッキング** Popen 起動（`comfy_proc` を globals に保持、`.wait()` しない）+ `_wait_port` 待機 + **オプションで localhost.run UI トンネル**（`ENABLE_TUNNEL=True` 時、`--listen 0.0.0.0 --enable-cors-header "*"` + `*.lhr.life` URL、`tunnel_proc`。cloudflared/trycloudflare はブラウザ 403 のため不可） |
| 4 | Code | **WF テンプレート**: `_load_wildcard_texts` / `_extract_prefix/suffix` / `_strip_skin_tokens` / `_inject_trigger` / `_sanitize_pool_item` + **`PROMPT_TUNING`** dict（`lora33/46_strength` / `shift` / `prefix_mode='lean'` / `suffix_mode='costume_safe'` / `skin_realism=True` / `anatomy_anchor=True`）+ `_LEAN_PREFIX_BODY` / `_SCENE_SUBJECTS`（scene_type 別主語 dict: solo/pov/oral/sex）/ `_SUFFIX_COSTUME_SAFE` / `_SUFFIX_MINIMAL` / `_SUFFIX_POV` / `_SUFFIX_ORAL` / `_SUFFIX_SEX` / `_REALISM_SKIN_CLAUSE` / `_ANATOMY_CLAUSE` + **`_make_yahuoku_wf(variant, costume, pose, *, tuning=None, scene_type='solo')`**（scene_type=solo/pov/oral/sex。pov/oral/sex は PREFIX の「alone in frame」除去・scene 専用 SUFFIX 使用。anatomy_anchor で Node42 末尾に解剖学的正確性アンカーを付与）。チューニングは `PROMPT_TUNING` 書き換え → cell4→5 再実行で即反映 |
| 5 | Code | **ヘルパー定義**: `_submit_workflow` / `_wait_for_completion_images` / **`generate_yahuoku(variant, count, costume_pool, pose_pool, channel_id=0, scene_type='solo')`**（scene_type を `_make_yahuoku_wf` に伝播）/ **`ab_test_yahuoku`**（A/B 比較）/ **`_good_examples`** + **`add_good_example`** + **`_load/save_learned_examples`**（学習能力: 成功例を Drive に永続化し次回生成時に system injection）/ **`analyze_reference_image(image_bytes, media_type)`**（Claude claude-haiku-4-5 Vision で参照画像を分析し costume/pose/scene_type を抽出）/ `_drive_share_link` + 各種ヘルパー群。**自動ビジュアル学習**（`_visual_examples` / `_analyze_approved_image` / `_auto_learn_from_approved` / `_auto_distill_visual` / `_format_visual_distilled_for_injection`）+ **市場リサーチ**（`_market_cache` / `_fetch_civitai_nsfw_trends` / `_research_adult_market_via_grok` / `_run_market_research` / `_format_market_for_injection`）+ **サブエージェント**（`_sub_agents` / `_create_sub_agent` / `_run_sub_agent` / `_get_agent_status`）。**Hermes 4 会話エンジン**: `_CHAT_SYSTEM`（【性行為構図 scene_type】/【表情・感情表現】/【体型バリエーション】/【アングル・構図】/【日本の日常背景】/【自律提案の判断指針】/【売れ筋ガイド】を追記）/ `_NL_TOOLS`（generate_yahuoku に `scene_type` enum 追加、計 13 ツール想定）/ `chat_turn`（学習例 `_learn_inject` を extra_system に動的挿入）+ **自動検品＆レビュー確定**: `_inspect_one_image`（Claude Vision haiku の JSON カテゴリ判定。**`clothing_only`（衣類破綻）かつ `confidence=high` のみ reject**。手足欠損・手足クロップ・指破綻・プロポーション破綻・不確実・拒否/エラーは pass。`_QA_REJECT_TYPES={'clothing_only'}`、2026-06-08 にユーザー要望で反転）/ `_inspect_batch`（Semaphore=`qa_concurrency` 並列）/ `_reject_image`（rejected/{date}/ へ move）/ `_save_approved`（approved/{date}/{variant}/ へ copy）/ `_finalize_review`（合格 sid を `_save_approved` 経由で（モザイクなしで無加工のまま）approved 保存、サマリ送信）/ **`_bulk_save`**（選択画像を `_save_approved` 経由で無加工のまま approved/{出品タイトル or date/variant}/ へ保存、旧 `_save_selected`／selected/ フォルダへの無加工コピーは廃止。戻り値 dict = `{ok_count, fail_count, saved_by_variant, errors, album}`）/ `_run_qa` / **`_post_generation_pipeline`**（生成後フック: 検品→reject 退避→`_start_review_session`、検品/レビュー無効・トンネル無し・レビュー進行中は `_reply_results` フォールバック）。`_execute_tool` の generate_yahuoku は `_post_generation_pipeline` 経由に差し替え。新グローバル `_review_sessions` / `_review_token_index` / `_review_tunnel_url`。`generate_yahuoku` の結果 dict に `scene_type` を追加 |
| 6 | Code | **診断セル**（オプション実行）: ComfyUI プロセス確認・ポート疎通・ログ末尾・WF 疎通テスト + **`export_runtime_workflow(variant, scene_type, tuning)`**（実行時 API WF を `/object_info` でスロット解決して **UI グラフ JSON に変換**し `user/default/workflows/synbai_runtime_v{v}_{scene}.json` へ保存→ComfyUI UI で目視。末尾で v2 sex/solo を自動 export） |
| 7 | Code | **Discord bot ブロック実行**: **`_reply_results`**（`_register_image` で sid 発行 → `ImageActionView(sid)` ボタン付き送信 → `_ensure_status_message`/`_refresh_status`）+ **`ImageActionView`**（⬜選択 の 1 ボタン、`timeout=None`、`custom_id` = `synbai:toggle:{sid}`。旧 🔍検査 ボタン `InspectButton` はモザイクプレビュー専用だったため 2026-07-07 に削除）+ **`BulkDeleteConfirmView`**（一括削除二段階確認、owner_id チェック、timeout=30）+ スラッシュコマンド **32** 個登録（既存 5: `/lora_set` `/lora_reset` `/queue` `/cancel` `/chat_reset` + 切替系 4: `/model` `/checkpoint` `/checkpoint_reset` `/pose` `/pose_clear` + チューニング 3: `/tune` `/tune_show` `/tune_reset` + 選択系 5: `/select_all` `/select_clear` `/select_show` `/bulk_save` `/bulk_delete` + 学習/参照 3: `/ref` `/learn` `/distill` + レビュー 2: `/review_link` `/review_cancel` + **自動学習/リサーチ 5: `/learn_show` `/distill_visual` `/research` `/research_show` `/agents`** + **Phase 0 3: `/status` `/help` `/panel`（2026-07-14）** + **実売リサーチ 3: `/market_scan` `/market_report` `/market_auto`（2026-07-14）**。計 **38** 個。**モザイク調整 4 + `/bulk_mosaic` は 2026-07-07 のモザイク撤去で削除**）+ **`on_message`** + **`on_ready`**（`bot.add_dynamic_items(ToggleButton)` で View 永続化）+ **スワイプ検品レビュー Web アプリ**（aiohttp: `_REVIEW_HTML` SPA / `_build_review_app` ルート `/r/{token}`・`/queue`・`/img/{sid}`・`/verdict`・`/finalize` / `_start_review_web_server` / `_start_review_tunnel`（**ngrok** `pyngrok` + `NGROK_AUTHTOKEN`、`NGROK_DOMAIN` 設定時は固定ドメインで URL 不変、起動時 `ngrok.kill()`）/ `_review_watchdog`（daemon thread、ngrok 死活監視→自動再接続）/ `_review_thumb`（ローカル JPEG サムネイルキャッシュ）/ `_start_review_session`（survivors 登録→token URL を Discord 投稿）/ `_finalize_review_safe`（finalize を background task で実行）)+ **`await bot.start()` 前に Web サーバ+トンネル起動**（`ENABLE_SWIPE_REVIEW` 時）+ finally で `ngrok.kill()` + `_review_runner.cleanup()` |

**画像分析（構図抽出）＝Vision-in-Chat + フォトリアル画質固定（2026-06-17）:**

チャットに画像を貼って「**この構図で○○を生成**」「これ分析して」ができる。会話エンジン（Hermes/Grok）はテキスト専用で画像ブロックを直接受けられないため、**画像→Claude Sonnet Vision で構図抽出→説明文を system 注入（`img_desc_inj`）→会話エンジンが『構図流用＋被写体差替』で生成**する Hakase 実証済みパターンを流用。

- **モデル**: `_VISION_MODEL = 'claude-opus-4-8'`（cell1、**2026-07-02 に Sonnet 4.6→Opus 4.8 へ昇格**＝現行最高精度 Vision・高解像度 2576px 対応）。構図抽出（`analyze_image_for_prompt`）と `/ref`（`analyze_reference_image`、旧 Haiku ハードコードを `_VISION_MODEL` 化 + max_tokens 600→2000）が使用。QA（`_inspect_one_image`）・refine・distill は **Haiku 据え置き**（コスト。生成毎に最大50枚走る QA を昇格しない）。ハッシュキャッシュで同一画像は 1 回だけ課金（Opus で ~$0.01-0.02/枚）。
- **Vision 精度一括改修（2026-07-02、パッチ `_patch_vision_accuracy.py`）**: 全コード分析で**チャット添付画像の分析がデッドコード**（`analyze_image_for_prompt` 呼び出し箇所ゼロ・`_img_desc_cache` 書き込みゼロ＝会話 LLM に画像情報が一切渡っていなかった）と判明し根治。①**populate-on-miss 配線**: `chat_turn`/`chat_turn_krea2` がキャッシュミス時に `🔍 添付画像を分析中…` を送信→`_asyncio.to_thread(analyze_image_for_prompt, ...)` 実行→キャッシュ格納（失敗時は `⚠️ 画像分析に失敗` を明示）。②**スキーマ 12 キーに拡充**（`_IMG_ANALYSIS_SCHEMA_PROMPT` 共通定数）: composition/pose/expression/lighting/background/costume/hair/body/color_palette/scene_type/**prompt_en**（そのまま使える再現用英語プロンプト草稿 3-6 文）/summary_ja。max_tokens 1024→4096。③**Grok Vision フォールバック**（`_analyze_image_via_grok`、grok-4 マルチモーダル・`_llm_client('xai')` 経由・image_url data URI）: Claude が拒否/失敗/空のとき自動でリトライ＝NSFW 参考画像でも解析が止まらない。XAI 未設定は graceful skip。④**注入の verbatim 化**: 構造化フィールド + prompt_en 原文を注入し「prompt_en を土台に被写体・衣装だけ差し替え、構図・ポーズ・ライティングは維持」と指示（会話 LLM による希釈防止）。base `_CHAT_SYSTEM` に【画像が添付されたとき】節を新設（従来は無かった）+ `_CHAT_SYSTEM_KREA2` の【画像添付時】を prompt_en/正直ルール込みに強化。⑤**/ref エンジン分岐**（generator repl）: krea2 チャンネルの `/ref` は `generate_krea2_discord` ループ（count≤5、tuning/ckpt/face_lora 反映）→ `_post_generation_pipeline(..., 'ref-krea2')` 経由＝旧「Krea2 チャンネルでも Z-Image で生成」の engine mismatch を解消。
- **構図抽出 `analyze_image_for_prompt(image_bytes, media_type) -> dict`（cell5）**: Sonnet 4.6 Vision で `composition / pose / lighting / background / costume / subject / scene_type / summary_ja` を JSON 抽出。`composition/pose/lighting/background` は流用、`costume/subject` は差し替え基準。
- **キャッシュ**: `_recent_image_by_channel`（cid→`{bytes,media_type,hash}`、最新1枚・揮発）+ `_img_desc_cache`（hash→抽出 dict、同一画像の再課金防止）。どちらも cell5 定義・Drive 永続化しない（揮発）。
- **`on_message`（cell7）**: `message.attachments` の画像（`content_type` が `image/*` か拡張子）を `await att.read()` で `_recent_image_by_channel` に記録。**画像のみ（テキスト空）でも破棄せず**「この画像を分析して」を既定文として `chat_turn(_text, ...)` に渡す（旧 `if not content.strip(): return` を「画像も無ければ return」に緩和）。bot自身・チャンネルID・`/`始まりの4ガードは維持。
- **注入**: `chat_turn` の `_full_system` に `+ _img_desc_inj`（`_ckpt_inject` と同方式、改行 `chr(10)`、loop 前に1回計算）。`_CHAT_SYSTEM` に「画像が添付されたとき」運用ルール1ブロック追加（構図流用＋被写体差替で即 generate_yahuoku、選択肢列挙禁止）。`ANTHROPIC_API_KEY` 未設定なら `img_desc_inj=''` で graceful degrade。
- **フォトリアル画質固定**: `_PHOTOREAL_CLAUSE`（cell4、スマホ/デジカメ撮り風＝amateur smartphone photo, photorealistic, natural daylight, true-to-life skin texture, slight sensor noise, not illustration…）を `_make_yahuoku_wf` の `_JAPANESE_ANCHOR` 直後（`_inject_trigger` 前）で全生成に常時注入。`PROMPT_TUNING['photoreal']=1`（既定 ON＝実質固定）+ `_TUNE_RANGE['photoreal']=(0,1)` → `/tune photoreal 0` で off。`_REALISM_SKIN_CLAUSE`（肌）とは役割分離（こちらは撮影媒体・写真質感）、`_strip_skin_tokens` には通さない。
- **日本衣装リアリティ固定（2026-06-20、v2 強化）**: `_JAPANESE_STYLE_CLAUSE`（cell4、realistic everyday Japanese clothing with visible fabric texture such as cotton weave or wool knit, natural wrinkles and fit, not cosplay, not shiny synthetic fabric, not anime-inspired）を `_PHOTOREAL_CLAUSE` 直後に注入。`PROMPT_TUNING['japanese_style']=1`（既定 ON）+ `_TUNE_RANGE['japanese_style']=(0,1)` → `/tune japanese_style 0` で off。**v2 根本対策（2026-06-20）**: v1 は _CHAT_SYSTEM テキスト指示のみで不十分だった。根本原因＝`_build_hermes_tools_xml()` の few-shot 例文がコスプレ風衣装（cheerleader/maid cafe/kunoichi）を教えており LLM がそれを模倣。v2 は (C1)5-count few-shot / (C2)30-count few-shot の全 costume_pool を日本リアル衣装（素材+フィット+日本地名）に全差替 + (C3)インライン例文差替 + (C4)【衣装のリアリティ指針】をカテゴリ別 NG→OK 変換表に拡充 + (C5)売れ筋衣装からコスプレ系除去（バニー/チア/メイド→弓道/仲居/カフェ店員）+ (C6)NL_TOOLS description に fabric/fit 必須を明記 + (C7)_JAPANESE_STYLE_CLAUSE に cotton weave/wool knit 等の具体素材追加。パッチスクリプト `_patch_costume_v2.py` で適用。
- **unified（Krea2 エンジン）追従**: 真実のソースは base → `_gen_unified_bridge.py` 再生成で Z-Image 側自動伝播。Krea2 は generator の文字列パッチで①**`_KREA2_PHOTOREAL_CLAUSE` をプロンプト末尾に常時付加**（2026-07-03 新設。※旧記述「顔アンカー直後に `_PHOTOREAL_CLAUSE` 常時前置」は**実装が存在しなかった誤記＝デッドドキュメント**で、Krea2 のフォトリアル語は LLM 任せでばらついていた。Krea2 専用定数を新設し `generate_krea2_discord` の `_build_krea2_wf` 直前で `krea2_photoreal` tuning（既定 1、`/tune krea2_photoreal 0` で off）ゲート+重複ガード付きで末尾付加。肌色・体型・年齢の語は含めない＝年齢アンカー/属性維持と競合させない）② `chat_turn_krea2` に画像分析注入（`_recent_image_by_channel`/`_img_desc_cache`/`analyze_image_for_prompt` はエンジン非依存で共用。2026-07-02 に populate-on-miss 化）③ `/ref` の krea2 エンジン分岐（2026-07-02）。※`analyze_reference_image_krea2` という関数は存在しない（旧記述の誤り、/ref は共通 `analyze_reference_image` を使用）。standalone `synbai_discord_bridge_hidream.ipynb`（HiDream ロールバック用）は**意図的に不変**。
- **on_message 改修に伴い generator アンカー同期済み**: `await chat_turn(message.content,...)` → `await chat_turn(_text,...)`（routing も `_text`）。base の on_message を変える際は `_gen_unified_bridge.py` の routing アンカーも `_text` 基準で同期する。

**チェックポイント一覧の実機グラウンディング（2026-06-17、捏造防止）:**

「今選べるチェックポイント教えて」等に対し会話エンジンが架空モデル名（`yaoxing-001-2.1-super-resolution` / `Anything V3` 等）を捏造する問題への対策。`chat_turn` の `_full_system` 組み立てに **`_ckpt_inject`（実機 `AVAILABLE_CKPTS` の実在ファイル一覧＋当該チャンネルの現在値）を毎ターン動的注入**し、「一覧以外の名前を創作するな・空なら未配置と正直に言え・切替は `set_checkpoint`/`/checkpoint`」を明示する（hybrid bridge の `media_inj` と同手法）。改行は `chr(10)` で組み立て（ipynb 文字列エスケープ事故回避）。`globals().get('AVAILABLE_CKPTS', [])` / `globals().get('_DIFFUSION_MODEL', '')` でガード。**真実のソースは base `synbai_discord_bridge.ipynb` cell5 の `chat_turn`。`_gen_unified_bridge.py` で unified へ伝播**（generator は `_full_system` を触らないため自動反映）。`_ckpt_inject` の注入と「一覧以外を創作しない」文言を外さない。

**会話型ディスカッション相棒モード（チャット入力・メイン操作）:**

`DISCORD_CHANNEL_IDS` に登録されたチャンネルにテキストを投稿するだけで会話エンジン（既定 Hermes、`/model` で Grok 切替可）が意図を解釈して画像を生成する。スラッシュコマンド（32 個）との併用可。**複数チャンネルは会話履歴・LoRA 設定が独立**（チャンネル別 dict で管理）。

- **Hermes が毎回 `costume_pool` と `pose_pool` を新規生成**: プールは使い捨て、Drive 永続化なし
- **生成方式は 1 枚 1 抽選**: `generate_yahuoku` が `random.choice` で costume_pool/pose_pool から 1 件ずつ選び `_make_yahuoku_wf(variant, costume, pose)` を呼ぶ。`{A|B|C}` ガチャ構文は WF 内に存在しない（撤廃済み）。ImpactWildcardProcessor は `mode='populate'` で単一文字列を受け取るだけ
- **PREFIX/SUFFIX/トリガーワード/美肌クローズは自動付与**: LLM は衣装+背景・肌質感・髪型・髪色・ポーズ+構図の英語自然文を担当（2026-05-24 より肌/髪の記述を解禁）。体テカリ（oily sheen 等）はBridge runtime に SUFFIX から剥がされるため costume_pool 内で自由に記述可。**肛門系の解剖学的詳細（anus visible / puckered anus / anal exposure / spread cheeks 等）は SUFFIX 非カバーのため pose_pool に書いてよい（2026-05-24 解禁）**。美肌（透明感のある健康的な白肌）は `_REALISM_SKIN_CLAUSE` が Node100 末尾に自動付与—costume_pool に汎用美肌語を重複させない
- **おまかせ時は【売れ筋ガイド】から構成**: Hermes の `_CHAT_SYSTEM` に市場リサーチ反映の【売れ筋ガイド】ブロックを追加済み。ユーザー明示テーマがなければガイドの衣装・ポーズ・背景から 5+5 で生成。背景は「素材・光の向き・奥行き」を具体描写する
- **プロンプト追従チューニングは `PROMPT_TUNING` で管理**: LoRA 強度・PREFIX/SUFFIX 種別・美肌クローズの ON/OFF は cell-4 の `PROMPT_TUNING` dict を書き換えて cell4→5 再実行で即反映（bundle 再ビルド不要）。A/B 比較は `ab_test_yahuoku()` で実施（Drive `ヤフオク_ABテスト/` に同一 seed で設定違いを保存）
- **即実行 + 楽しい相棒（2026-05-27 改修）**: 画像生成リクエストは即 `generate_yahuoku` を呼ぶ（A/B/C 提示してユーザーに選ばせるのは禁止）。テーマも枚数も曖昧でも自分で variant/衣装/ポーズ/枚数を仮決定して即実行。結果メッセージには楽しく一言添え、自然な次提案を 1〜2 件さりげなく混ぜるのは OK（選択肢列挙形式 A) B) C) は禁止）。1 ターン 1 生成・count≤5・並列 tool_calls 禁止は維持。
- **文脈を引き継ぐ**（「もう 3 枚」→ 直前と同じ variant/衣装で 3 枚）
- **会話履歴**: 最大 20 ターン保持（bot 再起動または `/chat_reset` でクリア）。「リセット」「忘れて」テキストでもクリア可
- **モデル（チャンネル別切替対応、2026-06-08）**: 既定は Nous Hermes 4 405B（OpenRouter 経由）。`/model hermes|grok` でチャンネルごとに **Grok 4（xAI 直 `api.x.ai`）** に切替可能。実装は `_LLM_REGISTRY`（hermes=openrouter / grok=xai、それぞれ model/provider/label）+ `_DEFAULT_LLM_KEY='hermes'` + `_model_key_by_channel`（揮発 dict）+ `_resolve_llm(channel_id)`（grok 選択でも `XAI_API_KEY` 未設定なら hermes に graceful fallback）+ `_llm_client(provider)`（provider 別クライアントキャッシュ `_llm_clients`、引数なし呼び出しは openrouter で後方互換）。`chat_turn` / `_llm_select_matching` は `_resolve_llm(channel_id)` で client/model を解決。`temperature=0.7`、`_CHAT_SYSTEM` に explicit/NSFW 許可文言入り。`<think>...</think>` ブロックは `_strip_thinking()` で除去してから Discord 送信・履歴保存。**両モデルとも OpenRouter/xAI の `tools` パラメータを使わずネイティブ `<tool_call>` XML 形式で function calling を実装**（`_to_hermes_messages()` で API 呼び出し時に変換、内部履歴は OpenAI 形式で維持）。Grok は XML プロトコルを共用するため parser/converter のコード分岐は不要
- **コスト**: input $1 / output $3 per 1M tokens（OpenRouter 経由）。prompt caching なし（OpenRouter 非対応）。1 ターンごとに system + tools XML + 履歴がフル課金
- **`on_message` の安全ガード 4 条件**: bot 自身のメッセージ・チャンネル ID 不一致・`/` 始まり（スラッシュコマンド）・空文字 → すべてスキップ
- **`_chat_history_locks`**: チャンネル別 `asyncio.Lock()` dict（`_get_history_lock(channel_id)` で取得）。並行投稿時の履歴競合を防止（チャンネル間は並列実行可）
- **`_execute_tool`**: ツール名 → 既存ヘルパー（`generate_yahuoku` 等）へのディスパッチャ（生成系は `asyncio.to_thread` 経由）。`_reply_results` は cell-7 で定義されるが runtime 参照のため問題なし
- **`_prune_history`**: 先頭削除時に孤立 tool_result を `tool_call_id` で追跡して連続削除するガードを実装
- **Developer Portal 設定必須**: Bot ページ → Privileged Gateway Intents → Message Content Intent を **ON** にしないと `message.content` が空文字になり無反応になる（コード側の `intents.message_content = True` だけでは不十分）
- **agentic loop 上限 5 周**: 暴走防止のため 5 周で強制打ち切り

**Discord Bridge の設計差異（他ノートとの違い）:**
- **既存 Z-Image Turbo の `comfyui_bundle.tar.zst` と Drive モデルを再利用**（setup ノートの再実行不要、`PROJECT_DIR` を同じ値にする）
- `synbai_comfyui.ipynb` と同じ 8188 ポートを使うため**排他起動**（どちらか片方のみ）
- セル3 が ComfyUI を非ブロッキング起動し、セル7 が `await bot.start()` で Colab をブロック継続（idle 死防止）
- WF は UI 形式（yahuoku2/3.json）をファイルから読むのではなく API 形式の Python dict を手書きし、wildcard_text は `_make_yahuoku_wf(variant, costume_pool, pose_pool)` で動的生成（`_ui_to_api()` 汎用変換は KSampler `control_after_generate` 等の hidden widget 問題があるため採用しない）
- LoRA strength は `/lora_set` コマンドで `_lora_overrides_by_channel[channel_id]` を更新し、次回生成に反映（ノート再起動でリセット）。チャンネルごとに独立
- **プールはリクエストごとに使い捨て**: `_extra_scenes` / `discord_extra_scenes.json` 関連コードは撤廃済み（旧ファイルが Drive 上に残っていても無視）
- **トリガーワード注入**: `_inject_trigger()` が `<Prompt Start>` の直後に未注入のトリガーをすべて注入。`_TRIGGERS` はリスト形式 — `{2: ['DISUKE,', 'zitpussy,', 'anus,'], 3: ['jp_idol_kira,', 'zitpussy,', 'anus,']}` — 顔 LoRA トリガー + Node 46（spread legs v1-1.safetensors）のトリガーワード両方を一括注入する。yahuoku2.json / yahuoku3.json は編集しない。

### アダルト最適化（2026-06-15、追従強化 / 男性絡み / NSFW ベース / 男性器 LoRA）

ヤフオク WF の「プロンプト追従が弱い（爆乳・フェラ構図）」「男性との絡みが出ない」を解消する一括改修。**真実のソースは `synbai_discord_bridge.ipynb`（base）の cell4/cell5。`_gen_unified_bridge.py` で unified へ伝播**。Phase 2（ControlNet）は別途。**2026-06-20 に Detailer 4 台（FaceDetailer/DetailerForEachDebug node 70-85）と Detail Daemon（SamplerCustomAdvanced node 3s/3d/3n/3g/3b）を完全削除**。解剖破綻対策は node 7 negative + `_ANATOMY_CLAUSE` positive + `_validate_and_fix_costume()` に移行。

- **A. NSFW ベース差替（存在ベース自動フォールバック）**: cell4 で `_DIFFUSION_MODEL_PREFERRED='zImageTurboNSFW_90.safetensors'`（UNET 単体・`model.diffusion_model.*` のみ＝`UNETLoader` drop-in）が `diffusion_models/` に**在れば使い、無ければ `z_image_turbo_bf16.safetensors` に自動フォールバック**（`os.path.exists` 判定 → `_DIFFUSION_MODEL` に解決、未配置時は print 通知）。node16 の `unet_name` を `_DIFFUSION_MODEL` に。**NSFW チェックポイント未配置でも素モデルで生成が止まらない**（2026-06-15、`Value not in list: unet_name` 実機エラーで graceful 化）。qwen_3_4b/ae は流用。
- **B. cfg チューナブル化**: `PROMPT_TUNING['cfg']`（既定 1.0）。KSampler(node3) の cfg を `t['cfg']` に。1.5〜2.0 で追従向上（A/B 推奨、画風/速度トレードオフ）。Z-Image Turbo は guidance≈0 蒸留のため cfg=1.0 では追従が弱く negative も無効。
- **C. 男性絡みフル対応**: `_SCENE_SUBJECTS` の `oral`/`sex` 主語に男性パートナー（フェラは男性器+顔、sex は挿入明示）。`_SUFFIX_ORAL`/`_SUFFIX_SEX` を男性器・接触・体位明示に強化。`_MALE_TRIGGERS = ['uncutpenis,']` を `_inject_trigger(prefix, variant, scene_type)` が **scene_type=oral/sex のときのみ** 注入。男性器 LoRA `_LORA_MALE = 'uncutpenis_ZIT_v4.2.safetensors'`（trigger `uncutpenis`、zimage 互換）を **node48** に scene_type=oral/sex かつ `male_lora_strength>0` のとき直列挿入。
- **D/④ 爆乳**: `_CHAT_SYSTEM` の【体型バリエーション】で爆乳を主語直後に強く前置するよう指示。爆乳スライダー LoRA `_LORA_BREAST = '(ZIT)_Breast-Slider.safetensors'` を **node49** に `breast_slider_strength>0`（既定 0=無効）で挿入。プロンプトより確実。
- **LoRA チェーン動的化**: node46 の後ろを `_extra_loras`（48/49）で条件付き直列。末尾を `_model_out`/`_clip_out` として node61/node6 の clip 参照に配線（無挿入時は従来どおり `['46',...]`）。
- **setup**: `synbai_comfyui_setup.ipynb` + `_gen_unified_bridge_setup.py` の `dl()` に `CIVITAI_TOKEN`（Authorization ヘッダ、`google.colab.userdata`）対応、`MODELS` に NSFW チェックポイント/男性器・爆乳 LoRA の hook（`enabled=False`、Civitai gated → URL 埋め+token か手動 Drive 配置）。`Penis.pt` は Drive に配置済み（setup cell3 の DL ブロックは 2026-07-07 に削除、既存ファイルは残置）。
- **既定値は安全側（既存挙動を壊さない）**: `breast_slider_strength=0.0`/`cfg=1.0`。男性器 LoRA は oral/sex のみ。運用者が `PROMPT_TUNING` を書き換え→cell4→5 再実行で即反映（bundle 再ビルド不要）。
- **Z-Image LoRA はアーキ非互換**: Flux/Illustrious/SDXL/Pony の男性器 LoRA は Lumina2 系の Z-Image にロード不可。`ss_base_model_version=zimage` の LoRA のみ使用。
- **モデル受領済み**: `zImageTurboNSFW_90.safetensors`（NSFW UNET）/ `uncutpenis_ZIT_v4.2.safetensors`（男性器）は `参考WF/`（非コミット）にあり、Drive の `diffusion_models/`・`loras/` へ配置。Breast-Slider は追加 DL。
- **Phase 2（ControlNet・別実施）**: 「希望構図」の決定打は **`ZImageFunControlnet`（comfy-core ネイティブ）+ `ModelPatchLoader`** + control union `Z-Image-Turbo-Fun-Controlnet-Union-2.1-2602-8steps.safetensors`（`models/model_patches/`）+ openpose テンプレ。**base bridge は `873de5f` にこのノードが無いため `COMFYUI_COMMIT` 更新が前提**（実機ゲート）。`comfyui_controlnet_aux` は既に CUSTOM_NODES 済み。

### アダルト最適化 ラウンド2（2026-06-16、URL自動 / futanari根治 / ControlNet体位強制 / チェックポイントDiscord選択）

ユーザー不満「URL が自動で出ない」「生成に解剖破綻が多い（女性に男性器=futanari / 体位崩れ）」「checkpoint を Discord で選びたい」への対応。**統合 Bridge（HEAD）優先・base(873de5f) は availability gate でスキップ**。cfg=1.0 据置（規律で抑制）。

- **R2-A URL 自動**: cell1 `ENABLE_TUNNEL` 既定 **True**（localhost.run robust 版で cell3 に `★ ComfyUI UI URL: *.lhr.life` 自動表示）。
- **R2-B futanari 根治**（positive 規律ベース・cfg=1.0 据置）:
  - **会話 LLM の scene_type 規律**: `_CHAT_SYSTEM` + `_NL_TOOLS` で「曖昧な依頼で oral/sex を推測しない。フェラ/挿入を明示か ask_clarification 後のみ。既定 solo」。誤 oral/sex を防ぐ。
  - **男性解剖の注入を male LoRA 実在でゲート**: `_make_yahuoku_wf` 冒頭で scene_type=oral/sex かつ `os.path.exists(loras/uncutpenis...)==False` のとき **scene_type を solo に降格**（男性主語/uncutpenis トリガーが LoRA 無しで入って女性に男性器が合成される＝futanari の最大要因を排除）。
  - node7 に `deformed anatomy, extra fingers, missing fingers, fused digits, extra limbs, missing limbs, futanari, woman with penis` negative 追記（cfg=1.0 では無効・`/tune cfg 1.2` で有効化可能）。
  - **起動レポート**: cell4 で実ロード `_DIFFUSION_MODEL` + `AVAILABLE_CKPTS` + 男性器/爆乳 LoRA 有無 + ControlNet 利用可否を print（NSFW fallback も即判明）。
- **R2-C ControlNet（体位強制）**: cell4 `_make_yahuoku_wf` に `control_image` 引数。`_cn_on = control_image and controlnet_strength>0 and _CONTROLNET_AVAILABLE` のとき **`LoadImage(93)→DWPreprocessor(94, openpose)→ModelPatchLoader(95)→ZImageFunControlnet(96, model=61, model_patch=95, image=94, strength)`** を注入し、サンプラー node3 の model を `_sampler_model=['96',0]` に。`_CONTROLNET_AVAILABLE` は cell4 が `/object_info/ZImageFunControlnet` で判定（873de5f は無し→skip）。`PROMPT_TUNING['controlnet_strength']`(0.9)。`_CONTROLNET_UNION` = `Z-Image-Turbo-Fun-Controlnet-Union-2.1-2602-8steps.safetensors`（`model_patches/`、両 setup MODELS：unified=enabled True/base=False、`MODEL_SUBDIRS`+makedirs に `model_patches` 追加）。`/pose image:` で添付→`_upload_pose_image`→`_pose_by_channel`、`/pose_clear`。`_get_pose(channel_id)` を generate_yahuoku が `control_image` に渡す。
- **R2-D /checkpoint Discord 選択**: cell5 `_checkpoint_by_channel` + `_get_checkpoint_override`、generate_yahuoku が `overrides['16.unet_name']` を上書き。`AVAILABLE_CKPTS`（cell4 で `diffusion_models/` scan）。cell7 `/checkpoint name:`（autocomplete で動的候補）+ `/checkpoint_reset` + cell5 `set_checkpoint` chat tool。
- スラッシュ計 **17→32**（R2 +`/checkpoint` `/checkpoint_reset` `/pose` `/pose_clear`、R3.1 +`/tune` `/tune_show` `/tune_reset`、自動学習/リサーチ +`/learn_show` `/distill_visual` `/research` `/research_show` `/agents`。モザイク調整 4 コマンドは 2026-07-07 のモザイク撤去で削除）。`_make_yahuoku_wf` 署名 = `(variant, costume, pose, *, tuning, scene_type, control_image)`（unified gen が末尾に `face_lora` 追加）。`generate_yahuoku` は `tuning=_get_effective_tuning(channel_id)` を渡す。

### アダルト最適化 ラウンド3（2026-06-16、WF 再確認）

R1/R2 の WF を Explore 2本 + 参考 `ZIT.json` 照合で監査 → **バグなし確定**（base Python clean / unified は generator で正常伝播 / WF リンク整合 全分岐 OK / **ControlNet 順序は参考と一致＝`MSA→ZImageFunControlnet→sampler` で正しい** / `ZImageFunControlnet` の `vae` は optional で省略正）。

**注記（2026-06-20）**: 当初このラウンドで導入した Detailer 4 台（FaceDetailer/DetailerForEachDebug node 70-85）と Detail Daemon は**完全削除済み**。解剖破綻対策は node 7 negative（`deformed anatomy, extra fingers, missing fingers, fused digits, extra limbs, missing limbs, futanari, woman with penis`）+ `_ANATOMY_CLAUSE` positive + `_validate_and_fix_costume()` runtime バリデーションに移行。

### 大量生成対応 + 速度最適化（2026-06-18）

ユーザー要望「100〜200 枚の大量生成」「速度向上」への一括改修。**真実のソースは `synbai_discord_bridge.ipynb`（base）の cell4/cell5。`_gen_unified_bridge.py` で unified へ伝播**。パッチスクリプト `_patch_bulk_speed.py` で適用。

- **A. count 上限 50→200**: `_NL_TOOLS` schema `maximum`/`_execute_tool` 検証/`_CHAT_SYSTEM` count 範囲を全て 200 に統一。pool `maxItems=30`（15×15=225 組み合わせ）は据置で 200 枚に十分。1 ターン 1 生成ガードは維持（1 回の `generate_yahuoku` で count=200）。
- **B. 進捗報告 `progress_fn`**: `generate_yahuoku` に `progress_fn` パラメータ追加。`_execute_tool` が `asyncio.run_coroutine_threadsafe` で sync→async ブリッジし Discord に `⏳ N/total 完了` を送信。interval: count≤10=毎枚、<50=10枚毎、≥50=20枚毎。
- **C. 大量生成時 Discord 出力最適化**: スワイプレビュー無効フォールバック時、30 枚超の個別投稿はチャンネル氾濫のため Drive パス付きサマリー 1 件に切替。スワイプレビュー有効時は既存フローで問題なし。

### 枚数配分（確定配分モード）+ 返事保証 + 5周警告バグ修正（2026-06-29）

ユーザー不満「『各シチュ3枚ずつ計21枚』と指示しても1シチュを21枚生成する」「返事がない」「いきなりキューして生成開始する」への一括対応。**真実のソースは `synbai_discord_bridge.ipynb`（base）の cell5。`_gen_unified_bridge.py` で unified の Z-Image エンジンへ自動伝播**（generator は該当箇所を触らないため再生成だけで反映）。パッチスクリプト `_patch_count_distribution.py` + `_patch_count_distribution2.py` で適用。

- **A. 確定配分モード `count_per_costume`（Fix1）**: `generate_yahuoku(..., count_per_costume: int = 0)` を追加。`0`=従来どおり count 回 `random.choice`（ランダム抽選）。`1以上`=`costume_pool` の各要素を**ちょうど N 枚ずつ**生成（`costume_jobs` を `for _c in costumes: costume_jobs.extend([_c]*N)` で構築、count は無視、総枚数=`len(costume_pool)×N`）。pose は各画像 `random.choice` で多様化。進捗計算は `_total=len(costume_jobs)` 基準。`_execute_tool` は `cpc=params.get('count_per_costume',0)` を取得し、`cpc>0` のとき `_eff_total=len(costume_pool)×cpc` を 1〜200 で検証（範囲外は理由付きで却下）、label を「N枚（Mシチュ各K枚）」表示に。`_NL_TOOLS` schema に `count_per_costume`（integer, min 0, default 0）プロパティ追加、`_CHAT_SYSTEM` の【count とプールサイズの判断指針】に per-シチュ固定枚数ルール追加、`_build_hermes_tools_xml` few-shot に「3シチュ各2枚=6枚」の実例追加。**「各シチュ N 枚ずつ」「7種類の衣装で各3枚」は必ず count_per_costume を使うよう誘導**。
- **B. 生成前に必ず一言返す（Fix2）**: `_build_hermes_tools_xml` ヘッダを「tool_call の直前に短い相棒コメント（1行・日本語）を**必ず**書く・本文ゼロの bare tool_call 禁止」に強化（旧「one-liner は任意（can）」→ MANDATORY）。`_CHAT_SYSTEM` 会話モードに【返事の鉄則】追加。これで Hermes の preamble（`visible_text`）が生成前に送信され「いきなり生成・返事なし」を解消。
- **C. chat_turn の 5周警告 誤発火バグ修正（Fix2）**: `chat_turn` の hop loop は生成後 `break` で抜けるが、`break` 直後の `await channel.send('⚠️ ツール呼び出しが 5 周を超えました。中断します。')`（for-else でも return でもない素の後続文）が**生成の度に必ず実行**されていた（会話の締めが誤警告になり「まともな返事がない」体感の一因）。修正: 生成完了時は `if not _visible_sent: 締めの一言を送信` → `_mark_session_dirty()` → **`return`**。これで誤警告は出ず、preamble が無かった場合も締めの一言が必ず届く。`_visible_sent`（`visible_text` 送信時 True）で二重送信防止。「5周警告」は本来の 5 hop 枯渇時のみ発火。
- **D. Krea2 エンジン側にも同等修正（`_gen_unified_bridge.py` の KREA2_ENGINE、パッチ `_patch_krea2_distribution.py`）**: Krea2 の `generate_krea2` は単一 `prompt`＋count 設計で「各シチュ N 枚」を表現できなかった。**`prompt_pool`（各シチュの自然文プロンプトのリスト）+ `count_per_prompt`** を新設し、`chat_turn_krea2` の generate ディスパッチが `_prompt_jobs = [p for p in prompt_pool for _ in range(N)]` で**各シチュちょうど N 枚**を生成（総枚数=prompt_pool件数×N、count は無視、200 上限）。`_KREA2_TOOL_XML` schema・header（preamble 必須）・few-shot（3シチュ各2枚=6枚）・`_CHAT_SYSTEM_KREA2`（返事の鉄則 + per-シチュルール）を base と同方針で追加。**返事保証**: preamble 必須化 + 生成後 `if _results and not visible_text:` で締めの一言フォールバック。**Krea2 の `chat_turn_krea2` には base のような「5周警告誤発火」バグは無い**（生成後 `break`→ループ後に警告 send が無い構造）ため C は base 限定。Krea2 は `_engine` で `/engine krea2` 選択時に有効。

### 生成ターン信頼性一括改修（2026-07-02、「生成キューが一発で入らない/会話がうまくいかない」根治）

ユーザー報告「会話のやり取りがうまくいかない」「生成キュー一発ではいらない」への一括対応。全コード分析（Explore×3）で鮮度切れ・ツール定義・resolved-key ゲートは正常と確認し、原因はロジック設計と特定。**真実のソース: base cell5 は `_patch_turn_reliability.py`（B/C/J/A/E）+ `_patch_native_history.py`（D/K）で適用、Krea2 側は `_gen_unified_bridge.py` の KREA2_ENGINE 直接編集 + [F] repl。generator 再生成で unified へ伝播済み。Colab 実機未検証。**

- **[A] 生成意図リトライ 3 層化（両エンジン）**: 旧・単層判定（Krea2=user_text 8 語→「おまかせで10個」「水着でちょうだい」等を取りこぼし＝**prose-only 応答時に何もキューされない主因**／base=visible_text 汎用語→誤爆リスク）を再設計。強=user_text の明示生成語（生成/作成/描いて/描く/作って/出して/いっとく）or 数量 regex `\d+\s*(枚|個|つ|点|種|パターン|案|セット)` → `_hop<2`、native は次 hop で **forced tool_choice**。弱=user_text のカジュアル依頼語（ちょうだい/ください/欲しい/見せて/おまかせ/いろいろ/頼む等）→ `_hop==0` の 1 回のみ・オプトアウト文付き nudge。bot コミットメント=visible_text の明示宣言 regex（いっとく|いくよ|生成する|作るね等）のみ・`_hop==0` 限定（07-01 誤爆の再発防止）。旧 8 語の「枚」は数量 regex に移行（「さっきの3枚どれが良かった？」誤爆防止）。
- **[B] base バリデーション可視化 + スロット非消費**: `generate_yahuoku` の costume_pool/pose_pool/cpc/count 検証 NG は `await channel.send(_err)` で必ず表示。失敗（`❌` / `generate_yahuoku エラー` 始まり）は `_gen_calls_this_turn` を増やさない → hop 継続で LLM がツールエラーを見て同一ターン内で自己修正（5 hop 上限で有界）。従来は無言でスロット消費しターン終了＝Z-Image 側の「キューが入らない」。
- **[C] `_strip_thinking` の tool_call 救出（両エンジン）**: 未閉鎖 `<think>` で EOF まで削除する際、尾部の**完結した** `<tool_call>...</tool_call>` ブロックだけ救出して残す（think 漏れ防止は維持）。従来は truncation 時に tool_call ごと消え「空応答」になっていた。
- **[D] native FC 履歴のネイティブ化（根本対処）**: grok には `_to_native_messages`（base）/`_to_native_messages_krea2`（Krea2）で OpenAI 実形式の `assistant.tool_calls` + `role:'tool'` を渡す。**ペア整合サニタイザ内蔵**（未応答 tool_call_id は `(結果なし)` の tool で閉じ、孤立 tool は drop＝xAI 400 予防）。hermes は従来の XML フラット化（`_to_hermes_messages*`）を維持。create 失敗時は native→フラット化で 1 回だけリトライ（`_native_retry_done`、tools= は維持）。従来は native FC なのに履歴を XML テキスト化していたため Grok が XML 模倣を学習し native tool_call を出さなくなる悪循環だった。
- **[E] forced tool_choice + native nudge（両エンジン）**: 強 tier リトライ時 `_force_gen_tool=True` → 次 hop の create で `tool_choice={'type':'function','function':{'name':'generate_yahuoku'|'generate_krea2'}}` を強制（native のみ・使用後リセット）。nudge 文も native（ネイティブのツール呼び出しで実行/テキストの「生成します」は無効）と XML（hermes 用従来形式）で分岐。
- **[F] `/engine` 永続化**: session_state.json に `engine_by_channel` キー追加（save は `globals().get` ガード、load は `('z_image','krea2')` バリデーション付き）+ `cmd_engine` に `_mark_session_dirty()`。従来は Colab 再起動で無言のうちに krea2 既定へ戻っていた（「会話が急に変」の一因）。generator の repl_once（`'model_key':` 保存行 / model_key ロードループがアンカー）。
- **[G] `generate_krea2` の prompt を required=false に**: description に「prompt か prompt_pool のどちらか必須」を明記（`_krea2_build_openai_tools` が XML から自動同期）。dispatch 冒頭で両方欠落は tool 結果エラー + continue（スロット非消費＝自己修正可）。required=true が Grok を prompt_pool 回避（使い回し）に誘導していた。
- **[H] Grok 引数の安全変換**: `_safe_int()` で width/height/count/count_per_prompt を変換（不正値でターン全体が落ちるのを防止）。`_gen_calls += 1` はバリデーション通過後に移動。prompt_pool 指定で count_per_prompt 未指定は各 1 枚。旧 `_args.get('prompt', user_text)` 日本語フォールバックは廃止（明示エラーに）。
- **[I] 2 回目 generate の誤表示修正**: 「不明ツール」→「❌ 1ターン1生成のため 2 回目以降の generate_krea2 は skip」の正しい tool 結果。
- **[J] `_progress` 修正**: worker thread 内の `asyncio.get_event_loop()`（RuntimeError→無言 except で進捗 ⏳ が一切届かなかった）を、async 側で `_loop_main = _asyncio.get_running_loop()` を先に捕捉して `run_coroutine_threadsafe(..., _loop_main)` に修正。
- **[K] 履歴 trim のペア安全化**: 保存 trim `h[-40:]` の直後に先頭孤立 tool を除去（base はインライン while-pop、Krea2 は `_k2_pairsafe_trim()` ヘルパー。`'chat_history': hist,` アンカーは byte-identical 維持）。

### アダルト最適化 ラウンド3.1（2026-06-16、/tune で数値チューニングをチャット/スラッシュ化）

cfg 等を cell4 編集＋再実行せずに **Discord からチャンネル別に調整**できるように（`/video_set` パターン流用）:
- cell5: `_tuning_by_channel`（揮発）+ `_TUNE_RANGE`（key→(min,max) クランプ）+ `_get_effective_tuning(channel_id)`（`{**PROMPT_TUNING, **ch上書き}`）+ `_set_tuning`。`generate_yahuoku` が `_eff=_get_effective_tuning(channel_id)` を `_make_yahuoku_wf(tuning=_eff)` に使用。
- 調整可能 key: `cfg / controlnet_strength / male_lora_strength / breast_slider_strength / lora33_strength / lora46_strength / shift / japanese_anchor / photoreal / japanese_style`（各 range クランプ）。
- cell7: `/tune key:<autocomplete> value:` + `/tune_show`（現在値・上書きマーク）+ `/tune_reset`。cell5: `set_tuning` chat tool（「cfg を 1.5」等）。`_CHAT_SYSTEM` 例外リストに set_tuning/set_checkpoint 追加（1ターン1生成ガードの対象外）。
- generator: `generate_yahuoku` 呼び出しアンカーを `tuning=_eff` 入りに更新（unified が末尾に `face_lora` 追加）。
- **`/tune cfg 1.5`** で実機 A/B が cell 再実行なしでできる。チャンネル別・揮発（再起動でリセット）。

### アダルト最適化 ラウンド4（2026-06-16、西洋バイアス対策＝日本人アンカー固定 + 日本人系NSFW既定）

NSFW checkpoint（zImageTurboNSFW_90 等）が西洋顔/体バイアス → cfg=1.0 で「Japanese」が負けて生成が外人化する問題への対策（cell4・base→generator で両 bridge）:
- **既定 checkpoint を日本人系優先に（スコアベース選択）**: `_pick_default_ckpt()` が `AVAILABLE_CKPTS` を `_score(name)` でスコアリングして最優先ファイルを選ぶ。**ファイルサイズ 8GB 境界で fp16(>8GB) vs fp8(≤8GB) を自動判定**し、同名系でも fp16 を優先。優先順 = **haruki fp16 (tier 0) → diving fp16 (tier 1) → haruki fp8 (tier 2) → diving fp8 (tier 3) → `zImageTurboNSFW_90` (tier 4) → `z_image_turbo_bf16` (tier 5) → その他 ZIT (tier 6)**。`_NON_ZIT_PATTERNS = ('hidream',)` で非 ZIT モデル（HiDream 等）を `AVAILABLE_CKPTS` から除外。`/checkpoint` で手動切替は従来どおり。起動レポートで精度タグ（fp8/fp16）と fp8 警告を表示。
- **日本人アンカーを固定注入**: `_JAPANESE_ANCHOR`（"unmistakably a real Japanese woman of East Asian descent, authentic Japanese facial features, natural Asian skin tone"。**ethnicity のみ・髪色/目色/年齢は固定せず** costume の自由度を残す）を `_make_yahuoku_wf` で `_inject_trigger` 直前に `prefix` へ付与（両 prefix_mode 共通・全 scene・全生成）。cfg=1.0 でも positive なので効く。`PROMPT_TUNING['japanese_anchor']=1`（既定 ON）+ `_TUNE_RANGE` に `(0,1)` → `/tune japanese_anchor 0` で off。
- **node 7 negative に `caucasian, western face, white woman` 追加**（cfg>1 時に外人化抑制）。
- 補強 live ノブ: `/tune lora33_strength 0.9`（顔 LoRA 強化）。
- **`_auto_tune_for_ckpt(ckpt_name)`（2026-06-18 追加、2026-06-20 に diving 検出追加）**: `_pick_default_ckpt()` 直後に呼ばれ、ハルキミックスや diving 等の顔特徴が強い checkpoint（`'haruki' in low or 'diving' in low`）検出時に `PROMPT_TUNING['lora33_strength']` を自動で `1.0` にブースト（既定 `0.7` 未満で据え置き、`1.0` 以上は据え置き）。ハルキ/diving の強い日本人顔特徴が LoRA を圧倒する問題に対応。素モデル（`z_image_turbo_bf16`）では発火しない。`/tune lora33_strength` で手動微調整可能。
- 日本人系 ZIT NSFW の本命 = **HARUKI_MIX**（civitai 856375、最新 ZIT2606）。他（zImageTurboNSFW_90 / unStable Revolution / Jib Mix / CyberRealistic ZIT）は西洋寄り。

### 自動ビジュアル学習 + アダルト市場リサーチ + サブエージェント（2026-06-19）

承認画像を Vision AI で自動分析・蓄積し、アダルト市場トレンドをリサーチして会話エンジンの生成品質を動的に向上させる。**真実のソースは `synbai_discord_bridge.ipynb`（base）の cell5。`_gen_unified_bridge.py` で unified へ伝播**。パッチスクリプト `_patch_auto_learn.py` で適用。

- **Phase 1: 承認画像の自動学習（`ENABLE_AUTO_LEARN=True`、cell1）**: `_finalize_review`（スワイプ合格）と `_bulk_save`（一括保存、NL tool `bulk_save` / `/bulk_save` スラッシュ共通）完了時に `_create_sub_agent('auto_learn', _auto_learn_batch(paths, source, channel_id), channel_id)` でバックグラウンド分析を起動。各承認画像を **Sonnet Vision**（`claude-sonnet-4-6`、コスト度外視・分析精度最優先）で「この画像がアダルト商品として売れる理由」を分析し、`_visual_examples`（max 100 件 FIFO）に蓄積。20/50/80 件超過時に `_auto_distill_visual` が自動実行（Sonnet で蒸留→`_visual_distilled_knowledge`）。Drive 永続: `OUTPUT_BASE/visual_learned_examples.json` / `visual_distilled_knowledge.json`（既存の `learned_examples.json` とは別ファイル）。`chat_turn` の `_full_system` に `_visual_distill_inject` として注入（手動蒸留 `_distill_inject` より後）。
- **Phase 2: アダルト市場リサーチ**: **Civitai NSFW API**（`GET /api/v1/images?nsfw=true&sort=Most Reactions`、認証不要、直接 JSON）で世界トレンドのタグ・反応数・スタイルを取得 + **Grok Web 検索**（xAI API `grok-4.5`、`XAI_API_KEY`）でヤフオク/FANZA/DLsite の AI グラビア売れ筋・価格帯を間接調査。結果を **Sonnet** が統合分析し `_market_cache` に保存（3 日キャッシュ）。Drive 永続: `OUTPUT_BASE/market_cache.json`。`chat_turn` の `_full_system` に `_market_inject` として注入（`【売れ筋ガイド】` の動的補完）。NL ツール `run_market_research` でチャットから「トレンド調べて」→ リサーチ実行。`XAI_API_KEY` 未設定なら日本市場部分は空で graceful degrade。
- **Phase 3: サブエージェント**: `asyncio.create_task` + `_sub_agents` ステータスレジストリ。`_create_sub_agent(agent_type, coro, channel_id)` で起動→`_run_sub_agent` が try/except ラッパーで完了/失敗を記録。1 時間経過で自動クリーンアップ。`/agents` で状態一覧。
- **コスト**: Sonnet Vision per 承認画像 ~$0.01-0.02、50 枚/セッション ~$1（ユーザー方針でコスト度外視）。`ENABLE_AUTO_LEARN=False` で全無効化。
- **unified 伝播**: cell5 のヘルパーは base から自動継承。`_gen_unified_bridge.py` が Krea2 `chat_turn_krea2` の `_full_system` にも `_visual_distill_inject` + `_market_inject` を `repl_once` で注入。`_format_visual_distilled_for_injection()` / `_format_market_for_injection()` はエンジン非依存（Python namespace 共有）。

### ヤフオク実売リサーチ自動化（落札相場の売れ筋要素分析＋セラーリサーチ→生成還流、層1-3、2026-07-14）

毎日手でやっていた「ヤフオクのアダルトA4ポスターの落札相場（実際に売れた画像）を見て売れ筋要素（構図/衣装/シチュ/フェチ/リアルvsAI感）を確認＋売れてるセラーのリサーチ」を自動化。抽出インサイトをおまかせ生成に還流し、最終判断（シチュStock追加・テスト生成発火・出品可否・価格・実投稿）は人間。**真実のソースは base `synbai_discord_bridge.ipynb`（cell1/5/7）→ `_gen_unified_bridge.py` 再生成で統合Bridge（＝ハイブリッドノート）へ伝播。パッチ `_patch_yahoo_sold_base.py`/`_patch_sold_vision_base.py`/`_patch_market_daily_base.py`/`_patch_grok_expert_base.py`。コスト方針＝品質寄り＋上限つき。Colab/RunPod 実機未検証。**

- **層1 データ取得＆セラーリサーチ（cell5）**: Apify（`APIFY_TOKEN` opt-in・pay-per-record・`_APIFY_SOLD_LIMIT` 40件/クエリ＝課金上限・actor は初回試走で確定）と aucfan CSV（`OUTPUT_BASE/aucfan_inbox/*.csv`・トークン不要・処理後 `processed/` へ move）の2経路を `_normalize_sold_item(raw, query, source)` で共通スキーマに合流。契約 `yahoo_sold_data.json`（items{auction_id:{title/price_jpy/bids/end_date/seller_id/image_urls/url/query/source/vision:null}}/seller_stats/daily/insights・90日FIFO・auction_id dedup・atomic `.tmp`→`os.replace`）。`_run_yahoo_sold_research(force)`/`_maybe_refresh_yahoo_sold`（起動時 `asyncio.create_task` 非ブロッキング）/`_aggregate_sellers`（sold_count>=5 を上位深掘り）。
- **層2 落札画像 Vision 要素分析（cell5）**: `analyze_image_for_prompt(image_bytes, media_type, schema_prompt=None)` に**スキーマ引数化**（既定 `_IMG_ANALYSIS_SCHEMA_PROMPT`＝完全後方互換。`_analyze_image_via_grok` は元から schema 引数対応）。`_SOLD_VISION_SCHEMA_PROMPT`（enum: composition/costume_genre/situation/fetish_tags/exposure_level/age_impression/realism{observations→verdict→score}/subject_count/print_quality_ja/appeal_factors_ja）で Opus 分類。**Opus 据え置き、絞りは枚数と予算で**: `SOLD_VISION_DAILY_CAP`(60枚/日・新規のみ計上)＋`SOLD_VISION_MONTHLY_BUDGET_USD`($30 月次ガード・`sold_cost_ledger.json`・翌月リセット)＋sha256永続キャッシュ(`sold_img_analysis_cache.json`＝再課金ゼロ)。リアルvsAI は Claude×Grok 2モデル投票（Claude confidence!=high のときだけ Grok 裏取り＝コスト抑制、不一致は uncertain）。`age_impression=flag_possibly_minor` は保存/集計から完全除外。`_aggregate_sold_stats`（決定論・中央値・最小サポート n≥3/5/8・`price_lift`）→ `_distill_sold_insights`（Fable5 が集計×自分の勝ちパターン `_visual_distilled` を交差、refusal は Opus fallback）→ `sold_insights.json`。`_analyze_sold_market` が統合オーケストレータ。
- **層3 スケジューラ＋レポート＋還流（cell7）**: `_scheduler_loop`（毎日 JST 07:30・再起動キャッチアップ・`SCHEDULE_CONFIG`・`_market_scan_lock` で二重防止）→ `_run_market_daily`（層1→層2→蒸留→`_market_cache['sold_insights']` 合流→レポート）。`_post_market_report`（embed×5＝衣装/構図/シチュ/フェチ/リアルvsAI＋価格リフト、代表落札は**外部リンクのみ**＝他人画像は再ホストしない、Drive `market_reports/YYYY-MM-DD.md`）＋`MarketApplyView`（[シチュ候補をStockに追加→`_scene_pool_add`]／[この売れ筋でテスト生成→`generate_krea2_discord`→`_post_generation_pipeline`]／[見送り]・Krea2/scene-pool 呼び出しは全て `globals().get` guard＝base standalone は graceful degrade）。`_format_market_for_injection` v2（**実売=一次情報を先頭**→市場トレンド→プチプラ）。スラッシュ `/market_scan`（手動即時）`/market_report`（再表示・再取得なし）`/market_auto on|off|status`（`SCHEDULE_CONFIG['market_daily']['enabled']` トグル）。
- **Grok を grok-4.5 + 会話 reasoning_effort='high' 常時**（`_patch_grok_expert_base.py`）: `_LLM_REGISTRY` grok `grok-4`→`grok-4.5`（`grok-4` は 2026-05-15 retired）。`chat_turn`（base）/`chat_turn_krea2`（generator）の create に `_model_key=='grok'`/`_k_k2=='grok'` のとき `reasoning_effort='high'` を付与＋リトライで `pop` する安全網（xAI が非対応で 400 のとき回復）。Vision フォールバック/select-matching/市場リサーチには付けない（NSFW 解析の安定優先）。fashion research の `GROK_MODEL_VIDEO` 既定と hakase generator の `GROK_MODEL` 既定も `grok-4.5` に同期（hakase ノート再生成は次回でよい）。
- **market_cache バグ修正**: 統合Bridge の Krea2 `run_market_research` が読んでいた `_market_cache.get('timestamp',0)`（誰も書かない→毎回リサーチ再実行）を `_market_cache_fresh()` に統一（実売と同じフレッシュ判定）。
- **RunPod 永続化**: `_compat_block.py` の `_pull_items` に `yahoo_sold_data.json`/`sold_insights.json`/`sold_img_analysis_cache.json`/`sold_cost_ledger.json` を追加（統合Bridge は再生成で反映。base standalone の RunPod pull は `_patch_env_compat_base.py` 再適用が必要）。

### チェックポイント選択改善 + 解剖精度向上（2026-06-20）

チェックポイント優先順位のスコアベース化（新モデル `divingZImageTurbo` / fp8 サイズの `harukiMIX_zit2606real` に対応）と、解剖学的破綻（指異常・体パーツ融合）の改善。**真実のソースは `synbai_discord_bridge.ipynb`（base）の cell4。`_gen_unified_bridge.py` で unified へ伝播**。パッチスクリプト `_patch_ckpt_anatomy.py` で適用。

- **P1-A. `_pick_default_ckpt()` スコアベース化**: `_score(name)` が `(tier, not is_fp16, name)` タプルを返し `min()` で最優先を選ぶ。ファイルサイズ 8GB 境界で fp16(>8GB) vs fp8(≤8GB) を自動判定し、同名系でも fp16 を優先。tier: haruki fp16=0 / diving fp16=1 / haruki fp8=2 / diving fp8=3 / NSFW=4 / base=5 / 他 ZIT=6。
- **P1-B. `AVAILABLE_CKPTS` フィルタ**: `_NON_ZIT_PATTERNS = ('hidream',)` で非 ZIT モデルを除外。`/checkpoint` に HiDream 等が表示されなくなる。統合 Bridge では `('krea2',)` に置換（Krea2 モデルを Z-Image チェックポイントリストから除外）。
- **P1-C. `_auto_tune_for_ckpt()` diving 検出追加**: `'diving' in low` で diving チェックポイント検出時も lora33_strength を 1.0 にブースト。
- **P1-D. 起動レポート精度タグ**: 選択モデルの精度（fp8/fp16）を表示し、fp8 は警告メッセージ付き。
- **P2-A. `_ANATOMY_CLAUSE` 改善**: 指の長さ序列を明示（`exactly five fingers with correct length graduation, thumb shortest, middle finger longest`）。衣装記述は `_JAPANESE_STYLE_CLAUSE` に移管済みのため削除。
- **P2-B. node 7 negative に解剖系トークン集約**: `deformed anatomy, extra fingers, missing fingers, fused digits, extra limbs, missing limbs, futanari, woman with penis, caucasian, western face, white woman`。cfg>1 時の破綻抑制用。

### セッション状態 Drive 永続化（2026-06-21）

Colab ランタイム切断（12〜24h 制限）で Discord bot のインメモリ状態がすべて消える問題への対策。**真実のソースは `synbai_discord_bridge.ipynb`（base）の cell5/cell7。`_gen_unified_bridge.py` で unified へ伝播**。パッチスクリプト `_patch_session_persist.py` で適用。

- **保存ファイル**: `{OUTPUT_BASE}/session_state.json`（単一 JSON、`os.replace` 原子書き込み）
- **保存対象（全て per-channel）**: `_chat_history_by_channel` / `_pending_images` / `_selection_by_channel` / `_tuning_by_channel` / `_checkpoint_by_channel` / `_model_key_by_channel` / `_lora_overrides_by_channel`。JSON キーは `str(channel_id)`（JSON は int キー不可）→ロード時に `int()` 変換。
- **保存しない（揮発）**: `_review_sessions`（ngrok URL/token）/ `_img_desc_cache`（再構築可能）/ `_recent_image_by_channel`（生バイト）/ `_yolo_model_cache` / `_llm_clients` / `_sub_agents`（ランタイムオブジェクト）
- **保存タイミング**: `_mark_session_dirty()` でフラグを立て、`_session_saver_loop`（`asyncio.Task`）が 10 秒ごとにフラグチェック → dirty なら Drive に書き込み。bot 終了時（`finally`）に `_save_session_state_sync()` で最終同期保存。
- **ロード**: `await bot.start()` 直前に `_load_session_state()` を呼び出し。バリデーション: `_pending_images` は `os.path.exists(path)` で実ファイル検証（削除済みはスキップ）、`_checkpoint_by_channel` は `AVAILABLE_CKPTS` 照合、`_tuning_by_channel` は `_TUNE_RANGE` キー検証。JSON 破損時は `.corrupt.{timestamp}` にリネームして新規セッション開始。`message_id` は全て `None` 化（Discord メッセージ ID はセッション跨ぎで無効）。
- **復元通知**: `on_ready` で Discord 最初のチャンネルに「📂 前回のセッションを復元しました（N 時間前のデータ）: 会話: X ターン / 画像: Y 件 / チューニング: Z チャンネル」を送信。
- **`_mark_session_dirty()` 呼び出し箇所（計 12）**: cell5 = `chat_turn` 完了後 / `_register_image` / `_toggle_selection` / `_clear_selection` / `_set_tuning`。cell7 = `cmd_checkpoint` / `cmd_checkpoint_reset` / `cmd_model` / `cmd_lora_set` / `cmd_lora_reset` / `cmd_chat_reset` / `cmd_tune_reset`。

### 制服解禁 + テカリ肌/年齢固定削除（2026-06-21）

システムプロンプトの 3 変更。**真実のソースは `synbai_discord_bridge.ipynb`（base）の cell1/cell4/cell5/cell7。`_gen_unified_bridge.py` で unified へ伝播**。パッチスクリプト `_patch_uniform_skin_contour.py`（制服/テカリ/年齢）で適用。

- **A. 制服（セーラー服・ブレザー）の解禁**: `_CHAT_SYSTEM` のコンテンツポリシーに「制服は成人女性のコスチュームとして許可。モデルは全員成人なので制服＝未成年と解釈しないこと」を追加。`_COSPLAY_REPLACE` から `sailor uniform` エントリを削除（制服をコスプレ変換せずそのまま通す）。
- **B. テカリ肌削除**: `_REALISM_SKIN_CLAUSE` を `'fair translucent skin with natural glow, realistic pores...'` → `'realistic skin texture, realistic pores, not plastic, not airbrushed, photorealistic.'` に変更。`_CHAT_SYSTEM` の参照文も `肌の透明感・白さ・質感は固定クローズ` → `肌質感は固定クローズ` に修正。
- **C. 年齢固定削除**: `_LEAN_SUBJECT_2`/`_LEAN_SUBJECT_3`/`_SCENE_SUBJECTS`（solo/pov/oral/sex 全4値）から `young` と `in her early 20s` を削除。`_CHAT_SYSTEM` の年齢参照 4 箇所も同期削除。`_JAPANESE_ANCHOR` の ethnicity 記述は不変（年齢は元から含まない）。

**Colab Secrets 一覧（Discord Bridge で必要なもの）:**

| Secret 名 | 内容 | 必須 |
|---|---|---|
| `DISCORD_BOT_TOKEN` | Discord Bot のトークン（Bot ページ → Token） | 必須 |
| `DISCORD_CHANNEL_IDS` | Bot が応答するチャンネルの ID（開発者モードで右クリックコピー）。**カンマ区切りで複数指定可**（例: `123456789,987654321`）。1 チャンネルのみなら値を 1 つ | 必須 |
| `DISCORD_GUILD_ID` | Bot を招待したサーバーの ID（開発者モードで右クリックコピー） | 必須 |
| `ANTHROPIC_API_KEY` | Anthropic API キー（将来拡張用、現在は未使用） | 任意 |
| `OPENROUTER_API_KEY` | OpenRouter API キー（会話エンジン Hermes 4 用）。[openrouter.ai/keys](https://openrouter.ai/keys) で発行、クレジット事前入金必須 | 必須 |
| `XAI_API_KEY` | xAI API キー（会話エンジン Grok 4 用、`/model grok` 切替時に使用）。[console.x.ai](https://console.x.ai) で発行。未設定だと `/model grok` は警告して hermes に fallback | 任意（Grok 使用時必須） |
| `NGROK_AUTHTOKEN` | ngrok の authtoken（スワイプ検品レビュー Web 公開用）。[dashboard.ngrok.com](https://dashboard.ngrok.com) で発行。未設定だとスワイプレビューは無効化され選択ボタン投稿にフォールバック。**複数ノート同時運用時はノート（Google アカウント）ごとに別の ngrok 無料アカウントのトークンを使う**（無料枠は 1 アカウント＝同時 1 本） | スワイプレビュー使用時必須 |
| `NGROK_DOMAIN` | ngrok の固定（static）ドメイン（任意）。ngrok ダッシュボード → Domains で 1 個予約（無料枠可、例 `your.ngrok-free.app`、`https://` なしのホスト名）。設定すると **URL が再起動しても不変**。未設定だと毎回ランダム URL | 任意（URL 固定したい場合） |
| `HEARTBEAT_URL` | 外形監視（dead-man's switch）の outbound ping URL（例 [healthchecks.io](https://healthchecks.io) の ping URL）。設定すると bot が 60 秒毎に ping し、**bot ごと死ぬ（Colab 切断含む）と外部サービスが沈黙を検知してスマホ通知できる**（Phase 0 信頼#B、2026-07-14）。未設定なら heartbeat 無効（既存挙動不変） | 任意（死活監視したい場合） |
| `DISCORD_OPS_CHANNEL_ID` | ops 通知先チャンネル ID（自動再起動・監視イベント用）。未設定なら `DISCORD_CHANNEL_IDS` の先頭にフォールバック（Phase 0 信頼#B、2026-07-14） | 任意 |
| `APIFY_TOKEN` | ヤフオク実売スクレイパ（Apify）用トークン。設定すると落札データを完全自動取得（pay-per-record・`_APIFY_SOLD_LIMIT` 40件/クエリで課金上限）。**未設定なら Apify 経路は完全無効**（aucfan CSV を `OUTPUT_BASE/aucfan_inbox/` に置く半自動経路は動く）。実 actor ID・フィールド名は初回試走で確定（ヤフオク実売リサーチ・2026-07-14） | 任意 |
| `DISCORD_MARKET_CHANNEL_ID` | 実売リサーチのレポート投稿先チャンネル ID。未設定なら `DISCORD_CHANNEL_IDS` の先頭にフォールバック（ヤフオク実売リサーチ・2026-07-14） | 任意 |

**自動検品 → スワイプ Web レビュー → フォルダ分け保存 パイプライン（2026-06-05 追加、モザイクは 2026-07-07 に撤去）:**

生成リクエスト（チャット `generate_yahuoku` / `/ref`）が完了すると `_post_generation_pipeline` が自動で次を行う:

1. **自動検品（`ENABLE_AUTO_QA=True`）**: 各画像を Claude Vision (`claude-haiku-4-5-20251001`) に投げ、JSON カテゴリ（`defect_type` / `confidence`）で判定する。**`clothing_only`（衣類破綻）かつ `confidence=high` のみ** `outputs/rejected/{date}/` へ `shutil.move` で退避（`_QA_REJECT_TYPES={'clothing_only'}`、2026-06-08 にユーザー要望で基準を反転）。`missing_limb` / `cropped_limb` / `finger_defect` / `proportion_defect`（手足・指・プロポーション破綻）/ `uncertain` / `none` / low-medium confidence / 拒否（コンテンツポリシー）・API エラー・JSON 抽出失敗はすべて `pass=True` でスワイプレビューへ回す。並列数は `PIPELINE_CONFIG['qa_concurrency']`（既定 5）。
2. **スワイプ手動レビュー（`ENABLE_SWIPE_REVIEW=True`）**: 検品通過分を `_start_review_session` がスワイプ専用 Web アプリ（aiohttp、`REVIEW_PORT=8189`、**ngrok トンネル `*.ngrok-free.app`**、`pyngrok` + `NGROK_AUTHTOKEN`）の URL として Discord に投稿。**localhost.run は無料枠が不安定（URL 失効/未発行・再接続なし）だったため 2026-06-05 に ngrok へ移行**（trycloudflare は anonymous browser 403 のため不可）。スマホブラウザで **右=合格 / 左=不合格 / 上=スキップ**（Tinder 風、ボタンも併設。ngrok 無料枠の警告ページは初回 1 タップ、SPA の fetch は `ngrok-skip-browser-warning` ヘッダで回避）。画像は **`_review_thumb` がローカル `/content/review_cache/{sid}.jpg`（長辺 1080px JPEG）に変換配信**し Drive FUSE 生 PNG の遅さを回避、SPA は 3 枚先読み。セッションは token をパスに埋めた `/r/{token}` でアクセス制御。verdict は 1 件ずつサーバ保存され URL 再オープンで未判定から再開可。`/finalize` は重い処理を background task 化してタイムアウト回避。
3. **検品後は全自動**: 全判定完了で SPA が `/finalize` を叩き、`_finalize_review` が合格画像を `_save_approved` で **無加工のまま**（モザイクなし）`outputs/approved/{出品タイトル or date/variant}/` へ保存し、Discord に絶対パス付きサマリを送信。スキップは pending に残し既存の `[⬜選択]` UX で後処理可。出品用のわいせつ部位モザイク（刑法175条）は出品前に外部ツールで手動処理する（2026-07-07 にノート内モザイク機能を撤去）。

**フォールバック**: `ENABLE_SWIPE_REVIEW=False` / トンネル URL 未確立 / 同チャンネルでレビュー進行中 のときは、検品通過分を従来の `_reply_results`（バラ撒き + `[⬜選択]` ボタン）で投稿。`ENABLE_AUTO_QA=False` なら検品もスキップ。Web サーバ + トンネルは bot の同一イベントループ上で `await bot.start()` 直前に起動し、状態（`_review_sessions` / `_pending_images`）を直接共有する（IPC なし）。

**スラッシュコマンド一覧（32 個）:**

| コマンド | 引数 | 動作 |
|---|---|---|
| `/lora_set node_id:"33" strength_model:0.7 strength_clip:0.7` | node_id, 2 強度 | `_lora_overrides` に保存、次回生成に反映 |
| `/lora_reset` | — | `_lora_overrides` を空にリセット |
| `/queue` | — | ComfyUI の残キュー数を表示 |
| `/cancel` | — | キューをクリアして現在の生成を中断 |
| `/chat_reset` | — | 会話履歴をリセット（チャット入力モードのコンテキストをクリア） |
| `/model engine:hermes\|grok` | engine（choice） | 会話エンジンをチャンネル別に切替（既定 hermes、grok は `XAI_API_KEY` 必須）。ephemeral 確認 |
| `/checkpoint name:` | name（autocomplete） | 使用チェックポイントをチャンネル別に切替 |
| `/checkpoint_reset` | — | チェックポイントを既定に戻す |
| `/pose image:` | image（添付） | ControlNet 用ポーズ画像を設定 |
| `/pose_clear` | — | ポーズ画像をクリア |
| `/tune key: value:` | key（autocomplete）, value | 数値チューニングをチャンネル別に調整（cfg/controlnet_strength 等） |
| `/tune_show` | — | 現在のチューニング値一覧（上書きマーク付き） |
| `/tune_reset` | — | チューニング値を既定に戻す |
| `/select_all` | — | チャンネル内 pending 全画像を選択 |
| `/select_clear` | — | 選択全解除 |
| `/select_show` | — | 現在の選択状態を ephemeral で表示 |
| `/bulk_save` | — | 一括保存（**無加工のまま** approved/{出品タイトル or date/variant}/ へ、スワイプ合格と同一規約）→ ephemeral で結果報告 |
| `/bulk_delete` | — | `BulkDeleteConfirmView` を ephemeral で表示（二段階確認） |
| `/ref image:画像 variant:2 count:N` | image, variant, count | Claude Vision で参照画像分析 → 再現生成（検品パイプライン経由） |
| `/learn note:"..."` | note（省略可） | 直近生成を成功例として Drive 永続化 |
| `/distill min_examples:5` | min_examples | 成功例を Claude で蒸留してパーソナライズ |
| `/review_link` | — | 進行中のスワイプレビュー URL と残数を ephemeral で再表示 |
| `/review_cancel` | — | 進行中のスワイプレビューセッションを破棄 |
| `/learn_show` | — | 学習状況表示（手動 N 件 + 自動ビジュアル M 件 + 蒸留状態） |
| `/distill_visual` | — | 自動ビジュアル学習例を手動蒸留（Sonnet で分析） |
| `/research` | — | 市場リサーチ実行（Civitai NSFW API + Grok Web 検索、強制リフレッシュ） |
| `/research_show` | — | 最新リサーチ結果を表示（キャッシュ） |
| `/agents` | — | バックグラウンドタスク（サブエージェント）の状態表示 |

### HiDream Discord Bridge ノート (`synbai_discord_bridge_hidream.ipynb`) のセル構造

| # | 種類 | 役割 |
|---|---|---|
| 0 | Markdown | タイトル・**L4 GPU 専用注意**・既存ノートとの排他注意・Discord Bot セットアップ手順・コマンドリファレンス |
| 1 | Code | **設定**: `DRIVE_KIND` / `PROJECT_DIR="SYNBAI_ComfyUI"`（Z-Image Turbo と共有）/ `COMFY_PORT=8188` / **`REVIEW_PORT=8189`** / Discord・LLM Secrets 読み込み |
| 2 | Code | GPU 確認（L4 チェック）+ Drive マウント + **bundle 存在チェック**（`hidream_bundle.tar.zst` を再利用）+ bundle 展開 + **uv pip install** + モデル copy + LoRA copy + Drive API 認証 |
| 3 | Code | ComfyUI **非ブロッキング** Popen 起動 + `_wait_port` + pre-warm + localhost.run SSH トンネル |
| 4 | Code | `WF_HIDREAM_DEV` + `_build_lora_workflow()` + `_submit_workflow()` + `_wait_for_completion_image()` + **`_HIDREAM_SCENE_SUFFIX`**（solo/pov/oral/sex） + **`generate_image_discord(scene_type=)`**（scene_type に応じてプロンプト末尾に suffix 付与）+ `claude_refine_prompt()` + `_drive_share_link()` + `_session_loras = []` + **学習ヘルパー**（`_good_examples` / `add_good_example` / `_load/save_learned_examples` / `_distilled_knowledge` / `distill_learned_examples` / `_format_distilled_for_injection` / `analyze_reference_image_hd`） |
| 5 | Code | **Hermes インフラ**（`_LLM_MODEL_HD` / `_llm_client_hd` / `_NL_TOOLS_HD`（`generate_hidream(prompt, count, scene_type)`）/ `_CHAT_SYSTEM_HD`（売れ筋ガイド・scene_type・自律提案等）/ `_execute_tool_hd` / `chat_turn_hidream` / `_prune_history_hd` / XML パーサー群）+ **`on_message`** ハンドラー（チャンネル ID 単数 int チェック）+ スラッシュコマンド 9 個（既存 6: `/generate` `/free` `/lora_add` `/lora_clear` `/queue` `/cancel` + 新規 3: `/learn` `/distill` `/ref`）+ `await bot.start()` |

**HiDream Bridge の設計差異（Z-Image Bridge との違い）:**
- **`hidream_bundle.tar.zst` と Drive モデル（`synbai/hidream/`）を再利用**（HiDream setup ノートが完了済みであること）
- `synbai_hidream.ipynb` と同じ 8188 ポートを使うため**排他起動**
- WF は HiDream API 形式の Python dict を直書き（`WF_HIDREAM_DEV` + `_build_lora_workflow()`）— yahuoku WF のような wildcard_text 読み込みは不要
- `/lora_add` でセッション LoRA リスト（`_session_loras`、最大 3 枚）を組み立て、`/generate` 実行時に `_build_lora_workflow()` で動的直列構築
- プロンプトは自然言語推奨（Z-Image 系プレフィックスを付けない — HiDream Llama-3.1 8B 設計）
- `/free` の Claude 整形プロンプトは HiDream 向け（instruction prefix なし、自然文スタイル）
- **NL ツールは `generate_hidream(prompt, count, scene_type)` — costume_pool/pose_pool 分割なし。Hermes が完全な自然文プロンプトを 1 本で生成する**
- **`DISCORD_CHANNEL_ID` は単数 int** — Z-Image Bridge の plural list とは異なる（`on_message` のチャンネルチェックは `!= DISCORD_CHANNEL_ID`）
- **学習ヘルパー・蒸留・参照画像** は Z-Image Bridge と同等の仕組み。学習例は `prompt` 1 本で記録（costume/pose 分割なし）
- **Drive ファイル名**: `hidream_learned_examples.json` / `hidream_distilled_knowledge.json`（Z-Image の `learned_examples.json` / `distilled_knowledge.json` と別ファイル）
- **日本人顔アンカー**: HiDream-I1 は西洋顔バイアスが強いため、`generate_image_discord` が `_HIDREAM_FACE_ANCHOR`（East Asian facial features 等の強い記述）を prompt **先頭に常時付与**する（`_FORCE_FACE_ANCHOR=True`）。cfg=1.0 で negative は無効なので positive 先頭アンカーが唯一の有効レバー。chat/`/generate`/`/free`/`/ref` 全経路をこの単一チョークポイントでカバー。将来 HiDream ネイティブ顔 LoRA を入手したら `_DEFAULT_FACE_LORA` にファイル名を設定すると常時適用される（`jp_idol_kira` は Lumina2 専用で非互換のため設定不可）

**スラッシュコマンド一覧（HiDream Bridge、計 9 個）:**

| コマンド | 引数 | 動作 |
|---|---|---|
| `/generate prompt:"..." count:N` | prompt, count=1〜10 | HiDream 生成（セッション LoRA を使用） |
| `/free prompt:"..." count:N` | prompt, count=1〜10 | Claude (Haiku) で英文整形 → HiDream 生成 |
| `/lora_add name:"..." strength:0.8` | name, strength=0.8, strength_clip=0.8 | セッション LoRA に追加（最大 3 枚） |
| `/lora_clear` | — | セッション LoRA リストをリセット |
| `/queue` | — | ComfyUI の残キュー数を表示 |
| `/cancel` | — | キューをクリアして現在の生成を中断 |
| `/learn note:"..."` | note（省略可） | 直近の生成を成功例として Drive 永続化 |
| `/distill min_examples:5` | min_examples=5 | 成功例を Claude で分析してパーソナライズルールを蒸留 |
| `/ref image:画像 count:N` | image（必須）, count=1〜5 | Claude Vision で参照画像分析 → HiDream で再現生成 |

### Video Studio Discord Bridge ノート (`synbai_discord_bridge_video.ipynb`) のセル構造

| # | 種類 | 役割 |
|---|---|---|
| 0 | Markdown | タイトル・**L4 GPU 専用注意**・既存ノートとの排他注意・Discord Bot セットアップ手順・コマンドリファレンス（入力画像の貼り付け方含む） |
| 1 | Code | **設定**: `DRIVE_KIND` / `PROJECT_DIR="SYNBAI_ComfyUI"`（Z-Image Turbo と共有）/ `COMFY_PORT=8188` / **`REVIEW_PORT=8189`** / Discord・LLM Secrets 読み込み |
| 2 | Code | GPU 確認（L4 チェック）+ Drive マウント + **bundle 存在チェック**（`video_studio_bundle.tar.zst` を再利用）+ bundle 展開 + **uv pip install**（ComfyUI 依存 + `discord.py` + `google-api-python-client`）+ モデル copy（parallel 2）+ `TI2V_5B_AVAILABLE` 判定 + Drive API 認証 |
| 3 | Code | `WF_A14B` / `WF_5B` / `WF_FLF` Python 辞書定義（API 投入用）+ ComfyUI **非ブロッキング** Popen 起動（`comfy_proc` を globals に保持）+ `_wait_port` + pre-warm + localhost.run SSH トンネル + `_url_event.wait(timeout=300)` で URL 確認後に完了 |
| 4 | Code | **ヘルパー定義**: `_upload_image` / `_submit_workflow` / `_wait_for_completion` / `_extract_last_frame` / `_stitch_videos` / `_duration_to_frames` / `generate_video_discord` / `generate_chained_discord` / `generate_video_flf_discord` / `_download_url_sync` / `_drive_share_link` |
| 5 | Code | **Discord bot ブロック実行**: スラッシュコマンド 5 個（`/single` `/chain` `/flf` `/queue` `/cancel`）+ `await bot.start(DISCORD_BOT_TOKEN)`（Colab idle 切断防止）+ `KeyboardInterrupt` クリーンアップ |

**Video Studio Bridge の設計差異（他 Bridge との違い）:**
- **`video_studio_bundle.tar.zst` と Drive モデル（`synbai/video_studio/`）を再利用**（Video Studio setup ノートが完了済みであること）
- `/single` / `/chain` / `/flf` コマンドは `discord.Attachment` 型の入力画像パラメータを受け取る — Discord にファイルを添付してコマンドを実行
- `_download_url_sync()` で添付ファイルを `/tmp/` にダウンロードし、`_upload_image()` で ComfyUI にアップロード（`/upload/image` エンドポイント）
- 動画出力は通常 8MB 超のため `_reply_video()` が自動でサイズ判定し、8MB 未満なら直接送信・超過なら `_drive_share_link()` で Drive 共有リンクを返す
- `/flf` は start 画像と end 画像の 2 枚を受け取る（他コマンドは 1 枚）
- `/chain` は 2〜4 セグメントのチェーン生成（前セグメント最終フレームを次の入力に自動利用）
- `TI2V_5B_AVAILABLE` が False の場合 `/single` `/chain` は A14B のみ使用（5B モデルが存在しない場合）
- ANTHROPIC_API_KEY は不要（Video Studio は Claude 整形コマンドなし）

**スラッシュコマンド一覧（Video Studio Bridge）:**

| コマンド | 引数 | 動作 |
|---|---|---|
| `/single image:画像 prompt:"..." resolution:"..."` | image（必須）, prompt, resolution=832x480 | 1 セグメント動画生成（A14B） |
| `/chain image:画像 prompt:"..." segments:N resolution:"..."` | image（必須）, prompt, segments=2〜4, resolution=832x480 | チェーン動画生成（前セグメント末尾→次入力） |
| `/flf start:画像 end:画像 prompt:"..." resolution:"..."` | start/end（必須）, prompt, resolution=832x480 | First-Last Frame 補間動画生成 |
| `/queue` | — | ComfyUI の残キュー数を表示 |
| `/cancel` | — | キューをクリアして現在の生成を中断 |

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

| エージェント | 用途 |
|---|---|
| `notebook-patcher` | ipynb の JSON セル操作、パッチスクリプト（`_patch_*.py` / `_gen_*.py`）作成・実行 |
| `discord-llm` | Hermes/Grok 会話エンジン、`_CHAT_SYSTEM`、`_NL_TOOLS`、`chat_turn` ロジック |
| `wf-architect` | ComfyUI ノードグラフ、WF JSON、`_make_yahuoku_wf` |
| `colab-ops` | GPU 判定、Drive 管理、bundle 操作、ComfyUI 起動 |
| `qa-pipeline` | Vision QA、スワイプレビュー、自動学習・市場リサーチ |
| `Explore` | コード検索・ファイル特定（読み取り専用、調査フェーズ専用） |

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
for name in ['synbai_comfyui.ipynb', 'synbai_comfyui_setup.ipynb', 'synbai_video_studio_setup.ipynb', 'synbai_video_studio.ipynb', 'synbai_hidream_setup.ipynb', 'synbai_hidream.ipynb', 'synbai_discord_bridge.ipynb', 'synbai_discord_bridge_hidream.ipynb', 'synbai_discord_bridge_video.ipynb']:
    json.load(open(name, encoding='utf-8'))
    print(f'valid: {name}')
for name in ['synbai_video_workflow_a14b.json', 'synbai_video_workflow_5b.json', 'synbai_video_workflow_flf.json', 'synbai_hidream_official.json', 'synbai_hidream_lora.json']:
    json.load(open(name, encoding='utf-8'))
    print(f'valid: {name}')
"
```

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

### Hakase Discord Bridge ノート (`synbai_discord_bridge_ltx_hakase.ipynb`)

Hakase setup が用意した bundle + Drive モデルキャッシュを復元し、参考WF を **Discord bot 経由スマホ運用** する。画像 bridge / ハイブリッド bridge と同構造（Hermes 会話 + スラッシュ + Claude 補助）。**生成は `_gen_hakase_bridge.py`（真実のソース）→ ノート直編集しない。** hybrid bridge の WF→API・/prompt ガード・会話エンジンを移植し、Hakase WF 固有の注入・パッチに適応。

| # | Type | Role |
|---|---|---|
| 0 | md | 目的・前提（setup 完了要）・8188排他・Secrets・コマンド表 |
| 1 | code | 設定（★setup と同値: `PROJECT_DIR=synbai/ltx_hakase` / `BUNDLE_NAME` / `MODELS`+`VLM_MODELS` / フラグ）+ **注入点定数**（`NODE_LOADIMAGE=837`/`NODE_LOADAUDIO=779`/`NODE_PROMPT_INTENT=[7860,7910]`）+ `HAKASE_TUNING`/`_SPEC`（duration_sec/res_level/seed/wan_lightx2v_strength。**2026-07-02 構造監査で fps・resolution を廃止し res_level に置換**）+ `SAVE_COMPARE_VIDEO` + LLM レジストリ + Colab Secrets |
| 2 | code | GPU確認 + Drive + **bundle 復元**（未発見なら setup 案内）+ ノード更新 + **converter 存在チェック** + uv pip install（discord.py/openai/anthropic/hf_hub/Drive）+ **llama-cpp JamePeng wheel** + extra-deps（deep-translator/openai-whisper/soundfile）+ **モデル copy**（Drive cache→VM、無ければHF DL）+ WF Drive-first 復元 + Drive API 認証 |
| 3 | code | ComfyUI **非ブロッキング**起動（`--enable-cors-header "*"` + `--output-directory OUTPUT_BASE` + `start_new_session=True`）+ `_wait_port` + preflight（`/object_info` 必要ノード）+ localhost.run（任意） |
| 4 | code | `sync_hakase_workflow_to_drive()`（UI 編集 WF を Drive へ、archive 付き） |
| 5 | code | **生成ヘルパー**: `_patch_hakase_ui`（NSFW Wan/chat_handler/**音声passthrough/字幕抑制**、setup と同パッチ）/ `_inject_inputs`（837画像/779音声/7860,7910意図/seed/duration）/ `_workflow_to_api`（`/workflow/convert`）/ **hybrid 由来ガード**（`_resolve_executable_source`/`_repair_and_assert_api`=dangling張替え+GLSL迂回+scheduler矯正+completeness warning、`_submit_api_prompt`=400ボディsurface、`_preflight_api_node_types`、`_assert_comfy_up`）/ `_wait_for_completion`（本編`-audio`優先選択）/ `generate_hakase_video(image_path,audio_path,prompt,duration_sec,resolution,seed,tuning)` / **`dry_run_hakase()`**（/prompt 投げず変換段階検証）/ Claude 補助（refine_prompt/analyze_reference_image/_inspect_video_frame、graceful degrade） |
| 6 | code | Discord bot: `_LLM_REGISTRY`（hermes=openrouter/grok=xai）+ `_resolve_llm` + `chat_turn`（XML `<tool_call>`、1ターン1生成ガード、`_prune_history` 孤立tool除去、`_parse_tool_calls` Extra-data再帰、`max_tokens=8192`/`temp=0.7`、`media_inj` 実測注入）+ フルアダルト `_HAKASE_SYSTEM` + ツール（`generate_hakase_video`/`set_tuning`/`ask_clarification`）+ per-channel 画像/音声 attachment キャッシュ + `on_message` 4ガード + 共通 `_generate_and_reply`（+QA）+ 学習（`/learn` `/distill`、Drive永続）+ スラッシュ **12**: `/hakase /free /ref /learn /distill /chat_reset /model /set /reset /show /queue /cancel` + `await bot.start()` |

**Hakase 構造監査による改善（2026-07-02、`_gen_hakase_bridge.py` 実装済み・Colab 実機未検証）:**

WF 全ノード/リンクのシニア監査（F1-F11）で確定した問題への対応。全て deepcopy への runtime パッチ（博士WF原本は不変）:
- **F1 seed 根治（最重要）**: 旧実装は `seed=0` を「触らない」＝WF の rgthree Seed 固定値 42/43 がそのまま送信され**毎回バイト同一の動画**になっていた（rgthree Seed は headless で auto-randomize しない）。さらに LTX pass-2 の `RandomNoise 7914`（subgraph 内）は常に 42 固定で seed>0 でも未カバー。修正: seed≤0 は `random.randint(1, 2^31-1)` を自動採番して**常時注入** + subgraph 内 RandomNoise も網羅（完全な再現性/多様性）。「0=ランダムのため触らない」実装に戻さない。
- **F2 lightning 二重適用に `/set wan_lightx2v_strength`**（既定 1.0=現行挙動）: WAN_NSFW_REMIX は lightning 焼き込み済み + WF の lightx2v 4step LoRA（850/851、strength 1.0）が併用＝過加速の疑い。動きが焦げる/静止する場合 `/set wan_lightx2v_strength 0.3` 等で A/B（`LoraLoaderModelOnly` かつ filename に lightx2v を含むノードの widget[1] をパッチ）。
- **F3 resolution 廃止 → `res_level`**（39≈480p/64≈720p/80≈1080p、既定 64=WF 焼き込み値で no-op）: 旧 `resolution`（896x1152 等の 5 択）は**完全に死んでいた**（出力解像度は入力画像アスペクト比 + resize subgraph の ttN レベル値で決まる）。res_level は Wan resize（subgraph dd5e0362 の ttN 7977）と LTX resize（d5f59cd1 の 6140）を**同時に**パッチ（片方だけ変えると guide と final が desync）。WxH 直接指定の knob を復活させない。
- **F4 fps 廃止**: fps は WF 内で latent 長（7949 'a*b+1'）・conditioning（7928）・VHS（8094/8199/8098）が結合しており部分変更は音ズレ/速度異常になる。24 固定（VHS だけ変える改修をしない）。
- **F5 duration 意味論の明文化**: duration_sec は**プリセット音声使用時のみ有効**（trim 長）。ユーザー音声添付時は音声長+2s が動画長になり duration は無視。Wan モーションガイドは常に先頭 ~2s のみ（Video Length subgraph 8066 固定）。
- **F6 SAVE_COMPARE_VIDEO**（cell1、既定 True）: False で Source↔Result 比較動画（node 8199）の保存を skip（VHS エンコード 1 本分高速化）。
- 監査で問題なしと確定: VLM_BYPASS の mute 集合は完全（VLM は解像度を駆動しない=旧記述の誤りを訂正）/ 字幕 cut は現行 ComfyUI で許容 / Wan MoE 2 段の step 配線正常。

**Hakase Bridge の注意点:**
- **`generate_hakase_video` の注入は image=837 / audio=779 / 意図=7860+7910**（VLM が日→英プロンプト化）。容姿は入力画像準拠。プロンプトは動作/カメラ/ライティング中心。
- **WF→API 変換が最大リスク**: 79ノード+subgraph を `/workflow/convert`→`/prompt`。hybrid 由来ガード（dangling張替え/GLSL迂回/scheduler矯正/400 surface/`dry_run_hakase()`）で潰す前提。`DEBUG_DUMP_WORKFLOW` で patched/api 保存。連続失敗時はまず `dry_run_hakase()` で段階切り分け。
- **生成 ~数分〜十数分**: スラッシュは `defer()`→`followup`、会話は to_thread。動画 8MB 超は `_drive_share_link`。
- **方針: 博士WFを極力いじらない（2026-06-11 ユーザー指示）**: bot 融合はするが博士設計を尊重。bridge は実行時に `_patch_hakase_ui` で deepcopy にパッチを当てて投入（Drive 原本は不変）。当てるパッチは「動作必須（入力注入 837/779・chat_handler）＋字幕/口パク根治＋任意の高速化/NSFW flag」のみに最小化。過去に AUDIO_PASSTHROUGH(link手術)・VLM_BYPASS・neg+VLM override で過剰改変していたのを撤回・最小化。
- **博士の音声設計（記事準拠）**: 参照音声 `LoadAudio 779→LTXVReferenceAudio 7960` が**声質・話し方・口パク・喋り内容**のドライバ（LTX は TTS ではない）。**LTX は英語合成◎/日本語弱**（漢字読み間違い・イントネーション）→**綺麗な台詞音声（録音/TTS）を渡して声質コピーで喋らせる**のが正攻法。日本語読み緩和の prompt-passing（台詞→prompt）は `Fast Groups Bypasser 8077`(Audio Ref) で on/off、字幕はその副作用。
- **口パク根治 = `AUDIO_PASSTHROUGH` 既定 False（2026-06-11 実機）**: True(最終VHS 8094/8199 を LoadAudio 779 に差替)は LTX ネイティブ口パク（動画は LTX 生成音声に同期）を壊し口パクがズレた＝**私の改変が原因**。→ 既定 False（ネイティブ音声に戻す＝根治、8094.audio は subgraph 8089 由来のまま）。
- **字幕根治 = 台詞→prompt の `8054→8071` link 1本切断（`SUPPRESS_SUBTITLES`、2026-06-11）**: 真因＝台詞テキストが LTX prompt に入り焼かれること（`8055`セリフ+`8053`Whisper→`8054`→`8071`.string2→`7912`→VLM→`7927`）。`_patch_hakase_ui` が **`8071` の `string2` 入力 link(8054由来)を1本切断**＝博士の「緩和トグルOFF」相当の最小操作。台詞が消え字幕消滅、**声/口パク(779→7960)・VLM 視覚プロンプトは無傷**、8053/8054/8055 は孤立 skip。UI 再接続で緩和トグル復活可（可逆）。setup も同方式。neg+VLM override は廃止（効かなかった）。日本語の正しさは渡す綺麗音声が担保。
- **高速化 `VLM_BYPASS`（既定 True、bridge 専用、ユーザー要望で実装）**: ~16分の最大コスト＝35B VLM(2パス)+翻訳+Whisper。`_patch_hakase_ui` が VLM **7863/7909**(+ShowText 7908/7862 +JoinStringMulti 7912)を mode=4、CLIPTextEncode **842/7927** の text link を切り**英プロンプト直注入**＝35B/翻訳/Whisper skip（**16→~8-11分**、loader 7858/7905 孤立 skip）。容姿は **Claude Vision(`analyze_reference_image`、path 単位キャッシュ)→Hermes 英プロンプト**で維持（ANTHROPIC 無しは意図のみ graceful）。fast=英プロンプト/非fast=日本語意図(7860/7910)分岐。**fast 時は 7912 mute で台詞が自動的に prompt から消える＝字幕なし／native 時は 8054→8071 cut が字幕を消す＝両モードとも字幕なし・口パク合う**。`False` で博士ネイティブ VLM（画像認識・最高忠実度・~16分）。
- **音声プリセット `AUTO_AUDIO_PRESET`（既定 True、2026-06-11）**: 毎回の台詞音声添付を不要に。`AUDIO_PRESETS_DIR=DRIVE_BASE/audio_presets` に汎用音（喘ぎ/環境音/ボイス）を1本以上置けば、音声未添付時に `_pick_preset_audio(duration_sec)` が ffmpeg(`-stream_loop -1 -t {dur}`)で要求秒数に loop/trim して LoadAudio 参照に使う＝**WF 非改変**（入れる音ファイルを差替えるだけ）。`/hakase` の `audio` は optional、chat は画像のみで生成可。**特定台詞は `/hakase audio:` 添付が優先**。LTX は参照が口パク/音内容を決める＝完全な音声ナシ生成は不可（プリセットが最小要件）。空フォルダ+音声未添付は raise。`_AUDIO_EXTS` は cell6(set)を共用し endswith は tuple 化。
- setup↔bridge の cell1 共有設定（`PROJECT_DIR`/`BUNDLE_NAME`/`MODELS`/`VLM_MODELS`/フラグ）を**必ず一致**させる。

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

### Hybrid Video setup notebook (`synbai_video_hybrid_setup.ipynb`)

| # | Type | Role |
|---|---|---|
| 0 | Markdown | Purpose, separation from Video Studio, execution sequence |
| 1 | Code | Settings: `PROJECT_DIR="synbai/video_hybrid"`, `BUNDLE_NAME="video_hybrid_bundle.tar.zst"`, `MODELS` (incl. OmniNFT LoRA), `CUSTOM_NODES`, `LTX_WORKFLOW_URLS`, `OMNINFT_LORA_*` vars, optional face LoRA slot |
| 2 | Code | GPU check, Drive mount, clone `/content/synbai_video_hybrid/ComfyUI`, clone custom nodes, download the TenStrip LTX template, then **inject Wan 2.2 single-graph nodes** (`_workflow_add_wan_single_graph_nodes`) + rewire link 1598 to `SYNBAI Wan Guide Decode` (`_patch_setup_single_graph_template`). Runs `_validate_setup_single_graph_workflow` (required node/link IDs + link integrity) before (`require_wan_link=False`) and after patch (`require_wan_link=True`). Writes `synbai_hybrid_wan_ltx_single_graph.json` |
| 3 | Code | Download models into Drive `models_cache/` (incl. OmniNFT LoRA) with model-cache preflight; Q5_K_M is enabled by default, Q4_K_M is declared but disabled |
| 4 | Code | Build `video_hybrid_bundle.tar.zst`; excludes `ComfyUI/models`, `output`, `input`, `.git`, `__pycache__` |

### Hybrid Video Discord bridge notebook (`synbai_discord_bridge_hybrid_video.ipynb`)

| # | Type | Role |
|---|---|---|
| 0 | Markdown | `/hybrid` and natural-message purpose, exclusivity note, cell sequence |
| 1 | Code | Settings: `PROJECT_DIR="synbai/video_hybrid"`, **`QUALITY_PROFILE` (a100=Q8+fp8 / l4=Q5+fp4) → `DEFAULT_LTX_QUANT` / `GEMMA_ENCODER_FILE`**, `RESOLUTIONS`, `LTX_QUANT_FILES` (q8/q5/q4), `FACE_LORA_DIR`, workflow paths, `CUSTOM_NODES`, repo-aware `MODELS` (profile-conditional `enabled`), **`VIDEO_TUNING` + `VIDEO_TUNING_SPEC`**（**`image_strength`=入力画像の効き 既定 0.9 を含む。2026-06-09 追加で `wan_strength` から分離**）, **既定解像度 `1280x720`（720p, 2026-06-09 商用品質方針）**, `ENABLE_CLAUDE_REFINE` / `ENABLE_VIDEO_QA`, **`DEBUG_DUMP_WORKFLOW` (既定 True) / `FORCE_RESEED_WORKFLOW` (既定 False)**, Discord Colab Secrets (`DISCORD_CHANNEL_ID` or `DISCORD_CHANNEL_IDS`), optional `OPENROUTER_API_KEY` (会話 = Hermes 4 既定) + optional `ANTHROPIC_API_KEY` (Claude 4 機能) + optional `VIDEO_LLM_MODEL` + **optional `XAI_API_KEY` (`/model grok` 用・xAI 直) / `GROK_MODEL_VIDEO`（既定 grok-4）** |
| 2 | Code | GPU check, Drive mount, bundle extraction, update ComfyUI core/custom nodes, fatal requirements install, `ComfyUI-LTXVideo` source + import smoke test, **Drive-first workflow restore/seed（`FORCE_RESEED_WORKFLOW=True` で Drive 復元を skip し bundle/seed のクリーン WF を使用）**, UI workflow lightweight patch (Q5/FP4/placeholder), uv pip install (`discord.py`, `openai`, `huggingface_hub`, Drive deps), download missing enabled models into Drive cache, copy models into ComfyUI, Drive API auth |
| 3 | Code | Start ComfyUI with `--enable-cors-header "*"`; strict startup validation via `/system_stats`, `/object_info`, and `/workflow/convert`; default-on localhost.run debug tunnel; prints `ComfyUI debug URL: https://*.lhr.life` in cell output |
| 4 | Code | `sync_hybrid_workflow_to_drive()` cell: copies the edited local ComfyUI workflow to Drive, archiving the previous Drive workflow first |
| 5 | Code | Helpers: single-graph Wan-node ensure/configure (`_ensure_wan_single_graph_nodes` / `_configure_single_graph_wan`), TenStrip UI graph patch (`_patch_10eros_ui` / `_patch_single_graph_ui`), `_merge_tuning` (VIDEO_TUNING + channel override を Wan サンプラー/LTX LoRA 強度/crf/fps に配線), OmniNFT + optional LTX face LoRA insertion, `_workflow_to_api`, runtime preflights, `/workflow/convert`, submit/wait (`_wait_for_completion`), audio mux fallback, metadata save, **`_run_single_graph_hybrid()` (active path, `tuning` 伝播)** + `generate_hybrid_video(tuning=)`。**/prompt 400 ガード（2026-06-09）**: `_patch_10eros_ui` の孤立ローダー物理削除、`_assert_patched_executable`（convert 前 preflight: 513-516 mode==0 + Wan scheduler valid）、`_repair_and_assert_api`（convert 後: scheduler 矯正 + required 入力 completeness 検査）、`_dump_json_debug`、**`dry_run_hybrid()`（Discord 不要の段階別検証、`/prompt` は投げない）**、`_VALID_SCHEDULERS`。 **Claude 4 機能**: `video_refine_prompt` / `analyze_reference_image_video` / `_inspect_video_frame` (代表フレーム QA) / 学習蒸留 (`_video_good_examples` / `add_video_good_example` / `distill_video_examples` / `_format_video_distilled_for_injection`)。Legacy `_run_wan_guide()` / `_run_ltx_audio()` defined but unused |
| 6 | Code | Discord bot: **Hermes 4 会話エンジン** (`chat_turn_v` / `_to_hermes_messages_v` / `_parse_video_tool_calls`(Extra-data 再帰分割) / `_strip_thinking_video` / `_get_history_v`/`_prune_history_v` / 1 ターン 1 生成ガード + hop break)、フルアダルト `_VIDEO_SYSTEM`、ツール 3 種 (`generate_hybrid_video` / `set_video_tuning` / `ask_clarification`)、共通生成+QA フック `_generate_and_reply`、チャンネル別チューニング `_video_tuning_by_channel`/`_get_video_tuning`/`_coerce_tuning_value`。スラッシュ **12 個**: `/hybrid /free /ref /learn /distill /chat_reset /model /video_set /video_reset /video_show /queue /cancel`（**`/model hermes|grok` = 会話エンジンをチャンネル別切替、2026-06-09 追加**）。`on_message` 4 ガード → `chat_turn_v`。per-channel image/audio attachment cache。**`chat_turn_v` は毎ターン `media_inj`（runtime 実測の画像/音声キャッシュ有無）を `full_system` に注入**（Hermes が添付状態を誤認して「画像なし/ダミー」と言う問題の対策、2026-06-09）。`await bot.start()` |

Hybrid output layout:
- Drive tree: `synbai/video_hybrid/`
- Model cache: `synbai/video_hybrid/models_cache/`
- Optional face LoRA cache: `synbai/video_hybrid/models_cache/loras/ltx23/face/`
- Persistent workflow: `synbai/video_hybrid/workflows/synbai_hybrid_wan_ltx_single_graph.json`
- Workflow archive: `synbai/video_hybrid/workflows/archive/{timestamp}_synbai_hybrid_wan_ltx_single_graph.json`
- LTX audio input copy: `synbai/video_hybrid/outputs/ltx_audio/{session_id}/`
- Final video + metadata: `synbai/video_hybrid/outputs/final/{session_id}/` (filename prefix `final/{session_id}/hybrid`, matched by `expected_prefix` in `_wait_for_completion`; ComfyUI launched with `--output-directory OUTPUT_BASE`)
- Legacy Wan guide dir `synbai/video_hybrid/outputs/wan_guides/{session_id}/` is only written by the unused two-job helpers

Hybrid guardrails:
- Do not reuse `video_studio_bundle.tar.zst`; Hybrid uses `video_hybrid_bundle.tar.zst`.
- If `/workflow/convert` returns 404, rerun hybrid setup cell 2/4, then bridge cell 2/3 so the converter custom node is present and ComfyUI is restarted.
- If the ComfyUI UI opens but the saved workflow is missing, rerun bridge cell 2 then cell 3. Cell 2 restores Drive workflow first, otherwise seeds it from the local bundle/TenStrip initial workflow; in the UI open Workflows -> Open/Browse and select `synbai_hybrid_wan_ltx_single_graph.json`.
- Setup cell 2 single-graph preflight (`_validate_setup_single_graph_workflow`) hardcodes required TenStrip node IDs (`528`, `530` `ResizeImageMaskNode`, `644` `LTXAddVideoICLoRAGuide`, `663` `ImageResizeKJv2`) and link IDs (`1418, 1419, 1420, 1423, 1547, 1548, 1598`). If TenStrip republishes the template with different IDs, this preflight fails early — then update the hardcoded ID sets and the link-1598 mapping rather than weakening the check.
- After editing/saving the workflow in ComfyUI, run bridge cell 4 to persist it to Drive. Cell 4 archives the previous Drive workflow before overwriting.
- Bridge cell 2 updates ComfyUI core and existing custom-node repos, moves stale/non-git copies aside as `.stale_<timestamp>`, clones missing nodes, treats required dependency install failures as fatal, pins LTXVideo compatibility deps (`kornia==0.6.12`), smoke-tests `ComfyUI-LTXVideo` import registration, and may download missing enabled models from Hugging Face into `models_cache`; Q4 remains disabled unless explicitly enabled.
- Bridge cell 2 patches the local UI workflow after Drive restore so ComfyUI opens with lightweight Q5/FP4 assets: `10Eros_v1_bf16.safetensors` -> `10Eros_v1-Q5_K_M.gguf`, `gemma_3_12B_it_fp8_e4m3fn*.safetensors` -> `gemma_3_12B_it_fp4_mixed.safetensors`, LoRAs under `ltx23/`, and missing `LoadImage` inputs -> `synbai_placeholder.png`.
- Bridge cell 2 must reject local UI workflows that still contain legacy heavyweight loader nodes (`CheckpointLoaderSimple`, `LTXVAudioVAELoader`, `LTXAVTextEncoderLoader`, `LTXVVAELoader`) after lightweight patching; otherwise ComfyUI may show errors on Checkpoint/Audio VAE/Audio Text Encoder loaders even though generation-time patching would later replace them.
- Legacy loader detection must inspect the full node JSON, not only `type`/`title`/`Node name for S&R`; TenStrip workflows can retain old loader names in extra node properties. When coercing a loader node, clear stale `title`, replace `properties` with only the new `Node name for S&R`, then sanitize non-executing metadata strings from legacy loader names to the lightweight loader names before final validation.
- Bridge cell 2 validates enabled model files after download/copy, including `10Eros_v1-Q5_K_M.gguf` under `ComfyUI/models/unet/`; do not wait for ComfyUI UI errors to discover missing local model files.
- Do not add the **bf16** LTX path (`10Eros_v1_bf16.safetensors`): LTX2.3 is 22B, bf16 is ~42GB and does NOT fit A100 40GB (needs 48GB). The A100 high-quality path is **Q8_0 GGUF (22.8GB) + gemma fp8 `gemma_3_12B_it_fp8_scaled.safetensors` (13.2GB)** via `QUALITY_PROFILE="a100"` — it reuses the existing GGUF/DualCLIP loaders (no loader fork). The cell-2 lightweight patch and cell-5 runtime patch read `DEFAULT_LTX_QUANT` / `GEMMA_ENCODER_FILE`, not hardcoded q5/fp4.
- Bridge cell 3 must fail fast if required API node types are missing from `/object_info` or if `/workflow/convert` fails.
- Bridge cell 3 must kill/restart the hybrid ComfyUI process before validation; otherwise updated custom nodes from cell 2 may not be loaded and `/object_info` can report stale missing nodes.
- Missing `LTXAddVideoICLoRAGuide`, `LTXICLoRALoaderModelOnly`, `LTXVImgToVideoConditionOnly`, or `STGGuiderAdvanced` means `ComfyUI-LTXVideo` is stale. Re-run bridge cell 2; it must update or fresh-clone `ComfyUI-LTXVideo` before cell 3 validation.
- If the four LTX nodes are still missing after updating `ComfyUI-LTXVideo`, check Cell 3 diagnostic log lines; latest LTXVideo can import-fail against stale ComfyUI core, so Cell 2 must refresh ComfyUI core before custom-node validation.
- Requirements failures for required custom nodes must stop in cell 2; do not downgrade them to WARN because missing `diffusers`/`transformers`/`kornia` can hide as `/object_info` node-registration failures later.
- `ImportError: cannot import name 'pad' from kornia.geometry.transform.pyramid` is a known newer-Kornia breakage for current `ComfyUI-LTXVideo`; bridge/setup cell 2 pins `kornia==0.6.12` after custom-node requirements and before the LTXVideo import smoke test.
- Cell 2 must run a subprocess import smoke test for `ComfyUI-LTXVideo/__init__.py` and verify `NODE_CLASS_MAPPINGS` contains the required LTX 2.3 nodes before model downloads.
- When editing notebook cells programmatically, keep Python newline/backslash literals escaped in source text (`\\n`, `\\\\`); otherwise Colab can surface `SyntaxError: unterminated string literal`.
- Profile-driven downloads: `QUALITY_PROFILE="a100"` enables `ltx_10eros_q8` + `ltx_gemma_fp8`; `"l4"` enables `ltx_10eros_q5` + `ltx_gemma_fp4`. Q4 stays opt-in (`ltx_10eros_q4`). Changing the profile requires rerunning setup cell 3 (download) and bridge cell 2 (copy + UI patch). Keep `QUALITY_PROFILE` / MODELS identical between setup cell 1 and bridge cell 1.
- LTX `resolution` is mapped to node 529 total megapixels because the TenStrip graph sizes through megapixels, not explicit width/height.
- LTX final should already include the input audio. `_mux_audio_if_missing()` only muxes the original audio when no audio stream is present.
- `OPENROUTER_API_KEY` is optional for the Hybrid bridge. Without it, `/hybrid` continues to work and normal text messages reply with a slash-command guidance message.
- Hybrid natural chat uses Hermes 4 via OpenRouter with XML `<tool_call>` parsing (not Discord slash parsing). ツールは `generate_hybrid_video` / `set_video_tuning` / `ask_clarification` の 3 種。`chat_turn_v` は agentic loop（最大 5 hop）で 1 ターン 1 生成、フルアダルト `_VIDEO_SYSTEM`。Claude の整形/参照/QA/蒸留は会話・スラッシュ両経路から呼ばれる。
- Natural chat keeps a per-channel latest image/audio cache. Users may upload image/audio first, then send a normal text instruction; `/hybrid` also refreshes that cache.
- **[Hybrid Video] /prompt 400 根治ガードを外さない（2026-06-09、A100 実機で貫通確認済み）**: `_patch_10eros_ui` の**孤立ローダー物理削除（616/617/646）が決め手**（これが 513-516 を converter に bypass 扱いさせていた真因。mode=0 や unipc 修正単独では不足）+ 513-516 mode=0、`_assert_patched_executable`（convert 前: loader mode==0 + Wan scheduler valid を raise 検査）、`_repair_and_assert_api(api, ui_workflow, session_id)`（convert 後: ① **dangling-ref 張替え**=`_resolve_executable_source` で converter が落とした SetNode/GetNode/bypassed 参照を UI グラフから実ソースへ解決し API 入力を張替え（例 SamplerCustomAdvanced 510.noise→消えた SetNode 526→実ソース RandomNoise 525）/ ② scheduler 矯正 / ③ 必須入力 completeness は **warning のみ**、subgraph 内部ノード=id に `:` は対象外。ComfyUI `/prompt` が真の判定者で `_submit_api_prompt` が node_errors を surface）、`'unipc'` 全廃（Wan サンプラー scheduler は必ず `'simple'` 等の valid 値、`'unipc'` は sampler であって scheduler ではない）を維持する。`_VALID_SCHEDULERS` を狭めない。`_resolve_executable_source` と dangling 張替えを消さない（converter が virtual ノードを落とす度に再発）。E-2 を raise に戻さない（GLSLShader 等の誤検出で valid WF を阻止する）。これらは converter（`/workflow/convert` v2.3.0）が virtual ノードや mode 反転を取りこぼしても `/prompt` を通すための多層防御。
- **[Hybrid Video] 会話エンジン: 既定 Hermes / `/model` で Grok(xAI 直) 切替（2026-06-09）**: 画像 bridge と同方式を移植。`_LLM_REGISTRY_V`（hermes=openrouter `VIDEO_LLM_MODEL` 既定 / grok=xai `GROK_MODEL_VIDEO` 既定 grok-4）+ `_DEFAULT_LLM_KEY_V="hermes"` + `_model_key_by_channel_v`（揮発）+ `_resolve_llm_video(channel_id)`（grok 選択でも `XAI_API_KEY` 未設定なら hermes に graceful fallback）+ `_llm_client_video(provider)`（provider 別キャッシュ `_llm_clients_video`、引数なし=openrouter で後方互換）。`chat_turn_v` は `_resolve_llm_video` で client/model 解決。`/model hermes|grok` スラッシュで切替。**既定は Hermes 維持**（フルアダルトの refusal 耐性。Grok は理解/表現力で上だが explicit でたまに soften/refusal）。最終動画品質の主役は Wan/LTX＝LLM 差は意図→prompt 翻訳精度の上積み。`_model_key_by_channel_v` / `_resolve_llm_video` を単一固定に戻さない。XML `<tool_call>` プロトコルは両モデル共用（`tools=` を足さない）。
- **[Hybrid Video] `chat_turn_v` の `media_inj`（添付キャッシュ実測注入）を外さない（2026-06-09）**: Hermes/Grok に「現在チャンネルに 画像/音声 があるか（runtime 実測）」を毎ターン伝えないと、添付済みでも「画像がアップロードされていません」「ダミーで進めます」等を誤生成する（実証）。`_recent_video_inputs_by_channel` から `image_path`/`audio_path` の存在を見て `full_system` に注入。`_capture_video_attachments`/`_attachment_kind`（content_type or 拡張子）自体は正常。画像+音声は1メッセージ同送でも別送でも可（キャッシュは channel 別持続）、ただし両方必須。
- **[Hybrid Video] GLSLShader 迂回 / ComfyUI liveness ガードを外さない（2026-06-09 実行時クラッシュ対策）**: `/prompt` 受理後の実行時に `GLSLShader`（TenStrip graph の Laplacian シャープ化、subgraph 607:23）が **Colab headless（EGL=yes/OSMesa=no）で GL クラッシュ**する。`_repair_and_assert_api` が全 GLSLShader を検出し「出力消費ノードを GLSL の画像入力ソース（例 530:0）へ張替え→GLSL ノードを API から削除」して迂回する（飾り加工なので画質影響なし）。この迂回を消さない。また `_assert_comfy_up()` が生成開始時に `/system_stats` を ping し、ComfyUI 未起動（port 8188 Connection refused）を分かりやすく raise する（生 ConnectionError を防ぐ）。`_run_single_graph_hybrid` / `dry_run_hybrid` 冒頭の `_assert_comfy_up()` を消さない。
- **[Hybrid Video] 入力画像への忠実度: `image_strength` を `wan_strength` に再結合しない（2026-06-09）**: 商用ゴール（FANZA AI アダルト / AI インフルエンサー）は「画像ブリッジ(jp_idol_kira)で作った若い日本人女性の画像を hybrid に入力し忠実に動かす」運用。node 644(`LTXAddVideoICLoRAGuide`=画像の効き=IC guide) 強度は **`VIDEO_TUNING['image_strength']`（既定 0.9）** から取り（`_configure_single_graph_wan`）、`wan_strength`（link 1598 の Wan ガイド経路切替専用）とは**分離**する。旧実装は IC 強度を `wan_strength` 直結にしていたため `wan_strength=0` で画像が効かず「別人/別物」化した（根因）。この分離を戻さない。`edit_anything`(node 643) は IC の土台なので強度 0 に下げない。`_VIDEO_SYSTEM` の「容姿は入力画像準拠・新規容姿を創作しない・動作/カメラ主体」指針も削除しない。lipsync（音声同期）と 15s+ 長尺は Phase 2/3 の別タスク（現状 lipsync 配線は未確認）。
- **[Hybrid Video] 既定解像度はポートレート 896x1152（2026-06-09、参考ワークフロー準拠）**: 参考の X ワークフロー（`LTX23_OmniNFT_ID`）が **896×1152 ポートレート**＋音声駆動の喋り＋フレーム補間 24→30fps＝SNS/グラビア/喋り顔アップは縦動画。`RESOLUTIONS` に `896x1152` `720x1280`(9:16) を追加。既定を `generate_hybrid_video` / `_generate_and_reply` / `/hybrid` / chat coerce / Hermes ツールスキーマ既定・few-shot・slash choices で `896x1152` に統一。横長が要るシーンのみ `1280x720` 等を選ぶ（enum/choices 維持）。`_VIDEO_SYSTEM` に「縦長は 896x1152/720x1280、横は 1280x720、無指定は縦」を明記。A100 80GB 前提で遅いが品質優先。
- **[Hybrid Video] lipsync 診断 `_audit_audio_lipsync(api)` を外さない（2026-06-09 Phase 2 診断）**: 参考は音声駆動で喋る（lipsync）が、うちは音声がサンプラー条件付けに入らず最終 mux のみの疑い。`_run_single_graph_hybrid` / `dry_run_hybrid` で変換後 api を BFS し「音声源(LTXVAudioVAEEncode 等)→サンプラー/guider 到達: YES/NO」をログ。NO なら口は音声に同期しない＝Phase 2-2 で音声 conditioning 経路を patch する（実構造は api.json で確認後）。
- **[Hybrid Video] 修正後は必ず全再実行する**: hybrid setup cell2（Drive 永続 WF 再生成）→ bridge cell1→2→3→6 の順。cell3 は ComfyUI を kill→再起動して更新ノードを反映するため必須。半端な再実行だと旧コード/旧 Drive WF が残り同じ 400 が再発する。壊れた永続 WF を疑うときは cell1 `FORCE_RESEED_WORKFLOW=True` で Drive 復元を skip して bundle のクリーン WF を使う。
- **[Hybrid Video] Discord で連続失敗したら先に `dry_run_hybrid()` で切り分ける**: cell5 の `dry_run_hybrid()` は `/prompt` を投げずに load→patch→`_assert_patched_executable`→convert→`_repair_and_assert_api`→`_preflight_api_node_types` を実行し、どの段で落ちるかを数十秒で特定する。`DEBUG_DUMP_WORKFLOW=True`（既定）なら `OUTPUT_BASE/debug/{session}_patched_ui.json` / `_api.json` に実体が残るので「UI では繋がっているのに API で切れる」箇所を直接比較できる。問題解決後は `DEBUG_DUMP_WORKFLOW=False`。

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
- **[Discord Bridge] Jupyter/Colab カーネルは既にイベントループを持つため `asyncio.run()` は `RuntimeError` になる**: Jupyter カーネルは起動時から asyncio イベントループを実行中であり、`asyncio.run()` を呼ぶと `RuntimeError: asyncio.run() cannot be called from a running event loop` が発生する。Bot 起動はすべて `await bot.start(DISCORD_BOT_TOKEN)` を直接セルに書く（IPython は Python 3.7+ のトップレベル `await` に対応、既存ループを再利用してブロックする）。2026-05-19 Colab 実機検証済み。
- **[Discord Bridge] Colab セッション切れ（12〜24h）で Discord bot ごと停止する**: 割り切り仕様。再起動はノート全セル実行。常駐用途は RunPod 等の常時起動環境への移行を将来検討する。
- **[Discord Bridge] Discord bot が応答しない場合の切り分け**: (1) Colab セッションが切れていないか確認 → (2) セル6 が実行中かチェック → (3) `DISCORD_CHANNEL_IDS` に該当チャンネル ID が含まれているか確認 → (4) Bot 招待権限（applications.commands スコープ）が付いているか確認 → (5) `/queue` で ComfyUI の疎通確認。
- **[Discord Bridge] `/free` コマンドで Anthropic API レート制限エラーが出る**: `claude_refine_prompt()` はエラー時にユーザー入力プロンプトをそのままフォールバックとして返すため、画像生成自体は継続する。レート制限が頻発する場合は `ENABLE_CLAUDE_REFINE=False` に設定する。
- **[Discord Bridge] Discord ファイルアップロード上限 (24MB) を超える画像は Drive 共有リンクで返す**: `_drive_share_link()` が `google-api-python-client` の Drive API v3 経由でリンクを生成する。Drive API の認証は cell2 の `auth.authenticate_user()` で完了している必要がある。
- **[Discord Bridge] `_lora_overrides` はセッション状態永続化（`session_state.json`）で Drive 保存される**: bot 再起動時に `_load_session_state()` が復元する。セル5 を再実行すると揮発グローバルは初期化されるが `_load_session_state()` が `await bot.start()` 直前に走るため復元される。
- **[Discord Bridge] ボタン UI は bot 再起動後もセッション状態が復元される**: `ToggleButton` を `discord.ui.DynamicItem` として登録（`bot.add_dynamic_items`）しているため、再起動後も旧メッセージのボタンクリックはキャッチされる。`_pending_images` / `_selection_by_channel` は `session_state.json` から復元されるため、前セッションの画像ファイルが Drive に残っていればボタン操作が継続可能。ファイルが削除済みの場合は `_resolve_image(sid)` が None を返し「セッション情報失効」ephemeral を返す。
- **[Discord Bridge] `select_matching` の精度は Grok 任せ**: 「M字開脚」のような明確な語は高精度、曖昧な指示は誤マッチもある。誤選択時は `/select_clear` で手動再選択。
- **[Discord Bridge] ステータスメッセージは 24h TTL**: 最終更新から 24h 経過または新規生成起動時に message_id を破棄し、次回新規送信。
- **[Discord Bridge Video] 動画ファイルは通常 8MB を超えるため Discord に直接送信できない**: `_reply_video()` が自動でサイズ判定し、8MB 超の場合は Drive 共有リンクを返す。Drive API の認証は cell2 の `google.auth.default()` で完了している必要がある。
- **[Discord Bridge Video] 入力画像は Discord の添付ファイルとして渡す**: コマンド実行時に画像をドラッグ&ドロップして添付する。`_download_url_sync()` が `/tmp/` にダウンロードし `_upload_image()` で ComfyUI に渡す。URL だけのテキスト入力は受け付けない。
- **[Discord Bridge Video] チェーン生成は時間がかかる**: 1 セグメントあたり 5〜15 分（A14B）× 最大 4 段 = 最大 60 分。Discord の Interaction timeout (15 分) を超えるため、`await itx.response.defer()` で先に応答し `followup.send()` で結果を返す設計にしている。
- **[Discord Bridge Video] `TI2V_5B_AVAILABLE` が False の場合は `/single` `/chain` が A14B のみで動作する**: 5B モデルが Drive にない状態でも A14B コマンドは使用可能。`/flf` は常に A14B を使用するため影響を受けない。

---

## してはいけないこと

- **モザイク機能の撤去記録（2026-07-07）— ノートにモザイク機能を復活させない**: base `synbai_discord_bridge.ipynb` と unified `synbai_discord_bridge_unified.ipynb` から**モザイク機能を完全撤去**した（両ノートで `mosaic`/`モザイク` の grep = 0。パッチ `_patch_remove_mosaic.py` + setup 側 `_patch_remove_yolo_nsfw_setup.py`）。撤去内容: `MOSAIC_CONFIG` dict / 外部モザイクワーカー（`mosaic_worker.py`）/ 検出モデル自動学習（`mosaic_train.py`）/ SAM2・GrabCut マスク / 露出ゲート・口ガード・training_pool / `_mosaic_and_approve`・`_build_mosaic_image`・`_bulk_mosaic`・`test_mosaic`・`InspectButton`（🔍検査ボタン）/ スラッシュ 6 個（`/bulk_mosaic` `/mosaic_tune` `/mosaic_tune_show` `/mosaic_tune_reset` `/mosaic_test` `/mosaic_train_cmd`）/ `synbai_comfyui_setup.ipynb` cell3 の `Pussy.pt`/`Penis.pt` DL ブロック。**守るべきこと**: ①**モザイク機能をノートに復活させない**（出品用のわいせつ部位モザイク＝刑法175条は出品前に外部ツールで手動処理する。必要になったら独立した外部ツールとして設計する）②`MOSAIC_CONFIG` から `PIPELINE_CONFIG` に移した **4 キー（`approved_subdir` / `rejected_subdir` / `qa_concurrency` / `selection_status_ttl_hours`）を削らない** ③`_bulk_save` の**戻り値契約 `{ok_count, fail_count, saved_by_variant, errors, album}` を崩さない**（unified の KREA2_ENGINE が依存）④cell4 の**生成用局部 Detailer（Pass 3 股間 Detailer / 男性器 Detailer nodes 82/84/85、`bbox/Pussy.pt`・`bbox/Penis.pt` 参照）はモザイクではない**（画像品質用・`os.path.exists` ゲート + person-seg フォールバックで graceful degrade）＝巻き添え削除しない。cell2 の ultralytics pip / `models/ultralytics` copytree も FaceDetailer・この Detailer が使うので残す。**Colab 実機未検証**（撤去は机上のみ）。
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
- **[Discord Bridge] `synbai_discord_bridge.ipynb` / `synbai_discord_bridge_hidream.ipynb` / `synbai_discord_bridge_video.ipynb` と他の usage ノートを同時に起動しない**: 8188 ポートが競合して両方クラッシュする。Z-Image / HiDream / Video Studio / Discord Bridge (Z) / Discord Bridge (HD) / Discord Bridge (Video) のうち常に 1 本のみ起動する。
- **[Discord Bridge] 既存ノート（`synbai_comfyui.ipynb` 等）に Discord 連携を統合しない**: ユーザー指定により Discord 機能は `synbai_discord_bridge.ipynb` に完全分離。既存ノートへのコード追加は禁止。
- **[Discord Bridge] Discord Bot トークンをノートブックにハードコードしない**: Colab Secrets（`userdata.get('DISCORD_BOT_TOKEN')`）のみで管理する。
- **[Discord Bridge] `_ch_ok(itx)` チェックを外さない**: `DISCORD_CHANNEL_IDS` に含まれないチャンネルからのコマンドを弾く安全機構。外すとサーバー全体からコマンドを受け付けてしまう。
- **[Discord Bridge] `_lora_overrides_by_channel` / `_chat_history_by_channel` を単一グローバル dict に戻さない**: 複数チャンネルで LoRA 設定と会話文脈が混線する。チャンネル別 dict + `_get_lora_overrides(channel_id)` / `_get_history(channel_id)` ヘルパー経由の設計を維持すること。
- **[Discord Bridge] `_ch_ok` の `in DISCORD_CHANNEL_IDS` を `== DISCORD_CHANNEL_ID` に戻さない**: 単一チャンネルしか受けられなくなる（複数チャンネル設計の破壊）。
- **[Discord Bridge] 複数チャンネル運用は同一 `DISCORD_GUILD_ID` 内を前提とする**: 複数サーバー対応が必要な場合は `DISCORD_GUILD_IDS` のセット化が別途必要（現状未対応）。
- **[Discord Bridge] `tree.sync()` をグローバル sync に変更しない**: `guild=_GUILD` 指定のギルド限定 sync が即時反映（数秒）。グローバル sync は最大 1 時間の反映遅延が生じる。
- **[Discord Bridge] `_ui_to_api()` 汎用変換で yahuoku WF を生成しない**: KSampler の `control_after_generate` 等の hidden widget を `inputs` 配列に含めない ComfyUI の仕様上、自動変換は破綻する。`_make_yahuoku_wf()` の手書き API dict + wildcard_text の runtime 読み込み方式を維持すること。
- **[Discord Bridge] `PROJECT_DIR` を Z-Image Turbo と異なる値にしない（デフォルト構成）**: `SYNBAI_ComfyUI` を共有することで `comfyui_bundle.tar.zst` とモデルを再利用できる。完全分離したい場合のみ別名にする（その場合 setup ノートの再実行が必要になる）。
- **[Discord Bridge Video] `PROJECT_DIR` を Video Studio と同じ値 `synbai/video_studio` にする**: `video_studio_bundle.tar.zst` とモデルキャッシュを再利用するため `synbai_video_studio.ipynb` と同じ値を使う。異なる値にすると bundle が見つからず起動できない。
- **[Discord Bridge Video] `/flf` コマンドで start/end 画像の 2 枚両方を添付すること**: 1 枚だけ添付してコマンド実行するとエラーになる。Discord の `/flf start:画像1 end:画像2` 形式で両方指定する。
- **[Discord Bridge Video] `_download_url_sync()` のダウンロード先 `/tmp/` はセッション揮発性**: Colab セッション再起動後は `/tmp/` が消える。再起動後は新しいファイルを添付して再生成すること。
- **[Discord Bridge Video] Drive API 認証に `google.auth.default()` を使う**: Video Studio Bridge では `auth.authenticate_user()` ではなく `google.auth.default()` で認証する（Colab ランタイム内蔵の Application Default Credentials を利用）。Drive スコープ不足で `_drive_share_link()` が失敗した場合は cell2 でスコープ付きの再認証が必要。
- **[Discord Bridge 会話モード] `on_message` の 4 ガード（bot 自身・チャンネル ID・`/` 始まり・空文字）を外さない**: 外すとエコー暴走・他チャンネル誤起動・スラッシュコマンド二重実行・空文字 Claude 課金が発生する。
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
- **[Discord Bridge 会話モード] `intents.message_content = True` と Developer Portal の Message Content Intent ON を同時に維持する**: コード側だけでは `message.content` が空文字になり無反応になる（silent fail）。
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
- **[Discord Bridge] Discord bot セルで `asyncio.run()` を使わない**: Jupyter/Colab カーネルは既にイベントループを実行中であり `asyncio.run(bot.start(...))` は `RuntimeError` になる。`await bot.start(DISCORD_BOT_TOKEN)` に置き換えること（IPython のトップレベル await を使用）。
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
- **[Discord Bridge] cell2 の torch 保護（`_filter_torch_req` + CUDA 事後検査 + 自動復元）を外さない（2026-07-03、`_patch_torch_guard.py`）**: cell2 は ComfyUI + 全カスタムノードの requirements.txt を `uv pip install --system` するが、requirements に含まれる torch/torchvision/torchaudio が**新しい Colab ベースイメージ上で CUDA 非対応の組み合わせに入れ替えられる**ことがある（実機 2026-07-03: nvidia-smi は L4 を見えるのに `torch._C._cuda_init()` が `RuntimeError: No CUDA GPUs are available` → ComfyUI exit=1。新規 VM でも再現＝イメージ更新起因）。対策: ①インストール前に `importlib.metadata` で torch 系バージョンを snapshot ②`_filter_torch_req()` が各 requirements から torch/torchvision/torchaudio 行を除外した一時ファイルを作りそれをインストール（torch 系は Colab プリインストールを不変に保つ）③pip セクション末尾でサブプロセス `torch.cuda.is_available()` 検査 → False なら snapshot バージョンへ `--reinstall` 自動復元 + 再検査（それでも不可なら新規 VM 案内を print）。requirements を直接 `-r req` でインストールする形に戻さない。真実のソースは base cell2、unified へは再生成で伝播。 `shutil.copytree(models_drive/ultralytics, models_local/ultralytics, dirs_exist_ok=True)` は YOLO モデル（FaceDetailer の `face_yolov8m.pt` や cell4 生成用局部 Detailer が参照する `bbox/Pussy.pt`・`bbox/Penis.pt` 等）を Drive → `/content/ComfyUI/models/ultralytics/` に届ける唯一の経路（2026-05-25 追加）。**モザイク撤去（2026-07-07）後もこの copytree は残す**（生成品質用の Detailer が引き続き使うため）。
- **[Discord Bridge] `MODEL_SUBDIRS` に `'ultralytics'` を flat に追加するだけで修正しない**: `MODEL_SUBDIRS` ループは `os.listdir(drive_sub)` で 1 段だけ走査するため、`ultralytics/bbox/face_yolov8m.pt` の 2 階層構造を扱えない。`ultralytics` 専用の再帰コピーブロック（`shutil.copytree`）を維持すること。
- **[Unified Bridge] `_gen_unified_bridge.py` の cell2 `loras/krea2` copytree ブロックを削除しない（2026-06-27）**: `loras/krea2/` は ultralytics と同じ 2 階層構造（`loras/` の中の `krea2/`）のため、`MODEL_SUBDIRS` の 1 段走査では Krea2 LoRA 5 本がコピーされない。`shutil.copytree` による再帰コピーが必須。ultralytics パターンと同じ設計。
- **[Unified Bridge] `_gen_unified_bridge.py` の cell2 `MODEL_SUBDIRS` から `'model_patches'` を外さない（2026-06-27）**: ControlNet union ファイル（`Z-Image-Turbo-Fun-Controlnet-Union-2.1-2602-8steps.safetensors`）を Drive → `/content/` にコピーする唯一の経路。外すと ControlNet 使用時に `/prompt` 400 になる。
- **[Discord Bridge] yahuoku WF の KSampler steps を 9 以外に変えない**: Z-Image Turbo は 8〜9 step 前提でトレーニングされている公式テンプレ準拠（Node 3 KSampler steps=9）。16 step 等に上げても品質は向上せず推論時間が線形に伸びるだけ（2026-05-25 検証）。
- **[Discord Bridge] UI トンネルを cloudflared/trycloudflare に戻さない（2026-06-16 WF 目視対応）**: `ENABLE_TUNNEL=True` の UI 公開は **localhost.run**（`ssh -R 80:localhost:{COMFY_PORT} nokey@localhost.run`、`*.lhr.life` を ANSI 除去後 regex 抽出）+ ComfyUI 起動を `--listen 0.0.0.0 --enable-cors-header "*"`（`ENABLE_TUNNEL` 条件）にする。trycloudflare は anonymous ブラウザ 403。`tunnel_proc` 変数名・cell7 finally の `['comfy_proc','tunnel_proc']` クリーンアップ（旧 `cloudflared_proc`）を維持。unified 側は `_gen_unified_bridge.py` が base cell3 をそのまま使う（旧 CORS 無条件注入 repl_once は削除済み＝base が ENABLE_TUNNEL 条件で処理）。**cell3 は URL を `threading.Event` で同期待ち（最大45秒）して本体スレッドで `★ ComfyUI UI URL` を print してから終了する＝この `_tunnel_event.wait()` を外さない**（cell3 は非ブロッキング設計でその後すぐ終了するため、URL を出す裏スレッド出力がセル完了後に Colab で表示されず「接続中…のまま URL が出ない」になる。2026-06-16 実機事象＝同期待ちで根治）。`_tunnel_url`/`_tunnel_event` グローバル + `_pump_tunnel` の `global _tunnel_url` を維持。
- **[Discord Bridge] `export_runtime_workflow()`（API→UI 変換ビューア）を消さない（2026-06-16）**: 実行時 WF は API 形式で UI に直接ロードできない（座標情報が無い）。診断セルの `export_runtime_workflow` が `/object_info` で各ノードの input slot/widget/output を解決し UI グラフ JSON（int id 連番・双方向 link）に変換して `user/default/workflows/` に保存する。これで男性器 LoRA/ControlNet 込みの実行時グラフを ComfyUI UI で目視できる。widget 値は自動 widget(control_after_generate 等)の都合で表示がずれることがあるが**ノード・接続は正確**（構造確認用）。API JSON は `OUTPUT_BASE/debug/` にも保存。**診断セルは export 直後に cell3 取得済みの `_tunnel_url` を再表示する（未取得なら `_tunnel_event.wait(30)` で同期待ち）→ URL を確実に出してからセル完了**（2026-06-16、診断セルで WF を見るとき URL も同じ場所に出るように）。この URL 再表示を消さない。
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
- **[Discord Bridge] approved 在庫台帳 manifest.jsonl（2026-07-14、Phase 0 商用#1、`_patch_manifest.py`）を外さない**: `_save_approved(src_path, sid, variant, album=None, meta=None, source='')` が保存成功後に**保存先ディレクトリへ `manifest.jsonl` を 1 行 append**（`_rec` = prompt_meta 丸ごと + sid/file/variant/album/source/saved_at）。呼び出し 2 箇所＝`_finalize_review`（`source='swipe'`）/ `_bulk_save`（`source='bulk_save'`）が `meta=info.get('prompt_meta')` を渡す。cell7 の prompt_meta に `scene_type` を追加済み（構図別集計用）。**守ること**: ①manifest 追記は try/except で**保存を絶対に止めない**（graceful degrade を外さない）②meta は prompt_meta を**丸ごと**記録＝将来 checkpoint/LoRA を prompt_meta に足せば自動で台帳へ流れる設計を崩さない（個別キー列挙にしない）③日付フォルダ運用・`_save_approved` の album 分岐・`_bulk_save` 戻り値契約 `{ok_count,fail_count,saved_by_variant,errors,album}` は不変④これは後続の出品ドラフト自動生成/売上フィードバック/在庫ダッシュボード（ロードマップ Phase 2-3）の**土台データ**＝後から遡れないので消さない。真実のソースは base cell5/cell7 → generator 再生成で unified 伝播。Colab/RunPod 実機未検証。
- **[Discord Bridge] Phase 0 信頼#B（外形監視＋`/status`、2026-07-14、`_patch_health_base.py`）を外さない**: `HEARTBEAT_URL`（cell1 optional secret）設定時のみ `_heartbeat_loop`（60秒毎 **outbound** ping・`asyncio.to_thread`）が走り、bot ごと死ぬ（Colab 切断含む）と外部（healthchecks.io 等）が沈黙を検知してスマホ通知する。**守ること**: ①**outbound ping のみ**＝ngrok 無料枠 1 アカ 1 セッション制約に触れない（inbound URL 公開方式に変えない）②完全 opt-in（`HEARTBEAT_URL` 未設定なら無効＝既存挙動不変）③**dead-man's switch なので finally で確実停止**（`globals()['_heartbeat_stop']=True` + `_heartbeat_task.cancel()`）＝graceful 停止後に緑を出し続けない。この finally 停止を外さない ④`_comfy_alive()` は `_get_queue_count()>=0` の薄いラッパ（cell5 の `requests` を流用＝cell7 に新規 import を足さない）⑤`/status` は ComfyUI/キュー/エンジン/レビューURL/heartbeat を ephemeral 表示（`_resolve_engine` は guarded＝base standalone でも動く）。`_ops_notify` は後続の自動再起動通知（信頼#A）で使う。
- **[Discord Bridge] Phase 1 信頼#A（ComfyUI 三層スーパーバイザ＝自動再起動、2026-07-14、`_patch_supervisor_base.py`）を崩さない**: base cell3 の ComfyUI 起動を **`_launch_comfy(force_lowvram=False)`** に関数化（既存 pkill→Popen→ログpump→port待ちの冪等シーケンスをそのまま関数に）。`_comfy_watchdog(loop)`（`_review_watchdog` と同型 daemon thread・**cell7 の bot.start 直前に `_start_comfy_watchdog(asyncio.get_running_loop())` で起動**）が 30 秒毎に ①`comfy_proc.poll()` 死 ②`_get_queue_count()<0`（HTTP 応答不能）③`_comfy_oom_flag`（`_pump` が `CUDA out of memory`/`OutOfMemoryError` を検知）を見て、閾値 2 or OOM で `_launch_comfy` 再起動＋`_ops_notify` 通知。**OOM は `force_lowvram=True` で lowvram 降格**、**指数バックオフ＋1時間 5 回上限で諦め**（GPU 課金暴走防止）。`cell1 ENABLE_COMFY_WATCHDOG=True`（opt-out）。finally で `_comfy_watchdog_stop=True`。**守ること**: ①**generator の cell3 repl アンカー同期が必須**＝`_gen_unified_bridge.py` の cell3 launch repl は関数化で `] + vram_args`→`] + _va`（8スペース字下げ）に変わったのでアンカーを更新済み。base cell3 の launch 構造（`_args` の `--listen 127.0.0.1`/`--port`/`] + _va` の3行）を変えるときは generator repl も同期（不一致で再生成が assert 失敗）。unified はこの repl で `--listen 0.0.0.0 + --enable-cors-header *` を注入する＝再起動時も CORS/tunnel が効く ②`_wait_port` は `globals().get('comfy_proc')` 参照（再起動で proc 差替に追従）＝ローカル束縛に戻さない ③バックオフ/上限（`max_restarts_per_hour=5`）を外さない（無限再起動＝GPU 課金暴走）④watchdog は daemon thread なので `_ops_notify` は `run_coroutine_threadsafe(_fn, loop)` で bot ループに投げる（loop は cell7 起動時に捕捉）⑤日跨ぎ対策＝`_launch_comfy` が起動のたび `output_dir` を再計算（前日フォルダに書き続けるバグ回避）。真実のソース base cell1/3/7 → 再生成で unified。**生成前自己修復（submit 直前の再起動）は未実装＝follow-on**（watchdog が 30 秒以内にカバー）。Colab/RunPod 実機未検証。
- **[Discord Bridge] Phase 0 会話#A（`/panel`＋自動`/help`、2026-07-14、`_patch_panel_help_base.py`）を外さない**: `/help` は `tree.get_commands(guild=_GUILD)` を接頭辞グループ化して**自動生成**（コマンド追加時のヘルプ保守ゼロ・1900字チャンクで ephemeral 送信）。`/panel` はこのチャンネルの現在設定（エンジン/会話モデル/checkpoint/顔LoRA/チューニング上書き/シチュ残/選択枚数）を 1 embed で表示。**守ること**: ①`/panel` の状態アクセサは**全て `globals().get` で guarded**＝unified 専用関数（`_resolve_engine`/`_get_channel_lora`/`_get_krea2_checkpoint`/`_scene_pool_status`）が無い base standalone でも壊れず degrade する。この guard を外さない ②会話エンジン核心（生成ループ/chat_turn/1ターン1生成ガード）に**非接触**（`/panel` は現状**読み取り専用**＝インタラクティブボタン〈エンジン切替/生成/保存〉は後続の別パッチ。ボタン追加時は永続 View `bot.add_view` 再登録＋`session_state` に panel message id を `engine_by_channel` アンカー基準で追加）③`/help` はコマンド数非依存（embed 6000字上限を避けチャンク送信）。**スラッシュ計: base 38 / unified 46**（Phase 0 で `/status /help /panel`、2026-07-14 の実売リサーチで `/market_scan /market_report /market_auto` を base cell7 に追加＝両ノートへ generator 伝播）。真実のソースは base cell7 → 再生成で unified。Colab/RunPod 実機未検証。
- **[Discord Bridge] `_make_yahuoku_wf` を `{A|B|C}` ガチャ構文に戻さない**: 1 枚 1 抽選結果方式を維持しないと `prompt_meta` が記録できず `select_matching` が機能しない。
- **[Discord Bridge] `custom_id` に絶対パスやファイル名を埋め込まない**: 100 文字制約 + 日本語パス URL エンコード問題。`synbai:{action}:{short_id}` 固定形式。
- **[Discord Bridge] 一括削除を単段にしない**: `BulkDeleteConfirmView` 二段階確認必須。
- **[Discord Bridge] `select_matching` の Grok 呼出で画像メタを無制限送信しない**: 100 枚超は警告 + メタを `id/variant/costume 80字/pose 80字` に圧縮して送信。
- **[Discord Bridge] ステータスメッセージ更新を全 toggle ごとに同期 edit しない**: Discord レートリミット対策で `asyncio.create_task` で非ブロッキング edit、edit エラーは warning ログのみ。
- **[Discord Bridge] `bot.add_view(ImageActionView())` に戻さない**: 2026-05-27 に `discord.ui.DynamicItem` パターン（`ToggleButton`）に刷新済み。`bot.add_view` では `sid=''` 時に children なし View が登録されるだけで listener が張れず、再起動後の旧ボタンが silent fail になる（ephemeral も発火しない）。`on_ready` では必ず `bot.add_dynamic_items(ToggleButton)` を使うこと（旧 `InspectButton` はモザイクプレビュー専用で 2026-07-07 に削除）。
- **[Discord Bridge] `ImageActionView` を class に戻さない**: 2026-05-27 以降 `ImageActionView(sid)` は `discord.ui.View` を返す **関数**。クラスに戻すと `DynamicItem` への移行が崩れ、新規メッセージの View 構築でエラーになる。
- **[Discord Bridge 会話モード] `chat_turn` の hop loop で `for call in parsed_calls` 完了後の `if _gen_calls_this_turn >= 1: break` 分岐を削除しない**: 削除すると generate_yahuoku 成功後も hop 2〜5 で Hermes が他ツール（get_queue_count / show_selection 等）を連投し「暴走して止まらない」体感が再発する（2026-05-28 実証）。`extra_system` での text-only 制約だけでは Hermes が従わないことが多いため物理 break が必須。
- **[Discord Bridge 会話モード] `_CHAT_SYSTEM` の【count とプールサイズの判断指針】で「おまかせ系 → costume_pool=5, pose_pool=5」「テーマ固定 + 枚数指定 → costume_pool=1, pose_pool=min(N,5)」「count しか指示無し → 5+5」の既定値を縮小しない**: Grok 時代のテンポ（衣装 5 種 × ポーズ 5 のバラエティ）復元の核（2026-05-28 設計）。小さくすると「おまかせ」で 5 枚とも似たような構図になる。
- **[Discord Bridge 会話モード] `_CHAT_SYSTEM` の【count とプールサイズの判断指針】から「大量生成（count >= 10）時はプールも線形拡大」テーブル（count=10→10+10 / count=30→15+15 / count=50→20+20）を削除しない**: pool=count にせず上限 20 で止めるのは Hermes 出力長による XML 崩れ多発リスクを回避するため（2026-05-28 設計）。
- **[Discord Bridge 会話モード] `_build_hermes_tools_xml` few-shot 例の `costume_pool` / `pose_pool` を 1 要素に減らさない**: 5+5 を明示する模範例として機能。減らすと Hermes が「1 要素で OK なんだ」と学習し判断指針に従わなくなる。count=30 example も同様に 15+15 で維持すること（2026-05-28 設計）。
- **[Discord Bridge 会話モード] `_try_parse_one` の "Extra data" 再帰分割（split-head + split-rest）と list 形式対応を削除しない**: Hermes 4 は長文 pool 出力時に 1 `<tool_call>` 内へ複数 JSON を連結する挙動があり、単純 `json.loads` だと `JSONDecodeError(msg='Extra data')` で生成が空振りする（2026-05-28 実証）。`body[:e.pos]` で先頭を切り出し残りを再帰 parse する分岐と `_register_call` ヘルパーは 5+5 デフォルトを安定運用するための核。
- **[Discord Bridge] `_NL_TOOLS[0].parameters.count.maximum` を 200 未満に戻さない**: 大量生成（100〜200 枚）要望対応（2026-06-18 に 50→200 拡大）。`_execute_tool` の `1 <= count <= 200` 検証・`_CHAT_SYSTEM` の `count は 1〜200`・`_build_hermes_tools_xml` ヘッダの `max count=200 per call` も同期して維持すること。
- **[Discord Bridge] `ToggleButton.callback` の ephemeral followup に追加した「💡 選択後はチャットで…」ヒントブロックを削除しない**: 削除すると「画像選択機能してない」体感が再発する。技術的には選択機能は動作しているが、ユーザーが次アクション（保存/削除）を知らない UX 問題が核（2026-05-28 設計）。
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
- **[Discord Bridge] 日本国内で販売する画像は出品前に外部ツールで必ずモザイク処理する（2026-07-07 にノート内モザイク機能を撤去）**: 刑法175条によりわいせつ部位のモザイク（ガウスぼかし等）が必須。ノート内の自動モザイク（旧 `/bulk_mosaic`・検品パイプラインの自動適用）は 2026-07-07 に完全撤去済み。現在は `/bulk_save` → `approved/` に**無加工のまま**保存し、出品前に手動確認のうえ**外部のモザイクツールで処理**する運用。ノート内にモザイク機能を復活させない（必要になったら独立した外部ツールとして設計する）。
- **[Discord Bridge 検品] 自動検品の reject 基準は衣類破綻（`clothing_only`）の high confidence だけにする（2026-06-08 ユーザー要望で反転）**: `_inspect_one_image` は `defect_type` / `confidence` を読み、`_QA_REJECT_TYPES={'clothing_only'}` かつ `confidence=high` のみ reject。手足欠損・手足クロップ・指破綻・プロポーション破綻（`missing_limb` / `cropped_limb` / `finger_defect` / `proportion_defect`）・Anthropic の分析拒否・API エラー・JSON 抽出失敗・`uncertain`・low/medium confidence は手動（スワイプ）レビューへ回す（良画像を誤って rejected に捨てる事故を防ぐ）。**`_QA_REJECT_TYPES` と `_QA_PROMPT` の reject policy 文（「pass=false ONLY when defect_type is clothing_only AND confidence is high」）は必ず一致させる**。`_QA_ALLOWED_DEFECT_TYPES` には手足・指系の enum 値も残す（Claude のスキーマ出力を弾かないため）。`_QA_PROMPT` 冒頭の「QA 目的・性的内容は対象外」文言も削除しない（拒否率低減のため）。基準を戻す/変える場合は両定数を同時に更新すること。
- **[Discord Bridge 検品] reject は `shutil.move`、approved/selected は `copy2`**: rejected は元の `outputs/{date}/` から物理的に外す（レビュー対象から除外）。approved/selected はコピーで原本を残す。混同しない。
- **[Discord Bridge レビュー] スワイプレビューの token を URL から外さない / 推測可能な固定値にしない**: `_secrets.token_urlsafe` のランダム token が公開トンネル経由のアクセス制御の要。`/r/{token}`・`/img/{sid}` 双方で token 検証する。トンネル URL は公開なので token を弱めると NSFW 画像が第三者に閲覧される。
- **[Discord Bridge レビュー] レビュー用トンネルは ngrok（`pyngrok` + `NGROK_AUTHTOKEN`、`*.ngrok-free.app`）を使う。cloudflared/trycloudflare には戻さない**: trycloudflare anonymous は全バージョンでブラウザ 403（実機検証済み）。localhost.run も無料枠が不安定（URL 失効/未発行・再接続機構なし）だったため 2026-06-05 に ngrok へ移行。`_start_review_tunnel` は起動時 `ngrok.kill()` で旧セッション掃除（無料枠は同時 1 セッション制限）。`NGROK_AUTHTOKEN` 未設定/接続失敗時は `_review_tunnel_url=''` で `_reply_results` 選択ボタンにフォールバック。`REVIEW_PORT` を `COMFY_PORT`(8188) と衝突させない（既定 8189）。
- **[Discord Bridge レビュー] URL 超安定化 = 固定ドメイン + ウォッチドッグ（2026-06-05）**: `NGROK_DOMAIN`（任意）が設定されていれば `_start_review_tunnel` が `ngrok.connect(..., domain=NGROK_DOMAIN)` で**再起動しても同じ URL**。ドメイン接続失敗時はランダムにフォールバック（この分岐を消さない＝タイポ/未予約で起動停止を防ぐ）。`_review_watchdog`（daemon thread、既定 45s 間隔、`get_ngrok_process`/`get_tunnels` で死活監視）が切断時に自動再接続（固定ドメインなら URL 不変で Discord 既存リンクが生き続ける）。**`finally` では `ngrok.kill()` の前に `_review_watchdog_stop = True` を立てる順序を崩さない**（崩すと watchdog が終了処理中に ngrok を蘇生させる）。watchdog は `is_alive()` で多重起動を防止。**Colab セッション自体の 12〜24h 切断は ngrok では解決不能**（真の 24/7 は RunPod/VPS 等の常時起動ホスト移行が将来の選択肢）。
- **[Discord Bridge レビュー] ngrok 無料枠の警告ページ対策（SPA fetch の `ngrok-skip-browser-warning` ヘッダ）を外さない**: 外すと `/queue` `/verdict` `/finalize` が警告 HTML を受け取り JSON パースが壊れる。ブラウザのページ初回アクセスは「Visit Site」を 1 回タップ（cookie 後は `<img>` も素通り）。
- **[Discord Bridge レビュー] 複数ノート同時運用は ngrok アカウントを Google アカウントごとに分ける（2026-06-12）**: ngrok 無料枠は **1 アカウント＝同時 1 セッション**。同じ `NGROK_AUTHTOKEN`（＋同じ `NGROK_DOMAIN`）を 2 つのノートで使い回すと後発側が `ERR_NGROK_334`（endpoint already online）で弾かれ、選択ボタン投稿にフォールバックする。複数同時運用するなら各 Colab（Google アカウント）の Secrets に**別々の ngrok 無料アカウントのトークン**を入れ、`NGROK_DOMAIN` は各自別か空（＝ランダム URL）にする（同一ドメインを共有しない）。`_start_review_tunnel` の except は `ERR_NGROK_334`/session-limit を検知して原因と対処を明示し、固定ドメインが取れなければランダム URL で継続する（この検知メッセージとランダムフォールバックを消さない）。1 アカウントのまま複数同時にしたい場合は ngrok 有料プランが必要。`ngrok.kill()` はローカル VM のプロセスしか掃除できず、別セッション（別 VM/旧 Colab）のリモート endpoint は掃除できない点に注意。
- **[Discord Bridge レビュー] 画像は `_review_thumb` でローカル `/content/review_cache/` の JPEG（長辺 1080px）に変換して配信する**: Drive FUSE 上の生 PNG（1〜4MB）を直接配信すると遅い。`_h_img` の `Cache-Control: max-age=3600`（sid 単位で不変）と SPA の 3 枚先読みも維持。
- **[Discord Bridge 検品] 文字列キーワード方式へ戻さない**: `_QA_REJECT_KW` のような issues 文字列一致ではなく、Claude に `defect_type` と `confidence` を返させる。衣類破綻は `clothing_only`（high confidence で reject 対象）、手足・指・プロポーション破綻や怪しいものは `uncertain` / low/medium confidence 等として pass。必要なら後段のスワイプレビューで人間が判断する。
- **[Discord Bridge レビュー] `/finalize` は background task（`_finalize_review_safe`）で実行する**: `_h_finalize` で `await _finalize_review` を直接待つと、合格多数枚（最大 50）の保存＋出品タイトル生成でトンネル/ブラウザのリクエストタイムアウトを超え SPA がエラー表示になる。`sess['finalizing']` ガード + `asyncio.create_task` で即応答し、完了は Discord サマリで通知する設計を維持。
- **[Discord Bridge レビュー] スワイプ SPA の `<img onerror=imgErr(this)>` を外さない**: 画像 404 時にプレースホルダ表示でレビューが詰まらないようにするフォールバック。
- **[Discord Bridge レビュー] レビュー Web サーバは bot と同一イベントループで `await bot.start()` 直前に起動する**: aiohttp `TCPSite` を別スレッド/別プロセスにしない（`_review_sessions`・`_pending_images` を直接共有する設計が壊れる）。finally の `_review_cf_proc` kill と `_review_runner.cleanup()` を削除しない。
- **[Discord Bridge レビュー] レビューセッション・トンネル URL は揮発（Drive 永続化しない）**: bot 再起動で旧 URL は失効し、`/r/{token}` は SPA が「セッション失効」を表示する。`_review_sessions` / `_review_tunnel_url` はランタイムオブジェクト（ngrok プロセス/token）を含むため `session_state.json` の保存対象外。
- **[Discord Bridge レビュー] スワイプ SPA (`_REVIEW_HTML`) は外部 CDN 非依存の自己完結 HTML を維持する**: Colab→スマホ間でブロックされない素の touch/pointer 実装。外部スクリプト/CSS への依存を足さない。`__TOKEN__` プレースホルダ置換方式（`_REVIEW_HTML.replace('__TOKEN__', token)`）を壊さない。
- **[Discord Bridge 検品] 生成完了後の投稿は必ず `_post_generation_pipeline` を経由する**: `_execute_tool` の generate_yahuoku と `/ref` は `_reply_results` を直接呼ばず `_post_generation_pipeline` に通す（検品→レビュー or フォールバックの単一チョークポイント）。新しい生成経路を足す場合も同様にパイプライン経由にする。Vision 検品は生成毎回 haiku 課金（1 枚 $0.002〜0.004、50 枚 ~$0.2）。不要なら `ENABLE_AUTO_QA=False`。
- **コード・設定・ワークフローを変更したら必ず CLAUDE.md を同時更新する**: 「実装する際は CLAUDE.md も同時に更新する」はすべての変更に適用される。セル構造・ノード構成・CUSTOM_NODES・既知の制約・してはいけないことなど、変更内容に応じた節を追記・修正する。
- **変更・修正・追加するたびに全体のエラー/バグを検査し予想される現象を考えてから実施する**: 単発の変更でも (1) 影響範囲の洗い出し、(2) edge case（特殊文字・アポストロフィ・改行・空文字列・Unicode 等）の予想、(3) 既存セル/スクリプトとの相互作用、(4) Colab 実行時の挙動、(5) 同期対象ファイル間の整合性、を必ず確認する。例: `YAHUOKU2_WORKFLOW` を更新する際は「wildcard_text に Python 文字列を壊す文字が含まれていないか」「yahuoku2.json と setup.ipynb 埋め込みの両方で同じ JSON か」「セル4 の他のセクションを破壊していないか」を毎回チェックする。対症療法的な部分修正で先に進めず、根本原因を追って恒久対策を入れる。
- **[Discord Bridge セッション永続化] `_mark_session_dirty()` 呼び出し（計 14 箇所）を削除しない（2026-06-21）**: 状態変更を行うミューテーション関数（`_register_image` / `_toggle_selection` / `_set_tuning` / `chat_turn` 完了 / cell7 のスラッシュコマンドハンドラ 7 個）の直後にある `_mark_session_dirty()` を消すと、その変更が Drive に保存されずランタイム切断時に失われる。新しいミューテーション関数を追加した場合も `_mark_session_dirty()` を呼ぶこと。
- **[Discord Bridge セッション永続化] `finally` ブロックの `_save_session_state_sync()` 同期保存を削除しない**: bot 終了時（Stop ボタン / Colab 切断 / 例外）の最終保存。これが無いと最後の 10 秒間のデバウンス未書き込み分が消える。`_session_saver_task.cancel()` → `_save_session_state_sync()` の順序を崩さない（cancel しないと saver がキャンセル済みファイルを上書きする可能性）。
- **[Discord Bridge セッション永続化] `_save_session_state_sync` の原子書き込み（`.tmp` → `os.replace`）を `open(path, 'w')` 直書きに戻さない**: 書き込み中のクラッシュで JSON が壊れる。`os.replace` は Linux/Colab でアトミック（途中状態が見えない）。
- **[Discord Bridge セッション永続化] `_load_session_state` のバリデーション（ファイル存在チェック / `AVAILABLE_CKPTS` 照合 / `_TUNE_RANGE` キー検証）を外さない**: 前セッションで存在したモデルや画像が削除されている場合にバリデーション無しで復元すると `/prompt` 400 や `FileNotFoundError` になる。破損 JSON の `.corrupt` リネームも外さない（無限エラーループ防止）。
- **[Discord Bridge セッション永続化] `_session_saver_loop` の 10 秒デバウンスを 1 秒未満に縮めない**: Drive FUSE 書き込みは 0.5〜2 秒かかる。高頻度書き込みは Drive I/O を圧迫して生成速度に影響する。逆に 60 秒以上に延ばすと切断時のデータ損失が大きくなる。
- **[Discord Bridge セッション永続化] `session_state.json` に `_review_sessions` / `_img_desc_cache` / `_recent_image_by_channel` / ランタイムオブジェクト（YOLO モデル / LLM クライアント / サブエージェント）を保存しない**: これらはシリアライズ不可能（バイト列・プロセスハンドル・asyncio オブジェクト）または ngrok URL/token がセッション跨ぎで無効になるため。

---

- **[Hybrid Video] UI graph conversion is mandatory**: TenStrip Custom-Audio-Music-Video is a UI workflow. Do not submit it directly to `/prompt`; patch node IDs first, convert through `/workflow/convert`, then submit the API dict.
- **[Hybrid Video] Bridge cell 2 must restore the UI workflow Drive-first**: keep Drive-first copy from `workflows/synbai_hybrid_wan_ltx_single_graph.json` to local `ComfyUI/user/default/workflows/`; if Drive copy is absent, seed it from local bundle or TenStrip initial workflow. This preserves user-tuned workflows across Colab sessions.
- **[Hybrid Video] Keep the single-graph architecture; do not split back into two jobs**: the active path is `generate_hybrid_video() → _run_single_graph_hybrid()` with Wan 2.2 nodes injected into the LTX graph. `_run_wan_guide()` / `_run_ltx_audio()` remain as defined-but-unused legacy helpers — do not re-route generation through them without explicit instruction.
- **[Hybrid Video] Do not rename or revert the workflow file**: the canonical name is `synbai_hybrid_wan_ltx_single_graph.json`. The old `synbai_hybrid_10eros_custom_audio.json` name is retired; do not reintroduce it (Drive restore, archive, and UI-open all reference the single-graph name).
- **[Hybrid Video] Do not break the link-1598 rewire contract**: setup bakes link 1598 sourced from `SYNBAI Wan Guide Decode` (validated with `require_wan_link=True`). Runtime re-points it per request: `wan_strength > 0` → Wan decode, `wan_strength <= 0` → original source `663`. `_validate_runtime_single_graph_ui(..., require_wan_link = wan_strength > 0)` must stay consistent with this switch.
- **[Hybrid Video] Do not disable or weaken the single-graph preflights**: `_validate_setup_single_graph_workflow` (setup), and `_preflight_local_model_files` / `_preflight_vram_hint` / `_validate_runtime_single_graph_ui` / `_preflight_api_node_types` (runtime) catch missing models/nodes/links before submission. If TenStrip changes node/link IDs, fix the hardcoded IDs rather than removing the checks.
- **[Hybrid Video] OmniNFT LoRA stays in the LTX chain by default**: `OMNINFT_LORA_ENABLED=True`, comfy name `ltx23/LTX-2.3-OmniNFT-RL-Lora_bf16.safetensors`, strength `0.65`. Keep `OMNINFT_LORA_*` identical between setup cell 1 and bridge cell 1; setup MODELS must declare it so it is cached to Drive.
- **[Hybrid Video] Conversational LLM default is `nousresearch/hermes-4-405b`**: set via `VIDEO_LLM_MODEL = _get_secret_optional("VIDEO_LLM_MODEL", "nousresearch/hermes-4-405b")`. Hermes 4 はフルアダルト explicit のステアリングが実証済み（qwen/OpenAI/Anthropic 系は refusal リスク）。検閲の強いモデルに既定を戻さない。上書きは `VIDEO_LLM_MODEL` secret のみ。OpenRouter は `tools` パラメータ非対応なので必ずネイティブ `<tool_call>` XML を使う（`chat_turn_v` に `tools=` を足さない）。
- **[Hybrid Video] Bridge cell 4 is the only automatic workflow-save action**: after editing in ComfyUI, run `sync_hybrid_workflow_to_drive()` via cell 4. Do not add Discord `/ui` or auto-save-on-bot-start behavior unless explicitly requested; auto-saving unfinished UI edits can overwrite the known-good Drive workflow.
- **[Hybrid Video] Dependency checks are strict before generation**: bridge cell 2 updates ComfyUI core and existing custom-node repos, clones missing required custom nodes, fails on required dependency install errors, pins `kornia==0.6.12` for LTXVideo compatibility, patches the local UI workflow to lightweight Q5/FP4/placeholder assets, rejects lingering legacy LTX loader nodes, validates enabled model files under ComfyUI models folders, validates that `ComfyUI-LTXVideo` contains and can import required LTX 2.3 node classes, and downloads missing enabled models into Drive cache. Bridge cell 3 validates `/object_info` and `/workflow/convert` using converted API `class_type` values, not raw UI decoration nodes and includes relevant ComfyUI log lines when node registration is missing.
- **[Hybrid Video] 品質プロファイル `QUALITY_PROFILE`（2026-06-08）**: `"a100"`（既定）= LTX **Q8_0**(22.8GB, bf16 相当) + gemma **fp8**(13.2GB)、`"l4"` = Q5+fp4。`DEFAULT_LTX_QUANT` / `GEMMA_ENCODER_FILE` がプロファイルから導出され、cell-2 patch・cell-5 runtime patch・`/hybrid` 既定・chat coerce が全てこれを参照する。**bf16 にしない**（22B bf16 ~42GB は A100 40GB に入らない）。gemma fp8 のファイル名は `gemma_3_12B_it_fp8_scaled.safetensors`（`e4m3fn` 無し）— cell-2 の `forbidden` リスト（e4m3fn 付き名）に該当しないので UI patch 検証を通る。e4m3fn 付き fp8 名を `GEMMA_ENCODER_FILE` にしない（forbidden で弾かれる）。`QUALITY_PROFILE` と q8/q5/fp8/fp4 の MODELS `enabled` 条件を setup cell 1 と bridge cell 1 で必ず一致させる。
- **[Hybrid Video] GPU チェックは VRAM ベース**: cell 2 は `nvidia-smi` の memory.total で判定（≥39GB=A100 ◎ / ≥22GB=L4 最低・OOM 注意 / <22GB=OOM 警告）。「L4 でない＝警告」の旧ロジックに戻さない（A100 が上位なのに警告が出て誤解を招く）。`--highvram` は付けない（単一グラフ全モデル常駐 ~42GB で A100 40GB を超え逆に OOM。ComfyUI 既定の順次 VRAM 管理が最適）。
- **[Hybrid Video] `ltx_quant` の既定は全経路で `DEFAULT_LTX_QUANT`（`"q5"` ハードコードに戻さない）**: `_generate_and_reply`（cell6）・`generate_hybrid_video`（cell5）の引数既定、`_coerce_chat_gen_args` の無効時フォールバック、cell5 の `(ltx_quant or DEFAULT_LTX_QUANT)` 全てを `DEFAULT_LTX_QUANT` に統一済み（2026-06-08 監査修正）。`"q5"` 既定に戻すと `/free` `/ref` が A100 プロファイルでも q5 で生成してしまう。`VIDEO_TUNING_SPEC['face_lora_strength']` の上限は `generate_hybrid_video` の clamp と揃えて `1.2`（`1.5` に広げない）。
- **[Hybrid Video] Drive and bundle are separate from Video Studio**: use `synbai/video_hybrid/`, `video_hybrid_bundle.tar.zst`, and `/content/synbai_video_hybrid/ComfyUI`.
- **[Hybrid Video] Port 8188 is exclusive**: do not run Z-Image, HiDream, Video Studio, and Hybrid Video bridges at the same time.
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
- **[Hakase Bridge] `synbai_discord_bridge_ltx_hakase.ipynb` はノート直編集せず `_gen_hakase_bridge.py` を編集して再生成する**: 末尾に `compile(..., PyCF_ALLOW_TOP_LEVEL_AWAIT)`+`json.load` 検証あり（top-level `await bot.start()` のため compile フラグ必須）。setup と bridge の cell1 共有設定（`PROJECT_DIR`/`BUNDLE_NAME`/`MODELS`/`VLM_MODELS`/`WAN_NSFW_REMIX`/`VLM_CHAT_HANDLER`/`AUDIO_PASSTHROUGH`/`SUPPRESS_SUBTITLES`/`INSTALL_VLM`）を必ず一致させる（不一致だと bundle/モデルパス/パッチがズレる）。
- **[Hakase Bridge] converter ノード `comfyui-workflow-to-api-converter-endpoint` と `/prompt` ガードを外さない**: UI→API 変換（`/workflow/convert`）に必須。`_repair_and_assert_api`（dangling張替え `_resolve_executable_source` / GLSL迂回 / scheduler矯正 / completeness は warning のみ・subgraph `:` 除外）と `_submit_api_prompt` の 400 ボディ surface、`dry_run_hakase()` は hybrid で実証済みの多層防御。E-2 完整性検査を raise に戻さない。converter が subgraph/virtual ノードを落としても `/prompt` を通すための安全網。
- **[Hakase Bridge] 注入点・生成シグネチャを変えない**: 画像=`LoadImage`(837)/音声=`LoadAudio`(779)/意図=`ttN text`(7860,7910)。`generate_hakase_video(image_path, audio_path, prompt, duration_sec, resolution, seed, tuning)`。会話は日本語意図を 7860/7910 に注入し WF 内 VLM(Qwen3.6) が英訳・英プロンプト化（容姿は入力画像準拠）。bridge の Hermes は会話制御、WF の VLM は image→prompt で役割分離（共存）。
- **[Hakase Bridge] 品質WFパッチ `_patch_hakase_ui` を setup と乖離させない**: NSFW Wan/chat_handler/音声passthrough(8094/8199→779)/字幕抑制(neg840+VLM override) は setup cell4 と同実装。`AUDIO_PASSTHROUGH`/`SUPPRESS_SUBTITLES` 既定 True。音声 passthrough の link 手術（旧link除去+`last_link_id`整合、top-level dangling 0）を崩さない。
- **[Hakase Bridge] フルアダルト会話の鉄則を hybrid/画像 bridge と同じく維持**: `_HAKASE_SYSTEM` の explicit 許可・1ターン1生成ガード（`_gen_calls>=1` で break）・`_prune_history` 孤立tool除去・`_parse_tool_calls` Extra-data 再帰・`max_tokens=8192`/`temperature=0.7`・`media_inj`（添付キャッシュ実測注入）・`on_message` 4ガード を外さない。既定 Hermes、`/model grok` でチャンネル別切替（XAI 未設定で hermes fallback）。`tools=` パラメータを足さない（XML `<tool_call>` 共用）。
- **[Hakase Bridge] `start_new_session=True` + `--output-directory OUTPUT_BASE` を外さない**: bot セル Stop で ComfyUI を道連れにしない / 生成物を Drive `outputs/{date}/` に永続。8188 ポート排他。
- **[Hakase Bridge] 博士WFを極力いじらない方針を守る（2026-06-11）**: bridge の WF パッチは「入力注入(837/779)・chat_handler・字幕根治(8054→8071 cut)・口パク根治(AUDIO_PASSTHROUGH=False)・任意の VLM_BYPASS/NSFW flag」のみ。これ以外の構造改変を足さない。AUDIO_PASSTHROUGH を既定 True に戻さない（口パクを壊す＝過去の私の改変が原因）。
- **[Hakase Bridge] 字幕根治は `8054→8071` link 1本切断のみ（`SUPPRESS_SUBTITLES`）**: `_patch_hakase_ui`/setup が `8071` の `string2` 入力 link(8054由来)を切る。VLM・音声・口パク(779→7960)を触らない。neg+VLM override 方式に戻さない（prompt 実体に台詞が入るため効かない）。top-level dangling 0 を維持（ローカル実WF検証済み）。
- **[Hakase Bridge] VLM bypass 高速化（`VLM_BYPASS` 既定 True）の対象・分岐を変えない**: mute `_VLM_MUTE_IDS=[7863,7909,7908,7862,7912]`・英プロンプト注入先 `_PROMPT_INJECT_NODES=[842,7927]`。`_patch_hakase_ui(prompt_en=, session_id=)` で 842/7927 の text link 切断+widget 注入。`_inject_inputs` の 7860/7910 意図注入は `VLM_BYPASS=False` 時のみ。fast=英プロンプト/非fast=日本語意図の分岐を崩さない。画像認識は `chat_turn` の `img_desc_inj`（Claude Vision、`_img_desc_cache` path 単位）で維持。**fast/native どちらでも字幕なし・口パク合うを保つ**（fast=7912 mute / native=8054→8071 cut）。`VLM_BYPASS=False`(博士ネイティブ・~16分)に戻せることを保つ。`LoadAudio 779`/`LTXVReferenceAudio 7960`（声コピー本体）は mute しない。
- **[Hakase Bridge] 音声プリセット（`AUTO_AUDIO_PRESET`）の動作を崩さない**: `_pick_preset_audio` の ffmpeg loop/trim(`-stream_loop -1 -t {dur}`)を外さない（長さ不一致で口パク/動画長ズレ）。**audio 添付はプリセットより優先**（ユーザー台詞を尊重）。空フォルダ+音声未添付は raise（無音で口が動かない動画を黙って出さない）。`_AUDIO_EXTS` は cell6(set)を共用＝`_pick_preset_audio` の endswith は `tuple(_AUDIO_EXTS)` にする（set を endswith に渡すと TypeError）。`/hakase` の `audio` は optional・chat は画像のみで生成可。VHS filename_prefix は `_patch_hakase_ui(session_id=)` で `hakase/{session}/main` に（API 経由の %date% 未展開回避）。
- **[Hybrid Video] Discord channel secret fallback**: bridge cell 1 reads `DISCORD_CHANNEL_ID` first, then falls back to `DISCORD_CHANNEL_IDS`. `DISCORD_CHANNEL_IDS` may be comma-separated; `_channel_ok` and `_message_channel_ok` must check membership in `DISCORD_CHANNEL_IDS`, while `DISCORD_CHANNEL_ID` remains the first ID for compatibility.
- **[Hybrid Video] Exact X workflow is still unconfirmed**: screenshots show the direction (Wan2.2 + LTX2.3-10Eros + 10S nodes), but not a complete node graph. Current implementation is a reproducible public-workflow-based validation stack.
- **[Hybrid Video] Face LoRA support is LTX-only for now**: `/hybrid face_lora=...` expects an LTX2.3-compatible `.safetensors` under `MODELS_CACHE/loras/ltx23/face/` and inserts it after the existing LTX LoRA chain. Wan2.2 guide generation remains non-LoRA until a compatible graph is confirmed.
- **[Hybrid Video] Identity locking defaults**: use `face_lora_strength=0.65` initially. For strongest face retention, set `identity_source='original'` and `wan_strength=0.0`; if using `identity_source='wan_frame'`, keep `wan_strength` around `0.0-0.4` and expect more identity drift.
- **[Hybrid Video] ComfyUI debug URL is cell-output only**: `ENABLE_TUNNEL=True` starts localhost.run in bridge cell 3 and prints `ComfyUI debug URL: https://*.lhr.life`. Do not add Discord `/ui` or automatic Discord URL posting unless explicitly requested.
- **[Hybrid Video] localhost.run URL extraction stays strict**: keep the URL regex limited to `https://[a-z0-9-]+\.lhr\.life`, strip ANSI escape codes, and keep `--enable-cors-header "*"`; broader localhost.run URL matching can capture non-ComfyUI banner links.
- **[Hybrid Video] Natural chat never replaces `/hybrid`**: keep slash-command operation as the deterministic fallback. `OPENROUTER_API_KEY` を空にすると会話は無効化され `/hybrid` 等のスラッシュは動き続ける（graceful degrade）。`ANTHROPIC_API_KEY` 未設定でも Claude 4 機能だけ無効化され生成自体は継続する。どちらも hard-raise にしない。
- **[Hybrid Video] フルアダルト会話 + Claude 補助 + 3 層チューニングは画像 bridge から移植済み（2026-06-08）**: `_VIDEO_SYSTEM` の【コンテンツポリシー】explicit 許可ブロックを削除しない／non-explicit 制約に戻さない。`chat_turn_v` の 1 ターン 1 生成ガード（`_gen_calls >= 1` で `break`）・`_prune_history_v` の孤立 tool_result 一掃・`_parse_video_tool_calls` の `Extra data` 再帰分割・`max_tokens=8192`/`temperature=0.7` を外さない。`on_message` 4 ガード（bot自身・チャンネルID・`/`始まり・空文字）と `message.author.bot` 判定を維持。
- **[Hybrid Video] 数値ノブのハードコード戻し禁止**: `_configure_single_graph_wan`（Wan サンプラー widgets）と `_patch_10eros_ui`（node 517/518/643 LoRA 強度・OmniNFT・node 542/600 fps・node 597 crf）は `_merge_tuning(tuning)` 由来の値を使う。`tuning` 引数は `generate_hybrid_video → _run_single_graph_hybrid → _patch_single_graph_ui → _patch_10eros_ui/_configure_single_graph_wan` の順に伝播させる（どこか 1 段でも欠かすとチューニングが効かない）。`VIDEO_TUNING_SPEC` の型・範囲検証を経ずに `_video_tuning_by_channel` に書かない。
- **[Hybrid Video] 生成後 Vision QA は通知のみ（自動 reject/退避しない）**: 動画は重く再生成コストが高いため、`_inspect_video_frame` が high-confidence の対象破綻を検出しても Discord に警告するだけ。画像 bridge のスワイプレビュー Web サーバ・approved 振り分けは動画 bridge には入れない（重い・別工程。出品前モザイクは外部ツールで手動）。`ENABLE_VIDEO_QA=False` で無効化可。
- **[Hybrid Video] `/learn` `/distill` の Drive ファイルは動画専用名**: `video_learned_examples.json` / `video_distilled_knowledge.json`（画像 bridge の `learned_examples.json` / `distilled_knowledge.json` と別ファイル）。`_video_good_examples` は揮発バッファ + Drive 永続化（直近 50 件ローテート）。
- **[Hybrid Video] Claude 4 機能は `claude-haiku-4-5-20251001` + `asyncio.to_thread`**: `video_refine_prompt`（refusal/エラー時は原文フォールバック）・`analyze_reference_image_video`・`_inspect_video_frame`・`distill_video_examples`。同期 SDK なので必ず `to_thread` 経由。`refusal` stop_reason は原文/pass にフォールバックして生成を止めない。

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

### 統合 Discord Bridge（Z-Image Turbo × Krea2 Turbo）

`synbai_discord_bridge_unified.ipynb` / `synbai_discord_bridge_unified_setup.ipynb` は、Z-Image bridge と Krea2 Turbo を **1 本の ComfyUI（8188）** に統合し、**チャンネル別に `/engine` で切替**できるノート。既存の `synbai_discord_bridge.ipynb`（Z-Image standalone）と `synbai_discord_bridge_hidream.ipynb`（HiDream standalone、ロールバック用）は温存。

| 項目 | 設計 |
|---|---|
| 生成方式 | **ジェネレータ `_gen_unified_bridge.py` / `_gen_unified_bridge_setup.py` が真実のソース**（`_gen_yahuoku3.py` 方式）。ノート直編集しない。Z-Image bridge をベースに Krea2 エンジンを `_krea2` サフィックスで注入する文字列変換。 |
| アーキ | **ルーティング方式**：91KB の `chat_turn`（Z-Image）と `chat_turn_krea2` を**両方温存**し、`on_message` で `_resolve_engine(channel_id)` により振り分け。会話エンジンを 1 本にマージしない（バグ最小）。 |
| エンジン状態 | `_engine_by_channel`（揮発）+ `_resolve_engine` + `/engine z_image\|krea2`。切替時にそのチャンネルの会話履歴 (`_get_history` / `_get_history_krea2`) を clear。 |
| 顔 LoRA | Z-Image は `generate_yahuoku → _make_yahuoku_wf(face_lora=) → _inject_trigger(face_trigger=)` に配線（file 差替＋trigger 同期、`zitpussy,`/`anus,` は常に維持）。Krea2 は ZIT（Lumina2）LoRA 非互換のため Krea2 専用 LoRA のみ使用可（`LoraLoaderModelOnly` 直列連結、品質系 3 本常時 ON + NSFW 系 2 本条件付き）。 |
| Krea2 エンジン注入 | Krea2 の WF 構築（`_build_krea2_wf()`）/ 生成（`generate_krea2_discord()`）/ 会話（`chat_turn_krea2` / `_NL_TOOLS_KREA2` / `_CHAT_SYSTEM_KREA2`）/ learn・distill を 1 セルに注入。bot/tree/on_message/on_ready/bot.start は注入しない（Z-Image 側に一本化）。衝突は `_submit_workflow_krea2` / `_drive_share_link_krea2` / learn・distill 系 `_krea2` 等にリネーム。 |
| スラッシュ | Z-Image 側（38 個・Phase 0 の `/status /help /panel` + 実売リサーチ `/market_scan /market_report /market_auto` 含む）+ 移設 Krea2 2 個（`/generate /free`）+ 新規 `/engine /lora /lora_list` + シチュ・ストック 3 個（`/scenes /scenes_add /scenes_reset`）= **計 46**（名前重複なし。連載 `/chara /vol` は 2026-07-14 撤去）。`/queue /cancel /learn /distill /ref` は Z-Image 側を共用。自動学習 5 個（`/learn_show /distill_visual /research /research_show /agents`）は Z-Image 側から継承。 |
| **連載（キャラIP）モード** | **2026-07-14 に撤去**（`CHARACTER_PROFILES` / `/chara` / `/vol` / `_chara_inject`（プロフィール注入）/ Vol 連載体裁 / 出品タイトルフォルダ / session 永続化 を削除）。選択保存は日付フォルダ `approved/{date}/{variant}/` に固定（`ENABLE_AUTO_TITLE=False`）。きら本人の生成は顔 LoRA `/lora kira-krea2-face` で継続可能（`LORA_TRIGGERS` は残す）。詳細は「してはいけないこと」の 2026-07-14 エントリ参照。 |
| Drive/bundle/パス | `synbai/unified_bridge/` / `unified_bridge_bundle.tar.zst` / `/content/synbai_unified/ComfyUI`（既存名・既存 ComfyUI と非共有）。モデルは Z-Image+Krea2 を 1 つの models tree に（VAE は別: Z-Image=`ae.safetensors`、Krea2=`qwen_image_vae.safetensors`）。 |
| commit | **`COMFYUI_COMMIT="HEAD"` + テストゲート**。実機 L4 で yahuoku WF と Krea2 WF の両方が成功する commit を確認後にハッシュへピン。`873de5f`/`f8acd9c40` 不可。 |
| 既知の未完（フォローオン） | ~~① Krea2 顔 LoRA~~ **完了→固定解除**: `kira-krea2-face.safetensors` は `/lora` 手動選択のみ（`_KREA2_DEFAULT_FACE_LORA` 削除済み、2026-06-28）。② 顔 LoRA のチャット(NL)選択 `set_face_lora` ツールは未追加（`/lora` スラッシュでカバー）。③ `ConditioningKrea2Rebalance`（12 タイムステップ重み）の最適パラメータは実機チューニング待ち。④ `SeedVarianceEnhancerKrea2Turbo`（switchover=25%、CFG=1 環境の多様性確保）の最適値は実機チューニング待ち。~~⑤ FaceDetailer~~ **2026-07-04 に復活**（ユーザー指示で 06-28 の削除を撤回）: `_build_krea2_wf` 後処理チェーンに再導入、既定 ON、`krea2_fd_denoise` 既定 0.5（Krea2 は 0.4-0.8 が良い実測）、face_yolov8m.pt 実在ゲート付き。**⑧ Wan2.1 VAE 精細化（2026-07-04 新規）**: 髪質感対策、既定 OFF トグル `krea2_hair_vae`、要 setup 再実行、配線実機検証待ち。~~⑥ `_CHAT_SYSTEM_KREA2` がアダルト最適化未対応~~ **完了**: フルアダルトシステムプロンプト + 10 ツール + dispatch ハンドラ + few-shot 5 件搭載（2026-06-28 会話エンジン改善）。~~⑦ v2.0 参考WF反映~~ **完了**: steps 8→12（`/tune krea2_steps`）、解像度 1024×1536、negative prompt `_KREA2_NEGATIVE` 導入（2026-06-28）。 |
| 検証 | 生成後に各 code cell を `compile(..., PyCF_ALLOW_TOP_LEVEL_AWAIT)` + pyflakes + スラッシュ名重複ゼロ + bot/on_message 単一を確認。**実機 runtime 検証は未実施**（Colab L4 で両エンジン生成→`/engine` 切替）。 |

してはいけないこと:
- **[Discord Bridge 画像分析] Vision-in-chat の注入チェーンを外さない（2026-06-17）**: `on_message` の画像キャプチャ（`_recent_image_by_channel`）・`chat_turn` の `+ _img_desc_inj`（Krea2 は `+ _img_desc_inj_krea2`）・`analyze_image_for_prompt` を削らない。会話エンジンはテキスト専用＝画像を直接渡せないため、Sonnet Vision の抽出を system 注入する以外に画像認識の手段がない。`_img_desc_cache`（hash キャッシュ）は再課金防止＝per-turn で消さない。`on_message` の「画像のみ投稿を破棄しない（既定文で渡す）」緩和を旧 `if not content.strip(): return` に戻さない。
- **[Discord Bridge 画像分析] `_VISION_MODEL`（Opus 4.8、2026-07-02 昇格）は構図抽出＋/ref のみ。QA/refine/distill を昇格しない（2026-06-17/07-02）**: `_inspect_one_image`（生成毎に最大50枚走る QA）・`claude_refine_*`・`distill_*` は `claude-haiku-4-5-20251001` 据え置き＝コスト。base の `analyze_reference_image` を Haiku ハードコードに戻さない（2026-07-02 に `_VISION_MODEL` 化済み）。
- **[Discord Bridge 画像分析] Vision 精度改修（2026-07-02）を巻き戻さない**: ①chat_turn/chat_turn_krea2 の **populate-on-miss 配線**（キャッシュミス時に `analyze_image_for_prompt` を実行して `_img_desc_cache` に書き込む）を外さない — これが無いとキャッシュは読み専用＝画像分析がデッドコードに戻り、会話 LLM に画像情報が渡らなくなる（2026-07-02 に発見した実バグ）。②`_IMG_ANALYSIS_SCHEMA_PROMPT` の **prompt_en**（再現用英語プロンプト草稿）キーと、注入文の「prompt_en を土台に被写体・衣装だけ差し替え」指示を削らない（会話 LLM の希釈防止の核）。③**`_analyze_image_via_grok` フォールバック**を外さない — Claude が NSFW 参考画像を拒否したとき Grok Vision（grok-4）が唯一の解析経路。ゲートは `ANTHROPIC_API_KEY or XAI_API_KEY`（ANTHROPIC 単独条件に戻さない）。④`/ref` の krea2 エンジン分岐（`_resolve_engine`→`generate_krea2_discord`→`_post_generation_pipeline`）を Z-Image 固定に戻さない。⑤分析中/失敗の channel.send 通知を外さない（無言だと「読めていないのに読めたふり」体感が再発）。
- **[Discord Bridge] フォトリアル画質固定 `_PHOTOREAL_CLAUSE` を外さない（2026-06-17）**: `_make_yahuoku_wf` の `_JAPANESE_ANCHOR` 直後（`_inject_trigger` 前）注入と、Krea2 `generate_krea2_discord` のプロンプト前半に前置を削らない。`PROMPT_TUNING['photoreal']=1` 既定 ON（実質固定）/`_TUNE_RANGE['photoreal']=(0,1)`/`/tune photoreal 0` で off。`_REALISM_SKIN_CLAUSE`（肌）と統合・二重化しない（役割分離）。`_strip_skin_tokens` に通さない（Python 直書き定数）。standalone HiDream（`synbai_discord_bridge_hidream.ipynb`＝ロールバック用）は不変で、`_VISION_MODEL`/`_PHOTOREAL_CLAUSE` を持たない（unified は Z cell1/cell4 のグローバルを共用）。
- **[Discord Bridge] `on_message` の chat_turn 呼び出しは `_text`（generator アンカーと同期）（2026-06-17）**: base が `await chat_turn(_text, message.channel, message.channel.id)`、`_gen_unified_bridge.py` の routing repl_once アンカーも `_text` 基準。base on_message を変える際は generator アンカーも同期しないと `repl_once` が assert 失敗する。
- **[Unified Bridge] ノート直編集せず `_gen_unified_bridge.py` / `_gen_unified_bridge_setup.py` を編集して再生成する**: 末尾の `compile(..., PyCF_ALLOW_TOP_LEVEL_AWAIT)`+`json.load` 検証（IPython マジック `!`/`%` は検証時 `pass` 読み替え、top-level `await bot.start()` のため flag 必須）が通ることを確認。setup と bridge の cell1 共有設定（`DRIVE_KIND`/`PROJECT_DIR`/`COMFY_DIR`/`BUNDLE_NAME`）を必ず一致させる。
- **[Unified Bridge] ルーティング方式を「単一 chat_turn にマージ」へ作り替えない**: `chat_turn`（Z-Image）と `chat_turn_krea2`（Krea2）は別物として温存し `on_message` で `_resolve_engine` 振り分け。マージすると 91KB の実績エンジンを壊すリスク。`_engine_by_channel`/`_resolve_engine` を単一固定に戻さない。
- **[Unified Bridge] Krea2 注入の `_krea2` リネームを崩さない / bot 部を二重注入しない**: Krea2 セルの `_ch_ok` 以降（intents/bot/tree/on_message/on_ready/bot.start）は注入しない（Z-Image 側に一本化）。`_submit_workflow`→`_submit_workflow_krea2` 等の衝突リネーム一覧（`_gen_unified_bridge.py` の `RENAMES`）を削らない。learn/distill の Drive ファイルはエンジン別（`learned_examples.json` vs `krea2_*`）を維持。
- **[Unified Bridge] 顔 LoRA 配線（cell4 の face_lora）を消さない**: `_make_yahuoku_wf(face_lora=)` の file 差替と `_inject_trigger(face_trigger=)` の trigger 同期はセット。`zitpussy,`/`anus,`（Node46 トリガー）を常に残す分岐を消さない。Krea2 側は ZIT LoRA 非互換のため Krea2 専用 LoRA のみ使用可（`LoraLoaderModelOnly` 直列連結）。エンジン間の LoRA 漏れ防止（`_lora_by_channel` のネスト `{engine:{file,strength}}`）を単層に潰さない。
- **[Unified Bridge] `_inject_trigger` の `scene_type` と `face_trigger` 共存を壊さない（2026-06-15）**: base 由来の `_inject_trigger(prefix, variant, scene_type='solo')`（scene_type=oral/sex で `_MALE_TRIGGERS` 注入）に `_gen_unified_bridge.py` の T3/T3b/T4 が `face_trigger` を足して `(prefix, variant, scene_type='solo', face_trigger=None)` に統合する。base 側で `_inject_trigger` 署名/本体（`triggers = list(_TRIGGERS[variant])` 行）/呼び出し（`_inject_trigger(prefix, variant, scene_type)`）を変える場合は generator の T3/T3b/T4 アンカーも同期更新する（不一致で `repl_once` assert 失敗）。アダルト最適化（NSFW ベース/cfg/男性器 LoRA/ControlNet）は base から自動伝播するので unified を直接いじらない。
- **[Unified Bridge] Drive/bundle/ComfyUI を既存ノートと共有しない**: `synbai/unified_bridge/` / `unified_bridge_bundle.tar.zst` / `/content/synbai_unified/ComfyUI`。`comfyui_bundle.tar.zst`/`hidream_bundle.tar.zst`/`/content/ComfyUI` を再利用しない。8188 ポート排他。
- **[Unified Bridge] `COMFYUI_COMMIT` を実機確認前にピンしない / `873de5f` にしない**: Z-Image(lumina2/Qwen3) と Krea2(CLIPLoader type=krea2) の両ノードを持つ新しめ commit が必要。`873de5f` は Krea2 ノード無し、`f8acd9c40` は comfy_aimdo バグ。HEAD で実機検証→成功ハッシュをピン。
- **[Unified Bridge] Krea2 生成エラーを握り潰さない（2026-06-12 修正を継承）**: `_execute_tool_krea2` の `generate_krea2` は失敗時に例外を投げず error 文字列を return するが、`chat_turn_krea2` は生成ツール後「1ターン1生成」で即 `break` するためその文字列を Discord に送らず**「⏳ の後 沈黙」＝無反応**になる。generate ループの try/except 化で失敗を `❌ Krea2 生成失敗: …` で必ず送信、`on_message` のエンジン分岐も try/except 化し `❌ 会話エラー…` を送信。この 2 つの try/except を消さない（消すと無反応バグ再発）。Krea2 生成失敗の真因は通常 **Krea2 モデル未配置（`synbai/unified_bridge/ComfyUI/models/` に diffusion_models/text_encoders/vae が無い）** か **commit に Krea2 ノードが無い**で、このエラー表示で切り分ける。
- **[Unified Bridge] Krea2 画像パスは `output_dir`（=`OUTPUT_BASE/{today}`）で組む（2026-06-12 実機修正を継承）**: ComfyUI は cell3 で `--output-directory {OUTPUT_BASE}/{today}` 起動するため、`_wait_for_completion_image_krea2` のフォールバックパスを `OUTPUT_BASE/...` → `output_dir/...`（Z-Image cell5 と同じ）に修正。`OUTPUT_BASE` 直下で組むと **「画像ファイルがありません」**になる。`output_dir` を `OUTPUT_BASE` に戻さない。
- **[Unified Bridge] Krea2 会話の tool_call タグ無し JSON を拾う（2026-06-12 実機修正を継承）**: Hermes が `generate_krea2` を `<tool_call>` タグ無しの生 JSON で出力し `_parse_hermes_tool_calls_krea2` が拾えず**「会話で⏳が出ず生成されない」**バグ。対策 3 点を消さない: ① パーサに裸 JSON フォールバック（最初の `{` から `_try_parse_one_krea2` の Extra-data 分割で本体抽出、`"name"`+`"arguments"` 条件）② `_strip_tool_calls_krea2` で本文から裸 JSON 除去 ③ few-shot に「必ず `<tool_call>` で囲む・提案/選択肢禁止・即 generate_krea2」追加。
- **[Unified Bridge] Krea2 の submit/wait 堅牢化を巻き戻さない（2026-06-29、「キューが入らず途中で止まる」根治）**: 旧 `_submit_workflow_krea2` は `raise_for_status()` だけで JSON の `error`/`node_errors` を無視し、`prompt_id` 欠落でも空文字を返して wait が無限ポーリングに陥った。旧 `_wait_for_completion_image_krea2(timeout=300)` は **ComfyUI 実行エラーを検知せず**（`except Exception: pass` で全握り潰し・`status` を見ず `images` だけ探す）、OOM/ノード失敗時に **timeout 300 秒フルでブロック**＝「途中で止まる」の主因だった。修正（base Z-Image の `_submit_workflow`/`_wait_for_completion_images` に合わせる）を外さない: ①`_submit_workflow_krea2` は HTTP 非 ok の body を surface + `error`/`node_errors` raise + 空 `prompt_id` を即 raise（`client_id='synbai_discord_krea2'`）②`_wait_for_completion_image_krea2` は **timeout=900** + `status_str=='error'` 即 raise + `status.completed` 確認 + 画像0で raise + `except requests.RequestException` のみ（bare except に戻さない）+ timeout で `TimeoutError` raise。③`chat_turn_krea2` の生成ループに **進捗送信**（`⏳ N/total 枚 完了`、<50 は 10 枚毎・≥50 は 20 枚毎）+ 失敗 `channel.send` の try/except ガード + **連続初動失敗（`_fail_streak>=2` かつ成功 0）でバッチ中断**（同一 WF/モデルなので全失敗確定＝N 枚エラー連投を防ぐ）+ 全失敗サマリ。2-pass 既定 ON で 1 枚が遅くなったため 300→900 への延長は必須。`timeout=300`・bare except・raise_for_status 単独に戻さない。
- **[Unified Bridge] LoRA はエンジン別 autocomplete（ボタン式）選択 + トリガーマップ（2026-06-13、2026-06-29 にエンジン別リスト + autocomplete 化）**: cell1 の **`LORA_TRIGGERS`（filename→trigger）** + `_lora_by_channel`（ch→{engine:{file,strength}}）+ ヘルパー（**`_list_lora_files(engine=None)` エンジン別**/`_match_lora_file(name, engine=None)` 部分一致最短/`_resolve_lora_trigger` basename で完全or stem/`_set_channel_lora`/`_get_channel_lora`/`_engine_face_lora`）で一般化。**`/lora` は `/checkpoint` と同じ autocomplete（ボタン式）でチャンネルの現在エンジンに応じた候補を出す**（`@cmd_lora.autocomplete('name')` が `_resolve_engine` で z_image/krea2 を判定して別リストを返す。表示は basename、value は `krea2/` プレフィックス付き）。**`/lora_list`** も現在エンジン用の一覧のみ表示。**`_list_lora_files('krea2')` は `models/loras/krea2/` を走査し `krea2/` プレフィックス付きで返す**（ComfyUI の `lora_name` は `models/loras/` からの相対パスのため必須。Krea2 WF builder `_build_krea2_wf` の `face_lora['file']` も `krea2/...` 前提）。z_image は `models/loras/` 直下。選択 LoRA が `LORA_TRIGGERS` に在ればプロンプトへトリガー自動注入（`_resolve_lora_trigger` は `krea2/` プレフィックスを除去した basename で照合）。Z-Image は `_make_yahuoku_wf(face_lora=)`（node33 file 差替+`_inject_trigger`、zitpussy/anus 維持）、Krea2 は `generate_krea2_discord(face_lora=)`（LoRA チェーンに追加 + trigger をプロンプト注入、`_execute_tool_krea2` が channel の選択を解決して渡す＝Krea2 も per-channel 化）。ZIT LoRA は Krea2 非互換のため、Krea2 エンジン選択時に ZIT LoRA を指定するとエラーになる点に注意。**`_list_lora_files` のエンジン引数・autocomplete・`_resolve_lora_trigger` の basename 照合を外さない**（外すと Krea2 で LoRA リストが空・選択不可に戻る。2026-06-29 にこの不具合を修正）。`/face`/`/face_list`/`FACE_LORAS`/`_face_*` には戻さない。**Krea2 顔トリガーは常時注入（2026-06-29、ユーザー指示「常にトリガーワードを入れる」）**: `generate_krea2_discord` が `_krea2_resolve_face_trigger(face_lora)` で解決したトリガーを毎生成・全プロンプト（おまかせ/prompt_pool 含む）で先頭注入する。`LORA_TRIGGERS` 登録済みはそれを使い、**未登録の学習済み顔 LoRA（学習ノート出力 `{trigger}_krea2_rank{R}_s{S}.safetensors` 等）はファイル名から導出**（`_krea2_rank`/`_rank`/`_krea2` マーカー前の語＋カンマ）。重複時はスキップ（`_ftrg.rstrip(', ').lower() not in prompt.lower()`）。注入順は「顔トリガー → 若さアンカー → 本文」で顔トリガーが最前。旧 `if face_lora and face_lora.get('trigger')` の条件注入には戻さない（未登録 LoRA でトリガーが落ちる）。`_krea2_resolve_face_trigger` を削除しない。**（2026-07-04 バグ修正）`_krea2_resolve_face_trigger` は `face_lora.get('trigger')` が空のとき、ファイル名導出の前に必ず `_resolve_lora_trigger(face_lora['file'])` で `LORA_TRIGGERS` を照合する**。この照合が抜けていたため、`LORA_TRIGGERS` に `kira-krea2-face.safetensors→kira_krea2,` が登録済みでも、`_set_channel_lora` が dict に `trigger` キーを入れない（file/strength のみ）ので誤ってファイル名から `kira-krea2-face,` を導出注入していた（ユーザー報告「勝手に違うトリガーワードが入る」の実体）。この `_resolve_lora_trigger` 照合を外さない。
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
- **[Unified Bridge / Krea2] 指示追従度改修（2026-07-04）を巻き戻さない**: ユーザー報告「『○○にして』に返事はあるが生成画像に反映されない（衣装・背景・ポーズ、特に直前画像の修正指示）」の根治。原因は ①【衣装のリアリティ指針】の NG→OK 置換（メイド→仲居等）が**ユーザー明示指定にも無条件適用**されていた ②「絶対維持」の保護が身体特徴のみで衣装・背景・ポーズは多様化/売れ筋/季節連動に上書きされ放題 ③修正指示（「さっきのを○○にして」）に対する「最小差分編集」ルールが無く「使い回し厳禁」が正面衝突して毎回作り直し ④LLM が組んだ prompt がどこにも表示されず検証不能。**真実のソースは `_gen_unified_bridge.py` の KREA2_ENGINE（base Z-Image 側は未対応＝Krea2 で効果確認後に移植判断）**。修正: (A1)【ユーザー指定属性の絶対維持（最重要・多様化より優先）】に拡張＝衣装・背景・ポーズ・シチュ・構図・小物・色・照明も保護対象、優先順位「①明示指定 ＞ ②多様化・売れ筋・季節連動・リアリティ変換、②は未指定要素にのみ適用」を明文化 (A2)【衣装のリアリティ指針（おまかせ/自律提案時のみ・必読）】＝NG→OK 置換・コスプレ禁止リストをおまかせ時限定に（明示指定は忠実、素材描写の追加のみ常時可） (A3)【修正指示＝直前画像の最小差分編集（最重要）】新設＝直前 generate_krea2 の arguments を土台に指示要素だけ変更・使い回し禁止の対象外（count 節・自律提案節にも例外注記） (A4) tool description に明示指定の温存 + 最小差分編集を追記（native tools に自動伝播） (A5) 修正指示 few-shot 1 例追加（`</tools>` より後方＝`_krea2_build_openai_tools` 非破壊・`_KREA2_FEWSHOT` 抽出には含まれる） (B) **prompt 可視化**: dispatch が生成開始時に WF 投入前の LLM prompt をスポイラー表示（pool は 1 メッセージ集約・1880 字切詰・`||`→`│` エスケープ）。`krea2_show_prompt`（既定 1、`_TUNE_RANGE (0,1)`）で `/tune krea2_show_prompt 0` チャンネル別オフ (C) tool result を `生成完了: N 枚 / prompt= "<先頭200字>"` に拡張（trim 後の差分編集参照源） (D) `krea2_variance_strength` 既定 **20.0→10.0**（positive conditioning への直列ノイズを抑え衣装/背景/微細指定を通す。seed 多様性が要る量産は `/tune krea2_variance_strength 20`）。**ガードレール: おまかせ時の多彩化・使い回し禁止・実在感変換の意図は維持し、壊したのは「明示指定まで置換する」「修正指示まで作り直す」挙動だけ。この非対称（明示=忠実／おまかせ=多彩）を巻き戻さない。prompt スポイラー表示と tool result エコーを外さない（外すと追従不良が再びブラックボックス化する）。Colab 実機未検証。**
- **[Unified Bridge / Krea2] Krea2 会話履歴 `_chat_history_krea2` をセッション永続化から外さない（2026-06-30）**: `_gen_unified_bridge.py` が c5（base cell5）の save 辞書に `'krea2_chat_history'`（`globals().get('_chat_history_krea2',{})` を 40 ターンに trim）を、load に `_k2h = globals().get('_chat_history_krea2')` 経由の復元ループを repl_once で注入する。これが無いと **Krea2 だけ Colab 再起動のたびに文脈を失い、毎回同じ挨拶/提案を繰り返す**（Z-Image の `_chat_history_by_channel` は保存されるが Krea2 は別 dict）。`_chat_history_krea2` は cell6 定義のため save/load は `globals().get` で参照する（c5 定義時には未定義・実行時には存在）。
- **[Unified Bridge / Krea2] VAE は `qwen_image_vae.safetensors` を使う（`ae.safetensors` にしない）**: Krea2 は Qwen-Image 専用 VAE。Z-Image の `ae.safetensors`（Flux VAE）を使うとデコードが破綻する。- **[Discord Bridge 自動学習] `_finalize_review` / `_bulk_save`（NL tool `bulk_save` / `/bulk_save` スラッシュ共通）にある自動学習フック（`_create_sub_agent('auto_learn', _auto_learn_batch(...), channel_id)`）を外さない（2026-06-19、2026-07-03 に `_bulk_save` 内へ集約）**: 承認画像の自動分析が無効化され、ビジュアル学習が蓄積されなくなる。`ENABLE_AUTO_LEARN=False` で無効化するのが正しい方法。
- **[Discord Bridge 自動学習] `_visual_examples` の Drive 永続化（`visual_learned_examples.json`）を削除しない**: 既存の `learned_examples.json`（手動 `/learn`）とは別ファイル。統合すると手動学習の優先度制御が壊れる。`_visual_distilled_knowledge` / `visual_distilled_knowledge.json` も同様。
- **[Discord Bridge 自動学習] 自動学習の Vision モデルを Haiku に下げない**: `_analyze_approved_image` は **Sonnet**（`claude-sonnet-4-6`）でコスト度外視・分析精度最優先のユーザー方針。構図・表情・セクシーさの微妙なニュアンスの正確な捉えに Haiku では不足。QA（`_inspect_one_image`）は Haiku 据え置き（生成毎に最大 50 枚走るため別軸）。
- **[Discord Bridge 自動学習] `_auto_distill_visual` の自動蒸留閾値（20/50/80 件）を変えない**: 20 件で初回蒸留→50/80 で再蒸留の段階的精度向上設計。閾値を下げると少量データで偏った蒸留になり、上げすぎると蒸留が走らない。
- **[Discord Bridge 市場リサーチ] `_market_cache` の Drive 永続化（`market_cache.json`）を削除しない**: 3 日キャッシュで API 呼び出し頻度を抑える設計。削除すると毎セッション起動時に Civitai API + Grok を叩いてレート制限に当たる。
- **[Discord Bridge 市場リサーチ] Civitai API の `nsfw=true` パラメータを外さない**: アダルト市場リサーチ専用。外すと一般画像トレンドを取得して【売れ筋ガイド】の補完にならない。
- **[Discord Bridge 市場リサーチ] `_research_adult_market_via_grok` のクエリからアダルトキーワードを削除しない**: ヤフオク/FANZA/DLsite の AI グラビア売れ筋調査はアダルト市場特化のユーザー方針。一般化すると調査結果が薄まる。`XAI_API_KEY` 未設定なら graceful degrade（日本市場部分が空 dict）。
- **[Discord Bridge 実売リサーチ] ヤフオク実売リサーチ 層1-3（2026-07-14）のコンプラ/コスト/分離を崩さない**: ①**自動投稿を作らない**（各サイト ToS＋法規の人間承認前提。AI は取得・解析・集計・報告・候補提示・還流まで／人間が シチュStock追加・テスト生成発火・レビュー合否・出品可否・価格・実投稿）②他人の落札画像は**バイト解析後に破棄・URL参照のみ**（`_post_market_report` は代表落札を外部リンクで出す＝Discord/Drive に再ホストしない。`_download_image` の bytes は保存しない）③`age_impression=='flag_possibly_minor'` は保存/集計から**完全除外**（`_run_sold_vision_batch`/`_aggregate_sold_stats`）④`APIFY_TOKEN` は opt-in（未設定＝Apify 完全無効・aucfan CSV 経路は動く）。**aucfree は 403＝自動 fetch しない**。ヤフオク closedsearch 直＋年齢認証突破も実装しない⑤コスト＝品質寄り＋上限つき（Vision=Opus 据え置き）。`SOLD_VISION_DAILY_CAP`/`SOLD_VISION_MONTHLY_BUDGET_USD`/sha256 永続キャッシュ/Grok 裏取りは confidence!=high のときだけ、を外さない（度外視に戻さない）⑥`_visual_examples`（自分の承認画像）と `_yahoo_sold`/`sold_insights.json`（他人の実売）は**別系統**＝LLM 推論段（`_distill_sold_insights`）でのみ交差。混ぜて学習素材化しない⑦`analyze_image_for_prompt` の `schema_prompt=None` 既定（`_IMG_ANALYSIS_SCHEMA_PROMPT` フォールバック）を外さない＝既存のチャット添付分析の後方互換。`_analyze_image_via_grok` の schema 引数を消さない⑧`MarketApplyView` の Krea2/scene-pool 呼び出しは `globals().get` guard を外さない（base standalone で NameError にしない）⑨セラーID は PII 扱い（Discord 表示は上位傾向要約のみ・外部共有しない）。スクレイピング ToS の最終判断は事業者本人。真実のソースは base cell1/5/7 → 再生成で unified。Colab/RunPod 実機未検証。
- **[Discord Bridge] Grok を `grok-4.5` + 会話 `reasoning_effort='high'` 常時（2026-07-14、`_patch_grok_expert_base.py`）を巻き戻さない**: `grok-4` は 2026-05-15 retired。`_LLM_REGISTRY` grok を `grok-4.5` に、`chat_turn`/`chat_turn_krea2` の grok 経路のみ `reasoning_effort='high'` を付与（ユーザー指示「グロックは常時エキスパート」）。**リトライで `_create_kw.pop('reasoning_effort', None)` する安全網を外さない**（xAI が reasoning_effort を非対応で 400 を返したとき既存の native→フラット化リトライで回復するため）。Vision フォールバック（`_analyze_image_via_grok`）/select-matching/市場リサーチには reasoning_effort を付けない（NSFW 画像解析・補助呼び出しの安定優先）。`grok-4.5` は実機で reasoning_effort 受理を確認するまで実機未検証。
- **[Discord Bridge サブエージェント] `_sub_agents` レジストリの 1 時間クリーンアップを外さない**: 完了/失敗タスクが無限蓄積してメモリリーク。`_sub_agents` は揮発設計（Drive 永続化しない）。
- **[Discord Bridge 自動学習] `chat_turn` の `_full_system` に `_visual_distill_inject` + `_market_inject` を注入する順序を変えない**: `_distill_inject`（手動蒸留）→ `_learn_inject`（手動学習例）→ `_visual_distill_inject`（自動ビジュアル蒸留）→ `_market_inject`（市場リサーチ）の優先順位。手動 > 自動を維持。
- **[Discord Bridge 自動学習] bot 起動時の `_maybe_refresh_market_cache()` を `await` 直接呼び出しに戻さない**: `asyncio.create_task` でバックグラウンド実行する設計（bot 起動をブロックしない）。直接 await すると Civitai/Grok 応答待ちで bot 起動が数十秒遅延する。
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
