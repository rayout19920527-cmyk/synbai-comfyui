# -*- coding: utf-8 -*-
"""
_patch_manifest.py

base ノート `synbai_discord_bridge.ipynb`（真実のソース）へ「approved 在庫台帳（manifest.jsonl）」を追加するパッチ。
Phase 0 商用#1（後続の出品ドラフト/売上還流/ダッシュボードの土台）。

現状: `_save_approved` は `shutil.copy2` でコピーするだけで prompt/seed/シチュ/variant 等のメタを一切残さず、
保存した瞬間に「この画像が何だったか」が失われる（メタは揮発 `_pending_images` TTL 24h のみ）。

対応:
  1. `_save_approved(..., meta=None, source='')` に拡張し、保存先ディレクトリへ manifest.jsonl を 1 行 append。
     失敗しても保存自体は止めない（try/except・graceful）。
  2. 呼び出し 2 箇所（`_finalize_review`=swipe / `_bulk_save`=bulk_save）が `meta=info.get('prompt_meta')` と source を渡す。
  3. cell7 の prompt_meta 構築に scene_type を追加（r に既にある）。checkpoint/LoRA は将来 r 拡張時に自動で台帳へ流れる（meta を丸ごと記録するため）。

流儀: 既存 _patch_*.py と同じ。json ロード → アンカー完全一致 str.replace（count assert）→ compile 検証 → 保存 → json 再検証。
戻り値契約（_bulk_save の {ok_count,fail_count,saved_by_variant,errors,album}）・日付フォルダ運用は不変。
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


def main():
    nb = json.load(open(NB, encoding='utf-8'))
    c5 = nb['cells'][5]
    c7 = nb['cells'][7]
    s5 = _cell_src(c5)
    s7 = _cell_src(c7)

    # ── 1. _save_approved: signature + manifest 追記 ──
    s5 = repl_once(
        s5,
        'def _save_approved(src_path: str, sid: str, variant: str, album: str = None) -> str:',
        'def _save_approved(src_path: str, sid: str, variant: str, album: str = None, meta: dict = None, source: str = \'\') -> str:',
        'save_approved signature')

    s5 = repl_once(
        s5,
        "    dst = os.path.join(save_dir, f'{stem}__{sid}{suffix}')\n"
        "    shutil.copy2(src_path, dst)\n"
        "    return dst",
        "    dst = os.path.join(save_dir, f'{stem}__{sid}{suffix}')\n"
        "    shutil.copy2(src_path, dst)\n"
        "    # 在庫台帳: 保存先ディレクトリに manifest.jsonl を 1 行追記（メタ喪失防止＝出品ドラフト/売上還流/ダッシュボードの土台）。\n"
        "    # 失敗しても保存は止めない（graceful）。meta は prompt_meta を丸ごと記録＝将来 checkpoint/LoRA を meta に足せば自動で台帳へ流れる。\n"
        "    try:\n"
        "        _rec = dict(meta or {})\n"
        "        _rec.update({'sid': sid, 'file': os.path.basename(dst), 'variant': variant,\n"
        "                     'album': album or '', 'source': source,\n"
        "                     'saved_at': _datetime.now().isoformat(timespec='seconds')})\n"
        "        with open(os.path.join(save_dir, 'manifest.jsonl'), 'a', encoding='utf-8') as _mf:\n"
        "            _mf.write(json.dumps(_rec, ensure_ascii=False) + '\\n')\n"
        "    except Exception as _me:\n"
        "        print(f'  \\u26a0\\ufe0f  manifest 追記スキップ: {_me}')\n"
        "    return dst",
        'save_approved manifest write')

    # ── 2a. _finalize_review 呼び出し（swipe）──
    s5 = repl_once(
        s5,
        "            dst = await _asyncio.to_thread(_save_approved, info['path'], sid, variant, _album)\n"
        "            if dst:\n"
        "                saved_by_variant.setdefault(variant, []).append(dst)\n"
        "                approved_paths.append(info['path'])",
        "            dst = await _asyncio.to_thread(_save_approved, info['path'], sid, variant, _album, info.get('prompt_meta'), 'swipe')\n"
        "            if dst:\n"
        "                saved_by_variant.setdefault(variant, []).append(dst)\n"
        "                approved_paths.append(info['path'])",
        'finalize_review save call')

    # ── 2b. _bulk_save 呼び出し（bulk_save）──
    s5 = repl_once(
        s5,
        "            dst = await _asyncio.to_thread(_save_approved, info['path'], sid, variant, _album)\n"
        "            if dst:\n"
        "                saved_by_variant.setdefault(variant, []).append(dst)\n"
        "                ok_paths.append(info['path'])",
        "            dst = await _asyncio.to_thread(_save_approved, info['path'], sid, variant, _album, info.get('prompt_meta'), 'bulk_save')\n"
        "            if dst:\n"
        "                saved_by_variant.setdefault(variant, []).append(dst)\n"
        "                ok_paths.append(info['path'])",
        'bulk_save save call')

    # ── 3. cell7 prompt_meta に scene_type を追加（台帳で構図別集計を可能に）──
    s7 = repl_once(
        s7,
        "        prompt_meta = {\n"
        "            'variant':      r.get('variant', '?'),\n"
        "            'costume_used': r.get('costume_used', ''),\n"
        "            'pose_used':    r.get('pose_used', ''),\n"
        "            'seed':         r.get('seed', 0),\n"
        "            'prompt_id':    r.get('prompt_id', ''),\n"
        "        }",
        "        prompt_meta = {\n"
        "            'variant':      r.get('variant', '?'),\n"
        "            'costume_used': r.get('costume_used', ''),\n"
        "            'pose_used':    r.get('pose_used', ''),\n"
        "            'seed':         r.get('seed', 0),\n"
        "            'prompt_id':    r.get('prompt_id', ''),\n"
        "            'scene_type':   r.get('scene_type', ''),\n"
        "        }",
        'prompt_meta scene_type')

    # ── compile 検証（修正セルのみ）──
    for tag, src in (('cell5', s5), ('cell7', s7)):
        try:
            ast.parse(src)
        except SyntaxError as e:
            print(f'❌ {tag} 構文エラー: {e}')
            sys.exit(1)

    _set_cell(c5, s5)
    _set_cell(c7, s7)

    with open(NB, 'w', encoding='utf-8') as f:
        json.dump(nb, f, ensure_ascii=False, indent=1)
        f.write('\n')

    # ── json 再検証 ──
    json.load(open(NB, encoding='utf-8'))
    print('OK: _patch_manifest.py 適用完了（_save_approved 台帳追記 + 呼出2箇所 + prompt_meta scene_type）')


if __name__ == '__main__':
    main()
