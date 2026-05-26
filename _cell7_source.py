from discord import app_commands
import io as _io

# ComfyUI 起動確認
if 'comfy_proc' not in globals() or comfy_proc.poll() is not None:
    raise RuntimeError('❌ ComfyUI が起動していません。セル3 を先に実行してください。')

intents = discord.Intents.default()
intents.message_content = True  # 会話モードのテキスト読み取りに必要
bot  = discord.Client(intents=intents)
tree = app_commands.CommandTree(bot)
_GUILD = discord.Object(id=DISCORD_GUILD_ID)

def _ch_ok(itx: discord.Interaction) -> bool:
    return itx.channel_id in DISCORD_CHANNEL_IDS

async def _reply_results(channel, results: list, label: str):
    """生成結果を Discord に投稿。各画像を _register_image してボタン付きで送信。"""
    for r in results:
        prompt_meta = {
            'variant':      r.get('variant', '?'),
            'costume_used': r.get('costume_used', ''),
            'pose_used':    r.get('pose_used', ''),
            'seed':         r.get('seed', 0),
            'prompt_id':    r.get('prompt_id', ''),
        }
        for fpath in r['files']:
            if not os.path.exists(fpath):
                await channel.send(f'⚠️ ファイルが見つかりません: {fpath}')
                continue
            sid  = _register_image(fpath, channel.id, prompt_meta)
            view = ImageActionView(sid)
            size = os.path.getsize(fpath)
            try:
                if size < 24 * 1024 * 1024:
                    msg = await channel.send(
                        content=f'✅ {label} (seed={r["seed"]})',
                        file=discord.File(fpath),
                        view=view,
                    )
                else:
                    url  = await asyncio.to_thread(_drive_share_link, fpath)
                    text = f'📂 {label} (seed={r["seed"]}) — ファイルサイズ超過 ({size // 1024 // 1024} MB)'
                    if url:
                        text += f'\n{url}'
                    else:
                        text += f'\nDrive 保存先: `{fpath}`'
                    msg = await channel.send(text, view=view)
                _pending_images[sid]['message_id'] = msg.id
            except Exception as _e_reply:
                _pending_images.pop(sid, None)
                await channel.send(f'⚠️ {label} 送信失敗: {str(_e_reply)[:200]}')
    # 全画像送信後にステータスメッセージを更新
    await _ensure_status_message(channel)
    await _refresh_status(channel)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# ボタン View
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

import re as _re_dynitem

# ── DynamicItem: 永続ハンドラ（bot 再起動後も旧ボタンを処理する）────────────

class ToggleButton(discord.ui.DynamicItem[discord.ui.Button],
                   template=r'synbai:toggle:(?P<sid>[A-Za-z0-9_\-]{8,14})'):
    """⬜選択 / ☑選択中 ボタンの永続ハンドラ。"""

    def __init__(self, *, sid: str, selected: bool = False):
        label = '☑ 選択中' if selected else '⬜ 選択'
        style = discord.ButtonStyle.success if selected else discord.ButtonStyle.secondary
        super().__init__(discord.ui.Button(
            label=label, style=style,
            custom_id=f'synbai:toggle:{sid}',
        ))
        self.sid = sid

    @classmethod
    async def from_custom_id(
        cls,
        interaction: discord.Interaction,
        item: discord.ui.Button,
        match: _re_dynitem.Match[str],
    ):
        sid      = match.group('sid')
        selected = _get_selection(interaction.channel_id).__contains__(sid)
        return cls(sid=sid, selected=selected)

    async def callback(self, interaction: discord.Interaction):
        sid = self.sid
        if not _resolve_image(sid):
            await interaction.response.send_message(
                '⚠️ セッション情報失効（bot 再起動後は旧ボタンが使えません）',
                ephemeral=True,
            )
            return
        await interaction.response.defer(ephemeral=True)
        result    = _toggle_selection(interaction.channel_id, sid)
        selected  = result['selected']
        new_label = '☑ 選択中' if selected else '⬜ 選択'
        new_style = discord.ButtonStyle.success if selected else discord.ButtonStyle.secondary
        new_view  = discord.ui.View(timeout=None)
        new_view.add_item(discord.ui.Button(
            label=new_label, style=new_style,
            custom_id=f'synbai:toggle:{sid}',
        ))
        new_view.add_item(discord.ui.Button(
            label='🔍 検査', style=discord.ButtonStyle.primary,
            custom_id=f'synbai:inspect:{sid}',
        ))
        try:
            await interaction.message.edit(view=new_view)
        except Exception:
            pass
        status_text = '☑ 選択しました' if selected else '⬜ 選択を解除しました'
        await interaction.followup.send(
            f'{status_text} ({result["total_selected"]}/{len(_get_pending_in_channel(interaction.channel_id))} 枚)',
            ephemeral=True,
        )
        asyncio.create_task(_refresh_status(interaction.channel))


class InspectButton(discord.ui.DynamicItem[discord.ui.Button],
                    template=r'synbai:inspect:(?P<sid>[A-Za-z0-9_\-]{8,14})'):
    """🔍検査 ボタンの永続ハンドラ。"""

    def __init__(self, *, sid: str):
        super().__init__(discord.ui.Button(
            label='🔍 検査', style=discord.ButtonStyle.primary,
            custom_id=f'synbai:inspect:{sid}',
        ))
        self.sid = sid

    @classmethod
    async def from_custom_id(
        cls,
        interaction: discord.Interaction,
        item: discord.ui.Button,
        match: _re_dynitem.Match[str],
    ):
        return cls(sid=match.group('sid'))

    async def callback(self, interaction: discord.Interaction):
        sid  = self.sid
        info = _resolve_image(sid)
        if not info:
            await interaction.response.send_message(
                '⚠️ セッション情報失効（bot 再起動後は旧ボタンが使えません）',
                ephemeral=True,
            )
            return
        await interaction.response.defer(ephemeral=True, thinking=True)
        result = await asyncio.to_thread(_build_preview_image, info['path'])
        if not result['ok']:
            await interaction.followup.send(
                f'⚠️ 検査失敗: {result.get("error", "不明")}', ephemeral=True
            )
            return
        boxes_text = ' / '.join(
            f'{b[5]}({b[4]:.2f})[{b[0]},{b[1]},{b[2]},{b[3]}]'
            for b in result['boxes']
        )
        content = (
            f'🔍 検査結果 (sid={sid})\n'
            f'BBox: {boxes_text or "なし"}\n'
            f'conf_max={result["conf_max"]:.2f} / mask_area={result["mask_area_ratio"]:.1%}'
        )
        await interaction.followup.send(
            content=content,
            file=discord.File(_io.BytesIO(result['preview_bytes']), filename='preview.png'),
            ephemeral=True,
        )


def ImageActionView(sid: str) -> discord.ui.View:
    """sid に紐づく 2 ボタン View を返す（新規メッセージ送信用）。
    永続ハンドラは ToggleButton / InspectButton (DynamicItem) が担うため
    この View の children に callback は不要。"""
    view = discord.ui.View(timeout=None)
    view.add_item(discord.ui.Button(
        label='⬜ 選択',
        style=discord.ButtonStyle.secondary,
        custom_id=f'synbai:toggle:{sid}',
    ))
    view.add_item(discord.ui.Button(
        label='🔍 検査',
        style=discord.ButtonStyle.primary,
        custom_id=f'synbai:inspect:{sid}',
    ))
    return view


class BulkDeleteConfirmView(discord.ui.View):
    """一括削除の二段階確認 View。"""

    def __init__(self, channel_id: int, count: int, owner_id: int, channel=None):
        super().__init__(timeout=30)
        self._channel_id = channel_id
        self._count      = count
        self._owner_id   = owner_id
        self._channel    = channel
        self.message: discord.Message | None = None

    async def on_timeout(self):
        for child in self.children:
            child.disabled = True
        if self.message:
            try:
                await self.message.edit(view=self)
            except Exception:
                pass

    @discord.ui.button(label='はい、削除する', style=discord.ButtonStyle.danger)
    async def btn_confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self._owner_id:
            await interaction.response.send_message('❌ 他のユーザーは操作できません', ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True)
        result = await _bulk_delete(self._channel_id, self._channel or interaction.channel)
        await _refresh_status(interaction.channel)
        await interaction.followup.send(
            f'🗑️ {result["ok_count"]} 枚削除完了', ephemeral=True
        )
        self.stop()

    @discord.ui.button(label='キャンセル', style=discord.ButtonStyle.secondary)
    async def btn_cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message('✅ 削除をキャンセルしました', ephemeral=True)
        self.stop()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# スラッシュコマンド（既存 5 個 + 新規 6 個）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@tree.command(name='lora_set', description='LoRA strength を上書き（次回以降の生成に適用）',
              guild=_GUILD)
@app_commands.describe(
    node_id='LoRA ノード ID (33=ARWD or jp_idol_kira / 46=spread legs)',
    strength_model='モデル側の strength (0.0〜2.0)',
    strength_clip='CLIP 側の strength (0.0〜2.0)'
)
async def cmd_lora_set(
    itx: discord.Interaction,
    node_id: str,
    strength_model: float,
    strength_clip: float
):
    if not _ch_ok(itx):
        return await itx.response.send_message('このチャンネルでは使えません', ephemeral=True)
    if node_id not in {'33', '46'}:
        return await itx.response.send_message(
            f'⚠️ node_id は 33 か 46 のいずれか（受信: `{node_id}`）', ephemeral=True
        )
    _ovr = _get_lora_overrides(itx.channel_id)
    _ovr[f'{node_id}.strength_model'] = strength_model
    _ovr[f'{node_id}.strength_clip']  = strength_clip
    await itx.response.send_message(
        f'✅ LoRA node {node_id}: strength_model={strength_model}, strength_clip={strength_clip}\n'
        f'現在の上書き設定 (ch={itx.channel_id}): `{_ovr}`'
    )


@tree.command(name='lora_reset', description='LoRA 上書きをクリアしてデフォルト値に戻す',
              guild=_GUILD)
async def cmd_lora_reset(itx: discord.Interaction):
    if not _ch_ok(itx):
        return await itx.response.send_message('このチャンネルでは使えません', ephemeral=True)
    _get_lora_overrides(itx.channel_id).clear()
    await itx.response.send_message('✅ LoRA 上書きをクリアしました')


@tree.command(name='queue', description='ComfyUI のキュー残数を確認',
              guild=_GUILD)
async def cmd_queue(itx: discord.Interaction):
    if not _ch_ok(itx):
        return await itx.response.send_message('このチャンネルでは使えません', ephemeral=True)
    count = _get_queue_count()
    if count < 0:
        await itx.response.send_message('⚠️ ComfyUI に接続できませんでした')
    else:
        await itx.response.send_message(f'📊 キュー残数: {count} 件')


@tree.command(name='cancel', description='現在のキューを全停止',
              guild=_GUILD)
async def cmd_cancel(itx: discord.Interaction):
    if not _ch_ok(itx):
        return await itx.response.send_message('このチャンネルでは使えません', ephemeral=True)
    try:
        await asyncio.to_thread(requests.post, f'http://127.0.0.1:{COMFY_PORT}/queue', json={'clear': True}, timeout=5)
        await asyncio.to_thread(requests.post, f'http://127.0.0.1:{COMFY_PORT}/interrupt', timeout=5)
        await itx.response.send_message('🛑 キューをクリアし、現在の生成を中断しました')
    except Exception as e:
        await itx.response.send_message(f'⚠️ キャンセル失敗: {str(e)[:400]}')


@tree.command(name='chat_reset', description='会話履歴をリセットする', guild=_GUILD)
async def cmd_chat_reset(itx: discord.Interaction):
    if not _ch_ok(itx):
        return await itx.response.send_message('このチャンネルでは使えません', ephemeral=True)
    async with _get_history_lock(itx.channel_id):
        _get_history(itx.channel_id).clear()
    await itx.response.send_message('🧹 会話履歴をリセットしました。')


# ── 画像選択・一括処理スラッシュコマンド（新規 6 個）────────────────

@tree.command(name='select_all', description='チャンネル内の pending 画像を全選択', guild=_GUILD)
async def cmd_select_all(itx: discord.Interaction):
    if not _ch_ok(itx):
        return await itx.response.send_message('このチャンネルでは使えません', ephemeral=True)
    pending = _get_pending_in_channel(itx.channel_id)
    s = _selection_by_channel.setdefault(itx.channel_id, set())
    for sid in pending:
        s.add(sid)
    await itx.response.send_message(f'☑ {len(s)} 枚を全選択しました', ephemeral=True)
    await _refresh_status(itx.channel)


@tree.command(name='select_clear', description='選択状態を全解除', guild=_GUILD)
async def cmd_select_clear(itx: discord.Interaction):
    if not _ch_ok(itx):
        return await itx.response.send_message('このチャンネルでは使えません', ephemeral=True)
    _clear_selection(itx.channel_id)
    _last_selection_query_by_channel.pop(itx.channel_id, None)
    await itx.response.send_message('⬜ 選択を全解除しました', ephemeral=True)
    await _refresh_status(itx.channel)


@tree.command(name='select_show', description='現在の選択状態を表示', guild=_GUILD)
async def cmd_select_show(itx: discord.Interaction):
    if not _ch_ok(itx):
        return await itx.response.send_message('このチャンネルでは使えません', ephemeral=True)
    await itx.response.send_message(_render_status(itx.channel_id), ephemeral=True)


@tree.command(name='bulk_mosaic', description='選択画像に一括モザイク（女性器・男性器）', guild=_GUILD)
async def cmd_bulk_mosaic(itx: discord.Interaction):
    if not _ch_ok(itx):
        return await itx.response.send_message('このチャンネルでは使えません', ephemeral=True)
    sel = _get_selection(itx.channel_id)
    if not sel:
        return await itx.response.send_message('⚠️ 選択中の画像がありません', ephemeral=True)
    await itx.response.defer()
    result = await _bulk_mosaic(itx.channel_id, itx.channel)
    summary = f'🎨 {result["ok_count"]} 枚モザイク完了'
    if result['fail_count']:
        summary += f' / ⚠️ {result["fail_count"]} 枚失敗'
    await itx.followup.send(summary)
    await _refresh_status(itx.channel)


@tree.command(name='bulk_save', description='選択画像を selected/ フォルダに一括保存', guild=_GUILD)
async def cmd_bulk_save(itx: discord.Interaction):
    if not _ch_ok(itx):
        return await itx.response.send_message('このチャンネルでは使えません', ephemeral=True)
    sel = _get_selection(itx.channel_id)
    if not sel:
        return await itx.response.send_message('⚠️ 選択中の画像がありません', ephemeral=True)
    await itx.response.defer(ephemeral=True)
    result = await _bulk_save(itx.channel_id)
    await itx.followup.send(
        f'✅ {result["ok_count"]}/{len(sel)} 枚保存完了 (selected/ フォルダ)',
        ephemeral=True,
    )


@tree.command(name='bulk_delete', description='選択画像を Discord + Drive から一括削除（二段階確認）', guild=_GUILD)
async def cmd_bulk_delete(itx: discord.Interaction):
    if not _ch_ok(itx):
        return await itx.response.send_message('このチャンネルでは使えません', ephemeral=True)
    sel = _get_selection(itx.channel_id)
    if not sel:
        return await itx.response.send_message('⚠️ 選択中の画像がありません', ephemeral=True)
    view = BulkDeleteConfirmView(itx.channel_id, len(sel), itx.user.id, itx.channel)
    await itx.response.send_message(
        f'⚠️ {len(sel)} 枚を Discord + Drive から削除します。よろしいですか？',
        view=view,
        ephemeral=True,
    )
    view.message = await itx.original_response()


# ── Bot イベント ──────────────────────────────────────────────────

@bot.event
async def on_ready():
    # 永続 DynamicItem を登録（bot 再起動後も旧ボタンを処理できる）
    bot.add_dynamic_items(ToggleButton, InspectButton)
    synced = await tree.sync(guild=_GUILD)  # ギルド限定で即反映
    print(f'✅ Discord bot logged in: {bot.user}')
    print(f'   コマンド {len(synced)} 個をサーバー {DISCORD_GUILD_ID} に同期')
    print(f'   対象チャンネル: {sorted(DISCORD_CHANNEL_IDS)}')
    print(f'   ComfyUI: http://127.0.0.1:{COMFY_PORT}')
    print(f'   ログ: !tail -50 {LOG_PATH}')
    print()
    print('📱 Discord の指定チャンネルでチャット入力（自然言語）または /コマンドを使えます。')
    print('   [⬜選択][🔍検査] ボタンで画像を選んで /bulk_mosaic 等で一括処理できます。')
    print('   Stop ボタンで bot を停止すると ComfyUI も停止します。')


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
        await chat_turn(message.content, message.channel, message.channel.id)


# ── ブロック実行（Colab idle 死回避） ─────────────────────────────
# Jupyter カーネルは既にイベントループを持つため asyncio.run() は使えない。
# await で同じループを使ってブロックする。
print('⏳ Discord bot を起動中...')
try:
    await bot.start(DISCORD_BOT_TOKEN)
except KeyboardInterrupt:
    print('\n🛑 Discord bot 停止（手動）')
except Exception as e:
    print(f'\n❌ Discord bot 異常終了: {str(e)[:400]}')
finally:
    print('ComfyUI / cloudflared を終了します...')
    for proc_name in ['comfy_proc', 'cloudflared_proc']:
        proc = globals().get(proc_name)
        if proc is not None and proc.poll() is None:
            try:
                proc.send_signal(signal.SIGINT)
                proc.wait(timeout=5)
            except Exception:
                proc.kill()
    try:
        log_f.close()
    except Exception:
        pass
    print('✅ 停止完了')
