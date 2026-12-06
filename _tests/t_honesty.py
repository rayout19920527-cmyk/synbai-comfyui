# -*- coding: utf-8 -*-
"""Phase 2「嘘の成功」の是正を、移植先（h3_server/krea2_*.py）から実抽出して検証する。

■ もとは何を見ていたか
  旧実装は **z_image エンジンの `_execute_tool`**（Discord bridge / ipynb）から
  ハンドラのブロックを切り出して exec していた。検査していたのは
  「ツールの実行結果を検証せず LLM に成功を返す」バグクラス（A1/A3/A4/A8/D5）。

■ 移植後どうなったか（h3_server/*.py を grep して確認）
  z_image エンジンは 2026-08-27 に廃止済みで、`_execute_tool` / `set_lora_strength` /
  `cancel_queue` / `bulk_delete` / `_post_generation_pipeline` / `generate_yahuoku` は
  いずれも h3_server に 1 件も無い（＝移植対象外）。
  一方 **A1 set_checkpoint と ask_clarification は Krea2 側に等価物がある**ので、
  そちらへ向け直して「検査の意味」を保ったまま残す:
    - `krea2_core._set_krea2_checkpoint`（空名 / パス区切り / 一覧 / 実ファイル検証 + 有効値ヒント）
    - `krea2_chat` の dispatch `elif _name == 'set_checkpoint':`（全例外を捕捉して必ず tool 結果を返す）
    - `krea2_chat` の dispatch `elif _name == 'ask_clarification':`（空 question を ❌ で拒否）
  D5（0 枚を成功計上しない）は `krea2_review._krea2_after_generate`
  （docstring に「bridge の _post_generation_pipeline の後継」と明記）と、
  生成 dispatch の tool echo に等価物がある。

  移植先に無いものは **検査を消さず SKIP** にして理由を出す（末尾に件数を表示）。
"""
import ast
import asyncio
import json
import os
import re
import sys
import textwrap

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _h3src import CORE_SRC, CHAT_SRC, REVIEW_SRC  # noqa: E402

FAILS = []
SKIPS = []


def ck(name, cond, extra=''):
    print(('  OK   ' if cond else '  FAIL ') + name + (('   ' + str(extra)[:300]) if (extra and not cond) else ''))
    if not cond:
        FAILS.append(name)


def skip(name, why=''):
    print('  SKIP ' + name + (('   ' + why) if why else ''))
    SKIPS.append(name)


# ─────────────────────────────────────────────────────────────────────────
# 抽出ユーティリティ
# ─────────────────────────────────────────────────────────────────────────
def grab_def(src, name):
    """top-level の (Async)FunctionDef / Assign(単一 Name) の source segment を返す。"""
    tree = ast.parse(src)
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name:
            return ast.get_source_segment(src, n)
        if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in n.targets):
            return ast.get_source_segment(src, n)
    return None


def extract_handler(tool_name):
    """`_chat_turn_krea2_locked` の中の `elif _name == '<tool>':` ブロックだけを切り出す。

    ハンドラは深いネストの中にあるので、同じインデントの次の `elif _name ==` / `else:` までを
    切り出して dedent し、先頭の `elif` を `if` に変えて単体 exec 可能にする。
    """
    marker = f"elif _name == '{tool_name}':"
    i = CHAT_SRC.index(marker)
    line_start = CHAT_SRC.rfind('\n', 0, i) + 1
    indent = CHAT_SRC[line_start:i]
    ends = [x for x in (CHAT_SRC.find('\n' + indent + 'elif _name ==', i),
                        CHAT_SRC.find('\n' + indent + 'else:', i)) if x > 0]
    block = textwrap.dedent(CHAT_SRC[line_start:min(ends)])
    return 'if' + block[len('elif'):]


class Sink:
    """Discord の channel 相当（会話エンジンは sink.send で人間向けに出す）。"""

    def __init__(self):
        self.sent = []

    async def send(self, m, **kw):
        self.sent.append(str(m))
        return None


def run_handler(block, g):
    """ハンドラブロックを async 関数に包んで実行する。"""
    code = 'async def _t():\n' + textwrap.indent(block, '    ') + '\n'
    exec(code, g)
    asyncio.run(g['_t']())


class _PathShim:
    """os.path のうち exists だけ差し替える（join / splitext などは本物）。"""

    def __init__(self, exists_names):
        self._names = set(exists_names)

    def exists(self, p):
        return os.path.basename(str(p)) in self._names

    def __getattr__(self, k):
        return getattr(os.path, k)


class _OsShim:
    def __init__(self, exists_names):
        self.path = _PathShim(exists_names)

    def __getattr__(self, k):
        return getattr(os, k)


print('=' * 74)
print('t_honesty — ツールの実行結果を検証せず「成功」を返すバグクラスの回帰')
print('  対象: h3_server/krea2_core.py, krea2_chat.py, krea2_review.py')
print('=' * 74)

# ═══════════════════════════════════════════════════════════════════════
# A1 set_checkpoint（z_image `_execute_tool` → Krea2 `_set_krea2_checkpoint` + dispatch）
# ═══════════════════════════════════════════════════════════════════════
print('\n[A1 set_checkpoint（Krea2 等価物）]')

B_CKPT = extract_handler('set_checkpoint')
_SEG_HINT = grab_def(CORE_SRC, '_krea2_ckpt_hint')
_SEG_SET = grab_def(CORE_SRC, '_set_krea2_checkpoint')
_SEG_NORM = grab_def(CHAT_SRC, '_krea2_norm_prompt')
ck('A1 _set_krea2_checkpoint / _krea2_ckpt_hint を krea2_core から抽出できる',
   bool(_SEG_HINT and _SEG_SET))
ck('A1 dispatch ハンドラ（set_checkpoint）を krea2_chat から抽出できる', bool(B_CKPT))


def ckpt(name, avail, exists_names):
    """一覧 avail / 実在ファイル exists_names の環境で set_checkpoint を呼び、
    (LLM に返る tool 結果, sink 出力, 切替後の内部状態) を返す。"""
    core_ns = {
        '_KREA2_AVAILABLE_CKPTS': list(avail),
        '_krea2_dm_dir': '/x/models/diffusion_models',
        '_krea2_checkpoint_by_channel': {},
        'os': _OsShim(exists_names),
    }
    exec(_SEG_HINT, core_ns)
    exec(_SEG_SET, core_ns)

    chat_ns = {'re': re, '_KREA2_PROMPT_MAXLEN': 8000}
    exec(_SEG_NORM, chat_ns)

    sink, hist = Sink(), []
    g = {
        'os': os, 're': re, 'json': json,
        '_name': 'set_checkpoint', '_args': {'name': name},
        '_tc_id': 'tc1', 'hist': hist, 'sink': sink, 'channel_id': 0,
        '_krea2_norm_prompt': chat_ns['_krea2_norm_prompt'],
        '_set_krea2_checkpoint': core_ns['_set_krea2_checkpoint'],
        '_mark_session_dirty': lambda: None,
        '_cancel_think_k2': lambda: None,
    }
    run_handler(B_CKPT, g)
    content = hist[-1]['content'] if hist else ''
    return content, sink.sent, core_ns['_krea2_checkpoint_by_channel']


r, s, st = ckpt('fake.safetensors', [], [])
ck('一覧が空でも架空名を拒否する（旧: 成功と誤報）', str(r).startswith('❌') and st == {}, (r, st))

r, s, st = ckpt('', ['a.safetensors'], ['a.safetensors'])
ck('空名を拒否する', str(r).startswith('❌') and st == {}, (r, st))

r, s, st = ckpt('../evil.safetensors', ['a.safetensors'], [])
ck('パス区切りを拒否する', str(r).startswith('❌') and st == {}, (r, st))

r, s, st = ckpt('a.safetensors', ['a.safetensors'], ['a.safetensors'])
ck('一覧にある正常名は通る', (not str(r).startswith('❌')) and st.get(0) == 'a.safetensors', (r, st))

# F9（z_image 形）: 一覧が非空でも実ファイルがあれば通る。
#   Krea2 の `_set_krea2_checkpoint` は `if _KREA2_AVAILABLE_CKPTS: 一覧に無ければ raise` で、
#   一覧が非空のときは実ファイルを見ない（bridge から逐語移植された仕様どおり）。
#   → 「移植で失われた」のではなく z_image 側にしか無かった挙動なので SKIP にする。
r_f9z, _, st_f9z = ckpt('new.safetensors', ['a.safetensors'], ['a.safetensors', 'new.safetensors'])
skip('F9(z_image 形): 一覧が非空でも実ファイルがあれば通る',
     'z_image の _execute_tool 専用。Krea2 は一覧が非空なら一覧を正とする（bridge 逐語）。'
     f'実測: {str(r_f9z)[:70]!r}')

# F9（Krea2 形）: 「一覧が取れていないだけ」のときに実ファイルで最終確認して通す。
#   ＝起動後に置いたモデルでも生成が止まらない、という F9 と同じ意図の実装。
r, s, st = ckpt('new.safetensors', [], ['new.safetensors'])
ck('F9(Krea2 形): 一覧が空でも実ファイルがあれば通る',
   (not str(r).startswith('❌')) and st.get(0) == 'new.safetensors', (r, st))

r, s, st = ckpt('fake.safetensors', ['a.safetensors', 'b.safetensors'], [])
ck('失敗時は有効値一覧を返す（「では何なら通るのか」を必ず添える）',
   str(r).startswith('❌') and ('a.safetensors' in str(r)) and ('有効値' in str(r) or '利用可能' in str(r)), r)


# 全例外捕捉（旧: except ValueError だけ → それ以外は tool 結果が append されず無音になる）
def ckpt_boom():
    def _boom(*a, **k):
        raise RuntimeError('ディスクが見えない')
    sink, hist = Sink(), []
    chat_ns = {'re': re, '_KREA2_PROMPT_MAXLEN': 8000}
    exec(_SEG_NORM, chat_ns)
    g = {'os': os, 're': re, 'json': json,
         '_name': 'set_checkpoint', '_args': {'name': 'a.safetensors'},
         '_tc_id': 'tc1', 'hist': hist, 'sink': sink, 'channel_id': 0,
         '_krea2_norm_prompt': chat_ns['_krea2_norm_prompt'],
         '_set_krea2_checkpoint': _boom,
         '_mark_session_dirty': lambda: None, '_cancel_think_k2': lambda: None}
    run_handler(B_CKPT, g)
    return (hist[-1]['content'] if hist else ''), sink.sent


r, s = ckpt_boom()
ck('ValueError 以外の例外でも必ず tool 結果を返す（旧: 無音で LLM が再試行）',
   str(r).startswith('❌') and 'ディスクが見えない' in str(r), (r, s))

# ═══════════════════════════════════════════════════════════════════════
# ask_clarification
# ═══════════════════════════════════════════════════════════════════════
print('\n[ask_clarification（Krea2 dispatch）]')
B_ASK = extract_handler('ask_clarification')
ck('ask_clarification ハンドラを抽出できる', bool(B_ASK))


def ask(question):
    sink, hist = Sink(), []
    chat_ns = {'re': re, '_KREA2_PROMPT_MAXLEN': 8000}
    exec(_SEG_NORM, chat_ns)
    g = {'os': os, 're': re, 'json': json,
         '_name': 'ask_clarification', '_args': ({'question': question} if question is not None else {}),
         '_tc_id': 'tc1', 'hist': hist, 'sink': sink, 'channel_id': 0,
         '_krea2_norm_prompt': chat_ns['_krea2_norm_prompt']}
    run_handler(B_ASK, g)
    return (hist[-1]['content'] if hist else ''), sink.sent


r, s = ask(None)
ck('空 question を拒否する（旧: 「?」を送って送信済みと返す）', str(r).startswith('❌'), r)
ck('空のとき Discord/sink に送らない', s == [], s)

r, s = ask('縦横どっち？')
# 旧 z_image は question 本文を戻り値に含めていた。Krea2 は「質問送信済み」を返し、
# 本文は sink（人間向け）へ出す＝「質問が実際にユーザーへ届いたか」を正直に報告する点は同じ。
ck('正常な question はユーザーへ送信され、tool 結果が失敗でない',
   (not str(r).startswith('❌')) and any('縦横どっち' in x for x in s), (r, s))

# 送信自体が失敗したら「送信済み」と言わない（Krea2 で追加された正直化）
_sink_fail = Sink()


async def _boom_send(m, **kw):
    raise RuntimeError('discord 500')


_sink_fail.send = _boom_send
_chat_ns = {'re': re, '_KREA2_PROMPT_MAXLEN': 8000}
exec(_SEG_NORM, _chat_ns)
_hist = []
run_handler(B_ASK, {'os': os, 're': re, 'json': json, '_name': 'ask_clarification',
                    '_args': {'question': '縦横どっち？'}, '_tc_id': 'tc1', 'hist': _hist,
                    'sink': _sink_fail, 'channel_id': 0,
                    '_krea2_norm_prompt': _chat_ns['_krea2_norm_prompt']})
ck('送信に失敗したら「送信済み」と嘘をつかない',
   str(_hist[-1]['content']).startswith('❌'), _hist[-1]['content'] if _hist else '')

# ═══════════════════════════════════════════════════════════════════════
# A8 set_lora_strength（z_image 専用）
# ═══════════════════════════════════════════════════════════════════════
print('\n[A8 set_lora_strength]')
_WHY_ZIMAGE = ('z_image エンジン（2026-08-27 廃止）の _execute_tool 専用。'
               'h3_server/*.py に該当シンボルが 0 件（移植対象外）。')
for _n in ('不明な node_id を拒否する（旧: 上書き完了と誤報）', '拒否時は上書きしない',
           '既知 node は通る', '不正な strength を拒否する'):
    skip('A8 ' + _n, _WHY_ZIMAGE)

# ═══════════════════════════════════════════════════════════════════════
# A3 cancel_queue（z_image 専用 / Discord スラッシュ）
# ═══════════════════════════════════════════════════════════════════════
print('\n[A3 cancel_queue]')
for _n in ('両方 ok なら完了を返す', 'interrupt が失敗したら ❌（旧: 完了と誤報）', '接続失敗も ❌ を返す'):
    skip('A3 ' + _n, _WHY_ZIMAGE)

# ═══════════════════════════════════════════════════════════════════════
# D5 0 枚生成を失敗にする
# ═══════════════════════════════════════════════════════════════════════
print('\n[D5 0 枚生成を失敗にする]')
_AFTER = grab_def(REVIEW_SRC, '_krea2_after_generate')
ck('D5 _post_generation_pipeline の後継（_krea2_after_generate）が krea2_review にある', bool(_AFTER))
ck('D5 後継であることがソースに明記されている', '_post_generation_pipeline の後継' in REVIEW_SRC)
ck('D5 0 枚の戻り値が ❌ で始まる（旧: 「0 ファイル」で成功計上）',
   bool(_AFTER) and bool(re.search(r"return '❌ krea2: 生成 0 枚", _AFTER)),
   (_AFTER or '')[(_AFTER or '').find('if not flat'):][:160])

# 実際に 0 枚で呼んで戻り値を確認する（静的一致だけで満足しない）
if _AFTER:
    _g_after = {'os': os}
    exec(_AFTER, _g_after)
    _r0 = asyncio.run(_g_after['_krea2_after_generate'](Sink(), 0, []))
    ck('D5 実行しても 0 枚は ❌ を返す', str(_r0).startswith('❌'), _r0)
    _r0b = asyncio.run(_g_after['_krea2_after_generate'](Sink(), 0, [{'files': ['/no/such/file.png']}]))
    ck('D5 ファイルが実在しないときも ❌（存在確認をすり抜けない）', str(_r0b).startswith('❌'), _r0b)

# 「判定側が ❌ を失敗として扱う」は z_image `_execute_tool` の仕組み。
# Krea2 は後処理の戻り値では判定せず、生成結果 `_results` そのもので tool echo を出し分ける。
# → 同じ意味（0 枚を成功と要約させない）を Krea2 の実装形で検査し、z_image 形は SKIP。
_i_echo = CHAT_SRC.find("_echo = f'生成失敗: 0/")
ck('D5 Krea2 は 0 枚のとき tool 結果を「生成失敗」にする（成功と要約させない）',
   _i_echo > 0 and "生成完了" in CHAT_SRC[max(0, _i_echo - 900):_i_echo],
   'tool echo の失敗分岐が見つからない')
skip('D5 判定側が result.startswith("❌") で失敗扱いにする',
     'z_image の _execute_tool 専用の判定層。Krea2 は _results 有無で tool echo を出し分ける'
     '（上の検査で同じ意味を担保）。')

# ═══════════════════════════════════════════════════════════════════════
# A4 bulk_delete（Discord スラッシュ / z_image 専用）
# ═══════════════════════════════════════════════════════════════════════
print('\n[A4 bulk_delete]')
for _n in ('drive_fail を戻り値に含める', 'drive_fail を初期化している',
           '呼び出し側が fail_count を報告する', '呼び出し側が drive_fail を報告する'):
    skip('A4 ' + _n,
         'Discord の /bulk_delete（画像の一括削除）＋ Drive 削除の集計。h3_server に '
         '_bulk_delete / drive_fail が 0 件（アプリは削除 UI を持たないため移植対象外）。')

# 保存側の「失敗を隠さない」だけは Krea2 にも等価物があるので残す（bulk_save の契約）
_BS = grab_def(REVIEW_SRC, '_bulk_save')
ck('A4 代替: _bulk_save が fail_count / errors を戻り値に含める',
   bool(_BS) and "'fail_count'" in _BS and "'errors'" in _BS)
ck('A4 代替: 呼び出し側（chat dispatch）が fail_count と errors を LLM に返す',
   "_bs_msg += f' / ❌ 失敗 {_res_bs[\"fail_count\"]} 枚'" in CHAT_SRC and
   "_bs_msg += ' / エラー: '" in CHAT_SRC)

print('\n' + '=' * 74)
print(f'FAILS = {len(FAILS)}  {FAILS}')
print(f'SKIPS = {len(SKIPS)}')
for _s in SKIPS:
    print(f'   - {_s}')
sys.exit(1 if FAILS else 0)
