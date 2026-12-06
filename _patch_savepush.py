# -*- coding: utf-8 -*-
"""suzuki 保存問題（2026-08-18）: Colab クロス構成（rclone マウント）で outputs/approved を Drive へ明示 push。

rclone マウントの vfs writeback 頼みだと、共有 client_id のレート制限等で Drive に上がらない
（copy2 はローカルキャッシュに成功＝bot は「保存成功」と出るが Drive に出ない）。
→ 当日 outputs + approved を 60 秒ごとに rclone copy（明示リトライ）＋ bot 終了時に最終 flush。
IS_COLAB and _rclone_conf（クロス構成）でだけ発火＝通常 Colab / RunPod は一切不変。
push もマウントと同じ --drive-skip-shortcuts を付ける（同じ実フォルダ B に書くため）。

真実のソースは _gen_unified_bridge.py。base ノート・_compat_block.py は触らない。
"""
import ast
import io

P = '_gen_unified_bridge.py'
s = io.open(P, encoding='utf-8').read()

INSERT_BEFORE = ('# ====================================================================\n'
                 '# ノート組み立て + 検証')
assert s.count(INSERT_BEFORE) == 1, f'挿入位置アンカーが {s.count(INSERT_BEFORE)} 件'

# ── 2a: cell2 マウント成功分岐に outputs push デーモン + globals ──
DAEMON = (
    "c2 = repl_once(c2,\n"
    "    \"        globals()['_rclone_mount_proc'] = _mproc\\n\",\n"
    "    \"        globals()['_rclone_mount_proc'] = _mproc\\n\"\n"
    "    \"        globals()['_rclone_push_remote'] = _rc_remote\\n\"\n"
    "    \"        # [2026-08-18] outputs/approved 明示 push デーモン（vfs writeback 詰まり対策・当日+approved のみ）\\n\"\n"
    "    \"        def _outputs_autopush(_rem=_rc_remote):\\n\"\n"
    "    \"            import time as _t, subprocess as _sp, datetime as _dt, os as _o\\n\"\n"
    "    \"            _base = f'/content/drive/MyDrive/{PROJECT_DIR}/outputs'\\n\"\n"
    "    \"            while True:\\n\"\n"
    "    \"                try:\\n\"\n"
    "    \"                    if _o.path.ismount('/content/drive/MyDrive'):\\n\"\n"
    "    \"                        _td = _dt.datetime.now().strftime('%Y-%m-%d')\\n\"\n"
    "    \"                        for _sub in (_td, 'approved'):\\n\"\n"
    "    \"                            _src = f'{_base}/{_sub}'\\n\"\n"
    "    \"                            if _o.path.isdir(_src):\\n\"\n"
    "    \"                                _sp.run(['rclone','copy',_src,f'{_rem}:{PROJECT_DIR}/outputs/{_sub}',\\n\"\n"
    "    \"                                         '--update','--drive-skip-shortcuts','--transfers','2',\\n\"\n"
    "    \"                                         '--retries','5','--low-level-retries','20','--exclude','*.tmp'],\\n\"\n"
    "    \"                                        capture_output=True)\\n\"\n"
    "    \"                except Exception:\\n\"\n"
    "    \"                    pass\\n\"\n"
    "    \"                _t.sleep(60)\\n\"\n"
    "    \"        if not globals().get('_outputs_autopush_started'):\\n\"\n"
    "    \"            import threading as _thr_op\\n\"\n"
    "    \"            _thr_op.Thread(target=_outputs_autopush, daemon=True).start()\\n\"\n"
    "    \"            globals()['_outputs_autopush_started'] = True\\n\"\n"
    "    \"            print('   \\u2601\\ufe0f  outputs push \\u30c7\\u30fc\\u30e2\\u30f3\\u8d77\\u52d5\\uff0860\\u79d2\\u9593\\u9694\\u3067 Drive \\u3078\\u660e\\u793a push\\uff09')\\n\")\n\n"
)

# ── 2b: cell8 bot finally に最終 flush ──
FLUSH = (
    "c8 = repl_once(c8,\n"
    "    \"    if _session_saver_task:\\n        _session_saver_task.cancel()\\n\",\n"
    "    \"    try:\\n\"\n"
    "    \"        _op_rem = globals().get('_rclone_push_remote')\\n\"\n"
    "    \"        if _op_rem and IS_COLAB and __import__('os').path.ismount('/content/drive/MyDrive'):\\n\"\n"
    "    \"            import subprocess as _sp2, datetime as _dt2\\n\"\n"
    "    \"            _td2 = _dt2.datetime.now().strftime('%Y-%m-%d')\\n\"\n"
    "    \"            for _sub2 in (_td2, 'approved'):\\n\"\n"
    "    \"                _sp2.run(['rclone','copy',f'/content/drive/MyDrive/{PROJECT_DIR}/outputs/{_sub2}',\\n\"\n"
    "    \"                          f'{_op_rem}:{PROJECT_DIR}/outputs/{_sub2}','--update','--drive-skip-shortcuts',\\n\"\n"
    "    \"                          '--transfers','2','--retries','8','--low-level-retries','20'],\\n\"\n"
    "    \"                         capture_output=True, timeout=180)\\n\"\n"
    "    \"            print('final flush: outputs/approved \\u3092 Drive \\u3078 push \\u3057\\u307e\\u3057\\u305f')\\n\"\n"
    "    \"    except Exception as _fe:\\n\"\n"
    "    \"        print('final flush \\u5931\\u6557:', _fe)\\n\"\n"
    "    \"    if _session_saver_task:\\n        _session_saver_task.cancel()\\n\")\n\n"
)

s = s.replace(INSERT_BEFORE, DAEMON + FLUSH + INSERT_BEFORE, 1)
ast.parse(s)  # generator 自体の構文確認
io.open(P, 'w', encoding='utf-8').write(s)
print('OK: _gen_unified_bridge.py に 2a(daemon)+2b(flush) の repl_once を追加')
