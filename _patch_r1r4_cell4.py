"""
_patch_r1r4_cell4.py
====================
R1-R4 アダルト最適化パッチ: cell 4 (WF ビルダー) に以下を適用する。

- NSFW ベース差替（存在ベース自動フォールバック）+ haruki 優先 + 起動レポート
- PROMPT_TUNING 拡張（7→22 キー）+ _TUNE_RANGE
- _inject_trigger に scene_type / face_trigger 引数追加 + 男性トリガー注入
- _make_yahuoku_wf に control_image 引数 + futanari 防止 + 日本人アンカー + フォトリアル
- cfg チューナブル化 / Detailer feather 40 / detailer_cfg / node77 修正
- 動的 LoRA チェーン (node 48/49) + 手・男性器 Detailer (80-85)
- Detail Daemon (node 3s/3d/3n/3g/3b/3 差替)
- speed_mode (Detailer スキップ)
- ControlNet (node 93-96)

使い方:
    python _patch_r1r4_cell4.py          # ノートブックを直接パッチ
    python -c "from _patch_r1r4_cell4 import patch_cell4; ..."  # API
"""

import json
import ast
import sys


def _assert_anchor(src: str, anchor: str, label: str) -> None:
    """アンカー文字列が src 内に存在することを確認する。"""
    if anchor not in src:
        raise AssertionError(
            f'[patch_cell4] アンカー不一致: {label}\n'
            f'  期待: {anchor!r}\n'
            f'  ソース内に見つかりません。cell 4 の構造が変わった可能性があります。'
        )


def _repl_once(src: str, old: str, new: str, label: str) -> str:
    """old を new に 1 回だけ置換する。見つからない / 2 回以上ある場合は raise。"""
    count = src.count(old)
    if count == 0:
        raise AssertionError(
            f'[patch_cell4] 置換対象が見つかりません: {label}\n'
            f'  対象: {old!r}'
        )
    if count > 1:
        raise AssertionError(
            f'[patch_cell4] 置換対象が {count} 箇所あります（1 箇所のみ期待）: {label}\n'
            f'  対象: {old!r}'
        )
    return src.replace(old, new, 1)


def patch_cell4(src: str) -> str:
    """cell 4 のソースコードにR1-R4パッチを適用して返す。"""

    # ================================================================
    # 1. NSFW ベース差替ブロックを _sanitize_pool_item の後、PROMPT_TUNING の前に挿入
    # ================================================================
    NSFW_BLOCK = r'''
# === NSFW ベース差替（存在ベース自動フォールバック）===
import os as _os4
_DIFFUSION_MODEL_PREFERRED = 'zImageTurboNSFW_90.safetensors'
_DIFFUSION_MODEL_FALLBACK = 'z_image_turbo_bf16.safetensors'
_MODELS_DIR = '/content/ComfyUI/models'

def _pick_default_ckpt():
    """diffusion_models/ から haruki優先→NSFW→素モデルの順でスキャン"""
    dm_dir = f'{_MODELS_DIR}/diffusion_models'
    if not _os4.path.isdir(dm_dir):
        return _DIFFUSION_MODEL_FALLBACK
    files = [f for f in _os4.listdir(dm_dir) if f.endswith('.safetensors')]
    for f in files:
        if 'haruki' in f.lower():
            return f
    if _DIFFUSION_MODEL_PREFERRED in files:
        return _DIFFUSION_MODEL_PREFERRED
    if _DIFFUSION_MODEL_FALLBACK in files:
        return _DIFFUSION_MODEL_FALLBACK
    return files[0] if files else _DIFFUSION_MODEL_FALLBACK

AVAILABLE_CKPTS = []
_dm_scan = f'{_MODELS_DIR}/diffusion_models'
if _os4.path.isdir(_dm_scan):
    AVAILABLE_CKPTS = sorted([f for f in _os4.listdir(_dm_scan) if f.endswith('.safetensors')])

_DIFFUSION_MODEL = _pick_default_ckpt()
print(f'  [model] {_DIFFUSION_MODEL} (ckpts: {len(AVAILABLE_CKPTS)})')

# === 日本人アンカー ===
_JAPANESE_ANCHOR = ('unmistakably a real Japanese woman of East Asian descent, '
                    'authentic Japanese facial features, natural Asian skin tone')

# === フォトリアル画質固定 ===
_PHOTOREAL_CLAUSE = ('amateur smartphone photo, photorealistic, natural daylight, '
                     'true-to-life skin texture, slight sensor noise, '
                     'not illustration, not 3d render, not anime')

# === 男性絡みトリガー / LoRA ===
_MALE_TRIGGERS = ['uncutpenis,']
_LORA_MALE = 'uncutpenis_ZIT_v4.2.safetensors'
_LORA_BREAST = '(ZIT)_Breast-Slider.safetensors'

# === ControlNet 判定 ===
_CONTROLNET_AVAILABLE = False
_CONTROLNET_UNION = 'Z-Image-Turbo-Fun-Controlnet-Union-2.1-2602-8steps.safetensors'
try:
    import requests as _req4
    _oi = _req4.get(f'http://127.0.0.1:{COMFY_PORT}/object_info/ZImageFunControlnet', timeout=3)
    if _oi.status_code == 200:
        _CONTROLNET_AVAILABLE = True
except Exception:
    pass
print(f'  [ControlNet] {"ON" if _CONTROLNET_AVAILABLE else "OFF (873de5f)"}')

'''

    # 挿入アンカー: PROMPT_TUNING の直前のコメント行
    PT_ANCHOR = "# ── プロンプト追従チューニング（A/B 用：ここだけ書き換えて cell4→5 を再実行）──────"
    _assert_anchor(src, PT_ANCHOR, 'PROMPT_TUNING 前コメント')

    src = _repl_once(
        src,
        PT_ANCHOR,
        NSFW_BLOCK + PT_ANCHOR,
        'NSFW ブロック挿入'
    )

    # ================================================================
    # 2. PROMPT_TUNING 置換（7 キー → 22 キー + _TUNE_RANGE）
    # ================================================================
    OLD_PT = """PROMPT_TUNING = {
    'lora33_strength': 0.7,            # 顔 LoRA（問題なしのため据置）
    'lora46_strength': 0.35,           # ポーズ LoRA：0.5→0.35（ポーズ追従を解放）。A/B 候補 0.2/0.35/0.5
    'shift':           3,              # ModelSamplingAuraFlow（Z-Image 公式=3、原則据置）
    'prefix_mode':     'lean',         # 'json'(従来=長い) | 'lean'(短縮)
    'suffix_mode':     'costume_safe', # 'json'(従来=服否定) | 'costume_safe'(衣装非破壊) | 'minimal'
    'skin_realism':    True,           # 固定の美肌クローズを positive 末尾に常時付与
    'anatomy_anchor':  True,           # 衣類・解剖学的正確性アンカーを node42 末尾に付与
}"""

    NEW_PT = """PROMPT_TUNING = {
    'lora33_strength': 0.7,
    'lora46_strength': 0.35,
    'shift':           3,
    'prefix_mode':     'lean',
    'suffix_mode':     'costume_safe',
    'skin_realism':    True,
    'anatomy_anchor':  True,
    'cfg':             1.0,
    'detail_amount':   0.0,
    'detailer_cfg':    1.5,
    'controlnet_strength': 0.9,
    'male_lora_strength':  0.0,
    'breast_slider_strength': 0.0,
    'detailer_face_denoise':    0.45,
    'detailer_genital_denoise': 0.35,
    'detailer_hand_denoise':    0.40,
    'detailer_male_denoise':    0.35,
    'japanese_anchor': 1,
    'photoreal':       1,
    'speed_mode':      0,
}

def _auto_tune_for_ckpt(ckpt_name):
    if 'haruki' in ckpt_name.lower():
        if PROMPT_TUNING.get('lora33_strength', 0) < 1.0:
            PROMPT_TUNING['lora33_strength'] = 1.0
            print(f'  [auto-tune] haruki 検出 → lora33_strength=1.0')

_auto_tune_for_ckpt(_DIFFUSION_MODEL)

_TUNE_RANGE = {
    'cfg': (1.0, 4.0), 'detailer_cfg': (1.0, 4.0),
    'detail_amount': (0.0, 1.0), 'controlnet_strength': (0.0, 1.5),
    'male_lora_strength': (0.0, 1.5), 'breast_slider_strength': (0.0, 1.5),
    'lora33_strength': (0.0, 1.5), 'lora46_strength': (0.0, 1.5),
    'detailer_face_denoise': (0.0, 1.0), 'detailer_genital_denoise': (0.0, 1.0),
    'detailer_hand_denoise': (0.0, 1.0), 'detailer_male_denoise': (0.0, 1.0),
    'shift': (1, 10), 'japanese_anchor': (0, 1), 'photoreal': (0, 1),
    'speed_mode': (0, 1),
}"""

    _assert_anchor(src, OLD_PT, 'PROMPT_TUNING 元コード')
    src = _repl_once(src, OLD_PT, NEW_PT, 'PROMPT_TUNING 拡張')

    # ================================================================
    # 3. _inject_trigger 署名 + 本体変更
    # ================================================================
    OLD_INJECT_SIG = "def _inject_trigger(prefix: str, variant: int) -> str:"
    NEW_INJECT_SIG = "def _inject_trigger(prefix: str, variant: int, scene_type: str = 'solo', face_trigger: str = None) -> str:"
    _assert_anchor(src, OLD_INJECT_SIG, '_inject_trigger 署名')
    src = _repl_once(src, OLD_INJECT_SIG, NEW_INJECT_SIG, '_inject_trigger 署名変更')

    # 本体: triggers = _TRIGGERS[variant] → list(...) + face/male 注入
    OLD_TRIGGERS_LINE = "        triggers = _TRIGGERS[variant]"
    NEW_TRIGGERS_BLOCK = """        triggers = list(_TRIGGERS[variant])
        if face_trigger and face_trigger not in ''.join(triggers):
            triggers.insert(0, face_trigger if face_trigger.endswith(',') else face_trigger + ',')
        if scene_type in ('oral', 'sex'):
            for mt in _MALE_TRIGGERS:
                if mt not in ''.join(triggers):
                    triggers.append(mt)"""
    _assert_anchor(src, OLD_TRIGGERS_LINE, '_inject_trigger triggers 行')
    src = _repl_once(src, OLD_TRIGGERS_LINE, NEW_TRIGGERS_BLOCK, '_inject_trigger triggers 拡張')

    # ================================================================
    # 4. _make_yahuoku_wf 署名変更
    # ================================================================
    OLD_WF_SIG = 'def _make_yahuoku_wf(variant: int, costume: str, pose: str, *, tuning: dict = None, scene_type: str = "solo") -> dict:'
    NEW_WF_SIG = 'def _make_yahuoku_wf(variant: int, costume: str, pose: str, *, tuning: dict = None, scene_type: str = "solo", control_image=None) -> dict:'
    _assert_anchor(src, OLD_WF_SIG, '_make_yahuoku_wf 署名')
    src = _repl_once(src, OLD_WF_SIG, NEW_WF_SIG, '_make_yahuoku_wf 署名変更')

    # ================================================================
    # 5. futanari 防止を t = ... の後に挿入
    # ================================================================
    TUNING_LINE = "    t = tuning if tuning is not None else PROMPT_TUNING"
    FUTANARI_BLOCK = """    t = tuning if tuning is not None else PROMPT_TUNING

    # Futanari 防止: oral/sex + 男性器LoRA不在 → solo 降格
    _male_lora_path = f'{_MODELS_DIR}/loras/{_LORA_MALE}'
    if scene_type in ('oral', 'sex') and not _os4.path.exists(_male_lora_path):
        scene_type = 'solo'"""

    _assert_anchor(src, TUNING_LINE, 't = tuning 行')
    src = _repl_once(src, TUNING_LINE, FUTANARI_BLOCK, 'futanari 防止挿入')

    # ================================================================
    # 6. node 16 モデル名差替
    # ================================================================
    OLD_UNET = "'unet_name': 'z_image_turbo_bf16.safetensors'"
    NEW_UNET = "'unet_name': _DIFFUSION_MODEL"
    _assert_anchor(src, OLD_UNET, 'node 16 unet_name')
    src = _repl_once(src, OLD_UNET, NEW_UNET, 'node 16 モデル名差替')

    # ================================================================
    # 7. node 3 KSampler cfg チューナブル化
    # ================================================================
    # node 3 固有のコンテキストで特定（latent_image が直前にある）
    OLD_NODE3_CFG = "'latent_image': ['59', 0],\n                          'seed': 0, 'steps': 9, 'cfg': 1.0,"
    NEW_NODE3_CFG = "'latent_image': ['59', 0],\n                          'seed': 0, 'steps': 9, 'cfg': t['cfg'],"
    _assert_anchor(src, OLD_NODE3_CFG, 'node 3 KSampler cfg')
    src = _repl_once(src, OLD_NODE3_CFG, NEW_NODE3_CFG, 'node 3 KSampler cfg チューナブル化')

    # ================================================================
    # 8. 日本人アンカー + フォトリアル注入
    # ================================================================
    # _inject_trigger の呼び出し行の直後に挿入
    OLD_INJECT_CALL = "    prefix = _inject_trigger(prefix, variant)"
    NEW_INJECT_CALL = """    prefix = _inject_trigger(prefix, variant, scene_type)

    # 日本人アンカー + フォトリアル画質固定
    if t.get('japanese_anchor', 1):
        prefix = _JAPANESE_ANCHOR + ', ' + prefix
    if t.get('photoreal', 1):
        prefix = prefix.rstrip('. ') + '. ' + _PHOTOREAL_CLAUSE + '. '"""

    _assert_anchor(src, OLD_INJECT_CALL, '_inject_trigger 呼び出し行')
    src = _repl_once(src, OLD_INJECT_CALL, NEW_INJECT_CALL, '日本人アンカー + フォトリアル注入')

    # ================================================================
    # 9. Detailer feather 値修正
    # ================================================================
    # node 71: feather 12 → 40
    OLD_FEATHER_71 = "'denoise': 0.45, 'feather': 12,"
    NEW_FEATHER_71 = "'denoise': t.get('detailer_face_denoise', 0.45), 'feather': 40,"
    _assert_anchor(src, OLD_FEATHER_71, 'node 71 feather')
    src = _repl_once(src, OLD_FEATHER_71, NEW_FEATHER_71, 'node 71 feather 40 + denoise チューナブル')

    # node 77: feather 8 → 40
    OLD_FEATHER_77 = "'denoise': _den, 'feather': 8,"
    NEW_FEATHER_77 = "'denoise': _den, 'feather': 40,"
    _assert_anchor(src, OLD_FEATHER_77, 'node 77 feather')
    src = _repl_once(src, OLD_FEATHER_77, NEW_FEATHER_77, 'node 77 feather 40')

    # ================================================================
    # 10. node 71 FaceDetailer cfg → detailer_cfg
    # ================================================================
    # node 71 の cfg は "'seed': 0, 'steps': 9, 'cfg': 1.0, 'sampler_name': 'euler',"
    # (node 3 は既に置換済みなので残っているのは node 71 と node 77)
    OLD_NODE71_CFG = "'seed': 0, 'steps': 9, 'cfg': 1.0, 'sampler_name': 'euler',\n                              'scheduler': 'simple', 'denoise': t.get('detailer_face_denoise', 0.45), 'feather': 40,"
    NEW_NODE71_CFG = "'seed': 0, 'steps': 9, 'cfg': t.get('detailer_cfg', t['cfg']), 'sampler_name': 'euler',\n                              'scheduler': 'simple', 'denoise': t.get('detailer_face_denoise', 0.45), 'feather': 40,"
    _assert_anchor(src, OLD_NODE71_CFG, 'node 71 cfg line (after feather patch)')
    src = _repl_once(src, OLD_NODE71_CFG, NEW_NODE71_CFG, 'node 71 detailer_cfg')

    # ================================================================
    # 11. node 77: _gs, _den, _crop 行修正
    # ================================================================
    OLD_GS_DEN_CROP = "_gs, _den, _crop = 512, 0.35, 0.6"
    NEW_GS_DEN_CROP = "_gs, _den, _crop = 512, t.get('detailer_genital_denoise', 0.35), 3.0"
    _assert_anchor(src, OLD_GS_DEN_CROP, '_gs, _den, _crop 行')
    src = _repl_once(src, OLD_GS_DEN_CROP, NEW_GS_DEN_CROP, '_gs/_den/_crop 修正')

    # ================================================================
    # 12. node 77: guide_size_for / noise_mask / force_inpaint 修正
    # ================================================================
    # node 77 の guide_size_for は 'guide_size': _gs, 'guide_size_for': False, 'max_size': 1024,
    OLD_N77_GSF = "'guide_size': _gs, 'guide_size_for': False, 'max_size': 1024,"
    NEW_N77_GSF = "'guide_size': _gs, 'guide_size_for': True, 'max_size': 1024,"
    _assert_anchor(src, OLD_N77_GSF, 'node 77 guide_size_for')
    src = _repl_once(src, OLD_N77_GSF, NEW_N77_GSF, 'node 77 guide_size_for True')

    # node 77 の cfg 行: 同パターンで node 71 用は既に置換済み、残りは node 77
    OLD_N77_CFG_LINE = "'seed': 0, 'steps': 9, 'cfg': 1.0, 'sampler_name': 'euler',\n                               'scheduler': 'simple', 'denoise': _den, 'feather': 40,"
    NEW_N77_CFG_LINE = "'seed': 0, 'steps': 9, 'cfg': t.get('detailer_cfg', t['cfg']), 'sampler_name': 'euler',\n                               'scheduler': 'simple', 'denoise': _den, 'feather': 40,"
    _assert_anchor(src, OLD_N77_CFG_LINE, 'node 77 cfg line')
    src = _repl_once(src, OLD_N77_CFG_LINE, NEW_N77_CFG_LINE, 'node 77 detailer_cfg')

    # node 77: noise_mask True → False, force_inpaint True → False
    OLD_N77_NOISE = "'noise_mask': True, 'force_inpaint': True,\n                               'bbox_threshold': 0.5, 'bbox_dilation': 10, 'bbox_crop_factor': _crop,"
    NEW_N77_NOISE = "'noise_mask': False, 'force_inpaint': False,\n                               'bbox_threshold': 0.5, 'bbox_dilation': 10, 'bbox_crop_factor': _crop,"
    _assert_anchor(src, OLD_N77_NOISE, 'node 77 noise_mask/force_inpaint')
    src = _repl_once(src, OLD_N77_NOISE, NEW_N77_NOISE, 'node 77 noise_mask/force_inpaint False')

    # ================================================================
    # 12b. node 78 negative に futanari 関連追記
    # ================================================================
    OLD_N78_NEG = ("'text': ('deformed genitals, malformed anatomy, extra fingers, mutated hand, '\n"
                   "                                        'fused digits, censored, mosaic, pixelated, blurry, low quality, '\n"
                   "                                        'jpeg artifacts, watermark, text, signature, '\n"
                   "                                        'unrealistic skin, plastic skin, '\n"
                   "                                        'multiple navels, distorted limbs')")
    NEW_N78_NEG = ("'text': ('deformed genitals, malformed anatomy, extra fingers, mutated hand, '\n"
                   "                                        'fused digits, censored, mosaic, pixelated, blurry, low quality, '\n"
                   "                                        'jpeg artifacts, watermark, text, signature, '\n"
                   "                                        'unrealistic skin, plastic skin, '\n"
                   "                                        'multiple navels, distorted limbs, '\n"
                   "                                        'futanari, woman with penis, female with penis, '\n"
                   "                                        'caucasian, western face, white woman')")
    _assert_anchor(src, OLD_N78_NEG, 'node 78 negative text')
    src = _repl_once(src, OLD_N78_NEG, NEW_N78_NEG, 'node 78 negative futanari 追記')

    # ================================================================
    # 13-16. 動的 LoRA チェーン + Detailer 増設 + Detail Daemon + speed_mode + ControlNet
    # ================================================================
    # 挿入位置: "    return wf" の直前
    OLD_RETURN = "    return wf"
    _assert_anchor(src, OLD_RETURN, 'return wf')

    DYNAMIC_BLOCK = r'''
    # ================================================================
    # 動的 LoRA チェーン (node 48: 男性器 / node 49: 爆乳スライダー)
    # ================================================================
    _model_out = ['46', 0]
    _clip_out = ['46', 1]

    if scene_type in ('oral', 'sex') and t.get('male_lora_strength', 0) > 0:
        _male_path = f'{_MODELS_DIR}/loras/{_LORA_MALE}'
        if _os4.path.exists(_male_path):
            wf['48'] = {'class_type': 'LoraLoader',
                        'inputs': {'model': _model_out, 'clip': _clip_out,
                                   'lora_name': _LORA_MALE,
                                   'strength_model': t['male_lora_strength'],
                                   'strength_clip': t['male_lora_strength']}}
            _model_out = ['48', 0]
            _clip_out = ['48', 1]

    if t.get('breast_slider_strength', 0) > 0:
        _breast_path = f'{_MODELS_DIR}/loras/{_LORA_BREAST}'
        if _os4.path.exists(_breast_path):
            wf['49'] = {'class_type': 'LoraLoader',
                        'inputs': {'model': _model_out, 'clip': _clip_out,
                                   'lora_name': _LORA_BREAST,
                                   'strength_model': t['breast_slider_strength'],
                                   'strength_clip': t['breast_slider_strength']}}
            _model_out = ['49', 0]
            _clip_out = ['49', 1]

    # LoRA チェーン末尾を node 61 / node 6 / Detailer clip に反映
    if _model_out != ['46', 0]:
        wf['61']['inputs']['model'] = _model_out
        wf['6']['inputs']['clip'] = _clip_out

    # ================================================================
    # ControlNet 注入 (node 93-96)
    # ================================================================
    _cn_on = control_image and t.get('controlnet_strength', 0) > 0 and _CONTROLNET_AVAILABLE
    _sampler_model = ['61', 0]  # 既定: MSA 出力
    if _cn_on:
        wf['93'] = {'class_type': 'LoadImage',
                    'inputs': {'image': control_image}}
        wf['94'] = {'class_type': 'DWPreprocessor',
                    'inputs': {'image': ['93', 0],
                               'detect_hand': 'enable', 'detect_body': 'enable',
                               'detect_face': 'enable', 'resolution': 1024,
                               'bbox_detector': 'yolox_l.onnx',
                               'pose_estimator': 'dw-ll_ucoco_384_bs5.torchscript.pt',
                               'scale_stick_for_xinsr_cn': 'disable'}}
        wf['95'] = {'class_type': 'ModelPatchLoader',
                    'inputs': {'name': _CONTROLNET_UNION}}
        wf['96'] = {'class_type': 'ZImageFunControlnet',
                    'inputs': {'model': ['61', 0], 'model_patch': ['95', 0],
                               'image': ['94', 0],
                               'strength': t.get('controlnet_strength', 0.9)}}
        _sampler_model = ['96', 0]

    # ================================================================
    # Detail Daemon (detail_amount > 0 → node 3 を SamplerCustomAdvanced 化)
    # ================================================================
    _skip_detailers = bool(t.get('speed_mode', 0))

    if t.get('detail_amount', 0) > 0:
        # node 3 (KSampler) を SamplerCustomAdvanced 系に差替
        del wf['3']
        wf['3s'] = {'class_type': 'KSamplerSelect',
                    'inputs': {'sampler_name': 'euler'}}
        wf['3d'] = {'class_type': 'DetailDaemonSamplerNode',
                    'inputs': {'sampler': ['3s', 0],
                               'detail_amount': t['detail_amount']}}
        wf['3n'] = {'class_type': 'RandomNoise',
                    'inputs': {'noise_seed': 0}}
        wf['3g'] = {'class_type': 'CFGGuider',
                    'inputs': {'model': _sampler_model,
                               'positive': ['6', 0], 'negative': ['7', 0],
                               'cfg': t['cfg']}}
        wf['3b'] = {'class_type': 'BasicScheduler',
                    'inputs': {'model': _sampler_model,
                               'scheduler': 'simple', 'steps': 9, 'denoise': 1.0}}
        wf['3'] = {'class_type': 'SamplerCustomAdvanced',
                   'inputs': {'noise': ['3n', 0], 'guider': ['3g', 0],
                              'sampler': ['3d', 0], 'sigmas': ['3b', 0],
                              'latent_image': ['59', 0]}}
    else:
        # 通常 KSampler: ControlNet 経由モデルを反映
        wf['3']['inputs']['model'] = _sampler_model

    # ================================================================
    # speed_mode: Detailer スキップ + SaveImage 直結
    # ================================================================
    _last_img = ['8', 0]  # VAEDecode 出力

    if _DETAILER_ENABLED and not _skip_detailers:
        # 既存の node 71/77 が wf に入っている → _last_img を node 77 に
        _last_img = ['77', 0]

        # ── 手 Detailer (80/81) ──────────────────────────────────
        _hand_yolo = f'{_MODELS_DIR}/ultralytics/bbox/hand_yolov8s.pt'
        if _os4.path.exists(_hand_yolo):
            wf['79'] = {'class_type': 'CLIPTextEncode',
                        'inputs': {'clip': _clip_out,
                                   'text': ('detailed hands, accurate fingers, correct number of fingers, '
                                            'no extra digits, no fused digits, five fingers per hand, '
                                            'natural hand proportions, realistic hand anatomy')}}
            wf['80'] = {'class_type': 'UltralyticsDetectorProvider',
                        'inputs': {'model_name': 'bbox/hand_yolov8s.pt'}}
            wf['81'] = {'class_type': 'FaceDetailer',
                        'inputs': {'image': _last_img, 'model': ['61', 0], 'clip': _clip_out,
                                   'vae': ['17', 0], 'positive': ['79', 0], 'negative': ['78', 0],
                                   'bbox_detector': ['80', 0],
                                   'guide_size': 512, 'guide_size_for': True, 'max_size': 1024,
                                   'seed': 0, 'steps': 9,
                                   'cfg': t.get('detailer_cfg', t['cfg']),
                                   'sampler_name': 'euler',
                                   'scheduler': 'simple',
                                   'denoise': t.get('detailer_hand_denoise', 0.40),
                                   'feather': 40,
                                   'noise_mask': False, 'force_inpaint': False,
                                   'bbox_threshold': 0.5, 'bbox_dilation': 10, 'bbox_crop_factor': 3.0,
                                   'sam_detection_hint': 'center-1', 'sam_dilation': 0,
                                   'sam_threshold': 0.93, 'sam_bbox_expansion': 0,
                                   'sam_mask_hint_threshold': 0.7, 'sam_mask_hint_use_negative': 'False',
                                   'drop_size': 10, 'wildcard': '', 'cycle': 1,
                                   'inpaint_model': False, 'noise_mask_feather': 20}}
            _last_img = ['81', 0]

        # ── 男性器 Detailer (82/84/85) ──────────────────────────
        _penis_yolo = f'{_MODELS_DIR}/ultralytics/bbox/Penis.pt'
        if scene_type in ('oral', 'sex') and _os4.path.exists(_penis_yolo):
            wf['82'] = {'class_type': 'UltralyticsDetectorProvider',
                        'inputs': {'model_name': 'bbox/Penis.pt'}}
            wf['84'] = {'class_type': 'BboxDetectorSEGS',
                        'inputs': {'bbox_detector': ['82', 0], 'image': _last_img,
                                   'threshold': 0.30, 'dilation': 4,
                                   'crop_factor': 1.0, 'drop_size': 10, 'labels': 'all'}}
            wf['85'] = {'class_type': 'DetailerForEachDebug',
                        'inputs': {'image': _last_img, 'segs': ['84', 0],
                                   'model': ['61', 0], 'clip': _clip_out, 'vae': ['17', 0],
                                   'positive': ['76', 0], 'negative': ['78', 0],
                                   'guide_size': 512, 'guide_size_for': True, 'max_size': 1024,
                                   'seed': 0, 'steps': 9,
                                   'cfg': t.get('detailer_cfg', t['cfg']),
                                   'sampler_name': 'euler',
                                   'scheduler': 'simple',
                                   'denoise': t.get('detailer_male_denoise', 0.35),
                                   'feather': 40,
                                   'noise_mask': False, 'force_inpaint': False,
                                   'bbox_threshold': 0.5, 'bbox_dilation': 10, 'bbox_crop_factor': 3.0,
                                   'sam_detection_hint': 'center-1', 'sam_dilation': 0,
                                   'sam_threshold': 0.93, 'sam_bbox_expansion': 0,
                                   'sam_mask_hint_threshold': 0.7, 'sam_mask_hint_use_negative': 'False',
                                   'drop_size': 10, 'wildcard': '', 'cycle': 1,
                                   'inpaint_model': False, 'noise_mask_feather': 20}}
            _last_img = ['85', 0]

        # Detailer clip 参照を LoRA チェーン末尾に更新
        if _clip_out != ['46', 1]:
            if '71' in wf:
                wf['71']['inputs']['clip'] = _clip_out
            if '77' in wf:
                wf['77']['inputs']['clip'] = _clip_out

    elif _skip_detailers and _DETAILER_ENABLED:
        # speed_mode=1: Detailer ノードを全て除去
        for _nid in ('70', '71', '72', '73', '76', '77', '78'):
            wf.pop(_nid, None)
        _last_img = ['8', 0]

    # SaveImage の images を最終 Detailer / VAEDecode に設定
    wf['43']['inputs']['images'] = _last_img

'''

    src = _repl_once(src, OLD_RETURN, DYNAMIC_BLOCK + '    return wf', 'dynamic LoRA / Detailer / Detail Daemon / speed_mode / ControlNet 挿入')

    # ================================================================
    # 17. 起動レポートを cell 末尾に追加
    # ================================================================
    OLD_TAIL = "print('→ セル5 を実行してヘルパー関数を定義してください')"
    NEW_TAIL = """print('→ セル5 を実行してヘルパー関数を定義してください')

# ── R1-R4 起動レポート ─────────────────────────────────────────────
print(f'  [起動] model={_DIFFUSION_MODEL}, ckpts={len(AVAILABLE_CKPTS)}, CN={"ON" if _CONTROLNET_AVAILABLE else "OFF"}')
_male_ok = _os4.path.exists(f'{_MODELS_DIR}/loras/{_LORA_MALE}')
_breast_ok = _os4.path.exists(f'{_MODELS_DIR}/loras/{_LORA_BREAST}')
print(f'  [LoRA] male={"✅" if _male_ok else "❌"}, breast={"✅" if _breast_ok else "❌"}')"""

    _assert_anchor(src, OLD_TAIL, 'セル5 案内行')
    src = _repl_once(src, OLD_TAIL, NEW_TAIL, '起動レポート追加')

    return src


# ─── メイン: ノートブックを直接パッチ ───────────────────────────────
if __name__ == '__main__':
    NB_PATH = 'synbai_discord_bridge.ipynb'
    print(f'📖 {NB_PATH} を読み込み中...')
    with open(NB_PATH, encoding='utf-8') as f:
        nb = json.load(f)

    src = ''.join(nb['cells'][4]['source'])
    print(f'   cell 4: {len(src)} 文字')

    print('🔧 パッチ適用中...')
    patched = patch_cell4(src)

    # Python 構文チェック
    print('🔍 AST 構文チェック...')
    try:
        ast.parse(patched)
        print('   ✅ 構文 OK')
    except SyntaxError as e:
        print(f'   ❌ SyntaxError: {e}')
        # デバッグ用にパッチ済みソースを書き出す
        with open('_debug_patched_cell4.py', 'w', encoding='utf-8') as f:
            f.write(patched)
        print('   デバッグ用ファイル: _debug_patched_cell4.py')
        sys.exit(1)

    # ノートブックに書き戻す
    nb['cells'][4]['source'] = patched.split('\n')
    # 各行の末尾に \n を追加（最終行以外）
    nb['cells'][4]['source'] = [
        line + '\n' if i < len(nb['cells'][4]['source']) - 1 else line
        for i, line in enumerate(nb['cells'][4]['source'])
    ]

    with open(NB_PATH, 'w', encoding='utf-8') as f:
        json.dump(nb, f, ensure_ascii=False, indent=1)
    print(f'✅ {NB_PATH} を更新しました')
    print(f'   cell 4: {len(patched)} 文字 (差分 +{len(patched) - len(src)} 文字)')
