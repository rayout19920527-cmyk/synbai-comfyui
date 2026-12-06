# -*- coding: utf-8 -*-
"""MiniMax-H3-Image Colab ワークフロー JSON / setup & usage ノートブックの自動検証。"""
from __future__ import annotations

import ast
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _validate_comfy_graph(path: Path, expect_edit: bool) -> dict:
    wf = json.loads(path.read_text(encoding="utf-8"))
    nodes = wf["nodes"]
    links = wf["links"]

    node_by_id = {}
    for n in nodes:
        nid = n["id"]
        assert nid not in node_by_id, f"{path.name}: duplicate node id {nid}"
        node_by_id[nid] = n

    seen_link_ids = set()
    for lk in links:
        lid, src_id, src_slot, dst_id, dst_slot, ltype = lk
        assert lid not in seen_link_ids, f"{path.name}: duplicate link id {lid}"
        seen_link_ids.add(lid)
        assert src_id in node_by_id and dst_id in node_by_id, f"{path.name}: dangling link {lk}"
        src_node = node_by_id[src_id]
        dst_node = node_by_id[dst_id]
        assert 0 <= src_slot < len(src_node["outputs"]), f"{path.name}: bad src_slot {lk}"
        assert 0 <= dst_slot < len(dst_node["inputs"]), f"{path.name}: bad dst_slot {lk}"
        out_spec = src_node["outputs"][src_slot]
        in_spec = dst_node["inputs"][dst_slot]
        assert out_spec["type"] == ltype and in_spec["type"] == ltype, f"{path.name}: type mismatch {lk}"
        assert lid in (out_spec.get("links") or []), f"{path.name}: link {lid} missing on src node {src_id}"
        assert in_spec.get("link") == lid, f"{path.name}: link {lid} missing on dst node {dst_id}"

    by_type = {}
    for n in nodes:
        by_type.setdefault(n["type"], []).append(n)

    for req in (
        "UNETLoader", "CLIPLoader", "VAELoader", "LoraLoaderModelOnly",
        "MiniMaxH3ImageConditioning", "RandomNoise", "SamplerLCM",
        "BasicScheduler", "BasicGuider", "SamplerCustomAdvanced", "VAEDecode", "SaveImage",
    ):
        assert req in by_type, f"{path.name}: missing node type {req}"
    assert "KSampler" not in by_type and "KSamplerSelect" not in by_type, f"{path.name}: should use SamplerCustomAdvanced + SamplerLCM"

    lcm_n = by_type["SamplerLCM"][0]
    assert lcm_n["widgets_values"] == [0.9, 0.9, 0.0], f"{path.name}: SamplerLCM expected [0.9, 0.9, 0.0], got {lcm_n['widgets_values']}"

    clip_n = by_type["CLIPLoader"][0]
    assert len(clip_n["widgets_values"]) == 3 and clip_n["widgets_values"][1] == "minimax", clip_n["widgets_values"]

    vae_n = by_type["VAELoader"][0]
    assert "minimax_h3_image_vae" in vae_n["widgets_values"][0]
    assert "video_vae" not in vae_n["widgets_values"][0]

    sched_n = by_type["BasicScheduler"][0]
    guider_n = by_type["BasicGuider"][0]
    sched_src = next(lk[1] for lk in links if lk[0] == sched_n["inputs"][0]["link"])
    guider_src = next(lk[1] for lk in links if lk[0] == guider_n["inputs"][0]["link"])
    assert sched_src == guider_src, f"{path.name}: BasicScheduler({sched_src}) != BasicGuider({guider_src})"
    assert sched_n["widgets_values"] == ["simple", 6, 1.0], sched_n["widgets_values"]

    rn_n = by_type["RandomNoise"][0]
    assert len(rn_n["widgets_values"]) == 2 and rn_n["widgets_values"][1] == "randomize"

    cond_n = by_type["MiniMaxH3ImageConditioning"][0]
    prompt, w, h = cond_n["widgets_values"]
    assert isinstance(prompt, str) and len(prompt) >= 300, f"{path.name}: prompt should be detailed long text ({len(prompt)} chars)"
    assert w % 32 == 0 and h % 32 == 0, f"{path.name}: non-multiple-of-32 ({w}x{h})"
    assert w * h >= 16_000_000, f"{path.name}: default resolution should be ~16MP ({w}x{h})"

    for ln in by_type["LoraLoaderModelOnly"]:
        assert ln["mode"] == 4, f"{path.name}: default LoRA slot should be bypassed (mode=4)"
        assert len(ln["widgets_values"]) == 2

    if expect_edit:
        assert "<Picture 1>" in prompt
        in_names = [inp["name"] for inp in cond_n["inputs"]]
        assert "images.image_1" in in_names, f"{path.name}: missing images.image_1 slot"
        assert len(by_type.get("LoadImage", [])) >= 2

    compact = json.dumps(wf, ensure_ascii=False, separators=(",", ":"))
    assert "'" not in compact, f"{path.name}: apostrophe found in JSON"
    return wf


def _extract_assign_str(cell_src: str, var_name: str) -> str:
    tree = ast.parse(cell_src)
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for tgt in node.targets:
                if isinstance(tgt, ast.Name) and tgt.id == var_name:
                    val = ast.literal_eval(node.value)
                    assert isinstance(val, str)
                    return val
    raise AssertionError(f"{var_name} not found")


def _extract_funcs_from_cell(cell_src: str, names: set[str]) -> dict:
    """セル内から指定の純粋関数定義だけを安全にロードして単体テストする。"""
    tree = ast.parse(cell_src)
    kept = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
    mod = ast.Module(body=kept, type_ignores=[])
    ns: dict = {"copy": __import__("copy")}
    exec(compile(mod, "<cell6>", "exec"), ns)
    return ns


def test_workflows():
    t2i = _validate_comfy_graph(ROOT / "synbai_minimax_h3_image_t2i.json", expect_edit=False)
    edit = _validate_comfy_graph(ROOT / "synbai_minimax_h3_image_edit.json", expect_edit=True)
    assert t2i["last_node_id"] == max(n["id"] for n in t2i["nodes"])
    assert edit["last_node_id"] == max(n["id"] for n in edit["nodes"])
    print("PASS: T2I & Edit workflow JSON graph validation")


def test_notebooks():
    setup_path = ROOT / "synbai_minimax_h3_image_setup.ipynb"
    usage_path = ROOT / "synbai_minimax_h3_image.ipynb"
    assert setup_path.is_file(), "synbai_minimax_h3_image_setup.ipynb が未生成です"
    assert usage_path.is_file(), "synbai_minimax_h3_image.ipynb が未生成です"

    setup_nb = json.loads(setup_path.read_text(encoding="utf-8"))
    usage_nb = json.loads(usage_path.read_text(encoding="utf-8"))
    assert len(setup_nb["cells"]) == 8
    assert len(usage_nb["cells"]) == 4

    for label, nb in (("setup", setup_nb), ("usage", usage_nb)):
        for i, c in enumerate(nb["cells"]):
            src = "".join(c["source"])
            assert "\x08" not in src, f"{label} cell {i} に 0x08 混入"
            if c["cell_type"] == "code":
                ast.parse(src)

    # Cell 1 が setup / usage で完全一致すること
    assert setup_nb["cells"][1]["source"] == usage_nb["cells"][1]["source"]

    c1 = "".join(setup_nb["cells"][1]["source"])
    assert "COMFY_PORT       = 8188" in c1
    assert "APP_SERVER_PORT  = 8388" in c1
    assert 'LAUNCH_MODE      = "app"' in c1
    assert 'TUNNEL_PROVIDER  = "cloudflared"' in c1
    assert 'H3_IMG_QUANT = "auto"' in c1 and "_EFFECTIVE_QUANT" in c1
    assert "LLM_FREE_ONLY    = False" in c1
    assert 'OPENROUTER_MODEL = "x-ai/grok-4.7"' in c1
    assert "USER_CKPT_DIR" in c1 and "CUSTOM_CHECKPOINTS" in c1 and "CUSTOM_LORAS" in c1
    assert "INSTALL_PROMPT_ENHANCER      = False" in c1
    assert "DeepNeuralNerd/H3-Video-LoRA-Loader-for-Image" in c1
    assert "minimax_h3_image_pruned_int8_convrot.safetensors" in c1
    assert "minimax_h3_image_pruned_w4a8.safetensors" in c1

    # Cell 2: realpath 重複排除・diffusion_models/vae 非共有
    c2 = "".join(setup_nb["cells"][2]["source"])
    assert "extra_model_paths.yaml" in c2 and "os.path.realpath" in c2
    yaml_section = c2.split("extra_model_paths.yaml", 1)[1].split("print(", 1)[0]
    assert "diffusion_models" not in yaml_section and "vae:" not in yaml_section

    # Cell 5: 埋め込み WF & h3_image_app_server.py の ast.literal_eval 一致検証
    c5 = "".join(setup_nb["cells"][5]["source"])
    t2i_src = json.loads((ROOT / "synbai_minimax_h3_image_t2i.json").read_text(encoding="utf-8"))
    edit_src = json.loads((ROOT / "synbai_minimax_h3_image_edit.json").read_text(encoding="utf-8"))
    app_src = (ROOT / "h3_image_app_server.py").read_text(encoding="utf-8")
    assert json.loads(_extract_assign_str(c5, "SYNBAI_H3_IMAGE_T2I_WF")) == t2i_src
    assert json.loads(_extract_assign_str(c5, "SYNBAI_H3_IMAGE_EDIT_WF")) == edit_src
    assert _extract_assign_str(c5, "SYNBAI_H3_IMAGE_APP_SERVER_PY") == app_src

    # Usage Cell 2: bundle 展開・errno 107 リトライ・torch 保護・必須ゲートあり
    u2 = "".join(usage_nb["cells"][2]["source"])
    assert "tar" in u2 and "--zstd" in u2
    assert "errno == 107" in u2
    assert "_filter_torch_req" in u2
    assert "自動フォールバック" in u2
    assert "_has_dit and _has_vae and _has_te" in u2

    # Usage Cell 3 / Setup Cell 7: アプリ API 起動 + ペアリング URL + localhost.run (*.app.lhr.life対応)/cloudflared + VRAM 自動判定
    u3 = "".join(usage_nb["cells"][3]["source"])
    assert "nokey@localhost.run" in u3 and "cloudflared" in u3 and "--lowvram" in u3 and "start_new_session=True" in u3
    assert "pair.json" in u3 and "APP_SERVER_PATH" in u3
    assert "--user-ckpt-dir" in u3 and "--user-lora-dir" in u3
    assert r"[a-z0-9.-]+\.lhr\.life" in u3, "localhost.run URL regex must match *.app.lhr.life"
    assert r"(?!api\.)[a-z0-9-]+\.trycloudflare\.com" in u3, "cloudflared regex must exclude api.trycloudflare.com"
    assert "_start_tunnel_with_fallback" in u3 and "_launch_app_server" in u3 and "_tun_backoff" in u3
    print("PASS: setup (8 cells) & usage (4 cells) notebooks AST + literal_eval/JSON + parity checks")


def test_cell6_smoke_helpers():
    setup_nb = json.loads((ROOT / "synbai_minimax_h3_image_setup.ipynb").read_text(encoding="utf-8"))
    c6 = "".join(setup_nb["cells"][6]["source"])
    assert '"SamplerLCM"' in c6, "Cell 6 smoke test should verify SamplerLCM node availability"
    ns = _extract_funcs_from_cell(
        c6,
        {"_extract_combo_options", "_check_clip_minimax_support", "_detect_video_lora_loader",
         "_widget_default_for_spec", "_build_video_lora_wf"},
    )

    # CLIPLoader 旧形式 + V3 COMBO 形式
    assert ns["_check_clip_minimax_support"]({"CLIPLoader": {"input": {"required": {"type": [["sd", "minimax"]]}}}})
    assert ns["_check_clip_minimax_support"]({"CLIPLoader": {"input": {"required": {"type": ["COMBO", {"options": ["sd", "minimax"]}]}}}})
    assert not ns["_check_clip_minimax_support"]({"CLIPLoader": {"input": {"required": {"type": ["COMBO", {"options": ["sd", "flux"]}]}}}})

    # 非互換ノード除外（outputs[0] != MODEL / required.clip 必須）
    bad_oi = {
        "H3ClipFirstLoader": {
            "display_name": "H3 LoRA ClipFirst",
            "input": {"required": {"model": ["MODEL"], "lora": [["a.safetensors"]]}},
            "output": ["CLIP", "MODEL"],
        },
        "H3DualLoader": {
            "display_name": "H3 LoRA Dual",
            "input": {"required": {"model": ["MODEL"], "clip": ["CLIP"], "lora": [["a.safetensors"]]}},
            "output": ["MODEL", "CLIP"],
        },
    }
    assert ns["_detect_video_lora_loader"](bad_oi) is None

    # V3 COMBO + optional ウィジェット付き動画 LoRA フィルタ検出 & WF 自動生成
    v3_oi = {
        "H3VideoLoraLoaderForImage": {
            "display_name": "H3 Video LoRA Loader for Image",
            "category": "loaders/minimax_h3",
            "input": {
                "required": {
                    "model": ["MODEL"],
                    "lora_name": ["COMBO", {"options": ["PinkFluffyBunny_MiniMax_H3_fl2v.safetensors"]}],
                    "strength_model": ["FLOAT", {"default": 0.5}],
                },
                "optional": {
                    "strip_audio": ["BOOLEAN", {"default": True}],
                },
            },
            "output": ["MODEL"],
        }
    }
    found = ns["_detect_video_lora_loader"](v3_oi)
    assert found is not None and found[0] == "H3VideoLoraLoaderForImage"
    base_wf = json.loads((ROOT / "synbai_minimax_h3_image_t2i.json").read_text(encoding="utf-8"))
    gen = ns["_build_video_lora_wf"](base_wf, *found)
    assert gen is not None
    n4 = next(n for n in gen["nodes"] if n["id"] == 4)
    assert n4["type"] == "H3VideoLoraLoaderForImage" and n4["mode"] == 0
    assert n4["widgets_values"] == ["PinkFluffyBunny_MiniMax_H3_fl2v.safetensors", 0.5, True]
    print("PASS: Cell 6 smoke helpers (V3 COMBO + video LoRA filter boundary cases)")


def test_no_local_only_files():
    assert not (ROOT / "setup_local_h3_image.py").exists(), "ローカル専用 setup_local_h3_image.py が残っています"
    assert not (ROOT / "minimax_h3_image_extra_model_paths.yaml").exists(), "ローカル専用 yaml が残っています"
    print("PASS: no local-only files remaining")


if __name__ == "__main__":
    test_workflows()
    test_notebooks()
    test_cell6_smoke_helpers()
    test_no_local_only_files()
    print("\nALL PASS: t_minimax_h3_image.py")
