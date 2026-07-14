# -*- coding: utf-8 -*-
"""
_patch_audit_fixes_base.py

base ノート `synbai_discord_bridge.ipynb`（真実のソース）への監査バグ修正パッチ。
既存 _patch_*.py と同流儀:
  - json ロード → アンカーベース str.replace（count assert）→ compile 検証 → 保存 → json 再検証
  - 正規表現の広域マッチは使わない（アンカー完全一致のみ）
  - 破壊的 git 操作は行わない

対象 B 番号:
  B2  [high]   /learn が Krea2 画像でクラッシュ（int('krea2')）→ variant 分岐
  B11 [medium] 30枚超サマリーフォールバック未実装
  B12 [medium] _finalize_review サマリの無音消失 + 警告行の切り詰め退避
  B14 [low]    base chat_turn の preamble 連投（リトライ hop で送らない）
  B15 [low]    mask_shape='contour' 死に設定を choices から除去
  B16 [low]    _h_img の同期 os.path.exists → to_thread
  B17 [low]    /lora strength が Z-Image で無視  → base に face_lora 引数が無いため SKIP
  B18 [low]    count_per_costume 進捗の誤分母
  B19 [low]    衛生修正（toggle edit except / sam2 cache / mark_dirty / model_key 検証）
"""
import ast
import json
import sys

NB = 'synbai_discord_bridge.ipynb'


def load_nb():
    with open(NB, encoding='utf-8') as f:
        return json.load(f)


def cell_src(nb, i):
    return ''.join(nb['cells'][i]['source'])


def set_src(nb, i, new_src):
    """行分割ルール（最終行以外は末尾に \\n、最終行は付けない）に従って source 配列に書き戻す。"""
    lines = new_src.split('\n')
    result = []
    for k, line in enumerate(lines):
        if k < len(lines) - 1:
            result.append(line + '\n')
        else:
            result.append(line)
    nb['cells'][i]['source'] = result


def repl_once(src, old, new, label):
    n = src.count(old)
    if n != 1:
        raise AssertionError(f'[{label}] repl_once: 期待 1 件だが {n} 件: {old[:70]!r}')
    return src.replace(old, new, 1)


def _strip_magics(src):
    out = []
    for ln in src.split('\n'):
        st = ln.lstrip()
        indent = ln[:len(ln) - len(st)]
        if st.startswith('!') or st.startswith('%'):
            out.append(indent + 'pass  # magic')
        else:
            out.append(ln)
    return '\n'.join(out)


def check(src, tag):
    compile(_strip_magics(src), tag, 'exec', flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)


report = {}


def main():
    nb = load_nb()

    # ================= cell4 =================
    # B17: base の _make_yahuoku_wf には face_lora 引数が無い（unified generator が付与する）
    #      ため、base に当てるアンカーが存在しない → SKIP（親が unified 側で個別対応）。
    report['B17'] = 'スキップ（base の _make_yahuoku_wf に face_lora 引数が無い＝unified 専用機能）'

    # ================= cell5 =================
    c5 = cell_src(nb, 5)

    # ---- B11: 30枚超サマリーフォールバック（_post_generation_pipeline） ----
    b11_old = (
        "    survivor_results = [dict(files=[fp], **meta) for fp, meta in survivors]\n"
        "    await _reply_results(channel, survivor_results, label)"
    )
    b11_new = (
        "    # 30 枚超はチャンネル氾濫防止のため個別投稿せずサマリー1件で返す（B11）\n"
        "    if len(survivors) > 30:\n"
        "        _dirs = {}\n"
        "        for _fp, _m in survivors:\n"
        "            _d = os.path.dirname(_fp)\n"
        "            _dirs[_d] = _dirs.get(_d, 0) + 1\n"
        "        _lines = [f'✅ {label}: {len(survivors)} 枚を生成しました（30枚超のため個別投稿は省略）。']\n"
        "        for _d, _n in _dirs.items():\n"
        "            _lines.append(f'📂 `{_d}` : {_n} 枚')\n"
        "        _lines.append('選択・モザイク・保存は各画像の保存先ディレクトリから行ってください。')\n"
        "        await channel.send(chr(10).join(_lines))\n"
        "        return f'{label} 生成完了（サマリー）: {len(survivors)} ファイル'\n"
        "    survivor_results = [dict(files=[fp], **meta) for fp, meta in survivors]\n"
        "    await _reply_results(channel, survivor_results, label)"
    )
    c5 = repl_once(c5, b11_old, b11_new, 'B11')
    report['B11'] = '適用（survivors>30 で Drive パス付きサマリー1件を送り return）'

    # ---- B12: _finalize_review サマリ（警告を先頭付近へ + 切り詰め + except print） ----
    b12_old = (
        "    lines = [f'✅ レビュー完了：合格 {total_saved} 枚を保存しました（モザイク自動適用）']\n"
        "    for v, paths in saved_by_variant.items():\n"
        "        d = os.path.dirname(paths[0]) if paths else ''\n"
        "        lines.append(f'　• {v}: {len(paths)} 枚 → `{d}`')\n"
        "    if skip_n:\n"
        "        lines.append(f'　• スキップ {skip_n} 枚（pending に保持、/select 系で後処理可）')\n"
        "    if reject_n:\n"
        "        lines.append(f'　• 不合格 {reject_n} 枚（保存せず）')\n"
        "    if fail_n:\n"
        "        lines.append(f'　• ⚠️ 保存失敗 {fail_n} 枚')\n"
        "    _pw = [w for w in penis_warnings if w.get('kind') != 'no_mosaic']\n"
        "    _nm = [w for w in penis_warnings if w.get('kind') == 'no_mosaic']\n"
        "    if _pw:\n"
        "        lines.append('⚠️ 男性器未検出（要手動確認）: ' + ', '.join(w['filename'] for w in _pw))\n"
        "    if _nm:\n"
        "        lines.append('⚠️ モザイク未適用（元画像を保存・要確認）: '\n"
        "                     + ', '.join((w['filename'] + '(' + w.get('reason', '') + ')') for w in _nm))\n"
        "    approved_paths = [_pending_images[sid]['path'] for sid in pass_ids if sid in _pending_images and 'path' in _pending_images[sid]]\n"
        "    summary = '\\n'.join(lines)\n"
        "    try:\n"
        "        if channel is not None:\n"
        "            await channel.send(summary)\n"
        "    except Exception:\n"
        "        pass"
    )
    b12_new = (
        "    lines = [f'✅ レビュー完了：合格 {total_saved} 枚を保存しました（モザイク自動適用）']\n"
        "    # 警告行は切り詰めで消えないよう内訳より前（先頭付近）に置く（B12）\n"
        "    _pw = [w for w in penis_warnings if w.get('kind') != 'no_mosaic']\n"
        "    _nm = [w for w in penis_warnings if w.get('kind') == 'no_mosaic']\n"
        "    if _pw:\n"
        "        lines.append('⚠️ 男性器未検出（要手動確認）: ' + ', '.join(w['filename'] for w in _pw))\n"
        "    if _nm:\n"
        "        lines.append('⚠️ モザイク未適用（元画像を保存・要確認）: '\n"
        "                     + ', '.join((w['filename'] + '(' + w.get('reason', '') + ')') for w in _nm))\n"
        "    for v, paths in saved_by_variant.items():\n"
        "        d = os.path.dirname(paths[0]) if paths else ''\n"
        "        lines.append(f'　• {v}: {len(paths)} 枚 → `{d}`')\n"
        "    if skip_n:\n"
        "        lines.append(f'　• スキップ {skip_n} 枚（pending に保持、/select 系で後処理可）')\n"
        "    if reject_n:\n"
        "        lines.append(f'　• 不合格 {reject_n} 枚（保存せず）')\n"
        "    if fail_n:\n"
        "        lines.append(f'　• ⚠️ 保存失敗 {fail_n} 枚')\n"
        "    approved_paths = [_pending_images[sid]['path'] for sid in pass_ids if sid in _pending_images and 'path' in _pending_images[sid]]\n"
        "    summary = '\\n'.join(lines)\n"
        "    if len(summary) > 1900:\n"
        "        summary = summary[:1900] + '…(省略)'\n"
        "    try:\n"
        "        if channel is not None:\n"
        "            await channel.send(summary)\n"
        "    except Exception as _e:\n"
        "        print(f'finalize summary送信失敗: {_e}')"
    )
    c5 = repl_once(c5, b12_old, b12_new, 'B12')
    report['B12'] = '適用（警告行を内訳より前へ移動 + 1900字切り詰め + except で print）'

    # ---- B14 / B19: chat_turn の preamble 連投 + mark_session_dirty ----
    # (1) 無条件 send を「tool_call を伴うときのみ」に変更
    b14a_old = (
        "            if visible_text:\n"
        "                await channel.send(visible_text[:1900])\n"
        "                _visible_sent = True\n"
        "\n"
        "            if not parsed_calls:\n"
    )
    b14a_new = (
        "            # visible_text（preamble）の送信は分岐ごとに制御し、リトライ hop では送らない（B14）\n"
        "            if parsed_calls and visible_text:\n"
        "                await channel.send(visible_text[:1900])\n"
        "                _visible_sent = True\n"
        "\n"
        "            if not parsed_calls:\n"
    )
    c5 = repl_once(c5, b14a_old, b14a_new, 'B14a')

    # (2) リトライ tail：非リトライ最終応答のときだけ preamble を1回送信 + mark_dirty
    b14b_old = (
        "                        _get_history(channel_id).append({'role': 'user', 'content': _nudge})\n"
        "                        continue\n"
        "                return\n"
    )
    b14b_new = (
        "                        _get_history(channel_id).append({'role': 'user', 'content': _nudge})\n"
        "                        continue\n"
        "                    # リトライしない最終応答のときだけ preamble を1回送る（連投防止・B14）\n"
        "                    if visible_text and not _visible_sent:\n"
        "                        await channel.send(visible_text[:1900])\n"
        "                        _visible_sent = True\n"
        "                _mark_session_dirty()\n"
        "                return\n"
    )
    c5 = repl_once(c5, b14b_old, b14b_new, 'B14b')
    report['B14'] = '適用（無条件 send を tool_call 時のみに / 非リトライ時だけ preamble 送信 / return 前 mark_dirty）'

    # ---- B15: mask_shape choices から 'contour' を除去 ----
    b15_old = "'mask_shape': ('sam2', 'contour', 'ellipse', 'grabcut', 'rect'),"
    b15_new = "'mask_shape': ('sam2', 'ellipse', 'grabcut', 'rect'),"
    c5 = repl_once(c5, b15_old, b15_new, 'B15')
    report['B15'] = "適用（_MOSAIC_TUNE_RANGE の mask_shape 有効値から contour を除去。分岐は到達不能で残置）"

    # ---- B18: count_per_costume 進捗の分母を count → _total ----
    b18_old = "                    progress_fn(_done, count)"
    b18_new = "                    progress_fn(_done, _total)"
    c5 = repl_once(c5, b18_old, b18_new, 'B18')
    report['B18'] = '適用（progress_fn の分母を count → _total）'

    # ---- B19: _get_sam2_predictor 失敗時にキャッシュしない ----
    b19_sam_old = (
        "        print(f'  ⚠️ SAM2 ロード失敗 ({dev}): {e}')\n"
        "        _sam2_predictor_cache[dev] = None\n"
        "        return None"
    )
    b19_sam_new = (
        "        print(f'  ⚠️ SAM2 ロード失敗 ({dev}): {e}')\n"
        "        return None  # 失敗時はキャッシュに入れず次回リトライ（B19）"
    )
    c5 = repl_once(c5, b19_sam_old, b19_sam_new, 'B19-sam2')

    # ---- B19: set_lora_strength / reset_lora / set_checkpoint に mark_session_dirty ----
    c5 = repl_once(
        c5,
        "            )\n            return f'LoRA node {nid} strength 上書き完了'",
        "            )\n            _mark_session_dirty()\n            return f'LoRA node {nid} strength 上書き完了'",
        'B19-lora_strength')
    c5 = repl_once(
        c5,
        "            await channel.send('⚙️ LoRA override をリセットしました。')\n            return 'LoRA override リセット完了'",
        "            await channel.send('⚙️ LoRA override をリセットしました。')\n            _mark_session_dirty()\n            return 'LoRA override リセット完了'",
        'B19-reset_lora')
    c5 = repl_once(
        c5,
        "            await channel.send(f'⚙️ チェックポイント → {_name}')\n            return f'チェックポイント変更: {_name}'",
        "            await channel.send(f'⚙️ チェックポイント → {_name}')\n            _mark_session_dirty()\n            return f'チェックポイント変更: {_name}'",
        'B19-set_checkpoint')

    # ---- B19: _load_session_state の model_key を _LLM_REGISTRY で検証 ----
    b19_mk_old = (
        "    for cid_str, key in state.get('model_key', {}).items():\n"
        "        try:\n"
        "            _model_key_by_channel[int(cid_str)] = key\n"
        "        except (ValueError, TypeError):\n"
        "            pass"
    )
    b19_mk_new = (
        "    for cid_str, key in state.get('model_key', {}).items():\n"
        "        try:\n"
        "            if key in _LLM_REGISTRY:\n"
        "                _model_key_by_channel[int(cid_str)] = key\n"
        "        except (ValueError, TypeError):\n"
        "            pass"
    )
    c5 = repl_once(c5, b19_mk_old, b19_mk_new, 'B19-model_key')
    report['B19'] = ('適用（toggle edit except は cell7 / sam2 失敗時キャッシュしない / '
                     'set_lora_strength・reset_lora・set_checkpoint に mark_dirty / '
                     'chat_turn 会話パスに mark_dirty（B14 で同時対応）/ model_key を _LLM_REGISTRY 検証）'
                     '。_HEAVY_TOOLS は放置')

    check(c5, '<cell5>')
    set_src(nb, 5, c5)

    # ================= cell7 =================
    c7 = cell_src(nb, 7)

    # ---- B2: cmd_learn の Krea2 クラッシュ回避 ----
    b2_old = (
        "    count = 0\n"
        "    for _sid, _v in recents[-5:]:\n"
        "        meta = _v.get('prompt_meta', {})\n"
        "        c  = meta.get('costume_used', '')\n"
        "        p  = meta.get('pose_used', '')\n"
        "        vt = int(str(meta.get('variant', '2')).replace('yahuoku', ''))\n"
        "        sc = meta.get('scene_type', 'solo')\n"
        "        if c or p:\n"
        "            add_good_example(c, p, vt, sc, note)\n"
        "            count += 1"
    )
    b2_new = (
        "    count = 0\n"
        "    for _sid, _v in recents[-5:]:\n"
        "        meta = _v.get('prompt_meta', {})\n"
        "        c  = meta.get('costume_used', '')\n"
        "        p  = meta.get('pose_used', '')\n"
        "        sc = meta.get('scene_type', 'solo')\n"
        "        _variant = str(meta.get('variant', '2'))\n"
        "        # Krea2 画像は variant='krea2' で int('krea2') が ValueError になるため分岐（B2）\n"
        "        if _variant == 'krea2':\n"
        "            if 'add_good_example_krea2' in globals():\n"
        "                add_good_example_krea2(meta.get('prompt', ''), sc)\n"
        "                count += 1\n"
        "        elif c or p:\n"
        "            vt = int(_variant.replace('yahuoku', ''))\n"
        "            add_good_example(c, p, vt, sc, note)\n"
        "            count += 1"
    )
    c7 = repl_once(c7, b2_old, b2_new, 'B2')
    report['B2'] = '適用（vt 計算を分岐内へ移動 + variant=="krea2" は add_good_example_krea2 に分岐（globals ガード付き））'

    # ---- B16: _h_img の os.path.exists を to_thread 化 ----
    b16_old = "    if not info or not os.path.exists(info['path']):"
    b16_new = "    if not info or not await asyncio.to_thread(os.path.exists, info['path']):"
    c7 = repl_once(c7, b16_old, b16_new, 'B16')
    report['B16'] = '適用（_h_img の同期 os.path.exists を asyncio.to_thread 化）'

    # ---- B19: ToggleButton.callback の edit except を print 化 ----
    b19_tog_old = (
        "            await interaction.message.edit(view=new_view)\n"
        "        except Exception:\n"
        "            pass"
    )
    b19_tog_new = (
        "            await interaction.message.edit(view=new_view)\n"
        "        except Exception as _e:\n"
        "            print(f'toggle view edit失敗: {_e}')"
    )
    c7 = repl_once(c7, b19_tog_old, b19_tog_new, 'B19-toggle')

    check(c7, '<cell7>')
    set_src(nb, 7, c7)

    # ================= 保存 =================
    with open(NB, 'w', encoding='utf-8') as f:
        json.dump(nb, f, ensure_ascii=False, indent=1)

    # ================= 再検証 =================
    nb2 = load_nb()
    for i, c in enumerate(nb2['cells']):
        if c['cell_type'] == 'code':
            check(''.join(c['source']), f'<v{i}>')

    print('=== パッチ完了。各 B の結果 ===')
    for k in ['B2', 'B11', 'B12', 'B14', 'B15', 'B16', 'B17', 'B18', 'B19']:
        print(f'  {k}: {report.get(k, "(未処理)")}')
    print('=== JSON 再読込 + 全 code セル compile OK ===')


if __name__ == '__main__':
    try:
        main()
    except Exception as e:
        print(f'❌ パッチ失敗: {e}', file=sys.stderr)
        sys.exit(1)
