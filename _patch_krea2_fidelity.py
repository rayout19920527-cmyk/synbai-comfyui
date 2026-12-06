# -*- coding: utf-8 -*-
"""修正0/1/2/3: Grok を「純粋な忠実翻訳器」にする + 参照画像 auto-clear + 生成発火 + 写真品質可視化。

真実のソースは _gen_unified_bridge.py（KREA2_ENGINE=r'''...'''）。base ノート・_compat_block.py は触らない。
KREA2_ENGINE は raw 文字列なので backslash-free 置換で escaping 安全。value に改行を入れたいところは
既存 _idol_inject と同じく chr(10) を使い、正規表現の \b/\d/\s は cell5 側で raw 文字列（r'...'）にする
（非 raw 文字列に \b をそのまま書くと Python が 0x08 に変換して単語境界が黙って壊れる既知の罠）。

このパッチはノート再生成をしない（別担当の修正5 適用後に管理者が 1 回だけ再生成する）。
ここでは repl1（count==1 一意保証）→ ast.parse（ジェネレータ構文確認）までを担当する。

修正0-A/0-B: おまかせ判定を hoist ＋ strict 版 _omakase_pure で混入 inject（market/learn/distill/visual）を gate。
修正0-C     : 忠実翻訳ディレクティブ _fidelity_inject を system 最後尾（few-shot より後）へ付加。
修正0-E     : prompt（Grok 出力）に明示年齢があれば 21 アンカーの前置を skip（negative は年齢連動のまま維持）。
修正0-F/2   : reasoning_effort='high' を明示生成語 or forced retry のみに / forced tool_choice の穴を塞ぐ。
修正1       : 参照画像 _recent_image_by_channel を「生成1回で自動解除」＋可視化。
修正3       : 写真品質（idol/photoreal 仕上げ句）を _KREA2_LAST_FINISH_STATUS / 結果 dict / スポイラーに可視化。
"""
import ast
import io

P = '_gen_unified_bridge.py'
s = io.open(P, encoding='utf-8').read()

_nl = chr(10)


def repl1(text, old, new):
    n = text.count(old)
    assert n == 1, f'置換対象が {n} 件（1 件であるべき）: {old[:80]!r}'
    return text.replace(old, new, 1)


# ── 修正0-A / 0-B: おまかせ判定 hoist ＋ 混入 inject を _omakase_pure で gate（:3518-3523）──
R1_OLD = _nl.join([
    "        _distill_inject = _format_distilled_for_injection_krea2()",
    "        _learn_inject = ''",
    "        if _good_examples_krea2:",
    r"            _learn_inject = '\n\n【Krea2 成功例】\n' + json.dumps(_good_examples_krea2[-5:], ensure_ascii=False) + '\n'",
    "        _visual_distill_inject = _format_visual_distilled_for_injection()",
    "        _market_inject = _format_market_for_injection()",
])
R1_NEW = _nl.join([
    "        # ── 修正0-A（2026-08-19）: おまかせ判定を inject 組み立てより前に hoist ──",
    "        #   _omakase_pure は strict 版（曖昧語 種類/セット/なんか を除く）＝「黒ワンピ5枚セット」を忠実側に倒す。",
    "        #   広い _omakase も前方で 1 回算出（下方 _scene_inject 側は同値を再代入＝挙動不変）。",
    "        _omakase = bool(re.search(r'(おまかせ|お任せ|いろいろ|色々|色んな|いろんな|バリエ|バラエ|種類|セット|なんか|なんでも|適当|ランダム|見繕|みつくろ)', user_text or ''))",
    "        _omakase_pure = bool(re.search(r'(おまかせ|お任せ|いろいろ|色々|色んな|いろんな|バリエ|バラエ|なんでも|適当|ランダム|見繕|みつくろ)', user_text or ''))",
    "        # ── 修正0-B（2026-08-19）: 混入 inject（market/learn/distill/visual）は明示指示ターンでは Grok に渡さない ──",
    "        #   おまかせ時のみ従来どおり全注入。明示ターンでは「最優先で衣装に反映」等の誘導語を渡さず忠実翻訳に倒す。",
    "        _distill_inject = _format_distilled_for_injection_krea2() if _omakase_pure else ''",
    "        _learn_inject = ''",
    "        if _omakase_pure and _good_examples_krea2:",
    r"            _learn_inject = '\n\n【Krea2 成功例】\n' + json.dumps(_good_examples_krea2[-5:], ensure_ascii=False) + '\n'",
    "        _visual_distill_inject = _format_visual_distilled_for_injection() if _omakase_pure else ''",
    "        _market_inject = _format_market_for_injection() if _omakase_pure else ''",
])
s = repl1(s, R1_OLD, R1_NEW)

# ── 修正0-C: 忠実翻訳ディレクティブ _fidelity_inject を定義（_full_system 構築の直前）──
R2_OLD = "        _full_system = (_CHAT_SYSTEM_KREA2"
R2_NEW = _nl.join([
    "        # ── 修正0-C（2026-08-19）: 忠実翻訳ディレクティブ（few-shot より後＝system 最後尾で付加。ここでは定義のみ）──",
    "        _fidelity_inject = (chr(10) + chr(10) + '【翻訳の忠実性（最優先・最後尾＝これが全てに優先）】' + chr(10)",
    "            + '・ユーザーが具体的に指定した要素（衣装・色・シーン・行為・体型・年齢・背景・小物・カメラアングル）は、追加・置換・省略・多様化・売れ筋/トレンド変換を一切せず、その内容だけを Krea2 向けの自然な英語プロンプトへ忠実に翻訳する。ユーザーが言っていない衣装・小物・売れ筋・流行を足さない。' + chr(10)",
    "            + '・明示指示ターンでは prompt_pool で勝手に多様化しない（単一 prompt × count で忠実に生成する）。' + chr(10)",
    "            + '・few-shot の多様化例（「色々」「おまかせ」「同棲の朝」等の prompt_pool フル多様化）は、ユーザーがおまかせ／曖昧のときだけ真似る。明示指示では真似ない。' + chr(10)",
    "            + '・おまかせ・曖昧・枚数だけの依頼のときだけ、売れ筋ガイドやシチュ・ストックで多彩化してよい。' + chr(10)",
    "            + '・Krea2 は自然文なので instruction prefix を付けない。ネガ・年齢・顔立ち・写真品質は system 側で自動付与されるので本文に重複して書かない。' + chr(10))",
    "        _full_system = (_CHAT_SYSTEM_KREA2",
])
s = repl1(s, R2_OLD, R2_NEW)

# ── 修正0-C: api_msgs の system 最後尾に _fidelity_inject を付加（_idol_inject の直後）──
R3_OLD = "                         + (_idol_inject if _idol_inject else '')}]"
R3_NEW = _nl.join([
    "                         + (_idol_inject if _idol_inject else '')",
    "                         + (_fidelity_inject if _fidelity_inject else '')}]",
])
s = repl1(s, R3_OLD, R3_NEW)

# ── 修正0-E: prompt に明示年齢があれば 21 アンカーの前置を skip（negative は年齢連動のまま維持）──
R4_OLD = _nl.join([
    "    if _youth_on:",
    "        _anchor, _negative = _krea2_age_anchor((tuning or {}).get('krea2_age', 21))",
    "        prompt = _anchor + prompt",
    "    else:",
])
R4_NEW = _nl.join([
    "    if _youth_on:",
    "        _anchor, _negative = _krea2_age_anchor((tuning or {}).get('krea2_age', 21))",
    "        # 【修正0-E 2026-08-19】prompt（Grok 出力）に明示年齢があれば 21 アンカーを前置しない（明示年齢を尊重・negative は年齢連動のまま維持）。",
    r"        if not re.search(r'\b(1[89]|[2-4]\d)[\s-]*(?:year|years|yo)\b', prompt, re.I):",
    "            prompt = _anchor + prompt",
    "    else:",
])
s = repl1(s, R4_OLD, R4_NEW)

# ── 修正0-F / 2: reasoning_effort='high' は明示生成語 or forced retry のときだけ（広域 _explicit_gen をやめる）──
R5_OLD = "            if _k_k2 == 'grok' and _explicit_gen:"
R5_NEW = "            if _k_k2 == 'grok' and (_gen_strong or _force_gen_tool):"
s = repl1(s, R5_OLD, R5_NEW)

# ── 修正2: forced tool_choice のとき generate_krea2 を必ず tools に載せる（tool-not-in-list の 400 予防）──
R6_OLD = "                _tools_k2 = _NL_TOOLS_KREA2 if (_explicit_gen or not globals().get('ENABLE_TOOL_GATING', True)) else ["
R6_NEW = "                _tools_k2 = _NL_TOOLS_KREA2 if (_explicit_gen or _force_gen_tool or not globals().get('ENABLE_TOOL_GATING', True)) else ["
s = repl1(s, R6_OLD, R6_NEW)

# ── 修正2: forced tool_choice の穴を塞ぐ（bot コミット時も強制できるよう and _explicit_gen を除去）──
R7_OLD = "                _create_kw_k2['tool_choice'] = ({'type': 'function', 'function': {'name': 'generate_krea2'}} if (_force_gen_tool and _explicit_gen) else 'auto')"
R7_NEW = "                _create_kw_k2['tool_choice'] = ({'type': 'function', 'function': {'name': 'generate_krea2'}} if _force_gen_tool else 'auto')"
s = repl1(s, R7_OLD, R7_NEW)

# ── 修正1: 参照画像を「生成1回で自動解除」＋可視化（hop ループ後・実際に生成したターンのみ）──
R8_OLD = _nl.join([
    "        _cancel_think_k2()   # D-4: ターン終了時に必ず止める（遅延送信の残骸を残さない）",
    "        if globals().get('_mark_session_dirty'):",
    "            _mark_session_dirty()",
])
R8_NEW = _nl.join([
    "        _cancel_think_k2()   # D-4: ターン終了時に必ず止める（遅延送信の残骸を残さない）",
    "        # ── 修正1（2026-08-19）: 参照画像は「生成1回で自動解除」──",
    "        #   _recent_image_by_channel にクリア手段が無く、一度貼った画像の構図がテキストのみターンでも",
    "        #   毎ターン注入され「全生成が同じ構図（四つん這い＋俯瞰）」になっていた。実際に生成した",
    "        #   ターン（_gen_calls>=1）だけキャッシュを落とし、次のテキストのみターンからは通常構図へ戻す。",
    "        #   貼っただけ/生成しなかったターンでは残す（次の「作って」で消費）。",
    "        if _gen_calls >= 1:",
    "            try:",
    "                _ribc = globals().get('_recent_image_by_channel')",
    "                if isinstance(_ribc, dict):",
    "                    _ribc.pop(channel_id, None)",
    "            except Exception:",
    "                pass",
    "            if _img_desc_inj:",
    "                try:",
    "                    await channel.send('🖼️ 参照画像を構図に反映しました（この生成で解除・次からは通常構図に戻ります）')",
    "                except Exception:",
    "                    pass",
    "        if globals().get('_mark_session_dirty'):",
    "            _mark_session_dirty()",
])
s = repl1(s, R8_OLD, R8_NEW)

# ── 修正3: 写真品質（idol/photoreal 仕上げ句）の適用状態を記録（プロンプトは変えない・表示専用）──
R9_OLD = _nl.join([
    "    if _photoreal_on and not any(_mk in _finish_lo for _mk in _finish_markers):",
    "        prompt = prompt.rstrip('. ') + '. ' + _finish_clause",
])
R9_NEW = _nl.join([
    "    if _photoreal_on and not any(_mk in _finish_lo for _mk in _finish_markers):",
    "        prompt = prompt.rstrip('. ') + '. ' + _finish_clause",
    "    # 【修正3 2026-08-19】写真品質（idol/photoreal 仕上げ句）の適用状態を可視化用に記録（プロンプトは変えない）。",
    "    globals()['_KREA2_LAST_FINISH_STATUS'] = {",
    "        'idol': bool(_idol_on), 'photoreal': bool(_photoreal_on),",
    "        'finish_applied': bool(_photoreal_on and not any(_mk in _finish_lo for _mk in _finish_markers)),",
    "    }",
])
s = repl1(s, R9_OLD, R9_NEW)

# ── 修正3: 結果 dict に finish_status を載せる ──
R10_OLD = _nl.join([
    "        'materialize_fail': (dict(globals().get('_KREA2_LAST_MATERIALIZE_FAIL'))",
    "                             if globals().get('_KREA2_LAST_MATERIALIZE_FAIL') else None),",
    "    }",
])
R10_NEW = _nl.join([
    "        'materialize_fail': (dict(globals().get('_KREA2_LAST_MATERIALIZE_FAIL'))",
    "                             if globals().get('_KREA2_LAST_MATERIALIZE_FAIL') else None),",
    "        # 【修正3 2026-08-19】写真品質（idol/photoreal 仕上げ句）の適用可視化",
    "        'finish_status': (dict(globals().get('_KREA2_LAST_FINISH_STATUS'))",
    "                          if globals().get('_KREA2_LAST_FINISH_STATUS') else None),",
    "    }",
])
s = repl1(s, R10_OLD, R10_NEW)

# ── 修正3: スポイラー（krea2_show_prompt）に写真品質 1 行を追加（生成前・tuning ベース）──
R11_OLD = "                                await channel.send('||' + _pv.replace('||', '│')[:1880] + '||')"
R11_NEW = _nl.join([
    "                                # 【修正3 2026-08-19】写真品質（仕上げ句）の適用状態を 1 行可視化（tuning ベース＝生成前に表示）。",
    "                                try:",
    "                                    _eff_fin = _get_effective_tuning(channel_id)",
    "                                    _idol_fin = int(float(_eff_fin.get('krea2_idol', 1)))",
    "                                    _pr_fin = int(float(_eff_fin.get('krea2_photoreal', 1)))",
    r"                                    _pv += ('\n✅ 写真品質: 仕上げ句 ' + ('ON' if _pr_fin else 'OFF')",
    "                                            + '（' + ('アイドル' if _idol_fin else 'フォトリアル') + ', krea2_idol=' + str(_idol_fin) + ' / krea2_photoreal=' + str(_pr_fin) + '）')",
    "                                except Exception:",
    "                                    pass",
    "                                await channel.send('||' + _pv.replace('||', '│')[:1880] + '||')",
])
s = repl1(s, R11_OLD, R11_NEW)

ast.parse(s)  # ジェネレータ自体の構文確認
io.open(P, 'w', encoding='utf-8').write(s)
print('OK: _gen_unified_bridge.py に 修正0/1/2/3 を適用（repl1×11 すべて count==1, ast.parse 通過）')
