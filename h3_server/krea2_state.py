# -*- coding: utf-8 -*-
"""Krea2 のセッション状態（チューニング / LoRA スタック / checkpoint / 会話履歴 / 選択）。

bridge は Discord のチャンネルごとに 25 個の dict で持ち、`session_state.json` に 10 秒デバウンスで
書いていた。**チャンネルは統合された**（2026-09-18 ユーザー決定）ので、ここでは `channel_id = 0` 固定の
1 セッションに畳む。抽出した会話エンジンが素の名前で per-channel dict を触るため、
dict の形は bridge のまま（キーが常に 0）にしてある＝移植の差分を最小にする。

保存先: {data}/krea2/state.json（原子書き込み）。bridge の session_state.json とは別物。
"""
from __future__ import annotations

import json
import os
import threading
import time

from . import krea2_core as K

STATE_DIR = os.path.join(K.LOCAL_DATA_DIR, 'krea2')
STATE_PATH = os.path.join(STATE_DIR, 'state.json')

# チャンネル統合後の唯一のセッション。抽出コードが channel_id を引き回すのでキーとして残す。
SESSION = 0

_lock = threading.RLock()
_dirty = False
_last_save = 0.0

# ---- 揮発（保存しない）--------------------------------------------------------------
# 構図参照（/pose 相当）。アプリから素材を渡されたときに ComfyUI の input/ へ置いた相対名。
_ref_image_by_channel: dict = {}




def set_ref_image(path, channel_id=SESSION):
    """img2img の構図参照を差し替える。None で解除。戻り値は ComfyUI に渡す相対名。"""
    if not path:
        _ref_image_by_channel.pop(channel_id, None)
        return None
    rel = K._krea2_stage_ref_image(path)
    if rel:
        _ref_image_by_channel[channel_id] = rel
    return rel


def get_ref_image(channel_id=SESSION):
    return _ref_image_by_channel.get(channel_id)


# ---- 永続 ---------------------------------------------------------------------------
def mark_dirty():
    """状態が変わった。次の save_if_dirty() で書く（bridge の _mark_session_dirty の後継）。"""
    global _dirty
    _dirty = True


def snapshot() -> dict:
    """保存する中身。bridge の session_state.json のうち、統合後も意味があるものだけ。"""
    from . import krea2_chat as C   # 遅延 import（chat が state を import するため）
    return {
        'version': 1,
        'saved_at': time.time(),
        'tuning': {str(k): v for k, v in K._tuning_by_channel.items()},
        'lora': {str(k): v for k, v in K._lora_by_channel.items()},
        'checkpoint': {str(k): v for k, v in K._krea2_checkpoint_by_channel.items()},
        'model_key': {str(k): v for k, v in getattr(C, '_model_key_by_channel', {}).items()},
        'chat_history': {str(k): _trim_history(v)
                         for k, v in getattr(C, '_chat_history_krea2', {}).items()},
    }


def _trim_history(hist):
    """末尾 8 件（= 4 ターン）。先頭が孤立 tool にならないよう整える。

    bridge の _k2_pairsafe_trim と同じ趣旨。ランタイム側（_prune_history_krea2）と件数を必ず揃える
    ——片方だけ伸ばすと、再起動で長い履歴が復元されて「生成キューが入らない」が再発する。
    """
    h = list(hist or [])[-8:]
    if h and h[-1].get('role') == 'assistant' and h[-1].get('tool_calls'):
        h = h[:-1]                      # 未応答の tool_calls は次ターンへ持ち越さない
    while h and h[0].get('role') == 'tool':
        h = h[1:]
    return h


def save(force=False) -> bool:
    global _dirty, _last_save
    with _lock:
        if not (_dirty or force):
            return False
        os.makedirs(STATE_DIR, exist_ok=True)
        tmp = f'{STATE_PATH}.{os.getpid()}.tmp'
        try:
            with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
                json.dump(snapshot(), f, ensure_ascii=False, indent=1)
            os.replace(tmp, STATE_PATH)
            _dirty = False
            _last_save = time.time()
            return True
        except Exception as e:
            print(f'[krea2_state] 保存に失敗: {str(e)[:160]}')
            try:
                os.remove(tmp)
            except OSError:
                pass
            return False


def load() -> dict:
    """起動時の復元。壊れていたら退避して新規（bridge と同じ作法）。"""
    if not os.path.exists(STATE_PATH):
        return {}
    try:
        with open(STATE_PATH, encoding='utf-8') as f:
            d = json.load(f)
    except Exception as e:
        bad = f'{STATE_PATH}.corrupt.{int(time.time())}'
        try:
            os.replace(STATE_PATH, bad)
        except OSError:
            pass
        print(f'[krea2_state] 壊れていたので退避しました（{str(e)[:120]}）: {bad}')
        return {}

    from . import krea2_chat as C
    summary = {}
    # チューニング: 既知キーだけ（知らないキーを復元しても生成に効かず、嘘の設定が残る）
    for cid, kv in (d.get('tuning') or {}).items():
        ok = {k: v for k, v in (kv or {}).items()
              if k in K._TUNE_RANGE or k in K._SAMPLING_TUNE_KEYS}
        if ok:
            K._tuning_by_channel[int(cid)] = ok
    summary['tuning'] = len(K._tuning_by_channel)
    # LoRA: 実ファイルがあるものだけ。移動していたら basename で引き直す
    for cid, per in (d.get('lora') or {}).items():
        out = {}
        for eng, lst in (per or {}).items():
            keep = []
            for e in (lst or []):
                f = e.get('file')
                if not f:
                    continue
                if not os.path.exists(os.path.join(K._LORA_DIR_LOCAL, f)):
                    fixed = K._lora_fix_path(f, eng)
                    if not fixed:
                        print(f'[krea2_state] LoRA が見つからないので外しました: {f}')
                        continue
                    print(f'[krea2_state] LoRA のパスを付け替えました: {f} -> {fixed}')
                    f = fixed
                try:
                    keep.append({'file': f, 'strength': float(e.get('strength', 0.8))})
                except (TypeError, ValueError):
                    keep.append({'file': f, 'strength': 0.8})
            if keep:
                out[eng] = keep
        if out:
            K._lora_by_channel[int(cid)] = out
    summary['lora'] = sum(len(v.get('krea2', [])) for v in K._lora_by_channel.values())
    # checkpoint: 実在するものだけ
    for cid, name in (d.get('checkpoint') or {}).items():
        if name in K._KREA2_AVAILABLE_CKPTS:
            K._krea2_checkpoint_by_channel[int(cid)] = name
    summary['checkpoint'] = len(K._krea2_checkpoint_by_channel)
    # 会話エンジンの選択と履歴
    for cid, key in (d.get('model_key') or {}).items():
        if key in getattr(C, '_LLM_REGISTRY', {}):
            C._model_key_by_channel[int(cid)] = key
    n = 0
    for cid, hist in (d.get('chat_history') or {}).items():
        if isinstance(hist, list) and hist:
            C._chat_history_krea2[int(cid)] = _trim_history(hist)
            n += len(C._chat_history_krea2[int(cid)])
    summary['chat_messages'] = n
    summary['saved_at'] = d.get('saved_at')
    return summary


def install():
    """krea2_core の no-op フックを本物（このモジュールの mark_dirty）に差し替える。"""
    K._mark_session_dirty = mark_dirty
    return True
