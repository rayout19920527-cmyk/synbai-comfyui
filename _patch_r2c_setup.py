# -*- coding: utf-8 -*-
"""R2-C setup: control union モデル + model_patches コピー対応。
- base bridge cell2: MODEL_SUBDIRS に model_patches
- base setup cell3: makedirs に model_patches / cell1 MODELS に control union(既定 False=873de5f非対応)
- unified setup generator: makedirs ×2 に model_patches / MODELS に control union(既定 True)
"""
import json

CN_FILE = 'Z-Image-Turbo-Fun-Controlnet-Union-2.1-2602-8steps.safetensors'
CN_URL = ('https://huggingface.co/alibaba-pai/Z-Image-Turbo-Fun-Controlnet-Union/'
          'resolve/main/' + CN_FILE)


def cn_entry(enabled):
    e = 'True' if enabled else 'False'
    return (
        '    # ── ControlNet union（体位強制・ZImageFunControlnet 用）→ model_patches/ ──\n'
        '    # ★ HF repo の実ファイル名を確認し URL を合わせること。bridge cell4 _CONTROLNET_UNION と一致必須。\n'
        '    "zimage_controlnet_union": {\n'
        f'        "enabled": {e},\n'
        '        "type": "controlnet",\n'
        '        "description": "Z-Image Turbo Fun ControlNet Union 2.1 (体位/depth/canny)",\n'
        '        "files": [\n'
        f'            {{"url": "{CN_URL}",\n'
        f'             "dest": "model_patches/{CN_FILE}"}},\n'
        '        ],\n'
        '    },\n'
    )


ZIT_CLOSE = ('             "dest": "loras/(ZIT)_Breast-Slider.safetensors"},\n'
             '        ],\n'
             '    },\n'
             '}')


def rep(s, old, new, n=1):
    c = s.count(old)
    assert c == n, f'期待 {n} だが {c}:\n{old[:120]!r}'
    return s.replace(old, new)


# ---- base bridge cell2: MODEL_SUBDIRS ----
NB = 'synbai_discord_bridge.ipynb'
nb = json.load(open(NB, encoding='utf-8'))
c2 = ''.join(nb['cells'][2]['source'])
c2 = rep(c2,
    "MODEL_SUBDIRS = ['diffusion_models', 'text_encoders', 'vae', 'checkpoints', 'loras', 'clip']",
    "MODEL_SUBDIRS = ['diffusion_models', 'text_encoders', 'vae', 'checkpoints', 'loras', 'clip', 'model_patches']")
nb['cells'][2]['source'] = [c2]
json.dump(nb, open(NB, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('✅ base bridge cell2 MODEL_SUBDIRS += model_patches')

# ---- base setup: cell3 makedirs + cell1 MODELS(control union, 既定 False) ----
NB = 'synbai_comfyui_setup.ipynb'
nb = json.load(open(NB, encoding='utf-8'))
c1 = ''.join(nb['cells'][1]['source'])
c3 = ''.join(nb['cells'][3]['source'])
c3 = rep(c3,
    "for sub in ['diffusion_models', 'text_encoders', 'vae', 'checkpoints', 'loras', 'clip']:",
    "for sub in ['diffusion_models', 'text_encoders', 'vae', 'checkpoints', 'loras', 'clip', 'model_patches']:")
c1 = rep(c1, ZIT_CLOSE, ZIT_CLOSE[:-1] + cn_entry(False) + '}')
nb['cells'][1]['source'] = [c1]
nb['cells'][3]['source'] = [c3]
json.dump(nb, open(NB, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('✅ base setup: makedirs + MODELS(control union enabled=False)')

# ---- unified setup generator: makedirs ×2 + MODELS(control union, 既定 True) ----
P = '_gen_unified_bridge_setup.py'
g = open(P, encoding='utf-8').read()
g = rep(g,
    "for sub in ['diffusion_models', 'text_encoders', 'vae', 'checkpoints', 'loras', 'clip', 'ultralytics']:",
    "for sub in ['diffusion_models', 'text_encoders', 'vae', 'checkpoints', 'loras', 'clip', 'ultralytics', 'model_patches']:")
g = rep(g,
    "for sub in ['diffusion_models', 'text_encoders', 'vae', 'checkpoints', 'loras', 'clip']:",
    "for sub in ['diffusion_models', 'text_encoders', 'vae', 'checkpoints', 'loras', 'clip', 'model_patches']:")
g = rep(g, ZIT_CLOSE, ZIT_CLOSE[:-1] + cn_entry(True) + '}')
open(P, 'w', encoding='utf-8').write(g)
print('✅ unified setup generator: makedirs + MODELS(control union enabled=True)')
