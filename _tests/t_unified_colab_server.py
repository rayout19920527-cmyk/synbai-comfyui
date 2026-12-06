# -*- coding: utf-8 -*-
"""synbai_unified_colab_server.py の単体 + 3 エンジン統合フル E2E テスト。"""
from __future__ import annotations

import asyncio
import http.server
import io
import json
import os
import socketserver
import sys
import tempfile
import threading
import time
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

import h3_image_app_server as base
import synbai_unified_colab_server as u


def _make_png_bytes(w: int = 32, h: int = 48) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (w, h), (90, 120, 180)).save(buf, format="PNG")
    return buf.getvalue()


def test_workflow_builders() -> None:
    # 1) Krea2 WF (Rebalance + SeedVariance + 2-pass + LoRA + img2img)
    oi = {
        "ConditioningKrea2Rebalance": {"input": {"required": {"conditioning": ["CONDITIONING"], "multiplier": ["FLOAT"], "weights": ["STRING"]}}},
        "SeedVarianceEnhancerKrea2Turbo": {"input": {"required": {}}},
    }
    wf, seed, notes = u.build_krea2_api_prompt(
        "smiling Japanese woman in sunlit cafe",
        unet_name="redcraftKREA2RedMix_krea2Edition.safetensors",
        tuning={"krea2_2pass": 1, "krea2_steps": 12, "krea2_age": 24},
        loras=[{"file": "krea2/face/kira.safetensors", "strength": 0.7}],
        ref_image_name="ref.png",
        object_info=oi,
    )
    assert seed > 0
    assert wf["1"]["inputs"]["unet_name"] == "redcraftKREA2RedMix_krea2Edition.safetensors"
    assert wf["2"]["inputs"]["type"] == "krea2"
    assert wf["3"]["inputs"]["vae_name"] == "qwen_image_vae.safetensors"
    assert "weights" in wf["6"]["inputs"] and "per_layer_weights" not in wf["6"]["inputs"]
    assert "8" in wf and wf["8"]["class_type"] == "SeedVarianceEnhancerKrea2Turbo"
    assert "20" in wf and wf["20"]["inputs"]["lora_name"] == "krea2/face/kira.safetensors"
    assert "15" in wf and wf["10"]["inputs"]["latent_image"] == ["17", 0]
    assert "33" in wf and wf["11"]["inputs"]["samples"] == ["33", 0]

    # 2) H3 Video WF (I2V + Turbo LoRA + SigmaShift)
    oi_vid = {"MiniMaxH3SigmaShift": {"input": {"required": {}}}}
    vwf, vseed, vnotes = u.build_h3_video_api_prompt(
        "detailed_description: She smiles softly.",
        unet_name="redcraftHybridH3A2A_h3A2AREDBeta2.safetensors",
        clip_name="qwen3vl_32b_h3_ultra_uncensored_heretic_int8_convrot.safetensors",
        width=768,
        height=1344,
        seconds=5.0,
        turbo=True,
        turbo_lora_file="h3_video/minimax_h3_fl2v_turbo_8step_v1.0_comfyui_resized_avg_rank_21_bf16.safetensors",
        first_frame_name="start.png",
        object_info=oi_vid,
    )
    assert vseed > 0
    assert vwf["136"]["class_type"] == "MiniMaxH3ImageToVideo"
    assert vwf["136"]["inputs"]["first_frame"] == ["137", 0]
    assert vwf["136"]["inputs"]["length"] == 124  # 5s -> 17*7 + 5
    assert vwf["124"]["inputs"]["steps"] == 8
    assert vwf["360"]["class_type"] == "MiniMaxH3SigmaShift"
    assert vwf["360"]["inputs"]["shift_video"] == 12.0
    assert vwf["360"]["inputs"]["shift_audio"] == 5.0
    assert vwf["92"]["class_type"] == "SaveVideo"

    # 2b) 17k+5 グリッド & 非 Turbo 20step フォールバック検証
    vwf15, _, _ = u.build_h3_video_api_prompt(
        "test", unet_name="u.safetensors", clip_name="c.safetensors",
        seconds=15.0, steps=20, turbo=False, turbo_lora_file=None,
    )
    assert (vwf15["136"]["inputs"]["length"] - 5) % 17 == 0
    assert vwf15["124"]["inputs"]["steps"] == 20

    # 2c) Krea2 _plan_turn_for_engine (_call_one 3 引数 & _direct_fallback) 回帰検証
    class _MockLLM(base.OpenRouterChatClient):
        def candidate_chain(self):
            return [("openrouter", "mock:free")]

        def _call_one(self, provider, model_id, messages):
            assert provider == "openrouter" and model_id == "mock:free"
            return '{"action":"generate","reply":"了解","prompts":["a sunlit portrait"],"count_per_prompt":1,"orientation":"portrait"}'

    ml = _MockLLM(openrouter_key="k", xai_key="", free_only=True)
    plan, used = u._plan_turn_for_engine(ml, "krea2", "テスト", [], has_ref=False, last_prompt="")
    assert plan["action"] == "generate" and used == "openrouter:mock:free"
    ml_empty = base.OpenRouterChatClient(openrouter_key="", xai_key="", free_only=True)
    plan_fb, used_fb = u._plan_turn_for_engine(ml_empty, "krea2", "テスト", [], has_ref=False, last_prompt="prev")
    assert used_fb == "direct-fallback" and plan_fb["action"] == "generate"

    # 2d) 有料優先チェーン (free_only=False) と無料保護 (free_only=True) の両立検証
    paid_llm = base.OpenRouterChatClient(openrouter_key="k", xai_key="", free_only=False, preferred_model="nousresearch/hermes-4-405b")
    paid_chain = paid_llm.candidate_chain()
    assert paid_chain[:4] == [
        ("openrouter", "nousresearch/hermes-4-405b"),
        ("openrouter", "x-ai/grok-4.7"),
        ("openrouter", "x-ai/grok-4.3"),
        ("openrouter", "thedrummer/skyfall-36b-v2"),
    ]
    free_llm = base.OpenRouterChatClient(openrouter_key="k", xai_key="", free_only=True, preferred_model="x-ai/grok-4.7")
    assert all(m.endswith(":free") or m == "openrouter/free" for _, m in free_llm.candidate_chain())

    # 3) Compose H3 Video Prompt (日本語台詞 + 行為 + 固定カメラ)
    p_txt, warns = u.compose_h3_video_prompt(
        "She turns toward the camera",
        act="foreplay",
        intensity="soft",
        camera="fixed",
        dialogue={"speaker": "S1", "text_ja": "こんにちは", "voice": "soft voice", "lang": "Japanese"},
    )
    assert "<d>[Japanese] こんにちは</d>" in p_txt
    assert "Static locked-off camera" in p_txt
    assert "overall_soundscape:" in p_txt
    assert not warns


def test_full_e2e_unified_server() -> None:
    tmp = tempfile.mkdtemp(prefix="synbai_unified_test_")
    comfy_dir = os.path.join(tmp, "ComfyUI")
    out_dir = os.path.join(tmp, "outputs")
    data_dir = os.path.join(tmp, "app_data")
    for sub in ("diffusion_models", "text_encoders", "vae", "loras/krea2/face", "loras/h3_video"):
        os.makedirs(os.path.join(comfy_dir, "models", sub), exist_ok=True)
    # 3 エンジン分のダミーモデル配置
    for rel in (
        "diffusion_models/minimax_h3_image_pruned_w4a8.safetensors",
        "diffusion_models/redcraftKREA2RedMix_krea2Edition.safetensors",
        "diffusion_models/krea2_turbo_fp8_scaled.safetensors",
        "diffusion_models/redcraftHybridH3A2A_h3A2AREDBeta2.safetensors",
        "text_encoders/qwen3vl_32b_h3_ultra_uncensored_heretic_int8_convrot.safetensors",
        "text_encoders/qwen3vl_4b_fp8_scaled.safetensors",
        "vae/minimax_h3_image_vae_fp16.safetensors",
        "vae/qwen_image_vae.safetensors",
        "vae/minimax_h3_video_vae_fp16.safetensors",
        "vae/minimax_h3_audio_vae_fp32.safetensors",
        "loras/krea2/face/kira-krea2-face.safetensors",
        "loras/h3_video/minimax_h3_fl2v_turbo_8step_v1.0_comfyui_resized_avg_rank_21_bf16.safetensors",
    ):
        with open(os.path.join(comfy_dir, "models", rel), "wb") as f:
            f.write(b"dummy")

    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(data_dir, exist_ok=True)
    png_bytes = _make_png_bytes()
    mp4_bytes = b"\x00\x00\x00\x18ftypmp42" + b"A" * 4096

    state_mock = {"prompts": {}, "free_count": 0, "seq": 0}

    class FakeComfy(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _send_json(self, obj, code=200):
            b = json.dumps(obj).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            if self.path == "/system_stats":
                self._send_json({"devices": [{"name": "cuda:0 NVIDIA L4", "vram_total": 24 * 1024**3, "vram_free": 22 * 1024**3}]})
            elif self.path == "/object_info":
                self._send_json({
                    "MiniMaxH3ImageConditioning": {"input": {"required": {"clip": ["CLIP"], "vae": ["VAE"]}}},
                    "MiniMaxH3ImageToVideo": {"input": {"required": {}}},
                    "ConditioningKrea2Rebalance": {"input": {"required": {"weights": ["STRING"]}}},
                    "VAEDecodeTiled": {"input": {"required": {}}},
                })
            elif self.path.startswith("/history/"):
                pid = self.path.split("/history/", 1)[1]
                kind = state_mock["prompts"].get(pid, "image")
                if kind == "video":
                    fn = f"vid_{pid}.mp4"
                    sub = "h3_video"
                    os.makedirs(os.path.join(out_dir, sub), exist_ok=True)
                    with open(os.path.join(out_dir, sub, fn), "wb") as f:
                        f.write(mp4_bytes)
                    self._send_json({pid: {"status": {"completed": True}, "outputs": {"92": {"videos": [{"filename": fn, "subfolder": sub, "type": "output"}]}}}})
                else:
                    fn = f"img_{pid}.png"
                    sub = "krea2" if kind == "krea2" else "minimax_h3_image"
                    os.makedirs(os.path.join(out_dir, sub), exist_ok=True)
                    with open(os.path.join(out_dir, sub, fn), "wb") as f:
                        f.write(png_bytes)
                    self._send_json({pid: {"status": {"completed": True}, "outputs": {"12": {"images": [{"filename": fn, "subfolder": sub, "type": "output"}]}}}})
            else:
                self._send_json({})

        def do_POST(self):
            n = int(self.headers.get("Content-Length", "0") or "0")
            raw = self.rfile.read(n) if n else b""
            if self.path == "/free":
                state_mock["free_count"] += 1
                self._send_json({"ok": True})
            elif self.path == "/upload/image":
                self._send_json({"name": "uploaded.png"})
            elif self.path == "/prompt":
                body = json.loads(raw.decode("utf-8"))
                wf = body.get("prompt") or {}
                state_mock["seq"] += 1
                pid = f"p{state_mock['seq']}"
                if any(v.get("class_type") == "MiniMaxH3ImageToVideo" for v in wf.values()):
                    state_mock["prompts"][pid] = "video"
                elif any(v.get("class_type") == "KSampler" for v in wf.values()):
                    state_mock["prompts"][pid] = "krea2"
                else:
                    state_mock["prompts"][pid] = "h3_image"
                self._send_json({"prompt_id": pid})
            else:
                self._send_json({"ok": True})

    class _ThreadedServer(socketserver.ThreadingTCPServer):
        allow_reuse_address = True
        daemon_threads = True

    httpd = _ThreadedServer(("127.0.0.1", 0), FakeComfy)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()

    try:
        token = "test-unified-token"
        hdrs = {"Authorization": f"Bearer {token}"}
        backend = u.UnifiedBackend(f"http://127.0.0.1:{port}", comfy_dir, out_dir)
        state = u.UnifiedState(os.path.join(data_dir, "state.json"), default_engine="h3_image")
        assets = base.AssetStore(os.path.join(data_dir, "assets"))
        review = base.ReviewStore(out_dir)
        llm = base.OpenRouterChatClient(openrouter_key="", xai_key="", free_only=True)
        store = u.UnifiedJobStore(os.path.join(data_dir, "jobs"))
        worker = u.UnifiedGpuWorker(store, backend, state, assets, llm)
        worker.start()

        app = u.build_unified_app(
            backend=backend, state=state, assets=assets, review=review,
            store=store, worker=worker, llm=llm, token=token, data_dir=data_dir,
        )
        client = TestClient(app)

        # 1) capabilities: 3 エンジン全て有効
        caps = client.get("/v1/capabilities", headers=hdrs).json()
        assert set(caps["kinds"]) == {"image", "i2v", "t2v"}
        assert caps["image"]["engines"] == ["h3_image", "krea2"]
        assert caps["image"]["engine_current"] == "h3_image"
        assert len(caps["acts"]) == 7

        # 2) H3-Image ジョブ実行
        r1 = client.post("/v1/jobs", headers=hdrs, json={"kind": "image", "params": {"prompt": "test portrait", "count": 1}})
        assert r1.status_code == 201
        jid1 = r1.json()["id"]
        for _ in range(50):
            j1 = client.get(f"/v1/jobs/{jid1}", headers=hdrs).json()
            if j1["state"] == "done":
                break
            time.sleep(0.1)
        assert j1["state"] == "done" and len(j1["result"]["image_urls"]) == 1

        # 3) Krea2 へエンジン切替 -> checkpoint/tuning が切り替わり、生成時に /free が発火
        re_put = client.put("/v1/krea2/engine", headers=hdrs, json={"engine": "krea2"})
        assert re_put.status_code == 200 and re_put.json()["current"] == "krea2"
        ckpt_k2 = client.get("/v1/krea2/checkpoint", headers=hdrs).json()
        assert ckpt_k2["current"] == "redcraftKREA2RedMix_krea2Edition.safetensors"
        assert "redcraftHybridH3A2A_h3A2AREDBeta2.safetensors" not in ckpt_k2["available"]

        r2 = client.post("/v1/jobs", headers=hdrs, json={"kind": "image", "params": {"prompt": "cafe portrait", "count": 1}})
        assert r2.status_code == 201
        jid2 = r2.json()["id"]
        for _ in range(50):
            j2 = client.get(f"/v1/jobs/{jid2}", headers=hdrs).json()
            if j2["state"] == "done":
                break
            time.sleep(0.1)
        assert j2["state"] == "done"
        assert state_mock["free_count"] == 1  # h3_image -> krea2 で /free が 1 回送信された

        # 4) /v1/preview & H3 動画 I2V ジョブ + HTTP Range 206 再生確認
        pv = client.post("/v1/preview", headers=hdrs, json={"prompt": "She smiles softly", "act": "foreplay", "camera": "fixed"})
        assert pv.status_code == 200 and "detailed_description:" in pv.json()["prompt_submitted"]

        up = client.post("/v1/assets", headers=hdrs, files={"file": ("start.png", png_bytes, "image/png")})
        assert up.status_code == 201
        aid = up.json()["id"]

        r3 = client.post("/v1/jobs", headers=hdrs, json={
            "kind": "i2v",
            "params": {"prompt": "She turns slowly", "image_asset": aid, "seconds": 5, "res": "768x1344", "turbo": True},
        })
        assert r3.status_code == 201
        jid3 = r3.json()["id"]
        for _ in range(60):
            j3 = client.get(f"/v1/jobs/{jid3}", headers=hdrs).json()
            if j3["state"] == "done":
                break
            time.sleep(0.1)
        assert j3["state"] == "done"
        assert j3["result"]["video_url"] == f"/v1/jobs/{jid3}/video"
        assert state_mock["free_count"] == 2  # krea2 -> h3_video で 2 回目の /free 発火

        # HTTP Range 206 Partial Content & 不正 Range 416 チェック (ExoPlayer 必須)
        rg = client.get(j3["result"]["video_url"], headers={**hdrs, "Range": "bytes=0-1023"})
        assert rg.status_code == 206
        assert rg.headers["content-range"] == f"bytes 0-1023/{len(mp4_bytes)}"
        assert len(rg.content) == 1024
        rg_bad = client.get(j3["result"]["video_url"], headers={**hdrs, "Range": "bytes=abc-def"})
        assert rg_bad.status_code == 416

        # /v1/krea2/pending, select, bulk_save & int tuning 型保持チェック
        assert client.get("/v1/krea2/pending", headers=hdrs).status_code == 200
        assert client.post("/v1/krea2/select", headers=hdrs, json={"clear": True}).status_code == 200
        tp = client.put("/v1/krea2/tuning", headers=hdrs, json={"set": {"krea2_steps": 14}})
        assert tp.status_code == 200 and isinstance(tp.json()["effective"]["krea2_steps"], int)

        # /v1/krea2/llm: Grok 4.7 <-> Hermes 4 <-> free の動的切替と API キー永続化チェック
        lg = client.get("/v1/krea2/llm", headers=hdrs)
        assert lg.status_code == 200 and len(lg.json()["presets"]) >= 4 and lg.json()["has_key"] is False
        lp_key = client.put("/v1/krea2/llm", headers=hdrs, json={"openrouter_api_key": "sk-or-v1-test-dummy-key"})
        assert lp_key.status_code == 200 and lp_key.json()["has_key"] is True
        assert "sk-or-v1-test-dummy-key" not in lp_key.text  # キー本体はレスポンスに返さないこと
        assert llm.openrouter_key == "sk-or-v1-test-dummy-key"
        assert base.load_saved_openrouter_key(data_dir) == "sk-or-v1-test-dummy-key"
        lp1 = client.put("/v1/krea2/llm", headers=hdrs, json={"model": "x-ai/grok-4.7"})
        assert lp1.status_code == 200 and lp1.json()["current"] == "x-ai/grok-4.7" and lp1.json()["free_only"] is False and lp1.json()["has_key"] is True
        lp2 = client.put("/v1/krea2/llm", headers=hdrs, json={"model": "nousresearch/hermes-4-405b"})
        assert lp2.status_code == 200 and lp2.json()["current"] == "nousresearch/hermes-4-405b" and state.llm_model == "nousresearch/hermes-4-405b"
        lp3 = client.put("/v1/krea2/llm", headers=hdrs, json={"model": "free"})
        assert lp3.status_code == 200 and lp3.json()["current"] == "free" and lp3.json()["free_only"] is True

        worker.stop()
    finally:
        httpd.shutdown()


def test_endpoint_pointer_crypto() -> None:
    tok = "test-secret-token-123"
    url = "https://auto-sync-example.trycloudflare.com/"
    enc = base.encrypt_endpoint_payload(tok, url, backend="colab-unified", updated_at=1796243794)
    assert "auto-sync-example" not in enc  # 平文 URL が露出しないこと
    assert tok not in enc                  # トークンが露出しないこと
    dec = base.decrypt_endpoint_payload(tok, enc)
    assert dec["url"] == "https://auto-sync-example.trycloudflare.com"
    assert dec["fp"] == base.token_fingerprint(tok)
    assert dec["backend"] == "colab-unified"

    # 別トークン・改ざんは必ず復号エラーになること
    for bad_tok in ("wrong-token", ""):
        try:
            base.decrypt_endpoint_payload(bad_tok, enc)
            raise AssertionError("wrong token should fail")
        except Exception:
            pass
    tampered = json.loads(enc)
    tampered["ct"] = "A" + tampered["ct"][1:]
    try:
        base.decrypt_endpoint_payload(tok, json.dumps(tampered))
        raise AssertionError("tampered ciphertext should fail")
    except Exception:
        pass

    # インプレース上書きでファイル実体（inode）を維持しつつ最新 URL を書き換えること
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "endpoint.enc")
        base.write_endpoint_pointer(p, tok, "https://first-run.trycloudflare.com", backend="colab-unified")
        ino1 = os.stat(p).st_ino
        base.write_endpoint_pointer(p, tok, "https://second-run.trycloudflare.com", backend="colab-unified")
        ino2 = os.stat(p).st_ino
        assert ino1 == ino2, f"inode changed: {ino1} != {ino2}"
        dec2 = base.decrypt_endpoint_payload(tok, open(p, encoding="utf-8").read())
        assert dec2["url"] == "https://second-run.trycloudflare.com"


if __name__ == "__main__":
    test_workflow_builders()
    test_endpoint_pointer_crypto()
    test_full_e2e_unified_server()
    print("ALL PASS (unified colab server unit + crypto pointer + 3-engine E2E + /free + Range 206)")
