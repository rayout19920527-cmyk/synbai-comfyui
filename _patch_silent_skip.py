# -*- coding: utf-8 -*-
"""base の「無言の品質劣化」を可視化する（2026-08-17 Phase 3・E1/E4 の base 分）。

背景: 「/tune は成功と言うのに絵が変わらない」の直接原因が、失敗・未適用の無言スキップだった。
既存の `_KREA2_LAST_FACE_LORA_STATUS` / `_KREA2_LAST_FD_STATUS` と同じ **status グローバル方式**に統一する。

E1: `_make_yahuoku_wf` の「oral/sex + 男性器LoRA不在 → solo 無言降格」を status に記録し、
    生成後に Discord へ 1 行通知する（futanari 防止の降格自体は維持＝挙動は変えない）。
    `_make_yahuoku_wf` は同期関数で Discord に送れないため、グローバルに置いて呼び出し側が読む。

真実のソース=base cell4/cell5 → `_gen_unified_bridge.py` 再生成で unified へ伝播。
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


# ───────── E1: cell4 scene_type 降格を status に記録 ─────────
repl(4, """    # Futanari 防止: oral/sex + 男性器LoRA不在 → solo 降格
    _male_lora_path = f'{_MODELS_DIR}/loras/{_LORA_MALE}'
    if scene_type in ('oral', 'sex') and not _os4.path.exists(_male_lora_path):
        scene_type = 'solo'""",
     """    # Futanari 防止: oral/sex + 男性器LoRA不在 → solo 降格
    # 【2026-08-17 E1】降格自体は維持（女性に男性器が合成される事故の防止）だが、
    #   旧実装は print すら無い**完全な無言降格**で、「oral を頼んだのに solo が出る」原因が
    #   ユーザーにもログにも一切現れなかった。status に記録して呼び出し側が通知できるようにする。
    _male_lora_path = f'{_MODELS_DIR}/loras/{_LORA_MALE}'
    globals()['_LAST_SCENE_DEMOTION'] = None
    if scene_type in ('oral', 'sex') and not _os4.path.exists(_male_lora_path):
        globals()['_LAST_SCENE_DEMOTION'] = {'from': scene_type, 'to': 'solo', 'missing': _LORA_MALE}
        print(f'  ⚠️ scene_type={scene_type} → solo に降格（男性器 LoRA {_LORA_MALE} が未配置）')
        scene_type = 'solo'""",
     'E1 scene_type status')

# ───────── E1: cell5 生成後に通知 ─────────
repl(5, """            results = await _asyncio.to_thread(
                generate_yahuoku, variant, count, costume_pool, pose_pool,
                channel_id, scene_type, tuning=_eff, progress_fn=_pfn,
                count_per_costume=cpc
            )
            return await _post_generation_pipeline(channel, channel_id, results, label)""",
     """            results = await _asyncio.to_thread(
                generate_yahuoku, variant, count, costume_pool, pose_pool,
                channel_id, scene_type, tuning=_eff, progress_fn=_pfn,
                count_per_costume=cpc
            )
            # 【2026-08-17 E1】無言だった scene_type 降格をユーザーと LLM の両方に伝える。
            #   （LLM が「oral で生成できた」と要約してしまうのを防ぐ）
            _demo = globals().get('_LAST_SCENE_DEMOTION')
            _demo_note = ''
            if isinstance(_demo, dict):
                _demo_note = (f'⚠️ scene_type={_demo.get("from")} は男性器 LoRA'
                              f'（{_demo.get("missing")}）が未配置のため solo で生成しました')
                try:
                    await channel.send(_demo_note)
                except Exception:
                    pass
            _pipe = await _post_generation_pipeline(channel, channel_id, results, label)
            return (_pipe + ' / ' + _demo_note) if _demo_note else _pipe""",
     'E1 通知')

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
