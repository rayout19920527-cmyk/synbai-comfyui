#!/usr/bin/env python3
"""衣装リアリティ強化パッチ v2

v1 の _JAPANESE_STYLE_CLAUSE（positive prompt）は効果不足。
根本原因: few-shot 例文がコスプレ風衣装を教えており、LLM がそれを模倣する。

修正:
C1. 5-count few-shot costume_pool を日本リアル衣装に全差替
C2. 30-count few-shot costume_pool（15件）を日本リアル衣装に全差替
C3. _CHAT_SYSTEM インライン衣装例を差替
C4. _CHAT_SYSTEM 【衣装のリアリティ指針】をカテゴリ別 before/after で強化
C5. _CHAT_SYSTEM 【売れ筋衣装】にリアル素材の補足追加
C6. _NL_TOOLS costume_pool description を素材必須に強化
C7. _JAPANESE_STYLE_CLAUSE を具体化（cell 4）
"""
import json, ast, sys

NB_PATH = 'synbai_discord_bridge.ipynb'

with open(NB_PATH, encoding='utf-8') as f:
    nb = json.load(f)

# ════════════════════════════════════════════════════════════════
# Cell 5: 会話エンジン（few-shot / _CHAT_SYSTEM / _NL_TOOLS）
# ════════════════════════════════════════════════════════════════
src5 = ''.join(nb['cells'][5]['source'])
orig5 = src5

# ── C1. 5-count few-shot costume_pool 全差替 ────────────────────
OLD_5COUNT = (
    '"costume_pool": [\'\n'
    '        \'"She wears a deep blue yukata with a red obi, on a wooden veranda at dusk lit by warm paper-lantern light.", \'\n'
    '        \'"She wears a white nurse uniform with a short skirt and a stethoscope, in a dim hospital corridor lit by pale fluorescent light at night.", \'\n'
    '        \'"She wears a fitted black office suit and a white blouse, in a Tokyo office at night with city lights glowing through the window.", \'\n'
    '        \'"She wears a school gym uniform with navy bloomers and a name tag, in a gymnasium with afternoon sunlight through the high windows.", \'\n'
    '        \'"She wears a red and white cheerleader outfit with pom-poms, on a high school basketball court under bright stadium lights."\'\n'
    "        '], '"
)

NEW_5COUNT = (
    '"costume_pool": [\'\n'
    '        \'"She wears a deep indigo cotton yukata with a crimson silk obi tied in a taiko knot, standing on a wooden engawa veranda at dusk with warm paper-lantern light and a moss garden behind her.", \'\n'
    '        \'"She wears a white polyester nurse scrub top with a V-neck and a chest pocket holding a pen, paired with matching straight-cut white trousers and white rubber-soled shoes, in a modern Japanese hospital corridor with kanji signs on the walls.", \'\n'
    '        \'"She wears a tailored charcoal-grey wool blazer over a cream silk blouse tucked into a knee-length navy pencil skirt, in a Marunouchi high-rise office with floor-to-ceiling windows overlooking Tokyo station at dusk.", \'\n'
    '        \'"She wears an oversized cream cable-knit sweater slipping off one shoulder over a white cotton camisole and high-waisted light-blue denim shorts, sitting in a sunny Japanese apartment with tatami flooring and shoji screens.", \'\n'
    '        \'"She wears a fitted navy cotton polo shirt tucked into a khaki linen A-line skirt with a thin brown leather belt, sitting in a bright Shimokitazawa cafe with wooden furniture and potted monstera plants by the window."\'\n'
    "        '], '"
)

assert OLD_5COUNT in src5, "C1: OLD_5COUNT not found"
assert src5.count(OLD_5COUNT) == 1, f"C1: {src5.count(OLD_5COUNT)} matches"
src5 = src5.replace(OLD_5COUNT, NEW_5COUNT)
print("✅ C1: 5-count few-shot costume_pool 差替")

# ── C2. 30-count few-shot costume_pool（15件）全差替 ────────────
OLD_30COUNT = (
    '"costume_pool": [\'\n'
    '        \'"She wears a deep blue yukata with a red obi, on a wooden veranda at dusk with warm lantern light.", \'\n'
    '        \'"She wears a white nurse uniform with a short skirt, in a dim hospital corridor at night.", \'\n'
    '        \'"She wears a fitted black office suit, in a modern Tokyo office with floor-to-ceiling windows.", \'\n'
    '        \'"She wears a school gym uniform with navy bloomers, in a gymnasium with afternoon sunlight.", \'\n'
    '        \'"She wears a red and white cheerleader outfit with pom-poms, on a basketball court under stadium lights.", \'\n'
    '        \'"She wears a kimono with sakura print, in a traditional Japanese garden with stone lanterns.", \'\n'
    '        \'"She wears a bartender outfit with vest and bowtie, behind a polished wooden bar with warm pendant lights.", \'\n'
    '        \'"She wears a flight attendant uniform with navy skirt and red scarf, in an airport boarding area.", \'\n'
    '        \'"She wears a maid cafe outfit with white apron and frilled cap, in a pastel pink cafe interior.", \'\n'
    '        \'"She wears a high school sailor uniform with red ribbon, in a sunny classroom with wooden desks.", \'\n'
    '        \'"She wears a yoga outfit with sports bra and leggings, in a wooden studio with bamboo plants.", \'\n'
    '        \'"She wears a kunoichi ninja outfit with mesh underlayer, on a rooftop at moonlit night.", \'\n'
    '        \'"She wears a swimsuit with hibiscus print, on a tropical beach with palm trees and turquoise water.", \'\n'
    '        \'"She wears a winter coat with scarf and beanie, on a snowy Tokyo street with neon signs.", \'\n'
    '        \'"She wears a wedding dress with lace details, in a stained-glass chapel with afternoon sunbeams."\'\n'
    "        '], '"
)

NEW_30COUNT = (
    '"costume_pool": [\'\n'
    '        \'"She wears a deep indigo cotton yukata with a crimson silk obi, on a wooden engawa veranda at dusk with warm paper-lantern light and a Japanese garden.", \'\n'
    '        \'"She wears a white polyester nurse scrub top with a V-neck and chest pocket, paired with straight-cut white trousers, in a modern Japanese hospital hallway with kanji wall signs.", \'\n'
    '        \'"She wears a tailored charcoal wool blazer over a cream silk blouse and a knee-length pencil skirt, in a Marunouchi office overlooking Tokyo station at dusk.", \'\n'
    '        \'"She wears a pastel-pink cotton T-shirt with a small embroidered logo and high-waisted dark-blue skinny jeans, walking along a tree-lined Omotesando sidewalk in soft afternoon light.", \'\n'
    '        \'"She wears a white linen apron over a navy cotton long-sleeve shirt with rolled-up cuffs, standing behind a polished wooden counter of a small Japanese kissaten coffee shop.", \'\n'
    '        \'"She wears a formal furisode silk kimono with hand-painted peony motifs and a gold brocade obi, in a tatami room with a tokonoma alcove and ikebana arrangement.", \'\n'
    '        \'"She wears a fitted black polyester vest over a white cotton dress shirt with a slim black necktie, behind the counter of a warm-lit Tokyo izakaya with wooden shelves of sake bottles.", \'\n'
    '        \'"She wears a navy polyester blazer with gold airline buttons over a white silk scarf and a knee-length navy skirt, standing in a Japanese airport gate area with departure boards.", \'\n'
    '        \'"She wears a pale-blue cotton striped ryokan yukata loosely tied with a thin navy obi, sitting on a tatami floor beside a low lacquered table with green tea.", \'\n'
    '        \'"She wears a navy wool sailor-collar school uniform with a red silk ribbon tie and a pleated skirt, in a Japanese classroom with wooden desks and afternoon light through the windows.", \'\n'
    '        \'"She wears a grey cotton sports bra and black lycra leggings with mesh ventilation panels, stretching in a bright Japanese fitness studio with mirrored walls and bamboo flooring.", \'\n'
    '        \'"She wears a white cotton kyudo-gi top tucked into a long black hakama, standing in a traditional Japanese archery dojo with a wooden floor and target lane.", \'\n'
    '        \'"She wears a navy one-piece swimsuit with a simple white side stripe, sitting at the edge of a Japanese public pool with blue lane dividers and tiled poolside.", \'\n'
    '        \'"She wears a camel-coloured wool duffle coat with toggle buttons over a cream turtleneck sweater, on a snowy Tokyo residential street with utility poles and vending machines.", \'\n'
    '        \'"She wears a white silk shiromuku bridal kimono with a wataboshi headpiece, in a Shinto shrine ceremony hall with vermillion pillars and shimenawa sacred rope."\'\n'
    "        '], '"
)

assert OLD_30COUNT in src5, "C2: OLD_30COUNT not found"
assert src5.count(OLD_30COUNT) == 1, f"C2: {src5.count(OLD_30COUNT)} matches"
src5 = src5.replace(OLD_30COUNT, NEW_30COUNT)
print("✅ C2: 30-count few-shot costume_pool 差替（15件）")

# ── C3. _CHAT_SYSTEM インライン衣装例 差替 ─────────────────────
OLD_INLINE = (
    "'   - 例: \"She wears a white nurse uniform with a short skirt and a stethoscope, '\n"
    "    'standing in a sunlit hospital corridor with pale blue walls.\"\\n'"
)
NEW_INLINE = (
    "'   - 例: \"She wears a white polyester nurse scrub top with a V-neck and chest pocket, '\n"
    "    'paired with straight-cut trousers, in a Japanese hospital corridor with kanji wall signs and fluorescent panels.\"\\n'"
)
assert OLD_INLINE in src5, "C3: OLD_INLINE not found"
assert src5.count(OLD_INLINE) == 1, f"C3: {src5.count(OLD_INLINE)} matches"
src5 = src5.replace(OLD_INLINE, NEW_INLINE)
print("✅ C3: _CHAT_SYSTEM インライン衣装例 差替")

# ── C4. _CHAT_SYSTEM【衣装のリアリティ指針】をカテゴリ別に強化 ──
OLD_COSTUME_GUIDE = (
    "    '【衣装のリアリティ指針（重要）】\\n'\n"
    "    'costume_pool の衣装は「日本で実際に着る衣服」のリアルな描写を心がけること。\\n'\n"
    "    '  NG: コスプレ衣装（ビニール素材・過度な装飾・非現実な配色・アニメ風）\\n'\n"
    "    '  OK: 実在する日本の衣服の素材感と正確な着方\\n'\n"
    "    '  → fabric texture（cotton, silk, polyester, lace 等）と fit（loose, snug, tailored）を必ず書く。\\n'\n"
    "    '  → 「white nurse uniform」ではなく「white cotton nurse uniform with realistic wrinkles, '\n"
    "    'slightly loose fit, name badge pinned to chest pocket」のように具体的に。\\n'\n"
    "    '  → 背景も同様: 素材・照明・日本的特徴を具体的に書く。\\n'\n"
    "    '\\n'"
)

NEW_COSTUME_GUIDE = (
    "    '【衣装のリアリティ指針（最重要・必読）】\\n'\n"
    "    'costume_pool の衣装は「日本人が日常で実際に着る衣服」の写実描写が必須。\\n'\n"
    "    '必ず fabric（素材名）+ fit（シルエット）+ 日本の具体的な場所名 を書くこと。\\n'\n"
    "    '\\n'\n"
    "    '■ カテゴリ別 NG→OK 変換（必ずこのレベルで書く）:\\n'\n"
    "    '  ナース:\\n'\n"
    "    '    NG: white nurse uniform with a short skirt\\n'\n"
    "    '    OK: white polyester nurse scrub top with V-neck and chest pocket, paired with straight-cut white trousers\\n'\n"
    "    '  OL/オフィス:\\n'\n"
    "    '    NG: fitted black office suit\\n'\n"
    "    '    OK: tailored charcoal wool blazer over a cream silk blouse tucked into a knee-length pencil skirt\\n'\n"
    "    '  セーラー服:\\n'\n"
    "    '    NG: high school sailor uniform with red ribbon\\n'\n"
    "    '    OK: navy wool sailor-collar school uniform with a red silk ribbon tie and a pleated skirt\\n'\n"
    "    '  カジュアル:\\n'\n"
    "    '    NG: casual outfit\\n'\n"
    "    '    OK: oversized cream cable-knit sweater over a white cotton camisole and high-waisted denim shorts\\n'\n"
    "    '  浴衣:\\n'\n"
    "    '    NG: blue yukata\\n'\n"
    "    '    OK: deep indigo cotton yukata with a crimson silk obi tied in a taiko knot\\n'\n"
    "    '  水着:\\n'\n"
    "    '    NG: swimsuit with hibiscus print\\n'\n"
    "    '    OK: navy one-piece swimsuit with a simple white side stripe, at a Japanese public pool with lane dividers\\n'\n"
    "    '\\n'\n"
    "    '■ 背景も日本の実在地名・店名・建築を具体的に:\\n'\n"
    "    '  NG: in a hospital corridor / in an office / in a cafe\\n'\n"
    "    '  OK: in a Japanese hospital hallway with kanji signs / in a Marunouchi office / in a Shimokitazawa cafe\\n'\n"
    "    '\\n'\n"
    "    '■ 絶対禁止（コスプレ臭のもと）:\\n'\n"
    "    '  cheerleader outfit, maid cafe outfit, kunoichi/ninja outfit, bunny girl,\\n'\n"
    "    '  pom-poms, frilled cap, mesh underlayer, fantasy armor, anime-style accessories。\\n'\n"
    "    '  代替: チアガール→体操部レオタード、メイド→旅館の仲居、忍者→弓道着。\\n'\n"
    "    '\\n'"
)

assert OLD_COSTUME_GUIDE in src5, "C4: OLD_COSTUME_GUIDE not found"
assert src5.count(OLD_COSTUME_GUIDE) == 1, f"C4: {src5.count(OLD_COSTUME_GUIDE)} matches"
src5 = src5.replace(OLD_COSTUME_GUIDE, NEW_COSTUME_GUIDE)
print("✅ C4: 【衣装のリアリティ指針】カテゴリ別 before/after 強化")

# ── C5. 売れ筋衣装にリアル素材注記追加 ────────────────────────
OLD_UREKOS = (
    "    '■ 売れ筋衣装（季節連動: 夏=水着系 / 冬=コスプレ系）:\\n'\n"
    "    '  ビキニ/競泳水着, バニーガール, ランジェリー/下着, ブルマ+体操服, レオタード,\\n'\n"
    "    '  チアガール, 風呂上がり(バスタオル), 寝巻き/ネグリジェ, ナース, CA, OL/オフィス,\\n'\n"
    "    '  巫女, メイド, 女教師, ウェディングドレス, セーラー風アイドル衣装。\\n'\n"
)
NEW_UREKOS = (
    "    '■ 売れ筋衣装（季節連動: 夏=水着系 / 冬=ニット・コート系）:\\n'\n"
    "    '  ビキニ/競泳水着, ランジェリー/下着, 体操服+ブルマ, レオタード,\\n'\n"
    "    '  風呂上がり(バスタオル), 寝巻き/ネグリジェ, ナース(スクラブ), CA(制服),\\n'\n"
    "    '  OL/オフィス(ブラウス+スカート), 巫女, 旅館の仲居(和服), 女教師,\\n'\n"
    "    '  白無垢/ウェディング, セーラー服, 浴衣, カフェ店員, 弓道着。\\n'\n"
    "    '  ※ 全て【衣装のリアリティ指針】に従い素材+フィット感を具体的に英語で書くこと。\\n'\n"
)
assert OLD_UREKOS in src5, "C5: OLD_UREKOS not found"
assert src5.count(OLD_UREKOS) == 1, f"C5: {src5.count(OLD_UREKOS)} matches"
src5 = src5.replace(OLD_UREKOS, NEW_UREKOS)
print("✅ C5: 売れ筋衣装にリアル素材注記追加")

# ── C6. _NL_TOOLS costume_pool description 強化 ─────────────────
OLD_NL_DESC = (
    "'description': (\n"
    "                            '衣装+背景の英語自然文リスト。各要素は 1〜3 文で素材・色・形・場所・光などを具体的に。'"
)
NEW_NL_DESC = (
    "'description': (\n"
    "                            '衣装+背景の英語自然文リスト。各要素は必ず fabric（cotton/silk/polyester/wool/linen 等）と fit（tailored/loose/oversized 等）を含め、日本の具体的な場所名（Marunouchi/Shimokitazawa 等）で背景を書く。'"
)
assert OLD_NL_DESC in src5, "C6: OLD_NL_DESC not found"
assert src5.count(OLD_NL_DESC) == 1, f"C6: {src5.count(OLD_NL_DESC)} matches"
src5 = src5.replace(OLD_NL_DESC, NEW_NL_DESC)
print("✅ C6: _NL_TOOLS costume_pool description 強化")

# 書き戻し cell 5
nb['cells'][5]['source'] = src5.split('\n')
nb['cells'][5]['source'] = [line + '\n' for line in nb['cells'][5]['source']]
if nb['cells'][5]['source']:
    nb['cells'][5]['source'][-1] = nb['cells'][5]['source'][-1].rstrip('\n')

# AST 検証 cell 5
ast.parse(src5)
print("✅ Cell 5 AST OK")

# ════════════════════════════════════════════════════════════════
# Cell 4: _JAPANESE_STYLE_CLAUSE 具体化
# ════════════════════════════════════════════════════════════════
src4 = ''.join(nb['cells'][4]['source'])
orig4 = src4

OLD_JSC = (
    "_JAPANESE_STYLE_CLAUSE = ('realistic Japanese-style clothing with authentic fabric textures '\n"
    "                          'and natural fit, in a genuine Japanese interior or location, '\n"
    "                          'not cosplay, not costume-like, not anime-inspired.')\n"
)
NEW_JSC = (
    "_JAPANESE_STYLE_CLAUSE = ('realistic everyday Japanese clothing with visible fabric texture '\n"
    "                          'such as cotton weave or wool knit, natural wrinkles and fit, '\n"
    "                          'in a genuine Japanese interior or street location, '\n"
    "                          'not cosplay, not costume-like, not shiny synthetic fabric, not anime-inspired.')\n"
)
assert OLD_JSC in src4, "C7: OLD_JSC not found"
assert src4.count(OLD_JSC) == 1, f"C7: {src4.count(OLD_JSC)} matches"
src4 = src4.replace(OLD_JSC, NEW_JSC)
print("✅ C7: _JAPANESE_STYLE_CLAUSE 具体化")

# 書き戻し cell 4
nb['cells'][4]['source'] = src4.split('\n')
nb['cells'][4]['source'] = [line + '\n' for line in nb['cells'][4]['source']]
if nb['cells'][4]['source']:
    nb['cells'][4]['source'][-1] = nb['cells'][4]['source'][-1].rstrip('\n')

# AST 検証 cell 4
ast.parse(src4)
print("✅ Cell 4 AST OK")

# ════════════════════════════════════════════════════════════════
# 書き出し + 全体検証
# ════════════════════════════════════════════════════════════════
with open(NB_PATH, 'w', encoding='utf-8') as f:
    json.dump(nb, f, ensure_ascii=False, indent=1)

nb2 = json.load(open(NB_PATH, encoding='utf-8'))
for i in [4, 5]:
    ast.parse(''.join(nb2['cells'][i]['source']))
print("✅ 全体 JSON + AST 検証 OK")

c4_delta = len(src4.splitlines()) - len(orig4.splitlines())
c5_delta = len(src5.splitlines()) - len(orig5.splitlines())
print(f"Cell 4: {c4_delta:+d} 行 / Cell 5: {c5_delta:+d} 行")
print(f"修正箇所: C1-C7 計 7 箇所")
