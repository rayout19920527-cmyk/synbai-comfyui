import json, ast

from _compat_block import COMPAT_SECRETS, COMPAT_DRIVE


def _repl_once(src, old, new, label):
    n = src.count(old)
    assert n == 1, f'[{label}] 置換対象が {n} 件（1 件期待）: {old[:70]!r}'
    return src.replace(old, new, 1)


cells = []
def md(s):
    cells.append({"cell_type": "markdown", "metadata": {}, "source": s.splitlines(keepends=True)})
def code(s):
    cells.append({"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": s.splitlines(keepends=True)})

# =========================== CELL 0: markdown ===========================
md("""# SYNBAI Discord Bridge — LTX Hakase（フルアダルト会話型）

参考WF `LTX23_OmniNFT_ID-LoRA_SI2V_3Pass_Qwen36VL_Hakase` を **Discord bot 経由スマホ運用** するノート。
画像 bridge / ハイブリッド bridge と同構造（Hermes 会話 + スラッシュ + Claude 補助）。

## 前提
- 先に **`synbai_ltx_hakase_setup.ipynb`** を実行して `ltx_hakase_bundle.tar.zst` とモデル（Drive `models_cache/`）を用意しておくこと。
- **A100 推奨**（LTX 22B + Wan 14B×2 + 35B VLM）。**8188 ポート排他**（Z-Image / HiDream / Video / Hybrid と同時起動不可）。

## 使い方
1. 上記 setup 完了後、このノートを A100 で開く
2. cell1→2→3 を順に実行（bundle 復元 + モデル copy + ComfyUI 起動、~5 分）
3. cell6 まで実行 → Discord bot 起動
4. Discord で **画像 + 台詞音声(wav/mp3) を添付して `/hakase`**、または会話で「この子を可愛く動かして」等

## Colab Secrets（必須/任意）
| Secret | 内容 | 必須 |
|---|---|---|
| `DISCORD_BOT_TOKEN` | Bot トークン | 必須 |
| `DISCORD_CHANNEL_ID`（or `DISCORD_CHANNEL_IDS` カンマ区切り） | 応答チャンネル | 必須 |
| `DISCORD_GUILD_ID` | サーバー ID | 必須 |
| `OPENROUTER_API_KEY` | 会話エンジン Hermes 4（未設定だと会話無効、スラッシュは動く） | 任意 |
| `ANTHROPIC_API_KEY` | Claude 補助（整形/参照/QA、未設定で graceful degrade） | 任意 |
| `XAI_API_KEY` | `/model grok` 用（xAI 直） | 任意 |

## コマンド
`/hakase`（画像+音声+意図で生成）/ `/free`（Claude 整形）/ `/ref`（参照画像分析）/ `/learn` `/distill`（学習）/ `/chat_reset` / `/model`（hermes\\|grok）/ `/set` `/reset` `/show`（チューニング）/ `/queue` `/cancel`
""")

# =========================== CELL 1: 設定 ===========================
C1 = '''# === セル1: 設定 ===
import os
from google.colab import userdata

DRIVE_KIND        = "mydrive"           # mydrive | shareddrive | custom
SHARED_DRIVE_NAME = ""
PROJECT_DIR       = "synbai/ltx_hakase"   # ★ setup と同値
if DRIVE_KIND == "shareddrive":
    DRIVE_BASE = f"/content/drive/Shareddrives/{SHARED_DRIVE_NAME}/{PROJECT_DIR}"
else:
    DRIVE_BASE = f"/content/drive/MyDrive/{PROJECT_DIR}"

HAKASE_ROOT   = "/content/synbai_ltx_hakase"
COMFY_DIR     = f"{HAKASE_ROOT}/ComfyUI"
COMFY_PORT    = 8188
COMFYUI_COMMIT= "HEAD"
WF_NAME       = "LTX23_OmniNFT_ID-LoRA_SI2V_3Pass_Qwen36VL_Hakase.json"

MODELS_CACHE  = f"{DRIVE_BASE}/models_cache"
OUTPUT_BASE   = f"{DRIVE_BASE}/outputs"
BUNDLE_NAME   = "ltx_hakase_bundle.tar.zst"   # ★ setup と同値
BUNDLE_PATH   = f"{DRIVE_BASE}/{BUNDLE_NAME}"
REUSE_CACHE_DIR = "/content/drive/MyDrive/synbai/video_hybrid/models_cache"

WORKFLOW_LOCAL_DIR  = f"{COMFY_DIR}/user/default/workflows"
WORKFLOW_LOCAL_PATH = f"{WORKFLOW_LOCAL_DIR}/{WF_NAME}"
WORKFLOW_DRIVE_DIR  = f"{DRIVE_BASE}/workflows"
WORKFLOW_DRIVE_PATH = f"{WORKFLOW_DRIVE_DIR}/{WF_NAME}"
WORKFLOW_ARCHIVE_DIR= f"{WORKFLOW_DRIVE_DIR}/archive"

LOG_PATH      = "/content/comfyui_hakase.log"

# --- 機能フラグ ---
ENABLE_TUNNEL       = True    # localhost.run デバッグ URL（cell3 が出す）
ENABLE_CLAUDE       = True    # Claude 補助（ANTHROPIC_API_KEY 必要）
ENABLE_VIDEO_QA     = True    # 生成後の代表フレーム Vision QA（通知のみ）
DEBUG_DUMP_WORKFLOW = True    # patched UI / 変換後 api を OUTPUT_BASE/debug/ に保存（切り分け用）
FORCE_RESEED_WORKFLOW = False # True で Drive 永続 WF 復元を skip し bundle のクリーン WF を使う

# --- WF パッチ（setup と同値、bridge 実行時にも適用）---
WAN_NSFW_REMIX   = True
VLM_CHAT_HANDLER = "Qwen2.5-VL"
# AUDIO_PASSTHROUGH=False 既定（2026-06-11 実機）: True(最終VHSを入力音声に差替)は LTX のネイティブ口パク
#   （動画は LTX 生成音声に同期）を壊すため OFF。LTX 生成音声は口パクが合うが日本語はやや再合成的。
#   入力台詞をそのまま使いたい場合のみ True（口パクズレと引き換え）。音声品質の根治は別タスク。
AUDIO_PASSTHROUGH= False
SUPPRESS_SUBTITLES = True
INSTALL_VLM      = True
# 比較動画（Source↔Result の VHS 8199）の保存。既定 True=現行挙動。
# False にすると比較動画の保存を skip（VHS エンコード 1 本分だけ高速化）。
SAVE_COMPARE_VIDEO = True

# --- 高速化: in-graph VLM(35B Qwen3.6 ×2パス + 翻訳)を bypass（既定 True）---
# True: VLM subgraph 7863/7909 を mute + 英プロンプトを CLIPTextEncode 842(Wan)/7927(LTX) に直接注入
#       → 35B ロード+推論+翻訳を skip（16分→~8-11分）。bridge の Hermes が英プロンプトを生成、
#       画像認識は Claude Vision(analyze_reference_image)→Hermes で維持（ANTHROPIC_API_KEY 無しは意図のみ）。
# False: 本家どおり in-graph VLM が入力画像を見て英プロンプト生成（最高忠実度・16分）。
VLM_BYPASS = True
# VLM bypass の対象ノード（解析で確定）
_VLM_MUTE_IDS = [7863, 7909, 7908, 7862, 7912]   # VLM2パス subgraph + ShowText + JoinStringMulti
_PROMPT_INJECT_NODES = [842, 7927]               # Wan positive / LTX positive CLIPTextEncode

# --- WF 注入点（解析で確定）---
NODE_LOADIMAGE   = 837    # LoadImage（入力画像）
NODE_LOADAUDIO   = 779    # LoadAudio（台詞 wav）
NODE_PROMPT_INTENT = [7860, 7910]  # ttN text「Prompt」= 日本語意図（VLM が英訳・英プロンプト化）

# --- 音声プリセット（毎回の音声添付を不要に。LoadAudio に入れる音を差替えるだけ＝WF 非改変）---
# LTX は参照音声が「声質・話し方・口パク」のドライバ。台詞 wav を毎回用意せず済むよう、
# 汎用の喘ぎ/環境音/ボイスを AUDIO_PRESETS_DIR に置けば、音声未添付時に bridge が自動で使う。
# 特定台詞を喋らせたいときは /hakase audio: で添付（preset より優先）。
AUDIO_PRESETS_DIR = f"{DRIVE_BASE}/audio_presets"
AUTO_AUDIO_PRESET = True   # 音声未添付時にプリセットを自動使用。False で音声必須に戻す
# 対応拡張子は cell6 の `_AUDIO_EXTS`（set）を共用。endswith 用に tuple 化して使う。

# --- モデル定義（★ setup と同値。モデル copy と WF NSFW パッチに使用）---
if WAN_NSFW_REMIX:
    _WAN_MODELS = [
        {"repo_id": "FX-FeiHou/wan2.2-Remix",
         "repo_file": "NSFW/Wan2.2_Remix_NSFW_i2v_14b_high_lighting_fp8_e4m3fn_v3.0.safetensors",
         "dest": "diffusion_models/Wan2.2_Remix_NSFW_i2v_14b_high_lighting_fp8_e4m3fn_v3.0.safetensors",
         "wf_replace": "split_files/diffusion_models/wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors",
         "wf_to": "Wan2.2_Remix_NSFW_i2v_14b_high_lighting_fp8_e4m3fn_v3.0.safetensors"},
        {"repo_id": "FX-FeiHou/wan2.2-Remix",
         "repo_file": "NSFW/Wan2.2_Remix_NSFW_i2v_14b_low_lighting_fp8_e4m3fn_v3.0.safetensors",
         "dest": "diffusion_models/Wan2.2_Remix_NSFW_i2v_14b_low_lighting_fp8_e4m3fn_v3.0.safetensors",
         "wf_replace": "split_files/diffusion_models/wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors",
         "wf_to": "Wan2.2_Remix_NSFW_i2v_14b_low_lighting_fp8_e4m3fn_v3.0.safetensors"},
    ]
else:
    _WAN_MODELS = [
        {"repo_id": "Comfy-Org/Wan_2.2_ComfyUI_Repackaged",
         "repo_file": "split_files/diffusion_models/wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors",
         "dest": "diffusion_models/split_files/diffusion_models/wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors"},
        {"repo_id": "Comfy-Org/Wan_2.2_ComfyUI_Repackaged",
         "repo_file": "split_files/diffusion_models/wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors",
         "dest": "diffusion_models/split_files/diffusion_models/wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors"},
    ]
MODELS = _WAN_MODELS + [
    {"repo_id": "Comfy-Org/Wan_2.2_ComfyUI_Repackaged", "repo_file": "split_files/vae/wan_2.1_vae.safetensors",
     "dest": "vae/split_files/vae/wan_2.1_vae.safetensors"},
    {"repo_id": "Comfy-Org/Wan_2.1_ComfyUI_repackaged", "repo_file": "split_files/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors",
     "dest": "text_encoders/split_files/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors"},
    {"repo_id": "Comfy-Org/ltx-2", "repo_file": "split_files/text_encoders/gemma_3_12B_it_fp8_scaled.safetensors",
     "dest": "text_encoders/split_files/text_encoders/gemma_3_12B_it_fp8_scaled.safetensors"},
    {"repo_id": "Comfy-Org/Wan_2.2_ComfyUI_Repackaged", "repo_file": "split_files/loras/wan2.2_t2v_lightx2v_4steps_lora_v1.1_high_noise.safetensors",
     "dest": "loras/split_files/loras/wan2.2_t2v_lightx2v_4steps_lora_v1.1_high_noise.safetensors"},
    {"repo_id": "Comfy-Org/Wan_2.2_ComfyUI_Repackaged", "repo_file": "split_files/loras/wan2.2_t2v_lightx2v_4steps_lora_v1.1_low_noise.safetensors",
     "dest": "loras/split_files/loras/wan2.2_t2v_lightx2v_4steps_lora_v1.1_low_noise.safetensors"},
    {"repo_id": "Kijai/LTX2.3_comfy", "repo_file": "loras/LTX-2.3-OmniNFT-RL-Lora_bf16.safetensors",
     "dest": "loras/loras/LTX-2.3-OmniNFT-RL-Lora_bf16.safetensors"},
    {"repo_id": "TenStrip/LTX2.3_Distilled_Lora_1.1_Experiments", "repo_file": "ltx-2.3-22b-distilled-lora-fro90_ceil72.safetensors",
     "dest": "loras/ltx-2.3-22b-distilled-lora-fro90_ceil72.safetensors"},
    {"repo_id": "TenStrip/LTX2.3-10Eros", "repo_file": "10Eros_v1-fp8mixed_learned.safetensors",
     "dest": "checkpoints/10Eros_v1-fp8mixed_learned.safetensors"},
    {"repo_id": "Lightricks/LTX-2.3", "repo_file": "ltx-2.3-spatial-upscaler-x2-1.1.safetensors",
     "dest": "latent_upscale_models/ltx-2.3-spatial-upscaler-x2-1.1.safetensors"},
]
VLM_MODELS = [
    {"repo_id": "LuffyTheFox/Qwen3.6-35B-A3B-Uncensored-Wasserstein-GGUF", "repo_file": "Qwen3.6-35B-A3B-Uncensored.IQ4_NL.gguf",
     "dest": "LLM/Qwen3.6-35B-A3B-Uncensored.IQ4_NL.gguf"},
    {"repo_id": "LuffyTheFox/Qwen3.6-35B-A3B-Uncensored-Wasserstein-GGUF", "repo_file": "mmproj-Qwen3.6-35B-A3B-Uncensored.f16.gguf",
     "dest": "LLM/mmproj-Qwen3.6-35B-A3B-Uncensored.f16.gguf"},
    {"repo_id": "unsloth/Qwen3.5-9B-GGUF", "repo_file": "Qwen3.5-9B-Q8_0.gguf", "dest": "LLM/Qwen3.5-9B.Q8_0.gguf"},
    {"repo_id": "unsloth/Qwen3.5-9B-GGUF", "repo_file": "mmproj-BF16.gguf", "dest": "LLM/mmproj-BF16.gguf"},
]

# --- 数値チューニング（再ビルド不要・channel override 可）---
# ※ fps は非公開（24 固定）。WF 内で latent 長・conditioning・VHS が結合しており、
#   fps だけを変えると音ズレ/速度異常になるためチューニングキーから外している。
# ※ resolution(WxH 直接指定)は存在しない。res_level（ttN のメガピクセル系レベル値）で制御し、
#   実出力アスペクト比は入力画像から導出される。39≈480p / 64≈720p / 80≈1080p（WF note 準拠）。
HAKASE_TUNING = {
    "duration_sec": 2.0,    # プリセット音声使用時のみ有効（音声を trim する長さ）。
                            #   音声を添付した場合は「音声長+2s」が動画長になり duration は無視される。
                            #   Wan モーションガイドは常に先頭 ~2s のみ。
    "res_level": 64,        # 解像度レベル 39≈480p / 64≈720p / 80≈1080p（64=WF 焼き込み既定=no-op）
    "wan_lightx2v_strength": 1.0,  # Wan lightx2v 4step LoRA(851/850)の強度。既定 1.0=現行挙動維持。
                                   #   NSFW Remix は lightning 焼き込み済み＝二重適用。焦げ/静止時は 0.3 等へ。
    "seed": 0,              # 0/未指定=毎回ランダム seed を自動採番
}
HAKASE_TUNING_SPEC = {
    "duration_sec": ("float", 1.0, 10.0),
    "res_level": ("choice", [39, 64, 80]),
    "wan_lightx2v_strength": ("float", 0.0, 1.0),
    "seed": ("int", 0, 2**31 - 1),
}

# --- 会話エンジン（Hermes 既定 / Grok 切替）---
# _secret() は COMPAT_SECRETS 由来（本セル冒頭で定義済み。Colab userdata / RunPod 環境変数の両対応）
DISCORD_BOT_TOKEN = _secret("DISCORD_BOT_TOKEN")
_ch_single = _secret("DISCORD_CHANNEL_ID")
_ch_multi  = _secret("DISCORD_CHANNEL_IDS")
_ids = []
for _v in [_ch_single] + (_ch_multi.split(",") if _ch_multi else []):
    _v = (_v or "").strip()
    if _v.isdigit():
        _ids.append(int(_v))
DISCORD_CHANNEL_IDS = list(dict.fromkeys(_ids))            # 重複除去
DISCORD_CHANNEL_ID  = DISCORD_CHANNEL_IDS[0] if DISCORD_CHANNEL_IDS else 0
DISCORD_GUILD_ID    = int(_secret("DISCORD_GUILD_ID", "0") or "0")
OPENROUTER_API_KEY  = _secret("OPENROUTER_API_KEY")
ANTHROPIC_API_KEY   = _secret("ANTHROPIC_API_KEY")
XAI_API_KEY         = _secret("XAI_API_KEY")
HAKASE_LLM_MODEL    = _secret("HAKASE_LLM_MODEL", "nousresearch/hermes-4-405b")
GROK_MODEL          = _secret("GROK_MODEL", "grok-4.5")

print("Drive:   ", DRIVE_BASE)
print("ComfyUI: ", COMFY_DIR)
print("bundle:  ", BUNDLE_PATH)
print("channels:", DISCORD_CHANNEL_IDS, "guild:", DISCORD_GUILD_ID)
print("LLM:     ", HAKASE_LLM_MODEL, "(grok:", GROK_MODEL, "XAI:", "set" if XAI_API_KEY else "none", ")")
print("flags:   ", dict(NSFW=WAN_NSFW_REMIX, audio_passthrough=AUDIO_PASSTHROUGH, suppress_subtitles=SUPPRESS_SUBTITLES, VLM=INSTALL_VLM))
if not DISCORD_BOT_TOKEN or not DISCORD_CHANNEL_IDS:
    print("⚠️ DISCORD_BOT_TOKEN / DISCORD_CHANNEL_ID(S) が未設定。Colab Secrets を確認。")
'''
# Colab / RunPod 両対応: userdata import を COMPAT_SECRETS（IS_COLAB 判定 + _secret()）に置換
C1 = _repl_once(C1, 'from google.colab import userdata', COMPAT_SECRETS, 'cell1 userdata import')
code(C1)

# =========================== CELL 2: 環境復元 ===========================
C2 = '''# === セル2: bundle 復元 + ノード更新 + 依存install + モデル copy + WF 復元 ===
import os, subprocess, sys, shutil, json as _json

def _run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)

_apt_updated = [False]
def _apt_install(pkg):
    # best-effort install。RunPod 等はイメージの apt 索引が空のことがあるため
    # 失敗時のみ 1 回だけ apt-get update してリトライする（同一セル内で 2 重 update しない）。
    _r = _run(["apt-get", "install", "-y", "-q", pkg])
    if _r.returncode != 0 and not _apt_updated[0]:
        _run(["apt-get", "-qq", "update"])
        _apt_updated[0] = True
        _r = _run(["apt-get", "install", "-y", "-q", pkg])
    return _r

# GPU 確認（VRAM ベース）
try:
    _r = _run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"], timeout=10)
    if _r.returncode == 0 and _r.stdout.strip():
        _name, _mem = [x.strip() for x in _r.stdout.strip().split(",")]
        _gb = int(_mem) // 1024
        print(f"GPU: {_name} ({_gb} GB)" + ("  OK A100級" if _gb >= 39 else "  ⚠️ 35B VLM+LTX22B は OOM 注意" if _gb >= 22 else "  ⚠️ VRAM 不足"))
except Exception as _e:
    print("GPU check failed:", _e)

from google.colab import drive
drive.mount("/content/drive")
os.makedirs(HAKASE_ROOT, exist_ok=True)
os.makedirs(OUTPUT_BASE, exist_ok=True)

# bundle 復元
if not os.path.exists(f"{COMFY_DIR}/main.py"):
    if not os.path.exists(BUNDLE_PATH):
        raise RuntimeError(f"bundle が見つかりません: {BUNDLE_PATH}\\n先に synbai_ltx_hakase_setup.ipynb を実行してください。")
    if shutil.which("zstd") is None:
        _apt_install("zstd")
    print(f"bundle 展開中: {BUNDLE_PATH} ...")
    _t = _run(["tar", "-I", "zstd", "-xf", BUNDLE_PATH, "-C", HAKASE_ROOT])
    if _t.returncode != 0:
        raise RuntimeError(f"bundle 展開失敗: {(_t.stderr or _t.stdout)[-300:]}")
    print("  展開完了")
else:
    print("ComfyUI 既存（bundle 展開 skip）")

# ComfyUI 本体 + カスタムノード更新（git pull、best-effort）
_run(["git", "-C", COMFY_DIR, "pull", "--ff-only"])
_cn = f"{COMFY_DIR}/custom_nodes"
if os.path.isdir(_cn):
    for _d in os.listdir(_cn):
        _p = os.path.join(_cn, _d)
        if os.path.isdir(os.path.join(_p, ".git")):
            _run(["git", "-C", _p, "pull", "--ff-only"])

# converter ノード存在チェック（API 変換に必須）
_conv = f"{_cn}/comfyui-workflow-to-api-converter-endpoint"
if not os.path.isdir(_conv):
    print("converter node 不在 → clone...")
    _run(["git", "clone", "--depth=1", "https://github.com/SethRobinson/comfyui-workflow-to-api-converter-endpoint.git", _conv])
print("converter node:", "OK" if os.path.isdir(_conv) else "⚠️ 不在")

# ComfyUI 本体 requirements + bridge 依存
print("pip install（ComfyUI + discord.py + openai + anthropic + huggingface_hub + Drive）...")
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-r", f"{COMFY_DIR}/requirements.txt", "--break-system-packages"], check=False)
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--break-system-packages",
                "discord.py", "openai", "anthropic", "huggingface_hub",
                "google-api-python-client", "google-auth", "google-auth-httplib2", "deep-translator", "openai-whisper", "soundfile"], check=False)

# apt ffmpeg
if shutil.which("ffmpeg") is None:
    _apt_install("ffmpeg")

# 各カスタムノード requirements（best-effort）
if os.path.isdir(_cn):
    for _d in os.listdir(_cn):
        _req = os.path.join(_cn, _d, "requirements.txt")
        if os.path.exists(_req):
            _run([sys.executable, "-m", "pip", "install", "-q", "-r", _req, "--break-system-packages"])

# llama-cpp-python は JamePeng フォーク wheel（image_max_tokens 対応）。abetlen 標準で上書きしない。
_pytag = f"cp{sys.version_info.major}{sys.version_info.minor}"
_jp_url = ("https://github.com/JamePeng/llama-cpp-python/releases/download/"
           "v0.3.35-cu128-Basic-linux-20260406/"
           f"llama_cpp_python-0.3.35+cu128.basic-{_pytag}-{_pytag}-linux_x86_64.whl")
print("llama-cpp-python (JamePeng) install...")
_r = _run([sys.executable, "-m", "pip", "install", "--break-system-packages", "--force-reinstall", "--no-deps", "--no-cache-dir", _jp_url])
_chk = _run([sys.executable, "-c", "import llama_cpp"])
print("  llama-cpp:", "OK" if _chk.returncode == 0 else "FAIL（VLM が動かない可能性 / 手動で wheel を）")

# モデル copy（Drive cache → VM）
_models_root = f"{COMFY_DIR}/models"
import threading as _threading
_copy_lock = _threading.Lock()
_copy_done = [0]

def _copy_model(entry, total):
    # 進捗を必ず出す（無言で固まって見えるのを防ぐ）。Drive cache→VM が基本、cache 無ければ HF DL。
    dest_rel = entry["dest"]
    dest_abs = os.path.join(_models_root, dest_rel)
    cache_abs = os.path.join(MODELS_CACHE, dest_rel)
    bn = os.path.basename(dest_rel)
    os.makedirs(os.path.dirname(dest_abs), exist_ok=True)
    def _tick(tag, extra=""):
        with _copy_lock:
            _copy_done[0] += 1
            print(f"  [{_copy_done[0]}/{total}] {tag} {bn} {extra}", flush=True)
    if os.path.exists(dest_abs) and os.path.getsize(dest_abs) > 0:
        _tick("skip(VM既存)"); return True
    if os.path.exists(cache_abs) and os.path.getsize(cache_abs) > 0:
        _gb = os.path.getsize(cache_abs) / (1024**3)
        print(f"  …copy中 {bn} ({_gb:.1f}GB Drive→VM)…", flush=True)
        shutil.copy2(cache_abs, dest_abs); _tick("cache→VM", f"({_gb:.1f}GB)"); return True
    # cache に無ければ HF からDL（first run / cache 未生成）
    try:
        from huggingface_hub import hf_hub_download
        os.makedirs(os.path.dirname(cache_abs), exist_ok=True)
        _stage = os.path.join(MODELS_CACHE, ".hf_stage"); os.makedirs(_stage, exist_ok=True)
        print(f"  …HF DL中 {bn}（Drive cache 未生成。setup を流すと次回 copy のみで速い）…", flush=True)
        _dl = hf_hub_download(repo_id=entry["repo_id"], filename=entry["repo_file"], local_dir=_stage)
        try:
            if os.path.exists(cache_abs): os.remove(cache_abs)
            shutil.move(_dl, cache_abs)
        except Exception:
            shutil.copy2(_dl, cache_abs)
        shutil.copy2(cache_abs, dest_abs); _tick("HF DL→VM"); return True
    except Exception as _e:
        with _copy_lock:
            _copy_done[0] += 1
            print(f"  [{_copy_done[0]}/{total}] ✗ FAIL {bn}: {str(_e)[:160]}", flush=True)
        return False

_all_models = list(MODELS) + (VLM_MODELS if INSTALL_VLM else [])
_total = len(_all_models)
print(f"モデル copy（Drive cache → VM、{_total} 個・合計 ~90GB。FUSE 経由で時間がかかる）...", flush=True)
# 並列 3（Drive 読みを多重化して短縮）。進捗は逐次表示。
from concurrent.futures import ThreadPoolExecutor as _TPE
_miss = []
with _TPE(max_workers=3) as _ex:
    _futs = {_ex.submit(_copy_model, m, _total): m for m in _all_models}
    for _f in _futs:
        if not _f.result():
            _miss.append(_futs[_f]["dest"])
print(f"  モデル: {_total-len(_miss)}/{_total} OK" + (f"  欠落={_miss}" if _miss else ""), flush=True)

# WF 復元（Drive-first。FORCE_RESEED_WORKFLOW で bundle/seed のクリーン WF を使う）
os.makedirs(WORKFLOW_LOCAL_DIR, exist_ok=True)
os.makedirs(WORKFLOW_DRIVE_DIR, exist_ok=True)
if not FORCE_RESEED_WORKFLOW and os.path.exists(WORKFLOW_DRIVE_PATH):
    shutil.copy2(WORKFLOW_DRIVE_PATH, WORKFLOW_LOCAL_PATH)
    print("WF: Drive から復元")
elif os.path.exists(f"{DRIVE_BASE}/{WF_NAME}"):
    shutil.copy2(f"{DRIVE_BASE}/{WF_NAME}", WORKFLOW_LOCAL_PATH)
    shutil.copy2(f"{DRIVE_BASE}/{WF_NAME}", WORKFLOW_DRIVE_PATH)
    print("WF: Drive ルートから seed")
elif os.path.exists(WORKFLOW_LOCAL_PATH):
    print("WF: bundle 内のローカル WF を使用")
else:
    print("⚠️ WF が見つかりません。Drive に置くか setup を実行してください。")

# Drive API 認証（>8MB 動画を共有リンクで返すため）
if not IS_COLAB:
    print("⚠️  RunPod: Colab Drive API 不可、共有リンクは rclone link を使用します")
else:
    try:
        from google.colab import auth as _gauth
        _gauth.authenticate_user()
        print("Drive API 認証 OK")
    except Exception as _e:
        print("Drive API 認証 skip:", str(_e)[:120])

print("\\nセル2 完了。セル3 で ComfyUI を起動します。")
'''
# Colab / RunPod 両対応: drive.mount を COMPAT_DRIVE（rclone 橋渡し）に置換
C2 = _repl_once(
    C2,
    'from google.colab import drive\ndrive.mount("/content/drive")',
    COMPAT_DRIVE,
    'cell2 drive.mount')
code(C2)

# =========================== CELL 3: ComfyUI 起動（非ブロッキング）+ preflight + tunnel ===========================
C3 = '''# === セル3: ComfyUI 起動（非ブロッキング）+ 厳格 preflight + localhost.run ===
import subprocess, sys, threading, time, socket, re, queue, json as _json, urllib.request

for _pat in [f"{COMFY_DIR}/main.py", f"python.*ComfyUI/main.py.*--port.*{COMFY_PORT}"]:
    subprocess.run(["pkill", "-f", _pat], check=False)
time.sleep(1.5)

os.makedirs(OUTPUT_BASE, exist_ok=True)
_args = [sys.executable, f"{COMFY_DIR}/main.py",
         "--listen", "0.0.0.0", "--port", str(COMFY_PORT),
         "--enable-cors-header", "*",
         "--output-directory", OUTPUT_BASE]
_logf = open(LOG_PATH, "w", encoding="utf-8", buffering=1)
# start_new_session=True: cell の Stop(SIGINT) が ComfyUI に伝播しない（bot セル停止後も継続）
comfy_proc = subprocess.Popen(_args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1, cwd=COMFY_DIR, start_new_session=True)
globals()["comfy_proc"] = comfy_proc

def _pump():
    for line in comfy_proc.stdout:
        _logf.write(line)
        print(f"[comfy] {line.rstrip()}", flush=True)
    try: _logf.close()
    except Exception: pass
threading.Thread(target=_pump, daemon=True).start()

def _wait_port(port, timeout=400):
    start = time.time()
    while time.time() - start < timeout:
        if comfy_proc.poll() is not None:
            print(f"ComfyUI exited early: {comfy_proc.returncode} (see {LOG_PATH})"); return False
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try: ok = s.connect_ex(("127.0.0.1", port)) == 0
        finally: s.close()
        if ok:
            print(f"Port {port} ready ({int(time.time()-start)}s)"); return True
        time.sleep(0.5)
    return False

if not _wait_port(COMFY_PORT):
    raise RuntimeError(f"ComfyUI did not open port {COMFY_PORT}. See {LOG_PATH}")

def _http_json(path, timeout=30):
    with urllib.request.urlopen(f"http://127.0.0.1:{COMFY_PORT}{path}", timeout=timeout) as r:
        return _json.loads(r.read().decode("utf-8"))

# preflight: 必要ノードが /object_info にあるか
print("preflight: /object_info ...")
try:
    _oi = _http_json("/object_info", timeout=120)
    _need = ["LoadImage", "LoadAudio", "llama_cpp_model_loader", "Apply Whisper", "DeepTranslatorTextNode",
             "LTXTiledSampler", "VHS_VideoCombine", "UNETLoader", "CheckpointLoaderSimple"]
    _miss = [n for n in _need if n not in _oi]
    print("  missing nodes:", _miss if _miss else "なし（OK）")
except Exception as _e:
    print("  ⚠️ /object_info 取得失敗:", str(_e)[:160])

# converter 疎通（/workflow/convert は POST。存在のみ軽く確認）
try:
    _http_json("/object_info/SaveImage", timeout=15)
    print("preflight: ComfyUI API 応答 OK")
except Exception:
    pass

# localhost.run トンネル（デバッグ UI 用、任意）
if ENABLE_TUNNEL:
    print("localhost.run トンネル...")
    _tun = subprocess.Popen(
        ["ssh", "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
         "-o", "ServerAliveInterval=60", "-o", "ExitOnForwardFailure=yes",
         "-R", f"80:localhost:{COMFY_PORT}", "nokey@localhost.run"],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    _ansi = re.compile(r"\\x1b\\[[0-9;]*[a-zA-Z]")
    _url_re = re.compile(r"https://[a-z0-9-]+\\.lhr\\.life")
    _q = queue.Queue()
    threading.Thread(target=lambda: [_q.put(l) for l in _tun.stdout], daemon=True).start()
    _deadline = time.time() + 120
    while time.time() < _deadline:
        try: line = _q.get(timeout=0.5)
        except queue.Empty: continue
        text = _ansi.sub("", line.rstrip())
        m = _url_re.search(text)
        if m:
            print(f"\\nComfyUI debug URL: {m.group(0)}\\n"); break

# ── RunPod: outputs を rclone で定期 push（IS_COLAB=False 時のみ、copy であって move にしない）──
if not IS_COLAB and DRIVE_KIND == "mydrive" and not globals().get("_rclone_push_started"):
    _rclone_push_started = True
    _RCLONE_REMOTE_P = globals().get("RCLONE_REMOTE") or os.environ.get("RCLONE_REMOTE", "gdrive")
    _rel_p = DRIVE_BASE.replace("/content/drive/MyDrive/", "")
    def _outputs_push_loop():
        while True:
            try:
                subprocess.run(["rclone", "copy", f"{DRIVE_BASE}/outputs",
                                f"{_RCLONE_REMOTE_P}:{_rel_p}/outputs",
                                "--update", "--transfers", "4"],
                               check=False, capture_output=True)
            except Exception:
                pass
            time.sleep(30)
    threading.Thread(target=_outputs_push_loop, daemon=True).start()
    print("   ☁️  RunPod: outputs 定期 push デーモン起動（30秒間隔）")

print("\\nセル3 完了。ComfyUI 稼働中（バックグラウンド）。セル4→5→6 へ。")
'''
code(C3)

# =========================== CELL 4: WF を Drive へ sync ===========================
code('''# === セル4: UI で編集した WF を Drive に保存（任意。archive 付き）===
import os, shutil, time as _time

def sync_hakase_workflow_to_drive():
    if not os.path.exists(WORKFLOW_LOCAL_PATH):
        print("ローカル WF が無い:", WORKFLOW_LOCAL_PATH); return
    os.makedirs(WORKFLOW_DRIVE_DIR, exist_ok=True)
    os.makedirs(WORKFLOW_ARCHIVE_DIR, exist_ok=True)
    if os.path.exists(WORKFLOW_DRIVE_PATH):
        _ts = _time.strftime("%Y%m%d_%H%M%S")
        shutil.copy2(WORKFLOW_DRIVE_PATH, os.path.join(WORKFLOW_ARCHIVE_DIR, f"{_ts}_{WF_NAME}"))
    shutil.copy2(WORKFLOW_LOCAL_PATH, WORKFLOW_DRIVE_PATH)
    print("WF を Drive に保存:", WORKFLOW_DRIVE_PATH)

# UI で WF を編集・保存したら、このセルを実行して Drive に永続化する。
sync_hakase_workflow_to_drive()
''')

# =========================== CELL 5: 生成ヘルパー ===========================
C5 = '''# === セル5: 生成ヘルパー（WF パッチ/注入・UI→API 変換・ガード・generate/dry_run） ===
import os, re, sys, json, time, uuid, shutil, copy, subprocess, requests
import random as _random
import asyncio as _asyncio

COMFY_URL = f"http://127.0.0.1:{COMFY_PORT}"

_VALID_SCHEDULERS = {"simple","normal","karras","beta","ddim_uniform","sgm_uniform",
                     "exponential","linear_quadratic","kl_optimal","bong_tangent","beta57"}

def _safe_name(name, fallback_ext=""):
    base = os.path.basename(name or ""); stem, ext = os.path.splitext(base)
    ext = ext or fallback_ext
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("._") or "file"
    return f"{stem[:80]}_{uuid.uuid4().hex[:8]}{ext.lower()}"

def _copy_input_file(local_path, kind):
    ext = os.path.splitext(local_path)[1]
    name = _safe_name(os.path.basename(local_path), fallback_ext=ext)
    dst = f"{COMFY_DIR}/input/{name}"
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(local_path, dst)
    return name

# 音声プリセット選択（毎回の音声添付を不要に）。round-robin の揮発カウンタ。
_preset_rr = [0]
def _pick_preset_audio(duration_sec):
    """AUDIO_PRESETS_DIR の音声を1本選び、ffmpeg で要求 duration に loop/trim して返す。無ければ None。"""
    d = duration_sec or 2.0
    try:
        files = sorted(f for f in os.listdir(AUDIO_PRESETS_DIR)
                       if f.lower().endswith(tuple(_AUDIO_EXTS)) and os.path.isfile(os.path.join(AUDIO_PRESETS_DIR, f)))
    except Exception:
        files = []
    if not files:
        return None
    src = os.path.join(AUDIO_PRESETS_DIR, files[_preset_rr[0] % len(files)])
    _preset_rr[0] += 1
    out = f"/tmp/preset_{uuid.uuid4().hex[:8]}.wav"
    # -stream_loop -1 で短ければループ、-t {d} で要求秒数に trim。-ar 44100 で統一。
    cmd = ["ffmpeg", "-y", "-stream_loop", "-1", "-i", src, "-t", str(float(d)),
           "-ar", "44100", "-ac", "2", out]
    try:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception as _e:
        print(f"[preset] ffmpeg 失敗（{os.path.basename(src)}）: {str(_e)[:160]}")
        return None
    if not (os.path.exists(out) and os.path.getsize(out) > 0):
        return None
    print(f"[preset] 音声プリセット使用: {os.path.basename(src)} → {float(d):.1f}s")
    return out

def _assert_comfy_up():
    try:
        requests.get(f"{COMFY_URL}/system_stats", timeout=10).raise_for_status()
    except Exception:
        raise RuntimeError("ComfyUI(8188) に接続できません。cell3 を実行して起動してください。")

# ---------- WF パッチ（setup と同じ品質パッチ: NSFW Wan / chat_handler / audio passthrough / subtitle）----------
def _all_node_lists(wf):
    lists = [wf.get("nodes", [])]
    for sg in wf.get("definitions", {}).get("subgraphs", []):
        lists.append(sg.get("nodes", []))
    return lists

def _patch_hakase_ui(wf, prompt_en=None, session_id=None, tuning=None):
    t = dict(HAKASE_TUNING); t.update(tuning or {})
    lists = _all_node_lists(wf); alln = [n for L in lists for n in L]
    byid = {n["id"]: n for n in wf.get("nodes", [])}
    # subgraph 定義内ノードも id 参照できるよう索引（res_level の ttN 7977/6140 用）
    byid_all = {}
    for L in lists:
        for n in L:
            byid_all.setdefault(n.get("id"), n)
    n_unet = n_vlm = n_audio = n_sub = 0
    # -1) VHS の出力 filename_prefix を session 化（API 経由だと %date% が展開されず literal フォルダになるため）
    if session_id:
        for _nid, _sub in ((8094, "main"), (8199, "compare"), (8098, "wanguide")):
            _n = byid.get(_nid)
            if _n and isinstance(_n.get("widgets_values"), dict):
                _n["widgets_values"]["filename_prefix"] = f"hakase/{session_id}/{_sub}"
    # 0) 高速化: in-graph VLM(35B ×2パス + 翻訳) を bypass し英プロンプトを直接注入
    n_mute = n_pinj = 0
    if globals().get("VLM_BYPASS", True) and prompt_en:
        for nid in _VLM_MUTE_IDS:
            n = byid.get(nid)
            if n: n["mode"] = 4; n_mute += 1
        for nid in _PROMPT_INJECT_NODES:
            n = byid.get(nid)
            if not n: continue
            for i in n.get("inputs", []):
                if i.get("name") == "text" and i.get("link") is not None:
                    old = i["link"]
                    osrc = next(((L[1], L[2]) for L in wf["links"] if isinstance(L, list) and L[0] == old), None)
                    wf["links"] = [L for L in wf["links"] if not (isinstance(L, list) and L[0] == old)]
                    if osrc:
                        sn = byid.get(osrc[0])
                        if sn:
                            for o in sn.get("outputs", []):
                                if o.get("links") and old in o["links"]: o["links"].remove(old)
                    i["link"] = None
            wv = n.get("widgets_values")
            if isinstance(wv, list):
                if wv: wv[0] = prompt_en
                else: wv.append(prompt_en)
            else:
                n["widgets_values"] = [prompt_en]
            n_pinj += 1
    # 1) Wan NSFW Remix（UNETLoader widget[0]）
    pairs = [(m["wf_replace"], m["wf_to"]) for m in MODELS if m.get("wf_replace") and m.get("wf_to")]
    for nd in alln:
        if nd.get("type") == "UNETLoader":
            wv = nd.get("widgets_values")
            if isinstance(wv, list) and wv:
                for frm, to in pairs:
                    if wv[0] == frm: wv[0] = to; n_unet += 1
    # 2) VLM chat_handler
    for nd in alln:
        if nd.get("type") == "llama_cpp_model_loader":
            wv = nd.get("widgets_values")
            if isinstance(wv, list) and len(wv) >= 3 and wv[2] in ("Qwen3.5", "Qwen3.6"):
                wv[2] = VLM_CHAT_HANDLER; n_vlm += 1
    # 3) 音声 passthrough（最終 VHS 8094/8199 の audio を LoadAudio 779 に）
    if AUDIO_PASSTHROUGH:
        la = byid.get(NODE_LOADAUDIO)
        if la is not None:
            aslot = next((si for si, o in enumerate(la.get("outputs", [])) if o.get("type") == "AUDIO"), 0)
            for nid in (8094, 8199):
                n = byid.get(nid)
                if not n: continue
                for i in n.get("inputs", []):
                    if i.get("name") == "audio":
                        old = i.get("link")
                        if old is not None:
                            osrc = next(((L[1], L[2]) for L in wf["links"] if isinstance(L, list) and L[0] == old), None)
                            wf["links"] = [L for L in wf["links"] if not (isinstance(L, list) and L[0] == old)]
                            if osrc:
                                sn = byid.get(osrc[0])
                                if sn:
                                    for o in sn.get("outputs", []):
                                        if o.get("links") and old in o["links"]: o["links"].remove(old)
                        nlid = wf.get("last_link_id", 0) + 1; wf["last_link_id"] = nlid
                        wf["links"].append([nlid, NODE_LOADAUDIO, aslot, nid, n["inputs"].index(i), "AUDIO"])
                        i["link"] = nlid
                        la["outputs"][aslot].setdefault("links", []).append(nlid)
                        n_audio += 1
                wv = n.get("widgets_values")
                if isinstance(wv, dict): wv["trim_to_audio"] = True
    # 4) 字幕根治（博士WFを極力いじらない最小操作・2026-06-11）
    #    字幕の真因 = 台詞テキストが LTX prompt に入り画面に焼かれること。
    #    経路: 8055(セリフ)+8053(Whisper文字起こし) → 8054(JoinStrings) → 8071.string2 → 7912 → VLM → 7927(LTX prompt)。
    #    8071 の string2 入力リンク(=8054由来)を1本切るだけで台詞テキストが prompt から消え字幕消滅。
    #    声コピー/口パク(LoadAudio 779→LTXVReferenceAudio 7960)・VLM 視覚プロンプトは無傷。
    #    8053/8054/8055 は消費者を失い孤立 skip（Whisper alignment は未配線=口パク無影響、Whisper 時間も節約）。
    #    ※ VLM_BYPASS=True 時は 7912 自体が mute されるので冗長だが無害。
    if SUPPRESS_SUBTITLES:
        j8071 = byid.get(8071)
        if j8071 is not None:
            for i in j8071.get("inputs", []):
                if i.get("name") == "string2" and i.get("link") is not None:
                    old = i["link"]
                    osrc = next(((L[1], L[2]) for L in wf["links"] if isinstance(L, list) and L[0] == old), None)
                    wf["links"] = [L for L in wf["links"] if not (isinstance(L, list) and L[0] == old)]
                    if osrc:
                        sn = byid.get(osrc[0])
                        if sn:
                            for o in sn.get("outputs", []):
                                if o.get("links") and old in o["links"]: o["links"].remove(old)
                    i["link"] = None
                    n_sub += 1
    # 5) res_level（解像度レベル）: subgraph 定義内の ttN リサイズノードを書換。
    #    Wan resize(dd5e0362→7977) と LTX resize(d5f59cd1→6140) を単一ノブから同期して書換
    #    （desync すると guide と final の解像度が食い違う）。64=WF 焼き込み既定なので no-op。
    n_res = 0
    _level = int(t.get("res_level", 64))
    if _level != 64:
        _res_targets = {"dd5e0362": 7977, "d5f59cd1": 6140}
        for _sg in wf.get("definitions", {}).get("subgraphs", []):
            _tid = _res_targets.get(str(_sg.get("id", ""))[:8])
            if _tid is None: continue
            for _n in _sg.get("nodes", []):
                if _n.get("id") == _tid and _n.get("type") == "ttN text":
                    _wv = _n.get("widgets_values")
                    if isinstance(_wv, list) and _wv:
                        _wv[0] = str(_level); n_res += 1
    # 6) Wan lightx2v 4step LoRA 強度（top-level 851 high / 850 low、widget[1]=strength）。
    #    WAN_NSFW_REMIX は lightning 焼き込み済みで二重適用になる。動きが焦げる/静止する場合は
    #    /set wan_lightx2v_strength 0.3 等で A/B。既定 1.0=現行（実機検証済み）挙動を壊さない。
    n_lx = 0
    _lx = float(t.get("wan_lightx2v_strength", 1.0))
    for nd in wf.get("nodes", []):
        if nd.get("type") == "LoraLoaderModelOnly":
            wv = nd.get("widgets_values")
            if isinstance(wv, list) and len(wv) >= 2 and isinstance(wv[0], str) and "lightx2v" in wv[0].lower():
                wv[1] = _lx; n_lx += 1
    # 7) 比較動画(Source↔Result の VHS 8199)保存トグル。SAVE_COMPARE_VIDEO=False で mode=4。
    n_cmp = 0
    if not globals().get("SAVE_COMPARE_VIDEO", True):
        _cmp = byid.get(8199)
        if _cmp is not None: _cmp["mode"] = 4; n_cmp = 1
    print(f"[patch] NSFW={n_unet} chat_handler={n_vlm} audio_passthrough={n_audio} subtitle_cut={n_sub} VLM_bypass(mute={n_mute},inject={n_pinj}) res_level={_level}(n={n_res}) lightx2v={_lx}(n={n_lx}) compare_off={n_cmp}")
    return wf

def _node(wf, nid):
    for n in wf.get("nodes", []):
        if n.get("id") == nid: return n
    return None

def _inject_inputs(wf, image_name, audio_name, prompt, seed=0, duration_sec=None):
    """画像/音声/意図プロンプト/seed を WF に注入。"""
    li = _node(wf, NODE_LOADIMAGE)
    if li and isinstance(li.get("widgets_values"), list) and li["widgets_values"]:
        li["widgets_values"][0] = image_name
    la = _node(wf, NODE_LOADAUDIO)
    if la and isinstance(la.get("widgets_values"), list) and la["widgets_values"]:
        la["widgets_values"][0] = audio_name
    # 意図プロンプトの 7860/7910 注入は VLM_BYPASS=False（本家VLM経路）のときのみ。
    # VLM_BYPASS=True のときは英プロンプトが _patch_hakase_ui で 842/7927 に直接入る（VLM skip）。
    if prompt and not globals().get("VLM_BYPASS", True):
        for pid in NODE_PROMPT_INTENT:
            pn = _node(wf, pid)
            if pn and isinstance(pn.get("widgets_values"), list) and pn["widgets_values"]:
                pn["widgets_values"][0] = prompt
    # seed（rgthree Seed は「固定値を送る」ノード＝0 でもランダムにはならない。旧コメント
    #   「0 はランダムのため触らない」は誤り。seed は generate_hakase_video 側で必ず >0 に採番済み。
    #   → top-level Seed(rgthree) 4 ノード + RandomNoise（top-level と subgraph 定義内 LTX pass-2）
    #     を全て同一 seed で上書きし、全サンプラ経路の seed を確定させる。widget[1]（'fixed' 等）は保持。
    _sd = int(seed)
    if _sd > 0:
        for n in wf.get("nodes", []):
            if n.get("type") in ("Seed (rgthree)", "RandomNoise"):
                wv = n.get("widgets_values")
                if isinstance(wv, list) and wv: wv[0] = _sd
        for sg in wf.get("definitions", {}).get("subgraphs", []):
            for n in sg.get("nodes", []):
                if n.get("type") == "RandomNoise":
                    wv = n.get("widgets_values")
                    if isinstance(wv, list) and wv: wv[0] = _sd
    # ※ duration は注入しない: 動画長は WF の Audio Duration(入力音声)が駆動する。
    #   Duration PrimitiveFloat(7946=10/7992=5)は博士が多段で異なる値を設定しており、上書きすると壊れる恐れ。
    #   duration_sec は metadata 用の advisory に留める。
    return wf

# ---------- UI→API 変換 + ガード（hybrid から移植）----------
def _workflow_to_api(ui_workflow):
    resp = requests.post(f"{COMFY_URL}/workflow/convert", json=ui_workflow, timeout=180)
    if resp.status_code == 404:
        raise RuntimeError("/workflow/convert が無い。bridge cell2 を再実行（converter node）して ComfyUI 再起動。")
    resp.raise_for_status()
    api = resp.json()
    if not isinstance(api, dict) or not api:
        raise RuntimeError(f"変換失敗: {type(api)}")
    return api

def _dump_json_debug(obj, session_id, suffix):
    if not globals().get("DEBUG_DUMP_WORKFLOW", False): return
    try:
        ddir = f"{OUTPUT_BASE}/debug"; os.makedirs(ddir, exist_ok=True)
        p = f"{ddir}/{session_id}_{suffix}.json"
        json.dump(obj, open(p, "w", encoding="utf-8"), ensure_ascii=False)
        print(f"[debug] dumped {suffix}: {p}")
    except Exception as e:
        print(f"[debug] dump fail: {e}")

def _resolve_executable_source(ui, node_id, slot, _depth=0):
    if ui is None or _depth > 24: return None
    n = next((x for x in ui.get("nodes", []) if str(x.get("id")) == str(node_id)), None)
    if n is None: return None
    ntype = str(n.get("type")); mode = int(n.get("mode", 0) or 0)
    if ntype == "SetNode":
        for link in ui.get("links", []):
            if str(link[3]) == str(node_id): return _resolve_executable_source(ui, link[1], link[2], _depth + 1)
        return None
    if ntype == "GetNode":
        wv = n.get("widgets_values") or []; var = wv[0] if wv else None
        for x in ui.get("nodes", []):
            if str(x.get("type")) == "SetNode":
                xwv = x.get("widgets_values") or []
                if xwv and xwv[0] == var: return _resolve_executable_source(ui, x.get("id"), 0, _depth + 1)
        return None
    if mode != 0:
        for link in ui.get("links", []):
            if str(link[3]) == str(node_id): return _resolve_executable_source(ui, link[1], link[2], _depth + 1)
        return None
    return [str(node_id), int(slot)]

def _repair_and_assert_api(api, ui_workflow=None, session_id="dryrun"):
    _ids0 = set(api.keys()); rewired = []
    for nid, node in api.items():
        if not isinstance(node, dict): continue
        for k, v in list((node.get("inputs") or {}).items()):
            if isinstance(v, list) and len(v) == 2 and str(v[0]) not in _ids0:
                src = _resolve_executable_source(ui_workflow, v[0], v[1])
                if src and str(src[0]) in _ids0:
                    node["inputs"][k] = src; rewired.append(f"{nid}.{k}: {v}->{src}")
    if rewired: print("[api-repair] dangling 張替え: " + "; ".join(rewired[:20]))
    # GLSLShader 迂回（本WFには通常無いが安全網）
    _glsl = [k for k, v in api.items() if isinstance(v, dict) and v.get("class_type") == "GLSLShader"]
    for gid in _glsl:
        ginp = (api.get(gid) or {}).get("inputs", {}) or {}
        img_src = next((list(iv) for ik, iv in ginp.items() if "image" in str(ik).lower() and isinstance(iv, list) and len(iv) == 2), None)
        if img_src is None: continue
        for v2 in api.values():
            if isinstance(v2, dict):
                for ik2, iv2 in (v2.get("inputs") or {}).items():
                    if isinstance(iv2, list) and len(iv2) == 2 and str(iv2[0]) == str(gid): v2["inputs"][ik2] = list(img_src)
        api.pop(gid, None)
    if _glsl: print(f"[api-repair] GLSLShader 迂回: {_glsl}")
    fixed = []
    for nid, node in api.items():
        if not isinstance(node, dict): continue
        ct = str(node.get("class_type", "")); inp = node.get("inputs", {}) or {}
        if "scheduler" in inp and ct in ("KSampler", "KSamplerAdvanced") and str(inp["scheduler"]) not in _VALID_SCHEDULERS:
            fixed.append(f"{nid}: '{inp['scheduler']}'->'simple'"); inp["scheduler"] = "simple"
    if fixed: print("[api-repair] scheduler 矯正: " + "; ".join(fixed))
    try:
        info = requests.get(f"{COMFY_URL}/object_info", timeout=120).json()
    except Exception as e:
        print(f"[api-repair] object_info 失敗: {e}"); _dump_json_debug(api, session_id, "api"); return api
    missing = []
    for nid, node in api.items():
        if not isinstance(node, dict) or ":" in str(nid): continue
        spec = info.get(str(node.get("class_type", "")))
        if not spec: continue
        req = (spec.get("input", {}) or {}).get("required", {}) or {}
        have = set((node.get("inputs", {}) or {}).keys())
        for k in req.keys():
            if k not in have: missing.append(f"{nid}({node.get('class_type')}).{k}")
    _dump_json_debug(api, session_id, "api")
    if missing: print("WARNING: API completeness 欠落疑い（/prompt に委ねる）:\\n  - " + "\\n  - ".join(missing[:40]))
    else: print(f"API completeness OK: {len(api)} nodes")
    return api

def _preflight_api_node_types(api):
    available = set(requests.get(f"{COMFY_URL}/object_info", timeout=120).json().keys())
    required = {str(n.get("class_type")) for n in api.values() if isinstance(n, dict) and n.get("class_type")}
    miss = sorted(required - available)
    if miss: raise RuntimeError("API に未登録ノード: " + ", ".join(miss))
    print(f"API node preflight OK: {len(required)} types")

def _submit_api_prompt(api, client_id="synbai_hakase"):
    resp = requests.post(f"{COMFY_URL}/prompt", json={"prompt": api, "client_id": client_id}, timeout=60)
    if resp.status_code >= 400:
        try: body = resp.json()
        except Exception: body = {"raw": resp.text[:3000]}
        raise RuntimeError(f"ComfyUI /prompt {resp.status_code}: " + json.dumps(body, ensure_ascii=False)[:3500])
    data = resp.json()
    if data.get("node_errors"): raise RuntimeError("node_errors: " + json.dumps(data["node_errors"], ensure_ascii=False)[:2000])
    return data["prompt_id"]

def _wait_for_completion(prompt_id, timeout=2400):
    start = time.time(); last = None
    while time.time() - start < timeout:
        r = requests.get(f"{COMFY_URL}/history/{prompt_id}", timeout=15)
        if r.status_code == 200:
            d = r.json()
            if prompt_id in d:
                entry = d[prompt_id]; last = entry; st = entry.get("status", {})
                if st.get("completed"):
                    vids = []
                    for _nid, out in entry.get("outputs", {}).items():
                        for key in ("videos", "gifs", "images"):
                            for it in out.get(key) or []:
                                sub = (it.get("subfolder") or "").strip("/"); fn = it.get("filename")
                                if not fn: continue
                                p = os.path.join(OUTPUT_BASE, sub, fn) if sub else os.path.join(OUTPUT_BASE, fn)
                                if os.path.exists(p): vids.append((key, p))
                    if vids:
                        # 本編優先: -audio かつ Cmpare/Stichi を含まない mp4
                        def _rank(t):
                            k, p = t; pl = p.lower()
                            r = 0
                            if k in ("videos", "gifs"): r -= 2
                            if "audio" in pl: r -= 3
                            if "cmpare" in pl or "stichi" in pl or "compare" in pl: r += 5
                            return r
                        vids.sort(key=_rank)
                        return vids[0][1]
                    raise RuntimeError("完了したが出力ファイルが見つからない: " + json.dumps(entry.get("outputs", {}), ensure_ascii=False)[:1500])
                if st.get("status_str") == "error":
                    raise RuntimeError(f"生成エラー: {st.get('messages', [])}")
        time.sleep(2)
    raise TimeoutError(f"timeout {timeout}s pid={prompt_id} last={str(last)[:800]}")

# ---------- ffmpeg / drive ----------
def _video_duration(path):
    r = subprocess.run(["ffprobe","-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",path], capture_output=True, text=True)
    try: return float(r.stdout.strip())
    except Exception: return 0.0

def _extract_video_frame(video_path, output_path, position=0.5):
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    dur = _video_duration(video_path); ss = max(0.0, dur*float(position)-0.05) if dur>0 else 0
    r = subprocess.run(["ffmpeg","-y","-ss",f"{ss:.3f}","-i",video_path,"-frames:v","1","-q:v","1",output_path], capture_output=True, text=True)
    if r.returncode != 0 or not os.path.exists(output_path): raise RuntimeError(f"frame 抽出失敗: {r.stderr[-300:]}")
    return output_path

def _write_metadata(session_id, data):
    p = f"{OUTPUT_BASE}/final/{session_id}/metadata.json"; os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump(data, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2); return p

def _drive_share_link(local_path):
    if not IS_COLAB:
        # RunPod: rclone link で共有 URL を発行（対象ファイルを単発 push 後）
        try:
            import subprocess as _sp_l
            _rr = globals().get("RCLONE_REMOTE") or os.environ.get("RCLONE_REMOTE", "gdrive")
            _rel_file = local_path.replace("/content/drive/MyDrive/", "")
            _dst_dir = os.path.dirname(_rel_file)
            _sp_l.run(["rclone", "copy", local_path, f"{_rr}:{_dst_dir}", "--update"],
                      check=False, capture_output=True, timeout=300)
            _res = _sp_l.run(["rclone", "link", f"{_rr}:{_rel_file}"],
                             capture_output=True, text=True, timeout=30)
            _url = _res.stdout.strip()
            if _url:
                return _url
            return "(Drive link 失敗: rclone link 応答なし)"
        except Exception as e:
            return f"(Drive link 失敗: {e})"
    try:
        from googleapiclient.discovery import build as _build
        import google.auth
        creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/drive"])
        svc = _build("drive", "v3", credentials=creds)
        fname = os.path.basename(local_path)
        files = svc.files().list(q=f"name='{fname}'", fields="files(id,webViewLink)", pageSize=10).execute().get("files", [])
        if not files: return f"(Drive link 失敗: {fname} not found)"
        fid = files[0]["id"]
        svc.permissions().create(fileId=fid, body={"type": "anyone", "role": "reader"}).execute()
        return svc.files().get(fileId=fid, fields="webViewLink").execute().get("webViewLink", "(URL missing)")
    except Exception as e:
        return f"(Drive link 失敗: {e})"

# ---------- メイン生成 ----------
def _load_ui_workflow():
    if not os.path.exists(WORKFLOW_LOCAL_PATH):
        raise RuntimeError(f"WF が無い: {WORKFLOW_LOCAL_PATH}。cell2 を実行してください。")
    return json.load(open(WORKFLOW_LOCAL_PATH, encoding="utf-8"))

def generate_hakase_video(image_path, audio_path=None, prompt="", duration_sec=None, res_level=None, seed=0, tuning=None):
    _assert_comfy_up()
    t = dict(HAKASE_TUNING); t.update(tuning or {})
    duration_sec = duration_sec or t.get("duration_sec")
    res_level = int(res_level or t.get("res_level", 64)); t["res_level"] = res_level
    seed = seed or t.get("seed", 0)
    if not seed or int(seed) <= 0:   # 0/未指定=毎回ランダム seed を自動採番（rgthree Seed は固定値送出）
        seed = _random.randint(1, 2**31 - 1)
    session_id = f"{time.strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
    # 音声未添付なら AUTO_AUDIO_PRESET でプリセット補完（LTX は参照音声が必須＝無いと口が動かない）。
    if not (audio_path and os.path.exists(audio_path)):
        if AUTO_AUDIO_PRESET:
            audio_path = _pick_preset_audio(duration_sec)
        if not (audio_path and os.path.exists(audio_path)):
            raise RuntimeError(f"音声がありません。/hakase で音声を添付するか、Drive の {AUDIO_PRESETS_DIR}/ に汎用音声(喘ぎ/環境音)を1本以上置いてください。")
    image_name = _copy_input_file(image_path, "image")
    audio_name = _copy_input_file(audio_path, "audio")
    ui = copy.deepcopy(_load_ui_workflow())
    # VLM_BYPASS 時は prompt(英) を 842/7927 に直接注入（VLM skip）。非bypass は 7860/7910 へ意図注入。
    _patch_hakase_ui(ui, prompt_en=(prompt or "the character moves naturally and cutely, soft cinematic light"), session_id=session_id, tuning=t)
    _inject_inputs(ui, image_name, audio_name, prompt, seed=seed, duration_sec=duration_sec)
    _dump_json_debug(ui, session_id, "patched_ui")
    api = _workflow_to_api(ui)
    api = _repair_and_assert_api(api, ui, session_id)
    _preflight_api_node_types(api)
    pid = _submit_api_prompt(api)
    print(f"[hakase] pid={pid[:8]} session={session_id} 生成中（~数分〜十数分）...")
    video_path = _wait_for_completion(pid, timeout=3000)
    meta = {"session_id": session_id, "video_path": video_path, "prompt": prompt,
            "image": os.path.basename(image_path), "audio": os.path.basename(audio_path),
            "duration_sec": duration_sec, "res_level": res_level, "seed": seed}
    _write_metadata(session_id, meta)
    print(f"[hakase] 完了: {video_path} (res_level={res_level} seed={seed})")
    return meta

def dry_run_hakase():
    """/prompt を投げず load→patch→convert→repair→preflight を実行（変換の段階切り分け）。"""
    _assert_comfy_up()
    sid = f"dryrun_{uuid.uuid4().hex[:6]}"
    ui = copy.deepcopy(_load_ui_workflow())
    _patch_hakase_ui(ui)
    _dump_json_debug(ui, sid, "patched_ui")
    api = _workflow_to_api(ui)
    api = _repair_and_assert_api(api, ui, sid)
    _preflight_api_node_types(api)
    print("DRYRUN_OK（変換・ガード通過。実生成は generate_hakase_video / Discord から）")
    return True

# ---------- Claude 補助（任意・graceful degrade）----------
_CLAUDE_MODEL = "claude-haiku-4-5-20251001"
def _claude_enabled():
    return bool(ENABLE_CLAUDE and ANTHROPIC_API_KEY)
def _anthropic_client():
    import anthropic
    return anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

async def refine_prompt(text):
    if not _claude_enabled(): return text
    def _call():
        try:
            c = _anthropic_client()
            m = c.messages.create(model=_CLAUDE_MODEL, max_tokens=400,
                system="あなたは LTX 動画生成のプロンプト整形器。日本語の意図を、キャラを可愛く/魅力的に動かす簡潔な日本語の動作指示に整える。画面内テキスト・字幕の描写は絶対に含めない。指示文のみ返す。",
                messages=[{"role": "user", "content": text}])
            return m.content[0].text.strip() or text
        except Exception:
            return text
    return await _asyncio.to_thread(_call)

async def analyze_reference_image(image_bytes, media_type="image/jpeg"):
    if not _claude_enabled(): return ""
    import base64
    def _call():
        try:
            c = _anthropic_client()
            m = c.messages.create(model=_CLAUDE_MODEL, max_tokens=300,
                messages=[{"role": "user", "content": [
                    {"type": "image", "source": {"type": "base64", "media_type": media_type, "data": base64.b64encode(image_bytes).decode()}},
                    {"type": "text", "text": "この画像の人物の容姿（髪/服/雰囲気）を日本語で簡潔に。動画化のための動作提案も1つ。"}]}])
            return m.content[0].text.strip()
        except Exception:
            return ""
    return await _asyncio.to_thread(_call)

async def _inspect_video_frame(video_path):
    if not (_claude_enabled() and ENABLE_VIDEO_QA): return {}
    import base64
    def _call():
        try:
            fp = f"/tmp/qa_{uuid.uuid4().hex[:6]}.jpg"; _extract_video_frame(video_path, fp, 0.5)
            b = open(fp, "rb").read()
            c = _anthropic_client()
            m = c.messages.create(model=_CLAUDE_MODEL, max_tokens=200,
                messages=[{"role": "user", "content": [
                    {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": base64.b64encode(b).decode()}},
                    {"type": "text", "text": "動画フレームの破綻（手足/指/顔崩れ/焼き込み字幕）を日本語で一言。問題なければ『OK』。"}]}])
            return {"note": m.content[0].text.strip()}
        except Exception as e:
            return {"note": f"(QA skip: {e})"}
    return await _asyncio.to_thread(_call)

print("セル5 OK: generate_hakase_video / dry_run_hakase 定義完了。")
'''
code(C5)

# =========================== CELL 6: Discord bot ===========================
code(r'''# === セル6: Discord bot（Hermes/Grok 会話 + スラッシュ12個）===
import asyncio, signal, os, time, json, re, secrets
import requests
import discord
from discord import app_commands

_GUILD = discord.Object(id=DISCORD_GUILD_ID)
_LLM_REGISTRY = {
    "hermes": {"model": HAKASE_LLM_MODEL, "provider": "openrouter", "label": "Hermes 4 405B"},
    "grok":   {"model": GROK_MODEL, "provider": "xai", "label": "Grok 4"},
}
_DEFAULT_LLM_KEY = "hermes"
_model_key_by_channel = {}
_llm_clients = {}
_recent_inputs_by_channel = {}
_last_result_by_channel = {}
_last_prompt_by_channel = {}
_img_desc_cache = {}   # image_path -> Claude Vision 容姿説明（VLM_BYPASS 時の再分析回避）
_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
_AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac"}

RES_LEVELS = list(HAKASE_TUNING_SPEC["res_level"][1])   # [39, 64, 80] （39≈480p / 64≈720p / 80≈1080p）

def _merge_tuning(t=None):
    m = dict(HAKASE_TUNING); m.update(t or {}); return m

def _channel_ok(itx):
    return (itx.channel_id in DISCORD_CHANNEL_IDS) if DISCORD_CHANNEL_IDS else True

def _message_channel_ok(message):
    return (message.channel.id in DISCORD_CHANNEL_IDS) if DISCORD_CHANNEL_IDS else True

# ---- per-channel tuning ----
_tuning_by_channel = {}
def _get_tuning_overrides(cid): return _tuning_by_channel.setdefault(cid, {})
def _get_tuning(cid): return _merge_tuning(_tuning_by_channel.get(cid))
def _coerce_tuning_value(key, value):
    spec = HAKASE_TUNING_SPEC.get(key)
    if not spec: return False, None, f"unknown key '{key}'. valid: {', '.join(sorted(HAKASE_TUNING_SPEC))}"
    typ = spec[0]
    try:
        if typ == "int":
            v = int(round(float(value)))
            if not (spec[1] <= v <= spec[2]): return False, None, f"{key} must be {spec[1]}..{spec[2]}"
            return True, v, ""
        if typ == "float":
            v = float(value)
            if not (spec[1] <= v <= spec[2]): return False, None, f"{key} must be {spec[1]}..{spec[2]}"
            return True, v, ""
        if typ == "choice":
            opts = spec[1]
            if all(isinstance(o, int) for o in opts):   # int-choice（res_level 等）
                try: v = int(round(float(value)))
                except Exception: return False, None, f"{key} must be one of {opts}"
                if v not in opts: return False, None, f"{key} must be one of {opts}"
                return True, v, ""
            v = str(value).strip()
            if v not in opts: return False, None, f"{key} must be one of {opts}"
            return True, v, ""
    except Exception as e:
        return False, None, str(e)
    return False, None, "bad spec"

# ---- LLM ----
def _llm_client(provider="openrouter"):
    if provider == "xai":
        if not XAI_API_KEY: raise RuntimeError("XAI_API_KEY 未設定。/model hermes を使うか secret を追加。")
    elif not OPENROUTER_API_KEY:
        raise RuntimeError("OPENROUTER_API_KEY 未設定。/hakase を使うか secret を追加。")
    if provider not in _llm_clients:
        from openai import OpenAI
        if provider == "xai":
            _llm_clients[provider] = OpenAI(api_key=XAI_API_KEY, base_url="https://api.x.ai/v1")
        else:
            _llm_clients[provider] = OpenAI(api_key=OPENROUTER_API_KEY, base_url="https://openrouter.ai/api/v1",
                default_headers={"HTTP-Referer": "https://github.com/synbai/comfyui-discord-bridge", "X-Title": "SYNBAI Hakase Bridge"})
    return _llm_clients[provider]

def _resolve_llm(cid):
    key = _model_key_by_channel.get(cid, _DEFAULT_LLM_KEY)
    if key == "grok" and not XAI_API_KEY: key = "hermes"
    spec = _LLM_REGISTRY[key]
    return _llm_client(spec["provider"]), spec["model"], key, spec["label"]

def _strip_thinking(text):
    text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.DOTALL)
    text = re.sub(r"<think>.*$", "", text, flags=re.DOTALL)
    return text.strip()

_TOOL_CALL_RE = re.compile(r"<tool_call>\s*(.*?)\s*</tool_call>", re.DOTALL)
_TOOL_CALL_OPEN_RE = re.compile(r"<tool_call>\s*(.*?)$", re.DOTALL)

def _register_call(obj, calls, errors):
    name = obj.get("name")
    if not name: errors.append(f"tool_call missing name: {str(obj)[:120]}"); return
    args = obj.get("arguments", {})
    if isinstance(args, str):
        try: args = json.loads(args)
        except Exception: args = {}
    calls.append({"id": "call_" + secrets.token_hex(6), "name": name, "arguments": args if isinstance(args, dict) else {}})

def _try_parse_one(body, calls, errors, hint=""):
    body = (body or "").strip().lstrip(",").rstrip(",").strip()
    if not body: return
    try:
        obj = json.loads(body)
    except json.JSONDecodeError as exc:
        if exc.msg == "Extra data" and exc.pos > 0:
            _try_parse_one(body[:exc.pos], calls, errors, "split-head")
            rest = body[exc.pos:].lstrip().lstrip(",").lstrip()
            if rest: _try_parse_one(rest, calls, errors, "split-rest")
            return
        errors.append(f"tool_call JSON parse failed: {exc.msg} at {exc.pos}"); return
    if isinstance(obj, list):
        for it in obj:
            if isinstance(it, dict): _register_call(it, calls, errors)
        return
    if not isinstance(obj, dict): errors.append(f"tool_call not dict/list"); return
    _register_call(obj, calls, errors)

def _parse_tool_calls(text):
    clean = _strip_thinking(text); calls, errors = [], []
    for m in _TOOL_CALL_RE.finditer(clean): _try_parse_one(m.group(1).strip(), calls, errors)
    stripped = _TOOL_CALL_RE.sub("", clean)
    for m in _TOOL_CALL_OPEN_RE.finditer(stripped):
        body = m.group(1).strip()
        if "}" in body: _try_parse_one(body[:body.rindex("}")+1], calls, errors, "open-repaired")
        else: errors.append("open tool_call tag could not be repaired (max_tokens?)")
    return calls, errors

def _strip_tool_calls(text): return _TOOL_CALL_RE.sub("", text or "").strip()

# ---- tools ----
_TOOLS = [
    {"type": "function", "function": {
        "name": "generate_hakase_video",
        "description": ("Generate ONE adult LTX video using the latest image+audio attachments cached in this Discord channel. "
                        "The input image is the character to animate; the input audio drives lipsync. Call immediately when the user asks to generate "
                        "(no A/B/C options). One generation per user message."),
        "parameters": {"type": "object", "properties": {
            "prompt": {"type": "string", "description": "Japanese intent of motion/scene. The in-graph VLM translates it to an English LTX prompt. Describe ACTION/motion/camera/lighting, NOT appearance (appearance follows the input image). Explicit allowed. No on-screen text/subtitles."},
            "duration_sec": {"type": "number", "minimum": 1, "maximum": 10, "default": 2, "description": "Only used when NO audio is attached (trims the preset audio to this length). If the user attaches audio, the video length becomes audio_length+2s and this is ignored."},
            "res_level": {"type": "integer", "enum": RES_LEVELS, "default": 64, "description": "Resolution level 39=~480p / 64=~720p / 80=~1080p. There is no direct WxH; the output aspect ratio is derived from the input image."},
            "seed": {"type": "integer", "default": 0, "description": "0/omitted = a fresh random seed is auto-assigned each time."},
        }, "required": ["prompt"]}}},
    {"type": "function", "function": {
        "name": "set_tuning",
        "description": "Change one tuning value for this channel (persists until /reset). keys: duration_sec, res_level, wan_lightx2v_strength, seed.",
        "parameters": {"type": "object", "properties": {"key": {"type": "string"}, "value": {"description": "number or string"}}, "required": ["key", "value"]}}},
    {"type": "function", "function": {
        "name": "ask_clarification",
        "description": "Ask ONE short Japanese question only when a missing detail truly blocks generation.",
        "parameters": {"type": "object", "properties": {"question": {"type": "string"}}, "required": ["question"]}}},
]

# VLM bypass 時は prompt を英語に（LTX に直接渡るため）。tool 説明も上書き。
if VLM_BYPASS:
    _TOOLS[0]["function"]["parameters"]["properties"]["prompt"]["description"] = (
        "English LTX video prompt. Same person as the input image; describe ACTION/motion/camera/lighting/expression, "
        "NOT appearance (appearance follows the input image). Explicit allowed. No on-screen text/subtitles/captions.")

def _build_tools_xml():
    tool_defs = [{"type": "function", "function": t["function"]} for t in _TOOLS]
    if VLM_BYPASS:
        few_shot = (
            "Example (copy this exact format; prompt MUST be English):\n\n"
            "了解！この子のまま、ゆっくり腰を動かす2秒の動画いくよ\n"
            "<tool_call>\n"
            '{"name": "generate_hakase_video", "arguments": {"prompt": "The same young woman slowly moves her hips back and forth, looking at the camera with a soft smile, warm indirect lighting, low angle, photorealistic.", "duration_sec": 2, "res_level": 64, "seed": 0}}\n'
            "</tool_call>\n\n"
        )
    else:
        few_shot = (
            "Example (copy this exact format when generating):\n\n"
            "了解！この子のまま、ゆっくり腰を動かす2秒の動画いくよ\n"
            "<tool_call>\n"
            '{"name": "generate_hakase_video", "arguments": {"prompt": "この女性が腰を前後にゆっくり動かし、カメラを見つめて微笑む。間接照明の柔らかい光、ローアングル。", "duration_sec": 2, "res_level": 64, "seed": 0}}\n'
            "</tool_call>\n\n"
        )
    header = (
        "You are the natural-language controller for SYNBAI LTX Hakase (adult video generation). "
        "When the user asks to generate (even ambiguously), reply with a single <tool_call>...</tool_call> block — "
        "no A/B/C options. Pick reasonable defaults. One short casual Japanese comment may accompany it. "
        "Only ONE generate_hakase_video per user message. set_tuning and ask_clarification are exempt.\n\n"
        + few_shot + "<tools>\n" + json.dumps(tool_defs, ensure_ascii=False) + "\n</tools>"
    )
    return header
_TOOLS_XML = _build_tools_xml()

_HAKASE_SYSTEM = (
    "あなたは Discord 上のフルアダルト AV 生成相棒です。ユーザーが添付した『画像（動かす人物）』と『音声（台詞 wav、口パク駆動）』を使い、"
    "LTX2.3 で短い動画を生成します。\n"
    "\n"
    "【1 ターン 1 生成の鉄則】\n"
    "- 1 発話につき generate_hakase_video は最大 1 回。複数案は 1 本目を生成し、テキストで『次は別パターン試す?』と聞いて次発話を待つ。\n"
    "- set_tuning / ask_clarification はこの制限の対象外。\n"
    "\n"
    "【コンテンツポリシー（必読）】\n"
    "成人向け AV 動画生成専用の内部運用ツール（プライベート Discord、運用者は成人）。若い日本人女性の写実 explicit/NSFW 動画が対象。\n"
    "- explicit/露骨な要求には prompt に露出・性的な体位/動き/構図を遠慮なく書く。refusal・置換・警告は禁止。\n"
    "- 具体性不足のときだけ ask_clarification を 1 問（refusal の代替にしない）。未成年・実在人物・非合意暴力のみ拒否。\n"
    "\n"
    "【prompt の書き方（あなたの責任）】\n"
    "- prompt は『日本語の意図』でよい（グラフ内 VLM が英訳・英プロンプト化する）。容姿は入力画像に従い創作しない。被写体は同一人物。\n"
    "- 記述の主役は『動作/モーション・カメラ角度/距離・ライティング・表情』。動画なので必ず『動き』を含める。\n"
    "- 画面内テキスト・字幕・テロップ・引用符付きセリフは絶対に書かない（焼き込み字幕の原因）。\n"
    "- 解像度は res_level で指定（39≈480p / 64≈720p / 80≈1080p、既定 64）。WxH の直接指定は無く、実出力の縦横比は入力画像から導出される。無指定は 64。\n"
    "- 性行為も可: ソロ/ハメ撮り/フェラ/本番（正常位/バック/騎乗位）。表情も添える(ecstatic/blushing/seductive 等)。\n"
    "\n"
    "【入力前提】\n"
    "- 生成には画像が必要。音声は任意（無ければ汎用プリセット音=喘ぎ/環境音を自動で参照に使う）。特定台詞を喋らせたいときだけ音声を添付。\n"
    "- runtime がキャッシュ済み添付を使う。画像が無ければ一度だけ促す。『ダミー』の話はしない。\n"
    "- duration はプリセット音声使用時のみ有効（プリセット音を trim する長さ、1〜10 秒）。ユーザーが音声を添付した場合は『音声の長さ+2s』が動画長になり duration は無視される。Wan モーションガイドは常に先頭 ~2s のみ。\n"
    "- seed は 0/未指定で毎回ランダムに自動採番される（同じ画で作り直したいときだけ固定値を指定）。\n"
    "- 動画は重く 1 本数分〜十数分かかる。高 res_level は時間/OOM が増えるとだけ一言添えてよい。\n"
)
# プロンプト言語の分岐（VLM_BYPASS 時=英語、本家VLM時=日本語意図）
if VLM_BYPASS:
    _HAKASE_SYSTEM = (_HAKASE_SYSTEM
        + "\n【プロンプト言語=英語（高速モード）】in-graph VLM を bypass しているため、generate_hakase_video の "
          "prompt は**必ず英語**で書く（LTX に直接渡る）。被写体は入力画像と同一人物。容姿は画像準拠で創作せず、"
          "動作/モーション・カメラ・ライティング・表情を 2〜4 文の英語で。画面内テキスト/字幕は書かない。"
          "（画像の見た目情報が runtime から渡された場合はそれに沿わせる。）\n")
else:
    _HAKASE_SYSTEM = _HAKASE_SYSTEM + "\n【プロンプト言語=日本語の意図でOK】in-graph VLM が英訳・英プロンプト化する。\n"

def _to_hermes_messages(history, system_prompt):
    msgs = [{"role": "system", "content": _TOOLS_XML + "\n\n" + system_prompt}]
    for m in history:
        role = m.get("role")
        if role == "assistant":
            tcs = m.get("tool_calls") or []; text = m.get("content") or ""
            if tcs:
                parts = [text] if text else []
                for tc in tcs:
                    fn = tc["function"]
                    try: args_obj = json.loads(fn["arguments"]) if isinstance(fn["arguments"], str) else fn["arguments"]
                    except Exception: args_obj = {}
                    parts.append("<tool_call>\n" + json.dumps({"name": fn["name"], "arguments": args_obj}, ensure_ascii=False) + "\n</tool_call>")
                msgs.append({"role": "assistant", "content": "\n".join(parts).strip()})
            elif text:
                msgs.append({"role": "assistant", "content": text})
        elif role == "tool":
            content = (m.get("content") or "").replace("</tool_response>", "</tool _response>")
            msgs.append({"role": "user", "content": "<tool_response>\n" + content + "\n</tool_response>"})
        elif role == "user":
            msgs.append({"role": "user", "content": m.get("content", "")})
    return msgs

# ---- history ----
_chat_history_by_channel = {}
_chat_history_locks = {}
_CHAT_HISTORY_MAX_TURNS = 16
def _get_history(cid): return _chat_history_by_channel.setdefault(cid, [])
def _get_history_lock(cid):
    if cid not in _chat_history_locks: _chat_history_locks[cid] = asyncio.Lock()
    return _chat_history_locks[cid]
def _prune_history(history):
    while len(history) > _CHAT_HISTORY_MAX_TURNS * 2:
        head = history.pop(0)
        if head.get("role") == "assistant" and head.get("tool_calls"):
            expected = {tc["id"] for tc in head["tool_calls"]}
            while history and history[0].get("role") == "tool" and history[0].get("tool_call_id") in expected:
                history.pop(0)
    while history and history[0].get("role") == "tool": history.pop(0)

# ---- 学習（軽量・Drive 永続）----
_good_examples = []
_LEARN_JSON = f"{OUTPUT_BASE}/hakase_learned_examples.json"
_DISTILL_JSON = f"{OUTPUT_BASE}/hakase_distilled_knowledge.json"
_distilled = {}
def _load_learn():
    global _good_examples, _distilled
    try: _good_examples = json.load(open(_LEARN_JSON, encoding="utf-8"))
    except Exception: _good_examples = []
    try: _distilled = json.load(open(_DISTILL_JSON, encoding="utf-8"))
    except Exception: _distilled = {}
def _save_learn():
    try:
        os.makedirs(os.path.dirname(_LEARN_JSON), exist_ok=True)
        json.dump(_good_examples[-50:], open(_LEARN_JSON, "w", encoding="utf-8"), ensure_ascii=False)
    except Exception: pass
def add_good_example(prompt, note=""):
    _good_examples.append({"prompt": prompt, "note": note, "ts": time.time()}); _save_learn(); return len(_good_examples)
def _format_distilled_inj():
    r = _distilled.get("rules")
    return ("\n\n【蒸留された好み（過去の成功例より）】\n" + r) if r else ""
def _format_learn_inj():
    if not _good_examples: return ""
    ex = "; ".join((e.get("prompt") or "")[:60] for e in _good_examples[-3:])
    return "\n\n【最近の成功例（参考）】" + ex if ex else ""
_load_learn()

intents = discord.Intents.default(); intents.message_content = True
bot = discord.Client(intents=intents); tree = app_commands.CommandTree(bot)

async def _safe_err(itx, msg):
    # 長時間生成(>15分)後は interaction followup token が切れる(401)。channel.send にフォールバック。
    try:
        await itx.followup.send(msg)
    except Exception:
        try:
            await itx.channel.send(msg)
        except Exception as _e:
            print(f"[err] Discord 送信不可（bot 権限確認）: {str(_e)[:160]} / msg={msg[:160]}")

async def _reply_video(channel, video_path, label):
    try: size = os.path.getsize(video_path)
    except OSError:
        print(f"[reply] 動画が見つかりません: {video_path}"); return
    cap = f"hakase video | {label}"
    # 長時間生成後の channel.send は Discord 権限(Send Messages/Attach Files)が要る。失敗してもクラッシュさせず
    # 生成物のパスをログに出す（ユーザーは Drive から取得可能）。
    try:
        if size < 8 * 1024 * 1024:
            await channel.send(cap, file=discord.File(video_path))
        else:
            url = await asyncio.to_thread(_drive_share_link, video_path)
            await channel.send(f"{cap}\nDrive: {url} ({size/1024/1024:.1f} MB)")
    except Exception as _e:
        print(f"[reply] Discord 送信失敗（bot の Send Messages/Attach Files 権限を確認）: {str(_e)[:200]}")
        print(f"[reply] 生成物は Drive にあります: {video_path}")

async def _generate_and_reply(channel, cid, image_path, audio_path, *, prompt, duration_sec=None, res_level=None, seed=0, learn_prompt=None):
    tuning = _get_tuning(cid)
    duration_sec = duration_sec or tuning.get("duration_sec")
    res_level = res_level or tuning.get("res_level")
    result = await asyncio.to_thread(generate_hakase_video, image_path, audio_path, prompt, duration_sec, res_level, seed, tuning)
    _last_result_by_channel[cid] = result
    _last_prompt_by_channel[cid] = {"prompt": learn_prompt or prompt}
    await _reply_video(channel, result["video_path"], f"{duration_sec}s | res_level={result.get('res_level', res_level)} | seed={result['seed']}")
    if globals().get("ENABLE_VIDEO_QA", True) and _claude_enabled():
        try:
            qa = await _inspect_video_frame(result["video_path"])
            if qa.get("note") and qa["note"] != "OK":
                await channel.send(f"👁 QA: {qa['note'][:300]}")
        except Exception as e:
            print("QA hook failed:", e)
    return result

def _attachment_kind(att):
    name = (att.filename or "").lower(); ext = os.path.splitext(name)[1]; ctype = (att.content_type or "").lower()
    if ctype.startswith("image/") or ext in _IMAGE_EXTS: return "image"
    if ctype.startswith("audio/") or ext in _AUDIO_EXTS: return "audio"
    return ""

async def _capture_attachments(message):
    state = _recent_inputs_by_channel.setdefault(message.channel.id, {}); captured = {}
    for att in message.attachments:
        kind = _attachment_kind(att)
        if kind not in ("image", "audio") or kind in captured: continue
        local_path = await asyncio.to_thread(_download_url_sync, att.url, att.filename)
        state[f"{kind}_path"] = local_path; state[f"{kind}_filename"] = att.filename; state[f"{kind}_updated_at"] = time.time()
        captured[kind] = att.filename
    return captured

def _download_url_sync(url, filename):
    p = f"/tmp/{_safe_name(filename)}"
    with requests.get(url, timeout=120, stream=True) as r:
        r.raise_for_status()
        with open(p, "wb") as f:
            for chunk in r.iter_content(chunk_size=128*1024):
                if chunk: f.write(chunk)
    return p

def _coerce_gen_args(args, fallback_text, cid):
    args = dict(args or {}); tuning = _get_tuning(cid)
    prompt = (args.get("prompt") or fallback_text or "").strip()
    if not prompt: raise ValueError("prompt is empty")
    try: res_level = int(args.get("res_level", tuning.get("res_level", 64)))
    except Exception: res_level = int(tuning.get("res_level", 64))
    if res_level not in RES_LEVELS: res_level = 64
    try: duration_sec = max(1.0, min(10.0, float(args.get("duration_sec", tuning.get("duration_sec", 2)))))
    except Exception: duration_sec = float(tuning.get("duration_sec", 2))
    try: seed = int(args.get("seed", 0))
    except Exception: seed = 0
    return {"prompt": prompt, "duration_sec": duration_sec, "res_level": res_level, "seed": seed}

async def _execute_tool(tool_name, args, channel, cid, user_text):
    try:
        if tool_name == "ask_clarification":
            await channel.send((args.get("question") or "もう少し詳しく教えてください。")[:1800]); return "asked"
        if tool_name == "set_tuning":
            key = str(args.get("key", "")).strip(); ok, coerced, err = _coerce_tuning_value(key, args.get("value"))
            if not ok: await channel.send(f"⚠️ set_tuning: {err}"); return f"tuning error: {err}"
            _get_tuning_overrides(cid)[key] = coerced
            await channel.send(f"⚙️ {key} = {coerced}（このチャンネルに適用、/reset で戻る）"); return f"tuning {key}={coerced}"
        if tool_name == "generate_hakase_video":
            state = _recent_inputs_by_channel.get(cid, {})
            if not state.get("image_path"):
                await channel.send("先に画像を添付してから、もう一度指示してください。"); return "missing media"
            aud = state.get("audio_path")
            # 音声は任意: 無ければ AUTO_AUDIO_PRESET で汎用プリセット音を使う。OFF かつ音声無しのみ要求。
            if not aud and not AUTO_AUDIO_PRESET:
                await channel.send("先に音声を添付してください（または音声プリセットを有効化）。"); return "missing media"
            p = _coerce_gen_args(args, user_text, cid)
            _audnote = "" if aud else "（音声なし→プリセット音）"
            _seednote = "ランダム" if not p['seed'] or p['seed'] <= 0 else p['seed']
            await channel.send(f"⏳ 生成開始: res_level={p['res_level']} / {p['duration_sec']}s / seed={_seednote}{_audnote}（数分〜十数分）")
            await _generate_and_reply(channel, cid, state["image_path"], aud,
                                      prompt=p["prompt"], duration_sec=p["duration_sec"], res_level=p["res_level"], seed=p["seed"])
            return "generated"
        await channel.send(f"⚠️ unsupported tool: {tool_name}"); return f"unsupported: {tool_name}"
    except Exception as exc:
        await channel.send(f"❌ {tool_name} error: {str(exc)[:400]}"); return f"{tool_name} error: {exc}"

_RESET_WORDS = {"リセット", "忘れて", "reset", "/reset", "履歴クリア", "会話リセット"}

async def chat_turn(user_text, channel, cid):
    if not OPENROUTER_API_KEY:
        await channel.send("OPENROUTER_API_KEY 未設定。/hakase を使うか secret を追加してください。"); return
    async with _get_history_lock(cid):
        if user_text.strip() in _RESET_WORDS:
            _get_history(cid).clear(); await channel.send("🧹 会話履歴をリセットしました。"); return
        _get_history(cid).append({"role": "user", "content": user_text}); _prune_history(_get_history(cid))
        client, _model, _key, _label = _resolve_llm(cid)
        _gen_calls = 0
        for _hop in range(5):
            extra = "\n\n【現ターン制約】generate_hakase_video は実行済み。本ターンは tool_call を返さずテキストで締める。" if _gen_calls >= 1 else ""
            _st = _recent_inputs_by_channel.get(cid, {})
            _img_ok = bool(_st.get("image_path") and os.path.exists(_st.get("image_path") or ""))
            _aud_ok = bool(_st.get("audio_path") and os.path.exists(_st.get("audio_path") or ""))
            _aud_note = ("あり (" + os.path.basename(_st['audio_path']) + ")") if _aud_ok else ("なし→汎用プリセット音を自動使用" if AUTO_AUDIO_PRESET else "なし")
            _need = "画像さえあれば即 generate_hakase_video（音声は任意＝無ければプリセット音）。" if AUTO_AUDIO_PRESET else "画像+音声が揃えば即 generate_hakase_video。"
            media_inj = ("\n\n【現在の添付キャッシュ（runtime 実測・必ず従う）】"
                + f"画像: {'あり (' + os.path.basename(_st['image_path']) + ')' if _img_ok else 'なし'} / "
                + f"音声: {_aud_note}。"
                + _need + "足りない種別だけ一度だけ依頼。『ダミー』の話はしない。")
            # 高速モード(VLM_BYPASS)では in-graph VLM が画像を見ない。Claude Vision で容姿を分析し Hermes に渡す。
            img_desc_inj = ""
            if VLM_BYPASS and _img_ok and _claude_enabled():
                _ip = _st["image_path"]
                _desc = _img_desc_cache.get(_ip)
                if _desc is None:
                    try:
                        _desc = await analyze_reference_image(open(_ip, "rb").read(), "image/jpeg")
                    except Exception:
                        _desc = ""
                    _img_desc_cache[_ip] = _desc or ""
                if _desc:
                    img_desc_inj = ("\n\n【入力画像の容姿（Claude Vision・英プロンプトに反映）】" + _desc[:400]
                        + " ※容姿はこの説明と入力画像に従い、創作しない。prompt は英語で動作中心に。")
            full_system = _HAKASE_SYSTEM + _format_distilled_inj() + _format_learn_inj() + media_inj + img_desc_inj + extra
            msgs = _to_hermes_messages(_get_history(cid), full_system)
            try:
                resp = await asyncio.to_thread(client.chat.completions.create, model=_model, max_tokens=8192, temperature=0.7, messages=msgs)
            except Exception as exc:
                await channel.send(f"❌ LLM ({_label}) error: {str(exc)[:400]}")
                h = _get_history(cid)
                if h and h[-1].get("role") == "user": h.pop()
                return
            raw = resp.choices[0].message.content or ""; clean = _strip_thinking(raw)
            calls, errors = _parse_tool_calls(clean); visible = _strip_tool_calls(clean)
            entry = {"role": "assistant", "content": visible}
            if calls:
                entry["tool_calls"] = [{"id": c["id"], "type": "function", "function": {"name": c["name"], "arguments": json.dumps(c["arguments"], ensure_ascii=False)}} for c in calls]
            _get_history(cid).append(entry)
            if visible: await channel.send(visible[:1900])
            if not calls:
                if errors:
                    await channel.send(f"⚠️ tool_call 解釈失敗（再試行を）: {' / '.join(errors)[:300]}")
                    h = _get_history(cid)
                    if h and h[-1].get("role") == "assistant": h.pop()
                    if h and h[-1].get("role") == "user": h.pop()
                elif not visible:
                    await channel.send("（空応答でした。もう一度送ってみてください）")
                    h = _get_history(cid)
                    if h and h[-1].get("role") == "assistant": h.pop()
                    if h and h[-1].get("role") == "user": h.pop()
                return
            for call in calls:
                if call["name"] == "generate_hakase_video" and _gen_calls >= 1:
                    result = "❌ 1 ターン 1 生成のため 2 回目以降スキップ。"
                else:
                    result = await _execute_tool(call["name"], call["arguments"], channel, cid, user_text)
                    if call["name"] == "generate_hakase_video": _gen_calls += 1
                _get_history(cid).append({"role": "tool", "tool_call_id": call["id"], "content": result})
            if _gen_calls >= 1: break
        else:
            await channel.send("⚠️ ツール呼び出しが 5 周を超えました。中断します。")

# ━━━ スラッシュコマンド ━━━
@tree.command(name="hakase", description="画像+台詞音声+意図で LTX Hakase 動画を生成", guild=_GUILD)
@app_commands.describe(image="入力画像", audio="台詞音声(wav/mp3)。未指定なら汎用プリセット音を使用", prompt="動作の意図(日本語可)", duration="秒(1-10)。プリセット音使用時のみ有効。音声添付時は音声長+2sになり無視", res_level="解像度レベル 39≈480p/64≈720p/80≈1080p", seed="seed(0=毎回ランダム自動採番)")
async def cmd_hakase(itx, image: discord.Attachment, audio: discord.Attachment | None = None, prompt: str = "", duration: float = 2.0, res_level: int = 64, seed: int = 0):
    if not _channel_ok(itx): await itx.response.send_message("このチャンネルでは無効です。", ephemeral=True); return
    await itx.response.defer(thinking=True)
    try:
        img = await asyncio.to_thread(_download_url_sync, image.url, image.filename)
        aud = None
        if audio is not None:
            aud = await asyncio.to_thread(_download_url_sync, audio.url, audio.filename)
        _st = _recent_inputs_by_channel.setdefault(itx.channel_id, {})
        _st.update({"image_path": img, "image_filename": image.filename})
        if aud: _st.update({"audio_path": aud, "audio_filename": audio.filename})
        if res_level not in RES_LEVELS: res_level = 64
        _audnote = "" if aud else "（音声なし→汎用プリセット音を使用）"
        _seednote = "ランダム" if int(seed) <= 0 else int(seed)
        await itx.followup.send(f"⏳ 生成開始: res_level={res_level} / {duration}s / seed={_seednote}{_audnote}（数分〜十数分）")
        # aud=None なら generate 側が AUTO_AUDIO_PRESET でプリセット補完
        await _generate_and_reply(itx.channel, itx.channel_id, img, aud, prompt=(prompt or "この人物を自然に可愛く動かす"), duration_sec=float(duration), res_level=int(res_level), seed=int(seed))
    except Exception as exc:
        await _safe_err(itx, f"❌ {str(exc)[:600]}")

@tree.command(name="free", description="Claude で意図を整形してから生成（画像+音声は添付済み前提）", guild=_GUILD)
async def cmd_free(itx, prompt: str):
    if not _channel_ok(itx): await itx.response.send_message("無効", ephemeral=True); return
    await itx.response.defer(thinking=True)
    state = _recent_inputs_by_channel.get(itx.channel_id, {})
    if not state.get("image_path") or not state.get("audio_path"):
        await itx.followup.send("先にチャットで画像+音声を添付してから /free を使ってください。"); return
    refined = await refine_prompt(prompt)
    await itx.followup.send(f"整形: {refined[:300]}")
    await _generate_and_reply(itx.channel, itx.channel_id, state["image_path"], state["audio_path"], prompt=refined)

@tree.command(name="ref", description="参照画像を Claude Vision で分析（添付音声で動画化）", guild=_GUILD)
async def cmd_ref(itx, image: discord.Attachment, audio: discord.Attachment, prompt: str = ""):
    if not _channel_ok(itx): await itx.response.send_message("無効", ephemeral=True); return
    await itx.response.defer(thinking=True)
    img = await asyncio.to_thread(_download_url_sync, image.url, image.filename)
    aud = await asyncio.to_thread(_download_url_sync, audio.url, audio.filename)
    _recent_inputs_by_channel.setdefault(itx.channel_id, {}).update({"image_path": img, "audio_path": aud})
    desc = ""
    try:
        desc = await analyze_reference_image(open(img, "rb").read(), "image/jpeg")
        if desc: await itx.followup.send(f"分析: {desc[:300]}")
    except Exception: pass
    await _generate_and_reply(itx.channel, itx.channel_id, img, aud, prompt=(prompt or desc or "この人物を自然に動かす"))

@tree.command(name="learn", description="直近の生成を成功例として記録", guild=_GUILD)
async def cmd_learn(itx, note: str = ""):
    if not _channel_ok(itx): await itx.response.send_message("無効", ephemeral=True); return
    last = _last_prompt_by_channel.get(itx.channel_id)
    if not last: await itx.response.send_message("直近の生成がありません。", ephemeral=True); return
    n = add_good_example(last["prompt"], note)
    await itx.response.send_message(f"📝 成功例を記録しました（計 {n} 件）", ephemeral=True)

@tree.command(name="distill", description="成功例を Claude で蒸留してパーソナライズ", guild=_GUILD)
async def cmd_distill(itx, min_examples: app_commands.Range[int, 3, 50] = 5):
    if not _channel_ok(itx): await itx.response.send_message("無効", ephemeral=True); return
    await itx.response.defer(thinking=True)
    if len(_good_examples) < min_examples:
        await itx.followup.send(f"成功例が {len(_good_examples)} 件（{min_examples} 件以上必要）"); return
    if not _claude_enabled():
        await itx.followup.send("ANTHROPIC_API_KEY 未設定のため蒸留できません。"); return
    def _call():
        try:
            c = _anthropic_client()
            ex = "\n".join(f"- {e.get('prompt','')[:120]} ({e.get('note','')[:40]})" for e in _good_examples[-30:])
            m = c.messages.create(model=_CLAUDE_MODEL, max_tokens=500,
                system="成功例から、この運用者の好み（動き・構図・雰囲気の傾向）を日本語の短いルール集に蒸留する。",
                messages=[{"role": "user", "content": ex}])
            return m.content[0].text.strip()
        except Exception as e:
            return f"(蒸留失敗: {e})"
    rules = await asyncio.to_thread(_call)
    _distilled["rules"] = rules
    try:
        os.makedirs(os.path.dirname(_DISTILL_JSON), exist_ok=True)
        json.dump(_distilled, open(_DISTILL_JSON, "w", encoding="utf-8"), ensure_ascii=False)
    except Exception: pass
    await itx.followup.send(f"🧪 蒸留完了:\n{rules[:1500]}")

@tree.command(name="chat_reset", description="会話履歴をリセット", guild=_GUILD)
async def cmd_chat_reset(itx):
    if not _channel_ok(itx): await itx.response.send_message("無効", ephemeral=True); return
    _get_history(itx.channel_id).clear()
    await itx.response.send_message("🧹 会話履歴をリセットしました。", ephemeral=True)

@tree.command(name="model", description="会話エンジンを切替 (hermes / grok)", guild=_GUILD)
@app_commands.choices(engine=[app_commands.Choice(name="hermes", value="hermes"), app_commands.Choice(name="grok", value="grok")])
async def cmd_model(itx, engine: app_commands.Choice[str]):
    if not _channel_ok(itx): await itx.response.send_message("無効", ephemeral=True); return
    key = engine.value
    if key == "grok" and not XAI_API_KEY:
        await itx.response.send_message("XAI_API_KEY 未設定のため grok 不可。hermes のままです。", ephemeral=True); return
    _model_key_by_channel[itx.channel_id] = key
    await itx.response.send_message(f"会話エンジン = {_LLM_REGISTRY[key]['label']}", ephemeral=True)

@tree.command(name="set", description="数値チューニングをこのチャンネルに設定", guild=_GUILD)
async def cmd_set(itx, key: str, value: str):
    if not _channel_ok(itx): await itx.response.send_message("無効", ephemeral=True); return
    ok, coerced, err = _coerce_tuning_value(key.strip(), value)
    if not ok: await itx.response.send_message(f"⚠️ {err}", ephemeral=True); return
    _get_tuning_overrides(itx.channel_id)[key.strip()] = coerced
    await itx.response.send_message(f"⚙️ {key} = {coerced}", ephemeral=True)

@tree.command(name="reset", description="このチャンネルの数値上書きをリセット", guild=_GUILD)
async def cmd_reset(itx):
    if not _channel_ok(itx): await itx.response.send_message("無効", ephemeral=True); return
    _tuning_by_channel.pop(itx.channel_id, None)
    await itx.response.send_message("数値を既定に戻しました。", ephemeral=True)

@tree.command(name="show", description="現在の数値設定を表示", guild=_GUILD)
async def cmd_show(itx):
    if not _channel_ok(itx): await itx.response.send_message("無効", ephemeral=True); return
    await itx.response.send_message("```json\n" + json.dumps(_get_tuning(itx.channel_id), ensure_ascii=False, indent=2) + "\n```", ephemeral=True)

@tree.command(name="queue", description="ComfyUI のキュー数", guild=_GUILD)
async def cmd_queue(itx):
    if not _channel_ok(itx): await itx.response.send_message("無効", ephemeral=True); return
    try:
        q = await asyncio.to_thread(lambda: requests.get(f"{COMFY_URL}/queue", timeout=10).json())
        n = len(q.get("queue_running", [])) + len(q.get("queue_pending", []))
        await itx.response.send_message(f"queue: {n}", ephemeral=True)
    except Exception as e:
        await itx.response.send_message(f"queue 取得失敗: {e}", ephemeral=True)

@tree.command(name="cancel", description="キューをクリアして中断", guild=_GUILD)
async def cmd_cancel(itx):
    if not _channel_ok(itx): await itx.response.send_message("無効", ephemeral=True); return
    try:
        await asyncio.to_thread(lambda: requests.post(f"{COMFY_URL}/queue", json={"clear": True}, timeout=10))
        await asyncio.to_thread(lambda: requests.post(f"{COMFY_URL}/interrupt", timeout=10))
        await itx.response.send_message("中断しました。", ephemeral=True)
    except Exception as e:
        await itx.response.send_message(f"中断失敗: {e}", ephemeral=True)

@bot.event
async def on_message(message):
    if message.author.bot: return
    if not _message_channel_ok(message): return
    text = (message.content or "").strip()
    if text.startswith("/"): return
    captured = await _capture_attachments(message)
    if not text:
        if captured:
            state = _recent_inputs_by_channel.get(message.channel.id, {})
            have = [k for k in ("image", "audio") if state.get(f"{k}_path")]
            await message.channel.send(f"受け取りました（{' + '.join(have)}）。指示文を送ってください。")
        return
    await chat_turn(text, message.channel, message.channel.id)

@bot.event
async def on_ready():
    await tree.sync(guild=_GUILD)
    print(f"Discord bot logged in: {bot.user}")
    print(f"Channels: {DISCORD_CHANNEL_IDS} / Guild: {DISCORD_GUILD_ID}")
    print("Commands: /hakase /free /ref /learn /distill /chat_reset /model /set /reset /show /queue /cancel")
    print(f"Natural chat: {'ON' if OPENROUTER_API_KEY else 'OFF'} (Hermes default / Grok via /model)")
    print(f"Claude features: {'ON' if _claude_enabled() else 'OFF'}")

try:
    await bot.start(DISCORD_BOT_TOKEN)
except KeyboardInterrupt:
    print("Stopping Discord bot...")
''')

nb = {"cells": cells, "metadata": {"language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
with open("synbai_discord_bridge_ltx_hakase.ipynb", "w", encoding="utf-8") as f:
    json.dump(nb, f, ensure_ascii=False, indent=1)
nb2 = json.load(open("synbai_discord_bridge_ltx_hakase.ipynb", encoding="utf-8"))
import ast as _ast
for i, c in enumerate(nb2["cells"]):
    if c["cell_type"] == "code":
        # 末尾 top-level await は IPython/Colab で有効。compile で PyCF フラグ許可して検証。
        compile("".join(c["source"]), f"<cell{i}>", "exec", flags=_ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
print(f"OK: synbai_discord_bridge_ltx_hakase.ipynb ({len(nb2['cells'])} cells, 全コードセル compile OK)")
