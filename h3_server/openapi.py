# -*- coding: utf-8 -*-
"""pydantic のスキーマから最小の OpenAPI 3.1 文書を組む（codegen はしない。Android 側は fixture と突き合わせる）。"""
from .models import (Job, JobCreate, GenParams, PreviewRequest, PreviewResponse, LoraStackPut,
                     Progress, JobResult, Dialogue, Refs, LoraRef, Finishing, SigmaShift)
from . import __version__

_MODELS = [Job, JobCreate, GenParams, PreviewRequest, PreviewResponse, LoraStackPut, Progress,
           JobResult, Dialogue, Refs, LoraRef, Finishing, SigmaShift]

_PATHS = {
    "/v1/health": {"get": {"summary": "生存確認（無認証）"}},
    "/v1/capabilities": {"get": {"summary": "受け付ける値の一覧"}},
    "/v1/preview": {"post": {"summary": "投入プロンプトのプレビュー", "requestBody": "PreviewRequest", "response": "PreviewResponse"}},
    "/v1/assets": {"post": {"summary": "素材アップロード（multipart file）"}, "get": {"summary": "素材一覧"}},
    "/v1/assets/{id}": {"get": {"summary": "素材本体（Range 可）"}},
    "/v1/assets/{id}/thumb.jpg": {"get": {"summary": "サムネイル"}},
    "/v1/jobs": {"post": {"summary": "ジョブ投入", "requestBody": "JobCreate", "response": "Job"},
                 "get": {"summary": "ジョブ一覧（state / since / limit）"}},
    "/v1/jobs/{id}": {"get": {"summary": "ジョブ", "response": "Job"}, "delete": {"summary": "削除"}},
    "/v1/jobs/{id}/cancel": {"post": {"summary": "中断"}},
    "/v1/jobs/{id}/video": {"get": {"summary": "動画（Range / ETag）"}},
    "/v1/jobs/{id}/poster.jpg": {"get": {"summary": "ポスター"}},
    "/v1/jobs/{id}/clips/{n}": {"get": {"summary": "長尺のクリップ"}},
    "/v1/outputs": {"get": {"summary": "アプリ以前の出力一覧"}},
    "/v1/lora": {"get": {"summary": "LoRA スタック（?lane=）"}},
    "/v1/lora/{lane}": {"put": {"summary": "スタック置換", "requestBody": "LoraStackPut"}, "delete": {"summary": "全外し"}},
    "/v1/diag/dry-run": {"get": {"summary": "dry_run_h3()"}},
    "/v1/diag/object-info": {"get": {"summary": "ComfyUI のノード一覧"}},
    "/v1/ws": {"get": {"summary": "WebSocket（?token=）: job.update / job.progress / job.deleted / ping"}},
}


def build_openapi() -> dict:
    schemas = {}
    for m in _MODELS:
        s = m.model_json_schema(ref_template="#/components/schemas/{model}")
        defs = s.pop("$defs", {})
        schemas.update(defs)
        schemas[m.__name__] = s
    paths = {}
    for p, ops in _PATHS.items():
        paths[p] = {}
        for method, spec in ops.items():
            op = {"summary": spec["summary"], "responses": {"200": {"description": "OK"}}}
            if spec.get("requestBody"):
                op["requestBody"] = {"content": {"application/json": {"schema": {"$ref": f"#/components/schemas/{spec['requestBody']}"}}}}
            if spec.get("response"):
                op["responses"]["200"]["content"] = {"application/json": {"schema": {"$ref": f"#/components/schemas/{spec['response']}"}}}
            paths[p][method] = op
    return {"openapi": "3.1.0",
            "info": {"title": "h3_server", "version": __version__},
            "components": {"schemas": schemas,
                           "securitySchemes": {"bearer": {"type": "http", "scheme": "bearer"}}},
            "security": [{"bearer": []}],
            "paths": paths}
