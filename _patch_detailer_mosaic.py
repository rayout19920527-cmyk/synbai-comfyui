#!/usr/bin/env python3
"""
3件修正パッチ:
1. Detailer枠根治 (cell4): Node77 _crop 1.5→3.0, guide_size_for False→True, 全feather 20→40
2. test_mosaic NL ツール追加 (cell5): _NL_TOOLS + _execute_tool ハンドラ
3. 会話改善 (cell5): _CHAT_SYSTEM モザイク操作ガイダンス + bulk_mosaic ガード + extra_system

真実のソース: synbai_discord_bridge.ipynb (base)
"""
import json, ast, sys

NB_PATH = 'synbai_discord_bridge.ipynb'

with open(NB_PATH, encoding='utf-8') as f:
    nb = json.load(f)

errors = []

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 修正1: Detailer枠根治 (cell4)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
src4 = ''.join(nb['cells'][4]['source'])

# A. Node 77 _crop 1.5→3.0
old_crop = "_gs, _den, _crop = 512, t.get('detailer_genital_denoise', 0.35), 1.5"
new_crop = "_gs, _den, _crop = 512, t.get('detailer_genital_denoise', 0.35), 3.0"
if old_crop in src4:
    src4 = src4.replace(old_crop, new_crop, 1)
    print('[OK] Node 77 _crop 1.5→3.0')
elif new_crop in src4:
    print('[SKIP] Node 77 _crop already 3.0')
else:
    errors.append('Node 77 _crop anchor not found')

# B. Node 77 guide_size_for False→True
old_gsf = "'guide_size': _gs, 'guide_size_for': False, 'max_size': 1024,"
new_gsf = "'guide_size': _gs, 'guide_size_for': True, 'max_size': 1024,"
if old_gsf in src4:
    src4 = src4.replace(old_gsf, new_gsf, 1)
    print('[OK] Node 77 guide_size_for False→True')
elif new_gsf in src4:
    print('[SKIP] Node 77 guide_size_for already True')
else:
    errors.append('Node 77 guide_size_for anchor not found')

# C. All 4 nodes feather 20→40
count_f = src4.count("'feather': 20")
if count_f >= 4:
    src4 = src4.replace("'feather': 20", "'feather': 40")
    print(f'[OK] feather 20→40 ({count_f} occurrences)')
elif count_f == 0 and src4.count("'feather': 40") >= 4:
    print('[SKIP] feather already 40')
else:
    errors.append(f'feather 20 found {count_f} times (expected >=4)')

count_nmf = src4.count("'noise_mask_feather': 20")
if count_nmf >= 4:
    src4 = src4.replace("'noise_mask_feather': 20", "'noise_mask_feather': 40")
    print(f'[OK] noise_mask_feather 20→40 ({count_nmf} occurrences)')
elif count_nmf == 0 and src4.count("'noise_mask_feather': 40") >= 4:
    print('[SKIP] noise_mask_feather already 40')
else:
    errors.append(f'noise_mask_feather 20 found {count_nmf} times (expected >=4)')

nb['cells'][4]['source'] = [src4]
print()

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 修正2+3: cell5 (test_mosaic NL ツール + 会話改善)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
src5 = ''.join(nb['cells'][5]['source'])

# ── 2A. _NL_TOOLS に test_mosaic を追加 ──
# Anchor: end of set_mosaic_tuning tool → start of get_queue_count tool
# The indentation is 4 spaces for list items, 8 for type/function, 12 for name/description
NL_OLD = (
    "    },\n"
    "    {\n"
    "        'type': 'function',\n"
    "        'function': {\n"
    "            'name': 'get_queue_count',"
)

NL_NEW = (
    "    },\n"
    "    {\n"
    "        'type': 'function',\n"
    "        'function': {\n"
    "            'name': 'test_mosaic',\n"
    "            'description': 'モザイク結果を直近1枚だけプレビュー（BBox表示+モザイク適用の2枚）。範囲確認・テスト用。ファイル保存なし。「範囲みせて」「テストして」等で呼ぶ。',\n"
    "            'parameters': {'type': 'object', 'properties': {}},\n"
    "        },\n"
    "    },\n"
    "    {\n"
    "        'type': 'function',\n"
    "        'function': {\n"
    "            'name': 'get_queue_count',"
)

if "'name': 'test_mosaic'" not in src5:
    # Find the LAST occurrence of NL_OLD (the one right before get_queue_count after set_mosaic_tuning)
    # Use rfind after set_mosaic_tuning to ensure we get the right one
    smt_idx = src5.find("'name': 'set_mosaic_tuning'")
    if smt_idx < 0:
        errors.append('set_mosaic_tuning not found in _NL_TOOLS')
    else:
        anchor_idx = src5.find(NL_OLD, smt_idx)
        if anchor_idx < 0:
            errors.append('NL_TOOLS get_queue_count anchor not found after set_mosaic_tuning')
        else:
            src5 = src5[:anchor_idx] + NL_NEW[:-len("'name': 'get_queue_count',")] + src5[anchor_idx + len(NL_OLD) - len("'name': 'get_queue_count',"):]
            # Simpler: just replace the first occurrence after smt_idx
            # Revert and try simpler approach
            pass

    # Simpler exact approach: replace the unique transition
    src5_orig = ''.join(nb['cells'][5]['source'])  # re-read original
    src5 = src5_orig
    count_nl = src5.count(NL_OLD)
    if count_nl == 0:
        errors.append('NL_TOOLS anchor not found')
    else:
        # Find the one that appears after set_mosaic_tuning
        smt_pos = src5.find("'name': 'set_mosaic_tuning'")
        nl_pos = src5.find(NL_OLD, smt_pos)
        if nl_pos < 0:
            errors.append('NL_TOOLS anchor not found after set_mosaic_tuning')
        else:
            src5 = src5[:nl_pos] + NL_NEW + src5[nl_pos + len(NL_OLD):]
            print('[OK] _NL_TOOLS に test_mosaic 追加')
else:
    print('[SKIP] test_mosaic already in _NL_TOOLS')

# ── 2B. _execute_tool に test_mosaic ハンドラ追加 ──
EXEC_OLD = (
    "        if tool_name == 'set_mosaic_tuning':\n"
    "            _ok, _msg = _set_mosaic_tuning(channel_id, str(params.get('key', '')).strip(), params.get('value'))\n"
    "            await channel.send(('⚙️ ' if _ok else '⚠️ ') + _msg)\n"
    "            return _msg\n"
    "\n"
    "        # ── キュー系"
)

EXEC_NEW = (
    "        if tool_name == 'set_mosaic_tuning':\n"
    "            _ok, _msg = _set_mosaic_tuning(channel_id, str(params.get('key', '')).strip(), params.get('value'))\n"
    "            await channel.send(('⚙️ ' if _ok else '⚠️ ') + _msg)\n"
    "            return _msg\n"
    "\n"
    "        if tool_name == 'test_mosaic':\n"
    "            import io as _io_test\n"
    "            ch_images = {sid: info for sid, info in _pending_images.items() if info.get('channel_id') == channel_id}\n"
    "            if not ch_images:\n"
    "                await channel.send('⚠️ このチャンネルに画像がありません')\n"
    "                return 'エラー: 画像なし'\n"
    "            latest_sid = max(ch_images.keys(), key=lambda s: ch_images[s].get('registered_at', _datetime.min))\n"
    "            info = ch_images[latest_sid]\n"
    "            src_path = info.get('path', '')\n"
    "            if not src_path or not os.path.isfile(src_path):\n"
    "                await channel.send('⚠️ 画像ファイルが見つかりません')\n"
    "                return 'エラー: ファイルなし'\n"
    "            eff_cfg = _get_effective_mosaic(channel_id)\n"
    "            preview_result = await asyncio.to_thread(_build_preview_image, src_path, cfg=eff_cfg)\n"
    "            mosaic_result = await asyncio.to_thread(_build_mosaic_image_preview, src_path, cfg=eff_cfg)\n"
    "            files = []\n"
    "            desc_parts = []\n"
    "            if preview_result.get('ok'):\n"
    "                files.append(discord.File(_io_test.BytesIO(preview_result['preview_bytes']), filename='preview_bbox.png'))\n"
    "                boxes = preview_result.get('boxes', [])\n"
    "                desc_parts.append(f'検出: {len(boxes)} 件 (conf max {preview_result.get(\"conf_max\", 0):.2f})')\n"
    "            else:\n"
    "                desc_parts.append(f'⚠️ BBox プレビュー失敗: {preview_result.get(\"error\", \"?\")}')\n"
    "            if mosaic_result.get('ok'):\n"
    "                files.append(discord.File(_io_test.BytesIO(mosaic_result['mosaic_bytes']), filename='mosaic_test.png'))\n"
    "                desc_parts.append(f'マスク面積比: {mosaic_result.get(\"mask_area_ratio\", 0):.3f}')\n"
    "            else:\n"
    "                desc_parts.append(f'⚠️ モザイク失敗: {mosaic_result.get(\"error\", \"?\")}')\n"
    "            overrides = _mosaic_tuning_by_channel.get(channel_id, {})\n"
    "            if overrides:\n"
    "                desc_parts.append('調整中: ' + ', '.join(f'{k}={v}' for k, v in overrides.items()))\n"
    "            msg = chr(10).join(desc_parts)\n"
    "            if files:\n"
    "                await channel.send(content=f'🔍 モザイクテスト (1枚){chr(10)}{msg}' if msg else '🔍 モザイクテスト (1枚)', files=files)\n"
    "            else:\n"
    "                await channel.send(msg)\n"
    "            return f'モザイクテスト完了: {msg}'\n"
    "\n"
    "        # ── キュー系"
)

if "tool_name == 'test_mosaic'" not in src5:
    if EXEC_OLD in src5:
        src5 = src5.replace(EXEC_OLD, EXEC_NEW, 1)
        print('[OK] _execute_tool に test_mosaic ハンドラ追加')
    else:
        errors.append('_execute_tool set_mosaic_tuning→キュー系 anchor not found')
else:
    print('[SKIP] test_mosaic handler already exists')

# ── 3A. _CHAT_SYSTEM 例外リストに test_mosaic 追加 ──
OLD_EXCEPT = "set_lora_strength / reset_lora / set_tuning / set_mosaic_tuning / set_checkpoint"
NEW_EXCEPT = "set_lora_strength / reset_lora / set_tuning / set_mosaic_tuning / test_mosaic / set_checkpoint"
if OLD_EXCEPT in src5 and 'test_mosaic / set_checkpoint' not in src5:
    src5 = src5.replace(OLD_EXCEPT, NEW_EXCEPT, 1)
    print('[OK] _CHAT_SYSTEM 例外リストに test_mosaic 追加')
elif NEW_EXCEPT in src5:
    print('[SKIP] test_mosaic already in exception list')
else:
    errors.append('_CHAT_SYSTEM exception list anchor not found')

# ── 3B. _CHAT_SYSTEM にモザイク操作ガイダンス追加 ──
if '【モザイク操作の使い分け（厳守）】' not in src5:
    CONTENT_POLICY = "'【コンテンツポリシー（必読）】\\n'"
    if CONTENT_POLICY in src5:
        idx_cp = src5.index(CONTENT_POLICY)
        line_start = src5.rfind('\n', 0, idx_cp) + 1

        MOSAIC_GUIDANCE = (
            "    '\\n'\n"
            "    '【モザイク操作の使い分け（厳守）】\\n'\n"
            "    '- set_mosaic_tuning → 数値変更のみ。確認メッセージだけ返してターン終了。自動で test_mosaic や bulk_mosaic を呼ばない。\\n'\n"
            "    '- test_mosaic → 1枚だけプレビュー表示（「範囲みせて」「テストして」「確認したい」）。保存しない。\\n'\n"
            "    '- bulk_mosaic → 選択中の全画像にモザイク適用。ユーザーが「全部」「一括モザイク」と明示した時のみ。\\n'\n"
            "    '★ set_mosaic_tuning の直後に bulk_mosaic や test_mosaic を連続で呼ばない。数値変更→確認メッセージで完了。\\n'\n"
            "    '★ 「範囲みせて」「テスト画像」→ test_mosaic を使う。bulk_mosaic を使わない。\\n'\n"
        )
        src5 = src5[:line_start] + MOSAIC_GUIDANCE + src5[line_start:]
        print('[OK] _CHAT_SYSTEM にモザイク操作ガイダンス追加')
    else:
        errors.append('【コンテンツポリシー】anchor not found for guidance insertion')
else:
    print('[SKIP] Mosaic guidance already exists')

# ── 3C. _gen_calls_this_turn ガードを bulk_mosaic にも適用 ──
OLD_GUARD = "if call['name'] == 'generate_yahuoku' and _gen_calls_this_turn >= 1:"
NEW_GUARD = (
    "_HEAVY_TOOLS = {'generate_yahuoku', 'bulk_mosaic'}\n"
    "                    if call['name'] in _HEAVY_TOOLS and _gen_calls_this_turn >= 1:"
)

if OLD_GUARD in src5 and '_HEAVY_TOOLS' not in src5:
    src5 = src5.replace(OLD_GUARD, NEW_GUARD, 1)
    print('[OK] _gen_calls_this_turn ガード: → _HEAVY_TOOLS')
elif '_HEAVY_TOOLS' in src5:
    print('[SKIP] _HEAVY_TOOLS guard already exists')
else:
    errors.append('_gen_calls_this_turn guard anchor not found')

OLD_COUNT = "if call['name'] == 'generate_yahuoku':\n                            _gen_calls_this_turn += 1"
NEW_COUNT = "if call['name'] in _HEAVY_TOOLS:\n                            _gen_calls_this_turn += 1"

if OLD_COUNT in src5:
    src5 = src5.replace(OLD_COUNT, NEW_COUNT, 1)
    print('[OK] _gen_calls_this_turn カウント: → _HEAVY_TOOLS')
elif "call['name'] in _HEAVY_TOOLS:\n                            _gen_calls_this_turn" in src5:
    print('[SKIP] _HEAVY_TOOLS count already exists')
else:
    errors.append('_gen_calls_this_turn count anchor not found')

# ── 3D. extra_system の制約メッセージ拡張 ──
OLD_EXTRA = 'generate_yahuoku は既に 1 回実行済みです。'
NEW_EXTRA = 'generate_yahuoku または bulk_mosaic は既に 1 回実行済みです。'

if OLD_EXTRA in src5:
    src5 = src5.replace(OLD_EXTRA, NEW_EXTRA, 1)
    print('[OK] extra_system 制約メッセージ拡張')
elif NEW_EXTRA in src5:
    print('[SKIP] extra_system already updated')
else:
    errors.append('extra_system constraint anchor not found')

# Also update the skip message
OLD_SKIP = "result = '❌ 同一ターン内で generate_yahuoku は 2 回目以降スキップ（1 ターン 1 生成の鉄則）。次ターンで指示してください。'"
NEW_SKIP = "result = '❌ 同一ターン内で generate_yahuoku / bulk_mosaic は 2 回目以降スキップ。次ターンで指示してください。'"

if OLD_SKIP in src5:
    src5 = src5.replace(OLD_SKIP, NEW_SKIP, 1)
    print('[OK] スキップメッセージ更新')
elif NEW_SKIP in src5:
    print('[SKIP] Skip message already updated')
else:
    print('[WARN] Skip message not found (may have different wording)')

nb['cells'][5]['source'] = [src5]

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 検証
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
print('\n=== 検証 ===')

if errors:
    print(f'\n❌ エラー {len(errors)} 件:')
    for e in errors:
        print(f'  - {e}')
    sys.exit(1)

for ci in [4, 5]:
    cell_src = ''.join(nb['cells'][ci]['source'])
    try:
        compile(cell_src, f'cell{ci}', 'exec', ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
        print(f'[OK] cell{ci} syntax ({len(cell_src)} chars)')
    except SyntaxError as e:
        print(f'❌ cell{ci} SyntaxError: {e}')
        sys.exit(1)

# Final content checks
src4_f = ''.join(nb['cells'][4]['source'])
src5_f = ''.join(nb['cells'][5]['source'])

checks = [
    (src4_f, "'feather': 40", 4, 'feather=40 (4x)'),
    (src4_f, "'noise_mask_feather': 40", 4, 'noise_mask_feather=40 (4x)'),
    (src4_f, "'guide_size_for': True", None, 'guide_size_for=True'),
    (src4_f, "_crop = 512, t.get('detailer_genital_denoise', 0.35), 3.0", None, 'Node77 _crop=3.0'),
    (src5_f, "'name': 'test_mosaic'", None, 'test_mosaic in NL_TOOLS'),
    (src5_f, "tool_name == 'test_mosaic'", None, 'test_mosaic handler'),
    (src5_f, '_HEAVY_TOOLS', None, '_HEAVY_TOOLS guard'),
    (src5_f, '【モザイク操作の使い分け', None, 'mosaic guidance'),
]

all_ok = True
for src, pat, min_count, label in checks:
    c = src.count(pat)
    if min_count and c < min_count:
        print(f'❌ {label}: found {c}, expected >={min_count}')
        all_ok = False
    elif c == 0:
        print(f'❌ {label}: not found')
        all_ok = False
    else:
        print(f'✅ {label}')

# Verify old values are gone
for pat, label in [
    ("'feather': 20", 'no feather=20 remaining'),
    ("'noise_mask_feather': 20", 'no noise_mask_feather=20 remaining'),
    ("'guide_size_for': False", 'no guide_size_for=False remaining'),
]:
    if pat in src4_f:
        print(f'❌ {label}')
        all_ok = False
    else:
        print(f'✅ {label}')

if not all_ok:
    print('\n❌ 検証失敗。保存しません。')
    sys.exit(1)

with open(NB_PATH, 'w', encoding='utf-8') as f:
    json.dump(nb, f, ensure_ascii=False, indent=1)
print(f'\n✅ {NB_PATH} 保存完了')

with open(NB_PATH, encoding='utf-8') as f:
    json.load(f)
print('[OK] JSON re-validate')

print('\n✅ 全3件修正完了')
