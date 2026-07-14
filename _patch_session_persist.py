#!/usr/bin/env python3
"""セッション状態 Drive 永続化パッチ

synbai_discord_bridge.ipynb（base）に以下を追加:
  - session_state.json に会話履歴/画像レジストリ/チューニング等を Drive 永続化
  - 10 秒デバウンスの非同期 saver loop
  - bot 起動時に自動復元 + バリデーション
  - bot 終了時に同期で最終保存
"""
import ast, json, sys, os

NB_PATH = 'synbai_discord_bridge.ipynb'


def repl_once(src: str, old: str, new: str, label: str) -> str:
    n = src.count(old)
    if n == 0:
        raise ValueError(f'[{label}] anchor not found:\n{old[:120]!r}')
    if n > 1:
        raise ValueError(f'[{label}] anchor appears {n} times (expected 1):\n{old[:120]!r}')
    return src.replace(old, new, 1)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Cell 5: ヘルパー定義
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# ── セッション永続化の新グローバル変数 ──
_GLOBALS_BLOCK = """
# ── セッション状態 Drive 永続化 ──
_SESSION_STATE_PATH: str = ''
_session_dirty: bool = False
_session_saver_task = None
_restore_summary: dict = {}
"""

# ── _init_learn_path 拡張（_SESSION_STATE_PATH を追加）──
_INIT_LEARN_OLD = (
    "global _LEARN_JSON_PATH, _VISUAL_LEARN_PATH, _VISUAL_DISTILL_PATH, _MARKET_CACHE_PATH"
)
_INIT_LEARN_NEW = (
    "global _LEARN_JSON_PATH, _VISUAL_LEARN_PATH, _VISUAL_DISTILL_PATH, _MARKET_CACHE_PATH, _SESSION_STATE_PATH"
)

_INIT_LEARN_PATH_OLD = (
    "_MARKET_CACHE_PATH = globals()['OUTPUT_BASE'] + '/market_cache.json'"
)
_INIT_LEARN_PATH_NEW = (
    "_MARKET_CACHE_PATH = globals()['OUTPUT_BASE'] + '/market_cache.json'\n"
    "        _SESSION_STATE_PATH = globals()['OUTPUT_BASE'] + '/session_state.json'"
)

# ── セッション永続化の新関数ブロック（_get_effective_mosaic の直前に挿入）──
_SESSION_FUNCTIONS = r'''

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# セッション状態 Drive 永続化
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def _mark_session_dirty():
    global _session_dirty
    _session_dirty = True


def _save_session_state_sync():
    global _session_dirty
    if not _SESSION_STATE_PATH:
        return
    try:
        pi = {}
        for sid, info in _pending_images.items():
            path = info.get('path', '')
            if path and os.path.exists(path):
                pi[sid] = {k: (list(v) if isinstance(v, set) else v)
                           for k, v in info.items() if k != 'message_id'}
        sel = {str(cid): list(s) for cid, s in _selection_by_channel.items() if s}
        hist = {}
        for cid, h in _chat_history_by_channel.items():
            trimmed = h[-40:] if len(h) > 40 else list(h)
            hist[str(cid)] = trimmed
        state = {
            'version': 1,
            'saved_at': __import__('datetime').datetime.now().isoformat(),
            'chat_history': hist,
            'pending_images': pi,
            'selections': sel,
            'tuning': {str(k): v for k, v in _tuning_by_channel.items()},
            'checkpoint': {str(k): v for k, v in _checkpoint_by_channel.items()},
            'model_key': {str(k): v for k, v in _model_key_by_channel.items()},
            'lora_overrides': {str(k): v for k, v in _lora_overrides_by_channel.items()},
            'mosaic_tuning': {str(k): v for k, v in _mosaic_tuning_by_channel.items()},
            'krea2_checkpoint': {str(k): v for k, v in _krea2_checkpoint_by_channel.items()} if '_krea2_checkpoint_by_channel' in dir() or '_krea2_checkpoint_by_channel' in globals() else {},
        }
        tmp = _SESSION_STATE_PATH + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(state, f, ensure_ascii=False, separators=(',', ':'), default=str)
        os.replace(tmp, _SESSION_STATE_PATH)
        _session_dirty = False
    except Exception as e:
        print(f'  ⚠️  session_state 保存失敗: {e}')


def _load_session_state() -> dict:
    global _restore_summary
    summary = {'turns': 0, 'images': 0, 'tuning_ch': 0, 'age_hours': 0.0}
    if not _SESSION_STATE_PATH or not os.path.isfile(_SESSION_STATE_PATH):
        return summary
    try:
        with open(_SESSION_STATE_PATH, 'r', encoding='utf-8') as f:
            state = json.loads(f.read())
    except Exception as e:
        print(f'  ⚠️  session_state 読み込み失敗（破損）: {e}')
        try:
            ts = __import__('datetime').datetime.now().strftime('%Y%m%d_%H%M%S')
            os.rename(_SESSION_STATE_PATH, _SESSION_STATE_PATH + f'.corrupt.{ts}')
        except Exception:
            pass
        return summary
    saved_at = state.get('saved_at', '')
    if saved_at:
        try:
            dt = __import__('datetime').datetime.fromisoformat(saved_at)
            age = (__import__('datetime').datetime.now() - dt).total_seconds() / 3600
            summary['age_hours'] = round(age, 1)
        except Exception:
            pass
    for cid_str, hist in state.get('chat_history', {}).items():
        try:
            cid = int(cid_str)
            if isinstance(hist, list) and hist:
                _chat_history_by_channel[cid] = hist
                summary['turns'] += len(hist)
        except (ValueError, TypeError):
            pass
    avail = globals().get('AVAILABLE_CKPTS', [])
    for cid_str, name in state.get('checkpoint', {}).items():
        try:
            cid = int(cid_str)
            if avail and name not in avail:
                print(f'  ⚠️  checkpoint {name!r} は現在利用不可（スキップ）')
                continue
            _checkpoint_by_channel[cid] = name
        except (ValueError, TypeError):
            pass
    krea2_avail = globals().get('_KREA2_AVAILABLE_CKPTS', [])
    if '_krea2_checkpoint_by_channel' in globals():
        for cid_str, name in state.get('krea2_checkpoint', {}).items():
            try:
                cid = int(cid_str)
                if krea2_avail and name not in krea2_avail:
                    print(f'  ⚠️  Krea2 checkpoint {name!r} は現在利用不可（スキップ）')
                    continue
                _krea2_checkpoint_by_channel[cid] = name
            except (ValueError, TypeError):
                pass
    for cid_str, key in state.get('model_key', {}).items():
        try:
            _model_key_by_channel[int(cid_str)] = key
        except (ValueError, TypeError):
            pass
    tune_range = globals().get('_TUNE_RANGE', {})
    for cid_str, overrides in state.get('tuning', {}).items():
        try:
            cid = int(cid_str)
            valid = {k: v for k, v in overrides.items() if k in tune_range}
            if valid:
                _tuning_by_channel[cid] = valid
                summary['tuning_ch'] += 1
        except (ValueError, TypeError):
            pass
    mosaic_range = globals().get('_MOSAIC_TUNE_RANGE', {})
    for cid_str, overrides in state.get('mosaic_tuning', {}).items():
        try:
            cid = int(cid_str)
            valid = {k: v for k, v in overrides.items()
                     if k in mosaic_range or k == 'mask_shape'}
            if valid:
                _mosaic_tuning_by_channel[cid] = valid
        except (ValueError, TypeError):
            pass
    for cid_str, overrides in state.get('lora_overrides', {}).items():
        try:
            _lora_overrides_by_channel[int(cid_str)] = overrides
        except (ValueError, TypeError):
            pass
    for sid, info in state.get('pending_images', {}).items():
        path = info.get('path', '')
        if path and os.path.exists(path):
            ra = info.get('registered_at')
            if isinstance(ra, str):
                try:
                    info['registered_at'] = __import__('datetime').datetime.fromisoformat(ra)
                except Exception:
                    pass
            _pending_images[sid] = info
            summary['images'] += 1
    for cid_str, sids in state.get('selections', {}).items():
        try:
            cid = int(cid_str)
            valid_sids = {s for s in sids if s in _pending_images}
            if valid_sids:
                _selection_by_channel[cid] = valid_sids
        except (ValueError, TypeError):
            pass
    _restore_summary = summary
    parts = []
    if summary['turns']:
        parts.append(f"会話: {summary['turns']} ターン")
    if summary['images']:
        parts.append(f"画像: {summary['images']} 件")
    if summary['tuning_ch']:
        parts.append(f"チューニング: {summary['tuning_ch']} Ch")
    if parts:
        age_str = f"({summary['age_hours']} 時間前)" if summary['age_hours'] else ''
        print(f"  \U0001f4c2 前回のセッションを復元しました{age_str}: {' / '.join(parts)}")
    return summary


async def _session_saver_loop():
    global _session_dirty
    while True:
        await __import__('asyncio').sleep(10)
        if _session_dirty:
            await __import__('asyncio').to_thread(_save_session_state_sync)

'''


def patch_cell5(src: str) -> str:
    # P1: per-channel state ヘッダの直後にグローバル変数を追加
    src = repl_once(src,
        '# ── R1-R4: per-channel state',
        _GLOBALS_BLOCK
        + '# ── R1-R4: per-channel state',
        'P1-globals')

    # P2: _init_learn_path の global 行を拡張
    src = repl_once(src, _INIT_LEARN_OLD, _INIT_LEARN_NEW, 'P2-init-global')

    # P3: _init_learn_path に _SESSION_STATE_PATH 代入を追加
    src = repl_once(src, _INIT_LEARN_PATH_OLD, _INIT_LEARN_PATH_NEW, 'P3-init-path')

    # P4: セッション永続化関数ブロックを _get_effective_mosaic の直前に挿入
    src = repl_once(src,
        'def _get_effective_mosaic(channel_id: int) -> dict:',
        _SESSION_FUNCTIONS + 'def _get_effective_mosaic(channel_id: int) -> dict:',
        'P4-session-functions')

    # P5: _register_image の return sid の後に dirty マーク
    src = repl_once(src,
        '    return sid\n\n\ndef _resolve_image',
        '    _mark_session_dirty()\n    return sid\n\n\ndef _resolve_image',
        'P5-register-dirty')

    # P6: _toggle_selection の return の前に dirty マーク
    src = repl_once(src,
        "return {'selected': selected, 'total_selected': len(s)}\n\n\ndef _clear_selection",
        "_mark_session_dirty()\n    return {'selected': selected, 'total_selected': len(s)}\n\n\ndef _clear_selection",
        'P6-toggle-dirty')

    # P7: _clear_selection にも dirty マーク
    src = repl_once(src,
        'def _clear_selection(channel_id: int):\n    _selection_by_channel[channel_id] = set()',
        'def _clear_selection(channel_id: int):\n    _selection_by_channel[channel_id] = set()\n    _mark_session_dirty()',
        'P7-clear-dirty')

    # P8: _set_tuning の mutation 後に dirty マーク
    src = repl_once(src,
        "if channel_id not in _tuning_by_channel:\n        _tuning_by_channel[channel_id] = {}\n    _tuning_by_channel[channel_id][key] = v",
        "if channel_id not in _tuning_by_channel:\n        _tuning_by_channel[channel_id] = {}\n    _tuning_by_channel[channel_id][key] = v\n    _mark_session_dirty()",
        'P8-tuning-dirty')

    # P9: _set_mosaic_tuning の mutation 後に dirty マーク
    src = repl_once(src,
        '_mosaic_tuning_by_channel[channel_id][key] = v',
        '_mosaic_tuning_by_channel[channel_id][key] = v\n    _mark_session_dirty()',
        'P9-mosaic-dirty')

    # P11: chat_turn の agentic loop 終了後に dirty マーク
    src = repl_once(src,
        'if _gen_calls_this_turn >= 1:\n                break\n\n        await channel.send',
        'if _gen_calls_this_turn >= 1:\n                break\n\n        _mark_session_dirty()\n        await channel.send',
        'P11-chat-dirty')

    return src


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Cell 7: Discord bot 実行
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def patch_cell7(src: str) -> str:
    # C1: /checkpoint 設定後に dirty マーク
    src = repl_once(src,
        "_checkpoint_by_channel[itx.channel_id] = name\n    await itx.response.send_message(f'✅ チェックポイントを",
        "_checkpoint_by_channel[itx.channel_id] = name\n    _mark_session_dirty()\n    await itx.response.send_message(f'✅ チェックポイントを",
        'C1-ckpt-dirty')

    # C2: /checkpoint_reset 後に dirty マーク
    src = repl_once(src,
        '_checkpoint_by_channel.pop(itx.channel_id, None)',
        '_checkpoint_by_channel.pop(itx.channel_id, None)\n    _mark_session_dirty()',
        'C2-ckpt-reset-dirty')

    # C3: /model 切替後に dirty マーク
    src = repl_once(src,
        "_model_key_by_channel[itx.channel_id] = engine.value\n    await itx.response.send_message(f'✅ 会話エンジンを",
        "_model_key_by_channel[itx.channel_id] = engine.value\n    _mark_session_dirty()\n    await itx.response.send_message(f'✅ 会話エンジンを",
        'C3-model-dirty')

    # C4: /lora_set 後に dirty マーク
    src = repl_once(src,
        "_ovr[f'{node_id}.strength_clip']  = strength_clip\n    await itx.response.send_message",
        "_ovr[f'{node_id}.strength_clip']  = strength_clip\n    _mark_session_dirty()\n    await itx.response.send_message",
        'C4-lora-set-dirty')

    # C5: /lora_reset 後に dirty マーク
    src = repl_once(src,
        '_get_lora_overrides(itx.channel_id).clear()',
        '_get_lora_overrides(itx.channel_id).clear()\n    _mark_session_dirty()',
        'C5-lora-reset-dirty')

    # C6: /chat_reset 後に dirty マーク
    src = repl_once(src,
        '_get_history(itx.channel_id).clear()',
        '_get_history(itx.channel_id).clear()\n        _mark_session_dirty()',
        'C6-chat-reset-dirty')

    # C7: /tune_reset 後に dirty マーク
    src = repl_once(src,
        "_tuning_by_channel.pop(itx.channel_id, None)\n    await itx.response.send_message('✅ チューニング",
        "_tuning_by_channel.pop(itx.channel_id, None)\n    _mark_session_dirty()\n    await itx.response.send_message('✅ チューニング",
        'C7-tune-reset-dirty')

    # C8: /mosaic_tune_reset 後に dirty マーク
    src = repl_once(src,
        "_mosaic_tuning_by_channel.pop(itx.channel_id, None)\n    await itx.response.send_message('✅ モザイク",
        "_mosaic_tuning_by_channel.pop(itx.channel_id, None)\n    _mark_session_dirty()\n    await itx.response.send_message('✅ モザイク",
        'C8-mosaic-reset-dirty')

    # C9: on_ready 内に復元通知を追加（sync の直後）
    src = repl_once(src,
        'async def on_ready():',
        'async def on_ready():\n'
        '    if _restore_summary and any(_restore_summary.get(k) for k in ("turns","images","tuning_ch")):\n'
        '        parts = []\n'
        '        if _restore_summary.get("turns"): parts.append(f"\\u4f1a\\u8a71: {_restore_summary[\'turns\']} \\u30bf\\u30fc\\u30f3")\n'
        '        if _restore_summary.get("images"): parts.append(f"\\u753b\\u50cf: {_restore_summary[\'images\']} \\u4ef6")\n'
        '        if _restore_summary.get("tuning_ch"): parts.append(f"\\u30c1\\u30e5\\u30fc\\u30cb\\u30f3\\u30b0: {_restore_summary[\'tuning_ch\']} Ch")\n'
        '        age_str = f"({_restore_summary.get(\'age_hours\', 0)} \\u6642\\u9593\\u524d)" if _restore_summary.get("age_hours") else ""\n'
        '        msg = f"\\U0001f4c2 \\u524d\\u56de\\u306e\\u30bb\\u30c3\\u30b7\\u30e7\\u30f3\\u3092\\u5fa9\\u5143\\u3057\\u307e\\u3057\\u305f{age_str}: {\' / \'.join(parts)}"\n'
        '        for cid in sorted(DISCORD_CHANNEL_IDS)[:1]:\n'
        '            try:\n'
        '                ch = bot.get_channel(cid)\n'
        '                if ch:\n'
        '                    await ch.send(msg)\n'
        '            except Exception:\n'
        '                pass\n',
        'C9-on-ready-notify')

    # C10: bot.start の直前にセッション復元 + saver loop 起動
    src = repl_once(src,
        'await bot.start(DISCORD_BOT_TOKEN)',
        '_load_session_state()\n'
        '    _session_saver_task = asyncio.create_task(_session_saver_loop())\n'
        '    await bot.start(DISCORD_BOT_TOKEN)',
        'C10-load-and-saver')

    # C11: finally ブロックに最終保存を追加
    src = repl_once(src,
        'finally:\n    print',
        'finally:\n'
        '    if _session_saver_task:\n'
        '        _session_saver_task.cancel()\n'
        '    _save_session_state_sync()\n'
        '    print',
        'C11-finally-save')

    return src


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# メイン
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def _ast_check(src: str, label: str):
    clean = src
    for line in src.split('\n'):
        stripped = line.lstrip()
        if stripped.startswith('!') or stripped.startswith('%'):
            clean = clean.replace(line, line.replace(stripped, 'pass  # ipynb magic'))
    clean = clean.replace('await ', '').replace('async for', 'for').replace('async with', 'with')
    try:
        compile(clean, f'<{label}>', 'exec')
    except SyntaxError as e:
        print(f'  ❌ AST error in {label}: {e}')
        ctx = clean.split('\n')
        lo = max(0, e.lineno - 3)
        hi = min(len(ctx), e.lineno + 2)
        for i in range(lo, hi):
            marker = ' >>>' if i == e.lineno - 1 else '    '
            print(f'{marker} {i+1:5d} | {ctx[i]}')
        sys.exit(1)
    print(f'  ✅ {label} AST OK')


def main():
    print(f'=== Session Persist Patch: {NB_PATH} ===')

    with open(NB_PATH, 'r', encoding='utf-8') as f:
        nb = json.load(f)

    # Cell 5
    src5 = ''.join(nb['cells'][5]['source'])
    print(f'  cell5: {len(src5)} chars')
    src5 = patch_cell5(src5)
    nb['cells'][5]['source'] = [src5]
    _ast_check(src5, 'cell5')

    # Cell 7
    src7 = ''.join(nb['cells'][7]['source'])
    print(f'  cell7: {len(src7)} chars')
    src7 = patch_cell7(src7)
    nb['cells'][7]['source'] = [src7]
    _ast_check(src7, 'cell7')

    # Save
    with open(NB_PATH, 'w', encoding='utf-8') as f:
        json.dump(nb, f, ensure_ascii=False, indent=1)

    # Roundtrip verify
    with open(NB_PATH, 'r', encoding='utf-8') as f:
        json.load(f)
    print(f'  ✅ JSON roundtrip OK')

    # Count new symbols
    final5 = ''.join(nb['cells'][5]['source'])
    final7 = ''.join(nb['cells'][7]['source'])
    combined = final5 + final7
    for sym in ['_mark_session_dirty', '_save_session_state_sync',
                '_load_session_state', '_session_saver_loop',
                '_SESSION_STATE_PATH', '_session_dirty', '_restore_summary']:
        cnt = combined.count(sym)
        print(f'    {sym}: {cnt}')

    print(f'\n✅ Patch complete. cell5: {len(src5)} chars, cell7: {len(src7)} chars')


if __name__ == '__main__':
    main()
