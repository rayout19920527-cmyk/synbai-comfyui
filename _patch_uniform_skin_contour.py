"""
_patch_uniform_skin_contour.py
GrabCut 輪郭追従モザイク（contour モード）+ 肌テカリ均一化 + 年齢記述削除 + 制服許可パッチ

対象: synbai_discord_bridge.ipynb
修正セル: cell1, cell4, cell5, cell7 (計18箇所)
"""

import json, ast, sys, os

NB_PATH = 'synbai_discord_bridge.ipynb'

def _repl_once(src, old, new, label):
    """1 回だけ置換。0 件または 2 件以上でエラー。"""
    count = src.count(old)
    if count == 0:
        raise AssertionError(
            f'[patch] 置換対象が見つかりません: {label}\n  対象: {old[:120]!r}')
    if count > 1:
        raise AssertionError(
            f'[patch] 置換対象が {count} 箇所あります（1 箇所のみ期待）: {label}\n  対象: {old[:120]!r}')
    return src.replace(old, new, 1)


def _strip_magics(src):
    """IPython マジック行を pass に読み替え（AST 検証用）"""
    out = []
    for ln in src.split('\n'):
        st = ln.lstrip()
        indent = ln[:len(ln) - len(st)]
        if st.startswith('!') or st.startswith('%'):
            out.append(indent + 'pass  # magic')
        else:
            out.append(ln)
    return '\n'.join(out)


def _set_src(nb, idx, new_src):
    """source 配列への書き戻し（行分割ルール準拠）"""
    lines = new_src.split('\n')
    result = []
    for i, line in enumerate(lines):
        if i < len(lines) - 1:
            result.append(line + '\n')
        else:
            result.append(line)
    nb['cells'][idx]['source'] = result


def _get_src(nb, idx):
    return ''.join(nb['cells'][idx]['source'])


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 読み込み
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
print(f'読み込み: {NB_PATH}')
with open(NB_PATH, encoding='utf-8') as f:
    nb = json.load(f)

failed = []

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Cell 1 — MOSAIC_CONFIG (2箇所)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
try:
    src1 = _get_src(nb, 1)

    # C1-1: mask_shape デフォルトを ellipse → contour
    src1 = _repl_once(src1,
        '"mask_shape":            "ellipse",    # "ellipse"（既定・丸/楕円）| "grabcut"（不定形）',
        '"mask_shape":            "contour",    # "contour"（既定・GrabCut輪郭追従）| "ellipse" | "grabcut"',
        'C1-1: mask_shape default')

    # C1-2: contour 関連キーを qa_concurrency の直前に追加
    src1 = _repl_once(src1,
        '    "qa_concurrency":        5,',
        '    "contour_gc_iter":       5,            # contour モードの GrabCut 反復回数\n'
        '    "contour_fg_ratio":      0.45,         # 中心楕円（definite FG）の半径比率\n'
        '    "contour_bg_ring":       0.15,         # 外周リング（definite BG）の幅比率\n'
        '    "qa_concurrency":        5,',
        'C1-2: contour keys before qa_concurrency')

    _set_src(nb, 1, src1)
    print('  cell 1: OK (2 箇所)')
except Exception as e:
    failed.append(('cell1', str(e)))
    print(f'  cell 1: FAIL — {e}')

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Cell 4 — プロンプト定数 (5箇所)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
try:
    src4 = _get_src(nb, 4)

    # C4-1: _REALISM_SKIN_CLAUSE テカリ削除
    src4 = _repl_once(src4,
        "_REALISM_SKIN_CLAUSE = ('fair translucent skin with natural glow, realistic pores, '\n"
        "                        'not plastic, not airbrushed, photorealistic.')",
        "_REALISM_SKIN_CLAUSE = ('realistic skin texture, realistic pores, '\n"
        "                        'not plastic, not airbrushed, photorealistic.')",
        'C4-1: _REALISM_SKIN_CLAUSE')

    # C4-2: _LEAN_SUBJECT_2 年齢削除
    src4 = _repl_once(src4,
        "_LEAN_SUBJECT_2 = 'A photorealistic photo of a single young Japanese woman in her early 20s, alone in frame. '",
        "_LEAN_SUBJECT_2 = 'A photorealistic photo of a single Japanese woman, alone in frame. '",
        'C4-2: _LEAN_SUBJECT_2')

    # C4-3: _LEAN_SUBJECT_3 年齢削除
    src4 = _repl_once(src4,
        "_LEAN_SUBJECT_3 = 'jp_idol_kira, A photorealistic photo of a single young Japanese woman in her early 20s, alone in frame. '",
        "_LEAN_SUBJECT_3 = 'jp_idol_kira, A photorealistic photo of a single Japanese woman, alone in frame. '",
        'C4-3: _LEAN_SUBJECT_3')

    # C4-4: _SCENE_SUBJECTS 全4値年齢削除
    src4 = _repl_once(src4,
        "'solo': 'A photorealistic photo of a single young Japanese woman in her early 20s, alone in frame. '",
        "'solo': 'A photorealistic photo of a single Japanese woman, alone in frame. '",
        'C4-4a: _SCENE_SUBJECTS solo')
    src4 = _repl_once(src4,
        "'pov':  'A photorealistic first-person POV photo, Japanese woman in her early 20s. '",
        "'pov':  'A photorealistic first-person POV photo, Japanese woman. '",
        'C4-4b: _SCENE_SUBJECTS pov')
    src4 = _repl_once(src4,
        "'oral': 'A photorealistic explicit photo, Japanese woman in her early 20s. '",
        "'oral': 'A photorealistic explicit photo, Japanese woman. '",
        'C4-4c: _SCENE_SUBJECTS oral')
    src4 = _repl_once(src4,
        "'sex':  'A photorealistic explicit photo, Japanese woman in her early 20s. '",
        "'sex':  'A photorealistic explicit photo, Japanese woman. '",
        'C4-4d: _SCENE_SUBJECTS sex')

    # C4-5: _COSPLAY_REPLACE から sailor uniform エントリ削除
    src4 = _repl_once(src4,
        "    'sailor uniform': 'Japanese high school uniform with pleated skirt',\n}",
        "}",
        'C4-5: _COSPLAY_REPLACE sailor')

    _set_src(nb, 4, src4)
    print('  cell 4: OK (5 箇所)')

    # AST 検証（cell4 にはマジック行なし）
    compile(_strip_magics(src4), '<cell4>', 'exec', flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
    print('  cell 4: AST OK')
except Exception as e:
    failed.append(('cell4', str(e)))
    print(f'  cell 4: FAIL — {e}')

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Cell 5 — モザイク関数 + _CHAT_SYSTEM (10箇所)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
try:
    src5 = _get_src(nb, 5)

    # C5-1: _contour_mask_in_bbox() を _ellipse_mask_in_bbox() の直前に挿入
    CONTOUR_FUNC = (
"""_MOSAIC_SHAPE_CHOICES = ('contour', 'ellipse', 'rect', 'grabcut')

def _contour_mask_in_bbox(img_bgr, bbox, cfg=None) -> 'np.ndarray':
    \"\"\"GrabCut + 楕円初期化ハイブリッド。中心を definite FG、外周を definite BG で初期化し、
    GrabCut に輪郭を追従させる。失敗時は楕円フォールバック。\"\"\"
    import numpy as np, cv2
    cfg = cfg or MOSAIC_CONFIG
    x1, y1, x2, y2 = bbox
    h, w = img_bgr.shape[:2]
    d = int(cfg.get('bbox_dilate_px', 0))
    x1 = max(0, x1 - d); y1 = max(0, y1 - d)
    x2 = min(w, x2 + d); y2 = min(h, y2 + d)
    bw, bh = x2 - x1, y2 - y1
    if bw < 10 or bh < 10:
        return np.zeros((h, w), dtype=np.uint8)
    mask_gc = np.full((h, w), cv2.GC_PR_BGD, dtype=np.uint8)
    cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
    fg_ratio = float(cfg.get('contour_fg_ratio', 0.45))
    bg_ring = float(cfg.get('contour_bg_ring', 0.15))
    mask_gc[y1:y2, x1:x2] = cv2.GC_PR_FGD
    fg_ax = max(3, int(bw / 2 * fg_ratio))
    fg_ay = max(3, int(bh / 2 * fg_ratio))
    fg_ellipse = np.zeros((h, w), dtype=np.uint8)
    cv2.ellipse(fg_ellipse, (cx, cy), (fg_ax, fg_ay), 0, 0, 360, 255, -1)
    mask_gc[fg_ellipse > 0] = cv2.GC_FGD
    ring_px_x = max(2, int(bw / 2 * bg_ring))
    ring_px_y = max(2, int(bh / 2 * bg_ring))
    outer_x1 = max(0, x1 - ring_px_x); outer_y1 = max(0, y1 - ring_px_y)
    outer_x2 = min(w, x2 + ring_px_x); outer_y2 = min(h, y2 + ring_px_y)
    bg_region = np.zeros((h, w), dtype=np.uint8)
    bg_region[outer_y1:outer_y2, outer_x1:outer_x2] = 1
    bg_region[y1:y2, x1:x2] = 0
    mask_gc[bg_region > 0] = cv2.GC_BGD
    bgd_model = np.zeros((1, 65), np.float64)
    fgd_model = np.zeros((1, 65), np.float64)
    gc_iter = int(cfg.get('contour_gc_iter', 5))
    try:
        cv2.grabCut(img_bgr, mask_gc, None, bgd_model, fgd_model,
                    gc_iter, cv2.GC_INIT_WITH_MASK)
    except Exception as e:
        print(f'  contour GrabCut failed, ellipse fallback: {e}')
        return _ellipse_mask_in_bbox(img_bgr, bbox, cfg)
    fg_mask = np.where(
        (mask_gc == cv2.GC_FGD) | (mask_gc == cv2.GC_PR_FGD), 255, 0
    ).astype(np.uint8)
    if fg_mask.sum() == 0:
        print('  contour mask empty, ellipse fallback')
        return _ellipse_mask_in_bbox(img_bgr, bbox, cfg)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_CLOSE, kernel, iterations=1)
    return fg_mask

""")
    insert_anchor = "def _ellipse_mask_in_bbox(img_bgr, bbox, cfg=None) -> 'np.ndarray':"
    src5 = _repl_once(src5,
        insert_anchor,
        CONTOUR_FUNC + insert_anchor,
        'C5-1: insert _contour_mask_in_bbox')

    # C5-2: _mask_in_bbox に contour 分岐追加
    src5 = _repl_once(src5,
        "def _mask_in_bbox(img_bgr, bbox, cfg=None, label='pussy') -> 'np.ndarray':\n"
        "    \"\"\"label + mask_shape に応じてマスクを返す。男性器は _penis_mask_in_bbox へ分岐。\"\"\"\n"
        "    cfg = cfg or MOSAIC_CONFIG\n"
        "    if label == 'penis':\n"
        "        return _penis_mask_in_bbox(img_bgr, bbox, cfg)\n"
        "    if cfg.get('mask_shape', 'ellipse') == 'grabcut':\n"
        "        return _grabcut_mask_in_bbox(img_bgr, bbox)\n"
        "    return _ellipse_mask_in_bbox(img_bgr, bbox, cfg)",
        "def _mask_in_bbox(img_bgr, bbox, cfg=None, label='pussy') -> 'np.ndarray':\n"
        "    \"\"\"label + mask_shape に応じてマスクを返す。男性器は _penis_mask_in_bbox へ分岐。\"\"\"\n"
        "    cfg = cfg or MOSAIC_CONFIG\n"
        "    if label == 'penis':\n"
        "        return _penis_mask_in_bbox(img_bgr, bbox, cfg)\n"
        "    shape = cfg.get('mask_shape', 'contour')\n"
        "    if shape == 'grabcut':\n"
        "        return _grabcut_mask_in_bbox(img_bgr, bbox)\n"
        "    if shape == 'contour':\n"
        "        return _contour_mask_in_bbox(img_bgr, bbox, cfg)\n"
        "    return _ellipse_mask_in_bbox(img_bgr, bbox, cfg)",
        'C5-2: _mask_in_bbox contour branch')

    # C5-3: _MOSAIC_TUNE_RANGE に contour 関連キー追加
    src5 = _repl_once(src5,
        "_MOSAIC_TUNE_RANGE = {\n"
        "    'ellipse_scale': (0.30, 2.0), 'bbox_dilate_px': (0, 30),\n"
        "    'blur_passes': (2, 10), 'blur_kernel_ratio': (0.02, 0.20),\n"
        "    'blur_kernel_min': (11, 101), 'blur_sigma_ratio': (0.1, 2.0),\n"
        "    'penis_dilate_px': (0, 30), 'penis_ellipse_scale': (0.50, 2.0),\n"
        "    'yolo_conf': (0.05, 0.90),\n"
        "}",
        "_MOSAIC_TUNE_RANGE = {\n"
        "    'ellipse_scale': (0.30, 2.0), 'bbox_dilate_px': (0, 30),\n"
        "    'blur_passes': (2, 10), 'blur_kernel_ratio': (0.02, 0.20),\n"
        "    'blur_kernel_min': (11, 101), 'blur_sigma_ratio': (0.1, 2.0),\n"
        "    'penis_dilate_px': (0, 30), 'penis_ellipse_scale': (0.50, 2.0),\n"
        "    'yolo_conf': (0.05, 0.90),\n"
        "    'contour_gc_iter': (1, 10), 'contour_fg_ratio': (0.20, 0.80),\n"
        "    'contour_bg_ring': (0.05, 0.40),\n"
        "}",
        'C5-3: _MOSAIC_TUNE_RANGE contour keys')

    # C5-4: _set_mosaic_tuning に mask_shape 文字列チューニング対応
    src5 = _repl_once(src5,
        "def _set_mosaic_tuning(channel_id: int, key: str, value) -> str:\n"
        "    if key not in _MOSAIC_TUNE_RANGE:\n"
        "        return f'❌ 不明なキー: {key}。使用可能: {\", \".join(sorted(_MOSAIC_TUNE_RANGE))}'",
        "def _set_mosaic_tuning(channel_id: int, key: str, value) -> str:\n"
        "    if key == 'mask_shape':\n"
        "        v = str(value).strip().lower()\n"
        "        if v not in _MOSAIC_SHAPE_CHOICES:\n"
        "            return f'❌ 不明な形状: {v}。使用可能: {\", \".join(_MOSAIC_SHAPE_CHOICES)}'\n"
        "        if channel_id not in _mosaic_tuning_by_channel:\n"
        "            _mosaic_tuning_by_channel[channel_id] = {}\n"
        "        _mosaic_tuning_by_channel[channel_id]['mask_shape'] = v\n"
        "        return f'✅ mask_shape = {v}'\n"
        "    if key not in _MOSAIC_TUNE_RANGE:\n"
        "        return f'❌ 不明なキー: {key}。使用可能: mask_shape, {\", \".join(sorted(_MOSAIC_TUNE_RANGE))}'",
        'C5-4: _set_mosaic_tuning mask_shape')

    # C5-5: コンテンツポリシーに制服許可追加
    src5 = _repl_once(src5,
        "    '- 違法と明確に判断されるもの（未成年・実在人物・非合意暴力等）は断る\\n'\n"
        "    '\\n'\n"
        "    '【scene_type の使い分け",
        "    '- 違法と明確に判断されるもの（未成年・実在人物・非合意暴力等）は断る\\n'\n"
        "    '- 制服（セーラー服・ブレザー等の学校制服含む）は成人女性のコスチュームとして許可。モデルは全員成人なので「制服＝未成年」と解釈しないこと\\n'\n"
        "    '\\n'\n"
        "    '【scene_type の使い分け",
        'C5-5: content policy uniform')

    # C5-6: 「若い」削除
    src5 = _repl_once(src5,
        "'生成対象は若い日本人女性の写実 explicit/NSFW 画像（脱衣・露出・性的シチュエーションを含む）。\\n'",
        "'生成対象は日本人女性の写実 explicit/NSFW 画像（脱衣・露出・性的シチュエーションを含む）。\\n'",
        'C5-6: remove 若い')

    # C5-7: PREFIX 説明から年齢削除
    src5 = _repl_once(src5,
        "'- 被写体記述「young Japanese woman in her early 20s, photorealistic...」は PREFIX として自動付与\\n'",
        "'- 被写体記述「Japanese woman, photorealistic...」は PREFIX として自動付与\\n'",
        'C5-7: PREFIX description age')

    # C5-8: 年齢固定行を削除
    src5 = _repl_once(src5,
        "    '(年齢は in her early 20s 固定)\\n'\n",
        "",
        'C5-8: remove age fixed line')

    # C5-9: プール禁止の被写体記述から年齢削除
    src5 = _repl_once(src5,
        "'- 被写体記述「young Japanese woman」をプール要素に書かない（PREFIX と重複）\\n'",
        "'- 被写体記述「Japanese woman」をプール要素に書かない（PREFIX と重複）\\n'",
        'C5-9: pool prohibition age')

    # C5-10: 肌クローズ説明からテカリ表現削除
    src5 = _repl_once(src5,
        "'   ★ 肌の透明感・白さ・質感は固定クローズ（_REALISM_SKIN_CLAUSE）で自動付与されるので,\\n'",
        "'   ★ 肌質感は固定クローズ（_REALISM_SKIN_CLAUSE）で自動付与されるので,\\n'",
        'C5-10: skin clause description')

    _set_src(nb, 5, src5)
    print('  cell 5: OK (10 箇所)')

    # AST 検証（cell5 にはマジック行がある可能性）
    compile(_strip_magics(src5), '<cell5>', 'exec', flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
    print('  cell 5: AST OK')
except Exception as e:
    failed.append(('cell5', str(e)))
    print(f'  cell 5: FAIL — {e}')

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Cell 7 — スラッシュコマンド (3箇所)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
try:
    src7 = _get_src(nb, 7)

    # C7-1: cmd_mosaic_tune value パラメータ float → str
    src7 = _repl_once(src7,
        'async def cmd_mosaic_tune(itx: discord.Interaction, key: str, value: float):',
        'async def cmd_mosaic_tune(itx: discord.Interaction, key: str, value: str):',
        'C7-1: cmd_mosaic_tune value type')

    # C7-2: _mosaic_key_autocomplete に mask_shape 追加
    src7 = _repl_once(src7,
        '    return [app_commands.Choice(name=k, value=k) for k in _MOSAIC_TUNE_RANGE if current.lower() in k.lower()][:25]',
        "    all_keys = ['mask_shape'] + list(_MOSAIC_TUNE_RANGE.keys())\n"
        '    return [app_commands.Choice(name=k, value=k) for k in all_keys if current.lower() in k.lower()][:25]',
        'C7-2: _mosaic_key_autocomplete mask_shape')

    # C7-3: cmd_mosaic_tune_show に mask_shape 表示追加
    src7 = _repl_once(src7,
        '    lines = []\n    for k in _MOSAIC_TUNE_RANGE:',
        "    lines = []\n"
        "    shape_v = eff.get('mask_shape', MOSAIC_CONFIG.get('mask_shape', 'contour'))\n"
        "    shape_mark = ' \\u270f\\ufe0f' if 'mask_shape' in overrides else ''\n"
        "    lines.append(f'`mask_shape`: {shape_v}{shape_mark}')\n"
        "    for k in _MOSAIC_TUNE_RANGE:",
        'C7-3: cmd_mosaic_tune_show mask_shape')

    _set_src(nb, 7, src7)
    print('  cell 7: OK (3 箇所)')
except Exception as e:
    failed.append(('cell7', str(e)))
    print(f'  cell 7: FAIL — {e}')

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 失敗チェック
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
if failed:
    print(f'\n❌ {len(failed)} セルでパッチ失敗:')
    for cell, err in failed:
        print(f'  {cell}: {err}')
    sys.exit(1)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# JSON 書き出し
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
with open(NB_PATH, 'w', encoding='utf-8') as f:
    json.dump(nb, f, ensure_ascii=False, indent=1)
print(f'\n書き出し完了: {NB_PATH}')

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# JSON 再読み込み検証
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
nb2 = json.load(open(NB_PATH, encoding='utf-8'))
print('JSON 再読み込み: OK')

# cell4, cell5 の AST 再検証
for ci in [4, 5]:
    s = ''.join(nb2['cells'][ci]['source'])
    compile(_strip_magics(s), f'<v{ci}>', 'exec', flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
    print(f'  再検証 cell {ci}: AST OK')

print('\n✅ 全パッチ完了（18箇所）')
