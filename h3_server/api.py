# -*- coding: utf-8 -*-
"""HTTP / WebSocket ルート（aiohttp）。契約は計画書の API 表に従う。

認証: /v1/health 以外は `Authorization: Bearer <H3_APP_TOKEN>`。WS は ?token=。
動画配信: aiohttp FileResponse（Range / ETag 対応）。トンネル越しの再開ダウンロード前提。
"""
from __future__ import annotations

import asyncio
import json
import os
import time

from aiohttp import web
from pydantic import ValidationError

from . import __version__, auth, h3_lora
from . import jobs as jobs_mod
from .models import (JobCreate, LoraStackPut, PreviewRequest, PreviewResponse, SUPPORTED_KINDS,
                     compose_prompt, validate_for_kind, GenParams)

MAX_UPLOAD = 512 * 1024 * 1024


def hmac_eq(a: str, b: str) -> bool:
    import hmac
    return bool(a) and bool(b) and hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def _json_error(status: int, message: str, **extra):
    return web.json_response({"error": message, **extra}, status=status)


def build_app(core, store, worker, assets, token: str, backend: str, krea2_url: str | None,
              projects=None, broker=None) -> web.Application:
    @web.middleware
    async def auth_mw(request: web.Request, handler):
        p = request.path
        if p in ("/", "/v1/health") or p.startswith("/v1/ws") or p.startswith("/dl/"):
            return await handler(request)   # /dl/ は秘密パス（トークン指紋）で守る（ブラウザ DL 用）
        if not auth.check_bearer(request.headers.get("Authorization", ""), token):
            return _json_error(401, "認証が必要です（Authorization: Bearer <token>）")
        return await handler(request)

    app = web.Application(middlewares=[auth_mw], client_max_size=MAX_UPLOAD)
    app["core"], app["store"], app["worker"], app["assets"] = core, store, worker, assets
    app["backend"], app["krea2_url"], app["token"] = backend, krea2_url, token
    app["projects"] = projects

    # ---- health / capabilities -------------------------------------------------
    async def comfy_stats(url: str, timeout: float = 2.0) -> dict | None:
        import aiohttp
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=timeout)) as s:
                async with s.get(url + "/system_stats") as r:
                    if r.status == 200:
                        return await r.json()
        except Exception:
            return None
        return None

    async def h_root(_):
        return web.json_response({"name": "h3_server", "version": __version__, "api": "/v1"})

    async def h_health(request):
        h3 = await comfy_stats(core.COMFY_URL)
        k2 = await comfy_stats(krea2_url) if krea2_url else None
        gpu = None
        for src in (h3, k2):
            if src and src.get("devices"):
                d = src["devices"][0]
                gpu = {"name": d.get("name"), "vram_total_mb": round(d.get("vram_total", 0) / 1048576),
                       "vram_free_mb": round(d.get("vram_free", 0) / 1048576)}
                break
        te = (await asyncio.to_thread(core._h3_pick_te)) or ""
        te_mode = "heretic" if "heretic" in te.lower() else ("int4" if "int4" in te.lower() else "stock")
        return web.json_response({
            "ok": True, "backend": backend, "version": __version__, "time": time.time(),
            "gpu": gpu, "comfy": {"h3": "up" if h3 else "down", "krea2": "up" if k2 else ("n/a" if not krea2_url else "down")},
            "te_mode": te_mode, "te_file": te,
            "models_missing": list(getattr(core, "_H3_MODELS_MISSING", [])),
            "active_job": worker.current, "queue_len": worker.queue_len(),
        })

    async def h_capabilities(_):
        # ★ core の ready 系は同期 requests で ComfyUI を叩く。イベントループ上で直接呼ぶと
        #   （ComfyUI が同じループ上の偽物であるテストはもちろん）ループを塞ぐので必ずスレッドへ。
        def _feat():
            return {"translate": bool(core._secret("ANTHROPIC_API_KEY") or core._secret("XAI_API_KEY")),
                    "mosaic_ok": bool(core._mosaic_ok()), "fl2va": bool(core._h3_fl2va_ready()),
                    "chain_ready": bool(core._h3_chain_ready()), "krea2": bool(krea2_url)}
        features = await asyncio.to_thread(_feat)
        return web.json_response({
            "kinds": list(SUPPORTED_KINDS),
            "resolutions": list(core.H3_RESOLUTIONS.keys()),
            "megapixels": [0.4, 0.98],
            "acts": [{"key": k, "ja": v.get("ja", k)} for k, v in core.H3_ACT_PRESETS.items()],
            "intensities": list(core.H3_INTENSITY.keys()),
            "cameras": ["fixed", "dynamic"],
            "seconds": {"min": 4, "max": 15, "default": 5},
            "turbo_default": bool(core.H3_TURBO),
            "steps_default": int(core.H3_TURBO_STEPS if core.H3_TURBO else core.H3_STEPS),
            "sigma_shift_default": {"video": core.H3_SHIFT_VIDEO, "audio": core.H3_SHIFT_AUDIO},
            "finishing_default": {"vfi": bool(core.H3_VFI), "loudnorm": bool(core.H3_LOUDNORM),
                                  "mosaic": bool(core.H3_MOSAIC), "grain": bool(core.H3_GRAIN)},
            "features": features,
            "image": _krea2_caps(),
        })

    def _krea2_caps():
        """画像（Krea2）タブがサーバーに聞く一式。アプリ側に定数を持たせないための情報源。"""
        from . import krea2_core as K
        return {
            "checkpoints": list(K._KREA2_AVAILABLE_CKPTS),
            "checkpoint_default": K._KREA2_MODEL,
            "scene_types": ["solo", "pov", "oral", "sex", "lesbian"],
            "size_default": {"width": 1024, "height": 1536},
            "size_max": 2048,
            "count_max": 200,
            "pool_max": 30,
            # /tune 相当。キー→(下限, 上限)。krea2_ で始まるものだけが画像に効く。
            "tuning_range": {k: list(v) for k, v in K._TUNE_RANGE.items() if k.startswith("krea2_")},
            "tuning_default": dict(K.KREA2_DEFAULTS),
            "sampling_presets": {k: v.get("label", k) for k, v in K._SAMPLING_PRESETS.items()},
            "sec_per_image": jobs_mod.KREA2_SEC_PER_IMAGE,
        }

    # ---- preview ----------------------------------------------------------------
    async def h_preview(request):
        try:
            req = PreviewRequest.model_validate(await request.json())
        except (ValidationError, ValueError) as e:
            return _json_error(400, "リクエストが不正です", detail=str(e)[:800])
        gp = GenParams(prompt=req.prompt, dialogue=req.dialogue)
        prompt_in = compose_prompt(gp)
        tags = [f"<Picture {i + 1}>" for i in range(req.n_refs)]
        warnings = []
        try:
            built = await asyncio.to_thread(core._h3_preview_prompt, prompt_in, req.act, req.intensity,
                                            req.camera, tags, req.lane)
        except Exception as e:
            return _json_error(500, "プロンプト構築に失敗", detail=str(e)[:400])
        if core._h3_ascii_ratio(prompt_in) < 0.9 and not (core._secret("ANTHROPIC_API_KEY") or core._secret("XAI_API_KEY")):
            warnings.append("英訳の API キーが無いため原文のまま投入されます（H3 は原語を台詞として読み上げます）")
        return web.json_response(PreviewResponse(prompt_in=prompt_in, prompt_submitted=built, warnings=warnings).model_dump())

    # ---- assets -----------------------------------------------------------------
    async def h_asset_put(request):
        reader = await request.multipart()
        field = await reader.next()
        while field is not None and field.name != "file":
            field = await reader.next()
        if field is None:
            return _json_error(400, "multipart の 'file' が必要です")
        filename = field.filename or "upload.bin"
        chunks, total = [], 0
        while True:
            c = await field.read_chunk(1024 * 1024)
            if not c:
                break
            total += len(c)
            if total > MAX_UPLOAD:
                return _json_error(413, "ファイルが大きすぎます")
            chunks.append(c)
        try:
            meta = await asyncio.to_thread(assets.put, filename, b"".join(chunks))
        except ValueError as e:
            return _json_error(400, str(e))
        return web.json_response(meta, status=201)

    async def h_asset_get(request):
        p = assets.path(request.match_info["id"])
        if not p:
            return _json_error(404, "素材がありません")
        return web.FileResponse(p, headers={"Cache-Control": "private, max-age=86400"})

    async def h_asset_thumb(request):
        p = await asyncio.to_thread(assets.thumb, request.match_info["id"])
        if not p:
            return _json_error(404, "サムネイルを作れません")
        return web.FileResponse(p, headers={"Cache-Control": "private, max-age=86400"})

    async def h_asset_list(request):
        return web.json_response(assets.list(int(request.query.get("limit", 100))))

    # ---- jobs ------------------------------------------------------------------
    async def h_job_create(request):
        try:
            req = JobCreate.model_validate(await request.json())
        except (ValidationError, ValueError) as e:
            return _json_error(400, "リクエストが不正です", detail=str(e)[:1200])
        if req.kind not in SUPPORTED_KINDS:
            return _json_error(501, f"kind={req.kind} はこの版では未実装です", supported=list(SUPPORTED_KINDS))
        errs = validate_for_kind(req.kind, req.params)
        p = req.params
        if p.res and p.res not in core.H3_RESOLUTIONS:
            errs.append(f"res は {list(core.H3_RESOLUTIONS)} のいずれか")
        if p.act and p.act not in core.H3_ACT_PRESETS:
            errs.append(f"act は {list(core.H3_ACT_PRESETS)} のいずれか")
        if p.intensity and p.intensity not in core.H3_INTENSITY:
            errs.append(f"intensity は {list(core.H3_INTENSITY)} のいずれか")
        for aid in ([p.image_asset] if p.image_asset else []) + (list(p.refs.images) if p.refs else []) \
                + ([p.refs.motion_video] if p.refs and p.refs.motion_video else []) \
                + ([p.refs.voice_audio] if p.refs and p.refs.voice_audio else []):
            if not assets.get(aid):
                errs.append(f"素材がありません: {aid}")
        if p.loras:
            lane = "r2v" if req.kind == "r2v" else "fl2va"
            for l in p.loras:
                err, _ = h3_lora.validate_entry(core, lane, l.file, l.strength)
                if err:
                    errs.append(err)
        if errs:
            return _json_error(400, "入力に問題があります", errors=errs)
        if getattr(core, "_H3_MODELS_MISSING", []):
            return _json_error(503, "必須モデルが揃っていません", missing=core._H3_MODELS_MISSING)
        job = store.create(req, backend=backend)
        worker.submit(job.id)
        return web.json_response(job.public(), status=201)

    async def h_job_list(request):
        q = request.query
        since = float(q["since"]) if q.get("since") else None
        items = store.list(state=q.get("state"), since=since, limit=int(q.get("limit", 100)))
        return web.json_response([j.public() for j in items])

    def _job_or_404(request):
        job = store.get(request.match_info["id"])
        return job

    async def h_job_get(request):
        job = _job_or_404(request)
        if not job:
            return _json_error(404, "ジョブがありません")
        return web.json_response(job.public())

    async def h_job_cancel(request):
        job = _job_or_404(request)
        if not job:
            return _json_error(404, "ジョブがありません")
        state = worker.cancel(job.id)
        return web.json_response({"id": job.id, "state": state, "job": store.get(job.id).public()})

    async def h_job_delete(request):
        job = _job_or_404(request)
        if not job:
            return _json_error(404, "ジョブがありません")
        if job.state in ("preparing", "running", "post"):
            return _json_error(409, "実行中のジョブは削除できません（先に cancel）")
        store.delete(job.id)
        return web.json_response({"ok": True})

    def _video_path(job):
        if not job or not job.result or not job.result.video:
            return None
        v = os.path.abspath(job.result.video)
        base = os.path.abspath(core.OUTPUT_BASE)
        if not v.startswith(base) or not os.path.exists(v):
            return None
        return v

    async def h_job_video(request):
        job = _job_or_404(request)
        v = _video_path(job)
        if not v:
            return _json_error(404, "動画がありません")
        return web.FileResponse(v, headers={"Cache-Control": "private, max-age=86400",
                                            "Content-Disposition": f'inline; filename="{os.path.basename(v)}"'})

    async def h_job_poster(request):
        from .assets import make_poster
        job = _job_or_404(request)
        v = _video_path(job)
        if not v:
            return _json_error(404, "動画がありません")
        out = os.path.splitext(v)[0] + "_poster.jpg"
        if not os.path.exists(out):
            await asyncio.to_thread(make_poster, assets.ffmpeg, v, out)
        if not os.path.exists(out):
            return _json_error(500, "ポスターを作れません")
        return web.FileResponse(out, headers={"Cache-Control": "private, max-age=86400"})

    # ---- Krea2 画像（kind=image は 1 ジョブ N 枚）--------------------------------------
    def _image_path(job, n):
        """job の n 枚目の実パス。OUTPUT_BASE の外は出さない（動画と同じ規約）。"""
        if not job or not job.result or not job.result.images:
            return None
        try:
            p = os.path.abspath(job.result.images[int(n)])
        except (ValueError, IndexError):
            return None
        base = os.path.abspath(core.OUTPUT_BASE)
        if not p.startswith(base) or not os.path.exists(p):
            return None
        return p

    async def h_job_images(request):
        """この job の画像の一覧（枚数と取得 URL）。失敗枚数と警告もここで返す。"""
        job = _job_or_404(request)
        r = job.result
        n = len(r.images) if (r and r.images) else 0
        return web.json_response({
            "job_id": job.id, "count": n,
            "failed": (r.failed if r else 0), "notes": (r.notes if r else []),
            "seeds": (r.seeds if r else []),
            "items": [{"index": i,
                       "url": f"/v1/jobs/{job.id}/images/{i}",
                       "thumb_url": f"/v1/jobs/{job.id}/images/{i}/thumb.jpg"}
                      for i in range(n)],
        })

    async def h_job_image(request):
        job = _job_or_404(request)
        p = _image_path(job, request.match_info["n"])
        if not p:
            return _json_error(404, "画像がありません")
        return web.FileResponse(p, headers={
            "Cache-Control": "private, max-age=86400",
            "Content-Disposition": f'inline; filename="{os.path.basename(p)}"'})

    async def h_job_image_thumb(request):
        from .assets import make_image_thumb
        job = _job_or_404(request)
        p = _image_path(job, request.match_info["n"])
        if not p:
            return _json_error(404, "画像がありません")
        out = os.path.join(os.path.dirname(p), ".thumb",
                           os.path.splitext(os.path.basename(p))[0] + ".jpg")
        if not os.path.exists(out):
            await asyncio.to_thread(make_image_thumb, p, out)
        if not os.path.exists(out):
            return _json_error(500, "サムネイルを作れません")
        return web.FileResponse(out, headers={"Cache-Control": "private, max-age=86400"})

    async def h_job_clip(request):
        job = _job_or_404(request)
        try:
            n = int(request.match_info["n"])
            c = job.result.clips[n]
        except Exception:
            return _json_error(404, "クリップがありません")
        c = os.path.abspath(c)
        if not c.startswith(os.path.abspath(core.OUTPUT_BASE)) or not os.path.exists(c):
            return _json_error(404, "クリップがありません")
        return web.FileResponse(c)

    # ---- outputs（アプリ以前の出力を閲覧） -------------------------------------------
    async def h_outputs(request):
        limit = int(request.query.get("limit", 50))
        base = core.OUTPUT_BASE
        found = []
        for dp, _dn, fn in os.walk(base):
            for f in fn:
                if f.lower().endswith(".mp4"):
                    p = os.path.join(dp, f)
                    try:
                        st = os.stat(p)
                    except OSError:
                        continue
                    found.append({"path": os.path.relpath(p, base).replace(os.sep, "/"),
                                  "bytes": st.st_size, "mtime": st.st_mtime})
        found.sort(key=lambda x: x["mtime"], reverse=True)
        return web.json_response(found[:limit])

    async def h_output_file(request):
        rel = request.match_info["rel"]
        p = os.path.abspath(os.path.join(core.OUTPUT_BASE, rel))
        if not p.startswith(os.path.abspath(core.OUTPUT_BASE)) or not os.path.isfile(p):
            return _json_error(404, "ファイルがありません")
        return web.FileResponse(p)

    # ---- lora --------------------------------------------------------------------
    async def h_lora_get(request):
        return web.json_response(h3_lora.describe(core, request.query.get("lane", "fl2va")))

    async def h_lora_put(request):
        lane = request.match_info["lane"]
        try:
            req = LoraStackPut.model_validate(await request.json())
        except (ValidationError, ValueError) as e:
            return _json_error(400, "リクエストが不正です", detail=str(e)[:800])
        errors, stack, warnings = h3_lora.set_stack(core, lane, [e.model_dump() for e in req.stack])
        if errors:
            return _json_error(400, "LoRA を載せられません", errors=errors)
        d = h3_lora.describe(core, lane)
        d["warnings"] = warnings
        return web.json_response(d)

    async def h_lora_delete(request):
        lane = request.match_info["lane"]
        h3_lora.clear_stack(core, None if lane == "all" else lane)
        return web.json_response({"ok": True, "fl2va": h3_lora.describe(core, "fl2va")["stack"],
                                  "r2v": h3_lora.describe(core, "r2v")["stack"]})

    # ---- diag ----------------------------------------------------------------------
    async def h_dry_run(request):
        try:
            rep = await asyncio.to_thread(core.dry_run_h3)
        except Exception as e:
            return _json_error(500, "dry-run に失敗", detail=str(e)[:600])
        return web.json_response(rep, dumps=lambda o: json.dumps(o, ensure_ascii=False, default=str))

    async def h_object_info(request):
        info = await asyncio.to_thread(core._h3_object_info)
        return web.json_response({"n": len(info or {}), "types": sorted((info or {}).keys())})

    async def h_openapi(request):
        from .openapi import build_openapi
        return web.json_response(build_openapi())

    # ---- STUDIO MODE（企画→台本→…を段階確認で 1 作品に）------------------------------
    def _studio_or_501():
        if projects is None:
            return _json_error(501, "STUDIO は無効です（XAI_API_KEY 未設定？サーバーログを確認）")
        return None

    async def h_studio_list(_):
        if (e := _studio_or_501()):
            return e
        return web.json_response(projects.list())

    async def h_studio_create(request):
        if (e := _studio_or_501()):
            return e
        try:
            from .models import ProjectCreate
            req = ProjectCreate.model_validate(await request.json())
        except (ValidationError, ValueError) as ex:
            return _json_error(400, "リクエストが不正です", detail=str(ex)[:400])
        from . import studio
        g = studio.guard_text(req.concept + " " + req.mood)
        if g:
            return _json_error(400, g)
        proj = projects.create(req.concept, req.mood)
        return web.json_response(proj, status=201)

    async def h_studio_get(request):
        if (e := _studio_or_501()):
            return e
        proj = projects.get(request.match_info["pid"])
        return web.json_response(proj) if proj else _json_error(404, "作品がありません")

    async def h_studio_delete(request):
        if (e := _studio_or_501()):
            return e
        ok = projects.delete(request.match_info["pid"])
        return web.json_response({"ok": ok}) if ok else _json_error(404, "作品がありません")

    async def h_studio_propose(request):
        if (e := _studio_or_501()):
            return e
        pid, stage = request.match_info["pid"], request.match_info["stage"]
        try:
            proj = await asyncio.to_thread(projects.propose, pid, stage)
        except KeyError:
            return _json_error(404, "作品がありません")
        except Exception as ex:
            return _json_error(400, str(ex)[:600])
        return web.json_response(proj)

    async def h_studio_edit(request):
        if (e := _studio_or_501()):
            return e
        pid, stage = request.match_info["pid"], request.match_info["stage"]
        try:
            body = await request.json()
            proj = projects.edit(pid, stage, body.get("value", body))
        except KeyError:
            return _json_error(404, "作品がありません")
        except Exception as ex:
            return _json_error(400, str(ex)[:400])
        return web.json_response(proj)

    async def h_studio_approve(request):
        if (e := _studio_or_501()):
            return e
        pid, stage = request.match_info["pid"], request.match_info["stage"]
        try:
            proj = projects.approve(pid, stage)
        except KeyError:
            return _json_error(404, "作品がありません")
        except Exception as ex:
            return _json_error(400, str(ex)[:400])
        return web.json_response(proj)

    async def h_studio_run(request):
        """GPU 段（character/voice/scenes）のジョブ投入、または assemble（ffmpeg 連結）を起動する。"""
        if (e := _studio_or_501()):
            return e
        pid, stage = request.match_info["pid"], request.match_info["stage"]
        try:
            proj = await asyncio.to_thread(projects.run, pid, stage)
        except KeyError:
            return _json_error(404, "作品がありません")
        except Exception as ex:
            return _json_error(400, str(ex)[:600])
        return web.json_response(proj)

    async def h_studio_asset(request):
        """作品ディレクトリの成果物（voice_ref.wav / scene_N.mp4 / master.mp4 / cover.jpg）を配る。"""
        if (e := _studio_or_501()):
            return e
        pid = request.match_info["pid"]
        name = os.path.basename(request.match_info["name"])
        proj = projects.get(pid)
        if not proj:
            return _json_error(404, "作品がありません")
        rel = (proj.get("assets") or {}).get(name) or (name if name in
               ("master.mp4", "cover.jpg", "voice_ref.wav") or name.startswith("scene_") else None)
        if not rel:
            return _json_error(404, "そのアセットはありません")
        p = os.path.abspath(os.path.join(projects._dir(pid), os.path.basename(rel)))
        if not p.startswith(os.path.abspath(projects._dir(pid))) or not os.path.isfile(p):
            return _json_error(404, "ファイルがありません")
        return web.FileResponse(p, headers={"Cache-Control": "private, max-age=3600"})

    # ---- APK 配布（ブラウザは Authorization ヘッダを付けられないので、秘密パスで data/apk/ だけ配る） ----
    async def h_dl(request):
        secret = request.match_info["secret"]
        name = os.path.basename(request.match_info["name"])
        if not hmac_eq(secret, auth.fingerprint(token)) or not name.lower().endswith(".apk"):
            return _json_error(404, "not found")
        p = os.path.join(core.LOCAL_DATA_DIR, "apk", name)
        if not os.path.isfile(p):
            return _json_error(404, "not found")
        return web.FileResponse(p, headers={"Content-Type": "application/vnd.android.package-archive",
                                            "Content-Disposition": f'attachment; filename="{name}"'})

    # ---- ペアリング（一回きり）: data/pair_once が存在する間だけ、秘密パスでトークンを 1 度返して消す ----
    async def h_pair(request):
        secret = request.match_info["secret"]
        if not hmac_eq(secret, auth.fingerprint(token)):
            return _json_error(404, "not found")
        flag = os.path.join(core.LOCAL_DATA_DIR, "pair_once")
        if not os.path.exists(flag):
            return _json_error(404, "ペアリングは有効ではありません（サーバー側で data/pair_once を作ると 1 回だけ有効）")
        try:
            os.remove(flag)   # 先に消す（同時アクセスで 2 回返さない）
        except OSError:
            return _json_error(404, "not found")
        return web.json_response({"token": token, "backend": backend, "version": __version__},
                                 headers={"Cache-Control": "no-store"})

    # ---- websocket -----------------------------------------------------------------
    async def h_ws(request):
        if not auth.check_query_token(request.query.get("token", ""), token):
            return _json_error(401, "token が必要です")
        ws = web.WebSocketResponse(heartbeat=20.0)
        await ws.prepare(request)
        q = store.subscribe()
        try:
            await ws.send_json({"type": "hello", "backend": backend, "active_job": worker.current,
                               "queue_len": worker.queue_len()})
            while not ws.closed:
                try:
                    ev = await asyncio.wait_for(q.get(), timeout=15.0)
                except asyncio.TimeoutError:
                    await ws.send_json({"type": "ping", "time": time.time()})
                    continue
                await ws.send_json(ev)
        except (ConnectionResetError, asyncio.CancelledError):
            pass
        finally:
            store.unsubscribe(q)
        return ws

    app.add_routes([
        web.get("/", h_root),
        web.get("/v1/health", h_health),
        web.get("/v1/capabilities", h_capabilities),
        web.post("/v1/preview", h_preview),
        web.post("/v1/assets", h_asset_put),
        web.get("/v1/assets", h_asset_list),
        web.get("/v1/assets/{id}", h_asset_get),
        web.get("/v1/assets/{id}/thumb.jpg", h_asset_thumb),
        web.post("/v1/jobs", h_job_create),
        web.get("/v1/jobs", h_job_list),
        web.get("/v1/jobs/{id}", h_job_get),
        web.post("/v1/jobs/{id}/cancel", h_job_cancel),
        web.delete("/v1/jobs/{id}", h_job_delete),
        web.get("/v1/jobs/{id}/video", h_job_video),
        web.get("/v1/jobs/{id}/poster.jpg", h_job_poster),
        web.get("/v1/jobs/{id}/clips/{n}", h_job_clip),
        web.get("/v1/jobs/{id}/images", h_job_images),
        web.get("/v1/jobs/{id}/images/{n}", h_job_image),
        web.get("/v1/jobs/{id}/images/{n}/thumb.jpg", h_job_image_thumb),
        web.get("/v1/outputs", h_outputs),
        web.get("/v1/outputs/file/{rel:.*}", h_output_file),
        web.get("/v1/lora", h_lora_get),
        web.put("/v1/lora/{lane}", h_lora_put),
        web.delete("/v1/lora/{lane}", h_lora_delete),
        web.get("/v1/diag/dry-run", h_dry_run),
        web.get("/v1/diag/object-info", h_object_info),
        web.get("/v1/openapi.json", h_openapi),
        web.get("/v1/ws", h_ws),
        web.get("/v1/studio", h_studio_list),
        web.post("/v1/studio", h_studio_create),
        web.get("/v1/studio/{pid}", h_studio_get),
        web.delete("/v1/studio/{pid}", h_studio_delete),
        web.post("/v1/studio/{pid}/{stage}/propose", h_studio_propose),
        web.post("/v1/studio/{pid}/{stage}/edit", h_studio_edit),
        web.post("/v1/studio/{pid}/{stage}/approve", h_studio_approve),
        web.post("/v1/studio/{pid}/{stage}/run", h_studio_run),
        web.get("/v1/studio/{pid}/assets/{name}", h_studio_asset),
        web.get("/dl/{secret}/pair.json", h_pair),
        web.get("/dl/{secret}/{name}", h_dl),
    ])
    # Krea2（会話・設定・検品）。broker は server.py が渡す（画像レーンの確保に使う）
    from . import krea2_api
    krea2_api.add_routes(app, core, store, worker, assets, broker=broker)
    return app
