# -*- coding: utf-8 -*-
"""Phase 2 追補: `_bulk_delete` の「Drive 削除が失敗しても Discord が消えれば成功」を可視化（2026-08-17 A4-2）。

旧: `if result['drive_ok'] or result['discord_ok']: ok_count += 1`
    → Drive にファイルが残っているのに「削除完了」と報告される（ディスクが減らない原因が見えない）。
新: `drive_fail` を別勘定にして戻り値に載せ、呼び出し側が警告できるようにする。
    ok_count の意味（どちらか成功）は**変えない**（既存の表示・契約を壊さないため）。
"""
import ast
import json

P = 'synbai_discord_bridge.ipynb'
nb = json.load(open(P, encoding='utf-8-sig'))


def cell_join(i):
    return ''.join(nb['cells'][i]['source'])


def repl(i, old, new, tag):
    s = cell_join(i)
    assert s.count(old) == 1, f'[{tag}] cell{i}: {s.count(old)} 件'
    nb['cells'][i]['source'] = s.replace(old, new).splitlines(keepends=True)
    print(f'  OK [{tag}]')


C = 5

repl(C, """        result = await _delete_image_safely(sid, msg_obj)
        if result['drive_ok'] or result['discord_ok']:
            ok_count += 1
            _pending_images.pop(sid, None)
        else:
            fail_count += 1
    _clear_selection(channel_id)
    return {'ok_count': ok_count, 'fail_count': fail_count}""",
     """        result = await _delete_image_safely(sid, msg_obj)
        if result['drive_ok'] or result['discord_ok']:
            ok_count += 1
            # 【2026-08-17 A4-2】Drive 削除が失敗しても Discord が消えれば ok に計上される仕様は
            #   維持する（既存の表示契約を壊さない）が、**Drive に残っている件数は別勘定で返す**。
            #   旧実装はこれを捨てていたため「削除完了」なのに Drive の容量が減らない原因が見えなかった。
            if not result.get('drive_ok'):
                drive_fail += 1
            _pending_images.pop(sid, None)
        else:
            fail_count += 1
    _clear_selection(channel_id)
    return {'ok_count': ok_count, 'fail_count': fail_count, 'drive_fail': drive_fail}""",
     'A4-2 drive_fail 集計')

repl(C, """    sel      = list(_get_selection(channel_id))
    ok_count = fail_count = 0
    for sid in sel:
        msg_obj = None""",
     """    sel      = list(_get_selection(channel_id))
    ok_count = fail_count = drive_fail = 0
    for sid in sel:
        msg_obj = None""",
     'A4-2 初期化')

repl(C, """            _fc = int(result.get('fail_count', 0) or 0)
            if _fc:
                return f'🗑️ {result["ok_count"]} 枚削除 / ⚠️ {_fc} 枚は削除できませんでした（コンソールログ参照）'
            return f'🗑️ {result["ok_count"]} 枚削除完了'""",
     """            _fc = int(result.get('fail_count', 0) or 0)
            _df = int(result.get('drive_fail', 0) or 0)
            _msg = f'🗑️ {result["ok_count"]} 枚削除完了'
            if _fc:
                _msg = f'🗑️ {result["ok_count"]} 枚削除 / ⚠️ {_fc} 枚は削除できませんでした（コンソールログ参照）'
            if _df:
                _msg += f' / ⚠️ うち {_df} 枚は Drive 上にファイルが残っています'
                try:
                    await channel.send(f'⚠️ {_df} 枚は Drive から削除できませんでした（容量が減りません）')
                except Exception:
                    pass
            return _msg""",
     'A4-2 呼び出し側の表示')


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

json.dump(nb, open(P, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('WROTE', P)
