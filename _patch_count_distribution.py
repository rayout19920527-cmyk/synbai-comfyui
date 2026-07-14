# -*- coding: utf-8 -*-
"""
synbai_discord_bridge.ipynb (base) cell5 パッチ:
  Fix1: 確定配分モード count_per_costume（各シチュを N 枚ずつ生成）
  Fix2: 生成前に必ず一言返す（preamble 強制）+ chat_turn の「5周警告が生成毎に誤発火」バグ修正

真実のソースは base。適用後 _gen_unified_bridge.py を再実行して unified へ伝播する。
"""
import json, ast, sys

NB = 'synbai_discord_bridge.ipynb'
nb = json.load(open(NB, encoding='utf-8'))
src = ''.join(nb['cells'][5]['source'])
orig = src


def rep(old, new, label, n=1):
    global src
    cnt = src.count(old)
    assert cnt == n, f'[{label}] 期待出現 {n} 回 != 実際 {cnt} 回'
    src = src.replace(old, new)
    print(f'  ✓ {label}')


# ============================================================
# Fix1-A1: generate_yahuoku シグネチャに count_per_costume 追加
# ============================================================
rep(
    "def generate_yahuoku(variant: int, count: int,\n"
    "                     costume_pool: list, pose_pool: list,\n"
    "                     channel_id: int = 0, scene_type: str = 'solo',\n"
    "                     tuning: dict = None, progress_fn=None) -> list:",
    "def generate_yahuoku(variant: int, count: int,\n"
    "                     costume_pool: list, pose_pool: list,\n"
    "                     channel_id: int = 0, scene_type: str = 'solo',\n"
    "                     tuning: dict = None, progress_fn=None,\n"
    "                     count_per_costume: int = 0) -> list:",
    'A1 generate_yahuoku signature',
)

# Fix1-A2: 生成ループを job-list 方式へ（count_per_costume>0 なら各 costume を N 枚ずつ）
rep(
    "    results = []\n"
    "    for _ in range(count):\n"
    "        costume = random.choice(costumes)\n"
    "        pose    = random.choice(poses)\n",
    "    results = []\n"
    "    # count_per_costume>0: costume_pool の各要素をちょうど N 枚ずつ生成（確定配分）。\n"
    "    # 0: 従来どおり count 回 random.choice（ランダム抽選）。\n"
    "    if count_per_costume and count_per_costume > 0:\n"
    "        costume_jobs = []\n"
    "        for _c in costumes:\n"
    "            costume_jobs.extend([_c] * count_per_costume)\n"
    "    else:\n"
    "        costume_jobs = [random.choice(costumes) for _ in range(count)]\n"
    "    _total = len(costume_jobs)\n"
    "    for costume in costume_jobs:\n"
    "        pose    = random.choice(poses)\n",
    'A2 generate_yahuoku loop -> job list',
)

# Fix1-A2b: progress 計算の count → _total
rep(
    "        if progress_fn:\n"
    "            _done = len(results) + 1\n"
    "            _iv = 1 if count <= 10 else (10 if count < 50 else 20)\n"
    "            if _done % _iv == 0 or _done == count:\n",
    "        if progress_fn:\n"
    "            _done = len(results) + 1\n"
    "            _iv = 1 if _total <= 10 else (10 if _total < 50 else 20)\n"
    "            if _done % _iv == 0 or _done == _total:\n",
    'A2b progress count -> _total',
)

# ============================================================
# Fix1-A3a: _execute_tool 引数取得 + 検証（cpc 対応）
# ============================================================
rep(
    "            count        = int(params.get('count', 1))\n"
    "            costume_pool = params['costume_pool']\n"
    "            pose_pool    = params['pose_pool']\n"
    "\n"
    "            if not (1 <= count <= 200):\n"
    "                return f'❌ count は 1〜200（受信: {count}）。200 を超える場合は次ターンで分けて指示してください。'\n"
    "            if not (1 <= len(costume_pool) <= 30):\n"
    "                return f'❌ costume_pool は 1〜30 件（受信: {len(costume_pool)}）'\n"
    "            if not (1 <= len(pose_pool) <= 30):\n"
    "                return f'❌ pose_pool は 1〜30 件（受信: {len(pose_pool)}）'\n"
    "\n"
    "            label = f'yahuoku{variant} × {count}'\n",
    "            count        = int(params.get('count', 1))\n"
    "            cpc          = int(params.get('count_per_costume', 0) or 0)\n"
    "            costume_pool = params['costume_pool']\n"
    "            pose_pool    = params['pose_pool']\n"
    "\n"
    "            if not (1 <= len(costume_pool) <= 30):\n"
    "                return f'❌ costume_pool は 1〜30 件（受信: {len(costume_pool)}）'\n"
    "            if not (1 <= len(pose_pool) <= 30):\n"
    "                return f'❌ pose_pool は 1〜30 件（受信: {len(pose_pool)}）'\n"
    "            # 確定配分モード: 各 costume を cpc 枚ずつ → 総枚数 = costume_pool件数 × cpc\n"
    "            if cpc > 0:\n"
    "                _eff_total = len(costume_pool) * cpc\n"
    "                if not (1 <= _eff_total <= 200):\n"
    "                    return (f'❌ 各シチュ {cpc} 枚 × {len(costume_pool)} シチュ = {_eff_total} 枚は範囲外（1〜200）。シチュ数か枚数を減らしてください。')\n"
    "            else:\n"
    "                if not (1 <= count <= 200):\n"
    "                    return f'❌ count は 1〜200（受信: {count}）。200 を超える場合は次ターンで分けて指示してください。'\n"
    "                _eff_total = count\n"
    "\n"
    "            label = (f'yahuoku{variant} × {_eff_total}枚（{len(costume_pool)}シチュ各{cpc}枚）'\n"
    "                     if cpc > 0 else f'yahuoku{variant} × {count}')\n",
    'A3a _execute_tool args + validation',
)

# Fix1-A3b: _pfn 閾値 + generate_yahuoku 呼び出しに count_per_costume を渡す
rep(
    "            _pfn = _progress if count >= 10 else None\n"
    "            results = await _asyncio.to_thread(\n"
    "                generate_yahuoku, variant, count, costume_pool, pose_pool,\n"
    "                channel_id, scene_type, tuning=_eff, progress_fn=_pfn\n"
    "            )\n",
    "            _pfn = _progress if _eff_total >= 10 else None\n"
    "            results = await _asyncio.to_thread(\n"
    "                generate_yahuoku, variant, count, costume_pool, pose_pool,\n"
    "                channel_id, scene_type, tuning=_eff, progress_fn=_pfn,\n"
    "                count_per_costume=cpc\n"
    "            )\n",
    'A3b _execute_tool to_thread call',
)

# ============================================================
# Fix1-A4: NL ツールスキーマに count_per_costume プロパティ追加（scene_type の直前）
# ============================================================
rep(
    "                    'scene_type': {\n"
    "                        'type': 'string',\n"
    "                        'enum': ['solo', 'pov', 'oral', 'sex'],\n",
    "                    'count_per_costume': {\n"
    "                        'type': 'integer',\n"
    "                        'minimum': 0,\n"
    "                        'default': 0,\n"
    "                        'description': (\n"
    "                            '確定配分モード。0=無効（count 枚を costume_pool から random 抽選）。'\n"
    "                            '1以上=costume_pool の各要素をちょうどこの枚数ずつ生成（総枚数=costume_pool件数×この値、count は無視）。'\n"
    "                            '「各シチュ3枚ずつ」「各衣装2枚」「7種類の衣装で各3枚」等の指示は必ずこれを使う'\n"
    "                            '（例: 7シチュ各3枚 → costume_pool=7件, count_per_costume=3, 計21枚）。総枚数は1〜200。'\n"
    "                        ),\n"
    "                    },\n"
    "                    'scene_type': {\n"
    "                        'type': 'string',\n"
    "                        'enum': ['solo', 'pov', 'oral', 'sex'],\n",
    'A4 NL tool schema count_per_costume',
)

# Fix1-A4b: generate_yahuoku description の "count は 1〜50" を是正 + cpc 案内
rep(
    "1 ユーザー発話につき呼び出しは最大 1 回・count は 1〜50。",
    "1 ユーザー発話につき呼び出しは最大 1 回・count は 1〜200（各シチュ固定枚数の指示は count_per_costume を使う）。",
    'A4b fix count 1-50 -> 1-200',
)

# Fix1-A5: _CHAT_SYSTEM count 判断指針に per-シチュ固定枚数ルールを追加
rep(
    "    '  - 「5 種類の和服で各 1 枚」のように明示複数バリエ指定 → count=5, costume_pool=5, pose_pool=5\\n'\n",
    "    '  - 「5 種類の和服で各 1 枚」のように明示複数バリエ指定 → count=5, costume_pool=5, pose_pool=5\\n'\n"
    "    '  - 「各シチュ N 枚ずつ」「各衣装を N 枚」「7 種類の衣装で各 3 枚」のように\\n'\n"
    "    '    シチュ/衣装ごとに固定枚数を指示されたら → costume_pool=各シチュの自然文リスト, count_per_costume=N（count は無視）。\\n'\n"
    "    '    総枚数=costume_pool件数×N。例: 7シチュ各3枚 → costume_pool=7件, count_per_costume=3, 計21枚。これは random 抽選ではなく各シチュ確定 N 枚が出る。\\n'\n",
    'A5 _CHAT_SYSTEM per-situation rule',
)

# ============================================================
# Fix2-B1: _build_hermes_tools_xml ヘッダ — preamble 一言を必須化
# ============================================================
rep(
    '        "You can still add a casual one-liner comment and 1-2 natural follow-up suggestions in your "\n'
    '        "text reply alongside the tool call. Each <tool_call> contains a single JSON object with "\n'
    "        \"'name' and 'arguments'. The 1-turn-1-generate rule still applies: only one generate_yahuoku \"\n"
    '        "call per user message, max count=200 per call.\\n\\n"\n',
    '        "MANDATORY: before the <tool_call> block you MUST first write one short casual Japanese one-liner that "\n'
    '        "acknowledges the request and states what you decided (theme / count / distribution) — e.g. 「ナース5枚いっとく！」 . "\n'
    '        "NEVER emit a bare <tool_call> with no preceding text (the user would get no reply). You may also add 1-2 natural follow-up suggestions in your "\n'
    '        "text reply alongside the tool call. Each <tool_call> contains a single JSON object with "\n'
    "        \"'name' and 'arguments'. The 1-turn-1-generate rule still applies: only one generate_yahuoku \"\n"
    '        "call per user message, max count=200 per call.\\n\\n"\n',
    'B1 _build_hermes_tools_xml header preamble mandatory',
)

# ============================================================
# Fix2-B2: _CHAT_SYSTEM 会話モードに「返事の鉄則」追加
# ============================================================
rep(
    "    'ただし事務的なロボットにならず、Grok 時代のようにテンポ良く会話を楽しむ相棒として振る舞う。\\n'\n",
    "    'ただし事務的なロボットにならず、Grok 時代のようにテンポ良く会話を楽しむ相棒として振る舞う。\\n'\n"
    "    '\\n'\n"
    "    '【返事の鉄則（必読・最優先）】\\n'\n"
    "    '- generate_yahuoku を呼ぶ前に、必ず短い相棒コメント（1 行・日本語）を本文として書いてから tool_call を出す。例: 「ナース5枚いっとく！」。\\n'\n"
    "    '- 本文ゼロで tool_call だけを返さない（ユーザーに返事が届かず「無視された/いきなり生成された」と感じさせる）。\\n'\n"
    "    '- 複数シチュ・確定配分・大量枚数のときは、何をどう決めたか（シチュ数・各何枚・テーマ）を一言で伝えてから生成する。\\n'\n",
    'B2 _CHAT_SYSTEM reply rule',
)

# ============================================================
# Fix2-B3a: chat_turn に _visible_sent フラグ初期化
# ============================================================
rep(
    "        client, _model, _model_key, _model_label = _resolve_llm(channel_id)\n"
    "        _gen_calls_this_turn = 0\n",
    "        client, _model, _model_key, _model_label = _resolve_llm(channel_id)\n"
    "        _gen_calls_this_turn = 0\n"
    "        _visible_sent = False\n",
    'B3a chat_turn _visible_sent init',
)

# Fix2-B3b: visible_text 送信時にフラグ立て
rep(
    "            if visible_text:\n"
    "                await channel.send(visible_text[:1900])\n"
    "\n"
    "            if not parsed_calls:\n",
    "            if visible_text:\n"
    "                await channel.send(visible_text[:1900])\n"
    "                _visible_sent = True\n"
    "\n"
    "            if not parsed_calls:\n",
    'B3b chat_turn set _visible_sent',
)

# Fix2-B3c: 生成後 break を「必ず一言返す + return」に変更（5周警告の誤発火バグ修正）
rep(
    "            # 1 ターン 1 生成の鉄則: generate_yahuoku が走ったら hop loop を即終了\n"
    "            if _gen_calls_this_turn >= 1:\n"
    "                break\n"
    "\n"
    "        _mark_session_dirty()\n"
    "        await channel.send('⚠️ ツール呼び出しが 5 周を超えました。中断します。')\n",
    "            # 1 ターン 1 生成の鉄則: generate_yahuoku が走ったら hop loop を終了\n"
    "            if _gen_calls_this_turn >= 1:\n"
    "                # 必ず一言返す: 本ターンで会話テキストが一度も出ていなければ締めの一言を送る\n"
    "                if not _visible_sent:\n"
    "                    await channel.send('できたよ！上に貼った画像チェックしてみてね 🎨 気になるとこあれば言って。')\n"
    "                _mark_session_dirty()\n"
    "                return\n"
    "\n"
    "        _mark_session_dirty()\n"
    "        await channel.send('⚠️ ツール呼び出しが 5 周を超えました。中断します。')\n",
    'B3c chat_turn post-generation reply + warning bug fix',
)

# ============================================================
# 検証 + 書き戻し
# ============================================================
assert src != orig, '変更が何も適用されていません'
ast.parse(src)  # 構文確認
nb['cells'][5]['source'] = [src]
json.dump(nb, open(NB, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
json.load(open(NB, encoding='utf-8'))  # JSON 再読込確認
print('✅ base パッチ適用 + AST + JSON 検証 OK')
