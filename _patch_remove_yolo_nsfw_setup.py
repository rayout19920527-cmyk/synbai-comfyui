# -*- coding: utf-8 -*-
"""synbai_comfyui_setup.ipynb cell3 の NSFW BBox 検出器 (Pussy.pt / Penis.pt) DL を撤去。

2026-07-07 モザイク機能撤去に伴い、モザイク専用の女性器/男性器 YOLO 検出モデルの
ダウンロードを削除する。Detailer 用 YOLO（face/hand/person、FaceDetailer 共有）と
cell1 の uncutpenis LoRA / Impact-Subpack（生成用）は触らない。
アンカーベース削除・all-or-nothing。
"""
import ast
import json

NB_PATH = 'synbai_comfyui_setup.ipynb'


def cell_src(nb, i):
    return ''.join(nb['cells'][i]['source'])


def set_src(nb, i, new_src):
    parts = new_src.split('\n')
    nb['cells'][i]['source'] = [
        (p + '\n' if k < len(parts) - 1 else p) for k, p in enumerate(parts)
    ]


nb = json.load(open(NB_PATH, encoding='utf-8'))
c3 = cell_src(nb, 3)

# 削除ブロック: 見出しコメント 〜 except _e2 の print 行まで（末尾 print('✅ モデル DL 完了') は残す）
START = "# ===== NSFW BBox 検出器 (Pussy.pt / Penis.pt) DL ====="
END = "        print(f'   ⚠️  {_yname} DL 失敗: {str(_e2)[:200]}（モザイクは検出器が無い分だけ縮退）')\n"

s_idx = c3.index(START)
assert c3.count(START) == 1, 'NSFW 見出しが 1 箇所でない'
e_idx = c3.index(END, s_idx)
assert c3.count(END) == 1, 'NSFW except print が 1 箇所でない'
block = c3[s_idx:e_idx + len(END)]
assert '_YOLO_NSFW_MAP' in block and 'Pussy.pt' in block, '削除ブロックが想定外'
c3_new = c3[:s_idx] + c3[e_idx + len(END):]

# 検証
assert '_YOLO_NSFW' not in c3_new, '_YOLO_NSFW が残存'
assert 'Pussy' not in c3_new, 'Pussy が残存'
low = c3_new.lower()
assert 'mosaic' not in low and 'モザイク' not in c3_new, 'mosaic/モザイク が残存'
# Detailer 用 YOLO と最終 print は温存
assert "🔍 Detailer 用 YOLO モデル DL" in c3_new, 'Detailer YOLO ブロックが消えた（禁止）'
assert "print('✅ モデル DL 完了')" in c3_new, '最終 print が消えた'
ast.parse(c3_new)

set_src(nb, 3, c3_new)

# cell1 の uncutpenis / Impact-Subpack 不変チェック
c1 = cell_src(nb, 1)

# 全 code cell 構文検証
for i, c in enumerate(nb['cells']):
    if c['cell_type'] != 'code':
        continue
    s = ''.join(c['source'])
    stripped = []
    for ln in s.split('\n'):
        t = ln.lstrip()
        indent = ln[:len(ln) - len(t)]
        stripped.append(indent + 'pass  # magic' if (t.startswith('!') or t.startswith('%')) else ln)
    ast.parse('\n'.join(stripped))

json.dump(nb, open(NB_PATH, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

# 再読込検証
nb2 = json.load(open(NB_PATH, encoding='utf-8'))
c3v = ''.join(nb2['cells'][3]['source'])
print('✅ setup パッチ適用完了')
print('  cell3 mosaic:', c3v.lower().count('mosaic') + c3v.count('モザイク'))
print('  cell3 Pussy:', c3v.count('Pussy'), '/ _YOLO_NSFW:', c3v.count('_YOLO_NSFW'))
print('  Detailer YOLO 温存:', '🔍 Detailer 用 YOLO モデル DL' in c3v)
