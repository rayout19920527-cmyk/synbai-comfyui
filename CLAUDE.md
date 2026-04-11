# SYNBAI ComfyUI Notebook — CLAUDE.md

> Claude Code で `synbai_comfyui.ipynb` を開発・保守するための仕様書。
> このファイルをプロジェクトルートに置いて `claude` コマンドで編集作業を行う。

---

## プロジェクト概要

Google Colab 上で ComfyUI を起動し、ブラウザから使えるようにする単一ノートブック (`synbai_comfyui.ipynb`)。SYNBAI の画像生成ワークフローで使用する。メインモデルは **Z-Image Turbo** (Alibaba Tongyi Lab, 6B parameters, 8-step inference)。SDXL / Flux など他モデルも後から追加可能な拡張設計。

### 設計原則

1. **単一ファイル完結**: ノートブック1つで全機能を提供。外部設定ファイル不要。
2. **冪等性**: 何度セルを実行しても安全。既存ファイルは自動スキップ。
3. **宣言的モデル管理**: `MODELS` 辞書を書き換えるだけでモデル追加可能。コード変更不要。
4. **Drive 完全永続化**: ComfyUI 本体・モデル・output すべて `/MyDrive/SYNBAI_ComfyUI/` 配下。Colab 切断で何も失わない。
5. **Colab 埋め込み iframe**: トンネル不要。`google.colab.output.serve_kernel_port_as_iframe` で直接 UI 表示。

---

## 技術スタック

| 要素 | 採用 |
|---|---|
| 実行環境 | Google Colab (Python 3 / T4 GPU 以上) |
| 画像生成 | ComfyUI ([comfyanonymous/ComfyUI](https://github.com/comfyanonymous/ComfyUI)) |
| メインモデル | Z-Image Turbo BF16 (Alibaba Tongyi Lab) |
| ノード管理 | ComfyUI-Manager (ltdrdata) |
| ファイル DL | aria2 (16 並列) |
| UI アクセス | Colab iframe (`google.colab.output`) |
| 永続化 | Google Drive マウント |

### ComfyUI バージョンピンニング

**重要**: ComfyUI は `COMFYUI_COMMIT = "873de5f"` で固定する。

- 2026-01-31 の commit `f8acd9c40` で `comfy_aimdo` モジュール依存が混入し、Colab 環境で `ModuleNotFoundError` が発生するようになった。
- `873de5f` はそれ以前かつ Z-Image Turbo 対応後(2025年11月末以降)の安定コミット。
- 新コミットに上げる場合は、Colab T4 環境で `python main.py` が起動することを必ず確認する。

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

### 公式ワークフローの同梱

セル7 (workflow配置セル) で `z_image_turbo_official.json` を `ComfyUI/user/default/workflows/` に自動配置する。起動後 UI の `Workflow → Open` から読み込み可能。

---

## ファイル構成

```
project_root/
├── CLAUDE.md                  # このファイル
├── synbai_comfyui.ipynb       # 開発対象のノートブック
└── README.md                  # (任意) 利用者向けの使い方
```

### ノートブックのセル構造 (順序厳守)

| # | 種類 | 役割 |
|---|---|---|
| 0 | Markdown | タイトル・使い方 |
| 1 | Code | **設定**: `DRIVE_BASE` / `COMFYUI_COMMIT` / `MODELS` / `CUSTOM_NODES` |
| 2 | Code | GPU 確認 + Drive マウント |
| 3 | Code | ComfyUI clone + 指定コミットに checkout + `requirements.txt` |
| 4 | Code | カスタムノードの clone + 各ノードの依存 install |
| 5 | Code | モデル DL (aria2、既存ファイルはスキップ) |
| 6 | Markdown | Z-Image Turbo ワークフロー設定メモ + プロンプト形式 |
| 7 | Code | 公式ワークフロー JSON を `user/default/workflows/` に配置 |
| 8 | Code | ComfyUI 起動 + iframe 表示 |

セルの追加・削除・順序変更は慎重に。ユーザーは「上から順に実行する」前提で使う。

---

## Colab / Drive 前提

- **ルート**: `/content/drive/MyDrive/SYNBAI_ComfyUI/ComfyUI`
- **output 永続化**: ComfyUI 本体が Drive 上にあるため、`output/` への生成画像書き込みは自動的に Drive に反映される。明示的な sync 処理は不要。
- **GPU 前提**: T4 (16GB VRAM) で Z-Image Turbo BF16 がギリギリ動く。余裕を持たせたいなら L4 / A100 を推奨。
- **無料 Colab 不可**: Stable Diffusion 系の実行は Colab 無料枠で制限されている。Colab Pro / Pro+ が実質必須。

---

## 開発コマンド (Claude Code 想定)

Claude Code で編集後、動作確認は Colab 上で行う必要がある(ローカルでは GPU が無い前提)。

### ノートブック JSON のバリデーション

```bash
python -c "import json; json.load(open('synbai_comfyui.ipynb')); print('✅ valid')"
```

### セル内容の一覧表示 (debug 用)

```bash
python -c "
import json
nb = json.load(open('synbai_comfyui.ipynb'))
for i, c in enumerate(nb['cells']):
    src = ''.join(c['source'])[:60].replace('\n', ' ')
    print(f'{i:2d} [{c[\"cell_type\"][:2]}] {src}')
"
```

### Colab 上での実機テスト手順

1. `synbai_comfyui.ipynb` を Google Drive にアップロード
2. Colab で開く → ランタイムを T4 GPU に設定
3. セル1〜7 を順次実行
4. セル7 が起動中のまま下に UI が iframe で出ることを確認
5. UI 上で `Workflow → Browse Templates → Z-Image` を開いて Queue Prompt → 画像生成成功を確認

---

## 拡張パターン

### 新しいモデルを追加する

セル1の `MODELS` 辞書にエントリを追加するだけ。コード本体の変更は不要。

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

セル1の `CUSTOM_NODES` リストに GitHub URL を追加 → セル4 を再実行。

### Civitai モデルの DL

Civitai は API トークンが必要な場合がある。aria2 のヘッダに `Authorization: Bearer <TOKEN>` を追加する拡張が必要。現状の `dl()` 関数を拡張して `headers` 引数を受け取れるようにする。

---

## 既知の制約・注意点

- **Z-Image Turbo で画像が真っ黒になる**: CLIPLoader の type が `lumina2` になっているか確認する。デフォルトのままだと失敗する。
- **BF16 が動かない環境**: 一部の環境(特に低 VRAM)では BF16 がクラッシュする報告あり。その場合は FP8 変種 (`z-image-turbo-fp8-e4m3fn.safetensors`) に差し替える。
- **初回 DL の所要時間**: Z-Image Turbo の全ファイルで約 20GB。aria2 16 並列でも 15〜30 分かかる。2回目以降は Drive から即ロード。
- **Colab セッション制限**: Pro でも 12 時間で切断される。長時間ジョブには不向き。
- **Drive 容量**: モデルを増やすと簡単に 50GB を超える。Drive の空き容量に注意。

---

## してはいけないこと

- **`COMFYUI_COMMIT` を確認なしに master / HEAD に戻さない**: `comfy_aimdo` バグ再発の可能性。
- **ComfyUI フォルダ内のファイルを Python から書き換える**: カスタムノードや ComfyUI 本体のコードは Manager 経由で管理する。ノートブックからパッチを当てる処理は入れない。
- **API キー・認証トークンをノートブックにハードコード**: Civitai / HuggingFace のトークンが必要になったら Colab Secrets (`google.colab.userdata`) 経由で読む。
- **無断で `google.colab.output.serve_kernel_port_as_iframe` 以外のトンネル方式を追加しない**: ユーザーは iframe 方式を希望している。Cloudflare Tunnel / ngrok を足すなら明示的な指示があったときのみ。
- **不適切コンテンツ生成向けのデフォルトワークフロー・LoRA・wildcards をコミットしない**: このノートブックは商用ポスター・一般ビジュアル生成用途。

---

## 今後の拡張候補 (アイデア)

- [ ] Civitai API トークン対応 (`google.colab.userdata` 経由)
- [ ] 起動時に VRAM 使用量を nvidia-smi でモニタリングするセル
- [ ] SYNBAI ThPilot からの画像生成 API 連携 (ComfyUI の `/prompt` エンドポイント叩く)
- [ ] 生成画像を AWS S3 (`synbai-thpilot-uploads`) に自動アップロードするオプション
- [ ] ワークフロー JSON をバージョン管理するための `workflows/` ディレクトリ
- [ ] Prompt テンプレートの外部ファイル化 (`prompts/*.txt`)

実装する際は、この CLAUDE.md も同時に更新する。

---

## 参考リンク

- ComfyUI: https://github.com/comfyanonymous/ComfyUI
- Z-Image Turbo (公式): https://github.com/Tongyi-MAI/Z-Image
- Z-Image Turbo (ComfyUI 配布): https://huggingface.co/Comfy-Org/z_image_turbo
- ComfyUI 公式 Z-Image 例: https://comfyanonymous.github.io/ComfyUI_examples/z_image/
- ComfyUI-Manager: https://github.com/ltdrdata/ComfyUI-Manager
- comfy_aimdo バグ Issue: https://github.com/Comfy-Org/ComfyUI/issues/13182
