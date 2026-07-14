# -*- coding: utf-8 -*-
"""モザイク機能 完全撤去パッチ（base = synbai_discord_bridge.ipynb）。

2026-07-07: 刑法175条対応は「出品前に外部ツールで手動モザイク」へ方針転換。
Bridge からモザイク検出/マスク/ワーカー/学習/スラッシュ/NL ツールを全撤去し、
approved へは無加工で保存する。QA 検品・スワイプレビュー・自動タイトル・自動学習・
FaceDetailer（ultralytics 共有経路）は温存する。

構造: 全セルをメモリ上で変換 → 全 code cell を ast.parse + compile(PyCF_ALLOW_TOP_LEVEL_AWAIT)
で検証 → 全部通ってから json.dump（all-or-nothing）。アンカー不一致は assert で即死。
"""
import ast
import json
import sys

NB_PATH = 'synbai_discord_bridge.ipynb'


# ──────────────────────────────────────────────────────────────────
# ヘルパー
# ──────────────────────────────────────────────────────────────────
def cell_src(nb, i):
    return ''.join(nb['cells'][i]['source'])


def set_src(nb, i, new_src):
    """行分割ルール（最終行以外は末尾 \\n、最終行は付けない）で source 配列へ。"""
    parts = new_src.split('\n')
    result = []
    for k, line in enumerate(parts):
        result.append(line + '\n' if k < len(parts) - 1 else line)
    nb['cells'][i]['source'] = result


def repl_once(t, old, new, label):
    n = t.count(old)
    if n != 1:
        raise AssertionError(f'[patch] repl_once 期待1件だが {n} 件: {label}\n  対象先頭: {old[:80]!r}')
    return t.replace(old, new, 1)


def del_once(t, block, label):
    return repl_once(t, block, '', label)


def grab(lines, a, b):
    """0-based inclusive の行範囲を、元ソースと byte 一致する部分文字列で返す（末尾 \\n 込み）。"""
    return '\n'.join(lines[a:b + 1]) + '\n'


def ast_delete(src, kill_names, expr_call_names):
    """トップレベルの FunctionDef/AsyncFunctionDef/ClassDef/Assign/AnnAssign を名前で、
    トップレベル Expr の Call を関数名で削除する。デコレータ行も含めて降順 slice 削除。
    見つからなかった kill 名は not_found に返す。"""
    tree = ast.parse(src)
    lines = src.split('\n')
    ranges = []          # (start0, end0) inclusive
    found = set()
    for node in tree.body:
        name = None
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            name = node.name
        elif isinstance(node, ast.Assign):
            for tgt in node.targets:
                if isinstance(tgt, ast.Name):
                    name = tgt.id
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            name = node.target.id
        if name is not None and name in kill_names:
            start = node.lineno
            if getattr(node, 'decorator_list', None):
                start = min(start, min(d.lineno for d in node.decorator_list))
            ranges.append((start - 1, node.end_lineno - 1))
            found.add(name)
            continue
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
            f = node.value.func
            fn = getattr(f, 'id', None) or getattr(f, 'attr', None)
            if fn in expr_call_names:
                ranges.append((node.lineno - 1, node.end_lineno - 1))
                found.add('EXPR:' + fn)
    # 降順 slice 削除
    for a, b in sorted(ranges, key=lambda r: r[0], reverse=True):
        del lines[a:b + 1]
    not_found = (set(kill_names) - found) | ({'EXPR:' + n for n in expr_call_names} - found)
    return '\n'.join(lines), not_found


def collapse_blanks(src):
    """3 連続以上の空行を 2 行に圧縮（文字列リテラルは非空行なので影響なし）。"""
    out = []
    blank = 0
    for line in src.split('\n'):
        if line.strip() == '':
            blank += 1
            if blank <= 2:
                out.append(line)
        else:
            blank = 0
            out.append(line)
    return '\n'.join(out)


report = {'cell_mosaic_before': {}, 'cell_mosaic_after': {}, 'notes': []}


def count_mosaic(s):
    low = s.lower()
    return low.count('mosaic') + s.count('モザイク')


# ──────────────────────────────────────────────────────────────────
nb = json.load(open(NB_PATH, encoding='utf-8'))
assert len(nb['cells']) == 8, f'想定外のセル数: {len(nb["cells"])}'
for i in range(8):
    report['cell_mosaic_before'][i] = count_mosaic(cell_src(nb, i))


# ==================================================================
# cell1: PIPELINE_CONFIG 挿入 → MOSAIC_CONFIG dict 削除 → print 行削除
# ==================================================================
c1 = cell_src(nb, 1)

PIPELINE_INSERT = (
    "# ── 保存/検品パイプライン設定（旧画像後処理設定から共有キーを移設、2026-07-07 整理） ──\n"
    "PIPELINE_CONFIG = {\n"
    '    "approved_subdir":            "approved",   # 検品合格 → 無加工で保存\n'
    '    "rejected_subdir":            "rejected",   # QA 破綻判定 → 退避\n'
    '    "qa_concurrency":             5,            # Claude Vision 検品の並列数\n'
    '    "selection_status_ttl_hours": 24,\n'
    "}\n\n"
    "# === モザイク処理設定（基本固定、変更不要） ===\n"
    "MOSAIC_CONFIG = {"
)
c1 = repl_once(c1, "# === モザイク処理設定（基本固定、変更不要） ===\nMOSAIC_CONFIG = {",
               PIPELINE_INSERT, 'cell1 PIPELINE_CONFIG 挿入')

# MOSAIC_CONFIG dict 全体（開き { から対応する閉じ } まで）を削除
_start = c1.index('MOSAIC_CONFIG = {')
_brace = c1.index('{', _start)
depth = 0
_end = None
for _p in range(_brace, len(c1)):
    ch = c1[_p]
    if ch == '{':
        depth += 1
    elif ch == '}':
        depth -= 1
        if depth == 0:
            _end = _p
            break
assert _end is not None, 'cell1 MOSAIC_CONFIG の閉じ } が見つからない'
# 先頭のコメント行「# === モザイク処理設定 ...」も含めて削除
_comment_head = "# === モザイク処理設定（基本固定、変更不要） ===\n"
_del_from = c1.rindex(_comment_head, 0, _start)
# 削除範囲: コメント頭 .. 閉じ } の直後の改行まで
_del_to = _end + 1
if c1[_del_to:_del_to + 1] == '\n':
    _del_to += 1
c1 = c1[:_del_from] + c1[_del_to:]

# print 行削除
c1 = del_once(
    c1,
    'print(f"🎨 モザイク設定: yolo={[m[1] for m in MOSAIC_CONFIG[\'yolo_models\']]}, device={MOSAIC_CONFIG[\'yolo_device\']}")\n',
    'cell1 モザイク print 行')

assert 'MOSAIC_CONFIG' not in c1, 'cell1 に MOSAIC_CONFIG が残存'
assert 'PIPELINE_CONFIG' in c1, 'cell1 に PIPELINE_CONFIG が無い'
set_src(nb, 1, c1)


# ==================================================================
# cell2: sam2 install ブロック削除（ultralytics copytree は不変）
# ==================================================================
c2 = cell_src(nb, 2)
SAM2_BLOCK = (
    "# SAM2 (Meta Segment Anything Model 2)\n"
    "# GitHub/PyPI が詰まることがあるため、長時間止めずに楕円フォールバックへ進む。\n"
    "print('  [extra] sam2 (SAM2 mosaic)...', end=' ', flush=True)\n"
    "try:\n"
    "    res = subprocess.run(\n"
    "        ['uv', 'pip', 'install', '--system', '-q', 'sam2'],\n"
    "        capture_output=True, text=True, timeout=180\n"
    "    )\n"
    "    if res.returncode != 0:\n"
    "        # PyPI パッケージ失敗時は GitHub から直接\n"
    "        res = subprocess.run(\n"
    "            ['uv', 'pip', 'install', '--system', '-q',\n"
    "             'git+https://github.com/facebookresearch/sam2.git'],\n"
    "            capture_output=True, text=True, timeout=240\n"
    "        )\n"
    "    print('✅' if res.returncode == 0 else '⚠️ SAM2 インストール失敗(楕円フォールバック)')\n"
    "except subprocess.TimeoutExpired:\n"
    "    print('⚠️ SAM2 インストールタイムアウト(楕円フォールバック)')\n\n"
)
c2 = del_once(c2, SAM2_BLOCK, 'cell2 sam2 install ブロック')
# ultralytics copytree 不変チェック
assert "_ultra_drive = f'{models_drive}/ultralytics'" in c2, 'cell2 ultralytics copytree が消えた（禁止）'
set_src(nb, 2, c2)


# ==================================================================
# cell5: 本丸（Phase A: AST 駆動 / Phase B: 文字列）
# ==================================================================
c5_orig = cell_src(nb, 5)
lines5 = c5_orig.split('\n')

# ---- Phase B ブロックを AST 削除前に捕捉（byte 一致部分文字列） ----
B_DEL = {  # 完全削除するブロック（元行範囲 0-based inclusive）
    'NL_set_test':   grab(lines5, 3047, 3072),
    'NL_bulk':       grab(lines5, 3104, 3116),
    'HDL_set':       grab(lines5, 3816, 3820),
    'HDL_test':      grab(lines5, 3821, 3849),
    'HDL_bulk':      grab(lines5, 3892, 3906),
    'CHAT_section':  grab(lines5, 3429, 3434),
    'CHAT_bulklines':grab(lines5, 3616, 3618),
    'SESS_save':     grab(lines5, 246, 246),
    'SESS_load':     grab(lines5, 316, 325),
    'FIN_warn_init': grab(lines5, 2541, 2541),
    'FIN_nm_block':  grab(lines5, 2570, 2574),
    'YOLO_header':   grab(lines5, 1616, 1618),
    'HDL_bulk_disp': grab(lines5, 3920, 3925),
}
B_REPL = {}  # (old_block, new_block, label)
B_REPL['CHAT_exception'] = (
    grab(lines5, 3411, 3411),
    "    '- 例外: set_lora_strength / reset_lora / get_queue_count / cancel_queue / ask_clarification / set_checkpoint / set_tuning / 画像選択系ツール はこの制限の対象外。\\n'\n",
    'cell5 CHAT 例外リスト',
)
B_REPL['CHAT_bulksave_line'] = (
    grab(lines5, 3619, 3619),
    "    '- 「選択した画像を保存して」「保存」「振り分け」→ bulk_save を呼ぶ（approved/{date}/{variant}/ へ保存）\\n'\n",
    'cell5 CHAT bulk_save 行',
)
B_REPL['CHAT_selected_path'] = (
    grab(lines5, 3620, 3620),
    "    '  完了通知に full path（OUTPUT_BASE/approved/{date}/）を含めて「ここに振り分けたよ」と伝える\\n'\n",
    'cell5 CHAT selected→approved',
)
B_REPL['CHAT_example'] = (
    grab(lines5, 3624, 3624),
    "    '  （例: 「3 枚選択中。保存する？削除する？」）。押し付けない・選択肢列挙しない\\n'\n",
    'cell5 CHAT 例文',
)
B_REPL['FIN_docstring'] = (
    grab(lines5, 2528, 2528),
    '    """レビュー完了 → 合格画像を approved/{date}/{variant}/ へ保存。"""\n',
    'cell5 _finalize_review docstring',
)
B_REPL['FIN_summary'] = (
    grab(lines5, 2567, 2567),
    "    lines = [f'✅ レビュー完了：合格 {total_saved} 枚を保存しました']\n",
    'cell5 _finalize_review summary',
)
B_REPL['FIN_return'] = (
    grab(lines5, 2596, 2596),
    "    return {'ok': True, 'saved': total_saved, 'summary': summary}\n",
    'cell5 _finalize_review return',
)
B_REPL['FIN_call'] = (
    grab(lines5, 2551, 2557),
    ("        try:\n"
     "            dst = await _asyncio.to_thread(_save_approved, info['path'], sid, variant, _album)\n"
     "            if dst:\n"
     "                saved_by_variant.setdefault(variant, []).append(dst)\n"
     "                approved_paths.append(info['path'])\n"),
    'cell5 _finalize_review call',
)
B_REPL['QA_header'] = (
    grab(lines5, 2139, 2139),
    '# 自動検品（Claude Vision）+ レビュー確定（approved 保存）\n',
    'cell5 QA セクションヘッダ',
)
B_REPL['TITLE_prompt'] = (
    grab(lines5, 2423, 2423),
    "    'あなたはアダルトグラビア商品の出品タイトルを付けるコピーライターです。'\n",
    'cell5 出品タイトル prompt',
)
B_REPL['HDL_bulksave_summary'] = (
    grab(lines5, 3912, 3912),
    "            lines  = [f'✅ {result[\"ok_count\"]}/{len(sel)} 枚を保存しました']\n",
    'cell5 bulk_save handler summary',
)
B_REPL['HEAVY_TOOLS'] = (
    "        _HEAVY_TOOLS = {'generate_yahuoku', 'bulk_mosaic'}\n",
    "        _HEAVY_TOOLS = {'generate_yahuoku'}\n",
    'cell5 _HEAVY_TOOLS',
)
B_REPL['status_bulk_line'] = (
    "        lines.append('一括処理: /bulk_mosaic /bulk_save /bulk_delete')\n",
    "        lines.append('一括処理: /bulk_save /bulk_delete')\n",
    'cell5 ステータス一括処理行',
)
B_REPL['help_mosaic_line'] = (
    "        _lines.append('選択・モザイク・保存は各画像の保存先ディレクトリから行ってください。')\n",
    "        _lines.append('選択・保存は各画像の保存先ディレクトリから行ってください。')\n",
    'cell5 ヘルプ行',
)
B_REPL['NL_bulksave_desc'] = (
    "            'description': '選択中の画像にモザイクを自動適用して approved/ フォルダへ一括保存する（スワイプ合格と同じ規約）。',\n",
    "            'description': '選択中の画像を approved/ フォルダへ一括保存する（スワイプ合格と同じ規約）。',\n",
    'cell5 NL bulk_save description',
)
B_REPL['print_bulk_line'] = (
    "print('               bulk_mosaic / bulk_save / bulk_delete')\n",
    "print('               bulk_save / bulk_delete')\n",
    'cell5 print 一括処理行',
)
# _bulk_save 全体を置換（0-based: def=2740 .. return=2773）
B_REPL['bulk_save_func'] = (
    grab(lines5, 2740, 2773),
    (
        "async def _bulk_save(channel_id: int) -> dict:\n"
        "    \"\"\"選択中の画像を無加工で approved/{タイトル or date/variant}/ へ保存する。\n"
        "    スワイプレビュー合格（_finalize_review）と同一規約。\n"
        "    \"\"\"\n"
        "    sel      = list(_get_selection(channel_id))\n"
        "    ok_count = fail_count = 0\n"
        "    ok_paths = []\n"
        "    saved_by_variant: dict = {}\n"
        "    errors = []\n"
        "    _album = await _asyncio.to_thread(_generate_listing_title,\n"
        "                                      [(_pending_images.get(_s) or {}).get('path') for _s in sel], channel_id)\n"
        "    for sid in sel:\n"
        "        info = _pending_images.get(sid)\n"
        "        if not info:\n"
        "            fail_count += 1\n"
        "            continue\n"
        "        variant = str(info.get('prompt_meta', {}).get('variant', 'unknown'))\n"
        "        try:\n"
        "            dst = await _asyncio.to_thread(_save_approved, info['path'], sid, variant, _album)\n"
        "            if dst:\n"
        "                saved_by_variant.setdefault(variant, []).append(dst)\n"
        "                ok_paths.append(info['path'])\n"
        "                ok_count += 1\n"
        "        except Exception as e:\n"
        "            print(f'  ⚠️  _bulk_save {sid}: {e}')\n"
        "            errors.append(f'{sid}: {e}')\n"
        "            fail_count += 1\n"
        "    # ── 自動学習: 保存成功画像を Vision で分析 ──\n"
        "    if globals().get('ENABLE_AUTO_LEARN', False) and ok_paths:\n"
        "        _create_sub_agent('auto_learn', _auto_learn_batch(ok_paths, 'bulk_save', channel_id), channel_id)\n"
        "    return {'ok_count': ok_count, 'fail_count': fail_count, 'saved_by_variant': saved_by_variant, 'errors': errors, 'album': _album}\n"
    ),
    'cell5 _bulk_save 全体置換',
)

# ---- Phase A: AST 削除 ----
KILL_FUNCS_C5 = {
    '_set_mosaic_tuning', '_get_effective_mosaic', '_load_mosaic_model_profile',
    '_apply_mosaic_model_profile', '_mosaic_cfg_for_scene', '_get_sam2_predictor',
    '_sam2_set_for_batch', '_sam2_mask_in_bbox', '_yolo_get_models', '_yolo_detect_genitals',
    '_grabcut_mask_in_bbox', '_ellipse_mask_in_bbox', '_rect_mask_in_bbox',
    '_penis_mask_in_bbox', '_skin_ratio_in_bbox', '_mask_in_bbox', '_apply_gaussian_blur',
    '_build_mosaic_image', '_build_preview_image', '_build_mosaic_image_preview',
    '_save_selected', '_ensure_mosaic_worker', '_ensure_mosaic_trainer',
    '_mosaic_training_command', '_check_mosaic_models', '_run_external_mosaic_worker',
    '_training_bucket_for_mosaic', '_stash_mosaic_training_case', '_mosaic_and_approve',
    '_bulk_mosaic',
    # assigns / annassigns
    '_mosaic_tuning_by_channel', '_MOSAIC_TUNE_RANGE', '_mosaic_model_profile_cache',
    '_yolo_model_cache', '_sam2_predictor_cache', '_sam2_image_hash',
    '_MOSAIC_WORKER_CODE', '_MOSAIC_TRAINER_CODE_B64',
}
c5, nf5 = ast_delete(c5_orig, KILL_FUNCS_C5, {'_check_mosaic_models'})
report['notes'].append(f'cell5 AST 未検出（想定リストに無かった/存在せず）: {sorted(nf5)}')

# ---- Phase B: 文字列置換 → 削除の順（_bulk_save 全体置換を先に行い重複を解消） ----
for key, (old, new, label) in B_REPL.items():
    c5 = repl_once(c5, old, new, label)
for key, block in B_DEL.items():
    c5 = del_once(c5, block, f'cell5 {key}')

# MOSAIC_CONFIG → PIPELINE_CONFIG（残 6 サイト）
_before_mc = c5.count('MOSAIC_CONFIG')
c5 = c5.replace('MOSAIC_CONFIG', 'PIPELINE_CONFIG')
report['notes'].append(f'cell5 MOSAIC_CONFIG→PIPELINE_CONFIG 置換数: {_before_mc}')
assert 'MOSAIC_CONFIG' not in c5, 'cell5 に MOSAIC_CONFIG が残存'

c5 = collapse_blanks(c5)

_m5 = count_mosaic(c5)
if _m5:
    # 残っている mosaic 行を報告用に収集
    residual = [ln for ln in c5.split('\n') if ('mosaic' in ln.lower() or 'モザイク' in ln)]
    raise AssertionError(f'cell5 に mosaic/モザイク が {_m5} 件残存:\n' + '\n'.join('   ' + r[:120] for r in residual[:40]))
set_src(nb, 5, c5)


# ==================================================================
# cell7: bot セル
# ==================================================================
c7_orig = cell_src(nb, 7)
lines7 = c7_orig.split('\n')

C7_DEL = {
    'hint_block': grab(lines7, 220, 224),          # ImageActionView 🔍検査ボタン
    'bulksave_nm': grab(lines7, 425, 430),         # cmd_bulk_save _nm/review_count 表示
    'mosaic_tune_comment': grab(lines7, 1151, 1151),  # # ── /mosaic_tune（...）コメント
}
C7_REPL = {}
C7_REPL['toggle_hint'] = (
    grab(lines7, 144, 149),
    ("            hint = (\n"
     "                '\\n\\n💡 選択後はチャットで以下のいずれかをどうぞ:\\n'\n"
     "                '・「保存して」 → approved/ フォルダに保存\\n'\n"
     "                '・「削除して」 → Discord + Drive から削除（二段階確認あり）'\n"
     "            )\n"),
    'cell7 ToggleButton hint',
)
C7_REPL['view_docstring'] = (
    grab(lines7, 211, 213),
    ('    """sid に紐づく選択ボタン View を返す（新規メッセージ送信用）。\n'
     '    永続ハンドラは ToggleButton (DynamicItem) が担うため\n'
     '    この View の children に callback は不要。"""\n'),
    'cell7 ImageActionView docstring',
)
C7_REPL['add_dynamic'] = (
    '    bot.add_dynamic_items(ToggleButton, InspectButton)\n',
    '    bot.add_dynamic_items(ToggleButton)\n',
    'cell7 add_dynamic_items',
)
C7_REPL['on_ready_print'] = (
    "    print('   [⬜選択][🔍検査] ボタンで画像を選んで /bulk_mosaic 等で一括処理できます。')\n",
    "    print('   [⬜選択] ボタンで画像を選んで /bulk_save 等で一括処理できます。')\n",
    'cell7 on_ready print',
)
C7_REPL['bulksave_desc'] = (
    "@tree.command(name='bulk_save', description='選択画像にモザイクを自動適用して approved/ フォルダへ一括保存', guild=_GUILD)\n",
    "@tree.command(name='bulk_save', description='選択画像を approved/ フォルダへ一括保存', guild=_GUILD)\n",
    'cell7 /bulk_save description',
)
C7_REPL['bulksave_summary'] = (
    '    lines  = [f\'✅ {result["ok_count"]}/{len(sel)} 枚保存完了（モザイク自動適用）\']\n',
    '    lines  = [f\'✅ {result["ok_count"]}/{len(sel)} 枚保存完了\']\n',
    'cell7 /bulk_save summary',
)
C7_REPL['bg_comment'] = (
    '    # 重いモザイク処理は background へ（トンネル/ブラウザのタイムアウト回避）。\n',
    '    # 重い finalize 処理は background へ（トンネル/ブラウザのタイムアウト回避）。\n',
    'cell7 background コメント',
)
C7_REPL['swipe_msg'] = (
    "        '（右=合格 / 左=不合格 / 上=スキップ。完了で自動モザイク＋保存します）'\n",
    "        '（右=合格 / 左=不合格 / 上=スキップ。完了で保存します）'\n",
    'cell7 スワイプ案内文',
)
C7_REPL['review_html'] = (
    'レビュー完了！モザイク＋保存を実行中',
    'レビュー完了！保存を実行中',
    'cell7 _REVIEW_HTML 完了メッセージ',
)

KILL_C7 = {
    'InspectButton', 'cmd_bulk_mosaic', 'cmd_mosaic_train_cmd', 'cmd_mosaic_tune',
    '_mosaic_key_autocomplete', 'cmd_mosaic_tune_show', 'cmd_mosaic_tune_reset',
    'cmd_mosaic_test',
}
c7, nf7 = ast_delete(c7_orig, KILL_C7, set())
report['notes'].append(f'cell7 AST 未検出: {sorted(nf7)}')

for key, block in C7_DEL.items():
    c7 = del_once(c7, block, f'cell7 {key}')
for key, (old, new, label) in C7_REPL.items():
    c7 = repl_once(c7, old, new, label)

c7 = collapse_blanks(c7)

_m7 = count_mosaic(c7)
if _m7:
    residual = [ln for ln in c7.split('\n') if ('mosaic' in ln.lower() or 'モザイク' in ln)]
    raise AssertionError(f'cell7 に mosaic/モザイク が {_m7} 件残存:\n' + '\n'.join('   ' + r[:120] for r in residual[:40]))
assert 'InspectButton' not in c7, 'cell7 に InspectButton が残存'
set_src(nb, 7, c7)


# ==================================================================
# cell0: markdown
# ==================================================================
c0 = cell_src(nb, 0)
c0 = repl_once(c0, '## スラッシュコマンド（11 個）', '## スラッシュコマンド（10 個）', 'cell0 スラッシュ数')
c0 = del_once(c0, '| `/bulk_mosaic` | 選択画像にガウスぼかしモザイク → 再投稿 |\n', 'cell0 /bulk_mosaic 行')
c0 = repl_once(c0,
               '| `/bulk_save` | 選択画像にモザイク自動適用 → approved/ フォルダに保存 |',
               '| `/bulk_save` | 選択画像を approved/ フォルダに保存 |',
               'cell0 /bulk_save 行')
MOSAIC_SECTION = (
    "## モザイク機能の使い方\n"
    "\n"
    "1. 生成された画像のすぐ下にある **[⬜ 選択]** ボタンを押して、モザイクをかけたい画像を選択\n"
    "2. チャットで「**モザイクして**」と送信（または `/bulk_mosaic` コマンド）\n"
    "3. ガウスぼかしモザイク（女性器のみ、肛門は対象外）が適用された画像が再投稿される\n"
    "4. モザイク版も Drive `outputs/mosaic/{日付}/` に保存される\n"
    "\n"
    "事前確認したい場合: 画像の **[🔍 検査]** ボタンで YOLO 検出 BBox + GrabCut マスクのプレビューを ephemeral で表示\n"
    "\n"
    "---\n"
    "\n"
)
c0 = del_once(c0, MOSAIC_SECTION, 'cell0 モザイク機能の使い方 節')
_m0 = count_mosaic(c0)
if _m0:
    residual = [ln for ln in c0.split('\n') if ('mosaic' in ln.lower() or 'モザイク' in ln)]
    raise AssertionError(f'cell0 に mosaic/モザイク が {_m0} 件残存:\n' + '\n'.join('   ' + r for r in residual))
set_src(nb, 0, c0)


# ==================================================================
# 検証（全 code cell を ast.parse + compile）
# ==================================================================
for i, c in enumerate(nb['cells']):
    if c['cell_type'] != 'code':
        continue
    s = ''.join(c['source'])
    # IPython マジック行を pass へ読み替え
    stripped = []
    for ln in s.split('\n'):
        t = ln.lstrip()
        indent = ln[:len(ln) - len(t)]
        if t.startswith('!') or t.startswith('%'):
            stripped.append(indent + 'pass  # magic')
        else:
            stripped.append(ln)
    s2 = '\n'.join(stripped)
    try:
        ast.parse(s2)
        compile(s2, f'<cell{i}>', 'exec', flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
    except SyntaxError as e:
        import os as _os
        _dbg = _os.path.join(_os.environ.get('TEMP', '.'), f'_dbg_cell{i}.py')
        open(_dbg, 'w', encoding='utf-8').write(s2)
        _ln = e.lineno or 0
        ctx = '\n'.join(f'{k+1:5}: {r}' for k, r in enumerate(s2.split('\n')) if _ln - 8 <= k + 1 <= _ln + 3)
        raise AssertionError(f'cell{i} 構文エラー: {e}\n dump={_dbg}\n{ctx}')

for i in range(8):
    report['cell_mosaic_after'][i] = count_mosaic(cell_src(nb, i))

# 書き出し（all-or-nothing で最後に）
json.dump(nb, open(NB_PATH, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

# 書き出し後 二重検証
nb2 = json.load(open(NB_PATH, encoding='utf-8'))
for i, c in enumerate(nb2['cells']):
    if c['cell_type'] != 'code':
        continue
    s = ''.join(c['source'])
    stripped = []
    for ln in s.split('\n'):
        t = ln.lstrip()
        indent = ln[:len(ln) - len(t)]
        if t.startswith('!') or t.startswith('%'):
            stripped.append(indent + 'pass  # magic')
        else:
            stripped.append(ln)
    compile('\n'.join(stripped), f'<v{i}>', 'exec', flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)

print('✅ base パッチ適用完了')
print('  mosaic before:', report['cell_mosaic_before'])
print('  mosaic after :', report['cell_mosaic_after'])
for n in report['notes']:
    print('  note:', n)
