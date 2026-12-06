# -*- coding: utf-8 -*-
"""長文・複雑な入力の生成意図判定（_gen_long）を実抽出して検証する。

背景（2026-08-30）:
  実会話 27 件を現行ロジックに通したところ 10 件（37%）が _gen_strong / _gen_soft の
  どちらにも当たらなかった。内訳は「長い英語プロンプトの貼り付け（705/673/399 文字）」と
  「長い日本語の情景指示」。どちらも日本語の生成語も「枚」も含まないため、
  forced tool_choice も reasoning_effort='high' も付かず、本文だけ返して生成しない事故になった。
  ＝長い入力ほど検出から漏れる逆転構造。

赤いテスト先行: 修正前は _gen_long が存在せず L1-L4 が FAIL。修正後に全て OK になる。

ソース: h3_server/krea2_chat.py（Discord bot から逐語で切り出した移植先）。
  旧版は synbai_discord_bridge_unified.ipynb の Krea2 セルから同じマーカーで切り出していた。
  切り出される判定ブロックは移植前後で byte 一致なので、ケース表・静的検査は 1 件も変えていない。
"""
import os, re, sys, time, textwrap

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _h3src import CHAT_SRC

src = CHAT_SRC
assert '_gen_kw_strong = [' in src and '_explicit_gen = _gen_strong or _gen_edit' in src, \
    'Krea2 の判定ブロックが見つかりません'

_i = src.index('_gen_kw_strong = [')
_i = src.rfind('\n', 0, _i) + 1
_j = src.index('_explicit_gen = _gen_strong or _gen_edit')
_j = src.index('\n', _j)
BLOCK = textwrap.dedent(src[_i:_j])


def evaluate(user_text):
    g = {
        're': re,
        'user_text': user_text,
        'channel_id': 1,
        'hist': [],
        'globals': lambda: {'_last_gen_at_by_channel': {1: time.time()}},
    }
    exec(BLOCK, g)
    return {'long': bool(g.get('_gen_long')), 'soft': bool(g.get('_gen_soft')),
            'explicit': bool(g.get('_explicit_gen'))}


# 実履歴にあった長い英語プロンプトと同じ形
EN_PROMPT = ('A highly detailed photorealistic image of a Japanese woman in her twenties, wearing a '
             'white linen sleeveless dress with visible fabric weave, standing barefoot by a large '
             'window in a small Tokyo apartment during late afternoon. Strong backlight creates a '
             'hair rim light and gentle lens flare. Shot from a slightly low angle, full body in '
             'frame, shallow depth of field. Realistic skin texture with visible fine pores.')
# 長い日本語の情景指示（衣装＋背景＋光＋ポーズ）
JP_SCENE = ('白いリネンのワンピースを着た女性が、夕方の窓際に立っている。逆光で髪に'
            'リムライトが入り、レンズフレアがうっすら出ている。少し見上げるアングルで全身を'
            '入れて、背景は生活感のあるワンルーム。床には洗濯かごとマグカップが置いてあって、'
            'カーテンは薄手で光が透けている。表情は控えめな微笑みで、髪はまとめずに下ろす。'
            '肌は毛穴が見える質感で、作り物っぽくしないでほしい。')
# 長いが画像プロンプトではないもの（誤爆してはいけない）
EN_LOG = ('Traceback most recent call last File main py line 42 in wrapper return func args kwargs '
          'File handler py line 118 in process raise ValueError invalid payload received from the '
          'upstream service after three consecutive retries with exponential backoff enabled and '
          'the connection pool exhausted during the nightly batch reconciliation job run')
JP_CHAT = ('今日はほんとに疲れた。朝から会議が続いて、昼ごはんもろくに食べられなくて、'
           '夕方にやっと一息つけた感じ。明日はもう少し余裕があるといいんだけど、'
           'たぶん似たような一日になりそうな気がしてる。とりあえず今日はもう寝ようと思う。'
           'おやすみ、また明日話そうね。ゆっくり休んでね。')

CASES = [
    (EN_PROMPT, True,  'L1 長い英語プロンプト'),
    (JP_SCENE,  True,  'L2 長い日本語の情景指示'),
    (EN_LOG,    False, 'L3 長いが画像プロンプトでない英文'),
    (JP_CHAT,   False, 'L4 長い雑談（情景語なし）'),
    ('ありがとう',   False, 'N1 短い雑談'),
    ('cfg0',         False, 'N2 設定コマンド'),
    ('5枚生成して',  False, 'N3 短い明示生成（strong で拾う）'),
]

fails = []
for text, exp, label in CASES:
    r = evaluate(text)
    ok = (r['long'] == exp)
    if not ok:
        fails.append(label)
    print('{} {:<28} _gen_long={:<5}(期待{:<5}) _gen_soft={:<5} explicit={} | {}文字'.format(
        'OK  ' if ok else 'FAIL', label, str(r['long']), str(exp),
        str(r['soft']), str(r['explicit']), len(text)))

print()
static = []
if '_gen_long' in BLOCK:
    # 長文判定は _gen_soft に合流する（tools には載るが forced tool_choice には載せない）
    if 'if _gen_long:' not in BLOCK or '_gen_soft = True' not in BLOCK:
        static.append('_gen_long が _gen_soft に合流していない')
    # forced tool_choice は _gen_strong / bot コミット限定のまま
    if '_gen_long' in src[src.index('_force_gen_tool = ('):src.index('_force_gen_tool = (') + 200]:
        static.append('_gen_long が forced tool_choice に混入している（勝手に生成が増える）')
    # reasoning_effort は長文にも広げる
    if "(KREA2_POD_PROMPT or _gen_strong or _force_gen_tool or _gen_long)" not in src:
        static.append('reasoning_effort が _gen_long に広がっていない')
    for m in static:
        print('FAIL 静的検査: ' + m)
    if not static:
        print('OK   静的検査: _gen_soft 合流 / forced 非混入 / reasoning_effort 拡張')
else:
    print('FAIL 静的検査: _gen_long が未実装')
    static.append('_gen_long 未実装')

print()
print('FAILS={}'.format(len(fails) + len(static)))
sys.exit(1 if (fails or static) else 0)
