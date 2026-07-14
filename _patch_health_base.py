# -*- coding: utf-8 -*-
"""
_patch_health_base.py

base ノート `synbai_discord_bridge.ipynb`（真実のソース）へ「死活監視・外形監視 + /status」を追加するパッチ。
Phase 0 信頼#B。落ちても気づけない問題を最小コストで潰す。

追加:
  1. cell1: `HEARTBEAT_URL`（外形監視 dead-man's switch の ping URL・例 healthchecks.io）と
           `DISCORD_OPS_CHANNEL_ID`（ops 通知先・未設定なら DISCORD_CHANNEL_IDS 先頭）を optional secret で読む。
  2. cell7: `_comfy_alive()`（`_get_queue_count()>=0` の薄いラッパ）/ `_ops_notify(text)` / `_heartbeat_loop()`（60秒毎 outbound ping）
           / `/status` スラッシュ（ComfyUI/キュー/エンジン/レビューURL/heartbeat を ephemeral 表示）。
  3. cell7: bot.start 直前に heartbeat task を条件起動（HEARTBEAT_URL 設定時のみ）+ finally で確実停止（沈黙＝外部が停止検知）。

設計原則:
  - **outbound ping のみ**（inbound URL 公開なし）＝ngrok 無料枠 1 アカ 1 セッション制約に一切触れない。
  - bot ごと死ぬ（Colab 切断含む）と外部サービスが沈黙を検知してスマホ通知できる＝プロセス内から検知不可能な死を唯一カバー。
  - 完全 opt-in（HEARTBEAT_URL 未設定なら heartbeat 無効＝既存挙動不変）。
  - dead-man's switch なので graceful 停止時は finally で確実に ping を止める（生きたまま緑を出し続けない）。

流儀: 既存 _patch_*.py と同じ。アンカー完全一致 str.replace（count assert）→ compile 検証 → 保存 → json 再検証。
"""
import ast
import json
import sys

NB = 'synbai_discord_bridge.ipynb'


def _cell_src(cell):
    return ''.join(cell['source'])


def _set_cell(cell, s):
    cell['source'] = s.splitlines(keepends=True)


def repl_once(s, old, new, label):
    n = s.count(old)
    assert n == 1, f'[{label}] アンカー一致数 {n}（期待 1）'
    return s.replace(old, new, 1)


HELPERS_AND_STATUS = '''# ── 死活監視・ops 通知・/status（Phase 0 信頼#B・2026-07-14） ──
def _comfy_alive() -> bool:
    """ComfyUI が生きているか（_get_queue_count は失敗時 -1 を返す＝それを liveness の代理に使う）。"""
    return _get_queue_count() >= 0

async def _ops_notify(text: str):
    """ops チャンネルへ通知（DISCORD_OPS_CHANNEL_ID 優先、無ければ DISCORD_CHANNEL_IDS 先頭）。失敗しても落とさない。"""
    try:
        _oid = str(globals().get('DISCORD_OPS_CHANNEL_ID') or '').strip()
        _cid = int(_oid) if _oid else (list(DISCORD_CHANNEL_IDS)[0] if DISCORD_CHANNEL_IDS else 0)
        _ch = bot.get_channel(_cid) if _cid else None
        if _ch:
            await _ch.send(text[:1900])
    except Exception as _e_ops:
        print(f'  \\u26a0\\ufe0f ops 通知失敗: {_e_ops}')

async def _heartbeat_loop():
    """HEARTBEAT_URL へ 60 秒毎に outbound ping（dead-man's switch）。bot ごと死ぬと外部が沈黙を検知してスマホ通知できる。
    graceful 停止時は _heartbeat_stop で確実に止める（生きたまま緑を出し続けない）。"""
    import requests
    _hb = str(globals().get('HEARTBEAT_URL', '') or '')
    if not _hb:
        return
    while not globals().get('_heartbeat_stop', False):
        try:
            _q = _get_queue_count()
            _body = f'comfy={"up" if _q >= 0 else "DOWN"} queue={_q}'
            await asyncio.to_thread(lambda: requests.get(_hb, params={'msg': _body}, timeout=10))
        except Exception:
            pass
        await asyncio.sleep(60)

@tree.command(name='status', description='Bridge の死活状態（ComfyUI/キュー/エンジン/レビューURL/監視）を表示', guild=_GUILD)
async def cmd_status(itx: discord.Interaction):
    if not _ch_ok(itx):
        return await itx.response.send_message('このチャンネルでは使えません', ephemeral=True)
    _q = _get_queue_count()
    _re = globals().get('_resolve_engine')
    _eng = _re(itx.channel_id) if callable(_re) else 'z_image'
    _turl = globals().get('_review_tunnel_url', '') or '(なし)'
    _hb = 'ON' if str(globals().get('HEARTBEAT_URL', '') or '') else 'OFF'
    _comfy_line = '🟢 up' if _q >= 0 else '🔴 DOWN'
    _qtxt = _q if _q >= 0 else '取得不可'
    _lines = [
        '🩺 **Bridge status**',
        f'ComfyUI: {_comfy_line} / キュー残: {_qtxt}',
        f'エンジン(このch): {_eng}',
        f'レビューURL: {_turl}',
        f'外形監視(heartbeat): {_hb}',
    ]
    await itx.response.send_message(chr(10).join(_lines), ephemeral=True)


'''


def main():
    nb = json.load(open(NB, encoding='utf-8'))
    c1 = nb['cells'][1]
    c7 = nb['cells'][7]
    s1 = _cell_src(c1)
    s7 = _cell_src(c7)

    # ── 1. cell1: optional secret 追加 ──
    s1 = repl_once(
        s1,
        'CIVITAI_TOKEN = _get_secret("CIVITAI_TOKEN", required=False)\n',
        'CIVITAI_TOKEN = _get_secret("CIVITAI_TOKEN", required=False)\n'
        'HEARTBEAT_URL          = _get_secret("HEARTBEAT_URL", required=False)          # 外形監視(dead-man\'s switch)の ping URL（例 healthchecks.io）。未設定なら heartbeat 無効\n'
        'DISCORD_OPS_CHANNEL_ID = _get_secret("DISCORD_OPS_CHANNEL_ID", required=False)  # ops 通知先チャンネル。未設定なら DISCORD_CHANNEL_IDS の先頭\n',
        'cell1 secrets')

    # ── 2. cell7: helpers + /status を block-exec の直前に定義 ──
    s7 = repl_once(
        s7,
        '# ── ブロック実行（Colab idle 死回避） ',
        HELPERS_AND_STATUS + '# ── ブロック実行（Colab idle 死回避） ',
        'cell7 helpers/status')

    # ── 3. cell7: heartbeat task を bot.start 直前に条件起動 ──
    s7 = repl_once(
        s7,
        '    _load_session_state()\n'
        '    _session_saver_task = asyncio.create_task(_session_saver_loop())\n'
        '    await bot.start(DISCORD_BOT_TOKEN)',
        '    _load_session_state()\n'
        '    _session_saver_task = asyncio.create_task(_session_saver_loop())\n'
        "    globals()['_heartbeat_stop'] = False\n"
        "    _heartbeat_task = asyncio.create_task(_heartbeat_loop()) if str(globals().get('HEARTBEAT_URL', '') or '') else None\n"
        '    await bot.start(DISCORD_BOT_TOKEN)',
        'cell7 heartbeat task start')

    # ── 4. cell7: finally で heartbeat を確実停止（沈黙で外部が停止検知）──
    s7 = repl_once(
        s7,
        'finally:\n'
        '    if _session_saver_task:\n'
        '        _session_saver_task.cancel()\n'
        '    _save_session_state_sync()',
        'finally:\n'
        '    if _session_saver_task:\n'
        '        _session_saver_task.cancel()\n'
        "    globals()['_heartbeat_stop'] = True   # dead-man's switch を止める（以降の沈黙で外部監視が bot 停止を検知）\n"
        "    _hbt = globals().get('_heartbeat_task')\n"
        '    if _hbt is not None:\n'
        '        try:\n'
        '            _hbt.cancel()\n'
        '        except Exception:\n'
        '            pass\n'
        '    _save_session_state_sync()',
        'cell7 finally heartbeat stop')

    for tag, src in (('cell1', s1), ('cell7', s7)):
        try:
            ast.parse(src)
        except SyntaxError as e:
            print(f'❌ {tag} 構文エラー: {e}')
            sys.exit(1)

    _set_cell(c1, s1)
    _set_cell(c7, s7)

    with open(NB, 'w', encoding='utf-8') as f:
        json.dump(nb, f, ensure_ascii=False, indent=1)
        f.write('\n')

    json.load(open(NB, encoding='utf-8'))
    print('OK: _patch_health_base.py 適用完了（HEARTBEAT_URL/OPS secret + _heartbeat_loop/_ops_notify/_comfy_alive + /status + finally 停止）')


if __name__ == '__main__':
    main()
