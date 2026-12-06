# -*- coding: utf-8 -*-
"""API 契約（pydantic）。Android 側の DTO はこのスキーマ（/v1/openapi.json）と fixture で突き合わせる。

設計メモ:
  - 動画系（t2v / i2v / r2v / long）は GenParams 1 つで受ける。kind ごとに必須項目が違うので
    validate_for_kind() で追加検証する（pydantic の Union より契約が読みやすい）。
  - パスは外に出さない。動画は /v1/jobs/{id}/video、素材は asset_id（sha256）で参照する。
  - state の遷移: queued -> preparing -> running -> post -> done | failed | cancelled
"""
from __future__ import annotations

import time
from typing import Literal, Optional

from pydantic import BaseModel, Field

JobKind = Literal["t2v", "i2v", "r2v", "long", "finish", "edit", "image"]
JobState = Literal["queued", "preparing", "running", "post", "done", "failed", "cancelled"]
Lane = Literal["fl2va", "r2v"]

# 受け付ける kind。それ以外は 501 で「フェーズ未実装」を返す（黙って failed にしない）
# image = Krea2 画像レーン（2026-09-18 に Discord bot から移植）。1 ジョブで最大 200 枚のバッチ。
SUPPORTED_KINDS = ("t2v", "i2v", "r2v", "long", "image")

# Krea2 の scene_type。男性の有無と NSFW LoRA のゲートを決める（solo 以外は WF の LoRA 挿入が変わる）
SceneType = Literal["solo", "pov", "oral", "sex", "lesbian"]


class Dialogue(BaseModel):
    """日本語台詞。公式書式 `(S1) says: <d>[Japanese] …</d>` に組む。声の特徴（年齢・性別・声質）は
    <d> の外に置く決まりなので voice に別で持つ。"""
    speaker: str = "S1"
    text_ja: str
    voice: str = ""          # 例: "an 18-year-old Japanese woman, soft clear voice, on-screen"
    lang: str = "Japanese"


class SigmaShift(BaseModel):
    video: Optional[float] = None
    audio: Optional[float] = None


class LoraRef(BaseModel):
    file: str
    strength: float = Field(1.0, ge=0.0, le=2.0)


class Refs(BaseModel):
    """r2v の参照。images は asset_id の列（接続順に <Picture N>）。"""
    images: list[str] = []
    motion_video: Optional[str] = None
    voice_audio: Optional[str] = None


class Finishing(BaseModel):
    """後段の上書き。None は既定（サーバー設定）に従う。順序はサーバーが固定する。"""
    vfi: Optional[bool] = None
    loudnorm: Optional[bool] = None
    mosaic: Optional[bool] = None
    grain: Optional[bool] = None


class GenParams(BaseModel):
    prompt: str = ""
    dialogue: Optional[Dialogue] = None
    act: Optional[str] = None
    intensity: Optional[str] = None
    camera: Literal["fixed", "dynamic"] = "fixed"
    seconds: float = Field(5.0, ge=1.0, le=15.0)
    res: Optional[str] = None            # H3_RESOLUTIONS のキー（例 "768x1344"）
    megapixels: Optional[float] = None   # 長尺（chain）専用。res と排他
    seed: int = -1
    steps: Optional[int] = Field(None, ge=1, le=60)
    turbo: Optional[bool] = None
    sigma_shift: Optional[SigmaShift] = None
    loras: Optional[list[LoraRef]] = None   # None = サーバーのスタック（/v1/lora）を使う
    # i2v
    image_asset: Optional[str] = None
    # r2v
    refs: Optional[Refs] = None
    # long
    prompts: list[str] = []
    clip_seconds: float = Field(15.0, ge=4.0, le=15.0)
    mode: Literal["chain", "anchor"] = "chain"
    session: Optional[str] = None
    # image（Krea2 レーン）。image_asset は img2img の構図参照に流用する
    width: Optional[int] = Field(None, ge=256, le=2048)
    height: Optional[int] = Field(None, ge=256, le=2048)
    ckpt: Optional[str] = None
    negative: str = ""
    ref_denoise: float = Field(0.6, ge=0.1, le=1.0)
    count: int = Field(1, ge=1, le=200)
    scene_type: SceneType = "solo"
    # prompt_pool は「各シチュを count_per_prompt 枚ずつ」の確定配分（総数 = 件数 × N、count は無視）。
    # 単一 prompt × count は全部同じ衣装・背景になるので、おまかせの多彩化はこちらを使う。
    prompt_pool: list[str] = Field(default_factory=list, max_length=30)
    count_per_prompt: int = Field(0, ge=0, le=50)
    # ユーザーの生発話。カメラアングルの検出（日本語が英語プロンプトより優先）と
    # 艶語サニタイザの明示スキップ判定に使う。空なら prompt から判定する。
    user_text: str = ""
    allow_gloss: Optional[bool] = None       # None = user_text から自動判定
    tuning: dict[str, float] = Field(default_factory=dict)   # このジョブだけの上書き


class JobCreate(BaseModel):
    kind: JobKind
    params: GenParams = GenParams()
    finishing: Optional[Finishing] = None
    label: str = ""


class Progress(BaseModel):
    pct: float = 0.0
    stage: str = "queued"
    message: str = ""
    eta_min: float = 0.0
    elapsed_sec: float = 0.0


class JobResult(BaseModel):
    video: Optional[str] = None       # サーバー内の絶対パス（クライアントには出さない）
    raw_video: Optional[str] = None   # 後段前の原本
    seed: Optional[int] = None
    elapsed: Optional[float] = None
    resolution: Optional[str] = None
    session: Optional[str] = None
    duration: Optional[float] = None
    bytes: Optional[int] = None
    clips: list[str] = []
    prompt_submitted: Optional[str] = None   # 実際に投入した構造化プロンプト（検証用）
    # image（Krea2）。images はサーバー内の絶対パスなので public() で URL に置き換える。
    images: list[str] = []
    seeds: list[int] = []
    failed: int = 0                          # バッチ中に落ちた枚数（0 枚成功なら job 自体が failed）
    notes: list[str] = []                    # 無言スキップの可視化（LoRA 未適用・顔補正 skip 等）


class Job(BaseModel):
    id: str
    kind: JobKind
    state: JobState = "queued"
    label: str = ""
    backend: str = "pc"
    created_at: float = Field(default_factory=time.time)
    started_at: Optional[float] = None
    finished_at: Optional[float] = None
    params: GenParams = GenParams()
    finishing: Optional[Finishing] = None
    progress: Progress = Progress()
    result: Optional[JobResult] = None
    error: Optional[str] = None

    def public(self) -> dict:
        """クライアント向け表現（サーバー内パスを消し、取得 URL に置き換える）。"""
        d = self.model_dump()
        if d.get("result"):
            r = d["result"]
            has_video = bool(r.get("video"))
            r.pop("video", None)
            r.pop("raw_video", None)
            n_img = len(r.get("images") or [])
            r.pop("images", None)
            r["clips"] = [f"/v1/jobs/{self.id}/clips/{i}" for i in range(len(r.get("clips") or []))]
            r["video_url"] = f"/v1/jobs/{self.id}/video" if has_video else None
            r["poster_url"] = f"/v1/jobs/{self.id}/poster.jpg" if has_video else None
            # 画像はサーバー内パスを出さず、取得 URL の列にする（動画と同じ規約）
            r["image_urls"] = [f"/v1/jobs/{self.id}/images/{i}" for i in range(n_img)]
            r["thumb_urls"] = [f"/v1/jobs/{self.id}/images/{i}/thumb.jpg" for i in range(n_img)]
        return d


class PreviewRequest(BaseModel):
    prompt: str = ""
    lane: Lane = "fl2va"
    act: Optional[str] = None
    intensity: Optional[str] = None
    camera: Literal["fixed", "dynamic"] = "fixed"
    dialogue: Optional[Dialogue] = None
    n_refs: int = Field(0, ge=0, le=9)


class PreviewResponse(BaseModel):
    prompt_in: str          # 台詞を組み込んだ後・翻訳前
    prompt_submitted: str   # 実際に投入されるもの（英訳 + 構造化 + act/camera 節）
    warnings: list[str] = []


class LoraStackPut(BaseModel):
    stack: list[LoraRef]


# ---- STUDIO MODE ------------------------------------------------------------------
StudioStage = Literal["plan", "script", "character", "voice", "scenes", "assemble"]
StageStatus = Literal["locked", "draft", "approved", "running", "done", "failed"]


class ProjectCreate(BaseModel):
    concept: str
    mood: str = ""


class StageEdit(BaseModel):
    """アプリが編集した AI 案を丸ごと user に入れる（スキーマは段ごとに違うので緩く受ける）。"""
    value: dict


class ProjectSummary(BaseModel):
    pid: str
    concept: str = ""
    title: str = ""
    stage: str = "plan"
    created_at: float = 0.0
    updated_at: float = 0.0


# ============================================================================
# STUDIO MODE（作品: 企画 → 台本 → キャラ → 声 → 動画 → 連結）
# ============================================================================
STAGES = ("plan", "script", "character", "voice", "scenes", "assemble")
StageName = Literal["plan", "script", "character", "voice", "scenes", "assemble"]
StageStatus = Literal["draft", "proposed", "approved", "running", "done", "failed"]


class Character(BaseModel):
    name: str = ""
    age: int = Field(22, ge=18, le=60)
    look_ja: str = ""
    look_en: str = ""      # Krea2 用の外見（英語・服装は場面で変わるので顔/髪/体型中心）
    voice_en: str = ""     # 声の特徴（年齢/性別/声質/話速。<d> の外に置く）


class Clip(BaseModel):
    n: int = 1
    seconds: int = Field(15, ge=4, le=15)
    prompt_en: str = ""
    dialogue_ja: str = ""   # 空なら台詞なし。5 秒あたり 12 文字まで
    sound_en: str = ""


class Scene(BaseModel):
    n: int = 1
    title: str = ""
    kind: Literal["talk", "action"] = "action"
    location_en: str = ""
    time_of_day: str = ""
    act: Optional[str] = None
    intensity: Optional[str] = None
    duration_sec: int = Field(45, ge=15, le=90)
    summary_ja: str = ""
    clips: list[Clip] = []


class Plan(BaseModel):
    title: str = ""
    logline: str = ""
    character: Character = Character()
    scenes: list[Scene] = []


class StageState(BaseModel):
    status: StageStatus = "draft"
    error: Optional[str] = None
    jobs: list[str] = []
    updated_at: float = 0.0


class Project(BaseModel):
    id: str
    concept: str
    tags: list[str] = []
    title: str = ""
    created_at: float = Field(default_factory=time.time)
    updated_at: float = Field(default_factory=time.time)
    stage: StageName = "plan"
    stages: dict[str, StageState] = Field(default_factory=lambda: {s: StageState() for s in STAGES})
    plan: Optional[Plan] = None
    # 以降の段の成果物（S2〜S4 で埋まる）
    candidates: list[str] = []            # 顔シート候補（asset id）
    identity_asset: Optional[str] = None  # 選んだ顔
    scene_frames: dict[str, list[str]] = {}   # scene n -> 開始フレーム候補（asset id）
    scene_frame_pick: dict[str, str] = {}     # scene n -> 選んだ asset id
    voice_ref: Optional[str] = None       # 声参照 wav（サーバー内パス）
    scene_videos: dict[str, str] = {}     # scene n -> 動画（サーバー内パス）
    master: Optional[str] = None          # 連結後（サーバー内パス）

    def public(self) -> dict:
        d = self.model_dump()
        for k in ("voice_ref", "master"):
            d[k + "_url"] = f"/v1/studio/{self.id}/assets/{k}" if d.get(k) else None
            d.pop(k, None)
        d["scene_video_urls"] = {n: f"/v1/studio/{self.id}/assets/scene_{n}" for n in (self.scene_videos or {})}
        d.pop("scene_videos", None)
        return d


# 注: 上の Character/Clip/Scene/Plan/Project は S2〜S4（キャラ・声・動画・連結）で使う型定義。
# S1 の studio.py は project.json を素の dict で扱い、API 入出力は ProjectCreate/StageEdit（前方の定義）で受ける。


def compose_prompt(params: GenParams) -> str:
    """prompt に台詞を公式書式で足す。<d> の中は言語タグ + 台詞だけ（翻訳・書き換え禁止）。"""
    p = (params.prompt or "").strip()
    d = params.dialogue
    if d and d.text_ja.strip():
        voice = (d.voice or "").strip()
        line = f"({d.speaker}) says: <d>[{d.lang}] {d.text_ja.strip()}</d>"
        if voice:
            line = f"{voice} {line}"
        p = (p + "\n" + line) if p else line
    return p


def validate_for_kind(kind: str, p: GenParams) -> list[str]:
    """kind ごとの必須項目。エラー文字列の列（空なら OK）。"""
    errs = []
    if kind == "i2v" and not p.image_asset:
        errs.append("i2v には image_asset（開始フレーム）が必要です")
    if kind == "r2v" and not (p.refs and p.refs.images):
        errs.append("r2v には refs.images（参照画像 1 枚以上）が必要です")
    if kind == "long":
        if not p.image_asset:
            errs.append("long には image_asset（開始フレーム）が必要です")
        if not p.prompts:
            errs.append("long には prompts（クリップごとの文）が必要です")
    if kind == "t2v" and not (p.prompt or "").strip():
        errs.append("t2v には prompt が必要です")
    if p.res and p.megapixels:
        errs.append("res と megapixels は同時に指定できません")
    return errs
