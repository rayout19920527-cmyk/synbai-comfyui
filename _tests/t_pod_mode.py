# -*- coding: utf-8 -*-
"""KREA2_POD_PROMPT（Pod 時代のプロンプト整形に戻すモード）を検証する（2026-08-30）。

背景:
  ユーザー証言「ディスコードの理解度はランポッド時代が一番よかった」。
  生成 586 枚の実測でも、顔アップ lead が入った 152 枚は【全件】LLM の英文からの誤検出で、
  うち 106 枚（70%）は LLM 自身が『性器/オーラル/尻に寄れ』と書いていた＝指示と正面衝突。
  Pod 版（_bak_remote3）にはカメラ注入・忠実翻訳・注入の条件化が 1 つも存在しない。

このスイートが守るもの:
  P  KREA2_POD_PROMPT=True（実機の既定）で機械注入が止まること
  R  KREA2_POD_PROMPT=False で 2026-08-30 実装（_bak_pod スナップショット）と byte 一致＝いつでも戻せる
  S  Pod モードの各ゲートが実装されていること（静的）

【2026-09-18】Krea2 は Discord bot から h3_server/krea2_core.py + krea2_chat.py へ逐語で
  切り出された。NEW を h3_server/ に向け直した（検査の中身は 1 件も変えていない）。
  R（byte 一致）は _bak_pod スナップショットが在る限り実際に比較する。無ければ SKIP。
"""
import io
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
NB_NEW = os.path.join(ROOT, 'h3_server')                              # 移植先（旧 unified.ipynb）
NB_PRE = os.path.join(ROOT, '_bak_pod', 'unified.before_pod.ipynb')   # Pod モード導入の直前

# t_camera.py のヘルパーだけ借りる（テスト本体は走らせない）
_tc = io.open(os.path.join(HERE, 't_camera.py'), encoding='utf-8').read()
_H = {'__name__': '_t_camera_helpers', '__file__': os.path.join(HERE, 't_camera.py')}
exec(compile(_tc[:_tc.index('def _fewshot_region_of(')], 't_camera_helpers', 'exec'), _H)
load_cells = _H['load_cells']
_build_ns = _H['build_ns']
_grab_node = _H['_grab_node']
_c5 = _H['_c5']

FAILS = []


def ck(name, cond, extra=''):
    print(('  OK   ' if cond else '  FAIL ') + name + (('   ' + str(extra)[:220]) if (extra and not cond) else ''))
    if not cond:
        FAILS.append(name)


def build(path, pod):
    cells = load_cells(path)
    ns = _build_ns(cells)
    src = _c5(cells)
    for nm in ('_KREA2_ACT_RE', '_KREA2_MULTI_BODY_CLAUSE', '_krea2_is_act_scene'):
        seg = _grab_node(src, nm)
        if seg is not None:
            exec(seg, ns['ns'])
    ns['ns']['KREA2_POD_PROMPT'] = pod     # build_ns は常に False を入れるので上書きする
    return ns


def gen(ns, prompt, user_text='', tuning=None):
    return ns['gen'](prompt, user_text=user_text, tuning=tuning or {})


FACE_LEAD = 'her face filling most of the frame'
# 実機（image_00046_.png 相当）で失敗していたプロンプト
ACT = ('Two distinct Japanese women on rumpled white bed sheets. One woman is lying on her back with '
       'her legs raised and spread wide. The second woman is kneeling between her legs, tongue extended '
       'licking her clit and labia. Close-up shot at eye level focusing on the oral sex.')
BUTT = ('A Japanese woman with a plump ass, completely nude, on all fours in a doggy-style pose on '
        'rumpled bed sheets, ass up high, back arched, looking back over her shoulder. Extreme close-up '
        'of her plump detailed buttocks, camera focused on her rear from behind at hip height.')
SOLO = ('A Japanese woman in a white linen dress standing by a window in the late afternoon, '
        'soft natural light, photorealistic.')

NEW_POD = build(NB_NEW, True)
NEW_OFF = build(NB_NEW, False)
NEW_SRC = _c5(load_cells(NB_NEW))

print('=' * 74)
print('[P Pod モード（実機の既定）で機械注入が止まる]')
_p, _ = gen(NEW_POD, BUTT)
ck('P1 尻の寄りに顔アップ lead を入れない', FACE_LEAD not in _p, _p[:140])
_, _neg = gen(NEW_POD, BUTT)
ck('P1b 寄り指定を打ち消す negative（full body, wide shot）を足さない',
   'wide shot' not in _neg, _neg[-120:])
_spec = NEW_POD['ns']['_krea2_camera_spec'](BUTT, '', {})
ck('P2 カメラ spec が None（lead も neg も swap も不発）', _spec is None, _spec)
_pa, _ = gen(NEW_POD, ACT)
ck('P3 行為シーンでも顔アップ lead を入れない', FACE_LEAD not in _pa, _pa[:140])
ck('P3b 行為シーン由来の多体分離句も入れない（Pod 相当）',
   'no merging or fusing' not in _pa, _pa[-200:])
ck('P4 日本語で顔アップと言っても Pod モードでは注入しない（丸ごと停止）',
   FACE_LEAD not in gen(NEW_POD, SOLO, '顔アップで')[0])
ck('P5 /tune krea2_camera 1 で個別に復帰できる',
   FACE_LEAD in gen(NEW_POD, SOLO, '顔アップで', {'krea2_camera': 1})[0])

print()
print('[R KREA2_POD_PROMPT=False で 2026-08-30 実装と byte 一致（いつでも戻せる）]')
if not os.path.exists(NB_PRE):
    print('  SKIP R  スナップショットが無い（{}）'.format(os.path.relpath(NB_PRE, ROOT)))
else:
    PRE = build(NB_PRE, False)
    for label, pr, ut in (('尻の寄り', BUTT, ''), ('行為シーン', ACT, ''),
                          ('単独', SOLO, ''), ('日本語で顔アップ', SOLO, '顔アップで'),
                          ('全身', SOLO, '全身で'), ('ローアングル', SOLO, '低いアングルで')):
        # 2026-08-31: vignette 既定 OFF 化の差を打ち消して比較する（変数分離）
        # 2026-09-23: SNS 化で写真品質の既定を FLAT にしたので、比較では両者 0 に固定して
        #   「写真品質以外は変わっていない」を検証する（idol / vignette と同じ変数分離）。
        _tv = {'krea2_vignette': 1, 'krea2_photoreal_style': 0, 'krea2_phone': 0}
        a = gen(PRE, pr, ut, _tv)
        b = gen(NEW_OFF, pr, ut, _tv)
        ck('R {} が導入前と byte 一致'.format(label), a == b,
           'OLD…{} / NEW…{}'.format(a[0][:60], b[0][:60]) if a != b else '')

print()
print('[S 静的検査]')
ck('S1 KREA2_POD_PROMPT の既定は True',
   re.search(r'^KREA2_POD_PROMPT = True$', NEW_SRC, re.M) is not None)
ck('S2 カメラ既定がフラグ連動', '_cam_default = 0 if KREA2_POD_PROMPT else 1' in NEW_SRC)
ck('S3 行為シーン判定がフラグ連動',
   '_act_scene = (not KREA2_POD_PROMPT) and _krea2_is_act_scene' in NEW_SRC)
ck('S4 カメラ関連の定数・関数は消していない（False で戻せる）',
   all(k in NEW_SRC for k in ('_KREA2_CAM_CLOSE_LEAD = ', '_KREA2_CAM_CLOSE_LEAD_ACT',
                              '_KREA2_CAM_FOCUS_SWAPS_ACT', '_KREA2_MULTI_BODY_CLAUSE',
                              'def _krea2_camera_spec', 'def _krea2_is_act_scene')))
ALL = '\n'.join(load_cells(NB_NEW))
ck('S5 忠実翻訳ディレクティブが Pod モードで空',
   "_fidelity_inject = '' if KREA2_POD_PROMPT else" in ALL)
# 2026-09-23: 市場/蒸留/visual の注入は撤去。gate（_inject_all）と learn だけが残る。
ck('S6 学習の注入が Pod モードで常時',
   '_inject_all = _omakase_pure or KREA2_POD_PROMPT' in ALL
   and 'if _inject_all and _good_examples_krea2' in ALL)
ck('S7 reasoning_effort が Pod モードで常時 high',
   "if _k_k2 == 'grok' and (KREA2_POD_PROMPT or _gen_strong" in ALL)
ck('S8 画像プロンプトを変えない今日の修正は残す（質問検出・長文検出）',
   '_ask_turn' in ALL and '_gen_long' in ALL)

print()
print('[S few-shot に Pod の 3 例が戻っている]')
_xml = None
for nm in ('_KREA2_TOOL_XML',):
    seg = _grab_node(NEW_SRC, nm)
    if seg:
        _g = {}
        exec(seg, _g)
        _xml = _g[nm]
for label, key in (('体型・肌の指定', 'ぽっちゃり体型で日焼け跡'),
                   ('身体ディテール', '陰毛濃いめ・腋毛あり'),
                   ('pov の生活導線', '同棲彼氏目線')):
    ck('S9 {} の例が含まれる'.format(label), bool(_xml) and key in _xml)
ck('S10 few-shot が Pod 水準（9,000 字以上）',
   bool(_xml) and len(_xml[_xml.find('Example ('):]) >= 9000,
   len(_xml[_xml.find('Example ('):]) if _xml else 0)

print()
print('FAILS={}'.format(len(FAILS)))
sys.exit(1 if FAILS else 0)
