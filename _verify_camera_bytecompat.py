# -*- coding: utf-8 -*-
"""後方互換の自己確認（Phase A・完了条件 #3）。

生成物（synbai_discord_bridge_unified.ipynb）と退避（_bak_camera/unified.before_camera.ipynb）から
KREA2 セルを exec し、generate_krea2_discord の本体を「_build_krea2_wf 直前で捕捉」して
(prompt, negative) を取り出す。アングル語を含まないプロンプトで:
  1) 新コードの _KREA2_LAST_CAMERA が None（＝カメラ注入が発火していない）
  2) 新旧の (prompt, negative) が完全一致（＝現行と 1 バイト変わらない）
を検証する。ComfyUI/Discord/ネットワークは stub。
"""
import json
import tempfile

NEW_NB = 'synbai_discord_bridge_unified.ipynb'
OLD_NB = '_bak_camera/unified.before_camera.ipynb'


def krea2_cell_src(path):
    nb = json.load(open(path, encoding='utf-8-sig'))
    for c in nb['cells']:
        if c['cell_type'] == 'code' and 'def generate_krea2_discord' in ''.join(c['source']):
            return ''.join(c['source'])
    raise SystemExit(f'KREA2 セルが見つからない: {path}')


class _Captured(Exception):
    def __init__(self, prompt, negative):
        self.prompt = prompt
        self.negative = negative


def run_assembly(src, prompt, tuning, face_lora):
    """cell を exec し、generate_krea2_discord を _build_krea2_wf 直前で捕捉して (prompt, negative) を返す。"""
    g = {'__name__': '__krea2test__'}
    tmp = tempfile.mkdtemp()
    # 実 import があるので不足クロスセル名を先に用意（top-level 実行を通す）。
    g['COMFY_DIR'] = tmp                 # 存在しない models → 既定モデルへフォールバック
    g['OUTPUT_BASE'] = tmp
    g['DRIVE_BASE'] = tmp
    exec(src, g)
    # exec 後に IO 系を差し替え（generate は呼び出し時に global を引くので効く）。

    def _fake_wf(prompt, negative='', **kw):
        raise _Captured(prompt, negative)

    g['_build_krea2_wf'] = _fake_wf
    g['_submit_workflow_krea2'] = lambda *a, **k: 'pid'
    g['_wait_for_completion_image_krea2'] = lambda *a, **k: None
    g['_ensure_ckpt_local'] = lambda *a, **k: None
    g['_ensure_model_local'] = lambda *a, **k: None
    g['_resolve_lora_trigger'] = lambda f: None  # 新旧共通スタブ（トリガーはファイル名導出へ・比較は公平）
    gen = g['generate_krea2_discord']
    try:
        gen(prompt, tuning=tuning, face_lora=face_lora, user_text='')
    except TypeError:
        # 旧コードは user_text 引数を持たない → 付けずに再実行
        try:
            gen(prompt, tuning=tuning, face_lora=face_lora)
        except _Captured as c:
            return c.prompt, c.negative, g.get('_KREA2_LAST_CAMERA')
    except _Captured as c:
        return c.prompt, c.negative, g.get('_KREA2_LAST_CAMERA')
    raise SystemExit('捕捉できなかった（_build_krea2_wf に到達しなかった）')


NEW = krea2_cell_src(NEW_NB)
OLD = krea2_cell_src(OLD_NB)

# アングル語を一切含まないサンプル（byte 一致すべき集合）
SAMPLES = [
    'a Japanese woman standing in a white dress, in a sunlit room, photorealistic',
    'A busty Japanese woman in a red cotton sweater sitting on a sofa, warm afternoon light, realistic skin texture',
    'A Japanese woman with distinct bikini tan lines lying on a bed, dim bedroom lamp, photorealistic',
]
TUNINGS = [
    {},                                   # 既定（krea2_camera=1 でもアングル語なし → None）
    {'krea2_camera': 0},                  # ノブ OFF
    {'krea2_camera_strength': 0},         # 強度 0
    {'krea2_idol': 0, 'krea2_youth': 0},  # 作風/年齢 off でも一致するか
]
FACE_LORAS = [None, [], [{'file': 'krea2/kira-krea2-face.safetensors', 'strength': 0.8}]]

fails = 0
cases = 0
for s in SAMPLES:
    for t in TUNINGS:
        for fl in FACE_LORAS:
            cases += 1
            np_, nn_, cam = run_assembly(NEW, s, t, fl)
            op_, on_, _ = run_assembly(OLD, s, t, fl)
            ok_cam = cam is None
            ok_p = np_ == op_
            ok_n = nn_ == on_
            if not (ok_cam and ok_p and ok_n):
                fails += 1
                print(f'  XX cam={cam!r} p_eq={ok_p} n_eq={ok_n} | tuning={t} fl={bool(fl)} sample={s[:40]!r}')
                if not ok_p:
                    print('     NEW prompt:', repr(np_[:120]))
                    print('     OLD prompt:', repr(op_[:120]))
                if not ok_n:
                    print('     NEW neg:', repr(nn_))
                    print('     OLD neg:', repr(on_))

print(f'\n検体 {cases} 件: {"ALL BYTE-IDENTICAL & camera=None" if fails == 0 else f"{fails} 件 FAIL"}')

# 参考: アングル語ありのケースで camera が発火することも 1 件見せる（byte-compat とは別）
p2, n2, cam2 = run_assembly(NEW, 'full body photo of a Japanese woman, shot from a very low angle, camera on the floor looking up at her', {}, None)
print('\n[参考] アングル語あり → camera:', (cam2 or {}).get('desc'))
print('       lead 先頭:', repr(p2[:90]))
print('       neg 末尾:', repr(n2[-80:]))

if fails:
    raise SystemExit(1)
print('\nPASS: アングル語なしは _cam=None ＝ 新旧で prompt/negative が 1 バイト一致')
