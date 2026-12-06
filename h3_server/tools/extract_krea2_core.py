# -*- coding: utf-8 -*-
"""bridge_body.py（画像 Krea2 Discord bot・稼働中の最後の正）から Krea2 生成コアを切り出して
h3_server/krea2_core.py を作る。

**一度だけ走らせる道具**。以後 krea2_core.py は手で保守する（extract_h3_core.py と同じ方針）。
bridge_body.py は Phase 5 で削除するので、そのあとは監査もできなくなる。

切り出す範囲（すべて行の先頭一致で「ちょうど N 回」当たることを assert する）:
  S1 LoRA トリガーマップ / カテゴリ / スタック管理        (bridge 254-456)
  S2 ckpt アーキ判定（safetensors ヘッダ）                (bridge 1070-1115)
  S3 _prompt_adherence_clauses（陰毛・腋毛の追従補強）     (bridge 1161-1200)
  S4 カスタムノード実在プローブ _node_ok                   (bridge 1218-1231)
  S5 PROMPT_TUNING（既定値）                              (bridge 1233-1260)
  S6 _ANATOMY_CLAUSE                                      (bridge 1304-1310)
  S7 _tuning_by_channel                                   (bridge 1835)
  S8 _TUNE_RANGE / _SAMPLING_* / _set_tuning 一式          (bridge 1865-2075)
  S9 Krea2 エンジン本体（モデル解決〜実体化）              (bridge 5677-6913)
  S10 generate_krea2_discord                              (bridge 6923-7121)

意図的に変えるもの（これ以外の差分は _tests/t_krea2_core.py が FAIL にする）:
  1. 設定の出どころ … COMFY_DIR/COMFY_PORT/output_dir を h3_server の設定から解決する
     （bridge は cell1 のグローバル。ここではヘッダで組み立てる）
  2. _node_ok … import 時に 8188 を叩く副作用をやめ、初回呼び出しで遅延プローブする
     （サーバー起動時に Krea2 ComfyUI は動いていない。8 秒ブロックするうえ結果も無意味）
  3. _krea2_resolve_ref_image(channel_id) … Discord の /pose 依存をやめ、
     _krea2_stage_ref_image(src_path) に置換（参照画像はジョブの素材として渡る）
  4. _submit_workflow_krea2 の client_id … 'synbai_discord_krea2' → 'synbai_h3server_krea2'
  5. Discord 側のフック（_mark_session_dirty / _resolve_engine / _checkpoint_by_channel）を
     ヘッダのシムで受ける。krea2_state.py が _mark_session_dirty を差し替える

**_build_krea2_wf と generate_krea2_discord は 1 バイトも変えない**（画質の同一性がこの移植の合否）。

使い方:  python h3_server/tools/extract_krea2_core.py  [--src C:/synbai/bridge_body.py]
"""
import argparse
import ast
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, '..', 'krea2_core.py'))

STATS = []


def _find_line(lines, prefix, start=0, expect=1, pick=0):
    """先頭一致する行の番号。件数が expect と違えば止める（黙って別の場所を掴まない）。"""
    hits = [i for i in range(start, len(lines)) if lines[i].startswith(prefix)]
    assert len(hits) == expect, f'先頭一致が {len(hits)} 件（{expect} 件のはず）: {prefix[:70]!r}'
    return hits[pick]


def _slice(lines, start_prefix, end_prefix, *, start_expect=1, start_pick=0):
    """start_prefix の行から end_prefix の行（含まない）まで。"""
    s = _find_line(lines, start_prefix, expect=start_expect, pick=start_pick)
    e = _find_line(lines, end_prefix, s + 1)
    seg = lines[s:e]
    while seg and (seg[-1].strip() == '' or seg[-1].startswith('# ━')):
        seg.pop()
    STATS.append(f'slice {start_prefix[:38]!r} … {len(seg)} 行')
    return seg + ['\n', '\n']


def repl_once(src, old, new, label):
    n = src.count(old)
    assert n == 1, f'[{label}] 置換対象が {n} 件（1 件でないと危険）: {old[:70]!r}'
    STATS.append('repl ' + label)
    return src.replace(old, new, 1)


HEADER = '''# -*- coding: utf-8 -*-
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

_H3_ROOT = _os_h.environ.get('SYNBAI_H3_ROOT', 'C:/synbai_h3').replace('\\\\', '/')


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
COMFY_DIR = str(_K2_LP.get('comfy_base') or (_H3_ROOT + '/comfy_base')).replace('\\\\', '/')
LOCAL_DATA_DIR = str(_H3_LP.get('data_dir') or (_H3_ROOT + '/data')).replace('\\\\', '/')
# ComfyUI に渡す --output-directory と一致させる（gpu_broker._start_krea2 が同じ値を渡す）。
# 生成画像のパスは output_dir + SaveImage の subfolder で組み立てるのでズレると「画像が無い」になる。
output_dir = LOCAL_DATA_DIR + '/outputs'


def set_output_dir(path):
    """ComfyUI の出力先を実行時に合わせる（gpu_broker が渡した値と一致させる）。"""
    global output_dir
    output_dir = str(path).replace('\\\\', '/')


# ---- Discord 側のフックを受けるシム ------------------------------------------------
# bridge では会話・永続化レイヤーが提供していた。krea2_state.py が _mark_session_dirty を差し替える。
def _mark_session_dirty():
    """状態が変わったことの通知（既定は何もしない）。krea2_state が本物に差し替える。"""
    return None


def _resolve_engine(channel_id=0):
    """チャンネル統合後はエンジンが 1 つしかない（bridge は z_image と切り替えていた）。"""
    return 'krea2'


_checkpoint_by_channel: dict = {}   # z_image 用の残り（_get_checkpoint_override が読むだけ）

'''

NODE_REPORT_OLD = '''# ── Krea2 中核ノードの導入状況レポート（cell4 の _AVAILABLE_NODE_TYPES を参照。欠落時は WF が自動 graceful degrade）──
try:
    _k2_nodes = ['FaceDetailer', 'UltralyticsDetectorProvider', 'ConditioningKrea2Rebalance',
                 'SeedVarianceEnhancerKrea2Turbo', 'VAEUtils_CustomVAELoader']
    print('  [Krea2 nodes] ' + ', '.join(f'{_n}={"ON" if _node_ok(_n) else "OFF"}' for _n in _k2_nodes))
except Exception:
    pass
'''

NODE_REPORT_NEW = '''# ── Krea2 中核ノードの導入状況レポート（欠落時は WF が自動 graceful degrade する）──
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
'''

TAIL = '''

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
'''


def _defaults_block(src):
    """Krea2 の既定値を **ソースから機械的に**拾って KREA2_DEFAULTS として書き出す。

    Krea2 の既定は PROMPT_TUNING に 1 つも無く、各所の `.get('krea2_xxx', 既定)` に散らばっている。
    手で表を書くと必ずズレるので、`.get` のリテラルをそのまま拾う。
    リテラルでない既定（`sampler or 'euler'`、`0 if KREA2_POD_PROMPT else 1` 等）は載せない。
    """
    import re as _re
    pat = _re.compile(r"\.get\(\s*'(krea2_[a-z0-9_]+)'\s*,\s*([^,()\[\]]+?)\s*\)")
    found = {}
    for key, raw in pat.findall(src):
        raw = raw.strip()
        try:
            val = ast.literal_eval(raw)
        except (ValueError, SyntaxError):
            continue                     # 式（変数・三項）は既定として出せない
        if not isinstance(val, (int, float, str, bool)):
            continue
        found.setdefault(key, val)       # 同じキーが複数あれば最初（= 生成経路の主参照）
    assert len(found) >= 20, f'既定値の抽出が少なすぎる: {len(found)} 件'
    lines = ['\n\n# ---- Krea2 の既定値（抽出時にソースの .get(key, 既定) から機械生成）--------------',
             "# 手で書き換えないこと。コード側の既定を変えたら extract_krea2_core.py を回し直す。",
             "# ここに無いキー（sampler/scheduler など既定が式になっているもの）は実行時に決まる。",
             'KREA2_DEFAULTS = {']
    for k in sorted(found):
        lines.append(f'    {k!r}: {found[k]!r},')
    lines.append('}')
    # 既定が「式」や「別の dict」にあるキーは、実オブジェクトから導出する（手書きしない）。
    lines += [
        '',
        '# LoRA 強度の既定は _KREA2_*_LORAS の default（2026-07-16 に固定 LoRA を全廃して全部 0.0）。',
        "KREA2_DEFAULTS.update({_l['tune_key']: _l['default']",
        '                       for _l in (_KREA2_QUALITY_LORAS + _KREA2_NSFW_LORAS)})',
        '# カメラ注入は Pod モードだと既定 OFF（2026-08-30「全生成が同じ構図」の原因として切った）。',
        "KREA2_DEFAULTS['krea2_camera'] = 0 if KREA2_POD_PROMPT else 1",
        "# 生成プロンプトの可視化は会話レイヤー（krea2_chat）が見る。core では使わない。",
        "KREA2_DEFAULTS.setdefault('krea2_show_prompt', 1)",
        '',
        '',
        'def effective_tuning(overrides=None):',
        '    """既定 + 上書き。アプリと会話レイヤーはこれを通す（散らばった .get を再現しない）。"""',
        '    return {**KREA2_DEFAULTS, **(overrides or {})}',
        '',
    ]
    STATS.append(f'既定値 {len(found)} 件を機械抽出 + LoRA/カメラを導出')
    return '\n'.join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', default='C:/synbai/bridge_body.py')
    a = ap.parse_args()

    raw = io.open(a.src, encoding='utf-8').read()
    lines = raw.splitlines(True)
    print(f'src: {a.src}  ({len(lines)} 行)')

    body = []
    # S1 LoRA（トリガーマップ / カテゴリ / スタック管理）
    body += _slice(lines, '# === LoRA トリガーマップ', 'print(f"🎛️  既定エンジン:')
    # S2 ckpt アーキ判定
    body += _slice(lines, 'import os as _os4', 'def _pick_default_ckpt():')
    # S3 追従補強
    body += _slice(lines, 'def _prompt_adherence_clauses(*texts):', '# === 男性絡みトリガー / LoRA ===')
    # S4 ノード実在プローブ
    body += _slice(lines, '# === 動的カスタムノード実在プローブ', '# ── プロンプト追従チューニング')
    # S5 既定チューニング
    body += _slice(lines, 'PROMPT_TUNING = {', 'def _auto_tune_for_ckpt(ckpt_name):')
    # S6 解剖アンカー
    body += _slice(lines, '# 解剖学的正確性アンカー。', '# scene_type 別 lean PREFIX subject 文')
    # S7 チューニングのチャンネル別上書き（1 行）
    body += [lines[_find_line(lines, '_tuning_by_channel: dict = {}')]] + ['\n']
    # S8 _TUNE_RANGE（★1271 と 1865 の 2 箇所で定義され、有効なのは後者）〜 _get_effective_tuning
    body += _slice(lines, '_TUNE_RANGE = {', '# セッション状態 Drive 永続化',
                   start_expect=2, start_pick=1)
    # S9 Krea2 エンジン本体（Discord に触る _krea2_notify_materialize の手前まで）
    body += _slice(lines, '# ════════ Krea2 Turbo エンジン ════════',
                   'async def _krea2_notify_materialize(')
    # S10 生成関数
    body += _slice(lines, '# ── Krea2 生成関数 ──', '# ── learn / distill (Krea2 用) ──')

    src = HEADER + ''.join(body)

    # ---- 2. _node_ok を遅延プローブに（import 時に 8188 を叩かない）--------------------
    src = repl_once(
        src,
        "_AVAILABLE_NODE_TYPES = set()\n"
        "try:\n"
        "    import requests as _reqni\n"
        "    _oini = _reqni.get(f'http://127.0.0.1:{COMFY_PORT}/object_info', timeout=8)\n"
        "    if _oini.status_code == 200:\n"
        "        _AVAILABLE_NODE_TYPES = set(_oini.json().keys())\n"
        "except Exception:\n"
        "    pass\n"
        "def _node_ok(_nt):\n"
        "    # プローブ失敗（空集合）時は True＝従来どおり挿入を試みる（graceful degrade）\n"
        "    return (not _AVAILABLE_NODE_TYPES) or (_nt in _AVAILABLE_NODE_TYPES)\n",
        "# 【移植】bridge は import 時に 8188 を叩いていたが、サーバー起動時に Krea2 ComfyUI は\n"
        "#   動いていない（8 秒ブロックして空集合になるだけ）。初回の _node_ok で遅延プローブする。\n"
        "_AVAILABLE_NODE_TYPES = set()\n"
        "_NODE_TYPES_PROBED = False\n"
        "def _node_ok(_nt):\n"
        "    # プローブ失敗（空集合）時は True＝従来どおり挿入を試みる（graceful degrade）\n"
        "    global _AVAILABLE_NODE_TYPES, _NODE_TYPES_PROBED\n"
        "    if not _NODE_TYPES_PROBED:\n"
        "        _NODE_TYPES_PROBED = True\n"
        "        try:\n"
        "            import requests as _reqni\n"
        "            _oini = _reqni.get(f'http://127.0.0.1:{COMFY_PORT}/object_info', timeout=8)\n"
        "            if _oini.status_code == 200:\n"
        "                _AVAILABLE_NODE_TYPES = set(_oini.json().keys())\n"
        "        except Exception:\n"
        "            pass\n"
        "    return (not _AVAILABLE_NODE_TYPES) or (_nt in _AVAILABLE_NODE_TYPES)\n",
        '_node_ok を遅延プローブ化')

    # ---- 3. /pose 依存の参照画像解決を落とす（TAIL の _krea2_stage_ref_image に置換）------
    s = src.index('def _krea2_resolve_ref_image(channel_id):')
    e = src.index('# ── 【2026-08-16 B-7】ランタイム gloss sanitizer', s)
    src = src[:s] + ('# 【移植】_krea2_resolve_ref_image(channel_id) は Discord の /pose 依存だったので\n'
                     '#   末尾の _krea2_stage_ref_image(src_path) に置き換えた（参照画像はジョブの素材で渡る）。\n\n') + src[e:]
    STATS.append('repl /pose 依存の参照画像解決を除去')

    # ---- 3b. 起動時のノードレポートを関数化（import 時に 8188 を 8 秒待たない）-----------
    src = repl_once(src, NODE_REPORT_OLD, NODE_REPORT_NEW, 'ノードレポートを関数化')

    # ---- 4. client_id から discord を落とす ------------------------------------------
    src = repl_once(src, "_nonce = f'synbai_discord_krea2:", "_nonce = f'synbai_h3server_krea2:",
                    'client_id の discord 表記')

    src += TAIL
    src += _defaults_block(src)

    # ---- 検証 -----------------------------------------------------------------------
    tree = ast.parse(src)          # 構文
    names = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
    for must in ('_build_krea2_wf', 'generate_krea2_discord', '_krea2_age_anchor', '_krea2_strip_gloss',
                 '_krea2_camera_spec', '_krea2_is_act_scene', '_krea2_resolve_face_trigger',
                 '_trigger_present', '_ensure_model_local', '_lora_wf_name', '_node_ok',
                 '_prompt_adherence_clauses', '_submit_workflow_krea2',
                 '_wait_for_completion_image_krea2', '_krea2_channel_loras', '_get_effective_tuning',
                 '_set_tuning', '_scan_ckpts_by_arch', '_ckpt_arch_probe', '_krea2_stage_ref_image'):
        assert must in names, f'抽出漏れ: {must}'
    assert 'import discord' not in src, 'discord が残っている'
    assert 'channel.send' not in src, 'Discord の送信が残っている'
    assert 'synbai_discord' not in src, 'discord 表記が残っている'
    # /pose 依存（Discord の添付画像キャッシュ）が実コードとして残っていないこと。
    # 説明文で _get_pose に言及するのは可（何を置き換えたかを残すため）。
    assert "globals().get('_get_pose')" not in src, '/pose 依存が残っている'
    assert 'def _krea2_resolve_ref_image' not in src, '旧 /pose 版の参照画像解決が残っている'

    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(src)
    print(f'\n書き出し: {OUT}  ({len(src.splitlines())} 行)')
    for s_ in STATS:
        print('  -', s_)
    print(f'\n関数 {len(names)} 個')


if __name__ == '__main__':
    sys.exit(main())
