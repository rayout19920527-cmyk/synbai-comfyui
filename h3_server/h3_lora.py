# -*- coding: utf-8 -*-
"""LoRA スタック（経路別）。検証ロジックは bot の cmd_lora（bridge_body_h3.py L4656–4685）から
関数に持ち上げたもの。作者が経路（fl2va / r2v）の混用を禁じているので、経路不一致は必ず弾く。
"""
from __future__ import annotations

import os

MAX_STRENGTH = 2.0
WARN_TOTAL = 2.0
WARN_COUNT = 3


def lane_norm(lane: str) -> str:
    return "r2v" if lane == "r2v" else "fl2va"


def validate_entry(core, lane: str, file_rel: str, strength: float) -> tuple[str | None, dict | None]:
    """(エラー文, 正規化した項目)。エラーなら項目は None。"""
    lane = lane_norm(lane)
    path = f"{core.COMFY_DIR}/models/loras/{file_rel}"
    if not file_rel or ".." in file_rel.replace("\\", "/").split("/"):
        return "不正なファイル名です", None
    if not os.path.exists(path):
        return (f"見つかりません: {file_rel}（候補: "
                + (", ".join(core._h3_lora_candidates(lane)[:10]) or "0 件") + "）"), None
    real = core._h3_lora_lane_of(file_rel)
    if real not in (lane, "any", "both"):
        return (f"{file_rel} は {real} 用です（{lane} には載せられません）。"
                "作者が経路の混用を禁じているため弾いています。"), None
    stg = max(0.0, min(MAX_STRENGTH, float(strength)))
    trg = (core._h3_lora_meta(file_rel).get("trigger") or "")
    return None, {"file": file_rel, "strength": stg, "trigger": trg}


def set_stack(core, lane: str, entries: list[dict]) -> tuple[list[str], list[dict], list[str]]:
    """スタックを丸ごと置き換える。戻り値 (errors, stack, warnings)。エラーが 1 件でもあれば保存しない。"""
    lane = lane_norm(lane)
    errors, out = [], []
    for e in entries:
        err, item = validate_entry(core, lane, e.get("file", ""), e.get("strength", 1.0))
        if err:
            errors.append(err)
            continue
        if item["strength"] <= 0:
            continue
        for x in out:
            if x["file"] == item["file"]:
                x["strength"] = item["strength"]
                break
        else:
            out.append(item)
    if errors:
        return errors, core._h3_lora_stack.get(lane) or [], []
    core._h3_lora_stack[lane] = out
    core._h3_lora_stack_save()
    return [], out, warnings_for(out)


def clear_stack(core, lane: str | None):
    for l in (["fl2va", "r2v"] if lane not in ("fl2va", "r2v") else [lane]):
        core._h3_lora_stack[l] = []
    core._h3_lora_stack_save()


def warnings_for(stack: list[dict]) -> list[str]:
    tot = sum(float(e.get("strength", 0)) for e in stack)
    w = []
    if tot > WARN_TOTAL or len(stack) > WARN_COUNT:
        w.append(f"合計 strength {tot:.2f} / {len(stack)} 本。盛りすぎると破綻します。")
    return w


def describe(core, lane: str) -> dict:
    lane = lane_norm(lane)
    stack = core._h3_lora_stack.get(lane) or []
    cands = []
    for f in core._h3_lora_candidates(lane):
        m = core._h3_lora_meta(f)
        cands.append({"file": f, "lane_of": core._h3_lora_lane_of(f),
                      "trigger": m.get("trigger", ""), "recommended": m.get("strength")})
    return {"lane": lane, "stack": stack, "candidates": cands, "warnings": warnings_for(stack)}
