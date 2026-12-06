# -*- coding: utf-8 -*-
"""初期 Colab / RunPod 時代の挙動に戻すフラグを base cell1 に追加（2026-08-17 Part B-1）。

背景: 2026-08-15〜17 に入れた**会話制御レイヤー**（tool gating / ターン中断ガード）が
「おまかせで生成できない」「設定を繰り返すと画像が出ない」という体感悪化の原因だった。
ファイルは巻き戻さず（08-15 スナップショットは dir 丸ごと symlink 状態＝900 秒事故の側）、
**原因だけをフラグで無効化**して元の挙動に戻す。

既定は両方 False（＝初期 Colab / RunPod 時代の挙動）。True に戻せば従来動作。
"""
import ast
import json

P = 'synbai_discord_bridge.ipynb'
nb = json.load(open(P, encoding='utf-8-sig'))


def cell_join(i):
    return ''.join(nb['cells'][i]['source'])


def repl(i, old, new, tag):
    s = cell_join(i)
    n = s.count(old)
    assert n == 1, f'[{tag}] cell{i}: 期待1件だが{n}件: {old[:70]!r}'
    nb['cells'][i]['source'] = s.replace(old, new).splitlines(keepends=True)
    print(f'  OK [{tag}]')


ANCHOR = "ENABLE_COMFY_WATCHDOG = True"
_s1 = cell_join(1)
assert _s1.count(ANCHOR) == 1, f'アンカーが {_s1.count(ANCHOR)} 件'
_line = [l for l in _s1.split('\n') if l.startswith(ANCHOR)][0]

NEW_FLAGS = _line + """
# ── 会話制御レイヤーの ON/OFF（2026-08-17 Part B。既定は初期 Colab / RunPod 時代の挙動）──
#   どちらも「2026-08-15〜17 に追加した制御」を切るためのスイッチ。True に戻せば従来動作。
#   切っても残る安全網: 1 応答 4 件上限（generate 優先残置）/ 1 ターン 1 生成の per-call skip /
#   hop 上限 5（＝1 ターン最大 20 呼び出しで必ず終わる）/ /stop / 生成バッチの連続失敗中断 / watchdog。
#   元の暴走事故の根本原因（set_tuning が戻り値を捨てて成功と嘘を返す）は 2026-08-17 Phase 2 で塞いだため、
#   ここを切っても「無効キーを別名で無限リトライ」は起きない。
ENABLE_TOOL_GATING   = False  # True: 非明示メッセージでは generate をツール一覧から外す
                              # False: 常に generate を載せる（「おまかせで」等でも生成に到達する）
ENABLE_RUNAWAY_GUARD = False  # True: 同一呼び出しの反復・総数超過で【ターンごと中断】する
                              # False: 中断しない（警告のみ。設定を繰り返しても生成まで進める）"""

repl(1, _line, NEW_FLAGS, 'B-1 フラグ 2 つ')


def _strip_magics(src):
    out = []
    for line in src.split('\n'):
        st = line.lstrip()
        out.append(line[:len(line) - len(st)] + 'pass' if (st.startswith('!') or st.startswith('%')) else line)
    return '\n'.join(out)


for i, c in enumerate(nb['cells']):
    if c['cell_type'] == 'code':
        try:
            compile(_strip_magics(cell_join(i)), f'<cell{i}>', 'exec', ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
        except SyntaxError as e:
            raise SystemExit(f'compile FAIL cell{i}: {e}')

# 起動レポートに現在値を出す（フラグの存在をユーザーが気づけるように）
_s1 = cell_join(1)
assert 'ENABLE_TOOL_GATING' in _s1 and 'ENABLE_RUNAWAY_GUARD' in _s1

json.dump(nb, open(P, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('WROTE', P)
