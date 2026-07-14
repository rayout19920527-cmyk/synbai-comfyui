#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""_patch_simplify_wf.py

synbai_discord_bridge.ipynb の cell4/cell5 から Detailer / Detail Daemon を完全削除し、
プロンプト定数を改善するパッチスクリプト。

使い方:
    python -X utf8 _patch_simplify_wf.py
"""
import json, ast, sys, os

NB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       'synbai_discord_bridge.ipynb')

# ── ヘルパー ──────────────────────────────────────────────────────────

def _repl_once(src: str, old: str, new: str, label: str) -> str:
    """1 回だけ置換。0 件または 2 件以上で即エラー。"""
    count = src.count(old)
    if count == 0:
        raise AssertionError(
            f'[patch] 置換対象が見つかりません: {label}\n  対象: {old[:120]!r}')
    if count > 1:
        raise AssertionError(
            f'[patch] 置換対象が {count} 箇所あります（1 箇所のみ期待）: {label}\n  対象: {old[:120]!r}')
    return src.replace(old, new, 1)


def _repl_delete(src: str, old: str, label: str) -> str:
    """文字列を削除（空文字列で置換）。"""
    return _repl_once(src, old, '', label)


def _strip_magics(src: str) -> str:
    """IPython マジック行を pass に置き換えて AST 検証可能にする。"""
    out = []
    for ln in src.split('\n'):
        st = ln.lstrip()
        indent = ln[:len(ln) - len(st)]
        if st.startswith('!') or st.startswith('%'):
            out.append(indent + 'pass  # magic')
        else:
            out.append(ln)
    return '\n'.join(out)


def _check(src: str, tag: str):
    """AST 構文検証（top-level await 対応）。"""
    compile(_strip_magics(src), tag, 'exec', flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)


def set_src(nb, idx, new_src: str):
    """ノートブックセルに正しい行分割で書き戻す。"""
    lines = new_src.split('\n')
    result = []
    for i, line in enumerate(lines):
        if i < len(lines) - 1:
            result.append(line + '\n')
        else:
            result.append(line)
    nb['cells'][idx]['source'] = result


# ── メイン ────────────────────────────────────────────────────────────

def main():
    print('=== _patch_simplify_wf.py: Detailer/Detail Daemon 削除 + プロンプト改善 ===')
    print(f'対象: {NB_PATH}')

    nb = json.load(open(NB_PATH, encoding='utf-8'))
    src4 = ''.join(nb['cells'][4]['source'])
    src5 = ''.join(nb['cells'][5]['source'])
    n_replacements = 0

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # cell4 パッチ
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    # A1. PROMPT_TUNING から 7 キー削除
    src4 = _repl_delete(src4,
        "    'detail_amount':   0.0,\n"
        "    'detailer_cfg':    1.5,\n",
        'A1a: detail_amount/detailer_cfg 削除')
    n_replacements += 1

    src4 = _repl_delete(src4,
        "    'detailer_face_denoise':    0.45,\n"
        "    'detailer_genital_denoise': 0.35,\n"
        "    'detailer_hand_denoise':    0.40,\n"
        "    'detailer_male_denoise':    0.35,\n",
        'A1b: detailer_*_denoise 4 キー削除')
    n_replacements += 1

    src4 = _repl_delete(src4,
        "    'speed_mode':      0,\n",
        'A1c: speed_mode 削除')
    n_replacements += 1

    # A2. _TUNE_RANGE 全体置換
    OLD_TUNE_RANGE_4 = (
        "_TUNE_RANGE = {\n"
        "    'cfg': (1.0, 4.0), 'detailer_cfg': (1.0, 4.0),\n"
        "    'detail_amount': (0.0, 1.0), 'controlnet_strength': (0.0, 1.5),\n"
        "    'male_lora_strength': (0.0, 1.5), 'breast_slider_strength': (0.0, 1.5),\n"
        "    'lora33_strength': (0.0, 1.5), 'lora46_strength': (0.0, 1.5),\n"
        "    'detailer_face_denoise': (0.0, 1.0), 'detailer_genital_denoise': (0.0, 1.0),\n"
        "    'detailer_hand_denoise': (0.0, 1.0), 'detailer_male_denoise': (0.0, 1.0),\n"
        "    'shift': (1, 10), 'japanese_anchor': (0, 1), 'photoreal': (0, 1),\n"
        "    'speed_mode': (0, 1),\n"
        "}"
    )
    NEW_TUNE_RANGE_4 = (
        "_TUNE_RANGE = {\n"
        "    'cfg': (1.0, 4.0), 'controlnet_strength': (0.0, 1.5),\n"
        "    'male_lora_strength': (0.0, 1.5), 'breast_slider_strength': (0.0, 1.5),\n"
        "    'lora33_strength': (0.0, 1.5), 'lora46_strength': (0.0, 1.5),\n"
        "    'shift': (1, 10), 'japanese_anchor': (0, 1), 'photoreal': (0, 1),\n"
        "    'japanese_style': (0, 1),\n"
        "}"
    )
    src4 = _repl_once(src4, OLD_TUNE_RANGE_4, NEW_TUNE_RANGE_4,
                       'A2: _TUNE_RANGE 置換')
    n_replacements += 1

    # A3. _DETAILER_ENABLED ブロック全体削除
    # 行 728〜752 の _REQUIRED_YOLO + _DETAILER_ENABLED + YOLO チェック
    OLD_DETAILER_BLOCK = (
        "# ── Detailer 用 YOLO ファイル存在チェック ──────────────────────────────\n"
        "_ULTRA_DIR = '/content/ComfyUI/models/ultralytics'\n"
        "_REQUIRED_YOLO = [\n"
        "    ('bbox/face_yolov8m.pt', '顔 Detailer'),\n"
        "    ('segm/person_yolov8m-seg.pt', '人物 seg（股間 Detailer 用）'),\n"
        "]\n"
        "print('🔍 YOLO ファイル確認...')\n"
        "_DETAILER_ENABLED = True\n"
        "for _rel, _desc in _REQUIRED_YOLO:\n"
        "    _yp = os.path.join(_ULTRA_DIR, _rel)\n"
        "    if os.path.exists(_yp):\n"
        "        print(f'   ✅ YOLO: {_rel}')\n"
        "    else:\n"
        "        print(f'   ⚠️  YOLO 不在: {_rel}（{_desc}）— setup ノート再実行が必要')\n"
        "        _DETAILER_ENABLED = False\n"
        "if _DETAILER_ENABLED:\n"
        "    print('   ✅ Detailer 二段: 有効')\n"
        "else:\n"
        "    print('   ⚠️  Detailer 二段: 無効（YOLO 不在 → 1パス生成にフォールバック）')\n"
        "# 専用股間 BBox 検出器の任意チェック（setup 再実行で自動 DL される）\n"
        "_pussy_check = os.path.join(_ULTRA_DIR, 'bbox/Pussy.pt')\n"
        "if os.path.exists(_pussy_check):\n"
        "    print('   ✅ 専用 BBox: bbox/Pussy.pt（股間ピンポイント Detailer 有効）')\n"
        "else:\n"
        "    print('   ℹ️  bbox/Pussy.pt 不在: setup ノート再実行で自動 DL（不在時は person-seg フォールバック動作）')"
    )
    src4 = _repl_delete(src4, OLD_DETAILER_BLOCK,
                         'A3: _DETAILER_ENABLED ブロック全体削除')
    n_replacements += 1

    # A4. node 7 negative に解剖用語追加
    src4 = _repl_once(src4,
        "'7':  {'class_type': 'CLIPTextEncode',\n"
        "               'inputs': {'clip': ['56', 0], 'text': ''}}",
        "'7':  {'class_type': 'CLIPTextEncode',\n"
        "               'inputs': {'clip': ['56', 0], 'text': 'deformed anatomy, extra fingers, missing fingers, fused digits, extra limbs, missing limbs, futanari, woman with penis'}}",
        'A4: node 7 negative 追加')
    n_replacements += 1

    # A5. node 43 SaveImage 固定化
    src4 = _repl_once(src4,
        "'43': {'class_type': 'SaveImage',\n"
        "               'inputs': {'images': ['77', 0] if _DETAILER_ENABLED else ['8', 0],\n"
        "                          'filename_prefix': save_prefix}},",
        "'43': {'class_type': 'SaveImage',\n"
        "               'inputs': {'images': ['8', 0],\n"
        "                          'filename_prefix': save_prefix}},",
        'A5: node 43 SaveImage 固定化')
    n_replacements += 1

    # A6. Detail Daemon ブロック全体 + speed_mode 行を削除し、else 分岐のみ残す
    OLD_DETAIL_DAEMON = (
        "    # ================================================================\n"
        "    # Detail Daemon (detail_amount > 0 → node 3 を SamplerCustomAdvanced 化)\n"
        "    # ================================================================\n"
        "    _skip_detailers = bool(t.get('speed_mode', 0))\n"
        "\n"
        "    if t.get('detail_amount', 0) > 0:\n"
        "        # node 3 (KSampler) を SamplerCustomAdvanced 系に差替\n"
        "        del wf['3']\n"
        "        wf['3s'] = {'class_type': 'KSamplerSelect',\n"
        "                    'inputs': {'sampler_name': 'euler'}}\n"
        "        wf['3d'] = {'class_type': 'DetailDaemonSamplerNode',\n"
        "                    'inputs': {'sampler': ['3s', 0],\n"
        "                               'detail_amount': t['detail_amount']}}\n"
        "        wf['3n'] = {'class_type': 'RandomNoise',\n"
        "                    'inputs': {'noise_seed': 0}}\n"
        "        wf['3g'] = {'class_type': 'CFGGuider',\n"
        "                    'inputs': {'model': _sampler_model,\n"
        "                               'positive': ['6', 0], 'negative': ['7', 0],\n"
        "                               'cfg': t['cfg']}}\n"
        "        wf['3b'] = {'class_type': 'BasicScheduler',\n"
        "                    'inputs': {'model': _sampler_model,\n"
        "                               'scheduler': 'simple', 'steps': 9, 'denoise': 1.0}}\n"
        "        wf['3'] = {'class_type': 'SamplerCustomAdvanced',\n"
        "                   'inputs': {'noise': ['3n', 0], 'guider': ['3g', 0],\n"
        "                              'sampler': ['3d', 0], 'sigmas': ['3b', 0],\n"
        "                              'latent_image': ['59', 0]}}\n"
        "    else:\n"
        "        # 通常 KSampler: ControlNet 経由モデルを反映\n"
        "        wf['3']['inputs']['model'] = _sampler_model"
    )
    NEW_DETAIL_DAEMON = (
        "    # ControlNet 経由モデルを反映\n"
        "    wf['3']['inputs']['model'] = _sampler_model"
    )
    src4 = _repl_once(src4, OLD_DETAIL_DAEMON, NEW_DETAIL_DAEMON,
                       'A6: Detail Daemon ブロック削除')
    n_replacements += 1

    # A7. Detailer ブロック全体（if _DETAILER_ENABLED: から return wf の手前まで）削除
    OLD_DETAILER_WF = (
        "    # ================================================================\n"
        "    # speed_mode: Detailer スキップ + SaveImage 直結\n"
        "    # ================================================================\n"
        "    _last_img = ['8', 0]  # VAEDecode 出力\n"
        "\n"
        "    if _DETAILER_ENABLED and not _skip_detailers:\n"
        "        # 既存の node 71/77 が wf に入っている → _last_img を node 77 に\n"
        "        _last_img = ['77', 0]\n"
        "\n"
        "        # ── 手 Detailer (80/81) ──────────────────────────────────\n"
        "        _hand_yolo = f'{_MODELS_DIR}/ultralytics/bbox/hand_yolov8s.pt'\n"
        "        if _os4.path.exists(_hand_yolo):\n"
        "            wf['79'] = {'class_type': 'CLIPTextEncode',\n"
        "                        'inputs': {'clip': _clip_out,\n"
        "                                   'text': ('detailed hands, accurate fingers, correct number of fingers, '\n"
        "                                            'no extra digits, no fused digits, five fingers per hand, '\n"
        "                                            'natural hand proportions, realistic hand anatomy')}}\n"
        "            wf['80'] = {'class_type': 'UltralyticsDetectorProvider',\n"
        "                        'inputs': {'model_name': 'bbox/hand_yolov8s.pt'}}\n"
        "            wf['81'] = {'class_type': 'FaceDetailer',\n"
        "                        'inputs': {'image': _last_img, 'model': ['61', 0], 'clip': _clip_out,\n"
        "                                   'vae': ['17', 0], 'positive': ['79', 0], 'negative': ['78', 0],\n"
        "                                   'bbox_detector': ['80', 0],\n"
        "                                   'guide_size': 512, 'guide_size_for': True, 'max_size': 1024,\n"
        "                                   'seed': 0, 'steps': 9,\n"
        "                                   'cfg': t.get('detailer_cfg', t['cfg']),\n"
        "                                   'sampler_name': 'euler',\n"
        "                                   'scheduler': 'simple',\n"
        "                                   'denoise': t.get('detailer_hand_denoise', 0.40),\n"
        "                                   'feather': 40,\n"
        "                                   'noise_mask': False, 'force_inpaint': False,\n"
        "                                   'bbox_threshold': 0.5, 'bbox_dilation': 15, 'bbox_crop_factor': 3.0,\n"
        "                                   'sam_detection_hint': 'center-1', 'sam_dilation': 0,\n"
        "                                   'sam_threshold': 0.93, 'sam_bbox_expansion': 0,\n"
        "                                   'sam_mask_hint_threshold': 0.7, 'sam_mask_hint_use_negative': 'False',\n"
        "                                   'drop_size': 10, 'wildcard': '', 'cycle': 1,\n"
        "                                   'inpaint_model': False, 'noise_mask_feather': 20}}\n"
        "            _last_img = ['81', 0]\n"
        "\n"
        "        # ── 男性器 Detailer (82/84/85) ──────────────────────────\n"
        "        _penis_yolo = f'{_MODELS_DIR}/ultralytics/bbox/Penis.pt'\n"
        "        if scene_type in ('oral', 'sex') and _os4.path.exists(_penis_yolo):\n"
        "            wf['82'] = {'class_type': 'UltralyticsDetectorProvider',\n"
        "                        'inputs': {'model_name': 'bbox/Penis.pt'}}\n"
        "            wf['84'] = {'class_type': 'BboxDetectorSEGS',\n"
        "                        'inputs': {'bbox_detector': ['82', 0], 'image': _last_img,\n"
        "                                   'threshold': 0.30, 'dilation': 4,\n"
        "                                   'crop_factor': 1.0, 'drop_size': 10, 'labels': 'all'}}\n"
        "            wf['85'] = {'class_type': 'DetailerForEachDebug',\n"
        "                        'inputs': {'image': _last_img, 'segs': ['84', 0],\n"
        "                                   'model': ['61', 0], 'clip': _clip_out, 'vae': ['17', 0],\n"
        "                                   'positive': ['76', 0], 'negative': ['78', 0],\n"
        "                                   'guide_size': 512, 'guide_size_for': True, 'max_size': 1024,\n"
        "                                   'seed': 0, 'steps': 9,\n"
        "                                   'cfg': t.get('detailer_cfg', t['cfg']),\n"
        "                                   'sampler_name': 'euler',\n"
        "                                   'scheduler': 'simple',\n"
        "                                   'denoise': t.get('detailer_male_denoise', 0.35),\n"
        "                                   'feather': 40,\n"
        "                                   'noise_mask': False, 'force_inpaint': False,\n"
        "                                   'bbox_threshold': 0.5, 'bbox_dilation': 10, 'bbox_crop_factor': 3.0,\n"
        "                                   'sam_detection_hint': 'center-1', 'sam_dilation': 0,\n"
        "                                   'sam_threshold': 0.93, 'sam_bbox_expansion': 0,\n"
        "                                   'sam_mask_hint_threshold': 0.7, 'sam_mask_hint_use_negative': 'False',\n"
        "                                   'drop_size': 10, 'wildcard': '', 'cycle': 1,\n"
        "                                   'inpaint_model': False, 'noise_mask_feather': 20}}\n"
        "            _last_img = ['85', 0]\n"
        "\n"
        "        # Detailer clip 参照を LoRA チェーン末尾に更新\n"
        "        if _clip_out != ['46', 1]:\n"
        "            if '71' in wf:\n"
        "                wf['71']['inputs']['clip'] = _clip_out\n"
        "            if '77' in wf:\n"
        "                wf['77']['inputs']['clip'] = _clip_out\n"
        "\n"
        "    elif _skip_detailers and _DETAILER_ENABLED:\n"
        "        # speed_mode=1: Detailer ノードを全て除去\n"
        "        for _nid in ('70', '71', '72', '73', '76', '77', '78'):\n"
        "            wf.pop(_nid, None)\n"
        "        _last_img = ['8', 0]\n"
        "\n"
        "    # SaveImage の images を最終 Detailer / VAEDecode に設定\n"
        "    wf['43']['inputs']['images'] = _last_img\n"
        "\n"
        "    return wf"
    )
    src4 = _repl_once(src4, OLD_DETAILER_WF, "    return wf",
                       'A7: Detailer ブロック全体削除')
    n_replacements += 1

    # A7b. if _DETAILER_ENABLED: (Detailer ノード注入) ブロック全体削除（node 70-77）
    OLD_DETAILER_INJECT = (
        "    if _DETAILER_ENABLED:\n"
        "        # ── Pass 2: 顔 Detailer ──────────────────────────────────────────────\n"
        "        wf.update({\n"
        "            '70': {'class_type': 'UltralyticsDetectorProvider',\n"
        "                   'inputs': {'model_name': 'bbox/face_yolov8m.pt'}},\n"
        "            '71': {'class_type': 'FaceDetailer',\n"
        "                   'inputs': {'image': ['8', 0], 'model': ['61', 0], 'clip': ['46', 1],\n"
        "                              'vae': ['17', 0], 'positive': ['6', 0], 'negative': ['78', 0],\n"
        "                              'bbox_detector': ['70', 0],\n"
        "                              'guide_size': 512, 'guide_size_for': True, 'max_size': 1024,\n"
        "                              'seed': 0, 'steps': 9, 'cfg': t.get('detailer_cfg', t['cfg']), 'sampler_name': 'euler',\n"
        "                              'scheduler': 'simple', 'denoise': t.get('detailer_face_denoise', 0.45), 'feather': 40,\n"
        "                              'noise_mask': False, 'force_inpaint': False,\n"
        "                              'bbox_threshold': 0.5, 'bbox_dilation': 10, 'bbox_crop_factor': 3.0,\n"
        "                              'sam_detection_hint': 'center-1', 'sam_dilation': 0,\n"
        "                              'sam_threshold': 0.93, 'sam_bbox_expansion': 0,\n"
        "                              'sam_mask_hint_threshold': 0.7, 'sam_mask_hint_use_negative': 'False',\n"
        "                              'drop_size': 10, 'wildcard': '', 'cycle': 1,\n"
        "                              'inpaint_model': False, 'noise_mask_feather': 20}},\n"
        "        })\n"
        "        # ── Pass 3: 股間 Detailer (専用 BBox / person-seg フォールバック) ──────\n"
        "        # bbox/Pussy.pt があればピンポイント crop。\n"
        "        # なければ person_yolov8m-seg.pt フォールバック（最適化パラメータ適用）。\n"
        "        _pussy_path = '/content/ComfyUI/models/ultralytics/bbox/Pussy.pt'\n"
        "        _use_dedicated = os.path.exists(_pussy_path)\n"
        "        if _use_dedicated:\n"
        "            wf['72'] = {'class_type': 'UltralyticsDetectorProvider',\n"
        "                        'inputs': {'model_name': 'bbox/Pussy.pt'}}\n"
        "            wf['73'] = {'class_type': 'BboxDetectorSEGS',\n"
        "                        'inputs': {'bbox_detector': ['72', 0], 'image': ['71', 0],\n"
        "                                   'threshold': 0.30, 'dilation': 4,\n"
        "                                   'crop_factor': 1.0, 'drop_size': 10, 'labels': 'all'}}\n"
        "        else:\n"
        "            wf['72'] = {'class_type': 'UltralyticsDetectorProvider',\n"
        "                        'inputs': {'model_name': 'segm/person_yolov8m-seg.pt'}}\n"
        "            wf['73'] = {'class_type': 'SegmDetectorSEGS',\n"
        "                        'inputs': {'segm_detector': ['72', 1], 'image': ['71', 0],\n"
        "                                   'threshold': 0.5, 'dilation': 0,\n"
        "                                   'crop_factor': 1.0, 'drop_size': 10, 'labels': 'all'}}\n"
        "        _gs, _den, _crop = 512, t.get('detailer_genital_denoise', 0.35), 3.0\n"
        "        wf['78'] = {'class_type': 'CLIPTextEncode',\n"
        "                    'inputs': {'clip': ['46', 1],\n"
        "                               'text': ('deformed genitals, malformed anatomy, extra fingers, missing fingers, '\n"
        "                                        'mutated hand, fused digits, extra limbs, missing limbs, '\n"
        "                                        'multiple navels, distorted limbs, extra nipples, '\n"
        "                                        'futanari, woman with penis, female with penis, '\n"
        "                                        'caucasian, western face, white woman')}}\n"
        "        wf['76'] = {'class_type': 'CLIPTextEncode',\n"
        "                    'inputs': {'clip': ['46', 1],\n"
        "                               'text': ('You are an assistant designed to generate high-quality images'\n"
        "                                        ' based on user prompts. <Prompt Start> zitpussy, anus,'\n"
        "                                        ' anatomically accurate female genitalia,'\n"
        "                                        ' detailed labia majora and minora, puckered anus visible,'\n"
        "                                        ' smooth clear skin texture, photorealistic close-up,'\n"
        "                                        ' sharp focus on genital area,'\n"
        "                                        ' natural anatomy, no extra fingers, no deformed parts, high detail')}}\n"
        "        wf['77'] = {'class_type': 'DetailerForEachDebug',\n"
        "                    'inputs': {'image': ['71', 0], 'segs': ['73', 0],\n"
        "                               'model': ['61', 0], 'clip': ['46', 1], 'vae': ['17', 0],\n"
        "                               'positive': ['76', 0], 'negative': ['78', 0],\n"
        "                               'guide_size': _gs, 'guide_size_for': True, 'max_size': 1024,\n"
        "                               'seed': 0, 'steps': 9, 'cfg': t.get('detailer_cfg', t['cfg']), 'sampler_name': 'euler',\n"
        "                               'scheduler': 'simple', 'denoise': _den, 'feather': 40,\n"
        "                               'noise_mask': False, 'force_inpaint': False,\n"
        "                               'bbox_threshold': 0.5, 'bbox_dilation': 10, 'bbox_crop_factor': _crop,\n"
        "                               'sam_detection_hint': 'center-1', 'sam_dilation': 0,\n"
        "                               'sam_threshold': 0.93, 'sam_bbox_expansion': 0,\n"
        "                               'sam_mask_hint_threshold': 0.7, 'sam_mask_hint_use_negative': 'False',\n"
        "                               'drop_size': 10, 'wildcard': '', 'cycle': 1,\n"
        "                               'inpaint_model': False, 'noise_mask_feather': 20}}\n"
    )
    src4 = _repl_delete(src4, OLD_DETAILER_INJECT,
                         'A7b: Detailer ノード注入ブロック削除')
    n_replacements += 1

    # A8. プロンプト定数圧縮
    # _JAPANESE_ANCHOR
    src4 = _repl_once(src4,
        "_JAPANESE_ANCHOR = ('unmistakably a real Japanese woman of East Asian descent, '\n"
        "                    'authentic Japanese facial features, natural Asian skin tone')",
        "_JAPANESE_ANCHOR = ('real Japanese woman, authentic East Asian facial features, '\n"
        "                    'natural Asian skin tone')",
        'A8a: _JAPANESE_ANCHOR 圧縮')
    n_replacements += 1

    # _PHOTOREAL_CLAUSE
    src4 = _repl_once(src4,
        "_PHOTOREAL_CLAUSE = ('amateur smartphone photo, photorealistic, natural daylight, '\n"
        "                     'true-to-life skin texture, slight sensor noise, '\n"
        "                     'not illustration, not 3d render, not anime')",
        "_PHOTOREAL_CLAUSE = ('photorealistic amateur photo, natural daylight, '\n"
        "                     'true-to-life skin texture, not illustration, not anime')",
        'A8b: _PHOTOREAL_CLAUSE 圧縮')
    n_replacements += 1

    # _ANATOMY_CLAUSE
    src4 = _repl_once(src4,
        "_ANATOMY_CLAUSE = ('Anatomically correct human body with natural proportions, '\n"
        "                   'exactly five fingers with correct length graduation, '\n"
        "                   'thumb shortest, middle finger longest, symmetric limbs, '\n"
        "                   'proper joint articulation, no extra or fused body parts.')",
        "_ANATOMY_CLAUSE = ('anatomically correct, five fingers per hand, '\n"
        "                   'thumb shortest, symmetric limbs, proper joints, '\n"
        "                   'no extra limbs, no fused digits')",
        'A8c: _ANATOMY_CLAUSE 改善')
    n_replacements += 1

    # _JAPANESE_STYLE_CLAUSE: 末尾にアクセサリ禁止追加
    src4 = _repl_once(src4,
        "                          'not cosplay, not costume-like, not shiny synthetic fabric, not anime-inspired.')",
        "                          'not cosplay, not costume-like, not shiny synthetic fabric, not anime-inspired, '\n"
        "                          'without costume accessories, without caps or badges or logos on clothing.')",
        'A8d: _JAPANESE_STYLE_CLAUSE アクセサリ禁止追加')
    n_replacements += 1

    # _REALISM_SKIN_CLAUSE 圧縮
    src4 = _repl_once(src4,
        "_REALISM_SKIN_CLAUSE = ('Her skin is fair and translucent with a healthy natural glow, '\n"
        "                        'subtle subsurface scattering and fine realistic pores — smooth but never '\n"
        "                        'plastic or airbrushed. photorealistic, film-like.')",
        "_REALISM_SKIN_CLAUSE = ('fair translucent skin with natural glow, realistic pores, '\n"
        "                        'not plastic, not airbrushed, photorealistic.')",
        'A8e: _REALISM_SKIN_CLAUSE 圧縮')
    n_replacements += 1

    # A9. _validate_and_fix_costume 関数追加（_ANATOMY_CLAUSE 定義の直後）
    # import re をトップレベルに追加（既存の import json, os, traceback の行の後）
    src4 = _repl_once(src4,
        "import json, os, traceback",
        "import json, os, traceback, re",
        'A9a: import re 追加')
    n_replacements += 1

    VALIDATE_FUNC = '''
_COSPLAY_REMOVE = re.compile(
    r'\\b(nurse cap|cap with|logo on|badge|emblem|tiara|crown|'
    r'pom-pom|bunny ears|cat ears|maid headband|frilled headband|'
    r'costume jewelry|armband|wristband|cosplay|costume-like|'
    r'mascot|character print|anime print)\\b', re.IGNORECASE)
_COSPLAY_REPLACE = {
    'cheerleader': 'gymnastics leotard with Japanese school name',
    'maid outfit': 'ryokan nakai uniform in navy kasuri fabric',
    'maid cafe': 'casual cafe apron over cotton blouse',
    'bunny girl': 'fitted cocktail dress',
    'kunoichi': 'kendo hakama over white keikogi',
    'sailor uniform': 'Japanese high school uniform with pleated skirt',
}
_FABRIC_TERMS = re.compile(
    r'\\b(cotton|silk|linen|wool|knit|denim|polyester|chiffon|satin|tweed|'
    r'cashmere|flannel|jersey|corduroy|organza|leather|suede|nylon|rayon|'
    r'velvet|fleece|canvas|chambray|crepe|muslin|taffeta|tulle)\\b', re.IGNORECASE)

def _validate_and_fix_costume(item):
    if not item:
        return item
    fixed = _COSPLAY_REMOVE.sub('', item)
    for pat, repl in _COSPLAY_REPLACE.items():
        if pat.lower() in fixed.lower():
            fixed = re.sub(re.escape(pat), repl, fixed, flags=re.IGNORECASE)
    if not _FABRIC_TERMS.search(fixed):
        fixed = fixed.rstrip('. ') + ', cotton fabric with natural texture'
    fixed = re.sub(r'\\s{2,}', ' ', fixed).strip(' ,')
    return fixed

'''

    # _ANATOMY_CLAUSE 定義の直後に挿入
    ANATOMY_ANCHOR = ("_ANATOMY_CLAUSE = ('anatomically correct, five fingers per hand, '\n"
                      "                   'thumb shortest, symmetric limbs, proper joints, '\n"
                      "                   'no extra limbs, no fused digits')\n")
    src4 = _repl_once(src4,
        ANATOMY_ANCHOR,
        ANATOMY_ANCHOR + VALIDATE_FUNC,
        'A9b: _validate_and_fix_costume 関数追加')
    n_replacements += 1

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # cell5 パッチ
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    # B1. _TUNE_RANGE 全体置換
    OLD_TUNE_RANGE_5 = (
        "_TUNE_RANGE = {\n"
        "    'cfg': (1.0, 4.0), 'detailer_cfg': (1.0, 4.0),\n"
        "    'detail_amount': (0.0, 1.0), 'controlnet_strength': (0.0, 1.5),\n"
        "    'male_lora_strength': (0.0, 1.2), 'breast_slider_strength': (0.0, 1.2),\n"
        "    'lora33_strength': (0.0, 1.5), 'lora46_strength': (0.0, 1.5),\n"
        "    'detailer_face_denoise': (0.1, 0.8), 'detailer_genital_denoise': (0.1, 0.8),\n"
        "    'detailer_hand_denoise': (0.1, 0.8), 'detailer_male_denoise': (0.1, 0.8),\n"
        "    'shift': (1.0, 10.0), 'japanese_anchor': (0, 1), 'photoreal': (0, 1),\n"
        "    'speed_mode': (0, 1),\n"
        "    'japanese_style': (0, 1),\n"
        "}"
    )
    NEW_TUNE_RANGE_5 = (
        "_TUNE_RANGE = {\n"
        "    'cfg': (1.0, 4.0), 'controlnet_strength': (0.0, 1.5),\n"
        "    'male_lora_strength': (0.0, 1.2), 'breast_slider_strength': (0.0, 1.2),\n"
        "    'lora33_strength': (0.0, 1.5), 'lora46_strength': (0.0, 1.5),\n"
        "    'shift': (1.0, 10.0), 'japanese_anchor': (0, 1), 'photoreal': (0, 1),\n"
        "    'japanese_style': (0, 1),\n"
        "}"
    )
    src5 = _repl_once(src5, OLD_TUNE_RANGE_5, NEW_TUNE_RANGE_5,
                       'B1: cell5 _TUNE_RANGE 置換')
    n_replacements += 1

    # B2. _seed_key 簡素化
    src5 = _repl_once(src5,
        "        _seed_key = '3n.noise_seed' if _eff.get('detail_amount', 0) > 0 else '3.seed'",
        "        _seed_key = '3.seed'",
        'B2: _seed_key 簡素化')
    n_replacements += 1

    # B3. Detailer seed overrides 削除（generate_yahuoku）
    src5 = _repl_delete(src5,
        "        if _DETAILER_ENABLED and _eff.get('speed_mode', 0) == 0:\n"
        "            overrides['71.seed'] = random.randint(0, 2**31 - 1)\n"
        "            overrides['77.seed'] = random.randint(0, 2**31 - 1)\n",
        'B3: generate_yahuoku Detailer seed 削除')
    n_replacements += 1

    # B4. Detailer seed overrides 削除（ab_test_yahuoku）
    src5 = _repl_delete(src5,
        "                if _DETAILER_ENABLED:\n"
        "                    ov['71.seed'] = seed\n"
        "                    ov['77.seed'] = seed\n",
        'B4: ab_test Detailer seed 削除')
    n_replacements += 1

    # B5. _validate_and_fix_costume 呼び出し追加
    src5 = _repl_once(src5,
        "    costumes = [_sanitize_pool_item(c) for c in costume_pool if _sanitize_pool_item(c)]\n"
        "    poses    = [_sanitize_pool_item(p) for p in pose_pool    if _sanitize_pool_item(p)]",
        "    costumes = [_sanitize_pool_item(c) for c in costume_pool if _sanitize_pool_item(c)]\n"
        "    costumes = [_validate_and_fix_costume(c) for c in costumes]\n"
        "    poses    = [_sanitize_pool_item(p) for p in pose_pool    if _sanitize_pool_item(p)]",
        'B5: _validate_and_fix_costume 呼び出し追加')
    n_replacements += 1

    # B6. set_tuning NL ツール description から Detailer 参照削除
    src5 = _repl_once(src5,
        "'key': {'type': 'string', 'description': 'パラメータ名 (cfg, detailer_cfg, detail_amount, speed_mode 等)'}",
        "'key': {'type': 'string', 'description': 'パラメータ名 (cfg, controlnet_strength, lora33_strength 等)'}",
        'B6: set_tuning description Detailer 参照削除')
    n_replacements += 1

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # 検証 + 書き出し
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    print(f'\n[検証] cell4 AST parse...')
    _check(src4, '<cell4>')
    print('  ✅ cell4 AST OK')

    print('[検証] cell5 AST parse...')
    _check(src5, '<cell5>')
    print('  ✅ cell5 AST OK')

    # 書き戻し
    set_src(nb, 4, src4)
    set_src(nb, 5, src5)

    with open(NB_PATH, 'w', encoding='utf-8') as f:
        json.dump(nb, f, ensure_ascii=False, indent=1)
    print(f'\n[保存] {NB_PATH}')

    # JSON 再読み込み検証
    nb2 = json.load(open(NB_PATH, encoding='utf-8'))
    print('[検証] JSON 再読み込み OK')

    # 対象セルの AST 再検証
    for ci in [4, 5]:
        s = ''.join(nb2['cells'][ci]['source'])
        _check(s, f'<verify_cell{ci}>')
    print('[検証] 再読み込み後 AST OK')

    print(f'\n=== 完了: {n_replacements} 件の置換を適用しました ===')


if __name__ == '__main__':
    main()
