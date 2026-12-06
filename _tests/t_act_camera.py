# -*- coding: utf-8 -*-
"""行為シーン（クンニ等）のカメラ注入と解剖補強を検証する（2026-08-30）。

背景:
  クンニ系の生成 94 枚すべてで、プロンプト先頭に
    'framed tightly on her upper body with her face filling most of the frame, ...'
  が入っていた。LLM が 'Close-up shot ... focusing on the oral sex' と書くと
  _CAM_CLOSE_EN_RE の close-up にマッチし、「行為のアップ」が「顔のアップ」に化けていた。
  さらに解剖句は framing=='full' or height=='low' のときしか入らないため、
  2 体が絡む＝融合が最も起きやすい条件で補強がゼロだった。

赤テスト先行: 修正前は R1-R4 が FAIL し、修正後に全て OK になる。
G* は「行為シーンでないときは従来と 1 バイトも変わらない」ことを OLD ノートとの比較で守る。

t_camera.py の抽出ユーティリティ（build_ns 等）を再利用する。
t_camera.py を import するとテスト本体まで走ってしまうので、
ヘルパー定義部（_fewshot_region_of の手前まで）だけを切り出して exec する。

【2026-09-18】Krea2 は Discord bot から h3_server/krea2_core.py + krea2_chat.py へ逐語で
  切り出された。NEW を h3_server/ に向け直した（検査の中身は 1 件も変えていない）。
  G1（byte 一致）は _bak_act スナップショットが在る限り実際に比較する。無ければ SKIP。
"""
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
NB_NEW = os.path.join(ROOT, 'h3_server')                              # 移植先（旧 unified.ipynb）
NB_OLD = os.path.join(ROOT, '_bak_act', 'unified.before_act.ipynb')

# ── t_camera.py のヘルパーだけを借りる ────────────────────────────────
_tc_src = io.open(os.path.join(HERE, 't_camera.py'), encoding='utf-8').read()
_cut = _tc_src.index('def _fewshot_region_of(')
_H = {'__name__': '_t_camera_helpers', '__file__': os.path.join(HERE, 't_camera.py')}
exec(compile(_tc_src[:_cut], 't_camera_helpers', 'exec'), _H)
load_cells = _H['load_cells']
_build_ns_raw = _H['build_ns']
_grab_cam_nodes = _H['_grab_cam_nodes']
_grab_node = _H['_grab_node']
_c5 = _H['_c5']

# t_camera の _grab_cam_nodes は「名前に cam を含む」ものしか拾わないので、
# 行為シーン判定（2026-08-30 追加）の定数と関数を明示的に足す。無ければ何もしない＝OLD でも動く。
_ACT_NODES = ('_KREA2_ACT_RE', '_KREA2_MULTI_BODY_CLAUSE', '_krea2_is_act_scene')


def build_ns(cells):
    ns = _build_ns_raw(cells)
    src = _c5(cells)
    for nm in _ACT_NODES:
        seg = _grab_node(src, nm)
        if seg is not None:
            exec(seg, ns['ns'])
    return ns

FAILS = []


def ck(name, cond, extra=''):
    print(('  OK   ' if cond else '  FAIL ') + name + (('   ' + str(extra)[:220]) if (extra and not cond) else ''))
    if not cond:
        FAILS.append(name)


NEW_CELLS = load_cells(NB_NEW)
NEW = build_ns(NEW_CELLS)
NEW_SRC = _c5(NEW_CELLS)

FACE_LEAD = 'her face filling most of the frame'
ACT_LEAD_MARK = 'point of contact'

# 実機（image_00046_.png）から取った、実際に失敗していたプロンプト
ACT_PROMPT = ('Two distinct Japanese women on rumpled white bed sheets. One woman is lying on her back '
              'with her legs raised and spread wide, holding her own thighs with her hands. The second '
              'woman is kneeling between her legs, head lowered, face close to her pussy, tongue extended '
              'licking her clit and labia. Close-up shot at eye level focusing on the oral sex and the '
              'connection between tongue and genitals. Soft natural lighting, photorealistic.')
ACT_PROMPT_NOCAM = ACT_PROMPT.replace(
    'Close-up shot at eye level focusing on the oral sex and the '
    'connection between tongue and genitals. ', '')
SOLO_CLOSE = ('A Japanese woman in a white blouse sitting by a window. Close-up shot of her face, '
              'soft natural light, photorealistic.')
SOLO_PLAIN = ('A Japanese woman in a white linen dress standing by a window in the late afternoon, '
              'soft natural light, photorealistic.')


def gen(ns, prompt, user_text='', tuning=None):
    """切り詰めた generate_krea2_discord を呼び、(positive, negative) を返す。"""
    return ns['gen'](prompt, user_text=user_text, tuning=tuning or {})


def spec(ns, prompt, user_text=''):
    f = ns['ns'].get('_krea2_camera_spec')
    return f(prompt, user_text, {}) if f else None


print('=' * 74)
print('[R 行為シーンのカメラ注入]')
_p, _n = gen(NEW, ACT_PROMPT)
ck('R1 行為+close-up で顔アップ lead を使わない', FACE_LEAD not in _p, _p[:150])
ck('R1b 行為+close-up は接点に寄る lead を使う', ACT_LEAD_MARK in _p, _p[:150])
_sp = spec(NEW, ACT_PROMPT)
ck('R1c 行為時は close の negative（full body, wide shot）を足さない',
   bool(_sp) and not any('wide shot' in x for x in (_sp.get('neg') or [])),
   _sp.get('neg') if _sp else None)
ck('R1d 行為時は focus swap が効く（crisp focus on the face が残らない）',
   'crisp focus on the face' not in _p, _p[-220:])

print()
print('[R 解剖・多体分離の補強]')
ck('R2 行為シーンで多体分離句が入る', 'no merging or fusing' in _p, _p[-260:])
ck('R2b 行為シーンで解剖句が入る',
   ('five fingers' in _p or 'anatomically correct' in _p.lower()), _p[-260:])
_p2, _ = gen(NEW, ACT_PROMPT_NOCAM)
ck('R3 カメラ語が無い行為シーンでも多体分離句が入る', 'no merging or fusing' in _p2, _p2[-260:])
ck('R3b カメラ語が無い行為シーンでも解剖句が入る',
   ('five fingers' in _p2 or 'anatomically correct' in _p2.lower()), _p2[-260:])

print()
print('[R 誤爆防止: 単独人物は従来どおり]')
_p3, _ = gen(NEW, SOLO_CLOSE)
ck('R4 単独人物の close-up は従来どおり顔アップ lead', FACE_LEAD in _p3, _p3[:150])
ck('R4b 単独人物には多体分離句を入れない', 'no merging or fusing' not in _p3)

print()
print('[G 後方互換: 行為シーンでなければ 1 バイトも変わらない]')
if not os.path.exists(NB_OLD):
    print('  SKIP G1 OLD ノートが無い（{}）'.format(os.path.relpath(NB_OLD, ROOT)))
else:
    OLD = build_ns(load_cells(NB_OLD))
    same = True
    for label, pr, ut in (('単独・カメラ語なし', SOLO_PLAIN, ''),
                          ('単独・close-up', SOLO_CLOSE, ''),
                          ('単独・全身', SOLO_PLAIN, '全身で'),
                          ('単独・ローアングル', SOLO_PLAIN, '低いアングルで'),
                          ('雑談的な短文', 'a cup of coffee on a wooden table', '')):
        # 2026-08-31: vignette 既定 OFF 化の差を打ち消して比較する（変数分離）
        # 2026-09-23: SNS 化で写真品質の既定を FLAT にしたので、比較では両者 0 に固定して
        #   「写真品質以外は変わっていない」を検証する（idol / vignette と同じ変数分離）。
        _tv = {'krea2_vignette': 1, 'krea2_photoreal_style': 0, 'krea2_phone': 0}
        a = gen(OLD, pr, ut, _tv)
        b = gen(NEW, pr, ut, _tv)
        ok = (a == b)
        ck('G1 {} が OLD と byte 一致'.format(label), ok,
           '差分: OLD…{} / NEW…{}'.format(a[0][:70], b[0][:70]) if not ok else '')
        same = same and ok

print()
print('[G 静的検査]')
ck('G2 _KREA2_ACT_RE が定義されている', '_KREA2_ACT_RE' in NEW_SRC)
ck('G3 顔アップ lead の定数は温存（単独人物用に必要）',
   '_KREA2_CAM_CLOSE_LEAD = ' in NEW_SRC and FACE_LEAD in NEW_SRC)
ck('G4 多体分離句の定数が定義されている', '_KREA2_MULTI_BODY_CLAUSE' in NEW_SRC)

print()
print('FAILS={}'.format(len(FAILS)))
sys.exit(1 if FAILS else 0)
