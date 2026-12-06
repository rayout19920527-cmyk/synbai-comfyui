# -*- coding: utf-8 -*-
"""修正5（system プロンプト整理整頓）+ 修正0-D（売れ筋見出しのおまかせラベル）。
意味保存の逐語カット&参照化のみ。KREA2_ENGINE 内の _CHAT_SYSTEM_KREA2 本文とデッド定数だけを触る。
`_KREA2_TOOL_XML` / few-shot `Example (` / generate_krea2_discord / chat_turn_krea2 は 1 バイトも触らない。
生の改行は挿入せず chr(10).join で組む（ジェネレータ raw 文字列破壊の罠を回避）。
"""
import ast
import io

PATH = '_gen_unified_bridge.py'
NL = chr(10)

with io.open(PATH, encoding='utf-8') as f:
    s = f.read()

log = []


def repl1(text, old, new, tag):
    c = text.count(old)
    assert c == 1, f'[{tag}] count={c} (expected 1)\n--- old head ---\n{old[:160]!r}'
    log.append(f'OK  {tag}  (count=1)')
    return text.replace(old, new)


# ── S-1a: デッド定数 _KREA2_YOUTH_ANCHOR を削除（参照0・実測済）─────────────────
s = repl1(
    s,
    "_KREA2_YOUTH_ANCHOR = 'a youthful Japanese girl with a fresh young face, early 20s, '  # 後方互換参照用（既定相当）" + NL,
    "",
    "S-1a delete _KREA2_YOUTH_ANCHOR",
)

# ── S-1b: デッド定数 _KREA2_IDOL_NEG_SWAP 定義+コメントブロックを削除（コード参照0）──
_negswap_old = NL.join([
    "# 【2026-08-16 B-2 廃止・未使用】idol 時に negative の 'plastic skin' と差し替えていた realism 抑制語。",
    "# 'visible pores / skin blemishes / freckles / amateur snapshot' を negative に置くと、写真の実在感そのものを",
    "# 抑制して AI 感を強める（しかも 'plastic skin' という最重要の AI 感抑制語を失う）ため適用を停止した。",
    "# 定数はロールバック用に残すが、どこからも参照していない（grep で参照ゼロなら意図どおり）。",
    "_KREA2_IDOL_NEG_SWAP = 'visible pores, skin blemishes, freckles, dull skin, harsh flash, amateur snapshot'  # UNUSED (2026-08-16 B-2)",
]) + NL
s = repl1(s, _negswap_old, "", "S-1b delete _KREA2_IDOL_NEG_SWAP block")

# ── S-1c: 廃止コメントからデッド定数名を除去（コメントのみ・挙動不変）──────────────
s = repl1(
    s,
    "    # 【2026-08-16 B-2】idol 時の negative 差し替え（'plastic skin' → _KREA2_IDOL_NEG_SWAP）を廃止した。",
    "    # 【2026-08-16 B-2】idol 時の negative 差し替え（'plastic skin' → realism 抑制語）を廃止した。",
    "S-1c trim dead-const name in comment",
)

# ── S-2 + 0-D: 売れ筋ガイド見出しにおまかせラベル ─────────────────────────────
s = repl1(
    s,
    "    '【売れ筋ガイド（衣装は必ず「衣装+背景+小物」のセットで書く）】\\n'",
    "    '【売れ筋ガイド（おまかせ・自律提案で使う。ユーザーが衣装を指定したら使わない。衣装は必ず「衣装+背景+小物」のセットで書く）】\\n'",
    "S-2/0-D 売れ筋ガイド header label",
)

# ── 0-D: プチプラ市場リサーチ行におまかせラベル ─────────────────────────────
s = repl1(
    s,
    "    '・★市場リサーチで取得した【リアル流行プチプラコーデ（ネット自動取得）】が system にあれば、それを最優先で衣装に反映する（季節・今の流行に合わせる）。\\n'",
    "    '・★（おまかせ・自律提案時のみ）市場リサーチで取得した【リアル流行プチプラコーデ（ネット自動取得）】が system にあれば、それを最優先で衣装に反映する（季節・今の流行に合わせる）。\\n'",
    "0-D プチプラ市場リサーチ label",
)

# ── S-2 move: 売れ筋ポーズ+売れ筋構図ブロックを売れ筋衣装の直後へ集約 ──────────────
# 移動対象ブロック（現位置：プチプラの後・自律提案の前）
_BLOCK = NL.join([
    "    '売れ筋ポーズ: 全身立ち(足先まで+脚長) / 立ちポーズ(壁もたれ+脚クロス) / S字立ち(コントラポスト) / 仰向け(ベッド+見上げ) / '",
    "    'M字開脚(正面+布団) / 座り(椅子+脚組み) / 女豹(背中反らし腰高く) / 四つん這い(背面+お尻突き出し) / '",
    "    '振り返り(背中+うなじ) / うつ伏せ(シーツ+横顔) / シャワー中(水滴+横向き) / 見上げ全身(床から+脚を強調)\\n'",
    "    '※これは順不同の選択肢で、並び順は優先度ではない。同じポーズ（特に四つん這い・前のめり系）を2件以上連続させない。\\n'",
    "    '\\n'",
    "    '売れ筋構図/カメラ（★毎件どれか1つを英語で prompt に書く・同じアングルを2件連続させない）: 全身(full body shot, 足先まで) / 膝上(three-quarter shot) / バストアップ(bust-up close shot) / '",
    "    'ローアングル(low angle looking up, 見上げ+脚長) / ハイアングル(high angle looking down, 見下ろし+上目遣い) / 真上(overhead top-down) / クローズアップ(close-up) / 背面(from behind) / アイレベル(eye level)\\n'",
    "    '\\n'",
]) + NL

# Op A: 現位置から削除（プチプラ blank の直後に居るブロックを消す）
s = repl1(s, _BLOCK, "", "S-2 move (A) delete pose+comp block from old position")

# Op B: サブカル見出しの直前に挿入（売れ筋衣装 → blank → ここ → サブカル）
_SUBCUL = "    '【日本サブカル系衣装（地雷系・量産型 等。これらは実在のストリートファッション＝コスプレ禁止の対象外）】\\n'"
s = repl1(s, _SUBCUL, _BLOCK + _SUBCUL, "S-2 move (B) insert pose+comp block before サブカル")

# ── S-4: カメラ訳語の二重を参照化（唯一ソース=【アングル・構図】の訳語表）──────────
s = repl1(
    s,
    "    '・アングル/構図の訳語例: ローアングル → shot from a low angle looking up at her / 全身 → full body shot head to toe in frame / 俯瞰 → high angle looking down at her。\\n'",
    "    '・アングル/構図の訳語は【アングル・構図】の訳語表に統一（重複記載を避けここでは省略）。ユーザー指定のアングルは被写体の直後（先頭近く）に必ず残す。\\n'",
    "S-4 camera訳語 dedup -> reference",
)

# ── S-6: 「時間かかるよ」二重を count 節（別箇所）に集約し会話ルール側の重複を除去 ──────
s = repl1(
    s,
    "    '・複数シチュ・確定配分・大量枚数のときは、何をどう決めたか（シチュ数・各何枚・テーマ）を一言で伝えてから生成する。大量生成（総枚数>=10）は「時間かかるよ」と先告知。\\n'",
    "    '・複数シチュ・確定配分・大量枚数のときは、何をどう決めたか（シチュ数・各何枚・テーマ）を一言で伝えてから生成する。\\n'",
    "S-6 dedup 時間かかるよ (keep count section)",
)

# ── 構文検証 ──
ast.parse(s)

with io.open(PATH, 'w', encoding='utf-8') as f:
    f.write(s)

print(NL.join(log))
print("ast.parse OK ; file written")
