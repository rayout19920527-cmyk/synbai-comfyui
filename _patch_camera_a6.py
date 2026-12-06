# -*- coding: utf-8 -*-
"""Phase A / A6: /tune ノブ（_TUNE_RANGE）とサンプラープリセット（_SAMPLING_*）＋ /sampling の angle Choice。

重要: _SAMPLING_PRESETS / _SAMPLING_TUNE_KEYS / /sampling Choice は **base ノート**（Z5=cell5, Z7=cell7）由来で
_gen_unified_bridge.py には literal で存在しない。よって直接編集ではなく generator に repl_once 呼び出しを
新規追加して生成時にパッチする（base ノートは触らない）。_TUNE_RANGE は既存 repl_once の new 文字列内に
literal で在るので直接編集する。

真実のソース = _gen_unified_bridge.py。index 差し替え。CRLF は newline='\\r\\n' で保持。
"""
import ast

GEN = '_gen_unified_bridge.py'


def edit(old, new, tag):
    s = open(GEN, encoding='utf-8').read()
    n = s.count(old)
    assert n == 1, f'[{tag}] 期待 1 件だが {n} 件: {old[:70]!r}'
    s = s.replace(old, new)
    open(GEN, 'w', encoding='utf-8', newline='\r\n').write(s)
    print(f'  OK [{tag}]')


# ───────── 1) _TUNE_RANGE に 4 キー（既存 repl_once の new 文字列末尾へ・generator に literal 在り）─────────
edit(
    '    "    \'krea2_fd_face_denoise\': (0.0, 0.8),\\n"\n'
    '    "}\\n")\n',
    '    "    \'krea2_fd_face_denoise\': (0.0, 0.8),\\n"\n'
    '    "    \'krea2_camera\': (0, 1),\\n"\n'
    '    "    \'krea2_camera_strength\': (0.0, 2.0),\\n"\n'
    '    "    \'krea2_camera_focus_swap\': (0, 1),\\n"\n'
    '    "    \'krea2_anatomy\': (0, 1),\\n"\n'
    '    "}\\n")\n',
    'A6 _TUNE_RANGE 4 キー')

# ───────── 2-4) c5（base cell5 由来）を generator の repl_once 追加でパッチ ─────────
# _HEAVY_TOOLS コメントの直前に 3 本挿入する。
HEAVY_ANCHOR = "# _HEAVY_TOOLS に generate_krea2 を追加（1ターン1生成ガード対象）\n"
C5_INSERT = (
    "# 【Phase A A6】サンプラープリセット/キー（base cell5 由来）を unified 側で repl_once パッチ。\n"
    "c5 = repl_once(c5,\n"
    "    \"    'krea2_cfg', 'krea2_variance_strength',\\n\",\n"
    "    \"    'krea2_cfg', 'krea2_variance_strength', 'krea2_camera_strength',\\n\")\n"
    "c5 = repl_once(c5,\n"
    "    \"        'krea2_variance_strength': 6.0, 'krea2_fd_sampler': 'euler',\\n\",\n"
    "    \"        'krea2_variance_strength': 2.0, 'krea2_fd_sampler': 'euler',\\n\")\n"
    "c5 = repl_once(c5,\n"
    "    \"        'krea2_variance_strength': 10.0, 'krea2_fd_sampler': 'euler',\\n\"\n"
    "    \"        'krea2_fd_scheduler': 'simple', 'krea2_fd_steps': 6,\\n\"\n"
    "    \"    },\\n\"\n"
    "    \"}\\n\",\n"
    "    \"        'krea2_variance_strength': 10.0, 'krea2_fd_sampler': 'euler',\\n\"\n"
    "    \"        'krea2_fd_scheduler': 'simple', 'krea2_fd_steps': 6,\\n\"\n"
    "    \"    },\\n\"\n"
    "    \"    'angle': {\\n\"\n"
    "    \"        'label': 'アングル強制（cfg>1で negative live・step 約2倍のコスト）',\\n\"\n"
    "    \"        'sampler_name': 'euler', 'scheduler': 'simple', 'steps': 12, 'detailer_steps': 10,\\n\"\n"
    "    \"        'krea2_sampler': 'euler', 'krea2_scheduler': 'simple',\\n\"\n"
    "    \"        'krea2_steps': 16, 'krea2_pass2_steps': 5, 'krea2_cfg': 1.4,\\n\"\n"
    "    \"        'krea2_variance_strength': 0.0, 'krea2_camera_strength': 2.0,\\n\"\n"
    "    \"        'krea2_fd_sampler': 'euler', 'krea2_fd_scheduler': 'simple', 'krea2_fd_steps': 10,\\n\"\n"
    "    \"    },\\n\"\n"
    "    \"}\\n\")\n"
)
edit(HEAVY_ANCHOR, C5_INSERT + HEAVY_ANCHOR, 'A6 c5 サンプラー repl_once 3 本')

# ───────── 5) /sampling の Choice に angle（c8＝base cell7 由来）を repl_once 追加 ─────────
HOOK = "c8 = c8.replace(CKPT_RST_OLD, CKPT_RST_NEW, 1)\n"
C8_INSERT = (
    "c8 = c8.replace(CKPT_RST_OLD, CKPT_RST_NEW, 1)\n"
    "# 【Phase A A6】/sampling ドロップダウンに angle プリセットを追加（無いと選べない）。\n"
    "c8 = repl_once(c8,\n"
    "    \"    app_commands.Choice(name='高速', value='fast'),\\n\"\n"
    "    \"])\\n\"\n"
    "    \"async def cmd_sampling(\",\n"
    "    \"    app_commands.Choice(name='高速', value='fast'),\\n\"\n"
    "    \"    app_commands.Choice(name='アングル強制', value='angle'),\\n\"\n"
    "    \"])\\n\"\n"
    "    \"async def cmd_sampling(\")\n"
)
edit(HOOK, C8_INSERT, 'A6 /sampling Choice angle')

# ───────── 検証 ─────────
ast.parse(open(GEN, encoding='utf-8').read())
print('OK: _gen_unified_bridge.py は構文 valid')
