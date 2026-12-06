# -*- coding: utf-8 -*-
"""移植先（h3_server/krea2_*.py）のソースを、旧テストが期待する「ノートのセル」の形で配る。

背景:
  Krea2 の生成・会話は Discord bot（synbai_discord_bridge_unified.ipynb / local/bridge_body.py）から
  h3_server/ へ **逐語で** 切り出された（t_krea2_core.py / t_krea2_chat.py が AST で突合して証明済み）。
  旧スイートは「ipynb の cell5 を切り出して exec する」形で書かれていたので、
  ここが cell5 の代わりを返せば、検査の中身を 1 件も変えずに移植先へ向け直せる。

対応:
  ノートの Krea2 エンジンは 1 セル（cell5）に WF ビルダも会話エンジンも入っていた。
  移植先ではそれが krea2_core.py（生成）と krea2_chat.py（会話）に割れているだけなので、
  **2 ファイルを連結したものを cell5 の等価物**として扱う（top-level 名の衝突はゼロ＝連結しても壊れない）。

使い方:
    from _h3src import CELLS, ALL, K_CELL, load_cells
    #   CELLS   … 「code セル」相当のリスト（core / chat / review / state）
    #   ALL     … 全部を連結した文字列（静的な文字列検査用）
    #   K_CELL  … 旧 cell5 の等価物（core + chat）
    #   load_cells(path) … .ipynb ならノートのセル、それ以外（h3_server 指定 / None）はモジュール
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
H3 = os.path.join(ROOT, 'h3_server')

CORE_PATH = os.path.join(H3, 'krea2_core.py')
CHAT_PATH = os.path.join(H3, 'krea2_chat.py')
REVIEW_PATH = os.path.join(H3, 'krea2_review.py')
STATE_PATH = os.path.join(H3, 'krea2_state.py')
API_PATH = os.path.join(H3, 'krea2_api.py')


def _read(p):
    with open(p, encoding='utf-8') as f:
        return f.read()


CORE_SRC = _read(CORE_PATH)
CHAT_SRC = _read(CHAT_PATH)
REVIEW_SRC = _read(REVIEW_PATH)
STATE_SRC = _read(STATE_PATH)
API_SRC = _read(API_PATH) if os.path.exists(API_PATH) else ''

# Krea2 エンジンの外側（ComfyUI の起動・watchdog / HTTP サーバ）。
# ALL には**入れない**（「〜が残っていない」型の否定検査を巻き込まないため）。必要な suite が個別に import する。
H3CORE_SRC = _read(os.path.join(H3, 'h3_core.py')) if os.path.exists(os.path.join(H3, 'h3_core.py')) else ''
SERVER_SRC = _read(os.path.join(H3, 'server.py')) if os.path.exists(os.path.join(H3, 'server.py')) else ''

# 旧 cell5（Krea2 エンジン）の等価物。`_build_krea2_wf` と `generate_krea2_discord` の両方を含み、
# かつ `_KREA2_TOOL_XML` / `_SCENE_POOL_SEED` / `_idol_inject` も同じ塊で引ける必要がある。
K_CELL = CORE_SRC + '\n\n' + CHAT_SRC

CELLS = [K_CELL, REVIEW_SRC, STATE_SRC, API_SRC]
ALL = '\n'.join(CELLS)


def load_cells(path=None):
    """旧テストの load_cells 互換。.ipynb ならノートの code セル、それ以外は移植先モジュール。"""
    if path and str(path).endswith('.ipynb'):
        nb = json.load(open(path, encoding='utf-8-sig'))
        return [''.join(c['source']) for c in nb['cells'] if c['cell_type'] == 'code']
    return list(CELLS)
