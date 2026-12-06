# -*- coding: utf-8 -*-
"""質問・説明ターンの判定（_convo_ask / _ask_turn / _force_no_gen）を実抽出して検証する。

背景（2026-08-30）:
  08-19 に入れた質問検出が裸の部分一致だったため、「なんでもいいから5枚作って」
  「背景は何でもいいから3枚」「説明的なポーズじゃなくて…作って」等が質問ターン扱いになり、
  tool_choice='none' で generate_krea2 を【構造的に呼べなく】していた（8 件中 6 件で誤爆）。
  長文ほど部分一致しやすく、ENABLE_TOOL_GATING=False でも回避できない。

赤いテスト先行: 修正前は FP1-6 / R4 / R5 / R6 が FAIL し、修正後に全て OK になる。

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
assert not BLOCK.startswith(' '), 'dedent 失敗'


def evaluate(user_text, recent=True):
    g = {
        're': re,
        'user_text': user_text,
        'channel_id': 1,
        'hist': [],
        'globals': lambda: {'_last_gen_at_by_channel': ({1: time.time()} if recent else {})},
    }
    exec(BLOCK, g)
    # _ask_turn は修正後にだけ存在する。無い版では _force_no_gen が同じ役割だった。
    blocked = bool(g.get('_ask_turn', g.get('_force_no_gen')))
    return {
        'blocked': blocked,                      # 生成語を落とす（生成させない）
        'hard': bool(g.get('_force_no_gen')),    # tool_choice='none'（構造的ブロック）
        'explicit': bool(g.get('_explicit_gen')),
    }


# (発話, 直近生成あり?, 期待 blocked, 期待 hard, ラベル)
CASES = [
    # ── 旧実装が誤爆していたもの（生成できないといけない）──
    ('なんでもいいから5枚作って',                              True,  False, False, 'FP1 なんでも'),
    ('おまかせでなんでもいいよ',                                True,  False, False, 'FP2 なんでも'),
    ('白いワンピで、背景は何でもいいから3枚',                   True,  False, False, 'FP3 何でも'),
    ('この構図どう思う？で、こんな感じで5枚',                   True,  False, False, 'FP4 質問+生成'),
    ('夕方の窓際で逆光、少し見上げる構図。理由は雰囲気を出したいから。5枚お願い',
                                                                True,  False, False, 'FP5 理由'),
    ('説明的なポーズじゃなくて自然なやつで作って',              True,  False, False, 'FP6 説明的'),
    # ── 明示 no-gen（唯一の hard block）──
    ('生成する前になんで上からのアングルになるか教えて',        True,  True,  True,  'L1 生成する前に'),
    ('生成しないで、なんでこうなるか教えて',                    True,  True,  True,  'L2 生成しないで'),
    ('作る前に一つ確認したい',                                  True,  True,  True,  'L3 作る前に'),
    # ── 純粋な質問（生成はしないが hard block はしない）──
    ('なんで上からのアングルになるの？',                        True,  True,  False, 'Q1 なんで〜の？'),
    ('どうしてこの構図なのか教えて',                            True,  True,  False, 'Q2 教えて'),
    ('仕組みってどうなってるの？',                              True,  True,  False, 'Q3 仕組み'),
    ('この画像おかしくない？',                                  True,  True,  False, 'Q4 おかしくない？'),
    ('なんでもいいけど、どうしてそうなるのか教えて',            True,  True,  False, 'Q5 マスク後も質問'),
    ('さっきの、なんでこうなったか教えて',                      True,  True,  False, 'R6 修正語+質問'),
    # ── 通常の生成・修正指示（一切止めない）──
    ('5枚生成して',                                             True,  False, False, 'R1 明示生成'),
    ('おまかせで',                                              True,  False, False, 'R2 おまかせ'),
    ('背景を海辺にして',                                        True,  False, False, 'R3 修正指示'),
    ('前に作ってもらったやつと同じ感じで3枚',                   True,  False, False, 'R4 前に〜3枚'),
    ('描いた絵、前に見せてくれたよね',                          True,  False, False, 'R5 描いた〜前に'),
    ('ありがとう',                                              True,  False, False, 'R7 雑談'),
]

fails = []
for text, recent, exp_blocked, exp_hard, label in CASES:
    r = evaluate(text, recent)
    ok = (r['blocked'] == exp_blocked) and (r['hard'] == exp_hard)
    if not ok:
        fails.append(label)
    print('{} {:<18} blocked={:<5}(期待{:<5}) hard={:<5}(期待{:<5}) | {}'.format(
        'OK  ' if ok else 'FAIL', label, str(r['blocked']), str(exp_blocked),
        str(r['hard']), str(exp_hard), text[:34]))

# ── 静的検査: アーキテクチャ上の決定を silent regression から守る ──
print()
static = []
if '_ask_turn' in BLOCK:
    # tool_choice='none' は明示 no-gen だけ＝_force_no_gen は _no_gen_now のみで決まる
    if not re.search(r'_force_no_gen = _no_gen_now\b', BLOCK):
        static.append('_force_no_gen が _no_gen_now 単独で決まっていない（質問だけで hard block しうる）')
    if '_gen_edit = False' not in BLOCK:
        static.append('質問ターンで _gen_edit を解除していない')
    if '_gen_long' not in BLOCK:
        static.append('_gen_long（長文の生成意図判定）が無い')
    if 'and not _ask_turn)' not in src:
        static.append('_bot_commit が _ask_turn を見ていない')
    if "'none' if _force_no_gen else" not in src:
        static.append("tool_choice の 'none' が _force_no_gen 以外で立ちうる")
    for m in static:
        print('FAIL 静的検査: ' + m)
    if not static:
        print('OK   静的検査: hard block は明示 no-gen 限定 / _gen_edit 解除 / _bot_commit / tool_choice')
else:
    print('(未修正版のため静的検査はスキップ)')

print()
print('FAILS={}'.format(len(fails) + len(static)))
sys.exit(1 if (fails or static) else 0)
