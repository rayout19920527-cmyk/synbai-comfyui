# -*- coding: utf-8 -*-
"""P1: 光学語を photoreal 句へ回収する（2026-08-20）。

背景: 2026-08-20 に krea2_idol を既定 OFF にした（全生成同一ポーズの根治）副作用で、
参考画像（プロのグラビア撮影）の要である光学語 — fast prime lens / shallow depth of field +
soft background bokeh / natural vignette / filmic tonality with gently rolled-off highlights —
が **`_KREA2_IDOL_CLAUSE` にしか無かった**ため丸ごと消えた（2026-08-16 の I-1 光学語追加が実質
ロールバックされた状態）。一方いま既定で毎回入る `_KREA2_PHOTOREAL_CLAUSE` は
`amateur smartphone photo` / `candid everyday atmosphere` ＝素人のスマホスナップ寄せで、
参考画像と正反対の指示だった。

対処: 光学語を **idol ではなく photoreal 句側**に持たせる（idol は OFF のまま＝ポーズ固定を
再発させない）。素人スナップ語と方向を持たない `natural daylight` を外し、写実の核
（photorealistic / visible pores / slight sensor noise / not airbrushed 等）は残す。

副次効果: `_KREA2_CAM_FOCUS_SWAPS` の swap 元 2 つ（'crisp focus on the face' /
'shallow depth of field with soft background bokeh'）が新句に実在するようになるため、
**idol OFF でも全身/低アングル時の focus swap が再び機能する**（現状は常時 no-op だった）。

不変: `_KREA2_IDOL_CLAUSE`（/tune krea2_idol 1 で戻せる）・gloss sanitizer・krea2_photoreal
トグル（0 で無付与＝後方互換）・WF ノード構成・krea2_fast 既定（量産優先のまま）・few-shot。
＝プロンプト文字列だけの変更なので**速度は変わらない**。

真実のソース `_gen_unified_bridge.py` のみ編集。repl1(assert count==1)+ast.parse。
"""
import ast
import io

P = '_gen_unified_bridge.py'
s = io.open(P, encoding='utf-8').read()


def repl1(text, old, new):
    n = text.count(old)
    assert n == 1, f'置換対象が {n} 件（1 であるべき）: {old[:60]!r}'
    return text.replace(old, new, 1)


# ── P1: photoreal 仕上げ句を「素人スマホ」から「プロ撮影の写実＋光学」へ ──
#   外す: amateur smartphone photo / candid everyday atmosphere / natural daylight（方向なしの平板光）
#   残す: photorealistic / true-to-life skin texture(マーカー) / visible pores / slight sensor noise
#         / realistic fabric texture / not illustration / not airbrushed / not studio-retouched
#   足す: shot on a fast prime lens / shallow depth of field with soft background bokeh
#         / natural vignette / filmic tonality with gently rolled-off highlights
#         / crisp focus on the face（focus swap の swap 元・全身時に置換される）
_OLD = ("_KREA2_PHOTOREAL_CLAUSE = 'amateur smartphone photo, photorealistic, natural daylight, "
        "true-to-life skin texture, visible pores, slight sensor noise, realistic fabric texture, "
        "candid everyday atmosphere, not illustration, not airbrushed, not studio-retouched'")
_NEW = ("_KREA2_PHOTOREAL_CLAUSE = 'photorealistic, true-to-life skin texture, visible pores, "
        "slight sensor noise, realistic fabric texture, shot on a fast prime lens, "
        "shallow depth of field with soft background bokeh, natural vignette, "
        "filmic tonality with gently rolled-off highlights, crisp focus on the face, "
        "not illustration, not airbrushed, not studio-retouched'")
s = repl1(s, _OLD, _NEW)

# マーカーは 'true-to-life skin texture' のまま（新句にも実在・LLM 推奨語ではない＝既知バグを踏まない）。
# 明示のため定義行にコメントを添える（挙動不変）。
s = repl1(s,
    "_KREA2_PHOTOREAL_MARKERS = ('true-to-life skin texture',)",
    "_KREA2_PHOTOREAL_MARKERS = ('true-to-life skin texture',)  # 新句(2026-08-20 光学語版)にも実在すること")

ast.parse(s)
io.open(P, 'w', encoding='utf-8').write(s)
print('OK: _KREA2_PHOTOREAL_CLAUSE に光学語を回収（素人スナップ語を除去・マーカー健在・ast.parse OK）')
