# -*- coding: utf-8 -*-
"""Phase A / A3（LLM system・few-shot）＋ A4（ポーズ偏り是正・削除ゼロ）＋ A5（_gen_kw_soft にアングル語）。

すべて KREA2_ENGINE 内の system prompt 文字列（Python 単一引用符リテラル）と種プール・キーワードの編集。
- 文字列リテラル内の Discord 改行は 2 文字の \\n（バックスラッシュ+n）＝ patch では \\\\n と書く。
- ソース行の区切りは実改行（\\n）。CRLF は書き出し時に保持。
- 削除はしない（ユーザー資産）。追加・順序変更・注記のみ。

真実のソース = _gen_unified_bridge.py の KREA2_ENGINE。index 差し替え。
"""
import ast

GEN = '_gen_unified_bridge.py'


def edit(old, new, tag):
    s = open(GEN, encoding='utf-8').read()
    n = s.count(old)
    assert n == 1, f'[{tag}] 期待 1 件だが {n} 件: {old[:70]!r}'
    s = s.replace(old, new)
    open(GEN, 'w', encoding='utf-8', newline='\r\n').write(s)
    print(f'  OK [{tag}]')


def line(inner):
    """cell 内の system-prompt 1 行 `    '<inner>'` ＋実改行 を作る（inner は \\\\n で literal \\n を含む）。"""
    return "    '" + inner + "'\n"


# ═══════════════ A3 ═══════════════

# L1: プロンプト形式 要素3（単一行内テキストの置換・引用符/改行なし）
edit(
    '  3) ポーズ＋構図: 動作・カメラアングル',
    '  3) ポーズ＋構図＋カメラ: 動作（何をしているか）＋フレーミング（全身/膝上/バストアップ）＋カメラ高さ'
    '（ローアングル/アイレベル/ハイアングル）の3つを毎件必ず英語で書く。アングル/フレーミングはコードが検出して英語句を'
    '補強するが本文にも必ず書く（書かないと顔アップ・前のめりに寄る）。ユーザーがアングル指定したら被写体の直後'
    '（先頭近く）へ。詳細は【アングル・構図】',
    'L1 要素3')

# L2: 【アングル・構図】 単語列 → 義務条項＋訳語表（3 行 → 11 行）。apostrophe は使わず worms/birds eye で回避。
L2_OLD = (
    "    '【アングル・構図】\\n'\n"
    "    '・from above(見下ろし) / from below(見上げ) / POV(一人称) / close-up(寄り) / full body(全身) / '\n"
    "    'Dutch angle(斜め) / over-the-shoulder(肩越し) / bird\\'s eye(俯瞰)\\n'"
)
L2_NEW = (
    "    '【アングル・構図（毎件必ず prompt に書く・ユーザー明示は最優先）】\\n'\n"
    "    '・カメラ高さとフレーミングは prompt に英語で1つずつ必ず書く。ユーザーが「ローアングル」「全身」等を指定したら【ユーザー指定属性の絶対維持】の対象＝被写体の直後（先頭近く）に置き絶対に落とさない。\\n'\n"
    "    '・訳語表（この英語をそのまま使う）:\\n'\n"
    "    '  - ローアングル/低い/仰角/あおり/見上げ → shot from a low angle, the camera placed near the floor looking up at her, worms eye view\\n'\n"
    "    '  - ハイアングル/俯瞰/見下ろし → shot from a high angle, the camera positioned above looking down at her, birds eye view\\n'\n"
    "    '  - 全身/フルポーズ/足先まで → full body shot, her whole figure from head to toe in the frame, feet visible\\n'\n"
    "    '  - 膝上/ミディアム → three-quarter shot from the knees up\\n'\n"
    "    '  - バストアップ/クローズアップ/顔寄り → bust-up close shot or close-up on her face and shoulders\\n'\n"
    "    '  - 真上/俯瞰 → overhead top-down shot\\n'\n"
    "    '・★全身・ローアングル指定の prompt に close-up / bust-up / face fills the frame 等の寄り語を混ぜない。寄り指定なら全身語を混ぜない（矛盾すると顔アップに倒れる）。\\n'"
)
edit(L2_OLD, L2_NEW, 'L2 アングル・構図')

# L3a: 【絶対維持】保護対象にカメラアングル明記（単一substring・引用符なし）
edit(
    '衣装・背景・ポーズ・シチュ・構図・小物・色・照明',
    '衣装・背景・ポーズ・シチュ・構図・カメラアングル（ローアングル/全身等のフレーミング含む）・小物・色・照明',
    'L3a 保護対象')

# L3b: 訳語例の直後にアングル/構図の訳語行を追加（既存行は "..." を含むので single-quote patch で escape）
L3B_OLD = '筋肉質 → "toned athletic muscular build"。\\n\'\n'
L3B_NEW = L3B_OLD + line(
    '・アングル/構図の訳語例: ローアングル → shot from a low angle looking up at her / 全身 → full body shot head to toe in frame / 俯瞰 → high angle looking down at her。\\n')
edit(L3B_OLD, L3B_NEW, 'L3b 訳語例カメラ')

# L4: prompt パラメータ desc（<>&** を入れない・引用符なし substring）
edit(
    '英語の自然文プロンプト（被写体+衣装素材+ポーズ+背景+画質を1本で）。prompt か prompt_pool のどちらか必須。',
    '英語の自然文プロンプト（被写体+衣装素材+ポーズ+フレーミング+カメラアングル+背景+画質を1本で）。'
    'フレーミングとカメラ高さは毎件必ず書き、ユーザー指定なら被写体の直後（先頭近く）に置く。prompt か prompt_pool のどちらか必須。',
    'L4 prompt param desc')

# L5a: tool desc に framing/camera 義務を追加
edit(
    'fabric texture and fit must appear in the prompt.',
    'fabric texture and fit must appear in the prompt. framing and camera angle must also appear in the prompt.',
    'L5a tool desc framing')

# L5b: tool desc の保護列挙にカメラアングル
edit(
    'ユーザー明示指定（衣装・背景・ポーズ・小物含む）は必ず prompt に反映し別物へ置換しない。',
    'ユーザー明示指定（衣装・背景・ポーズ・カメラアングル・小物含む）は必ず prompt に反映し別物へ置換しない。',
    'L5b tool desc 保護')

# L6: few-shot 2 例を 1 例目の直後（おまかせ例の前）に挿入。JSON は " を含むので single-quote inner。
L6_ANCHOR = line(
    'Example (おまかせ「色々5枚」→ 既定は日常フルアダルト。prompt_pool で場所・時間帯・濃淡（半脱ぎ→全裸→自慰→pov→挿入）を全部変える。男性絡みが混ざるので scene_type="sex"。★単一 prompt の count 倍にしない):\\n')
EX1 = (
    line('Example (低アングル＋全身の明示 → 本文にアングル+全身を書く。コードも英語句を補強):\\n')
    + line('床から見上げる低アングルの全身で1枚いくね！\\n')
    + line('<tool_call>\\n')
    + line('{"name": "generate_krea2", "arguments": {"prompt": "A Japanese woman in a loose oversized knit sweater and denim shorts standing in a sunlit one-room apartment, shot from a very low angle with the camera near the floor looking up at her, full body shot from head to toe with her feet visible, worms eye view, photorealistic, realistic skin texture", "count": 1, "scene_type": "solo"}}\\n')
    + line('</tool_call>\\n\\n')
)
EX2 = (
    line('Example (「俯瞰で日焼け跡ありのを3枚」→ ユーザー指定（俯瞰＋日焼け跡）を prompt_pool 全件に必ず写す):\\n')
    + line('俯瞰＋日焼け跡くっきりで3枚、シチュ変えていくね！\\n')
    + line('<tool_call>\\n')
    + line('{"name": "generate_krea2", "arguments": {"count_per_prompt": 1, "scene_type": "solo", "prompt_pool": ["A Japanese woman with distinct bikini tan lines on sun-tanned skin lying on a bed, shot from a high angle looking down at her, bikini top pushed aside, warm afternoon light, photorealistic, realistic skin texture", "A Japanese woman with distinct bikini tan lines on sun-tanned skin sitting on a poolside chair, high angle overhead view looking down at her, wet hair, photorealistic, realistic skin texture", "A Japanese woman with distinct bikini tan lines on sun-tanned skin standing in a bathroom, high angle from above looking down at her, a towel slipping off, photorealistic, realistic skin texture"]}}\\n')
    + line('</tool_call>\\n\\n')
)
edit(L6_ANCHOR, EX1 + EX2 + L6_ANCHOR, 'L6 few-shot 2 例')

# L7: _idol_inject にアングル行を追加（既存の chr(10) 結合様式）
edit(
    "                    + '・髪型がユーザー未指定なら straight blunt fringe（ぱっつん前髪）か see-through bangs を既定にする。' + chr(10)",
    "                    + '・カメラ高さとフレーミングを英語で1つずつ毎件必ず書く（例: shot from a low angle looking up at her / full body shot head to toe）。ユーザーがアングル/全身を指定したら被写体の直後（先頭近く）に置く。★全身・ローアングル時は close-up / bust-up 等の寄り語を混ぜない。' + chr(10)\n"
    "                    + '・髪型がユーザー未指定なら straight blunt fringe（ぱっつん前髪）か see-through bangs を既定にする。' + chr(10)",
    'L7 idol_inject アングル行')


# ═══════════════ A4 ═══════════════

# A4a: 売れ筋ポーズ 先頭を全身立ちに・四つん這いを中盤へ・ローアングル/全身系追加・注記（削除ゼロ）
A4A_OLD = (
    "    '売れ筋ポーズ: 四つん這い(背面+お尻突き出し) / 仰向け(ベッド+見上げ) / '\n"
    "    '立ちポーズ(壁もたれ+脚クロス) / 座り(椅子+脚組み) / M字開脚(正面+布団) / 振り返り(背中+うなじ) / '\n"
    "    'うつ伏せ(シーツ+横顔) / シャワー中(水滴+横向き) / 女豹(背中反らし腰高く) / S字立ち(コントラポスト)\\n'"
)
A4A_NEW = (
    "    '売れ筋ポーズ: 全身立ち(足先まで+脚長) / 立ちポーズ(壁もたれ+脚クロス) / S字立ち(コントラポスト) / 仰向け(ベッド+見上げ) / '\n"
    "    'M字開脚(正面+布団) / 座り(椅子+脚組み) / 女豹(背中反らし腰高く) / 四つん這い(背面+お尻突き出し) / '\n"
    "    '振り返り(背中+うなじ) / うつ伏せ(シーツ+横顔) / シャワー中(水滴+横向き) / 見上げ全身(床から+脚を強調)\\n'\n"
    "    '※これは順不同の選択肢で、並び順は優先度ではない。同じポーズ（特に四つん這い・前のめり系）を2件以上連続させない。\\n'"
)
edit(A4A_OLD, A4A_NEW, 'A4a 売れ筋ポーズ')

# A4b: 売れ筋構図/カメラ に義務＋英語併記＋膝上/真上
A4B_OLD = (
    "    '売れ筋構図/カメラ: 全身(足先まで) / バストアップ(胸から上+表情) / ローアングル(見上げ+脚長) / '\n"
    "    'ハイアングル(見下ろし+上目遣い) / クローズアップ(顔+肩) / 背面(うなじ+背中) / アイレベル(自然な目線)\\n'"
)
A4B_NEW = (
    "    '売れ筋構図/カメラ（★毎件どれか1つを英語で prompt に書く・同じアングルを2件連続させない）: 全身(full body shot, 足先まで) / 膝上(three-quarter shot) / バストアップ(bust-up close shot) / '\n"
    "    'ローアングル(low angle looking up, 見上げ+脚長) / ハイアングル(high angle looking down, 見下ろし+上目遣い) / 真上(overhead top-down) / クローズアップ(close-up) / 背面(from behind) / アイレベル(eye level)\\n'"
)
edit(A4B_OLD, A4B_NEW, 'A4b 売れ筋構図')

# A4c: pov 定義（見下ろし固定を撤廃）
edit(
    "    '・pov: 一人称視点。カメラ＝男性目線、女性を見下ろす。\\n'",
    "    '・pov: 一人称視点（相手の目線）。カメラ高さは体位に合わせて明示する（騎乗位=見上げる/low angle、正常位=見下ろす、フェラ=見下ろす等）。既定で「見下ろし」に固定しない。\\n'",
    'A4c pov 定義')

# A4d: _SCENE_POOL_SEED に 8 件追加（既存 30 件は削らない・ローアングル≥5・全身≥5）
A4D_OLD = (
    "    'カフェ店員：エプロン＋ボーダーT・閉店後の店内で下着姿（solo・下着）',\n"
    "]"
)
A4D_NEW = (
    "    'カフェ店員：エプロン＋ボーダーT・閉店後の店内で下着姿（solo・下着）',\n"
    "    '見上げ全身：床に置いたカメラから見上げる全身・脚を強調して立つ・ワンルーム（solo・着衣・ローアングル全身）',\n"
    "    '仰向け足元から：ベッドで仰向け・足元側の低い位置から股間へ向けて見上げる（sex・pov・ローアングル）',\n"
    "    '洗面台前の全身：下着姿で洗面台の前に立つ全身・床からのローアングル・朝の光（solo・下着・ローアングル全身）',\n"
    "    '玄関で見上げ：帰宅直後スーツのまま玄関に立つ全身を床から見上げる（solo・着衣・ローアングル全身）',\n"
    "    '騎乗位ローアングル：ソファ騎乗位を下から見上げる・胸を強調（sex・pov・ローアングル）',\n"
    "    '真上から俯瞰：ベッドに大の字で寝そべる裸体を真上から俯瞰（solo・全裸・ハイアングル）',\n"
    "    '立ち姿全身：窓辺に立つ全身を足先まで・自然光の斜光・脚長（solo・着衣・全身）',\n"
    "    '風呂上がり全身：脱衣所でバスタオル一枚の全身を鏡越しに足先まで（solo・半脱ぎ・全身）',\n"
    "]"
)
edit(A4D_OLD, A4D_NEW, 'A4d 種プール +8')

# A4e: _load_scene_pool を union マージ（既存チャンネルにも新しい種を届ける）
A4E_OLD = (
    "    if not pool['scenes']:\n"
    "        pool['scenes'] = list(_SCENE_POOL_SEED)   # 空なら種で初期化（おまかせが即使える）\n"
    "    _scene_pool_cache[char] = pool\n"
)
A4E_NEW = (
    "    if not pool['scenes']:\n"
    "        pool['scenes'] = list(_SCENE_POOL_SEED)   # 空なら種で初期化（おまかせが即使える）\n"
    "    else:\n"
    "        # 【Phase A A4e】既存プールにも新しい種を届ける union マージ（scenes∪used に無い種項目だけ追加＝ユーザー自作は消さない）。\n"
    "        _have = set(pool['scenes']) | set(pool.get('used', []))\n"
    "        for _sd in _SCENE_POOL_SEED:\n"
    "            if _sd not in _have:\n"
    "                pool['scenes'].append(_sd)\n"
    "    _scene_pool_cache[char] = pool\n"
)
edit(A4E_OLD, A4E_NEW, 'A4e union マージ')


# ═══════════════ A5 ═══════════════

# _gen_kw_soft にアングル語を追加（soft のみ・strong には載せない）
edit(
    "                        'お願い', 'おねがい', '頼む', 'たのむ', 'バリエ']",
    "                        'お願い', 'おねがい', '頼む', 'たのむ', 'バリエ',\n"
    "                        'アングル', 'カメラ', '構図', '画角', '全身', 'フルポーズ', 'あおり', '俯瞰', '見上げ', 'ローアングル', 'ハイアングル']",
    'A5 _gen_kw_soft アングル語')

# ───────── 検証 ─────────
ast.parse(open(GEN, encoding='utf-8').read())
print('OK: _gen_unified_bridge.py は構文 valid')
