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

md("""# SYNBAI Route B 検証ノート — LTX2.3 V2V（Wan動画に音声＋長尺）

「Wan2.2＋LTX2.3・音声同時・自然な動き・長尺」を **Route B**（Wan で動き → LTX2.3 V2V で音声付与/延長）で実現する検証ノート。
**LTX2.3 V2V 側**（RuneXX/LTX-2.3-Workflows の本物の WF）を A100 でネイティブ実行検証する。

## Route B の流れ
1. **Stage1（動き）= Wan2.2 / DaSiWa** … 既存（hybrid / video_studio / 参考フォルダの DaSiWa）で**無音の自然な動きクリップ**を作る。→ そのmp4を ComfyUI の `input/` に置く。
2. **Stage2（音声）= Foley V2V** … この無音動画に LTX2.3 が音/SFX/環境音を生成。**低デノイズ(0.85→0)で元の動きを保持**。
3. **Stage3（長尺）= Extend_Multi V2V** … クリップを連続延長（4セグ・オーバーラップ合成）。
4. 任意: **CustomAudio**(参照音声で声駆動＋ID-LoRA で顔同一)・**JustTalk**(SAM3 マスク口パク)・**JustDub**(多言語リップダブ)。

このノートは LTX2.3 V2V スタックを立てて、上記 WF を UI で実行検証する。**Wan 側(DaSiWa)はこのノートに含めない**（既存で作った無音mp4を入力にする）。

## 手順
1. **A100 GPU**。8188 ポート排他（他 ComfyUI ノートを止める）。
2. cell1→2→3→4→5 を順に実行。cell4 末尾の env スモークテストと cell5 の presence チェックを確認。
3. cell5 で出る `*.lhr.life` URL を開く。
4. ComfyUI の `input/` に **Wan で作った無音mp4** を置く（UI の VHS_LoadVideo で選択）。
5. **Foley** WF を開く → 不足ノード/モデルを確認 → 入力動画を選んで Queue → **動きが保持され音が付くか**を確認。
6. 良ければ **Extend_Multi**（長尺）、**CustomAudio/JustTalk**（声/口パク）を順に検証。

✅ **2026-07-02: WF 7 本のパスと全モデルの repo/ファイル名を HF 実 API + WF widget 実測で確定済み**（confirm 解消）。
⚠️ 残る注意 2 点: ① **WF6 JustTalk の SAM3 重み（`facebook/sam3`）だけは gated** — HF でアクセス承認 + Colab Secrets に `HF_TOKEN` が必要（無ければ WF6 のみ不可、他 6 本は token 不要）。② UNET は WF ごとに 3 バリアント（distilled=WF1-4,6 / dev=WF5 / distilled-1.1=WF7、各 ~23-25GB）— cell1 のフラグで dev/1.1 を opt-in。
""")

md("""## 構成インベントリ（解析で確定）

### WF（cell4 が RuneXX/LTX-2.3-Workflows から HF DL＝login不要）
- `V2V_Foley_Add_Sound` … ⭐無音動画に音/SFX（vocoder で音声 decode）。動き保持。
- `V2V_Extend_Multi_long`（525ノード=4セグ連結, `ImageBatchExtendWithOverlap`）… ⭐長尺。
- `V2V_Extend_base` / `V2V_Extend_lastframe` … 1セグ延長 / 最終フレーム継続。
- `CustomAudio_ID-LoRA` … `LTXVReferenceAudio`(参照音声で声駆動)+`MelBandRoFormer`(声分離)+ID-LoRA `TalkVid-3K`(顔同一)。
- `V2V_JustTalk_lipsync` … `SAM3Segment`+`LTXVPreprocessMasks`(顔/口マスク誘導の口パク)、声はプロンプト合成。
- `V2V_JustDubIt_lipdub` … IC-LoRA `lipdub-0.9` で多言語リップダブ。

### LTX2.3 アセット（2026-07-02 に HF 実 API + WF widget 実測で全確定・Kijai split 方式）
- UNET 3 バリアント（各 ~23-25GB、`Kijai/LTX2.3_comfy` の `diffusion_models/`）: **distilled**=WF1-4,6（必須）/ **dev**=WF5 CustomAudio（opt-in `INSTALL_UNET_DEV`）/ **distilled-1.1**=WF7 JustDub（opt-in `INSTALL_UNET_D11`）
- text: `gemma_3_12B_it_fp8_scaled.safetensors`（Comfy-Org/ltx-2, 13.2GB）+ `ltx-2.3_text_projection_bf16.safetensors`（2.3GB、**WF6 用に `text_encoders/VIDEO/LTX/LTX-2/` にも 2 個目を配置**）
- VAE: repo 実ファイルは `LTX23_video/audio_vae_bf16.safetensors`（**_KJ なし**）→ widget の **_KJ 名にリネーム配置**
- LoRA: `distilled-lora-384`（7.6GB、WF5 のみ active 0.6・他 bypassed）、ID-LoRA `TalkVid-3K`（Comfy-Org/ltx-2.3）、IC-LoRA `lipdub-0.9`（**専用 repo `Lightricks/LTX-2.3-22b-IC-LoRA-LipDub`**、WF7 用）
- upscaler: `ltx-2.3-spatial-upscaler-x2-1.1.safetensors`（996MB → `latent_upscale_models/`）
- preview: `taeltx2_3.safetensors`（**Kijai/LTX2.3_comfy の vae/ から取得**、`vae/vae_approx/` + WF7 用に `vae/` 直下の 2 箇所配置）
- MelBandRoFormer 声分離（WF5）: `Kijai/MelBandRoFormer_comfy` :: `MelBandRoformer_fp16.safetensors`（456MB → **`diffusion_models/MelBandRoformer/`**＝ローダーが diffusion_models を列挙）
- ~~音声 vocoder `ltx-av-step-1751000_vocoder_24K`~~ **削除**（HF に存在せず・7 WF のどれも参照しない。音声 decode は audio VAE で完結）

### カスタムノードパック
ComfyUI-LTXVideo / ComfyUI-KJNodes / ComfyUI-VideoHelperSuite / rgthree-comfy ＋ **ComfyUI-RMBG**(`1038lab/ComfyUI-RMBG`＝WF6 JustTalk の `SAM3Segment` 実提供パック。WF ノードの cnr_id=comfyui-rmbg で確定、2026-07-02。重み `facebook/sam3` は gated=HF_TOKEN 要) ＋ **ComfyUI-MelBandRoFormer**(CustomAudio、kijai) ＋ ComfyUI-GGUF(任意・WF の GGUF ローダーは全て unlinked＝低VRAM代替)

### WF別の操作チートシート（入力ノードと主要チューニング widget）

| WF | 入力ノード | 主要チューニング widget（id・既定値） |
|---|---|---|
| WF1 Foley | `VHS_LoadVideoFFmpeg` id=711 | MAX PIXEL=497(960) / EXTEND sec=211(5) / FPS=214(24) |
| WF2 Extend_Multi | `VHS_LoadVideo` id=319 | MAX PIXEL=497(832) / 各セグ EXTEND sec=4233,4574,4680(15) / SEED=4207,4568,4674 |
| WF3 Extend_base | `VHS_LoadVideo` id=319 | EXTEND sec=211(10) |
| WF4 Extend_lastframe | `VHS_LoadVideo` id=319 + `LoadImage` id=4683 | EXTEND sec=211(15) |
| WF5 CustomAudio | `LoadImage` id=269 + `LoadAudio` id=276 | WIDTH,HEIGHT=434,435(960x544) / LENGTH sec=432(10) / TrimAudio=478(5s) |
| WF6 JustTalk | `VHS_LoadVideoFFmpeg` id=774 | MAX PIXEL=497(659)。要 RMBG + HF_TOKEN(`facebook/sam3` gated) |
| WF7 JustDub | `VHS_LoadVideoFFmpeg` id=840 | MAX SIZE=846(960) / MAX LENGTH sec=5334(15)。**要 `INSTALL_UNET_D11=True`**（distilled-1.1 UNET + lipdub IC-LoRA） |

### 正直な注意
- Foley/Extend は低デノイズでも **LTX が再描画**＝Wan の動きは「ほぼ」保持だが**ルック/色が LTX 寄り**になる。
- 声: Foley=環境音/SFX、JustTalk=**プロンプト合成声（台詞品質弱）**、CustomAudio=**参照音声駆動（クリーン台詞はここに良wavを渡す）**。
- Extend_Multi(525ノード)は重い（A100前提）。
- **RuneXX WF の widget は Windows `\\` 区切り** → cell3 が DL 後に `/` へ自動正規化（しないと Linux で `Value not in list`）。
- **WF6 に作者残骸 `ANIMATEDIFF\\v3_sd15_adapter.ckpt`（LTX2LoraLoaderAdvanced、linked）** → cell3 が自動 bypass。
- **SAM3 重み（facebook/sam3）は gated** — WF6 を使うなら HF アクセス承認 + Colab Secrets `HF_TOKEN`（`SAM3Segment` ノードは `1038lab/ComfyUI-RMBG` パックが提供）。
- **未導入パック由来ノードは cell3 が自動 bypass**（`NormalizeAudioLoudness`=WanVideoWrapper 由来 / `easy showAnything`=easy-use 由来）— どちらも live 経路に影響なし。
- **WF7 JustDub は既定フラグ OFF**（`INSTALL_UNET_D11=False`）— 使う時だけ cell1 で `INSTALL_UNET_D11=True` に変更して cell4 を再実行（distilled-1.1 UNET + lipdub IC-LoRA を DL）。
""")

C1 = '''# === cell1: 設定 + ノード/モデル/WF 宣言 ===
DRIVE_KIND        = "mydrive"
SHARED_DRIVE_NAME = ""
PROJECT_DIR       = "synbai/ltx_v2v"

if DRIVE_KIND == "shareddrive":
    DRIVE_BASE = f"/content/drive/Shareddrives/{SHARED_DRIVE_NAME}/{PROJECT_DIR}"
else:
    DRIVE_BASE = f"/content/drive/MyDrive/{PROJECT_DIR}"

ROOT          = "/content/synbai_ltx_v2v"
COMFY_DIR     = f"{ROOT}/ComfyUI"
COMFY_PORT    = 8188
OUTPUT_BASE   = f"{DRIVE_BASE}/outputs"
MODELS_CACHE  = f"{DRIVE_BASE}/models_cache"

# 既存ノートのモデルキャッシュ（同名ファイル再利用でDL削減）
REUSE_CACHE_DIRS = [
    "/content/drive/MyDrive/synbai/ltx_hakase/models_cache",
    "/content/drive/MyDrive/synbai/video_hybrid/models_cache",
]

DOWNLOAD_MODELS = True   # False で env スモークだけ先に確認

# --- カスタムノードパック ---
CUSTOM_NODES = [
    ("ComfyUI-LTXVideo",          "https://github.com/Lightricks/ComfyUI-LTXVideo.git"),
    ("ComfyUI-KJNodes",           "https://github.com/kijai/ComfyUI-KJNodes.git"),
    ("ComfyUI-VideoHelperSuite",  "https://github.com/Kosinkadink/ComfyUI-VideoHelperSuite.git"),
    ("rgthree-comfy",             "https://github.com/rgthree/rgthree-comfy.git"),
    ("ComfyUI-GGUF",              "https://github.com/city96/ComfyUI-GGUF.git"),
    # SAM3Segment（JustTalk WF6 の口マスク）の実提供パック（WF ノードの cnr_id=comfyui-rmbg で確定、2026-07-02。
    # 旧候補 PozzettiAndrea/ComfyUI-SAM3 は別実装＝使わない）。重み facebook/sam3 は gated（HF_TOKEN 要）。
    ("ComfyUI-RMBG",             "https://github.com/1038lab/ComfyUI-RMBG.git"),
    # MelBandRoFormer（CustomAudio の声分離）。repo 実在確認済み（2026-07-02、kijai）。
    ("ComfyUI-MelBandRoFormer",   "https://github.com/kijai/ComfyUI-MelBandRoFormer.git"),
]

# --- RuneXX WF（HF resolve URL → ComfyUI/user/default/workflows へ DL）---
RUNEXX_BASE = "https://huggingface.co/RuneXX/LTX-2.3-Workflows/resolve/main/"
WORKFLOWS = [
    ("Video-2-Video/LTX-2.3_-_V2V_Foley_Add_Sound_To_Any_Video.json", "V2V_Foley_Add_Sound.json"),
    ("Video-2-Video/Extend-Any-Video/LTX-2.3_-_V2V_Extend_Any_Video_Multi-Extend_long_video.json", "V2V_Extend_Multi_long.json"),
    ("Video-2-Video/Extend-Any-Video/LTX-2.3_-_V2V_Extend_Any_Video.json", "V2V_Extend_base.json"),
    ("Video-2-Video/Extend-Any-Video/LTX-2.3_-_V2V_Extend_Any_Video_towards_Last-Frame-image.json", "V2V_Extend_lastframe.json"),
    ("Custom-Audio/LTX-2.3_-_I2V_T2V_Basic_ID-Lora_reference_audio.json", "CustomAudio_ID-LoRA.json"),
    ("Video-2-Video/Just-Talk_add_voice_to_silent_video/LTX-2.3_-_V2V_Just_Talk_prompt_lipsynced-voice_to_any_video_Sam3.json", "V2V_JustTalk_lipsync.json"),
    ("Video-2-Video/LTX-2.3_-_V2V_Just-Dub-It_multilanguage_dubbing_IC-Lora-LipDub.json", "V2V_JustDubIt_lipdub.json"),
]

# --- UNET バリアント opt-in（各 ~23-25GB。3 本全部で UNET だけ ~72GB になるため WF 用途で選ぶ）---
INSTALL_UNET_DEV = True    # WF5 CustomAudio（参照音声で声駆動 + ID-LoRA）が dev UNET を使用
INSTALL_UNET_D11 = False   # WF7 JustDub（多言語リップダブ）が distilled-1.1 UNET を使用（lipdub IC-LoRA も連動）

# --- モデル: repo_id / repo_file / dest(= WF ローダー widget の正確な相対パス) ---
# 2026-07-02 に HF 実 API + WF widget 実測で全件確定（confirm 解消）。dest は WF widget 値どおり。
# extra_dests = 同一ファイルを複数パスから参照する WF 対応（cell4 がコピー配置）。
MODELS = [
    # UNET distilled（WF1-4,6 共通・必須）23.5GB
    {"repo_id": "Kijai/LTX2.3_comfy", "repo_file": "diffusion_models/ltx-2.3-22b-distilled_transformer_only_fp8_scaled.safetensors",
     "dest": "diffusion_models/LTXVideo/v2/ltx-2.3-22b-distilled_transformer_only_fp8_scaled.safetensors"},
    # UNET dev（WF5 CustomAudio 用）23.5GB
    {"repo_id": "Kijai/LTX2.3_comfy", "repo_file": "diffusion_models/ltx-2.3-22b-dev_transformer_only_fp8_scaled.safetensors",
     "dest": "diffusion_models/LTXVideo/v2/ltx-2.3-22b-dev_transformer_only_fp8_scaled.safetensors",
     "enabled": INSTALL_UNET_DEV},
    # UNET distilled-1.1（WF7 JustDub 用）25.2GB
    {"repo_id": "Kijai/LTX2.3_comfy", "repo_file": "diffusion_models/ltx-2.3-22b-distilled-1.1_transformer_only_fp8_scaled.safetensors",
     "dest": "diffusion_models/LTXVideo/v2/ltx-2.3-22b-distilled-1.1_transformer_only_fp8_scaled.safetensors",
     "enabled": INSTALL_UNET_D11},
    # text encoder（gemma fp8）13.2GB
    {"repo_id": "Comfy-Org/ltx-2", "repo_file": "split_files/text_encoders/gemma_3_12B_it_fp8_scaled.safetensors",
     "dest": "text_encoders/gemma_3_12B_it_fp8_scaled.safetensors"},
    # text projection 2.3GB（WF6 の LTXAVTextEncoderLoader は VIDEO/LTX/LTX-2/ サブパスを参照 → 2 箇所配置）
    {"repo_id": "Kijai/LTX2.3_comfy", "repo_file": "text_encoders/ltx-2.3_text_projection_bf16.safetensors",
     "dest": "text_encoders/ltx-2.3_text_projection_bf16.safetensors",
     "extra_dests": ["text_encoders/VIDEO/LTX/LTX-2/ltx-2.3_text_projection_bf16.safetensors"]},
    # video / audio VAE（repo 実ファイルは _KJ なし → widget の _KJ 名にリネーム配置）1.45GB / 365MB
    {"repo_id": "Kijai/LTX2.3_comfy", "repo_file": "vae/LTX23_video_vae_bf16.safetensors",
     "dest": "vae/LTX23_video_vae_bf16_KJ.safetensors"},
    {"repo_id": "Kijai/LTX2.3_comfy", "repo_file": "vae/LTX23_audio_vae_bf16.safetensors",
     "dest": "vae/LTX23_audio_vae_bf16_KJ.safetensors"},
    # preview tiny VAE 23MB（VAELoader は vae/ を再帰列挙 → vae/vae_approx/ 配置。WF7 は vae/ 直下も参照）
    {"repo_id": "Kijai/LTX2.3_comfy", "repo_file": "vae/taeltx2_3.safetensors",
     "dest": "vae/vae_approx/taeltx2_3.safetensors",
     "extra_dests": ["vae/taeltx2_3.safetensors"]},
    # distilled LoRA 384（WF5 のみ active 0.6、他 WF は bypassed）7.6GB
    {"repo_id": "Lightricks/LTX-2.3", "repo_file": "ltx-2.3-22b-distilled-lora-384.safetensors",
     "dest": "loras/LTX/LTX-2/ltx-2.3-22b-distilled-lora-384.safetensors"},
    # ID-LoRA TalkVid-3K（WF5）1.2GB
    {"repo_id": "Comfy-Org/ltx-2.3", "repo_file": "split_files/loras/ltx-2.3-id-lora-talkvid-3k.safetensors",
     "dest": "loras/LTX/LTX-2/ID-Lora/LTX-2.3-ID-LoRA-TalkVid-3K.safetensors"},
    # IC-LoRA lipdub 0.9（WF7、専用 repo）2.5GB — D11 UNET と連動
    {"repo_id": "Lightricks/LTX-2.3-22b-IC-LoRA-LipDub", "repo_file": "ltx-2.3-22b-ic-lora-lipdub-0.9.safetensors",
     "dest": "loras/LTX/LTX-2/IC-Lora/ltx-2.3-22b-ic-lora-lipdub-0.9.safetensors",
     "enabled": INSTALL_UNET_D11},
    # spatial upscaler 1.1 → latent_upscale_models 996MB
    {"repo_id": "Lightricks/LTX-2.3", "repo_file": "ltx-2.3-spatial-upscaler-x2-1.1.safetensors",
     "dest": "latent_upscale_models/ltx-2.3-spatial-upscaler-x2-1.1.safetensors"},
    # MelBandRoFormer 声分離（WF5。ローダーは diffusion_models/ を列挙）456MB
    {"repo_id": "Kijai/MelBandRoFormer_comfy", "repo_file": "MelBandRoformer_fp16.safetensors",
     "dest": "diffusion_models/MelBandRoformer/MelBandRoformer_fp16.safetensors"},
]
MODELS = [m for m in MODELS if m.get("enabled", True)]

print("Drive:  ", DRIVE_BASE)
print("ComfyUI:", COMFY_DIR)
print(f"node packs: {len(CUSTOM_NODES)} / models: {len(MODELS)} (dev UNET={'ON' if INSTALL_UNET_DEV else 'OFF'}, 1.1 UNET={'ON' if INSTALL_UNET_D11 else 'OFF'}) / workflows: {len(WORKFLOWS)}")
print("※ 全モデル repo/ファイル名は 2026-07-02 に HF 実 API で確定済み。SAM3(facebook/sam3, WF6) のみ gated=HF_TOKEN 必要。")
'''
# Colab / RunPod 両対応: IS_COLAB / _secret（COMPAT_DRIVE が cell2 で参照する）を先頭に定義
C1 = COMPAT_SECRETS + "\n\n" + C1
code(C1)

C2 = '''# === cell2: GPU確認 + Drive マウント ===
import os, subprocess, sys

print("Checking GPU...")
try:
    _r = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
                        capture_output=True, text=True, timeout=10)
    if _r.returncode == 0 and _r.stdout.strip():
        _name, _mem = [x.strip() for x in _r.stdout.strip().split(",")]
        _gb = int(_mem) // 1024
        print(f"  GPU: {_name} ({_gb} GB)")
        if _gb >= 39:
            print("  OK: A100-class。LTX2.3 22B distilled fp8 + V2V 多段に十分。")
        elif _gb >= 22:
            print("  WARNING: 低VRAM。distilled fp8 なら可だが Extend_Multi(525) は OOM しやすい。")
        else:
            print("  WARNING: VRAM 不足。A100 推奨。")
    else:
        print("  WARNING: GPU info not available")
except Exception as _e:
    print(f"  WARNING: GPU check failed: {_e}")

from google.colab import drive
drive.mount("/content/drive")
os.makedirs(DRIVE_BASE, exist_ok=True)
os.makedirs(ROOT, exist_ok=True)

# SAM3(facebook/sam3, gated) 用に HF_TOKEN を環境へ（任意。無ければ WF6 JustTalk のみ不可、他 6 本は token 不要）
_tok = _secret("HF_TOKEN")
if _tok:
    os.environ["HF_TOKEN"] = _tok
    os.environ["HUGGING_FACE_HUB_TOKEN"] = _tok
    print("HF_TOKEN を環境に設定（SAM3 gated DL 可）")
else:
    print("HF_TOKEN 未設定（WF6 JustTalk の SAM3 重み DL は不可。他 WF は影響なし）")

print("\\ncell2 完了。cell3 でノードと WF を揃えます。")
'''
# Colab / RunPod 両対応: drive.mount を COMPAT_DRIVE（rclone 橋渡し）に置換
C2 = _repl_once(
    C2,
    'from google.colab import drive\ndrive.mount("/content/drive")',
    COMPAT_DRIVE,
    'v2v setup cell2 drive.mount')
code(C2)

code('''# === cell3: ComfyUI(HEAD) + Manager + ノードパック clone + 依存 + RuneXX WF DL + env スモーク ===
import os, subprocess, sys, shutil, urllib.request, urllib.parse

def _run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)

print("apt: ffmpeg...")
_apt_r = _run(["apt-get", "install", "-y", "-q", "ffmpeg"])
if _apt_r.returncode != 0:
    # RunPod 等はイメージの apt 索引が空のことがある → update してリトライ
    _run(["apt-get", "-qq", "update"])
    _run(["apt-get", "install", "-y", "-q", "ffmpeg"])

if not os.path.exists(f"{COMFY_DIR}/main.py"):
    print("Cloning ComfyUI (HEAD)...")
    subprocess.run(["git", "clone", "--depth=1", "https://github.com/comfyanonymous/ComfyUI.git", COMFY_DIR], check=True)
else:
    _run(["git", "-C", COMFY_DIR, "pull", "--ff-only"])
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-r", f"{COMFY_DIR}/requirements.txt", "--break-system-packages"], check=True)

_mgr = f"{COMFY_DIR}/custom_nodes/ComfyUI-Manager"
if not os.path.exists(_mgr):
    _run(["git", "clone", "--depth=1", "https://github.com/ltdrdata/ComfyUI-Manager.git", _mgr])
    if os.path.exists(f"{_mgr}/requirements.txt"):
        _run([sys.executable, "-m", "pip", "install", "-q", "-r", f"{_mgr}/requirements.txt", "--break-system-packages"])

_cn_dir = f"{COMFY_DIR}/custom_nodes"
os.makedirs(_cn_dir, exist_ok=True)
_results = []
for _name, _url in CUSTOM_NODES:
    _dst = f"{_cn_dir}/{_name}"
    _note = ""; _clone_ok = True
    if not os.path.exists(_dst):
        print(f"\\n[clone] {_name} ...")
        _r = _run(["git", "clone", "--depth=1", _url, _dst])
        _clone_ok = (_r.returncode == 0)
        if not _clone_ok:
            _note = (_r.stderr or _r.stdout)[-200:]
    else:
        print(f"\\n[skip-clone] {_name} (exists)")
        _run(["git", "-C", _dst, "pull", "--ff-only"])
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

# RuneXX WF を HF から DL（login不要）
_wfdir = f"{COMFY_DIR}/user/default/workflows"
os.makedirs(_wfdir, exist_ok=True)
print("\\n[workflows] RuneXX WF を HF から DL...")
for _path, _localname in WORKFLOWS:
    _url = RUNEXX_BASE + urllib.parse.quote(_path)
    _out = f"{_wfdir}/{_localname}"
    if os.path.exists(_out) and os.path.getsize(_out) > 0:
        print(f"  [skip] {_localname}"); continue
    try:
        urllib.request.urlretrieve(_url, _out)
        print(f"  OK   {_localname}  ({os.path.getsize(_out)//1024} KB)")
    except Exception as _e:
        print(f"  FAIL {_localname}  {str(_e)[:120]}")

# --- WF パッチ（2026-07-02）---
# ① RuneXX WF の widget モデルパスは Windows バックスラッシュ区切り → Linux の folder_paths 列挙(/) と
#    不一致で "Value not in list" になるため / に正規化する。
# ② WF6 JustTalk に作者残骸 LTX2LoraLoaderAdvanced（widget=ANIMATEDIFF\\v3_sd15_adapter.ckpt、linked）
#    が残っており実行時エラー源 → ANIMATEDIFF 参照ノードを bypass(mode=4)。
# ③ 未導入パック由来ノード（_BYPASS_TYPES）を type ベースで bypass(mode=4)。NormalizeAudioLoudness
#    (WF2/3/4、WanVideoWrapper 由来・音量正規化 skip は無害) と easy showAnything(WF1/3/7、easy-use 由来・
#    デバッグ表示のみ)。SAM3Segment(WF6) は RMBG パックで導入するので bypass しない。
import json as _json
_MODEL_EXTS = (".safetensors", ".ckpt", ".gguf", ".pt", ".sft")
# 未導入パック由来ノードの bypass（NormalizeAudioLoudness=WanVideoWrapper 由来・音量正規化 skip は無害 /
# easy showAnything=easy-use 由来・デバッグ表示のみ）。bypass は UI 実行で合法（missing-type でも mode 先読みで除外）。
_BYPASS_TYPES = {"NormalizeAudioLoudness", "easy showAnything"}
def _norm_widget_paths(_nodes):
    _n = 0
    for _nd in _nodes:
        if _nd.get("type") in _BYPASS_TYPES and _nd.get("mode") != 4:
            _nd["mode"] = 4; _n += 1
        _wv = _nd.get("widgets_values")
        if isinstance(_wv, list):
            for _i, _v in enumerate(_wv):
                if isinstance(_v, str) and "\\\\" in _v and _v.lower().endswith(_MODEL_EXTS):
                    _wv[_i] = _v.replace("\\\\", "/"); _n += 1
            if any(isinstance(_v, str) and "ANIMATEDIFF" in _v.upper() for _v in _wv):
                if _nd.get("mode") != 4:
                    _nd["mode"] = 4; _n += 1
        elif isinstance(_wv, dict):
            for _k, _v in list(_wv.items()):
                if isinstance(_v, str) and "\\\\" in _v and _v.lower().endswith(_MODEL_EXTS):
                    _wv[_k] = _v.replace("\\\\", "/"); _n += 1
    return _n
print("\\n[patch] WF widget パス正規化(\\\\→/) + ANIMATEDIFF 残骸 bypass + 未導入パックノード bypass...")
for _path, _localname in WORKFLOWS:
    _out = f"{_wfdir}/{_localname}"
    if not (os.path.exists(_out) and os.path.getsize(_out) > 0):
        continue
    try:
        with open(_out, encoding="utf-8") as _f:
            _wf = _json.load(_f)
        _cnt = _norm_widget_paths(_wf.get("nodes", []))
        for _sg in ((_wf.get("definitions") or {}).get("subgraphs") or []):
            _cnt += _norm_widget_paths(_sg.get("nodes", []))
        if _cnt:
            with open(_out, "w", encoding="utf-8") as _f:
                _json.dump(_wf, _f, ensure_ascii=False)
            print(f"  [patch] {_localname}: {_cnt} 箇所")
        else:
            print(f"  [clean] {_localname}")
    except Exception as _e:
        print(f"  [patch-fail] {_localname}: {str(_e)[:100]}")

# env スモークテスト（依存衝突の早期検出）
print("\\n" + "=" * 60); print("env スモークテスト"); print("=" * 60)
for _m in ["torch", "torchvision", "numpy", "transformers", "soundfile", "librosa"]:
    _c = _run([sys.executable, "-c", f"import {_m}; print(getattr({_m},'__version__',''))"])
    print(f"  {'OK ' if _c.returncode==0 else 'FAIL'}  import {_m}  {(_c.stdout or _c.stderr).strip()[:50]}")

print("\\n" + "=" * 60); print("ノードパック サマリ"); print("=" * 60)
_fail = []
for _name, _c, _q, _note in _results:
    print(f"  {'OK ' if (_c and _q) else 'FAIL'}  {_name}")
    if not (_c and _q):
        _fail.append((_name, _note))
if _fail:
    print("\\n⚠️ 失敗パック（UI で赤ノードの原因）:")
    for _name, _note in _fail:
        print(f"   - {_name}: {_note[:160]}")
    print("   SAM3/MelBandRoFormer の repo は環境で異なる場合あり。UI の Manager で代替を探すか cell1 の URL を修正。")
else:
    print("\\n✅ 全ノードパック OK。cell4 でモデルDL。")
''')

C4 = '''# === cell4: モデル事前DL（LTX2.3 共通アセット）→ widget 正確パスへ配置 ===
import os, shutil, subprocess, sys

try:
    from huggingface_hub import hf_hub_download
except Exception:
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "huggingface_hub", "--break-system-packages"], check=True)
    from huggingface_hub import hf_hub_download

_models_root = f"{COMFY_DIR}/models"
os.makedirs(MODELS_CACHE, exist_ok=True)

def _reuse_lookup(basename):
    for _d in REUSE_CACHE_DIRS:
        if os.path.isdir(_d):
            for _root, _dirs, _files in os.walk(_d):
                if basename in _files and os.path.getsize(os.path.join(_root, basename)) > 0:
                    return os.path.join(_root, basename)
    return None

def _place_extras(entry, dest_abs):
    # extra_dests: 同一ファイルを複数の widget パスから参照する WF 対応（WF6 の text projection / WF7 の taeltx）
    for _x in entry.get("extra_dests", []):
        _xa = os.path.join(_models_root, _x)
        os.makedirs(os.path.dirname(_xa), exist_ok=True)
        if not (os.path.exists(_xa) and os.path.getsize(_xa) > 0):
            shutil.copy2(dest_abs, _xa)
            print(f"    [copy] {_x}")

def _fetch(entry):
    dest_rel = entry["dest"]
    dest_abs = os.path.join(_models_root, dest_rel)
    cache_abs = os.path.join(MODELS_CACHE, dest_rel)
    os.makedirs(os.path.dirname(dest_abs), exist_ok=True)
    os.makedirs(os.path.dirname(cache_abs), exist_ok=True)
    if os.path.exists(dest_abs) and os.path.getsize(dest_abs) > 0:
        print(f"  [skip] {dest_rel}"); _place_extras(entry, dest_abs); return True
    if os.path.exists(cache_abs) and os.path.getsize(cache_abs) > 0:
        print(f"  [cache] {dest_rel}"); shutil.copy2(cache_abs, dest_abs); _place_extras(entry, dest_abs); return True
    # 再利用は repo_file の basename で検索（dest はリネーム済みの場合がある: _KJ 名等。
    # hakase/hybrid のキャッシュは元ファイル名で保存されているため repo_file 名が一致キー）
    _reuse = _reuse_lookup(os.path.basename(entry["repo_file"]))
    if _reuse:
        print(f"  [reuse] {dest_rel} <- {_reuse}")
        shutil.copy2(_reuse, cache_abs); shutil.copy2(cache_abs, dest_abs); _place_extras(entry, dest_abs); return True
    print(f"  [dl] {entry['repo_id']} :: {entry['repo_file']}")
    _stage = os.path.join(MODELS_CACHE, ".hf_stage"); os.makedirs(_stage, exist_ok=True)
    try:
        _dl = hf_hub_download(repo_id=entry["repo_id"], filename=entry["repo_file"], local_dir=_stage)
        if os.path.exists(cache_abs): os.remove(cache_abs)
        try: shutil.move(_dl, cache_abs)
        except Exception: shutil.copy2(_dl, cache_abs)
        shutil.copy2(cache_abs, dest_abs); _place_extras(entry, dest_abs); return True
    except Exception as _e:
        print(f"     FAIL: {str(_e)[:160]}")
        return False

if not DOWNLOAD_MODELS:
    print("DOWNLOAD_MODELS=False。モデルDL skip。")
else:
    print("=" * 60); print(f"モデルDL（{len(MODELS)}）"); print("=" * 60)
    _ng = []
    for _e in MODELS:
        if not _fetch(_e):
            _ng.append(_e["dest"])
    print("\\n" + "=" * 60); print("presence チェック"); print("=" * 60)
    for _e in MODELS:
        for _d in [_e["dest"]] + list(_e.get("extra_dests", [])):
            _abs = os.path.join(_models_root, _d)
            if os.path.exists(_abs) and os.path.getsize(_abs) > 0:
                print(f"  OK   {_d}  ({os.path.getsize(_abs)/(1024**3):.2f} GB)")
            else:
                print(f"  MISS {_d}")
    if _ng:
        print("\\n⚠️ DL失敗:", len(_ng), "件。ネットワーク/HF 側の一時要因なら再実行。恒常的なら repo tree を確認して cell1 修正。")
    else:
        print("\\n✅ モデル配置完了。cell5 で起動。")

# RunPod: DL 後は Drive へ自動反映されない（rclone ミラーはローカル実体のため）。
# MODELS_CACHE を単発 push（--ignore-existing、重量級なので既存分は再送しない）。
if not IS_COLAB and DOWNLOAD_MODELS and DRIVE_KIND == "mydrive":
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

code('''# === cell5: ComfyUI 起動 + /object_info preflight + localhost.run ===
import subprocess, sys, threading, time, socket, re, queue, json, urllib.request

LOG_PATH = "/content/comfyui_ltx_v2v.log"
for _pat in [f"{COMFY_DIR}/main.py", f"python.*ComfyUI/main.py.*--port.*{COMFY_PORT}"]:
    subprocess.run(["pkill", "-f", _pat], check=False)
time.sleep(1.5)

import os as _os
_os.makedirs(OUTPUT_BASE, exist_ok=True)
_os.makedirs(f"{COMFY_DIR}/input", exist_ok=True)
_args = [sys.executable, f"{COMFY_DIR}/main.py", "--listen", "0.0.0.0", "--port", str(COMFY_PORT),
         "--enable-cors-header", "*", "--output-directory", OUTPUT_BASE]
print(f"[setup] 出力(Drive): {OUTPUT_BASE}")
print(f"[setup] 入力動画は {COMFY_DIR}/input に置く（Wan/DaSiWa で作った無音mp4）")
_logf = open(LOG_PATH, "w", encoding="utf-8", buffering=1)
comfy_proc = subprocess.Popen(_args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                              bufsize=1, cwd=COMFY_DIR, start_new_session=True)

def _pump():
    for line in comfy_proc.stdout:
        _logf.write(line); print(f"[comfy] {line.rstrip()}", flush=True)
    try: _logf.close()
    except Exception: pass
threading.Thread(target=_pump, daemon=True).start()

def _wait_port(port, timeout=300):
    start = time.time()
    while time.time() - start < timeout:
        if comfy_proc.poll() is not None:
            print(f"ComfyUI exited early: {comfy_proc.returncode}"); return False
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try: ok = s.connect_ex(("127.0.0.1", port)) == 0
        finally: s.close()
        if ok:
            print(f"Port {port} ready ({int(time.time()-start)}s)"); return True
        time.sleep(0.5)
    return False

if not _wait_port(COMFY_PORT):
    raise RuntimeError(f"ComfyUI did not open port {COMFY_PORT}. See {LOG_PATH}")

print("\\n[preflight] /object_info で主要ノード確認...")
try:
    with urllib.request.urlopen(f"http://127.0.0.1:{COMFY_PORT}/object_info", timeout=30) as _resp:
        _oi = json.load(_resp)
    for _w in ["VHS_LoadVideo", "VHS_LoadVideoFFmpeg", "LTXVConcatAVLatent", "LTXVSeparateAVLatent",
               "LTXVAudioVAEDecode", "ManualSigmas", "SamplerCustomAdvanced", "Power Lora Loader (rgthree)"]:
        print(f"   {'OK ' if _w in _oi else 'MISS'}  {_w}")
    for _kw in ["LTXV", "LTX2", "ImageBatchExtend", "SAM3", "MelBand", "ReferenceAudio", "PreprocessMasks", "ICLoRA", "ICLora"]:
        _hit = [k for k in _oi if _kw.lower() in k.lower()]
        if _hit:
            print(f"   ~  {_kw}: {_hit[:5]}")
    print("   ※ MISS は該当ノードパックの import 失敗。cell3 のサマリ/ログを確認。")
except Exception as _e:
    print(f"   preflight 取得失敗: {str(_e)[:160]}")

print("\\nOpening localhost.run tunnel...")
_tun = subprocess.Popen(["ssh", "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
     "-o", "ServerAliveInterval=60", "-o", "ExitOnForwardFailure=yes",
     "-R", f"80:localhost:{COMFY_PORT}", "nokey@localhost.run"],
    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
_ansi = re.compile(r"\\x1b\\[[0-9;]*[a-zA-Z]")
_url_re = re.compile(r"https://[a-z0-9-]+\\.lhr\\.life")
_q = queue.Queue()
def _pumptun():
    for raw in _tun.stdout: _q.put(raw)
threading.Thread(target=_pumptun, daemon=True).start()
_url = ""; _deadline = time.time() + 180
while time.time() < _deadline:
    try: line = _q.get(timeout=0.5)
    except queue.Empty: continue
    text = _ansi.sub("", line.rstrip())
    if not text: continue
    print(text, flush=True)
    m = _url_re.search(text)
    if m:
        _url = m.group(0)
        print("\\n" + "=" * 72)
        print(f"ComfyUI URL: {_url}")
        print("1) input/ に Wan(DaSiWa)で作った無音mp4 を置く")
        print("2) V2V_Foley を開く → VHS_LoadVideo で入力動画選択 → Queue → 動き保持＋音 を確認")
        print("3) 良ければ Extend_Multi(長尺) / CustomAudio(声+ID-LoRA) / JustTalk(口パク) を検証")
        print("=" * 72 + "\\n")
        break
if not _url:
    print("\\nWARNING: localhost.run URL を取得できませんでした。cell5 を再実行してください。")

print("ComfyUI 稼働中。Stop まで継続（Colab idle 切断防止）。")
try:
    comfy_proc.wait()
except KeyboardInterrupt:
    print("Stopped (ComfyUI はバックグラウンド継続)。")
''')

nb = {"cells": cells, "metadata": {"language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
with open("synbai_ltx_v2v_setup.ipynb", "w", encoding="utf-8") as f:
    json.dump(nb, f, ensure_ascii=False, indent=1)

nb2 = json.load(open("synbai_ltx_v2v_setup.ipynb", encoding="utf-8"))
for i, c in enumerate(nb2["cells"]):
    if c["cell_type"] == "code":
        ast.parse("".join(c["source"]))
print(f"OK: synbai_ltx_v2v_setup.ipynb ({len(nb2['cells'])} cells), all code cells ast.parse OK")
