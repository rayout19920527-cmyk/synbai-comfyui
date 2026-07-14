# -*- coding: utf-8 -*-
"""
生成ターン信頼性一括改修（2026-07-02）— base cell5 の Z-Image chat_turn / _execute_tool。

[B1] generate_yahuoku のバリデーション NG（costume_pool / pose_pool / count_per_costume / count）を
     Discord に channel.send してから return（旧: 無言 return で「言い直すと入る」体感）。
[B2] 失敗した generate は _gen_calls_this_turn を消費しない → hop ループが継続し LLM が同一ターン内で自己修正。
[C]  _strip_thinking: 未閉鎖 <think> で応答全体を捨てず、尾部の完結 <tool_call> だけ救出（think 漏れ防止は維持）。
[base A+E] 生成意図リトライを 3 層化（強=ユーザー明示生成語/数量表現 / 弱=カジュアル依頼語 / bot コミット宣言）。
     native FC(grok) では nudge をネイティブ実行指示にし、強シグナルなら forced tool_choice。hermes は XML 指示のまま。
[J]  _progress の event-loop 捕捉修正（worker thread 内 get_event_loop → async 側で get_running_loop を先取り）。

_patch_grok_native_fc.py 流儀: 一意アンカー assert + replace(...,1) + 書き戻し + 再ロード ast.parse + マーカー assert。
generator アンカー（_HEAVY_TOOLS 行 / 'chat_history': hist, 行 / _make_yahuoku_wf( 呼び出し / _DEFAULT_LLM_KEY 行 /
'model_key': ... 行）は一切触らない。
"""
import json, ast

NB = 'synbai_discord_bridge.ipynb'
nb = json.load(open(NB, encoding='utf-8'))

# cell5 を _execute_tool + chat_turn の存在で特定（インデックス直書きに頼らない）
_ci = None
for i, c in enumerate(nb['cells']):
    if c['cell_type'] == 'code':
        s = ''.join(c['source'])
        if 'def chat_turn(' in s and 'async def _execute_tool(' in s:
            _ci = i
            break
assert _ci is not None, 'cell5（chat_turn + _execute_tool）が見つからない'
cell = nb['cells'][_ci]
src = ''.join(cell['source'])

# ── [B1-1] costume_pool バリデーション ──
B11_OLD = "            if not (1 <= len(costume_pool) <= 30):\n                return f'❌ costume_pool は 1〜30 件（受信: {len(costume_pool)}）'\n"
B11_NEW = ("            if not (1 <= len(costume_pool) <= 30):\n"
           "                _err = f'❌ costume_pool は 1〜30 件（受信: {len(costume_pool)}）'\n"
           "                await channel.send(_err)\n"
           "                return _err\n")
assert src.count(B11_OLD) == 1, 'B1-1 anchor 不一致/一意でない'
src = src.replace(B11_OLD, B11_NEW, 1)

# ── [B1-2] pose_pool バリデーション ──
B12_OLD = "            if not (1 <= len(pose_pool) <= 30):\n                return f'❌ pose_pool は 1〜30 件（受信: {len(pose_pool)}）'\n"
B12_NEW = ("            if not (1 <= len(pose_pool) <= 30):\n"
           "                _err = f'❌ pose_pool は 1〜30 件（受信: {len(pose_pool)}）'\n"
           "                await channel.send(_err)\n"
           "                return _err\n")
assert src.count(B12_OLD) == 1, 'B1-2 anchor 不一致/一意でない'
src = src.replace(B12_OLD, B12_NEW, 1)

# ── [B1-3] count_per_costume 有効総枚数バリデーション ──
B13_OLD = "                if not (1 <= _eff_total <= 200):\n                    return (f'❌ 各シチュ {cpc} 枚 × {len(costume_pool)} シチュ = {_eff_total} 枚は範囲外（1〜200）。シチュ数か枚数を減らしてください。')\n"
B13_NEW = ("                if not (1 <= _eff_total <= 200):\n"
           "                    _err = (f'❌ 各シチュ {cpc} 枚 × {len(costume_pool)} シチュ = {_eff_total} 枚は範囲外（1〜200）。シチュ数か枚数を減らしてください。')\n"
           "                    await channel.send(_err)\n"
           "                    return _err\n")
assert src.count(B13_OLD) == 1, 'B1-3 anchor 不一致/一意でない'
src = src.replace(B13_OLD, B13_NEW, 1)

# ── [B1-4] count バリデーション（return 行全体で一意化） ──
B14_OLD = "                if not (1 <= count <= 200):\n                    return f'❌ count は 1〜200（受信: {count}）。200 を超える場合は次ターンで分けて指示してください。'\n"
B14_NEW = ("                if not (1 <= count <= 200):\n"
           "                    _err = f'❌ count は 1〜200（受信: {count}）。200 を超える場合は次ターンで分けて指示してください。'\n"
           "                    await channel.send(_err)\n"
           "                    return _err\n")
assert src.count(B14_OLD) == 1, 'B1-4 anchor 不一致/一意でない'
src = src.replace(B14_OLD, B14_NEW, 1)

# ── [J] _progress の event-loop 捕捉修正 ──
J_OLD = ("            def _progress(done, total):\n"
         "                import asyncio as _aio_p\n"
         "                try:\n"
         "                    _loop = _aio_p.get_event_loop()\n"
         "                    _aio_p.run_coroutine_threadsafe(\n"
         "                        channel.send(f'⏳ {done}/{total} 完了'),\n"
         "                        _loop\n"
         "                    )\n"
         "                except Exception:\n"
         "                    pass\n")
J_NEW = ("            _loop_main = _asyncio.get_running_loop()\n"
         "            def _progress(done, total):\n"
         "                try:\n"
         "                    _asyncio.run_coroutine_threadsafe(\n"
         "                        channel.send(f'⏳ {done}/{total} 完了'),\n"
         "                        _loop_main\n"
         "                    )\n"
         "                except Exception:\n"
         "                    pass\n")
assert src.count(J_OLD) == 1, 'J anchor 不一致/一意でない'
src = src.replace(J_OLD, J_NEW, 1)

# ── [C] _strip_thinking の tool_call 救出（_re エイリアス使用） ──
C_OLD = ("def _strip_thinking(text: str) -> str:\n"
         '    """Hermes 4 の <think>...</think> ブロックを除去。閉じタグ欠落時は <think> 以降を全部捨てる。"""\n'
         "    text = _re.sub(r'<think>.*?</think>', '', text, flags=_re.DOTALL)\n"
         "    text = _re.sub(r'<think>.*$', '', text, flags=_re.DOTALL)\n"
         "    return text.strip()\n")
C_NEW = ("def _strip_thinking(text: str) -> str:\n"
         '    """<think>...</think> を除去。閉じタグ欠落時は <think> 以降を捨てるが、\n'
         '    尾部に完結した <tool_call> ブロックがあればそれだけ救出する（think 漏れ防止は維持）。"""\n'
         "    text = _re.sub(r'<think>.*?</think>', '', text, flags=_re.DOTALL)\n"
         "    _i = text.find('<think>')\n"
         "    if _i != -1:\n"
         "        _salvaged = _re.findall(r'<tool_call>\\s*.*?\\s*</tool_call>', text[_i:], flags=_re.DOTALL)\n"
         "        text = text[:_i] + ('\\n'.join(_salvaged) if _salvaged else '')\n"
         "    return text.strip()\n")
assert src.count(C_OLD) == 1, 'C anchor 不一致/一意でない'
src = src.replace(C_OLD, C_NEW, 1)

# ── [A+E init] _force_gen_tool 初期化（_gen_calls_this_turn = 0 直後） ──
INIT_OLD = ("        _native_fc = (_model_key == 'grok')  # xai は tools 対応。hermes(openrouter) は 404 なので XML のまま\n"
            "        _gen_calls_this_turn = 0\n"
            "        _visible_sent = False\n")
INIT_NEW = ("        _native_fc = (_model_key == 'grok')  # xai は tools 対応。hermes(openrouter) は 404 なので XML のまま\n"
            "        _gen_calls_this_turn = 0\n"
            "        _force_gen_tool = False\n"
            "        _visible_sent = False\n")
assert src.count(INIT_OLD) == 1, 'A+E init anchor 不一致/一意でない'
src = src.replace(INIT_OLD, INIT_NEW, 1)

# ── [E] forced tool_choice（native 時のみ、強シグナルで generate_yahuoku を強制） ──
E_OLD = ("                if _native_fc:\n"
         "                    _create_kw['tools'] = _NL_TOOLS\n"
         "                    _create_kw['tool_choice'] = 'auto'\n")
E_NEW = ("                if _native_fc:\n"
         "                    _create_kw['tools'] = _NL_TOOLS\n"
         "                    _create_kw['tool_choice'] = ({'type': 'function', 'function': {'name': 'generate_yahuoku'}} if _force_gen_tool else 'auto')\n"
         "                    _force_gen_tool = False\n")
assert src.count(E_OLD) == 1, 'E anchor 不一致/一意でない'
src = src.replace(E_OLD, E_NEW, 1)

# ── [A] 生成意図リトライの 3 層化 ──
A_OLD = ("                else:\n"
         "                    _gen_kw = ['生成', '作成', '枚', 'generate', 'いっとく', '実行', 'いくよ', 'いきます']\n"
         "                    if _hop < 2 and _gen_calls_this_turn == 0 and any(k in visible_text for k in _gen_kw):\n"
         "                        _get_history(channel_id).append({\n"
         "                            'role': 'user',\n"
         "                            'content': ('⚠️ tool_call が出力されていません。generate_yahuoku を '\n"
         "                                        '<tool_call>{\"name\":\"generate_yahuoku\",\"arguments\":{...}}</tool_call> '\n"
         "                                        'で呼んでください。テキストだけの「生成します」は無効です。'),\n"
         "                        })\n"
         "                        continue\n"
         "                return\n")
A_NEW = ("                else:\n"
         "                    # 生成意図リトライ（3層）: 強=ユーザー明示生成語/数量表現→_hop<2、弱/bot宣言→_hop==0の1回のみ\n"
         "                    _gen_kw_strong = ['生成', '作成', '描いて', '描く', '作って', '出して', 'いっとく']\n"
         "                    _gen_strong = (any(_k in user_text for _k in _gen_kw_strong)\n"
         "                                   or bool(_re.search(r'\\d+\\s*(枚|個|つ|点|種|パターン|案|セット)', user_text)))\n"
         "                    _gen_kw_soft = ['ちょうだい', '頂戴', 'ください', '欲しい', 'ほしい', '見せて', 'みせて', 'おまかせ', 'お任せ', 'いろいろ', '色々', '頼む', 'たのむ']\n"
         "                    _gen_soft = any(_k in user_text for _k in _gen_kw_soft)\n"
         "                    _bot_commit = (_hop == 0 and bool(_re.search(r'(いっとく|いくよ|いきます|生成する|生成しま|作るね|作っちゃう|出すね|いっちゃう)', visible_text or '')))\n"
         "                    if _gen_calls_this_turn == 0 and ((_gen_strong and _hop < 2) or ((_gen_soft or _bot_commit) and _hop == 0)):\n"
         "                        _force_gen_tool = _gen_strong and _native_fc\n"
         "                        if _native_fc:\n"
         "                            _nudge = '⚠️ いまの応答は本文だけで、画像は1枚も生成されていません（キューにも入っていない）。今すぐ generate_yahuoku ツールをネイティブのツール呼び出しで実行してください。テキストの「生成します」は無効です。'\n"
         "                        else:\n"
         "                            _nudge = ('⚠️ tool_call が出力されていません。今すぐ generate_yahuoku を厳密に '\n"
         "                                      '<tool_call>{\"name\":\"generate_yahuoku\",\"arguments\":{...}}</tool_call> '\n"
         "                                      'の形式で出力してください。本文は最大1行。テキストだけの「生成します」は無効です。')\n"
         "                        if not _gen_strong:\n"
         "                            _nudge += ' 画像生成の依頼でない場合のみ、この指示は無視して普通に返答してください。'\n"
         "                        _get_history(channel_id).append({'role': 'user', 'content': _nudge})\n"
         "                        continue\n"
         "                return\n")
assert src.count(A_OLD) == 1, 'A anchor 不一致/一意でない'
src = src.replace(A_OLD, A_NEW, 1)

# ── [B2] 失敗した generate はスロット非消費 ──
B2_OLD = ("                        result = await _execute_tool(call['name'], params, channel, channel_id)\n"
          "                        if call['name'] == 'generate_yahuoku':\n"
          "                            _gen_calls_this_turn += 1\n")
B2_NEW = ("                        result = await _execute_tool(call['name'], params, channel, channel_id)\n"
          "                        if call['name'] == 'generate_yahuoku' and not (isinstance(result, str) and (result.startswith('❌') or result.startswith('generate_yahuoku エラー'))):\n"
          "                            _gen_calls_this_turn += 1\n")
assert src.count(B2_OLD) == 1, 'B2 anchor 不一致/一意でない'
src = src.replace(B2_OLD, B2_NEW, 1)

cell['source'] = [src]
json.dump(nb, open(NB, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

# ── 検証 ──
nb2 = json.load(open(NB, encoding='utf-8'))
src2 = ''.join(nb2['cells'][_ci]['source'])
ast.parse(src2)
assert '_force_gen_tool = False' in src2
assert "_gen_kw_strong = ['生成', '作成', '描いて', '描く', '作って', '出して', 'いっとく']" in src2
assert "r'<tool_call>\\s*.*?\\s*</tool_call>'" in src2
assert '_loop_main = _asyncio.get_running_loop()' in src2
assert 'run_coroutine_threadsafe' in src2
assert "await channel.send(_err)" in src2
assert "result.startswith('generate_yahuoku エラー')" in src2
assert "{'type': 'function', 'function': {'name': 'generate_yahuoku'}}" in src2
# generator アンカーが byte-present であること
assert "_HEAVY_TOOLS = {'generate_yahuoku', 'bulk_mosaic'}" in src2
assert "            'chat_history': hist,\n" in src2
assert "'model_key': {str(k): v for k, v in _model_key_by_channel.items()}," in src2
assert "_DEFAULT_LLM_KEY" in src2
assert "tuning=_eff, control_image=_get_pose(channel_id))" in src2
print(f'OK: _patch_turn_reliability applied to cell{_ci} (B1/B2/C/J/A+E)')
