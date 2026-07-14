# -*- coding: utf-8 -*-
"""身体ディテール（体型・肌・陰毛・腋毛・乳首等）指示の柔軟性改善パッチ（2026-07-06）。

背景: 「体型・肌・陰毛などの細かい指示に柔軟に応えたい」要望への対応。調査で確定した阻害要因:
  1. 陰毛/体毛の「生やす」方向の支援ゼロ（訳語例・adherence ヘルパーとも除去方向のみ）
  2. krea2_nud3（ヌード強化 LoRA）が scene_type=oral/sex でしか挿入されない＝solo ヌードで効かない
  3. システムプロンプトが衣装偏重で身体ディテール指針が2行のみ

変更（generator + ノート直接編集の両適用。regenerate は album drift のため禁止）:
  Step0: unified cell6 の album 2 行を generator へバックポート（再生成 lossless 化）
  A1: 【ユーザー指定属性の絶対維持】に身体ディテール訳語例 1 行追加
  A2: 【肌・髪の自由度】→【身体ディテールの自由度】に拡張（体毛/乳首・乳輪/肌ディテール 3 行追加）
  A3: few-shot に「陰毛濃いめ・腋毛ありヌード」例 1 件追加（'Example (もう5枚' の直前＝_KREA2_FEWSHOT 抽出に安全）
  C : nud3 のプロンプト連動ゲート（否定形除去→日英マーカー判定、krea2_nud3_auto で無効化可、herpov は oral/sex 限定のまま）
  B : _prompt_adherence_clauses 双方向化（追加系マーカーを add-first で評価、腋毛対応。base/unified cell4）

対象: _gen_unified_bridge.py / synbai_discord_bridge_unified.ipynb (cell4/5/6) / synbai_discord_bridge.ipynb (cell4)
"""
import ast
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
GEN = ROOT / "_gen_unified_bridge.py"
NB_UNIFIED = ROOT / "synbai_discord_bridge_unified.ipynb"
NB_BASE = ROOT / "synbai_discord_bridge.ipynb"


def repl_once(src: str, old: str, new: str, tag: str, where: str) -> str:
    n = src.count(old)
    assert n == 1, f"{where}: anchor '{tag}' count={n} (expected 1)"
    return src.replace(old, new, 1)


# ───────────────────────── Step 0: album バックポート（generator のみ）─────────────────────────
ALBUM_OLD = (
    "                                _lines_bs = [f'✅ {_res_bs[\"ok_count\"]}/{len(_sel)} 枚を保存しました（モザイク自動適用）']\n"
    "                                for _v, _paths in _res_bs.get('saved_by_variant', {}).items():\n"
)
ALBUM_NEW = (
    "                                _lines_bs = [f'✅ {_res_bs[\"ok_count\"]}/{len(_sel)} 枚を保存しました（モザイク自動適用）']\n"
    "                                if _res_bs.get('album'):\n"
    "                                    _lines_bs.append(f'📦 出品タイトル: {_res_bs[\"album\"]}')\n"
    "                                for _v, _paths in _res_bs.get('saved_by_variant', {}).items():\n"
)

# ───────────────────────── A1: 訳語例 1 行追加（generator + unified cell6 共通）─────────────────────────
A1_OLD = "    '・訳語例: 日焼け跡残して → \"distinct bikini tan lines on sun-tanned skin\" / ぽっちゃり → \"chubby plump figure with soft rounded belly and thick thighs\" / グラマー → \"voluptuous curvy figure with large breasts and wide hips\" / 筋肉質 → \"toned athletic muscular build\"。\\n'\n"
A1_NEW = (
    A1_OLD
    + "    '・身体ディテール訳語例: 陰毛濃いめ/剛毛 → \"thick natural dark pubic hair, full bush\" / 陰毛薄め → \"sparse neatly trimmed pubic hair\" / 腋毛 → \"natural unshaved armpit hair\" / 乳輪大きめ → \"large prominent areolae\" / 貧乳 → \"small flat breasts with small nipples\" / 垂れ乳 → \"soft sagging natural breasts\" / 妊娠線 → \"faint stretch marks on her belly\"。\\n'\n"
)

# ───────────────────────── A2: 【肌・髪の自由度】拡張（generator + unified cell6 共通）─────────────────────────
A2_OLD = (
    "    '【肌・髪の自由度】\\n'\n"
    "    '・肌質感: realistic skin texture は固定クローズ（自動付与）→ 追加記述 OK（oily sheen/tan 等）。\\n'\n"
    "    '・髪型・髪色: プロンプトで自由に指定可（black bob / brown ponytail / blonde highlights 等）。\\n'\n"
)
A2_NEW = (
    "    '【身体ディテールの自由度（肌・髪・体毛・乳首等）】\\n'\n"
    "    '・肌質感: realistic skin texture は固定クローズ（自動付与）→ 追加記述 OK（oily sheen/tan 等）。\\n'\n"
    "    '・髪型・髪色: プロンプトで自由に指定可（black bob / brown ponytail / blonde highlights 等）。\\n'\n"
    "    '・体毛（陰毛・腋毛）: 生やす方向も無くす方向も自由。ユーザーが触れたら必ず英語で prompt に含める（自主規制禁止）。\\n'\n"
    "    '・乳首・乳輪: 色・大きさ・形（puffy nipples / large dark areolae / small pink nipples 等）を指定可。\\n'\n"
    "    '・ほくろ・タトゥー・妊娠線・そばかす・日焼け跡などの肌ディテールも同様に自由に指定可。\\n'\n"
)

# ───────────────────────── A3: few-shot 1 件追加（generator + unified cell6 共通）─────────────────────────
A3_ANCHOR = "    'Example (もう5枚 — repeat previous context):\\n'\n"
A3_NEW = (
    "    'Example (「陰毛濃いめ・腋毛ありのヌードを2枚」→ 身体ディテール指定は必ず英語で prompt に入れる):\\n'\n"
    "    '陰毛濃いめ+腋毛ありのナチュラルヌード、2枚いくね！\\n'\n"
    "    '<tool_call>\\n'\n"
    "    '{\"name\": \"generate_krea2\", \"arguments\": {\"prompt\": \"A fully nude Japanese woman with thick natural dark pubic hair forming a full bush, natural unshaved armpit hair, medium soft breasts, kneeling on a bed in a small Japanese apartment room, soft morning light through curtains, photorealistic, amateur smartphone photo, realistic skin texture\", \"count\": 2, \"scene_type\": \"solo\"}}\\n'\n"
    "    '</tool_call>\\n\\n'\n"
    + A3_ANCHOR
)

# ───────────────────────── C: nud3 プロンプト連動ゲート（generator + unified cell6 共通）─────────────────────────
C_HELPER_OLD = "_krea2_lora_dir = f'{COMFY_DIR}/models/loras'\n"
C_HELPER_NEW = (
    "_krea2_lora_dir = f'{COMFY_DIR}/models/loras'\n"
    "\n"
    "# nud3（ヌード強化 LoRA）の prompt 連動ゲート（2026-07-06）: scene_type=solo でもヌード系プロンプトなら nud3 を効かせる。\n"
    "# 否定形（no nudity / fully clothed / sfw / 着衣のまま 等）を先に除去してから判定。/tune krea2_nud3_auto 0 で無効化。\n"
    "_KREA2_NUDE_NEG_RE = re.compile(\n"
    "    r'\\b(?:no|not|without|non)[-\\s]+(?:nude|nudity|naked|topless|explicit)\\b'\n"
    "    r'|\\bfully clothed\\b|\\bsfw\\b|着衣のまま|脱がない|ヌードなし|ヌード無し')\n"
    "_KREA2_NUDE_MARKER_RE = re.compile(\n"
    "    r'\\b(?:nude|naked|topless|bottomless|undress\\w*|masturbat\\w*|pussy|vulva|labia|clitoris|nipples?|areolae?|pubic|genitals?)\\b'\n"
    "    r'|bare[-\\s](?:breasts?|chest)|exposed breasts?'\n"
    "    r'|全裸|半裸|ヌード|裸エプロン|トップレス|自慰|オナニー|乳首|乳輪|陰毛|性器|パイパン')\n"
    "\n"
    "def _krea2_prompt_is_nude(prompt) -> bool:\n"
    "    \"\"\"prompt がヌード系か（nud3 LoRA の自動挿入判定）。否定形を除去してからマーカー照合する。\"\"\"\n"
    "    _p = _KREA2_NUDE_NEG_RE.sub(' ', str(prompt or '').lower())\n"
    "    return bool(_KREA2_NUDE_MARKER_RE.search(_p))\n"
)

C_GATE_OLD = (
    "    # NSFW 系 2 本（scene_type=oral/sex かつ strength>0 かつファイル存在）\n"
    "    if scene_type in ('oral', 'sex'):\n"
    "        for _nl in _KREA2_NSFW_LORAS:\n"
    "            _str = float(t.get(_nl['tune_key'], _nl['default']))\n"
    "            _path = os.path.join(_krea2_lora_dir, _nl['file'])\n"
    "            if _str > 0 and os.path.exists(_path):\n"
    "                _nid = str(_next_id)\n"
    "                wf[_nid] = {'class_type': 'LoraLoaderModelOnly', 'inputs': {\n"
    "                    'model': _model_out, 'lora_name': _nl['file'], 'strength_model': _str,\n"
    "                }}\n"
    "                _model_out = [_nid, 0]\n"
    "                _next_id += 1\n"
)
C_GATE_NEW = (
    "    # NSFW 系 2 本（herpov=oral/sex 限定 / nud3=oral/sex またはヌードプロンプト検出。strength>0 かつファイル存在、2026-07-06）\n"
    "    _nude_prompt = _krea2_prompt_is_nude(prompt) and int(t.get('krea2_nud3_auto', 1))\n"
    "    for _nl in _KREA2_NSFW_LORAS:\n"
    "        _is_nud3 = 'nud3' in _nl['file']\n"
    "        if scene_type not in ('oral', 'sex') and not (_is_nud3 and _nude_prompt):\n"
    "            continue\n"
    "        _str = float(t.get(_nl['tune_key'], _nl['default']))\n"
    "        _path = os.path.join(_krea2_lora_dir, _nl['file'])\n"
    "        if _str > 0 and os.path.exists(_path):\n"
    "            _nid = str(_next_id)\n"
    "            wf[_nid] = {'class_type': 'LoraLoaderModelOnly', 'inputs': {\n"
    "                'model': _model_out, 'lora_name': _nl['file'], 'strength_model': _str,\n"
    "            }}\n"
    "            _model_out = [_nid, 0]\n"
    "            _next_id += 1\n"
)

# ───────────────────────── tune キー登録: generator（repl 文字列形式）と unified cell5（素の dict）─────────────────────────
TUNE_GEN_OLD = "    \"    'krea2_nud3_strength': (0.0, 1.5),\\n\"\n"
TUNE_GEN_NEW = (
    "    \"    'krea2_nud3_strength': (0.0, 1.5),\\n\"\n"
    "    \"    'krea2_nud3_auto': (0, 1),\\n\"\n"
)
TUNE_NB_OLD = "    'krea2_nud3_strength': (0.0, 1.5),\n"
TUNE_NB_NEW = (
    "    'krea2_nud3_strength': (0.0, 1.5),\n"
    "    'krea2_nud3_auto': (0, 1),\n"
)

# ───────────────────────── B: _prompt_adherence_clauses 双方向化（base/unified cell4 共通）─────────────────────────
B_OLD = (
    "    if any(m in raw for m in no_pubic_markers):\n"
    "        positive.append('completely hairless pubic area, clean smooth shaved vulva, no pubic hair, no stubble')\n"
    "        negative.append('pubic hair, hairy pubic area, bush, stubble, unshaved pubic area')\n"
    "    return positive, negative\n"
)
B_NEW = (
    "    # 追加系（生やす方向）。'unshaved pubic' が除去系 'shaved pubic' に部分一致するため必ず add を先に評価する（add-first 排他）\n"
    "    add_pubic_markers = (\n"
    "        'thick pubic hair', 'full bush', 'hairy pubic', 'unshaved pubic', 'untrimmed pubic',\n"
    "        'natural pubic hair', 'dense pubic hair',\n"
    "        '陰毛あり', '陰毛有り', '陰毛濃', '陰毛を濃', '陰毛生や', '陰毛残', '剛毛', 'ボーボー',\n"
    "        'アンダーヘア濃', 'アンダーヘアあり', '茂み',\n"
    "    )\n"
    "    armpit_add_markers = (\n"
    "        'armpit hair', 'unshaved armpit', 'hairy armpit',\n"
    "        '腋毛', 'わき毛', 'ワキ毛', '脇毛',\n"
    "    )\n"
    "    armpit_no_markers = (\n"
    "        'no armpit hair', 'shaved armpit', 'smooth armpit',\n"
    "        '腋毛なし', '腋毛無し', 'わき毛なし', 'ワキ毛なし', '脇毛なし',\n"
    "    )\n"
    "    # 「腋毛なし」等の腋毛フレーズが広い除去マーカー（'毛なし' 等）に誤マッチしないよう、陰毛判定は腋毛語を除去した文字列で行う\n"
    "    raw_pubic = raw\n"
    "    for _am in armpit_add_markers + armpit_no_markers:\n"
    "        raw_pubic = raw_pubic.replace(_am, ' ')\n"
    "    if any(m in raw_pubic for m in add_pubic_markers):\n"
    "        positive.append('thick natural dark pubic hair, full untrimmed bush, realistic body hair')\n"
    "        negative.append('shaved pubic area, hairless pubic area, smooth bare vulva')\n"
    "    elif any(m in raw_pubic for m in no_pubic_markers):\n"
    "        positive.append('completely hairless pubic area, clean smooth shaved vulva, no pubic hair, no stubble')\n"
    "        negative.append('pubic hair, hairy pubic area, bush, stubble, unshaved pubic area')\n"
    "    if any(m in raw for m in armpit_add_markers) and not any(m in raw for m in armpit_no_markers):\n"
    "        positive.append('natural unshaved armpit hair')\n"
    "        negative.append('shaved smooth armpits')\n"
    "    return positive, negative\n"
)

SHARED_PAIRS = [  # generator と unified cell6 に同一適用
    (A1_OLD, A1_NEW, "A1 訳語例"),
    (A2_OLD, A2_NEW, "A2 身体ディテール自由度"),
    (A3_ANCHOR, A3_NEW, "A3 few-shot"),
    (C_HELPER_OLD, C_HELPER_NEW, "C helper regex"),
    (C_GATE_OLD, C_GATE_NEW, "C nud3 gate"),
]

# ── 1. generator ──
src = GEN.read_text(encoding="utf-8")
src = repl_once(src, ALBUM_OLD, ALBUM_NEW, "Step0 album backport", "generator")
src = repl_once(src, TUNE_GEN_OLD, TUNE_GEN_NEW, "tune krea2_nud3_auto (repl形式)", "generator")
for old, new, tag in SHARED_PAIRS:
    src = repl_once(src, old, new, tag, "generator")
ast.parse(src)  # 構文検証（実行はしない＝再生成禁止）
GEN.write_text(src, encoding="utf-8")
print("OK: _gen_unified_bridge.py (Step0 + tune + A1/A2/A3/C)")


def compile_all_cells(nb: dict, name: str) -> None:
    for i, cell in enumerate(nb["cells"]):
        if cell["cell_type"] != "code":
            continue
        body = "".join(cell["source"])
        body = "\n".join(
            ("pass  # magic" if ln.lstrip().startswith(("!", "%")) else ln)
            for ln in body.split("\n")
        )
        compile(body, f"{name}#cell{i}", "exec", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)


# ── 2. unified ノート（cell4=B / cell5=tune / cell6=A+C）──
nb = json.loads(NB_UNIFIED.read_text(encoding="utf-8"))
done = set()
for cell in nb["cells"]:
    if cell["cell_type"] != "code":
        continue
    s = "".join(cell["source"])
    if "def _prompt_adherence_clauses" in s:
        s = repl_once(s, B_OLD, B_NEW, "B adherence", "unified cell4")
        done.add("B")
    if "'krea2_nud3_strength': (0.0, 1.5)," in s and "_TUNE_RANGE" in s:
        s = repl_once(s, TUNE_NB_OLD, TUNE_NB_NEW, "tune krea2_nud3_auto", "unified cell5")
        done.add("tune")
    if "_KREA2_NSFW_LORAS" in s:
        for old, new, tag in SHARED_PAIRS:
            s = repl_once(s, old, new, tag, "unified cell6")
        done.add("A/C")
    cell["source"] = s.splitlines(keepends=True)
assert done == {"B", "tune", "A/C"}, f"unified: 適用漏れ {done}"
compile_all_cells(nb, "unified")
NB_UNIFIED.write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding="utf-8")
print("OK: synbai_discord_bridge_unified.ipynb (cell4 B + cell5 tune + cell6 A/C)")

# ── 3. base ノート（cell4=B のみ）──
nb = json.loads(NB_BASE.read_text(encoding="utf-8"))
done = set()
for cell in nb["cells"]:
    if cell["cell_type"] != "code":
        continue
    s = "".join(cell["source"])
    if "def _prompt_adherence_clauses" in s:
        s = repl_once(s, B_OLD, B_NEW, "B adherence", "base cell4")
        done.add("B")
    cell["source"] = s.splitlines(keepends=True)
assert done == {"B"}, f"base: 適用漏れ {done}"
compile_all_cells(nb, "base")
NB_BASE.write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding="utf-8")
print("OK: synbai_discord_bridge.ipynb (cell4 B)")

print("done")
