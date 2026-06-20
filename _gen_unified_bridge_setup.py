# -*- coding: utf-8 -*-
"""synbai_discord_bridge_unified_setup.ipynb を生成するジェネレータ（真実のソース）。

統合 Discord Bridge（Z-Image Turbo × HiDream）用のセットアップノート。
- 単一 ComfyUI（COMFYUI_COMMIT は実機 L4 で両エンジン WF 成功を確認後にハッシュへピン）
- モデルは Z-Image の aria2(url/dest) 方式に統一（HiDream も HF resolve URL で同方式）
- WF JSON（yahuoku2/3 + Z-Image official + HiDream official/lora）を bundle 同梱
- bundle 名 unified_bridge_bundle.tar.zst / Drive synbai/unified_bridge / ComfyUI /content/synbai_unified/ComfyUI

既存 setup（synbai_comfyui_setup / synbai_hidream_setup）の proven 構造を踏襲。
ノートは直接編集せずこのスクリプトを編集して再生成する。
"""
import json, ast, os

OUT = 'synbai_discord_bridge_unified_setup.ipynb'

# ── 同梱する WF JSON（リポジトリの単体ファイルを compact 埋め込み） ──
_WF_SOURCES = {
    'yahuoku2.json':               'yahuoku2.json',
    'yahuoku3.json':               'yahuoku3.json',
    'z_image_turbo_official.json': 'z_image_turbo_official.json',
    'synbai_hidream_official.json':'synbai_hidream_official.json',
    'synbai_hidream_lora.json':    'synbai_hidream_lora.json',
}
_wf_compact = {}
for _name, _path in _WF_SOURCES.items():
    _d = json.load(open(_path, encoding='utf-8-sig'))
    _c = json.dumps(_d, ensure_ascii=False, separators=(',', ':'))
    _wf_compact[_name] = _c  # repr() で埋め込むためアポストロフィ/バックスラッシュ制約なし

# ====================================================================
# CELL 0 (markdown)
# ====================================================================
CELL0_MD = """# SYNBAI 統合 Discord Bridge — セットアップ（Z-Image Turbo × HiDream）

> このノートは **Z-Image Turbo と HiDream を 1 本の Discord bridge で使い分ける**ための初回セットアップ。
> 構成変更時のみ実行。完了後は `synbai_discord_bridge_unified.ipynb` を使う。

## 注意
- **L4 GPU 専用**（HiDream の 4 text encoder ~15GB + diffusion 17GB で 24GB がほぼ満杯）。
- **8188 ポート排他**: Z-Image / HiDream / Video / Hybrid / 各 Discord bridge と同時起動不可。常に 1 本のみ。
- **bundle/Drive/ComfyUI は専用**: `unified_bridge_bundle.tar.zst` / `synbai/unified_bridge/` / `/content/synbai_unified/ComfyUI`。
  既存の `comfyui_bundle.tar.zst` / `hidream_bundle.tar.zst` / `/content/ComfyUI` を再利用しない。

## ⚠️ COMFYUI_COMMIT のテストゲート（重要）
- Z-Image は本来 `873de5f` 固定（`comfy_aimdo` バグ回避）だが、それには HiDream の `QuadrupleCLIPLoader` が無い。
- 統合では**新しめの単一 commit が Z-Image（lumina2/Qwen3）と HiDream（QuadrupleCLIPLoader）の両ノードを持ち、
  かつ comfy_aimdo バグが無い**必要がある。これはオフライン検証不可。
- 既定は `COMFYUI_COMMIT="HEAD"`。**実機 L4 で setup→bridge を起動し、yahuoku WF と HiDream WF の両方が
  成功することを確認 → その commit ハッシュを `COMFYUI_COMMIT` にピン**すること。
- 失敗するなら統合は不可。既存 2 ノート（Z-Image / HiDream bridge）に戻す（だから既存は消していない）。
- `873de5f` / `f8acd9c40` には**絶対に戻さない**。

## 手順
1. ランタイムを **L4 GPU** に設定
2. セル 1〜4 を上から順に実行（モデル DL 約 52GB、初回 30〜60 分）
3. 完了後 `synbai_discord_bridge_unified.ipynb` を開く
4. 顔 LoRA は Drive `synbai/unified_bridge/loras/` に置く（エンジン別に `FACE_LORAS` へ登録）
"""

# ====================================================================
# CELL 1 (config) — bridge cell1 と完全一致させること
# ====================================================================
CELL1 = r'''# ★ synbai_discord_bridge_unified.ipynb の cell1（設定部）と完全一致させること ★
# === 保存先 Drive の選択 ===
DRIVE_KIND        = "mydrive"            # "mydrive" | "shareddrive" | "custom"
SHARED_DRIVE_NAME = ""                   # shareddrive 時のみ使用
PROJECT_DIR       = "synbai/unified_bridge"

if DRIVE_KIND == "mydrive":
    DRIVE_BASE = f"/content/drive/MyDrive/{PROJECT_DIR}"
elif DRIVE_KIND == "shareddrive":
    assert SHARED_DRIVE_NAME, "SHARED_DRIVE_NAME を設定してください"
    DRIVE_BASE = f"/content/drive/Shareddrives/{SHARED_DRIVE_NAME}/{PROJECT_DIR}"
elif DRIVE_KIND == "custom":
    DRIVE_BASE = f"/content/drive/MyDrive/{PROJECT_DIR}"  # 必要に応じて書き換え
else:
    raise ValueError(f"DRIVE_KIND='{DRIVE_KIND}' は無効 (mydrive/shareddrive/custom)")

OUTPUT_BASE   = f"{DRIVE_BASE}/outputs"
USER_LORA_DIR = f"{DRIVE_BASE}/loras"          # 顔 LoRA 等をここに置く
UNIFIED_ROOT  = "/content/synbai_unified"
COMFY_DIR     = f"{UNIFIED_ROOT}/ComfyUI"
BUNDLE_NAME   = "unified_bridge_bundle.tar.zst"
COMFY_PORT    = 8188

# === ComfyUI バージョン（テストゲート） ===
# HEAD で開始 → 実機 L4 で yahuoku WF と HiDream WF の両成功を確認後にハッシュへピン。
# 873de5f（HiDream ノード無し）/ f8acd9c40（comfy_aimdo バグ）には戻さない。
COMFYUI_COMMIT = "HEAD"

# === カスタムノード（Z-Image 側で必要な 11。HiDream は native のみで 0） ===
CUSTOM_NODES = [
    "https://github.com/ltdrdata/ComfyUI-Manager",
    "https://github.com/ltdrdata/ComfyUI-Impact-Pack",
    "https://github.com/ltdrdata/ComfyUI-Impact-Subpack",       # Ultralytics 検出器 (FaceDetailer / SegmDetectorSEGS)
    "https://github.com/cubiq/ComfyUI_IPAdapter_plus",
    "https://github.com/1038lab/ComfyUI-RMBG",
    "https://github.com/adieyal/comfyui-dynamicprompts",         # ImpactWildcardProcessor 等
    "https://github.com/chflame163/ComfyUI_LayerStyle",
    "https://github.com/Fannovel16/comfyui_controlnet_aux",
    "https://github.com/Acly/comfyui-inpaint-nodes",
    "https://github.com/Jonseed/ComfyUI-Detail-Daemon",         # Detail Daemon（解剖ディテール / 低 cfg 追従↑）
    "https://github.com/rgthree/rgthree-comfy",
    "https://github.com/cubiq/ComfyUI_essentials",
    "https://github.com/WASasquatch/was-node-suite-comfyui",     # Text Concatenate (yahuoku WF)
]

# === モデル定義（Z-Image + HiDream を url/dest 統一形式で。aria2 で並列 DL） ===
# VAE ae.safetensors は両エンジン共用（1 ファイル）。
MODELS = {
    # ── Z-Image Turbo BF16 ──────────────────────────────────────────
    "z_image_turbo": {
        "enabled": True,
        "type": "separated",
        "description": "Z-Image Turbo BF16 (6B) + Qwen3 encoder + Flux VAE",
        "files": [
            {"url": "https://huggingface.co/Comfy-Org/z_image_turbo/resolve/main/split_files/diffusion_models/z_image_turbo_bf16.safetensors",
             "dest": "diffusion_models/z_image_turbo_bf16.safetensors"},
            {"url": "https://huggingface.co/Comfy-Org/z_image_turbo/resolve/main/split_files/text_encoders/qwen_3_4b.safetensors",
             "dest": "text_encoders/qwen_3_4b.safetensors"},
            {"url": "https://huggingface.co/Comfy-Org/z_image_turbo/resolve/main/split_files/vae/ae.safetensors",
             "dest": "vae/ae.safetensors"},
        ],
    },
    # ── HiDream-I1 Dev FP8（diffusion + text encoder ×4。VAE は上の ae を共用） ──
    "hidream_dev_fp8": {
        "enabled": True,
        "type": "separated",
        "description": "HiDream-I1 Dev FP8 + CLIP-L/G + T5-XXL fp8 + Llama3.1 8B fp8",
        "files": [
            {"url": "https://huggingface.co/Comfy-Org/HiDream-I1_ComfyUI/resolve/main/split_files/diffusion_models/hidream_i1_dev_fp8.safetensors",
             "dest": "diffusion_models/hidream_i1_dev_fp8.safetensors"},
            {"url": "https://huggingface.co/Comfy-Org/HiDream-I1_ComfyUI/resolve/main/split_files/text_encoders/clip_l_hidream.safetensors",
             "dest": "text_encoders/clip_l_hidream.safetensors"},
            {"url": "https://huggingface.co/Comfy-Org/HiDream-I1_ComfyUI/resolve/main/split_files/text_encoders/clip_g_hidream.safetensors",
             "dest": "text_encoders/clip_g_hidream.safetensors"},
            {"url": "https://huggingface.co/Comfy-Org/HiDream-I1_ComfyUI/resolve/main/split_files/text_encoders/t5xxl_fp8_e4m3fn_scaled.safetensors",
             "dest": "text_encoders/t5xxl_fp8_e4m3fn_scaled.safetensors"},
            {"url": "https://huggingface.co/Comfy-Org/HiDream-I1_ComfyUI/resolve/main/split_files/text_encoders/llama_3.1_8b_instruct_fp8_scaled.safetensors",
             "dest": "text_encoders/llama_3.1_8b_instruct_fp8_scaled.safetensors"},
        ],
    },
    # ── 🔞 NSFW 特化 Z-Image チェックポイント（差替の本命）。bridge cell4 _DIFFUSION_MODEL と一致 ──
    # Civitai mature/login-gated。enabled=True にするなら url を埋め CIVITAI_TOKEN を設定（または手動 Drive 配置）。
    "zimage_nsfw": {
        "enabled": False,
        "type": "separated",
        "description": "Z-Image Turbo NSFW [ZiT] (UNET 単体・差替ベース)",
        "files": [
            {"url": "https://civitai.com/api/download/models/REPLACE_WITH_VERSION_ID",
             "dest": "diffusion_models/zImageTurboNSFW_90.safetensors"},
        ],
    },
    # ── 🔞 男性器 LoRA(uncutpenis) / 爆乳スライダー LoRA。手動 Drive 配置(loras/)でも可 ──
    "zit_adult_loras": {
        "enabled": False,
        "type": "lora",
        "description": "uncutpenis(男性器) + Breast-Slider(爆乳) LoRA",
        "files": [
            {"url": "https://civitai.com/api/download/models/REPLACE_WITH_VERSION_ID",
             "dest": "loras/uncutpenis_ZIT_v4.2.safetensors"},
            {"url": "https://civitai.com/api/download/models/REPLACE_WITH_VERSION_ID",
             "dest": "loras/(ZIT)_Breast-Slider.safetensors"},
        ],
    },
    # ── ControlNet union（体位強制・ZImageFunControlnet 用）→ model_patches/ ──
    # ★ HF repo の実ファイル名を確認し URL を合わせること。bridge cell4 _CONTROLNET_UNION と一致必須。
    "zimage_controlnet_union": {
        "enabled": True,
        "type": "controlnet",
        "description": "Z-Image Turbo Fun ControlNet Union 2.1 (体位/depth/canny)",
        "files": [
            {"url": "https://huggingface.co/alibaba-pai/Z-Image-Turbo-Fun-Controlnet-Union/resolve/main/Z-Image-Turbo-Fun-Controlnet-Union-2.1-2602-8steps.safetensors",
             "dest": "model_patches/Z-Image-Turbo-Fun-Controlnet-Union-2.1-2602-8steps.safetensors"},
        ],
    },
}

enabled = [k for k, v in MODELS.items() if v["enabled"]]
print(f"✅ Drive:    {DRIVE_BASE}")
print(f"📦 Bundle:   {DRIVE_BASE}/{BUNDLE_NAME}")
print(f"🗂️  ComfyUI:  {COMFY_DIR}")
print(f"🎨 LoRA:     {USER_LORA_DIR}")
print(f"📌 Commit:   {COMFYUI_COMMIT}  (★実機で両エンジン確認後にピン)")
print(f"🧩 Nodes:    {len(CUSTOM_NODES)}")
print(f"🎨 Models:   {enabled}")
'''

# ====================================================================
# CELL 2 (GPU + Drive + clone ComfyUI@commit + custom nodes)
# ====================================================================
CELL2 = r'''# ── GPU 確認 & Drive マウント & ComfyUI/カスタムノード clone ──────────
get_ipython().system('nvidia-smi --query-gpu=name,memory.total --format=csv')
from google.colab import drive
import os, subprocess, sys, shutil

drive.mount('/content/drive')
if DRIVE_KIND == "shareddrive":
    sd_root = f"/content/drive/Shareddrives/{SHARED_DRIVE_NAME}"
    if not os.path.isdir(sd_root):
        parent = "/content/drive/Shareddrives"
        avail = sorted(os.listdir(parent)) if os.path.isdir(parent) else []
        raise RuntimeError(f"❌ 共有ドライブ '{SHARED_DRIVE_NAME}' が見つかりません。利用可能: {avail}")
os.makedirs(DRIVE_BASE, exist_ok=True)

# モデルは Drive に永続保存（bridge が /content へ copy する）
MODELS_DIR = f'{DRIVE_BASE}/ComfyUI/models'
os.makedirs(UNIFIED_ROOT, exist_ok=True)

print()
print(f'✅ Mounted: {DRIVE_BASE}')
print(f'📁 ComfyUI: {COMFY_DIR}  →  bundle → Drive')

# ── ComfyUI clone（/content/synbai_unified 配下） ──
if not os.path.isdir(f'{COMFY_DIR}/.git'):
    if os.path.exists(COMFY_DIR):
        shutil.rmtree(COMFY_DIR, ignore_errors=True)
    print('🔽 ComfyUI clone 中...')
    rc = subprocess.run(['git', 'clone', 'https://github.com/comfyanonymous/ComfyUI', COMFY_DIR], text=True).returncode
    if rc != 0:
        raise RuntimeError(f'❌ git clone 失敗 (exit={rc})')
    print('✅ clone 完了')
else:
    print('⏭️  ComfyUI 既存（スキップ）')

# commit 固定（HEAD ならピン解除のまま最新。fetch 失敗は警告のみ）
gf = subprocess.run(['git', 'fetch', '--all', '--tags', '-q'], cwd=COMFY_DIR)
if gf.returncode != 0:
    print('⚠️  git fetch 失敗（ネットワーク不可）— ローカル commit で checkout を試みます')
gc = subprocess.run(['git', 'checkout', '-f', COMFYUI_COMMIT], cwd=COMFY_DIR, capture_output=True, text=True)
if gc.returncode != 0:
    raise RuntimeError(f'❌ git checkout -f {COMFYUI_COMMIT} 失敗:\n{gc.stderr[-500:]}')
print(f'📌 Commit fixed: {COMFYUI_COMMIT}')

# モデルサブフォルダ作成（Drive 側）
for sub in ['diffusion_models', 'text_encoders', 'vae', 'checkpoints', 'loras', 'clip', 'ultralytics', 'model_patches']:
    os.makedirs(f'{MODELS_DIR}/{sub}', exist_ok=True)
os.makedirs(USER_LORA_DIR, exist_ok=True)

# ComfyUI 依存
print()
print('📦 ComfyUI 依存 install...')
subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', '-r', f'{COMFY_DIR}/requirements.txt'], text=True)

# ── カスタムノード clone ──
cn_dir = f'{COMFY_DIR}/custom_nodes'
os.makedirs(cn_dir, exist_ok=True)
failures = []
for url in CUSTOM_NODES:
    name = url.rstrip('/').split('/')[-1].replace('.git', '')
    target = f'{cn_dir}/{name}'
    if os.path.isdir(f'{target}/.git'):
        print(f'⏭️  {name}')
        continue
    if os.path.exists(target):
        shutil.rmtree(target, ignore_errors=True)
    rc = subprocess.run(['git', 'clone', '-q', url, target]).returncode
    if rc == 0:
        # requirements を best-effort install
        req = f'{target}/requirements.txt'
        if os.path.exists(req):
            subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', '-r', req], text=True)
        print(f'✅ {name}')
    else:
        print(f'⚠️  {name} clone 失敗 (exit={rc})')
        failures.append(name)

if failures:
    print(f'\n🚨 clone 失敗 {len(failures)} 件: {failures}（再実行で自動リトライ）')
else:
    print('\n✅ カスタムノード導入完了')
'''

# ====================================================================
# CELL 3 (model DL aria2 + YOLO)  — Z-Image setup cell3 を踏襲
# ====================================================================
CELL3 = r'''# ── モデル DL (aria2 並列、既存スキップ) + YOLO（モザイク用） ──────────
import os, subprocess

if subprocess.run(['which', 'aria2c'], capture_output=True).returncode != 0:
    print('📦 aria2 をインストール中...')
    ai = subprocess.run(['apt-get', '-qq', 'install', '-y', 'aria2'], text=True)
    if ai.returncode != 0:
        raise RuntimeError(f'❌ aria2 インストール失敗 (exit={ai.returncode})')
    print('✅ aria2 インストール完了')

models_root = MODELS_DIR
for sub in ['diffusion_models', 'text_encoders', 'vae', 'checkpoints', 'loras', 'clip', 'model_patches']:
    os.makedirs(f'{models_root}/{sub}', exist_ok=True)

# Civitai mature/login-gated モデル用トークン（任意）。設定時は aria2 に Authorization ヘッダ付与。
CIVITAI_TOKEN = ''
try:
    from google.colab import userdata as _ud
    CIVITAI_TOKEN = _ud.get('CIVITAI_TOKEN') or ''
except Exception:
    CIVITAI_TOKEN = os.environ.get('CIVITAI_TOKEN', '')

def dl(url, dest):
    full = f'{models_root}/{dest}'
    d, fname = os.path.dirname(full), os.path.basename(full)
    os.makedirs(d, exist_ok=True)
    aria2_tmp = full + '.aria2'
    completed = (os.path.exists(full) and not os.path.exists(aria2_tmp) and os.path.getsize(full) > 1_000_000)
    if completed:
        print(f'   ⏭️  {fname} ({os.path.getsize(full)//1024//1024} MB)')
        return
    print(f'   🔁 再開: {fname}' if (os.path.exists(full) and os.path.exists(aria2_tmp)) else f'   🔽 {fname}')
    _cmd = [
        'aria2c', '-x', '16', '-s', '16', '-k', '1M',
        '--summary-interval=15', '--console-log-level=warn',
        '--continue=true', '--allow-overwrite=true', '--auto-file-renaming=false',
    ]
    if CIVITAI_TOKEN and 'civitai.com' in url:
        _cmd += ['--header', f'Authorization: Bearer {CIVITAI_TOKEN}']
    _cmd += ['-d', d, '-o', fname, url]
    rc = subprocess.run(_cmd).returncode
    if rc != 0:
        print(f'   ⚠️  aria2 exit={rc} — {fname} (再実行で続きから DL)')

for key, m in MODELS.items():
    if not m['enabled']:
        continue
    print()
    print(f'📦 {key} — {m["description"]}')
    for f in m['files']:
        dl(f['url'], f['dest'])

print()
# ── Ultralytics YOLO（Detailer 用 face/person + モザイク用 Pussy/Penis） ──
print('🔍 YOLO モデル DL...')
try:
    from huggingface_hub import hf_hub_download as _hf_dl
    import shutil as _shutil_y
    for _fn, _sub in [('face_yolov8m.pt', 'bbox'), ('person_yolov8m-seg.pt', 'segm'), ('hand_yolov8s.pt', 'bbox')]:
        _dst_dir = os.path.join(models_root, 'ultralytics', _sub)
        os.makedirs(_dst_dir, exist_ok=True)
        _dst = os.path.join(_dst_dir, _fn)
        if os.path.exists(_dst) and os.path.getsize(_dst) > 1_000_000:
            print(f'   ⏭️  {_fn} 既存')
        else:
            print(f'   🔽 {_fn}...')
            _cached = _hf_dl(repo_id='Bingsu/adetailer', filename=_fn)
            _shutil_y.copy2(_cached, _dst)
            print(f'   ✅ {_fn}')
except Exception as _e:
    print(f'   ⚠️  YOLO DL 失敗: {str(_e)[:200]}（setup 再実行で再試行）')

_ultra_bbox_dir = os.path.join(models_root, 'ultralytics', 'bbox')
os.makedirs(_ultra_bbox_dir, exist_ok=True)
for _yname in ('Pussy.pt', 'Penis.pt'):
    _dest = os.path.join(_ultra_bbox_dir, _yname)
    if os.path.exists(_dest) and os.path.getsize(_dest) > 1_000_000:
        print(f'   ⏭️  {_yname} 既存スキップ ({os.path.getsize(_dest)//1024} KB)')
        continue
    try:
        from huggingface_hub import hf_hub_download as _hf_dl2
        import shutil as _shutil2
        _src = _hf_dl2(repo_id='thatsca145/nsfw_yolos', filename=_yname)
        _shutil2.copy2(_src, _dest)
        print(f'   ✅ {_yname} DL → {_dest}')
    except Exception as _e2:
        print(f'   ⚠️  {_yname} DL 失敗: {str(_e2)[:200]}（モザイクは検出器が無い分だけ縮退）')
print('✅ モデル DL 完了')
'''

# ====================================================================
# CELL 4 (WF JSON 配置 + bundle 作成)
# ====================================================================
_embed_lines = []
for _name in ['yahuoku2.json', 'yahuoku3.json', 'z_image_turbo_official.json',
              'synbai_hidream_official.json', 'synbai_hidream_lora.json']:
    _embed_lines.append("    %r: %r," % (_name, _wf_compact[_name]))
_WF_EMBED_BLOCK = "_WF_EMBED = {\n" + "\n".join(_embed_lines) + "\n}\n"

CELL4 = (r'''# ── ワークフロー JSON 配置 + bundle 作成 ──────────────────────────
import os, json, subprocess, shutil

_WF_DIR = f'{COMFY_DIR}/user/default/workflows'
os.makedirs(_WF_DIR, exist_ok=True)

''' + _WF_EMBED_BLOCK + r'''
for _fn, _txt in _WF_EMBED.items():
    _obj = json.loads(_txt)                 # 妥当性確認
    with open(os.path.join(_WF_DIR, _fn), 'w', encoding='utf-8') as _f:
        json.dump(_obj, _f, ensure_ascii=False)
    print(f'✅ WF 配置: {_fn} ({len(_txt)} bytes)')

# bridge が実行時に読む yahuoku2/3.json の存在を assert
for _need in ('yahuoku2.json', 'yahuoku3.json'):
    _p = os.path.join(_WF_DIR, _need)
    assert os.path.exists(_p), f'❌ {_need} が配置されていません'
print('✅ yahuoku2/3.json 配置確認')

# ── zstd 確認（tar --zstd に必須） ──
if subprocess.run(['which', 'zstd'], capture_output=True).returncode != 0:
    print('📦 zstd インストール中...')
    subprocess.run(['apt-get', '-qq', 'install', '-y', 'zstd'], check=True)

# ── bundle 作成（ComfyUI コードのみ。models/.git/__pycache__ 除外） ──
_bundle_path = f'{DRIVE_BASE}/{BUNDLE_NAME}'
print(f'\n📦 bundle 作成中: {_bundle_path}')
_res = subprocess.run([
    'tar', '--zstd', '-cf', _bundle_path,
    '--exclude=ComfyUI/models', '--exclude=ComfyUI/.git',
    '--exclude=ComfyUI/output', '--exclude=ComfyUI/input',
    '--exclude=*/__pycache__', '--exclude=*/.git',
    '-C', UNIFIED_ROOT, 'ComfyUI',
], capture_output=True, text=True)
if _res.returncode != 0:
    raise RuntimeError(f'❌ bundle 作成失敗 (exit={_res.returncode})\n--- tar stderr ---\n{_res.stderr[-1200:]}')

_sz = os.path.getsize(_bundle_path) // 1024 // 1024
print(f'✅ bundle 完成: {_bundle_path} ({_sz} MB)')
print('\n🎉 セットアップ完了。次は synbai_discord_bridge_unified.ipynb を開く。')
print('   ★ COMFYUI_COMMIT="HEAD" で開始 → 実機で yahuoku WF と HiDream WF の両成功を確認後にハッシュへピン。')
''')

# ====================================================================
# ノート組み立て + 検証
# ====================================================================
def md_cell(src):
    return {"cell_type": "markdown", "metadata": {}, "source": src.splitlines(keepends=True)}

def code_cell(src):
    return {"cell_type": "code", "metadata": {}, "execution_count": None,
            "outputs": [], "source": src.splitlines(keepends=True)}

nb = {
    "cells": [md_cell(CELL0_MD), code_cell(CELL1), code_cell(CELL2), code_cell(CELL3), code_cell(CELL4)],
    "metadata": {
        "accelerator": "GPU",
        "colab": {"provenance": [], "gpuType": "L4"},
        "kernelspec": {"display_name": "Python 3", "name": "python3"},
        "language_info": {"name": "python"},
    },
    "nbformat": 4,
    "nbformat_minor": 0,
}

# 各 code cell を構文検証（top-level await 許可）
for i, c in enumerate(nb['cells']):
    if c['cell_type'] == 'code':
        src = ''.join(c['source'])
        compile(src, f'<cell{i}>', 'exec', flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)

with open(OUT, 'w', encoding='utf-8') as f:
    json.dump(nb, f, ensure_ascii=False, indent=1)

# 二重確認
nb2 = json.load(open(OUT, encoding='utf-8'))
assert len(nb2['cells']) == 5
for i, c in enumerate(nb2['cells']):
    if c['cell_type'] == 'code':
        compile(''.join(c['source']), f'<v{i}>', 'exec', flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
# WF 埋め込みが cell4 上で eval → json.loads 可能か（埋め込みエスケープ破損の再発防止）
_src4 = ''.join(nb2['cells'][4]['source'])
_ns = {}
exec(_WF_EMBED_BLOCK, _ns)              # cell4 と同じ _WF_EMBED 辞書を構築
assert set(_ns['_WF_EMBED']) == set(_WF_SOURCES), 'cell4 _WF_EMBED のキー不一致'
for _n, _txt in _ns['_WF_EMBED'].items():
    _o = json.loads(_txt)              # cell4 が実行時に行う検証を gen 時に先取り
    assert _o == json.loads(_wf_compact[_n]), f'{_n} 埋め込みが元 JSON と不一致（エスケープ破損）'
    assert f"{_n!r}:" in _src4, f'{_n} が cell4 に埋め込まれていない'
print(f'OK: {OUT} 生成・検証完了（{len(nb2["cells"])} cells, WF {len(_WF_SOURCES)} 本 eval+json.loads 検証 pass）')
