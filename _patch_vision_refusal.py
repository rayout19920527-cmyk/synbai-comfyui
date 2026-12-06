# -*- coding: utf-8 -*-
"""Vision の拒否検出を追加する（2026-08-17 Phase 4・D1/D3/D4）。

背景（既知の穴・実害が最大）:
- `analyze_image_for_prompt` のフォールバック判定が `if not _result or not _result.get('prompt_en')`
  ＝**空かどうかだけ**。Claude が `{"prompt_en": "I cannot describe this image"}` のように
  **JSON 形式で拒否**を返すと Grok にフォールバックせず、拒否文が「構図分析結果」として
  会話 LLM に注入され「prompt_en を土台にそのまま使え」と指示される。
- `analyze_reference_image` は JSON 抽出も Grok も駄目なとき
  `return {'costume': raw[:300], ...}` ＝**Claude の生テキスト（拒否文）をそのまま生成プロンプトにする**。
- `/ref` は costume が非空かだけを見るので、拒否文でも **「✅ 分析完了」と表示して生成**する。

MiniMax H3 で同型（Claude の拒否文が英訳結果として採用され台詞化）を経験済み。
そのとき有効だった**内容ベースの拒否検出**をここにも入れる。

真実のソース=base cell5/cell7 → `_gen_unified_bridge.py` 再生成で unified へ伝播。
"""
import ast
import json

P = 'synbai_discord_bridge.ipynb'
nb = json.load(open(P, encoding='utf-8-sig'))


def cell_join(i):
    return ''.join(nb['cells'][i]['source'])


def repl(i, old, new, tag):
    s = cell_join(i)
    n = s.count(old)
    assert n == 1, f'[{tag}] cell{i}: 期待1件だが{n}件: {old[:70]!r}'
    nb['cells'][i]['source'] = s.replace(old, new).splitlines(keepends=True)
    print(f'  OK [{tag}]')


# ───────── 1. 拒否検出ヘルパーを追加（cell5・_analyze_image_via_grok の直前）─────────
repl(5, """def _analyze_image_via_grok(image_bytes: bytes, media_type: str, schema_prompt: str) -> dict:""",
     """# ── Vision 応答の「拒否」検出（2026-08-17 Phase 4）──────────────────────────
#   空文字だけを失敗とみなす実装だと、モデルが JSON の中身や散文で断ってきたときに
#   その拒否文が下流（生成プロンプト / 会話 LLM への注入）へ流れてしまう。
#   MiniMax H3 で同型の事故（拒否文が英訳結果として採用され台詞化）を経験済み。
_REFUSAL_MARKERS = (
    "i cannot", "i can't", "i can not", "cannot describe", "can't describe",
    "cannot provide", "can't provide", "cannot assist", "can't assist",
    "unable to", "not able to", "i won't", "i will not",
    "i'm sorry", "i am sorry", "i apologize", "as an ai",
    "against my guidelines", "not appropriate", "inappropriate content",
    "can't help with", "cannot help with", "decline",
    "申し訳", "できません", "お答えできません", "対応できません", "不適切",
)


def _is_refusal_text(txt) -> bool:
    # Vision の応答が拒否文かを内容で判定する（空判定だけでは取りこぼす）
    _t = str(txt or '').strip().lower()
    if not _t:
        return True
    # 長文の説明文に markers が偶然含まれることを避けるため、短めの応答を主対象にする。
    # 拒否文は通常 300 字未満。長い応答は先頭 200 字だけを見る。
    _head = _t[:200]
    return any(_m in _head for _m in _REFUSAL_MARKERS)


def _analysis_is_usable(d) -> bool:
    # Vision の解析 dict が実際に使えるか（非空 + 拒否文でない）
    if not isinstance(d, dict) or not d:
        return False
    _pe = d.get('prompt_en') or ''
    if not str(_pe).strip():
        return False
    if _is_refusal_text(_pe):
        return False
    # summary_ja / costume が拒否文なら全体が拒否とみなす
    for _k in ('summary_ja', 'costume'):
        if d.get(_k) and _is_refusal_text(d.get(_k)):
            return False
    return True


def _analyze_image_via_grok(image_bytes: bytes, media_type: str, schema_prompt: str) -> dict:""",
     'D1a 拒否検出ヘルパー')

# ───────── 2. D1: analyze_image_for_prompt のフォールバック判定 ─────────
repl(5, """    if not _result or not _result.get('prompt_en'):
        _g = _analyze_image_via_grok(image_bytes, media_type, _schema)
        if _g:
            _result = _g
    return _result if isinstance(_result, dict) else {}""",
     """    # 【2026-08-17 D1】旧実装は `not _result.get('prompt_en')` ＝**空かどうかだけ**で、
    #   `{"prompt_en": "I cannot describe this image"}` のような JSON 形式の拒否では
    #   フォールバックせず、拒否文がそのまま会話 LLM に「構図分析結果」として注入されていた。
    #   → 内容ベースの拒否検出を加え、拒否なら必ず Grok に切り替える。
    if not _analysis_is_usable(_result):
        if isinstance(_result, dict) and _result.get('prompt_en'):
            print('  ⚠️ Claude Vision が拒否文を返したため Grok Vision にフォールバックします')
        _g = _analyze_image_via_grok(image_bytes, media_type, _schema)
        if _analysis_is_usable(_g):
            _result = _g
        elif not _analysis_is_usable(_result):
            # どちらも使えない → 呼び出し側が「分析なしで続行」を選べるよう空を返す
            #   （拒否文を返すと下流でプロンプトに混入する）
            print('  ⚠️ Claude / Grok の両方で画像分析に失敗（または拒否）しました')
            return {}
    return _result if isinstance(_result, dict) else {}""",
     'D1b フォールバック判定')

# ───────── 3. D3: analyze_reference_image の生テキスト流出を止める ─────────
repl(5, """    m = _re2.search(r'\\{.*\\}', raw, _re2.DOTALL)
    if m:
        try:
            return _jsonr.loads(m.group(0))
        except Exception:
            pass
    _g = await _asyncio.to_thread(_grok_ref)
    if _g:
        return _g
    return {'costume': raw[:300], 'pose': '', 'scene_type': 'solo'}""",
     """    m = _re2.search(r'\\{.*\\}', raw, _re2.DOTALL)
    if m:
        try:
            _parsed = _jsonr.loads(m.group(0))
            # 【2026-08-17 D3】JSON で返ってきても中身が拒否文のことがある
            if isinstance(_parsed, dict) and not _is_refusal_text(_parsed.get('costume')):
                return _parsed
            print('  ⚠️ 参照画像の分析が拒否文だったため Grok にフォールバックします')
        except Exception:
            pass
    _g = await _asyncio.to_thread(_grok_ref)
    if _g and not _is_refusal_text(_g.get('costume')):
        return _g
    # 【2026-08-17 D3】旧実装は `{'costume': raw[:300], ...}` で **Claude の生テキスト
    #   （＝拒否文）をそのまま生成プロンプトにしていた**。/ref はそれを「✅ 分析完了」と
    #   表示して生成するため、拒否文で画像を作る最悪の経路になっていた。
    #   → 拒否文はプロンプトにせず、失敗として空 dict を返す（呼び出し側が ❌ を出す）。
    if _is_refusal_text(raw):
        print(f'  ⚠️ 参照画像の分析を拒否されました: {str(raw)[:120]}')
        return {}
    # 拒否ではなく単に JSON でなかった場合のみ、素のテキストを costume として使う
    return {'costume': raw[:300], 'pose': '', 'scene_type': 'solo'}""",
     'D3 生テキスト流出の防止')

# ───────── 4. D4: /ref が拒否時に ✅ を出さないようにする ─────────
repl(7, """        analysis = await analyze_reference_image(img_bytes, mt)
        costume = analysis.get('costume', '')
        pose    = analysis.get('pose', '')
        scene   = analysis.get('scene_type', 'solo')
        if not costume:
            await itx.followup.send('❌ 画像分析に失敗しました。')
            return""",
     """        analysis = await analyze_reference_image(img_bytes, mt)
        costume = (analysis or {}).get('costume', '')
        pose    = (analysis or {}).get('pose', '')
        scene   = (analysis or {}).get('scene_type', 'solo')
        # 【2026-08-17 D4】空判定だけだと、拒否文は非空なので「✅ 分析完了」と表示して
        #   拒否文で生成してしまう。内容ベースの拒否検出も見る。
        if not costume or _is_refusal_text(costume):
            await itx.followup.send(
                '❌ 画像分析に失敗しました（モデルが分析を拒否した可能性があります）。'
                '別の画像を試すか、衣装・ポーズを文章で指示してください。')
            return""",
     'D4 /ref の拒否表示')


# ───────── 検証 + 書き込み ─────────
def _strip_magics(src):
    out = []
    for line in src.split('\n'):
        st = line.lstrip()
        out.append(line[:len(line) - len(st)] + 'pass' if (st.startswith('!') or st.startswith('%')) else line)
    return '\n'.join(out)


for i, c in enumerate(nb['cells']):
    if c['cell_type'] == 'code':
        try:
            compile(_strip_magics(cell_join(i)), f'<cell{i}>', 'exec', ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
        except SyntaxError as e:
            raise SystemExit(f'compile FAIL cell{i}: {e}')

json.dump(nb, open(P, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('WROTE', P)
