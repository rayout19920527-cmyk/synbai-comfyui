#!/usr/bin/env python3
"""画像品質改善パッチ v1

3つの問題を修正:
1. 解剖学的破綻 → _ANATOMY_CLAUSE 強化
2. 日本ぽくない衣装 → _JAPANESE_STYLE_CLAUSE 新設 + _CHAT_SYSTEM ガイダンス
3. Detailer 枠 → speed_mode 既定を 0→1（Detailer 既定 OFF）
"""
import json, ast, sys

NB_PATH = 'synbai_discord_bridge.ipynb'

with open(NB_PATH, encoding='utf-8') as f:
    nb = json.load(f)

# ════════════════════════════════════════════════════════════════
# Cell 4: プロンプトテンプレート・WF ビルダー
# ════════════════════════════════════════════════════════════════
src4 = ''.join(nb['cells'][4]['source'])
orig4 = src4

# ── A1. _ANATOMY_CLAUSE 強化 ──────────────────────────────────
OLD_ANATOMY = (
    "_ANATOMY_CLAUSE = ('Anatomically correct proportions, natural body shape, '\n"
    "                   'intact clothing with correct fabric folds, '\n"
    "                   'accurate fingers, proper limb joints, no warped fabric.')\n"
)
NEW_ANATOMY = (
    "_ANATOMY_CLAUSE = ('Anatomically correct human body with natural proportions, '\n"
    "                   'five fingers on each hand, symmetric limbs, '\n"
    "                   'proper joint articulation, intact clothing with '\n"
    "                   'correct fabric draping, no extra or fused body parts.')\n"
)
assert OLD_ANATOMY in src4, "A1: OLD_ANATOMY not found"
assert src4.count(OLD_ANATOMY) == 1, f"A1: {src4.count(OLD_ANATOMY)} matches"
src4 = src4.replace(OLD_ANATOMY, NEW_ANATOMY)
print("✅ A1: _ANATOMY_CLAUSE 強化")

# ── A2. _JAPANESE_STYLE_CLAUSE 新設（_PHOTOREAL_CLAUSE 定義の直後）──
OLD_PHOTOREAL_DEF = (
    "_PHOTOREAL_CLAUSE = ('amateur smartphone photo, photorealistic, natural daylight, '\n"
    "                     'true-to-life skin texture, slight sensor noise, '\n"
    "                     'not illustration, not 3d render, not anime')\n"
)
NEW_PHOTOREAL_DEF = (
    "_PHOTOREAL_CLAUSE = ('amateur smartphone photo, photorealistic, natural daylight, '\n"
    "                     'true-to-life skin texture, slight sensor noise, '\n"
    "                     'not illustration, not 3d render, not anime')\n"
    "\n"
    "_JAPANESE_STYLE_CLAUSE = ('realistic Japanese-style clothing with authentic fabric textures '\n"
    "                          'and natural fit, in a genuine Japanese interior or location, '\n"
    "                          'not cosplay, not costume-like, not anime-inspired.')\n"
)
assert OLD_PHOTOREAL_DEF in src4, "A2: OLD_PHOTOREAL_DEF not found"
assert src4.count(OLD_PHOTOREAL_DEF) == 1, f"A2: {src4.count(OLD_PHOTOREAL_DEF)} matches"
src4 = src4.replace(OLD_PHOTOREAL_DEF, NEW_PHOTOREAL_DEF)
print("✅ A2: _JAPANESE_STYLE_CLAUSE 新設")

# ── A3. _make_yahuoku_wf に japanese_style 注入 ───────────────
OLD_PHOTOREAL_INJECT = (
    "    if t.get('photoreal', 1):\n"
    "        prefix = prefix.rstrip('. ') + '. ' + _PHOTOREAL_CLAUSE + '. '\n"
)
NEW_PHOTOREAL_INJECT = (
    "    if t.get('photoreal', 1):\n"
    "        prefix = prefix.rstrip('. ') + '. ' + _PHOTOREAL_CLAUSE + '. '\n"
    "    if t.get('japanese_style', 1):\n"
    "        prefix = prefix.rstrip('. ') + '. ' + _JAPANESE_STYLE_CLAUSE + '. '\n"
)
assert OLD_PHOTOREAL_INJECT in src4, "A3: OLD_PHOTOREAL_INJECT not found"
assert src4.count(OLD_PHOTOREAL_INJECT) == 1, f"A3: {src4.count(OLD_PHOTOREAL_INJECT)} matches"
src4 = src4.replace(OLD_PHOTOREAL_INJECT, NEW_PHOTOREAL_INJECT)
print("✅ A3: _make_yahuoku_wf に japanese_style 注入追加")

# ── A4. PROMPT_TUNING: speed_mode 0→1 + japanese_style 追加 ──
OLD_SPEED = "\n    'speed_mode':      0,\n}\n"
NEW_SPEED = "\n    'speed_mode':      1,\n    'japanese_style':  1,\n}\n"
assert OLD_SPEED in src4, "A4: OLD_SPEED not found"
assert src4.count(OLD_SPEED) == 1, f"A4: {src4.count(OLD_SPEED)} matches"
src4 = src4.replace(OLD_SPEED, NEW_SPEED)
print("✅ A4: PROMPT_TUNING speed_mode=1, japanese_style=1")

# 書き戻し cell 4
nb['cells'][4]['source'] = src4.split('\n')
nb['cells'][4]['source'] = [line + '\n' for line in nb['cells'][4]['source']]
if nb['cells'][4]['source']:
    nb['cells'][4]['source'][-1] = nb['cells'][4]['source'][-1].rstrip('\n')

# AST 検証 cell 4
ast.parse(src4)
print("✅ Cell 4 AST OK")

# ════════════════════════════════════════════════════════════════
# Cell 5: ヘルパー・会話エンジン
# ════════════════════════════════════════════════════════════════
src5 = ''.join(nb['cells'][5]['source'])
orig5 = src5

# ── B1. _TUNE_RANGE に japanese_style 追加 ────────────────────
OLD_TUNE_END = "    'speed_mode': (0, 1),\n}\n"
NEW_TUNE_END = "    'speed_mode': (0, 1),\n    'japanese_style': (0, 1),\n}\n"
assert OLD_TUNE_END in src5, "B1: OLD_TUNE_END not found"
assert src5.count(OLD_TUNE_END) == 1, f"B1: {src5.count(OLD_TUNE_END)} matches"
src5 = src5.replace(OLD_TUNE_END, NEW_TUNE_END)
print("✅ B1: _TUNE_RANGE に japanese_style 追加")

# ── B2. _CHAT_SYSTEM に【衣装のリアリティ指針】追加 ───────────
# 挿入位置: 【日本の日常背景】ブロック終了後の空行2つ と 【性行為】の間
INSERT_BEFORE = "    '【性行為・性的構図の scene_type 使い分け】\\n'\n"
assert INSERT_BEFORE in src5, "B2: INSERT_BEFORE anchor not found"
assert src5.count(INSERT_BEFORE) == 1, f"B2: {src5.count(INSERT_BEFORE)} matches"

COSTUME_GUIDE = (
    "    '【衣装のリアリティ指針（重要）】\\n'\n"
    "    'costume_pool の衣装は「日本で実際に着る衣服」のリアルな描写を心がけること。\\n'\n"
    "    '  NG: コスプレ衣装（ビニール素材・過度な装飾・非現実な配色・アニメ風）\\n'\n"
    "    '  OK: 実在する日本の衣服の素材感と正確な着方\\n'\n"
    "    '  → fabric texture（cotton, silk, polyester, lace 等）と fit（loose, snug, tailored）を必ず書く。\\n'\n"
    "    '  → 「white nurse uniform」ではなく「white cotton nurse uniform with realistic wrinkles, '\n"
    "    'slightly loose fit, name badge pinned to chest pocket」のように具体的に。\\n'\n"
    "    '  → 背景も同様: 素材・照明・日本的特徴を具体的に書く。\\n'\n"
    "    '\\n'\n"
)

src5 = src5.replace(INSERT_BEFORE, COSTUME_GUIDE + INSERT_BEFORE)
print("✅ B2: _CHAT_SYSTEM に【衣装のリアリティ指針】追加")

# 書き戻し cell 5
nb['cells'][5]['source'] = src5.split('\n')
nb['cells'][5]['source'] = [line + '\n' for line in nb['cells'][5]['source']]
if nb['cells'][5]['source']:
    nb['cells'][5]['source'][-1] = nb['cells'][5]['source'][-1].rstrip('\n')

# AST 検証 cell 5
ast.parse(src5)
print("✅ Cell 5 AST OK")

# ════════════════════════════════════════════════════════════════
# 書き出し + 全体検証
# ════════════════════════════════════════════════════════════════
with open(NB_PATH, 'w', encoding='utf-8') as f:
    json.dump(nb, f, ensure_ascii=False, indent=1)

nb2 = json.load(open(NB_PATH, encoding='utf-8'))
for i in [4, 5]:
    ast.parse(''.join(nb2['cells'][i]['source']))
print("✅ 全体 JSON + AST 検証 OK")

c4_delta = len(src4.splitlines()) - len(orig4.splitlines())
c5_delta = len(src5.splitlines()) - len(orig5.splitlines())
print(f"Cell 4: {c4_delta:+d} 行 / Cell 5: {c5_delta:+d} 行")
