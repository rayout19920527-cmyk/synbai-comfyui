# -*- coding: utf-8 -*-
"""system prompt の予算テスト（再発防止の本体）。

なぜ要るか:
  grok-4.3 のツール呼び出しは「system の長さ × 会話履歴のメッセージ件数」で壊れる。
  実測（実機と同じ system・tool_choice 強制・grok-4.3）:
      system 28,961 字 × 履歴 12 件 → 0/4（呼ばない）
      system 28,961 字 × 履歴  8 件 → 3/3
      system 18,379 字 × 履歴 12 件 → 1/3
  2026-08-31 と 2026-09-06 の 2 回、「生成キューが入らない」が再発したが、
  どちらも **system が先に育ち、壊れてから履歴上限を削る**という後追いだった。
  17 スイートを全部調べても、長さを見ているアサーションは 1 件も無かった。

  このテストは「system を伸ばしたら履歴上限の見直しを強制する」ための砦。
  赤くなったら、次のどちらかを選ぶこと（黙って上限だけ上げない）:
      (1) system か few-shot を削る
      (2) 履歴上限（_prune_history_krea2 の max_turns と保存側 trim）を下げ、
          実機で「おまかせで5枚」を 3 回投げて 3 回ともキューに入ることを確かめ、
          この表（_BUDGET）を実測値で更新する

【2026-09-18】Krea2 は Discord bot（local/bridge_body.py）から h3_server/ へ **逐語で** 切り出された。
  Discord 資産は削除されるのでソースの取得先を向け直した。測る対象の所在:
      _CHAT_SYSTEM_KREA2 / _KREA2_TOOL_XML / _prune_history_krea2 / _st_h['syslen']
          … h3_server/krea2_chat.py
      保存側の履歴 trim（旧 _k2_pairsafe_trim）
          … h3_server/krea2_state.py の _trim_history（`list(hist or [])[-8:]`）
  → B4（ランタイムと保存側の件数が揃っている）は検査の意味をそのままに、
     読み取り先の正規表現だけを krea2_state.py の形に合わせた。
  _BUDGET / _REQUIRED_TURNS の数値は移植では変えない（緑にするために上げない）。

使い方: プロジェクトルートで  python -X utf8 _tests/t_budget.py
"""
import ast
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BB = os.path.join(ROOT, 'h3_server', 'krea2_chat.py')       # system / few-shot / ランタイム trim
ST = os.path.join(ROOT, 'h3_server', 'krea2_state.py')      # 保存側 trim

FAILS = []


def ck(label, ok, detail=''):
    print(('OK   ' if ok else 'FAIL ') + label + (('  ' + detail) if detail else ''))
    if not ok:
        FAILS.append(label.split()[0])


if not os.path.exists(BB):
    print('SKIP: h3_server/krea2_chat.py が無い')
    sys.exit(0)

SRC = io.open(BB, encoding='utf-8').read()
SRC_STATE = io.open(ST, encoding='utf-8').read() if os.path.exists(ST) else ''
TREE = ast.parse(SRC)


# モジュール直下の文字列定数を順に評価して名前空間を作る。
#   ★他の定数を連結して組んでいる場合（A = B + '...'）に 0 字と誤測しないため、
#     既に評価できた名前も参照できるようにする（誤測すると予算テストが無意味になる）。
_NS = {'chr': chr}
for _n in TREE.body:
    if (isinstance(_n, ast.Assign) and len(_n.targets) == 1
            and isinstance(_n.targets[0], ast.Name)):
        try:
            _v = eval(compile(ast.Expression(_n.value), '<c>', 'eval'), {}, dict(_NS))
        except Exception:
            continue
        if isinstance(_v, str):
            _NS[_n.targets[0].id] = _v


def const(name):
    return _NS.get(name)


SYS = const('_CHAT_SYSTEM_KREA2') or ''
XML = const('_KREA2_TOOL_XML') or ''
# few-shot は実行時に _KREA2_TOOL_XML の 'Example (' 以降を切り出して使う（grok の native FC 経路）
_i = XML.find('Example (')
FEW = XML[_i:] if _i >= 0 else ''

STATIC = len(SYS) + len(FEW)

# 履歴上限を実コードから読む（ここがズレたら意味が無い）
_m = re.search(r'def _prune_history_krea2\(hist, max_turns=(\d+)\)', SRC)
MAX_TURNS = int(_m.group(1)) if _m else -1
# 保存側 trim は krea2_state.py の _trim_history（`h = list(hist or [])[-8:]`）へ移った。
#   旧 bridge の `_t = _h[-N:] if len(_h) > N else list(_h)` とは字句が違うだけで役割は同じ
#   （docstring にも「ランタイム側（_prune_history_krea2）と件数を必ず揃える」と明記されている）。
_m2 = re.search(r'def _trim_history\(hist\):.*?list\(hist or \[\]\)\[-(\d+):\]', SRC_STATE, re.S)
SAVE_N = int(_m2.group(1)) if _m2 else -1

# ── 予算表（実測に基づく。更新するときは必ず実機で確かめてから）──────────
#   static = _CHAT_SYSTEM_KREA2 + few-shot（開発者が編集する静的な分）
#   実行時はこれに _tune_inject / _learn_inject / _ckpt_inject が
#   足されて 34,019 字になる（2026-09-06 実測。chat.log の syslen と一致）。
_BUDGET = 29_500      # static の上限。2026-09-06 実測 29,074 に約 400 字の余裕
_REQUIRED_TURNS = 4   # その static で安全と実測できている履歴ターン数（= 8 メッセージ）

print('  実測: _CHAT_SYSTEM_KREA2 = %d 字 / few-shot = %d 字 / static 合計 = %d 字'
      % (len(SYS), len(FEW), STATIC))
print('  履歴: _prune_history_krea2 max_turns=%d（%d メッセージ）/ 保存側 trim=%d 件'
      % (MAX_TURNS, MAX_TURNS * 2, SAVE_N))
print()

ck('B1 system と few-shot を取り出せる', bool(SYS) and bool(FEW))
ck('B2 static 合計が予算内',
   STATIC <= _BUDGET,
   '(%d / 上限 %d)%s' % (STATIC, _BUDGET,
                        '' if STATIC <= _BUDGET
                        else ' ← system を削るか、履歴上限を下げて実機で確かめてから _BUDGET を更新する'))
ck('B3 履歴上限が予算表と一致している',
   MAX_TURNS == _REQUIRED_TURNS,
   '(max_turns=%d / 表は %d)' % (MAX_TURNS, _REQUIRED_TURNS))
ck('B4 ランタイムと保存側の履歴件数が揃っている',
   MAX_TURNS * 2 == SAVE_N,
   '(%d vs %d)' % (MAX_TURNS * 2, SAVE_N))
ck('B5 few-shot は Example 以降だけを渡している（tools 定義は含めない）',
   'Example (' in FEW and '<tools>' not in FEW)
ck('B6 syslen をログに残している（伸びたことを実機でも追える）',
   "_st_h['syslen']" in SRC)

print()
if FAILS:
    print('FAILS=%d: %s' % (len(FAILS), ', '.join(FAILS)))
    sys.exit(1)
print('t_budget: ALL PASS')
