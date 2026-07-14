# -*- coding: utf-8 -*-
"""_patch_video_scheduler.py — Video Studio の無効 scheduler "unipc" を "simple" に矯正するパッチ。

背景（監査 2026-07-02）:
  Video Studio の全サンプラーノードが `"scheduler": "unipc"` を持つが、`unipc`（正しくは `uni_pc`）は
  **sampler の名前であって scheduler ではない**。ComfyUI の有効な scheduler は
  simple/normal/karras/... であり、`unipc` を scheduler スロットに入れると `/prompt` が実行時エラーになる。
  これは hybrid/hakase で 2026-06-09 に根治済みの既知の地雷だが、Video Studio ペアには未適用だった。
  sampler_name はどこも "euler" なので **触らない**（`uni_pc` の綴り違いは別問題＝見つけたら報告のみ）。

対象:
  UI JSON 3 本 : synbai_video_workflow_a14b.json / _5b.json / _flf.json
                 （KSamplerAdvanced/KSampler の widgets_values 配列内の "unipc"）
  ipynb 2 本   : synbai_video_studio.ipynb cell3 の WF_A14B/WF_5B/WF_FLF
                 synbai_discord_bridge_video.ipynb cell3 の WF dict
                 （文字列 '"scheduler": "unipc"' 系）

期待件数: a14b=2 + 5b=1 + flf=2 = 5（UI JSON 合計 5、各 ipynb でも 5）。
"""
import json
import sys
import ast

BAD = "unipc"
GOOD = "simple"

# ---- Part A: UI JSON 3 本（walk して widgets_values 内の "unipc" を "simple" に）----
UI_JSONS = [
    "synbai_video_workflow_a14b.json",
    "synbai_video_workflow_5b.json",
    "synbai_video_workflow_flf.json",
]


def _patch_ui_json(path):
    with open(path, encoding="utf-8") as f:
        raw = f.read()
    wf = json.loads(raw)
    replaced = 0
    sampler_hits = []  # sampler_name に unipc/uni_pc の綴り違いが無いか（報告用）
    for nd in wf.get("nodes", []):
        wv = nd.get("widgets_values")
        if not isinstance(wv, list):
            continue
        for i, v in enumerate(wv):
            if isinstance(v, str) and v == BAD:
                # sampler_name は "euler" のはず。unipc が sampler スロットに居ないことを確認。
                # widget レイアウト上 sampler_name は unipc の 1 つ前（KSampler/KSamplerAdvanced 共通）。
                prev = wv[i - 1] if i > 0 else None
                if prev in ("uni_pc", "unipc"):
                    sampler_hits.append((nd.get("id"), nd.get("type"), wv))
                wv[i] = GOOD
                replaced += 1
    if replaced:
        # 元ファイルは indent=2 / ensure_ascii=False / 末尾改行なし（round-trip 検証済み）
        with open(path, "w", encoding="utf-8") as f:
            f.write(json.dumps(wf, ensure_ascii=False, indent=2))
    return replaced, sampler_hits


# ---- Part B: ipynb 2 本（cell3 の WF dict 内の文字列を置換）----
# studio は `"scheduler":"unipc"`（空白なし）、bridge は `"scheduler": "unipc"`（空白あり）。
# 単引用符版も防御的に含める（現状は出現しないが将来の表記ゆれ対策）。
IPYNBS = [
    "synbai_video_studio.ipynb",
    "synbai_discord_bridge_video.ipynb",
]
_SCHED_PATTERNS = [
    ('"scheduler":"unipc"', '"scheduler":"simple"'),
    ('"scheduler": "unipc"', '"scheduler": "simple"'),
    ("'scheduler':'unipc'", "'scheduler':'simple'"),
    ("'scheduler': 'unipc'", "'scheduler': 'simple'"),
]


def _split_keepends(text):
    lines = text.split("\n")
    out = []
    for i, ln in enumerate(lines):
        out.append(ln + "\n" if i < len(lines) - 1 else ln)
    return out


def _patch_ipynb(path):
    with open(path, encoding="utf-8") as f:
        nb = json.load(f)
    total = 0
    per_cell = []
    stray = []  # scheduler 以外の場所に居る unipc（sampler_name 等）を報告
    for ci, c in enumerate(nb["cells"]):
        if c["cell_type"] != "code":
            continue
        src = "".join(c["source"])
        if BAD not in src:
            continue
        before = src
        cnt = 0
        for old, new in _SCHED_PATTERNS:
            n = src.count(old)
            if n:
                src = src.replace(old, new)
                cnt += n
        # scheduler パターンで拾いきれなかった unipc の残り（sampler_name 等の可能性）を検出
        if BAD in src:
            for pat in ('"sampler_name":"unipc"', '"sampler_name": "unipc"',
                        "'sampler_name':'unipc'", "'sampler_name': 'unipc'"):
                if pat in src:
                    stray.append((ci, pat))
        if cnt:
            c["source"] = _split_keepends(src)
            total += cnt
            per_cell.append((ci, cnt))
    if total:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(nb, f, ensure_ascii=False, indent=1)
    return total, per_cell, stray


def main():
    print("=" * 66)
    print("Part A: UI JSON 3 本")
    print("=" * 66)
    ui_total = 0
    for p in UI_JSONS:
        n, sampler_hits = _patch_ui_json(p)
        ui_total += n
        print(f"  {p}: {n} 件置換")
        for hid, htype, wv in sampler_hits:
            print(f"     ⚠️ sampler スロットに unipc? node id={hid} type={htype} wv={wv}")
    print(f"  UI JSON 合計: {ui_total} 件（期待 5 = a14b2 + 5b1 + flf2）")

    print("=" * 66)
    print("Part B: ipynb 2 本")
    print("=" * 66)
    nb_total = 0
    for p in IPYNBS:
        n, per_cell, stray = _patch_ipynb(p)
        nb_total += n
        print(f"  {p}: {n} 件置換  cells={per_cell}")
        for ci, pat in stray:
            print(f"     ⚠️ sampler_name に unipc の疑い cell{ci}: {pat}")
    print(f"  ipynb 合計: {nb_total} 件（期待 10 = 各 5 × 2）")

    print("=" * 66)
    print("検証")
    print("=" * 66)
    ok = True
    # UI JSON: json.load + code 文脈に unipc が残っていないこと
    for p in UI_JSONS:
        raw = open(p, encoding="utf-8").read()
        json.loads(raw)  # 構文
        rem = raw.count(BAD)
        print(f"  {p}: json.load OK / 残 unipc={rem}")
        if rem:
            ok = False
    # ipynb: json.load + 対象 cell の ast.parse + code 内 unipc ゼロ
    for p in IPYNBS:
        nb = json.load(open(p, encoding="utf-8"))
        rem_code = 0
        for c in nb["cells"]:
            if c["cell_type"] != "code":
                continue
            s = "".join(c["source"])
            ast.parse(s)
            rem_code += s.count(BAD)
        print(f"  {p}: json.load OK / code cells ast.parse OK / 残 unipc(code)={rem_code}")
        if rem_code:
            ok = False
    if not ok:
        print("\n❌ unipc が残っています。パターンを確認してください。")
        sys.exit(1)
    print("\n✅ 全ファイル検証 OK。unipc → simple 矯正完了。")


if __name__ == "__main__":
    main()
