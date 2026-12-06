# -*- coding: utf-8 -*-
"""Krea2 の「出来上がり」を凍結して守るテスト（bridge_body.py を消したあとの唯一の砦）。

t_krea2_core.py は **ソースが元と同じか**を見る（bridge_body.py が要る）。
こちらは **何が出来上がるか**を見る（bridge_body.py が要らない）。Phase 5 で bridge を消すと
t_krea2_core の B* は SKIP へ落ちるので、以後の画質の保証はこのゴールデンが担う。

凍結するもの:
  W* … _build_krea2_wf が返す WF dict（ノード構成・配線・全パラメータ）
  P* … generate_krea2_discord が組み立てる最終 prompt と negative
        （_build_krea2_wf を横取りして捕まえる。ComfyUI は要らない）

環境差を消すために、判定だけを固定する:
  _node_ok / os.path.exists / _LORA_WF_NAMES / _KREA2_MODEL / 乱数 seed
  → 実機に何が入っているかに関係なく、同じ入力なら同じ答えが出る。

使い方:
  python -X utf8 _tests/t_krea2_wf_golden.py            # 検証
  python -X utf8 _tests/t_krea2_wf_golden.py --update   # 意図して変えたときだけ凍結し直す
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GOLDEN = os.path.join(HERE, 'golden', 'krea2_wf.json')

sys.path.insert(0, ROOT)
from h3_server import krea2_core as K   # noqa: E402

FAILS = []
UPDATE = '--update' in sys.argv


def ck(name, cond, extra=''):
    print(('  OK   ' if cond else '  FAIL ') + name
          + (('   ' + str(extra)[:400]) if (extra and not cond) else ''))
    if not cond:
        FAILS.append(name)


# ── 環境の固定 ───────────────────────────────────────────────────────────
# 実在すると見なすファイル。ここに無いものは「未配置」＝ノード非挿入になる。
PRESENT = set()
_real_exists = K.os.path.exists

FACE_LORA = 'krea2/face/mika_krea2_rank32_s3000.safetensors'
FACE_LORA2 = 'krea2/face/kira-krea2-face.safetensors'
POSE_LORA = 'krea2/pose/k2-herpov-v2.safetensors'
Q_REALISM = 'krea2/Krea2-realism-V1.safetensors'
Q_DETAIL = 'krea2/Detailer-KREA2.safetensors'
NSFW_NUD3 = 'krea2/krea2_nud3.safetensors'
BBOX = 'bbox/face_yolov8m.pt'
HAIR_VAE = 'Wan2.1_VAE_upscale2x_imageonly_real_v1.safetensors'

NODES_ON = {'ConditioningKrea2Rebalance', 'SeedVarianceEnhancerKrea2Turbo',
            'FaceDetailer', 'UltralyticsDetectorProvider',
            'VAEUtils_CustomVAELoader', 'VAEUtils_VAEDecodeTiled'}


def _fake_exists(p):
    q = str(p).replace('\\', '/')
    return any(q.endswith(x) for x in PRESENT)


def _setup():
    """判定を固定する。COMFY_DIR/ckpt/LoRA 名は WF に出るので実機に依存させない。"""
    K.COMFY_DIR = 'C:/test/comfy'
    K._krea2_lora_dir = 'C:/test/comfy/models/loras'
    K._KREA2_MODEL = 'redcraftKREA2RedMix_krea2Edition.safetensors'
    K._KREA2_TE_NAME = 'qwen3vl_4b_fp8_scaled.safetensors'
    K._node_ok = lambda nt: nt in NODES_ON
    # ComfyUI に問い合わせず、渡した名前をそのまま使わせる。
    # ★ここに載っていない LoRA は _lora_wf_name が os.sep 置換にフォールバックし、
    #   ゴールデンが Windows でだけ '\\' になる（＝OS 依存の偽の不一致）。使う LoRA は必ず全部載せる。
    K._LORA_WF_NAMES = [FACE_LORA, FACE_LORA2, POSE_LORA, Q_REALISM, Q_DETAIL, NSFW_NUD3]
    K.os.path.exists = _fake_exists


def _teardown():
    K.os.path.exists = _real_exists


# ── ケース定義 ────────────────────────────────────────────────────────────
SEED = 1234567

def _wf_cases():
    """(名前, present するファイル, _build_krea2_wf の kwargs)"""
    face = [{'file': FACE_LORA, 'trigger': 'mika,', 'strength': 0.8}]
    # /lora で積んだスタック（追加順に直列チェーン）。品質系 LoRA は /tune 側の別経路で乗る。
    stack = face + [{'file': POSE_LORA, 'strength': 0.6},
                    {'file': FACE_LORA2, 'strength': 0.5}]
    return [
        ('W1_default', {BBOX}, dict(prompt='a woman', negative='neg')),
        ('W2_no_2pass', {BBOX}, dict(prompt='a woman', negative='neg',
                                     tuning={'krea2_2pass': 0})),
        ('W3_no_facedetailer', set(), dict(prompt='a woman', negative='neg')),
        ('W4_lora_stack', {BBOX, Q_REALISM, Q_DETAIL, FACE_LORA, FACE_LORA2, POSE_LORA},
         dict(prompt='a woman', negative='neg', face_lora=stack,
              tuning={'krea2_realism_strength': 0.7, 'krea2_detailer_strength': 0.4})),
        # strength>0 なのにファイルが無い＝無通知スキップの可視化（2026-08-17 E2）
        ('W4b_lora_missing', {BBOX},
         dict(prompt='a woman', negative='neg', face_lora=face,
              tuning={'krea2_realism_strength': 0.7})),
        ('W5_act_scene', {BBOX, FACE_LORA},
         dict(prompt='a woman', negative='neg', face_lora=face, scene_type='sex')),
        ('W6_img2img', {BBOX}, dict(prompt='a woman', negative='neg',
                                    ref_image_path='krea2_ref_1.png', ref_denoise=0.5)),
        ('W7_fast', {BBOX}, dict(prompt='a woman', negative='neg',
                                 tuning={'krea2_fast': 1})),
        ('W8_nsfw_hairvae', {BBOX, NSFW_NUD3, HAIR_VAE},
         dict(prompt='a nude woman', negative='neg', scene_type='oral',
              tuning={'krea2_nud3_strength': 0.6, 'krea2_hair_vae': 1})),
    ]


class _Stop(Exception):
    pass


def _capture_prompt(**kw):
    """generate_krea2_discord を _build_krea2_wf の手前まで走らせて prompt / negative を捕まえる。"""
    got = {}

    def _spy(prompt, negative='', **rest):
        got['prompt'] = prompt
        got['negative'] = negative
        got['scene_type'] = rest.get('scene_type')
        raise _Stop()

    _orig = K._build_krea2_wf
    K._build_krea2_wf = _spy
    try:
        K.generate_krea2_discord(**kw)
    except _Stop:
        pass
    finally:
        K._build_krea2_wf = _orig
    return got


def _prompt_cases():
    face = [{'file': FACE_LORA, 'trigger': 'mika,', 'strength': 0.8}]
    return [
        ('P1_default', {}, dict(prompt='a woman in a cotton dress', seed=SEED)),
        ('P2_idol', {}, dict(prompt='a woman in a cotton dress', seed=SEED,
                             tuning={'krea2_idol': 1})),
        ('P3_camera', {}, dict(prompt='a woman in a cotton dress', seed=SEED,
                               user_text='ローアングルで全身', tuning={'krea2_camera': 1})),
        ('P4_gloss_stripped', {}, dict(prompt='a woman with shiny oily skin', seed=SEED)),
        ('P5_gloss_allowed', {}, dict(prompt='a woman with shiny oily skin', seed=SEED,
                                      allow_gloss=True)),
        ('P6_age33', {}, dict(prompt='a woman in a cotton dress', seed=SEED,
                              tuning={'krea2_age': 33})),
        ('P7_photoreal_flat', {}, dict(prompt='a woman in a cotton dress', seed=SEED,
                                       tuning={'krea2_photoreal_style': 1})),
        ('P8_adherence_pubic', {}, dict(prompt='a nude woman with thick pubic hair', seed=SEED)),
        ('P9_face_trigger', {FACE_LORA}, dict(prompt='a woman', seed=SEED, face_lora=face)),
        ('P10_vignette_on', {}, dict(prompt='a woman', seed=SEED, tuning={'krea2_vignette': 1})),
    ]


# ── 実行 ─────────────────────────────────────────────────────────────────
def build_all():
    out = {}
    for name, present, kw in _wf_cases():
        PRESENT.clear()
        PRESENT.update(present)
        kw = dict(kw)
        kw.setdefault('seed', SEED)
        out[name] = K._build_krea2_wf(**kw)
    for name, present, kw in _prompt_cases():
        PRESENT.clear()
        PRESENT.update(present)
        out[name] = _capture_prompt(**kw)
    return out


def main():
    _setup()
    try:
        got = build_all()
    finally:
        _teardown()

    if UPDATE or not os.path.exists(GOLDEN):
        os.makedirs(os.path.dirname(GOLDEN), exist_ok=True)
        with open(GOLDEN, 'w', encoding='utf-8', newline='\n') as f:
            json.dump(got, f, ensure_ascii=False, indent=1, sort_keys=True)
        print(('ゴールデンを更新しました: ' if UPDATE else 'ゴールデンを新規作成しました: ') + GOLDEN)
        print(f'  ケース {len(got)} 件')
        if not UPDATE:
            print('  ★ 次回からこれと突き合わせます。中身を必ず目で確認してからコミットすること。')
        return 0

    want = json.load(open(GOLDEN, encoding='utf-8'))
    print('=' * 70)
    print(f'[W/P] 凍結した出来上がりとの一致（{len(want)} ケース）')
    print('=' * 70)
    ck('G0 ケースの顔ぶれが同じ', sorted(want) == sorted(got),
       f'欠={sorted(set(want) - set(got))} 余={sorted(set(got) - set(want))}')
    for name in sorted(set(want) & set(got)):
        a = json.dumps(want[name], ensure_ascii=False, sort_keys=True)
        b = json.dumps(got[name], ensure_ascii=False, sort_keys=True)
        if a == b:
            ck(name, True)
        else:
            # どこが違うかを 1 行で出す（dict なら差分キー、文字列なら先頭の食い違い位置）
            detail = ''
            if isinstance(want[name], dict) and isinstance(got[name], dict):
                ka, kb = set(want[name]), set(got[name])
                diffk = sorted([k for k in ka & kb if want[name][k] != got[name][k]])
                detail = f'欠={sorted(ka - kb)} 余={sorted(kb - ka)} 差={diffk[:6]}'
            ck(name, False, detail or (a[:150] + ' != ' + b[:150]))

    print('=' * 70)
    if FAILS:
        print('FAILS:', FAILS)
        print('※ 意図して変えたなら --update で凍結し直す。意図していないなら移植が壊れている。')
        return 1
    print('ALL OK')
    return 0


if __name__ == '__main__':
    sys.exit(main())
