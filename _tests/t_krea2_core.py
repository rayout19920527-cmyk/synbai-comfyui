# -*- coding: utf-8 -*-
"""h3_server/krea2_core.py（bridge_body.py から切り出した Krea2 生成コア）の回帰テスト。

  A*  … 抽出の不変条件（discord 無し・import 時に 8188 を叩かない・設定が解決できる）
  B*  … 意図した差分だけが元コードと違う（AST 正規化して関数単位で突合。allowlist 以外は FAIL）
  C*  … 実 import での挙動（ComfyUI 無し）

使い方: プロジェクトルートで  python -X utf8 _tests/t_krea2_core.py
元ファイル C:/synbai/bridge_body.py が無い環境では B* をスキップする
（Phase 5 で bridge を消したあとは自動的に SKIP へ劣化する。behavior の砦は t_krea2_wf_golden.py）。
"""
import ast
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CORE = os.path.join(ROOT, 'h3_server', 'krea2_core.py')
BRIDGE = os.environ.get('SYNBAI_KREA2_BRIDGE', 'C:/synbai/bridge_body.py')

FAILS = []


def ck(name, cond, extra=''):
    print(('  OK   ' if cond else '  FAIL ') + name
          + (('   ' + str(extra)[:300]) if (extra and not cond) else ''))
    if not cond:
        FAILS.append(name)


SRC = open(CORE, encoding='utf-8').read()
TREE = ast.parse(SRC)

print('=' * 70)
print('[A] 抽出の不変条件')
print('=' * 70)
ck('A1 import discord が無い', 'import discord' not in SRC)
ck('A2 channel.send が無い', 'channel.send' not in SRC)
ck('A3 synbai_discord 表記が無い', 'synbai_discord' not in SRC)
ck('A4 /pose 依存（globals _get_pose）が無い', "globals().get('_get_pose')" not in SRC)
ck('A5 旧 _krea2_resolve_ref_image が無い', 'def _krea2_resolve_ref_image' not in SRC)

# import 時に 8188 を叩かないこと＝トップレベルに requests.get が無い
_top = [n for n in TREE.body if not isinstance(n, (ast.FunctionDef, ast.ClassDef))]
_top_src = '\n'.join(ast.unparse(n) for n in _top)
ck('A6 トップレベルで object_info を叩かない', '/object_info' not in _top_src, _top_src[-200:])

for fn in ('_build_krea2_wf', 'generate_krea2_discord', '_krea2_age_anchor', '_krea2_strip_gloss',
           '_krea2_camera_spec', '_krea2_is_act_scene', '_krea2_resolve_face_trigger',
           '_trigger_present', '_ensure_model_local', '_ensure_ckpt_local', '_lora_wf_name',
           '_node_ok', '_prompt_adherence_clauses', '_submit_workflow_krea2',
           '_wait_for_completion_image_krea2', '_krea2_channel_loras', '_get_effective_tuning',
           '_set_tuning', '_scan_ckpts_by_arch', '_ckpt_arch_probe', '_krea2_prompt_is_nude',
           '_krea2_user_wants_gloss', '_krea2_explain_prompt_error', '_krea2_format_exec_error',
           '_krea2_find_queued_pid', '_list_lora_files', '_lora_category', '_lora_fix_path',
           # 移植で足したもの
           '_krea2_stage_ref_image', 'node_report', 'refresh_checkpoints', 'refresh_node_types',
           'set_output_dir', '_mark_session_dirty', '_resolve_engine'):
    ck(f'A7 def {fn} がある', f'def {fn}(' in SRC)

ck('A8 KREA2_POD_PROMPT = True（既定を変えない）',
   re.search(r'^KREA2_POD_PROMPT = True', SRC, re.M) is not None)
ck('A9 _ANATOMY_CLAUSE がある', '_ANATOMY_CLAUSE = (' in SRC)
ck('A10 generate_krea2 の別名がある', re.search(r'^generate_krea2 = generate_krea2_discord', SRC, re.M) is not None)

print('=' * 70)
print('[B] 元コードとの差分は allowlist の関数だけ')
print('=' * 70)
# 意図して変えた関数。理由を必ず書く（増やすときは「なぜ逐語でないのか」を説明できること）。
ALLOW = {
    '_node_ok',                # import 時の 8188 プローブ（8 秒ブロック）を初回呼び出しへ遅延させた
    '_submit_workflow_krea2',  # client_id の 'synbai_discord_krea2' → 'synbai_h3server_krea2'
    '_mark_session_dirty',     # bridge は Drive 永続化レイヤー。ここでは no-op のフック（krea2_state が差し替える）
    '_resolve_engine',         # チャンネル統合でエンジンは krea2 の 1 つだけ（bridge は z_image と切替）
}
if os.path.exists(BRIDGE):
    _b = ast.parse(open(BRIDGE, encoding='utf-8').read())

    def _funcs(tree):
        out = {}
        for n in tree.body:
            if isinstance(n, ast.FunctionDef):
                out[n.name] = ast.unparse(n)     # 同名が 2 度定義されていれば後勝ち（Python と同じ）
        return out

    fb, fc = _funcs(_b), _funcs(TREE)
    common = sorted(set(fb) & set(fc))
    ck('B1 共通関数が十分にある（抽出時 59）', len(common) >= 55, len(common))
    diff = sorted(n for n in common if fb[n] != fc[n])
    unexpected = [n for n in diff if n not in ALLOW]
    ck('B2 allowlist 外の関数が元と一致', not unexpected, unexpected)
    ck('B3 allowlist の関数は実際に変わっている（変えたつもりが無変更＝抽出漏れ）',
       set(diff) == set(ALLOW), sorted(set(ALLOW) ^ set(diff)))

    # 画質を決める関数は「1 バイトも同じ」であることを名指しで守る
    for name in ('_build_krea2_wf', 'generate_krea2_discord', '_krea2_age_anchor',
                 '_krea2_strip_gloss', '_krea2_camera_spec', '_krea2_is_act_scene',
                 '_krea2_resolve_face_trigger', '_trigger_present', '_prompt_adherence_clauses',
                 '_krea2_prompt_is_nude', '_wait_for_completion_image_krea2',
                 '_ensure_model_local', '_lora_wf_name', '_krea2_channel_loras',
                 '_get_effective_tuning', '_ckpt_arch_probe', '_scan_ckpts_by_arch'):
        ck(f'B4 {name} は元と一致', name in fc and fb.get(name) == fc.get(name))

    # 定数（プロンプトに直接乗る文字列）も一致すること
    def _consts(tree, names):
        out = {}
        for n in tree.body:
            if isinstance(n, ast.Assign):
                for t in n.targets:
                    if isinstance(t, ast.Name) and t.id in names:
                        out[t.id] = ast.unparse(n)
        return out

    WANT = {'_KREA2_NEGATIVE_BASE', '_KREA2_NEG_YOUNG', '_KREA2_NEG_MATURE',
            '_KREA2_PHOTOREAL_CLAUSE', '_KREA2_PHOTOREAL_CLAUSE_FLAT', '_KREA2_IDOL_CLAUSE',
            '_KREA2_IDOL_FACE_CLAUSE', '_KREA2_IDOL_MARKERS', '_KREA2_PHOTOREAL_MARKERS',
            '_KREA2_FACE_MARKERS', '_KREA2_MULTI_BODY_CLAUSE', '_KREA2_ANATOMY_FALLBACK',
            '_KREA2_HAND_CLAUSE', '_ANATOMY_CLAUSE', '_KREA2_QUALITY_LORAS', '_KREA2_NSFW_LORAS',
            '_KREA2_TE_NAME', 'LORA_TRIGGERS', 'PROMPT_TUNING', '_SAMPLING_PRESETS'}
    cb, cc = _consts(_b, WANT), _consts(TREE, WANT)
    _miss = sorted(WANT - set(cc))
    ck('B5 プロンプト定数が全部ある', not _miss, _miss)
    _cdiff = sorted(n for n in (set(cb) & set(cc)) if cb[n] != cc[n])
    ck('B6 プロンプト定数が元と一致', not _cdiff, _cdiff)

    # _TUNE_RANGE は bridge で 2 回定義され、有効なのは後者。後者と一致すること。
    _tr_b = [ast.unparse(n) for n in _b.body
             if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == '_TUNE_RANGE'
                                                  for t in n.targets)]
    _tr_c = [ast.unparse(n) for n in TREE.body
             if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == '_TUNE_RANGE'
                                                  for t in n.targets)]
    ck('B7 bridge の _TUNE_RANGE は 2 回定義（既知の罠）', len(_tr_b) == 2, len(_tr_b))
    ck('B8 core は 1 回だけ定義し、bridge の後者と一致',
       len(_tr_c) == 1 and _tr_c[0] == _tr_b[-1], (len(_tr_c), _tr_c[:1] == _tr_b[-1:]))
else:
    print('  SKIP  元ファイルが無いので B* を省略:', BRIDGE)

print('=' * 70)
print('[C] 実 import での挙動（ComfyUI 無し）')
print('=' * 70)
sys.path.insert(0, ROOT)
try:
    from h3_server import krea2_core as K
    ck('C1 import できる', True)
except Exception as e:
    ck('C1 import できる', False, repr(e))
    K = None

if K is not None:
    ck('C2 import でノードプローブをしない', K._NODE_TYPES_PROBED is False)
    ck('C3 COMFY_PORT は 8188（画像レーン）', K.COMFY_PORT == 8188)
    ck('C4 output_dir が data/outputs（gpu_broker の --output-directory と一致）',
       K.output_dir.endswith('/data/outputs'), K.output_dir)
    ck('C5 _TUNE_RANGE に krea2 キーが揃っている',
       {'krea2_2pass', 'krea2_steps', 'krea2_cfg', 'krea2_idol', 'krea2_fast',
        'krea2_face_strength', 'krea2_act_face_scale'} <= set(K._TUNE_RANGE))
    ck('C6 _set_tuning が未知キーを拒否', K._set_tuning(0, 'no_such_key', 1).startswith('❌'))
    _r = K._set_tuning(0, 'krea2_steps', 999)      # 範囲外はクランプして実値を返す契約
    ck('C7 _set_tuning が範囲でクランプ', '20' in _r and _r.startswith('✅'), _r)
    K._tuning_by_channel.clear()
    ck('C8 _get_effective_tuning が PROMPT_TUNING を土台にする',
       K._get_effective_tuning(0).get('photoreal') == 1)
    # 艶語サニタイザ（AI 感対策の要。濡れ肌と逆光ハイライトは残す）
    _o, _rm = K._krea2_strip_gloss('a woman with shiny oily skin and specular highlights')
    ck('C9 艶語は落ちる', 'shiny' not in _o and 'oily' not in _o, _o)
    ck('C10 逆光ハイライトは残る', 'specular highlights' in _o, _o)
    _o2, _rm2 = K._krea2_strip_gloss('glistening wet skin with water droplets')
    ck('C11 濡れ肌は落とさない', _o2 == 'glistening wet skin with water droplets' and not _rm2, _o2)
    # 年齢アンカー
    _a, _n = K._krea2_age_anchor(21)
    ck('C12 21 歳は youthful girl + 若さ negative', 'youthful Japanese girl' in _a and 'old, aged' in _n)
    _a2, _n2 = K._krea2_age_anchor(33)
    ck('C13 33 歳は mature + 童顔 negative', 'around 33 years old' in _a2 and 'childish face' in _n2)
    # カメラは Pod モードで既定 OFF（2026-08-30 に「全生成が同じ構図」の原因として切った）
    ck('C14 Pod モードではカメラ注入が既定 OFF',
       K._krea2_camera_spec('low angle full body shot', 'ローアングルで全身', {}) is None)
    ck('C15 /tune krea2_camera 1 で復帰',
       (K._krea2_camera_spec('x', 'ローアングルで全身', {'krea2_camera': 1}) or {}).get('height') == 'low')
    # トリガー解決（捏造しない）
    ck('C16 登録済みトリガーを引く',
       K._krea2_resolve_face_trigger({'file': 'krea2/kira-krea2-face.safetensors'}) == 'kira_krea2,')
    ck('C17 未登録・非学習命名はトリガーを作らない',
       K._krea2_resolve_face_trigger({'file': 'krea2/Krea2-realism-V1.safetensors'}) is None)
    ck('C18 学習命名からは導出する',
       K._krea2_resolve_face_trigger({'file': 'krea2/mika_krea2_rank32_s3000.safetensors'}) == 'mika,')
    # 参照画像のステージング（/pose の置き換え）
    ck('C19 参照画像が無ければ None', K._krea2_stage_ref_image(None) is None)
    ck('C20 存在しないパスなら None', K._krea2_stage_ref_image('C:/no/such/file.png') is None)

print('=' * 70)
if FAILS:
    print('FAILS:', FAILS)
    sys.exit(1)
print('ALL OK')
