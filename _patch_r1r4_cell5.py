# -*- coding: utf-8 -*-
"""
_patch_r1r4_cell5.py
====================
cell 5 of synbai_discord_bridge.ipynb に R1-R4 アダルト最適化機能を追加するパッチスクリプト。

使い方:
    from _patch_r1r4_cell5 import patch_cell5
    patched = patch_cell5(original_source)

7 つのグループ:
  G1: per-channel state infrastructure (imports の直後)
  G2: generate_yahuoku 拡張 (signature, wf call, overrides, progress)
  G3: mosaic functions に cfg + label 対応
  G4: _NL_TOOLS 拡張 (count 200 + 新ツール 4 種)
  G5: _execute_tool 拡張 (count 200, progress_fn, 新ハンドラ, _HEAVY_TOOLS)
  G6: chat_turn の _full_system にチェックポイント/画像構図注入
  G7: _CHAT_SYSTEM に scene_type/モザイク操作ガイダンス追加
"""

import ast as _ast


def _repl_once(src: str, old: str, new: str, label: str) -> str:
    """src 内の old を new に 1 回だけ置換する。0 件 or 2+ 件なら例外。"""
    n = src.count(old)
    if n == 0:
        raise ValueError(f'[{label}] アンカー文字列が見つかりません (0 件):\n{old[:300]}')
    if n > 1:
        raise ValueError(f'[{label}] アンカー文字列が {n} 件ヒット（一意でない）:\n{old[:300]}')
    return src.replace(old, new, 1)


def patch_cell5(src: str) -> str:
    """cell 5 のソースコードに R1-R4 パッチを適用して返す。"""

    # ================================================================
    # GROUP 1: Per-channel state infrastructure after imports
    # ================================================================
    src = _repl_once(src,
        'import traceback\n',
        'import traceback\n'
        '\n'
        '# ── R1-R4: per-channel state (揮発) ────────────────────────────────\n'
        '_checkpoint_by_channel: dict = {}   # channel_id → str (unet filename)\n'
        '_tuning_by_channel: dict = {}       # channel_id → {key: value}\n'
        '_pose_by_channel: dict = {}         # channel_id → str (uploaded image filename)\n'
        '_mosaic_tuning_by_channel: dict = {}  # channel_id → {key: value}\n'
        '_recent_image_by_channel: dict = {}   # channel_id → {bytes, media_type, hash}\n'
        '_img_desc_cache: dict = {}            # hash → analysis dict\n'
        '\n'
        '_TUNE_RANGE = {\n'
        "    'cfg': (1.0, 4.0), 'detailer_cfg': (1.0, 4.0),\n"
        "    'detail_amount': (0.0, 1.0), 'controlnet_strength': (0.0, 1.5),\n"
        "    'male_lora_strength': (0.0, 1.2), 'breast_slider_strength': (0.0, 1.2),\n"
        "    'lora33_strength': (0.0, 1.5), 'lora46_strength': (0.0, 1.5),\n"
        "    'detailer_face_denoise': (0.1, 0.8), 'detailer_genital_denoise': (0.1, 0.8),\n"
        "    'detailer_hand_denoise': (0.1, 0.8), 'detailer_male_denoise': (0.1, 0.8),\n"
        "    'shift': (1.0, 10.0), 'japanese_anchor': (0, 1), 'photoreal': (0, 1),\n"
        "    'speed_mode': (0, 1),\n"
        '}\n'
        '\n'
        '_MOSAIC_TUNE_RANGE = {\n'
        "    'ellipse_scale': (0.30, 2.0), 'bbox_dilate_px': (0, 30),\n"
        "    'blur_passes': (2, 10), 'blur_kernel_ratio': (0.02, 0.20),\n"
        "    'blur_kernel_min': (11, 101), 'blur_sigma_ratio': (0.1, 2.0),\n"
        "    'penis_dilate_px': (0, 30), 'penis_ellipse_scale': (0.50, 2.0),\n"
        "    'yolo_conf': (0.05, 0.90),\n"
        '}\n'
        '\n'
        '\n'
        'def _get_checkpoint_override(channel_id: int):\n'
        '    return _checkpoint_by_channel.get(channel_id)\n'
        '\n'
        'def _set_tuning(channel_id: int, key: str, value) -> str:\n'
        '    if key not in _TUNE_RANGE:\n'
        '        return f\'❌ 不明なキー: {key}。使用可能: {", ".join(sorted(_TUNE_RANGE))}\'\n'
        '    lo, hi = _TUNE_RANGE[key]\n'
        '    try:\n'
        '        v = float(value)\n'
        '    except (ValueError, TypeError):\n'
        '        return f\'❌ 数値を指定してください: {value}\'\n'
        '    v = max(lo, min(hi, v))\n'
        '    if channel_id not in _tuning_by_channel:\n'
        '        _tuning_by_channel[channel_id] = {}\n'
        '    _tuning_by_channel[channel_id][key] = v\n'
        '    return f\'✅ {key} = {v} (範囲 {lo}〜{hi})\'\n'
        '\n'
        'def _get_effective_tuning(channel_id: int) -> dict:\n'
        '    base = {**PROMPT_TUNING}\n'
        '    base.update(_tuning_by_channel.get(channel_id, {}))\n'
        '    return base\n'
        '\n'
        'def _set_mosaic_tuning(channel_id: int, key: str, value) -> str:\n'
        '    if key not in _MOSAIC_TUNE_RANGE:\n'
        '        return f\'❌ 不明なキー: {key}。使用可能: {", ".join(sorted(_MOSAIC_TUNE_RANGE))}\'\n'
        '    lo, hi = _MOSAIC_TUNE_RANGE[key]\n'
        '    try:\n'
        '        v = float(value)\n'
        '    except (ValueError, TypeError):\n'
        '        return f\'❌ 数値を指定してください: {value}\'\n'
        '    v = max(lo, min(hi, v))\n'
        '    if channel_id not in _mosaic_tuning_by_channel:\n'
        '        _mosaic_tuning_by_channel[channel_id] = {}\n'
        '    _mosaic_tuning_by_channel[channel_id][key] = v\n'
        '    return f\'✅ {key} = {v} (範囲 {lo}〜{hi})\'\n'
        '\n'
        'def _get_effective_mosaic(channel_id: int) -> dict:\n'
        '    base = {**MOSAIC_CONFIG}\n'
        '    base.update(_mosaic_tuning_by_channel.get(channel_id, {}))\n'
        '    return base\n'
        '\n'
        'def _get_pose(channel_id: int):\n'
        '    return _pose_by_channel.get(channel_id)\n'
        '\n'
        '\n'
        'async def analyze_image_for_prompt(image_bytes: bytes, media_type: str) -> dict:\n'
        '    """Sonnet Vision で画像の構図・ポーズ・照明・背景・衣装・被写体を抽出する。"""\n'
        '    import base64, json as _json\n'
        '    try:\n'
        '        from anthropic import Anthropic\n'
        '        _ac = Anthropic(api_key=ANTHROPIC_API_KEY)\n'
        '    except Exception:\n'
        '        return {}\n'
        '    b64 = base64.b64encode(image_bytes).decode()\n'
        '    try:\n'
        '        resp = _ac.messages.create(\n'
        "            model=globals().get('_VISION_MODEL', 'claude-sonnet-4-6'),\n"
        '            max_tokens=1024,\n'
        '            messages=[{\n'
        "                'role': 'user',\n"
        "                'content': [\n"
        "                    {'type': 'image', 'source': {'type': 'base64', 'media_type': media_type, 'data': b64}},\n"
        "                    {'type': 'text', 'text': (\n"
        "                        'Analyze this image for prompt engineering. Return a JSON object with keys: '\n"
        "                        'composition (camera angle, framing), pose (body position, gesture), '\n"
        "                        'lighting (type, direction), background (setting, details), '\n"
        "                        'costume (clothing description), subject (person description), '\n"
        "                        'scene_type (solo/pov/oral/sex), summary_ja (Japanese summary of the scene). '\n"
        "                        'Be detailed and specific. Return ONLY valid JSON, no markdown.'\n"
        '                    )},\n'
        '                ],\n'
        '            }],\n'
        '        )\n'
        '        text = resp.content[0].text.strip()\n'
        "        if text.startswith('```'):\n"
        "            text = text.split('\\n', 1)[1].rsplit('```', 1)[0].strip()\n"
        '        return _json.loads(text)\n'
        '    except Exception as e:\n'
        "        print(f'  ⚠️ analyze_image_for_prompt 失敗: {e}')\n"
        '        return {}\n',
        'G1: per-channel state insert',
    )

    # ================================================================
    # GROUP 2: Modify generate_yahuoku
    # ================================================================

    # 2a: signature expansion
    src = _repl_once(src,
        "def generate_yahuoku(variant: int, count: int,\n"
        "                     costume_pool: list, pose_pool: list,\n"
        "                     channel_id: int = 0, scene_type: str = 'solo') -> list:",
        "def generate_yahuoku(variant: int, count: int,\n"
        "                     costume_pool: list, pose_pool: list,\n"
        "                     channel_id: int = 0, scene_type: str = 'solo',\n"
        "                     tuning: dict = None, progress_fn=None) -> list:",
        'G2a: generate_yahuoku signature',
    )

    # 2b: wf call line
    src = _repl_once(src,
        "        wf = _make_yahuoku_wf(variant, costume, pose, scene_type=scene_type)",
        "        _eff = tuning or _get_effective_tuning(channel_id)\n"
        "        wf = _make_yahuoku_wf(variant, costume, pose, scene_type=scene_type,\n"
        "                              tuning=_eff, control_image=_get_pose(channel_id))",
        'G2b: wf call with tuning+control_image',
    )

    # 2c: overrides block replacement
    src = _repl_once(src,
        "        overrides = {\n"
        "            '3.seed':    s,\n"
        "            '42.seed':   s42,\n"
        "            '100.seed':  s100,\n"
        "        }\n"
        "        if _DETAILER_ENABLED:\n"
        "            overrides['71.seed'] = random.randint(0, 2**31 - 1)\n"
        "            overrides['77.seed'] = random.randint(0, 2**31 - 1)\n"
        "        overrides.update(_get_lora_overrides(channel_id))",
        "        _seed_key = '3n.noise_seed' if _eff.get('detail_amount', 0) > 0 else '3.seed'\n"
        "        overrides = {\n"
        "            _seed_key:   s,\n"
        "            '42.seed':   s42,\n"
        "            '100.seed':  s100,\n"
        "        }\n"
        "        _ckpt_ov = _get_checkpoint_override(channel_id)\n"
        "        if _ckpt_ov:\n"
        "            overrides['16.unet_name'] = _ckpt_ov\n"
        "        if _DETAILER_ENABLED and _eff.get('speed_mode', 0) == 0:\n"
        "            overrides['71.seed'] = random.randint(0, 2**31 - 1)\n"
        "            overrides['77.seed'] = random.randint(0, 2**31 - 1)\n"
        "        overrides.update(_get_lora_overrides(channel_id))",
        'G2c: overrides block',
    )

    # 2d: progress reporting after completion print
    src = _repl_once(src,
        "        print(f'  ✅ 完了 → {files}')\n"
        "        results.append({",
        "        print(f'  ✅ 完了 → {files}')\n"
        "        if progress_fn:\n"
        "            _done = len(results) + 1\n"
        "            _iv = 1 if count <= 10 else (10 if count < 50 else 20)\n"
        "            if _done % _iv == 0 or _done == count:\n"
        "                try:\n"
        "                    progress_fn(_done, count)\n"
        "                except Exception:\n"
        "                    pass\n"
        "        results.append({",
        'G2d: progress reporting',
    )

    # ================================================================
    # GROUP 3: Mosaic functions — cfg param + penis mask + label
    # ================================================================

    # 3a: _ellipse_mask_in_bbox → add cfg + append _penis_mask_in_bbox
    src = _repl_once(src,
        "def _ellipse_mask_in_bbox(img_bgr, bbox) -> 'np.ndarray':\n"
        '    """BBox に内接（やや拡大）する楕円形の前景マスク (0/255 uint8) を返す。"""\n'
        "    import numpy as np, cv2\n"
        "    x1, y1, x2, y2 = bbox\n"
        "    h, w = img_bgr.shape[:2]\n"
        "    d = MOSAIC_CONFIG['bbox_dilate_px']\n"
        "    x1 = max(0, x1 - d); y1 = max(0, y1 - d)\n"
        "    x2 = min(w, x2 + d); y2 = min(h, y2 + d)\n"
        "    if x2 - x1 < 6 or y2 - y1 < 6:\n"
        "        return np.zeros((h, w), dtype=np.uint8)\n"
        "    cx = (x1 + x2) // 2; cy = (y1 + y2) // 2\n"
        "    scale = float(MOSAIC_CONFIG.get('ellipse_scale', 1.25))\n"
        "    ax = max(3, int((x2 - x1) / 2 * scale))\n"
        "    ay = max(3, int((y2 - y1) / 2 * scale))\n"
        "    mask = np.zeros((h, w), dtype=np.uint8)\n"
        "    cv2.ellipse(mask, (cx, cy), (ax, ay), 0, 0, 360, 255, -1)\n"
        "    return mask",
        # ── replacement ──
        "def _ellipse_mask_in_bbox(img_bgr, bbox, cfg=None) -> 'np.ndarray':\n"
        '    """BBox に内接（やや拡大）する楕円形の前景マスク (0/255 uint8) を返す。"""\n'
        "    import numpy as np, cv2\n"
        "    cfg = cfg or MOSAIC_CONFIG\n"
        "    x1, y1, x2, y2 = bbox\n"
        "    h, w = img_bgr.shape[:2]\n"
        "    d = int(cfg.get('bbox_dilate_px', 0))\n"
        "    x1 = max(0, x1 - d); y1 = max(0, y1 - d)\n"
        "    x2 = min(w, x2 + d); y2 = min(h, y2 + d)\n"
        "    if x2 - x1 < 6 or y2 - y1 < 6:\n"
        "        return np.zeros((h, w), dtype=np.uint8)\n"
        "    cx = (x1 + x2) // 2; cy = (y1 + y2) // 2\n"
        "    scale = float(cfg.get('ellipse_scale', 0.70))\n"
        "    ax = max(3, int((x2 - x1) / 2 * scale))\n"
        "    ay = max(3, int((y2 - y1) / 2 * scale))\n"
        "    mask = np.zeros((h, w), dtype=np.uint8)\n"
        "    cv2.ellipse(mask, (cx, cy), (ax, ay), 0, 0, 360, 255, -1)\n"
        "    return mask\n"
        "\n"
        "\n"
        "def _penis_mask_in_bbox(img_bgr, bbox, cfg=None) -> 'np.ndarray':\n"
        '    """男性器用マスク: 既定は BBox 全体を矩形で覆う（細長い形状で楕円では露出するため）。"""\n'
        "    import numpy as np, cv2\n"
        "    cfg = cfg or MOSAIC_CONFIG\n"
        "    x1, y1, x2, y2 = bbox\n"
        "    h, w = img_bgr.shape[:2]\n"
        "    d = int(cfg.get('penis_dilate_px', 6))\n"
        "    x1 = max(0, x1 - d); y1 = max(0, y1 - d)\n"
        "    x2 = min(w, x2 + d); y2 = min(h, y2 + d)\n"
        "    if x2 - x1 < 4 or y2 - y1 < 4:\n"
        "        return np.zeros((h, w), dtype=np.uint8)\n"
        "    shape = cfg.get('penis_mask_shape', 'rect')\n"
        "    mask = np.zeros((h, w), dtype=np.uint8)\n"
        "    if shape == 'ellipse':\n"
        "        cx = (x1 + x2) // 2; cy = (y1 + y2) // 2\n"
        "        sc = float(cfg.get('penis_ellipse_scale', 1.15))\n"
        "        ax = max(3, int((x2 - x1) / 2 * sc))\n"
        "        ay = max(3, int((y2 - y1) / 2 * sc))\n"
        "        cv2.ellipse(mask, (cx, cy), (ax, ay), 0, 0, 360, 255, -1)\n"
        "    else:\n"
        "        mask[y1:y2, x1:x2] = 255\n"
        "    return mask",
        'G3a: _ellipse_mask_in_bbox + _penis_mask_in_bbox',
    )

    # 3b: _mask_in_bbox replacement — add cfg + label dispatch
    src = _repl_once(src,
        "def _mask_in_bbox(img_bgr, bbox) -> 'np.ndarray':\n"
        '    """MOSAIC_CONFIG[\'mask_shape\'] に応じて楕円 or GrabCut の前景マスクを返す。"""\n'
        "    if MOSAIC_CONFIG.get('mask_shape', 'ellipse') == 'grabcut':\n"
        "        return _grabcut_mask_in_bbox(img_bgr, bbox)\n"
        "    return _ellipse_mask_in_bbox(img_bgr, bbox)",
        # ── replacement ──
        "def _mask_in_bbox(img_bgr, bbox, cfg=None, label='pussy') -> 'np.ndarray':\n"
        '    """label + mask_shape に応じてマスクを返す。男性器は _penis_mask_in_bbox へ分岐。"""\n'
        "    cfg = cfg or MOSAIC_CONFIG\n"
        "    if label == 'penis':\n"
        "        return _penis_mask_in_bbox(img_bgr, bbox, cfg)\n"
        "    if cfg.get('mask_shape', 'ellipse') == 'grabcut':\n"
        "        return _grabcut_mask_in_bbox(img_bgr, bbox)\n"
        "    return _ellipse_mask_in_bbox(img_bgr, bbox, cfg)",
        'G3b: _mask_in_bbox with label+cfg',
    )

    # 3c: _apply_gaussian_blur — add cfg param
    src = _repl_once(src,
        "def _apply_gaussian_blur(img_bgr, mask_uint8) -> 'np.ndarray':\n"
        '    """mask の前景領域に強いガウスぼかし（多重パス）を適用し、フチを羽化して合成する。"""\n'
        "    import numpy as np, cv2\n"
        "    h, w       = img_bgr.shape[:2]\n"
        "    short_side = min(h, w)\n"
        "    k = max(MOSAIC_CONFIG['blur_kernel_min'], int(short_side * MOSAIC_CONFIG['blur_kernel_ratio']))",
        # ── replacement ──
        "def _apply_gaussian_blur(img_bgr, mask_uint8, cfg=None) -> 'np.ndarray':\n"
        '    """mask の前景領域に強いガウスぼかし（多重パス）を適用し、フチを羽化して合成する。"""\n'
        "    import numpy as np, cv2\n"
        "    cfg = cfg or MOSAIC_CONFIG\n"
        "    h, w       = img_bgr.shape[:2]\n"
        "    short_side = min(h, w)\n"
        "    k = max(cfg.get('blur_kernel_min', 41), int(short_side * cfg.get('blur_kernel_ratio', 0.06)))",
        'G3c-1: _apply_gaussian_blur signature+kernel',
    )

    src = _repl_once(src,
        "    sigma   = max(1.0, k * MOSAIC_CONFIG['blur_sigma_ratio'])",
        "    sigma   = max(1.0, k * cfg.get('blur_sigma_ratio', 0.5))",
        'G3c-2: blur_sigma_ratio',
    )

    src = _repl_once(src,
        "    passes  = max(1, int(MOSAIC_CONFIG.get('blur_passes', 1)))",
        "    passes  = max(1, int(cfg.get('blur_passes', 3)))",
        'G3c-3: blur_passes',
    )

    # 3d: _build_mosaic_image — add cfg param
    src = _repl_once(src,
        "def _build_mosaic_image(src_path: str) -> dict:",
        "def _build_mosaic_image(src_path: str, cfg=None) -> dict:",
        'G3d-1: _build_mosaic_image signature',
    )

    # _build_mosaic_image body: insert cfg fallback + pass label to _mask_in_bbox
    src = _repl_once(src,
        "        boxes = _yolo_detect_genitals(img)\n"
        "        if not boxes:\n"
        "            return {'ok': False, 'boxes': [], 'conf_max': 0.0,\n"
        "                    'mask_area_ratio': 0.0, 'error': '検出 0 件'}\n"
        "        h, w = img.shape[:2]\n"
        "        combined_mask = np.zeros((h, w), dtype=np.uint8)\n"
        "        for (x1, y1, x2, y2, conf, label) in boxes:\n"
        "            combined_mask = np.maximum(combined_mask, _mask_in_bbox(img, (x1, y1, x2, y2)))\n"
        "        area_ratio = float(combined_mask.s",
        # ── replacement ──
        "        cfg = cfg or MOSAIC_CONFIG\n"
        "        boxes = _yolo_detect_genitals(img)\n"
        "        if not boxes:\n"
        "            return {'ok': False, 'boxes': [], 'conf_max': 0.0,\n"
        "                    'mask_area_ratio': 0.0, 'error': '検出 0 件'}\n"
        "        h, w = img.shape[:2]\n"
        "        combined_mask = np.zeros((h, w), dtype=np.uint8)\n"
        "        for (x1, y1, x2, y2, conf, label) in boxes:\n"
        "            combined_mask = np.maximum(combined_mask, _mask_in_bbox(img, (x1, y1, x2, y2), cfg=cfg, label=label))\n"
        "        area_ratio = float(combined_mask.s",
        'G3d-2: _build_mosaic_image body',
    )

    # _build_mosaic_image: _apply_gaussian_blur call → pass cfg
    src = _repl_once(src,
        "        out_img  = _apply_gaussian_blur(img, combined_mask)\n"
        "        today    = _datetime.now()",
        "        out_img  = _apply_gaussian_blur(img, combined_mask, cfg=cfg)\n"
        "        today    = _datetime.now()",
        'G3d-3: _apply_gaussian_blur call in _build_mosaic_image',
    )

    # 3e: _build_preview_image — add cfg param
    src = _repl_once(src,
        "def _build_preview_image(src_path: str) -> dict:",
        "def _build_preview_image(src_path: str, cfg=None) -> dict:",
        'G3e-1: _build_preview_image signature',
    )

    # _build_preview_image: insert cfg fallback after import line
    src = _repl_once(src,
        "    import cv2, numpy as np, io\n"
        "    try:\n"
        "        img = cv2.imread(src_path)",
        "    import cv2, numpy as np, io\n"
        "    cfg = cfg or MOSAIC_CONFIG\n"
        "    try:\n"
        "        img = cv2.imread(src_path)",
        'G3e-2: _build_preview_image cfg fallback',
    )

    # _build_preview_image: _mask_in_bbox call → pass cfg + label
    src = _repl_once(src,
        "            combined_mask = np.maximum(combined_mask, _mask_in_bbox(img, (x1, y1, x2, y2)))\n"
        "        overlay = preview.copy()",
        "            combined_mask = np.maximum(combined_mask, _mask_in_bbox(img, (x1, y1, x2, y2), cfg=cfg, label=label))\n"
        "        overlay = preview.copy()",
        'G3e-3: _build_preview_image _mask_in_bbox call',
    )

    # ================================================================
    # GROUP 4: _NL_TOOLS expansion
    # ================================================================

    # 4a: count maximum 50 → 200
    src = _repl_once(src,
        "                        'maximum': 50,\n"
        "                        'default': 1,\n"
        "                        'description': (\n"
        "                            '生成枚数（1〜50）。1 ターン 1 generate_yahuoku の鉄則は維持。'\n"
        "                            'count=50 は約 8 分かかるためユーザーに先告知。'",
        "                        'maximum': 200,\n"
        "                        'default': 1,\n"
        "                        'description': (\n"
        "                            '生成枚数（1〜200）。1 ターン 1 generate_yahuoku の鉄則は維持。'\n"
        "                            'count=200 は約 53 分かかるためユーザーに先告知。'",
        'G4a: NL_TOOLS count maximum',
    )

    # 4b: Insert new tools before the 画像選択 section comment
    src = _repl_once(src,
        "    # ── 画像選択・一括処理系（新規追加）────────────────────────────────",
        # ── insert new tools, then the original comment ──
        "    {\n"
        "        'type': 'function',\n"
        "        'function': {\n"
        "            'name': 'set_checkpoint',\n"
        "            'description': 'チェックポイント（UNET モデル）をチャンネル別に切替える。',\n"
        "            'parameters': {\n"
        "                'type': 'object',\n"
        "                'properties': {\n"
        "                    'name': {'type': 'string', 'description': 'チェックポイントファイル名'},\n"
        "                },\n"
        "                'required': ['name'],\n"
        "            },\n"
        "        },\n"
        "    },\n"
        "    {\n"
        "        'type': 'function',\n"
        "        'function': {\n"
        "            'name': 'set_tuning',\n"
        "            'description': '数値チューニングパラメータをチャンネル別に調整する。',\n"
        "            'parameters': {\n"
        "                'type': 'object',\n"
        "                'properties': {\n"
        "                    'key': {'type': 'string', 'description': 'パラメータ名 (cfg, detailer_cfg, detail_amount, speed_mode 等)'},\n"
        "                    'value': {'type': 'number', 'description': '設定値'},\n"
        "                },\n"
        "                'required': ['key', 'value'],\n"
        "            },\n"
        "        },\n"
        "    },\n"
        "    {\n"
        "        'type': 'function',\n"
        "        'function': {\n"
        "            'name': 'set_mosaic_tuning',\n"
        "            'description': 'モザイク被覆範囲をチャンネル別に調整する。',\n"
        "            'parameters': {\n"
        "                'type': 'object',\n"
        "                'properties': {\n"
        "                    'key': {'type': 'string', 'description': 'パラメータ名 (ellipse_scale, blur_passes 等)'},\n"
        "                    'value': {'type': 'number', 'description': '設定値'},\n"
        "                },\n"
        "                'required': ['key', 'value'],\n"
        "            },\n"
        "        },\n"
        "    },\n"
        "    {\n"
        "        'type': 'function',\n"
        "        'function': {\n"
        "            'name': 'test_mosaic',\n"
        "            'description': '直近画像にモザイクプレビュー（BBox + モザイク結果）を表示する。保存なし。',\n"
        "            'parameters': {\n"
        "                'type': 'object',\n"
        "                'properties': {},\n"
        "            },\n"
        "        },\n"
        "    },\n"
        "    # ── 画像選択・一括処理系（新規追加）────────────────────────────────",
        'G4b: NL_TOOLS new tools insert',
    )

    # ================================================================
    # GROUP 5: _execute_tool modifications
    # ================================================================

    # 5a: count validation 50 → 200
    src = _repl_once(src,
        "            if not (1 <= count <= 50):\n"
        "                return f'❌ count は 1〜50（受信: {count}）。50 を超える場合は次ターンで分けて指示してください。'",
        "            if not (1 <= count <= 200):\n"
        "                return f'❌ count は 1〜200（受信: {count}）。200 を超える場合は次ターンで分けて指示してください。'",
        'G5a: _execute_tool count validation',
    )

    # 5b: generate_yahuoku call → add tuning + progress_fn
    src = _repl_once(src,
        "            results = await _asyncio.to_thread(\n"
        "                generate_yahuoku, variant, count, costume_pool, pose_pool,\n"
        "                channel_id, scene_type\n"
        "            )\n"
        "            return await _post_generation_pipeline(channel, channel_id, results, label)",
        # ── replacement ──
        "            _eff = _get_effective_tuning(channel_id)\n"
        "            def _progress(done, total):\n"
        "                import asyncio as _aio_p\n"
        "                try:\n"
        "                    _loop = _aio_p.get_event_loop()\n"
        "                    _aio_p.run_coroutine_threadsafe(\n"
        "                        channel.send(f'⏳ {done}/{total} 完了'),\n"
        "                        _loop\n"
        "                    )\n"
        "                except Exception:\n"
        "                    pass\n"
        "            _pfn = _progress if count >= 10 else None\n"
        "            results = await _asyncio.to_thread(\n"
        "                generate_yahuoku, variant, count, costume_pool, pose_pool,\n"
        "                channel_id, scene_type, tuning=_eff, progress_fn=_pfn\n"
        "            )\n"
        "            return await _post_generation_pipeline(channel, channel_id, results, label)",
        'G5b: _execute_tool generate_yahuoku call',
    )

    # 5c: Insert new tool handlers before queue section
    src = _repl_once(src,
        "        # ── キュー系 ─────────────────────────────────────────────\n"
        "        if tool_name == 'get_queue_count':",
        # ── new handlers + original ──
        "        if tool_name == 'set_checkpoint':\n"
        "            _name = params.get('name', '')\n"
        "            if not _name:\n"
        "                return '❌ name を指定してください'\n"
        "            _avail = globals().get('AVAILABLE_CKPTS', [])\n"
        "            if _avail and _name not in _avail:\n"
        "                return f'❌ 不明なチェックポイント: {_name}。利用可能: {\", \".join(_avail)}'\n"
        "            _checkpoint_by_channel[channel_id] = _name\n"
        "            await channel.send(f'⚙️ チェックポイント → {_name}')\n"
        "            return f'チェックポイント変更: {_name}'\n"
        "\n"
        "        if tool_name == 'set_tuning':\n"
        "            _msg = _set_tuning(channel_id, params.get('key', ''), params.get('value'))\n"
        "            await channel.send(_msg)\n"
        "            return _msg\n"
        "\n"
        "        if tool_name == 'set_mosaic_tuning':\n"
        "            _msg = _set_mosaic_tuning(channel_id, params.get('key', ''), params.get('value'))\n"
        "            await channel.send(_msg)\n"
        "            return _msg\n"
        "\n"
        "        if tool_name == 'test_mosaic':\n"
        "            import io as _io_test\n"
        "            _pend = globals().get('_pending_images', {})\n"
        "            _last_sid = None\n"
        "            for _sid, _info in _pend.items():\n"
        "                if _info.get('channel_id') == channel_id:\n"
        "                    _last_sid = _sid\n"
        "            if not _last_sid:\n"
        "                await channel.send('❌ テスト対象の画像がありません')\n"
        "                return '画像なし'\n"
        "            _test_path = _pend[_last_sid].get('path')\n"
        "            if not _test_path:\n"
        "                await channel.send('❌ 画像パスが見つかりません')\n"
        "                return '画像パス不明'\n"
        "            _mcfg = _get_effective_mosaic(channel_id)\n"
        "            _prev = _build_preview_image(_test_path, cfg=_mcfg)\n"
        "            _mos  = _build_mosaic_image(_test_path, cfg=_mcfg)\n"
        "            import discord as _disc_test\n"
        "            _files_t = []\n"
        "            if _prev.get('ok') and _prev.get('preview_bytes'):\n"
        "                _files_t.append(_disc_test.File(fp=_io_test.BytesIO(_prev['preview_bytes']), filename='preview.png'))\n"
        "            if _mos.get('ok') and _mos.get('out_path'):\n"
        "                _files_t.append(_disc_test.File(_mos['out_path'], filename='mosaic.png'))\n"
        "            if _files_t:\n"
        "                await channel.send('🔍 モザイクテスト結果:', files=_files_t)\n"
        "            else:\n"
        "                await channel.send('⚠️ 検出 0 件（非露出画像）')\n"
        "            return f'テスト完了: {len(_prev.get(\"boxes\", []))} 検出'\n"
        "\n"
        "        # ── キュー系 ─────────────────────────────────────────────\n"
        "        if tool_name == 'get_queue_count':",
        'G5c: new tool handlers insert',
    )

    # 5d: Add _HEAVY_TOOLS guard before generate_yahuoku check
    src = _repl_once(src,
        "        # ── 生成系 ───────────────────────────────────────────────\n"
        "        if tool_name == 'generate_yahuoku':",
        "        _HEAVY_TOOLS = {'generate_yahuoku', 'bulk_mosaic'}\n"
        "\n"
        "        # ── 生成系 ───────────────────────────────────────────────\n"
        "        if tool_name == 'generate_yahuoku':",
        'G5d: _HEAVY_TOOLS guard',
    )

    # 5e: Expand exception list in _CHAT_SYSTEM
    src = _repl_once(src,
        '- 例外: set_lora_strength / reset_lora / get_queue_count / cancel_queue / ask_clarification / 画像選択系ツール はこの制限の対象外。',
        '- 例外: set_lora_strength / reset_lora / get_queue_count / cancel_queue / ask_clarification / set_checkpoint / set_tuning / set_mosaic_tuning / test_mosaic / 画像選択系ツール はこの制限の対象外。',
        'G5e: CHAT_SYSTEM exception list',
    )

    # ================================================================
    # GROUP 6: chat_turn _full_system modifications
    # ================================================================

    src = _repl_once(src,
        "            _distill_inject = _format_distilled_for_injection()\n"
        "            _visual_distill_inject = _format_visual_distilled_for_injection()\n"
        "            _market_inject = _format_market_for_injection()\n"
        "            _full_system = (_CHAT_SYSTEM\n"
        "                           + (_distill_inject if _distill_inject else '')\n"
        "                           + (_learn_inject if _learn_inject else '')\n"
        "                           + (_visual_distill_inject if _visual_distill_inject else '')\n"
        "                           + (_market_inject if _market_inject else '')\n"
        "                           + extra_system)",
        # ── replacement ──
        "            _distill_inject = _format_distilled_for_injection()\n"
        "            _visual_distill_inject = _format_visual_distilled_for_injection()\n"
        "            _market_inject = _format_market_for_injection()\n"
        "            # チェックポイント実機グラウンディング\n"
        "            _ckpt_inject = ''\n"
        "            _avail = globals().get('AVAILABLE_CKPTS', [])\n"
        "            if _avail:\n"
        "                _cur = globals().get('_DIFFUSION_MODEL', '')\n"
        "                _ch_ov = _get_checkpoint_override(channel_id)\n"
        "                _ckpt_inject = (\n"
        "                    chr(10) + '【利用可能チェックポイント（実機）】' + chr(10)\n"
        "                    + ', '.join(_avail) + chr(10)\n"
        "                    + f'現在: {_ch_ov or _cur}' + chr(10)\n"
        "                    + '一覧以外の名前を創作するな。空なら未配置と正直に言え。切替は set_checkpoint。' + chr(10)\n"
        "                )\n"
        "            # 画像構図注入\n"
        "            _img_desc_inj = ''\n"
        "            _rim = _recent_image_by_channel.get(channel_id)\n"
        "            if _rim and globals().get('ANTHROPIC_API_KEY'):\n"
        "                _hash = _rim.get('hash', '')\n"
        "                if _hash in _img_desc_cache:\n"
        "                    _desc = _img_desc_cache[_hash]\n"
        "                    _img_desc_inj = (\n"
        "                        chr(10) + '【添付画像の構図分析結果】' + chr(10)\n"
        "                        + f'構図: {_desc.get(\"composition\", \"\")}' + chr(10)\n"
        "                        + f'ポーズ: {_desc.get(\"pose\", \"\")}' + chr(10)\n"
        "                        + f'照明: {_desc.get(\"lighting\", \"\")}' + chr(10)\n"
        "                        + f'背景: {_desc.get(\"background\", \"\")}' + chr(10)\n"
        "                        + f'衣装: {_desc.get(\"costume\", \"\")}' + chr(10)\n"
        "                        + f'被写体: {_desc.get(\"subject\", \"\")}' + chr(10)\n"
        "                        + 'この構図を流用し被写体を差し替えて即 generate_yahuoku。選択肢列挙禁止。' + chr(10)\n"
        "                    )\n"
        "            _full_system = (_CHAT_SYSTEM\n"
        "                           + (_distill_inject if _distill_inject else '')\n"
        "                           + (_learn_inject if _learn_inject else '')\n"
        "                           + (_visual_distill_inject if _visual_distill_inject else '')\n"
        "                           + (_market_inject if _market_inject else '')\n"
        "                           + _ckpt_inject + _img_desc_inj\n"
        "                           + extra_system)",
        'G6: chat_turn _full_system modifications',
    )

    # ================================================================
    # GROUP 7: _CHAT_SYSTEM additions
    # ================================================================

    # Build the old/new anchors using the exact character sequences verified
    # from the notebook source. In the source, literal \n is backslash + n.
    _G7_OLD = (
        "は断る" + "\\n'" + "\n"
        "    '" + "\\n'" + "\n"
        "    '【ワークフロー構造】"
    )
    _G7_NEW = (
        "は断る" + "\\n'" + "\n"
        "    '" + "\\n'" + "\n"
        "    '【scene_type の使い分け（★★★ futanari 防止）】" + "\\n'" + "\n"
        "    '- 既定は solo。フェラ/オーラル → oral、挿入/セックス → sex、主観視点 → pov" + "\\n'" + "\n"
        "    '- 曖昧な依頼で oral/sex を推測しない。フェラ/挿入が明示されているか ask_clarification 後のみ" + "\\n'" + "\n"
        "    '- solo でも十分にセクシー/露出は可能（衣装・ポーズで表現）" + "\\n'" + "\n"
        "    '" + "\\n'" + "\n"
        "    '【モザイク操作の使い分け（厳守）】" + "\\n'" + "\n"
        "    '- set_mosaic_tuning → 調整完了メッセージで終わり（自動で test/bulk を呼ばない）" + "\\n'" + "\n"
        "    '- test_mosaic → 1 枚プレビュー表示（保存なし）" + "\\n'" + "\n"
        "    '- bulk_mosaic → 全選択画像に一括モザイク適用" + "\\n'" + "\n"
        "    '- 「範囲変えて」→ set_mosaic_tuning のみ。「テストして」→ test_mosaic。「全部かけて」→ bulk_mosaic" + "\\n'" + "\n"
        "    '" + "\\n'" + "\n"
        "    '【ワークフロー構造】"
    )
    src = _repl_once(src, _G7_OLD, _G7_NEW, 'G7: CHAT_SYSTEM scene_type + mosaic guidance')

    # 7b: count range in _CHAT_SYSTEM
    src = _repl_once(src,
        'count は 1〜50 の範囲で渡す（51 以上は tool 側で却下）',
        'count は 1〜200 の範囲で渡す（201 以上は tool 側で却下）',
        'G7b: CHAT_SYSTEM count range',
    )

    # ================================================================
    # Validation
    # ================================================================
    try:
        _ast.parse(src)
    except SyntaxError as e:
        raise SyntaxError(f'パッチ適用後のコードに構文エラー: {e}') from e

    return src


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# CLI テスト
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

if __name__ == '__main__':
    import json, sys

    nb_path = 'synbai_discord_bridge.ipynb'
    try:
        nb = json.load(open(nb_path, encoding='utf-8'))
    except FileNotFoundError:
        print(f'❌ {nb_path} が見つかりません')
        sys.exit(1)

    src = ''.join(nb['cells'][5]['source'])
    print(f'元のソース: {len(src)} 文字, {src.count(chr(10))+1} 行')

    patched = patch_cell5(src)
    print(f'パッチ後: {len(patched)} 文字, {patched.count(chr(10))+1} 行')
    print(f'差分: +{len(patched) - len(src)} 文字, +{patched.count(chr(10)) - src.count(chr(10))} 行')

    # 新機能の存在確認
    checks = [
        '_checkpoint_by_channel',
        '_tuning_by_channel',
        '_TUNE_RANGE',
        '_MOSAIC_TUNE_RANGE',
        '_get_effective_tuning',
        '_get_effective_mosaic',
        '_penis_mask_in_bbox',
        'analyze_image_for_prompt',
        'set_checkpoint',
        'set_tuning',
        'set_mosaic_tuning',
        'test_mosaic',
        '_get_checkpoint_override',
        '_HEAVY_TOOLS',
        'progress_fn',
        '_ckpt_inject',
        '_img_desc_inj',
        'futanari 防止',
        'モザイク操作の使い分け',
        'count は 1〜200',
    ]
    all_ok = True
    for c in checks:
        ok = c in patched
        if not ok:
            all_ok = False
        print(f'  {"✅" if ok else "❌"} {c}')

    if all_ok:
        print('\n✅ 全チェック OK — パッチ適用完了')
    else:
        print('\n❌ 一部チェック失敗')
        sys.exit(1)
