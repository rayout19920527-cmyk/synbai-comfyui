# -*- coding: utf-8 -*-
"""Krea2 会話エンジンの実機スモーク（本物の Grok と本物の GPU を使う）。

`_tests/t_krea2_chat.py` は偽 LLM で「配線が通ること」までしか見ない。
ここは **実際に Grok に喋らせて、実際に画像を作り、検品キューに入るところまで**を確かめる。

やること:
  1. Krea2(8188) を起こす
  2. 「白いワンピで2枚」と言う → Grok が英語プロンプトを組んで generate_krea2 を呼ぶ
  3. 画像ができ、検品セッションが開くことを確認
  4. 2 ターン目「もっと可愛くして」で **直前の prompt の最小差分編集** になることを確認
  5. 起こした ComfyUI を止める

使い方: プロジェクトルートで  python -X utf8 h3_server/tools/smoke_krea2_chat.py [--keep]
"""
import argparse
import asyncio
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)

FAILS = []


def ck(name, cond, extra=''):
    print(('  OK   ' if cond else '  FAIL ') + name
          + (('   ' + str(extra)[:400]) if (extra and not cond) else ''))
    if not cond:
        FAILS.append(name)


async def main(a):
    from h3_server import h3_core as core
    from h3_server import krea2_core as K
    from h3_server import krea2_chat as C
    from h3_server import krea2_review as R
    from h3_server import krea2_state as S
    from h3_server import jobs as jobs_mod
    from h3_server.gpu_broker import GpuBroker

    print('=' * 70)
    print('[0] 準備')
    print('=' * 70)
    ck('S0 会話に必要な鍵がある', not C.missing_keys(), C.missing_keys())
    if C.missing_keys():
        return 1
    S.install()
    broker = GpuBroker(core)

    def _gen(prompt, **kw):
        with jobs_mod.GPU_LOCK:
            broker.ensure('image')
            K.set_output_dir(core.OUTPUT_BASE)
            return K.generate_krea2(prompt, **kw)

    C.generate_krea2_discord = _gen
    C._chat_history_krea2.clear()
    R._pending_images.clear()
    R._review_sessions.clear()

    class Sink(C.ChatSink):
        def __init__(self):
            self.messages = []

        async def send(self, text):
            self.messages.append(str(text))
            print('   💬 ' + str(text)[:160].replace('\n', ' '))

    print('=' * 70)
    print('[1] 1 ターン目「白いワンピで2枚作って」')
    print('=' * 70)
    sink = Sink()
    t0 = time.time()
    await C.chat_turn_krea2('白いワンピで2枚作って', sink, 0)
    print(f'   （{time.time() - t0:.0f}s）')
    rv = R.public_review(0)
    ck('S1 画像ができた', rv['total'] >= 2, rv)
    ck('S2 相棒が一言返している', any(len(m) > 2 and not m.startswith('❌') for m in sink.messages),
       sink.messages[:3])
    ck('S3 検品セッションが開いた', rv['active'] is True, rv)
    hist = C._chat_history_krea2.get(0, [])
    _tc = [t for m in hist for t in (m.get('tool_calls') or [])]
    ck('S4 Grok が generate_krea2 を呼んだ',
       any(t['function']['name'] == 'generate_krea2' for t in _tc),
       [t['function']['name'] for t in _tc])
    import json as _j
    _args = _j.loads(_tc[0]['function']['arguments']) if _tc else {}
    _p1 = _args.get('prompt') or (_args.get('prompt_pool') or [''])[0]
    print(f'   組まれた prompt: {_p1[:180]}')
    ck('S5 英語のプロンプトになっている',
       sum(c.isascii() for c in _p1) / max(1, len(_p1)) > 0.9, _p1[:80])
    ck('S6 白いワンピが反映されている',
       any(w in _p1.lower() for w in ('white', 'dress', 'ワンピ')), _p1[:120])

    print('=' * 70)
    print('[2] 2 ターン目「背景を海辺にして」（最小差分編集）')
    print('=' * 70)
    sink2 = Sink()
    t1 = time.time()
    await C.chat_turn_krea2('背景を海辺にして', sink2, 0)
    print(f'   （{time.time() - t1:.0f}s）')
    hist = C._chat_history_krea2.get(0, [])
    _tc2 = [t for m in hist for t in (m.get('tool_calls') or [])]
    ck('S7 2 回目も生成が走った', len(_tc2) > len(_tc), (len(_tc), len(_tc2)))
    if len(_tc2) > len(_tc):
        _a2 = _j.loads(_tc2[-1]['function']['arguments'])
        _p2 = _a2.get('prompt') or (_a2.get('prompt_pool') or [''])[0]
        print(f'   組まれた prompt: {_p2[:180]}')
        ck('S8 海辺が入っている',
           any(w in _p2.lower() for w in ('beach', 'seaside', 'shore', 'ocean', 'coast')), _p2[:140])
        ck('S9 白いワンピを引き継いでいる（最小差分編集）',
           any(w in _p2.lower() for w in ('white', 'dress')), _p2[:140])

    print('=' * 70)
    print('[3] 検品して 1 枚だけ approved へ')
    print('=' * 70)
    rv = R.public_review(0)
    if rv['items']:
        R.set_verdict(rv['items'][0]['sid'], 'pass', 0)
        for it in rv['items'][1:]:
            R.set_verdict(it['sid'], 'reject', 0)
        out = R.finalize_review(0)
        print('   ' + out.get('summary', ''))
        ck('S10 合格ぶんが approved に入る', out['saved'] == 1, out)
        ck('S11 台帳が書かれる',
           out['paths'] and os.path.exists(os.path.join(os.path.dirname(out['paths'][0]),
                                                        'manifest.jsonl')), out.get('paths'))

    if not a.keep:
        print('=' * 70)
        broker.stop_krea2()
        print('  Krea2 ComfyUI を止めました')

    print('=' * 70)
    if FAILS:
        print('FAILS:', FAILS)
        return 1
    print('ALL OK')
    return 0


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--keep', action='store_true')
    sys.exit(asyncio.run(main(ap.parse_args())))
