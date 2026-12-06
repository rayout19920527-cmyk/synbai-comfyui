# -*- coding: utf-8 -*-
"""bridge_body_h3.py（配備済み・最後の正）から Discord 非依存のコアを切り出して h3_core.py を作る。

**一度だけ走らせる道具**。以後 h3_core.py は手で保守する（生成器 _gen_local_h3.py は再生成不能で、
Discord bot 自体を廃止するのでノートは動画の真実のソースでなくなる）。
監査用に残すだけで、再実行して h3_core.py を上書きする運用にはしない。

やること（全部、行の先頭一致で「ちょうど 1 回」当たることを assert する）:
  1. 会話 UX レーン（# ━━━ MiniMax H3 会話 UX レーン）の手前までを本体にする
  2. import 時の副作用を関数化する
       - comfy_proc = _launch_comfy()      → start_comfy() の中へ
       - _wait_port の raise / watchdog スレッド起動 / preflight → start_comfy() / preflight()
       - torch の import（CUDA コンテキストをサーバープロセスが握ってしまう）→ 削除
       - 必須モデルの raise → _H3_MODELS_MISSING に記録し check_required_models() で明示
       - Discord の起動レポート print → 削除
  3. 参照キーをドット付き（ref_images.ref_image_0）にする
       - H3_REF_FORMAT の既定を "dotted" に
       - _build_h3_r2v_wf に dotted 分岐（画像・motion・voice の 3 箇所）
       - _h3_schema_issues / dry_run_h3 の Autogrow 判定がドット付きを既知扱いにする
  4. _wait_h3 に cancel（threading.Event）を足す。中断時は /interrupt を打って H3Cancelled
  5. _h3_to_english が <d>…</d>（台詞）を翻訳前にプレースホルダで守る
  6. 末尾に _h3_probe_duration / _h3_shrink_video / _h3_preview_prompt / LoRA ヘルパーを足す

使い方:  python h3_server/tools/extract_h3_core.py  [--src C:/synbai_h3/bridge_body_h3.py]
"""
import argparse
import ast
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, '..', 'h3_core.py'))

STATS = []


def _find_line(lines, prefix, start=0):
    hits = [i for i in range(start, len(lines)) if lines[i].startswith(prefix)]
    assert len(hits) == 1, f'先頭一致が {len(hits)} 件（1 件でないと危険）: {prefix!r}'
    return hits[0]


def _slice_lines(lines, start_prefix, end_prefix):
    """start_prefix の行から end_prefix の行（含まない）までを返す。"""
    s = _find_line(lines, start_prefix)
    e = _find_line(lines, end_prefix, s + 1)
    return lines[s:e]


def repl_once(src, old, new, label):
    n = src.count(old)
    assert n == 1, f'[{label}] 置換対象が {n} 件（1 件でないと危険）: {old[:70]!r}'
    STATS.append(label)
    return src.replace(old, new, 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', default='C:/synbai_h3/bridge_body_h3.py')
    a = ap.parse_args()

    raw = io.open(a.src, encoding='utf-8').read()
    lines = raw.splitlines(True)

    # ---- 1. 本体 = 会話レーンの手前まで --------------------------------------------
    cut = _find_line(lines, '# ━━━ MiniMax H3 会話 UX レーン')
    body = lines[:cut]

    # ---- 6. 末尾に足す断片（bot 部の中に埋もれている Discord-free 関数） ----------------
    tail = []
    tail += _slice_lines(lines, 'def _h3_probe_duration(path):', 'def _h3_view_url(path):')
    tail += _slice_lines(lines, 'def _h3_preview_prompt(', 'def _h3_prompt_spoiler(built):')
    lora = _slice_lines(lines, "_H3_LORA_STACK_PATH = _H3_ROOT + '/lora_stack.json'",
                        "@tree.command(name='lora'")
    tail += lora

    src = ''.join(body) + '\n\n# ---- 以下は bot 部から移した Discord-free ヘルパー ----\n' + ''.join(tail)

    # ---- 見出し -----------------------------------------------------------------
    _o = src.index('"""')                  # 先頭 docstring の開き
    old_head = src[:src.index('"""', _o + 3) + 3]   # その閉じまで
    new_head = ('# -*- coding: utf-8 -*-\n'
                '"""MiniMax H3 生成コア（Discord 非依存・手で保守する）。\n\n'
                '出自: C:/synbai_h3/bridge_body_h3.py（2026-09-01 配備版）から tools/extract_h3_core.py で\n'
                '一度だけ切り出した。以後は **このファイルを直接編集する**（生成器は退役）。\n'
                'import しても ComfyUI は起動しない。起動は start_comfy()、モデル検査は\n'
                'check_required_models()、H3 ノードの確認は preflight() を明示的に呼ぶ。\n'
                '環境変数 SYNBAI_H3_ROOT で配備ルートを切り替える（既定 C:/synbai_h3）。\n'
                '"""')
    src = new_head + src[len(old_head):]

    # ---- 2. import 時の副作用 ------------------------------------------------------
    src = repl_once(src,
                    'print("Drive:   ", DRIVE_BASE)\n'
                    'print("ComfyUI: ", COMFY_DIR)\n'
                    'print("channels:", DISCORD_CHANNEL_IDS, "guild:", DISCORD_GUILD_ID)\n',
                    '', 'discord 起動レポート(1)')
    src = repl_once(src,
                    'if not DISCORD_BOT_TOKEN or not DISCORD_CHANNEL_IDS:\n'
                    '    print("⚠️ DISCORD_BOT_TOKEN / DISCORD_CHANNEL_ID(S) が未設定。Secrets を確認。")\n',
                    '', 'discord 起動レポート(2)')
    # torch を import すると CUDA コンテキストをこのプロセスが握る（数百 MB）。サーバーは触らない。
    s = src.index('# --- GPU 確認 ---\n')
    e = src.index('# --- ffmpeg（後段の loudnorm')
    src = src[:s] + '# --- GPU 確認は行わない（torch を import すると CUDA コンテキストを握る。GPU 情報は ComfyUI の /system_stats で取る）---\n' + src[e:]
    STATS.append('torch probe 削除')

    src = repl_once(src,
                    "if _lack:\n"
                    "    raise RuntimeError(\n"
                    "        f'必須モデルが揃っていません: {_lack}。'\n"
                    "        f' python pull_models_h3.py を実行してください（部分 DL はレジュームされます）。'\n"
                    "        f' 配置先: {_models_root}')\n"
                    "print(f'必須モデル OK（quant={_H3_Q} / TE={_te_now}）')\n",
                    "_H3_MODELS_MISSING = list(_lack)\n"
                    "\n"
                    "\n"
                    "def check_required_models():\n"
                    "    \"\"\"必須モデルが無ければ RuntimeError。import 時には raise しない（サーバーが /health で見せる）。\"\"\"\n"
                    "    if _H3_MODELS_MISSING:\n"
                    "        raise RuntimeError(\n"
                    "            f'必須モデルが揃っていません: {_H3_MODELS_MISSING}。'\n"
                    "            f' python pull_models_h3.py を実行してください（部分 DL はレジュームされます）。'\n"
                    "            f' 配置先: {_models_root}')\n"
                    "\n"
                    "\n"
                    "if _lack:\n"
                    "    print(f'⚠️ 必須モデル不足: {_lack}（check_required_models() が拒否します）')\n"
                    "else:\n"
                    "    print(f'必須モデル OK（quant={_H3_Q} / TE={_te_now}）')\n",
                    '必須モデルゲートの関数化')

    src = repl_once(src, 'comfy_proc = _launch_comfy()\n', 'comfy_proc = None   # start_comfy() が立てる\n',
                    'launch を import 時に呼ばない')
    src = repl_once(src,
                    'if not _wait_port(COMFY_PORT):\n'
                    '    raise RuntimeError(f"ComfyUI did not open port {COMFY_PORT}. See {LOG_PATH}")\n',
                    '', 'wait_port の raise を外す')
    src = repl_once(src, 'threading.Thread(target=_comfy_watchdog, daemon=True).start()\n',
                    '_comfy_watchdog_thread = None\n', 'watchdog 自動起動を外す')
    src = repl_once(src,
                    '# preflight: H3 native ノードが /object_info にあるか\n'
                    'try:\n'
                    '    with urllib.request.urlopen(f"{COMFY_URL}/object_info", timeout=180) as _r:\n'
                    '        _oi = _json.load(_r)\n'
                    '    _need = ["MiniMaxH3ReferenceToVideo", "MiniMaxH3ImageToVideo", "VAEDecodeAudio",\n'
                    '             "CreateVideo", "SaveVideo", "SamplerCustomAdvanced", "BasicGuider", "KSamplerSelect", "BasicScheduler"]\n'
                    '    _miss = [n for n in _need if n not in _oi]\n'
                    '    print("preflight missing nodes:", _miss if _miss else "なし（OK）")\n'
                    '    if _miss:\n'
                    '        print("  → COMFYUI_COMMIT が PR #15224 より前の可能性。setup を最新 HEAD で再実行してください。")\n'
                    'except Exception as _e:\n'
                    '    print("⚠️ /object_info 取得失敗:", str(_e)[:160])\n',
                    'H3_REQUIRED_NODES = ["MiniMaxH3ReferenceToVideo", "MiniMaxH3ImageToVideo", "VAEDecodeAudio",\n'
                    '                     "CreateVideo", "SaveVideo", "SamplerCustomAdvanced", "BasicGuider",\n'
                    '                     "KSamplerSelect", "BasicScheduler"]\n'
                    '\n'
                    '\n'
                    'def preflight(timeout=180):\n'
                    '    """H3 native ノードが /object_info にあるか。無いノード名のリストを返す（取得失敗は例外）。"""\n'
                    '    with urllib.request.urlopen(f"{COMFY_URL}/object_info", timeout=timeout) as _r:\n'
                    '        _oi = _json.load(_r)\n'
                    '    return [n for n in H3_REQUIRED_NODES if n not in _oi]\n'
                    '\n'
                    '\n'
                    'def comfy_alive():\n'
                    '    _p = globals().get("comfy_proc")\n'
                    '    return _p is not None and _p.poll() is None\n'
                    '\n'
                    '\n'
                    'def start_comfy(timeout=600, watchdog=True):\n'
                    '    """ComfyUI を起動してポートを待ち、watchdog を立てる。戻り値は preflight() の欠落ノード。\n'
                    '    import 時には何もしない（サーバーが明示的に呼ぶ）。"""\n'
                    '    check_required_models()\n'
                    '    _launch_comfy()\n'
                    '    if not _wait_port(COMFY_PORT, timeout=timeout):\n'
                    '        raise RuntimeError(f"ComfyUI did not open port {COMFY_PORT}. See {LOG_PATH}")\n'
                    '    global _comfy_watchdog_thread\n'
                    '    if watchdog and (_comfy_watchdog_thread is None or not _comfy_watchdog_thread.is_alive()):\n'
                    '        _comfy_watchdog_stop[0] = False\n'
                    '        _comfy_watchdog_thread = threading.Thread(target=_comfy_watchdog, daemon=True)\n'
                    '        _comfy_watchdog_thread.start()\n'
                    '    return preflight()\n'
                    '\n'
                    '\n'
                    'def stop_comfy():\n'
                    '    """watchdog を止めてから ComfyUI を終了する（ポート基準なので 8188 の画像側には届かない）。"""\n'
                    '    _comfy_watchdog_stop[0] = True\n'
                    '    _kill_stale_comfy(COMFY_PORT)\n'
                    '    globals()["comfy_proc"] = None\n',
                    'preflight / start_comfy / stop_comfy')
    src = repl_once(src, 'print(f"★ ComfyUI UI: http://127.0.0.1:{COMFY_PORT}")\n\n'
                         'print("セル3 完了。ComfyUI 稼働中（バックグラウンド）。セル4 -> 5 へ。")\n',
                    '', 'セル3 完了 print')
    src = repl_once(src, 'print("セル4 OK: WF_H3_R2V / WF_H3_I2V / WF_H3_T2V + generate_h3_ref2v/i2v/t2v + longform + dry_run_h3 定義完了。")\n',
                    '', 'セル4 完了 print')

    # ---- 3. ドット付き参照キー -----------------------------------------------------
    src = repl_once(src, 'H3_REF_FORMAT = "flat"',
                    '# ★ 実 API が受理するのは「ドット付き」だけ（2026-09-02 に get_finalized_class_inputs で実証）。\n'
                    '#   finalize_prefix(prefix_list, id) = ".".join(prefix_list + [id]) なので実キーは\n'
                    '#   ref_images.ref_image_0。フラット名も グループ名も受理されず、参照が黙って無視される。\n'
                    'H3_REF_FORMAT = "dotted"',
                    'H3_REF_FORMAT 既定')
    src = repl_once(src,
                    '        else:   # "flat"\n'
                    '            for k, v in _links:\n'
                    '                wf["136"]["inputs"][k] = v\n',
                    '        elif _fmt == "dotted":\n'
                    '            for k, v in _links:\n'
                    '                wf["136"]["inputs"]["ref_images." + k] = v\n'
                    '        else:   # "flat"\n'
                    '            for k, v in _links:\n'
                    '                wf["136"]["inputs"][k] = v\n',
                    'dotted 分岐（画像）')
    src = repl_once(src,
                    '            wf["136"]["inputs"][vslots[0]] = src   # フラット展開名（ref_video_0）\n',
                    '            wf["136"]["inputs"][_h3_ref_key("ref_videos", vslots[0])] = src\n',
                    'dotted（motion）')
    src = repl_once(src,
                    '            wf["136"]["inputs"][aslots[0]] = [al, 0]   # フラット展開名（ref_audio_0）\n',
                    '            wf["136"]["inputs"][_h3_ref_key("ref_audios", aslots[0])] = [al, 0]\n',
                    'dotted（voice）')
    src = repl_once(src, 'def _build_h3_r2v_wf(face_images, motion_video=None, voice_audio=None,\n',
                    'def _h3_ref_key(group, name):\n'
                    '    """Autogrow 参照入力の API キー。dotted なら "ref_videos.ref_video_0"、それ以外はフラット名。"""\n'
                    '    return f"{group}.{name}" if str(globals().get("H3_REF_FORMAT", "dotted")) == "dotted" else name\n'
                    '\n'
                    '\n'
                    'def _build_h3_r2v_wf(face_images, motion_video=None, voice_audio=None,\n',
                    '_h3_ref_key ヘルパー')
    # スキーマ検査: ドット付きは「グループ名.展開名」なので、グループ名が Autogrow なら展開名で判定する
    src = repl_once(src,
                    '        def _autogrow_ok(k):\n'
                    '            for _p, _m in _grow_pfx:\n',
                    '        def _autogrow_ok(k):\n'
                    '            if "." in k:\n'
                    '                _g, _, _rest = k.partition(".")\n'
                    '                if _g in _grow_groups:\n'
                    '                    k = _rest\n'
                    '            for _p, _m in _grow_pfx:\n',
                    'schema_issues のドット対応')
    src = repl_once(src,
                    '    ref_keys_sent = sorted([k for k in _n136 if re.fullmatch(r"ref_(image|video|video_audio|audio)_\\d+", k)])\n',
                    '    ref_keys_sent = sorted([k for k in _n136\n'
                    '                            if re.fullmatch(r"(ref_(images|videos|video_audios|audios)\\.)?ref_(image|video|video_audio|audio)_\\d+", k)])\n',
                    'dry_run ref_keys_sent のドット対応')
    src = repl_once(src,
                    '    def _n136_known(k):\n'
                    '        if k in n136_keys:\n'
                    '            return True\n',
                    '    def _n136_known(k):\n'
                    '        if "." in k:\n'
                    '            _g, _, _rest = k.partition(".")\n'
                    '            if _g in n136_keys:\n'
                    '                k = _rest\n'
                    '        if k in n136_keys:\n'
                    '            return True\n',
                    'dry_run _n136_known のドット対応')
    src = repl_once(src,
                    'def probe_h3_ref_format(image_path, formats=("flat", "group_dict", "group_list", "group_link")):\n',
                    'def probe_h3_ref_format(image_path, formats=("dotted", "flat", "group_dict", "group_list", "group_link")):\n',
                    'probe に dotted')

    # ---- 4. _wait_h3 に cancel ------------------------------------------------------
    src = repl_once(src,
                    'def _wait_h3(prompt_id, timeout=1800):\n'
                    '    start = time.time()\n'
                    '    while time.time() - start < timeout:\n'
                    '        try:\n',
                    'class H3Cancelled(RuntimeError):\n'
                    '    """ユーザー中断（threading.Event）で生成を止めたときに投げる。"""\n'
                    '\n'
                    '\n'
                    'def _h3_interrupt():\n'
                    '    try:\n'
                    '        requests.post(f"{COMFY_URL}/interrupt", timeout=10)\n'
                    '    except Exception as _e:\n'
                    '        print("[h3] /interrupt 失敗:", str(_e)[:120])\n'
                    '\n'
                    '\n'
                    'def _wait_h3(prompt_id, timeout=1800, cancel=None, on_progress=None):\n'
                    '    """cancel: threading.Event。立ったら /interrupt を打って H3Cancelled。\n'
                    '    on_progress: 経過秒を受ける callable（サーバーが ETA 表示に使う）。"""\n'
                    '    start = time.time()\n'
                    '    _last_cb = 0.0\n'
                    '    while time.time() - start < timeout:\n'
                    '        if cancel is not None and cancel.is_set():\n'
                    '            _h3_interrupt()\n'
                    '            raise H3Cancelled(f"中断: {prompt_id}")\n'
                    '        if on_progress is not None and time.time() - _last_cb >= 5:\n'
                    '            _last_cb = time.time()\n'
                    '            try:\n'
                    '                on_progress(time.time() - start)\n'
                    '            except Exception:\n'
                    '                pass\n'
                    '        try:\n',
                    '_wait_h3 cancel')

    # ---- 5. <d>…</d> を翻訳から守る ----------------------------------------------
    src = repl_once(src,
                    '    if _h3_ascii_ratio(prompt if judge is None else judge) >= 0.9:\n'
                    '        return prompt                      # 既に英語\n',
                    '    if _h3_ascii_ratio(prompt if judge is None else judge) >= 0.9:\n'
                    '        return prompt                      # 既に英語\n'
                    '    # ★ 台詞 <d>[Japanese] …</d> は原語のまま置く決まり（公式 Output Rules）。翻訳器に渡すと\n'
                    '    #   英訳されたり書き換えられたりするので、プレースホルダに退避して後で戻す。\n'
                    '    _spans = re.findall(r"<d>.*?</d>", prompt, flags=re.S)\n'
                    '    if _spans:\n'
                    '        _pt = prompt\n'
                    '        for _i, _sp in enumerate(_spans):\n'
                    '            _pt = _pt.replace(_sp, f"[[H3D{_i}]]", 1)\n'
                    '        _out = _h3_to_english(_pt, judge=judge)\n'
                    '        for _i, _sp in enumerate(_spans):\n'
                    '            _out = _out.replace(f"[[H3D{_i}]]", _sp)\n'
                    '        return _out\n',
                    '<d> 保護')

    # ---- 検証 --------------------------------------------------------------------
    tree = ast.parse(src)
    top_calls = []
    for n in tree.body:
        if isinstance(n, ast.Expr) and isinstance(n.value, ast.Call):
            top_calls.append(ast.unparse(n.value)[:60])
        if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call):
            fn = ast.unparse(n.value.func)
            if fn in ('_launch_comfy', '_wait_port'):
                raise SystemExit(f'import 時に {fn} が残っています: L{n.lineno}')
    for bad in ('_launch_comfy()', 'discord', 'threading.Thread(target=_comfy_watchdog'):
        for n in tree.body:
            if isinstance(n, (ast.Expr, ast.Assign)) and bad in ast.unparse(n):
                raise SystemExit(f'トップレベルに {bad!r} が残っています: L{n.lineno}')
    assert 'import discord' not in src
    for name in ('generate_h3_ref2v', 'generate_h3_i2v', 'generate_h3_t2v', 'generate_h3_longform',
                 'dry_run_h3', '_h3_preview_prompt', '_h3_probe_duration', '_h3_shrink_video',
                 '_h3_lora_candidates', '_h3_lora_stack_save', 'start_comfy', 'preflight',
                 'check_required_models', '_h3_postchain', '_mosaic_video', '_mosaic_qc', '_h3_concat',
                 '_h3_eta_min' if False else 'H3Cancelled', '_h3_ref_key', 'stop_comfy'):
        assert f'def {name}(' in src or f'class {name}(' in src, f'{name} が無い'
    assert '"ref_images." + k' in src

    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(src)
    print(f'書き出し: {OUT}  ({len(src.splitlines())} 行)')
    print(f'適用した変換 {len(STATS)} 件:')
    for s_ in STATS:
        print('  -', s_)
    print('トップレベルの呼び出し文（残っているもの）:')
    for c in top_calls:
        print('  ', c)
    return 0


if __name__ == '__main__':
    sys.exit(main())
