# -*- coding: utf-8 -*-
"""修正0/1/2/3（Grok 変換忠実度・参照画像 auto-clear・生成発火・写真品質可視化）の検証（2026-08-19）。

【2026-09-18】Krea2 は Discord bot（synbai_discord_bridge_unified.ipynb / _gen_unified_bridge.py）から
  h3_server/krea2_core.py（生成）+ krea2_chat.py（会話）へ **逐語で** 切り出された。
  Discord 資産は削除されるので、既定 target を h3_server/ に向けた。
  「旧 cell5」の等価物は `_h3src.K_CELL`（core + chat の連結。top-level 名の衝突ゼロ）。
  検査の中身（ck の 1 件 1 件）は 1 つも変えていない＝ソースの取得先だけを差し替えた。

argv[1] で target を差し替え可能（.ipynb を渡すと cell5 を、.py を渡すとその全文を読む）。

assert:
  (a) 明示指示ターン（_omakase_pure=False）で market/learn/distill/visual の各 inject が空文字。
  (b) おまかせターン（_omakase_pure=True）では従来どおり注入される（後方互換の砦）。
  (c) _fidelity_inject が常時非空で、system 連結の最後尾（_idol_inject の直後）に来る。
  (d) 年齢アンカーが prompt に "30 years old" を含むとき前置を skip し、含まないときは前置する。

修正適用前は (a)(c)(d) が FAIL、適用後に PASS へ転じる（＝赤テスト先行）。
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
from _h3src import K_CELL as _H3_K_CELL   # noqa: E402

# 既定 target = 移植先 h3_server/（ディレクトリ）。旧 cell5 の等価物は K_CELL。
H3_DIR = os.path.join(ROOT, 'h3_server')

TARGET = sys.argv[1] if len(sys.argv) > 1 else H3_DIR
if not os.path.isabs(TARGET):
    TARGET = os.path.join(ROOT, TARGET)

FAILS = []
SKIPS = []


def ck(name, cond, extra=''):
    print(('  OK   ' if cond else '  FAIL ') + name + (('   ' + str(extra)[:220]) if (extra and not cond) else ''))
    if not cond:
        FAILS.append(name)


def skip(name, why=''):
    print('  SKIP ' + name + (('   ' + why) if why else ''))
    SKIPS.append(name)


def read_src(path):
    """移植先(h3_server ディレクトリ)は K_CELL、(.py)は全文、(.ipynb)は Krea2 の cell5 を返す。"""
    if os.path.isdir(path):
        return _H3_K_CELL
    if path.endswith('.ipynb'):
        nb = json.load(open(path, encoding='utf-8-sig'))
        cells = [''.join(c['source']) for c in nb['cells'] if c['cell_type'] == 'code']
        return next((c for c in cells if 'def _build_krea2_wf' in c and 'def generate_krea2_discord' in c),
                    '\n'.join(cells))
    return open(path, encoding='utf-8').read()


SRC = read_src(TARGET)
print(f'target = {os.path.relpath(TARGET, ROOT)}\n')


def _balanced_paren(text, open_idx):
    """text[open_idx] == '(' から対応する ')' までの部分文字列（両端含む）を返す。"""
    depth = 0
    for i in range(open_idx, len(text)):
        c = text[i]
        if c == '(':
            depth += 1
        elif c == ')':
            depth -= 1
            if depth == 0:
                return text[open_idx:i + 1]
    return None


# ─────────────────────────────────────────────────────────────────────────
# (a)(b) 混入 inject の gate（_omakase_pure）— 実抽出して exec
# ─────────────────────────────────────────────────────────────────────────
print('[(a)(b) learn inject の _omakase_pure gate]')


def _extract_inject_block():
    # 【2026-08-30】Pod モードで gate が `_inject_all = _omakase_pure or KREA2_POD_PROMPT` に
    #   なったので、その代入行から切り出す（無い版では従来どおり _distill_inject から）。
    a = SRC.find('_inject_all = _omakase_pure')
    if a < 0:
        a = SRC.index('_distill_inject = _format_distilled_for_injection_krea2()')
    a = SRC.rindex('\n', 0, a) + 1   # 行頭まで戻す（先頭行のインデントを含めて dedent させる）
    # 2026-09-23: market/distill/visual は撤去。ブロックの末尾は learn の代入行。
    b = SRC.index('【Krea2 成功例】', a)
    b = SRC.index('\n', b)
    return textwrap.dedent(SRC[a:b])


def _run_injects(omakase):
    blk = _extract_inject_block()
    ns = {
        'json': json,
        '_omakase_pure': omakase,
        # 【2026-08-30】Pod モード導入で gate は `_inject_all = _omakase_pure or KREA2_POD_PROMPT`
        #   になった。ここは「明示ターンで混入しない」という 08-19 の意図を検証する箇所なので
        #   Pod モード OFF で評価する。Pod モード ON の常時注入は t_pod_mode.py が検証する。
        'KREA2_POD_PROMPT': False,
        '_good_examples_krea2': [{'x': 1}],
    }
    exec(blk, ns)
    return ns.get('_learn_inject')


try:
    _l = _run_injects(False)
    ck('(a) 明示ターン（_omakase_pure=False）で learn inject が空文字',
       _l == '', f'learn={_l[:20]!r}')
except Exception as e:
    ck('(a) 明示ターンで learn inject が空', False, f'{type(e).__name__}: {e}')

try:
    _l = _run_injects(True)
    ck('(b) おまかせターン（_omakase_pure=True）で learn が注入される',
       bool(_l), f'learn非空={bool(_l)}')
except Exception as e:
    ck('(b) おまかせターンで learn が注入', False, f'{type(e).__name__}: {e}')


# ─────────────────────────────────────────────────────────────────────────
# (c) 忠実ディレクティブ _fidelity_inject — 定義・非空・最後尾配置
# ─────────────────────────────────────────────────────────────────────────
print('\n[(c) 忠実ディレクティブ _fidelity_inject]')

ck('(c1) _fidelity_inject が定義されている（Pod モードでは空にする三項）',
   "_fidelity_inject = '' if KREA2_POD_PROMPT else (" in SRC)

# 非空（exec して評価）
try:
    m = SRC.find("_fidelity_inject = '' if KREA2_POD_PROMPT else (")
    op = SRC.index('(', SRC.index('else', m))
    inner = _balanced_paren(SRC, op)
    assign = '_fidelity_inject = ' + inner
    ns = {'chr': chr}
    exec(assign, ns)
    _fi = ns['_fidelity_inject']
    ck('(c3) _fidelity_inject が非空で忠実性の指示を含む',
       bool(_fi) and ('忠実' in _fi), f'len={len(_fi) if _fi else 0}')
except Exception as e:
    ck('(c3) _fidelity_inject が非空', False, f'{type(e).__name__}: {e}')

# system 最後尾（_idol_inject の直後）に append されている
try:
    i_idol = SRC.index("+ (_idol_inject if _idol_inject else '')")
    i_fid = SRC.index("+ (_fidelity_inject if _fidelity_inject else '')")
    ck('(c2) api_msgs で _fidelity_inject が _idol_inject の直後に付加される',
       i_fid > i_idol, f'idol={i_idol} fid={i_fid}')
except ValueError as e:
    ck('(c2) api_msgs で _fidelity_inject が _idol_inject の後', False, f'未配置: {e}')


# ─────────────────────────────────────────────────────────────────────────
# (d) 年齢アンカーの忠実化 — prompt に明示年齢があれば前置を skip
# ─────────────────────────────────────────────────────────────────────────
print('\n[(d) 年齢アンカーの忠実化]')


def _extract_age_block():
    a = SRC.index('    if _youth_on:')
    b = SRC.index('_negative = _KREA2_NEGATIVE_BASE', a)
    b = SRC.index('\n', b)
    return textwrap.dedent(SRC[a:b])


def _run_age(prompt):
    blk = _extract_age_block()
    ns = {
        're': re,
        '_youth_on': True,
        'prompt': prompt,
        'tuning': {},
        '_krea2_age_anchor': lambda _a: ('ANCHOR21 ', 'NEG'),
        '_KREA2_NEGATIVE_BASE': 'BASE',
    }
    exec(blk, ns)
    return ns['prompt']


try:
    _p_age = _run_age('a woman, 30 years old, standing in a room')
    ck('(d) prompt に "30 years old" があるとき 21 アンカーを前置しない',
       'ANCHOR21 ' not in _p_age, f'result={_p_age[:60]!r}')
except Exception as e:
    ck('(d) 年齢明示時に anchor skip', False, f'{type(e).__name__}: {e}')

try:
    _p_noage = _run_age('a woman standing in a room')
    ck('(d) prompt に年齢語が無いときは従来どおり anchor を前置する（既定を壊さない）',
       'ANCHOR21 ' in _p_noage, f'result={_p_noage[:60]!r}')
except Exception as e:
    ck('(d) 年齢無指定時に anchor 前置', False, f'{type(e).__name__}: {e}')


# ─────────────────────────────────────────────────────────────────────────
# (e)(f)(g)(h) 整理整頓（修正5）の意味保存・不可分要素の裏取り
# ─────────────────────────────────────────────────────────────────────────
print('\n[(e) 主要規則キーフレーズの全残存（意味保存）]')


def _assembled_chat_system():
    """ASCII括弧を含む content でも壊れないよう lone ')' 行を終端に使って
    _CHAT_SYSTEM_KREA2 の assembled 本文を復元する。"""
    i = SRC.index('_CHAT_SYSTEM_KREA2 = (')
    end = SRC.index('\n)\n', i) + 2
    region = SRC[i:end]
    frags = re.findall(r"'((?:[^'\\]|\\.)*)'", region)
    return ''.join(frags).replace('\\n', '\n').replace("\\'", "'")


_CHAT = _assembled_chat_system()
# adult policy / 会話規律（grok の唯一の情報源）/ 忠実性 / scene_type / 各カタログ見出し
_KEYS = [
    '未成年', '実在人物', '非合意',          # コンテンツポリシー
    '1 ターン 1 生成', '相棒コメント',          # grok body 規律（tool XML には無い）
    '明示指定', 'futanari',                    # 忠実性 / futanari ガード
    'solo', 'pov', 'oral', 'sex', 'lesbian',   # scene_type 値集合
    # 2026-09-23: SNS 運用へ切替。売れ筋（ポスターが売れる論理）→ 引き出し に改称。
    '衣装の引き出し', 'ポーズの引き出し', '構図/カメラ', '【自撮り構図',
    '日本サブカル系衣装', 'リアル系プチプラ',    # サブカル/プチプラ
    '光の語彙', '日本の日常背景', '身体ディテール', '日常アダルトシーン', 'アングル・構図',
    '判断の優先順位', '弓道着', '地雷系', '婦人警官',
]
_miss = [k for k in _KEYS if k not in _CHAT]
ck('(e) 主要規則・カタログ見出しが全て残存（意味保存・カタログ非削除）',
   not _miss, f'missing={_miss}')
# grok は tool XML ヘッダを見ない → body 側に返事必須/1ターン1生成/A/B/C禁止が残っている
ck('(e2) grok 用の会話規律が body に残存（A/B/C 提示の禁止語）',
   ('選択肢' in _CHAT) and ('禁止' in _CHAT))


print('\n[(f) tools スキーマ + Example ブロックの不可分性（byte一致）]')


def _tool_region(text):
    i = text.index('_KREA2_TOOL_XML = (')
    end = text.index('\n)\n', i) + 2
    return text[i:end]


_tr = _tool_region(SRC)
ck('(f1) <tools>…</tools> スキーマが健在', ('<tools>' in _tr) and ('</tools>' in _tr))
ck('(f2) Example ( ブロックが健在（>=8）', _tr.count('Example (') >= 8,
   f"count={_tr.count('Example (')}")
# byte 一致: パッチ前バックアップ（generator の .bak_tidy）があれば tool 領域を突合
_bak = os.path.join(ROOT, '_gen_unified_bridge.py.bak_tidy')
if os.path.exists(_bak):
    _bak_src = open(_bak, encoding='utf-8').read()
    ck('(f3) tools/Example 領域がパッチ前と byte 一致（整理が範囲外を触っていない）',
       _tool_region(_bak_src) == _tr, 'tool region differs from .bak_tidy')
else:
    skip('(f3) tools/Example 領域の byte 一致', '_gen_unified_bridge.py.bak_tidy 不在 — (f1)(f2) の構造健在で代替')


print('\n[(g) _KREA2_FEWSHOT 抽出が生きている]')
ck('(g) _KREA2_FEWSHOT が定義され Example ( 抽出が非空',
   ('_KREA2_FEWSHOT = (' in SRC) and ("'Example (" in _tr or 'Example (' in _tr))


print('\n[(h) デッド 2 定数が消え、参照ゼロ]')
for _name in ('_KREA2_YOUTH_ANCHOR', '_KREA2_IDOL_NEG_SWAP'):
    _cnt = SRC.count(_name)
    ck(f'(h) {_name} が定義・参照ともに 0', _cnt == 0, f'count={_cnt}')


print('\n[(i) 質問・説明ターンは生成を発火させない（会話優先・2026-08-19 / 改修 2026-08-30）]')
# 2026-08-30: 旧実装（_force_no_gen = _convo_ask or _no_gen_now）は裸の部分一致で
#   「なんでもいいから5枚作って」等を質問扱いにし tool_choice='none' で構造的にブロックしていた。
#   → hard block は明示 no-gen だけ、質問の手がかりは soft（gating 経由）に分離した。
ck('(i) _ask_turn（質問ターン）が実装されている', '_ask_turn = _force_no_gen or _soft_no_gen' in SRC)
ck('(i) hard block は明示 no-gen 限定（質問だけで none にしない）',
   re.search(r'_force_no_gen = _no_gen_now\b', SRC) is not None)
ck("(i) tool_choice に 'none' 分岐（明示 no-gen 時は生成ツール禁止）", "'none' if _force_no_gen else" in SRC)
ck('(i) _bot_commit が _ask_turn で抑止', '_bot_commit' in SRC and 'and not _ask_turn)' in SRC)
ck('(i) _ask_inject を system 最後尾に付加', "+ (_ask_inject if _ask_inject else '')" in SRC)
ck('(i) 質問＋生成指示の同居は「答えて、かつ生成」', '_gen_order' in SRC and 'elif _convo_ask and _gen_order:' in SRC)
# 実挙動（21 ケース）は _tests/t_convo_ask.py が判定ブロックを実抽出して検証する。
# ここでは代表 8 件だけ同じブロックを exec して二重に守る。
_bi = SRC.index('_gen_kw_strong = [')
_bi = SRC.rfind('\n', 0, _bi) + 1
_bj = SRC.index('\n', SRC.index('_explicit_gen = _gen_strong or _gen_edit'))
_BLK = __import__('textwrap').dedent(SRC[_bi:_bj])


def _blocked(_t):
    _g = {'re': re, 'user_text': _t, 'channel_id': 1, 'hist': [],
          'globals': lambda: {'_last_gen_at_by_channel': {1: __import__('time').time()}}}
    exec(_BLK, _g)
    return bool(_g.get('_ask_turn'))


for _t, _want in [('生成する前になんで上からのアングルになるか教えて', True),   # 実機の質問（"生成"で誤発火していた）
                  ('なんで俯瞰になるの？', True),
                  ('これなんかおかしくない？', True),
                  ('cfgってどうやって変えるの', True),
                  ('生成しないで待ってて', True),
                  ('黒いワンピで3枚', False),          # 通常の生成指示は抑止しない
                  ('おまかせで色々5枚', False),
                  ('低アングルの全身で作って', False),
                  ('なんでもいいから5枚作って', False),   # 2026-08-30 の誤爆修正
                  ('作り物っぽくしないでほしい', False)]:  # フォトリアル指示を no-gen と誤読しない
    ck(f'(i) 抑止={_want}: {_t[:20]}', _blocked(_t) == _want, f'got={_blocked(_t)}')


print('\n[(j) 高速モード krea2_fast（per-image 短縮・2026-08-19）]')
ck("(j) _TUNE_RANGE に krea2_fast を登録", "'krea2_fast': (0, 1)" in SRC)
ck('(j) _build_krea2_wf 冒頭で fast なら 3 キー上書き',
   "if int(t.get('krea2_fast', 0) or 0):" in SRC
   and "'krea2_2pass': 0, 'krea2_face_detailer': 0" in SRC)
# 実挙動: 上書きロジックを再現して真偽を確認（既定 0 は不変＝後方互換の砦）
def _apply_fast(_t):
    if int(_t.get('krea2_fast', 0) or 0):
        try:
            _fs = int(float(_t.get('krea2_steps', 12) or 12))
        except Exception:
            _fs = 12
        _t = {**_t, 'krea2_2pass': 0, 'krea2_face_detailer': 0, 'krea2_steps': min(_fs, 8)}
    return _t
_d = _apply_fast({})
ck('(j) fast=0 は既定不変（2pass/fd/steps=1/1/12 相当＝WF が触られない）',
   _d.get('krea2_2pass', 1) == 1 and _d.get('krea2_face_detailer', 1) == 1 and _d.get('krea2_steps', 12) == 12)
_f = _apply_fast({'krea2_fast': 1})
ck('(j) fast=1 で 2pass=0/fd=0/steps=8',
   _f['krea2_2pass'] == 0 and _f['krea2_face_detailer'] == 0 and _f['krea2_steps'] == 8)
_f2 = _apply_fast({'krea2_fast': 1, 'krea2_steps': 6})
ck('(j) fast=1 でもユーザーの低 steps(6) は維持（min）', _f2['krea2_steps'] == 6)


print('\n[(k) idol 既定 OFF（全生成同一ポーズの根治・2026-08-20）]')
ck('(k) krea2_idol の既定読みが 3 件とも 0（既定 OFF）', SRC.count("krea2_idol', 0") == 3, f"count0={SRC.count(chr(39)+'krea2_idol'+chr(39)+', 0')}")
ck('(k) 既定 ON 読み krea2_idol\', 1 が残っていない', "krea2_idol', 1" not in SRC)
# idol 定数・tune キー・camera は温存（剥がしすぎていないこと）
ck('(k) _KREA2_IDOL_FACE_CLAUSE / _KREA2_IDOL_CLAUSE 定数は残す（トグルで復帰可）',
   '_KREA2_IDOL_FACE_CLAUSE' in SRC and '_KREA2_IDOL_CLAUSE' in SRC)
ck('(k) krea2_idol tune キーは温存（/tune krea2_idol 1 で戻せる）', "'krea2_idol': (0, 1)" in SRC)
ck('(k) camera 機械注入は温存（下から検出＝味方）', '_krea2_camera_spec' in SRC)


print('\n[(l) P1 光学語の回収（idol OFF の副作用を photoreal 句で埋める・2026-08-20）]')
_pc_m = re.search(r"_KREA2_PHOTOREAL_CLAUSE = '([^']*)'", SRC)
_pc = _pc_m.group(1) if _pc_m else ''
ck('(l) _KREA2_PHOTOREAL_CLAUSE を抽出できる', bool(_pc))
if _pc:
    for _w in ('shot on a fast prime lens', 'shallow depth of field with soft background bokeh',
               'natural vignette', 'filmic tonality with gently rolled-off highlights'):
        ck(f'(l) 光学語が既定句に実在: {_w[:34]}', _w in _pc)
    for _w in ('amateur smartphone photo', 'candid everyday atmosphere'):
        ck(f'(l) 素人スナップ語が消えた: {_w}', _w not in _pc)
    for _w in ('photorealistic', 'visible pores', 'slight sensor noise', 'not airbrushed'):
        ck(f'(l) 写実の核を維持: {_w}', _w in _pc)
    # 重複ガードのマーカーが新句に実在しないと、仕上げ句が黙って skip され続ける（既知バグ）
    _mk_m = re.search(r"_KREA2_PHOTOREAL_MARKERS = \(([^)]*)\)", SRC)
    _mks = [x.strip().strip("'\"") for x in (_mk_m.group(1) if _mk_m else '').split(',') if x.strip().strip("'\"")]
    ck('(l) _KREA2_PHOTOREAL_MARKERS が新句に実在（仕上げ句が skip されない）',
       bool(_mks) and all(_m in _pc for _m in _mks), f'markers={_mks}')
    # idol OFF でも focus swap が働く（swap 元が既定句に在ること）
    _sw = re.findall(r"\(\s*'([^']+)',\s*'[^']+'\s*\)", SRC[SRC.find('_KREA2_CAM_FOCUS_SWAPS'):SRC.find('_KREA2_CAM_FOCUS_SWAPS') + 500])
    ck('(l) focus swap の swap 元が既定句に実在（idol OFF でも機能）',
       bool(_sw) and all(_a in _pc for _a in _sw), f'swap_from={_sw}')
    # sanitizer で壊れる語（ハイフン地雷 F6）を新句に入れない
    ck('(l) sanitizer で壊れる not studio-retouched を使っていない', 'not studio-retouched' not in _pc)
# idol 句は温存（/tune krea2_idol 1 で戻せる）
ck('(l) _KREA2_IDOL_CLAUSE は不変で温存', 'idol gravure photobook quality' in SRC)
# 速度既定は変えない（量産優先のまま）
ck('(l) krea2_fast の既定は 0 のまま（速度既定を変えていない）', "krea2_fast', 0" in SRC)


# ═════════════════════════════════════════════════════════════════════════
print('\n' + '=' * 70)
print(f'SKIPS = {len(SKIPS)}  {SKIPS}')
print(f'FAILS = {len(FAILS)}  {FAILS}')
sys.exit(1 if FAILS else 0)
