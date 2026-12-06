# -*- coding: utf-8 -*-
"""高速モード /tune krea2_fast 1（2026-08-19）。

ユーザー要望「1 枚 1 枚の生成速度も上げたい」。Krea2 の per-image は
本サンプリング(12step) + 2-pass リファイン(+4step+upscale+VAE) + FaceDetailer(顔再サンプリング)
で構成される。`krea2_fast=1` で **2-pass OFF・FaceDetailer OFF・steps→8** に一括で落として
per-image を短縮する（品質とのトレードオフ）。既定 0＝従来挙動と完全一致（後方互換）。

真実のソース `_gen_unified_bridge.py` のみ編集。repl1(assert count==1)+ast.parse。
"""
import ast
import io

P = '_gen_unified_bridge.py'
s = io.open(P, encoding='utf-8').read()


def repl1(text, old, new):
    n = text.count(old)
    assert n == 1, f'置換対象が {n} 件（1 であるべき）: {old[:70]!r}'
    return text.replace(old, new, 1)


# ── R1: _TUNE_RANGE 注入に krea2_fast を登録（/tune autocomplete と検証に載る）──
_r1_old = ("    \"    'krea2_ref_denoise': (0.3, 0.9),\\n\"\n"
           "    \"}\\n\")")
_r1_new = ("    \"    'krea2_ref_denoise': (0.3, 0.9),\\n\"\n"
           "    \"    'krea2_fast': (0, 1),\\n\"\n"
           "    \"}\\n\")")
s = repl1(s, _r1_old, _r1_new)

# ── R2: _build_krea2_wf 冒頭（t 確定直後）で fast なら 3 キーを上書き ──
_r2_old = ("    t = tuning or {}\n"
           "    _sampler = str(t.get('krea2_sampler', sampler or 'euler') or 'euler')")
_r2_new = "".join([
    "    t = tuning or {}\n",
    "    # ── 高速モード（/tune krea2_fast 1）: 2-pass と FaceDetailer を切り steps を 8 に落として 1 枚の生成時間を短縮 ──\n",
    "    #   既定 0＝従来どおり（2-pass ON・FaceDetailer ON・steps 12）。品質とのトレードオフ。\n",
    "    if int(t.get('krea2_fast', 0) or 0):\n",
    "        try:\n",
    "            _fs = int(float(t.get('krea2_steps', 12) or 12))\n",
    "        except Exception:\n",
    "            _fs = 12\n",
    "        t = {**t, 'krea2_2pass': 0, 'krea2_face_detailer': 0, 'krea2_steps': min(_fs, 8)}\n",
    "    _sampler = str(t.get('krea2_sampler', sampler or 'euler') or 'euler')",
])
s = repl1(s, _r2_old, _r2_new)

ast.parse(s)
io.open(P, 'w', encoding='utf-8').write(s)
print('OK: 高速モード krea2_fast を追加（R1 _TUNE_RANGE 登録 / R2 _build_krea2_wf 上書き・各 count==1・ast.parse OK）')
