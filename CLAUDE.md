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

**実行順 (Z-Image Turbo)**: 初回は setup → 以降は使用ノートのみ。
**実行順 (Video Studio)**: 初回は `synbai_video_studio_setup.ipynb` → 以降は `synbai_video_studio.ipynb` のみ。
**排他注意**: Z-Image Turbo と Video Studio は同時起動不可（どちらも ComfyUI が 8188 ポートを占有）。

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
| `yahuoku2.json` | `YAHUOKU2_WORKFLOW` | 案件用（LoRA 3枚 + ImpactWildcardProcessor ×2 + Text Concatenate + ModelSamplingAuraFlow shift=3） |

起動後 UI の `Workflow → Open` から読み込み可能。

**`yahuoku2.json` を更新したい時:**
1. ローカル ComfyUI でワークフローを編集 → Export（`yahuoku2.json` 上書き）
2. Claude Code に「yahuoku2 更新したからノート更新して」と依頼（セル4 の `YAHUOKU2_WORKFLOW` を再埋め込み）
3. Drive に `synbai_comfyui_setup.ipynb` を再アップロード → セル4（+ 必要ならセル3）を再実行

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

正規表現 (`re.sub` + `[^']*`) による置換は **禁止**。wildcard_text にアポストロフィが混入すると部分マッチになり、セル内に壊れた文字列が残り `SyntaxError: unmatched ')'` が発生する（2026-04-29 実証済み）。

---

## ファイル構成

```
project_root/
├── CLAUDE.md                              # このファイル
├── synbai_comfyui_setup.ipynb             # Z-Image Turbo セットアップノート（初回・構成変更時）
├── synbai_comfyui.ipynb                   # Z-Image Turbo 使用ノート（毎セッション）
├── synbai_video_studio_setup.ipynb        # Video Studio セットアップノート（初回・構成変更時）
├── synbai_video_studio.ipynb              # Video Studio 使用ノート（動画生成時、毎セッション）
├── synbai_video_workflow_a14b.json        # A14B GGUF 二段サンプリングワークフロー
├── synbai_video_workflow_5b.json          # TI2V-5B 単段ワークフロー
├── synbai_video_workflow_flf.json         # First-Last Frame 補間ワークフロー
├── synbai_video_studio_README.md          # Video Studio 利用者向けガイド
└── README.md                              # (任意) 利用者向けの使い方
```

### セットアップノート (`synbai_comfyui_setup.ipynb`) のセル構造

| # | 種類 | 役割 |
|---|---|---|
| 0 | Markdown | タイトル・実行タイミング・手順 |
| 1 | Code | **設定**: `DRIVE_KIND` / `SHARED_DRIVE_NAME` / `PROJECT_DIR` → `DRIVE_BASE` 自動生成 / `COMFYUI_COMMIT` / `MODELS` / `CUSTOM_NODES` |
| 2 | Code | GPU 確認 + Drive マウント + ComfyUI clone (`-f` checkout) + カスタムノード 11個 clone |
| 3 | Code | モデル DL (aria2、既存スキップ・再開対応) |
| 4 | Code | ワークフロー JSON 配置（`Z_IMAGE_WORKFLOW` + `YAHUOKU2_WORKFLOW` 埋め込み）+ **tar bundle 作成**（`comfyui_bundle.tar.zst`）+ 完了レポート |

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
for name in ['synbai_comfyui.ipynb', 'synbai_comfyui_setup.ipynb', 'synbai_video_studio_setup.ipynb', 'synbai_video_studio.ipynb']:
    json.load(open(name, encoding='utf-8'))
    print(f'valid: {name}')
for name in ['synbai_video_workflow_a14b.json', 'synbai_video_workflow_5b.json', 'synbai_video_workflow_flf.json']:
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

## 既知の制約・注意点

- **Z-Image Turbo で画像が真っ黒になる**: CLIPLoader の type が `lumina2` になっているか確認する。デフォルトのままだと失敗する。
- **T4 で ComfyUI が起動中にクラッシュ・セルが勝手に止まる**: VRAM 不足による OOM。`--lowvram` はデフォルト有効。それでも落ちる場合は FP8 に切替（VRAM プロファイル節参照）。ログは `/content/comfyui.log` に保存される（`!tail -80 /content/comfyui.log` で確認）。
- **BF16 が動かない環境**: T4 16GB では Z-Image Turbo BF16 + Qwen3 encoder (~20GB 合計) で常に OOM 境界。`--lowvram` + FP8 の組み合わせが最も安定する。
- **初回 DL の所要時間**: Z-Image Turbo の全ファイルで約 20GB。aria2 16 並列でも 15〜30 分かかる。2回目以降は Drive から即ロード。
- **Colab セッション制限**: Pro でも 12 時間で切断される。長時間ジョブには不向き。
- **Drive 容量**: モデルを増やすと簡単に 50GB を超える。Drive の空き容量に注意。
- **[Video Studio] TI2V-5B は sharded 版不可**: Wan-AI 公式の TI2V-5B は 3 ファイル分割のため `CheckpointLoaderSimple` / `UNETLoader` に対応しない。Comfy-Org repackaged の単一 fp16 ファイルのみサポート。ファイルが存在しない場合は `TI2V_5B_AVAILABLE=False` にして A14B のみで動作する。
- **[Video Studio] A14B VAE と 5B VAE は別ファイル**: A14B は `wan_2.1_vae.safetensors`、5B は `wan2.2_vae.safetensors`。間違えるとデコードが完全に失敗する。
- **[Video Studio] 初回モデル DL は約 30GB**: Drive キャッシュ後の 2 回目以降は `shutil.copy2` でローカルにコピーするだけ（Drive FUSE 経由の読み込みより約 3〜5 倍高速）。
- **[Video Studio] 8188 ポートは Z-Image Turbo と排他**: ComfyUI を 2 つ同時起動することは不可。Video Studio 使用中は Z-Image Turbo ノートを停止する。
- **[Video Studio] L4 GPU 以外では動作不保証**: A14B GGUF 二段で最大 22GB VRAM を使用する。T4 (16GB) では OOM になる。
- **[Video Studio] UI アクセスは localhost.run (SSH リバーストンネル)**: `*.lhr.life` URL をクリックするだけで ComfyUI が開ける。Tunnel Password 入力は不要。cloudflared は 2026.5 時点で `*.trycloudflare.com` の anonymous アクセスを全バージョン（`2024.12.2` 含む）で 403 ブロックするため使用不可（実機検証済み）。ComfyUI 0.20.1 以降はリモートドメイン（`*.lhr.life`）からのアクセスを CORS でブロックするため、起動コマンドに `--enable-cors-header "*"` が必須（ないと URL は取得できるがブラウザで 403 になる）。
- **[Video Studio] TI2V-5B の可用性は usage ノート cell2 のモデルコピー時に決まる**: `TI2V_5B_AVAILABLE` フラグは usage cell2 がコピー完了後に `wan2.2_ti2v_5B_fp16.safetensors` の存在とサイズ > 0 で判定する。setup cell3 の DL が失敗しても bundle 自体には影響せず、usage 実行時に `TI2V_5B_AVAILABLE=False` となるだけで A14B は引き続き使用可能。
- **[Video Studio] cell3 が `Database upgraded → Stopped server` で即終了する**: ComfyUI が DB マイグレーション直後に silent crash している状態。cell3 が自動で `[diag]` ブロック（ログ末尾 150 行 + 復旧ガイド）を出力するのでエラー内容を確認する。`ImportError` / `ModuleNotFoundError` → setup 再実行。それ以外のエラーなしで `Stopped server` だけ → `COMFYUI_COMMIT` を HEAD → 特定ハッシュにピン止め（Colab で `!git -C /content/synbai_video_studio/ComfyUI rev-parse HEAD` で現在値を確認）。全ログは `!cat /content/comfyui_video_studio.log`。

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
- **`YAHUOKU2_WORKFLOW` 埋め込みに正規表現置換を使わない**: `re.sub(r"YAHUOKU2_WORKFLOW\s*=\s*'[^']*'", ...)` はアポストロフィで部分マッチになりセルが壊れる。必ずアンカーベース置換（上記「埋め込みの正しい方法」参照）を使う。
- **yahuoku2 の PREFIX (Qwen3 指示) を Node 100 (pose+camera) にも書かない**: PREFIX は Node 42 (costume+bg) の wildcard_text 先頭のみ。二重化するとプロンプトが重複し画質が劣化する。逆に SUFFIX は Node 100 の wildcard_text 末尾のみに置く。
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
- **コード・設定・ワークフローを変更したら必ず CLAUDE.md を同時更新する**: 「実装する際は CLAUDE.md も同時に更新する」はすべての変更に適用される。セル構造・ノード構成・CUSTOM_NODES・既知の制約・してはいけないことなど、変更内容に応じた節を追記・修正する。
- **変更・修正・追加するたびに全体のエラー/バグを検査し予想される現象を考えてから実施する**: 単発の変更でも (1) 影響範囲の洗い出し、(2) edge case（特殊文字・アポストロフィ・改行・空文字列・Unicode 等）の予想、(3) 既存セル/スクリプトとの相互作用、(4) Colab 実行時の挙動、(5) 同期対象ファイル間の整合性、を必ず確認する。例: `YAHUOKU2_WORKFLOW` を更新する際は「wildcard_text に Python 文字列を壊す文字が含まれていないか」「yahuoku2.json と setup.ipynb 埋め込みの両方で同じ JSON か」「セル4 の他のセクションを破壊していないか」を毎回チェックする。対症療法的な部分修正で先に進めず、根本原因を追って恒久対策を入れる。

---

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

- ComfyUI: https://github.com/comfyanonymous/ComfyUI
- Z-Image Turbo (公式): https://github.com/Tongyi-MAI/Z-Image
- Z-Image Turbo (ComfyUI 配布): https://huggingface.co/Comfy-Org/z_image_turbo
- ComfyUI 公式 Z-Image 例: https://comfyanonymous.github.io/ComfyUI_examples/z_image/
- ComfyUI-Manager: https://github.com/ltdrdata/ComfyUI-Manager
- comfy_aimdo バグ Issue: https://github.com/Comfy-Org/ComfyUI/issues/13182
