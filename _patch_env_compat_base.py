# -*- coding: utf-8 -*-
"""base ノート synbai_discord_bridge.ipynb を Colab / RunPod 両対応にするパッチ（2026-07-07）。

真実のソースは base cell1/cell2/cell3/cell5。ここをパッチ → `_gen_unified_bridge.py` が
素通しで unified へ伝播する（generator は互換ブロックを触らないアンカーのみ使用）。

適用内容:
- cell1: `from google.colab import userdata` を COMPAT_SECRETS に置換。`_get_secret` の内部を
         `_secret()` 経由へ最小差分修正（関数名・シグネチャ・required による raise 挙動は不変）。
- cell2: `from google.colab import drive` + `drive.mount(...)` を COMPAT_DRIVE に置換。
         Drive API 認証（authenticate_user）ブロックを `if IS_COLAB:` でガード
         （非 Colab は `_DRIVE_API_OK=False` 静かにスキップ）。
- cell5: `_drive_share_link` に非 Colab の rclone link フォールバックを追加（既存 Colab 経路不変）。
         `_save_session_state_sync` の os.replace 直後に非 Colab の session_state 単発 push を追加。
- cell3: ComfyUI 起動後に outputs push デーモン（IS_COLAB=False 時のみ）を追加。

Colab 経路（IS_COLAB=True）は従来と等価:
- `_secret` は Colab で userdata.get を呼ぶ（従来同）。`_get_secret` は required で raise（従来同）。
- cell2/3/5 の非 Colab 分岐はすべて `if not IS_COLAB:` ガード内 → Colab では未実行。
"""
import json
import ast

from _compat_block import COMPAT_SECRETS, COMPAT_DRIVE

NB = 'synbai_discord_bridge.ipynb'


def cell_src(nb, i):
    return ''.join(nb['cells'][i]['source'])


def set_src(nb, i, new_src):
    lines = new_src.split('\n')
    out = []
    for j, ln in enumerate(lines):
        out.append(ln + '\n' if j < len(lines) - 1 else ln)
    nb['cells'][i]['source'] = out


def repl_once(src, old, new, label):
    n = src.count(old)
    assert n == 1, f'[{label}] 置換対象が {n} 件（1 件期待）: {old[:70]!r}'
    return src.replace(old, new, 1)


nb = json.load(open(NB, encoding='utf-8'))

# ====================================================================
# cell1: Secrets 互換化
# ====================================================================
c1 = cell_src(nb, 1)

# (1) userdata import 行 → COMPAT_SECRETS
c1 = repl_once(c1, 'from google.colab import userdata', COMPAT_SECRETS, 'c1 userdata import')

# (2) _get_secret 本体を _secret() 経由へ（index スライスで embedded \n を避ける）
_gs_a = c1.index('def _get_secret(name, required=True):')
_gs_b = c1.index('        return None', _gs_a) + len('        return None')
NEW_GETSECRET = (
    "def _get_secret(name, required=True):\n"
    "    v = _secret(name)\n"
    "    if v:\n"
    "        return v\n"
    "    if required:\n"
    "        raise RuntimeError(\n"
    "            f\"Secrets に '{name}' が見つかりません。\"\n"
    "            \" Colab: 左サイドバーの🔑 / RunPod: 環境変数 or /workspace/secrets.env に登録してください。\")\n"
    "    return None"
)
c1 = c1[:_gs_a] + NEW_GETSECRET + c1[_gs_b:]
# 旧 _get_secret 本体（`        return userdata.get(name)`）が消えたことを確認。
# COMPAT_SECRETS 内の `v = userdata.get(name)` は _secret 用なので残ってよい。
assert '        return userdata.get(name)' not in c1, 'c1 に旧 _get_secret 本体が残存'
assert 'v = _secret(name)' in c1, 'c1 の _get_secret が _secret() 経由になっていない'
set_src(nb, 1, c1)

# ====================================================================
# cell2: drive.mount 互換化 + Drive API 認証ガード
# ====================================================================
c2 = cell_src(nb, 2)

# (1) drive.mount ブロック → COMPAT_DRIVE
_MOUNT_OLD = (
    "from google.colab import drive\n"
    "import os, subprocess, sys, shutil, time\n"
    "\n"
    "drive.mount('/content/drive')"
)
c2 = repl_once(c2, _MOUNT_OLD, COMPAT_DRIVE, 'c2 drive.mount')

# (2) Drive API 認証 try/except を if IS_COLAB: でガード（block を +4 インデント）
_api_a = c2.index('try:\n    from google.colab import auth as _gauth')
_api_b = c2.index('_DRIVE_API_OK  = False', _api_a) + len('_DRIVE_API_OK  = False')
_block = c2[_api_a:_api_b]
_indented = '\n'.join('    ' + ln if ln.strip() else ln for ln in _block.split('\n'))
_guarded = (
    'if not IS_COLAB:\n'
    '    _drive_service = None\n'
    '    _DRIVE_API_OK  = False\n'
    "    print('\\n⚠️  RunPod: Colab Drive API 不可、共有リンクは rclone link を使用します')\n"
    'else:\n'
    + _indented
)
c2 = c2[:_api_a] + _guarded + c2[_api_b:]
set_src(nb, 2, c2)

# ====================================================================
# cell3: outputs push デーモン（IS_COLAB=False 時のみ）
# ====================================================================
c3 = cell_src(nb, 3)
_OUTPUTS_DAEMON = (
    "\n"
    "# ── RunPod: outputs を rclone で定期 push（IS_COLAB=False 時のみ、copy であって move にしない）──\n"
    "if not IS_COLAB and DRIVE_KIND == 'mydrive' and not globals().get('_rclone_push_started'):\n"
    "    _rclone_push_started = True\n"
    "    _RCLONE_REMOTE_P = globals().get('RCLONE_REMOTE') or os.environ.get('RCLONE_REMOTE', 'gdrive')\n"
    "    _rel_p = DRIVE_BASE.replace('/content/drive/MyDrive/', '')\n"
    "    def _outputs_push_loop():\n"
    "        while True:\n"
    "            try:\n"
    "                subprocess.run(['rclone', 'copy', f'{DRIVE_BASE}/outputs',\n"
    "                                f'{_RCLONE_REMOTE_P}:{_rel_p}/outputs',\n"
    "                                '--update', '--transfers', '4'],\n"
    "                               check=False, capture_output=True)\n"
    "            except Exception:\n"
    "                pass\n"
    "            time.sleep(30)\n"
    "    threading.Thread(target=_outputs_push_loop, daemon=True).start()\n"
    "    print('   ☁️  RunPod: outputs 定期 push デーモン起動（30秒間隔）')\n"
)
_c3_anchor = "print('\\n→ セル4 を実行してワークフローテンプレートを準備してください')"
c3 = repl_once(c3, _c3_anchor, _OUTPUTS_DAEMON + _c3_anchor, 'c3 outputs daemon')
set_src(nb, 3, c3)

# ====================================================================
# cell5: _drive_share_link rclone フォールバック + session_state push
# ====================================================================
c5 = cell_src(nb, 5)

# (1) _drive_share_link 先頭に非 Colab 分岐
_DSL_ANCHOR = (
    "    if not _DRIVE_API_OK or _drive_service is None:\n"
    "        return ''"
)
_DSL_NEW = (
    "    if not IS_COLAB:\n"
    "        # RunPod: rclone link で共有 URL を発行（対象ファイルを単発 push 後）\n"
    "        try:\n"
    "            import subprocess as _sp_l\n"
    "            _rr = globals().get('RCLONE_REMOTE') or os.environ.get('RCLONE_REMOTE', 'gdrive')\n"
    "            _rel_file = local_path.replace('/content/drive/MyDrive/', '')\n"
    "            _dst_dir = os.path.dirname(_rel_file)\n"
    "            _sp_l.run(['rclone', 'copy', local_path, f'{_rr}:{_dst_dir}', '--update'],\n"
    "                      check=False, capture_output=True, timeout=120)\n"
    "            _res = _sp_l.run(['rclone', 'link', f'{_rr}:{_rel_file}'],\n"
    "                             capture_output=True, text=True, timeout=30)\n"
    "            _url = _res.stdout.strip()\n"
    "            if _url:\n"
    "                return _url\n"
    "        except Exception as _e:\n"
    "            print(f'  ⚠️  rclone link 失敗: {_e}')\n"
    "        return ''\n"
    "    if not _DRIVE_API_OK or _drive_service is None:\n"
    "        return ''"
)
c5 = repl_once(c5, _DSL_ANCHOR, _DSL_NEW, 'c5 _drive_share_link')

# (2) _save_session_state_sync の os.replace 直後に非 Colab push
_SSS_ANCHOR = (
    "        os.replace(tmp, _SESSION_STATE_PATH)\n"
    "        _session_dirty = False"
)
_SSS_NEW = (
    "        os.replace(tmp, _SESSION_STATE_PATH)\n"
    "        if not IS_COLAB and globals().get('DRIVE_KIND') == 'mydrive':\n"
    "            try:\n"
    "                import subprocess as _sp_s\n"
    "                _rr = globals().get('RCLONE_REMOTE') or os.environ.get('RCLONE_REMOTE', 'gdrive')\n"
    "                _rel = DRIVE_BASE.replace('/content/drive/MyDrive/', '')\n"
    "                _sp_s.Popen(['rclone', 'copy', _SESSION_STATE_PATH, f'{_rr}:{_rel}', '--update'],\n"
    "                            stdout=_sp_s.DEVNULL, stderr=_sp_s.DEVNULL)\n"
    "            except Exception:\n"
    "                pass\n"
    "        _session_dirty = False"
)
c5 = repl_once(c5, _SSS_ANCHOR, _SSS_NEW, 'c5 _save_session_state_sync')
set_src(nb, 5, c5)

# ====================================================================
# 書き戻し
# ====================================================================
with open(NB, 'w', encoding='utf-8') as f:
    json.dump(nb, f, ensure_ascii=False, indent=1)

# ====================================================================
# 検証
# ====================================================================
nb2 = json.load(open(NB, encoding='utf-8'))
_top_userdata = 0
_is_colab_cells = []
for i, c in enumerate(nb2['cells']):
    if c['cell_type'] != 'code':
        continue
    src = ''.join(c['source'])
    # AST 検証（IPython マジック行は pass 読み替え）
    _lines = []
    for ln in src.split('\n'):
        st = ln.lstrip()
        indent = ln[:len(ln) - len(st)]
        if st.startswith('!') or st.startswith('%'):
            _lines.append(indent + 'pass  # magic')
        else:
            _lines.append(ln)
    _stripped = '\n'.join(_lines)
    compile(_stripped, f'<cell{i}>', 'exec', flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
    # トップレベル userdata import 検出（行頭・非インデント）
    for ln in src.split('\n'):
        if ln.startswith('from google.colab import userdata'):
            _top_userdata += 1
    if 'IS_COLAB' in src:
        _is_colab_cells.append(i)

print('✅ 全 code cell の compile OK')
print(f'✅ トップレベル `from google.colab import userdata` 残: {_top_userdata}（期待 0）')
print(f'✅ IS_COLAB 定義/参照セル: {_is_colab_cells}')
assert _top_userdata == 0, 'トップレベル userdata import が残存'
assert 1 in _is_colab_cells and 2 in _is_colab_cells, 'IS_COLAB が cell1/cell2 に無い'
print('🎉 base パッチ適用完了')
