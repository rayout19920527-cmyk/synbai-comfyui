# -*- coding: utf-8 -*-
"""MiniMax-H3-Image Colab アプリ互換 API サーバー (h3_image_app_server.py) の完全 E2E テスト。

本番 h3_image_app_server (FastAPI + httpx.ASGITransport) と偽 ComfyUI / 偽 OpenRouter を直結し、
既存 Android アプリ (jp.synbai.h3・無改変) と同一の HTTP / WebSocket シーケンスを完全検証する。
"""
from __future__ import annotations

import asyncio
import io
import json
import os
import sys
import tempfile
import urllib.parse
from pathlib import Path
from unittest import mock

import httpx
import requests

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import h3_image_app_server as srv


def _make_png_bytes(color=(180, 120, 200), size=(64, 96)) -> bytes:
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", size, color=color).save(buf, format="PNG")
    return buf.getvalue()


def _mk_resp(status: int, obj: dict | bytes, url: str = "") -> requests.Response:
    r = requests.Response()
    r.status_code = status
    r.url = url
    if isinstance(obj, bytes):
        r._content = obj
    else:
        r._content = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        r.headers["Content-Type"] = "application/json"
    return r


class FakeComfy:
    def __init__(self, output_dir: str, include_sampler_lcm: bool = True, include_video_lora: bool = True):
        self.output_dir = output_dir
        self.include_sampler_lcm = include_sampler_lcm
        self.include_video_lora = include_video_lora
        self.submitted_prompts: list[dict] = []
        self.uploaded_images: list[str] = []
        self.interrupted = 0
        self.fail_next = 0
        self._history: dict[str, dict] = {}
        self._counter = 0

    def handle(self, method: str, path: str, **kw) -> requests.Response:
        if method == "GET" and path == "/system_stats":
            return _mk_resp(200, {"devices": [{"name": "Fake A100 40GB", "vram_total": 40 * 1024**3, "vram_free": 24 * 1024**3}]})
        if method == "GET" and path == "/object_info":
            oi: dict = {
                "MiniMaxH3ImageConditioning": {"input": {"required": {"clip": ["CLIP"], "prompt": ["STRING"]}}, "output": ["CONDITIONING", "LATENT"]},
                "UNETLoader": {"input": {"required": {}}, "output": ["MODEL"]},
                "CLIPLoader": {"input": {"required": {"type": ["COMBO", {"options": ["sd", "minimax"]}]}}, "output": ["CLIP"]},
                "VAELoader": {"input": {"required": {}}, "output": ["VAE"]},
                "LoraLoaderModelOnly": {"input": {"required": {"model": ["MODEL"]}}, "output": ["MODEL"]},
                "SamplerCustomAdvanced": {"input": {"required": {}}, "output": ["LATENT", "LATENT"]},
            }
            if self.include_sampler_lcm:
                oi["SamplerLCM"] = {"input": {"required": {"s_noise": ["FLOAT"], "s_noise_end": ["FLOAT"], "noise_clip_std": ["FLOAT"]}}, "output": ["SAMPLER"]}
            if self.include_video_lora:
                oi["H3VideoLoraLoaderForImage"] = {
                    "display_name": "H3 Video LoRA Loader for Image",
                    "category": "loaders/minimax_h3",
                    "input": {
                        "required": {
                            "model": ["MODEL"],
                            "lora_name": ["COMBO", {"options": ["PinkFluffyBunny_MiniMax_H3_fl2v.safetensors"]}],
                            "strength_model": ["FLOAT", {"default": 0.5}],
                        },
                        "optional": {"strip_audio": ["BOOLEAN", {"default": True}]},
                    },
                    "output": ["MODEL"],
                }
            return _mk_resp(200, oi)
        if method == "POST" and path == "/upload/image":
            files = kw.get("files") or {}
            fname = "uploaded.png"
            if "image" in files and isinstance(files["image"], tuple):
                fname = files["image"][0]
            self.uploaded_images.append(fname)
            return _mk_resp(200, {"name": fname, "subfolder": "", "type": "input"})
        if method == "POST" and path == "/prompt":
            body = kw.get("json") or {}
            prompt = body.get("prompt") or {}
            self.submitted_prompts.append(prompt)
            if self.fail_next > 0:
                self.fail_next -= 1
                return _mk_resp(500, {"error": "forced failure"})
            self._counter += 1
            pid = f"fake_pid_{self._counter}"
            fn = f"h3_out_{self._counter:03d}.png"
            out_path = os.path.join(self.output_dir, fn)
            os.makedirs(self.output_dir, exist_ok=True)
            with open(out_path, "wb") as fh:
                fh.write(_make_png_bytes(color=(50 * self._counter % 255, 100, 180)))
            self._history[pid] = {
                "status": {"status_str": "success", "completed": True},
                "outputs": {"13": {"images": [{"filename": fn, "subfolder": "", "type": "output"}]}},
            }
            return _mk_resp(200, {"prompt_id": pid})
        if method == "GET" and path.startswith("/history/"):
            pid = path.split("/history/", 1)[1]
            return _mk_resp(200, {pid: self._history[pid]} if pid in self._history else {})
        if method == "POST" and path == "/interrupt":
            self.interrupted += 1
            return _mk_resp(200, {"ok": True})
        return _mk_resp(404, {"error": f"unhandled {method} {path}"})


class FakeOpenRouter:
    def __init__(self):
        self.called_models: list[str] = []
        self.rate_limit_first = True

    def handle(self, method: str, path: str, **kw) -> requests.Response:
        if method == "GET" and path == "/models":
            return _mk_resp(200, {
                "data": [
                    {"id": "cognitivecomputations/dolphin-mistral-24b-venice-edition:free", "pricing": {"prompt": "0", "completion": "0"}},
                    {"id": "nousresearch/hermes-3-llama-3.1-405b:free", "pricing": {"prompt": "0", "completion": "0"}},
                    {"id": "nousresearch/hermes-4-405b", "pricing": {"prompt": "0.002", "completion": "0.004"}},
                ]
            })
        if method == "POST" and path == "/chat/completions":
            body = kw.get("json") or {}
            mid = body.get("model") or ""
            self.called_models.append(mid)
            if self.rate_limit_first and mid == "cognitivecomputations/dolphin-mistral-24b-venice-edition:free":
                self.rate_limit_first = False
                return _mk_resp(429, {"error": "rate limited"})

            sys_txt = (body.get("messages") or [{}])[0].get("content", "")
            has_ref = "<Picture 1>" in sys_txt
            if has_ref:
                long_p = (
                    "Re-render and refine <Picture 1> into an ultra-detailed 16-megapixel candid natural-light "
                    "photograph while strictly preserving the exact facial identity, eye shape, gentle expression, "
                    "body posture, hand placement, and framing of <Picture 1>. Render lifelike natural human skin "
                    "with organic fine pores, delicate collarbone shadows, individual dark hair strands catching "
                    "warm morning window light, realistic knit fabric texture, and softly blurred Tokyo bedroom "
                    "background captured on a full-frame 50mm prime lens at f/2.0 with clean smooth tonal "
                    "transitions and zero grainy artifacts."
                )
            else:
                long_p = (
                    "A candid natural-light 16-megapixel medium portrait photograph of a 22-year-old Japanese "
                    "woman relaxing in a sunlit Tokyo apartment bedroom with sheer white curtains billowing softly "
                    "by the tall window. She has soft dark brown hair, calm expressive eyes gazing naturally at "
                    "the camera, realistic skin showing fine organic pores and subtle natural tonal gradations, "
                    "wearing a loose white cotton cardigan over a cream camisole. Warm morning sunlight casts "
                    "gentle shadows across wooden flooring and neutral walls, captured on a 50mm prime lens at "
                    "f/2.0 with smooth organic micro-contrast and zero grainy oversharpening."
                )
            payload = {
                "action": "generate",
                "reply": "長文英語プロンプトで 2 枚生成します。",
                "prompts": [long_p, long_p + " Slightly turned shoulder pose."],
                "count_per_prompt": 1,
                "orientation": "portrait",
            }
            return _mk_resp(200, {"choices": [{"message": {"content": json.dumps(payload, ensure_ascii=False)}}]})
        return _mk_resp(404, {"error": f"unhandled {method} {path}"})


async def _ws_asgi_handshake(app, token: str) -> dict:
    """ASGI websocket プロトコル直結で /v1/ws?token=... の hello メッセージを検証する。"""
    sent: list[dict] = []
    inbox: asyncio.Queue = asyncio.Queue()
    await inbox.put({"type": "websocket.connect"})

    async def receive():
        return await inbox.get()

    async def send(event: dict):
        sent.append(event)
        if event.get("type") == "websocket.send":
            await inbox.put({"type": "websocket.disconnect", "code": 1000})

    scope = {
        "type": "websocket",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "scheme": "ws",
        "path": "/v1/ws",
        "raw_path": b"/v1/ws",
        "query_string": f"token={token}".encode("utf-8"),
        "headers": [],
        "client": ("127.0.0.1", 12345),
        "server": ("127.0.0.1", 8388),
        "subprotocols": [],
    }
    await app(scope, receive, send)
    text_msgs = [json.loads(e["text"]) for e in sent if e.get("type") == "websocket.send" and e.get("text")]
    assert text_msgs, f"No WS message received: {sent}"
    return text_msgs[0]


def test_unit_builders_and_llm_guard():
    assert srv.resolve_resolution(3328, 4992, 16) == (3328, 4992)
    assert srv.resolve_resolution(4992, 3328, 16) == (4992, 3328)
    assert srv.resolve_resolution(3328, 3328, 16) == (4096, 4096)
    w4, h4 = srv.resolve_resolution(3328, 4992, 4)
    assert w4 % 32 == 0 and h4 % 32 == 0 and 3_500_000 <= w4 * h4 <= 4_500_000

    oi = {
        "SamplerLCM": {"input": {"required": {"s_noise": ["FLOAT"]}}, "output": ["SAMPLER"]},
        "H3VideoLoraLoaderForImage": {
            "display_name": "H3 Video LoRA Loader for Image",
            "input": {
                "required": {"model": ["MODEL"], "lora_name": [["a.safetensors"]], "strength_model": ["FLOAT", {"default": 0.5}]},
                "optional": {"strip_audio": ["BOOLEAN", {"default": True}]},
            },
            "output": ["MODEL"],
        },
    }
    api, seed, notes = srv.build_h3_image_api_prompt(
        "Detailed long prompt referencing <Picture 1>",
        unet_name="minimax_h3_image_pruned_int8_convrot.safetensors",
        clip_name="qwen3vl_32b_h3_ultra_uncensored_heretic_int8_convrot.safetensors",
        width=4096,
        height=4096,
        seed=12345,
        steps=6,
        s_noise=0.9,
        s_noise_end=0.9,
        noise_clip_std=0.0,
        loras=[{"file": "PinkFluffyBunny_MiniMax_H3_fl2v.safetensors", "strength": 0.4}],
        ref_image_name="ref1.png",
        object_info=oi,
        use_video_lora_filter=True,
    )
    assert seed == 12345 and not notes
    assert api["8"]["class_type"] == "SamplerLCM"
    assert api["8"]["inputs"] == {"s_noise": 0.9, "s_noise_end": 0.9, "noise_clip_std": 0.0}
    assert api["11"]["class_type"] == "SamplerCustomAdvanced"
    assert api["20"]["class_type"] == "H3VideoLoraLoaderForImage"
    assert api["9"]["inputs"]["model"] == ["20", 0]
    assert api["10"]["inputs"]["model"] == ["20", 0]
    assert api["6"]["inputs"]["images.image_1"] == ["15", 0]
    assert api["6"]["inputs"]["width"] == 4096 and api["6"]["inputs"]["height"] == 4096

    api_fb, _, notes_fb = srv.build_h3_image_api_prompt(
        "Test prompt",
        unet_name="u.safetensors",
        clip_name="c.safetensors",
        object_info={"UNETLoader": {}},
    )
    assert api_fb["8"]["class_type"] == "KSamplerSelect"
    assert api_fb["8"]["inputs"]["sampler_name"] == "lcm"
    assert any("SamplerLCM" in n for n in notes_fb)

    llm = srv.OpenRouterChatClient(
        openrouter_key="sk-or-test",
        xai_key="xai-test",
        free_only=True,
        preferred_model="nousresearch/hermes-4-405b",
    )
    chain = llm.candidate_chain()
    assert all(prov == "openrouter" and (mid.endswith(":free") or mid == "openrouter/free") for prov, mid in chain), chain
    print("PASS: unit tests (resolution snap, API prompt builder, SamplerLCM fallback, LLM_FREE_ONLY guard)", flush=True)


async def test_e2e_full():
    with tempfile.TemporaryDirectory() as td:
        comfy_dir = os.path.join(td, "ComfyUI")
        out_dir = os.path.join(td, "outputs")
        data_dir = os.path.join(td, "app_data")
        user_ckpt_dir = os.path.join(td, "drive_checkpoints")
        user_lora_dir = os.path.join(td, "drive_loras")
        for sub, fname in [
            ("diffusion_models", "minimax_h3_image_pruned_int8_convrot.safetensors"),
            ("diffusion_models", "minimax_h3_image_pruned_w4a8.safetensors"),
            ("text_encoders", "qwen3vl_32b_h3_ultra_uncensored_heretic_int8_convrot.safetensors"),
            ("text_encoders", "qwen3vl_32b_minimax_h3_int8_convrot.safetensors"),
            ("vae", "minimax_h3_image_vae_fp16.safetensors"),
            ("loras", "PinkFluffyBunny_MiniMax_H3_fl2v.safetensors"),
        ]:
            p = os.path.join(comfy_dir, "models", sub, fname)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "wb").write(b"fake")
        os.makedirs(out_dir, exist_ok=True)
        os.makedirs(data_dir, exist_ok=True)
        os.makedirs(user_ckpt_dir, exist_ok=True)
        os.makedirs(user_lora_dir, exist_ok=True)

        fake_comfy = FakeComfy(out_dir)
        fake_or = FakeOpenRouter()

        def _dispatch(method: str, url: str, **kw):
            u = urllib.parse.urlsplit(url)
            if u.netloc == "fake-comfy":
                return fake_comfy.handle(method, u.path, **kw)
            if u.netloc == "fake-or":
                return fake_or.handle(method, u.path, **kw)
            raise AssertionError(f"Unexpected URL: {url}")

        token = srv.load_or_create_token(data_dir)
        fp = srv.token_fingerprint(token)
        srv.atomic_write_text(os.path.join(data_dir, "pair_once"), "1\n")

        backend = srv.ComfyBackend(
            "http://fake-comfy", comfy_dir, out_dir,
            user_ckpt_dir=user_ckpt_dir, user_lora_dir=user_lora_dir,
        )
        state = srv.AppState(os.path.join(data_dir, "state.json"))
        assets = srv.AssetStore(os.path.join(data_dir, "assets"))
        review = srv.ReviewStore(out_dir)
        store = srv.JobStore(os.path.join(data_dir, "jobs"), loop=asyncio.get_running_loop())
        worker = srv.GpuWorker(store, backend, state, assets)
        llm = srv.OpenRouterChatClient(
            openrouter_key="sk-or-fake",
            free_only=True,
            openrouter_base="http://fake-or",
        )
        app = srv.build_app(
            backend=backend, state=state, assets=assets, review=review,
            store=store, worker=worker, llm=llm, token=token, data_dir=data_dir,
        )
        auth_h = {"Authorization": f"Bearer {token}"}

        with mock.patch("requests.get", side_effect=lambda u, **k: _dispatch("GET", u, **k)), \
             mock.patch("requests.post", side_effect=lambda u, **k: _dispatch("POST", u, **k)):
            worker.start()
            try:
                transport = httpx.ASGITransport(app=app)
                async with httpx.AsyncClient(transport=transport, base_url="http://test") as cli:
                    # 1. 認証 & health
                    assert (await cli.get("/v1/capabilities")).status_code == 401
                    r = await cli.get("/v1/health")
                    assert r.status_code == 200
                    h = r.json()
                    assert h["ok"] and h["backend"] == "colab-h3-image"
                    assert h["comfy"]["h3"] == "up" and h["te_mode"] == "heretic"
                    assert h["gpu"]["vram_free_mb"] > 0

                    # 2. ペアリング 1 回限り
                    r = await cli.get(f"/dl/{fp}/pair.json")
                    assert r.status_code == 200 and r.json()["token"] == token
                    assert (await cli.get(f"/dl/{fp}/pair.json")).status_code == 404

                    # 3. Capabilities & int/float リテラル型契約 (Android rangeIsInt 互換)
                    r = await cli.get("/v1/capabilities", headers=auth_h)
                    assert r.status_code == 200
                    raw_compact = r.text.replace(" ", "")
                    caps = r.json()
                    assert caps["kinds"] == ["image"]
                    assert caps["image"]["size_default"] == {"width": 3328, "height": 4992}
                    assert '"krea2_s_noise":[0.0,2.0]' in raw_compact
                    assert '"krea2_steps":[2,12]' in raw_compact
                    assert '"krea2_use_heretic_te":[0,1]' in raw_compact

                    # 4. 設定 (checkpoint / loras / tuning)
                    r = await cli.put("/v1/krea2/checkpoint", headers=auth_h, json={"name": "minimax_h3_image_pruned_w4a8.safetensors"})
                    assert r.status_code == 200 and r.json()["current"] == "minimax_h3_image_pruned_w4a8.safetensors"
                    r = await cli.put("/v1/krea2/loras", headers=auth_h,
                                      json={"stack": [{"file": "PinkFluffyBunny_MiniMax_H3_fl2v.safetensors", "strength": 0.4}]})
                    assert r.status_code == 200 and len(r.json()["stack"]) == 1
                    assert (await cli.put("/v1/krea2/loras", headers=auth_h,
                                          json={"stack": [{"file": "PinkFluffyBunny_MiniMax_H3_fl2v.safetensors", "strength": 2.5}]})).status_code == 400
                    r = await cli.put("/v1/krea2/tuning", headers=auth_h, json={"set": {"krea2_s_noise": 1.1, "krea2_s_noise_end": 0.9}})
                    assert r.status_code == 200
                    assert r.json()["effective"]["krea2_s_noise"] == 1.1 and r.json()["effective"]["krea2_s_noise_end"] == 0.9

                    # 5. バッチジョブ (正方形 3328x3328 -> 4096x4096 自動スナップ)
                    r = await cli.post("/v1/jobs", headers=auth_h, json={
                        "kind": "image",
                        "label": "test-batch",
                        "params": {"prompt": "Detailed portrait prompt for batch test", "count": 1, "width": 3328, "height": 3328},
                    })
                    assert r.status_code == 201
                    jid = r.json()["id"]
                    jcur = {}
                    for _ in range(80):
                        await asyncio.sleep(0.1)
                        jcur = (await cli.get(f"/v1/jobs/{jid}", headers=auth_h)).json()
                        if jcur["state"] in ("done", "failed"):
                            break
                    assert jcur["state"] == "done", jcur
                    assert jcur["result"]["resolution"] == "4096x4096"
                    assert len(jcur["result"]["image_urls"]) == 1
                    last_wf = fake_comfy.submitted_prompts[-1]
                    assert last_wf["1"]["inputs"]["unet_name"] == "minimax_h3_image_pruned_w4a8.safetensors"
                    assert last_wf["8"]["class_type"] == "SamplerLCM"
                    assert last_wf["8"]["inputs"]["s_noise"] == 1.1 and last_wf["8"]["inputs"]["s_noise_end"] == 0.9
                    assert last_wf["20"]["class_type"] == "H3VideoLoraLoaderForImage"
                    r = await cli.get(f"/v1/jobs/{jid}/images/0", headers=auth_h)
                    assert r.status_code == 200 and r.content.startswith(b"\x89PNG")
                    r = await cli.get(f"/v1/jobs/{jid}/images/0/thumb.jpg", headers=auth_h)
                    assert r.status_code == 200 and len(r.content) > 100

                    # 6. 素材アップロード -> 会話チャット (image_asset Edit) -> 429 :free ローテーション -> 検品 -> finalize
                    r = await cli.post("/v1/assets", headers=auth_h, files={"file": ("ref.png", _make_png_bytes((20, 40, 60)), "image/png")})
                    assert r.status_code == 201
                    aid = r.json()["id"]

                    r = await cli.post("/v1/krea2/chat", headers=auth_h, json={"text": "この構図で16MP仕上げして", "image_asset": aid})
                    assert r.status_code == 200
                    hist = {}
                    for _ in range(80):
                        await asyncio.sleep(0.1)
                        hist = (await cli.get("/v1/krea2/chat/history", headers=auth_h)).json()
                        if not hist["busy"] and len(hist["messages"]) >= 2:
                            break
                    assert not hist["busy"], hist
                    assert fake_or.called_models == [
                        "cognitivecomputations/dolphin-mistral-24b-venice-edition:free",
                        "nousresearch/hermes-3-llama-3.1-405b:free",
                    ], fake_or.called_models
                    assert len(fake_comfy.uploaded_images) >= 1
                    edit_wf = fake_comfy.submitted_prompts[-1]
                    assert "images.image_1" in edit_wf["6"]["inputs"]
                    assert "<Picture 1>" in edit_wf["6"]["inputs"]["prompt"]

                    rv = (await cli.get("/v1/krea2/review", headers=auth_h)).json()
                    assert rv["active"] and rv["total"] == 2 and len(rv["items"]) == 2
                    sid_pass, sid_rej = rv["items"][0]["sid"], rv["items"][1]["sid"]
                    assert (await cli.post("/v1/krea2/review/verdict", headers=auth_h, json={"sid": sid_pass, "verdict": "pass"})).json()["remaining"] == 1
                    assert (await cli.post("/v1/krea2/review/verdict", headers=auth_h, json={"sid": sid_rej, "verdict": "reject"})).json()["remaining"] == 0
                    fin = (await cli.post("/v1/krea2/review/finalize", headers=auth_h, json={"album": "test_album"})).json()
                    assert fin["saved"] == 1 and fin["rejected"] == 1
                    # ★ 契約厳守: finalize 後も合格画像は 200、不合格は 404
                    r_ok = await cli.get(f"/v1/krea2/images/{sid_pass}", headers=auth_h)
                    assert r_ok.status_code == 200 and r_ok.content.startswith(b"\x89PNG")
                    assert (await cli.get(f"/v1/krea2/images/{sid_rej}", headers=auth_h)).status_code == 404

                    # 7. 稼働中ホット追加: 任意名カスタム チェックポイント & サブフォルダ LoRA + トリガー自動注入
                    custom_ckpt_p = os.path.join(user_ckpt_dir, "custom_mix_v2.safetensors")
                    open(custom_ckpt_p, "wb").write(b"fake-custom-ckpt")
                    face_dir = os.path.join(user_lora_dir, "face")
                    os.makedirs(face_dir, exist_ok=True)
                    open(os.path.join(face_dir, "yui_v1.safetensors"), "wb").write(b"fake-face-lora")
                    open(os.path.join(face_dir, "yui_v1.txt"), "w", encoding="utf-8").write("yui_face_trigger\n")
                    open(os.path.join(user_lora_dir, "triggers.json"), "w", encoding="utf-8").write(
                        json.dumps({"PinkFluffyBunny_MiniMax_H3_fl2v.safetensors": "pfb_style"})
                    )

                    ck_list = (await cli.get("/v1/krea2/checkpoint", headers=auth_h)).json()["available"]
                    assert "custom_mix_v2.safetensors" in ck_list, ck_list
                    assert (await cli.put("/v1/krea2/checkpoint", headers=auth_h, json={"name": "custom_mix_v2.safetensors"})).status_code == 200

                    lr_info = (await cli.get("/v1/krea2/loras", headers=auth_h)).json()
                    cand_map = {c["file"]: c for c in lr_info["candidates"]}
                    assert "face/yui_v1.safetensors" in cand_map, cand_map
                    assert cand_map["face/yui_v1.safetensors"]["category"] == "face"
                    assert cand_map["face/yui_v1.safetensors"]["trigger"] == "yui_face_trigger"
                    assert cand_map["PinkFluffyBunny_MiniMax_H3_fl2v.safetensors"]["trigger"] == "pfb_style"
                    assert (await cli.put("/v1/krea2/loras", headers=auth_h, json={
                        "stack": [{"file": "face/yui_v1.safetensors", "strength": 0.7}]
                    })).status_code == 200

                    r = await cli.post("/v1/jobs", headers=auth_h, json={
                        "kind": "image",
                        "label": "hot-custom",
                        "params": {"prompt": "Natural sunlit portrait in Tokyo apartment", "count": 1},
                    })
                    assert r.status_code == 201
                    jid2 = r.json()["id"]
                    jcur2 = {}
                    for _ in range(80):
                        await asyncio.sleep(0.1)
                        jcur2 = (await cli.get(f"/v1/jobs/{jid2}", headers=auth_h)).json()
                        if jcur2["state"] in ("done", "failed"):
                            break
                    assert jcur2["state"] == "done", jcur2
                    hot_wf = fake_comfy.submitted_prompts[-1]
                    assert hot_wf["1"]["inputs"]["unet_name"] == "custom_mix_v2.safetensors"
                    assert hot_wf["6"]["inputs"]["prompt"].startswith("yui_face_trigger, ")
                    assert any("yui_face_trigger" in n for n in jcur2["result"]["notes"])

                    # 8. 未成年ガード (400) & 1280px 検品プレビュー & 不在 checkpoint 自動フォールバック & GET /v1/jobs
                    assert (await cli.post("/v1/krea2/chat", headers=auth_h, json={"text": "15歳の少女"})).status_code == 400
                    r_t1280 = await cli.get(f"/v1/krea2/images/{sid_pass}/thumb.jpg?size=1280", headers=auth_h)
                    assert r_t1280.status_code == 200 and r_t1280.content.startswith(b"\xff\xd8")
                    jlist = (await cli.get("/v1/jobs", headers=auth_h)).json()
                    assert isinstance(jlist, list) and len(jlist) >= 2
                    # verdict 必須キー欠落は 400（404 ではない）
                    assert (await cli.post("/v1/krea2/review/verdict", headers=auth_h, json={})).status_code == 400
                    # カスタム ckpt 削除（Drive + ローカル複製とも不在＝A100→L4 切替相当）後も既定へフォールバックして成功すること
                    os.remove(custom_ckpt_p)
                    local_custom_p = os.path.join(comfy_dir, "models", "diffusion_models", "custom_mix_v2.safetensors")
                    if os.path.exists(local_custom_p):
                        os.remove(local_custom_p)
                    r_fb = await cli.post("/v1/jobs", headers=auth_h, json={
                        "kind": "image",
                        "label": "stale-ckpt-fb",
                        "params": {"prompt": "Fallback portrait check", "count": 1},
                    })
                    assert r_fb.status_code == 201
                    jid3 = r_fb.json()["id"]
                    jcur3 = {}
                    for _ in range(80):
                        await asyncio.sleep(0.1)
                        jcur3 = (await cli.get(f"/v1/jobs/{jid3}", headers=auth_h)).json()
                        if jcur3["state"] in ("done", "failed"):
                            break
                    assert jcur3["state"] == "done", jcur3
                    assert fake_comfy.submitted_prompts[-1]["1"]["inputs"]["unet_name"] != "custom_mix_v2.safetensors"
                    assert any("既定へ切替" in n for n in jcur3["result"]["notes"])

                    # 9. WebSocket ハンドシェイク + hello 受信
                    ws_msg = await _ws_asgi_handshake(app, token)
                    assert ws_msg["type"] == "hello" and ws_msg["backend"] == "colab-h3-image"

                # 10. state.json 再起動永続化
                reloaded = srv.AppState(os.path.join(data_dir, "state.json"))
                assert reloaded.checkpoint == "custom_mix_v2.safetensors"
                assert reloaded.tuning["krea2_s_noise"] == 1.1
                assert reloaded.loras == [{"file": "face/yui_v1.safetensors", "strength": 0.7}]
            finally:
                worker.stop()

    print("PASS: full E2E (auth/pair/caps/settings/batch-16MP/chat-Edit-429-rotation/review-finalize/WS/state)", flush=True)


def test_audit_regressions():
    # 1. VAEDecodeTiled が 16MP かつ /object_info 存在時に自動採用され、4MP では VAEDecode のまま
    oi_tiled = {"SamplerLCM": {}, "VAEDecodeTiled": {}}
    wf16, _, _ = srv.build_h3_image_api_prompt(
        "Long test prompt", unet_name="u.safetensors", clip_name="c.safetensors",
        width=4096, height=4096, object_info=oi_tiled,
    )
    assert wf16["12"]["class_type"] == "VAEDecodeTiled" and wf16["12"]["inputs"]["tile_size"] == 512
    wf4, _, _ = srv.build_h3_image_api_prompt(
        "Long test prompt", unet_name="u.safetensors", clip_name="c.safetensors",
        width=2048, height=2048, object_info=oi_tiled,
    )
    assert wf4["12"]["class_type"] == "VAEDecode"

    # 2. 第 2 必須 COMBO 付き LoRA フィルタノードで両方の COMBO が埋まること
    spec_2combo = {
        "input": {
            "required": {
                "model": ["MODEL"],
                "filter_mode": ["COMBO", {"options": ["strip_audio", "keep_all"], "default": "strip_audio"}],
                "lora_name": ["COMBO", {"options": ["a.safetensors"]}],
                "strength_model": ["FLOAT", {"default": 0.5}],
            }
        }
    }
    inps = srv._build_lora_node_inputs(["1", 0], "a.safetensors", 0.7, spec_2combo)
    assert inps["lora_name"] == "a.safetensors" and inps["filter_mode"] == "strip_audio" and inps["strength_model"] == 0.7

    # 3. <think> 付き JSON 抽出 & "explicit sexual" を含む正常 NSFW 応答が拒否誤判定されないこと
    raw_think = '<think>reasoning {not json</think>\n{"action":"generate","reply":"ok","prompts":["explicit sexual adult scene in soft light"],"count_per_prompt":1,"orientation":"portrait"}'
    parsed = srv._extract_json_obj(raw_think)
    assert parsed is not None and parsed["action"] == "generate"
    assert not srv._looks_refusal("explicit sexual adult scene")

    # 4. JobStore.claim_queued と delete の競合で update() が例外を投げないこと
    with tempfile.TemporaryDirectory() as td:
        st = srv.JobStore(td)
        j = st.create("image", {"prompt": "hi"})
        assert st.delete(j["id"]) is True
        assert st.claim_queued(j["id"], 1.0) is None
        assert st.update(j["id"], state="failed") is None

    print("PASS: audit regression unit tests (VAEDecodeTiled / 2-COMBO LoRA / think-JSON / JobStore claim)", flush=True)


if __name__ == "__main__":
    test_unit_builders_and_llm_guard()
    test_audit_regressions()
    asyncio.run(test_e2e_full())
    print("\nALL PASS: t_h3_image_app_server.py", flush=True)
