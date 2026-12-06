# -*- coding: utf-8 -*-
"""SYNBAI Unified Colab（H3-Image / Krea2 / H3 動画 フル統合）ノート 2 本のジェネレータ。

生成物:
  1. synbai_unified_colab_setup.ipynb  (初回・モデル一括 DL・bundle 作成用・8 セル)
  2. synbai_unified_colab.ipynb        (毎セッション日常起動用・4 セル)

特徴:
  - 既存 Drive キャッシュ (MyDrive/synbai/minimax_h3_image/models_cache 等) を自動再利用
  - セル 1 で ENABLE_H3_IMAGE / ENABLE_KREA2 / ENABLE_H3_VIDEO を個別 ON/OFF 可
  - GPU VRAM 自動判定 (L4 <35GB -> w4a8/int4, A100 >=35GB -> int8)
  - Civitai API トークンは Colab Secrets の CIVITAI_TOKEN から取得（ログには一切出さない）
  - Hugging Face パス自動解決 (list_repo_files で split_files/ 有無を吸収)
  - cloudflared 既定 + localhost.run 自動フォールバック + 自動再接続監視ループ
"""
from __future__ import annotations

import argparse
import ast
import json
from pathlib import Path

from _compat_block import COMPAT_DRIVE, COMPAT_SECRETS

REPO_DIR = Path(__file__).resolve().parent
BASE_SERVER_PATH = REPO_DIR / "h3_image_app_server.py"
UNIFIED_SERVER_PATH = REPO_DIR / "synbai_unified_colab_server.py"
OUT_SETUP = REPO_DIR / "synbai_unified_colab_setup.ipynb"
OUT_USAGE = REPO_DIR / "synbai_unified_colab.ipynb"

BASE_SERVER_TEXT = BASE_SERVER_PATH.read_text(encoding="utf-8")
UNIFIED_SERVER_TEXT = UNIFIED_SERVER_PATH.read_text(encoding="utf-8")
ast.parse(BASE_SERVER_TEXT)
ast.parse(UNIFIED_SERVER_TEXT)


def _md(s: str) -> dict:
    return {"cell_type": "markdown", "metadata": {}, "source": s.splitlines(keepends=True)}


def _code(s: str) -> dict:
    return {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": s.splitlines(keepends=True)}


# ---------------------------------------------------------------------------
# 共通 Cell 1（setup / usage で完全共有）
# ---------------------------------------------------------------------------
SHARED_C1 = (
    COMPAT_SECRETS
    + '''

# === セル1: SYNBAI Unified Colab 設定 (H3-Image / Krea2 / H3 動画 統合) ===
DRIVE_KIND        = "mydrive"
SHARED_DRIVE_NAME = ""
PROJECT_DIR       = "synbai/unified_colab"
USE_DRIVE         = True

if DRIVE_KIND == "shareddrive":
    assert SHARED_DRIVE_NAME, "SHARED_DRIVE_NAME を設定してください"
    DRIVE_BASE = f"/content/drive/Shareddrives/{SHARED_DRIVE_NAME}/{PROJECT_DIR}"
else:
    DRIVE_BASE = f"/content/drive/MyDrive/{PROJECT_DIR}"

UNIFIED_ROOT    = "/content/synbai_unified_colab"
COMFY_DIR       = f"{UNIFIED_ROOT}/ComfyUI"
COMFY_PORT      = 8188
APP_SERVER_PORT = 8388
LOG_PATH        = "/content/comfyui_unified_colab.log"
APP_LOG_PATH    = "/content/synbai_unified_colab_server.log"
OUTPUT_BASE     = f"{DRIVE_BASE}/outputs" if USE_DRIVE else f"{UNIFIED_ROOT}/outputs"
MODELS_CACHE    = f"{DRIVE_BASE}/models_cache" if USE_DRIVE else f"{UNIFIED_ROOT}/models_cache"
USER_CKPT_DIR   = f"{DRIVE_BASE}/checkpoints" if USE_DRIVE else f"{UNIFIED_ROOT}/checkpoints"
USER_LORA_DIR   = f"{DRIVE_BASE}/loras" if USE_DRIVE else f"{UNIFIED_ROOT}/loras"
APP_DATA_DIR    = f"{DRIVE_BASE}/app_data" if USE_DRIVE else f"{UNIFIED_ROOT}/app_data"
ENDPOINT_ENC_PATH = f"{DRIVE_BASE}/endpoint.enc" if USE_DRIVE else f"{UNIFIED_ROOT}/endpoint.enc"
APP_SERVER_DIR  = f"{UNIFIED_ROOT}/app_server"
APP_SERVER_PATH = f"{APP_SERVER_DIR}/synbai_unified_colab_server.py"
BUNDLE_NAME     = "unified_colab_bundle.tar.zst"
BUNDLE_PATH     = f"{DRIVE_BASE}/{BUNDLE_NAME}"

# --- 3 エンジン ON/OFF スイッチ（案 A: 全部 True なら 1 起動で全機能利用可）---
ENABLE_H3_IMAGE = True   # MiniMax-H3-Image (16MP・6step・Edit対応)
ENABLE_KREA2    = True   # Krea2 Turbo / RedMix (高速・軽量・NSFW リバランス)
ENABLE_H3_VIDEO = True   # MiniMax-H3 動画 (I2V / T2V・音声付き MP4)
INSTALL_H3_R2V  = False  # 任意: 参照顔動画 r2v モデル (+15~21GB)

# --- H3 動画 / Krea2 追加資産の自動 DL フラグ ---
# Colab 左メニュー「鍵アイコン (Secrets)」に CIVITAI_TOKEN を設定すると自動で取得します。
INSTALL_H3_VIDEO_REDCRAFT      = True   # Civitai 3262321: RedCraft Hybrid H3 A2A beta2 (21.5GB)
INSTALL_H3_VIDEO_CIVITAI_LORAS = True   # 記録済み Civitai H3 NSFW LoRA 7 本
INSTALL_H3_VIDEO_TURBO_LORA    = True   # HF drbaph 変換済み 8step Turbo LoRA (専用ノード不要)
INSTALL_H3_NSFW_HF_LORA        = True   # HF PinkFluffyBunny (fl2va)
INSTALL_KREA2_CIVITAI_AUTO     = True   # Civitai 検索 API で RedMix / Krea2 LoRA を自動取得 (失敗非致命)

# --- 起動・トンネル・LLM 設定 ---
LAUNCH_MODE      = "app"                         # "app" = スマホアプリ連携 API (:8388) | "ui" = ComfyUI ブラウザ UI (:8188)
TUNNEL_PROVIDER  = "cloudflared"                 # "cloudflared" (既定・安定) | "localhost.run"
LLM_FREE_ONLY    = False                         # False = 有料モデル優先 (スマホアプリから Grok/Hermes/無料枠をいつでも切替可)
OPENROUTER_MODEL = "x-ai/grok-4.7"               # 既定: Grok 4.7 (アプリから Hermes 4 / Grok 4.3 / Skyfall / 無料枠へ切替可)
COMFYUI_COMMIT   = "HEAD"                        # ComfyUI v0.45.0+ 必須

# --- 既存 Drive キャッシュ自動再利用（Heretic TE 26.4GB・H3-Image w4a8 等を再 DL しない）---
REUSE_CACHE_DIRS = [
    "/content/drive/MyDrive/synbai/minimax_h3_image/models_cache",
    "/content/drive/MyDrive/synbai/minimax_h3_image/checkpoints",
    "/content/drive/MyDrive/synbai/minimax_h3_image/loras",
    "/content/drive/MyDrive/synbai/minimax_h3/models_cache",
    "/content/drive/MyDrive/synbai/unified_bridge/models_cache",
    "/content/drive/MyDrive/synbai/unified_bridge/ComfyUI/models",
    "/content/drive/MyDrive/synbai/unified_bridge/loras",
]

# --- GPU ランタイム自動量子化判定 ---
QUANT_MODE = "auto"  # "auto" | "int8" | "light"
_DETECTED_GPU_NAME = ""
_DETECTED_VRAM_GB = 0
try:
    import subprocess as _sp_c1
    _gr1 = _sp_c1.run(
        ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
        capture_output=True, text=True, timeout=10,
    )
    if _gr1.returncode == 0 and _gr1.stdout.strip():
        _p1 = [x.strip() for x in _gr1.stdout.strip().splitlines()[0].split(",")]
        _DETECTED_GPU_NAME = _p1[0]
        _DETECTED_VRAM_GB = int(_p1[1]) // 1024
except Exception:
    pass

_IS_SMALL_VRAM = (QUANT_MODE == "light") or (QUANT_MODE == "auto" and 0 < _DETECTED_VRAM_GB < 35)
_H3_IMG_QUANT = "w4a8" if _IS_SMALL_VRAM else "int8"
_H3_VID_QUANT = "int4" if _IS_SMALL_VRAM else "int8"
print(f"🤖 GPU 自動判定: {_DETECTED_GPU_NAME or 'unknown'} ({_DETECTED_VRAM_GB}GB) -> H3-Image={_H3_IMG_QUANT}, H3-Video={_H3_VID_QUANT}")

# --- カスタムノード (導入失敗しても非致命) ---
CUSTOM_NODES = []
if ENABLE_H3_IMAGE:
    CUSTOM_NODES.append((
        "H3-Video-LoRA-Loader-for-Image",
        "https://github.com/DeepNeuralNerd/H3-Video-LoRA-Loader-for-Image.git",
    ))
if ENABLE_KREA2:
    CUSTOM_NODES.append((
        "Rebalance-Pack",
        "https://github.com/nova452/Rebalance-Pack.git",
    ))
if ENABLE_H3_VIDEO:
    CUSTOM_NODES.append((
        "ComfyUI-H3-Motion-Context",
        "https://github.com/NikoDemon80/ComfyUI-H3-Motion-Context.git",
    ))

# --- Hugging Face モデル宣言リスト ---
_NEED_HERETIC_TE = ENABLE_H3_IMAGE or ENABLE_H3_VIDEO
MODELS_HF = [
    # 共通: Heretic 脱検閲 TE (26.4GB・H3-Image & H3 動画で完全共有)
    {
        "repo_id": "ethanfel/Qwen3-VL-32B-Ultra-Heretic-MiniMax-H3-ComfyUI-INT8-ConvRot",
        "repo_file": "qwen3vl_32b_h3_ultra_uncensored_heretic_int8_convrot.safetensors",
        "dest": "text_encoders/qwen3vl_32b_h3_ultra_uncensored_heretic_int8_convrot.safetensors",
        "enabled": _NEED_HERETIC_TE,
    },
    # H3-Image DiT + VAE
    {
        "repo_id": "Comfy-Org/MiniMax-H3-Image",
        "repo_file": "diffusion_models/minimax_h3_image_pruned_w4a8.safetensors",
        "dest": "diffusion_models/minimax_h3_image_pruned_w4a8.safetensors",
        "enabled": ENABLE_H3_IMAGE and _H3_IMG_QUANT == "w4a8",
    },
    {
        "repo_id": "Comfy-Org/MiniMax-H3-Image",
        "repo_file": "diffusion_models/minimax_h3_image_pruned_int8_convrot.safetensors",
        "dest": "diffusion_models/minimax_h3_image_pruned_int8_convrot.safetensors",
        "enabled": ENABLE_H3_IMAGE and _H3_IMG_QUANT == "int8",
    },
    {
        "repo_id": "Comfy-Org/MiniMax-H3-Image",
        "repo_file": "vae/minimax_h3_image_vae_fp16.safetensors",
        "dest": "vae/minimax_h3_image_vae_fp16.safetensors",
        "enabled": ENABLE_H3_IMAGE,
    },
    # Krea2 基本セット (DiT fp8 + Qwen3-VL 4B fp8 + Qwen Image VAE)
    {
        "repo_id": "Comfy-Org/Krea-2",
        "repo_file": "diffusion_models/krea2_turbo_fp8_scaled.safetensors",
        "dest": "diffusion_models/krea2_turbo_fp8_scaled.safetensors",
        "enabled": ENABLE_KREA2,
    },
    {
        "repo_id": "Comfy-Org/Krea-2",
        "fallback_repos": ["Comfy-Org/Qwen3-VL"],
        "repo_file": "text_encoders/qwen3vl_4b_fp8_scaled.safetensors",
        "dest": "text_encoders/qwen3vl_4b_fp8_scaled.safetensors",
        "enabled": ENABLE_KREA2,
    },
    {
        "repo_id": "Comfy-Org/Krea-2",
        "fallback_repos": ["Comfy-Org/Qwen-Image", "Comfy-Org/Qwen-Image_ComfyUI"],
        "repo_file": "vae/qwen_image_vae.safetensors",
        "dest": "vae/qwen_image_vae.safetensors",
        "enabled": ENABLE_KREA2,
    },
    # H3 動画 fl2va (I2V / T2V) + Video/Audio VAE
    {
        "repo_id": "Abiray/Minimax-H3-nvfp4-INT4-INT8-Convrot",
        "repo_file": "MiniMax_H3_FL2VA_pruned_mixed_int4_int8_convrot.safetensors",
        "dest": "diffusion_models/MiniMax_H3_FL2VA_pruned_mixed_int4_int8_convrot.safetensors",
        "enabled": ENABLE_H3_VIDEO and _H3_VID_QUANT == "int4",
    },
    {
        "repo_id": "Comfy-Org/MiniMax-H3",
        "repo_file": "diffusion_models/minimax_h3_fl2va_pruned_int8_convrot.safetensors",
        "dest": "diffusion_models/minimax_h3_fl2va_pruned_int8_convrot.safetensors",
        "enabled": ENABLE_H3_VIDEO and _H3_VID_QUANT == "int8",
    },
    {
        "repo_id": "Comfy-Org/MiniMax-H3",
        "repo_file": "vae/minimax_h3_video_vae_fp16.safetensors",
        "dest": "vae/minimax_h3_video_vae_fp16.safetensors",
        "enabled": ENABLE_H3_VIDEO,
    },
    {
        "repo_id": "Comfy-Org/MiniMax-H3",
        "repo_file": "vae/minimax_h3_audio_vae_fp32.safetensors",
        "dest": "vae/minimax_h3_audio_vae_fp32.safetensors",
        "enabled": ENABLE_H3_VIDEO,
    },
    # 任意: H3 動画 r2v (参照顔動画)
    {
        "repo_id": "Abiray/Minimax-H3-nvfp4-INT4-INT8-Convrot",
        "repo_file": "MiniMax_H3_Ref2VA_pruned_mixed_int4_int8_convrot.safetensors",
        "dest": "diffusion_models/MiniMax_H3_Ref2VA_pruned_mixed_int4_int8_convrot.safetensors",
        "enabled": ENABLE_H3_VIDEO and INSTALL_H3_R2V and _H3_VID_QUANT == "int4",
        "optional": True,
    },
    {
        "repo_id": "Comfy-Org/MiniMax-H3",
        "repo_file": "diffusion_models/minimax_h3_ref2va_pruned_int8_convrot.safetensors",
        "dest": "diffusion_models/minimax_h3_ref2va_pruned_int8_convrot.safetensors",
        "enabled": ENABLE_H3_VIDEO and INSTALL_H3_R2V and _H3_VID_QUANT == "int8",
        "optional": True,
    },
    # 任意: H3 動画 Turbo LoRA (drbaph 変換済み・専用ノード不要)
    {
        "repo_id": "drbaph/MiniMax-H3-Turbo-Lora-ComfyUI",
        "repo_file": "minimax_h3_fl2v_turbo_8step_v1.0_comfyui_resized_avg_rank_21_bf16.safetensors",
        "dest": "loras/h3_video/minimax_h3_fl2v_turbo_8step_v1.0_comfyui_resized_avg_rank_21_bf16.safetensors",
        "enabled": ENABLE_H3_VIDEO and INSTALL_H3_VIDEO_TURBO_LORA,
        "optional": True,
    },
    # 任意: H3 動画 NSFW LoRA (HF・apache-2.0)
    {
        "repo_id": "SexGod1979/PinkFluffyBunny-MiniMax-H3",
        "repo_file": "PinkFluffyBunny-pruned-fl2va-v1-rank128.safetensors",
        "dest": "loras/h3_video/PinkFluffyBunny-pruned-fl2va-v1-rank128.safetensors",
        "enabled": (ENABLE_H3_VIDEO or ENABLE_H3_IMAGE) and INSTALL_H3_NSFW_HF_LORA,
        "optional": True,
    },
]
MODELS_HF = [m for m in MODELS_HF if m.get("enabled", True)]

# --- Civitai 記録済みモデル・LoRA（CIVITAI_TOKEN が Colab Secrets にあるとき自動 DL）---
CIVITAI_KNOWN_MODELS = []
if ENABLE_H3_VIDEO and INSTALL_H3_VIDEO_REDCRAFT:
    CIVITAI_KNOWN_MODELS.append({
        "name": "RedCraft Hybrid H3 A2A beta2",
        "version": 3262321,
        "dest": "diffusion_models/redcraftHybridH3A2A_h3A2AREDBeta2.safetensors",
        "optional": True,
    })
if ENABLE_H3_VIDEO and INSTALL_H3_VIDEO_CIVITAI_LORAS:
    CIVITAI_KNOWN_MODELS.extend([
        {"name": "HMNSFW AIO V2",                "version": 3206518, "dest": "loras/h3_video/HMNSFW_AIO_V2.safetensors",                "trigger": "hmmotion",  "optional": True},
        {"name": "HMPussy vagassist",            "version": 3215304, "dest": "loras/h3_video/vagassist_e40.safetensors",                "trigger": "Vagina",    "optional": True},
        {"name": "HMPenis",                      "version": 3218160, "dest": "loras/h3_video/HMPenis_v2_e35.safetensors",               "trigger": "HMPenis",   "optional": True},
        {"name": "HMBreasts",                    "version": 3216751, "dest": "loras/h3_video/HMBreasts_085e0750_e40.safetensors",       "trigger": "HMBreasts", "optional": True},
        {"name": "H3 Motion Booster",            "version": 3205912, "dest": "loras/h3_video/H3_Motion_Booster.safetensors",            "trigger": "dynfb1",    "optional": True},
        {"name": "NaughtyTimes pruned r128 v2",  "version": 3212436, "dest": "loras/h3_video/NaughtyTimes_pruned_r128_v2.safetensors",  "trigger": "",          "optional": True},
        {"name": "Cook POV Missionary Insertion","version": 3210503, "dest": "loras/h3_video/H3_Mis_Insrt_v07.safetensors",             "trigger": "",          "optional": True},
    ])

# Civitai 検索 API 経由で Krea2 の定番カスタムモデル/LoRA を自動補完（任意・失敗非致命）
KREA2_CIVITAI_QUERIES = [
    {"query": "redcraft KREA2 RedMix",  "type": "Checkpoint", "dest_dir": "diffusion_models", "match": ("redmix", "krea2"), "save_as": "redcraftKREA2RedMix_krea2Edition.safetensors"},
    {"query": "Krea2 realism",          "type": "LORA",       "dest_dir": "loras/krea2/quality", "match": ("realism", "krea"), "save_as": "Krea2-realism-V1.safetensors"},
    {"query": "herpov krea2",           "type": "LORA",       "dest_dir": "loras/krea2/nsfw",    "match": ("herpov",),         "save_as": "k2-herpov-v2.safetensors", "trigger": "herpov"},
    {"query": "krea2 nud3",             "type": "LORA",       "dest_dir": "loras/krea2/nsfw",    "match": ("nud3",),           "save_as": "krea2_nud3.safetensors"},
] if (ENABLE_KREA2 and INSTALL_KREA2_CIVITAI_AUTO) else []

# --- 後から追加する任意のカスタム チェックポイント / LoRA ---
CUSTOM_CHECKPOINTS = [
]
CUSTOM_LORAS = [
]

print(f"Drive:   {DRIVE_BASE}")
print(f"Engines: H3-Image={ENABLE_H3_IMAGE} | Krea2={ENABLE_KREA2} | H3-Video={ENABLE_H3_VIDEO} (r2v={INSTALL_H3_R2V})")
print(f"Models:  HF={len(MODELS_HF)} 件, Civitai確定={len(CIVITAI_KNOWN_MODELS)} 件, Krea2自動検索={len(KREA2_CIVITAI_QUERIES)} 件")
print(f"Server:  port {APP_SERVER_PORT} (LAUNCH_MODE={LAUNCH_MODE}, TUNNEL={TUNNEL_PROVIDER}, LLM_FREE_ONLY={LLM_FREE_ONLY})")
'''
)


# ---------------------------------------------------------------------------
# 共通 起動セル（setup セル7 / usage セル3）
# ---------------------------------------------------------------------------
SHARED_LAUNCH = '''# === ComfyUI + SYNBAI Unified API サーバー起動 + 自動再接続トンネル ===
import hashlib, os, queue, re, shutil, signal, socket, subprocess, sys, threading, time, urllib.request

subprocess.run(["pkill", "-f", f"{COMFY_DIR}/main.py"], check=False)
subprocess.run(["pkill", "-f", "synbai_unified_colab_server.py"], check=False)
for _tp in (COMFY_PORT, APP_SERVER_PORT):
    subprocess.run(["pkill", "-f", rf"cloudflared tunnel.*127\\.0\\.0\\.1:{_tp}"], check=False)
    subprocess.run(["pkill", "-f", rf"80:localhost:{_tp}.*nokey@localhost\\.run"], check=False)
time.sleep(1.5)
for _d in (OUTPUT_BASE, APP_DATA_DIR, USER_CKPT_DIR, USER_LORA_DIR):
    os.makedirs(_d, exist_ok=True)

_gpu_name, _vram_gb = "unknown", 0
try:
    _r = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
                        capture_output=True, text=True, timeout=10)
    if _r.returncode == 0 and _r.stdout.strip():
        _parts = [x.strip() for x in _r.stdout.strip().splitlines()[0].split(",")]
        _gpu_name, _vram_gb = _parts[0], int(_parts[1]) // 1024
except Exception:
    pass

_vram_flags = []
if 0 < _vram_gb < 18:
    _vram_flags = ["--lowvram"]
elif 18 <= _vram_gb <= 26:
    _vram_flags = ["--reserve-vram", "1.0"]
print(f"GPU: {_gpu_name} ({_vram_gb} GB)  flags={_vram_flags or ['default']}")

_args = [
    sys.executable, f"{COMFY_DIR}/main.py",
    "--listen", "127.0.0.1", "--port", str(COMFY_PORT),
    "--output-directory", OUTPUT_BASE,
    "--enable-cors-header", "*",
    *_vram_flags,
]
_logf = open(LOG_PATH, "w", encoding="utf-8", buffering=1)
_comfy = subprocess.Popen(_args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1,
                          cwd=COMFY_DIR, start_new_session=True)
def _pump_comfy():
    for _ln in _comfy.stdout:
        _logf.write(_ln)
    try:
        _logf.close()
    except Exception:
        pass
threading.Thread(target=_pump_comfy, daemon=True).start()

def _wait_port(port, proc, timeout=300):
    _s0 = time.time()
    while time.time() - _s0 < timeout:
        if proc.poll() is not None:
            return False
        _s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            _ok = _s.connect_ex(("127.0.0.1", port)) == 0
        finally:
            _s.close()
        if _ok:
            return True
        time.sleep(1.0)
    return False

if not _wait_port(COMFY_PORT, _comfy, timeout=360):
    raise RuntimeError(f"❌ ComfyUI 起動失敗。ログを確認: {LOG_PATH}")
print(f"✅ ComfyUI ready on 127.0.0.1:{COMFY_PORT}")

_app_proc = None
_pair_fp = ""
_tok_val = ""
if LAUNCH_MODE == "app":
    if not os.path.isfile(APP_SERVER_PATH):
        raise RuntimeError(f"❌ {APP_SERVER_PATH} が見つかりません。setup ノートを再実行してください。")
    _app_env = dict(os.environ)
    for _k in ("OPENROUTER_API_KEY", "OPENROUTER_KEY", "OPENROUTER_TOKEN", "XAI_API_KEY", "H3_APP_TOKEN", "OPENROUTER_MODEL"):
        _v = globals().get("_secret", lambda *a, **k: "")(_k) or os.environ.get(_k, "")
        if _v:
            _app_env[_k] = _v
    _or_resolved = (
        _app_env.get("OPENROUTER_API_KEY")
        or _app_env.get("OPENROUTER_KEY")
        or _app_env.get("OPENROUTER_TOKEN")
        or ""
    ).strip()
    _or_saved = os.path.join(APP_DATA_DIR, "openrouter_key.txt")
    if _or_resolved:
        _app_env["OPENROUTER_API_KEY"] = _or_resolved
        print("🔑 OPENROUTER_API_KEY=設定あり (Colab Secrets / env)")
    elif os.path.isfile(_or_saved) and os.path.getsize(_or_saved) > 0:
        print("🔑 OPENROUTER_API_KEY=設定あり (Drive app_data 保存済みキーを自動使用)")
    else:
        print("⚠️ OPENROUTER_API_KEY=未設定！Colab 左メニュー「🔑 Secrets」で OPENROUTER_API_KEY の「ノートブックからのアクセス」を ON にするか、アプリの「画像の設定」からキーを登録してください。")
    _app_cmd = [
        sys.executable, APP_SERVER_PATH,
        "--host", "127.0.0.1", "--port", str(APP_SERVER_PORT),
        "--comfy-url", f"http://127.0.0.1:{COMFY_PORT}",
        "--comfy-dir", COMFY_DIR,
        "--output-dir", OUTPUT_BASE,
        "--data-dir", APP_DATA_DIR,
        "--user-ckpt-dir", USER_CKPT_DIR,
        "--user-lora-dir", USER_LORA_DIR,
        "--free-only", "1" if LLM_FREE_ONLY else "0",
        "--enable-pair",
    ]
    if OPENROUTER_MODEL:
        _app_cmd += ["--openrouter-model", OPENROUTER_MODEL]

    def _spawn_app():
        _lf = open(APP_LOG_PATH, "a", encoding="utf-8", buffering=1)
        _p = subprocess.Popen(_app_cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1,
                              env=_app_env, start_new_session=True)
        def _pump():
            for _l in _p.stdout:
                _lf.write(_l)
            try:
                _lf.close()
            except Exception:
                pass
        threading.Thread(target=_pump, daemon=True).start()
        return _p

    _app_proc = _spawn_app()
    if not _wait_port(APP_SERVER_PORT, _app_proc, timeout=90):
        raise RuntimeError(f"❌ 統合 API サーバー起動失敗。ログを確認: {APP_LOG_PATH}")
    _tok_file = os.path.join(APP_DATA_DIR, "token.txt")
    _tok_val = _app_env.get("H3_APP_TOKEN") or (open(_tok_file, encoding="utf-8").read().strip() if os.path.isfile(_tok_file) else "")
    _pair_fp = hashlib.sha256(_tok_val.encode("utf-8")).hexdigest()[:10] if _tok_val else ""
    print(f"✅ SYNBAI Unified API ready on 127.0.0.1:{APP_SERVER_PORT} (fp={_pair_fp})")

_target_port = APP_SERVER_PORT if LAUNCH_MODE == "app" else COMFY_PORT

def _ensure_cloudflared():
    _cf = shutil.which("cloudflared")
    if _cf:
        return _cf
    _dst = "/usr/local/bin/cloudflared"
    try:
        urllib.request.urlretrieve(
            "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64",
            _dst,
        )
        os.chmod(_dst, 0o755)
        return _dst
    except Exception as _e:
        print(f"⚠️ cloudflared 取得失敗（localhost.run へフォールバック）: {_e}")
        return None

def _start_tunnel(provider):
    if provider == "cloudflared":
        _cf = _ensure_cloudflared()
        if _cf:
            _tp = subprocess.Popen(
                [_cf, "tunnel", "--url", f"http://127.0.0.1:{_target_port}", "--no-autoupdate"],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1, start_new_session=True,
            )
            _pat = re.compile(r"https://(?!api\\.)[a-z0-9-]+\\.trycloudflare\\.com")
            return _tp, _pat, "cloudflared"
    _tp = subprocess.Popen(
        ["ssh", "-o", "StrictHostKeyChecking=no", "-o", "ServerAliveInterval=30",
         "-o", "ServerAliveCountMax=3", "-o", "ExitOnForwardFailure=yes",
         "-R", f"80:localhost:{_target_port}", "nokey@localhost.run"],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1, start_new_session=True,
    )
    _pat = re.compile(r"https://(?!admin\\.|docs\\.|www\\.)[a-z0-9-]+\\.(?:lhr\\.life|localhost\\.run)")
    return _tp, _pat, "localhost.run"

def _publish_endpoint(pub_url):
    if LAUNCH_MODE != "app" or not _tok_val or not globals().get("ENDPOINT_ENC_PATH"):
        return False
    try:
        if APP_SERVER_DIR not in sys.path:
            sys.path.insert(0, APP_SERVER_DIR)
        import h3_image_app_server as _h3s
        _h3s.write_endpoint_pointer(ENDPOINT_ENC_PATH, _tok_val, pub_url, backend="colab-unified")
        return True
    except Exception as _pe:
        print(f"⚠️ Drive 自動同期ポインタ更新失敗: {_pe}", flush=True)
        return False

def _kill_proc(p):
    if p is None or p.poll() is not None:
        return
    try:
        os.killpg(os.getpgid(p.pid), signal.SIGTERM)
        p.wait(timeout=5)
    except Exception:
        try:
            os.killpg(os.getpgid(p.pid), signal.SIGKILL)
        except Exception:
            pass

_backoff = 5
_cur_prov = TUNNEL_PROVIDER
try:
    while True:
        _tp, _pat, _used_prov = _start_tunnel(_cur_prov)
        _url = None
        _q = queue.Queue()
        def _reader(proc, q):
            for _l in proc.stdout:
                q.put(_l)
        threading.Thread(target=_reader, args=(_tp, _q), daemon=True).start()
        _t0 = time.time()
        while time.time() - _t0 < 45:
            if _tp.poll() is not None:
                break
            try:
                _line = _q.get(timeout=0.5)
            except queue.Empty:
                continue
            if "ERR" in _line or "/tunnel" in _line:
                continue
            _m = _pat.search(_line)
            if _m:
                _url = _m.group(0)
                break
        if _url:
            _backoff = 5
            print("\\n" + "=" * 64)
            print(f"🌐 公開 URL ({_used_prov}): {_url}")
            if LAUNCH_MODE == "app" and _pair_fp:
                # トンネル再接続時にも 1 回ペアリングできるよう pair_once を再作成
                with open(os.path.join(APP_DATA_DIR, "pair_once"), "w", encoding="utf-8") as _pf:
                    _pf.write(str(time.time()) + "\\n")
                _synced = _publish_endpoint(_url)
                if _synced:
                    print(f"🔄 Drive 自動同期ポインタ更新済み: {ENDPOINT_ENC_PATH}")
                    print("   （ペアリング済みスマホアプリは URL 貼り直し不要で自動接続します）")
                print(f"📱 初回ペアリング URL (未接続端末用・1 回限り):")
                print(f"   {_url}/dl/{_pair_fp}/pair.json")
            print("=" * 64, flush=True)
            while _tp.poll() is None:
                if _comfy.poll() is not None:
                    raise RuntimeError(f"ComfyUI が終了しました (exit={_comfy.returncode})")
                if _app_proc is not None and _app_proc.poll() is not None:
                    print("⚠️ 統合 API サーバー停止を検知 → 自動再起動します…", flush=True)
                    _app_proc = _spawn_app()
                    _wait_port(APP_SERVER_PORT, _app_proc, timeout=60)
                time.sleep(2.0)
            print(f"⚠️ トンネル切断 ({_used_prov}) → {_backoff} 秒後に自動再接続します…", flush=True)
        else:
            print(f"⚠️ {_used_prov} URL 取得失敗 → フォールバック切替して {_backoff} 秒後に再試行…", flush=True)
            _cur_prov = "localhost.run" if _used_prov == "cloudflared" else "cloudflared"
        _kill_proc(_tp)
        time.sleep(_backoff)
        _backoff = min(60, _backoff * 2)
except KeyboardInterrupt:
    print("⏹ ユーザー停止")
finally:
    _kill_proc(_app_proc)
    _kill_proc(_comfy)
'''


def build_setup_notebook() -> dict:
    cells = []
    cells.append(_md("""# SYNBAI Unified Colab — 初回セットアップ & モデル一括 DL

**H3-Image / Krea2 / H3 動画（I2V・T2V）** の 3 エンジンを Google Colab 1 セッションへ統合する初回セットアップノートです。

## 事前準備（Colab 左メニュー「鍵アイコン」Secrets）
- `OPENROUTER_API_KEY`: 日本語→英語会話プロンプト展開用（既定 `LLM_FREE_ONLY=True` で `:free` 無料枠のみ使用・残高消費 $0）
- `CIVITAI_TOKEN`: Civitai の `RedCraft Hybrid H3 A2A beta2` / H3 NSFW LoRA 7 本 / Krea2 カスタムモデル自動 DL 用（未設定でも HF モデルのみで動作します）

## 手順
1. セル 1〜6 を上から順に実行（既存の `synbai/minimax_h3_image/models_cache` にある Heretic TE 26.4GB 等は自動で再利用されます）
2. セル 7 を実行すると `cloudflared` トンネルとスマホアプリ用ペアリング URL が表示されます
3. 2 回目以降は日常起動ノート `synbai_unified_colab.ipynb`（セル 1→2→3）だけで起動できます
"""))
    cells.append(_code(SHARED_C1))

    # Cell 2: GPU + Drive マウント + ComfyUI clone
    c2 = (
        '''# === セル2: GPU 確認 + Drive マウント + ComfyUI 取得 ===
import os, shutil, subprocess, sys, time

print("Checking GPU...")
try:
    _r = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
                        capture_output=True, text=True, timeout=10)
    if _r.returncode == 0 and _r.stdout.strip():
        print("  GPU:", _r.stdout.strip().splitlines()[0])
except Exception as _e:
    print("  GPU check failed:", _e)
'''
        + COMPAT_DRIVE
        + '''
for _d in (UNIFIED_ROOT, OUTPUT_BASE, MODELS_CACHE, USER_CKPT_DIR, USER_LORA_DIR, APP_DATA_DIR):
    os.makedirs(_d, exist_ok=True)
for _sub in ("h3_image", "krea2", "h3_video"):
    os.makedirs(os.path.join(USER_CKPT_DIR, _sub), exist_ok=True)
    os.makedirs(os.path.join(USER_LORA_DIR, _sub), exist_ok=True)

if not os.path.isdir(f"{COMFY_DIR}/.git"):
    subprocess.run(["git", "clone", "--depth", "1", "https://github.com/comfyanonymous/ComfyUI.git", COMFY_DIR], check=True)
else:
    subprocess.run(["git", "-C", COMFY_DIR, "pull", "--ff-only"], check=False)
if COMFYUI_COMMIT and COMFYUI_COMMIT != "HEAD":
    subprocess.run(["git", "-C", COMFY_DIR, "checkout", COMFYUI_COMMIT], check=True)
print("✅ ComfyUI ready:", COMFY_DIR)
'''
    )
    cells.append(_code(c2))

    # Cell 3: カスタムノード + 依存インストール (torch 保護 + Rebalance-Pack 自動パッチ)
    c3 = '''# === セル3: カスタムノード導入 + 依存インストール (torch 保護) ===
import importlib.metadata as _ilmeta, os, re, shutil, subprocess, sys

_cn_dir = f"{COMFY_DIR}/custom_nodes"
os.makedirs(_cn_dir, exist_ok=True)

for _name, _url in CUSTOM_NODES + [("ComfyUI-Manager", "https://github.com/ltdrdata/ComfyUI-Manager.git")]:
    _dst = f"{_cn_dir}/{_name}"
    if os.path.isdir(_dst):
        print(f"  [skip] {_name}")
        continue
    print(f"  [clone] {_name} ...")
    _r = subprocess.run(["git", "clone", "--depth", "1", _url, _dst], capture_output=True, text=True)
    print(f"     {'✅ OK' if _r.returncode == 0 else '⚠️ 失敗(非致命): ' + (_r.stderr or '')[:140]}")

# ConditioningKrea2Rebalance 既知バグ (per_layer_weights=plw -> weights=plw) を自動修復
for _root, _, _fs in os.walk(_cn_dir):
    for _fn in _fs:
        if _fn.endswith(".py") and "rebalance" in _fn.lower():
            _fp = os.path.join(_root, _fn)
            try:
                _s = open(_fp, encoding="utf-8").read()
                if "per_layer_weights=plw" in _s:
                    open(_fp, "w", encoding="utf-8").write(_s.replace("per_layer_weights=plw", "weights=plw"))
                    print(f"🔧 パッチ適用: {_fp}")
            except Exception:
                pass

def _snap_torch():
    _s = {}
    for _p in ("torch", "torchvision", "torchaudio"):
        try:
            _s[_p] = _ilmeta.version(_p)
        except Exception:
            pass
    return _s

def _filter_torch(req_path):
    lines = open(req_path, encoding="utf-8").readlines()
    keep = [l for l in lines if re.split(r"[<>=!~ \\[\\];]", l.strip(), maxsplit=1)[0].lower() not in ("torch", "torchvision", "torchaudio")]
    tmp = req_path + ".notorch"
    open(tmp, "w", encoding="utf-8").writelines(keep)
    return tmp

_torch_snap = _snap_torch()
if shutil.which("uv") is None:
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "uv", "--break-system-packages"], check=False)
_use_uv = shutil.which("uv") is not None

_reqs = [f"{COMFY_DIR}/requirements.txt"]
for _d in sorted(os.listdir(_cn_dir)):
    _rf = f"{_cn_dir}/{_d}/requirements.txt"
    if os.path.isfile(_rf):
        _reqs.append(_rf)

for _rf in _reqs:
    _f = _filter_torch(_rf)
    _cmd = (["uv", "pip", "install", "--system", "-q", "-r", _f] if _use_uv
            else [sys.executable, "-m", "pip", "install", "-q", "-r", _f, "--break-system-packages"])
    subprocess.run(_cmd, check=False)

_extra_pkgs = ["fastapi", "uvicorn", "python-multipart", "websockets", "pillow", "requests", "cryptography", "huggingface_hub", "hf_xet"]
_cmd2 = (["uv", "pip", "install", "--system", "-q", *_extra_pkgs] if _use_uv
         else [sys.executable, "-m", "pip", "install", "-q", *_extra_pkgs, "--break-system-packages"])
subprocess.run(_cmd2, check=False)

_chk = subprocess.run([sys.executable, "-c", "import torch; print(torch.cuda.is_available())"], capture_output=True, text=True)
if _chk.stdout.strip() != "True" and _torch_snap:
    _pkgs = [f"{k}=={v}" for k, v in _torch_snap.items()]
    subprocess.run([sys.executable, "-m", "pip", "install", "--break-system-packages", "--force-reinstall", "--no-deps", *_pkgs], check=False)

print("✅ セル3 完了")
'''
    cells.append(_code(c3))

    # Cell 4: HF モデル + Civitai 記録済みモデル + Krea2 自動検索 + 既存キャッシュ再利用
    c4 = '''# === セル4: 全モデル一括取得（既存 Drive キャッシュ再利用 + HF + Civitai）===
import json, os, shutil, subprocess, sys, time, urllib.parse, urllib.request
from huggingface_hub import HfApi

_models_root = f"{COMFY_DIR}/models"
_hf_tok = globals().get("_secret", lambda *a, **k: "")("HF_TOKEN") or os.environ.get("HF_TOKEN") or None
_civ_tok = (
    globals().get("_secret", lambda *a, **k: "")("CIVITAI_TOKEN")
    or globals().get("_secret", lambda *a, **k: "")("CIVITAI_API_KEY")
    or os.environ.get("CIVITAI_TOKEN")
    or os.environ.get("CIVITAI_API_KEY")
    or ""
).strip()
print(f"🔑 HF_TOKEN={'設定あり' if _hf_tok else '未設定'} | CIVITAI_TOKEN={'設定あり' if _civ_tok else '未設定'}")

def _atomic_copy(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.realpath(src) == os.path.realpath(dst):
        return
    _part = f"{dst}.{os.getpid()}.part"
    try:
        shutil.copy2(src, _part)
        os.replace(_part, dst)
    finally:
        if os.path.exists(_part):
            try:
                os.remove(_part)
            except OSError:
                pass

_RESERVE_LOCAL_BYTES = 15 * 1024**3
def _place_local(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.realpath(src) == os.path.realpath(dst):
        return
    _sz = os.path.getsize(src)
    _free = shutil.disk_usage(UNIFIED_ROOT).free
    if _free - _sz < _RESERVE_LOCAL_BYTES:
        if os.path.islink(dst) or os.path.exists(dst):
            os.remove(dst)
        os.symlink(src, dst)
        print(f"     ℹ️ ローカル SSD 空き保護のため symlink 配置: {os.path.basename(dst)}")
        return
    _atomic_copy(src, dst)

def _curl_safe_download(url, dst_part, secret_mask="", min_bytes=1_000_000):
    # URL をコマンド引数ではなく stdin config (-K -) で渡し、トークンを ps や stderr ログへ一切出さない
    _cfg = f'url = "{url}"\\noutput = "{dst_part}"\\n'
    _r = subprocess.run(
        ["curl", "-fL", "--retry", "3", "--retry-delay", "5", "-sS", "-K", "-"],
        input=_cfg, capture_output=True, text=True,
    )
    if _r.returncode != 0 or not os.path.exists(dst_part) or os.path.getsize(dst_part) < min_bytes:
        _err = (_r.stderr or _r.stdout or "").strip()
        if secret_mask:
            _err = _err.replace(secret_mask, "***").replace(urllib.parse.quote(secret_mask), "***")
        if os.path.exists(dst_part):
            os.remove(dst_part)
        return False, f"rc={_r.returncode} {_err[:160]}"
    # HTML エラーページの誤保存ガード
    with open(dst_part, "rb") as _hf:
        _head = _hf.read(32).lstrip().lower()
    if _head.startswith((b"<!doctype", b"<html", b"<?xml")):
        os.remove(dst_part)
        return False, "HTML エラーページを受信したため破棄しました"
    return True, ""

def _reuse_lookup(basename):
    for _d in REUSE_CACHE_DIRS:
        if os.path.isdir(_d):
            for _r, _, _fs in os.walk(_d):
                if basename in _fs:
                    _p = os.path.join(_r, basename)
                    if os.path.getsize(_p) > 0:
                        return _p
    return None

_repo_files_cache = {}
def _resolve_hf_repo_file(entry):
    _base = os.path.basename(entry["repo_file"])
    _repos = [entry["repo_id"]] + list(entry.get("fallback_repos") or [])
    _api = HfApi(token=_hf_tok)
    for _rid in _repos:
        if _rid not in _repo_files_cache:
            try:
                _repo_files_cache[_rid] = list(_api.list_repo_files(_rid))
            except Exception:
                _repo_files_cache[_rid] = []
        _files = _repo_files_cache[_rid]
        if entry["repo_file"] in _files:
            return _rid, entry["repo_file"]
        for _f in _files:
            if os.path.basename(_f) == _base:
                return _rid, _f
    return entry["repo_id"], entry["repo_file"]

def _dirsize(d):
    _t = 0
    for _r, _, _fs in os.walk(d):
        for _f in _fs:
            try:
                _t += os.path.getsize(os.path.join(_r, _f))
            except OSError:
                pass
    return _t

def _hf_dl_watchdog(repo_id, filename, stage_dir, tries=5, stall_s=240):
    _env = dict(os.environ)
    if _hf_tok:
        _env["HF_TOKEN"] = _hf_tok
    _env["HF_XET_HIGH_PERFORMANCE"] = "1"
    _env["HF_XET_CACHE"] = os.path.join(stage_dir, ".xet_cache")
    _code = (
        "import os,sys;from huggingface_hub import hf_hub_download;"
        "p=hf_hub_download(repo_id=sys.argv[1],filename=sys.argv[2],local_dir=sys.argv[3],"
        "token=(os.environ.get('HF_TOKEN') or None));print('DLPATH='+p,flush=True)"
    )
    _log = os.path.join(stage_dir, ".watchdog.log")
    for _a in range(1, tries + 1):
        with open(_log, "w", encoding="utf-8", errors="replace") as _lf:
            _p = subprocess.Popen([sys.executable, "-c", _code, repo_id, filename, stage_dir],
                                  env=_env, stdout=_lf, stderr=subprocess.STDOUT)
            _last, _lt = _dirsize(stage_dir), time.time()
            try:
                while _p.poll() is None:
                    time.sleep(5)
                    _cur = _dirsize(stage_dir)
                    if _cur > _last + 1_000_000:
                        _last, _lt = _cur, time.time()
                    elif time.time() - _lt > stall_s:
                        print(f"     [watchdog] stall {stall_s}s -> retry ({_a}/{tries})")
                        break
            finally:
                if _p.poll() is None:
                    _p.kill()
                _p.wait(timeout=15)
        _path = None
        for _ln in open(_log, encoding="utf-8", errors="replace"):
            if _ln.startswith("DLPATH="):
                _path = _ln[7:].strip()
        if _p.returncode == 0 and _path and os.path.exists(_path):
            return _path
        time.sleep(4)
    raise RuntimeError(f"HF DL failed: {repo_id}::{filename}")

def _fetch_hf(entry):
    _rel = entry["dest"]
    _dst = os.path.join(_models_root, _rel)
    _cache = os.path.join(MODELS_CACHE, _rel)
    os.makedirs(os.path.dirname(_dst), exist_ok=True)
    os.makedirs(os.path.dirname(_cache), exist_ok=True)
    if os.path.exists(_dst) and os.path.getsize(_dst) > 0:
        print(f"  [skip]  {_rel}")
        return True
    if os.path.exists(_cache) and os.path.getsize(_cache) > 0:
        print(f"  [cache] {_rel}")
        _place_local(_cache, _dst)
        return True
    _reuse = _reuse_lookup(os.path.basename(entry["repo_file"]))
    if _reuse:
        print(f"  [reuse] {_rel} <- {_reuse} (Drive 二重コピーせず再利用)")
        _place_local(_reuse, _dst)
        return True
    _rid, _rfile = _resolve_hf_repo_file(entry)
    print(f"  [hf-dl] {_rid} :: {_rfile}", flush=True)
    _stage = os.path.join(UNIFIED_ROOT, ".hf_stage", os.path.basename(_rel).replace(".", "_"))
    os.makedirs(_stage, exist_ok=True)
    try:
        _dl = _hf_dl_watchdog(_rid, _rfile, _stage)
        _atomic_copy(_dl, _cache)
        _place_local(_cache, _dst)
        print(f"     ✅ Drive 保存完了 ({os.path.getsize(_cache)/(1024**3):.2f} GB)")
        return True
    except Exception as _e:
        print(f"     ⚠️ 失敗: {str(_e)[:180]}")
        return False
    finally:
        shutil.rmtree(_stage, ignore_errors=True)

def _download_civitai_version(version_id, dest_rel, label="", trigger=""):
    _dst = os.path.join(_models_root, dest_rel)
    _cache = os.path.join(MODELS_CACHE, dest_rel)
    os.makedirs(os.path.dirname(_dst), exist_ok=True)
    os.makedirs(os.path.dirname(_cache), exist_ok=True)
    _reuse = _reuse_lookup(os.path.basename(dest_rel))
    if os.path.exists(_cache) and os.path.getsize(_cache) > 0:
        print(f"  [cache] {dest_rel}")
        _place_local(_cache, _dst)
    elif _reuse:
        print(f"  [reuse] {dest_rel} <- {_reuse}")
        _place_local(_reuse, _dst)
    elif os.path.exists(_dst) and os.path.getsize(_dst) > 0:
        print(f"  [skip]  {dest_rel}")
        _atomic_copy(_dst, _cache)
    else:
        if not _civ_tok:
            print(f"  [skip-no-token] {label or dest_rel} (CIVITAI_TOKEN 未設定)")
            return False
        print(f"  [civitai] {label or dest_rel} (version={version_id}) ...", flush=True)
        _part = os.path.join(UNIFIED_ROOT, f".civ_{version_id}.part")
        _url = f"https://civitai.com/api/download/models/{int(version_id)}?token={urllib.parse.quote(_civ_tok)}"
        try:
            _ok_dl, _err_dl = _curl_safe_download(_url, _part, secret_mask=_civ_tok)
            if not _ok_dl:
                print(f"     ⚠️ Civitai DL 失敗 (version={version_id}): {_err_dl}")
                return False
            _atomic_copy(_part, _cache)
            os.remove(_part)
            _place_local(_cache, _dst)
            print(f"     ✅ Drive 保存完了 ({os.path.getsize(_cache)/(1024**2):.1f} MB)")
        except Exception as _e:
            if os.path.exists(_part):
                os.remove(_part)
            print(f"     ⚠️ Civitai DL 例外: {str(_e)[:140]}")
            return False
    if trigger and dest_rel.startswith("loras/"):
        for _base_p in (_dst, _cache):
            if os.path.isdir(os.path.dirname(_base_p)):
                with open(os.path.splitext(_base_p)[0] + ".txt", "w", encoding="utf-8") as _tf:
                    _tf.write(trigger + "\\n")
    return True

print("=" * 60)
print(f"1) Hugging Face モデル取得 ({len(MODELS_HF)} 件)")
print("=" * 60)
_ng_req = []
for _e in MODELS_HF:
    if not _fetch_hf(_e) and not _e.get("optional"):
        _ng_req.append(_e["dest"])

if CIVITAI_KNOWN_MODELS:
    print("\\n" + "=" * 60)
    print(f"2) Civitai 記録済みモデル・LoRA 取得 ({len(CIVITAI_KNOWN_MODELS)} 件)")
    print("=" * 60)
    for _cm in CIVITAI_KNOWN_MODELS:
        _download_civitai_version(_cm["version"], _cm["dest"], label=_cm["name"], trigger=_cm.get("trigger", ""))

if KREA2_CIVITAI_QUERIES and _civ_tok:
    print("\\n" + "=" * 60)
    print(f"3) Krea2 Civitai 自動検索取得 ({len(KREA2_CIVITAI_QUERIES)} 件)")
    print("=" * 60)
    for _kq in KREA2_CIVITAI_QUERIES:
        _rel = f"{_kq['dest_dir']}/{_kq['save_as']}"
        if os.path.exists(os.path.join(MODELS_CACHE, _rel)) and os.path.getsize(os.path.join(MODELS_CACHE, _rel)) > 0:
            print(f"  [cache] {_rel}")
            _atomic_copy(os.path.join(MODELS_CACHE, _rel), os.path.join(_models_root, _rel))
            continue
        try:
            _qs = urllib.parse.urlencode({"query": _kq["query"], "types": _kq["type"], "nsfw": "true", "limit": "5"})
            _req = urllib.request.Request(f"https://civitai.com/api/v1/models?{_qs}", headers={"User-Agent": "SYNBAI/2.0"})
            with urllib.request.urlopen(_req, timeout=20) as _resp:
                _items = (json.loads(_resp.read().decode("utf-8")) or {}).get("items") or []
            _picked_vid = None
            for _it in _items:
                _title = str(_it.get("name") or "").lower()
                if all(tok in _title for tok in _kq["match"]):
                    _vers = _it.get("modelVersions") or []
                    if _vers:
                        _picked_vid = _vers[0].get("id")
                        break
            if _picked_vid:
                _download_civitai_version(_picked_vid, _rel, label=_kq["query"], trigger=_kq.get("trigger", ""))
            else:
                print(f"  [not-found] {_kq['query']} (手動で checkpoints/krea2 または loras/krea2 へ配置可)")
        except Exception as _ke:
            print(f"  ⚠️ 検索失敗 ({_kq['query']}): {str(_ke)[:120]}")

# カスタム追加分 & Drive checkpoints/ loras/ 同期
for _entries, _uroot, _sub in ((CUSTOM_CHECKPOINTS, USER_CKPT_DIR, "diffusion_models"), (CUSTOM_LORAS, USER_LORA_DIR, "loras")):
    for _ce in _entries:
        _sa = str(_ce.get("save_as") or "").strip().lstrip("/")
        if not _sa:
            continue
        _dd = os.path.join(_uroot, _sa)
        os.makedirs(os.path.dirname(_dd), exist_ok=True)
        if not (os.path.exists(_dd) and os.path.getsize(_dd) > 0):
            if _ce.get("url"):
                _u = str(_ce["url"])
                if "civitai.com" in _u and _civ_tok and "token=" not in _u:
                    _u += ("&" if "?" in _u else "?") + f"token={urllib.parse.quote(_civ_tok)}"
                _ok_c, _err_c = _curl_safe_download(_u, _dd + ".part", secret_mask=_civ_tok)
                if _ok_c:
                    os.replace(_dd + ".part", _dd)
                else:
                    print(f"  ⚠️ カスタム DL 失敗 ({_sa}): {_err_c}")
    for _dp, _, _fns in os.walk(_uroot):
        for _fn in sorted(_fns):
            if _fn.lower().endswith((".safetensors", ".txt", ".json")):
                _s = os.path.join(_dp, _fn)
                if os.path.getsize(_s) > 0:
                    _place_local(_s, os.path.join(_models_root, _sub, os.path.relpath(_s, _uroot)))

if _ng_req:
    raise RuntimeError(f"❌ 必須 HF モデル取得失敗: {_ng_req}")
print("\\n✅ セル4 全モデル配置完了！")
'''
    cells.append(_code(c4))

    # Cell 5: 統合サーバー 2 本配置
    c5 = (
        '''# === セル5: SYNBAI Unified API サーバー配置 ===
import os

os.makedirs(APP_SERVER_DIR, exist_ok=True)
BASE_SERVER_PY = '''
        + repr(BASE_SERVER_TEXT)
        + '''
UNIFIED_SERVER_PY = '''
        + repr(UNIFIED_SERVER_TEXT)
        + '''

with open(f"{APP_SERVER_DIR}/h3_image_app_server.py", "w", encoding="utf-8", newline="\\n") as _f:
    _f.write(BASE_SERVER_PY)
with open(APP_SERVER_PATH, "w", encoding="utf-8", newline="\\n") as _f:
    _f.write(UNIFIED_SERVER_PY)
print(f"✅ サーバー配置完了: {APP_SERVER_DIR} (base={len(BASE_SERVER_PY)}B, unified={len(UNIFIED_SERVER_PY)}B)")
'''
    )
    cells.append(_code(c5))

    # Cell 6: スモーク検証 + bundle 作成
    c6 = '''# === セル6: ComfyUI 起動スモーク (/object_info 検証) + bundle 作成 ===
import json as _j6, os as _os6, shutil as _sh6, signal as _sig6, socket, subprocess, sys, threading, time, urllib.request

SMOKE_LOG = "/content/comfyui_unified_smoke.log"
subprocess.run(["pkill", "-f", f"{COMFY_DIR}/main.py"], check=False)
time.sleep(1.5)
_lf = open(SMOKE_LOG, "w", encoding="utf-8", buffering=1)
_p = subprocess.Popen([sys.executable, f"{COMFY_DIR}/main.py", "--listen", "127.0.0.1", "--port", str(COMFY_PORT)],
                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1, cwd=COMFY_DIR, start_new_session=True)
threading.Thread(target=lambda: ([_lf.write(l) for l in _p.stdout], _lf.close()), daemon=True).start()

_ok = False
_t0 = time.time()
while time.time() - _t0 < 360:
    if _p.poll() is not None:
        break
    _s = socket.socket()
    try:
        if _s.connect_ex(("127.0.0.1", COMFY_PORT)) == 0:
            _ok = True
            break
    finally:
        _s.close()
    time.sleep(1.0)

_pass = False
if _ok:
    with urllib.request.urlopen(f"http://127.0.0.1:{COMFY_PORT}/object_info", timeout=180) as _r:
        _oi = _j6.load(_r)
    _checks = ["UNETLoader", "CLIPLoader", "VAELoader", "LoraLoaderModelOnly", "KSampler", "SamplerCustomAdvanced"]
    if ENABLE_H3_IMAGE:
        _checks += ["MiniMaxH3ImageConditioning", "SamplerLCM"]
    if ENABLE_H3_VIDEO:
        _checks += ["MiniMaxH3ImageToVideo", "VAEDecodeAudio", "CreateVideo", "SaveVideo"]
    _miss = [n for n in _checks if n not in _oi]
    for _n in _checks:
        print(f"  {'OK  ' if _n in _oi else 'MISS'}  {_n}")
    print(f"  {'OK  ' if 'ConditioningKrea2Rebalance' in _oi else 'INFO'}  ConditioningKrea2Rebalance (任意)")
    print(f"  {'OK  ' if 'MiniMaxH3SigmaShift' in _oi else 'INFO'}  MiniMaxH3SigmaShift (任意)")
    _pass = not _miss
    if _miss:
        print(f"❌ 必須ノード不足: {_miss}")
    else:
        print("✅ スモーク検証 PASS")

if _p.poll() is None:
    try:
        _os6.killpg(_os6.getpgid(_p.pid), _sig6.SIGTERM)
        _p.wait(timeout=15)
    except Exception:
        try:
            _os6.killpg(_os6.getpgid(_p.pid), _sig6.SIGKILL)
        except Exception:
            pass

if not _ok or not _pass:
    raise RuntimeError(f"❌ スモーク検証 FAIL (started={_ok}, pass={_pass})。ログを確認してください: {SMOKE_LOG}")

if IS_COLAB and USE_DRIVE and _pass:
    if _sh6.which("zstd") is None:
        subprocess.run(["apt-get", "-qq", "install", "-y", "zstd"], check=False)
    _tmp = f"{UNIFIED_ROOT}/.tmp_{BUNDLE_NAME}"
    _tr = subprocess.run([
        "tar", "--exclude=ComfyUI/models", "--exclude=ComfyUI/output", "--exclude=ComfyUI/input",
        "--exclude=ComfyUI/temp", "--exclude=.git", "--exclude=__pycache__",
        "-I", "zstd -T0 -10", "-cf", _tmp, "-C", UNIFIED_ROOT, "ComfyUI", "app_server",
    ], capture_output=True, text=True)
    if _tr.returncode == 0 and _os6.path.exists(_tmp):
        _part = BUNDLE_PATH + ".part"
        try:
            _sh6.copy2(_tmp, _part)
            _os6.replace(_part, BUNDLE_PATH)
        finally:
            for _c in (_tmp, _part):
                if _os6.path.exists(_c):
                    _os6.remove(_c)
        print(f"✅ bundle 作成完了: {BUNDLE_PATH} ({_os6.path.getsize(BUNDLE_PATH)/(1024**3):.2f} GB)")
    else:
        print(f"⚠️ bundle 作成失敗: {(_tr.stderr or _tr.stdout)[-240:]}")
'''
    cells.append(_code(c6))
    cells.append(_code("# === セル7: 初回動作確認用 統合サーバー＋トンネル起動 ===\n" + SHARED_LAUNCH))
    return {"cells": cells, "metadata": {"language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}


def build_usage_notebook() -> dict:
    cells = []
    cells.append(_md("""# SYNBAI Unified Colab — 毎セッション日常起動ノート

> **初回のみ**: 先に `synbai_unified_colab_setup.ipynb` のセル 1〜6 を実行して Drive にキャッシュと bundle を作成してください。

**H3-Image / Krea2 / H3 動画（I2V・T2V）** の 3 エンジンを Google Colab 上で毎回立ち上げる日常ノートです。
- 急ぐ日はセル 1 で使わないエンジンを `False` にするとさらに高速起動できます。
- セル 3 の **ペアリング URL** を `SYNBAI H3 Colab`（v2.3.0+）の設定タブ → `Colab` 枠に貼るだけで全機能が使えます。
"""))
    cells.append(_code(SHARED_C1))

    c2 = (
        '''# === セル2: Drive マウント + bundle 展開 + 依存補完 + 全モデル高速復元 ===
import importlib.metadata as _ilmeta, os, re, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor, as_completed

print("Checking GPU...")
try:
    _r = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
                        capture_output=True, text=True, timeout=10)
    if _r.returncode == 0 and _r.stdout.strip():
        print("  GPU:", _r.stdout.strip().splitlines()[0])
except Exception:
    pass
'''
        + COMPAT_DRIVE
        + '''
if not os.path.exists(BUNDLE_PATH):
    raise RuntimeError(f"❌ {BUNDLE_NAME} が見つかりません: {BUNDLE_PATH}\\n先に synbai_unified_colab_setup.ipynb のセル1〜6を実行してください。")

os.makedirs(UNIFIED_ROOT, exist_ok=True)
for _d in (OUTPUT_BASE, USER_CKPT_DIR, USER_LORA_DIR, APP_DATA_DIR):
    os.makedirs(_d, exist_ok=True)

if shutil.which("zstd") is None:
    if subprocess.run(["apt-get", "-qq", "install", "-y", "zstd"], check=False).returncode != 0:
        subprocess.run(["apt-get", "-qq", "update"], check=False)
        subprocess.run(["apt-get", "-qq", "install", "-y", "zstd"], check=True)

print("📂 bundle 展開中...")
_rc = 1
for _bt in range(3):
    _rc = subprocess.run(["tar", "--zstd", "-xf", BUNDLE_PATH, "-C", UNIFIED_ROOT]).returncode
    if _rc == 0:
        break
    time.sleep(10 * (_bt + 1))
if _rc != 0:
    raise RuntimeError(f"❌ bundle 展開失敗 (exit={_rc})")
print("✅ bundle 展開完了")

# ノート同梱の最新統合 API サーバー 2 本を毎回上書き同期（bundle 作り直し不要で最新 API を反映）
os.makedirs(APP_SERVER_DIR, exist_ok=True)
_U_BASE_PY = '''
        + repr(BASE_SERVER_TEXT)
        + '''
_U_UNIFIED_PY = '''
        + repr(UNIFIED_SERVER_TEXT)
        + '''
with open(f"{APP_SERVER_DIR}/h3_image_app_server.py", "w", encoding="utf-8", newline="\\n") as _sf1:
    _sf1.write(_U_BASE_PY)
with open(APP_SERVER_PATH, "w", encoding="utf-8", newline="\\n") as _sf2:
    _sf2.write(_U_UNIFIED_PY)
print(f"✅ 最新 API サーバー同期完了 (base={len(_U_BASE_PY)}B, unified={len(_U_UNIFIED_PY)}B)")

# 依存補完 (torch 保護)
if shutil.which("uv") is None:
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "uv", "--break-system-packages"], check=False)
_use_uv = shutil.which("uv") is not None

def _filter_torch(req_path):
    lines = open(req_path, encoding="utf-8").readlines()
    keep = [l for l in lines if re.split(r"[<>=!~ \\[\\];]", l.strip(), maxsplit=1)[0].lower() not in ("torch", "torchvision", "torchaudio")]
    tmp = req_path + ".notorch"
    open(tmp, "w", encoding="utf-8").writelines(keep)
    return tmp

_reqs = [f"{COMFY_DIR}/requirements.txt"]
_cn_dir = f"{COMFY_DIR}/custom_nodes"
if os.path.isdir(_cn_dir):
    for _d in sorted(os.listdir(_cn_dir)):
        _rf = f"{_cn_dir}/{_d}/requirements.txt"
        if os.path.isfile(_rf):
            _reqs.append(_rf)
for _rf in _reqs:
    if os.path.isfile(_rf):
        _f = _filter_torch(_rf)
        _cmd = (["uv", "pip", "install", "--system", "-q", "-r", _f] if _use_uv
                else [sys.executable, "-m", "pip", "install", "-q", "-r", _f, "--break-system-packages"])
        subprocess.run(_cmd, check=False)

_app_deps = [p for p, m in (
    ("fastapi", "fastapi"), ("uvicorn", "uvicorn"), ("python-multipart", "multipart"),
    ("websockets", "websockets"), ("pillow", "PIL"), ("requests", "requests"),
    ("cryptography", "cryptography"),
) if subprocess.run([sys.executable, "-c", f"import {m}"], capture_output=True).returncode != 0]
if _app_deps:
    _cmd2 = (["uv", "pip", "install", "--system", "-q", *_app_deps] if _use_uv
             else [sys.executable, "-m", "pip", "install", "-q", *_app_deps, "--break-system-packages"])
    subprocess.run(_cmd2, check=False)

# モデル高速復元（有効エンジンのモデルをローカル SSD へ並列コピー。空き不足時は自動 symlink）
import uuid as _u_u2
_models_root = f"{COMFY_DIR}/models"
_RESERVE_LOCAL_BYTES = 15 * 1024**3

def _copy_progress(src, dst, prefix=""):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    _sz = os.path.getsize(src)
    if os.path.exists(dst) and not os.path.islink(dst) and os.path.getsize(dst) == _sz:
        return f"  [skip]  {prefix}"
    if os.path.islink(dst):
        os.remove(dst)
    if shutil.disk_usage(UNIFIED_ROOT).free - _sz < _RESERVE_LOCAL_BYTES:
        os.symlink(src, dst)
        return f"  [link]  {prefix} (空き容量保護)"
    for _att in range(3):
        _part = f"{dst}.{_u_u2.uuid4().hex[:6]}.part"
        try:
            _t0 = time.time()
            with open(src, "rb") as _fs, open(_part, "wb") as _fd:
                while True:
                    _b = _fs.read(8 * 1024 * 1024)
                    if not _b:
                        break
                    _fd.write(_b)
            os.replace(_part, dst)
            return f"  [ok]    {prefix} ({_sz/(1024**3):.2f}GB / {time.time()-_t0:.0f}s)"
        except OSError as _e:
            if os.path.exists(_part):
                try:
                    os.remove(_part)
                except OSError:
                    pass
            if _e.errno == 107 and _att < 2:
                time.sleep(15 * (_att + 1))
            else:
                raise

def _want_cache_file(rel):
    low = rel.lower()
    if low.startswith("vae/"):
        if "minimax_h3_image_vae" in low:
            return ENABLE_H3_IMAGE
        if "qwen_image_vae" in low:
            return ENABLE_KREA2
        if "minimax_h3_video_vae" in low or "minimax_h3_audio_vae" in low:
            return ENABLE_H3_VIDEO
    if low.startswith("text_encoders/"):
        if "qwen3vl_4b" in low:
            return ENABLE_KREA2
        return ENABLE_H3_IMAGE or ENABLE_H3_VIDEO
    if low.startswith("diffusion_models/"):
        if "h3_image" in low:
            return ENABLE_H3_IMAGE
        if any(k in low for k in ("fl2v", "ref2v", "a2a", "hybridh3")):
            return ENABLE_H3_VIDEO
        return ENABLE_KREA2
    return True

_tasks_by_dst = {}
# 既存再利用キャッシュ (minimax_h3_image/models_cache 等) -> 自前 MODELS_CACHE -> ユーザー配置 の順に上書き登録（重複排除）
for _cache_dir in list(REUSE_CACHE_DIRS) + [MODELS_CACHE]:
    if not os.path.isdir(_cache_dir):
        continue
    for _r, _, _fs in os.walk(_cache_dir):
        for _fn in sorted(_fs):
            if not _fn.lower().endswith((".safetensors", ".txt", ".json")):
                continue
            _src = os.path.join(_r, _fn)
            if os.path.getsize(_src) <= 0:
                continue
            _rel = os.path.relpath(_src, _cache_dir).replace("\\\\", "/")
            if not any(_rel.startswith(p) for p in ("diffusion_models/", "text_encoders/", "vae/", "loras/")):
                continue
            if _want_cache_file(_rel):
                _dst = os.path.join(_models_root, _rel)
                _tasks_by_dst[_dst] = (_src, _dst, _rel)

for _uroot, _sub in ((USER_CKPT_DIR, "diffusion_models"), (USER_LORA_DIR, "loras")):
    if os.path.isdir(_uroot):
        for _r, _, _fs in os.walk(_uroot):
            for _fn in sorted(_fs):
                if _fn.lower().endswith((".safetensors", ".txt", ".json")):
                    _src = os.path.join(_r, _fn)
                    if os.path.getsize(_src) > 0:
                        _rel = os.path.relpath(_src, _uroot).replace("\\\\", "/")
                        _dst = os.path.join(_models_root, _sub, _rel)
                        _tasks_by_dst[_dst] = (_src, _dst, f"user/{_sub}/{_rel}")

_tasks = list(_tasks_by_dst.values())
print(f"\\n📂 モデル復元開始 ({len(_tasks)} 件・並列2)...")
with ThreadPoolExecutor(max_workers=2) as _ex:
    _futs = [_ex.submit(_copy_progress, s, d, lbl) for s, d, lbl in _tasks]
    for _ft in as_completed(_futs):
        print(_ft.result(), flush=True)

print("\\n✅ 復元完了！セル3 を実行して統合サーバー＋トンネルを起動してください。")
'''
    )
    cells.append(_code(c2))
    cells.append(_code("# === セル3: ComfyUI + 統合 API サーバー起動 + 自動再接続トンネル ===\n" + SHARED_LAUNCH))
    return {"cells": cells, "metadata": {"language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}


def _extract_var(src: str, name: str) -> str:
    tree = ast.parse(src)
    for n in tree.body:
        if isinstance(n, ast.Assign):
            for t in n.targets:
                if isinstance(t, ast.Name) and t.id == name:
                    v = ast.literal_eval(n.value)
                    assert isinstance(v, str)
                    return v
    raise AssertionError(f"{name} not found")


def _verify(path: Path, expected_cells: int) -> dict:
    nb = json.loads(path.read_text(encoding="utf-8"))
    assert len(nb["cells"]) == expected_cells, f"{path.name}: expected {expected_cells} got {len(nb['cells'])}"
    for i, c in enumerate(nb["cells"]):
        s = "".join(c["source"])
        assert "\x08" not in s, f"{path.name} cell {i} contains 0x08"
        if c["cell_type"] == "code":
            ast.parse(s)
    return nb


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", type=Path, default=REPO_DIR)
    a = ap.parse_args(argv)
    a.out_dir.mkdir(parents=True, exist_ok=True)
    sp = a.out_dir / OUT_SETUP.name
    up = a.out_dir / OUT_USAGE.name

    sp.write_text(json.dumps(build_setup_notebook(), ensure_ascii=False, indent=1), encoding="utf-8")
    up.write_text(json.dumps(build_usage_notebook(), ensure_ascii=False, indent=1), encoding="utf-8")

    snb = _verify(sp, 8)
    unb = _verify(up, 4)
    assert snb["cells"][1]["source"] == unb["cells"][1]["source"], "Cell 1 mismatch"
    c5 = "".join(snb["cells"][5]["source"])
    assert _extract_var(c5, "BASE_SERVER_PY") == BASE_SERVER_TEXT
    assert _extract_var(c5, "UNIFIED_SERVER_PY") == UNIFIED_SERVER_TEXT
    print(f"OK: {sp.name} (8 cells) & {up.name} (4 cells) generated & verified PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
