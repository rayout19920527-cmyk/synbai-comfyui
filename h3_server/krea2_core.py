# -*- coding: utf-8 -*-
"""Krea2 画像生成コア（Discord 非依存・手で保守する）。

出自: C:/synbai/bridge_body.py（画像 Discord bot の稼働版）から tools/extract_krea2_core.py で
一度だけ切り出した。以後は **このファイルを直接編集する**（bot と生成器は Phase 5 で廃止）。

import しても ComfyUI は起動しないし 8188 も叩かない（_node_ok は初回呼び出しで遅延プローブする）。
Krea2 の ComfyUI(8188) を起こすのは gpu_broker の仕事。

**_build_krea2_wf / generate_krea2_discord は bridge_body.py と 1 バイト同じに保つこと。**
ここが変わると画質が変わる。変更したくなったら _tests/t_krea2_wf_golden.py を先に見ること。

設定:
  SYNBAI_H3_ROOT       配備ルート（既定 C:/synbai_h3）
  SYNBAI_KREA2_PATHS   Krea2 ComfyUI の local_paths.json（comfy_base を読む）
"""
from __future__ import annotations

# S1〜S8（bridge の cell1/cell4 由来）は os / re / requests をモジュール直下で使う。
# S9（Krea2 本体）の冒頭にも同じ import があるが、順序に依存しないようここでも入れておく。
import json as _json_h
import os
import os as _os_h
import re
import requests

_H3_ROOT = _os_h.environ.get('SYNBAI_H3_ROOT', 'C:/synbai_h3').replace('\\', '/')


def _load_json(path):
    try:
        with open(path, encoding='utf-8') as f:
            return _json_h.load(f)
    except Exception:
        return {}


def _krea2_paths_file():
    """Krea2 ComfyUI の起動情報。gpu_broker と同じ探索順（移行期は旧 bot の設定も見る）。"""
    for p in (_os_h.environ.get('SYNBAI_KREA2_PATHS'),
              _H3_ROOT + '/local_paths_krea2.json',
              'C:/synbai/local_paths.json'):
        if p and _os_h.path.exists(p):
            return p
    return _H3_ROOT + '/local_paths_krea2.json'


_K2_LP = _load_json(_krea2_paths_file())
_H3_LP = _load_json(_H3_ROOT + '/local_paths_h3.json')

COMFY_PORT = int(_os_h.environ.get('SYNBAI_KREA2_PORT', '8188'))
COMFY_URL = f'http://127.0.0.1:{COMFY_PORT}'
# --base-directory（models/input/user/custom_nodes の親）。bridge の COMFY_DIR と同じ意味。
COMFY_DIR = str(_K2_LP.get('comfy_base') or (_H3_ROOT + '/comfy_base')).replace('\\', '/')
LOCAL_DATA_DIR = str(_H3_LP.get('data_dir') or (_H3_ROOT + '/data')).replace('\\', '/')
# ComfyUI に渡す --output-directory と一致させる（gpu_broker._start_krea2 が同じ値を渡す）。
# 生成画像のパスは output_dir + SaveImage の subfolder で組み立てるのでズレると「画像が無い」になる。
output_dir = LOCAL_DATA_DIR + '/outputs'


def set_output_dir(path):
    """ComfyUI の出力先を実行時に合わせる（gpu_broker が渡した値と一致させる）。"""
    global output_dir
    output_dir = str(path).replace('\\', '/')


# ---- Discord 側のフックを受けるシム ------------------------------------------------
# bridge では会話・永続化レイヤーが提供していた。krea2_state.py が _mark_session_dirty を差し替える。
def _mark_session_dirty():
    """状態が変わったことの通知（既定は何もしない）。krea2_state が本物に差し替える。"""
    return None


def _resolve_engine(channel_id=0):
    """チャンネル統合後はエンジンが 1 つしかない（bridge は z_image と切り替えていた）。"""
    return 'krea2'


_checkpoint_by_channel: dict = {}   # z_image 用の残り（_get_checkpoint_override が読むだけ）

# === LoRA トリガーマップ（既知 LoRA のトリガー語。選択時にプロンプトへ自動注入）===
# キー = loras フォルダの .safetensors ファイル名 / 値 = トリガー語（末尾カンマ推奨）。
# z_image の顔 LoRA は <Prompt Start> 直後（zitpussy/anus は常に維持）、krea2 はプロンプト先頭に注入。
# トリガー不要な LoRA は登録不要（ファイル名で選ぶだけ）。
LORA_TRIGGERS = {
    'ARWD4NWVYN3X92W0YH5G7RWQS0.safetensors': 'DISUKE,',
    'jp_idol_kira01_epoch_1.safetensors':     'jp_idol_kira,',
    'kira-krea2-face.safetensors':            'kira_krea2,',
    # ポーズ LoRA（2026-09-03 登録）。未登録だと /lora で積んでもトリガー語が入らず効きが落ちる。
    #   herpov は safetensors メタ ss_tag_frequency={"1_herpov":{"herpov":1}} で確定。
    'k2-herpov-v2.safetensors':               'herpov,',
    'lezpovlicking_v1.safetensors':           'lezpovlicking,',
    'Mountback_768_KREA.safetensors':         'MountBack,',
    'Mountfront_768_KREA.safetensors':        'MountFront,',
    # 接写・開き系（2026-09-06 登録）。Civitai の trainedWords の先頭＝固有トークンだけを入れる。
    #   Better Pussy と Shot Size Slider はトリガー無し（前者は不要、後者は
    #   'close-up' 等の普通の語で寄り引きを制御する設計＝固定注入すると常に寄りになる）。
    'pussy_spread_wide_open_epoch_10.safetensors': 'krea2speapus,',
}
_LORA_DIR_LOCAL = f"{COMFY_DIR}/models/loras"
# channel_id -> {engine: [ {'file': str, 'strength': float}, ... ]}（揮発・エンジン別・スタック）
# 複数 LoRA を積める＝生成時に LoraLoaderModelOnly で追加順に直列チェーン（2026-07-16）。
# z_image は WF が顔スロット 1 枚のみのためリスト長を 1 に保つ（add=置換）。既定は空＝LoRA なし。
_lora_by_channel = {}

def _resolve_lora_trigger(filename):
    if not filename:
        return None
    _base = _lora_basename(filename)   # krea2/ でも krea2\ でも basename で照合
    if _base in LORA_TRIGGERS:
        return LORA_TRIGGERS[_base]
    _stem = _base.rsplit('.', 1)[0].lower()
    for _k, _v in LORA_TRIGGERS.items():
        if _k.rsplit('.', 1)[0].lower() == _stem:
            return _v
    return None

# === LoRA カテゴリ（2026-09-01）=========================================
# 分類は「サブフォルダに入れるだけ」。loras/krea2/face/kira.safetensors → 👤 顔・人物。
# フォルダに入っていない .safetensors は 📦 未分類（動作は従来どおり）。
# 新しい LoRA を増やすときもフォルダに放り込むだけで /lora の候補も一覧も自動で分かれる
# （コード変更・ノート再生成は不要）。フォルダ名は下の第 1 要素と一致させること。
_LORA_CATEGORIES = [
    ('face',    '顔・人物',      '👤'),
    ('pose',    'ポーズ・行為',  '🤸'),
    ('body',    '体型・部位',    '🍑'),
    ('style',   '画風・雰囲気',  '🎨'),
    ('quality', '品質・質感',    '✨'),
    ('nsfw',    'NSFW',          '🔞'),
]

def _lora_category(path):
    """LoRA の相対パス → (並び順, フォルダ名, 日本語ラベル, 絵文字)。未分類は末尾に置く。
    パスのどこかに既知のカテゴリフォルダがあれば採用する（krea2/face/x でも face/x でも可）。"""
    _segs = [x.lower() for x in str(path).split('/')[:-1]]
    for _i, (_folder, _label, _emoji) in enumerate(_LORA_CATEGORIES):
        if _folder in _segs:
            return (_i, _folder, _label, _emoji)
    return (len(_LORA_CATEGORIES), '', '未分類', '📦')

def _lora_basename(f):
    """区切りが / でも \\ でもファイル名だけ取り出す。"""
    return str(f or '').replace(chr(92), '/').rsplit('/', 1)[-1]


_LORA_WF_NAMES = None   # ComfyUI が実際に受け付ける lora_name の一覧（1 回だけ取得）


def _lora_wf_name(f):
    """LoRA 名を ComfyUI が受け付ける表記に直す。

    ComfyUI は models/loras/ からの相対パスを os.path.relpath で作るため、
    Windows では 'krea2\\x.safetensors' になる。bridge 側は 'krea2/x' で持つので、
    実一覧と basename で突き合わせて実在名に寄せる（取れなければ os.sep へ置換）。
    """
    global _LORA_WF_NAMES
    if not f:
        return f
    if _LORA_WF_NAMES is None:
        _LORA_WF_NAMES = []
        try:
            _r = requests.get(f'http://127.0.0.1:{COMFY_PORT}/object_info/LoraLoaderModelOnly',
                              timeout=10)
            if _r.ok:
                _LORA_WF_NAMES = list(
                    _r.json()['LoraLoaderModelOnly']['input']['required']['lora_name'][0])
        except Exception as _e_ln:
            print(f'  LoRA 一覧の取得に失敗（区切り文字は os.sep で代用）: {_e_ln}')
    _b = _lora_basename(f)
    for _cand in _LORA_WF_NAMES:
        if _lora_basename(_cand) == _b:
            return _cand
    return str(f).replace('/', os.sep)


def _list_lora_files(engine=None):
    """エンジン別 LoRA 一覧。krea2 は loras/krea2/ 配下を【再帰的に】走査し 'krea2/...' の
    相対パスで返す（ComfyUI の lora_name は models/loras/ からの相対パス＝サブフォルダ可）。
    z_image は loras/ 直下のみ（krea2/ を巻き込まない）。サブフォルダ＝カテゴリ。"""
    import os as _os_l
    if engine == 'krea2':
        _root = _os_l.path.join(_LORA_DIR_LOCAL, 'krea2')
        _pfx = 'krea2/'
    else:
        _root = _LORA_DIR_LOCAL
        _pfx = ''
    _out = []
    try:
        for _dp, _dns, _fns in _os_l.walk(_root):
            _rel = _os_l.path.relpath(_dp, _root).replace(_os_l.sep, '/')
            _rel = '' if _rel == '.' else _rel + '/'
            if engine != 'krea2' and _rel:
                continue          # z_image は直下のみ（loras/krea2/ 以下を混ぜない）
            for _f in _fns:
                if _f.endswith('.safetensors') and "'" not in _f:
                    _out.append(_pfx + _rel + _f)
    except Exception:
        return []
    return sorted(_out)

def _lora_fix_path(filename, engine='krea2'):
    """カテゴリ整理でフォルダを移動しても選択が壊れないよう、basename で実パスを引き直す。
    付け替え不要（現行パスのまま在る）／候補なしのときは None。"""
    if not filename:
        return None
    _base = str(filename).rsplit('/', 1)[-1].lower()
    for _f in _list_lora_files(engine):
        if _f.rsplit('/', 1)[-1].lower() == _base and _f != filename:
            return _f
    return None

def _krea2_lora_path(file):
    """定数表（_KREA2_QUALITY_LORAS / _KREA2_NSFW_LORAS）の相対パスを実パスへ解決する。
    2026-09-01 のカテゴリ整理で実ファイルが krea2/{quality,nsfw,pose}/ へ移ったが定数表は
    旧パスのままで、strength>0 でも「ファイルが無い」として**無通知スキップ**されていた
    （品質系 3 本と NSFW 系 2 本の計 5 本すべて）。basename で引き直して追従する。"""
    if not file:
        return file
    if os.path.exists(os.path.join(_krea2_lora_dir, file)):
        return file
    return _lora_fix_path(file) or file

def _match_lora_file(name, engine=None):
    """ユーザーが言う LoRA 名から実ファイル名を解決。完全/stem 一致 > 部分一致(最短)。戻り (file|None, 候補list)。
    krea2 はサブフォルダのため basename での一致も許容する。"""
    if not name:
        return None, []
    _files = _list_lora_files(engine)
    _n = str(name).strip().lower()
    for _f in _files:
        _fl = _f.lower()
        _bl = _f.rsplit('/', 1)[-1].lower()   # プレフィックス除去後の basename
        if _fl == _n or _f.rsplit('.', 1)[0].lower() == _n or _bl == _n or _bl.rsplit('.', 1)[0] == _n:
            return _f, []
    _cands = [_f for _f in _files if _n in _f.lower()]
    if len(_cands) == 1:
        return _cands[0], []
    if len(_cands) > 1:
        return min(_cands, key=len), _cands
    return None, _files

def _lora_dict(sel):
    """保存形 {'file','strength'} → 生成用 {'file','trigger','strength'}。"""
    return {'file': sel['file'], 'trigger': _resolve_lora_trigger(sel['file']),
            'strength': sel.get('strength', 0.8)}

def _get_channel_loras(channel_id, engine):
    """チャンネル・エンジン別に積んだ LoRA のリスト（保存形 dict のリスト）。未選択は []。"""
    return _lora_by_channel.get(channel_id, {}).get(engine, [])

def _add_channel_lora(channel_id, engine, filename, strength=0.8):
    """LoRA をスタックに追加（生成時に直列チェーン）。同一ファイルは strength を更新。
    z_image は WF が顔スロット 1 枚のみのため置き換える（リスト長 1）。"""
    _lst = _lora_by_channel.setdefault(channel_id, {}).setdefault(engine, [])
    if engine == 'z_image':
        _lst[:] = [{'file': filename, 'strength': float(strength)}]
    else:
        for _e in _lst:
            if _e.get('file') == filename:
                _e['strength'] = float(strength)
                break
        else:
            _lst.append({'file': filename, 'strength': float(strength)})
    _msd = globals().get('_mark_session_dirty')   # cell5 定義 → guard 付きで dirty（再起動で LoRA 選択が消えないよう永続化）
    if _msd:
        _msd()

def _clear_channel_loras(channel_id, engine):
    """積んだ LoRA を全部外す（既定＝LoRA なしに戻す）。"""
    _lora_by_channel.setdefault(channel_id, {})[engine] = []
    _msd = globals().get('_mark_session_dirty')
    if _msd:
        _msd()

def _engine_face_lora(channel_id, engine):
    """z_image 用: 単一の顔 LoRA dict（file + trigger + strength）。スタック先頭を使う。未選択は None。"""
    _lst = _get_channel_loras(channel_id, engine)
    return _lora_dict(_lst[0]) if _lst else None

def _krea2_channel_loras(channel_id):
    """krea2 用: 積んだ全 LoRA を生成用 dict のリストで返す（直列チェーン順＝追加順）。"""
    return [_lora_dict(s) for s in _get_channel_loras(channel_id, 'krea2')]

def _get_channel_lora(channel_id, engine):
    """後方互換 shim（/panel 等の単一 dict 期待箇所向け）。スタックを 1 行サマリ dict で返す。
    /panel は file を rsplit('/')[-1] で表示するので、複数時は '/' を含まないサマリ文字列にする。"""
    _lst = _get_channel_loras(channel_id, engine)
    if not _lst:
        return None
    if len(_lst) == 1:
        return {'file': _lst[0]['file'], 'strength': _lst[0].get('strength', 0.8)}
    _names = ', '.join(x['file'].rsplit('/', 1)[-1] for x in _lst)
    return {'file': f'{len(_lst)}枚(直列): {_names}', 'strength': _lst[0].get('strength', 0.8)}


import os as _os4
_DIFFUSION_MODEL_PREFERRED = 'zImageTurboNSFW_90.safetensors'
_DIFFUSION_MODEL_FALLBACK = 'z_image_turbo_bf16.safetensors'
_MODELS_DIR = f'{COMFY_DIR}/models'

_NON_ZIT_PATTERNS = ('krea2',)

def _ckpt_arch_probe(path):
    """safetensors ヘッダから ckpt アーキを判定: 'z_image' | 'krea2' | None（不読/未知）"""
    import json as _cj, struct as _cs
    try:
        with open(path, 'rb') as _cf:
            _n = _cs.unpack('<Q', _cf.read(8))[0]
            if _n <= 0 or _n > 200_000_000:
                return None
            _h = _cj.loads(_cf.read(_n))
        for _k in _h.keys():
            if 'cap_embedder.' in _k or 'adaLN_modulation' in _k:
                return 'z_image'
            if '.attn.gate.' in _k or 'attn.qknorm' in _k:
                return 'krea2'
        return None
    except Exception:
        return None

def _scan_ckpts_by_arch(arch):
    """diffusion_models/ を走査しヘッダ判定でアーキ別一覧を返す。
    判定不能（ヘッダ不読＝FUSE I/O 失敗等）で名前も曖昧なものは 'both' 扱いで両アーキ候補に含める
    （z_image に誤分類して Krea2 の /checkpoint から脱落させない。2026-08-15）"""
    _d = f'{_MODELS_DIR}/diffusion_models'
    if not _os4.path.isdir(_d):
        return []
    _out = []
    for _f in sorted(_os4.listdir(_d)):
        if not _f.endswith('.safetensors'):
            continue
        _a = _ckpt_arch_probe(f'{_d}/{_f}')
        if _a is None:
            _low = _f.lower()
            if 'hidream' in _low:
                continue
            _a = 'krea2' if any(p in _low for p in ('krea2', 'redmix', 'redcraft', 'kr2', 'haruki', 'darkbeast')) else 'both'
        if _a == arch or _a == 'both':
            _out.append(_f)
    return _out


def _prompt_adherence_clauses(*texts):
    """Return positive/negative clauses for explicit user constraints that models often ignore."""
    raw = ' '.join(str(t or '') for t in texts).lower()
    positive, negative = [], []
    no_pubic_markers = (
        'no pubic hair', 'without pubic hair', 'hairless pubic', 'shaved pubic',
        'clean-shaven', 'clean shaven', 'bare pubic', 'smooth pubic',
        '陰毛なし', '陰毛無し', '陰毛をなく', '陰毛を無く', '陰毛消',
        '無毛', '剃毛', 'パイパン', '毛なし', '毛無し', '毛をなく', '毛を無く',
    )
    # 追加系（生やす方向）。'unshaved pubic' が除去系 'shaved pubic' に部分一致するため必ず add を先に評価する（add-first 排他）
    add_pubic_markers = (
        'thick pubic hair', 'full bush', 'hairy pubic', 'unshaved pubic', 'untrimmed pubic',
        'natural pubic hair', 'dense pubic hair',
        '陰毛あり', '陰毛有り', '陰毛濃', '陰毛を濃', '陰毛生や', '陰毛残', '剛毛', 'ボーボー',
        'アンダーヘア濃', 'アンダーヘアあり', '茂み',
    )
    armpit_add_markers = (
        'armpit hair', 'unshaved armpit', 'hairy armpit',
        '腋毛', 'わき毛', 'ワキ毛', '脇毛',
    )
    armpit_no_markers = (
        'no armpit hair', 'shaved armpit', 'smooth armpit',
        '腋毛なし', '腋毛無し', 'わき毛なし', 'ワキ毛なし', '脇毛なし',
    )
    # 「腋毛なし」等の腋毛フレーズが広い除去マーカー（'毛なし' 等）に誤マッチしないよう、陰毛判定は腋毛語を除去した文字列で行う
    raw_pubic = raw
    for _am in armpit_add_markers + armpit_no_markers:
        raw_pubic = raw_pubic.replace(_am, ' ')
    if any(m in raw_pubic for m in add_pubic_markers):
        positive.append('thick natural dark pubic hair, full untrimmed bush, realistic body hair')
        negative.append('shaved pubic area, hairless pubic area, smooth bare vulva')
    elif any(m in raw_pubic for m in no_pubic_markers):
        positive.append('completely hairless pubic area, clean smooth shaved vulva, no pubic hair, no stubble')
        negative.append('pubic hair, hairy pubic area, bush, stubble, unshaved pubic area')
    if any(m in raw for m in armpit_add_markers) and not any(m in raw for m in armpit_no_markers):
        positive.append('natural unshaved armpit hair')
        negative.append('shaved smooth armpits')
    return positive, negative


# === 動的カスタムノード実在プローブ（Krea2 等が挿入するノードが ComfyUI に登録済みか一括判定）===
# /object_info で全ノードタイプ集合を1回だけ取得。空集合（プローブ失敗）時は _node_ok が True を返し従来挙動を壊さない。
# 【移植】bridge は import 時に 8188 を叩いていたが、サーバー起動時に Krea2 ComfyUI は
#   動いていない（8 秒ブロックして空集合になるだけ）。初回の _node_ok で遅延プローブする。
_AVAILABLE_NODE_TYPES = set()
_NODE_TYPES_PROBED = False
def _node_ok(_nt):
    # プローブ失敗（空集合）時は True＝従来どおり挿入を試みる（graceful degrade）
    global _AVAILABLE_NODE_TYPES, _NODE_TYPES_PROBED
    if not _NODE_TYPES_PROBED:
        _NODE_TYPES_PROBED = True
        try:
            import requests as _reqni
            _oini = _reqni.get(f'http://127.0.0.1:{COMFY_PORT}/object_info', timeout=8)
            if _oini.status_code == 200:
                _AVAILABLE_NODE_TYPES = set(_oini.json().keys())
        except Exception:
            pass
    return (not _AVAILABLE_NODE_TYPES) or (_nt in _AVAILABLE_NODE_TYPES)


PROMPT_TUNING = {
    'lora33_strength': 0.7,
    'lora46_strength': 0.35,
    'shift':           3,
    'prefix_mode':     'lean',
    'suffix_mode':     'costume_safe',
    'skin_realism':    True,
    'anatomy_anchor':  True,
    'cfg':             1.0,
    'detail_amount':   0.0,
    'detailer_cfg':    1.5,
    'controlnet_strength': 0.9,
    'male_lora_strength':  0.0,
    'breast_slider_strength': 0.0,
    'detailer_face_denoise':    0.45,
    'detailer_genital_denoise': 0.35,
    'detailer_hand_denoise':    0.40,
    'detailer_male_denoise':    0.35,
    'japanese_anchor': 1,
    'photoreal':       1,
    'speed_mode':      0,
    'japanese_style':  1,
    'sampler_name':    'euler',
    'scheduler':       'simple',
    'steps':           9,
    'detailer_steps':  9,
}


# 解剖学的正確性アンカー。node42_text 末尾に付与 → 衣類/体形の崩れを抑制。
# ★ _strip_skin_tokens に通さない（衣類/解剖語彙を意図的に残す設計）。
_ANATOMY_CLAUSE = ('Anatomically correct human body with natural proportions, '
                   'exactly five fingers with correct length graduation, '
                   'thumb shortest, middle finger longest, symmetric limbs, '
                   'proper joint articulation, no extra or fused body parts.')


_tuning_by_channel: dict = {}       # channel_id → {key: value}

_TUNE_RANGE = {
    'cfg': (1.0, 4.0), 'detailer_cfg': (1.0, 4.0),
    'detail_amount': (0.0, 1.0), 'controlnet_strength': (0.0, 1.5),
    'male_lora_strength': (0.0, 1.2), 'breast_slider_strength': (0.0, 1.2),
    'lora33_strength': (0.0, 1.5), 'lora46_strength': (0.0, 1.5),
    'detailer_face_denoise': (0.1, 0.8), 'detailer_genital_denoise': (0.1, 0.8),
    'detailer_hand_denoise': (0.1, 0.8), 'detailer_male_denoise': (0.1, 0.8),
    'shift': (1.0, 10.0), 'japanese_anchor': (0, 1), 'photoreal': (0, 1),
    'speed_mode': (0, 1),
    'japanese_style': (0, 1),
    'steps': (4, 24), 'detailer_steps': (4, 24),
    'krea2_2pass': (0, 1),
    'krea2_upscale': (1.0, 2.0),
    'krea2_pass2_denoise': (0.05, 0.5),
    'krea2_pass2_steps': (2, 12),
    'krea2_steps': (4, 20),
    'krea2_youth': (0, 1),
    'krea2_age': (18, 45),
    'krea2_cfg': (1.0, 2.0),
    'krea2_variance_strength': (0.0, 40.0),
    'krea2_face_detailer': (0, 1),
    'krea2_fd_denoise': (0.0, 0.8),
    'krea2_fd_steps': (4, 24),
    'krea2_hair_vae': (0, 1),
    'krea2_hair_vae_keep2x': (0, 1),
    'krea2_photoreal': (0, 1),
    # 1 で Instagram 向け（露骨な描写を出さない）。X 向けは 0（既定）。
    'krea2_sfw': (0, 1),
    'krea2_photoreal_style': (0, 1),
    'krea2_vignette': (0, 1),
    'krea2_realism_strength': (0.0, 1.5),
    'krea2_igbadie_strength': (0.0, 1.5),
    'krea2_detailer_strength': (0.0, 1.5),
    'krea2_herpov_strength': (0.0, 1.5),
    'krea2_nud3_strength': (0.0, 1.5),
    'krea2_nud3_auto': (0, 1),
    'krea2_show_prompt': (0, 1),
    'krea2_idol': (0, 1),
    'krea2_face_strength': (0.5, 2.0),
    'krea2_act_face_scale': (0.2, 1.0),
    'krea2_act_face_fd_restore': (0, 1),
    'krea2_fd_preserve_face': (0, 1),
    'krea2_fd_face_denoise': (0.0, 0.8),
    'krea2_camera': (0, 1),
    'krea2_camera_strength': (0.0, 2.0),
    'krea2_camera_focus_swap': (0, 1),
    'krea2_anatomy': (0, 1),
    'krea2_ref_denoise': (0.3, 0.9),
    'krea2_fast': (0, 1),
    # スマホ撮り（画質を荒くする）。1 で 2-pass を切り、FaceDetailer を弱め、
    #   生成後に 縮小→センサーノイズ→JPEG で劣化させる。0 で従来どおり。
    'krea2_phone': (0, 1),
    'krea2_phone_scale': (0.35, 1.0),   # 一度どこまで縮小するか（小さいほど荒い）
    'krea2_phone_noise': (0.0, 12.0),   # センサーノイズの強さ
    'krea2_phone_jpeg': (35, 95),       # JPEG 品質（低いほどブロックノイズが出る）
    # ショットパック（画角 × 画質のセット）。0=なし / 1=試着室スナップ。
    #   画質はここで強制し、画角は会話エンジンへ注入して LLM に書かせる。
    'krea2_shot_pack': (0, 1),
}


_SAMPLING_ALLOWED_SAMPLERS = ('euler', 'euler_ancestral', 'dpmpp_2m', 'dpmpp_2m_sde')
_SAMPLING_ALLOWED_SCHEDULERS = ('simple', 'normal', 'karras', 'sgm_uniform')
_SAMPLING_TUNE_KEYS = {
    'sampling_preset', 'sampler_name', 'scheduler', 'steps', 'detailer_steps',
    'krea2_sampler', 'krea2_scheduler', 'krea2_steps', 'krea2_pass2_steps',
    'krea2_cfg', 'krea2_variance_strength', 'krea2_camera_strength',
    'krea2_fd_sampler', 'krea2_fd_scheduler', 'krea2_fd_steps',
}
_SAMPLING_PRESETS = {
    'balanced': {
        'label': '標準',
        'sampler_name': 'euler', 'scheduler': 'simple', 'steps': 9, 'detailer_steps': 9,
        'krea2_sampler': 'euler', 'krea2_scheduler': 'simple',
        'krea2_steps': 12, 'krea2_pass2_steps': 4, 'krea2_cfg': 1.0,
        'krea2_variance_strength': 10.0, 'krea2_fd_sampler': 'euler',
        'krea2_fd_scheduler': 'simple', 'krea2_fd_steps': 9,
    },
    'prompt': {
        'label': '追従重視',
        'sampler_name': 'euler', 'scheduler': 'simple', 'steps': 12, 'detailer_steps': 10,
        'krea2_sampler': 'euler', 'krea2_scheduler': 'simple',
        'krea2_steps': 16, 'krea2_pass2_steps': 5, 'krea2_cfg': 1.2,
        'krea2_variance_strength': 2.0, 'krea2_fd_sampler': 'euler',
        'krea2_fd_scheduler': 'simple', 'krea2_fd_steps': 10,
    },
    'quality': {
        'label': '品質重視',
        'sampler_name': 'dpmpp_2m', 'scheduler': 'simple', 'steps': 14, 'detailer_steps': 11,
        'krea2_sampler': 'dpmpp_2m', 'krea2_scheduler': 'simple',
        'krea2_steps': 18, 'krea2_pass2_steps': 6, 'krea2_cfg': 1.1,
        'krea2_variance_strength': 8.0, 'krea2_fd_sampler': 'dpmpp_2m',
        'krea2_fd_scheduler': 'simple', 'krea2_fd_steps': 11,
    },
    'fast': {
        'label': '高速',
        'sampler_name': 'euler', 'scheduler': 'simple', 'steps': 6, 'detailer_steps': 6,
        'krea2_sampler': 'euler', 'krea2_scheduler': 'simple',
        'krea2_steps': 8, 'krea2_pass2_steps': 2, 'krea2_cfg': 1.0,
        'krea2_variance_strength': 10.0, 'krea2_fd_sampler': 'euler',
        'krea2_fd_scheduler': 'simple', 'krea2_fd_steps': 6,
    },
    'angle': {
        'label': 'アングル強制（cfg>1で negative live・step 約2倍のコスト）',
        'sampler_name': 'euler', 'scheduler': 'simple', 'steps': 12, 'detailer_steps': 10,
        'krea2_sampler': 'euler', 'krea2_scheduler': 'simple',
        'krea2_steps': 16, 'krea2_pass2_steps': 5, 'krea2_cfg': 1.4,
        'krea2_variance_strength': 0.0, 'krea2_camera_strength': 2.0,
        'krea2_fd_sampler': 'euler', 'krea2_fd_scheduler': 'simple', 'krea2_fd_steps': 10,
    },
}

# ── ショットパック（2026-10-06）: 参照写真の「画角 × 画質」を 1 つにまとめたもの ──
#   実物の自撮り 4 枚（試着室/洗面所で同じ服のまま体の部位を順に撮った連作）から起こした。
#   画質はコードで強制し（決定論的）、画角は会話エンジンへ runtime 注入して LLM に選ばせる。
#   ★画角をコードでプロンプトに前置しない（2026-08-18 のカメラ機械注入と同じ事故を繰り返さない）。
_KREA2_SHOT_PACKS = {
    1: {
        'key': 'fitroom',
        'label': '試着室スナップ（同じ服のまま画角だけ変える連作）',
        # 画質。参照 4 枚は既定（scale 0.6 / noise 4 / jpeg 70）より解像感が高く、
        #   「いいスマホで撮った」程度の荒れ方だったのでそこに寄せる。
        'tuning': {
            'krea2_phone': 1,            # 2-pass OFF + FaceDetailer 弱め（作品写真化を止める）
            'krea2_phone_scale': 0.72,
            'krea2_phone_noise': 3.0,
            'krea2_phone_jpeg': 80,
            'krea2_photoreal_style': 1,  # FLAT（フラット光・ボケなし・低コントラスト）
        },
        'size': (1024, 1280),            # 参照 4 枚とも 4:5
        'lora_hint': 'realisticsnapshot',  # これが積まれていないと「AI 感」は消えない
    },
}

# 現在のショットパック定義を返す（0 or 未知なら None＝従来動作）。
def _krea2_shot_pack(tuning=None):
    try:
        _n = int(float((tuning or {}).get('krea2_shot_pack',
                                         KREA2_DEFAULTS.get('krea2_shot_pack', 0)) or 0))
    except Exception:
        return None
    return _KREA2_SHOT_PACKS.get(_n)


def _krea2_apply_shot_pack(t):
    """パックの画質を tuning へ上書きして返す（パック無しなら原物をそのまま返す）。

    WF 構築と後処理の両方から呼ぶ。片方だけだと「2-pass は切れたのに劣化が掛からない」
    のような経路ごとの食い違いになる（phone 既定で一度踏んだのと同じ形）。"""
    _p = _krea2_shot_pack(t)
    if not _p:
        return t
    return {**(t or {}), **_p['tuning']}


def _krea2_shot_pack_inject(tuning=None):
    """会話エンジンの system へ足す画角の指示（パック OFF なら空文字）。

    静的 system は予算（29,500 字）が埋まっているので、必要なターンだけ注入する
    （_sfw_inject と同じ方式）。"""
    _p = _krea2_shot_pack(tuning)
    if not _p or _p.get('key') != 'fitroom':
        return ''
    return (
        (chr(10) + chr(10)) + '【ショットパック: 試着室スナップ（krea2_shot_pack=1）】' + chr(10)
        + '・1 セット＝同じ衣装・同じ髪型・同じ場所のまま、画角だけを変えた連作。prompt_pool を使うときは衣装・小物・髪型・場所を全件で固定し、下のショットだけを変える（このターンに限り【自律提案の判断指針】の多様化より優先）。' + chr(10)
        + '・場所（全件に書く）: a cramped fitting room or washroom, plain white walls, a white door, a sliver of the floor, nothing else in the frame' + chr(10)
        + '・画質（全件の末尾に書く）: shot on a smartphone, flat overhead room light clipping slightly on the white fabric, deep focus with the background wall still sharp, no bokeh, faint sensor grain, slight handheld softness' + chr(10)
        + '・ショット（毎件どれか 1 つ・同じものを 2 件連続させない）:' + chr(10)
        + '  1 胸元見下ろし: extreme close-up selfie looking straight down at her own chest, the phone held high so her face is out of the frame, her shoulder, collarbone and the top of her chest filling the frame, a few loose strands of hair falling across the lens' + chr(10)
        + '  2 腰尻（寄り）: selfie taken back over her own shoulder, twisting at the waist to photograph her lower back and hips, cropped at the ribs and mid-thigh, one hand lifting the hem of her top' + chr(10)
        + '  3 腰尻（引き）: side-on selfie of her own body from the waist down to the calf, the hem held up with one hand, the white door frame and a strip of floor behind her' + chr(10)
        + '  4 煽り顔: arm' + chr(39) + 's-length selfie held just below her chin looking up at her face, head tilted, messy bun with loose strands, the ceiling light flaring on one cheek' + chr(10)
        + '・顔を入れないショット（1〜3）が主役。4 枚なら顔を入れるのは 1 枚だけにする。' + chr(10))

def _set_sampling_preset(channel_id: int, preset: str) -> str:
    key = str(preset or '').strip().lower()
    if key not in _SAMPLING_PRESETS:
        return f'❌ 不明なプリセット: {preset}。使用可能: {", ".join(_SAMPLING_PRESETS)}'
    _tuning_by_channel.setdefault(channel_id, {})
    _tuning_by_channel[channel_id]['sampling_preset'] = key
    for k, v in _SAMPLING_PRESETS[key].items():
        if k != 'label':
            _tuning_by_channel[channel_id][k] = v
    _mark_session_dirty()
    return f'✅ sampling = {key}（{_SAMPLING_PRESETS[key]["label"]}）'

def _set_sampling_custom(channel_id: int, sampler: str, scheduler: str, steps: int, detailer_steps: int = None) -> str:
    sampler = str(sampler or '').strip().lower()
    scheduler = str(scheduler or '').strip().lower()
    if sampler not in _SAMPLING_ALLOWED_SAMPLERS:
        return f'❌ sampler は {", ".join(_SAMPLING_ALLOWED_SAMPLERS)} から選択してください'
    if scheduler not in _SAMPLING_ALLOWED_SCHEDULERS:
        return f'❌ scheduler は {", ".join(_SAMPLING_ALLOWED_SCHEDULERS)} から選択してください'
    try:
        steps = int(steps)
    except Exception:
        return '❌ steps は整数で指定してください'
    steps = max(4, min(24, steps))
    if detailer_steps is None:
        detailer_steps = max(4, min(24, steps))
    else:
        try:
            detailer_steps = int(detailer_steps)
        except Exception:
            return '❌ detailer_steps は整数で指定してください'
        detailer_steps = max(4, min(24, detailer_steps))
    _tuning_by_channel.setdefault(channel_id, {})
    _tuning_by_channel[channel_id].update({
        'sampling_preset': 'custom',
        'sampler_name': sampler, 'scheduler': scheduler,
        'steps': steps, 'detailer_steps': detailer_steps,
        'krea2_sampler': sampler, 'krea2_scheduler': scheduler,
        'krea2_steps': steps, 'krea2_pass2_steps': max(2, min(12, round(steps / 3))),
        'krea2_fd_sampler': sampler, 'krea2_fd_scheduler': scheduler,
        'krea2_fd_steps': detailer_steps,
    })
    _mark_session_dirty()
    return f'✅ sampling custom: sampler={sampler}, scheduler={scheduler}, steps={steps}, detailer_steps={detailer_steps}'

def _reset_sampling(channel_id: int) -> str:
    cur = _tuning_by_channel.get(channel_id)
    if cur:
        for k in list(_SAMPLING_TUNE_KEYS):
            cur.pop(k, None)
        if not cur:
            _tuning_by_channel.pop(channel_id, None)
    _mark_session_dirty()
    return '✅ Sampler/Scheduler/Steps を既定に戻しました'

def _sampling_summary(channel_id: int) -> str:
    eff = _get_effective_tuning(channel_id)
    preset = eff.get('sampling_preset', 'default')
    return (
        f'Z-Image: preset={preset}, sampler={eff.get("sampler_name", "euler")}, '
        f'scheduler={eff.get("scheduler", "simple")}, steps={eff.get("steps", 9)}, '
        f'detailer_steps={eff.get("detailer_steps", 9)}\n'
        f'Krea2: sampler={eff.get("krea2_sampler", eff.get("sampler_name", "euler"))}, '
        f'scheduler={eff.get("krea2_scheduler", eff.get("scheduler", "simple"))}, '
        f'steps={eff.get("krea2_steps", 12)}, pass2_steps={eff.get("krea2_pass2_steps", 4)}, '
        f'cfg={eff.get("krea2_cfg", 1.0)}, variance={eff.get("krea2_variance_strength", 10.0)}'
    )


def _get_checkpoint_override(channel_id: int):
    return _checkpoint_by_channel.get(channel_id)

def _tuning_key_engine(key: str) -> str:
    """そのキーがどのエンジンで効くか。krea2_ 接頭辞の有無で決まる。"""
    return 'krea2' if str(key).startswith('krea2_') else 'z_image'


def _set_tuning(channel_id: int, key: str, value) -> str:
    if key not in _TUNE_RANGE:
        return f'❌ 不明なキー: {key}。使用可能: {", ".join(sorted(_TUNE_RANGE))}'
    # このチャンネルのエンジンで実際に効くキーか（効かないなら成功を返さない）
    try:
        _eng_now = _resolve_engine(channel_id)
    except Exception:
        _eng_now = None
    if _eng_now and _tuning_key_engine(key) != _eng_now:
        _alt = ('krea2_' + key) if _eng_now == 'krea2' else key[len('krea2_'):]
        _hint = f'。{_eng_now} では {_alt} を使ってください' if _alt in _TUNE_RANGE else ''
        _usable = ', '.join(sorted(_k for _k in _TUNE_RANGE
                                   if _tuning_key_engine(_k) == _eng_now))
        return (f'❌ {key} は {_tuning_key_engine(key)} 専用キーで、いまのエンジン'
                f'（{_eng_now}）の生成には一切効きません{_hint}。'
                f'使用可能: {_usable}')
    lo, hi = _TUNE_RANGE[key]
    try:
        v = float(value)
    except (ValueError, TypeError):
        return f'❌ 数値を指定してください: {value}'
    v = max(lo, min(hi, v))
    if channel_id not in _tuning_by_channel:
        _tuning_by_channel[channel_id] = {}
    _tuning_by_channel[channel_id][key] = v
    _mark_session_dirty()
    return f'✅ {key} = {v} (範囲 {lo}〜{hi})'

def _get_effective_tuning(channel_id: int) -> dict:
    base = {**PROMPT_TUNING}
    base.update(_tuning_by_channel.get(channel_id, {}))
    return base


# ════════ Krea2 Turbo エンジン ════════
import os, copy, time, random, json, requests, traceback, asyncio, re

# ── Krea2 モデル解決（存在ベースフォールバック） ──
_KREA2_MODEL_PREFERRED = 'redcraftKREA2RedMix_krea2Edition.safetensors'
_KREA2_MODEL_DEFAULT   = 'krea2_turbo_fp8_scaled.safetensors'
_krea2_dm_dir = f'{COMFY_DIR}/models/diffusion_models'
if os.path.exists(f'{_krea2_dm_dir}/{_KREA2_MODEL_PREFERRED}'):
    _KREA2_MODEL = _KREA2_MODEL_PREFERRED
    print(f'🔞 Krea2 NSFW model: {_KREA2_MODEL}')
else:
    _KREA2_MODEL = _KREA2_MODEL_DEFAULT
    print(f'🎨 Krea2 model: {_KREA2_MODEL} (RedMix 未配置、公式 fp8)')
# text encoder（CLIPLoader type=krea2）。WF と「生成直前のローカル実体化」で同じ名前を使うため定数化。
_KREA2_TE_NAME = 'qwen3vl_4b_fp8_scaled.safetensors'

# ── Krea2 チェックポイント一覧（ファイル走査） ──
_KREA2_CKPT_PATTERNS = ('krea2', 'redmix', 'redcraft', 'haruki', 'kr2', 'darkbeast')
# ckpt アーキ自動判定（cell4 の _scan_ckpts_by_arch を利用）: 名前パターン非依存で
# Drive に新しく置いた Krea2 系 ckpt も自動認識。判定不能環境ではパターンにフォールバック。
try:
    _KREA2_AVAILABLE_CKPTS = _scan_ckpts_by_arch('krea2')
except Exception:
    _KREA2_AVAILABLE_CKPTS = sorted([
        f for f in os.listdir(_krea2_dm_dir)
        if f.endswith('.safetensors') and any(p in f.lower() for p in _KREA2_CKPT_PATTERNS)
    ]) if os.path.isdir(_krea2_dm_dir) else []
_krea2_checkpoint_by_channel = {}

def _get_krea2_checkpoint(channel_id):
    return _krea2_checkpoint_by_channel.get(channel_id, _KREA2_MODEL)

def _krea2_ckpt_hint(_n=8):
    """失敗時に「では何なら通るのか」を必ず添えるためのヒント文（LLM の別名リトライ抑止）。"""
    if _KREA2_AVAILABLE_CKPTS:
        _h = ', '.join(_KREA2_AVAILABLE_CKPTS[:_n])
        if len(_KREA2_AVAILABLE_CKPTS) > _n:
            _h += f' ...他 {len(_KREA2_AVAILABLE_CKPTS) - _n} 件'
        return f'有効値: {_h}'
    return f'（有効な一覧を取得できていません。{_krea2_dm_dir} に実在する .safetensors 名を指定してください）'

def _set_krea2_checkpoint(channel_id, name):
    # 【2026-08-17 P2】旧実装は `if _KREA2_AVAILABLE_CKPTS and name not in ...` ＝
    #   一覧が空（走査失敗・ディレクトリ未マウント）だとガードが丸ごと無効になり、
    #   架空のファイル名でも例外を投げず「切り替えました」と成功を返していた。
    #   生成時は `ckpt_override or _KREA2_MODEL` で黙って既定に戻るため、LLM から見ると
    #   「成功したのに効かない」＝別名を作りながら無限に再試行する暴走ループの燃料になる。
    #   → ①空名を弾く ②一覧が空でも実ファイル存在で検証 ③失敗時は必ず有効値を添える。
    _nm = str(name or '').strip()
    if not _nm:
        raise ValueError('チェックポイント名が空です。' + _krea2_ckpt_hint())
    if ('/' in _nm) or ('\\' in _nm) or ('..' in _nm):
        raise ValueError(f'不正なチェックポイント名です（パス区切りは不可）: {_nm[:80]}。' + _krea2_ckpt_hint())
    if _KREA2_AVAILABLE_CKPTS:
        if _nm not in _KREA2_AVAILABLE_CKPTS:
            raise ValueError(f'{_nm} は利用可能な Krea2 チェックポイントにありません。' + _krea2_ckpt_hint())
    elif not os.path.exists(os.path.join(_krea2_dm_dir, _nm)):
        # 一覧が空＝走査できていないだけの可能性があるので実ファイルで最終確認する。
        raise ValueError(f'{_nm} は実ファイルが見つかりません（{_krea2_dm_dir}）。' + _krea2_ckpt_hint())
    _krea2_checkpoint_by_channel[channel_id] = _nm
    _msd = globals().get('_mark_session_dirty')   # cell5 定義 → guard 付きで dirty（再起動で checkpoint 選択が消えないよう永続化）
    if _msd:
        _msd()

if _KREA2_AVAILABLE_CKPTS:
    print(f'🎨 Krea2 checkpoints: {len(_KREA2_AVAILABLE_CKPTS)} 本 → 既定 {_KREA2_MODEL}')

# ── Krea2 LoRA 定義 ──
# 2026-07-16 ユーザー要望: 固定 LoRA を全廃し、都度 /lora で自分で積む方式へ。
# 従来の常時ON/自動注入 LoRA は全て default=0.0（＝既定で一切乗らない）。使いたいときは
# /lora add krea2/<file> か /tune krea2_<name>_strength 0.7 で明示的にON（複数積むと直列チェーン）。
_KREA2_QUALITY_LORAS = [
    {'file': 'krea2/Krea2-realism-V1.safetensors', 'tune_key': 'krea2_realism_strength', 'default': 0.0},
    {'file': 'krea2/igbadie-krea2-turbo.safetensors', 'tune_key': 'krea2_igbadie_strength', 'default': 0.0},
    {'file': 'krea2/Detailer-KREA2.safetensors', 'tune_key': 'krea2_detailer_strength', 'default': 0.0},
]
_KREA2_NSFW_LORAS = [
    {'file': 'krea2/k2-herpov-v2.safetensors', 'tune_key': 'krea2_herpov_strength', 'default': 0.0},
    {'file': 'krea2/krea2_nud3.safetensors', 'tune_key': 'krea2_nud3_strength', 'default': 0.0},
]
_krea2_lora_dir = f'{COMFY_DIR}/models/loras'

# nud3（ヌード強化 LoRA）の prompt 連動ゲート（2026-07-06）: scene_type=solo でもヌード系プロンプトなら nud3 を効かせる。
# 否定形（no nudity / fully clothed / sfw / 着衣のまま 等）を先に除去してから判定。/tune krea2_nud3_auto 0 で無効化。
_KREA2_NUDE_NEG_RE = re.compile(
    r'\b(?:no|not|without|non)[-\s]+(?:nude|nudity|naked|topless|explicit)\b'
    r'|\bfully clothed\b|\bsfw\b|着衣のまま|脱がない|ヌードなし|ヌード無し')
_KREA2_NUDE_MARKER_RE = re.compile(
    r'\b(?:nude|naked|topless|bottomless|undress\w*|masturbat\w*|cunnilingus|cunni|lesbian|pussy|vulva|labia|clitoris|nipples?|areolae?|pubic|genitals?)\b'
    r'|bare[-\s](?:breasts?|chest)|exposed breasts?'
    r'|全裸|半裸|ヌード|裸エプロン|トップレス|自慰|オナニー|クンニ|レズ|乳首|乳輪|陰毛|性器|パイパン')

def _krea2_prompt_is_nude(prompt) -> bool:
    """prompt がヌード系か（nud3 LoRA の自動挿入判定）。否定形を除去してからマーカー照合する。"""
    _p = _KREA2_NUDE_NEG_RE.sub(' ', str(prompt or '').lower())
    return bool(_KREA2_NUDE_MARKER_RE.search(_p))

# negative は base（品質）＋ 年齢方向の補正に分割。年齢補正は krea2_age に応じて出し分ける。
# 体型はユーザー指定領域＝negative で禁止しない（システムプロンプトが curvy/ぽっちゃり を書けと指示しており矛盾していた。
# cfg=1.0 では inert だが krea2_cfg 可変化で live になるため撤去。2026-07-02）。
# 【2026-08-16 B-1】'noise, grain, compression, chromatic aberration' を撤去。
# これらはセンサーノイズ・粒状感・レンズ収差＝「写真であることの証拠」であり、消すと CG/イラスト的な
# のっぺり画になって "AI 製" だと見破られる直接原因になる。positive 側の 'slight sensor noise' とも
# 正面から自己矛盾していた（cfg>1 で live 化すると positive を打ち消す）。品質破綻語のみ残す。
_KREA2_NEGATIVE_BASE = 'blurry, lowres, pixelated, low quality, worst quality, jpeg artifacts, out of focus, plastic skin'
# 若年ターゲット時のみ付与（顔が老けるのを抑制）。高齢ターゲットでは外して年齢を上げられるようにする。
_KREA2_NEG_YOUNG = ', old, aged, mature, elderly, middle-aged, wrinkles, wrinkled skin, sagging skin, old face'
# 高齢ターゲット時に付与（童顔・幼さを抑制して実年齢に寄せる＝顔 LoRA の童顔化対策）。
_KREA2_NEG_MATURE = ', childish face, baby face, teenager, underage'
# 後方互換: 旧名を参照する箇所のため残す（既定 21 歳相当）。
_KREA2_NEGATIVE = _KREA2_NEGATIVE_BASE + _KREA2_NEG_YOUNG

# Krea2 は素の "woman" だと顔が老け、顔 LoRA だと童顔化する → 年齢を krea2_age(18-45) で可変制御。
# 既定 21（早期20代＝従来挙動）。/tune krea2_age 30 や会話「30歳くらいで」(set_tuning) で変更。/tune krea2_youth 0 で無効化。

# Z-Image の _PHOTOREAL_CLAUSE（cell4）に相当する Krea2 版。従来 Krea2 経路には無く、
# 撮影媒体・写真質感の記述が LLM 任せでばらついていた（スタジオ的な作り込み感が出やすかった）。
# プロンプト末尾に常時付与して「スマホで撮った生々しい日常写真」に画質を固定する。
# 肌の色・体型・年齢の語は含めない（年齢アンカー/ユーザー属性維持と競合させない）。
_KREA2_PHOTOREAL_CLAUSE = 'photorealistic, true-to-life skin texture, visible pores, slight sensor noise, realistic fabric texture, shot on a fast prime lens, shallow depth of field with soft background bokeh, natural vignette, filmic tonality with gently rolled-off highlights, crisp focus on the face, not illustration, not airbrushed, no studio retouching'

# ── アイドル/グラビア作風（2026-08-20 全生成同一ポーズの根治で既定 OFF 化。/tune krea2_idol 1 でアイドル作風＝ただし構図固定も戻る）──
# 上の PHOTOREAL は「素人スマホ写真の生々しさ」＝visible pores / not airbrushed を強制し、しかも
# FaceDetailer(512px crop) と 2pass の条件付けにも流れて顔を毛穴つきで描き直していた＝売れ筋のアイドル顔に
# ならない最大の原因。idol モードではこちらへ差し替える。
# scene は日常のまま維持する（'studio' / 'amateur smartphone' の語を入れない＝生活感の背景を壊さない）。
# 【2026-08-16 B-3 ハイブリッド化】顔立ちの可愛さ（idol）は残し、肌・仕上げはフォトリアルに寄せる。
#   撤去: flawless poreless skin / soft airbrushed finish / clean even complexion / polished retouched finish / glossy
#         → これらは「毛穴ゼロ・エアブラシ・レタッチ済み」を肯定形で強制する＝プロが AI と見抜く最大の手掛かり。
#   追加: natural skin texture with visible fine pores / subtle skin tone unevenness / slight sensor noise /
#         not airbrushed / not retouched → 実在の写真としての質感を戻す。
#   維持: idol gravure photobook quality / bright catchlights / delicate makeup / crisp focus
#        （'soft flattering light' は 2026-08-16 I-1 で 'soft directional light' へ変更）。
# 【2026-08-16 I-1 光学・レンズ語の追加】参考画像（実写級グラビア）の要は「逆光＋浅い被写界深度＋周辺減光＋
#   フィルム調のハイライト」だが、コード全体に光学語彙（bokeh / depth of field / vignette / backlit）が 1 つも
#   無く、画づくりが LLM 任せで平板だった。仕上げ句に光学・レンズ語を常時載せる。
#   追加: shot on a fast prime lens / shallow depth of field with soft background bokeh / natural vignette /
#         filmic tonality with gently rolled-off highlights
#   変更: soft flattering light → soft directional light（平板な順光を避け、陰影とリムライトを出す）
#   ※ 'crisp focus on the face'（顔だけは解像させる）と実在感の語（visible fine pores / skin tone unevenness /
#     sensor noise / not airbrushed / not retouched）は必ず残す。全語が gloss sanitizer で消えないことを確認済み。
_KREA2_IDOL_CLAUSE = 'idol gravure photobook quality, natural skin texture with visible fine pores, subtle skin tone unevenness, slight sensor noise, bright catchlights in the eyes, soft directional light, delicate makeup, shot on a fast prime lens, shallow depth of field with soft background bokeh, natural vignette, filmic tonality with gently rolled-off highlights, crisp focus on the face, not airbrushed, not retouched'
# 顔立ちの語彙。従来コードには年齢アンカーの 'fresh young face' しか無く、瞳・鼻・口・チークを指定する箇所が
# どこにも存在しなかった（アイドル顔にならない構造的欠落）。idol 時のみ年齢アンカーの直後へ前置する。
# 髪型/前髪は入れない（ユーザー指定と衝突しやすい。未指定時の既定は LLM 指針側で誘導）。
# 肌の色・体型・年齢の語も入れない（年齢アンカー/ユーザー属性維持と競合させない＝既存ルール踏襲）。
# 【2026-08-16 B-4】'doll-like' を撤去（人形＝非実在の直接語。プロが AI と見抜く語彙）。
# 可愛さの実体（小さい鼻・小さめの微笑・チーク・丸顔）は維持する＝顔立ちは idol のまま。
_KREA2_IDOL_FACE_CLAUSE = 'large expressive eyes with bright catchlights, small delicate nose, small soft lips with a gentle smile, subtle pink blush on the cheeks, youthful rounded face, '

# ── 【2026-08-17 E1】重複ガード用マーカー ─────────────────────────────────────
# 【原則】重複ガードのマーカーには「LLM に推奨・例示している語」を絶対に使わない。
#   会話 LLM には _idol_inject / システムプロンプト / few-shot で
#   'amateur smartphone photo' / 'slight sensor noise' / 'photorealistic' / 'candid' 等を
#   「書いてよい（むしろ推奨）」と明示している。これらをマーカーにすると、LLM が指示どおり
#   書いた瞬間にコード側の付与が丸ごと skip され、仕上げ句（光学・レンズ語や実在感の語）が
#   無言で一切乗らない＝効果ゼロになる（実際に 'amateur smartphone photo' / 'sensor noise' が
#   マーカーになっていた）。マーカーは「コードしか書かない語」から選ぶこと。
#   併せて gloss sanitizer（_krea2_strip_gloss）で消えない語であることも必須。
_KREA2_IDOL_MARKERS = ('filmic tonality', 'rolled-off highlights', 'fast prime lens')
# （'candid everyday atmosphere' は LLM に推奨している 'candid' を含むので採らない）
# 【2026-08-17 F6】'not studio-retouched' は自分の gloss sanitizer で 'not studio-' に壊れる
#   （否定先読み `(?<!\bnot )` がハイフン語 'studio-retouched' を守れず 'retouched' だけ除去される）。
#   マーカーが壊れると重複ガードが働かず、再投入プロンプトに残骸が残る＝上の自ルール違反。
#   → sanitizer を通しても不変な語だけをマーカーにする（実測で確認済み）。
_KREA2_PHOTOREAL_MARKERS = ('true-to-life skin texture',)  # 新句(2026-08-20 光学語版)にも実在すること
# 【2026-09-06】参照画像（オフィスでスマホ撮りしたようなフラットな実写）に寄せる仕上げ句。
#   現行の _KREA2_PHOTOREAL_CLAUSE は 2026-08-20 に「プロが単焦点で撮った作品」方向へ振ったもので、
#   `shot on a fast prime lens` / `soft background bokeh` / `filmic tonality` が
#   高コントラスト・強いハイライト・背景の溶けた絵を作る＝「AI っぽい」の一因（実機 A/B で確認）。
#   こちらは逆方向＝フラット光・低コントラスト・背景が残る・マット肌。
#   `/tune krea2_photoreal_style 1` でチャンネル別に切り替える（既定 0＝従来のまま）。
#   マーカー 'true-to-life skin texture' は両句に入れて重複ガードを共通に保つ。
#   【2026-09-06 追測】「暗い」の主因は本文側の `at dusk` で、仕上げ句では打ち消せない（前方の語が勝つ）。
#   ただし句側も明るい方向へ振っておく（実測: この文言で平均輝度 135.5 / 暗部率 17.4%、参照 120.5 / 15.4%）。
# 【2026-09-23】Instagram 向け（krea2_sfw=1）。X は成人向けを認めるが IG は認めないので、
#   同じ人物を両方に出すために「露骨さ」だけを切り替える。
#   cfg=1.0 では negative が評価されないので、肯定形で着衣を指定する。
_KREA2_SFW_CLAUSE = (
    'fully clothed with every garment in place, underwear and swimwear stay fully on, '
    'chest and hips completely covered by fabric, suggestive but safe for a public feed')

_KREA2_PHOTOREAL_CLAUSE_FLAT = (
    'photorealistic, candid amateur photo, bright airy daylight flooding in through large windows, '
    'evenly lit with no dark shadows, bright well-lit background, '
    'matte skin with true-to-life skin texture and visible pores, natural muted colors, low contrast, '
    'moderate depth of field with the background still readable, slight sensor noise, '
    'realistic fabric texture, not illustration, not airbrushed, no studio retouching')
# 顔句のマーカーは仕上げ句と重ならない語にする。'bright catchlights' は _KREA2_IDOL_CLAUSE にも
# 含まれており、仕上げ句が載った prompt を修正指示で再投入すると顔句が付かなくなっていた。
_KREA2_FACE_MARKERS = ('expressive eyes', 'small delicate nose', 'youthful rounded face')

# 直近の生成が Instagram 向け（SFW）だったか。結果メッセージで見せる。
_KREA2_LAST_SFW = False

# ── 【Phase A A1】カメラアングルの機械注入用の LEAD / NEG 定数（2026-08-18）─────────────
# 会話 LLM に教える語（system prompt の shot from a low angle / worm's eye view 等）とは
# 逐語重複しない別の言い回しにする（同じ幾何を非同義で二重に述べる＝concept が強くなる。
# 2026-08-17「重複ガードのマーカーに LLM 推奨語を使わない」原則も最初から回避できる）。
# tier2（strength>=2）は文字数を増やして前置を強める。
# ══ Pod 時代のプロンプト整形に戻すモード（2026-08-30）══
#   ユーザー証言「ディスコードの理解度はランポッド時代が一番よかった」。
#   実測でも Pod 版（_bak_remote3）には下記の機械注入が 1 つも存在せず、
#   生成 586 枚のうち顔アップ lead が入った 152 枚は【全件】LLM の英文からの誤検出で、
#   その 106 枚（70%）は LLM 自身が『性器/オーラル/尻に寄れ』と書いていた＝指示と正面衝突。
#   True で Pod 相当（機械注入を止める）／False で 2026-08-30 までの実装がそのまま戻る。
#   コードは一切消していないので、行き来して A/B できる。
KREA2_POD_PROMPT = True

_KREA2_CAM_LOW_LEAD = 'photographed from below at floor level, the lens aimed upward at her, she is seen from beneath her eye line, '
_KREA2_CAM_LOW_LEAD2 = 'photographed from ground level with the lens tilted sharply upward, an extreme worm-level view looking up at her from the floor, she looms above the very low camera, '
_KREA2_CAM_HIGH_LEAD = 'photographed from above her head, the lens angled downward onto her, she is seen from over her eye line, '
_KREA2_CAM_HIGH_LEAD2 = 'photographed steeply from overhead with the lens pointing straight down at her, a pronounced downward bird-level view looking down onto her, '
_KREA2_CAM_FULL_LEAD = 'her entire body fits inside the frame from the top of her head down to her feet, a wide head-to-toe framing with space around her, '
_KREA2_CAM_FULL_LEAD2 = 'her whole figure from head to feet is captured with room to spare, a full head-to-toe wide shot showing her legs and footwear completely, '
_KREA2_CAM_CLOSE_LEAD = 'framed tightly on her upper body with her face filling most of the frame, an intimate close framing, '
# ── 行為シーン（複数人の絡み）の検出（2026-08-30）──
#   LLM が 'Close-up shot ... focusing on the oral sex' と書くと close-up にマッチし、
#   「行為のアップ」が上の『顔アップ』lead に化けていた（クンニ系 94 枚すべてで発生）。
#   行為シーンでは close-up の意味が『顔』ではなく『接点』なので lead を分岐する。
#   単語境界の指定は使わない（非 raw 文字列に落ちるとバックスペースに化ける既知の罠を避ける）。
_KREA2_ACT_RE = re.compile(
    r'cunnilingus|cunni|licking her|lick(?:ing)? (?:her )?(?:clit|labia|pussy|vulva)'
    r'|tongue[^.]{0,40}(?:clit|labia|pussy|vulva|genital)'
    r'|between her legs|two [a-z ]{0,20}women|both women|sixty[- ]?nine|69 position'
    r'|face ?sitting|fellatio|blow ?job|penetrat|intercourse|straddl|scissoring'
    r'|クンニ|レズ|舐め|挿入|絡み|愛撫|フェラ', re.I)
_KREA2_CAM_CLOSE_LEAD_ACT = ('framed tightly on the point of contact between them, an intimate close '
                             'framing that still keeps both of their bodies inside the frame, ')
# 行為時の focus swap（顔ではなく接点に解像を寄せる）。
_KREA2_CAM_FOCUS_SWAPS_ACT = (
    ('crisp focus on the face', 'crisp focus on the point of contact between them'),
)
# 2 体が絡むシーンは融合（腕・胴の癒着）が最も起きやすいのに、従来は解剖補強が入らなかった。
# ユーザーが毎回手で 'bodies clearly separated with no merging' と書いていた分をコード側へ移す。
_KREA2_MULTI_BODY_CLAUSE = ('two distinct separate bodies with clearly defined boundaries between them, '
                            'no merging or fusing of limbs or torsos, '
                            'the correct number of arms and legs for each person')
# 「顔だけ解像」を「全身解像」へ置換する（削除でなく replace＝対象消滅時 no-op ＝ 08-16 I-1「crisp focus は残す」を破壊しない）。
_KREA2_CAM_FOCUS_SWAPS = (
    ('crisp focus on the face', 'crisp focus across her whole figure from head to feet, her face still sharp'),
    ('shallow depth of field with soft background bokeh', 'moderate depth of field that keeps her entire body sharp while the background stays gently soft'),
)
# 検出方向に応じて条件付きで negative へ足す（無条件だと cfg>1 で逆方向の要求を潰す）。cfg=1.0 では inert・/tune krea2_cfg 1.2 か /sampling angle で live。
_KREA2_CAM_NEG_LOW = 'high angle, looking down at her, overhead view, top-down shot'
_KREA2_CAM_NEG_HIGH = 'low angle, looking up at her, worm eye view, upward shot'
_KREA2_CAM_NEG_FULL = 'cropped body, close-up, bust shot, head and shoulders only, cut-off legs, cut-off feet'
_KREA2_CAM_NEG_CLOSE = 'full body, wide shot, distant framing'
# 日本語の打ち消し検出用（キーワード直後 8 文字以内にこれらが来たら否定＝そのヒットは無視）。
_KREA2_CAM_NEG_MARKERS = ('じゃなく', 'ではなく', 'じゃない', 'ではない', 'ないで', 'なしで', 'やめ', '禁止', '無し')
# A2 用: Krea2 は解剖破綻抑制を 1 つも持たない。cfg=1.0 で negative は inert なので positive に置くのが唯一効く。
# base cell4 の _ANATOMY_CLAUSE を優先し、無ければこのフォールバックを使う。
_KREA2_ANATOMY_FALLBACK = 'anatomically correct proportions, natural body proportions, correct limb count, no extra or fused body parts, natural leg-to-torso ratio, feet firmly planted on the ground'
# 手指の記述は Z-Image の手 Detailer positive を流用（全身時に最も露出する破綻）。
_KREA2_HAND_CLAUSE = 'accurate fingers, correct number of fingers, five fingers per hand'
# 直近のカメラ注入内容（Discord スポイラー/結果 dict 表示用。_KREA2_LAST_FD_STATUS と同設計）。
_KREA2_LAST_CAMERA = None
# 【Phase B】直近の img2img 構図参照（basename, denoise）。generate 側が結果 dict と Discord に載せる。
_KREA2_LAST_REF_IMAGE = None

# 【移植】_krea2_resolve_ref_image(channel_id) は Discord の /pose 依存だったので
#   末尾の _krea2_stage_ref_image(src_path) に置き換えた（参照画像はジョブの素材で渡る）。

# ── 【2026-08-16 B-7】ランタイム gloss sanitizer ─────────────────────────────────
# 会話 LLM が prompt に書く「テカテカ肌」表現（shiny / glossy skin / airbrushed / poreless 等）は
# プロが AI 生成だと見抜く最大の手掛かり。システムプロンプトで禁止しても LLM は書いてしまうので、
# WF へ渡る直前にコード側で物理的に落とす（プロンプト遵守に依存しない保証）。
#
# 過剰除去しないための設計:
#   * 艶形容詞は「肌系の名詞（skin / complexion / skin sheen）に直接かかっている時だけ」落とす。
#     → 'shiny synthetic dress'（生地の艶）、'glossy hair'、'glistening sweat' は残す。
#   * 単独語として落とすのは、写真では起こり得ない加工語（airbrushed / poreless / retouched / luster / wet-look）のみ。
#   * 'gloss' 単体は語彙から除外（'lip gloss' / 'glossy lips' を守るため。名詞 lips は肌系名詞に含めない）。
#   * 'oiled body' 等のユーザー明示指定は 'body' を肌系名詞に入れないことで温存する。
# 【2026-08-16 J 誤除去の修正】参考画像（逆光リムライト＋濡れ肌）を殺していた 2 点を是正:
#   J-1: 肌系名詞から 'sheen' / 'highlights' を撤去。'specular highlights' / 'rim highlights' /
#        'bokeh highlights' に艶形容詞が付くと丸ごと消え、画づくりの要である逆光ハイライトが死んでいた。
#        肌と明示的に結びつく 'skin sheen' だけは肌系名詞に残す（＋単独除去にも入れる）。
#   J-3: 'glistening' / 'dewy'（＋'wet' / 'damp' / 'moist'）は「濡れている事実」であって加工感ではないので
#        除去語から外し、艶語チェーンを分断しない中立トークンとして扱う
#        （'shiny glistening oily skin' → shiny/oily だけ落として 'glistening skin' を残す）。
#        同じ理由で単独除去からも 'skin glistens' を撤去（'skin shines' / 'skin gleams' はテカリなので残す）。
#   'wet-look'（＝レタッチ用語）は肌系名詞に係らなくても確実に落とすため単独除去へ移動。
_KREA2_GLOSS_ADJ = (
    'air-brushed|airbrushed|mirror-like|doll-like|blemish-free|pore-less|poreless|'
    'glimmering|gleaming|glowing|luminous|lustrous|retouched|porcelain|polished|'
    'immaculate|spotless|flawless|radiant|greasy|glossy|silky|satiny|satin|velvety|smooth|shiny|waxy|oily|plastic'
)
# 【J-3】濡れ・湿りの語＝除去しない。ただしチェーンは分断しない中立トークンとして扱う。
_KREA2_WET_ADJ = 'glistening|glistened|dewy|damp|moist|wet'
_KREA2_SKIN_NOUN = r'(?:skin(?:\s+texture|\s+tone|\s+surface|\s+sheen)?|complexion)'
# 艶形容詞の連なり（'shiny glowing ' / 'flawless and smooth '）を、直後が肌系名詞のときだけ削除する。
# 名詞自体は残す（'skin' 単体は無害。仕上げ句が後段で 'natural skin texture' を足すため文意も崩れない）。
# 【J-3】連なりに濡れ語が挟まっても分断せず、落とすのは艶語だけ（_krea2_strip_gloss の _chain 参照）。
# 【2026-08-16 J-2】否定形（'not airbrushed' / 'no glossy skin' / 'without retouched'）は消さない。
# 旧実装は 'not airbrushed skin' を 'not skin' に、仕上げ句の 'not airbrushed, not retouched' を 'not, not' に
# 壊していた（現状は sanitizer→clause 付加の順で実害が出ていないだけの潜在バグ）。否定は残すのが正しい。
_KREA2_GLOSS_NEG_LB = r'(?<!\bnot )(?<!\bno )(?<!\bwithout )'
_KREA2_GLOSS_ADJ_RE = re.compile(
    _KREA2_GLOSS_NEG_LB + r'\b((?:(?:' + _KREA2_GLOSS_ADJ + r'|' + _KREA2_WET_ADJ + r'|and)\s+){1,8})(?='
    + _KREA2_SKIN_NOUN + r'\b)', re.I)
# サニタイズを試みる上限文字数（超えたら原文をそのまま返す）。P0-2（2026-08-16）参照。
_KREA2_GLOSS_MAX_LEN = 4000
# 連なりを 1 トークンずつ分類するための単位パターン（艶語だけ group('adj') に入る）。
_KREA2_GLOSS_UNIT_RE = re.compile(
    r'(?P<adj>' + _KREA2_GLOSS_ADJ + r')|' + _KREA2_WET_ADJ + r'|and', re.I)
# 単独で落とす加工語（先行する強調語・冠詞ごと除去して 'strong luster' の残骸を作らない）。
_KREA2_GLOSS_STANDALONE_RE = re.compile(
    _KREA2_GLOSS_NEG_LB
    + r'\b(?:(?:strong|intense|heavy|high|extreme|very|beautiful|soft|subtle|healthy|natural|slight|a|an|the)\s+){0,6}'
    r'(?:air-brushed|airbrushed|photoshopped|retouched|pore-less|poreless|luster|lustre|'
    r'wet-look|wet\s+look|skin\s+sheen|'
    r'skin\s+gleams|skin\s+gleam|skin\s+shines|skin\s+shine)\b', re.I)
# 【2026-09-05】肌の艶が「光の名詞」に係る形（'strong oily highlights' / 'greasy sheen'）は
#   _KREA2_SKIN_NOUN（skin / complexion）に当たらないため sanitizer を素通りしていた。
#   実機 image_00906 の「AIっぽい・プラスチック肌」の主因がこれ（LLM が
#   'glistening skin with strong oily highlights' と書き、そのまま WF に入っていた）。
#   落とすのは oily / greasy / waxy / plastic の 4 語だけに限定する。
#   'specular highlights' / 'rim highlights' / 'bokeh highlights' は艶形容詞を伴わないので無傷。
#   'shiny highlights' / 'glossy highlights' は髪の色味を指しうるので**対象にしない**。
_KREA2_GLOSS_LIGHT_RE = re.compile(
    _KREA2_GLOSS_NEG_LB
    + r'\b(?:(?:with|and)\s+)?'
      r'(?:(?:strong|intense|heavy|high|extreme|very|bright|soft|subtle|slight|a|an|the)\s+){0,3}'
      r'(?:oily|greasy|waxy|plastic)\s+'
      r'(?:highlights?|sheen|glow|shine|gleam)\b', re.I)
# 除去後に残る接続詞・句読点の後始末（'with  and  complexion' → 'with complexion' 等）。
_KREA2_GLOSS_CLEANUP = [
    (re.compile(r'[ \t]+'), ' '),
    (re.compile(r'\bwith\s+and\b', re.I), 'with'),
    (re.compile(r'\band\s+and\b', re.I), 'and'),
    (re.compile(r'\b(?:with|and)\s*(?=[,.]|$)', re.I), ''),
    (re.compile(r',(?:\s*,)+'), ','),
    (re.compile(r'\s+'), ' '),
    (re.compile(r'\s+([,.])'), r'\1'),
]

# 【2026-08-17 F11】ユーザーが「つやつや肌」等を明示したのに sanitizer が落としていた
#   （スポイラーに「艶語を除去」とは出るが、明示指定を潰すのは指示追従の原則に反する）。
#   ユーザー発話に艶の明示があるときだけ除去を抑制する opt-out を用意する。
_KREA2_GLOSS_REQUEST_RE = re.compile(
    r'(つやつや|ツヤツヤ|ツヤ肌|つや肌|艶|テカ|てか|オイル|ローション|ぬめ|光沢|'
    r'glossy|oily|oiled|shiny|sheen|lotion)')


def _krea2_user_wants_gloss(text):
    """ユーザー発話に肌の艶の明示があるか（True なら _krea2_strip_gloss を通さない）。"""
    try:
        return bool(_KREA2_GLOSS_REQUEST_RE.search(str(text or '')))
    except Exception:
        return False


def _krea2_strip_gloss(prompt):
    """prompt から肌の艶・エアブラシ表現だけを除去して (cleaned, removed_list) を返す純関数。
    生地・髪・唇・汗の艶やユーザー明示のオイル等は落とさない（肌系名詞に係る語だけが対象）。
    【2026-08-16 J】逆光ハイライト（specular / rim / bokeh highlights）と濡れ肌（glistening / wet / dewy）も
    落とさない＝参考画像の光学表現を殺さない。"""
    _txt = str(prompt or '')
    if not _txt.strip():
        return _txt, []
    # ── P0-2（2026-08-16）: 長大入力ではサニタイズを丸ごとスキップして原文を返す ──
    #   _KREA2_GLOSS_ADJ_RE は連なり（(?:…\s+)+）+ 後読みで O(n^2) 挙動になり、実測 10 万字で 83 秒。
    #   re は GIL を離さないので bot のイベントループごと固まり `/stop` すら届かなくなる（今回の事故の前提条件）。
    #   プロンプトを切り詰めると生成内容が変わるため「切らずにスキップ」＝内容非破壊の安全側にする。
    if len(_txt) > _KREA2_GLOSS_MAX_LEN:
        return _txt, []
    _removed = []

    def _cap(_m):
        _s = _m.group(0).strip()
        if _s:
            _removed.append(_s)
        return ' '

    def _chain(_m):
        # 肌系名詞に係る修飾語の連なりから「艶語だけ」を落とし、濡れ語（glistening / wet 等）は残す。
        _units = list(_KREA2_GLOSS_UNIT_RE.finditer(_m.group(1)))
        _drop = [_u.group(0) for _u in _units if _u.group('adj')]
        if not _drop:
            return _m.group(0)  # 艶語ゼロ（'glistening wet skin' 等）＝一切触らない
        _removed.extend(_drop)
        _keep = [_u.group(0) for _u in _units if not _u.group('adj')]
        while _keep and _keep[0].lower() == 'and':
            _keep.pop(0)
        while _keep and _keep[-1].lower() == 'and':
            _keep.pop()
        return (' '.join(_keep) + ' ') if _keep else ' '

    _out = _KREA2_GLOSS_ADJ_RE.sub(_chain, _txt)
    _out = _KREA2_GLOSS_STANDALONE_RE.sub(_cap, _out)
    _out = _KREA2_GLOSS_LIGHT_RE.sub(_cap, _out)
    if not _removed:
        return _txt, []
    for _pat, _rep in _KREA2_GLOSS_CLEANUP:
        _out = _pat.sub(_rep, _out)
    _out = _out.strip(' ,')
    # 全部消えてしまった等の異常時は原文を返す（生成を壊さない安全側）
    if not _out.strip():
        return _txt, []
    return _out, _removed

# 直近の _krea2_strip_gloss で除去した艶語（Discord スポイラー表示用。_KREA2_LAST_FD_STATUS と同じ設計）。
_KREA2_LAST_GLOSS_STRIPPED = None

def _krea2_age_anchor(age):
    """krea2_age(18-45) から (先頭アンカー文, negative) を作る。
    年齢を上げると若年抑制 negative を外し、童顔抑制 negative を足して実年齢に寄せる。
    肌の記述はユーザー/LLM プロンプト側の自由領域（日焼け跡・オイル肌等と競合するためアンカーには入れない。2026-07-02 追従性監査）。"""
    try:
        age = int(round(float(age)))
    except Exception:
        age = 21
    age = max(18, min(45, age))
    if age <= 23:
        anchor = f'a youthful Japanese girl around {age} years old, fresh young face, '
        neg = _KREA2_NEGATIVE_BASE + _KREA2_NEG_YOUNG
    elif age <= 29:
        anchor = f'a young Japanese woman around {age} years old, natural youthful adult face, '
        neg = _KREA2_NEGATIVE_BASE
    elif age <= 36:
        anchor = f'a Japanese woman around {age} years old, refined mature adult face, '
        neg = _KREA2_NEGATIVE_BASE + _KREA2_NEG_MATURE
    else:
        anchor = f'an elegant mature Japanese woman around {age} years old, graceful adult features, '
        neg = _KREA2_NEGATIVE_BASE + _KREA2_NEG_MATURE
    return anchor, neg

# ── 【Phase A A1】カメラアングル検出器（純関数・_prompt_adherence_clauses と同型）─────────────
# 英語は「カメラ文脈が伴う形」だけを拾う（light from above / water from below や、
# few-shot の flushed face looking down at the viewer〔被写体が見下ろす＝カメラは低い＝逆〕を誤爆しない）。
_CAM_LOW_EN_RE = re.compile(
    r"low[ -]angle|worm'?s?[ -]?eye|worm[ -]level|"
    r"looking up at (?:her|the subject|the woman|him)|"
    r"upward (?:angle|view|shot|tilt)|"
    r"(?:camera|lens)[^.]{0,25}?(?:on|at|near|placed on) the floor|"
    r"(?:shot|photographed|taken|seen|captured) from below|"
    r"from below[^.]{0,25}?(?:looking up|up at|at her|upward|the camera|the lens)")
_CAM_HIGH_EN_RE = re.compile(
    r"high[ -]angle|bird'?s?[ -]?eye|bird[ -]level|overhead (?:shot|view|angle|camera)|top[ -]down|"
    r"looking down at (?:her|the subject|the woman)|"
    r"downward (?:angle|view|shot|tilt)|"
    r"(?:shot|photographed|taken|seen|captured) from above|"
    r"from above[^.]{0,25}?(?:looking down|down at|onto her|downward)")
_CAM_FULL_EN_RE = re.compile(
    r"full[ -]?body|full[ -]length|full[ -]figure|head[ -]to[ -]toe|head to toe|"
    r"head to feet|from head to (?:feet|toe)|whole body|entire body|full[ -]?shot|"
    r"wide shot (?:of|showing)")
_CAM_CLOSE_EN_RE = re.compile(
    r"close[ -]?up|bust[ -]?shot|bust[ -]?up|head and shoulders|"
    r"tight (?:crop|framing|shot)|portrait crop|face fills the frame|"
    r"upper[ -]body (?:shot|crop|framing)")
_CAM_LOW_JP = ('ローアングル', '低アングル', '仰角', '見上げ', 'あおり', 'アオリ', '煽り', '床から', '下から', 'ローポジ')
_CAM_HIGH_JP = ('ハイアングル', '俯瞰', '見下ろし', '真俯瞰', '鳥瞰')
_CAM_FULL_JP = ('全身', 'フルポーズ', 'フルショット', 'フルボディ', '足先まで', '頭から足', '頭からつま先', '立ち姿全身')
_CAM_CLOSE_JP = ('クローズアップ', 'バストアップ', '顔アップ', 'ドアップ', '寄りで', '上半身', '顔寄り')

def _cam_jp_pos(text, kw):
    """kw が text 内に「否定されずに」現れる最初の位置。無ければ -1（打ち消しは先剥がしせず tail 8 文字で判定）。"""
    idx = 0
    while True:
        i = text.find(kw, idx)
        if i < 0:
            return -1
        tail = text[i + len(kw): i + len(kw) + 8]
        if not any(m in tail for m in _KREA2_CAM_NEG_MARKERS):
            return i
        idx = i + len(kw)

def _cam_axis(text, jp_words, en_re, jp_words2, en_re2, label1, label2):
    """1 軸（height=low/high, framing=full/close）の検出。JP＋EN のヒット位置を集め、後に出た方が勝つ。"""
    if not text:
        return None
    hits = []
    for kw in jp_words:
        p = _cam_jp_pos(text, kw)
        if p >= 0:
            hits.append((p, label1))
    for kw in jp_words2:
        p = _cam_jp_pos(text, kw)
        if p >= 0:
            hits.append((p, label2))
    tl = text.lower()
    for m in en_re.finditer(tl):
        hits.append((m.start(), label1))
    for m in en_re2.finditer(tl):
        hits.append((m.start(), label2))
    if not hits:
        return None
    hits.sort()
    return hits[-1][1]

def _krea2_cam_height(text):
    return _cam_axis(str(text or ''), _CAM_LOW_JP, _CAM_LOW_EN_RE, _CAM_HIGH_JP, _CAM_HIGH_EN_RE, 'low', 'high')

def _krea2_cam_framing(text):
    return _cam_axis(str(text or ''), _CAM_FULL_JP, _CAM_FULL_EN_RE, _CAM_CLOSE_JP, _CAM_CLOSE_EN_RE, 'full', 'close')

def _krea2_is_act_scene(prompt, user_text=''):
    """複数人の行為シーンか（2026-08-30）。

    close-up の意味（顔か接点か）と、解剖・多体分離の補強要否を分けるために使う。
    カメラ軸が 1 つも検出されないプロンプトでも判定できるよう、独立した関数にしている。
    """
    try:
        return bool(_KREA2_ACT_RE.search(str(prompt or '') + ' ' + str(user_text or '')))
    except Exception:
        return False

def _krea2_camera_spec(prompt, user_text='', tuning=None):
    """カメラアングルの機械注入スペックを返す。None なら呼び出し側は 1 バイトも変えない（ゲート型）。
    user_text（ユーザーの生発話・日本語）を prompt（LLM の英語）より優先する。"""
    t = tuning or {}
    try:
        # Pod モードでは既定 OFF（/tune krea2_camera 1 で個別に復帰できる）
        _cam_default = 0 if KREA2_POD_PROMPT else 1
        if not int(float(t.get('krea2_camera', _cam_default))):
            return None
    except Exception:
        pass
    try:
        strength = float(t.get('krea2_camera_strength', 1.0))
    except Exception:
        strength = 1.0
    if strength <= 0:
        return None  # /tune krea2_camera_strength 0 → 無効（byte 一致を保つ）
    try:
        swap_on = int(float(t.get('krea2_camera_focus_swap', 1)))
    except Exception:
        swap_on = 1
    _up = str(user_text or '')
    _pp = str(prompt or '')
    # user_text（日本語）を優先。無い軸だけ prompt（英語）で補う。
    h = _krea2_cam_height(_up) or _krea2_cam_height(_pp)
    f = _krea2_cam_framing(_up) or _krea2_cam_framing(_pp)
    if not h and not f:
        return None
    strong = strength >= 2
    act = _krea2_is_act_scene(_pp, _up)
    lead = ''
    neg = []
    parts = []
    if h == 'low':
        lead += (_KREA2_CAM_LOW_LEAD2 if strong else _KREA2_CAM_LOW_LEAD)
        neg.append(_KREA2_CAM_NEG_LOW)
        parts.append('low angle')
    elif h == 'high':
        lead += (_KREA2_CAM_HIGH_LEAD2 if strong else _KREA2_CAM_HIGH_LEAD)
        neg.append(_KREA2_CAM_NEG_HIGH)
        parts.append('high angle')
    if f == 'full':
        lead += (_KREA2_CAM_FULL_LEAD2 if strong else _KREA2_CAM_FULL_LEAD)
        neg.append(_KREA2_CAM_NEG_FULL)
        parts.append('full body')
    elif f == 'close':
        if act:
            # 行為シーンの『アップ』は顔ではなく接点。顔 lead を当てると 2 体の構図が壊れる。
            lead += _KREA2_CAM_CLOSE_LEAD_ACT
            # _KREA2_CAM_NEG_CLOSE（full body, wide shot…）は 2 体を収める枠を否定するので足さない。
            parts.append('close-up(接点)')
        else:
            lead += _KREA2_CAM_CLOSE_LEAD
            neg.append(_KREA2_CAM_NEG_CLOSE)
            parts.append('close-up')
    swap_focus = bool(swap_on) and (f == 'full' or h == 'low' or (act and f == 'close'))
    return {
        'height': h, 'framing': f, 'lead': lead, 'neg': neg,
        'swap_focus': swap_focus, 'strength': strength, 'act': act,
        'focus_swaps': (_KREA2_CAM_FOCUS_SWAPS_ACT if (act and f == 'close')
                        else _KREA2_CAM_FOCUS_SWAPS),
        'desc': ' + '.join(parts) + f'（focus swap {"ON" if swap_focus else "OFF"}, strength {strength:g}）',
    }

def _krea2_resolve_face_trigger(face_lora):
    """Krea2 顔 LoRA のトリガーを必ず解決する。
    LORA_TRIGGERS 登録済みはそれを使い、未登録（学習ノート出力 {trigger}_krea2_rank{R}_s{S}.safetensors 等）は
    ファイル名から導出する。これで /lora で選んだ顔 LoRA のトリガーが常にプロンプトへ入る。"""
    if not face_lora or not face_lora.get('file'):
        return None
    trg = face_lora.get('trigger')
    # まず LORA_TRIGGERS の登録トリガーを照合（kira-krea2-face.safetensors → kira_krea2, 等）。
    # ここを見ないとファイル名から誤ったトリガー（kira-krea2-face,）を導出してしまう。
    if not trg:
        trg = _resolve_lora_trigger(face_lora['file'])
    if not trg:
        # 【2026-08-16 C-2】学習ノート命名（{trigger}_krea2_rank{R}_s{S}.safetensors）のときだけ導出する。
        # 旧実装はマーカーが無くてもファイル名そのものをトリガーにしており、'Krea2-realism-V1.safetensors' 等の
        # 品質系 LoRA で 'Krea2-realism-V1,' という無意味トークンをプロンプト最先頭に注入していた（追従を汚す）。
        _b = str(face_lora['file']).rsplit('/', 1)[-1].rsplit('.', 1)[0]
        # 【2026-08-17 P5-9】マーカー照合を大小文字非依存にする。
        #   旧実装は完全一致だったため 'Mika_Krea2_rank16.safetensors' のように大文字混じりで
        #   学習した LoRA ではマーカーに当たらず、トリガーが丸ごと落ちていた（顔が乗らない）。
        _bl = _b.lower()
        _idx = -1
        for _mk in ('_krea2_rank', '_rank', '_krea2'):
            _i = _bl.find(_mk)
            if _i >= 0:
                _idx = _i
                break
        if _idx >= 0:
            _b = _b[:_idx].strip('_-')
            trg = (_b + ',') if _b else None
        else:
            trg = None  # LORA_TRIGGERS 未登録かつ学習命名でない → トリガー無し（捏造しない）
    if trg and not trg.rstrip().endswith(','):
        trg = trg.rstrip() + ','
    return trg

def _trigger_present(trigger, text):
    """トリガー語が text 内に「独立したトークン」として既に在るか（カンマ/空白/文頭文末が境界）。
    部分一致（'kira,' が 'akira'/'kirakira' に誤マッチ）を避けるため境界チェックする。"""
    if not trigger or not text:
        return False
    _core = str(trigger).rstrip(', ').lower()
    if not _core:
        return False
    return bool(re.search(r'(?:^|[,\s])' + re.escape(_core) + r'(?:[,\s]|$)', str(text).lower()))

# 直近の _build_krea2_wf での顔 LoRA 適用状態（applied/未適用理由）。generate 側が結果 dict に載せて可視化する。
_KREA2_LAST_FACE_LORA_STATUS = None
# 直近の FaceDetailer 適用状態（applied/disabled/node_missing/model_missing）。無言 skip をやめて Discord に可視化する（2026-08-15 C-5）。
_KREA2_LAST_FD_STATUS = None

def _build_krea2_wf(prompt, negative='', width=1024, height=1280, seed=None, scene_type='solo',
                     sampler='euler', face_lora=None, tuning=None, ckpt_override=None,
                     ref_image_path=None, ref_denoise=0.65):
    """Krea2 Turbo の API WF dict を構築する。LoRA は動的直列チェーン。"""
    global _KREA2_LAST_FACE_LORA_STATUS, _KREA2_LAST_FD_STATUS
    import random as _rnd
    if seed is None:
        seed = _rnd.randint(0, 2**63)
    t = tuning or {}
    # ── 高速モード（/tune krea2_fast 1）: 2-pass と FaceDetailer を切り steps を 8 に落として 1 枚の生成時間を短縮 ──
    #   既定 0＝従来どおり（2-pass ON・FaceDetailer ON・steps 12）。品質とのトレードオフ。
    if int(t.get('krea2_fast', 0) or 0):
        try:
            _fs = int(float(t.get('krea2_steps', 12) or 12))
        except Exception:
            _fs = 12
        t = {**t, 'krea2_2pass': 0, 'krea2_face_detailer': 0, 'krea2_steps': min(_fs, 8)}
    # ── ショットパック（/tune krea2_shot_pack 1）: 画質をパックの値で上書きする ──
    #   phone ブロックより前に置く（ここで krea2_phone=1 を立て、下の phone 側が 2-pass を切る）。
    t = _krea2_apply_shot_pack(t)
    # ── スマホ撮り（/tune krea2_phone 1・既定 ON）──
    #   2-pass は 1.5x で作り直すので「作品写真」になる最大の要因。切る。
    #   FaceDetailer は完全 OFF にすると引きの絵で顔が壊れるので、denoise を抑えるに留める。
    if int(t.get('krea2_phone', KREA2_DEFAULTS.get('krea2_phone', 0)) or 0):
        try:
            _pfd = float(t.get('krea2_fd_denoise', 0.35) or 0.35)
        except Exception:
            _pfd = 0.35
        t = {**t, 'krea2_2pass': 0, 'krea2_fd_denoise': min(_pfd, 0.25)}
    _sampler = str(t.get('krea2_sampler', sampler or 'euler') or 'euler')
    _scheduler = str(t.get('krea2_scheduler', 'simple') or 'simple')
    _fd_sampler = str(t.get('krea2_fd_sampler', _sampler) or _sampler)
    _fd_scheduler = str(t.get('krea2_fd_scheduler', _scheduler) or _scheduler)
    try:
        _fd_steps = int(float(t.get('krea2_fd_steps', 9)))
    except Exception:
        _fd_steps = 9
    _fd_steps = max(1, min(50, _fd_steps))

    # 中核カスタムノードの実在ゲート（cell4 の _node_ok を使う。未定義環境では True＝従来挙動）
    def _nok(_nt):
        try:
            return _node_ok(_nt)
        except Exception:
            return True

    # B-CKPT: 選択 ckpt が非 Krea2（z_image）アーキなら警告（非 Krea2 UNet を Krea2 CLIP/VAE で回すと激破綻）。表示のみ・生成は続行。
    if ckpt_override:
        try:
            _probe = globals().get('_ckpt_arch_probe')
            if _probe:
                _arch = _probe(f'{COMFY_DIR}/models/diffusion_models/{ckpt_override}')
                if _arch == 'z_image':
                    print(f"⚠️ /checkpoint {ckpt_override} は非 Krea2（z_image）アーキ → Krea2 CLIP/VAE で激破綻の恐れ。/checkpoint_reset か Krea2 系 ckpt を選んでください")
        except Exception:
            pass

    wf = {
        '1': {'class_type': 'UNETLoader', 'inputs': {'unet_name': ckpt_override or _KREA2_MODEL, 'weight_dtype': 'default'}},
        '2': {'class_type': 'CLIPLoader', 'inputs': {'clip_name': _KREA2_TE_NAME, 'type': 'krea2'}},
        '3': {'class_type': 'VAELoader', 'inputs': {'vae_name': 'qwen_image_vae.safetensors'}},
        '4': {'class_type': 'EmptyLatentImage', 'inputs': {'width': width, 'height': height, 'batch_size': 1}},
        '5': {'class_type': 'CLIPTextEncode', 'inputs': {'clip': ['2', 0], 'text': prompt}},
        '7': {'class_type': 'CLIPTextEncode', 'inputs': {'clip': ['2', 0], 'text': negative}},
    }

    # ── positive conditioning チェーン（5 → [6 Rebalance] → [8 SeedVariance] → KSampler）──
    # 中核カスタムノードが 未導入なら挿入せず、下流参照を上流ソースへ張り替える（graceful degrade）。
    # ノード欠落のまま挿入すると /prompt が missing_node_type で 400 になるためゲートする。
    _rebalance_src = ['5', 0]  # ConditioningKrea2Rebalance 出力 or 前段 CLIPTextEncode
    if _nok('ConditioningKrea2Rebalance'):
        wf['6'] = {'class_type': 'ConditioningKrea2Rebalance', 'inputs': {
            'conditioning': ['5', 0],
            'multiplier': 1.0,
            'per_layer_weights': '1.0,1.0,1.0,1.0,1.0,1.0,1.0,2.5,5.0,1.1,4.0,1.0',
        }}
        _rebalance_src = ['6', 0]
    else:
        print('  ⚠️ 品質低下: ConditioningKrea2Rebalance ノード未導入 → NSFW リバランス無効（setup_local.py を再実行してください）')

    _pos_src = _rebalance_src  # SeedVariance 出力 or _rebalance_src（KSampler positive の最終ソース）
    if _nok('SeedVarianceEnhancerKrea2Turbo'):
        wf['8'] = {'class_type': 'SeedVarianceEnhancerKrea2Turbo', 'inputs': {
            'conditioning': _rebalance_src,
            'randomize_percent': 50.0, 'auto_strength_factor': 1.0,
            'strength': float(t.get('krea2_variance_strength', 10.0)),  # 既定 10.0（2026-07-04 追従度改修で 20.0→10.0。positive conditioning への直列ノイズを抑え衣装/背景/日焼け跡等の微細指定を通す。seed 多様性が要る量産は /tune krea2_variance_strength 20）
            'noise_insert': 'noise on beginning steps', 'steps_switchover_percent': 25,
            'seed': seed, 'mask_starts_at': 'beginning', 'mask_percent': 0.0,
            'log_to_console': False,
        }}
        _pos_src = ['8', 0]
    else:
        print('  ⚠️ 品質低下: SeedVarianceEnhancerKrea2Turbo ノード未導入 → seed 多様性が低下（setup_local.py を再実行してください）')

    # ── LoRA 動的直列チェーン ──
    _model_out = ['1', 0]  # UNETLoader 出力
    _next_id = 20

    # 品質系 3 本（常時ON、strength>0 かつファイル存在でゲート）
    # 【2026-08-17 E2】旧実装は strength>0 なのにファイルが無いと**無通知でスキップ**しており、
    #   「/tune krea2_realism_strength 0.7 は成功と返るのに絵が変わらない」の直接原因だった。
    #   要求されたが適用できなかったものを status に集約し、generate 側が Discord と LLM に伝える。
    _lora_skipped = []   # [{'file','tune_key','strength','reason'}]
    for _ql in _KREA2_QUALITY_LORAS:
        _str = float(t.get(_ql['tune_key'], _ql['default']))
        _ql = dict(_ql, file=_krea2_lora_path(_ql['file']))   # カテゴリ整理に追従
        _path = os.path.join(_krea2_lora_dir, _ql['file'])
        if _str > 0 and os.path.exists(_path):
            _nid = str(_next_id)
            wf[_nid] = {'class_type': 'LoraLoaderModelOnly', 'inputs': {
                'model': _model_out, 'lora_name': _lora_wf_name(_ql['file']), 'strength_model': _str,
            }}
            _model_out = [_nid, 0]
            _next_id += 1
        elif _str > 0:
            _lora_skipped.append({'file': _ql['file'], 'tune_key': _ql['tune_key'],
                                  'strength': _str, 'reason': 'file_not_found'})
            print(f"  ⚠️ 品質 LoRA 未適用（ファイル無し）: {_path}  ← /tune {_ql['tune_key']} は効きません")

    # 顔/追加 LoRA（チャンネルでスタック）— 追加順に直列チェーン。face_lora は list（複数）でも dict（後方互換）でも可。
    # 適用/欠落/未選択を _KREA2_LAST_FACE_LORA_STATUS に記録（無言スキップをやめる）。
    _fl_list = face_lora if isinstance(face_lora, list) else ([face_lora] if face_lora else [])
    _applied_loras = []
    _fd_face_boost = []   # 行為シーンで削った顔 LoRA の残差（FaceDetailer だけ元に戻す）
    _missing_loras = []
    for _flr in _fl_list:
        if not _flr or not _flr.get('file'):
            continue
        _fl_path = os.path.join(_krea2_lora_dir, _flr['file'])
        _fl_s = _flr.get('strength', 0.8) * float(t.get('krea2_face_strength', 1.0))
        # 【2026-09-03 実測】顔 LoRA は顔を正面から写した素材で学習されているため、行為シーンで強いと
        #   構図ごと正面へ引っ張る（同一 seed で 0.6=正面向きの手コキ / 0.3=正しいバック / 外す=正しいバック）。
        #   行為シーンのときだけ係数を掛ける。solo は係数 1.0＝従来と完全に同じ。
        #   /tune krea2_act_face_scale 1.0 で無効化できる（戻す手段を残す）。
        _fl_full = max(0.05, min(1.5, _fl_s))   # 減衰前（FaceDetailer で戻す用）
        if scene_type in ('oral', 'sex', 'pov', 'lesbian'):
            try:
                _fl_s *= float(t.get('krea2_act_face_scale', 0.5))
            except (TypeError, ValueError):
                pass
        _fl_s = max(0.05, min(1.5, _fl_s))
        if os.path.exists(_fl_path):
            _nid = str(_next_id)
            wf[_nid] = {'class_type': 'LoraLoaderModelOnly', 'inputs': {
                'model': _model_out, 'lora_name': _lora_wf_name(_flr['file']), 'strength_model': _fl_s,
            }}
            _model_out = [_nid, 0]
            _next_id += 1
            _applied_loras.append({'file': _flr['file'], 'strength': _fl_s})
            if _fl_full > _fl_s + 0.001:
                # 顔パスで元の強さに戻すための残差（LoRA の重みは線形加算）
                _fd_face_boost.append({'file': _flr['file'], 'residual': _fl_full - _fl_s})
        else:
            _missing_loras.append(_flr['file'])
            print(f"⚠️ LoRA ファイルが見つからないため未適用: {_fl_path}")
    if _applied_loras:
        _KREA2_LAST_FACE_LORA_STATUS = {'applied': True, 'loras': _applied_loras, 'missing': _missing_loras,
                                        'file': _applied_loras[0]['file'], 'strength': _applied_loras[0]['strength']}
    elif _missing_loras:
        _KREA2_LAST_FACE_LORA_STATUS = {'applied': False, 'file': _missing_loras[0],
                                        'reason': 'file_not_found', 'missing': _missing_loras}
    else:
        _KREA2_LAST_FACE_LORA_STATUS = {'applied': False, 'file': None, 'reason': 'not_selected'}

    # NSFW 系 2 本（herpov=男性POV=hetero oral/sex 限定 / nud3=ヌード強化=oral/sex/lesbian またはヌードプロンプト検出。strength>0 かつファイル存在。2026-07-10 lesbian 追加）
    # participant-aware ゲート: 男性機構(herpov)は男性のいる hetero のみ、ヌード強化(nud3)は女性同士(lesbian)でも発火。
    # 将来 lesbian 専用 LoRA を入れる場合は _KREA2_NSFW_LORAS に追加し、その _gate_scenes に 'lesbian' を含める。
    _nude_prompt = _krea2_prompt_is_nude(prompt) and int(t.get('krea2_nud3_auto', 1))
    for _nl in _KREA2_NSFW_LORAS:
        _is_nud3 = 'nud3' in _nl['file']
        _gate_scenes = ('oral', 'sex', 'lesbian') if _is_nud3 else ('oral', 'sex')
        if scene_type not in _gate_scenes and not (_is_nud3 and _nude_prompt):
            continue
        _str = float(t.get(_nl['tune_key'], _nl['default']))
        _nl = dict(_nl, file=_krea2_lora_path(_nl['file']))   # カテゴリ整理に追従
        _path = os.path.join(_krea2_lora_dir, _nl['file'])
        if _str > 0 and os.path.exists(_path):
            _nid = str(_next_id)
            wf[_nid] = {'class_type': 'LoraLoaderModelOnly', 'inputs': {
                'model': _model_out, 'lora_name': _lora_wf_name(_nl['file']), 'strength_model': _str,
            }}
            _model_out = [_nid, 0]
            _next_id += 1
        elif _str > 0:
            # 【2026-08-17 E2】ゲートは通ったのにファイルが無い＝要求されたが未適用（無通知だった）
            _lora_skipped.append({'file': _nl['file'], 'tune_key': _nl['tune_key'],
                                  'strength': _str, 'reason': 'file_not_found'})
            print(f"  ⚠️ NSFW LoRA 未適用（ファイル無し）: {_path}  ← /tune {_nl['tune_key']} は効きません")
    globals()['_KREA2_LAST_LORA_SKIPPED'] = _lora_skipped

    # ── 【Phase B】img2img 構図制御（ref_image_path があるときだけ pass1 の latent を参照画像から作る）──
    #   None なら _lat_src=['4',0] / _p1_denoise=1.0 = 現行と WF byte 一致（_mot_lora_ok / _node_ok と同じゲート型）。
    #   既存の 2-pass(30-33)・FaceDetailer(fd)・Rebalance(6)・SeedVariance(8) の配線には一切触れない。
    _lat_src = ['4', 0]
    _p1_denoise = 1.0
    if ref_image_path:
        try:
            _rdn = max(0.3, min(0.9, float(ref_denoise)))
        except Exception:
            _rdn = 0.65
        wf['img2img_load'] = {'class_type': 'LoadImage', 'inputs': {'image': ref_image_path}}
        wf['img2img_scale'] = {'class_type': 'ImageScale', 'inputs': {
            'image': ['img2img_load', 0], 'upscale_method': 'lanczos',
            'width': width, 'height': height, 'crop': 'center'}}
        wf['img2img_enc'] = {'class_type': 'VAEEncode', 'inputs': {
            'pixels': ['img2img_scale', 0], 'vae': ['3', 0]}}
        _lat_src = ['img2img_enc', 0]
        _p1_denoise = _rdn
    # KSampler → VAEDecode → SaveImage
    wf['10'] = {'class_type': 'KSampler', 'inputs': {
        'model': _model_out, 'positive': _pos_src, 'negative': ['7', 0],
        'latent_image': _lat_src,
        'seed': seed, 'steps': int(t.get('krea2_steps', 12)),
        'cfg': float(t.get('krea2_cfg', 1.0)),  # 既定 1.0=現行（negative は inert）。1.1-1.5 で negative が効き始める（速度低下とトレードオフ）
        'sampler_name': _sampler, 'scheduler': _scheduler, 'denoise': _p1_denoise,
    }}
    # ── 2-pass アップスケールリファイン（参考WF Subgraph4 "Run" 由来。既定 ON＝常時有効） ──
    _decode_source = ['10', 0]
    _2pass = int(t.get('krea2_2pass', 1))
    if _2pass:
        _upscale = float(t.get('krea2_upscale', 1.5))
        _p2_denoise = float(t.get('krea2_pass2_denoise', 0.15))
        _p2_steps = int(t.get('krea2_pass2_steps', 4))
        wf['30'] = {'class_type': 'VAEDecode', 'inputs': {'samples': ['10', 0], 'vae': ['3', 0]}}
        wf['31'] = {'class_type': 'ImageScaleBy', 'inputs': {'image': ['30', 0], 'upscale_method': 'lanczos', 'scale_by': _upscale}}
        wf['32'] = {'class_type': 'VAEEncode', 'inputs': {'pixels': ['31', 0], 'vae': ['3', 0]}}
        wf['33'] = {'class_type': 'KSampler', 'inputs': {
            'model': _model_out, 'positive': _rebalance_src, 'negative': ['7', 0],
            'latent_image': ['32', 0],
            'seed': seed, 'steps': _p2_steps, 'cfg': float(t.get('krea2_cfg', 1.0)),
            'sampler_name': _sampler, 'scheduler': _scheduler, 'denoise': _p2_denoise,
        }}
        _decode_source = ['33', 0]
    wf['11'] = {'class_type': 'VAEDecode', 'inputs': {'samples': _decode_source, 'vae': ['3', 0]}}
    wf['12'] = {'class_type': 'SaveImage', 'inputs': {'images': ['11', 0], 'filename_prefix': 'krea2/image'}}

    # ── 後処理チェーン（最終 VAEDecode node11 → 後処理 → SaveImage node12）──
    # 最終画像ソースを変数で管理し、SaveImage(12) の images を張り替える（last-wins）。
    _img_out = ['11', 0]
    # B. FaceDetailer（既定 ON）: 顔だけ再サンプリングして品質向上。
    # bbox モデル（face_yolov8m.pt）が未配置なら graceful skip（Impact-Pack/モデル欠落で /prompt を落とさない）。
    _fd_on = int(t.get('krea2_face_detailer', 1))
    _fd_denoise = float(t.get('krea2_fd_denoise', 0.35))
    # FaceDetailer の顔作り直しを弱めて本人性を保持（既定ON・/tune krea2_fd_preserve_face 0 で従来 0.35・LoRA有無に関わらず発火＝別人化の常時要因を根治）
    if int(t.get('krea2_fd_preserve_face', 1)):
        _fd_denoise = min(_fd_denoise, float(t.get('krea2_fd_face_denoise', 0.3)))
    _fd_bbox_path = os.path.join(f'{COMFY_DIR}/models/ultralytics/bbox', 'face_yolov8m.pt')
    # 適用/未適用理由を _KREA2_LAST_FD_STATUS に記録（無言 skip をやめ generate 側が Discord に可視化）。
    if not _fd_on or _fd_denoise <= 0:
        _KREA2_LAST_FD_STATUS = {'applied': False, 'reason': 'disabled'}
        _fd_on = 0
    elif not (_nok('FaceDetailer') and _nok('UltralyticsDetectorProvider')):
        print('  ⚠️ FaceDetailer/UltralyticsDetectorProvider ノード未導入 → skip（setup_local.py を再実行して Impact-Pack を入れてください）')
        _KREA2_LAST_FD_STATUS = {'applied': False, 'reason': 'node_missing'}
        _fd_on = 0
    elif not os.path.exists(_fd_bbox_path):
        print(f'  ⚠️ FaceDetailer ON だが face_yolov8m.pt が未配置 → skip（setup 再実行で配置）')
        _KREA2_LAST_FD_STATUS = {'applied': False, 'reason': 'model_missing'}
        _fd_on = 0
    else:
        _KREA2_LAST_FD_STATUS = {'applied': True}
    if _fd_on and _fd_denoise > 0:
        wf['fd_bbox'] = {'class_type': 'UltralyticsDetectorProvider',
                         'inputs': {'model_name': 'bbox/face_yolov8m.pt'}}
        # 【2026-09-03】構図は本サンプリングが決め、顔は FaceDetailer が描き直す。
        #   行為シーンで削った顔 LoRA を、ここだけ残差分を足して元の強さに戻す
        #   ＝構図（弱い顔 LoRA）と本人性（強い顔 LoRA）を両立させる。
        #   /tune krea2_act_face_fd_restore 0 で無効化。
        _fd_model = _model_out
        if _fd_face_boost and int(t.get('krea2_act_face_fd_restore', 1)):
            for _bi, _b in enumerate(_fd_face_boost):
                _bid = 'fd_face{}'.format(_bi)
                wf[_bid] = {'class_type': 'LoraLoaderModelOnly', 'inputs': {
                    'model': _fd_model, 'lora_name': _lora_wf_name(_b['file']),
                    'strength_model': round(_b['residual'], 4)}}
                _fd_model = [_bid, 0]
        wf['fd'] = {'class_type': 'FaceDetailer', 'inputs': {
            'image': _img_out, 'model': _fd_model, 'clip': ['2', 0], 'vae': ['3', 0],
            'positive': _rebalance_src, 'negative': ['7', 0], 'bbox_detector': ['fd_bbox', 0],
            'guide_size': 512, 'guide_size_for': True, 'max_size': 1024,
            'seed': seed, 'steps': _fd_steps, 'cfg': float(t.get('krea2_cfg', 1.0)),
            'sampler_name': _fd_sampler, 'scheduler': _fd_scheduler, 'denoise': _fd_denoise,
            'feather': 40, 'noise_mask': False, 'force_inpaint': False,
            'bbox_threshold': 0.5, 'bbox_dilation': 10, 'bbox_crop_factor': 3.0,
            'sam_detection_hint': 'center-1', 'sam_dilation': 0, 'sam_threshold': 0.93,
            'sam_bbox_expansion': 0, 'sam_mask_hint_threshold': 0.7,
            'sam_mask_hint_use_negative': 'False', 'drop_size': 10, 'wildcard': '',
            'cycle': 1, 'inpaint_model': False, 'noise_mask_feather': 40}}
        _img_out = ['fd', 0]
    # A. Wan2.1 VAE 2x 精細化（既定 OFF・トグル + VAE ファイル実在チェック）
    _hair_on = int(t.get('krea2_hair_vae', 0))
    _hair_vae_file = 'Wan2.1_VAE_upscale2x_imageonly_real_v1.safetensors'
    _hair_vae_path = os.path.join(f'{COMFY_DIR}/models/vae', _hair_vae_file)
    if _hair_on and not (_nok('VAEUtils_CustomVAELoader') and _nok('VAEUtils_VAEDecodeTiled')):
        print('  ⚠️ Wan VAE 精細化ON だが ComfyUI-VAE-Utils ノード未導入 → skip（setup_local.py を再実行してください）')
        _hair_on = 0
    if _hair_on and os.path.exists(_hair_vae_path):
        wf['hv_vae'] = {'class_type': 'VAEUtils_CustomVAELoader',
                        'inputs': {'vae_name': _hair_vae_file, 'disable_offload': True}}
        wf['hv_enc'] = {'class_type': 'VAEEncode',
                        'inputs': {'pixels': _img_out, 'vae': ['hv_vae', 0]}}
        wf['hv_dec'] = {'class_type': 'VAEUtils_VAEDecodeTiled',
                        'inputs': {'samples': ['hv_enc', 0], 'vae': ['hv_vae', 0],
                                   'upscale': -1, 'tile': True, 'tile_size': 512,
                                   'overlap': 64, 'temporal_size': 4096, 'temporal_overlap': 64}}
        if int(t.get('krea2_hair_vae_keep2x', 0)):
            _img_out = ['hv_dec', 0]  # 2x 維持
        else:
            wf['hv_resize'] = {'class_type': 'ImageScaleBy',
                               'inputs': {'image': ['hv_dec', 0], 'upscale_method': 'lanczos', 'scale_by': 0.5}}
            _img_out = ['hv_resize', 0]
    elif _hair_on:
        print(f'  ⚠️ Wan VAE 精細化ON だが {_hair_vae_file} が未配置 → skip（setup再実行で配置）')
    # SaveImage の images を最終出力に張り替え
    wf['12']['inputs']['images'] = _img_out
    return wf

# ── Krea2 中核ノードの導入状況レポート（欠落時は WF が自動 graceful degrade する）──
# 【移植】bridge は import 時に出していたが、サーバー起動時は Krea2 ComfyUI が動いていないので
#   8188 への 8 秒待ちが入るだけで結果も無意味。lane を image にしたあとで node_report() を呼ぶ。
_K2_CORE_NODES = ['FaceDetailer', 'UltralyticsDetectorProvider', 'ConditioningKrea2Rebalance',
                  'SeedVarianceEnhancerKrea2Turbo', 'VAEUtils_CustomVAELoader']


def node_report():
    """中核ノードの導入状況を dict で返す。Krea2 ComfyUI が上がってから呼ぶこと。"""
    try:
        _r = {_n: bool(_node_ok(_n)) for _n in _K2_CORE_NODES}
        print('  [Krea2 nodes] ' + ', '.join((_n + '=' + ('ON' if _v else 'OFF')) for _n, _v in _r.items()))
        return _r
    except Exception:
        return {}

# ── Krea2 submit / wait ──
# 欠落ノードを class 名別に「当たりのついた」日本語案内へ。回避ノブ（/tune）も添える。
_KREA2_NODE_HINTS = {
    'FaceDetailer': '/tune で krea2_face_detailer を 0 にすると回避、または setup_local.py を再実行してください。',
    'UltralyticsDetectorProvider': '/tune で krea2_face_detailer を 0 にすると回避、または setup_local.py を再実行してください。',
    'VAEUtils_VAEDecodeTiled': '/tune で krea2_hair_vae を 0 にすると回避、または setup_local.py を再実行して ComfyUI-VAE-Utils を含めてください。',
    'VAEUtils_CustomVAELoader': '/tune で krea2_hair_vae を 0 にすると回避、または setup_local.py を再実行して ComfyUI-VAE-Utils を含めてください。',
    'ConditioningKrea2Rebalance': 'setup_local.py を再実行して nova452/ComfyUI-ConditioningKrea2Rebalance を含めてください。',
    'SeedVarianceEnhancerKrea2Turbo': 'setup_local.py を再実行して ComfyUI-SeedVarianceEnhancer を含めてください。',
}
def _krea2_explain_prompt_error(detail):
    """ComfyUI /prompt のエラー detail から欠落ノード名を拾い、当たりのついた日本語案内を返す。
    欠落ノード起因でなければ None を返す（呼び出し側は従来どおり raw を surface する）。"""
    if not isinstance(detail, dict):
        return None
    _node = None
    _err = detail.get('error')
    if isinstance(_err, dict):
        # 版により missing_node_type / invalid_prompt など。message から class 名を拾う
        if _err.get('type') == 'missing_node_type':
            _node = _err.get('node_type') or _err.get('node_class')
        _msg = str(_err.get('message', '')) + ' ' + str(_err.get('details', ''))
    else:
        _msg = ''
    _blob = _msg + ' ' + json.dumps(detail, ensure_ascii=False)
    if not _node:
        for _cand in _KREA2_NODE_HINTS:
            if _cand in _blob:
                _node = _cand
                break
    if not _node:
        # missing_node_type だが未知ノード名 → 一般案内（node 名を message から拾えたら添える）
        if isinstance(_err, dict) and _err.get('type') == 'missing_node_type':
            _node = _err.get('node_type') or '(不明ノード)'
        else:
            return None
    _hint = _KREA2_NODE_HINTS.get(_node, 'setup_local.py を再実行して該当ノードを入れてください。')
    _raw = json.dumps(detail, ensure_ascii=False)[:200]
    return (f"ComfyUI に '{_node}' ノードが未導入です（ノード未導入の可能性）。\n→ {_hint}\n(詳細: {_raw})")

def _krea2_find_queued_pid(client_id):
    """タイムアウトした POST が実は ComfyUI に届いていた場合の二重投入防止。
    /queue と /history を client_id 一致で探して prompt_id を返す（無ければ None）。
    ComfyUI は POST の client_id を extra_data に格納するため 5要素タプルの [3] で照合できる。"""
    try:
        _q = requests.get(f'http://127.0.0.1:{COMFY_PORT}/queue', timeout=20).json()
        for _sec in ('queue_running', 'queue_pending'):
            for _item in _q.get(_sec, []):
                if len(_item) >= 4 and isinstance(_item[3], dict) and _item[3].get('client_id') == client_id:
                    return _item[1]
    except Exception:
        pass
    try:
        _h = requests.get(f'http://127.0.0.1:{COMFY_PORT}/history?max_items=50', timeout=20).json()
        for _pid, _entry in _h.items():
            _p = _entry.get('prompt')
            if isinstance(_p, (list, tuple)) and len(_p) >= 4 and isinstance(_p[3], dict) and _p[3].get('client_id') == client_id:
                return _pid
    except Exception:
        pass
    return None

def _submit_workflow_krea2(wf_api):
    _wf = copy.deepcopy(wf_api)
    # コールドロード中は ComfyUI が数分 HTTP をブロックしうるため timeout=300（旧 30 だと投入前に落ちて生成失敗）。
    # client_id にナンス（pid+ms）を入れ、タイムアウト後の二重投入を防ぐ（届いていたら prompt_id を回収）。2026-08-15 C-2。
    _nonce = f'synbai_h3server_krea2:{os.getpid()}:{int(time.time()*1000)}'
    _last_conn_err = None
    for _attempt in range(3):
        try:
            _r = requests.post(f'http://127.0.0.1:{COMFY_PORT}/prompt',
                               json={'prompt': _wf, 'client_id': _nonce}, timeout=300)
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as _ce:
            _last_conn_err = _ce
            _pid = _krea2_find_queued_pid(_nonce)   # POST が届いていた可能性 → 回収して二重投入を防ぐ
            if _pid:
                return _pid
            if _attempt < 2:
                time.sleep(10 if _attempt == 0 else 30)
                continue
            raise   # 3 回とも接続失敗 → 一過性エラーとして呼び出し側（C-4）で継続扱い
        if not _r.ok:
            # HTTP 400/422 等は ComfyUI が原因（欠落ノード/必須入力/モデル未配置）を JSON で返す → surface する
            try:
                _detail = _r.json()
            except Exception:
                _detail = _r.text[:1000]
            _explained = _krea2_explain_prompt_error(_detail)
            if _explained:
                raise RuntimeError(_explained)
            raise RuntimeError(f'ComfyUI /prompt HTTP {_r.status_code}: {_detail}')
        _data = _r.json()
        if 'error' in _data:
            _explained = _krea2_explain_prompt_error(_data)
            if _explained:
                raise RuntimeError(_explained)
            raise RuntimeError(f'ComfyUI エラー: {_data["error"]}')
        if _data.get('node_errors'):
            _explained = _krea2_explain_prompt_error(_data)
            if _explained:
                raise RuntimeError(_explained)
            raise RuntimeError(f'ノードエラー: {_data["node_errors"]}')
        _pid = _data.get('prompt_id', '')
        if not _pid:
            # prompt_id 欠落 = キューに入っていない。空 pid で wait すると無限ポーリングになるので即失敗させる
            raise RuntimeError(f'Krea2: prompt_id が返らずキューに入りませんでした: {_data}')
        return _pid
    raise RuntimeError(f'Krea2: /prompt に接続できませんでした: {_last_conn_err}')

def _krea2_format_exec_error(messages):
    """/history の status.messages から execution_error 本体（exception_type/message, node）を抽出して整形。
    生 messages を str() 丸ごと raise すると呼び出し側の 400 字切り詰めで肝心の例外文が届かない
    （2026-07-16 実機: SaveImage のディスク枯渇エラーが 60 連投されても原因が読めなかった）。
    SaveImage / ディスク系の例外にはヒントを添える。"""
    try:
        for _m in (messages or []):
            if isinstance(_m, (list, tuple)) and len(_m) >= 2 and _m[0] == 'execution_error' and isinstance(_m[1], dict):
                _d = _m[1]
                _etype = str(_d.get('exception_type', ''))
                _emsg = str(_d.get('exception_message', ''))[:280]
                _text = f"Krea2 生成エラー: node {_d.get('node_id', '?')} ({_d.get('node_type', '?')}) {_etype}: {_emsg}"
                _low = (_etype + ' ' + _emsg).lower()
                if _d.get('node_type') == 'SaveImage' or 'no space left' in _low or 'disk quota' in _low or 'errno 122' in _low or 'errno 28' in _low:
                    _text += ' → ディスク容量不足の可能性大: Pod ターミナルで df -h /workspace を確認し、旧日付 outputs 等を削除して空きを作ってください。'
                return _text
    except Exception:
        pass
    return f'Krea2 生成エラー: {str(messages)[:400]}'

def _wait_for_completion_image_krea2(prompt_id, timeout=900):
    """完了待ち。生成画像の絶対パスを返す。ComfyUI 実行エラー/タイムアウトは raise する
    （旧実装は error を検知せず timeout まで 5 分ブロックし「途中で止まる」原因になっていた）。"""
    _start = time.time()
    while time.time() - _start < timeout:
        try:
            _r = requests.get(f'http://127.0.0.1:{COMFY_PORT}/history/{prompt_id}', timeout=10)
            if _r.status_code == 200:
                _data = _r.json()
                if prompt_id in _data:
                    _entry = _data[prompt_id]
                    _status = _entry.get('status', {})
                    # ComfyUI 実行エラー（OOM / ノード失敗）を即検知して抜ける（timeout 待ちしない）
                    if _status.get('status_str') == 'error':
                        raise RuntimeError(_krea2_format_exec_error(_status.get('messages', [])))
                    if _status.get('completed'):
                        for _nid, _out in _entry.get('outputs', {}).items():
                            if 'images' in _out:
                                for _img in _out['images']:
                                    _sub = _img.get('subfolder', '')
                                    _file = _img.get('filename', '')
                                    if _file:
                                        return f"{output_dir}/{_sub}/{_file}" if _sub else f"{output_dir}/{_file}"
                        raise RuntimeError(f'Krea2: 画像出力なし: {_entry.get("outputs", {})}')
        except requests.RequestException:
            pass  # 一時的なネットワーク/接続エラーのみ握りつぶしてリトライ
        time.sleep(2)
    raise TimeoutError(f'Krea2 タイムアウト: {prompt_id} が {timeout}秒以内に完了しませんでした')

# ── ckpt 自動ローカル化（Colab の symlink 取りこぼしゼロの保険。2026-08-16） ──
# cell2 で空き容量不足だった checkpoint は Drive(rclone FUSE) の symlink のまま残る。それを /checkpoint で
# 選ぶと生成のたびに 10GB+ を FUSE 越しに読み、900 秒タイムアウトで 1 枚も出ない（実機事故）。
# → WF 投入の直前に「symlink なら実体をローカルへコピー」して以後を高速化する。失敗しても生成は止めない。
_KREA2_CKPT_RESERVE_BYTES = 15 * 1024**3
_KREA2_LAST_CKPT_MATERIALIZED = None
# 【2026-08-17 E4】ローカル実体化の失敗理由（成功だけ通知する非対称を解消するため）
_KREA2_LAST_MATERIALIZE_FAIL = None
# 【2026-08-17 E11】同一モデルを 2 チャンネルが同時に実体化しても壊れないようにする。
# 旧実装は '.part' 固定名＋ロック無しで、同時実行すると互いの途中ファイルを本体として os.replace し、
# 破損した ckpt が本物として居座る危険があった。
_KREA2_MAT_LOCKS = {}
_KREA2_MAT_LOCKS_GUARD = None


def _krea2_mat_lock(_key):
    """モデル 1 ファイルにつき 1 つのロックを返す（遅延生成）。"""
    global _KREA2_MAT_LOCKS_GUARD
    import threading as _th
    if _KREA2_MAT_LOCKS_GUARD is None:
        _KREA2_MAT_LOCKS_GUARD = _th.Lock()
    with _KREA2_MAT_LOCKS_GUARD:
        _lk = _KREA2_MAT_LOCKS.get(_key)
        if _lk is None:
            _lk = _th.Lock()
            _KREA2_MAT_LOCKS[_key] = _lk
        return _lk


def _krea2_part_suffix():
    """一時ファイルの一意な接尾辞（同時実行の衝突と、掃除できる命名の両立）。"""
    import os as _o, random as _r
    try:
        _pid = _o.getpid()
    except Exception:
        _pid = 0
    return '.part-%d-%08x' % (_pid, _r.randrange(1 << 30))


def _ensure_model_local(name, subdir='diffusion_models'):
    """models/{subdir}/{name} が symlink（Drive 直読み）ならローカルへ実体コピーする。
    戻り値: 実体化したら name / しなかったら None（例外は握って続行＝生成を止めない）。
    【2026-08-17 E12】旧実装は diffusion_models しか見ておらず、text_encoder が symlink のままだと
    生成のたび FUSE 越しに数 GB を読んで 900 秒タイムアウトを踏む経路が残っていた。"""
    if not name:
        return None
    import shutil as _sh
    _d = f'{COMFY_DIR}/models/{subdir}/{name}'
    if not os.path.islink(_d):
        return None   # 既にローカル実体（or 未配置）＝何もしない
    _lk = None
    try:
        _lk = _krea2_mat_lock(f'{subdir}/{name}')
    except Exception:
        pass
    globals()['_KREA2_LAST_MATERIALIZE_FAIL'] = None   # E4: 毎回リセット（前回の失敗を持ち越さない）
    if _lk is not None:
        _lk.acquire()
    try:
        # ロック待ちの間に別スレッドが実体化を終えている可能性があるので再判定する
        if not os.path.islink(_d):
            return None
        _s = os.path.realpath(_d)
        if not os.path.exists(_s):
            print(f'  ⚠️ {name}: symlink 先が見つからずローカル展開をスキップ')
            globals()['_KREA2_LAST_MATERIALIZE_FAIL'] = {'name': name, 'reason': 'symlink_broken'}
            return None
        _sz = os.path.getsize(_s)
        _free = _sh.disk_usage(os.path.dirname(_d)).free
        if _free - _sz < _KREA2_CKPT_RESERVE_BYTES:
            print(f'  ⚠️ {name}: 空き {_free / 1024**3:.1f} GB でローカル展開せず Drive 直読みのまま続行（初回は非常に遅い）')
            globals()['_KREA2_LAST_MATERIALIZE_FAIL'] = {
                'name': name, 'reason': 'low_disk', 'free_gb': round(_free / 1024**3, 1)}
            return None
        _tmp = _d + _krea2_part_suffix()   # E11: 固定 '.part' だと同時実行で互いを壊す
        try:
            print(f'  📦 {name} をローカルへ展開中（{_sz / 1024**3:.1f} GB・初回のみ）...')
            _cp = globals().get('_copy_with_progress')
            if callable(_cp):
                _cp(_s, _tmp, _sz, prefix=f'     [{name[:28]}]')
            else:
                _sh.copy2(_s, _tmp)
            # E11: 途中で切れたコピーを本体に昇格させない（サイズが取れた時だけ検証する）
            try:
                _got = os.path.getsize(_tmp)
            except OSError:
                _got = _sz
            if _got != _sz:
                raise OSError(f'コピー結果のサイズ不一致 {_got} != {_sz}')
            os.remove(_d)          # symlink を外してから実体を置く
            os.replace(_tmp, _d)
            print(f'  ✅ {name} ローカル展開完了（次回から高速）')
            return name
        except Exception as _me:
            try:
                if os.path.exists(_tmp):
                    os.remove(_tmp)   # 孤児 .part を残すとディスクを永久に食う
            except Exception:
                pass
            print(f'  ⚠️ {name} ローカル展開に失敗（Drive 直読みで続行）: {_me}')
            globals()['_KREA2_LAST_MATERIALIZE_FAIL'] = {'name': name, 'reason': 'copy_failed', 'error': str(_me)[:160]}
            return None
    finally:
        if _lk is not None:
            try:
                _lk.release()
            except Exception:
                pass


def _ensure_ckpt_local(ckpt_name):
    """使用する checkpoint をローカル実体化する（後方互換の薄いラッパ）。"""
    global _KREA2_LAST_CKPT_MATERIALIZED
    _KREA2_LAST_CKPT_MATERIALIZED = None
    if not ckpt_name:
        return
    _done = _ensure_model_local(ckpt_name, 'diffusion_models')
    if _done:
        _KREA2_LAST_CKPT_MATERIALIZED = _done


def _krea2_pending_materialize(ckpt_override=None):
    """これから使うモデルのうち、まだ symlink（Drive 直読み）で実体コピーが必要なものの名前を返す。
    【2026-08-17 P5-10】_ensure_model_local は同期・worker thread 内で走るため、そこからは Discord に
    送れず「10-20GB のコピー中は完全に無音」だった（完了後に初めて一言出る）。
    生成を投げる前にこの事前判定で「展開中」を 1 行出し、無音待ちを無くす。判定失敗は空リスト＝無害。"""
    _names = []
    try:
        _ck = ckpt_override or globals().get('_KREA2_MODEL', '')
        for _n, _sub in ((_ck, 'diffusion_models'), (globals().get('_KREA2_TE_NAME', ''), 'text_encoders')):
            if not _n:
                continue
            if os.path.islink(f'{COMFY_DIR}/models/{_sub}/{_n}'):
                _names.append(_n)
    except Exception:
        pass
    return _names


# ── Krea2 生成関数 ──
_KREA2_LAST_PHONE = None   # 直近の生成で劣化を掛けたか（結果メッセージ用）

def _krea2_phone_degrade(path, tuning=None):
    """生成画像を「スマホで撮った写真」に寄せて劣化させる。
    拡散モデルはピクセル等倍で見ると不自然に均質なので、実写にあって生成に無い
    ①解像度の限界 ②センサーノイズ（輝度+色） ③JPEG のブロックノイズ を後から足す。
    失敗しても生成は落とさない（元ファイルのまま返す）。"""
    global _KREA2_LAST_PHONE
    _KREA2_LAST_PHONE = None
    # ショットパックの画質は WF 構築側と同じ値をここでも使う（経路で食い違わせない）。
    t = _krea2_apply_shot_pack(tuning or {})
    try:
        if not int(t.get('krea2_phone', KREA2_DEFAULTS.get('krea2_phone', 0)) or 0):
            return False
    except Exception:
        return False
    try:
        import io as _bio
        import numpy as _np
        from PIL import Image as _Im
        _sc = max(0.35, min(1.0, float(t.get('krea2_phone_scale', 0.6) or 0.6)))
        _nz = max(0.0, min(12.0, float(t.get('krea2_phone_noise', 4.0) or 0.0)))
        _jq = int(max(35, min(95, float(t.get('krea2_phone_jpeg', 70) or 70))))
        _im = _Im.open(path).convert('RGB')
        _w, _h = _im.size
        _sm = _im.resize((max(1, int(_w * _sc)), max(1, int(_h * _sc))), _Im.LANCZOS)
        if _nz > 0:
            _a = _np.asarray(_sm).astype(_np.float32)
            _rng = _np.random.default_rng()
            _a += _rng.normal(0, _nz, _a.shape)                                   # 輝度
            _a += _rng.normal(0, _nz * 0.6, (_a.shape[0], _a.shape[1], 1))        # 色（面で乗る）
            _sm = _Im.fromarray(_np.clip(_a, 0, 255).astype(_np.uint8))
        _buf = _bio.BytesIO()
        _sm.save(_buf, 'JPEG', quality=_jq)
        _buf.seek(0)
        _out = _Im.open(_buf).convert('RGB').resize((_w, _h), _Im.BICUBIC)
        # 埋め込みの ComfyUI ワークフロー（prompt / workflow）は診断の一次資料なので引き継ぐ。
        #   これが無いと「前は良かった」の切り分けで PNG を突き合わせられなくなる。
        _info = None
        try:
            from PIL import PngImagePlugin as _Png
            _src_info = getattr(_im, 'info', {}) or {}
            _info = _Png.PngInfo()
            for _k in ('prompt', 'workflow', 'parameters'):
                if _src_info.get(_k):
                    _info.add_text(_k, str(_src_info[_k]))
            _info.add_text('krea2_phone', f'scale={_sc:g} noise={_nz:g} jpeg={_jq}')
        except Exception:
            _info = None
        _out.save(path, pnginfo=_info) if _info is not None else _out.save(path)
        _KREA2_LAST_PHONE = {'scale': _sc, 'noise': _nz, 'jpeg': _jq}
        print(f'  \U0001F4F1 スマホ撮り劣化: 縮小 {_sc:g} / ノイズ {_nz:g} / JPEG {_jq}')
        return True
    except Exception as _pe:
        print(f'  \u26A0\uFE0F スマホ撮り劣化をスキップ: {str(_pe)[:120]}')
        return False

def generate_krea2_discord(prompt, width=1024, height=1280, seed=None, scene_type='solo',
                            sampler='euler', face_lora=None, tuning=None, ckpt_override=None,
                            allow_gloss=False, user_text='', ref_image_path=None):
    """Krea2 Turbo で画像を 1 枚生成し結果 dict を返す。"""
    global _KREA2_LAST_GLOSS_STRIPPED, _KREA2_LAST_CAMERA, _KREA2_LAST_REF_IMAGE
    # 【2026-08-16 B-7】LLM が書いた肌の艶語をコード側で物理的に落とす（clause 付加より前＝仕上げ句の
    # 'not airbrushed' 等を巻き込まない位置）。プロンプト遵守に依存しない AI 感対策の保証。
    _KREA2_LAST_GLOSS_STRIPPED = None
    try:
        # 【2026-08-17 F11】ユーザーが艶を明示した場合は除去しない（明示指定 > 一律の AI 感対策）
        if allow_gloss:
            print('  🧽 艶語サニタイズをスキップ（ユーザーが艶を明示）')
            raise StopIteration
        prompt, _gloss_removed = _krea2_strip_gloss(prompt)
        if _gloss_removed:
            _KREA2_LAST_GLOSS_STRIPPED = _gloss_removed
            print(f'  🧽 Krea2 艶語を除去: {", ".join(_gloss_removed[:8])}')
    except StopIteration:
        pass          # F11: ユーザー明示による意図的なスキップ
    except Exception as _gl_e:
        print(f'  ⚠️ Krea2 艶語サニタイズをスキップ: {_gl_e}')
    # 【Phase A C2】カメラアングルの機械注入（検出＝注入前 prompt。None なら以降 1 バイトも変えない）。
    #   ゲート型（_mot_lora_ok / _node_ok と同じ）＝ user_text（生発話・日本語）を prompt（LLM英語）より優先。
    _KREA2_LAST_CAMERA = None
    _KREA2_LAST_REF_IMAGE = None
    _cam = None
    try:
        _cam = _krea2_camera_spec(prompt, user_text, tuning)
    except Exception as _cam_e:
        _cam = None
        print(f'  ⚠️ カメラ検出スキップ: {_cam_e}')
    if _cam:
        _KREA2_LAST_CAMERA = dict(_cam)
        print(f'  🎥 カメラ注入: {_cam.get("desc","")}')
    # 年齢制御つきアンカー（woman→老け / 顔LoRA→童顔 の両対策）。krea2_youth=0 で無効、krea2_age(18-45) で年齢調整。
    _negative = _KREA2_NEGATIVE
    # アイドル/グラビア作風モード（2026-08-20 既定 OFF＝従来のリアル作風が既定）。/tune krea2_idol 1 でアイドル作風（構図固定も戻る）。
    try:
        _idol_on = int(float((tuning or {}).get('krea2_idol', 0)))
    except Exception:
        _idol_on = 1
    # 顔立ちクローズは年齢アンカーの「直後」に来るよう、アンカー前置より先に本文へ前置しておく。
    # 【2026-08-16 B-8】重複ガードを「先頭30字の完全一致」からキーフレーズ部分一致へ強化
    # （旧実装は語順が少し違うだけで素通りし二重適用していた。マーカーは gloss sanitizer が消さない語を選ぶ）。
    # 【2026-08-17 E1】マーカーは _KREA2_FACE_MARKERS（顔句にしか出ない語）へ。旧マーカーの
    # 'bright catchlights' は仕上げ句 _KREA2_IDOL_CLAUSE にも入っており、仕上げ句付き prompt の
    # 再投入（修正指示）で顔句が丸ごと skip されていた。
    _face_lo = prompt.lower()
    if _idol_on and not any(_mk in _face_lo for _mk in _KREA2_FACE_MARKERS):
        prompt = _KREA2_IDOL_FACE_CLAUSE + prompt
    try:
        _youth_on = float((tuning or {}).get('krea2_youth', 1)) != 0
    except Exception:
        _youth_on = True
    if _youth_on:
        _anchor, _negative = _krea2_age_anchor((tuning or {}).get('krea2_age', 21))
        # 【修正0-E 2026-08-19】prompt（Grok 出力）に明示年齢があれば 21 アンカーを前置しない（明示年齢を尊重・negative は年齢連動のまま維持）。
        if not re.search(r'\b(1[89]|[2-4]\d)[\s-]*(?:year|years|yo)\b', prompt, re.I):
            prompt = _anchor + prompt
    else:
        _negative = _KREA2_NEGATIVE_BASE  # 若さ強制 off → 年齢 negative も外す
    # 【2026-08-16 B-2】idol 時の negative 差し替え（'plastic skin' → realism 抑制語）を廃止した。
    # 'visible pores / skin blemishes / freckles / amateur snapshot' を negative に置くと写真の実在感そのものを
    # 抑制し、しかも AI 感抑制の要である 'plastic skin' を失う＝プロに見破られる方向へ働いていた。
    # idol でも 'plastic skin' を negative に残す（顔立ちの可愛さは positive 側の顔句が担当する）。
    # スタックした全 LoRA のトリガーを先頭へ注入（未登録の学習済み LoRA はファイル名から導出）。
    # 重複判定はトークン境界一致（_trigger_present）。部分一致だと 'kira,' が本文の 'akira'/'kirakira' に
    # 誤マッチして注入がスキップされ「指定トリガーが入らない」事故になる（2026-07-08 修正）。
    # face_lora は list（複数積み）でも dict（後方互換）でも可。reversed で追加順に先頭へ並ぶ。
    # 【Phase A C3】カメラ句を前置（年齢アンカーの後・LoRA トリガーの前 = 最終順 [LoRA][カメラ][年齢][顔][本文]）。
    if _cam and _cam.get('lead'):
        prompt = _cam['lead'] + prompt
    _fl_for_trg = face_lora if isinstance(face_lora, list) else ([face_lora] if face_lora else [])
    for _flr in reversed(_fl_for_trg):
        _ftrg = _krea2_resolve_face_trigger(_flr)
        if _ftrg and not _trigger_present(_ftrg, prompt):
            prompt = _ftrg + ' ' + prompt
    # 【2026-09-23】Instagram 向けなら行為シーンを solo に落とし、着衣を肯定形で指定する。
    #   露骨さだけを切り替える措置で、画質・構図の設定には触らない。
    try:
        _sfw_on = int(float((tuning or {}).get('krea2_sfw', 0)))
    except Exception:
        _sfw_on = 0
    global _KREA2_LAST_SFW
    _KREA2_LAST_SFW = bool(_sfw_on)
    if _sfw_on:
        scene_type = 'solo'
        prompt = prompt + ', ' + _KREA2_SFW_CLAUSE
    # フォトリアル画質固定を末尾へ付与（スマホ撮り風の生々しさ）。krea2_photoreal=1 既定 ON。
    # 顔トリガー/年齢アンカーの前置が終わった後の最終プロンプト末尾に付ける（2-pass は同じ conditioning で自動反映）。
    try:
        _photoreal_on = int(float((tuning or {}).get('krea2_photoreal', 1)))
    except Exception:
        _photoreal_on = 1
    # 【2026-09-06】krea2_photoreal_style=1 でフラット実写版（参照画像寄り）に差し替える。既定 0＝従来。
    try:
        _pr_style = int(float((tuning or {}).get('krea2_photoreal_style', 1)))
    except Exception:
        _pr_style = 0
    _pr_clause = _KREA2_PHOTOREAL_CLAUSE_FLAT if _pr_style else _KREA2_PHOTOREAL_CLAUSE
    _finish_clause = _KREA2_IDOL_CLAUSE if _idol_on else _pr_clause
    # 【2026-08-31】'natural vignette' は四隅を落として「カメラ穴から覗いた」絵になる（実機報告）。
    #   質感語（毛穴/センサーノイズ/レンズ感/フィルム調/not airbrushed）は AI っぽさ対策に効くので残し、
    #   四隅を落とす 1 語だけ既定で外す。/tune krea2_vignette 1 で従来どおりに戻せる。
    try:
        if not int(float((tuning or {}).get('krea2_vignette', 0))):
            _finish_clause = _finish_clause.replace(', natural vignette', '')
    except Exception:
        pass
    # 【Phase A C4】全身/ローアングル時、仕上げ句の crisp focus on the face / shallow DoF を全身解像へ置換（.replace は対象消滅時 no-op）。
    if _cam and _cam.get('swap_focus'):
        for _cf_from, _cf_to in (_cam.get('focus_swaps') or _KREA2_CAM_FOCUS_SWAPS):
            _finish_clause = _finish_clause.replace(_cf_from, _cf_to)
    # 【2026-08-16 B-8】重複ガードをキーフレーズ部分一致へ強化（旧: 先頭30字の完全一致＝ほぼ機能せず二重適用）。
    # 【2026-08-17 E1】マーカーを「コードしか書かない語」へ差し替え。旧マーカーの
    # 'amateur smartphone photo' / 'sensor noise' は _idol_inject と few-shot が LLM に推奨している語で、
    # LLM が書いた瞬間に仕上げ句（光学・レンズ語＋実在感の語）が丸ごと skip されて無言で効果ゼロだった。
    _finish_markers = _KREA2_IDOL_MARKERS if _idol_on else _KREA2_PHOTOREAL_MARKERS
    _finish_lo = prompt.lower()
    if _photoreal_on and not any(_mk in _finish_lo for _mk in _finish_markers):
        prompt = prompt.rstrip('. ') + '. ' + _finish_clause
    # 【修正3 2026-08-19】写真品質（idol/photoreal 仕上げ句）の適用状態を可視化用に記録（プロンプトは変えない）。
    globals()['_KREA2_LAST_FINISH_STATUS'] = {
        'idol': bool(_idol_on), 'photoreal': bool(_photoreal_on),
        'finish_applied': bool(_photoreal_on and not any(_mk in _finish_lo for _mk in _finish_markers)),
    }
    # 【Phase A A2】全身/ローアングル時のみ解剖アンカー（Krea2 は解剖破綻抑制を持たない）。
    #   base cell4 の _ANATOMY_CLAUSE を借り、無ければ Krea2 定数。手指の記述も足す（全身時に最も破綻が露出）。
    try:
        _anat_on = int(float((tuning or {}).get('krea2_anatomy', 1)))
    except Exception:
        _anat_on = 1
    # 【2026-08-30】2 体が絡むシーンは融合が最も起きやすいのに、従来は full/low のときしか
    #   解剖句が入らなかった（close-up やカメラ語なしでは素通り）。行為シーンでも入れる。
    #   Pod モードでは行為シーン由来の付加（解剖句・多体分離句）も入れない。
    _act_scene = (not KREA2_POD_PROMPT) and _krea2_is_act_scene(prompt, user_text)
    if _anat_on and (_act_scene or (_cam and (_cam.get('framing') == 'full' or _cam.get('height') == 'low'))):
        _anat = globals().get('_ANATOMY_CLAUSE') or _KREA2_ANATOMY_FALLBACK
        _anat_full = (str(_anat).rstrip('. ') + '. ' + _KREA2_HAND_CLAUSE).strip()
        if _anat_full[:40] not in prompt:
            prompt = prompt.rstrip('. ') + '. ' + _anat_full
    if _anat_on and _act_scene and _KREA2_MULTI_BODY_CLAUSE[:40] not in prompt:
        prompt = prompt.rstrip('. ') + '. ' + _KREA2_MULTI_BODY_CLAUSE
    _adh_fn = globals().get('_prompt_adherence_clauses')
    if callable(_adh_fn):
        try:
            _adh_pos, _adh_neg = _adh_fn(prompt)
            if _adh_pos:
                # 【2026-08-17 E1 点検】ここは「同じ文言が既に prompt にあるか」の純粋な重複チェック
                # （マーカー方式ではないので LLM 推奨語との衝突問題は無い。'natural unshaved armpit hair' は
                #  訳語例として LLM にも教えているが、既に本文にあるなら再付与不要＝スキップして正しい）。
                # ただし旧実装は結合文字列の先頭 40 字だけを見ており、句が 2 つ以上のとき
                # 先頭句が既存だと 2 つ目以降まで巻き添えで落ちていた → 句ごとに判定する。
                _adh_add = [_c for _c in _adh_pos if _c[:40] not in prompt]
                if _adh_add:
                    prompt = prompt.rstrip('. ') + '. ' + ' '.join(_adh_add)
            if _adh_neg:
                _negative = (_negative.rstrip(', ') + ', ' + ', '.join(_adh_neg)).strip(', ')
        except Exception as _adh_e:
            print(f'  ⚠️ Krea2 prompt adherence 補強スキップ: {_adh_e}')
    # 【Phase A C5】カメラの反対方向 negative（検出時のみ）。cfg=1.0 で inert・/tune krea2_cfg 1.2 か /sampling angle で live。
    if _cam and _cam.get('neg'):
        _negative = (_negative.rstrip(', ') + ', ' + ', '.join(_cam['neg'])).strip(', ')
    # 【2026-08-16】Colab で symlink のまま残った ckpt を WF 投入前にローカル実体化
    # （FUSE 直読みで 900 秒タイムアウト＝1 枚も生成できない事故の保険。失敗しても生成は止めない）。
    try:
        _ensure_ckpt_local(ckpt_override or _KREA2_MODEL)
        # 【2026-08-17 E12】text encoder も Drive symlink のままだと FUSE 直読みで同じ 900 秒
        # タイムアウトを踏む（Colab の Fix C は diffusion_models と text_encoders の両方を symlink 化する）。
        _ensure_model_local(_KREA2_TE_NAME, 'text_encoders')
    except Exception as _mz_e:
        print(f'  ⚠️ モデルのローカル展開スキップ: {_mz_e}')
    # 【Phase B】img2img 構図参照（ref_image_path があるときだけ効く。None なら _build_krea2_wf は WF byte 一致）。
    try:
        _eff_ref_denoise = max(0.3, min(0.9, float((tuning or {}).get('krea2_ref_denoise', 0.65))))
    except Exception:
        _eff_ref_denoise = 0.65
    if ref_image_path:
        _KREA2_LAST_REF_IMAGE = {'file': str(ref_image_path), 'denoise': _eff_ref_denoise}
        print(f'  🖼️ 構図参照: {os.path.basename(str(ref_image_path))} (denoise {_eff_ref_denoise:g})')
    wf = _build_krea2_wf(prompt, negative=_negative, width=width, height=height, seed=seed,
                          scene_type=scene_type, sampler=sampler, face_lora=face_lora, tuning=tuning,
                          ckpt_override=ckpt_override,
                          ref_image_path=ref_image_path, ref_denoise=_eff_ref_denoise)
    pid = _submit_workflow_krea2(wf)
    path = _wait_for_completion_image_krea2(pid)
    if not path or not os.path.exists(path):
        raise RuntimeError(f'Krea2 生成失敗: 画像ファイルが見つかりません (prompt_id={pid})')
    _krea2_phone_degrade(path, tuning)
    return {
        'files': [path], 'seed': wf['10']['inputs']['seed'],
        'variant': 'krea2', 'costume_used': '', 'pose_used': '',
        'prompt_id': pid, 'scene_type': scene_type, 'width': width, 'height': height,
        'face_lora_status': dict(_KREA2_LAST_FACE_LORA_STATUS) if _KREA2_LAST_FACE_LORA_STATUS else None,
        'fd_status': dict(_KREA2_LAST_FD_STATUS) if _KREA2_LAST_FD_STATUS else None,
        'gloss_stripped': list(_KREA2_LAST_GLOSS_STRIPPED) if _KREA2_LAST_GLOSS_STRIPPED else None,
        'camera': dict(_KREA2_LAST_CAMERA) if _KREA2_LAST_CAMERA else None,
        'phone': dict(_KREA2_LAST_PHONE) if _KREA2_LAST_PHONE else None,
        # 【2026-10-06】ショットパック（適用中のパック名。None なら未使用＝従来動作）
        'shot_pack': ((_krea2_shot_pack(tuning) or {}).get('key') or None),
        # 【Phase B】img2img 構図参照（None なら未使用＝現行動作）
        'ref_image': dict(_KREA2_LAST_REF_IMAGE) if _KREA2_LAST_REF_IMAGE else None,
        'ckpt_materialized': _KREA2_LAST_CKPT_MATERIALIZED,
        # 【2026-08-17 E2】strength>0 なのにファイルが無くて未適用だった LoRA（無通知スキップの可視化）
        'lora_skipped': list(globals().get('_KREA2_LAST_LORA_SKIPPED') or []) or None,
        # 【2026-08-17 E4】ローカル実体化の失敗（＝Drive 直読みのまま＝900 秒事故の温床）。
        #   旧実装は成功時だけ通知する非対称で、失敗こそ黙っていた。
        'materialize_fail': (dict(globals().get('_KREA2_LAST_MATERIALIZE_FAIL'))
                             if globals().get('_KREA2_LAST_MATERIALIZE_FAIL') else None),
        # 【修正3 2026-08-19】写真品質（idol/photoreal 仕上げ句）の適用可視化
        'finish_status': (dict(globals().get('_KREA2_LAST_FINISH_STATUS'))
                          if globals().get('_KREA2_LAST_FINISH_STATUS') else None),
    }




# ---- ここから下は移植で足したもの（bridge_body.py には無い）----------------------

def _krea2_stage_ref_image(src_path):
    """img2img の参照画像を ComfyUI の input/ へ置いて相対名を返す。

    bridge は Discord の /pose で貼った画像を _get_pose(channel_id) から取っていた。
    サーバーではジョブの素材（assets）の実パスが渡るので、それを受けて同じことをする。
    参照なし / コピー失敗なら None（＝現行動作＝WF byte 一致）。
    """
    try:
        if not src_path or not os.path.exists(src_path):
            return None
        import shutil as _sh
        _indir = os.path.join(COMFY_DIR, 'input')
        os.makedirs(_indir, exist_ok=True)
        _ext = os.path.splitext(str(src_path))[1] or '.png'
        _rel = 'krea2_ref_' + str(abs(hash(str(src_path))) % (10 ** 10)) + _ext
        _sh.copy2(src_path, os.path.join(_indir, _rel))
        return _rel
    except Exception as _rie:
        print(f'  ⚠️ 構図参照のコピーをスキップ: {_rie}')
        return None


def refresh_checkpoints():
    """diffusion_models/ を再走査する（サーバー稼働中に ckpt を足したとき）。"""
    global _KREA2_AVAILABLE_CKPTS
    try:
        _KREA2_AVAILABLE_CKPTS = _scan_ckpts_by_arch('krea2')
    except Exception:
        pass
    return list(_KREA2_AVAILABLE_CKPTS)


def refresh_node_types():
    """カスタムノードの実在プローブをやり直す（ComfyUI 再起動後に呼ぶ）。"""
    global _AVAILABLE_NODE_TYPES, _NODE_TYPES_PROBED
    _AVAILABLE_NODE_TYPES = set()
    _NODE_TYPES_PROBED = False
    return _node_ok('KSampler')


# 公開名（Discord 由来の名前を呼び続けないため。中身は同じ関数）
generate_krea2 = generate_krea2_discord

# 呼び出し側が checkpoint を明示したいとき用（krea2_lane.py の CKPT_* の後継）。
# STUDIO の顔シート・開始フレームは NSFW 特化の RedMix ではなく健全な方を使う。
CKPT_DEFAULT = _KREA2_MODEL_PREFERRED   # NSFW 特化（脱衣・露出が出る）
CKPT_CLEAN = _KREA2_MODEL_DEFAULT       # 顔シート等の健全用
TE_NAME = _KREA2_TE_NAME


# ---- Krea2 の既定値（抽出時にソースの .get(key, 既定) から機械生成）--------------
# 手で書き換えないこと。コード側の既定を変えたら extract_krea2_core.py を回し直す。
# ここに無いキー（sampler/scheduler など既定が式になっているもの）は実行時に決まる。
KREA2_DEFAULTS = {
    'krea2_2pass': 1,
    'krea2_act_face_fd_restore': 1,
    'krea2_act_face_scale': 0.5,
    'krea2_age': 21,
    'krea2_anatomy': 1,
    'krea2_camera_focus_swap': 1,
    'krea2_camera_strength': 1.0,
    'krea2_cfg': 1.0,
    'krea2_face_detailer': 1,
    'krea2_face_strength': 1.0,
    'krea2_fast': 0,
    'krea2_phone': 1,
    'krea2_phone_scale': 0.6,
    'krea2_phone_noise': 4.0,
    'krea2_phone_jpeg': 70,
    'krea2_shot_pack': 0,
    'krea2_fd_denoise': 0.35,
    'krea2_fd_face_denoise': 0.3,
    'krea2_fd_preserve_face': 1,
    'krea2_fd_steps': 9,
    'krea2_hair_vae': 0,
    'krea2_hair_vae_keep2x': 0,
    'krea2_idol': 0,
    'krea2_nud3_auto': 1,
    'krea2_pass2_denoise': 0.15,
    'krea2_pass2_steps': 4,
    'krea2_photoreal': 1,
    'krea2_photoreal_style': 1,
    'krea2_sfw': 0,
    'krea2_ref_denoise': 0.65,
    'krea2_scheduler': 'simple',
    'krea2_steps': 12,
    'krea2_upscale': 1.5,
    'krea2_variance_strength': 10.0,
    'krea2_vignette': 0,
    'krea2_youth': 1,
}

# LoRA 強度の既定は _KREA2_*_LORAS の default（2026-07-16 に固定 LoRA を全廃して全部 0.0）。
KREA2_DEFAULTS.update({_l['tune_key']: _l['default']
                       for _l in (_KREA2_QUALITY_LORAS + _KREA2_NSFW_LORAS)})
# カメラ注入は Pod モードだと既定 OFF（2026-08-30「全生成が同じ構図」の原因として切った）。
KREA2_DEFAULTS['krea2_camera'] = 0 if KREA2_POD_PROMPT else 1
# 生成プロンプトの可視化は会話レイヤー（krea2_chat）が見る。core では使わない。
KREA2_DEFAULTS.setdefault('krea2_show_prompt', 1)


def effective_tuning(overrides=None):
    """既定 + 上書き。アプリと会話レイヤーはこれを通す（散らばった .get を再現しない）。"""
    return {**KREA2_DEFAULTS, **(overrides or {})}
