# -*- coding: utf-8 -*-
"""few-shot に count_per_costume（各シチュN枚ずつ）の実例を追加。"""
import json, ast

NB = 'synbai_discord_bridge.ipynb'
nb = json.load(open(NB, encoding='utf-8'))
src = ''.join(nb['cells'][5]['source'])

OLD = (
    "        ']}}\\n'\n"
    "        \"</tool_call>\\n\\n\"\n"
    "    )\n"
    "    return (\n"
)
NEW = (
    "        ']}}\\n'\n"
    "        \"</tool_call>\\n\\n\"\n"
    "    )\n"
    "    few_shot += (\n"
    "        \"Example (「各シチュ N 枚ずつ」は count_per_costume を使う。総枚数=costume_pool件数×N、count は補助情報):\\n\\n\"\n"
    "        \"3 シチュを各 2 枚ずつ、計 6 枚いくね！\\n\"\n"
    "        \"<tool_call>\\n\"\n"
    "        '{\"name\": \"generate_yahuoku\", \"arguments\": {'\n"
    "        '\"variant\": 2, \"count\": 6, \"count_per_costume\": 2, '\n"
    "        '\"costume_pool\": ['\n"
    "        '\"She wears a deep indigo cotton yukata with a crimson silk obi, on a wooden engawa veranda at dusk with warm paper-lantern light and a Japanese garden.\", '\n"
    "        '\"She wears a white polyester nurse scrub top with a V-neck and chest pocket, paired with straight-cut white trousers, in a modern Japanese hospital hallway with kanji wall signs.\", '\n"
    "        '\"She wears a tailored charcoal wool blazer over a cream silk blouse and a knee-length pencil skirt, in a Marunouchi office overlooking Tokyo station at dusk.\"'\n"
    "        '], '\n"
    "        '\"pose_pool\": ['\n"
    "        '\"She kneels on the floor with her hands on her thighs, looking up at the camera. Low front close-up.\", '\n"
    "        '\"She stands with one hand on her hip, twisting toward the camera. Medium full-body shot.\"'\n"
    "        ']}}\\n'\n"
    "        \"</tool_call>\\n\\n\"\n"
    "    )\n"
    "    return (\n"
)
assert src.count(OLD) == 1, f'anchor count={src.count(OLD)}'
src = src.replace(OLD, NEW)
ast.parse(src)
nb['cells'][5]['source'] = [src]
json.dump(nb, open(NB, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
json.load(open(NB, encoding='utf-8'))
print('✅ few-shot count_per_costume 実例を追加 + AST + JSON OK')
