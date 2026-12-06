# -*- coding: utf-8 -*-
"""外部到達トンネル（8388）の番人。落ちたら張り直し、URL を待ち合わせ先へ書く。

  python h3_server/tools/tunnel_keeper.py                 # 既定 cloudflared（無ければ localhost.run）
  python h3_server/tools/tunnel_keeper.py --backend lhr    # localhost.run を明示
  python h3_server/tools/tunnel_keeper.py --once           # 1 回張って URL を出すだけ

実測（2026-09-12）:
  - localhost.run 無料枠: 接続ごとにサブドメインが変わり、通信を続けても **約 5 分で切られる**（用途に耐えない）
  - cloudflared quick tunnel（`cloudflared tunnel --url`・アカウント不要・Cloudflare 署名で SAC 通過）:
    セッション中は URL 固定。ブラウザ(モバイル UA)からも API からも 200。→ これを既定にする
  - ngrok は Smart App Control に弾かれる。Tailscale は非管理者では起動できない（名前付きパイプの所有権）
番人は ①60 秒ごとにトンネル越しに /v1/health を叩いて死活を見る ②死んだら起こし直す
③現在の URL を data/tunnel_url.json に書き、rclone があれば Drive（synbai311:h3_app/endpoint.json）にも置く。
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.request

ROOT = os.environ.get('SYNBAI_H3_ROOT', 'C:/synbai_h3').replace('\\', '/')
PORT = int(os.environ.get('H3_SERVER_PORT', '8388'))
LOG = os.path.join(ROOT, 'logs', 'tunnel_keeper.log')
STATE = os.path.join(ROOT, 'data', 'tunnel_url.json')
# synbai311 remote は root_folder_id が「synbai」フォルダそのものなので、パスに synbai/ を付けない
REMOTE = os.environ.get('H3_RENDEZVOUS_REMOTE', 'synbai311:h3_app/endpoint.json')
CLOUDFLARED = os.environ.get('H3_CLOUDFLARED', os.path.join(ROOT, 'tools', 'cloudflared.exe'))

URL_RES = {
    'cloudflared': re.compile(r'https://[a-z0-9-]+\.trycloudflare\.com'),
    'lhr': re.compile(r'https://[a-z0-9-]+\.lhr\.life'),
}


def log(msg):
    line = f"[{time.strftime('%m-%d %H:%M:%S')}] {msg}"
    print(line, flush=True)
    try:
        with open(LOG, 'a', encoding='utf-8') as f:
            f.write(line + '\n')
    except OSError:
        pass


def find_ssh():
    for p in (r'C:\Windows\System32\OpenSSH\ssh.exe', shutil.which('ssh')):
        if p and os.path.exists(p):
            return p
    return None


def find_rclone():
    p = shutil.which('rclone')
    if p:
        return p
    import glob
    for pat in (os.path.expandvars(r'%LOCALAPPDATA%\Microsoft\WinGet\Packages\Rclone.Rclone_*\rclone-*\rclone.exe'),
                'C:/synbai/rclone.exe'):
        for hit in glob.glob(pat):
            return hit
    return None


def publish(url, backend):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    doc = {'url': url, 'ts': time.time(), 'time': time.strftime('%Y-%m-%d %H:%M:%S'),
           'backend': 'pc', 'tunnel': backend, 'port': PORT}
    tmp = STATE + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    os.replace(tmp, STATE)
    rc = find_rclone()
    if rc:
        try:
            r = subprocess.run([rc, 'copyto', STATE, REMOTE, '--drive-skip-shortcuts'],
                               capture_output=True, text=True, timeout=120)
            log(f'待ち合わせへ書きました: {REMOTE}' if r.returncode == 0 else f'rclone 失敗: {(r.stderr or "")[-200:]}')
        except Exception as e:
            log(f'rclone 例外: {e}')


def spawn(backend):
    if backend == 'cloudflared':
        args = [CLOUDFLARED, 'tunnel', '--url', f'http://127.0.0.1:{PORT}', '--no-autoupdate']
    else:
        args = [find_ssh(), '-o', 'StrictHostKeyChecking=no', '-o', 'UserKnownHostsFile=NUL',
                '-o', 'ServerAliveInterval=30', '-o', 'ExitOnForwardFailure=yes',
                '-R', f'80:127.0.0.1:{PORT}', 'nokey@localhost.run']
    p = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                         encoding='utf-8', errors='replace', bufsize=1,
                         creationflags=getattr(subprocess, 'CREATE_NEW_PROCESS_GROUP', 0))
    url = [None]
    rx = URL_RES[backend]

    def pump():
        try:
            for line in p.stdout:
                m = rx.search(line)
                if m and not url[0]:
                    url[0] = m.group(0)
                s = line.strip()
                if s and any(k in s for k in ('timeout', 'Disconnect', 'denied', 'ERR', 'error')):
                    log(f'{backend}: {s[:180]}')
        except Exception:
            pass
    threading.Thread(target=pump, daemon=True).start()
    t0 = time.time()
    while time.time() - t0 < 60 and not url[0]:
        if p.poll() is not None:
            break
        time.sleep(1)
    return p, url[0]


def alive_via_tunnel(url):
    try:
        req = urllib.request.Request(url + '/v1/health', headers={'User-Agent': 'h3-tunnel-keeper'})
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status == 200
    except Exception:
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--backend', choices=['cloudflared', 'lhr', 'auto'], default='auto')
    ap.add_argument('--once', action='store_true')
    ap.add_argument('--keepalive', type=int, default=60)
    a = ap.parse_args()
    backend = a.backend
    if backend == 'auto':
        backend = 'cloudflared' if os.path.exists(CLOUDFLARED) else 'lhr'
    if backend == 'lhr' and not find_ssh():
        raise SystemExit('ssh.exe が見つかりません')
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    log(f'backend={backend}')
    backoff = 5
    while True:
        p, url = spawn(backend)
        if not url:
            log(f'URL が取れませんでした（rc={p.poll()}）。{backoff}s 後に再試行')
            try:
                p.kill()
            except Exception:
                pass
            time.sleep(backoff)
            backoff = min(backoff * 2, 300)
            continue
        backoff = 5
        log(f'★ tunnel[{backend}]: {url}')
        publish(url, backend)
        if a.once:
            return 0
        fails = 0
        while p.poll() is None:
            time.sleep(a.keepalive)
            if alive_via_tunnel(url):
                fails = 0
            else:
                fails += 1
                log(f'keepalive 失敗 {fails}/3')
                if fails >= 3:
                    log('トンネルが応答しないので張り直します')
                    try:
                        p.kill()
                    except Exception:
                        pass
                    break
        log(f'{backend} 終了 rc={p.poll()} → 張り直し')
        time.sleep(3)


if __name__ == '__main__':
    sys.exit(main())
