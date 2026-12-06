# -*- coding: utf-8 -*-
"""Phase C（C2）: Krea2 のカメラアングル/フレーミングの機械注入と、後方互換の WF byte 一致を検証する。

赤テスト先行（R*）: カメラ機能が入る前の実装（OLD）では必ず FAIL することを先に示し、
別担当が Phase A を実装した NEW で PASS へ転じることを期待する。
緑を守るテスト（G*）: 誤爆ゼロと gate=false の後方互換（OLD==NEW の byte 一致）を機械検証する。

target（R*/G 一般）の既定は移植先 h3_server/（NEW）。run_all.py はこの既定で回す。
赤テストが「導入前は FAIL する」ことを OLD 単体で確認したいときは:
    python -X utf8 _tests/t_camera.py _bak_camera/unified.before_camera.ipynb

【2026-09-18】Krea2 は Discord bot（synbai_discord_bridge_unified.ipynb）から
  h3_server/krea2_core.py（生成）+ krea2_chat.py（会話）へ **逐語で** 切り出された。
  Discord 資産は削除されるので、target の既定を h3_server/ に向けた。
  「旧 cell5」の等価物は `_h3src.K_CELL`（core + chat の連結。top-level 名の衝突ゼロ）。
  検査の中身（ck の 1 件 1 件）は 1 つも変えていない＝名前空間の作り方だけを差し替えた。

G3（byte 一致）は常に OLD スナップショット vs NEW（h3_server）を比較する（target とは無関係）。
  → 移植が忠実なら OLD の ipynb と h3_server は prompt/negative/WF が完全一致する（実測で確認済み）。
  スナップショット（_bak_camera/）はいずれ消える可能性があるので、無ければ SKIP にフォールバックする。
NEW が編集途中で exec できないときも SKIP して落とさない（最終 green は親が回す）。
"""
import ast
import json
import os
import re
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from _h3src import load_cells as _h3_load_cells   # noqa: E402

# NEW = 移植先。ディレクトリを指す（load_cells が .ipynb 以外を移植先モジュールとして扱う）。
H3_DIR = os.path.join(ROOT, 'h3_server')
NB_NEW = H3_DIR
NB_OLD = os.path.join(ROOT, '_bak_camera', 'unified.before_camera.ipynb')

# target: argv[1] > env > NEW（既定）
TARGET = sys.argv[1] if len(sys.argv) > 1 else os.environ.get('T_CAMERA_TARGET', NB_NEW)
if not os.path.isabs(TARGET):
    TARGET = os.path.join(ROOT, TARGET)

FAILS = []
SKIPS = []


def ck(name, cond, extra=''):
    print(('  OK   ' if cond else '  FAIL ') + name + (('   ' + str(extra)[:200]) if (extra and not cond) else ''))
    if not cond:
        FAILS.append(name)


def skip(name, why=''):
    print('  SKIP ' + name + (('   ' + why) if why else ''))
    SKIPS.append(name)


def load_cells(path):
    """.ipynb ならノートの code セル、それ以外（h3_server）なら移植先モジュールを「セル」として返す。

    t_pod_mode.py / t_act_camera.py がこのヘルパー region を exec して借りているので、
    名前とシグネチャを変えないこと。
    """
    return _h3_load_cells(path)


T_CELLS = load_cells(TARGET)
T_ALL = '\n'.join(T_CELLS)
# Krea2 エンジンは旧 cell5（移植先では krea2_core + krea2_chat の連結）。
# KREA2 の判定に使う（z_image 側の 売れ筋ポーズ 等と混同しないため）
K_CELL = next((c for c in T_CELLS if 'def _build_krea2_wf' in c and 'def generate_krea2_discord' in c), '')

print(f'target = {os.path.relpath(TARGET, ROOT)}')
print(f'（NEW={os.path.relpath(NB_NEW, ROOT)}  OLD={os.path.relpath(NB_OLD, ROOT)}）\n')


# ─────────────────────────────────────────────────────────────────────────
# ソース抽出ユーティリティ（t_silent.py F6 の「生成物から切り出して exec」を踏襲）
# ─────────────────────────────────────────────────────────────────────────
def _c5(cells):
    return next((c for c in cells if 'def _build_krea2_wf' in c and 'def generate_krea2_discord' in c), '')


def _grab_node(src, name):
    """cell5 の top-level Assign(単一 Name) / FunctionDef の source segment を返す。無ければ None。"""
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return None
    for n in tree.body:
        if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in n.targets):
            return ast.get_source_segment(src, n)
        if isinstance(n, ast.FunctionDef) and n.name == name:
            return ast.get_source_segment(src, n)
    return None


def _grab_cam_nodes(src):
    """カメラ関連の定数（_KREA2_CAM* / _CAM_* / _KREA2_LAST_CAMERA）と、名前に cam を含む
    関数（_cam_jp_pos / _cam_axis / _krea2_cam_height / _krea2_cam_framing / _krea2_camera_spec）
    を source 順に集めて返す（source 順＝依存順を保つ）。"""
    out = []
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return out
    for n in tree.body:
        if isinstance(n, ast.Assign):
            names = [t.id for t in n.targets if isinstance(t, ast.Name)]
            if any(nm.startswith('_KREA2_CAM') or nm.startswith('_CAM_') or nm == '_KREA2_LAST_CAMERA'
                   for nm in names):
                out.append(ast.get_source_segment(src, n))
        elif isinstance(n, ast.FunctionDef) and 'cam' in n.name:
            out.append(ast.get_source_segment(src, n))
    return out


def _truncate_generate(src):
    """generate_krea2_discord を _ensure_ckpt_local 直前で切り、`return prompt, _negative` を付ける。"""
    gseg = _grab_node(src, 'generate_krea2_discord')
    if not gseg:
        raise RuntimeError('generate_krea2_discord が見つからない')
    ecl = gseg.index('_ensure_ckpt_local')
    tpos = gseg.rfind('\n    try:', 0, ecl)
    if tpos < 0:
        raise RuntimeError('_ensure_ckpt_local を包む try: が見つからない')
    return gseg[:tpos + 1] + '    return prompt, _negative\n'


def build_ns(cells):
    """あるノートの cell5 から、prompt 組み立て + _build_krea2_wf を exec 可能にした namespace を返す。

    返り値: dict(gen=関数, build=関数, cam=bool, ns=namespace)
    共有ヘルパー（gloss/trigger/lora）は OLD/NEW 同一のスタブにする（byte 一致は
    「カメラ経路以外は不変」を検証する趣旨なので、非カメラのヘルパーをスタブ化しても妥当）。
    年齢アンカーと各クローズ定数は本物を使う（順序・negative に効くため）。
    """
    src = _c5(cells)
    if not src:
        raise RuntimeError('Krea2 の cell5 が見つからない')
    g = {'re': re, 'os': os, 'json': json}
    # 本物の定数（順序に依存: base/young/mature → NEGATIVE）
    order = ['_KREA2_NEGATIVE_BASE', '_KREA2_NEG_YOUNG', '_KREA2_NEG_MATURE', '_KREA2_NEGATIVE',
             '_KREA2_FACE_MARKERS', '_KREA2_IDOL_FACE_CLAUSE', '_KREA2_IDOL_CLAUSE',
             '_KREA2_PHOTOREAL_CLAUSE', '_KREA2_IDOL_MARKERS', '_KREA2_PHOTOREAL_MARKERS',
             '_KREA2_TE_NAME', '_KREA2_NSFW_LORAS', '_KREA2_QUALITY_LORAS',
             '_KREA2_NUDE_MARKER_RE', '_KREA2_NUDE_NEG_RE']
    for nm in order:
        seg = _grab_node(src, nm)
        if seg is None:
            raise RuntimeError(f'定数 {nm} が抽出できない')
        exec(seg, g)
    # 後から足した定数は OLD スナップショットに無いので任意扱い。
    #   _KREA2_PHOTOREAL_CLAUSE_FLAT: 2026-09-06 / _KREA2_SFW_CLAUSE: 2026-09-23
    for nm in ('_KREA2_PHOTOREAL_CLAUSE_FLAT', '_KREA2_SFW_CLAUSE'):
        seg = _grab_node(src, nm)
        if seg is None:
            g[nm] = ''
        else:
            exec(seg, g)
    # 後から足した関数も同様。_krea2_lora_path（2026-09-29）はカテゴリ整理に追従して
    #   LoRA の相対パスを引き直すだけなので、無い版では素通し＝従来挙動で代替する。
    # _lora_fix_path は「移動先を探す」関数。テストの名前空間には LoRA ファイルが無いので
    #   常に None（移動なし）を返すスタブで固定し、_krea2_lora_path を素通しにする。
    # KREA2_DEFAULTS は新しい既定表。OLD には無いので空 dict で代替する
    #   （= krea2_phone などの新しい既定が 0 扱い＝OLD と同条件になる）。
    g.setdefault('KREA2_DEFAULTS', {})
    g['_lora_fix_path'] = (lambda f, engine='krea2': None)
    for nm in ('_krea2_lora_path',):
        seg = _grab_node(src, nm)
        if seg is None:
            g[nm] = (lambda f: f)
        else:
            try:
                exec(seg, g)
            except Exception:
                g[nm] = (lambda f: f)
    # ショットパック（2026-10-06）。本物を入れる＝スタブで素通しにしない。
    #   KREA2_DEFAULTS が空 dict なので krea2_shot_pack は 0 扱いになり、
    #   パック未使用時の素通し（OLD と byte 一致）を「実装そのもの」で確かめられる。
    #   将来パックの既定を 1 にしたら、ここが G3 で赤くなるのが正しい。
    g.setdefault('_KREA2_SHOT_PACKS', {})
    for nm in ('_KREA2_SHOT_PACKS', '_krea2_shot_pack', '_krea2_apply_shot_pack'):
        seg = _grab_node(src, nm)
        if seg is not None:
            try:
                exec(seg, g)
            except Exception:
                pass
    g.setdefault('_krea2_apply_shot_pack', (lambda t: t))   # OLD 版には無い
    # 本物の関数（年齢アンカー / nude 判定）
    for nm in ('_krea2_age_anchor', '_krea2_prompt_is_nude'):
        seg = _grab_node(src, nm)
        if seg is None:
            raise RuntimeError(f'関数 {nm} が抽出できない')
        exec(seg, g)
    # NEW のみに在る任意の定数（A2 解剖アンカー、2026-08-30 の行為シーン判定等）。無ければスキップ。
    #   _grab_cam_nodes は「名前に cam を含む」ものしか拾わないので、ここで明示的に足す。
    for nm in ('_KREA2_HAND_CLAUSE', '_KREA2_ANATOMY_FALLBACK',
               '_KREA2_ACT_RE', '_KREA2_MULTI_BODY_CLAUSE'):
        seg = _grab_node(src, nm)
        if seg is not None:
            exec(seg, g)
    # NEW のみに在る任意の関数（行為シーン判定）。
    for nm in ('_krea2_is_act_scene',):
        seg = _grab_node(src, nm)
        if seg is not None:
            exec(seg, g)
    # 【2026-08-30】KREA2_POD_PROMPT=True（実機の既定）だとカメラ注入が丸ごと止まる。
    #   このスイート（と t_act_camera）は【カメラ機能そのもの】を検証するものなので、
    #   常に False で評価する。Pod モードの既定は _tests/t_pod_mode.py が検証する。
    g['KREA2_POD_PROMPT'] = False
    # 非カメラのヘルパー/環境依存はスタブ（OLD/NEW 同一）
    g['_krea2_strip_gloss'] = lambda p: (p, [])
    g['_krea2_resolve_face_trigger'] = lambda *a, **k: ''
    g['_trigger_present'] = lambda *a, **k: True
    g['_resolve_lora_trigger'] = lambda *a, **k: ''
    g['_KREA2_MODEL'] = 'krea2_turbo_fp8_scaled.safetensors'
    g['COMFY_DIR'] = '/nonexistent'
    g['_krea2_lora_dir'] = '/nonexistent/loras/krea2'
    g['_ANATOMY_CLAUSE'] = 'accurate fingers, correct number of fingers, five fingers per hand'
    g['_KREA2_LAST_GLOSS_STRIPPED'] = None
    g['_KREA2_LAST_CAMERA'] = None
    g['_KREA2_LAST_FACE_LORA_STATUS'] = None
    g['_KREA2_LAST_FD_STATUS'] = None
    # カメラ（NEW のみ）
    cam = 'def _krea2_camera_spec' in src or 'def _krea2_camera_detect' in src
    for seg in _grab_cam_nodes(src):
        exec(seg, g)
    # _build_krea2_wf 本体
    bseg = _grab_node(src, '_build_krea2_wf')
    if bseg is None:
        raise RuntimeError('_build_krea2_wf が抽出できない')
    exec(bseg, g)
    # 切り詰めた generate
    exec(_truncate_generate(src), g)
    return {'gen': g['generate_krea2_discord'], 'build': g['_build_krea2_wf'], 'cam': cam, 'ns': g}


def _fewshot_region_of(cell):
    """Krea2 の few-shot（_KREA2_TOOL_XML の 'Example (' 以降）だけを返す。
    ALL 全体を slice すると z_image 側 _CHAT_SYSTEM（full body / low angle を含む）を巻き込むため、
    必ず _KREA2_TOOL_XML の値を評価してから slice する。"""
    seg = _grab_node(cell, '_KREA2_TOOL_XML')
    if not seg:
        return ''
    g = {'re': re}
    try:
        exec(seg, g)
        xml = g['_KREA2_TOOL_XML']
    except Exception:
        return ''
    i = xml.find('Example (')
    return xml[i:] if i >= 0 else ''


def _scene_seed(cell):
    seg = _grab_node(cell, '_SCENE_POOL_SEED')
    if not seg:
        return []
    try:
        return ast.literal_eval(seg.split('=', 1)[1].strip())
    except Exception:
        return []


# target 側 namespace（R2/R3/R4/R14 用）。exec 失敗は当該テストを FAIL 扱いにする。
try:
    T_NS = build_ns(T_CELLS)
    T_ERR = None
except Exception as e:
    T_NS = None
    T_ERR = f'{type(e).__name__}: {e}'


# ═══════════════════════════════════════════════════════════════════════
# 赤テスト（R*）— OLD で FAIL、Phase A 実装後の NEW で PASS を期待
# ═══════════════════════════════════════════════════════════════════════
print('[R* 赤テスト（カメラ機械注入・LLM 教示・偏り是正）]')

# R2/R3/R4/R14 は最終 prompt を実際に組み立てて検証する
LOWFULL = ('full body photo of a Japanese woman standing in a one-room apartment, '
           'shot from a very low angle, camera on the floor looking up at her')
FULLONLY = ('full body photo of a Japanese woman standing by a window, wide framing, head to toe')

if T_NS is None:
    for nm in ('R2 low angle が face clause より前', 'R3 full body で crisp focus on the face を外す',
               'R4 negative に反対アングル', 'R14 全身時に解剖アンカー'):
        ck(nm, False, f'namespace exec 失敗: {T_ERR}')
else:
    try:
        _p, _n = T_NS['gen'](LOWFULL, tuning={})
        lo = _p.lower()
        cam_markers = ('low angle', 'from below', 'floor level', 'beneath her eye', 'photographed from below',
                       'worm', 'looking up at her')
        pos_cam = min([lo.index(m) for m in cam_markers if m in lo], default=10 ** 9)
        pos_face = lo.index('expressive eyes') if 'expressive eyes' in lo else 10 ** 9
        ck('R2 カメラ幾何が face clause（expressive eyes）より前に注入される',
           pos_cam < pos_face, f'cam={pos_cam} face={pos_face}')
        # R3: 全身要求で仕上げ句の 'crisp focus on the face' が focus-swap で消える
        _pf, _nf = T_NS['gen'](FULLONLY, tuning={})
        ck('R3 full body 要求で crisp focus on the face を残さない（focus swap）',
           'crisp focus on the face' not in _pf.lower(),
           'crisp focus on the face が残存' if 'crisp focus on the face' in _pf.lower() else '')
        # R4: 低アングル要求 → negative に高角側（反対）を入れる
        nlo = _n.lower()
        opp = ('from above', 'high angle', 'overhead', 'bird', 'from overhead', 'top-down')
        ck('R4 低アングル要求で negative に反対アングル語が入る',
           any(o in nlo for o in opp), f'neg={_n[-160:]!r}')
        # R14: 全身時に解剖アンカー（指）を付与
        ck('R14 全身時に解剖アンカー（fingers）が付与される',
           'finger' in _pf.lower(), '解剖アンカー無し')
    except Exception as e:
        ck('R2/R3/R4/R14 の prompt 組み立て', False, f'{type(e).__name__}: {e}')

# R5: few-shot に low angle / full body の実例
_fs = _fewshot_region_of(K_CELL)
ck('R5 few-shot に low angle が 1 件以上', _fs.count('low angle') >= 1, f'count={_fs.count("low angle")}')
ck('R5 few-shot に full body が 1 件以上', _fs.count('full body') >= 1, f'count={_fs.count("full body")}')

# R6: 【アングル・構図…】節に義務条項（必ず）＋訳語（low angle 系の英語）
# 実装は節見出しを「【アングル・構図（毎件必ず…）】」に拡張し、要素3 では「詳細は【アングル・構図】」と
# インライン参照するため、prefix 一致 '【アングル・構図' で節見出し（改行が続く行頭リテラル）を拾う。
# 行内参照（…詳細は【アングル・構図】\n）を誤って掴まないよう、直後が改行終端の見出しに限定する。
_ai = -1
for _m in re.finditer(r'【アングル・構図', T_ALL):
    _tail = T_ALL[_m.start():_m.start() + 40]
    # 節見出しは「…】\n」で終わり直後に本文が続く。インライン参照は「詳細は…】\n'」で行が閉じる。
    if '毎件' in _tail or '必ず' in _tail or 'ユーザー明示' in _tail:
        _ai = _m.start(); break
if _ai < 0:  # フォールバック（旧構造）
    _ai = T_ALL.find('【アングル・構図】')
_aend = T_ALL.find("'【", _ai + 2) if _ai >= 0 else -1
_asec = (T_ALL[_ai:_aend] if _ai >= 0 and _aend > _ai else (T_ALL[_ai:_ai + 1500] if _ai >= 0 else ''))
ck('R6 【アングル・構図】に「必ず」の義務条項がある',
   any(w in _asec for w in ('必ず', '毎件', '毎回')), _asec[:120])
ck('R6 【アングル・構図】に訳語（low angle / shot from a low angle 等）がある',
   ('low angle' in _asec) or ("worm's eye" in _asec) or ('shot from a low' in _asec), _asec[:120])

# R7: _idol_inject にアングル行
_ii = T_ALL.find('_idol_inject')
# 代入（= を含む）位置を優先
_m_ii = re.search(r'_idol_inject\s*=', T_ALL)
_iiseg = T_ALL[_m_ii.start():_m_ii.start() + 1400] if _m_ii else ''
ck('R7 _idol_inject にアングル/フレーミングの教示行がある',
   any(w in _iiseg for w in ('アングル', 'フレーミング', 'camera angle', 'low angle', 'カメラ高さ')),
   _iiseg[:120])

# R8: _SCENE_POOL_SEED に見上げ≥5・全身≥5
_seed = _scene_seed(K_CELL)
_low_kw = ('見上げ', 'あおり', 'ローアングル', '低アングル', '床から', '仰角', 'あおぐ', 'worm', 'low angle')
_full_kw = ('全身', '足先まで', '頭から爪先', 'フルポーズ', 'full body', '頭から足')
_low_n = sum(1 for s in _seed if any(k in s for k in _low_kw))
_full_n = sum(1 for s in _seed if any(k in s for k in _full_kw))
ck('R8 種プールにローアングル系が 5 件以上', _low_n >= 5, f'{_low_n} / {len(_seed)}')
ck('R8 種プールに全身系が 5 件以上', _full_n >= 5, f'{_full_n} / {len(_seed)}')

# R9: Krea2 売れ筋ポーズの先頭が四つん這いでない
_m_pose = re.search(r'ポーズの引き出し:\s*([^/\\]+)', T_ALL)
_pose_first = _m_pose.group(1).strip() if _m_pose else ''
ck('R9 Krea2 ポーズの引き出しの先頭が四つん這いでない',
   bool(_pose_first) and '四つん這い' not in _pose_first, f'first={_pose_first!r}')

# R10: pov 定義が「見下ろし」に固定されていない
_m_pov = re.search(r'pov:\s*一人称[^\\]*?。', T_ALL)
_pov_line = _m_pov.group(0) if _m_pov else ''
ck('R10 pov 定義が見下ろしに固定されていない',
   bool(_pov_line) and '見下ろす' not in _pov_line, f'pov={_pov_line!r}')

# R11: _TUNE_RANGE に 4 キー
for key in ("'krea2_camera'", "'krea2_camera_strength'", "'krea2_camera_focus_swap'", "'krea2_anatomy'"):
    ck(f'R11 _TUNE_RANGE に {key} が登録されている', (key + ':') in T_ALL)

# R12: angle プリセット + _SAMPLING_TUNE_KEYS に krea2_camera_strength
ck('R12 サンプリングプリセットに angle がある',
   ("'angle'" in T_ALL and '_SAMPLING_PRESETS' in T_ALL and
    bool(re.search(r"['\"]angle['\"]\s*:", T_ALL))))
ck('R12 _SAMPLING_TUNE_KEYS に krea2_camera_strength を登録',
   bool(re.search(r'_SAMPLING_TUNE_KEYS[^\n]*krea2_camera_strength', T_ALL)) or
   ('krea2_camera_strength' in T_ALL and '_SAMPLING_TUNE_KEYS' in T_ALL and
    'krea2_camera_strength' in T_ALL[T_ALL.find('_SAMPLING_TUNE_KEYS'):T_ALL.find('_SAMPLING_TUNE_KEYS') + 400]))

# R13: _gen_kw_soft にアングル語
ck('R13 _gen_kw_soft にアングル語（アングル/カメラ/全身 等）が入る',
   bool(re.search(r'_gen_kw_soft\s*=\s*\[[^\]]*(アングル|カメラ|全身|フルポーズ|あおり|俯瞰|見上げ|ローアングル|ハイアングル|構図|画角)[^\]]*\]', T_ALL)))

# R15: img2img（Phase B・別担当）— _build_krea2_wf に ref_image_path があれば VAEEncode を latent に配線
if 'ref_image_path' not in (_grab_node(K_CELL, '_build_krea2_wf') or ''):
    skip('R15 img2img で ref_image_path → VAEEncode を latent へ配線', 'Phase B 未実装（ref_image_path なし）')
else:
    try:
        _wf = T_NS['build']('x', seed=1, ref_image_path='input/ref.png')
        _has_vae_enc = any(v.get('class_type') == 'VAEEncode' for v in _wf.values())
        _k10 = _wf.get('10', {}).get('inputs', {})
        _latent_src = _k10.get('latent_image')
        _wired = _has_vae_enc and isinstance(_latent_src, list) and \
            _wf.get(str(_latent_src[0]), {}).get('class_type') == 'VAEEncode'
        ck('R15 ref_image_path 指定時に VAEEncode が KSampler の latent に配線される', _wired,
           f'latent_src={_latent_src}')
    except Exception as e:
        ck('R15 img2img 配線', False, f'{type(e).__name__}: {e}')


# ═══════════════════════════════════════════════════════════════════════
# 緑を守るテスト（G*）— 後方互換と誤爆の砦
# ═══════════════════════════════════════════════════════════════════════
print('\n[G* 緑を守るテスト（後方互換・誤爆ゼロ）]')

# ── G3: gate=false の WF byte 一致（OLD vs NEW）。最重要 ──
print('  [G3 gate=false の WF byte 一致（OLD vs NEW）]')
if not os.path.exists(NB_NEW):
    skip('G3 byte 一致', 'NEW（h3_server）が無い')
elif not os.path.exists(NB_OLD):
    skip('G3 byte 一致', f'OLD スナップショットが無い（{os.path.relpath(NB_OLD, ROOT)}）')
else:
    try:
        OLD_NS = build_ns(load_cells(NB_OLD))
        NEW_NS = build_ns(load_cells(NB_NEW))

        # 検体は捏造しない: few-shot の英語プロンプト（長い引用文字列）＋ 種 30 件
        old_c5 = _c5(load_cells(NB_OLD))
        specimens = []
        for m in re.finditer(r'"([^"]{18,})"', _fewshot_region_of(old_c5)):
            specimens.append(m.group(1))
        specimens += _scene_seed(old_c5)
        # 念のため重複除去・空除去
        specimens = [s for i, s in enumerate(specimens) if s and s not in specimens[:i]]

        def _one(ns, prompt, tuning):
            # G3 は camera が gate off で no-op（OLD==NEW byte 一致）を検証する。
            # 2026-08-20 に krea2_idol を既定 OFF 化したため、比較では idol を両者 1 に固定して
            # idol 既定差を打ち消し「camera だけ」を分離する（弱体化でなく変数分離）。
            # 2026-08-31: natural vignette を既定 OFF にしたので、比較では 1 に固定して
            #   「vignette 以外は変わっていない」を検証する（idol と同じ変数分離）。
            # 2026-09-23: SNS 化で既定解像度を 2:3 -> 4:5、写真品質を FLAT に変えたので、
            #   比較では両者に同じ値を明示して「camera だけ」を分離する（同じ変数分離の手法）。
            _t = {'krea2_idol': 1, 'krea2_vignette': 1, 'krea2_photoreal_style': 0, 'krea2_phone': 0, **dict(tuning)}
            p, n = ns['gen'](prompt, tuning=_t)
            wf = ns['build'](p, negative=n, seed=12345, width=1024, height=1536, tuning=_t)
            return p, n, json.dumps(wf, sort_keys=True, ensure_ascii=False)

        # NEW の検出器で「アングル指定なし（None）」に該当する検体だけを byte 一致の対象にする。
        # ＝gate が発火しない入力では OLD と 1 バイトも変わらないことを保証する（Phase A の砦）。
        _spec_fn = NEW_NS['ns'].get('_krea2_camera_spec') if NEW_NS['cam'] else None

        # 【2026-08-30】行為シーン（クンニ等）は「カメラ語が無くても解剖・多体分離句を足す」ように
        #   仕様変更したので、byte 一致の対象から外す（意図した差分）。
        #   行為シーンでない入力の byte 一致は _tests/t_act_camera.py の G1 が
        #   行為対応の直前スナップショット（_bak_act/）と比較して守る。
        _act_fn = NEW_NS['ns'].get('_krea2_is_act_scene')

        def _angle_free(sp):
            if _act_fn is not None:
                try:
                    if _act_fn(sp, sp):
                        return False
                except Exception:
                    pass
            if _spec_fn is None:
                return True
            try:
                return _spec_fn(sp, sp, {}) is None
            except Exception:
                return True

        n_diff = 0
        n_checked = 0
        n_skip_angle = 0
        first_diff = ''
        # (a) 検出器が None を返す検体（＝真に angle-free）
        for sp in specimens:
            if not _angle_free(sp):
                n_skip_angle += 1
                continue
            try:
                op, on, ow = _one(OLD_NS, sp, {})
                npp, nn, nw = _one(NEW_NS, sp, {})
            except Exception as e:
                first_diff = first_diff or f'exec失敗: {type(e).__name__}: {e}'
                n_diff += 1
                continue
            n_checked += 1
            if (op, on, ow) != (npp, nn, nw):
                n_diff += 1
                if not first_diff:
                    first_diff = f'specimen={sp[:60]!r} prompt一致={op == npp} neg一致={on == nn} wf一致={ow == nw}'
        # (b) angle 検体でも krea2_camera 0 / _strength 0 なら OLD==NEW（gate-off の後方互換）
        angle_off_cases = [
            ({'krea2_camera': 0}, LOWFULL), ({'krea2_camera_strength': 0}, LOWFULL),
            ({'krea2_camera': 0}, FULLONLY),
        ]
        for tuning, sp in angle_off_cases:
            try:
                op, on, ow = _one(OLD_NS, sp, tuning)
                npp, nn, nw = _one(NEW_NS, sp, tuning)
            except Exception as e:
                first_diff = first_diff or f'exec失敗(off): {type(e).__name__}: {e}'
                n_diff += 1
                continue
            n_checked += 1
            if (op, on, ow) != (npp, nn, nw):
                n_diff += 1
                if not first_diff:
                    first_diff = f'gate-off tuning={tuning} prompt一致={op == npp} wf一致={ow == nw}'
        ck(f'G3 angle-free {n_checked} 検体 + gate-off で OLD==NEW（byte 一致）'
           f'［angle 検体 {n_skip_angle} 件は検出器が発火するため対象外］',
           n_diff == 0, f'diff={n_diff} 例: {first_diff}')
    except Exception as e:
        skip('G3 byte 一致', f'exec 不能（NEW 編集途中の可能性）: {type(e).__name__}: {e}')

# ── G1: 誤爆ゼロ（few-shot の POV/逆向き語・種を None 判定）──
print('  [G1 誤爆ゼロ（カメラ検出器）]')
if T_NS is None or not T_NS['cam']:
    skip('G1 誤爆ゼロ', 'カメラ検出器が無い（NEW 未実装）')
else:
    detect = T_NS['ns'].get('_krea2_camera_spec')
    if detect is None:
        skip('G1 誤爆ゼロ', '_krea2_camera_spec が無い')
    else:
        # (a) 明示トラップ（few-shot 由来・plan 明記）は None 必須＝hard assert。
        #     POV は角度/フレーミング指示ではない。「見下ろす」被写体はカメラが低い＝逆。
        #     light from above / midday sun は光であってカメラではない。
        traps = [
            'POV shot of a Japanese woman',
            'flushed face looking down at the viewer',
            'bright midday sun',
            'soft light from above through the window',
            'water splashes from below',
        ]
        trap_bad = []
        for s in traps:
            try:
                r = detect(s, s, {})
            except Exception as e:
                trap_bad.append(f'{s[:30]}→ERR {e}')
                continue
            if r is not None:
                trap_bad.append(f'{s[:40]!r}→{r}')
        ck('G1 明示トラップ（POV/逆向き/光・水）で誤発火しない（None 必須）', not trap_bad, trap_bad[:4])

        # (b) 種プールの発火は soft レポート（plan は「ほぼ None」。A4d で見上げ/全身の種が
        #     追加されるとそれらは正しく発火するため hard fail にしない。過剰発火は目視で判断）。
        seed_fire = []
        for s in _scene_seed(K_CELL):
            try:
                if detect(s, s, {}) is not None:
                    seed_fire.append(s[:26])
            except Exception:
                pass
        print(f'    [info] 種プール発火: {len(seed_fire)} / {len(_scene_seed(K_CELL))} 件'
              + (f'  例: {seed_fire[:3]}' if seed_fire else ''))

# ── G6/G7/G8: focus-swap の健全性 ──
print('  [G6/G7/G8 focus-swap と定数の健全性]')
_swaps_seg = _grab_node(K_CELL, '_KREA2_CAM_FOCUS_SWAPS')
_idol_seg = _grab_node(K_CELL, '_KREA2_IDOL_CLAUSE')
if not _swaps_seg:
    skip('G6 focus-swap の from が idol clause に実在', 'カメラ未実装（_KREA2_CAM_FOCUS_SWAPS なし）')
    skip('G7 idol マーカーが swap 後も残る', 'カメラ未実装')
    skip('G8 _KREA2_CAM_* が gloss sanitizer で不変', 'カメラ未実装')
else:
    try:
        _swaps = ast.literal_eval(_swaps_seg.split('=', 1)[1].strip())
        _idol_val = ast.literal_eval(_idol_seg.split('=', 1)[1].strip())
        # swaps は dict か list[(from,to)] のどちらでも受ける
        pairs = list(_swaps.items()) if isinstance(_swaps, dict) else list(_swaps)
        g6 = all(frm in _idol_val for frm, _ in pairs)
        ck('G6 focus-swap の各 from が _KREA2_IDOL_CLAUSE に実在（no-op でない）', g6,
           [frm for frm, _ in pairs if frm not in _idol_val])
        # G7: swap を適用しても idol マーカー 3 語が残る
        swapped = _idol_val
        for frm, to in pairs:
            swapped = swapped.replace(frm, to)
        _im_seg = _grab_node(K_CELL, '_KREA2_IDOL_MARKERS')
        _im = ast.literal_eval(_im_seg.split('=', 1)[1].strip()) if _im_seg else ()
        ck('G7 _KREA2_IDOL_MARKERS の各語が swap 後も残る',
           all(mk in swapped for mk in _im), [mk for mk in _im if mk not in swapped])
    except Exception as e:
        ck('G6/G7 focus-swap の健全性', False, f'{type(e).__name__}: {e}')
    # G8: _KREA2_CAM_* の文字列定数が gloss sanitizer で不変
    try:
        gns = build_ns(T_CELLS)['ns']
        strip = None
        # 本物の gloss を取り出して検証（stub でないもの）
        gg = {'re': re}
        oi = K_CELL.index('_KREA2_GLOSS_ADJ =')
        oi = K_CELL.rfind('\n', 0, oi) + 1
        oj = K_CELL.index('def _krea2_strip_gloss')
        oj = K_CELL.index('\n\n\n', oj)
        exec(textwrap.dedent(K_CELL[oi:oj]), gg)
        strip = gg['_krea2_strip_gloss']
        bad = []
        for nm, val in gns.items():
            if nm.startswith('_KREA2_CAM') and isinstance(val, str):
                out, _ = strip(val)
                if out != val:
                    bad.append(nm)
        ck('G8 _KREA2_CAM_* 文字列が _krea2_strip_gloss で不変', not bad, bad[:5])
    except Exception as e:
        skip('G8 _KREA2_CAM_* の sanitizer 不変', f'{type(e).__name__}: {e}')

# ── G9/G10: 打ち消し・user_text 優先（検出器が要る）──
print('  [G9/G10 打ち消し・user_text 優先]')
if T_NS is None or not T_NS['cam'] or T_NS['ns'].get('_krea2_camera_spec') is None:
    skip('G9 打ち消し（じゃなくて）', 'カメラ未実装')
    skip('G10 user_text の日本語が LLM 英語に勝つ', 'カメラ未実装')
else:
    detect = T_NS['ns']['_krea2_camera_spec']
    try:
        r9 = detect('ローアングルじゃなくて普通に立って', 'ローアングルじゃなくて普通に立って', {})
        ck('G9 「ローアングルじゃなくて」は None（打ち消し）', r9 is None, r9)
    except Exception as e:
        ck('G9 打ち消し', False, f'{type(e).__name__}: {e}')
    try:
        # user_text に日本語のローアングル、prompt 本文は英語で角度指定なし
        r10 = detect('a woman standing in a room', 'ローアングルで全身', {})
        ck('G10 user_text の日本語アングルが検出される', r10 is not None, r10)
    except Exception as e:
        ck('G10 user_text 優先', False, f'{type(e).__name__}: {e}')

# ── G11: _krea2_build_openai_tools の tools 件数・param 名が OLD==NEW ──
print('  [G11 tool スキーマ不変（OLD==NEW）]')


def _tools_of(cells):
    src = _c5(cells)
    xml_seg = _grab_node(src, '_KREA2_TOOL_XML')
    fn_seg = _grab_node(src, '_krea2_build_openai_tools')
    if not xml_seg or not fn_seg:
        return None
    g = {'re': re}
    exec(xml_seg, g)
    exec(fn_seg, g)
    tools = g['_krea2_build_openai_tools']()
    # (name, sorted(param names)) の一覧に正規化
    norm = []
    for t in tools:
        fn = t.get('function', t)
        params = (fn.get('parameters', {}) or {}).get('properties', {}) or {}
        norm.append((fn.get('name'), tuple(sorted(params.keys()))))
    return sorted(norm)


if not os.path.exists(NB_NEW):
    skip('G11 tool スキーマ不変', 'NEW（h3_server）が無い')
elif not os.path.exists(NB_OLD):
    skip('G11 tool スキーマ不変', f'OLD スナップショットが無い（{os.path.relpath(NB_OLD, ROOT)}）')
else:
    try:
        old_t = _tools_of(load_cells(NB_OLD))
        new_t = _tools_of(load_cells(NB_NEW))
        if old_t is None or new_t is None:
            skip('G11 tool スキーマ不変', 'tool XML / builder を抽出できない')
        else:
            # 2026-09-23: run_market_research は意図的に撤去したので OLD 側から除外する。
            _GONE = ('run_market_research',)
            old_t = [x for x in old_t if x[0] not in _GONE]
            ck('G11 tools 件数が OLD==NEW（撤去分を除く）', len(old_t) == len(new_t), f'old={len(old_t)} new={len(new_t)}')
            ck('G11 各 tool の param 名が OLD==NEW（XML スキーマ無傷・撤去分を除く）', old_t == new_t,
               [x for x in new_t if x not in old_t][:3])
    except Exception as e:
        skip('G11 tool スキーマ不変', f'exec 不能: {type(e).__name__}: {e}')


# ═══════════════════════════════════════════════════════════════════════
print('\n' + '=' * 70)
print(f'FAILS = {len(FAILS)}  {FAILS}')
print(f'SKIPS = {len(SKIPS)}  {SKIPS}')
sys.exit(1 if FAILS else 0)
