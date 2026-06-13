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
| `synbai_discord_bridge_unified_setup.ipynb` | **統合 Bridge セットアップ**（Z-Image Turbo + HiDream を 1 本の ComfyUI に。両モデル DL + 11 カスタムノード + WF JSON + bundle 化） | 統合 Bridge の初回/構成変更時 | **L4 専用** |
| `synbai_discord_bridge_unified.ipynb` | **統合 Discord Bridge**（Z-Image Turbo × HiDream を `/engine` でチャンネル別切替。顔 LoRA は `/face` 選択。会話は現エンジンに自動ルーティング） | Z-Image と HiDream を 1 本で使い分けたいとき | **L4 専用** |

**実行順 (Z-Image Turbo)**: 初回は setup → 以降は使用ノートのみ。
**実行順 (Video Studio)**: 初回は `synbai_video_studio_setup.ipynb` → 以降は `synbai_video_studio.ipynb` のみ。
**実行順 (HiDream)**: 初回は `synbai_hidream_setup.ipynb` → 以降は `synbai_hidream.ipynb` のみ。
**実行順 (Discord Bridge Z-Image)**: Z-Image Turbo の setup が完了済みであること → `synbai_discord_bridge.ipynb` を実行。
**実行順 (Discord Bridge HiDream)**: HiDream の setup が完了済みであること → `synbai_discord_bridge_hidream.ipynb` を実行。
**実行順 (Discord Bridge Video)**: Video Studio の setup が完了済みであること → `synbai_discord_bridge_video.ipynb` を実行。
**排他注意**: Z-Image Turbo / Video Studio / HiDream / Discord Bridge (Z-Image) / Discord Bridge (HiDream) / Discord Bridge (Video) / Discord Bridge (Hybrid Video) / Hakase setup (`synbai_ltx_hakase_setup.ipynb`) / Hakase Bridge (`synbai_discord_bridge_ltx_hakase.ipynb`) はすべて ComfyUI が 8188 ポートを占有するため同時起動不可。これらのノートは同時に 1 本のみ起動すること。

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
├── synbai_discord_bridge_unified_setup.ipynb # 統合 Bridge セットアップ（Z-Image + HiDream を 1 ComfyUI に）
├── _gen_unified_bridge_setup.py            # synbai_discord_bridge_unified_setup.ipynb を生成（真実のソース）
├── synbai_discord_bridge_unified.ipynb     # 統合 Discord Bridge（Z-Image × HiDream を /engine 切替・/face 顔LoRA）
└── _gen_unified_bridge.py                  # synbai_discord_bridge_unified.ipynb を生成（真実のソース）
```

### セットアップノート (`synbai_comfyui_setup.ipynb`) のセル構造

| # | 種類 | 役割 |
|---|---|---|
| 0 | Markdown | タイトル・実行タイミング・手順 |
| 1 | Code | **設定**: `DRIVE_KIND` / `SHARED_DRIVE_NAME` / `PROJECT_DIR` → `DRIVE_BASE` 自動生成 / `COMFYUI_COMMIT` / `MODELS` / `CUSTOM_NODES` |
| 2 | Code | GPU 確認 + Drive マウント + ComfyUI clone (`-f` checkout) + カスタムノード 11個 clone |
| 3 | Code | モデル DL (aria2、既存スキップ・再開対応) |
| 4 | Code | ワークフロー JSON 配置（`Z_IMAGE_WORKFLOW` + `YAHUOKU2_WORKFLOW` + `YAHUOKU3_WORKFLOW` 埋め込み）+ **tar bundle 作成**（`comfyui_bundle.tar.zst`）+ 完了レポート |

### 使用ノート (`synbai_comfyui.ipynb`) のセル構造

| # | 種類 | 役割 |
|---|---|---|
| 0 | Markdown | タイトル・使い方（setup.ipynb の案内あり） |
| 1 | Code | **設定**: `DRIVE_KIND` / `SHARED_DRIVE_NAME` / `PROJECT_DIR` → `DRIVE_BASE` / `OUTPUT_BASE` 自動生成 |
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
| 1 | Code | **設定**: `DRIVE_KIND` / `PROJECT_DIR="SYNBAI_ComfyUI"`（Z-Image Turbo と共有）/ `COMFY_PORT=8188` / **`REVIEW_PORT=8189`**（スワイプ検品 Web アプリ用、COMFY_PORT と非衝突）/ `ENABLE_TUNNEL=False` / `ENABLE_CLAUDE_REFINE=True` / **`ENABLE_AUTO_QA=True`**（生成後 Vision 検品）/ **`ENABLE_SWIPE_REVIEW=True`**（スワイプ Web レビュー）/ Colab Secrets 読み込み（`DISCORD_BOT_TOKEN` / `DISCORD_CHANNEL_IDS`（カンマ区切り複数可） / `DISCORD_GUILD_ID` / `ANTHROPIC_API_KEY` / `OPENROUTER_API_KEY`（Hermes 用、必須） / **`XAI_API_KEY`**（Grok 用、任意。未設定なら `/model grok` 不可で hermes に fallback））+ **`MOSAIC_CONFIG`** dict（yolo_models: Pussy.pt + Penis.pt / yolo_conf / yolo_device=cpu / **`mask_shape="ellipse"`（既定・丸/楕円マスク。`"grabcut"` で不定形に切替）/ `ellipse_scale=1.25`（楕円を BBox の何倍に拡大して陰部を完全被覆）/ `blur_kernel_ratio=0.06` / `blur_kernel_min=41` / `blur_sigma_ratio=0.5` / `blur_passes=3`（多重パスで濃く＝見えなくする）** / **`approved_subdir` / `rejected_subdir` / `qa_concurrency=5`** 等 22 キー） |
| 2 | Code | GPU 確認 + Drive マウント + **bundle 存在チェック**（`comfyui_bundle.tar.zst` を再利用、未発見なら setup ノート実行案内）+ bundle 展開 + **uv pip install**（ComfyUI 依存 + `discord.py` + `anthropic` + `google-api-python-client` + `pyngrok`）+ モデル copy（parallel 2）+ Drive API 認証 |
| 3 | Code | ComfyUI **非ブロッキング** Popen 起動（`comfy_proc` を globals に保持、`.wait()` しない）+ `_wait_port` 待機 + オプションで cloudflared（`ENABLE_TUNNEL=True` 時） |
| 4 | Code | **WF テンプレート**: `_load_wildcard_texts` / `_extract_prefix/suffix` / `_strip_skin_tokens` / `_inject_trigger` / `_sanitize_pool_item` + **`PROMPT_TUNING`** dict（`lora33/46_strength` / `shift` / `prefix_mode='lean'` / `suffix_mode='costume_safe'` / `skin_realism=True` / `anatomy_anchor=True`）+ `_LEAN_PREFIX_BODY` / `_SCENE_SUBJECTS`（scene_type 別主語 dict: solo/pov/oral/sex）/ `_SUFFIX_COSTUME_SAFE` / `_SUFFIX_MINIMAL` / `_SUFFIX_POV` / `_SUFFIX_ORAL` / `_SUFFIX_SEX` / `_REALISM_SKIN_CLAUSE` / `_ANATOMY_CLAUSE` + **`_make_yahuoku_wf(variant, costume, pose, *, tuning=None, scene_type='solo')`**（scene_type=solo/pov/oral/sex。pov/oral/sex は PREFIX の「alone in frame」除去・scene 専用 SUFFIX 使用。anatomy_anchor で Node42 末尾に解剖学的正確性アンカーを付与）。チューニングは `PROMPT_TUNING` 書き換え → cell4→5 再実行で即反映 |
| 5 | Code | **ヘルパー定義**: `_submit_workflow` / `_wait_for_completion_images` / **`generate_yahuoku(variant, count, costume_pool, pose_pool, channel_id=0, scene_type='solo')`**（scene_type を `_make_yahuoku_wf` に伝播）/ **`ab_test_yahuoku`**（A/B 比較）/ **`_good_examples`** + **`add_good_example`** + **`_load/save_learned_examples`**（学習能力: 成功例を Drive に永続化し次回生成時に system injection）/ **`analyze_reference_image(image_bytes, media_type)`**（Claude claude-haiku-4-5 Vision で参照画像を分析し costume/pose/scene_type を抽出）/ `_drive_share_link` + 各種ヘルパー群。**Hermes 4 会話エンジン**: `_CHAT_SYSTEM`（【性行為構図 scene_type】/【表情・感情表現】/【体型バリエーション】/【アングル・構図】/【日本の日常背景】/【自律提案の判断指針】/【売れ筋ガイド】を追記）/ `_NL_TOOLS`（generate_yahuoku に `scene_type` enum 追加、計 13 ツール想定）/ `chat_turn`（学習例 `_learn_inject` を extra_system に動的挿入）+ **自動検品＆レビュー確定**: `_inspect_one_image`（Claude Vision haiku の JSON カテゴリ判定。**`clothing_only`（衣類破綻）かつ `confidence=high` のみ reject**。手足欠損・手足クロップ・指破綻・プロポーション破綻・不確実・拒否/エラーは pass。`_QA_REJECT_TYPES={'clothing_only'}`、2026-06-08 にユーザー要望で反転）/ `_inspect_batch`（Semaphore=`qa_concurrency` 並列）/ `_reject_image`（rejected/{date}/ へ move）/ `_save_approved`（approved/{date}/{variant}/ へ copy）/ `_finalize_review`（合格 sid を `_build_mosaic_image`→approved 保存、検出0件/失敗は元画像を保存、サマリ送信）/ `_run_qa` / **`_post_generation_pipeline`**（生成後フック: 検品→reject 退避→`_start_review_session`、検品/レビュー無効・トンネル無し・レビュー進行中は `_reply_results` フォールバック）。`_execute_tool` の generate_yahuoku は `_post_generation_pipeline` 経由に差し替え。新グローバル `_review_sessions` / `_review_token_index` / `_review_tunnel_url`。`generate_yahuoku` の結果 dict に `scene_type` を追加 |
| 6 | Code | **診断セル**（オプション実行）: ComfyUI プロセス確認・ポート疎通・ログ末尾・WF 疎通テスト |
| 7 | Code | **Discord bot ブロック実行**: **`_reply_results`**（`_register_image` で sid 発行 → `ImageActionView(sid)` ボタン付き送信 → `_ensure_status_message`/`_refresh_status`）+ **`ImageActionView`**（⬜選択/🔍検査 の 2 ボタン、`timeout=None`、`custom_id` = `synbai:toggle:{sid}` / `synbai:inspect:{sid}`）+ **`BulkDeleteConfirmView`**（一括削除二段階確認、owner_id チェック、timeout=30）+ スラッシュコマンド **17** 個登録（既存 5: `/lora_set` `/lora_reset` `/queue` `/cancel` `/chat_reset` + 選択系 6: `/select_all` `/select_clear` `/select_show` `/bulk_mosaic` `/bulk_save` `/bulk_delete` + 学習/参照 3: `/ref` `/learn` `/distill` + レビュー 2: `/review_link` `/review_cancel` + **モデル切替 1: `/model`**）+ **`on_message`** + **`on_ready`**（`bot.add_dynamic_items(ToggleButton, InspectButton)` で View 永続化）+ **スワイプ検品レビュー Web アプリ**（aiohttp: `_REVIEW_HTML` SPA / `_build_review_app` ルート `/r/{token}`・`/queue`・`/img/{sid}`・`/verdict`・`/finalize` / `_start_review_web_server` / `_start_review_tunnel`（**ngrok** `pyngrok` + `NGROK_AUTHTOKEN`、`NGROK_DOMAIN` 設定時は固定ドメインで URL 不変、起動時 `ngrok.kill()`）/ `_review_watchdog`（daemon thread、ngrok 死活監視→自動再接続）/ `_review_thumb`（ローカル JPEG サムネイルキャッシュ）/ `_start_review_session`（survivors 登録→token URL を Discord 投稿）/ `_finalize_review_safe`（finalize を background task で実行）)+ **`await bot.start()` 前に Web サーバ+トンネル起動**（`ENABLE_SWIPE_REVIEW` 時）+ finally で `ngrok.kill()` + `_review_runner.cleanup()` |

**会話型ディスカッション相棒モード（チャット入力・メイン操作）:**

`DISCORD_CHANNEL_IDS` に登録されたチャンネルにテキストを投稿するだけで会話エンジン（既定 Hermes、`/model` で Grok 切替可）が意図を解釈して画像を生成する。スラッシュコマンド（17 個）との併用可。**複数チャンネルは会話履歴・LoRA 設定が独立**（チャンネル別 dict で管理）。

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

**自動検品 → スワイプ Web レビュー → 自動モザイク+フォルダ分け パイプライン（2026-06-05 追加）:**

生成リクエスト（チャット `generate_yahuoku` / `/ref`）が完了すると `_post_generation_pipeline` が自動で次を行う:

1. **自動検品（`ENABLE_AUTO_QA=True`）**: 各画像を Claude Vision (`claude-haiku-4-5-20251001`) に投げ、JSON カテゴリ（`defect_type` / `confidence`）で判定する。**`clothing_only`（衣類破綻）かつ `confidence=high` のみ** `outputs/rejected/{date}/` へ `shutil.move` で退避（`_QA_REJECT_TYPES={'clothing_only'}`、2026-06-08 にユーザー要望で基準を反転）。`missing_limb` / `cropped_limb` / `finger_defect` / `proportion_defect`（手足・指・プロポーション破綻）/ `uncertain` / `none` / low-medium confidence / 拒否（コンテンツポリシー）・API エラー・JSON 抽出失敗はすべて `pass=True` でスワイプレビューへ回す。並列数は `MOSAIC_CONFIG['qa_concurrency']`（既定 5）。
2. **スワイプ手動レビュー（`ENABLE_SWIPE_REVIEW=True`）**: 検品通過分を `_start_review_session` がスワイプ専用 Web アプリ（aiohttp、`REVIEW_PORT=8189`、**ngrok トンネル `*.ngrok-free.app`**、`pyngrok` + `NGROK_AUTHTOKEN`）の URL として Discord に投稿。**localhost.run は無料枠が不安定（URL 失効/未発行・再接続なし）だったため 2026-06-05 に ngrok へ移行**（trycloudflare は anonymous browser 403 のため不可）。スマホブラウザで **右=合格 / 左=不合格 / 上=スキップ**（Tinder 風、ボタンも併設。ngrok 無料枠の警告ページは初回 1 タップ、SPA の fetch は `ngrok-skip-browser-warning` ヘッダで回避）。画像は **`_review_thumb` がローカル `/content/review_cache/{sid}.jpg`（長辺 1080px JPEG）に変換配信**し Drive FUSE 生 PNG の遅さを回避、SPA は 3 枚先読み。セッションは token をパスに埋めた `/r/{token}` でアクセス制御。verdict は 1 件ずつサーバ保存され URL 再オープンで未判定から再開可。`/finalize` は重い処理を background task 化してタイムアウト回避。
3. **検品後は全自動**: 全判定完了で SPA が `/finalize` を叩き、`_finalize_review` が合格画像を `_build_mosaic_image` でモザイク（検出 0 件の非露出画像・モザイク失敗時は元画像）→ `outputs/approved/{date}/{variant}/` へ保存し、Discord に絶対パス付きサマリを送信。スキップは pending に残し既存の `[⬜選択]` UX で後処理可。

**フォールバック**: `ENABLE_SWIPE_REVIEW=False` / トンネル URL 未確立 / 同チャンネルでレビュー進行中 のときは、検品通過分を従来の `_reply_results`（バラ撒き + `[⬜選択][🔍検査]` ボタン）で投稿。`ENABLE_AUTO_QA=False` なら検品もスキップ。Web サーバ + トンネルは bot の同一イベントループ上で `await bot.start()` 直前に起動し、状態（`_review_sessions` / `_pending_images`）を直接共有する（IPC なし）。

**スラッシュコマンド一覧（17 個）:**

| コマンド | 引数 | 動作 |
|---|---|---|
| `/lora_set node_id:"33" strength_model:0.7 strength_clip:0.7` | node_id, 2 強度 | `_lora_overrides` に保存、次回生成に反映 |
| `/lora_reset` | — | `_lora_overrides` を空にリセット |
| `/queue` | — | ComfyUI の残キュー数を表示 |
| `/cancel` | — | キューをクリアして現在の生成を中断 |
| `/chat_reset` | — | 会話履歴をリセット（チャット入力モードのコンテキストをクリア） |
| `/select_all` | — | チャンネル内 pending 全画像を選択 |
| `/select_clear` | — | 選択全解除 |
| `/select_show` | — | 現在の選択状態を ephemeral で表示 |
| `/bulk_mosaic` | — | 一括モザイク（ガウスぼかし: 女性器・男性器のみ）→ 結果をチャンネルに再投稿 |
| `/bulk_save` | — | 一括保存 → ephemeral で結果報告 |
| `/bulk_delete` | — | `BulkDeleteConfirmView` を ephemeral で表示（二段階確認） |
| `/ref image:画像 variant:2 count:N` | image, variant, count | Claude Vision で参照画像分析 → 再現生成（検品パイプライン経由） |
| `/learn note:"..."` | note（省略可） | 直近生成を成功例として Drive 永続化 |
| `/distill min_examples:5` | min_examples | 成功例を Claude で蒸留してパーソナライズ |
| `/review_link` | — | 進行中のスワイプレビュー URL と残数を ephemeral で再表示 |
| `/review_cancel` | — | 進行中のスワイプレビューセッションを破棄 |
| `/model engine:hermes\|grok` | engine（choice） | 会話エンジンをチャンネル別に切替（既定 hermes、grok は `XAI_API_KEY` 必須）。ephemeral 確認 |

### HiDream Discord Bridge ノート (`synbai_discord_bridge_hidream.ipynb`) のセル構造

| # | 種類 | 役割 |
|---|---|---|
| 0 | Markdown | タイトル・**L4 GPU 専用注意**・既存ノートとの排他注意・Discord Bot セットアップ手順・コマンドリファレンス |
| 1 | Code | **設定**: `DRIVE_KIND` / `PROJECT_DIR="synbai/hidream"` / `COMFY_PORT=8188` / `ENABLE_TUNNEL=False` / `ENABLE_CLAUDE_REFINE=True` / Colab Secrets 読み込み（`DISCORD_BOT_TOKEN` / `DISCORD_CHANNEL_ID`（単数 int）/ `DISCORD_GUILD_ID` / `ANTHROPIC_API_KEY` / **`OPENROUTER_API_KEY`**（Hermes 会話エンジン用）） |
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
| 1 | Code | **設定**: `DRIVE_KIND` / `PROJECT_DIR="synbai/video_studio"`（Video Studio と共有）/ `COMFY_PORT=8188` / `ENABLE_TUNNEL=False` / Colab Secrets 読み込み（`DISCORD_BOT_TOKEN` / `DISCORD_CHANNEL_ID` / `DISCORD_GUILD_ID`） |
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
| 1 | code | 設定（★setup と同値: `PROJECT_DIR=synbai/ltx_hakase` / `BUNDLE_NAME` / `MODELS`+`VLM_MODELS` / フラグ）+ **注入点定数**（`NODE_LOADIMAGE=837`/`NODE_LOADAUDIO=779`/`NODE_PROMPT_INTENT=[7860,7910]`）+ `HAKASE_TUNING`/`_SPEC`（duration/fps/resolution/seed）+ LLM レジストリ + Colab Secrets |
| 2 | code | GPU確認 + Drive + **bundle 復元**（未発見なら setup 案内）+ ノード更新 + **converter 存在チェック** + uv pip install（discord.py/openai/anthropic/hf_hub/Drive）+ **llama-cpp JamePeng wheel** + extra-deps（deep-translator/openai-whisper/soundfile）+ **モデル copy**（Drive cache→VM、無ければHF DL）+ WF Drive-first 復元 + Drive API 認証 |
| 3 | code | ComfyUI **非ブロッキング**起動（`--enable-cors-header "*"` + `--output-directory OUTPUT_BASE` + `start_new_session=True`）+ `_wait_port` + preflight（`/object_info` 必要ノード）+ localhost.run（任意） |
| 4 | code | `sync_hakase_workflow_to_drive()`（UI 編集 WF を Drive へ、archive 付き） |
| 5 | code | **生成ヘルパー**: `_patch_hakase_ui`（NSFW Wan/chat_handler/**音声passthrough/字幕抑制**、setup と同パッチ）/ `_inject_inputs`（837画像/779音声/7860,7910意図/seed/duration）/ `_workflow_to_api`（`/workflow/convert`）/ **hybrid 由来ガード**（`_resolve_executable_source`/`_repair_and_assert_api`=dangling張替え+GLSL迂回+scheduler矯正+completeness warning、`_submit_api_prompt`=400ボディsurface、`_preflight_api_node_types`、`_assert_comfy_up`）/ `_wait_for_completion`（本編`-audio`優先選択）/ `generate_hakase_video(image_path,audio_path,prompt,duration_sec,resolution,seed,tuning)` / **`dry_run_hakase()`**（/prompt 投げず変換段階検証）/ Claude 補助（refine_prompt/analyze_reference_image/_inspect_video_frame、graceful degrade） |
| 6 | code | Discord bot: `_LLM_REGISTRY`（hermes=openrouter/grok=xai）+ `_resolve_llm` + `chat_turn`（XML `<tool_call>`、1ターン1生成ガード、`_prune_history` 孤立tool除去、`_parse_tool_calls` Extra-data再帰、`max_tokens=8192`/`temp=0.7`、`media_inj` 実測注入）+ フルアダルト `_HAKASE_SYSTEM` + ツール（`generate_hakase_video`/`set_tuning`/`ask_clarification`）+ per-channel 画像/音声 attachment キャッシュ + `on_message` 4ガード + 共通 `_generate_and_reply`（+QA）+ 学習（`/learn` `/distill`、Drive永続）+ スラッシュ **12**: `/hakase /free /ref /learn /distill /chat_reset /model /set /reset /show /queue /cancel` + `await bot.start()` |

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
- **進捗バーが 56% 付近で停滞して見える**: ComfyUI のキュー進捗バーは「完了ノード数/全ノード数」で計算される。yahuoku2/yahuoku3 は 16 ノード構成で、KSampler 開始時点で前段 9 ノードが完了するため 9/16=56.25% で停滞して見える。KSampler は 1 ノード扱いで内部 16 step 進行中は外側バーが更新されないだけで、生成は正常に完了する（KSampler 完了後に 10/16→62%→...→16/16=100% へ進む）。複数枚生成時は停滞時間が長く感じられるが ComfyUI の仕様で、ワークフロー側の問題ではない。Detailer 二段追加後はノード数が増えるため停滞比率が変わる。
- **[Discord Bridge] Detailer 二段使用時は setup ノートの再実行後に bridge を再起動する**: setup ノートを再実行すると Drive に YOLO モデル（`face_yolov8m.pt` / `person_yolov8m-seg.pt`）が保存される。bridge cell-2 を実行すると `shutil.copytree` でその YOLO を `/content/ComfyUI/models/ultralytics/` に再帰コピーし、cell-4 で `_DETAILER_ENABLED=True` になる。**bridge の `comfyui_bundle.tar.zst` には `ComfyUI/models/` が除外設計で含まれないため、bundle だけを再作成しても YOLO は bridge に届かない**。正しい手順: (1) setup ノートを再実行して Drive に YOLO 保存 → (2) bridge を cell-1〜4 まで再実行（cell-2 が再帰コピー）。
- **[Discord Bridge] 股間 Detailer は人物シルエット重心を 256px crop inpaint**: `person_yolov8m-seg.pt` で人物シルエット SEGS を検出し、`DetailerForEachDebug(guide_size=256, guide_size_for=False)` でその重心（立ちポーズ時 ≒ 腰/股間）を 256px crop して `denoise=0.5` で inpaint する。専用股間 BBox モデルではないため対象位置に若干のズレが出る場合がある。専用 BBox モデル（Civitai 等）を `models/ultralytics/bbox/` に追加すれば `UltralyticsDetectorProvider` が自動認識する。
- **[Discord Bridge] Detailer が逆に画質を劣化させる場合の対処**: FaceDetailer `denoise=0.45` / 股間 Detailer `denoise=0.5` → 0.35〜0.40 に下げる。解像度 OOM が発生した場合は Node 59 を `1024×1536` → `832×1216` に戻す（Detailer は維持可）。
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
- **[Discord Bridge] `_lora_overrides` はノート再起動でリセットされる**: `/lora_set` で変更した LoRA strength は `_lora_overrides` セッション変数に保持されるため、セル5 を再実行するかノートを再起動するとデフォルト値に戻る。
- **[Discord Bridge] ボタン UI は bot 再起動でセッション失効（ephemeral 通知あり）**: `ToggleButton` / `InspectButton` を `discord.ui.DynamicItem` として登録（`bot.add_dynamic_items`）しているため、再起動後も旧メッセージのボタンクリックはキャッチされる。ただし `_pending_images` / `_selection_by_channel` は揮発のため `_resolve_image(sid)` が None を返し「セッション情報失効」ephemeral を返す（silent fail ではなくなった）。
- **[Discord Bridge] GrabCut は背景肌色のシーンで精度劣化**: 前景抽出の誤判定が起きやすい。🔍検査ボタンで事前確認可能。
- **[Discord Bridge] GrabCut 処理時間 1〜3 秒/BBox**: 一括モザイク 10 枚で 10〜30 秒。CPU 推論のため生成中と競合しない。
- **[Discord Bridge] 男性器 YOLO は setup 再実行で DL**: `thatsca145/nsfw_yolos` の `Penis.pt` を DL。ファイルが見つからない場合は警告ログ + 女性器のみで継続。
- **[Discord Bridge] `select_matching` の精度は Grok 任せ**: 「M字開脚」のような明確な語は高精度、曖昧な指示は誤マッチもある。誤選択時は `/select_clear` で手動再選択。
- **[Discord Bridge] ステータスメッセージは 24h TTL**: 最終更新から 24h 経過または新規生成起動時に message_id を破棄し、次回新規送信。
- **[Discord Bridge Video] 動画ファイルは通常 8MB を超えるため Discord に直接送信できない**: `_reply_video()` が自動でサイズ判定し、8MB 超の場合は Drive 共有リンクを返す。Drive API の認証は cell2 の `google.auth.default()` で完了している必要がある。
- **[Discord Bridge Video] 入力画像は Discord の添付ファイルとして渡す**: コマンド実行時に画像をドラッグ&ドロップして添付する。`_download_url_sync()` が `/tmp/` にダウンロードし `_upload_image()` で ComfyUI に渡す。URL だけのテキスト入力は受け付けない。
- **[Discord Bridge Video] チェーン生成は時間がかかる**: 1 セグメントあたり 5〜15 分（A14B）× 最大 4 段 = 最大 60 分。Discord の Interaction timeout (15 分) を超えるため、`await itx.response.defer()` で先に応答し `followup.send()` で結果を返す設計にしている。
- **[Discord Bridge Video] `TI2V_5B_AVAILABLE` が False の場合は `/single` `/chain` が A14B のみで動作する**: 5B モデルが Drive にない状態でも A14B コマンドは使用可能。`/flf` は常に A14B を使用するため影響を受けない。

---

## してはいけないこと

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
- **[Discord Bridge 会話モード] `_chat_history` をディスク永続化しない**: Drive に書くと再起動跨ぎで古い文脈が残り混乱する。揮発設計を維持すること。
- **[Discord Bridge 会話モード] 既定エンジン（`_DEFAULT_LLM_KEY='hermes'`）を検閲が強いモデル（GPT-4 / Claude 等）に変えない**: Hermes 4 は steerable 設計で `_CHAT_SYSTEM` の explicit 許可文言が確実に効く。OpenAI / Anthropic 系モデルを既定にすると costume_pool / pose_pool 生成で refusal が多発する。**Grok 4 は 2026-06-08 にユーザー要望で `/model grok`（xAI 直 `api.x.ai`、`XAI_API_KEY`）として明示オプションに復活**したが、過去に refusal が散発した経緯があるため**既定は hermes のまま**にすること（Grok はユーザーがチャンネル単位で能動選択する用途）。`_LLM_REGISTRY` / `_resolve_llm` / `_model_key_by_channel` の構造を単一 `_LLM_MODEL` 固定に戻さない。**両モデルとも `tools=_NL_TOOLS` パラメータを API 呼び出しに復活させない**（OpenRouter の hermes-4-405b は `tools` 非対応で 404。Grok も既存パーサ流用のためネイティブ `<tool_call>` XML 形式を共用すること）。`_resolve_llm` の grok→hermes graceful fallback（`XAI_API_KEY` 未設定時）を外さない。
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
- **[Discord Bridge] PREFIX / SUFFIX / トリガーワードを Grok 出力に重複させない**: `costume_pool` の各要素に「young Japanese woman」「DISUKE」「jp_idol_kira」等を書かない。PREFIX/SUFFIX は `_make_yahuoku_wf()` が自動付与するため重複すると画質が劣化する。なお `oily sheen` 等の肌テカリ表現は Bridge runtime に SUFFIX から剥がされているため costume_pool への記述は重複しない（解禁済み）。また `anus visible` / `puckered anus` / `anal exposure` / `spread cheeks` 等の肛門系解剖学的詳細は SUFFIX 非カバーのため pose_pool への記述 OK（2026-05-24 解禁）。SUFFIX 既存の `breasts exposed` / `vulva visible` のみ重複禁止。
- **[Discord Bridge] `_TRIGGERS[variant]` から Node 46 LoRA トリガーワード `zitpussy,` / `anus,` を削除しない**: Node 46 (`spread legs v1-1.safetensors` = ZIT Asian spread_pussy v2) のトリガーワードとして 2026-05-24 に追加。削除すると LoRA の効きが弱くなる。Node 46 を別の LoRA に差し替える場合は `_TRIGGERS` のトリガーワードも同期して変更すること。
- **[Discord Bridge] `ComfyUI-Impact-Subpack` を CUSTOM_NODES から削除しない**: `UltralyticsDetectorProvider` / `SegmDetectorSEGS` / `FaceDetailer` はこのパッケージに依存する。削除すると Detailer 二段全体が `/object_info` エラーで起動失敗する。
- **[Discord Bridge] Detailer ノード（Node 70〜77）の SaveImage 配線を `['8', 0]` に戻さない**: SaveImage の入力は `['77', 0]`（DetailerForEachDebug 出力）が正。`['8', 0]` に戻すと Detailer の効果が画像に反映されない。
- **[Discord Bridge] `_make_yahuoku_wf()` の Pass 3 プロンプト（Node 76 CLIPTextEncode）を Grok の出力に差し替えない**: 股間 Detailer の positive プロンプトは bridge runtime 側でハードコード（Qwen3 指示プレフィックス + 解剖語彙）。Grok の pose_pool を使うと refusal リスクがある。
- **[Discord Bridge] `_strip_skin_tokens()` のターゲット文字列を勝手に減らさない**: `pale fair skin, ` / `, and smooth uncensored skin` / `natural skin texture, ` / oily sheen 文全体（`Her bare skin glistens...body.`）が除去対象。`yahuoku2.json` / `yahuoku3.json` の PREFIX/SUFFIX からこれらのトークンを除去する場合は `_strip_skin_tokens()` 側も同期して削減すること（多重剥がしは害なしだが意図が混乱する）。逆に PREFIX/SUFFIX に新たな肌固定トークンを追加した場合は `_strip_skin_tokens()` への追記も必要。
- **[Discord Bridge] `_make_yahuoku_wf` の生成方式は「1 枚 1 抽選・単一文字列渡し」**：`generate_yahuoku` 側で `random.choice` 済みの単一文字列を受け取り WF を組み立てる（`{A|B|C}` ガチャ構文は撤廃済み。CLAUDE.md 旧記述に混在していたが実コードは 2026-05-27 以前から単一文字列方式）。Node 42/100 の `ImpactWildcardProcessor` には `mode='populate'` で単一文字列を投入し、中括弧ガチャは行わない。
- **[Discord Bridge] yahuoku2.json / yahuoku3.json の wildcard_text 中身を直接書き戻さない**: 事前プールは撤廃済み。プール内容は毎回チャット経由で Grok が生成する。JSON を手で編集してワイルドカード内容を復活させても `_extract_prefix()` / `_extract_suffix()` が PREFIX/SUFFIX のみを読むため無視されるが、フォーマットを壊して起動失敗する可能性がある。
- **[Discord Bridge] `_execute_tool` / `cmd_cancel` 内の `requests.post` を素のまま呼ばない**: async コンテキストで同期 HTTP 呼び出しをするとイベントループをブロックし discord.py のハートビートが詰まる。必ず `await asyncio.to_thread(requests.post, ...)` 経由にする（cell-5 は `_asyncio.to_thread`、cell-7 は `asyncio.to_thread`）。
- **[Discord Bridge] `on_message` の bot 判定を `message.author == bot.user` に戻さない**: 自分自身しか弾けず、別 bot / webhook が `chat_turn` を無限起動する。`if message.author.bot: return` を維持する（2026-05-24 修正）。
- **[Discord Bridge] `_extra_scenes` / `discord_extra_scenes.json` 関連コードを復活させない**: pool 拡張概念は撤廃済み。`_load_extra_scenes()` / `_save_extra_scenes()` / `add_yahuoku_scenes()` / `add_pool_items()` 等のシンボルはすべて削除済み。再追加する場合は pool-less 設計との整合性を慎重に検討すること。
- **[Discord Bridge] cell-2 の Ultralytics 再帰コピーブロックを削除しない**: `shutil.copytree(models_drive/ultralytics, models_local/ultralytics, dirs_exist_ok=True)` は YOLO モデルを Drive → `/content/ComfyUI/models/ultralytics/` に届ける唯一の経路。この処理なしでは Drive に YOLO が存在しても Detailer が有効にならない（2026-05-25 追加、実装漏れ修正）。
- **[Discord Bridge] `MODEL_SUBDIRS` に `'ultralytics'` を flat に追加するだけで修正しない**: `MODEL_SUBDIRS` ループは `os.listdir(drive_sub)` で 1 段だけ走査するため、`ultralytics/bbox/face_yolov8m.pt` の 2 階層構造を扱えない。`ultralytics` 専用の再帰コピーブロック（`shutil.copytree`）を維持すること。
- **[Discord Bridge] yahuoku WF の KSampler steps を 9 以外に変えない**: Z-Image Turbo は 8〜9 step 前提でトレーニングされている公式テンプレ準拠（Node 3 / Node 71 FaceDetailer / Node 77 DetailerForEachDebug すべて steps=9）。16 step 等に上げても品質は向上せず推論時間が線形に伸びるだけ（2026-05-25 検証）。
- **[Discord Bridge] Pass 3 Node 76 の positive から LoRA トリガー `zitpussy, anus,` を削除しない**: Node 46 (`spread legs v1-1.safetensors` = ZIT Asian spread_pussy v2) の効きを Pass 3 でも発火させるための注入。削除すると Pass 3 が non-LoRA 再描画になり Pass 1/2 で乗った LoRA 効果が打ち消される（2026-05-25 追加）。
- **[Discord Bridge] Pass 3 negative Node 78 を空文字（旧 `['7',0]`）に戻さない**: `deformed genitals` / `extra fingers` / `mosaic` 抑制のための専用 negative。空にすると指の混入や censor の再生成を抑えられない（2026-05-25 追加）。
- **[Discord Bridge] dedicated 股間 BBox (`bbox/Pussy.pt`) ＋ person-seg フォールバックの分岐を片側だけにしない**: `_make_yahuoku_wf()` が `_use_dedicated` 判定 → 専用なら `BboxDetectorSEGS`、未配置なら `SegmDetectorSEGS`。setup 再実行漏れでも bridge が壊れない構造。片側のみに固定すると環境差で起動失敗または股間 inpaint が無効化する（2026-05-25 追加）。
- **[Discord Bridge] Text Concatenate (Node 101) の delimiter を `". "` から変えない**: Qwen3 の文区切り解釈安定化のため。`" "` に戻すと costume+pose が 1 文として読まれ attention が拡散する（2026-05-25 検証）。
- **[Discord Bridge 会話モード] `_CHAT_SYSTEM` の「instruction prefix を pool に書かない」「自然文 1 センテンスで書く」を削除しない**: Grok が `<Prompt Start>` を pool 要素に書き戻すと `_make_yahuoku_wf()` 出力で PREFIX が二重化し Qwen3 追従が劣化する。タグ羅列も Qwen3 で品質低下（2026-05-25 追加）。
- **[Discord Bridge] `_pending_images` / `_selection_by_channel` / `_status_message_by_channel` を Drive 永続化しない**: 揮発設計を維持。`_chat_history` と同方針。
- **[Discord Bridge] `MOSAIC_CONFIG` のキー名を勝手にリネームしない**: cell-5 / cell-7 のヘルパーが全参照。
- **[Discord Bridge] モザイク手法をピクセル化に戻さない**: `cv2.GaussianBlur` 固定。日本一般水準モザイクの再現値。**濃さは `blur_kernel_ratio=0.06` / `blur_kernel_min=41` / `blur_sigma_ratio=0.5` / `blur_passes=3`（多重パス）で「陰部が見えない」レベルに強化済み（2026-06-09 ユーザー要望）。`_apply_gaussian_blur` はフチを `feather=k//4` で羽化してから alpha 合成する（中心は完全に隠れ、境界だけ自然にぼかす）。`blur_passes` を 1 に戻すと薄くなるので注意。**
- **[Discord Bridge] モザイク形状の既定は楕円（`mask_shape="ellipse"`）。`_grabcut_mask_in_bbox` 直呼びに戻さない**: マスク生成は `_mask_in_bbox(img, bbox)` ディスパッチャ経由（`_build_mosaic_image` / `_build_preview_image` 両方）。既定は `_ellipse_mask_in_bbox`（BBox 中心に `ellipse_scale` 倍の楕円を `cv2.ellipse` で塗る丸い形）。`mask_shape="grabcut"` で従来の不定形シルエットに切替可能（GrabCut コードは残してある）。四角や GrabCut 直呼びに固定し直さないこと（2026-06-09 ユーザー要望で四角→楕円に変更）。`_ellipse_mask_in_bbox` / `_mask_in_bbox` は `_apply_gaussian_blur` の直前に定義（`_build_mosaic_image` から参照されるため定義順を崩さない）。
- **[Discord Bridge] 肛門専用 YOLO を `yolo_models` に追加しない**: 仕様上対象外。追加が必要な場合は明示フラグで制御。
- **[Discord Bridge] モザイク用 YOLO を GPU に載せない**: VRAM 競合 OOM。`yolo_device='cpu'` 固定。
- **[Discord Bridge] GrabCut の `iterCount` を 20 等に上げない**: 線形に遅くなる。
- **[Discord Bridge] `_make_yahuoku_wf` を `{A|B|C}` ガチャ構文に戻さない**: 1 枚 1 抽選結果方式を維持しないと `prompt_meta` が記録できず `select_matching` が機能しない。
- **[Discord Bridge] `custom_id` に絶対パスやファイル名を埋め込まない**: 100 文字制約 + 日本語パス URL エンコード問題。`synbai:{action}:{short_id}` 固定形式。
- **[Discord Bridge] モザイク検出 0 件 / GrabCut マスク 0% 時に元画像を上書きしない**: 失敗時は書き出しごとスキップ。
- **[Discord Bridge] 🔍検査ボタンの処理で Drive にファイルを書かない**: dry-run は `io.BytesIO` で完結。
- **[Discord Bridge] `yolo_models` リストでファイル不在モデルをエラーにしない**: 黙ってスキップ + 警告ログ。
- **[Discord Bridge] 一括削除を単段にしない**: `BulkDeleteConfirmView` 二段階確認必須。
- **[Discord Bridge] `select_matching` の Grok 呼出で画像メタを無制限送信しない**: 100 枚超は警告 + メタを `id/variant/costume 80字/pose 80字` に圧縮して送信。
- **[Discord Bridge] ステータスメッセージ更新を全 toggle ごとに同期 edit しない**: Discord レートリミット対策で `asyncio.create_task` で非ブロッキング edit、edit エラーは warning ログのみ。
- **[Discord Bridge] `bot.add_view(ImageActionView())` に戻さない**: 2026-05-27 に `discord.ui.DynamicItem` パターン（`ToggleButton` / `InspectButton`）に刷新済み。`bot.add_view` では `sid=''` 時に children なし View が登録されるだけで listener が張れず、再起動後の旧ボタンが silent fail になる（ephemeral も発火しない）。`on_ready` では必ず `bot.add_dynamic_items(ToggleButton, InspectButton)` を使うこと。
- **[Discord Bridge] `ImageActionView` を class に戻さない**: 2026-05-27 以降 `ImageActionView(sid)` は `discord.ui.View` を返す **関数**。クラスに戻すと `DynamicItem` への移行が崩れ、新規メッセージの View 構築でエラーになる。
- **[Discord Bridge 会話モード] `chat_turn` の hop loop で `for call in parsed_calls` 完了後の `if _gen_calls_this_turn >= 1: break` 分岐を削除しない**: 削除すると generate_yahuoku 成功後も hop 2〜5 で Hermes が他ツール（get_queue_count / show_selection 等）を連投し「暴走して止まらない」体感が再発する（2026-05-28 実証）。`extra_system` での text-only 制約だけでは Hermes が従わないことが多いため物理 break が必須。
- **[Discord Bridge 会話モード] `_CHAT_SYSTEM` の【count とプールサイズの判断指針】で「おまかせ系 → costume_pool=5, pose_pool=5」「テーマ固定 + 枚数指定 → costume_pool=1, pose_pool=min(N,5)」「count しか指示無し → 5+5」の既定値を縮小しない**: Grok 時代のテンポ（衣装 5 種 × ポーズ 5 のバラエティ）復元の核（2026-05-28 設計）。小さくすると「おまかせ」で 5 枚とも似たような構図になる。
- **[Discord Bridge 会話モード] `_CHAT_SYSTEM` の【count とプールサイズの判断指針】から「大量生成（count >= 10）時はプールも線形拡大」テーブル（count=10→10+10 / count=30→15+15 / count=50→20+20）を削除しない**: pool=count にせず上限 20 で止めるのは Hermes 出力長による XML 崩れ多発リスクを回避するため（2026-05-28 設計）。
- **[Discord Bridge 会話モード] `_build_hermes_tools_xml` few-shot 例の `costume_pool` / `pose_pool` を 1 要素に減らさない**: 5+5 を明示する模範例として機能。減らすと Hermes が「1 要素で OK なんだ」と学習し判断指針に従わなくなる。count=30 example も同様に 15+15 で維持すること（2026-05-28 設計）。
- **[Discord Bridge 会話モード] `_try_parse_one` の "Extra data" 再帰分割（split-head + split-rest）と list 形式対応を削除しない**: Hermes 4 は長文 pool 出力時に 1 `<tool_call>` 内へ複数 JSON を連結する挙動があり、単純 `json.loads` だと `JSONDecodeError(msg='Extra data')` で生成が空振りする（2026-05-28 実証）。`body[:e.pos]` で先頭を切り出し残りを再帰 parse する分岐と `_register_call` ヘルパーは 5+5 デフォルトを安定運用するための核。
- **[Discord Bridge] `_NL_TOOLS[0].parameters.count.maximum` を 50 → 5 に戻さない**: 大量生成（30〜50 枚）要望対応（2026-05-28）。`_execute_tool` の `1 <= count <= 50` 検証・`_CHAT_SYSTEM` の `count は 1〜50 の範囲`・`_build_hermes_tools_xml` ヘッダの `max count=50 per call` も同期して維持すること。
- **[Discord Bridge] `ToggleButton.callback` の ephemeral followup に追加した「💡 選択後はチャットで…」ヒントブロックを削除しない**: 削除すると「画像選択機能してない」体感が再発する。技術的には選択機能は動作しているが、ユーザーが次アクション（モザイク/保存/削除）を知らない UX 問題が核（2026-05-28 設計）。
- **[Discord Bridge] `_execute_tool.bulk_save` の完了通知から保存先 full path `OUTPUT_BASE/selected/{date}/` を削除しない**: 「振り分けされていない」体感の根本原因はパスが見えていないこと。完了通知に絶対パスを表示することでユーザーが確認できる（2026-05-28 設計）。
- **[Discord Bridge] `PROMPT_TUNING` の各キーを直接 `_make_yahuoku_wf` 内にハードコードに戻さない**: チューニングは `PROMPT_TUNING` dict 経由でのみ管理し、cell4→5 再実行で即反映できる設計を維持する（bundle 再ビルド不要のメリットを失わない）。
- **[Discord Bridge] `_SUFFIX_COSTUME_SAFE` / `_SUFFIX_MINIMAL` / `_REALISM_SKIN_CLAUSE` / `_ANATOMY_CLAUSE` / `_SUFFIX_POV` / `_SUFFIX_ORAL` / `_SUFFIX_SEX` を `_strip_skin_tokens` に通さない**: これら定数は Python 直書きのため肌記述・解剖語彙を意図的に残す設計。`_strip_skin_tokens` を通すと除去されて元に戻る。
- **[Discord Bridge] `_LEAN_PREFIX_BODY` と `_SCENE_SUBJECTS` から variant 3 の `jp_idol_kira,` を削除しない**: 顔 LoRA トリガーワード（既存ルール）。lean モードでも必ず保持する。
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
- **[Discord Bridge] 日本国内で販売する画像は出品前に `/bulk_mosaic` で必ずモザイク処理する**: 刑法175条によりわいせつ部位のモザイク（ガウスぼかし）必須。生成・確認は無加工で行い、出品用ファイルを `/bulk_save` → 手動確認 → モザイク済みを使用する運用。なお検品パイプラインの `_finalize_review` は合格画像を `approved/` 保存時に自動でモザイクを適用する（検出 0 件の非露出画像は元画像のまま）。
- **[Discord Bridge 検品] 自動検品の reject 基準は衣類破綻（`clothing_only`）の high confidence だけにする（2026-06-08 ユーザー要望で反転）**: `_inspect_one_image` は `defect_type` / `confidence` を読み、`_QA_REJECT_TYPES={'clothing_only'}` かつ `confidence=high` のみ reject。手足欠損・手足クロップ・指破綻・プロポーション破綻（`missing_limb` / `cropped_limb` / `finger_defect` / `proportion_defect`）・Anthropic の分析拒否・API エラー・JSON 抽出失敗・`uncertain`・low/medium confidence は手動（スワイプ）レビューへ回す（良画像を誤って rejected に捨てる事故を防ぐ）。**`_QA_REJECT_TYPES` と `_QA_PROMPT` の reject policy 文（「pass=false ONLY when defect_type is clothing_only AND confidence is high」）は必ず一致させる**。`_QA_ALLOWED_DEFECT_TYPES` には手足・指系の enum 値も残す（Claude のスキーマ出力を弾かないため）。`_QA_PROMPT` 冒頭の「QA 目的・性的内容は対象外」文言も削除しない（拒否率低減のため）。基準を戻す/変える場合は両定数を同時に更新すること。
- **[Discord Bridge 検品] reject は `shutil.move`、approved/selected は `copy2`**: rejected は元の `outputs/{date}/` から物理的に外す（レビュー対象から除外）。approved/selected はコピーで原本を残す。混同しない。
- **[Discord Bridge レビュー] スワイプレビューの token を URL から外さない / 推測可能な固定値にしない**: `_secrets.token_urlsafe` のランダム token が公開トンネル経由のアクセス制御の要。`/r/{token}`・`/img/{sid}` 双方で token 検証する。トンネル URL は公開なので token を弱めると NSFW 画像が第三者に閲覧される。
- **[Discord Bridge レビュー] レビュー用トンネルは ngrok（`pyngrok` + `NGROK_AUTHTOKEN`、`*.ngrok-free.app`）を使う。cloudflared/trycloudflare には戻さない**: trycloudflare anonymous は全バージョンでブラウザ 403（実機検証済み）。localhost.run も無料枠が不安定（URL 失効/未発行・再接続機構なし）だったため 2026-06-05 に ngrok へ移行。`_start_review_tunnel` は起動時 `ngrok.kill()` で旧セッション掃除（無料枠は同時 1 セッション制限）。`NGROK_AUTHTOKEN` 未設定/接続失敗時は `_review_tunnel_url=''` で `_reply_results` 選択ボタンにフォールバック。`REVIEW_PORT` を `COMFY_PORT`(8188) と衝突させない（既定 8189）。
- **[Discord Bridge レビュー] URL 超安定化 = 固定ドメイン + ウォッチドッグ（2026-06-05）**: `NGROK_DOMAIN`（任意）が設定されていれば `_start_review_tunnel` が `ngrok.connect(..., domain=NGROK_DOMAIN)` で**再起動しても同じ URL**。ドメイン接続失敗時はランダムにフォールバック（この分岐を消さない＝タイポ/未予約で起動停止を防ぐ）。`_review_watchdog`（daemon thread、既定 45s 間隔、`get_ngrok_process`/`get_tunnels` で死活監視）が切断時に自動再接続（固定ドメインなら URL 不変で Discord 既存リンクが生き続ける）。**`finally` では `ngrok.kill()` の前に `_review_watchdog_stop = True` を立てる順序を崩さない**（崩すと watchdog が終了処理中に ngrok を蘇生させる）。watchdog は `is_alive()` で多重起動を防止。**Colab セッション自体の 12〜24h 切断は ngrok では解決不能**（真の 24/7 は RunPod/VPS 等の常時起動ホスト移行が将来の選択肢）。
- **[Discord Bridge レビュー] ngrok 無料枠の警告ページ対策（SPA fetch の `ngrok-skip-browser-warning` ヘッダ）を外さない**: 外すと `/queue` `/verdict` `/finalize` が警告 HTML を受け取り JSON パースが壊れる。ブラウザのページ初回アクセスは「Visit Site」を 1 回タップ（cookie 後は `<img>` も素通り）。
- **[Discord Bridge レビュー] 複数ノート同時運用は ngrok アカウントを Google アカウントごとに分ける（2026-06-12）**: ngrok 無料枠は **1 アカウント＝同時 1 セッション**。同じ `NGROK_AUTHTOKEN`（＋同じ `NGROK_DOMAIN`）を 2 つのノートで使い回すと後発側が `ERR_NGROK_334`（endpoint already online）で弾かれ、選択ボタン投稿にフォールバックする。複数同時運用するなら各 Colab（Google アカウント）の Secrets に**別々の ngrok 無料アカウントのトークン**を入れ、`NGROK_DOMAIN` は各自別か空（＝ランダム URL）にする（同一ドメインを共有しない）。`_start_review_tunnel` の except は `ERR_NGROK_334`/session-limit を検知して原因と対処を明示し、固定ドメインが取れなければランダム URL で継続する（この検知メッセージとランダムフォールバックを消さない）。1 アカウントのまま複数同時にしたい場合は ngrok 有料プランが必要。`ngrok.kill()` はローカル VM のプロセスしか掃除できず、別セッション（別 VM/旧 Colab）のリモート endpoint は掃除できない点に注意。
- **[Discord Bridge レビュー] 画像は `_review_thumb` でローカル `/content/review_cache/` の JPEG（長辺 1080px）に変換して配信する**: Drive FUSE 上の生 PNG（1〜4MB）を直接配信すると遅い。`_h_img` の `Cache-Control: max-age=3600`（sid 単位で不変）と SPA の 3 枚先読みも維持。
- **[Discord Bridge 検品] 文字列キーワード方式へ戻さない**: `_QA_REJECT_KW` のような issues 文字列一致ではなく、Claude に `defect_type` と `confidence` を返させる。衣類破綻は `clothing_only`（high confidence で reject 対象）、手足・指・プロポーション破綻や怪しいものは `uncertain` / low/medium confidence 等として pass。必要なら後段のスワイプレビューで人間が判断する。
- **[Discord Bridge レビュー] `/finalize` は background task（`_finalize_review_safe`）で実行する**: `_h_finalize` で `await _finalize_review` を直接待つと、合格多数枚（最大 50）のモザイクでトンネル/ブラウザのリクエストタイムアウトを超え SPA がエラー表示になる。`sess['finalizing']` ガード + `asyncio.create_task` で即応答し、完了は Discord サマリで通知する設計を維持。
- **[Discord Bridge レビュー] スワイプ SPA の `<img onerror=imgErr(this)>` を外さない**: 画像 404 時にプレースホルダ表示でレビューが詰まらないようにするフォールバック。
- **[Discord Bridge レビュー] レビュー Web サーバは bot と同一イベントループで `await bot.start()` 直前に起動する**: aiohttp `TCPSite` を別スレッド/別プロセスにしない（`_review_sessions`・`_pending_images` を直接共有する設計が壊れる）。finally の `_review_cf_proc` kill と `_review_runner.cleanup()` を削除しない。
- **[Discord Bridge レビュー] レビューセッション・トンネル URL は揮発（Drive 永続化しない）**: bot 再起動で旧 URL は失効し、`/r/{token}` は SPA が「セッション失効」を表示する。`_chat_history` / `_pending_images` と同じ揮発方針を維持。
- **[Discord Bridge レビュー] スワイプ SPA (`_REVIEW_HTML`) は外部 CDN 非依存の自己完結 HTML を維持する**: Colab→スマホ間でブロックされない素の touch/pointer 実装。外部スクリプト/CSS への依存を足さない。`__TOKEN__` プレースホルダ置換方式（`_REVIEW_HTML.replace('__TOKEN__', token)`）を壊さない。
- **[Discord Bridge 検品] 生成完了後の投稿は必ず `_post_generation_pipeline` を経由する**: `_execute_tool` の generate_yahuoku と `/ref` は `_reply_results` を直接呼ばず `_post_generation_pipeline` に通す（検品→レビュー or フォールバックの単一チョークポイント）。新しい生成経路を足す場合も同様にパイプライン経由にする。Vision 検品は生成毎回 haiku 課金（1 枚 $0.002〜0.004、50 枚 ~$0.2）。不要なら `ENABLE_AUTO_QA=False`。
- **コード・設定・ワークフローを変更したら必ず CLAUDE.md を同時更新する**: 「実装する際は CLAUDE.md も同時に更新する」はすべての変更に適用される。セル構造・ノード構成・CUSTOM_NODES・既知の制約・してはいけないことなど、変更内容に応じた節を追記・修正する。
- **変更・修正・追加するたびに全体のエラー/バグを検査し予想される現象を考えてから実施する**: 単発の変更でも (1) 影響範囲の洗い出し、(2) edge case（特殊文字・アポストロフィ・改行・空文字列・Unicode 等）の予想、(3) 既存セル/スクリプトとの相互作用、(4) Colab 実行時の挙動、(5) 同期対象ファイル間の整合性、を必ず確認する。例: `YAHUOKU2_WORKFLOW` を更新する際は「wildcard_text に Python 文字列を壊す文字が含まれていないか」「yahuoku2.json と setup.ipynb 埋め込みの両方で同じ JSON か」「セル4 の他のセクションを破壊していないか」を毎回チェックする。対症療法的な部分修正で先に進めず、根本原因を追って恒久対策を入れる。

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
- **[Hybrid Video] 生成後 Vision QA は通知のみ（自動 reject/退避しない）**: 動画は重く再生成コストが高いため、`_inspect_video_frame` が high-confidence の対象破綻を検出しても Discord に警告するだけ。画像 bridge のスワイプレビュー Web サーバ・自動モザイク・approved 振り分けは動画 bridge には入れない（重い・別工程。出品前モザイクは手動）。`ENABLE_VIDEO_QA=False` で無効化可。
- **[Hybrid Video] `/learn` `/distill` の Drive ファイルは動画専用名**: `video_learned_examples.json` / `video_distilled_knowledge.json`（画像 bridge の `learned_examples.json` / `distilled_knowledge.json` と別ファイル）。`_video_good_examples` は揮発バッファ + Drive 永続化（直近 50 件ローテート）。
- **[Hybrid Video] Claude 4 機能は `claude-haiku-4-5-20251001` + `asyncio.to_thread`**: `video_refine_prompt`（refusal/エラー時は原文フォールバック）・`analyze_reference_image_video`・`_inspect_video_frame`・`distill_video_examples`。同期 SDK なので必ず `to_thread` 経由。`refusal` stop_reason は原文/pass にフォールバックして生成を止めない。

### 統合 Discord Bridge（Z-Image Turbo × HiDream）

`synbai_discord_bridge_unified.ipynb` / `synbai_discord_bridge_unified_setup.ipynb` は、既存の Z-Image bridge と HiDream bridge を **1 本の ComfyUI（8188）** に統合し、**チャンネル別に `/engine` で切替**できるノート。既存 2 本（`synbai_discord_bridge.ipynb` / `synbai_discord_bridge_hidream.ipynb`）はロールバック先として残す。

| 項目 | 設計 |
|---|---|
| 生成方式 | **ジェネレータ `_gen_unified_bridge.py` / `_gen_unified_bridge_setup.py` が真実のソース**（`_gen_yahuoku3.py` 方式）。ノート直編集しない。Z-Image bridge をベースに HiDream エンジンを `_hd` リネームで注入する文字列変換。 |
| アーキ | **ルーティング方式**：91KB の `chat_turn`（Z-Image）と `chat_turn_hidream` を**両方温存**し、`on_message` で `_resolve_engine(channel_id)` により振り分け。会話エンジンを 1 本にマージしない（バグ最小）。 |
| エンジン状態 | `_engine_by_channel`（揮発）+ `_resolve_engine` + `/engine z_image\|hidream`。切替時にそのチャンネルの会話履歴 (`_get_history` / `_get_history_hd`) を clear。 |
| 顔 LoRA | **エンジン別レジストリ `FACE_LORAS`**（cell1）+ `_face_lora_by_channel`（ネスト `{engine:name}`）+ `/face` `/face_list`。Z-Image は `generate_yahuoku → _make_yahuoku_wf(face_lora=) → _inject_trigger(face_trigger=)` に配線（file 差替＋trigger 同期、`zitpussy,`/`anus,` は常に維持）。HiDream は `_DEFAULT_FACE_LORA` を差し替え。 |
| HiDream 注入 | HiDream cell4（WF/生成/learn/distill）+ cell5 の `_ch_ok` 直前まで（会話 infra）+ `_reply_image`（→`_reply_image_hd`）を 1 セルに注入。bot/tree/on_message/on_ready/bot.start は注入しない（Z-Image 側に一本化）。衝突は `_submit_workflow_hd` / `_drive_share_link_hd` / learn・distill 系 `_hd` 等にリネーム。 |
| スラッシュ | Z-Image 側 + 移設 HiDream 4 個（`/generate /free /lora_add /lora_clear`）+ 新規 `/engine /face /face_list` = 計 24（名前重複なし）。`/queue /cancel /learn /distill /ref` は Z-Image 側を共用。 |
| Drive/bundle/パス | `synbai/unified_bridge/` / `unified_bridge_bundle.tar.zst` / `/content/synbai_unified/ComfyUI`（既存名・既存 ComfyUI と非共有）。モデルは Z-Image+HiDream を 1 つの models tree に（VAE `ae.safetensors` は共用 1 ファイル）。 |
| commit | **`COMFYUI_COMMIT="HEAD"` + テストゲート**。実機 L4 で yahuoku WF と HiDream WF の両方が成功する commit を確認後にハッシュへピン。`873de5f`/`f8acd9c40` 不可。 |
| 既知の未完（フォローオン） | ① HiDream 生成は `_reply_image_hd` 直返信で、画像 bridge の検品→スワイプ→**自動モザイク**→approved パイプラインを通らない（出品前は `/bulk_mosaic` で手動、または将来 `_normalize_results` で汎用化）。② 顔 LoRA のチャット(NL)選択 `set_face_lora` ツールは未追加（`/face` スラッシュでカバー）。③ HiDream 顔 LoRA は `_DEFAULT_FACE_LORA` グローバルでチャンネル別でない。 |
| 検証 | 生成後に各 code cell を `compile(..., PyCF_ALLOW_TOP_LEVEL_AWAIT)` + pyflakes（未定義名ゼロ＝`np` の文字列アノテ偽陽性のみ）+ スラッシュ名重複ゼロ + bot/on_message 単一を確認済み。**実機 runtime 検証は未実施**（Colab L4 で R1 ゲート→両エンジン生成→`/engine`/`/face` 切替）。 |

してはいけないこと:
- **[Unified Bridge] ノート直編集せず `_gen_unified_bridge.py` / `_gen_unified_bridge_setup.py` を編集して再生成する**: 末尾の `compile(..., PyCF_ALLOW_TOP_LEVEL_AWAIT)`+`json.load` 検証（IPython マジック `!`/`%` は検証時 `pass` 読み替え、top-level `await bot.start()` のため flag 必須）が通ることを確認。setup と bridge の cell1 共有設定（`DRIVE_KIND`/`PROJECT_DIR`/`COMFY_DIR`/`BUNDLE_NAME`）を必ず一致させる。
- **[Unified Bridge] ルーティング方式を「単一 chat_turn にマージ」へ作り替えない**: `chat_turn`（Z-Image）と `chat_turn_hidream`（HiDream）は別物として温存し `on_message` で `_resolve_engine` 振り分け。マージすると 91KB の実績エンジンを壊すリスク。`_engine_by_channel`/`_resolve_engine` を単一固定に戻さない。
- **[Unified Bridge] HiDream 注入の `_hd` リネームを崩さない / bot 部を二重注入しない**: HiDream cell5 の `_ch_ok` 以降（intents/bot/tree/on_message/on_ready/bot.start）は注入しない（Z-Image 側に一本化）。`_submit_workflow`→`_submit_workflow_hd` 等の衝突リネーム一覧（`_gen_unified_bridge.py` の `RENAMES`）を削らない。learn/distill の Drive ファイルはエンジン別（`learned_examples.json` vs `hidream_*`）を維持。
- **[Unified Bridge] 顔 LoRA 配線（cell4 の face_lora）を消さない**: `_make_yahuoku_wf(face_lora=)` の file 差替と `_inject_trigger(face_trigger=)` の trigger 同期はセット。`zitpussy,`/`anus,`（Node46 トリガー）を常に残す分岐を消さない。`FACE_LORAS` のエンジン別構造・`_face_lora_by_channel` のネスト `{engine:name}`（エンジン間漏れ防止）を単層に潰さない。
- **[Unified Bridge] Drive/bundle/ComfyUI を既存ノートと共有しない**: `synbai/unified_bridge/` / `unified_bridge_bundle.tar.zst` / `/content/synbai_unified/ComfyUI`。`comfyui_bundle.tar.zst`/`hidream_bundle.tar.zst`/`/content/ComfyUI` を再利用しない。8188 ポート排他。
- **[Unified Bridge] `COMFYUI_COMMIT` を実機確認前にピンしない / `873de5f` にしない**: Z-Image(lumina2/Qwen3) と HiDream(QuadrupleCLIPLoader) の両ノードを持つ新しめ commit が必要。`873de5f` は HiDream ノード無し、`f8acd9c40` は comfy_aimdo バグ。HEAD で実機検証→成功ハッシュをピン。
- **[Unified Bridge] HiDream 生成エラーを握り潰さない（2026-06-12 修正）**: `_execute_tool_hd` の `generate_hidream` は失敗時に例外を投げず error 文字列を return するが、`chat_turn_hidream` は生成ツール後「1ターン1生成」で即 `break` するためその文字列を Discord に送らず**「⏳ の後 沈黙」＝無反応**になっていた。修正として generate ループを try/except 化し失敗を `❌ HiDream 生成失敗: …` で必ず送信、加えて `on_message` のエンジン分岐を try/except 化し `❌ 会話エラー…` を送信。この 2 つの try/except を消さない（消すと無反応バグ再発）。HiDream 生成失敗の真因は通常 **HiDream モデル未配置（`synbai/unified_bridge/ComfyUI/models/` に diffusion/text_encoders/vae が無い）** か **R1 commit に HiDream ノードが無い**で、このエラー表示で切り分ける。
- **[Unified Bridge] HiDream 画像パスは `output_dir`（=`OUTPUT_BASE/{today}`）で組む（2026-06-12 実機修正）**: ComfyUI は cell3 で `--output-directory {OUTPUT_BASE}/{today}` 起動するため、`_wait_for_completion_image_hd` のフォールバックパスを `OUTPUT_BASE/...` → `output_dir/...`（Z-Image cell5 と同じ）に修正。`OUTPUT_BASE` 直下で組むと **「画像ファイルがありません」**になる。`output_dir` を `OUTPUT_BASE` に戻さない。
- **[Unified Bridge] HiDream 会話の tool_call タグ無し JSON を拾う（2026-06-12 実機修正）**: Hermes が `generate_hidream` を `<tool_call>` タグ無しの生 JSON で出力し `_parse_hermes_tool_calls_hd` が拾えず**「会話で⏳が出ず生成されない」**実機バグ。対策 3 点を消さない: ① パーサに裸 JSON フォールバック（最初の `{` から `_try_parse_one_hd` の Extra-data 分割で本体抽出、`"name"`+`"arguments"` 条件）② `_strip_tool_calls_hd` で本文から裸 JSON 除去 ③ few-shot に「必ず `<tool_call>` で囲む・提案/選択肢禁止・即 generate_hidream」追加。HiDream 初回生成はモデルロード（TE 13.8GB+diffusion）で数分（コールドロード遅延）＝待てば出る。
- **[Unified Bridge] LoRA はファイル名選択 + トリガーマップ（2026-06-13）**: `FACE_LORAS`（登録名方式）を廃し、cell1 の **`LORA_TRIGGERS`（filename→trigger）** + `_lora_by_channel`（ch→{engine:{file,strength}}）+ ヘルパー（`_list_lora_files`/`_match_lora_file` 部分一致最短/`_resolve_lora_trigger` 完全or stem/`_set_channel_lora`/`_get_channel_lora`/`_engine_face_lora`）に一般化。**`/lora <ファイル名|一部> [strength]`** と **`/lora_list`** で loras フォルダの .safetensors をチャンネル・エンジン別に選択。選択 LoRA が `LORA_TRIGGERS` に在ればプロンプトへトリガー自動注入。Z-Image は `_make_yahuoku_wf(face_lora=)`（node33 file 差替+`_inject_trigger`、zitpussy/anus 維持）、HiDream は `generate_image_discord(face_lora=)`（LoRA チェーン先頭に追加 + trigger をプロンプト注入、`_execute_tool_hd` が channel の選択を解決して渡す＝HiDream も per-channel 化）。**hiyori_n01**(HiDream 顔)は `LORA_TRIGGERS` にキー=実ファイル名・値=`hiyori_n01` で登録（既定キー `hiyori_n01.safetensors` はユーザーが実ファイル名へ要変更）。`/face`/`/face_list`/`FACE_LORAS`/`_face_*` には戻さない。
- **[Unified Bridge] 自動モザイク楕円は最小限（2026-06-13）**: `MOSAIC_CONFIG['ellipse_scale']` を `1.25`→**`1.05`**（陰部を覆う最小限）。陰部がはみ出すなら cell1 で微増。`mask_shape="ellipse"`/`blur_passes` 等は不変。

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
