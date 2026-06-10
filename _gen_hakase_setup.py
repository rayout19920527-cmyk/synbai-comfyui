import json, ast

cells = []
def md(s):
    cells.append({"cell_type": "markdown", "metadata": {}, "source": s.splitlines(keepends=True)})
def code(s):
    cells.append({"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": s.splitlines(keepends=True)})

md("""# SYNBAI LTX2.3 Hakase WF セットアップ

参考ワークフロー（LTX23_OmniNFT_ID-LoRA_SI2V_3Pass_Qwen36VL_Hakase）を ComfyUI + ComfyUI-Manager で動かすためのセットアップノート。

## 手順
1. A100 GPU に設定（LTX2.3 + Wan2.2 + VLM は VRAM を使う）
2. 参考WF の JSON を Drive の MyDrive/synbai/ltx_hakase/ に置く（セル2が自動配置、無ければUIでドラッグ可）
3. セル1→2→3 を順に実行
4. セル3 が出す lhr.life URL をブラウザで開く（ComfyUI UI）
5. UI で参考WF をロード → Manager の Install Missing Custom Nodes で不足ノードを入れ、ComfyUI 再起動（セル3再実行）
6. WF内 HF Downloader ノードがモデルを自動DL → Queue Prompt で生成

※ VLM（Qwen3.6 非検閲）/ Whisper ASR は重いので、まずそのまま動かして動作確認。動いたら Discord bot 統合を行う。
""")

md("""## 参考WF の構成インベントリ（解析結果）

このノートは「本物の参考WF を ComfyUI でネイティブに動かす」探索用。WF を解析した必要物は以下。Manager と WF 内 Downloader が大半を自動解決するが、失敗時の手当て用に列挙する。

### 必要カスタムノード（Manager → Install Missing Custom Nodes）
| パッケージ | 提供ノード | 役割 |
|---|---|---|
| comfyui-videohelpersuite | VHS_VideoCombine / VHS_SelectImages | 動画結合・フレーム選択 |
| comfyui-kjnodes | ImageResizeKJv2 / AddLabel / GetImageSizeAndCount / JoinStrings / JoinStringMulti | 画像リサイズ・文字列結合 |
| rgthree-comfy | Seed / Fast Groups Bypasser | seed 管理・グループ bypass |
| comfyui-custom-scripts | ShowText\\|pysssss | テキスト表示 |
| comfyui_tinyterranodes | ttN text | プロンプト断片 |
| comfyui-easy-use | easy boolean | 分岐 |
| ComfyLiterals | Int | 定数 |
| comfy-audio-duration | Audio Duration | 音声長 → 動画フレーム数 |
| ComfyUI-Whisper | Apply Whisper | **lipsync 用 ASR**（音声から発話タイミング抽出） |
| llama-cpp_vllm | llama_cpp_model_loader | **非検閲 VLM**（Qwen3.6 等でプロンプト自動生成） |

※ LTXVAudioVAELoader / LTXAVTextEncoderLoader / LTXVReferenceAudio / LatentUpscaleModelLoader は WF properties 上 comfy-core。`COMFYUI_COMMIT=HEAD` の core に LTX2.3 ノードが含まれれば追加不要。Manager が「missing」と出した場合のみ **ComfyUI-LTXVideo** を導入する。

### 主なモデル（WF 内 Downloader/HF URL ノードが自動DL。手動なら models/ 配下へ）
- **LTX-2.3**: `ltx-2.3-22b-dev-fp8` / `10Eros_v1-fp8mixed_learned` / `ltx-2.3-22b-distilled-lora-384`(+`fro90_ceil72`) / `ltx-2.3-id-lora-talkvid-3k`(ID LoRA) / `ltx-2.3-spatial-upscaler-x2-1.1`(x2 アップスケーラ) / `loras/LTX-2.3-OmniNFT-RL-Lora_bf16`
- **Wan 2.2**: `wan2.2_i2v_high/low_noise_14B_fp8_scaled` + `wan2.2_i2v_lightx2v_4steps_lora_v1_high/low_noise` + `wan_2.1_vae` + `umt5_xxl_fp8_e4m3fn_scaled`
- **gemma text encoder**: `gemma_3_12B_it_fp8_scaled`(or fp4_mixed)
- **VLM GGUF（いずれか1つ + 対応 mmproj）**: `Qwen3.6-35B-A3B-Uncensored.*` / `Qwen3.5-9B-Uncensored-*` / `gemma-4-31B-it-uncensored` 等（記事の博士が用途で選択。VRAM 余裕なければ 9B 量子化）

### Colab 特有の注意
- **llama-cpp_vllm は要注意**: `llama-cpp-python` の CUDA ビルドが必要で Colab の自動 install は失敗しがち。失敗時は `CMAKE_ARGS=\"-DGGML_CUDA=on\" pip install llama-cpp-python` を手動実行。動かなければ VLM サブグラフ（VLM Prompt）を rgthree の Fast Groups Bypasser で bypass し、CLIPTextEncode に手書きプロンプトを流して先に LTX/Wan の生成を確認する。
- **VRAM**: VLM(35B GGUF) + LTX 22B + Wan 14B×2 は A100 40GB でも同時常駐は厳しい。ComfyUI の順次 VRAM 管理に任せる（`--highvram` は付けない）。OOM 時は VLM を小さい GGUF に替えるか Whisper/VLM を bypass。
- **3Pass + 音声駆動**: WF は SI2V（Speech/Sound-driven I2V）の 3Pass 構成（base → upscale → refine 想定）。Whisper で音声タイミング、LTXVReferenceAudio で音声条件付け = 既存 hybrid bridge で未確認だった **lipsync 配線の本家実装**。ここの結線を読むのが Phase 2（口パク）の参考になる。
""")

code("""# === セル1: 設定 ===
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

print("Drive:  ", DRIVE_BASE)
print("ComfyUI:", COMFY_DIR)
print("WF:     ", WF_NAME)
""")

code("""# === セル2: GPU確認 + Drive + ComfyUI(HEAD) + ComfyUI-Manager + 参考WF配置 ===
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
            print("  OK: A100-class. 参考WF(LTX+Wan+VLM)に十分。")
        elif _gb >= 22:
            print("  OK: 低VRAM。VLM を切るか GGUF 量子化推奨。")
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

if not os.path.exists(f"{COMFY_DIR}/main.py"):
    print("\\nCloning ComfyUI (HEAD)...")
    subprocess.run(["git", "clone", "--depth=1", "https://github.com/comfyanonymous/ComfyUI.git", COMFY_DIR], check=True)
else:
    print("\\nComfyUI exists; pulling...")
    subprocess.run(["git", "-C", COMFY_DIR, "pull", "--ff-only"], capture_output=True, text=True)

_mgr = f"{COMFY_DIR}/custom_nodes/ComfyUI-Manager"
if not os.path.exists(_mgr):
    print("Cloning ComfyUI-Manager...")
    subprocess.run(["git", "clone", "--depth=1", "https://github.com/ltdrdata/ComfyUI-Manager.git", _mgr], check=True)
else:
    subprocess.run(["git", "-C", _mgr, "pull", "--ff-only"], capture_output=True, text=True)

print("\\nInstalling requirements (ComfyUI + Manager)...")
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-r", f"{COMFY_DIR}/requirements.txt", "--break-system-packages"], check=True)
if os.path.exists(f"{_mgr}/requirements.txt"):
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-r", f"{_mgr}/requirements.txt", "--break-system-packages"], check=False)

_wfdir = f"{COMFY_DIR}/user/default/workflows"
os.makedirs(_wfdir, exist_ok=True)
_src = f"{DRIVE_BASE}/{WF_NAME}"
if os.path.exists(_src):
    shutil.copy2(_src, f"{_wfdir}/{WF_NAME}")
    print(f"\\n参考WF を配置: {_wfdir}/{WF_NAME}")
else:
    print(f"\\n参考WF が {_src} に見つかりません。Drive に置くか、UI に JSON をドラッグしてロードしてください。")

print("\\nセル2 完了。セル3 で ComfyUI を起動します。")
""")

code("""# === セル3: ComfyUI 起動 + localhost.run トンネル ===
import subprocess, sys, threading, time, socket, re, queue

LOG_PATH = "/content/comfyui_hakase.log"
for _pat in [f"{COMFY_DIR}/main.py", f"python.*ComfyUI/main.py.*--port.*{COMFY_PORT}"]:
    subprocess.run(["pkill", "-f", _pat], check=False)
time.sleep(1.5)

_args = [sys.executable, f"{COMFY_DIR}/main.py",
         "--listen", "0.0.0.0", "--port", str(COMFY_PORT),
         "--enable-cors-header", "*"]
_logf = open(LOG_PATH, "w", encoding="utf-8", buffering=1)
comfy_proc = subprocess.Popen(_args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1, cwd=COMFY_DIR)

def _pump():
    for line in comfy_proc.stdout:
        _logf.write(line)
        print(f"[comfy] {line.rstrip()}", flush=True)
    try:
        _logf.close()
    except Exception:
        pass
threading.Thread(target=_pump, daemon=True).start()

def _wait_port(port, timeout=180):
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
        print("この URL を開く -> 参考WF ロード -> Manager で Install Missing Custom Nodes -> 再起動(セル3再実行) -> Queue Prompt")
        print("=" * 72 + "\\n")
        break
if not _url:
    print("\\nWARNING: localhost.run URL を取得できませんでした。セル3 を再実行してください。")

print("ComfyUI 稼働中。Stop まで実行継続します（Colab idle 切断防止）。")
try:
    comfy_proc.wait()
except KeyboardInterrupt:
    print("Stopped (ComfyUI はバックグラウンド継続)。")
""")

nb = {"cells": cells, "metadata": {"language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
with open("synbai_ltx_hakase_setup.ipynb", "w", encoding="utf-8") as f:
    json.dump(nb, f, ensure_ascii=False, indent=1)

nb2 = json.load(open("synbai_ltx_hakase_setup.ipynb", encoding="utf-8"))
for i, c in enumerate(nb2["cells"]):
    if c["cell_type"] == "code":
        ast.parse("".join(c["source"]))
print(f"OK: synbai_ltx_hakase_setup.ipynb ({len(nb2['cells'])} cells), all code cells ast.parse OK")
