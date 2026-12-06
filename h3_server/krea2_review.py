# -*- coding: utf-8 -*-
"""生成画像の登録・選択・スワイプ検品・approved への振り分け保存。

bridge は ngrok で外に出した Web SPA（右=合格 / 左=不合格 / 上=スキップ）でやっていた。
アプリはネイティブにスワイプするので、ここは **JSON API** だけを提供する（HTML も ngrok も要らない）。

保存は bridge の `_save_approved` を踏襲する:
  空き容量チェック → `.part-{pid}-{乱数}` へ copy2 → **サイズ検証** → `os.replace` → manifest 追記
「コピーできた」を成功の証拠にしない（FUSE 越しだとローカルキャッシュに書けた時点で成功が返る）。
Drive への単発 push は**移植しない**（生成画像はアプリ経由で端末に保存する方針に変わったため）。
"""
from __future__ import annotations

import json
import os
import secrets
import shutil
import threading
import time
from datetime import datetime, timedelta

from . import krea2_core as K

SESSION = 0
APPROVED_SUBDIR = 'approved'
SELECTION_TTL_HOURS = 24
_MIN_FREE_BYTES = 256 * 1024 ** 2

_lock = threading.RLock()

# sid -> {'path','channel_id','registered_at','prompt_meta'}
_pending_images: dict = {}
# channel_id -> set[sid]
_selection_by_channel: dict = {}
# channel_id -> {'token','queue':[sid],'verdicts':{sid:'pass'|'reject'|'skip'},'started_at','finalized'}
_review_sessions: dict = {}
_review_token_index: dict = {}


def _approved_root() -> str:
    return os.path.join(K.output_dir, APPROVED_SUBDIR)


# ---- 登録・選択 ---------------------------------------------------------------------
def _register_image(file_path, channel_id=SESSION, prompt_meta=None) -> str:
    """1 枚を登録して sid を返す。古い pending は TTL で掃除する。"""
    with _lock:
        cutoff = datetime.utcnow() - timedelta(hours=SELECTION_TTL_HOURS)
        for sid in [s for s, i in _pending_images.items()
                    if _as_dt(i.get('registered_at')) < cutoff]:
            _pending_images.pop(sid, None)
            for sel in _selection_by_channel.values():
                sel.discard(sid)
        sid = secrets.token_urlsafe(8)
        _pending_images[sid] = {'path': file_path, 'channel_id': channel_id,
                                'registered_at': datetime.utcnow().isoformat(),
                                'prompt_meta': prompt_meta or {}}
        return sid


def _as_dt(v):
    if isinstance(v, datetime):
        return v
    try:
        return datetime.fromisoformat(str(v))
    except (TypeError, ValueError):
        return datetime.utcnow()


def _resolve_image(sid):
    return _pending_images.get(sid)


def _get_pending_in_channel(channel_id=SESSION) -> list:
    return [s for s, i in _pending_images.items() if i.get('channel_id') == channel_id]


def _get_selection(channel_id=SESSION) -> set:
    return _selection_by_channel.setdefault(channel_id, set())


def _toggle_selection(sid, channel_id=SESSION) -> bool:
    sel = _get_selection(channel_id)
    if sid in sel:
        sel.discard(sid)
        on = False
    else:
        sel.add(sid)
        on = True
    _mark()
    return on


def _clear_selection(channel_id=SESSION):
    _get_selection(channel_id).clear()
    _mark()


def _mark():
    try:
        from . import krea2_state
        krea2_state.mark_dirty()
    except Exception:
        pass


# ---- 保存（approved へ振り分け）------------------------------------------------------
def _save_approved(src_path, sid, variant='krea2', album=None, meta=None, source='') -> str:
    """合格画像を approved/ へ複製して保存先パスを返す。失敗は OSError で必ず投げる。

    album を渡せば approved/{album}/、無ければ approved/{YYYY-MM-DD}/{variant}/。
    """
    if not src_path or not os.path.exists(src_path):
        raise OSError(f'元ファイルがありません: {src_path}')
    root = _approved_root()
    save_dir = (os.path.join(root, album) if album
                else os.path.join(root, datetime.now().strftime('%Y-%m-%d'), variant))
    os.makedirs(save_dir, exist_ok=True)

    stem, suffix = os.path.splitext(os.path.basename(src_path))
    dst = os.path.join(save_dir, f'{stem}__{sid}{suffix}')
    src_size = os.path.getsize(src_path)
    free = shutil.disk_usage(save_dir).free
    if free - src_size < _MIN_FREE_BYTES:
        raise OSError(f'空き容量が足りません（空き {free / 1024**3:.1f} GB）: {save_dir}')

    last = None
    for _ in range(2):
        tmp = f'{dst}.part-{os.getpid()}-{secrets.token_hex(4)}'
        try:
            shutil.copy2(src_path, tmp)
            got = os.path.getsize(tmp)
            if got != src_size:
                raise OSError(f'コピー結果のサイズ不一致 {got} != {src_size}')
            os.replace(tmp, dst)
            break
        except Exception as e:
            last = e
            try:
                os.remove(tmp)
            except OSError:
                pass
    else:
        raise OSError(f'approved 保存に失敗（2 回試行）: {last}')

    # 台帳は実体が確定してから書く（台帳にあるのに画像が無い、を作らない）
    try:
        rec = dict(meta or {})
        rec.update({'sid': sid, 'file': os.path.basename(dst), 'variant': variant,
                    'album': album or '', 'source': source,
                    'saved_at': datetime.now().isoformat(timespec='seconds')})
        with open(os.path.join(save_dir, 'manifest.jsonl'), 'a', encoding='utf-8', newline='\n') as f:
            f.write(json.dumps(rec, ensure_ascii=False) + '\n')
    except Exception as e:
        print(f'[krea2_review] manifest 追記に失敗（保存自体は成功）: {str(e)[:120]}')
    return dst


def _bulk_save(channel_id=SESSION, album=None) -> dict:
    """選択済みを approved へ。戻り値の契約は bridge と同じ形。"""
    sel = sorted(_get_selection(channel_id))
    out = {'ok_count': 0, 'fail_count': 0, 'saved_by_variant': {}, 'errors': [], 'album': album}
    for sid in sel:
        info = _resolve_image(sid)
        if not info:
            out['fail_count'] += 1
            out['errors'].append(f'{sid}: 登録が失効しています')
            continue
        variant = (info.get('prompt_meta') or {}).get('variant') or 'krea2'
        try:
            dst = _save_approved(info['path'], sid, variant, album,
                                 info.get('prompt_meta'), 'bulk_save')
            out['ok_count'] += 1
            out['saved_by_variant'].setdefault(variant, []).append(dst)
        except Exception as e:
            out['fail_count'] += 1
            out['errors'].append(f'{sid}: {str(e)[:160]}')
    if out['ok_count']:
        _clear_selection(channel_id)
    return out


# ---- スワイプ検品（アプリがネイティブに出す。ここは状態と JSON だけ）--------------------
def start_review(sids, channel_id=SESSION) -> dict:
    """検品セッションを開く。既に進行中なら積み増す（生成のたびに作り直さない）。"""
    with _lock:
        s = _review_sessions.get(channel_id)
        if s and not s.get('finalized'):
            s['queue'] += [x for x in sids if x not in s['queue']]
        else:
            token = secrets.token_urlsafe(10)
            s = {'token': token, 'queue': list(sids), 'verdicts': {},
                 'started_at': time.time(), 'finalized': False}
            _review_sessions[channel_id] = s
            _review_token_index[token] = channel_id
        _mark()
        return public_review(channel_id)


def public_review(channel_id=SESSION) -> dict:
    s = _review_sessions.get(channel_id)
    if not s:
        return {'active': False, 'total': 0, 'done': 0, 'items': []}
    pend = [x for x in s['queue'] if x not in s['verdicts']]
    return {'active': not s.get('finalized'), 'token': s['token'],
            'total': len(s['queue']), 'done': len(s['verdicts']),
            'items': [{'sid': x, 'url': f'/v1/krea2/images/{x}',
                       'thumb_url': f'/v1/krea2/images/{x}/thumb.jpg'} for x in pend]}


def set_verdict(sid, verdict, channel_id=SESSION) -> dict:
    if verdict not in ('pass', 'reject', 'skip'):
        raise ValueError(f'判定は pass / reject / skip のいずれか: {verdict}')
    s = _review_sessions.get(channel_id)
    if not s or sid not in s['queue']:
        raise KeyError('この検品セッションに無い画像です')
    s['verdicts'][sid] = verdict
    _mark()
    return {'ok': True, 'remaining': len([x for x in s['queue'] if x not in s['verdicts']])}


def finalize_review(channel_id=SESSION, album=None) -> dict:
    """合格ぶんを approved へ保存してセッションを閉じる。不合格は pending から外す。"""
    s = _review_sessions.get(channel_id)
    if not s:
        return {'ok': False, 'error': '検品セッションがありません', 'saved': 0}
    if s.get('finalized'):
        return {'ok': True, 'already': True, 'saved': s.get('saved_count', 0)}
    s['finalized'] = True
    passed = [x for x, v in s['verdicts'].items() if v == 'pass']
    rejected = [x for x, v in s['verdicts'].items() if v == 'reject']
    skipped = [x for x in s['queue'] if x not in s['verdicts']]

    saved, errors, saved_paths = 0, [], []
    for sid in passed:
        info = _resolve_image(sid)
        if not info:
            errors.append(f'{sid}: 登録が失効しています')
            continue
        try:
            dst = _save_approved(info['path'], sid, (info.get('prompt_meta') or {}).get('variant') or 'krea2',
                                 album, info.get('prompt_meta'), 'swipe')
            saved += 1
            saved_paths.append(dst)
        except Exception as e:
            errors.append(f'{sid}: {str(e)[:160]}')
    for sid in rejected:
        _pending_images.pop(sid, None)
    s['saved_count'] = saved
    _review_token_index.pop(s.get('token'), None)
    _review_sessions.pop(channel_id, None)
    _mark()
    return {'ok': True, 'saved': saved, 'rejected': len(rejected), 'skipped': len(skipped),
            'errors': errors, 'paths': saved_paths,
            'summary': f'合格 {saved} 枚を保存しました / 不合格 {len(rejected)} / スキップ {len(skipped)}'
                       + (f' / 失敗 {len(errors)}' if errors else '')}


def cancel_review(channel_id=SESSION) -> bool:
    s = _review_sessions.pop(channel_id, None)
    if s:
        _review_token_index.pop(s.get('token'), None)
        _mark()
    return bool(s)


# ---- 生成直後のフック（bridge の _post_generation_pipeline の後継）---------------------
async def _krea2_after_generate(sink, channel_id, results) -> str:
    """生成結果を登録して検品を開く。sink には人間向けの 1 行だけ出す。

    bridge は「スワイプ URL を投稿」か「画像をばら撒いてボタンを付ける」の 2 択だった。
    アプリでは画像は WS / API で取りに来るので、ここは登録と検品開始に徹する。
    """
    flat = []
    for r in (results or []):
        meta = {'variant': r.get('variant', 'krea2'), 'seed': r.get('seed'),
                'prompt_id': r.get('prompt_id'), 'scene_type': r.get('scene_type'),
                'width': r.get('width'), 'height': r.get('height')}
        for f in (r.get('files') or []):
            if f and os.path.exists(f):
                flat.append((f, meta))
    if not flat:
        return '❌ krea2: 生成 0 枚（ファイルが見つかりません）'
    sids = [_register_image(f, channel_id, m) for f, m in flat]
    start_review(sids, channel_id)
    try:
        await sink.send(f'🖼️ {len(sids)} 枚できました。検品に進んでください。')
    except Exception:
        pass
    return f'krea2: {len(sids)} 枚'
