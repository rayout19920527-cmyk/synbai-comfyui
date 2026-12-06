# -*- coding: utf-8 -*-
"""idol（アイドル/グラビア作風）を既定 OFF にして構図固定を剥がす（2026-08-20）。

実機で「M字開脚・下からのアングルと明示しても全生成が同じ『上からのアイドルグラビア構図』に
なり衣装だけ変わる」＝根本原因は krea2_idol（既定 ON, 08-13 追加）。ON だと衣装・本文と無関係に
毎回 _KREA2_IDOL_FACE_CLAUSE(161字・先頭)＋_KREA2_IDOL_CLAUSE(402字・末尾) が入り、Krea2 は
先頭優位なのでユーザーのポーズ/アングルを押し潰す。/pose_clear が効かないのはこのため（参照画像無関係）。

対処: krea2_idol を既定 ON で読む 3 箇所の default を 1→0（＝既定 OFF）。camera（下から検出）・
Drive 保存・LoRA・写真品質・FaceDetailer・tune トグルは一切触らない。/tune krea2_idol 1 で
アイドル作風に戻せる（構図固定も戻る＝既知トレードオフ）。ユーザーのプロンプトの「アイドル顔・童顔」は
LLM が英語本文に書くので idol OFF でも顔はアイドル寄りのまま・ポーズだけ自由になる。

真実のソース `_gen_unified_bridge.py` KREA2_ENGINE のみ編集。
"""
import ast
import io

P = '_gen_unified_bridge.py'
s = io.open(P, encoding='utf-8').read()

# ── 1. 既定 1→0（3 箇所すべて＝顔句/仕上げ句ゲート・_idol_inject ゲート・可視化表示）──
_n = s.count("krea2_idol', 1")
assert _n == 3, f"krea2_idol', 1 は 3 件のはず（実際 {_n}）"
s = s.replace("krea2_idol', 1", "krea2_idol', 0")


def repl1(text, old, new):
    c = text.count(old)
    assert c == 1, f'置換対象が {c} 件（1 であるべき）: {old[:50]!r}'
    return text.replace(old, new, 1)


# ── 2. コメントの「既定 ON/既定化/既定」を「既定 OFF」に更新（嘘を残さない）──
s = repl1(s,
    '# ── アイドル/グラビア作風（2026-08-13 ユーザー要望で既定化。/tune krea2_idol 0 で上の PHOTOREAL に完全復帰）──',
    '# ── アイドル/グラビア作風（2026-08-20 全生成同一ポーズの根治で既定 OFF 化。/tune krea2_idol 1 でアイドル作風＝ただし構図固定も戻る）──')
s = repl1(s,
    '    # アイドル/グラビア作風モード（既定 ON）。/tune krea2_idol 0 で従来のリアル作風へ完全復帰。',
    '    # アイドル/グラビア作風モード（2026-08-20 既定 OFF＝従来のリアル作風が既定）。/tune krea2_idol 1 でアイドル作風（構図固定も戻る）。')
s = repl1(s,
    '        # ── 作風＝アイドル顔 × フォトリアル写真の注入（krea2_idol=1 既定）。',
    '        # ── 作風＝アイドル顔 × フォトリアル写真の注入（krea2_idol=0 既定＝OFF。/tune krea2_idol 1 で ON）。')

ast.parse(s)
io.open(P, 'w', encoding='utf-8').write(s)
print('OK: krea2_idol を既定 OFF 化（default 3 件 1→0・コメント 3 件更新・ast.parse OK）')
