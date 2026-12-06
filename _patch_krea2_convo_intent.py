# -*- coding: utf-8 -*-
"""質問・説明を求めるターンで生成を発火させない（会話で答える）（2026-08-19）。

実機事象: ユーザー「生成する前になんで上からのアングルになるか教えて」＝質問なのに、
"生成" が `_gen_kw_strong` にマッチして generate_krea2 を強制→質問を無視して5枚生成した
（＝「返事はするが話を聞いてない」の正体）。教えて/なんで/なぜ 等の説明要求、または
「生成/作る前に」「生成しないで」等の no-gen 明示があれば生成意図を打ち消し、
grok は tool_choice='none' で、hermes は nudge で、会話に答えさせる。

真実のソース `_gen_unified_bridge.py` KREA2_ENGINE のみ編集。repl1(assert count==1)+ast.parse。
"""
import ast
import io

P = '_gen_unified_bridge.py'
s = io.open(P, encoding='utf-8').read()


def repl1(text, old, new):
    n = text.count(old)
    assert n == 1, f'置換対象が {n} 件（1 であるべき）: {old[:70]!r}'
    return text.replace(old, new, 1)


# ── R1: _gen_soft 直後に「質問・説明/ no-gen」検出＋生成意図の打ち消し＋nudge 定義 ──
_r1_old = "        _gen_soft = any(_k in user_text for _k in _gen_kw_soft)\n"
_r1_new = "".join([
    "        _gen_soft = any(_k in user_text for _k in _gen_kw_soft)\n",
    "        # ── 2026-08-19: 質問・説明を求めるターンは生成を発火させない（会話で答える）──\n",
    "        #   「生成する前になんで上からのアングルになるか教えて」は '生成' が _gen_kw_strong に\n",
    "        #   マッチして generate を強制していた＝質問を無視して生成する不具合の根治。\n",
    "        _convo_ask = bool(re.search(r'(教えて|おしえて|なんで|何で|なぜ|どうして|どうやって|理由|説明|仕組み|どうなって|おかしくない|変じゃない|どう思う)', user_text))\n",
    "        _no_gen_now = bool(re.search(r'(生成|作る|作っ|描く|描い)[^。！!?？]{0,8}(前に|まえに)', user_text)) or bool(re.search(r'(生成|作ら|作り|描か)[^。]{0,6}(しないで|ないで|せず|するな)', user_text))\n",
    "        _force_no_gen = _convo_ask or _no_gen_now\n",
    "        if _force_no_gen:\n",
    "            _gen_strong = False\n",
    "            _gen_soft = False\n",
    "        _ask_inject = ('' if not _force_no_gen else (chr(10) + chr(10) + '【このターンは質問・説明の要求です（最優先）】' + chr(10) + '・ユーザーは理由・説明を求めています。generate_krea2 等の生成ツールを呼ばず、画像を生成せず、日本語で質問に簡潔に答えてください。' + chr(10) + '・生成は、ユーザーが次に明確に生成を指示したときだけ行います。' + chr(10)))\n",
])
s = repl1(s, _r1_old, _r1_new)

# ── R2: tool_choice（native/grok）: _force_no_gen なら 'none'（生成ツールを禁止＝会話に答える）──
_r2_old = "                _create_kw_k2['tool_choice'] = ({'type': 'function', 'function': {'name': 'generate_krea2'}} if _force_gen_tool else 'auto')"
_r2_new = "                _create_kw_k2['tool_choice'] = ('none' if _force_no_gen else ({'type': 'function', 'function': {'name': 'generate_krea2'}} if _force_gen_tool else 'auto'))"
s = repl1(s, _r2_old, _r2_new)

# ── R3: _bot_commit も _force_no_gen で抑止（bot が本文で『生成する』と言っても再発火させない）──
_r3_old = "            _bot_commit = (_hop == 0 and bool(re.search(r'(いっとく|いくよ|いきます|生成する|生成しま|作るね|作っちゃう|出すね|いっちゃう)', visible_text or '')))"
_r3_new = "            _bot_commit = (_hop == 0 and bool(re.search(r'(いっとく|いくよ|いきます|生成する|生成しま|作るね|作っちゃう|出すね|いっちゃう)', visible_text or '')) and not _force_no_gen)"
s = repl1(s, _r3_old, _r3_new)

# ── R4: system 最後尾に _ask_inject を付加（hermes/非native でも会話に答えさせる nudge）──
_r4_old = ("                         + (_idol_inject if _idol_inject else '')\n"
           "                         + (_fidelity_inject if _fidelity_inject else '')}]")
_r4_new = ("                         + (_idol_inject if _idol_inject else '')\n"
           "                         + (_fidelity_inject if _fidelity_inject else '')\n"
           "                         + (_ask_inject if _ask_inject else '')}]")
s = repl1(s, _r4_old, _r4_new)

ast.parse(s)
io.open(P, 'w', encoding='utf-8').write(s)
print('OK: 質問・説明ターンの生成抑止（会話優先）を適用（R1-R4 各 count==1・ast.parse OK）')
