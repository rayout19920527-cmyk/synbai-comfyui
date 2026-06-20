# -*- coding: utf-8 -*-
"""synbai_discord_bridge_unified.ipynb を生成するジェネレータ（真実のソース）。

Z-Image Turbo bridge をベースに HiDream エンジンを注入し、チャンネル別にエンジン切替できる
統合 Discord Bridge を生成する。

設計（ルーティング方式・バグ最小）:
- 91KB の Z-Image 会話エンジン chat_turn は書き換えない。HiDream の chat_turn_hidream も温存し、
  on_message で _resolve_engine により振り分ける。
- HiDream エンジンは self-contained な関数群を _hd 付きリネームで 1 セルに注入。bot/tree/on_message は
  Z-Image 側に一本化。HiDream の 4 スラッシュ(generate/free/lora_add/lora_clear)は統合 tree に移設。
- 顔 LoRA はエンジン別レジストリ FACE_LORAS + チャンネル別 state。/face /face_list /engine を追加。
  Z-Image は generate_yahuoku→_make_yahuoku_wf→_inject_trigger に face_lora を配線（file+trigger 同期）。

このノートは直接編集せずこのスクリプトを編集して再生成する。
出力後、各 code cell を PyCF_ALLOW_TOP_LEVEL_AWAIT で compile 検証する。
"""
import json, ast

OUT = 'synbai_discord_bridge_unified.ipynb'
ZSRC = 'synbai_discord_bridge.ipynb'
HSRC = 'synbai_discord_bridge_hidream.ipynb'


def load_nb(p):
    return json.load(open(p, encoding='utf-8-sig'))


def cell_src(nb, i):
    return ''.join(nb['cells'][i]['source'])


def repl_once(t, old, new):
    n = t.count(old)
    assert n == 1, f'repl_once: 期待 1 件だが {n} 件: {old[:60]!r}'
    return t.replace(old, new)


def repl_all(t, old, new):
    return t.replace(old, new)


z = load_nb(ZSRC)
h = load_nb(HSRC)

Z1, Z2, Z3, Z4, Z5, Z6, Z7 = (cell_src(z, i) for i in range(1, 8))
H4 = cell_src(h, 4)
H5 = cell_src(h, 5)

UNI = '/content/synbai_unified/ComfyUI'

# ====================================================================
# CELL 0 (markdown)
# ====================================================================
CELL0 = """# SYNBAI 統合 Discord Bridge — Z-Image Turbo × HiDream

> **1 本のノートで 2 つの画像エンジンをチャンネル別に切り替え**て使う Discord bridge。
> Z-Image Turbo（yahuoku）と HiDream-I1 Dev を `/engine` で使い分け、LoRA は `/lora` でファイル名選択。

## 注意
- **L4 GPU 専用**（HiDream で 24GB がほぼ満杯）。**8188 ポート排他**（他 bridge と同時起動不可）。
- 専用 bundle/Drive: `unified_bridge_bundle.tar.zst` / `synbai/unified_bridge/` / `/content/synbai_unified/ComfyUI`。
- **初回は `synbai_discord_bridge_unified_setup.ipynb` を実行**して bundle を作る。
- **COMFYUI_COMMIT は setup の注記どおり実機で両エンジン WF 成功を確認後にピン**。

## エンジン切替・顔 LoRA
- `/engine z_image|hidream` … チャンネルの画像エンジンを切替（既定 z_image、切替時に会話履歴 clear）。
- 通常メッセージ（会話）は現エンジンの会話エンジンに自動ルーティング。
- `/lora <ファイル名> [strength]` / `/lora_list` … loras フォルダの LoRA をファイル名で選択／一覧（チャンネル・エンジン別）。`LORA_TRIGGERS` に登録された LoRA は生成時にトリガー語を自動注入。
- Z-Image: `/lora_set` 等は従来どおり。HiDream: `/generate /free /lora_add /lora_clear`。

## 手順（毎回）
1. ランタイムを L4 に設定 → セル 1〜7 を上から実行
2. `✅ logged in` 表示後、Discord で会話 or スラッシュコマンド
"""

# ====================================================================
# CELL 1 (config) — Z-Image cell1 を変換 + エンジン/顔レジストリ追記
# ====================================================================
c1 = Z1
c1 = repl_once(c1, '# ★ synbai_comfyui_setup.ipynb のセル1 と DRIVE 設定を同じ値にすること ★',
               '# ★ synbai_discord_bridge_unified_setup.ipynb のセル1 と DRIVE 設定を同じ値にすること ★')
c1 = repl_once(c1, 'PROJECT_DIR       = "SYNBAI_ComfyUI"   # 既存ノートと同じ値にする',
               'PROJECT_DIR       = "synbai/unified_bridge"   # 統合 setup と同じ値にする')
c1 = repl_all(c1, '/content/ComfyUI', UNI)
# 【2026-06-14】ellipse_scale は base R1-R4 パッチで 0.70 に縮小済み → override 不要

ENGINE_FACE_BLOCK = r'''

# === 追加: ローカル ComfyUI / 顔 LoRA / bundle ===
COMFY_DIR     = "/content/synbai_unified/ComfyUI"
USER_LORA_DIR = f"{DRIVE_BASE}/loras"        # 顔/LoRA をここに置く（/lora でファイル名選択、トリガーは LORA_TRIGGERS）
BUNDLE_NAME   = "unified_bridge_bundle.tar.zst"
# HiDream 由来コードの後方互換（単数チャンネル参照が来ても NameError にしない）
DISCORD_CHANNEL_ID = sorted(DISCORD_CHANNEL_IDS)[0]

# === エンジン切替（チャンネル別・揮発） ===
_ENGINE_REGISTRY = {'z_image': {'label': 'Z-Image Turbo'}, 'hidream': {'label': 'HiDream-I1 Dev'}}
_DEFAULT_ENGINE  = 'z_image'
_engine_by_channel = {}                       # channel_id -> 'z_image' | 'hidream'
def _resolve_engine(channel_id):
    return _engine_by_channel.get(channel_id, _DEFAULT_ENGINE)

# === LoRA トリガーマップ（既知 LoRA のトリガー語。選択時にプロンプトへ自動注入）===
# キー = loras フォルダの .safetensors ファイル名 / 値 = トリガー語（末尾カンマ推奨）。
# z_image の顔 LoRA は <Prompt Start> 直後（zitpussy/anus は常に維持）、hidream は顔アンカーの後に注入。
# トリガー不要な LoRA は登録不要（ファイル名で選ぶだけ）。
LORA_TRIGGERS = {
    'ARWD4NWVYN3X92W0YH5G7RWQS0.safetensors': 'DISUKE,',
    'jp_idol_kira01_epoch_1.safetensors':     'jp_idol_kira,',
    # ★ hiyori_n01（HiDream 用顔 LoRA）: 下のキーを loras に置いた実ファイル名に変えてください（trigger は hiyori_n01 のまま）
    'hiyori_n01.safetensors': 'hiyori_n01',
}
_LORA_DIR_LOCAL = f"{COMFY_DIR}/models/loras"
_lora_by_channel = {}   # channel_id -> {engine: {'file': str, 'strength': float}}（揮発・エンジン別）

def _resolve_lora_trigger(filename):
    if not filename:
        return None
    if filename in LORA_TRIGGERS:
        return LORA_TRIGGERS[filename]
    _stem = filename.rsplit('.', 1)[0].lower()
    for _k, _v in LORA_TRIGGERS.items():
        if _k.rsplit('.', 1)[0].lower() == _stem:
            return _v
    return None

def _list_lora_files():
    import os as _os_l
    try:
        return sorted(f for f in _os_l.listdir(_LORA_DIR_LOCAL)
                      if f.endswith('.safetensors') and "'" not in f)
    except Exception:
        return []

def _match_lora_file(name):
    """ユーザーが言う LoRA 名から実ファイル名を解決。完全/stem 一致 > 部分一致(最短)。戻り (file|None, 候補list)。"""
    if not name:
        return None, []
    _files = _list_lora_files()
    _n = str(name).strip().lower()
    for _f in _files:
        if _f.lower() == _n or _f.rsplit('.', 1)[0].lower() == _n:
            return _f, []
    _cands = [_f for _f in _files if _n in _f.lower()]
    if len(_cands) == 1:
        return _cands[0], []
    if len(_cands) > 1:
        return min(_cands, key=len), _cands
    return None, _files

def _set_channel_lora(channel_id, engine, filename, strength=0.8):
    _lora_by_channel.setdefault(channel_id, {})[engine] = {'file': filename, 'strength': float(strength)}

def _get_channel_lora(channel_id, engine):
    return _lora_by_channel.get(channel_id, {}).get(engine)

def _engine_face_lora(channel_id, engine):
    """生成に渡す顔/LoRA dict（file + trigger + strength）。未選択なら None。"""
    sel = _get_channel_lora(channel_id, engine)
    if not sel:
        return None
    return {'file': sel['file'], 'trigger': _resolve_lora_trigger(sel['file']),
            'strength': sel.get('strength', 0.8)}

print(f"🎛️  既定エンジン: {_DEFAULT_ENGINE}  (/engine で切替, /lora でLoRA選択, チャットでも可)")
'''
c1 = c1 + ENGINE_FACE_BLOCK

# ====================================================================
# CELL 2 (setup: bundle 復元 + モデルコピー) — Z-Image cell2 を変換
# ====================================================================
c2 = Z2
c2 = repl_all(c2, 'comfyui_bundle.tar.zst', 'unified_bridge_bundle.tar.zst')
c2 = repl_all(c2, '/content/ComfyUI', UNI)
c2 = repl_all(c2, 'synbai_comfyui_setup.ipynb', 'synbai_discord_bridge_unified_setup.ipynb')
# bundle 展開先を統合ルートに（setup は -C UNIFIED_ROOT ComfyUI で固めるので /content/synbai_unified/ へ展開）
c2 = repl_once(c2,
               "rc = subprocess.run(['tar', '--zstd', '-xf', bundle_path, '-C', '/content/']).returncode",
               "os.makedirs('/content/synbai_unified', exist_ok=True)\n"
               "rc = subprocess.run(['tar', '--zstd', '-xf', bundle_path, '-C', '/content/synbai_unified/']).returncode")

# ====================================================================
# CELL 3 (ComfyUI 起動) — Z-Image cell3 を変換 + cors
# ====================================================================
c3 = Z3
c3 = repl_all(c3, '%cd /content/ComfyUI', f'%cd {UNI}')
c3 = repl_all(c3, '/content/ComfyUI', UNI)
c3 = repl_all(c3, '/content/comfyui_discord.log', '/content/comfyui_unified.log')
c3 = repl_once(c3,
               "    '--listen', '127.0.0.1',\n    '--port', str(COMFY_PORT),\n] + vram_args",
               "    '--listen', '127.0.0.1',\n    '--port', str(COMFY_PORT),\n    '--enable-cors-header', '*',\n] + vram_args")

# ====================================================================
# CELL 4 (WF builders) — Z-Image cell4 を変換 + 顔 LoRA 配線
# ====================================================================
c4 = Z4
c4 = repl_all(c4, '/content/ComfyUI', UNI)
# T1: _make_yahuoku_wf に face_lora 引数（R1-R4 で control_image 追加済み → その後に face_lora を足す）
c4 = repl_once(c4,
               'def _make_yahuoku_wf(variant: int, costume: str, pose: str, *, tuning: dict = None, scene_type: str = "solo", control_image=None)',
               'def _make_yahuoku_wf(variant: int, costume: str, pose: str, *, tuning: dict = None, scene_type: str = "solo", control_image=None, face_lora: dict = None)')
# T3: _inject_trigger 署名 — R1-R4 で scene_type + face_trigger 追加済み → 変換不要（no-op）
# T3b: _inject_trigger 本体 — R1-R4 で list() + face_trigger ロジック追加済み → 変換不要（no-op）
# T5: variant3 subject 強制 prepend を顔選択に同期
c4 = repl_once(c4,
               "        if variant == 3 and not _subj.startswith('jp_idol_kira,'):\n            _subj = 'jp_idol_kira, ' + _subj\n",
               "        _face_tok = (face_lora.get('trigger') if face_lora else None) or ('jp_idol_kira,' if variant == 3 else None)\n"
               "        if _face_tok and not _subj.startswith(_face_tok):\n            _subj = _face_tok + ' ' + _subj\n")
# T4: _inject_trigger 呼び出しに face_trigger（R1-R4 で scene_type 追加済み → その後に face_trigger を足す）
c4 = repl_once(c4,
               '    prefix = _inject_trigger(prefix, variant, scene_type)\n',
               "    prefix = _inject_trigger(prefix, variant, scene_type, face_trigger=(face_lora.get('trigger') if face_lora else None))\n")
# T2: lora33 のファイルを顔選択で差し替え
c4 = repl_once(c4,
               "    lora33 = ('jp_idol_kira01_epoch_1.safetensors' if variant == 3\n              else 'ARWD4NWVYN3X92W0YH5G7RWQS0.safetensors')\n",
               "    lora33 = ('jp_idol_kira01_epoch_1.safetensors' if variant == 3\n              else 'ARWD4NWVYN3X92W0YH5G7RWQS0.safetensors')\n"
               "    if face_lora and face_lora.get('file'):\n        lora33 = face_lora['file']\n")

# ====================================================================
# CELL 5 (chat/pipeline) — Z-Image cell5 を変換 + 顔配線
# ====================================================================
c5 = Z5
c5 = repl_all(c5, '/content/ComfyUI', UNI)
# generate_yahuoku の本体 _make_yahuoku_wf 呼び出しに顔 LoRA を渡す（R1-R4 で tuning + control_image 追加済み → face_lora を末尾に足す）
c5 = repl_once(c5,
               'wf = _make_yahuoku_wf(variant, costume, pose, scene_type=scene_type,\n'
               '                              tuning=_eff, control_image=_get_pose(channel_id))',
               "wf = _make_yahuoku_wf(variant, costume, pose, scene_type=scene_type,\n"
               "                              tuning=_eff, control_image=_get_pose(channel_id),\n"
               "                              face_lora=_engine_face_lora(channel_id, 'z_image'))")

# 【2026-06-13】会話コヒーレンス（Z-Image）: 質問に答える・捏造禁止・生成は指示時のみ・提案は控えめ
c5 = repl_once(c5,
    "    'yahuoku2/3 ワークフローで ComfyUI 画像を生成します。\\n'\n    '\\n'\n    '\\n'\n",
    "    'yahuoku2/3 ワークフローで ComfyUI 画像を生成します。\\n'\n    '\\n'\n    '\\n'\n"
    "    '【会話の鉄則（最優先・必読）】\\n'\n"
    "    '・ユーザーの今の発話を最優先で処理する。質問（〜できる？/どう？等）には提案で流さず、まず直接答える。\\n'\n"
    "    '・生成していない画像を「できました」「良く出てる」等と絶対に言わない（捏造禁止）。実際に生成して結果が返ったときだけ感想を言う。\\n'\n"
    "    '・画像生成は明確な生成指示（「○○で1枚」等）のときだけ。雑談・質問では generate_yahuoku を呼ばない。\\n'\n"
    "    '・次の提案は最大1行・控えめに。連発や選択肢列挙はしない。\\n'\n"
    "    '\\n'\n")

# ====================================================================
# CELL 6 (HiDream エンジン注入) — H4 + H5 infra + _reply_image、_hd リネーム
# ====================================================================
# H5 をアンカーでスライス
_anchor_chok = 'def _ch_ok(itx: discord.Interaction) -> bool:'
_anchor_reply = 'async def _reply_image(channel, result: dict, label: str):'
_anchor_onmsg = '# ── on_message'
assert _anchor_chok in H5 and _anchor_reply in H5 and _anchor_onmsg in H5
H5_infra = H5[:H5.index(_anchor_chok)]
H5_reply = H5[H5.index(_anchor_reply):H5.index(_anchor_onmsg)]

# 4 スラッシュ(generate/free/lora_add/lora_clear)ブロックを抽出（cell7 へ移設）
_anchor_gen = '@tree.command(name="generate"'
_anchor_q   = '@tree.command(name="queue"'
assert _anchor_gen in H5 and _anchor_q in H5
H5_cmds = H5[H5.index(_anchor_gen):H5.index(_anchor_q)]

HID_ENGINE = H4 + '\n\n# ── HiDream 会話インフラ（infra のみ。bot/on_message は統合側に一本化）──\n' + H5_infra + '\n# ── HiDream 画像返信 ──\n' + H5_reply

# 衝突回避リネーム（HiDream 由来テキスト全体に適用）
RENAMES = [
    ('_submit_workflow', '_submit_workflow_hd'),
    ('_wait_for_completion_image', '_wait_for_completion_image_hd'),
    ('_drive_share_link', '_drive_share_link_hd'),
    ('claude_refine_prompt', 'claude_refine_prompt_hd'),
    ('_load_learned_examples', '_load_learned_examples_hd'),
    ('_save_learned_examples', '_save_learned_examples_hd'),
    ('_good_examples', '_good_examples_hd'),
    ('_LEARN_JSON_PATH', '_LEARN_JSON_PATH_HD'),
    ('_init_learn_path', '_init_learn_path_hd'),
    ('add_good_example', 'add_good_example_hd'),
    ('_format_distilled_for_injection', '_format_distilled_for_injection_hd'),
    ('_distilled_knowledge', '_distilled_knowledge_hd'),
    ('_DISTILL_JSON_PATH', '_DISTILL_JSON_PATH_HD'),
    ('_init_distill_path', '_init_distill_path_hd'),
    ('_load_distilled', '_load_distilled_hd'),
    ('_save_distilled', '_save_distilled_hd'),
    ('distill_learned_examples', 'distill_learned_examples_hd'),
    ('_reply_image', '_reply_image_hd'),
]

def apply_renames(t):
    for a, b in RENAMES:
        t = t.replace(a, b)
    return t

HID_ENGINE = apply_renames(HID_ENGINE)
H5_cmds    = apply_renames(H5_cmds)
# HiDream の旧パスを統合パスへ
HID_ENGINE = HID_ENGINE.replace('/content/synbai_hidream/ComfyUI', UNI).replace('/content/synbai_hidream', '/content/synbai_unified')
H5_cmds    = H5_cmds.replace('/content/synbai_hidream/ComfyUI', UNI).replace('/content/synbai_hidream', '/content/synbai_unified')

# 【bugfix 2026-06-12】_execute_tool_hd の generate ループを try/except 化。
# 生成失敗時 generate_image_discord は例外→従来は error 文字列が握り潰され「⏳の後沈黙」。
# 各画像生成を try で囲み、失敗を必ず Discord に出す（真因＝モデル未配置/ノード欠落 が見える）。
HID_ENGINE = repl_once(HID_ENGINE,
    "            for _gi in range(_count):\n"
    "                _res = await asyncio.to_thread(\n"
    "                    generate_image_discord, _prompt, scene_type=_scene\n"
    "                )\n"
    "                await _reply_image_hd(channel, _res, f'hd [{_gi+1}/{_count}]')\n"
    "                # 成功例を自動記録\n"
    "                add_good_example_hd(_prompt, _scene)\n",
    "            for _gi in range(_count):\n"
    "                try:\n"
    "                    _res = await asyncio.to_thread(\n"
    "                        generate_image_discord, _prompt, scene_type=_scene\n"
    "                    )\n"
    "                    await _reply_image_hd(channel, _res, f'hd [{_gi+1}/{_count}]')\n"
    "                    add_good_example_hd(_prompt, _scene)  # 成功例を自動記録\n"
    "                except Exception as _gen_err_hd:\n"
    "                    import traceback as _tb_hd\n"
    "                    print(_tb_hd.format_exc(), flush=True)\n"
    "                    await channel.send(f'❌ HiDream 生成失敗 [{_gi+1}/{_count}]: {str(_gen_err_hd)[:400]}')\n")

# 【bugfix 2026-06-12 #3】「画像ファイルがありません」の根因:
#   ComfyUI は cell3 で --output-directory {OUTPUT_BASE}/{today} (=output_dir) で起動するが、
#   HiDream の wait 関数は OUTPUT_BASE(=/today 抜け) でパスを組むため画像が見つからない。
#   Z-Image(cell5) と同じく output_dir を使う（fullpath が無い ComfyUI 向けフォールバック）。
HID_ENGINE = repl_once(HID_ENGINE,
    '                                return f"{OUTPUT_BASE}/{_sub}/{_file}" if _sub else f"{OUTPUT_BASE}/{_file}"',
    '                                return f"{output_dir}/{_sub}/{_file}" if _sub else f"{output_dir}/{_file}"')

# 【bugfix 2026-06-12 #4】会話で generate_hidream が呼ばれない根因:
#   Hermes が tool_call を <tool_call> タグ無しの生 JSON で出力 → パーサが拾えず生成されない（実機確認）。
#   ① パーサにタグ無し JSON フォールバック ② 本文から生 JSON を除去 ③ few-shot 強化（必ずタグ＋即生成・提案禁止）。
_PARSE_OLD_HD = """    if not calls:
        for m in _TOOL_CALL_OPEN_RE_HD.finditer(text or ''):
            _try_parse_one_hd(m.group(1), calls, errors, hint='open-tag fallback')
            if calls:
                break
    return calls, errors"""
_PARSE_NEW_HD = """    if not calls:
        for m in _TOOL_CALL_OPEN_RE_HD.finditer(text or ''):
            _try_parse_one_hd(m.group(1), calls, errors, hint='open-tag fallback')
            if calls:
                break
    if not calls:
        _bt = text or ''
        _bi = _bt.find('{')
        if _bi != -1 and '"name"' in _bt[_bi:] and '"arguments"' in _bt[_bi:]:
            _try_parse_one_hd(_bt[_bi:], calls, errors, hint='bare-json fallback')
    return calls, errors"""
HID_ENGINE = repl_once(HID_ENGINE, _PARSE_OLD_HD, _PARSE_NEW_HD)

_STRIP_OLD_HD = """def _strip_tool_calls_hd(text: str) -> str:
    return _TOOL_CALL_RE_HD.sub('', text or '').strip()"""
_STRIP_NEW_HD = """def _strip_tool_calls_hd(text: str) -> str:
    t = _TOOL_CALL_RE_HD.sub('', text or '')
    _i = t.find('{')
    if _i != -1 and '"name"' in t[_i:] and '"arguments"' in t[_i:]:
        t = t[:_i]
    return t.strip()"""
HID_ENGINE = repl_once(HID_ENGINE, _STRIP_OLD_HD, _STRIP_NEW_HD)

_FEWSHOT_OLD_HD = r'''        "do NOT present A/B/C proposals — immediately call generate_hidream\n"
        "max count=50 per call\n\n"'''
_FEWSHOT_NEW_HD = r'''        "do NOT present A/B/C proposals — immediately call generate_hidream\n"
        "CRITICAL: you MUST wrap every tool call in <tool_call> and </tool_call> tags exactly as shown. NEVER output the raw JSON without the tags. NEVER present options or ask the user to choose — pick ONE concept yourself and immediately call generate_hidream.\n"
        "max count=50 per call\n\n"'''
HID_ENGINE = repl_once(HID_ENGINE, _FEWSHOT_OLD_HD, _FEWSHOT_NEW_HD)

# 【2026-06-13】HiDream に顔/LoRA のチャンネル別選択 + トリガー注入を配線。
# generate_image_discord に face_lora 引数（file を LoRA チェーン先頭へ + trigger をプロンプト注入）。
HID_ENGINE = repl_once(HID_ENGINE,
    "    scene_type: str = 'solo',\n) -> dict:",
    "    scene_type: str = 'solo',\n    face_lora: dict = None,\n) -> dict:")
HID_ENGINE = repl_once(HID_ENGINE,
    "    _use_loras = loras if loras is not None else list(_session_loras)\n"
    "    # デフォルト顔 LoRA が設定されていて未追加なら先頭に追加\n"
    "    if _DEFAULT_FACE_LORA:",
    "    if face_lora and face_lora.get('trigger'):\n"
    "        prompt = face_lora['trigger'] + ' ' + prompt\n"
    "    _use_loras = loras if loras is not None else list(_session_loras)\n"
    "    if face_lora and face_lora.get('file'):\n"
    "        _fl_n = [l.get('name') for l in _use_loras]\n"
    "        if face_lora['file'] not in _fl_n and len(_use_loras) < 3:\n"
    "            _fl_s = face_lora.get('strength', 0.8)\n"
    "            _use_loras = [{'name': face_lora['file'], 'strength': _fl_s, 'strength_clip': _fl_s}] + _use_loras\n"
    "    # デフォルト顔 LoRA が設定されていて未追加なら先頭に追加\n"
    "    if _DEFAULT_FACE_LORA:")
# _execute_tool_hd の generate で channel の選択 LoRA を解決して渡す
HID_ENGINE = repl_once(HID_ENGINE,
    "                    _res = await asyncio.to_thread(\n"
    "                        generate_image_discord, _prompt, scene_type=_scene\n"
    "                    )",
    "                    _res = await asyncio.to_thread(\n"
    "                        generate_image_discord, _prompt, scene_type=_scene,\n"
    "                        face_lora=_engine_face_lora(channel_id, 'hidream')\n"
    "                    )")

# 【2026-06-13】会話コヒーレンス（HiDream）: 質問に答える・捏造禁止・生成は指示時のみ・提案は控えめ
HID_ENGINE = repl_once(HID_ENGINE,
    "    'HiDream-I1 Dev FP8 で画像を生成します。\\n'\n    '\\n'\n",
    "    'HiDream-I1 Dev FP8 で画像を生成します。\\n'\n    '\\n'\n"
    "    '【会話の鉄則（最優先・必読）】\\n'\n"
    "    '・ユーザーの今の発話を最優先で処理する。質問（〜できる？/どう？等）には提案で流さず、まず直接答える。\\n'\n"
    "    '・生成していない画像を「できました」「良く出てる」等と絶対に言わない（捏造禁止）。実際に生成して結果が返ったときだけ感想を言う。\\n'\n"
    "    '・画像生成は明確な生成指示（「○○で1枚」等）のときだけ。雑談・質問では generate_hidream を呼ばない。\\n'\n"
    "    '・次の提案は最大1行・控えめに。連発や選択肢列挙はしない。\\n'\n"
    "    '\\n'\n")

# 【2026-06-19】HiDream chat_turn の _full_system にも自動ビジュアル蒸留 + 市場リサーチを注入
HID_ENGINE = repl_once(HID_ENGINE,
    "            _full_system = (_CHAT_SYSTEM_HD\n"
    "                            + (_distill_inject_hd if _distill_inject_hd else '')\n"
    "                            + (_learn_inject_hd   if _learn_inject_hd   else '')\n"
    "                            + extra_system)",
    "            _visual_distill_inject = _format_visual_distilled_for_injection()\n"
    "            _market_inject = _format_market_for_injection()\n"
    "            _full_system = (_CHAT_SYSTEM_HD\n"
    "                            + (_distill_inject_hd if _distill_inject_hd else '')\n"
    "                            + (_learn_inject_hd   if _learn_inject_hd   else '')\n"
    "                            + (_visual_distill_inject if _visual_distill_inject else '')\n"
    "                            + (_market_inject if _market_inject else '')\n"
    "                            + extra_system)")

# user 顔 LoRA を Drive → models/loras にコピー + USER_LORAS 構築（hd の _copy_user_loras 相当）
HID_TAIL = r'''

# ── user 顔 LoRA を Drive(USER_LORA_DIR) → models/loras にコピー + USER_LORAS 一覧 ──
import os as _os_ul, shutil as _sh_ul
USER_LORAS = []
try:
    _dst_lora = f'{COMFY_DIR}/models/loras'
    _os_ul.makedirs(_dst_lora, exist_ok=True)
    if _os_ul.path.isdir(USER_LORA_DIR):
        for _f in _os_ul.listdir(USER_LORA_DIR):
            if _f.endswith('.safetensors') and "'" not in _f:
                _d = f'{_dst_lora}/{_f}'
                if not _os_ul.path.exists(_d):
                    _sh_ul.copy2(f'{USER_LORA_DIR}/{_f}', _d)
    if _os_ul.path.isdir(_dst_lora):
        USER_LORAS = [f for f in _os_ul.listdir(_dst_lora) if f.endswith('.safetensors') and "'" not in f]
except Exception as _e_ul:
    print(f'⚠️ user LoRA copy/list: {_e_ul}')
print(f'🎨 HiDream エンジン準備完了 / 利用可能 LoRA: {len(USER_LORAS)} 件')
'''
HID_ENGINE = '# ════════ HiDream エンジン（注入） ════════\n' + HID_ENGINE + HID_TAIL

# ====================================================================
# CELL 7 (診断) — Z-Image cell6
# ====================================================================
c_diag = Z6
c_diag = repl_all(c_diag, '/content/ComfyUI', UNI)
c_diag = repl_all(c_diag, '/content/comfyui_discord.log', '/content/comfyui_unified.log')

# ====================================================================
# CELL 8 (bot) — Z-Image cell7 を変換 + /engine /face /face_list + 移設HiDreamコマンド + ルーティング
# ====================================================================
c8 = Z7
c8 = repl_all(c8, '/content/ComfyUI', UNI)
c8 = repl_all(c8, '/content/comfyui_discord.log', '/content/comfyui_unified.log')
# on_message ルーティング（エンジン別 chat_turn）— R1-R4 で message.content→_text に変更済み
# base は既に try: async with message.channel.typing(): で囲んでいるので、内側の await 行だけ差し替え
c8 = repl_once(c8,
               '            await chat_turn(_text, message.channel, message.channel.id)',
               '            if _resolve_engine(message.channel.id) == \'hidream\':\n'
               '                await chat_turn_hidream(_text, message.channel, message.channel.id)\n'
               '            else:\n'
               '                await chat_turn(_text, message.channel, message.channel.id)')

NEW_COMMANDS = r'''

# ════════ 統合: エンジン切替 / 顔 LoRA / 移設 HiDream コマンド ════════
@tree.command(name='engine', description='画像エンジンを切り替える (z_image / hidream)', guild=_GUILD)
@app_commands.choices(engine=[
    app_commands.Choice(name='Z-Image Turbo (yahuoku)', value='z_image'),
    app_commands.Choice(name='HiDream-I1 Dev', value='hidream'),
])
async def cmd_engine(itx: discord.Interaction, engine: app_commands.Choice[str]):
    if not _ch_ok(itx):
        return await itx.response.send_message('このチャンネルでは使えません', ephemeral=True)
    _engine_by_channel[itx.channel_id] = engine.value
    # 切替時は会話履歴を clear（旧エンジンの tool_call 残骸対策）
    try: _get_history(itx.channel_id).clear()
    except Exception: pass
    try: _get_history_hd(itx.channel_id).clear()
    except Exception: pass
    await itx.response.send_message(f'🎨 エンジン切替: {engine.name}（このチャンネルのみ）', ephemeral=True)


@tree.command(name='lora', description='LoRA をファイル名で選ぶ（現在のエンジン用）', guild=_GUILD)
@app_commands.describe(name='LoRA ファイル名 or 一部（/lora_list で一覧）', strength='強度 0.1〜1.5（既定 0.8）')
async def cmd_lora(itx: discord.Interaction, name: str, strength: float = 0.8):
    if not _ch_ok(itx):
        return await itx.response.send_message('このチャンネルでは使えません', ephemeral=True)
    eng = _resolve_engine(itx.channel_id)
    _file, _cands = _match_lora_file(name)
    if not _file:
        _list = '、'.join(_cands[:30]) if _cands else '(loras フォルダに .safetensors がありません)'
        return await itx.response.send_message(f'⚠️ LoRA「{name}」が見つかりません。候補: {_list}', ephemeral=True)
    _s = max(0.1, min(1.5, float(strength)))
    _set_channel_lora(itx.channel_id, eng, _file, _s)
    _trg = _resolve_lora_trigger(_file)
    _tmsg = f'（トリガー {_trg} 自動注入）' if _trg else '（トリガー登録なし）'
    await itx.response.send_message(f'🎭 [{eng}] LoRA = {_file} 強度{_s}{_tmsg}', ephemeral=True)


@tree.command(name='lora_list', description='loras フォルダの利用可能 LoRA 一覧', guild=_GUILD)
async def cmd_lora_list(itx: discord.Interaction):
    if not _ch_ok(itx):
        return await itx.response.send_message('このチャンネルでは使えません', ephemeral=True)
    eng = _resolve_engine(itx.channel_id)
    _files = _list_lora_files()
    _cur = _get_channel_lora(itx.channel_id, eng)
    _curtxt = f"{_cur['file']} (強度{_cur['strength']})" if _cur else '(なし)'
    _lines = []
    for _f in _files:
        _tg = _resolve_lora_trigger(_f)
        _lines.append('• ' + _f + ('  ←trigger:' + _tg if _tg else ''))
    _body = '\\n'.join(_lines) if _lines else '(loras フォルダが空)'
    await itx.response.send_message(f'🎭 [{eng}] 利用可能 LoRA:\\n{_body}\\n\\n現在: {_curtxt}', ephemeral=True)


# ── 移設: HiDream 専用スラッシュ(generate/free/lora_add/lora_clear) ──
''' + H5_cmds + '\n'

# _ch_ok 定義の直後に新コマンド群を挿入
ANCHOR_CHOK_Z = 'def _ch_ok(itx: discord.Interaction) -> bool:\n    return itx.channel_id in DISCORD_CHANNEL_IDS\n'
assert ANCHOR_CHOK_Z in c8, '_ch_ok アンカーが cell8 に無い'
c8 = c8.replace(ANCHOR_CHOK_Z, ANCHOR_CHOK_Z + NEW_COMMANDS, 1)

# ====================================================================
# ノート組み立て + 検証
# ====================================================================
def code_cell(src):
    return {"cell_type": "code", "metadata": {}, "execution_count": None,
            "outputs": [], "source": src.splitlines(keepends=True)}

def md_cell(src):
    return {"cell_type": "markdown", "metadata": {}, "source": src.splitlines(keepends=True)}

cells_src = [c1, c2, c3, c4, c5, HID_ENGINE, c_diag, c8]
nb = {
    "cells": [md_cell(CELL0)] + [code_cell(s) for s in cells_src],
    "metadata": {
        "accelerator": "GPU",
        "colab": {"provenance": [], "gpuType": "L4"},
        "kernelspec": {"display_name": "Python 3", "name": "python3"},
        "language_info": {"name": "python"},
    },
    "nbformat": 4,
    "nbformat_minor": 0,
}

# 構文検証（top-level await 許可）。IPython マジック行(!/%)は検証用に pass へ読み替え。
def _strip_magics(src):
    out = []
    for ln in src.split('\n'):
        st = ln.lstrip()
        indent = ln[:len(ln) - len(st)]
        if st.startswith('!') or st.startswith('%'):
            out.append(indent + 'pass  # magic')
        else:
            out.append(ln)
    return '\n'.join(out)

def _check(src, tag):
    compile(_strip_magics(src), tag, 'exec', flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)

for i, c in enumerate(nb['cells']):
    if c['cell_type'] == 'code':
        _check(''.join(c['source']), f'<cell{i}>')

with open(OUT, 'w', encoding='utf-8') as f:
    json.dump(nb, f, ensure_ascii=False, indent=1)

# 二重確認
nb2 = json.load(open(OUT, encoding='utf-8'))
for i, c in enumerate(nb2['cells']):
    if c['cell_type'] == 'code':
        _check(''.join(c['source']), f'<v{i}>')
print(f'OK: {OUT} 生成・構文検証完了（{len(nb2["cells"])} cells）')
