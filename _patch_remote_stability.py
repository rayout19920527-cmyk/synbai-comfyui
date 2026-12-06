# -*- coding: utf-8 -*-
"""base `synbai_discord_bridge.ipynb` に remote-control 安定化パッチを当てる（2026-08-15）。
C-2-Z: _submit_workflow timeout 30->300 + 一過性リトライ + 二重投入防止(_find_queued_pid)
C-3:   _comfy_watchdog をプロセス死/HTTP無応答の別勘定に(HTTP閾値8) + _get_queue_count timeout 5->20
C-5b:  ultralytics を依存ごと導入(torch系は固定) + numpy<2 再pin + 実import検査
C-6:   _save_session_state_sync の .tmp をプロセス固有名に(二重マウント時の tmp 衝突/破損回避)
真実のソース=base。generator 再生成で unified に伝播（repl_once アンカーとは非衝突を確認済み）。
"""
import json, ast

P = 'synbai_discord_bridge.ipynb'
nb = json.load(open(P, encoding='utf-8-sig'))


def cell_join(i):
    return ''.join(nb['cells'][i]['source'])


def set_cell(i, s):
    nb['cells'][i]['source'] = s.splitlines(keepends=True)


def repl(i, old, new, tag):
    s = cell_join(i)
    n = s.count(old)
    assert n == 1, f'[{tag}] cell{i}: 期待1件だが{n}件: {old[:70]!r}'
    set_cell(i, s.replace(old, new))
    print(f'  OK [{tag}] cell{i}')


# ============ C-5b: cell2 ultralytics 依存ごと導入 ============
C5B_OLD = r'''try:
    import ultralytics as _ultralytics_check
except Exception:
    subprocess.run([sys.executable, '-m', 'pip', 'install', '--no-cache-dir', '-q', 'ultralytics', '--no-deps'], check=False)'''
C5B_NEW = r'''try:
    import ultralytics as _ultralytics_check
except Exception:
    # FaceDetailer 用 ultralytics を依存ごと導入（--no-deps だと Impact-Subpack の UltralyticsDetectorProvider が
    # import 失敗し無言でノード未登録になる。2026-08-15 C-5）。torch 系は現行版に固定して CUDA を壊さない。
    import importlib.metadata as _im_u
    def _pin_u(_p):
        try:
            return f'{_p}=={_im_u.version(_p)}'
        except Exception:
            return None
    _cons_u = [p for p in (_pin_u('torch'), _pin_u('torchvision'), _pin_u('torchaudio')) if p]
    _cpath_u = '/content/_ultra_constraints.txt'
    try:
        open(_cpath_u, 'w').write('\n'.join(_cons_u) + '\n')
    except Exception:
        _cpath_u = None
    _ucmd = [sys.executable, '-m', 'pip', 'install', '--no-cache-dir', '-q', 'ultralytics']
    if _cpath_u:
        _ucmd += ['-c', _cpath_u]
    subprocess.run(_ucmd, check=False)
    subprocess.run([sys.executable, '-m', 'pip', 'install', '--no-cache-dir', '-q', 'numpy<2'], check=False)
    _uchk = subprocess.run([sys.executable, '-c', 'import ultralytics; print(ultralytics.__version__)'],
                           capture_output=True, text=True)
    if _uchk.returncode == 0:
        print(f'  ✅ ultralytics import OK ({_uchk.stdout.strip()}) — FaceDetailer 有効')
    else:
        _uerr = (_uchk.stderr.strip().splitlines() or ['(no stderr)'])[-1]
        print('  ⚠️ ultralytics import 失敗（FaceDetailer/UltralyticsDetectorProvider が無効化される可能性）: ' + _uerr)'''
repl(2, C5B_OLD, C5B_NEW, 'C-5b ultralytics')

# ============ C-3: cell3 watchdog 別勘定化 ============
repl(3,
     'def _comfy_watchdog(loop, interval=30, fail_threshold=2, max_restarts_per_hour=5):',
     'def _comfy_watchdog(loop, interval=30, fail_threshold=2, http_fail_threshold=8, max_restarts_per_hour=5):',
     'C-3 sig')

repl(3,
     '    _fails = 0\n    _restarts = []',
     '    _dead_fails = 0\n    _http_fails = 0\n    _restarts = []',
     'C-3 init')

WD_OLD = r'''        if _dead or (not _alive_http):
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
            _notify(f'🔄 ComfyUI を自動再起動します（{"OOM→lowvram" if _fl else "死活検知"}・{len(_restarts)} 回目/時）...')'''
WD_NEW = r'''        # プロセス死と HTTP 無応答を別勘定に（コールドロード中は HTTP が数分ブロックしうる＝殺さない。2026-08-15 C-3）
        if _dead:
            _dead_fails += 1
        else:
            _dead_fails = 0
        if (not _dead) and (not _alive_http):
            _http_fails += 1
        elif _alive_http:
            _http_fails = 0
        _proc_trip = _dead_fails >= fail_threshold
        _http_trip = _http_fails >= http_fail_threshold
        if _oom or _proc_trip or _http_trip:
            _now = time.time()
            _restarts = [x for x in _restarts if _now - x < 3600]
            if len(_restarts) >= max_restarts_per_hour:
                _notify(f'⛔ ComfyUI 自動再起動を諦めました（1時間に {max_restarts_per_hour} 回超）。手動確認が必要です。')
                globals()['_comfy_watchdog_stop'] = True
                break
            _restarts.append(_now)
            _fl = _oom
            globals()['_comfy_oom_flag'] = False
            _reason = ('OOM→lowvram' if _oom else ('プロセス死' if _proc_trip else f'HTTP無応答{_http_fails}回'))
            _notify(f'🔄 ComfyUI を自動再起動します（{_reason}・{len(_restarts)} 回目/時）...')'''
repl(3, WD_OLD, WD_NEW, 'C-3 counters')

repl(3,
     "            _fails = 0\n            time.sleep(min(60, 5 * len(_restarts)))",
     "            _dead_fails = 0\n            _http_fails = 0\n            time.sleep(min(60, 5 * len(_restarts)))",
     'C-3 reset')

# ============ C-3: cell5 _get_queue_count timeout 5->20 ============
repl(5,
     "        resp = requests.get(f'http://127.0.0.1:{COMFY_PORT}/queue', timeout=5)\n        data = resp.json()",
     "        resp = requests.get(f'http://127.0.0.1:{COMFY_PORT}/queue', timeout=20)\n        data = resp.json()",
     'C-3 queue timeout')

# ============ C-2-Z: cell5 _submit_workflow + _find_queued_pid ============
SW_OLD = r'''def _submit_workflow(wf_api: dict, overrides: dict = None) -> str:
    """WF を ComfyUI に POST して prompt_id を返す。
    overrides は 'node_id.input_name': value 形式。"""
    wf = copy.deepcopy(wf_api)
    for path, val in (overrides or {}).items():
        nid, iname = path.split('.', 1)
        wf[nid]['inputs'][iname] = val
    resp = requests.post(
        f'http://127.0.0.1:{COMFY_PORT}/prompt',
        json={'prompt': wf, 'client_id': 'synbai_discord'}, timeout=30
    )
    if not resp.ok:
        try:
            detail = resp.json()
        except Exception:
            detail = resp.text[:1000]
        raise RuntimeError(f'ComfyUI /prompt HTTP {resp.status_code}: {detail}')
    data = resp.json()
    if 'error' in data:
        raise RuntimeError(f'ComfyUI エラー: {data["error"]}')
    if data.get('node_errors'):
        raise RuntimeError(f'ノードエラー: {data["node_errors"]}')
    return data['prompt_id']'''
SW_NEW = r'''def _find_queued_pid(client_id):
    """タイムアウトした POST が実は ComfyUI に届いていた場合の二重投入防止（/queue+/history を client_id で照合）。2026-08-15 C-2。"""
    try:
        _q = requests.get(f'http://127.0.0.1:{COMFY_PORT}/queue', timeout=20).json()
        for _sec in ('queue_running', 'queue_pending'):
            for _item in _q.get(_sec, []):
                if len(_item) >= 4 and isinstance(_item[3], dict) and _item[3].get('client_id') == client_id:
                    return _item[1]
    except Exception:
        pass
    try:
        _h = requests.get(f'http://127.0.0.1:{COMFY_PORT}/history?max_items=50', timeout=20).json()
        for _pid, _entry in _h.items():
            _p = _entry.get('prompt')
            if isinstance(_p, (list, tuple)) and len(_p) >= 4 and isinstance(_p[3], dict) and _p[3].get('client_id') == client_id:
                return _pid
    except Exception:
        pass
    return None


def _submit_workflow(wf_api: dict, overrides: dict = None) -> str:
    """WF を ComfyUI に POST して prompt_id を返す。
    overrides は 'node_id.input_name': value 形式。"""
    wf = copy.deepcopy(wf_api)
    for path, val in (overrides or {}).items():
        nid, iname = path.split('.', 1)
        wf[nid]['inputs'][iname] = val
    # コールドロード中は ComfyUI が数分 HTTP をブロックしうるため timeout=300 + 一過性リトライ。
    # client_id にナンスを入れタイムアウト後の二重投入を防ぐ（届いていたら prompt_id を回収）。2026-08-15 C-2。
    _nonce = f'synbai_discord:{os.getpid()}:{int(time.time()*1000)}'
    _last_conn_err = None
    for _attempt in range(3):
        try:
            resp = requests.post(
                f'http://127.0.0.1:{COMFY_PORT}/prompt',
                json={'prompt': wf, 'client_id': _nonce}, timeout=300
            )
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as _ce:
            _last_conn_err = _ce
            _pid = _find_queued_pid(_nonce)
            if _pid:
                return _pid
            if _attempt < 2:
                time.sleep(10 if _attempt == 0 else 30)
                continue
            raise
        if not resp.ok:
            try:
                detail = resp.json()
            except Exception:
                detail = resp.text[:1000]
            raise RuntimeError(f'ComfyUI /prompt HTTP {resp.status_code}: {detail}')
        data = resp.json()
        if 'error' in data:
            raise RuntimeError(f'ComfyUI エラー: {data["error"]}')
        if data.get('node_errors'):
            raise RuntimeError(f'ノードエラー: {data["node_errors"]}')
        _pid = data.get('prompt_id', '')
        if not _pid:
            raise RuntimeError(f'prompt_id が返らずキューに入りませんでした: {data}')
        return _pid
    raise RuntimeError(f'/prompt に接続できませんでした: {_last_conn_err}')'''
repl(5, SW_OLD, SW_NEW, 'C-2-Z submit')

# ============ C-6: cell5 pid 固有 tmp ============
repl(5,
     "        tmp = _SESSION_STATE_PATH + '.tmp'\n        with open(tmp, 'w', encoding='utf-8') as f:",
     "        tmp = _SESSION_STATE_PATH + f'.{os.getpid()}.tmp'\n        with open(tmp, 'w', encoding='utf-8') as f:",
     'C-6 pid-tmp')

# ============ 検証 + 書き込み ============
def _strip_magics(src):
    out = []
    for line in src.split('\n'):
        st = line.lstrip()
        if st.startswith('!') or st.startswith('%'):
            out.append(line[:len(line) - len(st)] + 'pass')
        else:
            out.append(line)
    return '\n'.join(out)

for i, c in enumerate(nb['cells']):
    if c['cell_type'] == 'code':
        src = cell_join(i)
        try:
            compile(_strip_magics(src), f'<cell{i}>', 'exec', ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
        except SyntaxError as e:
            raise SystemExit(f'compile FAIL cell{i}: {e}')

json.dump(nb, open(P, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('WROTE', P)
