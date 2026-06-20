#!/usr/bin/env python3
"""
モザイク範囲 Discord 調整 + LoRA autocomplete のパッチスクリプト。

synbai_discord_bridge.ipynb (base bridge) の cell5/cell7 を安全に編集する。
_gen_unified_bridge.py に LoRA autocomplete を追加する。

使い方: python _patch_mosaic_tune.py
"""
import json, ast, sys

NB_PATH = 'synbai_discord_bridge.ipynb'
GEN_PATH = '_gen_unified_bridge.py'


def repl_once(src, old, new, label=''):
    count = src.count(old)
    if count == 0:
        raise ValueError(f'[{label}] アンカー未発見: {old[:100]!r}')
    if count > 1:
        raise ValueError(f'[{label}] アンカーが {count} 件ヒット: {old[:100]!r}')
    return src.replace(old, new)


def patch_cell5(src: str) -> str:
    # ━━━ 1. _set_tuning 直後にモザイク tuning インフラを挿入 ━━━
    src = repl_once(src,
        "return True, f'{key} = {v}（範囲 {lo}〜{hi}）'\n\ndef _upload_pose_image",
        ("return True, f'{key} = {v}（範囲 {lo}〜{hi}）'\n\n\n"
         "# ── モザイク範囲 チャンネル別チューニング ──\n"
         "_mosaic_tuning_by_channel: dict = {}\n"
         "_MOSAIC_TUNE_RANGE = {\n"
         "    'ellipse_scale': (0.30, 2.0),\n"
         "    'bbox_dilate_px': (0, 30),\n"
         "    'blur_passes': (2, 10),\n"
         "    'blur_kernel_ratio': (0.02, 0.20),\n"
         "    'blur_kernel_min': (11, 101),\n"
         "    'blur_sigma_ratio': (0.1, 2.0),\n"
         "    'penis_dilate_px': (0, 30),\n"
         "    'penis_ellipse_scale': (0.50, 2.0),\n"
         "    'yolo_conf': (0.05, 0.90),\n"
         "}\n"
         "_MOSAIC_INT_KEYS = {'bbox_dilate_px', 'blur_passes', 'blur_kernel_min', 'penis_dilate_px'}\n"
         "\n"
         "def _get_effective_mosaic(channel_id: int) -> dict:\n"
         "    return {**MOSAIC_CONFIG, **_mosaic_tuning_by_channel.get(channel_id, {})}\n"
         "\n"
         "def _set_mosaic_tuning(channel_id: int, key: str, value) -> tuple:\n"
         "    if key not in _MOSAIC_TUNE_RANGE:\n"
         "        return False, f'未知のキー「{key}」。可: ' + ', '.join(sorted(_MOSAIC_TUNE_RANGE))\n"
         "    lo, hi = _MOSAIC_TUNE_RANGE[key]\n"
         "    try:\n"
         "        v = float(value)\n"
         "    except Exception:\n"
         "        return False, f'value が数値でない: {value!r}'\n"
         "    v = max(lo, min(hi, v))\n"
         "    if key in _MOSAIC_INT_KEYS:\n"
         "        v = int(v)\n"
         "        if key == 'blur_kernel_min' and v % 2 == 0:\n"
         "            v += 1\n"
         "    _mosaic_tuning_by_channel.setdefault(channel_id, {})[key] = v\n"
         "    return True, f'{key} = {v}（範囲 {lo}〜{hi}）'\n"
         "\n\ndef _upload_pose_image"),
        'mosaic_tuning_infra')

    # ━━━ 2. _yolo_detect_genitals: cfg パラメータ追加 ━━━
    src = repl_once(src,
        "def _yolo_detect_genitals(img_bgr) -> list:",
        "def _yolo_detect_genitals(img_bgr, cfg: dict = None) -> list:",
        'yolo_sig')
    src = repl_once(src,
        "    device     = MOSAIC_CONFIG['yolo_device']\n    conf_thresh = MOSAIC_CONFIG['yolo_conf']",
        "    cfg = cfg or MOSAIC_CONFIG\n    device     = cfg['yolo_device']\n    conf_thresh = cfg['yolo_conf']",
        'yolo_cfg')

    # ━━━ 3. _grabcut_mask_in_bbox: cfg パラメータ追加 ━━━
    src = repl_once(src,
        "def _grabcut_mask_in_bbox(img_bgr, bbox) -> 'np.ndarray':",
        "def _grabcut_mask_in_bbox(img_bgr, bbox, cfg: dict = None) -> 'np.ndarray':",
        'grabcut_sig')
    # grabcut body: insert cfg init before first MOSAIC_CONFIG use
    # Use wider context to be unique: the function's "x1, y1, x2, y2 = bbox\n    h, w..."
    # preceding "d = MOSAIC_CONFIG" in grabcut
    # Since both grabcut and ellipse have the same pattern, we differentiate by using
    # the function's unique docstring snippet as part of the anchor
    # Approach: replace the FIRST occurrence of the dilate pattern, which is in grabcut
    # After this, the second one (in ellipse) becomes the unique remaining one

    # Actually repl_once will fail because there are 2 occurrences.
    # Let's use a longer anchor that includes something unique to grabcut.
    # grabcut has "GC_INIT_WITH_RE" later. Let's replace the entire block.
    # Better: use the line before d = MOSAIC_CONFIG in each function:
    # In grabcut the docstring mentions "GrabCut" so the sig is unique already.
    # Let's just find-and-replace on a bigger unique block.

    # grabcut's unique context: after sig replacement, function starts with
    # """BBox 内で GrabCut... then body
    # Let me use the 3-line block: shape[:2]\n    d = MOSAIC_CONFIG['bbox_dilate_px']\n    x1
    # which is shared, but since we process grabcut FIRST via idx-based approach...

    # Actually, let me just use positional replacement for this one case.
    idx_g = src.find("def _grabcut_mask_in_bbox")
    idx_e = src.find("def _ellipse_mask_in_bbox")

    # Replace in grabcut region only
    grabcut_body = src[idx_g:idx_e]
    old_g = "    d = MOSAIC_CONFIG['bbox_dilate_px']\n    x1 = max(0, x1 - d);"
    new_g = "    cfg = cfg or MOSAIC_CONFIG\n    d = cfg['bbox_dilate_px']\n    x1 = max(0, x1 - d);"
    assert old_g in grabcut_body, 'grabcut dilate anchor not found'
    assert grabcut_body.count(old_g) == 1, 'grabcut dilate anchor not unique in region'
    grabcut_body_new = grabcut_body.replace(old_g, new_g, 1)
    src = src[:idx_g] + grabcut_body_new + src[idx_e:]
    print('  ✓ grabcut_cfg_init (positional)')

    # Now remaining MOSAIC_CONFIG refs in grabcut → cfg
    src = repl_once(src,
        "MOSAIC_CONFIG['grabcut_iter'], cv2.GC_INIT_WITH_RE",
        "cfg['grabcut_iter'], cv2.GC_INIT_WITH_RE",
        'grabcut_iter')
    src = repl_once(src,
        "MOSAIC_CONFIG['grabcut_fg_dilate_px']",
        "cfg['grabcut_fg_dilate_px']",
        'grabcut_fg')

    # ━━━ 4. _ellipse_mask_in_bbox: cfg パラメータ追加 ━━━
    src = repl_once(src,
        "def _ellipse_mask_in_bbox(img_bgr, bbox) -> 'np.ndarray':",
        "def _ellipse_mask_in_bbox(img_bgr, bbox, cfg: dict = None) -> 'np.ndarray':",
        'ellipse_sig')
    # Now the ellipse's MOSAIC_CONFIG['bbox_dilate_px'] is the only one left
    src = repl_once(src,
        "    d = MOSAIC_CONFIG['bbox_dilate_px']\n    x1 = max(0, x1 - d); y1 = max(0, y1 - d)",
        "    cfg = cfg or MOSAIC_CONFIG\n    d = cfg['bbox_dilate_px']\n    x1 = max(0, x1 - d); y1 = max(0, y1 - d)",
        'ellipse_cfg_init')
    src = repl_once(src,
        "MOSAIC_CONFIG.get('ellipse_scale', 1.25)",
        "cfg.get('ellipse_scale', 1.25)",
        'ellipse_scale')

    # ━━━ 5. _penis_mask_in_bbox: cfg パラメータ追加 ━━━
    src = repl_once(src,
        "def _penis_mask_in_bbox(img_bgr, bbox) -> 'np.ndarray':",
        "def _penis_mask_in_bbox(img_bgr, bbox, cfg: dict = None) -> 'np.ndarray':",
        'penis_sig')
    src = repl_once(src,
        "    d = MOSAIC_CONFIG.get('penis_dilate_px', 6)",
        "    cfg = cfg or MOSAIC_CONFIG\n    d = cfg.get('penis_dilate_px', 6)",
        'penis_cfg')
    src = repl_once(src,
        "MOSAIC_CONFIG.get('penis_mask_shape', 'rect')",
        "cfg.get('penis_mask_shape', 'rect')",
        'penis_shape')
    src = repl_once(src,
        "MOSAIC_CONFIG.get('penis_ellipse_scale', 1.15)",
        "cfg.get('penis_ellipse_scale', 1.15)",
        'penis_escale')

    # ━━━ 6. _mask_in_bbox dispatcher: cfg パラメータ追加 ━━━
    src = repl_once(src,
        "def _mask_in_bbox(img_bgr, bbox, label='pussy') -> 'np.ndarray':",
        "def _mask_in_bbox(img_bgr, bbox, label='pussy', cfg: dict = None) -> 'np.ndarray':",
        'mask_disp_sig')
    # Replace the body
    src = repl_once(src,
        ("    if MOSAIC_CONFIG.get('mask_shape', 'ellipse') == 'grabcut':\n"
         "        return _grabcut_mask_in_bbox(img_bgr, bbox)\n"
         "    if label == 'penis':\n"
         "        return _penis_mask_in_bbox(img_bgr, bbox)\n"
         "    return _ellipse_mask_in_bbox(img_bgr, bbox)"),
        ("    cfg = cfg or MOSAIC_CONFIG\n"
         "    if cfg.get('mask_shape', 'ellipse') == 'grabcut':\n"
         "        return _grabcut_mask_in_bbox(img_bgr, bbox, cfg=cfg)\n"
         "    if label == 'penis':\n"
         "        return _penis_mask_in_bbox(img_bgr, bbox, cfg=cfg)\n"
         "    return _ellipse_mask_in_bbox(img_bgr, bbox, cfg=cfg)"),
        'mask_disp_body')

    # ━━━ 7. _apply_gaussian_blur: cfg パラメータ追加 ━━━
    src = repl_once(src,
        "def _apply_gaussian_blur(img_bgr, mask_uint8) -> 'np.ndarray':",
        "def _apply_gaussian_blur(img_bgr, mask_uint8, cfg: dict = None) -> 'np.ndarray':",
        'blur_sig')
    src = repl_once(src,
        "    short_side = min(h, w)\n    k = max(MOSAIC_CONFIG['blur_kernel_min']",
        "    cfg = cfg or MOSAIC_CONFIG\n    short_side = min(h, w)\n    k = max(cfg['blur_kernel_min']",
        'blur_cfg')
    src = repl_once(src,
        "MOSAIC_CONFIG['blur_kernel_ratio']",
        "cfg['blur_kernel_ratio']",
        'blur_kr')
    src = repl_once(src,
        "MOSAIC_CONFIG['blur_sigma_ratio']",
        "cfg['blur_sigma_ratio']",
        'blur_sr')
    src = repl_once(src,
        "MOSAIC_CONFIG.get('blur_passes', 1)",
        "cfg.get('blur_passes', 1)",
        'blur_passes')

    # ━━━ 8. _build_mosaic_image: cfg パラメータ追加 ━━━
    # _build_mosaic_image と _build_preview_image に同じ部分文字列が存在するため、
    # 位置ベースで _build_mosaic_image 領域を先に処理する
    src = repl_once(src,
        "def _build_mosaic_image(src_path: str) -> dict:",
        "def _build_mosaic_image(src_path: str, cfg: dict = None) -> dict:",
        'mosaic_sig')

    idx_bm = src.find("def _build_mosaic_image")
    idx_bp = src.find("def _build_preview_image")
    mosaic_region = src[idx_bm:idx_bp]

    # yolo call (unique within region)
    old_yolo = "        boxes = _yolo_detect_genitals(img)\n        if not boxes:"
    new_yolo = "        cfg = cfg or MOSAIC_CONFIG\n        boxes = _yolo_detect_genitals(img, cfg=cfg)\n        if not boxes:"
    assert mosaic_region.count(old_yolo) == 1, 'mosaic yolo anchor not unique in region'
    mosaic_region = mosaic_region.replace(old_yolo, new_yolo, 1)
    print('  ✓ mosaic_yolo (positional)')

    # mask call (unique within region)
    old_mask = "combined_mask = np.maximum(combined_mask, _mask_in_bbox(img, (x1, y1, x2, y2), label))\n        area_ratio"
    new_mask = "combined_mask = np.maximum(combined_mask, _mask_in_bbox(img, (x1, y1, x2, y2), label, cfg=cfg))\n        area_ratio"
    assert mosaic_region.count(old_mask) == 1, 'mosaic mask anchor not unique in region'
    mosaic_region = mosaic_region.replace(old_mask, new_mask, 1)
    print('  ✓ mosaic_mask (positional)')

    # blur call (note: double space before =)
    old_blur = "out_img  = _apply_gaussian_blur(img, combined_mask)\n        today"
    new_blur = "out_img  = _apply_gaussian_blur(img, combined_mask, cfg=cfg)\n        today"
    assert mosaic_region.count(old_blur) == 1, 'mosaic blur anchor not unique in region'
    mosaic_region = mosaic_region.replace(old_blur, new_blur, 1)
    print('  ✓ mosaic_blur (positional)')

    src = src[:idx_bm] + mosaic_region + src[idx_bp:]

    # ━━━ 9. _build_preview_image: cfg パラメータ追加 ━━━
    src = repl_once(src,
        "def _build_preview_image(src_path: str) -> dict:",
        "def _build_preview_image(src_path: str, cfg: dict = None) -> dict:",
        'preview_sig')

    # Now the remaining yolo/mask calls are unique (only in _build_preview_image)
    src = repl_once(src,
        "        boxes = _yolo_detect_genitals(img)\n        if not boxes:",
        "        cfg = cfg or MOSAIC_CONFIG\n        boxes = _yolo_detect_genitals(img, cfg=cfg)\n        if not boxes:",
        'preview_yolo')
    src = repl_once(src,
        "box_color  = MOSAIC_CONFIG['preview_box_color']",
        "box_color  = cfg['preview_box_color']",
        'preview_bc')
    src = repl_once(src,
        "mask_color = MOSAIC_CONFIG['preview_mask_color']",
        "mask_color = cfg['preview_mask_color']",
        'preview_mc')
    src = repl_once(src,
        "mask_alpha = MOSAIC_CONFIG['preview_mask_alpha']",
        "mask_alpha = cfg['preview_mask_alpha']",
        'preview_ma')
    src = repl_once(src,
        "combined_mask = np.maximum(combined_mask, _mask_in_bbox(img, (x1, y1, x2, y2), label))",
        "combined_mask = np.maximum(combined_mask, _mask_in_bbox(img, (x1, y1, x2, y2), label, cfg=cfg))",
        'preview_mask')

    # ━━━ 10. _build_mosaic_image_preview 新規追加（_build_preview_image 直後） ━━━
    src = repl_once(src,
        "    except Exception as e:\n        return {'ok': False, 'error': str(e)}\n\n\ndef _save_selected",
        ("    except Exception as e:\n"
         "        return {'ok': False, 'error': str(e)}\n"
         "\n"
         "\n"
         "def _build_mosaic_image_preview(src_path: str, cfg: dict = None) -> dict:\n"
         "    import cv2, numpy as np\n"
         "    try:\n"
         "        img = cv2.imread(src_path)\n"
         "        if img is None:\n"
         "            return {'ok': False, 'error': f'画像読み込み失敗: {src_path}'}\n"
         "        cfg = cfg or MOSAIC_CONFIG\n"
         "        boxes = _yolo_detect_genitals(img, cfg=cfg)\n"
         "        if not boxes:\n"
         "            return {'ok': False, 'boxes': [], 'conf_max': 0.0, 'mask_area_ratio': 0.0, 'error': '検出 0 件'}\n"
         "        h, w = img.shape[:2]\n"
         "        combined_mask = np.zeros((h, w), dtype=np.uint8)\n"
         "        for (x1, y1, x2, y2, conf, label) in boxes:\n"
         "            combined_mask = np.maximum(combined_mask, _mask_in_bbox(img, (x1, y1, x2, y2), label, cfg=cfg))\n"
         "        area_ratio = float(combined_mask.sum() / 255) / (h * w)\n"
         "        conf_max = max(b[4] for b in boxes)\n"
         "        if combined_mask.sum() == 0:\n"
         "            return {'ok': False, 'boxes': boxes, 'conf_max': conf_max, 'mask_area_ratio': 0.0, 'error': 'マスク空'}\n"
         "        out_img = _apply_gaussian_blur(img, combined_mask, cfg=cfg)\n"
         "        _, buf = cv2.imencode('.png', out_img)\n"
         "        return {'ok': True, 'boxes': boxes, 'conf_max': conf_max, 'mask_area_ratio': area_ratio, 'mosaic_bytes': buf.tobytes()}\n"
         "    except Exception as e:\n"
         "        return {'ok': False, 'error': str(e)}\n"
         "\n"
         "\n"
         "def _save_selected"),
        'mosaic_preview_func')

    # ━━━ 11. _finalize_review: cfg 配線 ━━━
    src = repl_once(src,
        "res = await _asyncio.to_thread(_build_mosaic_image, info['path'])",
        "res = await _asyncio.to_thread(_build_mosaic_image, info['path'], cfg=_get_effective_mosaic(channel_id))",
        'finalize_cfg')

    # ━━━ 12. _bulk_mosaic: cfg 配線 ━━━
    src = repl_once(src,
        "result = await _asyncio.to_thread(_build_mosaic_image, info['path'])",
        "result = await _asyncio.to_thread(_build_mosaic_image, info['path'], cfg=_get_effective_mosaic(channel_id))",
        'bulk_cfg')

    # ━━━ 13. _NL_TOOLS に set_mosaic_tuning 追加 ━━━
    NL_ANCHOR = (
        "                'required': ['key', 'value'],\n"
        "            },\n"
        "        },\n"
        "    },\n"
        "    {\n"
        "        'type': 'function',\n"
        "        'function': {\n"
        "            'name': 'get_queue_count',")
    NL_NEW = (
        "                'required': ['key', 'value'],\n"
        "            },\n"
        "        },\n"
        "    },\n"
        "    {\n"
        "        'type': 'function',\n"
        "        'function': {\n"
        "            'name': 'set_mosaic_tuning',\n"
        "            'description': ('モザイク被覆範囲をこのチャンネルだけ調整。「楕円大きく=ellipse_scale」「ぼかし弱く=blur_passes 減」等。'\n"
        "                           'key: ellipse_scale / bbox_dilate_px / blur_passes / blur_kernel_ratio / blur_kernel_min / blur_sigma_ratio / penis_dilate_px / penis_ellipse_scale / yolo_conf'),\n"
        "            'parameters': {\n"
        "                'type': 'object',\n"
        "                'properties': {'key': {'type': 'string'}, 'value': {'type': 'number'}},\n"
        "                'required': ['key', 'value'],\n"
        "            },\n"
        "        },\n"
        "    },\n"
        "    {\n"
        "        'type': 'function',\n"
        "        'function': {\n"
        "            'name': 'get_queue_count',")
    src = repl_once(src, NL_ANCHOR, NL_NEW, 'nl_tools_mosaic')

    # ━━━ 14. _execute_tool に set_mosaic_tuning ディスパッチ追加 ━━━
    EXEC_ANCHOR = (
        "if tool_name == 'set_tuning':\n"
        "            _ok, _msg = _set_tuning(channel_id, str(params.get('key', '')).strip(), params.get('value'))\n"
        "            await channel.send(('⚙️ ' if _ok else '⚠️ ') + _msg)\n"
        "            return _msg")
    EXEC_NEW = (
        "if tool_name == 'set_tuning':\n"
        "            _ok, _msg = _set_tuning(channel_id, str(params.get('key', '')).strip(), params.get('value'))\n"
        "            await channel.send(('⚙️ ' if _ok else '⚠️ ') + _msg)\n"
        "            return _msg\n"
        "        if tool_name == 'set_mosaic_tuning':\n"
        "            _ok, _msg = _set_mosaic_tuning(channel_id, str(params.get('key', '')).strip(), params.get('value'))\n"
        "            await channel.send(('⚙️ ' if _ok else '⚠️ ') + _msg)\n"
        "            return _msg")
    src = repl_once(src, EXEC_ANCHOR, EXEC_NEW, 'exec_mosaic')

    # ━━━ 15. _CHAT_SYSTEM 例外リストに set_mosaic_tuning 追加 ━━━
    src = repl_once(src,
        "set_tuning / set_checkpoint / get_queue_count",
        "set_tuning / set_mosaic_tuning / set_checkpoint / get_queue_count",
        'exception_list')

    return src


def patch_cell7(src: str) -> str:
    # ━━━ 1. /tune_reset 直後にモザイクスラッシュ 4 個挿入 ━━━
    C7_ANCHOR = (
        "    _tuning_by_channel.pop(itx.channel_id, None)\n"
        "    await itx.response.send_message('✅ 調整値を既定に戻しました', ephemeral=True)\n"
        "\n\n# ── /queue")

    C7_NEW = (
        "    _tuning_by_channel.pop(itx.channel_id, None)\n"
        "    await itx.response.send_message('✅ 調整値を既定に戻しました', ephemeral=True)\n"
        "\n\n"
        "# ── モザイク範囲チューニング スラッシュ ──\n"
        "@tree.command(name='mosaic_tune', description='モザイク被覆範囲を調整（チャンネル別・揮発）', guild=_GUILD)\n"
        "@app_commands.describe(key='モザイクキー', value='値（範囲に自動クランプ）')\n"
        "async def cmd_mosaic_tune(itx: discord.Interaction, key: str, value: float):\n"
        "    if not _ch_ok(itx):\n"
        "        return await itx.response.send_message('このチャンネルでは使えません', ephemeral=True)\n"
        "    ok, msg = _set_mosaic_tuning(itx.channel_id, key, value)\n"
        "    await itx.response.send_message(('✅ ' if ok else '⚠️ ') + msg, ephemeral=True)\n"
        "\n"
        "@cmd_mosaic_tune.autocomplete('key')\n"
        "async def _mosaic_tune_ac(itx: discord.Interaction, current: str):\n"
        "    cur = (current or '').lower()\n"
        "    return [app_commands.Choice(name=k, value=k) for k in sorted(_MOSAIC_TUNE_RANGE) if cur in k.lower()][:25]\n"
        "\n"
        "@tree.command(name='mosaic_tune_show', description='モザイク範囲の現在値を表示', guild=_GUILD)\n"
        "async def cmd_mosaic_tune_show(itx: discord.Interaction):\n"
        "    if not _ch_ok(itx):\n"
        "        return await itx.response.send_message('このチャンネルでは使えません', ephemeral=True)\n"
        "    eff = _get_effective_mosaic(itx.channel_id)\n"
        "    overrides = _mosaic_tuning_by_channel.get(itx.channel_id, {})\n"
        "    lines = []\n"
        "    for k in sorted(_MOSAIC_TUNE_RANGE):\n"
        "        v = eff.get(k, MOSAIC_CONFIG.get(k, '?'))\n"
        "        mark = ' ✏️' if k in overrides else ''\n"
        "        lo, hi = _MOSAIC_TUNE_RANGE[k]\n"
        "        lines.append(f'`{k}` = **{v}**  ({lo}〜{hi}){mark}')\n"
        "    await itx.response.send_message('\\n'.join(lines), ephemeral=True)\n"
        "\n"
        "@tree.command(name='mosaic_tune_reset', description='モザイク範囲調整を既定に戻す', guild=_GUILD)\n"
        "async def cmd_mosaic_tune_reset(itx: discord.Interaction):\n"
        "    if not _ch_ok(itx):\n"
        "        return await itx.response.send_message('このチャンネルでは使えません', ephemeral=True)\n"
        "    _mosaic_tuning_by_channel.pop(itx.channel_id, None)\n"
        "    await itx.response.send_message('✅ モザイク範囲を既定に戻しました', ephemeral=True)\n"
        "\n"
        "@tree.command(name='mosaic_test', description='直近画像でモザイクテスト（BBox+モザイク結果を表示、保存しない）', guild=_GUILD)\n"
        "async def cmd_mosaic_test(itx: discord.Interaction):\n"
        "    if not _ch_ok(itx):\n"
        "        return await itx.response.send_message('このチャンネルでは使えません', ephemeral=True)\n"
        "    await itx.response.defer(ephemeral=True)\n"
        "    ch_images = {sid: info for sid, info in _pending_images.items() if info.get('channel_id') == itx.channel_id}\n"
        "    if not ch_images:\n"
        "        return await itx.followup.send('⚠️ このチャンネルに画像がありません', ephemeral=True)\n"
        "    latest_sid = max(ch_images.keys(), key=lambda s: ch_images[s].get('registered_at', _datetime.min))\n"
        "    info = ch_images[latest_sid]\n"
        "    src_path = info.get('path', '')\n"
        "    if not src_path or not os.path.isfile(src_path):\n"
        "        return await itx.followup.send(f'⚠️ 画像ファイルが見つかりません: {src_path}', ephemeral=True)\n"
        "    eff_cfg = _get_effective_mosaic(itx.channel_id)\n"
        "    preview_result = await asyncio.to_thread(_build_preview_image, src_path, cfg=eff_cfg)\n"
        "    mosaic_result = await asyncio.to_thread(_build_mosaic_image_preview, src_path, cfg=eff_cfg)\n"
        "    files = []\n"
        "    desc_parts = []\n"
        "    if preview_result.get('ok'):\n"
        "        files.append(discord.File(_io.BytesIO(preview_result['preview_bytes']), filename='preview_bbox.png'))\n"
        "        boxes = preview_result.get('boxes', [])\n"
        "        desc_parts.append(f'検出: {len(boxes)} 件 (conf max {preview_result.get(\"conf_max\", 0):.2f})')\n"
        "    else:\n"
        "        desc_parts.append(f'⚠️ BBox プレビュー失敗: {preview_result.get(\"error\", \"?\")}')\n"
        "    if mosaic_result.get('ok'):\n"
        "        files.append(discord.File(_io.BytesIO(mosaic_result['mosaic_bytes']), filename='mosaic_test.png'))\n"
        "        desc_parts.append(f'マスク面積比: {mosaic_result.get(\"mask_area_ratio\", 0):.3f}')\n"
        "    else:\n"
        "        desc_parts.append(f'⚠️ モザイク失敗: {mosaic_result.get(\"error\", \"?\")}')\n"
        "    overrides = _mosaic_tuning_by_channel.get(itx.channel_id, {})\n"
        "    if overrides:\n"
        "        desc_parts.append('調整中: ' + ', '.join(f'{k}={v}' for k, v in overrides.items()))\n"
        "    msg = '\\n'.join(desc_parts)\n"
        "    if files:\n"
        "        await itx.followup.send(msg, files=files, ephemeral=True)\n"
        "    else:\n"
        "        await itx.followup.send(msg, ephemeral=True)\n"
        "\n\n# ── /queue")

    src = repl_once(src, C7_ANCHOR, C7_NEW, 'cell7_mosaic_cmds')

    # ━━━ 2. InspectButton の _build_preview_image に cfg 追加 ━━━
    src = repl_once(src,
        "result = await asyncio.to_thread(_build_preview_image, info['path'])",
        "result = await asyncio.to_thread(_build_preview_image, info['path'], cfg=_get_effective_mosaic(info.get('channel_id', 0)))",
        'inspect_cfg')

    return src


def patch_gen_unified(src: str) -> str:
    ANCHOR = "', ephemeral=True)\n\n\n@tree.command(name='lora_list'"
    NEW = (
        "', ephemeral=True)\n"
        "\n"
        "@cmd_lora.autocomplete('name')\n"
        "async def _lora_autocomplete(itx: discord.Interaction, current: str):\n"
        "    cur = (current or '').lower()\n"
        "    return [app_commands.Choice(name=f, value=f) for f in _list_lora_files() if cur in f.lower()][:25]\n"
        "\n\n@tree.command(name='lora_list'")
    src = repl_once(src, ANCHOR, NEW, 'lora_ac')
    return src


def main():
    with open(NB_PATH, encoding='utf-8') as f:
        nb = json.load(f)

    src5 = ''.join(nb['cells'][5]['source'])
    src7 = ''.join(nb['cells'][7]['source'])
    print(f'cell5: {len(src5)} chars')
    print(f'cell7: {len(src7)} chars')

    new5 = patch_cell5(src5)
    new7 = patch_cell7(src7)
    print(f'cell5 after: {len(new5)} chars (+{len(new5)-len(src5)})')
    print(f'cell7 after: {len(new7)} chars (+{len(new7)-len(src7)})')

    # Write back
    nb['cells'][5]['source'] = [line + '\n' for line in new5.split('\n')]
    if nb['cells'][5]['source']:
        nb['cells'][5]['source'][-1] = nb['cells'][5]['source'][-1].rstrip('\n')
    nb['cells'][7]['source'] = [line + '\n' for line in new7.split('\n')]
    if nb['cells'][7]['source']:
        nb['cells'][7]['source'][-1] = nb['cells'][7]['source'][-1].rstrip('\n')

    with open(NB_PATH, 'w', encoding='utf-8') as f:
        json.dump(nb, f, ensure_ascii=False, indent=1)

    # Validate JSON
    with open(NB_PATH, encoding='utf-8') as f:
        nb2 = json.load(f)
    print('✅ JSON valid')

    # Compile all cells
    for i, cell in enumerate(nb2['cells']):
        if cell['cell_type'] != 'code':
            continue
        code = ''.join(cell['source'])
        lines = []
        for line in code.split('\n'):
            stripped = line.lstrip()
            if stripped.startswith('!') or stripped.startswith('%'):
                lines.append(line[:len(line)-len(stripped)] + 'pass  # magic')
            else:
                lines.append(line)
        code_clean = '\n'.join(lines)
        try:
            compile(code_clean, f'cell{i}', 'exec', flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
        except SyntaxError as e:
            print(f'❌ cell{i} SyntaxError: {e}')
            sys.exit(1)
    print('✅ All cells compile OK')

    # Patch _gen_unified_bridge.py
    with open(GEN_PATH, encoding='utf-8') as f:
        gen_src = f.read()
    new_gen = patch_gen_unified(gen_src)
    with open(GEN_PATH, 'w', encoding='utf-8') as f:
        f.write(new_gen)
    print(f'✅ {GEN_PATH} patched (+{len(new_gen)-len(gen_src)} chars)')
    compile(new_gen, GEN_PATH, 'exec')
    print(f'✅ {GEN_PATH} compiles OK')

    print('\n🎉 全パッチ完了')


if __name__ == '__main__':
    main()
