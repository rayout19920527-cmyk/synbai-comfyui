# -*- coding: utf-8 -*-
"""Phase 3: 無言スキップの可視化（E1/E2/E4/F6/F11）を生成物から検証する。

【2026-09-18 移植先へ向け直し】
  検証対象を Discord bot（synbai_discord_bridge_unified.ipynb）から
  h3_server/krea2_*.py（逐語移植先）へ切り替えた。

  E2 / E4 / F6 / F11 は krea2_core.py・krea2_chat.py にそのまま在る。
  ただし **通知の「経路数」だけは 3 → 1 に変わる**（下の _N_GEN_ROUTES 参照）。
  E1 は Z-Image 専用（_make_yahuoku_wf + z_image 側 _execute_tool）で、
  Z-Image は 2026-08-27 に廃止され h3_server へは移植されていないため SKIP。
"""
import ast
import os
import re
import sys
import textwrap

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _h3src import ALL  # noqa: E402

FAILS = []
SKIPS = []

# ── 生成の「経路数」（E2/E4/F11 の通知配線の本数）──────────────────────────
#   ノートでは 3 経路あった: _chat_turn_krea2_locked（会話）/ cmd_generate_krea2（/generate）/
#   cmd_free_krea2（/free）。h3_server へ移植されたのは **会話の 1 経路だけ**で、
#   /generate と /free は Discord スラッシュコマンドなので移植対象外
#   （krea2_api.py は generate_krea2_discord を GPU broker で束ね直すだけ＝新しい経路ではない）。
#   よって期待値を 3 → 1 に更新する。検査そのもの（「全経路に通知が入っている」）は残す。
_N_GEN_ROUTES = 1


def ck(name, cond, extra=''):
    print(('  OK   ' if cond else '  FAIL ') + name + (('   ' + str(extra)[:180]) if (extra and not cond) else ''))
    if not cond:
        FAILS.append(name)


def skip(name, why=''):
    print('  SKIP ' + name + (('   ' + why) if why else ''))
    SKIPS.append(name)


def _grab_range(src, first_name, last_name):
    """src の top-level から first_name の定義開始行 〜 last_name の定義終了行までを返す。

    旧実装は「`def _krea2_strip_gloss` 以降の最初の '\\n\\n\\n'」で切っていたが、
    移植先は関数間が空行 1 本なので 32KB ほど巻き込む（たまたま exec は通るが脆い）。
    AST で正確に切る（検査の内容は変えず、抽出だけ堅牢にする）。
    """
    tree = ast.parse(src)
    start = end = None
    for n in tree.body:
        if isinstance(n, ast.Assign):
            names = [t.id for t in n.targets if isinstance(t, ast.Name)]
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            names = [n.name]
        else:
            continue
        if start is None and first_name in names:
            start = n.lineno
        if last_name in names:
            end = n.end_lineno
    if start is None or end is None or end < start:
        raise RuntimeError(f'{first_name} 〜 {last_name} の範囲が取れない (start={start} end={end})')
    return ''.join(src.splitlines(True)[start - 1:end])


# ═══════ E1 scene_type 降格 ═══════
print('[E1 scene_type 無言降格の可視化]')
# E1 の実装箇所は Z-Image 側の _make_yahuoku_wf（男性器 LoRA 不在で oral/sex → solo に降格）と、
# z_image 用 _execute_tool の _demo_note 通知。Krea2 の _build_krea2_wf には元々この降格が無い。
_E1_WHY = ('Z-Image 専用（_make_yahuoku_wf の男性器 LoRA 不在降格 + z_image 側 _execute_tool）。'
           'Z-Image は 2026-08-27 に廃止され h3_server は Krea2 のみ移植')
if 'def _make_yahuoku_wf' in ALL:
    ck('降格を status に記録する', "_LAST_SCENE_DEMOTION'] = {'from': scene_type" in ALL)
    ck('降格時に print する', 'solo に降格（男性器 LoRA' in ALL)
    ck('生成後に Discord へ通知する', 'は男性器 LoRA' in ALL and '_demo_note' in ALL)
    ck('LLM への tool 結果にも載せる', "(_pipe + ' / ' + _demo_note)" in ALL)
    ck('降格そのものは維持（futanari 防止）', "scene_type = 'solo'" in ALL)
else:
    for _n in ('降格を status に記録する', '降格時に print する', '生成後に Discord へ通知する',
               'LLM への tool 結果にも載せる', '降格そのものは維持（futanari 防止）'):
        skip('E1 ' + _n, _E1_WHY)

# ═══════ E2 LoRA 未適用 ═══════
print('[E2 LoRA 未適用の可視化]')
ck('品質 LoRA の未適用を記録', '品質 LoRA 未適用（ファイル無し）' in ALL)
ck('NSFW LoRA の未適用を記録', 'NSFW LoRA 未適用（ファイル無し）' in ALL)
ck('status を globals に置く', "_KREA2_LAST_LORA_SKIPPED'] = _lora_skipped" in ALL)
ck('結果 dict に載せる', "'lora_skipped':" in ALL)
ck(f'通知が {_N_GEN_ROUTES} 経路（＝全生成経路）に入っている',
   ALL.count("_lsk = next((r.get('lora_skipped')") == _N_GEN_ROUTES,
   ALL.count("_lsk = next((r.get('lora_skipped')"))

# ═══════ E4 実体化失敗 ═══════
print('[E4 ローカル実体化失敗の可視化]')
for r in ('symlink_broken', 'low_disk', 'copy_failed'):
    ck(f'失敗理由 {r} を記録', f"'reason': '{r}'" in ALL)
ck('毎回リセットする', "_KREA2_LAST_MATERIALIZE_FAIL'] = None" in ALL)
ck('結果 dict に載せる', "'materialize_fail':" in ALL)
ck(f'通知が {_N_GEN_ROUTES} 経路（＝全生成経路）に入っている',
   ALL.count("_mzf = next((r.get('materialize_fail')") == _N_GEN_ROUTES,
   ALL.count("_mzf = next((r.get('materialize_fail')"))

# ═══════ F6 マーカーがサニタイザで壊れない ═══════
print('[F6 マーカーの自己破壊]')
g = {'re': re}
exec(textwrap.dedent(_grab_range(ALL, '_KREA2_GLOSS_ADJ', '_krea2_strip_gloss')), g)
strip = g['_krea2_strip_gloss']

m = re.search(r'_KREA2_PHOTOREAL_MARKERS = \(([^)]*)\)', ALL)
markers = [x.strip().strip("'\"") for x in m.group(1).split(',') if x.strip().strip("'\"")]
ck('PHOTOREAL マーカーが 1 つ以上ある', len(markers) >= 1, markers)
for mk in markers:
    out, _ = strip(mk)
    ck(f'マーカー "{mk}" が sanitizer で壊れない', out.strip() == mk, f'-> {out!r}')
ck('壊れる語 not studio-retouched を外した', 'not studio-retouched' not in m.group(1))
# IDOL / FACE マーカーも同じ規律で確認
for cname in ('_KREA2_IDOL_MARKERS', '_KREA2_FACE_MARKERS'):
    mm = re.search(cname + r' = \(([^)]*)\)', ALL)
    for mk in [x.strip().strip("'\"") for x in mm.group(1).split(',') if x.strip().strip("'\"")]:
        out, _ = strip(mk)
        ck(f'{cname} の "{mk}" が壊れない', out.strip() == mk, f'-> {out!r}')

# ═══════ F11 ユーザー明示の艶語を守る ═══════
print('[F11 ユーザー明示の艶語]')
g2 = {'re': re}
exec(textwrap.dedent(_grab_range(ALL, '_KREA2_GLOSS_REQUEST_RE', '_krea2_user_wants_gloss')), g2)
wants = g2['_krea2_user_wants_gloss']
for t in ('肌をつやつやにして', 'ツヤ肌で', 'オイル塗って', 'glossy skin', 'テカらせて'):
    ck(f'艶の明示を検出: 「{t}」', wants(t) is True)
for t in ('水着で5枚', 'もっと可愛くして', 'ありがとう'):
    ck(f'誤検出しない: 「{t}」', wants(t) is False)
ck('allow_gloss 引数がある', 'allow_gloss=False, user_text=' in ALL)  # 2026-08-18 Phase A で user_text を追加
ck('allow_gloss で除去をスキップ', 'ユーザーが艶を明示' in ALL)
ck('StopIteration を意図的スキップとして扱う', 'except StopIteration:' in ALL)
ck(f'呼び出し {_N_GEN_ROUTES} 経路（＝全生成経路）に配線',
   ALL.count('allow_gloss=_krea2_user_wants_gloss(') == _N_GEN_ROUTES,
   ALL.count('allow_gloss=_krea2_user_wants_gloss('))

# ═══════ 2026-09-05 艶語が「光の名詞」に係る形（oily highlights）を落とす ═══════
#   実機 image_00906 の「AIっぽい・プラスチック肌」の主因。_KREA2_SKIN_NOUN に
#   当たらないため sanitizer を素通りしていた。落とすのは oily/greasy/waxy/plastic のみ。
print('[2026-09-05 oily highlights]')
ck('_KREA2_GLOSS_LIGHT_RE がある', '_KREA2_GLOSS_LIGHT_RE = re.compile(' in ALL)
ck('_krea2_strip_gloss で適用している', '_KREA2_GLOSS_LIGHT_RE.sub(_cap, _out)' in ALL)
for text, gone in [
    ('glistening skin with strong oily highlights, bright smiling', 'oily highlights'),
    ('her skin has a greasy sheen in the light', 'greasy sheen'),
    ('waxy glow on her cheeks', 'waxy glow'),
    ('plastic shine across her body', 'plastic shine'),
]:
    out, _ = strip(text)
    ck(f'除去: {gone!r}', gone.lower() not in out.lower(), f'-> {out!r}')
out, _ = strip('glistening skin with strong oily highlights, bright smiling')
ck('濡れ肌の事実は残す', 'glistening skin' in out, f'-> {out!r}')
# 正当な光学語・髪の色味は落とさない
for text, keep in [
    ('strong backlight with specular highlights on her hair', 'specular highlights'),
    ('rim highlights along her shoulder', 'rim highlights'),
    ('soft bokeh highlights in the background', 'bokeh highlights'),
    ('glossy highlights in her dark hair', 'glossy highlights'),
    ('shiny highlights through her hair', 'shiny highlights'),
    ('wet skin with water droplets', 'wet skin'),
    ('oiled body glistening under the light', 'oiled body'),
]:
    out, _ = strip(text)
    ck(f'温存: {keep!r}', keep.lower() in out.lower(), f'-> {out!r}')
ck('システムプロンプトでも oily highlights を禁止', 'oily highlights は肌をプラスチックにする' in ALL)

print(f'\nFAILS = {len(FAILS)}  {FAILS}')
print(f'SKIPS = {len(SKIPS)}  {SKIPS}')
sys.exit(1 if FAILS else 0)
