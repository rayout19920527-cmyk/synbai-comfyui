#!/usr/bin/env python3
"""
パッチ: 大量生成(200枚)対応 + speed_mode + 進捗報告 + Detailer枠消し
対象: synbai_discord_bridge.ipynb (base)

A. count 上限 50→200
B. 進捗報告 progress_fn
C. speed_mode (Detailer スキップ)
D. 大量生成時 Discord 出力最適化
E. Detailer 枠消し (feather 20, force_inpaint=False, noise_mask=False)
"""
import json, sys, ast

NB = 'synbai_discord_bridge.ipynb'
nb = json.load(open(NB, encoding='utf-8'))

def patch(cell_idx, old, new, label=''):
    src = ''.join(nb['cells'][cell_idx]['source'])
    if old not in src:
        print(f'  ❌ NOT FOUND in cell{cell_idx}: {label or old[:60]}')
        sys.exit(1)
    count = src.count(old)
    if count > 1:
        print(f'  ⚠️  MULTIPLE ({count}) in cell{cell_idx}: {label or old[:60]}')
        sys.exit(1)
    src = src.replace(old, new)
    nb['cells'][cell_idx]['source'] = [src]
    print(f'  ✅ cell{cell_idx}: {label or old[:50]}')

def patch_all(cell_idx, old, new, label=''):
    src = ''.join(nb['cells'][cell_idx]['source'])
    count = src.count(old)
    if count == 0:
        print(f'  ❌ NOT FOUND in cell{cell_idx}: {label or old[:60]}')
        sys.exit(1)
    src = src.replace(old, new)
    nb['cells'][cell_idx]['source'] = [src]
    print(f'  ✅ cell{cell_idx}: {label} ({count} occurrences)')

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# A. count 上限 50→200
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
print('\n=== A. count 上限 50→200 ===')

# A1. _NL_TOOLS count.maximum + description (multi-line string)
patch(5,
    "'maximum': 50,\n                        'default': 1,\n                        'description': (\n                            '生成枚数（1〜50）。",
    "'maximum': 200,\n                        'default': 1,\n                        'description': (\n                            '生成枚数（1〜200、50超は speed_mode=1 推奨）。",
    'NL_TOOLS count maximum 50→200')

# A2. _execute_tool count validation
patch(5,
    "if not (1 <= count <= 50):\n                return f'❌ count は 1〜50（受信: {count}）。50 を超える場合は次ターンで分けて指示してください。'",
    "if not (1 <= count <= 200):\n                return f'❌ count は 1〜200（受信: {count}）'",
    '_execute_tool count validation 50→200')

# A3. _CHAT_SYSTEM count range (in tool description)
patch(5,
    "呼び出しは最大 1 回・count は 1〜50。",
    "呼び出しは最大 1 回・count は 1〜200（50超は speed_mode=1 推奨）。",
    '_CHAT_SYSTEM count range')

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# B. 進捗報告 progress_fn
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
print('\n=== B. 進捗報告 progress_fn ===')

# B1. generate_yahuoku signature: add progress_fn=None
patch(5,
    "def generate_yahuoku(variant: int, count: int,\n"
    "                     costume_pool: list, pose_pool: list,\n"
    "                     channel_id: int = 0, scene_type: str = 'solo') -> list:",
    "def generate_yahuoku(variant: int, count: int,\n"
    "                     costume_pool: list, pose_pool: list,\n"
    "                     channel_id: int = 0, scene_type: str = 'solo',\n"
    "                     progress_fn=None) -> list:",
    'generate_yahuoku signature +progress_fn')

# B2. progress_fn call inside loop — insert after results append
# Find the pattern where results are appended and add progress call after
# The loop appends results with something like: results.append({...})
# We need to find the right place. Let me search for the pattern.
src5 = ''.join(nb['cells'][5]['source'])
# Find "results.append(" inside generate_yahuoku
# There should be a block like: results.append({'files': ..., 'seed': ..., ...})
# followed by some code, and we add the progress call after it

# Actually let me find the exact append pattern
idx_gen = src5.find('def generate_yahuoku(')
idx_after_gen = src5.find('\ndef ', idx_gen + 1)
gen_body = src5[idx_gen:idx_after_gen]

# Find "results.append(" in the function body
idx_append = gen_body.find('results.append(')
if idx_append == -1:
    print('  ❌ results.append not found in generate_yahuoku')
    sys.exit(1)

# Find the end of the append statement (matching parens)
paren_depth = 0
i = idx_append + len('results.append')
while i < len(gen_body):
    if gen_body[i] == '(':
        paren_depth += 1
    elif gen_body[i] == ')':
        paren_depth -= 1
        if paren_depth == 0:
            break
    i += 1

# Get the full append line(s) including the closing paren and newline
append_end = i + 1
while append_end < len(gen_body) and gen_body[append_end] == '\n':
    append_end += 1

# The append statement
append_stmt = gen_body[idx_append:append_end]
# Find the indentation
line_start = gen_body.rfind('\n', 0, idx_append) + 1
indent = ''
for ch in gen_body[line_start:]:
    if ch in ' \t':
        indent += ch
    else:
        break

progress_call = f"{indent}if progress_fn:\n{indent}    progress_fn(len(results), count)\n"

# Replace append_stmt with append_stmt + progress_call
old_block = gen_body[idx_append:append_end]
new_block = old_block + progress_call

patch(5, old_block, new_block, 'progress_fn call after results.append')

# B3. _execute_tool: add progress function + pass to generate_yahuoku
patch(5,
    "            results = await _asyncio.to_thread(\n"
    "                generate_yahuoku, variant, count, costume_pool, pose_pool,\n"
    "                channel_id, scene_type\n"
    "            )",
    "            _loop = _asyncio.get_event_loop()\n"
    "            _prog_interval = 1 if count <= 10 else (10 if count < 50 else 20)\n"
    "            async def _send_prog(done, total):\n"
    "                try: await channel.send(f'\\u23f3 {label}: {done}/{total} 完了')\n"
    "                except Exception: pass\n"
    "            def _progress(done, total):\n"
    "                if done == 1 or done % _prog_interval == 0 or done == total:\n"
    "                    _asyncio.run_coroutine_threadsafe(_send_prog(done, total), _loop)\n"
    "            results = await _asyncio.to_thread(\n"
    "                generate_yahuoku, variant, count, costume_pool, pose_pool,\n"
    "                channel_id, scene_type, progress_fn=_progress\n"
    "            )",
    '_execute_tool progress_fn setup + call')

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# C. speed_mode (Detailer スキップ)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
print('\n=== C. speed_mode ===')

# C1. PROMPT_TUNING: add speed_mode before closing }
patch(4,
    "    'photoreal':                1,     # 1=フォトリアル(スマホ/デジカメ撮り風)画質クローズを全生成に固定注入（/tune photoreal 0 で off）\n}",
    "    'photoreal':                1,     # 1=フォトリアル(スマホ/デジカメ撮り風)画質クローズを全生成に固定注入（/tune photoreal 0 で off）\n"
    "    'speed_mode':               0,     # 1=Detailer全スキップ(~1.6倍速、顔/股間/手の詳細化なし。大量生成の下見向き)。/tune speed_mode 1 で有効\n}",
    'PROMPT_TUNING +speed_mode')

# C2. _TUNE_RANGE: add speed_mode
patch(5,
    "    'photoreal': (0, 1),\n}",
    "    'photoreal': (0, 1),\n    'speed_mode': (0, 1),\n}",
    '_TUNE_RANGE +speed_mode')

# C3. _make_yahuoku_wf: SaveImage initial wiring
patch(4,
    "'images': ['77', 0] if _DETAILER_ENABLED else ['8', 0],",
    "'images': ['77', 0] if (_DETAILER_ENABLED and not _skip_detailers) else ['8', 0],",
    'SaveImage initial wiring +_skip_detailers')

# C4. _make_yahuoku_wf: main Detailer block gate
patch(4,
    "    if _DETAILER_ENABLED:\n        # ── Pass 2: 顔 Detailer",
    "    _skip_detailers = bool(t.get('speed_mode', 0))\n    if _DETAILER_ENABLED and not _skip_detailers:\n        # ── Pass 2: 顔 Detailer",
    '_make_yahuoku_wf detailer block gate +_skip_detailers')

# C5. generate_yahuoku: Detailer seed override check
patch(5,
    "        if _DETAILER_ENABLED:\n"
    "            overrides['71.seed'] = random.randint(0, 2**31 - 1)\n"
    "            overrides['77.seed'] = random.randint(0, 2**31 - 1)",
    "        if _DETAILER_ENABLED and not _eff.get('speed_mode', 0):\n"
    "            overrides['71.seed'] = random.randint(0, 2**31 - 1)\n"
    "            overrides['77.seed'] = random.randint(0, 2**31 - 1)",
    'generate_yahuoku detailer seed override +speed_mode check')

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# D. 大量生成時 Discord 出力最適化
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
print('\n=== D. 大量生成 Discord 出力最適化 ===')

# Add >30 summary before _reply_results fallback
patch(5,
    "    survivor_results = [dict(files=[fp], **meta) for fp, meta in survivors]\n"
    "    await _reply_results(channel, survivor_results, label)\n"
    "    return f'{label} 生成完了: {len(survivors)} ファイル'",
    "    survivor_results = [dict(files=[fp], **meta) for fp, meta in survivors]\n"
    "    if len(survivor_results) > 30:\n"
    "        await channel.send(\n"
    "            f'\\u2705 {label}: {len(survivor_results)} 枚完了'\n"
    "            f'（rejected {len(results) - len(survivors)}）\\n'\n"
    "            f'\\U0001f4c2 Drive: `{output_dir}/`'\n"
    "        )\n"
    "        return f'{label}: {len(survivor_results)} ファイル'\n"
    "    await _reply_results(channel, survivor_results, label)\n"
    "    return f'{label} 生成完了: {len(survivors)} ファイル'",
    '_post_generation_pipeline >30 summary fallback')

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# E. Detailer 枠消し
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
print('\n=== E. Detailer 枠消し ===')

# E1. Node 71 feather: 12→20
# Node 71 is FaceDetailer (顔), unique context
src4 = ''.join(nb['cells'][4]['source'])
# Find node 71 feather in context of FaceDetailer
# The line should be near "'71': {'class_type': 'FaceDetailer',"
idx71 = src4.find("'71': {'class_type': 'FaceDetailer',")
if idx71 == -1:
    print('  ❌ Node 71 FaceDetailer not found')
    sys.exit(1)
# Find feather in node 71's block (within next 1000 chars)
block71 = src4[idx71:idx71+2000]
old71_feather = "'feather': 12,"
if old71_feather not in block71:
    print('  ❌ Node 71 feather=12 not found')
    sys.exit(1)
# Replace only within node 71's block
idx_f71 = src4.find(old71_feather, idx71)
src4 = src4[:idx_f71] + "'feather': 20," + src4[idx_f71+len(old71_feather):]
nb['cells'][4]['source'] = [src4]
print("  ✅ cell4: node 71 feather 12→20")

# E2. Node 77 (genital): _crop→1.5
patch(4,
    "_gs, _den, _crop = 512, t.get('detailer_genital_denoise', 0.35), 0.6",
    "_gs, _den, _crop = 512, t.get('detailer_genital_denoise', 0.35), 1.5",
    'node 77 _crop 0.6→1.5')

# E3. Node 77: feather 8→20, noise_mask→False, force_inpaint→False (15-space indent)
patch(4,
    "'denoise': _den, 'feather': 8,\n                               'noise_mask': True, 'force_inpaint': True,",
    "'denoise': _den, 'feather': 20,\n                               'noise_mask': False, 'force_inpaint': False,",
    'node 77 feather→20, noise/force→False')

# E4. Node 81 (手): feather 8→20, force_inpaint→False, noise_mask→False (19-space indent)
patch(4,
    "'detailer_hand_denoise', 0.30), 'feather': 8,\n                                   'noise_mask': True, 'force_inpaint': True,",
    "'detailer_hand_denoise', 0.30), 'feather': 20,\n                                   'noise_mask': False, 'force_inpaint': False,",
    'node 81 feather→20, noise/force→False')

# E5. Node 85 (男性器): feather 8→20, force_inpaint→False, noise_mask→False (19-space indent)
patch(4,
    "'detailer_male_denoise', 0.35), 'feather': 8,\n                                   'noise_mask': True, 'force_inpaint': True,",
    "'detailer_male_denoise', 0.35), 'feather': 20,\n                                   'noise_mask': False, 'force_inpaint': False,",
    'node 85 feather→20, noise/force→False')

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 検証
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
print('\n=== 検証 ===')

# Python syntax check on cell4 and cell5
for ci in [4, 5]:
    src = ''.join(nb['cells'][ci]['source'])
    try:
        compile(src, f'cell{ci}', 'exec', ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
        print(f'  ✅ cell{ci} syntax OK')
    except SyntaxError as e:
        print(f'  ❌ cell{ci} syntax error: {e}')
        sys.exit(1)

# Verify key patterns exist
src4_final = ''.join(nb['cells'][4]['source'])
src5_final = ''.join(nb['cells'][5]['source'])

checks = [
    (4, "'speed_mode':               0,", 'speed_mode in PROMPT_TUNING'),
    (4, "_skip_detailers = bool(t.get('speed_mode', 0))", '_skip_detailers definition'),
    (4, "if _DETAILER_ENABLED and not _skip_detailers:", 'detailer block gate'),
    (4, "not _skip_detailers) else ['8', 0]", 'SaveImage gate'),
    (4, "'feather': 20,", 'feather 20 (should have 4+)'),
    (4, "'noise_mask': False, 'force_inpaint': False,", 'noise/force False'),
    (4, "_crop = 512, t.get('detailer_genital_denoise', 0.35), 1.5", '_crop 1.5'),
    (5, "'maximum': 200,", 'count max 200'),
    (5, "1 <= count <= 200", 'count validation 200'),
    (5, "progress_fn=None", 'progress_fn param'),
    (5, "progress_fn=_progress", 'progress_fn passed'),
    (5, "'speed_mode': (0, 1),", 'speed_mode in TUNE_RANGE'),
    (5, "not _eff.get('speed_mode', 0):", 'detailer seed speed_mode check'),
    (5, "if len(survivor_results) > 30:", '>30 summary fallback'),
]

all_ok = True
for ci, pattern, label in checks:
    src = ''.join(nb['cells'][ci]['source'])
    if pattern in src:
        print(f'  ✅ {label}')
    else:
        print(f'  ❌ {label}: pattern not found')
        all_ok = False

# Count feather=20 occurrences (should be 4: nodes 71, 77, 81, 85)
feather20_count = src4_final.count("'feather': 20,")
print(f'  {"✅" if feather20_count == 4 else "❌"} feather=20 count: {feather20_count} (expected 4)')
if feather20_count != 4:
    all_ok = False

# Count noise_mask=False (should be 3: nodes 77, 81, 85)
nm_false_count = src4_final.count("'noise_mask': False,")
print(f'  {"✅" if nm_false_count == 3 else "❌"} noise_mask=False count: {nm_false_count} (expected 3)')

# Ensure no old feather=8 remains
feather8_count = src4_final.count("'feather': 8,")
print(f'  {"✅" if feather8_count == 0 else "⚠️"} feather=8 remaining: {feather8_count} (expected 0)')

if not all_ok:
    print('\n❌ 検証失敗 — 保存を中断')
    sys.exit(1)

# Save
with open(NB, 'w', encoding='utf-8') as f:
    json.dump(nb, f, ensure_ascii=False)
print(f'\n✅ {NB} saved successfully')

# Final JSON validity
json.load(open(NB, encoding='utf-8'))
print(f'✅ JSON validity confirmed')
