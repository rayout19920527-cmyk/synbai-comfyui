# -*- coding: utf-8 -*-
"""
_patch_sold_vision_base.py

base ノート `synbai_discord_bridge.ipynb`（真実のソース）へ「ヤフオク実売リサーチ（層2: 落札画像の Vision 要素分析）」を追加するパッチ。
統合Bridge へは `_gen_unified_bridge.py` 再生成で自動伝播（base cell5 verbatim 取り込み）。

落札画像を Vision（Opus）で enum 分類【構図/衣装/シチュ/フェチ/★リアルvsAI/年齢感/露出】し、
決定論 Python で集計（中央値・最小サポート・価格リフト）→ Fable5 が自分の勝ちパターンと交差して sold_insights.json に蒸留。

コスト方針＝品質寄り＋上限つき: Vision=Opus 据え置き。絞りは **枚数上限（SOLD_VISION_DAILY_CAP）＋月次予算ガード
（SOLD_VISION_MONTHLY_BUDGET_USD）＋sha256 永続キャッシュ（再課金ゼロ）** で行う。flag_possibly_minor は保存/集計から完全除外。

追加:
  1. cell1: SOLD_VISION_DAILY_CAP / SOLD_VISION_MONTHLY_BUDGET_USD。
  2. cell5(A): analyze_image_for_prompt に schema_prompt=None 引数（既定 _IMG_ANALYSIS_SCHEMA_PROMPT ＝完全後方互換）。
  3. cell5(B): _SOLD_VISION_SCHEMA_PROMPT / _REALISM_FORENSIC_PROMPT / cost ledger / _download_image /
     _run_sold_vision_batch(Opus + cap + budget + sha256 cache + minor除外 + Grok realism 投票) /
     _aggregate_sold_stats(決定論) / _distill_sold_insights(Fable5) / _analyze_sold_market(統合オーケストレータ)。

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


# ── cell1: コスト上限 ───────────────────────────────────────────────
C1_ANCHOR = 'APIFY_TOKEN            = _get_secret("APIFY_TOKEN", required=False)             # ヤフオク実売スクレイパ(Apify)用。未設定なら Apify 経路は完全無効（aucfan CSV 経路は動く）\n'
C1_ADD = (
    'SOLD_VISION_DAILY_CAP          = 60    # 落札画像 Vision 解析の 1 日あたり新規上限（品質寄り＋上限つき。Opus 据え置きで枚数で絞る）\n'
    'SOLD_VISION_MONTHLY_BUDGET_USD = 30.0  # 落札画像 Vision の月次予算ガード（概算積算・超過でその日の解析を打ち切り＋警告・翌月リセット）\n'
)

# ── cell5(A): analyze_image_for_prompt を schema 引数化 ──────────────
A_SIG_OLD = "def analyze_image_for_prompt(image_bytes: bytes, media_type: str = 'image/png') -> dict:\n"
A_SIG_NEW = "def analyze_image_for_prompt(image_bytes: bytes, media_type: str = 'image/png', schema_prompt: str = None) -> dict:\n"
A_INIT_OLD = "    import base64 as _b64m, json as _jsonm, re as _rem\n    _result = {}\n"
A_INIT_NEW = "    import base64 as _b64m, json as _jsonm, re as _rem\n    _result = {}\n    _schema = schema_prompt or _IMG_ANALYSIS_SCHEMA_PROMPT\n"
A_TEXT_OLD = "                    {'type': 'text', 'text': _IMG_ANALYSIS_SCHEMA_PROMPT},\n"
A_TEXT_NEW = "                    {'type': 'text', 'text': _schema},\n"
A_GROK_OLD = "        _g = _analyze_image_via_grok(image_bytes, media_type, _IMG_ANALYSIS_SCHEMA_PROMPT)\n"
A_GROK_NEW = "        _g = _analyze_image_via_grok(image_bytes, media_type, _schema)\n"

# ── cell5(B): 層2 本体（_combine_market_insights の直前）────────────
C5_ANCHOR = (
    'async def _combine_market_insights(civitai: dict, jp_market: dict) -> str:\n'
    '    """Civitai + 日本市場データを Sonnet で統合分析"""\n'
)

C5_BLOCK = r'''# ── ヤフオク実売リサーチ 層2: 落札画像の Vision 要素分析（2026-07-14）──────────
# Opus で enum 分類【構図/衣装/シチュ/フェチ/リアルvsAI/年齢感/露出】→ 決定論集計 → Fable5 蒸留。
# コスト: Opus 据え置き。枚数上限 + 月次予算ガード + sha256 永続キャッシュ（再課金ゼロ）で絞る。
_SOLD_VISION_SCHEMA_PROMPT = (
    'あなたはアダルト画像商品（A4 ポスター）の市場アナリストです。この落札画像を分析し、次の JSON だけを返してください（説明文なし）。\n'
    '被写体が明確に未成年に見える場合のみ age_impression を "flag_possibly_minor" にしてください（それ以外は adult_young/adult/mature のいずれか）。\n'
    '{\n'
    '  "composition": "<solo|couple_hetero|couple_lesbian|group|pov_male|closeup_face|closeup_body|full_body|other>",\n'
    '  "costume_genre": "<swimwear|lingerie|uniform_school|uniform_work|cosplay_like|casual_street|jirai_ryosan|kimono_yukata|nude|other>",\n'
    '  "situation": "<studio|bedroom|bath|outdoor|office|kitchen|daily_home|other>",\n'
    '  "fetish_tags": ["<最大5個: bigbust|slim|thick|tanline|footfetish|oralsex|penetration|cunnilingus|bondage|pregnant|hairy|shaved|... 該当のみ>"],\n'
    '  "exposure_level": "<clothed|partial|topless|bottomless|full_nude|explicit_act>",\n'
    '  "age_impression": "<adult_young|adult|mature|flag_possibly_minor>",\n'
    '  "subject_count": <整数>,\n'
    '  "realism": {"observations": "<指/肌質感/背景の文字/透かし/ライティングの観察を1-2文>", "verdict": "<photoreal|ai_look|illustration|uncertain>", "score_0_100": <0=いかにもAI 〜 100=実写級>, "confidence": "<low|medium|high>"},\n'
    '  "print_quality_ja": "<解像度・ノイズ・アップスケール痕の短評>",\n'
    '  "appeal_factors_ja": ["<この画像が売れる理由を日本語で最大4個>"]\n'
    '}\n'
)

_REALISM_FORENSIC_PROMPT = (
    'この画像が実写写真か AI 生成かを鑑定してください。先に観察（指の数と形・肌の質感・背景の文字や小物の破綻・不自然な光や影・透かし）を述べ、最後に結論。次の JSON だけ返す:\n'
    '{"observations": "<観察1-2文>", "verdict": "<photoreal|ai_look|illustration|uncertain>", "score_0_100": <整数>, "confidence": "<low|medium|high>"}\n'
)

# コスト台帳（月次予算ガード + 日次上限）
_SOLD_COST_LEDGER_PATH: str = ''
_sold_cost_ledger: dict = {'month': '', 'usd': 0.0, 'daily': {}}
_SOLD_VISION_COST_PER_IMG = 0.015   # Opus Vision の概算単価（USD/枚。ガード用のざっくり値）
# 画像解析キャッシュ（sha256 → vision dict）。再課金ゼロ。
_SOLD_IMG_CACHE_PATH: str = ''
_sold_img_cache: dict = {}


def _init_sold_paths():
    global _SOLD_COST_LEDGER_PATH, _SOLD_IMG_CACHE_PATH
    if globals().get('OUTPUT_BASE'):
        if not _SOLD_COST_LEDGER_PATH:
            _SOLD_COST_LEDGER_PATH = OUTPUT_BASE + '/sold_cost_ledger.json'
        if not _SOLD_IMG_CACHE_PATH:
            _SOLD_IMG_CACHE_PATH = OUTPUT_BASE + '/sold_img_analysis_cache.json'


def _sold_ledger_load():
    global _sold_cost_ledger, _sold_img_cache
    _init_sold_paths()
    if _SOLD_COST_LEDGER_PATH and os.path.exists(_SOLD_COST_LEDGER_PATH):
        try:
            _sold_cost_ledger = json.load(open(_SOLD_COST_LEDGER_PATH, encoding='utf-8')) or _sold_cost_ledger
        except Exception:
            pass
    if _SOLD_IMG_CACHE_PATH and os.path.exists(_SOLD_IMG_CACHE_PATH):
        try:
            _sold_img_cache = json.load(open(_SOLD_IMG_CACHE_PATH, encoding='utf-8')) or {}
        except Exception:
            _sold_img_cache = {}


def _sold_ledger_save():
    _init_sold_paths()
    for _p, _obj in ((_SOLD_COST_LEDGER_PATH, _sold_cost_ledger), (_SOLD_IMG_CACHE_PATH, _sold_img_cache)):
        if not _p:
            continue
        try:
            _tmp = _p + '.tmp'
            with open(_tmp, 'w', encoding='utf-8') as _f:
                json.dump(_obj, _f, ensure_ascii=False)
            os.replace(_tmp, _p)
        except Exception as _e:
            print(f'  ⚠️ sold ledger 保存失敗: {_e}')


def _sold_can_spend():
    """(可否, 理由). 月替りでリセット。月次予算 or 日次上限に達したら False。"""
    from datetime import datetime as _dt
    global _sold_cost_ledger
    _now = _dt.now()
    _mon = _now.strftime('%Y-%m')
    _day = _now.strftime('%Y-%m-%d')
    if _sold_cost_ledger.get('month') != _mon:
        _sold_cost_ledger = {'month': _mon, 'usd': 0.0, 'daily': {}}
    if _sold_cost_ledger.get('usd', 0.0) >= float(globals().get('SOLD_VISION_MONTHLY_BUDGET_USD', 30.0)):
        return False, f'月次予算 ${globals().get("SOLD_VISION_MONTHLY_BUDGET_USD", 30.0)} 到達'
    if _sold_cost_ledger.get('daily', {}).get(_day, 0) >= int(globals().get('SOLD_VISION_DAILY_CAP', 60)):
        return False, f'日次上限 {globals().get("SOLD_VISION_DAILY_CAP", 60)} 枚 到達'
    return True, ''


def _sold_charge():
    from datetime import datetime as _dt
    _day = _dt.now().strftime('%Y-%m-%d')
    _sold_cost_ledger['usd'] = round(_sold_cost_ledger.get('usd', 0.0) + _SOLD_VISION_COST_PER_IMG, 4)
    _sold_cost_ledger.setdefault('daily', {})
    _sold_cost_ledger['daily'][_day] = _sold_cost_ledger['daily'].get(_day, 0) + 1


def _download_image(url: str):
    """落札画像を DL（bytes, media_type）。失敗/巨大は None。他人画像はバイト解析後に破棄＝保存しない。"""
    import requests as _rq
    try:
        _r = _rq.get(url, timeout=30, stream=True, headers={'User-Agent': 'Mozilla/5.0'})
        if _r.status_code >= 300:
            return None, None
        _ct = (_r.headers.get('content-type') or '').split(';')[0].strip() or 'image/jpeg'
        if 'image' not in _ct:
            _ct = 'image/jpeg'
        _data = _r.content
        if not _data or len(_data) > 12 * 1024 * 1024:
            return None, None
        return _data, _ct
    except Exception:
        return None, None


def _sold_realism_vote(_bytes, _mt, _claude_realism: dict) -> dict:
    """Claude×Grok の 2 モデル投票。Claude 側 confidence が high 以外のときだけ Grok を呼んで裏取り（コスト抑制）。不一致は uncertain。"""
    _cv = (_claude_realism or {}).get('verdict', 'uncertain')
    if (_claude_realism or {}).get('confidence') == 'high' or not globals().get('XAI_API_KEY'):
        return _claude_realism or {'verdict': 'uncertain', 'confidence': 'low'}
    try:
        _g = _analyze_image_via_grok(_bytes, _mt, _REALISM_FORENSIC_PROMPT) or {}
    except Exception:
        _g = {}
    _gv = _g.get('verdict')
    if not _gv:
        return _claude_realism or {'verdict': 'uncertain', 'confidence': 'low'}
    if _gv == _cv:
        _out = dict(_claude_realism or {})
        _out['verdict'] = _cv
        _out['confidence'] = 'high'
        return _out
    # 不一致 → uncertain（スコアは平均）
    try:
        _sc = int((int((_claude_realism or {}).get('score_0_100', 50)) + int(_g.get('score_0_100', 50))) / 2)
    except Exception:
        _sc = 50
    return {'observations': (_claude_realism or {}).get('observations', ''), 'verdict': 'uncertain', 'score_0_100': _sc, 'confidence': 'low', 'disagree': [_cv, _gv]}


async def _run_sold_vision_batch(items: dict, max_new: int = 0) -> int:
    """vision 未解析の落札 item を優先度順（高値＞新セラー＞新しい終了日）に Opus 解析。cap/予算/キャッシュ厳守。返り値=新規解析数。"""
    import hashlib as _hl
    _sold_ledger_load()
    _seen_sellers = set()
    _cands = []
    for _it in (items or {}).values():
        if _it.get('vision') is not None:
            if _it.get('seller_id'):
                _seen_sellers.add(_it['seller_id'])
            continue
        if not _it.get('image_urls'):
            continue
        _cands.append(_it)
    # 優先度: 高値 → 未見セラー → 新しい終了日
    _cands.sort(key=lambda x: (int(x.get('price_jpy') or 0),
                               0 if x.get('seller_id') in _seen_sellers else 1,
                               x.get('end_date') or ''), reverse=True)
    _sem = _asyncio.Semaphore(6)
    _new = 0
    _limit = int(max_new) if max_new else 10 ** 9

    async def _one(_it):
        nonlocal _new
        if _new >= _limit:
            return
        _ok, _why = _sold_can_spend()
        if not _ok:
            return
        async with _sem:
            _url = _it['image_urls'][0]
            _bytes, _mt = await _asyncio.to_thread(_download_image, _url)
            if not _bytes:
                _it['vision'] = {'error': 'download'}
                return
            _h = _hl.sha256(_bytes).hexdigest()
            _cached = _sold_img_cache.get(_h)
            if _cached is not None:
                _it['vision'] = _cached
                return
            # 予算再チェック（並列で使い切っている可能性）
            _ok2, _ = _sold_can_spend()
            if not _ok2:
                return
            _v = await _asyncio.to_thread(analyze_image_for_prompt, _bytes, _mt, _SOLD_VISION_SCHEMA_PROMPT)
            _sold_charge()
            _new += 1
            if not isinstance(_v, dict) or not _v:
                _it['vision'] = {'error': 'analyze'}
                _sold_img_cache[_h] = _it['vision']
                return
            # 未成年疑いは保存/集計から除外
            if _v.get('age_impression') == 'flag_possibly_minor':
                _it['vision'] = {'excluded': 'age'}
                _sold_img_cache[_h] = _it['vision']
                return
            # リアルvsAI の 2 モデル投票
            _v['realism'] = _sold_realism_vote(_bytes, _mt, _v.get('realism') or {})
            _it['vision'] = _v
            _sold_img_cache[_h] = _v

    await _asyncio.gather(*[_one(_it) for _it in _cands])
    _sold_ledger_save()
    if _new:
        print(f'  [sold-vision] 新規解析 {_new} 枚 / 月次概算 ${_sold_cost_ledger.get("usd", 0):.2f}')
    return _new


def _aggregate_sold_stats(items: dict) -> dict:
    """決定論 Python 集計。各 enum の出現数・中央値価格・価格リフト（全体中央値比）。最小サポートで薄い塊は除外。"""
    import statistics as _st
    _rows = []
    for _it in (items or {}).values():
        _v = _it.get('vision')
        if not isinstance(_v, dict) or _v.get('excluded') or _v.get('error'):
            continue
        _rows.append((_it, _v))
    if not _rows:
        return {'n': 0}
    _all_prices = [int(_it.get('price_jpy') or 0) for _it, _ in _rows if _it.get('price_jpy')]
    _base_med = int(_st.median(_all_prices)) if _all_prices else 0

    def _tally(field, is_list=False, min_support=3):
        _buckets = {}
        for _it, _v in _rows:
            _vals = _v.get(field) or ([] if is_list else '')
            _vals = _vals if is_list else [_vals]
            for _val in _vals:
                if not _val:
                    continue
                _buckets.setdefault(_val, {'n': 0, 'prices': []})
                _buckets[_val]['n'] += 1
                if _it.get('price_jpy'):
                    _buckets[_val]['prices'].append(int(_it['price_jpy']))
        _out = []
        for _k, _d in _buckets.items():
            if _d['n'] < min_support:
                continue
            _med = int(_st.median(_d['prices'])) if _d['prices'] else 0
            _out.append({'value': _k, 'count': _d['n'],
                         'price_median': _med,
                         'price_lift': round(_med / _base_med, 2) if _base_med else 0.0})
        return sorted(_out, key=lambda x: x['count'], reverse=True)

    # realism verdict は入れ子
    _real = {}
    for _it, _v in _rows:
        _rv = ((_v.get('realism') or {}).get('verdict')) or 'uncertain'
        _real.setdefault(_rv, {'n': 0, 'prices': []})
        _real[_rv]['n'] += 1
        if _it.get('price_jpy'):
            _real[_rv]['prices'].append(int(_it['price_jpy']))
    _real_out = []
    for _k, _d in _real.items():
        _med = int(_st.median(_d['prices'])) if _d['prices'] else 0
        _real_out.append({'value': _k, 'count': _d['n'], 'price_median': _med,
                          'price_lift': round(_med / _base_med, 2) if _base_med else 0.0})
    _real_out.sort(key=lambda x: x['count'], reverse=True)

    return {
        'n': len(_rows),
        'base_price_median': _base_med,
        'composition': _tally('composition', min_support=3),
        'costume_genre': _tally('costume_genre', min_support=3),
        'situation': _tally('situation', min_support=3),
        'fetish_tags': _tally('fetish_tags', is_list=True, min_support=3),
        'exposure_level': _tally('exposure_level', min_support=5),
        'realism': _real_out,
    }


async def _distill_sold_insights(stats: dict) -> dict:
    """Fable5 が集計表 × 自分の勝ちパターン(_visual_distilled) を交差し、日本語の売れ筋インサイト/自分との差分/飽和を蒸留。"""
    if not stats or stats.get('n', 0) == 0:
        return {'insights_ja': '（実売データ不足）', 'stats': stats}
    if not globals().get('ANTHROPIC_API_KEY'):
        return {'insights_ja': '（ANTHROPIC_API_KEY 未設定のため集計のみ）', 'stats': stats}
    try:
        from anthropic import Anthropic
        _ac = Anthropic(api_key=ANTHROPIC_API_KEY)
        _own = ''
        try:
            _own = json.dumps(globals().get('_visual_distilled', {}), ensure_ascii=False)[:2000]
        except Exception:
            _own = ''
        _prompt = (
            'あなたはアダルト画像商品(ヤフオク A4 ポスター)の市場アナリストです。以下は実際に落札された画像を Vision 分析した決定論集計です。\n'
            'これと「自分の過去の売れ筋(自己蒸留)」を交差し、次を日本語 JSON で返してください:\n'
            '{"insights_ja":"売れ筋要素の要点(構図/衣装/シチュ/フェチ/リアルvsAI と価格リフトを根拠に、150字以内)",\n'
            ' "gap_vs_own":"実売で強いのに自分が作れていない要素(80字)",\n'
            ' "saturated_ja":"供給過多で避けるべき要素(60字)",\n'
            ' "realism_verdict_ja":"実写級とAI感、どちらが高値で売れているかの結論(60字)"}\n\n'
            f'# 実売集計\n{json.dumps(stats, ensure_ascii=False)[:6000]}\n\n# 自分の過去売れ筋\n{_own}\n'
        )
        _resp = await _asyncio.to_thread(lambda: _ac.messages.create(
            model='claude-fable-5', max_tokens=1200,
            messages=[{'role': 'user', 'content': _prompt}]))
        if getattr(_resp, 'stop_reason', '') == 'refusal':
            raise RuntimeError('refusal')
        _txt = ''.join(getattr(_b, 'text', '') for _b in _resp.content)
        import re as _re3
        _m = _re3.search(r'\{.*\}', _txt, _re3.S)
        _obj = json.loads(_m.group(0)) if _m else {'insights_ja': _txt[:400]}
    except Exception as _e:
        # Fable 拒否/失敗 → Opus fallback（graceful）
        try:
            from anthropic import Anthropic
            _ac = Anthropic(api_key=ANTHROPIC_API_KEY)
            _resp = await _asyncio.to_thread(lambda: _ac.messages.create(
                model=globals().get('_VISION_MODEL', 'claude-opus-4-8'), max_tokens=1000,
                messages=[{'role': 'user', 'content': '実売集計から売れ筋要素を日本語で200字要約:\n' + json.dumps(stats, ensure_ascii=False)[:5000]}]))
            _obj = {'insights_ja': ''.join(getattr(_b, 'text', '') for _b in _resp.content)[:400]}
        except Exception as _e2:
            _obj = {'insights_ja': f'（蒸留失敗: {_e2}）'}
    _obj['stats'] = stats
    return _obj


async def _analyze_sold_market(max_new_images: int = 0) -> dict:
    """層2 統合: 落札画像 Vision → 決定論集計 → Fable5 蒸留 → sold_insights.json 保存。返り値 insights dict。"""
    from datetime import datetime as _dt
    if not globals().get('_yahoo_sold'):
        _load_yahoo_sold()
    _items = (_yahoo_sold or {}).get('items', {})
    if not _items:
        return {'insights_ja': '（実売データなし。/market_scan か aucfan CSV を先に）', 'stats': {'n': 0}}
    await _run_sold_vision_batch(_items, max_new=max_new_images)
    _save_yahoo_sold()   # vision フィールドを永続
    _stats = _aggregate_sold_stats(_items)
    _insights = await _distill_sold_insights(_stats)
    _insights['generated_at'] = _dt.now().isoformat()
    _yahoo_sold['insights'] = _insights
    _save_yahoo_sold()
    # sold_insights.json にも別保存（層3 レポート/注入が読む）
    try:
        _p = (globals().get('OUTPUT_BASE', '') or '') + '/sold_insights.json'
        if globals().get('OUTPUT_BASE'):
            _tmp = _p + '.tmp'
            with open(_tmp, 'w', encoding='utf-8') as _f:
                json.dump(_insights, _f, ensure_ascii=False)
            os.replace(_tmp, _p)
    except Exception as _e:
        print(f'  ⚠️ sold_insights 保存失敗: {_e}')
    return _insights


'''


def main():
    nb = json.load(open(NB, encoding='utf-8'))
    c1 = nb['cells'][1]
    c5 = nb['cells'][5]
    s1 = _cell_src(c1)
    s5 = _cell_src(c5)

    s1 = repl_once(s1, C1_ANCHOR, C1_ANCHOR + C1_ADD, 'cell1 sold caps')

    s5 = repl_once(s5, A_SIG_OLD, A_SIG_NEW, 'cell5 analyze sig')
    s5 = repl_once(s5, A_INIT_OLD, A_INIT_NEW, 'cell5 analyze _schema init')
    s5 = repl_once(s5, A_TEXT_OLD, A_TEXT_NEW, 'cell5 analyze text ref')
    s5 = repl_once(s5, A_GROK_OLD, A_GROK_NEW, 'cell5 analyze grok ref')
    s5 = repl_once(s5, C5_ANCHOR, C5_BLOCK + C5_ANCHOR, 'cell5 layer2 body')

    for tag, src in (('cell1', s1), ('cell5', s5)):
        try:
            ast.parse(src)
        except SyntaxError as e:
            print(f'❌ {tag} 構文エラー: {e}')
            sys.exit(1)

    _set_cell(c1, s1)
    _set_cell(c5, s5)

    with open(NB, 'w', encoding='utf-8') as f:
        json.dump(nb, f, ensure_ascii=False, indent=1)
        f.write('\n')

    json.load(open(NB, encoding='utf-8'))
    print('OK: _patch_sold_vision_base.py 適用完了（層2 Vision 要素分析 + schema 引数化）')


if __name__ == '__main__':
    main()
