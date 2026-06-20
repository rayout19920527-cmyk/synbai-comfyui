#!/usr/bin/env python3
"""チェックポイント選択強化 + 解剖学的精度向上パッチ

Cell 4 に 9 箇所の修正を適用する:

P1-A. _pick_default_ckpt() をスコアベース優先度システムに置換
P1-B. AVAILABLE_CKPTS から非 ZIT モデル（hidream 等）を除外
P1-C. _auto_tune_for_ckpt() に diving 検出を追加
P1-D. 起動レポートに精度タグ（fp8/fp16）と fp8 警告を追加
P2-A. speed_mode 既定を 1→0 に変更（Detailer 有効化）
P2-B. _ANATOMY_CLAUSE に指の長さ勾配を追加
P2-C. Node 71 FaceDetailer の negative を ['7',0]→['78',0] に変更
P2-D. Node 78 negative プロンプトを整理（mosaic/blur/skin 除去、missing 追加）
P2-E. Node 81 手 Detailer の bbox_dilation を 10→15 に増加
"""
import json, ast, sys

NB_PATH = 'synbai_discord_bridge.ipynb'

with open(NB_PATH, encoding='utf-8') as f:
    nb = json.load(f)

# ════════════════════════════════════════════════════════════════
# Cell 4 のみ操作
# ════════════════════════════════════════════════════════════════
src4 = ''.join(nb['cells'][4]['source'])
orig4 = src4

# ── P1-A: _pick_default_ckpt() をスコアベースに置換 ───────────────
OLD_P1A = (
    "def _pick_default_ckpt():\n"
    '    """diffusion_models/ から haruki優先→NSFW→素モデルの順でスキャン"""\n'
    "    dm_dir = f'{_MODELS_DIR}/diffusion_models'\n"
    "    if not _os4.path.isdir(dm_dir):\n"
    "        return _DIFFUSION_MODEL_FALLBACK\n"
    "    files = [f for f in _os4.listdir(dm_dir) if f.endswith('.safetensors')]\n"
    "    for f in files:\n"
    "        if 'haruki' in f.lower():\n"
    "            return f\n"
    "    if _DIFFUSION_MODEL_PREFERRED in files:\n"
    "        return _DIFFUSION_MODEL_PREFERRED\n"
    "    if _DIFFUSION_MODEL_FALLBACK in files:\n"
    "        return _DIFFUSION_MODEL_FALLBACK\n"
    "    return files[0] if files else _DIFFUSION_MODEL_FALLBACK"
)

NEW_P1A = (
    "_NON_ZIT_PATTERNS = ('hidream',)\n"
    "\n"
    "def _pick_default_ckpt():\n"
    '    """diffusion_models/ からスコアベースで最適チェックポイントを選択"""\n'
    "    dm_dir = f'{_MODELS_DIR}/diffusion_models'\n"
    "    if not _os4.path.isdir(dm_dir):\n"
    "        return _DIFFUSION_MODEL_FALLBACK\n"
    "    files = [f for f in _os4.listdir(dm_dir)\n"
    "             if f.endswith('.safetensors')\n"
    "             and not any(p in f.lower() for p in _NON_ZIT_PATTERNS)]\n"
    "    if not files:\n"
    "        return _DIFFUSION_MODEL_FALLBACK\n"
    "    def _score(name):\n"
    "        low = name.lower()\n"
    "        sz = _os4.path.getsize(f'{dm_dir}/{name}')\n"
    "        is_fp16 = sz > 8_000_000_000\n"
    "        if 'haruki' in low:\n"
    "            tier = 0 if is_fp16 else 2\n"
    "        elif 'diving' in low:\n"
    "            tier = 1 if is_fp16 else 3\n"
    "        elif name == _DIFFUSION_MODEL_PREFERRED:\n"
    "            tier = 4\n"
    "        elif name == _DIFFUSION_MODEL_FALLBACK:\n"
    "            tier = 5\n"
    "        else:\n"
    "            tier = 6\n"
    "        return (tier, not is_fp16, name)\n"
    "    files.sort(key=_score)\n"
    "    return files[0]"
)

assert src4.count(OLD_P1A) == 1, f'P1-A: 期待 1 件だが {src4.count(OLD_P1A)} 件'
src4 = src4.replace(OLD_P1A, NEW_P1A)
print("P1-A: _pick_default_ckpt() をスコアベース優先度システムに置換")

# ── P1-B: AVAILABLE_CKPTS から非 ZIT モデルを除外 ────────────────
OLD_P1B = (
    "AVAILABLE_CKPTS = []\n"
    "_dm_scan = f'{_MODELS_DIR}/diffusion_models'\n"
    "if _os4.path.isdir(_dm_scan):\n"
    "    AVAILABLE_CKPTS = sorted([f for f in _os4.listdir(_dm_scan) if f.endswith('.safetensors')])"
)

NEW_P1B = (
    "AVAILABLE_CKPTS = []\n"
    "_dm_scan = f'{_MODELS_DIR}/diffusion_models'\n"
    "if _os4.path.isdir(_dm_scan):\n"
    "    AVAILABLE_CKPTS = sorted([f for f in _os4.listdir(_dm_scan)\n"
    "                              if f.endswith('.safetensors')\n"
    "                              and not any(p in f.lower() for p in _NON_ZIT_PATTERNS)])"
)

assert src4.count(OLD_P1B) == 1, f'P1-B: 期待 1 件だが {src4.count(OLD_P1B)} 件'
src4 = src4.replace(OLD_P1B, NEW_P1B)
print("P1-B: AVAILABLE_CKPTS から非 ZIT モデルを除外")

# ── P1-C: _auto_tune_for_ckpt() に diving 検出を追加 ────────────
OLD_P1C = (
    "def _auto_tune_for_ckpt(ckpt_name):\n"
    "    if 'haruki' in ckpt_name.lower():\n"
    "        if PROMPT_TUNING.get('lora33_strength', 0) < 1.0:\n"
    "            PROMPT_TUNING['lora33_strength'] = 1.0\n"
    "            print(f'  [auto-tune] haruki 検出 → lora33_strength=1.0')\n"
    "\n"
    "_auto_tune_for_ckpt(_DIFFUSION_MODEL)"
)

NEW_P1C = (
    "def _auto_tune_for_ckpt(ckpt_name):\n"
    "    low = ckpt_name.lower()\n"
    "    if 'haruki' in low or 'diving' in low:\n"
    "        if PROMPT_TUNING.get('lora33_strength', 0) < 1.0:\n"
    "            PROMPT_TUNING['lora33_strength'] = 1.0\n"
    "            _tag = 'haruki' if 'haruki' in low else 'diving'\n"
    "            print(f'  [auto-tune] {_tag} 検出 → lora33_strength=1.0')\n"
    "\n"
    "_auto_tune_for_ckpt(_DIFFUSION_MODEL)"
)

assert src4.count(OLD_P1C) == 1, f'P1-C: 期待 1 件だが {src4.count(OLD_P1C)} 件'
src4 = src4.replace(OLD_P1C, NEW_P1C)
print("P1-C: _auto_tune_for_ckpt() に diving 検出を追加")

# ── P1-D: 起動レポートに精度タグと fp8 警告を追加 ────────────────
OLD_P1D = (
    '# ── R1-R4 起動レポート ─────────────────────────────────────────────\n'
    "print(f'  [起動] model={_DIFFUSION_MODEL}, ckpts={len(AVAILABLE_CKPTS)}, CN={\"ON\" if _CONTROLNET_AVAILABLE else \"OFF\"}')\n"
    "_male_ok = _os4.path.exists(f'{_MODELS_DIR}/loras/{_LORA_MALE}')\n"
    "_breast_ok = _os4.path.exists(f'{_MODELS_DIR}/loras/{_LORA_BREAST}')\n"
    "print(f'  [LoRA] male={\"✅\" if _male_ok else \"❌\"}, breast={\"✅\" if _breast_ok else \"❌\"}')"
)

NEW_P1D = (
    '# ── R1-R4 起動レポート ─────────────────────────────────────────────\n'
    "_dm_sz = _os4.path.getsize(f'{_MODELS_DIR}/diffusion_models/{_DIFFUSION_MODEL}') if _os4.path.exists(f'{_MODELS_DIR}/diffusion_models/{_DIFFUSION_MODEL}') else 0\n"
    "_prec_tag = 'fp8' if _dm_sz <= 8_000_000_000 else 'fp16/bf16'\n"
    "print(f'  [起動] model={_DIFFUSION_MODEL} ({_prec_tag}), ckpts={len(AVAILABLE_CKPTS)}, CN={\"ON\" if _CONTROLNET_AVAILABLE else \"OFF\"}')\n"
    "if _prec_tag == 'fp8':\n"
    "    print(f'  ⚠️  fp8 チェックポイント検出 — fp16/bf16 より品質が低下する可能性があります')\n"
    "_male_ok = _os4.path.exists(f'{_MODELS_DIR}/loras/{_LORA_MALE}')\n"
    "_breast_ok = _os4.path.exists(f'{_MODELS_DIR}/loras/{_LORA_BREAST}')\n"
    "print(f'  [LoRA] male={\"✅\" if _male_ok else \"❌\"}, breast={\"✅\" if _breast_ok else \"❌\"}')"
)

assert src4.count(OLD_P1D) == 1, f'P1-D: 期待 1 件だが {src4.count(OLD_P1D)} 件'
src4 = src4.replace(OLD_P1D, NEW_P1D)
print("P1-D: 起動レポートに精度タグ（fp8/fp16）と fp8 警告を追加")

# ── P2-A: speed_mode 既定を 1→0 に変更 ──────────────────────────
OLD_P2A = (
    "    'speed_mode':      1,\n"
    "    'japanese_style':  1,\n"
    "}"
)

NEW_P2A = (
    "    'speed_mode':      0,\n"
    "    'japanese_style':  1,\n"
    "}"
)

assert src4.count(OLD_P2A) == 1, f'P2-A: 期待 1 件だが {src4.count(OLD_P2A)} 件'
src4 = src4.replace(OLD_P2A, NEW_P2A)
print("P2-A: speed_mode 既定を 1→0 に変更（Detailer 有効化）")

# ── P2-B: _ANATOMY_CLAUSE に指の長さ勾配を追加 ──────────────────
OLD_P2B = (
    "_ANATOMY_CLAUSE = ('Anatomically correct human body with natural proportions, '\n"
    "                   'five fingers on each hand, symmetric limbs, '\n"
    "                   'proper joint articulation, intact clothing with '\n"
    "                   'correct fabric draping, no extra or fused body parts.')"
)

NEW_P2B = (
    "_ANATOMY_CLAUSE = ('Anatomically correct human body with natural proportions, '\n"
    "                   'exactly five fingers with correct length graduation, '\n"
    "                   'thumb shortest, middle finger longest, symmetric limbs, '\n"
    "                   'proper joint articulation, no extra or fused body parts.')"
)

assert src4.count(OLD_P2B) == 1, f'P2-B: 期待 1 件だが {src4.count(OLD_P2B)} 件'
src4 = src4.replace(OLD_P2B, NEW_P2B)
print("P2-B: _ANATOMY_CLAUSE に指の長さ勾配を追加")

# ── P2-C: Node 71 FaceDetailer の negative を ['78',0] に変更 ────
OLD_P2C = (
    "'positive': ['6', 0], 'negative': ['7', 0],\n"
    "                              'bbox_detector': ['70', 0],"
)

NEW_P2C = (
    "'positive': ['6', 0], 'negative': ['78', 0],\n"
    "                              'bbox_detector': ['70', 0],"
)

assert src4.count(OLD_P2C) == 1, f'P2-C: 期待 1 件だが {src4.count(OLD_P2C)} 件'
src4 = src4.replace(OLD_P2C, NEW_P2C)
print("P2-C: Node 71 FaceDetailer の negative を ['7',0]→['78',0] に変更")

# ── P2-D: Node 78 negative プロンプトを整理 ──────────────────────
OLD_P2D = (
    "wf['78'] = {'class_type': 'CLIPTextEncode',\n"
    "                    'inputs': {'clip': ['46', 1],\n"
    "                               'text': ('deformed genitals, malformed anatomy, extra fingers, mutated hand, '\n"
    "                                        'fused digits, censored, mosaic, pixelated, blurry, low quality, '\n"
    "                                        'jpeg artifacts, watermark, text, signature, '\n"
    "                                        'unrealistic skin, plastic skin, '\n"
    "                                        'multiple navels, distorted limbs, '\n"
    "                                        'futanari, woman with penis, female with penis, '\n"
    "                                        'caucasian, western face, white woman')}}"
)

NEW_P2D = (
    "wf['78'] = {'class_type': 'CLIPTextEncode',\n"
    "                    'inputs': {'clip': ['46', 1],\n"
    "                               'text': ('deformed genitals, malformed anatomy, extra fingers, missing fingers, '\n"
    "                                        'mutated hand, fused digits, extra limbs, missing limbs, '\n"
    "                                        'multiple navels, distorted limbs, extra nipples, '\n"
    "                                        'futanari, woman with penis, female with penis, '\n"
    "                                        'caucasian, western face, white woman')}}"
)

assert src4.count(OLD_P2D) == 1, f'P2-D: 期待 1 件だが {src4.count(OLD_P2D)} 件'
src4 = src4.replace(OLD_P2D, NEW_P2D)
print("P2-D: Node 78 negative プロンプトを整理（mosaic/blur/skin 除去、missing 追加）")

# ── P2-E: Node 81 手 Detailer の bbox_dilation を 10→15 に増加 ──
OLD_P2E = (
    "'denoise': t.get('detailer_hand_denoise', 0.40),\n"
    "                                   'feather': 40,\n"
    "                                   'noise_mask': False, 'force_inpaint': False,\n"
    "                                   'bbox_threshold': 0.5, 'bbox_dilation': 10, 'bbox_crop_factor': 3.0,"
)

NEW_P2E = (
    "'denoise': t.get('detailer_hand_denoise', 0.40),\n"
    "                                   'feather': 40,\n"
    "                                   'noise_mask': False, 'force_inpaint': False,\n"
    "                                   'bbox_threshold': 0.5, 'bbox_dilation': 15, 'bbox_crop_factor': 3.0,"
)

assert src4.count(OLD_P2E) == 1, f'P2-E: 期待 1 件だが {src4.count(OLD_P2E)} 件'
src4 = src4.replace(OLD_P2E, NEW_P2E)
print("P2-E: Node 81 手 Detailer の bbox_dilation を 10→15 に増加")

# ════════════════════════════════════════════════════════════════
# Cell 4 書き戻し
# ════════════════════════════════════════════════════════════════
nb['cells'][4]['source'] = src4.split('\n')
nb['cells'][4]['source'] = [line + '\n' for line in nb['cells'][4]['source']]
if nb['cells'][4]['source']:
    nb['cells'][4]['source'][-1] = nb['cells'][4]['source'][-1].rstrip('\n')

# AST 検証 cell 4 のみ（他セルには !nvidia-smi 等のマジックがある）
ast.parse(src4)
print("Cell 4 AST OK")

# ════════════════════════════════════════════════════════════════
# 書き出し + 全体検証
# ════════════════════════════════════════════════════════════════
with open(NB_PATH, 'w', encoding='utf-8') as f:
    json.dump(nb, f, ensure_ascii=False, indent=1)

# 再読み込みして JSON + AST 検証
nb2 = json.load(open(NB_PATH, encoding='utf-8'))
ast.parse(''.join(nb2['cells'][4]['source']))
print("全体 JSON + AST 検証 OK")

c4_delta = len(src4.splitlines()) - len(orig4.splitlines())
print(f"Cell 4: {c4_delta:+d} 行")
print(f"修正箇所: P1-A〜P1-D, P2-A〜P2-E 計 9 箇所")
