# -*- coding: utf-8 -*-
"""暴走ガード（G1 + F4/F5）の新旧比較。赤いテスト先行。

このスイートは外部ソースを一切読まない（ガードの新旧モデル g_before / g_after を
ここで定義して比較する純粋な論理テスト）ので、Discord 資産の削除・h3_server への移植の影響を受けない。
"""
import json, sys

LIGHT = ('set_tuning', 'ask_clarification', 'show_selection',
         'set_checkpoint', 'get_queue_count', 'add_scene_ideas')
FAILS = []


def ck(n, c, x=''):
    print(('  OK   ' if c else '  FAIL ') + n + (('  ' + x) if x and not c else ''))
    if not c:
        FAILS.append(n)


def g_before(hops):
    """G1 適用後 / F4・F5 適用前: 署名は name+args だが generate も数え、総数 12・軽量ツール込み"""
    cnt, total = {}, 0
    for calls in hops:
        for c in calls:
            k = c['name'] + '|' + json.dumps(c.get('args') or {}, sort_keys=True, ensure_ascii=False)[:200]
            cnt[k] = cnt.get(k, 0) + 1
        total += len(calls)
        if any(v >= 3 for v in cnt.values()):
            return 'ABORT_DUP'
        if total >= 12:
            return 'ABORT_FLOOD'
    return 'OK'


def g_after(hops):
    """F4/F5 適用後: generate_* は署名対象外、軽量ツールは総数対象外、総数 24"""
    cnt, total = {}, 0
    for calls in hops:
        for c in calls:
            n = c['name']
            if n.startswith('generate_'):
                continue
            k = n + '|' + json.dumps(c.get('args') or {}, sort_keys=True, ensure_ascii=False)[:200]
            cnt[k] = cnt.get(k, 0) + 1
        total += sum(1 for c in calls if c['name'] not in LIGHT)
        if any(v >= 3 for v in cnt.values()):
            return 'ABORT_DUP'
        if total >= 24:
            return 'ABORT_FLOOD'
    return 'OK'


def tune(*keys):
    return [{'name': 'set_tuning', 'args': {'key': k, 'value': 1}} for k in keys]


# --- F4: 設定を12個変えてから生成（実機の正常系） ---
KEYS = ['krea2_age', 'krea2_youth', 'krea2_face_strength', 'krea2_realism_strength',
        'krea2_cfg', 'krea2_steps', 'krea2_2pass', 'krea2_fd_denoise',
        'krea2_idol', 'krea2_photoreal', 'krea2_show_prompt', 'krea2_upscale']
f4 = [tune(*KEYS[i:i + 4]) for i in range(0, 12, 4)] + [[{'name': 'generate_krea2', 'args': {'prompt': 'x', 'count': 5}}]]
ck('【F4誤爆】旧ガードは設定12個+生成を中断していた', g_before(f4).startswith('ABORT'), g_before(f4))
ck('【F4修正】新ガードは設定12個+生成を通す',        g_after(f4) == 'OK',            g_after(f4))

# --- F5: 同一 args の generate を3件（分割生成） ---
f5 = [[{'name': 'generate_krea2', 'args': {'prompt': 'x', 'count': 10}}] * 3]
ck('【F5誤爆】旧ガードは同一args generate 3件で実行0件', g_before(f5) == 'ABORT_DUP', g_before(f5))
ck('【F5修正】新ガードは通す（per-call skip に委ねる）',  g_after(f5) == 'OK',        g_after(f5))

# --- 暴走A: 同一の非生成ツールを連打（引数も同じ） ---
a = [[{'name': 'select_matching', 'args': {'query': 'q'}}]] * 4
ck('暴走A(同一連打)は新ガードでも止まる', g_after(a) == 'ABORT_DUP', g_after(a))

# --- 暴走B: キー増殖（実機の set_tuning 暴走） ---
b = [[{'name': 'set_tuning', 'args': {'key': 'krea2_turbo' + '_2pass' * i, 'value': 0}}] for i in range(1, 40)]
# 署名は 200 字で切り詰めるため、増殖したキーは先頭 200 字が衝突して dup 判定に落ちる
# （＝軽量ツール扱いで総数から外しても、実機で起きた暴走はちゃんと止まる）
ck('暴走B(キー増殖)も新ガードで止まる（署名200字の衝突で検知）',
   g_after(b) == 'ABORT_DUP', g_after(b))
# 短いキーで増殖した場合は署名が衝突しないので dup では止まらない。
# その場合は set_tuning の正直化（P2: 無効キーを ❌ で返す）で LLM 側が停止する設計。
b2 = [[{'name': 'set_tuning', 'args': {'key': f'k{i}', 'value': 0}}] for i in range(1, 40)]
ck('暴走B2(短いキー増殖)は軽量扱いで通る＝P2の正直化に委ねる', g_after(b2) == 'OK', g_after(b2))

# --- 暴走C: 重いツールの洪水 ---
c = [[{'name': 'bulk_save', 'args': {'i': i * 4 + j}} for j in range(4)] for i in range(7)]
ck('暴走C(重いツール24件)は新ガードで止まる', g_after(c) == 'ABORT_FLOOD', g_after(c))

# --- 通常系 ---
ck('生成1回のみ', g_after([[{'name': 'generate_krea2', 'args': {'p': 1}}]]) == 'OK')
ck('設定1+生成1', g_after([tune('krea2_cfg') + [{'name': 'generate_krea2', 'args': {'p': 1}}]]) == 'OK')

print(f'\nFAILS = {len(FAILS)}')
sys.exit(1 if FAILS else 0)
