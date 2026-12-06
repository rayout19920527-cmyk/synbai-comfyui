# -*- coding: utf-8 -*-
"""h3_server の入口。

  python -m h3_server.server                 # 起動（ComfyUI 8288 が生きていれば attach、無ければ起動）
  python -m h3_server.server --init-token    # secrets.env に H3_APP_TOKEN を作って終了
  python -m h3_server.server --no-comfy      # ComfyUI を起動しない（テスト・診断用）
  python -m h3_server.server --port 8388 --host 0.0.0.0

配備先: C:/synbai_h3/server/h3_server（Windows） / /workspace/synbai_h3/server/h3_server（Pod）。
環境変数 SYNBAI_H3_ROOT で h3_core の配備ルートを切り替える。
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import socket
import sys
import time

from aiohttp import web


class _Tee:
    """stdout をコンソールとログの両方へ（bat のリダイレクトは 2 重起動時に開けないので使わない）。"""

    def __init__(self, path):
        self._con = sys.__stdout__
        self._f = open(path, "a", encoding="utf-8", buffering=1)

    def write(self, s):
        try:
            self._con.write(s)
        except Exception:
            pass
        try:
            self._f.write(s)
        except Exception:
            pass

    def flush(self):
        for x in (self._con, self._f):
            try:
                x.flush()
            except Exception:
                pass


def _port_open(port: int) -> bool:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(0.5)
    try:
        return s.connect_ex(("127.0.0.1", port)) == 0
    finally:
        s.close()


def _acquire_lock(path: str) -> bool:
    """PID ロック。生きた python が持っていれば False。"""
    try:
        pid = int(open(path, encoding="utf-8").read().strip() or 0)
    except Exception:
        pid = 0
    if pid and pid != os.getpid():
        try:
            import psutil
            p = psutil.Process(pid)
            if p.is_running() and "python" in (p.name() or "").lower():
                return False
        except Exception:
            pass
    with open(path, "w", encoding="utf-8") as f:
        f.write(str(os.getpid()))
    return True


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8388)
    ap.add_argument("--init-token", action="store_true")
    ap.add_argument("--force-token", action="store_true")
    ap.add_argument("--no-comfy", action="store_true", help="ComfyUI を起動しない（attach もしない）")
    ap.add_argument("--no-attach", action="store_true", help="8288 が生きていても kill して起動し直す")
    ap.add_argument("--krea2-url", default=os.environ.get("H3_KREA2_URL", "http://127.0.0.1:8188"))
    ap.add_argument("--backend", default=os.environ.get("H3_BACKEND", "pc"))
    a = ap.parse_args(argv)

    from . import h3_core as core           # ← ここで local_paths / secrets を読む（ComfyUI は起動しない）
    from . import auth
    from .api import build_app
    from .assets import AssetStore
    from .jobs import GpuWorker, JobStore

    root = core._H3_ROOT
    secrets_path = os.environ.get("SECRETS_ENV_FILE") or (root + "/secrets.env")
    # 後段の既定を local_paths_h3.json で上書き（例 "mosaic": false）。ジョブ単位の finishing はこれより優先。
    for key, gname in (("mosaic", "H3_MOSAIC"), ("loudnorm", "H3_LOUDNORM"), ("vfi", "H3_VFI"), ("grain", "H3_GRAIN")):
        if key in core._LP:
            setattr(core, gname, bool(core._LP[key]))
    print("後段の既定:", dict(vfi=core.H3_VFI, loudnorm=core.H3_LOUDNORM, mosaic=core.H3_MOSAIC, grain=core.H3_GRAIN))
    if a.init_token:
        tok = auth.init_token(secrets_path, force=a.force_token)
        print(f"H3_APP_TOKEN を {secrets_path} に用意しました（fp={auth.fingerprint(tok)}）。"
              " アプリの設定に貼る値は secrets.env を開いて確認してください。")
        return 0

    log_dir = os.path.dirname(core.LOCAL_LOG_PATH)
    os.makedirs(log_dir, exist_ok=True)
    sys.stdout = sys.stderr = _Tee(os.path.join(log_dir, "h3_server.log"))
    print(f"\n=== h3_server 起動 {time.strftime('%Y-%m-%d %H:%M:%S')} backend={a.backend} ===")

    token = auth.load_token()
    if not token:
        print(f"❌ H3_APP_TOKEN が無い。先に  python -m h3_server.server --init-token  を実行（{secrets_path}）")
        return 2
    print(f"token fp={auth.fingerprint(token)}")

    lock = os.path.join(root, ".h3_server.lock")
    if not _acquire_lock(lock):
        print(f"既に h3_server が起動しています（{lock}）。二重起動はしません。")
        return 3

    launched = False
    owner_path = os.path.join(root, "data", "comfy_owner.json")
    if not a.no_comfy:
        attach_ok = False
        if _port_open(core.COMFY_PORT) and not a.no_attach:
            # ★ 既に立っている ComfyUI が「誰が起動したか」を見る。起動したサーバーが死んでいれば、
            #   その ComfyUI の stdout は誰も読んでいない（旧版はパイプ）ので使い回さない（Errno 22 の再発防止）。
            #   現行の _launch_comfy はファイル出力なのでこの問題は消えているが、旧版が残した個体を弾くために残す。
            try:
                with open(owner_path, encoding="utf-8") as f:
                    owner = json.load(f)
                # ファイル出力で起動した個体なら、起動したサーバーが死んでいても安全に使い回せる
                attach_ok = owner.get("mode") == "file"
            except Exception:
                attach_ok = False
        if attach_ok:
            print(f"ComfyUI は既に {core.COMFY_PORT} で稼働中（出力はファイル・所有者生存）→ attach")
            try:
                miss = core.preflight()
                print("preflight missing nodes:", miss or "なし（OK）")
            except Exception as e:
                print("⚠️ preflight 失敗:", str(e)[:160])
        else:
            if _port_open(core.COMFY_PORT):
                print("既存の ComfyUI は出力先が不明（旧サーバー起動）なので立て直します")
            print("ComfyUI を起動します…")
            miss = core.start_comfy()
            launched = True
            print("preflight missing nodes:", miss or "なし（OK）")
        try:
            with open(owner_path, "w", encoding="utf-8") as f:
                json.dump({"server_pid": os.getpid(), "mode": "file", "time": time.time(),
                           "comfy_pid": getattr(core.comfy_proc, "pid", None)}, f)
        except OSError:
            pass
    else:
        print("--no-comfy: ComfyUI を起動しません")

    krea2_url = a.krea2_url or None
    data = core.LOCAL_DATA_DIR
    ffmpeg = os.path.join(core._H3_FFMPEG_DIR, "ffmpeg.exe") if core._H3_FFMPEG_DIR and os.path.exists(
        os.path.join(core._H3_FFMPEG_DIR, "ffmpeg.exe")) else "ffmpeg"
    ffprobe = ffmpeg.replace("ffmpeg", "ffprobe") if ffmpeg != "ffmpeg" else "ffprobe"
    assets = AssetStore(os.path.join(data, "assets"), ffmpeg=ffmpeg, ffprobe=ffprobe)

    async def _serve():
        loop = asyncio.get_running_loop()
        store = JobStore(os.path.join(data, "jobs"), loop=loop)
        broker = None
        if krea2_url:
            from .gpu_broker import GpuBroker
            broker = GpuBroker(core, krea2_url=krea2_url)
        worker = GpuWorker(store, core, assets, backend=a.backend, broker=broker)
        app_broker = broker
        requeue = store.recover_on_boot()
        worker.start()
        for jid in requeue:
            worker.submit(jid)
        if requeue:
            print(f"再投入: {len(requeue)} 件")
        projects = None
        if core._secret("XAI_API_KEY"):
            from .studio import ProjectStore
            projects = ProjectStore(os.path.join(data, "projects"))
            projects.bind(store, worker, assets)   # キャラ/声/動画/連結の GPU 段を有効化（on_job_done で回収）
            print("STUDIO: 有効（企画→台本→キャラ→声→動画→連結）")
        else:
            print("STUDIO: 無効（XAI_API_KEY 未設定）")
        app = build_app(core, store, worker, assets, token, a.backend, krea2_url,
                        projects=projects, broker=broker)
        # 起動時に Krea2 の設定（チューニング / LoRA / checkpoint / 会話履歴）を復元する
        from . import krea2_state
        _rk = krea2_state.load()
        if _rk:
            print(f"Krea2 セッションを復元: {_rk}")
        runner = web.AppRunner(app, access_log=None)
        await runner.setup()
        site = web.TCPSite(runner, a.host, a.port)
        await site.start()
        print(f"★ h3_server: http://{a.host}:{a.port}/v1  (ComfyUI {core.COMFY_URL})")
        try:
            while True:
                await asyncio.sleep(3600)
        finally:
            await runner.cleanup()

    try:
        asyncio.run(_serve())
    except KeyboardInterrupt:
        print("停止要求を受けました")
    finally:
        if launched:
            try:
                core.stop_comfy()
                print("ComfyUI を停止しました")
            except Exception as e:
                print("ComfyUI の停止に失敗:", str(e)[:160])
        try:
            os.remove(lock)
        except OSError:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
