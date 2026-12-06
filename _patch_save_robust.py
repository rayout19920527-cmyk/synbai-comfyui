# -*- coding: utf-8 -*-
"""保存パイプライン堅牢化 — 層2（2026-08-22）: base `synbai_discord_bridge.ipynb`

背景（Drive 実測で確定した実害）:
  bot が「✅ N 枚保存しました」と言うのに Drive に画像が無い、が実際に起きた。
  `approved/2026-08-20/krea2/` は manifest.jsonl に記録があるのに画像が
  image_00002/00007/00008/00009 と連番が飛んでいた＝**台帳に載ったのに実体が届いていない**。
  原因は `_save_approved` が shutil.copy2 の後に一切の検証をしていないこと
  （copy2 は rclone FUSE の**ローカルキャッシュ**に書けた時点で成功を返す）。

同ノート内の checkpoint 実体化（`_ensure_model_local`）は既に
  「空き容量チェック → `.part` へコピー → サイズ検証 → 原子的に確定 → 失敗時 .part 削除」
という正しい作法で書かれている。**保存経路だけがこの作法を欠いていた**ので、それに揃える。

本パッチの内容（層2 のみ。層1/層3 は `_gen_unified_bridge.py` 側＝別担当）:
  E1 cell5  `_save_approved` を原子的＋検証付きに。manifest 追記は検証成功後へ移動。
            クロス構成（`_drive_mount_mode == 'rclone'`）では単発 `rclone copyto` で明示 push し
            returncode を検査（失敗は警告＋`_LAST_SAVE_PUSH_FAIL` に記録。保存自体は成功扱い）。
  E2 cell5  `_finalize_review` の無言 fail を解消（errors 追加・`_miss` 表示・戻り値に errors キー追加）。
  E3 cell5  `_bulk_save` の `if not info:` で errors を積む＋ push 失敗を errors に載せる。
  E4 cell7  `/bulk_save` スラッシュにも `_miss` と errors 表示を展開。

戻り値契約は**キー追加のみ**（`_bulk_save` の {ok_count, fail_count, saved_by_variant, errors, album}、
`_finalize_review` の {ok, saved, summary} は壊さない）。
`_compat_block.py` と `_gen_unified_bridge.py` は触らない。
"""
import ast
import json

P = 'synbai_discord_bridge.ipynb'
nb = json.load(open(P, encoding='utf-8-sig'))


def cell_join(i):
    return ''.join(nb['cells'][i]['source'])


def repl1(i, old, new, tag):
    """cell i の中で old がちょうど 1 件であることを確認してから置換する。"""
    s = cell_join(i)
    n = s.count(old)
    assert n == 1, f'[{tag}] cell{i}: 期待 1 件だが {n} 件: {old[:90]!r}'
    nb['cells'][i]['source'] = s.replace(old, new).splitlines(keepends=True)
    print(f'  OK [{tag}]  (count=1)')


# ══════════════════════════════════════════════════════════════════════
# E1-a: 空き容量の予備枠を定数化（`_save_approved` の直前に置く）
# ══════════════════════════════════════════════════════════════════════
repl1(5,
      "def _save_approved(src_path: str, sid: str, variant: str, album: str = None, meta: dict = None, source: str = '') -> str:",
      """# 【2026-08-22 層2】approved 保存時に残しておく空き容量の予備枠。
#   ここを割り込むと保存せず例外を投げる（＝呼び出し元が fail として数え、UI に出る）。
#   checkpoint 実体化（_ensure_model_local）が数十 GB 単位で予約するのに対し、
#   画像 1 枚は数 MB なので 256 MB あれば十分。
_APPROVED_MIN_FREE_BYTES = 256 * 1024 * 1024


def _save_approved(src_path: str, sid: str, variant: str, album: str = None, meta: dict = None, source: str = '') -> str:""",
      'E1-a 予備枠定数')


# ══════════════════════════════════════════════════════════════════════
# E1-b: `_save_approved` を原子的＋検証付きに（manifest 追記は検証成功後へ）
#   ※ docstring / コメントに `os.replace` `getsize` の字句を書かない。
#     （順序検証は「.part → サイズ検証 → 確定」の**実コード**の並びで担保する）
# ══════════════════════════════════════════════════════════════════════
OLD_SAVE = """    \"\"\"合格画像を approved へ copy。album（出品タイトル）指定時は approved/{album}/、未指定は従来の {date}/{variant}/。\"\"\"
    import shutil
"""
NEW_SAVE = """    \"\"\"合格画像を approved へ copy。album（出品タイトル）指定時は approved/{album}/、未指定は従来の {date}/{variant}/。

    【2026-08-22 層2】原子的保存 + 検証。
      旧実装は copy2 の後に一切の検証が無く、rclone FUSE の**ローカルキャッシュ**に書けた
      時点で「成功」を返していた（＝bot が「保存しました」と言うのに Drive に無い）。
      実際 approved/2026-08-20/krea2/ で台帳（manifest）に記録があるのに画像の連番が飛ぶ、
      という物証が出た。→ checkpoint 実体化（_ensure_model_local）と同じ作法に揃える:
        空き容量チェック → `.part` へコピー → サイズ一致検証 → 原子的に確定 → 台帳追記。
      サイズ不一致は `.part` を消して 1 回リトライ、それでも駄目なら例外を投げる
      （呼び出し元が fail として数え、ユーザーに見える）。
    \"\"\"
    import shutil
"""
repl1(5, OLD_SAVE, NEW_SAVE, 'E1-b docstring')

OLD_COPY = """    stem, suffix = os.path.splitext(os.path.basename(src_path))
    dst = os.path.join(save_dir, f'{stem}__{sid}{suffix}')
    shutil.copy2(src_path, dst)
    # 在庫台帳: 保存先ディレクトリに manifest.jsonl を 1 行追記（メタ喪失防止＝出品ドラフト/売上還流/ダッシュボードの土台）。"""

NEW_COPY = """    stem, suffix = os.path.splitext(os.path.basename(src_path))
    dst = os.path.join(save_dir, f'{stem}__{sid}{suffix}')
    # ── 中間ファイル名はプロセス毎にユニーク（並行実行が互いの `.part` を壊さない）──
    _part_prefix = f'{dst}.part-{os.getpid()}-'
    _src_size = os.path.getsize(src_path)
    try:
        _free = shutil.disk_usage(save_dir).free
    except Exception:
        _free = None
    if _free is not None and (_free - _src_size) < _APPROVED_MIN_FREE_BYTES:
        raise OSError(f'保存先の空き容量が不足しています（空き {_free / 1024 ** 2:.0f} MB / 必要 {_src_size / 1024 ** 2:.0f} MB + 予備）')
    _save_err = None
    for _attempt in (1, 2):
        _tmp = _part_prefix + _secrets.token_hex(4)
        try:
            shutil.copy2(src_path, _tmp)
            _got = os.path.getsize(_tmp)
            if _got != _src_size:
                raise OSError(f'コピー結果のサイズ不一致 {_got} != {_src_size}')
            os.replace(_tmp, dst)   # ここまで来て初めて「保存できた」と言える
            _save_err = None
            break
        except Exception as _ce:
            _save_err = _ce
            try:
                if os.path.exists(_tmp):
                    os.remove(_tmp)   # 孤児の中間ファイルを残さない
            except Exception:
                pass
            if _attempt == 1:
                print(f'  ⚠️  approved 保存リトライ（{os.path.basename(dst)}）: {_ce}')
    if _save_err is not None:
        raise OSError(f'approved 保存に失敗（2 回試行）: {os.path.basename(dst)}: {_save_err}')
    # ── クロス構成（rclone マウント）では copy2 だけで終わらせない ──
    #   vfs writeback 頼みだと Drive に上がらないことがあるため、その 1 ファイルを明示 push して
    #   returncode まで見る。失敗しても**保存自体は成功扱い**（60 秒 push デーモンと終了時 flush が拾う）。
    #   _drive_mount_mode は層1（_gen_unified_bridge.py）が入れる想定なので globals().get で参照する
    #   ＝未定義（base 単体 / 通常 Colab / RunPod）では push しない＝挙動不変。
    globals()['_LAST_SAVE_PUSH_FAIL'] = None
    _push_rem = globals().get('_rclone_push_remote')
    if _push_rem and globals().get('_drive_mount_mode') == 'rclone':
        _mydrive = '/content/drive/MyDrive/'
        try:
            _abs = os.path.abspath(dst)
            if _abs.startswith(_mydrive):
                import subprocess as _sp_save
                _pr = _sp_save.run(['rclone', 'copyto', _abs, f'{_push_rem}:{_abs[len(_mydrive):]}',
                                    '--drive-skip-shortcuts', '--retries', '3', '--low-level-retries', '10'],
                                   capture_output=True, timeout=60)
                if _pr.returncode != 0:
                    _perr = (_pr.stderr or b'').decode('utf-8', 'ignore').strip()[-300:]
                    globals()['_LAST_SAVE_PUSH_FAIL'] = {'file': os.path.basename(dst),
                                                         'rc': _pr.returncode, 'err': _perr}
                    print(f'  ⚠️  Drive への push 失敗（rc={_pr.returncode}）: {os.path.basename(dst)} :: {_perr}')
        except Exception as _pe:
            globals()['_LAST_SAVE_PUSH_FAIL'] = {'file': os.path.basename(dst), 'rc': -1, 'err': str(_pe)[:300]}
            print(f'  ⚠️  Drive への push 例外（{os.path.basename(dst)}）: {_pe}')
    # 在庫台帳: 保存先ディレクトリに manifest.jsonl を 1 行追記（メタ喪失防止＝出品ドラフト/売上還流/ダッシュボードの土台）。
    # 【2026-08-22】追記は**実体の確定後**に行う（旧実装は copy2 直後に書いていたため、
    #   実体が Drive に届いていないのに台帳だけ残る＝今回の物証そのものを生んでいた）。"""
repl1(5, OLD_COPY, NEW_COPY, 'E1-b 原子的保存 + 単発 push')


# ══════════════════════════════════════════════════════════════════════
# E2: `_finalize_review` の無言 fail を解消（errors / _miss / 戻り値キー追加）
# ══════════════════════════════════════════════════════════════════════
repl1(5,
      """    saved_by_variant: dict = {}
    fail_n = 0
    approved_paths = []""",
      """    saved_by_variant: dict = {}
    fail_n = 0
    approved_paths = []
    errors = []   # 【2026-08-22】失敗理由をユーザーに見せる（旧実装は print すら無かった）""",
      'E2-a errors 初期化')

repl1(5,
      """        info = _pending_images.get(sid)
        if not info:
            fail_n += 1
            continue""",
      """        info = _pending_images.get(sid)
        if not info:
            # 【2026-08-22】pending から解決できない sid を無言で fail に数えていた。
            _msg_fin = f'{sid}: pending 情報なし（TTL切れ/セッション跨ぎで実ファイル消失の可能性）'
            errors.append(_msg_fin)
            print(f'  ⚠️  finalize {_msg_fin}')
            fail_n += 1
            continue""",
      'E2-b finalize info 欠落')

repl1(5,
      """            if dst:
                saved_by_variant.setdefault(variant, []).append(dst)
                approved_paths.append(info['path'])
        except Exception as _e_fin:
            print(f'  ⚠️  finalize 失敗（{sid}）: {_e_fin}')
            fail_n += 1""",
      """            if dst:
                saved_by_variant.setdefault(variant, []).append(dst)
                approved_paths.append(info['path'])
                # クロス構成での明示 push が失敗していたら errors に載せる（保存自体は成功）
                _pf_fin = globals().get('_LAST_SAVE_PUSH_FAIL')
                if _pf_fin:
                    errors.append(f"{sid}: Drive への push 失敗（rc={_pf_fin.get('rc')}）")
        except Exception as _e_fin:
            print(f'  ⚠️  finalize 失敗（{sid}）: {_e_fin}')
            errors.append(f'{sid}: {_e_fin}')
            fail_n += 1""",
      'E2-c finalize 例外/push 失敗')

repl1(5,
      """    if fail_n:
        lines.append(f'　• ⚠️ 保存失敗 {fail_n} 枚')""",
      """    if fail_n:
        lines.append(f'　• ⚠️ 保存失敗 {fail_n} 枚')
    # 【2026-08-22】ok にも fail にも入らない「消えた枚数」を可視化する（NL ツールと同じ扱い）
    _miss = max(0, len(pass_ids) - total_saved - fail_n)
    if _miss:
        lines.append(f'　• ⚠️ {_miss} 枚は保存先が確定できませんでした（要確認）')
    for _e_show in errors[:3]:
        lines.append(f'　• ⚠️ {_e_show}')""",
      'E2-d finalize _miss + errors 表示')

repl1(5,
      """    return {'ok': True, 'saved': total_saved, 'summary': summary}""",
      """    return {'ok': True, 'saved': total_saved, 'summary': summary, 'errors': errors}""",
      'E2-e finalize 戻り値に errors（キー追加のみ）')


# ══════════════════════════════════════════════════════════════════════
# E3: `_bulk_save` の無言 fail を解消
# ══════════════════════════════════════════════════════════════════════
repl1(5,
      """        info = _pending_images.get(sid)
        if not info:
            fail_count += 1
            continue""",
      """        info = _pending_images.get(sid)
        if not info:
            # 【2026-08-22】pending から解決できない sid を無言で fail に数えていた
            #   （UI は「コンソールログ参照」と言うのに、そのログすら出ていなかった）。
            _msg_bs = f'{sid}: pending 情報なし（TTL切れ/セッション跨ぎで実ファイル消失の可能性）'
            errors.append(_msg_bs)
            print(f'  ⚠️  _bulk_save {_msg_bs}')
            fail_count += 1
            continue""",
      'E3-a bulk_save info 欠落')

repl1(5,
      """            if dst:
                saved_by_variant.setdefault(variant, []).append(dst)
                ok_paths.append(info['path'])
                ok_count += 1""",
      """            if dst:
                saved_by_variant.setdefault(variant, []).append(dst)
                ok_paths.append(info['path'])
                ok_count += 1
                # クロス構成での明示 push が失敗していたら errors に載せる（保存自体は成功）
                _pf_bs = globals().get('_LAST_SAVE_PUSH_FAIL')
                if _pf_bs:
                    errors.append(f"{sid}: Drive への push 失敗（rc={_pf_bs.get('rc')}）")""",
      'E3-b bulk_save push 失敗')


# ══════════════════════════════════════════════════════════════════════
# E4: `/bulk_save` スラッシュ（cell7）にも _miss / errors を展開
#   ※ generator の repl_once アンカーはこの関数を参照していないことを grep で確認済み。
# ══════════════════════════════════════════════════════════════════════
repl1(7,
      """    result = await _bulk_save(itx.channel_id)
    lines  = [f'✅ {result["ok_count"]}/{len(sel)} 枚保存完了']""",
      """    result = await _bulk_save(itx.channel_id)
    # 【2026-08-22】ok にも fail にも入らない「消えた枚数」を可視化する（NL ツールと同じ扱い）
    _miss = max(0, len(sel) - int(result.get('ok_count', 0)) - int(result.get('fail_count', 0)))
    lines  = [f'✅ {result["ok_count"]}/{len(sel)} 枚保存完了']""",
      'E4-a /bulk_save _miss 算出')

repl1(7,
      """    if result.get('fail_count'):
        lines.append(f'⚠️ {result["fail_count"]} 枚失敗')
    await itx.followup.send('\\n'.join(lines), ephemeral=True)""",
      """    if result.get('fail_count'):
        lines.append(f'⚠️ {result["fail_count"]} 枚失敗')
    if _miss:
        lines.append(f'⚠️ {_miss} 枚は保存先が確定できませんでした（要確認）')
    for _e_bs in (result.get('errors') or [])[:3]:
        lines.append(f'　• {_e_bs}')
    await itx.followup.send('\\n'.join(lines), ephemeral=True)""",
      'E4-b /bulk_save _miss + errors 表示')


# ══════════════════════════════════════════════════════════════════════
# 検証 + 書き込み
# ══════════════════════════════════════════════════════════════════════
def _strip_magics(src):
    out = []
    for line in src.split('\n'):
        st = line.lstrip()
        out.append(line[:len(line) - len(st)] + 'pass' if (st.startswith('!') or st.startswith('%')) else line)
    return '\n'.join(out)


for i, c in enumerate(nb['cells']):
    if c['cell_type'] == 'code':
        try:
            compile(_strip_magics(cell_join(i)), f'<cell{i}>', 'exec', ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
        except SyntaxError as e:
            raise SystemExit(f'compile FAIL cell{i}: {e}')
print('  OK  全 code cell が compile を通った')

json.dump(nb, open(P, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
json.load(open(P, encoding='utf-8'))   # 書き戻した JSON が読めることを確認
print('WROTE', P)
