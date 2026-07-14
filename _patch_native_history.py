# -*- coding: utf-8 -*-
"""
native FC(grok) 履歴のネイティブ化 + ペアセーフ trim（2026-07-02）— base cell5 の Z-Image chat_turn。

[D] _to_native_messages(history, system_prompt): native FC 時は OpenAI 形式の tool_calls/tool を
    実形式のまま渡す（XML テキストへフラット化しない）。未応答 tool_call は '(結果なし)' で閉じ、
    孤立 tool は drop するペア整合サニタイザ内蔵（xAI 400 予防）。
    呼び出し分岐: native → _to_native_messages / hermes → 従来 _to_hermes_messages（XML 温存）。
    ランタイムフォールバック: native の create 失敗時、初回だけフラット化履歴（tools= 維持）で 1 回リトライ。
[K] 保存 trim 直後に先頭の孤立 tool を pop（native 化で顕在化する tool ペア分断の予防）。

_patch_grok_native_fc.py 流儀。generator アンカー（'chat_history': hist, 行等）は byte-identical に保つ。
_patch_turn_reliability.py 適用後に実行すること。
"""
import json, ast

NB = 'synbai_discord_bridge.ipynb'
nb = json.load(open(NB, encoding='utf-8'))

_ci = None
for i, c in enumerate(nb['cells']):
    if c['cell_type'] == 'code':
        s = ''.join(c['source'])
        if 'def chat_turn(' in s and 'def _to_hermes_messages(' in s:
            _ci = i
            break
assert _ci is not None, 'cell5（chat_turn + _to_hermes_messages）が見つからない'
cell = nb['cells'][_ci]
src = ''.join(cell['source'])

# ── [D-1] _to_native_messages を _to_hermes_messages の直後に定義（_json_hermes エイリアス使用） ──
D1_OLD = ("        elif role == 'user':\n"
          "            msgs.append({'role': 'user', 'content': m.get('content', '')})\n"
          "    return msgs\n")
D1_NEW = D1_OLD + (
    "\n\n"
    "def _to_native_messages(history: list, system_prompt: str) -> list:\n"
    '    """native FC(grok)用: OpenAI 形式の tool_calls/tool を実形式のまま渡す。\n'
    "    ペア整合サニタイザ内蔵（未応答 tool_call は閉じ、孤立 tool は drop）＝xAI 400 予防。\"\"\"\n"
    "    msgs = [{'role': 'system', 'content': system_prompt}]\n"
    "    _pend = set()\n"
    "    for m in history:\n"
    "        _role = m.get('role')\n"
    "        if _role == 'assistant':\n"
    "            for _id in sorted(_pend):\n"
    "                msgs.append({'role': 'tool', 'tool_call_id': _id, 'content': '(結果なし)'})\n"
    "            _pend = set()\n"
    "            _e = {'role': 'assistant', 'content': m.get('content') or ''}\n"
    "            _tcs = m.get('tool_calls') or []\n"
    "            if _tcs:\n"
    "                _e['tool_calls'] = []\n"
    "                for _tc in _tcs:\n"
    "                    _fn = _tc.get('function', {})\n"
    "                    _args = _fn.get('arguments')\n"
    "                    _e['tool_calls'].append({'id': _tc.get('id', ''), 'type': 'function',\n"
    "                                             'function': {'name': _fn.get('name', ''),\n"
    "                                                          'arguments': (_args if isinstance(_args, str) else _json_hermes.dumps(_args or {}, ensure_ascii=False))}})\n"
    "                _pend = {_tc.get('id', '') for _tc in _tcs}\n"
    "            msgs.append(_e)\n"
    "        elif _role == 'tool':\n"
    "            if m.get('tool_call_id') in _pend:\n"
    "                msgs.append({'role': 'tool', 'tool_call_id': m['tool_call_id'], 'content': str(m.get('content') or '')})\n"
    "                _pend.discard(m['tool_call_id'])\n"
    "        elif _role == 'user':\n"
    "            for _id in sorted(_pend):\n"
    "                msgs.append({'role': 'tool', 'tool_call_id': _id, 'content': '(結果なし)'})\n"
    "            _pend = set()\n"
    "            msgs.append({'role': 'user', 'content': m.get('content', '')})\n"
    "    for _id in sorted(_pend):\n"
    "        msgs.append({'role': 'tool', 'tool_call_id': _id, 'content': '(結果なし)'})\n"
    "    return msgs\n")
assert src.count(D1_OLD) == 1, 'D1 anchor 不一致/一意でない'
src = src.replace(D1_OLD, D1_NEW, 1)

# ── [D-2] 呼び出し分岐（native → _to_native_messages / hermes → 従来）+ per-hop リトライフラグ ──
D2_OLD = "            hermes_msgs = _to_hermes_messages(_get_history(channel_id), _full_system, include_tools_xml=not _native_fc)\n"
D2_NEW = ("            if _native_fc:\n"
          "                hermes_msgs = _to_native_messages(_get_history(channel_id), _full_system)\n"
          "            else:\n"
          "                hermes_msgs = _to_hermes_messages(_get_history(channel_id), _full_system, include_tools_xml=True)\n"
          "            _native_retry_done = False\n")
assert src.count(D2_OLD) == 1, 'D2 anchor 不一致/一意でない'
src = src.replace(D2_OLD, D2_NEW, 1)

# ── [D-3] ランタイムフォールバック（native の create 失敗時、初回だけフラット化で 1 回リトライ） ──
D3_OLD = ("            except Exception as e:\n"
          "                await channel.send(f'❌ {_model_label} 呼び出しエラー: {str(e)[:400]}')\n"
          "                _hist = _get_history(channel_id)\n"
          "                if _hist and _hist[-1].get('role') == 'user':\n"
          "                    _hist.pop()\n"
          "                return\n")
D3_NEW = ("            except Exception as e:\n"
          "                if _native_fc and not _native_retry_done:\n"
          "                    _native_retry_done = True\n"
          "                    try:\n"
          "                        _create_kw['messages'] = _to_hermes_messages(_get_history(channel_id), _full_system, include_tools_xml=False)\n"
          "                        resp = await _asyncio.to_thread(lambda: client.chat.completions.create(**_create_kw))\n"
          "                    except Exception as _e2:\n"
          "                        await channel.send(f'❌ {_model_label} 呼び出しエラー: {str(_e2)[:400]}')\n"
          "                        _hist = _get_history(channel_id)\n"
          "                        if _hist and _hist[-1].get('role') == 'user':\n"
          "                            _hist.pop()\n"
          "                        return\n"
          "                else:\n"
          "                    await channel.send(f'❌ {_model_label} 呼び出しエラー: {str(e)[:400]}')\n"
          "                    _hist = _get_history(channel_id)\n"
          "                    if _hist and _hist[-1].get('role') == 'user':\n"
          "                        _hist.pop()\n"
          "                    return\n")
assert src.count(D3_OLD) == 1, 'D3 anchor 不一致/一意でない'
src = src.replace(D3_OLD, D3_NEW, 1)

# ── [K] 保存 trim 直後に先頭孤立 tool を pop（'chat_history': hist, は byte-identical に維持） ──
K_OLD = ("            trimmed = h[-40:] if len(h) > 40 else list(h)\n"
         "            hist[str(cid)] = trimmed\n")
K_NEW = ("            trimmed = h[-40:] if len(h) > 40 else list(h)\n"
         "            while trimmed and trimmed[0].get('role') == 'tool':\n"
         "                trimmed.pop(0)\n"
         "            hist[str(cid)] = trimmed\n")
assert src.count(K_OLD) == 1, 'K anchor 不一致/一意でない'
src = src.replace(K_OLD, K_NEW, 1)

cell['source'] = [src]
json.dump(nb, open(NB, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

# ── 検証 ──
nb2 = json.load(open(NB, encoding='utf-8'))
src2 = ''.join(nb2['cells'][_ci]['source'])
ast.parse(src2)
assert 'def _to_native_messages(history: list, system_prompt: str) -> list:' in src2
assert "hermes_msgs = _to_native_messages(_get_history(channel_id), _full_system)" in src2
assert "_native_retry_done = False" in src2
assert "if _native_fc and not _native_retry_done:" in src2
assert "while trimmed and trimmed[0].get('role') == 'tool':" in src2
# generator アンカーが byte-present であること
assert "            'chat_history': hist,\n" in src2
assert "_HEAVY_TOOLS = {'generate_yahuoku', 'bulk_mosaic'}" in src2
assert "'model_key': {str(k): v for k, v in _model_key_by_channel.items()}," in src2
assert "_DEFAULT_LLM_KEY = 'hermes'" in src2
# script1 のマーカーが残っていること（退行検出）
assert "_force_gen_tool = False" in src2
assert "r'<tool_call>\\s*.*?\\s*</tool_call>'" in src2
print(f'OK: _patch_native_history applied to cell{_ci} (D/K)')
