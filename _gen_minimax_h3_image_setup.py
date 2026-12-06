# -*- coding: utf-8 -*-
"""Colab 運用向け MiniMax-H3-Image ノートブック 2 本を同時生成するジェネレータ（真実のソース）。

生成物:
  1. synbai_minimax_h3_image_setup.ipynb  (初回・構成変更用・8 セル)
  2. synbai_minimax_h3_image.ipynb        (毎セッション起動用・4 セル、3〜5 分起動)

設計:
  - セル 1 の設定 (SHARED_C1) を両ノートで単一ソース共有し、パスやフラグのズレを構造的に防ぐ。
  - _compat_block.py を無改変で import し、Colab 主軸（RunPod 互換も維持）。
  - 既存 H3 動画の Drive キャッシュ (MyDrive/synbai/minimax_h3/models_cache) があれば
    Qwen3-VL-32B TE (Heretic/Stock 26-27GB) を再 DL せず自動再利用する。
  - 既存 H3 動画 ComfyUI が同一セッションにある場合も extra_model_paths.yaml で
    text_encoders / loras のみ安全共有（diffusion_models / vae は動画と分離）。

検証（生成末尾で自動実行）:
  - 両ノート全コードセルの ast.parse
  - Cell 5 埋め込み WF リテラルの ast.literal_eval -> json.loads -> ソース JSON と dict 完全一致
  - setup / usage の Cell 1 完全一致
  - 制御文字 (0x08) 非混入
"""
from __future__ import annotations

import argparse
import ast
import json
from pathlib import Path

from _compat_block import COMPAT_DRIVE, COMPAT_SECRETS

REPO_DIR = Path(__file__).resolve().parent
WF_T2I_PATH = REPO_DIR / "synbai_minimax_h3_image_t2i.json"
WF_EDIT_PATH = REPO_DIR / "synbai_minimax_h3_image_edit.json"
APP_SERVER_SRC_PATH = REPO_DIR / "h3_image_app_server.py"
OUT_SETUP = REPO_DIR / "synbai_minimax_h3_image_setup.ipynb"
OUT_USAGE = REPO_DIR / "synbai_minimax_h3_image.ipynb"


def _load_wf(path: Path) -> tuple[dict, str]:
    data = json.loads(path.read_text(encoding="utf-8"))
    compact = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    assert "'" not in compact, f"{path.name} にアポストロフィが含まれています"
    return data, compact


WF_T2I_OBJ, WF_T2I_COMPACT = _load_wf(WF_T2I_PATH)
WF_EDIT_OBJ, WF_EDIT_COMPACT = _load_wf(WF_EDIT_PATH)
APP_SERVER_TEXT = APP_SERVER_SRC_PATH.read_text(encoding="utf-8")
ast.parse(APP_SERVER_TEXT)


def _md(s: str) -> dict:
    return {"cell_type": "markdown", "metadata": {}, "source": s.splitlines(keepends=True)}


def _code(s: str) -> dict:
    return {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": s.splitlines(keepends=True)}


# ---------------------------------------------------------------------------
# 共通 Cell 1（setup / usage で 1 バイト違わず共有）
# ---------------------------------------------------------------------------
SHARED_C1 = (
    COMPAT_SECRETS
    + '''

# === セル1: 設定 + MiniMax-H3-Image モデル/ノード宣言（setup / 使用ノート共通） ===
DRIVE_KIND        = "mydrive"             # "mydrive" | "shareddrive" | "custom"
SHARED_DRIVE_NAME = ""                    # shareddrive 時のみ使用
PROJECT_DIR       = "synbai/minimax_h3_image"

# True=Google Drive にモデルキャッシュ・bundle・生成画像を永続化（既定・2回目以降は数分起動）
# False=/content のみで使い捨て検証（Drive 容量を使わないが毎回モデル再 DL）
USE_DRIVE = True

if DRIVE_KIND == "shareddrive":
    assert SHARED_DRIVE_NAME, "SHARED_DRIVE_NAME を設定してください"
    DRIVE_BASE = f"/content/drive/Shareddrives/{SHARED_DRIVE_NAME}/{PROJECT_DIR}"
else:
    DRIVE_BASE = f"/content/drive/MyDrive/{PROJECT_DIR}"

MINIMAX_IMG_ROOT = "/content/synbai_minimax_h3_image"
COMFY_DIR        = f"{MINIMAX_IMG_ROOT}/ComfyUI"
COMFY_PORT       = 8188                   # ComfyUI 内部ポート
APP_SERVER_PORT  = 8388                   # Android アプリ互換 API サーバーポート
LOG_PATH         = "/content/comfyui_minimax_h3_image.log"
APP_LOG_PATH     = "/content/h3_image_app_server.log"
OUTPUT_BASE      = f"{DRIVE_BASE}/outputs" if USE_DRIVE else f"{MINIMAX_IMG_ROOT}/outputs"
MODELS_CACHE     = f"{DRIVE_BASE}/models_cache" if USE_DRIVE else f"{MINIMAX_IMG_ROOT}/models_cache"
USER_CKPT_DIR    = f"{DRIVE_BASE}/checkpoints" if USE_DRIVE else f"{MINIMAX_IMG_ROOT}/checkpoints"
USER_LORA_DIR    = f"{DRIVE_BASE}/loras" if USE_DRIVE else f"{MINIMAX_IMG_ROOT}/loras"
APP_DATA_DIR     = f"{DRIVE_BASE}/app_data" if USE_DRIVE else f"{MINIMAX_IMG_ROOT}/app_data"
APP_SERVER_PATH  = f"{MINIMAX_IMG_ROOT}/app_server/h3_image_app_server.py"
BUNDLE_NAME      = "minimax_h3_image_bundle.tar.zst"
BUNDLE_PATH      = f"{DRIVE_BASE}/{BUNDLE_NAME}"

# --- 起動モード & Android アプリ連携設定 ---
# LAUNCH_MODE:
#   "app" = Android アプリ互換 API サーバー(:8388)をトンネル公開＋ペアリング URL 表示（既定）
#   "ui"  = 従来どおり ComfyUI ブラウザ UI(:8188)を直接トンネル公開
LAUNCH_MODE      = "app"
TUNNEL_PROVIDER  = "cloudflared"          # "cloudflared" (既定・安定/自動フォールバック付) | "localhost.run"

# --- 会話 LLM 設定（有料 Grok / Hermes 優先・スマホアプリからいつでも切替可）---
# False (既定): OpenRouter 有料モデル（Grok 4.7 -> Hermes 4 405B -> Grok 4.3 -> Skyfall）
# True:        :free 無料モデルのみ使用（残クレジット消費保護）
LLM_FREE_ONLY    = False
OPENROUTER_MODEL = "x-ai/grok-4.7"

# ★ ComfyUI バージョン要件: MiniMaxH3ImageConditioning (PR #17655/#17661) は ComfyUI v0.45.0+ が必須。
#   HEAD で開始し、セル6 スモーク PASS 後に安定 commit SHA へピンしてください。
COMFYUI_COMMIT = "HEAD"

# --- 既存 H3 動画環境との TE / LoRA 共有（Drive キャッシュ再利用 + extra_model_paths.yaml）---
SHARE_H3_MODELS = True
SHARED_H3_MODEL_DIRS = [
    "/content/synbai_minimax_h3/ComfyUI/models",
    "/workspace/content/synbai_minimax_h3/ComfyUI/models",
]
REUSE_CACHE_DIRS = [
    "/content/drive/MyDrive/synbai/minimax_h3/models_cache",
    "/content/synbai_minimax_h3/ComfyUI/models",
    "/workspace/content/synbai_minimax_h3/ComfyUI/models",
]

# --- 量子化・NSFW 系統フラグ ---
# H3_IMG_QUANT:
#   "auto" (既定・GPU VRAM を自動判定: >=35GB [A100/H100/G4] -> "int8" / <35GB [L4等] -> "w4a8")
#   "int8" (~21GB・画質優先、A100 40GB / G4 96GB 推奨)
#   "w4a8" (~12.5GB・省VRAM/高速、Colab L4 24GB 推奨)
#   "both" (両方取得して UI/アプリから切替)
H3_IMG_QUANT = "auto"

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

H3_IMG_QUANT = str(H3_IMG_QUANT).strip().lower()
assert H3_IMG_QUANT in ("auto", "int8", "w4a8", "both"), f"不正な H3_IMG_QUANT: {H3_IMG_QUANT} (auto/int8/w4a8/both のいずれか)"

if H3_IMG_QUANT == "auto":
    _EFFECTIVE_QUANT = "w4a8" if (0 < _DETECTED_VRAM_GB < 35) else "int8"
    print(f"🤖 GPU ランタイム自動判定: {_DETECTED_GPU_NAME or 'unknown'} ({_DETECTED_VRAM_GB}GB) -> 量子化={_EFFECTIVE_QUANT}")
else:
    _EFFECTIVE_QUANT = H3_IMG_QUANT

# Text Encoder:
#   ※Heretic TE (ethanfel, 26.4GB) は Colab から実測 ~12MB/s (初回約 40 分)。
#     Drive に一度キャッシュすれば 2 回目以降は高速コピーで済みます。
#     初回だけ急いで疎通確認したい場合は INSTALL_HERETIC_TE=False, INSTALL_STOCK_TE=True
#     (Comfy-Org ~300MB/s・約 2 分) にして先に動作確認できます。
INSTALL_HERETIC_TE           = True   # 脱検閲 TE (Qwen3-VL-32B Ultra Heretic INT8-ConvRot, 26.4GB)
INSTALL_STOCK_TE             = True   # 純正 TE (Comfy-Org, 27GB。Heretic との A/B 比較用)
INSTALL_INT4_TE              = False  # 省VRAM/L4 向け TE (Abiray int4_convrot, 14.95GB。stock 系の量子化)
INSTALL_VIDEO_LORA_FILTER    = True   # DeepNeuralNerd/H3-Video-LoRA-Loader-for-Image (H3動画 NSFW LoRA 転用)
INSTALL_MODALITY_LORA_LOADER = False  # 任意代替: Dantemss/ComfyUI-H3-Modality-Lora-Loader
INSTALL_VIDEO_NSFW_LORAS     = True   # H3動画 NSFW LoRA 転用テスト (PinkFluffyBunny・apache-2.0)
INSTALL_PROMPT_ENHANCER      = False  # ★NSFW 時は無害化・拒否の主因となるため既定 OFF

# --- Colab ローカルディスク容量ガード ---
# Colab ローカルディスクは Heretic(26.4GB) + Stock(27GB) の同時保持で逼迫するため、
# Colab で両方 True の場合は Stock TE を自動 OFF にする。
if IS_COLAB and INSTALL_HERETIC_TE and INSTALL_STOCK_TE:
    print("ℹ️ Colab 容量ガード: Heretic TE + Stock TE の同時保持を避けるため INSTALL_STOCK_TE=False に調整しました。")
    print("   （Stock TE で先に疎通確認したい場合は INSTALL_HERETIC_TE=False, INSTALL_STOCK_TE=True に変更）")
    INSTALL_STOCK_TE = False

# --- カスタムノード: (clone 先フォルダ名, GitHub URL) ---
CUSTOM_NODES = []
if INSTALL_VIDEO_LORA_FILTER:
    CUSTOM_NODES.append((
        "H3-Video-LoRA-Loader-for-Image",
        "https://github.com/DeepNeuralNerd/H3-Video-LoRA-Loader-for-Image.git",
    ))
if INSTALL_MODALITY_LORA_LOADER:
    CUSTOM_NODES.append((
        "ComfyUI-H3-Modality-Lora-Loader",
        "https://github.com/Dantemss/ComfyUI-H3-Modality-Lora-Loader.git",
    ))

# --- モデル宣言リスト ---
_WANT_INT8 = _EFFECTIVE_QUANT in ("int8", "both")
_WANT_W4A8 = _EFFECTIVE_QUANT in ("w4a8", "both")

MODELS_H3_IMAGE = [
    # DiT int8_convrot (~21GB・A100/G4 推奨)
    {
        "repo_id": "Comfy-Org/MiniMax-H3-Image",
        "repo_file": "diffusion_models/minimax_h3_image_pruned_int8_convrot.safetensors",
        "dest": "diffusion_models/minimax_h3_image_pruned_int8_convrot.safetensors",
        "enabled": _WANT_INT8,
    },
    # DiT w4a8 (~12.5GB・L4 24GB 推奨)
    {
        "repo_id": "Comfy-Org/MiniMax-H3-Image",
        "repo_file": "diffusion_models/minimax_h3_image_pruned_w4a8.safetensors",
        "dest": "diffusion_models/minimax_h3_image_pruned_w4a8.safetensors",
        "enabled": _WANT_W4A8,
    },
    # H3-Image 専用 VAE (~1.17GB・動画 VAE とは別ファイル)
    {
        "repo_id": "Comfy-Org/MiniMax-H3-Image",
        "repo_file": "vae/minimax_h3_image_vae_fp16.safetensors",
        "dest": "vae/minimax_h3_image_vae_fp16.safetensors",
        "enabled": True,
    },
    # Heretic 脱検閲 TE (26.4GB・H3 動画と共通系)
    {
        "repo_id": "ethanfel/Qwen3-VL-32B-Ultra-Heretic-MiniMax-H3-ComfyUI-INT8-ConvRot",
        "repo_file": "qwen3vl_32b_h3_ultra_uncensored_heretic_int8_convrot.safetensors",
        "dest": "text_encoders/qwen3vl_32b_h3_ultra_uncensored_heretic_int8_convrot.safetensors",
        "enabled": INSTALL_HERETIC_TE,
    },
    # Stock TE (27GB・Comfy-Org 高速 CDN / A/B 比較用)
    {
        "repo_id": "Comfy-Org/MiniMax-H3",
        "repo_file": "text_encoders/qwen3vl_32b_minimax_h3_int8_convrot.safetensors",
        "dest": "text_encoders/qwen3vl_32b_minimax_h3_int8_convrot.safetensors",
        "enabled": INSTALL_STOCK_TE,
    },
    # INT4 TE (14.95GB・L4 省VRAM/高速用)
    {
        "repo_id": "Abiray/Minimax-H3-nvfp4-INT4-INT8-Convrot",
        "repo_file": "text_encoders/qwen3vl_32b_minimax_h3_int4_convrot.safetensors",
        "dest": "text_encoders/qwen3vl_32b_minimax_h3_int4_convrot.safetensors",
        "enabled": INSTALL_INT4_TE,
    },
    # 任意: H3 動画 NSFW LoRA（H3-Video-LoRA-Loader-for-Image 経由で転用検証。不在/失敗時は非致命）
    {
        "repo_id": "SexGod1979/PinkFluffyBunny-MiniMax-H3",
        "repo_file": "PinkFluffyBunny_MiniMax_H3_fl2v.safetensors",
        "dest": "loras/PinkFluffyBunny_MiniMax_H3_fl2v.safetensors",
        "enabled": INSTALL_VIDEO_NSFW_LORAS,
        "optional": True,
    },
]
MODELS_H3_IMAGE = [m for m in MODELS_H3_IMAGE if m.get("enabled", True)]

# 公式ワークフローテンプレ (best-effort DL)
H3_IMG_WF_BASE = "https://raw.githubusercontent.com/Comfy-Org/workflow_templates/main/templates/"
OFFICIAL_WORKFLOWS = [
    ("image_minimax_h3_image_t2i.json", "image_minimax_h3_image_t2i.json"),
    ("image_minimax_h3_image_edit.json", "image_minimax_h3_image_edit.json"),
]

# --- 後から追加するカスタム チェックポイント / LoRA（任意・追記するだけで Colab 高速 DL & 永続化）---
# ※Google Drive の USER_CKPT_DIR (checkpoints/) や USER_LORA_DIR (loras/) に手動アップした
#   .safetensors もサブフォルダ含め自動で認識されます（Colab 稼働中のホット追加にも対応）。
# 書式例:
#   HF  : {"repo_id": "owner/repo", "repo_file": "sub/model.safetensors", "save_as": "my_custom.safetensors"}
#   URL : {"url": "https://civitai.com/api/download/models/123456", "save_as": "nsfw/my_lora.safetensors", "trigger": "my_trigger"}
#   ※ save_as に "face/" "nsfw/" "video/" "style/" を付けるとアプリ設定で自動カテゴリ分類されます。
CUSTOM_CHECKPOINTS = [
]
CUSTOM_LORAS = [
]

print(f"Drive:     {DRIVE_BASE} (USE_DRIVE={USE_DRIVE})")
print(f"ComfyUI:   {COMFY_DIR} (port {COMFY_PORT})")
print(f"AppAPI:    port {APP_SERVER_PORT} (LAUNCH_MODE={LAUNCH_MODE}, TUNNEL={TUNNEL_PROVIDER}, LLM_FREE_ONLY={LLM_FREE_ONLY})")
print(f"Outputs:   {OUTPUT_BASE}")
print(f"User Ckpt: {USER_CKPT_DIR} (+宣言 {len(CUSTOM_CHECKPOINTS)} 件)")
print(f"User LoRA: {USER_LORA_DIR} (+宣言 {len(CUSTOM_LORAS)} 件)")
print(f"quant={H3_IMG_QUANT} (effective={_EFFECTIVE_QUANT})  models={len(MODELS_H3_IMAGE)}  custom_nodes={len(CUSTOM_NODES)} + Manager")
print(f"flags: HERETIC={INSTALL_HERETIC_TE} STOCK={INSTALL_STOCK_TE} INT4_TE={INSTALL_INT4_TE} "
      f"LORA_FILTER={INSTALL_VIDEO_LORA_FILTER} PE={INSTALL_PROMPT_ENHANCER}")
'''
)


# ---------------------------------------------------------------------------
# 共通 起動セル（setup セル7 / usage セル3 で共有。アプリ API / ComfyUI UI 両対応）
# ---------------------------------------------------------------------------
SHARED_UI_LAUNCH = '''# === ComfyUI + アプリ互換 API サーバー起動 (GPU VRAM 自動判定) + トンネル ===
import hashlib, os, queue, re, shutil, signal, socket, subprocess, sys, threading, time, urllib.request

subprocess.run(["pkill", "-f", f"{COMFY_DIR}/main.py"], check=False)
subprocess.run(["pkill", "-f", "h3_image_app_server.py"], check=False)
for _tp in (COMFY_PORT, APP_SERVER_PORT):
    subprocess.run(["pkill", "-f", rf"cloudflared tunnel.*127\\.0\\.0\\.1:{_tp}"], check=False)
    subprocess.run(["pkill", "-f", rf"80:localhost:{_tp}.*nokey@localhost\\.run"], check=False)
time.sleep(1.5)
os.makedirs(OUTPUT_BASE, exist_ok=True)
os.makedirs(APP_DATA_DIR, exist_ok=True)
os.makedirs(USER_CKPT_DIR, exist_ok=True)
os.makedirs(USER_LORA_DIR, exist_ok=True)

# GPU VRAM 自動判定 (<22GB は --lowvram、それ以上は --reserve-vram 1.0)
_vram_args = ["--reserve-vram", "1.0"]
try:
    _gr = subprocess.run(["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
                         capture_output=True, text=True, timeout=10)
    if _gr.returncode == 0 and _gr.stdout.strip():
        _vram_gb = int(_gr.stdout.strip().splitlines()[0].strip()) // 1024
        if _vram_gb < 22:
            _vram_args = ["--lowvram"]
        print(f"[run] 検出 VRAM={_vram_gb}GB -> {' '.join(_vram_args)}")
except Exception as _ge:
    print(f"[run] GPU 判定スキップ: {_ge}")

_comfy_listen = "127.0.0.1" if LAUNCH_MODE == "app" else "0.0.0.0"
_args = [
    sys.executable, f"{COMFY_DIR}/main.py",
    "--listen", _comfy_listen, "--port", str(COMFY_PORT),
    "--enable-cors-header", "*",
    "--output-directory", OUTPUT_BASE,
] + _vram_args
print(f"[run] ComfyUI port={COMFY_PORT}  output={OUTPUT_BASE}  mode={LAUNCH_MODE}")
_logf = open(LOG_PATH, "w", encoding="utf-8", buffering=1)
comfy_proc = subprocess.Popen(
    _args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1,
    cwd=COMFY_DIR, start_new_session=True,
)

def _pump():
    for _line in comfy_proc.stdout:
        _logf.write(_line)
        print(f"[comfy] {_line.rstrip()}", flush=True)
    try:
        _logf.close()
    except Exception:
        pass

threading.Thread(target=_pump, daemon=True).start()

def _wait_port(port, proc=None, timeout=300):
    _s0 = time.time()
    while time.time() - _s0 < timeout:
        if proc is not None and proc.poll() is not None:
            print(f"Process exited early: {proc.returncode}")
            return False
        _s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            _ok = _s.connect_ex(("127.0.0.1", port)) == 0
        finally:
            _s.close()
        if _ok:
            print(f"Port {port} ready ({int(time.time()-_s0)}s)")
            return True
        time.sleep(0.5)
    return False

if not _wait_port(COMFY_PORT, comfy_proc):
    raise RuntimeError(f"ComfyUI が起動しませんでした。ログ: {LOG_PATH}")

# /object_info pre-warm
try:
    urllib.request.urlopen(f"http://127.0.0.1:{COMFY_PORT}/object_info", timeout=60).read()
    print("[run] /object_info pre-warm 完了")
except Exception as _e:
    print(f"[run] pre-warm skip: {_e}")

app_proc = None
_pair_fp = ""
_target_port = COMFY_PORT
_app_env = None
_app_args = None

def _launch_app_server():
    _applog = open(APP_LOG_PATH, "a", encoding="utf-8", buffering=1)
    _ap = subprocess.Popen(
        _app_args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1,
        env=_app_env, start_new_session=True,
    )
    def _pump_app():
        try:
            for _ln in _ap.stdout:
                _applog.write(_ln)
                print(f"[app-api] {_ln.rstrip()}", flush=True)
        finally:
            try:
                _ap.stdout.close()
            except Exception:
                pass
            try:
                _applog.close()
            except Exception:
                pass
    threading.Thread(target=_pump_app, daemon=True).start()
    return _ap

if LAUNCH_MODE == "app":
    if not os.path.isfile(APP_SERVER_PATH):
        raise RuntimeError(
            f"❌ アプリ API サーバーが見つかりません: {APP_SERVER_PATH}\\n"
            "   synbai_minimax_h3_image_setup.ipynb のセル5〜6 を再実行して bundle を更新してください。"
        )
    _app_env = dict(os.environ)
    for _sk in ("OPENROUTER_API_KEY", "XAI_API_KEY", "H3_APP_TOKEN", "GROK_MODEL"):
        _sv = _secret(_sk)
        if _sv:
            _app_env[_sk] = _sv
    _app_args = [
        sys.executable, APP_SERVER_PATH,
        "--host", "0.0.0.0", "--port", str(APP_SERVER_PORT),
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
        _app_args += ["--openrouter-model", OPENROUTER_MODEL]
    open(APP_LOG_PATH, "w", encoding="utf-8").close()
    app_proc = _launch_app_server()
    if not _wait_port(APP_SERVER_PORT, app_proc, timeout=60):
        raise RuntimeError(f"アプリ API サーバーが起動しませんでした。ログ: {APP_LOG_PATH}")
    # トークン本体は出さず、指紋のみ計算して pair.json URL を組み立てる
    _tok_val = (_app_env.get("H3_APP_TOKEN") or "").strip()
    if not _tok_val and os.path.isfile(os.path.join(APP_DATA_DIR, "token.txt")):
        _tok_val = open(os.path.join(APP_DATA_DIR, "token.txt"), encoding="utf-8").read().strip()
    _pair_fp = hashlib.sha256(_tok_val.encode("utf-8")).hexdigest()[:10] if _tok_val else ""
    _target_port = APP_SERVER_PORT
    print(f"[run] アプリ API 稼働確認 OK (port={APP_SERVER_PORT}, fp={_pair_fp}, LLM_FREE_ONLY={LLM_FREE_ONLY})")
    if not _app_env.get("OPENROUTER_API_KEY"):
        print("ℹ️ OPENROUTER_API_KEY 未設定: 会話チャットは直接投入モードで動作します（Colab Secrets 設定で無料 :free LLM 自動展開が有効化）。")

_ansi = re.compile(r"\\x1b\\[[0-9;]*[a-zA-Z]")

def _kill_proc(p):
    if p is None:
        return
    try:
        if p.poll() is None:
            try:
                os.killpg(os.getpgid(p.pid), signal.SIGTERM)
            except Exception:
                p.terminate()
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(os.getpgid(p.pid), signal.SIGKILL)
                except Exception:
                    p.kill()
                p.wait(timeout=5)
    except Exception:
        pass
    try:
        if p.stdout:
            p.stdout.close()
    except Exception:
        pass

def _ensure_cloudflared():
    if shutil.which("cloudflared") is not None:
        return True
    print("Installing cloudflared...")
    _r = subprocess.run(
        ["curl", "-fSL", "--max-time", "60", "--retry", "3",
         "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64",
         "-o", "/usr/local/bin/cloudflared"],
        check=False,
    )
    if _r.returncode == 0 and os.path.isfile("/usr/local/bin/cloudflared"):
        os.chmod("/usr/local/bin/cloudflared", 0o755)
        return True
    print("⚠️ cloudflared の取得に失敗しました。フォールバックへ切り替えます。")
    return False

def _open_one_tunnel(provider, timeout_s=60):
    _q = queue.Queue()
    if provider == "cloudflared":
        if not _ensure_cloudflared():
            return None, ""
        print(f"Opening cloudflared tunnel -> port {_target_port}...")
        _p = subprocess.Popen(
            ["cloudflared", "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{_target_port}"],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1,
            start_new_session=True,
        )
        # エラー文中の https://api.trycloudflare.com/tunnel を除外
        _url_re = re.compile(r"https://(?!api\\.)[a-z0-9-]+\\.trycloudflare\\.com")
    else:
        print(f"Opening localhost.run tunnel -> port {_target_port}...")
        _p = subprocess.Popen(
            ["ssh", "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
             "-o", "ConnectTimeout=15", "-o", "ServerAliveInterval=30", "-o", "ServerAliveCountMax=3",
             "-o", "ExitOnForwardFailure=yes",
             "-R", f"80:localhost:{_target_port}", "nokey@localhost.run"],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1,
            start_new_session=True,
        )
        _url_re = re.compile(r"https://[a-z0-9.-]+\\.lhr\\.life")

    def _pumptun():
        try:
            for _raw in _p.stdout:
                _q.put(_raw)
        except Exception:
            pass
    threading.Thread(target=_pumptun, daemon=True).start()

    _found = ""
    _deadline = time.time() + timeout_s
    while time.time() < _deadline:
        if _p.poll() is not None and _q.empty():
            break
        try:
            _line = _q.get(timeout=0.5)
        except queue.Empty:
            continue
        _text = _ansi.sub("", _line.rstrip())
        if not _text:
            continue
        if provider != "cloudflared" or "trycloudflare.com" in _text or "ERR" in _text:
            print(_text, flush=True)
        if provider == "cloudflared" and ("ERR" in _text or "/tunnel" in _text):
            continue
        _m = _url_re.search(_text)
        if _m:
            _found = _m.group(0)
            break
    if not _found:
        _kill_proc(_p)
        return None, ""
    # 残出力を読み捨てて PIPE 詰まりを防ぐ
    def _drain():
        while True:
            try:
                _q.get(timeout=2.0)
            except queue.Empty:
                if _p.poll() is not None:
                    break
    threading.Thread(target=_drain, daemon=True).start()
    return _p, _found

def _print_banner(url, provider, reconnected=False):
    _tag = "【自動再接続】" if reconnected else ""
    print("\\n" + "=" * 76)
    if LAUNCH_MODE == "app":
        print(f"📱 {_tag}Android アプリ ペアリング URL (1回限り / {provider}):")
        print(f"   {url}/dl/{_pair_fp}/pair.json")
        print("   手順: アプリ設定 →「Colab」→ 上の URL を貼付 →「ペアリング URL から取り込む」→「保存して使う」")
        print(f"   API ベース URL: {url}  (LLM_FREE_ONLY={LLM_FREE_ONLY})")
    else:
        print(f"ComfyUI URL ({provider}): {url}")
        print("Workflow -> Open -> synbai_minimax_h3_image_t2i.json / edit.json / video_lora_nsfw.json")
    print("=" * 76 + "\\n", flush=True)

_order = ["localhost.run", "cloudflared"] if TUNNEL_PROVIDER == "localhost.run" else ["cloudflared", "localhost.run"]

def _start_tunnel_with_fallback(reconnected=False):
    for _prov in _order:
        _p, _u = _open_one_tunnel(_prov)
        if _p is not None and _u:
            if reconnected and LAUNCH_MODE == "app":
                try:
                    _pf = os.path.join(APP_DATA_DIR, "pair_once")
                    _pt = _pf + ".tmp"
                    with open(_pt, "w", encoding="utf-8") as _fh:
                        _fh.write(str(time.time()))
                    os.replace(_pt, _pf)
                except OSError:
                    pass
            _print_banner(_u, _prov, reconnected=reconnected)
            return _p, _u, _prov
        print(f"⚠️ {_prov} で URL 取得できず → 次の方式へ自動切替...", flush=True)
    return None, "", ""

_tun, _url, _active_prov = _start_tunnel_with_fallback(reconnected=False)
_tun_started_at = time.time()
_tun_backoff = 5
if not _url:
    print("\\nWARNING: 初回トンネル取得に失敗しました。監視ループで自動再接続を試みます。")

print("稼働中。Stop まで実行継続します（Colab idle 切断防止・API/トンネル自動監視）。")
try:
    while comfy_proc.poll() is None:
        if LAUNCH_MODE == "app" and app_proc is not None and app_proc.poll() is not None:
            print(f"\\n⚠️ アプリ API サーバーが終了しました (rc={app_proc.returncode}) → 自動再起動中...", flush=True)
            time.sleep(2)
            app_proc = _launch_app_server()
            if _wait_port(APP_SERVER_PORT, app_proc, timeout=30):
                print("[run] アプリ API 自動再起動 OK", flush=True)
        if _tun is None or _tun.poll() is not None:
            if _tun is not None:
                _kill_proc(_tun)
                _tun = None
            if time.time() - _tun_started_at > 60:
                _tun_backoff = 5
            print(f"\\n⚠️ トンネル ({_active_prov or 'none'}) が切断されました → {_tun_backoff}s 後に自動再接続...", flush=True)
            time.sleep(_tun_backoff)
            _tun, _url, _active_prov = _start_tunnel_with_fallback(reconnected=True)
            _tun_started_at = time.time()
            _tun_backoff = min(60, _tun_backoff * 2) if _tun is None else 5
        time.sleep(5)
    print(f"ComfyUI が終了しました (rc={comfy_proc.returncode})")
except KeyboardInterrupt:
    print("Stopped (バックグラウンドプロセスは継続)。")
'''


def build_setup_notebook() -> dict:
    cells = []
    cells.append(_md("""# SYNBAI MiniMax-H3-Image — Colab 初回セットアップノート

**MiniMax-H3-Image**（33.1B 単一ストリーム DiT・ネイティブ 4MP〜16MP・6 steps 蒸留・最大 16 枚参照 Edit）を
Google Colab の **独立 ComfyUI `v0.45.0+`** に導入し、モデルキャッシュと `minimax_h3_image_bundle.tar.zst` を Google Drive に永続化する初回セットアップノートです。

> **2 回目以降の日常利用**: セットアップ完了後は **`synbai_minimax_h3_image.ipynb`** を開くだけで 3〜5 分で起動できます。

## GPU 別の推奨設定（セル 1）
| Colab GPU | VRAM | 推奨 `H3_IMG_QUANT` | Text Encoder 目安 |
|---|---:|---|---|
| **A100 / G4 (RTX PRO 6000)** | 40〜96 GB | **`"int8"`** (~21GB・既定) | `INSTALL_HERETIC_TE=True` |
| **L4** | 24 GB | **`"w4a8"`** (~12.5GB) | `INSTALL_HERETIC_TE=True` または `INSTALL_INT4_TE=True` |

## 主な特徴（NSFW フル装備）
1. **Prompt Enhancer（PE）は既定 OFF**（成人向けプロンプトの無害化・拒否の主因のため、英語プロンプトを直接投入）。
2. **Heretic TE / Stock TE 切替対応**: 既存の `MyDrive/synbai/minimax_h3/models_cache` に H3 動画用 TE があれば再 DL せず自動再利用します。
   - ※`ethanfel` Heretic TE (26.4GB) は Colab から実測 ~12MB/s（約 40 分）。Drive に保存すれば 2 回目以降は高速コピーのみ。急いで初回確認したいときは `INSTALL_HERETIC_TE=False, INSTALL_STOCK_TE=True`（Comfy-Org ~300MB/s・約 2 分）で先に疎通確認できます。
3. **`DeepNeuralNerd/H3-Video-LoRA-Loader-for-Image` 自動導入**: 既存の H3 動画 NSFW LoRA（`PinkFluffyBunny` 等）を音声分岐フィルタ経由で転用可能。セル 6 スモークが `/object_info` から実ノード名を検出して **`synbai_minimax_h3_image_video_lora_nsfw.json`** を自動生成し、bundle にも同梱します。
4. **独立環境 + TE/LoRA のみ共有**: 既存 H3 動画環境を触らず、`extra_model_paths.yaml` で `text_encoders` と `loras` のみを安全共有します（`diffusion_models` と `vae` は分離）。

## 実行手順
1. ランタイムを **A100** または **L4**（L4 は `H3_IMG_QUANT="w4a8"` 推奨）に設定。
2. **セル 1 → 2 → 3 → 4 → 5 → 6** を上から順に実行。
3. **セル 6（起動スモーク）** で `MiniMaxH3ImageConditioning` / `CLIPLoader(minimax)` PASS と `minimax_h3_image_bundle.tar.zst` 作成を確認。
4. そのまま動作確認したい場合は **セル 7** を実行し、表示される **`📱 Android アプリ ペアリング URL`（既定 `cloudflared`・自動再接続付き）** をアプリ（設定 → `Colab`）へ貼り付ける。

## ライセンス注意（MiniMax-H3-Image Community License）
- **除外地域**: 米国・EU・英国・韓国では使用・出力販売が禁止（**日本は利用可**）。
- **商用上限**: 年間収益 100 万米ドル未満。UI への `"MiniMax-H3-Image"` 表記必須。出力の他 AI 学習利用・脱検閲モデル/NSFW 派生 LoRA の再配布は禁止。
"""))

    cells.append(_code(SHARED_C1))

    c2 = (
        '''# === セル2: GPU・ディスク確認 + Drive マウント + 独立 ComfyUI (v0.45.0+) clone + extra_model_paths.yaml ===
import os, subprocess, sys, shutil, time

print("Checking GPU & /content disk...")
try:
    _r = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
                        capture_output=True, text=True, timeout=10)
    if _r.returncode == 0 and _r.stdout.strip():
        _name, _mem = [x.strip() for x in _r.stdout.strip().splitlines()[0].split(",")]
        _gb = int(_mem) // 1024
        print(f"  GPU: {_name} ({_gb} GB)")
        if _gb >= 35:
            print("  OK: A100/G4 級。自動判定で H3_IMG_QUANT='int8' (~21GB) が選ばれます。")
        elif _gb >= 22:
            print("  INFO: L4 (24GB) 級。自動判定で H3_IMG_QUANT='w4a8' (~12.5GB) が選ばれます。")
        else:
            print("  WARNING: VRAM 24GB 未満 (T4 等)。L4 以上への切替を強く推奨します。")
    else:
        print("  WARNING: GPU info not available")
except Exception as _e:
    print(f"  WARNING: GPU check failed: {_e}")

if os.path.exists("/content"):
    _du = shutil.disk_usage("/content")
    print(f"  /content 空き容量: {_du.free / (1024**3):.1f} GB / 全体 {_du.total / (1024**3):.1f} GB")
    if _du.free < 55 * (1024**3):
        print("  ⚠️ /content 空きが 55GB 未満です。H3_IMG_QUANT='w4a8' や INSTALL_INT4_TE=True の検討を推奨します。")

if USE_DRIVE:
'''
        + "\n".join("    " + ln for ln in COMPAT_DRIVE.splitlines())
        + '''
else:
    print("ℹ️ USE_DRIVE=False: Google Drive マウントをスキップし /content 完結で実行します。")

os.makedirs(MINIMAX_IMG_ROOT, exist_ok=True)
os.makedirs(OUTPUT_BASE, exist_ok=True)
os.makedirs(USER_LORA_DIR, exist_ok=True)
if USE_DRIVE:
    os.makedirs(DRIVE_BASE, exist_ok=True)

# 独立 ComfyUI clone / pull (v0.45.0+ が必要)
def _run2(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)

if not os.path.exists(f"{COMFY_DIR}/main.py"):
    print("Cloning ComfyUI (独立インスタンス)...")
    subprocess.run(["git", "clone", "https://github.com/comfyanonymous/ComfyUI.git", COMFY_DIR], check=True)
else:
    print("ComfyUI exists.")

if COMFYUI_COMMIT and COMFYUI_COMMIT != "HEAD":
    print(f"pin core -> {COMFYUI_COMMIT}")
    _run2(["git", "-C", COMFY_DIR, "fetch", "--depth=1", "origin", COMFYUI_COMMIT])
    _rc = _run2(["git", "-C", COMFY_DIR, "checkout", COMFYUI_COMMIT])
    print("  pinned" if _rc.returncode == 0 else f"  ⚠️ pin 失敗: {(_rc.stderr or _rc.stdout)[-160:]}")
else:
    print("core HEAD (最新を pull。MiniMax-H3-Image には v0.45.0+ が必要)...")
    _run2(["git", "-C", COMFY_DIR, "pull", "--ff-only"])

_ver = _run2(["git", "-C", COMFY_DIR, "describe", "--tags", "--always"]).stdout.strip()
print(f"ComfyUI version/commit: {_ver}")

# 既存 H3 動画側との TE / LoRA 共有 (extra_model_paths.yaml・ASCII-only・realpath 重複排除)
# ※ diffusion_models と vae は意図的に共有しない（動画モデル・動画 VAE の誤選択防止）
_yaml_path = f"{COMFY_DIR}/extra_model_paths.yaml"
_shared_blocks = []
_seen_real = set()
if SHARE_H3_MODELS:
    for _mdir in SHARED_H3_MODEL_DIRS:
        if not os.path.isdir(_mdir):
            continue
        _rp = os.path.realpath(_mdir)
        if _rp in _seen_real:
            continue
        _seen_real.add(_rp)
        _norm = _rp.rstrip("/") + "/"
        _idx = len(_shared_blocks)
        _shared_blocks.append(
            f"synbai_h3_shared_{_idx}:\\n"
            f"    base_path: {_norm}\\n"
            f"    is_default: false\\n"
            f"    text_encoders: text_encoders/\\n"
            f"    loras: loras/\\n"
        )
if _shared_blocks:
    with open(_yaml_path, "w", encoding="ascii") as _yf:
        _yf.write("# Auto-generated: share ONLY text_encoders and loras from H3 video\\n")
        _yf.write("\\n".join(_shared_blocks))
    print(f"✅ extra_model_paths.yaml 生成済み ({len(_shared_blocks)} 箇所の TE/LoRA を共有)")
else:
    if os.path.exists(_yaml_path):
        os.remove(_yaml_path)
    print("ℹ️ 既存 H3 動画 ComfyUI 未検出 → 独立 models/ を使用（Drive キャッシュ再利用はセル4で実施）")

print("\\nセル2 完了。セル3 でカスタムノード + 依存を導入します。")
'''
    )
    cells.append(_code(c2))

    c3 = '''# === セル3: カスタムノード clone + 依存 (torch 保護) + Blackwell CUDA ガード ===
import os, re, subprocess, sys
import importlib.metadata as _ilmeta

def _run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)

def _snap_torch():
    _s = {}
    for _p in ("torch", "torchvision", "torchaudio"):
        try:
            _s[_p] = _ilmeta.version(_p)
        except Exception:
            pass
    return _s

def _filter_torch_req(req_path):
    try:
        with open(req_path, encoding="utf-8") as _f:
            _lines = _f.readlines()
    except Exception:
        return req_path
    _keep, _drop = [], False
    for _ln in _lines:
        _name = re.split(r"[<>=!~ \\[\\];]", _ln.strip(), 1)[0].lower()
        if _name in ("torch", "torchvision", "torchaudio"):
            _drop = True
            continue
        _keep.append(_ln)
    if not _drop:
        return req_path
    _tmp = req_path + ".notorch"
    with open(_tmp, "w", encoding="utf-8") as _f:
        _f.writelines(_keep)
    return _tmp

def _pip_req(req_path):
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-r", _filter_torch_req(req_path),
                    "--break-system-packages"], check=False)

_torch_snap = _snap_torch()
print(f"torch snapshot: {_torch_snap}")
print("Installing ComfyUI requirements (torch 除外)...")
_pip_req(f"{COMFY_DIR}/requirements.txt")

# ComfyUI-Manager
_mgr = f"{COMFY_DIR}/custom_nodes/ComfyUI-Manager"
if not os.path.exists(_mgr):
    print("Cloning ComfyUI-Manager...")
    _run(["git", "clone", "--depth=1", "https://github.com/ltdrdata/ComfyUI-Manager.git", _mgr])
    if os.path.exists(f"{_mgr}/requirements.txt"):
        _pip_req(f"{_mgr}/requirements.txt")

# カスタムノード clone ループ (H3-Video-LoRA-Loader-for-Image 等)
_cn_dir = f"{COMFY_DIR}/custom_nodes"
os.makedirs(_cn_dir, exist_ok=True)
_results = []
for _name, _url in CUSTOM_NODES:
    _dst = f"{_cn_dir}/{_name}"
    _note = ""
    _clone_ok = True
    if not os.path.exists(_dst):
        print(f"\\n[clone] {_name} ...")
        _r = _run(["git", "clone", "--depth=1", _url, _dst])
        _clone_ok = (_r.returncode == 0)
        if not _clone_ok:
            _note = (_r.stderr or _r.stdout)[-200:]
    else:
        print(f"\\n[skip-clone] {_name} (exists)")
        _run(["git", "-C", _dst, "pull", "--ff-only"])
    _req = f"{_dst}/requirements.txt"
    if _clone_ok and os.path.exists(_req):
        print(f"[reqs] {_name} ...", end=" ", flush=True)
        _pip_req(_req)
        print("done")
    _results.append((_name, _clone_ok, _note))

# Android アプリ互換 API サーバー依存の不足補完 (torch 非接触)
_app_deps = [p for p, m in (
    ("fastapi", "fastapi"), ("uvicorn", "uvicorn"), ("python-multipart", "multipart"),
    ("websockets", "websockets"), ("pillow", "PIL"), ("requests", "requests"),
) if _run([sys.executable, "-c", f"import {m}"]).returncode != 0]
if _app_deps:
    print(f"Installing app-api deps: {_app_deps}")
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", *_app_deps, "--break-system-packages"], check=False)

# torch CUDA 保護・復元
print("\\n[torch-guard] torch.cuda.is_available() 検査...")
_chk = _run([sys.executable, "-c", "import torch; print(torch.cuda.is_available())"])
if _chk.stdout.strip() != "True":
    print("  ⚠️ CUDA 無効化を検知 → snapshot へ復元")
    if _torch_snap:
        _pkgs = [f"{_k}=={_v}" for _k, _v in _torch_snap.items()]
        _run([sys.executable, "-m", "pip", "install", "--break-system-packages",
              "--force-reinstall", "--no-deps"] + _pkgs)
        _chk2 = _run([sys.executable, "-c", "import torch; print(torch.cuda.is_available())"])
        print(f"  復元後 cuda.is_available()={_chk2.stdout.strip()}")
else:
    print("  OK: CUDA 有効")

# Blackwell (sm_120 / G4 RTX PRO 6000 等) 実カーネル検査
_bw = _run([sys.executable, "-c", "import torch; x=torch.randn(4,4,device='cuda'); (x@x).sum().item()"])
if _bw.returncode != 0 and "no kernel image" in (_bw.stderr or ""):
    print("⚠️ Blackwell/sm_120 カーネル未対応 → torch cu128 へアップグレード...")
    _run([sys.executable, "-m", "pip", "install", "-q", "--no-cache-dir", "--upgrade",
          "torch", "torchvision", "torchaudio",
          "--index-url", "https://download.pytorch.org/whl/cu128", "--break-system-packages"])
    _bw2 = _run([sys.executable, "-c", "import torch; x=torch.randn(4,4,device='cuda'); print(torch.__version__)"])
    print("  torch:", (_bw2.stdout.strip() + " matmul OK") if _bw2.returncode == 0 else "NG")
elif _bw.returncode == 0:
    print("torch CUDA カーネル OK")

print("\\n" + "=" * 56)
print("カスタムノード サマリ")
print("=" * 56)
for _name, _c, _note in _results:
    print(f"  {'OK  ' if _c else 'FAIL'}  {_name}" + (f" ({_note[:100]})" if _note else ""))
print("\\nセル3 完了。セル4 でモデルを取得します。")
'''
    cells.append(_code(c3))

    c4 = '''# === セル4: モデル事前 DL (ファイル出力 watchdog + 既存 H3 キャッシュ再利用 + presence 確認) ===
import os, shutil, subprocess, sys, time

try:
    from huggingface_hub import hf_hub_download
except Exception:
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "huggingface_hub", "--break-system-packages"], check=True)
    from huggingface_hub import hf_hub_download

_models_root = f"{COMFY_DIR}/models"
os.makedirs(MODELS_CACHE, exist_ok=True)

def _link_or_copy(src, dst):
    # Colab: Drive FUSE 経由の symlink は推論が 3-5 倍遅くなるためローカル SSD へ原子コピー（hardlink -> .part -> replace）。
    # RunPod: MooseFS 二重課金回避のため symlink。
    _src_sz = os.path.getsize(src)
    if os.path.exists(dst) and not os.path.islink(dst) and os.path.getsize(dst) == _src_sz:
        return
    if os.path.islink(dst):
        os.remove(dst)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if not IS_COLAB:
        try:
            os.symlink(src, dst)
            return
        except OSError:
            pass
    try:
        os.link(src, dst)
        return
    except OSError:
        pass
    _part = dst + ".part"
    try:
        shutil.copy2(src, _part)
        if os.path.getsize(_part) != _src_sz:
            raise OSError(f"copy size mismatch: {_part}")
        os.replace(_part, dst)
    finally:
        if os.path.exists(_part):
            try:
                os.remove(_part)
            except OSError:
                pass

def _reuse_lookup(basename):
    for _d in REUSE_CACHE_DIRS:
        if os.path.isdir(_d):
            for _root, _dirs, _files in os.walk(_d):
                if basename in _files and os.path.getsize(os.path.join(_root, basename)) > 0:
                    return os.path.join(_root, basename)
    return None

def _dirsize(d):
    _t = 0
    for _r, _, _fs in os.walk(d):
        for _f in _fs:
            try:
                _t += os.path.getsize(os.path.join(_r, _f))
            except OSError:
                pass
    return _t

def _hf_download_watchdog(repo_id, filename, local_dir, token, tries=6, stall_s=240):
    # stdout をログファイル直書きにして PIPE 64KB 詰まりによるデッドロックを構造的に防ぐ。
    _env = dict(os.environ)
    if token:
        _env["HF_TOKEN"] = token
    _env["HF_XET_HIGH_PERFORMANCE"] = "1"
    _env["HF_XET_CACHE"] = os.path.join(local_dir, ".xet_cache")
    _code = (
        "import os,sys;from huggingface_hub import hf_hub_download;"
        "p=hf_hub_download(repo_id=sys.argv[1],filename=sys.argv[2],local_dir=sys.argv[3],"
        "token=(os.environ.get('HF_TOKEN') or None));print('DLPATH='+p,flush=True)"
    )
    _log_path = os.path.join(local_dir, ".watchdog.log")
    for _attempt in range(1, tries + 1):
        with open(_log_path, "w", encoding="utf-8", errors="replace") as _lf:
            _p = subprocess.Popen([sys.executable, "-c", _code, repo_id, filename, local_dir],
                                  env=_env, stdout=_lf, stderr=subprocess.STDOUT)
            _last = _dirsize(local_dir)
            _last_t = time.time()
            try:
                while True:
                    _rc = _p.poll()
                    if _rc is not None:
                        break
                    time.sleep(5)
                    _cur = _dirsize(local_dir)
                    if _cur > _last + 1_000_000:
                        _last = _cur
                        _last_t = time.time()
                    elif time.time() - _last_t > stall_s:
                        print(f"     [watchdog] attempt {_attempt} STALLED {stall_s}s ({_cur//1048576}MB) -> kill+retry")
                        break
            finally:
                if _p.poll() is None:
                    try:
                        _p.kill()
                    except Exception:
                        pass
                try:
                    _p.wait(timeout=15)
                except Exception:
                    pass
        _path = None
        try:
            with open(_log_path, encoding="utf-8", errors="replace") as _rf:
                for _ln in _rf:
                    if _ln.startswith("DLPATH="):
                        _path = _ln[7:].strip()
        except OSError:
            pass
        if _p.returncode == 0 and _path and os.path.exists(_path):
            return _path
        print(f"     [watchdog] attempt {_attempt} exited rc={_p.returncode}; retry")
        time.sleep(4)
    raise RuntimeError(f"download failed after {tries} attempts: {repo_id}::{filename}")

def _fetch(entry):
    dest_rel = entry["dest"]
    dest_abs = os.path.join(_models_root, dest_rel)
    cache_abs = os.path.join(MODELS_CACHE, dest_rel)
    os.makedirs(os.path.dirname(dest_abs), exist_ok=True)
    os.makedirs(os.path.dirname(cache_abs), exist_ok=True)

    if os.path.exists(dest_abs) and os.path.getsize(dest_abs) > 0:
        print(f"  [skip]  {dest_rel}")
        return True
    if os.path.exists(cache_abs) and os.path.getsize(cache_abs) > 0:
        print(f"  [cache] {dest_rel}")
        _link_or_copy(cache_abs, dest_abs)
        return True

    _reuse = _reuse_lookup(os.path.basename(entry["repo_file"]))
    if _reuse:
        print(f"  [reuse] {dest_rel} <- {_reuse}")
        _link_or_copy(_reuse, dest_abs)
        return True

    print(f"  [dl]    {entry['repo_id']} :: {entry['repo_file']}")
    # ステージングは /content 配下のファイル別フォルダに置き、Drive FUSE への分割書込遅延と他ファイル巻き込みを防ぐ
    _stage = os.path.join(MINIMAX_IMG_ROOT, ".hf_stage", os.path.basename(dest_rel).replace(".", "_"))
    os.makedirs(_stage, exist_ok=True)
    _tok = (globals().get("_secret", lambda *a, **k: "")("HF_TOKEN") or os.environ.get("HF_TOKEN") or None)
    try:
        _dl = _hf_download_watchdog(entry["repo_id"], entry["repo_file"], _stage, _tok)
        # まず同一 FS のローカル SSD (dest_abs) へ即時移動し、無駄な Drive FUSE 再読込を防ぐ
        if os.path.islink(dest_abs):
            os.remove(dest_abs)
        try:
            os.replace(_dl, dest_abs)
        except OSError:
            _link_or_copy(_dl, dest_abs)
            try:
                os.remove(_dl)
            except OSError:
                pass
        # その後ローカル SSD から Drive キャッシュへ原子コピーで永続化
        if os.path.realpath(dest_abs) != os.path.realpath(cache_abs):
            _part = cache_abs + ".part"
            try:
                shutil.copy2(dest_abs, _part)
                os.replace(_part, cache_abs)
            finally:
                if os.path.exists(_part):
                    try:
                        os.remove(_part)
                    except OSError:
                        pass
        return True
    except Exception as _e:
        print(f"     ✗ FAIL: {str(_e)[:200]}")
        return False

print("=" * 56)
print(f"モデル DL ({len(MODELS_H3_IMAGE)} 件)")
print("=" * 56)
_ng_req, _ng_opt = [], []
for _e in MODELS_H3_IMAGE:
    if not _fetch(_e):
        if _e.get("optional"):
            _ng_opt.append(_e["dest"])
        else:
            _ng_req.append(_e["dest"])

# カスタム チェックポイント / LoRA の宣言的 DL + Drive フォルダ再帰同期
def _dl_custom_entries(entries, user_root, comfy_subdir):
    if not entries:
        return
    os.makedirs(user_root, exist_ok=True)
    _tok = (globals().get("_secret", lambda *a, **k: "")("HF_TOKEN") or os.environ.get("HF_TOKEN") or None)
    _civ = (globals().get("_secret", lambda *a, **k: "")("CIVITAI_API_KEY") or os.environ.get("CIVITAI_API_KEY") or "")
    for _ce in entries:
        _save_as = str(_ce.get("save_as") or os.path.basename(_ce.get("repo_file") or "") or "").strip().lstrip("/")
        if not _save_as:
            print(f"  ⚠️ save_as 未指定のためスキップ: {_ce}")
            continue
        _drive_dst = os.path.join(user_root, _save_as)
        os.makedirs(os.path.dirname(_drive_dst), exist_ok=True)
        if not (os.path.exists(_drive_dst) and os.path.getsize(_drive_dst) > 0):
            try:
                if _ce.get("repo_id") and _ce.get("repo_file"):
                    print(f"  [custom-hf] {_ce['repo_id']} :: {_ce['repo_file']} -> {_save_as}")
                    _st = os.path.join(MINIMAX_IMG_ROOT, ".hf_stage", "custom_" + os.path.basename(_save_as).replace(".", "_"))
                    os.makedirs(_st, exist_ok=True)
                    _dl = _hf_download_watchdog(_ce["repo_id"], _ce["repo_file"], _st, _tok)
                    _part = _drive_dst + ".part"
                    shutil.copy2(_dl, _part)
                    os.replace(_part, _drive_dst)
                    try:
                        os.remove(_dl)
                    except OSError:
                        pass
                elif _ce.get("url"):
                    _u = str(_ce["url"])
                    if "civitai.com" in _u and _civ and "token=" not in _u:
                        _u += ("&" if "?" in _u else "?") + f"token={_civ}"
                    print(f"  [custom-url] {_save_as}")
                    _part = _drive_dst + ".part"
                    subprocess.run(["curl", "-fL", "--retry", "3", "-o", _part, _u], check=True)
                    os.replace(_part, _drive_dst)
                print(f"     ✅ 保存: {_drive_dst} ({os.path.getsize(_drive_dst)/(1024**2):.1f} MB)")
            except Exception as _ex:
                print(f"     ⚠️ カスタム DL 失敗 ({_save_as}): {str(_ex)[:200]}")
        _trig = str(_ce.get("trigger") or "").strip()
        if _trig and comfy_subdir == "loras":
            _tp = os.path.splitext(_drive_dst)[0] + ".txt"
            with open(_tp, "w", encoding="utf-8") as _tf:
                _tf.write(_trig + "\\n")

def _sync_user_dir(user_root, comfy_subdir, exts):
    os.makedirs(user_root, exist_ok=True)
    _found = []
    for _dp, _, _fns in os.walk(user_root):
        for _fn in sorted(_fns):
            if not any(_fn.lower().endswith(e) for e in exts):
                continue
            _src = os.path.join(_dp, _fn)
            if os.path.getsize(_src) <= 0:
                continue
            _rel = os.path.relpath(_src, user_root)
            _link_or_copy(_src, os.path.join(_models_root, comfy_subdir, _rel))
            if _fn.lower().endswith(".safetensors"):
                _found.append(_rel.replace("\\\\", "/"))
    return _found

_dl_custom_entries(CUSTOM_CHECKPOINTS, USER_CKPT_DIR, "diffusion_models")
_dl_custom_entries(CUSTOM_LORAS, USER_LORA_DIR, "loras")
_uckpts = _sync_user_dir(USER_CKPT_DIR, "diffusion_models", (".safetensors",))
_uloras = _sync_user_dir(USER_LORA_DIR, "loras", (".safetensors", ".txt", ".json"))
if _uckpts:
    print(f"  [user-ckpts] {len(_uckpts)} 件を diffusion_models/ へ配置: {_uckpts}")
if _uloras:
    print(f"  [user-loras] {len(_uloras)} 件を loras/ へ配置: {_uloras}")

print("\\n" + "=" * 56)
print("presence チェック")
print("=" * 56)
for _e in MODELS_H3_IMAGE:
    _abs = os.path.join(_models_root, _e["dest"])
    if os.path.exists(_abs) and os.path.getsize(_abs) > 0:
        print(f"  OK   {_e['dest']}  ({os.path.getsize(_abs)/(1024**3):.2f} GB)")
    else:
        _tag = "OPT-MISS" if _e.get("optional") else "MISS"
        print(f"  {_tag:8s} {_e['dest']}")

if _ng_opt:
    print(f"\\nℹ️ 任意モデル未取得 ({len(_ng_opt)} 件・非致命): {_ng_opt}")
if _ng_req:
    raise RuntimeError(f"❌ 必須モデル DL 失敗 ({len(_ng_req)} 件): {_ng_req}。セル4 を再実行してください。")
print("\\n✅ 必須モデル配置完了。セル5 でワークフローを配置します。")

if USE_DRIVE and not IS_COLAB and DRIVE_KIND == "mydrive":
    _rr = _secret("RCLONE_REMOTE") or os.environ.get("RCLONE_REMOTE", "gdrive")
    _rel = DRIVE_BASE.replace("/content/drive/MyDrive/", "")
    print(f"\\n☁️  RunPod: models_cache を rclone push ({_rr}:{_rel}/models_cache)...")
    _push = subprocess.run(["rclone", "copy", MODELS_CACHE, f"{_rr}:{_rel}/models_cache",
                            "--ignore-existing", "--transfers", "4"], capture_output=True, text=True)
    print("   ✅ push 完了" if _push.returncode == 0 else f"   ⚠️ push 失敗: {(_push.stderr or _push.stdout)[-240:]}")
'''
    cells.append(_code(c4))

    c5 = (
        '''# === セル5: ワークフロー + Android アプリ互換 API サーバー配置 ===
import json, os, urllib.request

_wfdir = f"{COMFY_DIR}/user/default/workflows"
os.makedirs(_wfdir, exist_ok=True)

SYNBAI_H3_IMAGE_T2I_WF = '''
        + repr(WF_T2I_COMPACT)
        + '''
SYNBAI_H3_IMAGE_EDIT_WF = '''
        + repr(WF_EDIT_COMPACT)
        + '''
SYNBAI_H3_IMAGE_APP_SERVER_PY = '''
        + repr(APP_SERVER_TEXT)
        + '''

# 実際に配置済みの DiT / TE ファイルへ WF JSON の Node 1 / Node 2 を自動同期（L4=w4a8・Stock TE 対応）
def _pick_first_model(subdir, prefer_tokens=()):
    _d = f"{COMFY_DIR}/models/{subdir}"
    if not os.path.isdir(_d):
        return None
    _cands = []
    for _r, _, _fs in os.walk(_d):
        for _fn in sorted(_fs):
            if _fn.lower().endswith(".safetensors"):
                _cands.append(os.path.relpath(os.path.join(_r, _fn), _d).replace("\\\\", "/"))
    if not _cands:
        return None
    for _tok in prefer_tokens:
        for _c in _cands:
            if _tok in _c.lower():
                return _c
    return _cands[0]

_pref_dit = ("w4a8", "int8") if globals().get("_EFFECTIVE_QUANT") == "w4a8" else ("int8", "w4a8")
_actual_dit = _pick_first_model("diffusion_models", _pref_dit)
_actual_te = _pick_first_model("text_encoders", ("heretic", "minimax", "int4"))

for _fname, _raw in [
    ("synbai_minimax_h3_image_t2i.json", SYNBAI_H3_IMAGE_T2I_WF),
    ("synbai_minimax_h3_image_edit.json", SYNBAI_H3_IMAGE_EDIT_WF),
]:
    _out = f"{_wfdir}/{_fname}"
    try:
        _parsed = json.loads(_raw)
        for _nd in _parsed.get("nodes", []):
            if _nd.get("type") == "UNETLoader" and _actual_dit and _nd.get("widgets_values"):
                _nd["widgets_values"][0] = _actual_dit
            elif _nd.get("type") == "CLIPLoader" and _actual_te and _nd.get("widgets_values"):
                _nd["widgets_values"][0] = _actual_te
        with open(_out, "w", encoding="utf-8") as _f:
            json.dump(_parsed, _f, ensure_ascii=False, indent=2)
        print(f"  OK   {_fname} (nodes={len(_parsed.get('nodes', []))}, links={len(_parsed.get('links', []))}, dit={_actual_dit or 'default'})")
    except Exception as _e:
        print(f"  ⚠️ {_fname} の書き出しに失敗しました: {_e}")

os.makedirs(os.path.dirname(APP_SERVER_PATH), exist_ok=True)
with open(APP_SERVER_PATH, "w", encoding="utf-8", newline="\\n") as _sf:
    _sf.write(SYNBAI_H3_IMAGE_APP_SERVER_PY)
print(f"  OK   h3_image_app_server.py ({len(SYNBAI_H3_IMAGE_APP_SERVER_PY)} bytes -> {APP_SERVER_PATH})")

print("\\n[wf] Comfy-Org 公式 MiniMax-H3-Image テンプレを DL (UI 参照用・失敗は非致命)...")
for _remote, _localname in OFFICIAL_WORKFLOWS:
    _url = H3_IMG_WF_BASE + _remote
    _out = f"{_wfdir}/{_localname}"
    if os.path.exists(_out) and os.path.getsize(_out) > 0:
        print(f"  [skip] {_localname}")
        continue
    try:
        with urllib.request.urlopen(_url, timeout=20) as _resp:
            _data = _resp.read()
        with open(_out, "wb") as _of:
            _of.write(_data)
        print(f"  OK   {_localname} ({os.path.getsize(_out)//1024} KB)")
    except Exception as _e:
        print(f"  FAIL {_localname} (UI の Templates からも開けます): {str(_e)[:140]}")

print("\\nセル5 完了。セル6 で起動スモーク → 必須ノード検証 & bundle 作成を実行します。")
'''
    )
    cells.append(_code(c5))

    c6 = '''# === セル6: 起動スモーク (/object_info 検証 + 動画LoRA WF自動生成) + Colab bundle 作成 ===
import copy, json as _json, os as _os6, signal as _sig, socket, subprocess, sys, threading, time, urllib.request

SMOKE_LOG = "/content/comfyui_minimax_h3_image_smoke.log"
subprocess.run(["pkill", "-f", f"{COMFY_DIR}/main.py"], check=False)
time.sleep(1.5)

_logf = open(SMOKE_LOG, "w", encoding="utf-8", buffering=1)
_args = [sys.executable, f"{COMFY_DIR}/main.py", "--listen", "127.0.0.1", "--port", str(COMFY_PORT)]
_p = subprocess.Popen(_args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1,
                      cwd=COMFY_DIR, start_new_session=True)

def _pump():
    for _l in _p.stdout:
        _logf.write(_l)
    try:
        _logf.close()
    except Exception:
        pass

threading.Thread(target=_pump, daemon=True).start()

def _wait_port(port, timeout=600):
    _s0 = time.time()
    while time.time() - _s0 < timeout:
        if _p.poll() is not None:
            print(f"ComfyUI が早期終了 (exit={_p.returncode})。ログ: {SMOKE_LOG}")
            return False
        _s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            _ok = _s.connect_ex(("127.0.0.1", port)) == 0
        finally:
            _s.close()
        if _ok:
            print(f"Port {port} ready ({int(time.time()-_s0)}s)")
            return True
        time.sleep(1.0)
    return False

def _extract_combo_options(input_spec):
    if not isinstance(input_spec, list) or not input_spec:
        return None
    _first = input_spec[0]
    if isinstance(_first, list):
        return _first
    if _first == "COMBO":
        _meta = input_spec[1] if len(input_spec) > 1 and isinstance(input_spec[1], dict) else {}
        _opts = _meta.get("options")
        return _opts if isinstance(_opts, list) else []
    return None

def _check_clip_minimax_support(oi):
    _req = (oi.get("CLIPLoader") or {}).get("input", {}).get("required", {})
    _opts = _extract_combo_options(_req.get("type"))
    return isinstance(_opts, list) and ("minimax" in _opts)

def _detect_video_lora_loader(oi):
    for _cls, _spec in oi.items():
        _hay = " ".join([
            _cls.lower(),
            str(_spec.get("display_name", "")).lower(),
            str(_spec.get("category", "")).lower(),
        ])
        if "lora" not in _hay or ("h3" not in _hay and "minimax" not in _hay):
            continue
        _outs = [str(t).upper() for t in (_spec.get("output") or [])]
        if not _outs or _outs[0] != "MODEL":
            continue
        _req = (_spec.get("input") or {}).get("required") or {}
        if "model" not in _req:
            continue
        _bad_link = any(
            _k != "model" and isinstance(_v, list) and _v and isinstance(_v[0], str)
            and _v[0].upper() in ("CLIP", "VAE", "IMAGE", "CONDITIONING", "LATENT")
            for _k, _v in _req.items()
        )
        if _bad_link:
            continue
        return _cls, _spec
    return None

def _widget_default_for_spec(spec):
    _opts = _extract_combo_options(spec)
    if _opts is not None:
        return True, (_opts[0] if _opts else "PinkFluffyBunny_MiniMax_H3_fl2v.safetensors")
    if not isinstance(spec, list) or not spec or not isinstance(spec[0], str):
        return False, None
    _kind = spec[0]
    _meta = spec[1] if len(spec) > 1 and isinstance(spec[1], dict) else {}
    if _kind == "FLOAT":
        return True, _meta.get("default", 0.5)
    if _kind == "INT":
        return True, _meta.get("default", 0)
    if _kind == "BOOLEAN":
        return True, _meta.get("default", True)
    if _kind == "STRING":
        return True, _meta.get("default", "")
    return False, None

def _build_video_lora_wf(base_wf, cls_name, spec):
    _inp = spec.get("input") or {}
    _req = _inp.get("required") or {}
    _opt = _inp.get("optional") or {}
    if "model" not in _req:
        return None
    _widgets = []
    for _k, _v in _req.items():
        if _k == "model":
            continue
        _ok, _val = _widget_default_for_spec(_v)
        if not _ok:
            return None
        _widgets.append(_val)
    for _k, _v in _opt.items():
        _ok, _val = _widget_default_for_spec(_v)
        if _ok:
            _widgets.append(_val)
    _wf = copy.deepcopy(base_wf)
    for _n in _wf.get("nodes", []):
        if _n.get("id") == 4:
            _n["type"] = cls_name
            _n["mode"] = 0
            _n["title"] = f"{cls_name} (H3動画 NSFW LoRA 転用・strength 0.3-0.5 推奨)"
            _n["properties"] = {"Node name for S&R": cls_name}
            _n["widgets_values"] = _widgets
            return _wf
    return None

_ok_started = _wait_port(COMFY_PORT)
_result = "FAIL"
if _ok_started:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{COMFY_PORT}/object_info", timeout=180) as _r:
            _oi = _json.load(_r)
        _need = [
            "MiniMaxH3ImageConditioning", "UNETLoader", "CLIPLoader", "VAELoader",
            "LoraLoaderModelOnly", "RandomNoise", "SamplerLCM", "BasicScheduler",
            "BasicGuider", "SamplerCustomAdvanced", "VAEDecode", "SaveImage",
        ]
        _miss = [n for n in _need if n not in _oi]
        print("\\n=== 起動スモーク結果 ===")
        for _n in _need:
            print(f"  {'OK  ' if _n in _oi else 'MISS'}  {_n}")
        _has_mm = _check_clip_minimax_support(_oi)
        print(f"  {'OK  ' if _has_mm else 'MISS'}  CLIPLoader(type='minimax')")

        if _miss or not _has_mm:
            print(f"\\n❌ 必須ノードまたは CLIPLoader(minimax) が欠落: {_miss}")
            print("   → ComfyUI v0.45.0+ (PR #17655/#17661) が必要です。COMFYUI_COMMIT='HEAD' で再取得してください。")
        else:
            _result = "PASS"
            _found = _detect_video_lora_loader(_oi)
            if _found:
                _lcls, _lspec = _found
                print(f"  OK    H3動画 LoRA フィルタノード検出: {_lcls}")
                _t2i_p = f"{COMFY_DIR}/user/default/workflows/synbai_minimax_h3_image_t2i.json"
                if _os6.path.isfile(_t2i_p):
                    with open(_t2i_p, encoding="utf-8") as _f:
                        _gen = _build_video_lora_wf(_json.load(_f), _lcls, _lspec)
                    if _gen:
                        _out_v = f"{COMFY_DIR}/user/default/workflows/synbai_minimax_h3_image_video_lora_nsfw.json"
                        with open(_out_v, "w", encoding="utf-8") as _f:
                            _json.dump(_gen, _f, ensure_ascii=False, indent=2)
                        print(f"  OK    動画 LoRA 転用 WF を自動生成: {_out_v}")
            else:
                print("  INFO  H3動画 LoRA フィルタノード未検出（T2I/Edit WF のみ利用可）")
            print("\\n✅ PASS: MiniMax-H3-Image 必須ノード登録確認完了。")
    except Exception as _e:
        print(f"⚠️ /object_info 取得失敗: {str(_e)[:200]} (ログ: {SMOKE_LOG})")
else:
    print("❌ ComfyUI が起動しませんでした。ログを確認:", SMOKE_LOG)

if _p.poll() is None:
    try:
        _os6.killpg(_os6.getpgid(_p.pid), _sig.SIGTERM)
    except Exception:
        try:
            _p.terminate()
        except Exception:
            pass
    try:
        _p.wait(timeout=15)
    except subprocess.TimeoutExpired:
        try:
            _os6.killpg(_os6.getpgid(_p.pid), _sig.SIGKILL)
        except Exception:
            _p.kill()
        _p.wait(timeout=10)
print(f"\\n起動スモーク: {_result} (スモーク用プロセス終了)")

if IS_COLAB and USE_DRIVE:
    if _result != "PASS":
        print("Colab: スモーク未 PASS のため bundle 作成スキップ")
    else:
        import shutil as _sh_b
        if _sh_b.which("zstd") is None:
            if subprocess.run(["apt-get", "install", "-y", "-q", "zstd"], check=False).returncode != 0:
                subprocess.run(["apt-get", "-qq", "update"], check=False)
                subprocess.run(["apt-get", "install", "-y", "-q", "zstd"], check=False)
        _os6.makedirs(_os6.path.dirname(BUNDLE_PATH), exist_ok=True)
        print(f"bundle 作成中: {BUNDLE_PATH}")
        _tar_items = ["ComfyUI"]
        if _os6.path.isdir(f"{MINIMAX_IMG_ROOT}/app_server"):
            _tar_items.append("app_server")
        _tmp_bundle = f"{MINIMAX_IMG_ROOT}/.tmp_{BUNDLE_NAME}"
        _tar_b = subprocess.run([
            "tar",
            "--exclude=ComfyUI/models",
            "--exclude=ComfyUI/output",
            "--exclude=ComfyUI/input",
            "--exclude=ComfyUI/temp",
            "--exclude=.git",
            "--exclude=__pycache__",
            "-I", "zstd -T0 -10",
            "-cf", _tmp_bundle,
            "-C", MINIMAX_IMG_ROOT, *_tar_items,
        ], capture_output=True, text=True)
        if _tar_b.returncode == 0 and _os6.path.exists(_tmp_bundle):
            _bpart = BUNDLE_PATH + ".part"
            try:
                _sh_b.copy2(_tmp_bundle, _bpart)
                _os6.replace(_bpart, BUNDLE_PATH)
            finally:
                for _clean in (_tmp_bundle, _bpart):
                    if _os6.path.exists(_clean):
                        try:
                            _os6.remove(_clean)
                        except OSError:
                            pass
            print(f"✅ bundle 作成完了: {BUNDLE_PATH} ({_os6.path.getsize(BUNDLE_PATH)/(1024**3):.2f} GB)")
            print("   → 次回以降は synbai_minimax_h3_image.ipynb を開くだけで 3〜5 分で起動できます。")
        else:
            if _os6.path.exists(_tmp_bundle):
                try:
                    _os6.remove(_tmp_bundle)
                except OSError:
                    pass
            print(f"⚠️ bundle 作成失敗: {(_tar_b.stderr or _tar_b.stdout)[-240:]}")
elif not USE_DRIVE:
    print("ℹ️ USE_DRIVE=False のため bundle 作成スキップ（セル7 でそのまま UI 起動できます）。")
else:
    if _os6.path.exists(f"{COMFY_DIR}/main.py"):
        print(f"RunPod: volume 永続のため bundle 不要。ComfyUI 実体 OK: {COMFY_DIR}")
    else:
        raise RuntimeError(f"ComfyUI が {COMFY_DIR} に見つかりません。セル2〜3 を再実行してください。")
'''
    cells.append(_code(c6))
    cells.append(_code("# === セル7: 初回動作確認用 UI 起動 ===\n" + SHARED_UI_LAUNCH))

    return {
        "cells": cells,
        "metadata": {"language_info": {"name": "python"}},
        "nbformat": 4,
        "nbformat_minor": 5,
    }


def build_usage_notebook() -> dict:
    cells = []
    cells.append(_md("""# SYNBAI MiniMax-H3-Image — Colab 毎セッション起動ノート

> **初回または構成変更時**: 先に `synbai_minimax_h3_image_setup.ipynb` のセル 1〜6 を実行して、
> Google Drive に `minimax_h3_image_bundle.tar.zst` とモデルキャッシュを作成してください。

**MiniMax-H3-Image**（ネイティブ 4MP〜16MP・6 steps 蒸留・最大 16 枚参照 Edit・NSFW フル装備）を
Google Colab 上で **3〜5 分で立ち上げる** 日常運用ノートです。

## 毎回の手順（上から実行するだけ）
| セル | 内容 | 目安 |
|---|---|---|
| セル 1 | 設定確認（`H3_IMG_QUANT` / `LAUNCH_MODE="app"` / `LLM_FREE_ONLY=True` 等） | 即時 |
| セル 2 | Drive マウント + bundle 展開 + 依存 install (torch 保護) + モデル/LoRA 高速復元 | 3〜5 分 |
| セル 3 | GPU VRAM 自動判定 + ComfyUI + アプリ API サーバー起動 + ペアリング URL 表示（稼働継続） | 1〜2 分 |

## Android アプリ（`SYNBAI H3 Colab` / 既存 `jp.synbai.h3` 両対応）からの接続手順
1. Colab の鍵アイコン（Secrets）に `OPENROUTER_API_KEY` を設定しておくと、既定 `LLM_FREE_ONLY = True` で **OpenRouter `:free` 無料モデル（$0・クレジット消費ゼロ）** による日本語→長文英語プロンプト会話が使えます。
2. セル 3 に表示される **`ペアリング URL (https://.../dl/xxxx/pair.json)`** をコピー（既定 `cloudflared`・切断時は自動再接続）。
3. スマホアプリ **設定タブ → `Colab` → ペアリング URL を貼付 →「ペアリング URL から取り込む」→「保存して使う」→ 画像タブ** から生成・検品・スマホ保存できます。
4. ブラウザで直接 ComfyUI UI を使いたい時だけセル 1 で `LAUNCH_MODE = "ui"` に変更してください。

## 同梱ワークフロー（UI の `Workflow → Open`）
- `synbai_minimax_h3_image_t2i.json` — T2I + NSFW LoRA スロット（PE 無効・直接英語プロンプト）
- `synbai_minimax_h3_image_edit.json` — マルチ画像参照 Edit（`<Picture 1>..`、ベース画像→4K 仕上げ）
- `synbai_minimax_h3_image_video_lora_nsfw.json` — `H3-Video-LoRA-Loader-for-Image` 組み込み済み（setup セル 6 が自動生成）

## 追加チェックポイント / LoRA のカスタム方法（2 通り・setup やり直し不要）
1. **Drive へ置くだけ（稼働中でも再起動不要！）**:
   - チェックポイント: `MyDrive/synbai/minimax_h3_image/checkpoints/` に `.safetensors` を配置（サブフォルダ可）。
   - LoRA: `MyDrive/synbai/minimax_h3_image/loras/` に `.safetensors` を配置（`face/` `nsfw/` `video/` `style/` フォルダで自動分類。同名 `.txt` または `triggers.json` でトリガー自動注入）。
   - **Colab 稼働中に置いた場合も、スマホアプリの「設定」画面を開くだけで即反映されます**（大容量ファイルは symlink 即時認識＋裏でローカル SSD へコピー）。
2. **セル 1 から Colab 高速回線で DL**:
   - セル 1 の `CUSTOM_CHECKPOINTS` / `CUSTOM_LORAS` に HF リポまたは直接 URL（Civitai 含む）を追記してセル 2 を回すと、Drive へ自動保存＆配置されます。
- 生成画像は自動で `MyDrive/synbai/minimax_h3_image/outputs/` に保存されます。
"""))

    cells.append(_code(SHARED_C1))

    c2_usage = (
        '''# === セル2: GPU 確認 + Drive マウント + bundle 展開 + pip (torch 保護) + モデル/LoRA 高速復元 ===
import os, re, shutil, subprocess, sys, time
import importlib.metadata as _ilmeta
from concurrent.futures import ThreadPoolExecutor, as_completed

print("Checking GPU...")
try:
    _r = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
                        capture_output=True, text=True, timeout=10)
    if _r.returncode == 0 and _r.stdout.strip():
        _name, _mem = [x.strip() for x in _r.stdout.strip().splitlines()[0].split(",")]
        _gb = int(_mem) // 1024
        print(f"  GPU: {_name} ({_gb} GB)")
        if _gb < 22:
            print("  ⚠️ L4 (24GB) 以上を推奨します（T4 では --lowvram 退避になります）。")
except Exception as _e:
    print(f"  ⚠️ GPU 検出失敗: {_e}")

if not USE_DRIVE:
    raise RuntimeError("日常起動ノートは Drive の bundle/キャッシュを前提とします。USE_DRIVE=True にしてください（使い捨て実験は setup ノートを使用）。")

'''
        + COMPAT_DRIVE
        + '''

if IS_COLAB:
    if not os.path.exists(BUNDLE_PATH):
        raise RuntimeError(
            f"❌ {BUNDLE_NAME} が見つかりません: {BUNDLE_PATH}\\n"
            "   先に synbai_minimax_h3_image_setup.ipynb のセル1〜6 を実行してください。"
        )
    _age_d = (time.time() - os.path.getmtime(BUNDLE_PATH)) / 86400
    _b_mb = os.path.getsize(BUNDLE_PATH) // (1024**2)
    print(f"📦 bundle: {_b_mb} MB / 作成 {_age_d:.1f} 日前")
    if _age_d > 30:
        print("   ⚠️ bundle が 30 日超です。必要なら setup ノートで ComfyUI を更新してください。")

    _du = shutil.disk_usage("/content")
    print(f"💾 /content 空き容量: {_du.free / (1024**3):.1f} GB")

    os.makedirs(MINIMAX_IMG_ROOT, exist_ok=True)
    os.makedirs(OUTPUT_BASE, exist_ok=True)
    os.makedirs(USER_LORA_DIR, exist_ok=True)

    if shutil.which("zstd") is None:
        if subprocess.run(["apt-get", "-qq", "install", "-y", "zstd"], check=False).returncode != 0:
            subprocess.run(["apt-get", "-qq", "update"], check=False)
            subprocess.run(["apt-get", "-qq", "install", "-y", "zstd"], check=True)

    print("📂 bundle 展開中...")
    _rc = 1
    for _bt in range(3):
        _rc = subprocess.run(["tar", "--zstd", "-xf", BUNDLE_PATH, "-C", MINIMAX_IMG_ROOT]).returncode
        if _rc == 0:
            break
        print(f"   ⚠️ bundle 展開リトライ ({_bt + 1}/3)...")
        time.sleep(10 * (_bt + 1))
    if _rc != 0:
        raise RuntimeError(f"❌ bundle 展開失敗 (exit={_rc})")
    print("✅ bundle 展開完了")
else:
    if not os.path.exists(f"{COMFY_DIR}/main.py"):
        raise RuntimeError(f"❌ {COMFY_DIR} が見つかりません。先に setup ノートを実行してください。")
    os.makedirs(OUTPUT_BASE, exist_ok=True)
    os.makedirs(USER_LORA_DIR, exist_ok=True)

# --- 依存 install (torch 保護 + Blackwell ガード) ---
def _snap_torch():
    _s = {}
    for _p in ("torch", "torchvision", "torchaudio"):
        try:
            _s[_p] = _ilmeta.version(_p)
        except Exception:
            pass
    return _s

def _filter_torch_req(req_path):
    try:
        with open(req_path, encoding="utf-8") as _f:
            _lines = _f.readlines()
    except Exception:
        return req_path
    _keep, _drop = [], False
    for _ln in _lines:
        _name = re.split(r"[<>=!~ \\[\\];]", _ln.strip(), 1)[0].lower()
        if _name in ("torch", "torchvision", "torchaudio"):
            _drop = True
            continue
        _keep.append(_ln)
    if not _drop:
        return req_path
    _tmp = req_path + ".notorch"
    with open(_tmp, "w", encoding="utf-8") as _f:
        _f.writelines(_keep)
    return _tmp

_torch_snap = _snap_torch()
if shutil.which("uv") is None:
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "uv", "--break-system-packages"], check=False)

_req_files = []
if os.path.exists(f"{COMFY_DIR}/requirements.txt"):
    _req_files.append(("ComfyUI", f"{COMFY_DIR}/requirements.txt"))
_cn_dir = f"{COMFY_DIR}/custom_nodes"
if os.path.isdir(_cn_dir):
    for _nm in sorted(os.listdir(_cn_dir)):
        if _nm.startswith(".") or _nm == "__pycache__":
            continue
        _rf = f"{_cn_dir}/{_nm}/requirements.txt"
        if os.path.exists(_rf):
            _req_files.append((_nm, _rf))

print(f"\\n📦 依存インストール ({len(_req_files)} 件・torch 除外)...")
_use_uv = shutil.which("uv") is not None
for _label, _rf in _req_files:
    _filtered = _filter_torch_req(_rf)
    if _use_uv:
        _res = subprocess.run(["uv", "pip", "install", "--system", "-q", "-r", _filtered], capture_output=True, text=True)
    else:
        _res = subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-r", _filtered, "--break-system-packages"],
                              capture_output=True, text=True)
    print(f"  {'✅' if _res.returncode == 0 else '⚠️'} {_label}")

# アプリ API サーバー最小依存 (fastapi / uvicorn / python-multipart / websockets / pillow / requests) の不足補完 (torch 非接触)
_app_deps = [p for p, m in (
    ("fastapi", "fastapi"), ("uvicorn", "uvicorn"), ("python-multipart", "multipart"),
    ("websockets", "websockets"), ("pillow", "PIL"), ("requests", "requests"),
) if subprocess.run([sys.executable, "-c", f"import {m}"], capture_output=True).returncode != 0]
if _app_deps:
    if _use_uv:
        subprocess.run(["uv", "pip", "install", "--system", "-q", *_app_deps], check=False)
    else:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", *_app_deps, "--break-system-packages"], check=False)
    print(f"  ✅ app-api deps: {_app_deps}")

_chk = subprocess.run([sys.executable, "-c", "import torch; print(torch.cuda.is_available())"], capture_output=True, text=True)
if _chk.stdout.strip() != "True" and _torch_snap:
    print("  ⚠️ CUDA 無効化検知 → torch snapshot 復元中...")
    _pkgs = [f"{_k}=={_v}" for _k, _v in _torch_snap.items()]
    subprocess.run([sys.executable, "-m", "pip", "install", "--break-system-packages",
                    "--force-reinstall", "--no-deps"] + _pkgs, check=False)

_bw = subprocess.run([sys.executable, "-c", "import torch; x=torch.randn(4,4,device='cuda'); (x@x).sum().item()"],
                     capture_output=True, text=True)
if _bw.returncode != 0 and "no kernel image" in (_bw.stderr or ""):
    print("⚠️ Blackwell/sm_120 カーネル未対応 → torch cu128 へアップグレード...")
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--no-cache-dir", "--upgrade",
                    "torch", "torchvision", "torchaudio",
                    "--index-url", "https://download.pytorch.org/whl/cu128", "--break-system-packages"], check=False)

# --- モデル高速復元（Drive FUSE 遅延回避のためローカル SSD へ並列 copy2、errno 107 リトライ対応）---
_models_root = f"{COMFY_DIR}/models"

def _find_cached(dest_rel, repo_file):
    _c1 = os.path.join(MODELS_CACHE, dest_rel)
    if os.path.exists(_c1) and os.path.getsize(_c1) > 0:
        return _c1
    _base = os.path.basename(repo_file)
    for _d in REUSE_CACHE_DIRS:
        if os.path.isdir(_d):
            for _r, _, _fs in os.walk(_d):
                if _base in _fs and os.path.getsize(os.path.join(_r, _base)) > 0:
                    return os.path.join(_r, _base)
    return None

def _copy_with_progress(src, dst, total_size, prefix=""):
    _chunk = 8 * 1024 * 1024
    for _attempt in range(3):
        try:
            _t0 = time.time()
            _last = _t0
            _done = 0
            _part = dst + ".part"
            with open(src, "rb") as _fs, open(_part, "wb") as _fd:
                while True:
                    _buf = _fs.read(_chunk)
                    if not _buf:
                        break
                    _fd.write(_buf)
                    _done += len(_buf)
                    _now = time.time()
                    if _now - _last >= 5.0:
                        _pct = _done / total_size * 100
                        _spd = _done / (_now - _t0) / (1024**2) if _now > _t0 else 0
                        print(f"{prefix}  {_pct:5.1f}% ({_done//1048576}MB / {_spd:.1f}MB/s)", flush=True)
                        _last = _now
            os.replace(_part, dst)
            shutil.copystat(src, dst)
            _el = time.time() - _t0
            print(f"{prefix}  ✅ 完了 ({_el:.0f}s)", flush=True)
            return
        except OSError as _e:
            if _e.errno == 107 and _attempt < 2:
                _w = 15 * (_attempt + 1)
                print(f"{prefix}  Drive FUSE 切断 (errno 107) -> {_w}s 後に再試行...", flush=True)
                time.sleep(_w)
            else:
                raise

def _restore_one(entry):
    _rel = entry["dest"]
    _src = _find_cached(_rel, entry["repo_file"])
    _fb_note = None
    # H3_IMG_QUANT="auto" で L4<->A100 を跨いだ際、片方の DiT のみキャッシュ済みなら自動フォールバック
    if not _src and H3_IMG_QUANT == "auto" and _rel.startswith("diffusion_models/minimax_h3_image_pruned_"):
        _alt_rel = (
            "diffusion_models/minimax_h3_image_pruned_int8_convrot.safetensors"
            if "w4a8" in _rel
            else "diffusion_models/minimax_h3_image_pruned_w4a8.safetensors"
        )
        _alt_src = _find_cached(_alt_rel, _alt_rel)
        if _alt_src:
            _fb_note = f"  ℹ️ {os.path.basename(_rel)} 未キャッシュのため既存キャッシュ {os.path.basename(_alt_rel)} に自動フォールバックします"
            _rel = _alt_rel
            _src = _alt_src
    # TE 未キャッシュ時も既存の別 TE (Stock / INT4 / Heretic) がキャッシュ済みなら自動フォールバック
    if not _src and _rel.startswith("text_encoders/"):
        _te_cache_dir = os.path.join(MODELS_CACHE, "text_encoders")
        if os.path.isdir(_te_cache_dir):
            for _tfn in sorted(os.listdir(_te_cache_dir)):
                _tfp = os.path.join(_te_cache_dir, _tfn)
                if _tfn.lower().endswith(".safetensors") and os.path.getsize(_tfp) > 0:
                    _fb_note = f"  ℹ️ {os.path.basename(_rel)} 未キャッシュのため既存 TE {_tfn} に自動フォールバックします"
                    _rel = f"text_encoders/{_tfn}"
                    _src = _tfp
                    break
    _dst = os.path.join(_models_root, _rel)
    os.makedirs(os.path.dirname(_dst), exist_ok=True)
    if not _src:
        return _rel, bool(entry.get("optional")), f"キャッシュ未発見: {_rel}"
    _sz = os.path.getsize(_src)
    if os.path.exists(_dst) and not os.path.islink(_dst) and os.path.getsize(_dst) == _sz:
        return _rel, True, (_fb_note + "\\n" if _fb_note else "") + f"  [skip]  {_rel}"
    if os.path.islink(_dst):
        os.remove(_dst)
    if not IS_COLAB:
        try:
            os.symlink(_src, _dst)
            return _rel, True, (_fb_note + "\\n" if _fb_note else "") + f"  [link]  {_rel}"
        except OSError:
            pass
    if _fb_note:
        print(_fb_note, flush=True)
    _copy_with_progress(_src, _dst, _sz, prefix=f"  [{os.path.basename(_rel)[:24]}]")
    return _rel, True, None

print(f"\\n📂 モデル復元 ({len(MODELS_H3_IMAGE)} 件・並列2)...")
_missing_req = []
with ThreadPoolExecutor(max_workers=2) as _ex:
    _futs = [_ex.submit(_restore_one, _e) for _e in MODELS_H3_IMAGE]
    for _ft in as_completed(_futs):
        _rel, _ok, _msg = _ft.result()
        if _msg:
            print(_msg)
        if not _ok:
            _missing_req.append(_rel)

# 宣言的カスタム チェックポイント / LoRA (セル1 CUSTOM_CHECKPOINTS / CUSTOM_LORAS) の自動取得
def _fetch_custom_usage(entries, user_root, comfy_subdir):
    if not entries:
        return
    os.makedirs(user_root, exist_ok=True)
    _tok = (globals().get("_secret", lambda *a, **k: "")("HF_TOKEN") or os.environ.get("HF_TOKEN") or None)
    _civ = (globals().get("_secret", lambda *a, **k: "")("CIVITAI_API_KEY") or os.environ.get("CIVITAI_API_KEY") or "")
    for _ce in entries:
        _save_as = str(_ce.get("save_as") or os.path.basename(_ce.get("repo_file") or "") or "").strip().lstrip("/")
        if not _save_as:
            continue
        _drive_dst = os.path.join(user_root, _save_as)
        os.makedirs(os.path.dirname(_drive_dst), exist_ok=True)
        if not (os.path.exists(_drive_dst) and os.path.getsize(_drive_dst) > 0):
            try:
                if _ce.get("repo_id") and _ce.get("repo_file"):
                    from huggingface_hub import hf_hub_download
                    print(f"  [custom-hf] {_ce['repo_id']} :: {_ce['repo_file']} -> {_save_as}", flush=True)
                    _st = os.path.join(MINIMAX_IMG_ROOT, ".hf_stage", "custom_" + os.path.basename(_save_as).replace(".", "_"))
                    os.makedirs(_st, exist_ok=True)
                    _dl = hf_hub_download(repo_id=_ce["repo_id"], filename=_ce["repo_file"], local_dir=_st, token=_tok)
                    _part = _drive_dst + ".part"
                    shutil.copy2(_dl, _part)
                    os.replace(_part, _drive_dst)
                    try:
                        os.remove(_dl)
                    except OSError:
                        pass
                elif _ce.get("url"):
                    _u = str(_ce["url"])
                    if "civitai.com" in _u and _civ and "token=" not in _u:
                        _u += ("&" if "?" in _u else "?") + f"token={_civ}"
                    print(f"  [custom-url] {_save_as}", flush=True)
                    _part = _drive_dst + ".part"
                    subprocess.run(["curl", "-fL", "--retry", "3", "-o", _part, _u], check=True)
                    os.replace(_part, _drive_dst)
                print(f"     ✅ Drive 保存: {_save_as} ({os.path.getsize(_drive_dst)/(1024**2):.1f} MB)", flush=True)
            except Exception as _ex:
                print(f"     ⚠️ カスタム DL 失敗 ({_save_as}): {str(_ex)[:200]}")
        _trig = str(_ce.get("trigger") or "").strip()
        if _trig and comfy_subdir == "loras":
            with open(os.path.splitext(_drive_dst)[0] + ".txt", "w", encoding="utf-8") as _tf:
                _tf.write(_trig + "\\n")

_fetch_custom_usage(CUSTOM_CHECKPOINTS, USER_CKPT_DIR, "diffusion_models")
_fetch_custom_usage(CUSTOM_LORAS, USER_LORA_DIR, "loras")

# ユーザー チェックポイント (checkpoints/) & ユーザー LoRA (loras/) をサブフォルダ含め再帰復元
def _restore_user_tree(user_root, comfy_subdir, exts):
    os.makedirs(user_root, exist_ok=True)
    _listed = []
    for _dp, _, _fns in os.walk(user_root):
        for _fn in sorted(_fns):
            if not any(_fn.lower().endswith(e) for e in exts):
                continue
            _u_src = os.path.join(_dp, _fn)
            _sz = os.path.getsize(_u_src)
            if _sz <= 0:
                continue
            _rel = os.path.relpath(_u_src, user_root)
            _u_dst = os.path.join(_models_root, comfy_subdir, _rel)
            os.makedirs(os.path.dirname(_u_dst), exist_ok=True)
            if not (os.path.exists(_u_dst) and not os.path.islink(_u_dst) and os.path.getsize(_u_dst) == _sz):
                if os.path.islink(_u_dst):
                    os.remove(_u_dst)
                if _sz > 256 * 1024 * 1024:
                    _copy_with_progress(_u_src, _u_dst, _sz, prefix=f"  [custom:{os.path.basename(_rel)[:20]}]")
                else:
                    shutil.copy2(_u_src, _u_dst)
            if _fn.lower().endswith(".safetensors"):
                _listed.append(_rel.replace("\\\\", "/"))
    return _listed

_uckpts = _restore_user_tree(USER_CKPT_DIR, "diffusion_models", (".safetensors",))
_uloras = _restore_user_tree(USER_LORA_DIR, "loras", (".safetensors", ".txt", ".json"))
if _uckpts:
    print(f"🧩 ユーザー チェックポイント {len(_uckpts)} 件を配置: {_uckpts}")
if _uloras:
    print(f"🎨 ユーザー LoRA {len(_uloras)} 件を配置: {_uloras}")

# 必須モデル存在ゲート（DiT 1 本以上 [カスタム含む] + H3-Image VAE + TE 1 本以上）
_dit_dir = os.path.join(_models_root, "diffusion_models")
_has_dit = os.path.isdir(_dit_dir) and any(
    fn.lower().endswith(".safetensors") for _, _, fns in os.walk(_dit_dir) for fn in fns
)
_has_vae = os.path.isfile(os.path.join(_models_root, "vae", "minimax_h3_image_vae_fp16.safetensors"))
_te_dir = os.path.join(_models_root, "text_encoders")
_has_te = os.path.isdir(_te_dir) and any(f.endswith(".safetensors") for f in os.listdir(_te_dir))

if not (_has_dit and _has_vae and _has_te):
    raise RuntimeError(
        f"❌ 必須モデルが不足しています (missing={_missing_req}, dit={_has_dit}, vae={_has_vae}, te={_has_te})。\\n"
        "   synbai_minimax_h3_image_setup.ipynb のセル4 を実行してキャッシュを揃えてください。"
    )
if _missing_req:
    print(f"ℹ️ 一部の宣言モデル未検出ですが、必須 3 種 (DiT/VAE/TE) は揃っているため続行します: {_missing_req}")

# 実際に配置済みの DiT / TE へ同梱 WF JSON の Node 1 / Node 2 を同期
import json as _j_u2
_wf_u2 = f"{COMFY_DIR}/user/default/workflows"
if os.path.isdir(_wf_u2):
    _dit_list = [
        os.path.relpath(os.path.join(_r, _fn), _dit_dir).replace("\\\\", "/")
        for _r, _, _fns in os.walk(_dit_dir) for _fn in sorted(_fns) if _fn.lower().endswith(".safetensors")
    ]
    _te_list = [f for f in sorted(os.listdir(_te_dir)) if f.lower().endswith(".safetensors")]
    _pref_u2 = ("w4a8", "int8") if globals().get("_EFFECTIVE_QUANT") == "w4a8" else ("int8", "w4a8")
    _sel_dit = next((c for tk in _pref_u2 for c in _dit_list if tk in c.lower()), _dit_list[0] if _dit_list else None)
    _sel_te = next((c for tk in ("heretic", "minimax", "int4") for c in _te_list if tk in c.lower()), _te_list[0] if _te_list else None)
    for _wfn in ("synbai_minimax_h3_image_t2i.json", "synbai_minimax_h3_image_edit.json", "synbai_minimax_h3_image_video_lora_nsfw.json"):
        _wp = os.path.join(_wf_u2, _wfn)
        if os.path.isfile(_wp):
            try:
                _wd = _j_u2.loads(open(_wp, encoding="utf-8").read())
                for _nd in _wd.get("nodes", []):
                    if _nd.get("type") == "UNETLoader" and _sel_dit and _nd.get("widgets_values"):
                        _nd["widgets_values"][0] = _sel_dit
                    elif _nd.get("type") == "CLIPLoader" and _sel_te and _nd.get("widgets_values"):
                        _nd["widgets_values"][0] = _sel_te
                with open(_wp, "w", encoding="utf-8") as _wf_f:
                    _j_u2.dump(_wd, _wf_f, ensure_ascii=False, indent=2)
            except Exception:
                pass

print("\\n✅ 復元完了！セル3 を実行してサーバー＋トンネルを起動してください。")
'''
    )
    cells.append(_code(c2_usage))
    cells.append(_code("# === セル3: ComfyUI + アプリ API 起動 + 自動再接続トンネル ===\n" + SHARED_UI_LAUNCH))

    return {
        "cells": cells,
        "metadata": {"language_info": {"name": "python"}},
        "nbformat": 4,
        "nbformat_minor": 5,
    }


def _extract_embedded_var(cell_src: str, var_name: str) -> str:
    tree = ast.parse(cell_src)
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for tgt in node.targets:
                if isinstance(tgt, ast.Name) and tgt.id == var_name:
                    val = ast.literal_eval(node.value)
                    assert isinstance(val, str)
                    return val
    raise AssertionError(f"{var_name} が見つかりません")


def _verify_notebook(path: Path, expected_cells: int) -> dict:
    loaded = json.loads(path.read_text(encoding="utf-8"))
    assert len(loaded["cells"]) == expected_cells, f"{path.name}: 期待 {expected_cells} セル / 実測 {len(loaded['cells'])}"
    for i, c in enumerate(loaded["cells"]):
        src = "".join(c["source"])
        assert "\x08" not in src, f"{path.name} cell {i} に制御文字 0x08 が混入しています"
        if c["cell_type"] == "code":
            ast.parse(src)
    return loaded


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", type=Path, default=REPO_DIR, help="出力先ディレクトリ (既定: リポジトリ直下)")
    args = ap.parse_args(argv)
    out_dir: Path = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    setup_path = out_dir / OUT_SETUP.name
    usage_path = out_dir / OUT_USAGE.name

    setup_path.write_text(json.dumps(build_setup_notebook(), ensure_ascii=False, indent=1), encoding="utf-8")
    usage_path.write_text(json.dumps(build_usage_notebook(), ensure_ascii=False, indent=1), encoding="utf-8")

    setup_nb = _verify_notebook(setup_path, 8)
    usage_nb = _verify_notebook(usage_path, 4)

    # Cell 1 完全一致検証
    assert setup_nb["cells"][1]["source"] == usage_nb["cells"][1]["source"], "setup と usage の Cell 1 が不一致"

    # Cell 5 埋め込み WF & アプリサーバーの一致検証
    c5_src = "".join(setup_nb["cells"][5]["source"])
    assert json.loads(_extract_embedded_var(c5_src, "SYNBAI_H3_IMAGE_T2I_WF")) == WF_T2I_OBJ
    assert json.loads(_extract_embedded_var(c5_src, "SYNBAI_H3_IMAGE_EDIT_WF")) == WF_EDIT_OBJ
    embedded_srv = _extract_embedded_var(c5_src, "SYNBAI_H3_IMAGE_APP_SERVER_PY")
    assert embedded_srv == APP_SERVER_TEXT, "Cell 5 埋め込み h3_image_app_server.py がソースと不一致"
    ast.parse(embedded_srv)

    print(f"OK: {setup_path.name} (8 cells) & {usage_path.name} (4 cells) generated & verified PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
