# -*- coding: utf-8 -*-
"""
_apply_r1r4_all.py — 3 パッチファイル (cell1/4/5/7) を synbai_discord_bridge.ipynb に一括適用。

使い方:
    python -X utf8 _apply_r1r4_all.py
"""
import json, sys, os, ast

NB_PATH = 'synbai_discord_bridge.ipynb'

# パッチモジュール読み込み
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _patch_r1r4_c1c7 import patch_cell1, patch_cell7
from _patch_r1r4_cell4 import patch_cell4
from _patch_r1r4_cell5 import patch_cell5

print(f'📖 {NB_PATH} を読み込み中...')
with open(NB_PATH, 'r', encoding='utf-8') as f:
    nb = json.load(f)

cells = nb['cells']
print(f'   全セル数: {len(cells)}')
for i, c in enumerate(cells):
    t = c['cell_type'][:2]
    s = ''.join(c['source'])[:60].replace('\n', ' ')
    print(f'   [{i}] {t}: {s}')

def get_src(nb_idx):
    return ''.join(cells[nb_idx]['source'])

def set_src(nb_idx, new_src):
    lines = new_src.split('\n')
    result = []
    for i, line in enumerate(lines):
        if i < len(lines) - 1:
            result.append(line + '\n')
        else:
            result.append(line)
    cells[nb_idx]['source'] = result

results = {}

# ── Cell 1 ──────────────────────────────────────
print('\n🔧 Cell 1 パッチ...')
try:
    src1 = get_src(1)
    patched1 = patch_cell1(src1)
    set_src(1, patched1)
    results['cell1'] = '✅ OK'
    print(f'   {len(src1)} → {len(patched1)} chars')
except Exception as e:
    results['cell1'] = f'❌ {e}'
    print(f'   ❌ {e}')

# ── Cell 4 ──────────────────────────────────────
print('\n🔧 Cell 4 パッチ...')
try:
    src4 = get_src(4)
    patched4 = patch_cell4(src4)
    set_src(4, patched4)
    results['cell4'] = '✅ OK'
    print(f'   {len(src4)} → {len(patched4)} chars')
except Exception as e:
    results['cell4'] = f'❌ {e}'
    print(f'   ❌ {e}')

# ── Cell 5 ──────────────────────────────────────
print('\n🔧 Cell 5 パッチ...')
try:
    src5 = get_src(5)
    patched5 = patch_cell5(src5)
    set_src(5, patched5)
    results['cell5'] = '✅ OK'
    print(f'   {len(src5)} → {len(patched5)} chars')
except Exception as e:
    results['cell5'] = f'❌ {e}'
    print(f'   ❌ {e}')

# ── Cell 7 ──────────────────────────────────────
print('\n🔧 Cell 7 パッチ...')
try:
    src7 = get_src(7)
    patched7 = patch_cell7(src7)
    set_src(7, patched7)
    results['cell7'] = '✅ OK'
    print(f'   {len(src7)} → {len(patched7)} chars')
except Exception as e:
    results['cell7'] = f'❌ {e}'
    print(f'   ❌ {e}')

# ── 失敗チェック ──────────────────────────────────
failed = [k for k, v in results.items() if not v.startswith('✅')]
if failed:
    print(f'\n❌ 以下のセルでパッチ失敗: {failed}')
    for k in failed:
        print(f'   {k}: {results[k]}')
    sys.exit(1)

# ── 書き戻し ──────────────────────────────────
print(f'\n💾 {NB_PATH} に書き戻し中...')
with open(NB_PATH, 'w', encoding='utf-8') as f:
    json.dump(nb, f, ensure_ascii=False, indent=1)

# ── JSON 検証 ──────────────────────────────────
print('\n🔍 JSON 再読み込み検証...')
with open(NB_PATH, 'r', encoding='utf-8') as f:
    json.load(f)
print('   ✅ JSON valid')

# ── AST 検証 ──────────────────────────────────
print('\n🔍 各セルの AST 検証...')
for ci in [1, 4, 5, 7]:
    src = get_src(ci)
    try:
        ast.parse(src)
        print(f'   cell {ci}: ✅ AST OK ({len(src)} chars)')
    except SyntaxError as e:
        print(f'   cell {ci}: ❌ SyntaxError at line {e.lineno}: {e.msg}')
        sys.exit(1)

print(f'\n🎉 全パッチ適用完了!')
for k, v in results.items():
    print(f'   {k}: {v}')
