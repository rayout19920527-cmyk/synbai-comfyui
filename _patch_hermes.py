"""Grok → Hermes 4 (OpenRouter) への置換パッチ。
cell-0 (Markdown), cell-1 (Secrets), cell-5 (会話エンジン) を更新する。
"""
import json, sys, ast, re

NB_PATH = 'synbai_discord_bridge.ipynb'
nb = json.load(open(NB_PATH, encoding='utf-8'))
cells = nb['cells']

def find_cell(cell_id):
    for i, c in enumerate(cells):
        if c.get('id') == cell_id:
            return i, c
    raise KeyError(f'cell id {cell_id!r} not found')

def set_source(cell, src: str):
    lines = src.splitlines(keepends=True)
    if lines and not lines[-1].endswith('\n'):
        lines[-1] += '\n'
    if lines:
        lines[-1] = lines[-1].rstrip('\n')
    cell['source'] = lines

def get_source(cell) -> str:
    return ''.join(cell['source'])

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# cell-0: Markdown — Grok → Hermes 表記, Secrets 表を更新
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
_, c0 = find_cell('cell-0')
src0 = get_source(c0)

src0 = src0.replace(
    '| `XAI_API_KEY` | [console.x.ai](https://console.x.ai) → API Keys（会話エンジン Grok 用、必須） |',
    '| `OPENROUTER_API_KEY` | [openrouter.ai/keys](https://openrouter.ai/keys) → API Keys（会話エンジン Hermes 4 用、必須） |',
)
src0 = src0.replace(
    'チャンネルに普通のメッセージを投稿するだけで Grok が意図を解釈して画像を生成します。',
    'チャンネルに普通のメッセージを投稿するだけで Hermes が意図を解釈して画像を生成します。',
)
src0 = src0.replace(
    '- **Grok（grok-4-fast-reasoning）** がリクエストを解釈し、`costume_pool`（衣装+背景リスト）と `pose_pool`（ポーズ+構図リスト）を毎回新規生成',
    '- **Hermes 4 405B (OpenRouter)** がリクエストを解釈し、`costume_pool`（衣装+背景リスト）と `pose_pool`（ポーズ+構図リスト）を毎回新規生成',
)
src0 = src0.replace(
    '- **被写体記述**（young Japanese woman...）は PREFIX として自動付与 — Grok は書かない',
    '- **被写体記述**（young Japanese woman...）は PREFIX として自動付与 — LLM は書かない',
)
src0 = src0.replace(
    '- **体テカリ・露出 SUFFIX** は自動付与 — Grok は書かない',
    '- **体テカリ・露出 SUFFIX** は自動付与 — LLM は書かない',
)

set_source(c0, src0)
print('✅ cell-0 (Markdown) Grok → Hermes 更新済み')

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# cell-1: Secrets — XAI_API_KEY → OPENROUTER_API_KEY
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
_, c1 = find_cell('cell-1')
src1 = get_source(c1)

src1 = src1.replace(
    'XAI_API_KEY        = _get_secret("XAI_API_KEY",        required=True)',
    'OPENROUTER_API_KEY = _get_secret("OPENROUTER_API_KEY", required=True)',
)
src1 = src1.replace(
    "print(f\"🤖 Grok 会話:  {'ON' if XAI_API_KEY else 'OFF'}\")",
    "print(f\"🤖 Hermes 会話 (OpenRouter): {'ON' if OPENROUTER_API_KEY else 'OFF'}\")",
)

set_source(c1, src1)
# 構文チェック
clean1 = '\n'.join(
    '' if l.lstrip().startswith('!') or l.lstrip().startswith('%') else l
    for l in src1.splitlines()
)
try:
    ast.parse(clean1)
    print('✅ cell-1 構文 OK')
except SyntaxError as e:
    print(f'❌ cell-1 構文エラー: {e}')
    sys.exit(1)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# cell-5: 会話エンジン本体を _cell5_source.py で全置換
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
_, c5 = find_cell('cell-5')
src5 = open('_cell5_source.py', encoding='utf-8').read()
set_source(c5, src5.strip())

clean5 = '\n'.join(
    '' if l.lstrip().startswith('!') or l.lstrip().startswith('%') else l
    for l in src5.splitlines()
)
try:
    ast.parse(clean5)
    print('✅ cell-5 構文 OK')
except SyntaxError as e:
    print(f'❌ cell-5 構文エラー: {e}')
    sys.exit(1)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 残存 Grok / XAI 参照チェック（cell-0 除く: Markdown はコード外）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
fail = False
for i, c in enumerate(cells):
    if c.get('id') == 'cell-0':   # Markdown はスキップ
        continue
    if c['cell_type'] != 'code':
        continue
    src = get_source(c)
    for pattern in ('XAI_API_KEY', 'api.x.ai', '_grok_client', '_GROK_MODEL', '_grok_select_matching'):
        if pattern in src:
            print(f'❌ cell {i} (id={c.get("id")}) に残存: {pattern!r}')
            fail = True
if fail:
    sys.exit(1)
print('✅ 残存 Grok/XAI 参照なし')

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 保存
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
json.dump(nb, open(NB_PATH, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(f'✅ {NB_PATH} 保存完了')
