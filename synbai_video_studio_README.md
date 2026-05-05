# SYNBAI Video Studio — Wan 2.2 I2V ノートブック

Google Colab L4 GPU 上で **Wan 2.2 Image-to-Video** 動画生成を実行するノートブック群。
既存の `synbai_comfyui.ipynb`（Z-Image Turbo 画像生成）とは**完全に独立**した環境で動作する。

**2 ノートブック構成（Z-Image Turbo と同じパターン）:**
| ノートブック | 役割 | 実行頻度 |
|---|---|---|
| `synbai_video_studio_setup.ipynb` | 初回 / 構成変更時のセットアップ（clone・DL・bundle 作成） | たまに |
| `synbai_video_studio.ipynb` | 毎セッションの動画生成（bundle 展開・モデルコピー・ComfyUI 起動） | 毎回 |

---

## 3 つの生成モード

| モード | 関数 | 用途 |
|---|---|---|
| **Single** | `generate_video()` | 1 枚画像 → 最大約 5 秒の動画 |
| **Chain** | `generate_chained_video()` | 複数プロンプトで連続したシーンを自動連結 |
| **First-Last Frame (FLF)** | `generate_video_flf()` | 開始画像と終了画像の間を補間して動画生成 |

### モード使い分けガイド

```
シーンが 1 つ・プロンプトが 1 つ
  └─ Single モード

複数シーンを連続させたい（ナレーション動画・スライドショー風）
  └─ Chain モード
       ├─ セグメント数 5 以上で警告、8 以上で強い警告が出る
       └─ 各セグメント後に最後のフレームを自動抽出して次の入力に使用

開始画像と終了画像が決まっている（特定ポーズ間の補間・表情変化）
  └─ FLF モード
       └─ 複数ペアをまとめて生成 → storyboard_flf()
```

**Chain vs FLF の選択基準:**

| | Chain | FLF |
|---|---|---|
| 制御点 | 開始画像のみ | 開始 + 終了の両フレーム |
| 向いている用途 | ストーリー進行・カメラ移動 | 変身・ポーズ変化・シーン転換 |
| セグメント数制限 | 実質 7 まで推奨 | 制限なし（各区間独立） |
| VRAM 使用 | セグメント間で `empty_cache` | 各生成独立 |

---

## セットアップ手順

### 前提条件

- Google Colab Pro+ (L4 GPU 24GB 推奨、必須)
- Google Drive に空き容量 40GB 以上（モデル約 30GB + bundle 約 1-2GB）
- HuggingFace アカウント不要（公開リポジトリのみ使用）

### 初回セットアップ（`synbai_video_studio_setup.ipynb`）

1. `synbai_video_studio_setup.ipynb` と `synbai_video_studio.ipynb` を Colab にアップロード
2. **ランタイム → ランタイムのタイプを変更 → L4 GPU** を選択
3. `synbai_video_studio_setup.ipynb` を開く
4. セル 1 を実行: `DRIVE_KIND` を設定（デフォルト `"mydrive"` でほとんどの場合OK）
5. セル 2 を実行: ComfyUI clone + カスタムノード 4 個 + pip install（5〜10 分）
6. セル 3 を実行: モデルを Drive にダウンロード（初回 20〜40 分）
7. セル 4 を実行: `video_studio_bundle.tar.zst` を Drive に作成（2〜5 分）
8. 完了後は `synbai_video_studio.ipynb` に切り替える

### 毎セッション（`synbai_video_studio.ipynb`）— 2 回目以降

1. `synbai_video_studio.ipynb` を Colab で開く → L4 GPU を選択
2. セル 1 を実行: 設定（setup と同じ値を維持）
3. セル 2 を実行: bundle 展開 + pip install + モデルコピー（5〜10 分）
4. セル 3 を実行: ComfyUI 起動 + localtunnel URL 表示（2〜3 分）
5. セル 4 を実行: ヘルパー関数定義（1 秒以内）
6. `*.loca.lt` URL に接続 → Tunnel Password（セル 3 に表示の IPv4）を入力

### Drive フォルダ構成

```
MyDrive/synbai/video_studio/
├── video_studio_bundle.tar.zst      # ComfyUI + カスタムノード bundle（setup が作成）
├── models_cache/                    # モデルキャッシュ（初回のみ DL）
│   ├── wan2.2_i2v_high_noise_14B_Q5_K_M.gguf
│   ├── wan2.2_i2v_low_noise_14B_Q5_K_M.gguf
│   ├── wan2.2_ti2v_5B_fp16.safetensors      (存在しない場合は 5B モード無効)
│   ├── wan_2.1_vae.safetensors
│   ├── wan2.2_vae.safetensors
│   ├── umt5_xxl_fp8_e4m3fn_scaled.safetensors
│   └── clip_vision_h.safetensors
└── outputs/
    ├── single/                      # generate_video() の出力先
    ├── chained/                     # generate_chained_video() の出力先
    └── flf/                         # generate_video_flf() の出力先
```

### 構成変更時（モデル追加・カスタムノード更新など）

`synbai_video_studio_setup.ipynb` の該当セルを再実行して bundle を再作成する。
次回の `synbai_video_studio.ipynb` 実行時に自動的に新しい bundle が適用される。

---

## API リファレンス

### `generate_video()`

```python
result = generate_video(
    image_path   = "/path/to/image.png",   # 入力画像（PNG/JPG）
    positive_prompt = "...",               # ポジティブプロンプト
    negative_prompt = None,                # None で既定のネガティブプロンプトを使用
    model        = "a14b",                 # "a14b" | "ti2v-5b"
    resolution   = "832x480",             # "832x480" | "1280x720"
    duration_sec = 5,                      # 生成秒数（内部で Wan 2.2 フレーム数に変換）
    seed         = -1,                     # -1 でランダム
    output_prefix = "single/video",        # Drive 保存先のプレフィックス
)
# 戻り値: {"video_path", "model_used", "generation_time_sec", "resolution", "seed", "metadata"}
```

### `generate_chained_video()`

```python
result = generate_chained_video(
    initial_image_path = "/path/to/start.png",
    prompts = [
        "scene 1 prompt",
        "scene 2 prompt",
        "scene 3 prompt",
    ],
    negative_prompt = None,
    model        = "a14b",
    resolution   = "832x480",
    duration_sec = 5,
    seed         = -1,
    seed_strategy = "increment",          # "increment" | "fixed"
    output_dir   = None,                  # None で自動生成
)
# 戻り値: {"final_video_path", "segment_paths", "total_generation_time_sec", "segments_count"}
```

**セグメント数の目安:**
- 3〜4 個: 推奨（約 15〜20 秒の動画）
- 5〜7 個: 警告あり、VRAM 注意
- 8 個以上: 強い警告、チェーンを分割して個別生成を検討

### `generate_video_flf()`

```python
result = generate_video_flf(
    start_image_path = "/path/to/start.png",
    end_image_path   = "/path/to/end.png",
    positive_prompt  = "...",
    negative_prompt  = None,
    resolution       = "832x480",
    duration_sec     = 5,
    seed             = -1,
    output_prefix    = "flf/video",
)
# 戻り値: {"video_path", "generation_time_sec", "resolution", "seed"}
```

### `generate_storyboard_flf()`

```python
result = generate_storyboard_flf(
    image_paths = [img0, img1, img2, img3],   # N 枚の画像
    prompts     = [prompt_01, prompt_12, prompt_23],  # N-1 個のプロンプト
    resolution  = "832x480",
    duration_sec = 5,
    seed        = -1,
)
# 画像 0→1, 1→2, 2→3 の FLF を生成して連結
# 戻り値: {"final_video_path", "segment_paths", "total_generation_time_sec"}
```

---

## プロンプトテンプレート

Wan 2.2 は英語プロンプトを推奨。自然な動きを引き出すキーワード集:

### EC 商品ターンテーブル

```
cinematic product shot, slow 360-degree rotation, soft studio lighting,
clean white background, high quality, smooth motion
```

### ファッション・モデル歩行

```
fashion model walking towards camera, runway lighting, elegant movement,
smooth camera tracking, high quality, cinematic
```

### 背景・風景のカメラスライド

```
cinematic aerial shot, slow camera pan, natural lighting,
landscape photography, smooth movement, high quality, 4K
```

### ポートレート・表情変化（FLF 推奨）

```
subtle facial expression transition, soft natural lighting, portrait photography,
smooth morphing, high quality, cinematic close-up
```

---

## パフォーマンス目安（L4 GPU / 832×480 / 81 フレーム≒5秒）

| モデル | 生成時間目安 | VRAM 使用量 |
|---|---|---|
| A14B GGUF Q5_K_M (二段) | 約 8〜12 分 | 〜22 GB |
| TI2V-5B fp16 | 約 4〜6 分 | 〜18 GB |

**1280×720 解像度は A14B のみ推奨。** 5B では VRAM が不足する可能性あり。

---

## Z-Image Turbo との連携

Z-Image Turbo（`synbai_comfyui.ipynb`）で生成した画像を Video Studio の入力として使うワークフロー:

1. **Z-Image Turbo** で商品画像・キャラクター画像を生成 → Drive の `SYNBAI_ComfyUI/outputs/` に保存
2. **Video Studio** の `generate_video()` で動画化:
   ```python
   result = generate_video(
       image_path = "/content/drive/MyDrive/SYNBAI_ComfyUI/outputs/2026-05-01/img_001.png",
       positive_prompt = "product rotation, studio lighting, smooth motion",
       model = "a14b",
   )
   ```
3. 生成動画は `synbai/video_studio/outputs/single/` に保存される

**注意**: Z-Image Turbo と Video Studio は**同時起動不可**（どちらも ComfyUI が 8188 ポートを使用）。
先にどちらかを終了してから起動すること。

---

## トラブルシューティング

### ComfyUI が起動しない

```
!tail -80 /content/comfyui_video_studio.log
```

ログを確認してエラーメッセージを特定。よくある原因:
- カスタムノードの依存 pip パッケージが競合 → 該当ノードのフォルダを削除して再セットアップ
- VRAM 不足 → L4 以外の GPU では動作不保証

### モデルが見つからない (FileNotFoundError)

Drive の `models_cache/` を確認。ファイルが存在するのに見つからない場合はパスを確認:

```python
import os
print(os.listdir(MODELS_CACHE))
```

### TI2V-5B が "disabled" と表示される

`Comfy-Org/Wan_2.2_ComfyUI_Repackaged` リポジトリに単一 fp16 ファイルが存在しない場合、
自動的に無効化される。A14B モードのみで動作する（`model="a14b"` を使用）。

### 動画がぼやける / 動きが少ない

- positive_prompt に `smooth motion, natural movement` を追加
- `cfg` 値を 5.0〜7.0 の間で試す（セル 4 の `DEFAULT_CFG` を変更）
- seed を変えて数回試す

### チェーン生成でつなぎ目が不自然

- FLF モードに切り替えて各区間を個別制御する
- `duration_sec` を 3〜4 秒に短縮する（フレーム数を減らして一貫性を高める）

### OOM / CUDA out of memory

```python
import torch, gc
gc.collect()
torch.cuda.empty_cache()
```

それでも改善しない場合はランタイムを再起動してセル 1〜4 を再実行。

---

## モデル情報

| モデル | HuggingFace リポジトリ | サイズ |
|---|---|---|
| A14B High Noise GGUF | `bullerwins/Wan2.2-I2V-A14B-GGUF` | ~10 GB |
| A14B Low Noise GGUF | `bullerwins/Wan2.2-I2V-A14B-GGUF` | ~10 GB |
| TI2V-5B fp16 | `Comfy-Org/Wan_2.2_ComfyUI_Repackaged` | ~10 GB |
| VAE (A14B 用) | `Comfy-Org/Wan_2.1_ComfyUI_repackaged` | 0.4 GB |
| VAE (5B 用) | `Comfy-Org/Wan_2.2_ComfyUI_Repackaged` | 0.4 GB |
| テキストエンコーダー | `Comfy-Org/Wan_2.1_ComfyUI_repackaged` | 5.0 GB |
| CLIP Vision | `Comfy-Org/Wan_2.1_ComfyUI_repackaged` | 0.6 GB |

初回合計ダウンロード: **約 30 GB**（2 回目以降は Drive キャッシュから即コピー）
