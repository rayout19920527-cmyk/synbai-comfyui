# -*- coding: utf-8 -*-
"""素材（画像・動画・音声）の受け渡し。id は内容の sha256（同じファイルは 1 回しか置かない）。

  data/assets/{sha}{ext}        本体
  data/assets/{sha}.json        メタ（kind / bytes / width / height / duration / name）
  data/assets/thumbs/{sha}.jpg  サムネイル（画像は PIL、動画は ffmpeg の先頭フレーム）
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import time

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
VIDEO_EXTS = {".mp4", ".mov", ".webm", ".mkv", ".m4v"}
AUDIO_EXTS = {".wav", ".mp3", ".m4a", ".flac", ".ogg", ".aac"}


def kind_of(ext: str) -> str | None:
    e = ext.lower()
    if e in IMAGE_EXTS:
        return "image"
    if e in VIDEO_EXTS:
        return "video"
    if e in AUDIO_EXTS:
        return "audio"
    return None


class AssetStore:
    def __init__(self, root: str, ffmpeg: str = "ffmpeg", ffprobe: str = "ffprobe"):
        self.root = root
        self.thumbs = os.path.join(root, "thumbs")
        os.makedirs(self.thumbs, exist_ok=True)
        self.ffmpeg = ffmpeg
        self.ffprobe = ffprobe

    # ---- 書き込み -------------------------------------------------------------
    def put(self, filename: str, data: bytes) -> dict:
        ext = os.path.splitext(filename or "")[1].lower()
        kind = kind_of(ext)
        if kind is None:
            raise ValueError(f"対応していない拡張子です: {ext or '(なし)'}")
        sha = hashlib.sha256(data).hexdigest()
        path = os.path.join(self.root, sha + ext)
        if not os.path.exists(path):
            tmp = path + f".{os.getpid()}.tmp"
            with open(tmp, "wb") as f:
                f.write(data)
            os.replace(tmp, path)
        meta = self.get(sha)
        if meta:
            return meta
        meta = {"id": sha, "name": os.path.basename(filename), "kind": kind, "ext": ext,
                "bytes": len(data), "created_at": time.time(),
                "width": None, "height": None, "duration": None}
        if kind == "image":
            try:
                from PIL import Image
                with Image.open(path) as im:
                    meta["width"], meta["height"] = im.size
            except Exception:
                pass
        else:
            meta["duration"] = self._probe_duration(path)
            if kind == "video":
                w, h = self._probe_wh(path)
                meta["width"], meta["height"] = w, h
        self._write_meta(meta)
        return meta

    def _write_meta(self, meta: dict):
        mp = os.path.join(self.root, meta["id"] + ".json")
        tmp = mp + f".{os.getpid()}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=1)
        os.replace(tmp, mp)

    # ---- 読み出し -------------------------------------------------------------
    def get(self, asset_id: str) -> dict | None:
        if not asset_id or not self._safe_id(asset_id):
            return None
        mp = os.path.join(self.root, asset_id + ".json")
        if not os.path.exists(mp):
            return None
        try:
            with open(mp, encoding="utf-8") as f:
                meta = json.load(f)
        except Exception:
            return None
        if not os.path.exists(os.path.join(self.root, asset_id + meta.get("ext", ""))):
            return None
        return meta

    def path(self, asset_id: str) -> str | None:
        meta = self.get(asset_id)
        if not meta:
            return None
        return os.path.join(self.root, asset_id + meta["ext"])

    def list(self, limit: int = 100) -> list[dict]:
        out = []
        for f in os.listdir(self.root):
            if f.endswith(".json"):
                m = self.get(f[:-5])
                if m:
                    out.append(m)
        out.sort(key=lambda m: m.get("created_at", 0), reverse=True)
        return out[:limit]

    def thumb(self, asset_id: str) -> str | None:
        meta = self.get(asset_id)
        if not meta:
            return None
        tp = os.path.join(self.thumbs, asset_id + ".jpg")
        if os.path.exists(tp):
            return tp
        src = self.path(asset_id)
        try:
            if meta["kind"] == "image":
                from PIL import Image
                with Image.open(src) as im:
                    im = im.convert("RGB")
                    im.thumbnail((512, 512))
                    im.save(tp, "JPEG", quality=85)
            elif meta["kind"] == "video":
                make_poster(self.ffmpeg, src, tp)
            else:
                return None
        except Exception as e:
            print(f"[assets] サムネイル失敗 {asset_id[:8]}: {str(e)[:120]}")
            return None
        return tp if os.path.exists(tp) else None

    # ---- ffprobe / ffmpeg ------------------------------------------------------
    def _probe_duration(self, path):
        try:
            r = subprocess.run([self.ffprobe, "-v", "error", "-show_entries", "format=duration",
                                "-of", "default=nw=1:nk=1", path],
                               capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
            return round(float((r.stdout or "").strip()), 2)
        except Exception:
            return None

    def _probe_wh(self, path):
        try:
            r = subprocess.run([self.ffprobe, "-v", "error", "-select_streams", "v:0",
                                "-show_entries", "stream=width,height", "-of", "csv=p=0:s=x", path],
                               capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
            w, h = (r.stdout or "").strip().split("x")[:2]
            return int(w), int(h)
        except Exception:
            return None, None

    @staticmethod
    def _safe_id(s: str) -> bool:
        return len(s) == 64 and all(c in "0123456789abcdef" for c in s)


def make_image_thumb(src: str, out_jpg: str, long_edge: int = 1080) -> str | None:
    """生成画像の軽量 JPEG を作る（検品のスワイプで先読みするので原寸 PNG は重すぎる）。

    bridge の _review_thumb（長辺 1080・quality 85）の移植。原子書き込みなので
    途中で落ちても壊れたサムネが残らない。
    """
    if not src or not os.path.exists(src):
        return None
    if os.path.exists(out_jpg):
        return out_jpg
    tmp = f"{out_jpg}.{os.getpid()}.tmp.jpg"
    try:
        from PIL import Image
        os.makedirs(os.path.dirname(out_jpg), exist_ok=True)
        with Image.open(src) as im:
            im = im.convert("RGB")
            im.thumbnail((long_edge, long_edge))
            im.save(tmp, "JPEG", quality=85)
        os.replace(tmp, out_jpg)
        return out_jpg
    except Exception as e:
        print(f"[assets] 画像サムネイル失敗 {os.path.basename(str(src))}: {str(e)[:120]}")
        try:
            os.remove(tmp)
        except OSError:
            pass
        return None


def make_poster(ffmpeg: str, video: str, out_jpg: str, width: int = 512) -> str | None:
    """動画の先頭フレームをサムネイルにする（Range 配信の前にアプリが一覧で使う）。"""
    tmp = out_jpg + ".tmp.jpg"
    r = subprocess.run([ffmpeg, "-y", "-v", "error", "-ss", "0", "-i", video, "-frames:v", "1",
                        "-vf", f"scale={width}:-2", "-q:v", "4", tmp],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    if r.returncode == 0 and os.path.exists(tmp):
        os.replace(tmp, out_jpg)
        return out_jpg
    try:
        os.remove(tmp)
    except OSError:
        pass
    return None
