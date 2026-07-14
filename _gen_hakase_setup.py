import json, ast

from _compat_block import COMPAT_SECRETS, COMPAT_DRIVE


def _repl_once(src, old, new, label):
    n = src.count(old)
    assert n == 1, f'[{label}] 置換対象が {n} 件（1 件期待）: {old[:70]!r}'
    return src.replace(old, new, 1)


cells = []
def md(s):
    cells.append({"cell_type": "markdown", "metadata": {}, "source": s.splitlines(keepends=True)})
def code(s):
    cells.append({"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": s.splitlines(keepends=True)})

md("""# SYNBAI LTX2.3 Hakase WF セットアップ（ネイティブ完全再現版）

参考ワークフロー（LTX23_OmniNFT_ID-LoRA_SI2V_3Pass_Qwen36VL_Hakase）を ComfyUI で**手押しゼロ**で動かすセットアップノート。
カスタムノード17パックを明示 git-clone し、必要モデル11個＋35B 非検閲VLM を事前DLするので、UI で参考WFを開けば「不足ノード0・不足モデル0」で Queue Prompt まで到達できる。

このノートは **モデル/ノードの導入・更新** 用（step ノート）。生成物はモデルを Drive cache に永続化し、ノードを bundle 化するので、日常運用は別の **Discord bridge (`synbai_discord_bridge_ltx_hakase.ipynb`)** がこれを復元して使う。

## 手順
1. **A100 GPU** に設定（LTX2.3 22B + Wan2.2 14B×2 + 35B VLM は VRAM/DL とも重い）
2. 参考WF の JSON を Drive の `MyDrive/synbai/ltx_hakase/` に置く（セル3が自動配置、無ければ UI にドラッグ）
3. セル1→2→3→4→5 を順に実行（モデルDLは数十GB＝時間がかかる。モデルは Drive cache に永続、ノードは bundle 化）
4. （任意・UI で動作確認したいとき）セル6 を実行 → 出る `*.lhr.life` URL を開く → 参考WF ロード → **不足ノード0・不足モデル0** を確認 → `LoadImage`/`LoadAudio` に画像と台詞音声 → Queue Prompt
5. 以降の日常運用は Discord bridge ノートを使う（このノートは bundle/モデル/ノードを更新したいときだけ再実行）

※ Manager の「Install Missing」手押しは不要（セル3が全部 clone 済み）。落ちたら `/content/comfyui_hakase.log` とセル3/4 のサマリで原因パック/モデルを特定する。
※ 品質修正（音声passthrough・字幕抑制）は cell1 の `AUDIO_PASSTHROUGH`/`SUPPRESS_SUBTITLES`（既定 True）で WF パッチに適用される。
""")

md("""## 参考WF の構成インベントリ（解析結果）

WF を解析した必要物（実機の不足リストと一致確認済み）。セル3 が17パック、セル4 が11モデル＋VLM を自動で揃える。

### 必要カスタムノード 17 パック（セル3 が git-clone + 依存install）
videohelpersuite / kjnodes / rgthree-comfy / custom-scripts(pysssss) / tinyterranodes(ttN×55) / easy-use / ComfyLiterals / comfy-audio-duration(要ffmpeg) / **ComfyUI-Whisper(lipsync ASR)** / Comfyroll / **alekpet(DeepTranslator)** / **layerstyle(重依存・最も壊れやすい)** / 10s-comfy-nodes(LTXTiledSampler=3Pass) / kaytool / skbundle / **model-downloader(HF Downloader)** / **llama-cpp_vllm(非検閲VLM・要CUDAビルド)**

※「不明なパック(2)」の正体は `Fast Groups Bypasser (rgthree)` ＝ rgthree-comfy を入れれば解決。GLSLShader は本WFに無し。

### 必要モデル 11 個 ＋ VLM 4ファイル（セル4 が `hf_hub_download` で配置）
- **LTX**: 10Eros_v1-fp8mixed_learned(29GB, checkpoint) / ltx-2.3-22b-distilled-lora-fro90_ceil72 / ltx-2.3-spatial-upscaler-x2-1.1 / LTX-2.3-OmniNFT-RL-Lora_bf16
- **Wan2.2 high/low = 🔞NSFW(非検閲)に差し替え**: `FX-FeiHou/wan2.2-Remix` の i2v fp8 v3.0（high/low 別ファイル、UNETLoader 互換）。`WAN_NSFW_REMIX=False` で公式検閲版に戻せる。+ t2v lightx2v 4step v1.1 high/low / wan_2.1_vae / umt5_xxl fp8
- **gemma**: gemma_3_12B_it_fp8_scaled
- **VLM(35B active + 9B alt = 4ファイル)**: 35B `Qwen3.6-35B-A3B-Uncensored.IQ4_NL.gguf`(~20GB)+mmproj.f16 / 9B `Qwen3.5-9B.Q8_0.gguf`+mmproj-BF16 → `models/LLM/`（loader×3 が両方参照＝両方必須）

⚠️ ローダーの widget が `split_files/...` プレフィックス付きのため、その**正確な相対パス**に配置する（セル4 が対応済み）。Wan NSFW 差し替え時はセル4 が WF の UNETLoader widget も Remix 名に書換。
⚠️ Remix は lightning 込み＝WF の lightx2v LoRA と二重適用になり得る。動きが過加速/破綻したら LoraLoaderModelOnly(850/851) strength を下げる。
⚠️ 総DLは ~75GB。既存 `synbai/video_hybrid/models_cache/` に同名があれば再利用してDL削減。
""")

C1 = '''# === セル1: 設定 + カスタムノード/モデル宣言 ===
DRIVE_KIND        = "mydrive"           # mydrive | shareddrive | custom
SHARED_DRIVE_NAME = ""
PROJECT_DIR       = "synbai/ltx_hakase"

if DRIVE_KIND == "shareddrive":
    DRIVE_BASE = f"/content/drive/Shareddrives/{SHARED_DRIVE_NAME}/{PROJECT_DIR}"
else:
    DRIVE_BASE = f"/content/drive/MyDrive/{PROJECT_DIR}"

HAKASE_ROOT    = "/content/synbai_ltx_hakase"
COMFY_DIR      = f"{HAKASE_ROOT}/ComfyUI"
COMFY_PORT     = 8188
COMFYUI_COMMIT = "HEAD"
WF_NAME        = "LTX23_OmniNFT_ID-LoRA_SI2V_3Pass_Qwen36VL_Hakase.json"
# 生成物の保存先（Drive 永続）。未指定だと ComfyUI は VM の {COMFY_DIR}/output/ に出すため Drive から見えない。
OUTPUT_BASE    = f"{DRIVE_BASE}/outputs"
# モデルの Drive 永続キャッシュ。ここに DL→VM へ copy することで、Discord bridge が再DLせず復元できる。
MODELS_CACHE   = f"{DRIVE_BASE}/models_cache"
# bridge が復元するノード bundle 名（hybrid と同方式。models は除外）。
BUNDLE_NAME    = "ltx_hakase_bundle.tar.zst"
BUNDLE_PATH    = f"{DRIVE_BASE}/{BUNDLE_NAME}"

# 既存 hybrid のモデルキャッシュ（同名ファイルがあれば再利用してDL削減）
REUSE_CACHE_DIR = "/content/drive/MyDrive/synbai/video_hybrid/models_cache"

# VLM の GGUF を入れる（ユーザー選択=True）。False にすると VLM GGUF DL を skip（ノードは入るがモデルは赤表示）
# 参考WF には llama_cpp_model_loader が 3 個あり、35B(active) と 9B(alternative) の両方を参照する。
# 「不足モデル0」にするには両方の GGUF が必要（bypass されていても missing 検出に出る）。
INSTALL_VLM = True

# VLM の chat_handler: 参考WF は 'Qwen3.5' を指定するが、導入版 lihaoyun6/ComfyUI-llama-cpp_vlm の
# 選択肢は 'Qwen2.5-VL' までで 'Qwen3.5' が無く ComfyUI が "Value not in list" エラーを出す。
# Qwen3.x-VL は Qwen2.5-VL と同じ VL チャットフォーマット系なので互換。cell4 が WF の chat_handler を下記に書換。
VLM_CHAT_HANDLER = "Qwen2.5-VL"

# LayerStyle の起動時警告「Cannot import name 'guidedFilter' from 'cv2.ximgproc'」を消すかどうか。
# 原因: opencv-python と opencv-contrib-python の二重 install で前者が contrib(ximgproc) を shadow。
# 本WFの使用3ノード(PurgeVRAM/BooleanOperatorV2/ImageScaleByAspectRatio V2)は guidedFilter 不使用＝**無害**。
# True にすると cell4 が opencv 系を全アンインストール→opencv-contrib-python-headless を入れ直す（Colab の他 cv2
# 利用に波及し得るため既定 False）。警告が気になる/将来 mask edge 系ノードを使う場合のみ True。
FIX_LAYERSTYLE_OPENCV = False

# 品質修正（2026-06-11）: WF パッチで適用。
# AUDIO_PASSTHROUGH=True → 最終 VHS(8094/8199) の音声を LTX 生成音声から入力 LoadAudio(779) に繋ぎ替え。
#   LTX 再合成の日本語のぎこちなさ・雑音を解消（lipsync は入力音声に同期済みなので維持）。False で本家どおり。
# SUPPRESS_SUBTITLES=True → 本編下部の焼き込み字幕対策。negative(840) 強化 + VLM system prompt(7623/7898) に
#   反字幕/反セリフ override を追記（「対話を引用符で囲む」指示由来の字幕生成を打ち消す）。
#   ※audio-conditioned LTX の字幕癖は強く完全除去は保証外。
# AUDIO_PASSTHROUGH=False 既定（2026-06-11 実機）: True は LTX ネイティブ口パク（動画は LTX 生成音声に同期）を
#   壊すため OFF。入力台詞をそのまま使いたい場合のみ True（口パクズレと引き換え）。
AUDIO_PASSTHROUGH = False
SUPPRESS_SUBTITLES = True

# --- カスタムノード 17 パック: (clone 先フォルダ名, GitHub URL) ---
CUSTOM_NODES = [
    ("ComfyUI-VideoHelperSuite",      "https://github.com/Kosinkadink/ComfyUI-VideoHelperSuite.git"),
    ("ComfyUI-KJNodes",               "https://github.com/kijai/ComfyUI-KJNodes.git"),
    ("rgthree-comfy",                 "https://github.com/rgthree/rgthree-comfy.git"),
    ("ComfyUI-Custom-Scripts",        "https://github.com/pythongosssss/ComfyUI-Custom-Scripts.git"),
    ("ComfyUI_tinyterraNodes",        "https://github.com/TinyTerra/ComfyUI_tinyterraNodes.git"),
    ("ComfyUI-Easy-Use",              "https://github.com/yolain/ComfyUI-Easy-Use.git"),
    ("ComfyLiterals",                 "https://github.com/M1kep/ComfyLiterals.git"),
    ("comfy-audio-duration",          "https://github.com/scofano/comfy-audio-duration.git"),
    ("ComfyUI-Whisper",               "https://github.com/yuvraj108c/ComfyUI-Whisper.git"),
    ("ComfyUI_Comfyroll_CustomNodes", "https://github.com/Suzie1/ComfyUI_Comfyroll_CustomNodes.git"),
    ("ComfyUI_Custom_Nodes_AlekPet",  "https://github.com/AlekPet/ComfyUI_Custom_Nodes_AlekPet.git"),
    ("ComfyUI_LayerStyle",            "https://github.com/chflame163/ComfyUI_LayerStyle.git"),
    ("10S-Comfy-nodes",               "https://github.com/TenStrip/10S-Comfy-nodes.git"),
    ("kaytool",                       "https://github.com/kk8bit/kaytool.git"),
    ("ComfyUI_SKBundle",              "https://github.com/SKBv0/ComfyUI_SKBundle.git"),
    ("comfyui-model-downloader",      "https://github.com/ciri/comfyui-model-downloader.git"),
    ("ComfyUI-llama-cpp_vlm",         "https://github.com/lihaoyun6/ComfyUI-llama-cpp_vlm.git"),
    # Discord bridge が WF を UI→API 変換するための converter（/workflow/convert）。bundle に含めるため setup でも clone。
    ("comfyui-workflow-to-api-converter-endpoint", "https://github.com/SethRobinson/comfyui-workflow-to-api-converter-endpoint.git"),
]

# --- Wan 2.2 high/low noise を NSFW(非検閲)モデルに差し替え ---
# True = FX-FeiHou/wan2.2-Remix の NSFW i2v fp8(e4m3fn) v3.0（high/low 別ファイル、UNETLoader 互換）。
# False = 公式 Comfy-Org repackaged（検閲版）。
# True のとき cell4 が WF の UNETLoader widget(847=high/846=low) を Remix 名に自動書換（UI で 0 missing・名前も表示）。
# 注意: Remix は lightning(高速化) 込み。WF の lightx2v 4step LoRA と二重適用になり得る。動きが過加速/破綻したら
#       LoraLoaderModelOnly(850/851) の strength を下げる（既定 1.0 → 0.5 等）。
WAN_NSFW_REMIX = True
if WAN_NSFW_REMIX:
    _WAN_MODELS = [
        {"repo_id": "FX-FeiHou/wan2.2-Remix",
         "repo_file": "NSFW/Wan2.2_Remix_NSFW_i2v_14b_high_lighting_fp8_e4m3fn_v3.0.safetensors",
         "dest": "diffusion_models/Wan2.2_Remix_NSFW_i2v_14b_high_lighting_fp8_e4m3fn_v3.0.safetensors",
         "wf_replace": "split_files/diffusion_models/wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors",
         "wf_to": "Wan2.2_Remix_NSFW_i2v_14b_high_lighting_fp8_e4m3fn_v3.0.safetensors"},
        {"repo_id": "FX-FeiHou/wan2.2-Remix",
         "repo_file": "NSFW/Wan2.2_Remix_NSFW_i2v_14b_low_lighting_fp8_e4m3fn_v3.0.safetensors",
         "dest": "diffusion_models/Wan2.2_Remix_NSFW_i2v_14b_low_lighting_fp8_e4m3fn_v3.0.safetensors",
         "wf_replace": "split_files/diffusion_models/wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors",
         "wf_to": "Wan2.2_Remix_NSFW_i2v_14b_low_lighting_fp8_e4m3fn_v3.0.safetensors"},
    ]
else:
    _WAN_MODELS = [
        {"repo_id": "Comfy-Org/Wan_2.2_ComfyUI_Repackaged",
         "repo_file": "split_files/diffusion_models/wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors",
         "dest": "diffusion_models/split_files/diffusion_models/wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors"},
        {"repo_id": "Comfy-Org/Wan_2.2_ComfyUI_Repackaged",
         "repo_file": "split_files/diffusion_models/wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors",
         "dest": "diffusion_models/split_files/diffusion_models/wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors"},
    ]

# --- モデル一覧: repo_id / repo 内パス / dest(= models/ 配下の正確な相対パス) ---
# dest は参考WF のローダー widget の値（split_files/ プレフィックス含む）に厳密一致させる。
MODELS = _WAN_MODELS + [
    {"repo_id": "Comfy-Org/Wan_2.2_ComfyUI_Repackaged",
     "repo_file": "split_files/vae/wan_2.1_vae.safetensors",
     "dest": "vae/split_files/vae/wan_2.1_vae.safetensors"},
    {"repo_id": "Comfy-Org/Wan_2.1_ComfyUI_repackaged",
     "repo_file": "split_files/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors",
     "dest": "text_encoders/split_files/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors"},
    {"repo_id": "Comfy-Org/ltx-2",
     "repo_file": "split_files/text_encoders/gemma_3_12B_it_fp8_scaled.safetensors",
     "dest": "text_encoders/split_files/text_encoders/gemma_3_12B_it_fp8_scaled.safetensors"},
    {"repo_id": "Comfy-Org/Wan_2.2_ComfyUI_Repackaged",
     "repo_file": "split_files/loras/wan2.2_t2v_lightx2v_4steps_lora_v1.1_high_noise.safetensors",
     "dest": "loras/split_files/loras/wan2.2_t2v_lightx2v_4steps_lora_v1.1_high_noise.safetensors"},
    {"repo_id": "Comfy-Org/Wan_2.2_ComfyUI_Repackaged",
     "repo_file": "split_files/loras/wan2.2_t2v_lightx2v_4steps_lora_v1.1_low_noise.safetensors",
     "dest": "loras/split_files/loras/wan2.2_t2v_lightx2v_4steps_lora_v1.1_low_noise.safetensors"},
    {"repo_id": "Kijai/LTX2.3_comfy",
     "repo_file": "loras/LTX-2.3-OmniNFT-RL-Lora_bf16.safetensors",
     "dest": "loras/loras/LTX-2.3-OmniNFT-RL-Lora_bf16.safetensors"},
    {"repo_id": "TenStrip/LTX2.3_Distilled_Lora_1.1_Experiments",
     "repo_file": "ltx-2.3-22b-distilled-lora-fro90_ceil72.safetensors",
     "dest": "loras/ltx-2.3-22b-distilled-lora-fro90_ceil72.safetensors"},
    {"repo_id": "TenStrip/LTX2.3-10Eros",
     "repo_file": "10Eros_v1-fp8mixed_learned.safetensors",
     "dest": "checkpoints/10Eros_v1-fp8mixed_learned.safetensors"},
    {"repo_id": "Lightricks/LTX-2.3",
     "repo_file": "ltx-2.3-spatial-upscaler-x2-1.1.safetensors",
     "dest": "latent_upscale_models/ltx-2.3-spatial-upscaler-x2-1.1.safetensors"},
]

# --- VLM: llama_cpp_model_loader(×3) が参照する全 GGUF + mmproj → models/LLM/ ---
# dest は loader widget の値に厳密一致させる（例: 9B は repo 側 dash 名だが widget は dot 名 → dest は dot）。
VLM_MODELS = [
    # 35B（active, node 7858/7905）
    {"repo_id": "LuffyTheFox/Qwen3.6-35B-A3B-Uncensored-Wasserstein-GGUF",
     "repo_file": "Qwen3.6-35B-A3B-Uncensored.IQ4_NL.gguf",
     "dest": "LLM/Qwen3.6-35B-A3B-Uncensored.IQ4_NL.gguf"},
    {"repo_id": "LuffyTheFox/Qwen3.6-35B-A3B-Uncensored-Wasserstein-GGUF",
     "repo_file": "mmproj-Qwen3.6-35B-A3B-Uncensored.f16.gguf",
     "dest": "LLM/mmproj-Qwen3.6-35B-A3B-Uncensored.f16.gguf"},
    # 9B（alternative, node 7621）。repo は dash 名 → dest は widget の dot 名で配置
    {"repo_id": "unsloth/Qwen3.5-9B-GGUF",
     "repo_file": "Qwen3.5-9B-Q8_0.gguf",
     "dest": "LLM/Qwen3.5-9B.Q8_0.gguf"},
    {"repo_id": "unsloth/Qwen3.5-9B-GGUF",
     "repo_file": "mmproj-BF16.gguf",
     "dest": "LLM/mmproj-BF16.gguf"},
]

print("Drive:  ", DRIVE_BASE)
print("ComfyUI:", COMFY_DIR)
print("WF:     ", WF_NAME)
print(f"custom nodes: {len(CUSTOM_NODES)} packs / models: {len(MODELS)} + VLM {('ON(' + str(len(VLM_MODELS)) + ' files: 35B+9B)') if INSTALL_VLM else 'OFF'}")
'''
# Colab / RunPod 両対応: IS_COLAB / _secret（COMPAT_DRIVE が cell2 で参照する）を先頭に定義
C1 = COMPAT_SECRETS + "\n\n" + C1
code(C1)

C2 = '''# === セル2: GPU確認 + Drive マウント ===
import os, subprocess, sys, shutil

print("Checking GPU...")
try:
    _r = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
                        capture_output=True, text=True, timeout=10)
    if _r.returncode == 0 and _r.stdout.strip():
        _name, _mem = [x.strip() for x in _r.stdout.strip().split(",")]
        _gb = int(_mem) // 1024
        print(f"  GPU: {_name} ({_gb} GB)")
        if _gb >= 39:
            print("  OK: A100-class. 参考WF(LTX22B+Wan14Bx2+35B VLM)に十分。")
        elif _gb >= 22:
            print("  WARNING: 低VRAM。35B VLM + LTX22B は OOM しやすい。VLM を小GGUF にするか bypass 推奨。")
        else:
            print("  WARNING: VRAM 不足。A100 推奨。")
    else:
        print("  WARNING: GPU info not available")
except Exception as _e:
    print(f"  WARNING: GPU check failed: {_e}")

from google.colab import drive
drive.mount("/content/drive")
os.makedirs(DRIVE_BASE, exist_ok=True)
os.makedirs(HAKASE_ROOT, exist_ok=True)
print("\\nセル2 完了。セル3 でノードを揃えます。")
'''
# Colab / RunPod 両対応: drive.mount を COMPAT_DRIVE（rclone 橋渡し）に置換
C2 = _repl_once(
    C2,
    'from google.colab import drive\ndrive.mount("/content/drive")',
    COMPAT_DRIVE,
    'setup cell2 drive.mount')
code(C2)

code('''# === セル3: ComfyUI(HEAD) + Manager + カスタムノード17パック clone + 依存install ===
import os, subprocess, sys, shutil

def _run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)

# ffmpeg（comfy-audio-duration / VHS 用）
print("apt: ffmpeg...")
_apt_r = _run(["apt-get", "install", "-y", "-q", "ffmpeg"])
if _apt_r.returncode != 0:
    # RunPod 等はイメージの apt 索引が空のことがある → update してリトライ
    _run(["apt-get", "-qq", "update"])
    _run(["apt-get", "install", "-y", "-q", "ffmpeg"])

# ComfyUI 本体（HEAD）
if not os.path.exists(f"{COMFY_DIR}/main.py"):
    print("Cloning ComfyUI (HEAD)...")
    subprocess.run(["git", "clone", "--depth=1", "https://github.com/comfyanonymous/ComfyUI.git", COMFY_DIR], check=True)
else:
    print("ComfyUI exists; pulling...")
    _run(["git", "-C", COMFY_DIR, "pull", "--ff-only"])

print("Installing ComfyUI requirements...")
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-r", f"{COMFY_DIR}/requirements.txt", "--break-system-packages"], check=True)

# ComfyUI-Manager（参考用。手押しはしないが UI のモデル管理に便利）
_mgr = f"{COMFY_DIR}/custom_nodes/ComfyUI-Manager"
if not os.path.exists(_mgr):
    print("Cloning ComfyUI-Manager...")
    _run(["git", "clone", "--depth=1", "https://github.com/ltdrdata/ComfyUI-Manager.git", _mgr])
    if os.path.exists(f"{_mgr}/requirements.txt"):
        _run([sys.executable, "-m", "pip", "install", "-q", "-r", f"{_mgr}/requirements.txt", "--break-system-packages"])

# カスタムノード 17 パック
_cn_dir = f"{COMFY_DIR}/custom_nodes"
os.makedirs(_cn_dir, exist_ok=True)
_results = []  # (name, clone_ok, reqs_ok, note)
for _name, _url in CUSTOM_NODES:
    _dst = f"{_cn_dir}/{_name}"
    _note = ""
    _clone_ok = True
    if not os.path.exists(_dst):
        print(f"\\n[clone] {_name} ...")
        _r = _run(["git", "clone", "--depth=1", _url, _dst])
        _clone_ok = (_r.returncode == 0)
        if not _clone_ok:
            _note = (_r.stderr or _r.stdout)[-200:]
    else:
        print(f"\\n[skip-clone] {_name} (exists)")
        _run(["git", "-C", _dst, "pull", "--ff-only"])
    # requirements（best-effort、失敗しても止めない）
    _reqs_ok = True
    _req = f"{_dst}/requirements.txt"
    if _clone_ok and os.path.exists(_req):
        print(f"[reqs] {_name} ...", end=" ", flush=True)
        _r = _run([sys.executable, "-m", "pip", "install", "-q", "-r", _req, "--break-system-packages"])
        _reqs_ok = (_r.returncode == 0)
        print("OK" if _reqs_ok else "FAIL")
        if not _reqs_ok:
            _note = (_r.stderr or _r.stdout)[-300:]
    _results.append((_name, _clone_ok, _reqs_ok, _note))

# 既知の追加依存（pack requirements は best-effort なので実行パス上の deps を明示再確認・冪等）:
#  - deep-translator: AlekPet DeepTranslator（日→英 prompt 翻訳、実行時ネットワーク要）
#  - openai-whisper / soundfile: ComfyUI-Whisper（lipsync タイミング。Apply Whisper が large-v3-turbo を
#    初回実行時 ~1.6GB を models/stt/whisper へ自動DL）
print("\\n[extra-deps] deep-translator / openai-whisper / soundfile...", end=" ", flush=True)
_r = _run([sys.executable, "-m", "pip", "install", "-q", "--break-system-packages",
           "deep-translator", "openai-whisper", "soundfile"])
print("OK" if _r.returncode == 0 else f"FAIL: {(_r.stderr or '')[-160:]}")

# LayerStyle の guidedFilter 警告除去（任意、既定 OFF）。使用3ノードには無害なので既定では触らない。
if globals().get("FIX_LAYERSTYLE_OPENCV", False):
    print("[opencv-fix] LayerStyle guidedFilter 用に opencv-contrib-python-headless へ統一...", end=" ", flush=True)
    _run([sys.executable, "-m", "pip", "uninstall", "-y", "-q",
          "opencv-python", "opencv-python-headless",
          "opencv-contrib-python", "opencv-contrib-python-headless"])
    _r = _run([sys.executable, "-m", "pip", "install", "-q", "--break-system-packages",
               "opencv-contrib-python-headless"])
    print("OK" if _r.returncode == 0 else f"FAIL: {(_r.stderr or '')[-160:]}")

# llama-cpp-python: VLM ノード(lihaoyun6/ComfyUI-llama-cpp_vlm)は **JamePeng フォーク** wheel が必須。
# 標準 abetlen 版だと実行時に "Llava15ChatHandler.__init__() got an unexpected keyword argument 'image_max_tokens'"
# で落ちる（JamePeng 版だけが image_max_tokens 等の拡張を持つ）。pack の requirements.txt がマーカー付きで
# 同 wheel を入れるが、確実化のため Colab(Linux/cu128) の該当 cp タグ wheel を明示 force-reinstall する。
# ※abetlen/ソースビルドで上書きしてはいけない（JamePeng 拡張が消えて image_max_tokens エラー再発）。
print("\\n[llama-cpp-python] JamePeng フォーク wheel 導入（VLM 用・image_max_tokens 対応）...")
_pytag = f"cp{sys.version_info.major}{sys.version_info.minor}"
_jp_url = ("https://github.com/JamePeng/llama-cpp-python/releases/download/"
           "v0.3.35-cu128-Basic-linux-20260406/"
           f"llama_cpp_python-0.3.35+cu128.basic-{_pytag}-{_pytag}-linux_x86_64.whl")
_llama_ok = False
print(f"  wheel: {_jp_url}")
_r = _run([sys.executable, "-m", "pip", "install", "--break-system-packages",
           "--force-reinstall", "--no-deps", "--no-cache-dir", _jp_url])
if _r.returncode == 0:
    _chk = _run([sys.executable, "-c", "import llama_cpp; print(llama_cpp.__version__)"])
    _llama_ok = (_chk.returncode == 0)
    print(f"  {'OK ' + _chk.stdout.strip() if _llama_ok else 'wheel 入ったが import 失敗: ' + (_chk.stderr or '')[-160:]}")
else:
    print(f"  明示 wheel install FAIL（{_pytag} の release 資産が無い等）: {(_r.stderr or _r.stdout or '')[-200:]}")
    print("  → pack の requirements.txt 経由で JamePeng 版が入っていれば動く。import 確認...")
    _chk = _run([sys.executable, "-c", "import llama_cpp; print(llama_cpp.__version__)"])
    _llama_ok = (_chk.returncode == 0)
    print("  import " + ("OK " + _chk.stdout.strip() if _llama_ok else "FAIL（VLM 実行時エラーの可能性）"))

# 参考WF を配置
_wfdir = f"{COMFY_DIR}/user/default/workflows"
os.makedirs(_wfdir, exist_ok=True)
_src = f"{DRIVE_BASE}/{WF_NAME}"
_wf_local = f"{_wfdir}/{WF_NAME}"
if os.path.exists(_src):
    shutil.copy2(_src, _wf_local)
    print(f"\\n参考WF を配置: {_wf_local}")
else:
    print(f"\\n参考WF が {_src} に見つかりません。UI に JSON をドラッグしてロードしてください。")

# WF を環境に合わせてパッチ（UI の 0 missing / バリデーションエラー回避）。top-level + 全 subgraph 定義を走査。
if os.path.exists(_wf_local):
    import json as _json
    _wf = _json.load(open(_wf_local, encoding="utf-8"))
    _node_lists = [_wf.get("nodes", [])]
    for _sg in _wf.get("definitions", {}).get("subgraphs", []):
        _node_lists.append(_sg.get("nodes", []))
    _all_nodes = [n for lst in _node_lists for n in lst]
    # 1) Wan NSFW(Remix) 差し替え: UNETLoader の widget[0] を Remix 名へ
    _patch_pairs = [(m["wf_replace"], m["wf_to"]) for m in MODELS if m.get("wf_replace") and m.get("wf_to")]
    _n_unet = 0
    for _nd in _all_nodes:
        if _nd.get("type") == "UNETLoader":
            _wv = _nd.get("widgets_values")
            if isinstance(_wv, list) and _wv:
                for _frm, _to in _patch_pairs:
                    if _wv[0] == _frm:
                        _wv[0] = _to
                        _n_unet += 1
    # 2) VLM: llama_cpp_model_loader の chat_handler(widget[2]) を導入版で有効な値へ
    #    WF の 'Qwen3.5' は導入版に無く "Value not in list" になる → VL 互換の VLM_CHAT_HANDLER に置換
    _n_vlm = 0
    for _nd in _all_nodes:
        if _nd.get("type") == "llama_cpp_model_loader":
            _wv = _nd.get("widgets_values")
            if isinstance(_wv, list) and len(_wv) >= 3 and _wv[2] in ("Qwen3.5", "Qwen3.6"):
                _wv[2] = VLM_CHAT_HANDLER
                _n_vlm += 1
    _byid_top = {n["id"]: n for n in _wf.get("nodes", [])}
    # 3) 音声 passthrough: 最終 VHS(8094/8199) の audio を LoadAudio(779) AUDIO 出力に繋ぎ替え（LTX 再合成音声を捨てる）
    _n_audio = 0
    if globals().get("AUDIO_PASSTHROUGH", True):
        _la = _byid_top.get(779)
        if _la is not None:
            _aslot = next((si for si, o in enumerate(_la.get("outputs", [])) if o.get("type") == "AUDIO"), 0)
            for _nid in (8094, 8199):
                _n = _byid_top.get(_nid)
                if not _n:
                    continue
                for _i in _n.get("inputs", []):
                    if _i.get("name") == "audio":
                        _old = _i.get("link")
                        if _old is not None:
                            _osrc = next(((L[1], L[2]) for L in _wf["links"] if isinstance(L, list) and L[0] == _old), None)
                            _wf["links"] = [L for L in _wf["links"] if not (isinstance(L, list) and L[0] == _old)]
                            if _osrc:
                                _sn = _byid_top.get(_osrc[0])
                                if _sn:
                                    for _o in _sn.get("outputs", []):
                                        if _o.get("links") and _old in _o["links"]:
                                            _o["links"].remove(_old)
                        _nlid = _wf.get("last_link_id", 0) + 1
                        _wf["last_link_id"] = _nlid
                        _dslot = _n["inputs"].index(_i)
                        _wf["links"].append([_nlid, 779, _aslot, _nid, _dslot, "AUDIO"])
                        _i["link"] = _nlid
                        _la["outputs"][_aslot].setdefault("links", []).append(_nlid)
                        _n_audio += 1
                _wv = _n.get("widgets_values")
                if isinstance(_wv, dict):
                    _wv["trim_to_audio"] = True
    # 4) 字幕根治（2026-06-11、博士WFを極力いじらない最小操作・bridge と同方式）
    #    字幕の真因 = 台詞テキストが LTX prompt に焼かれること。経路: 8055(セリフ)+8053(Whisper)
    #    →8054(JoinStrings)→8071.string2→7912→VLM→7927(LTX prompt)。8071 の string2 入力リンク(8054由来)
    #    を1本切るだけで台詞が prompt から消え字幕消滅。声/口パク(779→7960)・VLM 視覚プロンプトは無傷。
    #    ※ UI で 8054→8071 を再接続すれば博士の日本語緩和トグルは復活可能（link 切断は可逆）。
    _n_sub = 0
    if globals().get("SUPPRESS_SUBTITLES", True):
        _j8071 = _byid_top.get(8071)
        if _j8071 is not None:
            for _i in _j8071.get("inputs", []):
                if _i.get("name") == "string2" and _i.get("link") is not None:
                    _old = _i["link"]
                    _osrc = next(((L[1], L[2]) for L in _wf["links"] if isinstance(L, list) and L[0] == _old), None)
                    _wf["links"] = [L for L in _wf["links"] if not (isinstance(L, list) and L[0] == _old)]
                    if _osrc:
                        _sn = _byid_top.get(_osrc[0])
                        if _sn:
                            for _o in _sn.get("outputs", []):
                                if _o.get("links") and _old in _o["links"]: _o["links"].remove(_old)
                    _i["link"] = None
                    _n_sub += 1
    _json.dump(_wf, open(_wf_local, "w", encoding="utf-8"), ensure_ascii=False)
    print(f"[wf-patch] UNETLoader(NSFW)={_n_unet}/{len(_patch_pairs)}  chat_handler->'{VLM_CHAT_HANDLER}'={_n_vlm}  audio_passthrough={_n_audio}  subtitle_suppress={_n_sub}")
    if _patch_pairs and _n_unet < len(_patch_pairs):
        print("   ⚠️ UNETLoader 書換が期待未満（手動で Remix モデルを選択）")

# サマリ
print("\\n" + "=" * 60)
print("カスタムノード セットアップ サマリ")
print("=" * 60)
_fail = []
for _name, _c, _q, _note in _results:
    _flag = "OK " if (_c and _q) else "FAIL"
    if not (_c and _q):
        _fail.append((_name, _note))
    print(f"  {_flag}  {_name}")
print(f"  {'OK ' if _llama_ok else 'FAIL'}  llama-cpp-python (VLM ランタイム)")
if _fail or not _llama_ok:
    print("\\n⚠️ 失敗パック（UI で赤ノードの原因になり得る）:")
    for _name, _note in _fail:
        print(f"   - {_name}: {_note[:160]}")
    if not _llama_ok:
        print("   - llama-cpp-python: 手動で `CMAKE_ARGS=\\"-DGGML_CUDA=on\\" pip install llama-cpp-python --break-system-packages` を試すか、UI で VLM グループ(VLM Prompt)を bypass して手書きプロンプトで先に LTX/Wan を確認")
else:
    print("\\n✅ 全17パック + llama-cpp-python OK。セル4 でモデルをDLします。")
''')

C4 = '''# === セル4: モデル事前DL（11モデル + 35B VLM）→ ComfyUI/models/ の正確なパスに配置 ===
import os, shutil, subprocess, sys

# huggingface_hub を用意
try:
    from huggingface_hub import hf_hub_download
except Exception:
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "huggingface_hub", "--break-system-packages"], check=True)
    from huggingface_hub import hf_hub_download

_models_root = f"{COMFY_DIR}/models"
os.makedirs(MODELS_CACHE, exist_ok=True)

def _basename(p):
    return os.path.basename(p)

def _fetch(entry):
    # 方式: モデルは Drive cache(MODELS_CACHE) に永続DL→VM(ComfyUI/models) へ copy。
    # これで Discord bridge が MODELS_CACHE から再DLせず復元できる（hybrid と同パターン）。
    dest_rel = entry["dest"]
    dest_abs = os.path.join(_models_root, dest_rel)          # VM（ComfyUI が読む）
    cache_abs = os.path.join(MODELS_CACHE, dest_rel)         # Drive（bridge が再利用）
    os.makedirs(os.path.dirname(dest_abs), exist_ok=True)
    os.makedirs(os.path.dirname(cache_abs), exist_ok=True)
    if os.path.exists(dest_abs) and os.path.getsize(dest_abs) > 0:
        # VM にあるが Drive cache に無ければ cache にも残す
        if not (os.path.exists(cache_abs) and os.path.getsize(cache_abs) > 0):
            try: shutil.copy2(dest_abs, cache_abs)
            except Exception: pass
        print(f"  [skip] {dest_rel} (VM 存在)")
        return True, dest_abs
    # Drive cache にあれば VM へ copy
    if os.path.exists(cache_abs) and os.path.getsize(cache_abs) > 0:
        print(f"  [cache] {dest_rel}  <- MODELS_CACHE")
        shutil.copy2(cache_abs, dest_abs)
        return True, dest_abs
    # 既存 hybrid キャッシュに同名があれば再利用（Drive cache と VM 両方へ）
    _bn = _basename(dest_rel)
    if os.path.isdir(REUSE_CACHE_DIR):
        for _root, _dirs, _files in os.walk(REUSE_CACHE_DIR):
            if _bn in _files:
                _srcf = os.path.join(_root, _bn)
                if os.path.getsize(_srcf) > 0:
                    print(f"  [reuse] {dest_rel}  <- {_srcf}")
                    shutil.copy2(_srcf, cache_abs)
                    shutil.copy2(cache_abs, dest_abs)
                    return True, dest_abs
    # HF からDL（local_dir ステージング→move して Drive cache へ、その後 VM へ copy）
    print(f"  [dl] {entry['repo_id']} :: {entry['repo_file']}")
    _stage = os.path.join(MODELS_CACHE, ".hf_stage")
    os.makedirs(_stage, exist_ok=True)
    try:
        _dl = hf_hub_download(repo_id=entry["repo_id"], filename=entry["repo_file"], local_dir=_stage)
        try:
            if os.path.exists(cache_abs):
                os.remove(cache_abs)
            shutil.move(_dl, cache_abs)
        except Exception:
            shutil.copy2(_dl, cache_abs)
        shutil.copy2(cache_abs, dest_abs)
        return True, dest_abs
    except Exception as _e:
        print(f"     ✗ FAIL: {str(_e)[:200]}")
        return False, dest_abs

print("=" * 60)
print("モデルDL（11個）")
print("=" * 60)
_all = list(MODELS)
if INSTALL_VLM:
    _all += VLM_MODELS
    print("(VLM GGUF を含む: 35B Qwen3.6 IQ4_NL ~20GB + mmproj / 9B Qwen3.5 Q8_0 ~10GB + mmproj)")
_ng = []
for _e in _all:
    _ok, _abs = _fetch(_e)
    if not _ok:
        _ng.append(_e["dest"])

print("\\n" + "=" * 60)
print("presence チェック")
print("=" * 60)
for _e in _all:
    _abs = os.path.join(_models_root, _e["dest"])
    if os.path.exists(_abs) and os.path.getsize(_abs) > 0:
        _gb = os.path.getsize(_abs) / (1024 ** 3)
        print(f"  OK   {_e['dest']}  ({_gb:.2f} GB)")
    else:
        print(f"  MISS {_e['dest']}")
if _ng:
    print("\\n⚠️ DL失敗:")
    for _d in _ng:
        print(f"   - {_d}")
    print("   repo/ファイル名を確認するか、UI のモデルマネージャからDLしてください。")
else:
    print("\\n✅ 全モデル配置完了。セル5 で bundle 作成（bridge 用）、セル6 で ComfyUI を起動します。")

# RunPod: DL 後は Drive へ自動反映されない（rclone ミラーはローカル実体のため）。
# MODELS_CACHE を単発 push（--ignore-existing、重量級 ~75GB なので既存分は再送しない）。
if not IS_COLAB and DRIVE_KIND == "mydrive":
    _rr_p4 = _secret("RCLONE_REMOTE") or os.environ.get("RCLONE_REMOTE", "gdrive")
    _rel_p4 = DRIVE_BASE.replace("/content/drive/MyDrive/", "")
    print(f"\\n☁️  RunPod: models_cache を rclone push 中（{_rr_p4}:{_rel_p4}/models_cache）...")
    _push = subprocess.run(["rclone", "copy", MODELS_CACHE, f"{_rr_p4}:{_rel_p4}/models_cache",
                            "--ignore-existing", "--transfers", "4"], capture_output=True, text=True)
    if _push.returncode == 0:
        print("   ✅ push 完了")
    else:
        print(f"   ⚠️  push 失敗（手動で rclone copy してください）: {(_push.stderr or _push.stdout)[-300:]}")
'''
code(C4)

code('''# === セル5: bundle 作成（Discord bridge が復元する node bundle） ===
# ComfyUI + 17 カスタムノードを ltx_hakase_bundle.tar.zst にまとめて Drive へ（models は除外）。
# bridge はこれを展開 + Drive cache のモデルを copy して毎セ ~5 分で起動できる。
import os, subprocess, shutil

# zstd を用意（無ければ apt）
if shutil.which("zstd") is None:
    print("apt: zstd...")
    if subprocess.run(["apt-get", "install", "-y", "-q", "zstd"], check=False).returncode != 0:
        # RunPod 等はイメージの apt 索引が空のことがある → update してリトライ
        subprocess.run(["apt-get", "-qq", "update"], check=False)
        subprocess.run(["apt-get", "install", "-y", "-q", "zstd"], check=False)

os.makedirs(os.path.dirname(BUNDLE_PATH), exist_ok=True)
print(f"bundle 作成中: {BUNDLE_PATH}")
print("  （ComfyUI 本体 + custom_nodes を圧縮。models/output/input/.git は除外）")
_tar = subprocess.run([
    "tar",
    "--exclude=ComfyUI/models",
    "--exclude=ComfyUI/output",
    "--exclude=ComfyUI/input",
    "--exclude=ComfyUI/temp",
    "--exclude=.git",
    "--exclude=__pycache__",
    "-I", "zstd -T0 -10",
    "-cf", BUNDLE_PATH,
    "-C", HAKASE_ROOT, "ComfyUI",
], capture_output=True, text=True)
if _tar.returncode == 0 and os.path.exists(BUNDLE_PATH):
    _gb = os.path.getsize(BUNDLE_PATH) / (1024 ** 3)
    print(f"✅ bundle 作成完了: {BUNDLE_PATH} ({_gb:.2f} GB)")
    print(f"   モデルは Drive cache に永続: {MODELS_CACHE}")
    print("   → これで Discord bridge (synbai_discord_bridge_ltx_hakase.ipynb) が復元できます。")
else:
    print(f"⚠️ bundle 作成失敗: {(_tar.stderr or _tar.stdout)[-300:]}")
''')

code('''# === セル6: ComfyUI 起動 + localhost.run トンネル（UI で動作確認したいとき） ===
import subprocess, sys, threading, time, socket, re, queue

LOG_PATH = "/content/comfyui_hakase.log"
for _pat in [f"{COMFY_DIR}/main.py", f"python.*ComfyUI/main.py.*--port.*{COMFY_PORT}"]:
    subprocess.run(["pkill", "-f", _pat], check=False)
time.sleep(1.5)

import os as _os
_os.makedirs(OUTPUT_BASE, exist_ok=True)
_args = [sys.executable, f"{COMFY_DIR}/main.py",
         "--listen", "0.0.0.0", "--port", str(COMFY_PORT),
         "--enable-cors-header", "*",
         "--output-directory", OUTPUT_BASE]
print(f"[setup] 生成物の保存先(Drive): {OUTPUT_BASE}")
_logf = open(LOG_PATH, "w", encoding="utf-8", buffering=1)
# start_new_session=True で ComfyUI を別セッション(別プロセスグループ)で起動。
# これがないと cell の Stop(SIGINT) が子プロセスにも伝播し ComfyUI ごと止まる（2026-06-11 実証）。
# 別セッションなら Stop してもセルだけ止まり ComfyUI はバックグラウンド継続（ファイル確認や再キューが可能）。
comfy_proc = subprocess.Popen(_args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1, cwd=COMFY_DIR, start_new_session=True)

def _pump():
    for line in comfy_proc.stdout:
        _logf.write(line)
        print(f"[comfy] {line.rstrip()}", flush=True)
    try:
        _logf.close()
    except Exception:
        pass
threading.Thread(target=_pump, daemon=True).start()

def _wait_port(port, timeout=300):
    start = time.time()
    while time.time() - start < timeout:
        if comfy_proc.poll() is not None:
            print(f"ComfyUI exited early: {comfy_proc.returncode}")
            return False
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            ok = s.connect_ex(("127.0.0.1", port)) == 0
        finally:
            s.close()
        if ok:
            print(f"Port {port} ready ({int(time.time()-start)}s)")
            return True
        time.sleep(0.5)
    return False

if not _wait_port(COMFY_PORT):
    raise RuntimeError(f"ComfyUI did not open port {COMFY_PORT}. See {LOG_PATH}")

print("Opening localhost.run tunnel...")
_tun = subprocess.Popen(
    ["ssh", "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
     "-o", "ServerAliveInterval=60", "-o", "ExitOnForwardFailure=yes",
     "-R", f"80:localhost:{COMFY_PORT}", "nokey@localhost.run"],
    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
_ansi = re.compile(r"\\x1b\\[[0-9;]*[a-zA-Z]")
_url_re = re.compile(r"https://[a-z0-9-]+\\.lhr\\.life")
_q = queue.Queue()
def _pumptun():
    for raw in _tun.stdout:
        _q.put(raw)
threading.Thread(target=_pumptun, daemon=True).start()
_url = ""
_deadline = time.time() + 180
while time.time() < _deadline:
    try:
        line = _q.get(timeout=0.5)
    except queue.Empty:
        continue
    text = _ansi.sub("", line.rstrip())
    if not text:
        continue
    print(text, flush=True)
    m = _url_re.search(text)
    if m:
        _url = m.group(0)
        print("\\n" + "=" * 72)
        print(f"ComfyUI URL: {_url}")
        print("この URL を開く -> 参考WF ロード -> 不足ノード0/不足モデル0 を確認 -> 画像/音声セット -> Queue Prompt")
        print("=" * 72 + "\\n")
        break
if not _url:
    print("\\nWARNING: localhost.run URL を取得できませんでした。セル5 を再実行してください。")

print("ComfyUI 稼働中。Stop まで実行継続します（Colab idle 切断防止）。")
try:
    comfy_proc.wait()
except KeyboardInterrupt:
    print("Stopped (ComfyUI はバックグラウンド継続)。")
''')

nb = {"cells": cells, "metadata": {"language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
with open("synbai_ltx_hakase_setup.ipynb", "w", encoding="utf-8") as f:
    json.dump(nb, f, ensure_ascii=False, indent=1)

nb2 = json.load(open("synbai_ltx_hakase_setup.ipynb", encoding="utf-8"))
for i, c in enumerate(nb2["cells"]):
    if c["cell_type"] == "code":
        ast.parse("".join(c["source"]))
print(f"OK: synbai_ltx_hakase_setup.ipynb ({len(nb2['cells'])} cells), all code cells ast.parse OK")
