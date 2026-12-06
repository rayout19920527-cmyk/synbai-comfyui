# -*- coding: utf-8 -*-
"""STUDIO S4（キャラ→声→動画→連結）の状態機械を、偽ワーカー（GPU を使わず出力を捏造）で検証する。

本物の JobStore / AssetStore / ProjectStore / h3_edit（実 ffmpeg）を使い、GPU 生成だけを差し替える。
検証: 顔 3 候補が集まる／声段で voice_ref.wav が抽出・登録される／動画段が frame→video→concat と進む
（action=long / talk=r2v クリップ列）／連結段で master.mp4 と cover.jpg が出る。
"""
import os
import sys
import subprocess
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

# ffmpeg（実体）。無ければスキップ。
FF = "C:/synbai_h3/bin/ffmpeg.exe" if os.path.exists("C:/synbai_h3/bin/ffmpeg.exe") else "ffmpeg"
FP = FF.replace("ffmpeg.exe", "ffprobe.exe") if FF.endswith("ffmpeg.exe") else "ffprobe"

os.environ.setdefault("SYNBAI_H3_ROOT", "C:/synbai_h3")

from h3_server import h3_core as core   # noqa: E402
from h3_server.jobs import JobStore     # noqa: E402
from h3_server.assets import AssetStore  # noqa: E402
from h3_server.models import JobResult   # noqa: E402
from h3_server import studio             # noqa: E402

FAILS = []


def ck(name, cond):
    print(("  OK  " if cond else "  NG  ") + name)
    if not cond:
        FAILS.append(name)


def _mk_mp4(path, secs=2, hz=440):
    subprocess.run([FF, "-y", "-v", "error", "-f", "lavfi", "-i",
                    f"testsrc=size=640x480:rate=24:duration={secs}", "-f", "lavfi", "-i",
                    f"sine=frequency={hz}:duration={secs}", "-c:v", "libx264", "-pix_fmt",
                    "yuv420p", "-t", str(secs), "-c:a", "aac", "-shortest", path], check=True,
                   capture_output=True)
    return path


class FakeWorker:
    """本物の GpuWorker と同じ契約: submit はキューに積むだけ。drain で 1 本ずつ done にして on_done を呼ぶ。
    実 GpuWorker は別スレッドで submit 後に処理するので on_job_done の再入は起きない。drain もそれを守る
    （現在の on_job_done が返ってから次の job を処理する＝frame の save を video の save が上書きしない）。"""

    backend = "pc"

    def __init__(self, store, tmp):
        self.store = store
        self.tmp = tmp
        self.on_done = None
        self.q = []
        self.n = 0
        self._mp4 = _mk_mp4(os.path.join(tmp, "clip.mp4"))

    def submit(self, jid):
        self.q.append(jid)

    def _fake_output(self, job):
        self.n += 1
        if job.kind == "image":
            # 顔候補は id を分けたいので job 固有の中身にする（PIL は失敗するが assets.put は通る）
            p = os.path.join(self.tmp, f"img_{job.id}.png")
            with open(p, "wb") as f:
                f.write(b"PNGFAKE-" + job.id.encode() + b"-" + str(self.n).encode())
            return p
        return self._mp4   # r2v / long は有効な mp4（extract_audio / concat が実際に走る）

    def drain(self, limit=200):
        steps = 0
        while self.q and steps < limit:
            steps += 1
            jid = self.q.pop(0)
            job = self.store.get(jid)
            if job is None:
                continue
            out = self._fake_output(job)
            # kind=image は 1 ジョブ N 枚のバッチになったので result.images に入る（video ではない）。
            # 本物の GpuWorker._run と同じ入れ方にしておく（ここがズレると STUDIO の回収が嘘の緑になる）。
            if job.kind == "image":
                res = JobResult(images=[out], seeds=[job.params.seed], resolution="640x480")
            else:
                res = JobResult(video=out, seed=job.params.seed, resolution="640x480")
            self.store.update(jid, state="done", result=res)
            if self.on_done:
                self.on_done(self.store.get(jid))


FAKE_PLAN = {
    "title": "オフィスの秘密", "logline": "上司と部下の夜",
    "character": {"name": "あや", "age": 24,
                  "look_en": "a 24-year-old japanese woman, black long hair, office blouse",
                  "voice_en": "an adult japanese woman, soft clear voice, on-screen"},
    "scenes": [
        {"n": 1, "kind": "talk", "location_en": "office at night", "time_of_day": "night",
         "act": None, "intensity": None, "duration_sec": 30, "summary_ja": "残業の二人"},
        {"n": 2, "kind": "action", "location_en": "office desk", "time_of_day": "night",
         "act": "sex", "intensity": "normal", "duration_sec": 45, "summary_ja": "本編"},
    ],
}
FAKE_SCRIPT = {"scenes": [
    {"n": 1, "kind": "talk", "clips": [
        {"prompt_en": "she looks at him and smiles", "dialogue_ja": "まだ帰らないの？", "sound_en": "room tone"},
        {"prompt_en": "she steps closer", "dialogue_ja": "ねえ", "sound_en": "room tone"}]},
    {"n": 2, "kind": "action", "clips": [
        {"prompt_en": "clip a on the desk", "dialogue_ja": None, "sound_en": "moans"},
        {"prompt_en": "clip b", "dialogue_ja": None, "sound_en": "moans"}]},
]}


def main():
    tmp = tempfile.mkdtemp(prefix="studio_gpu_")
    store = JobStore(os.path.join(tmp, "jobs"), loop=None)
    assets = AssetStore(os.path.join(tmp, "assets"), ffmpeg=FF, ffprobe=FP)
    ps = studio.ProjectStore(os.path.join(tmp, "projects"))
    worker = FakeWorker(store, tmp)
    # h3_edit が拾う ffmpeg を実体に固定（core._H3_FFMPEG_DIR に依らずテストを回す）
    core._H3_FFMPEG_DIR = os.path.dirname(FF) if FF.endswith(".exe") else None
    ps.bind(store, worker, assets)

    print("=" * 70)
    print("[U] STUDIO S4 GPU 段（偽ワーカー・実 ffmpeg）")
    print("=" * 70)

    # --- 企画・台本を（Grok を使わず）承認済みにする ---
    proj = ps.create("オフィスで上司と部下")
    pid = proj["pid"]
    ps.edit(pid, "plan", FAKE_PLAN)
    ps.approve(pid, "plan")
    ps.edit(pid, "script", FAKE_SCRIPT)
    ps.approve(pid, "script")
    proj = ps.get(pid)
    ck("U1 script 承認で character が開く", proj["stages"]["character"]["status"] == "draft")

    # --- キャラ: 3 顔候補 ---
    ps.run(pid, "character")
    proj = ps.get(pid)
    ck("U2 character が running・3 ジョブ", proj["stages"]["character"]["status"] == "running"
       and len(proj["stages"]["character"]["jobs"]) == 3)
    worker.drain()
    proj = ps.get(pid)
    cand = proj["stages"]["character"]["ai"].get("candidates", [])
    ck("U3 顔候補が 3 件・重複なし", len(cand) == 3 and len(set(cand)) == 3)
    ck("U4 候補は実在アセット", all(assets.get(a) for a in cand))
    ck("U5 全ジョブ done で character は draft に戻る", proj["stages"]["character"]["status"] == "draft")

    # --- 顔を選んで承認 ---
    ps.edit(pid, "character", {"identity_asset": cand[1]})
    ps.approve(pid, "character")
    proj = ps.get(pid)
    ck("U6 character 承認で voice が開く", proj["stages"]["voice"]["status"] == "draft")

    # --- 声: talk 台詞クリップ 1 本 → voice_ref.wav ---
    ps.run(pid, "voice")
    proj = ps.get(pid)
    ck("U7 voice が 1 ジョブ（r2v）", len(proj["stages"]["voice"]["jobs"]) == 1
       and store.get(proj["stages"]["voice"]["jobs"][0]).kind == "r2v")
    worker.drain()
    proj = ps.get(pid)
    vref = ps._proj_file(pid, "voice_ref.wav")
    ck("U8 voice_ref.wav が抽出された", os.path.exists(vref) and os.path.getsize(vref) > 1000)
    ck("U9 voice_ref がアセット登録", bool(proj.get("voice_ref_asset")) and bool(assets.get(proj["voice_ref_asset"])))
    ck("U10 voice が draft（ユーザー確認待ち）", proj["stages"]["voice"]["status"] == "draft")

    ps.approve(pid, "voice")
    proj = ps.get(pid)
    ck("U11 voice 承認で scenes が開く", proj["stages"]["scenes"]["status"] == "draft")

    # --- 動画: 各シーン frame→video→concat ---
    ps.run(pid, "scenes")
    proj = ps.get(pid)
    sp = proj["scene_plan"]
    ck("U12 2 シーンの scene_plan・各 frame ジョブ", len(sp) == 2
       and all(sp[k]["frame_job"] for k in sp))
    # frame ジョブが image であることを確認（video ジョブはまだ）
    frame_jobs = [sp[k]["frame_job"] for k in sp]
    ck("U13 frame ジョブは image kind", all(store.get(j).kind == "image" for j in frame_jobs))
    worker.drain()
    proj = ps.get(pid)
    sp = proj["scene_plan"]
    # talk(1) は r2v クリップ 2 本、action(2) は long 1 本
    vj1 = sp["1"]["video_jobs"]
    vj2 = sp["2"]["video_jobs"]
    ck("U14 talk は r2v クリップ列", len(vj1) == 2 and all(store.get(j).kind == "r2v" for j in vj1))
    ck("U15 action は long 1 本", len(vj2) == 1 and store.get(vj2[0]).kind == "long")
    ck("U16 両シーンが done", sp["1"]["status"] == "done" and sp["2"]["status"] == "done")
    sv = proj.get("scene_videos", {})
    ck("U17 scene_1/2.mp4 が生成", os.path.exists(sv.get("1", "")) and os.path.exists(sv.get("2", "")))
    ck("U18 scenes 段が draft に", proj["stages"]["scenes"]["status"] == "draft")

    # talk の r2v が声参照（voice_ref_asset）を持っていること（参照の配線）
    r2v_params = store.get(vj1[0]).params
    ck("U19 r2v talk が声参照を渡している", r2v_params.refs is not None
       and r2v_params.refs.voice_audio == proj.get("voice_ref_asset"))
    ck("U20 action long が開始フレームを持つ", store.get(vj2[0]).params.image_asset == sp["2"]["frame_asset"])

    # --- 連結 ---
    ps.approve(pid, "scenes")
    proj = ps.run_assemble(pid)
    master = ps._proj_file(pid, "master.mp4")
    cover = ps._proj_file(pid, "cover.jpg")
    ck("U21 master.mp4 が出来る", os.path.exists(master) and os.path.getsize(master) > 1000)
    ck("U22 cover.jpg が出来る", os.path.exists(cover))
    ck("U23 assemble 段が done", proj["stages"]["assemble"]["status"] == "done")
    # master は 2 シーン + タイトルカード ぶんの長さ（各 ~2s×?＋2.5s）
    dur = None
    try:
        r = subprocess.run([FP, "-v", "error", "-show_entries", "format=duration", "-of",
                            "default=nw=1:nk=1", master], capture_output=True, text=True)
        dur = float((r.stdout or "0").strip())
    except Exception:
        pass
    ck("U24 master にタイトルカードぶんの尺がある", (dur or 0) > 2.5)

    print("=" * 70)
    if FAILS:
        print("FAILS:", FAILS)
        sys.exit(1)
    print("ALL OK")


if __name__ == "__main__":
    main()
