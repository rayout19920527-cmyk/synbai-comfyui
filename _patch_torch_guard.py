# -*- coding: utf-8 -*-
"""
_patch_torch_guard.py — base bridge cell2 に torch 保護を実装（2026-07-03）

背景:
  cell2 は ComfyUI + 全カスタムノードの requirements.txt を `uv pip install --system` で
  無差別インストールしており、requirements に含まれる torch/torchvision/torchaudio が
  新しい Colab ベースイメージ上で CUDA 非対応の組み合わせに入れ替えられることがある。
  結果、nvidia-smi は GPU を見えるのに torch.cuda が初期化できず、ComfyUI が
  `RuntimeError: No CUDA GPUs are available` で exit=1 になる（2026-07-03 実機）。

対策（3 点、すべて cell2）:
  E1: torch 系のインストール前バージョンを snapshot + requirements から torch 系行を
      除外する `_filter_torch_req()` を定義
  E2: requirements インストールを `_filter_torch_req(req)` 経由に変更
  E3: pip セクション末尾に torch CUDA 事後検査を追加。壊れていたら snapshot バージョンへ
      自動復元（それでもダメなら新規 VM 案内）

適用対象: synbai_discord_bridge.ipynb cell2（真実のソース）
unified へは _gen_unified_bridge.py 再生成で伝播（このスクリプトでは触らない）
"""
import json
import re
import ast

NB_PATH = 'synbai_discord_bridge.ipynb'

nb = json.load(open(NB_PATH, encoding='utf-8'))
cell = nb['cells'][2]
src = ''.join(cell['source'])

# ── E1: snapshot + フィルタ関数（install ループの直前に挿入）─────────────
ANCHOR_E1 = "install_failures = []\nfor i, (label, req) in enumerate(req_files, 1):"
assert src.count(ANCHOR_E1) == 1, f'E1 アンカーが {src.count(ANCHOR_E1)} 件（期待 1）'

BLOCK_E1 = """# ── torch 保護（2026-07-03）─────────────────────────────────────
# requirements 経由で torch/torchvision/torchaudio が入れ替わると、新しい Colab イメージで
# CUDA が壊れる（nvidia-smi は GPU を見えるのに torch.cuda 初期化不可 → ComfyUI が
# `RuntimeError: No CUDA GPUs are available` で exit=1）。
# ① requirements から torch 系行を除外してインストール ② 事後検査で壊れていたら元版へ自動復元。
import importlib.metadata as _ilmd
import re as _re_tg
import tempfile as _tf_tg
_TORCH_PKGS = ('torch', 'torchvision', 'torchaudio')
_torch_before = {}
for _p in _TORCH_PKGS:
    try:
        _torch_before[_p] = _ilmd.version(_p)
    except Exception:
        pass
print('  [torch 保護] 現在: ' + ', '.join(f'{_k}=={_v}' for _k, _v in _torch_before.items()))
_TORCH_LINE_RE = _re_tg.compile(r'^(torch|torchvision|torchaudio)\\s*([<>=!~;\\[].*)?$', _re_tg.I)
def _filter_torch_req(req_path):
    \"\"\"requirements から torch 系行を除いた一時ファイルパスを返す（該当行なしなら原本）。\"\"\"
    try:
        with open(req_path, encoding='utf-8', errors='replace') as _f:
            _lines = _f.readlines()
    except Exception:
        return req_path
    _kept = [_l for _l in _lines if not _TORCH_LINE_RE.match(_l.strip())]
    if len(_kept) == len(_lines):
        return req_path
    _tmp = _tf_tg.NamedTemporaryFile('w', suffix='_req.txt', delete=False, encoding='utf-8')
    _tmp.write(''.join(_kept))
    _tmp.close()
    return _tmp.name

"""
src = src.replace(ANCHOR_E1, BLOCK_E1 + ANCHOR_E1, 1)

# ── E2: requirements インストールをフィルタ経由に ─────────────────────
OLD_E2 = "    res = subprocess.run(['uv', 'pip', 'install', '--system', '-q', '-r', req],"
NEW_E2 = "    res = subprocess.run(['uv', 'pip', 'install', '--system', '-q', '-r', _filter_torch_req(req)],"
assert src.count(OLD_E2) == 1, f'E2 アンカーが {src.count(OLD_E2)} 件（期待 1）'
src = src.replace(OLD_E2, NEW_E2, 1)

# ── E3: pip セクション末尾に CUDA 事後検査 + 自動復元 ─────────────────
ANCHOR_E3 = "else:\n    print(f'\\n✅ インストール完了')\n"
assert src.count(ANCHOR_E3) == 1, f'E3 アンカーが {src.count(ANCHOR_E3)} 件（期待 1）'

BLOCK_E3 = """
# ── torch CUDA 事後検査（新 Colab イメージで torch が壊れた場合の自動復元）──
_chk = subprocess.run([sys.executable, '-c', 'import torch, sys; sys.exit(0 if torch.cuda.is_available() else 1)'],
                      capture_output=True, text=True)
if _chk.returncode != 0:
    print('⚠️  torch が GPU を見失っています（torch.cuda 不可）。インストール前のバージョンへ復元します...')
    _pins = [f'{_p}=={_v}' for _p, _v in _torch_before.items()]
    if _pins:
        subprocess.run(['uv', 'pip', 'install', '--system', '-q', '--reinstall'] + _pins,
                       capture_output=True, text=True)
        _chk2 = subprocess.run([sys.executable, '-c', 'import torch, sys; sys.exit(0 if torch.cuda.is_available() else 1)'],
                               capture_output=True, text=True)
        if _chk2.returncode == 0:
            print('  ✅ torch 復元完了（CUDA OK）')
        else:
            print('  ❌ 復元後も CUDA 不可。ランタイムを削除して新規 VM でやり直してください')
    else:
        print('  ❌ インストール前の torch バージョンを特定できず自動復元不可')
else:
    print('✅ torch CUDA 検査 OK')
"""
src = src.replace(ANCHOR_E3, ANCHOR_E3 + BLOCK_E3, 1)

# ── 検証: 構文（IPython マジックは pass 読み替え）＋残存カウント ─────────
src_check = re.sub(r'^(\s*)[!%].*$', r'\1pass', src, flags=re.M)
compile(src_check, '<cell2>', 'exec', flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
assert src.count('_filter_torch_req') == 2, f'_filter_torch_req が {src.count("_filter_torch_req")} 件（期待 2: def 1 + 使用 1）'
assert src.count('_torch_before') == 4, f'_torch_before が {src.count("_torch_before")} 件（期待 4）'
assert src.count('torch CUDA 事後検査') == 1

cell['source'] = src.splitlines(keepends=True)

json.dump(nb, open(NB_PATH, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
json.load(open(NB_PATH, encoding='utf-8'))
print('✅ _patch_torch_guard.py 適用完了: cell2 に torch 保護（フィルタ+事後検査+自動復元）を実装')
