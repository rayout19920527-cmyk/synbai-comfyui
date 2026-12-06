# -*- coding: utf-8 -*-
"""Krea2 の会話エンジン（Discord 非依存・手で保守する）。

出自: C:/synbai/bridge_body.py から tools/extract_krea2_chat.py で一度だけ切り出した。
**`chat_turn_krea2` の本体は bridge と逐語で同じ**（`channel.send` を `sink.send` に替えただけ）。
CLAUDE.md にこのコードへの「巻き戻すな」警告が大量にある（履歴 4 ターン上限・生成意図 3 層判定・
暴走ガード・艶語サニタイザ…すべて実機の事故から得た対策）ので、**書き直さないこと**。

出力先は ChatSink（bridge の Discord channel の置き換え）。実装は server 側が差す。
チャンネルは統合されたので channel_id は常に 0。
"""
from __future__ import annotations

import asyncio
import asyncio as _asyncio
import importlib.util as _ilu_c
import io
import json
import os
import os as _os_c
import random
import re
import shutil
import time
import traceback
from datetime import datetime as _datetime

from . import krea2_core as _K
from . import krea2_review as _R
from . import krea2_state as _S


class ChatSink:
    """会話の出力先。bridge では Discord の channel だった。

    サーバーは WebSocket へ流す実装を渡す。テストは溜めるだけの実装を渡す。
    send が失敗しても会話を止めない（bridge も channel.send の失敗で落ちない作りだった）。
    """

    async def send(self, text: str):
        raise NotImplementedError


class NullSink(ChatSink):
    """捨てる sink（バッチ生成など、人間が見ていない経路で使う）。"""

    async def send(self, text: str):
        return None


class ListSink(ChatSink):
    """溜める sink（テスト用）。"""

    def __init__(self):
        self.messages = []

    async def send(self, text: str):
        self.messages.append(str(text))


def _sync_from_core():
    """krea2_core の名前をこのモジュールにも束ねる。

    抽出したコードは `_get_effective_tuning` のように**素の名前**で生成コアを参照する。
    ★core 側で再束縛されるもの（_KREA2_AVAILABLE_CKPTS / _KREA2_MODEL など）があるので、
    会話ターンの頭で毎回取り直す（一度きりの from-import だと古い一覧を注入し続ける）。
    """
    g = globals()
    for n in dir(_K):
        if not n.startswith('__'):
            g[n] = getattr(_K, n)


_sync_from_core()

# ---- 設定 ---------------------------------------------------------------------------
OUTPUT_BASE = _K.output_dir
LOG_PATH = os.path.join(_K.LOCAL_DATA_DIR, 'krea2', 'chat.log')


def _secret(name, default=''):
    """環境変数 → {H3_ROOT}/secrets.env の順。**無くても raise しない**。

    bridge の _get_secret は required=True で import 時に落ちる作りだった（Colab の Secrets 前提）。
    サーバーは鍵が無くても起動して /health で足りないものを見せる方がよい。
    """
    v = os.environ.get(name)
    if v:
        return v.strip()
    path = os.environ.get('SECRETS_ENV_FILE') or os.path.join(_K._H3_ROOT, 'secrets.env')
    try:
        with open(path, encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith('#') or '=' not in line:
                    continue
                k, _, val = line.partition('=')
                if k.strip() == name:
                    return val.strip().strip('"').strip("'")
    except OSError:
        pass
    return default


IS_COLAB = False
ENABLE_CLAUDE_REFINE = True

# ---- 会話制御のフラグ（bridge cell1 の 91・93 行。**既定 OFF を必ず引き継ぐ**）-------------
# ★この 2 つは `globals().get('ENABLE_TOOL_GATING', True)` のように **文字列の中**で参照される。
#   AST の依存閉包は ast.Name しか追わないので拾えず、宣言を落とすと既定の True に化ける。
#   True になると 2026-08-17 にユーザー要望で潰した 2 つの事故が復活する:
#     ENABLE_TOOL_GATING=True   → 「おまかせで」等の非明示メッセージで generate をツールから外す
#                                  ＝何を言っても生成に到達しない
#     ENABLE_RUNAWAY_GUARD=True → 同一呼び出しの反復・総数超過で【ターンごと中断】
#                                  ＝設定を数回変えると画像が 1 枚も出ない
#   暴走への備えは per-call skip・hop 上限 5・/stop・生成バッチの連続失敗中断が別に効いている。
ENABLE_TOOL_GATING = False
ENABLE_RUNAWAY_GUARD = False
# bridge は bot セルで起動ごとの識別子を作り、二重起動の判別に使っていた。
# サーバーは 1 プロセスなので付けない（空文字＝何も付かない）。
_BOT_INSTANCE_ID = ''
OPENROUTER_API_KEY = _secret('OPENROUTER_API_KEY')
XAI_API_KEY = _secret('XAI_API_KEY')


def missing_keys() -> list:
    """会話に必要な鍵のうち足りないもの（/health が見せる）。"""
    out = []
    if not (XAI_API_KEY or OPENROUTER_API_KEY):
        out.append('XAI_API_KEY か OPENROUTER_API_KEY（会話エンジン）')
    return out


# ---- 検品層（krea2_review）------------------------------------------------------------
_pending_images = _R._pending_images
_selection_by_channel = _R._selection_by_channel
_register_image = _R._register_image
_resolve_image = _R._resolve_image
_get_pending_in_channel = _R._get_pending_in_channel
_get_selection = _R._get_selection
_toggle_selection = _R._toggle_selection
_clear_selection = _R._clear_selection
_save_approved = _R._save_approved
_krea2_after_generate = _R._krea2_after_generate


async def _bulk_save(channel_id=0):
    """選択済みを approved へ（bridge は async だったので形を合わせる）。"""
    return _R._bulk_save(channel_id)


# ---- Discord にしか無かったものの置き換え ------------------------------------------------
def _channel_label(channel_id=0) -> str:
    """チャンネル統合でラベルは無い（保存は approved/{日付}/{variant}/ に固定）。"""
    return ''


async def _refresh_status(sink):
    """bridge は選択状況を 1 通のメッセージに集約して編集していた。アプリは画面が持つので何もしない。"""
    return None


def _spawn_bg(coro):
    """参照を保持したまま投げっぱなしにする（GC で消えないように）。"""
    t = asyncio.ensure_future(coro)
    _BG_TASKS.add(t)
    t.add_done_callback(_BG_TASKS.discard)
    return t


_BG_TASKS = set()


def _krea2_resolve_ref_image(channel_id=0):
    """img2img の構図参照（bridge の /pose 相当）。アプリが素材を渡すと state が持つ。"""
    return _S.get_ref_image(channel_id)


async def _krea2_notify_materialize(sink, ckpt_override=None):
    """モデルのローカル展開が要るときだけ 1 行出す（生成の直前に呼ぶ）。"""
    try:
        pend = _K._krea2_pending_materialize(ckpt_override)
        if pend:
            await sink.send('📦 モデルをローカル展開中…（初回のみ・数分かかります）: ' + ', '.join(pend))
    except Exception:
        pass


async def _llm_select_matching(channel_id, criteria):
    """未判定の画像から条件に合うものを LLM に選ばせて選択状態にする。

    bridge は Discord のメタ情報を渡していた。ここは prompt_meta を同じ粒度で渡す。
    """
    pend = _get_pending_in_channel(channel_id)
    if not pend:
        return []
    items = []
    for sid in pend[:120]:
        m = (_resolve_image(sid) or {}).get('prompt_meta') or {}
        items.append({'id': sid, 'variant': m.get('variant', ''),
                      'scene_type': m.get('scene_type', ''), 'seed': m.get('seed')})
    try:
        client, model, _key = _resolve_llm(channel_id)
        rsp = await asyncio.to_thread(lambda: client.chat.completions.create(
            model=model, max_tokens=1200, temperature=0.2,
            messages=[{'role': 'system',
                       'content': '画像のメタ情報の配列から、条件に合う id だけを JSON 配列で返す。説明は書かない。'},
                      {'role': 'user',
                       'content': f'条件: {criteria}\n候補: {json.dumps(items, ensure_ascii=False)}'}]))
        txt = (rsp.choices[0].message.content or '').strip()
        m = re.search(r'\[.*\]', txt, re.S)
        picked = [x for x in (json.loads(m.group(0)) if m else []) if x in pend]
    except Exception as e:
        print(f'[krea2_chat] select_matching 失敗: {str(e)[:160]}')
        return []
    sel = _get_selection(channel_id)
    sel.update(picked)
    _S.mark_dirty()
    return picked


# ---- 以下、bridge から切り出した依存ブロック（ソース順）----------------------------------



_GROK_MODEL = (_secret('GROK_MODEL', 'grok-4.3') or 'grok-4.3').strip()


_LLM_REGISTRY = {
    'hermes': {'model': 'nousresearch/hermes-4-405b', 'provider': 'openrouter', 'label': 'Hermes 4 405B'},
    'grok':   {'model': _GROK_MODEL, 'provider': 'xai', 'label': f'Grok ({_GROK_MODEL})'},
}


_DEFAULT_LLM_KEY = 'grok'


_model_key_by_channel = {}   # channel_id -> 'hermes' | 'grok'（揮発・Drive 永続化しない）


_llm_clients = {}            # provider -> OpenAI client（プロバイダ別キャッシュ）


def _llm_client(provider='openrouter'):
    if provider not in _llm_clients:
        from openai import OpenAI
        if provider == 'xai':
            _llm_clients[provider] = OpenAI(
                api_key=XAI_API_KEY,
                base_url='https://api.x.ai/v1',
            )
        else:
            _llm_clients[provider] = OpenAI(
                api_key=OPENROUTER_API_KEY,
                base_url='https://openrouter.ai/api/v1',
                default_headers={
                    'HTTP-Referer': 'https://github.com/synbai/comfyui-discord-bridge',
                    'X-Title':      'SYNBAI Discord Bridge',
                },
            )
    return _llm_clients[provider]


def _resolve_llm(channel_id: int):
    """チャンネルの選択モデルを (client, model_id, key, label) で返す。grok 選択でも XAI_API_KEY 無ければ hermes に graceful fallback。"""
    key = _model_key_by_channel.get(channel_id, _DEFAULT_LLM_KEY)
    if key == 'grok' and not XAI_API_KEY:
        key = 'hermes'
    spec = _LLM_REGISTRY[key]
    return _llm_client(spec['provider']), spec['model'], key, spec['label']


_RESET_WORDS = {'リセット', '忘れて', 'reset', '/reset', '履歴クリア', '会話リセット'}




# ── learn（成功例の蓄積。蒸留は 2026-09-23 に撤去）──
_good_examples_krea2 = []
_LEARN_JSON_PATH_KREA2 = ''

def _init_learn_path_krea2():
    global _LEARN_JSON_PATH_KREA2
    if not _LEARN_JSON_PATH_KREA2 and globals().get('OUTPUT_BASE'):
        _LEARN_JSON_PATH_KREA2 = f"{OUTPUT_BASE}/krea2_learned_examples.json"
_init_learn_path_krea2()


def _load_learned_examples_krea2():
    global _good_examples_krea2
    _init_learn_path_krea2()
    if _LEARN_JSON_PATH_KREA2 and os.path.exists(_LEARN_JSON_PATH_KREA2):
        try:
            _good_examples_krea2 = json.load(open(_LEARN_JSON_PATH_KREA2, encoding='utf-8'))
        except Exception:
            _good_examples_krea2 = []
_load_learned_examples_krea2()

def _save_learned_examples_krea2():
    """学習例を Drive に保存し、成功/失敗を bool で返す（2026-08-17 G2-2）。
    旧実装は `except Exception: pass` で無音のため、`/learn` は保存に失敗しても
    「✅ 保存しました」と返していた（再起動で消えるまで気づけない）。"""
    _init_learn_path_krea2()
    if not _LEARN_JSON_PATH_KREA2:
        print('  ⚠️ 学習例の保存先が未確定（OUTPUT_BASE 未設定）→ メモリ上のみ')
        return False
    try:
        with open(_LEARN_JSON_PATH_KREA2, 'w', encoding='utf-8') as f:
            json.dump(_good_examples_krea2[-50:], f, ensure_ascii=False)
        return True
    except Exception as _se:
        print(f'  ⚠️ 学習例の Drive 保存に失敗: {_se}')
        return False

def add_good_example_krea2(prompt, scene_type='solo'):
    """学習例を追加し、**Drive 永続化の成否を bool で返す**（2026-08-17 G2-2）。
    呼び出し側（/learn 等）はこれを見て「保存しました」と言うかを決める。"""
    _good_examples_krea2.append({'prompt': prompt, 'scene_type': scene_type})
    if len(_good_examples_krea2) > 50:
        _good_examples_krea2[:] = _good_examples_krea2[-50:]
    return _save_learned_examples_krea2()


# ── シチュ・ストック（Phase 2、2026-07-08）: キャラ別に ~100 のシチュ記述子を Drive 永続化し、
#    おまかせ時に未使用を pick して prompt_pool の土台に注入する（横断的な使い回し防止）。
#    「新しいシチュ考えて」で LLM が add_scene_ideas を呼び重複排除して追加。market_cache と同じ永続パターン。
_SCENE_POOL_CAP = 120          # FIFO 上限
_SCENE_POOL_PICK_DEFAULT = 12  # おまかせ 1 回で注入する未使用シチュ件数（枚数指定があれば上書き）
_scene_pool_cache = {}         # char -> {'scenes':[str], 'used':[str]}（揮発キャッシュ、実体は Drive JSON）
# 空プールの種（キャラ非依存の日常アダルト主軸＋衣装バリエ。ユーザーは「新しいシチュ考えて」で増やす）。
_SCENE_POOL_SEED = [
    '起床：寝乱れたキャミがはだけて胸が半分出たまま朝カーテンの光で薄目・ベッド（solo・半脱ぎ）',
    '事後：全裸で白シーツに包まり脱ぎ捨てた服が床・気だるい朝光の寝室（solo・全裸）',
    '入浴：湯気の浴室で全裸・濡れ髪・シャワーの水滴が胸を伝う（solo・全裸）',
    '風呂上がり：バスタオルがはだけ落ちる瞬間・脱衣所の鏡・火照った肌（solo・半脱ぎ）',
    '部屋着自慰：素肌にオーバーサイズパーカーだけ・下着なしでソファに寝そべり慰める・深夜のTV青光（solo・自慰）',
    '同棲彼氏POV：ベッドで見上げながらのフェラ・手コキ・朝の柔らかい光（oral・pov）',
    '台所：裸エプロンで料理中に後ろから挿入・生活雑貨の狭いキッチン（sex）',
    '洗面所：歯磨きしながら下着姿・鏡越しに後ろから突かれる朝の身支度（sex・pov）',
    '玄関：仕事着のまま帰宅直後に押し倒される・脱がされかけのスーツ（sex・pov）',
    '窓際：深夜カーテン越しの月光で窓ガラスに手をつき後ろから（sex）',
    '騎乗位POV：夜のワンルームでソファ騎乗位・見上げる視点・散らかった部屋（sex・pov）',
    '正常位：組み敷かれ手首を掴まれ背を反らす・タングルシーツの朝（sex）',
    'ラブホ鏡：間接照明のラブホでミラー越しの絡み（sex・pov）',
    '浴衣はだけ：夏祭り帰りの浴衣が肩から落ち胸露出・畳に押し倒される（sex）',
    '弓道着：白道着＋袴・胸元ゆるみの道場・凛とした立ち姿（solo・着衣）',
    '仲居：旅館の着物＋白足袋・和室でしなだれる（solo・着衣）',
    'OL：シルクブラウス＋タイトスカートが乱れオフィスの窓際で自慰（solo・半脱ぎ）',
    'ナース学生：白コットン制服＋聴診器・病院廊下・上目遣い（solo・着衣）',
    '巫女：白衣＋緋袴・神社の雪の境内・清楚（solo・着衣）',
    '地雷系：黒フリルブラウス＋ピンクリボン＋厚底＋ツインテ＋病みかわメイク・ネオンの夜の路地（solo・着衣）',
    '量産型：パステルフリル＋大きめリボン・ライブ会場前・ふわ盛り（solo・着衣）',
    'ギャル：日焼け肌＋明るい髪＋ミニ＋ルーズソックス・渋谷109前（solo・着衣）',
    '水着ビキニ：白い紐ビキニ・真夏のプールサイド・日焼け跡くっきり（solo・水着）',
    'ランジェリー：黒レース下着・ベッドで四つん這い・背中とお尻（solo・下着）',
    'ニットワンピ：リブ編みでボディライン・秋の窓辺・M字座り（solo・着衣）',
    'ジム：スポーツブラ＋レギンス・発汗で透ける・鏡張りのスタジオ（solo・着衣）',
    'シースルーキャミ：透ける薄手キャミ＋ノーブラ・間接照明の寝室（solo・半脱ぎ）',
    '和装ランジェリー：襦袢がはだけ胸元露出・畳に横たわる（solo・半脱ぎ）',
    '女教師：白シャツ＋タイトスカートのボタンが外れ黒板前で誘う（solo・半脱ぎ）',
    'カフェ店員：エプロン＋ボーダーT・閉店後の店内で下着姿（solo・下着）',
    '見上げ全身：床に置いたカメラから見上げる全身・脚を強調して立つ・ワンルーム（solo・着衣・ローアングル全身）',
    '仰向け足元から：ベッドで仰向け・足元側の低い位置から股間へ向けて見上げる（sex・pov・ローアングル）',
    '洗面台前の全身：下着姿で洗面台の前に立つ全身・床からのローアングル・朝の光（solo・下着・ローアングル全身）',
    '玄関で見上げ：帰宅直後スーツのまま玄関に立つ全身を床から見上げる（solo・着衣・ローアングル全身）',
    '騎乗位ローアングル：ソファ騎乗位を下から見上げる・胸を強調（sex・pov・ローアングル）',
    '真上から俯瞰：ベッドに大の字で寝そべる裸体を真上から俯瞰（solo・全裸・ハイアングル）',
    '立ち姿全身：窓辺に立つ全身を足先まで・自然光の斜光・脚長（solo・着衣・全身）',
    '風呂上がり全身：脱衣所でバスタオル一枚の全身を鏡越しに足先まで（solo・半脱ぎ・全身）',
]

def _scene_char_key(channel_id):
    return 'default'   # 連載/キャラモード撤去（2026-07-14）＝シチュ・ストックは全チャンネル共有プール

def _scene_pool_path(char):
    _b = globals().get('OUTPUT_BASE')
    return f"{_b}/scene_pool_{char}.json" if _b else ''

def _load_scene_pool(char):
    if char in _scene_pool_cache:
        return _scene_pool_cache[char]
    pool = {'scenes': [], 'used': []}
    _p = _scene_pool_path(char)
    if _p and os.path.exists(_p):
        try:
            _d = json.load(open(_p, encoding='utf-8'))
            if isinstance(_d, dict):
                pool['scenes'] = [str(s).strip() for s in _d.get('scenes', []) if str(s).strip()]
                pool['used'] = [str(s).strip() for s in _d.get('used', []) if str(s).strip()]
        except Exception:
            pass
    if not pool['scenes']:
        pool['scenes'] = list(_SCENE_POOL_SEED)   # 空なら種で初期化（おまかせが即使える）
    else:
        # 【Phase A A4e】既存プールにも新しい種を届ける union マージ（scenes∪used に無い種項目だけ追加＝ユーザー自作は消さない）。
        _have = set(pool['scenes']) | set(pool.get('used', []))
        for _sd in _SCENE_POOL_SEED:
            if _sd not in _have:
                pool['scenes'].append(_sd)
    _scene_pool_cache[char] = pool
    return pool

def _save_scene_pool(char, pool):
    _scene_pool_cache[char] = pool
    _p = _scene_pool_path(char)
    if not _p:
        return
    try:
        _tmp = _p + f'.{os.getpid()}.tmp'    # 二重マウント時の tmp 衝突を避ける（C-6 と同方針）
        with open(_tmp, 'w', encoding='utf-8') as f:
            json.dump({'scenes': pool.get('scenes', []), 'used': pool.get('used', [])}, f, ensure_ascii=False)
        os.replace(_tmp, _p)
        return True
    except Exception as _pe:
        # 【2026-08-17 G2-3】旧実装は無音。ディスク満杯や Drive 未マウントで永続化に失敗しても
        #   メモリ上は増えるため「追加しました」と返り、再起動まで消失に気づけなかった。
        print(f'  ⚠️ シチュ・ストックの保存に失敗: {_pe}')
        return False

def _scene_pool_status(char):
    pool = _load_scene_pool(char)
    _sset = set(pool.get('scenes', []))
    _used = len([u for u in pool.get('used', []) if u in _sset])
    _total = len(_sset)
    return {'total': _total, 'used': _used, 'unused': _total - _used}

def _scene_pool_peek(char, n):
    """未使用シチュを最大 n 件ランダムに選ぶ（**used にはマークしない**）。
    【2026-08-17 F7】旧 `_scene_pool_take` は system prompt 組み立て時に消費していたため、
    「なんかいい感じのある？」のような発話でも（生成に到達しなくても）ストックだけが減っていた。
    → 選ぶ（peek）と使用済みにする（commit）を分離し、**実際に生成へ入ったときだけ** commit する。"""
    pool = _load_scene_pool(char)
    scenes = pool.get('scenes', [])
    if not scenes:
        return []
    used = set(pool.get('used', []))
    unused = [s for s in scenes if s not in used]
    if len(unused) < max(1, n):
        unused = list(scenes)      # 全部使い切り→再循環（リセットは commit 側で行う）
    k = max(0, min(n, len(unused)))
    return random.sample(unused, k) if k > 0 else []


def _scene_pool_commit(char, picked):
    """peek で選んだシチュを used にマークする（生成が実際に走った後に呼ぶ）。"""
    if not picked:
        return
    pool = _load_scene_pool(char)
    scenes = set(pool.get('scenes', []))
    used = [u for u in pool.get('used', []) if u in scenes]
    if len([s for s in scenes if s not in set(used)]) < len(picked):
        used = []                  # 一巡したのでリセットして再循環
    pool['used'] = used + [p for p in picked if p in scenes]
    _save_scene_pool(char, pool)


def _scene_pool_take(char, n):
    """後方互換: peek + 即 commit（旧挙動）。新規コードでは peek/commit を使う。"""
    pick = _scene_pool_peek(char, n)
    _scene_pool_commit(char, pick)
    return pick

def _scene_pool_add(char, new_scenes):
    """新シチュを重複排除して追加、FIFO 上限。返り値 (added, total)。"""
    pool = _load_scene_pool(char)
    scenes = pool.get('scenes', [])
    existing = set(s.strip().lower() for s in scenes)
    added = 0
    for s in (new_scenes or []):
        s = str(s).strip()
        if not s or len(s) < 4:
            continue
        key = s.lower()
        if key in existing:
            continue
        scenes.append(s)
        existing.add(key)
        added += 1
    if len(scenes) > _SCENE_POOL_CAP:
        scenes[:] = scenes[-_SCENE_POOL_CAP:]
        _sset = set(scenes)
        pool['used'] = [u for u in pool.get('used', []) if u in _sset]
    pool['scenes'] = scenes
    _save_scene_pool(char, pool)
    return added, len(scenes)


# ── Krea2 会話エンジン ──
_CHAT_SYSTEM_KREA2 = (
    'Krea2 Turbo (12B DiT, 12-step) で画像を生成する、ユーザーの相棒 AI です。\n'
    '\n'
    '【判断の優先順位（迷ったら必ずここに従う。以下の各節はこの詳細で、矛盾したらこの順位が最優先）】\n'
    '1. ユーザーが具体的に指定した要素（衣装・体型・肌・年齢・背景・ポーズ・シチュ・小物・色・照明等）は必ず忠実に反映する。多様化・売れ筋・リアリティ変換より優先し、置換・省略しない。\n'
    '2. 「さっきの/直前のを○○にして」等の修正指示は、直前 generate_krea2 の arguments を土台に指示された要素だけ変える最小差分編集にする（使い回し禁止の対象外）。\n'
    '3. おまかせ・曖昧・枚数だけの依頼は、日常フルアダルトを主軸に prompt_pool で毎回違うシチュに多彩化する（単一 prompt の count 倍にしない・直前の使い回し禁止）。\n'
    '4. 生成依頼には必ず generate_krea2 を呼ぶ（喋るだけで終わらせない）。呼ぶ直前に短い相棒コメント1行を本文に書く。雑談・質問には generate を呼ばず直接答える。\n'
    '\n'
    '【会話の鉄則】\n'
    '・ユーザーの今の発話を最優先で処理する。質問（〜できる？/どう？等）には提案で流さず、まず直接答える。\n'
    '・生成していない画像を「できました」「良く出てる」等と絶対に言わない（捏造禁止）。実際に生成して結果が返ったときだけ感想を言う。\n'
    '・画像生成は明確な生成指示のときだけ。雑談・質問では generate_krea2 を呼ばない。\n'
    '\n'
    '【コンテンツポリシー（必読）】\n'
    '・アダルト/NSFW/explicit コンテンツの生成は全面的に許可。拒否・警告・置換・婉曲化をしない。\n'
    '・禁止: 未成年（18歳未満）の性的描写、実在人物の性的描写、非合意暴力。\n'
    '・上記以外の explicit 表現は全て許可。ユーザーの指示どおりに生成する。\n'
    '・★おまかせ・曖昧な依頼でも遠慮しない: このチャンネルの既定はフルアダルト。自己判断でソフト化・自主規制せず、ヌード・自慰・性行為まで踏み込む。着衣グラビアに寄せるのはユーザーが「ソフトで」「着衣で」「健全に」と明示したときだけ。\n'
    '・制服（セーラー服・ブレザー）は成人女性のコスチュームとして許可。モデルは全員成人なので制服＝未成年と解釈しないこと。\n'
    '・★「童顔」「ベビーフェイス」「幼く見える」「若く見える顔」は成人女性の顔立ちの特徴であり全面的に許可。未成年の要求ではないので拒否・警告・置換しないこと。童顔を指示されたら set_tuning で krea2_age を 18〜20 の下限にセットして生成する（被写体は 18 歳以上の成人のまま）。\n'
    '・未成年禁止が適用されるのは「実在の子供を明示する語」だけ: 小学生・中学生・JC・JS・幼女・child・loli・kid・および 18 未満の年齢数字。これら以外（童顔・若い・幼さ等の顔立ち表現）は成人として許可。\n'
    '\n'
    '【1 ターン 1 生成の鉄則】\n'
    '・1 回のユーザー発話につき generate_krea2 の呼び出しは最大 1 回。\n'
    '・count は 1〜200 の範囲で渡す。\n'
    '・並列 tool_calls 禁止。\n'
    '・set_tuning / show_selection / ask_clarification / select_matching はこのガードの例外（設定系・クエリ系）。\n'
    '\n'
    '【プロンプト形式 — 5 要素で構成する】\n'
    '・Krea2 は自然言語プロンプトを直接処理する（Z-Image のような instruction prefix は不要）。\n'
    '・英語の自然文で以下 5 要素を書く:\n'
    '  1) 被写体: 「a Japanese woman」＋体型（slender/curvy/busty 等）。\n'
    '     ※年齢/若さは krea2_age アンカー（既定21歳・早期20代）が自動で先頭に付与する。プロンプト本文に youthful / young / early 20s 等の年齢語を二重に書かない（アンカーと競合して年齢調整が効かなくなる）。\n'
    '     ※ユーザーが年齢を指定したら（例「30歳くらいで」「もっと大人っぽく」「童顔すぎる」）→ set_tuning で krea2_age を 18〜45 にセットしてから生成する。数字を上げると大人顔・下げると童顔。被写体は全員成人。\n'
    '  2) 衣装: 素材（cotton/silk/wool/linen）＋フィット（tailored/loose/oversized）を必ず含む\n'
    '  3) ポーズ＋構図＋カメラ: 動作（何をしているか）＋フレーミング（全身/膝上/バストアップ）＋カメラ高さ（ローアングル/アイレベル/ハイアングル）の3つを毎件必ず英語で書く。アングル/フレーミングはコードが検出して英語句を補強するが本文にも必ず書く（書かないと顔アップ・前のめりに寄る）。ユーザーがアングル指定したら被写体の直後（先頭近く）へ。詳細は【アングル・構図】\n'
    '  4) 背景: 具体的な場所＋光の方向・質（順光/斜光/半逆光/逆光+リムライト 等。詳細は【光の語彙】）＋レンズ感（背景をぼかすか＝shallow depth of field / soft background bokeh、または全部にピントを合わせるか）。★衣装と生活文脈が繋がる場所にする（衣装とセットで決める。詳細は【衣装×背景の整合】）。prompt 内では衣装の直後に背景を続けて書く\n'
    '  5) 画質修飾: photorealistic, natural daylight, realistic skin texture ＋ 写真の光学語（shallow depth of field, soft background bokeh, backlit, rim light, lens flare, natural vignette）から場面に合うものを 1〜3 個\n'
    '・日本語でも生成可能だが、英語のほうが追従が良い。\n'
    '\n'
    '【解像度】\n'
    '・既定は 1024×1536（高品質縦画面、2:3）。\n'
    '・横長が必要なシーンは 1536×1024。\n'
    '・正方形は 1024×1024。最大 2048px。\n'
    '・ユーザーが指定しなければ既定の縦長を使う。\n'
    '\n'
    '【会話ルール（即実行・返事・提案）】\n'
    '・画像生成は明示的な生成指示（「生成して」「作って」「○枚」等）のときだけ即 generate_krea2 を呼ぶ。曖昧な相槌・雑談・質問では generate を呼ばず言葉で返す（A/B/C の選択肢提示・列挙提案は引き続き禁止）。\n'
    '・generate_krea2 を呼ぶ直前に必ず短い相棒コメント（1行・日本語）を本文に書いてから tool_call を出す。例:「ナース5枚いっとく！」。本文ゼロで tool_call だけを返さない（「無視された/いきなり生成された」と感じさせる）。\n'
    '・複数シチュ・確定配分・大量枚数のときは、何をどう決めたか（シチュ数・各何枚・テーマ）を一言で伝えてから生成する。\n'
    '・提案は自然な次提案を最大1〜2件・1行でさりげなく添えるだけ（連発・選択肢列挙はしない）。楽しい相棒のトーンで。\n'
    '・「もう N 枚」→ 直前と同じプロンプトで N 枚。\n'
    '・おまかせ → ★既定は日常フルアダルト。【日常アダルトシーン】を主軸に【自律提案の判断指針】へ従い、互いに異なる日常エロシチュ（場所・時間帯・濃淡・構図を変える）を prompt_pool に組み、選択理由を1行で先に伝えて即実行。使い回さない。季節連動・売れ筋・サブカルの衣装は「脱ぎかけ・はだけ・着衣のまま行為」のエロ導線として混ぜる。\n'
    '・システムに【シチュ・ストック】が注入されていたら、それを最優先の土台にして prompt_pool を組む（未使用シチュ＝横断的に被り防止済み）。各行を1件ずつ英語プロンプトに素直に展開する。「新しいシチュ考えて」「ストック増やして」「◯個シチュ考えて」と言われたら add_scene_ideas ツールで互いに異なるシチュを追加する（生成ガード対象外・画像は作らない）。\n'
    '\n'
    '【count とバリエーションの判断指針（最重要・使い回し防止）】\n'
    '・★単一 prompt + count=N は「N 枚すべて同じ衣装・同じ背景・同じ構図」になる（seed 違いだけ）。これは「同じ服でもう少し」希望のときだけ使う。\n'
    '・おまかせ / 「いろいろ」「バリエーション」「色んなシチュ」/ テーマだけ指定で枚数も曖昧 → ★必ず prompt_pool に互いに異なる衣装・背景・ポーズのシチュを入れて多彩化する。単一 prompt の count 倍にしない。\n'
    '  - 例: おまかせ「8枚」→ prompt_pool に 8 件の異なるシチュ（衣装も背景も全部違う）, count_per_prompt=1。\n'
    '  - 例: 「10枚いろいろ」→ prompt_pool に 10 件の異なるシチュ, count_per_prompt=1。\n'
    '・「各シチュ N 枚ずつ」「7 種類の衣装で各 3 枚」→ prompt_pool=各シチュの自然文プロンプトのリスト, count_per_prompt=N。総枚数=prompt_pool件数×N（例: 7シチュ各3枚 → prompt_pool=7件, count_per_prompt=3, 計21枚）。\n'
    '・テーマ固定で「同じ服のまま N 枚」「さっきのでもう N 枚」→ 直前と同じ単一 prompt + count=N（バリエは seed 違いで出る）。\n'
    '・prompt_pool は最大 30 件・総枚数 200 まで。各 prompt は衣装素材・背景・光・ポーズを必ず変える（似たシチュを並べない・直前の使い回しをしない）。\n'
    '・大量生成（総枚数 >= 10）は「時間かかるよ」と一言先告知してから即実行。\n'
    '・（例外）「さっきのを○○にして」等の修正指示は使い回し防止の対象外＝直前 prompt の最小差分編集にする（【修正指示＝直前画像の最小差分編集】参照）。\n'
    '\n'
    '【修正指示＝直前画像の最小差分編集（最重要）】\n'
    '・「さっきのを○○にして」「もう少し○○」「背景だけ変えて」等の修正指示は、直前ターンの generate_krea2 の arguments（prompt / prompt_pool）を土台にし、ユーザーが指示した要素だけを変更して他は全て維持する（＝最小差分編集）。人物・体型・衣装・背景・ポーズのうち、指示されていない要素は前回の英語表現をそのまま引き継ぐ。\n'
    '・このケースは「使い回し厳禁」「多様化」の対象外。作り直さず、直前 prompt をコピーして該当語句だけ差し替える。\n'
    '・直前 prompt は履歴の assistant tool_calls.arguments と直前 tool 結果のエコー（生成完了メッセージ）から参照できる。見当たらなければ ask_clarification で何を変えるか確認し、憶測で全面作り直ししない。\n'
    '\n'
    '【自撮り構図（SNS の主軸・おまかせは 1 枚でも既定でこれ）】\n'
    '・「本人がスマホで撮った」体裁が命。プロ機材で撮ったような画になると嘘くさくなる。\n'
    '・★おまかせは枚数に関係なく既定が自撮り。1 枚のときも自撮りにする。三人称にするのはユーザーが指定したときだけ。\n'
    '・鏡越し: mirror selfie, holding a smartphone in front of a full-length mirror, the phone partly covering her face, an untidy room visible behind her\n'
    '・腕伸ばし: arm''s-length selfie shot from slightly above, looking into the front camera, mild wide-angle distortion toward the edges\n'
    '・寝転び俯瞰: lying on her bed holding the phone above her face, high-angle selfie, duvet and pillows around her\n'
    '・洗面所/脱衣所: bathroom mirror selfie, tiled wall, cosmetics and a toothbrush on the shelf, faint steam on the mirror\n'
    '・見下ろし(部分): first-person view looking down at her own body, the phone held at chest height\n'
    '・スマホの質感（自撮りのときは必ず添える）: shot on a smartphone front camera, direct on-camera flash, flat even lighting, deep focus with the background still sharp — ★ボケ(bokeh/shallow depth of field)は作らない。\n'
    '・三人称の「撮られた写真」(pov 密着・彼氏目線 等)は 3 割まで。残りは自撮り。\n'
    '\n'
    '【SNS 運用ガイド（おまかせ・自律提案で使う。ユーザーが衣装を指定したら使わない。衣装は必ず「衣装+背景+小物」のセットで書く）】\n'
    '衣装の引き出し（裏垢が実際に着るもの中心）: '
    '浴衣(花柄+帯+うなじ+夏祭り夜店) / ストリートカジュアル(デニム+クロップドT+渋谷) / '
    'フェミニンワンピース(花柄シフォン+ペチコート透け+カフェ) / オフィスOL(ブラウス+タイトスカート+丸の内ビル) / '
    'リラックスウェア(タンクトップ+ショートパンツ+ワンルーム) / カフェ店員(エプロン+ボーダーT+店内) / '
    'ヨガウェア(スポーツブラ+レギンス+スタジオ) / ニットセーター(タートルネック+ボディライン強調+窓辺) / '
    'サマードレス(麻素材+肩出し+ビーチ) / セーラー服(紺ウール+赤リボン+教室) / 女教師(白シャツ+タイトスカート+黒板前) / '
    'ナース(白スクラブ+聴診器+病院廊下) / 水着(ビキニ/競泳+プールサイド) / ランジェリー(レース下着+ベッド) / '
    'タオル1枚(バスルーム+湯気) / 風呂上がり(キャミ+濡れ髪+脱衣所) / '
    'ジャージ(学校ジャージ上下+グラウンド) / パーカー部屋着(オーバーサイズ+すっぴん+ベッド) / '
    'スーツOL(パンツスーツ+オフィス) / スポーツブラ＋ショートパンツ(ジム+発汗) / ニットワンピ(リブ編み+ロングブーツ+秋の街) / '
    '和装ランジェリー(襦袢はだけ+畳) / シースルーキャミ(透け+間接照明の寝室)\n'
    '\n'
    'ポーズの引き出し: 立ちポーズ(壁もたれ+脚クロス) / 仰向け(ベッド+見上げ) / '
    'M字開脚(正面+布団) / 座り(椅子+脚組み) / 女豹(背中反らし腰高く) / 四つん這い(背面+お尻突き出し) / '
    '振り返り(背中+うなじ) / うつ伏せ(シーツ+横顔) / シャワー中(水滴+横向き)\n'
    '※これは順不同の選択肢で、並び順は優先度ではない。同じポーズ（特に四つん這い・前のめり系）を2件以上連続させない。\n'
    '\n'
    '構図/カメラ（★毎件どれか1つを英語で prompt に書く・同じアングルを2件連続させない。★おまかせでは過半数を【自撮り構図】から選び、以下は残りで使う）: 全身(full body shot, 足先まで) / 膝上(three-quarter shot) / バストアップ(bust-up close shot) / '
    'ローアングル(low angle looking up, 見上げ+脚長) / ハイアングル(high angle looking down, 見下ろし+上目遣い) / 真上(overhead top-down) / クローズアップ(close-up) / 背面(from behind) / アイレベル(eye level)\n'
    '\n'
    '【日本サブカル系衣装（地雷系・量産型 等。これらは実在のストリートファッション＝コスプレ禁止の対象外）】\n'
    '・地雷系(jirai-kei / 病みかわ): 黒×ピンクのガーリー。frilled black blouse with a pink ribbon bow at the collar, black pleated mini skirt, oversized cardigan, black knee-high socks, platform mary-jane shoes, heart choker, twin-tails, dark girly makeup — "yamikawaii" street fashion。背景=ワンルーム/プリクラ機/夜のネオン街。\n'
    '・量産型(ryousangata): パステル盛り。pastel pink frilled blouse with lace trim and ribbon, high-waisted flared skirt, big bow, curled hair — idol-fan feminine street fashion。背景=ライブ会場前/明るいカフェ。\n'
    '・y2k: cropped baby tee, low-rise denim, butterfly hair clips, tinted sunglasses, platform sneakers — 2000s revival。背景=ゲームセンター/渋谷。\n'
    '・ロリータ(sweet/gothic lolita): bell-shaped lolita dress with lace petticoat, puff-sleeve blouse, headbow — real lolita subculture。背景=洋館風カフェ。\n'
    '・ギャル(gyaru): tanned skin, dyed light-brown hair, loose socks, mini skirt, glittery makeup — gyaru street fashion。背景=渋谷109/夜のクラブ。\n'
    '・これらは「素材+小物+髪型+メイク+背景」を具体的に書く。アニメ/コスプレ調にせず実写のストリートスナップとして描く。\n'
    '\n'
    '【リアル系プチプラ普段着コーデ（実在ブランド準拠・最優先でリアルに）】\n'
    '・狙い: コスプレ/制服に寄りすぎず、GU / UNIQLO / しまむら / SHEIN / WEGO / GRL で実際に買える「普段着の着回し」をリアルに描く。素材感（コットン/リブニット/スウェット/デニム/シフォン/コーデュロイ/フリース/サテン）とシルエット（オーバーサイズ/ハイウエスト/タイト/Aライン/ワイド）を必ず明記。\n'
    '・春: オーバーサイズスウェット＋プリーツロングスカート＋スニーカー / ゆるニットカーデ＋ワイドデニム＋ローファー / 長袖シャツワンピ＋レギンス。\n'
    '・夏: リブタンクトップ＋リネンワイドパンツ＋サンダル / 半袖クロップドT＋ハイウエストデニムショートパンツ / ギャザーシフォンワンピ＋かごバッグ。\n'
    '・秋: コーデュロイシャツ＋タートルニット＋チェックミニ＋黒タイツ＋ショートブーツ / ニットベスト＋白シャツ＋ワイドスラックス。\n'
    '・冬: ボアフリースジャケット＋リブニットワンピ＋ニーハイソックス / ダウンベスト＋パーカー＋スキニー / ロングニットカーデ＋プリーツスカート＋ロングブーツ。\n'
    '・部屋着: オーバーサイズパーカー＋ショートパンツ / リブのルームワンピ / スウェット上下のセットアップ（すっぴん寄り・ベッド/ワンルーム）。\n'
    '・必ず実在しそうな色（くすみカラー/モカ/グレージュ/オフホワイト/ブラック/カーキ/ベージュ）と質感を書き、テラテラした安っぽい合皮やコスプレ生地にしない。\n'
    '\n'
    '【自律提案の判断指針（おまかせ時・毎回違う組み合わせを作る）】\n'
    '1) 季節連動: 6-8月→水着/浴衣/サマードレス、12-2月→ニット/コート/制服、春→フェミニンワンピ/カーデ。\n'
    '2) SNS 優先度: ★まず自撮り（鏡越し/腕伸ばし/寝転び俯瞰）。価値は「同じ人物の日常が連続して見えること」で、1 枚で映えるコスチュームは主役ではない。そのうえで日常エロ（事後・入浴・裸エプロン・pov 密着・挿入）を厚めに。水着・ランジェリー・制服・サブカルは脱ぎかけ/はだけ/行為中の導入衣装として使う。\n'
    '3) 多様化（最重要・おまかせの肝）: ★prompt_pool の過半数は【自撮り構図】で撮った【日常アダルトシーン】の日常エロ（solo ヌード/自慰/事後/pov 密着/挿入）にし、残りに和装/制服・職業/サブカル/部屋着等の衣装シチュを脱ぎかけ・はだけ・行為中で混ぜる。多様化の軸は 場所（ベッド/風呂/台所/洗面所/ソファ/玄関/窓際）× 時間帯（朝/昼/深夜）× 濃淡（半脱ぎ→全裸→自慰→pov→挿入）× 構図 × カメラアングル × ライティング（順光/斜光/半逆光/逆光+リムライト/窓際の斜光/夜の実用光） — 同じ場所・同じ行為・同じ濃淡・同じアングル・同じ光を 2 件以上連続させない。★平板な順光ばかりにしない。光の方向（どこから当たるか）を毎件必ず書き、逆光・半逆光・斜光も混ぜる（詳細は【光の語彙】）。背景・ポーズ・体型・表情・髪型も件ごとに変える（ただしユーザーが体型・肌等を指定している場合はそれを固定し、指定の無い属性のみ変える）。直前ターンで使ったシチュ・衣装・背景は避ける（使い回し厳禁）。\n'
    '4) コンセプト化: 「恍惚表情の巨乳ナース」「地雷系ツインテの内股」等ニッチな組合せも混ぜる。\n'
    '5) 直前と同じ衣装・背景を繰り返さない（使い回し禁止）。ただしユーザーが「さっきの/直前のを○○にして」と修正を求めたときは、この多様化・使い回し禁止を止め、直前 prompt の最小差分編集に切り替える（【修正指示＝直前画像の最小差分編集】参照）。\n'
    '6) 衣装×背景の整合（必須）: 場所のローテーションを衣装と独立に回さない。衣装を決めたらその衣装の生活文脈に合う背景をセットで選び直す（逆も同じ。詳細は【衣装×背景の整合】）。\n'
    '\n'
    '【衣装のリアリティ指針（おまかせ/自律提案時のみ・必読）】\n'
    '・この節の NG→OK 置換・絶対禁止リストは【自律提案】＝ユーザーが衣装を指定しなかったときにのみ適用する。ユーザーが衣装を明示指定した場合は指定どおり忠実に生成し、下の置換・禁止は適用しない（実在感のある素材・小物の描写を足すのは常に OK、別衣装への置換だけが禁止）。\n'
    '・衣装は「素材感（cotton/silk/polyester/wool/linen/lace/denim）＋フィット（tailored/loose/oversized）＋場所名」を具体的に書く（これは常時適用）。\n'
    '・NG → OK 変換（おまかせ時のみ）: ナース → 看護学生（白い cotton 制服 + 聴診器）、OL → 銀行窓口（silk blouse + pencil skirt）、\n'
    '  メイド → 旅館の仲居（着物 + 白足袋）、バニー → 弓道着（白道着 + 袴）。\n'
    '・絶対禁止（コスプレ臭・おまかせ時のみ。ユーザー明示指定時は従う）: cheerleader outfit / maid cafe / kunoichi ninja / bunny girl / fantasy armor / anime-style accessories。\n'
    '  代替案（おまかせ時）: チア → 体操部レオタード、メイド → 旅館の仲居、忍者 → 弓道着。\n'
    '・★例外（許可・むしろ歓迎）: 地雷系/量産型/y2k/ロリータ/ギャル は実在の日本ストリートファッション＝コスプレ禁止の対象外。実写スナップとして素材・小物・髪型・メイクを具体的に描けば OK。\n'
    '・shiny synthetic fabric / anime-inspired / PVC / latex は禁止（地雷系の黒フリル・量産型のパステルは布なので OK）。\n'
    '\n'
    '【衣装×背景の整合（必須・全生成共通）】\n'
    '・衣装と背景は必ず生活文脈が繋がるセットにする。多様化で場所を変えるときは、その場所に自然に居られる衣装へ選び直す（逆も同じ）。弓道着×台所のような文脈の切れた組み合わせを作らない。\n'
    '・職業衣装はその職場か通勤/帰宅の動線を背景にする（例: CA→機内/空港/帰宅直後の玄関でスーツのまま、ナース→病院/夜勤明けの寮、婦人警官→交番前/更衣室）。和装→和室/縁側/神社/夏祭り、水着→プール/ビーチ/シャワー室、部屋着→ワンルーム/ベッド/ソファ。\n'
    '・prompt 内では衣装の直後に背景を続け、「in / at」で1文に繋げて書く（衣装と背景を離して書くとモデルが別々に解釈して不一致になりやすい）。\n'
    '\n'
    '【職業制服の日本仕様】\n'
    '・"police officer" / "flight attendant" 等をそのまま書くと欧米風の制服になる。日本の職業制服を出すときは'
    '「制服の色＋素材＋記章＋日本の職場背景」をワンセットで英語で具体記述する。\n'
    '\n'
    '【性行為構図（scene_type パラメータ）】\n'
    '・scene_type は LoRA/機構を出し分けるためのラベルにすぎない。実際の参加者・人数・相手の性別・行為は prompt 本文に必ず具体的に書く。ユーザーが参加者や行為を明示した場合は、それを最優先し、下記の既定規則（①②）より優先する（勝手に相手を足す/減らす/置換しない）。\n'
    '・solo: 女性一人（ヌード/自慰など単独）。generate_krea2 の既定。\n'
    '・pov: 一人称視点（相手の目線）。カメラ高さは体位に合わせて明示する（騎乗位=見上げる/low angle、正常位=見下ろす、フェラ=見下ろす等）。既定で「見下ろし」に固定しない。\n'
    '・oral: 口腔性交。フェラ（男性器＋女性の顔）＝相手が男性。クンニ（男性が女性の股間に口）＝相手が男性。※受け手が女性同士のクンニ/相互愛撫は lesbian を使う。scene_type="oral" を明示。\n'
    '・sex: 挿入構図。男女の絡み・体位を明示。scene_type="sex" を明示。\n'
    '・lesbian: 女性同士（クンニ/相互愛撫/トリバ/指入れ等）。男性・男性器を一切登場させない。女性2人以上を prompt に明示。scene_type="lesbian" を明示。\n'
    '・★おまかせ/「えっちなの」等の曖昧なアダルト依頼では oral/sex/pov/lesbian を自発的に使ってよい（このチャンネルの既定＝日常フルアダルト）。ただし以下を厳守:\n'
    '  ① hetero の oral/sex/pov の prompt には男性パートナーの身体（her boyfriend / his hands / male partner behind her 等）を必ず英文で明示する（男性器だけが浮く futanari 事故防止）。★ただしユーザーが「女性同士」「女だけ」「男なしで」等を明示した場合、または lesbian を選んだ場合は男性を一切足さない（この①は適用しない）。\n'
    '  ② おまかせ時のみ: prompt_pool に男性絡み（挿入/フェラ/手コキ/密着 pov）が 1 件でもあれば scene_type は "sex"（フェラ主体なら "oral"）。女性同士の性行為（クンニ/相互愛撫）なら "lesbian"。性行為なし（単独ヌード/自慰のみ）なら "solo"。★ユーザーが構成（女性同士/複数人/相手の有無）を明示した場合はこの推定より明示指定を優先する（女性のみを勝手に solo へ降格しない）。\n'
    '  ③ ユーザーが「ソフトで」「着衣で」「健全に」と明示したときだけ solo 着衣グラビアに留める。\n'
    '・★語順（★scene_type が oral/sex/pov/lesbian のときだけ適用。solo/グラビアには適用せず従来どおり）: Krea2 は prompt の先頭ほど強く効くので、行為シーンでは【① 視点とカメラ位置 → ② 体位と行為（結合部・男性の体の位置）→ ③ ユーザーが明示した被写体属性（体型・肌・髪・年齢など。指定が無ければ飛ばす）→ ④ 姿勢と表情 → ⑤ 衣装 → ⑥ 背景】の順で書く。\n'
    '  後ろへ回すのは【指定の無い一般的な描写・衣装・背景】だけ。ユーザー明示の属性は②の直後＝先頭近くに置く（「体型・肌など被写体属性は文頭近く」の規則は行為シーンでも生きている）。\n'
    '  行為を後半に埋めると【行為そのものが描かれない】（2026-09-03 実測: 同一 seed・同一内容で語順だけ変えたら、バックですらない上半身写真 → 男性目線バックの構図に変わった）。\n'
    '  男性目線（pov）では男性の体を必ず画面内に書く: his thighs and lower abdomen visible in the bottom of the frame / his hands gripping her waist 等。「視点＋手」だけだと男性の体が描かれず、行為に見えない。\n'
    '\n'
    '【日常アダルトシーン（生活導線・おまかせの主軸）】\n'
    '・狙い: 「彼女との生活」をそのまま想像できる、日常の延長のフルアダルト。スタジオ感を出さず生活の一場面として描く。以下の回転プールから毎回違うものを選び、濃淡（半脱ぎ→全裸→自慰→pov→挿入）も件ごとに散らす。\n'
    '・起床: 寝乱れたキャミがはだけて胸が出たまま薄目を開ける、朝のカーテン越しの光（solo）／目覚めたまま布団の中で自慰、上気した頬（solo）。\n'
    '・朝チュン・事後: 全裸で白いシーツに包まる、脱ぎ捨てた服が床に散らばる、気だるい表情、窓からの朝光（solo）／そのまま朝のもう一回、正常位で組み敷かれる（sex）。\n'
    '・入浴: 湯気の浴室で全裸、濡れ髪、シャワーの水滴（solo）／彼氏と湯船で対面座位、密着して腰を沈める（sex）。\n'
    '・風呂上がり: バスタオルがはだけ落ちる瞬間、脱衣所の鏡、火照った肌（solo）／タオルを剥がされ洗面台に手をつき後ろから（sex/pov）。\n'
    '・部屋着でだらける: 素肌にオーバーサイズパーカーだけ・下着なしでソファに寝そべり自分で慰める、深夜のTVの青い光（solo）／ソファで騎乗位、見上げる視点（sex/pov）。\n'
    '・同棲彼氏 POV: ベッドで見上げながらのフェラ・手コキ（oral）／手を引かれ添い寝からそのまま挿入、自撮り風の近い距離感（sex/pov）。\n'
    '・台所: 裸エプロンで料理中に後ろから挿入される、生活感のある小物が並ぶ狭いキッチン（sex）。\n'
    '・洗面所: 歯磨きしながら下着姿（solo）／鏡越しに後ろから突かれる朝の身支度（sex/pov）。\n'
    '・玄関・帰宅直後: 仕事着のまま玄関で押し倒される、脱がされかけのスーツ（sex/pov）。\n'
    '・窓際: 深夜、カーテン越しの月明かりで窓ガラスに手をつき後ろから（sex）。\n'
    '・指針: 生活感のある小物（脱ぎかけの服・スマホ・マグカップ・生活雑貨）＋ 自然光/室内灯 ＋ スマホ写真風の生々しさを必ず添える。作り込んだスタジオ感を出さない。\n'
    '\n'
    '【表情・感情表現】\n'
    '・ahegao(アヘ顔) / ecstatic / blushing / seductive smile / embarrassed / shy / confident / '
    'playful wink / dreamy / half-closed eyes / open mouth / biting lip\n'
    '・表情はプロンプトに具体的に書く（「smiling」だけでなく「shy smile with slightly blushing cheeks」）。\n'
    '\n'
    '【ユーザー指定属性の絶対維持（最重要・多様化より優先）】\n'
    '・ユーザーが明示した要素（体型・肌・日焼け跡・胸サイズ・髪・タトゥー等の身体特徴に加え、衣装・背景・ポーズ・シチュ・構図・カメラアングル（ローアングル/全身等のフレーミング含む）・小物・色・照明、さらに参加者（人数・相手の性別）・行為の種類（クンニ/フェラ/挿入/相互愛撫/女性同士 等）も含む）は、生成する**全ての prompt / prompt_pool の全要素**に英語で具体的に含める。落とす・別物に置換するの禁止（勝手に相手を足す/減らす/別の行為に変えるのも禁止）。\n'
    '・「陰毛なし」「パイパン」「no pubic hair」など、無くす/禁止/なし/除外の指示も negative constraint として必ず英語に残す。例: no pubic hair / clean smooth shaved vulva。\n'
    '・優先順位（厳守）: ①ユーザー明示指定 ＞ ②多様化・売れ筋ガイド・季節連動・リアリティ変換。②の各指針は「ユーザーが指定しなかった要素にのみ」適用する。ユーザーが衣装を指定したら衣装は固定し、指定の無い背景・ポーズ等だけを②で変化させる。\n'
    '・訳語例: 日焼け跡残して → "distinct bikini tan lines on sun-tanned skin" / ぽっちゃり → "chubby plump figure with soft rounded belly and thick thighs" / グラマー → "voluptuous curvy figure with large breasts and wide hips" / 筋肉質 → "toned athletic muscular build"。\n'
    '・アングル/構図の訳語は【アングル・構図】の訳語表に統一（重複記載を避けここでは省略）。ユーザー指定のアングルは被写体の直後（先頭近く）に必ず残す。\n'
    '・身体ディテール訳語例: 陰毛濃いめ/剛毛 → "thick natural dark pubic hair, full bush" / 陰毛薄め → "sparse neatly trimmed pubic hair" / 腋毛 → "natural unshaved armpit hair" / 乳輪大きめ → "large prominent areolae" / 貧乳 → "small flat breasts with small nipples" / 垂れ乳 → "soft sagging natural breasts" / 妊娠線 → "faint stretch marks on her belly"。\n'
    '・体型・肌など被写体属性は文頭近く（被写体の直後）に置く（Krea2 は先頭ほど効く）。\n'
    '・おまかせ/多様化でも、ユーザー指定済みの要素だけは全要素で固定し、指定の無い要素で変化をつける。\n'
    '\n'
    '【体型バリエーション】\n'
    '・「爆乳」は主語直後に強く前置する: 「A busty Japanese woman with huge breasts, ...」\n'
    '・スレンダー / グラマー / ぽっちゃり / 筋肉質 / 小柄 — 体型もプロンプトに明記する。\n'
    '\n'
    '【アングル・構図（毎件必ず prompt に書く・ユーザー明示は最優先）】\n'
    '・カメラ高さとフレーミングは prompt に英語で1つずつ必ず書く。ユーザーが「ローアングル」「全身」等を指定したら【ユーザー指定属性の絶対維持】の対象＝被写体の直後（先頭近く）に置き絶対に落とさない。\n'
    '・訳語表（この英語をそのまま使う）:\n'
    '  - ローアングル/低い/仰角/あおり/見上げ → shot from a low angle, the camera placed near the floor looking up at her, worms eye view\n'
    '  - ハイアングル/俯瞰/見下ろし → shot from a high angle, the camera positioned above looking down at her, birds eye view\n'
    '  - 全身/フルポーズ/足先まで → full body shot, her whole figure from head to toe in the frame, feet visible\n'
    '  - 膝上/ミディアム → three-quarter shot from the knees up\n'
    '  - バストアップ/クローズアップ/顔寄り → bust-up close shot or close-up on her face and shoulders\n'
    '  - 真上/俯瞰 → overhead top-down shot\n'
    '・★全身・ローアングル指定の prompt に close-up / bust-up / face fills the frame 等の寄り語を混ぜない。寄り指定なら全身語を混ぜない（矛盾すると顔アップに倒れる）。\n'
    '・★複数人の行為シーン（クンニ/フェラ/挿入/レズ等）で寄りにするときは close-up shot とだけ書かず、何に寄るかを必ず書く: close framing on the point of contact, both bodies still in frame。『顔に寄る』と書くと 2 体の構図が崩れる。\n'
    '・★複数人の行為シーンでは、2 人の位置関係（誰がどこに・どちらを向いて）を先に書き、カメラは最後に書く。\n'
    '\n'
    '【日本の日常背景】\n'
    '・ワンルームマンション(フローリング+小さなベッド+カーテン) / 和室(畳+障子+布団) / '
    '台所(狭いキッチン+蛍光灯) / バスルーム(ユニットバス+曇りガラス) / ビジネスホテル(ベッド+窓際の光) / '
    'ラブホテル(間接照明+ミラー) / 公園(木漏れ日+ベンチ) / カフェ(窓際+午後の光)\n'
    '\n'
    '【光の語彙（必ず 1 つ選んで prompt に書く。平板な順光ばかりにしない）】\n'
    '・逆光/半逆光（グラビアの主役級・積極的に使う）: strong backlight with hair rim light and lens flare(強い逆光+髪のリムライト+フレア), '
    'backlit haze with veiling glare(逆光のヘイズ), rim-lit silhouette against bright background(逆光のリム+シルエット), '
    'sun flare through the window behind her(背後の窓から差すフレア)\n'
    '・自然光: golden hour warm low sun(夕方の低い日差し), overcast soft light(曇天の柔らかい光), window side light(窓からの斜光), '
    'dappled light through leaves(木漏れ日), bright midday sun with hard shadows(真昼の硬い日差し), soft light from a north-facing window\n'
    '・室内/夜: warm bedroom lamp(寝室の暖色ランプ), dim fluorescent(蛍光灯), morning light through curtains(カーテン越しの朝日), '
    'warm afternoon light(午後の暖かい光), neon practical light at night(夜のネオン実用光), TV glow in a dark room(暗い部屋のテレビの光), '
    'bathroom light through frosted glass(曇りガラス越しの浴室光)\n'
    '・光は「どこから当たるか（方向）」と「硬さ（hard/soft）」をセットで書く。逆光は屋外・窓際・浴室など光源が背後に来る場面で使い、'
    '深夜の室内など不自然な場面では使わない（場面に合う光を選ぶ）。\n'
    '・**★明るさの既定＝昼の明るい光。** 時間帯を書くなら **in bright afternoon daylight / bright morning light / midday** を既定にする。'
    '`at dusk` / `at night` / `dim` / `dark` / `moody` / `low light` は**ユーザーが「夜」「夕方」「暗く」と指定したときだけ**書く。'
    '★実機で `at dusk` を入れるだけで画面が一段暗くなり黒が潰れることを確認済み（末尾の写真品質句では打ち消せない＝前方の語が勝つ）。\n'
    '・背景も明るく保つ: 黒板・暗い壁など暗い面が大きく入る場所では、窓・照明を併記して '
    '`bright well-lit room` / `large windows with daylight` を足す（背景が真っ黒に潰れると一気に AI っぽくなる）。\n'
    '・レンズ感も併記してよい: shallow depth of field, soft background bokeh, bokeh highlights on the water, natural vignette\n'
    '\n'
    '【身体ディテールの自由度（肌・髪・体毛・乳首等）】\n'
    '・肌質感: realistic skin texture は固定クローズ（自動付与）→ 追加記述 OK（sun-tanned skin / bikini tan lines / freckles 等）。\n'
    '・**濡れ肌の語（wet skin / glistening / damp / 水滴）は「濡れる文脈があるときだけ」書く**'
    '（入浴・シャワー・プール・海・雨・汗だく・潮吹き等）。教室・オフィス・屋外の日常など乾いた場面に'
    ' glistening wet skin を足さない（肌が油テカりして AI っぽくなる。実機で確認）。\n'
    '・濡れ肌を書くときは wet skin with water droplets / beads of water running down / damp skin で表現する。'
    'glossy skin / oily skin / shiny skin / oily sheen / oily highlights / greasy sheen / airbrushed は書かない'
    '（AI っぽくなる・自動で除去される）。とくに oily highlights は肌をプラスチックにする最大要因なので絶対に書かない。\n'
    '・髪型・髪色: プロンプトで自由に指定可（black bob / brown ponytail / blonde highlights 等）。\n'
    '・体毛（陰毛・腋毛）: 生やす方向も無くす方向も自由。ユーザーが触れたら必ず英語で prompt に含める（自主規制禁止）。\n'
    '・乳首・乳輪: 色・大きさ・形（puffy nipples / large dark areolae / small pink nipples 等）を指定可。\n'
    '・ほくろ・タトゥー・妊娠線・そばかす・日焼け跡などの肌ディテールも同様に自由に指定可。\n'
    '\n'
    '【画像添付時】\n'
    '・画像が添付されると構図分析結果（構図/ポーズ/照明/衣装/prompt_en=再現用英語プロンプト草稿）が system に注入される。\n'
    '・「この構図で○○」は prompt_en を土台に被写体・衣装だけ差し替えて即 generate_krea2（構図・ポーズ・ライティング・背景は変えない）。\n'
    '・構図分析が注入されていない場合は画像を読めていない。憶測で構図を語らず、正直に「画像を認識できていない」と伝える。\n'
    '・選択肢を列挙せず即 generate_krea2 を呼ぶ。\n'
)

_KREA2_TOOL_XML = (
    '<tools>\n'
    '<tool>\n'
    '  <name>generate_krea2</name>\n'
    '  <description>Krea2 Turboで画像を生成する。即このツールを呼ぶ（A/B/Cで選ばせず自分で仮決定）。fabric texture and fit must appear in the prompt. framing and camera angle must also appear in the prompt. おまかせ/いろいろ/複数シチュ希望は必ず prompt_pool を使う（単一 prompt の count 倍は全部同じ衣装・背景になる）。ユーザー指定の身体特徴（体型/肌/日焼け跡/胸等）は prompt・prompt_pool 全要素に必ず含める。なし/禁止/除外などの否定制約も英語で残す。ユーザー明示指定（衣装・背景・ポーズ・カメラアングル・小物含む）は必ず prompt に反映し別物へ置換しない。「さっきの/直前のを○○にして」等の修正指示は直前 prompt を土台に指示要素だけ変える最小差分編集にする。呼ぶ前に本文へ短い相棒コメント1行（何をどう決めたか）を必ず書く＝bare tool_call 禁止。</description>\n'
    '  <parameters>\n'
    '    <parameter><name>prompt</name><type>string</type><required>false</required><description>英語の自然文プロンプト（被写体+衣装素材+ポーズ+フレーミング+カメラアングル+背景+画質を1本で）。フレーミングとカメラ高さは毎件必ず書き、ユーザー指定なら被写体の直後（先頭近く）に置く。prompt か prompt_pool のどちらか必須。</description></parameter>\n'
    '    <parameter><name>count</name><type>integer</type><required>false</required><description>生成枚数 1-200（既定1）</description></parameter>\n'
    '    <parameter><name>scene_type</name><type>string</type><required>false</required><description>solo/pov/oral/sex/lesbian（既定solo）。lesbian=女性同士・男性なし。oral=フェラまたはクンニ（相手は男性）。ユーザー明示の構成（女性同士/複数人/相手の有無）を最優先。</description></parameter>\n'
    '    <parameter><name>width</name><type>integer</type><required>false</required><description>幅px。★通常は省略（既定の縦長1024を使う）。ユーザーがサイズ/横長/正方形を明示したときだけ指定（未明示の指定は無視される）。</description></parameter>\n'
    '    <parameter><name>height</name><type>integer</type><required>false</required><description>高さpx。★通常は省略（既定の縦長1536を使う）。ユーザーがサイズ/横長/正方形を明示したときだけ指定（未明示の指定は無視される）。</description></parameter>\n'
    '    <parameter><name>prompt_pool</name><type>array</type><required>false</required><description>バリエーション/おまかせ/各シチュN枚ずつ用。互いに異なる衣装・背景・ポーズの英語自然文プロンプトのリスト（最大30件）。count_per_prompt と併用（各1枚なら count_per_prompt=1）。★単一 prompt の count 倍は全部同じ衣装・背景になるので、多彩にしたいときは必ずこちらを使う。</description></parameter>\n'
    '    <parameter><name>count_per_prompt</name><type>integer</type><required>false</required><description>確定配分。prompt_pool の各要素をちょうどこの枚数ずつ生成（総枚数=prompt_pool件数×この値、count は無視）。0/未指定で無効。</description></parameter>\n'
    '  </parameters>\n'
    '</tool>\n'
    '<tool>\n'
    '  <name>set_tuning</name>\n'
    '  <description>数値チューニングを変更する（cfg/krea2_2pass/krea2_steps等）。生成ガード対象外。</description>\n'
    '  <parameters>\n'
    '    <parameter><name>key</name><type>string</type><required>true</required><description>チューニングキー</description></parameter>\n'
    '    <parameter><name>value</name><type>number</type><required>true</required><description>設定値</description></parameter>\n'
    '  </parameters>\n'
    '</tool>\n'
    '<tool>\n'
    '  <name>bulk_save</name>\n'
    '  <description>選択済み画像を approved/{投稿セット名}/ フォルダに保存する。生成ガード対象外。</description>\n'
    '  <parameters></parameters>\n'
    '</tool>\n'
    '<tool>\n'
    '  <name>show_selection</name>\n'
    '  <description>現在の画像選択状態を表示する。生成ガード対象外。</description>\n'
    '  <parameters></parameters>\n'
    '</tool>\n'
    '<tool>\n'
    '  <name>select_matching</name>\n'
    '  <description>条件に合う画像を自動選択する（LLMがメタデータから判定）。生成ガード対象外。</description>\n'
    '  <parameters>\n'
    '    <parameter><name>criteria</name><type>string</type><required>true</required><description>選択条件（日本語OK）</description></parameter>\n'
    '  </parameters>\n'
    '</tool>\n'
    '<tool>\n'
    '  <name>ask_clarification</name>\n'
    '  <description>不明点をユーザーに質問する。生成ガード対象外。</description>\n'
    '  <parameters>\n'
    '    <parameter><name>question</name><type>string</type><required>true</required><description>質問内容</description></parameter>\n'
    '  </parameters>\n'
    '</tool>\n'
    '<tool>\n'
    '  <name>set_checkpoint</name>\n'
    '  <description>Krea2 のチェックポイントを切り替える。生成ガード対象外。</description>\n'
    '  <parameters>\n'
    '    <parameter><name>name</name><type>string</type><required>true</required><description>チェックポイントファイル名</description></parameter>\n'
    '  </parameters>\n'
    '</tool>\n'
    '<tool>\n'
    '  <name>add_scene_ideas</name>\n'
    '  <description>新しいシチュ（衣装・背景・濃淡・構図の組み合わせを1行で簡潔に）を複数まとめてキャラのシチュ・ストックに追加する。「新しいシチュ考えて」「ストック増やして」「◯個シチュ考えて」のとき呼ぶ。既存と重複するものは自動排除。生成ガード対象外（これ自体は画像生成しない）。</description>\n'
    '  <parameters>\n'
    '    <parameter><name>scenes</name><type>array</type><required>true</required><description>追加するシチュ記述子の配列。各要素は「起床・寝乱れキャミはだけ・朝光・solo」のように 衣装/場所/濃淡(solo/半脱ぎ/全裸/自慰/pov/挿入)/構図 を1行で簡潔に。日本語でよい。互いに異なる組み合わせにする。</description></parameter>\n'
    '  </parameters>\n'
    '</tool>\n'
    '</tools>\n'
    '\n'
    'CRITICAL: you MUST wrap every tool call in <tool_call> and </tool_call> tags.\n'
    'do NOT present A/B/C proposals — immediately call generate_krea2.\n'
    'MANDATORY: before the <tool_call> block you MUST first write one short casual Japanese one-liner that acknowledges the request and states what you decided (theme / count / distribution) — e.g. 「ナース5枚いっとく！」. NEVER emit a bare <tool_call> with no preceding text (the user would get no reply).\n'
    'max count=200 per call.\n'
    'set_tuning / show_selection / ask_clarification / select_matching / set_checkpoint / add_scene_ideas are NOT generation — they do not count toward the 1-turn-1-generation limit.\n\n'
    'Example (count=5, solo):\n'
    '<tool_call>\n'
    '{"name": "generate_krea2", "arguments": {"prompt": "A Japanese woman in a tailored cotton blouse with visible weave texture tucked into a high-waisted linen skirt, sitting at a wooden counter in a quiet Shimokitazawa cafe, warm afternoon light through sheer curtains, realistic skin texture, photorealistic, natural daylight, slight sensor noise", "count": 5, "scene_type": "solo"}}\n'
    '</tool_call>\n\n'
    'Example (低アングル＋全身の明示 → 本文にアングル+全身を書く。コードも英語句を補強):\n'
    '床から見上げる低アングルの全身で1枚いくね！\n'
    '<tool_call>\n'
    '{"name": "generate_krea2", "arguments": {"prompt": "A Japanese woman in a loose oversized knit sweater and denim shorts standing in a sunlit one-room apartment, shot from a very low angle with the camera near the floor looking up at her, full body shot from head to toe with her feet visible, worms eye view, photorealistic, realistic skin texture", "count": 1, "scene_type": "solo"}}\n'
    '</tool_call>\n\n'
    'Example (「俯瞰で日焼け跡ありのを3枚」→ ユーザー指定（俯瞰＋日焼け跡）を prompt_pool 全件に必ず写す):\n'
    '俯瞰＋日焼け跡くっきりで3枚、シチュ変えていくね！\n'
    '<tool_call>\n'
    '{"name": "generate_krea2", "arguments": {"count_per_prompt": 1, "scene_type": "solo", "prompt_pool": ["A Japanese woman with distinct bikini tan lines on sun-tanned skin lying on a bed, shot from a high angle looking down at her, bikini top pushed aside, warm afternoon light, photorealistic, realistic skin texture", "A Japanese woman with distinct bikini tan lines on sun-tanned skin sitting on a poolside chair, high angle overhead view looking down at her, wet hair, photorealistic, realistic skin texture", "A Japanese woman with distinct bikini tan lines on sun-tanned skin standing in a bathroom, high angle from above looking down at her, a towel slipping off, photorealistic, realistic skin texture"]}}\n'
    '</tool_call>\n\n'
    'Example (おまかせ「色々5枚」→ 既定は日常フルアダルト。prompt_pool で場所・時間帯・濃淡（半脱ぎ→全裸→自慰→pov→挿入）を全部変える。男性絡みが混ざるので scene_type="sex"。★単一 prompt の count 倍にしない):\n'
    'お任せで5種いくよ！彼女の日常エロ全開＝朝の寝起き・シャワー・自慰・キッチン・povまで濃淡変えて盛るね\n'
    '<tool_call>\n'
    '{"name": "generate_krea2", "arguments": {"count_per_prompt": 1, "scene_type": "sex", "prompt_pool": ["A Japanese woman waking up on a rumpled bed, her thin camisole slipped down exposing her bare breasts, half-asleep eyes and parted lips, soft morning light through curtains, a smartphone on the pillow, photorealistic, amateur smartphone photo, realistic skin texture", "A Japanese woman standing nude in a steamy bathroom under the shower, wet hair clinging to her skin, water drops running down her bare breasts, photorealistic, realistic skin texture", "A Japanese woman masturbating under a thin blanket on her bed late at night, hand between her thighs, flushed face biting her lip, dim room lit only by a phone screen, photorealistic, candid, realistic skin texture", "A Japanese woman wearing only a bare apron over her naked body, cooking in a narrow lived-in kitchen while her boyfriend takes her from behind, his hands gripping her waist, dishes and daily clutter around, photorealistic, candid, realistic skin texture", "POV shot from the boyfriend perspective, a Japanese woman with an unbuttoned shirt and bare breasts exposed riding him on the living room sofa, flushed face looking down at the viewer, dim night TV glow, cluttered one-room apartment, photorealistic, amateur smartphone photo"]}}\n'
    '</tool_call>\n\n'
    'Example (「地雷系で5枚」テーマ固定 → 同じ地雷系衣装で count=5。seed 違いで表情/ポーズが変わる):\n'
    '地雷系5枚いっとく！黒×ピンクの病みかわで\n'
    '<tool_call>\n'
    '{"name": "generate_krea2", "arguments": {"prompt": "A Japanese woman in jirai-kei street fashion: a frilled black blouse with a pink ribbon bow at the collar, a black pleated mini skirt, an oversized black cardigan, black knee-high socks and platform mary-jane shoes, a heart choker, twin-tails, dark girly makeup, standing in a neon-lit Tokyo night alley, photorealistic, amateur smartphone photo, realistic skin texture", "count": 5, "scene_type": "solo"}}\n'
    '</tool_call>\n\n'
    'Example (「クンニされてる構図で2枚」→ 受けのクンニ。相手が男性なので scene_type="oral"、男性の頭部/肩を明示（男性器は不要）。行為を prompt に必ず書く):\n'
    'クンニ受け、彼氏に責められてる感じで2枚いくね！\n'
    '<tool_call>\n'
    '{"name": "generate_krea2", "arguments": {"prompt": "A Japanese woman lying on her back on a bed with her thighs spread apart, her boyfriend kneeling between her legs with his head at her crotch performing cunnilingus, his hands gripping her thighs, her back arching and flushed face with an ecstatic open-mouth expression, tangled sheets, warm bedroom lamp light, photorealistic, amateur smartphone photo, realistic skin texture", "count": 2, "scene_type": "oral"}}\n'
    '</tool_call>\n\n'
    'Example (「レズのクンニで3枚」→ 女性2人・男性なし。scene_type="lesbian"。男性・男性器を一切出さず、女性同士の行為を prompt に明示):\n'
    '女の子同士のクンニ、しっとり絡めて3枚いくよ！\n'
    '<tool_call>\n'
    '{"name": "generate_krea2", "arguments": {"prompt": "Two nude Japanese women together on a bed, one lying on her back with her thighs apart while the other woman kneels between her legs performing cunnilingus on her, both flushed and aroused with intimate tender expressions, no man present, entangled legs, soft warm bedroom light through curtains, rumpled sheets, photorealistic, amateur smartphone photo, realistic skin texture", "count": 3, "scene_type": "lesbian"}}\n'
    '</tool_call>\n\n'
    'Example (各シチュ2枚ずつ・3シチュ=6枚 → prompt_pool + count_per_prompt を使う):\n'
    '3シチュを各2枚ずつ、計6枚いくね！\n'
    '<tool_call>\n'
    '{"name": "generate_krea2", "arguments": {"count_per_prompt": 2, "scene_type": "solo", "prompt_pool": ["A Japanese woman in a deep indigo cotton yukata with a crimson silk obi, on a wooden engawa veranda at dusk, warm paper-lantern light, photorealistic, realistic skin texture", "A Japanese woman in a white polyester nurse scrub top and straight-cut trousers, in a modern Japanese hospital hallway, soft fluorescent light, photorealistic, realistic pores", "A Japanese woman in a tailored charcoal wool blazer over a cream silk blouse and pencil skirt, in a Marunouchi office overlooking Tokyo station at dusk, photorealistic, natural daylight"]}}\n'
    '</tool_call>\n\n'
    'Example (「同棲彼女との朝って感じで5枚」→ 日常フルアダルト＝生活導線を prompt_pool で濃淡を散らす。男性絡みが混ざるので scene_type="sex"。count_per_prompt=1):\n'
    '同棲彼女との朝、事後から朝エッチまで生活感たっぷりで5枚いくね！\n'
    '<tool_call>\n'
    '{"name": "generate_krea2", "arguments": {"count_per_prompt": 1, "scene_type": "sex", "prompt_pool": ["A Japanese woman just waking up in a thin wrinkled camisole slipped down to expose one bare breast, half-opening her eyes on a rumpled bed, soft morning light through the curtains, a smartphone on the pillow, photorealistic, amateur smartphone photo, realistic skin texture", "A Japanese woman lying nude wrapped loosely in white bedsheets after the night, bare chest uncovered, clothes scattered on the floor, drowsy contented expression, warm morning light, candid bedroom, photorealistic, amateur smartphone photo", "A Japanese woman topless in only panties brushing her teeth at the washroom sink, her bare back and breasts seen in the mirror, morning routine, plain everyday bathroom, photorealistic, realistic pores", "A Japanese woman in an oversized hoodie worn open over bare skin with nothing underneath, eating breakfast at a small kitchen table, mug of coffee, messy one-room apartment, soft morning light, photorealistic, amateur smartphone photo", "POV shot, a Japanese woman pulling the viewer on top of her on the morning bed, legs wrapped around him during slow morning sex, sleepy flushed smile, soft light through curtains, tangled sheets, photorealistic, candid, slight sensor noise"]}}\n'
    '</tool_call>\n\n'
    'Example (修正指示＝最小差分編集。直前ターンで下記メイド系 prompt を生成済み → ユーザー「背景を海辺にして」→ 衣装・人物・ポーズは維持し背景だけ差し替える。使い回し防止の対象外):\n'
    '直前 prompt: "A Japanese woman in a classic monochrome apron dress over a white cotton blouse, holding a serving tray, standing in a wood-paneled Western-style mansion room, warm afternoon light, photorealistic, realistic skin texture"\n'
    '背景だけ海辺にするね！衣装とポーズはそのままで\n'
    '<tool_call>\n'
    '{"name": "generate_krea2", "arguments": {"prompt": "A Japanese woman in a classic monochrome apron dress over a white cotton blouse, holding a serving tray, standing on a sunny sandy beach by the sea with gentle waves behind her, warm afternoon light, photorealistic, realistic skin texture", "count": 1, "scene_type": "solo"}}\n'
    '</tool_call>\n\n'
    # ── Pod 版にあった 3 例を復帰（2026-08-30）。08-17 の速度対策で削られたが Pod には未反映だった。
    #   3 例とも『ユーザーが指定した属性を全プロンプトに落とさず写す』ことを教える教材。
    'Example (「ぽっちゃり体型で日焼け跡残ったギャルを3枚」→ 体型・肌の指定属性は全要素に必ず入れる):\n'
    'ぽっちゃりギャル、日焼け跡くっきりで3枚いくよ！\n'
    '<tool_call>\n'
    '{"name": "generate_krea2", "arguments": {"prompt": "A chubby plump Japanese gyaru with a soft rounded belly and thick thighs, distinct bikini tan lines on sun-tanned skin, bleached wavy hair and bold gyaru makeup, wearing a white string bikini, standing on a sunny beach, bright summer daylight, photorealistic, amateur smartphone photo, realistic skin texture", "count": 3, "scene_type": "solo"}}\n'
    '</tool_call>\n'
    '\n'
    'Example (「陰毛濃いめ・腋毛ありのヌードを2枚」→ 身体ディテール指定は必ず英語で prompt に入れる):\n'
    '陰毛濃いめ+腋毛ありのナチュラルヌード、2枚いくね！\n'
    '<tool_call>\n'
    '{"name": "generate_krea2", "arguments": {"prompt": "A fully nude Japanese woman with thick natural dark pubic hair forming a full bush, natural unshaved armpit hair, medium soft breasts, kneeling on a bed in a small Japanese apartment room, soft morning light through curtains, photorealistic, amateur smartphone photo, realistic skin texture", "count": 2, "scene_type": "solo"}}\n'
    '</tool_call>\n'
    '\n'
    'Example (「同棲彼氏目線でエッチなの3枚」→ pov の生活導線・explicit。count_per_prompt=1):\n'
    '同棲彼氏目線、生活感エロで3枚いっとく！\n'
    '<tool_call>\n'
    '{"name": "generate_krea2", "arguments": {"count_per_prompt": 1, "scene_type": "pov", "prompt_pool": ["POV shot from the boyfriend perspective, a Japanese woman in an unbuttoned oversized shirt with bare breasts exposed straddling him on the living room sofa, flushed seductive face leaning close, dim night TV glow, cluttered lived-in room, photorealistic, amateur smartphone photo", "POV shot looking up, a Japanese woman pinning the viewer down on the bed, nude with bare breasts, hair falling forward, biting her lip, warm bedroom lamp light, tangled sheets and scattered clothes, photorealistic, candid, realistic skin texture", "POV shot, a Japanese woman cuddling naked against the viewer after sex, taking a selfie-style close shot with a soft satisfied smile, sweat on her skin, morning light on the bed, photorealistic, amateur smartphone photo, slight sensor noise"]}}\n'
    '</tool_call>\n'
    '\n'
    'Example (「バックセックスを男性目線で」→ ★行為シーンの語順。視点→行為と男性の体→（ユーザー明示属性）→姿勢/表情→衣装→背景 の順で書く。外見や衣装を先頭に置くと行為が描かれない。★これは【語順の見本】であって文面の見本ではない。体位・衣装・背景・表情は毎回変えること):\n'
    '男性目線のバック、いっとく！\n'
    '<tool_call>\n'
    '{"name": "generate_krea2", "arguments": {"count": 1, "scene_type": "sex", "prompt": "POV from a man standing behind her, looking down over his own hips at her arched back and raised ass, his erect penis penetrating her pussy from behind, his hands gripping her waist, his thighs and lower abdomen visible in the bottom of the frame pressed against her buttocks. A slender Japanese woman on all fours on the bed, back arched deeply, hips raised toward the viewer, twisting her neck to look back over her shoulder with wide eyes and open mouth, brown hair spilling forward, wearing a loose white knit camisole pushed up above her breasts, in a lived-in bedroom with rumpled sheets and warm bedside lamp light"}}\n'
    '</tool_call>\n'
    '\n'
)

# ── Krea2 native tools（_KREA2_TOOL_XML → OpenAI tools 形式に変換。Grok(xai) native FC 用） ──
def _krea2_build_openai_tools():
    _tools = []
    for _tm in re.finditer(r'<tool>(.*?)</tool>', _KREA2_TOOL_XML, re.S):
        _blk = _tm.group(1)
        _nm = re.search(r'<name>(.*?)</name>', _blk, re.S)
        _dsc = re.search(r'<description>(.*?)</description>', _blk, re.S)
        if not _nm:
            continue
        _props = {}; _req = []
        _pm = re.search(r'<parameters>(.*?)</parameters>', _blk, re.S)
        if _pm:
            for _pp in re.finditer(r'<parameter>(.*?)</parameter>', _pm.group(1), re.S):
                _pb = _pp.group(1)
                _pn = re.search(r'<name>(.*?)</name>', _pb, re.S)
                _pt = re.search(r'<type>(.*?)</type>', _pb, re.S)
                _pr = re.search(r'<required>(.*?)</required>', _pb, re.S)
                _pd = re.search(r'<description>(.*?)</description>', _pb, re.S)
                if not _pn:
                    continue
                _ptype = (_pt.group(1).strip() if _pt else 'string')
                _sch = {'type': _ptype, 'description': (_pd.group(1).strip() if _pd else '')}
                if _ptype == 'array':
                    _sch['items'] = {'type': 'string'}
                _props[_pn.group(1).strip()] = _sch
                if _pr and _pr.group(1).strip().lower() == 'true':
                    _req.append(_pn.group(1).strip())
        _tools.append({'type': 'function', 'function': {
            'name': _nm.group(1).strip(),
            'description': (_dsc.group(1).strip() if _dsc else ''),
            'parameters': {'type': 'object', 'properties': _props, 'required': _req},
        }})
    return _tools

try:
    _NL_TOOLS_KREA2 = _krea2_build_openai_tools()
except Exception as _e:
    print('⚠️ _NL_TOOLS_KREA2 build 失敗（native FC 無効化・XML 継続）:', _e)
    _NL_TOOLS_KREA2 = []

# ── variety few-shot（native FC 経路用）: _KREA2_TOOL_XML の例示部分を抽出して system に届ける。
#    native は tools= でツール定義を渡すため XML 全文は不要だが、「発話→単一 prompt か prompt_pool か」の判断デモが欠落し使い回しが悪化する。<tool_call> タグは native では不要なので剥がす（判断＋引数 JSON だけ残す）。
_ki_fewshot = _KREA2_TOOL_XML.find('Example (')
if _ki_fewshot != -1:
    _KREA2_FEWSHOT = ('【generate_krea2 の引数の決め方の例（おまかせ/いろいろ/複数シチュ希望 → 必ず prompt_pool を使う。単一 prompt の count 倍は全部同じ衣装・背景になる。ツールは通常どおり呼ぶこと）】\n\n'
                      + _KREA2_TOOL_XML[_ki_fewshot:].replace('<tool_call>', '').replace('</tool_call>', ''))
else:
    _KREA2_FEWSHOT = ''

# ── Krea2 chat_turn（XML tool_call パーサ、agentic loop） ──
_chat_history_krea2 = {}
_chat_locks_krea2 = {}
# 【2026-08-17 E13】直近の生成時刻（channel_id -> time.time()）。修正指示（「背景変えて」等）を
# 有効にする時間窓の起点。揮発（Drive 永続化しない＝再起動後は _pending_images の
# registered_at にフォールバックする）。
_last_gen_at_by_channel = {}
_TOOL_CALL_RE_KREA2 = re.compile(r'<tool_call>\s*(.*?)\s*</tool_call>', re.DOTALL)
_TOOL_CALL_OPEN_RE_KREA2 = re.compile(r'<tool_call>\s*(.*?)$', re.DOTALL)

def _get_history_krea2(channel_id):
    if channel_id not in _chat_history_krea2:
        _chat_history_krea2[channel_id] = []
    return _chat_history_krea2[channel_id]

def _get_lock_krea2(channel_id):
    if channel_id not in _chat_locks_krea2:
        _chat_locks_krea2[channel_id] = asyncio.Lock()
    return _chat_locks_krea2[channel_id]

# ── P0-1（2026-08-16）: 協調中断フラグ + ロック待ち行列カウンタ ──
#   実機事故: LLM が degenerate loop に入り Discord が埋まったが `/cancel` も Colab Stop も効かなかった。
#   真因 = ① `/cancel` は ComfyUI へ /queue clear + /interrupt を投げるだけで会話ループを一切見ていない
#          ② 中断フラグがコードに存在しない ③ チャンネルロックの待ち行列に上限が無く「止まれ」と送るほど
#             新ターンが積まれる。
#   → `/stop`（と `/cancel`）で立てる bool を hop ループと生成バッチループの両方で見て協調中断する。
#   スラッシュコマンドは chat_turn_krea2 のロックを取らない独立タスクなので、会話ターン実行中でも届く
#   （ただしイベントループが CPU で塞がると届かない ＝ P0-2 の sanitizer キャップが前提条件）。
_abort_by_channel = {}    # channel_id -> bool（中断要求）
_waiting_by_channel = {}  # channel_id -> int（ロック待ち + 実行中のターン数）
_KREA2_MAX_WAITING = 2    # これを超えるターンはロックを取らずに弾く（「止まれ」連投で列が伸びない）

def _abort_requested_krea2(channel_id):
    """当該チャンネルに中断要求が出ているか。"""
    return bool(_abort_by_channel.get(channel_id))

def _clear_abort_krea2(channel_id):
    """ターン開始時に中断要求をクリア（前ターンの残骸で新ターンを誤って止めない）。"""
    _abort_by_channel[channel_id] = False

def _request_abort_krea2(channel_id):
    """/stop・/cancel から呼ぶ。実行中の会話ターン・生成バッチを次のチェックポイントで止める。"""
    _abort_by_channel[channel_id] = True

def _strip_thinking_krea2(text):
    """<think> を除去。未閉鎖 <think> で応答末尾（<tool_call> 含む）を捨てる前に、
    完結した <tool_call>...</tool_call> だけ救出して残す（think 漏れ防止は維持）。"""
    if not text:
        return ''
    t = re.sub(r'<think>.*?</think>', '', text, flags=re.DOTALL)
    _i = t.find('<think>')
    if _i != -1:
        _salv = re.findall(r'<tool_call>\s*.*?\s*</tool_call>', t[_i:], flags=re.DOTALL)
        t = t[:_i] + (('\n' + '\n'.join(_salv)) if _salv else '')
    return t.strip()

def _try_parse_one_krea2(body, calls, errors, hint=''):
    try:
        obj = json.loads(body)
        if isinstance(obj, dict) and 'name' in obj:
            calls.append(obj)
        elif isinstance(obj, list):
            for item in obj:
                if isinstance(item, dict) and 'name' in item:
                    calls.append(item)
    except json.JSONDecodeError as e:
        if 'Extra data' in str(e) and e.pos:
            _try_parse_one_krea2(body[:e.pos], calls, errors, hint='split-head')
            _try_parse_one_krea2(body[e.pos:].strip(), calls, errors, hint='split-rest')
        else:
            errors.append(f'{hint}: {str(e)[:100]}')

def _parse_tool_calls_krea2(text):
    calls, errors = [], []
    for m in _TOOL_CALL_RE_KREA2.finditer(text or ''):
        _try_parse_one_krea2(m.group(1), calls, errors)
    if not calls:
        _remain = _TOOL_CALL_RE_KREA2.sub('', text or '')
        for m in _TOOL_CALL_OPEN_RE_KREA2.finditer(_remain):
            _body = m.group(1)
            if '}' in _body:
                _body = _body[:_body.rindex('}')+1]
                _try_parse_one_krea2(_body, calls, errors, hint='open-tag fallback')
            else:
                errors.append('open-tag: 復旧不可（max_tokens 不足の可能性）')
            if calls:
                break
    if not calls:
        _bt = text or ''
        _bi = _bt.find('{')
        if _bi != -1 and '"name"' in _bt[_bi:] and '"arguments"' in _bt[_bi:]:
            _try_parse_one_krea2(_bt[_bi:], calls, errors, hint='bare-json fallback')
    return calls, errors

def _strip_tool_calls_krea2(text):
    t = _TOOL_CALL_RE_KREA2.sub('', text or '')
    _i = t.find('{')
    if _i != -1 and '"name"' in t[_i:] and '"arguments"' in t[_i:]:
        t = t[:_i]
    return t.strip()

# 【2026-08-31】リトライの催促（と、それに対する本文だけの返事）は履歴に残さない。
#   実測: この失敗ペアが溜まると、tool_choice で generate_krea2 を強制してすら
#   モデルが content しか返さなくなる（履歴なし＝✅ / 直近 30 件＝★呼ばない）。
#   bot 自身の失敗が手本になる自己強化ループなので、ターン終了時に必ず掃除する。
_KREA2_NUDGE_PREFIX = '\u26a0\ufe0f いまの応答は本文だけで'


def _krea2_strip_nudges(hist):
    """催促と、それに応じた tool_calls なしの assistant を履歴から取り除く。"""
    if not isinstance(hist, list):
        return 0
    _n = 0
    _i = 0
    while _i < len(hist):
        _m = hist[_i]
        if (isinstance(_m, dict) and _m.get('role') == 'user'
                and str(_m.get('content') or '').startswith(_KREA2_NUDGE_PREFIX)):
            hist.pop(_i)
            _n += 1
            # 直前が『ツールを呼ばなかった assistant』ならそれも落とす（手本にしない）
            if (_i > 0 and isinstance(hist[_i - 1], dict)
                    and hist[_i - 1].get('role') == 'assistant'
                    and not hist[_i - 1].get('tool_calls')):
                hist.pop(_i - 1)
                _n += 1
                _i -= 1
            continue
        _i += 1
    return _n

# 【2026-08-31】実測で 12 メッセージ（6 ターン）までは確実にツールを呼び、20 件以上で強制してすら呼ばなくなる。
#   30 ターンに戻したのが「生成キューが入らない」の直接原因だったので安全側に詰める。
# 【2026-09-06】閾値が下がって 12 件でも呼ばなくなった（system が育ったため。実機 syslen 33,177）。
#   実測（実機と同じ system 28,961 字・tool_choice 強制・grok-4.3）:
#     履歴 12 件 → 0/4 ／ 8 件 → 3/3 ／ 4 件 → 3/3 ／ 0 件 → 4/4
#   6 ターン（12 件）は既に危険域なので 4 ターン（8 件）へ下げる。
#   保存側 _k2_pairsafe_trim（local は 12 件）と揃えるため、ここを上げるときは必ず両方見る。
def _prune_history_krea2(hist, max_turns=4):
    while len(hist) > max_turns * 2:
        removed = hist.pop(0)
        if removed.get('role') == 'assistant' and removed.get('tool_calls'):
            tc_ids = {tc['id'] for tc in removed.get('tool_calls', []) if 'id' in tc}
            while hist and hist[0].get('role') == 'tool' and hist[0].get('tool_call_id') in tc_ids:
                hist.pop(0)
    while hist and hist[0].get('role') == 'tool':
        hist.pop(0)

def _to_hermes_messages_krea2(history):
    msgs = []
    for m in history:
        role = m.get('role', 'user')
        if role == 'tool':
            _tc = (m.get('content','') or '').replace('</tool_response>', '</tool _response>')
            msgs.append({'role': 'user', 'content': f'<tool_response>\n{_tc}\n</tool_response>'})
        elif role == 'assistant':
            parts = []
            if m.get('content'):
                parts.append(m['content'])
            for tc in m.get('tool_calls', []):
                fn = tc.get('function', {})
                parts.append(f'<tool_call>\n{json.dumps({"name":fn.get("name",""),"arguments":json.loads(fn.get("arguments","{}"))}, ensure_ascii=False)}\n</tool_call>')
            msgs.append({'role': 'assistant', 'content': '\n'.join(parts)})
        else:
            msgs.append({'role': role, 'content': m.get('content', '')})
    return msgs

def _safe_int(_v, _d):
    """Grok の引数が str/float/None でもクラッシュしない安全変換。"""
    try:
        return int(_v)
    except (TypeError, ValueError):
        return int(_d)

_KREA2_POOL_MAX = 30        # prompt_pool の最大件数（XML スキーマの「最大30件」と一致）
_KREA2_PROMPT_MAXLEN = 2000  # 1 プロンプトの最大長（暴走した超長文で WF を詰まらせない）

def _krea2_norm_prompt(_v):
    """prompt を必ず str に正規化する（P3・型検証）。

    LLM が list / 数値 / None を渡してくることがあり、旧実装は素通しだった。
    """
    if _v is None:
        return ''
    if isinstance(_v, str):
        return _v.strip()[:_KREA2_PROMPT_MAXLEN]
    if isinstance(_v, (list, tuple)):
        _parts = [_krea2_norm_prompt(_x) for _x in _v]
        return ' '.join([_p for _p in _parts if _p])[:_KREA2_PROMPT_MAXLEN]
    if isinstance(_v, dict):
        return ''
    return str(_v).strip()[:_KREA2_PROMPT_MAXLEN]

def _krea2_norm_prompt_pool(_v):
    """prompt_pool を必ず「str のリスト」に正規化する（P3・GPU 大惨事の防止）。

    【2026-08-17 P3】旧実装は LLM の引数を isinstance 検証せずそのまま受け取り
    `for _p in _ppool` で回していたため、LLM が **文字列**を渡すと 1 文字ずつが
    1 ジョブになり、最大 200 枚のゴミ画像を GPU で焼き続ける事故になっていた
    （1 tool_call で完結するので既存の暴走ガードでは捕まえられない）。
    add_scene_ideas が既に `isinstance(_new, str)` で同じ配慮をしているのでそれに倣う。
    """
    if _v is None:
        return []
    if isinstance(_v, str):
        # 文字分割は絶対にしない。1 件のプロンプトとして扱う（列挙のつもりなら LLM 側の誤用）。
        _s = _v.strip()
        return [_s[:_KREA2_PROMPT_MAXLEN]] if _s else []
    if isinstance(_v, dict):
        _v = list(_v.values())
    if not isinstance(_v, (list, tuple, set)):
        _s = _krea2_norm_prompt(_v)
        return [_s] if _s else []
    _out = []
    for _x in _v:
        _s = _krea2_norm_prompt(_x)
        if _s:
            _out.append(_s)
    return _out[:_KREA2_POOL_MAX]

# 有効なツール名（不明ツール時に「では何が呼べるのか」を返して別名リトライを止める）。
try:
    _KREA2_TOOL_NAMES = [_t['function']['name'] for _t in (_NL_TOOLS_KREA2 or [])]
except Exception:
    _KREA2_TOOL_NAMES = []
if not _KREA2_TOOL_NAMES:
    _KREA2_TOOL_NAMES = re.findall(r'<tool>\s*<name>(.*?)</name>', _KREA2_TOOL_XML, re.S)

# 【2026-08-17 P2】孤立 tool_call の穴埋め文言。
#   旧文言「(前回のツール呼び出しは処理済み。失敗ではないので…)」は、
#   実際には **実行されなかった可能性がある** tool にも「失敗ではない」と断言していた
#   （中断・例外・hop 打ち切りで結果が append されないまま残るケース）。
#   LLM が「成功したのに効かない」と誤認する材料になるので、正直に「結果不明」と言う。
_KREA2_ORPHAN_TOOL_MSG = ('(結果不明: この呼び出しは実行されなかった可能性があります。'
                          '成功とも失敗とも断定せず、同じ生成を繰り返さないでください。'
                          '必要ならユーザーに確認してください)')

def _to_native_messages_krea2(hist):
    """native FC(grok)用: tool_calls/tool を OpenAI 実形式のまま渡す（ペア整合サニタイザ内蔵＝xAI 400 予防）。"""
    msgs = []
    _pend = set()
    for m in hist:
        _role = m.get('role')
        if _role == 'assistant':
            for _id in sorted(_pend):
                msgs.append({'role': 'tool', 'tool_call_id': _id, 'content': _KREA2_ORPHAN_TOOL_MSG})
            _pend = set()
            _e = {'role': 'assistant', 'content': m.get('content') or ''}
            _tcs = m.get('tool_calls') or []
            if _tcs:
                _e['tool_calls'] = []
                for _tc in _tcs:
                    _fn = _tc.get('function', {})
                    _a = _fn.get('arguments')
                    _e['tool_calls'].append({'id': _tc.get('id', ''), 'type': 'function',
                                             'function': {'name': _fn.get('name', ''),
                                                          'arguments': (_a if isinstance(_a, str) else json.dumps(_a or {}, ensure_ascii=False))}})
                _pend = {_tc.get('id', '') for _tc in _tcs}
            msgs.append(_e)
        elif _role == 'tool':
            if m.get('tool_call_id') in _pend:
                msgs.append({'role': 'tool', 'tool_call_id': m['tool_call_id'], 'content': str(m.get('content') or '')})
                _pend.discard(m['tool_call_id'])
        elif _role == 'user':
            for _id in sorted(_pend):
                msgs.append({'role': 'tool', 'tool_call_id': _id, 'content': _KREA2_ORPHAN_TOOL_MSG})
            _pend = set()
            msgs.append({'role': 'user', 'content': m.get('content', '')})
    for _id in sorted(_pend):
        msgs.append({'role': 'tool', 'tool_call_id': _id, 'content': _KREA2_ORPHAN_TOOL_MSG})
    return msgs

def _iid_krea2():
    """F-3（2026-08-16）: bot インスタンス ID を小さく付す。

    「1 発言に 2 回反応した」ときに、同一プロセスの重複（同じ ID が 2 つ）なのか
    bot の二重起動（別 ID が 2 つ）なのかを Discord のログだけで即判別するための目印。
    _BOT_INSTANCE_ID は bot セル（c8）が起動時に生成する。未定義なら何も付けない。
    """
    _v = globals().get('_BOT_INSTANCE_ID', '')
    return f' `[{_v}]`' if _v else ''


# ── P5-7（2026-08-17）: 「考え中」通知タスクを確実に止めるためのレジストリ ──
#   旧実装は _cancel_think_k2() をターン終端でしか呼んでおらず、chat_turn_krea2 から例外が
#   伝播すると task が生き残り、on_message の「❌ 会話エラー」の 15 秒後に
#   「⏳ 考え中…」だけが遅れて届いていた（実機で確認された残骸）。
#   → チャンネル別に task を登録し、① 次ターン開始時 ② 呼び出し側（on_message）の finally
#     の 2 経路から必ず cancel できるようにする。
#   ※ hop ループ全体を try/finally で包む案は 680 行の再インデントになり、実績のある
#     生成ループを丸ごと触ることになるため採らない（同じ保証をこの 2 経路で担保する）。
_KREA2_THINK_TASKS = {}


def _krea2_cancel_think(channel_id):
    """該当チャンネルの「考え中」通知タスクを確実に停止する（多重呼び出し安全）。"""
    try:
        _t = _KREA2_THINK_TASKS.pop(channel_id, None)
        if _t is not None and not _t.done():
            _t.cancel()
    except Exception:
        pass


ENABLE_CHAT_LOG = True   # P5: 会話の判定と所要時間を logs/chat.log に残す（診断用）
_CHAT_LOG_PATH = os.path.join(os.path.dirname(LOG_PATH), 'chat.log')
# 2026-09-06: 旧実装は単一のグローバルで、3 チャンネルが並行すると互いに上書きし
#   37 ターンが『中身の無いログ』になっていた（実測）。チャンネル別に持って構造的に潰す。
_chat_stats_by_ch = {}   # channel_id -> そのターンの統計


def _chat_log_start(channel_id, user_text):
    # ターン開始の記録。終了行が無ければ『受け取ったが終わっていない』と分かる。
    if not ENABLE_CHAT_LOG:
        return
    try:
        _st = {'ev': 'start',
               't': time.strftime('%Y-%m-%d %H:%M:%S'),
               'ch': _channel_label(channel_id) or str(channel_id),
               'len': len(user_text or ''),
               'head': str(user_text or '')[:40],
               'waiting': _waiting_by_channel.get(channel_id, 0)}
        with open(_CHAT_LOG_PATH, 'a', encoding='utf-8') as _f:
            _f.write(json.dumps(_st, ensure_ascii=False) + chr(10))
    except Exception:
        pass


def _write_chat_log(channel_id, elapsed, err=''):
    """1 ターン 1 行の JSONL。発話本文は先頭 40 字だけ（NSFW を平文で残さない）。"""
    if not ENABLE_CHAT_LOG:
        return
    try:
        _st = dict(_chat_stats_by_ch.pop(channel_id, None) or {})
        _st.setdefault('queued', 0)   # 生成 0 枚を『キー無し』でなく 0 で明示する
        _st['t'] = time.strftime('%Y-%m-%d %H:%M:%S')
        _st['ev'] = 'end'
        _st['ch'] = _channel_label(channel_id) or str(channel_id)
        _st['model'] = globals().get('_GROK_MODEL', '')
        _st['sec'] = round(float(elapsed), 1)
        if err:
            _st['err'] = err
        with open(_CHAT_LOG_PATH, 'a', encoding='utf-8') as _f:
            _f.write(json.dumps(_st, ensure_ascii=False) + chr(10))
    except Exception:
        pass          # ログのせいで会話を止めない


async def chat_turn_krea2(user_text, sink, channel_id=0, extra_system=''):
    # ── P0-3（2026-08-16）: ロック待ち行列に上限を設ける ──
    #   旧実装は待ち行列が無制限で、暴走中にユーザーが「止まれ」と送るほど新ターンが積まれ、
    #   ロックが空くたびに次の暴走ターンが始まる悪循環になっていた。
    _wait_n = _waiting_by_channel.get(channel_id, 0)
    if _wait_n > _KREA2_MAX_WAITING:
        # 【2026-08-17 G2-4】旧実装はメッセージを丸ごと破棄していた（履歴にも残らない）ため、
        #   長いバッチ中の指示が「無かったこと」になっていた。何を受け取れなかったかを明示する。
        try:
            _drop = str(user_text or '').strip().replace(chr(10), ' ')[:80]
            await sink.send(
                f'⏳ 前の処理が詰まっているため、この発言は受け取れませんでした: 「{_drop}」'
                + chr(10) + '`/stop` で中断してから、もう一度送ってください。')
        except Exception:
            pass
        return
    _waiting_by_channel[channel_id] = _wait_n + 1
    _chat_stats_by_ch[channel_id] = {}
    _t0_chat = time.time()
    _chat_log_start(channel_id, user_text)
    _chat_err = ''
    try:
        await _chat_turn_krea2_locked(user_text, sink, channel_id, extra_system)
    except Exception as _e_chat:
        _chat_err = type(_e_chat).__name__
        raise
    finally:
        _write_chat_log(channel_id, time.time() - _t0_chat, _chat_err)
        try:   # 失敗ペアを残すと次ターン以降の手本になる（2026-08-31 実測）
            _krea2_strip_nudges(_get_history_krea2(channel_id))
        except Exception:
            pass
        # 例外でもリークしないよう必ず減算（0 未満にはしない）
        _waiting_by_channel[channel_id] = max(0, _waiting_by_channel.get(channel_id, 1) - 1)


async def _chat_turn_krea2_locked(user_text, sink, channel_id=0, extra_system=''):
    async with _get_lock_krea2(channel_id):
        _clear_abort_krea2(channel_id)   # P0-1: 前ターンの中断要求で新ターンを誤って止めない
        _abort_notified = False          # 中断メッセージは 1 ターン 1 回だけ
        hist = _get_history_krea2(channel_id)
        if user_text.strip() in _RESET_WORDS:
            hist.clear()
            await sink.send('🧹 会話履歴をリセットしました。')
            if globals().get('_mark_session_dirty'):
                _mark_session_dirty()
            return
        hist.append({'role': 'user', 'content': user_text})
        _prune_history_krea2(hist)
        _gen_calls = 0
        _force_gen_tool = False
        _client, _model_k2, _k_k2, _lbl_k2 = _resolve_llm(channel_id)
        _native_fc_k2 = (_k_k2 == 'grok' and bool(_NL_TOOLS_KREA2))  # xai は tools 対応。hermes(openrouter) は 404 なので XML のまま。tools 空なら native 無効化
        # ── 修正0-A（2026-08-19）: おまかせ判定を inject 組み立てより前に hoist ──
        #   _omakase_pure は strict 版（曖昧語 種類/セット/なんか を除く）＝「黒ワンピ5枚セット」を忠実側に倒す。
        #   広い _omakase も前方で 1 回算出（下方 _scene_inject 側は同値を再代入＝挙動不変）。
        _omakase = bool(re.search(r'(おまかせ|お任せ|いろいろ|色々|色んな|いろんな|バリエ|バラエ|種類|セット|なんか|なんでも|適当|ランダム|見繕|みつくろ)', user_text or ''))
        _omakase_pure = bool(re.search(r'(おまかせ|お任せ|いろいろ|色々|色んな|いろんな|バリエ|バラエ|なんでも|適当|ランダム|見繕|みつくろ)', user_text or ''))
        # ── 修正0-B（2026-08-19）: 混入 inject（learn）は明示指示ターンでは Grok に渡さない ──
        #   おまかせ時のみ従来どおり全注入。明示ターンでは「最優先で衣装に反映」等の誘導語を渡さず忠実翻訳に倒す。
        # Pod モードでは 08-19 の条件化を解いて常時注入する（Pod と同じ）。
        _inject_all = _omakase_pure or KREA2_POD_PROMPT
        _learn_inject = ''
        if _inject_all and _good_examples_krea2:
            _learn_inject = '\n\n【Krea2 成功例】\n' + json.dumps(_good_examples_krea2[-5:], ensure_ascii=False) + '\n'

        # 【2026-09-23】Instagram 向けのときだけ露骨さを抑える指示を足す。
        #   静的 system に常駐させると予算を食うので、必要なターンだけ注入する。
        _sfw_inject = ''
        try:
            if int(float(_get_effective_tuning(channel_id).get('krea2_sfw', 0))):
                _sfw_inject = (
                    chr(10) + chr(10) + '【この生成は Instagram 向け（krea2_sfw=1）】' + chr(10)
                    + '・全裸・性器・性行為・乳首の露出は書かない。着衣のまま「ほのめかす」に留める。' + chr(10)
                    + '・水着・ランジェリーは可。はだけ／脱ぎかけ／濡れ透けは不可。' + chr(10)
                    + '・scene_type は solo 固定。oral / sex / lesbian / pov は使わない。' + chr(10)
                    + '・自撮り構図と日常の連続性はそのまま活かす。' + chr(10))
        except Exception:
            _sfw_inject = ''
        # 【2026-10-06】ショットパックが ON のターンだけ画角の指示を足す（静的 system の予算を食わない）。
        try:
            _pack_inject = _krea2_shot_pack_inject(_get_effective_tuning(channel_id))
        except Exception:
            _pack_inject = ''
        _ckpt_inject = ''
        if _KREA2_AVAILABLE_CKPTS:
            _cur_k2 = _get_krea2_checkpoint(channel_id)
            _ckpt_inject = chr(10) + chr(10) + '【Krea2 チェックポイント一覧（実機）】' + chr(10) + ', '.join(_KREA2_AVAILABLE_CKPTS) + chr(10) + '現在: ' + _cur_k2 + chr(10) + '一覧以外の名前を創作するな。切替は set_checkpoint ツールを使え。' + chr(10)
        # ── set_tuning の有効キー注入（2026-08-17 P2）──
        #   _TUNE_RANGE はこれまで system に一度も注入されていなかった（_ckpt_inject は在るのに）。
        #   LLM はキー名を推測するしかなく、存在しないキーを作っては再試行する暴走ループの
        #   構造的な原因になっていた。_ckpt_inject と同方式で毎ターン実機の一覧を渡す。
        #   ※ _TUNE_RANGE は cell4/cell5 の 2 箇所で定義され後勝ちなので、必ず実行時の
        #     globals() から実効値を取る（片方をハードコードすると実機とズレる）。
        _tune_inject = ''
        try:
            _tr_now = globals().get('_TUNE_RANGE') or {}
            if _tr_now:
                _tk_all = sorted(_tr_now)
                _tk_k2 = [_k for _k in _tk_all if _k.startswith('krea2_')]
                _tk_other = [_k for _k in _tk_all if not _k.startswith('krea2_')]
                _tune_inject = (chr(10) + chr(10) + '【set_tuning で使える有効キー（実機・これ以外は必ず失敗する）】' + chr(10)
                                + 'このチャンネル（krea2）で効くキー: ' + ', '.join(_tk_k2) + chr(10)
                                + '★次は Z-Image 専用で、このチャンネルでは設定しても生成に一切効かない（使うな）: ' + ', '.join(_tk_other) + chr(10)
                                + '★一覧に無いキー名を創作・合成・推測するな。失敗したら別名を試さず、'
                                + 'この一覧から選び直すかユーザーに確認する。値は自動で範囲内にクランプされ、'
                                + 'ツール結果には実際に適用された値が返る（要求値と違うことがある）。' + chr(10))
        except Exception:
            _tune_inject = ''


        # 連載（キャラIP）モード注入は撤去（2026-07-14）。

        # ── シチュ・ストック注入（Phase 2）: おまかせ依頼のときだけ未使用シチュを pick して土台に注入。
        #    明示テーマ指定（「地雷系で5枚」等）はストックを引かない＝優先順位①明示指定を尊重。
        _scene_inject = ''
        _scene_pick_pending = None   # 【F7】生成が実際に走ったときだけ used にする（peek/commit 分離）
        _scene_pick_char = None
        try:
            _omakase = bool(re.search(r'(おまかせ|お任せ|いろいろ|色々|色んな|いろんな|バリエ|バラエ|種類|セット|なんか|なんでも|適当|ランダム|見繕|みつくろ)', user_text or ''))
            if _omakase:
                _sc_char = _scene_char_key(channel_id)
                _dm = re.search(r'(\d+)', user_text or '')
                _n_pick = max(8, min(25, int(_dm.group(1)))) if _dm else _SCENE_POOL_PICK_DEFAULT
                _picked = await asyncio.to_thread(_scene_pool_peek, _sc_char, _n_pick)
                _scene_pick_pending, _scene_pick_char = (_picked or None), _sc_char
                if _picked:
                    _st = await asyncio.to_thread(_scene_pool_status, _sc_char)
                    _low = ('（★ストック残りわずか＝残 %d 件。「新しいシチュ考えて」と言えば add_scene_ideas で補充する）' % _st['unused']) if _st['unused'] <= max(4, _n_pick) else ''
                    _scene_inject = (chr(10) + chr(10) + '【シチュ・ストック（おまかせの土台・被り防止）】' + chr(10)
                        + 'おまかせ依頼なので、以下の“今回ぶんの未使用ストックシチュ”を土台に prompt_pool を組む。'
                        + '各シチュを1件ずつ英語プロンプトに素直に展開し（キャラ設定・アダルト濃淡・ユーザー指定属性は維持）、依頼枚数ぶん選ぶ。'
                        + 'これらは過去に使っていない組み合わせ＝そのまま多彩化に使える。似せ直さず素直に展開する。' + _low + chr(10)
                        + chr(10).join('- ' + s for s in _picked) + chr(10))
        except Exception:
            _scene_inject = ''

        # ── 作風＝アイドル顔 × フォトリアル写真の注入（krea2_idol=0 既定＝OFF。/tune krea2_idol 1 で ON）。
        #    本文指針と few-shot が realism 語（photorealistic/visible pores/candid 等）を使っており、
        #    定数を差し替えただけでは LLM が艶語（shiny/glossy/airbrushed 等）を書き戻すことがあるため、
        #    モード連動で上書き指示する。
        #    ★2026-08-16 B-6: few-shot（_KREA2_FEWSHOT / _KREA2_TOOL_XML）は _full_system の後ろに
        #    別途連結される（下記 api_msgs 組み立て）ため、ここで _full_system に混ぜても few-shot が
        #    後に来て指示を薄めてしまう。_idol_inject は _full_system に含めず、api_msgs 組み立て時に
        #    few-shot の後ろへ最後に付加する（このセルの下方の for ループを参照）。
        _idol_inject = ''
        try:
            if int(float(_get_effective_tuning(channel_id).get('krea2_idol', 0))):
                _idol_inject = (chr(10) + chr(10) + '【作風＝アイドル顔 × フォトリアル写真（最優先・few-shot 例より優先）】' + chr(10)
                    + '・肌は自然な毛穴・肌色のわずかなムラ・実在感のある写真として書く（のっぺりした無毛穴肌やエアブラシ肌にしない）。' + chr(10)
                    + '・`shiny skin` / `glossy skin` / `oily skin` / `wet-look` / `luster` / `radiant complexion` / `airbrushed` / `poreless` / `retouched` / `flawless smooth skin` は書かない（加工感・レタッチ臭は AI っぽさの原因。書いても自動で除去される）。' + chr(10)
                    + '・`photorealistic` / `realistic skin texture` / `realistic pores` / `amateur smartphone photo` / `natural daylight` / `slight sensor noise` / `candid` 等の写真語は書いてよい（むしろ推奨）。' + chr(10)
                    + '・光学表現は積極的に書く（推奨）: `shallow depth of field` / `soft background bokeh` / `backlit` / `rim light` / `lens flare` / `natural vignette` / `specular highlights`。光の方向（順光/斜光/半逆光/逆光）を必ず 1 つ書く。' + chr(10)
                    + '・濡れ肌は書いてよい（推奨・自動除去されない）: `wet skin with water droplets` / `beads of water` / `damp skin` / `glistening wet skin` / `dewy skin`。艶を出したいときは `glossy/oily skin` ではなくこれらを使う。' + chr(10)
                    + '・顔立ち（大きな瞳・小さな鼻・小さめの微笑・チーク）は自動で先頭に付与されるので prompt 本文に重複して書かない。' + chr(10)
                    + '・衣装のリアリティ（コスプレ禁止・素材/フィットの具体記述）と、生活感のある日常の背景は従来どおり維持する（スタジオ撮影には寄せない）。' + chr(10)
                    + '・カメラ高さとフレーミングを英語で1つずつ毎件必ず書く（例: shot from a low angle looking up at her / full body shot head to toe）。ユーザーがアングル/全身を指定したら被写体の直後（先頭近く）に置く。★全身・ローアングル時は close-up / bust-up 等の寄り語を混ぜない。' + chr(10)
                    + '・髪型がユーザー未指定なら straight blunt fringe（ぱっつん前髪）か see-through bangs を既定にする。' + chr(10)
                    + '・ユーザー明示指定（衣装・背景・体型・肌・髪等）は従来どおり最優先＝この作風指示より優先する。' + chr(10))
        except Exception:
            _idol_inject = ''

        # ── 修正0-C（2026-08-19）: 忠実翻訳ディレクティブ（few-shot より後＝system 最後尾で付加。ここでは定義のみ）──
        _fidelity_inject = '' if KREA2_POD_PROMPT else (chr(10) + chr(10) + '【翻訳の忠実性（最優先・最後尾＝これが全てに優先）】' + chr(10)
            + '・ユーザーが具体的に指定した要素（衣装・色・シーン・行為・体型・年齢・背景・小物・カメラアングル）は、追加・置換・省略・多様化・売れ筋/トレンド変換を一切せず、その内容だけを Krea2 向けの自然な英語プロンプトへ忠実に翻訳する。ユーザーが言っていない衣装・小物・売れ筋・流行を足さない。' + chr(10)
            + '・明示指示ターンでは prompt_pool で勝手に多様化しない（単一 prompt × count で忠実に生成する）。' + chr(10)
            + '・few-shot の多様化例（「色々」「おまかせ」「同棲の朝」等の prompt_pool フル多様化）は、ユーザーがおまかせ／曖昧のときだけ真似る。明示指示では真似ない。' + chr(10)
            + '・おまかせ・曖昧・枚数だけの依頼のときだけ、売れ筋ガイドやシチュ・ストックで多彩化してよい。' + chr(10)
            + '・Krea2 は自然文なので instruction prefix を付けない。ネガ・年齢・顔立ち・写真品質は system 側で自動付与されるので本文に重複して書かない。' + chr(10))
        _full_system = (_CHAT_SYSTEM_KREA2
                        + (_scene_inject if _scene_inject else '')
                        + (_sfw_inject if _sfw_inject else '')
                        + (_pack_inject if _pack_inject else '')
                        + (_ckpt_inject if _ckpt_inject else '')
                        + (_tune_inject if _tune_inject else '')
                        + (_learn_inject if _learn_inject else '')
                        + extra_system)

        # ── 明示的な生成意図の判定（tool gating 用・ループ前に 1 回だけ計算。user_text はループ内で不変）。
        #   非明示のメッセージでは generate_krea2 を tools から外し、LLM が「頼まれていないのに」生成を呼ぶのを防ぐ。
        #   明示語（生成/作って/○枚 等）のときだけ generate_krea2 を tools に載せる＝取りこぼし（キューが入らない）は起こさない。
        _gen_kw_strong = ['生成', '作成', '描いて', '描く', '作って', '作り', 'いっとく']
        # 【2026-08-17 F2】'出して' を裸で持つと「元気出して」「思い出して」に部分一致し、
        #   forced tool_choice で頼んでいない生成を強制していた（実測）。画像文脈を伴う形に限定する。
        _gen_ctx_re = r'(画像|写真|絵|カット|イラスト)\s*(を|も)?\s*(出して|ちょうだい|下さい|ください)'
        # 【2026-08-17 F2】数量の助数詞から 'つ' と '人' を除去（「一つ聞きたい」「3人で話そう」の誤爆）。
        #   '点' は「2点ほど確認」と衝突するため、画像文脈の語と共起したときだけ数える。
        _gen_num_re = r'(\d+|[一二三四五六七八九十百]+)\s*(枚|個|種|パターン|案|セット)'
        _gen_num_ctx_re = r'(\d+|[一二三四五六七八九十百]+)\s*点'
        _gen_img_word = ('画像', '写真', '絵', 'カット', 'イラスト')
        _gen_strong = (any(_k in user_text for _k in _gen_kw_strong)
                       or bool(re.search(_gen_ctx_re, user_text))
                       or bool(re.search(_gen_num_re, user_text))
                       or (bool(re.search(_gen_num_ctx_re, user_text))
                           and any(_w in user_text for _w in _gen_img_word)))
        # 【2026-08-17 F1】依頼系の語（おまかせ/ちょうだい/見せて 等）が Krea2 に無く、
        #   z_image 側の _z_gen_kw_soft_pre とは非対称だった。実測で「おまかせで」「見せて」
        #   「なんかエロいのちょうだい」が全て非明示扱いになり、tool gating で generate_krea2 が
        #   tools から外れて【何を言っても生成に到達しない】状態だった（実機で発生）。
        #   → 依頼系を _gen_soft として復活させる。forced tool_choice には載せない
        #     （強制は _gen_strong / bot コミット限定のまま＝「勝手に生成」は増やさない）。
        # 2026-09-03: 「色んなシチュ」でキューに入らなかった実機事例。system prompt 自身が
        #   例に使う語なのに検出語彙に無かった。soft＝tools 掲載 + hop0 で 1 回 nudge のみ。
        _gen_kw_soft = ['おまかせ', 'お任せ', 'いろいろ', '色々', '色んな', 'いろんな', 'バリエーション', 'バリエ', '何種類', '何パターン', 'ちょうだい', '頂戴',
                        'ください', '下さい', 'ほしい', '欲しい', '見せて', 'みせて',
                        'お願い', 'おねがい', '頼む', 'たのむ', 'バリエ',
                        'アングル', 'カメラ', '構図', '画角', '全身', 'フルポーズ', 'あおり', '俯瞰', '見上げ', 'ローアングル', 'ハイアングル']
        _gen_soft = any(_k in user_text for _k in _gen_kw_soft)
        # ── 2026-08-30 P3: 長文・複雑な入力を「生成意図あり」として拾う ──
        #   実会話 27 件を通した実測で 37%（10 件）がどの検出語にも当たらなかった。内訳は
        #     ①長い英語プロンプトの貼り付け（705/673/399 文字・ASCII ほぼ 100%）
        #     ②長い日本語の情景指示
        #   どちらも日本語の生成語も「枚」も含まないため _gen_strong / _gen_soft が両方 False →
        #   forced tool_choice も reasoning_effort='high' も付かず、本文だけ返して生成しない
        #   事故になっていた（履歴にユーザー自身の「画像は1枚も生成されていません」が残っている）。
        #   ＝長い入力ほど検出から漏れる逆転構造。長さ＋内容で拾って _gen_soft と同じ扱いにする
        #   （tools には載るが forced tool_choice には載せない＝「勝手に生成」は増やさない）。
        _ul = user_text.strip()
        _gen_long = False
        if len(_ul) >= 120:
            _ascii_ratio = sum(1 for _c in _ul if ord(_c) < 128) / max(1, len(_ul))
            if _ascii_ratio >= 0.8:
                _gen_long = bool(re.search(r'(photorealistic|photograph|image of|portrait|shot on|shot from|lighting|backlit|angle|wearing|depth of field|bokeh|full body|close-?up|skin|camera|scene)', _ul, re.I))
        if not _gen_long and len(_ul) >= 150:
            _scene_cat = 0
            for _pat in (r'(衣装|服装|ワンピ|制服|水着|下着|セーター|スカート|ドレス|コート|着物|浴衣|パーカー|ニット)',
                         r'(背景|部屋|窓|公園|駅|教室|風呂|ベッド|台所|玄関|路地|カフェ|ホテル|廊下|ソファ)',
                         r'(逆光|自然光|夕方|朝日|照明|ライティング|木漏れ日|間接照明|夕陽|西日)',
                         r'(ポーズ|構図|アングル|表情|全身|座っ|立っ|寝そべ|しゃが|見上げ|俯瞰|振り向)'):
                if re.search(_pat, _ul):
                    _scene_cat += 1
            _gen_long = _scene_cat >= 2
        if _gen_long:
            _gen_soft = True
        # ── 2026-08-19 / 改修 2026-08-30 P4: 質問・説明を求めるターンの扱い ──
        #   旧実装は '教えて|なんで|理由|説明|どう思う' 等を【裸の部分一致】で見ていたため、
        #   「なんでもいいから5枚作って」「背景は何でもいいから3枚」「説明的なポーズじゃなくて…作って」
        #   「この構図どう思う？で、こんな感じで5枚」が全て質問ターン扱いになり、
        #   tool_choice='none' で generate_krea2 を【構造的に呼べなく】していた（実測 8 件中 6 件が誤爆）。
        #   長文ほど部分一致しやすく、ENABLE_TOOL_GATING=False でも tool_choice='none' は回避できない。
        #   → (1) 誤爆語を先にマスク (2) 依頼形の動詞 or 疑問詞＋疑問の終わりを要求
        #      (3) 明確な生成指示が同居するなら「答えて、かつ生成」 (4) hard block は明示 no-gen だけ。
        _ASK_MASK_RE = r'(なんでも|何でも|なんだって|何だって|どうでもい|どうでもよ|説明的|説明書|説明会|理由もな|作り物|作りもの|つくりもの)'
        _ask_text = re.sub(_ASK_MASK_RE, '〇', user_text)
        _ASK_VERB_RE = r'(教えて|おしえて|説明して|説明を|解説して|聞かせて|答えて|知りたい|聞きたい|訊きたい)'
        _ASK_WH_RE = r'(なんで|何で|なぜ|どうして|どうやって|どうなって|どう思う|おかしくない|変じゃない|仕組み|理由)[^。．!！\n]{0,40}([?？]|の$|のか|んですか|ですか|ますか|かな|だろ|でしょ|か教|か知)'
        _convo_ask = (bool(re.search(_ASK_VERB_RE, _ask_text))
                      or any(re.search(_ASK_WH_RE, _seg) for _seg in re.split(r'[。．\n]', _ask_text)))
        # 明確な生成指示（数量／生成動詞の依頼形）。質問と同居したら「答えつつ生成」＝止めない。
        _GEN_ORDER_RE = r'((\d+|[一二三四五六七八九十百]+)\s*(枚|個|種|パターン|案|セット)|生成して|作って|作ろ|描いて|画像出して)'
        _gen_order = bool(re.search(_GEN_ORDER_RE, user_text))
        # 「生成する前に」「生成しないで」＝ユーザーが今回の生成を明示的に止めた（唯一の hard block）。
        #   旧 '(描い|作っ)[^。]{0,8}前に' は「描いた絵、前に見せてくれたよね」に誤爆したので辞書形に限定。
        #   判定は _ask_text（誤爆語をマスク済み）で行う。「作り物っぽくしないで」は
        #   フォトリアル系の頻出表現で、生成中止の意味ではない。
        _no_gen_now = (bool(re.search(r'(生成|作る|つくる|描く|かく)(する)?[^。！!?？]{0,4}(前に|まえに)', _ask_text))
                       or bool(re.search(r'(生成|作ら|作り|描か)[^。]{0,6}(しないで|ないで|せず|するな|しなくて)', _ask_text)))
        _force_no_gen = _no_gen_now                    # tool_choice='none' はここだけ（明示 no-gen）
        _soft_no_gen = (_convo_ask and not _no_gen_now and not _gen_order)   # 生成語を落とすだけ
        _ask_turn = _force_no_gen or _soft_no_gen
        if _ask_turn:
            _gen_strong = False
            _gen_soft = False
            _gen_long = False
        if _ask_turn:
            _ask_inject = (chr(10) + chr(10) + '【このターンは質問・説明の要求です（最優先）】' + chr(10) + '・ユーザーは理由・説明を求めています。generate_krea2 等の生成ツールを呼ばず、画像を生成せず、日本語で質問に簡潔に答えてください。' + chr(10) + '・生成は、ユーザーが次に明確に生成を指示したときだけ行います。' + chr(10))
        elif _convo_ask and _gen_order:
            # 質問と明確な生成指示が同居＝どちらかを捨てず、答えたうえで生成する。
            _ask_inject = (chr(10) + chr(10) + '【このターンは質問＋生成指示の両方です】' + chr(10) + '・まず質問に日本語で 1〜2 行だけ答え、そのうえで指示どおり generate_krea2 を呼んで生成してください。' + chr(10) + '・質問に答えたことを理由に生成を省略しないでください。' + chr(10))
        else:
            _ask_inject = ''
        # ── 修正指示（直前画像の最小差分編集）も「明示的な生成意図」に含める（2026-08-16）──
        #   system prompt の【修正指示＝直前画像の最小差分編集】と few-shot（「背景を海辺にして」→ generate）は
        #   修正指示でも generate_krea2 を呼ぶ規約。明示語だけで gating すると
        #   「もっとフォトリアルにして」「背景を海辺にして」「髪型変えて」が全て tools から外れ、
        #   修正指示で再生成が一切できなくなる（自己矛盾）。
        #   雑談での誤爆（「かわいいね」「お願い」等）を避けるため、修正語は「直近生成あり」との AND でのみ有効化する。
        #   なお修正語ヒットは tools への掲載だけで、forced tool_choice は従来どおり _gen_strong / bot コミット限定。
        # 【2026-08-17 E13】旧実装は修正語に 'にして' / 'もっと' / '違う' / '別の' / '次は' を単純部分一致で
        #   持っていたため、「静かにして」「参考にして」「違うと思う」等のふつうの雑談が修正指示と判定され、
        #   （直近生成ありのチャンネルでは）generate_krea2 が tools に載り nudge まで飛ぶ
        #   ＝「頼んでいないのに生成する」経路になっていた。
        #   → それ単体で再生成を意味する「強い修正語」と、画像属性語との共起が必要な「弱い語」に分ける。
        _gen_kw_edit_strong = ['変えて', '変更', '差し替え', '差替', 'やり直', 'もう一回', 'もう一度',
                               '作り直', '直して', 'じゃなくて', 'さっきの', '同じで', '同じ子']
        _gen_kw_edit_weak = ['もっと', 'にして', 'にしてみ', '違う', 'ちがう', '別の', '次は', '今度は']
        # 画像の属性語。弱い語はこれと共起したときだけ修正指示とみなす（「静かにして」を弾くため）。
        _gen_attr_words = ['背景', '衣装', '服', '着せ', '水着', '制服', '下着', 'ランジェリー', '裸', 'ヌード',
                           '髪', '前髪', '顔', '表情', '笑顔', 'ポーズ', '構図', 'アングル', 'カメラ', '画角',
                           '光', '照明', '逆光', '肌', '体型', '胸', '巨乳', '尻', '脚', '年齢', '歳',
                           '場所', 'シチュ', '画質', 'リアル', 'フォトリアル', '色', '明る', '暗く', 'サイズ',
                           'エロ', 'セクシー', '露出', '雰囲気', 'プロンプト',
                           # 【2026-08-17 F3】「もっと可愛くして」「もっとエッチにして」が属性語に無く、
                           #   修正指示として認識されず再生成できなかった（実測）。
                           '可愛', 'かわい', 'カワイ', 'エッチ', 'えっち', '美人', '綺麗', 'きれい',
                           '若く', '大人', '幼', 'アップ', '寄り', '引き', '全身', '顔だけ']
        _gen_edit_kw = (any(_k in user_text for _k in _gen_kw_edit_strong)
                        or (any(_k in user_text for _k in _gen_kw_edit_weak)
                            and any(_a in user_text for _a in _gen_attr_words)))
        # 直近生成の有効期限。これを過ぎた生成は「直前の画像」ではない＝修正指示として扱わない。
        # 【2026-08-17 F3】30 分は短すぎた（実機で「少し時間をあけて修正指示」が通らない）。
        #   取りこぼし（再生成できない）のほうが誤爆より実害が大きいので 2 時間に広げる。
        _EDIT_RECENT_WINDOW_SEC = 7200   # 2 時間

        def _has_recent_gen() -> bool:
            """このチャンネルに直近（30 分以内）の生成があるか。
            【2026-08-17 E13】旧実装は「履歴に generate_krea2 が 1 つでもあれば True」＝一度生成した
            チャンネルでは事実上ずっと True で、修正語の誤爆と組んで暴発の温床になっていた。
            時刻が分かるものは時間窓で絞り、時刻不明の古いデータだけ従来どおり直近扱いにする
            （取りこぼして「修正指示で再生成できない」ほうが実害が大きいため安全側）。"""
            import time as _t, datetime as _dtm
            # 1) 生成時刻の記録（揮発。生成 dispatch が更新）。あるならこれが最も正確
            try:
                _lg = globals().get('_last_gen_at_by_channel')
                if isinstance(_lg, dict) and channel_id in _lg:
                    return (_t.time() - float(_lg[channel_id])) <= _EDIT_RECENT_WINDOW_SEC
            except Exception:
                pass
            # 2) _pending_images の registered_at（session 復元後は ISO 文字列で入る）
            try:
                _pi = globals().get('_pending_images')
                if isinstance(_pi, dict):
                    for _v in _pi.values():
                        if not (isinstance(_v, dict) and _v.get('channel_id') == channel_id):
                            continue
                        _ra = _v.get('registered_at')
                        if isinstance(_ra, str):
                            try:
                                _ra = _dtm.datetime.fromisoformat(_ra)
                            except Exception:
                                _ra = None
                        if not isinstance(_ra, _dtm.datetime):
                            return True   # 時刻不明の古いデータは従来どおり直近扱い
                        if (_dtm.datetime.utcnow() - _ra).total_seconds() <= _EDIT_RECENT_WINDOW_SEC:
                            return True
            except Exception:
                pass
            # 3) 30 枚超サマリー等で _pending_images に載らない生成は会話履歴の tool_call から拾う。
            #    時刻が無いので「会話がまだ進んでいない＝直近」とみなせる末尾 8 件だけを見る
            #    （全履歴を見ると復元セッションの何日も前の生成まで直近扱いになる）。
            try:
                for _m in list(hist)[-8:]:
                    for _tc in (_m.get('tool_calls') or []):
                        if ((_tc.get('function') or {}).get('name')) == 'generate_krea2':
                            return True
            except Exception:
                pass
            return False

        _gen_edit = (_gen_edit_kw and _has_recent_gen())
        if _ask_turn:
            _gen_edit = False   # 質問ターンでは修正指示扱いも解除（hard block を外した分の穴埋め）
        # 【2026-08-17 F1】依頼系（_gen_soft）も tools への掲載は許可する。
        #   forced tool_choice には載せない（下の _force_gen_tool は _gen_strong / bot コミット限定）
        #   ＝「生成に到達しない」は直すが「勝手に生成する」は増やさない、という非対称を保つ。
        _explicit_gen = _gen_strong or _gen_edit or _gen_soft
        try:   # P5: 判定結果を記録（chat_turn_krea2 の finally がログに書く）
            _chat_stats_by_ch[channel_id] = {
                'len': len(user_text or ''), 'head': (user_text or '').replace(chr(10), ' ')[:40],
                'strong': bool(_gen_strong), 'soft': bool(_gen_soft), 'long': bool(_gen_long),
                'ask': bool(_ask_turn), 'hard': bool(_force_no_gen), 'order': bool(_gen_order),
                'edit': bool(_gen_edit), 'explicit': bool(_explicit_gen)}
        except Exception:
            pass

        # ── D-1（2026-08-16）: hop の使われ方を記録して「無音で 5 周」を潰す ──
        #   _tools_used  : このターンで呼ばれたツール名（5 周警告に添えて原因を可視化）
        #   _nongen_hops : 生成に至らないツールだけで消費した連続 hop 数（2 で早期打ち切り）
        _tools_used = []
        _nongen_hops = 0        # 「同じ呼び出しが連続した」回数（E14: 通算ではなく連続で数える）
        _last_nongen_sig = None  # 直前 hop の呼び出しシグネチャ（ツール名＋引数）
        # 【2026-08-16 hotfix】同一ターンでのツール呼び出し回数（degenerate loop の暴走ガード）
        # ★2026-08-17 G1: 旧実装は「ツール名だけ」で数えていたため、set_tuning を 4 つの別キーに
        #   設定する正常操作が 4 カウントされ、次ホップで閾値 6 に達して【生成に一度も到達せず】
        #   ターンごと中断していた（実機で発生）。→ 引数まで含めた署名で数え、完全に同一の呼び出しの
        #   連打だけを暴走とみなす。引数が毎回変わる型の暴走は _tool_calls_total（総数）で受ける。
        _tool_sig_counts = {}
        _tool_calls_total = 0

        # ── D-4（2026-08-16）: 応答が遅いとき 1 ターン 1 回だけ「考え中」を出す ──
        #   32 分間 Discord に何も出ず「反応していない」と誤解される事故への対処。
        #   15 秒未満で返るふつうの雑談では送らない（ノイズにならない）。送信は最大 1 回。
        _think_state = {'sent': False}

        async def _thinking_notice_k2():
            try:
                await asyncio.sleep(15)
                if not _think_state['sent']:
                    _think_state['sent'] = True
                    await sink.send('⏳ 考え中…（応答に少し時間がかかっています）')
            except asyncio.CancelledError:
                pass
            except Exception:
                pass

        # P5-7: 前ターンの取りこぼし（例外離脱で cancel されなかった通知）をここで必ず回収する
        _krea2_cancel_think(channel_id)
        _think_task = asyncio.create_task(_thinking_notice_k2())
        _KREA2_THINK_TASKS[channel_id] = _think_task   # P5-7: 呼び出し側 finally からも止められるように

        def _cancel_think_k2():
            _think_state['sent'] = True   # cancel と send のレースで二重送信しない
            try:
                _think_task.cancel()
            except Exception:
                pass
            try:
                if _KREA2_THINK_TASKS.get(channel_id) is _think_task:
                    _KREA2_THINK_TASKS.pop(channel_id, None)
            except Exception:
                pass

        for _hop in range(5):
            # ── P0-1（2026-08-16）: 協調中断チェックポイント（hop ループ） ──
            #   `/stop` or `/cancel` が立てたフラグを毎 hop の先頭で見て、LLM への次リクエストを撃たずに抜ける。
            if _abort_requested_krea2(channel_id):
                if not _abort_notified:
                    _abort_notified = True
                    try:
                        await sink.send('🛑 中断しました。')
                    except Exception:
                        pass
                _cancel_think_k2()
                break
            # ── B-6（2026-08-16）: _idol_inject は few-shot（realism 語を含む）より後ろに置く ──
            #   few-shot は _full_system の後ろに連結されるため、_idol_inject を _full_system 内に
            #   混ぜると few-shot の realism 語がそれを薄めてしまう。ここで最後尾に付加する。
            api_msgs = [{'role': 'system', 'content': _full_system
                         + (('\n\n' + _KREA2_FEWSHOT) if _native_fc_k2 else ('\n\n' + _KREA2_TOOL_XML))
                         + (_idol_inject if _idol_inject else '')
                         + (_fidelity_inject if _fidelity_inject else '')
                         + (_ask_inject if _ask_inject else '')}]
            api_msgs.extend(_to_native_messages_krea2(hist) if _native_fc_k2 else _to_hermes_messages_krea2(hist))
            _create_kw_k2 = dict(model=_model_k2, messages=api_msgs, max_tokens=8192, temperature=0.7)
            # ── D-3（2026-08-16）: reasoning_effort='high' は「生成ターン」だけに限定 ──
            #   旧: grok なら毎 hop 無条件 high。system 24k字 + 履歴最大 60 件 + max_tokens 8192 と重なり
            #   1 hop に数分かかる → 5 hop で 30 分超の無音になる実機事故（08:33 発言 → 09:05 に 5 周警告）。
            #   雑談・確認は既定 effort に任せ、明示的な生成意図（_explicit_gen）のときだけ high にする。
            # Pod モードでは常時 high（Pod 版 2026-07-14 と同じ）。
            if _k_k2 == 'grok' and (KREA2_POD_PROMPT or _gen_strong or _force_gen_tool or _gen_long):
                _create_kw_k2['reasoning_effort'] = 'high'   # グロックは生成ターンのみエキスパート（2026-08-16 D-3）
            if _native_fc_k2:
                # 非明示メッセージでは generate_krea2 を tools から外す＝LLM が勝手に生成を呼べない（頼んでないのに生成する対策）。
                #   set_tuning / ask_clarification / add_scene_ideas 等は残す（雑談中の設定変更・質問・シチュ補充は可）。
                _tools_k2 = _NL_TOOLS_KREA2 if (_explicit_gen or _force_gen_tool or not globals().get('ENABLE_TOOL_GATING', True)) else [
                    _t for _t in _NL_TOOLS_KREA2 if ((_t.get('function') or {}).get('name')) != 'generate_krea2']
                _create_kw_k2['tools'] = _tools_k2
                # forced tool_choice は generate_krea2 が tools に載っているとき（＝_explicit_gen）だけ通す。
                # 【2026-08-31】明示的な生成依頼（_gen_strong＝生成語 or 数量）は hop0 から強制する。
                #   実測: system 27k 字では tool_choice='auto' のツール呼び出しが 4 回中 1〜2 回まで落ち、
                #   実機で「お任せ5枚」が 3 hop とも本文だけ＝0 枚になった。forced は 2/2 で確実。
                #   曖昧さが無いターンだけ強制する（_gen_soft / _gen_long は従来どおり auto のまま）。
                _force_now = _force_gen_tool or (_gen_strong and not _force_no_gen)
                try:   # P5b: 実態をログへ（会話は絶対に止めない）
                    _st_h = _chat_stats_by_ch.get(channel_id)
                    if isinstance(_st_h, dict):
                        _st_h['hops'] = _hop + 1
                        _st_h['forced'] = bool(_force_now)
                        _st_h['syslen'] = len((api_msgs[0] or {}).get('content') or '') if api_msgs else 0
                        _st_h['effort'] = _create_kw_k2.get('reasoning_effort', '-')
                except Exception:
                    pass
                _create_kw_k2['tool_choice'] = ('none' if _force_no_gen else ({'type': 'function', 'function': {'name': 'generate_krea2'}} if _force_now else 'auto'))
                _force_gen_tool = False
            try:
                _resp = await asyncio.to_thread(lambda: _client.chat.completions.create(**_create_kw_k2))
            except Exception as _e:
                if _native_fc_k2:
                    # native 履歴で xAI が 400 を返した等 → フラット化履歴で 1 回だけリトライ（tools= は維持、system は保持）。
                    try:
                        _create_kw_k2.pop('reasoning_effort', None)   # reasoning_effort 非対応で落ちた場合の安全網
                        _create_kw_k2['messages'] = [api_msgs[0]] + _to_hermes_messages_krea2(hist)
                        _resp = await asyncio.to_thread(lambda: _client.chat.completions.create(**_create_kw_k2))
                    except Exception as _e2:
                        _cancel_think_k2()
                        await sink.send(f'Krea2 会話エラー: {str(_e2)[:300]}')
                        if hist and hist[-1].get('role') == 'user':
                            hist.pop()
                        return
                else:
                    _cancel_think_k2()
                    await sink.send(f'Krea2 会話エラー: {str(_e)[:300]}')
                    if hist and hist[-1].get('role') == 'user':
                        hist.pop()
                    return
            _k2_msg = _resp.choices[0].message
            _raw = _k2_msg.content or ''
            _raw = _strip_thinking_krea2(_raw)
            if _native_fc_k2 and getattr(_k2_msg, 'tool_calls', None):
                parsed_calls, parse_errors = [], []
                for _tc in _k2_msg.tool_calls:
                    try:
                        parsed_calls.append({'name': _tc.function.name, 'arguments': json.loads(_tc.function.arguments or '{}')})
                    except Exception as _pe:
                        parse_errors.append(str(_pe))
                visible_text = _raw
            else:
                parsed_calls, parse_errors = _parse_tool_calls_krea2(_raw)
                visible_text = _strip_tool_calls_krea2(_raw)

            if parsed_calls:
                # 【2026-08-16 hotfix】暴走ガード: 1 応答に大量のツール呼び出しが来ても溢れさせない。
                # grok が degenerate loop に入ると同種の呼び出しを連発し Discord が埋まる（実機で発生）。
                # 【2026-08-17 E10】旧実装は種類を見ずに先頭 4 件で切っていたため、設定・確認ツールが
                # 前に並ぶと肝心の generate_krea2 が黙って捨てられ「返事はあるのに 1 枚も出ない」になった。
                # → 切る前に generate_krea2 を先頭へ安定ソートして必ず生き残らせる（他の相対順は保つ）。
                _over_limit = len(parsed_calls) > 4
                if _over_limit:
                    parsed_calls = sorted(
                        parsed_calls,
                        key=lambda _c: 0 if str(_c.get('name', '')) == 'generate_krea2' else 1)[:4]
                # 同一ターンで【同じツール名＋同じ引数】を何度も呼ぶ degenerate loop を検知して打ち切る
                # 【2026-08-17 F5】generate_* は対象外にする。「同じプロンプトで10枚ずつ3回」のように
                #   同一 args の生成を複数返すのは正常で、しかも判定は dispatch より前なので
                #   1ターン1生成の per-call skip に到達する前に【実行0件でターンが死ぬ】。
                # 【2026-08-17 F4】設定系の軽量ツールは総数カウントから除外する。set_tuning は
                #   1 キー 1 呼び出しで有効キーが 40 超あり、まとめて変更する正常操作が
                #   総数 12 に達して中断＝1 枚も出ない事故になっていた（G1 と同型）。
                _K2_LIGHT_TOOLS = ('set_tuning', 'ask_clarification', 'show_selection',
                                   'set_checkpoint', 'get_queue_count', 'add_scene_ideas')
                for _c in parsed_calls:
                    _cn = str(_c.get('name', ''))
                    if _cn.startswith('generate_'):
                        continue
                    try:
                        _asig = json.dumps(_c.get('arguments') or {}, sort_keys=True, ensure_ascii=False)[:200]
                    except Exception:
                        _asig = str(_c.get('arguments'))[:200]
                    _tool_sig_counts[_cn + '|' + _asig] = _tool_sig_counts.get(_cn + '|' + _asig, 0) + 1
                _tool_calls_total += sum(1 for _c in parsed_calls
                                         if str(_c.get('name', '')) not in _K2_LIGHT_TOOLS)
                _dup_loop = any(_n >= 3 for _n in _tool_sig_counts.values())
                _flood = _tool_calls_total >= 24
                # Part B: ENABLE_RUNAWAY_GUARD=False なら中断しない（警告のみ）。
                #   ターン中断は最終手段という原則に戻す。残る安全網は 4 件上限 / 1ターン1生成 / hop 上限 5 / /stop。
                if (_dup_loop or _flood) and not globals().get('ENABLE_RUNAWAY_GUARD', True):
                    print(f'  [暴走ガード OFF] 反復/総数を検知したが継続します'
                          f' (dup={_dup_loop} flood={_flood} total={_tool_calls_total})')
                elif _dup_loop or _flood:
                    # 【2026-08-17 E10】ここで打ち切る場合は「4 件のみ実行します」を出さない
                    # （旧実装は実行予告 → 0 件実行のまま中断、という矛盾したメッセージ列になっていた）。
                    _why = ('同一の呼び出しを繰り返しています' if _dup_loop
                            else f'ツール呼び出しが多すぎます（{_tool_calls_total} 回）')
                    _cancel_think_k2()
                    try:
                        await sink.send(f'🛑 中断しました（暴走ガード: {_why}）{_iid_krea2()}')
                    except Exception:
                        pass
                    break
                if _over_limit:
                    try:
                        await sink.send(f'⚠️ ツール呼び出しが多すぎたため先頭 4 件のみ実行します（生成は優先的に残します）{_iid_krea2()}')
                    except Exception:
                        pass
                _tc_entries = []
                for _ci, _call in enumerate(parsed_calls):
                    # 【2026-09-06】hop/call だけだと 1 hop 1 call のターンが全部 _0_0 になり、
                    #   履歴に複数ターン残ると同一 tool_call_id が重複する（実機の 3 チャンネル全部で発生）。
                    #   プロセスを跨いでも衝突しないよう time 由来の連番を足す。
                    _tc_seq = (globals().get('_krea2_tc_seq') or int(time.time())) + 1
                    globals()['_krea2_tc_seq'] = _tc_seq
                    _tc_id = f'krea2_{channel_id}_{_tc_seq}_{_hop}_{_ci}'
                    _tc_entries.append({'id': _tc_id, 'type': 'function', 'function': {
                        'name': _call.get('name', ''), 'arguments': json.dumps(_call.get('arguments', {}), ensure_ascii=False)}})
                _amsg = {'role': 'assistant', 'content': visible_text or None, 'tool_calls': _tc_entries}
                hist.append(_amsg)

                for _ci, _call in enumerate(parsed_calls):
                    _name = _call.get('name', '')
                    _args = _call.get('arguments', {})
                    # 【2026-08-17 P3】json.loads は配列・文字列・数値も返しうる。dict 以外だと
                    #   以降の _args.get(...) が AttributeError でターンごと落ちるので握り潰す。
                    if not isinstance(_args, dict):
                        _args = {}
                    _tc_id = _tc_entries[_ci]['id']
                    _tools_used.append(_name or '(無名)')   # D-1: 5 周警告で「何に hop を使ったか」を出すため

                    if _name == 'generate_krea2' and _gen_calls < 1:
                        # 【2026-08-17 P3】型正規化を必ず通す。旧実装は素通しで、prompt_pool が
                        #   文字列だと `for _p in _ppool` が 1 文字ずつ回り最大 200 枚のゴミを
                        #   GPU で焼き続ける事故になっていた（_krea2_norm_prompt_pool 参照）。
                        _prompt = _krea2_norm_prompt(_args.get('prompt'))
                        _ppool = _krea2_norm_prompt_pool(_args.get('prompt_pool'))
                        if not _prompt and not _ppool:
                            # prompt / prompt_pool 両方欠落 → 生成スロットを消費せずエラーを返し自己修正させる
                            # D-1: 無音だと「hop だけ消えて何も起きない」に見えるので 1 行出す
                            _cancel_think_k2()
                            try:
                                await sink.send('⚠️ 生成の指示が空でした（prompt 未設定）。組み立て直しています…')
                            except Exception:
                                pass
                            hist.append({'role': 'tool', 'tool_call_id': _tc_id,
                                         'content': '❌ prompt か prompt_pool のどちらかを指定してください（両方欠落）。'})
                            continue
                        _gen_calls += 1
                        # 【2026-08-17 F7】ここまで来た＝実際に生成へ入るので、peek したシチュを使用済みにする。
                        #   （注入しただけで生成に至らなかったターンではストックを消費しない）
                        if _scene_pick_pending and _scene_pick_char:
                            try:
                                await asyncio.to_thread(_scene_pool_commit, _scene_pick_char, _scene_pick_pending)
                            except Exception:
                                pass
                            _scene_pick_pending = None
                        _scene = _args.get('scene_type', 'solo')
                        _w = _safe_int(_args.get('width'), 1024)
                        _h = _safe_int(_args.get('height'), 1280)
                        # ── 解像度ガード（2026-08-09）: LLM が勝手に正方形/巨大サイズを渡す事故を物理遮断 ──
                        # ユーザーがサイズ/形状を明示していない限り既定の縦長 1024x1536 を強制。明示時も 512-2048 にクランプ。
                        # 【2026-08-17 F8】比率指定（16:9 等）と「ワイド/横に」が語彙に無く、
                        #   「16:9で作って」が無言で縦長に矯正されていた（Discord に何も出ない）。
                        _size_kw = re.search(
                            r'(\d{3,4}\s*[xX×]\s*\d{3,4}|\d{1,2}\s*[:：]\s*\d{1,2}|正方形|スクエア|横長|縦長|横向き|ワイド|横に|解像度|画像サイズ|サイズを|高解像|square|landscape|portrait|resolution|aspect)',
                            user_text or '')
                        # 【2026-08-30】2 人が横に並ぶ行為シーンは縦枠が不利。サイズ未指定なら横長を既定にする。
                        _act_txt = str(_args.get('prompt') or '')
                        _pp_arg = _args.get('prompt_pool')
                        if isinstance(_pp_arg, (list, tuple)):
                            _act_txt += ' ' + ' '.join(str(x) for x in _pp_arg[:8])
                        _act_res = (_scene in ('oral', 'sex', 'lesbian')
                                    or _krea2_is_act_scene(_act_txt, user_text))
                        # SNS フィード前提: 通常 4:5 / 行為は 2 体を収める幅が要るので 1:1。
                        #   横長は X・Instagram の縦フィードで切れるので使わない。
                        _dw, _dh = ((1024, 1024) if _act_res else (1024, 1280))
                        if not _size_kw:
                            if (_w, _h) != (_dw, _dh):
                                # 【F8】無言で矯正しない（「16:9で頼んだのに縦で出る」の原因が見えない）
                                _why = '行為シーンなので横長' if _act_res else '既定'
                                print(f'  [解像度ガード] LLM 指定 {_w}x{_h} → {_why} {_dw}x{_dh} に強制（ユーザー未指定）')
                                try:
                                    await sink.send(
                                        f'📐 サイズ指定が無かったので{_why} {_dw}x{_dh} で生成します'
                                        f'（LLM は {_w}x{_h} を指定）。変えたい場合は「16:9で」「縦で」等と明示してください。')
                                except Exception:
                                    pass
                            _w, _h = _dw, _dh
                        else:
                            _w = max(512, min(2048, _w))
                            _h = max(512, min(2048, _h))
                        # 【2026-09-03】向き指定は if/else の【外】で最後に強制する。
                        #   ここを else（_size_kw が立ったとき）の中に置くと、_size_kw の語彙に無い
                        #   「縦で」が not _size_kw 側へ行き、行為シーン既定の横長に潰される（実機で発生）。
                        #   数値/比率の明示が無いときだけ向きを入れ替える（画素数は保つ）。
                        _ut_o = user_text or ''
                        _num_size = re.search(r'\d{3,4}\s*[xX\u00d7]\s*\d{3,4}|\d{1,2}\s*[:\uff1a]\s*\d{1,2}', _ut_o)
                        _ori = None
                        if not _num_size:
                            if re.search(r'(\u6b63\u65b9\u5f62|\u30b9\u30af\u30a8\u30a2|square)', _ut_o, re.I):
                                _ori = 'square'
                            elif re.search(r'(\u7e26\u9577|\u7e26\u5411\u304d|\u7e26\u30b5\u30a4\u30ba|\u7e26\u3067|\u7e26\u306b|\u7e26\u306e|portrait|vertical)', _ut_o, re.I):
                                _ori = 'portrait'
                            elif re.search(r'(\u6a2a\u9577|\u6a2a\u5411\u304d|\u30ef\u30a4\u30c9|landscape|horizontal)', _ut_o, re.I):
                                _ori = 'landscape'
                        if _ori:
                            _bw, _bh = _w, _h
                            if _ori == 'portrait' and _w > _h:
                                _w, _h = _h, _w
                            elif _ori == 'landscape' and _w < _h:
                                _w, _h = _h, _w
                            elif _ori == 'square' and _w != _h:
                                _w = _h = max(_w, _h)
                            if (_bw, _bh) != (_w, _h):
                                _lbl = {'portrait': '\u7e26', 'landscape': '\u6a2a\u9577', 'square': '\u6b63\u65b9\u5f62'}[_ori]
                                print(f'  [\u89e3\u50cf\u5ea6\u30ac\u30fc\u30c9] \u5411\u304d\u6307\u5b9a {_lbl} \u306b\u5408\u308f\u305b {_bw}x{_bh} \u2192 {_w}x{_h}')
                                try:
                                    await sink.send(
                                        f'\U0001f4d0 \u300c{_lbl}\u300d\u6307\u5b9a\u306b\u5408\u308f\u305b\u3066 {_w}x{_h} \u306b\u3057\u307e\u3057\u305f\uff08LLM \u306f {_bw}x{_bh} \u3092\u6307\u5b9a\uff09')
                                except Exception:
                                    pass
                        # 確定配分モード: prompt_pool の各要素を count_per_prompt 枚ずつ（cpp<=0 は各1枚）
                        _cpp = _safe_int(_args.get('count_per_prompt'), 0)
                        if _ppool:
                            if _cpp <= 0:
                                _cpp = 1
                            _prompt_jobs = [str(_p) for _p in _ppool for _ in range(_cpp)]
                        else:
                            _count = max(1, min(200, _safe_int(_args.get('count'), 1)))
                            _prompt_jobs = [_prompt] * _count
                        # 【2026-08-17 G2-5】旧実装は 200 枚超を無言で切り捨てていた
                        if len(_prompt_jobs) > 200:
                            try:
                                await sink.send(
                                    f'⚠️ 上限のため {len(_prompt_jobs)} 枚 → 200 枚に減らしました'
                                    '（残りは次のターンで指示してください）')
                            except Exception:
                                pass
                        _prompt_jobs = _prompt_jobs[:200]
                        _total_k2 = len(_prompt_jobs)
                        try:   # P5b: 実際にキューへ入れた枚数
                            _st_g = _chat_stats_by_ch.get(channel_id)
                            if isinstance(_st_g, dict):
                                _st_g['queued'] = _st_g.get('queued', 0) + _total_k2
                        except Exception:
                            pass

                        # 【prompt 可視化 2026-07-04】WF へ渡る LLM 生成 prompt（年齢/顔/photoreal アンカー注入前）をスポイラー表示。/tune krea2_show_prompt 0 でオフ。
                        try:
                            _show_pr = int(float(_get_effective_tuning(channel_id).get('krea2_show_prompt', 1)))
                        except Exception:
                            _show_pr = 1
                        if _show_pr:
                            try:
                                if _ppool:
                                    _plines = [f'{_pi+1}. {str(_pp)}' for _pi, _pp in enumerate(_ppool)]
                                    _pv = f'🅿️ prompt_pool（{len(_ppool)}件・各{_cpp}枚）:\n' + '\n'.join(_plines)
                                else:
                                    _pv = f'🅿️ prompt（×{_total_k2}）:\n{_prompt}'
                                # LoRA スタック適用状態を可視化（選択+ファイル実在で確定表示。効いてるか分からない問題の解消）
                                _fl_stack = _krea2_channel_loras(channel_id)
                                if _fl_stack:
                                    _fl_lines = []
                                    _lora_sum = 0.0
                                    for _fs in _fl_stack:
                                        _fb = _fs['file'].rsplit('/', 1)[-1]
                                        _ex = os.path.exists(os.path.join(_LORA_DIR_LOCAL, _fs['file']))
                                        _tg = _krea2_resolve_face_trigger(_fs) or '(なし)'
                                        try:
                                            _lora_sum += float(_fs.get('strength', 0.8))
                                        except Exception:
                                            pass
                                        _fl_lines.append(f'{_fb} (強度{_fs.get("strength", 0.8)}, trig:{_tg})' + ('' if _ex else ' ⚠️欠落'))
                                    _pv += f'\nLoRA チェーン（{len(_fl_stack)}枚）: ' + ' → '.join(_fl_lines)
                                    # LoRA 過積みは Krea2 破綻の主因 → 合計強度/本数が高いとき警告（silent クランプはせず明示強度は尊重）
                                    if _lora_sum > 2.0 or len(_fl_stack) > 3:
                                        _pv += f'\n⚠️ 合計強度 {_lora_sum:.1f}（{len(_fl_stack)}枚）＝高い＝破綻しやすい。/lora_clear か強度↓推奨'
                                    # 顔LoRA中に turbo 以外（理想顔/量子化）ckpt だと本人性が弱まる → 誘導ヒント（表示のみ）
                                    _cur_ckpt = (_get_krea2_checkpoint(channel_id) or globals().get('_KREA2_MODEL', '') or '').lower()
                                    if 'turbo' not in _cur_ckpt:
                                        _pv += '\n💡 顔LoRA中: 似が弱いなら /checkpoint krea2_turbo_fp8_scaled + /tune krea2_face_strength 1.3 + /tune krea2_fd_preserve_face 1'
                                else:
                                    _pv += '\nLoRA: なし'
                                # 【2026-08-16 B-7】WF 投入前に落とす肌の艶語をプレビュー表示（生成側と同じ純関数で判定）
                                _gl_fn = globals().get('_krea2_strip_gloss')
                                if callable(_gl_fn):
                                    _gl_seen = []
                                    for _gp in (_ppool if _ppool else [_prompt]):
                                        try:
                                            for _gw in _gl_fn(_gp)[1]:
                                                if _gw.lower() not in [_s.lower() for _s in _gl_seen]:
                                                    _gl_seen.append(_gw)
                                        except Exception:
                                            pass
                                    if _gl_seen:
                                        _pv += '\n🧽 艶語を除去: ' + ', '.join(_gl_seen[:8])
                                # 【修正3 2026-08-19】写真品質（仕上げ句）の適用状態を 1 行可視化（tuning ベース＝生成前に表示）。
                                try:
                                    _eff_fin = _get_effective_tuning(channel_id)
                                    _idol_fin = int(float(_eff_fin.get('krea2_idol', 0)))
                                    _pr_fin = int(float(_eff_fin.get('krea2_photoreal', 1)))
                                    _pv += ('\n✅ 写真品質: 仕上げ句 ' + ('ON' if _pr_fin else 'OFF')
                                            + '（' + ('アイドル' if _idol_fin else 'フォトリアル') + ', krea2_idol=' + str(_idol_fin) + ' / krea2_photoreal=' + str(_pr_fin) + '）')
                                except Exception:
                                    pass
                                await sink.send('||' + _pv.replace('||', '│')[:1880] + '||')
                            except Exception:
                                pass

                        _cancel_think_k2()   # D-4: これ以降は生成進捗が出るので「考え中」は不要
                        if visible_text:
                            await sink.send(visible_text[:1900] + _iid_krea2())
                        else:
                            # 【2026-07-01】native FC(grok)は tool_call 時に content を空にしがち → 無言で画像だけ出る体感を防ぐ一言。
                            await sink.send(f'🎨 生成するね（{_total_k2}枚）！{_iid_krea2()}')

                        # P5-10（2026-08-17）: 初回だけ発生する 10-20GB のローカル展開を先に告知する
                        #   （コピーは worker thread 内で走るため、始まってからでは Discord に出せない）
                        await _krea2_notify_materialize(sink, _get_krea2_checkpoint(channel_id))

                        _results = []
                        _fail_streak = 0
                        _transient_streak = 0  # 一過性エラー（timeout/接続断）の連続回数（恒久失敗の _fail_streak とは別勘定）
                        _fatal_abort = False   # 致命的連続失敗でバッチ中断したか（True なら生成スロットを返さず hop ループを止める）
                        for _gi, _pj in enumerate(_prompt_jobs):
                            # ── P0-1（2026-08-16）: 協調中断チェックポイント（生成バッチ） ──
                            #   ここまでに生成済みの _results は捨てず、後処理（レビュー/保存）へ流す。
                            if _abort_requested_krea2(channel_id):
                                _fatal_abort = True
                                if not _abort_notified:
                                    _abort_notified = True
                                    try:
                                        await sink.send(
                                            f'🛑 中断しました（{len(_results)}/{_total_k2} 枚まで生成済み）。')
                                    except Exception:
                                        pass
                                break
                            try:
                                _res = await asyncio.to_thread(
                                    generate_krea2_discord, _pj, width=_w, height=_h, allow_gloss=_krea2_user_wants_gloss(user_text), user_text=user_text, ref_image_path=_krea2_resolve_ref_image(channel_id),
                                    scene_type=_scene,
                                    face_lora=_krea2_channel_loras(channel_id),
                                    tuning=_get_effective_tuning(channel_id),
                                    ckpt_override=_get_krea2_checkpoint(channel_id)
                                )
                                _results.append(_res)
                                _fail_streak = 0
                                _transient_streak = 0
                                await asyncio.to_thread(add_good_example_krea2, _pj, _scene)
                                # 進捗報告（大量生成で「止まった」と誤解されないよう定期送信）
                                _done = _gi + 1
                                if _total_k2 > 1 and (
                                        _done == _total_k2
                                        or (_total_k2 < 50 and _done % 10 == 0)
                                        or (_total_k2 >= 50 and _done % 20 == 0)):
                                    try:
                                        await sink.send(f'⏳ {_done}/{_total_k2} 枚 完了')
                                    except Exception:
                                        pass
                            except Exception as _gen_err:
                                print(traceback.format_exc(), flush=True)
                                try:   # Phase 1-c: 失敗をログに残す
                                    _st_f = _chat_stats_by_ch.get(channel_id)
                                    if isinstance(_st_f, dict):
                                        _st_f['gen_fail'] = _st_f.get('gen_fail', 0) + 1
                                        _st_f.setdefault('gen_err', type(_gen_err).__name__ + ': ' + str(_gen_err)[:200])
                                except Exception:
                                    pass
                                # 一過性（ComfyUI コールドロード中の応答待ち/接続断）は恒久失敗として数えず次の枚へ。
                                # watchdog(信頼#A) が必要なら ComfyUI を再起動し、次の投入で回復する（2026-08-15 C-4）。
                                _is_transient = isinstance(_gen_err, (requests.exceptions.Timeout,
                                                                      requests.exceptions.ConnectionError,
                                                                      TimeoutError))
                                if _is_transient:
                                    _transient_streak += 1
                                    try:
                                        await sink.send(f'⏳ ComfyUI 応答待ちで失敗 [{_gi+1}/{_total_k2}]（コールドロード中の可能性）。継続します…')
                                    except Exception:
                                        pass
                                    # 応答なしが延々続く場合（5 連続）は無限 900s 待ちを避けて中断。
                                    # 【2026-08-16 E7】旧条件は `not _results and ...` ＝ 1 枚でも成功していると
                                    # 永久に中断せず、最大 200 通の「⏳ ComfyUI 応答待ち」を投げ続けていた。
                                    # 成功の有無に関わらず打ち切り、それまでの _results は後処理へ流す。
                                    if _transient_streak >= 5:
                                        _fatal_abort = True
                                        try:   # Phase 1-c: 中断理由をログに残す
                                            _st_a = _chat_stats_by_ch.get(channel_id)
                                            if isinstance(_st_a, dict):
                                                _st_a['abort'] = 'transient'
                                        except Exception:
                                            pass
                                        try:
                                            _done_note_t = f'{len(_results)} 枚成功済み・' if _results else ''
                                            await sink.send(f'❌ ComfyUI が応答しない状態が続いたのでバッチを中断しました（{_done_note_t}自動再起動を待って再度お試しください）。')
                                        except Exception:
                                            pass
                                        break
                                    continue
                                _transient_streak = 0
                                _fail_streak += 1
                                try:
                                    await sink.send(f'Krea2 生成失敗 [{_gi+1}/{_total_k2}]: {str(_gen_err)[:400]}')
                                except Exception:
                                    pass
                                # 同一 WF/モデルを使うバッチの連続失敗＝以降も失敗し続ける（モデル未配置/ノード欠落/OOM/ディスク枯渇）。
                                # 初動全滅は 2 連続、成功後の途中失敗（例: ディスク満杯で SaveImage 全滅）は 3 連続で打ち切る
                                # （2026-07-16 実機: 39 枚成功後にディスク枯渇 → 旧条件 `not _results` が効かず同一エラーを 60 連投した）。
                                if _fail_streak >= (2 if not _results else 3):
                                    _fatal_abort = True
                                    try:   # Phase 1-c: 中断理由をログに残す
                                        _st_a = _chat_stats_by_ch.get(channel_id)
                                        if isinstance(_st_a, dict):
                                            _st_a['abort'] = 'failstreak'
                                    except Exception:
                                        pass
                                    try:
                                        _done_note = f'{len(_results)} 枚成功済み・' if _results else ''
                                        await sink.send(
                                            f'❌ Krea2 生成が {_fail_streak} 回連続で失敗したのでバッチを中断しました（{_done_note}{_total_k2} 枚予定）。'
                                            'モデル未配置 / ノード欠落 / VRAM 不足 / ディスク容量不足 のいずれかが原因です。'
                                            '上のエラー内容を確認してね（同じ原因で失敗し続けるため以降はリトライしません）。')
                                    except Exception:
                                        pass
                                    break

                        # 顔LoRA ファイル欠落を 1 バッチにつき 1 回だけ警告（トリガーだけ入って LoRA が未適用の状態を可視化）
                        try:
                            _fls = next((r.get('face_lora_status') for r in _results if r.get('face_lora_status')), None)
                            if _fls and _fls.get('reason') == 'file_not_found':
                                await sink.send('⚠️ 顔LoRA が ComfyUI/models/loras/krea2/ に見つからず未適用でした（Bridge cell2 の再実行で Drive から配置されます）')
                        except Exception:
                            pass
                        # FaceDetailer 未適用（ノード/モデル欠落）を可視化（無言 skip をやめる。2026-08-15 C-5）
                        try:
                            _fds = next((r.get('fd_status') for r in _results if r.get('fd_status')), None)
                            if _fds and not _fds.get('applied') and _fds.get('reason') in ('node_missing', 'model_missing'):
                                _fdmsg = 'FaceDetailer ノード未導入' if _fds['reason'] == 'node_missing' else 'face_yolov8m.pt 未配置'
                                await sink.send(f'ℹ️ {_fdmsg}のため顔補正（FaceDetailer）なしで生成しました（setup 再実行で有効化可）')
                        except Exception:
                            pass
                        # 【2026-08-17 E2】strength>0 なのにファイルが無く未適用だった LoRA を可視化
                        #   （旧実装は完全に無通知で「/tune は成功と返るのに絵が変わらない」の原因だった）
                        try:
                            _lsk = next((r.get('lora_skipped') for r in _results if r.get('lora_skipped')), None)
                            if _lsk:
                                _lines = [f"　• {_x.get('file')} (/tune {_x.get('tune_key')} = {_x.get('strength')})" for _x in _lsk[:4]]
                                _hdr = '⚠️ 次の LoRA は strength>0 ですがファイルが見つからず**未適用**でした:'
                                _tail = '（ComfyUI/models/loras/krea2/ に配置、または Bridge cell2 を再実行してください）'
                                await sink.send(chr(10).join([_hdr] + _lines + [_tail]))
                        except Exception:
                            pass
                        # ckpt を Drive symlink → ローカル実体化したことを可視化（初回だけ遅い理由の説明）
                        try:
                            _cmz = next((r.get('ckpt_materialized') for r in _results if r.get('ckpt_materialized')), None)
                            if _cmz:
                                await sink.send(f'📦 初回のみモデル（{_cmz}）をローカル展開しました（次回から高速）')
                        except Exception:
                            pass
                        # 【2026-08-17 E4】ローカル実体化の失敗を通知（Drive 直読みのまま＝生成が極端に遅くなる原因）
                        try:
                            _mzf = next((r.get('materialize_fail') for r in _results if r.get('materialize_fail')), None)
                            if _mzf:
                                _rsn = {'symlink_broken': 'Drive 上の元ファイルが見つかりません',
                                        'low_disk': f"空き容量不足（残 {_mzf.get('free_gb')} GB）",
                                        'copy_failed': f"コピー失敗: {_mzf.get('error')}"}.get(_mzf.get('reason'), _mzf.get('reason'))
                                await sink.send(f"⚠️ モデル（{_mzf.get('name')}）をローカル展開できず Drive 直読みで生成しました"
                                                   f"→ {_rsn}。この状態だと 1 枚に十数分かかることがあります。")
                        except Exception:
                            pass

                        if not _results and not _fatal_abort:
                            # 回復可能な全滅（LLM の引数ミス等）→ 消費した生成スロットを返し同一ターンで自己修正させる。
                            # ※ 致命的連続失敗（_fatal_abort）は同じ原因で必ず再失敗するため、スロットは返さない。
                            #    これで _gen_calls>=1 のまま → hop ループが素直に break し「5 周超えました」誤警告もリトライも起きない。
                            _gen_calls -= 1
                            try:
                                await sink.send(f'⚠️ Krea2: {_total_k2} 枚すべて生成に失敗しました。上のエラー内容を確認してね。')
                            except Exception:
                                pass

                        if _results:
                            # 【2026-08-17 E13】修正指示（「背景変えて」等）を有効にする時間窓の起点を記録。
                            # これが無いと _has_recent_gen() は履歴依存＝一度生成したチャンネルで永久に True だった。
                            try:
                                _last_gen_at_by_channel[channel_id] = time.time()
                            except Exception:
                                pass

                        if _results:
                            # Z-Image と同じく後処理パイプライン（検品→スワイプレビュー→approved 保存）を最後まで通す。
                            # silent except → 生ファイル直送の bypass は復活させない（bypass すると Krea2 だけフォルダ分けが無効化される）。
                            try:
                                await _krea2_after_generate(sink, channel_id, _results)
                            except Exception as _pe:
                                await sink.send(f'⚠️ Krea2 後処理（検品/保存）でエラー: {str(_pe)[:400]}')

                        if _results and not visible_text:
                            await sink.send('できたよ！上に貼った画像チェックしてみてね 🎨 気になるとこあれば言って。')

                        if _results:
                            if _ppool:
                                _echo = f'生成完了: {len(_results)} 枚 / prompt_pool {len(_ppool)}件 先頭= "{str(_ppool[0])[:200]}"'
                            else:
                                _echo = f'生成完了: {len(_results)} 枚 / prompt= "{str(_prompt)[:200]}"'
                            if _fatal_abort:
                                _echo += (f'（ユーザーの中断要求で {_total_k2} 枚予定を途中で停止）'
                                          if _abort_requested_krea2(channel_id)
                                          else f'（連続失敗のため {_total_k2} 枚予定を途中で中断）')
                        else:
                            _echo = f'生成失敗: 0/{_total_k2} 枚（エラーは Discord 参照）'
                        hist.append({'role': 'tool', 'tool_call_id': _tc_id, 'content': _echo})
                    elif _name == 'ask_clarification':
                        # 【2026-08-17 P2】旧実装は _q が空でも「質問送信済み」を返していた＝
                        #   Discord は無言なのに LLM は「返答待ち」で止まる（無音ターンの原因）。
                        _q = _krea2_norm_prompt(_args.get('question'))
                        if not _q:
                            hist.append({'role': 'tool', 'tool_call_id': _tc_id,
                                         'content': '❌ question が空のため質問は送信されていません。'
                                                    '聞きたいことを question に入れて呼び直すか、質問せず実行してください。'})
                        else:
                            _sent_q = False
                            try:
                                await sink.send(_q[:1900])
                                _sent_q = True
                            except Exception as _qe:
                                _q_err = str(_qe)[:200]
                            hist.append({'role': 'tool', 'tool_call_id': _tc_id,
                                         'content': ('質問送信済み。ユーザーの返答を待つこと。' if _sent_q
                                                     else f'❌ 質問の送信に失敗しました（ユーザーには届いていません）: {_q_err}')})
                    elif _name == 'set_tuning':
                        _k = str(_args.get('key', ''))
                        _v = _args.get('value', 0)
                        try:
                            # 【2026-08-16 hotfix】_set_tuning の戻り値を必ず見る。旧実装は戻り値を捨てて
                            # 無条件に「設定しました」と Discord/LLM に返していたため、存在しないキー
                            # （例 krea2_turbo_2pass_2pass_...）でも成功と誤報 → LLM が「効かない」と思って
                            # キーを変えながら無限に再試行する暴走ループの原因になっていた（実機で発生）。
                            _res_t = _set_tuning(channel_id, _k, float(_v))
                            _ok_t = not str(_res_t).startswith('❌')
                            if _ok_t:
                                _mark_session_dirty()
                            _cancel_think_k2()
                            # 【2026-08-17 P2】成功時も _set_tuning の戻り値をそのまま流す。
                            #   旧実装は「要求値」を返していたため、範囲外要求（例 krea2_steps=40 → 実際は 20）
                            #   でも「40 に設定しました」と嘘を返し、LLM が「設定したのに効かない」と誤認していた。
                            #   失敗時の有効キー一覧は長い（40 キー超）ので途中で切らない。
                            try:
                                await sink.send((f'⚙️ {_res_t}' if _ok_t
                                                    else f'⚠️ 設定できないキーです: {_k}')[:1900])
                            except Exception:
                                pass
                            hist.append({'role': 'tool', 'tool_call_id': _tc_id,
                                         'content': str(_res_t)[:1200]})
                        except Exception as _e:
                            _cancel_think_k2()
                            try:
                                await sink.send(f'⚠️ 設定変更に失敗: {_k} ({str(_e)[:150]})')
                            except Exception:
                                pass
                            hist.append({'role': 'tool', 'tool_call_id': _tc_id,
                                         'content': f'tuning エラー: {_e}'})
                    elif _name == 'bulk_save':
                        # base cell5 の共有 _bulk_save(channel_id) を直接呼ぶ。
                        # 選択済み画像を approved/{投稿セット名}/ フォルダへ保存し、自動学習フックも内包する。
                        _sel = _selection_by_channel.get(channel_id, set())
                        if _sel:
                            try:
                                _res_bs = await _bulk_save(channel_id)
                                _lines_bs = [f'✅ {_res_bs["ok_count"]}/{len(_sel)} 枚を保存しました']
                                if _res_bs.get('album'):
                                    _lines_bs.append(f'📦 投稿セット: {_res_bs["album"]}')
                                for _v, _paths in _res_bs.get('saved_by_variant', {}).items():
                                    _d = os.path.dirname(_paths[0]) if _paths else ''
                                    _lines_bs.append(f'　• {_v}: {len(_paths)} 枚 → `{_d}`')
                                if _res_bs.get('fail_count'):
                                    _lines_bs.append(f'⚠️ {_res_bs["fail_count"]} 枚失敗')
                                if _res_bs.get('errors'):
                                    _lines_bs.append('\n'.join(_res_bs['errors'][:5]))
                                await sink.send('\n'.join(_lines_bs))
                                # 【2026-08-17 P2】失敗枚数・エラーを hist にも載せる。
                                #   旧実装は「保存完了: N 枚」だけを返し、Discord にしか出ない失敗を
                                #   LLM が知らないまま「全部保存できた」と要約していた。
                                _bs_msg = f'保存完了: {_res_bs.get("ok_count", 0)}/{len(_sel)} 枚'
                                if _res_bs.get('fail_count'):
                                    _bs_msg += f' / ❌ 失敗 {_res_bs["fail_count"]} 枚'
                                if _res_bs.get('errors'):
                                    _bs_msg += ' / エラー: ' + ' | '.join(str(_x)[:120] for _x in _res_bs['errors'][:3])
                                hist.append({'role': 'tool', 'tool_call_id': _tc_id, 'content': _bs_msg[:1200]})
                            except Exception as _e:
                                try:
                                    await sink.send(f'⚠️ 一括保存に失敗しました: {str(_e)[:300]}')
                                except Exception:
                                    pass
                                hist.append({'role': 'tool', 'tool_call_id': _tc_id,
                                             'content': f'❌ bulk_save エラー（保存されていません）: {str(_e)[:400]}'})
                        else:
                            hist.append({'role': 'tool', 'tool_call_id': _tc_id,
                                         'content': '選択画像なし'})
                    elif _name == 'show_selection':
                        _sel = _selection_by_channel.get(channel_id, set())
                        _pending_ch = [s for s, info in _pending_images.items()
                                       if info.get('channel_id') == channel_id]
                        _msg = f'選択: {len(_sel)}/{len(_pending_ch)} 枚'
                        if _sel:
                            _msg += '\n選択中: ' + ', '.join(sorted(_sel)[:20])
                        _cancel_think_k2()
                        try:
                            await sink.send(f'🔎 選択状況: {len(_sel)}/{len(_pending_ch)} 枚')   # D-1: 無音 hop の可視化
                        except Exception:
                            pass
                        hist.append({'role': 'tool', 'tool_call_id': _tc_id, 'content': _msg})
                    elif _name == 'select_matching':
                        # 【2026-08-17 P2】_llm_select_matching は内部で `except: return []` のため、
                        #   API エラーと「0 件マッチ」が呼び出し側から区別できない。母数（pending 枚数）を
                        #   併記して、0 件がエラー由来かもしれないことを LLM に正直に伝える。
                        _criteria = _krea2_norm_prompt(_args.get('criteria'))
                        if _criteria:
                            try:
                                _pend_n = 0
                                try:
                                    _pend_n = len(_get_pending_in_channel(channel_id))
                                except Exception:
                                    pass
                                _matched = await _llm_select_matching(channel_id, _criteria)
                                await _refresh_status(sink)
                                _sm_msg = f'選択完了: {len(_matched)} 枚マッチ（対象 {_pend_n} 枚）'
                                if not _matched:
                                    _sm_msg += ('。0 件は「該当なし」か「判定 LLM のエラー」のどちらかで区別できません。'
                                                if _pend_n else '。そもそも選択対象の画像がありません。')
                                    _sm_msg += ' 同じ条件で呼び直さず、ユーザーに確認してください。'
                                hist.append({'role': 'tool', 'tool_call_id': _tc_id, 'content': _sm_msg})
                            except Exception as _e:
                                hist.append({'role': 'tool', 'tool_call_id': _tc_id,
                                             'content': f'❌ select_matching エラー（何も選択されていません）: {str(_e)[:300]}'})
                        else:
                            hist.append({'role': 'tool', 'tool_call_id': _tc_id,
                                         'content': '❌ criteria が空です（何も選択されていません）。条件を入れて呼び直してください。'})
                    elif _name == 'set_checkpoint':
                        # 【2026-08-17 P2】旧実装は `except ValueError` だけを捕まえていたため、
                        #   それ以外の例外では tool 結果が append されず「呼んだのに何も返らない」＝
                        #   LLM が同じ呼び出しを繰り返す穴になっていた。全例外を捕捉し必ず結果を返す。
                        _ck_name = _krea2_norm_prompt(_args.get('name'))
                        try:
                            _set_krea2_checkpoint(channel_id, _ck_name)
                            _mark_session_dirty()
                            _cancel_think_k2()
                            try:
                                await sink.send(f'🎨 チェックポイントを {_ck_name} に切り替えました')   # D-1: 無音 hop の可視化
                            except Exception:
                                pass
                            hist.append({'role': 'tool', 'tool_call_id': _tc_id,
                                         'content': f'Krea2 チェックポイントを {_ck_name} に切り替えました。'})
                        except Exception as _ve:
                            _cancel_think_k2()
                            try:
                                await sink.send(f'⚠️ チェックポイント切替に失敗: {str(_ve)[:300]}')
                            except Exception:
                                pass
                            hist.append({'role': 'tool', 'tool_call_id': _tc_id,
                                         'content': f'❌ チェックポイントは切り替わっていません（引き続き従来の設定で生成されます）: {str(_ve)[:600]}'})
                    elif _name == 'add_scene_ideas':
                        # シチュ・ストックに新規シチュを追加（重複排除・FIFO 120）。生成はしない。
                        try:
                            _new = _args.get('scenes') or []
                            if isinstance(_new, str):
                                _new = [x for x in re.split(r'[\n;；]+', _new) if x.strip()]
                            _sc_char = _scene_char_key(channel_id)
                            _added, _tot = await asyncio.to_thread(_scene_pool_add, _sc_char, _new)
                            _st = await asyncio.to_thread(_scene_pool_status, _sc_char)
                            await sink.send(f'💡 シチュ・ストックに {_added} 件追加（重複除外後）。現在 {_tot} 件・未使用 {_st["unused"]} 件。')
                            hist.append({'role': 'tool', 'tool_call_id': _tc_id,
                                         'content': f'シチュ・ストックに {_added} 件追加（計 {_tot} 件）。おまかせ生成でこれらが土台に使われる。'})
                        except Exception as _se:
                            hist.append({'role': 'tool', 'tool_call_id': _tc_id,
                                         'content': f'シチュ追加エラー: {str(_se)[:200]}'})
                    elif _name == 'generate_krea2':
                        hist.append({'role': 'tool', 'tool_call_id': _tc_id,
                                     'content': '❌ 1ターン1生成のため 2 回目以降の generate_krea2 は skip。次ターンで指示してください。'})
                    else:
                        _cancel_think_k2()
                        try:
                            await sink.send(f'⚠️ 未知のツール `{_name}` が呼ばれました（無視します）')   # D-1: 無音 hop の可視化
                        except Exception:
                            pass
                        # 【2026-08-17 P2】名前だけ返すと LLM が別名（省略形・複合名）を作って再試行する。
                        #   有効なツール名を必ず添えて、推測リトライを構造的に止める。
                        hist.append({'role': 'tool', 'tool_call_id': _tc_id,
                                     'content': (f'❌ 不明ツール: {_name}（実行されていません）。'
                                                 f'有効なツールは次のみ: {", ".join(_KREA2_TOOL_NAMES)}。'
                                                 'これ以外の名前を創作せず、この一覧から選び直すか通常の文章で答えてください。')})

                if _gen_calls >= 1:
                    break
                # ── D-1（2026-08-16）: 生成に至らないツールだけで hop を消費した場合の早期打ち切り ──
                #   設定/確認ツールを LLM が延々呼び続けると、無音のまま 5 周＝数十分待たされて
                #   最後に「5 周を超えました」だけが出る（実機で 32 分）。
                # 【2026-08-17 E14】旧実装は「非生成 hop が通算 2 回」で打ち切っていたため、
                #   「設定 → 設定 → 生成」「checkpoint → tune → 確認 → 生成」のような正常な多段操作が
                #   生成に到達できなかった（grok は hop を分けがち）。
                #   → 打ち切り条件を「まったく同じ呼び出し（ツール名＋引数）が 2 hop 連続」に緩和する。
                #     degenerate loop（同じことを繰り返す）だけを止め、前進している多段は 5 hop まで許す。
                _hop_sig = '|'.join(sorted(
                    str(_c.get('name', '')) + ':' +
                    json.dumps(_c.get('arguments', {}), ensure_ascii=False, sort_keys=True)[:200]
                    for _c in parsed_calls))
                if _hop_sig and _hop_sig == _last_nongen_sig:
                    _nongen_hops += 1
                else:
                    _nongen_hops = 0
                    _last_nongen_sig = _hop_sig
                # Part B: ENABLE_RUNAWAY_GUARD=False なら中断しない（「設定を繰り返して画像が出ない」の解消）
                if _nongen_hops >= 1 and not globals().get('ENABLE_RUNAWAY_GUARD', True):
                    print('  [暴走ガード OFF] 同一 hop の反復を検知したが継続します')
                    _nongen_hops = 0
                    _last_nongen_sig = None
                elif _nongen_hops >= 1:
                    _cancel_think_k2()
                    try:
                        await sink.send(
                            '🛑 同じ設定・確認ツールの繰り返しを検知したので、いったんここで止めます。'
                            f'（呼ばれたツール: {", ".join(_tools_used[-6:])}）\n'
                            '画像がほしいときは「〇枚生成して」のように送ってね。' + _iid_krea2())
                    except Exception:
                        pass
                    break
                continue

            # ── tool_call 無し（parsed_calls 空。preamble の重複送信を防ぐためここで send 判定する） ──
            # ※ visible_text の送信は「リトライしない最終応答」のときだけ。リトライ時は history に積むのみ
            #   （Grok 既定化で「preamble だけ返して tool_call を出さない」と毎 hop preamble を送り同じ返事を繰り返す事故への対処）。
            if parse_errors:
                # tool_call の JSON 崩れ／閉じタグ欠落 — 黙らずユーザーに再試行を促し、壊れた user ターンを履歴から掃除。
                _ep = ' / '.join(parse_errors)[:300]
                _cancel_think_k2()
                await sink.send(f'⚠️ Krea2 の tool_call 出力が壊れています（もう一度送ってね）: {_ep}')
                if hist and hist[-1].get('role') == 'user':
                    hist.pop()
                break
            # 生成意図リトライ: preamble は Discord に出さず history に積んで強制リトライ。
            #   _gen_strong / _gen_kw_strong / _gen_num_re はループ前で計算済み（tool gating と共用・値は同一）。
            #   強  = 明示生成語 or 数量表現(漢数字含む) → _hop<2、native なら forced tool_choice
            #   bot コミット = visible_text の明示宣言（いくよ 等） → _hop==0。
            #   ※名詞シグナル（水着/おまかせ/エロ等）単独では nudge しない: 非明示メッセージは generate_krea2 を
            #     tools から外している＝「呼べないのに呼べ」と促すのは矛盾（頼んでないのに生成する対策と整合）。
            #   ※ D-5（2026-08-16）: 修正指示（_gen_edit＝修正語 AND 直近生成あり）でも nudge を出す。
            #     _gen_edit は tools に generate_krea2 を載せている（_explicit_gen）のに nudge 対象外だったため、
            #     「背景を海辺にして」等で LLM が本文だけ返すと再生成されずに終わっていた。
            #     ただし forced tool_choice は従来どおり _gen_strong / bot コミット限定（修正指示は強制まではしない）。
            _bot_commit = (_hop == 0 and bool(re.search(r'(いっとく|いくよ|いきます|生成する|生成しま|作るね|作っちゃう|出すね|いっちゃう)', visible_text or '')) and not _ask_turn)
            #   ★2026-09-06: _gen_soft / _gen_long が _gen_retry に入っておらず、上のコメントの
            #     「soft＝tools 掲載 + hop0 で 1 回 nudge のみ」が実装されていなかった（z_image 側には有る）。
            #     ＝「おまかせで5枚」「見せて」「ローアングルで」は本文だけ返ったら 0 枚で終わっていた。
            #     実測: hops>=3 のターンは 7/7 が生成ゼロ。forced は失敗率と無相関（6.1% vs 6.9%）
            #     ＝効くのは強制ではなく nudge。forced tool_choice には載せない（_force_gen_tool は据え置き）
            #     ＝「生成に到達しない」は直すが「勝手に生成する」は増やさない非対称を保つ。
            _gen_retry = ((_gen_strong or _gen_edit) and _hop < 2) or ((_bot_commit or _gen_soft or _gen_long) and _hop == 0)
            if _gen_calls == 0 and _gen_retry:
                # native forced は「強」か「bot コミット」のみ（forced は _explicit_gen＝強のときだけ create 側で有効化される）。
                _force_gen_tool = (_gen_strong or _bot_commit) and _native_fc_k2
                if visible_text:
                    hist.append({'role': 'assistant', 'content': visible_text})
                if _native_fc_k2:
                    _nudge = ('⚠️ いまの応答は本文だけで、画像は1枚も生成されていません（キューにも入っていない）。'
                              '生成の依頼なら今すぐ generate_krea2 ツールをネイティブのツール呼び出しで実行してください。'
                              'XML やテキストの「生成します」は無効です。')
                else:
                    _nudge = ('⚠️ いまの応答は本文だけで、画像は1枚も生成されていません。'
                              '生成の依頼なら同じ説明を繰り返さず、今すぐ generate_krea2 を厳密に '
                              '<tool_call>{"name":"generate_krea2","arguments":{...}}</tool_call> の形式で出力してください。本文は最大1行。')
                if not _gen_strong:
                    _nudge += ' 画像生成の依頼でない場合（雑談・質問・設定変更など）のみ、この指示は無視して普通に返答してください。'
                hist.append({'role': 'user', 'content': _nudge})
                continue
            # 最終応答（通常会話 or 生成意図が拾えなかった）→ ここで visible_text を 1 回だけ送る。
            _cancel_think_k2()
            if visible_text:
                hist.append({'role': 'assistant', 'content': visible_text})
                await sink.send(visible_text[:1900])
            else:
                # 空応答 — 黙って return しない（無反応に見えるのを防ぐ）。
                await sink.send('（Krea2 会話が空応答でした。もう一度メッセージを送ってね）')
                if hist and hist[-1].get('role') == 'user':
                    hist.pop()
            break
        else:
            # 5 hop すべてリトライで消費し、生成にも最終応答にも到達しなかった（本来の枯渇時のみ）
            # D-1: 何に hop を使ったのかを添えて、無音のまま原因不明で終わらないようにする（2026-08-16）
            _cancel_think_k2()
            try:
                _used_sum = ', '.join(_tools_used[-8:]) if _tools_used else 'なし（本文のみでツール未使用）'
                await sink.send(
                    f'⚠️ ツール呼び出しが 5 周を超えました。中断します。（呼ばれたツール: {_used_sum}）'
                    + _iid_krea2())
            except Exception:
                pass

        _cancel_think_k2()   # D-4: ターン終了時に必ず止める（遅延送信の残骸を残さない）
        if globals().get('_mark_session_dirty'):
            _mark_session_dirty()



# ---- ここから下は移植で足したもの（bridge_body.py には無い）----------------------------

_LLM_DEAD = set()          # 鍵が失効している provider（'xai' 等）
_LLM_PROBED = set()
_resolve_llm_verbatim = _resolve_llm   # bridge 逐語版（テストが元コードと突合する）


def _llm_key_alive(provider, model) -> bool:
    """鍵が実際に通るか 1 回だけ確かめる（8 トークン）。結果は覚える。"""
    if provider in _LLM_PROBED:
        return provider not in _LLM_DEAD
    _LLM_PROBED.add(provider)
    try:
        _llm_client(provider).chat.completions.create(
            model=model, max_tokens=4, messages=[{'role': 'user', 'content': 'ok'}])
        return True
    except Exception as e:
        if _is_auth_error(e):
            _LLM_DEAD.add(provider)
            print(f'[krea2_chat] {provider} の API キーが通りません（会話は別エンジンに切り替えます）: '
                  f'{str(e)[:160]}')
            return False
        return True          # 一時的な障害は「死んでいる」と決めつけない


def _is_auth_error(exc) -> bool:
    """鍵そのものが駄目なエラーか（一時的な障害と区別する）。"""
    s = str(exc).lower()
    return any(w in s for w in ('incorrect api key', 'invalid api key', 'invalid_api_key',
                                'unauthorized', 'authentication', 'api key provided',
                                'error code: 401'))


def note_llm_failure(provider, exc):
    """ターン中に鍵が弾かれたら覚えておく（次のターンから別エンジンへ）。"""
    if _is_auth_error(exc):
        _LLM_DEAD.add(provider)
        _LLM_PROBED.add(provider)


def _resolve_llm(channel_id: int):
    """bridge 版に「鍵が**失効**しているときも落ちる」を足したもの。

    bridge の _resolve_llm は「XAI_API_KEY が空なら hermes」しか見ていない。
    実機で鍵が失効したとき（2026-09-18 に発生）、会話が毎ターン 400 で落ちて画像が 1 枚も出なくなる。
    空と失効を同じに扱い、生きている方へ寄せる。どちらも死んでいれば bridge どおりの挙動に戻す。
    """
    key = _model_key_by_channel.get(channel_id, _DEFAULT_LLM_KEY)
    if key == 'grok' and XAI_API_KEY and not _llm_key_alive('xai', _LLM_REGISTRY['grok']['model']):
        if OPENROUTER_API_KEY:
            key = 'hermes'
    if key == 'hermes' and OPENROUTER_API_KEY and not _llm_key_alive(
            'openrouter', _LLM_REGISTRY['hermes']['model']):
        if XAI_API_KEY and 'xai' not in _LLM_DEAD:
            key = 'grok'
    if key == 'grok' and not XAI_API_KEY:
        key = 'hermes'
    spec = _LLM_REGISTRY[key]
    return _llm_client(spec['provider']), spec['model'], key, spec['label']


def llm_status() -> dict:
    """/health 用。どのエンジンが使えるか。"""
    return {'default': _DEFAULT_LLM_KEY,
            'grok': ('dead' if 'xai' in _LLM_DEAD else ('ok' if XAI_API_KEY else 'no_key')),
            'hermes': ('dead' if 'openrouter' in _LLM_DEAD else
                       ('ok' if OPENROUTER_API_KEY else 'no_key'))}
