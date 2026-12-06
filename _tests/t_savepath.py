# -*- coding: utf-8 -*-
"""保存パイプラインの堅牢化（2026-08-22）を、移植先（h3_server/krea2_review.py）で検証する。

■ もとの事故
  bot が「✅ N 枚保存しました」と言うのに Drive に無い、が実際に起きた。
  `approved/2026-08-20/krea2/` は manifest.jsonl に記録があるのに画像の連番が飛んでいた。
  原因は 2 つ:
    1. rclone mount 失敗 → drive.mount へサイレント切替。os.path.ismount(...) が False になり
       autopush / final flush のガードが両方とも永久に空振りした。
    2. `_save_approved` に検証が皆無。copy2 は FUSE のローカルキャッシュに書けた時点で成功を返す。

■ 移植後
  原因 2（保存の検証）は `h3_server/krea2_review.py` に移植されている（docstring にも明記）:
      空き容量チェック → `.part-{pid}-{乱数}` へ copy2 → **サイズ検証** → os.replace → manifest 追記
  原因 1（rclone による Drive push）は **移植しない**方針（krea2_review.py の docstring に明記、
  実際に h3_server/krea2_*.py に rclone / _outputs_autopush / _drive_mount_mode が 0 件）。
  → (6)(7)(8) は検査を消さず SKIP にして理由を出す。

検証項目（もとのプラン準拠。移植先の実装形に読み替え）:
  (1) _save_approved が .part → サイズ検証 → os.replace の順である
  (2) 検証失敗時に例外を投げる（呼び出し元が fail として数えられる）
  (3) manifest 追記が検証成功後にある
  (4) _pending_images 欠落時に errors が積まれる
  (5) 保存の会計が網羅的（選択/合格の全件が ok か fail のどちらかに必ず計上される＝_miss の後継）
  (6) autopush が ismount ではなく _drive_mount_mode で判定する   → SKIP（Drive push 非移植）
  (7) 3 箇所の subprocess.run が returncode を検査する             → SKIP（同上）
  (8) final flush が失敗時に成功表示しない                         → SKIP（同上）
"""
import ast
import json
import os
import re
import shutil
import sys
import tempfile
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _h3src import REVIEW_SRC, CORE_SRC, CHAT_SRC, STATE_SRC, H3  # noqa: E402

FAILS = []
SKIPS = []


def ck(name, cond, extra=''):
    print(('  OK   ' if cond else '  FAIL ') + name + (('   ' + str(extra)[:300]) if (extra and not cond) else ''))
    if not cond:
        FAILS.append(name)


def skip(name, why=''):
    print('  SKIP ' + name + (('   ' + why) if why else ''))
    SKIPS.append(name)


def _grab(src, name):
    """top-level の (Async)FunctionDef の source segment を返す。"""
    tree = ast.parse(src)
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name:
            return ast.get_source_segment(src, n)
    return ''


def load_review(output_dir):
    """krea2_review.py を、krea2_core を読まずに（＝ComfyUI 環境なしで）exec する。

    実体は `from . import krea2_core as K` で K.output_dir しか使わないので、そこだけスタブにする。
    それ以外は 1 バイトも変えない（検査対象の関数は本物）。
    """
    src = REVIEW_SRC.replace('from . import krea2_core as K', 'K = _K_STUB')
    assert 'K = _K_STUB' in src, 'krea2_core の import 行が見つからない（構造が変わった）'
    g = {'_K_STUB': types.SimpleNamespace(output_dir=output_dir), '__name__': 'krea2_review_test'}
    exec(compile(src, os.path.join(H3, 'krea2_review.py'), 'exec'), g)
    return g


SAVE = _grab(REVIEW_SRC, '_save_approved')
BULK = _grab(REVIEW_SRC, '_bulk_save')
FIN = _grab(REVIEW_SRC, 'finalize_review')

print('=' * 74)
print('t_savepath  — 保存パイプラインの堅牢化（保存できた確証・無言 fail の解消）')
print('  対象: h3_server/krea2_review.py')
print('=' * 74)

# ═══════════════════════════════════════════════════════════════════════
# (1) .part → サイズ検証 → os.replace
# ═══════════════════════════════════════════════════════════════════════
print('\n[(1) _save_approved が .part → サイズ検証 → os.replace]')
ck('(1) _save_approved を抽出できる', bool(SAVE))
_p_part = SAVE.find('.part')
# 「サイズ検証」は **コピー先（tmp）** を読み直す位置。src 側の事前 getsize ではない。
_p_size = SAVE.find('os.path.getsize(tmp)')
_p_cmp = SAVE.find('!= src_size')
_p_repl = SAVE.find('os.replace')
ck('(1) .part 経由でコピーしている', _p_part > 0, 'no .part')
ck('(1) コピー結果のサイズを読み直している', _p_size > 0, 'no os.path.getsize(tmp)')
ck('(1) 読み直した値を元サイズと突き合わせている', _p_cmp > _p_size > 0, f'size={_p_size} cmp={_p_cmp}')
ck('(1) os.replace で確定している', _p_repl > 0, 'no os.replace')
ck('(1) 順序が .part → サイズ検証 → os.replace',
   0 < _p_part < _p_size < _p_cmp < _p_repl,
   f'part={_p_part} size={_p_size} cmp={_p_cmp} replace={_p_repl}')

# ═══════════════════════════════════════════════════════════════════════
# (2) 検証失敗時に例外を投げる
# ═══════════════════════════════════════════════════════════════════════
print('\n[(2) 検証失敗時に例外を投げる]')
ck('(2) サイズ不一致で raise する', bool(re.search(r'raise\s+(OSError|IOError|RuntimeError)', SAVE)),
   'no raise in _save_approved')

# ═══════════════════════════════════════════════════════════════════════
# (3) manifest 追記は検証成功後
# ═══════════════════════════════════════════════════════════════════════
print('\n[(3) manifest 追記は検証成功後]')
_p_manifest = SAVE.find('manifest.jsonl')
ck('(3) manifest 追記が os.replace より後', 0 < _p_repl < _p_manifest,
   f'replace={_p_repl} manifest={_p_manifest}')

# ── (1)(2)(3) を実際に走らせて確かめる（静的一致だけで満足しない）──
print('\n[(1)(2)(3) 実行して確かめる]')
_tmp = tempfile.mkdtemp(prefix='t_savepath_')
try:
    R = load_review(_tmp)
    _src = os.path.join(_tmp, 'src.png')
    with open(_src, 'wb') as f:
        f.write(b'\x89PNG' + b'x' * 4096)

    # 正常系: 保存できて、サイズが一致して、manifest に 1 行入る
    _dst = R['_save_approved'](_src, 'sid001', 'krea2', None, {'seed': 7, 'variant': 'krea2'}, 'test')
    ck('(1) 実行: 保存先が実在しサイズが一致する',
       os.path.exists(_dst) and os.path.getsize(_dst) == os.path.getsize(_src), _dst)
    ck('(1) 実行: .part が残らない',
       not [p for p in os.listdir(os.path.dirname(_dst)) if '.part-' in p],
       os.listdir(os.path.dirname(_dst)))
    _mf = os.path.join(os.path.dirname(_dst), 'manifest.jsonl')
    _recs = [json.loads(x) for x in open(_mf, encoding='utf-8').read().splitlines() if x.strip()]
    ck('(3) 実行: manifest.jsonl に 1 行記録される', len(_recs) == 1, _recs)
    ck('(3) 実行: manifest に meta が丸ごと載る（個別キー列挙ではない）',
       bool(_recs) and _recs[0].get('seed') == 7 and _recs[0].get('sid') == 'sid001', _recs[:1])

    # 異常系: copy2 が「サイズの違うファイル」を作ったら raise し、dst も manifest も作らない
    class _ShutilProxy:
        """copy2 だけ差し替える（disk_usage などは本物）。"""

        def copy2(self, s, d):
            with open(d, 'wb') as f:
                f.write(b'truncated')   # 元より小さい＝FUSE で途中まで書けた状態の再現
            return d

        def __getattr__(self, k):
            return getattr(shutil, k)

    _real_shutil = R['shutil']
    R['shutil'] = _ShutilProxy()
    _raised = None
    try:
        R['_save_approved'](_src, 'sid002', 'krea2', 'badalbum', {'seed': 8}, 'test')
    except Exception as e:
        _raised = e
    R['shutil'] = _real_shutil
    ck('(2) 実行: サイズ不一致で例外を投げる（成功を返さない）',
       isinstance(_raised, OSError), f'raised={_raised!r}')
    _baddir = os.path.join(_tmp, 'approved', 'badalbum')
    _left = os.listdir(_baddir) if os.path.isdir(_baddir) else []
    ck('(2) 実行: 失敗時に確定ファイルも .part も残さない',
       all('.part-' not in x for x in _left) and not [x for x in _left if x.endswith('.png')], _left)
    ck('(3) 実行: 失敗時は manifest に書かない（台帳にあるのに画像が無い、を作らない）',
       'manifest.jsonl' not in _left, _left)

    # ═══════════════════════════════════════════════════════════════════
    # (4) _pending_images 欠落時に errors を積む
    # ═══════════════════════════════════════════════════════════════════
    print('\n[(4) _pending_images 欠落時に errors を積む]')
    _m = re.search(r'if not info:\s*\n(?:\s+.+\n){1,6}', BULK)
    _blk = _m.group(0) if _m else ''
    ck('(4) _bulk_save の info 欠落時に errors を積む（静的）',
       bool(re.search(r"errors'?\]?\s*\.append", _blk)), _blk.strip()[:120])
    ck('(4) _bulk_save の info 欠落時に fail として数える（静的）',
       'fail_count' in _blk, _blk.strip()[:120])

    # ═══════════════════════════════════════════════════════════════════
    # (5) 保存の会計が網羅的（_miss の後継）
    # ═══════════════════════════════════════════════════════════════════
    print('\n[(5) 保存の会計が網羅的（選択/合格の全件が ok か fail に必ず計上される）]')
    # 検体 3 件: ①正常 ②登録はあるが実ファイルが消えた ③選択されているが登録が失効
    _ok_src = os.path.join(_tmp, 'ok.png')
    with open(_ok_src, 'wb') as f:
        f.write(b'\x89PNG' + b'y' * 2048)
    _gone_src = os.path.join(_tmp, 'gone.png')
    with open(_gone_src, 'wb') as f:
        f.write(b'\x89PNG')
    sid_ok = R['_register_image'](_ok_src, 0, {'variant': 'krea2'})
    sid_gone = R['_register_image'](_gone_src, 0, {'variant': 'krea2'})
    os.remove(_gone_src)
    R['_get_selection'](0).update({sid_ok, sid_gone, 'sid-expired-xyz'})

    out = R['_bulk_save'](0, 'acct')
    _tot = 3
    ck('(5) ok_count + fail_count が選択枚数と一致する（消えた枚数が出ない）',
       out['ok_count'] + out['fail_count'] == _tot,
       f"ok={out['ok_count']} fail={out['fail_count']} total={_tot}")
    ck('(5) 失敗 2 件それぞれに errors が積まれる（無言で消えない）',
       len(out['errors']) == 2, out['errors'])
    ck('(5) 失効した sid が errors に名指しされる',
       any('sid-expired-xyz' in e for e in out['errors']), out['errors'])
    ck('(5) 実ファイルが消えた sid も errors に名指しされる',
       any(sid_gone in e for e in out['errors']), out['errors'])
    ck('(5) 成功分は saved_by_variant にパスが入る',
       bool(out['saved_by_variant'].get('krea2')), out['saved_by_variant'])

    # finalize_review 側も同じ会計であること
    _f_src = os.path.join(_tmp, 'f_ok.png')
    with open(_f_src, 'wb') as f:
        f.write(b'\x89PNG' + b'z' * 1024)
    sid_f_ok = R['_register_image'](_f_src, 0, {'variant': 'krea2'})
    sid_f_ng = R['_register_image'](os.path.join(_tmp, 'never.png'), 0, {'variant': 'krea2'})
    R['start_review']([sid_f_ok, sid_f_ng], 0)
    R['set_verdict'](sid_f_ok, 'pass', 0)
    R['set_verdict'](sid_f_ng, 'pass', 0)
    fin = R['finalize_review'](0, 'acct2')
    ck('(5) finalize_review の戻り値に errors がある', 'errors' in fin, sorted(fin))
    ck('(5) finalize: saved + len(errors) が合格枚数と一致する',
       fin['saved'] + len(fin['errors']) == 2, fin)
    ck('(5) finalize: 失敗が summary にも出る（成功だけを報告しない）',
       '失敗' in fin.get('summary', ''), fin.get('summary'))

    # 旧実装の `_miss`（表示上の「消えた枚数」）は Discord UI 専用の表現。
    skip('(5) _miss が 4 UI 全てにある',
         'Discord UI（メッセージ本文）専用の表現。h3_server は会計が網羅的になったので '
         '_miss は構造的に 0（上の 4 検査で担保）。アプリは _bulk_save / finalize_review の '
         'dict をそのまま受け取る。')
finally:
    shutil.rmtree(_tmp, ignore_errors=True)

# ═══════════════════════════════════════════════════════════════════════
# (6)(7)(8) Drive（rclone）push — 非移植
# ═══════════════════════════════════════════════════════════════════════
print('\n[(6)(7)(8) Drive（rclone）push]')
_WHY_PUSH = ('Drive push（rclone）はローカル常駐版へ移植しない方針のため。'
             'krea2_review.py の docstring に「Drive への単発 push は移植しない」と明記され、'
             'h3_server/krea2_*.py に rclone 実行 / _outputs_autopush / _drive_mount_mode が '
             '（コメントを除いて）0 件。')


def _strip_comments(src):
    """コメントだけ落とす（文字列は残す＝実際に rclone を起動していたら見逃さない）。

    krea2_core.py には「Drive(rclone FUSE) の symlink」という *説明コメント* があるが、
    これは push ではなくローカル実体化の理由書きなので非移植の判定から外す。
    """
    import io
    import tokenize
    out = []
    for tok in tokenize.generate_tokens(io.StringIO(src).readline):
        if tok.type != tokenize.COMMENT:
            out.append(tok.string)
    return '\n'.join(out)


_KREA2_CODE = '\n'.join(_strip_comments(s) for s in (CORE_SRC, CHAT_SRC, REVIEW_SRC, STATE_SRC))
# 「移植しない方針」が事実であることは静的に確認しておく（方針が崩れたら気付けるように）
ck('(6-8) krea2_* に rclone 実行 / autopush / _drive_mount_mode が無い（非移植の確認）',
   not re.search(r'rclone|_outputs_autopush|_drive_mount_mode', _KREA2_CODE),
   re.findall(r'.{40}(?:rclone|_outputs_autopush|_drive_mount_mode).{40}', _KREA2_CODE)[:3])
ck('(6-8) krea2_* が外部プロセスを起動しない（push デーモンが無いことの裏取り）',
   'subprocess' not in _KREA2_CODE)
ck('(6-8) 非移植であることが krea2_review.py に明記されている',
   'Drive への単発 push は**移植しない**' in REVIEW_SRC)
skip('(6) autopush が _drive_mount_mode で判定する', _WHY_PUSH)
skip('(7) autopush / final flush が subprocess.run の returncode を検査する', _WHY_PUSH)
skip('(8) final flush が失敗時に成功表示しない', _WHY_PUSH)

print('\n' + '=' * 74)
print(f'FAILS = {len(FAILS)}  {FAILS}')
print(f'SKIPS = {len(SKIPS)}')
for _s in SKIPS:
    print(f'   - {_s}')
sys.exit(1 if FAILS else 0)
