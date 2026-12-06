# -*- coding: utf-8 -*-
"""GPU ブローカー: 1 枚の GPU を H3(8288) と Krea2(8188) で分け合う。

lane を切り替える前に相手側 ComfyUI に POST /free（重みを CPU→解放）を打ち、必要なら Krea2 の
ComfyUI をサーバー自身が起動する（画像 Discord bot が生きていれば起動せず attach）。
ワーカーは直列（jobs.GpuWorker が 1 本）なので、ensure() を各ジョブの先頭で呼べば競合しない。

実測（2026-09-12）: H3 生成後の ComfyUI は RAM 41GB を握るが /free で 1.9GB まで戻る。
"""
from __future__ import annotations

import json
import os
import socket
import subprocess
import time
import urllib.request


def _port_open(port: int, host: str = "127.0.0.1") -> bool:
    s = socket.socket()
    s.settimeout(0.5)
    try:
        return s.connect_ex((host, port)) == 0
    finally:
        s.close()


def _post_free(url: str, timeout: float = 60) -> bool:
    try:
        req = urllib.request.Request(
            url + "/free", data=json.dumps({"unload_models": True, "free_memory": True}).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status == 200
    except Exception:
        return False


def _vram_free_mb(url: str, timeout: float = 5) -> float:
    try:
        with urllib.request.urlopen(url + "/system_stats", timeout=timeout) as r:
            d = json.load(r)
        dev = (d.get("devices") or [{}])[0]
        return dev.get("vram_free", 0) / 1048576
    except Exception:
        return -1


class GpuBroker:
    """core = h3_core。krea2_url / krea2 の起動情報を持ち、lane を保証する。"""

    def __init__(self, core, krea2_url: str = "http://127.0.0.1:8188",
                 krea2_local_paths: str | None = None,
                 image_lock: str = "C:/synbai/.bridge.lock"):
        self.core = core
        self.krea2_url = krea2_url
        self.krea2_port = int(krea2_url.rsplit(":", 1)[-1].split("/")[0])
        # 設定の探索は krea2_core に一本化する（env → h3 側 → 旧 bot 側 の順）。
        # 旧 C:/synbai/local_paths.json をここに書かない（Phase 5 で消えるパス）。
        if krea2_local_paths is None:
            from . import krea2_core as _k2
            krea2_local_paths = _k2._krea2_paths_file()
        self.krea2_paths_file = krea2_local_paths
        self.image_lock = image_lock
        self.lane = "video"          # 起動直後は H3 が 8288 を持っている
        self._krea2_proc = None
        self._log = None

    # ---- Krea2 ComfyUI の起動（画像 bot が生きていなければ）----
    def _krea2_owned_by_bot(self) -> bool:
        """画像 Discord bot が 8188 を握っているか（ロックファイルの PID が生存）。

        移行期のためだけに残す。bot を廃止（Phase 5）したらこの判定ごと消してよい。
        それまでは、もし旧 bot が動いていたら 8188 を奪わない安全弁として効く。
        """
        try:
            pid = int(open(self.image_lock, encoding="utf-8").read().strip() or 0)
            import psutil
            return pid > 0 and psutil.pid_exists(pid)
        except Exception:
            return False

    def _start_krea2(self, timeout: float = 180) -> bool:
        if _port_open(self.krea2_port):
            return True
        if self._krea2_owned_by_bot():
            # bot が起動中なのに 8188 が閉じている → bot 側の起動を待つ（勝手に立てない）
            return _port_open(self.krea2_port)
        try:
            with open(self.krea2_paths_file, encoding="utf-8") as f:
                lp = json.load(f)
        except Exception as e:
            print(f"[broker] Krea2 の設定が読めません（{self.krea2_paths_file}）: {e}")
            return False
        py, main, base = lp.get("comfy_python"), lp.get("comfy_main"), lp.get("comfy_base")
        cwd = lp.get("comfy_install") or os.path.dirname(main or "")
        # ★出力先は core.OUTPUT_BASE に一本化する。ComfyUI の --output-directory /
        #   krea2_core.output_dir / api の配信パス検査 の 3 つが同じ値でないと
        #   「生成は成功したのに画像が 404」になる。
        out_dir = self.core.OUTPUT_BASE
        if not (py and main and base and os.path.exists(py)):
            print("[broker] Krea2 の python/main/base が不正")
            return False
        log_path = os.path.join(self.core._H3_ROOT, "logs", "comfyui_krea2.log")
        os.makedirs(os.path.dirname(log_path), exist_ok=True)
        self._log = open(log_path, "ab")
        env = dict(os.environ)
        env.setdefault("PYTHONUTF8", "1")
        env.setdefault("PYTHONUNBUFFERED", "1")
        args = [py, main, "--base-directory", base, "--listen", "127.0.0.1",
                "--port", str(self.krea2_port), "--enable-cors-header", "*",
                "--output-directory", out_dir, "--reserve-vram", "1.0"]
        print(f"[broker] Krea2 ComfyUI を起動します（port {self.krea2_port}）…")
        self._krea2_proc = subprocess.Popen(
            args, stdout=self._log, stderr=subprocess.STDOUT, cwd=cwd, env=env,
            creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
        t0 = time.time()
        while time.time() - t0 < timeout:
            if _port_open(self.krea2_port):
                print(f"[broker] Krea2 起動 {int(time.time()-t0)}s")
                return True
            if self._krea2_proc.poll() is not None:
                print("[broker] Krea2 ComfyUI が起動直後に終了しました（ログ: comfyui_krea2.log）")
                return False
            time.sleep(1)
        return False

    # ---- lane を保証 ----
    def ensure(self, lane: str, min_free_mb: float = 0) -> dict:
        """lane in {'video','image'}。切替なら相手を /free してから進む。"""
        info = {"lane": lane, "switched": False, "krea2_started": False, "vram_free_mb": None}
        if lane == self.lane and (lane != "image" or _port_open(self.krea2_port)):
            info["vram_free_mb"] = _vram_free_mb(self.core.COMFY_URL if lane == "video" else self.krea2_url)
            return info
        if lane == "image":
            # H3 を退避 → Krea2 起動/attach
            _post_free(self.core.COMFY_URL)
            info["switched"] = True
            info["krea2_started"] = self._start_krea2() and not self._krea2_owned_by_bot()
            if not _port_open(self.krea2_port):
                raise RuntimeError("Krea2(8188) を起動できませんでした（画像生成に必要）")
            time.sleep(2)
            info["vram_free_mb"] = _vram_free_mb(self.krea2_url)
        else:  # video
            if _port_open(self.krea2_port):
                _post_free(self.krea2_url)
                info["switched"] = True
            time.sleep(1)
            info["vram_free_mb"] = _vram_free_mb(self.core.COMFY_URL)
        self.lane = lane
        print(f"[broker] lane -> {lane}  free={info['vram_free_mb']:.0f}MB switched={info['switched']}")
        return info

    def stop_krea2(self):
        if self._krea2_proc is not None:
            try:
                self.core._kill_stale_comfy(self.krea2_port)
            except Exception:
                pass
            self._krea2_proc = None
