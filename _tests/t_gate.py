# -*- coding: utf-8 -*-
"""_explicit_gen（tool gating の可否）を生成物 ipynb から実抽出して実発話で検証する。

赤いテスト先行: 修正前は F1/F2/F3 が FAIL し、修正後に全て OK になることを確認する。

ソース: h3_server/krea2_chat.py（Discord bot から逐語で切り出した移植先）。
  旧版は synbai_discord_bridge_unified.ipynb の Krea2 セルから同じマーカーで切り出していた。
  切り出される判定ブロックは移植前後で byte 一致（9,362 文字）なので、検査は 1 件も変えていない。
"""
import os, re, sys, time, textwrap

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _h3src import CHAT_SRC

# 同名変数が z_image 側にもあったので、旧版は両方を含む単一セルを選んでいた。
# 移植先では Krea2 の会話エンジンが krea2_chat.py に単独で入っている。
src = CHAT_SRC
assert '_gen_kw_strong = [' in src and '_explicit_gen = _gen_strong or _gen_edit' in src, \
    'Krea2 の判定ブロックが見つかりません'

_i = src.index('_gen_kw_strong = [')
_i = src.rfind('\n', 0, _i) + 1          # 行頭から取る
_j = src.index('_explicit_gen = _gen_strong or _gen_edit')
_j = src.index('\n', _j)
BLOCK = textwrap.dedent(src[_i:_j])
assert not BLOCK.startswith(' '), 'dedent 失敗'


def evaluate(user_text, recent=True):
    """抽出したブロックを、依存を差し替えて実行する。"""
    g = {
        're': re,
        'user_text': user_text,
        'channel_id': 1,
        'hist': [],
        # _has_recent_gen が参照する globals() を差し替える
        'globals': lambda: {'_last_gen_at_by_channel': ({1: time.time()} if recent else {})},
    }
    exec(BLOCK, g)
    return {'strong': g['_gen_strong'], 'edit': g['_gen_edit'], 'explicit': g['_explicit_gen']}


# (発話, 直近生成あり?, 期待 explicit, 期待 strong(None=問わない), ラベル)
CASES = [
    ('おまかせで',               True,  True,  None,  'F1 おまかせ'),
    ('なんかエロいのちょうだい', True,  True,  None,  'F1 ちょうだい'),
    ('見せて',                   True,  True,  None,  'F1 見せて'),
    ('水着でお願い',             True,  True,  None,  'F1 お願い'),
    ('いろいろ',                 True,  True,  None,  'F1 いろいろ'),
    ('一つ聞きたいんだけど',     True,  False, False, 'F2 一つ聞きたい'),
    ('3人で話そう',              True,  False, False, 'F2 3人'),
    ('元気出して',               True,  False, False, 'F2 元気出して'),
    ('それ思い出して',           True,  False, False, 'F2 思い出して'),
    ('2点ほど確認したい',        True,  False, False, 'F2 2点確認'),
    ('もっと可愛くして',         True,  True,  None,  'F3 可愛く'),
    ('もっとエッチにして',       True,  True,  None,  'F3 エッチ'),
    ('5枚生成して',              True,  True,  True,  '正常 明示生成'),
    ('20枚おまかせで',           True,  True,  True,  '正常 数量+おまかせ'),
    ('背景を海辺にして',         True,  True,  None,  '正常 修正指示'),
    ('画像出して',               True,  True,  True,  '正常 画像出して'),
    ('静かにして',               True,  False, None,  '誤爆防止 静かにして'),
    ('参考にして',               True,  False, None,  '誤爆防止 参考にして'),
    ('ありがとう',               True,  False, None,  '雑談'),
    ('おまかせで',               False, True,  None,  'F1 おまかせ(直近生成なし)'),
    ('もっと可愛くして',         False, False, None,  '修正語は直近生成なしでは無効'),
]

FAILS = []
print(f'{"判定":4} {"exp":6}{"got":6} ケース')
for text, recent, exp, exp_strong, label in CASES:
    r = evaluate(text, recent)
    ok = (r['explicit'] == exp) and (exp_strong is None or r['strong'] == exp_strong)
    mark = 'OK  ' if ok else 'FAIL'
    extra = '' if ok else f'   [strong={r["strong"]} edit={r["edit"]}]'
    print(f'{mark} {str(exp):6}{str(r["explicit"]):6} {label} 「{text}」{extra}')
    if not ok:
        FAILS.append(label)

print(f'\nFAILS = {len(FAILS)}  {FAILS}')

# -- R*: nudge の発火条件（_gen_retry）--------------------------------
#   2026-09-06: _gen_soft / _gen_long が _gen_retry に入っておらず、
#   「おまかせで5枚」「見せて」は本文だけ返ったら 0 枚で終わっていた（実測 hops>=3 は 7/7 生成ゼロ）。
#   ソースから式を取り出して真理値表で確かめる（コメントと実装の乖離を二度と作らない）。
#   ソースは移植先 h3_server/krea2_chat.py（旧版は local/bridge_body.py から同じ正規表現で取り出していた。
#   _gen_retry / _force_gen_tool の最初のマッチは移植前後で同一文字列であることを確認済み）。
import re as _re
_BBSRC = CHAT_SRC
_m = _re.search(r'^\s*_gen_retry = (.+)$', _BBSRC, _re.M)
_RETRY = _m.group(1).strip() if _m else ''

def _retry(strong=False, edit=False, soft=False, long=False, commit=False, hop=0):
    return bool(eval(_RETRY, {}, {'_gen_strong': strong, '_gen_edit': edit, '_gen_soft': soft,
                                  '_gen_long': long, '_bot_commit': commit, '_hop': hop}))

# _force_gen_tool は「初期化(= False)」と「本代入」の 2 種類が在る。search で最初の 1 件だけ見ると
# 必ず 'False' を掴んで R9 が自明に真になり、検査が空振りする（移植前からの空振り。2026-09-18 に是正）。
# 全ての代入式を集めて、どれにも _gen_soft / _gen_long が入っていないことを見る＝検査の意図どおり。
_FORCE_ALL = [m.strip() for m in _re.findall(r'^\s*_force_gen_tool = (.+)$', _BBSRC, _re.M)]
_FORCE = ' | '.join(_FORCE_ALL)

_R = [('R1 式を取り出せる', bool(_RETRY))]
if _RETRY:
    _R += [
        ('R2 soft のみ hop0 で nudge する',     _retry(soft=True, hop=0) is True),
        ('R3 soft は hop1 では nudge しない',   _retry(soft=True, hop=1) is False),
        ('R4 long のみ hop0 で nudge する',     _retry(long=True, hop=0) is True),
        ('R5 strong は hop1 でも nudge する',   _retry(strong=True, hop=1) is True),
        ('R6 strong は hop2 では nudge しない', _retry(strong=True, hop=2) is False),
        ('R7 edit も hop0 で nudge する',       _retry(edit=True, hop=0) is True),
        ('R8 どれも立たなければ nudge しない',   _retry(hop=0) is False),
    ]
_R += [('R9 forced tool_choice には soft/long を載せない',
        bool(_FORCE) and any('False' not in f for f in _FORCE_ALL)   # 本代入を確かに捕まえていること
        and '_gen_soft' not in _FORCE and '_gen_long' not in _FORCE)]
print()
for _label, _ok in _R:
    print(('OK   ' if _ok else 'FAIL ') + _label)
    if not _ok:
        FAILS.append(_label.split()[0])
print('R: FAILS = %d' % len([x for x in FAILS if x.startswith('R')]))

sys.exit(1 if FAILS else 0)
