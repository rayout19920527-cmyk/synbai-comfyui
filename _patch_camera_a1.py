# -*- coding: utf-8 -*-
"""Phase A / A1 前半: カメラアングルの機械注入用「定数」と「検出器」を KREA2_ENGINE に追加する。

- 定数（LEAD / NEG / FOCUS_SWAPS / NEG_MARKERS / anatomy fallback / hand clause / _KREA2_LAST_CAMERA）は
  _KREA2_IDOL_NEG_SWAP の直後（マーカー群の末尾）へ挿入する。
- 検出器（_jp_pos / _krea2_cam_height / _krea2_cam_framing / _krea2_camera_spec）と compiled 正規表現は
  _krea2_age_anchor の直後（_krea2_resolve_face_trigger の前）へ挿入する。

LLM に教える語（system prompt の shot from a low angle …）とは逐語重複しない別の言い回しにする
（2026-08-17「マーカーに LLM 推奨語を使わない」原則を最初から回避＋同じ幾何を非同義で二重に述べて concept を強くする）。
_krea2_camera_spec は None を返したら呼び出し側は 1 バイトも変えない（_mot_lora_ok / _node_ok と同じゲート型）。

真実のソース = _gen_unified_bridge.py の KREA2_ENGINE（repl_once アンカー無し）。index ベース差し替え。
編集ごとに read し直す（オフセットずれ回避）。CRLF は newline='\\r\\n' で保持。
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


# ───────── 1) 定数ブロック（_KREA2_IDOL_NEG_SWAP の直後）─────────
CONST_ANCHOR = (
    "_KREA2_IDOL_NEG_SWAP = 'visible pores, skin blemishes, freckles, dull skin, harsh flash, amateur snapshot'  # UNUSED (2026-08-16 B-2)"
)
CONST_BLOCK = '''

# ── 【Phase A A1】カメラアングルの機械注入用の LEAD / NEG 定数（2026-08-18）─────────────
# 会話 LLM に教える語（system prompt の shot from a low angle / worm's eye view 等）とは
# 逐語重複しない別の言い回しにする（同じ幾何を非同義で二重に述べる＝concept が強くなる。
# 2026-08-17「重複ガードのマーカーに LLM 推奨語を使わない」原則も最初から回避できる）。
# tier2（strength>=2）は文字数を増やして前置を強める。
_KREA2_CAM_LOW_LEAD = 'photographed from below at floor level, the lens aimed upward at her, she is seen from beneath her eye line, '
_KREA2_CAM_LOW_LEAD2 = 'photographed from ground level with the lens tilted sharply upward, an extreme worm-level view looking up at her from the floor, she looms above the very low camera, '
_KREA2_CAM_HIGH_LEAD = 'photographed from above her head, the lens angled downward onto her, she is seen from over her eye line, '
_KREA2_CAM_HIGH_LEAD2 = 'photographed steeply from overhead with the lens pointing straight down at her, a pronounced downward bird-level view looking down onto her, '
_KREA2_CAM_FULL_LEAD = 'her entire body fits inside the frame from the top of her head down to her feet, a wide head-to-toe framing with space around her, '
_KREA2_CAM_FULL_LEAD2 = 'her whole figure from head to feet is captured with room to spare, a full head-to-toe wide shot showing her legs and footwear completely, '
_KREA2_CAM_CLOSE_LEAD = 'framed tightly on her upper body with her face filling most of the frame, an intimate close framing, '
# 「顔だけ解像」を「全身解像」へ置換する（削除でなく replace＝対象消滅時 no-op ＝ 08-16 I-1「crisp focus は残す」を破壊しない）。
_KREA2_CAM_FOCUS_SWAPS = (
    ('crisp focus on the face', 'crisp focus across her whole figure from head to feet, her face still sharp'),
    ('shallow depth of field with soft background bokeh', 'moderate depth of field that keeps her entire body sharp while the background stays gently soft'),
)
# 検出方向に応じて条件付きで negative へ足す（無条件だと cfg>1 で逆方向の要求を潰す）。cfg=1.0 では inert・/tune krea2_cfg 1.2 か /sampling angle で live。
_KREA2_CAM_NEG_LOW = 'high angle, looking down at her, overhead view, top-down shot'
_KREA2_CAM_NEG_HIGH = 'low angle, looking up at her, worm eye view, upward shot'
_KREA2_CAM_NEG_FULL = 'cropped body, close-up, bust shot, head and shoulders only, cut-off legs, cut-off feet'
_KREA2_CAM_NEG_CLOSE = 'full body, wide shot, distant framing'
# 日本語の打ち消し検出用（キーワード直後 8 文字以内にこれらが来たら否定＝そのヒットは無視）。
_KREA2_CAM_NEG_MARKERS = ('じゃなく', 'ではなく', 'じゃない', 'ではない', 'ないで', 'なしで', 'やめ', '禁止', '無し')
# A2 用: Krea2 は解剖破綻抑制を 1 つも持たない。cfg=1.0 で negative は inert なので positive に置くのが唯一効く。
# base cell4 の _ANATOMY_CLAUSE を優先し、無ければこのフォールバックを使う。
_KREA2_ANATOMY_FALLBACK = 'anatomically correct proportions, natural body proportions, correct limb count, no extra or fused body parts, natural leg-to-torso ratio, feet firmly planted on the ground'
# 手指の記述は Z-Image の手 Detailer positive を流用（全身時に最も露出する破綻）。
_KREA2_HAND_CLAUSE = 'accurate fingers, correct number of fingers, five fingers per hand'
# 直近のカメラ注入内容（Discord スポイラー/結果 dict 表示用。_KREA2_LAST_FD_STATUS と同設計）。
_KREA2_LAST_CAMERA = None'''
edit(CONST_ANCHOR, CONST_ANCHOR + CONST_BLOCK, 'A1 定数ブロック')


# ───────── 2) 検出器ブロック（_krea2_age_anchor の直後）─────────
# _krea2_age_anchor は `return anchor, neg` で終わり、その後空行 → def _krea2_resolve_face_trigger。
DET_ANCHOR = (
    "    return anchor, neg\n"
    "\n"
    "def _krea2_resolve_face_trigger(face_lora):"
)
DET_BLOCK = '''    return anchor, neg

# ── 【Phase A A1】カメラアングル検出器（純関数・_prompt_adherence_clauses と同型）─────────────
# 英語は「カメラ文脈が伴う形」だけを拾う（light from above / water from below や、
# few-shot の flushed face looking down at the viewer〔被写体が見下ろす＝カメラは低い＝逆〕を誤爆しない）。
_CAM_LOW_EN_RE = re.compile(
    r"low[ -]angle|worm'?s?[ -]?eye|worm[ -]level|"
    r"looking up at (?:her|the subject|the woman|him)|"
    r"upward (?:angle|view|shot|tilt)|"
    r"(?:camera|lens)[^.]{0,25}?(?:on|at|near|placed on) the floor|"
    r"(?:shot|photographed|taken|seen|captured) from below|"
    r"from below[^.]{0,25}?(?:looking up|up at|at her|upward|the camera|the lens)")
_CAM_HIGH_EN_RE = re.compile(
    r"high[ -]angle|bird'?s?[ -]?eye|bird[ -]level|overhead (?:shot|view|angle|camera)|top[ -]down|"
    r"looking down at (?:her|the subject|the woman)|"
    r"downward (?:angle|view|shot|tilt)|"
    r"(?:shot|photographed|taken|seen|captured) from above|"
    r"from above[^.]{0,25}?(?:looking down|down at|onto her|downward)")
_CAM_FULL_EN_RE = re.compile(
    r"full[ -]?body|full[ -]length|full[ -]figure|head[ -]to[ -]toe|head to toe|"
    r"head to feet|from head to (?:feet|toe)|whole body|entire body|full[ -]?shot|"
    r"wide shot (?:of|showing)")
_CAM_CLOSE_EN_RE = re.compile(
    r"close[ -]?up|bust[ -]?shot|bust[ -]?up|head and shoulders|"
    r"tight (?:crop|framing|shot)|portrait crop|face fills the frame|"
    r"upper[ -]body (?:shot|crop|framing)")
_CAM_LOW_JP = ('ローアングル', '低アングル', '仰角', '見上げ', 'あおり', 'アオリ', '煽り', '床から', '下から', 'ローポジ')
_CAM_HIGH_JP = ('ハイアングル', '俯瞰', '見下ろし', '真俯瞰', '鳥瞰')
_CAM_FULL_JP = ('全身', 'フルポーズ', 'フルショット', 'フルボディ', '足先まで', '頭から足', '頭からつま先', '立ち姿全身')
_CAM_CLOSE_JP = ('クローズアップ', 'バストアップ', '顔アップ', 'ドアップ', '寄りで', '上半身', '顔寄り')

def _cam_jp_pos(text, kw):
    """kw が text 内に「否定されずに」現れる最初の位置。無ければ -1（打ち消しは先剥がしせず tail 8 文字で判定）。"""
    idx = 0
    while True:
        i = text.find(kw, idx)
        if i < 0:
            return -1
        tail = text[i + len(kw): i + len(kw) + 8]
        if not any(m in tail for m in _KREA2_CAM_NEG_MARKERS):
            return i
        idx = i + len(kw)

def _cam_axis(text, jp_words, en_re, jp_words2, en_re2, label1, label2):
    """1 軸（height=low/high, framing=full/close）の検出。JP＋EN のヒット位置を集め、後に出た方が勝つ。"""
    if not text:
        return None
    hits = []
    for kw in jp_words:
        p = _cam_jp_pos(text, kw)
        if p >= 0:
            hits.append((p, label1))
    for kw in jp_words2:
        p = _cam_jp_pos(text, kw)
        if p >= 0:
            hits.append((p, label2))
    tl = text.lower()
    for m in en_re.finditer(tl):
        hits.append((m.start(), label1))
    for m in en_re2.finditer(tl):
        hits.append((m.start(), label2))
    if not hits:
        return None
    hits.sort()
    return hits[-1][1]

def _krea2_cam_height(text):
    return _cam_axis(str(text or ''), _CAM_LOW_JP, _CAM_LOW_EN_RE, _CAM_HIGH_JP, _CAM_HIGH_EN_RE, 'low', 'high')

def _krea2_cam_framing(text):
    return _cam_axis(str(text or ''), _CAM_FULL_JP, _CAM_FULL_EN_RE, _CAM_CLOSE_JP, _CAM_CLOSE_EN_RE, 'full', 'close')

def _krea2_camera_spec(prompt, user_text='', tuning=None):
    """カメラアングルの機械注入スペックを返す。None なら呼び出し側は 1 バイトも変えない（ゲート型）。
    user_text（ユーザーの生発話・日本語）を prompt（LLM の英語）より優先する。"""
    t = tuning or {}
    try:
        if not int(float(t.get('krea2_camera', 1))):
            return None
    except Exception:
        pass
    try:
        strength = float(t.get('krea2_camera_strength', 1.0))
    except Exception:
        strength = 1.0
    if strength <= 0:
        return None  # /tune krea2_camera_strength 0 → 無効（byte 一致を保つ）
    try:
        swap_on = int(float(t.get('krea2_camera_focus_swap', 1)))
    except Exception:
        swap_on = 1
    _up = str(user_text or '')
    _pp = str(prompt or '')
    # user_text（日本語）を優先。無い軸だけ prompt（英語）で補う。
    h = _krea2_cam_height(_up) or _krea2_cam_height(_pp)
    f = _krea2_cam_framing(_up) or _krea2_cam_framing(_pp)
    if not h and not f:
        return None
    strong = strength >= 2
    lead = ''
    neg = []
    parts = []
    if h == 'low':
        lead += (_KREA2_CAM_LOW_LEAD2 if strong else _KREA2_CAM_LOW_LEAD)
        neg.append(_KREA2_CAM_NEG_LOW)
        parts.append('low angle')
    elif h == 'high':
        lead += (_KREA2_CAM_HIGH_LEAD2 if strong else _KREA2_CAM_HIGH_LEAD)
        neg.append(_KREA2_CAM_NEG_HIGH)
        parts.append('high angle')
    if f == 'full':
        lead += (_KREA2_CAM_FULL_LEAD2 if strong else _KREA2_CAM_FULL_LEAD)
        neg.append(_KREA2_CAM_NEG_FULL)
        parts.append('full body')
    elif f == 'close':
        lead += _KREA2_CAM_CLOSE_LEAD
        neg.append(_KREA2_CAM_NEG_CLOSE)
        parts.append('close-up')
    swap_focus = bool(swap_on) and (f == 'full' or h == 'low')
    return {
        'height': h, 'framing': f, 'lead': lead, 'neg': neg,
        'swap_focus': swap_focus, 'strength': strength,
        'desc': ' + '.join(parts) + f'（focus swap {"ON" if swap_focus else "OFF"}, strength {strength:g}）',
    }

def _krea2_resolve_face_trigger(face_lora):'''
edit(DET_ANCHOR, DET_BLOCK, 'A1 検出器ブロック')

# ───────── 検証（generator 自体の構文）─────────
src = open(GEN, encoding='utf-8').read()
ast.parse(src)
print('OK: _gen_unified_bridge.py は構文 valid')
