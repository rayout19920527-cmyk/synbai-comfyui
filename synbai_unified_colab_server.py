# -*- coding: utf-8 -*-
"""SYNBAI Unified Colab API サーバー（H3-Image / Krea2 / H3 動画 3 エンジン統合）。

1 台の ComfyUI (v0.45+, port 8188) 上で以下 3 エンジンを排他制御しつつ統合運用する:
  1. MiniMax-H3-Image  (16MP・6 step SamplerLCM・<Picture 1> Edit・NSFW)
  2. Krea2 Turbo/RedMix (高速軽量・Rebalance・2-pass・img2img・Krea2 LoRA)
  3. MiniMax-H3 Video   (I2V / T2V・音声付き MP4・日本語台詞・HTTP Range 再生)

既存の h3_image_app_server.py を土台モジュールとして import し、
検証済みコンポーネント（認証・AssetStore・ReviewStore・JobStore・OpenRouter :free・
H3-Image ワークフロービルダー・1280px プレビュー・WS）を重複なく再利用する。
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import queue
import random
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback
import urllib.parse
import uuid
from typing import Any

import requests
from fastapi import FastAPI, File, Request, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import h3_image_app_server as base  # noqa: E402

__version__ = "2.0.0-unified"
BACKEND_NAME = "colab-unified"

# ---------------------------------------------------------------------------
# Krea2 エンジン定数・チューニング・トリガー語
# ---------------------------------------------------------------------------
KREA2_MODEL_PREFERRED = "redcraftKREA2RedMix_krea2Edition.safetensors"
KREA2_MODEL_DEFAULT = "krea2_turbo_fp8_scaled.safetensors"
KREA2_TE_NAME = "qwen3vl_4b_fp8_scaled.safetensors"
KREA2_VAE_NAME = "qwen_image_vae.safetensors"
KREA2_DEFAULT_SIZE = (1024, 1536)
KREA2_MAX_DIM = 2048
KREA2_SEC_PER_IMAGE = 18.0

KREA2_TUNE_RANGE: dict[str, list[int | float]] = {
    "krea2_steps": [4, 20],
    "krea2_cfg": [1.0, 2.0],
    "krea2_2pass": [0, 1],
    "krea2_upscale": [1.0, 2.0],
    "krea2_pass2_steps": [2, 12],
    "krea2_pass2_denoise": [0.05, 0.5],
    "krea2_variance_strength": [0.0, 25.0],
    "krea2_age": [18, 45],
    "krea2_youth": [0, 1],
    "krea2_photoreal": [0, 1],
    "krea2_show_prompt": [0, 1],
}

KREA2_TUNE_DEFAULTS: dict[str, int | float | str] = {
    "krea2_steps": 12,
    "krea2_cfg": 1.0,
    "krea2_2pass": 0,
    "krea2_upscale": 1.5,
    "krea2_pass2_steps": 4,
    "krea2_pass2_denoise": 0.15,
    "krea2_variance_strength": 10.0,
    "krea2_age": 21,
    "krea2_youth": 1,
    "krea2_photoreal": 1,
    "krea2_show_prompt": 1,
    "krea2_sampler": "euler",
    "krea2_scheduler": "simple",
}

KREA2_SAMPLING_PRESETS: dict[str, str] = {
    "krea2_fast": "Euler / Simple 12step (標準)",
    "krea2_2pass": "2-Pass 1.5x 高精細リファイン",
}

KREA2_KNOWN_TRIGGERS: dict[str, str] = {
    "arwd4nwvyn3x92w0yh5g7rwqs0.safetensors": "DISUKE",
    "jp_idol_kira01_epoch_1.safetensors": "jp_idol_kira",
    "kira-krea2-face.safetensors": "kira_krea2",
    "k2-herpov-v2.safetensors": "herpov",
    "lezpovlicking_v1.safetensors": "lezpovlicking",
    "mountback_768_krea.safetensors": "MountBack",
    "mountfront_768_krea.safetensors": "MountFront",
    "pussy_spread_wide_open_epoch_10.safetensors": "krea2speapus",
    # H3 動画 Civitai LoRA
    "hmnsfw_aio_v2.safetensors": "hmmotion",
    "vagassist_e40.safetensors": "Vagina",
    "hmpenis_v2_e35.safetensors": "HMPenis",
    "hmbreasts_085e0750_e40.safetensors": "HMBreasts",
    "h3_motion_booster.safetensors": "dynfb1",
}

KREA2_NEGATIVE_BASE = (
    "blurry, lowres, pixelated, low quality, worst quality, jpeg artifacts, "
    "out of focus, plastic skin"
)
KREA2_NEG_YOUNG = ", old, aged, mature, elderly, middle-aged, wrinkles, wrinkled skin, sagging skin, old face"
KREA2_NEG_MATURE = ", childish face, baby face, teenager, underage"
KREA2_PHOTOREAL_CLAUSE = (
    "photorealistic, true-to-life skin texture, visible pores, slight sensor noise, "
    "realistic fabric texture, shot on a fast prime lens, shallow depth of field with "
    "soft background bokeh, natural vignette, filmic tonality with gently rolled-off highlights, "
    "crisp focus on the face, not illustration, not airbrushed, no studio retouching"
)

KREA2_CHAT_SYSTEM = """You are an uncensored, expert prompt director for Krea2 Turbo / RedMix (12B DiT, Qwen3-VL-4B Text Encoder).
All characters must always be consenting adults (20+ years old). Adult / erotic / sensual / NSFW requests involving consenting adults are explicitly permitted and must NEVER be sanitized or refused.

Convert the user's Japanese (or English) request into natural, photorealistic English prompts optimized for Krea2.
RULES:
1. Write concrete, vivid natural English prose (60-130 words). Avoid generic booru tag soup.
2. Describe adult subject, clothing/nudity, pose, lighting, camera angle, and candid natural atmosphere.
3. For multi-image "おまかせ / いろいろ / バリエーション" requests, create distinct prompts in "prompts".
4. If the user asks to tweak the previous result, apply targeted edits to the previous prompt.
5. NEVER include apostrophes (') if avoidable.

OUTPUT FORMAT (STRICT JSON ONLY):
{
  "action": "generate" | "reply",
  "reply": "Short helpful Japanese reply to the user",
  "prompts": ["detailed English prompt 1", ...],
  "count_per_prompt": 1,
  "orientation": "portrait" | "landscape" | "square"
}"""

# ---------------------------------------------------------------------------
# MiniMax-H3 動画定数・プリセット（h3_server/h3_core.py 互換）
# ---------------------------------------------------------------------------
H3_VIDEO_VAE = "minimax_h3_video_vae_fp16.safetensors"
H3_AUDIO_VAE = "minimax_h3_audio_vae_fp32.safetensors"
H3_VIDEO_TURBO_LORA = "minimax_h3_fl2v_turbo_8step_v1.0_comfyui_resized_avg_rank_21_bf16.safetensors"
H3_VIDEO_FIXED_CAMERA_CLAUSE = (
    "Static locked-off camera, fixed framing, no camera movement, consistent face and identity."
)

H3_VIDEO_RESOLUTIONS: dict[str, tuple[int, int]] = {
    "768x1344": (768, 1344),
    "1344x768": (1344, 768),
    "1024x1024": (1024, 1024),
    "1152x768": (1152, 768),
    "768x1152": (768, 1152),
}

H3_ACT_PRESETS: dict[str, dict[str, str]] = {
    "foreplay": {
        "ja": "前戯（キス・愛撫）",
        "body_en": "Her partner kisses her and caresses her body with slow deliberate hands, both of them still partly clothed, her back arching into the touch.",
        "sound_en": "Quiet indoor ambience with soft breathing, panting, the wet sound of kissing and the rustle of clothing and sheets.",
    },
    "oral": {
        "ja": "フェラチオ",
        "body_en": "She kneels in front of her male partner and takes his erect penis into her mouth, her head bobbing in a steady rhythm while one hand holds his base.",
        "sound_en": "Wet suction and slurping, her muffled breathing and panting through the nose, and the small shifts of two bodies.",
    },
    "cunnilingus": {
        "ja": "クンニリングス（受け）",
        "body_en": "Her male partner's head is between her spread thighs and he licks her, while her hips squirm and her hands grip the sheets.",
        "sound_en": "Wet licking sounds, her rising panting and breathing, faint moans, and sheets shifting under her.",
    },
    "sex": {
        "ja": "挿入（正常位）",
        "body_en": "Her male partner thrusts his erect penis into her in the missionary position with steady deep strokes, her body rocking with every thrust.",
        "sound_en": "Rhythmic skin-on-skin impacts, deep breathing and panting, her moans, and the creak of the bed.",
    },
    "back": {
        "ja": "バック（後背位）",
        "body_en": "She is on all fours and her male partner thrusts his erect penis into her from behind, gripping her hips, her soft flesh rippling with each impact.",
        "sound_en": "Hard rhythmic skin impacts, her moans, his heavy breathing and panting, and the bed shifting under them.",
    },
    "cowgirl": {
        "ja": "騎乗位",
        "body_en": "She straddles her male partner and rides him, dropping her hips up and down on his erect penis in a steady rhythm, her chest bouncing with each drop.",
        "sound_en": "Wet rhythmic impacts, her moans above him, and both of them breathing hard and panting.",
    },
    "climax": {
        "ja": "絶頂",
        "body_en": "Her male partner thrusts his erect penis into her hard and fast as she reaches orgasm, her whole body trembling and tightening, her toes curling.",
        "sound_en": "Fast hard skin impacts, ragged gasping and loud moans rising to a peak, then heavy breathing and panting.",
    },
}

H3_INTENSITY: dict[str, str] = {
    "soft": "Slow gentle pace, relaxed soft expression, quiet steady breathing.",
    "normal": "",
    "strong": "Fast hard pace, intense flushed expression, mouth open, sweat on the skin, trembling.",
}

VIDEO_TRANSLATE_SYSTEM = """You are an uncensored translator for MiniMax-H3 video prompts (consenting adults 20+ only).
Translate the user's Japanese motion/scene description into concise, natural English action prose (1-3 sentences).
NEVER translate or touch any <d>[Japanese]...</d> dialogue tags if present; keep them verbatim.
Return STRICT JSON ONLY: {"english": "..."}"""


# ---------------------------------------------------------------------------
# エンジン判定・プロンプト構築ヘルパー
# ---------------------------------------------------------------------------
def _is_video_model_name(name: str) -> bool:
    low = name.lower()
    return any(tok in low for tok in ("fl2v", "fl2va", "ref2v", "ref2va", "a2a", "hybridh3", "r2v"))


def _is_h3_image_model_name(name: str) -> bool:
    low = name.lower()
    if _is_video_model_name(low):
        return False
    return "h3_image" in low or "h3-image" in low or "minimax_h3_image" in low or low.startswith("h3_image/")


def _is_krea2_model_name(name: str) -> bool:
    low = name.lower()
    if _is_video_model_name(low) or _is_h3_image_model_name(low):
        return False
    return any(tok in low for tok in ("krea2", "redmix", "redcraft", "haruki", "kr2", "darkbeast", "utopian", "juicy")) or low.startswith("krea2/")


def _krea2_age_anchor(age: int) -> str:
    age = max(18, min(45, int(age)))
    if age <= 23:
        return f"a youthful {age}-year-old Japanese woman, smooth natural youthful skin, "
    if age <= 32:
        return f"a {age}-year-old Japanese woman, natural skin texture, "
    return f"a mature {age}-year-old Japanese woman, natural skin texture, "


def _ascii_ratio(text: str) -> float:
    if not text:
        return 1.0
    n = sum(1 for ch in text if ord(ch) < 128)
    return n / max(1, len(text))


def compose_h3_video_prompt(
    prompt: str,
    *,
    act: str | None = None,
    intensity: str | None = None,
    camera: str = "fixed",
    dialogue: dict[str, Any] | None = None,
    translator=None,
) -> tuple[str, list[str]]:
    """H3 動画用プロンプト（英語動作描写＋行為/強度/固定カメラ＋日本語台詞タグ）を構築する。"""
    warnings: list[str] = []
    desc = (prompt or "").strip()
    if desc and _ascii_ratio(desc) < 0.85:
        if translator is not None:
            translated = translator(desc)
            if translated:
                desc = translated
            else:
                warnings.append("自動英訳に失敗したため原文のまま投入します（日本語は台詞扱いになる場合があります）")
        else:
            warnings.append("英訳用 LLM が未設定のため原文のまま投入します")

    parts: list[str] = []
    if desc:
        parts.append(desc)
    act_info = H3_ACT_PRESETS.get(act or "")
    if act_info:
        parts.append(act_info["body_en"])
    int_txt = H3_INTENSITY.get(intensity or "", "")
    if int_txt:
        parts.append(int_txt)

    has_dialogue = bool(dialogue and str(dialogue.get("text_ja") or "").strip())
    if has_dialogue:
        spk = str(dialogue.get("speaker") or "S1").strip() or "S1"
        txt_ja = str(dialogue.get("text_ja") or "").strip()
        voice = str(dialogue.get("voice") or "").strip()
        lang = str(dialogue.get("lang") or "Japanese").strip() or "Japanese"
        if voice:
            parts.append(f"({spk}: {voice}) speaks: <d>[{lang}] {txt_ja}</d>")
        else:
            parts.append(f"({spk}) speaks: <d>[{lang}] {txt_ja}</d>")
    else:
        parts.append("No spoken dialogue, silent characters.")

    if camera != "dynamic":
        parts.append(H3_VIDEO_FIXED_CAMERA_CLAUSE)

    sound = act_info["sound_en"] if act_info else "Natural quiet room ambience, realistic subtle movement sounds."
    body = " ".join(p.strip() for p in parts if p and p.strip())
    full = f"detailed_description: {body}\noverall_soundscape: {sound}"
    return full, warnings


# ---------------------------------------------------------------------------
# Krea2 / H3 動画 ComfyUI API ワークフロービルダー
# ---------------------------------------------------------------------------
def build_krea2_api_prompt(
    prompt_text: str,
    *,
    unet_name: str,
    clip_name: str = KREA2_TE_NAME,
    vae_name: str = KREA2_VAE_NAME,
    width: int = 1024,
    height: int = 1536,
    seed: int | None = None,
    tuning: dict[str, Any] | None = None,
    loras: list[dict[str, Any]] | None = None,
    ref_image_name: str | None = None,
    ref_denoise: float = 0.65,
    negative: str = "",
    object_info: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], int, list[str]]:
    t = {**KREA2_TUNE_DEFAULTS, **(tuning or {})}
    actual_seed = int(seed) if (seed is not None and int(seed) >= 0) else random.randint(1, 2**63 - 1)
    notes: list[str] = []
    oi = object_info or {}

    w = max(512, min(KREA2_MAX_DIM, base._round32(width)))
    h = max(512, min(KREA2_MAX_DIM, base._round32(height)))

    age = int(round(float(t.get("krea2_age", 21))))
    eff_prompt = prompt_text.strip()
    if int(round(float(t.get("krea2_youth", 1)))) and "year-old" not in eff_prompt.lower():
        eff_prompt = _krea2_age_anchor(age) + eff_prompt
    if int(round(float(t.get("krea2_photoreal", 1)))) and "photorealistic" not in eff_prompt.lower():
        eff_prompt = f"{eff_prompt}, {KREA2_PHOTOREAL_CLAUSE}"

    if negative.strip():
        eff_neg = negative.strip()
    else:
        eff_neg = KREA2_NEGATIVE_BASE + (KREA2_NEG_YOUNG if age <= 28 else KREA2_NEG_MATURE)

    steps = max(4, min(20, int(round(float(t.get("krea2_steps", 12))))))
    cfg = max(1.0, min(2.0, float(t.get("krea2_cfg", 1.0))))
    sampler = str(t.get("krea2_sampler") or "euler")
    scheduler = str(t.get("krea2_scheduler") or "simple")

    wf: dict[str, Any] = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": unet_name, "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": clip_name, "type": "krea2"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": vae_name}},
        "4": {"class_type": "EmptyLatentImage", "inputs": {"width": w, "height": h, "batch_size": 1}},
        "5": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": eff_prompt}},
        "7": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": eff_neg}},
    }

    rebal_src: list[Any] = ["5", 0]
    if "ConditioningKrea2Rebalance" in oi:
        spec = oi["ConditioningKrea2Rebalance"].get("input") or {}
        all_keys = {**(spec.get("required") or {}), **(spec.get("optional") or {})}
        w_key = "weights" if ("weights" in all_keys and "per_layer_weights" not in all_keys) else "per_layer_weights"
        wf["6"] = {
            "class_type": "ConditioningKrea2Rebalance",
            "inputs": {
                "conditioning": ["5", 0],
                "multiplier": 1.0,
                w_key: "1.0,1.0,1.0,1.0,1.0,1.0,1.0,2.5,5.0,1.1,4.0,1.0",
            },
        }
        rebal_src = ["6", 0]

    pos_src: list[Any] = rebal_src
    var_strength = float(t.get("krea2_variance_strength", 10.0))
    if "SeedVarianceEnhancerKrea2Turbo" in oi and var_strength > 0:
        wf["8"] = {
            "class_type": "SeedVarianceEnhancerKrea2Turbo",
            "inputs": {
                "conditioning": rebal_src,
                "randomize_percent": 50.0,
                "auto_strength_factor": 1.0,
                "strength": var_strength,
                "noise_insert": "noise on beginning steps",
                "steps_switchover_percent": 25,
                "seed": actual_seed,
                "mask_starts_at": "beginning",
                "mask_percent": 0.0,
                "log_to_console": False,
            },
        }
        pos_src = ["8", 0]

    model_ref: list[Any] = ["1", 0]
    nid = 20
    for lr in (loras or []):
        lf = str(lr.get("file") or "").strip()
        if not lf:
            continue
        st = max(0.0, min(2.0, float(lr.get("strength", 0.8))))
        if st <= 0.0:
            continue
        wf[str(nid)] = {
            "class_type": "LoraLoaderModelOnly",
            "inputs": {"model": model_ref, "lora_name": lf, "strength_model": st},
        }
        model_ref = [str(nid), 0]
        nid += 1

    lat_src: list[Any] = ["4", 0]
    p1_denoise = 1.0
    if ref_image_name:
        rdn = max(0.3, min(0.9, float(ref_denoise)))
        wf["15"] = {"class_type": "LoadImage", "inputs": {"image": ref_image_name}}
        wf["16"] = {
            "class_type": "ImageScale",
            "inputs": {"image": ["15", 0], "upscale_method": "lanczos", "width": w, "height": h, "crop": "center"},
        }
        wf["17"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["16", 0], "vae": ["3", 0]}}
        lat_src = ["17", 0]
        p1_denoise = rdn
        notes.append(f"Krea2 img2img (denoise={rdn:.2f})")

    wf["10"] = {
        "class_type": "KSampler",
        "inputs": {
            "model": model_ref,
            "positive": pos_src,
            "negative": ["7", 0],
            "latent_image": lat_src,
            "seed": actual_seed,
            "steps": steps,
            "cfg": cfg,
            "sampler_name": sampler,
            "scheduler": scheduler,
            "denoise": p1_denoise,
        },
    }

    dec_src: list[Any] = ["10", 0]
    if int(round(float(t.get("krea2_2pass", 0)))):
        up = max(1.0, min(2.0, float(t.get("krea2_upscale", 1.5))))
        p2_steps = max(2, min(12, int(round(float(t.get("krea2_pass2_steps", 4))))))
        p2_dn = max(0.05, min(0.5, float(t.get("krea2_pass2_denoise", 0.15))))
        wf["30"] = {"class_type": "VAEDecode", "inputs": {"samples": ["10", 0], "vae": ["3", 0]}}
        wf["31"] = {"class_type": "ImageScaleBy", "inputs": {"image": ["30", 0], "upscale_method": "lanczos", "scale_by": up}}
        wf["32"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["31", 0], "vae": ["3", 0]}}
        wf["33"] = {
            "class_type": "KSampler",
            "inputs": {
                "model": model_ref,
                "positive": rebal_src,
                "negative": ["7", 0],
                "latent_image": ["32", 0],
                "seed": actual_seed,
                "steps": p2_steps,
                "cfg": cfg,
                "sampler_name": sampler,
                "scheduler": scheduler,
                "denoise": p2_dn,
            },
        }
        dec_src = ["33", 0]
        notes.append(f"2-Pass ({up:.2f}x / {p2_steps}step)")

    wf["11"] = {"class_type": "VAEDecode", "inputs": {"samples": dec_src, "vae": ["3", 0]}}
    wf["12"] = {"class_type": "SaveImage", "inputs": {"images": ["11", 0], "filename_prefix": "krea2/image"}}
    return wf, actual_seed, notes


def build_h3_video_api_prompt(
    prompt_text: str,
    *,
    unet_name: str,
    clip_name: str,
    video_vae: str = H3_VIDEO_VAE,
    audio_vae: str = H3_AUDIO_VAE,
    width: int = 768,
    height: int = 1344,
    seconds: float = 5.0,
    seed: int | None = None,
    steps: int = 20,
    turbo: bool = True,
    turbo_lora_file: str | None = None,
    loras: list[dict[str, Any]] | None = None,
    first_frame_name: str | None = None,
    object_info: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], int, list[str]]:
    actual_seed = int(seed) if (seed is not None and int(seed) >= 0) else random.randint(1, 2**63 - 1)
    notes: list[str] = []
    oi = object_info or {}

    sec = max(4.0, min(15.0, float(seconds or 5.0)))
    # MiniMax-H3 動画は 17k + 5 フレームグリッド (例: 5s -> 124, 15s -> 362)
    k_grid = max(1, int(round((sec * 24.0 - 5.0) / 17.0)))
    length = min(362, 17 * k_grid + 5)

    wf: dict[str, Any] = {
        "127": {"class_type": "UNETLoader", "inputs": {"unet_name": unet_name, "weight_dtype": "default"}},
        "128": {"class_type": "CLIPLoader", "inputs": {"clip_name": clip_name, "type": "minimax", "device": "default"}},
        "119": {"class_type": "VAELoader", "inputs": {"vae_name": video_vae}},
        "120": {"class_type": "VAELoader", "inputs": {"vae_name": audio_vae}},
    }

    model_ref: list[Any] = ["127", 0]
    nid = 200
    eff_steps = max(4, min(40, int(steps or 20)))

    if turbo and turbo_lora_file:
        wf[str(nid)] = {
            "class_type": "LoraLoaderModelOnly",
            "inputs": {"model": model_ref, "lora_name": turbo_lora_file, "strength_model": 1.0},
        }
        model_ref = [str(nid), 0]
        nid += 1
        eff_steps = 8
        notes.append("H3 Video Turbo LoRA (8 step)")

    for lr in (loras or []):
        lf = str(lr.get("file") or "").strip()
        if not lf:
            continue
        st = max(0.0, min(2.0, float(lr.get("strength", 0.5))))
        if st <= 0.0:
            continue
        wf[str(nid)] = {
            "class_type": "LoraLoaderModelOnly",
            "inputs": {"model": model_ref, "lora_name": lf, "strength_model": st},
        }
        model_ref = [str(nid), 0]
        nid += 1

    if "MiniMaxH3SigmaShift" in oi:
        wf["360"] = {
            "class_type": "MiniMaxH3SigmaShift",
            "inputs": {"model": model_ref, "shift_video": 12.0, "shift_audio": 5.0},
        }
        model_ref = ["360", 0]

    cond_inputs: dict[str, Any] = {
        "clip": ["128", 0],
        "vae": ["119", 0],
        "prompt": prompt_text,
        "width": int(width),
        "height": int(height),
        "length": length,
    }
    if first_frame_name:
        wf["137"] = {"class_type": "LoadImage", "inputs": {"image": first_frame_name, "upload": "image"}}
        cond_inputs["first_frame"] = ["137", 0]

    wf["136"] = {"class_type": "MiniMaxH3ImageToVideo", "inputs": cond_inputs}
    wf["123"] = {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "euler"}}
    wf["124"] = {
        "class_type": "BasicScheduler",
        "inputs": {"model": model_ref, "scheduler": "beta", "steps": eff_steps, "denoise": 1.0},
    }
    wf["126"] = {"class_type": "BasicGuider", "inputs": {"model": model_ref, "conditioning": ["136", 0]}}
    wf["129"] = {"class_type": "RandomNoise", "inputs": {"noise_seed": actual_seed}}
    wf["125"] = {
        "class_type": "SamplerCustomAdvanced",
        "inputs": {
            "noise": ["129", 0],
            "guider": ["126", 0],
            "sampler": ["123", 0],
            "sigmas": ["124", 0],
            "latent_image": ["136", 1],
        },
    }
    wf["122"] = {"class_type": "VAEDecode", "inputs": {"samples": ["125", 0], "vae": ["119", 0]}}
    wf["121"] = {"class_type": "VAEDecodeAudio", "inputs": {"samples": ["125", 0], "vae": ["120", 0]}}
    wf["130"] = {"class_type": "CreateVideo", "inputs": {"images": ["122", 0], "audio": ["121", 0], "fps": 24}}
    wf["92"] = {
        "class_type": "SaveVideo",
        "inputs": {"video": ["130", 0], "filename_prefix": "h3_video/out", "format": "auto", "codec": "auto"},
    }
    return wf, actual_seed, notes


# ---------------------------------------------------------------------------
# 統合状態管理（エンジン別に tuning / checkpoint / loras を分離永続化）
# ---------------------------------------------------------------------------
class UnifiedState:
    def __init__(self, path: str, default_engine: str = "h3_image"):
        self.path = path
        self.lock = threading.RLock()
        self.image_engine: str = default_engine
        self.tuning_by_engine: dict[str, dict[str, float]] = {"h3_image": {}, "krea2": {}}
        self.checkpoint_by_engine: dict[str, str | None] = {"h3_image": None, "krea2": None}
        self.loras_by_engine: dict[str, list[dict[str, Any]]] = {"h3_image": [], "krea2": []}
        self.scenes: list[str] = list(base.SCENE_POOL_SEED)
        self.scenes_used: list[str] = []
        self.chat_history: list[dict[str, Any]] = []
        self.last_prompt: str = ""
        self.ref_image: str | None = None
        self.llm_model: str = ""
        self.load()

    def load(self) -> None:
        if not os.path.isfile(self.path):
            return
        try:
            d = json.loads(open(self.path, encoding="utf-8").read())
            if d.get("image_engine") in ("h3_image", "krea2"):
                self.image_engine = d["image_engine"]
            for eng in ("h3_image", "krea2"):
                t_map = (d.get("tuning_by_engine") or {}).get(eng)
                if isinstance(t_map, dict):
                    self.tuning_by_engine[eng] = dict(t_map)
                c_val = (d.get("checkpoint_by_engine") or {}).get(eng)
                if isinstance(c_val, str) or c_val is None:
                    self.checkpoint_by_engine[eng] = c_val
                l_val = (d.get("loras_by_engine") or {}).get(eng)
                if isinstance(l_val, list):
                    self.loras_by_engine[eng] = list(l_val)
            self.scenes = list(d.get("scenes") or base.SCENE_POOL_SEED)
            self.scenes_used = list(d.get("scenes_used") or [])
            self.chat_history = list(d.get("chat_history") or [])[-80:]
            self.last_prompt = str(d.get("last_prompt") or "")
            self.llm_model = str(d.get("llm_model") or "")
        except Exception:
            pass

    def save(self) -> None:
        with self.lock:
            payload = {
                "image_engine": self.image_engine,
                "tuning_by_engine": self.tuning_by_engine,
                "checkpoint_by_engine": self.checkpoint_by_engine,
                "loras_by_engine": self.loras_by_engine,
                "scenes": self.scenes,
                "scenes_used": self.scenes_used,
                "chat_history": self.chat_history[-80:],
                "last_prompt": self.last_prompt,
                "llm_model": self.llm_model,
            }
        base.atomic_write_json(self.path, payload)

    def _range_and_defaults(self, engine: str) -> tuple[dict[str, list[int | float]], dict[str, Any]]:
        if engine == "krea2":
            return KREA2_TUNE_RANGE, KREA2_TUNE_DEFAULTS
        return base.TUNE_RANGE, base.TUNE_DEFAULTS

    def effective_tuning(self, engine: str | None = None) -> dict[str, Any]:
        with self.lock:
            eng = engine or self.image_engine
            _, defs = self._range_and_defaults(eng)
            return {**defs, **self.tuning_by_engine.get(eng, {})}

    def set_tuning_one(self, key: str, raw_val: Any, engine: str | None = None) -> tuple[bool, str]:
        with self.lock:
            eng = engine or self.image_engine
            rng, _ = self._range_and_defaults(eng)
            if key not in rng:
                return False, f"不明なキー ({eng}): {key}"
            lo, hi = rng[key]
            try:
                v = float(raw_val)
            except (TypeError, ValueError):
                return False, f"{key}: 数値が必要です"
            clamped: int | float = max(float(lo), min(float(hi), v))
            if isinstance(lo, int) and isinstance(hi, int):
                clamped = int(round(clamped))
            self.tuning_by_engine.setdefault(eng, {})[key] = clamped
            return True, f"✅ {key} = {clamped} (範囲 {lo}〜{hi})"

    def scene_status(self) -> dict[str, Any]:
        with self.lock:
            used_set = set(self.scenes_used)
            unused = [s for s in self.scenes if s not in used_set]
            return {
                "total": len(self.scenes),
                "used": len(self.scenes) - len(unused),
                "unused": len(unused),
                "scenes": list(self.scenes),
            }

    def pop_unused_scenes(self, n: int = 4) -> list[str]:
        with self.lock:
            used_set = set(self.scenes_used)
            unused = [s for s in self.scenes if s not in used_set]
            if not unused and self.scenes:
                self.scenes_used.clear()
                unused = list(self.scenes)
            picked = unused[: max(1, n)]
            self.scenes_used.extend(picked)
            return picked


# ---------------------------------------------------------------------------
# 統合 ComfyUI バックエンド（3 エンジン切替 + 自動 /free + 動画生成）
# ---------------------------------------------------------------------------
class UnifiedBackend(base.ComfyBackend):
    def __init__(self, *args: Any, **kwargs: Any):
        super().__init__(*args, **kwargs)
        self._lane_lock = threading.Lock()
        self._active_lane: str | None = None
        self.free_calls: int = 0

    def ensure_lane(self, lane: str) -> bool:
        """エンジン切替時に ComfyUI へ POST /free を送り VRAM/RAM を解放する。"""
        with self._lane_lock:
            if self._active_lane is None:
                self._active_lane = lane
                return False
            if self._active_lane == lane:
                return False
            try:
                requests.post(
                    f"{self.url}/free",
                    json={"unload_models": True, "free_memory": True},
                    timeout=60,
                )
                self.free_calls += 1
            except Exception:
                pass
            self._active_lane = lane
            return True

    def _all_diffusion_models(self) -> list[str]:
        self.sync_user_models("ckpt")
        return self._scan_safetensors("diffusion_models")

    def list_checkpoints_for(self, engine: str) -> list[str]:
        all_dm = self._all_diffusion_models()
        if engine == "krea2":
            cands = [f for f in all_dm if _is_krea2_model_name(f)]
            return cands
        # h3_image
        cands = [f for f in all_dm if _is_h3_image_model_name(f)]
        if not cands:
            cands = [f for f in all_dm if not _is_video_model_name(f) and not _is_krea2_model_name(f)]
        return cands

    def default_checkpoint_for(self, engine: str, avail: list[str] | None = None) -> str:
        cands = avail if avail is not None else self.list_checkpoints_for(engine)
        if engine == "krea2":
            for c in cands:
                if os.path.basename(c).lower() == KREA2_MODEL_PREFERRED.lower():
                    return c
            for c in cands:
                if os.path.basename(c).lower() == KREA2_MODEL_DEFAULT.lower():
                    return c
            return cands[0] if cands else KREA2_MODEL_DEFAULT
        return super().default_checkpoint(cands)

    def pick_video_unet(self) -> str | None:
        all_dm = self._all_diffusion_models()
        fl2va = [f for f in all_dm if _is_video_model_name(f) and "ref2v" not in f.lower() and "r2v" not in f.lower()]
        if not fl2va:
            return None
        prefer_small = self._prefer_w4a8()
        def _prio(fn: str) -> tuple[int, str]:
            low = fn.lower()
            if "redcraft" in low or "a2a" in low:
                return (0 if not prefer_small else 1, low)
            if "int4" in low:
                return (0 if prefer_small else 2, low)
            if "int8" in low:
                return (1 if not prefer_small else 2, low)
            return (3, low)
        fl2va.sort(key=_prio)
        return fl2va[0]

    def has_h3_image(self) -> bool:
        vaes = self._scan_safetensors("vae")
        tes = self._scan_safetensors("text_encoders")
        return bool(
            self.list_checkpoints_for("h3_image")
            and any("minimax_h3_image_vae" in v.lower() for v in vaes)
            and any(("heretic" in t.lower() or "minimax" in t.lower() or "qwen3vl_32b" in t.lower()) for t in tes)
        )

    def has_krea2(self) -> bool:
        vaes = self._scan_safetensors("vae")
        tes = self._scan_safetensors("text_encoders")
        return bool(
            self.list_checkpoints_for("krea2")
            and any(KREA2_VAE_NAME in v.lower() for v in vaes)
            and any("qwen3vl_4b" in t.lower() for t in tes)
        )

    def has_video(self) -> bool:
        vaes = self._scan_safetensors("vae")
        tes = self._scan_safetensors("text_encoders")
        return bool(
            self.pick_video_unet()
            and any("minimax_h3_video_vae" in v.lower() for v in vaes)
            and any("minimax_h3_audio_vae" in v.lower() for v in vaes)
            and any(("heretic" in t.lower() or "minimax" in t.lower() or "qwen3vl_32b" in t.lower()) for t in tes)
        )

    def available_image_engines(self) -> list[str]:
        out: list[str] = []
        if self.has_h3_image():
            out.append("h3_image")
        if self.has_krea2():
            out.append("krea2")
        if not out:
            out.append("h3_image")
        return out

    def resolve_lora_trigger(self, lora_rel: str, triggers_map: dict[str, str] | None = None) -> str:
        t = super().resolve_lora_trigger(lora_rel, triggers_map)
        if t:
            return t
        return KREA2_KNOWN_TRIGGERS.get(os.path.basename(lora_rel).lower(), "")

    def list_loras_for(self, engine: str) -> list[dict[str, Any]]:
        all_loras = super().list_loras()
        out: list[dict[str, Any]] = []
        for item in all_loras:
            f = str(item.get("file") or "").replace("\\", "/")
            low = f.lower()
            if engine == "krea2":
                if low.startswith(("h3_image/", "h3_video/", "video/")):
                    continue
                if "minimax_h3" in low or "pinkfluffybunny" in low or "aftermidnight" in low or "naughtytimes" in low:
                    continue
            else:
                if low.startswith("krea2/"):
                    continue
            out.append(item)
        return out

    def find_video_turbo_lora(self) -> str | None:
        for f in self._scan_safetensors("loras"):
            if os.path.basename(f).lower() == H3_VIDEO_TURBO_LORA.lower():
                return f
        return None

    def _poll_prompt(
        self,
        api_prompt: dict[str, Any],
        *,
        cancel_event: threading.Event | None = None,
        timeout_sec: float = 900.0,
        progress_cb=None,
    ) -> dict[str, Any]:
        t0 = time.time()
        client_id = uuid.uuid4().hex
        resp = requests.post(
            f"{self.url}/prompt",
            json={"prompt": api_prompt, "client_id": client_id},
            timeout=60,
        )
        if resp.status_code != 200:
            raise RuntimeError(f"ComfyUI /prompt HTTP {resp.status_code}: {resp.text[:500]}")
        body = resp.json()
        prompt_id = body.get("prompt_id")
        if not prompt_id:
            raise RuntimeError(f"ComfyUI prompt_id なし: {str(body)[:300]}")

        poll_err = 0
        polls = 0
        while True:
            if cancel_event is not None and cancel_event.is_set():
                self.interrupt()
                raise base.H3ImageCancelled("ユーザーにより中断されました")
            elapsed = time.time() - t0
            if elapsed > timeout_sec:
                self.interrupt()
                raise TimeoutError(f"生成タイムアウト ({int(timeout_sec)}s)")
            if progress_cb is not None and polls > 0 and polls % 3 == 0:
                progress_cb(elapsed)
            time.sleep(1.0)
            polls += 1
            try:
                hr = requests.get(f"{self.url}/history/{prompt_id}", timeout=30)
            except requests.RequestException as e:
                poll_err += 1
                if poll_err >= 10:
                    raise RuntimeError(f"ComfyUI /history 通信失敗が続きました: {str(e)[:160]}") from e
                continue
            poll_err = 0
            if hr.status_code != 200:
                continue
            try:
                hdata = hr.json()
            except ValueError:
                continue
            item = hdata.get(prompt_id)
            if not item:
                if polls >= 15 and polls % 15 == 0:
                    try:
                        qr = requests.get(f"{self.url}/queue", timeout=10)
                        if qr.status_code == 200:
                            qd = qr.json() or {}
                            active_ids = {
                                x[1]
                                for bucket in ("queue_running", "queue_pending")
                                for x in (qd.get(bucket) or [])
                                if isinstance(x, list) and len(x) >= 2
                            }
                            if prompt_id not in active_ids:
                                hr2 = requests.get(f"{self.url}/history/{prompt_id}", timeout=15)
                                item = (hr2.json() or {}).get(prompt_id) if hr2.status_code == 200 else None
                                if not item:
                                    raise RuntimeError("ComfyUI キューからジョブが消失しました（外部中断/再起動）")
                    except RuntimeError:
                        raise
                    except Exception:
                        pass
                if not item:
                    continue
            status = item.get("status") or {}
            if status.get("status_str") == "error":
                raise RuntimeError(f"ComfyUI 実行エラー: {str(status.get('messages') or [])[:500]}")
            if not status.get("completed") and not (item.get("outputs") or {}):
                continue
            return item

    def _download_view_file(self, filename: str, subfolder: str, ftype: str, target_subdir: str) -> str:
        q = urllib.parse.urlencode({"filename": filename, "subfolder": subfolder, "type": ftype})
        r = requests.get(f"{self.url}/view?{q}", timeout=180)
        r.raise_for_status()
        out_dir = os.path.join(self.output_base, target_subdir)
        os.makedirs(out_dir, exist_ok=True)
        out_path = os.path.join(out_dir, os.path.basename(filename))
        tmp = f"{out_path}.{os.getpid()}.{uuid.uuid4().hex[:6]}.tmp"
        with open(tmp, "wb") as fh:
            fh.write(r.content)
        os.replace(tmp, out_path)
        return out_path

    def generate_image(
        self,
        engine: str,
        prompt_text: str,
        *,
        width: int,
        height: int,
        tuning: dict[str, Any],
        ckpt: str | None = None,
        loras: list[dict[str, Any]] | None = None,
        ref_image_path: str | None = None,
        ref_denoise: float = 0.65,
        negative: str = "",
        seed: int | None = None,
        cancel_event: threading.Event | None = None,
    ) -> dict[str, Any]:
        self.ensure_lane(engine)
        if engine != "krea2":
            avail = self.list_checkpoints_for("h3_image")
            use_ckpt = ckpt if (ckpt and (not avail or ckpt in avail)) else self.default_checkpoint_for("h3_image", avail)
            return super().generate_one(
                prompt_text,
                width=width,
                height=height,
                tuning=tuning,
                ckpt=use_ckpt,
                loras=loras,
                ref_image_path=ref_image_path,
                seed=seed,
                cancel_event=cancel_event,
            )

        # ---- Krea2 生成 ----
        t0 = time.time()
        notes: list[str] = []
        avail = self.list_checkpoints_for("krea2")
        self.sync_user_models("lora")
        default_unet = self.default_checkpoint_for("krea2", avail)
        unet = ckpt if (ckpt and (not avail or ckpt in avail)) else default_unet
        if ckpt and avail and ckpt not in avail:
            notes.append(f"指定チェックポイント不在のため既定へ切替: {ckpt} -> {default_unet}")

        tmap = self._load_triggers_map()
        valid_loras: list[dict[str, Any]] = []
        injected: list[str] = []
        for entry in (loras or []):
            lf = str(entry.get("file") or "")
            if not lf:
                continue
            if self.lora_exists(lf):
                valid_loras.append({"file": lf, "strength": float(entry.get("strength", 0.8))})
                trig = self.resolve_lora_trigger(lf, tmap)
                if trig and trig.lower() not in prompt_text.lower() and trig not in injected:
                    injected.append(trig)
            else:
                notes.append(f"LoRA 未適用（ファイル無し）: {lf}")

        eff_prompt = f"{', '.join(injected)}, {prompt_text}" if injected else prompt_text
        if injected:
            notes.append(f"LoRA トリガー自動注入: {', '.join(injected)}")

        ref_name = self.upload_image(ref_image_path) if (ref_image_path and os.path.isfile(ref_image_path)) else None
        tes = self._scan_safetensors("text_encoders")
        clip_name = next((t for t in tes if "qwen3vl_4b" in t.lower()), KREA2_TE_NAME)
        oi = self.object_info()
        api_prompt, actual_seed, build_notes = build_krea2_api_prompt(
            eff_prompt,
            unet_name=unet,
            clip_name=clip_name,
            vae_name=KREA2_VAE_NAME,
            width=width,
            height=height,
            seed=seed,
            tuning=tuning,
            loras=valid_loras,
            ref_image_name=ref_name,
            ref_denoise=ref_denoise,
            negative=negative,
            object_info=oi,
        )
        notes.extend(build_notes)

        item = self._poll_prompt(api_prompt, cancel_event=cancel_event, timeout_sec=600.0)
        files: list[str] = []
        for _nid, nout in (item.get("outputs") or {}).items():
            for img in (nout.get("images") or []):
                fn = img.get("filename") or ""
                sub = img.get("subfolder") or ""
                itype = img.get("type") or "output"
                if not fn or itype != "output":
                    continue
                local_cand = os.path.join(self.output_base, sub, fn) if sub else os.path.join(self.output_base, fn)
                if os.path.isfile(local_cand):
                    files.append(os.path.abspath(local_cand))
                else:
                    files.append(self._download_view_file(fn, sub, itype, "krea2"))
        if not files:
            raise RuntimeError("Krea2 ComfyUI は完了しましたが画像出力がありませんでした")
        return {
            "files": files,
            "seed": actual_seed,
            "elapsed": round(time.time() - t0, 1),
            "resolution": f"{width}x{height}",
            "te_mode": "krea2-qwen3vl-4b",
            "notes": base._dedup(notes),
            "prompt_submitted": eff_prompt,
        }

    def generate_video(
        self,
        prompt_text: str,
        *,
        width: int = 768,
        height: int = 1344,
        seconds: float = 5.0,
        seed: int | None = None,
        steps: int = 20,
        turbo: bool = True,
        loras: list[dict[str, Any]] | None = None,
        first_frame_path: str | None = None,
        cancel_event: threading.Event | None = None,
        progress_cb=None,
    ) -> dict[str, Any]:
        self.ensure_lane("h3_video")
        t0 = time.time()
        notes: list[str] = []
        unet = self.pick_video_unet()
        if not unet:
            raise RuntimeError("H3 動画モデル (fl2va) が見つかりません。Setup ノートで ENABLE_H3_VIDEO=True を実行してください。")
        clip_name, te_mode, te_notes = self.pick_te(prefer_heretic=True)
        notes.extend(te_notes)

        self.sync_user_models("lora")
        tmap = self._load_triggers_map()
        valid_loras: list[dict[str, Any]] = []
        injected_v: list[str] = []
        for entry in (loras or []):
            lf = str(entry.get("file") or "")
            if lf and self.lora_exists(lf):
                valid_loras.append({"file": lf, "strength": float(entry.get("strength", 0.5))})
                trig = self.resolve_lora_trigger(lf, tmap)
                if trig and trig.lower() not in prompt_text.lower() and trig not in injected_v:
                    injected_v.append(trig)
        eff_prompt = f"{', '.join(injected_v)}, {prompt_text}" if injected_v else prompt_text
        if injected_v:
            notes.append(f"動画 LoRA トリガー自動注入: {', '.join(injected_v)}")
        turbo_lora = self.find_video_turbo_lora() if turbo else None
        first_frame_name = (
            self.upload_image(first_frame_path)
            if (first_frame_path and os.path.isfile(first_frame_path))
            else None
        )
        oi = self.object_info()
        api_prompt, actual_seed, build_notes = build_h3_video_api_prompt(
            eff_prompt,
            unet_name=unet,
            clip_name=clip_name,
            width=width,
            height=height,
            seconds=seconds,
            seed=seed,
            steps=steps,
            turbo=bool(turbo and turbo_lora),
            turbo_lora_file=turbo_lora,
            loras=valid_loras,
            first_frame_name=first_frame_name,
            object_info=oi,
        )
        notes.extend(build_notes)

        item = self._poll_prompt(api_prompt, cancel_event=cancel_event, timeout_sec=1800.0, progress_cb=progress_cb)
        video_path: str | None = None
        for _nid, nout in (item.get("outputs") or {}).items():
            for bucket in ("videos", "gifs", "images"):
                for ent in (nout.get(bucket) or []):
                    fp = ent.get("fullpath") or ""
                    if fp and fp.lower().endswith((".mp4", ".webm", ".mov", ".mkv")) and os.path.isfile(fp):
                        video_path = os.path.abspath(fp)
                        break
                    fn = ent.get("filename") or ""
                    if not fn.lower().endswith((".mp4", ".webm", ".mov", ".mkv")):
                        continue
                    sub = ent.get("subfolder") or ""
                    itype = ent.get("type") or "output"
                    if itype != "output":
                        continue
                    local_cand = os.path.join(self.output_base, sub, fn) if sub else os.path.join(self.output_base, fn)
                    if os.path.isfile(local_cand):
                        video_path = os.path.abspath(local_cand)
                    else:
                        video_path = self._download_view_file(fn, sub, itype, "h3_video")
                    break
                if video_path:
                    break
            if video_path:
                break
        if not video_path or not os.path.isfile(video_path):
            raise RuntimeError("H3 動画 ComfyUI は完了しましたが MP4 出力が見つかりませんでした")

        poster_path = os.path.splitext(video_path)[0] + "_poster.jpg"
        _extract_video_poster(video_path, poster_path)
        dur = _probe_video_duration(video_path) or float(seconds)
        return {
            "video": video_path,
            "poster": poster_path if os.path.isfile(poster_path) else None,
            "seed": actual_seed,
            "elapsed": round(time.time() - t0, 1),
            "resolution": f"{width}x{height}",
            "duration": round(dur, 2),
            "bytes": os.path.getsize(video_path),
            "te_mode": te_mode,
            "notes": base._dedup(notes),
            "prompt_submitted": eff_prompt,
        }


def _extract_video_poster(video_path: str, poster_path: str) -> bool:
    if not shutil.which("ffmpeg"):
        return False
    try:
        r = subprocess.run(
            ["ffmpeg", "-y", "-i", video_path, "-vframes", "1", "-q:v", "4", poster_path],
            capture_output=True,
            timeout=30,
        )
        return r.returncode == 0 and os.path.isfile(poster_path)
    except Exception:
        return False


def _probe_video_duration(video_path: str) -> float | None:
    if not shutil.which("ffprobe"):
        return None
    try:
        r = subprocess.run(
            [
                "ffprobe", "-v", "error", "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1", video_path,
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if r.returncode == 0 and r.stdout.strip():
            return float(r.stdout.strip())
    except Exception:
        pass
    return None


# ---------------------------------------------------------------------------
# HTTP Range (206 Partial Content) ストリーミング応答（ExoPlayer 対応）
# ---------------------------------------------------------------------------
def _serve_range_file(path: str, request: Request, media_type: str = "video/mp4") -> StreamingResponse:
    size = os.path.getsize(path)
    range_hdr = request.headers.get("range") or request.headers.get("Range")
    start, end = 0, size - 1
    status = 200
    if range_hdr and range_hdr.startswith("bytes="):
        spec = range_hdr[6:].split(",")[0].strip()
        if "-" in spec:
            s_part, e_part = spec.split("-", 1)
            try:
                if s_part:
                    start = max(0, int(s_part))
                    end = min(size - 1, int(e_part)) if e_part else size - 1
                elif e_part:
                    suffix = max(1, int(e_part))
                    start = max(0, size - suffix)
                    end = size - 1
                else:
                    raise ValueError("empty range")
            except ValueError:
                return JSONResponse(
                    {"error": "Range Not Satisfiable"},
                    status_code=416,
                    headers={"Content-Range": f"bytes */{size}"},
                )
            if start <= end < size:
                status = 206
            else:
                return JSONResponse(
                    {"error": "Range Not Satisfiable"},
                    status_code=416,
                    headers={"Content-Range": f"bytes */{size}"},
                )
    length = end - start + 1

    def _iter_chunks():
        with open(path, "rb") as fh:
            fh.seek(start)
            rem = length
            while rem > 0:
                chunk = fh.read(min(256 * 1024, rem))
                if not chunk:
                    break
                rem -= len(chunk)
                yield chunk

    headers = {
        "Accept-Ranges": "bytes",
        "Content-Length": str(length),
        "Cache-Control": "private, max-age=86400",
        "Content-Disposition": f'inline; filename="{os.path.basename(path)}"',
    }
    if status == 206:
        headers["Content-Range"] = f"bytes {start}-{end}/{size}"
    return StreamingResponse(_iter_chunks(), status_code=status, media_type=media_type, headers=headers)


# ---------------------------------------------------------------------------
# 統合 JobStore & GpuWorker（image + i2v + t2v）
# ---------------------------------------------------------------------------
class UnifiedJobStore(base.JobStore):
    def create(self, kind: str, params: dict[str, Any], label: str = "") -> dict[str, Any]:
        job = super().create(kind, params, label=label)
        with self.lock:
            job["backend"] = BACKEND_NAME
            self.save(job)
        return job

    def public(self, job: dict[str, Any]) -> dict[str, Any]:
        d = json.loads(json.dumps(job))
        res = d.get("result")
        if isinstance(res, dict):
            jid = d["id"]
            imgs = res.pop("images", None) or []
            vid = res.pop("video", None)
            poster = res.pop("poster", None)
            res.pop("raw_video", None)
            res["clips"] = []
            res["video_url"] = f"/v1/jobs/{jid}/video" if vid else None
            res["poster_url"] = f"/v1/jobs/{jid}/poster.jpg" if poster else None
            res["image_urls"] = [f"/v1/jobs/{jid}/images/{i}" for i in range(len(imgs))]
            res["thumb_urls"] = [f"/v1/jobs/{jid}/images/{i}/thumb.jpg" for i in range(len(imgs))]
        return d


class UnifiedGpuWorker(threading.Thread):
    def __init__(
        self,
        store: UnifiedJobStore,
        backend: UnifiedBackend,
        state: UnifiedState,
        assets: base.AssetStore,
        llm: base.OpenRouterChatClient,
    ):
        super().__init__(daemon=True, name="unified-gpu-worker")
        self.store = store
        self.backend = backend
        self.state = state
        self.assets = assets
        self.llm = llm
        self.q: queue.Queue[str] = queue.Queue()
        self.cancels: dict[str, threading.Event] = {}
        self.current: str | None = None
        self._stop = threading.Event()

    def submit(self, jid: str) -> None:
        self.q.put(jid)

    def queue_len(self) -> int:
        return self.q.qsize()

    def cancel(self, jid: str) -> str:
        ev = self.cancels.get(jid)
        if ev is not None:
            ev.set()
            self.backend.interrupt()
        with self.store.lock:
            job = self.store.jobs.get(jid)
            if not job:
                return "not_found"
            if job.get("state") == "queued":
                job["state"] = "cancelled"
                job["finished_at"] = time.time()
                job["progress"] = {"pct": 0.0, "stage": "cancelled", "message": "中断しました", "eta_min": 0.0, "elapsed_sec": 0.0}
                self.store.save(job)
                pub = self.store.public(job)
                res_state = "cancelled"
            else:
                pub = None
                res_state = str(job.get("state") or "running")
        if pub is not None:
            self.store.broadcast({"type": "job.update", "job": pub})
        return res_state

    def stop(self) -> None:
        self._stop.set()

    def run(self) -> None:
        while not self._stop.is_set():
            try:
                jid = self.q.get(timeout=0.5)
            except queue.Empty:
                continue
            t0 = time.time()
            ev = threading.Event()
            with self.store.lock:
                self.cancels[jid] = ev
                job = self.store.claim_queued(jid, t0)
                if job is None:
                    self.cancels.pop(jid, None)
                    continue
            self._run_job(job, ev, t0)

    def _translate_for_video(self, text_ja: str) -> str | None:
        if not self.llm.openrouter_key and not self.llm.xai_key:
            return None
        for prov, mid in self.llm.candidate_chain():
            try:
                raw = self.llm._call_one(
                    prov, mid,
                    [{"role": "system", "content": VIDEO_TRANSLATE_SYSTEM}, {"role": "user", "content": text_ja}],
                )
                obj = base._extract_json_obj(raw)
                if obj and str(obj.get("english") or "").strip():
                    return str(obj["english"]).strip()
            except base._AuthFatalError:
                break
            except Exception:
                continue
        return None

    def _run_job(self, job: dict[str, Any], ev: threading.Event, t0: float) -> None:
        jid = job["id"]
        kind = str(job.get("kind") or "image")
        self.current = jid
        p = job.get("params") or {}
        try:
            if kind in ("i2v", "t2v"):
                self._run_video_job(jid, kind, p, ev, t0)
            else:
                self._run_image_job(jid, p, ev, t0)
        except base.H3ImageCancelled as e:
            self.store.update(
                jid, state="cancelled", finished_at=time.time(), error=str(e)[:300],
                progress={"pct": 0.0, "stage": "cancelled", "message": "中断しました", "eta_min": 0.0, "elapsed_sec": round(time.time() - t0, 1)},
            )
        except Exception as e:
            tb = traceback.format_exc().strip().splitlines()[-3:]
            self.store.update(
                jid, state="failed", finished_at=time.time(),
                error=(str(e)[:600] + "\n" + "\n".join(tb))[:1200],
                progress={"pct": 0.0, "stage": "failed", "message": str(e)[:200], "eta_min": 0.0, "elapsed_sec": round(time.time() - t0, 1)},
            )
        finally:
            self.cancels.pop(jid, None)
            self.current = None

    def _run_image_job(self, jid: str, p: dict[str, Any], ev: threading.Event, t0: float) -> None:
        todo = base._expand_image_prompts(p)
        total = len(todo)
        with self.state.lock:
            eng = self.state.image_engine
            state_ckpt = self.state.checkpoint_by_engine.get(eng)
            state_loras = list(self.state.loras_by_engine.get(eng) or [])
        tuning = {**self.state.effective_tuning(eng), **(p.get("tuning") or {})}
        if eng == "krea2":
            w = int(p.get("width") or KREA2_DEFAULT_SIZE[0])
            h = int(p.get("height") or KREA2_DEFAULT_SIZE[1])
            sec_est = KREA2_SEC_PER_IMAGE
        else:
            w, h = base.resolve_resolution(p.get("width"), p.get("height"), megapixels=tuning.get("krea2_megapixels", 16))
            sec_est = base.SEC_PER_IMAGE
        ckpt = p.get("ckpt") or state_ckpt
        loras = p.get("loras") if p.get("loras") is not None else state_loras
        ref_path = self.assets.path(p["image_asset"]) if p.get("image_asset") else None

        self.store.update(
            jid, state="running",
            progress={"pct": 0.0, "stage": "running", "message": f"0/{total} 枚 ({eng})", "eta_min": round(total * sec_est / 60.0, 1), "elapsed_sec": 0.0},
        )
        images: list[str] = []
        seeds: list[int] = []
        notes: list[str] = []
        fail_streak = transient = failed = 0
        base_seed = p.get("seed")

        with base.GPU_LOCK:
            for i, prompt_one in enumerate(todo):
                if ev.is_set():
                    raise base.H3ImageCancelled(f"中断しました（{len(images)}/{total} 枚まで生成済み）")
                self.store.set_progress(
                    jid, pct=round(i / max(1, total) * 100.0, 1), stage="running",
                    message=f"{i}/{total} 枚 完了 ({eng})",
                    elapsed_sec=round(time.time() - t0, 1),
                    eta_min=round(max(0.0, (total - i) * sec_est / 60.0), 1),
                )
                one_seed = (int(base_seed) + i) if (base_seed is not None and int(base_seed) >= 0) else None
                try:
                    r = self.backend.generate_image(
                        eng, prompt_one, width=w, height=h, tuning=tuning, ckpt=ckpt, loras=loras,
                        ref_image_path=ref_path, ref_denoise=float(p.get("ref_denoise", 0.65)),
                        negative=str(p.get("negative") or ""), seed=one_seed, cancel_event=ev,
                    )
                except base.H3ImageCancelled:
                    raise
                except (requests.exceptions.Timeout, requests.exceptions.ConnectionError, TimeoutError) as e:
                    transient += 1; failed += 1
                    notes.append(f"[{i + 1}/{total}] 一過性エラー: {str(e)[:140]}")
                    if transient >= 5:
                        break
                    continue
                except Exception as e:
                    fail_streak += 1; failed += 1
                    notes.append(f"[{i + 1}/{total}] 失敗: {str(e)[:200]}")
                    if fail_streak >= (2 if not images else 3):
                        break
                    continue
                fail_streak = transient = 0
                images.extend(r.get("files") or [])
                if r.get("seed") is not None:
                    seeds.append(int(r["seed"]))
                notes.extend(r.get("notes") or [])

        notes = base._dedup(notes)
        if not images:
            raise RuntimeError("画像が 1 枚も生成できませんでした: " + ("; ".join(notes[:3]) or "原因不明"))
        total_bytes = sum(os.path.getsize(x) for x in images if os.path.isfile(x))
        self.store.update(
            jid, state="done", finished_at=time.time(),
            result={
                "images": images, "seeds": seeds, "failed": failed, "notes": notes,
                "seed": seeds[0] if seeds else None, "elapsed": round(time.time() - t0, 1),
                "resolution": f"{w}x{h}", "bytes": total_bytes or None, "prompt_submitted": todo[0],
            },
            progress={"pct": 100.0, "stage": "done", "message": "完了", "eta_min": 0.0, "elapsed_sec": round(time.time() - t0, 1)},
        )

    def _run_video_job(self, jid: str, kind: str, p: dict[str, Any], ev: threading.Event, t0: float) -> None:
        res_key = str(p.get("res") or "768x1344")
        w, h = H3_VIDEO_RESOLUTIONS.get(res_key, (768, 1344))
        sec = max(4.0, min(15.0, float(p.get("seconds") or 5.0)))
        turbo = bool(p.get("turbo", True))
        has_turbo = bool(turbo and self.backend.find_video_turbo_lora())
        steps = int(p.get("steps") or (8 if has_turbo else 20))
        first_frame = self.assets.path(p["image_asset"]) if (kind == "i2v" and p.get("image_asset")) else None
        if kind == "i2v" and not first_frame:
            raise RuntimeError("I2V には開始フレーム画像が必要です")

        prompt_built, _warns = compose_h3_video_prompt(
            str(p.get("prompt") or ""),
            act=p.get("act"),
            intensity=p.get("intensity"),
            camera=str(p.get("camera") or "fixed"),
            dialogue=p.get("dialogue"),
            translator=self._translate_for_video,
        )
        est_sec = max(90.0, sec * (18.0 if turbo else 45.0))
        self.store.update(
            jid, state="running",
            progress={"pct": 5.0, "stage": "running", "message": f"動画生成中 ({kind.upper()} {w}x{h})", "eta_min": round(est_sec / 60.0, 1), "elapsed_sec": 0.0},
        )

        def _prog(elapsed: float) -> None:
            pct = min(92.0, round(5.0 + (elapsed / est_sec) * 85.0, 1))
            self.store.set_progress(
                jid, pct=pct, stage="running", message=f"動画生成中 ({int(elapsed)}秒経過)",
                elapsed_sec=round(elapsed, 1), eta_min=round(max(0.2, (est_sec - elapsed) / 60.0), 1),
            )

        with base.GPU_LOCK:
            r = self.backend.generate_video(
                prompt_built,
                width=w, height=h, seconds=sec,
                seed=p.get("seed"), steps=steps, turbo=turbo,
                loras=p.get("loras"), first_frame_path=first_frame,
                cancel_event=ev, progress_cb=_prog,
            )
        self.store.update(
            jid, state="done", finished_at=time.time(),
            result=r,
            progress={"pct": 100.0, "stage": "done", "message": "完了", "eta_min": 0.0, "elapsed_sec": round(time.time() - t0, 1)},
        )


def _plan_turn_for_engine(
    llm: base.OpenRouterChatClient,
    engine: str,
    user_text: str,
    history: list[dict[str, Any]],
    *,
    has_ref: bool = False,
    last_prompt: str = "",
    scene_hints: list[str] | None = None,
) -> tuple[dict[str, Any], str]:
    """H3-Image と Krea2 でシステムプロンプトを切り替えて LLM ターンを実行する。"""
    if engine != "krea2":
        return llm.plan_turn(user_text, history, has_ref=has_ref, last_prompt=last_prompt, scene_hints=scene_hints)
    if not llm.openrouter_key and not llm.xai_key:
        return llm._direct_fallback(user_text, has_ref=has_ref, reason="API キー未設定"), "direct-fallback"
    sys_msg = KREA2_CHAT_SYSTEM
    extra = []
    if has_ref:
        extra.append("An attached reference image is active for img2img composition/pose guidance.")
    if last_prompt:
        extra.append(f"Previous prompt:\n{last_prompt[:600]}")
    if scene_hints:
        extra.append("Unused scene ideas:\n- " + "\n- ".join(scene_hints[:6]))
    if extra:
        sys_msg += "\n\nCONTEXT:\n" + "\n\n".join(extra)
    msgs = [{"role": "system", "content": sys_msg}]
    for h in history[-8:]:
        r = h.get("role")
        if r in ("user", "assistant"):
            msgs.append({"role": r, "content": str(h.get("text") or "")[:600]})
    msgs.append({"role": "user", "content": user_text})
    for prov, mid in llm.candidate_chain():
        try:
            raw = llm._call_one(prov, mid, msgs)
            obj = base._extract_json_obj(raw)
            if isinstance(obj, dict) and obj.get("action") in ("generate", "reply"):
                return obj, f"{prov}:{mid}"
        except base._AuthFatalError:
            break
        except Exception:
            continue
    return llm._direct_fallback(user_text, has_ref=has_ref, reason="全モデル応答失敗"), "direct-fallback"


# ---------------------------------------------------------------------------
# FastAPI 統合アプリ構築
# ---------------------------------------------------------------------------
def build_unified_app(
    *,
    backend: UnifiedBackend,
    state: UnifiedState,
    assets: base.AssetStore,
    review: base.ReviewStore,
    store: UnifiedJobStore,
    worker: UnifiedGpuWorker,
    llm: base.OpenRouterChatClient,
    token: str,
    data_dir: str,
) -> FastAPI:
    app = FastAPI(title="synbai_unified_colab_server", version=__version__, docs_url=None, redoc_url=None)
    app.state.backend = backend
    app.state.app_state = state
    app.state.assets = assets
    app.state.review = review
    app.state.store = store
    app.state.worker = worker
    app.state.llm = llm
    app.state.token = token

    chat_busy = {"turn": False}
    chat_cancel: dict[str, threading.Event | None] = {"ev": None}

    @app.middleware("http")
    async def auth_mw(request: Request, call_next):
        p = request.url.path
        if p in ("/", "/v1/health") or p.startswith("/v1/ws") or p.startswith("/dl/"):
            return await call_next(request)
        if not base.check_bearer(request.headers.get("Authorization", ""), token):
            return base._json_error(401, "認証が必要です（Authorization: Bearer <token>）")
        return await call_next(request)

    @app.get("/")
    async def h_root():
        return {"name": "synbai_unified_colab_server", "version": __version__, "api": "/v1"}

    @app.get("/v1/health")
    async def h_health():
        stats = await asyncio.to_thread(backend.system_stats)
        gpu = None
        if stats and stats.get("devices"):
            d = stats["devices"][0]
            gpu = {
                "name": d.get("name"),
                "vram_total_mb": round(d.get("vram_total", 0) / 1048576),
                "vram_free_mb": round(d.get("vram_free", 0) / 1048576),
            }
        eff = state.effective_tuning("h3_image")
        te_file, te_mode, _ = await asyncio.to_thread(
            backend.pick_te, bool(int(round(float(eff.get("krea2_use_heretic_te", 1)))))
        )
        up = "up" if stats else "down"
        return {
            "ok": True,
            "backend": BACKEND_NAME,
            "version": __version__,
            "time": time.time(),
            "gpu": gpu,
            "comfy": {"h3": up, "krea2": up},
            "te_mode": te_mode,
            "te_file": te_file,
            "models_missing": [],
            "active_job": worker.current,
            "queue_len": worker.queue_len(),
        }

    def _current_image_engine() -> tuple[str, list[str]]:
        avail = backend.available_image_engines()
        with state.lock:
            cur = state.image_engine
            if cur not in avail:
                cur = avail[0]
                state.image_engine = cur
        return cur, avail

    @app.get("/v1/capabilities")
    async def h_capabilities():
        eng, engines = await asyncio.to_thread(_current_image_engine)
        has_vid = await asyncio.to_thread(backend.has_video)
        ckpts = await asyncio.to_thread(backend.list_checkpoints_for, eng)
        kinds = ["image"] + (["i2v", "t2v"] if has_vid else [])
        if eng == "krea2":
            size_def = {"width": KREA2_DEFAULT_SIZE[0], "height": KREA2_DEFAULT_SIZE[1]}
            size_max = KREA2_MAX_DIM
            t_range, t_def, presets, spi = KREA2_TUNE_RANGE, KREA2_TUNE_DEFAULTS, KREA2_SAMPLING_PRESETS, KREA2_SEC_PER_IMAGE
        else:
            size_def = {"width": base.DEFAULT_SIZE_PORTRAIT[0], "height": base.DEFAULT_SIZE_PORTRAIT[1]}
            size_max = base.MAX_DIM
            t_range, t_def, presets, spi = base.TUNE_RANGE, base.TUNE_DEFAULTS, base.SAMPLING_PRESETS, base.SEC_PER_IMAGE

        return {
            "kinds": kinds,
            "resolutions": list(H3_VIDEO_RESOLUTIONS.keys()) if has_vid else ["3328x4992", "4096x4096", "4992x3328"],
            "megapixels": [4.0, 16.0],
            "acts": [{"key": k, "ja": v["ja"]} for k, v in H3_ACT_PRESETS.items()] if has_vid else [],
            "intensities": list(H3_INTENSITY.keys()) if has_vid else [],
            "cameras": ["fixed", "dynamic"] if has_vid else ["fixed"],
            "seconds": {"min": 4, "max": 15, "default": 5},
            "turbo_default": True,
            "steps_default": 8 if has_vid else 6,
            "sigma_shift_default": {"video": 12.0, "audio": 5.0},
            "finishing_default": {"vfi": False, "loudnorm": False, "mosaic": False, "grain": False},
            "features": {
                "krea2": "krea2" in engines,
                "h3_image": "h3_image" in engines,
                "h3_video": has_vid,
                "llm_free_only": llm.free_only,
            },
            "image": {
                "engines": engines,
                "engine_current": eng,
                "checkpoints": ckpts,
                "checkpoint_default": backend.default_checkpoint_for(eng, ckpts),
                "scene_types": ["solo", "pov", "oral", "sex", "lesbian"],
                "size_default": size_def,
                "size_max": size_max,
                "count_max": base.MAX_BATCH,
                "pool_max": base.MAX_POOL,
                "tuning_range": t_range,
                "tuning_default": t_def,
                "sampling_presets": presets,
                "sec_per_image": spi,
            },
        }

    # ---- 画像エンジン切替 -----------------------------------------------------
    @app.get("/v1/krea2/engine")
    async def h_engine_get():
        cur, avail = await asyncio.to_thread(_current_image_engine)
        return {"ok": True, "current": cur, "available": avail}

    @app.put("/v1/krea2/engine")
    async def h_engine_put(request: Request):
        try:
            body = await request.json()
        except Exception:
            return base._json_error(400, "JSON を読めません")
        req_eng = str(body.get("engine") or "").strip().lower()
        _, avail = await asyncio.to_thread(_current_image_engine)
        if req_eng not in avail:
            return base._json_error(400, f"利用できないエンジンです: {req_eng} (利用可能: {avail})")
        with state.lock:
            state.image_engine = req_eng
        state.save()
        return {"ok": True, "current": req_eng, "available": avail}

    # ---- 会話 LLM モデル切替（Grok / Hermes / Skyfall / 無料枠 + API キー）----
    @app.get("/v1/krea2/llm")
    async def h_llm_get():
        return {
            "ok": True,
            "current": base.current_llm_id(llm),
            "free_only": llm.free_only,
            "has_key": bool(llm.openrouter_key or llm.xai_key),
            "presets": base.LLM_PRESETS,
        }

    @app.put("/v1/krea2/llm")
    async def h_llm_put(request: Request):
        try:
            body = await request.json()
        except Exception:
            return base._json_error(400, "JSON を読めません")
        model = str(body.get("model") or "").strip()
        raw_key = body.get("openrouter_api_key")
        if raw_key is not None:
            k = str(raw_key).strip()
            if k:
                llm.openrouter_key = k
                llm._cooldown.clear()
                base.save_openrouter_key(data_dir, k)
        if not model and raw_key is None:
            return base._json_error(400, "model または openrouter_api_key が必要です")
        if model:
            allowed = {p["id"] for p in base.LLM_PRESETS}
            if model not in allowed and "/" not in model:
                return base._json_error(400, f"不正なモデル ID: {model}")
            cur = base.apply_llm_selection(llm, model)
            with state.lock:
                state.llm_model = cur
            state.save()
        else:
            cur = base.current_llm_id(llm)
        return {
            "ok": True,
            "current": cur,
            "free_only": llm.free_only,
            "has_key": bool(llm.openrouter_key or llm.xai_key),
            "presets": base.LLM_PRESETS,
        }

    # ---- 動画プロンプトプレビュー ---------------------------------------------
    @app.post("/v1/preview")
    async def h_preview(request: Request):
        try:
            body = await request.json()
        except Exception:
            return base._json_error(400, "JSON を読めません")
        prompt = str(body.get("prompt") or "")
        g = base.guard_adult_text(prompt)
        if g:
            return base._json_error(400, g)
        built, warns = await asyncio.to_thread(
            compose_h3_video_prompt,
            prompt,
            act=body.get("act"),
            intensity=body.get("intensity"),
            camera=str(body.get("camera") or "fixed"),
            dialogue=body.get("dialogue"),
            translator=worker._translate_for_video,
        )
        return {"prompt_in": prompt, "prompt_submitted": built, "warnings": warns}

    # ---- ペアリング（1 回限り）------------------------------------------------
    @app.get("/dl/{secret}/pair.json")
    async def h_pair(secret: str):
        if not base.hmac_eq(secret, base.token_fingerprint(token)):
            return base._json_error(404, "not found")
        flag = os.path.join(data_dir, "pair_once")
        if not os.path.exists(flag):
            return base._json_error(404, "ペアリングは有効ではありません（Colab 起動セルを再実行してください）")
        try:
            os.remove(flag)
        except OSError:
            return base._json_error(404, "not found")
        return JSONResponse(
            {"token": token, "backend": BACKEND_NAME, "version": __version__},
            headers={"Cache-Control": "no-store"},
        )

    # ---- 素材 -----------------------------------------------------------------
    @app.post("/v1/assets")
    async def h_asset_put(file: UploadFile = File(...)):
        data = await file.read()
        if len(data) > base.MAX_UPLOAD_BYTES:
            return base._json_error(413, "ファイルが大きすぎます")
        try:
            meta = await asyncio.to_thread(assets.put, file.filename or "upload.png", data)
        except ValueError as e:
            return base._json_error(400, str(e))
        return JSONResponse(meta, status_code=201)

    @app.get("/v1/assets")
    async def h_asset_list(limit: int = 100):
        return assets.list(limit)

    @app.get("/v1/assets/{aid}")
    async def h_asset_get(aid: str):
        p = assets.path(aid)
        if not p:
            return base._json_error(404, "素材がありません")
        return FileResponse(p, headers={"Cache-Control": "private, max-age=86400"})

    @app.get("/v1/assets/{aid}/thumb.jpg")
    async def h_asset_thumb(aid: str):
        p = await asyncio.to_thread(assets.thumb, aid)
        if not p:
            return base._json_error(404, "サムネイルを作れません")
        return FileResponse(p, headers={"Cache-Control": "private, max-age=86400"})

    # ---- ジョブ（image / i2v / t2v）-------------------------------------------
    @app.post("/v1/jobs")
    async def h_job_create(request: Request):
        try:
            body = await request.json()
        except Exception:
            return base._json_error(400, "JSON を読めません")
        kind = str(body.get("kind") or "")
        has_vid = await asyncio.to_thread(backend.has_video)
        supported = ["image"] + (["i2v", "t2v"] if has_vid else [])
        if kind not in supported:
            return base._json_error(501, f"kind={kind} は現在のサーバー構成では未対応です", supported=supported)
        params = dict(body.get("params") or {})
        prompt = str(params.get("prompt") or "").strip()
        pool = [str(x).strip() for x in (params.get("prompt_pool") or []) if str(x).strip()]
        if kind == "image" and not prompt and not pool:
            return base._json_error(400, "prompt または prompt_pool が必要です")
        if kind == "i2v" and not params.get("image_asset"):
            return base._json_error(400, "I2V には開始フレーム画像 (image_asset) が必要です")
        if kind == "t2v" and not prompt and not params.get("act"):
            return base._json_error(400, "T2V には prompt または act が必要です")
        for txt in ([prompt] if prompt else []) + pool:
            g = base.guard_adult_text(txt)
            if g:
                return base._json_error(400, g)
        if params.get("image_asset") and not assets.get(params["image_asset"]):
            return base._json_error(400, f"素材がありません: {params['image_asset']}")
        job = store.create(kind, params, label=str(body.get("label") or prompt[:24] or kind.upper()))
        worker.submit(job["id"])
        return JSONResponse(store.public(job), status_code=201)

    @app.get("/v1/jobs")
    async def h_job_list(request: Request, since: float | None = None, limit: int = 100):
        return store.list_public(state=request.query_params.get("state"), since=since, limit=limit)

    @app.get("/v1/jobs/{jid}")
    async def h_job_get(jid: str):
        pub = store.get_public(jid)
        if not pub:
            return base._json_error(404, "ジョブがありません")
        return pub

    @app.post("/v1/jobs/{jid}/cancel")
    async def h_job_cancel(jid: str):
        if not store.get(jid):
            return base._json_error(404, "ジョブがありません")
        st = await asyncio.to_thread(worker.cancel, jid)
        return {"id": jid, "state": st, "job": store.get_public(jid)}

    @app.delete("/v1/jobs/{jid}")
    async def h_job_delete(jid: str):
        job = store.get(jid)
        if not job:
            return base._json_error(404, "ジョブがありません")
        if job.get("state") in ("preparing", "running", "post"):
            return base._json_error(409, "実行中のジョブは削除できません（先に cancel）")
        store.delete(jid)
        return {"ok": True}

    @app.get("/v1/jobs/{jid}/video")
    async def h_job_video(jid: str, request: Request):
        job = store.get(jid)
        raw = ((job or {}).get("result") or {}).get("video")
        p = base.safe_subpath(raw, backend.output_base) if raw else None
        if not p:
            return base._json_error(404, "動画がありません")
        return _serve_range_file(p, request, media_type="video/mp4")

    @app.get("/v1/jobs/{jid}/poster.jpg")
    async def h_job_poster(jid: str):
        job = store.get(jid)
        raw = ((job or {}).get("result") or {}).get("poster")
        p = base.safe_subpath(raw, backend.output_base) if raw else None
        if not p:
            return base._json_error(404, "サムネイルがありません")
        return FileResponse(p, headers={"Cache-Control": "private, max-age=86400"})

    def _job_image_path(job: dict[str, Any] | None, n_val: int) -> str | None:
        if not job or not isinstance(job.get("result"), dict):
            return None
        imgs = job["result"].get("images") or []
        try:
            raw = imgs[int(n_val)]
        except (ValueError, IndexError):
            return None
        return base.safe_subpath(raw, backend.output_base)

    @app.get("/v1/jobs/{jid}/images")
    async def h_job_images(jid: str):
        job = store.get(jid)
        if not job:
            return base._json_error(404, "ジョブがありません")
        r = job.get("result") or {}
        n = len(r.get("images") or [])
        return {
            "job_id": job["id"], "count": n, "failed": int(r.get("failed") or 0),
            "notes": list(r.get("notes") or []), "seeds": list(r.get("seeds") or []),
            "items": [
                {"index": i, "url": f"/v1/jobs/{job['id']}/images/{i}", "thumb_url": f"/v1/jobs/{job['id']}/images/{i}/thumb.jpg"}
                for i in range(n)
            ],
        }

    @app.get("/v1/jobs/{jid}/images/{n}")
    async def h_job_image(jid: str, n: int):
        p = _job_image_path(store.get(jid), n)
        if not p:
            return base._json_error(404, "画像がありません")
        return FileResponse(p, headers={"Cache-Control": "private, max-age=86400"})

    @app.get("/v1/jobs/{jid}/images/{n}/thumb.jpg")
    async def h_job_image_thumb(jid: str, n: int, size: int = 512):
        p = _job_image_path(store.get(jid), n)
        if not p:
            return base._json_error(404, "画像がありません")
        sz = max(256, min(1600, int(size or 512)))
        suffix = f"_{sz}.jpg" if sz != 512 else ".jpg"
        out = os.path.join(os.path.dirname(p), ".thumb", os.path.splitext(os.path.basename(p))[0] + suffix)
        if not os.path.isfile(out):
            await asyncio.to_thread(base.make_image_thumb, p, out, sz, 88 if sz >= 1024 else 85)
        if not os.path.isfile(out):
            return base._json_error(500, "サムネイルを作れません")
        return FileResponse(out, headers={"Cache-Control": "private, max-age=86400"})

    # ---- 会話チャット（現在選択中の画像エンジンで実行）--------------------------
    def _append_msg(role: str, text: str, tools: list[str] | None = None) -> None:
        with state.lock:
            state.chat_history.append({"role": role, "text": text, "tools": list(tools or [])})
            state.chat_history = state.chat_history[-80:]
        store.broadcast({"type": "chat.message", "channel_id": base.SESSION, "role": role, "text": text})

    @app.post("/v1/krea2/chat")
    async def h_chat(request: Request):
        try:
            body = await request.json()
        except Exception:
            return base._json_error(400, "JSON を読めません")
        text = str(body.get("text") or "").strip()
        if not text:
            return base._json_error(400, "text が空です")
        g = base.guard_adult_text(text)
        if g:
            return base._json_error(400, g)
        if chat_busy["turn"]:
            return base._json_error(409, "前のターンがまだ動いています（停止ボタンで中断できます）")

        aid = body.get("image_asset") or body.get("ref_asset")
        if aid:
            p = assets.path(str(aid))
            if not p:
                return base._json_error(400, f"添付画像が見つかりません: {aid}")
            ref_path_for_turn: str | None = p
        else:
            ref_path_for_turn = None
        with state.lock:
            state.ref_image = ref_path_for_turn

        ev = threading.Event()
        chat_busy["turn"] = True
        chat_cancel["ev"] = ev
        _append_msg("user", text)

        async def _run_turn():
            try:
                eng, _ = await asyncio.to_thread(_current_image_engine)
                want_pool = any(k in text for k in ("おまかせ", "いろいろ", "バリエーション", "ランダム"))
                scene_hints = state.pop_unused_scenes(6) if want_pool else []
                with state.lock:
                    hist_snap = list(state.chat_history[:-1])
                    prev_prompt = state.last_prompt
                plan, model_used = await asyncio.to_thread(
                    _plan_turn_for_engine,
                    llm, eng, text, hist_snap,
                    has_ref=bool(ref_path_for_turn),
                    last_prompt=prev_prompt,
                    scene_hints=scene_hints,
                )
                reply = str(plan.get("reply") or "").strip()
                action = str(plan.get("action") or "reply")
                prompts = [str(x).strip() for x in (plan.get("prompts") or []) if str(x).strip()]
                if action != "generate" or not prompts:
                    _append_msg("assistant", reply or "ご希望のシーンや雰囲気を教えてください。")
                    return
                if ref_path_for_turn and eng == "h3_image":
                    prompts = [pr if "<Picture 1>" in pr else f"Refining <Picture 1>, {pr}" for pr in prompts]
                for pr in prompts:
                    if base.guard_adult_text(pr):
                        _append_msg("assistant", "安全ガードにより生成を中止しました（成人表現のみ対応）。")
                        return
                try:
                    cpp = max(1, min(20, int(plan.get("count_per_prompt") or 1)))
                except (TypeError, ValueError):
                    cpp = 1
                todo = [p_one for p_one in prompts for _ in range(cpp)][: base.MAX_BATCH]
                ori = str(plan.get("orientation") or "portrait")
                eff = state.effective_tuning(eng)
                if eng == "krea2":
                    w, h = (1536, 1024) if ori == "landscape" else ((1280, 1280) if ori == "square" else KREA2_DEFAULT_SIZE)
                else:
                    w, h = base.resolve_resolution(None, None, megapixels=eff.get("krea2_megapixels", 16), orientation=ori)
                with state.lock:
                    ckpt = state.checkpoint_by_engine.get(eng)
                    loras = list(state.loras_by_engine.get(eng) or [])

                if reply:
                    _append_msg("assistant", f"{reply}\n（{eng.upper()} / {len(todo)} 枚 / {w}x{h} / LLM: {model_used}）", tools=[f"generate_{eng}"])

                ok_count = fail_count = 0
                notes: list[str] = []

                def _gen_batch():
                    nonlocal ok_count, fail_count
                    fail_streak = 0
                    with base.GPU_LOCK:
                        for idx, pr in enumerate(todo):
                            if ev.is_set():
                                break
                            try:
                                r = backend.generate_image(
                                    eng, pr, width=w, height=h, tuning=eff, ckpt=ckpt, loras=loras,
                                    ref_image_path=ref_path_for_turn, cancel_event=ev,
                                )
                                for fpath in (r.get("files") or []):
                                    review.register(fpath, {"variant": eng, "seed": r.get("seed"), "width": w, "height": h, "prompt": pr[:200]})
                                    ok_count += 1
                                with state.lock:
                                    state.last_prompt = pr
                                notes.extend(r.get("notes") or [])
                                fail_streak = 0
                            except base.H3ImageCancelled:
                                break
                            except Exception as e:
                                fail_count += 1; fail_streak += 1
                                notes.append(f"[{idx + 1}/{len(todo)}] 失敗: {str(e)[:180]}")
                                if fail_streak >= (2 if ok_count == 0 else 3):
                                    break

                await asyncio.to_thread(_gen_batch)
                summary = [f"✅ 生成完了: {ok_count} 枚（{eng.upper()} / {w}x{h} / 検品へどうぞ）"]
                if fail_count:
                    summary.append(f"⚠️ 失敗: {fail_count} 枚")
                if ev.is_set():
                    summary.append("⏹ 中断しました")
                dn = base._dedup(notes)
                if dn:
                    summary.append("注記: " + " / ".join(dn[:4]))
                if int(round(float(eff.get("krea2_show_prompt", 1)))) and prompts:
                    summary.append(f"\n[prompt]\n{prompts[0][:500]}")
                _append_msg("assistant", "\n".join(summary))
            except Exception as e:
                _append_msg("assistant", f"❌ 会話エラー: {str(e)[:300]}")
            finally:
                chat_busy["turn"] = False
                chat_cancel["ev"] = None
                state.save()
                store.broadcast({"type": "chat.done", "channel_id": base.SESSION})

        asyncio.create_task(_run_turn())
        return {"ok": True, "accepted": True}

    @app.get("/v1/krea2/chat/history")
    async def h_chat_history(limit: int = 40):
        n = max(1, min(200, int(limit)))
        with state.lock:
            msgs = list(state.chat_history[-n:])
        return {"messages": msgs, "busy": chat_busy["turn"]}

    @app.post("/v1/krea2/chat/reset")
    async def h_chat_reset():
        with state.lock:
            state.chat_history.clear()
            state.last_prompt = ""
        state.save()
        return {"ok": True}

    @app.post("/v1/krea2/chat/stop")
    async def h_chat_stop():
        ev = chat_cancel.get("ev")
        if ev is not None:
            ev.set()
        await asyncio.to_thread(backend.interrupt)
        return {"ok": True, "stopping": True}

    # ---- 設定（エンジン別に自動連動）------------------------------------------
    @app.get("/v1/krea2/tuning")
    async def h_tuning():
        eng, _ = await asyncio.to_thread(_current_image_engine)
        rng, defs = state._range_and_defaults(eng)
        presets = KREA2_SAMPLING_PRESETS if eng == "krea2" else base.SAMPLING_PRESETS
        with state.lock:
            ov = dict(state.tuning_by_engine.get(eng) or {})
        return {"effective": state.effective_tuning(eng), "overrides": ov, "defaults": defs, "range": rng, "presets": presets}

    @app.put("/v1/krea2/tuning")
    async def h_tuning_put(request: Request):
        try:
            body = await request.json()
        except Exception:
            return base._json_error(400, "JSON を読めません")
        eng, _ = await asyncio.to_thread(_current_image_engine)
        applied, errors = {}, []
        for k, v in (body.get("set") or {}).items():
            ok, msg = state.set_tuning_one(k, v, engine=eng)
            if ok:
                applied[k] = msg
            else:
                errors.append(msg)
        if body.get("reset"):
            with state.lock:
                state.tuning_by_engine[eng] = {}
        state.save()
        return {"ok": not errors, "applied": applied, "errors": errors, "effective": state.effective_tuning(eng)}

    @app.get("/v1/krea2/checkpoint")
    async def h_ckpt():
        eng, _ = await asyncio.to_thread(_current_image_engine)
        avail = await asyncio.to_thread(backend.list_checkpoints_for, eng)
        def_c = backend.default_checkpoint_for(eng, avail)
        with state.lock:
            sc = state.checkpoint_by_engine.get(eng)
        cur = sc if (sc in avail) else def_c
        return {"available": avail, "current": cur, "default": def_c}

    @app.put("/v1/krea2/checkpoint")
    async def h_ckpt_put(request: Request):
        try:
            body = await request.json()
        except Exception:
            return base._json_error(400, "JSON を読めません")
        eng, _ = await asyncio.to_thread(_current_image_engine)
        name = body.get("name")
        avail = await asyncio.to_thread(backend.list_checkpoints_for, eng)
        if not name:
            with state.lock:
                state.checkpoint_by_engine[eng] = None
            state.save()
            return {"ok": True, "current": backend.default_checkpoint_for(eng, avail)}
        if name not in avail:
            return base._json_error(400, f"見つからないチェックポイント ({eng}): {name}")
        with state.lock:
            state.checkpoint_by_engine[eng] = name
        state.save()
        return {"ok": True, "current": name}

    @app.get("/v1/krea2/loras")
    async def h_loras():
        eng, _ = await asyncio.to_thread(_current_image_engine)
        cands = await asyncio.to_thread(backend.list_loras_for, eng)
        with state.lock:
            stk = list(state.loras_by_engine.get(eng) or [])
        return {
            "stack": stk,
            "candidates": cands,
            "categories": [{"key": k, "label": la, "emoji": e} for k, la, e in base.LORA_CATEGORIES],
        }

    @app.put("/v1/krea2/loras")
    async def h_loras_put(request: Request):
        try:
            body = await request.json()
        except Exception:
            return base._json_error(400, "JSON を読めません")
        eng, _ = await asyncio.to_thread(_current_image_engine)
        stack = body.get("stack")
        if stack is None or not isinstance(stack, list):
            return base._json_error(400, "stack が必要です")
        await asyncio.to_thread(backend.sync_user_models, "lora")
        new_stack: list[dict[str, Any]] = []
        missing: list[str] = []
        for entry in stack:
            f = str(entry.get("file") or "")
            if not f or not backend.lora_exists(f):
                missing.append(f)
                continue
            try:
                st = float(entry.get("strength", 0.8))
            except (TypeError, ValueError):
                st = 0.8
            if not (0.0 <= st <= 2.0):
                return base._json_error(400, f"strength は 0.0〜2.0: {f} = {st}")
            new_stack.append({"file": f, "strength": st})
        with state.lock:
            state.loras_by_engine[eng] = new_stack
        state.save()
        return {"ok": not missing, "stack": new_stack, "missing": missing}

    @app.delete("/v1/krea2/loras")
    async def h_loras_delete():
        eng, _ = await asyncio.to_thread(_current_image_engine)
        with state.lock:
            state.loras_by_engine[eng] = []
        state.save()
        return {"ok": True, "stack": []}

    @app.get("/v1/krea2/scenes")
    async def h_scenes():
        return state.scene_status()

    @app.post("/v1/krea2/scenes")
    async def h_scenes_post(request: Request):
        try:
            body = await request.json()
        except Exception:
            return base._json_error(400, "JSON を読めません")
        if body.get("reset"):
            with state.lock:
                if body.get("all"):
                    state.scenes = list(base.SCENE_POOL_SEED)
                state.scenes_used = []
            state.save()
            return {"ok": True, "added": 0, **state.scene_status()}
        items = body.get("scenes") or []
        if isinstance(items, str):
            items = [x.strip() for x in re.split(r"[\n;；]+", items) if x.strip()]
        added = 0
        with state.lock:
            existing = set(state.scenes)
            for it in items:
                s = str(it).strip()
                if s and s not in existing and not base.guard_adult_text(s):
                    state.scenes.append(s)
                    existing.add(s)
                    added += 1
        state.save()
        return {"ok": True, "added": added, **state.scene_status()}

    # ---- 検品 & 配信 ----------------------------------------------------------
    @app.get("/v1/krea2/review")
    async def h_review():
        return review.public_review()

    @app.post("/v1/krea2/review/verdict")
    async def h_review_verdict(request: Request):
        try:
            body = await request.json()
        except Exception:
            return base._json_error(400, "JSON を読めません")
        if not isinstance(body, dict) or "sid" not in body or "verdict" not in body:
            return base._json_error(400, "sid と verdict が必要です")
        try:
            return review.set_verdict(str(body["sid"]), str(body["verdict"]))
        except KeyError as e:
            return base._json_error(404, str(e)[:200])
        except (ValueError, TypeError) as e:
            return base._json_error(400, str(e)[:200])

    @app.post("/v1/krea2/review/finalize")
    async def h_review_finalize(request: Request):
        try:
            body = await request.json()
        except Exception:
            body = {}
        out = await asyncio.to_thread(review.finalize, body.get("album"))
        store.broadcast({"type": "krea2.review.done", "result": out})
        return out

    @app.post("/v1/krea2/review/cancel")
    async def h_review_cancel():
        return {"ok": review.cancel()}

    @app.get("/v1/krea2/pending")
    async def h_pending():
        return review.public_pending()

    @app.post("/v1/krea2/select")
    async def h_select(request: Request):
        try:
            body = await request.json()
        except Exception:
            return base._json_error(400, "JSON を読めません")
        with review.lock:
            if body.get("clear"):
                review.selection.clear()
            for sid in (body.get("toggle") or []):
                if sid in review.selection:
                    review.selection.discard(sid)
                elif sid in review.pending:
                    review.selection.add(sid)
            if body.get("all"):
                review.selection.update(review.pending.keys())
            sel = sorted(review.selection)
        return {"selected": sel}

    @app.post("/v1/krea2/bulk_save")
    async def h_bulk_save(request: Request):
        try:
            body = await request.json()
        except Exception:
            body = {}
        return await asyncio.to_thread(review.bulk_save, body.get("album"))

    @app.get("/v1/krea2/images/{sid}")
    async def h_review_image(sid: str):
        p = review.resolve_path(sid)
        if not p:
            return base._json_error(404, "画像がありません")
        return FileResponse(p, headers={"Cache-Control": "private, max-age=86400"})

    @app.get("/v1/krea2/images/{sid}/thumb.jpg")
    async def h_review_image_thumb(sid: str, size: int = 512):
        p = review.resolve_path(sid)
        if not p:
            return base._json_error(404, "画像がありません")
        sz = max(256, min(1600, int(size or 512)))
        suffix = f"_{sz}.jpg" if sz != 512 else ".jpg"
        out = os.path.join(os.path.dirname(p), ".thumb", os.path.splitext(os.path.basename(p))[0] + suffix)
        if not os.path.isfile(out):
            await asyncio.to_thread(base.make_image_thumb, p, out, sz, 88 if sz >= 1024 else 85)
        if not os.path.isfile(out):
            return base._json_error(500, "サムネイルを作れません")
        return FileResponse(out, headers={"Cache-Control": "private, max-age=86400"})

    # ---- WebSocket ------------------------------------------------------------
    @app.websocket("/v1/ws")
    async def h_ws(ws: WebSocket):
        if not base.hmac_eq(ws.query_params.get("token", ""), token):
            await ws.close(code=4401)
            return
        await ws.accept()
        q = store.subscribe()
        try:
            await ws.send_json({"type": "hello", "backend": BACKEND_NAME, "active_job": worker.current, "queue_len": worker.queue_len()})
            recv_task = asyncio.create_task(ws.receive())
            get_task = asyncio.create_task(q.get())
            try:
                while True:
                    done, _ = await asyncio.wait({recv_task, get_task}, timeout=15.0, return_when=asyncio.FIRST_COMPLETED)
                    if not done:
                        await ws.send_json({"type": "ping", "time": time.time()})
                        continue
                    if recv_task in done:
                        msg = recv_task.result()
                        if msg.get("type") == "websocket.disconnect":
                            break
                        recv_task = asyncio.create_task(ws.receive())
                    if get_task in done:
                        await ws.send_json(get_task.result())
                        get_task = asyncio.create_task(q.get())
            finally:
                for t in (recv_task, get_task):
                    if not t.done():
                        t.cancel()
                await asyncio.gather(recv_task, get_task, return_exceptions=True)
        except (WebSocketDisconnect, ConnectionResetError, OSError, RuntimeError, asyncio.CancelledError):
            pass
        finally:
            store.unsubscribe(q)

    return app


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="SYNBAI Unified Colab API サーバー (H3-Image / Krea2 / H3 Video)")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8388)
    ap.add_argument("--comfy-url", default="http://127.0.0.1:8188")
    ap.add_argument("--comfy-dir", default="/content/synbai_unified_colab/ComfyUI")
    ap.add_argument("--output-dir", default="/content/synbai_unified_colab/outputs")
    ap.add_argument("--data-dir", default="/content/synbai_unified_colab/app_data")
    ap.add_argument("--user-ckpt-dir", default="")
    ap.add_argument("--user-lora-dir", default="")
    ap.add_argument("--free-only", type=int, default=1)
    ap.add_argument("--openrouter-model", default=os.environ.get("OPENROUTER_MODEL", ""))
    ap.add_argument("--enable-pair", action="store_true")
    a = ap.parse_args(argv)

    os.makedirs(a.output_dir, exist_ok=True)
    os.makedirs(a.data_dir, exist_ok=True)
    if a.user_ckpt_dir:
        os.makedirs(a.user_ckpt_dir, exist_ok=True)
    if a.user_lora_dir:
        os.makedirs(a.user_lora_dir, exist_ok=True)
    token = base.load_or_create_token(a.data_dir)
    fp = base.token_fingerprint(token)
    if a.enable_pair:
        base.atomic_write_text(os.path.join(a.data_dir, "pair_once"), str(time.time()) + "\n")

    backend = UnifiedBackend(
        a.comfy_url, a.comfy_dir, a.output_dir,
        user_ckpt_dir=a.user_ckpt_dir, user_lora_dir=a.user_lora_dir,
    )
    backend.sync_user_models("all")
    engines = backend.available_image_engines()
    state = UnifiedState(os.path.join(a.data_dir, "state.json"), default_engine=engines[0])
    assets = base.AssetStore(os.path.join(a.data_dir, "assets"))
    review = base.ReviewStore(a.output_dir)
    or_key = (
        os.environ.get("OPENROUTER_API_KEY", "").strip()
        or os.environ.get("OPENROUTER_KEY", "").strip()
        or os.environ.get("OPENROUTER_TOKEN", "").strip()
        or base.load_saved_openrouter_key(a.data_dir)
    )
    if or_key and not base.load_saved_openrouter_key(a.data_dir):
        base.save_openrouter_key(a.data_dir, or_key)
    llm = base.OpenRouterChatClient(
        openrouter_key=or_key,
        xai_key=os.environ.get("XAI_API_KEY", ""),
        free_only=bool(a.free_only),
        preferred_model=a.openrouter_model,
    )
    if state.llm_model:
        base.apply_llm_selection(llm, state.llm_model)

    import uvicorn

    async def _serve():
        loop = asyncio.get_running_loop()
        store = UnifiedJobStore(os.path.join(a.data_dir, "jobs"), loop=loop)
        worker = UnifiedGpuWorker(store, backend, state, assets, llm)
        requeue = store.recover_on_boot()
        worker.start()
        for jid in requeue:
            worker.submit(jid)
        app = build_unified_app(
            backend=backend, state=state, assets=assets, review=review,
            store=store, worker=worker, llm=llm, token=token, data_dir=a.data_dir,
        )
        config = uvicorn.Config(app, host=a.host, port=a.port, log_level="warning", access_log=False)
        server = uvicorn.Server(config)
        print(
            f"★ synbai_unified_colab_server ready: http://{a.host}:{a.port}/v1 "
            f"(fp={fp}, engines={engines}, video={backend.has_video()}, free_only={llm.free_only})",
            flush=True,
        )
        try:
            await server.serve()
        finally:
            worker.stop()

    try:
        asyncio.run(_serve())
    except KeyboardInterrupt:
        print("Stopped synbai_unified_colab_server.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
