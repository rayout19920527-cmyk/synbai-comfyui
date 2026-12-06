# -*- coding: utf-8 -*-
"""h3_server/h3_core.py（bridge_body_h3.py から切り出した Discord 非依存コア）の回帰テスト。

  A*  … 抽出の不変条件（discord 無し・import 時に ComfyUI を起動しない・副作用が関数化されている）
  B*  … 意図した差分だけが元コードと違う（AST 正規化して関数単位で突合。allowlist 以外の差分は FAIL）
  C*  … ドット付き参照キー / <d> 保護 / cancel の挙動（実 import・ComfyUI 無し）

使い方: プロジェクトルートで  python -X utf8 _tests/t_h3_core.py
元ファイル C:/synbai_h3/bridge_body_h3.py が無い環境では B* をスキップする。
"""
import ast
import inspect
import os
import re
import socket
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CORE = os.path.join(ROOT, 'h3_server', 'h3_core.py')
BRIDGE = os.environ.get('SYNBAI_H3_BRIDGE', 'C:/synbai_h3/bridge_body_h3.py')

FAILS = []


def ck(name, cond, extra=''):
    print(('  OK   ' if cond else '  FAIL ') + name
          + (('   ' + str(extra)[:300]) if (extra and not cond) else ''))
    if not cond:
        FAILS.append(name)


SRC = open(CORE, encoding='utf-8').read()
TREE = ast.parse(SRC)

print('=' * 70)
print('[A] 抽出の不変条件')
print('=' * 70)
ck('A1 import discord が無い', 'import discord' not in SRC)
_top_calls = [ast.unparse(n)[:80] for n in TREE.body
              if isinstance(n, (ast.Expr, ast.Assign)) and isinstance(getattr(n, 'value', None), ast.Call)]
ck('A2 トップレベルで _launch_comfy を呼ばない', not any('_launch_comfy' in c for c in _top_calls), _top_calls)
ck('A3 トップレベルで watchdog スレッドを起こさない', not any('_comfy_watchdog' in c for c in _top_calls))
ck('A4 トップレベルで torch を import しない', 'import torch' not in SRC.split('def ')[0])
for fn in ('start_comfy', 'stop_comfy', 'preflight', 'check_required_models', '_h3_ref_key',
           '_h3_eta_min', '_h3_postchain_with', '_h3_interrupt'):
    ck(f'A5 def {fn} がある', f'def {fn}(' in SRC)
ck('A6 class H3Cancelled がある', 'class H3Cancelled(' in SRC)
ck('A7 H3_REF_FORMAT の既定が dotted', re.search(r'^H3_REF_FORMAT = "dotted"', SRC, re.M) is not None)
ck('A8 必須モデル欠落は import 時に raise しない', "raise RuntimeError(\n        f'必須モデルが揃っていません" not in SRC)
ck('A9 8188 をコードで参照しない（画像側と分離。コメントは可）',
   '127.0.0.1:8188' not in SRC and re.search(r'COMFY_PORT\s*=\s*8188', SRC) is None)

print('=' * 70)
print('[B] 元コードとの差分は allowlist の関数だけ')
print('=' * 70)
ALLOW = {
    '_wait_h3', '_h3_to_english', '_build_h3_r2v_wf', '_h3_schema_issues', 'dry_run_h3',
    'probe_h3_ref_format', 'generate_h3_ref2v', 'generate_h3_i2v', 'generate_h3_t2v',
    '_h3_eta_min',   # bot 部から移した際に出自の docstring を足した（本体は同じ）
    '_launch_comfy',  # stdout をパイプ→ログファイル直書きに（親が死ぬと Errno 22 で生成が落ちる、09-12）
}
if os.path.exists(BRIDGE):
    _b = ast.parse(open(BRIDGE, encoding='utf-8').read())

    def _funcs(tree):
        out = {}
        for n in tree.body:
            if isinstance(n, ast.FunctionDef):
                out[n.name] = ast.unparse(n)
        return out
    fb, fc = _funcs(_b), _funcs(TREE)
    common = sorted(set(fb) & set(fc))
    ck('B1 共通関数が十分にある（抽出時 92）', len(common) >= 85, len(common))
    diff = sorted(n for n in common if fb[n] != fc[n])
    unexpected = [n for n in diff if n not in ALLOW]
    ck('B2 allowlist 外の関数が元と一致', not unexpected, unexpected)
    ck('B3 allowlist の関数は実際に変わっている（変えたつもりが無変更＝抽出漏れ）',
       set(diff) >= {'_wait_h3', '_h3_to_english', '_build_h3_r2v_wf', 'dry_run_h3'}, sorted(set(ALLOW) - set(diff)))
    for name in ('generate_h3_longform', '_h3_postchain', '_mosaic_video', '_mosaic_qc', '_h3_concat',
                 '_h3_structured_prompt', '_build_r2v_prompt', '_h3_apply_loras', '_h3_apply_turbo',
                 '_h3_fill_missing_widgets', '_h3_upload', '_submit_h3', '_kill_stale_comfy'):
        ck(f'B4 {name} は元と一致', name in fc and fb.get(name) == fc.get(name))
else:
    print('  SKIP  元ファイルが無いので B* を省略:', BRIDGE)

print('=' * 70)
print('[C] 実 import での挙動（ComfyUI 無し）')
print('=' * 70)
os.environ.setdefault('SYNBAI_H3_ROOT', 'C:/synbai_h3')
sys.path.insert(0, ROOT)


def _port_open(p):
    s = socket.socket(); s.settimeout(0.3)
    try:
        return s.connect_ex(('127.0.0.1', p)) == 0
    finally:
        s.close()


_before = _port_open(8288)
try:
    from h3_server import h3_core as C
    ck('C1 import できる', True)
except SystemExit as e:
    ck('C1 import できる', False, f'SystemExit: {e}（SYNBAI_H3_ROOT の local_paths_h3.json が無い？）')
    C = None
if C is not None:
    ck('C2 import で ComfyUI が立たない', _port_open(8288) == _before)
    ck('C3 comfy_proc は None', C.comfy_proc is None)
    # <d> 保護（翻訳器を差し替えて確認）
    C._h3_to_english_via_grok = lambda p: 'EN: ' + p
    C._h3_en_ok = lambda t: bool(t)
    os.environ['ANTHROPIC_API_KEY'] = ''
    _in = '微笑む。 (S1) says: <d>[Japanese] ちょっとだけ、休憩。</d> 立ち上がる。'
    _out = C._h3_to_english(_in)
    ck('C4 <d>…</d> が翻訳で不変', '<d>[Japanese] ちょっとだけ、休憩。</d>' in _out and 'EN:' in _out, _out)
    ck('C5 英語はそのまま（翻訳器を呼ばない）', C._h3_to_english('a woman smiles') == 'a woman smiles')
    # ドット付きキー
    wf, _ = C._build_h3_r2v_wf(['a.png', 'b.png'], None, None, prompt='t', seconds=5, seed=1, res='1344x768', loras=[])
    keys = sorted(k for k in wf['136']['inputs'] if re.search(r'ref_(image|video|audio)_\d+$', k))
    ck('C6 参照キーがドット付き', keys == ['ref_images.ref_image_0', 'ref_images.ref_image_1'], keys)
    ck('C7 グループ名の直置きが無い', 'ref_images' not in wf['136']['inputs'])
    C.H3_REF_FORMAT = 'flat'
    wf2, _ = C._build_h3_r2v_wf(['a.png'], None, None, prompt='t', seconds=5, seed=1, res='1344x768', loras=[])
    ck('C8 flat に切り替えると従来のフラット名', 'ref_image_0' in wf2['136']['inputs'])
    C.H3_REF_FORMAT = 'dotted'
    # _h3_ref_key
    ck('C9 _h3_ref_key が group.name を返す', C._h3_ref_key('ref_videos', 'ref_video_0') == 'ref_videos.ref_video_0')
    # cancel
    import threading
    ev = threading.Event(); ev.set()
    _hit = []
    C._h3_interrupt = lambda: _hit.append(1)
    try:
        C._wait_h3('x', timeout=3, cancel=ev)
        ck('C10 cancel で H3Cancelled', False)
    except C.H3Cancelled:
        ck('C10 cancel で H3Cancelled', True)
    ck('C11 cancel で /interrupt を打つ', bool(_hit))
    # schema issues がドット付きを既知扱い（偽 object_info）
    C._h3_object_info = lambda: {'MiniMaxH3ReferenceToVideo': {'input': {
        'required': {'prompt': ['STRING', {}]},
        'optional': {'ref_images': ['COMFY_AUTOGROW_V3', {'template': {'prefix': 'ref_image_', 'max': 9}}]}}}}
    iss = C._h3_schema_issues({'136': {'class_type': 'MiniMaxH3ReferenceToVideo',
                                        'inputs': {'prompt': 'x', 'ref_images.ref_image_0': ['1', 0]}}})
    ck('C12 schema_issues がドット付きを unknown にしない', iss['unknown_inputs'] == [], iss)
    iss2 = C._h3_schema_issues({'136': {'class_type': 'MiniMaxH3ReferenceToVideo',
                                         'inputs': {'prompt': 'x', 'ref_images': {'a': 1}}}})
    ck('C13 グループ名の直置きは検出する', any('ref_images' in x for x in iss2['unknown_inputs']), iss2)
    ck('C14 _h3_eta_min が使える', abs(C._h3_eta_min('i2v', 5, 1, 20) - 6.5) < 1e-6)
    _fm = C._h3_format_exec_error([['execution_start', {}], ['execution_error', {
        'node_id': '125', 'node_type': 'SamplerCustomAdvanced', 'exception_type': 'OSError',
        'exception_message': '[Errno 22] Invalid argument\n', 'traceback': ['x'] * 40}]])
    ck('C15 実行エラーが 1 行に整形される', _fm == 'SamplerCustomAdvanced(#125): OSError: [Errno 22] Invalid argument', _fm)
    ck('C16 _launch_comfy がパイプを使わない', 'subprocess.PIPE' not in inspect.getsource(C._launch_comfy))

print('=' * 70)
if FAILS:
    print('FAILS:', FAILS)
    sys.exit(1)
print('ALL OK')
