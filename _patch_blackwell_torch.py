# _patch_blackwell_torch.py — base 画像 bridge cell2 に Blackwell torch cu128 自動昇格ガードを挿入
# 背景（2026-07-23 実機）: RunPod の migration で Pod-1/2 が RTX PRO 4000 Blackwell（compute cap 12.0）になったが、
# テンプレの torch cu124 は sm_120 カーネルを持たず、torch.cuda.is_available()=True のまま
# 実行時 "no kernel image is available" で全 CUDA 演算が死ぬ（既存 torch guard の is_available 検査もすり抜ける）。
# 実カーネル実行（matmul）で検査し、該当時のみ cu128 へ --upgrade（無指定 pip は already satisfied で no-op になるため）。
import json, ast

NB = "synbai_discord_bridge.ipynb"
ANCHOR = "        print('  ✅ torchaudio 整合 OK' if _ta2.returncode == 0 else '  ⚠️ torchaudio なお不整合')\n"

BLOCK = """
# ── Blackwell GPU（compute cap 12.x, RTX PRO 系）torch cu128 自動昇格（2026-07-23 実機根治）──
# torch cu124 は sm_120 カーネルを持たず is_available()=True のまま実行時 'no kernel image' で死ぬ。
# 実 matmul で検査し、該当時のみ cu128 へ --upgrade（無指定 pip は already satisfied で no-op）。
_bw = subprocess.run([sys.executable, '-c', "import torch; x=torch.randn(4,4,device='cuda'); (x@x).sum().item()"],
                     capture_output=True, text=True)
if _bw.returncode != 0 and 'no kernel image' in (_bw.stderr or ''):
    print('⚠️  torch が本 GPU の CUDA カーネル未対応（Blackwell/sm_120?）→ cu128 へアップグレード...')
    subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', '--no-cache-dir', '--upgrade',
                    'torch', 'torchvision', 'torchaudio',
                    '--index-url', 'https://download.pytorch.org/whl/cu128', '--break-system-packages'],
                   capture_output=True, text=True)
    _bw2 = subprocess.run([sys.executable, '-c', "import torch; x=torch.randn(4,4,device='cuda'); print(torch.__version__)"],
                          capture_output=True, text=True)
    if _bw2.returncode == 0:
        print('  ✅ torch ' + _bw2.stdout.strip() + '（実カーネル matmul OK）')
    else:
        print('  ❌ cu128 昇格後も CUDA 実行不可。手動確認が必要です')
elif _bw.returncode == 0:
    print('✅ torch 実カーネル検査 OK')
"""

def _parseable(text):
    # IPython マジック（! / %）行は検証時 pass 読み替え（既存規約）
    lines = []
    for ln in text.split("\n"):
        s = ln.strip()
        if s.startswith("!") or s.startswith("%"):
            lines.append(ln[: len(ln) - len(ln.lstrip())] + "pass")
        else:
            lines.append(ln)
    return "\n".join(lines)

nb = json.load(open(NB, encoding="utf-8"))
src = "".join(nb["cells"][2]["source"])
assert "Blackwell" not in src, "既に適用済み"
assert src.count(ANCHOR) == 1, f"アンカーが一意でない: {src.count(ANCHOR)}"
new = src.replace(ANCHOR, ANCHOR + BLOCK, 1)
ast.parse(_parseable(new))  # 構文検証
nb["cells"][2]["source"] = [l + "\n" for l in new.split("\n")]
if nb["cells"][2]["source"][-1] == "\n":
    nb["cells"][2]["source"] = nb["cells"][2]["source"][:-1]
nb["cells"][2]["source"][-1] = nb["cells"][2]["source"][-1].rstrip("\n")
json.dump(nb, open(NB, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
# 再検証
nb2 = json.load(open(NB, encoding="utf-8"))
s2 = "".join(nb2["cells"][2]["source"])
ast.parse(_parseable(s2))
assert "Blackwell GPU（compute cap 12.x" in s2 and s2.count("no kernel image") >= 2
print("OK: base cell2 に Blackwell ガード挿入 + ast.parse PASS")
