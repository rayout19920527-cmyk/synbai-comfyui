# -*- coding: utf-8 -*-
"""会話制御レイヤーのフラグ（ENABLE_TOOL_GATING / ENABLE_RUNAWAY_GUARD）を検証する。

もとは Part B（Colab/RunPod 時代の挙動に戻す 2 フラグ）のテストで、ファイル名もそこから来ている。
Colab/RunPod そのものは終わったが、**このフラグは終わっていない**:

  ENABLE_TOOL_GATING   = False  … 非明示メッセージでも generate をツール一覧に載せる
                                  （True だと「おまかせで」で生成に到達しない事故が戻る）
  ENABLE_RUNAWAY_GUARD = False  … 反復・総数超過を検知しても【ターンごと中断しない】（警告のみ）
                                  （True だと「設定を繰り返すと画像が 1 枚も出ない」事故が戻る）

どちらも実装側は `globals().get('ENABLE_TOOL_GATING', True)` の形で読む。
＝**宣言が無いと既定 True に落ちて、意図と正反対の挙動になる**。
だからこのスイートは「宣言が在ること」を見張るのが仕事で、移植後も生き続ける。

移植（Discord bot → h3_server）に伴い、
  * ソースは `_h3src`（krea2_core.py + krea2_chat.py + krea2_review.py + krea2_state.py）から取る
  * z_image エンジン（2026-08-27 廃止）と Colab のモデルコピー（.gguf 除外）の検査は SKIP
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from _h3src import ALL, CHAT_SRC, H3CORE_SRC   # noqa: E402

FAILS = []
SKIPS = []


def ck(name, cond, extra=''):
    print(('  OK   ' if cond else '  FAIL ') + name + (('   ' + str(extra)[:400]) if (extra and not cond) else ''))
    if not cond:
        FAILS.append(name)


def skip(name, why=''):
    print('  SKIP ' + name + (('   ' + why) if why else ''))
    SKIPS.append(name)


# ═══════════ フラグの宣言 ═══════════
print('[フラグ宣言]')
_HINT = ('実装は globals().get(..., True) で読むため、宣言が無いと既定 True ＝ 意図と正反対になる。'
         ' h3_server/krea2_chat.py のモジュール直下に `ENABLE_TOOL_GATING = False` /'
         ' `ENABLE_RUNAWAY_GUARD = False` を置くこと（bridge_body.py では 91/93 行目で宣言されていた）。')
ck('ENABLE_TOOL_GATING が既定 False',
   re.search(r'^ENABLE_TOOL_GATING\s*=\s*False', ALL, re.M) is not None, _HINT)
ck('ENABLE_RUNAWAY_GUARD が既定 False',
   re.search(r'^ENABLE_RUNAWAY_GUARD\s*=\s*False', ALL, re.M) is not None, _HINT)
skip('切っても残る安全網をコメントで明示',
     'cell1 の設定ブロック（Discord bot 固有）は h3_server へ移植されていない。'
     'この節が守っていた「残る安全網」の実在は下の [切ってはいけない安全網が健在] が直接検査する')

# ═══════════ tool gating ═══════════
print('[tool gating（Krea2）]')
# 条件式は `globals().get(...)` を含むためネストした括弧に対応できる抽出をする
_i = ALL.find('_tools_k2 = _NL_TOOLS_KREA2 if (')
cond = None
if _i >= 0:
    _o = ALL.index('(', _i + len('_tools_k2 = _NL_TOOLS_KREA2 if'))
    _depth, _j = 0, _o
    while _j < len(ALL):
        if ALL[_j] == '(':
            _depth += 1
        elif ALL[_j] == ')':
            _depth -= 1
            if _depth == 0:
                break
        _j += 1
    cond = ALL[_o + 1:_j]
ck('gating 条件にフラグが入っている', cond is not None, ALL[_i:_i + 160] if _i >= 0 else 'not found')
if cond:
    ck('_explicit_gen を含む', '_explicit_gen' in cond, cond)
    ck("ENABLE_TOOL_GATING の否定を含む", "not globals().get('ENABLE_TOOL_GATING'" in cond, cond)
    # 実際に評価して挙動を確認（_force_gen_tool は bot コミット時の強制掲載＝R6。
    # 通常は False で従来の真理値表どおり。最後の行だけ gating=True でも force で載ることを検証）
    for gating, explicit, force, want in [(False, False, False, True),   # OFF: 非明示でも載る
                                          (False, True, False, True),
                                          (True, False, False, False),   # ON: 非明示で外れる（従来）
                                          (True, True, False, True),
                                          (True, False, True, True)]:     # ON でも bot コミット(force)なら載る（R6）
        g = {'globals': lambda _g={'ENABLE_TOOL_GATING': gating}: _g,
             '_explicit_gen': explicit, '_force_gen_tool': force}
        got = bool(eval(cond, g))
        ck(f'gating={gating} explicit={explicit} force={force} → generate 掲載={want}', got == want, got)
ck('旧実装（フラグ無し）が残っていない', '_tools_k2 = _NL_TOOLS_KREA2 if _explicit_gen else' not in ALL)

# ═══════════ 暴走ガード ═══════════
print('[暴走ガード]')
for label, pat in [('Krea2 dup/flood', r"if \(_dup_loop or _flood\) and not globals\(\)\.get\('ENABLE_RUNAWAY_GUARD', True\):"),
                   ('Krea2 nongen',    r"if _nongen_hops >= 1 and not globals\(\)\.get\('ENABLE_RUNAWAY_GUARD', True\):")]:
    ck(f'{label}: OFF 分岐がある', re.search(pat, ALL) is not None)
for label in ('z_image dup/flood', 'z_image nongen'):
    skip(f'{label}: OFF 分岐がある',
         'z_image エンジンは 2026-08-27 に廃止済みで h3_server へ移植されていない')
ck('OFF のときは中断せず警告のみ', ALL.count('[暴走ガード OFF]') == 2, ALL.count('[暴走ガード OFF]'))
# ON のときの中断（elif 側）が残っていること
for label, pat in [('Krea2 dup/flood', r'elif _dup_loop or _flood:'),
                   ('Krea2 nongen',    r'elif _nongen_hops >= 1:')]:
    ck(f'{label}: ON なら従来どおり中断する（elif 側が残存）', re.search(pat, ALL) is not None)
for label in ('z_image dup/flood', 'z_image nongen'):
    skip(f'{label}: ON なら従来どおり中断する（elif 側が残存）', 'z_image エンジンは廃止済み')

# ═══════════ .gguf の除外 ═══════════
print('[.gguf を Colab のコピー候補から外す]')
for _n in ('_BIG_EXTS が存在する', '.gguf が含まれない（読めないので枠を食わせない）'):
    skip(_n, 'Colab のローカルコピー（_BIG_EXTS）は移植対象外。'
             'ローカル常駐版はモデルをローカルディスクに常設するのでコピー枠の取り合いが起きない')

# ═══════════ 残す安全網 ═══════════
print('[切ってはいけない安全網が健在]')
ck('4 件上限（Krea2）', 'len(parsed_calls) > 4' in ALL)
ck('generate 優先残置（Krea2）', "== 'generate_krea2' else 1)[:4]" in ALL)
skip('generate 優先残置（z_image）', 'z_image エンジンは廃止済み')
ck('1 ターン 1 生成（Krea2）', '1ターン1生成のため 2 回目以降' in ALL)
ck('hop 上限 5', ALL.count('for _hop in range(5):') >= 1, ALL.count('for _hop in range(5):'))
# /stop は Discord スラッシュコマンド → h3_server では API（krea2_api）が
# _abort_by_channel[SESSION] を立てる。中断フラグ本体が生きていることを見る。
ck('中断フラグ（旧 /stop）が健在',
   '_abort_by_channel' in ALL and 'def _request_abort_krea2' in ALL and 'def _abort_requested_krea2' in ALL)
ck('生成バッチの連続失敗中断', '_fail_streak >= (2 if not _results else 3)' in ALL)
ck('ComfyUI watchdog', '_comfy_watchdog' in H3CORE_SRC, 'h3_server/h3_core.py に見当たらない')

print(f'\nFAILS = {len(FAILS)}  {FAILS}')
print(f'SKIPS = {len(SKIPS)}')
sys.exit(1 if FAILS else 0)
