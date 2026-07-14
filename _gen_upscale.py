# -*- coding: utf-8 -*-
"""synbai_upscale.ipynb を生成するジェネレータ（真実のソース）。

顔LoRA学習ノートと同じ「入力フォルダに画像を置く → セルを回す → 出力フォルダに出る」
バッチ・アップスケールノート。ComfyUI サーバーは立てず、spandrel（ComfyUI 自身が
ESRGAN 系モデルの読み込みに使うライブラリ）でモデルを直接ロードしてタイル処理する。

- 手法: ESRGAN モデルアップスケール（4x-UltraSharp / NMKD-Siax / Remacri）
- 環境: Colab / RunPod 両対応（_compat_block.py 踏襲）
- 操作: run-cells（Discord bot も UI トンネルも無し）

ノートは直接編集せず、このスクリプトを編集して再生成する（_gen_ltx_v2v_setup.py と同方式）。
"""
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


md("""# SYNBAI アップスケール専用ノート（バッチ・ESRGAN）

生成済み画像の解像度・実写の質感を上げる **アップスケール専用** ノート。
顔LoRA学習ノートと同じ「画像を置いてセルを回すだけ」方式。**Discord bot も ComfyUI UI も無し**。

## 使い方
1. GPU ランタイム（8GB+ でOK、L4/RTX4000 帯で快適）。
2. **`{DRIVE_BASE}/input/` に元画像を置く**（jpg / png / webp）。Drive 直・スマホからでも可。
3. cell1 → cell2 → cell3 → cell4 を上から順に実行。
4. **`{DRIVE_BASE}/output/` にアップスケール結果が出る**（ファイル名末尾に `_x4` 等）。

## 特徴
- **ComfyUI を起動しない**（spandrel でモデル直ロード → タイル処理）。ポート排他不要・他ノートと共存可。
- 冪等: 既に出力がある画像は skip（`OVERWRITE=True` で上書き）。
- 大画像はタイル分割 + feather ブレンドで OOM 回避。
- モデルは cell1 の `SELECTED_MODEL` を書き換えて cell3→4 再実行で切替（キャッシュ済みは再DLなし）。
- RunPod では出力を rclone で Google Drive へ自動 push（スマホの Drive アプリに数十秒で反映）。
""")

md("""## モデル一覧（cell1 `UPSCALE_MODELS`、HF 実在確認済み）

| キー | 倍率 | 特徴 | 配布元 |
|---|---|---|---|
| `4x-UltraSharp`（既定） | 4x | シャープ・汎用。ディテール強め | `uwg/upscaler :: ESRGAN/4x-UltraSharp.pth` |
| `4x_NMKD-Siax_200k` | 4x | 実写向き・過鋭化控えめ・自然 | `uwg/upscaler :: ESRGAN/4x_NMKD-Siax_200k.pth` |
| `4x_foolhardy_Remacri` | 4x | 実写肌・柔らかめ（既定 OFF、`enabled=True` で有効化） | `creaoy/upscaler :: 4x_foolhardy_Remacri.pth` |

## 主要パラメータ（cell1）
- `SELECTED_MODEL` … 使うモデルのキー（既定 `4x-UltraSharp`）
- `TARGET_LONG_EDGE` … `0`=モデル倍率そのまま（4x）。`N>0` でアップスケール後に長辺を N px へ lanczos 縮小（例 2048 で実効 2〜3x に抑える）
- `TILE_SIZE` / `TILE_OVERLAP` … タイル分割サイズ（既定 512 / 32）。VRAM に応じて調整
- `OUTPUT_FORMAT` … `png`（可逆・大）/ `jpg`（`JPG_QUALITY` 指定）
- `OVERWRITE` … `False`=既存出力を skip（冪等）
- `USE_FP16` … `True`=半精度で高速・省VRAM

⚠️ ESRGAN は「元画像に忠実な高解像度化」。崩れた顔・手を生成で作り直すものではない（それは生成系アップスケールの領域＝別ノート）。
""")

# ---------------------------------------------------------------------------
# cell1: 設定
# ---------------------------------------------------------------------------
C1 = '''# === cell1: 設定（入力/出力フォルダ・モデル・パラメータ）===
DRIVE_KIND        = "mydrive"          # mydrive / shareddrive
SHARED_DRIVE_NAME = ""
PROJECT_DIR       = "synbai/upscale"

if DRIVE_KIND == "shareddrive":
    DRIVE_BASE = f"/content/drive/Shareddrives/{SHARED_DRIVE_NAME}/{PROJECT_DIR}"
else:
    DRIVE_BASE = f"/content/drive/MyDrive/{PROJECT_DIR}"

INPUT_DIR    = f"{DRIVE_BASE}/input"        # ← ここに元画像を置く
OUTPUT_DIR   = f"{DRIVE_BASE}/output"       # ← ここに結果が出る
MODELS_CACHE = f"{DRIVE_BASE}/models_cache" # Drive 側モデルキャッシュ（再起動間で保持）
MODELS_LOCAL = "/content/upscale_models"    # VM ローカルのモデル配置先（推論はここから）

# 既存ノートのキャッシュから同名 .pth を再利用してDL削減（無ければ無視）
REUSE_CACHE_DIRS = [
    "/content/drive/MyDrive/synbai/ltx_v2v/models_cache",
    "/content/drive/MyDrive/synbai/ltx_hakase/models_cache",
]

DOWNLOAD_MODELS = True   # False でDL skip（既にローカルに置いた場合）

# --- アップスケールモデル（enabled=True のものを cell3 でDL）---
UPSCALE_MODELS = [
    {"key": "4x-UltraSharp",        "enabled": True,
     "repo_id": "uwg/upscaler",   "repo_file": "ESRGAN/4x-UltraSharp.pth",
     "dest": "4x-UltraSharp.pth"},
    {"key": "4x_NMKD-Siax_200k",    "enabled": True,
     "repo_id": "uwg/upscaler",   "repo_file": "ESRGAN/4x_NMKD-Siax_200k.pth",
     "dest": "4x_NMKD-Siax_200k.pth"},
    {"key": "4x_foolhardy_Remacri", "enabled": False,   # 使うとき True にして cell3 再実行
     "repo_id": "creaoy/upscaler", "repo_file": "4x_foolhardy_Remacri.pth",
     "dest": "4x_foolhardy_Remacri.pth"},
]
UPSCALE_MODELS_BY_KEY = {m["key"]: m for m in UPSCALE_MODELS}

# --- 使うモデル ---
SELECTED_MODEL = "4x-UltraSharp"     # UPSCALE_MODELS_BY_KEY のキー

# --- 出力・処理パラメータ ---
TARGET_LONG_EDGE = 0        # 0=モデル倍率そのまま。N>0 でアップスケール後に長辺 N px へ lanczos 縮小
TILE_SIZE        = 512      # タイル分割サイズ（VRAM 少なめなら 256）
TILE_OVERLAP     = 32       # タイル境界のオーバーラップ（継ぎ目対策）
OUTPUT_FORMAT    = "png"    # png / jpg
JPG_QUALITY      = 95       # OUTPUT_FORMAT="jpg" のとき
OVERWRITE        = False    # False=既存出力を skip（冪等）
USE_FP16         = True     # 半精度（cuda のみ有効・高速/省VRAM）

_IMG_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".bmp")

print("=== SYNBAI アップスケール 設定 ===")
print(f"  input : {INPUT_DIR}")
print(f"  output: {OUTPUT_DIR}")
print(f"  model : {SELECTED_MODEL}")
print(f"  tile  : {TILE_SIZE} (overlap {TILE_OVERLAP}) / fp16={USE_FP16}")
print(f"  target long edge: {'モデル倍率のまま' if TARGET_LONG_EDGE == 0 else str(TARGET_LONG_EDGE)+'px'}")
assert SELECTED_MODEL in UPSCALE_MODELS_BY_KEY, f"SELECTED_MODEL 不正: {SELECTED_MODEL} (候補: {list(UPSCALE_MODELS_BY_KEY)})"
'''
# Colab / RunPod 両対応: IS_COLAB / _secret（COMPAT_DRIVE が cell2 で参照）を先頭に定義
C1 = COMPAT_SECRETS + "\n\n" + C1
code(C1)

# ---------------------------------------------------------------------------
# cell2: GPU確認 + Drive マウント + フォルダ作成 + 入力枚数レポート
# ---------------------------------------------------------------------------
C2 = '''# === cell2: GPU確認 + Drive マウント + フォルダ作成 + 入力枚数 ===
import os, subprocess, sys

print("Checking GPU...")
try:
    _r = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
                        capture_output=True, text=True, timeout=10)
    if _r.returncode == 0 and _r.stdout.strip():
        _name, _mem = [x.strip() for x in _r.stdout.strip().split(",")]
        _gb = int(_mem) // 1024
        print(f"  GPU: {_name} ({_gb} GB)")
        if _gb >= 16:
            print("  OK: ESRGAN アップスケールに十分（タイル処理で大画像も可）。")
        elif _gb >= 8:
            print("  OK: 動くが大画像は TILE_SIZE を 256 に下げると安全。")
        else:
            print("  WARNING: 低VRAM。TILE_SIZE=256 + USE_FP16=True 推奨。CPU でも動くが遅い。")
    else:
        print("  WARNING: GPU info not available（CPU 実行も可・遅い）")
except Exception as _e:
    print(f"  WARNING: GPU check failed: {_e}")

from google.colab import drive
drive.mount("/content/drive")
os.makedirs(DRIVE_BASE, exist_ok=True)
os.makedirs(INPUT_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(MODELS_CACHE, exist_ok=True)
os.makedirs(MODELS_LOCAL, exist_ok=True)

# 一部の gated repo 用に HF_TOKEN を拾う（uwg/upscaler は public＝不要）
_tok = _secret("HF_TOKEN")
if _tok:
    os.environ["HF_TOKEN"] = _tok
    os.environ["HUGGING_FACE_HUB_TOKEN"] = _tok

# 入力画像の枚数レポート
_inputs = sorted([f for f in os.listdir(INPUT_DIR)
                  if f.lower().endswith(_IMG_EXTS) and os.path.isfile(os.path.join(INPUT_DIR, f))])
print(f"\\n入力画像: {len(_inputs)} 枚  ({INPUT_DIR})")
for _f in _inputs[:8]:
    print(f"  - {_f}")
if len(_inputs) > 8:
    print(f"  ... 他 {len(_inputs) - 8} 枚")
if not _inputs:
    print("  ⚠️ 画像がありません。INPUT_DIR に jpg/png/webp を置いてから cell3→4 を実行してください。")

print("\\ncell2 完了。cell3 で依存とモデルを揃えます。")
'''
# Colab / RunPod 両対応: drive.mount を COMPAT_DRIVE（rclone 橋渡し）に置換
C2 = _repl_once(
    C2,
    'from google.colab import drive\ndrive.mount("/content/drive")',
    COMPAT_DRIVE,
    'upscale cell2 drive.mount')
code(C2)

# ---------------------------------------------------------------------------
# cell3: 依存インストール + モデルDL（Drive cache 経由）
# ---------------------------------------------------------------------------
code('''# === cell3: 依存（spandrel 等）+ モデルDL（Drive cache → ローカル）===
import os, shutil, subprocess, sys

# spandrel = ComfyUI が ESRGAN 系モデルのロードに使うライブラリ。torch は GPU イメージに既存。
print("[pip] spandrel / pillow / tqdm ...")
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "spandrel", "pillow", "tqdm",
                "huggingface_hub", "--break-system-packages"], check=False)
try:
    import torch  # noqa
    from spandrel import ModelLoader  # noqa
    from huggingface_hub import hf_hub_download
    print("  import OK（torch / spandrel / huggingface_hub）")
except Exception as _e:
    raise RuntimeError(f"依存の import に失敗: {_e}. GPU ランタイムか・pip の出力を確認してください。")

_models_root = MODELS_LOCAL
os.makedirs(MODELS_CACHE, exist_ok=True)
os.makedirs(_models_root, exist_ok=True)

def _reuse_lookup(basename):
    for _d in REUSE_CACHE_DIRS:
        if os.path.isdir(_d):
            for _root, _dirs, _files in os.walk(_d):
                if basename in _files and os.path.getsize(os.path.join(_root, basename)) > 0:
                    return os.path.join(_root, basename)
    return None

def _fetch(entry):
    dest_rel = entry["dest"]
    dest_abs = os.path.join(_models_root, dest_rel)
    cache_abs = os.path.join(MODELS_CACHE, dest_rel)
    os.makedirs(os.path.dirname(dest_abs) or _models_root, exist_ok=True)
    os.makedirs(os.path.dirname(cache_abs) or MODELS_CACHE, exist_ok=True)
    if os.path.exists(dest_abs) and os.path.getsize(dest_abs) > 0:
        print(f"  [skip] {dest_rel}"); return True
    if os.path.exists(cache_abs) and os.path.getsize(cache_abs) > 0:
        print(f"  [cache] {dest_rel}"); shutil.copy2(cache_abs, dest_abs); return True
    _reuse = _reuse_lookup(os.path.basename(entry["repo_file"]))
    if _reuse:
        print(f"  [reuse] {dest_rel} <- {_reuse}")
        shutil.copy2(_reuse, cache_abs); shutil.copy2(cache_abs, dest_abs); return True
    print(f"  [dl] {entry['repo_id']} :: {entry['repo_file']}")
    _stage = os.path.join(MODELS_CACHE, ".hf_stage"); os.makedirs(_stage, exist_ok=True)
    try:
        _dl = hf_hub_download(repo_id=entry["repo_id"], filename=entry["repo_file"], local_dir=_stage)
        if os.path.exists(cache_abs): os.remove(cache_abs)
        try: shutil.move(_dl, cache_abs)
        except Exception: shutil.copy2(_dl, cache_abs)
        shutil.copy2(cache_abs, dest_abs); return True
    except Exception as _e:
        print(f"     FAIL: {str(_e)[:200]}")
        return False

# enabled なモデル + SELECTED_MODEL を必ず含める
_to_dl = [m for m in UPSCALE_MODELS if m.get("enabled", True)]
if UPSCALE_MODELS_BY_KEY[SELECTED_MODEL] not in _to_dl:
    _to_dl.append(UPSCALE_MODELS_BY_KEY[SELECTED_MODEL])

if not DOWNLOAD_MODELS:
    print("DOWNLOAD_MODELS=False。DL skip（ローカルに置いた前提）。")
else:
    print("=" * 60); print(f"モデルDL（{len(_to_dl)} 件）"); print("=" * 60)
    _ng = []
    for _e in _to_dl:
        if not _fetch(_e):
            _ng.append(_e["dest"])
    print("\\n" + "=" * 60); print("presence チェック"); print("=" * 60)
    for _e in _to_dl:
        _abs = os.path.join(_models_root, _e["dest"])
        if os.path.exists(_abs) and os.path.getsize(_abs) > 0:
            print(f"  OK   {_e['key']}  ({os.path.getsize(_abs)/(1024**2):.1f} MB)")
        else:
            print(f"  MISS {_e['key']}  ({_e['dest']})")
    if _ng:
        print("\\n⚠️ DL失敗:", len(_ng), "件。一時要因なら再実行。恒常的なら repo tree を確認して cell1 の repo_id/repo_file を修正。")
    else:
        print("\\n✅ モデル配置完了。cell4 でアップスケール実行。")

# RunPod: models_cache を Google Drive へ push（--ignore-existing で既存は再送しない）
if not IS_COLAB and DOWNLOAD_MODELS and DRIVE_KIND == "mydrive":
    _rr = _secret("RCLONE_REMOTE") or os.environ.get("RCLONE_REMOTE", "gdrive")
    _rel = DRIVE_BASE.replace("/content/drive/MyDrive/", "")
    if subprocess.run(["which", "rclone"], capture_output=True).returncode == 0:
        print(f"\\n☁️  RunPod: models_cache を rclone push（{_rr}:{_rel}/models_cache）...")
        _p = subprocess.run(["rclone", "copy", MODELS_CACHE, f"{_rr}:{_rel}/models_cache",
                             "--ignore-existing", "--transfers", "4"], capture_output=True, text=True)
        print("   ✅ push 完了" if _p.returncode == 0 else f"   ⚠️ push 失敗: {(_p.stderr or _p.stdout)[-200:]}")
''')

# ---------------------------------------------------------------------------
# cell4: バッチアップスケール
# ---------------------------------------------------------------------------
code('''# === cell4: バッチアップスケール（input/ の全画像 → output/）===
import os, subprocess, time
import numpy as np
import torch
from PIL import Image
from spandrel import ModelLoader, ImageModelDescriptor
try:
    from tqdm import tqdm
except Exception:
    def tqdm(x, **kw): return x

# --- モデルロード ---
_mpath = os.path.join(MODELS_LOCAL, UPSCALE_MODELS_BY_KEY[SELECTED_MODEL]["dest"])
if not (os.path.exists(_mpath) and os.path.getsize(_mpath) > 0):
    raise RuntimeError(f"モデル未配置: {_mpath}. cell3 を実行してください。")
_model = ModelLoader().load_from_file(_mpath)
assert isinstance(_model, ImageModelDescriptor), "画像→画像モデルではありません（ESRGAN 系のみ対応）"
_dev = "cuda" if torch.cuda.is_available() else "cpu"
_model.to(_dev).eval()
_scale = int(_model.scale)
print(f"モデル: {SELECTED_MODEL}  倍率 {_scale}x  device={_dev}")

_use_half = bool(USE_FP16) and _dev == "cuda"

def _to_tensor(pil):
    a = np.asarray(pil.convert("RGB"), dtype=np.float32) / 255.0
    return torch.from_numpy(a).permute(2, 0, 1).unsqueeze(0)  # 1,C,H,W [0,1]

def _to_pil(t):
    a = t.squeeze(0).permute(1, 2, 0).clamp(0, 1).mul(255).round().byte().cpu().numpy()
    return Image.fromarray(a, "RGB")

@torch.no_grad()
def _run(x):
    x = x.to(_dev)
    with torch.autocast(device_type="cuda", dtype=torch.float16, enabled=_use_half):
        y = _model(x)
    return y.float().clamp(0, 1)

def _feather(n, edge):
    # 端で 0→1 に立ち上がり、中央 1、端で 1→0（継ぎ目の feather ブレンド用）
    w = torch.ones(n)
    edge = int(min(edge, n // 2))
    if edge > 0:
        ramp = torch.linspace(0, 1, edge + 2)[1:-1]  # 端点 0/1 を避けて全域 >0
        w[:edge] = ramp
        w[n - edge:] = ramp.flip(0)
    return w.clamp(min=1e-3)

@torch.no_grad()
def _upscale(t):
    _, C, H, W = t.shape
    s = _scale
    ts = int(TILE_SIZE)
    ov = int(TILE_OVERLAP)
    if H <= ts and W <= ts:
        return _run(t)
    out = torch.zeros(1, C, H * s, W * s, device=_dev)
    wsum = torch.zeros(1, 1, H * s, W * s, device=_dev)
    step = max(1, ts - ov)
    ys = list(range(0, max(1, H - ov), step)) or [0]
    xs = list(range(0, max(1, W - ov), step)) or [0]
    for y in ys:
        for x in xs:
            y2 = min(y + ts, H); x2 = min(x + ts, W)
            y1 = max(0, y2 - ts); x1 = max(0, x2 - ts)
            up = _run(t[:, :, y1:y2, x1:x2])
            th, tw = up.shape[2], up.shape[3]
            wy = _feather(th, ov * s).to(_dev)
            wx = _feather(tw, ov * s).to(_dev)
            w = (wy[:, None] * wx[None, :])[None, None]
            oy, ox = y1 * s, x1 * s
            out[:, :, oy:oy + th, ox:ox + tw] += up * w
            wsum[:, :, oy:oy + th, ox:ox + tw] += w
    return out / wsum.clamp(min=1e-8)

def _lanczos_fit(pil, long_edge):
    w, h = pil.size
    m = max(w, h)
    if long_edge <= 0 or m <= long_edge:
        return pil
    r = long_edge / m
    return pil.resize((max(1, round(w * r)), max(1, round(h * r))), Image.LANCZOS)

# --- 入力列挙 ---
_imgs = sorted([f for f in os.listdir(INPUT_DIR)
                if f.lower().endswith(_IMG_EXTS) and os.path.isfile(os.path.join(INPUT_DIR, f))])
if not _imgs:
    print(f"⚠️ 入力画像がありません: {INPUT_DIR}. jpg/png/webp を置いてから再実行してください。")
else:
    print(f"処理対象: {len(_imgs)} 枚 → {OUTPUT_DIR}")
    _ext = "jpg" if str(OUTPUT_FORMAT).lower() in ("jpg", "jpeg") else "png"
    _ok = _skip = _fail = 0
    _t0 = time.time()
    for _name in tqdm(_imgs, desc="upscale"):
        _stem = os.path.splitext(_name)[0]
        _out = os.path.join(OUTPUT_DIR, f"{_stem}_x{_scale}.{_ext}")
        if os.path.exists(_out) and not OVERWRITE:
            _skip += 1; continue
        try:
            _pil_in = Image.open(os.path.join(INPUT_DIR, _name))
            _up = _upscale(_to_tensor(_pil_in))
            _pil = _to_pil(_up)
            if TARGET_LONG_EDGE > 0:
                _pil = _lanczos_fit(_pil, int(TARGET_LONG_EDGE))
            if _ext == "jpg":
                _pil.save(_out, quality=int(JPG_QUALITY))
            else:
                _pil.save(_out)
            _ok += 1
        except Exception as _e:
            _fail += 1
            print(f"  FAIL {_name}: {str(_e)[:200]}")
        finally:
            if _dev == "cuda":
                torch.cuda.empty_cache()
    print(f"\\n✅ 完了: 成功 {_ok} / skip {_skip} / 失敗 {_fail}  ({time.time()-_t0:.0f}s)")
    print(f"   出力: {OUTPUT_DIR}")

    # RunPod: output を Google Drive へ push（スマホの Drive アプリに反映）
    if not IS_COLAB and _ok > 0 and DRIVE_KIND == "mydrive":
        _rr = _secret("RCLONE_REMOTE") or os.environ.get("RCLONE_REMOTE", "gdrive")
        _rel = DRIVE_BASE.replace("/content/drive/MyDrive/", "")
        if subprocess.run(["which", "rclone"], capture_output=True).returncode == 0:
            print(f"\\n☁️  RunPod: output を rclone push（{_rr}:{_rel}/output）...")
            _p = subprocess.run(["rclone", "copy", OUTPUT_DIR, f"{_rr}:{_rel}/output", "--update"],
                                capture_output=True, text=True)
            print("   ✅ push 完了" if _p.returncode == 0 else f"   ⚠️ push 失敗: {(_p.stderr or _p.stdout)[-200:]}")
''')

nb = {"cells": cells, "metadata": {"language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
with open("synbai_upscale.ipynb", "w", encoding="utf-8") as f:
    json.dump(nb, f, ensure_ascii=False, indent=1)

nb2 = json.load(open("synbai_upscale.ipynb", encoding="utf-8"))
for i, c in enumerate(nb2["cells"]):
    if c["cell_type"] == "code":
        ast.parse("".join(c["source"]))
# _compat_block 禁止文字列規約（このノートは該当文字列を書かない）を念のため確認
_all = "".join("".join(c["source"]) for c in nb2["cells"] if c["cell_type"] == "code")
assert "/content/ComfyUI" not in _all
print(f"OK: synbai_upscale.ipynb ({len(nb2['cells'])} cells), all code cells ast.parse OK")
