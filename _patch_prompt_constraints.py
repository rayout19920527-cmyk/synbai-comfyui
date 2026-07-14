import json
from pathlib import Path


NB_PATH = Path("synbai_discord_bridge.ipynb")


nb = json.loads(NB_PATH.read_text(encoding="utf-8"))
src = "".join(nb["cells"][5]["source"])

old = (
    "    '\\n'\n"
    "    '【count とプールサイズの判断指針】\\n'\n"
)
new = (
    "    '\\n'\n"
    "    '【ユーザー指定の絶対維持】\\n'\n"
    "    '- ユーザーが明示した衣装・背景・ポーズ・身体特徴・小物・色・照明は、costume_pool / pose_pool の全要素に英語で具体的に残す。落とす・別物に置換するのは禁止。\\n'\n"
    "    '- 「陰毛なし」「パイパン」「no pubic hair」など、無くす/禁止/なし/除外の指示も negative constraint として必ず英語に残す。例: no pubic hair / clean smooth shaved vulva。\\n'\n"
    "    '\\n'\n"
    "    '【count とプールサイズの判断指針】\\n'\n"
)

count = src.count(old)
if count != 1:
    raise RuntimeError(f"prompt constraint anchor expected 1 match, got {count}")
src = src.replace(old, new, 1)

nb["cells"][5]["source"] = src.splitlines(keepends=True)
NB_PATH.write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding="utf-8")
print("patched prompt constraints into synbai_discord_bridge.ipynb")
