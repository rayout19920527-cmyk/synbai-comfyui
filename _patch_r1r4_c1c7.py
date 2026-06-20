"""
_patch_r1r4_c1c7.py  —  Cell 1 / Cell 7 パッチ（R1-R4 アダルト最適化）

使い方:
    python _patch_r1r4_c1c7.py          # synbai_discord_bridge.ipynb を in-place パッチ
    python _patch_r1r4_c1c7.py --dry    # パッチ結果を stdout に表示（ファイル書き換えなし）

関数:
    patch_cell1(src: str) -> str   — cell index 1 をパッチ
    patch_cell7(src: str) -> str   — cell index 7 をパッチ
"""
from __future__ import annotations
import json, sys, os


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  ヘルパー
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def _repl_once(src: str, old: str, new: str, label: str = "") -> str:
    """src 内の old を new に 1 回だけ置換。見つからなければ AssertionError。"""
    count = src.count(old)
    assert count >= 1, (
        f"[{label}] anchor not found in source.\n"
        f"  anchor (first 120): {old[:120]!r}"
    )
    assert count == 1, (
        f"[{label}] anchor found {count} times (expected 1).\n"
        f"  anchor (first 120): {old[:120]!r}"
    )
    return src.replace(old, new, 1)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  patch_cell1
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def patch_cell1(src: str) -> str:
    """Cell 1 をパッチして返す。"""

    # 1. ENABLE_TUNNEL False → True
    src = _repl_once(
        src,
        'ENABLE_TUNNEL       = False',
        'ENABLE_TUNNEL       = True',
        'C1-tunnel',
    )

    # 2. bbox_dilate_px  8 → 0
    src = _repl_once(
        src,
        '"bbox_dilate_px":        8,',
        '"bbox_dilate_px":        0,',
        'C1-dilate',
    )

    # 3. ellipse_scale  1.25 → 0.70
    src = _repl_once(
        src,
        '"ellipse_scale":         1.25,',
        '"ellipse_scale":         0.70,',
        'C1-ellipse',
    )

    # 4. 新しい penis 関連キーを ellipse_scale の次行（preview_box_color の前）に挿入
    _old_preview = (
        '"ellipse_scale":         0.70,'
        "         # 楕円半径を BBox の何倍にするか（陰部を完全に覆う）\n"
        '    "preview_box_color":'
    )
    _new_preview = (
        '"ellipse_scale":         0.70,'
        "         # 楕円半径を BBox の何倍にするか（陰部を完全に覆う）\n"
        '    "penis_mask_shape":      "rect",\n'
        '    "penis_ellipse_scale":   1.15,\n'
        '    "penis_dilate_px":       6,\n'
        '    "preview_box_color":'
    )
    src = _repl_once(src, _old_preview, _new_preview, 'C1-penis-keys')

    # 5. _VISION_MODEL / CIVITAI_TOKEN を NGROK_DOMAIN の後に追加
    _ngrok_line = (
        'NGROK_DOMAIN       = _get_secret("NGROK_DOMAIN", required=False)'
        '     # ngrok 固定ドメイン(任意, 例 your.ngrok-free.app) → URL 不変\n'
        '\n'
        '# === モザイク処理設定'
    )
    _ngrok_new = (
        'NGROK_DOMAIN       = _get_secret("NGROK_DOMAIN", required=False)'
        '     # ngrok 固定ドメイン(任意, 例 your.ngrok-free.app) → URL 不変\n'
        '\n'
        "_VISION_MODEL = 'claude-sonnet-4-6'\n"
        'CIVITAI_TOKEN = _get_secret("CIVITAI_TOKEN", required=False)\n'
        '\n'
        '# === モザイク処理設定'
    )
    src = _repl_once(src, _ngrok_line, _ngrok_new, 'C1-vision-civitai')

    # 6. 末尾に Vision print を追加
    _last_print = (
        'print(f"🎨 モザイク設定: yolo={[m[1] for m in MOSAIC_CONFIG[\'yolo_models\']]}'
        ', device={MOSAIC_CONFIG[\'yolo_device\']}")\n'
    )
    _last_print_new = (
        'print(f"🎨 モザイク設定: yolo={[m[1] for m in MOSAIC_CONFIG[\'yolo_models\']]}'
        ', device={MOSAIC_CONFIG[\'yolo_device\']}")\n'
        'print(f"👁️ Vision: {_VISION_MODEL}")\n'
    )
    src = _repl_once(src, _last_print, _last_print_new, 'C1-vision-print')

    return src


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  patch_cell7
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# ── A. on_message 置換 ──

_OLD_ON_MESSAGE = """\
@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return
    if message.channel.id not in DISCORD_CHANNEL_IDS:
        return
    if message.content.startswith('/'):
        return
    if not message.content.strip():
        return
    async with message.channel.typing():
        await chat_turn(message.content, message.channel, message.channel.id)"""

_NEW_ON_MESSAGE = """\
@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return
    if message.channel.id not in DISCORD_CHANNEL_IDS:
        return
    if message.content.startswith('/'):
        return
    # 画像添付キャプチャ（Vision-in-Chat 用）
    _img_att = None
    for att in message.attachments:
        ct = att.content_type or ''
        nm = att.filename.lower() if att.filename else ''
        if ct.startswith('image/') or nm.endswith(('.png','.jpg','.jpeg','.webp','.gif')):
            _img_att = att
            break
    if _img_att:
        _img_bytes = await _img_att.read()
        import hashlib as _hl
        _img_hash = _hl.md5(_img_bytes).hexdigest()
        _recent_image_by_channel[message.channel.id] = {
            'bytes': _img_bytes, 'media_type': _img_att.content_type or 'image/png', 'hash': _img_hash}
    _text = message.content.strip()
    if not _text and not _img_att:
        return
    if not _text and _img_att:
        _text = 'この画像を分析して'
    try:
        async with message.channel.typing():
            await chat_turn(_text, message.channel, message.channel.id)
    except Exception as _e:
        import traceback; traceback.print_exc()
        try:
            await message.channel.send(f'❌ 会話エラー: {_e}')
        except Exception:
            pass"""

# ── B. 11 新スラッシュコマンド ──

_NEW_SLASH_COMMANDS = r'''
# ── /checkpoint（チェックポイント切替）
@tree.command(name='checkpoint', description='使用チェックポイントをチャンネル別に切替', guild=_GUILD)
@app_commands.describe(name='チェックポイント名')
async def cmd_checkpoint(itx: discord.Interaction, name: str):
    if not _ch_ok(itx): return
    if name not in globals().get('AVAILABLE_CKPTS', []):
        await itx.response.send_message(f'❌ `{name}` は利用不可。`/checkpoint_reset` で既定に戻せます', ephemeral=True)
        return
    _checkpoint_by_channel[itx.channel_id] = name
    await itx.response.send_message(f'✅ チェックポイントを `{name}` に変更', ephemeral=True)

@cmd_checkpoint.autocomplete('name')
async def _ckpt_autocomplete(itx: discord.Interaction, current: str):
    ckpts = globals().get('AVAILABLE_CKPTS', [])
    return [app_commands.Choice(name=c, value=c) for c in ckpts if current.lower() in c.lower()][:25]

@tree.command(name='checkpoint_reset', description='チェックポイントを既定に戻す', guild=_GUILD)
async def cmd_checkpoint_reset(itx: discord.Interaction):
    if not _ch_ok(itx): return
    _checkpoint_by_channel.pop(itx.channel_id, None)
    await itx.response.send_message('✅ チェックポイントを既定に戻しました', ephemeral=True)

# ── /pose（ControlNet ポーズ画像）
@tree.command(name='pose', description='ControlNet 用ポーズ画像を設定', guild=_GUILD)
@app_commands.describe(image='ポーズ画像')
async def cmd_pose(itx: discord.Interaction, image: discord.Attachment):
    if not _ch_ok(itx): return
    await itx.response.defer(ephemeral=True)
    img_bytes = await image.read()
    _pose_path = f'/tmp/pose_{itx.channel_id}.png'
    with open(_pose_path, 'wb') as _f:
        _f.write(img_bytes)
    _pose_by_channel[itx.channel_id] = _pose_path
    await itx.followup.send(f'✅ ポーズ画像を設定しました ({image.filename})', ephemeral=True)

@tree.command(name='pose_clear', description='ポーズ画像をクリア', guild=_GUILD)
async def cmd_pose_clear(itx: discord.Interaction):
    if not _ch_ok(itx): return
    _pose_by_channel.pop(itx.channel_id, None)
    await itx.response.send_message('✅ ポーズ画像をクリアしました', ephemeral=True)

# ── /tune（数値チューニング）
_TUNE_KEYS_LIST = list(_TUNE_RANGE.keys()) if '_TUNE_RANGE' in dir() else []

@tree.command(name='tune', description='数値チューニングをチャンネル別に調整', guild=_GUILD)
@app_commands.describe(key='パラメータ名', value='値')
async def cmd_tune(itx: discord.Interaction, key: str, value: float):
    if not _ch_ok(itx): return
    result = _set_tuning(itx.channel_id, key, value)
    await itx.response.send_message(result, ephemeral=True)

@cmd_tune.autocomplete('key')
async def _tune_key_autocomplete(itx: discord.Interaction, current: str):
    return [app_commands.Choice(name=k, value=k) for k in _TUNE_RANGE if current.lower() in k.lower()][:25]

@tree.command(name='tune_show', description='現在のチューニング値一覧', guild=_GUILD)
async def cmd_tune_show(itx: discord.Interaction):
    if not _ch_ok(itx): return
    eff = _get_effective_tuning(itx.channel_id)
    overrides = _tuning_by_channel.get(itx.channel_id, {})
    lines = []
    for k, v in eff.items():
        mark = ' ✏️' if k in overrides else ''
        lines.append(f'`{k}`: {v}{mark}')
    await itx.response.send_message('**チューニング値:**\n' + '\n'.join(lines), ephemeral=True)

@tree.command(name='tune_reset', description='チューニング値を既定に戻す', guild=_GUILD)
async def cmd_tune_reset(itx: discord.Interaction):
    if not _ch_ok(itx): return
    _tuning_by_channel.pop(itx.channel_id, None)
    await itx.response.send_message('✅ チューニングを既定に戻しました', ephemeral=True)

# ── /mosaic_tune（モザイク範囲調整）
@tree.command(name='mosaic_tune', description='モザイク被覆範囲をチャンネル別に調整', guild=_GUILD)
@app_commands.describe(key='パラメータ名', value='値')
async def cmd_mosaic_tune(itx: discord.Interaction, key: str, value: float):
    if not _ch_ok(itx): return
    result = _set_mosaic_tuning(itx.channel_id, key, value)
    await itx.response.send_message(result, ephemeral=True)

@cmd_mosaic_tune.autocomplete('key')
async def _mosaic_key_autocomplete(itx: discord.Interaction, current: str):
    return [app_commands.Choice(name=k, value=k) for k in _MOSAIC_TUNE_RANGE if current.lower() in k.lower()][:25]

@tree.command(name='mosaic_tune_show', description='モザイク範囲の現在値一覧', guild=_GUILD)
async def cmd_mosaic_tune_show(itx: discord.Interaction):
    if not _ch_ok(itx): return
    eff = _get_effective_mosaic(itx.channel_id)
    overrides = _mosaic_tuning_by_channel.get(itx.channel_id, {})
    lines = []
    for k in _MOSAIC_TUNE_RANGE:
        v = eff.get(k, MOSAIC_CONFIG.get(k, '?'))
        mark = ' ✏️' if k in overrides else ''
        lines.append(f'`{k}`: {v}{mark}')
    await itx.response.send_message('**モザイク範囲:**\n' + '\n'.join(lines), ephemeral=True)

@tree.command(name='mosaic_tune_reset', description='モザイク範囲調整を既定に戻す', guild=_GUILD)
async def cmd_mosaic_tune_reset(itx: discord.Interaction):
    if not _ch_ok(itx): return
    _mosaic_tuning_by_channel.pop(itx.channel_id, None)
    await itx.response.send_message('✅ モザイク範囲を既定に戻しました', ephemeral=True)

@tree.command(name='mosaic_test', description='直近画像にプレビュー＋モザイク結果を表示', guild=_GUILD)
@app_commands.describe(sid='画像 SID（省略で直近）')
async def cmd_mosaic_test(itx: discord.Interaction, sid: str = ''):
    if not _ch_ok(itx): return
    await itx.response.defer(ephemeral=True)
    if not sid:
        ch_pending = {s: d for s, d in _pending_images.items() if d.get('channel_id') == itx.channel_id}
        if not ch_pending:
            await itx.followup.send('❌ テスト対象の画像がありません', ephemeral=True)
            return
        sid = max(ch_pending.keys())
    img_data = _pending_images.get(sid)
    if not img_data:
        await itx.followup.send(f'❌ SID `{sid}` が見つかりません', ephemeral=True)
        return
    path = img_data.get('path', '')
    if not os.path.exists(path):
        await itx.followup.send(f'❌ 画像ファイルが存在しません', ephemeral=True)
        return
    cfg = _get_effective_mosaic(itx.channel_id)
    preview = _build_preview_image(path, cfg=cfg)
    mosaic = _build_mosaic_image(path, cfg=cfg)
    files = []
    if preview:
        files.append(discord.File(preview, filename='preview.jpg'))
    if mosaic:
        files.append(discord.File(mosaic, filename='mosaic.jpg'))
    if files:
        await itx.followup.send('🔍 プレビュー（BBox）+ モザイク結果:', files=files, ephemeral=True)
    else:
        await itx.followup.send('検出 0 件（モザイク対象なし）', ephemeral=True)

'''


def patch_cell7(src: str) -> str:
    """Cell 7 をパッチして返す。"""

    # A. on_message 置換
    assert _OLD_ON_MESSAGE in src, (
        "[C7-on_message] on_message anchor not found in cell 7.\n"
        f"  looking for: {_OLD_ON_MESSAGE[:120]!r}"
    )
    assert src.count(_OLD_ON_MESSAGE) == 1, (
        f"[C7-on_message] on_message anchor found {src.count(_OLD_ON_MESSAGE)} times (expected 1)"
    )
    src = src.replace(_OLD_ON_MESSAGE, _NEW_ON_MESSAGE, 1)

    # B. 11 新スラッシュコマンドを「# ── ブロック実行」の直前に挿入
    _BLOCK_ANCHOR = '# ── ブロック実行（Colab idle 死回避）'
    assert _BLOCK_ANCHOR in src, (
        f"[C7-slash] block anchor not found: {_BLOCK_ANCHOR!r}"
    )
    assert src.count(_BLOCK_ANCHOR) == 1, (
        f"[C7-slash] block anchor found {src.count(_BLOCK_ANCHOR)} times (expected 1)"
    )
    src = src.replace(
        _BLOCK_ANCHOR,
        _NEW_SLASH_COMMANDS + _BLOCK_ANCHOR,
        1,
    )

    return src


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  メイン: ノートブック in-place パッチ
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

NB_PATH = os.path.join(os.path.dirname(__file__) or '.', 'synbai_discord_bridge.ipynb')


def main():
    dry = '--dry' in sys.argv

    with open(NB_PATH, encoding='utf-8') as f:
        nb = json.load(f)

    # ── Cell 1 ──
    src1 = ''.join(nb['cells'][1]['source'])
    patched1 = patch_cell1(src1)
    nb['cells'][1]['source'] = patched1.split('\n')
    # json source は各行を要素に、改行は末尾に付ける（最終行以外）
    nb['cells'][1]['source'] = [
        line + '\n' if i < len(nb['cells'][1]['source']) - 1 else line
        for i, line in enumerate(nb['cells'][1]['source'])
    ]
    print(f'✅ Cell 1 patched ({len(src1)} → {len(patched1)} chars)')

    # ── Cell 7 ──
    src7 = ''.join(nb['cells'][7]['source'])
    patched7 = patch_cell7(src7)
    nb['cells'][7]['source'] = patched7.split('\n')
    nb['cells'][7]['source'] = [
        line + '\n' if i < len(nb['cells'][7]['source']) - 1 else line
        for i, line in enumerate(nb['cells'][7]['source'])
    ]
    print(f'✅ Cell 7 patched ({len(src7)} → {len(patched7)} chars)')

    if dry:
        print('\n[DRY RUN] ファイル書き換えなし')
    else:
        with open(NB_PATH, 'w', encoding='utf-8') as f:
            json.dump(nb, f, ensure_ascii=False, indent=1)
        print(f'✅ {NB_PATH} 保存完了')

    # 最終検証: JSON として再読み込み
    with open(NB_PATH, encoding='utf-8') if not dry else open(NB_PATH, encoding='utf-8') as f:
        json.load(f)
    print('✅ JSON 構文検証 OK')


if __name__ == '__main__':
    main()
