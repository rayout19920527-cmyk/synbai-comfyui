# -*- coding: utf-8 -*-
"""ジョブキュー・永続化・GPU ワーカー。

  - GPU ジョブは lane 横断で **直列 1 ワーカー**（GPU は 1 枚。H3 は 1 本 6 分超）
  - 遷移のたびに data/jobs/{id}.json へ原子書き込み（サーバー再起動でも消えない）
  - 起動時: running/preparing/post は failed("サーバー再起動で中断")、queued は再投入
  - 中断: threading.Event を立てる → h3_core._wait_h3 が /interrupt を打って H3Cancelled
  - 進捗: ワーカースレッド → loop.call_soon_threadsafe → WebSocket 購読者へ配信
"""
from __future__ import annotations

import asyncio
import glob
import json
import os
import queue
import threading
import time
import traceback
import uuid

from .models import Job, JobCreate, JobResult, Progress, compose_prompt

# Krea2 1 枚あたりの目安（RTX 5090 実測 12.1s は 2-pass + FaceDetailer 込みの定常。
# 初回はモデルロードで +10s 前後、checkpoint 切替で +7.5s）。ETA と進捗の見積りにだけ使う。
KREA2_SEC_PER_IMAGE = 20.0
KREA2_MAX_BATCH = 200

# GPU は 1 枚。ワーカー（動画・画像ジョブ）と**会話ターン中の生成**が同時に走らないようにする。
# bridge には GPU 利用者が 1 つしか居なかったのでロックが無かったが、ここでは
# 会話エンジンがターンの中で直接生成する（bridge と同じ挙動）ので衝突しうる。
GPU_LOCK = threading.RLock()


def image_jobs(p) -> list[str]:
    """このジョブで実際に生成する prompt の列。

    prompt_pool があれば「各シチュを count_per_prompt 枚ずつ」の確定配分（count は無視）。
    単一 prompt × count は全部同じ衣装・背景になるので、多彩化はプールで行う。
    """
    pool = [str(x).strip() for x in (p.prompt_pool or []) if str(x).strip()]
    if pool:
        n = max(1, int(p.count_per_prompt or 1))
        out = [q for q in pool for _ in range(n)]
    else:
        out = [p.prompt] * max(1, int(p.count or 1))
    return out[:KREA2_MAX_BATCH]


_FD_REASON = {'disabled': '設定で OFF', 'node_missing': 'Impact-Pack 未導入',
              'model_missing': 'face_yolov8m.pt が未配置'}


def krea2_notes(r: dict) -> list[str]:
    """1 枚の生成結果から「黙って効かなかったこと」を拾う。

    bridge が Discord に出していた警告（LoRA 未適用・顔補正 skip・Drive 直読み等）の移植先。
    ここを削ると「/tune は成功と言うのに絵が変わらない」が見えなくなる。
    """
    out = []
    for x in (r.get('lora_skipped') or []):
        out.append(f"LoRA 未適用（ファイル無し）: {x.get('file')} ← {x.get('tune_key')} は効きません")
    fd = r.get('fd_status') or {}
    if fd and not fd.get('applied'):
        out.append('顔補正なしで生成: ' + _FD_REASON.get(fd.get('reason'), str(fd.get('reason') or '')))
    fl = r.get('face_lora_status') or {}
    if fl.get('missing'):
        out.append('顔 LoRA が見つからず未適用: ' + ', '.join(fl['missing']))
    mf = r.get('materialize_fail')
    if mf:
        out.append(f"モデルのローカル展開に失敗（Drive 直読みのまま＝非常に遅い）: "
                   f"{mf.get('name')} / {mf.get('reason')}")
    if r.get('gloss_stripped'):
        out.append('艶語を除去: ' + ', '.join(r['gloss_stripped'][:8]))
    if r.get('camera'):
        out.append('カメラ注入: ' + str((r['camera'] or {}).get('desc', '')))
    if r.get('ckpt_materialized'):
        out.append(f"モデルをローカル展開しました（次回から高速）: {r['ckpt_materialized']}")
    return out


def _dedup(seq):
    """順序を保った重複除去（同じ警告が 200 枚分並ぶのを畳む）。"""
    seen, out = set(), []
    for x in seq:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


class JobStore:
    def __init__(self, jobs_dir: str, loop: asyncio.AbstractEventLoop | None = None):
        self.dir = jobs_dir
        os.makedirs(self.dir, exist_ok=True)
        self.lock = threading.RLock()
        self.jobs: dict[str, Job] = {}
        self.loop = loop
        self.subs: set[asyncio.Queue] = set()
        self._load()

    # ---- 永続化 --------------------------------------------------------------
    def _path(self, job_id: str) -> str:
        return os.path.join(self.dir, f"{job_id}.json")

    def _load(self):
        for f in sorted(glob.glob(os.path.join(self.dir, "*.json"))):
            try:
                with open(f, encoding="utf-8") as fh:
                    job = Job.model_validate_json(fh.read())
                self.jobs[job.id] = job
            except Exception as e:
                print(f"[jobs] 読めないジョブファイルを無視: {os.path.basename(f)}: {str(e)[:120]}")

    def save(self, job: Job):
        tmp = self._path(job.id) + f".{os.getpid()}.tmp"
        with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(job.model_dump_json(indent=1))
        os.replace(tmp, self._path(job.id))

    # ---- CRUD ------------------------------------------------------------------
    def create(self, req: JobCreate, backend: str = "pc") -> Job:
        job_id = time.strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:6]
        job = Job(id=job_id, kind=req.kind, params=req.params, finishing=req.finishing,
                  label=req.label, backend=backend)
        with self.lock:
            self.jobs[job.id] = job
            self.save(job)
        self.broadcast({"type": "job.update", "job": job.public()})
        return job

    def get(self, job_id: str) -> Job | None:
        return self.jobs.get(job_id)

    def list(self, state: str | None = None, since: float | None = None, limit: int = 100) -> list[Job]:
        with self.lock:
            items = list(self.jobs.values())
        if state:
            items = [j for j in items if j.state == state]
        if since:
            items = [j for j in items if (j.finished_at or j.started_at or j.created_at) >= since]
        items.sort(key=lambda j: j.created_at, reverse=True)
        return items[: max(1, min(int(limit or 100), 1000))]

    def update(self, job_id: str, **changes) -> Job:
        with self.lock:
            job = self.jobs[job_id]
            for k, v in changes.items():
                setattr(job, k, v)
            self.save(job)
        self.broadcast({"type": "job.update", "job": job.public()})
        return job

    def set_progress(self, job_id: str, **fields) -> Job:
        with self.lock:
            job = self.jobs[job_id]
            p = job.progress.model_copy(update={k: v for k, v in fields.items() if v is not None})
            job.progress = p
            # 進捗は頻繁なのでディスクには書かない（状態遷移のときだけ save）
        self.broadcast({"type": "job.progress", "id": job_id, "progress": p.model_dump()})
        return job

    def delete(self, job_id: str) -> bool:
        with self.lock:
            job = self.jobs.pop(job_id, None)
            if job is None:
                return False
            try:
                os.remove(self._path(job_id))
            except OSError:
                pass
        self.broadcast({"type": "job.deleted", "id": job_id})
        return True

    # ---- 起動時の回復 -------------------------------------------------------
    def recover_on_boot(self) -> list[str]:
        """再起動で中断したものを failed に、queued を古い順に返す（再投入用）。"""
        requeue = []
        with self.lock:
            for job in sorted(self.jobs.values(), key=lambda j: j.created_at):
                if job.state in ("preparing", "running", "post"):
                    job.state = "failed"
                    job.error = "サーバー再起動で中断されました（再投入してください）"
                    job.finished_at = time.time()
                    self.save(job)
                elif job.state == "queued":
                    requeue.append(job.id)
        return requeue

    # ---- WebSocket 配信 -----------------------------------------------------------
    def broadcast(self, event: dict):
        if self.loop is None:
            return
        try:
            self.loop.call_soon_threadsafe(self._push, event)
        except RuntimeError:
            pass   # loop が閉じている（終了処理中）

    def _push(self, event: dict):
        for q in list(self.subs):
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                pass   # 遅い購読者は取りこぼす（次の job.update で追いつく）

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=200)
        self.subs.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue):
        self.subs.discard(q)


class GpuWorker(threading.Thread):
    """GPU ジョブを直列に実行する。core = h3_core モジュール（テストでは偽物を渡せる）。"""

    def __init__(self, store: JobStore, core, assets, backend: str = "pc", broker=None):
        super().__init__(name="h3-gpu-worker", daemon=True)
        self.store = store
        self.core = core
        self.assets = assets
        self.backend = backend
        self.broker = broker   # GpuBroker（None なら lane 切替なし＝H3 のみ）
        self.q: queue.Queue = queue.Queue()
        self.cancels: dict[str, threading.Event] = {}
        self.current: str | None = None
        self._stop = threading.Event()
        # 終端（done/failed/cancelled）到達時に呼ばれるフック。STUDIO の成果物回収に使う。
        # 例外は握りつぶす（ワーカーを止めない）。server.py で projects.on_job_done を差す。
        self.on_done = None

    def submit(self, job_id: str):
        self.q.put(job_id)

    def queue_len(self) -> int:
        return self.q.qsize() + (1 if self.current else 0)

    def cancel(self, job_id: str) -> str:
        """queued なら即 cancelled、running なら Event を立てる。戻り値は新しい状態。"""
        job = self.store.get(job_id)
        if job is None:
            return "missing"
        if job.state == "queued":
            self.store.update(job_id, state="cancelled", finished_at=time.time(),
                              progress=Progress(stage="cancelled", message="投入前に中断"))
            return "cancelled"
        ev = self.cancels.get(job_id)
        if ev is not None:
            ev.set()
            sid = (job.params.session or (job.result.session if job.result else None))
            if job.kind == "long" and sid:
                getattr(self.core, "_h3long_cancel", {})[sid] = True
            return "cancelling"
        return job.state

    def run(self):
        while not self._stop.is_set():
            try:
                job_id = self.q.get(timeout=1.0)
            except queue.Empty:
                continue
            job = self.store.get(job_id)
            if job is None or job.state != "queued":
                continue
            self._run(job)

    # ---- 1 ジョブ --------------------------------------------------------------
    def _run(self, job: Job):
        ev = threading.Event()
        self.cancels[job.id] = ev
        self.current = job.id
        t0 = time.time()
        p = job.params
        try:
            self.store.update(job.id, state="preparing", started_at=t0,
                              progress=Progress(stage="preparing", message="素材を準備中"))
            # GPU は 1 枚。image は 8188(Krea2)、それ以外は 8288(H3) の lane を確保（相手を /free）
            if self.broker is not None:
                self.broker.ensure("image" if job.kind == "image" else "video")
            if job.kind == "image":
                eta_min = len(image_jobs(p)) * KREA2_SEC_PER_IMAGE / 60.0
            else:
                shots = len(p.prompts) if job.kind == "long" else 1
                secs = p.clip_seconds if job.kind == "long" else p.seconds
                eta_min = float(self.core._h3_eta_min(job.kind, secs, shots, p.steps))

            def on_progress(elapsed):
                pct = min(95.0, (elapsed / max(1.0, eta_min * 60.0)) * 100.0)
                self.store.set_progress(job.id, pct=round(pct, 1), stage="running",
                                        elapsed_sec=round(elapsed, 1),
                                        eta_min=round(max(0.0, eta_min - elapsed / 60.0), 1))

            self.store.update(job.id, state="running",
                              progress=Progress(stage="running", message="生成中", eta_min=round(eta_min, 1)))
            with GPU_LOCK:          # 会話ターン中の生成と排他（GPU は 1 枚）
                out = self._dispatch(job, ev, on_progress)
            self.store.update(job.id, state="post", progress=Progress(pct=97, stage="post", message="仕上げ・計測中"))
            video = out.get("video_path")
            # long は out["clips"] が本数（int）＝クリップ別パスは返らない。list のときだけ採用する。
            _clips = out.get("clips")
            clips = _clips if isinstance(_clips, list) else []
            if job.kind == "image":
                _imgs = out.get("images") or []
                res = JobResult(
                    images=_imgs, seeds=out.get("seeds") or [],
                    failed=int(out.get("failed") or 0), notes=out.get("notes") or [],
                    seed=(out.get("seeds") or [None])[0],
                    elapsed=round(float(out.get("elapsed") or (time.time() - t0)), 1),
                    resolution=out.get("resolution"),
                    bytes=sum(self._size(x) or 0 for x in _imgs) or None,
                    prompt_submitted=out.get("prompt_submitted"))
            else:
                res = JobResult(
                    video=video, raw_video=out.get("raw_video_path"), seed=out.get("seed"),
                    elapsed=round(float(out.get("elapsed") or (time.time() - t0)), 1),
                    resolution=out.get("resolution"), session=out.get("session"),
                    duration=self._duration(video), bytes=self._size(video),
                    clips=clips, prompt_submitted=out.get("prompt_submitted"))
            self.store.update(job.id, state="done", finished_at=time.time(), result=res,
                              progress=Progress(pct=100, stage="done", message="完了",
                                                elapsed_sec=round(time.time() - t0, 1)))
        except self.core.H3Cancelled as e:
            self.store.update(job.id, state="cancelled", finished_at=time.time(), error=str(e)[:300],
                              progress=Progress(stage="cancelled", message="中断しました"))
        except Exception as e:
            tb = traceback.format_exc().strip().splitlines()[-3:]
            self.store.update(job.id, state="failed", finished_at=time.time(),
                              error=(str(e)[:600] + "\n" + "\n".join(tb))[:1200],
                              progress=Progress(stage="failed", message=str(e)[:200]))
        finally:
            self.cancels.pop(job.id, None)
            self.current = None
            if self.on_done is not None:
                try:
                    self.on_done(self.store.get(job.id))
                except Exception as e:
                    print(f"[worker] on_done フック失敗 {job.id}: {str(e)[:200]}")

    def _dispatch(self, job: Job, ev: threading.Event, on_progress) -> dict:
        p = job.params
        core = self.core
        prompt = compose_prompt(p)
        res = p.res or core.H3_DEFAULT_RES
        loras = ([{"file": l.file, "strength": l.strength} for l in p.loras] if p.loras is not None else None)
        shift_v = p.sigma_shift.video if p.sigma_shift else None
        shift_a = p.sigma_shift.audio if p.sigma_shift else None
        post = p and job.finishing and job.finishing.model_dump(exclude_none=True) or None
        common = dict(prompt=prompt, seconds=p.seconds, seed=p.seed, res=res, camera=p.camera,
                      session=p.session, steps=p.steps, loras=loras, act=p.act, intensity=p.intensity,
                      shift_video=shift_v, shift_audio=shift_a,
                      cancel=ev, on_progress=on_progress, postchain_opts=post)
        # Turbo の一時上書き（ワーカーは直列なので globals の一時変更が安全）
        saved_turbo = core.H3_TURBO
        if p.turbo is not None:
            core.H3_TURBO = bool(p.turbo)
        try:
            if job.kind == "image":
                return self._dispatch_image(job, ev)
            if job.kind == "t2v":
                return core.generate_h3_t2v(**common)
            if job.kind == "i2v":
                img = self.assets.path(p.image_asset)
                if not img:
                    raise RuntimeError(f"開始フレームの素材が見つかりません: {p.image_asset}")
                return core.generate_h3_i2v(img, **common)
            if job.kind == "r2v":
                imgs = [self.assets.path(a) for a in p.refs.images]
                if any(not x for x in imgs):
                    raise RuntimeError("参照画像の素材が見つかりません")
                mv = self.assets.path(p.refs.motion_video) if p.refs.motion_video else None
                va = self.assets.path(p.refs.voice_audio) if p.refs.voice_audio else None
                return core.generate_h3_ref2v(imgs, mv, va, **common)
            if job.kind == "long":
                img = self.assets.path(p.image_asset)
                if not img:
                    raise RuntimeError(f"開始フレームの素材が見つかりません: {p.image_asset}")
                # cancel は GpuWorker.cancel() が core._h3long_cancel[sid]=True にするので、その dict を渡す
                cf = getattr(core, "_h3long_cancel", {})
                _t0 = time.time()
                return core.generate_h3_longform(
                    img, p.prompts, seconds=int(p.clip_seconds), res=(p.res or core.H3_DEFAULT_RES),
                    seed=p.seed, camera=p.camera, session=p.session, steps=p.steps,
                    progress_cb=(lambda _m=None: on_progress(time.time() - _t0)), cancel_flag=cf,
                    act=p.act, intensity=p.intensity, mode=p.mode)
            raise RuntimeError(f"kind={job.kind} は未実装です")
        finally:
            core.H3_TURBO = saved_turbo

    # ---- Krea2 画像バッチ ---------------------------------------------------------
    def _dispatch_image(self, job: Job, ev: threading.Event) -> dict:
        """1 ジョブで N 枚。中断条件は bridge の実績値をそのまま移植する。

          * 初動で 2 連続失敗（成功 0 枚）／成功後は 3 連続失敗 で打ち切り
            → 同じエラーを 60 連投して GPU を 2 時間空回しした 2026-07-16 の事故の対策
          * 一過性（タイムアウト・接続断）は別勘定。5 連続でだけ打ち切る
            → 一過性でバッチ全体を落とさない
        """
        import requests as _rq
        from . import krea2_core as K

        p = job.params
        core = self.core
        K.set_output_dir(core.OUTPUT_BASE)   # gpu_broker が ComfyUI に渡す値と必ず同じにする
        ref = self.assets.path(p.image_asset) if p.image_asset else None
        ref_name = K._krea2_stage_ref_image(ref) if ref else None
        todo = image_jobs(p)
        total = len(todo)
        w, h = int(p.width or 1024), int(p.height or 1536)
        tuning = {**K._get_effective_tuning(0), **(p.tuning or {})}
        face = ([{"file": l.file, "trigger": None, "strength": l.strength} for l in p.loras]
                if p.loras is not None else K._krea2_channel_loras(0))
        user_text = p.user_text or ""
        allow_gloss = (K._krea2_user_wants_gloss(user_text or p.prompt)
                       if p.allow_gloss is None else bool(p.allow_gloss))

        images: list[str] = []
        seeds: list[int] = []
        notes: list[str] = []
        fail_streak = transient = failed = 0
        t0 = time.time()
        for i, one in enumerate(todo):
            if ev.is_set():
                raise core.H3Cancelled(f"中断しました（{len(images)}/{total} 枚まで生成済み）")
            self.store.set_progress(
                job.id, pct=round(i / total * 100.0, 1), stage="running",
                message=f"{i}/{total} 枚 完了", elapsed_sec=round(time.time() - t0, 1),
                eta_min=round(max(0.0, (total - i) * KREA2_SEC_PER_IMAGE / 60.0), 1))
            try:
                r = K.generate_krea2(
                    one, width=w, height=h, scene_type=p.scene_type, face_lora=face,
                    tuning=tuning, ckpt_override=(p.ckpt or K._get_krea2_checkpoint(0)),
                    allow_gloss=allow_gloss, user_text=user_text, ref_image_path=ref_name)
            except (_rq.exceptions.Timeout, _rq.exceptions.ConnectionError, TimeoutError) as e:
                transient += 1
                failed += 1
                notes.append(f"[{i + 1}/{total}] 一過性エラー: {str(e)[:140]}")
                if transient >= 5:
                    notes.append("一過性エラーが 5 連続したので中断しました")
                    break
                continue
            except Exception as e:
                fail_streak += 1
                failed += 1
                notes.append(f"[{i + 1}/{total}] 失敗: {str(e)[:220]}")
                if fail_streak >= (2 if not images else 3):
                    notes.append("同じ失敗が続いたので中断しました（全部落ちる条件のはずなので）")
                    break
                continue
            fail_streak = transient = 0
            images += list(r.get("files") or [])
            seeds.append(r.get("seed"))
            notes += krea2_notes(r)

        notes = _dedup(notes)
        if not images:
            raise RuntimeError("画像が 1 枚も生成できませんでした: "
                               + ("; ".join(notes[:3]) or "原因不明"))
        return {"images": images, "seeds": seeds, "failed": failed, "notes": notes,
                "elapsed": time.time() - t0, "resolution": f"{w}x{h}",
                "prompt_submitted": todo[0]}

    def _duration(self, path):
        try:
            return round(float(self.core._h3_probe_duration(path)), 2) if path else None
        except Exception:
            return None

    @staticmethod
    def _size(path):
        try:
            return os.path.getsize(path) if path else None
        except OSError:
            return None
