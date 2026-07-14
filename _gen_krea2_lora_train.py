import json, ast

from _compat_block import COMPAT_SECRETS, COMPAT_DRIVE

cells = []
def md(s):
    cells.append({"cell_type": "markdown", "metadata": {}, "source": s.splitlines(keepends=True)})
def code(s):
    cells.append({"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": s.splitlines(keepends=True)})

def _repl_once(src, old, new, label):
    n = src.count(old)
    assert n == 1, f"[{label}] 置換対象が {n} 件（1 件期待）: {old[:70]!r}"
    return src.replace(old, new, 1)

# ──────────────────────────────────────────────
# Cell 0: Markdown — タイトル・前提・手順
# ──────────────────────────────────────────────
md("""# SYNBAI Krea2 顔 LoRA 学習セットアップ（musubi-tuner）

Krea2 用の顔 LoRA を **kohya-ss/musubi-tuner** で学習するセットアップノート。
25 枚前後が目安（15〜30 の範囲、もっと少なくても学習可）の実写顔写真から「かわいい」日本人女性の顔 LoRA を学習し、統合 Discord Bridge の `/lora` で即使用可能にする。

## なぜ musubi-tuner か（重要）
**Krea2 は Flux ではなく Qwen-Image アーキテクチャ**（Qwen3-VL テキストエンコーダ + Qwen Image VAE、VAE/latent 正規化は Qwen-Image と同一）。
そのため ai-toolkit の `is_flux: true` / `FluxTransformer2DModel` 系では**構造的に読めず**学習できない。
musubi-tuner は Krea2 専用スクリプト（`krea2_train_network.py` / `networks.lora_krea2`）を持ち、**単一 safetensors を変換なしで直接**学習する。

## 学習ベースは Krea2 RAW
musubi 公式は「**RAW で学習 → Turbo に適用**」を推奨（RAW で学習した LoRA は Turbo でもよく効く）。
本ノートは `krea/Krea-2-Raw` の `raw.safetensors`（~24GB bf16）を Drive にDLし、`--fp8_base --fp8_scaled` で実効 ~12.5GB に圧縮して A100 で学習する。
※Turbo で使う LoRA でも学習ベースは RAW が正（実験でも確認済み）。

## HARUKI 確定レシピ（2026-07-05・本ノートの既定値）
HARUKI_MIX 作者 [@ai_haruki3](https://x.com/ai_haruki3/status/2073542073735959027) が公開した Krea2 顔 LoRA の確定設定（AI Toolkit）を本ノート（musubi-tuner）に反映済み。

| 項目 | 値 | 本ノートのパラメータ |
|---|---|---|
| 学習画像 | 25 枚前後 | `dataset/` に配置 |
| ベース | Krea 2 Raw | `RAW_REPO=krea/Krea-2-Raw` |
| Optimizer | **automagic3** | `OPTIMIZER="automagic3"` |
| Timestep | **Sigmoid** | `TIMESTEP_SAMPLING="sigmoid"` |
| Steps | **3000**（最適は 2000〜2750 の中間 ckpt） | `TARGET_STEPS=3000` |
| Save Every | **250 steps** | `SAVE_EVERY_STEPS=250` |
| Resolutions | **1024 のみ** | `RESOLUTION=1024` |
| Batch | 1 | dataset_config.toml |
| LR | 0.0001 | `LR=1e-4` |
| rank | 32 | `RANK=32` |

- **最適 step の選び方**: 3000 まで回すが、ベストは 2000〜2750 の中間チェックポイント。cell8 の**比較モード**（`TEST_COMPARE=True`）で 250 step 毎の ckpt を並べて生成 → 目視でベストを選び、cell1 の `EXPORT_STEP` に記入 → cell7 を再実行でその step をエクスポートする。
- **所要時間**: HARUKI は RTX5090 で約 3 時間。A100 では目安 3〜5 時間。
- **未採用**: HARUKI が「Resolutions 256 × 800 step」も試行中と述べているが、本人テスト中のため本ノートでは未採用（1024 のみ）。

## 前提条件
- **A100 GPU**（40GB VRAM 推奨）。RAW(12B DiT) + fp8 学習で ~12.5GB + 勾配/optimizer
- Google Drive に学習画像を配置済み（`MyDrive/synbai/krea2_lora_train/dataset/`）。25 枚前後が目安（15〜30 の範囲、もっと少なくても学習可）
- 統合 Bridge のセットアップ完了（`synbai/unified_bridge/` に Qwen Image VAE `qwen_image_vae.safetensors` が存在）
- `ANTHROPIC_API_KEY`（Claude 自動キャプション用、任意。未設定なら手動キャプションにフォールバック）
- `HF_TOKEN`（任意。`krea/Krea-2-Raw` が gated の場合に必要。`huggingface.co/krea/Krea-2-Raw` でライセンス同意も済ませておく）

## 必要モデル（全て単一 safetensors、diffusers ディレクトリ不要）
| 役割 | ファイル | 取得 |
|---|---|---|
| DiT (RAW) | `raw.safetensors` (~24GB) | セル5 で `krea/Krea-2-Raw` から Drive にDL |
| Text encoder | `qwen3vl_4b_bf16.safetensors` (~8GB) | セル5 で `Comfy-Org/Qwen3-VL` から Drive にDL（★bf16 必須。ComfyUI の fp8_scaled は musubi で読めない） |
| VAE | `qwen_image_vae.safetensors` | 統合 Bridge の既存ファイルを流用 |

## 学習画像の準備ガイド
- **枚数**: 25 枚前後が目安（15〜30 の範囲、もっと少なくても学習可）。少なすぎると似ない、多すぎると学習時間増大
- **内容**: 同一人物 or 同じ「かわいい」スタイルの日本人女性。正面/斜め/横顔を混ぜると表情の自由度が上がる
- **品質**: 1024px 以上の高解像度写真。ぼけ/ノイズが少ないもの
- **形式**: JPG / PNG / WEBP（セル4 で自動リサイズ）
- **キャプション**: セル4 で Claude 自動生成（`CAPTION_MODE="claude"`）。※実験知見: 自然文でもタグ列挙でも仕上がりに大差なし（既定の Claude 自然文で OK）

## 手順（HARUKI 07-05 レシピ: 3000 step 学習 → 中間 ckpt から最適を選別）
1. Drive の `synbai/krea2_lora_train/dataset/` に学習画像を配置（25 枚前後）
2. セル1〜3 を順に実行（環境構築、5〜10 分）
3. セル4 を実行（データ準備 + 自動キャプション + dataset_config.toml 生成、1〜3 分）
4. セル5 を実行（RAW DiT のDL + テキストエンコーダ/VAE 出力の事前キャッシュ、初回 ~15〜25 分）
5. セル6 を実行（学習開始、A100 で rank=32 / 3000 step ≈ 3〜5 時間。250 step 毎に中間 ckpt を保存）
6. セル7 を実行（**暫定＝最終 ckpt をエクスポート**。この時点では `EXPORT_STEP=0`）
7. セル8 を実行（**比較モード**：250 step 毎の中間 ckpt を先頭プロンプト・固定 seed で並べて生成 → `output/test_samples/compare_*/` で目視選別）
8. **ベスト step**（HARUKI: 2000〜2750 が最適域）を cell1 の `EXPORT_STEP` に記入 → **セル7 のみ再実行**でその step をエクスポート・統合 Bridge へ再配置
9. Colab 切断後は**セル1→2→3→6** を再実行で自動 resume（セル4,5 は再実行不要。キャッシュ済み）

> 学習中のサンプル生成は無効（時間がかかる割に意味が薄い）。step 別の similarity 比較は学習後に cell8 の比較モードで行う。
> 旧知見（06-30 時点）は「1200〜1500 step で十分」だったが、07-05 の HARUKI レシピで **3000 step 学習 + 中間 ckpt 選別**に更新。

⚠️ Civitai は Krea2 のオンライン学習に未対応。Z-Image (Lumina2) の LoRA はアーキテクチャ非互換のため流用不可。
⚠️ ComfyUI を起動しない（8188 不使用）。他ノートと同時実行可能（GPU 共有）。
""")

# ──────────────────────────────────────────────
# Cell 1: 設定
# ──────────────────────────────────────────────
CELL1 = '''# === セル1: 設定 ===
DRIVE_KIND        = "mydrive"           # mydrive | shareddrive | custom
SHARED_DRIVE_NAME = ""
PROJECT_DIR       = "synbai/krea2_lora_train"

if DRIVE_KIND == "shareddrive":
    DRIVE_BASE         = f"/content/drive/Shareddrives/{SHARED_DRIVE_NAME}/{PROJECT_DIR}"
    UNIFIED_BRIDGE_DIR = f"/content/drive/Shareddrives/{SHARED_DRIVE_NAME}/synbai/unified_bridge"
else:
    DRIVE_BASE         = f"/content/drive/MyDrive/{PROJECT_DIR}"
    UNIFIED_BRIDGE_DIR = "/content/drive/MyDrive/synbai/unified_bridge"

# ── 学習パラメータ（HARUKI 2026-07-05 確定レシピ準拠）──
TRIGGER_WORD        = "kira_krea2"      # LoRA のトリガーワード（推論時にプロンプト先頭に付ける）
RANK                = 32                # LoRA rank = network_dim（HARUKI: rank 32。A100=32-64 / L4=8-16）
TARGET_STEPS        = 3000              # 総ステップ数（HARUKI 07-05: 3000 で回し、最適は 2000〜2750 の中間 ckpt。
                                        #   cell8 の比較生成で目視選別 → ベスト step を下の EXPORT_STEP に記入 → cell7 を再実行）
SAVE_EVERY_STEPS    = 250               # 何 step ごとに LoRA ckpt を保存するか（HARUKI: Save Every 250。中間 ckpt から best を選ぶ）
NUM_REPEATS         = 1                 # 1画像あたり繰り返し（総 step は --max_train_steps=TARGET_STEPS で直接指定）
LR                  = 1e-4              # 学習率（HARUKI: 0.0001。automagic3 では自動適応の出発点）
RESOLUTION          = 1024              # 学習解像度（長辺 px）
TIMESTEP_SAMPLING   = "sigmoid"         # タイムステップ分布（HARUKI 07-05: Sigmoid。"shift" に戻すと従来挙動＝DISCRETE_FLOW_SHIFT を使用）
DISCRETE_FLOW_SHIFT = 2.5               # shift 系（"shift"/"krea2_shift"/"flux_shift"）選択時のみ使用（Krea2 推奨 2.5）
EXPORT_STEP         = 0                 # cell7 でエクスポートする step。0=最終 ckpt。例 2500 で `-step00002500` を選択

# ── Optimizer ──
# "automagic3" = Automagic V3（HARUKI 2026-07-05 確定レシピ・推奨）。ostris/ai-toolkit の
#   toolkit/optimizers/automagic3.py（torch のみ・standalone・MIT）。per-param 適応 LR。
#   V2 の lr_bump/min_lr/max_lr 引数は無い＝--optimizer_args を渡さない。fused backward hook のため
#   --max_grad_norm 0 必須・gradient accumulation 1 固定。cell3 が automagic3.py をベンダリングし、cell6 が
#   --optimizer_type musubi_tuner.automagic3.Automagic3 で使う。LR は自動適応の出発点（--learning_rate）。
# "automagic2" = Automagic V2（旧既定・2026-07-02 知見）。--optimizer_args lr_bump/min_lr/max_lr あり。
# "adamw8bit"  = musubi 公式 docs の既定（automagic*.py が取得できない環境の自動フォールバック先）。
OPTIMIZER           = "automagic3"      # "automagic3"（推奨・HARUKI 07-05）/ "automagic2"（旧）/ "adamw8bit"（公式既定）

# ── ベースモデル（RAW を学習。Turbo に適用） ──
RAW_REPO       = "krea/Krea-2-Raw"                  # RAW DiT の HF リポジトリ
RAW_FILE       = "raw.safetensors"                  # RAW DiT のファイル名（~24GB bf16）
# テキストエンコーダは ★bf16 必須（ComfyUI の fp8_scaled は musubi のローダーで読めない＝exit 1 の原因）
TE_REPO        = "Comfy-Org/Qwen3-VL"               # bf16 テキストエンコーダの HF リポジトリ
TE_FILE        = "text_encoders/qwen3vl_4b_bf16.safetensors"  # cell5 で DL（~8.9GB、repo 内サブフォルダ込みパス）
VAE_NAME       = "qwen_image_vae.safetensors"       # 統合 Bridge の既存 VAE を流用

# ── キャプション ──
# ※実験知見: 自然文でもタグ列挙でも仕上がりに大差なし（既定の Claude 自然文で OK）
CAPTION_MODE = "claude"                 # "claude"（Claude Haiku Vision 自動）/ "manual"（空 .txt 作成→手動記入）

# ── Colab Secrets ──
import os
def _secret(name):
    try:
        from google.colab import userdata
        v = userdata.get(name)
        if v:
            return v
    except Exception:
        pass
    return os.environ.get(name, "")

ANTHROPIC_API_KEY = _secret("ANTHROPIC_API_KEY")
HF_TOKEN          = _secret("HF_TOKEN") or _secret("HUGGING_FACE_HUB_TOKEN")

# ── 派生パス（変更不要）──
DATASET_DIR   = f"{DRIVE_BASE}/dataset"            # 元画像を置くフォルダ
PROCESSED_DIR = f"{DRIVE_BASE}/dataset_processed"  # リサイズ+キャプション+キャッシュ
OUTPUT_DIR    = f"{DRIVE_BASE}/output"             # チェックポイント・state
MODELS_CACHE  = f"{DRIVE_BASE}/models_cache"       # RAW DiT のDLキャッシュ
DATASET_TOML  = f"{DRIVE_BASE}/dataset_config.toml"  # musubi データセット設定
DEPLOY_DIR    = f"{UNIFIED_BRIDGE_DIR}/loras/krea2"  # 学習済み LoRA の配置先
OUTPUT_NAME   = f"{TRIGGER_WORD}_krea2"            # musubi output_name（保存ファイル名のベース）

# モデルパス（TE/RAW は Drive cache にDL、VAE は統合 Bridge を流用）
TE_PATH  = f"{MODELS_CACHE}/{TE_FILE}"
VAE_PATH = f"{UNIFIED_BRIDGE_DIR}/ComfyUI/models/vae/{VAE_NAME}"
RAW_PATH = f"{MODELS_CACHE}/{RAW_FILE}"

MUSUBI_DIR    = "/content/musubi-tuner"            # musubi-tuner clone 先
MUSUBI_COMMIT = "HEAD"                             # ★実機で krea2 学習成功を確認後に commit ハッシュへピン

print(f"DRIVE_BASE:    {DRIVE_BASE}")
print(f"実行環境:      {'Colab' if IS_COLAB else 'RunPod（Drive は rclone ブリッジ経由）'}")
print(f"DATASET_DIR:   {DATASET_DIR}")
print(f"OUTPUT_DIR:    {OUTPUT_DIR}")
print(f"TRIGGER_WORD:  {TRIGGER_WORD}")
print(f"RANK={RANK}  TARGET_STEPS={TARGET_STEPS}  SAVE_EVERY_STEPS={SAVE_EVERY_STEPS}  NUM_REPEATS={NUM_REPEATS}  LR={LR}  RESOLUTION={RESOLUTION}")
print(f"TIMESTEP_SAMPLING={TIMESTEP_SAMPLING}" + (f"  shift={DISCRETE_FLOW_SHIFT}" if TIMESTEP_SAMPLING in ("shift", "krea2_shift", "flux_shift") else ""))
_opt_label = {"automagic3": "（Automagic V3・HARUKI 07-05 推奨）", "automagic2": "（Automagic V2・旧既定）"}.get(OPTIMIZER, "（musubi 公式既定）")
print(f"OPTIMIZER:     {OPTIMIZER}{_opt_label}")
print(f"EXPORT_STEP:   {EXPORT_STEP if EXPORT_STEP else '0（最終 ckpt をエクスポート）'}")
print(f"   ※ 総 step は --max_train_steps={TARGET_STEPS} で直接指定（{SAVE_EVERY_STEPS} step ごとに ckpt 保存）")
print(f"RAW DiT:       {RAW_REPO}/{RAW_FILE} → {RAW_PATH}")
print(f"TE(bf16):      {TE_REPO}/{TE_FILE} → {TE_PATH}")
print(f"VAE:           {VAE_PATH}")
print(f"CAPTION_MODE:  {CAPTION_MODE}")
print(f"ANTHROPIC_API: {'設定済み' if ANTHROPIC_API_KEY else '未設定（手動キャプションにフォールバック）'}")
print(f"HF_TOKEN:      {'設定済み' if HF_TOKEN else '未設定（RAW が gated の場合は要設定）'}")
'''

# ── Colab / RunPod 両対応（2026-07-07 Phase 2）──
# 既存の防御的 _secret()（try/except で google.colab を吸収するだけの簡易版）を、
# IS_COLAB 判定 + secrets.env 読み込みを持つ canonical COMPAT_SECRETS に統一する。
# 呼び出し側（ANTHROPIC_API_KEY = _secret("ANTHROPIC_API_KEY") 等、1 引数呼び出し）は
# COMPAT_SECRETS の `_secret(name, default="")` と完全互換のため変更不要。
_CELL1_OLD_SECRET = '''# ── Colab Secrets ──
import os
def _secret(name):
    try:
        from google.colab import userdata
        v = userdata.get(name)
        if v:
            return v
    except Exception:
        pass
    return os.environ.get(name, "")'''
CELL1 = _repl_once(CELL1, _CELL1_OLD_SECRET, COMPAT_SECRETS, 'cell1 _secret → COMPAT_SECRETS')
code(CELL1)

# ──────────────────────────────────────────────
# Cell 2: GPU 確認 + Drive マウント + ディレクトリ + モデル検出
# ──────────────────────────────────────────────
CELL2 = '''# === セル2: GPU 確認 + Drive マウント + ディレクトリ + モデル検出 ===
import subprocess, os

gpu_info = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total",
                           "--format=csv,noheader"], capture_output=True, text=True)
gpu_name = gpu_info.stdout.strip() if gpu_info.returncode == 0 else "不明"
print(f"GPU: {gpu_name}")

vram_mb = 0
try:
    vram_str = subprocess.run(
        ["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
        capture_output=True, text=True
    ).stdout.strip()
    vram_mb = int(vram_str)
except Exception:
    pass

if vram_mb >= 39000:
    print(f"✅ A100 クラス ({vram_mb} MB) — RAW + fp8 で rank {RANK} 学習可能")
elif vram_mb >= 22000:
    print(f"⚠️ L4 クラス ({vram_mb} MB) — RAW(12B) は厳しい。rank≤16 + OOM 時は EPOCHS を下げて検証")
    if RANK > 16:
        print("   💡 OOM の場合は cell1 で RANK=16 に下げて cell6 を再実行")
else:
    print(f"❌ VRAM 不足 ({vram_mb} MB) — Krea2 (12B DiT) の LoRA 学習には最低 24GB 必要")
    print("   ランタイム → ランタイムのタイプを変更 → A100 に設定してください")

___COMPAT_DRIVE_ANCHOR___

for d in [DATASET_DIR, PROCESSED_DIR, OUTPUT_DIR, MODELS_CACHE]:
    os.makedirs(d, exist_ok=True)
    print(f"📁 {d}")

___COMPAT_PULL_ANCHOR___

# ── VAE 検出（統合 Bridge から流用）──
def _find_model(primary, name):
    if os.path.isfile(primary):
        return primary
    # models_cache をフォールバック走査
    cache = f"{UNIFIED_BRIDGE_DIR}/models_cache"
    if os.path.isdir(cache):
        for root, _dirs, files in os.walk(cache):
            if name in files:
                return os.path.join(root, name)
    return None

_vae = _find_model(VAE_PATH, VAE_NAME)
if _vae:
    VAE_PATH = _vae
    print(f"✅ VAE 検出: {os.path.basename(VAE_PATH)} ({os.path.getsize(VAE_PATH)/(1024**3):.2f} GB)")
else:
    print(f"❌ VAE 未検出: {VAE_NAME}")
    print("   統合 Bridge のセットアップを先に実行してください")

# ── テキストエンコーダ(bf16) の有無（DL はセル5）──
if os.path.isfile(TE_PATH):
    print(f"✅ テキストエンコーダ(bf16) 取得済み: {os.path.basename(TE_PATH)} ({os.path.getsize(TE_PATH)/(1024**3):.1f} GB)")
else:
    print(f"ℹ️ テキストエンコーダ(bf16) 未DL（セル5 で {TE_REPO}/{TE_FILE} を取得）")
    print("   ※ ComfyUI の fp8_scaled テキストエンコーダは musubi で読めないため bf16 を使う")

# ── RAW DiT の有無（DL はセル5）──
if os.path.isfile(RAW_PATH):
    print(f"✅ RAW DiT 検出: {os.path.basename(RAW_PATH)} ({os.path.getsize(RAW_PATH)/(1024**3):.1f} GB)")
else:
    print(f"ℹ️ RAW DiT 未DL（セル5 で {RAW_REPO}/{RAW_FILE} を取得します）")

# ── 学習画像チェック ──
images = [f for f in os.listdir(DATASET_DIR)
          if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp", ".bmp"))]
print(f"\\n📷 学習画像: {len(images)} 枚（{DATASET_DIR}）")
if len(images) == 0:
    print("   ⚠️ 画像がありません。Drive の dataset/ フォルダに顔写真を配置してください（25 枚前後が目安。15〜30 の範囲、もっと少なくても学習可）")
elif len(images) < 10:
    print(f"   ⚠️ 画像が少なめ（{len(images)} 枚）。25 枚前後が目安（もっと少なくても学習は可能）")
elif len(images) > 50:
    print(f"   ⚠️ 画像が多め（{len(images)} 枚）。30 枚程度までが目安")
'''

# ── Colab / RunPod 両対応（2026-07-07 Phase 2）──
# drive.mount(...) を canonical COMPAT_DRIVE に置換（Colab は従来どおり、RunPod は rclone 橋渡し）。
_CELL2_OLD_MOUNT_ANCHOR = "___COMPAT_DRIVE_ANCHOR___"
CELL2 = _repl_once(CELL2, _CELL2_OLD_MOUNT_ANCHOR, COMPAT_DRIVE, 'cell2 drive.mount → COMPAT_DRIVE')

# このノート固有の重量物 pull（models_cache=RAW DiT/TE ~32GB は --ignore-existing、
# output/=学習 state は --update）。COMPAT_DRIVE の軽量 pull（session_state.json 等）とは別物。
_CELL2_HEAVY_PULL = '''# ── RunPod: models_cache（RAW DiT/TE, ~32GB）+ output/（state, resume 用）を rclone pull（IS_COLAB=False のみ）──
if not IS_COLAB and DRIVE_KIND == "mydrive":
    _RCLONE_REMOTE_K = globals().get("RCLONE_REMOTE") or os.environ.get("RCLONE_REMOTE", "gdrive")
    _rel_k = DRIVE_BASE.replace("/content/drive/MyDrive/", "")
    if subprocess.run(["which", "rclone"], capture_output=True).returncode == 0:
        print("☁️  RunPod: models_cache（RAW DiT/TE）を rclone pull 中（--ignore-existing、既存はスキップ）...")
        subprocess.run(["rclone", "copy", f"{_RCLONE_REMOTE_K}:{_rel_k}/models_cache", MODELS_CACHE,
                        "--ignore-existing", "--transfers", "4"], check=False, capture_output=True)
        print("☁️  RunPod: output/（ckpt/state、resume 用）を rclone pull 中（--update）...")
        subprocess.run(["rclone", "copy", f"{_RCLONE_REMOTE_K}:{_rel_k}/output", OUTPUT_DIR,
                        "--update", "--transfers", "4"], check=False, capture_output=True)
        print("✅ RunPod: models_cache/output の pull 完了")
    else:
        print("   ⚠️ rclone 不在のため models_cache/output pull スキップ")
elif not IS_COLAB:
    print(f"   ⚠️ DRIVE_KIND={DRIVE_KIND} は RunPod pull 未対応（models_cache/output はスキップ、手動配置してください）")'''
CELL2 = _repl_once(CELL2, "___COMPAT_PULL_ANCHOR___", _CELL2_HEAVY_PULL, 'cell2 heavy pull insert')
code(CELL2)

# ──────────────────────────────────────────────
# Cell 3: musubi-tuner インストール
# ──────────────────────────────────────────────
code('''# === セル3: musubi-tuner インストール ===
import subprocess, os, sys

if os.path.isdir(MUSUBI_DIR):
    print(f"musubi-tuner が既に存在: {MUSUBI_DIR}")
    subprocess.run(["git", "-C", MUSUBI_DIR, "fetch", "origin"], check=False)
    if MUSUBI_COMMIT and MUSUBI_COMMIT != "HEAD":
        subprocess.run(["git", "-C", MUSUBI_DIR, "checkout", MUSUBI_COMMIT, "-f"], check=True)
    else:
        subprocess.run(["git", "-C", MUSUBI_DIR, "pull", "--ff-only"], check=False)
    r = subprocess.run(["git", "-C", MUSUBI_DIR, "rev-parse", "--short", "HEAD"],
                       capture_output=True, text=True)
    print(f"  現在の commit: {r.stdout.strip()}")
else:
    print("musubi-tuner をクローン中...")
    subprocess.run([
        "git", "clone", "--recursive",
        "https://github.com/kohya-ss/musubi-tuner.git", MUSUBI_DIR
    ], check=True)
    if MUSUBI_COMMIT and MUSUBI_COMMIT != "HEAD":
        subprocess.run(["git", "-C", MUSUBI_DIR, "checkout", MUSUBI_COMMIT, "-f"], check=True)
    print("✅ クローン完了")

# ── krea2 サポートの存在チェック（experimental。古い commit だと無い）──
krea2_train = os.path.join(MUSUBI_DIR, "src", "musubi_tuner", "krea2_train_network.py")
if not os.path.isfile(krea2_train):
    print("❌ krea2_train_network.py が見つかりません（krea2 サポート未マージの commit）")
    print("   → cell1 の MUSUBI_COMMIT='HEAD' で最新を取得してください")
    raise FileNotFoundError(krea2_train)
print(f"✅ krea2 学習スクリプト確認: {krea2_train}")

# pip install -e . が musubi の pin（accelerate==1.6.0 / safetensors==0.4.5 /
# huggingface-hub==0.34.3 / transformers==4.57.6 / diffusers==0.32.1 / bitsandbytes /
# toml / Pillow 等）を入れる。これらを後から unpinned で入れて pin を壊さないこと。
print("\\n📦 musubi-tuner をインストール中（pip install -e .）...")
r = subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "-e", MUSUBI_DIR],
                   capture_output=True, text=True)
if r.returncode != 0:
    print(f"⚠️ pip install -e . が一部失敗:\\n{r.stderr[-800:]}")
else:
    print("✅ musubi-tuner インストール完了")

# ── Automagic V2/V3 optimizer を musubi にベンダリング（OPTIMIZER が automagic* のとき）──
# musubi の get_optimizer は importlib で完全修飾クラスパス（sd-scripts 方式）をサポートするため、
# automagic{2|3}.py を musubi の editable パッケージ内に置けば
# `musubi_tuner.automagic3.Automagic3` 等が accelerate launch 含めどこからでも解決できる。
# Automagic = ostris/ai-toolkit の toolkit/optimizers/automagic{2|3}.py（torch のみ・standalone・MIT）。
# commit ピン留めした raw URL で取得（DL 失敗時は cell6 が adamw8bit に自動フォールバック）。
_AUTOMAGIC_URLS = {
    # automagic2: 2026-07-02 まで既定だった V2（lr_bump/min_lr/max_lr 引数あり）
    "automagic2": ("https://raw.githubusercontent.com/ostris/ai-toolkit/"
                   "f63221e577053e86c2a673adec20e43d7b81988d/"
                   "toolkit/optimizers/automagic2.py"),
    # automagic3: HARUKI 2026-07-05 確定レシピの V3（"Automagic 3 rework. Stable in my testing."）
    "automagic3": ("https://raw.githubusercontent.com/ostris/ai-toolkit/"
                   "55ce6570f2e45f16cc5f5ade256e5537bfac53f3/"
                   "toolkit/optimizers/automagic3.py"),
}
if OPTIMIZER in _AUTOMAGIC_URLS:
    import urllib.request
    _am_ver = "3" if OPTIMIZER == "automagic3" else "2"
    _am_dst = os.path.join(MUSUBI_DIR, "src", "musubi_tuner", f"automagic{_am_ver}.py")
    _am_url = _AUTOMAGIC_URLS[OPTIMIZER]
    if os.path.isfile(_am_dst) and os.path.getsize(_am_dst) > 0:
        print(f"✅ Automagic V{_am_ver} 取得済み: {_am_dst}")
    else:
        print(f"📦 Automagic V{_am_ver} optimizer を取得中...")
        try:
            urllib.request.urlretrieve(_am_url, _am_dst)
            if os.path.getsize(_am_dst) > 0:
                print(f"   ✅ 取得完了: {_am_dst} ({os.path.getsize(_am_dst)} bytes)")
            else:
                print(f"   ⚠️ Automagic{_am_ver} 取得失敗（0 byte）→ cell6 は adamw8bit に自動フォールバック")
        except Exception as _e:
            print(f"   ⚠️ Automagic{_am_ver} 取得失敗（{_e}）→ cell6 は adamw8bit に自動フォールバック")

# cell4 の自動キャプション専用（musubi の依存には含まれないので別途）
print("📦 anthropic（自動キャプション用）をインストール中...")
subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "anthropic"],
               capture_output=True, text=True)

# ── lycoris-lora を 2.x に固定（重要・LOUD）──
# musubi の hv_generate_video.py が `from lycoris.kohya import create_network_from_weights`
# を import するが、lycoris-lora 3.x は当該関数を削除済み（Colab 同梱は 3.2.0.post2）。
# 3.x のままだと cell6 が `cannot import name 'create_network_from_weights'` で落ちる。
# 2.x 最終版 2.2.0.post3 が当該関数を持つ（kohya/__init__.py:153 で確認、pure-python で py3.12 可）。
# 既存 3.x を必ず uninstall してから入れる。--no-deps で musubi の pin を巻き戻さない。
print("📦 lycoris-lora を 2.2.0.post3 に固定中（3.x を撤去 → 2.x を導入）...")
subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "lycoris", "lycoris-lora"],
               capture_output=True, text=True)
_ly = subprocess.run([sys.executable, "-m", "pip", "install", "--no-deps",
                      "lycoris-lora==2.2.0.post3"], capture_output=True, text=True)
if _ly.returncode != 0:
    print("⚠️ lycoris-lora 固定インストール失敗:")
    print((_ly.stderr or _ly.stdout or "")[-1500:])
# 実際に関数が import できるか即確認（ここで True が出れば cell6 の import は通る）
_lyv = subprocess.run(
    [sys.executable, "-c",
     "import lycoris; from lycoris.kohya import create_network_from_weights as f; "
     "print('lycoris', getattr(lycoris,'__version__','?'), 'create_network_from_weights=OK')"],
    capture_output=True, text=True)
if "create_network_from_weights=OK" in _lyv.stdout:
    print("   ✅ " + _lyv.stdout.strip())
else:
    print("   ❌ lycoris.kohya.create_network_from_weights が import できません:")
    print((_lyv.stderr or "")[-1500:])

# ── numpy を 1.x に固定（重要）──
# Colab 同梱の scipy/sklearn は numpy 1.x でコンパイルされており、numpy 2.x が入ると
# 'compiled using NumPy 1.x cannot be run in NumPy 2.x' で transformers→musubi import が壊れる。
# musubi は numpy を pin しない（1.x で問題なく動く）ので、ここで 1.x に固定して非互換を排除。
# ※ 旧 cell3 の `--force-reinstall numpy`（2.x 化）が今回のクラッシュ元。絶対に戻さないこと。
print("🔧 numpy を 1.x に固定中（scipy/sklearn とのバイナリ整合）...")
subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "numpy<2"],
               capture_output=True, text=True)

# accelerate のデフォルト設定（単一 GPU、対話プロンプト回避）
acc_dir = os.path.expanduser("~/.cache/huggingface/accelerate")
os.makedirs(acc_dir, exist_ok=True)
with open(os.path.join(acc_dir, "default_config.yaml"), "w") as _f:
    _f.write("\\n".join([
        "compute_environment: LOCAL_MACHINE",
        "distributed_type: 'NO'",
        "downcast_bf16: 'no'",
        "machine_rank: 0",
        "main_training_function: main",
        "mixed_precision: bf16",
        "num_machines: 1",
        "num_processes: 1",
        "use_cpu: false",
        "",
    ]))
print("✅ accelerate デフォルト設定を作成")

# ── import スモークテスト（9GB DL や cache を始める前に依存問題を即顕在化）──
print("\\n🧪 依存関係の import スモークテスト中...")
_smoke_code = (
    "import numpy, scipy, sklearn, transformers; "
    "from lycoris.kohya import create_network_from_weights; "
    "from musubi_tuner.krea2 import krea2_utils; "
    "import musubi_tuner.krea2_train_network; "
)
# automagic2/3 を使うときは optimizer クラスも import 検証（取得できている場合のみ）
if OPTIMIZER in ("automagic2", "automagic3"):
    _am_ver = "3" if OPTIMIZER == "automagic3" else "2"
    _am_cls = "Automagic3" if OPTIMIZER == "automagic3" else "Automagic2"
    if os.path.isfile(os.path.join(MUSUBI_DIR, "src", "musubi_tuner", f"automagic{_am_ver}.py")):
        _smoke_code += f"from musubi_tuner.automagic{_am_ver} import {_am_cls}; "
_smoke_code += (
    "print('SMOKE_OK', 'numpy', numpy.__version__, 'transformers', transformers.__version__)"
)
_smoke = subprocess.run(
    [sys.executable, "-c", _smoke_code],
    cwd=MUSUBI_DIR, capture_output=True, text=True,
)
if _smoke.returncode != 0 or "SMOKE_OK" not in _smoke.stdout:
    print("❌ import スモークテスト失敗（cell5 の前にここで検出）:")
    print(_smoke.stdout[-1500:])
    print("──── stderr（末尾）────")
    print((_smoke.stderr or "")[-4000:])
    raise RuntimeError(
        "依存関係の import に失敗しました。上の stderr を確認してください。"
        "NumPy 非互換なら『ランタイム → セッションを再起動』してから cell3 を再実行してください"
    )
print(f"✅ {_smoke.stdout.strip().splitlines()[-1]}")

import torch
print(f"\\n🔧 PyTorch: {torch.__version__}")
print(f"   CUDA available: {torch.cuda.is_available()}")
if torch.cuda.is_available():
    print(f"   CUDA version: {torch.version.cuda}")
    print(f"   GPU: {torch.cuda.get_device_name(0)}")
else:
    print("❌ CUDA が利用できません。GPU ランタイムを確認してください")
''')

# ──────────────────────────────────────────────
# Cell 4: データ準備（リサイズ + キャプション + dataset_config.toml）
# ──────────────────────────────────────────────
code('''# === セル4: データ準備（リサイズ + キャプション + dataset_config.toml） ===
import os, base64
from PIL import Image

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
images = sorted([f for f in os.listdir(DATASET_DIR)
                 if os.path.splitext(f)[1].lower() in IMAGE_EXTS])

if not images:
    raise FileNotFoundError(
        f"学習画像が見つかりません: {DATASET_DIR}\\n"
        "Drive の dataset/ フォルダに顔写真を配置してください（25 枚前後が目安。15〜30 の範囲、もっと少なくても学習可）"
    )

print(f"📷 {len(images)} 枚の画像を処理します")

resized = 0
for fname in images:
    src = os.path.join(DATASET_DIR, fname)
    stem = os.path.splitext(fname)[0]
    dst = os.path.join(PROCESSED_DIR, f"{stem}.png")

    img = Image.open(src).convert("RGB")
    w, h = img.size
    if max(w, h) > RESOLUTION:
        ratio = RESOLUTION / max(w, h)
        img = img.resize((int(w * ratio), int(h * ratio)), Image.LANCZOS)
    img.save(dst, "PNG")
    resized += 1

print(f"✅ {resized} 枚をリサイズ・PNG 変換 → {PROCESSED_DIR}")

# ── キャプション生成 ──
caption_mode = CAPTION_MODE
if caption_mode == "claude" and not ANTHROPIC_API_KEY:
    print("⚠️ ANTHROPIC_API_KEY 未設定 → 手動キャプションモードにフォールバック")
    caption_mode = "manual"

processed_images = sorted([f for f in os.listdir(PROCESSED_DIR) if f.endswith(".png")])
captioned = 0
skipped = 0

if caption_mode == "claude":
    print("\\n🤖 Claude Haiku Vision で自動キャプション生成中...")
    import anthropic
    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

    for fname in processed_images:
        txt_path = os.path.join(PROCESSED_DIR, os.path.splitext(fname)[0] + ".txt")
        if os.path.isfile(txt_path) and os.path.getsize(txt_path) > 0:
            skipped += 1
            continue

        img_path = os.path.join(PROCESSED_DIR, fname)
        with open(img_path, "rb") as f:
            img_data = base64.standard_b64encode(f.read()).decode("utf-8")

        try:
            resp = client.messages.create(
                model="claude-haiku-4-5-20251001",
                max_tokens=300,
                messages=[{
                    "role": "user",
                    "content": [
                        {"type": "image", "source": {
                            "type": "base64", "media_type": "image/png", "data": img_data}},
                        {"type": "text", "text": (
                            "Describe this photo for face-focused LoRA training in ONE natural English sentence. "
                            "You MUST describe ALL of the following so the LoRA learns ONLY the face, not these variable elements: "
                            "1) hair style and color (e.g. shoulder-length black hair, wavy brown hair) "
                            "2) clothing in detail (e.g. white cotton blouse with round collar, navy cardigan) "
                            "3) background/setting (e.g. indoor cafe, outdoor park with trees) "
                            "4) lighting (e.g. warm afternoon light, soft studio lighting) "
                            "5) expression (e.g. gentle smile, neutral expression) "
                            "Do NOT describe face shape or facial features — those should be learned by the trigger word only. "
                            "Example: 'a Japanese woman with shoulder-length black hair and soft smile, "
                            "wearing a white cotton blouse, sitting in a bright cafe, natural daylight from window, "
                            "photorealistic, natural skin texture'. "
                            "Do NOT start with 'A photo of' or 'This image shows'."
                        )}
                    ]
                }]
            )
            caption = resp.content[0].text.strip()
            caption = f"{TRIGGER_WORD}, {caption}"

            with open(txt_path, "w", encoding="utf-8") as f:
                f.write(caption)
            captioned += 1
            print(f"  ✅ {fname}: {caption[:80]}...")
        except Exception as e:
            print(f"  ❌ {fname}: {e}")
            with open(txt_path, "w", encoding="utf-8") as f:
                f.write(f"{TRIGGER_WORD}, a cute Japanese woman, photorealistic")
            captioned += 1

elif caption_mode == "manual":
    print("\\n📝 手動キャプションモード: 空の .txt ファイルを作成します")
    for fname in processed_images:
        txt_path = os.path.join(PROCESSED_DIR, os.path.splitext(fname)[0] + ".txt")
        if os.path.isfile(txt_path) and os.path.getsize(txt_path) > 0:
            skipped += 1
            continue
        with open(txt_path, "w", encoding="utf-8") as f:
            f.write(f"{TRIGGER_WORD}, ")
        captioned += 1
    print(f"  → {captioned} 個の .txt を作成しました")
    print(f"  → Drive の {PROCESSED_DIR} で各 .txt を編集してください")
    print(f"  → 形式: '{TRIGGER_WORD}, 英語で被写体の詳細を自然文で記述'")
    print(f"  → 編集完了後にセル5→6 へ進んでください")

print(f"\\n📊 キャプション結果: 生成={captioned} / スキップ(既存)={skipped} / 計={len(processed_images)}")

# ── dataset_config.toml 生成（musubi-tuner 形式）──
toml_text = "\\n".join([
    "[general]",
    f"resolution = [{RESOLUTION}, {RESOLUTION}]",
    'caption_extension = ".txt"',
    "batch_size = 1",
    "enable_bucket = true",
    "bucket_no_upscale = false",
    "",
    "[[datasets]]",
    f'image_directory = "{PROCESSED_DIR}"',
    f"num_repeats = {NUM_REPEATS}",
    "",
])
with open(DATASET_TOML, "w", encoding="utf-8") as f:
    f.write(toml_text)
print(f"\\n✅ dataset_config.toml を生成: {DATASET_TOML}")
print(toml_text)
''')

# ──────────────────────────────────────────────
# Cell 5: RAW DiT のDL + テキストエンコーダ/VAE 出力の事前キャッシュ
# ──────────────────────────────────────────────
code('''# === セル5: RAW DiT + bf16 TE のDL + 事前キャッシュ（TE 出力 + latents） ===
import os, sys, subprocess, shutil
from huggingface_hub import hf_hub_download

def _dl_to_cache(repo, fname, dst, label, token=None):
    """HF からDLして dst に確実に配置（既存は skip）。"""
    if os.path.isfile(dst) and os.path.getsize(dst) > 100 * 1024**2:
        print(f"✅ {label} 取得済み: {dst} ({os.path.getsize(dst)/(1024**3):.1f} GB)")
        return
    print(f"⬇️ {label} をDL中: {repo}/{fname} ...")
    try:
        got = hf_hub_download(repo_id=repo, filename=fname, local_dir=MODELS_CACHE,
                              token=(token or None))
        if os.path.realpath(got) != os.path.realpath(dst):
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(got, dst)
        print(f"✅ DL 完了: {dst} ({os.path.getsize(dst)/(1024**3):.1f} GB)")
    except Exception as e:
        print(f"❌ {label} のDLに失敗: {e}")
        print(f"   → {repo} が gated の場合は huggingface.co でライセンス同意し、")
        print(f"      Colab Secrets に HF_TOKEN を設定して cell1→5 を再実行してください")
        raise

def _run_step(cmd, label):
    """サブプロセス実行。失敗時は実際の stderr/stdout を表示してから raise（原因隠蔽を防ぐ）。"""
    print(f"\\n▶️ {label} ...")
    r = subprocess.run(cmd, cwd=MUSUBI_DIR, capture_output=True, text=True)
    if r.stdout:
        print(r.stdout[-4000:])
    if r.returncode != 0:
        print("──── stderr（末尾）────")
        print((r.stderr or "")[-5000:])
        raise RuntimeError(f"{label} に失敗 (exit {r.returncode})。上の stderr を確認してください")
    print(f"✅ {label} 完了")

# ── 1) RAW DiT を Drive にDL（初回のみ。~24GB）──
_dl_to_cache(RAW_REPO, RAW_FILE, RAW_PATH, "RAW DiT", token=HF_TOKEN)

# ── 2) bf16 テキストエンコーダを Drive にDL（~8GB。fp8_scaled は musubi で読めない）──
_dl_to_cache(TE_REPO, TE_FILE, TE_PATH, "テキストエンコーダ(bf16)", token=HF_TOKEN)

# ── 3) テキストエンコーダ出力をキャッシュ ──
te_cache = os.path.join(MUSUBI_DIR, "src", "musubi_tuner", "krea2_cache_text_encoder_outputs.py")
_run_step([sys.executable, te_cache,
           "--dataset_config", DATASET_TOML,
           "--text_encoder", TE_PATH,
           "--batch_size", "1"],
          "テキストエンコーダ出力キャッシュ")

# ── 4) latents をキャッシュ ──
lat_cache = os.path.join(MUSUBI_DIR, "src", "musubi_tuner", "krea2_cache_latents.py")
_run_step([sys.executable, lat_cache,
           "--dataset_config", DATASET_TOML,
           "--vae", VAE_PATH],
          "latents キャッシュ")

print("\\n✅ 事前キャッシュ完了。セル6 で学習を開始してください")
''')

# ──────────────────────────────────────────────
# Cell 6: 学習実行（resume 対応）
# ──────────────────────────────────────────────
code('''# === セル6: 学習実行（resume 対応） ===
import os, sys, glob, subprocess, math

train_script = os.path.join(MUSUBI_DIR, "src", "musubi_tuner", "krea2_train_network.py")
if not os.path.isfile(train_script):
    raise FileNotFoundError(f"krea2_train_network.py が見つかりません: {train_script}")

if not (os.path.isfile(RAW_PATH) and os.path.getsize(RAW_PATH) > 1024**3):
    raise FileNotFoundError(f"RAW DiT が未DLです。セル5 を先に実行してください: {RAW_PATH}")

# ── 学習ステップ数を直接指定（epoch 換算の丸めをなくし、ちょうど TARGET_STEPS 学習する）──
# musubi に --max_train_steps を渡すと epoch に関係なく指定 step だけ学習する。
# 中間チェックポイントは step 境界で保存（--save_every_n_steps=SAVE_EVERY_STEPS）＝HARUKI: Save Every 250。
# best を選ぶため 250 step 毎の LoRA ckpt は全部残す。巨大な state dir は最新付近のみ保持（Drive 肥大防止）。
_n_img = len([f for f in os.listdir(PROCESSED_DIR) if f.lower().endswith(".png")])
_n_img = max(1, _n_img)
_n_ckpts = max(1, TARGET_STEPS // SAVE_EVERY_STEPS)
print(f"📐 画像 {_n_img} 枚 → 学習ステップ数 = {TARGET_STEPS} steps（{SAVE_EVERY_STEPS} step ごとに保存 = "
      f"約 {_n_ckpts} 個の中間 ckpt。cell8 で最適 step を目視選別）")

# ── Optimizer フラグの組み立て（automagic3/2 が取得できていれば優先）──
# Automagic は backward-fused（勾配蓄積後フックで更新→勾配を解放）＝grad clip は無意味な no-op なので
# --max_grad_norm 0 にして混乱を避ける。gradient_accumulation_steps は 1（既定・フックは backward 毎に発火）。
# mixed_precision bf16 は OK（stochastic rounding）、save_state/resume も互換（同一 optimizer 同士のみ）。
# --learning_rate は開始 LR で per-param に自動適応する（進捗バーの lr 表示は実 LR を反映しない）。
#   V3: lr_bump/min_lr/max_lr 引数を持たない＝--optimizer_args を渡さない（渡すと TypeError）。
#   V2: --optimizer_args lr_bump/min_lr/max_lr を渡す（>1e-3 は 1e-6 に強制リセットされる）。
_am3_path = os.path.join(MUSUBI_DIR, "src", "musubi_tuner", "automagic3.py")
_am2_path = os.path.join(MUSUBI_DIR, "src", "musubi_tuner", "automagic2.py")
if OPTIMIZER == "automagic3" and os.path.exists(_am3_path):
    _opt_flags = ["--optimizer_type", "musubi_tuner.automagic3.Automagic3",
                  "--max_grad_norm", "0"]   # V3 は optimizer_args なし
    _effective_opt = "automagic3"
    print("🧠 Optimizer: Automagic V3（HARUKI 07-05・per-param 適応 LR。開始 LR=--learning_rate、進捗バーの lr 表示は実 LR を反映しない）")
elif OPTIMIZER == "automagic2" and os.path.exists(_am2_path):
    _opt_flags = ["--optimizer_type", "musubi_tuner.automagic2.Automagic2",
                  "--optimizer_args", "lr_bump=2e-6", "min_lr=1e-7", "max_lr=3e-4",
                  "--max_grad_norm", "0"]
    _effective_opt = "automagic2"
    print("🧠 Optimizer: Automagic V2（per-param 適応 LR。開始 LR=--learning_rate、進捗バーの lr 表示は実 LR を反映しない）")
else:
    if OPTIMIZER in ("automagic2", "automagic3"):
        print(f"⚠️ automagic{OPTIMIZER[-1]}.py が見つからないため adamw8bit にフォールバック（cell3 を再実行で取得）")
    _opt_flags = ["--optimizer_type", "adamw8bit"]
    _effective_opt = "adamw8bit"

# ── 既存 state を検出して自動 resume（★optimizer が変わった state は非互換＝resume 不可）──
# optimizer の内部 state（adamw8bit の exp_avg 等）は別 optimizer に引き継げない。
# 旧 adamw8bit の state を Automagic2 に resume すると初期化がスキップされ
# KeyError: 'exp_avg_sq_row' で即死する（2026-07-02 実機で確認）。
# 対策: .last_optimizer マーカーで state の出自を追跡し、不一致なら state を退避して新規学習。
# マーカーが無い state はマーカー導入前＝adamw8bit 時代のものとみなす。
resume_args = []
_opt_marker = os.path.join(OUTPUT_DIR, ".last_optimizer")
_prev_opt = None
if os.path.exists(_opt_marker):
    try:
        _prev_opt = open(_opt_marker, encoding="utf-8").read().strip() or None
    except Exception:
        _prev_opt = None
state_dirs = sorted(glob.glob(os.path.join(OUTPUT_DIR, "*-state")))
if state_dirs:
    _state_opt = _prev_opt or "adamw8bit"
    if _state_opt != _effective_opt:
        print(f"⚠️ optimizer 変更を検出（既存 state={_state_opt} → 今回={_effective_opt}）。")
        print("   optimizer の内部 state は非互換のため resume せず新規学習します（旧 state は退避）")
        import time as _time
        _ts = _time.strftime("%y%m%d_%H%M%S")
        for _sd in state_dirs:
            _bak = f"{_sd}.bak_{_state_opt}_{_ts}"
            try:
                os.rename(_sd, _bak)
                print(f"   退避: {os.path.basename(_sd)} → {os.path.basename(_bak)}")
            except Exception as _e:
                print(f"   ⚠️ 退避失敗 {os.path.basename(_sd)}: {_e}（手動で削除/移動してください）")
    else:
        latest_state = state_dirs[-1]
        resume_args = ["--resume", latest_state]
        print(f"📂 既存 state 検出: {os.path.basename(latest_state)} → 自動 resume します")
else:
    print("ℹ️ state なし → 新規学習を開始します")
# これから作る state の出自を記録（退避後は同 optimizer の state しか残らない前提を維持）
os.makedirs(OUTPUT_DIR, exist_ok=True)
with open(_opt_marker, "w", encoding="utf-8") as _f:
    _f.write(_effective_opt)

# ── timestep 分布フラグ（HARUKI 07-05: sigmoid。shift 系選択時のみ discrete_flow_shift を渡す）──
# sigmoid のとき discrete_flow_shift を渡すと無効/警告になり得るため、shift 系に限定する。
_timestep_flags = ["--timestep_sampling", TIMESTEP_SAMPLING, "--weighting_scheme", "none"]
if TIMESTEP_SAMPLING in ("shift", "krea2_shift", "flux_shift"):
    _timestep_flags += ["--discrete_flow_shift", str(DISCRETE_FLOW_SHIFT)]
    print(f"⏱️ timestep_sampling={TIMESTEP_SAMPLING}（discrete_flow_shift={DISCRETE_FLOW_SHIFT}）")
else:
    print(f"⏱️ timestep_sampling={TIMESTEP_SAMPLING}（HARUKI 07-05・discrete_flow_shift は未使用）")

cmd = [
    sys.executable, "-m", "accelerate.commands.launch",
    "--num_cpu_threads_per_process", "1",
    "--mixed_precision", "bf16",
    train_script,
    "--dit", RAW_PATH,
    "--vae", VAE_PATH,
    "--dataset_config", DATASET_TOML,
    "--sdpa", "--mixed_precision", "bf16",
    "--fp8_base", "--fp8_scaled",
    "--learning_rate", str(LR),
    "--gradient_checkpointing",
    "--network_module", "networks.lora_krea2",
    "--network_dim", str(RANK),
    "--network_alpha", str(RANK),
    "--max_train_steps", str(TARGET_STEPS),
    "--save_every_n_steps", str(SAVE_EVERY_STEPS),
    "--save_last_n_steps_state", str(SAVE_EVERY_STEPS),
    "--output_dir", OUTPUT_DIR,
    "--output_name", OUTPUT_NAME,
    "--save_state",
    "--seed", "42",
] + _timestep_flags + _opt_flags + resume_args

print(f"\\n🚀 学習を開始します...")
print(f"   DiT(RAW):   {os.path.basename(RAW_PATH)}（fp8_base + fp8_scaled で実効 ~12.5GB）")
print(f"   出力先:     {OUTPUT_DIR}")
print(f"   steps:      {TARGET_STEPS}（{SAVE_EVERY_STEPS} step ごとに Drive 保存 + 最新 state）")
print(f"   予想時間:   A100 で rank={RANK}, {TARGET_STEPS} steps ≈ {max(15, TARGET_STEPS//20)}〜{max(30, TARGET_STEPS//8)} 分")
print(f"\\n   Colab 切断後はこのセルを再実行で自動 resume（state から続行）")
print("=" * 60)

# ── RunPod: OUTPUT_DIR（ckpt/state）を 60 秒間隔で rclone push（IS_COLAB=False のみ、スポット中断対策）──
# ★ 二重起動ガード: cell6 を再実行しても daemon は 1 本しか立たない（globals フラグで判定）。
if not IS_COLAB and DRIVE_KIND == "mydrive" and not globals().get("_krea2_push_started"):
    import threading, time as _krea2_time
    _krea2_push_started = True
    _RCLONE_REMOTE_T = globals().get("RCLONE_REMOTE") or os.environ.get("RCLONE_REMOTE", "gdrive")
    _rel_out = OUTPUT_DIR.replace("/content/drive/MyDrive/", "")
    def _krea2_output_push_loop():
        while True:
            try:
                subprocess.run(["rclone", "copy", OUTPUT_DIR, f"{_RCLONE_REMOTE_T}:{_rel_out}",
                                "--update", "--transfers", "4"], check=False, capture_output=True)
            except Exception:
                pass
            _krea2_time.sleep(60)
    threading.Thread(target=_krea2_output_push_loop, daemon=True).start()
    print("☁️  RunPod: OUTPUT_DIR（ckpt/state）の定期 push デーモンを起動しました（60秒間隔、スポット中断対策）")
elif not IS_COLAB:
    print(f"   ⚠️ DRIVE_KIND={DRIVE_KIND} は RunPod push 未対応（output/ push はスキップ）")

# ライブ表示しつつ出力末尾をリングバッファに保持（失敗時に実エラーを必ず出す）
import collections
_tail = collections.deque(maxlen=250)
proc = subprocess.Popen(cmd, cwd=MUSUBI_DIR, stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT, text=True, bufsize=1)
for _line in proc.stdout:
    print(_line, end="")
    _tail.append(_line)
proc.wait()

if proc.returncode == 0:
    print("\\n" + "=" * 60)
    print("✅ 学習完了！セル7 でエクスポート + 検証を実行してください")
else:
    print("\\n" + "=" * 60)
    print(f"❌ 学習が異常終了しました（exit code: {proc.returncode}）")
    print("──── 出力末尾（実エラー。これを貼ってください）────")
    print("".join(_tail)[-4500:])
    print("──── 対処 ────")
    print("   → CUDA out of memory なら cell1 で RANK を下げて（32→16 等）再実行")
    print("   → ModuleNotFoundError/ImportError なら cell3 を再実行（依存）")
    print("   → Value not in list / 引数エラーなら arg 名を確認")
    print("   → KeyError 'exp_avg_sq_row' なら 別 optimizer の state を resume した非互換（このセルの")
    print("     マーカー検出が自動退避するはず。再発するなら output/ の *-state を手動削除して再実行）")
    print("   → Colab 切断なら このセルを再実行で自動 resume（state から続行）")
''')

# ──────────────────────────────────────────────
# Cell 7: エクスポート + 検証 + 配置
# ──────────────────────────────────────────────
code('''# === セル7: エクスポート + 検証 + 統合 Bridge へ配置 ===
import os, shutil, glob
import re
from datetime import datetime
from safetensors.torch import load_file, save_file

# musubi は {OUTPUT_DIR}/{OUTPUT_NAME}-step{NNNNNNNN}.safetensors（中間）/ {OUTPUT_NAME}.safetensors（最終）に保存
ckpts = sorted(glob.glob(os.path.join(OUTPUT_DIR, f"{OUTPUT_NAME}*.safetensors")))
# state ディレクトリ内の重みは除外
ckpts = [c for c in ckpts if "-state" not in c and os.path.isfile(c)]

if not ckpts:
    raise FileNotFoundError(
        f"学習済み LoRA が見つかりません: {OUTPUT_DIR}/{OUTPUT_NAME}*.safetensors\\n"
        "セル6 の学習が完了してから実行してください"
    )

# ── エクスポート対象の ckpt を選択（EXPORT_STEP > 0 なら該当 step、0 なら最終）──
# lexicographic sort では '{name}.safetensors' が '{name}-step....' より後（'.' > '-'）に来るため
# ckpts[-1] は最終 ckpt になる。EXPORT_STEP 指定時は正確なファイル名で狙い撃つ。
_EXPORT_STEP = int(globals().get("EXPORT_STEP", 0) or 0)
if _EXPORT_STEP > 0:
    _target = os.path.join(OUTPUT_DIR, f"{OUTPUT_NAME}-step{_EXPORT_STEP:08d}.safetensors")
    if not os.path.isfile(_target):
        _avail = []
        for _c in ckpts:
            _m = re.search(r"-step(\\d{8})", os.path.basename(_c))
            _avail.append(f"step{int(_m.group(1))}" if _m else "final")
        raise FileNotFoundError(
            f"EXPORT_STEP={_EXPORT_STEP} の ckpt が見つかりません: {_target}\\n"
            f"   利用可能な ckpt: {', '.join(_avail)}\\n"
            "   cell1 の EXPORT_STEP を上のいずれかに合わせるか、0（最終）にしてください"
        )
    latest_ckpt = _target
    print(f"📦 エクスポート対象（EXPORT_STEP={_EXPORT_STEP}）: {os.path.basename(latest_ckpt)}")
else:
    latest_ckpt = ckpts[-1]
    print(f"📦 エクスポート対象（最終 ckpt）: {os.path.basename(latest_ckpt)}")
size_mb = os.path.getsize(latest_ckpt) / (1024**2)
print(f"   ファイルサイズ: {size_mb:.1f} MB")

# 選択 ckpt の実 step 数（ファイル名 -step######## を優先、無ければ TARGET_STEPS）
_m_step = re.search(r"-step(\\d{8})", os.path.basename(latest_ckpt))
_real_step = int(_m_step.group(1)) if _m_step else int(globals().get("TARGET_STEPS", 0) or 0)

# ── key prefix 検証 ──
print("\\n🔍 LoRA key prefix を検証中...")
state_dict = load_file(latest_ckpt)
keys = list(state_dict.keys())
print(f"   総キー数: {len(keys)}")
for k in keys[:5]:
    print(f"   {k}: {list(state_dict[k].shape)}")

# musubi/kohya 形式 LoRA の prefix
known_prefixes = {"lora_unet", "lora_krea2", "lora_te", "lora_down", "lora_up"}
has_known = any(any(k.startswith(p) for p in known_prefixes) or ".lora_down." in k or ".lora_A." in k
                for k in keys)
if has_known:
    print("\\n✅ musubi/kohya 互換の key prefix を検出 — Krea2 LoRA として有効")
else:
    detected = sorted(set(k.split(".")[0] for k in keys))[:8]
    print(f"\\n⚠️ 未知の key prefix: {detected}")
    print("   → ComfyUI の LoraLoaderModelOnly でロードテストを推奨")

# ── rank 妥当性チェック（state_dict から実 rank 検出）──
actual_ranks = set()
for k, v in state_dict.items():
    if ".lora_down.weight" in k or ".lora_A." in k:
        actual_ranks.add(v.shape[0])
if actual_ranks:
    detected_rank = max(actual_ranks)
    mark = "✅" if detected_rank == RANK else "⚠️"
    print(f"   {mark} 検出 rank={detected_rank}（設定値 {RANK}）")
else:
    print(f"   ℹ️ lora_down/lora_A キーなし（rank 自動検証不可、サイズ {size_mb:.0f} MB）")

# ── メタデータ注入 + リネーム ──
# ★ファイル名に step 数 + タイムスタンプ（YYMMDD_HHMMSS）を入れて毎回ユニークにする。
#   トリガーワードは TRIGGER_WORD のまま（メタ ss_trigger_word / LORA_TRIGGERS で固定）＝変わらない。
#   同名上書き（どれが最新か分からない）と、統合 Bridge の "同名なら skip" による未反映を防ぐ。
_stamp = datetime.now().strftime("%y%m%d_%H%M%S")
export_name = f"{TRIGGER_WORD}_krea2_rank{RANK}_s{_real_step or 'x'}_{_stamp}.safetensors"
export_path = os.path.join(OUTPUT_DIR, export_name)

# 既存メタデータを保持しつつ追記
try:
    from safetensors import safe_open
    base_meta = {}
    with safe_open(latest_ckpt, framework="pt") as _sf:
        base_meta = dict(_sf.metadata() or {})
except Exception:
    base_meta = {}

base_meta.update({
    "ss_base_model_version": "krea2",
    "ss_network_module": "networks.lora_krea2",
    "ss_network_dim": str(RANK),
    "ss_network_alpha": str(RANK),
    "ss_trigger_word": TRIGGER_WORD,
    "ss_max_train_steps": str(_real_step or "?"),
    "ss_optimizer": str(globals().get("OPTIMIZER", "?")),
    "ss_learning_rate": str(LR),
    "ss_resolution": str(RESOLUTION),
    "ss_base_model_name": RAW_FILE,
})

save_file(state_dict, export_path, metadata=base_meta)
print(f"\\n✅ エクスポート完了: {export_name} ({os.path.getsize(export_path)/(1024**2):.1f} MB)")
print(f"   メタデータ: ss_base_model_version=krea2, rank={RANK}, trigger={TRIGGER_WORD}")

# ── 統合 Bridge へ配置 ──
print(f"\\n📤 統合 Bridge の LoRA フォルダへコピー中...")
os.makedirs(DEPLOY_DIR, exist_ok=True)
deploy_path = os.path.join(DEPLOY_DIR, export_name)
shutil.copy2(export_path, deploy_path)
print(f"   ✅ {deploy_path}")

# ── RunPod: DEPLOY_DIR（統合 Bridge の loras/krea2）へ単発 rclone push（IS_COLAB=False のみ）──
if not IS_COLAB and globals().get("DRIVE_KIND") == "mydrive":
    try:
        import subprocess as _sp_export
        _rr_e = globals().get("RCLONE_REMOTE") or os.environ.get("RCLONE_REMOTE", "gdrive")
        _rel_deploy = deploy_path.replace("/content/drive/MyDrive/", "")
        _dst_dir_e = os.path.dirname(_rel_deploy)
        _sp_export.run(["rclone", "copy", deploy_path, f"{_rr_e}:{_dst_dir_e}", "--update"],
                       check=False, capture_output=True, timeout=300)
        print(f"   ☁️  RunPod: {export_name} を rclone push 完了 → {_rr_e}:{_dst_dir_e}")
    except Exception as _e:
        print(f"   ⚠️ RunPod: rclone push 失敗: {_e}")

# cell8（テスト生成）が拾えるよう、今回エクスポートした名前/パスを globals に残す
LAST_EXPORT_NAME = export_name
LAST_EXPORT_PATH = deploy_path

print(f"\\n" + "=" * 60)
print(f"🎉 完了！LoRA が使用可能になりました")
print(f"\\n📋 統合 Bridge での使い方（Krea2 エンジン選択時）:")
print(f"   1. Discord で /engine krea2 → /lora {export_name} [strength]")
print(f"   2. プロンプトに '{TRIGGER_WORD}' トリガーを付けて生成")
print(f"\\n📋 LORA_TRIGGERS への追記（_gen_unified_bridge.py の cell1）:")
print(f"   LORA_TRIGGERS = {{")
print(f"       ...既存エントリ...,")
print(f'       "{export_name}": "{TRIGGER_WORD},",')
print(f"   }}")
print(f"\\n📋 チェックポイント一覧（{OUTPUT_DIR}）:")
for c in ckpts[-5:]:
    print(f"   {os.path.basename(c)} ({os.path.getsize(c)/(1024**2):.1f} MB)")
''')

# ──────────────────────────────────────────────
# Cell 8: テスト画像生成（学習済み LoRA を確認）
# ──────────────────────────────────────────────
code('''# === セル8: テスト画像生成（学習済み LoRA を確認） ===
# 学習中はサンプル生成を無効にしている（軽量・高速化のため）。
# このセルで学習済み LoRA から数枚生成して似具合を確認する。
import os, sys, glob, subprocess, re
from datetime import datetime

# ── テスト設定（自由に変更可）──
TEST_BASE      = "raw"     # "raw"(学習と同じ土台・確実) / "turbo"(8step・実運用と同条件・速い)
TEST_LORA_MULT = 0.8       # LoRA 強度（0.6〜1.0 で振ると良い）
TEST_PROMPTS = [
    f"{TRIGGER_WORD}, a cute Japanese woman smiling at the camera, white blouse, natural daylight, photorealistic, 8k",
    f"{TRIGGER_WORD}, a Japanese woman with a soft gentle expression, outdoor park background, photorealistic",
    f"{TRIGGER_WORD}, portrait of a Japanese woman, studio lighting, looking at camera, photorealistic",
]
# ── 比較モード（HARUKI 07-05「最適は 2000〜2750」を目視選別するため）──
# True: TEST_COMPARE_MIN_STEP 以上の中間 ckpt + 最終 ckpt を、先頭プロンプト 1 本・固定 seed で各 1 枚生成。
#       compare_{stamp}/step{N:05d}.png に並べて保存 → ベスト step を cell1 の EXPORT_STEP に記入 → cell7 再実行。
# False: 従来の単体テスト（cell7 でエクスポートした LoRA を TEST_PROMPTS 全部で生成）。
TEST_COMPARE          = True
TEST_COMPARE_MIN_STEP = 1750   # この step 以上の中間 ckpt を比較対象にする（HARUKI 最適域 2000〜2750 をカバー）
TEST_SEED             = 42     # 比較モードの固定 seed（step 以外の条件を揃える）
TEST_OUT = os.path.join(OUTPUT_DIR, "test_samples")
os.makedirs(TEST_OUT, exist_ok=True)

# ── ベースモデル選択（比較/単体で共通）──
TURBO_PATH = f"{UNIFIED_BRIDGE_DIR}/ComfyUI/models/diffusion_models/krea2_turbo_fp8_scaled.safetensors"
if TEST_BASE == "turbo" and os.path.isfile(TURBO_PATH):
    base_dit, steps, gs, extra = TURBO_PATH, "8", "1", ["--mu", "1.15"]   # Turbo は doc 準拠（fp8 flag 無し）
    print("   ベース: Turbo（8 step・実運用と同条件）")
else:
    base_dit, steps, gs, extra = RAW_PATH, "28", "5.5", ["--fp8_scaled"]  # RAW は学習同様に fp8 量子化
    _fb = "" if TEST_BASE == "raw" else "（Turbo 未検出のため RAW にフォールバック）"
    print(f"   ベース: RAW（28 step・学習と同じ土台）{_fb}")

gen = os.path.join(MUSUBI_DIR, "src", "musubi_tuner", "krea2_generate_image.py")

def _run_gen(prompt, lora, mult, seed, save_dir):
    """1 枚生成。成功で True、失敗で stderr 末尾を表示して False。"""
    cmd = [sys.executable, gen, prompt,
           "--dit", base_dit, "--vae", VAE_PATH, "--text_encoder", TE_PATH,
           "--lora_weight", lora, "--lora_multiplier", str(mult),
           "--steps", steps, "--guidance_scale", gs,
           "--width", str(RESOLUTION), "--height", str(RESOLUTION),
           "--seed", str(seed), "--save_path", save_dir] + extra
    r = subprocess.run(cmd, cwd=MUSUBI_DIR, capture_output=True, text=True)
    if r.stdout:
        print(r.stdout[-1200:])
    if r.returncode != 0:
        print("   ❌ 生成失敗 — stderr 末尾:")
        print((r.stderr or "")[-3000:])
        print("   → OOM なら TEST_BASE='turbo' でなく 'raw'、または cell1 で RESOLUTION を下げる")
        print("   → 引数エラーなら stderr を確認")
        return False
    return True

if TEST_COMPARE:
    # ── 比較モード: 中間 ckpt（step >= TEST_COMPARE_MIN_STEP）+ 最終 ckpt を先頭プロンプト・固定 seed で ──
    _pairs = []   # (step_int, path)
    for _c in glob.glob(os.path.join(OUTPUT_DIR, f"{OUTPUT_NAME}-step*.safetensors")):
        if "-state" in _c:
            continue
        _m = re.search(r"-step(\\d{8})", os.path.basename(_c))
        if _m and int(_m.group(1)) >= TEST_COMPARE_MIN_STEP:
            _pairs.append((int(_m.group(1)), _c))
    _final = os.path.join(OUTPUT_DIR, f"{OUTPUT_NAME}.safetensors")
    if os.path.isfile(_final):
        _pairs.append((10**9, _final))   # 最終は最大 step 扱いで末尾に
    _pairs.sort()
    if not _pairs:
        raise FileNotFoundError(
            f"比較対象の ckpt がありません（step >= {TEST_COMPARE_MIN_STEP} の {OUTPUT_NAME}-step*.safetensors）。\\n"
            "   cell6 の学習が該当 step まで進んでいるか、TEST_COMPARE_MIN_STEP を下げてください"
        )
    _stamp = datetime.now().strftime("%y%m%d_%H%M%S")
    _cmp_dir = os.path.join(TEST_OUT, f"compare_{_stamp}")
    os.makedirs(_cmp_dir, exist_ok=True)
    _prompt = TEST_PROMPTS[0]
    print(f"🔬 比較モード: {len(_pairs)} 個の ckpt を先頭プロンプト・固定 seed={TEST_SEED} で各 1 枚生成")
    print(f"   保存先: {_cmp_dir}")
    ok = 0
    for _step, _lp in _pairs:
        _label = "final" if _step == 10**9 else f"step{_step:05d}"
        _sub = os.path.join(_cmp_dir, _label)
        os.makedirs(_sub, exist_ok=True)
        print(f"\\n🖼️ [{_label}] {os.path.basename(_lp)}（strength {TEST_LORA_MULT}）")
        if _run_gen(_prompt, _lp, TEST_LORA_MULT, TEST_SEED, _sub):
            ok += 1
            print(f"   ✅ 保存: {_sub}")
        else:
            break
    print(f"\\n📂 比較画像 {ok}/{len(_pairs)} 枚: {_cmp_dir}")
    print("   Drive で各 step を見比べてベスト step を選ぶ（HARUKI: 最適は 2000〜2750 の中間）:")
    print("   → ベスト step を cell1 の EXPORT_STEP に記入 → cell7 のみ再実行でその step をエクスポート")
    print("   → 全体的に似が浅い → cell1 の TARGET_STEPS を上げて再学習 / 硬い・崩れる → TEST_LORA_MULT を 0.6〜0.7")
else:
    # ── 単体テスト（cell7 でエクスポートした LoRA を全プロンプトで）──
    # cell7 が globals に残した LAST_EXPORT_PATH を最優先（タイムスタンプ入りで名前が毎回変わるため）。
    # 無ければ DEPLOY_DIR / OUTPUT_DIR から更新時刻が最新のものを拾う。
    _last = globals().get("LAST_EXPORT_PATH")
    if _last and os.path.isfile(_last):
        lora_path = _last
    else:
        _cands = [c for c in glob.glob(os.path.join(DEPLOY_DIR, f"{TRIGGER_WORD}_krea2_rank{RANK}*.safetensors"))]
        if not _cands:
            _cands = [c for c in glob.glob(os.path.join(OUTPUT_DIR, f"{OUTPUT_NAME}*.safetensors"))
                      if "-state" not in c]
        if not _cands:
            raise FileNotFoundError("テストする LoRA が見つかりません。cell7 を先に実行してください")
        lora_path = max(_cands, key=os.path.getmtime)
    print(f"🎨 テスト LoRA: {os.path.basename(lora_path)}（strength {TEST_LORA_MULT}）")

    ok = 0
    for i, p in enumerate(TEST_PROMPTS):
        print(f"\\n🖼️ [{i+1}/{len(TEST_PROMPTS)}] {p[:72]}...")
        if _run_gen(p, lora_path, TEST_LORA_MULT, 1000 + i, TEST_OUT):
            ok += 1
            print(f"   ✅ 保存: {TEST_OUT}")
        else:
            break
    print(f"\\n📂 テスト画像 {ok}/{len(TEST_PROMPTS)} 枚: {TEST_OUT}")
    print("   Drive で開いて似具合を確認:")
    print("   ・似が浅い → cell1 の TARGET_STEPS を上げて再学習（output/ を空にして cell6→7）")
    print("   ・顔は出るが硬い/崩れる → TEST_LORA_MULT を 0.6〜0.7 に下げて再実行")
    print("   ・実運用の速度感を見たい → TEST_BASE='turbo' にして再実行")
''')

# ──────────────────────────────────────────────
# ノートブック組み立て + 書き出し
# ──────────────────────────────────────────────
nb = {
    "nbformat": 4,
    "nbformat_minor": 0,
    "metadata": {
        "colab": {"provenance": [], "gpuType": "A100"},
        "kernelspec": {"display_name": "Python 3", "name": "python3"},
        "accelerator": "GPU",
    },
    "cells": cells,
}

OUTFILE = "synbai_krea2_lora_train_setup.ipynb"

for i, c in enumerate(cells):
    if c["cell_type"] == "code":
        src = "".join(c["source"])
        try:
            ast.parse(src)
        except SyntaxError as e:
            print(f"❌ cell {i} AST エラー: {e}")
            raise

with open(OUTFILE, "w", encoding="utf-8") as f:
    json.dump(nb, f, ensure_ascii=False, indent=1)

# 検証
with open(OUTFILE, "r", encoding="utf-8") as f:
    loaded = json.load(f)
n_cells = len(loaded["cells"])
n_code = sum(1 for c in loaded["cells"] if c["cell_type"] == "code")
n_md = sum(1 for c in loaded["cells"] if c["cell_type"] == "markdown")

# 退行チェック: ai-toolkit / Flux 系が code セルに残っていないこと
# （markdown の「なぜ musubi-tuner か」説明文には FluxTransformer2DModel 等が出てくるので code のみ検査）
# ※ Automagic V2 のピン留め raw URL（ostris/ai-toolkit）には 'ai-toolkit' が正当に含まれるため、
#   'ai-toolkit' の検査は automagic2 の vendoring 行（'automagic' or 'ostris' を含む行）を除外する。
code_src = "".join("".join(c["source"]) for c in loaded["cells"] if c["cell_type"] == "code")
code_lines = code_src.splitlines()
for bad in ["FluxTransformer2DModel", "is_flux", "ai-toolkit", "CONFIG_PATH", "TOOLKIT_DIR"]:
    if bad == "ai-toolkit":
        # automagic2 の取得 URL 行（ostris/ai-toolkit）は許可
        hit = [ln for ln in code_lines
               if bad in ln and "automagic" not in ln and "ostris" not in ln]
        if hit:
            raise AssertionError(f"❌ 退行: code セルに '{bad}' が残っています: {hit[0][:80]!r}")
    elif bad in code_src:
        raise AssertionError(f"❌ 退行: code セルに '{bad}' が残っています")

# Colab/RunPod 互換チェック（2026-07-07 Phase 2）:
#   ① トップレベル `from google.colab import ...` が 0 件
#   ② IS_COLAB がどこかの code cell に存在する
#   ③ rclone の実行コマンド呼び出し（['rclone', ...] / ["which","rclone"] 等の引用符付きトークン。
#     コメントや「rclone ブリッジ経由」のような説明文中の裸の単語は対象外）が column 0（無ガード）に無い
import re as _re_check
_RCLONE_TOKEN_RE = _re_check.compile(r"""['"]rclone['"]""")
_top_gcolab = 0
_is_colab_present = False
_rclone_unguarded = []
for i, c in enumerate(loaded["cells"]):
    if c["cell_type"] != "code":
        continue
    src = "".join(c["source"])
    if "IS_COLAB" in src:
        _is_colab_present = True
    for ln in src.split("\n"):
        if ln.startswith("from google.colab import"):
            _top_gcolab += 1
        st = ln.lstrip()
        indent = len(ln) - len(st)
        if not st or st.startswith("#"):
            continue
        if _RCLONE_TOKEN_RE.search(ln) and indent == 0:
            _rclone_unguarded.append((i, ln))
assert _top_gcolab == 0, f"❌ トップレベル google.colab import が残存: {_top_gcolab} 件"
assert _is_colab_present, "❌ IS_COLAB がどの code cell にも存在しません"
assert not _rclone_unguarded, f"❌ rclone 参照が IS_COLAB ガード外（インデント0）: {_rclone_unguarded}"
print("✅ Colab/RunPod 互換チェック OK（google.colab トップレベル import 0 / IS_COLAB 存在 / rclone 参照は全てガード内）")

print(f"✅ {OUTFILE} 生成完了")
print(f"   セル数: {n_cells}（code={n_code}, markdown={n_md}）")
print(f"   全 code cell の AST parse OK")
print(f"   退行チェック OK（Flux/ai-toolkit 系の残存なし）")
