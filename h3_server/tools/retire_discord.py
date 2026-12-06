# -*- coding: utf-8 -*-
"""Discord 資産を畳む（Phase 5）。既定は dry-run。実行は --yes。

**消したら戻せない**（このプロジェクトは git 管理外）。だから:
  * 先に「移植先が揃っているか」を検査し、欠けていたら 1 バイトも消さない
  * 生成物・モデル・ComfyUI 本体・venv には**触らない**（対象を列挙方式にして、走査で消さない）
  * secrets.env は **DISCORD_* の行だけ**外す（HF / Civitai / Anthropic / xAI / H3_APP_TOKEN は残す）

消さないもの（Discord と同居しているだけ / Discord と無関係）:
  C:/synbai/data（38GB の生成画像と LoRA）、C:/synbai/models（共有モデルへの symlink）、
  C:/synbai/local_paths.json・pull_models.py・models_manifest.txt（モデル取得の道具。Discord ではない）、
  C:/synbai_h3 の ComfyUI / comfy_base / venv / data / bin / models_cache / server

使い方:
  python h3_server/tools/retire_discord.py            # 何を消すか見るだけ
  python h3_server/tools/retire_discord.py --yes      # 実行
"""
import argparse
import glob
import io
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))

# ---- 移植先が揃っていること（欠けていたら消さない）--------------------------------------
REQUIRED = [
    os.path.join(ROOT, 'h3_server', 'krea2_core.py'),
    os.path.join(ROOT, 'h3_server', 'krea2_chat.py'),
    os.path.join(ROOT, 'h3_server', 'krea2_state.py'),
    os.path.join(ROOT, 'h3_server', 'krea2_review.py'),
    os.path.join(ROOT, 'h3_server', 'krea2_api.py'),
    os.path.join(ROOT, '_tests', 'golden', 'krea2_wf.json'),   # bridge 削除後の唯一の砦
    'C:/synbai_h3/local_paths_krea2.json',
]

# ---- 消すもの（列挙。ワイルドカードは同ディレクトリ内のみ）--------------------------------
IMAGE_BOT = 'C:/synbai'
H3_BOT = 'C:/synbai_h3'

FILES = [
    # 画像 Discord bot 本体
    f'{IMAGE_BOT}/bridge_body.py',
    f'{IMAGE_BOT}/run_bridge.py',
    f'{IMAGE_BOT}/run_bridge.bat',
    f'{IMAGE_BOT}/install_autostart.ps1',
    f'{IMAGE_BOT}/setup_local.py',
    f'{IMAGE_BOT}/push_outputs.py',          # Drive 送信は廃止（画像は端末に保存する方針）
    f'{IMAGE_BOT}/.bridge.lock',
    f'{IMAGE_BOT}/.push_outputs.lock',
    f'{IMAGE_BOT}/.lhr_key_registered',
    f'{IMAGE_BOT}/.ngrok_blocked',
    # H3 の旧 Discord bot
    f'{H3_BOT}/bridge_body_h3.py',
    f'{H3_BOT}/run_bridge_h3.py',
    f'{H3_BOT}/run_bridge_h3.bat',
    f'{H3_BOT}/install_autostart_h3.ps1',
    f'{H3_BOT}/g2_dry_run.py',
    f'{H3_BOT}/.bridge_h3.lock',
]
GLOBS = [
    f'{IMAGE_BOT}/bridge_body.py.bak*',
    f'{IMAGE_BOT}/run_bridge.py.bak*',
    f'{ROOT}/synbai_discord_bridge*.ipynb',
]
DIRS = [
    f'{IMAGE_BOT}/.ssh',
    f'{ROOT}/local',
    f'{ROOT}/local_h3',
]
PROJECT_FILES = [
    '_gen_hakase_bridge.py', '_gen_local_bridge.py', '_gen_unified_bridge.py',
    '_gen_unified_bridge_setup.py', '_gen_local_h3.py', '_gen_minimax_h3.py',
    '_gen_minimax_h3_setup.py', '_gen_video_unified.py', '_gen_video_unified_setup.py',
    '_gen_video_mosaic.py', '_h3_chat_lane.py',
]
# テストは**消さない**。19 本のうち 16 本は 2026-09-18 に移植先（h3_server/krea2_*.py）へ
# 向け直し済みで、Discord 資産が無くても全部緑になることを実際に退避して確認した。
# 用済みだった 3 本（t_local / t_local_h3 / t_zimage_removed）はその作業で削除済み。
TESTS: list = []

SECRETS = [f'{IMAGE_BOT}/secrets.env', f'{H3_BOT}/secrets.env']


def _size(p):
    try:
        if os.path.isdir(p):
            return sum(os.path.getsize(os.path.join(d, f))
                       for d, _s, fs in os.walk(p) for f in fs)
        return os.path.getsize(p)
    except OSError:
        return 0


def _mb(n):
    return f'{n / 1024 ** 2:.1f} MB'


def preflight():
    """移植先が揃っているか。1 つでも欠けたら中止。"""
    bad = [p for p in REQUIRED if not os.path.exists(p)]
    if bad:
        print('✗ 移植先が揃っていません。1 バイトも消しません:')
        for p in bad:
            print('   ', p)
        return False
    # bot が動いていないこと
    try:
        out = subprocess.run(
            ['powershell', '-NoProfile', '-Command',
             "Get-CimInstance Win32_Process -Filter \"Name like '%python%'\" | "
             "Select-Object -ExpandProperty CommandLine"],
            capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60).stdout or ''
        alive = [l.strip() for l in out.splitlines()
                 if 'bridge_body' in l or 'run_bridge' in l or 'push_outputs' in l]
        if alive:
            print('✗ Discord bot / Drive 同期がまだ動いています。先に止めてください:')
            for l in alive[:5]:
                print('   ', l[:150])
            return False
    except Exception as e:
        print(f'  （プロセス確認をスキップ: {str(e)[:100]}）')
    return True


def strip_discord_secrets(path, apply):
    """DISCORD_* の行だけ外す。他の鍵（HF / Civitai / Anthropic / xAI）は残す。"""
    if not os.path.exists(path):
        return 0
    lines = io.open(path, encoding='utf-8').read().splitlines(True)
    keep = [l for l in lines if not l.strip().startswith('DISCORD_')]
    n = len(lines) - len(keep)
    if n and apply:
        bak = path + '.pre-retire'
        if not os.path.exists(bak):
            shutil.copy2(path, bak)
        io.open(path, 'w', encoding='utf-8', newline='\n').writelines(keep)
    return n


def unregister_task(apply):
    name = 'SYNBAI Image Bridge'
    try:
        r = subprocess.run(
            ['powershell', '-NoProfile', '-Command',
             f"$t = Get-ScheduledTask -TaskName '{name}' -ErrorAction SilentlyContinue; "
             f"if ($t) {{ if (${'true' if apply else 'false'}) "
             f"{{ Unregister-ScheduledTask -TaskName '{name}' -Confirm:$false; 'removed' }} "
             f"else {{ 'found' }} }} else {{ 'absent' }}"],
            capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60)
        return (r.stdout or '').strip()
    except Exception as e:
        return f'error: {str(e)[:80]}'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--yes', action='store_true', help='本当に消す')
    a = ap.parse_args()
    apply = a.yes

    print('=' * 70)
    print('Discord 資産の廃止' + ('（実行）' if apply else '（dry-run: 何も消しません）'))
    print('=' * 70)
    if not preflight():
        return 1
    print('✓ 移植先は揃っています\n')

    targets = []
    for p in FILES:
        if os.path.exists(p):
            targets.append((p, _size(p), 'file'))
    for g in GLOBS:
        for p in sorted(glob.glob(g)):
            targets.append((p, _size(p), 'file'))
    for p in DIRS:
        if os.path.isdir(p):
            targets.append((p, _size(p), 'dir'))
    for f in PROJECT_FILES:
        p = os.path.join(ROOT, f)
        if os.path.exists(p):
            targets.append((p, _size(p), 'file'))
    for t in TESTS:
        p = os.path.join(ROOT, '_tests', t + '.py')
        if os.path.exists(p):
            targets.append((p, _size(p), 'file'))

    total = sum(s for _p, s, _k in targets)
    for p, s, k in targets:
        print(f'  {"[dir] " if k == "dir" else "      "}{p}   {_mb(s)}')
    print(f'\n合計 {len(targets)} 件 / {_mb(total)}')

    n_sec = sum(strip_discord_secrets(p, apply) for p in SECRETS)
    print(f'secrets.env から外す DISCORD_* の行: {n_sec}')
    print(f'タスクスケジューラ「SYNBAI Image Bridge」: {unregister_task(apply)}')

    if not apply:
        print('\n--yes を付けると実行します。消したら戻せません。')
        return 0

    ok = fail = 0
    for p, _s, k in targets:
        try:
            if k == 'dir':
                shutil.rmtree(p)
            else:
                os.remove(p)
            ok += 1
        except OSError as e:
            fail += 1
            print(f'  ✗ 消せません {p}: {str(e)[:120]}')
    print(f'\n削除 {ok} 件 / 失敗 {fail} 件')
    print('※ _tests/run_all.py からも該当スイートを外すこと（このスクリプトは触りません）')
    return 1 if fail else 0


if __name__ == '__main__':
    sys.exit(main())
