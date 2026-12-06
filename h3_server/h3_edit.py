# -*- coding: utf-8 -*-
"""動画の連結・音声抽出・タイトルカード・ポスター（ffmpeg・CPU）。

STUDIO の assemble 段で使う。方針は統合動画ノートの `_concat_reencode` に合わせる:
  - 連結は **再エンコード**（`-c copy` の demuxer 連結はキーフレームスナップで 1 フレーム精度が出ない）
  - クリップごとに解像度/fps/SAR/音声フォーマットを **1 本目に揃えてから** concat filter で結合
  - 音声が無いクリップには無音を合成してから結合（`a=1` は全入力に音声が要る）
  - タイトルカードは drawtext を **textfile= 方式**（コロン/日本語のエスケープ地獄を避ける）で別クリップにして前置

このモジュールは GPU も ComfyUI も使わない。パスは呼び出し側が絶対パスで渡す。
"""
from __future__ import annotations

import os
import subprocess
import tempfile

# 同梱フォント（アプリと同じ DotGothic16）。無ければ Windows の CJK フォントに退避。
_FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
_BUNDLED_FONT = os.path.join(_FONT_DIR, "dotgothic16.ttf")
_FALLBACK_FONTS = (
    "C:/Windows/Fonts/YuGothM.ttc", "C:/Windows/Fonts/meiryo.ttc", "C:/Windows/Fonts/msgothic.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
)


def default_font() -> str | None:
    if os.path.exists(_BUNDLED_FONT):
        return _BUNDLED_FONT
    for f in _FALLBACK_FONTS:
        if os.path.exists(f):
            return f
    return None


def _run(cmd: list[str], timeout: int = 900) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=timeout)


def _ff_escape(path: str) -> str:
    """filtergraph の値に入れるパスをエスケープ（Windows のドライブレターの : を \\: に）。"""
    return path.replace("\\", "/").replace(":", "\\:")


def _has_audio(ffprobe: str, path: str) -> bool:
    try:
        r = _run([ffprobe, "-v", "error", "-select_streams", "a", "-show_entries",
                  "stream=index", "-of", "csv=p=0", path], timeout=60)
        return bool((r.stdout or "").strip())
    except Exception:
        return False


def probe_wh_fps(ffprobe: str, path: str) -> tuple[int, int, float]:
    """1 本目のクリップから連結の基準（幅・高さ・fps）を取る。取れなければ 1280x720/24。"""
    try:
        r = _run([ffprobe, "-v", "error", "-select_streams", "v:0", "-show_entries",
                  "stream=width,height,r_frame_rate", "-of", "csv=p=0:s=x", path], timeout=60)
        w, h, rate = (r.stdout or "").strip().split("x")[:3]
        num, den = (rate.split("/") + ["1"])[:2]
        fps = float(num) / float(den or 1) if float(den or 1) else 24.0
        return int(w), int(h), round(fps, 3) or 24.0
    except Exception:
        return 1280, 720, 24.0


def concat(ffmpeg: str, ffprobe: str, paths: list[str], out: str,
           width: int | None = None, height: int | None = None, fps: float | None = None,
           timeout: int = 1800) -> str:
    """paths をこの順で 1 本に再エンコード連結。W/H/fps 未指定なら 1 本目に合わせる。"""
    paths = [p for p in paths if p and os.path.exists(p)]
    if not paths:
        raise ValueError("連結するクリップがありません")
    if len(paths) == 1 and width is None and height is None and fps is None:
        # 1 本だけなら正規化不要でコピー（呼び出し側が out に別名を期待する場合のため）
        import shutil
        shutil.copy2(paths[0], out)
        return out
    w0, h0, f0 = probe_wh_fps(ffprobe, paths[0])
    W, H, F = int(width or w0), int(height or h0), float(fps or f0)
    cmd = [ffmpeg, "-y", "-v", "error"]
    for p in paths:
        cmd += ["-i", p]
    parts, labels = [], []
    for i, p in enumerate(paths):
        parts.append(
            f"[{i}:v]scale={W}:{H}:force_original_aspect_ratio=decrease,"
            f"pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={F},format=yuv420p[v{i}]")
        if _has_audio(ffprobe, p):
            parts.append(f"[{i}:a]aresample=44100,aformat=sample_fmts=fltp:channel_layouts=stereo[a{i}]")
        else:
            # 音声が無いクリップは無音を合成（動画長ぶん）
            parts.append(f"anullsrc=r=44100:cl=stereo,atrim=0:{_dur(ffprobe, p) or 15}[a{i}]")
        labels.append(f"[v{i}][a{i}]")
    fc = ";".join(parts) + ";" + "".join(labels) + f"concat=n={len(paths)}:v=1:a=1[v][a]"
    cmd += ["-filter_complex", fc, "-map", "[v]", "-map", "[a]",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", out]
    r = _run(cmd, timeout=timeout)
    if r.returncode != 0 or not os.path.exists(out):
        raise RuntimeError(f"連結に失敗: {(r.stderr or '')[-500:]}")
    return out


def _dur(ffprobe: str, path: str) -> float | None:
    try:
        r = _run([ffprobe, "-v", "error", "-show_entries", "format=duration",
                  "-of", "default=nw=1:nk=1", path], timeout=60)
        return round(float((r.stdout or "").strip()), 3)
    except Exception:
        return None


def extract_audio(ffmpeg: str, video: str, out_wav: str, sr: int = 44100, timeout: int = 300) -> str:
    """動画から声参照用の wav を抜く（16bit PCM ステレオ）。<Audio N> の参照に使う。"""
    r = _run([ffmpeg, "-y", "-v", "error", "-i", video, "-vn",
              "-acodec", "pcm_s16le", "-ar", str(sr), "-ac", "2", out_wav], timeout=timeout)
    if r.returncode != 0 or not os.path.exists(out_wav):
        raise RuntimeError(f"音声抽出に失敗: {(r.stderr or '')[-400:]}")
    return out_wav


def title_card(ffmpeg: str, ffprobe: str, video: str, out: str, title: str,
               seconds: float = 2.5, font_path: str | None = None,
               fontsize: int | None = None, timeout: int = 600) -> str:
    """video の先頭にタイトルカード（黒地・中央に title）を付けた新しい動画を out に作る。

    drawtext は textfile= 方式（日本語・記号のエスケープ回避）。フォントが無ければカードは省略して
    元動画をそのまま out にコピーする（タイトルが出ないだけで工程は止めない）。
    """
    W, H, F = probe_wh_fps(ffprobe, video)
    font = font_path or default_font()
    if not font:
        import shutil
        shutil.copy2(video, out)
        return out
    fs = int(fontsize or max(24, H // 14))
    tf = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8")
    try:
        tf.write((title or "").strip() or " ")
        tf.close()
        card = out + ".card.mp4"
        draw = (f"drawtext=fontfile='{_ff_escape(font)}':textfile='{_ff_escape(tf.name)}':"
                f"fontcolor=white:fontsize={fs}:x=(w-text_w)/2:y=(h-text_h)/2:line_spacing=12")
        r = _run([ffmpeg, "-y", "-v", "error",
                  "-f", "lavfi", "-i", f"color=c=black:s={W}x{H}:r={F}:d={seconds}",
                  "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
                  "-vf", draw, "-t", str(seconds),
                  "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                  "-c:a", "aac", "-b:a", "192k", "-shortest", card], timeout=timeout)
        if r.returncode != 0 or not os.path.exists(card):
            import shutil
            shutil.copy2(video, out)
            return out
        try:
            concat(ffmpeg, ffprobe, [card, video], out, width=W, height=H, fps=F, timeout=timeout)
        finally:
            try:
                os.remove(card)
            except OSError:
                pass
        return out
    finally:
        try:
            os.remove(tf.name)
        except OSError:
            pass


def poster(ffmpeg: str, video: str, out_jpg: str, width: int = 720) -> str | None:
    """先頭フレームを cover.jpg に。assets.make_poster と同じ実装を薄く包む。"""
    from .assets import make_poster
    return make_poster(ffmpeg, video, out_jpg, width=width)
