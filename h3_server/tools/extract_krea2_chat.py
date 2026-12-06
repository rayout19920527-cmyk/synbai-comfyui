# -*- coding: utf-8 -*-
"""bridge_body.py から Krea2 の**会話エンジン**を切り出して h3_server/krea2_chat.py を作る。

extract_krea2_core.py（生成コア）と対になる道具。**一度だけ走らせる**（以後は手で保守）。

生成コアと違い、会話エンジンは依存が深く枝分かれする（会話 → 画像分析 → 市場リサーチ → 学習 → …）。
行番号を手で追うと必ず取りこぼすので、**AST で依存閉包を自動計算**する:

  1. 種 = 会話ブロック（`# ── learn / distill (Krea2 用) ──` 〜 `# ── user LoRA を Drive`）
  2. その中で未定義の名前を探し、bridge のトップレベル定義から引っ張る
  3. 引っ張ったものが更に必要とする名前も引っ張る（閉包になるまで繰り返す）
  4. krea2_core が持っているものは import で解決（二重に持たない）
  5. Discord そのもの（bot / discord.*）に到達したら**止めて落ちる**（気付かず混ぜない）

Discord の外し方（機械置換）:
  * `channel.send(...)` → `sink.send(...)`  … 48 箇所。出力先を差し替えるだけで本体は逐語のまま
  * 引数名 `channel` → `sink`
  * `_post_generation_pipeline(channel, ...)` → `_krea2_after_generate(sink, ...)`（krea2_review が提供）
  * `_krea2_notify_materialize(channel, ...)` → sink 版をここで定義

使い方:  python h3_server/tools/extract_krea2_chat.py  [--src C:/synbai/bridge_body.py]
"""
import argparse
import ast
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, '..', 'krea2_chat.py'))

STATS = []

# krea2_core が持っている名前は import で解決する（ここで再定義しない）
FROM_CORE = set()

# 自前で用意する（bridge のものは持ってこない）
SHIM = {
    'sink',                      # channel の置き換え（引数）
    '_post_generation_pipeline', # → krea2_review._krea2_after_generate
    '_krea2_notify_materialize', # → sink 版をこのファイルで定義
    '_krea2_resolve_ref_image',  # → krea2_core._krea2_stage_ref_image（引数で渡る）
    '_channel_label',            # チャンネル統合でラベルは無い
    '_refresh_status',           # Discord のステータスメッセージ編集。アプリには無い
    '_register_image', '_resolve_image', '_pending_images', '_selection_by_channel',
    '_get_pending_in_channel', '_get_selection', '_toggle_selection', '_clear_selection',
    '_bulk_save', '_save_approved', '_llm_select_matching',
    'OUTPUT_BASE', 'LOG_PATH', 'COMFY_DIR', 'COMFY_PORT',
    '_recent_image_by_channel', '_img_desc_cache', '_img_desc_cache_put',
    '_spawn_bg', '_iid_krea2',
    # 秘密情報は h3_server の作法（環境変数 → {H3_ROOT}/secrets.env）で読む。
    # bridge の _get_secret は required=True で **import 時に raise** するので持ってこない。
    '_secret', '_secret_probe', '_get_secret', 'IS_COLAB', 'ENABLE_CLAUDE_REFINE',
    'ANTHROPIC_API_KEY', 'OPENROUTER_API_KEY', 'XAI_API_KEY',
}

# 到達したら止める（Discord 本体。混ざったら設計がおかしい）
FORBIDDEN = {'bot', 'discord', 'tree', 'ImageActionView', 'ToggleButton', 'app_commands',
             'DISCORD_BOT_TOKEN', 'DISCORD_CHANNEL_IDS', 'DISCORD_GUILD_ID'}


HEADER = '''# -*- coding: utf-8 -*-
"""Krea2 の会話エンジン（Discord 非依存・手で保守する）。

出自: C:/synbai/bridge_body.py から tools/extract_krea2_chat.py で一度だけ切り出した。
**`chat_turn_krea2` の本体は bridge と逐語で同じ**（`channel.send` を `sink.send` に替えただけ）。
CLAUDE.md にこのコードへの「巻き戻すな」警告が大量にある（履歴 4 ターン上限・生成意図 3 層判定・
暴走ガード・艶語サニタイザ…すべて実機の事故から得た対策）ので、**書き直さないこと**。

出力先は ChatSink（bridge の Discord channel の置き換え）。実装は server 側が差す。
チャンネルは統合されたので channel_id は常に 0。
"""
from __future__ import annotations

import asyncio
import asyncio as _asyncio
import importlib.util as _ilu_c
import io
import json
import os
import os as _os_c
import random
import re
import shutil
import time
import traceback
from datetime import datetime as _datetime

from . import krea2_core as _K
from . import krea2_review as _R
from . import krea2_state as _S


class ChatSink:
    """会話の出力先。bridge では Discord の channel だった。

    サーバーは WebSocket へ流す実装を渡す。テストは溜めるだけの実装を渡す。
    send が失敗しても会話を止めない（bridge も channel.send の失敗で落ちない作りだった）。
    """

    async def send(self, text: str):
        raise NotImplementedError


class NullSink(ChatSink):
    """捨てる sink（バッチ生成など、人間が見ていない経路で使う）。"""

    async def send(self, text: str):
        return None


class ListSink(ChatSink):
    """溜める sink（テスト用）。"""

    def __init__(self):
        self.messages = []

    async def send(self, text: str):
        self.messages.append(str(text))


def _sync_from_core():
    """krea2_core の名前をこのモジュールにも束ねる。

    抽出したコードは `_get_effective_tuning` のように**素の名前**で生成コアを参照する。
    ★core 側で再束縛されるもの（_KREA2_AVAILABLE_CKPTS / _KREA2_MODEL など）があるので、
    会話ターンの頭で毎回取り直す（一度きりの from-import だと古い一覧を注入し続ける）。
    """
    g = globals()
    for n in dir(_K):
        if not n.startswith('__'):
            g[n] = getattr(_K, n)


_sync_from_core()

# ---- 設定 ---------------------------------------------------------------------------
OUTPUT_BASE = _K.output_dir
LOG_PATH = os.path.join(_K.LOCAL_DATA_DIR, 'krea2', 'chat.log')


def _secret(name, default=''):
    """環境変数 → {H3_ROOT}/secrets.env の順。**無くても raise しない**。

    bridge の _get_secret は required=True で import 時に落ちる作りだった（Colab の Secrets 前提）。
    サーバーは鍵が無くても起動して /health で足りないものを見せる方がよい。
    """
    v = os.environ.get(name)
    if v:
        return v.strip()
    path = os.environ.get('SECRETS_ENV_FILE') or os.path.join(_K._H3_ROOT, 'secrets.env')
    try:
        with open(path, encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith('#') or '=' not in line:
                    continue
                k, _, val = line.partition('=')
                if k.strip() == name:
                    return val.strip().strip('"').strip("'")
    except OSError:
        pass
    return default


IS_COLAB = False
ENABLE_CLAUDE_REFINE = True

# ---- 会話制御のフラグ（bridge cell1 の 91・93 行。**既定 OFF を必ず引き継ぐ**）-------------
# ★この 2 つは `globals().get('ENABLE_TOOL_GATING', True)` のように **文字列の中**で参照される。
#   AST の依存閉包は ast.Name しか追わないので拾えず、宣言を落とすと既定の True に化ける。
#   True になると 2026-08-17 にユーザー要望で潰した 2 つの事故が復活する:
#     ENABLE_TOOL_GATING=True   → 「おまかせで」等の非明示メッセージで generate をツールから外す
#                                  ＝何を言っても生成に到達しない
#     ENABLE_RUNAWAY_GUARD=True → 同一呼び出しの反復・総数超過で【ターンごと中断】
#                                  ＝設定を数回変えると画像が 1 枚も出ない
#   暴走への備えは per-call skip・hop 上限 5・/stop・生成バッチの連続失敗中断が別に効いている。
ENABLE_TOOL_GATING = False
ENABLE_RUNAWAY_GUARD = False
# bridge は bot セルで起動ごとの識別子を作り、二重起動の判別に使っていた。
# サーバーは 1 プロセスなので付けない（空文字＝何も付かない）。
_BOT_INSTANCE_ID = ''
ANTHROPIC_API_KEY = _secret('ANTHROPIC_API_KEY')
OPENROUTER_API_KEY = _secret('OPENROUTER_API_KEY')
XAI_API_KEY = _secret('XAI_API_KEY')


def missing_keys() -> list:
    """会話に必要な鍵のうち足りないもの（/health が見せる）。"""
    out = []
    if not (XAI_API_KEY or OPENROUTER_API_KEY):
        out.append('XAI_API_KEY か OPENROUTER_API_KEY（会話エンジン）')
    if not ANTHROPIC_API_KEY:
        out.append('ANTHROPIC_API_KEY（添付画像の構図分析・任意）')
    return out

# ---- 状態（krea2_state が持つ実体を共有する。dict は参照なので双方から見える）------------
_recent_image_by_channel = _S._recent_image_by_channel
_img_desc_cache = _S._img_desc_cache
_img_desc_cache_put = _S._img_desc_cache_put

# ---- 検品層（krea2_review）------------------------------------------------------------
_pending_images = _R._pending_images
_selection_by_channel = _R._selection_by_channel
_register_image = _R._register_image
_resolve_image = _R._resolve_image
_get_pending_in_channel = _R._get_pending_in_channel
_get_selection = _R._get_selection
_toggle_selection = _R._toggle_selection
_clear_selection = _R._clear_selection
_save_approved = _R._save_approved
_krea2_after_generate = _R._krea2_after_generate


async def _bulk_save(channel_id=0):
    """選択済みを approved へ（bridge は async だったので形を合わせる）。"""
    return _R._bulk_save(channel_id)


# ---- Discord にしか無かったものの置き換え ------------------------------------------------
def _channel_label(channel_id=0) -> str:
    """チャンネル統合でラベルは無い（保存は approved/{日付}/{variant}/ に固定）。"""
    return ''


async def _refresh_status(sink):
    """bridge は選択状況を 1 通のメッセージに集約して編集していた。アプリは画面が持つので何もしない。"""
    return None


def _spawn_bg(coro):
    """参照を保持したまま投げっぱなしにする（GC で消えないように）。"""
    t = asyncio.ensure_future(coro)
    _BG_TASKS.add(t)
    t.add_done_callback(_BG_TASKS.discard)
    return t


_BG_TASKS = set()


def _krea2_resolve_ref_image(channel_id=0):
    """img2img の構図参照（bridge の /pose 相当）。アプリが素材を渡すと state が持つ。"""
    return _S.get_ref_image(channel_id)


async def _krea2_notify_materialize(sink, ckpt_override=None):
    """モデルのローカル展開が要るときだけ 1 行出す（生成の直前に呼ぶ）。"""
    try:
        pend = _K._krea2_pending_materialize(ckpt_override)
        if pend:
            await sink.send('📦 モデルをローカル展開中…（初回のみ・数分かかります）: ' + ', '.join(pend))
    except Exception:
        pass


async def _llm_select_matching(channel_id, criteria):
    """未判定の画像から条件に合うものを LLM に選ばせて選択状態にする。

    bridge は Discord のメタ情報を渡していた。ここは prompt_meta を同じ粒度で渡す。
    """
    pend = _get_pending_in_channel(channel_id)
    if not pend:
        return []
    items = []
    for sid in pend[:120]:
        m = (_resolve_image(sid) or {}).get('prompt_meta') or {}
        items.append({'id': sid, 'variant': m.get('variant', ''),
                      'scene_type': m.get('scene_type', ''), 'seed': m.get('seed')})
    try:
        client, model, _key = _resolve_llm(channel_id)
        rsp = await asyncio.to_thread(lambda: client.chat.completions.create(
            model=model, max_tokens=1200, temperature=0.2,
            messages=[{'role': 'system',
                       'content': '画像のメタ情報の配列から、条件に合う id だけを JSON 配列で返す。説明は書かない。'},
                      {'role': 'user',
                       'content': f'条件: {criteria}\\n候補: {json.dumps(items, ensure_ascii=False)}'}]))
        txt = (rsp.choices[0].message.content or '').strip()
        m = re.search(r'\\[.*\\]', txt, re.S)
        picked = [x for x in (json.loads(m.group(0)) if m else []) if x in pend]
    except Exception as e:
        print(f'[krea2_chat] select_matching 失敗: {str(e)[:160]}')
        return []
    sel = _get_selection(channel_id)
    sel.update(picked)
    _S.mark_dirty()
    return picked


# ---- 以下、bridge から切り出した依存ブロック（ソース順）----------------------------------

'''


TAIL = '''

# ---- ここから下は移植で足したもの（bridge_body.py には無い）----------------------------

_LLM_DEAD = set()          # 鍵が失効している provider（'xai' 等）
_LLM_PROBED = set()
_resolve_llm_verbatim = _resolve_llm   # bridge 逐語版（テストが元コードと突合する）


def _llm_key_alive(provider, model) -> bool:
    """鍵が実際に通るか 1 回だけ確かめる（8 トークン）。結果は覚える。"""
    if provider in _LLM_PROBED:
        return provider not in _LLM_DEAD
    _LLM_PROBED.add(provider)
    try:
        _llm_client(provider).chat.completions.create(
            model=model, max_tokens=4, messages=[{'role': 'user', 'content': 'ok'}])
        return True
    except Exception as e:
        if _is_auth_error(e):
            _LLM_DEAD.add(provider)
            print(f'[krea2_chat] {provider} の API キーが通りません（会話は別エンジンに切り替えます）: '
                  f'{str(e)[:160]}')
            return False
        return True          # 一時的な障害は「死んでいる」と決めつけない


def _is_auth_error(exc) -> bool:
    """鍵そのものが駄目なエラーか（一時的な障害と区別する）。"""
    s = str(exc).lower()
    return any(w in s for w in ('incorrect api key', 'invalid api key', 'invalid_api_key',
                                'unauthorized', 'authentication', 'api key provided',
                                'error code: 401'))


def note_llm_failure(provider, exc):
    """ターン中に鍵が弾かれたら覚えておく（次のターンから別エンジンへ）。"""
    if _is_auth_error(exc):
        _LLM_DEAD.add(provider)
        _LLM_PROBED.add(provider)


def _resolve_llm(channel_id: int):
    """bridge 版に「鍵が**失効**しているときも落ちる」を足したもの。

    bridge の _resolve_llm は「XAI_API_KEY が空なら hermes」しか見ていない。
    実機で鍵が失効したとき（2026-09-18 に発生）、会話が毎ターン 400 で落ちて画像が 1 枚も出なくなる。
    空と失効を同じに扱い、生きている方へ寄せる。どちらも死んでいれば bridge どおりの挙動に戻す。
    """
    key = _model_key_by_channel.get(channel_id, _DEFAULT_LLM_KEY)
    if key == 'grok' and XAI_API_KEY and not _llm_key_alive('xai', _LLM_REGISTRY['grok']['model']):
        if OPENROUTER_API_KEY:
            key = 'hermes'
    if key == 'hermes' and OPENROUTER_API_KEY and not _llm_key_alive(
            'openrouter', _LLM_REGISTRY['hermes']['model']):
        if XAI_API_KEY and 'xai' not in _LLM_DEAD:
            key = 'grok'
    if key == 'grok' and not XAI_API_KEY:
        key = 'hermes'
    spec = _LLM_REGISTRY[key]
    return _llm_client(spec['provider']), spec['model'], key, spec['label']


def llm_status() -> dict:
    """/health 用。どのエンジンが使えるか。"""
    return {'default': _DEFAULT_LLM_KEY,
            'grok': ('dead' if 'xai' in _LLM_DEAD else ('ok' if XAI_API_KEY else 'no_key')),
            'hermes': ('dead' if 'openrouter' in _LLM_DEAD else
                       ('ok' if OPENROUTER_API_KEY else 'no_key')),
            'vision': bool(ANTHROPIC_API_KEY)}
'''


def repl_once(src, old, new, label):
    n = src.count(old)
    assert n == 1, f'[{label}] 置換対象が {n} 件（1 件でないと危険）: {old[:70]!r}'
    STATS.append('repl ' + label)
    return src.replace(old, new, 1)


def _defs_index(tree, src):
    """トップレベルの「名前 → ソース片」。Try/If の中で代入されるものも拾う。"""
    idx = {}

    def put(name, node):
        idx.setdefault(name, []).append(node)

    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            put(n.name, n)
        elif isinstance(n, ast.Assign):
            for t in n.targets:
                if isinstance(t, ast.Name):
                    put(t.id, n)
        elif isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name):
            put(n.target.id, n)
        elif isinstance(n, (ast.Try, ast.If, ast.For, ast.While, ast.With)):
            # ブロック全体を 1 単位として、その中で代入されるトップレベル名に紐づける
            for sub in ast.walk(n):
                if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Store):
                    put(sub.id, n)
                elif isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    put(sub.name, n)
    return idx


def _bound(node):
    """そのノードが定義する名前。"""
    out = set()
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        out.add(node.name)
    for sub in ast.walk(node):
        if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Store):
            out.add(sub.id)
        elif isinstance(sub, (ast.Import, ast.ImportFrom)):
            for a in sub.names:
                out.add((a.asname or a.name).split('.')[0])
        elif isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.add(sub.name)
        elif isinstance(sub, ast.arg):
            out.add(sub.arg)
        elif isinstance(sub, ast.ExceptHandler) and sub.name:
            out.add(sub.name)
        elif isinstance(sub, ast.Global):
            out.update(sub.names)
    return out


def _free(node):
    """そのノードが外から借りている名前（雑でよい。閉包計算の材料）。"""
    return {s.id for s in ast.walk(node) if isinstance(s, ast.Name) and isinstance(s.ctx, ast.Load)}


def main():
    import builtins
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', default='C:/synbai/bridge_body.py')
    a = ap.parse_args()

    sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))
    from h3_server import krea2_core as K
    FROM_CORE.update(n for n in dir(K) if not n.startswith('__'))

    raw = io.open(a.src, encoding='utf-8').read()
    lines = raw.splitlines(True)
    tree = ast.parse(raw)
    idx = _defs_index(tree, raw)

    # ---- 種: 会話ブロック -----------------------------------------------------------
    def find(prefix):
        hits = [i for i, l in enumerate(lines) if l.startswith(prefix)]
        assert len(hits) == 1, f'先頭一致が {len(hits)} 件: {prefix[:50]!r}'
        return hits[0]

    s0 = find('# ── learn / distill (Krea2 用) ──')
    s1 = find('# ── user LoRA を Drive(USER_LORA_DIR)')
    region = ''.join(lines[s0:s1])
    rtree = ast.parse(region)
    have = set()
    for n in rtree.body:
        have |= _bound(n)
    need = set()
    for n in rtree.body:
        need |= _free(n)

    bi = set(dir(builtins))
    picked = []          # (lineno, node) 追加順ではなくソース順に並べる
    picked_names = set()
    todo = sorted(need - have - bi - FROM_CORE - SHIM)
    rounds = 0
    unresolved = []
    while todo:
        rounds += 1
        assert rounds < 40, '閉包が収束しない'
        nxt = []
        for name in todo:
            if name in picked_names or name in bi or name in FROM_CORE or name in SHIM or name in have:
                continue
            if name in FORBIDDEN:
                raise SystemExit(f'✗ Discord 本体に到達した: {name}（設計を見直すこと）')
            nodes = idx.get(name)
            if not nodes:
                unresolved.append(name)
                continue
            node = nodes[-1]           # 同名が複数なら後勝ち（Python と同じ）
            key = (node.lineno, getattr(node, 'end_lineno', node.lineno))
            if key not in {(p[0], p[1]) for p in picked}:
                picked.append((node.lineno, getattr(node, 'end_lineno', node.lineno), node))
                picked_names |= _bound(node)
                nxt += sorted(_free(node))
        todo = sorted(set(nxt) - picked_names - bi - FROM_CORE - SHIM - have)

    picked.sort(key=lambda x: x[0])
    print(f'依存閉包: {len(picked)} ブロック / {rounds} 周')
    for lo, hi, node in picked:
        nm = getattr(node, 'name', None) or ','.join(sorted(_bound(node)))[:60]
        print(f'  {lo:>5}-{hi:<5} {nm}')
    if unresolved:
        print('\n解決できない名前（シム候補）:')
        for u in sorted(set(unresolved)):
            print('  ', u)

    body = []
    for lo, hi, _node in picked:
        body.append(''.join(lines[lo - 1:hi]) + '\n\n')
    src = HEADER + ''.join(body) + '\n\n' + region + TAIL

    # ---- Discord を外す（機械置換）-------------------------------------------------
    src = repl_once(src, "async def chat_turn_krea2(user_text, channel, channel_id, extra_system=''):",
                    "async def chat_turn_krea2(user_text, sink, channel_id=0, extra_system=''):",
                    'chat_turn_krea2 の引数')
    src = repl_once(src, "        await _chat_turn_krea2_locked(user_text, channel, channel_id, extra_system)",
                    "        await _chat_turn_krea2_locked(user_text, sink, channel_id, extra_system)",
                    'locked 呼び出し')
    src = repl_once(src, "async def _chat_turn_krea2_locked(user_text, channel, channel_id, extra_system=''):",
                    "async def _chat_turn_krea2_locked(user_text, sink, channel_id=0, extra_system=''):",
                    'locked の引数')
    src = repl_once(src, "await _krea2_notify_materialize(channel, _get_krea2_checkpoint(channel_id))",
                    "await _krea2_notify_materialize(sink, _get_krea2_checkpoint(channel_id))",
                    'notify_materialize')
    src = repl_once(src, "await _post_generation_pipeline(channel, channel_id, _results, 'krea2')",
                    "await _krea2_after_generate(sink, channel_id, _results)",
                    '生成後フック')
    src = repl_once(src, "await _refresh_status(channel)", "await _refresh_status(sink)",
                    'ステータス更新（アプリでは no-op）')
    n_send = src.count('channel.send(')
    assert n_send >= 40, f'channel.send が {n_send} 件（40 以上のはず）'
    src = src.replace('channel.send(', 'sink.send(')
    STATS.append(f'channel.send -> sink.send  {n_send} 件')

    # ---- 検証 ----------------------------------------------------------------------
    ast.parse(src)
    # 実コードだけを見る（説明文で channel.send に言及するのは可。何を置き換えたかを残すため）
    for bad in ('channel.send(', 'await channel', 'import discord', 'discord.ui', 'discord.Client',
                '@tree.command', 'bot.add_'):
        assert bad not in src, f'Discord が残っている: {bad}'

    # ★ globals().get('NAME') は **文字列の中**の参照なので依存閉包（ast.Name 追跡）では拾えない。
    #   実際に ENABLE_TOOL_GATING / ENABLE_RUNAWAY_GUARD を落として既定 True に化けさせた
    #   （2026-09-18）。同じ抜け方を繰り返さないよう、出力を自分で走査して検査する。
    import re as _re2
    _selfinit = {          # 自分で globals()[...] に書く / 既定値が妥当 → 宣言が無くてよい
        '_krea2_tc_seq', '_KREA2_LAST_FINISH_STATUS', '_KREA2_LAST_LORA_SKIPPED',
        '_KREA2_LAST_MATERIALIZE_FAIL', '_copy_with_progress', 'GROK_MODEL_VIDEO',
    }
    # _sync_from_core() が実行時に束ねる生成コアの名前も「宣言済み」とみなす
    _declared = set(FROM_CORE)
    _declared |= {n.name for n in ast.parse(src).body
                  if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
    for n in ast.parse(src).body:
        for sub in ast.walk(n):
            if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Store):
                _declared.add(sub.id)
    _hidden = sorted({m for m in _re2.findall(r"globals\(\)\.get\(\s*'([A-Za-z_]\w*)'", src)
                      if m not in _declared and m not in _selfinit})
    assert not _hidden, (
        'globals().get で参照しているのに宣言が無い（既定値に化ける）: ' + ', '.join(_hidden)
        + ' … HEADER で宣言するか、意図的なら _selfinit に理由つきで足すこと')
    for must in ('_CHAT_SYSTEM_KREA2', '_KREA2_TOOL_XML', '_KREA2_FEWSHOT', '_prune_history_krea2',
                 '_to_native_messages_krea2', '_strip_thinking_krea2', '_scene_pool_peek',
                 '_scene_pool_commit', '_krea2_build_openai_tools', '_abort_requested_krea2',
                 'def chat_turn_krea2('):
        assert must in src, f'抽出漏れ: {must}'

    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(src)
    print(f'\n書き出し: {OUT}  ({len(src.splitlines())} 行)')
    for s_ in STATS:
        print('  -', s_)
    return 0


if __name__ == '__main__':
    sys.exit(main())
