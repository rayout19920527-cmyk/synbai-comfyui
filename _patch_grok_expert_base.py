# -*- coding: utf-8 -*-
"""
_patch_grok_expert_base.py

base ノート `synbai_discord_bridge.ipynb`（真実のソース）の Grok を現行フラグシップ `grok-4.5` に更新し、
会話ループでは `reasoning_effort='high'` を常時付与（ユーザー指示「グロックは常時エキスパート」）。
統合Bridge へは `_gen_unified_bridge.py` 再生成で自動伝播。

背景: `grok-4` は 2026-05-15 に retired。現行は `grok-4.5`（reasoning_effort low/med/high を受け付ける＝エキスパート化可能）。

変更（base cell5）:
  1. `_LLM_REGISTRY` の grok エントリ `grok-4` → `grok-4.5`（label も Grok 4.5）。
  2. `_analyze_image_via_grok` の `model='grok-4'` → `'grok-4.5'`（Vision フォールバック。reasoning_effort は付けない＝画像解析の安定優先）。
  3. `_research_adult_market_via_grok` の default `'grok-4'` → `'grok-4.5'`。
  4. `chat_turn` の会話 create に `reasoning_effort='high'` を grok のときだけ付与。
     API が万一 reasoning_effort を拒否しても既存の native→フラット化リトライで `pop` して回復するよう、リトライ側に安全網を追加。

注意: reasoning_effort は**会話ループ限定**（Vision フォールバック / select-matching / 市場リサーチには付けない＝NSFW 画像解析や補助呼び出しの安定を壊さない）。
      Krea2 会話（`chat_turn_krea2`）と generator 内の grok-4 文字列は `_gen_unified_bridge.py` 側で別途修正。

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


REG_OLD = "    'grok':   {'model': 'grok-4',                     'provider': 'xai',        'label': 'Grok 4'},\n"
REG_NEW = "    'grok':   {'model': 'grok-4.5',                   'provider': 'xai',        'label': 'Grok 4.5'},\n"

VIS_OLD = "            model='grok-4',\n"
VIS_NEW = "            model='grok-4.5',\n"

MKT_OLD = "                model=globals().get('GROK_MODEL_VIDEO', 'grok-4'),\n"
MKT_NEW = "                model=globals().get('GROK_MODEL_VIDEO', 'grok-4.5'),\n"

# chat_turn: reasoning_effort='high' を grok のときだけ付与
KW_OLD = "                _create_kw = dict(model=_model, max_tokens=8192, temperature=0.7, messages=hermes_msgs)\n"
KW_NEW = (
    "                _create_kw = dict(model=_model, max_tokens=8192, temperature=0.7, messages=hermes_msgs)\n"
    "                if _model_key == 'grok':\n"
    "                    _create_kw['reasoning_effort'] = 'high'   # グロックは常時エキスパート（2026-07-14）\n"
)

# retry 側: reasoning_effort が原因の失敗を回復できるよう pop（native→フラット化リトライの安全網）
RETRY_OLD = "                        _create_kw['messages'] = _to_hermes_messages(_get_history(channel_id), _full_system, include_tools_xml=False)\n"
RETRY_NEW = (
    "                        _create_kw.pop('reasoning_effort', None)   # reasoning_effort 非対応で落ちた場合の安全網\n"
    "                        _create_kw['messages'] = _to_hermes_messages(_get_history(channel_id), _full_system, include_tools_xml=False)\n"
)


def main():
    nb = json.load(open(NB, encoding='utf-8'))
    c5 = nb['cells'][5]
    s5 = _cell_src(c5)

    s5 = repl_once(s5, REG_OLD, REG_NEW, 'LLM_REGISTRY grok')
    s5 = repl_once(s5, VIS_OLD, VIS_NEW, 'grok vision model')
    s5 = repl_once(s5, MKT_OLD, MKT_NEW, 'grok market model')
    s5 = repl_once(s5, KW_OLD, KW_NEW, 'chat_turn reasoning_effort')
    s5 = repl_once(s5, RETRY_OLD, RETRY_NEW, 'chat_turn retry pop')

    try:
        ast.parse(s5)
    except SyntaxError as e:
        print(f'❌ cell5 構文エラー: {e}')
        sys.exit(1)

    _set_cell(c5, s5)
    with open(NB, 'w', encoding='utf-8') as f:
        json.dump(nb, f, ensure_ascii=False, indent=1)
        f.write('\n')

    json.load(open(NB, encoding='utf-8'))
    print('OK: _patch_grok_expert_base.py 適用完了（grok-4.5 + chat_turn reasoning_effort=high 常時）')


if __name__ == '__main__':
    main()
