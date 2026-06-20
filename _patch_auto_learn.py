#!/usr/bin/env python3
"""自動学習 + アダルト市場リサーチ + サブエージェント パッチ

synbai_discord_bridge.ipynb（base）に以下を追加:
  Phase 1: 承認画像の Sonnet Vision 自動学習（_finalize_review / _bulk_save フック）
  Phase 2: Civitai NSFW API + Grok Web 検索による市場リサーチ
  Phase 3: サブエージェント（asyncio.create_task レジストリ）

スラッシュ: 28 → 33（+/learn_show /distill_visual /research /research_show /agents）
"""
import ast, json, sys, os

NB_PATH = 'synbai_discord_bridge.ipynb'


def repl_once(src: str, old: str, new: str, label: str) -> str:
    n = src.count(old)
    if n == 0:
        raise ValueError(f'[{label}] anchor not found:\n{old[:120]!r}')
    if n > 1:
        raise ValueError(f'[{label}] anchor appears {n} times (expected 1):\n{old[:120]!r}')
    return src.replace(old, new, 1)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Cell 1: ENABLE_AUTO_LEARN フラグ
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
def patch_cell1(src: str) -> str:
    src = repl_once(src,
        "ENABLE_AUTO_QA      = True",
        "ENABLE_AUTO_QA      = True\n"
        "ENABLE_AUTO_LEARN   = True   # 承認画像を Sonnet Vision で自動分析・蓄積",
        'C1-enable-auto-learn')
    return src


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Cell 5: ヘルパー全体
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# ── 新データ構造（_good_examples 近傍に追加）──────────────
_DATA_STRUCTURES = r"""
_visual_examples: list = []   # 承認画像の Vision 分析結果（max 100、Drive 永続）
_VISUAL_LEARN_PATH: str = ''
_VISUAL_DISTILL_PATH: str = ''
_visual_distilled: dict = {}

_market_cache: dict = {
    'civitai_nsfw': {},
    'jp_adult_market': {},
    'combined_insights': '',
    'last_combined': '',
}
_MARKET_CACHE_PATH: str = ''
_MARKET_CACHE_TTL_DAYS = 3

_sub_agents: dict = {}  # task_id -> {type, status, started, result, error, task}
"""

# ── _init_learn_path 拡張（visual/market パス追加）──────────
_INIT_LEARN_EXTENSION = r"""
def _init_learn_path():
    global _LEARN_JSON_PATH, _VISUAL_LEARN_PATH, _VISUAL_DISTILL_PATH, _MARKET_CACHE_PATH
    if 'OUTPUT_BASE' in globals() and globals()['OUTPUT_BASE']:
        _LEARN_JSON_PATH = globals()['OUTPUT_BASE'] + '/learned_examples.json'
        _VISUAL_LEARN_PATH = globals()['OUTPUT_BASE'] + '/visual_learned_examples.json'
        _VISUAL_DISTILL_PATH = globals()['OUTPUT_BASE'] + '/visual_distilled_knowledge.json'
        _MARKET_CACHE_PATH = globals()['OUTPUT_BASE'] + '/market_cache.json'
"""

# ── 新関数ブロック（参考画像分析セクションの直前に挿入）──────
_NEW_FUNCTIONS = r'''

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 自動学習: 承認画像の Sonnet Vision 分析 + 蓄積 + 蒸留
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def _load_visual_examples():
    global _visual_examples
    if _VISUAL_LEARN_PATH and os.path.isfile(_VISUAL_LEARN_PATH):
        try:
            with open(_VISUAL_LEARN_PATH, 'r', encoding='utf-8') as f:
                _visual_examples = json.loads(f.read())
            print(f'  [learn] ビジュアル学習例を {len(_visual_examples)} 件復元')
        except Exception as e:
            print(f'  ⚠️ ビジュアル学習例の復元失敗: {e}')

def _save_visual_examples():
    if not _VISUAL_LEARN_PATH:
        return
    try:
        with open(_VISUAL_LEARN_PATH, 'w', encoding='utf-8') as f:
            f.write(json.dumps(_visual_examples, ensure_ascii=False, indent=1))
    except Exception as e:
        print(f'  ⚠️ ビジュアル学習例の保存失敗: {e}')

def _load_visual_distilled():
    global _visual_distilled
    if _VISUAL_DISTILL_PATH and os.path.isfile(_VISUAL_DISTILL_PATH):
        try:
            with open(_VISUAL_DISTILL_PATH, 'r', encoding='utf-8') as f:
                _visual_distilled = json.loads(f.read())
            print(f'  [learn] ビジュアル蒸留知識を復元')
        except Exception as e:
            print(f'  ⚠️ ビジュアル蒸留知識の復元失敗: {e}')

def _save_visual_distilled():
    if not _VISUAL_DISTILL_PATH:
        return
    try:
        with open(_VISUAL_DISTILL_PATH, 'w', encoding='utf-8') as f:
            f.write(json.dumps(_visual_distilled, ensure_ascii=False, indent=1))
    except Exception as e:
        print(f'  ⚠️ ビジュアル蒸留知識の保存失敗: {e}')

def _format_visual_distilled_for_injection() -> str:
    if not _visual_distilled:
        return ''
    parts = []
    for k, v in _visual_distilled.items():
        if isinstance(v, list):
            parts.append(f'  {k}: {", ".join(str(x) for x in v[:10])}')
        elif isinstance(v, str) and v:
            parts.append(f'  {k}: {v[:200]}')
    if not parts:
        return ''
    return (
        chr(10) + '【ビジュアル自動学習から蒸留した知見（承認画像の Vision 分析による）】' + chr(10)
        + chr(10).join(parts) + chr(10)
    )

def _load_market_cache():
    global _market_cache
    if _MARKET_CACHE_PATH and os.path.isfile(_MARKET_CACHE_PATH):
        try:
            with open(_MARKET_CACHE_PATH, 'r', encoding='utf-8') as f:
                loaded = json.loads(f.read())
            _market_cache.update(loaded)
            print(f'  [market] 市場キャッシュを復元')
        except Exception as e:
            print(f'  ⚠️ 市場キャッシュの復元失敗: {e}')

def _save_market_cache():
    if not _MARKET_CACHE_PATH:
        return
    try:
        with open(_MARKET_CACHE_PATH, 'w', encoding='utf-8') as f:
            f.write(json.dumps(_market_cache, ensure_ascii=False, indent=1))
    except Exception as e:
        print(f'  ⚠️ 市場キャッシュの保存失敗: {e}')

def _format_market_for_injection() -> str:
    combined = _market_cache.get('combined_insights', '')
    if not combined:
        return ''
    return (
        chr(10) + '【アダルト市場リサーチ（自動取得・Civitai + ヤフオク/FANZA/DLsite）】' + chr(10)
        + combined[:800] + chr(10)
    )

async def _analyze_approved_image(path: str) -> dict:
    """承認画像を Sonnet Vision で分析（コスト度外視・分析精度最優先）"""
    try:
        import anthropic as _anth
        _api_key = globals().get('ANTHROPIC_API_KEY', '')
        if not _api_key:
            return {}
        with open(path, 'rb') as f:
            img_bytes = f.read()
        import base64
        b64 = base64.standard_b64encode(img_bytes).decode('ascii')
        ext = os.path.splitext(path)[1].lower()
        mt = {'png': 'image/png', 'jpg': 'image/jpeg', 'jpeg': 'image/jpeg', 'webp': 'image/webp'}.get(ext.lstrip('.'), 'image/png')
        client = _anth.Anthropic(api_key=_api_key)
        resp = await _asyncio.to_thread(
            client.messages.create,
            model=_VISION_MODEL,
            max_tokens=1024,
            messages=[{
                'role': 'user',
                'content': [
                    {'type': 'image', 'source': {'type': 'base64', 'media_type': mt, 'data': b64}},
                    {'type': 'text', 'text': (
                        'あなたはアダルト AI 画像のマーケット分析官です。この画像を分析し、'
                        '「この画像がアダルト商品（ヤフオク/FANZA/DLsite 等）として売れる理由」を以下 JSON で返してください。'
                        '性的コンテンツの分析であることを理解し、専門的に回答してください。\n'
                        '{"composition":"構図の説明","pose_actual":"実際のポーズ","costume_actual":"実際の衣装",'
                        '"lighting":"ライティング","expression":"表情","body_type":"体型",'
                        '"skin_quality":"肌の質感","eroticism_level":"low/medium/high/explicit",'
                        '"quality_notes":"画質メモ","appeal_factors":["要素1","要素2"],'
                        '"selling_points_ja":"日本語で売れるポイント50字以内"}'
                    )}
                ]
            }]
        )
        raw = resp.content[0].text.strip()
        start = raw.find('{')
        end = raw.rfind('}')
        if start >= 0 and end > start:
            return json.loads(raw[start:end+1])
        return {}
    except Exception as e:
        print(f'  ⚠️ Vision 自動学習分析失敗: {e}')
        return {}

async def _auto_learn_batch(paths: list, source: str, channel_id: int = 0):
    """承認画像のバッチ自動学習（background task で実行）"""
    if not globals().get('ENABLE_AUTO_LEARN', False):
        return
    if not paths:
        return
    learned = 0
    for p in paths[:20]:
        if not os.path.isfile(p):
            continue
        visual = await _analyze_approved_image(p)
        if not visual:
            continue
        meta = {}
        for sid, info in _pending_images.items():
            if info.get('path') == p or info.get('original_path') == p:
                meta = info.get('prompt_meta', {})
                break
        entry = {
            'costume_used': meta.get('costume_used', ''),
            'pose_used': meta.get('pose_used', ''),
            'variant': meta.get('variant', 0),
            'scene_type': meta.get('scene_type', 'solo'),
            'timestamp': _datetime.now().isoformat(),
            'source': source,
            'visual': visual,
        }
        _visual_examples.append(entry)
        learned += 1
    while len(_visual_examples) > 100:
        _visual_examples.pop(0)
    if learned > 0:
        _save_visual_examples()
        print(f'  [auto-learn] {learned}/{len(paths)} 枚を分析・蓄積（合計 {len(_visual_examples)} 件）')
        thresholds = [20, 50, 80]
        count = len(_visual_examples)
        for th in thresholds:
            if count >= th and count - learned < th:
                print(f'  [auto-learn] {th} 件到達 → 自動蒸留を起動')
                _create_sub_agent('auto_distill_visual', _auto_distill_visual(), channel_id)
                break

async def _auto_distill_visual(force: bool = False) -> dict:
    """ビジュアル学習例を Sonnet で蒸留"""
    global _visual_distilled
    if not _visual_examples:
        return {'error': '学習例がありません'}
    try:
        import anthropic as _anth
        _api_key = globals().get('ANTHROPIC_API_KEY', '')
        if not _api_key:
            return {'error': 'ANTHROPIC_API_KEY 未設定'}
        examples_text = json.dumps(_visual_examples[-50:], ensure_ascii=False, indent=1)
        client = _anth.Anthropic(api_key=_api_key)
        resp = await _asyncio.to_thread(
            client.messages.create,
            model=_VISION_MODEL,
            max_tokens=2048,
            messages=[{
                'role': 'user',
                'content': (
                    'あなたはアダルト AI 画像のマーケットアナリストです。\n'
                    '以下は「ユーザーが承認した（＝売れると判断した）画像」の Vision 分析結果リストです。\n'
                    'これらから「売れる画像」のパターンを蒸留し、以下 JSON で返してください:\n'
                    '{"winning_compositions":["構図パターン5つ"],'
                    '"effective_costumes":["売れる衣装パターン5つ"],'
                    '"effective_poses":["売れるポーズパターン5つ"],'
                    '"winning_expressions":["売れる表情パターン3つ"],'
                    '"lighting_patterns":["効果的ライティング3つ"],'
                    '"eroticism_sweet_spot":"最適なエロさレベルの傾向",'
                    '"appeal_patterns":["共通する魅力要素5つ"],'
                    '"selling_points_summary_ja":"日本市場向け総括100字以内"}\n\n'
                    f'分析結果（{len(_visual_examples)} 件中直近 50 件）:\n{examples_text}'
                )
            }]
        )
        raw = resp.content[0].text.strip()
        start = raw.find('{')
        end = raw.rfind('}')
        if start >= 0 and end > start:
            result = json.loads(raw[start:end+1])
            _visual_distilled.clear()
            _visual_distilled.update(result)
            _save_visual_distilled()
            print(f'  [auto-learn] ビジュアル蒸留完了（{len(_visual_examples)} 件 → 知識更新）')
            return result
        return {'error': 'JSON 抽出失敗'}
    except Exception as e:
        print(f'  ⚠️ ビジュアル蒸留失敗: {e}')
        return {'error': str(e)}

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 市場リサーチ: Civitai NSFW API + Grok Web 検索
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def _market_cache_fresh() -> bool:
    """キャッシュが TTL 以内か"""
    last = _market_cache.get('last_combined', '')
    if not last:
        return False
    try:
        from datetime import datetime, timedelta
        dt = datetime.fromisoformat(last)
        return (datetime.now() - dt).days < _MARKET_CACHE_TTL_DAYS
    except Exception:
        return False

def _fetch_civitai_nsfw_trends() -> dict:
    """Civitai NSFW トレンド取得（認証不要、~60 req/min）"""
    try:
        resp = requests.get('https://civitai.com/api/v1/images', params={
            'limit': 50, 'sort': 'Most Reactions', 'nsfw': 'true', 'period': 'Week',
        }, timeout=30)
        resp.raise_for_status()
        items = resp.json().get('items', [])
        if not items:
            return {'summary': 'データなし'}
        from collections import Counter
        tag_counter = Counter()
        styles = []
        total_reactions = 0
        for item in items:
            for tag in item.get('tags', []):
                tag_counter[tag] += 1
            meta = item.get('meta') or {}
            if meta.get('Model'):
                styles.append(meta['Model'])
            stats = item.get('stats') or {}
            total_reactions += stats.get('heartCount', 0) + stats.get('likeCount', 0)
        return {
            'trending_tags': [t for t, _ in tag_counter.most_common(20)],
            'popular_models': list(set(styles))[:10],
            'total_reactions': total_reactions,
            'sample_count': len(items),
            'last_fetch': _datetime.now().isoformat(),
        }
    except Exception as e:
        print(f'  ⚠️ Civitai API エラー: {e}')
        return {'error': str(e)}

async def _research_adult_market_via_grok() -> dict:
    """Grok Web 検索でヤフオク/FANZA/DLsite のアダルト AI 画像トレンドを調査"""
    _xai_key = globals().get('XAI_API_KEY', '')
    if not _xai_key:
        return {'summary': 'XAI_API_KEY 未設定のため日本市場リサーチは省略'}
    queries = [
        'ヤフオク AI グラビア ポスター 売れ筋 2026年 価格帯 人気カテゴリ アダルト',
        'FANZA DLsite AI画像 同人 売上ランキング トレンド 2026 アダルト',
        'AI生成 アダルト画像 販売 日本市場 トレンド 衣装 ポーズ 価格帯',
    ]
    all_results = []
    try:
        from openai import OpenAI
        grok_client = OpenAI(api_key=_xai_key, base_url='https://api.x.ai/v1')
        for q in queries:
            resp = await _asyncio.to_thread(
                grok_client.chat.completions.create,
                model=globals().get('GROK_MODEL_VIDEO', 'grok-4'),
                max_tokens=1024,
                messages=[{
                    'role': 'user',
                    'content': (
                        f'ウェブを検索して回答してください。\n{q}\n\n'
                        '具体的な売れ筋カテゴリ・価格帯・人気衣装/ポーズ/コンセプトをリストアップしてください。'
                    )
                }]
            )
            text = resp.choices[0].message.content or ''
            all_results.append(text[:500])
        return {
            'raw_results': all_results,
            'last_fetch': _datetime.now().isoformat(),
        }
    except Exception as e:
        print(f'  ⚠️ Grok 市場リサーチエラー: {e}')
        return {'error': str(e)}

async def _combine_market_insights(civitai: dict, jp_market: dict) -> str:
    """Civitai + 日本市場データを Sonnet で統合分析"""
    try:
        import anthropic as _anth
        _api_key = globals().get('ANTHROPIC_API_KEY', '')
        if not _api_key:
            parts = []
            if civitai.get('trending_tags'):
                parts.append(f'Civitai NSFW トレンドタグ: {", ".join(civitai["trending_tags"][:10])}')
            raw = jp_market.get('raw_results', [])
            for r in raw[:2]:
                parts.append(r[:200])
            return chr(10).join(parts) if parts else ''
        data_text = json.dumps({'civitai': civitai, 'jp_market': jp_market}, ensure_ascii=False)[:3000]
        client = _anth.Anthropic(api_key=_api_key)
        resp = await _asyncio.to_thread(
            client.messages.create,
            model=_VISION_MODEL,
            max_tokens=1024,
            messages=[{
                'role': 'user',
                'content': (
                    'あなたはアダルト AI 画像の市場アナリストです。\n'
                    '以下の2つのデータソースを統合分析し、日本語で「今週の推奨」を 500 字以内でまとめてください:\n'
                    '- 世界トレンド（Civitai NSFW）vs 日本市場（ヤフオク/FANZA/DLsite）のギャップ\n'
                    '- 今週の推奨衣装・ポーズ・コンセプト・価格帯\n'
                    '- 売れるクオリティ水準\n\n'
                    f'データ:\n{data_text}'
                )
            }]
        )
        return resp.content[0].text.strip()[:800]
    except Exception as e:
        print(f'  ⚠️ 市場統合分析失敗: {e}')
        return ''

async def _run_market_research(force: bool = False) -> dict:
    """市場リサーチを実行（キャッシュ有効なら再利用）"""
    global _market_cache
    if not force and _market_cache_fresh():
        return {'cached': True, 'combined': _market_cache.get('combined_insights', '')}
    civitai = await _asyncio.to_thread(_fetch_civitai_nsfw_trends)
    jp_market = await _research_adult_market_via_grok()
    combined = await _combine_market_insights(civitai, jp_market)
    _market_cache['civitai_nsfw'] = civitai
    _market_cache['jp_adult_market'] = jp_market
    _market_cache['combined_insights'] = combined
    _market_cache['last_combined'] = _datetime.now().isoformat()
    _save_market_cache()
    print(f'  [market] 市場リサーチ完了（Civitai tags={len(civitai.get("trending_tags", []))}, 統合要約={len(combined)}字）')
    return {'cached': False, 'combined': combined}

async def _maybe_refresh_market_cache():
    """起動時: キャッシュが古ければバックグラウンドでリサーチ"""
    if _market_cache_fresh():
        print('  [market] キャッシュ有効（リフレッシュ不要）')
        return
    try:
        result = await _run_market_research(force=True)
        print(f'  [market] 起動時リフレッシュ完了: {len(result.get("combined",""))}字')
    except Exception as e:
        print(f'  ⚠️ 市場キャッシュ起動時リフレッシュ失敗: {e}')

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# サブエージェント: asyncio.create_task レジストリ
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def _create_sub_agent(agent_type: str, coro, channel_id: int = 0) -> str:
    """バックグラウンドタスクを登録・開始。task_id を返す。"""
    import _asyncio as _aio_mod
    task_id = f'{agent_type}_{_datetime.now().strftime("%H%M%S")}'
    async def _wrapper():
        try:
            _sub_agents[task_id]['status'] = 'running'
            result = await coro
            _sub_agents[task_id]['status'] = 'done'
            _sub_agents[task_id]['result'] = str(result)[:500] if result else 'ok'
        except Exception as e:
            _sub_agents[task_id]['status'] = 'error'
            _sub_agents[task_id]['error'] = str(e)[:300]
            print(f'  ⚠️ sub-agent {task_id} エラー: {e}')
    task = _asyncio.get_event_loop().create_task(_wrapper())
    _sub_agents[task_id] = {
        'type': agent_type,
        'status': 'starting',
        'started': _datetime.now().isoformat(),
        'channel_id': channel_id,
        'result': None,
        'error': None,
        'task': task,
    }
    _cleanup_old_agents()
    return task_id

def _cleanup_old_agents():
    """1 時間経過したエントリを削除"""
    now = _datetime.now()
    to_del = []
    for tid, info in _sub_agents.items():
        try:
            from datetime import datetime
            started = datetime.fromisoformat(info['started'])
            if (now - started).total_seconds() > 3600:
                to_del.append(tid)
        except Exception:
            pass
    for tid in to_del:
        _sub_agents.pop(tid, None)

def _get_agents_status() -> str:
    """サブエージェント状態を文字列で返す"""
    if not _sub_agents:
        return '実行中・完了済みタスクなし'
    lines = []
    for tid, info in sorted(_sub_agents.items(), key=lambda x: x[1].get('started', '')):
        status_icon = {'starting': '🔄', 'running': '⏳', 'done': '✅', 'error': '❌'}.get(info['status'], '❓')
        line = f'{status_icon} {tid} [{info["type"]}] {info["status"]}'
        if info.get('error'):
            line += f' — {info["error"][:60]}'
        elif info.get('result') and info['status'] == 'done':
            line += f' — {info["result"][:60]}'
        lines.append(line)
    return chr(10).join(lines)

# 起動時に Visual/Market を復元
try:
    _load_visual_examples()
except Exception:
    pass
try:
    _load_visual_distilled()
except Exception:
    pass
try:
    _load_market_cache()
except Exception:
    pass

'''

# ── NL ツール run_market_research 定義 ──────────────────
_NL_TOOL_MARKET = r"""    {
        'type': 'function',
        'function': {
            'name': 'run_market_research',
            'description': 'アダルト市場リサーチを実行（Civitai NSFW トレンド + ヤフオク/FANZA/DLsite の売れ筋分析）。「トレンド調べて」「市場リサーチして」「売れ筋は？」等で呼ぶ。キャッシュ有効なら即返却。',
            'parameters': {
                'type': 'object',
                'properties': {
                    'force': {
                        'type': 'boolean',
                        'description': '強制リフレッシュ（キャッシュ無視）',
                    },
                },
            },
        },
    },
"""

# ── run_market_research ツール実行ディスパッチ ──────────────
_TOOL_DISPATCH_MARKET = r"""
        if tool_name == 'run_market_research':
            _force = params.get('force', False)
            if not _force and _market_cache_fresh():
                _cached = _market_cache.get('combined_insights', '')
                if _cached:
                    await channel.send('📊 市場リサーチ結果（キャッシュ）を確認しました。')
                    return f'市場リサーチ結果:\n{_cached[:1500]}'
            _task_id = _create_sub_agent('market_research', _run_market_research(force=_force), channel_id)
            await channel.send(f'🔍 市場リサーチを開始しました（タスク: {_task_id}）。数分かかります。完了後に自動反映されます。')
            return (f'市場リサーチ開始（バックグラウンド）: {_task_id}。'
                    '結果は次のメッセージ以降に自動反映される。今すぐ結果は参照できない。'
                    'ユーザーには「しばらくお待ちください」と伝えよ。run_market_research を再度呼ぶな。')

"""


# ── _finalize_review フック（return 直前に auto-learn 起動）────
_FINALIZE_HOOK_OLD = (
    "    return {'ok': True, 'saved': total_saved, 'summary': summary}"
)
_FINALIZE_HOOK_NEW = (
    "    # ── 自動学習: 承認画像を Vision で分析・蓄積 ──\n"
    "    if globals().get('ENABLE_AUTO_LEARN', False) and approved_paths:\n"
    "        _create_sub_agent('auto_learn', _auto_learn_batch(approved_paths, 'swipe_review', channel.id if channel else 0), channel.id if channel else 0)\n"
    "    return {'ok': True, 'saved': total_saved, 'summary': summary}"
)

# ── _finalize_review: approved_paths 収集（summary 直前に挿入）────
# 保存失敗行 + summary 行の組み合わせは _finalize_review 内で一意
_FINALIZE_COLLECT_OLD = (
    "    if fail_n:\n"
    "        lines.append(f'　• ⚠️ 保存失敗 {fail_n} 枚')\n"
    "    summary = '\\n'.join(lines)"
)
_FINALIZE_COLLECT_NEW = (
    "    if fail_n:\n"
    "        lines.append(f'　• ⚠️ 保存失敗 {fail_n} 枚')\n"
    "    approved_paths = [_pending_images[sid]['path'] for sid in judgements if judgements[sid] == 'approved' and sid in _pending_images and 'path' in _pending_images[sid]]\n"
    "    summary = '\\n'.join(lines)"
)


# ── _bulk_save フック（auto-learn を return 直前に挿入）────
# print(f'  ⚠️  _bulk_save') は _bulk_save 内でのみ出現→一意
_BULK_SAVE_OLD = (
    "            print(f'  ⚠️  _bulk_save {sid}: {e}')\n"
    "            fail_count += 1\n"
    "    return {'ok_count': ok_count, 'fail_count': fail_count}"
)
_BULK_SAVE_NEW = (
    "            print(f'  ⚠️  _bulk_save {sid}: {e}')\n"
    "            fail_count += 1\n"
    "    # ── 自動学習: 保存成功画像を Vision で分析 ──\n"
    "    if globals().get('ENABLE_AUTO_LEARN', False) and ok_paths:\n"
    "        _create_sub_agent('auto_learn', _auto_learn_batch(ok_paths, 'bulk_save', channel_id), channel_id)\n"
    "    return {'ok_count': ok_count, 'fail_count': fail_count}"
)

# _bulk_save: ok_paths 収集（_save_selected は cell5 全体で 1 箇所のみ）
_BULK_SAVE_COLLECT_OLD = (
    "            await _asyncio.to_thread(_save_selected, info['path'], sid)\n"
    "            ok_count += 1"
)
_BULK_SAVE_COLLECT_NEW = (
    "            await _asyncio.to_thread(_save_selected, info['path'], sid)\n"
    "            ok_paths.append(info['path'])\n"
    "            ok_count += 1"
)

# _bulk_save: ok_paths 初期化（関数シグネチャを含めて一意化）
_BULK_SAVE_INIT_OLD = (
    "async def _bulk_save(channel_id: int) -> dict:\n"
    "    sel      = list(_get_selection(channel_id))\n"
    "    ok_count = fail_count = 0"
)
_BULK_SAVE_INIT_NEW = (
    "async def _bulk_save(channel_id: int) -> dict:\n"
    "    sel      = list(_get_selection(channel_id))\n"
    "    ok_count = fail_count = 0\n"
    "    ok_paths = []"
)


def patch_cell5(src: str) -> str:
    # 1. データ構造追加（_LEARN_JSON_PATH の直後）
    src = repl_once(src,
        "_LEARN_JSON_PATH: str = ''",
        "_LEARN_JSON_PATH: str = ''" + _DATA_STRUCTURES,
        'C5-data-structures')

    # 2. _init_learn_path 拡張
    src = repl_once(src,
        "def _init_learn_path():\n"
        "    global _LEARN_JSON_PATH\n"
        "    if 'OUTPUT_BASE' in globals() and globals()['OUTPUT_BASE']:\n"
        "        _LEARN_JSON_PATH = globals()['OUTPUT_BASE'] + '/learned_examples.json'",
        _INIT_LEARN_EXTENSION.strip(),
        'C5-init-learn-path')

    # 3. 新関数ブロック挿入（参考画像分析セクションの直前）
    src = repl_once(src,
        "# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "# 参考画像分析: Claude Vision → costume/pose 抽出\n"
        "# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        _NEW_FUNCTIONS +
        "# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "# 参考画像分析: Claude Vision → costume/pose 抽出\n"
        "# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        'C5-new-functions')

    # 4. _finalize_review: approved_paths 収集
    src = repl_once(src,
        _FINALIZE_COLLECT_OLD,
        _FINALIZE_COLLECT_NEW,
        'C5-finalize-collect')

    # 5. _finalize_review: auto-learn フック
    src = repl_once(src,
        _FINALIZE_HOOK_OLD,
        _FINALIZE_HOOK_NEW,
        'C5-finalize-hook')

    # 6. _bulk_save: ok_paths 初期化
    src = repl_once(src,
        _BULK_SAVE_INIT_OLD,
        _BULK_SAVE_INIT_NEW,
        'C5-bulk-save-init')

    # 7. _bulk_save: ok_paths 収集
    src = repl_once(src,
        _BULK_SAVE_COLLECT_OLD,
        _BULK_SAVE_COLLECT_NEW,
        'C5-bulk-save-collect')

    # 8. _bulk_save: auto-learn フック
    src = repl_once(src,
        _BULK_SAVE_OLD,
        _BULK_SAVE_NEW,
        'C5-bulk-save-hook')

    # 9. NL ツール run_market_research 追加（test_mosaic と get_queue_count の間）
    src = repl_once(src,
        "    },\n"
        "    {\n"
        "        'type': 'function',\n"
        "        'function': {\n"
        "            'name': 'get_queue_count',",
        "    },\n" + _NL_TOOL_MARKET +
        "    {\n"
        "        'type': 'function',\n"
        "        'function': {\n"
        "            'name': 'get_queue_count',",
        'C5-nl-tool-market')

    # 10. run_market_research ツール実行ディスパッチ
    #     test_mosaic の dispatch の直後（キュー系コメントの前）に挿入
    src = repl_once(src,
        "        # ── キュー系 ─────────────────────────────────────────────\n"
        "        if tool_name == 'get_queue_count':",
        _TOOL_DISPATCH_MARKET.rstrip() + "\n\n"
        "        # ── キュー系 ─────────────────────────────────────────────\n"
        "        if tool_name == 'get_queue_count':",
        'C5-tool-dispatch-market')

    # 11. run_market_research はクエリ系ツールのため _HEAVY_TOOLS に追加しない
    # （追加すると generation スロットを消費し generate_yahuoku が同ターンで呼べなくなる）
    if "_HEAVY_TOOLS" in src and "'run_market_research'" in src:
        src = src.replace(
            "_HEAVY_TOOLS = {'generate_yahuoku', 'bulk_mosaic', 'run_market_research'}",
            "_HEAVY_TOOLS = {'generate_yahuoku', 'bulk_mosaic'}")

    # 12. chat_turn: _visual_distill_inject + _market_inject 計算を _distill_inject の直後に追加
    src = repl_once(src,
        "            _distill_inject = _format_distilled_for_injection()",
        "            _distill_inject = _format_distilled_for_injection()\n"
        "            _visual_distill_inject = _format_visual_distilled_for_injection()\n"
        "            _market_inject = _format_market_for_injection()",
        'C5-inject-computation')

    # 13. _full_system 拡張（committed 版は _ckpt_inject 等がまだない簡素版）
    src = repl_once(src,
        "_full_system = (_CHAT_SYSTEM\n"
        "                           + (_distill_inject if _distill_inject else '')\n"
        "                           + (_learn_inject if _learn_inject else '')\n"
        "                           + extra_system)",
        "_full_system = (_CHAT_SYSTEM\n"
        "                           + (_distill_inject if _distill_inject else '')\n"
        "                           + (_learn_inject if _learn_inject else '')\n"
        "                           + (_visual_distill_inject if _visual_distill_inject else '')\n"
        "                           + (_market_inject if _market_inject else '')\n"
        "                           + extra_system)",
        'C5-full-system')

    return src


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Cell 7: スラッシュコマンド + 起動時タスク
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_NEW_SLASH_COMMANDS = r'''

# ── 自動学習 + 市場リサーチ ──────────────────────────────

@tree.command(name="learn_show", description="学習状況を表示（手動+自動ビジュアル+蒸留状態）", guild=_GUILD)
async def cmd_learn_show(itx: discord.Interaction):
    if not _ch_ok(itx):
        return await itx.response.send_message('このチャンネルでは使えません', ephemeral=True)
    lines = ['📚 **学習状況**']
    lines.append(f'手動学習例: {len(_good_examples)} 件')
    lines.append(f'自動ビジュアル学習例: {len(_visual_examples)} 件')
    _dist_status = '蒸留済み ✅' if _distilled_knowledge else '未蒸留'
    lines.append(f'手動蒸留: {_dist_status}')
    _vdist_status = '蒸留済み ✅' if _visual_distilled else '未蒸留'
    lines.append(f'ビジュアル蒸留: {_vdist_status}')
    _market_status = '有効 ✅' if _market_cache_fresh() else '期限切れ/未取得'
    lines.append(f'市場キャッシュ: {_market_status}')
    last = _market_cache.get('last_combined', '')
    if last:
        lines.append(f'最終リサーチ: {last[:19]}')
    await itx.response.send_message('\n'.join(lines), ephemeral=True)


@tree.command(name="distill_visual", description="ビジュアル自動学習例を手動蒸留", guild=_GUILD)
async def cmd_distill_visual(itx: discord.Interaction):
    if not _ch_ok(itx):
        return await itx.response.send_message('このチャンネルでは使えません', ephemeral=True)
    if len(_visual_examples) < 5:
        return await itx.response.send_message(f'ビジュアル学習例が {len(_visual_examples)} 件しかありません（最低 5 件必要）', ephemeral=True)
    await itx.response.defer(ephemeral=True)
    result = await _auto_distill_visual(force=True)
    if 'error' in result:
        await itx.followup.send(f'⚠️ 蒸留失敗: {result["error"]}', ephemeral=True)
    else:
        summary = result.get('selling_points_summary_ja', json.dumps(result, ensure_ascii=False)[:300])
        await itx.followup.send(f'✅ ビジュアル蒸留完了（{len(_visual_examples)} 件 → 知識更新）\n{summary}', ephemeral=True)


@tree.command(name="research", description="アダルト市場リサーチ実行（Civitai + ヤフオク/FANZA）", guild=_GUILD)
async def cmd_research(itx: discord.Interaction):
    if not _ch_ok(itx):
        return await itx.response.send_message('このチャンネルでは使えません', ephemeral=True)
    await itx.response.defer(ephemeral=True)
    result = await _run_market_research(force=True)
    combined = result.get('combined', '')
    if combined:
        msg = f'🔍 **市場リサーチ完了**\n\n{combined[:1800]}'
    else:
        msg = '⚠️ リサーチ結果を取得できませんでした'
    await itx.followup.send(msg, ephemeral=True)


@tree.command(name="research_show", description="最新リサーチ結果を表示", guild=_GUILD)
async def cmd_research_show(itx: discord.Interaction):
    if not _ch_ok(itx):
        return await itx.response.send_message('このチャンネルでは使えません', ephemeral=True)
    combined = _market_cache.get('combined_insights', '')
    last = _market_cache.get('last_combined', '')
    if not combined:
        return await itx.response.send_message('リサーチ結果がありません。`/research` で取得してください。', ephemeral=True)
    civitai = _market_cache.get('civitai_nsfw', {})
    tags = civitai.get('trending_tags', [])
    lines = [f'📊 **最新市場リサーチ** (取得: {last[:19] if last else "不明"})']
    if tags:
        lines.append(f'Civitai NSFW トレンドタグ: {", ".join(tags[:10])}')
    lines.append('')
    lines.append(combined[:1500])
    await itx.response.send_message('\n'.join(lines), ephemeral=True)


@tree.command(name="agents", description="バックグラウンドタスク状態表示", guild=_GUILD)
async def cmd_agents(itx: discord.Interaction):
    if not _ch_ok(itx):
        return await itx.response.send_message('このチャンネルでは使えません', ephemeral=True)
    status = _get_agents_status()
    await itx.response.send_message(f'🤖 **サブエージェント状態**\n{status}', ephemeral=True)

'''


def patch_cell7(src: str) -> str:
    # 1. 新スラッシュコマンド 5 個を review_cancel の後に挿入
    src = repl_once(src,
        "# ── ブロック実行（Colab idle 死回避）",
        _NEW_SLASH_COMMANDS + "\n# ── ブロック実行（Colab idle 死回避）",
        'C7-slash-commands')

    # 2. bot.start の直前に市場キャッシュリフレッシュタスク
    src = repl_once(src,
        "    await bot.start(DISCORD_BOT_TOKEN)\n"
        "except KeyboardInterrupt:",
        "    asyncio.create_task(_maybe_refresh_market_cache())\n"
        "    await bot.start(DISCORD_BOT_TOKEN)\n"
        "except KeyboardInterrupt:",
        'C7-startup-task')

    return src


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# メイン
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
def main():
    nb = json.load(open(NB_PATH, encoding='utf-8'))

    print(f'=== {NB_PATH} パッチ適用開始 ===')

    # Cell 1
    src1 = ''.join(nb['cells'][1]['source'])
    src1 = patch_cell1(src1)
    nb['cells'][1]['source'] = [src1]
    print('  ✅ Cell 1: ENABLE_AUTO_LEARN 追加')

    # Cell 5
    src5 = ''.join(nb['cells'][5]['source'])
    src5 = patch_cell5(src5)
    nb['cells'][5]['source'] = [src5]
    print('  ✅ Cell 5: 自動学習 + 市場リサーチ + サブエージェント + フック')

    # Cell 7
    src7 = ''.join(nb['cells'][7]['source'])
    src7 = patch_cell7(src7)
    nb['cells'][7]['source'] = [src7]
    print('  ✅ Cell 7: スラッシュ 5 個 + 起動時リフレッシュ')

    # AST 検証（各 code cell）
    print('\n=== AST 検証 ===')
    for i, cell in enumerate(nb['cells']):
        if cell['cell_type'] != 'code':
            continue
        src = ''.join(cell['source'])
        # IPython magic (!, %) と top-level await をスキップ（インデント維持）
        # await/!/% が多行式の場合、括弧が閉じるまで continuation 行もスキップ
        lines = src.split('\n')
        safe_lines = []
        skip_depth = 0  # >0 なら多行式の continuation をスキップ中
        skip_indent = ''
        for line in lines:
            stripped = line.lstrip()
            if skip_depth > 0:
                skip_depth += stripped.count('(') - stripped.count(')')
                skip_depth += stripped.count('[') - stripped.count(']')
                safe_lines.append(skip_indent + 'pass')
                if skip_depth <= 0:
                    skip_depth = 0
                continue
            if stripped.startswith(('!', '%', 'await ')):
                indent = line[:len(line) - len(stripped)]
                skip_indent = indent
                depth = stripped.count('(') - stripped.count(')')
                depth += stripped.count('[') - stripped.count(']')
                if depth > 0:
                    skip_depth = depth
                safe_lines.append(indent + 'pass')
            else:
                safe_lines.append(line)
        test_src = '\n'.join(safe_lines)
        try:
            ast.parse(test_src)
            print(f'  ✅ Cell {i}: AST OK')
        except SyntaxError as e:
            print(f'  ❌ Cell {i}: SyntaxError at line {e.lineno}: {e.msg}')
            # Show context
            lines = test_src.split('\n')
            for j in range(max(0, e.lineno - 3), min(len(lines), e.lineno + 2)):
                marker = '>>>' if j == e.lineno - 1 else '   '
                print(f'    {marker} {j+1}: {lines[j][:120]}')
            sys.exit(1)

    # JSON 保存
    with open(NB_PATH, 'w', encoding='utf-8') as f:
        json.dump(nb, f, ensure_ascii=False, indent=1)
    print(f'\n✅ {NB_PATH} 保存完了')

    # JSON 再検証
    json.load(open(NB_PATH, encoding='utf-8'))
    print('✅ JSON 再検証 OK')

    # スラッシュコマンド数カウント
    import re
    src7_final = ''.join(nb['cells'][7]['source'])
    cmds = re.findall(r'@tree\.command\(name=["\']([^"\']+)', src7_final)
    print(f'\nスラッシュコマンド: {len(cmds)} 個')
    print(f'一覧: {", ".join(cmds)}')

    print('\n=== パッチ完了 ===')


if __name__ == '__main__':
    main()
