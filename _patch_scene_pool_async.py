# -*- coding: utf-8 -*-
"""シチュ・ストック / 学習例の Drive IO をイベントループから外す（2026-08-19）。

実機（rclone クロスマウント）で heartbeat 20s ブロック → Discord 切断が発生。
真因: おまかせ生成時の `_scene_pool_peek`→`_load_scene_pool`→`json.load(open(...))` が
rclone FUSE 上の Drive ファイルを **await せず同期読み**していて、初回 FUSE レイテンシで
イベントループ（Discord ハートビート）を丸ごと止めていた。session 保存・生成・画像分析は
既に to_thread 化済みだが、シチュ・ストックと学習例だけ取りこぼしていた同クラスのバグ。

対策: chat_turn_krea2（KREA2_ENGINE）と /scenes* スラッシュ（NEW_COMMANDS）の
Drive IO を全て `asyncio.to_thread(...)` でラップ（既存の to_thread と同じ idiom）。
両ブロックとも r''' 生文字列で、置換文字列に backslash を含まないため escaping 安全。
関数本体（_load_scene_pool 等）は不変＝Colab 高速マウント/RunPod でも挙動不変。

真実のソースは _gen_unified_bridge.py。base ノート・_compat_block.py は触らない。
"""
import ast
import io

P = '_gen_unified_bridge.py'
s = io.open(P, encoding='utf-8').read()


def repl1(text, old, new):
    n = text.count(old)
    assert n == 1, f'置換対象が {n} 件（1 件であるべき）: {old[:70]!r}'
    return text.replace(old, new, 1)


# ── 1. chat_turn_krea2（KREA2_ENGINE）の 5 サイト ──────────────────────────
# (1) おまかせ pick（初回 FUSE 読み＝確定した heartbeat killer）
s = repl1(s,
    '                _picked = _scene_pool_peek(_sc_char, _n_pick)\n',
    '                _picked = await asyncio.to_thread(_scene_pool_peek, _sc_char, _n_pick)\n')

# (2) ストック状況（読み。通常はキャッシュ済みだが初回は Drive 読み）
#   ※ 20 空白の _st 行は 28 空白の add_scene_ideas 側（site 5）にも部分一致するため
#     直前の `if _picked:` を含めて一意化する。
s = repl1(s,
    '                if _picked:\n                    _st = _scene_pool_status(_sc_char)\n',
    '                if _picked:\n                    _st = await asyncio.to_thread(_scene_pool_status, _sc_char)\n')

# (3) 生成確定時の used マーク（Drive 書き）
s = repl1(s,
    '                                _scene_pool_commit(_scene_pick_char, _scene_pick_pending)\n',
    '                                await asyncio.to_thread(_scene_pool_commit, _scene_pick_char, _scene_pick_pending)\n')

# (4) 生成 1 枚ごとの学習例 Drive 書き（最大 200 枚の tight loop）
s = repl1(s,
    '                                add_good_example_krea2(_pj, _scene)\n',
    '                                await asyncio.to_thread(add_good_example_krea2, _pj, _scene)\n')

# (5) add_scene_ideas ツール（Drive 書き＋状況）
s = repl1(s,
    '                            _added, _tot = _scene_pool_add(_sc_char, _new)\n'
    '                            _st = _scene_pool_status(_sc_char)\n',
    '                            _added, _tot = await asyncio.to_thread(_scene_pool_add, _sc_char, _new)\n'
    '                            _st = await asyncio.to_thread(_scene_pool_status, _sc_char)\n')

# ── 2. /scenes* スラッシュ（NEW_COMMANDS）: defer + to_thread + followup ──────
# cmd_scenes: 応答前に defer し、load/status を to_thread、send_message→followup。
s = repl1(s,
    "    _c = _scene_char_key(itx.channel_id)\n"
    "    _st = _scene_pool_status(_c)\n"
    "    _pool = _load_scene_pool(_c)\n",
    "    _c = _scene_char_key(itx.channel_id)\n"
    "    await itx.response.defer(ephemeral=True)\n"
    "    _st = await asyncio.to_thread(_scene_pool_status, _c)\n"
    "    _pool = await asyncio.to_thread(_load_scene_pool, _c)\n")
s = repl1(s,
    "    await itx.response.send_message(\n        f'🎬 シチュ",
    "    await itx.followup.send(\n        f'🎬 シチュ")

# cmd_scenes_add: defer → add(to_thread) → followup。
s = repl1(s,
    "    _new = [x.strip() for x in _raw.split(';') if x.strip()]\n"
    "    _added, _tot = _scene_pool_add(_c, _new)\n"
    "    await itx.response.send_message(f'💡 {_added} 件追加（重複除外後）。計 {_tot} 件。', ephemeral=True)",
    "    _new = [x.strip() for x in _raw.split(';') if x.strip()]\n"
    "    await itx.response.defer(ephemeral=True)\n"
    "    _added, _tot = await asyncio.to_thread(_scene_pool_add, _c, _new)\n"
    "    await itx.followup.send(f'💡 {_added} 件追加（重複除外後）。計 {_tot} 件。', ephemeral=True)")

# cmd_scenes_reset: defer → load/save/status(to_thread) → followup（if/else 両方）。
s = repl1(s,
    "    _c = _scene_char_key(itx.channel_id)\n"
    "    _pool = _load_scene_pool(_c)\n"
    "    if all:\n"
    "        _pool['scenes'] = list(_SCENE_POOL_SEED)\n"
    "        _pool['used'] = []\n"
    "        _save_scene_pool(_c, _pool)\n"
    "        await itx.response.send_message(f'🧹 シチュ・ストックを初期化（種 {len(_SCENE_POOL_SEED)} 件に戻した）', ephemeral=True)\n"
    "    else:\n"
    "        _pool['used'] = []\n"
    "        _save_scene_pool(_c, _pool)\n"
    "        _st = _scene_pool_status(_c)\n"
    "        await itx.response.send_message(f'🔄 使用済みをリセット。全 {_st[\"total\"]} 件が再び未使用に。', ephemeral=True)",
    "    _c = _scene_char_key(itx.channel_id)\n"
    "    await itx.response.defer(ephemeral=True)\n"
    "    _pool = await asyncio.to_thread(_load_scene_pool, _c)\n"
    "    if all:\n"
    "        _pool['scenes'] = list(_SCENE_POOL_SEED)\n"
    "        _pool['used'] = []\n"
    "        await asyncio.to_thread(_save_scene_pool, _c, _pool)\n"
    "        await itx.followup.send(f'🧹 シチュ・ストックを初期化（種 {len(_SCENE_POOL_SEED)} 件に戻した）', ephemeral=True)\n"
    "    else:\n"
    "        _pool['used'] = []\n"
    "        await asyncio.to_thread(_save_scene_pool, _c, _pool)\n"
    "        _st = await asyncio.to_thread(_scene_pool_status, _c)\n"
    "        await itx.followup.send(f'🔄 使用済みをリセット。全 {_st[\"total\"]} 件が再び未使用に。', ephemeral=True)")

ast.parse(s)  # generator 自体の構文確認
io.open(P, 'w', encoding='utf-8').write(s)
print('OK: _gen_unified_bridge.py の scene-pool / 学習例 Drive IO を to_thread 化（chat 5 + slash 4 サイト）')
