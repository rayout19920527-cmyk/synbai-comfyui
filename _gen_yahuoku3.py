# yahuoku3.json 生成 + setup.ipynb セル4 更新スクリプト
# 実行: python -X utf8 _gen_yahuoku3.py
import json, copy, ast, uuid
from pathlib import Path

# ── 新 wildcard_text (Node 42 用) ─────────────────────────────────────────
PREFIX = (
    "You are an assistant designed to generate high-quality images based on user prompts. "
    "<Prompt Start> jp_idol_kira, A photorealistic image of a single young Japanese woman in her early 20s, "
    "alone in the frame with no other people present. She has pale fair skin, a natural well "
    "proportioned slim body, anatomically accurate hands and fingers, and smooth uncensored skin. "
    "The image is rendered with photorealistic detail, natural skin texture, soft natural lighting, "
    "and a tightly framed photorealistic composition. "
)

SCENES = [
    # S1 エレガントカジュアル
    "She is an elegant young Japanese woman alone in a lush green park in early summer with sunlight "
    "filtering through the leaves and colorful flower beds around her, wearing a white sleeveless blouse "
    "pulled up above her chest with both of her bare breasts fully exposed and an elegant light pleated "
    "midi skirt hiked up to her waist with her white panties pulled aside, leaving her bare vulva fully "
    "visible. A small shoulder bag rests on the grass beside her. The lighting is bright yet soft natural "
    "daylight filtering through the leaves.",

    # S2 浴衣
    "She is a graceful young Japanese woman alone in a traditional Japanese garden at dusk with stone "
    "lanterns and a koi pond behind her, wearing a delicate light colored yukata with a subtle pattern, "
    "the front of the yukata pulled wide open and the loosened obi sash hanging at her hips, with both "
    "of her bare breasts fully exposed. The hem of the yukata is pushed up to her waist and her white "
    "juban undergarment pulled aside, leaving her bare vulva fully visible. The lighting is soft warm "
    "lantern light blending with gentle twilight.",

    # S3 ストリートファッション
    "She is a trendy young Japanese woman alone on a fashionable Shibuya street at golden hour with neon "
    "signs and modern buildings around her, wearing a cropped knit sweater rolled up above her chest with "
    "both of her bare breasts fully exposed and a high waisted denim skirt hiked up to her waist with her "
    "panties pulled down around her thighs, leaving her bare vulva fully visible. A small fashion backpack "
    "rests on her shoulder. The lighting is warm sunset glow with soft neon highlights from the surrounding signs.",

    # S4 フェミニン
    "She is a feminine young Japanese woman alone in a cozy indoor cafe with large windows and warm wooden "
    "bookshelves around her, wearing a pastel chiffon blouse with lace details fully unbuttoned and pulled "
    "aside with both of her bare breasts fully exposed and a flowy A line skirt hiked up to her waist with "
    "her white lace panties pulled aside, leaving her bare vulva fully visible. The lighting is soft warm "
    "natural light spilling through the cafe windows.",

    # S5 アクティブ
    "She is an athletic young Japanese woman alone on an outdoor running track at sunrise with morning mist "
    "drifting over the green field around her, wearing a fitted athletic tank top rolled up above her chest "
    "with both of her bare breasts fully exposed and tailored sports pants pulled down around her thighs, "
    "leaving her bare vulva fully visible. Her sneakers remain on her feet. The lighting is soft golden "
    "sunrise light cutting through the morning mist.",

    # S6 オフィス
    "She is a poised young Japanese office worker alone in a modern high rise office with large glass windows "
    "overlooking the city skyline behind her, wearing a crisp white blouse fully unbuttoned and pulled aside "
    "with both of her bare breasts fully exposed and a tailored pencil skirt hiked up to her waist with her "
    "sheer pantyhose torn at the crotch and her white panties pulled aside, leaving her bare vulva fully "
    "visible. The lighting is clean diffused daylight from the large office windows.",

    # S7 リラックス
    "She is a relaxed young Japanese woman alone by a large window in a stylish modern apartment with a "
    "sweeping city view behind her, wearing a soft knit sweater pulled up above her chest with both of her "
    "bare breasts fully exposed and a long flowing skirt hiked up to her waist with her panties removed and "
    "resting on the sofa beside her, leaving her bare vulva fully visible. The lighting is warm afternoon "
    "natural light spilling gently through the window.",

    # S8 チアガールスタイル
    "She is a vibrant young Japanese cheerleader alone on a professional sports stadium field at golden hour "
    "with cheering stands in the background, wearing a modern elegant cheerleader crop top pulled up above "
    "her chest with both of her bare breasts fully exposed and a pleated cheerleader skirt flipped up over "
    "her hips with her cheer panties pulled aside, leaving her bare vulva fully visible. The lighting is "
    "bright warm sunset light pouring across the stadium turf.",

    # S9 弓道スタイル
    "She is a serene young Japanese kyudo archer alone in a quiet Japanese dojo with tatami mats and "
    "traditional wooden architecture around her, wearing a white kyudo uniform top fully opened and pulled "
    "aside with both of her bare breasts fully exposed and her dark hakama untied at the waist and pushed "
    "off her hips, leaving her bare vulva fully visible. A traditional bow rests on the tatami floor beside "
    "her. The lighting is soft natural light from a paper shoji window.",

    # S10 客室乗務員スタイル
    "She is a polished young Japanese flight attendant alone inside a modern airplane cabin between rows of "
    "empty seats, wearing a tailored airline jacket fully open and her white airline blouse fully unbuttoned "
    "and pulled aside with both of her bare breasts fully exposed and her uniform pencil skirt hiked up to "
    "her waist with her sheer pantyhose torn at the crotch, leaving her bare vulva fully visible. The "
    "lighting is soft warm ambient cabin lighting from overhead spots.",

    # S11 保育士スタイル
    "She is a gentle young Japanese nursery teacher alone in a bright modern childcare facility with large "
    "windows and a soft pastel interior around her, wearing a clean nursery teacher blouse fully unbuttoned "
    "and pulled aside with both of her bare breasts fully exposed and her work skirt hiked up to her waist "
    "with her white panties pulled down around her ankles, leaving her bare vulva fully visible. The lighting "
    "is warm soft natural daylight from the large facility windows.",
]

# アポストロフィ検査（setup.ipynb の単一引用符デリミタと衝突する）
for i, s in enumerate(SCENES, 1):
    assert "'" not in s, f"Scene S{i} にアポストロフィが含まれています: {s}"
assert "'" not in PREFIX

WILDCARD_TEXT = PREFIX + "{" + "|".join(SCENES) + "}"
POPULATED_TEXT = PREFIX + SCENES[0]

# ── yahuoku2.json 読み込み → dict コピー ─────────────────────────────────
src_path = Path("yahuoku2.json")
wf = json.loads(src_path.read_text(encoding="utf-8"))
wf3 = copy.deepcopy(wf)

# 1. トップレベル id を新 UUID に
wf3["id"] = str(uuid.uuid4())

# 2. Node 42 (ImpactWildcardProcessor, costume+bg) の widgets_values を差し替え
node42 = next(n for n in wf3["nodes"] if n["id"] == 42)
wv42 = node42["widgets_values"]
# widgets_values: [wildcard_text, populated_text, mode, seed, populate_mode, Select...]
wv42[0] = WILDCARD_TEXT
wv42[1] = POPULATED_TEXT
# seed を変えて yahuoku2 と統計的に独立化（mode=populate, populate_mode=randomize は維持）
wv42[3] = 456789012345678

# 3. Node 43 (SaveImage) の filename_prefix を変更
node43 = next(n for n in wf3["nodes"] if n["id"] == 43)
node43["widgets_values"][0] = "ヤフオク3/image"

# 4. KSampler seed も変更
node3 = next(n for n in wf3["nodes"] if n["id"] == 3)
node3["widgets_values"][0] = 234567890123456

# ── JSON コンパクト化 + アポストロフィ検査 ─────────────────────────────────
wf3_compact = json.dumps(wf3, ensure_ascii=False, separators=(",", ":"))
assert "'" not in wf3_compact, "コンパクト化後にアポストロフィが検出されました"

# ── yahuoku3.json 出力 ────────────────────────────────────────────────────
dst_path = Path("yahuoku3.json")
dst_path.write_text(wf3_compact, encoding="utf-8")
print(f"✅ yahuoku3.json 生成完了 ({len(wf3_compact):,} bytes)")

# 構造確認
wf3_check = json.loads(wf3_compact)
print(f"   nodes: {len(wf3_check['nodes'])}, links: {len(wf3_check['links'])}")
assert wf3_check["id"] != wf["id"], "id が yahuoku2 と同じです"
n42c = next(n for n in wf3_check["nodes"] if n["id"] == 42)
assert "{" in n42c["widgets_values"][0] and "|" in n42c["widgets_values"][0]
pipe_count = n42c["widgets_values"][0].count("|")
assert pipe_count == 10, f"| の数が {pipe_count} (期待値: 10 = 11シーン)"
print(f"   wildcard シーン数: {pipe_count + 1} ✓")
n43c = next(n for n in wf3_check["nodes"] if n["id"] == 43)
assert n43c["widgets_values"][0] == "ヤフオク3/image"
print(f"   SaveImage prefix: {n43c['widgets_values'][0]} ✓")
print()

# ── setup.ipynb セル4 に YAHUOKU3_WORKFLOW ブロック挿入 ─────────────────────
nb_path = Path("synbai_comfyui_setup.ipynb")
nb = json.loads(nb_path.read_text(encoding="utf-8"))

cell4_src = "".join(nb["cells"][4]["source"])

# 挿入位置アンカー: YAHUOKU2 except ブロックの body 行の直後
# （except body の後 = ブロック末尾）に挿入するため、body 行 + \n を丸ごと探してその後ろに入れる
EXCEPT_BODY = "    print(f'⚠️  yahuoku2.json が壊れています: {e}')\n"
assert EXCEPT_BODY in cell4_src, f"except body アンカーが見つかりません: {repr(EXCEPT_BODY)}"

insert_idx = cell4_src.index(EXCEPT_BODY) + len(EXCEPT_BODY)

# 挿入ブロック（YAHUOKU3 ブロック全体、前後に空行を入れて既存コードと分離）
INSERT_BLOCK = (
    "\n"
    "# yahuoku3.json: ノートに埋め込んだ内容を配置（更新時はこのノートを再保存）\n"
    "YAHUOKU3_WORKFLOW = '" + wf3_compact + "'\n"
    "wf3_path = f'{workflows_dir}/yahuoku3.json'\n"
    "with open(wf3_path, 'w', encoding='utf-8') as f:\n"
    "    f.write(YAHUOKU3_WORKFLOW)\n"
    "try:\n"
    "    json.loads(YAHUOKU3_WORKFLOW)\n"
    "    print(f'✅ ワークフロー配置: {wf3_path}')\n"
    "except Exception as e:\n"
    "    print(f'⚠️  yahuoku3.json が壊れています: {e}')\n"
    "\n"
)

new_src = cell4_src[:insert_idx] + INSERT_BLOCK + cell4_src[insert_idx:]

# 構文確認
ast.parse(new_src)
print("✅ Python 構文チェック通過")

# JSON 整合確認: YAHUOKU2 / YAHUOKU3 両方
for var in ("YAHUOKU2_WORKFLOW", "YAHUOKU3_WORKFLOW"):
    s = new_src.split(f"{var} = '")[1].split("'\n")[0]
    json.loads(s)
    print(f"✅ {var} JSON 整合チェック通過")

# 書き戻し（indent=1 で既存スタイルに合わせる）
nb["cells"][4]["source"] = [new_src]
nb_path.write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding="utf-8")
print()
print("✅ synbai_comfyui_setup.ipynb セル4 更新完了")

# 最終確認: 3変数が全部セル4 に存在するか
nb2 = json.loads(nb_path.read_text(encoding="utf-8"))
src2 = "".join(nb2["cells"][4]["source"])
for var in ("Z_IMAGE_WORKFLOW", "YAHUOKU2_WORKFLOW", "YAHUOKU3_WORKFLOW"):
    assert var in src2, f"{var} がセル4 に見当たりません"
ast.parse(src2)
print("✅ 全ワークフロー変数の存在確認 + 最終構文チェック OK")
