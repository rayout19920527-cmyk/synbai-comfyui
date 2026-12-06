# -*- coding: utf-8 -*-
"""Phase A / A1 後半 + A2: generate_krea2_discord へのカメラ注入配線（C1-C5）＋解剖アンカー（A2）＋
結果 dict の 'camera'＋3 つの生成呼び出しへの user_text 配線。

配線後の最終プロンプト順 = [LoRAトリガー][カメラ句][年齢アンカー][顔句][本文]…[仕上げ句]。
_cam が None（アングル語なし）なら全 `if _cam:` が no-op → 現行と 1 バイト一致（後方互換の砦）。

真実のソース = _gen_unified_bridge.py（KREA2_ENGINE と NEW_COMMANDS。repl_once アンカー無し）。index 差し替え。
"""
import ast

GEN = '_gen_unified_bridge.py'


def edit(old, new, tag):
    s = open(GEN, encoding='utf-8').read()
    n = s.count(old)
    assert n == 1, f'[{tag}] 期待 1 件だが {n} 件: {old[:70]!r}'
    s = s.replace(old, new)
    open(GEN, 'w', encoding='utf-8', newline='\r\n').write(s)
    print(f'  OK [{tag}]')


# ───────── C1: シグネチャに user_text=''、global に _KREA2_LAST_CAMERA ─────────
edit("                            allow_gloss=False):\n"
     '    """Krea2 Turbo で画像を 1 枚生成し結果 dict を返す。"""\n'
     "    global _KREA2_LAST_GLOSS_STRIPPED\n",
     "                            allow_gloss=False, user_text=''):\n"
     '    """Krea2 Turbo で画像を 1 枚生成し結果 dict を返す。"""\n'
     "    global _KREA2_LAST_GLOSS_STRIPPED, _KREA2_LAST_CAMERA\n",
     'C1 シグネチャ + global')

# ───────── C2: カメラ検出（注入前 prompt が対象。gloss 除去後・年齢/顔/仕上げ注入前）─────────
edit("        print(f'  ⚠️ Krea2 艶語サニタイズをスキップ: {_gl_e}')\n"
     "    # 年齢制御つきアンカー（woman→老け / 顔LoRA→童顔 の両対策）。krea2_youth=0 で無効、krea2_age(18-45) で年齢調整。\n",
     "        print(f'  ⚠️ Krea2 艶語サニタイズをスキップ: {_gl_e}')\n"
     "    # 【Phase A C2】カメラアングルの機械注入（検出＝注入前 prompt。None なら以降 1 バイトも変えない）。\n"
     "    #   ゲート型（_mot_lora_ok / _node_ok と同じ）＝ user_text（生発話・日本語）を prompt（LLM英語）より優先。\n"
     "    _KREA2_LAST_CAMERA = None\n"
     "    _cam = None\n"
     "    try:\n"
     "        _cam = _krea2_camera_spec(prompt, user_text, tuning)\n"
     "    except Exception as _cam_e:\n"
     "        _cam = None\n"
     "        print(f'  ⚠️ カメラ検出スキップ: {_cam_e}')\n"
     "    if _cam:\n"
     "        _KREA2_LAST_CAMERA = dict(_cam)\n"
     "        print(f'  🎥 カメラ注入: {_cam.get(\"desc\",\"\")}')\n"
     "    # 年齢制御つきアンカー（woman→老け / 顔LoRA→童顔 の両対策）。krea2_youth=0 で無効、krea2_age(18-45) で年齢調整。\n",
     'C2 検出')

# ───────── C3: カメラ句を LoRA トリガーの直前で前置（→最終順 [LoRA][カメラ][年齢][顔][本文]）─────────
edit("    _fl_for_trg = face_lora if isinstance(face_lora, list) else ([face_lora] if face_lora else [])\n",
     "    # 【Phase A C3】カメラ句を前置（年齢アンカーの後・LoRA トリガーの前 = 最終順 [LoRA][カメラ][年齢][顔][本文]）。\n"
     "    if _cam and _cam.get('lead'):\n"
     "        prompt = _cam['lead'] + prompt\n"
     "    _fl_for_trg = face_lora if isinstance(face_lora, list) else ([face_lora] if face_lora else [])\n",
     'C3 カメラ句前置')

# ───────── C4: 仕上げ句の「顔だけ解像」を「全身解像」へ置換（全身 or 低アングル時のみ・対象なければ no-op）─────────
edit("    _finish_clause = _KREA2_IDOL_CLAUSE if _idol_on else _KREA2_PHOTOREAL_CLAUSE\n",
     "    _finish_clause = _KREA2_IDOL_CLAUSE if _idol_on else _KREA2_PHOTOREAL_CLAUSE\n"
     "    # 【Phase A C4】全身/ローアングル時、仕上げ句の crisp focus on the face / shallow DoF を全身解像へ置換（.replace は対象消滅時 no-op）。\n"
     "    if _cam and _cam.get('swap_focus'):\n"
     "        for _cf_from, _cf_to in _KREA2_CAM_FOCUS_SWAPS:\n"
     "            _finish_clause = _finish_clause.replace(_cf_from, _cf_to)\n",
     'C4 focus swap')

# ───────── A2: 全身/ローアングル時のみ解剖アンカーを末尾付近へ（cfg=1.0 で negative inert ゆえ positive が唯一効く）─────────
edit("    _adh_fn = globals().get('_prompt_adherence_clauses')\n",
     "    # 【Phase A A2】全身/ローアングル時のみ解剖アンカー（Krea2 は解剖破綻抑制を持たない）。\n"
     "    #   base cell4 の _ANATOMY_CLAUSE を借り、無ければ Krea2 定数。手指の記述も足す（全身時に最も破綻が露出）。\n"
     "    try:\n"
     "        _anat_on = int(float((tuning or {}).get('krea2_anatomy', 1)))\n"
     "    except Exception:\n"
     "        _anat_on = 1\n"
     "    if _anat_on and _cam and (_cam.get('framing') == 'full' or _cam.get('height') == 'low'):\n"
     "        _anat = globals().get('_ANATOMY_CLAUSE') or _KREA2_ANATOMY_FALLBACK\n"
     "        _anat_full = (str(_anat).rstrip('. ') + '. ' + _KREA2_HAND_CLAUSE).strip()\n"
     "        if _anat_full[:40] not in prompt:\n"
     "            prompt = prompt.rstrip('. ') + '. ' + _anat_full\n"
     "    _adh_fn = globals().get('_prompt_adherence_clauses')\n",
     'A2 解剖アンカー')

# ───────── C5: 反対方向 negative（検出時のみ・adherence 反映後に）─────────
edit("    # 【2026-08-16】Colab で symlink のまま残った ckpt を WF 投入前にローカル実体化\n",
     "    # 【Phase A C5】カメラの反対方向 negative（検出時のみ）。cfg=1.0 で inert・/tune krea2_cfg 1.2 か /sampling angle で live。\n"
     "    if _cam and _cam.get('neg'):\n"
     "        _negative = (_negative.rstrip(', ') + ', ' + ', '.join(_cam['neg'])).strip(', ')\n"
     "    # 【2026-08-16】Colab で symlink のまま残った ckpt を WF 投入前にローカル実体化\n",
     'C5 negative')

# ───────── 結果 dict に 'camera' を追加 ─────────
edit("        'gloss_stripped': list(_KREA2_LAST_GLOSS_STRIPPED) if _KREA2_LAST_GLOSS_STRIPPED else None,\n",
     "        'gloss_stripped': list(_KREA2_LAST_GLOSS_STRIPPED) if _KREA2_LAST_GLOSS_STRIPPED else None,\n"
     "        'camera': dict(_KREA2_LAST_CAMERA) if _KREA2_LAST_CAMERA else None,\n",
     '結果 dict camera')

# ───────── user_text 配線（3 点。allow_gloss と同じ位置）─────────
# 3798（KREA2_ENGINE・チャット生成ループ）: user_text 変数を渡す
edit("                                    generate_krea2_discord, _pj, width=_w, height=_h, allow_gloss=_krea2_user_wants_gloss(user_text),\n",
     "                                    generate_krea2_discord, _pj, width=_w, height=_h, allow_gloss=_krea2_user_wants_gloss(user_text), user_text=user_text,\n",
     'user_text チャット')
# 4487（NEW_COMMANDS・/krea2）: prompt（ユーザー入力）を user_text に
edit("                generate_krea2_discord, prompt, width=width, height=height, allow_gloss=_krea2_user_wants_gloss(prompt),\n",
     "                generate_krea2_discord, prompt, width=width, height=height, allow_gloss=_krea2_user_wants_gloss(prompt), user_text=prompt,\n",
     'user_text /krea2')
# 4592（NEW_COMMANDS・/krea2_jp）: 生の日本語 prompt を user_text に（_eng_prompt は英訳済み）
edit("                generate_krea2_discord, _eng_prompt, allow_gloss=_krea2_user_wants_gloss(prompt),\n",
     "                generate_krea2_discord, _eng_prompt, allow_gloss=_krea2_user_wants_gloss(prompt), user_text=prompt,\n",
     'user_text /krea2_jp')

# ───────── 検証 ─────────
ast.parse(open(GEN, encoding='utf-8').read())
print('OK: _gen_unified_bridge.py は構文 valid')
