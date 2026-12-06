# -*- coding: utf-8 -*-
"""保存パイプライン堅牢化 層1+層3（2026-08-22）— `_gen_unified_bridge.py` のみを編集する。

背景（Drive 実測で確定した実害）:
  daisuke（synbai311 Colab → rayout Drive のクロス保存）で rclone マウントが失敗し
  `drive.mount` にサイレント切替 → **起動アカウント側の Drive に保存され続けていた**。
  このとき二次被害として:
    - `drive.mount('/content/drive')` のマウント点は `/content/drive` であり
      `/content/drive/MyDrive` は**マウント点ではない** → `os.path.ismount('/content/drive/MyDrive')` が False。
    - よって 08-18 に入れた保険（autopush のループ内ガード / bot 終了時 final flush のガード）が
      **両方とも永久に空振り**していた。
    - さらに `_rclone_push_remote` は**マウント成否を判定する前**にセットされるので
      「push 先はある」ように見えていた。

層1（気づけるようにする）:
  - `_drive_mount_mode`（'rclone' / 'fallback' / 'plain'）を globals に記録。**成否判定の後**に設定する。
  - フォールバック時は `_rclone_push_remote` を**消す**（push 先があると誤認させない）＋ログ末尾を保持。
  - `on_ready` で Discord に 1 回だけ警告（cell2 時点では bot 未起動＝通知不可能）。
  - `/status`・`/panel` に保存先の実体と push の連続失敗を表示（保存のたびには出さない）。
  - 生成は止めない。

層3（保険を実際に効かせる）:
  - autopush / final flush の `ismount` ガードを `_drive_mount_mode == 'rclone'` に置換。
  - `subprocess.run` の **returncode と stderr を検査**（`except Exception: pass` をやめる）。
  - 連続失敗 3 回で 1 回だけ通知（10 分のクールダウン付き。通知後はカウンタをリセット）。
  - final flush は**全て成功したときだけ**成功表示する（現在は returncode 未検査で必ず「push しました」）。
  - autopush の対象を「当日 + 前日 + approved」に（日跨ぎの取りこぼし対策）。outputs 全体はなめない。

後方互換: 層1/層3 はいずれも **Colab かつ RCLONE_CONF ありのクロス構成でだけ**発火する。
  `RCLONE_CONF` 未設定の通常 Colab / RunPod は `_drive_mount_mode == 'plain'` になり、
  autopush デーモンはそもそも定義・起動されない（＝従来と同一挙動）。
  base ノート `synbai_discord_bridge.ipynb` と `_compat_block.py` は**触らない**。
"""
import ast
import io
import json

GEN = '_gen_unified_bridge.py'
BASE_NB = 'synbai_discord_bridge.ipynb'

s = io.open(GEN, encoding='utf-8').read()


# ── ヘルパー ────────────────────────────────────────────────────────
def repl1(text, old, new):
    n = text.count(old)
    assert n == 1, f'アンカーが {n} 件（1 件であるべき）: {old[:120]!r}'
    return text.replace(old, new, 1)


def cut(text, a, b):
    """a で始まり b で終わる部分文字列を実ファイルから切り出す（転記ミス防止）。"""
    assert text.count(a) == 1, f'開始マーカーが {text.count(a)} 件: {a[:120]!r}'
    assert text.count(b) == 1, f'終了マーカーが {text.count(b)} 件: {b[:120]!r}'
    i = text.index(a)
    j = text.index(b) + len(b)
    assert j > i, '終了マーカーが開始マーカーより前にある'
    return text[i:j]


def cut_upto(text, a, b):
    """a の先頭から b の直前までを切り出す（b は含まない）。

    `\\u2601` のような 1 段エスケープを手で書き写すと事故るので、
    終了側は「次のブロックの先頭」を目印にして位置だけで切る。
    """
    assert text.count(a) == 1, f'開始マーカーが {text.count(a)} 件: {a[:120]!r}'
    assert text.count(b) == 1, f'終了マーカーが {text.count(b)} 件: {b[:120]!r}'
    i = text.index(a)
    j = text.index(b)
    assert j > i, '終了マーカーが開始マーカーより前にある'
    return text[i:j]


def lit(lines, indent, tail='"'):
    """生成コード行のリスト → ジェネレータ内の文字列リテラル連結形式。

    生の改行を混ぜてジェネレータを壊さないよう、必ず 1 行 1 リテラル（末尾 \\n）で組む。
    """
    out = []
    for k, ln in enumerate(lines):
        esc = ln.replace('\\', '\\\\').replace('"', '\\"')
        end = tail if k == len(lines) - 1 else '"'
        out.append(indent + '"' + esc + '\\n' + end + '\n')
    return ''.join(out)


# base cell7 のアンカーが実在することを先に検証（c8 = Z7 なので同一テキスト） ──
_bnb = json.load(io.open(BASE_NB, encoding='utf-8'))
_c7 = ''.join(_bnb['cells'][7]['source'])


def ck_base(anchor, label):
    n = _c7.count(anchor)
    assert n == 1, f'base cell7 の {label} アンカーが {n} 件: {anchor[:100]!r}'


# ====================================================================
# R1: cell2 — `_drive_mount_mode` の既定を 'plain' で初期化（層1）
# ====================================================================
R1_OLD = ('               "if IS_COLAB:\\n"\n'
          '               "    # === Colab: RCLONE_CONF Secret があれば別アカウント Drive を rclone マウント ===\\n"\n')
R1_NEW = lit([
    "# [2026-08-22] 層1: 保存先 Drive の実体を globals に記録する。",
    "#   'rclone'   = RCLONE_CONF のアカウント（別 Drive）へマウント成功＝本来の保存先",
    "#   'fallback' = rclone 失敗 → drive.mount＝起動アカウント側の Drive に保存される（障害）",
    "#   'plain'    = RCLONE_CONF 未設定の通常構成（Colab の drive.mount / RunPod）",
    "# 注意: os.path.ismount('/content/drive/MyDrive') は drive.mount 時に必ず False",
    "#      （マウント点は /content/drive）＝「マウントできている」の判定に使わない。",
    "globals()['_drive_mount_mode'] = 'plain'",
    "globals().pop('_rclone_push_remote', None)",
    "globals().pop('_drive_mount_error', None)",
], '               ') + R1_OLD
s = repl1(s, R1_OLD, R1_NEW)

# ====================================================================
# R2: cell2 — マウント成否が確定した後にモード/push 先/デーモンを確定（層1+層3）
# ====================================================================
R2_OLD = cut(s,
             '               "        if os.path.ismount(\'/content/drive/MyDrive\'):\\n"\n',
             '               "            print(\'   \\\\u26a0\\\\ufe0f  rclone mount 失敗 \\\\u2192 drive.mount にフォールバック:\', _err)\\n"\n')
R2_NEW = lit([
    "        if os.path.ismount('/content/drive/MyDrive'):",
    "            print(f'   ☁️  rclone mount OK: {_rc_remote}: → /content/drive/MyDrive（保存先 Drive・起動 Colab とは別アカウント）')",
    "            # [2026-08-22] 成否が確定してから push 先とモードを確定する（旧実装は判定前に設定していた）",
    "            globals()['_drive_mount_mode'] = 'rclone'",
    "            globals()['_rclone_push_remote'] = _rc_remote",
    "            if not globals().get('_outputs_autopush_started'):",
    "                import threading as _thr_op",
    "                _thr_op.Thread(target=_outputs_autopush, daemon=True).start()",
    "                globals()['_outputs_autopush_started'] = True",
    "                print('   ☁️  outputs push デーモン起動（60秒間隔で Drive へ明示 push）')",
    "        else:",
    "            try:",
    "                _err = ' | '.join([_l for _l in open(_rc_log, encoding='utf-8').read().strip().splitlines() if _l][-4:])",
    "            except Exception:",
    "                _err = '(ログ取得失敗)'",
    "            # フォールバック時は push 先が無い＝_rclone_push_remote を残さない（誤認防止）",
    "            globals()['_drive_mount_mode'] = 'fallback'",
    "            globals()['_drive_mount_error'] = _err",
    "            globals().pop('_rclone_push_remote', None)",
    "            print('   ⚠️  rclone mount 失敗 → drive.mount にフォールバック:', _err)",
    "            print('   ⚠️  このセッションは【起動アカウント側の Drive】に保存されます（本来の保存先ではありません）')",
    "            print('       対処: Colab Secrets の RCLONE_CONF を rclone config reconnect 後の内容に貼り直して Restart & Run All')",
], '               ')
s = repl1(s, R2_OLD, R2_NEW)

# ====================================================================
# R3: cell2 — autopush デーモンを堅牢化（層3）
#     ・ismount ガード → _drive_mount_mode
#     ・returncode / stderr を検査（except: pass をやめる）
#     ・当日 + 前日 + approved（日跨ぎ対策。outputs 全体はなめない）
#     ・連続失敗 3 回で 1 回だけ通知（10 分クールダウン）
#     ・push 先の確定とスレッド起動は R2（マウント成功分岐）へ移動
# ====================================================================
R3_OLD = cut_upto(s,
                  '    "        globals()[\'_rclone_push_remote\'] = _rc_remote\\n"\n',
                  '\nc8 = repl_once(c8,\n    "    if _session_saver_task:\\n        _session_saver_task.cancel()\\n",\n')
R3_NEW = lit([
    "        # [2026-08-22] outputs/approved 明示 push デーモン（vfs writeback 詰まり対策）。",
    "        # rclone の returncode と stderr を必ず見る（旧実装は except: pass で全握り潰し）。",
    "        def _notify_outputs_push_failure(_streak, _min_interval=600):",
    "            # 連続 3 回失敗で 1 回だけ通知（毎回は出さない）。bot 起動後なら Discord、無理なら print のみ。",
    "            import time as _t2",
    "            if _streak < 3:",
    "                return",
    "            _last = float(globals().get('_outputs_push_last_notify', 0) or 0)",
    "            _now3 = _t2.time()",
    "            if _now3 - _last < _min_interval:",
    "                return",
    "            globals()['_outputs_push_last_notify'] = _now3",
    "            globals()['_outputs_push_fail_streak'] = 0   # 通知したらカウンタをリセット",
    "            _msg = ('⚠️ Drive への outputs push が ' + str(_streak) + ' 回連続で失敗しています。'",
    "                    + '保存した画像が Drive に反映されていない可能性があります。直近のエラー: '",
    "                    + str(globals().get('_outputs_push_last_error', ''))[:300])",
    "            print(_msg)",
    "            _loop_n = globals().get('_bot_loop')",
    "            _fn_n = globals().get('_ops_notify')",
    "            if _loop_n is not None and callable(_fn_n):",
    "                try:",
    "                    import asyncio as _aio2",
    "                    _aio2.run_coroutine_threadsafe(_fn_n(_msg), _loop_n)",
    "                except Exception:",
    "                    pass",
    "        def _outputs_autopush(_rem=_rc_remote):",
    "            import time as _t, subprocess as _sp, datetime as _dt, os as _o",
    "            _base = f'/content/drive/MyDrive/{PROJECT_DIR}/outputs'",
    "            while True:",
    "                try:",
    "                    if globals().get('_drive_mount_mode') == 'rclone':",
    "                        _now = _dt.datetime.now()",
    "                        _yd = (_now - _dt.timedelta(days=1)).strftime('%Y-%m-%d')",
    "                        _bad = []",
    "                        for _sub in (_now.strftime('%Y-%m-%d'), _yd, 'approved'):",
    "                            _src = f'{_base}/{_sub}'",
    "                            if not _o.path.isdir(_src):",
    "                                continue",
    "                            _r = _sp.run(['rclone','copy',_src,f'{_rem}:{PROJECT_DIR}/outputs/{_sub}',",
    "                                     '--update','--drive-skip-shortcuts','--transfers','2',",
    "                                     '--retries','5','--low-level-retries','20','--exclude','*.tmp'],",
    "                                    capture_output=True)",
    "                            if _r.returncode != 0:",
    "                                _bad.append(_sub + ' rc=' + str(_r.returncode) + ' ' + (_r.stderr or b'').decode('utf-8','replace').strip()[-160:])",
    "                        if _bad:",
    "                            _fs = int(globals().get('_outputs_push_fail_streak', 0) or 0) + 1",
    "                            globals()['_outputs_push_fail_streak'] = _fs",
    "                            globals()['_outputs_push_last_error'] = ' | '.join(_bad)[:500]",
    "                            print('⚠️ outputs push 失敗（' + str(_fs) + '回連続）: ' + ' | '.join(_bad)[:400])",
    "                            _notify_outputs_push_failure(_fs)",
    "                        else:",
    "                            globals()['_outputs_push_fail_streak'] = 0",
    "                            globals()['_outputs_push_last_error'] = ''",
    "                except Exception as _pe:",
    "                    _fs = int(globals().get('_outputs_push_fail_streak', 0) or 0) + 1",
    "                    globals()['_outputs_push_fail_streak'] = _fs",
    "                    globals()['_outputs_push_last_error'] = str(_pe)[:300]",
    "                    print('⚠️ outputs push デーモン例外（' + str(_fs) + '回連続）:', str(_pe)[:300])",
    "                    try:",
    "                        _notify_outputs_push_failure(_fs)",
    "                    except Exception:",
    "                        pass",
    "                _t.sleep(60)",
], '    ', tail='")')
s = repl1(s, R3_OLD, R3_NEW)

# ====================================================================
# R4: cell8 — bot 終了時 final flush（層3）
#     ・ismount → _drive_mount_mode / returncode 検査 / 前日も対象 / 嘘の成功表示をやめる
# ====================================================================
R4_OLD = cut_upto(s,
                  '    "        _op_rem = globals().get(\'_rclone_push_remote\')\\n"\n',
                  '    "    if _session_saver_task:\\n        _session_saver_task.cancel()\\n")\n')
R4_NEW = lit([
    "        _op_rem = globals().get('_rclone_push_remote')",
    "        # [2026-08-22] ismount は drive.mount 時に False＝_drive_mount_mode で判定。returncode も必ず見る。",
    "        if _op_rem and IS_COLAB and globals().get('_drive_mount_mode') == 'rclone':",
    "            import subprocess as _sp2, datetime as _dt2, os as _os2",
    "            _now2 = _dt2.datetime.now()",
    "            _bad2 = []",
    "            for _sub2 in (_now2.strftime('%Y-%m-%d'), (_now2 - _dt2.timedelta(days=1)).strftime('%Y-%m-%d'), 'approved'):",
    "                _src2 = f'/content/drive/MyDrive/{PROJECT_DIR}/outputs/{_sub2}'",
    "                if not _os2.path.isdir(_src2):",
    "                    continue",
    "                _r2 = _sp2.run(['rclone','copy',_src2,",
    "                          f'{_op_rem}:{PROJECT_DIR}/outputs/{_sub2}','--update','--drive-skip-shortcuts',",
    "                          '--transfers','2','--retries','8','--low-level-retries','20'],",
    "                         capture_output=True, timeout=180)",
    "                if _r2.returncode != 0:",
    "                    _bad2.append(_sub2 + ' rc=' + str(_r2.returncode))",
    "            if _bad2:",
    "                print('❌ final flush 失敗（Drive に未反映の可能性）: ' + ' | '.join(_bad2)[:600])",
    "            else:",
    "                print('final flush: outputs/approved を Drive へ push しました')",
    "    except Exception as _fe:",
    "        print('final flush 失敗:', _fe)",
], '    ')
s = repl1(s, R4_OLD, R4_NEW)

# ====================================================================
# R5-R8: cell8 への追記（層1 の可視化）— 組み立て直前に repl_once を追加
# ====================================================================
A_LOOP = "    globals()['_heartbeat_stop'] = False\n"
A_READY = ('    # 永続 DynamicItem を登録（bot 再起動後も旧ボタンを処理できる）\n'
           '    bot.add_dynamic_items(ToggleButton)\n')
A_STATUS_HEAD = "    _qtxt = _q if _q >= 0 else '取得不可'\n    _lines = [\n"
A_STATUS_TAIL = "        f'外形監視(heartbeat): {_hb}',\n    ]\n"
A_PANEL = "    _emb.add_field(name='選択中', value=str(_sel_n) + ' 枚', inline=True)\n"
for _a, _l in ((A_LOOP, 'loop'), (A_READY, 'on_ready'), (A_STATUS_HEAD, 'status head'),
               (A_STATUS_TAIL, 'status tail'), (A_PANEL, 'panel')):
    ck_base(_a, _l)


def _rows(text):
    return text.split('\n')[:-1] if text.endswith('\n') else text.split('\n')


def as_lit(text, indent='    '):
    """生成先コードのテキスト → repl_once の第2引数（old）用リテラル連結（末尾はカンマ）。"""
    return lit(_rows(text), indent)[:-1] + ',\n'


def as_lit_close(text, indent='    '):
    """repl_once の第3引数（new）用リテラル連結（末尾で呼び出しを閉じる）。"""
    return lit(_rows(text), indent, tail='")')


READY_NEW = (
    "    # [2026-08-22] 層1: 保存先 Drive のマウント失敗（drive.mount フォールバック）を起動時に 1 回だけ警告。\n"
    "    #   cell2 の時点では bot が未起動で通知できないためここで出す。生成は止めない（気づけるようにするだけ）。\n"
    "    if globals().get('_drive_mount_mode') == 'fallback' and not globals().get('_drive_mount_warned'):\n"
    "        globals()['_drive_mount_warned'] = True\n"
    "        try:\n"
    "            _dm_msg = ('⚠️ **保存先 Drive のマウントに失敗しました**' + chr(10)\n"
    "                       + 'このセッションの生成物・振り分け保存は【起動アカウント側の Drive】に入ります（本来の保存先ではありません）。' + chr(10)\n"
    "                       + '対処: Colab Secrets の RCLONE_CONF を `rclone config reconnect` 後の内容に貼り直して Restart & Run All。' + chr(10)\n"
    "                       + '```' + str(globals().get('_drive_mount_error', ''))[:600] + '```')\n"
    "            _fn_dm = globals().get('_ops_notify')\n"
    "            if callable(_fn_dm):\n"
    "                await _fn_dm(_dm_msg)\n"
    "            else:\n"
    "                for _cid_dm in sorted(DISCORD_CHANNEL_IDS)[:1]:\n"
    "                    _ch_dm = bot.get_channel(_cid_dm)\n"
    "                    if _ch_dm:\n"
    "                        await _ch_dm.send(_dm_msg[:1900])\n"
    "        except Exception as _e_dm:\n"
    "            print(f'⚠️ 保存先マウント警告の送信に失敗: {_e_dm}')\n"
)

STATUS_HEAD_NEW = (
    "    _dmm = globals().get('_drive_mount_mode', 'plain')\n"
    "    if _dmm == 'rclone':\n"
    "        _dst = '🟢 ' + str(globals().get('_rclone_push_remote', '?')) + ': (別アカウント Drive・rclone mount)'\n"
    "    elif _dmm == 'fallback':\n"
    "        _dst = '🔴 起動アカウント側の Drive（rclone mount 失敗でフォールバック中）'\n"
    "    else:\n"
    "        _dst = '🟢 通常マウント（drive.mount / RunPod）'\n"
    "    _pfs = int(globals().get('_outputs_push_fail_streak', 0) or 0)\n"
    "    _push = ('🔴 連続失敗 ' + str(_pfs) + ' 回: ' + str(globals().get('_outputs_push_last_error', ''))[:200]) if _pfs else ('🟢 OK' if _dmm == 'rclone' else '-')\n"
)

PANEL_NEW = (
    "    _dmm2 = _gg('_drive_mount_mode') or 'plain'\n"
    "    _dst2 = ('rclone: ' + str(_gg('_rclone_push_remote') or '?')) if _dmm2 == 'rclone' else ('⚠️ フォールバック中（起動アカウント側の Drive）' if _dmm2 == 'fallback' else '通常マウント')\n"
    "    _emb.add_field(name='保存先Drive', value=_dst2[:1024], inline=False)\n"
)

APPEND = (
    "\n"
    "# ====================================================================\n"
    "# [2026-08-22] 層1: 保存先 Drive の異常を「気づける」ようにする（unified 専用）\n"
    "#   ・on_ready で 1 回だけ Discord 警告（cell2 では bot 未起動＝通知不可能）\n"
    "#   ・/status ・/panel に保存先の実体と push の連続失敗を表示（保存のたびには出さない）\n"
    "#   ・autopush デーモン（cell2 で起動＝bot より前）から通知を投げるための loop 参照を保持\n"
    "# ====================================================================\n"
    "c8 = repl_once(c8,\n"
    + as_lit(A_LOOP)
    + as_lit_close("    globals()['_bot_loop'] = asyncio.get_running_loop()   # push 失敗通知をスレッドから投げるため\n"
                   + A_LOOP)
    + "\n"
    "c8 = repl_once(c8,\n"
    + as_lit(A_READY)
    + as_lit_close(READY_NEW + A_READY)
    + "\n"
    "c8 = repl_once(c8,\n"
    + as_lit(A_STATUS_HEAD)
    + as_lit_close("    _qtxt = _q if _q >= 0 else '取得不可'\n" + STATUS_HEAD_NEW + "    _lines = [\n")
    + "\n"
    "c8 = repl_once(c8,\n"
    + as_lit(A_STATUS_TAIL)
    + as_lit_close("        f'外形監視(heartbeat): {_hb}',\n"
                   "        f'保存先Drive: {_dst}',\n"
                   "        f'outputs push: {_push}',\n"
                   "    ]\n")
    + "\n"
    "c8 = repl_once(c8,\n"
    + as_lit(A_PANEL)
    + as_lit_close(A_PANEL + PANEL_NEW)
)

INSERT_BEFORE = ('# ====================================================================\n'
                 '# ノート組み立て + 検証')
s = repl1(s, INSERT_BEFORE, APPEND + '\n' + INSERT_BEFORE)

# ── 検証 ────────────────────────────────────────────────────────────
ast.parse(s)
io.open(GEN, 'w', encoding='utf-8', newline='').write(s)
print('OK: _gen_unified_bridge.py に層1+層3 を適用（ast.parse 通過）')
