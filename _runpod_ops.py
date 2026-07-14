#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
_runpod_ops.py — RunPod pod 操作 CLI（ブラウザ不要・API 経由）

目的: pod1 / pod2 の状態確認・再起動・（SSH 設定があれば）コマンド実行を、RunPod 公式 API で行う。
「更新のやり方がわからない」ユーザー向けに、まず読み取り専用の list で pod を検出してから操作する設計。

API キーの渡し方（どれか。**リポジトリにコミットしない**。.gitignore 済み）:
  - 環境変数           : RUNPOD_API_KEY
  - ファイル           : /workspaces/synbai-comfyui/.runpod_key  または  ~/.runpod_key
  RunPod の発行元: Web の RunPod → Settings → API Keys（Read/Write 権限）。

使い方:
  python _runpod_ops.py list                 # 全 pod を一覧（id/name/status/image/gpu）※読み取り専用・安全
  python _runpod_ops.py status <podId|name>  # 1 つの詳細
  python _runpod_ops.py restart <podId|name> # stop→resume（同一 gpu 数で再開）
  python _runpod_ops.py stop <podId|name>    # 停止（課金停止・データは volume に残る）
  python _runpod_ops.py start <podId|name>   # 再開

注意:
  - RunPod 公式 API には「pod 内で任意コマンド実行」は無い。git pull 等を pod 内で走らせるには SSH が別途必要
    （pod に公開鍵を登録 → このスクリプトの ssh サブコマンド、または各 pod のターミナル）。
  - restart は pod の startup（Docker CMD / template の起動コマンド）を再実行するだけ。JupyterLab を手動でセル実行する
    運用だと、restart では新コードは反映されない（その場合は pod 内で git pull + 再生成 + セル再実行が要る）。
  - まず `list` で pod1/pod2 の実体（image / startup の有無）を見てから、正しい「更新」手段を決める。
"""
import json
import os
import sys
import urllib.request
import urllib.error

GQL = 'https://api.runpod.io/graphql'


def _load_key() -> str:
    k = os.environ.get('RUNPOD_API_KEY', '').strip()
    if k:
        return k
    for p in ('/workspaces/synbai-comfyui/.runpod_key', os.path.expanduser('~/.runpod_key')):
        try:
            if os.path.exists(p):
                v = open(p, encoding='utf-8').read().strip()
                if v:
                    return v
        except Exception:
            pass
    return ''


def _gql(key: str, query: str, variables: dict = None) -> dict:
    body = json.dumps({'query': query, 'variables': variables or {}}).encode('utf-8')
    req = urllib.request.Request(
        GQL,
        data=body,
        headers={
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {key}',
            # Cloudflare(error 1010) 回避のためブラウザ風 UA を付ける（Python-urllib 既定 UA は BAN される）
            'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36',
            'Accept': 'application/json',
        },
        method='POST',
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            out = json.loads(r.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        raise SystemExit(f'❌ RunPod API HTTP {e.code}: {e.read().decode("utf-8", "ignore")[:400]}')
    except Exception as e:
        raise SystemExit(f'❌ RunPod API 通信失敗: {e}')
    if out.get('errors'):
        raise SystemExit('❌ RunPod API エラー: ' + json.dumps(out['errors'], ensure_ascii=False)[:400])
    return out.get('data', {})


_PODS_Q = '''query {
  myself {
    pods {
      id
      name
      desiredStatus
      imageName
      gpuCount
      costPerHr
      machine { gpuDisplayName }
      runtime { uptimeInSeconds ports { ip isIpPublic privatePort publicPort type } }
    }
  }
}'''


def _fetch_pods(key: str) -> list:
    data = _gql(key, _PODS_Q)
    pods = (((data or {}).get('myself') or {}).get('pods')) or []
    return pods


def _find(pods: list, ident: str) -> dict:
    for p in pods:
        if p.get('id') == ident or (p.get('name') or '') == ident:
            return p
    # 部分一致（name）
    cand = [p for p in pods if ident.lower() in (p.get('name') or '').lower()]
    if len(cand) == 1:
        return cand[0]
    if len(cand) > 1:
        raise SystemExit(f'❌ "{ident}" が複数一致: ' + ', '.join(p.get('name', '') for p in cand))
    raise SystemExit(f'❌ pod が見つかりません: {ident}（`list` で id/name を確認）')


def _print_pod(p: dict, verbose: bool = False):
    _rt = p.get('runtime') or {}
    _up = _rt.get('uptimeInSeconds')
    _up_s = f'{_up // 3600}h{(_up % 3600) // 60}m' if isinstance(_up, int) else '-'
    print(f"  • {p.get('name','(no name)')}  [{p.get('id')}]")
    print(f"      status={p.get('desiredStatus')}  gpu={p.get('gpuCount')}×{(p.get('machine') or {}).get('gpuDisplayName','?')}  uptime={_up_s}  ${p.get('costPerHr','?')}/hr")
    print(f"      image={p.get('imageName')}")
    if verbose:
        for port in (_rt.get('ports') or []):
            if port.get('isIpPublic'):
                print(f"      port {port.get('privatePort')}→{port.get('ip')}:{port.get('publicPort')} ({port.get('type')})")


def cmd_list(key):
    pods = _fetch_pods(key)
    if not pods:
        print('（pod がありません。RunPod 側で作成済みか、キーの権限を確認）')
        return
    print(f'RunPod pods: {len(pods)} 件')
    for p in pods:
        _print_pod(p)


def cmd_status(key, ident):
    _print_pod(_find(_fetch_pods(key), ident), verbose=True)


def cmd_stop(key, ident):
    p = _find(_fetch_pods(key), ident)
    _gql(key, 'mutation($id:String!){ podStop(input:{podId:$id}){ id desiredStatus } }', {'id': p['id']})
    print(f"⏹️ stop 要求: {p.get('name')} [{p['id']}]")


def cmd_start(key, ident):
    p = _find(_fetch_pods(key), ident)
    _gc = int(p.get('gpuCount') or 1)
    _gql(key, 'mutation($id:String!,$g:Int!){ podResume(input:{podId:$id, gpuCount:$g}){ id desiredStatus } }',
         {'id': p['id'], 'g': _gc})
    print(f"▶️ start 要求: {p.get('name')} [{p['id']}] gpu={_gc}")


def cmd_restart(key, ident):
    import time
    p = _find(_fetch_pods(key), ident)
    _gc = int(p.get('gpuCount') or 1)
    print(f"🔄 restart: {p.get('name')} [{p['id']}] gpu={_gc}")
    _gql(key, 'mutation($id:String!){ podStop(input:{podId:$id}){ id desiredStatus } }', {'id': p['id']})
    print('   停止要求 → 5秒待機 → 再開要求')
    time.sleep(5)
    _gql(key, 'mutation($id:String!,$g:Int!){ podResume(input:{podId:$id, gpuCount:$g}){ id desiredStatus } }',
         {'id': p['id'], 'g': _gc})
    print('   ✅ 再開要求を送信（起動には数十秒〜数分）。`status` で確認してください。')


def main():
    key = _load_key()
    if not key:
        raise SystemExit(
            '❌ RUNPOD_API_KEY がありません。\n'
            '   ファイルで渡す（推奨・コミットされません）:\n'
            "     echo 'あなたのRunPodキー' > /workspaces/synbai-comfyui/.runpod_key && chmod 600 /workspaces/synbai-comfyui/.runpod_key\n"
            '   か 環境変数 RUNPOD_API_KEY をセットしてください。')
    args = sys.argv[1:]
    cmd = args[0] if args else 'list'
    if cmd == 'list':
        cmd_list(key)
    elif cmd == 'status' and len(args) >= 2:
        cmd_status(key, args[1])
    elif cmd == 'restart' and len(args) >= 2:
        cmd_restart(key, args[1])
    elif cmd == 'stop' and len(args) >= 2:
        cmd_stop(key, args[1])
    elif cmd == 'start' and len(args) >= 2:
        cmd_start(key, args[1])
    else:
        print(__doc__)


if __name__ == '__main__':
    main()
