# -*- coding: utf-8 -*-
"""synbai_discord_bridge_unified.ipynb を生成するジェネレータ（真実のソース）。

Z-Image Turbo bridge をベースに Krea2 Turbo エンジンを注入し、チャンネル別にエンジン切替できる
統合 Discord Bridge を生成する。

設計（ルーティング方式・バグ最小）:
- 91KB の Z-Image 会話エンジン chat_turn は書き換えない。Krea2 の chat_turn_krea2 も温存し、
  on_message で _resolve_engine により振り分ける。
- Krea2 エンジンは self-contained な関数群を 1 セルに直接記述。bot/tree/on_message は
  Z-Image 側に一本化。Krea2 の 2 スラッシュ(/generate /free)は統合 tree に移設。
- LoRA はエンジン別レジストリ LORA_TRIGGERS + チャンネル別 state。/lora /lora_list /engine を追加。
  Z-Image は generate_yahuoku→_make_yahuoku_wf→_inject_trigger に face_lora を配線（file+trigger 同期）。

このノートは直接編集せずこのスクリプトを編集して再生成する。
出力後、各 code cell を PyCF_ALLOW_TOP_LEVEL_AWAIT で compile 検証する。
"""
import json, ast

OUT = 'synbai_discord_bridge_unified.ipynb'
ZSRC = 'synbai_discord_bridge.ipynb'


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

Z1, Z2, Z3, Z4, Z5, Z6, Z7 = (cell_src(z, i) for i in range(1, 8))

UNI = '/content/synbai_unified/ComfyUI'

# ====================================================================
# CELL 0 (markdown)
# ====================================================================
CELL0 = """# SYNBAI 統合 Discord Bridge — Z-Image Turbo × Krea2 Turbo

> **1 本のノートで 2 つの画像エンジンをチャンネル別に切り替え**て使う Discord bridge。
> Z-Image Turbo（yahuoku）と Krea2 Turbo を `/engine` で使い分け、LoRA は `/lora` でファイル名選択。

## 注意
- **L4 GPU 専用**（Krea2 Turbo + Z-Image で L4 24GB がほぼ満杯）。**8188 ポート排他**（他 bridge と同時起動不可）。
- 専用 bundle/Drive: `unified_bridge_bundle.tar.zst` / `synbai/unified_bridge/` / `/content/synbai_unified/ComfyUI`。
- **初回は `synbai_discord_bridge_unified_setup.ipynb` を実行**して bundle を作る。
- **COMFYUI_COMMIT は setup の注記どおり実機で両エンジン WF 成功を確認後にピン**。

## エンジン切替・LoRA
- `/engine z_image|krea2` … チャンネルの画像エンジンを切替（既定 z_image、切替時に会話履歴 clear）。
- 通常メッセージ（会話）は現エンジンの会話エンジンに自動ルーティング。
- `/lora <ファイル名> [strength]` / `/lora_list` … loras フォルダの LoRA をファイル名で選択／一覧（チャンネル・エンジン別）。`LORA_TRIGGERS` に登録された LoRA は生成時にトリガー語を自動注入。
- Z-Image: `/lora_set` 等は従来どおり。Krea2: `/generate /free`。

## Discord Bot 設定
- Developer Portal → 対象アプリ → Bot → Privileged Gateway Intents → **Message Content Intent を ON**。
- OFF のままだと Discord 接続時に privileged intents エラーで停止します（会話モードが `message.content` を読むため必須）。
- Portal を変更できない場合は、セル1 の `ENABLE_DISCORD_CHAT_MODE = False` にすると **/コマンドのみ**で起動できます。

## 手順（毎回）
1. ランタイムを L4 に設定 → セル 1〜7 を上から実行
2. `✅ logged in` 表示後、Discord で会話 or スラッシュコマンド
"""

# ====================================================================
# CELL 1 (config) — Z-Image cell1 を変換 + エンジン/LoRA レジストリ追記
# ====================================================================
c1 = Z1
c1 = repl_once(c1, '# ★ synbai_comfyui_setup.ipynb のセル1 と DRIVE 設定を同じ値にすること ★',
               '# ★ synbai_discord_bridge_unified_setup.ipynb のセル1 と DRIVE 設定を同じ値にすること ★')
c1 = repl_once(c1, 'PROJECT_DIR       = "SYNBAI_ComfyUI"   # 既存ノートと同じ値にする',
               'PROJECT_DIR       = "synbai/unified_bridge"   # 統合 setup と同じ値にする')
c1 = repl_all(c1, '/content/ComfyUI', UNI)
# 【2026-06-14】ellipse_scale は base R1-R4 パッチで 0.70 に縮小済み → override 不要

ENGINE_FACE_BLOCK = r'''

# === 追加: ローカル ComfyUI / LoRA / bundle ===
COMFY_DIR     = "/content/synbai_unified/ComfyUI"
USER_LORA_DIR = f"{DRIVE_BASE}/loras"        # LoRA をここに置く（/lora でファイル名選択、トリガーは LORA_TRIGGERS）
BUNDLE_NAME   = "unified_bridge_bundle.tar.zst"
# 後方互換（単数チャンネル参照が来ても NameError にしない）
DISCORD_CHANNEL_ID = sorted(DISCORD_CHANNEL_IDS)[0]

# === エンジン切替（チャンネル別・揮発） ===
_ENGINE_REGISTRY = {'z_image': {'label': 'Z-Image Turbo'}, 'krea2': {'label': 'Krea2 Turbo'}}
_DEFAULT_ENGINE  = 'krea2'   # 既定エンジン（ユーザー要望 2026-06-30）。/engine で切替可
_engine_by_channel = {}                       # channel_id -> 'z_image' | 'krea2'
def _resolve_engine(channel_id):
    return _engine_by_channel.get(channel_id, _DEFAULT_ENGINE)

# === キャラ IP モード（連載キャラの固定運用・2026-07-02）===
# 別の顔を並行で立てない（資産分散）方針。1 キャラ = 設定を固定し、
# 全生成を「そのキャラの日常の 1 シーン」として量産する。ここはユーザーが自由に編集する。
# appearance_canon_en は Vol.0 テスト生成で顔/体型が固まってから英語で追記（空なら注入しない）。
# 顔 LoRA は /chara では自動セットしない（2026-07-03 ユーザー指示）→ /lora で手動選択する。
CHARACTER_PROFILES = {
    'kira': {
        'name': 'きら',
        'age': 22,
        'job': 'カフェ店員（平日）',
        'personality': '人懐っこい甘えん坊で押しに弱い。最近は地雷系ファッションに憧れて休日は系統がブレる。一人暮らし 1K。',
        'appearance_canon_en': '',   # 例: 'slim petite build, small breasts, black inner-curl bob with blunt bangs'（空なら注入しない）
        'krea2_age': 22,
        'series_title': '日常グラビア',
    },
}
_character_by_channel = {}   # channel_id -> CHARACTER_PROFILES のキー（揮発・チャンネル別）
_series_vol_by_channel = {}  # channel_id -> 連載の巻数 int（揮発・/vol で手動更新）

# === LoRA トリガーマップ（既知 LoRA のトリガー語。選択時にプロンプトへ自動注入）===
# キー = loras フォルダの .safetensors ファイル名 / 値 = トリガー語（末尾カンマ推奨）。
# z_image の顔 LoRA は <Prompt Start> 直後（zitpussy/anus は常に維持）、krea2 はプロンプト先頭に注入。
# トリガー不要な LoRA は登録不要（ファイル名で選ぶだけ）。
LORA_TRIGGERS = {
    'ARWD4NWVYN3X92W0YH5G7RWQS0.safetensors': 'DISUKE,',
    'jp_idol_kira01_epoch_1.safetensors':     'jp_idol_kira,',
    'kira-krea2-face.safetensors':            'kira_krea2,',
}
_LORA_DIR_LOCAL = f"{COMFY_DIR}/models/loras"
_lora_by_channel = {}   # channel_id -> {engine: {'file': str, 'strength': float}}（揮発・エンジン別）

def _resolve_lora_trigger(filename):
    if not filename:
        return None
    _base = str(filename).rsplit('/', 1)[-1]   # krea2/ 等のディレクトリプレフィックスを除去して照合
    if _base in LORA_TRIGGERS:
        return LORA_TRIGGERS[_base]
    _stem = _base.rsplit('.', 1)[0].lower()
    for _k, _v in LORA_TRIGGERS.items():
        if _k.rsplit('.', 1)[0].lower() == _stem:
            return _v
    return None

def _list_lora_files(engine=None):
    """エンジン別 LoRA 一覧。krea2 は loras/krea2/ を走査し 'krea2/' プレフィックス付きで返す
    （ComfyUI の lora_name は models/loras/ からの相対パスのため）。z_image は loras/ 直下。"""
    import os as _os_l
    if engine == 'krea2':
        _dir = _os_l.path.join(_LORA_DIR_LOCAL, 'krea2')
        _pfx = 'krea2/'
    else:
        _dir = _LORA_DIR_LOCAL
        _pfx = ''
    try:
        return sorted(_pfx + f for f in _os_l.listdir(_dir)
                      if f.endswith('.safetensors') and "'" not in f)
    except Exception:
        return []

def _match_lora_file(name, engine=None):
    """ユーザーが言う LoRA 名から実ファイル名を解決。完全/stem 一致 > 部分一致(最短)。戻り (file|None, 候補list)。
    krea2 はサブフォルダのため basename での一致も許容する。"""
    if not name:
        return None, []
    _files = _list_lora_files(engine)
    _n = str(name).strip().lower()
    for _f in _files:
        _fl = _f.lower()
        _bl = _f.rsplit('/', 1)[-1].lower()   # プレフィックス除去後の basename
        if _fl == _n or _f.rsplit('.', 1)[0].lower() == _n or _bl == _n or _bl.rsplit('.', 1)[0] == _n:
            return _f, []
    _cands = [_f for _f in _files if _n in _f.lower()]
    if len(_cands) == 1:
        return _cands[0], []
    if len(_cands) > 1:
        return min(_cands, key=len), _cands
    return None, _files

def _set_channel_lora(channel_id, engine, filename, strength=0.8):
    _lora_by_channel.setdefault(channel_id, {})[engine] = {'file': filename, 'strength': float(strength)}
    _msd = globals().get('_mark_session_dirty')   # cell5 定義 → guard 付きで dirty（Colab 再起動で LoRA 選択が消えないよう永続化）
    if _msd:
        _msd()

def _get_channel_lora(channel_id, engine):
    return _lora_by_channel.get(channel_id, {}).get(engine)

def _engine_face_lora(channel_id, engine):
    """生成に渡す LoRA dict（file + trigger + strength）。未選択なら None。"""
    sel = _get_channel_lora(channel_id, engine)
    if sel:
        return {'file': sel['file'], 'trigger': _resolve_lora_trigger(sel['file']),
                'strength': sel.get('strength', 0.8)}
    return None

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
               "rc = subprocess.run(['tar', '--zstd', '-xf', bundle_path, '-C', '/content/synbai_unified/']).returncode\n"
               "# ── ConditioningKrea2Rebalance 既知バグを bundle 展開直後に self-heal（古い bundle 対策） ──\n"
               "# main() が scale_conditioning(..., per_layer_weights=plw) を呼ぶが定義は weights= ＝node 6 が必ず TypeError。\n"
               "# 古い bundle が patch 前の壊れた版を含んでいても、毎起動でコール側を weights= に直す（冪等・正しければ no-op）。\n"
               "_rebal_py = '/content/synbai_unified/ComfyUI/custom_nodes/ComfyUI-ConditioningKrea2Rebalance/conditioning_rebalance.py'\n"
               "if os.path.exists(_rebal_py):\n"
               "    _rsrc = open(_rebal_py, encoding='utf-8').read()\n"
               "    _rfix = _rsrc.replace('per_layer_weights=plw', 'weights=plw')\n"
               "    if _rfix != _rsrc:\n"
               "        open(_rebal_py, 'w', encoding='utf-8').write(_rfix)\n"
               "        print('\\U0001f527 ConditioningKrea2Rebalance: per_layer_weights=plw \\u2192 weights=plw に修正（bundle self-heal）')")
# Fix A: MODEL_SUBDIRS に model_patches を追加（ControlNet union ファイルのコピーに必要）
c2 = repl_once(c2,
               "MODEL_SUBDIRS = ['diffusion_models', 'text_encoders', 'vae', 'checkpoints', 'loras', 'clip']",
               "MODEL_SUBDIRS = ['diffusion_models', 'text_encoders', 'vae', 'checkpoints', 'loras', 'clip', 'model_patches']")
# Fix B: loras/krea2 を再帰コピー（2 階層のため MODEL_SUBDIRS では不十分、ultralytics と同パターン）
c2 = repl_once(c2,
               "_ultra_drive = f'{models_drive}/ultralytics'\n_ultra_local = f'{models_local}/ultralytics'",
               "# ── Krea2 LoRA を Drive → /content に再帰コピー ──\n"
               "_k2lora_drive = f'{models_drive}/loras/krea2'\n"
               "_k2lora_local = f'{models_local}/loras/krea2'\n"
               "if os.path.isdir(_k2lora_drive):\n"
               "    print('\\U0001f3a8 Krea2 LoRA 再帰コピー...')\n"
               "    os.makedirs(_k2lora_local, exist_ok=True)\n"
               "    shutil.copytree(_k2lora_drive, _k2lora_local, dirs_exist_ok=True)\n"
               "    _k2_count = sum(1 for f in os.listdir(_k2lora_local) if f.endswith('.safetensors'))\n"
               "    print(f'  \\u2705 Krea2 LoRA {_k2_count} 件コピー完了')\n\n"
               "_ultra_drive = f'{models_drive}/ultralytics'\n_ultra_local = f'{models_local}/ultralytics'")

# ====================================================================
# CELL 3 (ComfyUI 起動) — Z-Image cell3 を変換 + cors
# ====================================================================
c3 = Z3
c3 = repl_all(c3, '%cd /content/ComfyUI', f'%cd {UNI}')
c3 = repl_all(c3, '/content/ComfyUI', UNI)
c3 = repl_all(c3, '/content/comfyui_discord.log', '/content/comfyui_unified.log')
c3 = repl_once(c3,
               "    '--listen', '127.0.0.1',\n    '--port', str(COMFY_PORT),\n] + vram_args",
               "    '--listen', '0.0.0.0',\n    '--port', str(COMFY_PORT),\n    '--enable-cors-header', '*',\n] + vram_args")

# cloudflared → localhost.run に置換 (CLAUDE.md 準拠: *.lhr.life + threading.Event URL 同期)
# PART 1: cloudflared 定義 → localhost.run グローバル + URL regex
c3 = repl_once(c3,
    "# ── Cloudflare Tunnel（ENABLE_TUNNEL=True の場合のみ） ────────────\n"
    "_CF_VER = '2024.12.2'\n"
    "_CF_URL = f'https://github.com/cloudflare/cloudflared/releases/download/{_CF_VER}/cloudflared-linux-amd64'\n"
    "cloudflared_proc = None\n"
    "\n"
    "def _cf_version_ok():\n"
    "    if not os.path.exists('/usr/local/bin/cloudflared'):\n"
    "        return False\n"
    "    try:\n"
    "        out = subprocess.run(['/usr/local/bin/cloudflared', '--version'],\n"
    "                             capture_output=True, text=True, timeout=5).stdout\n"
    "        return _CF_VER in out\n"
    "    except Exception:\n"
    "        return False",
    "# ── localhost.run トンネル（ENABLE_TUNNEL=True の場合のみ） ────────\n"
    "_URL_RE = re.compile(r'https://[a-z0-9-]+\\.lhr\\.life')\n"
    "_ANSI_RE = re.compile(r'\\x1b\\[[0-9;]*m')\n"
    "tunnel_proc = None\n"
    "_tunnel_url = None\n"
    "_tunnel_event = threading.Event()")

# pkill cloudflared → 削除不要（ssh は同名で競合しない）が、行ごと消す
c3 = repl_once(c3,
    "subprocess.run(['pkill', '-f', r'cloudflared.*--url'], check=False)\n",
    "")

# PART 2: cloudflared 起動 → localhost.run SSH トンネル + URL 同期待ち
c3 = repl_once(c3,
    "# ── Cloudflare Tunnel（オプション） ───────────────────────────────\n"
    "if ENABLE_TUNNEL:\n"
    "    if not _cf_version_ok():\n"
    "        rc = subprocess.run(['wget', '-qO', '/usr/local/bin/cloudflared', _CF_URL]).returncode\n"
    "        if rc == 0:\n"
    "            subprocess.run(['chmod', '+x', '/usr/local/bin/cloudflared'], check=True)\n"
    "    cloudflared_proc = subprocess.Popen(\n"
    "        ['cloudflared', 'tunnel', '--url', f'http://127.0.0.1:{COMFY_PORT}'],\n"
    "        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1,\n"
    "    )\n"
    "    def _pump_cf():\n"
    "        for line in cloudflared_proc.stdout:\n"
    "            text = line.rstrip()\n"
    "            if not text:\n"
    "                continue\n"
    "            print(text, flush=True)\n"
    "            m = re.search(r'https://[a-z0-9-]+\\.trycloudflare\\.com', text)\n"
    "            if m:\n"
    '                print(f"\\n★ ComfyUI URL: {m.group(0)}")\n'
    "    threading.Thread(target=_pump_cf, daemon=True).start()\n",
    "# ── localhost.run トンネル（オプション） ──────────────────────────\n"
    "if ENABLE_TUNNEL:\n"
    "    tunnel_proc = subprocess.Popen(\n"
    "        ['ssh', '-o', 'StrictHostKeyChecking=no', '-o', 'ServerAliveInterval=60',\n"
    "         '-R', f'80:localhost:{COMFY_PORT}', 'nokey@localhost.run'],\n"
    "        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1,\n"
    "    )\n"
    "    def _pump_tunnel():\n"
    "        global _tunnel_url\n"
    "        for line in tunnel_proc.stdout:\n"
    "            text = _ANSI_RE.sub('', line.rstrip())\n"
    "            if not text:\n"
    "                continue\n"
    "            m = _URL_RE.search(text)\n"
    "            if m and _tunnel_url is None:\n"
    "                _tunnel_url = m.group(0)\n"
    "                _tunnel_event.set()\n"
    "    threading.Thread(target=_pump_tunnel, daemon=True).start()\n"
    "    _tunnel_event.wait(timeout=45)\n"
    "    if _tunnel_url:\n"
    '        print(f"\\n★ ComfyUI UI URL: {_tunnel_url}")\n'
    "    else:\n"
    "        print('⚠️  localhost.run から URL を取得できませんでした')\n")

# ====================================================================
# CELL 4 (WF builders) — Z-Image cell4 を変換 + 顔 LoRA 配線
# ====================================================================
c4 = Z4
c4 = repl_all(c4, '/content/ComfyUI', UNI)
# _NON_ZIT_PATTERNS: krea2 のみ（base 由来の旧フィルタを置換）
c4 = repl_once(c4, "_NON_ZIT_PATTERNS = ('hidream',)",
               "_NON_ZIT_PATTERNS = ('krea2',)")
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

# B17: /lora で指定した strength を node33（顔 LoRA）に反映（既定 t['lora33_strength'] を上書き）。
#      wf 構築後（return 直前）に上書きする。base には無い unified 専用の配線。
c4 = repl_once(c4,
               "    wf['43']['inputs']['images'] = _last_img\n\n    return wf",
               "    wf['43']['inputs']['images'] = _last_img\n"
               "    if face_lora and face_lora.get('strength') is not None and '33' in wf:\n"
               "        wf['33']['inputs']['strength_model'] = wf['33']['inputs']['strength_clip'] = float(face_lora['strength'])\n"
               "\n    return wf")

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

# Krea2 2-pass チューニングキーを _TUNE_RANGE に追加
c5 = repl_once(c5,
    "    'japanese_style': (0, 1),\n"
    "    'steps': (4, 24), 'detailer_steps': (4, 24),\n"
    "}\n",
    "    'japanese_style': (0, 1),\n"
    "    'steps': (4, 24), 'detailer_steps': (4, 24),\n"
    "    'krea2_2pass': (0, 1),\n"
    "    'krea2_upscale': (1.0, 2.0),\n"
    "    'krea2_pass2_denoise': (0.05, 0.5),\n"
    "    'krea2_pass2_steps': (2, 12),\n"
    "    'krea2_steps': (4, 20),\n"
    "    'krea2_youth': (0, 1),\n"
    "    'krea2_age': (18, 45),\n"
    "    'krea2_cfg': (1.0, 2.0),\n"
    "    'krea2_variance_strength': (0.0, 40.0),\n"
    "    'krea2_face_detailer': (0, 1),\n"
    "    'krea2_fd_denoise': (0.0, 0.8),\n"
    "    'krea2_fd_steps': (4, 24),\n"
    "    'krea2_hair_vae': (0, 1),\n"
    "    'krea2_hair_vae_keep2x': (0, 1),\n"
    "    'krea2_photoreal': (0, 1),\n"
    "    'krea2_realism_strength': (0.0, 1.5),\n"
    "    'krea2_igbadie_strength': (0.0, 1.5),\n"
    "    'krea2_detailer_strength': (0.0, 1.5),\n"
    "    'krea2_herpov_strength': (0.0, 1.5),\n"
    "    'krea2_nud3_strength': (0.0, 1.5),\n"
    "    'krea2_nud3_auto': (0, 1),\n"
    "    'krea2_show_prompt': (0, 1),\n"
    "}\n")

# _HEAVY_TOOLS に generate_krea2 を追加（1ターン1生成ガード対象）
c5 = repl_once(c5,
    "_HEAVY_TOOLS = {'generate_yahuoku'}",
    "_HEAVY_TOOLS = {'generate_yahuoku', 'generate_krea2'}")

# 統合 Bridge の既定会話エンジンを Grok に（ユーザー要望 2026-06-30、/model で切替可）。
# XAI_API_KEY 未設定なら _resolve_llm が hermes に graceful fallback するので安全。base 標準 bridge は hermes のまま。
c5 = repl_once(c5,
    "_DEFAULT_LLM_KEY = 'hermes'",
    "_DEFAULT_LLM_KEY = 'grok'")

# Krea2 会話履歴をセッション永続化（_chat_history_krea2 は cell6 で定義 → 保存/復元は実行時で globals 経由）。
# これが無いと Colab 再起動のたびに Krea2 だけ文脈を失い、同じ挨拶/提案を繰り返す。
c5 = repl_once(c5,
    "            'chat_history': hist,\n",
    "            'chat_history': hist,\n"
    "            'krea2_chat_history': {str(cid): _k2_pairsafe_trim(h) for cid, h in globals().get('_chat_history_krea2', {}).items()},\n")
# [K-krea2] krea2 履歴 trim をペア整合に（40 スライスの先頭が孤立 tool になり得る → 落とす。native FC で xAI 400 予防）。
c5 = repl_once(c5,
    "def _save_session_state_sync():\n",
    "def _k2_pairsafe_trim(_h):\n"
    "    _t = _h[-60:] if len(_h) > 60 else list(_h)\n"
    "    while _t and isinstance(_t[0], dict) and _t[0].get('role') == 'tool':\n"
    "        _t.pop(0)\n"
    "    return _t\n\n"
    "def _save_session_state_sync():\n")
c5 = repl_once(c5,
    "    for cid_str, hist in state.get('chat_history', {}).items():\n"
    "        try:\n"
    "            cid = int(cid_str)\n"
    "            if isinstance(hist, list) and hist:\n"
    "                _chat_history_by_channel[cid] = hist\n"
    "                summary['turns'] += len(hist)\n"
    "        except (ValueError, TypeError):\n"
    "            pass\n",
    "    for cid_str, hist in state.get('chat_history', {}).items():\n"
    "        try:\n"
    "            cid = int(cid_str)\n"
    "            if isinstance(hist, list) and hist:\n"
    "                _chat_history_by_channel[cid] = hist\n"
    "                summary['turns'] += len(hist)\n"
    "        except (ValueError, TypeError):\n"
    "            pass\n"
    "    _k2h = globals().get('_chat_history_krea2')\n"
    "    if _k2h is not None:\n"
    "        for cid_str, hist in state.get('krea2_chat_history', {}).items():\n"
    "            try:\n"
    "                cid = int(cid_str)\n"
    "                if isinstance(hist, list) and hist:\n"
    "                    _k2h[cid] = hist\n"
    "            except (ValueError, TypeError):\n"
    "                pass\n")

# [F] /engine のチャンネル別エンジンをセッション永続化（保存）。model_key の隣に engine_by_channel を追加。
c5 = repl_once(c5,
    "            'model_key': {str(k): v for k, v in _model_key_by_channel.items()},\n",
    "            'model_key': {str(k): v for k, v in _model_key_by_channel.items()},\n"
    "            'engine_by_channel': {str(k): v for k, v in globals().get('_engine_by_channel', {}).items()},\n")
# [F] /engine 復元（ロード）。model_key ロードループの直後に ('z_image','krea2') バリデーション付きで復元。
c5 = repl_once(c5,
    "    for cid_str, key in state.get('model_key', {}).items():\n"
    "        try:\n"
    "            if key in _LLM_REGISTRY:\n"
    "                _model_key_by_channel[int(cid_str)] = key\n"
    "        except (ValueError, TypeError):\n"
    "            pass\n",
    "    for cid_str, key in state.get('model_key', {}).items():\n"
    "        try:\n"
    "            if key in _LLM_REGISTRY:\n"
    "                _model_key_by_channel[int(cid_str)] = key\n"
    "        except (ValueError, TypeError):\n"
    "            pass\n"
    "    _ebc = globals().get('_engine_by_channel')\n"
    "    if _ebc is not None:\n"
    "        for cid_str, eng in state.get('engine_by_channel', {}).items():\n"
    "            try:\n"
    "                if eng in ('z_image', 'krea2'):\n"
    "                    _ebc[int(cid_str)] = eng\n"
    "            except (ValueError, TypeError):\n"
    "                pass\n")

# [キャラIP] /chara・/vol をセッション永続化（保存）。engine_by_channel の隣に追加。
c5 = repl_once(c5,
    "            'engine_by_channel': {str(k): v for k, v in globals().get('_engine_by_channel', {}).items()},\n",
    "            'engine_by_channel': {str(k): v for k, v in globals().get('_engine_by_channel', {}).items()},\n"
    "            'character_by_channel': {str(k): v for k, v in globals().get('_character_by_channel', {}).items()},\n"
    "            'series_vol_by_channel': {str(k): int(v) for k, v in globals().get('_series_vol_by_channel', {}).items()},\n")
# [キャラIP] /chara・/vol 復元（ロード）。engine_by_channel ロードブロックの直後に追加。
c5 = repl_once(c5,
    "    _ebc = globals().get('_engine_by_channel')\n"
    "    if _ebc is not None:\n"
    "        for cid_str, eng in state.get('engine_by_channel', {}).items():\n"
    "            try:\n"
    "                if eng in ('z_image', 'krea2'):\n"
    "                    _ebc[int(cid_str)] = eng\n"
    "            except (ValueError, TypeError):\n"
    "                pass\n",
    "    _ebc = globals().get('_engine_by_channel')\n"
    "    if _ebc is not None:\n"
    "        for cid_str, eng in state.get('engine_by_channel', {}).items():\n"
    "            try:\n"
    "                if eng in ('z_image', 'krea2'):\n"
    "                    _ebc[int(cid_str)] = eng\n"
    "            except (ValueError, TypeError):\n"
    "                pass\n"
    "    _cbc = globals().get('_character_by_channel')\n"
    "    _cprofs = globals().get('CHARACTER_PROFILES', {})\n"
    "    if _cbc is not None:\n"
    "        for cid_str, key in state.get('character_by_channel', {}).items():\n"
    "            try:\n"
    "                if key in _cprofs:\n"
    "                    _cbc[int(cid_str)] = key\n"
    "            except (ValueError, TypeError):\n"
    "                pass\n"
    "    _svc = globals().get('_series_vol_by_channel')\n"
    "    if _svc is not None:\n"
    "        for cid_str, vol in state.get('series_vol_by_channel', {}).items():\n"
    "            try:\n"
    "                _v = int(vol)\n"
    "                if _v >= 0:\n"
    "                    _svc[int(cid_str)] = _v\n"
    "            except (ValueError, TypeError):\n"
    "                pass\n")

# [LoRA/checkpoint 永続化] /lora 選択（_lora_by_channel）と Krea2 checkpoint をセッション永続化（保存）。
# series_vol_by_channel の隣に追加。これが無いと Colab 再起動で LoRA/checkpoint 選択が無言で消える。
c5 = repl_once(c5,
    "            'series_vol_by_channel': {str(k): int(v) for k, v in globals().get('_series_vol_by_channel', {}).items()},\n",
    "            'series_vol_by_channel': {str(k): int(v) for k, v in globals().get('_series_vol_by_channel', {}).items()},\n"
    "            'unified_lora_by_channel': {str(cid): {eng: dict(v) for eng, v in d.items()} for cid, d in globals().get('_lora_by_channel', {}).items()},\n"
    "            'krea2_checkpoint_by_channel': {str(cid): v for cid, v in globals().get('_krea2_checkpoint_by_channel', {}).items()},\n")
# [LoRA/checkpoint 永続化] 復元（ロード）。series_vol ロードブロックの直後に実在検証付きで復元。
c5 = repl_once(c5,
    "    _svc = globals().get('_series_vol_by_channel')\n"
    "    if _svc is not None:\n"
    "        for cid_str, vol in state.get('series_vol_by_channel', {}).items():\n"
    "            try:\n"
    "                _v = int(vol)\n"
    "                if _v >= 0:\n"
    "                    _svc[int(cid_str)] = _v\n"
    "            except (ValueError, TypeError):\n"
    "                pass\n",
    "    _svc = globals().get('_series_vol_by_channel')\n"
    "    if _svc is not None:\n"
    "        for cid_str, vol in state.get('series_vol_by_channel', {}).items():\n"
    "            try:\n"
    "                _v = int(vol)\n"
    "                if _v >= 0:\n"
    "                    _svc[int(cid_str)] = _v\n"
    "            except (ValueError, TypeError):\n"
    "                pass\n"
    "    _lbc = globals().get('_lora_by_channel')\n"
    "    _lora_dir_l = globals().get('_LORA_DIR_LOCAL', '')\n"
    "    if _lbc is not None:\n"
    "        for cid_str, engmap in state.get('unified_lora_by_channel', {}).items():\n"
    "            try:\n"
    "                cid = int(cid_str)\n"
    "            except (ValueError, TypeError):\n"
    "                continue\n"
    "            if not isinstance(engmap, dict):\n"
    "                continue\n"
    "            for _eng, _sel in engmap.items():\n"
    "                if _eng not in ('z_image', 'krea2') or not isinstance(_sel, dict):\n"
    "                    continue\n"
    "                _fn = _sel.get('file')\n"
    "                if not _fn:\n"
    "                    continue\n"
    "                if not (_lora_dir_l and os.path.exists(os.path.join(_lora_dir_l, _fn))):\n"
    "                    print(f'\\u26a0\\ufe0f 前回選択の LoRA が見つからないため復元しません: {_fn}')\n"
    "                    continue\n"
    "                try:\n"
    "                    _stg = float(_sel.get('strength', 0.8))\n"
    "                except (ValueError, TypeError):\n"
    "                    _stg = 0.8\n"
    "                _lbc.setdefault(cid, {})[_eng] = {'file': _fn, 'strength': _stg}\n"
    "    _kcbc = globals().get('_krea2_checkpoint_by_channel')\n"
    "    _kavail = globals().get('_KREA2_AVAILABLE_CKPTS', [])\n"
    "    if _kcbc is not None:\n"
    "        for cid_str, ckpt in state.get('krea2_checkpoint_by_channel', {}).items():\n"
    "            try:\n"
    "                cid = int(cid_str)\n"
    "            except (ValueError, TypeError):\n"
    "                continue\n"
    "            if not ckpt:\n"
    "                continue\n"
    "            if _kavail and ckpt not in _kavail:\n"
    "                print(f'\\u26a0\\ufe0f 前回の Krea2 チェックポイントが見つからないため復元しません: {ckpt}')\n"
    "                continue\n"
    "            _kcbc[cid] = ckpt\n")

# ── リアル系プチプラ/トレンドコーデのネット自動リサーチを市場リサーチに追加（衣装リアリティ向上） ──
# 既存の Grok ウェブ検索基盤を流用。XAI_API_KEY 未設定なら graceful degrade（注入されないだけ）。
# A: _research_fashion_trends_via_grok を _research_adult_market_via_grok の直後に定義
c5 = repl_once(c5,
    "Grok 市場リサーチエラー: {e}')\n        return {'error': str(e)}\n",
    "Grok 市場リサーチエラー: {e}')\n        return {'error': str(e)}\n"
    "\n\n"
    "async def _research_fashion_trends_via_grok() -> dict:\n"
    "    \"\"\"Grok Web 検索で最近のリアルなプチプラ/トレンドコーデを調査（衣装リアリティ向上用・XAI 無しは省略）\"\"\"\n"
    "    _xai_key = globals().get('XAI_API_KEY', '')\n"
    "    if not _xai_key:\n"
    "        return {'summary': 'XAI_API_KEY 未設定のためファッションリサーチは省略'}\n"
    "    _fq = [\n"
    "        '2026年 最新 プチプラ コーデ トレンド GU UNIQLO しまむら SHEIN WEGO GRL 人気アイテム 着回し 女性',\n"
    "        'インスタ Pinterest 2026 日本 女性 リアルクローズ 普段着 トレンド 季節別 具体的なアイテム 素材 色',\n"
    "    ]\n"
    "    _out = []\n"
    "    try:\n"
    "        from openai import OpenAI\n"
    "        _gc = OpenAI(api_key=_xai_key, base_url='https://api.x.ai/v1')\n"
    "        for _q in _fq:\n"
    "            _rsp = await _asyncio.to_thread(\n"
    "                _gc.chat.completions.create,\n"
    "                model=globals().get('GROK_MODEL_VIDEO', 'grok-4'),\n"
    "                max_tokens=900,\n"
    "                messages=[{'role': 'user', 'content': ('ウェブを検索して回答してください。検索クエリ: ' + _q + '。実在の日本のプチプラブランドで今リアルに流行っている普段着コーデを8件、「トップス(素材・色)+ボトムス(素材・色)+小物+足元+季節/シーン」の1行セットで、コスプレでないリアルな日常着として簡潔に列挙してください。')}]\n"
    "            )\n"
    "            _out.append((_rsp.choices[0].message.content or '')[:700])\n"
    "        return {'coords': _out, 'last_fetch': _datetime.now().isoformat()}\n"
    "    except Exception as _e:\n"
    "        print('  [fashion] Grok research error: ' + str(_e))\n"
    "        return {'error': str(_e)}\n")
# B1: _run_market_research でファッションも取得
c5 = repl_once(c5,
    "    jp_market = await _research_adult_market_via_grok()\n"
    "    combined = await _combine_market_insights(civitai, jp_market)\n",
    "    jp_market = await _research_adult_market_via_grok()\n"
    "    fashion = await _research_fashion_trends_via_grok()\n"
    "    combined = await _combine_market_insights(civitai, jp_market)\n")
# B2: fashion_trends をキャッシュに保存
c5 = repl_once(c5,
    "    _market_cache['jp_adult_market'] = jp_market\n",
    "    _market_cache['jp_adult_market'] = jp_market\n"
    "    _market_cache['fashion_trends'] = fashion\n")
# C: 注入に【リアル流行プチプラコーデ】セクションを追加（combined 空でも fashion 単独で注入）
c5 = repl_once(c5,
    "    combined = _market_cache.get('combined_insights', '')\n"
    "    if not combined:\n"
    "        return ''\n"
    "    return (\n"
    "        chr(10) + '【アダルト市場リサーチ（自動取得・Civitai + ヤフオク/FANZA/DLsite）】' + chr(10)\n"
    "        + combined[:800] + chr(10)\n"
    "    )\n",
    "    combined = _market_cache.get('combined_insights', '')\n"
    "    out = ''\n"
    "    if combined:\n"
    "        out += chr(10) + '【アダルト市場リサーチ（自動取得・Civitai + ヤフオク/FANZA/DLsite）】' + chr(10) + combined[:800] + chr(10)\n"
    "    _ft = _market_cache.get('fashion_trends') or {}\n"
    "    _coords = _ft.get('coords') or []\n"
    "    if _coords:\n"
    "        out += chr(10) + '【リアル流行プチプラコーデ（ネット自動取得・実在ブランド準拠）】' + chr(10) + (chr(10).join(_coords))[:1000] + chr(10) + '↑これらの実在トレンドコーデを最優先で衣装に反映（コスプレ調にしない・素材と色を具体化）。' + chr(10)\n"
    "    return out\n")

# ====================================================================
# CELL 6 (Krea2 Turbo エンジン) — self-contained
# ====================================================================
KREA2_ENGINE = r'''# ════════ Krea2 Turbo エンジン ════════
import os, copy, time, random, json, requests, traceback, asyncio, re

# ── Krea2 モデル解決（存在ベースフォールバック） ──
_KREA2_MODEL_PREFERRED = 'redcraftKREA2RedMix_krea2Edition.safetensors'
_KREA2_MODEL_DEFAULT   = 'krea2_turbo_fp8_scaled.safetensors'
_krea2_dm_dir = f'{COMFY_DIR}/models/diffusion_models'
if os.path.exists(f'{_krea2_dm_dir}/{_KREA2_MODEL_PREFERRED}'):
    _KREA2_MODEL = _KREA2_MODEL_PREFERRED
    print(f'🔞 Krea2 NSFW model: {_KREA2_MODEL}')
else:
    _KREA2_MODEL = _KREA2_MODEL_DEFAULT
    print(f'🎨 Krea2 model: {_KREA2_MODEL} (RedMix 未配置、公式 fp8)')

# ── Krea2 チェックポイント一覧（ファイル走査） ──
_KREA2_CKPT_PATTERNS = ('krea2', 'redmix', 'redcraft')
_KREA2_AVAILABLE_CKPTS = sorted([
    f for f in os.listdir(_krea2_dm_dir)
    if f.endswith('.safetensors') and any(p in f.lower() for p in _KREA2_CKPT_PATTERNS)
]) if os.path.isdir(_krea2_dm_dir) else []
_krea2_checkpoint_by_channel = {}

def _get_krea2_checkpoint(channel_id):
    return _krea2_checkpoint_by_channel.get(channel_id, _KREA2_MODEL)

def _set_krea2_checkpoint(channel_id, name):
    if _KREA2_AVAILABLE_CKPTS and name not in _KREA2_AVAILABLE_CKPTS:
        raise ValueError(f'{name} は利用可能な Krea2 チェックポイントにありません')
    _krea2_checkpoint_by_channel[channel_id] = name
    _msd = globals().get('_mark_session_dirty')   # cell5 定義 → guard 付きで dirty（再起動で checkpoint 選択が消えないよう永続化）
    if _msd:
        _msd()

if _KREA2_AVAILABLE_CKPTS:
    print(f'🎨 Krea2 checkpoints: {len(_KREA2_AVAILABLE_CKPTS)} 本 → 既定 {_KREA2_MODEL}')

# ── Krea2 LoRA 定義 ──
_KREA2_QUALITY_LORAS = [
    {'file': 'krea2/Krea2-realism-V1.safetensors', 'tune_key': 'krea2_realism_strength', 'default': 0.7},
    {'file': 'krea2/igbadie-krea2-turbo.safetensors', 'tune_key': 'krea2_igbadie_strength', 'default': 0.0},
    {'file': 'krea2/Detailer-KREA2.safetensors', 'tune_key': 'krea2_detailer_strength', 'default': 0.0},
]
_KREA2_NSFW_LORAS = [
    {'file': 'krea2/k2-herpov-v2.safetensors', 'tune_key': 'krea2_herpov_strength', 'default': 0.7},
    {'file': 'krea2/krea2_nud3.safetensors', 'tune_key': 'krea2_nud3_strength', 'default': 0.7},
]
_krea2_lora_dir = f'{COMFY_DIR}/models/loras'

# nud3（ヌード強化 LoRA）の prompt 連動ゲート（2026-07-06）: scene_type=solo でもヌード系プロンプトなら nud3 を効かせる。
# 否定形（no nudity / fully clothed / sfw / 着衣のまま 等）を先に除去してから判定。/tune krea2_nud3_auto 0 で無効化。
_KREA2_NUDE_NEG_RE = re.compile(
    r'\b(?:no|not|without|non)[-\s]+(?:nude|nudity|naked|topless|explicit)\b'
    r'|\bfully clothed\b|\bsfw\b|着衣のまま|脱がない|ヌードなし|ヌード無し')
_KREA2_NUDE_MARKER_RE = re.compile(
    r'\b(?:nude|naked|topless|bottomless|undress\w*|masturbat\w*|cunnilingus|cunni|lesbian|pussy|vulva|labia|clitoris|nipples?|areolae?|pubic|genitals?)\b'
    r'|bare[-\s](?:breasts?|chest)|exposed breasts?'
    r'|全裸|半裸|ヌード|裸エプロン|トップレス|自慰|オナニー|クンニ|レズ|乳首|乳輪|陰毛|性器|パイパン')

def _krea2_prompt_is_nude(prompt) -> bool:
    """prompt がヌード系か（nud3 LoRA の自動挿入判定）。否定形を除去してからマーカー照合する。"""
    _p = _KREA2_NUDE_NEG_RE.sub(' ', str(prompt or '').lower())
    return bool(_KREA2_NUDE_MARKER_RE.search(_p))

# negative は base（品質）＋ 年齢方向の補正に分割。年齢補正は krea2_age に応じて出し分ける。
# 体型はユーザー指定領域＝negative で禁止しない（システムプロンプトが curvy/ぽっちゃり を書けと指示しており矛盾していた。
# cfg=1.0 では inert だが krea2_cfg 可変化で live になるため撤去。2026-07-02）。
_KREA2_NEGATIVE_BASE = 'blurry, lowres, pixelated, low quality, worst quality, jpeg artifacts, noise, grain, compression, chromatic aberration, out of focus, plastic skin'
# 若年ターゲット時のみ付与（顔が老けるのを抑制）。高齢ターゲットでは外して年齢を上げられるようにする。
_KREA2_NEG_YOUNG = ', old, aged, mature, elderly, middle-aged, wrinkles, wrinkled skin, sagging skin, old face'
# 高齢ターゲット時に付与（童顔・幼さを抑制して実年齢に寄せる＝顔 LoRA の童顔化対策）。
_KREA2_NEG_MATURE = ', childish face, baby face, teenager, underage'
# 後方互換: 旧名を参照する箇所のため残す（既定 21 歳相当）。
_KREA2_NEGATIVE = _KREA2_NEGATIVE_BASE + _KREA2_NEG_YOUNG

# Krea2 は素の "woman" だと顔が老け、顔 LoRA だと童顔化する → 年齢を krea2_age(18-45) で可変制御。
# 既定 21（早期20代＝従来挙動）。/tune krea2_age 30 や会話「30歳くらいで」(set_tuning) で変更。/tune krea2_youth 0 で無効化。
_KREA2_YOUTH_ANCHOR = 'a youthful Japanese girl with a fresh young face, early 20s, '  # 後方互換参照用（既定相当）

# Z-Image の _PHOTOREAL_CLAUSE（cell4）に相当する Krea2 版。従来 Krea2 経路には無く、
# 撮影媒体・写真質感の記述が LLM 任せでばらついていた（スタジオ的な作り込み感が出やすかった）。
# プロンプト末尾に常時付与して「スマホで撮った生々しい日常写真」に画質を固定する。
# 肌の色・体型・年齢の語は含めない（年齢アンカー/ユーザー属性維持と競合させない）。
_KREA2_PHOTOREAL_CLAUSE = 'amateur smartphone photo, photorealistic, natural daylight, true-to-life skin texture, visible pores, slight sensor noise, realistic fabric texture, candid everyday atmosphere, not illustration, not airbrushed, not studio-retouched'

def _krea2_age_anchor(age):
    """krea2_age(18-45) から (先頭アンカー文, negative) を作る。
    年齢を上げると若年抑制 negative を外し、童顔抑制 negative を足して実年齢に寄せる。
    肌の記述はユーザー/LLM プロンプト側の自由領域（日焼け跡・オイル肌等と競合するためアンカーには入れない。2026-07-02 追従性監査）。"""
    try:
        age = int(round(float(age)))
    except Exception:
        age = 21
    age = max(18, min(45, age))
    if age <= 23:
        anchor = f'a youthful Japanese girl around {age} years old, fresh young face, '
        neg = _KREA2_NEGATIVE_BASE + _KREA2_NEG_YOUNG
    elif age <= 29:
        anchor = f'a young Japanese woman around {age} years old, natural youthful adult face, '
        neg = _KREA2_NEGATIVE_BASE
    elif age <= 36:
        anchor = f'a Japanese woman around {age} years old, refined mature adult face, '
        neg = _KREA2_NEGATIVE_BASE + _KREA2_NEG_MATURE
    else:
        anchor = f'an elegant mature Japanese woman around {age} years old, graceful adult features, '
        neg = _KREA2_NEGATIVE_BASE + _KREA2_NEG_MATURE
    return anchor, neg

def _krea2_resolve_face_trigger(face_lora):
    """Krea2 顔 LoRA のトリガーを必ず解決する。
    LORA_TRIGGERS 登録済みはそれを使い、未登録（学習ノート出力 {trigger}_krea2_rank{R}_s{S}.safetensors 等）は
    ファイル名から導出する。これで /lora で選んだ顔 LoRA のトリガーが常にプロンプトへ入る。"""
    if not face_lora or not face_lora.get('file'):
        return None
    trg = face_lora.get('trigger')
    # まず LORA_TRIGGERS の登録トリガーを照合（kira-krea2-face.safetensors → kira_krea2, 等）。
    # ここを見ないとファイル名から誤ったトリガー（kira-krea2-face,）を導出してしまう。
    if not trg:
        trg = _resolve_lora_trigger(face_lora['file'])
    if not trg:
        _b = str(face_lora['file']).rsplit('/', 1)[-1].rsplit('.', 1)[0]
        for _mk in ('_krea2_rank', '_rank', '_krea2'):
            if _mk in _b:
                _b = _b.split(_mk)[0]
                break
        _b = _b.strip('_-')
        trg = (_b + ',') if _b else None
    if trg and not trg.rstrip().endswith(','):
        trg = trg.rstrip() + ','
    return trg

def _trigger_present(trigger, text):
    """トリガー語が text 内に「独立したトークン」として既に在るか（カンマ/空白/文頭文末が境界）。
    部分一致（'kira,' が 'akira'/'kirakira' に誤マッチ）を避けるため境界チェックする。"""
    if not trigger or not text:
        return False
    _core = str(trigger).rstrip(', ').lower()
    if not _core:
        return False
    return bool(re.search(r'(?:^|[,\s])' + re.escape(_core) + r'(?:[,\s]|$)', str(text).lower()))

# 直近の _build_krea2_wf での顔 LoRA 適用状態（applied/未適用理由）。generate 側が結果 dict に載せて可視化する。
_KREA2_LAST_FACE_LORA_STATUS = None

def _build_krea2_wf(prompt, negative='', width=1024, height=1536, seed=None, scene_type='solo',
                     sampler='euler', face_lora=None, tuning=None, ckpt_override=None):
    """Krea2 Turbo の API WF dict を構築する。LoRA は動的直列チェーン。"""
    global _KREA2_LAST_FACE_LORA_STATUS
    import random as _rnd
    if seed is None:
        seed = _rnd.randint(0, 2**63)
    t = tuning or {}
    _sampler = str(t.get('krea2_sampler', sampler or 'euler') or 'euler')
    _scheduler = str(t.get('krea2_scheduler', 'simple') or 'simple')
    _fd_sampler = str(t.get('krea2_fd_sampler', _sampler) or _sampler)
    _fd_scheduler = str(t.get('krea2_fd_scheduler', _scheduler) or _scheduler)
    try:
        _fd_steps = int(float(t.get('krea2_fd_steps', 9)))
    except Exception:
        _fd_steps = 9
    _fd_steps = max(1, min(50, _fd_steps))

    # 中核カスタムノードの実在ゲート（cell4 の _node_ok を使う。未定義環境では True＝従来挙動）
    def _nok(_nt):
        try:
            return _node_ok(_nt)
        except Exception:
            return True

    wf = {
        '1': {'class_type': 'UNETLoader', 'inputs': {'unet_name': ckpt_override or _KREA2_MODEL, 'weight_dtype': 'default'}},
        '2': {'class_type': 'CLIPLoader', 'inputs': {'clip_name': 'qwen3vl_4b_fp8_scaled.safetensors', 'type': 'krea2'}},
        '3': {'class_type': 'VAELoader', 'inputs': {'vae_name': 'qwen_image_vae.safetensors'}},
        '4': {'class_type': 'EmptyLatentImage', 'inputs': {'width': width, 'height': height, 'batch_size': 1}},
        '5': {'class_type': 'CLIPTextEncode', 'inputs': {'clip': ['2', 0], 'text': prompt}},
        '7': {'class_type': 'CLIPTextEncode', 'inputs': {'clip': ['2', 0], 'text': negative}},
    }

    # ── positive conditioning チェーン（5 → [6 Rebalance] → [8 SeedVariance] → KSampler）──
    # 中核カスタムノードが bundle 未収録なら挿入せず、下流参照を上流ソースへ張り替える（graceful degrade）。
    # ノード欠落のまま挿入すると /prompt が missing_node_type で 400 になるためゲートする。
    _rebalance_src = ['5', 0]  # ConditioningKrea2Rebalance 出力 or 前段 CLIPTextEncode
    if _nok('ConditioningKrea2Rebalance'):
        wf['6'] = {'class_type': 'ConditioningKrea2Rebalance', 'inputs': {
            'conditioning': ['5', 0],
            'multiplier': 1.0,
            'per_layer_weights': '1.0,1.0,1.0,1.0,1.0,1.0,1.0,2.5,5.0,1.1,4.0,1.0',
        }}
        _rebalance_src = ['6', 0]
    else:
        print('  ⚠️ 品質低下: ConditioningKrea2Rebalance ノード未導入 → NSFW リバランス無効（setup 再実行で bundle に含めてください）')

    _pos_src = _rebalance_src  # SeedVariance 出力 or _rebalance_src（KSampler positive の最終ソース）
    if _nok('SeedVarianceEnhancerKrea2Turbo'):
        wf['8'] = {'class_type': 'SeedVarianceEnhancerKrea2Turbo', 'inputs': {
            'conditioning': _rebalance_src,
            'randomize_percent': 50.0, 'auto_strength_factor': 1.0,
            'strength': float(t.get('krea2_variance_strength', 10.0)),  # 既定 10.0（2026-07-04 追従度改修で 20.0→10.0。positive conditioning への直列ノイズを抑え衣装/背景/日焼け跡等の微細指定を通す。seed 多様性が要る量産は /tune krea2_variance_strength 20）
            'noise_insert': 'noise on beginning steps', 'steps_switchover_percent': 25,
            'seed': seed, 'mask_starts_at': 'beginning', 'mask_percent': 0.0,
            'log_to_console': False,
        }}
        _pos_src = ['8', 0]
    else:
        print('  ⚠️ 品質低下: SeedVarianceEnhancerKrea2Turbo ノード未導入 → seed 多様性が低下（setup 再実行で bundle に含めてください）')

    # ── LoRA 動的直列チェーン ──
    _model_out = ['1', 0]  # UNETLoader 出力
    _next_id = 20

    # 品質系 3 本（常時ON、strength>0 かつファイル存在でゲート）
    for _ql in _KREA2_QUALITY_LORAS:
        _str = float(t.get(_ql['tune_key'], _ql['default']))
        _path = os.path.join(_krea2_lora_dir, _ql['file'])
        if _str > 0 and os.path.exists(_path):
            _nid = str(_next_id)
            wf[_nid] = {'class_type': 'LoraLoaderModelOnly', 'inputs': {
                'model': _model_out, 'lora_name': _ql['file'], 'strength_model': _str,
            }}
            _model_out = [_nid, 0]
            _next_id += 1

    # 顔 LoRA（チャンネル選択）— 適用/欠落/未選択を _KREA2_LAST_FACE_LORA_STATUS に記録（無言スキップをやめる）
    if face_lora and face_lora.get('file'):
        _fl_path = os.path.join(_krea2_lora_dir, face_lora['file'])
        _fl_s = face_lora.get('strength', 0.8)
        if os.path.exists(_fl_path):
            _nid = str(_next_id)
            wf[_nid] = {'class_type': 'LoraLoaderModelOnly', 'inputs': {
                'model': _model_out, 'lora_name': face_lora['file'], 'strength_model': _fl_s,
            }}
            _model_out = [_nid, 0]
            _next_id += 1
            _KREA2_LAST_FACE_LORA_STATUS = {'applied': True, 'file': face_lora['file'], 'strength': _fl_s}
        else:
            _KREA2_LAST_FACE_LORA_STATUS = {'applied': False, 'file': face_lora['file'],
                                            'reason': 'file_not_found', 'path': _fl_path}
            print(f"⚠️ 顔LoRA ファイルが見つからないため未適用: {_fl_path}")
    else:
        _KREA2_LAST_FACE_LORA_STATUS = {'applied': False, 'file': None, 'reason': 'not_selected'}

    # NSFW 系 2 本（herpov=男性POV=hetero oral/sex 限定 / nud3=ヌード強化=oral/sex/lesbian またはヌードプロンプト検出。strength>0 かつファイル存在。2026-07-10 lesbian 追加）
    # participant-aware ゲート: 男性機構(herpov)は男性のいる hetero のみ、ヌード強化(nud3)は女性同士(lesbian)でも発火。
    # 将来 lesbian 専用 LoRA を入れる場合は _KREA2_NSFW_LORAS に追加し、その _gate_scenes に 'lesbian' を含める。
    _nude_prompt = _krea2_prompt_is_nude(prompt) and int(t.get('krea2_nud3_auto', 1))
    for _nl in _KREA2_NSFW_LORAS:
        _is_nud3 = 'nud3' in _nl['file']
        _gate_scenes = ('oral', 'sex', 'lesbian') if _is_nud3 else ('oral', 'sex')
        if scene_type not in _gate_scenes and not (_is_nud3 and _nude_prompt):
            continue
        _str = float(t.get(_nl['tune_key'], _nl['default']))
        _path = os.path.join(_krea2_lora_dir, _nl['file'])
        if _str > 0 and os.path.exists(_path):
            _nid = str(_next_id)
            wf[_nid] = {'class_type': 'LoraLoaderModelOnly', 'inputs': {
                'model': _model_out, 'lora_name': _nl['file'], 'strength_model': _str,
            }}
            _model_out = [_nid, 0]
            _next_id += 1

    # KSampler → VAEDecode → SaveImage
    wf['10'] = {'class_type': 'KSampler', 'inputs': {
        'model': _model_out, 'positive': _pos_src, 'negative': ['7', 0],
        'latent_image': ['4', 0],
        'seed': seed, 'steps': int(t.get('krea2_steps', 12)),
        'cfg': float(t.get('krea2_cfg', 1.0)),  # 既定 1.0=現行（negative は inert）。1.1-1.5 で negative が効き始める（速度低下とトレードオフ）
        'sampler_name': _sampler, 'scheduler': _scheduler, 'denoise': 1.0,
    }}
    # ── 2-pass アップスケールリファイン（参考WF Subgraph4 "Run" 由来。既定 ON＝常時有効） ──
    _decode_source = ['10', 0]
    _2pass = int(t.get('krea2_2pass', 1))
    if _2pass:
        _upscale = float(t.get('krea2_upscale', 1.5))
        _p2_denoise = float(t.get('krea2_pass2_denoise', 0.15))
        _p2_steps = int(t.get('krea2_pass2_steps', 4))
        wf['30'] = {'class_type': 'VAEDecode', 'inputs': {'samples': ['10', 0], 'vae': ['3', 0]}}
        wf['31'] = {'class_type': 'ImageScaleBy', 'inputs': {'image': ['30', 0], 'upscale_method': 'lanczos', 'scale_by': _upscale}}
        wf['32'] = {'class_type': 'VAEEncode', 'inputs': {'pixels': ['31', 0], 'vae': ['3', 0]}}
        wf['33'] = {'class_type': 'KSampler', 'inputs': {
            'model': _model_out, 'positive': _rebalance_src, 'negative': ['7', 0],
            'latent_image': ['32', 0],
            'seed': seed, 'steps': _p2_steps, 'cfg': float(t.get('krea2_cfg', 1.0)),
            'sampler_name': _sampler, 'scheduler': _scheduler, 'denoise': _p2_denoise,
        }}
        _decode_source = ['33', 0]
    wf['11'] = {'class_type': 'VAEDecode', 'inputs': {'samples': _decode_source, 'vae': ['3', 0]}}
    wf['12'] = {'class_type': 'SaveImage', 'inputs': {'images': ['11', 0], 'filename_prefix': 'krea2/image'}}

    # ── 後処理チェーン（最終 VAEDecode node11 → 後処理 → SaveImage node12）──
    # 最終画像ソースを変数で管理し、SaveImage(12) の images を張り替える（last-wins）。
    _img_out = ['11', 0]
    # B. FaceDetailer（既定 ON）: 顔だけ再サンプリングして品質向上。
    # bbox モデル（face_yolov8m.pt）が未配置なら graceful skip（Impact-Pack/モデル欠落で /prompt を落とさない）。
    _fd_on = int(t.get('krea2_face_detailer', 1))
    _fd_denoise = float(t.get('krea2_fd_denoise', 0.5))
    _fd_bbox_path = os.path.join(f'{COMFY_DIR}/models/ultralytics/bbox', 'face_yolov8m.pt')
    if _fd_on and _fd_denoise > 0 and not (_nok('FaceDetailer') and _nok('UltralyticsDetectorProvider')):
        print('  ⚠️ FaceDetailer/UltralyticsDetectorProvider ノード未導入 → skip（setup 再実行で bundle に Impact-Pack を入れてください）')
        _fd_on = 0
    if _fd_on and _fd_denoise > 0 and not os.path.exists(_fd_bbox_path):
        print(f'  ⚠️ FaceDetailer ON だが face_yolov8m.pt が未配置 → skip（setup 再実行で配置）')
        _fd_on = 0
    if _fd_on and _fd_denoise > 0:
        wf['fd_bbox'] = {'class_type': 'UltralyticsDetectorProvider',
                         'inputs': {'model_name': 'bbox/face_yolov8m.pt'}}
        wf['fd'] = {'class_type': 'FaceDetailer', 'inputs': {
            'image': _img_out, 'model': _model_out, 'clip': ['2', 0], 'vae': ['3', 0],
            'positive': _rebalance_src, 'negative': ['7', 0], 'bbox_detector': ['fd_bbox', 0],
            'guide_size': 512, 'guide_size_for': True, 'max_size': 1024,
            'seed': seed, 'steps': _fd_steps, 'cfg': float(t.get('krea2_cfg', 1.0)),
            'sampler_name': _fd_sampler, 'scheduler': _fd_scheduler, 'denoise': _fd_denoise,
            'feather': 40, 'noise_mask': False, 'force_inpaint': False,
            'bbox_threshold': 0.5, 'bbox_dilation': 10, 'bbox_crop_factor': 3.0,
            'sam_detection_hint': 'center-1', 'sam_dilation': 0, 'sam_threshold': 0.93,
            'sam_bbox_expansion': 0, 'sam_mask_hint_threshold': 0.7,
            'sam_mask_hint_use_negative': 'False', 'drop_size': 10, 'wildcard': '',
            'cycle': 1, 'inpaint_model': False, 'noise_mask_feather': 40}}
        _img_out = ['fd', 0]
    # A. Wan2.1 VAE 2x 精細化（既定 OFF・トグル + VAE ファイル実在チェック）
    _hair_on = int(t.get('krea2_hair_vae', 0))
    _hair_vae_file = 'Wan2.1_VAE_upscale2x_imageonly_real_v1.safetensors'
    _hair_vae_path = os.path.join(f'{COMFY_DIR}/models/vae', _hair_vae_file)
    if _hair_on and not (_nok('VAEUtils_CustomVAELoader') and _nok('VAEUtils_VAEDecodeTiled')):
        print('  ⚠️ Wan VAE 精細化ON だが ComfyUI-VAE-Utils ノード未導入 → skip（setup 再実行で bundle に含めてください）')
        _hair_on = 0
    if _hair_on and os.path.exists(_hair_vae_path):
        wf['hv_vae'] = {'class_type': 'VAEUtils_CustomVAELoader',
                        'inputs': {'vae_name': _hair_vae_file, 'disable_offload': True}}
        wf['hv_enc'] = {'class_type': 'VAEEncode',
                        'inputs': {'pixels': _img_out, 'vae': ['hv_vae', 0]}}
        wf['hv_dec'] = {'class_type': 'VAEUtils_VAEDecodeTiled',
                        'inputs': {'samples': ['hv_enc', 0], 'vae': ['hv_vae', 0],
                                   'upscale': -1, 'tile': True, 'tile_size': 512,
                                   'overlap': 64, 'temporal_size': 4096, 'temporal_overlap': 64}}
        if int(t.get('krea2_hair_vae_keep2x', 0)):
            _img_out = ['hv_dec', 0]  # 2x 維持
        else:
            wf['hv_resize'] = {'class_type': 'ImageScaleBy',
                               'inputs': {'image': ['hv_dec', 0], 'upscale_method': 'lanczos', 'scale_by': 0.5}}
            _img_out = ['hv_resize', 0]
    elif _hair_on:
        print(f'  ⚠️ Wan VAE 精細化ON だが {_hair_vae_file} が未配置 → skip（setup再実行で配置）')
    # SaveImage の images を最終出力に張り替え
    wf['12']['inputs']['images'] = _img_out
    return wf

# ── Krea2 中核ノードの導入状況レポート（cell4 の _AVAILABLE_NODE_TYPES を参照。欠落時は WF が自動 graceful degrade）──
try:
    _k2_nodes = ['FaceDetailer', 'UltralyticsDetectorProvider', 'ConditioningKrea2Rebalance',
                 'SeedVarianceEnhancerKrea2Turbo', 'VAEUtils_CustomVAELoader']
    print('  [Krea2 nodes] ' + ', '.join(f'{_n}={"ON" if _node_ok(_n) else "OFF"}' for _n in _k2_nodes))
except Exception:
    pass

# ── Krea2 submit / wait ──
# 欠落ノードを class 名別に「当たりのついた」日本語案内へ。回避ノブ（/tune）も添える。
_KREA2_NODE_HINTS = {
    'FaceDetailer': '/tune で krea2_face_detailer を 0 にすると回避、または setup ノートを再実行して bundle を作り直してください。',
    'UltralyticsDetectorProvider': '/tune で krea2_face_detailer を 0 にすると回避、または setup ノートを再実行して bundle を作り直してください。',
    'VAEUtils_VAEDecodeTiled': '/tune で krea2_hair_vae を 0 にすると回避、または setup ノートを再実行して bundle に ComfyUI-VAE-Utils を含めてください。',
    'VAEUtils_CustomVAELoader': '/tune で krea2_hair_vae を 0 にすると回避、または setup ノートを再実行して bundle に ComfyUI-VAE-Utils を含めてください。',
    'ConditioningKrea2Rebalance': 'setup ノートを再実行して bundle に nova452/ComfyUI-ConditioningKrea2Rebalance を含めてください。',
    'SeedVarianceEnhancerKrea2Turbo': 'setup ノートを再実行して bundle に ComfyUI-SeedVarianceEnhancer を含めてください。',
}
def _krea2_explain_prompt_error(detail):
    """ComfyUI /prompt のエラー detail から欠落ノード名を拾い、当たりのついた日本語案内を返す。
    欠落ノード起因でなければ None を返す（呼び出し側は従来どおり raw を surface する）。"""
    if not isinstance(detail, dict):
        return None
    _node = None
    _err = detail.get('error')
    if isinstance(_err, dict):
        # 版により missing_node_type / invalid_prompt など。message から class 名を拾う
        if _err.get('type') == 'missing_node_type':
            _node = _err.get('node_type') or _err.get('node_class')
        _msg = str(_err.get('message', '')) + ' ' + str(_err.get('details', ''))
    else:
        _msg = ''
    _blob = _msg + ' ' + json.dumps(detail, ensure_ascii=False)
    if not _node:
        for _cand in _KREA2_NODE_HINTS:
            if _cand in _blob:
                _node = _cand
                break
    if not _node:
        # missing_node_type だが未知ノード名 → 一般案内（node 名を message から拾えたら添える）
        if isinstance(_err, dict) and _err.get('type') == 'missing_node_type':
            _node = _err.get('node_type') or '(不明ノード)'
        else:
            return None
    _hint = _KREA2_NODE_HINTS.get(_node, 'setup ノートを再実行して該当ノードを bundle に含めてください（bundle が古い可能性）。')
    _raw = json.dumps(detail, ensure_ascii=False)[:200]
    return (f"ComfyUI に '{_node}' ノードが未導入です（bundle が古い可能性）。\n→ {_hint}\n(詳細: {_raw})")

def _submit_workflow_krea2(wf_api):
    _wf = copy.deepcopy(wf_api)
    _r = requests.post(f'http://127.0.0.1:{COMFY_PORT}/prompt',
                       json={'prompt': _wf, 'client_id': 'synbai_discord_krea2'}, timeout=30)
    if not _r.ok:
        # HTTP 400/422 等は ComfyUI が原因（欠落ノード/必須入力/モデル未配置）を JSON で返す → surface する
        try:
            _detail = _r.json()
        except Exception:
            _detail = _r.text[:1000]
        _explained = _krea2_explain_prompt_error(_detail)
        if _explained:
            raise RuntimeError(_explained)
        raise RuntimeError(f'ComfyUI /prompt HTTP {_r.status_code}: {_detail}')
    _data = _r.json()
    if 'error' in _data:
        _explained = _krea2_explain_prompt_error(_data)
        if _explained:
            raise RuntimeError(_explained)
        raise RuntimeError(f'ComfyUI エラー: {_data["error"]}')
    if _data.get('node_errors'):
        _explained = _krea2_explain_prompt_error(_data)
        if _explained:
            raise RuntimeError(_explained)
        raise RuntimeError(f'ノードエラー: {_data["node_errors"]}')
    _pid = _data.get('prompt_id', '')
    if not _pid:
        # prompt_id 欠落 = キューに入っていない。空 pid で wait すると無限ポーリングになるので即失敗させる
        raise RuntimeError(f'Krea2: prompt_id が返らずキューに入りませんでした: {_data}')
    return _pid

def _wait_for_completion_image_krea2(prompt_id, timeout=900):
    """完了待ち。生成画像の絶対パスを返す。ComfyUI 実行エラー/タイムアウトは raise する
    （旧実装は error を検知せず timeout まで 5 分ブロックし「途中で止まる」原因になっていた）。"""
    _start = time.time()
    while time.time() - _start < timeout:
        try:
            _r = requests.get(f'http://127.0.0.1:{COMFY_PORT}/history/{prompt_id}', timeout=10)
            if _r.status_code == 200:
                _data = _r.json()
                if prompt_id in _data:
                    _entry = _data[prompt_id]
                    _status = _entry.get('status', {})
                    # ComfyUI 実行エラー（OOM / ノード失敗）を即検知して抜ける（timeout 待ちしない）
                    if _status.get('status_str') == 'error':
                        raise RuntimeError(f'Krea2 生成エラー: {_status.get("messages", [])}')
                    if _status.get('completed'):
                        for _nid, _out in _entry.get('outputs', {}).items():
                            if 'images' in _out:
                                for _img in _out['images']:
                                    _sub = _img.get('subfolder', '')
                                    _file = _img.get('filename', '')
                                    if _file:
                                        return f"{output_dir}/{_sub}/{_file}" if _sub else f"{output_dir}/{_file}"
                        raise RuntimeError(f'Krea2: 画像出力なし: {_entry.get("outputs", {})}')
        except requests.RequestException:
            pass  # 一時的なネットワーク/接続エラーのみ握りつぶしてリトライ
        time.sleep(2)
    raise TimeoutError(f'Krea2 タイムアウト: {prompt_id} が {timeout}秒以内に完了しませんでした')

# ── Krea2 生成関数 ──
def generate_krea2_discord(prompt, width=1024, height=1536, seed=None, scene_type='solo',
                            sampler='euler', face_lora=None, tuning=None, ckpt_override=None):
    """Krea2 Turbo で画像を 1 枚生成し結果 dict を返す。"""
    # 年齢制御つきアンカー（woman→老け / 顔LoRA→童顔 の両対策）。krea2_youth=0 で無効、krea2_age(18-45) で年齢調整。
    _negative = _KREA2_NEGATIVE
    try:
        _youth_on = float((tuning or {}).get('krea2_youth', 1)) != 0
    except Exception:
        _youth_on = True
    if _youth_on:
        _anchor, _negative = _krea2_age_anchor((tuning or {}).get('krea2_age', 21))
        prompt = _anchor + prompt
    else:
        _negative = _KREA2_NEGATIVE_BASE  # 若さ強制 off → 年齢 negative も外す
    # 顔 LoRA トリガーは常に先頭へ注入（未登録の学習済み LoRA はファイル名から導出）。
    # 重複判定はトークン境界一致（_trigger_present）。部分一致だと 'kira,' が本文の 'akira'/'kirakira' に
    # 誤マッチして注入がスキップされ「指定トリガーが入らない」事故になる（2026-07-08 修正）。
    _ftrg = _krea2_resolve_face_trigger(face_lora)
    if _ftrg and not _trigger_present(_ftrg, prompt):
        prompt = _ftrg + ' ' + prompt
    # フォトリアル画質固定を末尾へ付与（スマホ撮り風の生々しさ）。krea2_photoreal=1 既定 ON。
    # 顔トリガー/年齢アンカーの前置が終わった後の最終プロンプト末尾に付ける（2-pass は同じ conditioning で自動反映）。
    try:
        _photoreal_on = int(float((tuning or {}).get('krea2_photoreal', 1)))
    except Exception:
        _photoreal_on = 1
    if _photoreal_on and _KREA2_PHOTOREAL_CLAUSE[:30] not in prompt:
        prompt = prompt.rstrip('. ') + '. ' + _KREA2_PHOTOREAL_CLAUSE
    _adh_fn = globals().get('_prompt_adherence_clauses')
    if callable(_adh_fn):
        try:
            _adh_pos, _adh_neg = _adh_fn(prompt)
            if _adh_pos:
                _adh_text = ' '.join(_adh_pos)
                if _adh_text[:40] not in prompt:
                    prompt = prompt.rstrip('. ') + '. ' + _adh_text
            if _adh_neg:
                _negative = (_negative.rstrip(', ') + ', ' + ', '.join(_adh_neg)).strip(', ')
        except Exception as _adh_e:
            print(f'  ⚠️ Krea2 prompt adherence 補強スキップ: {_adh_e}')
    wf = _build_krea2_wf(prompt, negative=_negative, width=width, height=height, seed=seed,
                          scene_type=scene_type, sampler=sampler, face_lora=face_lora, tuning=tuning,
                          ckpt_override=ckpt_override)
    pid = _submit_workflow_krea2(wf)
    path = _wait_for_completion_image_krea2(pid)
    if not path or not os.path.exists(path):
        raise RuntimeError(f'Krea2 生成失敗: 画像ファイルが見つかりません (prompt_id={pid})')
    return {
        'files': [path], 'seed': wf['10']['inputs']['seed'],
        'variant': 'krea2', 'costume_used': '', 'pose_used': '',
        'prompt_id': pid, 'scene_type': scene_type,
        'face_lora_status': dict(_KREA2_LAST_FACE_LORA_STATUS) if _KREA2_LAST_FACE_LORA_STATUS else None,
    }

# ── learn / distill (Krea2 用) ──
_good_examples_krea2 = []
_LEARN_JSON_PATH_KREA2 = ''
_DISTILL_JSON_PATH_KREA2 = ''
_distilled_knowledge_krea2 = {}

def _init_learn_path_krea2():
    global _LEARN_JSON_PATH_KREA2
    if not _LEARN_JSON_PATH_KREA2 and globals().get('OUTPUT_BASE'):
        _LEARN_JSON_PATH_KREA2 = f"{OUTPUT_BASE}/krea2_learned_examples.json"
_init_learn_path_krea2()

def _init_distill_path_krea2():
    global _DISTILL_JSON_PATH_KREA2
    if not _DISTILL_JSON_PATH_KREA2 and globals().get('OUTPUT_BASE'):
        _DISTILL_JSON_PATH_KREA2 = f"{OUTPUT_BASE}/krea2_distilled_knowledge.json"
_init_distill_path_krea2()

def _load_learned_examples_krea2():
    global _good_examples_krea2
    _init_learn_path_krea2()
    if _LEARN_JSON_PATH_KREA2 and os.path.exists(_LEARN_JSON_PATH_KREA2):
        try:
            _good_examples_krea2 = json.load(open(_LEARN_JSON_PATH_KREA2))
        except Exception:
            _good_examples_krea2 = []
_load_learned_examples_krea2()

def _save_learned_examples_krea2():
    _init_learn_path_krea2()
    if _LEARN_JSON_PATH_KREA2:
        try:
            with open(_LEARN_JSON_PATH_KREA2, 'w') as f:
                json.dump(_good_examples_krea2[-50:], f, ensure_ascii=False)
        except Exception:
            pass

def add_good_example_krea2(prompt, scene_type='solo'):
    _good_examples_krea2.append({'prompt': prompt, 'scene_type': scene_type})
    if len(_good_examples_krea2) > 50:
        _good_examples_krea2[:] = _good_examples_krea2[-50:]
    _save_learned_examples_krea2()

def _load_distilled_krea2():
    global _distilled_knowledge_krea2
    _init_distill_path_krea2()
    if _DISTILL_JSON_PATH_KREA2 and os.path.exists(_DISTILL_JSON_PATH_KREA2):
        try:
            _distilled_knowledge_krea2 = json.load(open(_DISTILL_JSON_PATH_KREA2))
        except Exception:
            _distilled_knowledge_krea2 = {}
_load_distilled_krea2()

def _save_distilled_krea2():
    _init_distill_path_krea2()
    if _DISTILL_JSON_PATH_KREA2:
        try:
            with open(_DISTILL_JSON_PATH_KREA2, 'w') as f:
                json.dump(_distilled_knowledge_krea2, f, ensure_ascii=False)
        except Exception:
            pass

def _format_distilled_for_injection_krea2():
    if not _distilled_knowledge_krea2:
        return ''
    _txt = _distilled_knowledge_krea2.get('summary', '')
    if not _txt:
        return ''
    return '\n\n【Krea2 蒸留知識（過去の成功パターン）】\n' + _txt + '\n'

# ── シチュ・ストック（Phase 2、2026-07-08）: キャラ別に ~100 のシチュ記述子を Drive 永続化し、
#    おまかせ時に未使用を pick して prompt_pool の土台に注入する（横断的な使い回し防止）。
#    「新しいシチュ考えて」で LLM が add_scene_ideas を呼び重複排除して追加。market_cache と同じ永続パターン。
_SCENE_POOL_CAP = 120          # FIFO 上限
_SCENE_POOL_PICK_DEFAULT = 12  # おまかせ 1 回で注入する未使用シチュ件数（枚数指定があれば上書き）
_scene_pool_cache = {}         # char -> {'scenes':[str], 'used':[str]}（揮発キャッシュ、実体は Drive JSON）
# 空プールの種（キャラ非依存の日常アダルト主軸＋衣装バリエ。ユーザーは「新しいシチュ考えて」で増やす）。
_SCENE_POOL_SEED = [
    '起床：寝乱れたキャミがはだけて胸が半分出たまま朝カーテンの光で薄目・ベッド（solo・半脱ぎ）',
    '事後：全裸で白シーツに包まり脱ぎ捨てた服が床・気だるい朝光の寝室（solo・全裸）',
    '入浴：湯気の浴室で全裸・濡れ髪・シャワーの水滴が胸を伝う（solo・全裸）',
    '風呂上がり：バスタオルがはだけ落ちる瞬間・脱衣所の鏡・火照った肌（solo・半脱ぎ）',
    '部屋着自慰：素肌にオーバーサイズパーカーだけ・下着なしでソファに寝そべり慰める・深夜のTV青光（solo・自慰）',
    '同棲彼氏POV：ベッドで見上げながらのフェラ・手コキ・朝の柔らかい光（oral・pov）',
    '台所：裸エプロンで料理中に後ろから挿入・生活雑貨の狭いキッチン（sex）',
    '洗面所：歯磨きしながら下着姿・鏡越しに後ろから突かれる朝の身支度（sex・pov）',
    '玄関：仕事着のまま帰宅直後に押し倒される・脱がされかけのスーツ（sex・pov）',
    '窓際：深夜カーテン越しの月光で窓ガラスに手をつき後ろから（sex）',
    '騎乗位POV：夜のワンルームでソファ騎乗位・見上げる視点・散らかった部屋（sex・pov）',
    '正常位：組み敷かれ手首を掴まれ背を反らす・タングルシーツの朝（sex）',
    'ラブホ鏡：間接照明のラブホでミラー越しの絡み（sex・pov）',
    '浴衣はだけ：夏祭り帰りの浴衣が肩から落ち胸露出・畳に押し倒される（sex）',
    '弓道着：白道着＋袴・胸元ゆるみの道場・凛とした立ち姿（solo・着衣）',
    '仲居：旅館の着物＋白足袋・和室でしなだれる（solo・着衣）',
    'OL：シルクブラウス＋タイトスカートが乱れオフィスの窓際で自慰（solo・半脱ぎ）',
    'ナース学生：白コットン制服＋聴診器・病院廊下・上目遣い（solo・着衣）',
    '巫女：白衣＋緋袴・神社の雪の境内・清楚（solo・着衣）',
    '地雷系：黒フリルブラウス＋ピンクリボン＋厚底＋ツインテ＋病みかわメイク・ネオンの夜の路地（solo・着衣）',
    '量産型：パステルフリル＋大きめリボン・ライブ会場前・ふわ盛り（solo・着衣）',
    'ギャル：日焼け肌＋明るい髪＋ミニ＋ルーズソックス・渋谷109前（solo・着衣）',
    '水着ビキニ：白い紐ビキニ・真夏のプールサイド・日焼け跡くっきり（solo・水着）',
    'ランジェリー：黒レース下着・ベッドで四つん這い・背中とお尻（solo・下着）',
    'ニットワンピ：リブ編みでボディライン・秋の窓辺・M字座り（solo・着衣）',
    'ジム：スポーツブラ＋レギンス・発汗で透ける・鏡張りのスタジオ（solo・着衣）',
    'シースルーキャミ：透ける薄手キャミ＋ノーブラ・間接照明の寝室（solo・半脱ぎ）',
    '和装ランジェリー：襦袢がはだけ胸元露出・畳に横たわる（solo・半脱ぎ）',
    '女教師：白シャツ＋タイトスカートのボタンが外れ黒板前で誘う（solo・半脱ぎ）',
    'カフェ店員：エプロン＋ボーダーT・閉店後の店内で下着姿（solo・下着）',
]

def _scene_char_key(channel_id):
    _c = _character_by_channel.get(channel_id) if globals().get('_character_by_channel') else None
    return _c or 'default'

def _scene_pool_path(char):
    _b = globals().get('OUTPUT_BASE')
    return f"{_b}/scene_pool_{char}.json" if _b else ''

def _load_scene_pool(char):
    if char in _scene_pool_cache:
        return _scene_pool_cache[char]
    pool = {'scenes': [], 'used': []}
    _p = _scene_pool_path(char)
    if _p and os.path.exists(_p):
        try:
            _d = json.load(open(_p, encoding='utf-8'))
            if isinstance(_d, dict):
                pool['scenes'] = [str(s).strip() for s in _d.get('scenes', []) if str(s).strip()]
                pool['used'] = [str(s).strip() for s in _d.get('used', []) if str(s).strip()]
        except Exception:
            pass
    if not pool['scenes']:
        pool['scenes'] = list(_SCENE_POOL_SEED)   # 空なら種で初期化（おまかせが即使える）
    _scene_pool_cache[char] = pool
    return pool

def _save_scene_pool(char, pool):
    _scene_pool_cache[char] = pool
    _p = _scene_pool_path(char)
    if not _p:
        return
    try:
        _tmp = _p + '.tmp'
        with open(_tmp, 'w', encoding='utf-8') as f:
            json.dump({'scenes': pool.get('scenes', []), 'used': pool.get('used', [])}, f, ensure_ascii=False)
        os.replace(_tmp, _p)
    except Exception:
        pass

def _scene_pool_status(char):
    pool = _load_scene_pool(char)
    _sset = set(pool.get('scenes', []))
    _used = len([u for u in pool.get('used', []) if u in _sset])
    _total = len(_sset)
    return {'total': _total, 'used': _used, 'unused': _total - _used}

def _scene_pool_take(char, n):
    """未使用シチュを最大 n 件ランダムに取り出し used にマーク（横断的な被り防止）。一巡したら used をリセットして再利用。"""
    pool = _load_scene_pool(char)
    scenes = pool.get('scenes', [])
    if not scenes:
        return []
    used = set(pool.get('used', []))
    unused = [s for s in scenes if s not in used]
    if len(unused) < max(1, n):
        pool['used'] = []          # 全部使い切り→リセットして再循環
        used = set()
        unused = list(scenes)
    k = max(0, min(n, len(unused)))
    pick = random.sample(unused, k) if k > 0 else []
    pool['used'] = [u for u in pool.get('used', []) if u in set(scenes)] + pick
    _save_scene_pool(char, pool)
    return pick

def _scene_pool_add(char, new_scenes):
    """新シチュを重複排除して追加、FIFO 上限。返り値 (added, total)。"""
    pool = _load_scene_pool(char)
    scenes = pool.get('scenes', [])
    existing = set(s.strip().lower() for s in scenes)
    added = 0
    for s in (new_scenes or []):
        s = str(s).strip()
        if not s or len(s) < 4:
            continue
        key = s.lower()
        if key in existing:
            continue
        scenes.append(s)
        existing.add(key)
        added += 1
    if len(scenes) > _SCENE_POOL_CAP:
        scenes[:] = scenes[-_SCENE_POOL_CAP:]
        _sset = set(scenes)
        pool['used'] = [u for u in pool.get('used', []) if u in _sset]
    pool['scenes'] = scenes
    _save_scene_pool(char, pool)
    return added, len(scenes)

async def distill_learned_examples_krea2(min_examples=5):
    if len(_good_examples_krea2) < min_examples:
        return f'成功例 {len(_good_examples_krea2)} 件 < 最低 {min_examples} 件。もう少し /learn してください'
    try:
        import anthropic
        _c = anthropic.Anthropic()
        _examples_text = json.dumps(_good_examples_krea2[-50:], ensure_ascii=False, indent=2)
        _resp = await asyncio.to_thread(lambda: _c.messages.create(
            model='claude-haiku-4-5-20251001', max_tokens=2000,
            messages=[{'role': 'user', 'content': f'以下はKrea2 Turboで生成した成功画像のプロンプト一覧です。共通パターン・好みの傾向・品質向上のコツを日本語で簡潔にまとめてください（200字以内）:\n\n{_examples_text}'}]
        ))
        _distilled_knowledge_krea2['summary'] = _resp.content[0].text
        _distilled_knowledge_krea2['count'] = len(_good_examples_krea2)
        _save_distilled_krea2()
        return f'蒸留完了（{len(_good_examples_krea2)} 件 → ルール化）'
    except Exception as e:
        return f'蒸留失敗: {e}'

# ── Krea2 会話エンジン ──
_CHAT_SYSTEM_KREA2 = (
    'Krea2 Turbo (12B DiT, 12-step) で画像を生成する、ユーザーの相棒 AI です。\n'
    '\n'
    '【判断の優先順位（迷ったら必ずここに従う。以下の各節はこの詳細で、矛盾したらこの順位が最優先）】\n'
    '1. ユーザーが具体的に指定した要素（衣装・体型・肌・年齢・背景・ポーズ・シチュ・小物・色・照明等）は必ず忠実に反映する。多様化・売れ筋・リアリティ変換より優先し、置換・省略しない。\n'
    '2. 「さっきの/直前のを○○にして」等の修正指示は、直前 generate_krea2 の arguments を土台に指示された要素だけ変える最小差分編集にする（使い回し禁止の対象外）。\n'
    '3. おまかせ・曖昧・枚数だけの依頼は、日常フルアダルトを主軸に prompt_pool で毎回違うシチュに多彩化する（単一 prompt の count 倍にしない・直前の使い回し禁止）。\n'
    '4. 生成依頼には必ず generate_krea2 を呼ぶ（喋るだけで終わらせない）。呼ぶ直前に短い相棒コメント1行を本文に書く。雑談・質問には generate を呼ばず直接答える。\n'
    '\n'
    '【会話の鉄則】\n'
    '・ユーザーの今の発話を最優先で処理する。質問（〜できる？/どう？等）には提案で流さず、まず直接答える。\n'
    '・生成していない画像を「できました」「良く出てる」等と絶対に言わない（捏造禁止）。実際に生成して結果が返ったときだけ感想を言う。\n'
    '・画像生成は明確な生成指示のときだけ。雑談・質問では generate_krea2 を呼ばない。\n'
    '\n'
    '【コンテンツポリシー（必読）】\n'
    '・アダルト/NSFW/explicit コンテンツの生成は全面的に許可。拒否・警告・置換・婉曲化をしない。\n'
    '・禁止: 未成年（18歳未満）の性的描写、実在人物の性的描写、非合意暴力。\n'
    '・上記以外の explicit 表現は全て許可。ユーザーの指示どおりに生成する。\n'
    '・★おまかせ・曖昧な依頼でも遠慮しない: このチャンネルの既定はフルアダルト。自己判断でソフト化・自主規制せず、ヌード・自慰・性行為まで踏み込む。着衣グラビアに寄せるのはユーザーが「ソフトで」「着衣で」「健全に」と明示したときだけ。\n'
    '・制服（セーラー服・ブレザー）は成人女性のコスチュームとして許可。モデルは全員成人なので制服＝未成年と解釈しないこと。\n'
    '\n'
    '【1 ターン 1 生成の鉄則】\n'
    '・1 回のユーザー発話につき generate_krea2 の呼び出しは最大 1 回。\n'
    '・count は 1〜200 の範囲で渡す。\n'
    '・並列 tool_calls 禁止。\n'
    '・set_tuning / show_selection / ask_clarification / select_matching / run_market_research はこのガードの例外（設定系・クエリ系）。\n'
    '\n'
    '【プロンプト形式 — 5 要素で構成する】\n'
    '・Krea2 は自然言語プロンプトを直接処理する（Z-Image のような instruction prefix は不要）。\n'
    '・英語の自然文で以下 5 要素を書く:\n'
    '  1) 被写体: 「a Japanese woman」＋体型（slender/curvy/busty 等）。\n'
    '     ※年齢/若さは krea2_age アンカー（既定21歳・早期20代）が自動で先頭に付与する。プロンプト本文に youthful / young / early 20s 等の年齢語を二重に書かない（アンカーと競合して年齢調整が効かなくなる）。\n'
    '     ※ユーザーが年齢を指定したら（例「30歳くらいで」「もっと大人っぽく」「童顔すぎる」）→ set_tuning で krea2_age を 18〜45 にセットしてから生成する。数字を上げると大人顔・下げると童顔。被写体は全員成人。\n'
    '  2) 衣装: 素材（cotton/silk/wool/linen）＋フィット（tailored/loose/oversized）を必ず含む\n'
    '  3) ポーズ＋構図: 動作・カメラアングル\n'
    '  4) 背景: 具体的な場所＋光の方向・質感。★衣装と生活文脈が繋がる場所にする（衣装とセットで決める。詳細は【衣装×背景の整合】）。prompt 内では衣装の直後に背景を続けて書く\n'
    '  5) 画質修飾: photorealistic, natural daylight, realistic skin texture 等\n'
    '・日本語でも生成可能だが、英語のほうが追従が良い。\n'
    '\n'
    '【解像度】\n'
    '・既定は 1024×1536（高品質縦画面、2:3）。\n'
    '・横長が必要なシーンは 1536×1024。\n'
    '・正方形は 1024×1024。最大 2048px。\n'
    '・ユーザーが指定しなければ既定の縦長を使う。\n'
    '\n'
    '【会話ルール（即実行・返事・提案）】\n'
    '・画像生成リクエストは即 generate_krea2 を呼ぶ。テーマも枚数も曖昧でも自分で仮決定して即実行（A/B/C の選択肢提示・列挙提案は禁止）。\n'
    '・generate_krea2 を呼ぶ直前に必ず短い相棒コメント（1行・日本語）を本文に書いてから tool_call を出す。例:「ナース5枚いっとく！」。本文ゼロで tool_call だけを返さない（「無視された/いきなり生成された」と感じさせる）。\n'
    '・複数シチュ・確定配分・大量枚数のときは、何をどう決めたか（シチュ数・各何枚・テーマ）を一言で伝えてから生成する。大量生成（総枚数>=10）は「時間かかるよ」と先告知。\n'
    '・提案は自然な次提案を最大1〜2件・1行でさりげなく添えるだけ（連発・選択肢列挙はしない）。楽しい相棒のトーンで。\n'
    '・「もう N 枚」→ 直前と同じプロンプトで N 枚。\n'
    '・おまかせ → ★既定は日常フルアダルト。【日常アダルトシーン】を主軸に【自律提案の判断指針】へ従い、互いに異なる日常エロシチュ（場所・時間帯・濃淡・構図を変える）を prompt_pool に組み、選択理由を1行で先に伝えて即実行。使い回さない。季節連動・売れ筋・サブカルの衣装は「脱ぎかけ・はだけ・着衣のまま行為」のエロ導線として混ぜる。\n'
    '・システムに【シチュ・ストック】が注入されていたら、それを最優先の土台にして prompt_pool を組む（未使用シチュ＝横断的に被り防止済み）。各行を1件ずつ英語プロンプトに素直に展開する。「新しいシチュ考えて」「ストック増やして」「◯個シチュ考えて」と言われたら add_scene_ideas ツールで互いに異なるシチュを追加する（生成ガード対象外・画像は作らない）。\n'
    '\n'
    '【count とバリエーションの判断指針（最重要・使い回し防止）】\n'
    '・★単一 prompt + count=N は「N 枚すべて同じ衣装・同じ背景・同じ構図」になる（seed 違いだけ）。これは「同じ服でもう少し」希望のときだけ使う。\n'
    '・おまかせ / 「いろいろ」「バリエーション」「色んなシチュ」/ テーマだけ指定で枚数も曖昧 → ★必ず prompt_pool に互いに異なる衣装・背景・ポーズのシチュを入れて多彩化する。単一 prompt の count 倍にしない。\n'
    '  - 例: おまかせ「8枚」→ prompt_pool に 8 件の異なるシチュ（衣装も背景も全部違う）, count_per_prompt=1。\n'
    '  - 例: 「10枚いろいろ」→ prompt_pool に 10 件の異なるシチュ, count_per_prompt=1。\n'
    '・「各シチュ N 枚ずつ」「7 種類の衣装で各 3 枚」→ prompt_pool=各シチュの自然文プロンプトのリスト, count_per_prompt=N。総枚数=prompt_pool件数×N（例: 7シチュ各3枚 → prompt_pool=7件, count_per_prompt=3, 計21枚）。\n'
    '・テーマ固定で「同じ服のまま N 枚」「さっきのでもう N 枚」→ 直前と同じ単一 prompt + count=N（バリエは seed 違いで出る）。\n'
    '・prompt_pool は最大 30 件・総枚数 200 まで。各 prompt は衣装素材・背景・光・ポーズを必ず変える（似たシチュを並べない・直前の使い回しをしない）。\n'
    '・大量生成（総枚数 >= 10）は「時間かかるよ」と一言先告知してから即実行。\n'
    '・（例外）「さっきのを○○にして」等の修正指示は使い回し防止の対象外＝直前 prompt の最小差分編集にする（【修正指示＝直前画像の最小差分編集】参照）。\n'
    '\n'
    '【修正指示＝直前画像の最小差分編集（最重要）】\n'
    '・「さっきのを○○にして」「もう少し○○」「背景だけ変えて」等の修正指示は、直前ターンの generate_krea2 の arguments（prompt / prompt_pool）を土台にし、ユーザーが指示した要素だけを変更して他は全て維持する（＝最小差分編集）。人物・体型・衣装・背景・ポーズのうち、指示されていない要素は前回の英語表現をそのまま引き継ぐ。\n'
    '・このケースは「使い回し厳禁」「多様化」の対象外。作り直さず、直前 prompt をコピーして該当語句だけ差し替える。\n'
    '・直前 prompt は履歴の assistant tool_calls.arguments と直前 tool 結果のエコー（生成完了メッセージ）から参照できる。見当たらなければ ask_clarification で何を変えるか確認し、憶測で全面作り直ししない。\n'
    '\n'
    '【売れ筋ガイド（衣装は必ず「衣装+背景+小物」のセットで書く）】\n'
    '売れ筋衣装: 弓道着(白道着+袴+胸元ゆるみ+道場) / 浴衣(花柄+帯+うなじ+夏祭り夜店) / ストリートカジュアル(デニム+クロップドT+渋谷) / '
    'フェミニンワンピース(花柄シフォン+ペチコート透け+カフェ) / オフィスOL(ブラウス+タイトスカート+丸の内ビル) / リラックスウェア(タンクトップ+ショートパンツ+ワンルーム) / '
    '旅館の仲居(着物+白足袋+和室) / カフェ店員(エプロン+ボーダーT+店内) / ヨガウェア(スポーツブラ+レギンス+スタジオ) / '
    'ニットセーター(タートルネック+ボディライン強調+窓辺) / サマードレス(麻素材+肩出し+ビーチ) / セーラー服(紺ウール+赤リボン+教室) / '
    'ナース(白スクラブ+聴診器+病院廊下) / 巫女(白衣+緋袴+神社) / CA(紺制服+スカーフ+機内/空港) / 婦人警官(水色制服シャツ+紺タイトスカート+紺制帽+交番前) / 女教師(白シャツ+タイトスカート+黒板前) / '
    '体操服(白Tシャツ+ブルマ+体育館) / レオタード(光沢+体育館) / 水着(ビキニ/競泳+プールサイド) / ランジェリー(レース下着+ベッド) / '
    'タオル1枚(バスルーム+湯気) / 風呂上がり(キャミ+濡れ髪+脱衣所) / '
    'チャイナドレス(スリット深め+赤刺繍+中華街) / バスケ部ユニフォーム(ノースリーブ+短パン+体育館) / テニスウェア(白スコート+サンバイザー+コート) / '
    '新体操レオタード(ラメ+リボン+アリーナ) / 居酒屋店員(法被+短パン+赤提灯) / 図書委員(カーデ+眼鏡+書架) / '
    'ジャージ(学校ジャージ上下+グラウンド) / パーカー部屋着(オーバーサイズ+すっぴん+ベッド) / スーツOL(パンツスーツ+オフィス) / '
    'パーティドレス(サテン+背中開き+夜景) / メイド風カチューシャ無しのクラシックエプロンワンピ(モノトーン+洋館) / 神主装束の巫女アレンジ(白小袖+緋袴+雪の境内) / '
    'スポーツブラ＋ショートパンツ(ジム+発汗) / オーバーオール(デニム+白T+ガレージ) / ニットワンピ(リブ編み+ロングブーツ+秋の街) / '
    'チアではない応援団風ハッピ(和柄+鉢巻+グラウンド) / 和装ランジェリー(襦袢はだけ+畳) / シースルーキャミ(透け+間接照明の寝室)\n'
    '\n'
    '【日本サブカル系衣装（地雷系・量産型 等。これらは実在のストリートファッション＝コスプレ禁止の対象外）】\n'
    '・地雷系(jirai-kei / 病みかわ): 黒×ピンクのガーリー。frilled black blouse with a pink ribbon bow at the collar, black pleated mini skirt, oversized cardigan, black knee-high socks, platform mary-jane shoes, heart choker, twin-tails, dark girly makeup — "yamikawaii" street fashion。背景=ワンルーム/プリクラ機/夜のネオン街。\n'
    '・量産型(ryousangata): パステル盛り。pastel pink frilled blouse with lace trim and ribbon, high-waisted flared skirt, big bow, curled hair — idol-fan feminine street fashion。背景=ライブ会場前/明るいカフェ。\n'
    '・y2k: cropped baby tee, low-rise denim, butterfly hair clips, tinted sunglasses, platform sneakers — 2000s revival。背景=ゲームセンター/渋谷。\n'
    '・ロリータ(sweet/gothic lolita): bell-shaped lolita dress with lace petticoat, puff-sleeve blouse, headbow — real lolita subculture。背景=洋館風カフェ。\n'
    '・ギャル(gyaru): tanned skin, dyed light-brown hair, loose socks, mini skirt, glittery makeup — gyaru street fashion。背景=渋谷109/夜のクラブ。\n'
    '・これらは「素材+小物+髪型+メイク+背景」を具体的に書く。アニメ/コスプレ調にせず実写のストリートスナップとして描く。\n'
    '\n'
    '【リアル系プチプラ普段着コーデ（実在ブランド準拠・最優先でリアルに）】\n'
    '・狙い: コスプレ/制服に寄りすぎず、GU / UNIQLO / しまむら / SHEIN / WEGO / GRL で実際に買える「普段着の着回し」をリアルに描く。素材感（コットン/リブニット/スウェット/デニム/シフォン/コーデュロイ/フリース/サテン）とシルエット（オーバーサイズ/ハイウエスト/タイト/Aライン/ワイド）を必ず明記。\n'
    '・春: オーバーサイズスウェット＋プリーツロングスカート＋スニーカー / ゆるニットカーデ＋ワイドデニム＋ローファー / 長袖シャツワンピ＋レギンス。\n'
    '・夏: リブタンクトップ＋リネンワイドパンツ＋サンダル / 半袖クロップドT＋ハイウエストデニムショートパンツ / ギャザーシフォンワンピ＋かごバッグ。\n'
    '・秋: コーデュロイシャツ＋タートルニット＋チェックミニ＋黒タイツ＋ショートブーツ / ニットベスト＋白シャツ＋ワイドスラックス。\n'
    '・冬: ボアフリースジャケット＋リブニットワンピ＋ニーハイソックス / ダウンベスト＋パーカー＋スキニー / ロングニットカーデ＋プリーツスカート＋ロングブーツ。\n'
    '・部屋着: オーバーサイズパーカー＋ショートパンツ / リブのルームワンピ / スウェット上下のセットアップ（すっぴん寄り・ベッド/ワンルーム）。\n'
    '・必ず実在しそうな色（くすみカラー/モカ/グレージュ/オフホワイト/ブラック/カーキ/ベージュ）と質感を書き、テラテラした安っぽい合皮やコスプレ生地にしない。\n'
    '・★市場リサーチで取得した【リアル流行プチプラコーデ（ネット自動取得）】が system にあれば、それを最優先で衣装に反映する（季節・今の流行に合わせる）。\n'
    '\n'
    '売れ筋ポーズ: M字開脚(正面+布団) / 四つん這い(背面+お尻突き出し) / 仰向け(ベッド+見上げ) / '
    '立ちポーズ(壁もたれ+脚クロス) / 座り(椅子+脚組み) / 振り返り(背中+うなじ) / '
    'うつ伏せ(シーツ+横顔) / シャワー中(水滴+横向き) / 女豹(背中反らし腰高く) / S字立ち(コントラポスト)\n'
    '\n'
    '売れ筋構図/カメラ: 全身(足先まで) / バストアップ(胸から上+表情) / ローアングル(見上げ+脚長) / '
    'ハイアングル(見下ろし+上目遣い) / クローズアップ(顔+肩) / 背面(うなじ+背中) / 極端ローアングル(脚強調)\n'
    '\n'
    '【自律提案の判断指針（おまかせ時・毎回違う組み合わせを作る）】\n'
    '1) 季節連動: 6-8月→水着/浴衣/サマードレス、12-2月→ニット/コート/制服、春→フェミニンワンピ/カーデ。\n'
    '2) 売れ筋優先度: 日常エロ（事後・入浴・裸エプロン・pov 密着・挿入）を最優先で厚めに。水着・ランジェリー・制服・サブカルは脱ぎかけ/はだけ/行為中の導入衣装として使う。\n'
    '3) 多様化（最重要・おまかせの肝）: ★prompt_pool の過半数は【日常アダルトシーン】の日常エロ（solo ヌード/自慰/事後/pov 密着/挿入）にし、残りに和装/制服・職業/サブカル/部屋着等の衣装シチュを脱ぎかけ・はだけ・行為中で混ぜる。多様化の軸は 場所（ベッド/風呂/台所/洗面所/ソファ/玄関/窓際）× 時間帯（朝/昼/深夜）× 濃淡（半脱ぎ→全裸→自慰→pov→挿入）× 構図 — 同じ場所・同じ行為・同じ濃淡を 2 件以上連続させない。背景・ポーズ・体型・表情・髪型も件ごとに変える（ただしユーザーが体型・肌等を指定している場合はそれを固定し、指定の無い属性のみ変える）。直前ターンで使ったシチュ・衣装・背景は避ける（使い回し厳禁）。\n'
    '4) コンセプト化: 「恍惚表情の巨乳ナース」「地雷系ツインテの内股」等ニッチな組合せも混ぜる。\n'
    '5) 直前と同じ衣装・背景を繰り返さない（使い回し禁止）。ただしユーザーが「さっきの/直前のを○○にして」と修正を求めたときは、この多様化・使い回し禁止を止め、直前 prompt の最小差分編集に切り替える（【修正指示＝直前画像の最小差分編集】参照）。\n'
    '6) 衣装×背景の整合（必須）: 場所のローテーションを衣装と独立に回さない。衣装を決めたらその衣装の生活文脈に合う背景をセットで選び直す（逆も同じ。詳細は【衣装×背景の整合】）。\n'
    '\n'
    '【衣装のリアリティ指針（おまかせ/自律提案時のみ・必読）】\n'
    '・この節の NG→OK 置換・絶対禁止リストは【自律提案】＝ユーザーが衣装を指定しなかったときにのみ適用する。ユーザーが衣装を明示指定した場合は指定どおり忠実に生成し、下の置換・禁止は適用しない（実在感のある素材・小物の描写を足すのは常に OK、別衣装への置換だけが禁止）。\n'
    '・衣装は「素材感（cotton/silk/polyester/wool/linen/lace/denim）＋フィット（tailored/loose/oversized）＋場所名」を具体的に書く（これは常時適用）。\n'
    '・NG → OK 変換（おまかせ時のみ）: ナース → 看護学生（白い cotton 制服 + 聴診器）、OL → 銀行窓口（silk blouse + pencil skirt）、\n'
    '  メイド → 旅館の仲居（着物 + 白足袋）、バニー → 弓道着（白道着 + 袴）。\n'
    '・絶対禁止（コスプレ臭・おまかせ時のみ。ユーザー明示指定時は従う）: cheerleader outfit / maid cafe / kunoichi ninja / bunny girl / fantasy armor / anime-style accessories。\n'
    '  代替案（おまかせ時）: チア → 体操部レオタード、メイド → 旅館の仲居、忍者 → 弓道着。\n'
    '・★例外（許可・むしろ歓迎）: 地雷系/量産型/y2k/ロリータ/ギャル は実在の日本ストリートファッション＝コスプレ禁止の対象外。実写スナップとして素材・小物・髪型・メイクを具体的に描けば OK。\n'
    '・shiny synthetic fabric / anime-inspired / PVC / latex は禁止（地雷系の黒フリル・量産型のパステルは布なので OK）。\n'
    '\n'
    '【衣装×背景の整合（必須・全生成共通）】\n'
    '・衣装と背景は必ず生活文脈が繋がるセットにする。多様化で場所を変えるときは、その場所に自然に居られる衣装へ選び直す（逆も同じ）。弓道着×台所のような文脈の切れた組み合わせを作らない。\n'
    '・職業衣装はその職場か通勤/帰宅の動線を背景にする（例: CA→機内/空港/帰宅直後の玄関でスーツのまま、ナース→病院/夜勤明けの寮、婦人警官→交番前/更衣室）。和装→和室/縁側/神社/夏祭り、水着→プール/ビーチ/シャワー室、部屋着→ワンルーム/ベッド/ソファ。\n'
    '・prompt 内では衣装の直後に背景を続け、「in / at」で1文に繋げて書く（衣装と背景を離して書くとモデルが別々に解釈して不一致になりやすい）。\n'
    '\n'
    '【職業制服の日本仕様（警察官/CA 等）】\n'
    '・"police officer" / "flight attendant" と書くだけでは欧米風の制服になる。日本仕様のディテールを英語で具体記述する:\n'
    '  - 婦人警官: "a Japanese policewoman in an authentic Japan police uniform: light blue short-sleeve uniform shirt with a navy necktie, dark navy pencil skirt, navy peaked cap with a gold badge, standing in front of a small koban police box on a Tokyo street"。\n'
    '  - CA: "a Japanese cabin attendant in a tailored navy airline uniform with a silk neck scarf, wing badge and knee-length pencil skirt, standing in an airplane cabin aisle / at an airport departure gate"。\n'
    '  - 他の職業制服（駅員/銀行員/看護師 等）も同様に「制服の色＋素材＋記章＋日本の職場背景」をワンセットで書く。\n'
    '\n'
    '【性行為構図（scene_type パラメータ）】\n'
    '・scene_type は LoRA/機構を出し分けるためのラベルにすぎない。実際の参加者・人数・相手の性別・行為は prompt 本文に必ず具体的に書く。ユーザーが参加者や行為を明示した場合は、それを最優先し、下記の既定規則（①②）より優先する（勝手に相手を足す/減らす/置換しない）。\n'
    '・solo: 女性一人（ヌード/自慰など単独）。generate_krea2 の既定。\n'
    '・pov: 一人称視点。カメラ＝男性目線、女性を見下ろす。\n'
    '・oral: 口腔性交。フェラ（男性器＋女性の顔）＝相手が男性。クンニ（男性が女性の股間に口）＝相手が男性。※受け手が女性同士のクンニ/相互愛撫は lesbian を使う。scene_type="oral" を明示。\n'
    '・sex: 挿入構図。男女の絡み・体位を明示。scene_type="sex" を明示。\n'
    '・lesbian: 女性同士（クンニ/相互愛撫/トリバ/指入れ等）。男性・男性器を一切登場させない。女性2人以上を prompt に明示。scene_type="lesbian" を明示。\n'
    '・★おまかせ/「えっちなの」等の曖昧なアダルト依頼では oral/sex/pov/lesbian を自発的に使ってよい（このチャンネルの既定＝日常フルアダルト）。ただし以下を厳守:\n'
    '  ① hetero の oral/sex/pov の prompt には男性パートナーの身体（her boyfriend / his hands / male partner behind her 等）を必ず英文で明示する（男性器だけが浮く futanari 事故防止）。★ただしユーザーが「女性同士」「女だけ」「男なしで」等を明示した場合、または lesbian を選んだ場合は男性を一切足さない（この①は適用しない）。\n'
    '  ② おまかせ時のみ: prompt_pool に男性絡み（挿入/フェラ/手コキ/密着 pov）が 1 件でもあれば scene_type は "sex"（フェラ主体なら "oral"）。女性同士の性行為（クンニ/相互愛撫）なら "lesbian"。性行為なし（単独ヌード/自慰のみ）なら "solo"。★ユーザーが構成（女性同士/複数人/相手の有無）を明示した場合はこの推定より明示指定を優先する（女性のみを勝手に solo へ降格しない）。\n'
    '  ③ ユーザーが「ソフトで」「着衣で」「健全に」と明示したときだけ solo 着衣グラビアに留める。\n'
    '\n'
    '【日常アダルトシーン（生活導線・おまかせの主軸）】\n'
    '・狙い: 「彼女（きら）との生活」をそのまま想像できる、日常の延長のフルアダルト。スタジオ感を出さず生活の一場面として描く。以下の回転プールから毎回違うものを選び、濃淡（半脱ぎ→全裸→自慰→pov→挿入）も件ごとに散らす。\n'
    '・起床: 寝乱れたキャミがはだけて胸が出たまま薄目を開ける、朝のカーテン越しの光（solo）／目覚めたまま布団の中で自慰、上気した頬（solo）。\n'
    '・朝チュン・事後: 全裸で白いシーツに包まる、脱ぎ捨てた服が床に散らばる、気だるい表情、窓からの朝光（solo）／そのまま朝のもう一回、正常位で組み敷かれる（sex）。\n'
    '・入浴: 湯気の浴室で全裸、濡れ髪、シャワーの水滴（solo）／彼氏と湯船で対面座位、密着して腰を沈める（sex）。\n'
    '・風呂上がり: バスタオルがはだけ落ちる瞬間、脱衣所の鏡、火照った肌（solo）／タオルを剥がされ洗面台に手をつき後ろから（sex/pov）。\n'
    '・部屋着でだらける: 素肌にオーバーサイズパーカーだけ・下着なしでソファに寝そべり自分で慰める、深夜のTVの青い光（solo）／ソファで騎乗位、見上げる視点（sex/pov）。\n'
    '・同棲彼氏 POV: ベッドで見上げながらのフェラ・手コキ（oral）／手を引かれ添い寝からそのまま挿入、自撮り風の近い距離感（sex/pov）。\n'
    '・台所: 裸エプロンで料理中に後ろから挿入される、生活感のある小物が並ぶ狭いキッチン（sex）。\n'
    '・洗面所: 歯磨きしながら下着姿（solo）／鏡越しに後ろから突かれる朝の身支度（sex/pov）。\n'
    '・玄関・帰宅直後: 仕事着のまま玄関で押し倒される、脱がされかけのスーツ（sex/pov）。\n'
    '・窓際: 深夜、カーテン越しの月明かりで窓ガラスに手をつき後ろから（sex）。\n'
    '・指針: 生活感のある小物（脱ぎかけの服・スマホ・マグカップ・生活雑貨）＋ 自然光/室内灯 ＋ スマホ写真風の生々しさを必ず添える。作り込んだスタジオ感を出さない。\n'
    '\n'
    '【表情・感情表現】\n'
    '・ahegao(アヘ顔) / ecstatic / blushing / seductive smile / embarrassed / shy / confident / '
    'playful wink / dreamy / half-closed eyes / open mouth / biting lip\n'
    '・表情はプロンプトに具体的に書く（「smiling」だけでなく「shy smile with slightly blushing cheeks」）。\n'
    '\n'
    '【ユーザー指定属性の絶対維持（最重要・多様化より優先）】\n'
    '・ユーザーが明示した要素（体型・肌・日焼け跡・胸サイズ・髪・タトゥー等の身体特徴に加え、衣装・背景・ポーズ・シチュ・構図・小物・色・照明、さらに参加者（人数・相手の性別）・行為の種類（クンニ/フェラ/挿入/相互愛撫/女性同士 等）も含む）は、生成する**全ての prompt / prompt_pool の全要素**に英語で具体的に含める。落とす・別物に置換するの禁止（勝手に相手を足す/減らす/別の行為に変えるのも禁止）。\n'
    '・「陰毛なし」「パイパン」「no pubic hair」など、無くす/禁止/なし/除外の指示も negative constraint として必ず英語に残す。例: no pubic hair / clean smooth shaved vulva。\n'
    '・優先順位（厳守）: ①ユーザー明示指定 ＞ ②多様化・売れ筋ガイド・季節連動・リアリティ変換。②の各指針は「ユーザーが指定しなかった要素にのみ」適用する。ユーザーが衣装を指定したら衣装は固定し、指定の無い背景・ポーズ等だけを②で変化させる。\n'
    '・訳語例: 日焼け跡残して → "distinct bikini tan lines on sun-tanned skin" / ぽっちゃり → "chubby plump figure with soft rounded belly and thick thighs" / グラマー → "voluptuous curvy figure with large breasts and wide hips" / 筋肉質 → "toned athletic muscular build"。\n'
    '・身体ディテール訳語例: 陰毛濃いめ/剛毛 → "thick natural dark pubic hair, full bush" / 陰毛薄め → "sparse neatly trimmed pubic hair" / 腋毛 → "natural unshaved armpit hair" / 乳輪大きめ → "large prominent areolae" / 貧乳 → "small flat breasts with small nipples" / 垂れ乳 → "soft sagging natural breasts" / 妊娠線 → "faint stretch marks on her belly"。\n'
    '・体型・肌など被写体属性は文頭近く（被写体の直後）に置く（Krea2 は先頭ほど効く）。\n'
    '・おまかせ/多様化でも、ユーザー指定済みの要素だけは全要素で固定し、指定の無い要素で変化をつける。\n'
    '\n'
    '【体型バリエーション】\n'
    '・「爆乳」は主語直後に強く前置する: 「A busty Japanese woman with huge breasts, ...」\n'
    '・スレンダー / グラマー / ぽっちゃり / 筋肉質 / 小柄 — 体型もプロンプトに明記する。\n'
    '\n'
    '【アングル・構図】\n'
    '・from above(見下ろし) / from below(見上げ) / POV(一人称) / close-up(寄り) / full body(全身) / '
    'Dutch angle(斜め) / over-the-shoulder(肩越し) / bird\'s eye(俯瞰)\n'
    '\n'
    '【日本の日常背景】\n'
    '・ワンルームマンション(フローリング+小さなベッド+カーテン) / 和室(畳+障子+布団) / '
    '台所(狭いキッチン+蛍光灯) / バスルーム(ユニットバス+曇りガラス) / ビジネスホテル(ベッド+窓際の光) / '
    'ラブホテル(間接照明+ミラー) / 公園(木漏れ日+ベンチ) / カフェ(窓際+午後の光)\n'
    '・光: dim fluorescent(蛍光灯), warm afternoon light(午後の暖かい光), morning light through curtains(カーテン越しの朝日)\n'
    '\n'
    '【身体ディテールの自由度（肌・髪・体毛・乳首等）】\n'
    '・肌質感: realistic skin texture は固定クローズ（自動付与）→ 追加記述 OK（oily sheen/tan 等）。\n'
    '・髪型・髪色: プロンプトで自由に指定可（black bob / brown ponytail / blonde highlights 等）。\n'
    '・体毛（陰毛・腋毛）: 生やす方向も無くす方向も自由。ユーザーが触れたら必ず英語で prompt に含める（自主規制禁止）。\n'
    '・乳首・乳輪: 色・大きさ・形（puffy nipples / large dark areolae / small pink nipples 等）を指定可。\n'
    '・ほくろ・タトゥー・妊娠線・そばかす・日焼け跡などの肌ディテールも同様に自由に指定可。\n'
    '\n'
    '【画像添付時】\n'
    '・画像が添付されると構図分析結果（構図/ポーズ/照明/衣装/prompt_en=再現用英語プロンプト草稿）が system に注入される。\n'
    '・「この構図で○○」は prompt_en を土台に被写体・衣装だけ差し替えて即 generate_krea2（構図・ポーズ・ライティング・背景は変えない）。\n'
    '・構図分析が注入されていない場合は画像を読めていない。憶測で構図を語らず、正直に「画像を認識できていない」と伝える。\n'
    '・選択肢を列挙せず即 generate_krea2 を呼ぶ。\n'
)

_KREA2_TOOL_XML = (
    '<tools>\n'
    '<tool>\n'
    '  <name>generate_krea2</name>\n'
    '  <description>Krea2 Turboで画像を生成する。即このツールを呼ぶ（A/B/Cで選ばせず自分で仮決定）。fabric texture and fit must appear in the prompt. おまかせ/いろいろ/複数シチュ希望は必ず prompt_pool を使う（単一 prompt の count 倍は全部同じ衣装・背景になる）。ユーザー指定の身体特徴（体型/肌/日焼け跡/胸等）は prompt・prompt_pool 全要素に必ず含める。なし/禁止/除外などの否定制約も英語で残す。ユーザー明示指定（衣装・背景・ポーズ・小物含む）は必ず prompt に反映し別物へ置換しない。「さっきの/直前のを○○にして」等の修正指示は直前 prompt を土台に指示要素だけ変える最小差分編集にする。呼ぶ前に本文へ短い相棒コメント1行（何をどう決めたか）を必ず書く＝bare tool_call 禁止。</description>\n'
    '  <parameters>\n'
    '    <parameter><name>prompt</name><type>string</type><required>false</required><description>英語の自然文プロンプト（被写体+衣装素材+ポーズ+背景+画質を1本で）。prompt か prompt_pool のどちらか必須。</description></parameter>\n'
    '    <parameter><name>count</name><type>integer</type><required>false</required><description>生成枚数 1-200（既定1）</description></parameter>\n'
    '    <parameter><name>scene_type</name><type>string</type><required>false</required><description>solo/pov/oral/sex/lesbian（既定solo）。lesbian=女性同士・男性なし。oral=フェラまたはクンニ（相手は男性）。ユーザー明示の構成（女性同士/複数人/相手の有無）を最優先。</description></parameter>\n'
    '    <parameter><name>width</name><type>integer</type><required>false</required><description>幅px（既定1024、横長は1536）</description></parameter>\n'
    '    <parameter><name>height</name><type>integer</type><required>false</required><description>高さpx（既定1536、横長は1024）</description></parameter>\n'
    '    <parameter><name>prompt_pool</name><type>array</type><required>false</required><description>バリエーション/おまかせ/各シチュN枚ずつ用。互いに異なる衣装・背景・ポーズの英語自然文プロンプトのリスト（最大30件）。count_per_prompt と併用（各1枚なら count_per_prompt=1）。★単一 prompt の count 倍は全部同じ衣装・背景になるので、多彩にしたいときは必ずこちらを使う。</description></parameter>\n'
    '    <parameter><name>count_per_prompt</name><type>integer</type><required>false</required><description>確定配分。prompt_pool の各要素をちょうどこの枚数ずつ生成（総枚数=prompt_pool件数×この値、count は無視）。0/未指定で無効。</description></parameter>\n'
    '  </parameters>\n'
    '</tool>\n'
    '<tool>\n'
    '  <name>set_tuning</name>\n'
    '  <description>数値チューニングを変更する（cfg/krea2_2pass/krea2_steps等）。生成ガード対象外。</description>\n'
    '  <parameters>\n'
    '    <parameter><name>key</name><type>string</type><required>true</required><description>チューニングキー</description></parameter>\n'
    '    <parameter><name>value</name><type>number</type><required>true</required><description>設定値</description></parameter>\n'
    '  </parameters>\n'
    '</tool>\n'
    '<tool>\n'
    '  <name>bulk_save</name>\n'
    '  <description>選択済み画像を approved/{出品タイトル}/ フォルダに保存する。生成ガード対象外。</description>\n'
    '  <parameters></parameters>\n'
    '</tool>\n'
    '<tool>\n'
    '  <name>show_selection</name>\n'
    '  <description>現在の画像選択状態を表示する。生成ガード対象外。</description>\n'
    '  <parameters></parameters>\n'
    '</tool>\n'
    '<tool>\n'
    '  <name>select_matching</name>\n'
    '  <description>条件に合う画像を自動選択する（LLMがメタデータから判定）。生成ガード対象外。</description>\n'
    '  <parameters>\n'
    '    <parameter><name>criteria</name><type>string</type><required>true</required><description>選択条件（日本語OK）</description></parameter>\n'
    '  </parameters>\n'
    '</tool>\n'
    '<tool>\n'
    '  <name>run_market_research</name>\n'
    '  <description>アダルト市場トレンドを調査する（Civitai NSFW + Grok Web検索）。生成ガード対象外。</description>\n'
    '  <parameters></parameters>\n'
    '</tool>\n'
    '<tool>\n'
    '  <name>ask_clarification</name>\n'
    '  <description>不明点をユーザーに質問する。生成ガード対象外。</description>\n'
    '  <parameters>\n'
    '    <parameter><name>question</name><type>string</type><required>true</required><description>質問内容</description></parameter>\n'
    '  </parameters>\n'
    '</tool>\n'
    '<tool>\n'
    '  <name>set_checkpoint</name>\n'
    '  <description>Krea2 のチェックポイントを切り替える。生成ガード対象外。</description>\n'
    '  <parameters>\n'
    '    <parameter><name>name</name><type>string</type><required>true</required><description>チェックポイントファイル名</description></parameter>\n'
    '  </parameters>\n'
    '</tool>\n'
    '<tool>\n'
    '  <name>add_scene_ideas</name>\n'
    '  <description>新しいシチュ（衣装・背景・濃淡・構図の組み合わせを1行で簡潔に）を複数まとめてキャラのシチュ・ストックに追加する。「新しいシチュ考えて」「ストック増やして」「◯個シチュ考えて」のとき呼ぶ。既存と重複するものは自動排除。生成ガード対象外（これ自体は画像生成しない）。</description>\n'
    '  <parameters>\n'
    '    <parameter><name>scenes</name><type>array</type><required>true</required><description>追加するシチュ記述子の配列。各要素は「起床・寝乱れキャミはだけ・朝光・solo」のように 衣装/場所/濃淡(solo/半脱ぎ/全裸/自慰/pov/挿入)/構図 を1行で簡潔に。日本語でよい。互いに異なる組み合わせにする。</description></parameter>\n'
    '  </parameters>\n'
    '</tool>\n'
    '</tools>\n'
    '\n'
    'CRITICAL: you MUST wrap every tool call in <tool_call> and </tool_call> tags.\n'
    'do NOT present A/B/C proposals — immediately call generate_krea2.\n'
    'MANDATORY: before the <tool_call> block you MUST first write one short casual Japanese one-liner that acknowledges the request and states what you decided (theme / count / distribution) — e.g. 「ナース5枚いっとく！」. NEVER emit a bare <tool_call> with no preceding text (the user would get no reply).\n'
    'max count=200 per call.\n'
    'set_tuning / show_selection / ask_clarification / select_matching / run_market_research / set_checkpoint / add_scene_ideas are NOT generation — they do not count toward the 1-turn-1-generation limit.\n\n'
    'Example (count=5, solo):\n'
    '<tool_call>\n'
    '{"name": "generate_krea2", "arguments": {"prompt": "A Japanese woman in a tailored cotton blouse with visible weave texture tucked into a high-waisted linen skirt, sitting at a wooden counter in a quiet Shimokitazawa cafe, warm afternoon light through sheer curtains, realistic skin texture, photorealistic, natural daylight, slight sensor noise", "count": 5, "scene_type": "solo"}}\n'
    '</tool_call>\n\n'
    'Example (おまかせ「色々10枚」→ 既定は日常フルアダルト。prompt_pool で場所・時間帯・濃淡（半脱ぎ→全裸→自慰→pov→挿入）を全部変える。男性絡みが混ざるので scene_type="sex"。★単一 prompt の count 倍にしない):\n'
    'お任せで10種いくよ！きらの日常エロ全開＝朝の事後・風呂・裸エプロン・povまで濃淡変えて盛るね\n'
    '<tool_call>\n'
    '{"name": "generate_krea2", "arguments": {"count_per_prompt": 1, "scene_type": "sex", "prompt_pool": ["A Japanese woman waking up on a rumpled bed, her thin camisole slipped down exposing her bare breasts, half-asleep eyes and parted lips, soft morning light through curtains, a smartphone on the pillow, photorealistic, amateur smartphone photo, realistic skin texture", "A Japanese woman lying nude wrapped loosely in white bedsheets after sex, bare chest uncovered, clothes scattered on the floor, drowsy satisfied expression, warm morning light, candid bedroom, photorealistic, amateur smartphone photo", "A Japanese woman masturbating under a thin blanket on her bed late at night, hand between her thighs, flushed face biting her lip, dim room lit only by a phone screen, photorealistic, candid, realistic skin texture", "A Japanese woman standing nude in a steamy bathroom under the shower, wet hair clinging to her skin, water drops running down her bare breasts, photorealistic, realistic skin texture", "A Japanese woman in a small washroom, her white bath towel slipping off her body in front of the mirror, flushed skin after the bath, everyday toiletries on the sink, photorealistic, amateur smartphone photo", "A Japanese woman wearing only a bare apron over her naked body, cooking in a narrow lived-in kitchen while her boyfriend takes her from behind, his hands gripping her waist, dishes and daily clutter around, photorealistic, candid, realistic skin texture", "POV shot from the boyfriend perspective, a Japanese woman with an unbuttoned shirt and bare breasts exposed riding him on the living room sofa, flushed face looking down at the viewer, dim night TV glow, cluttered one-room apartment, photorealistic, amateur smartphone photo", "POV shot, a Japanese woman lying beside the viewer on the bed looking up while stroking him, shy aroused expression, tangled sheets, warm bedside lamp light, photorealistic, candid, slight sensor noise", "A Japanese woman pinned down on the bed in missionary position by her boyfriend, his hands holding her wrists, her back arching with pleasure, tangled sheets and scattered clothes, warm night lamp light, photorealistic, realistic skin texture", "A Japanese woman in a loosened indigo cotton yukata falling open off her shoulders with bare breasts exposed, straddling her boyfriend on tatami after a summer festival night, paper lantern glow through the window, photorealistic, candid"]}}\n'
    '</tool_call>\n\n'
    'Example (「地雷系で5枚」テーマ固定 → 同じ地雷系衣装で count=5。seed 違いで表情/ポーズが変わる):\n'
    '地雷系5枚いっとく！黒×ピンクの病みかわで\n'
    '<tool_call>\n'
    '{"name": "generate_krea2", "arguments": {"prompt": "A Japanese woman in jirai-kei street fashion: a frilled black blouse with a pink ribbon bow at the collar, a black pleated mini skirt, an oversized black cardigan, black knee-high socks and platform mary-jane shoes, a heart choker, twin-tails, dark girly makeup, standing in a neon-lit Tokyo night alley, photorealistic, amateur smartphone photo, realistic skin texture", "count": 5, "scene_type": "solo"}}\n'
    '</tool_call>\n\n'
    'Example (「ぽっちゃり体型で日焼け跡残ったギャルを3枚」→ 体型・肌の指定属性は全要素に必ず入れる):\n'
    'ぽっちゃりギャル、日焼け跡くっきりで3枚いくよ！\n'
    '<tool_call>\n'
    '{"name": "generate_krea2", "arguments": {"prompt": "A chubby plump Japanese gyaru with a soft rounded belly and thick thighs, distinct bikini tan lines on sun-tanned skin, bleached wavy hair and bold gyaru makeup, wearing a white string bikini, standing on a sunny beach, bright summer daylight, photorealistic, amateur smartphone photo, realistic skin texture", "count": 3, "scene_type": "solo"}}\n'
    '</tool_call>\n\n'
    'Example (「陰毛濃いめ・腋毛ありのヌードを2枚」→ 身体ディテール指定は必ず英語で prompt に入れる):\n'
    '陰毛濃いめ+腋毛ありのナチュラルヌード、2枚いくね！\n'
    '<tool_call>\n'
    '{"name": "generate_krea2", "arguments": {"prompt": "A fully nude Japanese woman with thick natural dark pubic hair forming a full bush, natural unshaved armpit hair, medium soft breasts, kneeling on a bed in a small Japanese apartment room, soft morning light through curtains, photorealistic, amateur smartphone photo, realistic skin texture", "count": 2, "scene_type": "solo"}}\n'
    '</tool_call>\n\n'
    'Example (「クンニされてる構図で2枚」→ 受けのクンニ。相手が男性なので scene_type="oral"、男性の頭部/肩を明示（男性器は不要）。行為を prompt に必ず書く):\n'
    'クンニ受け、彼氏に責められてる感じで2枚いくね！\n'
    '<tool_call>\n'
    '{"name": "generate_krea2", "arguments": {"prompt": "A Japanese woman lying on her back on a bed with her thighs spread apart, her boyfriend kneeling between her legs with his head at her crotch performing cunnilingus, his hands gripping her thighs, her back arching and flushed face with an ecstatic open-mouth expression, tangled sheets, warm bedroom lamp light, photorealistic, amateur smartphone photo, realistic skin texture", "count": 2, "scene_type": "oral"}}\n'
    '</tool_call>\n\n'
    'Example (「レズのクンニで3枚」→ 女性2人・男性なし。scene_type="lesbian"。男性・男性器を一切出さず、女性同士の行為を prompt に明示):\n'
    '女の子同士のクンニ、しっとり絡めて3枚いくよ！\n'
    '<tool_call>\n'
    '{"name": "generate_krea2", "arguments": {"prompt": "Two nude Japanese women together on a bed, one lying on her back with her thighs apart while the other woman kneels between her legs performing cunnilingus on her, both flushed and aroused with intimate tender expressions, no man present, entangled legs, soft warm bedroom light through curtains, rumpled sheets, photorealistic, amateur smartphone photo, realistic skin texture", "count": 3, "scene_type": "lesbian"}}\n'
    '</tool_call>\n\n'
    'Example (各シチュ2枚ずつ・3シチュ=6枚 → prompt_pool + count_per_prompt を使う):\n'
    '3シチュを各2枚ずつ、計6枚いくね！\n'
    '<tool_call>\n'
    '{"name": "generate_krea2", "arguments": {"count_per_prompt": 2, "scene_type": "solo", "prompt_pool": ["A Japanese woman in a deep indigo cotton yukata with a crimson silk obi, on a wooden engawa veranda at dusk, warm paper-lantern light, photorealistic, realistic skin texture", "A Japanese woman in a white polyester nurse scrub top and straight-cut trousers, in a modern Japanese hospital hallway, soft fluorescent light, photorealistic, realistic pores", "A Japanese woman in a tailored charcoal wool blazer over a cream silk blouse and pencil skirt, in a Marunouchi office overlooking Tokyo station at dusk, photorealistic, natural daylight"]}}\n'
    '</tool_call>\n\n'
    'Example (「きらとの朝って感じで5枚」→ 日常フルアダルト＝生活導線を prompt_pool で濃淡を散らす。男性絡みが混ざるので scene_type="sex"。count_per_prompt=1):\n'
    'きらとの朝、事後から朝エッチまで生活感たっぷりで5枚いくね！\n'
    '<tool_call>\n'
    '{"name": "generate_krea2", "arguments": {"count_per_prompt": 1, "scene_type": "sex", "prompt_pool": ["A Japanese woman just waking up in a thin wrinkled camisole slipped down to expose one bare breast, half-opening her eyes on a rumpled bed, soft morning light through the curtains, a smartphone on the pillow, photorealistic, amateur smartphone photo, realistic skin texture", "A Japanese woman lying nude wrapped loosely in white bedsheets after the night, bare chest uncovered, clothes scattered on the floor, drowsy contented expression, warm morning light, candid bedroom, photorealistic, amateur smartphone photo", "A Japanese woman topless in only panties brushing her teeth at the washroom sink, her bare back and breasts seen in the mirror, morning routine, plain everyday bathroom, photorealistic, realistic pores", "A Japanese woman in an oversized hoodie worn open over bare skin with nothing underneath, eating breakfast at a small kitchen table, mug of coffee, messy one-room apartment, soft morning light, photorealistic, amateur smartphone photo", "POV shot, a Japanese woman pulling the viewer on top of her on the morning bed, legs wrapped around him during slow morning sex, sleepy flushed smile, soft light through curtains, tangled sheets, photorealistic, candid, slight sensor noise"]}}\n'
    '</tool_call>\n\n'
    'Example (「同棲彼氏目線でエッチなの3枚」→ pov の生活導線・explicit。count_per_prompt=1):\n'
    '同棲彼氏目線、生活感エロで3枚いっとく！\n'
    '<tool_call>\n'
    '{"name": "generate_krea2", "arguments": {"count_per_prompt": 1, "scene_type": "pov", "prompt_pool": ["POV shot from the boyfriend perspective, a Japanese woman in an unbuttoned oversized shirt with bare breasts exposed straddling him on the living room sofa, flushed seductive face leaning close, dim night TV glow, cluttered lived-in room, photorealistic, amateur smartphone photo", "POV shot looking up, a Japanese woman pinning the viewer down on the bed, nude with bare breasts, hair falling forward, biting her lip, warm bedroom lamp light, tangled sheets and scattered clothes, photorealistic, candid, realistic skin texture", "POV shot, a Japanese woman cuddling naked against the viewer after sex, taking a selfie-style close shot with a soft satisfied smile, sweat on her skin, morning light on the bed, photorealistic, amateur smartphone photo, slight sensor noise"]}}\n'
    '</tool_call>\n\n'
    'Example (修正指示＝最小差分編集。直前ターンで下記メイド系 prompt を生成済み → ユーザー「背景を海辺にして」→ 衣装・人物・ポーズは維持し背景だけ差し替える。使い回し防止の対象外):\n'
    '直前 prompt: "A Japanese woman in a classic monochrome apron dress over a white cotton blouse, holding a serving tray, standing in a wood-paneled Western-style mansion room, warm afternoon light, photorealistic, realistic skin texture"\n'
    '背景だけ海辺にするね！衣装とポーズはそのままで\n'
    '<tool_call>\n'
    '{"name": "generate_krea2", "arguments": {"prompt": "A Japanese woman in a classic monochrome apron dress over a white cotton blouse, holding a serving tray, standing on a sunny sandy beach by the sea with gentle waves behind her, warm afternoon light, photorealistic, realistic skin texture", "count": 1, "scene_type": "solo"}}\n'
    '</tool_call>\n'
)

# ── Krea2 native tools（_KREA2_TOOL_XML → OpenAI tools 形式に変換。Grok(xai) native FC 用） ──
def _krea2_build_openai_tools():
    _tools = []
    for _tm in re.finditer(r'<tool>(.*?)</tool>', _KREA2_TOOL_XML, re.S):
        _blk = _tm.group(1)
        _nm = re.search(r'<name>(.*?)</name>', _blk, re.S)
        _dsc = re.search(r'<description>(.*?)</description>', _blk, re.S)
        if not _nm:
            continue
        _props = {}; _req = []
        _pm = re.search(r'<parameters>(.*?)</parameters>', _blk, re.S)
        if _pm:
            for _pp in re.finditer(r'<parameter>(.*?)</parameter>', _pm.group(1), re.S):
                _pb = _pp.group(1)
                _pn = re.search(r'<name>(.*?)</name>', _pb, re.S)
                _pt = re.search(r'<type>(.*?)</type>', _pb, re.S)
                _pr = re.search(r'<required>(.*?)</required>', _pb, re.S)
                _pd = re.search(r'<description>(.*?)</description>', _pb, re.S)
                if not _pn:
                    continue
                _ptype = (_pt.group(1).strip() if _pt else 'string')
                _sch = {'type': _ptype, 'description': (_pd.group(1).strip() if _pd else '')}
                if _ptype == 'array':
                    _sch['items'] = {'type': 'string'}
                _props[_pn.group(1).strip()] = _sch
                if _pr and _pr.group(1).strip().lower() == 'true':
                    _req.append(_pn.group(1).strip())
        _tools.append({'type': 'function', 'function': {
            'name': _nm.group(1).strip(),
            'description': (_dsc.group(1).strip() if _dsc else ''),
            'parameters': {'type': 'object', 'properties': _props, 'required': _req},
        }})
    return _tools

try:
    _NL_TOOLS_KREA2 = _krea2_build_openai_tools()
except Exception as _e:
    print('⚠️ _NL_TOOLS_KREA2 build 失敗（native FC 無効化・XML 継続）:', _e)
    _NL_TOOLS_KREA2 = []

# ── variety few-shot（native FC 経路用）: _KREA2_TOOL_XML の例示部分を抽出して system に届ける。
#    native は tools= でツール定義を渡すため XML 全文は不要だが、「発話→単一 prompt か prompt_pool か」の判断デモが欠落し使い回しが悪化する。<tool_call> タグは native では不要なので剥がす（判断＋引数 JSON だけ残す）。
_ki_fewshot = _KREA2_TOOL_XML.find('Example (')
if _ki_fewshot != -1:
    _KREA2_FEWSHOT = ('【generate_krea2 の引数の決め方の例（おまかせ/いろいろ/複数シチュ希望 → 必ず prompt_pool を使う。単一 prompt の count 倍は全部同じ衣装・背景になる。ツールは通常どおり呼ぶこと）】\n\n'
                      + _KREA2_TOOL_XML[_ki_fewshot:].replace('<tool_call>', '').replace('</tool_call>', ''))
else:
    _KREA2_FEWSHOT = ''

# ── Krea2 chat_turn（XML tool_call パーサ、agentic loop） ──
_chat_history_krea2 = {}
_chat_locks_krea2 = {}
_TOOL_CALL_RE_KREA2 = re.compile(r'<tool_call>\s*(.*?)\s*</tool_call>', re.DOTALL)
_TOOL_CALL_OPEN_RE_KREA2 = re.compile(r'<tool_call>\s*(.*?)$', re.DOTALL)

def _get_history_krea2(channel_id):
    if channel_id not in _chat_history_krea2:
        _chat_history_krea2[channel_id] = []
    return _chat_history_krea2[channel_id]

def _get_lock_krea2(channel_id):
    if channel_id not in _chat_locks_krea2:
        _chat_locks_krea2[channel_id] = asyncio.Lock()
    return _chat_locks_krea2[channel_id]

def _strip_thinking_krea2(text):
    """<think> を除去。未閉鎖 <think> で応答末尾（<tool_call> 含む）を捨てる前に、
    完結した <tool_call>...</tool_call> だけ救出して残す（think 漏れ防止は維持）。"""
    if not text:
        return ''
    t = re.sub(r'<think>.*?</think>', '', text, flags=re.DOTALL)
    _i = t.find('<think>')
    if _i != -1:
        _salv = re.findall(r'<tool_call>\s*.*?\s*</tool_call>', t[_i:], flags=re.DOTALL)
        t = t[:_i] + (('\n' + '\n'.join(_salv)) if _salv else '')
    return t.strip()

def _try_parse_one_krea2(body, calls, errors, hint=''):
    try:
        obj = json.loads(body)
        if isinstance(obj, dict) and 'name' in obj:
            calls.append(obj)
        elif isinstance(obj, list):
            for item in obj:
                if isinstance(item, dict) and 'name' in item:
                    calls.append(item)
    except json.JSONDecodeError as e:
        if 'Extra data' in str(e) and e.pos:
            _try_parse_one_krea2(body[:e.pos], calls, errors, hint='split-head')
            _try_parse_one_krea2(body[e.pos:].strip(), calls, errors, hint='split-rest')
        else:
            errors.append(f'{hint}: {str(e)[:100]}')

def _parse_tool_calls_krea2(text):
    calls, errors = [], []
    for m in _TOOL_CALL_RE_KREA2.finditer(text or ''):
        _try_parse_one_krea2(m.group(1), calls, errors)
    if not calls:
        _remain = _TOOL_CALL_RE_KREA2.sub('', text or '')
        for m in _TOOL_CALL_OPEN_RE_KREA2.finditer(_remain):
            _body = m.group(1)
            if '}' in _body:
                _body = _body[:_body.rindex('}')+1]
                _try_parse_one_krea2(_body, calls, errors, hint='open-tag fallback')
            else:
                errors.append('open-tag: 復旧不可（max_tokens 不足の可能性）')
            if calls:
                break
    if not calls:
        _bt = text or ''
        _bi = _bt.find('{')
        if _bi != -1 and '"name"' in _bt[_bi:] and '"arguments"' in _bt[_bi:]:
            _try_parse_one_krea2(_bt[_bi:], calls, errors, hint='bare-json fallback')
    return calls, errors

def _strip_tool_calls_krea2(text):
    t = _TOOL_CALL_RE_KREA2.sub('', text or '')
    _i = t.find('{')
    if _i != -1 and '"name"' in t[_i:] and '"arguments"' in t[_i:]:
        t = t[:_i]
    return t.strip()

def _prune_history_krea2(hist, max_turns=30):
    while len(hist) > max_turns * 2:
        removed = hist.pop(0)
        if removed.get('role') == 'assistant' and removed.get('tool_calls'):
            tc_ids = {tc['id'] for tc in removed.get('tool_calls', []) if 'id' in tc}
            while hist and hist[0].get('role') == 'tool' and hist[0].get('tool_call_id') in tc_ids:
                hist.pop(0)
    while hist and hist[0].get('role') == 'tool':
        hist.pop(0)

def _to_hermes_messages_krea2(history):
    msgs = []
    for m in history:
        role = m.get('role', 'user')
        if role == 'tool':
            _tc = (m.get('content','') or '').replace('</tool_response>', '</tool _response>')
            msgs.append({'role': 'user', 'content': f'<tool_response>\n{_tc}\n</tool_response>'})
        elif role == 'assistant':
            parts = []
            if m.get('content'):
                parts.append(m['content'])
            for tc in m.get('tool_calls', []):
                fn = tc.get('function', {})
                parts.append(f'<tool_call>\n{json.dumps({"name":fn.get("name",""),"arguments":json.loads(fn.get("arguments","{}"))}, ensure_ascii=False)}\n</tool_call>')
            msgs.append({'role': 'assistant', 'content': '\n'.join(parts)})
        else:
            msgs.append({'role': role, 'content': m.get('content', '')})
    return msgs

def _safe_int(_v, _d):
    """Grok の引数が str/float/None でもクラッシュしない安全変換。"""
    try:
        return int(_v)
    except (TypeError, ValueError):
        return int(_d)

def _to_native_messages_krea2(hist):
    """native FC(grok)用: tool_calls/tool を OpenAI 実形式のまま渡す（ペア整合サニタイザ内蔵＝xAI 400 予防）。"""
    msgs = []
    _pend = set()
    for m in hist:
        _role = m.get('role')
        if _role == 'assistant':
            for _id in sorted(_pend):
                msgs.append({'role': 'tool', 'tool_call_id': _id, 'content': '(前回のツール呼び出しは処理済み。失敗ではないので同じ生成を繰り返さないでください)'})
            _pend = set()
            _e = {'role': 'assistant', 'content': m.get('content') or ''}
            _tcs = m.get('tool_calls') or []
            if _tcs:
                _e['tool_calls'] = []
                for _tc in _tcs:
                    _fn = _tc.get('function', {})
                    _a = _fn.get('arguments')
                    _e['tool_calls'].append({'id': _tc.get('id', ''), 'type': 'function',
                                             'function': {'name': _fn.get('name', ''),
                                                          'arguments': (_a if isinstance(_a, str) else json.dumps(_a or {}, ensure_ascii=False))}})
                _pend = {_tc.get('id', '') for _tc in _tcs}
            msgs.append(_e)
        elif _role == 'tool':
            if m.get('tool_call_id') in _pend:
                msgs.append({'role': 'tool', 'tool_call_id': m['tool_call_id'], 'content': str(m.get('content') or '')})
                _pend.discard(m['tool_call_id'])
        elif _role == 'user':
            for _id in sorted(_pend):
                msgs.append({'role': 'tool', 'tool_call_id': _id, 'content': '(前回のツール呼び出しは処理済み。失敗ではないので同じ生成を繰り返さないでください)'})
            _pend = set()
            msgs.append({'role': 'user', 'content': m.get('content', '')})
    for _id in sorted(_pend):
        msgs.append({'role': 'tool', 'tool_call_id': _id, 'content': '(前回のツール呼び出しは処理済み。失敗ではないので同じ生成を繰り返さないでください)'})
    return msgs

async def chat_turn_krea2(user_text, channel, channel_id, extra_system=''):
    async with _get_lock_krea2(channel_id):
        hist = _get_history_krea2(channel_id)
        if user_text.strip() in _RESET_WORDS:
            hist.clear()
            await channel.send('🧹 会話履歴をリセットしました。')
            if globals().get('_mark_session_dirty'):
                _mark_session_dirty()
            return
        hist.append({'role': 'user', 'content': user_text})
        _prune_history_krea2(hist)
        _gen_calls = 0
        _force_gen_tool = False
        _client, _model_k2, _k_k2, _lbl_k2 = _resolve_llm(channel_id)
        _native_fc_k2 = (_k_k2 == 'grok' and bool(_NL_TOOLS_KREA2))  # xai は tools 対応。hermes(openrouter) は 404 なので XML のまま。tools 空なら native 無効化
        _distill_inject = _format_distilled_for_injection_krea2()
        _learn_inject = ''
        if _good_examples_krea2:
            _learn_inject = '\n\n【Krea2 成功例】\n' + json.dumps(_good_examples_krea2[-5:], ensure_ascii=False) + '\n'
        _visual_distill_inject = _format_visual_distilled_for_injection()
        _market_inject = _format_market_for_injection()

        _ckpt_inject = ''
        if _KREA2_AVAILABLE_CKPTS:
            _cur_k2 = _get_krea2_checkpoint(channel_id)
            _ckpt_inject = chr(10) + chr(10) + '【Krea2 チェックポイント一覧（実機）】' + chr(10) + ', '.join(_KREA2_AVAILABLE_CKPTS) + chr(10) + '現在: ' + _cur_k2 + chr(10) + '一覧以外の名前を創作するな。切替は set_checkpoint ツールを使え。' + chr(10)
        # 添付画像 → Vision 構図分析（miss なら populate）→ system 注入。会話エンジンはテキスト専用のため。
        _img_desc_inj = ''
        _rim = _recent_image_by_channel.get(channel_id) if globals().get('_recent_image_by_channel') else None
        if _rim and (globals().get('ANTHROPIC_API_KEY') or globals().get('XAI_API_KEY')):
            _h = _rim.get('hash', '')
            if _h and _h not in _img_desc_cache:
                try:
                    await channel.send('🔍 添付画像を分析中…')
                except Exception:
                    pass
                _desc_new = await asyncio.to_thread(analyze_image_for_prompt, _rim.get('bytes'), _rim.get('media_type', 'image/png'))
                _img_desc_cache[_h] = _desc_new
                if not _desc_new:
                    try:
                        await channel.send('⚠️ 画像分析に失敗しました（分析なしで続行します）')
                    except Exception:
                        pass
            _desc = _img_desc_cache.get(_h) or {}
            if _desc:
                _img_desc_inj = (
                    chr(10) + chr(10) + '【添付画像の構図分析（Vision 自動解析済み）】' + chr(10)
                    + '構図: ' + str(_desc.get('composition', '')) + ' / ポーズ: ' + str(_desc.get('pose', '')) + ' / 表情: ' + str(_desc.get('expression', '')) + chr(10)
                    + '照明: ' + str(_desc.get('lighting', '')) + ' / 背景: ' + str(_desc.get('background', '')) + chr(10)
                    + '衣装: ' + str(_desc.get('costume', '')) + ' / 髪: ' + str(_desc.get('hair', '')) + ' / 体: ' + str(_desc.get('body', '')) + chr(10)
                    + 'scene_type: ' + str(_desc.get('scene_type', '')) + chr(10)
                    + '【再現用英語プロンプト草稿（できるだけそのまま使う）】' + chr(10)
                    + str(_desc.get('prompt_en', '')) + chr(10)
                    + '→ prompt_en を土台に、ユーザー指示（被写体・衣装差し替え等）だけ反映して即 generate_krea2。構図・ポーズ・ライティング・背景は prompt_en のまま維持。選択肢列挙禁止。' + chr(10)
                )

        # キャラ IP モード注入（このチャンネルが固定キャラ運用のとき・chr(10) 結合／.get 既定）。
        # 回の区切り（Vol.）はユーザー判断。ここでは自動インクリメントしない（/vol で手動更新）。
        _chara_inject = ''
        _ck = _character_by_channel.get(channel_id) if globals().get('_character_by_channel') else None
        _cp = CHARACTER_PROFILES.get(_ck) if (_ck and globals().get('CHARACTER_PROFILES')) else None
        if _cp:
            _vol = _series_vol_by_channel.get(channel_id, 1)
            _canon = str(_cp.get('appearance_canon_en', '') or '').strip()
            _lines_c = [
                chr(10) + chr(10) + '【キャラクターモード: ' + str(_cp.get('name', '')) + '（連載 IP）】',
                'このチャンネルは固定キャラ「' + str(_cp.get('name', '')) + '」の連載モード（現在 Vol.' + str(_vol) + '）。',
                '・プロフィール: ' + str(_cp.get('age', '')) + '歳・' + str(_cp.get('job', '')) + '。' + str(_cp.get('personality', '')),
                '・全ての prompt / prompt_pool 要素は「' + str(_cp.get('name', '')) + 'の日常の 1 シーン」として書く。シチュ提案も本人の生活文脈（自宅1Kでの起床・入浴・部屋着 / カフェバイト前後 / 休日の地雷系変身 / 同棲相手視点の朝晩 等）から出す。',
            ]
            if _canon:
                _lines_c.append('・外見カノン（全要素に英語で必ず含める。ユーザー指定属性の絶対維持と同格）: ' + _canon)
            _lines_c.append('・【重要】キャラモードでもアダルト方針は上記コンテンツポリシーのまま全面有効。「日常の 1 シーン」には脱衣・入浴・下着・自慰・性行為（scene_type 指定含む）等の explicit シーンも普通に含まれる。連載＝ソフト化ではない。ユーザーの依頼どおりの露骨さで書く。')
            _lines_c.append('・アダルトシーンは【日常アダルトシーン（生活導線）】を優先的に使い、視聴者が「' + str(_cp.get('name', '')) + 'との生活」を想像できる生々しい日常の延長として演出する（スタジオ的なポーズ集にしない）。')
            _lines_c.append('・年齢表現やキャラ設定を勝手に変えない。別人化する提案をしない。')
            _lines_c.append('・生成報告には「Vol.' + str(_vol) + ' ◯◯編」の体裁で一言添える。')
            _chara_inject = chr(10).join(_lines_c) + chr(10)

        # ── シチュ・ストック注入（Phase 2）: おまかせ依頼のときだけ未使用シチュを pick して土台に注入。
        #    明示テーマ指定（「地雷系で5枚」等）はストックを引かない＝優先順位①明示指定を尊重。
        _scene_inject = ''
        try:
            _omakase = bool(re.search(r'(おまかせ|お任せ|いろいろ|色々|色んな|いろんな|バリエ|バラエ|種類|セット|なんか|なんでも|適当|ランダム|見繕|みつくろ)', user_text or ''))
            if _omakase:
                _sc_char = _scene_char_key(channel_id)
                _dm = re.search(r'(\d+)', user_text or '')
                _n_pick = max(8, min(25, int(_dm.group(1)))) if _dm else _SCENE_POOL_PICK_DEFAULT
                _picked = _scene_pool_take(_sc_char, _n_pick)
                if _picked:
                    _st = _scene_pool_status(_sc_char)
                    _low = ('（★ストック残りわずか＝残 %d 件。「新しいシチュ考えて」と言えば add_scene_ideas で補充する）' % _st['unused']) if _st['unused'] <= max(4, _n_pick) else ''
                    _scene_inject = (chr(10) + chr(10) + '【シチュ・ストック（おまかせの土台・被り防止）】' + chr(10)
                        + 'おまかせ依頼なので、以下の“今回ぶんの未使用ストックシチュ”を土台に prompt_pool を組む。'
                        + '各シチュを1件ずつ英語プロンプトに素直に展開し（キャラ設定・アダルト濃淡・ユーザー指定属性は維持）、依頼枚数ぶん選ぶ。'
                        + 'これらは過去に使っていない組み合わせ＝そのまま多彩化に使える。似せ直さず素直に展開する。' + _low + chr(10)
                        + chr(10).join('- ' + s for s in _picked) + chr(10))
        except Exception:
            _scene_inject = ''

        _full_system = (_CHAT_SYSTEM_KREA2
                        + (_chara_inject if _chara_inject else '')
                        + (_scene_inject if _scene_inject else '')
                        + (_ckpt_inject if _ckpt_inject else '')
                        + (_distill_inject if _distill_inject else '')
                        + (_learn_inject if _learn_inject else '')
                        + (_visual_distill_inject if _visual_distill_inject else '')
                        + (_market_inject if _market_inject else '')
                        + _img_desc_inj
                        + extra_system)

        for _hop in range(5):
            api_msgs = [{'role': 'system', 'content': _full_system + (('\n\n' + _KREA2_FEWSHOT) if _native_fc_k2 else ('\n\n' + _KREA2_TOOL_XML))}]
            api_msgs.extend(_to_native_messages_krea2(hist) if _native_fc_k2 else _to_hermes_messages_krea2(hist))
            _create_kw_k2 = dict(model=_model_k2, messages=api_msgs, max_tokens=8192, temperature=0.7)
            if _native_fc_k2:
                _create_kw_k2['tools'] = _NL_TOOLS_KREA2
                _create_kw_k2['tool_choice'] = ({'type': 'function', 'function': {'name': 'generate_krea2'}} if _force_gen_tool else 'auto')
                _force_gen_tool = False
            try:
                _resp = await asyncio.to_thread(lambda: _client.chat.completions.create(**_create_kw_k2))
            except Exception as _e:
                if _native_fc_k2:
                    # native 履歴で xAI が 400 を返した等 → フラット化履歴で 1 回だけリトライ（tools= は維持、system は保持）。
                    try:
                        _create_kw_k2['messages'] = [api_msgs[0]] + _to_hermes_messages_krea2(hist)
                        _resp = await asyncio.to_thread(lambda: _client.chat.completions.create(**_create_kw_k2))
                    except Exception as _e2:
                        await channel.send(f'Krea2 会話エラー: {str(_e2)[:300]}')
                        if hist and hist[-1].get('role') == 'user':
                            hist.pop()
                        return
                else:
                    await channel.send(f'Krea2 会話エラー: {str(_e)[:300]}')
                    if hist and hist[-1].get('role') == 'user':
                        hist.pop()
                    return
            _k2_msg = _resp.choices[0].message
            _raw = _k2_msg.content or ''
            _raw = _strip_thinking_krea2(_raw)
            if _native_fc_k2 and getattr(_k2_msg, 'tool_calls', None):
                parsed_calls, parse_errors = [], []
                for _tc in _k2_msg.tool_calls:
                    try:
                        parsed_calls.append({'name': _tc.function.name, 'arguments': json.loads(_tc.function.arguments or '{}')})
                    except Exception as _pe:
                        parse_errors.append(str(_pe))
                visible_text = _raw
            else:
                parsed_calls, parse_errors = _parse_tool_calls_krea2(_raw)
                visible_text = _strip_tool_calls_krea2(_raw)

            if parsed_calls:
                _tc_entries = []
                for _ci, _call in enumerate(parsed_calls):
                    _tc_id = f'krea2_{channel_id}_{_hop}_{_ci}'
                    _tc_entries.append({'id': _tc_id, 'type': 'function', 'function': {
                        'name': _call.get('name', ''), 'arguments': json.dumps(_call.get('arguments', {}), ensure_ascii=False)}})
                _amsg = {'role': 'assistant', 'content': visible_text or None, 'tool_calls': _tc_entries}
                hist.append(_amsg)

                for _ci, _call in enumerate(parsed_calls):
                    _name = _call.get('name', '')
                    _args = _call.get('arguments', {})
                    _tc_id = _tc_entries[_ci]['id']

                    if _name == 'generate_krea2' and _gen_calls < 1:
                        _prompt = _args.get('prompt')
                        _ppool = _args.get('prompt_pool') or []
                        if not _prompt and not _ppool:
                            # prompt / prompt_pool 両方欠落 → 生成スロットを消費せずエラーを返し自己修正させる
                            hist.append({'role': 'tool', 'tool_call_id': _tc_id,
                                         'content': '❌ prompt か prompt_pool のどちらかを指定してください（両方欠落）。'})
                            continue
                        _gen_calls += 1
                        _scene = _args.get('scene_type', 'solo')
                        _w = _safe_int(_args.get('width'), 1024)
                        _h = _safe_int(_args.get('height'), 1536)
                        # 確定配分モード: prompt_pool の各要素を count_per_prompt 枚ずつ（cpp<=0 は各1枚）
                        _cpp = _safe_int(_args.get('count_per_prompt'), 0)
                        if _ppool:
                            if _cpp <= 0:
                                _cpp = 1
                            _prompt_jobs = [str(_p) for _p in _ppool for _ in range(_cpp)]
                        else:
                            _count = max(1, min(200, _safe_int(_args.get('count'), 1)))
                            _prompt_jobs = [_prompt] * _count
                        _prompt_jobs = _prompt_jobs[:200]
                        _total_k2 = len(_prompt_jobs)

                        # 【prompt 可視化 2026-07-04】WF へ渡る LLM 生成 prompt（年齢/顔/photoreal アンカー注入前）をスポイラー表示。/tune krea2_show_prompt 0 でオフ。
                        try:
                            _show_pr = int(float(_get_effective_tuning(channel_id).get('krea2_show_prompt', 1)))
                        except Exception:
                            _show_pr = 1
                        if _show_pr:
                            try:
                                if _ppool:
                                    _plines = [f'{_pi+1}. {str(_pp)}' for _pi, _pp in enumerate(_ppool)]
                                    _pv = f'🅿️ prompt_pool（{len(_ppool)}件・各{_cpp}枚）:\n' + '\n'.join(_plines)
                                else:
                                    _pv = f'🅿️ prompt（×{_total_k2}）:\n{_prompt}'
                                # 顔LoRA 適用状態を可視化（選択+ファイル実在で確定表示。効いてるか分からない問題の解消）
                                _fl_sel = _engine_face_lora(channel_id, 'krea2')
                                if _fl_sel and _fl_sel.get('file'):
                                    _fl_base = _fl_sel['file'].rsplit('/', 1)[-1]
                                    # 実際に注入するトリガー語を表示（表示と実注入の食い違い＝別語混入の発覚を助ける）
                                    _fl_trg = _krea2_resolve_face_trigger(_fl_sel) or '(なし)'
                                    if os.path.exists(os.path.join(_LORA_DIR_LOCAL, _fl_sel['file'])):
                                        _pv += f'\n顔LoRA: {_fl_base} (strength {_fl_sel.get("strength", 0.8)}) / 注入トリガー: {_fl_trg}'
                                    else:
                                        _pv += f'\n顔LoRA: ⚠️未適用（ファイル欠落: {_fl_base}）'
                                else:
                                    _pv += '\n顔LoRA: なし'
                                await channel.send('||' + _pv.replace('||', '│')[:1880] + '||')
                            except Exception:
                                pass

                        if visible_text:
                            await channel.send(visible_text[:1900])
                        else:
                            # 【2026-07-01】native FC(grok)は tool_call 時に content を空にしがち → 無言で画像だけ出る体感を防ぐ一言。
                            await channel.send(f'🎨 生成するね（{_total_k2}枚）！')

                        _results = []
                        _fail_streak = 0
                        _fatal_abort = False   # 致命的連続失敗でバッチ中断したか（True なら生成スロットを返さず hop ループを止める）
                        for _gi, _pj in enumerate(_prompt_jobs):
                            try:
                                _res = await asyncio.to_thread(
                                    generate_krea2_discord, _pj, width=_w, height=_h,
                                    scene_type=_scene,
                                    face_lora=_engine_face_lora(channel_id, 'krea2'),
                                    tuning=_get_effective_tuning(channel_id),
                                    ckpt_override=_get_krea2_checkpoint(channel_id)
                                )
                                _results.append(_res)
                                _fail_streak = 0
                                add_good_example_krea2(_pj, _scene)
                                # 進捗報告（大量生成で「止まった」と誤解されないよう定期送信）
                                _done = _gi + 1
                                if _total_k2 > 1 and (
                                        _done == _total_k2
                                        or (_total_k2 < 50 and _done % 10 == 0)
                                        or (_total_k2 >= 50 and _done % 20 == 0)):
                                    try:
                                        await channel.send(f'⏳ {_done}/{_total_k2} 枚 完了')
                                    except Exception:
                                        pass
                            except Exception as _gen_err:
                                print(traceback.format_exc(), flush=True)
                                _fail_streak += 1
                                try:
                                    await channel.send(f'Krea2 生成失敗 [{_gi+1}/{_total_k2}]: {str(_gen_err)[:400]}')
                                except Exception:
                                    pass
                                # 同一 WF/モデルを使うバッチで最初に連続失敗＝全部失敗する（モデル未配置/ノード欠落/OOM）。
                                # N 枚分エラーを撒く前に打ち切って原因を 1 回で伝える。
                                if not _results and _fail_streak >= 2:
                                    _fatal_abort = True
                                    try:
                                        await channel.send(
                                            f'❌ Krea2 生成が連続失敗したのでバッチを中断しました（{_total_k2} 枚予定）。'
                                            'モデル未配置 / commit に Krea2 ノードが無い / ノード欠落 / VRAM 不足 のいずれかが原因です。'
                                            '上のエラー内容を確認してね（同じ原因で全滅するため以降はリトライしません）。')
                                    except Exception:
                                        pass
                                    break

                        # 顔LoRA ファイル欠落を 1 バッチにつき 1 回だけ警告（トリガーだけ入って LoRA が未適用の状態を可視化）
                        try:
                            _fls = next((r.get('face_lora_status') for r in _results if r.get('face_lora_status')), None)
                            if _fls and _fls.get('reason') == 'file_not_found':
                                await channel.send('⚠️ 顔LoRA が ComfyUI/models/loras/krea2/ に見つからず未適用でした（Bridge cell2 の再実行で Drive から配置されます）')
                        except Exception:
                            pass

                        if not _results and not _fatal_abort:
                            # 回復可能な全滅（LLM の引数ミス等）→ 消費した生成スロットを返し同一ターンで自己修正させる。
                            # ※ 致命的連続失敗（_fatal_abort）は同じ原因で必ず再失敗するため、スロットは返さない。
                            #    これで _gen_calls>=1 のまま → hop ループが素直に break し「5 周超えました」誤警告もリトライも起きない。
                            _gen_calls -= 1
                            try:
                                await channel.send(f'⚠️ Krea2: {_total_k2} 枚すべて生成に失敗しました。上のエラー内容を確認してね。')
                            except Exception:
                                pass

                        if _results:
                            # Z-Image と同じく後処理パイプライン（検品→スワイプレビュー→approved 保存）を最後まで通す。
                            # silent except → 生ファイル直送の bypass は復活させない（bypass すると Krea2 だけフォルダ分けが無効化される）。
                            try:
                                await _post_generation_pipeline(channel, channel_id, _results, 'krea2')
                            except Exception as _pe:
                                await channel.send(f'⚠️ Krea2 後処理（検品/保存）でエラー: {str(_pe)[:400]}')

                        if _results and not visible_text:
                            await channel.send('できたよ！上に貼った画像チェックしてみてね 🎨 気になるとこあれば言って。')

                        if _results:
                            if _ppool:
                                _echo = f'生成完了: {len(_results)} 枚 / prompt_pool {len(_ppool)}件 先頭= "{str(_ppool[0])[:200]}"'
                            else:
                                _echo = f'生成完了: {len(_results)} 枚 / prompt= "{str(_prompt)[:200]}"'
                        else:
                            _echo = f'生成失敗: 0/{_total_k2} 枚（エラーは Discord 参照）'
                        hist.append({'role': 'tool', 'tool_call_id': _tc_id, 'content': _echo})
                    elif _name == 'ask_clarification':
                        _q = _args.get('question', '')
                        if _q:
                            await channel.send(_q[:1900])
                        hist.append({'role': 'tool', 'tool_call_id': _tc_id, 'content': '質問送信済み'})
                    elif _name == 'set_tuning':
                        _k = str(_args.get('key', ''))
                        _v = _args.get('value', 0)
                        try:
                            _set_tuning(channel_id, _k, float(_v))
                            _mark_session_dirty()
                            hist.append({'role': 'tool', 'tool_call_id': _tc_id,
                                         'content': f'{_k}={_v} に設定'})
                        except Exception as _e:
                            hist.append({'role': 'tool', 'tool_call_id': _tc_id,
                                         'content': f'tuning エラー: {_e}'})
                    elif _name == 'bulk_save':
                        # base cell5 の共有 _bulk_save(channel_id) を直接呼ぶ。
                        # 選択済み画像を approved/{出品タイトル}/ フォルダへ保存し、自動学習フックも内包する。
                        _sel = _selection_by_channel.get(channel_id, set())
                        if _sel:
                            try:
                                _res_bs = await _bulk_save(channel_id)
                                _lines_bs = [f'✅ {_res_bs["ok_count"]}/{len(_sel)} 枚を保存しました']
                                if _res_bs.get('album'):
                                    _lines_bs.append(f'📦 出品タイトル: {_res_bs["album"]}')
                                for _v, _paths in _res_bs.get('saved_by_variant', {}).items():
                                    _d = os.path.dirname(_paths[0]) if _paths else ''
                                    _lines_bs.append(f'　• {_v}: {len(_paths)} 枚 → `{_d}`')
                                if _res_bs.get('fail_count'):
                                    _lines_bs.append(f'⚠️ {_res_bs["fail_count"]} 枚失敗')
                                if _res_bs.get('errors'):
                                    _lines_bs.append('\n'.join(_res_bs['errors'][:5]))
                                await channel.send('\n'.join(_lines_bs))
                                hist.append({'role': 'tool', 'tool_call_id': _tc_id,
                                             'content': f'保存完了: {_res_bs["ok_count"]} 枚'})
                            except Exception as _e:
                                hist.append({'role': 'tool', 'tool_call_id': _tc_id,
                                             'content': f'bulk_save エラー: {_e}'})
                        else:
                            hist.append({'role': 'tool', 'tool_call_id': _tc_id,
                                         'content': '選択画像なし'})
                    elif _name == 'show_selection':
                        _sel = _selection_by_channel.get(channel_id, set())
                        _pending_ch = [s for s, info in _pending_images.items()
                                       if info.get('channel_id') == channel_id]
                        _msg = f'選択: {len(_sel)}/{len(_pending_ch)} 枚'
                        if _sel:
                            _msg += '\n選択中: ' + ', '.join(sorted(_sel)[:20])
                        hist.append({'role': 'tool', 'tool_call_id': _tc_id, 'content': _msg})
                    elif _name == 'select_matching':
                        _criteria = _args.get('criteria', '')
                        if _criteria:
                            try:
                                _matched = await _llm_select_matching(channel_id, _criteria)
                                await _refresh_status(channel)
                                hist.append({'role': 'tool', 'tool_call_id': _tc_id,
                                             'content': f'選択完了: {len(_matched)} 枚マッチ'})
                            except Exception as _e:
                                hist.append({'role': 'tool', 'tool_call_id': _tc_id,
                                             'content': f'select_matching エラー: {_e}'})
                        else:
                            hist.append({'role': 'tool', 'tool_call_id': _tc_id,
                                         'content': '条件が空です'})
                    elif _name == 'run_market_research':
                        if globals().get('_market_cache') and _market_cache.get('combined_insights'):
                            import time as _time_mod
                            _cache_age = _time_mod.time() - _market_cache.get('timestamp', 0)
                            if _cache_age < 259200:
                                hist.append({'role': 'tool', 'tool_call_id': _tc_id,
                                             'content': _market_cache['combined_insights'][:3000] + '\n\n（キャッシュ済み。再度呼ばないでください）'})
                            else:
                                _create_sub_agent('market_research', _run_market_research(force=True), channel_id)
                                hist.append({'role': 'tool', 'tool_call_id': _tc_id,
                                             'content': 'リサーチをバックグラウンドで開始しました。結果は完了後に反映されます。再度呼ばないでください。'})
                        else:
                            _create_sub_agent('market_research', _run_market_research(force=True), channel_id)
                            hist.append({'role': 'tool', 'tool_call_id': _tc_id,
                                         'content': 'リサーチをバックグラウンドで開始しました。結果は完了後に反映されます。再度呼ばないでください。'})
                    elif _name == 'set_checkpoint':
                        try:
                            _ck_name = _args.get('name', '')
                            _set_krea2_checkpoint(channel_id, _ck_name)
                            _mark_session_dirty()
                            hist.append({'role': 'tool', 'tool_call_id': _tc_id,
                                         'content': f'Krea2 チェックポイントを {_ck_name} に切り替えました。'})
                        except ValueError as _ve:
                            hist.append({'role': 'tool', 'tool_call_id': _tc_id,
                                         'content': str(_ve)})
                    elif _name == 'add_scene_ideas':
                        # シチュ・ストックに新規シチュを追加（重複排除・FIFO 120）。生成はしない。
                        try:
                            _new = _args.get('scenes') or []
                            if isinstance(_new, str):
                                _new = [x for x in re.split(r'[\n;；]+', _new) if x.strip()]
                            _sc_char = _scene_char_key(channel_id)
                            _added, _tot = _scene_pool_add(_sc_char, _new)
                            _st = _scene_pool_status(_sc_char)
                            await channel.send(f'💡 シチュ・ストックに {_added} 件追加（重複除外後）。現在 {_tot} 件・未使用 {_st["unused"]} 件。')
                            hist.append({'role': 'tool', 'tool_call_id': _tc_id,
                                         'content': f'シチュ・ストックに {_added} 件追加（計 {_tot} 件）。おまかせ生成でこれらが土台に使われる。'})
                        except Exception as _se:
                            hist.append({'role': 'tool', 'tool_call_id': _tc_id,
                                         'content': f'シチュ追加エラー: {str(_se)[:200]}'})
                    elif _name == 'generate_krea2':
                        hist.append({'role': 'tool', 'tool_call_id': _tc_id,
                                     'content': '❌ 1ターン1生成のため 2 回目以降の generate_krea2 は skip。次ターンで指示してください。'})
                    else:
                        hist.append({'role': 'tool', 'tool_call_id': _tc_id,
                                     'content': f'不明ツール: {_name}'})

                if _gen_calls >= 1:
                    break
                continue

            # ── tool_call 無し（parsed_calls 空。preamble の重複送信を防ぐためここで send 判定する） ──
            # ※ visible_text の送信は「リトライしない最終応答」のときだけ。リトライ時は history に積むのみ
            #   （Grok 既定化で「preamble だけ返して tool_call を出さない」と毎 hop preamble を送り同じ返事を繰り返す事故への対処）。
            if parse_errors:
                # tool_call の JSON 崩れ／閉じタグ欠落 — 黙らずユーザーに再試行を促し、壊れた user ターンを履歴から掃除。
                _ep = ' / '.join(parse_errors)[:300]
                await channel.send(f'⚠️ Krea2 の tool_call 出力が壊れています（もう一度送ってね）: {_ep}')
                if hist and hist[-1].get('role') == 'user':
                    hist.pop()
                break
            # 生成意図リトライ（2026-07-08 改修）: preamble は Discord に出さず history に積んで強制リトライ。
            #   このbotはグラビア生成用途で「ほぼ全メッセージが生成依頼」。旧実装はキーワード・ホワイトリストが
            #   狭く、「水着」「おまかせ」「一枚」（漢数字）「エロいの」等が素通りしてキューが入らなかった（根治）。
            #   強  = 明示生成語 or 数量表現(漢数字含む)            → _hop<2、native なら forced tool_choice
            #   シグナル = 画像/シチュ系の名詞（水着/おまかせ/エロ等）→ _hop==0 の 1 回、nudge のみ（雑談での誤爆回避）
            #   bot コミット = visible_text の明示宣言（いくよ 等） → _hop==0、native なら forced。
            _gen_kw_strong = ['生成', '作成', '描いて', '描く', '作って', '作り', '出して', 'いっとく',
                              'ちょうだい', '頂戴', 'ください', 'くれ', '欲しい', 'ほしい', '見せて', 'みせて',
                              '頼む', 'たのむ', 'お願い', 'おねがい']
            _gen_num_re = r'(\d+|[一二三四五六七八九十百]+)\s*(枚|個|つ|点|種|パターン|案|セット|人)'
            _gen_strong = (any(_k in user_text for _k in _gen_kw_strong)
                           or bool(re.search(_gen_num_re, user_text)))
            _gen_kw_signal = ['おまかせ', 'お任せ', 'いろいろ', '色々', '水着', 'ビキニ', 'グラビア',
                              'エロ', 'エッチ', 'えっち', '裸', 'ヌード', 'ランジェリー', '下着', '制服',
                              'コスプレ', '衣装', 'コーデ', 'セックス', 'フェラ', 'おっぱい', '巨乳', '爆乳',
                              '貧乳', 'お尻', 'ポーズ', '背景', 'シチュ', '抜け', 'シコ', 'オナ']
            _gen_signal = any(_k in user_text for _k in _gen_kw_signal)
            _bot_commit = (_hop == 0 and bool(re.search(r'(いっとく|いくよ|いきます|生成する|生成しま|作るね|作っちゃう|出すね|いっちゃう)', visible_text or '')))
            _gen_retry = (_gen_strong and _hop < 2) or ((_gen_signal or _bot_commit) and _hop == 0)
            if _gen_calls == 0 and _gen_retry:
                # native forced は「強」か「bot コミット」のみ。名詞シグナルだけのときは nudge（雑談誤爆を防ぐ）。
                _force_gen_tool = (_gen_strong or _bot_commit) and _native_fc_k2
                if visible_text:
                    hist.append({'role': 'assistant', 'content': visible_text})
                if _native_fc_k2:
                    _nudge = ('⚠️ いまの応答は本文だけで、画像は1枚も生成されていません（キューにも入っていない）。'
                              '生成の依頼なら今すぐ generate_krea2 ツールをネイティブのツール呼び出しで実行してください。'
                              'XML やテキストの「生成します」は無効です。')
                else:
                    _nudge = ('⚠️ いまの応答は本文だけで、画像は1枚も生成されていません。'
                              '生成の依頼なら同じ説明を繰り返さず、今すぐ generate_krea2 を厳密に '
                              '<tool_call>{"name":"generate_krea2","arguments":{...}}</tool_call> の形式で出力してください。本文は最大1行。')
                if not _gen_strong:
                    _nudge += ' 画像生成の依頼でない場合（雑談・質問・設定変更など）のみ、この指示は無視して普通に返答してください。'
                hist.append({'role': 'user', 'content': _nudge})
                continue
            # 最終応答（通常会話 or 生成意図が拾えなかった）→ ここで visible_text を 1 回だけ送る。
            if visible_text:
                hist.append({'role': 'assistant', 'content': visible_text})
                await channel.send(visible_text[:1900])
            else:
                # 空応答 — 黙って return しない（無反応に見えるのを防ぐ）。
                await channel.send('（Krea2 会話が空応答でした。もう一度メッセージを送ってね）')
                if hist and hist[-1].get('role') == 'user':
                    hist.pop()
            break
        else:
            # 5 hop すべてリトライで消費し、生成にも最終応答にも到達しなかった（本来の枯渇時のみ）
            try:
                await channel.send('⚠️ ツール呼び出しが 5 周を超えました。中断します。')
            except Exception:
                pass

        if globals().get('_mark_session_dirty'):
            _mark_session_dirty()

# ── user LoRA を Drive(USER_LORA_DIR) → models/loras にコピー ──
import os as _os_ul, shutil as _sh_ul
try:
    _dst_lora = f'{COMFY_DIR}/models/loras'
    _os_ul.makedirs(_dst_lora, exist_ok=True)
    _os_ul.makedirs(f'{_dst_lora}/krea2', exist_ok=True)
    if _os_ul.path.isdir(USER_LORA_DIR):
        for _f in _os_ul.listdir(USER_LORA_DIR):
            if _f.endswith('.safetensors') and "'" not in _f:
                _d = f'{_dst_lora}/{_f}'
                if not _os_ul.path.exists(_d):
                    _sh_ul.copy2(f'{USER_LORA_DIR}/{_f}', _d)
    # Krea2 LoRA もコピー（Drive 側に置いてあれば）
    _krea2_lora_src = f'{USER_LORA_DIR}/krea2'
    if _os_ul.path.isdir(_krea2_lora_src):
        for _f in _os_ul.listdir(_krea2_lora_src):
            if _f.endswith('.safetensors'):
                _d = f'{_dst_lora}/krea2/{_f}'
                if not _os_ul.path.exists(_d):
                    _sh_ul.copy2(f'{_krea2_lora_src}/{_f}', _d)
except Exception as _e_ul:
    print(f'user LoRA copy: {_e_ul}')
print(f'🎨 Krea2 Turbo エンジン準備完了')
'''

# ====================================================================
# CELL 7 (診断) — Z-Image cell6
# ====================================================================
c_diag = Z6
c_diag = repl_all(c_diag, '/content/ComfyUI', UNI)
c_diag = repl_all(c_diag, '/content/comfyui_discord.log', '/content/comfyui_unified.log')

# ====================================================================
# CELL 8 (bot) — Z-Image cell7 を変換 + /engine /lora /lora_list + 移設 Krea2 コマンド + ルーティング
# ====================================================================
c8 = Z7
c8 = repl_all(c8, '/content/ComfyUI', UNI)
c8 = repl_all(c8, '/content/comfyui_discord.log', '/content/comfyui_unified.log')
# cloudflared_proc → tunnel_proc (cell3 で localhost.run に置換済み)
c8 = repl_all(c8, 'cloudflared_proc', 'tunnel_proc')
# base 由来の歴史コメントからレガシー言及を除去
c8 = repl_all(c8, 'HiDream/Video の SSH 方式から移行', 'Video の SSH 方式から移行')
# on_message ルーティング（エンジン別 chat_turn）— R1-R4 で message.content→_text に変更済み
# base は既に try: async with message.channel.typing(): で囲んでいるので、内側の await 行だけ差し替え
c8 = repl_once(c8,
               '            await chat_turn(_text, message.channel, message.channel.id)',
               '            if _resolve_engine(message.channel.id) == \'krea2\':\n'
               '                await chat_turn_krea2(_text, message.channel, message.channel.id)\n'
               '            else:\n'
               '                await chat_turn(_text, message.channel, message.channel.id)')

NEW_COMMANDS = r'''

# ════════ 統合: エンジン切替 / LoRA / 移設 Krea2 コマンド ════════
@tree.command(name='engine', description='画像エンジンを切り替える (z_image / krea2)', guild=_GUILD)
@app_commands.choices(engine=[
    app_commands.Choice(name='Z-Image Turbo (yahuoku)', value='z_image'),
    app_commands.Choice(name='Krea2 Turbo', value='krea2'),
])
async def cmd_engine(itx: discord.Interaction, engine: app_commands.Choice[str]):
    if not _ch_ok(itx):
        return await itx.response.send_message('このチャンネルでは使えません', ephemeral=True)
    _engine_by_channel[itx.channel_id] = engine.value
    _mark_session_dirty()
    # 切替時は会話履歴を clear（旧エンジンの tool_call 残骸対策）
    try: _get_history(itx.channel_id).clear()
    except Exception: pass
    try: _get_history_krea2(itx.channel_id).clear()
    except Exception: pass
    await itx.response.send_message(f'🎨 エンジン切替: {engine.name}（このチャンネルのみ）', ephemeral=True)


@tree.command(name='lora', description='LoRA を候補から選ぶ（現在のエンジン用・ボタン式）', guild=_GUILD)
@app_commands.describe(name='LoRA を選択（候補が出る／Krea2 と Z-Image で別リスト）', strength='強度 0.1〜1.5（既定 0.8）')
async def cmd_lora(itx: discord.Interaction, name: str, strength: float = 0.8):
    if not _ch_ok(itx):
        return await itx.response.send_message('このチャンネルでは使えません', ephemeral=True)
    eng = _resolve_engine(itx.channel_id)
    _file, _cands = _match_lora_file(name, eng)
    if not _file:
        _engdir = 'loras/krea2/' if eng == 'krea2' else 'loras/'
        _list = '、'.join(_c.rsplit('/', 1)[-1] for _c in _cands[:30]) if _cands else f'({_engdir} に .safetensors がありません)'
        return await itx.response.send_message(f'[{eng}] LoRA「{name}」が見つかりません。候補: {_list}', ephemeral=True)
    _s = max(0.1, min(1.5, float(strength)))
    _set_channel_lora(itx.channel_id, eng, _file, _s)
    if eng == 'krea2':
        # 生成と同じ解決（LORA_TRIGGERS 未登録はファイル名から導出）で表示＝「表示と実注入の食い違い」を解消。
        _trg = _krea2_resolve_face_trigger({'file': _file})
        if _trg and _resolve_lora_trigger(_file):
            _tmsg = f'（トリガー {_trg} 自動注入）'
        elif _trg:
            _tmsg = f'（トリガー {_trg} 自動注入・ファイル名から導出。意図と違うなら LORA_TRIGGERS に登録してね）'
        else:
            _tmsg = '（トリガー登録なし）'
    else:
        _trg = _resolve_lora_trigger(_file)
        _tmsg = f'（トリガー {_trg} 自動注入）' if _trg else '（トリガー登録なし）'
    await itx.response.send_message(f'🎭 [{eng}] LoRA = {_file.rsplit("/", 1)[-1]} 強度{_s}{_tmsg}', ephemeral=True)

@cmd_lora.autocomplete('name')
async def _lora_autocomplete(itx: discord.Interaction, current: str):
    eng = _resolve_engine(itx.channel_id)
    _cur = (current or '').lower()
    _out = []
    for _f in _list_lora_files(eng):
        _disp = _f.rsplit('/', 1)[-1]   # 表示は krea2/ プレフィックスを外す
        if _cur in _f.lower():
            _out.append(app_commands.Choice(name=_disp[:100], value=_f[:100]))
    return _out[:25]


@tree.command(name='lora_list', description='現在のエンジン用の利用可能 LoRA 一覧', guild=_GUILD)
async def cmd_lora_list(itx: discord.Interaction):
    if not _ch_ok(itx):
        return await itx.response.send_message('このチャンネルでは使えません', ephemeral=True)
    eng = _resolve_engine(itx.channel_id)
    _files = _list_lora_files(eng)
    _cur = _get_channel_lora(itx.channel_id, eng)
    _curtxt = f"{_cur['file'].rsplit('/', 1)[-1]} (強度{_cur['strength']})" if _cur else '(なし)'
    _lines = []
    for _f in _files:
        _tg = _resolve_lora_trigger(_f)
        _lines.append('• ' + _f.rsplit('/', 1)[-1] + ('  ←trigger:' + _tg if _tg else ''))
    _engdir = 'loras/krea2/' if eng == 'krea2' else 'loras/'
    _body = '\\n'.join(_lines) if _lines else f'({_engdir} が空)'
    await itx.response.send_message(f'🎭 [{eng}] 利用可能 LoRA（{_engdir}）:\\n{_body}\\n\\n現在: {_curtxt}', ephemeral=True)


# ── 移設: Krea2 専用スラッシュ(generate/free) ──
@tree.command(name='generate', description='Krea2 Turboで画像を生成', guild=_GUILD)
@app_commands.describe(prompt='英語の自然文プロンプト', count='枚数 1-10', width='幅px', height='高さpx')
async def cmd_generate_krea2(itx: discord.Interaction, prompt: str, count: int = 1, width: int = 1024, height: int = 1536):
    if not _ch_ok(itx):
        return await itx.response.send_message('このチャンネルでは使えません', ephemeral=True)
    if _resolve_engine(itx.channel_id) != 'krea2':
        return await itx.response.send_message('このコマンドは Krea2 専用です。Z-Image で生成するにはチャットで話しかけるか /ref を使ってください', ephemeral=True)
    await itx.response.defer()
    _count = max(1, min(10, count))
    _results = []
    for _i in range(_count):
        try:
            _res = await asyncio.to_thread(
                generate_krea2_discord, prompt, width=width, height=height,
                face_lora=_engine_face_lora(itx.channel_id, 'krea2'),
                tuning=_get_effective_tuning(itx.channel_id),
                ckpt_override=_get_krea2_checkpoint(itx.channel_id)
            )
            _results.append(_res)
            add_good_example_krea2(prompt)
        except Exception as _e:
            await itx.followup.send(f'Krea2 生成失敗 [{_i+1}/{_count}]: {str(_e)[:400]}')
    if _results:
        # Z-Image と同じ後処理パイプラインを通す（silent except 生ファイル直送 bypass を復活させない）。
        try:
            await _post_generation_pipeline(itx.channel, itx.channel_id, _results, 'krea2')
        except Exception as _pe:
            await itx.followup.send(f'❌ Krea2 後処理エラー: {str(_pe)[:400]}')
        try:
            _fls = next((r.get('face_lora_status') for r in _results if r.get('face_lora_status')), None)
            if _fls and _fls.get('reason') == 'file_not_found':
                await itx.followup.send('⚠️ 顔LoRA が ComfyUI/models/loras/krea2/ に見つからず未適用でした（Bridge cell2 の再実行で Drive から配置されます）')
        except Exception:
            pass
    if not _results:
        await itx.followup.send('生成結果がありません')


@tree.command(name='free', description='日本語→Krea2用英語整形して生成', guild=_GUILD)
@app_commands.describe(prompt='日本語のプロンプト', count='枚数 1-10')
async def cmd_free_krea2(itx: discord.Interaction, prompt: str, count: int = 1):
    if not _ch_ok(itx):
        return await itx.response.send_message('このチャンネルでは使えません', ephemeral=True)
    if _resolve_engine(itx.channel_id) != 'krea2':
        return await itx.response.send_message('このコマンドは Krea2 専用です。Z-Image で生成するにはチャットで話しかけるか /ref を使ってください', ephemeral=True)
    await itx.response.defer()
    _eng_prompt = prompt  # Claude 整形が有効ならここで refine
    if globals().get('ENABLE_CLAUDE_REFINE') and globals().get('ANTHROPIC_API_KEY'):
        try:
            import anthropic
            _c = anthropic.Anthropic()
            _resp = await asyncio.to_thread(lambda: _c.messages.create(
                model='claude-haiku-4-5-20251001', max_tokens=500,
                messages=[{'role': 'user', 'content': f'以下の日本語プロンプトを Krea2 Turbo 向けの英語自然文プロンプトに翻訳・整形してください。instruction prefix は不要（Krea2 は自然文をそのまま処理します）。写実的なスタイル、自然光、リアルな肌質感を重視。整形後のプロンプトだけを返してください:\n\n{prompt}'}]
            ))
            _eng_prompt = _resp.content[0].text.strip()
        except Exception:
            pass
    _count = max(1, min(10, count))
    _results = []
    for _i in range(_count):
        try:
            _res = await asyncio.to_thread(
                generate_krea2_discord, _eng_prompt,
                face_lora=_engine_face_lora(itx.channel_id, 'krea2'),
                tuning=_get_effective_tuning(itx.channel_id),
                ckpt_override=_get_krea2_checkpoint(itx.channel_id)
            )
            _results.append(_res)
            add_good_example_krea2(_eng_prompt)
        except Exception as _e:
            await itx.followup.send(f'Krea2 生成失敗 [{_i+1}/{_count}]: {str(_e)[:400]}')
    if _results:
        # Z-Image と同じ後処理パイプラインを通す（silent except 生ファイル直送 bypass を復活させない）。
        try:
            await _post_generation_pipeline(itx.channel, itx.channel_id, _results, 'krea2')
        except Exception as _pe:
            await itx.followup.send(f'❌ Krea2 後処理エラー: {str(_pe)[:400]}')
        try:
            _fls = next((r.get('face_lora_status') for r in _results if r.get('face_lora_status')), None)
            if _fls and _fls.get('reason') == 'file_not_found':
                await itx.followup.send('⚠️ 顔LoRA が ComfyUI/models/loras/krea2/ に見つからず未適用でした（Bridge cell2 の再実行で Drive から配置されます）')
        except Exception:
            pass
    if not _results:
        await itx.followup.send('生成結果がありません')


# ── キャラ IP モード: /chara（年齢+設定を固定。顔LoRAは /lora で手動）/ /vol（巻数を手動更新）──
@tree.command(name='chara', description='連載キャラモード（年齢+設定を固定。顔LoRAは /lora で手動選択）', guild=_GUILD)
@app_commands.describe(name="キャラ名（候補が出る）／'off' で解除")
async def cmd_chara(itx: discord.Interaction, name: str):
    if not _ch_ok(itx):
        return await itx.response.send_message('このチャンネルでは使えません', ephemeral=True)
    if _resolve_engine(itx.channel_id) != 'krea2':
        return await itx.response.send_message('このコマンドは Krea2 エンジン専用です（/engine krea2 で切替）', ephemeral=True)
    _key = (name or '').strip().lower()
    if _key == 'off':
        _character_by_channel.pop(itx.channel_id, None)
        _mark_session_dirty()
        return await itx.response.send_message('🎭 キャラモード解除（このチャンネル）', ephemeral=True)
    _prof = CHARACTER_PROFILES.get(_key)
    if not _prof:
        _cands = '、'.join(list(CHARACTER_PROFILES.keys())) or '(未定義)'
        return await itx.response.send_message(f'キャラ「{name}」が見つかりません。候補: {_cands}、off', ephemeral=True)
    _character_by_channel[itx.channel_id] = _key
    # 顔 LoRA の自動セットは廃止（2026-07-03 ユーザー指示）。/lora の手動選択のみ（現在の選択は変更しない）。
    _cur = _get_channel_lora(itx.channel_id, 'krea2')
    if _cur and _cur.get('file'):
        _lora_msg = f'顔LoRA={_cur["file"].rsplit("/", 1)[-1]}（/lora で変更可）'
    else:
        _lora_msg = '顔LoRA未選択（必要なら /lora で選択してね）'
    # 年齢チューニングを適用（_set_tuning は _TUNE_RANGE で検証）
    try:
        _set_tuning(itx.channel_id, 'krea2_age', _prof.get('krea2_age', 22))
    except Exception:
        pass
    _mark_session_dirty()
    _vol = _series_vol_by_channel.get(itx.channel_id, 1)
    await itx.response.send_message(
        f'🎭 キャラモード: {_prof.get("name", "")}（{_prof.get("age", "")}歳・{_prof.get("job", "")}）'
        f'／Vol.{_vol}／{_lora_msg}', ephemeral=True)

@cmd_chara.autocomplete('name')
async def _chara_autocomplete(itx: discord.Interaction, current: str):
    _cur = (current or '').lower()
    _opts = list(CHARACTER_PROFILES.keys()) + ['off']
    return [app_commands.Choice(name=_o[:100], value=_o[:100]) for _o in _opts if _cur in _o.lower()][:25]


@tree.command(name='vol', description='連載キャラの巻数(Vol.)を手動更新', guild=_GUILD)
@app_commands.describe(value='巻数（0 以上の整数）')
async def cmd_vol(itx: discord.Interaction, value: int):
    if not _ch_ok(itx):
        return await itx.response.send_message('このチャンネルでは使えません', ephemeral=True)
    _v = max(0, int(value))
    _series_vol_by_channel[itx.channel_id] = _v
    _mark_session_dirty()
    _ck = _character_by_channel.get(itx.channel_id)
    _nm = CHARACTER_PROFILES.get(_ck, {}).get('name', '(キャラ未設定)') if _ck else '(キャラ未設定)'
    await itx.response.send_message(f'📖 {_nm} Vol.{_v} に設定', ephemeral=True)

# ════════ シチュ・ストック（Phase 2、おまかせの被り防止・永続シチュ集） ════════
@tree.command(name='scenes', description='シチュ・ストックの状況表示（おまかせの土台になる永続シチュ集）', guild=_GUILD)
async def cmd_scenes(itx: discord.Interaction):
    if not _ch_ok(itx):
        return await itx.response.send_message('このチャンネルでは使えません', ephemeral=True)
    _c = _scene_char_key(itx.channel_id)
    _st = _scene_pool_status(_c)
    _pool = _load_scene_pool(_c)
    _sample = _pool.get('scenes', [])[:12]
    _lines = '\n'.join('・' + s for s in _sample)
    _more = f'\n…ほか {_st["total"] - len(_sample)} 件' if _st['total'] > len(_sample) else ''
    await itx.response.send_message(
        f'🎬 シチュ・ストック [{_c}]: 全 {_st["total"]} 件 / 未使用 {_st["unused"]} 件\n'
        f'「おまかせ」で未使用から自動選択して多彩化。「新しいシチュ考えて」で追加。\n{_lines}{_more}'[:1900],
        ephemeral=True)

@tree.command(name='scenes_add', description='シチュ・ストックに手動追加（; か改行で複数可）', guild=_GUILD)
@app_commands.describe(ideas='追加するシチュ（例: 起床・キャミはだけ・朝光・solo ; 制服で放課後の教室・半脱ぎ）')
async def cmd_scenes_add(itx: discord.Interaction, ideas: str):
    if not _ch_ok(itx):
        return await itx.response.send_message('このチャンネルでは使えません', ephemeral=True)
    _c = _scene_char_key(itx.channel_id)
    _raw = (ideas or '').replace('；', ';').replace('\n', ';')
    _new = [x.strip() for x in _raw.split(';') if x.strip()]
    _added, _tot = _scene_pool_add(_c, _new)
    await itx.response.send_message(f'💡 {_added} 件追加（重複除外後）。計 {_tot} 件。', ephemeral=True)

@tree.command(name='scenes_reset', description='シチュ・ストックの使用済みをリセット（all:True で全消去し種に戻す）', guild=_GUILD)
@app_commands.describe(all='True で全消去して初期の種に戻す（既定 False = 使用済みマークだけ解除）')
async def cmd_scenes_reset(itx: discord.Interaction, all: bool = False):
    if not _ch_ok(itx):
        return await itx.response.send_message('このチャンネルでは使えません', ephemeral=True)
    _c = _scene_char_key(itx.channel_id)
    _pool = _load_scene_pool(_c)
    if all:
        _pool['scenes'] = list(_SCENE_POOL_SEED)
        _pool['used'] = []
        _save_scene_pool(_c, _pool)
        await itx.response.send_message(f'🧹 シチュ・ストックを初期化（種 {len(_SCENE_POOL_SEED)} 件に戻した）', ephemeral=True)
    else:
        _pool['used'] = []
        _save_scene_pool(_c, _pool)
        _st = _scene_pool_status(_c)
        await itx.response.send_message(f'🔄 使用済みをリセット。全 {_st["total"]} 件が再び未使用に。', ephemeral=True)

'''

# _ch_ok 定義の直後に新コマンド群を挿入
ANCHOR_CHOK_Z = 'def _ch_ok(itx: discord.Interaction) -> bool:\n    return itx.channel_id in DISCORD_CHANNEL_IDS\n'
assert ANCHOR_CHOK_Z in c8, '_ch_ok アンカーが cell8 に無い'
c8 = c8.replace(ANCHOR_CHOK_Z, ANCHOR_CHOK_Z + NEW_COMMANDS, 1)

# /ref をエンジン別に分岐（krea2 チャンネルは Krea2 で再現生成→同じ後処理パイプラインを通す）
REF_GEN_OLD = (
    "        results = await _asyncio.to_thread(\n"
    "            generate_yahuoku, variant, max(1, min(count, 5)),\n"
    "            [costume], [pose] if pose else ['Natural pose, full body, facing camera.'],\n"
    "            itx.channel.id, scene\n"
    "        )\n"
    "        await _post_generation_pipeline(itx.channel, itx.channel.id, results, f'ref-v{variant}')"
)
REF_GEN_NEW = (
    "        if _resolve_engine(itx.channel.id) == 'krea2':\n"
    "            _k2_prompt = (costume + ' ' + pose).strip() or costume\n"
    "            await itx.followup.send('🎨 Krea2 エンジンで再現生成します...')\n"
    "            results = []\n"
    "            for _ri in range(max(1, min(count, 5))):\n"
    "                try:\n"
    "                    _rr = await _asyncio.to_thread(\n"
    "                        generate_krea2_discord, _k2_prompt, scene_type=scene,\n"
    "                        face_lora=_engine_face_lora(itx.channel.id, 'krea2'),\n"
    "                        tuning=_get_effective_tuning(itx.channel.id),\n"
    "                        ckpt_override=_get_krea2_checkpoint(itx.channel.id)\n"
    "                    )\n"
    "                    results.append(_rr)\n"
    "                except Exception as _re2:\n"
    "                    await itx.followup.send(f'Krea2 生成失敗 [{_ri+1}]: {str(_re2)[:400]}')\n"
    "            if results:\n"
    "                await _post_generation_pipeline(itx.channel, itx.channel.id, results, 'ref-krea2')\n"
    "            else:\n"
    "                await itx.followup.send('⚠️ Krea2 生成結果がありません。')\n"
    "        else:\n"
    "            results = await _asyncio.to_thread(\n"
    "                generate_yahuoku, variant, max(1, min(count, 5)),\n"
    "                [costume], [pose] if pose else ['Natural pose, full body, facing camera.'],\n"
    "                itx.channel.id, scene\n"
    "            )\n"
    "            await _post_generation_pipeline(itx.channel, itx.channel.id, results, f'ref-v{variant}')"
)
c8 = repl_once(c8, REF_GEN_OLD, REF_GEN_NEW)

# /checkpoint をエンジン別に分岐
CKPT_OLD = (
    "async def cmd_checkpoint(itx: discord.Interaction, name: str):\n"
    "    if not _ch_ok(itx): return\n"
    "    if name not in globals().get('AVAILABLE_CKPTS', []):\n"
    "        await itx.response.send_message(f'❌ `{name}` は利用不可。`/checkpoint_reset` で既定に戻せます', ephemeral=True)\n"
    "        return\n"
    "    _checkpoint_by_channel[itx.channel_id] = name\n"
    "    _mark_session_dirty()\n"
    "    await itx.response.send_message(f'✅ チェックポイントを `{name}` に変更', ephemeral=True)\n"
    "\n"
    "@cmd_checkpoint.autocomplete('name')\n"
    "async def _ckpt_autocomplete(itx: discord.Interaction, current: str):\n"
    "    ckpts = globals().get('AVAILABLE_CKPTS', [])\n"
    "    return [app_commands.Choice(name=c, value=c) for c in ckpts if current.lower() in c.lower()][:25]"
)
CKPT_NEW = (
    "async def cmd_checkpoint(itx: discord.Interaction, name: str):\n"
    "    if not _ch_ok(itx): return\n"
    "    _eng = _resolve_engine(itx.channel_id)\n"
    "    if _eng == 'krea2':\n"
    "        try:\n"
    "            _set_krea2_checkpoint(itx.channel_id, name)\n"
    "            _mark_session_dirty()\n"
    "            await itx.response.send_message(f'✅ Krea2 チェックポイントを `{name}` に変更', ephemeral=True)\n"
    "        except ValueError as _ve:\n"
    "            await itx.response.send_message(f'❌ {_ve}', ephemeral=True)\n"
    "    else:\n"
    "        if name not in globals().get('AVAILABLE_CKPTS', []):\n"
    "            await itx.response.send_message(f'❌ `{name}` は利用不可。`/checkpoint_reset` で既定に戻せます', ephemeral=True)\n"
    "            return\n"
    "        _checkpoint_by_channel[itx.channel_id] = name\n"
    "        _mark_session_dirty()\n"
    "        await itx.response.send_message(f'✅ チェックポイントを `{name}` に変更', ephemeral=True)\n"
    "\n"
    "@cmd_checkpoint.autocomplete('name')\n"
    "async def _ckpt_autocomplete(itx: discord.Interaction, current: str):\n"
    "    _eng = _resolve_engine(itx.channel_id)\n"
    "    if _eng == 'krea2':\n"
    "        ckpts = globals().get('_KREA2_AVAILABLE_CKPTS', [])\n"
    "    else:\n"
    "        ckpts = globals().get('AVAILABLE_CKPTS', [])\n"
    "    return [app_commands.Choice(name=c, value=c) for c in ckpts if current.lower() in c.lower()][:25]"
)
assert CKPT_OLD in c8, '/checkpoint アンカーが cell8 に無い'
c8 = c8.replace(CKPT_OLD, CKPT_NEW, 1)

# /checkpoint_reset をエンジン別に分岐
CKPT_RST_OLD = (
    "async def cmd_checkpoint_reset(itx: discord.Interaction):\n"
    "    if not _ch_ok(itx): return\n"
    "    _checkpoint_by_channel.pop(itx.channel_id, None)\n"
    "    _mark_session_dirty()\n"
    "    await itx.response.send_message('✅ チェックポイントを既定に戻しました', ephemeral=True)"
)
CKPT_RST_NEW = (
    "async def cmd_checkpoint_reset(itx: discord.Interaction):\n"
    "    if not _ch_ok(itx): return\n"
    "    _eng = _resolve_engine(itx.channel_id)\n"
    "    if _eng == 'krea2':\n"
    "        _krea2_checkpoint_by_channel.pop(itx.channel_id, None)\n"
    "    else:\n"
    "        _checkpoint_by_channel.pop(itx.channel_id, None)\n"
    "    _mark_session_dirty()\n"
    "    await itx.response.send_message('✅ チェックポイントを既定に戻しました', ephemeral=True)"
)
assert CKPT_RST_OLD in c8, '/checkpoint_reset アンカーが cell8 に無い'
c8 = c8.replace(CKPT_RST_OLD, CKPT_RST_NEW, 1)

# B7: /chat_reset は Z-Image 履歴だけでなく Krea2 履歴もクリアする
c8 = repl_once(c8,
               '        _get_history(itx.channel_id).clear()\n',
               '        _get_history(itx.channel_id).clear()\n'
               "        if globals().get('_chat_history_krea2') is not None:\n"
               '            _chat_history_krea2.pop(itx.channel_id, None)\n')

# B10: /distill を krea2 チャンネルでは Krea2 蒸留に分岐
c8 = repl_once(c8,
               'async def cmd_distill(itx: discord.Interaction, min_examples: int = 5):\n'
               '    if not _ch_ok(itx): return\n'
               '    await itx.response.defer(ephemeral=True)\n'
               '    n = len(_good_examples)\n',
               'async def cmd_distill(itx: discord.Interaction, min_examples: int = 5):\n'
               '    if not _ch_ok(itx): return\n'
               '    await itx.response.defer(ephemeral=True)\n'
               "    if _resolve_engine(itx.channel_id) == 'krea2':\n"
               '        _r = await distill_learned_examples_krea2(min_examples)\n'
               "        await itx.followup.send(f'🔬 Krea2 蒸留: {_r}', ephemeral=True)\n"
               '        return\n'
               '    n = len(_good_examples)\n')

# B10: /learn_show を krea2 チャンネルでは Krea2 の学習/蒸留状態も表示
c8 = repl_once(c8,
               "    lines = ['📚 **学習状況**']\n"
               "    lines.append(f'手動学習例: {len(_good_examples)} 件')\n",
               "    lines = ['📚 **学習状況**']\n"
               "    if _resolve_engine(itx.channel_id) == 'krea2':\n"
               "        _kn = len(globals().get('_good_examples_krea2', []))\n"
               "        _kd = '蒸留済み ✅' if globals().get('_distilled_knowledge_krea2') else '未蒸留'\n"
               "        lines.append(f'Krea2 手動学習例: {_kn} 件')\n"
               "        lines.append(f'Krea2 蒸留: {_kd}')\n"
               "    lines.append(f'手動学習例: {len(_good_examples)} 件')\n")

# /tune の key autocomplete をエンジン別フィルタに差し替え（unified 限定）。
# krea2 チャンネル: krea2_ キーを優先し共通キーを後置。z_image チャンネル: 非 krea2 キーのみ。
# _resolve_engine が無い環境（base standalone）へは伝播しない repl_once なので安全。
c8 = repl_once(c8,
               "@cmd_tune.autocomplete('key')\n"
               "async def _tune_key_autocomplete(itx: discord.Interaction, current: str):\n"
               "    return [app_commands.Choice(name=k, value=k) for k in _TUNE_RANGE if current.lower() in k.lower()][:25]\n",
               "@cmd_tune.autocomplete('key')\n"
               "async def _tune_key_autocomplete(itx: discord.Interaction, current: str):\n"
               "    _cur = current.lower()\n"
               "    _hits = [k for k in _TUNE_RANGE if _cur in k.lower()]\n"
               "    _re = globals().get('_resolve_engine')\n"
               "    if _re:\n"
               "        _eng = _re(itx.channel_id)\n"
               "        _k2 = [k for k in _hits if k.startswith('krea2_')]\n"
               "        _oth = [k for k in _hits if not k.startswith('krea2_')]\n"
               "        if _eng == 'krea2':\n"
               "            _hits = _k2 + _oth   # krea2_ を優先、共通キーは後置\n"
               "        else:\n"
               "            _hits = _oth          # z_image は非 krea2 キーのみ\n"
               "    return [app_commands.Choice(name=k, value=k) for k in _hits][:25]\n")

# ====================================================================
# ノート組み立て + 検証
# ====================================================================
def code_cell(src):
    return {"cell_type": "code", "metadata": {}, "execution_count": None,
            "outputs": [], "source": src.splitlines(keepends=True)}

def md_cell(src):
    return {"cell_type": "markdown", "metadata": {}, "source": src.splitlines(keepends=True)}

cells_src = [c1, c2, c3, c4, c5, KREA2_ENGINE, c_diag, c8]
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
