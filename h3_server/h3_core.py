# -*- coding: utf-8 -*-
"""MiniMax H3 生成コア（Discord 非依存・手で保守する）。

出自: C:/synbai_h3/bridge_body_h3.py（2026-09-01 配備版）から tools/extract_h3_core.py で
一度だけ切り出した。以後は **このファイルを直接編集する**（生成器は退役）。
import しても ComfyUI は起動しない。起動は start_comfy()、モデル検査は
check_required_models()、H3 ノードの確認は preflight() を明示的に呼ぶ。
環境変数 SYNBAI_H3_ROOT で配備ルートを切り替える（既定 C:/synbai_h3）。
"""


# ══════════════════════════════════════════════════════════════════
# ローカル GPU 版 MiniMax H3（Windows / 自動生成 — 手で編集しない）
#   真実のソース: _gen_local_h3.py  +  synbai_discord_bridge_minimax_h3.ipynb
# ══════════════════════════════════════════════════════════════════
import json as _json_l
import os as _os_l

_H3_ROOT = _os_l.environ.get('SYNBAI_H3_ROOT', 'C:/synbai_h3').replace('\\', '/')
_LP_PATH = _H3_ROOT + '/local_paths_h3.json'
try:
    with open(_LP_PATH, encoding='utf-8') as _f:
        _LP = _json_l.load(_f)
except FileNotFoundError:
    raise SystemExit(
        f'{_LP_PATH} が見つかりません。先に setup_local_h3.py を実行してください。')

# secrets は画像 bridge と分ける（Discord は 1 トークン 1 セッション）
_os_l.environ.setdefault('SECRETS_ENV_FILE', _H3_ROOT + '/secrets.env')


def _lp_get(key):
    v = str(_LP.get(key) or '').replace('\\', '/')
    if not v:
        raise SystemExit(f'{_LP_PATH} に "{key}" がありません。setup_local_h3.py を再実行してください。')
    return v


_H3_COMFY_INSTALL = _lp_get('comfy_install')   # main.py のあるフォルダ（cwd）
_H3_COMFY_MAIN = _lp_get('comfy_main')         # main.py フルパス
_H3_COMFY_PYTHON = _lp_get('comfy_python')     # H3 専用 venv の python.exe
_H3_COMFY_BASE = _lp_get('comfy_base')         # --base-directory（models/input/user/custom_nodes）
LOCAL_DATA_DIR = str(_LP.get('data_dir') or (_H3_ROOT + '/data')).replace('\\', '/')
LOCAL_LOG_PATH = str(_LP.get('log_path') or (_H3_ROOT + '/logs/comfyui_h3.log')).replace('\\', '/')
H3_TMP = str(_LP.get('tmp_dir') or (_H3_ROOT + '/tmp')).replace('\\', '/')
_H3_FFMPEG_DIR = str(_LP.get('ffmpeg_dir') or '').replace('\\', '/')

# TE は JSON で切り替える（Heretic 26.4GB が 31.8GB に載らなかったときの退避口）。
# cell1 の H3_TE_MODE をこの値で上書きする。
_H3_TE_MODE_LOCAL = str(_LP.get('te_mode') or 'heretic')
# fl2va 系の diffusion を差し替える（既定 = Civitai RedCraft Hybrid H3 A2A beta2）。
# 空にすると素の Comfy-Org / Abiray 版に戻る。
_H3_FL2VA_MODEL_LOCAL = str(_LP.get('fl2va_model') or '')
# LoRA 作者（AfterMidnight / drbaph）が揃って euler + beta を要求する。
# res_multistep + simple のままだと音声が壊れると明記されている。
_H3_SAMPLER_LOCAL = str(_LP.get('sampler') or 'euler')
_H3_SCHEDULER_LOCAL = str(_LP.get('scheduler') or 'beta')
# Windows は WDDM とデスクトップコンポジタが常時 1〜2GB の VRAM を握る。
# Heretic TE(26.4GB) を 31.8GB に載せられるかはこの余白で決まる。
_H3_RESERVE_VRAM = float(_LP.get('reserve_vram') or 1.0)
# 動いたコミットをピンする（HEAD 追従は禁止）。実際の checkout は setup_local_h3.py が行う。
_H3_COMFYUI_PIN = str(_LP.get('comfy_commit') or 'v0.34.0')

for _d in (LOCAL_DATA_DIR, H3_TMP, _os_l.path.dirname(LOCAL_LOG_PATH)):
    _os_l.makedirs(_d, exist_ok=True)

# ffmpeg を PATH の先頭に置く。これで cell4/cell6 の subprocess.run(["ffmpeg", ...]) を
# 1 行も書き換えずに動かせる（H3 は loudnorm / モザイク / VFI / 再エンコードで多用する）。
if _H3_FFMPEG_DIR and _os_l.path.isdir(_H3_FFMPEG_DIR):
    _os_l.environ['PATH'] = (_H3_FFMPEG_DIR.replace('/', _os_l.sep) + _os_l.pathsep
                             + _os_l.environ.get('PATH', ''))


# === 環境判定 & Secrets（Colab / RunPod 両対応、2026-07-07） ===
import os as _os_c, importlib.util as _ilu_c
try:
    # 親パッケージ 'google' 自体が無い環境（RunPod 等）では find_spec が
    # ModuleNotFoundError を投げるため try で包む（None 返しではない点に注意）
    IS_COLAB = _ilu_c.find_spec('google.colab') is not None
except Exception:
    IS_COLAB = False

# RunPod 等（非 Colab）では secrets.env（KEY=VALUE・600 権限推奨）を環境変数へ読み込む
if not IS_COLAB:
    for _envf in (_os_c.environ.get('SECRETS_ENV_FILE', ''), '/workspace/secrets.env', 'secrets.env'):
        if _envf and _os_c.path.isfile(_envf):
            try:
                with open(_envf, encoding='utf-8') as _ef:
                    for _ln in _ef:
                        _ln = _ln.strip()
                        if not _ln or _ln.startswith('#') or '=' not in _ln:
                            continue
                        _k, _v = _ln.split('=', 1)
                        _os_c.environ.setdefault(_k.strip(), _v.strip().strip('"').strip("'"))
            except Exception:
                pass
            break

def _secret(name, default=""):
    if IS_COLAB:
        try:
            from google.colab import userdata
            v = userdata.get(name)
            if v:
                return v
        except Exception:
            pass
    return _os_c.environ.get(name, default)

# === セル1: 設定（★ setup cell1 の PROJECT_DIR / COMFY_DIR / log / port / commit / bundle と一致）===
DRIVE_KIND        = "mydrive"           # mydrive | shareddrive | custom
SHARED_DRIVE_NAME = ""
PROJECT_DIR       = "synbai/minimax_h3"

DRIVE_BASE = LOCAL_DATA_DIR   # ローカルは Drive を使わない（出力もキャッシュもここ）

MINIMAX_ROOT   = _H3_ROOT
COMFY_DIR      = _H3_COMFY_BASE   # --base-directory（models/input/user/custom_nodes）
COMFY_PORT     = 8288
LOG_PATH       = LOCAL_LOG_PATH
OUTPUT_BASE    = f"{DRIVE_BASE}/outputs"
MODELS_CACHE   = f"{_H3_ROOT}/models_cache"
# bundle はローカルでは使わない（setup_local_h3.py が ComfyUI を clone する）。
COMFYUI_COMMIT = _H3_COMFYUI_PIN                  # ★ setup と同値（H3 native ノードは PR #15224 以降）

# 既存動画ノートのモデルキャッシュ（同名再利用で DL 削減）
REUSE_CACHE_DIRS = []   # ローカルは pull_models_h3.py が HF から直に引く

# --- 系統フラグ ---
# ローカルは r2v（/h3ref）と fl2va（/h3・RedCraft）の両方を置く。
INSTALL_VFI = False    # False=GIMM-VFI モデルを DL しない。bridge の VFI は ffmpeg minterpolate 実装で GIMM-VFI 非依存
# fl2va(int4 約16GB) は /h3・/h3t2v 用であると同時に、**Turbo LoRA と NSFW LoRA が公式に対応している側**。
# 主軸は r2v のままだが、加速・NSFW を正規ルートで検証するため既定 ON に戻した（DL 53→74GB）。
H3_ENABLE_FL2VA = True
ENABLE_TUNNEL = False   # ローカルは http://127.0.0.1:8288 で直接開ける（トンネル不要）
H3_DISCORD_MAX_MB = 10 # Discord 添付上限の保守値（超過分は再エンコード→それでも超えたらトンネル URL）

# --- Drive は使わない（ローカルディスクが永続）---------------------------------
H3_USE_DRIVE = False

# --- TE 選択（H3_TE_MODE + 実在フォールバック。CLIPLoader 128 に使う）---
# heretic = 脱検閲 TE 優先 / stock = 標準 TE 優先。無い方は実在フォールバック。
# ★ Colab は stock を既定にする（2026-08-07 実測: heretic は ethanfel の CDN から ~12MB/s ＝ 26.4GB で
#   約 40 分。Comfy-Org は 300MB/s。キャッシュが残らない Colab で毎回 40 分は割に合わない）。
#   RunPod は volume に残り 1 回で済むので heretic のまま。NSFW を Colab で詰めたいときだけ手動で
#   "heretic" に戻す（その場合 H3_USE_DRIVE=True にしてキャッシュを残すのが実用的）。
#   ★ 2026-08-09: int4 TE（14.95GB）が出たので Colab 既定を "int4" に。stock 27GB の約半分で、
#   毎セッション最も遅い項目がそのまま半減する。品質を疑ったら "stock" に戻す。
H3_TE_MODE   = _H3_TE_MODE_LOCAL
_H3_TE_HERETIC = "qwen3vl_32b_h3_ultra_uncensored_heretic_int8_convrot.safetensors"
_H3_TE_STOCK   = "qwen3vl_32b_minimax_h3_int8_convrot.safetensors"
_H3_TE_INT4    = "qwen3vl_32b_minimax_h3_int4_convrot.safetensors"
# ★ TE の優先順は cell1 で一度だけ定義し、cell2（存在判定・ログ）と cell4（実選択）が同じ物を使う。
#   別々に持つと「ログは heretic なのに実際は stock で生成」のような乖離が起きる。
_H3_TE_ORDER = {
    "heretic": (_H3_TE_HERETIC, _H3_TE_INT4, _H3_TE_STOCK),
    "int4":    (_H3_TE_INT4, _H3_TE_STOCK, _H3_TE_HERETIC),
    "stock":   (_H3_TE_STOCK, _H3_TE_INT4, _H3_TE_HERETIC),
}
def _h3_te_order():
    return _H3_TE_ORDER.get(H3_TE_MODE, _H3_TE_ORDER["stock"])

# --- 量子化（既定 int4）--------------------------------------------------------------------
# int4 = Abiray の mixed int4/int8 ConvRot。diffusion 21→15GB / TE 27→15GB ＝ 合計 74→約 47GB。
# int8 = 従来（Comfy-Org 公式 pruned int8）。画質・追従を疑ったら "int8" に戻して同一 seed で A/B。
# nvfp4 は Blackwell 専用なので採らない（A100 に移った瞬間に動かなくなる）。
H3_QUANT = "int4"
_H3_Q_REPO = "Abiray/Minimax-H3-nvfp4-INT4-INT8-Convrot"
# (repo_id, repo_file, 配置後のファイル名)
_H3_R2V_BY_Q = {
    "int8": ("Comfy-Org/MiniMax-H3", "diffusion_models/minimax_h3_ref2va_pruned_int8_convrot.safetensors",
             "minimax_h3_ref2va_pruned_int8_convrot.safetensors"),
    "int4": (_H3_Q_REPO, "MiniMax_H3_Ref2VA_pruned_mixed_int4_int8_convrot.safetensors",
             "MiniMax_H3_Ref2VA_pruned_mixed_int4_int8_convrot.safetensors"),
}
_H3_FL2VA_BY_Q = {
    "int8": ("Comfy-Org/MiniMax-H3", "diffusion_models/minimax_h3_fl2va_pruned_int8_convrot.safetensors",
             "minimax_h3_fl2va_pruned_int8_convrot.safetensors"),
    "int4": (_H3_Q_REPO, "MiniMax_H3_FL2VA_pruned_mixed_int4_int8_convrot.safetensors",
             "MiniMax_H3_FL2VA_pruned_mixed_int4_int8_convrot.safetensors"),
}
_H3_Q = H3_QUANT if H3_QUANT in _H3_R2V_BY_Q else "int8"

# --- 解像度（既定 768x1344 = 9:16。2026-09-23 に SNS 短尺前提で横から縦へ）---
H3_RESOLUTIONS = {
    "1344x768": (1344, 768), "768x1344": (768, 1344),
    "1024x1024": (1024, 1024), "1152x768": (1152, 768), "768x1152": (768, 1152),
}

# 既定はここだけ見れば変えられる。SNS 短尺は 9:16。
H3_DEFAULT_RES = "768x1344"

# --- 後段パイプライン（v1）フラグ: 順序 generate -> VFI(任意) -> loudnorm -> mosaic -> grain(任意) ---
H3_LOUDNORM        = True     # ffmpeg 2-pass loudnorm（既定 ON。妄映実測 -24 LUFS）
H3_LOUDNORM_TARGET = -24.0
H3_MOSAIC          = True     # 自動追従モザイク（FANZA・既定 ON）。enhance/upscale の後に掛ける制約
H3_VFI             = False    # 24->48fps 補間（既定 OFF。Phase 0 で 24fps が tell と確認後に有効化）
H3_GRAIN           = False    # フィルムグレイン（既定 OFF・Phase 0。スタブのみ）

# --- 上流の高速化ノブ（BasicGuider = cfg/negative なし。scheduler=simple 固定・非 simple 禁止）---
H3_SAMPLER   = _H3_SAMPLER_LOCAL      # 既定 euler（AfterMidnight / drbaph が要求）
H3_SCHEDULER = _H3_SCHEDULER_LOCAL    # 既定 beta（simple のままだと音声が壊れると明記されている）
# fl2va 系 diffusion の差し替え（既定 = Civitai RedCraft Hybrid H3 A2A beta2）
H3_FL2VA_MODEL_LOCAL = _H3_FL2VA_MODEL_LOCAL
H3_STEPS = 20   # WF の BasicScheduler(124) に実配線済み（旧: リテラル 20 でデッド定数だった）

# --- ブロックキャッシュ（排他・既定 off）------------------------------------------------------
# "off" | "firstblock"（duckyshell・MIT・依存ゼロ・H3 専用・RTX5090/INT8ConvRot で実測 1.49x）
#       | "easycache"（ComfyUI core・clone 不要・H3 での検証記述は無し）
#       | "spectrum"（xmarre・reference 埋め込みを認識＝r2v 前提の設計・作者曰く reference mode 未検証）
# 3 種とも同じ double_block を置換するため**同時使用不可**。だから bool 3 つでなく文字列 1 個にしている。
# lossless ではない（速い動き・指・目が劣化しうる）→ 品質が落ちたら "off" に戻す。
H3_CACHE = "off"

# --- SigmaShift（サンプリングのシフト）--------------------------------------------------------
# ComfyUI core の `MiniMaxH3SigmaShift`（表示名 ModelSamplingMiniMaxH3）。model を clone して
# model_sampling と transformer_options に映像/音声それぞれの shift を焼き込む＝MODEL パッチ。
# 値を上げるとノイズスケジュールが低ノイズ側に寄る（動きの量・質感が変わる）。映像と音声で別軸。
# ★ 0 は「値」ではなく **ノードを挿入しない** ためのセンチネル（ノード側の min が 0.01 なので
#   0 は渡せない。既定 0 のときは WF が現行と 1 バイトも変わらない＝後方互換の砦）。
#   片方だけ指定したときは、もう片方はノードの既定値（video 12.0 / audio 3.0）を使う。
H3_SHIFT_VIDEO = 0   # 0=挿入しない / 0.01-100.0（ノード既定 12.0）
H3_SHIFT_AUDIO = 0   # 0=挿入しない / 0.01-100.0（ノード既定 3.0）

# --- LoRA（既定は空＝WF は従来と完全一致）------------------------------------------------------
# 形式: [{"file": "<models/loras 配下の相対パス>", "strength": 1.0}, ...] を追加順に直列チェーン。
# 実在しないファイルは skip（graceful）。DL は cell2 の MODELS_LORA が担当。
H3_LORAS = []

# --- Civitai の NSFW LoRA（DL と適用を分離する）--------------------------------------------------
# ★ Civitai のダウンロードは **?token=<CIVITAI_TOKEN> をクエリに付ける形式**が正。
#   Authorization: Bearer ヘッダは CDN のリダイレクト先で 403 になる（実機 API で検証済み）。
#   トークンはここに直書きせず Colab Secrets / RunPod 環境変数（CIVITAI_TOKEN）から読む。
# ★ 検索 API で成人向けを引くには nsfw=true が要る（未指定だと 0 件）。
# ★ pruned / unpruned を取り違えると「入れても何も起きない」無言の失敗になる。
#   うちの基盤は MiniMax_H3_{Ref2VA,FL2VA}_pruned_mixed_int4_int8_convrot。
# ★ NSFW LoRA はほぼ全て fl2va(i2v/t2v) 学習。/h3ref は r2v なのでレーンを分けないと誤適用になる。
H3_INSTALL_CIVITAI_LORA = True     # Civitai から NSFW LoRA を DL する（CIVITAI_TOKEN が要る）
H3_NSFW_LORA_APPLY      = False    # ★既定 OFF。DL はするが WF には載せない（検証を汚さない）

# file は「その version の primary ファイル」（実機 API で確認済み）。version 単位の DL URL は
# primary しか返さないので、別ファイルが要るときは version 側を差し替える
# （file 名だけ書き換えても取得物は変わらず、中身と名前がズレる）。
# lane: "fl2va"=/h3・/h3t2v・/h3long / "r2v"=/h3ref / "both"=両方
H3_CIVITAI_LORAS = [
    {"name": "HMNSFW AIO V2",                 "version": 3206518, "file": "HMNSFW_AIO_V2.safetensors",
     "mb": 296,  "trigger": "hmmotion",   "strength": 0.5, "lane": "fl2va", "on": True},
    {"name": "HMPussy vagassist",             "version": 3215304, "file": "vagassist_e40.safetensors",
     "mb": 296,  "trigger": "Vagina",     "strength": 1.0, "lane": "fl2va", "on": True},
    {"name": "HMPenis",                       "version": 3218160, "file": "HMPenis_v2_e35.safetensors",
     "mb": 296,  "trigger": "HMPenis",    "strength": 0.8, "lane": "fl2va", "on": True},
    {"name": "HMBreasts",                     "version": 3216751, "file": "HMBreasts_085e0750_e40.safetensors",
     "mb": 296,  "trigger": "HMBreasts",  "strength": 0.8, "lane": "fl2va", "on": True},
    {"name": "H3 Motion Booster",             "version": 3205912, "file": "H3_Motion_Booster.safetensors",
     "mb": 296,  "trigger": "dynfb1",     "strength": 0.6, "lane": "fl2va", "on": True},
    {"name": "NaughtyTimes pruned r128 v2",    "version": 3212436, "file": "NaughtyTimes_pruned_r128_v2.safetensors",
     "mb": 1069, "trigger": "",           "strength": 0.7, "lane": "fl2va", "on": True},
    {"name": "Cook POV Missionary Insertion",  "version": 3210503, "file": "H3_Mis_Insrt_v07.safetensors",
     "mb": 296,  "trigger": "",           "strength": 0.7, "lane": "both",  "on": True},
]

# レーン別の適用リスト。H3_LORAS（従来）は両レーンに効くので触らない＝後方互換。
# H3_NSFW_LORA_APPLY=False（既定）なら両方とも空のまま＝WF もプロンプトも現行と 1 バイトも変わらない。
H3_LORAS_FL2VA = []   # /h3・/h3t2v・/h3long（fl2va）だけに適用
H3_LORAS_R2V   = []   # /h3ref（r2v）だけに適用
if H3_NSFW_LORA_APPLY:
    for _cl in H3_CIVITAI_LORAS:
        if not _cl.get("on"):
            continue
        _ent = {"file": _cl["file"], "strength": float(_cl.get("strength", 1.0)),
                "trigger": (_cl.get("trigger") or "")}
        _lane = _cl.get("lane", "fl2va")
        if _lane in ("fl2va", "both"):
            H3_LORAS_FL2VA.append(dict(_ent))
        if _lane in ("r2v", "both"):
            H3_LORAS_R2V.append(dict(_ent))

# --- Turbo（蒸留 LoRA で 20 step -> 4〜8 step。MiniMax 公式も 2026-08-07 に名指しで言及）-----------
# True にすると「LoRA の DL + 専用ノード clone + steps 切替 + WF への挿入」まで一括で有効になる。
# ★ 専用ノード `MiniMaxH3TurboLoRA` を使うこと（汎用 LoraLoaderModelOnly では代替できない）:
#   pruned/int8 ベースでは LoRA の delta が collapsed embedding 空間にあり、ノードが同梱の
#   h3_silu_temb_grid から silu(t_emb) を補間して adaln に毎 forward 再注入することで初めて効く。
#   これを省くと「プラグイン無しだと画質が落ちる」（node issue #6 のコメント）状態になる。
# ★ ノードは **v1.2.3 にピン**（2026-08-07 リリース。ComfyUI の ModelSamplingAV に自動追従＋
#   int8 の fc2 LoRA が skip される不具合を修正）。v1.1.0 以前は ModelSamplingAV 導入後の
#   ComfyUI と噛み合わず音声が歪む／int8 で LoRA が部分適用になる。
H3_TURBO          = False
H3_TURBO_STEPS    = 8      # ckpt850 は 4 でも十分シャープ。8 は品質マージン（実測で詰める）
H3_TURBO_STRENGTH = 1.0    # ぼやけ→上げる(1.05-1.2) / 過鋭化ノイズ→下げる(0.8-0.95)
H3_TURBO_LOW_VRAM = False  # ノードの low_vram スイッチ
H3_TURBO_SAMPLER  = True   # 専用 SAMPLER を使う。False で stock（ComfyUI が ModelSamplingAV 対応なら可）

# NSFW: PinkFluffyBunny（fl2va・strength 0.5・apache-2.0・非 gated）。
#   ※ X で紹介された NaughtyTimes / Blackfrost はどちらも配布停止済み（2026-08-07 確認）。
H3_INSTALL_NSFW_LORA = False

# --- クリップ連結（長尺化。/h3long が使う）-------------------------------------------------------
# NikoDemon80/ComfyUI-H3-Motion-Context（GPL-3.0・pip 依存ゼロ・追加モデル 0）。
# 前クリップの末尾フレームと音声を「参照」ではなく「そのクリップ自身の時間軸に載った続き」として
# ピン留めするので、継ぎ目で動きが 0 に戻らず、音も途切れない（timeline モードで相関 0.95+）。
# 対応は MiniMaxH3ImageToVideo（= /h3）と t2v。r2v は非対応。
H3_CHAIN            = True
H3_CHAIN_CTX_FRAMES = 22      # 有効値 5 / 22 / 39（VAE 制約）。22 が推奨
H3_CHAIN_CTX_AUDIO  = 22      # 末尾映像と end-align させる
H3_CHAIN_AUDIO_MODE = "timeline"   # ★ "ref" にすると相関 0.45 まで落ち継ぎ目でクリック音が入る
H3_CHAIN_USE_LATENT = True    # 前クリップの latent を Save/Load 経由で渡し VAE 往復を 1 回減らす

# --- 長尺のクリップ間 seed（顔・ディテールのぶれ対策）--------------------------------------------
# True(既定): /h3long の全クリップで **同じ seed** を使う。seed=-1 のときはループに入る前に 1 回だけ
#   乱数を確定して共有する。従来は seed + i*1000 とクリップ毎にずらしていたため、肌・布・髪などの
#   テクスチャが毎クリップ変わっていた（「動くとディテールが変わる」の一因）。
#   リトライ時だけ +1 して条件を変える（同一条件で 2 回試しても無駄なため）。
# False で従来（クリップ毎に派生）へ戻せる。
H3_LONG_SEED_LOCK = True

# --- 追加で clone するカスタムノード（フラグから導出。既定は空＝core のみで動く）-----------------
_H3_NODE_REPOS = {
    "firstblock": ("ComfyUI-MiniMaxH3-FirstBlockCache",
                   "https://github.com/duckyshell/ComfyUI-MiniMaxH3-FirstBlockCache", None),
    "spectrum":   ("ComfyUI-Spectrum-MiniMax-H3",
                   "https://github.com/xmarre/ComfyUI-Spectrum-MiniMax-H3", None),
    # "easycache" は ComfyUI core 内蔵なので clone 不要
}
H3_CUSTOM_NODES = []
if H3_CACHE in _H3_NODE_REPOS:
    H3_CUSTOM_NODES.append(_H3_NODE_REPOS[H3_CACHE])
if H3_TURBO:
    H3_CUSTOM_NODES.append(("ComfyUI-MiniMax-H3-Turbo",
                            "https://github.com/Larryvrh/ComfyUI-MiniMax-H3-Turbo", "v1.2.3"))
if H3_CHAIN:
    H3_CUSTOM_NODES.append(("ComfyUI-H3-Motion-Context",
                            "https://github.com/NikoDemon80/ComfyUI-H3-Motion-Context", None))
    if H3_CACHE != "off":
        # ステップスキップ系はピン留めされた（進化しない）行を扱えず連結を壊す（README 明記）
        print(f"⚠️ H3_CHAIN=True のため H3_CACHE={H3_CACHE!r} を off にします（連結と併用不可）。")
        H3_CACHE = "off"
        H3_CUSTOM_NODES = [_n for _n in H3_CUSTOM_NODES if _n[0] not in
                           (_H3_NODE_REPOS["firstblock"][0], _H3_NODE_REPOS["spectrum"][0])]

# --- 固定カメラ節（NSFW proven 技法）-----------------------------------------------------------
# 動的/移動カメラは顔がドリフト/変化する。fixed（静止）カメラで同一性を保つのが強く推奨。
# camera=="fixed" のとき r2v/i2v/t2v のプロンプト末尾へ本節を付与する（dynamic は付与しない）。
_H3_FIXED_CAMERA_CLAUSE = "Static locked-off camera, fixed framing, no camera movement, consistent face and identity."
H3_FIXED_CAMERA_DEFAULT = True   # camera 未指定/無効時に fixed を既定にするゲート

# --- プロンプト構造（公式 skill 準拠）---------------------------------------------------------
# 1=Ref2VA の 6 節 / Base の 3 節に自動展開（H3 が学習した形式）。0=従来の平文連結に戻す。
# ユーザーが自分で節名を書いた場合は素通しする（明示指定を尊重）。
H3_PROMPT_STRUCTURED = 1

# --- 台詞の抑止（H3 は音声ネイティブ＝黙っていると prompt 文を喋る）-------------------------------
# 公式仕様（base-en.txt 4.4/4.6）: 台詞は description 内に (S1) + <d>[Lang] ...</d> で書く。
# 「発声しない人物には speaker ID を与えない」＝台詞を出さないことも description 側で明示する。
# overall_soundscape は "ambient / 動作音 / 非言語の人間音（呼吸・喘ぎ）" 専用で、
# 台詞をここに書く（"No narration." 等）のは仕様外＝効かない。
# 1=台詞が要らないときに no-speech 節を description に付与（既定）。0=付与しない。
# ユーザーが台詞を書いた場合／voice 参照 <Audio N> がある場合は自動的に付与しない。
H3_NO_SPEECH = 1

# --- プロンプトの英語化（★台詞化の真因対策）-----------------------------------------------------
# 公式 SKILL.md の Output Rules: "Write rewrite sections in English; preserve dialogue, lyrics,
# and visible scene text in their original language."
# ＝ 説明文は英語で書き、**原語のまま置いてよいのは台詞・歌詞・画面内の文字だけ**。
# 日本語プロンプトをそのまま detailed_description に入れると、H3 はそれを「原語で置かれた台詞」と
# みなして読み上げる（2026-08-09 実機で確認。英語の no-speech 節を足しても効かないのは、
# 日本語テキストの存在自体が台詞の合図になっているため）。
# 1=非英語プロンプトを Claude Haiku で英語化（台詞は公式書式 <d>[Japanese] ...</d> で保持）。0=しない。
H3_AUTO_EN = 1

# --- r2v 参照入力の API 形式（ビルド依存なので切替可能にする）-------------------------------------
# 2026-08-08 実機: ref_images は型 COMFY_AUTOGROW_V3 で /object_info はグループ名しか公開せず、
# min=0 のためサーバ側にスロットが 0 個 → dynamic_paths にフラット名が無く build_nested_inputs が
# 畳めない。どの形式が通るかがビルド依存なので固定せず、probe_h3_ref_format() で判別する。
#   "flat"       : {"ref_image_0": [id,0]}              → 08-08 実機で execute() が TypeError
#   "group_dict" : {"ref_images": {"ref_image_0": ...}} → 08-07 実機でエラー無しに黙って無視
#   "group_list" : {"ref_images": [[id,0], ...]}        → 未検証
#   "group_link" : {"ref_images": [id,0]}               → 未検証（1 枚のみ）
# 判明したらここを固定する。i2v(/h3) は first_frame が静的入力なので本設定と無関係に動く。
# ★ 実 API が受理するのは「ドット付き」だけ（2026-09-02 に get_finalized_class_inputs で実証）。
#   finalize_prefix(prefix_list, id) = ".".join(prefix_list + [id]) なので実キーは
#   ref_images.ref_image_0。フラット名も グループ名も受理されず、参照が黙って無視される。
H3_REF_FORMAT = "dotted"

# --- NSFW ワークフロー技法メモ（proven・非機能・ドキュメントのみ）--------------------------------
# MiniMax H3 は既定で性器データセットを含まない。explicit/NSFW 動画では自前の性器クローズアップ
# 参照画像（任意で 5-15s の参照エロ動画も）を用意し、プロンプト内で <Picture N> タグで参照する。
#   image1=人物/シーン(<Picture 1>)、image2+=性器クローズアップ参照(<Picture 2> …、接続順)。
#   例: "the girl in <Picture 1> spreads her legs in an M-shape, exposing her pussy (see <Picture 2>)"
#   例: "the girl in <Picture 1> makes the penis (see <Picture 2>) bounce"
# さらに固定カメラ推奨（上記 _H3_FIXED_CAMERA_CLAUSE）。explicit 文言はユーザーが書く（強制注入しない）。
_H3_NSFW_GUIDE = (
    "H3 は既定で性器データ無し。explicit は image1=人物/シーン、image2+=性器クローズアップ参照を添付し "
    "プロンプトで <Picture N> タグ参照（接続順）。fixed カメラ推奨（dynamic は顔ドリフト）。"
)

# --- 行為プリセット（act / intensity）-----------------------------------------------------------
# H3 は「何をしているか」を description に具体的に書くほど動きが安定する（曖昧だと静止しがち）。
# act の分類キーは統合動画ノート（_gen_video_unified.py の _ACT_AUDIO）の 7 種に揃える
# ＝将来 声パック・効果音と連携するとき同じキーがそのまま使える。
#
# body_en は **その行為の動作だけ**を書く（カメラも被写体の容姿も書かない。容姿は入力画像が決める。
#   カメラは _H3_FIXED_CAMERA_CLAUSE が別途担当する）。
# ★ 男性が絡む行為（oral / sex / back / cowgirl / climax）は **男性パートナーの身体を明示**する。
#   書かないと男性器が女性側に生える事故（futanari）が起きる＝統合動画で実績のある規律。
# sound_en は overall_soundscape 節にそのまま入る。公式 4.6 より、ここに書けるのは
#   **ambient・動作音・非言語の人間音（呼吸/喘ぎ/肌の接触音）だけ**。
#   台詞・ナレーション・歌への言及を書いてはいけない（仕様外＝効かないどころか台詞化を誘発する）。
H3_ACT_PRESETS = {
    "foreplay": {
        "ja": "前戯（キス・愛撫）",
        "body_en": ("Her partner kisses her and caresses her body with slow deliberate hands, "
                    "both of them still partly clothed, her back arching into the touch."),
        "sound_en": ("Quiet indoor ambience with soft breathing, panting, the wet sound of kissing "
                     "and the rustle of clothing and sheets."),
    },
    "oral": {
        "ja": "フェラチオ",
        "body_en": ("She kneels in front of her male partner and takes his erect penis into her mouth, "
                    "her head bobbing in a steady rhythm while one hand holds his base."),
        "sound_en": ("Wet suction and slurping, her muffled breathing and panting through the nose, "
                     "and the small shifts of two bodies."),
    },
    "cunnilingus": {
        "ja": "クンニリングス（受け）",
        "body_en": ("Her male partner's head is between her spread thighs and he licks her, "
                    "while her hips squirm and her hands grip the sheets."),
        "sound_en": ("Wet licking sounds, her rising panting and breathing, faint moans, "
                     "and sheets shifting under her."),
    },
    "sex": {
        "ja": "挿入（正常位）",
        "body_en": ("Her male partner thrusts his erect penis into her in the missionary position "
                    "with steady deep strokes, her body rocking with every thrust."),
        "sound_en": ("Rhythmic skin-on-skin impacts, deep breathing and panting, her moans, "
                     "and the creak of the bed."),
    },
    "back": {
        "ja": "バック（後背位）",
        "body_en": ("She is on all fours and her male partner thrusts his erect penis into her from behind, "
                    "gripping her hips, her soft flesh rippling with each impact."),
        "sound_en": ("Hard rhythmic skin impacts, her moans, his heavy breathing and panting, "
                     "and the bed shifting under them."),
    },
    "cowgirl": {
        "ja": "騎乗位",
        "body_en": ("She straddles her male partner and rides him, dropping her hips up and down on "
                    "his erect penis in a steady rhythm, her chest bouncing with each drop."),
        "sound_en": ("Wet rhythmic impacts, her moans above him, and both of them breathing hard "
                     "and panting."),
    },
    "climax": {
        "ja": "絶頂",
        "body_en": ("Her male partner thrusts his erect penis into her hard and fast as she reaches orgasm, "
                    "her whole body trembling and tightening, her toes curling."),
        "sound_en": ("Fast hard skin impacts, ragged gasping and loud moans rising to a peak, "
                     "then heavy breathing and panting."),
    },
}

# 強度。★ "normal" は空文字＝何も足さない（既定＝現行のプロンプトと完全一致）。
H3_INTENSITY = {
    "soft":   "Slow gentle pace, relaxed soft expression, quiet steady breathing.",
    "normal": "",
    "strong": "Fast hard pace, intense flushed expression, mouth open, sweat on the skin, trembling.",
}

# --- MiniMax H3 モデル（bridge の copy 対象。dest は models/ 配下の相対パス。★ setup と同ファイル）---
if H3_TE_MODE == "heretic":
    _H3_TE_PREF  = _H3_TE_HERETIC
    _H3_TE_ENTRY = {"repo_id": "ethanfel/Qwen3-VL-32B-Ultra-Heretic-MiniMax-H3-ComfyUI-INT8-ConvRot",
                    "repo_file": _H3_TE_HERETIC, "dest": f"text_encoders/{_H3_TE_HERETIC}"}
elif H3_TE_MODE == "int4":
    _H3_TE_PREF  = _H3_TE_INT4
    _H3_TE_ENTRY = {"repo_id": _H3_Q_REPO,
                    "repo_file": f"text_encoders/{_H3_TE_INT4}", "dest": f"text_encoders/{_H3_TE_INT4}"}
else:
    _H3_TE_PREF  = _H3_TE_STOCK
    _H3_TE_ENTRY = {"repo_id": "Comfy-Org/MiniMax-H3",
                    "repo_file": f"text_encoders/{_H3_TE_STOCK}", "dest": f"text_encoders/{_H3_TE_STOCK}"}

# diffusion 本体は H3_QUANT で切替（dest のファイル名も量子化ごとに別名＝キャッシュが混ざらない）
_H3_FL2VA = {"repo_id": _H3_FL2VA_BY_Q[_H3_Q][0], "repo_file": _H3_FL2VA_BY_Q[_H3_Q][1],
             "dest": f"diffusion_models/{_H3_FL2VA_BY_Q[_H3_Q][2]}"}

MODELS_H3 = [
    {"repo_id": _H3_R2V_BY_Q[_H3_Q][0], "repo_file": _H3_R2V_BY_Q[_H3_Q][1],
     "dest": f"diffusion_models/{_H3_R2V_BY_Q[_H3_Q][2]}"},
] + ([_H3_FL2VA] if H3_ENABLE_FL2VA else []) + [
    _H3_TE_ENTRY,
    {"repo_id": "Comfy-Org/MiniMax-H3", "repo_file": "vae/minimax_h3_video_vae_fp16.safetensors",
     "dest": "vae/minimax_h3_video_vae_fp16.safetensors"},
    {"repo_id": "Comfy-Org/MiniMax-H3", "repo_file": "vae/minimax_h3_audio_vae_fp32.safetensors",
     "dest": "vae/minimax_h3_audio_vae_fp32.safetensors"},
]

MODELS_VFI = [
    {"repo_id": "Kijai/GIMM-VFI_safetensors", "repo_file": "gimmvfi_r_arb_lpips_fp32.safetensors",
     "dest": "interpolation/gimm-vfi/gimmvfi_r_arb_lpips_fp32.safetensors"},
    {"repo_id": "Kijai/GIMM-VFI_safetensors", "repo_file": "raft-things_fp32.safetensors",
     "dest": "interpolation/gimm-vfi/raft-things_fp32.safetensors"},
]

# --- 追加 LoRA（フラグ ON のときだけ DL。dest は models/loras 配下）------------------------------
H3_TURBO_LORA_FILE = "minimax_h3_turbo_4step_ema_ckpt850.safetensors"   # 780MB・pruned int8_convrot 対応と明記
H3_NSFW_LORA_FILE  = "PinkFluffyBunny-alpha-lora.safetensors"           # 2.31GB・fl2va・推奨 strength 0.5
MODELS_LORA = []
if H3_TURBO:
    MODELS_LORA.append({"repo_id": "larryvrh/MiniMax-H3-Turbo-Lora", "repo_file": H3_TURBO_LORA_FILE,
                        "dest": f"loras/{H3_TURBO_LORA_FILE}"})
if H3_INSTALL_NSFW_LORA:
    MODELS_LORA.append({"repo_id": "SexGod1979/PinkFluffyBunny-MiniMax-H3", "repo_file": H3_NSFW_LORA_FILE,
                        "dest": f"loras/{H3_NSFW_LORA_FILE}"})

# Civitai は HF ではないので取得経路が別（cell2 の civitai ブロックが担当）。
# 必須モデルゲートには入れない＝無くても生成は成立する（任意扱い）。
MODELS_CIVITAI = []
if H3_INSTALL_CIVITAI_LORA:
    for _cl in H3_CIVITAI_LORAS:
        if _cl.get("on"):
            MODELS_CIVITAI.append({"name": _cl["name"], "version": int(_cl["version"]),
                                   "file": _cl["file"], "mb": int(_cl.get("mb", 0)),
                                   "dest": "loras/" + _cl["file"]})

# --- Secrets（COMPAT_SECRETS の _secret() 経由。Colab userdata / RunPod 環境変数 両対応）---
DISCORD_BOT_TOKEN = _secret("DISCORD_BOT_TOKEN")
_ch_single = _secret("DISCORD_CHANNEL_ID")
_ch_multi  = _secret("DISCORD_CHANNEL_IDS")
_ids = []
for _v in [_ch_single] + (_ch_multi.split(",") if _ch_multi else []):
    _v = (_v or "").strip()
    if _v.isdigit():
        _ids.append(int(_v))
DISCORD_CHANNEL_IDS = list(dict.fromkeys(_ids))
DISCORD_CHANNEL_ID  = DISCORD_CHANNEL_IDS[0] if DISCORD_CHANNEL_IDS else 0
DISCORD_GUILD_ID    = int(_secret("DISCORD_GUILD_ID", "0") or "0")

print("TE mode: ", H3_TE_MODE, "/ 後段:", dict(loudnorm=H3_LOUDNORM, mosaic=H3_MOSAIC, vfi=H3_VFI, grain=H3_GRAIN))
print("生成:     ", dict(steps=(H3_TURBO_STEPS if H3_TURBO else H3_STEPS), cache=H3_CACHE,
                       structured=H3_PROMPT_STRUCTURED, fl2va=H3_ENABLE_FL2VA,
                       turbo=H3_TURBO, nsfw_lora=H3_INSTALL_NSFW_LORA, use_drive=H3_USE_DRIVE))
print("civitai:  ", dict(dl=H3_INSTALL_CIVITAI_LORA, n=len(MODELS_CIVITAI), apply=H3_NSFW_LORA_APPLY,
                       fl2va=len(H3_LORAS_FL2VA), r2v=len(H3_LORAS_R2V)))



# ══════════════════════════════════════════════════════════════════
# ローカル既定の上書き（自動生成）
# ══════════════════════════════════════════════════════════════════
H3_LORA_CATALOG = [
    # --- r2v（/h3ref）専用。AfterMidnight: "use only ref2va trained loras" ---
    {"file": "AfterMidnight_ref2va_h3_sexytime_rank64-v1.2.safetensors",
     "lane": "r2v", "strength": 1.0, "trigger": "", "note": "性行為・動きの一貫性（apache-2.0）"},
    {"file": "AfterMidnight_ref2va_h3_softer_rank64_v1.safetensors",
     "lane": "r2v", "strength": 0.9, "trigger": "", "note": "ディテール寄り（apache-2.0）"},
    # --- fl2va（/h3・/h3t2v・/h3long）専用 ---
    {"file": "NaughtyTimes_pruned_r128_v2.safetensors",
     "lane": "fl2va", "strength": 0.5, "trigger": "", "note": "pruned int8 用。0.5 を超えるなと明記"},
    {"file": "PinkFluffyBunny-pruned-fl2va-v1-rank128.safetensors",
     "lane": "fl2va", "strength": 0.5, "trigger": "", "note": "pruned int8 で 0.5（apache-2.0）"},
    # --- Turbo（/lora では積まない。H3_TURBO 系が扱う）---
    {"file": "minimax_h3_ref2v_turbo_4step_v0.1_comfyui_resized_avg_rank_21_bf16.safetensors",
     "lane": "r2v", "strength": 1.0, "trigger": "", "note": "Turbo（専用ノード不要）"},
    {"file": "minimax_h3_fl2v_turbo_8step_v1.0_comfyui_resized_avg_rank_21_bf16.safetensors",
     "lane": "fl2va", "strength": 1.0, "trigger": "", "note": "Turbo（専用ノード不要）"},
]
# cell1 の H3_CIVITAI_LORAS（lane つき）もカタログに合流させる
for _cl_c in (globals().get("H3_CIVITAI_LORAS") or []):
    _lane_c = {"r2v": "r2v", "both": "both"}.get(_cl_c.get("lane", "fl2va"), "fl2va")
    H3_LORA_CATALOG.append({"file": _cl_c.get("file", ""), "lane": _lane_c,
                            "strength": _cl_c.get("strength", 1.0),
                            "trigger": _cl_c.get("trigger", ""), "note": _cl_c.get("name", "")})

# --- Turbo: 経路別ファイル + 専用ノード不要モード ---------------------------------------------
# drbaph の「変換済み」版は models/loras に置くだけで効く（専用ノードが要るのは larryvrh の生 LoRA と
# Civitai 2838852。どちらも採らない）。ノートも LoRA も無ければ自動で通常 step に戻る。
H3_TURBO          = True
H3_TURBO_PLAIN    = True
H3_TURBO_SAMPLER  = False   # plain 版は専用サンプラーを持たない（stock euler が作者推奨）
H3_TURBO_LORA_BY_LANE = {
    "r2v":   "minimax_h3_ref2v_turbo_4step_v0.1_comfyui_resized_avg_rank_21_bf16.safetensors",
    "fl2va": "minimax_h3_fl2v_turbo_8step_v1.0_comfyui_resized_avg_rank_21_bf16.safetensors",
}

# --- SigmaShift（drbaph 推奨: video 12 / audio 4-6。ノード既定の audio 3.0 では音が歪む）---
H3_SHIFT_VIDEO = 12.0
H3_SHIFT_AUDIO = 5.0

# --- 取得するモデル（必須ゲートとダウンローダが同じ定義を読む＝ズレようがない）-----------------
# fl2va は Civitai の RedCraft に差し替えるので、HF の素 fl2va は引かない。
MODELS_H3 = [_m_h3 for _m_h3 in MODELS_H3 if "fl2va" not in _m_h3.get("dest", "").lower()]
MODELS_CIVITAI = list(MODELS_CIVITAI) + [
    {"name": "RedCraft Hybrid H3 A2A beta2", "version": 3262321,
     "file": "redcraftHybridH3A2A_h3A2AREDBeta2.safetensors", "mb": 21469,
     "dest": "diffusion_models/redcraftHybridH3A2A_h3A2AREDBeta2.safetensors"},
]
# Turbo / NSFW LoRA は「変換済み・専用ノード不要」のものだけを引く。
# larryvrh の生 LoRA と Civitai 2838852 は専用ローダーが要るので採らない。
MODELS_LORA = [
    {"repo_id": "drbaph/MiniMax-H3-Turbo-Lora-ComfyUI",
     "repo_file": "minimax_h3_ref2v_turbo_4step_v0.1_comfyui_resized_avg_rank_21_bf16.safetensors",
     "dest": "loras/minimax_h3_ref2v_turbo_4step_v0.1_comfyui_resized_avg_rank_21_bf16.safetensors"},
    # ★ lightx2v の**生** LoRA を使ってはいけない。plain 適用（LoraLoaderModelOnly）は
    #   変換済みでないと time-conditioning の再注入が効かず画質が落ちる。
    #   drbaph が lightx2v 版を ComfyUI 用に変換したものが正（2026-09-01 に実在確認）。
    {"repo_id": "drbaph/MiniMax-H3-Turbo-Lora-ComfyUI",
     "repo_file": "minimax_h3_fl2v_turbo_8step_v1.0_comfyui_resized_avg_rank_21_bf16.safetensors",
     "dest": "loras/minimax_h3_fl2v_turbo_8step_v1.0_comfyui_resized_avg_rank_21_bf16.safetensors"},
    {"repo_id": "SexGod1979/AfterMidnight-MiniMax-H3-NSFW",
     "repo_file": "AfterMidnight_ref2va_h3_sexytime_rank64-v1.2.safetensors",
     "dest": "loras/AfterMidnight_ref2va_h3_sexytime_rank64-v1.2.safetensors"},
    {"repo_id": "SexGod1979/PinkFluffyBunny-MiniMax-H3",
     "repo_file": "PinkFluffyBunny-pruned-fl2va-v1-rank128.safetensors",
     "dest": "loras/PinkFluffyBunny-pruned-fl2va-v1-rank128.safetensors"},
]
# VRAM 退避用の int4 TE（Heretic が 31.8GB に載らなかったときの唯一の逃げ道）。
# 中身は stock の量子化＝検閲版なので、載るなら Heretic のまま使う。
MODELS_TE_FALLBACK = [
    {"repo_id": _H3_Q_REPO, "repo_file": _H3_TE_INT4, "dest": f"text_encoders/{_H3_TE_INT4}"},
]

# ==== SYNBAI_H3_CONFIG_END ====（pull_models_h3.py がここまでを exec して設定を読む）


# ══════════════════════════════════════════════════════════════════
# ローカル初期化（元ノート cell2 の置き換え）
# ══════════════════════════════════════════════════════════════════
import os          # ★ 素の os。LOCAL_HEADER_H3 は _os_l、cell1 は _os_c と
                   #   別名 import しているので、ここで入れないと _have_model 等が
                   #   NameError になる（2026-09-01 実機で bot 起動前に落ちた）
import glob as _glob_i
import shutil as _shutil_i
import subprocess as _sp_i
import tempfile as _tf_i

# --- Drive API スタブ（cell6 の _drive_share_link まわりが参照しても落ちないように） ---
_DRIVE_API_OK = False
_drive_service = None
_drive_mount_mode = 'plain'

# 作業ファイルを同じボリュームに寄せる（C: 直下の %TEMP% に散らさない）
_tf_i.tempdir = H3_TMP

# --- GPU 確認は行わない（torch を import すると CUDA コンテキストを握る。GPU 情報は ComfyUI の /system_stats で取る）---
# --- ffmpeg（後段の loudnorm / モザイク / 再エンコードに必須） ---
_ff = _shutil_i.which('ffmpeg')
if _ff:
    try:
        _filters = _sp_i.run(['ffmpeg', '-hide_banner', '-filters'],
                             capture_output=True, text=True, timeout=60,
                             encoding='utf-8', errors='replace').stdout
        _lack_f = [_n for _n in ('loudnorm', 'minterpolate') if _n not in _filters]
        if _lack_f:
            print(f'⚠️ ffmpeg に {_lack_f} フィルタがありません（該当する後段は無音で no-op になります）')
        else:
            print(f'ffmpeg OK: {_ff}')
    except Exception as _e_ff:
        print(f'⚠️ ffmpeg の検査に失敗（続行）: {_e_ff}')
else:
    print('⚠️ ffmpeg が PATH にありません。loudnorm / モザイク / 再エンコードが動きません。'
          ' setup_local_h3.py を実行してください。')

# --- モデル: 必須ゲート + 在庫レポート ---
_models_root = _H3_COMFY_BASE + '/models'


def _have_model(rel):
    _p = f'{_models_root}/{rel}'
    return os.path.exists(_p) and os.path.getsize(_p) > 0


_te_now = ([_f for _f in _h3_te_order() if _have_model(f'text_encoders/{_f}')] or [None])[0]
_fl2va_name = (globals().get('_H3_FL2VA_MODEL_LOCAL') or _H3_FL2VA_BY_Q[_H3_Q][2])
_required = {
    'r2v diffusion': _have_model(f'diffusion_models/{_H3_R2V_BY_Q[_H3_Q][2]}'),
    'text encoder': bool(_te_now),
    'video VAE': _have_model('vae/minimax_h3_video_vae_fp16.safetensors'),
    'audio VAE': _have_model('vae/minimax_h3_audio_vae_fp32.safetensors'),
}
_lack = [_k for _k, _v in _required.items() if not _v]
_H3_MODELS_MISSING = list(_lack)


def check_required_models():
    """必須モデルが無ければ RuntimeError。import 時には raise しない（サーバーが /health で見せる）。"""
    if _H3_MODELS_MISSING:
        raise RuntimeError(
            f'必須モデルが揃っていません: {_H3_MODELS_MISSING}。'
            f' python pull_models_h3.py を実行してください（部分 DL はレジュームされます）。'
            f' 配置先: {_models_root}')


if _lack:
    print(f'⚠️ 必須モデル不足: {_lack}（check_required_models() が拒否します）')
else:
    print(f'必須モデル OK（quant={_H3_Q} / TE={_te_now}）')
if _te_now != _h3_te_order()[0]:
    print(f'⚠️ 希望 TE({_h3_te_order()[0]}) が無く {_te_now} で稼働します。')
    if H3_TE_MODE == 'heretic':
        print('   NSFW 拒否率が上がります（stock 99/100 vs heretic 4/100）。')

_have_fl2va = _have_model(f'diffusion_models/{_fl2va_name}')
if _have_fl2va:
    print(f'fl2va OK: {_fl2va_name}')
else:
    print(f'⚠️ fl2va モデルが無いため /h3・/h3t2v・/h3long は使えません: {_fl2va_name}')

_lora_dir = _models_root + '/loras'
if os.path.isdir(_lora_dir):
    _lo_n = len([_f for _f in os.listdir(_lora_dir) if _f.endswith('.safetensors')])
    print(f'LoRA: {_lo_n} 件（{_lora_dir}）')

# --- 起動時の掃除（放置すると増え続けるもの） ---
try:
    if os.path.exists(LOCAL_LOG_PATH) and os.path.getsize(LOCAL_LOG_PATH) > 50 * 1024 * 1024:
        # Windows は稼働中のログを消せないので起動時に回す（掴まれていたら次回）
        os.replace(LOCAL_LOG_PATH, LOCAL_LOG_PATH + '.1')
except OSError:
    pass
try:
    # DL の中断で残った partial（Colab で 109GB 枯渇の実績）
    _stage_n = 0
    for _pat in ('*.incomplete', '*.aria2'):
        for _f in _glob_i.glob(f'{_H3_ROOT}/models_cache/.hf_stage/**/{_pat}', recursive=True):
            try:
                os.remove(_f)
                _stage_n += 1
            except OSError:
                pass
    if _stage_n:
        print(f'🧹 DL ステージの partial を {_stage_n} 個掃除しました')
except Exception:
    pass


# === セル3: ComfyUI 起動（非ブロッキング）+ _comfy_watchdog + preflight ===
import subprocess, sys, threading, time, socket, os, queue, json as _json, urllib.request

def _kill_stale_comfy(port):
    """指定ポートを LISTEN しているプロセスを終了する（Linux のプロセス名 kill の代替）。

    元コードはプロセス名でのシグナル送信を使っていたが、そのコマンドは Windows に存在せず
    FileNotFoundError で _launch_comfy が必ず落ちる。ポート基準にすることで、
    Desktop アプリが握っている ComfyUI も含めて確実に開放できる。
    """
    _pids = set()
    try:
        import psutil
        for _c in psutil.net_connections(kind='inet'):
            if _c.laddr and _c.laddr.port == port and _c.status == psutil.CONN_LISTEN and _c.pid:
                _pids.add(_c.pid)
    except Exception:
        # psutil が無い場合は netstat にフォールバック
        try:
            _out = subprocess.run(['netstat', '-ano', '-p', 'TCP'],
                                  capture_output=True, text=True, timeout=15).stdout
            for _line in _out.splitlines():
                _parts = _line.split()
                if len(_parts) >= 5 and _parts[3].upper() == 'LISTENING' \
                        and _parts[1].endswith(f':{port}'):
                    _pids.add(int(_parts[4]))
        except Exception as _e:
            print(f'   ⚠️  既存 ComfyUI の検出に失敗: {_e}')
            return
    _me = os.getpid()
    for _pid in _pids:
        if _pid in (0, _me):
            continue
        try:
            import psutil
            _p = psutil.Process(_pid)
            print(f'   🛑 既存プロセスを終了: pid={_pid} ({_p.name()})')
            _p.terminate()
            try:
                _p.wait(timeout=10)
            except Exception:
                _p.kill()
        except Exception:
            subprocess.run(['taskkill', '/PID', str(_pid), '/T', '/F'],
                           capture_output=True, check=False)



COMFY_URL = f"http://127.0.0.1:{COMFY_PORT}"
os.makedirs(OUTPUT_BASE, exist_ok=True)

def _launch_comfy():
    _kill_stale_comfy(COMFY_PORT)
    time.sleep(1.5)
    _args = [_H3_COMFY_PYTHON, _H3_COMFY_MAIN,
             "--base-directory", _H3_COMFY_BASE,
             "--listen", "127.0.0.1", "--port", str(COMFY_PORT),
             "--enable-cors-header", "*", "--output-directory", OUTPUT_BASE,
             # Windows は WDDM とコンポジタが常時 1〜2GB 握る。Heretic TE(26.4GB) を
             # 31.8GB に載せられるかはこの余白で決まる（--lowvram は付けない: 全 offload で生成が壊滅する）
             "--reserve-vram", str(_H3_RESERVE_VRAM)]
    # ★ stdout は **ログファイルへ直接**（パイプ＋中継スレッドにしない）。2026-09-12 実機:
    #   サーバーを差し替えると旧プロセスのパイプの読み手が消え、ComfyUI が進捗バーを書いた瞬間に
    #   OSError [Errno 22]（壊れたパイプ）でサンプリングが落ちた。ファイルなら親が死んでも壊れない。
    _logf = open(LOG_PATH, "ab")
    _env = dict(os.environ)
    _env.setdefault("PYTHONUTF8", "1")            # 既定 cp932 で UTF-8 ログが壊れるのを防ぐ
    _env.setdefault("PYTHONUNBUFFERED", "1")      # ファイル出力で行が溜まらないように
    _p = subprocess.Popen(_args, stdout=_logf, stderr=subprocess.STDOUT,
                          cwd=_H3_COMFY_INSTALL, env=_env,
                          creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
    globals()["comfy_proc"] = _p
    try:
        _logf.close()   # 子が継承済み。親側のハンドルは閉じてよい
    except Exception:
        pass
    return _p

comfy_proc = None   # start_comfy() が立てる

def _wait_port(port, timeout=600):
    start = time.time()
    while time.time() - start < timeout:
        _p = globals().get("comfy_proc")
        if _p is not None and _p.poll() is not None:
            print(f"ComfyUI exited early: {_p.returncode} (see {LOG_PATH})"); return False
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try: ok = s.connect_ex(("127.0.0.1", port)) == 0
        finally: s.close()
        if ok:
            print(f"Port {port} ready ({int(time.time()-start)}s)"); return True
        time.sleep(0.5)
    return False


# watchdog: ComfyUI が死んだら再起動（1 時間あたり 5 回上限のバックオフ）
_comfy_watchdog_stop = [False]
def _comfy_watchdog():
    _fails = []
    while not _comfy_watchdog_stop[0]:
        time.sleep(30)
        _p = globals().get("comfy_proc")
        if _p is not None and _p.poll() is not None:
            _now = time.time()
            _fails[:] = [t for t in _fails if _now - t < 3600]
            if len(_fails) >= 5:
                print("[watchdog] ComfyUI 再起動が 5 回/h に達したため諦めます"); return
            _fails.append(_now)
            print("[watchdog] ComfyUI 停止検知 → 再起動...")
            _launch_comfy(); _wait_port(COMFY_PORT, timeout=600)
_comfy_watchdog_thread = None

H3_REQUIRED_NODES = ["MiniMaxH3ReferenceToVideo", "MiniMaxH3ImageToVideo", "VAEDecodeAudio",
                     "CreateVideo", "SaveVideo", "SamplerCustomAdvanced", "BasicGuider",
                     "KSamplerSelect", "BasicScheduler"]


def preflight(timeout=180):
    """H3 native ノードが /object_info にあるか。無いノード名のリストを返す（取得失敗は例外）。"""
    with urllib.request.urlopen(f"{COMFY_URL}/object_info", timeout=timeout) as _r:
        _oi = _json.load(_r)
    return [n for n in H3_REQUIRED_NODES if n not in _oi]


def comfy_alive():
    _p = globals().get("comfy_proc")
    return _p is not None and _p.poll() is None


def start_comfy(timeout=600, watchdog=True):
    """ComfyUI を起動してポートを待ち、watchdog を立てる。戻り値は preflight() の欠落ノード。
    import 時には何もしない（サーバーが明示的に呼ぶ）。"""
    check_required_models()
    _launch_comfy()
    if not _wait_port(COMFY_PORT, timeout=timeout):
        raise RuntimeError(f"ComfyUI did not open port {COMFY_PORT}. See {LOG_PATH}")
    global _comfy_watchdog_thread
    if watchdog and (_comfy_watchdog_thread is None or not _comfy_watchdog_thread.is_alive()):
        _comfy_watchdog_stop[0] = False
        _comfy_watchdog_thread = threading.Thread(target=_comfy_watchdog, daemon=True)
        _comfy_watchdog_thread.start()
    return preflight()


def stop_comfy():
    """watchdog を止めてから ComfyUI を終了する（ポート基準なので 8188 の画像側には届かない）。"""
    _comfy_watchdog_stop[0] = True
    _kill_stale_comfy(COMFY_PORT)
    globals()["comfy_proc"] = None

# ComfyUI UI（ローカルなのでトンネル無しで開ける）
def _strip_ansi(s):
    out = []; i = 0
    while i < len(s):
        c = s[i]
        if c == chr(27):
            j = i + 1
            while j < len(s) and s[j] not in "mKHJlh":
                j += 1
            i = j + 1
        else:
            out.append(c); i += 1
    return "".join(out)



# === セル4: MiniMax H3 WF（FLAT graph を API 形式 dict で手書き）+ 生成/後段ヘルパー ===
import os, subprocess, sys, json, time, shutil, copy, random, tempfile, re
import requests

COMFY_URL = f"http://127.0.0.1:{COMFY_PORT}"

# ---- モデルファイル名（★ cell1 の H3_QUANT 由来。ここを直書きに戻すと量子化切替で WF だけ旧名を指す）----
H3_UNET_R2V   = _H3_R2V_BY_Q[_H3_Q][2]
H3_UNET_FL2VA = (globals().get("H3_FL2VA_MODEL_LOCAL")
                 or _H3_FL2VA_BY_Q[_H3_Q][2])
H3_VAE_VIDEO  = "minimax_h3_video_vae_fp16.safetensors"
H3_VAE_AUDIO  = "minimax_h3_audio_vae_fp32.safetensors"

# ---- length: n=max(5, round(sec*24)) を 17 の倍数 +5 に丸める（5s -> 124）----
def _h3_length(sec):
    n = max(5, int(round(float(sec) * 24)))
    return n + (5 - n % 17) % 17

# ---- /object_info キャッシュ ----
_H3_OI = {}
def _h3_object_info():
    if not _H3_OI:
        try:
            r = requests.get(f"{COMFY_URL}/object_info", timeout=180); r.raise_for_status()
            _H3_OI.update(r.json())
        except Exception as e:
            print("[h3] /object_info fetch failed:", str(e)[:120])
    return _H3_OI
def _h3_node_types():
    return set(_h3_object_info().keys())

# ---- TE 選択（H3_TE_MODE 優先 + 実在フォールバック。CLIPLoader 128 に使う）----
def _h3_pick_te():
    te_dir = f"{COMFY_DIR}/models/text_encoders"
    order = _h3_te_order()   # ★ cell1 で一元定義（cell2 の存在判定と同一順）
    for f in order:
        if os.path.exists(f"{te_dir}/{f}"):
            return f
    return order[0]   # 全て不在: 優先名を返す（生成時に明示エラーになる）

# ---- fl2va 実在ゲート（H3_ENABLE_FL2VA=False の既定では未取得。/h3・/h3t2v の前に確認）----
def _h3_fl2va_ready():
    _p = f"{COMFY_DIR}/models/diffusion_models/{H3_UNET_FL2VA}"
    return os.path.exists(_p) and os.path.getsize(_p) > 0
_H3_FL2VA_HINT = (f"fl2va モデル（約{16 if _H3_Q == 'int4' else 21}GB）が未取得のため /h3・/h3t2v は使えません。"
                  "python pull_models_h3.py を実行してください（主軸の /h3ref は r2v で動作します）。")

# ---- LoRA チェーン: UNETLoader(127) -> LoraLoaderModelOnly を追加順に直列 -> 124/126 の model を差し替え ----
# loras が空/全 skip のときは wf を 1 バイトも触らない（＝従来 WF と完全一致。後方互換 assert の根拠）。
def _h3_apply_loras(wf, loras):
    if not loras:
        return wf
    if "LoraLoaderModelOnly" not in _h3_node_types():
        print("[h3] LoraLoaderModelOnly が /object_info に無いため LoRA を skip（graceful）")
        return wf
    src, nid = ["127", 0], 300
    for _lo in loras:
        name = (_lo.get("file") if isinstance(_lo, dict) else _lo) or ""
        stg = float(_lo.get("strength", 1.0)) if isinstance(_lo, dict) else 1.0
        if not name or stg == 0:
            continue
        if not os.path.exists(f"{COMFY_DIR}/models/loras/{name}"):
            print(f"[h3] LoRA 不在のため skip: {name}")
            continue
        wf[str(nid)] = {"class_type": "LoraLoaderModelOnly",
                        "inputs": {"model": src, "lora_name": name, "strength_model": stg}}
        print(f"[h3] LoRA 適用: {name} (strength {stg})")
        src = [str(nid), 0]; nid += 1
    if src != ["127", 0]:
        wf["124"]["inputs"]["model"] = src
        wf["126"]["inputs"]["model"] = src
    return wf

# ---- Turbo（蒸留 LoRA で 4〜8 step）------------------------------------------------------------
# ★ 専用ノード `MiniMaxH3TurboLoRA` を使う（汎用 LoraLoaderModelOnly では代替不可）:
#    pruned/int8 ベースでは LoRA delta が collapsed embedding 空間にあり、ノードが同梱グリッドから
#    silu(t_emb) を補間して adaln に毎 forward 再注入することで初めて効く。
# ★ sampler は `MiniMaxH3TurboSampler`（入力なし・SAMPLER を返す）で node 123 を置換。
#    v1.2.3 は ComfyUI の ModelSamplingAV に自動追従する。H3_TURBO_SAMPLER=False で stock のまま。
# ノード or LoRA 実体が無ければ **通常 step にフォールバック**（黙って 8 step で回して劣化させない）。
def _h3_effective_steps(steps):
    if steps:
        return int(steps)
    if globals().get("H3_TURBO"):
        return int(globals().get("H3_TURBO_STEPS", 8))
    return int(H3_STEPS)

def _h3_turbo_lora_file(lane=None):
    """Turbo LoRA は経路ごとに別ファイル（ref2v 用 / fl2v 用）。

    作者（AfterMidnight / drbaph）が ref2va 系と fl2va 系の混用を明確に禁じているので、
    Turbo も経路に合ったものだけを載せる。未登録の経路は従来の単一ファイルに落ちる。
    """
    _m = globals().get("H3_TURBO_LORA_BY_LANE") or {}
    return str(_m.get(lane) or globals().get("H3_TURBO_LORA_FILE", "") or "")


def _h3_apply_turbo(wf, lane=None):
    if not globals().get("H3_TURBO"):
        return wf
    t = _h3_node_types()
    lf = _h3_turbo_lora_file(lane)
    have_file = bool(lf) and os.path.exists(f"{COMFY_DIR}/models/loras/{lf}")
    # drbaph の「変換済み」Turbo LoRA は専用ノードを必要とせず models/loras に置くだけで効く。
    # 専用ノードが無い環境ではこちらで適用し、steps は H3_TURBO_STEPS のまま使う。
    if globals().get("H3_TURBO_PLAIN") and have_file and "LoraLoaderModelOnly" in t:
        _src_p = wf["126"]["inputs"]["model"]
        wf["330"] = {"class_type": "LoraLoaderModelOnly",
                     "inputs": {"model": _src_p, "lora_name": lf,
                                "strength_model": float(globals().get("H3_TURBO_STRENGTH", 1.0))}}
        wf["124"]["inputs"]["model"] = ["330", 0]
        wf["126"]["inputs"]["model"] = ["330", 0]
        print(f"[h3] Turbo(plain) 有効: {lf} strength={wf['330']['inputs']['strength_model']} "
              f"steps={wf['124']['inputs']['steps']}")
        return wf
    if "MiniMaxH3TurboLoRA" not in t or not have_file:
        print(f"[h3] Turbo 無効（ノード実在={'MiniMaxH3TurboLoRA' in t} / LoRA 実在={have_file}）"
              f"→ 通常 {H3_STEPS} step にフォールバック")
        wf["124"]["inputs"]["steps"] = int(H3_STEPS)
        return wf
    src = wf["126"]["inputs"]["model"]
    wf["330"] = {"class_type": "MiniMaxH3TurboLoRA",
                 "inputs": {"model": src, "lora_name": lf,
                            "strength": float(globals().get("H3_TURBO_STRENGTH", 1.0)),
                            "low_vram": bool(globals().get("H3_TURBO_LOW_VRAM", False))}}
    wf["124"]["inputs"]["model"] = ["330", 0]
    wf["126"]["inputs"]["model"] = ["330", 0]
    if globals().get("H3_TURBO_SAMPLER", True):
        if "MiniMaxH3TurboSampler" in t:
            wf["123"] = {"class_type": "MiniMaxH3TurboSampler", "inputs": {}}
        else:
            print("[h3] Turbo Sampler 不在 → stock サンプラーのまま（ComfyUI が ModelSamplingAV 対応なら可）")
    print(f"[h3] Turbo 有効: {lf} strength={wf['330']['inputs']['strength']} "
          f"steps={wf['124']['inputs']['steps']} sampler={wf['123']['class_type']}")
    return wf

# ---- ブロックキャッシュ（排他・既定 off）。3 種とも double_block を置換するので同時使用不可 ----
# widget は _h3_fill_missing_widgets が /object_info の default で埋めるので、ここでは model 配線だけ行う。
_H3_CACHE_NODES = {
    "firstblock": "ApplyMiniMaxH3FirstBlockCache",   # duckyshell（MIT・依存ゼロ・H3 専用・実測 1.49x）
    "easycache":  "EasyCache",                        # ComfyUI core
    "spectrum":   "SpectrumApplyMiniMaxH3",           # xmarre（reference 埋め込みを認識＝r2v 前提設計）
}

def _h3_apply_cache(wf):
    mode = str(globals().get("H3_CACHE", "off") or "off").strip().lower()
    ct = _H3_CACHE_NODES.get(mode)
    if not ct:
        if mode not in ("", "off", "none"):
            print(f"[h3] 未知の H3_CACHE={mode}（off として扱う）")
        return wf
    if ct not in _h3_node_types():
        print(f"[h3] キャッシュノード {ct} が無いため skip（graceful）: H3_CACHE={mode}")
        return wf
    src = wf["126"]["inputs"]["model"]   # LoRA 適用後の model 源をそのまま受ける
    wf["320"] = {"class_type": ct, "inputs": {"model": src}}
    wf["124"]["inputs"]["model"] = ["320", 0]
    wf["126"]["inputs"]["model"] = ["320", 0]
    print(f"[h3] ブロックキャッシュ有効: {ct}")
    return wf

# ---- SigmaShift（MODEL パッチ。core の MiniMaxH3SigmaShift = 表示名 ModelSamplingMiniMaxH3）----
# 呼ぶ順は LoRA(300番台) -> Turbo(330) -> Cache(320) -> **SigmaShift(360)**。
# 理由: これは「組み上がったモデルのノイズスケジュール」を書き換えるパッチなので、
#   LoRA の delta と Turbo の蒸留が乗り切った後に最後に被せるのが正しい（ComfyUI の
#   ModelSamplingSD3 系と同じ作法＝サンプリングパッチはモデルチェーンの最後尾）。
#   連結(340番台)は conditioning/画像側なのでモデルチェーンとは独立＝前後どちらでも等価だが、
#   モデル系のパッチを連続させて読みやすくするため連結の直前に置く。
# H3_SHIFT_VIDEO/AUDIO がどちらも 0（既定）なら wf を 1 バイトも触らない＝後方互換の砦。
def _h3_apply_sigma_shift(wf, shift_video=None, shift_audio=None):
    # ★ 引数優先・None なら globals。globals を書き換えて 6 分の生成を跨ぐ方式は取らない
    #   （その間に飛んだ別の /h3 が他人の shift 値を拾ってしまう）。
    sv = float((globals().get("H3_SHIFT_VIDEO", 0) if shift_video is None else shift_video) or 0)
    sa = float((globals().get("H3_SHIFT_AUDIO", 0) if shift_audio is None else shift_audio) or 0)
    if sv <= 0 and sa <= 0:
        return wf
    if "MiniMaxH3SigmaShift" not in _h3_node_types():
        print("[h3] MiniMaxH3SigmaShift が /object_info に無いため SigmaShift を skip（graceful）")
        return wf
    def _cl(v, dflt):
        # 0 以下は「未指定」＝ノード既定を使う。指定時は min 0.01 / max 100.0 にクランプ。
        return dflt if v <= 0 else min(100.0, max(0.01, v))
    src = wf["126"]["inputs"]["model"]   # LoRA/Turbo/cache 適用後の model 源をそのまま受ける
    wf["360"] = {"class_type": "MiniMaxH3SigmaShift",
                 "inputs": {"model": src, "shift_video": _cl(sv, 12.0), "shift_audio": _cl(sa, 3.0)}}
    wf["124"]["inputs"]["model"] = ["360", 0]
    wf["126"]["inputs"]["model"] = ["360", 0]
    print(f"[h3] SigmaShift 有効: video={wf['360']['inputs']['shift_video']} "
          f"audio={wf['360']['inputs']['shift_audio']}")
    return wf

# ---- クリップ連結（NikoDemon80/ComfyUI-H3-Motion-Context）------------------------------------------
# 前クリップの末尾を「参照」ではなく「このクリップ自身の時間軸に載った続き」としてピン留めする。
# ノード id は既存の作法（LoRA=300番台 / cache=320 / Turbo=330 / SigmaShift=360）に続けて 340 番台を使う。
_H3_CHAIN_NODES = ("MiniMaxH3MotionContext", "MiniMaxH3MotionContextTrim",
                   "MiniMaxH3MotionContextSaveLatent", "MiniMaxH3MotionContextLoadLatent")
_H3_CTX_GRID = (5, 22, 39, 56)   # VAE 制約。/object_info が読めない環境の保険（実機は _h3_ctx_choices が優先）

def _h3_chain_ready():
    t = _h3_node_types()
    return all(n in t for n in _H3_CHAIN_NODES)

def _h3_ctx_choices():
    """MiniMaxH3MotionContext.context_length の選択肢を /object_info から取る。
    実機（2026-08-10）は **文字列の COMBO**（['22','5','39','56']）。旧形式 spec[0]=list と
    V3 spec[1]['options'] の両方に対応する。戻り値は [(int, 元の要素), ...] の昇順。
    取れなければ None（呼び出し側が _H3_CTX_GRID に落ちる）。"""
    try:
        spec = (_h3_object_info().get("MiniMaxH3MotionContext", {})
                .get("input", {}).get("required", {}).get("context_length"))
        if not isinstance(spec, (list, tuple)) or not spec:
            return None
        opts = spec[0] if isinstance(spec[0], (list, tuple)) else None
        if opts is None and len(spec) > 1 and isinstance(spec[1], dict):
            opts = spec[1].get("options")
        if not isinstance(opts, (list, tuple)) or not opts:
            return None
        out = []
        for o in opts:
            try:
                out.append((int(o), o))   # 元の型（実機は str）をそのまま保持する
            except (TypeError, ValueError):
                continue
        return sorted(out, key=lambda t: t[0]) or None
    except Exception as e:
        print("[h3] context_length choices probe failed:", str(e)[:120])
        return None

def _h3_ctx_len(n):
    """有効値へ切り下げた **int**。_h3_tail_clip の切り出し長と _h3long_eta の算術に使うので
    ここは必ず int を返す（WF に載せる値は _h3_ctx_widget を使うこと）。"""
    n = max(1, int(n))
    grid = [v for v, _ in (_h3_ctx_choices() or [])] or list(_H3_CTX_GRID)
    return max([g for g in grid if g <= n] or [min(grid)])

def _h3_ctx_widget(n):
    """WF の context_length に載せる値。/object_info の選択肢に **入っていた元の要素をそのまま** 返す。
    実機の COMBO は文字列なので int 22 を送ると
    `Value not in list: context_length: 22 not in ['22','5','39','56']` で落ちる。
    選択肢が読めないときだけ str(_h3_ctx_len(n)) にフォールバックする。"""
    n = max(1, int(n))
    ch = _h3_ctx_choices()
    if ch:
        cand = [t for t in ch if t[0] <= n] or [ch[0]]
        return max(cand, key=lambda t: t[0])[1]
    return str(_h3_ctx_len(n))

# latent は **セッション別ディレクトリ**に置く（固定 prefix だと前回セッションの latent を
# 読んでしまい「なぜか前の動画の動きが混ざる」という診断困難な事故になる）。
# ★ clip_index は 1 始まりで使う: ノードは clip_index==0 のとき counter ベースの別名
#   （clip_00001_.safetensors）で保存し、Load 側も「最新ファイル」を拾う挙動に変わるため。
def _h3_latent_dir(sid):
    return f"h3_context/{sid}" if sid else "h3_context"

def _h3_latent_file(sid, save_index):
    return f"{OUTPUT_BASE}/{_h3_latent_dir(sid)}/clip_{int(save_index):05d}.safetensors"

def _h3_apply_chain(wf, ctx):
    """ctx=None なら WF を 1 バイトも変えない。
    ctx={'sid','clip_index'(0起点),'tail_video'(任意),'prev_index'(任意)}。
    tail_video が無いときは **latent の保存だけ**行う（長尺 1 本目＝連結の起点）。"""
    if not ctx or not globals().get("H3_CHAIN", False):
        return wf
    if not _h3_chain_ready():
        print("[h3] 連結ノード未導入 → 素の生成に落とします（graceful）")
        return wf
    _sid = str(ctx.get("sid") or "")
    _idx = int(ctx.get("clip_index", 0))
    _use_latent = bool(globals().get("H3_CHAIN_USE_LATENT", True))
    # --- 次クリップ用の latent 保存（1本目も必ず保存する。ここを飛ばすと 2本目の Load が確実に失敗）---
    if _use_latent:
        wf["343"] = {"class_type": "MiniMaxH3MotionContextSaveLatent",
                     "inputs": {"latent": ["125", 0],
                                "filename_prefix": f"{_h3_latent_dir(_sid)}/clip",
                                "clip_index": _idx + 1}}       # 1 始まり
    _loader = _h3_video_loader()
    _tail = ctx.get("tail_video")
    if not _tail:
        print(f"[h3] 連結: clip {_idx} は起点（latent 保存のみ）")
        return wf
    if not _loader:
        print("[h3] 末尾クリップのローダが無いため連結を skip（graceful）")
        return wf
    lt, ext = _loader
    vkey = _h3_loader_file_key(lt, "video")
    # 350: 末尾クリップを 1 回ロードして IMAGE と AUDIO の両方を得る
    wf["350"] = {"class_type": lt, "inputs": {vkey: _tail}}
    _img_src, _aud_src = ["350", 0], None
    if ext:   # LoadVideo -> GetVideoComponents（0=IMAGE, 1=AUDIO）
        wf["351"] = {"class_type": ext, "inputs": {"video": ["350", 0]}}
        _img_src, _aud_src = ["351", 0], ["351", 1]
    _ctx_in = {
        "conditioning": wf["126"]["inputs"]["conditioning"],   # = ["136", 0]
        "vae": ["119", 0],
        "latent": wf["125"]["inputs"]["latent_image"],         # = ["136", 1]
        "context_frames": _img_src,                            # ノードは末尾 N フレームを採る
        # ★ COMBO は実機で **文字列**（['22','5','39','56']）。int を渡すと Value not in list で落ちる。
        "context_length": _h3_ctx_widget(globals().get("H3_CHAIN_CTX_FRAMES", 22)),
        "encode_mode": "video",
        "anchor_mode": "head",
        "crop": "disabled",
        # 音声を渡せないローダ経路では 0 にする（timeline を要求しつつ音声が無い状態を作らない）
        "audio_context_length": int(globals().get("H3_CHAIN_CTX_AUDIO", 22)) if _aud_src else 0,
        "audio_mode": str(globals().get("H3_CHAIN_AUDIO_MODE", "timeline")),
    }
    if _aud_src is not None:
        _ctx_in["context_audio"] = _aud_src
        _ctx_in["audio_vae"] = ["120", 0]
    else:
        print("[h3] 連結: 音声コンテキスト無し（ローダが AUDIO を返さない）→ audio_context_length=0")
    # 前クリップの latent（VAE 往復が 1 回減り、チェーン下流の音声劣化を抑える）。
    # サンプラー出力を同一グラフで直挿しすると循環参照になるので必ず Save/Load を経由する。
    # ★ Load の latent_path は **ディレクトリ**（ノードは file か directory を解決する）。
    _prev = ctx.get("prev_index")
    if _use_latent and _prev is not None:
        _pi = int(_prev) + 1                       # prev の save_index（1 始まり）
        if os.path.exists(_h3_latent_file(_sid, _pi)):
            wf["342"] = {"class_type": "MiniMaxH3MotionContextLoadLatent",
                         "inputs": {"latent_path": _h3_latent_dir(_sid), "clip_index": _pi}}
            _ctx_in["context_latent"] = ["342", 0]
        else:
            # 実体が無いのに配線すると FileNotFoundError でクリップごと落ちる。
            # 映像・音声コンテキストだけで連結を続ける（品質は落ちるが生成は止めない）。
            print(f"[h3] 連結: 前クリップの latent 不在 → context_latent なしで続行 "
                  f"({_h3_latent_file(_sid, _pi)})")
    wf["340"] = {"class_type": "MiniMaxH3MotionContext", "inputs": _ctx_in}
    wf["126"]["inputs"]["conditioning"] = ["340", 0]
    # ピン留め分を出力から落とす（trim_frames は 340 が返す本数）
    wf["341"] = {"class_type": "MiniMaxH3MotionContextTrim",
                 "inputs": {"images": ["122", 0], "trim_frames": ["340", 1],
                            "audio": ["121", 0], "fps": 24.0, "match_tail": True}}
    wf["130"]["inputs"]["images"] = ["341", 0]
    wf["130"]["inputs"]["audio"] = ["341", 1]
    print(f"[h3] 連結有効: ctx={_ctx_in['context_length']}f audio={_ctx_in['audio_mode']}"
          f"({_ctx_in['audio_context_length']}) clip={_idx} prev={_prev} latent="
          f"{'あり' if 'context_latent' in _ctx_in else 'なし'}")
    return wf

# ---- 末尾クリップの切り出し（前クリップの末尾 N フレーム分を音声込みで mp4 に）----
def _h3_tail_clip(video_path, out_path, frames=None, fps=24.0):
    n = int(frames or globals().get("H3_CHAIN_CTX_FRAMES", 22))
    sec = max(0.2, (n + 4) / float(fps or 24.0))   # 余裕を持たせて切る（ノード側が末尾 N を使う）
    _cmd = ["ffmpeg", "-y", "-sseof", f"-{sec:.3f}", "-i", video_path,
            # 22 フレーム程度なので高品質側に振る（ここの劣化はそのまま次クリップのピン留めに乗る）
            "-c:v", "libx264", "-preset", "slow", "-crf", "12", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-ar", "44100", "-ac", "2", out_path]
    _r = subprocess.run(_cmd, capture_output=True, text=True)
    if _r.returncode != 0 or not os.path.exists(out_path):
        raise RuntimeError("末尾クリップの切り出しに失敗: " + (_r.stderr or "")[-300:])
    return out_path

# ---- ローダの file 選択 widget キー名を /object_info から取る（LoadVideo/LoadAudio の未知 widget に頑健）----
def _h3_loader_file_key(class_type, fallback):
    req = _h3_object_info().get(class_type, {}).get("input", {}).get("required", {})
    # ★ required の dict 順に依存しないよう既知キーを先に当てる（実機の LoadVideo は "file"）。
    #   これを入れないと「先に見つかった別の combo widget」を掴んで
    #   `LoadVideo.validate_inputs() missing 1 required positional argument: 'file'` になる。
    for k in ("file", "video", "audio", "image", "video_path"):
        if k in req:
            return k
    for k, spec in req.items():
        # 旧形式 spec[0]=選択肢 list / V3 spec[0]="COMBO" / STRING のいずれもファイル指定 widget
        if isinstance(spec, (list, tuple)) and spec and (isinstance(spec[0], (list, tuple))
                                                         or spec[0] in ("STRING", "COMBO")):
            return k
    return fallback

# ---- CreateVideo/SaveVideo 等の未セット required widget を /object_info の default で埋める安全網 ----
# （CreateVideo の 2nd widget = quality/crf 等の未知引数、SaveVideo の引数名ブレを吸収。link 入力は触らない）
def _h3_fill_missing_widgets(wf):
    info = _h3_object_info()
    if not info:
        return wf
    for nid, node in list(wf.items()):
        ct = node.get("class_type")
        req = info.get(ct, {}).get("input", {}).get("required", {})
        for key, spec in req.items():
            if key in node["inputs"]:
                continue
            if not isinstance(spec, list) or not spec:
                continue
            typ = spec[0]
            meta = spec[1] if len(spec) > 1 and isinstance(spec[1], dict) else {}
            # ★ "INT".isupper() は True。typ.isupper() だけで弾くと INT/FLOAT/STRING/BOOLEAN が
            #   1 つも埋まらず、安全網が combo にしか効かない（VHS_LoadVideo の required INT 群で
            #   "Required input is missing" になる）。スカラは埋め、link 型だけ skip する。
            if isinstance(typ, str) and typ.isupper() and typ not in ("INT", "FLOAT", "STRING", "BOOLEAN"):
                continue   # link 型（IMAGE/AUDIO/MODEL 等）= 明示配線するので触らない
            if isinstance(typ, list):
                node["inputs"][key] = meta.get("default", typ[0] if typ else None)
            elif "default" in meta:
                node["inputs"][key] = meta["default"]
    return wf

# ============================================================================
# WF_H3_R2V（reference-to-video-audio・FLAT graph・API 形式・手書き）
#   node 136 の参照スロット（ref_image_* 等）は _build_h3_r2v_wf が実行時に注入する
#   （このテンプレ単体は 136 に画像入力が無く未提出用。dry_run_h3 / build 経由でのみ使う）。
#   scheduler=simple 固定（非 simple 禁止）/ BasicGuider = cfg・negative なし。
# ============================================================================
WF_H3_R2V = {
    "127": {"class_type": "UNETLoader",   "inputs": {"unet_name": H3_UNET_R2V, "weight_dtype": "default"}},
    "128": {"class_type": "CLIPLoader",   "inputs": {"clip_name": _H3_TE_HERETIC, "type": "minimax", "device": "default"}},
    "119": {"class_type": "VAELoader",    "inputs": {"vae_name": H3_VAE_VIDEO}},
    "120": {"class_type": "VAELoader",    "inputs": {"vae_name": H3_VAE_AUDIO}},
    "136": {"class_type": "MiniMaxH3ReferenceToVideo",
            "inputs": {"clip": ["128", 0], "vae": ["119", 0], "audio_vae": ["120", 0],
                       "prompt": "", "width": 1344, "height": 768, "length": 124, "ref_image_size": "match"}},
    "123": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": H3_SAMPLER}},
    "124": {"class_type": "BasicScheduler", "inputs": {"model": ["127", 0], "scheduler": H3_SCHEDULER, "steps": H3_STEPS, "denoise": 1.0}},
    "126": {"class_type": "BasicGuider",    "inputs": {"model": ["127", 0], "conditioning": ["136", 0]}},
    "129": {"class_type": "RandomNoise",    "inputs": {"noise_seed": 42}},
    "125": {"class_type": "SamplerCustomAdvanced",
            "inputs": {"noise": ["129", 0], "guider": ["126", 0], "sampler": ["123", 0],
                       "sigmas": ["124", 0], "latent_image": ["136", 1]}},
    "122": {"class_type": "VAEDecode",      "inputs": {"samples": ["125", 0], "vae": ["119", 0]}},
    "121": {"class_type": "VAEDecodeAudio", "inputs": {"samples": ["125", 0], "vae": ["120", 0]}},
    "130": {"class_type": "CreateVideo",    "inputs": {"images": ["122", 0], "audio": ["121", 0], "fps": 24}},
    "92":  {"class_type": "SaveVideo",      "inputs": {"video": ["130", 0], "filename_prefix": "h3/out", "format": "auto", "codec": "auto"}},
}

# WF_H3_I2V（fl2va・first_frame → 音声付き動画）。core node は video vae のみ、audio vae は VAEDecodeAudio だけ。
WF_H3_I2V = {
    "127": {"class_type": "UNETLoader",   "inputs": {"unet_name": H3_UNET_FL2VA, "weight_dtype": "default"}},
    "128": {"class_type": "CLIPLoader",   "inputs": {"clip_name": _H3_TE_HERETIC, "type": "minimax", "device": "default"}},
    "119": {"class_type": "VAELoader",    "inputs": {"vae_name": H3_VAE_VIDEO}},
    "120": {"class_type": "VAELoader",    "inputs": {"vae_name": H3_VAE_AUDIO}},
    "137": {"class_type": "LoadImage",    "inputs": {"image": "first.png", "upload": "image"}},
    "136": {"class_type": "MiniMaxH3ImageToVideo",
            "inputs": {"clip": ["128", 0], "vae": ["119", 0], "first_frame": ["137", 0],
                       "prompt": "", "width": 1344, "height": 768, "length": 124}},
    "123": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": H3_SAMPLER}},
    "124": {"class_type": "BasicScheduler", "inputs": {"model": ["127", 0], "scheduler": H3_SCHEDULER, "steps": H3_STEPS, "denoise": 1.0}},
    "126": {"class_type": "BasicGuider",    "inputs": {"model": ["127", 0], "conditioning": ["136", 0]}},
    "129": {"class_type": "RandomNoise",    "inputs": {"noise_seed": 42}},
    "125": {"class_type": "SamplerCustomAdvanced",
            "inputs": {"noise": ["129", 0], "guider": ["126", 0], "sampler": ["123", 0],
                       "sigmas": ["124", 0], "latent_image": ["136", 1]}},
    "122": {"class_type": "VAEDecode",      "inputs": {"samples": ["125", 0], "vae": ["119", 0]}},
    "121": {"class_type": "VAEDecodeAudio", "inputs": {"samples": ["125", 0], "vae": ["120", 0]}},
    "130": {"class_type": "CreateVideo",    "inputs": {"images": ["122", 0], "audio": ["121", 0], "fps": 24}},
    "92":  {"class_type": "SaveVideo",      "inputs": {"video": ["130", 0], "filename_prefix": "h3/out", "format": "auto", "codec": "auto"}},
}

# WF_H3_T2V（fl2va・frame なし・テキストのみ）。
WF_H3_T2V = {
    "127": {"class_type": "UNETLoader",   "inputs": {"unet_name": H3_UNET_FL2VA, "weight_dtype": "default"}},
    "128": {"class_type": "CLIPLoader",   "inputs": {"clip_name": _H3_TE_HERETIC, "type": "minimax", "device": "default"}},
    "119": {"class_type": "VAELoader",    "inputs": {"vae_name": H3_VAE_VIDEO}},
    "120": {"class_type": "VAELoader",    "inputs": {"vae_name": H3_VAE_AUDIO}},
    "136": {"class_type": "MiniMaxH3ImageToVideo",
            "inputs": {"clip": ["128", 0], "vae": ["119", 0],
                       "prompt": "", "width": 1344, "height": 768, "length": 124}},
    "123": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": H3_SAMPLER}},
    "124": {"class_type": "BasicScheduler", "inputs": {"model": ["127", 0], "scheduler": H3_SCHEDULER, "steps": H3_STEPS, "denoise": 1.0}},
    "126": {"class_type": "BasicGuider",    "inputs": {"model": ["127", 0], "conditioning": ["136", 0]}},
    "129": {"class_type": "RandomNoise",    "inputs": {"noise_seed": 42}},
    "125": {"class_type": "SamplerCustomAdvanced",
            "inputs": {"noise": ["129", 0], "guider": ["126", 0], "sampler": ["123", 0],
                       "sigmas": ["124", 0], "latent_image": ["136", 1]}},
    "122": {"class_type": "VAEDecode",      "inputs": {"samples": ["125", 0], "vae": ["119", 0]}},
    "121": {"class_type": "VAEDecodeAudio", "inputs": {"samples": ["125", 0], "vae": ["120", 0]}},
    "130": {"class_type": "CreateVideo",    "inputs": {"images": ["122", 0], "audio": ["121", 0], "fps": 24}},
    "92":  {"class_type": "SaveVideo",      "inputs": {"video": ["130", 0], "filename_prefix": "h3/out", "format": "auto", "codec": "auto"}},
}

# ---- 参照スロットのキー名を /object_info で確認（唯一の真の未知。実キーが取れなければテンプレ名にフォールバック）----
def _h3_ref_slot_names():
    # 実機確認（2026-08-05）: 参照入力は ComfyUI の autogrow 動的入力。/object_info では
    # グループ名（ref_images/ref_videos/ref_video_audios/ref_audios）1 個として出て、
    # spec[1] に {"prefix": "ref_image_", "min": 0, "max": 9} を持つ。API 送信時の実キーは
    # prefix 展開の ref_image_0..8 / ref_audio_0..2 等。→ prefix/max を読んで実キーを生成する。
    tmpl = {
        "ref_images":       [f"ref_image_{i}" for i in range(9)],
        "ref_videos":       [f"ref_video_{i}" for i in range(3)],
        "ref_video_audios": [f"ref_video_audio_{i}" for i in range(3)],
        "ref_audios":       [f"ref_audio_{i}" for i in range(3)],
    }
    try:
        info = _h3_object_info().get("MiniMaxH3ReferenceToVideo", {}).get("input", {})
        allin = {**info.get("required", {}), **info.get("optional", {})}
        if not allin:
            raise RuntimeError("no input schema")
        _pfx = {"ref_images": "ref_image_", "ref_videos": "ref_video_",
                "ref_video_audios": "ref_video_audio_", "ref_audios": "ref_audio_"}
        out = {}
        for cat in ("ref_images", "ref_videos", "ref_video_audios", "ref_audios"):
            # ★ 最優先: /object_info に実在するフラット展開名をそのまま拾う。
            #   TemplatePrefix は ref_image_0..8 を個別の optional 入力として登録するので、
            #   本来これが必ず取れる（取れない＝スキーマが想定と違う＝要確認のサイン）。
            #   ref_video_audio_N が ref_video_N に前方一致で混ざるので完全一致で弾く。
            names = sorted([k for k in allin if re.fullmatch(re.escape(_pfx[cat]) + r"\d+", k)],
                           key=lambda s: int(s.rsplit("_", 1)[1]))
            if not names:
                spec = allin.get(cat)
                # 旧版: グループ名 1 個 + spec[1] の prefix/max から組む
                if isinstance(spec, (list, tuple)) and len(spec) > 1 and isinstance(spec[1], dict):
                    meta = spec[1]
                    # ★ v0.34.0 は spec[1]["template"]["prefix"] とネストしている。
                    #   spec[1]["prefix"] だけ見ると prefix が取れず names が空になり、
                    #   ref_videos / ref_audios が丸ごと落ちる（motion 動画と
                    #   voice 音声の参照が黙って無視される。2026-09-01 実機）。
                    _tpl = meta.get("template")
                    if not isinstance(_tpl, dict):
                        _tpl = meta
                    prefix = _tpl.get("prefix") or meta.get("prefix")
                    mx = _tpl.get("max")
                    if not isinstance(mx, int):
                        mx = meta.get("max")
                    if prefix and isinstance(mx, int):
                        names = [f"{prefix}{i}" for i in range(mx)]
            out[cat] = names or []
        if not out.get("ref_images"):
            out["ref_images"] = tmpl["ref_images"]   # core 経路は画像必須 → 取れなければテンプレ名で試す
        return out
    except Exception as e:
        print("[h3] ref-slot probe failed, using template names:", str(e)[:120])
        return tmpl

# 動画参照のローダ検出（core LoadVideo+GetVideoComponents / VHS_LoadVideo / いずれも無ければ None=skip）
def _h3_video_loader():
    t = _h3_node_types()
    if "LoadVideo" in t and "GetVideoComponents" in t:
        return ("LoadVideo", "GetVideoComponents")
    if "VHS_LoadVideo" in t:
        return ("VHS_LoadVideo", None)
    return None

# ---- アップロード（/upload/image は任意バイトを input/ に置いて name を返す。画像/音声/動画とも共用可）----
def _h3_upload(path):
    with open(path, "rb") as f:
        files = {"image": (os.path.basename(path), f, "application/octet-stream")}
        r = requests.post(f"{COMFY_URL}/upload/image", files=files, data={"overwrite": "true"}, timeout=180)
    r.raise_for_status()
    return r.json().get("name") or os.path.basename(path)

# ---- カメラ節 + r2v プロンプト組み立て（proven: fixed カメラで顔の同一性を保つ）----
# camera=="fixed"（既定）: <Picture N> タグ前置 + 固定カメラ節を後置。dynamic は節を付けない。
# 動的カメラは顔がドリフト/変化するため、H3_FIXED_CAMERA_DEFAULT=True を既定ゲートにする。
def _h3_camera_clause(camera=None):
    cam = camera if camera in ("fixed", "dynamic") else ("fixed" if globals().get("H3_FIXED_CAMERA_DEFAULT", True) else "dynamic")
    return _H3_FIXED_CAMERA_CLAUSE if cam == "fixed" else ""

# ---- 公式 skill 準拠の構造化プロンプト（H3 が学習した形式）------------------------------------
# 出典: MiniMax-AI/MiniMax-H3 の skills/h3-prompt-writing。
#   Ref2VA（参照あり）= subject_definitions / summary / retention_analysis /
#                        detailed_description / overall_soundscape / non_diegetic_music の 6 節（順序固定）
#   Base（T2VA/I2VA/FL2VA、参照なし）= integrated_multimodal_description / overall_soundscape / non_diegetic_music の 3 節
# retention_analysis のマーカー: 映像 = fully_preserved / partially_preserved / attribute_transfer / weak_reference
#                                 音声 = fully_copy / partially_copy / reference / weak_reference
_H3_STRUCT_KEYS = ("subject_definitions", "summary", "retention_analysis",
                   "detailed_description", "overall_soundscape", "non_diegetic_music",
                   "integrated_multimodal_description")

def _h3_prompt_is_structured(text):
    # ユーザーが自分で構造化して書いた場合は素通しする（明示指定を尊重する既存原則）
    low = (text or "").lower()
    return sum(1 for k in _H3_STRUCT_KEYS if k in low) >= 2

# 台詞を出したい意図の検出。ヒットしたら no-speech 節を付けない（＝ユーザー指定を尊重）。
# 迷ったら「付けない」側に倒れるより「付ける」側が既定なので、確度の高い語だけを見る。
# 注意: このセルの元テキストは非 raw 文字列なので、正規表現の \b は二重にエスケープして書く
# （でないと Python がバックスペース文字に変換してしまう。\d は影響を受けない）。
_H3_DIALOGUE_RE = re.compile(
    r"</?d>|\bsays?\b|\bsaid\b|\bspeaks?\b|\bspeaking\b|\bsings?\b|\bsinging\b"
    r"|\bwhispers?\b|\bshouts?\b|\bvoice ?-?over\b|\bdialogue\b|\bnarrat|\btalks?\b"
    r"|\btalking\b|「|」|台詞|セリフ|喋|しゃべ|話す|話し|言う|歌う|歌い|囁", re.I)

_H3_NO_SPEECH_CLAUSE = ("Everyone stays silent for the entire clip; lips remain closed apart from natural breathing.")

def _h3_wants_speech(text):
    return bool(_H3_DIALOGUE_RE.search(text or ""))

# ---- 行為プリセット（act / intensity）----------------------------------------------------------
# 判定順は「上ほど具体的」（統合動画 _gen_video_unified.py の _detect_act と同じ順序を保つ。
# 例: "cum" は "sex" より先に見ないと絶頂シーンが汎用挿入に落ちる）。
# ★ 未検出は None を返す。統合動画にある「未検出を sex に倒す既定」は **持ち込まない**:
#   H3 は入力画像次第で非アダルトもありうるので、無指定を勝手に性行為へ寄せてはいけない。
# 注: 部分一致（in）で判定する＝このセルは非 raw 文字列なので正規表現の単語境界を書かずに済む。
def _detect_act(text):
    if not text:
        return None
    _t = text.lower()
    if any(k in _t for k in ("orgasm", "cumming", "cum", "creampie", "climax", "絶頂", "中出し")): return "climax"
    if any(k in _t for k in ("doggy", "from behind", "from the back", "背後", "バック")): return "back"
    if any(k in _t for k in ("cowgirl", "riding", "on top", "騎乗")): return "cowgirl"
    if any(k in _t for k in ("blowjob", "fellatio", "oral", "sucking", "deepthroat", "フェラ")): return "oral"
    if any(k in _t for k in ("cunnilingus", "licking her", "クンニ")): return "cunnilingus"
    if any(k in _t for k in ("penetration", "thrust", "fucking", "intercourse", "sex", "挿入", "セックス")): return "sex"
    if any(k in _t for k in ("kiss", "foreplay", "caress", "前戯", "キス")): return "foreplay"
    return None

def _h3_resolve_act(act=None, hint=""):
    """明示 act を最優先。未指定のときだけ hint（ユーザー文）から推定する。
    未知の act / 未検出は None（＝プロンプトに一切足さない＝現行と完全一致）。"""
    _p = globals().get("H3_ACT_PRESETS", {}) or {}
    if act:
        if act in _p:
            return act
        print(f"[h3] 未知の act={act!r} を無視（有効: {', '.join(sorted(_p))}）")
        return None
    _d = _detect_act(hint)
    return _d if _d in _p else None

def _h3_act_clause(act_key=None, intensity=None):
    """プロンプト本文の先頭に前置する英語節（行為の動作 + 強度）。両方無ければ空文字。"""
    _p = globals().get("H3_ACT_PRESETS", {}) or {}
    _i = globals().get("H3_INTENSITY", {}) or {}
    parts = []
    if act_key in _p:
        parts.append((_p[act_key].get("body_en") or "").strip())
    if intensity:
        if intensity in _i:
            parts.append((_i[intensity] or "").strip())   # "normal" は空文字＝何も足さない
        else:
            print(f"[h3] 未知の intensity={intensity!r} を無視（有効: {', '.join(sorted(_i))}）")
    return " ".join([p for p in parts if p])

def _h3_act_sound(act_key=None):
    """overall_soundscape 節に差し替える文（無ければ None＝既定文のまま＝現行と完全一致）。"""
    _p = globals().get("H3_ACT_PRESETS", {}) or {}
    return ((_p.get(act_key) or {}).get("sound_en") or "").strip() or None

# ---- プロンプトの英語化（★「プロンプトを台詞で喋る」の真因対策）--------------------------------
# 公式 SKILL.md: 説明文は英語で書き、**原語のまま置いてよいのは台詞・歌詞・画面内の文字だけ**。
# 日本語のまま description に入れると H3 は「原語で置かれた＝台詞」と読んで音声化する。
# 英語の no-speech 節ではこの合図を打ち消せない（2026-08-09 実機で確認）。
_H3_EN_MODEL = "claude-haiku-4-5-20251001"

def _h3_ascii_ratio(s):
    s = s or ""
    return (sum(1 for c in s if ord(c) < 128) / len(s)) if s else 1.0

_H3_EN_SYSTEM = ("Translate the user's video-generation prompt into natural English. "
                 "Describe only what is seen and heard: subject, action, camera, lighting, setting. "
                 "Add no quotation marks, no on-screen text and no invented dialogue. "
                 "If the input contains spoken lines (Japanese brackets or an explicit dialogue "
                 "marker), keep those lines verbatim in their original language and render each as: "
                 "(S1) says: <d>[Japanese] ...</d> — translate everything else. "
                 "Output the prompt only, with no preamble.")

# 訳文が使えるかの検証（Claude / Grok 共通）。台詞を保持した場合は非 ASCII が残るので閾値を緩める。
# ★ 拒否文は「整った英文」なので長さ・ASCII 率の検査を素通りする（2026-08-10 実機で確認。
#   Claude のソフト拒否は stop_reason=end_turn なので API シグナルでも捕まらない）。
#   拒否文がそのまま description に入ると H3 が一人称の文章として読み上げ、
#   リップシンク付きの「喋る動画」になる。**形だけでなく中身を見る**こと。
#   ※ 正規表現の単語境界（バックスラッシュ + b）は使わない。このセルは非 raw 文字列なので化ける。
_H3_REFUSAL_MARKERS = (
    "i can't", "i cant", "i cannot", "i won't", "i wont",
    "i'm not able", "im not able", "i am not able",
    "i'm unable", "im unable", "i am unable",
    "unable to create", "unable to generate", "unable to assist", "unable to help",
    "not able to create", "not able to generate", "not able to translate",
    "not able to assist", "not able to help", "not able to provide",
    "can't create that", "cannot create that", "can't help with", "cannot help with",
    "i apologize", "i apologise", "i must decline", "as an ai",
    "against my guidelines", "against my programming",
    "content policy", "content policies", "usage policy", "usage policies",
    "i'm sorry", "im sorry", "i'm afraid",
)

def _h3_looks_refusal(t):
    _low = (t or "").lower()
    return any(_m in _low for _m in _H3_REFUSAL_MARKERS)

def _h3_en_ok(t):
    if not t or len(t) >= 3000:
        return False
    if _h3_looks_refusal(t):
        return False                      # ★ 拒否文を「英訳結果」として採用しない
    return _h3_ascii_ratio(t) >= (0.5 if "<d>" in t else 0.9)

# ★ explicit なプロンプトは Claude が拒否しうる。拒否 → 原文フォールバック → 日本語が
#   description に残り「プロンプトを読み上げる」事故が再発するので、Grok(xAI) に自動リトライする。
#   XAI_API_KEY 不在なら静かに skip（両方失敗したときだけ呼び出し側が警告する）。
def _h3_to_english_via_grok(prompt):
    _xk = _secret("XAI_API_KEY")
    if not _xk:
        return ""
    try:
        from openai import OpenAI
        _gc = OpenAI(api_key=_xk, base_url="https://api.x.ai/v1")
        _rsp = _gc.chat.completions.create(
            model=_secret("GROK_MODEL", "grok-4.3"), max_tokens=800,
            messages=[{"role": "system", "content": _H3_EN_SYSTEM},
                      {"role": "user", "content": prompt}])
        return (_rsp.choices[0].message.content or "").strip()
    except Exception as _e:
        print(f"[h3] ⚠️ Grok 英訳に失敗: {str(_e)[:150]}")
        return ""

def _h3_to_english(prompt, judge=None):
    """judge = 「英語かどうか」の判定に使う文字列（既定は prompt 自身＝従来と完全に同じ挙動）。
    行為プリセット（英語）を前置した後に呼ぶときは judge に**ユーザー文だけ**を渡す。
    でないと ASCII 率が英語プリセットで希釈され、日本語が未翻訳のまま description に残る。"""
    if not prompt or not int(globals().get("H3_AUTO_EN", 1)):
        return prompt
    if _h3_ascii_ratio(prompt if judge is None else judge) >= 0.9:
        return prompt                      # 既に英語
    # ★ 台詞 <d>[Japanese] …</d> は原語のまま置く決まり（公式 Output Rules）。翻訳器に渡すと
    #   英訳されたり書き換えられたりするので、プレースホルダに退避して後で戻す。
    _spans = re.findall(r"<d>.*?</d>", prompt, flags=re.S)
    if _spans:
        _pt = prompt
        for _i, _sp in enumerate(_spans):
            _pt = _pt.replace(_sp, f"[[H3D{_i}]]", 1)
        _out = _h3_to_english(_pt, judge=judge)
        for _i, _sp in enumerate(_spans):
            _out = _out.replace(f"[[H3D{_i}]]", _sp)
        return _out
    _key = _secret("ANTHROPIC_API_KEY")
    _t = ""
    if _key:
        try:
            import anthropic
            _msg = anthropic.Anthropic(api_key=_key).messages.create(
                model=_H3_EN_MODEL, max_tokens=800,
                system=_H3_EN_SYSTEM,
                messages=[{"role": "user", "content": prompt}])
            if str(getattr(_msg, "stop_reason", "") or "") == "refusal":
                print("[h3] Claude が英訳を拒否 → Grok にリトライします")
            else:
                _t = "".join(getattr(_b, "text", "") for _b in _msg.content).strip()
                if not _h3_en_ok(_t):
                    print("[h3] Claude が拒否 or 不正な英訳 → Grok にリトライ: " + _t[:90])
                    _t = ""
        except Exception as _e:
            print(f"[h3] Claude 英訳に失敗 → Grok にリトライします: {str(_e)[:150]}")
    if not _h3_en_ok(_t):
        _t = _h3_to_english_via_grok(prompt)
        if _t and not _h3_en_ok(_t):
            _t = ""
    if _h3_en_ok(_t):
        print(f"[h3] prompt 英語化: {_t[:140]}")
        return _t
    # ★ 無言で原文に落ちると原因が分からないので必ず明示する
    print("[h3] ⚠️ 英訳できませんでした（Claude/Grok とも不可。原文のまま使用）。"
          "H3 は原語テキストを台詞とみなして読み上げます。"
          "ANTHROPIC_API_KEY / XAI_API_KEY を設定するか、プロンプトを英語で書いてください。")
    return prompt

def _h3_structured_prompt(user, tags, clause, sound=None):
    pics = [t for t in tags if t.startswith("<Picture")]
    vids = [t for t in tags if t.startswith("<Video")]
    auds = [t for t in tags if t.startswith("<Audio")]
    body = (user or "").strip() or "The subject stays in frame and performs the described action naturally."
    if clause:
        body = body + " " + clause
    # 台詞の抑止は description 側に書く（公式 4.4）。voice 参照があるとき／ユーザーが台詞を
    # 書いたときは付けない。喘ぎ・呼吸は「非言語の人間音」なので soundscape 側に残り消えない。
    if int(globals().get("H3_NO_SPEECH", 1)) and not auds and not _h3_wants_speech(user):
        body = body + " " + _H3_NO_SPEECH_CLAUSE
    # 公式 4.6: soundscape は ambient / 動作音 / 非言語の人間音のみ。台詞への言及は書かない。
    # sound（行為プリセットの sound_en）が渡されたときだけ差し替える。None＝既定文＝現行と完全一致。
    if not sound:
        sound = ("Natural on-location ambience plus the subject's own non-verbal sounds: "
                 "breathing, panting, movement, cloth rustle and skin contact.")
    music = "N/A"   # 公式 4.7: 非ダイエジェティック音楽が無いときは N/A

    if not tags:
        # Base モード（参照なし）= 3 節
        return chr(10).join(["integrated_multimodal_description:", body, "",
                             "overall_soundscape:", sound, "",
                             "non_diegetic_music:", music])

    defs, ret = [], []
    for i, t in enumerate(pics):
        if i == 0:
            defs.append(f"{t}: the main subject and scene anchor. Keep this person's face, body and outfit identical.")
            ret.append(f"{t} (appears in every shot): fully_preserved - identity, facial features and body must not change.")
        else:
            defs.append(f"{t}: supplementary close-up reference, used only for the body part or detail it shows.")
            ret.append(f"{t} (appears where that detail is visible): attribute_transfer - "
                       f"transfer only the depicted detail onto {pics[0]}.")
    for t in vids:
        defs.append(f"{t}: motion reference. Follow its timing, rhythm and body movement.")
        ret.append(f"{t} (drives the motion for the whole clip): attribute_transfer - copy the movement, not the appearance.")
    for t in auds:
        defs.append(f"{t}: voice reference. Reproduce this timbre and speaking style.")
        ret.append(f"{t} (whenever the subject vocalises): fully_copy - reproduce the voice as-is.")

    lines = ["subject_definitions:"]
    lines += [f"- {d}" for d in defs]
    lines += ["", "summary:", "A single continuous shot. " + body]
    lines += ["", "retention_analysis:"]
    lines += [f"- {r}" for r in ret]
    lines += ["", "detailed_description:", (" ".join(pics) + " " if pics else "") + body]
    lines += ["", "overall_soundscape:", sound]
    lines += ["", "non_diegetic_music:", music]
    return chr(10).join(lines)

def _build_r2v_prompt(prompt, tags, camera=None, act=None, intensity=None, lane=None):
    # H3_PROMPT_STRUCTURED=1（既定）: 公式 skill の構造に展開。0 で従来の平文連結に戻せる。
    # explicit/性器の文言はユーザーが prompt に書く（ここでは強制注入しない）。
    # act/intensity（行為プリセット）は本文の**先頭**に前置し、soundscape も行為に合わせて差し替える。
    # act=None かつ intensity=None なら 1 文字も足さない（＝現行と完全一致）。
    # lane: 適用中の LoRA の trigger を本文の最前に置くためのレーン指定（"fl2va" / "r2v"）。
    #       H3_NSFW_LORA_APPLY=False（既定）なら lane を渡しても 1 文字も足さない。
    clause = _h3_camera_clause(camera)
    user = prompt or ""
    _structured = int(globals().get("H3_PROMPT_STRUCTURED", 1))
    if _structured and _h3_prompt_is_structured(user):
        return user.strip()          # ユーザーの構造化プロンプトには一切手を加えない（act も足さない）
    _ak = _h3_resolve_act(act, user)
    _pre = _h3_act_clause(_ak, intensity)
    _judge = user                    # ★ 英訳の要否は「ユーザー文だけ」で判定（英語プリセットで希釈しない）
    if _pre:
        user = (_pre + " " + user).strip()
    # ★ trigger は「本文の最前」に置く（作者が Lead with it と明記）。act 節よりさらに前。
    #   _judge は上で確保済みなので、この前置は英訳判定を汚さない（ASCII 率の希釈を防ぐ）。
    _trg = _h3_lora_triggers(lane)
    if _trg:
        _add = [_t for _t in [_x.strip() for _x in _trg.split(",")]
                if _t and _t.lower() not in user.lower()]
        if _add:
            user = (", ".join(_add) + ". " + user).strip()
    if _structured:
        # ★ 非英語は英語化してから構造化（原語のままだと台詞として喋る）
        user = _h3_to_english(user, judge=_judge)
        return _h3_structured_prompt(user, tags, clause, sound=_h3_act_sound(_ak))
    base = ((" ".join(tags) + " " + user).strip()) if tags else user
    return (base + " " + clause).strip() if clause else base

# ============================================================================
# _build_h3_r2v_wf: 参照画像(必須) + motion 動画(任意・gated) + voice 音声(任意・gated) を node 136 に配線。
#   advanced ref（motion/voice）は /object_info でスロット/ローダ実在を確認し、無ければ SKIP+warn（graceful）。
#   → core（画像 + プロンプト + ネイティブ音声）経路は常に成立する。
# ============================================================================
def _h3_ref_key(group, name):
    """Autogrow 参照入力の API キー。dotted なら "ref_videos.ref_video_0"、それ以外はフラット名。"""
    return f"{group}.{name}" if str(globals().get("H3_REF_FORMAT", "dotted")) == "dotted" else name


def _build_h3_r2v_wf(face_images, motion_video=None, voice_audio=None,
                     prompt="", seconds=5, seed=-1, res=H3_DEFAULT_RES, camera=None,
                     steps=None, loras=None, act=None, intensity=None, shift_video=None, shift_audio=None):
    wf = copy.deepcopy(WF_H3_R2V)
    w, h = H3_RESOLUTIONS.get(res, H3_RESOLUTIONS[H3_DEFAULT_RES])
    if seed is None or seed < 0:
        seed = random.randint(1, 2**31 - 1)
    slots = _h3_ref_slot_names()
    wf["128"]["inputs"]["clip_name"] = _h3_pick_te()
    tags = []
    nid = 200   # 注入ローダ用のベース id（core 固定 id と衝突しない）

    # --- 参照画像（接続順に <Picture N> をプロンプトへ付与）---
    # ★★ API 形式は「node.inputs 直下にフラットな展開名」が正（2026-08-08 に ComfyUI ソースで確定）。
    #    io.Autogrow.TemplatePrefix が ref_image_0..8 を **個別の optional 入力として INPUT_TYPES に登録**し、
    #    実行時に execution 側の build_nested_inputs() が dynamic_paths を見て
    #    execute(ref_images={...}) の dict に組み立て直す。
    #    → グループ名 "ref_images" を直接置くのは誤り。INPUT_TYPES に無いキーなので検証で捨てられ、
    #      **エラーも出ないまま ref_images=None で生成される**（＝参照画像が完全に無視され、
    #      プロンプトだけ効いた動画が出る。2026-08-07/08 の実機症状の真因）。
    img_slots = slots.get("ref_images", [])
    img_key = "image"
    _fmt = str(globals().get("H3_REF_FORMAT", "flat"))
    _links = []
    used = 0
    for i, name in enumerate(face_images or []):
        if used >= len(img_slots):
            print(f"[h3] ref_image スロット上限 {len(img_slots)}、超過画像 {i} を skip")
            break
        li = str(nid); nid += 1
        wf[li] = {"class_type": "LoadImage", "inputs": {img_key: name, "upload": "image"}}
        _links.append((img_slots[used], [li, 0]))
        tags.append(f"<Picture {used + 1}>")
        used += 1
    if _links:
        if _fmt == "group_dict":
            wf["136"]["inputs"]["ref_images"] = {k: v for k, v in _links}
        elif _fmt == "group_list":
            wf["136"]["inputs"]["ref_images"] = [v for _, v in _links]
        elif _fmt == "group_link":
            wf["136"]["inputs"]["ref_images"] = _links[0][1]
        elif _fmt == "dotted":
            for k, v in _links:
                wf["136"]["inputs"]["ref_images." + k] = v
        else:   # "flat"
            for k, v in _links:
                wf["136"]["inputs"][k] = v

    # --- motion 動画（advanced・gated: スロット + ローダの実在確認）---
    if motion_video:
        vslots = slots.get("ref_videos", [])
        vloader = _h3_video_loader()
        if vslots and vloader:
            lt, ext = vloader
            vkey = _h3_loader_file_key(lt, "video")
            vl = str(nid); nid += 1
            wf[vl] = {"class_type": lt, "inputs": {vkey: motion_video}}
            src = [vl, 0]
            if ext:   # LoadVideo -> GetVideoComponents で IMAGE-sequence を取り出す
                gv = str(nid); nid += 1
                wf[gv] = {"class_type": ext, "inputs": {"video": [vl, 0]}}
                src = [gv, 0]
            wf["136"]["inputs"][_h3_ref_key("ref_videos", vslots[0])] = src
            tags.append("<Video 1>")
        else:
            print("[h3] motion 動画参照は未対応（スロット/ローダ不在）→ skip（graceful）")

    # --- voice 音声（advanced・gated: スロット + LoadAudio 実在確認）---
    if voice_audio:
        aslots = slots.get("ref_audios", [])
        if aslots and "LoadAudio" in _h3_node_types():
            akey = _h3_loader_file_key("LoadAudio", "audio")
            al = str(nid); nid += 1
            wf[al] = {"class_type": "LoadAudio", "inputs": {akey: voice_audio}}
            wf["136"]["inputs"][_h3_ref_key("ref_audios", aslots[0])] = [al, 0]
            tags.append("<Audio 1>")
        else:
            print("[h3] voice 音声参照は未対応（スロット/LoadAudio 不在）→ skip（graceful）")

    full_prompt = _build_r2v_prompt(prompt, tags, camera, act=act, intensity=intensity, lane="r2v")
    wf["136"]["inputs"].update(prompt=full_prompt, width=w, height=h, length=_h3_length(seconds))
    wf["129"]["inputs"]["noise_seed"] = seed
    wf["124"]["inputs"]["steps"] = _h3_effective_steps(steps)
    _h3_apply_loras(wf, loras)
    _h3_apply_turbo(wf, "r2v")
    _h3_apply_cache(wf)
    _h3_apply_sigma_shift(wf, shift_video, shift_audio)   # None なら globals / 0 で no-op
    return wf, seed

def _build_h3_i2v_wf(first_frame_name, prompt="", seconds=5, seed=-1, res=H3_DEFAULT_RES, camera=None,
                     steps=None, loras=None, chain=None, act=None, intensity=None, shift_video=None, shift_audio=None):
    wf = copy.deepcopy(WF_H3_I2V)
    w, h = H3_RESOLUTIONS.get(res, H3_RESOLUTIONS[H3_DEFAULT_RES])
    if seed is None or seed < 0:
        seed = random.randint(1, 2**31 - 1)
    wf["128"]["inputs"]["clip_name"] = _h3_pick_te()
    wf["137"]["inputs"]["image"] = first_frame_name
    wf["136"]["inputs"].update(prompt=_build_r2v_prompt(prompt, [], camera, act=act, intensity=intensity, lane="fl2va"),
                               width=w, height=h, length=_h3_length(seconds))
    wf["129"]["inputs"]["noise_seed"] = seed
    wf["124"]["inputs"]["steps"] = _h3_effective_steps(steps)
    _h3_apply_loras(wf, loras)
    _h3_apply_turbo(wf, "fl2va")
    if not chain:            # ステップスキップ最適化はピン留め行を扱えず連結を壊す（作者明記）
        _h3_apply_cache(wf)
    elif str(globals().get("H3_CACHE", "off")).lower() not in ("", "off", "none"):
        print("[h3] 連結中はブロックキャッシュを無効化します（併用不可）")
    _h3_apply_sigma_shift(wf, shift_video, shift_audio)    # None なら globals / 0 で no-op
    _h3_apply_chain(wf, chain)   # chain=None なら WF は現行と完全一致
    return wf, seed

def _build_h3_t2v_wf(prompt="", seconds=5, seed=-1, res=H3_DEFAULT_RES, camera=None,
                     steps=None, loras=None, chain=None, act=None, intensity=None, shift_video=None, shift_audio=None):
    # 注: chain は将来の t2v 連結用の受け口。現状 generate_h3_t2v は渡さない（長尺は i2v 経路）。
    wf = copy.deepcopy(WF_H3_T2V)
    w, h = H3_RESOLUTIONS.get(res, H3_RESOLUTIONS[H3_DEFAULT_RES])
    if seed is None or seed < 0:
        seed = random.randint(1, 2**31 - 1)
    wf["128"]["inputs"]["clip_name"] = _h3_pick_te()
    wf["136"]["inputs"].update(prompt=_build_r2v_prompt(prompt, [], camera, act=act, intensity=intensity, lane="fl2va"),
                               width=w, height=h, length=_h3_length(seconds))
    wf["129"]["inputs"]["noise_seed"] = seed
    wf["124"]["inputs"]["steps"] = _h3_effective_steps(steps)
    _h3_apply_loras(wf, loras)
    _h3_apply_turbo(wf, "fl2va")
    if not chain:
        _h3_apply_cache(wf)
    _h3_apply_sigma_shift(wf, shift_video, shift_audio)    # None なら globals / 0 で no-op
    _h3_apply_chain(wf, chain)
    return wf, seed

# ---- 提出 / 完了待ち（_gen_video_unified の Wan レーン idiom を clean lift）----
def _submit_h3(wf_dict):
    payload = {"prompt": wf_dict, "client_id": "synbai_minimax_h3"}
    resp = requests.post(f"{COMFY_URL}/prompt", json=payload, timeout=180)
    resp.raise_for_status()
    data = resp.json()
    if "error" in data:
        raise RuntimeError(f"ComfyUI エラー: {data['error']}")
    if data.get("node_errors"):
        raise RuntimeError(f"ノードエラー: {data['node_errors']}")
    return data["prompt_id"]

def _h3_format_exec_error(messages):
    """ComfyUI の status.messages から execution_error の要点だけを 1 行に（アプリに出せる長さ）。
    例: SamplerCustomAdvanced(#125): OSError: [Errno 22] Invalid argument"""
    try:
        for _m in messages or []:
            if isinstance(_m, (list, tuple)) and len(_m) >= 2 and _m[0] == "execution_error" and isinstance(_m[1], dict):
                _d = _m[1]
                _msg = str(_d.get("exception_message", "")).strip().splitlines()
                _msg = _msg[-1] if _msg else ""
                return (f"{_d.get('node_type', '?')}(#{_d.get('node_id', '?')}): "
                        f"{_d.get('exception_type', 'Error')}: {_msg}")[:400]
    except Exception:
        pass
    return str(messages)[:400]


class H3Cancelled(RuntimeError):
    """ユーザー中断（threading.Event）で生成を止めたときに投げる。"""


def _h3_interrupt():
    try:
        requests.post(f"{COMFY_URL}/interrupt", timeout=10)
    except Exception as _e:
        print("[h3] /interrupt 失敗:", str(_e)[:120])


def _wait_h3(prompt_id, timeout=1800, cancel=None, on_progress=None):
    """cancel: threading.Event。立ったら /interrupt を打って H3Cancelled。
    on_progress: 経過秒を受ける callable（サーバーが ETA 表示に使う）。"""
    start = time.time()
    _last_cb = 0.0
    while time.time() - start < timeout:
        if cancel is not None and cancel.is_set():
            _h3_interrupt()
            raise H3Cancelled(f"中断: {prompt_id}")
        if on_progress is not None and time.time() - _last_cb >= 5:
            _last_cb = time.time()
            try:
                on_progress(time.time() - start)
            except Exception:
                pass
        try:
            resp = requests.get(f"{COMFY_URL}/history/{prompt_id}", timeout=10)
            if resp.status_code == 200:
                data = resp.json()
                if prompt_id in data:
                    entry = data[prompt_id]; status = entry.get("status", {})
                    if status.get("completed"):
                        for _nid, nout in entry.get("outputs", {}).items():
                            for key in ("videos", "gifs", "images"):
                                if key in nout and nout[key]:
                                    v = nout[key][0]
                                    if v.get("fullpath"):
                                        return v["fullpath"]
                                    sub = v.get("subfolder", ""); fn = v["filename"]
                                    return f"{OUTPUT_BASE}/{sub}/{fn}" if sub else f"{OUTPUT_BASE}/{fn}"
                        raise RuntimeError(f"動画出力が見つかりません: {entry.get('outputs', {})}")
                    elif status.get("status_str") == "error":
                        raise RuntimeError("生成エラー: " + _h3_format_exec_error(status.get("messages", [])))
        except (requests.RequestException, KeyError):
            pass
        time.sleep(0.5)
    raise TimeoutError(f"タイムアウト: {prompt_id} が {timeout}s 以内に完了しませんでした")

# ---- WF ↔ /object_info の突合（submit 前の最後の砦）------------------------------------------
# 実機で踏んだ 2 種類のエラーはどちらもここで検出できる:
#   ① required 欠落  -> LoadVideo.validate_inputs() missing 1 required positional argument: 'file'
#   ② COMBO 値不一致 -> Value not in list: context_length: 22 not in ['22','5','39','56']
def _h3_combo_options(spec):
    """widget の選択肢を返す（旧形式 spec[0]=list / V3 spec[0]="COMBO" & spec[1]["options"]）。
    COMBO でなければ None（＝値チェックの対象外）。"""
    if not isinstance(spec, (list, tuple)) or not spec:
        return None
    if isinstance(spec[0], (list, tuple)):
        return list(spec[0])
    if spec[0] == "COMBO" and len(spec) > 1 and isinstance(spec[1], dict):
        opts = spec[1].get("options")
        if isinstance(opts, (list, tuple)):
            return list(opts)
    return None

def _h3_schema_issues(wf, nids=None):
    """WF の各ノードを /object_info と突合する。nids=None なら全ノード。
    スキーマが取れないノードは判定しない（誤検出を出さない）。"""
    info = _h3_object_info()
    out = {"unknown_inputs": [], "missing_required": [], "bad_combo_values": []}
    if not info:
        return out
    for nid in (sorted(wf) if nids is None else nids):
        nd = wf.get(nid)
        if not isinstance(nd, dict):
            continue
        sc = info.get(nd.get("class_type"), {}).get("input", {})
        req = sc.get("required") or {}
        opt = sc.get("optional") or {}
        if not req and not opt:
            continue
        known = set(req) | set(opt)
        # ★ Autogrow は /object_info には **グループ名しか出ない** が、実行時は
        #   prompt の実キーを見て prefix 展開名が optional に足される。つまり
        #     - フラット名 = 正しい（展開前スキーマに無くても通る）
        #     - グループ名 = 黙って捨てられる（エラーも出ず参照が無視される）
        #   展開前スキーマとそのまま突合すると、正しい形を unknown と誤報し、
        #   壊れた形を素通しする＝検査が逆に働く（2026-09-01 実機で判明）。
        _grow_pfx, _grow_groups = [], set()
        for _gk, _gv in list(req.items()) + list(opt.items()):
            if (isinstance(_gv, (list, tuple)) and _gv
                    and _gv[0] == "COMFY_AUTOGROW_V3" and len(_gv) > 1
                    and isinstance(_gv[1], dict)):
                _gt = _gv[1].get("template")
                if not isinstance(_gt, dict):
                    _gt = _gv[1]
                _p, _m = _gt.get("prefix"), _gt.get("max")
                if _p:
                    _grow_pfx.append((_p, _m if isinstance(_m, int) else 99))
                _grow_groups.add(_gk)

        def _autogrow_ok(k):
            if "." in k:
                _g, _, _rest = k.partition(".")
                if _g in _grow_groups:
                    k = _rest
            for _p, _m in _grow_pfx:
                if k.startswith(_p):
                    _tail = k[len(_p):]
                    if _tail.isdigit() and int(_tail) < _m:
                        return True
            return False

        ins = nd.get("inputs", {}) or {}
        out["unknown_inputs"] += [f"{nid}.{k}" for k in ins
                                  if k not in known and not _autogrow_ok(k)]
        out["unknown_inputs"] += [
            f"{nid}.{k}（Autogrow のグループ名を直置き＝ComfyUI に黙って捨てられます）"
            for k in ins if k in _grow_groups]
        out["missing_required"] += [f"{nid}.{k}" for k in req if k not in ins]
        for k, v in ins.items():
            if isinstance(v, (list, tuple)):
                continue   # ["136", 0] はリンク＝widget ではない
            opts = _h3_combo_options(req.get(k, opt.get(k)))
            if opts is not None and v not in opts:
                out["bad_combo_values"].append(f"{nid}.{k}={v!r} not in {opts[:8]}")
    return {k: sorted(set(v)) for k, v in out.items()}

# ---- dry_run: WF を組んで全 class_type / 参照スロットキーを /object_info と照合（提出はしない・Phase 0 安全網）----
def dry_run_h3(prompt="test dry run", res=H3_DEFAULT_RES):
    types = _h3_node_types()
    wf, seed = _build_h3_r2v_wf(["_dryrun_placeholder.png"], None, None, prompt, 5, 1, res,
                                loras=_h3_default_loras("r2v"))
    wf = _h3_fill_missing_widgets(wf)
    missing = sorted({v["class_type"] for v in wf.values() if v["class_type"] not in types})
    slots = _h3_ref_slot_names()
    n136 = _h3_object_info().get("MiniMaxH3ReferenceToVideo", {}).get("input", {})
    n136_keys = sorted(set(n136.get("required", {}).keys()) | set(n136.get("optional", {}).keys()))
    # ★ 参照入力の自己検査（2026-08-08）: フラット展開名で直置きし、かつそのキーが
    #   node のスキーマに実在することを確認する。実在しないキーは ComfyUI が**黙って捨て**、
    #   ref_images=None のまま生成されてプロンプトだけ効く（＝画像が無視される）。
    _n136 = wf["136"]["inputs"]
    ref_keys_sent = sorted([k for k in _n136
                            if re.fullmatch(r"(ref_(images|videos|video_audios|audios)\.)?ref_(image|video|video_audio|audio)_\d+", k)])
    ref_group_leaked = [k for k in ("ref_images", "ref_videos", "ref_video_audios", "ref_audios") if k in _n136]
    # /object_info は Autogrow を **展開前** のグループ名でしか返さないので、
    # n136_keys に ref_image_0 は入っていない。素で突合すると正しい形を
    # 「効かない」と誤報し、黙って捨てられるグループ名は素通しする
    # （＝検査が逆に働く。2026-09-01 実機）。prefix 展開できるキーは既知扱いにする。
    # グループ名の検出は ref_group_leaked が別途担当するので二重に守れる。
    _n136_pfx = []
    for _gk, _gv in (list((n136.get("required") or {}).items())
                     + list((n136.get("optional") or {}).items())):
        if (isinstance(_gv, (list, tuple)) and _gv and _gv[0] == "COMFY_AUTOGROW_V3"
                and len(_gv) > 1 and isinstance(_gv[1], dict)):
            _gt = _gv[1].get("template")
            if not isinstance(_gt, dict):
                _gt = _gv[1]
            if _gt.get("prefix"):
                _gm = _gt.get("max")
                _n136_pfx.append((_gt["prefix"], _gm if isinstance(_gm, int) else 99))

    def _n136_known(k):
        if "." in k:
            _g, _, _rest = k.partition(".")
            if _g in n136_keys:
                k = _rest
        if k in n136_keys:
            return True
        for _p, _m in _n136_pfx:
            _tail = k[len(_p):]
            if k.startswith(_p) and _tail.isdigit() and int(_tail) < _m:
                return True
        return False

    ref_keys_unknown = [k for k in ref_keys_sent if n136_keys and not _n136_known(k)]
    if ref_group_leaked or ref_keys_unknown:
        print(f"[dry_run_h3] ⚠️ 参照入力が効かない形です: group={ref_group_leaked} unknown={ref_keys_unknown}")
    report = {"n_nodes": len(wf), "seed": seed, "missing_class_types": missing,
              "ref_slots_resolved": slots, "node136_input_keys": n136_keys,
              "ref_keys_sent": ref_keys_sent, "ref_group_keys_leaked": ref_group_leaked,
              "ref_keys_not_in_schema": ref_keys_unknown,
              "te_selected": _h3_pick_te(), "video_loader": _h3_video_loader(),
              "steps": wf["124"]["inputs"]["steps"],
              "prompt_structured": bool(int(globals().get("H3_PROMPT_STRUCTURED", 1))),
              "cache_mode": str(globals().get("H3_CACHE", "off")),
              "cache_applied": wf.get("320", {}).get("class_type"),
              "turbo": bool(globals().get("H3_TURBO")),
              "turbo_applied": wf.get("330", {}).get("class_type"),
              "sampler_node": wf["123"]["class_type"],
              "lora_chain": [wf[k]["inputs"]["lora_name"] for k in sorted(wf) if wf[k]["class_type"] == "LoraLoaderModelOnly"],
              "sampler_model_src": wf["126"]["inputs"]["model"]}
    # ★ required 欠落 / COMBO 値不一致（2026-08-10）。この 2 つが無かったせいで
    #   LoadVideo の 'file' と MotionContext の context_length=22(int) を実機まで持ち込んだ。
    report["schema"] = _h3_schema_issues(wf)
    if any(report["schema"].values()):
        print(f"[dry_run_h3] ⚠️ スキーマ不整合: {report['schema']}")
    # ★ 連結（/h3long）の配線も submit 前に検査する。r2v だけ見ていると 340/341/342/343/350/351 が
    #   /object_info に無くても気づけず、本番の長尺で初めて露見する。
    if globals().get("H3_CHAIN", False):
        _cwf, _ = _build_h3_i2v_wf("_dryrun_placeholder.png", prompt, 5, 1, res,
                                   loras=_h3_default_loras("fl2va"),
                                   chain={"sid": "_dryrun", "tail_video": "_dryrun_tail.mp4",
                                          "clip_index": 1, "prev_index": 0})
        _cwf = _h3_fill_missing_widgets(_cwf)
        _cmiss = sorted({v["class_type"] for v in _cwf.values() if v["class_type"] not in types})
        _iss = _h3_schema_issues(_cwf, ["340", "341", "342", "343", "350", "351"])
        _bad = _iss["unknown_inputs"]
        report["chain"] = {"ready": _h3_chain_ready(), "nodes": sorted(_cwf.keys() - wf.keys()),
                           "missing_class_types": _cmiss, "inputs_not_in_schema": _bad,
                           "missing_required": _iss["missing_required"],
                           "bad_combo_values": _iss["bad_combo_values"],
                           "ctx_length": _cwf.get("340", {}).get("inputs", {}).get("context_length"),
                           "audio_mode": _cwf.get("340", {}).get("inputs", {}).get("audio_mode"),
                           "cache_applied": _cwf.get("320", {}).get("class_type")}
        if _cmiss or _bad or _iss["missing_required"] or _iss["bad_combo_values"]:
            print(f"[dry_run_h3] ⚠️ 連結配線に問題: missing={_cmiss} unknown_inputs={_bad} "
                  f"missing_required={_iss['missing_required']} bad_combo={_iss['bad_combo_values']}")
    print("[dry_run_h3]", json.dumps(report, ensure_ascii=False, indent=2))
    return report

# ---- r2v 参照入力の API 形式プローブ（実機で 4 形式を判別する）----
# 使い方: probe_h3_ref_format("/path/to/any.png")
# 64x64 / length=5 の極小 WF を実際に投げる。形式が誤っていれば node136 の execute で
# 数秒以内に TypeError（または参照無視）になるので、成否と所要秒数で判別できる。
# 参照が効いた形式では「エラー無し かつ ref を消費した」ことをログで確認する。
def probe_h3_ref_format(image_path, formats=("dotted", "flat", "group_dict", "group_list", "group_link")):
    _prev = globals().get("H3_REF_FORMAT", "flat")
    up = _h3_upload(image_path)
    out = {}
    for fmt in formats:
        globals()["H3_REF_FORMAT"] = fmt
        t0 = time.time()
        try:
            wf, _seed = _build_h3_r2v_wf([up], None, None, prompt="probe", seconds=1, seed=1,
                                         res="1024x1024")
            wf["136"]["inputs"].update(width=64, height=64, length=5)
            wf = _h3_fill_missing_widgets(wf)
            wf["92"]["inputs"]["filename_prefix"] = f"h3probe/{fmt}"
            n136 = {k: v for k, v in wf["136"]["inputs"].items() if k.startswith("ref_")}
            pid = _submit_h3(wf)
            _wait_h3(pid)
            out[fmt] = {"ok": True, "sec": round(time.time() - t0, 1), "node136_ref_keys": n136}
        except Exception as e:
            out[fmt] = {"ok": False, "sec": round(time.time() - t0, 1), "error": str(e)[:300]}
        print(f"[probe] {fmt}: {out[fmt].get('ok')} ({out[fmt]['sec']}s) "
              f"{out[fmt].get('error', '')[:160]}", flush=True)
    globals()["H3_REF_FORMAT"] = _prev
    print(json.dumps(out, ensure_ascii=False, indent=2, default=str))
    print("→ ok=True になった形式を cell1 の H3_REF_FORMAT に固定する。"
          " 複数 ok なら、参照画像を変えて出力が変わる方を採用する（無視されても ok=True になり得る）。")
    return out

# ---- 計測ハーネス: 同一プロンプト・同一 seed で条件を振り、per-clip 秒数を JSON に残す ----
# ブラウザが固まっても結果が残るよう、1 本ごとに追記保存する（nohup 前提の運用）。
def bench_h3(image_paths, prompt="", cases=None, seconds=5, res=H3_DEFAULT_RES, seed=12345,
             out_json=None):
    cases = cases or [{"label": "baseline", "steps": None, "cache": "off"}]
    out_json = out_json or f"{OUTPUT_BASE}/bench_h3.json"
    results = []
    if os.path.exists(out_json):
        try:
            results = json.load(open(out_json, encoding="utf-8"))
        except Exception:
            results = []
    _prev_cache = globals().get("H3_CACHE", "off")
    for c in cases:
        globals()["H3_CACHE"] = c.get("cache", "off")
        rec = {"label": c.get("label", "?"), "steps": c.get("steps") or H3_STEPS,
               "cache": c.get("cache", "off"), "loras": c.get("loras") or [],
               "res": res, "seconds": seconds, "seed": seed}
        print(f"[bench] {rec['label']}: steps={rec['steps']} cache={rec['cache']} ...", flush=True)
        try:
            t0 = time.time()
            r = generate_h3_ref2v(image_paths, prompt=prompt, seconds=seconds, seed=seed, res=res,
                                  steps=c.get("steps"), loras=c.get("loras") or [])
            rec.update(ok=True, elapsed=round(time.time() - t0, 1), video=r["video_path"])
        except Exception as e:
            rec.update(ok=False, error=str(e)[:300])
        print(f"[bench] {rec['label']}: {rec.get('elapsed', 'FAIL')}s", flush=True)
        results.append(rec)
        with open(out_json, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
    globals()["H3_CACHE"] = _prev_cache
    print(f"[bench] 保存: {out_json}")
    return results

# ============================================================================
# 後段パイプライン（v1）: generate -> VFI(任意) -> loudnorm -> mosaic -> grain(任意)
#   順序制約: enhance/upscale（v1 では未使用）は mosaic の前。mosaic は必ず高精細化/upscale の後
#   （後段で mosaic を再シャープ化しない = enhance -> mosaic -> 加飾 のルール）。
# ============================================================================
def _h3_loudnorm(path, target=-24.0):
    out = path.rsplit(".", 1)[0] + "_ln.mp4"
    p1 = subprocess.run(["ffmpeg", "-y", "-i", path, "-af",
                         f"loudnorm=I={target}:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
                        capture_output=True, text=True)
    tail = p1.stderr or ""; meas = {}
    idx = tail.rfind("input_i")
    if idx != -1:
        lo = tail.rfind("{", 0, idx); hi = tail.find("}", idx)
        if lo != -1 and hi != -1:
            try: meas = json.loads(tail[lo:hi + 1])
            except Exception: meas = {}
    if meas:
        af = (f"loudnorm=I={target}:TP=-1.5:LRA=11:"
              f"measured_I={meas.get('input_i')}:measured_TP={meas.get('input_tp')}:"
              f"measured_LRA={meas.get('input_lra')}:measured_thresh={meas.get('input_thresh')}:"
              f"offset={meas.get('target_offset')}:linear=true:print_format=summary")
    else:
        af = f"loudnorm=I={target}:TP=-1.5:LRA=11"
    p2 = subprocess.run(["ffmpeg", "-y", "-i", path, "-af", af,
                         "-c:v", "copy", "-c:a", "aac", "-ar", "48000", out], capture_output=True, text=True)
    if p2.returncode == 0 and os.path.exists(out):
        return out
    return path   # 音声なし等で失敗 = 元動画を返す（graceful）

def _h3_vfi(path, fps=48):
    out = path.rsplit(".", 1)[0] + "_vfi.mp4"
    r = subprocess.run(["ffmpeg", "-y", "-i", path, "-vf",
                        f"minterpolate=fps={fps}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir",
                        "-c:a", "copy", out], capture_output=True, text=True)
    if r.returncode == 0 and os.path.exists(out):
        return out
    raise RuntimeError(f"VFI 失敗: {(r.stderr or '')[-200:]}")

def _h3_grain(path):
    # スタブ（Phase 0: 既定 OFF）。Phase 2 で ffmpeg noise/curves を実装。
    print("[h3] grain スタブ（no-op）")
    return path

def _h3_postchain(video_path, session):
    cur = video_path
    if globals().get("H3_VFI", False):
        try: cur = _h3_vfi(cur)
        except Exception as e: print("[h3] VFI skip:", str(e)[:160])
    if globals().get("H3_LOUDNORM", True):
        try: cur = _h3_loudnorm(cur, target=globals().get("H3_LOUDNORM_TARGET", -24.0))
        except Exception as e: print("[h3] loudnorm skip:", str(e)[:160])
    if globals().get("H3_MOSAIC", True):
        if _mosaic_ok():   # MOSAIC_LANE 提供（YOLO 追従 + 固定領域 FB + QC）
            try:
                mout = cur.rsplit(".", 1)[0] + "_mzk.mp4"
                res = _mosaic_video(cur, mout, mode="detect_fixed", strict=False)
                qc = _mosaic_qc(mout)
                if not qc["ok"]:
                    print(f"[h3] mosaic QC: 覆い漏れ疑い {len(qc['suspect_frames'])} フレーム（strict 再処理を検討）")
                cur = mout
            except Exception as e:
                print("[h3] mosaic skip:", str(e)[:160])
        else:
            print("[h3] mosaic 実行不可（YOLO 未配置 or ultralytics/cv2 不在）→ skip")
    if globals().get("H3_GRAIN", False):
        try: cur = _h3_grain(cur)
        except Exception as e: print("[h3] grain skip:", str(e)[:160])
    return cur

# ============================================================================
# 公開 API: generate_h3_ref2v / generate_h3_i2v / generate_h3_t2v
# ============================================================================
def _h3_default_loras(lane=None):
    # cell1 の H3_LORAS（実行中に書き換えて再実行できるよう毎回 globals から読む）。
    # lane="fl2va"（/h3・/h3t2v・/h3long）/ "r2v"（/h3ref）でレーン別リストを追加で連結する。
    # ★ NSFW LoRA はほぼ全て fl2va 学習なので r2v に載せると誤適用になる。
    # ★ lane 省略時は従来どおり H3_LORAS だけ（後方互換）。
    _out = list(globals().get("H3_LORAS") or [])
    if lane == "fl2va":
        _out += list(globals().get("H3_LORAS_FL2VA") or [])
    elif lane == "r2v":
        _out += list(globals().get("H3_LORAS_R2V") or [])
    # /lora で積んだスタック（cell6 で定義。経路ごとに分かれている）
    _out += list((globals().get("_h3_lora_stack") or {}).get(lane or "", []))
    return _out

def _h3_lora_triggers(lane=None):
    # 実際に適用される LoRA の trigger だけをカンマ区切りで返す（作者が「Lead with it」と明記＝先頭に置く）。
    # H3_NSFW_LORA_APPLY=False（既定）のときは常に空文字＝プロンプトは 1 文字も変わらない。
    # /lora で積んだものは H3_NSFW_LORA_APPLY と無関係に trigger を入れる
    if not (globals().get("H3_NSFW_LORA_APPLY", False)
            or (globals().get("_h3_lora_stack") or {}).get(lane or "")):
        return ""
    _seen, _out = set(), []
    for _lo in _h3_default_loras(lane):
        if not isinstance(_lo, dict):
            continue
        try:
            if float(_lo.get("strength", 1.0)) == 0:
                continue          # strength=0 は _h3_apply_loras 側でも skip される
        except (TypeError, ValueError):
            pass
        _t = (_lo.get("trigger") or "").strip()
        if _t and _t.lower() not in _seen:
            _seen.add(_t.lower()); _out.append(_t)
    return ", ".join(_out)

def _h3_eta_min(kind, seconds, shots, steps):
    """1 ジョブの推定所要（分）。実測 20 steps / 5s / i2v = 約 6.5 分を基準に線形近似する。
    （bot 部 L3241 から移した。Discord 非依存）"""
    _st = int(steps or globals().get("H3_STEPS", 20) or 20)
    _per = 6.5 * (_st / 20.0) * (max(4, int(seconds or 5)) / 5.0)
    _n = max(1, int(shots or 1)) if kind == "long" else 1
    return _per * _n


# ★ generate_h3_* の cancel / on_progress / postchain_opts はサーバー（h3_server/jobs.py）用に
#   手で足した引数。既定 None で bot 時代と完全に同じ挙動。
#   postchain_opts: {"vfi":bool,"loudnorm":bool,"mosaic":bool,"grain":bool} でジョブ単位に後段を上書きする。
def _h3_postchain_with(video_path, session, opts=None):
    if not opts:
        return _h3_postchain(video_path, session)
    _keys = {"vfi": "H3_VFI", "loudnorm": "H3_LOUDNORM", "mosaic": "H3_MOSAIC", "grain": "H3_GRAIN"}
    _saved = {}
    try:
        for _k, _g in _keys.items():
            if _k in opts:
                _saved[_g] = globals().get(_g)
                globals()[_g] = bool(opts[_k])
        return _h3_postchain(video_path, session)
    finally:
        for _g, _v in _saved.items():
            globals()[_g] = _v


def generate_h3_ref2v(face_image_paths, motion_video_path=None, voice_audio_path=None,
                      prompt="", seconds=5, seed=-1, res=H3_DEFAULT_RES, camera="fixed", session=None,
                      steps=None, loras=None, act=None, intensity=None, shift_video=None, shift_audio=None,
                      cancel=None, on_progress=None, postchain_opts=None):
    if session is None:
        session = time.strftime("%Y%m%d_%H%M%S")
    up_imgs = [_h3_upload(p) for p in (face_image_paths or [])]
    up_video = _h3_upload(motion_video_path) if motion_video_path else None
    up_audio = _h3_upload(voice_audio_path) if voice_audio_path else None
    wf, seed = _build_h3_r2v_wf(up_imgs, up_video, up_audio, prompt, seconds, seed, res, camera,
                                steps=steps, loras=(_h3_default_loras("r2v") if loras is None else loras),
                                act=act, intensity=intensity,
                                shift_video=shift_video, shift_audio=shift_audio)
    wf = _h3_fill_missing_widgets(wf)
    wf["92"]["inputs"]["filename_prefix"] = f"h3/{session}/r2v"
    t0 = time.time(); pid = _submit_h3(wf)
    print(f"  r2v 生成中 pid={pid[:8]} seed={seed} imgs={len(up_imgs)}")
    vp = _wait_h3(pid, cancel=cancel, on_progress=on_progress)
    out = _h3_postchain_with(vp, session, postchain_opts)
    return {"video_path": out, "raw_video_path": vp, "seed": seed, "elapsed": time.time() - t0,
            "resolution": res, "session": session, "prompt_id": pid}

def generate_h3_i2v(image_path, prompt="", seconds=5, seed=-1, res=H3_DEFAULT_RES, camera="fixed", session=None,
                    steps=None, loras=None, chain=None, postchain=True, act=None, intensity=None, shift_video=None, shift_audio=None,
                    cancel=None, on_progress=None, postchain_opts=None):
    """chain={'tail_video': アップ済み名, 'clip_index': k, 'prev_index': k-1} で前クリップから連続させる。
    postchain=False は長尺の中間クリップ用（モザイク等は連結後にまとめて 1 回だけ掛ける）。"""
    if session is None:
        session = time.strftime("%Y%m%d_%H%M%S")
    up = _h3_upload(image_path)
    wf, seed = _build_h3_i2v_wf(up, prompt, seconds, seed, res, camera,
                                steps=steps, loras=(_h3_default_loras("fl2va") if loras is None else loras),
                                chain=chain, act=act, intensity=intensity,
                                shift_video=shift_video, shift_audio=shift_audio)
    wf = _h3_fill_missing_widgets(wf)
    wf["92"]["inputs"]["filename_prefix"] = f"h3/{session}/i2v"
    t0 = time.time(); pid = _submit_h3(wf)
    print(f"  i2v 生成中 pid={pid[:8]} seed={seed}" + (f" chain={chain.get('clip_index')}" if chain else ""))
    vp = _wait_h3(pid, cancel=cancel, on_progress=on_progress)
    out = _h3_postchain_with(vp, session, postchain_opts) if postchain else vp
    return {"video_path": out, "raw_video_path": vp, "seed": seed, "elapsed": time.time() - t0,
            "resolution": res, "session": session, "prompt_id": pid}

def generate_h3_t2v(prompt="", seconds=5, seed=-1, res=H3_DEFAULT_RES, camera="fixed", session=None,
                    steps=None, loras=None, act=None, intensity=None, shift_video=None, shift_audio=None,
                    cancel=None, on_progress=None, postchain_opts=None):
    if session is None:
        session = time.strftime("%Y%m%d_%H%M%S")
    wf, seed = _build_h3_t2v_wf(prompt, seconds, seed, res, camera,
                                steps=steps, loras=(_h3_default_loras("fl2va") if loras is None else loras),
                                act=act, intensity=intensity,
                                shift_video=shift_video, shift_audio=shift_audio)
    wf = _h3_fill_missing_widgets(wf)
    wf["92"]["inputs"]["filename_prefix"] = f"h3/{session}/t2v"
    t0 = time.time(); pid = _submit_h3(wf)
    print(f"  t2v 生成中 pid={pid[:8]} seed={seed}")
    vp = _wait_h3(pid, cancel=cancel, on_progress=on_progress)
    out = _h3_postchain_with(vp, session, postchain_opts)
    return {"video_path": out, "raw_video_path": vp, "seed": seed, "elapsed": time.time() - t0,
            "resolution": res, "session": session, "prompt_id": pid}

# ==================================================================================================
# 長尺（/h3long）: 短尺クリップを連結ノードで繋ぎながら量産し、最後に 1 本へ結合する。
#   設計は _gen_video_unified.py の generate_longform（実績コード）から判断だけを流用:
#   manifest レジューム / セグメント単位の try-retry-skip / 部分連結 / 協調中断 / 進捗の間引き。
# ==================================================================================================
_h3long_cancel = {}   # {sid: True} — /h3long_stop が立てるフラグ

def _h3_last_frame(video_path, out_png):
    _r = subprocess.run(["ffmpeg", "-y", "-sseof", "-1", "-i", video_path,
                         "-update", "1", "-q:v", "1", out_png], capture_output=True, text=True)
    if _r.returncode != 0 or not os.path.exists(out_png):
        raise RuntimeError("最終フレーム抽出に失敗: " + (_r.stderr or "")[-300:])
    return out_png

def _h3_has_audio(video_path):
    try:
        _r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a",
                             "-show_entries", "stream=index", "-of", "csv=p=0", video_path],
                            capture_output=True, text=True, timeout=60)
        return bool((_r.stdout or "").strip())
    except Exception:
        return False

def _h3_concat(clip_paths, out_path, batch=50):
    """filter_complex + 再エンコードで連結（音声も一緒に）。
    ★ ffmpeg 側でフレームを落とさない: 重複除去は MotionContextTrim が既にやっているので
      ここで trim=start_frame=1 を入れると二重に削れて 1 フレーム欠ける（Wan レーンとの違い）。
    ★ -c copy の demuxer concat は使わない（キーフレームスナップでフレーム精度が出ない）。"""
    _clips = [p for p in clip_paths if p and os.path.exists(p)]
    if not _clips:
        raise RuntimeError("連結対象が 0 本")
    if len(_clips) == 1:
        shutil.copy2(_clips[0], out_path); return out_path
    if len(_clips) > batch:   # 入力を開きすぎないよう階層連結
        _mids = []
        for _bi in range(0, len(_clips), batch):
            _mid = tempfile.mktemp(suffix=".mp4")
            _h3_concat(_clips[_bi:_bi + batch], _mid, batch=batch); _mids.append(_mid)
        _r = _h3_concat(_mids, out_path, batch=batch)
        for _m in _mids:
            try: os.remove(_m)
            except Exception: pass
        return _r
    # ★ 音声トラックが 1 本でも欠けると [i:a:0] が "matches no streams" で ffmpeg 全体が失敗し、
    #   数時間かけた全クリップが返らなくなる。全本に音声がある時だけ a=1 で繋ぐ。
    _with_audio = all(_h3_has_audio(_p) for _p in _clips)
    if not _with_audio:
        print("[h3] 連結: 音声が無いクリップが混ざっているため映像のみで連結します")
    _cmd = ["ffmpeg", "-y"]
    for _p in _clips:
        _cmd += ["-i", _p]
    if _with_audio:
        _fc = "".join(f"[{i}:v:0][{i}:a:0]" for i in range(len(_clips)))
        _fc += f"concat=n={len(_clips)}:v=1:a=1[v][a]"
        _maps = ["-map", "[v]", "-map", "[a]"]
        _acodec = ["-c:a", "aac", "-ar", "44100", "-ac", "2"]
    else:
        _fc = "".join(f"[{i}:v:0]" for i in range(len(_clips)))
        _fc += f"concat=n={len(_clips)}:v=1:a=0[v]"
        _maps = ["-map", "[v]"]
        _acodec = ["-an"]
    _cmd += ["-filter_complex", _fc] + _maps + [
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p"] + _acodec + [out_path]
    _r = subprocess.run(_cmd, capture_output=True, text=True)
    if _r.returncode != 0 or not os.path.exists(out_path):
        raise RuntimeError("連結に失敗: " + (_r.stderr or "")[-400:])
    return out_path

def _h3long_eta(shots, seconds, mode="chain"):
    """連結後の概算尺。chain では各継ぎ目で Trim がピン留め分（context_length フレーム）を落とす。
    anchor は連結ノードを使わない（各クリップが独立）ので目減りしない。"""
    if str(mode or "chain").lower() != "chain":
        return max(1, int(shots * seconds))
    _ctx = _h3_ctx_len(globals().get("H3_CHAIN_CTX_FRAMES", 22)) if globals().get("H3_CHAIN") else 0
    return max(1, int(shots * seconds - (shots - 1) * _ctx / 24.0))

def _h3long_manifest_path(sid):
    return f"{OUTPUT_BASE}/h3long/{sid}/manifest.json"

def _h3long_write_manifest(sid, mf):
    _p = _h3long_manifest_path(sid); os.makedirs(os.path.dirname(_p), exist_ok=True)
    _t = _p + ".tmp"
    with open(_t, "w", encoding="utf-8") as _f:
        json.dump(mf, _f, ensure_ascii=False, indent=1)
    os.replace(_t, _p)   # 原子置換（書きかけの manifest を残さない）

def _h3long_read_manifest(sid):
    try:
        with open(_h3long_manifest_path(sid), encoding="utf-8") as _f:
            return json.load(_f)
    except Exception:
        return None

def generate_h3_longform(image_path, prompts, seconds=8, res=H3_DEFAULT_RES, seed=-1, camera="fixed",
                         session=None, steps=None, progress_cb=None, cancel_flag=None,
                         act=None, intensity=None, mode="anchor"):
    """prompts（各クリップの文）を順に生成し、最後に 1 本へ連結する。
    mode="anchor"（既定・同一人物性 最優先）:
        毎クリップ **元の image_path** を起点にする。前クリップの最終フレーム（h264 デコード済み）を
        使わないので生成誤差が世代累積せず、顔とディテールが変わらない。
        代わりに継ぎ目は連続運動ではなくカット（場面転換）になる。
    mode="chain":
        前クリップの最終フレーム + Motion-Context で繋ぐ。動きは連続するが顔が世代劣化する。
    同じ session で再実行すると manifest から未完了分だけを再開する（mode が違えば別セッション扱い）。"""
    sid = session or time.strftime("%Y%m%d_%H%M%S")
    _mode = "chain" if str(mode or "anchor").lower() == "chain" else "anchor"
    _anchor = (_mode != "chain")
    _n = len(prompts)
    _work = f"{H3_TMP}/h3long_{sid}"; os.makedirs(_work, exist_ok=True)
    _out_dir = f"{OUTPUT_BASE}/h3long/{sid}"; os.makedirs(_out_dir, exist_ok=True)

    # ★ 英訳は **ループに入る前に 1 回だけ**。_build_r2v_prompt はクリップ毎に _h3_to_english を
    #   呼ぶので、日本語のまま渡すと同じ原文から毎回違う英文が返り（実機ログで確認）、
    #   クリップ間で描写・ディテールが変わる。ここで確定させれば以降は ASCII 判定で素通りする。
    _tr_cache = {}
    _fixed_prompts = []
    for _p in (prompts or []):
        _src = _p or ""
        if _src not in _tr_cache:
            _tr_cache[_src] = _h3_to_english(_src) if _src else _src
        _fixed_prompts.append(_tr_cache[_src])
    prompts = _fixed_prompts
    print(f"[h3long] mode={_mode} / prompt 確定（{len(_tr_cache)} 種を 1 回だけ英語化）: "
          + (prompts[0] if prompts else "")[:120])

    # ★ クリップ毎に seed をずらすとテクスチャ・服の細部・肌が毎回変わる。既定は全クリップ共通。
    _seed_lock = bool(globals().get("H3_LONG_SEED_LOCK", True))
    _seed_base = seed
    if _seed_lock and (seed is None or int(seed) < 0):
        _seed_base = random.randint(1, 2**31 - 1)
        print(f"[h3long] seed 固定: {_seed_base}（全クリップ共通。"
              "H3_LONG_SEED_LOCK=False で従来のクリップ毎派生に戻ります）")

    _mf = _h3long_read_manifest(sid) or {}
    # ★ 旧 manifest（mode キー無し）は chain 相当。mode が違うレジュームは anchor と chain の
    #   クリップが 1 本に混ざるので、別セッション扱いにして作り直す。
    if _mf and (_mf.get("mode") or "chain") != _mode:
        print(f"[h3long] mode 変更 {_mf.get('mode') or 'chain'} -> {_mode}: "
              "既存 manifest はレジュームせず作り直します（混在した 1 本を作らないため）")
        _mf = {}
    _segs = _mf.get("segments") or []
    if not _segs:
        _mf = {"sid": sid, "seconds": seconds, "res": res, "n_target": _n,
               "mode": _mode, "segments": []}
        _segs = _mf["segments"]
    # ★ 本数が変わっても manifest を捨てない（既存 segment を保ったまま伸縮）。
    #   捨てると「shots を省略して再開 → 既定 3 本で上書き → 数時間分の記録が消える」事故になる。
    if len(_segs) != _n:
        print(f"[h3long] 本数変更 {len(_segs)} -> {_n}（既存の完了記録は保持します）")
        while len(_segs) < _n:
            _segs.append({"idx": len(_segs), "prompt": "", "status": "pending", "path": None, "seed": None})
        del _segs[_n:]
    for _i in range(_n):
        _segs[_i]["idx"] = _i
        _segs[_i]["prompt"] = (prompts[_i] or "")[:400]
    _mf.update(seconds=seconds, res=res, n_target=_n, mode=_mode)
    _h3long_write_manifest(sid, _mf)
    # status=ok "かつ" ファイルが実在するものだけ skip（status だけを信じない）
    _done = {s["idx"]: s for s in _mf["segments"]
             if s.get("status") == "ok" and s.get("path") and os.path.exists(s["path"])}
    if _done:
        print(f"[h3long] レジューム: {len(_done)}/{_n} 本は完了済み → skip")

    # ★ 起点は「0 から連続して ok な末尾」。max(_done) にすると虫食いレジューム時に
    #   未来のクリップの最終フレームから過去のクリップを作ってしまい、時系列が壊れた 1 本になる。
    #   anchor では常に元画像が起点なので、この取り直し自体が不要（＝世代累積が原理的にゼロ）。
    _cur_img = image_path
    if not _anchor:
        _head = -1
        while (_head + 1) in _done:
            _head += 1
        if _head >= 0:
            try:
                _cur_img = _h3_last_frame(_done[_head]["path"], f"{_work}/last_{_head:04d}.png")
            except Exception as _e:
                print("[h3long] ⚠️ レジューム起点の最終フレーム抽出に失敗（元画像に戻します）: "
                      + str(_e)[:150])
                _cur_img = image_path
    _t0 = time.time(); _last_prog = 0.0

    for _i in range(_n):
        if cancel_flag is not None and cancel_flag.get(sid):
            print(f"[h3long] キャンセル検知 ({_i}/{_n})"); break
        if _i in _done:
            continue
        _rec = _mf["segments"][_i]
        _rec.update(status="pending", path=None, seed=None)
        # 直前が ok なら、その最終フレームを起点に取り直す（skip で飛ばした区間があっても整合させる）
        _prev = _mf["segments"][_i - 1] if _i > 0 else None
        _prev_ok = bool(_prev and _prev.get("status") == "ok" and _prev.get("path")
                        and os.path.exists(_prev["path"]))
        # ★ anchor は前クリップを一切参照しない（起点取り直し・末尾切り出し・連結ノードを全て通らない）
        _chain = None
        if not _anchor:
            if _prev_ok:
                try:
                    _cur_img = _h3_last_frame(_prev["path"], f"{_work}/last_{_i-1:04d}.png")
                except Exception as _e:
                    print(f"  [h3long] ⚠️ seg {_i}: 直前クリップの最終フレーム抽出に失敗"
                          f"（古い起点画像のまま続行）: {str(_e)[:150]}")
            # 連結コンテキスト: 1 本目も latent 保存のため ctx を渡す（渡さないと次クリップの Load が必ず失敗）
            _chain = {"sid": sid, "clip_index": _i, "prev_index": None} if globals().get("H3_CHAIN", False) else None
            if _chain and _prev_ok:
                try:
                    _tail = _h3_tail_clip(_prev["path"], f"{_work}/tail_{_i:04d}.mp4")
                    _chain.update(tail_video=_h3_upload(_tail), prev_index=_i - 1)
                except Exception as _e:
                    print(f"  [h3long] 末尾切り出し失敗 seg {_i}（連結なしで続行）: {str(_e)[:120]}")
        for _try in range(2):
            try:
                # seed: 既定はクリップ間で固定（テクスチャのぶれ防止）。リトライ時だけ条件を変える。
                if _seed_lock:
                    _sd = int(_seed_base) + _try
                else:
                    _sd = seed if seed is None or seed < 0 else int(seed) + _i * 1000 + _try
                _r = generate_h3_i2v(_cur_img, prompts[_i], seconds=seconds, seed=_sd, res=res,
                                     camera=camera, session=f"{sid}/seg{_i:04d}", steps=steps,
                                     chain=_chain, postchain=False, act=act, intensity=intensity)
                _rec.update(status="ok", path=_r["video_path"], seed=_r["seed"])
                if not _anchor:
                    try:
                        _cur_img = _h3_last_frame(_r["video_path"], f"{_work}/last_{_i:04d}.png")
                    except Exception as _e:
                        print(f"  [h3long] ⚠️ seg {_i}: 生成後の最終フレーム抽出に失敗"
                              f"（次クリップは古い起点画像のまま）: {str(_e)[:150]}")
                break
            except Exception as _e:
                print(f"  [h3long] seg {_i} 失敗 (try {_try+1}/2): {str(_e)[:150]}")
                _rec.update(status="fail")
                try:
                    import torch; torch.cuda.empty_cache()
                except Exception:
                    pass
        try:
            _h3long_write_manifest(sid, _mf)
        except Exception as _e:
            print(f"  [h3long] manifest 書込失敗（続行）: {str(_e)[:120]}")
        _nok = sum(1 for s in _mf["segments"] if s.get("status") == "ok")
        _el = time.time() - _t0
        if progress_cb and (_el - _last_prog > 60 and (_i + 1) % max(1, _n // 10) == 0):
            _last_prog = _el
            try:
                progress_cb(f"⏳ 長尺 {_nok}/{_n} 本完了（{int(_el)}秒経過）")
            except Exception:
                pass
        for _f in os.listdir(_work):   # 中間フレームの肥大化を防ぐ
            _fp = f"{_work}/{_f}"
            if _fp != _cur_img and (_f.startswith("last_") or _f.startswith("tail_")):
                try: os.remove(_fp)
                except Exception: pass

    _ok = [s["path"] for s in sorted(_mf["segments"], key=lambda s: s["idx"])
           if s.get("status") == "ok" and s.get("path") and os.path.exists(s["path"])]
    if not _ok:
        raise RuntimeError("成功クリップが 0 本のため連結できません")
    _final = f"{_out_dir}/h3long_{sid}.mp4"
    print(f"[h3long] 連結 {len(_ok)}/{_n} 本 -> {_final}")
    _h3_concat(_ok, _final)
    _final = _h3_postchain(_final, sid)   # 後処理は連結後に 1 回だけ（モザイク等の二重掛けを避ける）
    try:
        # 二重防御: sid は呼び出し側で検証済みだが、rmtree の直前でも実体パスを確認する
        if os.path.realpath(_work).startswith(os.path.realpath(f"{H3_TMP}/h3long_")):
            shutil.rmtree(_work, ignore_errors=True)
        else:
            print(f"[h3long] 作業ディレクトリが想定外のため削除しません: {_work}")
    except Exception:
        pass
    _missing = [s["idx"] for s in sorted(_mf["segments"], key=lambda s: s["idx"])
                if not (s.get("status") == "ok" and s.get("path") and os.path.exists(s["path"]))]
    return {"video_path": _final, "clips": len(_ok), "requested": _n, "missing": _missing,
            "elapsed": time.time() - _t0, "session": sid, "manifest": _h3long_manifest_path(sid)}


# ━━━ 動画用自動追従モザイク（FANZA 出品・2026-07-30）━━━
# 注入先セルには os/subprocess/sys/json/time/shutil と COMFY_DIR/OUTPUT_BASE が既にある前提。
# 重い依存（ultralytics/cv2）は関数内 lazy import。

# 局部検出用 YOLO 重み（ComfyUI の ultralytics/bbox 配下）。
# f-string はセル実行時に COMFY_DIR が解決される。
MOSAIC_MODELS = [
    f"{COMFY_DIR}/models/ultralytics/bbox/Pussy.pt",
    f"{COMFY_DIR}/models/ultralytics/bbox/Penis.pt",
]


def _mosaic_ok():
    """モザイクを実行できる環境かを判定する。

    全検出モデルの実在 + ultralytics + cv2 の import 可否を確認する。
    未導入・未配置なら False（呼び出し側で「モザイク不可」を明示する）。
    """
    import importlib.util
    for _m in MOSAIC_MODELS:
        if not os.path.exists(_m):
            return False
    if importlib.util.find_spec("ultralytics") is None:
        return False
    if importlib.util.find_spec("cv2") is None:
        return False
    return True


def _iou(a, b):
    """2 つの box (x1,y1,x2,y2,...) の IoU を返す。軌跡リンク・QC で使用。"""
    ax1, ay1, ax2, ay2 = a[0], a[1], a[2], a[3]
    bx1, by1, bx2, by2 = b[0], b[1], b[2], b[3]
    ix1 = max(ax1, bx1); iy1 = max(ay1, by1)
    ix2 = min(ax2, bx2); iy2 = min(ay2, by2)
    iw = max(0.0, ix2 - ix1); ih = max(0.0, iy2 - iy1)
    inter = iw * ih
    aarea = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
    barea = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
    union = aarea + barea - inter
    return (inter / union) if union > 0 else 0.0


def _detect_boxes(video_path, conf=0.25, imgsz=960, progress_cb=None):
    """動画全フレームを YOLO でバッチ推論し、フレームごとの検出 box を返す。

    戻り値: フレーム順の list。各要素は `[(x1,y1,x2,y2,conf), ...]`（両モデルの union）。
    メモリ対策としてフレームはバッチ（16 枚）単位で推論し、box だけ保持する
    （生フレームを溜め込まない）。GPU があれば ultralytics 既定で GPU 推論になる。
    """
    import cv2
    from ultralytics import YOLO

    models = [YOLO(_m) for _m in MOSAIC_MODELS]
    cap = cv2.VideoCapture(video_path)
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 0
    boxes_per_frame = []
    batch = []
    batch_size = 16
    seen = 0
    last_bucket = -1

    def _flush(frames):
        union = [[] for _ in frames]
        for model in models:
            preds = model(frames, conf=conf, imgsz=imgsz, verbose=False)
            for i, r in enumerate(preds):
                b = getattr(r, "boxes", None)
                if b is None or len(b) == 0:
                    continue
                xyxy = b.xyxy.cpu().numpy()
                cf = b.conf.cpu().numpy()
                for j in range(len(xyxy)):
                    x1, y1, x2, y2 = xyxy[j]
                    union[i].append((float(x1), float(y1), float(x2), float(y2), float(cf[j])))
        return union

    while True:
        ok, frame = cap.read()
        if not ok:
            break
        batch.append(frame)
        seen += 1
        if len(batch) >= batch_size:
            boxes_per_frame.extend(_flush(batch))
            batch = []
            if progress_cb and total:
                pct = int(seen * 100 / total)
                if pct // 10 != last_bucket:
                    last_bucket = pct // 10
                    progress_cb(f"検出 {pct}%")
    if batch:
        boxes_per_frame.extend(_flush(batch))
    cap.release()
    return boxes_per_frame


def _temporal_fill(boxes_per_frame, max_gap=8, dilate=0.15, min_hold=4):
    """検出 box を軌跡としてリンクし、欠測を補間・端をホールド・全体を拡大する。

    FANZA は 1 フレームの露出でも NG のため、検出がちらつく（数フレーム消える）区間を
    埋める必要がある。手順:
      1. 連続フレームで IoU>=0.3 の box を貪欲マッチして軌跡を作る。
      2. 軌跡内の欠測（max_gap フレーム以内）を前後 box の線形補間で埋める。
      3. 軌跡の両端を min_hold フレーム分ホールド延長（出現/消失の瞬間の取りこぼし防止）。
      4. 全 box を各辺 dilate（幅/高の 15%）だけ外側へ拡大（安全マージン）。
    外部トラッカー（CSRT 等 opencv-contrib）は headless 依存を避けるため使わない
    ＝補間+ホールド+（別途）固定領域 FB で十分な被覆を得る。

    戻り値: フレーム順の list（各要素は拡大済み box の list）。
    """
    n = len(boxes_per_frame)
    if n == 0:
        return []

    tracks = []   # 各 track = {'last_frame': int, 'items': {frame_idx: box}}
    active = []

    for fi in range(n):
        active = [tr for tr in active if fi - tr["last_frame"] <= max_gap]
        cur = list(boxes_per_frame[fi])
        used = [False] * len(cur)
        for tr in active:
            last_box = tr["items"][tr["last_frame"]]
            best = -1
            best_iou = 0.3
            for ci, cb in enumerate(cur):
                if used[ci]:
                    continue
                v = _iou(last_box, cb)
                if v >= best_iou:
                    best_iou = v
                    best = ci
            if best >= 0:
                used[best] = True
                tr["items"][fi] = cur[best]
                tr["last_frame"] = fi
        for ci, cb in enumerate(cur):
            if not used[ci]:
                tr = {"last_frame": fi, "items": {fi: cb}}
                tracks.append(tr)
                active.append(tr)

    # 補間 + ホールド延長
    for tr in tracks:
        frames = sorted(tr["items"].keys())
        if not frames:
            continue
        first = frames[0]
        last = frames[-1]
        for a, b in zip(frames, frames[1:]):
            gap = b - a
            if gap <= 1 or (gap - 1) > max_gap:
                continue
            box_a = tr["items"][a]
            box_b = tr["items"][b]
            for k in range(1, gap):
                t = k / gap
                ix1 = box_a[0] + (box_b[0] - box_a[0]) * t
                iy1 = box_a[1] + (box_b[1] - box_a[1]) * t
                ix2 = box_a[2] + (box_b[2] - box_a[2]) * t
                iy2 = box_a[3] + (box_b[3] - box_a[3]) * t
                icf = box_a[4] + (box_b[4] - box_a[4]) * t
                tr["items"][a + k] = (ix1, iy1, ix2, iy2, icf)
        start_box = tr["items"][first]
        for k in range(1, min_hold + 1):
            f = first - k
            if f < 0:
                break
            tr["items"].setdefault(f, start_box)
        end_box = tr["items"][last]
        for k in range(1, min_hold + 1):
            f = last + k
            if f >= n:
                break
            tr["items"].setdefault(f, end_box)

    # フレームへ集約 + 拡大
    out = [[] for _ in range(n)]
    for tr in tracks:
        for f, box in tr["items"].items():
            if 0 <= f < n:
                x1, y1, x2, y2 = box[0], box[1], box[2], box[3]
                w = x2 - x1
                h = y2 - y1
                nx1 = x1 - w * dilate
                ny1 = y1 - h * dilate
                nx2 = x2 + w * dilate
                ny2 = y2 + h * dilate
                cf = box[4] if len(box) > 4 else 1.0
                out[f].append((nx1, ny1, nx2, ny2, cf))
    return out


def _stabilize_boxes(boxes_per_frame, cell, alpha=0.5):
    """box をグリッドスナップ + 時間方向 EMA で平滑化し、モザイクの「プルプル動く」AI tell を消す。

    検出 box は 1 フレームごとに座標が数 px ずれてモザイクが小刻みに震える（＝AI/自動処理と
    見抜かれる典型）。手順:
      1. 連続フレームで IoU>=0.2 の box を貪欲マッチして同一物として追跡する。
      2. 追跡できた box の座標を前フレームの平滑値と EMA（alpha=0.5）でブレンド＝連続移動化。
      3. 出力時に座標を cell の整数倍へグリッドスナップ（x1/y1 は floor・x2/y2 は ceil で
         被覆を縮めない）＝ブロック境界が毎フレーム揃い、実物のような段階移動になる。
    box の無いフレーム（空）はそのまま通し、追跡状態をリセットする（別カットの誤リンク防止）。
    EMA 状態はスナップ前の連続値で持ち、スナップは出力専用（平滑が段階でカクつかない）。

    戻り値: フレーム順の list（各要素はスナップ済み box の list）。
    """
    n = len(boxes_per_frame)
    if n == 0 or cell <= 0:
        return boxes_per_frame

    def _snap(sx1, sy1, sx2, sy2, cf):
        import math as _m
        gx1 = _m.floor(sx1 / cell) * cell
        gy1 = _m.floor(sy1 / cell) * cell
        gx2 = _m.ceil(sx2 / cell) * cell
        gy2 = _m.ceil(sy2 / cell) * cell
        return (float(gx1), float(gy1), float(gx2), float(gy2), cf)

    out = [[] for _ in range(n)]
    prev = []   # 前フレームの平滑済み box（スナップ前の連続値）
    for fi in range(n):
        cur = boxes_per_frame[fi]
        if not cur:
            out[fi] = []
            prev = []
            continue
        used = [False] * len(prev)
        new_state = []
        for cb in cur:
            best = -1
            best_iou = 0.2
            for pi, pb in enumerate(prev):
                if used[pi]:
                    continue
                v = _iou(cb, pb)
                if v >= best_iou:
                    best_iou = v
                    best = pi
            if best >= 0:
                used[best] = True
                pb = prev[best]
                sx1 = pb[0] + (cb[0] - pb[0]) * alpha
                sy1 = pb[1] + (cb[1] - pb[1]) * alpha
                sx2 = pb[2] + (cb[2] - pb[2]) * alpha
                sy2 = pb[3] + (cb[3] - pb[3]) * alpha
            else:
                sx1, sy1, sx2, sy2 = cb[0], cb[1], cb[2], cb[3]
            cf = cb[4] if len(cb) > 4 else 1.0
            new_state.append((sx1, sy1, sx2, sy2, cf))
        prev = new_state
        out[fi] = [_snap(*s) for s in new_state]
    return out


def _pixelate_region(frame, box, cell):
    """frame（numpy BGR）の box 領域をピクセレートする。境界クリップして in-place 更新。

    縮小(INTER_LINEAR)→拡大(INTER_NEAREST) の 2 段でブロックノイズ状のモザイクを作る。
    cell はブロックの目標画素数（大きいほど粗い）。
    """
    import cv2
    H, W = frame.shape[:2]
    x1 = max(0, int(round(box[0])))
    y1 = max(0, int(round(box[1])))
    x2 = min(W, int(round(box[2])))
    y2 = min(H, int(round(box[3])))
    if x2 <= x1 or y2 <= y1:
        return frame
    roi = frame[y1:y2, x1:x2]
    rh, rw = roi.shape[:2]
    sw = max(1, rw // cell)
    sh = max(1, rh // cell)
    small = cv2.resize(roi, (sw, sh), interpolation=cv2.INTER_LINEAR)
    pix = cv2.resize(small, (rw, rh), interpolation=cv2.INTER_NEAREST)
    frame[y1:y2, x1:x2] = pix
    return frame


def _mosaic_video(video_path, out_path, mode="detect_fixed", strict=False,
                  fixed_region=None, progress_cb=None):
    """動画にモザイクを掛けて out_path に書き出す（音声は元動画から再 mux）。

    mode:
      - "detect"       : 検出追従のみ
      - "detect_fixed" : 既定。検出追従 + 下部中央の固定領域を常時モザイク
      - "fixed"        : 固定領域のみ（検出しない・最速）
    strict=True で粗さを上げる（FANZA より厳しめ）。fixed_region は正規化 (x1,y1,x2,y2)。
    既定の固定領域 (0.30,0.55,0.70,1.00) は POV 立ちバック/騎乗位で局部が来る下部中央の帯。

    フロー: (detect 系) 検出→時間補間→全フレーム再走査でピクセレート→mp4v で一時書出し
    →ffmpeg で h264 再エンコード + 元動画音声を再 mux（音声なしでも `0?` で成功）→tmp 削除。
    戻り値 dict: {frames, detected_frames, interpolated_frames, cell, mode, out}
    """
    import cv2

    if fixed_region is None:
        fixed_region = (0.30, 0.55, 0.70, 1.00)
    do_detect = mode in ("detect", "detect_fixed")
    do_fixed = mode in ("fixed", "detect_fixed")

    raw_boxes = None
    filled = None
    if do_detect:
        raw_boxes = _detect_boxes(video_path, progress_cb=progress_cb)
        # strict は安全マージン（box 拡大率）を 0.15→0.20 に上げる（審査で弾かれた時用）
        filled = _temporal_fill(raw_boxes, dilate=(0.20 if strict else 0.15))

    cap = cv2.VideoCapture(video_path)
    W = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    H = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 0
    # FANZA 粗さ基準: 短辺を 56（strict は 50）で割ったブロックサイズ。最小 8px。
    # 長辺基準（旧 /100）だと縦動画でブロックが細かすぎ＝「不自然に精細なモザイク」の AI tell に
    # なるため、短辺基準で実物のモザイク相当の粗さにする。
    cell = max(8, int(round(min(W, H) / (50 if strict else 56))))

    # 検出 box をグリッドスナップ + 時間 EMA で安定化（モザイクの震え＝AI tell を消す）
    if do_detect and filled is not None:
        filled = _stabilize_boxes(filled, cell, alpha=0.5)

    # 固定領域（下部中央帯）。strict は縦横 +5% だけ外側へ広げて取りこぼしを防ぐ。
    _fr = list(fixed_region)
    if strict:
        _fr[0] = max(0.0, _fr[0] - 0.05); _fr[1] = max(0.0, _fr[1] - 0.05)
        _fr[2] = min(1.0, _fr[2] + 0.05); _fr[3] = min(1.0, _fr[3] + 0.05)
    fx1 = int(_fr[0] * W)
    fy1 = int(_fr[1] * H)
    fx2 = int(_fr[2] * W)
    fy2 = int(_fr[3] * H)

    tmp = out_path + ".tmp_mosaic.mp4"
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    vw = cv2.VideoWriter(tmp, fourcc, fps, (W, H))

    fi = 0
    last_bucket = -1
    detected_frames = 0
    interpolated_frames = 0

    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if do_detect and filled is not None and fi < len(filled):
            boxes = filled[fi]
            raw = raw_boxes[fi] if (raw_boxes is not None and fi < len(raw_boxes)) else []
            if raw:
                detected_frames += 1
            elif boxes:
                interpolated_frames += 1
            for box in boxes:
                _pixelate_region(frame, box, cell)
        if do_fixed:
            _pixelate_region(frame, (fx1, fy1, fx2, fy2), cell)
        vw.write(frame)
        fi += 1
        if progress_cb and total:
            pct = int(fi * 100 / total)
            if pct // 10 != last_bucket:
                last_bucket = pct // 10
                progress_cb(f"モザイク {pct}%")

    cap.release()
    vw.release()

    # h264 再エンコード + 元動画の音声を再 mux（音声なしでも -map 1:a:0? で成功）
    cmd = ["ffmpeg", "-y", "-i", tmp, "-i", video_path,
           "-map", "0:v:0", "-map", "1:a:0?",
           "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
           "-c:a", "copy", out_path]
    try:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        # フォールバック: 映像のみ再エンコード → それも失敗なら tmp をコピー
        try:
            subprocess.run(["ffmpeg", "-y", "-i", tmp,
                            "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", out_path],
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            shutil.copyfile(tmp, out_path)
    try:
        os.remove(tmp)
    except Exception:
        pass

    return {
        "frames": fi,
        "detected_frames": detected_frames,
        "interpolated_frames": interpolated_frames,
        "cell": cell,
        "mode": mode,
        "out": out_path,
    }


def _mosaic_qc(video_path, boxes_per_frame=None, sample_stride=8):
    """出荷前チェック: モザイク後の動画を再検出し、覆い漏れ疑いフレームを列挙する。

    モザイク済みなのに高 conf(>=0.5) で局部が検出されるフレーム = モザイクが局部を
    覆い切れていない疑い。sample_stride 間隔でサンプルして高速化する。
    引数 boxes_per_frame は将来拡張用（現状は再検出を優先）。
    戻り値: {checked_frames, suspect_frames:[frame_idx,...], ok:bool}
    """
    import cv2
    from ultralytics import YOLO

    models = [YOLO(_m) for _m in MOSAIC_MODELS]
    cap = cv2.VideoCapture(video_path)
    suspect = []
    checked = 0
    fi = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if fi % sample_stride == 0:
            checked += 1
            hit = False
            for model in models:
                preds = model(frame, conf=0.5, verbose=False)
                for r in preds:
                    b = getattr(r, "boxes", None)
                    if b is not None and len(b) > 0:
                        hit = True
                        break
                if hit:
                    break
            if hit:
                suspect.append(fi)
        fi += 1
    cap.release()
    return {"checked_frames": checked, "suspect_frames": suspect, "ok": len(suspect) == 0}





# ---- 以下は bot 部から移した Discord-free ヘルパー ----
def _h3_probe_duration(path):
    _r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                         "-of", "default=nw=1:nk=1", path], capture_output=True, text=True)
    try: return float((_r.stdout or "").strip())
    except Exception: return 0.0

def _h3_shrink_video(src, max_mb):
    # Discord 内でネイティブ再生させるため、上限に収まるビットレートで再エンコード。
    # 収められない（＝画質が崩壊する）なら None を返して URL 経路に委ねる。
    _dur = _h3_probe_duration(src)
    if _dur <= 0: return None
    _abr = 96000
    _vbr = int(max_mb * 1024 * 1024 * 8 * 0.90 / _dur) - _abr   # 10% はコンテナ/VBR のマージン
    if _vbr < 200000: return None
    _dst = os.path.splitext(src)[0] + f"_dc{int(max_mb)}m.mp4"
    _r = subprocess.run(["ffmpeg", "-y", "-i", src, "-c:v", "libx264", "-b:v", str(_vbr),
                         "-maxrate", str(int(_vbr * 1.2)), "-bufsize", str(int(_vbr * 2)),
                         "-preset", "veryfast", "-pix_fmt", "yuv420p",
                         "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", _dst],
                        capture_output=True, text=True)
    if _r.returncode != 0 or not os.path.exists(_dst): return None
    return _dst if os.path.getsize(_dst) <= max_mb * 1024 * 1024 else None

def _h3_preview_prompt(prompt, act, intensity, camera="fixed", tags=None, lane="fl2va"):
    # 実生成（_build_h3_i2v_wf 等）と同じ引数で _build_r2v_prompt を呼ぶ = 実際に投入される
    # 構造化プロンプトそのもの。act="none" は _h3_resolve_act(None ...) と同じ None に変換する。
    _ak = None if (not act or act == "none") else act
    return _build_r2v_prompt(prompt, tags or [], camera, act=_ak, intensity=intensity, lane=lane)

_H3_LORA_STACK_PATH = _H3_ROOT + '/lora_stack.json'


def _h3_lora_stack_load():
    try:
        with open(_H3_LORA_STACK_PATH, encoding='utf-8') as _f:
            _d = json.load(_f)
        return {'fl2va': list(_d.get('fl2va') or []), 'r2v': list(_d.get('r2v') or [])}
    except Exception:
        return {'fl2va': [], 'r2v': []}


_h3_lora_stack = _h3_lora_stack_load()


def _h3_lora_stack_save():
    try:
        _tmp = _H3_LORA_STACK_PATH + f'.{os.getpid()}.tmp'
        with open(_tmp, 'w', encoding='utf-8') as _f:
            json.dump(_h3_lora_stack, _f, ensure_ascii=False, indent=1)
        os.replace(_tmp, _H3_LORA_STACK_PATH)
    except Exception as _e:
        print(f'[lora] スタックの保存に失敗: {_e}')


def _h3_lora_files():
    """models/loras 配下の .safetensors を相対パスで列挙する。"""
    _root = f'{COMFY_DIR}/models/loras'
    _out = []
    for _dp, _dn, _fn in os.walk(_root):
        for _f in _fn:
            if _f.endswith('.safetensors'):
                _rel = os.path.relpath(os.path.join(_dp, _f), _root).replace(os.sep, '/')
                _out.append(_rel)
    return sorted(_out)


def _h3_lora_meta(file_rel):
    """カタログに載っていれば lane / trigger / 推奨 strength を返す。"""
    _b = os.path.basename(file_rel).lower()
    for _c in (globals().get('H3_LORA_CATALOG') or []):
        if os.path.basename(_c.get('file', '')).lower() == _b:
            return _c
    return {}


def _h3_lora_lane_of(file_rel):
    """ファイル名から経路を推定する（カタログ優先）。判別できなければ 'any'。"""
    _m = _h3_lora_meta(file_rel)
    if _m.get('lane'):
        return _m['lane']
    _b = os.path.basename(file_rel).lower()
    if 'ref2v' in _b or 'r2v' in _b:
        return 'r2v'
    if 'fl2v' in _b or 'i2v' in _b or 't2v' in _b:
        return 'fl2va'
    return 'any'


def _h3_lora_candidates(lane):
    """その経路で使ってよい LoRA だけを返す（混用は作者が明確に禁じている）。"""
    _out = []
    for _f in _h3_lora_files():
        _l = _h3_lora_lane_of(_f)
        if _l in (lane, 'any', 'both'):
            _out.append(_f)
    return _out


