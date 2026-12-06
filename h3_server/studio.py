# -*- coding: utf-8 -*-
"""STUDIO MODE: 企画→台本→キャラ→声→動画→連結を段階確認で 1 作品にする。

このファイルは S1（企画＋台本）を担う:
  - Project の永続化と状態機械（data/projects/{pid}/project.json、原子書き込み）
  - Grok（xAI）に JSON だけを返させる planner / scriptwriter（h3_core の翻訳器と同じ拒否検出を流用）

GPU を使う段（キャラ=Krea2 / 声・動画=H3 / 連結）は S2 以降で runner を足す。ここは LLM と状態だけ。
"""
from __future__ import annotations

import json
import os
import re
import time
import uuid

from . import h3_core as core

STAGES = ["plan", "script", "character", "voice", "scenes", "assemble"]

# 企画文に含まれたら即拒否（未成年・実在人物）。h3 の会話レーンと同じ趣旨。
_AGE_NG = ("小学", "中学", "高校", "高生", "女子高", "jk", "ロリ", "幼", "児童", "未成年", "minor", "child",
           "teen ", "teenager", "underage", "loli", "schoolgirl", "elementary")


def guard_text(text: str) -> str | None:
    """拒否理由を返す（問題なければ None）。"""
    low = (text or "").lower()
    for w in _AGE_NG:
        if w in low:
            return f"この企画は受け付けられません（未成年を想起させる語: {w!r}）。設定を大人にしてください。"
    return None


# ---- LLM（Grok に JSON を返させる）----------------------------------------------------------
def _grok_json(system: str, user: str, tries: int = 3) -> dict:
    """Grok に JSON だけを返させる。```で囲まれても最初の { … } を拾う。拒否は例外。"""
    xk = core._secret("XAI_API_KEY")
    if not xk:
        raise RuntimeError("XAI_API_KEY が未設定です（企画・台本の生成に必要）")
    from openai import OpenAI
    client = OpenAI(api_key=xk, base_url="https://api.x.ai/v1")
    model = core._secret("GROK_MODEL", "grok-4.3")
    last = ""
    for _i in range(tries):
        rsp = client.chat.completions.create(
            model=model, max_tokens=4000, temperature=0.8,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}])
        txt = (rsp.choices[0].message.content or "").strip()
        last = txt
        if core._h3_looks_refusal(txt):
            raise RuntimeError("AI が生成を拒否しました。企画文の表現を変えてみてください。")
        m = re.search(r"\{.*\}", txt, re.DOTALL)
        if m:
            try:
                return json.loads(m.group(0))
            except json.JSONDecodeError:
                continue
    raise RuntimeError(f"AI が正しい JSON を返しませんでした（{tries} 回）: {last[:200]}")


_PLAN_SYSTEM = (
    "You are an adult-video planner. All performers are fictional adults aged 18+. "
    "Given a one-line concept, output a JSON plan ONLY (no prose, no code fences). Schema:\n"
    '{"title": str(JP short), "logline": str(JP one sentence),\n'
    ' "character": {"name": str(JP), "age": int(>=18), "look_ja": str,\n'
    '   "look_en": str(a Krea2 image prompt: face, hair, body, outfit — English, photoreal),\n'
    '   "voice_en": str(age/gender/on-screen/pitch/timbre/pace, e.g. "an adult Japanese woman, soft clear voice, on-screen")},\n'
    ' "scenes": [ {"n": int, "title": str(JP), "kind": "talk"|"action",\n'
    '   "location_en": str, "time_of_day": str, "act": null|one of '
    "[foreplay,oral,cunnilingus,sex,back,cowgirl,climax],\n"
    '   "intensity": null|"soft"|"normal"|"strong", "duration_sec": int(30..60), "summary_ja": str} ] }\n'
    "Rules: 4 to 6 scenes. Scene 1 must be kind=talk (a clothed setup with a spoken line). "
    "Put 1-2 talk scenes total (setup and a mid-point beat); the rest are kind=action with an act. "
    "talk scenes have act=null. action scenes must set act and intensity. "
    "Keep it a continuous story with one recurring character. Everyone is an adult."
)


def propose_plan(concept: str, mood: str = "") -> dict:
    g = guard_text(concept + " " + mood)
    if g:
        raise RuntimeError(g)
    user = f"企画（一行）: {concept}\n雰囲気/ジャンル: {mood or '指定なし'}\n上記から JSON プランを作ってください。"
    plan = _grok_json(_PLAN_SYSTEM, user)
    # 最低限の整形（欠けても後段が落ちないように）
    plan.setdefault("title", concept[:20])
    plan.setdefault("scenes", [])
    for i, sc in enumerate(plan["scenes"], 1):
        sc.setdefault("n", i)
        sc["kind"] = "talk" if sc.get("kind") == "talk" else ("action" if sc.get("kind") == "action" else ("talk" if i == 1 else "action"))
        sc["duration_sec"] = max(15, min(90, int(sc.get("duration_sec") or 45)))
        if sc["kind"] == "action" and sc.get("act") not in core.H3_ACT_PRESETS:
            sc["act"] = "sex"
        if sc["kind"] == "talk":
            sc["act"] = None
    return plan


_SCRIPT_SYSTEM = (
    "You are an adult-video script writer. All performers are fictional adults 18+. "
    "Given one scene of a plan, output JSON ONLY describing the clips that make up the scene. Schema:\n"
    '{"clips": [ {"prompt_en": str(2-4 English sentences: who, body motion, camera, light — '
    "photoreal, present tense, no on-screen text, no quotation marks),\n"
    '   "dialogue_ja": null|str(a short Japanese spoken line, <= 12 Japanese characters),\n'
    '   "sound_en": str(ambient and non-verbal human sounds)} ] }\n'
    "Rules: for kind=talk produce 3 to 5 clips of ~6 seconds, most with a dialogue_ja line, clothed. "
    "For kind=action produce ceil(duration/15) clips of ~15 seconds, dialogue_ja usually null "
    "(non-verbal moans belong in sound_en), matching the given act. "
    "Keep the same character throughout. Camera stays mostly locked. Adults only."
)


def propose_script(plan: dict, scene: dict) -> dict:
    ch = plan.get("character", {})
    act = scene.get("act")
    act_body = (core.H3_ACT_PRESETS.get(act, {}) or {}).get("body_en", "") if act else ""
    user = (
        f"作品: {plan.get('title')} / {plan.get('logline', '')}\n"
        f"キャラ: {ch.get('look_en', '')} / 声: {ch.get('voice_en', '')}\n"
        f"シーン {scene.get('n')}: {scene.get('title')} kind={scene.get('kind')} "
        f"場所={scene.get('location_en')} 時間={scene.get('time_of_day')} "
        f"act={act or 'なし'} intensity={scene.get('intensity') or 'normal'} 長さ={scene.get('duration_sec')}秒\n"
        f"要約: {scene.get('summary_ja', '')}\n"
        + (f"この act の標準動作: {act_body}\n" if act_body else "")
        + "このシーンのクリップ列を JSON で作ってください。"
    )
    out = _grok_json(_SCRIPT_SYSTEM, user)
    clips = out.get("clips") or []
    # 台詞は 12 文字に丸める（H3 の 5 秒 ≒ 10-15 文字制約）
    for c in clips:
        d = c.get("dialogue_ja")
        if isinstance(d, str):
            d = d.strip()
            c["dialogue_ja"] = (d[:12] if d else None)
        else:
            c["dialogue_ja"] = None
    out["clips"] = clips
    return out


# ---- Project の永続化と状態機械 ------------------------------------------------------------
class ProjectStore:
    def __init__(self, root: str):
        self.root = root
        os.makedirs(root, exist_ok=True)
        import threading
        self.lock = threading.RLock()
        # GPU 段のインフラ（server.py が bind で差す）。未 bind なら S1（企画・台本）だけ動く。
        self.store = self.worker = self.assets = None
        self._idx: dict[str, tuple[str, str]] = {}   # job_id -> (pid, stage)

    def _dir(self, pid: str) -> str:
        return os.path.join(self.root, pid)

    def _path(self, pid: str) -> str:
        return os.path.join(self._dir(pid), "project.json")

    def _blank_stage(self) -> dict:
        return {"status": "locked", "ai": None, "user": None, "jobs": [], "error": None}

    def create(self, concept: str, mood: str = "") -> dict:
        pid = time.strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:5]
        os.makedirs(self._dir(pid), exist_ok=True)
        proj = {
            "pid": pid, "concept": concept, "mood": mood,
            "created_at": time.time(), "updated_at": time.time(),
            "title": concept[:24], "stage": "plan",
            "stages": {s: self._blank_stage() for s in STAGES},
            "assets": {},   # name -> 相対パス（identity.png, voice_ref.wav, scene_{n}.mp4, master.mp4 …）
        }
        proj["stages"]["plan"]["status"] = "draft"   # 最初の段だけ開く
        self.save(proj)
        return proj

    def save(self, proj: dict):
        proj["updated_at"] = time.time()
        p = self._path(proj["pid"])
        tmp = p + f".{os.getpid()}.tmp"
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            json.dump(proj, f, ensure_ascii=False, indent=1)
        os.replace(tmp, p)

    def get(self, pid: str) -> dict | None:
        p = self._path(pid)
        if not os.path.exists(p):
            return None
        try:
            with open(p, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return None

    def list(self, limit: int = 50) -> list[dict]:
        out = []
        for d in os.listdir(self.root):
            proj = self.get(d)
            if proj:
                out.append({k: proj[k] for k in ("pid", "concept", "title", "stage", "created_at", "updated_at")})
        out.sort(key=lambda x: x["created_at"], reverse=True)
        return out[:limit]

    def delete(self, pid: str) -> bool:
        import shutil
        d = self._dir(pid)
        if not os.path.isdir(d) or os.path.abspath(d) == os.path.abspath(self.root):
            return False
        # 念のため projects 配下だけ消す
        if os.path.commonpath([os.path.abspath(d), os.path.abspath(self.root)]) != os.path.abspath(self.root):
            return False
        shutil.rmtree(d, ignore_errors=True)
        return True

    # ---- 段の遷移 --------------------------------------------------------------
    def propose(self, pid: str, stage: str) -> dict:
        proj = self.get(pid)
        if proj is None:
            raise KeyError("no project")
        st = proj["stages"][stage]
        if st["status"] == "locked":
            raise RuntimeError(f"段 {stage} はまだ開いていません（前の段を承認してください）")
        if stage == "plan":
            st["ai"] = propose_plan(proj["concept"], proj.get("mood", ""))
            proj["title"] = st["ai"].get("title") or proj["title"]
        elif stage == "script":
            plan = self._approved(proj, "plan")
            scripts = []
            for scene in plan.get("scenes", []):
                scripts.append({"n": scene["n"], "kind": scene["kind"], **propose_script(plan, scene)})
            st["ai"] = {"scenes": scripts}
        else:
            raise RuntimeError(f"段 {stage} の AI 提案は S2 以降で実装します")
        st["status"] = "draft"
        st["error"] = None
        self.save(proj)
        return proj

    def edit(self, pid: str, stage: str, user_value: dict) -> dict:
        proj = self.get(pid)
        if proj is None:
            raise KeyError("no project")
        proj["stages"][stage]["user"] = user_value
        self.save(proj)
        return proj

    def approve(self, pid: str, stage: str) -> dict:
        proj = self.get(pid)
        if proj is None:
            raise KeyError("no project")
        st = proj["stages"][stage]
        if stage in ("plan", "script"):
            # LLM 段: AI 案か編集後がないと承認できない
            if st.get("user") is None and st.get("ai") is None:
                raise RuntimeError("承認するものがありません（先に AI 案を出すか編集してください）")
        else:
            # GPU 段: run で生成して draft/done まで来ていること（成果物は scene_videos 等に入る）
            if st.get("status") not in ("draft", "done", "approved"):
                raise RuntimeError(f"段 {stage} はまだ完了していません（run で生成してから承認してください）")
        st["status"] = "approved"
        # 次の段を開き、その先は draft に戻す（承認済みを作り直したら下流はやり直し）
        idx = STAGES.index(stage)
        for j, s in enumerate(STAGES):
            if j == idx + 1 and proj["stages"][s]["status"] == "locked":
                proj["stages"][s]["status"] = "draft"
            if j > idx + 1:
                proj["stages"][s]["status"] = "locked"
                proj["stages"][s]["ai"] = None
                proj["stages"][s]["user"] = None
        proj["stage"] = STAGES[min(idx + 1, len(STAGES) - 1)]
        self.save(proj)
        return proj

    @staticmethod
    def _approved(proj: dict, stage: str) -> dict:
        st = proj["stages"][stage]
        return st.get("user") or st.get("ai") or {}

    # ============================================================================
    # GPU 段（S4）: キャラ=Krea2 / 声・動画=H3 / 連結=ffmpeg
    # jobs.py の GpuWorker にジョブを流し、on_job_done で成果物を回収して段を進める。
    # ============================================================================
    _TERMINAL = ("done", "failed", "cancelled")

    def bind(self, store, worker, assets):
        """server.py から GPU インフラを差す。既存の作品の job_roles から索引を復元する。"""
        self.store, self.worker, self.assets = store, worker, assets
        worker.on_done = self.on_job_done
        self._idx = {}
        for pid in os.listdir(self.root):
            proj = self.get(pid)
            if not proj:
                continue
            for stage, st in proj.get("stages", {}).items():
                for jid in (st.get("job_roles") or {}):
                    self._idx[jid] = (pid, stage)

    def _bound(self):
        if self.worker is None or self.store is None or self.assets is None:
            raise RuntimeError("この段は GPU が要ります（サーバーが画像/動画レーンを持っていません）")

    def _ffmpeg(self):
        core2 = core
        d = getattr(core2, "_H3_FFMPEG_DIR", None)
        ff = os.path.join(d, "ffmpeg.exe") if d and os.path.exists(os.path.join(d, "ffmpeg.exe")) else "ffmpeg"
        fp = ff.replace("ffmpeg.exe", "ffprobe.exe") if ff.endswith("ffmpeg.exe") else "ffprobe"
        return ff, fp

    def _register_asset(self, path: str) -> str | None:
        """生成物（画像/動画/音声）を AssetStore に入れて id を返す（img2img/参照/連結の入力に使える）。"""
        if not path or not os.path.exists(path):
            return None
        with open(path, "rb") as f:
            meta = self.assets.put(os.path.basename(path), f.read())
        return meta.get("id")

    def _proj_file(self, pid: str, name: str) -> str:
        return os.path.join(self._dir(pid), name)

    def _mk_job(self, proj: dict, stage: str, kind: str, params, role: str, scene=None, tag: str = "") -> str:
        from .models import JobCreate
        pid = proj["pid"]
        label = f"studio:{pid}:{stage}:{role}" + (f":{scene}" if scene is not None else "") + (f":{tag}" if tag else "")
        job = self.store.create(JobCreate(kind=kind, params=params, label=label),
                                backend=getattr(self.worker, "backend", "pc"))
        st = proj["stages"][stage]
        st.setdefault("jobs", []).append(job.id)
        st.setdefault("job_roles", {})[job.id] = {"role": role, "scene": scene, "tag": tag}
        self._idx[job.id] = (pid, stage)
        return job.id

    def _job_state(self, jid: str) -> str:
        j = self.store.get(jid)
        return j.state if j else "missing"

    def _all_terminal(self, jids: list[str]) -> bool:
        return all(self._job_state(j) in (self._TERMINAL + ("missing",)) for j in jids) if jids else True

    # ---- 段の起動 --------------------------------------------------------------
    def run(self, pid: str, stage: str) -> dict:
        if stage == "assemble":
            return self.run_assemble(pid)
        self._bound()
        with self.lock:
            proj = self.get(pid)
            if proj is None:
                raise KeyError("no project")
            if proj["stages"][stage]["status"] == "locked":
                raise RuntimeError(f"段 {stage} はまだ開いていません")
            submit = {"character": self._run_character, "voice": self._run_voice,
                      "scenes": self._run_scenes}.get(stage)
            if submit is None:
                raise RuntimeError(f"段 {stage} は run で起動できません（propose を使ってください）")
            jids = submit(proj)
            proj["stages"][stage]["status"] = "running"
            proj["stages"][stage]["error"] = None
            self.save(proj)
        for j in jids:
            self.worker.submit(j)
        return self.get(pid)

    def _run_character(self, proj: dict) -> list[str]:
        from .models import GenParams
        from . import krea2_core
        plan = self._approved(proj, "plan")
        ch = plan.get("character", {}) or {}
        look = ch.get("look_en") or ch.get("look_ja") or proj["concept"]
        base = (f"{look}, portrait bust shot, upper body, front view, looking at camera, "
                "plain neutral studio background")
        st = proj["stages"]["character"]
        st["jobs"], st["job_roles"], st["ai"] = [], {}, {"candidates": [], "_cand": {}}
        jids = []
        for i in range(3):
            gp = GenParams(prompt=base, width=768, height=1024, steps=12, seed=1000 + i,
                           ckpt=krea2_core.CKPT_CLEAN, session=f"{proj['pid']}_face")
            jids.append(self._mk_job(proj, "character", "image", gp, role="face", scene=i))
        return jids

    def _run_voice(self, proj: dict) -> list[str]:
        from .models import GenParams, Dialogue, Refs
        plan = self._approved(proj, "plan")
        script = self._approved(proj, "script")
        ch = plan.get("character", {}) or {}
        identity = self._approved(proj, "character").get("identity_asset") or proj.get("identity_asset")
        st = proj["stages"]["voice"]
        st["jobs"], st["job_roles"] = [], {}
        # 台詞のある talk クリップを 1 本探す
        talk_clip = None
        for s in (script.get("scenes") or []):
            if s.get("kind") == "talk":
                for c in (s.get("clips") or []):
                    if c.get("dialogue_ja"):
                        talk_clip = c
                        break
            if talk_clip:
                break
        if not talk_clip or not identity:
            # 声段はスキップ（台詞シーンが無い / 顔未確定）。承認だけで次へ進めるよう draft のまま。
            st["ai"] = {"skipped": True, "reason": "台詞のある会話シーンが無いか、顔が未確定です"}
            st["status"] = "draft"
            return []
        gp = GenParams(prompt=talk_clip.get("prompt_en", ""),
                       dialogue=Dialogue(text_ja=talk_clip["dialogue_ja"], voice=ch.get("voice_en", "")),
                       seconds=6.0, refs=Refs(images=[identity]), session=f"{proj['pid']}_voice")
        jid = self._mk_job(proj, "voice", "r2v", gp, role="voice")
        st["ai"] = {"video_job": jid}
        return [jid]

    def _run_scenes(self, proj: dict) -> list[str]:
        from .models import GenParams
        from . import krea2_core
        plan = self._approved(proj, "plan")
        script = self._approved(proj, "script")
        ch = plan.get("character", {}) or {}
        look = ch.get("look_en", "")
        identity = self._approved(proj, "character").get("identity_asset") or proj.get("identity_asset")
        if not identity:
            raise RuntimeError("先にキャラ段で顔を選んで承認してください")
        clips_by_n = {s.get("n"): (s.get("clips") or []) for s in (script.get("scenes") or [])}
        st = proj["stages"]["scenes"]
        st["jobs"], st["job_roles"] = [], {}
        proj["scene_plan"] = {}
        jids = []
        for scene in (plan.get("scenes") or []):
            n = scene["n"]
            clips = clips_by_n.get(n) or [{"prompt_en": scene.get("summary_ja", ""), "dialogue_ja": None, "sound_en": ""}]
            sp = {"kind": scene.get("kind", "action"), "status": "frame", "frame_asset": None,
                  "frame_job": None, "video_jobs": [], "clip_map": {}, "video": None,
                  "act": scene.get("act"), "intensity": scene.get("intensity"),
                  "clips_spec": clips, "voice_en": ch.get("voice_en", "")}
            proj["scene_plan"][str(n)] = sp
            fprompt = ", ".join(x for x in [look, scene.get("location_en", ""), scene.get("time_of_day", ""),
                                            "full body, cinematic composition"] if x)
            gp = GenParams(prompt=fprompt, image_asset=identity, width=768, height=1024, steps=12,
                           ckpt=krea2_core.CKPT_CLEAN, ref_denoise=0.55, session=f"{proj['pid']}_frame{n}")
            jid = self._mk_job(proj, "scenes", "image", gp, role="frame", scene=n)
            sp["frame_job"] = jid
            jids.append(jid)
        return jids

    def run_assemble(self, pid: str) -> dict:
        """全シーン動画を順に連結 → タイトルカード → master.mp4 / cover.jpg（ffmpeg のみ・GPU 不要）。"""
        from . import h3_edit
        with self.lock:
            proj = self.get(pid)
        if proj is None:
            raise KeyError("no project")
        if proj["stages"]["assemble"]["status"] == "locked":
            raise RuntimeError("連結段はまだ開いていません")
        sv = proj.get("scene_videos") or {}
        ordered = [sv[str(n)] for n in sorted((int(k) for k in sv), )] if sv else []
        ordered = [p for p in ordered if p and os.path.exists(p)]
        if not ordered:
            raise RuntimeError("連結できるシーン動画がありません（動画段を完了してください）")
        ff, fp = self._ffmpeg()
        joined = self._proj_file(pid, "_joined.mp4")
        h3_edit.concat(ff, fp, ordered, joined)
        master = self._proj_file(pid, "master.mp4")
        title = proj.get("title") or self._approved(proj, "plan").get("title") or proj["concept"]
        h3_edit.title_card(ff, fp, joined, master, title)
        cover = self._proj_file(pid, "cover.jpg")
        h3_edit.poster(ff, master, cover)
        try:
            os.remove(joined)
        except OSError:
            pass
        with self.lock:
            proj = self.get(pid)
            proj["assets"]["master"] = "master.mp4"
            proj["assets"]["cover"] = "cover.jpg"
            proj["master"] = master
            proj["stages"]["assemble"]["status"] = "done"
            self.save(proj)
        return self.get(pid)

    # ---- 成果物の回収（ワーカースレッドから呼ばれる）--------------------------------
    def on_job_done(self, job):
        if job is None:
            return
        loc = self._idx.get(job.id)
        if not loc:
            return
        pid, stage = loc
        with self.lock:
            proj = self.get(pid)
            if proj is None:
                return
            role = (proj["stages"][stage].get("job_roles") or {}).get(job.id, {}).get("role")
            try:
                if stage == "character":
                    self._collect_character(proj, job, role)
                elif stage == "voice":
                    self._collect_voice(proj, job)
                elif stage == "scenes":
                    self._collect_scenes(proj, job, role)
            except Exception as e:
                proj["stages"][stage]["error"] = str(e)[:300]
            self.save(proj)

    @staticmethod
    def _out_path(job):
        """ジョブの成果物 1 本のパス。動画は result.video、画像は result.images[0]。

        画像は 1 ジョブ N 枚のバッチになった（2026-09-18）ので video には入らない。
        STUDIO が使う画像ジョブは常に 1 枚なので先頭を取る。
        """
        r = getattr(job, "result", None)
        if not r:
            return None
        if job.kind == "image":
            return (r.images or [None])[0]
        return r.video

    def _collect_character(self, proj, job, role):
        st = proj["stages"]["character"]
        info = st["job_roles"].get(job.id, {})
        idx = info.get("scene")
        _out = self._out_path(job)
        if job.state == "done" and _out:
            aid = self._register_asset(_out)
            if aid:
                st["ai"].setdefault("_cand", {})[str(idx)] = aid
        else:
            st.setdefault("errors", []).append(f"face{idx}: {job.error or job.state}")
        if self._all_terminal(st.get("jobs", [])):
            cand = st.get("ai", {}).get("_cand", {})
            st["ai"]["candidates"] = [cand[k] for k in sorted(cand, key=lambda x: int(x))]
            st["status"] = "draft"   # ユーザーが 1 枚選ぶ（edit で identity_asset を入れる）

    def _collect_voice(self, proj, job):
        from . import h3_edit
        st = proj["stages"]["voice"]
        if job.state == "done" and job.result and job.result.video:
            ff, _ = self._ffmpeg()
            wav = self._proj_file(proj["pid"], "voice_ref.wav")
            h3_edit.extract_audio(ff, job.result.video, wav)
            proj["assets"]["voice_ref"] = "voice_ref.wav"
            proj["voice_ref_asset"] = self._register_asset(wav)
            st["status"] = "draft"   # ユーザーが 1 本聴いて OK/やり直し
        else:
            st["status"] = "failed"
            st["error"] = job.error or job.state

    def _collect_scenes(self, proj, job, role):
        from .models import GenParams, Dialogue, Refs
        st = proj["stages"]["scenes"]
        info = st["job_roles"].get(job.id, {})
        n = info.get("scene")
        sp = (proj.get("scene_plan") or {}).get(str(n))
        if sp is None:
            return
        if role == "frame":
            _out = self._out_path(job)
            if job.state == "done" and _out:
                sp["frame_asset"] = self._register_asset(_out)
                self._submit_scene_video(proj, n, sp)
            else:
                sp["status"] = "failed"
                sp["error"] = job.error or job.state
        elif role == "video":
            if job.state == "done" and job.result and job.result.video:
                sp["clip_map"][job.id] = job.result.video
            else:
                sp.setdefault("errors", []).append(f"{job.id}: {job.error or job.state}")
            if self._all_terminal(sp.get("video_jobs", [])):
                self._finish_scene(proj, n, sp)
        self._maybe_finish_scenes_stage(proj)

    def _submit_scene_video(self, proj, n, sp):
        """frame が出来たら、その scene の動画ジョブ（action=long / talk=r2v クリップ列）を投げる。"""
        from .models import GenParams, Dialogue, Refs
        pid = proj["pid"]
        frame = sp.get("frame_asset")
        clips = sp.get("clips_spec") or []
        newjids = []
        if sp["kind"] == "action":
            prompts = [c.get("prompt_en") for c in clips if c.get("prompt_en")] or [""]
            gp = GenParams(image_asset=frame, prompts=prompts, clip_seconds=15.0, mode="chain",
                           seconds=15.0, act=sp.get("act"), intensity=sp.get("intensity"),
                           session=f"{pid}_s{n}")
            newjids.append(self._mk_job(proj, "scenes", "long", gp, role="video", scene=n, tag="a"))
        else:  # talk: 台詞つき R2V を最大 4 クリップ、identity は frame にする（同じ場所で撮る）
            voice_ref = proj.get("voice_ref_asset")
            for ci, c in enumerate(clips[:4]):
                dlg = c.get("dialogue_ja")
                gp = GenParams(prompt=c.get("prompt_en", ""),
                               dialogue=Dialogue(text_ja=dlg, voice=sp.get("voice_en", "")) if dlg else None,
                               seconds=6.0,
                               refs=Refs(images=[frame], voice_audio=voice_ref),
                               session=f"{pid}_s{n}c{ci}")
                newjids.append(self._mk_job(proj, "scenes", "r2v", gp, role="video", scene=n, tag=f"c{ci}"))
        sp["video_jobs"] = newjids
        sp["status"] = "video"
        for j in newjids:
            self.worker.submit(j)

    def _finish_scene(self, proj, n, sp):
        from . import h3_edit
        ordered = [sp["clip_map"][j] for j in sp.get("video_jobs", []) if sp["clip_map"].get(j)]
        ordered = [p for p in ordered if p and os.path.exists(p)]
        if not ordered:
            sp["status"] = "failed"
            return
        ff, fp = self._ffmpeg()
        out = self._proj_file(proj["pid"], f"scene_{n}.mp4")
        h3_edit.concat(ff, fp, ordered, out)
        proj.setdefault("scene_videos", {})[str(n)] = out
        sp["video"] = out
        sp["status"] = "done"

    def _maybe_finish_scenes_stage(self, proj):
        plan_scenes = [str(s["n"]) for s in (self._approved(proj, "plan").get("scenes") or [])]
        sps = proj.get("scene_plan") or {}
        if plan_scenes and all(sps.get(k, {}).get("status") in ("done", "failed") for k in plan_scenes):
            done_n = sum(1 for k in plan_scenes if sps.get(k, {}).get("status") == "done")
            proj["stages"]["scenes"]["status"] = "draft" if done_n else "failed"
