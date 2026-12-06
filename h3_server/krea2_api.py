# -*- coding: utf-8 -*-
"""Krea2 の API（会話 / 設定 / 検品）。api.build_app から呼んでルートを足す。

bridge の Discord コマンドとの対応:
  チャット投稿        → POST /v1/krea2/chat（返事は WebSocket の chat.message で届く）
  /chat_reset         → POST /v1/krea2/chat/reset
  /stop               → POST /v1/krea2/chat/stop
  /tune /tune_show    → GET・PUT /v1/krea2/tuning
  /checkpoint         → GET・PUT /v1/krea2/checkpoint
  /lora /lora_list    → GET・PUT・DELETE /v1/krea2/loras
  /scenes /scenes_add → GET・POST /v1/krea2/scenes
  スワイプ検品 Web    → GET /v1/krea2/review ほか（アプリがネイティブに出すので HTML は無い）
"""
from __future__ import annotations

import asyncio
import os

from aiohttp import web

from . import krea2_core as K
from . import krea2_chat as C
from . import krea2_review as R
from . import krea2_state as S

SESSION = 0


class WsSink(C.ChatSink):
    """会話の出力先。JobStore の broadcast に乗せて WebSocket 購読者へ配る。

    bridge の channel.send の置き換え。送信に失敗しても会話は止めない。
    """

    def __init__(self, store, channel_id=SESSION):
        self.store = store
        self.channel_id = channel_id
        self.messages = []

    async def send(self, text: str):
        text = str(text)
        self.messages.append(text)
        try:
            self.store.broadcast({'type': 'chat.message', 'channel_id': self.channel_id,
                                  'role': 'assistant', 'text': text})
        except Exception:
            pass


def _json_error(status, msg, **extra):
    return web.json_response({'error': msg, **extra}, status=status)


def add_routes(app, core, store, worker, assets, broker=None):
    """api.build_app の最後に呼ぶ。core は h3_core。"""

    # 会話ターン中の生成も GPU ロックとレーン確保を通す（動画ジョブと衝突させない）。
    # krea2_chat は素の名前 generate_krea2_discord を呼ぶので、ここで束ね直す。
    from . import jobs as jobs_mod

    def _gen_with_gpu(prompt, **kw):
        with jobs_mod.GPU_LOCK:
            if broker is not None:
                broker.ensure('image')
            K.set_output_dir(core.OUTPUT_BASE)
            return K.generate_krea2(prompt, **kw)

    C.generate_krea2_discord = _gen_with_gpu
    S.install()

    _busy = {'turn': False}

    # ---- 会話 -----------------------------------------------------------------------
    async def h_chat(request):
        try:
            body = await request.json()
        except Exception:
            return _json_error(400, 'JSON を読めません')
        text = str(body.get('text') or '').strip()
        if not text:
            return _json_error(400, 'text が空です')
        if _busy['turn']:
            return _json_error(409, '前のターンがまだ動いています（/v1/krea2/chat/stop で止められます）')

        if body.get('ref_asset'):
            p = assets.path(body['ref_asset'])
            S.set_ref_image(p)
        elif body.get('clear_ref'):
            S.set_ref_image(None)

        sink = WsSink(store, SESSION)
        store.broadcast({'type': 'chat.message', 'channel_id': SESSION,
                         'role': 'user', 'text': text})

        async def _run():
            _busy['turn'] = True
            try:
                await C.chat_turn_krea2(text, sink, SESSION)
            except Exception as e:
                await sink.send(f'❌ 会話エラー: {str(e)[:300]}')
            finally:
                _busy['turn'] = False
                S.save()
                store.broadcast({'type': 'chat.done', 'channel_id': SESSION})

        asyncio.ensure_future(_run())
        return web.json_response({'ok': True, 'accepted': True})

    async def h_chat_history(request):
        n = int(request.query.get('limit', 40))
        hist = C._chat_history_krea2.get(SESSION, [])[-max(1, min(n, 200)):]
        # tool 呼び出しの生 JSON は出さない（アプリは人が読む行だけ要る）
        out = [{'role': m.get('role'), 'text': m.get('content') or '',
                'tools': [t['function']['name'] for t in (m.get('tool_calls') or [])]}
               for m in hist if m.get('role') in ('user', 'assistant')]
        return web.json_response({'messages': out, 'busy': _busy['turn']})

    async def h_chat_reset(_):
        C._chat_history_krea2.pop(SESSION, None)
        S.mark_dirty()
        S.save()
        return web.json_response({'ok': True})

    async def h_chat_stop(_):
        C._abort_by_channel[SESSION] = True
        return web.json_response({'ok': True, 'stopping': True})

    # ---- 設定 -----------------------------------------------------------------------
    async def h_tuning(_):
        return web.json_response({
            'effective': K.effective_tuning(K._tuning_by_channel.get(SESSION, {})),
            'overrides': K._tuning_by_channel.get(SESSION, {}),
            'defaults': dict(K.KREA2_DEFAULTS),
            'range': {k: list(v) for k, v in K._TUNE_RANGE.items() if k.startswith('krea2_')},
            'presets': {k: v.get('label', k) for k, v in K._SAMPLING_PRESETS.items()},
        })

    async def h_tuning_put(request):
        try:
            body = await request.json()
        except Exception:
            return _json_error(400, 'JSON を読めません')
        results, errors = {}, []
        for k, v in (body.get('set') or {}).items():
            # _set_tuning は範囲でクランプした **実際の値** を文字列で返す（要求値と違うことがある）。
            # 成功/失敗を握り潰さず、そのままアプリへ返す。
            msg = K._set_tuning(SESSION, k, v)
            if msg.startswith('❌'):
                errors.append(msg)
            else:
                results[k] = msg
        if body.get('reset'):
            K._tuning_by_channel.pop(SESSION, None)
        S.mark_dirty()
        S.save()
        return web.json_response({'ok': not errors, 'applied': results, 'errors': errors,
                                  'effective': K.effective_tuning(K._tuning_by_channel.get(SESSION, {}))})

    async def h_ckpt(_):
        # 起動後に Drive/共有フォルダへ置いた ckpt も選べるように、聞かれたら走査し直す
        # （safetensors のヘッダを読むだけなのでローカル I/O。アプリが設定画面を開いたときだけ走る）
        await asyncio.to_thread(K.refresh_checkpoints)
        return web.json_response({'available': list(K._KREA2_AVAILABLE_CKPTS),
                                  'current': K._get_krea2_checkpoint(SESSION),
                                  'default': K._KREA2_MODEL})

    async def h_ckpt_put(request):
        try:
            name = (await request.json()).get('name')
        except Exception:
            return _json_error(400, 'JSON を読めません')
        if not name:
            K._krea2_checkpoint_by_channel.pop(SESSION, None)
            S.mark_dirty(); S.save()
            return web.json_response({'ok': True, 'current': K._KREA2_MODEL})
        try:
            K._set_krea2_checkpoint(SESSION, name)
        except ValueError as e:
            return _json_error(400, str(e)[:400])
        S.save()
        return web.json_response({'ok': True, 'current': K._get_krea2_checkpoint(SESSION)})

    async def h_loras(_):
        files = K._list_lora_files('krea2')   # 毎回 os.walk する＝後から置いた LoRA も出る
        cands = []
        for f in files:
            order, folder, label, emoji = K._lora_category(f)
            cands.append({'file': f, 'name': f.rsplit('/', 1)[-1], 'category': folder or '',
                          'category_label': label, 'emoji': emoji, 'order': order,
                          'trigger': K._resolve_lora_trigger(f) or ''})
        cands.sort(key=lambda x: (x['order'], x['file']))
        return web.json_response({'stack': K._get_channel_loras(SESSION, 'krea2'),
                                  'candidates': cands,
                                  'categories': [{'key': k, 'label': la, 'emoji': e}
                                                 for k, la, e in K._LORA_CATEGORIES]})

    async def h_loras_put(request):
        try:
            body = await request.json()
        except Exception:
            return _json_error(400, 'JSON を読めません')
        stack = body.get('stack')
        if stack is None:
            return _json_error(400, 'stack が必要です（[] で全部外す）')
        K._clear_channel_loras(SESSION, 'krea2')
        bad = []
        for e in stack:
            f = str(e.get('file') or '')
            if not f or not os.path.exists(os.path.join(K._LORA_DIR_LOCAL, f)):
                bad.append(f)
                continue
            try:
                st = float(e.get('strength', 0.8))
            except (TypeError, ValueError):
                st = 0.8
            if not (0.0 <= st <= 2.0):
                return _json_error(400, f'strength は 0.0〜2.0: {f} = {st}')
            K._add_channel_lora(SESSION, 'krea2', f, st)
        S.save()
        return web.json_response({'ok': not bad, 'stack': K._get_channel_loras(SESSION, 'krea2'),
                                  'missing': bad})

    async def h_loras_delete(_):
        K._clear_channel_loras(SESSION, 'krea2')
        S.save()
        return web.json_response({'ok': True, 'stack': []})

    async def h_scenes(_):
        char = C._scene_char_key(SESSION)
        st = C._scene_pool_status(char)
        pool = C._load_scene_pool(char)
        return web.json_response({**st, 'scenes': pool.get('scenes', [])[-60:]})

    async def h_scenes_post(request):
        try:
            body = await request.json()
        except Exception:
            return _json_error(400, 'JSON を読めません')
        char = C._scene_char_key(SESSION)
        if body.get('reset'):
            pool = C._load_scene_pool(char)
            if body.get('all'):
                pool['scenes'] = list(C._SCENE_POOL_SEED)
            pool['used'] = []
            C._save_scene_pool(char, pool)
            return web.json_response({'ok': True, **C._scene_pool_status(char)})
        items = body.get('scenes') or []
        if isinstance(items, str):
            import re as _re
            items = [x for x in _re.split(r'[\n;；]+', items) if x.strip()]
        added, total = C._scene_pool_add(char, items)
        return web.json_response({'ok': True, 'added': added, 'total': total,
                                  **C._scene_pool_status(char)})

    # ---- 検品 -----------------------------------------------------------------------
    async def h_review(_):
        return web.json_response(R.public_review(SESSION))

    async def h_review_verdict(request):
        try:
            body = await request.json()
            out = R.set_verdict(body['sid'], body['verdict'], SESSION)
        except KeyError as e:
            return _json_error(404, str(e)[:200])
        except (ValueError, TypeError) as e:
            return _json_error(400, str(e)[:200])
        return web.json_response(out)

    async def h_review_finalize(request):
        try:
            body = await request.json()
        except Exception:
            body = {}
        out = await asyncio.to_thread(R.finalize_review, SESSION, body.get('album'))
        store.broadcast({'type': 'krea2.review.done', 'result': out})
        return web.json_response(out)

    async def h_review_cancel(_):
        return web.json_response({'ok': R.cancel_review(SESSION)})

    async def h_pending(_):
        sids = R._get_pending_in_channel(SESSION)
        sel = R._get_selection(SESSION)
        return web.json_response({'count': len(sids), 'selected': sorted(sel), 'items': [
            {'sid': s, 'selected': s in sel,
             'meta': (R._resolve_image(s) or {}).get('prompt_meta') or {},
             'url': f'/v1/krea2/images/{s}',
             'thumb_url': f'/v1/krea2/images/{s}/thumb.jpg'} for s in sids]})

    async def h_select(request):
        try:
            body = await request.json()
        except Exception:
            return _json_error(400, 'JSON を読めません')
        if body.get('clear'):
            R._clear_selection(SESSION)
        for sid in (body.get('toggle') or []):
            R._toggle_selection(sid, SESSION)
        if body.get('all'):
            R._get_selection(SESSION).update(R._get_pending_in_channel(SESSION))
        return web.json_response({'selected': sorted(R._get_selection(SESSION))})

    async def h_bulk_save(request):
        try:
            body = await request.json()
        except Exception:
            body = {}
        out = await asyncio.to_thread(R._bulk_save, SESSION, body.get('album'))
        return web.json_response(out)

    def _pending_path(sid):
        info = R._resolve_image(sid)
        if not info:
            return None
        p = os.path.abspath(info['path'])
        base = os.path.abspath(core.OUTPUT_BASE)
        return p if (p.startswith(base) and os.path.exists(p)) else None

    async def h_image(request):
        p = _pending_path(request.match_info['sid'])
        if not p:
            return _json_error(404, '画像がありません')
        return web.FileResponse(p, headers={'Cache-Control': 'private, max-age=86400'})

    async def h_image_thumb(request):
        from .assets import make_image_thumb
        p = _pending_path(request.match_info['sid'])
        if not p:
            return _json_error(404, '画像がありません')
        out = os.path.join(os.path.dirname(p), '.thumb',
                           os.path.splitext(os.path.basename(p))[0] + '.jpg')
        if not os.path.exists(out):
            await asyncio.to_thread(make_image_thumb, p, out)
        if not os.path.exists(out):
            return _json_error(500, 'サムネイルを作れません')
        return web.FileResponse(out, headers={'Cache-Control': 'private, max-age=86400'})

    app.add_routes([
        web.post('/v1/krea2/chat', h_chat),
        web.get('/v1/krea2/chat/history', h_chat_history),
        web.post('/v1/krea2/chat/reset', h_chat_reset),
        web.post('/v1/krea2/chat/stop', h_chat_stop),
        web.get('/v1/krea2/tuning', h_tuning),
        web.put('/v1/krea2/tuning', h_tuning_put),
        web.get('/v1/krea2/checkpoint', h_ckpt),
        web.put('/v1/krea2/checkpoint', h_ckpt_put),
        web.get('/v1/krea2/loras', h_loras),
        web.put('/v1/krea2/loras', h_loras_put),
        web.delete('/v1/krea2/loras', h_loras_delete),
        web.get('/v1/krea2/scenes', h_scenes),
        web.post('/v1/krea2/scenes', h_scenes_post),
        web.get('/v1/krea2/review', h_review),
        web.post('/v1/krea2/review/verdict', h_review_verdict),
        web.post('/v1/krea2/review/finalize', h_review_finalize),
        web.post('/v1/krea2/review/cancel', h_review_cancel),
        web.get('/v1/krea2/pending', h_pending),
        web.post('/v1/krea2/select', h_select),
        web.post('/v1/krea2/bulk_save', h_bulk_save),
        web.get('/v1/krea2/images/{sid}', h_image),
        web.get('/v1/krea2/images/{sid}/thumb.jpg', h_image_thumb),
    ])
    return app
