# -*- coding: utf-8 -*-
"""
Grok(xai) ネイティブ function-calling パッチ（2026-07-01）— base cell5 の Z-Image chat_turn。
hermes(openrouter) は tools 非対応(404)なので XML 維持。grok(xai) のときだけ tools= を渡し
message.tool_calls を直接 parse する。判定は _resolve_llm の graceful fallback 後の実 key(_model_key)。
Krea2 側は _gen_unified_bridge.py に別途実装。
"""
import json, ast

NB = 'synbai_discord_bridge.ipynb'
nb = json.load(open(NB, encoding='utf-8'))
cell = nb['cells'][5]
src = ''.join(cell['source'])

# ── R1: _to_hermes_messages に include_tools_xml 引数 ──
R1_OLD = (
    "def _to_hermes_messages(history: list, system_prompt: str) -> list:\n"
    "    msgs = [{'role': 'system', 'content': _TOOLS_XML + '\\n\\n' + system_prompt}]\n"
)
R1_NEW = (
    "def _to_hermes_messages(history: list, system_prompt: str, include_tools_xml: bool = True) -> list:\n"
    "    msgs = [{'role': 'system', 'content': (_TOOLS_XML + '\\n\\n' if include_tools_xml else '') + system_prompt}]\n"
)
assert R1_OLD in src, 'R1 anchor 不一致'
src = src.replace(R1_OLD, R1_NEW, 1)

# ── R2: _native_fc フラグ（resolve 直後） ──
R2_OLD = (
    "client, _model, _model_key, _model_label = _resolve_llm(channel_id)\n"
    "        _gen_calls_this_turn = 0\n"
)
R2_NEW = (
    "client, _model, _model_key, _model_label = _resolve_llm(channel_id)\n"
    "        _native_fc = (_model_key == 'grok')  # xai は tools 対応。hermes(openrouter) は 404 なので XML のまま\n"
    "        _gen_calls_this_turn = 0\n"
)
assert R2_OLD in src, 'R2 anchor 不一致'
src = src.replace(R2_OLD, R2_NEW, 1)

# ── R3a: create（native 時のみ tools=） ──
R3a_OLD = (
    "            hermes_msgs = _to_hermes_messages(_get_history(channel_id), _full_system)\n"
    "\n"
    "            try:\n"
    "                resp = await _asyncio.to_thread(\n"
    "                    client.chat.completions.create,\n"
    "                    model=_model,\n"
    "                    max_tokens=8192,\n"
    "                    temperature=0.7,\n"
    "                    messages=hermes_msgs,\n"
    "                )\n"
)
R3a_NEW = (
    "            hermes_msgs = _to_hermes_messages(_get_history(channel_id), _full_system, include_tools_xml=not _native_fc)\n"
    "\n"
    "            try:\n"
    "                _create_kw = dict(model=_model, max_tokens=8192, temperature=0.7, messages=hermes_msgs)\n"
    "                if _native_fc:\n"
    "                    _create_kw['tools'] = _NL_TOOLS\n"
    "                    _create_kw['tool_choice'] = 'auto'\n"
    "                resp = await _asyncio.to_thread(lambda: client.chat.completions.create(**_create_kw))\n"
)
assert R3a_OLD in src, 'R3a anchor 不一致'
src = src.replace(R3a_OLD, R3a_NEW, 1)

# ── R3b: parse（native 時は message.tool_calls を既存形状 {id,name,arguments_str} に正規化） ──
R3b_OLD = "            parsed_calls, parse_errors = _parse_hermes_tool_calls(clean_content)\n"
R3b_NEW = (
    "            _msg_obj = resp.choices[0].message\n"
    "            if _native_fc and getattr(_msg_obj, 'tool_calls', None):\n"
    "                parsed_calls, parse_errors = [], []\n"
    "                for _tc in _msg_obj.tool_calls:\n"
    "                    try:\n"
    "                        parsed_calls.append({'id': (getattr(_tc, 'id', None) or ('call_' + _secrets_hermes.token_hex(6))), 'name': _tc.function.name, 'arguments_str': (_tc.function.arguments or '{}')})\n"
    "                    except Exception as _pe:\n"
    "                        parse_errors.append(str(_pe))\n"
    "            else:\n"
    "                parsed_calls, parse_errors = _parse_hermes_tool_calls(clean_content)\n"
)
assert src.count(R3b_OLD) == 1, 'R3b anchor 一意でない'
src = src.replace(R3b_OLD, R3b_NEW, 1)

cell['source'] = [src]
json.dump(nb, open(NB, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

# 検証
nb2 = json.load(open(NB, encoding='utf-8'))
src2 = ''.join(nb2['cells'][5]['source'])
ast.parse(src2)
assert "_native_fc = (_model_key == 'grok')" in src2
assert "_create_kw['tools'] = _NL_TOOLS" in src2
assert "if _native_fc and getattr(_msg_obj, 'tool_calls', None):" in src2
assert "include_tools_xml: bool = True" in src2
print('OK: Z-Image chat_turn native FC patch applied')
