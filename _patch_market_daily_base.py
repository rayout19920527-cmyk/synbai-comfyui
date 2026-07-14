# -*- coding: utf-8 -*-
"""
_patch_market_daily_base.py

base ノート `synbai_discord_bridge.ipynb`（真実のソース）へ「ヤフオク実売リサーチ（層3: スケジューラ＋レポート＋生成還流）」を追加するパッチ。
統合Bridge へは `_gen_unified_bridge.py` 再生成で自動伝播（base cell5 verbatim / cell7 は c8=Z7 verbatim → NEW_COMMANDS 追記なので新 @tree.command も伝播）。

毎日 JST 定刻（再起動キャッチアップつき）に 層1 取得 → 層2 Vision 分析 → Fable5 蒸留 → Discord レポート（embed×5 + 代表落札の外部リンク + Drive .md）→
MarketApplyView（[シチュStock追加]／[この売れ筋でテスト生成→_post_generation_pipeline]／[見送り]）。抽出インサイトは _format_market_for_injection v2 でおまかせ生成に還流。

追加:
  1. cell1: DISCORD_MARKET_CHANNEL_ID（optional secret）+ SCHEDULE_CONFIG。
  2. cell5: _format_market_for_injection v2（実売=一次情報を先頭 → 市場トレンド=二次情報）。
  3. cell7: 実売レポート/スケジューラ一式（helpers + MarketApplyView + _run_market_daily + _scheduler_loop）+ スラッシュ /market_scan /market_report /market_auto
           + bot 起動時に scheduler task 起動 + finally 停止。

Krea2 生成 / シチュStock は統合Bridge にのみ在るため globals().get で guard（base standalone は graceful degrade）。
流儀: 既存 _patch_*.py と同じ。アンカー完全一致 str.replace（count assert）→ compile 検証 → 保存 → json 再検証。
"""
import ast
import json
import sys

NB = 'synbai_discord_bridge.ipynb'


def _cell_src(cell):
    return ''.join(cell['source'])


def _set_cell(cell, s):
    cell['source'] = s.splitlines(keepends=True)


def repl_once(s, old, new, label):
    n = s.count(old)
    assert n == 1, f'[{label}] アンカー一致数 {n}（期待 1）'
    return s.replace(old, new, 1)


# ── cell1: SCHEDULE_CONFIG + market channel ─────────────────────────
C1_ANCHOR = 'SOLD_VISION_MONTHLY_BUDGET_USD = 30.0  # 落札画像 Vision の月次予算ガード（概算積算・超過でその日の解析を打ち切り＋警告・翌月リセット）\n'
C1_ADD = (
    'DISCORD_MARKET_CHANNEL_ID     = _get_secret("DISCORD_MARKET_CHANNEL_ID", required=False)  # 実売レポート投稿先。未設定なら DISCORD_CHANNEL_IDS の先頭\n'
    "SCHEDULE_CONFIG = {\n"
    "    'market_daily': {'enabled': True,  'at': '07:30', 'catch_up': True},   # 毎日 JST 07:30 に実売リサーチ→レポート（再起動キャッチアップつき）\n"
    "    'trend_weekly': {'enabled': False, 'at': '07:00', 'catch_up': True},   # 月曜に Civitai/Web トレンド（既定 OFF）\n"
    "}\n"
)

# ── cell5: _format_market_for_injection v2 ──────────────────────────
C5_INJ_OLD = (
    "def _format_market_for_injection() -> str:\n"
    "    combined = _market_cache.get('combined_insights', '')\n"
    "    if not combined:\n"
    "        return ''\n"
    "    return (\n"
    "        chr(10) + '【アダルト市場リサーチ（自動取得・Civitai + ヤフオク/FANZA/DLsite）】' + chr(10)\n"
    "        + combined[:800] + chr(10)\n"
    "    )\n"
)
C5_INJ_NEW = (
    "def _format_market_for_injection() -> str:\n"
    "    # v2: ヤフオク実売(一次情報)を先頭に、市場トレンド(二次情報)を後ろに。\n"
    "    _out = ''\n"
    "    try:\n"
    "        _si = (globals().get('_yahoo_sold', {}) or {}).get('insights') or (globals().get('_market_cache', {}) or {}).get('sold_insights')\n"
    "    except Exception:\n"
    "        _si = None\n"
    "    if isinstance(_si, dict) and _si.get('insights_ja'):\n"
    "        _out += chr(10) + '【ヤフオク実売の売れ筋（一次情報・実際の落札を分析）】' + chr(10)\n"
    "        _out += str(_si.get('insights_ja', ''))[:400] + chr(10)\n"
    "        if _si.get('gap_vs_own'):\n"
    "            _out += '・自分が作れていない売れ筋: ' + str(_si['gap_vs_own'])[:160] + chr(10)\n"
    "        if _si.get('realism_verdict_ja'):\n"
    "            _out += '・実写vsAI（高値傾向）: ' + str(_si['realism_verdict_ja'])[:120] + chr(10)\n"
    "    combined = (globals().get('_market_cache', {}) or {}).get('combined_insights', '')\n"
    "    if combined:\n"
    "        _out += chr(10) + '【市場トレンド（Civitai + Web・二次情報）】' + chr(10) + combined[:400] + chr(10)\n"
    "    return _out\n"
)

# ── cell7: helpers + view + scheduler + slash（block-exec の直前）────
C7_ANCHOR = '# ── ブロック実行（Colab idle 死回避） '
C7_BLOCK = r'''# ── ヤフオク実売リサーチ 層3: スケジューラ＋レポート＋生成還流（2026-07-14）──────
_MARKET_ENUM_JA = {
    'solo': 'ソロ', 'couple_hetero': '男女', 'couple_lesbian': 'レズ', 'group': '複数', 'pov_male': '男性POV',
    'closeup_face': '顔アップ', 'closeup_body': 'body アップ', 'full_body': '全身',
    'swimwear': '水着', 'lingerie': 'ランジェリー', 'uniform_school': '制服', 'uniform_work': '職業制服',
    'cosplay_like': 'コスプレ調', 'casual_street': '私服/街', 'jirai_ryosan': '地雷/量産', 'kimono_yukata': '和装', 'nude': 'ヌード',
    'studio': 'スタジオ', 'bedroom': '寝室', 'bath': '風呂', 'outdoor': '屋外', 'office': 'オフィス', 'kitchen': '台所', 'daily_home': '日常/自室',
    'clothed': '着衣', 'partial': '部分露出', 'topless': 'トップレス', 'bottomless': 'ボトムレス', 'full_nude': '全裸', 'explicit_act': '行為',
    'photoreal': '実写級', 'ai_look': 'AI感', 'illustration': 'イラスト', 'uncertain': '判定不能',
    'bigbust': '巨乳', 'slim': 'スリム', 'thick': 'むちむち', 'tanline': '日焼け跡', 'footfetish': '足', 'oralsex': 'フェラ',
    'penetration': '挿入', 'cunnilingus': 'クンニ', 'bondage': '拘束', 'pregnant': '妊婦', 'hairy': '陰毛', 'shaved': 'パイパン',
}
_MARKET_ENUM_EN = {
    'swimwear': 'a swimsuit', 'lingerie': 'lingerie', 'uniform_school': 'a school uniform', 'uniform_work': 'a work uniform',
    'casual_street': 'casual street clothes', 'jirai_ryosan': 'jirai-kei fashion', 'kimono_yukata': 'a yukata', 'nude': 'nude',
    'cosplay_like': 'a costume outfit',
    'studio': 'photo studio', 'bedroom': 'bedroom', 'bath': 'bathroom', 'outdoor': 'outdoors', 'office': 'an office', 'kitchen': 'a kitchen', 'daily_home': 'a cozy room',
    'bigbust': 'large breasts', 'slim': 'slim body', 'thick': 'curvy body', 'tanline': 'bikini tan lines', 'footfetish': 'bare feet emphasis',
}


def _market_report_channel():
    try:
        _mid = str(globals().get('DISCORD_MARKET_CHANNEL_ID') or '').strip()
        _cid = int(_mid) if _mid else (list(DISCORD_CHANNEL_IDS)[0] if DISCORD_CHANNEL_IDS else 0)
        return bot.get_channel(_cid) if _cid else None
    except Exception:
        return None


def _load_sold_insights():
    _base = globals().get('OUTPUT_BASE', '')
    _si = (globals().get('_yahoo_sold', {}) or {}).get('insights')
    if _si:
        return _si
    if _base and os.path.exists(_base + '/sold_insights.json'):
        try:
            return json.load(open(_base + '/sold_insights.json', encoding='utf-8'))
        except Exception:
            return {}
    return {}


def _market_top_auctions(n=4):
    _items = (globals().get('_yahoo_sold', {}) or {}).get('items', {}) or {}
    _rows = [a for a in _items.values() if isinstance(a.get('vision'), dict) and not a['vision'].get('excluded') and a.get('url')]
    _rows.sort(key=lambda x: int(x.get('price_jpy') or 0), reverse=True)
    return _rows[:n]


def _market_derive_candidates(insights):
    _stats = (insights or {}).get('stats', {}) or {}
    _cos = [r['value'] for r in _stats.get('costume_genre', [])[:3]] or ['casual_street']
    _sit = [r['value'] for r in _stats.get('situation', [])[:3]] or ['daily_home']
    _fet = [r['value'] for r in _stats.get('fetish_tags', [])[:3]]
    _scene_lines, _prompts = [], []
    for _c in _cos:
        for _s in _sit[:2]:
            _scene_lines.append(_MARKET_ENUM_JA.get(_c, _c) + ' × ' + _MARKET_ENUM_JA.get(_s, _s) + '（実売で強い組み合わせ）')
            _fe = _MARKET_ENUM_EN.get(_fet[0], '') if _fet else ''
            _p = 'a young Japanese woman wearing ' + _MARKET_ENUM_EN.get(_c, 'casual clothes') + ', in ' + _MARKET_ENUM_EN.get(_s, 'a room')
            if _fe:
                _p += ', ' + _fe
            _p += ', photorealistic, natural lighting, amateur smartphone photo'
            _prompts.append(_p)
    return _scene_lines[:6], _prompts[:8]


def _write_market_report_md(insights, reps):
    _base = globals().get('OUTPUT_BASE', '')
    if not _base:
        return
    from datetime import datetime as _dt
    try:
        _dir = _base + '/market_reports'
        os.makedirs(_dir, exist_ok=True)
        _stats = (insights or {}).get('stats', {}) or {}
        _lines = ['# ヤフオク実売レポート ' + _dt.now().strftime('%Y-%m-%d %H:%M'), '',
                  '## インサイト', str(insights.get('insights_ja', '')), '']
        for _k in ('costume_genre', 'composition', 'situation', 'fetish_tags', 'exposure_level', 'realism'):
            _lines.append('## ' + _k)
            for _r in (_stats.get(_k) or [])[:8]:
                _lines.append('- ' + str(_r['value']) + '  ×' + str(_r['count']) + '  中央¥' + str(_r['price_median']) + '  lift' + str(_r['price_lift']))
            _lines.append('')
        _lines.append('## 代表落札（外部リンク）')
        for _a in reps:
            _lines.append('- ¥' + str(_a.get('price_jpy', 0)) + ' ' + str(_a.get('title', ''))[:60] + ' ' + str(_a.get('url', '')))
        with open(_dir + '/' + _dt.now().strftime('%Y-%m-%d') + '.md', 'w', encoding='utf-8') as _f:
            _f.write(chr(10).join(_lines))
    except Exception as _e:
        print(f'  ⚠️ market report md 保存失敗: {_e}')


class MarketApplyView(discord.ui.View):
    """実売レポートの適用ボタン。人間が最終判断（Stock追加/テスト生成/見送り）。timeout つき（日次で新レポートが来る）。"""
    def __init__(self, scene_lines, gen_prompts, channel_id):
        super().__init__(timeout=3600)
        self._scenes = scene_lines or []
        self._prompts = gen_prompts or []
        self._cid = channel_id

    @discord.ui.button(label='シチュ候補をStockに追加', style=discord.ButtonStyle.success)
    async def add_scenes(self, itx: discord.Interaction, btn: discord.ui.Button):
        _fn = globals().get('_scene_pool_add')
        _ck = globals().get('_scene_char_key')
        if not callable(_fn) or not callable(_ck):
            return await itx.response.send_message('この Bridge にはシチュ・ストックがありません（統合Bridge で有効）', ephemeral=True)
        try:
            _added, _total = _fn(_ck(self._cid), self._scenes)
            await itx.response.send_message(f'✅ シチュを {_added} 件追加（現在 {_total} 件）。おまかせ生成に反映されます。', ephemeral=True)
        except Exception as _e:
            await itx.response.send_message(f'⚠️ Stock 追加に失敗: {_e}', ephemeral=True)

    @discord.ui.button(label='この売れ筋でテスト生成', style=discord.ButtonStyle.primary)
    async def test_gen(self, itx: discord.Interaction, btn: discord.ui.Button):
        _gen = globals().get('generate_krea2_discord')
        _pgp = globals().get('_post_generation_pipeline')
        if not callable(_gen) or not callable(_pgp):
            return await itx.response.send_message('この Bridge には Krea2 生成がありません（統合Bridge で有効）', ephemeral=True)
        _ps = self._prompts[:8]
        await itx.response.send_message(f'🎨 売れ筋要素でテスト生成します（{len(_ps)}枚）。検品パイプライン経由で出します。', ephemeral=True)
        _results = []
        for _p in _ps:
            try:
                _r = await asyncio.to_thread(_gen, _p)
                if _r:
                    _results.append(_r)
            except Exception as _e:
                print(f'  ⚠️ market test-gen 失敗: {_e}')
        if _results:
            try:
                await _pgp(itx.channel, self._cid, _results, 'market-test')
            except Exception as _e:
                await itx.followup.send(f'⚠️ 生成後処理に失敗: {_e}', ephemeral=True)

    @discord.ui.button(label='見送り', style=discord.ButtonStyle.secondary)
    async def skip(self, itx: discord.Interaction, btn: discord.ui.Button):
        await itx.response.send_message('了解。今日は見送ります。', ephemeral=True)
        self.stop()


async def _post_market_report(channel, insights, reuse=False):
    if channel is None:
        print('  ⚠️ market report: 投稿先チャンネルが解決できません')
        return
    insights = insights or {}
    _stats = insights.get('stats', {}) or {}
    _emb = discord.Embed(title='📊 ヤフオク実売 売れ筋レポート', color=0xe67e22)
    _emb.description = (str(insights.get('insights_ja', '')) or '（インサイト未生成）')[:1500]

    def _fmt(rows, n=5):
        _l = chr(10).join('・' + str(r['value']) + '  ×' + str(r['count']) + '  中央¥' + format(r['price_median'], ',') + '  lift' + str(r['price_lift']) for r in (rows or [])[:n])
        return _l or '（データ不足）'

    _emb.add_field(name='衣装ジャンル', value=_fmt(_stats.get('costume_genre'))[:1024], inline=False)
    _emb.add_field(name='構図', value=_fmt(_stats.get('composition'))[:1024], inline=True)
    _emb.add_field(name='シチュ', value=_fmt(_stats.get('situation'))[:1024], inline=True)
    _emb.add_field(name='フェチ要素', value=_fmt(_stats.get('fetish_tags'))[:1024], inline=False)
    _emb.add_field(name='リアルvsAI（高値はどちらか）', value=_fmt(_stats.get('realism'))[:1024], inline=False)
    if insights.get('gap_vs_own'):
        _emb.add_field(name='自分が作れてない売れ筋', value=str(insights['gap_vs_own'])[:1024], inline=False)
    if insights.get('saturated_ja'):
        _emb.add_field(name='供給過多（避ける）', value=str(insights['saturated_ja'])[:1024], inline=False)
    _emb.set_footer(text='標本 ' + str(_stats.get('n', 0)) + ' 件 / 全体中央¥' + format(_stats.get('base_price_median', 0), ','))

    _reps = _market_top_auctions(4)
    _links = chr(10).join('[¥' + format(int(a.get('price_jpy') or 0), ',') + ' ' + str(a.get('title', ''))[:38] + '](' + str(a.get('url', '')) + ')' for a in _reps if a.get('url'))
    _content = ('🧾 代表落札（他人の画像は再掲せず外部リンクのみ）:' + chr(10) + _links) if _links else None
    _write_market_report_md(insights, _reps)
    _scene_lines, _gen_prompts = _market_derive_candidates(insights)
    _view = None if reuse else MarketApplyView(_scene_lines, _gen_prompts, getattr(channel, 'id', 0))
    try:
        await channel.send(content=_content, embed=_emb, view=_view)
    except Exception as _e:
        print(f'  ⚠️ market report 送信失敗: {_e}')


async def _run_market_daily(trigger='schedule', notify_channel=None):
    """層1取得 → 層2 Vision分析 → 蒸留 → market_cache 合流 → レポート。二重実行は lock で防止。"""
    _lock = globals().get('_market_scan_lock')
    if _lock is None:
        _lock = asyncio.Lock()
        globals()['_market_scan_lock'] = _lock
    if _lock.locked():
        if notify_channel:
            await notify_channel.send('⏳ 既に実売リサーチ実行中です')
        return {}
    async with _lock:
        print(f'  [market-daily] 開始 trigger={trigger}')
        try:
            await _run_yahoo_sold_research(force=True)
        except Exception as _e:
            print(f'  ⚠️ sold research 失敗: {_e}')
        _ins = {}
        try:
            _ins = await _analyze_sold_market(max_new_images=int(globals().get('SOLD_VISION_DAILY_CAP', 60)))
        except Exception as _e:
            print(f'  ⚠️ sold analyze 失敗: {_e}')
            _ins = (globals().get('_yahoo_sold', {}) or {}).get('insights', {}) or {}
        try:
            globals().setdefault('_market_cache', {})
            _market_cache['sold_insights'] = _ins
        except Exception:
            pass
        _ch = notify_channel or _market_report_channel()
        if _ch:
            await _post_market_report(_ch, _ins)
        return _ins


async def _scheduler_loop():
    """常駐タスク: SCHEDULE_CONFIG に従い毎日 JST 定刻に _run_market_daily。再起動キャッチアップ対応。"""
    from datetime import datetime as _dt, timezone as _tz, timedelta as _td
    _JST = _tz(_td(hours=9))
    globals()['_scheduler_stop'] = False
    _last = {}
    print('🗓️ 実売リサーチ スケジューラを起動しました')
    while not globals().get('_scheduler_stop', False):
        try:
            _cfg = globals().get('SCHEDULE_CONFIG', {}) or {}
            _now = _dt.now(_JST)
            _today = _now.strftime('%Y-%m-%d')
            for _name, _job in _cfg.items():
                if not _job.get('enabled', True):
                    continue
                if _name == 'trend_weekly' and _now.weekday() != 0:
                    continue
                try:
                    _hh, _mm = [int(x) for x in str(_job.get('at', '07:30')).split(':')[:2]]
                except Exception:
                    _hh, _mm = 7, 30
                _due = _now.replace(hour=_hh, minute=_mm, second=0, microsecond=0)
                if _last.get(_name) == _today:
                    continue
                _fire = (_now >= _due) if _job.get('catch_up', True) else (abs((_now - _due).total_seconds()) < 90)
                if _fire:
                    _last[_name] = _today
                    print(f'  [scheduler] {_name} 発火 ({_today})')
                    try:
                        if _name == 'market_daily':
                            await _run_market_daily(trigger='schedule')
                        elif _name == 'trend_weekly':
                            await _run_market_research(force=True)
                    except Exception as _e:
                        print(f'  ⚠️ scheduled {_name} 失敗: {_e}')
        except Exception as _e:
            print(f'  ⚠️ scheduler ループ例外: {_e}')
        await asyncio.sleep(60)


@tree.command(name='market_scan', description='ヤフオク実売データを今すぐ取得→Vision分析→レポート', guild=_GUILD)
async def cmd_market_scan(itx: discord.Interaction):
    if not _ch_ok(itx):
        return await itx.response.send_message('このチャンネルでは使えません', ephemeral=True)
    await itx.response.defer(ephemeral=True)
    try:
        await _run_market_daily(trigger='manual', notify_channel=itx.channel)
        await itx.followup.send('✅ 実売リサーチ完了。レポートを投稿しました。', ephemeral=True)
    except Exception as _e:
        await itx.followup.send(f'⚠️ 実売リサーチ失敗: {_e}', ephemeral=True)


@tree.command(name='market_report', description='最新の実売リサーチ結果を再表示（再取得しない）', guild=_GUILD)
async def cmd_market_report(itx: discord.Interaction):
    if not _ch_ok(itx):
        return await itx.response.send_message('このチャンネルでは使えません', ephemeral=True)
    await itx.response.defer(ephemeral=True)
    _ins = _load_sold_insights()
    if not _ins:
        return await itx.followup.send('まだ実売レポートがありません。/market_scan を実行してください。', ephemeral=True)
    await _post_market_report(itx.channel, _ins, reuse=True)
    await itx.followup.send('✅ 最新レポートを表示しました', ephemeral=True)


@tree.command(name='market_auto', description='毎日の自動リサーチ ON/OFF/状態（action: on/off/status）', guild=_GUILD)
async def cmd_market_auto(itx: discord.Interaction, action: str = 'status'):
    if not _ch_ok(itx):
        return await itx.response.send_message('このチャンネルでは使えません', ephemeral=True)
    _cfg = globals().setdefault('SCHEDULE_CONFIG', {})
    _job = _cfg.setdefault('market_daily', {'enabled': True, 'at': '07:30', 'catch_up': True})
    _a = (action or 'status').lower().strip()
    if _a in ('on', 'off'):
        _job['enabled'] = (_a == 'on')
    _state = 'ON' if _job.get('enabled', True) else 'OFF'
    _mid = str(globals().get('DISCORD_MARKET_CHANNEL_ID') or '').strip() or '(DISCORD_CHANNEL_IDS 先頭)'
    _apify = 'あり' if str(globals().get('APIFY_TOKEN', '') or '') else 'なし（aucfan CSV 経路のみ）'
    await itx.response.send_message(
        '🗓️ 自動リサーチ: **' + _state + '**（毎日 JST ' + str(_job.get('at', '07:30')) + '）' + chr(10)
        + '投稿先: ' + _mid + ' / Apify: ' + _apify + chr(10)
        + '手動は /market_scan、再表示は /market_report', ephemeral=True)


'''

# ── cell7: scheduler task 起動（heartbeat task の直後）───────────────
C7_START_ANCHOR = "    _heartbeat_task = asyncio.create_task(_heartbeat_loop()) if str(globals().get('HEARTBEAT_URL', '') or '') else None\n"
C7_START_ADD = (
    "    _heartbeat_task = asyncio.create_task(_heartbeat_loop()) if str(globals().get('HEARTBEAT_URL', '') or '') else None\n"
    "    globals()['_scheduler_stop'] = False\n"
    "    _scheduler_task = asyncio.create_task(_scheduler_loop()) if globals().get('SCHEDULE_CONFIG') else None\n"
)

# ── cell7: finally で scheduler 停止（comfy watchdog 停止の直後）─────
C7_STOP_ANCHOR = "    globals()['_comfy_watchdog_stop'] = True   # ComfyUI watchdog を止める（bot 停止後に勝手に再起動させない）\n"
C7_STOP_ADD = (
    "    globals()['_comfy_watchdog_stop'] = True   # ComfyUI watchdog を止める（bot 停止後に勝手に再起動させない）\n"
    "    globals()['_scheduler_stop'] = True   # 実売リサーチ スケジューラを止める\n"
)


def main():
    nb = json.load(open(NB, encoding='utf-8'))
    c1 = nb['cells'][1]
    c5 = nb['cells'][5]
    c7 = nb['cells'][7]
    s1 = _cell_src(c1)
    s5 = _cell_src(c5)
    s7 = _cell_src(c7)

    s1 = repl_once(s1, C1_ANCHOR, C1_ANCHOR + C1_ADD, 'cell1 SCHEDULE_CONFIG')
    s5 = repl_once(s5, C5_INJ_OLD, C5_INJ_NEW, 'cell5 inject v2')
    s7 = repl_once(s7, C7_ANCHOR, C7_BLOCK + C7_ANCHOR, 'cell7 market block')
    s7 = repl_once(s7, C7_START_ANCHOR, C7_START_ADD, 'cell7 scheduler start')
    s7 = repl_once(s7, C7_STOP_ANCHOR, C7_STOP_ADD, 'cell7 scheduler stop')

    for tag, src in (('cell1', s1), ('cell5', s5), ('cell7', s7)):
        try:
            ast.parse(src)
        except SyntaxError as e:
            print(f'❌ {tag} 構文エラー: {e}')
            sys.exit(1)

    _set_cell(c1, s1)
    _set_cell(c5, s5)
    _set_cell(c7, s7)

    with open(NB, 'w', encoding='utf-8') as f:
        json.dump(nb, f, ensure_ascii=False, indent=1)
        f.write('\n')

    json.load(open(NB, encoding='utf-8'))
    print('OK: _patch_market_daily_base.py 適用完了（層3 スケジューラ＋レポート＋還流 + /market_scan /market_report /market_auto）')


if __name__ == '__main__':
    main()
