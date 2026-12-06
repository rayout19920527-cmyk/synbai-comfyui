# -*- coding: utf-8 -*-
"""base `synbai_discord_bridge.ipynb` の z_image `_execute_tool` に「嘘の成功」是正を移植（2026-08-17 Phase 2）。

背景: Krea2 には 2026-08-17 P2 で入れた正直化が z_image にほぼ未移植だった。
`set_checkpoint` は実機で暴走を起こした `set_tuning` と**構造が同一**（無効入力を成功と誤報 →
LLM が別名でリトライ → 暴走）。監査（サブエージェント）で file:行 付きに特定した分を塞ぐ。

A1 set_checkpoint     : 一覧が空でも実ファイルで検証・空名を弾く・失敗時は有効値を返す・全例外捕捉
A2 run_market_research: `_create_sub_agent` の戻り値を検査してから「開始しました」
A3 cancel_queue       : 2 つの POST の resp.ok を見る
A4 bulk_delete        : fail_count を返す
A5 bulk_save          : `_save_approved` が falsy を返した分を fail に計上（ok/fail どちらにも入らず枚数が消えていた）
A8 set_lora_strength  : node_id の実在を検証（不正値で以後の全生成が KeyError になるのを防ぐ）
D5 generate_yahuoku   : 成否を文字列プレフィックス判定から外し、**0 枚は失敗**として扱う
  + ask_clarification / select_matching を Krea2 と同じ正直化

真実のソース=base。`_gen_unified_bridge.py` 再生成で unified へ伝播
（`_execute_tool` 内の各ハンドラは generator の repl_once アンカーに含まれないことを grep で確認済み）。
"""
import ast
import json

P = 'synbai_discord_bridge.ipynb'
nb = json.load(open(P, encoding='utf-8-sig'))


def cell_join(i):
    return ''.join(nb['cells'][i]['source'])


def set_cell(i, s):
    nb['cells'][i]['source'] = s.splitlines(keepends=True)


def repl(i, old, new, tag):
    s = cell_join(i)
    n = s.count(old)
    assert n == 1, f'[{tag}] cell{i}: 期待1件だが{n}件: {old[:70]!r}'
    set_cell(i, s.replace(old, new))
    print(f'  OK [{tag}]')


C = 5   # _execute_tool / _post_generation_pipeline は cell5

# ───────────────────────── A8 set_lora_strength ─────────────────────────
repl(C, """        if tool_name == 'set_lora_strength':
            nid = str(params['node_id'])
            _get_lora_overrides(channel_id)[f'{nid}.strength_model'] = float(params['strength_model'])
            _get_lora_overrides(channel_id)[f'{nid}.strength_clip']  = float(params['strength_clip'])
            await channel.send(
                f'⚙️ LoRA node {nid}: model={params["strength_model"]} / clip={params["strength_clip"]}'
            )
            _mark_session_dirty()
            return f'LoRA node {nid} strength 上書き完了'""",
     """        if tool_name == 'set_lora_strength':
            # 【2026-08-17 A8】node_id を検証せずに「上書き完了」を返していた。存在しない node を
            #   渡されると _submit_workflow の wf[nid]['inputs'][iname] で KeyError になり、
            #   以後この チャンネルの全生成が落ちるのに「設定は成功」ログに隠れる。
            nid = str(params.get('node_id', '')).strip()
            _known_nodes = ('33', '46', '48', '49')   # LoRA チェーンのノード（cell4 の WF と対応）
            if nid not in _known_nodes:
                _err = f'❌ 不明な node_id: {nid or "(空)"}。指定できるのは {", ".join(_known_nodes)} です'
                await channel.send(_err)
                return _err
            try:
                _sm = float(params['strength_model'])
                _sc = float(params['strength_clip'])
            except Exception as _e:
                _err = f'❌ strength の値が不正です: {_e}'
                await channel.send(_err)
                return _err
            _get_lora_overrides(channel_id)[f'{nid}.strength_model'] = _sm
            _get_lora_overrides(channel_id)[f'{nid}.strength_clip']  = _sc
            await channel.send(f'⚙️ LoRA node {nid}: model={_sm} / clip={_sc}')
            _mark_session_dirty()
            return f'LoRA node {nid} strength 上書き完了 (model={_sm}, clip={_sc})'""",
     'A8 set_lora_strength')

# ───────────────────────── A2 run_market_research ─────────────────────────
repl(C, """            _task_id = _create_sub_agent('market_research', _run_market_research(force=_force), channel_id)
            await channel.send(f'🔍 市場リサーチを開始しました（タスク: {_task_id}）。数分かかります。完了後に自動反映されます。')
            return (f'市場リサーチ開始（バックグラウンド）: {_task_id}。'""",
     """            # 【2026-08-17 A2】戻り値を検査せず「開始しました」と断言していた（Krea2 は修正済み）
            try:
                _task_id = _create_sub_agent('market_research', _run_market_research(force=_force), channel_id)
            except Exception as _e:
                _err = f'❌ 市場リサーチの起動に失敗しました: {_e}'
                await channel.send(_err)
                return _err
            if not _task_id:
                _err = '❌ 市場リサーチを起動できませんでした（タスク ID が返りませんでした）'
                await channel.send(_err)
                return _err
            await channel.send(f'🔍 市場リサーチを開始しました（タスク: {_task_id}）。数分かかります。完了後に自動反映されます。')
            return (f'市場リサーチ開始（バックグラウンド）: {_task_id}。'""",
     'A2 run_market_research')

# ───────────────────────── A1 set_checkpoint ─────────────────────────
repl(C, """        if tool_name == 'set_checkpoint':
            _name = params.get('name', '')
            if not _name:
                return '❌ name を指定してください'
            _avail = globals().get('AVAILABLE_CKPTS', [])
            if _avail and _name not in _avail:
                return f'❌ 不明なチェックポイント: {_name}。利用可能: {", ".join(_avail)}'
            _checkpoint_by_channel[channel_id] = _name
            await channel.send(f'⚙️ チェックポイント → {_name}')
            _mark_session_dirty()
            return f'チェックポイント変更: {_name}'""",
     """        if tool_name == 'set_checkpoint':
            # 【2026-08-17 A1】旧実装は「一覧が空ならガードが丸ごと無効」で架空名でも
            #   「変更しました」と返していた（実機で暴走した set_tuning と構造が同一）。
            #   一覧が空でも実ファイルで検証し、パス区切りを弾き、全例外を捕捉して必ず結果を返す。
            try:
                _name = str(params.get('name', '') or '').strip()
                if not _name or '/' in _name or '\\\\' in _name or _name.startswith('.'):
                    _err = f'❌ チェックポイント名が不正です: {_name or "(空)"}'
                    await channel.send(_err)
                    return _err
                _avail = list(globals().get('AVAILABLE_CKPTS', []) or [])
                _dm_dir = f'{COMFY_DIR}/models/diffusion_models'
                _exists = os.path.exists(f'{_dm_dir}/{_name}')
                if _name not in _avail and not _exists:
                    _hint = ('利用可能: ' + ', '.join(_avail)) if _avail else \\
                            f'{_dm_dir} に .safetensors が見つかりません（配置を確認してください）'
                    _err = f'❌ 不明なチェックポイント: {_name}。{_hint}'
                    await channel.send(_err)
                    return _err
                if _name not in _avail and _exists:
                    # 起動後に Drive へ置いたモデルも選べるようにする（F9 と同方針）
                    _avail.append(_name)
                    globals()['AVAILABLE_CKPTS'] = sorted(set(_avail))
                _checkpoint_by_channel[channel_id] = _name
                await channel.send(f'⚙️ チェックポイント → {_name}')
                _mark_session_dirty()
                return f'チェックポイント変更: {_name}'
            except Exception as _e:
                _err = f'❌ チェックポイント変更に失敗しました: {_e}'
                try:
                    await channel.send(_err)
                except Exception:
                    pass
                return _err""",
     'A1 set_checkpoint')

# ───────────────────────── A3 cancel_queue ─────────────────────────
repl(C, """        if tool_name == 'cancel_queue':
            await _asyncio.to_thread(requests.post, f'http://127.0.0.1:{COMFY_PORT}/queue', json={'clear': True}, timeout=5)
            await _asyncio.to_thread(requests.post, f'http://127.0.0.1:{COMFY_PORT}/interrupt', timeout=5)
            await channel.send('🛑 キューをクリアして現在の生成を中断しました。')
            return 'キュー全クリア + interrupt 完了'""",
     """        if tool_name == 'cancel_queue':
            # 【2026-08-17 A3】resp.ok を見ずに「完了」と返していた
            try:
                _r1 = await _asyncio.to_thread(requests.post, f'http://127.0.0.1:{COMFY_PORT}/queue', json={'clear': True}, timeout=5)
                _r2 = await _asyncio.to_thread(requests.post, f'http://127.0.0.1:{COMFY_PORT}/interrupt', timeout=5)
            except Exception as _e:
                _err = f'❌ ComfyUI に接続できず中断できませんでした: {_e}'
                await channel.send(_err)
                return _err
            _bad = [f'/queue {_r1.status_code}' for _ in (1,) if not _r1.ok] + \\
                   [f'/interrupt {_r2.status_code}' for _ in (1,) if not _r2.ok]
            if _bad:
                _err = '❌ 中断に失敗しました（' + ' / '.join(_bad) + '）'
                await channel.send(_err)
                return _err
            await channel.send('🛑 キューをクリアして現在の生成を中断しました。')
            return 'キュー全クリア + interrupt 完了'""",
     'A3 cancel_queue')

# ───────────────────────── ask_clarification ─────────────────────────
repl(C, """        if tool_name == 'ask_clarification':
            await channel.send(params.get('question', '?'))
            return 'clarification sent'""",
     """        if tool_name == 'ask_clarification':
            # 【2026-08-17】question 欠落時に「?」だけ送って「送信済み」と返していた（無音ターンの元）
            _q = str(params.get('question', '') or '').strip()
            if not _q:
                return '❌ question が空です。ユーザーに尋ねたい内容を入れて再度呼んでください'
            await channel.send(_q[:1900])
            return f'ユーザーに質問しました: {_q[:120]}'""",
     'ask_clarification')

# ───────────────────────── select_matching ─────────────────────────
repl(C, """            matched = await _llm_select_matching(channel_id, query)
            if not matched:
                await channel.send('🔍 マッチする画像が見つかりませんでした')
                return 'マッチなし'""",
     """            # 【2026-08-17】API エラーと「0 件マッチ」が同じ 'マッチなし' で区別できなかった
            _pool_n = len(_get_channel_images(channel_id)) if callable(globals().get('_get_channel_images')) else -1
            matched = await _llm_select_matching(channel_id, query)
            if not matched:
                if _pool_n == 0:
                    await channel.send('🔍 このチャンネルに選択できる画像がありません')
                    return '母数 0 枚（pending 画像なし）＝検索対象が無い'
                await channel.send('🔍 マッチする画像が見つかりませんでした')
                return (f'マッチ 0 枚（母数 {_pool_n} 枚）。'
                        'API エラーの可能性もあるためコンソールログを確認せよ' if _pool_n > 0 else 'マッチなし')""",
     'select_matching')

# ───────────────────────── A5 bulk_save ─────────────────────────
repl(C, """            result = await _bulk_save(channel_id)
            lines  = [f'✅ {result["ok_count"]}/{len(sel)} 枚を保存しました']""",
     """            result = await _bulk_save(channel_id)
            # 【2026-08-17 A5】ok にも fail にも入らない「消えた枚数」を可視化する
            _miss = max(0, len(sel) - int(result.get('ok_count', 0)) - int(result.get('fail_count', 0)))
            lines  = [f'✅ {result["ok_count"]}/{len(sel)} 枚を保存しました']""",
     'A5 bulk_save head')

repl(C, """            if result.get('fail_count'):
                lines.append(f'⚠️ {result["fail_count"]} 枚失敗（コンソールログ参照）')
            summary = '\\n'.join(lines)
            await channel.send(summary)
            return summary""",
     """            if result.get('fail_count'):
                lines.append(f'⚠️ {result["fail_count"]} 枚失敗（コンソールログ参照）')
            if _miss:
                lines.append(f'⚠️ {_miss} 枚は保存先が確定できませんでした（要確認）')
            for _e in (result.get('errors') or [])[:3]:
                lines.append(f'　└ {str(_e)[:160]}')
            summary = '\\n'.join(lines)
            await channel.send(summary)
            return summary""",
     'A5 bulk_save tail')

# ───────────────────────── A4 bulk_delete ─────────────────────────
repl(C, """            result = await _bulk_delete(channel_id, channel)
            await _refresh_status(channel)
            return f'🗑️ {result["ok_count"]} 枚削除完了'""",
     """            result = await _bulk_delete(channel_id, channel)
            await _refresh_status(channel)
            # 【2026-08-17 A4】fail_count を捨てていた（削除できていないのに「完了」）
            _fc = int(result.get('fail_count', 0) or 0)
            if _fc:
                return f'🗑️ {result["ok_count"]} 枚削除 / ⚠️ {_fc} 枚は削除できませんでした（コンソールログ参照）'
            return f'🗑️ {result["ok_count"]} 枚削除完了'""",
     'A4 bulk_delete')

# ───────────────────────── D5 0 枚生成を失敗として扱う ─────────────────────────
repl(C, """    if not flat:
        await channel.send('⚠️ 生成ファイルが見つかりませんでした')
        return f'{label}: 0 ファイル'""",
     """    if not flat:
        await channel.send('⚠️ 生成ファイルが見つかりませんでした')
        # 【2026-08-17 D5】呼び出し側は文字列プレフィックスで成否を判定するため、
        #   0 枚は必ず ❌ で始める（旧実装は '…: 0 ファイル' で成功に化け、
        #   「できたよ！上に貼った画像チェックしてみてね 🎨」が 0 枚でも出ていた）。
        return f'❌ {label}: 生成 0 枚（ファイルが見つかりません）'""",
     'D5 0-file failure')

# ───────────────────────── 検証 + 書き込み ─────────────────────────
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

json.dump(nb, open(P, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('WROTE', P)
