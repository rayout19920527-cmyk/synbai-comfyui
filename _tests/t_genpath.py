# -*- coding: utf-8 -*-
"""Krea2 の生成ディスパッチを実際に走らせて検証する（動的テスト）。

なぜ要るか:
  2026-09-06 の点検で分かったこと — chat_turn_krea2 / generate_krea2 の
  ディスパッチ / _submit_workflow_krea2 を **実行している**テストは 1 本も無かった。
  「LLM に何を渡すか」「返ってきたものをどう捌くか」がテストの空白地帯で、
  生成スロットの返却（_gen_calls）や中断（_fatal_abort）の会計は
  一度も自動検証されないまま何度も書き換えられている。

やり方は t_honesty と同じ:
  生成物から `generate_krea2` のブロックだけを切り出し、依存をスタブにして exec する。

【2026-09-18】Krea2 の会話エンジンは Discord bot（local/bridge_body.py）から
  h3_server/krea2_chat.py へ **逐語で** 切り出された。Discord 資産は削除されるので
  ソースの取得先をそこへ向けた。ブロック内の差分は下の 2 点だけで、どちらも純粋な改名:
      channel.send(...)                                   → sink.send(...)
      _post_generation_pipeline(channel, channel_id, ..)  → _krea2_after_generate(sink, channel_id, ..)
  （`local/bridge_body.py` と h3_server の当該ブロックを差分して確認済み＝他の差異はゼロ）
  検査の中身（ck の 1 件 1 件）は 1 つも変えていない＝スタブの名前を合わせただけ。

使い方: プロジェクトルートで  python -X utf8 _tests/t_genpath.py
"""
import asyncio
import io
import os
import re
import sys
import textwrap
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BB = os.path.join(ROOT, 'h3_server', 'krea2_chat.py')

FAILS = []


def ck(name, cond, extra=''):
    print(('  OK   ' if cond else '  FAIL ') + name + (('   ' + str(extra)) if (extra and not cond) else ''))
    if not cond:
        FAILS.append(name.split()[0])


if not os.path.exists(BB):
    print('SKIP: h3_server/krea2_chat.py が無い')
    sys.exit(0)

SRC = io.open(BB, encoding='utf-8').read()

START = "                    if _name == 'generate_krea2' and _gen_calls < 1:"
END = "                    elif _name == 'ask_clarification':"
assert SRC.count(START) == 1 and SRC.count(END) == 1
BLOCK = textwrap.dedent(SRC[SRC.index(START):SRC.index(END, SRC.index(START))])

# 2 件目の generate を捨てる分岐（別ブランチ）
START2 = "                    elif _name == 'generate_krea2':"
END2 = "                    else:"
_i2 = SRC.index(START2)
BLOCK2 = textwrap.dedent(SRC[_i2:SRC.index(END2, _i2)]).replace('elif ', 'if ', 1)


class Chan:
    """Discord チャンネルの代わりに h3_server が使う送信先（sink）のスタブ。"""

    def __init__(self):
        self.sent = []

    async def send(self, m, **kw):
        self.sent.append(str(m))
        return None


def run_block(block, g, aug=('_gen_calls', '_scene_pick_pending')):
    """ブロックを async 関数に包んで実行する。
    _gen_calls は「読んでから += する」ので global 宣言しないと UnboundLocalError になる。"""
    # 元は for _ci, _call in enumerate(parsed_calls): の中なので continue が入っている。
    #   ダミーのループで包まないと SyntaxError になる。
    code = ('async def _t():\n'
            + ('    global ' + ', '.join(aug) + '\n' if aug else '')
            + '    for _once in (0,):\n'
            + textwrap.indent(block, '        ')
            + '\n    return None\n')
    exec(code, g)
    asyncio.run(g['_t']())
    return g


def base_globals(chan, gen_impl, args, stats=None):
    """38 個の外部依存をスタブで埋める。生成本体だけ差し替えて挙動を見る。"""
    return {
        # 実物をそのまま使うもの
        'asyncio': asyncio, 'os': os, 're': re, 'time': time, 'traceback': traceback,
        'requests': type('R', (), {'exceptions': type('E', (), {
            'Timeout': TimeoutError, 'ConnectionError': ConnectionError})})(),
        # ターンの状態
        '_name': 'generate_krea2', '_args': args, '_gen_calls': 0, '_tc_id': 'tc_1',
        'sink': chan, 'channel_id': 111, 'hist': [],
        'user_text': 'おまかせで', 'visible_text': '',
        '_chat_stats_by_ch': (stats if stats is not None else {}),
        '_last_gen_at_by_channel': {},
        # 生成本体（ここだけ差し替える）
        'generate_krea2_discord': gen_impl,
        '_krea2_after_generate': _noop_async,
        # 以下はこのテストの関心外なので無害なスタブ
        '_LORA_DIR_LOCAL': '/x/loras',
        '_abort_requested_krea2': lambda cid: False,
        '_cancel_think_k2': lambda *a, **k: None,
        '_get_effective_tuning': lambda cid: {},
        '_get_krea2_checkpoint': lambda cid: '',
        '_iid_krea2': lambda: '',
        '_krea2_channel_loras': lambda cid: [],
        '_krea2_is_act_scene': lambda *a, **k: False,
        '_krea2_norm_prompt': lambda p: (str(p).strip() if isinstance(p, str) else ''),
        '_krea2_norm_prompt_pool': _norm_pool,
        '_krea2_notify_materialize': _noop_async,
        '_krea2_resolve_face_trigger': lambda *a, **k: '',
        '_krea2_resolve_ref_image': lambda cid: None,
        '_krea2_user_wants_gloss': lambda t: False,
        '_safe_int': _safe_int,
        '_scene_pick_char': 'default', '_scene_pick_pending': [],
        '_scene_pool_commit': lambda *a, **k: None,
        'add_good_example_krea2': lambda *a, **k: None,
        '_pe': None, '_gen_err': None,
    }


async def _noop_async(*a, **k):
    return ''


def _norm_pool(v):
    if isinstance(v, str):
        return [v] if v.strip() else []
    if isinstance(v, (list, tuple)):
        return [str(x).strip() for x in v if str(x).strip()]
    return []


def _safe_int(v, d=0):
    try:
        return int(float(v))
    except Exception:
        return d


print('[G] Krea2 生成ディスパッチ（実行して検証）')

# ── G1: 正常系。count 枚ぶん生成が呼ばれ、生成スロットを 1 消費する ──────────
calls = []


def gen_ok(prompt, **kw):
    calls.append((prompt, kw.get('width'), kw.get('height')))
    return {'files': ['/x/a.png'], 'seed': 1, 'variant': 'krea2'}


ch = Chan()
g = run_block(BLOCK, base_globals(ch, gen_ok, {'prompt': '白いワンピース', 'count': 3}))
ck('G1 count ぶん生成が呼ばれる', len(calls) == 3, len(calls))
ck('G2 生成スロットを 1 消費する', g['_gen_calls'] == 1, g['_gen_calls'])
# 2026-09-23: SNS フィードは縦 4:5 が上限（2:3 は X / Instagram で上下が切れる）。
ck('G3 サイズ未指定なら既定 1024x1280（4:5）に矯正する',
   bool(calls) and calls[0][1] == 1024 and calls[0][2] == 1280,
   calls[0][1:] if calls else None)

# ── G4: prompt も prompt_pool も無い → 生成せず、スロットも消費しない ─────────
calls.clear()
ch = Chan()
g = run_block(BLOCK, base_globals(ch, gen_ok, {'count': 3}))
ck('G4 引数が無ければ生成しない', len(calls) == 0, len(calls))
ck('G5 引数が無ければスロットを消費しない（同一ターンで直せる）', g['_gen_calls'] == 0, g['_gen_calls'])
ck('G6 引数が無いことをユーザーに伝える', any('⚠' in s or '❌' in s for s in ch.sent), ch.sent[:2])

# ── G7: 回復可能な全滅（1 枚だけ失敗）→ スロットを返す ──────────────────────
def gen_fail(prompt, **kw):
    raise RuntimeError('Krea2: ノードが見つかりません')


ch = Chan()
stats = {111: {}}
g = run_block(BLOCK, base_globals(ch, gen_fail, {'prompt': 'x', 'count': 1}, stats))
ck('G7 回復可能な全滅ではスロットを返す', g['_gen_calls'] == 0, g['_gen_calls'])
ck('G8 失敗を chat.log 用の統計に残す（Phase 1-c）',
   stats[111].get('gen_fail') == 1 and 'RuntimeError' in str(stats[111].get('gen_err', '')),
   stats[111])

# ── G9: 連続失敗で中断 → スロットは返さない（同じ原因で無限リトライしない）────
ch = Chan()
stats = {111: {}}
g = run_block(BLOCK, base_globals(ch, gen_fail, {'prompt': 'x', 'count': 5}, stats))
ck('G9 2 連続失敗でバッチを中断する', len(ch.sent) > 0 and any('中断' in s for s in ch.sent), ch.sent[-1:])
ck('G10 中断時はスロットを返さない', g['_gen_calls'] == 1, g['_gen_calls'])
ck('G11 中断理由を統計に残す', stats[111].get('abort') == 'failstreak', stats[111])

# ── G12: 一過性エラー（タイムアウト）は恒久失敗として数えない ─────────────────
def gen_timeout(prompt, **kw):
    raise TimeoutError('Krea2 タイムアウト')


ch = Chan()
stats = {111: {}}
g = run_block(BLOCK, base_globals(ch, gen_timeout, {'prompt': 'x', 'count': 3}, stats))
ck('G12 一過性エラーは failstreak で中断しない',
   stats[111].get('abort') != 'failstreak', stats[111].get('abort'))

# ── G13: 2 件目以降の generate は捨てるが、必ず理由を残す ────────────────────
ch = Chan()
g2 = base_globals(ch, gen_ok, {'prompt': 'y', 'count': 1})
g2['_gen_calls'] = 1                      # 既に 1 回生成済み
g2['_name'] = 'generate_krea2'
run_block(BLOCK2, g2, aug=())
_msgs = [m for m in g2['hist'] if isinstance(m, dict)]
ck('G13 2 件目の generate は skip の理由を履歴に残す',
   any('skip' in str(m.get('content', '')) for m in _msgs), _msgs[:1])

print()
if FAILS:
    print('FAILS=%d: %s' % (len(FAILS), ', '.join(FAILS)))
    sys.exit(1)
print('t_genpath: ALL PASS')
