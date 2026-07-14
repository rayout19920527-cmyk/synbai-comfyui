# -*- coding: utf-8 -*-
"""Colab / RunPod 両対応 互換レイヤーの canonical 定義（単一ソース、2026-07-07）。

各 generator / パッチスクリプトがこの 2 ブロックを import してノートセルに埋め込む。
ここを 1 箇所直せば全ノートに伝播する（重複定義を作らない）。

- COMPAT_SECRETS : cell1 冒頭。IS_COLAB 判定 + `_secret()`（Colab userdata / RunPod 環境変数
                   ・secrets.env の両対応）を定義。
- COMPAT_DRIVE   : cell2 の `drive.mount(...)` 置換。Colab は従来どおり、RunPod は rclone で
                   Google Drive を橋渡し（/content を永続ボリュームへ symlink + 起動時 pull）。

重要な制約:
- **ブロック内に文字列 `/content/ComfyUI` を絶対に書かない**（`_gen_unified_bridge.py` の
  `repl_all('/content/ComfyUI', '/content/synbai_unified/ComfyUI')` に巻き込まれるため）。
  `/content` と `{_PERSIST}/content` のみ使用する。
- `comfyui_bundle.tar.zst` / `synbai_comfyui_setup.ipynb` の文字列も書かない
  （generator の repl_all 対象）。
- Colab 経路（IS_COLAB=True）は従来コードと 1 バイトも挙動を変えない。
"""

# ---------------------------------------------------------------------------
# cell1 冒頭に埋め込む: 環境判定 & Secrets
# ---------------------------------------------------------------------------
COMPAT_SECRETS = """# === 環境判定 & Secrets（Colab / RunPod 両対応、2026-07-07） ===
import os as _os_c, importlib.util as _ilu_c
try:
    # 親パッケージ 'google' 自体が無い環境（RunPod 等）では find_spec が
    # ModuleNotFoundError を投げるため try で包む（None 返しではない点に注意）
    IS_COLAB = _ilu_c.find_spec('google.colab') is not None
except Exception:
    IS_COLAB = False

# RunPod 等（非 Colab）では secrets.env（KEY=VALUE・600 権限推奨）を環境変数へ読み込む
if not IS_COLAB:
    for _envf in (_os_c.environ.get('SECRETS_ENV_FILE', ''), '/workspace/secrets.env', 'secrets.env'):
        if _envf and _os_c.path.isfile(_envf):
            try:
                with open(_envf, encoding='utf-8') as _ef:
                    for _ln in _ef:
                        _ln = _ln.strip()
                        if not _ln or _ln.startswith('#') or '=' not in _ln:
                            continue
                        _k, _v = _ln.split('=', 1)
                        _os_c.environ.setdefault(_k.strip(), _v.strip().strip('"').strip(\"'\"))
            except Exception:
                pass
            break

def _secret(name, default=\"\"):
    if IS_COLAB:
        try:
            from google.colab import userdata
            v = userdata.get(name)
            if v:
                return v
        except Exception:
            pass
    return _os_c.environ.get(name, default)"""


# ---------------------------------------------------------------------------
# cell2 の drive.mount 置換: Drive マウント（Colab）/ rclone 橋渡し（RunPod）
# ---------------------------------------------------------------------------
COMPAT_DRIVE = """import os, subprocess, sys, shutil, time

if IS_COLAB:
    from google.colab import drive
    drive.mount('/content/drive')
else:
    # === RunPod 等（非 Colab）: rclone で Google Drive を橋渡し ===
    RCLONE_REMOTE = _secret('RCLONE_REMOTE') or os.environ.get('RCLONE_REMOTE', 'gdrive')
    _PERSIST = os.environ.get('RUNPOD_PERSIST_ROOT', '/workspace')
    # /content 全体を永続ボリューム配下へ symlink（bundle 展開・モデルコピーを再起動間で保持）
    _pc = f'{_PERSIST}/content'
    os.makedirs(_pc, exist_ok=True)
    if not os.path.exists('/content') and not os.path.islink('/content'):
        subprocess.run(['ln', '-sfn', _pc, '/content'], check=False)
    elif os.path.islink('/content'):
        pass  # 既に symlink（冪等）
    elif os.path.isdir('/content'):
        # 実ディレクトリが既存: 空なら symlink 化、非空なら /content/drive だけ橋渡し
        try:
            if not os.listdir('/content'):
                os.rmdir('/content')
                subprocess.run(['ln', '-sfn', _pc, '/content'], check=False)
            else:
                os.makedirs(f'{_pc}/drive', exist_ok=True)
                if not os.path.islink('/content/drive'):
                    if os.path.isdir('/content/drive') and not os.listdir('/content/drive'):
                        os.rmdir('/content/drive')
                    if not os.path.exists('/content/drive'):
                        subprocess.run(['ln', '-sfn', f'{_pc}/drive', '/content/drive'], check=False)
        except Exception as _e:
            print(f'   ⚠️  /content symlink 化に失敗: {_e}（そのまま継続）')
    # rclone ミラー実体（FUSE ではなくローカル実ディレクトリ）
    os.makedirs('/content/drive/MyDrive', exist_ok=True)
    # rclone 導入（best-effort）
    if subprocess.run(['which', 'rclone'], capture_output=True).returncode != 0:
        print('   \U0001f4e6 rclone を導入中...')
        _rc = subprocess.run('curl -s https://rclone.org/install.sh | bash',
                             shell=True, capture_output=True, text=True).returncode
        if _rc != 0:
            _ra = subprocess.run(['apt-get', '-qq', 'install', '-y', 'rclone'], check=False).returncode
            if _ra != 0:
                # apt 索引が空だと失敗しうる → update してからリトライ（zstd と同じ堅牢化）
                subprocess.run(['apt-get', '-qq', 'update'], check=False)
                subprocess.run(['apt-get', '-qq', 'install', '-y', 'rclone'], check=False)
        if subprocess.run(['which', 'rclone'], capture_output=True).returncode != 0:
            print('   ⚠️  rclone 導入に失敗。手動導入してください（同期はスキップ）')
    # 起動時 pull（軽量メタのみ。remote root=MyDrive のため MyDrive まで剥がす）
    if DRIVE_KIND == 'mydrive':
        _rel = DRIVE_BASE.replace('/content/drive/MyDrive/', '')
        os.makedirs(DRIVE_BASE, exist_ok=True)
        _pull_items = ['session_state.json', 'learned_examples.json', 'distilled_knowledge.json',
                       'visual_learned_examples.json', 'visual_distilled_knowledge.json', 'market_cache.json',
                       'yahoo_sold_data.json', 'sold_insights.json', 'sold_img_analysis_cache.json', 'sold_cost_ledger.json']
        _rclone_ok = subprocess.run(['which', 'rclone'], capture_output=True).returncode == 0
        if _rclone_ok:
            for _it in _pull_items:
                subprocess.run(['rclone', 'copy', f'{RCLONE_REMOTE}:{_rel}/{_it}', f'{DRIVE_BASE}/',
                                '--update'], check=False, capture_output=True)
            subprocess.run(['rclone', 'copy', f'{RCLONE_REMOTE}:{_rel}/loras', f'{DRIVE_BASE}/loras',
                            '--update'], check=False, capture_output=True)
            print(f'   ☁️  rclone pull 完了: {RCLONE_REMOTE}:{_rel} → {DRIVE_BASE}')
        else:
            print('   ⚠️  rclone 不在のため pull スキップ')
    else:
        print(f'   ⚠️  DRIVE_KIND={DRIVE_KIND} は RunPod rclone 未対応（マウント構造のみ作成、pull スキップ）')
    print(f'\\n✅ Mounted (rclone mirror): {DRIVE_BASE}')"""


# ---------------------------------------------------------------------------
# 自己検証（このファイルを直接実行すると 2 ブロックが構文的に妥当か確認する）
# ---------------------------------------------------------------------------
if __name__ == '__main__':
    import ast as _ast
    # COMPAT_SECRETS は単独で compile 可能
    _ast.parse(COMPAT_SECRETS)
    print('COMPAT_SECRETS: ast.parse OK')
    # COMPAT_DRIVE は IS_COLAB / DRIVE_KIND / DRIVE_BASE / _secret を前提にするので、
    # ダミーを前置して構文だけ確認する
    _stub = ("IS_COLAB=True\nDRIVE_KIND='mydrive'\nDRIVE_BASE='/x'\n"
             "def _secret(n, d=''):\n    return d\n")
    _ast.parse(_stub + COMPAT_DRIVE)
    print('COMPAT_DRIVE: ast.parse OK (with stub)')
    for _label, _blk in (('COMPAT_SECRETS', COMPAT_SECRETS), ('COMPAT_DRIVE', COMPAT_DRIVE)):
        assert '/content/ComfyUI' not in _blk, f'{_label} に /content/ComfyUI が混入'
        assert 'comfyui_bundle.tar.zst' not in _blk, f'{_label} に bundle 名が混入'
        assert 'synbai_comfyui_setup.ipynb' not in _blk, f'{_label} に setup 名が混入'
    print('禁止文字列チェック OK')
