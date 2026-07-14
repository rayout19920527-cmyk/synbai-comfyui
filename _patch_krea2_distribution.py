# -*- coding: utf-8 -*-
"""
_gen_unified_bridge.py の KREA2_ENGINE に対する Krea2 エンジン側の同等修正:
  Fix1: 確定配分モード prompt_pool + count_per_prompt（各シチュを N 枚ずつ）
  Fix2: 生成前に必ず一言返す（preamble 必須化）+ preamble 空時の締めフォールバック
（Krea2 chat_turn_krea2 には base のような「5周警告誤発火」バグは無い）
"""
import ast

GEN = '_gen_unified_bridge.py'
t = open(GEN, encoding='utf-8').read()
orig = t


def rep(old, new, label, n=1):
    global t
    cnt = t.count(old)
    assert cnt == n, f'[{label}] 期待 {n} 回 != 実際 {cnt} 回'
    t = t.replace(old, new)
    print(f'  ✓ {label}')


# ── E1a: _CHAT_SYSTEM_KREA2 に【返事の鉄則】を追加 ──
rep(
    "    '・おまかせ → 季節連動 + 売れ筋ガイドから選び、選択理由を 1 行で先に伝えて即実行。\\n'\n"
    "    '\\n'\n"
    "    '【count の判断指針】\\n'\n",
    "    '・おまかせ → 季節連動 + 売れ筋ガイドから選び、選択理由を 1 行で先に伝えて即実行。\\n'\n"
    "    '\\n'\n"
    "    '【返事の鉄則（必読・最優先）】\\n'\n"
    "    '・generate_krea2 を呼ぶ前に、必ず短い相棒コメント（1 行・日本語）を本文として書いてから tool_call を出す。例: 「ナース5枚いっとく！」。\\n'\n"
    "    '・本文ゼロで tool_call だけを返さない（返事が届かず「無視された/いきなり生成された」と感じさせる）。\\n'\n"
    "    '・複数シチュ・確定配分・大量枚数のときは、何をどう決めたか（シチュ数・各何枚・テーマ）を一言で伝えてから生成する。\\n'\n"
    "    '\\n'\n"
    "    '【count の判断指針】\\n'\n",
    'E1a _CHAT_SYSTEM_KREA2 返事の鉄則',
)

# ── E1b: 【count の判断指針】に per-シチュ固定枚数ルール追加 ──
rep(
    "    '・テーマ固定＋枚数指定 → 指定数をそのまま使う。\\n'\n"
    "    '・大量生成（count >= 10）→ max 200。\\n'\n",
    "    '・テーマ固定＋枚数指定 → 指定数をそのまま使う。\\n'\n"
    "    '・「各シチュ N 枚ずつ」「7 種類の衣装で各 3 枚」のようにシチュ/衣装ごとに固定枚数を指示されたら → prompt_pool=各シチュの自然文プロンプトのリスト, count_per_prompt=N（count は無視）。総枚数=prompt_pool件数×N（例: 7シチュ各3枚 → prompt_pool=7件, count_per_prompt=3, 計21枚）。各シチュ確定 N 枚が出る。\\n'\n"
    "    '・大量生成（count >= 10）→ max 200。\\n'\n",
    'E1b _CHAT_SYSTEM_KREA2 per-situation rule',
)

# ── E2a: _KREA2_TOOL_XML generate_krea2 に prompt_pool / count_per_prompt 追加 ──
rep(
    "    '    <parameter><name>height</name><type>integer</type><required>false</required><description>高さpx（既定1536、横長は1024）</description></parameter>\\n'\n"
    "    '  </parameters>\\n'\n"
    "    '</tool>\\n'\n"
    "    '<tool>\\n'\n"
    "    '  <name>set_tuning</name>\\n'\n",
    "    '    <parameter><name>height</name><type>integer</type><required>false</required><description>高さpx（既定1536、横長は1024）</description></parameter>\\n'\n"
    "    '    <parameter><name>prompt_pool</name><type>array</type><required>false</required><description>「各シチュN枚ずつ」用。各シチュの英語自然文プロンプトのリスト（最大30件）。count_per_prompt と併用。</description></parameter>\\n'\n"
    "    '    <parameter><name>count_per_prompt</name><type>integer</type><required>false</required><description>確定配分。prompt_pool の各要素をちょうどこの枚数ずつ生成（総枚数=prompt_pool件数×この値、count は無視）。0/未指定で無効。</description></parameter>\\n'\n"
    "    '  </parameters>\\n'\n"
    "    '</tool>\\n'\n"
    "    '<tool>\\n'\n"
    "    '  <name>set_tuning</name>\\n'\n",
    'E2a _KREA2_TOOL_XML prompt_pool/count_per_prompt',
)

# ── E2b: _KREA2_TOOL_XML ヘッダに preamble 必須を追加 ──
rep(
    "    'CRITICAL: you MUST wrap every tool call in <tool_call> and </tool_call> tags.\\n'\n"
    "    'do NOT present A/B/C proposals — immediately call generate_krea2.\\n'\n"
    "    'max count=200 per call.\\n'\n",
    "    'CRITICAL: you MUST wrap every tool call in <tool_call> and </tool_call> tags.\\n'\n"
    "    'do NOT present A/B/C proposals — immediately call generate_krea2.\\n'\n"
    "    'MANDATORY: before the <tool_call> block you MUST first write one short casual Japanese one-liner that acknowledges the request and states what you decided (theme / count / distribution) — e.g. 「ナース5枚いっとく！」. NEVER emit a bare <tool_call> with no preceding text (the user would get no reply).\\n'\n"
    "    'max count=200 per call.\\n'\n",
    'E2b _KREA2_TOOL_XML preamble mandatory',
)

# ── E2c: few-shot に「各シチュN枚ずつ」実例を追加（末尾の </tool_call> + ) を置換） ──
rep(
    "    '</tool_call>\\n'\n"
    ")\n",
    "    '</tool_call>\\n\\n'\n"
    "    'Example (各シチュ2枚ずつ・3シチュ=6枚 → prompt_pool + count_per_prompt を使う):\\n'\n"
    "    '3シチュを各2枚ずつ、計6枚いくね！\\n'\n"
    "    '<tool_call>\\n'\n"
    "    '{\"name\": \"generate_krea2\", \"arguments\": {\"count_per_prompt\": 2, \"scene_type\": \"solo\", \"prompt_pool\": [\"A youthful young Japanese girl in a deep indigo cotton yukata with a crimson silk obi, on a wooden engawa veranda at dusk, warm paper-lantern light, photorealistic, realistic skin texture\", \"A youthful young Japanese girl in a white polyester nurse scrub top and straight-cut trousers, in a modern Japanese hospital hallway, soft fluorescent light, photorealistic, realistic pores\", \"A youthful young Japanese girl in a tailored charcoal wool blazer over a cream silk blouse and pencil skirt, in a Marunouchi office overlooking Tokyo station at dusk, photorealistic, natural daylight\"]}}\\n'\n"
    "    '</tool_call>\\n'\n"
    ")\n",
    'E2c _KREA2_TOOL_XML per-situation few-shot',
)

# ── E3: chat_turn_krea2 の generate_krea2 ディスパッチを prompt_pool 対応 + 返事フォールバック ──
rep(
    "                    if _name == 'generate_krea2' and _gen_calls < 1:\n"
    "                        _gen_calls += 1\n"
    "                        _prompt = _args.get('prompt', user_text)\n"
    "                        _count = max(1, min(200, int(_args.get('count', 1))))\n"
    "                        _scene = _args.get('scene_type', 'solo')\n"
    "                        _w = int(_args.get('width', 1024))\n"
    "                        _h = int(_args.get('height', 1536))\n"
    "\n"
    "                        if visible_text:\n"
    "                            await channel.send(visible_text[:1900])\n"
    "\n"
    "                        _results = []\n"
    "                        for _gi in range(_count):\n"
    "                            try:\n"
    "                                _res = await asyncio.to_thread(\n"
    "                                    generate_krea2_discord, _prompt, width=_w, height=_h,\n"
    "                                    scene_type=_scene,\n"
    "                                    face_lora=_engine_face_lora(channel_id, 'krea2'),\n"
    "                                    tuning=_get_effective_tuning(channel_id),\n"
    "                                    ckpt_override=_get_krea2_checkpoint(channel_id)\n"
    "                                )\n"
    "                                _results.append(_res)\n"
    "                                add_good_example_krea2(_prompt, _scene)\n"
    "                            except Exception as _gen_err:\n"
    "                                print(traceback.format_exc(), flush=True)\n"
    "                                await channel.send(f'Krea2 生成失敗 [{_gi+1}/{_count}]: {str(_gen_err)[:400]}')\n"
    "\n"
    "                        if _results:\n"
    "                            try:\n"
    "                                await _post_generation_pipeline(channel, channel_id, _results, 'krea2')\n"
    "                            except Exception:\n"
    "                                for _r in _results:\n"
    "                                    for _fp in _r.get('files', []):\n"
    "                                        if os.path.exists(_fp):\n"
    "                                            await channel.send(file=discord.File(_fp))\n"
    "\n"
    "                        hist.append({'role': 'tool', 'tool_call_id': _tc_id,\n"
    "                                     'content': f'生成完了: {len(_results)} 枚'})\n",
    "                    if _name == 'generate_krea2' and _gen_calls < 1:\n"
    "                        _gen_calls += 1\n"
    "                        _prompt = _args.get('prompt', user_text)\n"
    "                        _scene = _args.get('scene_type', 'solo')\n"
    "                        _w = int(_args.get('width', 1024))\n"
    "                        _h = int(_args.get('height', 1536))\n"
    "                        # 確定配分モード: prompt_pool の各要素を count_per_prompt 枚ずつ\n"
    "                        _ppool = _args.get('prompt_pool') or []\n"
    "                        _cpp = int(_args.get('count_per_prompt', 0) or 0)\n"
    "                        if _ppool and _cpp > 0:\n"
    "                            _prompt_jobs = [str(_p) for _p in _ppool for _ in range(_cpp)]\n"
    "                        else:\n"
    "                            _count = max(1, min(200, int(_args.get('count', 1))))\n"
    "                            _prompt_jobs = [_prompt] * _count\n"
    "                        _prompt_jobs = _prompt_jobs[:200]\n"
    "                        _total_k2 = len(_prompt_jobs)\n"
    "\n"
    "                        if visible_text:\n"
    "                            await channel.send(visible_text[:1900])\n"
    "\n"
    "                        _results = []\n"
    "                        for _gi, _pj in enumerate(_prompt_jobs):\n"
    "                            try:\n"
    "                                _res = await asyncio.to_thread(\n"
    "                                    generate_krea2_discord, _pj, width=_w, height=_h,\n"
    "                                    scene_type=_scene,\n"
    "                                    face_lora=_engine_face_lora(channel_id, 'krea2'),\n"
    "                                    tuning=_get_effective_tuning(channel_id),\n"
    "                                    ckpt_override=_get_krea2_checkpoint(channel_id)\n"
    "                                )\n"
    "                                _results.append(_res)\n"
    "                                add_good_example_krea2(_pj, _scene)\n"
    "                            except Exception as _gen_err:\n"
    "                                print(traceback.format_exc(), flush=True)\n"
    "                                await channel.send(f'Krea2 生成失敗 [{_gi+1}/{_total_k2}]: {str(_gen_err)[:400]}')\n"
    "\n"
    "                        if _results:\n"
    "                            try:\n"
    "                                await _post_generation_pipeline(channel, channel_id, _results, 'krea2')\n"
    "                            except Exception:\n"
    "                                for _r in _results:\n"
    "                                    for _fp in _r.get('files', []):\n"
    "                                        if os.path.exists(_fp):\n"
    "                                            await channel.send(file=discord.File(_fp))\n"
    "\n"
    "                        if _results and not visible_text:\n"
    "                            await channel.send('できたよ！上に貼った画像チェックしてみてね 🎨 気になるとこあれば言って。')\n"
    "\n"
    "                        hist.append({'role': 'tool', 'tool_call_id': _tc_id,\n"
    "                                     'content': f'生成完了: {len(_results)} 枚'})\n",
    'E3 chat_turn_krea2 dispatch prompt_pool + reply fallback',
)

assert t != orig
ast.parse(t)  # generator 自体の構文確認
open(GEN, 'w', encoding='utf-8').write(t)
print('✅ _gen_unified_bridge.py パッチ適用 + AST 検証 OK')
