# -*- coding: utf-8 -*-
"""Phase B: img2img 構図制御を _gen_unified_bridge.py の KREA2_ENGINE に配線する。

根拠: VAE は qwen_image_vae に統一（node '3'）、2-pass 目が既に ImageScaleBy→VAEEncode→KSampler(denoise0.15)
＝img2img を本番稼働。新機能でなく既存機構の再配線。

★最重要の後方互換契約: ref_image_path が None（＝参照なし）のとき WF dict が現行と 1 バイトも変わらない
（_mot_lora_ok / _node_ok と同じ「gate=false なら WF を一切触らない」ゲート型）。

実装:
  B1. _build_krea2_wf: ref_image_path=None, ref_denoise=0.65 引数を末尾追加。truthy のときだけ
      LoadImage→ImageScale(W×H)→VAEEncode(vae=['3',0]) を足し、node '10' の latent_image を
      EmptyLatentImage(['4',0]) から VAEEncode 出力へ、denoise を 1.0→ref_denoise に張替え。
      2-pass(30-33)/FaceDetailer(fd)/Rebalance(6)/SeedVariance(8) の配線には一切触れない。
  B2. generate_krea2_discord: ref_image_path=None 引数。_eff_ref_denoise を tuning から算出しクランプ(0.3-0.9)。
      _build_krea2_wf に伝播。参照使用時に _KREA2_LAST_REF_IMAGE を立て結果 dict 'ref_image'＋Discord 通知。
      /pose（_pose_by_channel）を Krea2 img2img に接続するヘルパー _krea2_resolve_ref_image（input/ へコピー）。
      4 呼び出し（chat/生成/整形/ref）で /pose の参照を自動使用（参照なし＝None＝現行動作）。
  B3. _TUNE_RANGE repl_once に krea2_ref_denoise: (0.3, 0.9)。

新規ノード ID（既存 wf[...] キーと衝突なしを grep 済み）: 'img2img_load' / 'img2img_scale' / 'img2img_enc'。
真実のソース = _gen_unified_bridge.py（KREA2_ENGINE / NEW_COMMANDS / REF_GEN_NEW。repl_once アンカー無し）。
"""
import ast

GEN = '_gen_unified_bridge.py'


def edit(old, new, tag):
    s = open(GEN, encoding='utf-8').read()
    n = s.count(old)
    assert n == 1, f'[{tag}] 期待 1 件だが {n} 件: {old[:80]!r}'
    s = s.replace(old, new)
    open(GEN, 'w', encoding='utf-8', newline='\r\n').write(s)
    print(f'  OK [{tag}]')


# ───────── B3: _TUNE_RANGE に krea2_ref_denoise（repl_once 内の NEW ブロック末尾に追記）─────────
edit("    \"    'krea2_anatomy': (0, 1),\\n\"\n"
     "    \"}\\n\")\n",
     "    \"    'krea2_anatomy': (0, 1),\\n\"\n"
     "    \"    'krea2_ref_denoise': (0.3, 0.9),\\n\"\n"
     "    \"}\\n\")\n",
     'B3 _TUNE_RANGE krea2_ref_denoise')

# ───────── B2-init: モジュール global _KREA2_LAST_REF_IMAGE + ヘルパー _krea2_resolve_ref_image ─────────
edit("# 直近のカメラ注入内容（Discord スポイラー/結果 dict 表示用。_KREA2_LAST_FD_STATUS と同設計）。\n"
     "_KREA2_LAST_CAMERA = None\n",
     "# 直近のカメラ注入内容（Discord スポイラー/結果 dict 表示用。_KREA2_LAST_FD_STATUS と同設計）。\n"
     "_KREA2_LAST_CAMERA = None\n"
     "# 【Phase B】直近の img2img 構図参照（basename, denoise）。generate 側が結果 dict と Discord に載せる。\n"
     "_KREA2_LAST_REF_IMAGE = None\n"
     "\n"
     "def _krea2_resolve_ref_image(channel_id):\n"
     "    \"\"\"/pose で貼った参照画像を Krea2 img2img 用に ComfyUI の input/ へコピーし相対名を返す。\n"
     "    参照なし/コピー失敗なら None（＝現行動作＝WF byte 一致）。engine 非依存の _pose_by_channel/_get_pose を使う。\"\"\"\n"
     "    try:\n"
     "        _gp = globals().get('_get_pose')\n"
     "        _src = _gp(channel_id) if callable(_gp) else None\n"
     "        if not _src or not os.path.exists(_src):\n"
     "            return None\n"
     "        import shutil as _sh\n"
     "        _indir = os.path.join(COMFY_DIR, 'input')\n"
     "        os.makedirs(_indir, exist_ok=True)\n"
     "        _ext = os.path.splitext(str(_src))[1] or '.png'\n"
     "        _rel = f'krea2_ref_{channel_id}{_ext}'\n"
     "        _sh.copy2(_src, os.path.join(_indir, _rel))\n"
     "        return _rel\n"
     "    except Exception as _rie:\n"
     "        print(f'  ⚠️ 構図参照のコピーをスキップ: {_rie}')\n"
     "        return None\n",
     'B2-init global + helper')

# ───────── B1a: _build_krea2_wf シグネチャに ref_image_path / ref_denoise ─────────
edit("                     sampler='euler', face_lora=None, tuning=None, ckpt_override=None):\n"
     "    \"\"\"Krea2 Turbo の API WF dict を構築する。LoRA は動的直列チェーン。\"\"\"\n",
     "                     sampler='euler', face_lora=None, tuning=None, ckpt_override=None,\n"
     "                     ref_image_path=None, ref_denoise=0.65):\n"
     "    \"\"\"Krea2 Turbo の API WF dict を構築する。LoRA は動的直列チェーン。\"\"\"\n",
     'B1a _build_krea2_wf シグネチャ')

# ───────── B1b: img2img ノード + node '10' の latent/denoise 張替え（None なら byte 一致）─────────
edit("    # KSampler → VAEDecode → SaveImage\n"
     "    wf['10'] = {'class_type': 'KSampler', 'inputs': {\n"
     "        'model': _model_out, 'positive': _pos_src, 'negative': ['7', 0],\n"
     "        'latent_image': ['4', 0],\n"
     "        'seed': seed, 'steps': int(t.get('krea2_steps', 12)),\n"
     "        'cfg': float(t.get('krea2_cfg', 1.0)),  # 既定 1.0=現行（negative は inert）。1.1-1.5 で negative が効き始める（速度低下とトレードオフ）\n"
     "        'sampler_name': _sampler, 'scheduler': _scheduler, 'denoise': 1.0,\n"
     "    }}\n",
     "    # ── 【Phase B】img2img 構図制御（ref_image_path があるときだけ pass1 の latent を参照画像から作る）──\n"
     "    #   None なら _lat_src=['4',0] / _p1_denoise=1.0 = 現行と WF byte 一致（_mot_lora_ok / _node_ok と同じゲート型）。\n"
     "    #   既存の 2-pass(30-33)・FaceDetailer(fd)・Rebalance(6)・SeedVariance(8) の配線には一切触れない。\n"
     "    _lat_src = ['4', 0]\n"
     "    _p1_denoise = 1.0\n"
     "    if ref_image_path:\n"
     "        try:\n"
     "            _rdn = max(0.3, min(0.9, float(ref_denoise)))\n"
     "        except Exception:\n"
     "            _rdn = 0.65\n"
     "        wf['img2img_load'] = {'class_type': 'LoadImage', 'inputs': {'image': ref_image_path}}\n"
     "        wf['img2img_scale'] = {'class_type': 'ImageScale', 'inputs': {\n"
     "            'image': ['img2img_load', 0], 'upscale_method': 'lanczos',\n"
     "            'width': width, 'height': height, 'crop': 'center'}}\n"
     "        wf['img2img_enc'] = {'class_type': 'VAEEncode', 'inputs': {\n"
     "            'pixels': ['img2img_scale', 0], 'vae': ['3', 0]}}\n"
     "        _lat_src = ['img2img_enc', 0]\n"
     "        _p1_denoise = _rdn\n"
     "    # KSampler → VAEDecode → SaveImage\n"
     "    wf['10'] = {'class_type': 'KSampler', 'inputs': {\n"
     "        'model': _model_out, 'positive': _pos_src, 'negative': ['7', 0],\n"
     "        'latent_image': _lat_src,\n"
     "        'seed': seed, 'steps': int(t.get('krea2_steps', 12)),\n"
     "        'cfg': float(t.get('krea2_cfg', 1.0)),  # 既定 1.0=現行（negative は inert）。1.1-1.5 で negative が効き始める（速度低下とトレードオフ）\n"
     "        'sampler_name': _sampler, 'scheduler': _scheduler, 'denoise': _p1_denoise,\n"
     "    }}\n",
     'B1b img2img ノード + node10 張替え')

# ───────── B2a: generate_krea2_discord シグネチャ + global に _KREA2_LAST_REF_IMAGE ─────────
edit("                            allow_gloss=False, user_text=''):\n"
     "    \"\"\"Krea2 Turbo で画像を 1 枚生成し結果 dict を返す。\"\"\"\n"
     "    global _KREA2_LAST_GLOSS_STRIPPED, _KREA2_LAST_CAMERA\n",
     "                            allow_gloss=False, user_text='', ref_image_path=None):\n"
     "    \"\"\"Krea2 Turbo で画像を 1 枚生成し結果 dict を返す。\"\"\"\n"
     "    global _KREA2_LAST_GLOSS_STRIPPED, _KREA2_LAST_CAMERA, _KREA2_LAST_REF_IMAGE\n",
     'B2a generate シグネチャ + global')

# ───────── B2b: generate 冒頭で _KREA2_LAST_REF_IMAGE をリセット ─────────
edit("    _KREA2_LAST_CAMERA = None\n"
     "    _cam = None\n",
     "    _KREA2_LAST_CAMERA = None\n"
     "    _KREA2_LAST_REF_IMAGE = None\n"
     "    _cam = None\n",
     'B2b ref リセット')

# ───────── B2c: _build_krea2_wf 呼び出し前に ref_denoise 算出＋可視化、呼び出しに引数追加 ─────────
edit("    wf = _build_krea2_wf(prompt, negative=_negative, width=width, height=height, seed=seed,\n"
     "                          scene_type=scene_type, sampler=sampler, face_lora=face_lora, tuning=tuning,\n"
     "                          ckpt_override=ckpt_override)\n",
     "    # 【Phase B】img2img 構図参照（ref_image_path があるときだけ効く。None なら _build_krea2_wf は WF byte 一致）。\n"
     "    try:\n"
     "        _eff_ref_denoise = max(0.3, min(0.9, float((tuning or {}).get('krea2_ref_denoise', 0.65))))\n"
     "    except Exception:\n"
     "        _eff_ref_denoise = 0.65\n"
     "    if ref_image_path:\n"
     "        _KREA2_LAST_REF_IMAGE = {'file': str(ref_image_path), 'denoise': _eff_ref_denoise}\n"
     "        print(f'  🖼️ 構図参照: {os.path.basename(str(ref_image_path))} (denoise {_eff_ref_denoise:g})')\n"
     "    wf = _build_krea2_wf(prompt, negative=_negative, width=width, height=height, seed=seed,\n"
     "                          scene_type=scene_type, sampler=sampler, face_lora=face_lora, tuning=tuning,\n"
     "                          ckpt_override=ckpt_override,\n"
     "                          ref_image_path=ref_image_path, ref_denoise=_eff_ref_denoise)\n",
     'B2c 呼び出し + 可視化')

# ───────── B2d: 結果 dict に 'ref_image' ─────────
edit("        'camera': dict(_KREA2_LAST_CAMERA) if _KREA2_LAST_CAMERA else None,\n",
     "        'camera': dict(_KREA2_LAST_CAMERA) if _KREA2_LAST_CAMERA else None,\n"
     "        # 【Phase B】img2img 構図参照（None なら未使用＝現行動作）\n"
     "        'ref_image': dict(_KREA2_LAST_REF_IMAGE) if _KREA2_LAST_REF_IMAGE else None,\n",
     'B2d 結果 dict ref_image')

# ───────── 4 呼び出しへ /pose 自動接続（参照なし＝None＝現行動作＝WF byte 一致）─────────
# (1) チャット生成ループ（KREA2_ENGINE・channel_id）
edit("                                    generate_krea2_discord, _pj, width=_w, height=_h, allow_gloss=_krea2_user_wants_gloss(user_text), user_text=user_text,\n",
     "                                    generate_krea2_discord, _pj, width=_w, height=_h, allow_gloss=_krea2_user_wants_gloss(user_text), user_text=user_text, ref_image_path=_krea2_resolve_ref_image(channel_id),\n",
     'wire chat dispatch')
# (2) /generate（NEW_COMMANDS・itx.channel_id）
edit("                generate_krea2_discord, prompt, width=width, height=height, allow_gloss=_krea2_user_wants_gloss(prompt), user_text=prompt,\n",
     "                generate_krea2_discord, prompt, width=width, height=height, allow_gloss=_krea2_user_wants_gloss(prompt), user_text=prompt, ref_image_path=_krea2_resolve_ref_image(itx.channel_id),\n",
     'wire /generate')
# (3) /free（NEW_COMMANDS・itx.channel_id）
edit("                generate_krea2_discord, _eng_prompt, allow_gloss=_krea2_user_wants_gloss(prompt), user_text=prompt,\n",
     "                generate_krea2_discord, _eng_prompt, allow_gloss=_krea2_user_wants_gloss(prompt), user_text=prompt, ref_image_path=_krea2_resolve_ref_image(itx.channel_id),\n",
     'wire /free')
# (4) /ref（REF_GEN_NEW raw 文字列・itx.channel.id）
edit("    \"                        generate_krea2_discord, _k2_prompt, scene_type=scene,\\n\"\n",
     "    \"                        generate_krea2_discord, _k2_prompt, scene_type=scene, ref_image_path=_krea2_resolve_ref_image(itx.channel.id),\\n\"\n",
     'wire /ref')

# ───────── 検証 ─────────
ast.parse(open(GEN, encoding='utf-8').read())
print('OK: _gen_unified_bridge.py は構文 valid')
