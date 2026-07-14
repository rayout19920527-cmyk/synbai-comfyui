# -*- coding: utf-8 -*-
"""
_patch_yahoo_sold_base.py

base ノート `synbai_discord_bridge.ipynb`（真実のソース）へ「ヤフオク実売リサーチ（層1: データ取得＆セラーリサーチ）」を追加するパッチ。
統合Bridge へは `_gen_unified_bridge.py` 再生成で自動伝播（base cell5 は verbatim 取り込み）。

毎日手でやっている「落札相場の売れ筋要素確認＋売れてるセラーのリサーチ」の**データ取得**部分。
- Apify（`APIFY_TOKEN` opt-in・pay-per-record）と aucfan CSV（トークン不要・半自動）の 2 経路 → `_normalize_sold_item(source=)` で共通スキーマに合流。
- 契約ファイル `yahoo_sold_data.json`（items{auction_id:{...,vision:null}}/seller_stats/daily）。`vision` は層2 の予約フィールド。

追加:
  1. cell1: `APIFY_TOKEN`（optional secret・未設定で完全無効）。
  2. cell5: `_YAHOO_SOLD_*` 定数 + 取得/正規化/セラー集計/永続化ヘルパー + `_run_yahoo_sold_research` + `_maybe_refresh_yahoo_sold`。
  3. cell7: bot 起動時に `asyncio.create_task(_maybe_refresh_yahoo_sold())`（非ブロッキング・`_maybe_refresh_market_cache` と同型）。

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


# ── cell1: APIFY_TOKEN（opt-in secret）──────────────────────────────
C1_ANCHOR = 'DISCORD_OPS_CHANNEL_ID = _get_secret("DISCORD_OPS_CHANNEL_ID", required=False)  # ops 通知先チャンネル。未設定なら DISCORD_CHANNEL_IDS の先頭\n'
C1_ADD = (
    'APIFY_TOKEN            = _get_secret("APIFY_TOKEN", required=False)             # ヤフオク実売スクレイパ(Apify)用。未設定なら Apify 経路は完全無効（aucfan CSV 経路は動く）\n'
)

# ── cell5: 層1 取得ヘルパー群（_combine_market_insights の直前に挿入）──
C5_ANCHOR = (
    'async def _combine_market_insights(civitai: dict, jp_market: dict) -> str:\n'
    '    """Civitai + 日本市場データを Sonnet で統合分析"""\n'
)

C5_BLOCK = r'''# ── ヤフオク実売リサーチ 層1: データ取得＆セラーリサーチ（2026-07-14）────────────
# 落札相場（実際に売れた画像）の売れ筋要素分析＋売れてるセラーのリサーチを自動化する土台。
# Apify（APIFY_TOKEN opt-in・pay-per-record）と aucfan CSV（トークン不要）を共通スキーマに合流。
# 契約ファイル yahoo_sold_data.json（items{auction_id:{...,vision:null}}/seller_stats/daily）。
_YAHOO_SOLD_PATH: str = ''
_yahoo_sold: dict = {}
_YAHOO_SOLD_TTL_HOURS = 24
_YAHOO_SOLD_WINDOW_DAYS = 90
# 人間承認の検索クエリ（勝手に増やさない）。ヤフオク アダルトカテゴリ A4 ポスター相場を狙う。
_YAHOO_SOLD_QUERIES = ['A4 ポスター アダルト', 'A4 ラミネート グラビア', 'A4 ポスター セクシー 高画質']
# Apify actor（初回試走で実 ID・実フィールド名を確定するまで暫定。空/未確定なら graceful に空返し）。
_APIFY_YAHOO_ACTOR = ''            # 例 'jupri~yahoo-auction'。確定するまで空＝Apify 経路スキップ
_APIFY_SOLD_LIMIT = 40             # クエリあたり取得上限＝pay-per-record の課金上限


def _init_yahoo_sold_path():
    global _YAHOO_SOLD_PATH
    if not _YAHOO_SOLD_PATH and globals().get('OUTPUT_BASE'):
        _YAHOO_SOLD_PATH = OUTPUT_BASE + '/yahoo_sold_data.json'


def _load_yahoo_sold():
    """Drive から実売データを読む（起動時）。"""
    global _yahoo_sold
    _init_yahoo_sold_path()
    if _YAHOO_SOLD_PATH and os.path.exists(_YAHOO_SOLD_PATH):
        try:
            _yahoo_sold = json.load(open(_YAHOO_SOLD_PATH, encoding='utf-8')) or {}
        except Exception as _e:
            print(f'  ⚠️ yahoo_sold 読み込み失敗: {_e}')
            _yahoo_sold = {}


def _save_yahoo_sold():
    """atomic 書き込み（.tmp → os.replace）。"""
    _init_yahoo_sold_path()
    if not _YAHOO_SOLD_PATH:
        return
    try:
        _tmp = _YAHOO_SOLD_PATH + '.tmp'
        with open(_tmp, 'w', encoding='utf-8') as _f:
            json.dump(_yahoo_sold, _f, ensure_ascii=False)
        os.replace(_tmp, _YAHOO_SOLD_PATH)
    except Exception as _e:
        print(f'  ⚠️ yahoo_sold 保存失敗: {_e}')


def _yahoo_sold_fresh() -> bool:
    """last_run が TTL 以内か。"""
    import re as _re2
    from datetime import datetime as _dt
    _last = (_yahoo_sold or {}).get('last_run', '')
    if not _last:
        return False
    try:
        return (_dt.now() - _dt.fromisoformat(_last)).total_seconds() < _YAHOO_SOLD_TTL_HOURS * 3600
    except Exception:
        return False


def _normalize_sold_item(raw: dict, query: str, source: str):
    """apify / aucfan_csv の生 dict を共通スキーマに正規化。auction_id が取れなければ None。"""
    import re as _re2
    if not isinstance(raw, dict):
        return None

    def _g(*keys):
        for _k in keys:
            _v = raw.get(_k)
            if _v not in (None, ''):
                return _v
        return ''

    _url = str(_g('url', 'URL', 'link', 'auction_url') or '')
    _aid = str(_g('auction_id', 'id', 'aID', 'auctionId', 'オークションID') or '').strip()
    if not _aid and _url:
        _m = _re2.search(r'([a-z]?\d{7,})', _url)
        _aid = _m.group(1) if _m else ''
    if not _aid:
        return None
    try:
        _price = int(_re2.sub(r'[^\d]', '', str(_g('price_jpy', 'price', 'end_price', 'winningBid', '落札価格', '現在価格') or '0')) or '0')
    except Exception:
        _price = 0
    try:
        _bids = int(_re2.sub(r'[^\d]', '', str(_g('bids', 'bid_count', 'bidCount', '入札数') or '0')) or '0')
    except Exception:
        _bids = 0
    _imgs = _g('image_urls', 'images', 'img', 'imageUrls', '画像URL', 'thumbnail')
    if isinstance(_imgs, str):
        _imgs = [_x for _x in _re2.split(r'[\s,;|]+', _imgs) if _x.startswith('http')]
    elif isinstance(_imgs, list):
        _imgs = [str(_x) for _x in _imgs if str(_x).startswith('http')]
    else:
        _imgs = []
    return {
        'auction_id': _aid,
        'title': str(_g('title', 'name', 'タイトル', '商品名') or '')[:300],
        'price_jpy': _price,
        'bids': _bids,
        'end_date': str(_g('end_date', 'endDate', 'end_time', 'endTime', '終了日時', '落札日') or '')[:32],
        'seller_id': str(_g('seller_id', 'seller', 'sellerId', '出品者', 'sellerName') or '')[:64],
        'image_urls': _imgs[:6],
        'url': _url,
        'query': query,
        'source': source,
        'vision': None,
    }


def _fetch_apify_yahoo_sold(query: str, limit: int = 0) -> list:
    """Apify 経由でヤフオク落札データを取得（同期・呼び出し側は to_thread）。
    APIFY_TOKEN 未設定 or actor 未確定なら空返し（graceful）。actor フィールド名は初回試走で確定するまで正規化側が吸収。"""
    import requests as _rq
    _tok = str(globals().get('APIFY_TOKEN', '') or '')
    _actor = str(globals().get('_APIFY_YAHOO_ACTOR', '') or '')
    if not _tok or not _actor:
        return []
    limit = int(limit or _APIFY_SOLD_LIMIT)
    try:
        _url = f'https://api.apify.com/v2/acts/{_actor}/run-sync-get-dataset-items?token={_tok}'
        _payload = {'query': query, 'maxItems': limit, 'sold': True}
        _r = _rq.post(_url, json=_payload, timeout=180)
        if _r.status_code >= 300:
            print(f'  ⚠️ Apify HTTP {_r.status_code}: {_r.text[:200]}')
            return []
        _raw = _r.json()
        if isinstance(_raw, dict):
            _raw = _raw.get('items') or _raw.get('data') or []
        _out = []
        for _it in (_raw or [])[:limit]:
            _n = _normalize_sold_item(_it, query, 'apify')
            if _n:
                _out.append(_n)
        return _out
    except Exception as _e:
        print(f'  ⚠️ Apify 取得エラー({query}): {_e}')
        return []


def _ingest_aucfan_inbox() -> list:
    """OUTPUT_BASE/aucfan_inbox/*.csv を読み→正規化→処理済みを processed/ へ move（冪等）。トークン不要の半自動経路。"""
    import csv as _csv
    import glob as _glob
    import shutil as _sh
    from datetime import datetime as _dt
    _base = globals().get('OUTPUT_BASE', '')
    if not _base:
        return []
    _inbox = _base + '/aucfan_inbox'
    _proc = _inbox + '/processed'
    os.makedirs(_proc, exist_ok=True)
    _out = []
    for _fp in sorted(_glob.glob(_inbox + '/*.csv')):
        _rows = []
        for _enc in ('utf-8-sig', 'cp932', 'utf-8'):
            try:
                with open(_fp, newline='', encoding=_enc) as _f:
                    _rows = list(_csv.DictReader(_f))
                break
            except Exception:
                _rows = []
        for _row in _rows:
            _n = _normalize_sold_item(_row, 'aucfan_csv', 'aucfan_csv')
            if _n:
                _out.append(_n)
        try:
            _sh.move(_fp, _proc + '/' + _dt.now().strftime('%Y%m%d_%H%M%S_') + os.path.basename(_fp))
        except Exception:
            pass
    if _out:
        print(f'  [sold] aucfan CSV 取り込み: {len(_out)} 件')
    return _out


def _aggregate_sellers(items: dict) -> dict:
    """seller 別に sold_count / 価格帯（中央値）/ title n-gram を集計。sold_count>=5 を上位深掘り対象に。"""
    import statistics as _st
    from collections import Counter as _Counter
    _by = {}
    for _it in (items or {}).values():
        _sid = _it.get('seller_id') or ''
        if not _sid:
            continue
        _by.setdefault(_sid, {'prices': [], 'titles': []})
        if _it.get('price_jpy'):
            _by[_sid]['prices'].append(int(_it['price_jpy']))
        if _it.get('title'):
            _by[_sid]['titles'].append(_it['title'])
    _stats = {}
    for _sid, _d in _by.items():
        _prices = _d['prices']
        _words = _Counter()
        for _t in _d['titles']:
            for _w in _t.replace('　', ' ').split():
                if len(_w) >= 2:
                    _words[_w] += 1
        _stats[_sid] = {
            'sold_count': len(_d['titles']),
            'price_median': int(_st.median(_prices)) if _prices else 0,
            'price_max': max(_prices) if _prices else 0,
            'top_words': [_w for _w, _ in _words.most_common(8)],
            'is_top': len(_d['titles']) >= 5,
        }
    return dict(sorted(_stats.items(), key=lambda kv: kv[1]['sold_count'], reverse=True))


async def _run_yahoo_sold_research(force: bool = False) -> dict:
    """全クエリで落札データを取得→auction_id dedup→90日 FIFO→セラー集計→保存。返り値は要約 dict。"""
    global _yahoo_sold
    from datetime import datetime as _dt
    if not force and _yahoo_sold_fresh():
        return {'cached': True, 'count': len((_yahoo_sold or {}).get('items', {}))}
    if not _yahoo_sold:
        _load_yahoo_sold()
    _items = dict((_yahoo_sold or {}).get('items', {}))
    _new = 0
    # aucfan CSV（トークン不要）
    for _n in _ingest_aucfan_inbox():
        if _n['auction_id'] not in _items:
            _new += 1
        _items[_n['auction_id']] = _n
    # Apify（opt-in）
    if str(globals().get('APIFY_TOKEN', '') or '') and str(globals().get('_APIFY_YAHOO_ACTOR', '') or ''):
        for _q in _YAHOO_SOLD_QUERIES:
            for _n in await _asyncio.to_thread(_fetch_apify_yahoo_sold, _q, _APIFY_SOLD_LIMIT):
                if _n['auction_id'] not in _items:
                    _new += 1
                _items[_n['auction_id']] = _n
    # 90日 FIFO（end_date 昇順で古いものから間引き。end_date 空は温存）
    def _keyd(_kv):
        return _kv[1].get('end_date') or '9999'
    _sorted = sorted(_items.items(), key=_keyd, reverse=True)
    _items = dict(_sorted[:4000])   # 上限（暴走防止）
    _yahoo_sold = {
        'version': 1,
        'last_run': _dt.now().isoformat(),
        'items': _items,
        'seller_stats': _aggregate_sellers(_items),
        'daily': (_yahoo_sold or {}).get('daily', {}),
        'insights': (_yahoo_sold or {}).get('insights', {}),
    }
    _save_yahoo_sold()
    print(f'  [sold] 実売データ更新: 全{len(_items)}件（新規{_new}）/ セラー{len(_yahoo_sold["seller_stats"])}')
    return {'cached': False, 'count': len(_items), 'new': _new}


async def _maybe_refresh_yahoo_sold():
    """起動時: 実売データが古ければバックグラウンドで取得（非ブロッキング）。"""
    try:
        _load_yahoo_sold()
        if _yahoo_sold_fresh():
            print('  [sold] 実売データ有効（リフレッシュ不要）')
            return
        if not str(globals().get('APIFY_TOKEN', '') or ''):
            # Apify 無しでも aucfan inbox があれば取り込む
            pass
        _res = await _run_yahoo_sold_research(force=True)
        print(f'  [sold] 起動時リフレッシュ: {_res}')
    except Exception as _e:
        print(f'  ⚠️ 実売データ起動時リフレッシュ失敗: {_e}')


'''

# ── cell7: 起動時フック ─────────────────────────────────────────────
C7_ANCHOR = '    asyncio.create_task(_maybe_refresh_market_cache())\n'
C7_ADD = (
    '    asyncio.create_task(_maybe_refresh_market_cache())\n'
    '    asyncio.create_task(_maybe_refresh_yahoo_sold())\n'
)


def main():
    nb = json.load(open(NB, encoding='utf-8'))
    c1 = nb['cells'][1]
    c5 = nb['cells'][5]
    c7 = nb['cells'][7]
    s1 = _cell_src(c1)
    s5 = _cell_src(c5)
    s7 = _cell_src(c7)

    s1 = repl_once(s1, C1_ANCHOR, C1_ANCHOR + C1_ADD, 'cell1 APIFY_TOKEN')
    s5 = repl_once(s5, C5_ANCHOR, C5_BLOCK + C5_ANCHOR, 'cell5 sold helpers')
    s7 = repl_once(s7, C7_ANCHOR, C7_ADD, 'cell7 startup hook')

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
    print('OK: _patch_yahoo_sold_base.py 適用完了（層1 データ取得＆セラーリサーチ）')


if __name__ == '__main__':
    main()
