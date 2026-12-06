# -*- coding: utf-8 -*-
"""Krea2 画像レーンの実機スモーク（GPU を使う）。

机上のテスト（t_krea2_core / t_krea2_wf_golden）は「ソースが同じ」「出来上がりの dict が同じ」までしか見ない。
ここは実際に ComfyUI へ投げて **画像が出ること** と **入力を変えると出力が変わること** を確かめる。

やること:
  1. gpu_broker で Krea2(8188) を起こす（H3 が動いていれば /free してから）
  2. 中核ノードの導入状況を出す
  3. 同じ seed で prompt だけ変えて 2 枚生成する
  4. ファイルが出来ていること / 2 枚のハッシュが違うこと（＝プロンプトが効いている）を確認
  5. 生成 PNG に埋まっている実ワークフローを読み、_build_krea2_wf の出力と突き合わせる
  6. 起こした ComfyUI を止める

使い方: プロジェクトルートで  python -X utf8 h3_server/tools/smoke_krea2.py [--keep]
  --keep  終わっても ComfyUI を止めない（続けて試すとき）
"""
import argparse
import hashlib
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)

FAILS = []


def ck(name, cond, extra=''):
    print(('  OK   ' if cond else '  FAIL ') + name
          + (('   ' + str(extra)[:300]) if (extra and not cond) else ''))
    if not cond:
        FAILS.append(name)


def _sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()[:16]


def _embedded_wf(path):
    """ComfyUI が PNG の tEXt に埋めた API ワークフロー（'prompt'）を読む。

    「同じ条件のはずなのに絵が違う」の切り分けは、推測せずこれを突き合わせるのが速い。
    """
    try:
        from PIL import Image
        with Image.open(path) as im:
            raw = im.info.get('prompt')
        return json.loads(raw) if raw else None
    except Exception as e:
        print(f'  （埋め込みワークフローを読めません: {str(e)[:120]}）')
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--keep', action='store_true')
    ap.add_argument('--seed', type=int, default=20260918)
    a = ap.parse_args()

    from h3_server import h3_core as core
    from h3_server import krea2_core as K
    from h3_server.gpu_broker import GpuBroker

    print('=' * 70)
    print('[1] Krea2 ComfyUI を起こす')
    print('=' * 70)
    print('  COMFY_DIR   :', K.COMFY_DIR)
    print('  output_dir  :', core.OUTPUT_BASE)
    print('  checkpoint  :', K._KREA2_MODEL)
    broker = GpuBroker(core)
    t0 = time.time()
    info = broker.ensure('image')
    ck('S1 8188 が開いた', True, info)
    print(f'  起動 {time.time() - t0:.0f}s  VRAM 空き {info.get("vram_free_mb", -1):.0f}MB')
    K.set_output_dir(core.OUTPUT_BASE)
    K.refresh_node_types()

    print('=' * 70)
    print('[2] 中核ノードの導入状況')
    print('=' * 70)
    rep = K.node_report()
    for must in ('ConditioningKrea2Rebalance', 'SeedVarianceEnhancerKrea2Turbo'):
        ck(f'S2 {must} がある（無いと NSFW 制御と seed 多様性が死ぬ）', rep.get(must), rep)

    print('=' * 70)
    print('[3] 同じ seed・違う prompt で 2 枚')
    print('=' * 70)
    prompts = ['a woman in a white cotton dress standing by a sunlit window',
               'a woman in a black wool coat walking on a snowy street at night']
    outs = []
    for i, p in enumerate(prompts):
        t1 = time.time()
        r = K.generate_krea2(p, width=1024, height=1536, seed=a.seed, user_text='')
        f = r['files'][0]
        outs.append(r)
        print(f'  [{i + 1}] {time.time() - t1:5.1f}s  seed={r["seed"]}  {os.path.basename(f)}')
        ck(f'S3.{i + 1} 画像ができた', os.path.exists(f) and os.path.getsize(f) > 10000, f)

    if len(outs) == 2 and all(os.path.exists(o['files'][0]) for o in outs):
        h1, h2 = _sha(outs[0]['files'][0]), _sha(outs[1]['files'][0])
        print(f'  sha: {h1} / {h2}')
        # ここが本番。「画像が出た」ではなく「入力を変えたら出力が変わった」ことを見る。
        ck('S4 prompt を変えたら画像が変わる', h1 != h2, f'{h1} == {h2}')
        ck('S5 seed は指定どおり', outs[0]['seed'] == a.seed and outs[1]['seed'] == a.seed,
           [o['seed'] for o in outs])

        print('=' * 70)
        print('[4] 実際に投入されたワークフローを突き合わせる')
        print('=' * 70)
        wf_png = _embedded_wf(outs[0]['files'][0])
        if wf_png:
            ck('S6 2-pass が効いている（node 33）', '33' in wf_png, sorted(wf_png)[:14])
            ck('S7 pass2 は SeedVariance を通さない（positive=6）',
               wf_png.get('33', {}).get('inputs', {}).get('positive') == ['6', 0],
               wf_png.get('33', {}).get('inputs', {}).get('positive'))
            ck('S8 KSampler は SeedVariance の出力を使う（positive=8）',
               wf_png.get('10', {}).get('inputs', {}).get('positive') == ['8', 0],
               wf_png.get('10', {}).get('inputs', {}).get('positive'))
            _pos = (wf_png.get('5', {}).get('inputs', {}) or {}).get('text', '')
            ck('S9 年齢アンカーが先頭に乗っている', _pos.startswith('a youthful Japanese girl'), _pos[:80])
            ck('S10 写真品質の仕上げ句が末尾に乗っている', 'true-to-life skin texture' in _pos, _pos[-90:])
            ck('S11 四隅落ち（natural vignette）は既定で入らない', 'natural vignette' not in _pos)
        for n in ('fd_status', 'lora_skipped', 'materialize_fail', 'face_lora_status'):
            if outs[0].get(n):
                print(f'  note {n}: {outs[0][n]}')

    if not a.keep:
        print('=' * 70)
        print('[5] 後始末')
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
    sys.exit(main())
