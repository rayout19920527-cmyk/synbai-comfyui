# -*- coding: utf-8 -*-
"""
_patch_supervisor_base.py

base ノート `synbai_discord_bridge.ipynb`（真実のソース）へ「ComfyUI 三層スーパーバイザ（自動再起動）」を追加。
Phase 1 信頼#A。bot は生きているのに ComfyUI だけ死んで生成が失敗し続ける最大の穴を塞ぐ。

追加:
  cell1: `ENABLE_COMFY_WATCHDOG = True`（opt-out フラグ）。
  cell3: ComfyUI 起動を **`_launch_comfy(force_lowvram=False)`** に関数化（既存 pkill→Popen→log pump→port 待ちの冪等シーケンスをそのまま関数に）
         + `_wait_port` を globals 参照化（再起動で comfy_proc が差し替わっても追従）
         + `_pump` に **OOM 検知**（`CUDA out of memory`/`OutOfMemoryError` → `_comfy_oom_flag`）
         + 日跨ぎ対策（起動のたび output_dir 再計算）
         + **`_comfy_watchdog(loop)`**（`_review_watchdog` と同型 daemon thread。死/応答不能/OOM を検知して `_launch_comfy` 再起動・OOM は lowvram 降格・指数バックオフ＋1時間5回上限で諦め・`_ops_notify` 通知）
         + `_start_comfy_watchdog(loop)`（多重起動防止つき起動ヘルパー）。
  cell7: bot.start 直前に `_start_comfy_watchdog(asyncio.get_running_loop())`（ENABLE_COMFY_WATCHDOG 時）
         + finally で `_comfy_watchdog_stop=True`。

**注意（generator 同期が必須）**: base cell3 の launch_args は `_gen_unified_bridge.py` が `--listen 0.0.0.0 + --enable-cors-header` に
書き換える repl を持つ。本パッチで launch を関数化し `] + vram_args` → `] + _va`（8スペース字下げ）に変わるため、
**generator 側の cell3 repl アンカーも別途更新すること**（このパッチ単体では base のみ・unified 再生成前に generator を直す）。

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


CELL3_OLD = '''# ── 既存 ComfyUI プロセスを kill（ポート競合防止） ─────────────────
subprocess.run(['pkill', '-f', r'python.*main\\.py'], check=False)
subprocess.run(['pkill', '-f', r'cloudflared.*--url'], check=False)
time.sleep(1.0)

# ── ComfyUI 起動 ──────────────────────────────────────────────────
launch_args = [
    sys.executable, 'main.py',
    '--dont-print-server',
    '--preview-method', 'auto',
    '--output-directory', output_dir,
    '--listen', '127.0.0.1',
    '--port', str(COMFY_PORT),
] + vram_args

log_f      = open(LOG_PATH, 'w', encoding='utf-8', buffering=1)
comfy_proc = subprocess.Popen(
    launch_args,
    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1,
)

def _pump_comfy():
    for line in comfy_proc.stdout:
        log_f.write(line)
        print(f'[comfy] {line.rstrip()}', flush=True)
    log_f.flush()

threading.Thread(target=_pump_comfy, daemon=True).start()

def _wait_port(port, timeout=600):
    start = time.time()
    while time.time() - start < timeout:
        if comfy_proc.poll() is not None:
            print(f'❌ ComfyUI プロセスが終了しました (exit={comfy_proc.returncode})')
            return False
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            ok = s.connect_ex(('127.0.0.1', port)) == 0
        finally:
            s.close()
        if ok:
            return True
        time.sleep(0.5)
    return False

print('⏳ ComfyUI 起動待ち...')
if not _wait_port(COMFY_PORT):
    print(f'❌ ComfyUI が起動しませんでした。ログ確認: !tail -80 {LOG_PATH}')
else:
    print('✅ ComfyUI 起動完了')'''


CELL3_NEW = '''# ── ComfyUI 起動を関数化（自動再起動＝スーパーバイザから呼べるように・Phase 1 信頼#A・2026-07-14）──
subprocess.run(['pkill', '-f', r'cloudflared.*--url'], check=False)
_comfy_oom_flag = False
_comfy_watchdog_stop = True
_comfy_wd_thread = None

def _wait_port(port, timeout=600):
    start = time.time()
    while time.time() - start < timeout:
        _p = globals().get('comfy_proc')
        if _p is not None and _p.poll() is not None:
            print(f'❌ ComfyUI プロセスが終了しました (exit={_p.returncode})')
            return False
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            ok = s.connect_ex(('127.0.0.1', port)) == 0
        finally:
            s.close()
        if ok:
            return True
        time.sleep(0.5)
    return False

def _launch_comfy(force_lowvram=False):
    """ComfyUI を起動（冪等: 既存 kill → Popen → ログpump → ポート待ち）。watchdog からの再起動でも呼ぶ。
    force_lowvram=True は OOM 再起動用（vram_args を上書き）。"""
    global comfy_proc, output_dir, log_f
    _today = datetime.now().strftime("%Y-%m-%d")
    output_dir = f"{OUTPUT_BASE}/{_today}"   # 日跨ぎ対策: 起動のたび再計算（前日フォルダに書き続けるバグ回避）
    os.makedirs(output_dir, exist_ok=True)
    _va = ['--lowvram'] if force_lowvram else vram_args
    subprocess.run(['pkill', '-f', r'python.*main\\.py'], check=False)
    time.sleep(1.0)
    _args = [
        sys.executable, 'main.py',
        '--dont-print-server',
        '--preview-method', 'auto',
        '--output-directory', output_dir,
        '--listen', '127.0.0.1',
        '--port', str(COMFY_PORT),
    ] + _va
    log_f = open(LOG_PATH, 'a', encoding='utf-8', buffering=1)
    comfy_proc = subprocess.Popen(
        _args,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1,
    )
    _p = comfy_proc
    def _pump():
        for line in _p.stdout:
            try:
                log_f.write(line)
            except Exception:
                pass
            if ('CUDA out of memory' in line) or ('OutOfMemoryError' in line):
                globals()['_comfy_oom_flag'] = True
            print(f'[comfy] {line.rstrip()}', flush=True)
    threading.Thread(target=_pump, daemon=True).start()
    return _wait_port(COMFY_PORT)

def _comfy_watchdog(loop, interval=30, fail_threshold=2, max_restarts_per_hour=5):
    """daemon thread: ComfyUI の死/応答不能/OOM を検知して _launch_comfy で自動再起動＋ops 通知（_review_watchdog と同型）。"""
    _fails = 0
    _restarts = []
    def _notify(msg):
        print(msg, flush=True)
        try:
            _fn = globals().get('_ops_notify')
            if _fn and loop is not None:
                import asyncio as _a
                _a.run_coroutine_threadsafe(_fn(msg), loop)
        except Exception:
            pass
    while not globals().get('_comfy_watchdog_stop', True):
        time.sleep(interval)
        if globals().get('_comfy_watchdog_stop', True):
            break
        _oom = bool(globals().get('_comfy_oom_flag', False))
        _p = globals().get('comfy_proc')
        _dead = (_p is None) or (_p.poll() is not None)
        _alive_http = True
        if not _dead:
            try:
                _gq = globals().get('_get_queue_count')
                _alive_http = (_gq() >= 0) if callable(_gq) else True
            except Exception:
                _alive_http = False
        if _dead or (not _alive_http):
            _fails += 1
        else:
            _fails = 0
        if _oom or _fails >= fail_threshold:
            _now = time.time()
            _restarts = [x for x in _restarts if _now - x < 3600]
            if len(_restarts) >= max_restarts_per_hour:
                _notify(f'⛔ ComfyUI 自動再起動を諦めました（1時間に {max_restarts_per_hour} 回超）。手動確認が必要です。')
                globals()['_comfy_watchdog_stop'] = True
                break
            _restarts.append(_now)
            _fl = _oom
            globals()['_comfy_oom_flag'] = False
            _notify(f'🔄 ComfyUI を自動再起動します（{"OOM→lowvram" if _fl else "死活検知"}・{len(_restarts)} 回目/時）...')
            try:
                _ok = _launch_comfy(force_lowvram=_fl)
                _notify('✅ ComfyUI 再起動完了' if _ok else '❌ ComfyUI 再起動に失敗（次周期で再試行）')
            except Exception as _e:
                _notify(f'❌ ComfyUI 再起動エラー: {_e}')
            _fails = 0
            time.sleep(min(60, 5 * len(_restarts)))

def _start_comfy_watchdog(loop):
    """bot イベントループを渡して watchdog daemon thread を起動（多重起動防止）。"""
    global _comfy_wd_thread
    _t = globals().get('_comfy_wd_thread')
    if _t is not None and _t.is_alive():
        return
    globals()['_comfy_watchdog_stop'] = False
    _comfy_wd_thread = threading.Thread(target=_comfy_watchdog, args=(loop,), daemon=True)
    _comfy_wd_thread.start()

print('⏳ ComfyUI 起動待ち...')
if not _launch_comfy():
    print(f'❌ ComfyUI が起動しませんでした。ログ確認: !tail -80 {LOG_PATH}')
else:
    print('✅ ComfyUI 起動完了')'''


def main():
    nb = json.load(open(NB, encoding='utf-8'))
    c1, c3, c7 = nb['cells'][1], nb['cells'][3], nb['cells'][7]
    s1, s3, s7 = _cell_src(c1), _cell_src(c3), _cell_src(c7)

    # ── cell1: opt-out フラグ ──
    s1 = repl_once(
        s1,
        'ENABLE_SWIPE_REVIEW = True   # 検品通過分をスワイプ Web アプリでレビュー（False で従来の選択ボタン投稿）\n',
        'ENABLE_SWIPE_REVIEW = True   # 検品通過分をスワイプ Web アプリでレビュー（False で従来の選択ボタン投稿）\n'
        'ENABLE_COMFY_WATCHDOG = True   # ComfyUI クラッシュ時の自動再起動スーパーバイザ（Phase 1 信頼#A）。False で無効\n',
        'cell1 ENABLE_COMFY_WATCHDOG')

    # ── cell3: 起動を関数化 + watchdog ──
    s3 = repl_once(s3, CELL3_OLD, CELL3_NEW, 'cell3 launch → _launch_comfy/watchdog')

    # ── cell7: bot.start 直前に watchdog 起動 ──
    s7 = repl_once(
        s7,
        "    _heartbeat_task = asyncio.create_task(_heartbeat_loop()) if str(globals().get('HEARTBEAT_URL', '') or '') else None\n"
        '    await bot.start(DISCORD_BOT_TOKEN)',
        "    _heartbeat_task = asyncio.create_task(_heartbeat_loop()) if str(globals().get('HEARTBEAT_URL', '') or '') else None\n"
        "    if globals().get('ENABLE_COMFY_WATCHDOG', True) and callable(globals().get('_start_comfy_watchdog')):\n"
        '        try:\n'
        '            _start_comfy_watchdog(asyncio.get_running_loop())\n'
        "            print('\\U0001f6e1\\ufe0f ComfyUI watchdog を起動しました')\n"
        '        except Exception as _e_wd:\n'
        "            print(f'\\u26a0\\ufe0f ComfyUI watchdog 起動失敗: {_e_wd}')\n"
        '    await bot.start(DISCORD_BOT_TOKEN)',
        'cell7 watchdog start')

    # ── cell7: finally で watchdog 停止 ──
    s7 = repl_once(
        s7,
        "    _hbt = globals().get('_heartbeat_task')\n"
        '    if _hbt is not None:\n'
        '        try:\n'
        '            _hbt.cancel()\n'
        '        except Exception:\n'
        '            pass\n'
        '    _save_session_state_sync()',
        "    _hbt = globals().get('_heartbeat_task')\n"
        '    if _hbt is not None:\n'
        '        try:\n'
        '            _hbt.cancel()\n'
        '        except Exception:\n'
        '            pass\n'
        "    globals()['_comfy_watchdog_stop'] = True   # ComfyUI watchdog を止める（bot 停止後に勝手に再起動させない）\n"
        '    _save_session_state_sync()',
        'cell7 finally watchdog stop')

    for tag, src in (('cell1', s1), ('cell3', s3), ('cell7', s7)):
        # IPython マジック（%cd / !cmd）を除去してから構文検証（generator と同流儀）
        _clean = chr(10).join('' if l.lstrip().startswith(('%', '!')) else l for l in src.split(chr(10)))
        try:
            compile(_clean, tag, 'exec', ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
        except SyntaxError as e:
            print(f'❌ {tag} 構文エラー: {e}')
            sys.exit(1)

    _set_cell(c1, s1)
    _set_cell(c3, s3)
    _set_cell(c7, s7)
    with open(NB, 'w', encoding='utf-8') as f:
        json.dump(nb, f, ensure_ascii=False, indent=1)
        f.write('\n')
    json.load(open(NB, encoding='utf-8'))
    print('OK: _patch_supervisor_base.py 適用完了（cell1 flag + cell3 _launch_comfy/_comfy_watchdog + cell7 起動/停止）')


if __name__ == '__main__':
    main()
