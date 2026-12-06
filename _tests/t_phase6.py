# -*- coding: utf-8 -*-
"""Phase 6: 残存していた無音失敗の可視化（G2-1〜G2-5）を生成物から検証する。

【2026-09-18 移植先へ向け直し】
  検証対象を Discord bot（synbai_discord_bridge_unified.ipynb）から
  h3_server/krea2_*.py（逐語移植先）へ切り替えた。

  G2-2〜G2-5 と F12 は krea2_chat.py にそのまま在るので検査は 1 件も変えていない。
  G2-1（/free の英語整形）だけは **移植先に機能ごと無い**（`_eng_prompt` / `cmd_free` /
  `claude_refine` とも 0 件＝/free は Discord スラッシュコマンドで移植対象外）。
  検査は削らず SKIP にして理由を出す。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _h3src import ALL  # noqa: E402

FAILS = []
SKIPS = []


def ck(name, cond, extra=''):
    print(('  OK   ' if cond else '  FAIL ') + name + (('   ' + str(extra)[:160]) if (extra and not cond) else ''))
    if not cond:
        FAILS.append(name)


def skip(name, why=''):
    print('  SKIP ' + name + (('   ' + why) if why else ''))
    SKIPS.append(name)


print('[G2-1 /free の英語整形失敗が無音だった]')
# 対象は cmd_free_krea2（/free）の Claude 英語整形。移植先には整形処理ごと存在しない。
# 旧実装が残っていないことを見る 4 件目も、機能が無いと自明に通って何も保証しないため SKIP に揃える。
_G21_WHY = '/free の Claude 英語整形は h3_server へ移植されていない（_eng_prompt / cmd_free / claude_refine とも 0 件）'
if '_eng_prompt' in ALL:
    ck('失敗時にユーザーへ通知する', '英語整形に失敗したため日本語プロンプトのまま生成します' in ALL)
    ck('拒否文を英語プロンプトとして採用しない', 'Claude が整形を拒否しました' in ALL)
    ck('失敗時は元プロンプトへ明示フォールバック', '_eng_prompt = prompt\n' in ALL)
    # 旧実装（無音）が残っていないこと
    ck('無音の except: pass が残っていない',
       '_eng_prompt = _resp.content[0].text.strip()\n        except Exception:\n            pass' not in ALL)
else:
    for _n in ('失敗時にユーザーへ通知する', '拒否文を英語プロンプトとして採用しない',
               '失敗時は元プロンプトへ明示フォールバック', '無音の except: pass が残っていない'):
        skip('G2-1 ' + _n, _G21_WHY)

print('[G2-2 学習例の保存失敗が無音だった]')
ck('_save_learned_examples_krea2 が成否を返す', 'return True' in ALL and '学習例の Drive 保存に失敗' in ALL)
ck('保存先未確定を警告する', '学習例の保存先が未確定' in ALL)
ck('add_good_example_krea2 が成否を返す', 'return _save_learned_examples_krea2()' in ALL)

print('[G2-3 シチュ・ストックの永続化失敗が無音だった]')
ck('保存失敗を警告する', 'シチュ・ストックの保存に失敗' in ALL)
ck('tmp をプロセス固有名にする（二重マウント衝突回避）',
   "_tmp = _p + f'.{os.getpid()}.tmp'" in ALL)

print('[G2-4 待ち行列で発言が消えていた]')
ck('捨てた発言の内容を提示する', 'この発言は受け取れませんでした' in ALL)
ck('/stop の案内を添える', '`/stop` で中断してから、もう一度送ってください' in ALL)

print('[G2-5 200 枚超の無言切り詰め]')
ck('切り詰めを通知する', '枚に減らしました' in ALL)
ck('上限そのものは維持', '_prompt_jobs = _prompt_jobs[:200]' in ALL)

print('[F12 は意図的に変更しない]')
ck('連続失敗の打ち切り閾値を維持（60連投事故の再発防止）',
   '_fail_streak >= (2 if not _results else 3)' in ALL)

print(f'\nFAILS = {len(FAILS)}  {FAILS}')
print(f'SKIPS = {len(SKIPS)}  {SKIPS}')
sys.exit(1 if FAILS else 0)
