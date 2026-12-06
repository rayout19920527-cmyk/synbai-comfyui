# -*- coding: utf-8 -*-
"""h3_server/krea2_chat.py（bridge_body.py から切り出した Krea2 会話エンジン）の回帰テスト。

  A*  … 抽出の不変条件（Discord 無し・sink 化・寸法が元と同じ）
  B*  … **channel→sink の改名以外は元と 1 バイト同じ**（AST を正規化して突合）
  C*  … 偽 LLM で 1 ターン通す（GPU も API キーも要らない）

使い方: プロジェクトルートで  python -X utf8 _tests/t_krea2_chat.py
元ファイル C:/synbai/bridge_body.py が無い環境では B* をスキップする。
"""
import ast
import asyncio
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CHAT = os.path.join(ROOT, 'h3_server', 'krea2_chat.py')
BRIDGE = os.environ.get('SYNBAI_KREA2_BRIDGE', 'C:/synbai/bridge_body.py')
sys.path.insert(0, ROOT)

FAILS = []


def ck(name, cond, extra=''):
    print(('  OK   ' if cond else '  FAIL ') + name
          + (('   ' + str(extra)[:300]) if (extra and not cond) else ''))
    if not cond:
        FAILS.append(name)


SRC = open(CHAT, encoding='utf-8').read()
TREE = ast.parse(SRC)

print('=' * 70)
print('[A] 抽出の不変条件')
print('=' * 70)
ck('A1 import discord が無い', 'import discord' not in SRC)
ck('A2 channel.send( が無い', 'channel.send(' not in SRC)
ck('A3 await channel が無い', 'await channel' not in SRC)
ck('A4 sink.send( がある', SRC.count('sink.send(') >= 40, SRC.count('sink.send('))
ck('A5 ChatSink がある', 'class ChatSink' in SRC and 'class ListSink' in SRC)
ck('A6 秘密情報で import 時に raise しない', 'required=ENABLE_CLAUDE_REFINE' not in SRC)
for fn in ('chat_turn_krea2', '_chat_turn_krea2_locked', '_prune_history_krea2',
           '_to_native_messages_krea2', '_to_hermes_messages_krea2', '_strip_thinking_krea2',
           '_parse_tool_calls_krea2', '_krea2_strip_nudges', '_krea2_build_openai_tools',
           '_scene_pool_peek', '_scene_pool_commit', '_scene_pool_add', '_abort_requested_krea2',
           '_resolve_llm', '_llm_client', '_llm_select_matching',
           '_krea2_notify_materialize', 'missing_keys'):
    ck(f'A7 def {fn} がある', f'def {fn}(' in SRC)

from h3_server import krea2_chat as C   # noqa: E402

print('=' * 70)
print('[A] 寸法（元と同じであること）')
print('=' * 70)
# 2026-09-23: 売れ筋リモート撤去で 18,379 → 18,263、SNS 化（自撮り節の追加と
#   ポスター向けカタログの圧縮）で 18,363。予算は t_budget が見る。
ck('A8 system が 18,363 字', len(C._CHAT_SYSTEM_KREA2) == 18363, len(C._CHAT_SYSTEM_KREA2))
ck('A9 ツール XML が 15,533 字', len(C._KREA2_TOOL_XML) == 15533, len(C._KREA2_TOOL_XML))
# run_market_research を 2026-09-23 に撤去したので 9 → 8。
ck('A10 ツールが 8 個', len(C._NL_TOOLS_KREA2) == 8,
   [t['function']['name'] for t in C._NL_TOOLS_KREA2])
ck('A11 few-shot が 14 例', C._KREA2_TOOL_XML.count('Example (') == 14,
   C._KREA2_TOOL_XML.count('Example ('))
ck('A12 シチュ種が 38 件', len(C._SCENE_POOL_SEED) == 38, len(C._SCENE_POOL_SEED))
ck('A13 履歴は 4 ターン（8 件）上限', C._prune_history_krea2.__defaults__ == (4,),
   C._prune_history_krea2.__defaults__)
ck('A14 既定エンジンは grok', C._DEFAULT_LLM_KEY == 'grok')
ck('A15 Pod モードの既定を引き継いでいる', C.KREA2_POD_PROMPT is True)

print('=' * 70)
print('[B] channel→sink の改名以外は元と同じ')
print('=' * 70)


def _norm(src_text):
    """sink を channel に戻して AST 文字列にする（改名だけなら一致するはず）。"""
    t = ast.parse(src_text)
    for n in ast.walk(t):
        if isinstance(n, ast.Name) and n.id == 'sink':
            n.id = 'channel'
        elif isinstance(n, ast.arg) and n.arg == 'sink':
            n.arg = 'channel'
    return ast.unparse(t)


if os.path.exists(BRIDGE):
    _b = ast.parse(open(BRIDGE, encoding='utf-8').read())

    def _funcs(tree):
        """名前 → 定義の列（同名が複数あればソース順に全部）。

        krea2_chat は _resolve_llm を「逐語版 + 失効対応版」の 2 つ持つので、
        後勝ちの dict にすると逐語性の検査が通らなくなる。
        """
        out = {}
        for n in tree.body:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                out.setdefault(n.name, []).append(n)
        return out

    fb, fc = _funcs(_b), _funcs(TREE)
    common = sorted(set(fb) & set(fc))
    ck('B1 共通関数が十分にある（抽出時 30）', len(common) >= 28, len(common))

    # 意図して変えたもの。増やすときは「なぜ逐語でないのか」を書けること。
    ALLOW = {
        'chat_turn_krea2', '_chat_turn_krea2_locked',   # channel→sink（改名）＋既定値 channel_id=0
        # ヘッダで置き換えたもの（bridge の実装は持ってこない）
        '_secret',                    # Colab Secrets → 環境変数 / secrets.env。import 時に raise しない
        '_channel_label',             # チャンネル統合でラベルは無い
        '_refresh_status',            # Discord のステータスメッセージ編集。アプリは画面が持つ
        '_spawn_bg',                  # bridge のループ取得ではなく ensure_future
        '_bulk_save',                 # krea2_review に委譲
        '_llm_select_matching',       # Discord のメタ表示ではなく prompt_meta を渡す
        '_krea2_notify_materialize',  # channel → sink
        '_krea2_resolve_ref_image',   # /pose → krea2_state が持つ参照
    }
    diff = []
    for n in common:
        a = ast.unparse(fb[n][-1])
        if not any(ast.unparse(x) == a for x in fc[n]):
            diff.append(n)
    unexpected = [n for n in diff if n not in ALLOW]
    ck('B2 allowlist 外の関数が元と一致', not unexpected, unexpected)

    # 会話の本体は「sink を channel に戻せば完全一致」＝改名しかしていないことの証明
    for n in ('chat_turn_krea2', '_chat_turn_krea2_locked'):
        a = ast.unparse(fb[n][-1])
        b = _norm(ast.unparse(fc[n][-1]))
        # 引数の既定値（channel_id=0）と、置き換えた 2 箇所の呼び出しだけは差が出る
        b = b.replace('channel_id=0', 'channel_id').replace(
            '_krea2_after_generate(channel, channel_id, _results)',
            "_post_generation_pipeline(channel, channel_id, _results, 'krea2')")
        ck(f'B3 {n} は改名と差し替え以外に差が無い', a == b,
           _first_diff(a, b) if a != b else '')

    for name in ('_prune_history_krea2', '_to_native_messages_krea2', '_strip_thinking_krea2',
                 '_parse_tool_calls_krea2', '_krea2_strip_nudges', '_krea2_build_openai_tools',
                 '_scene_pool_peek', '_scene_pool_commit', '_scene_pool_add',
                 '_resolve_llm', '_llm_client'):
        ck(f'B4 {name} は元と一致（逐語版が残っている）',
           name in fc and any(ast.unparse(x) == ast.unparse(fb[name][-1]) for x in fc[name]))

    # _resolve_llm は「逐語版を残したうえで、鍵の失効に耐える版で上書き」している。
    # bridge は XAI_API_KEY が**空**のときしか hermes に落ちず、鍵が失効すると毎ターン 400 で
    # 会話が死ぬ（2026-09-18 実機）。空と失効を同じに扱う。
    ck('B7 _resolve_llm は 2 つある（逐語版 + 失効対応版）', len(fc.get('_resolve_llm', [])) == 2,
       len(fc.get('_resolve_llm', [])))
    ck('B8 失効対応版が後ろにある（こちらが効く）',
       fc.get('_resolve_llm') and '_LLM_DEAD' in ast.unparse(fc['_resolve_llm'][-1]))
    ck('B9 逐語版も残っている（_resolve_llm_verbatim で参照）',
       '_resolve_llm_verbatim = _resolve_llm' in SRC)

    # プロンプトの実体（1 文字でも違うと絵が変わる）
    def _const(tree, names):
        out = {}
        for n in tree.body:
            if isinstance(n, ast.Assign):
                for t in n.targets:
                    if isinstance(t, ast.Name) and t.id in names:
                        out[t.id] = ast.unparse(n)
        return out

    WANT = {'_CHAT_SYSTEM_KREA2', '_KREA2_TOOL_XML', '_SCENE_POOL_SEED', '_RESET_WORDS',
            '_IMG_ANALYSIS_SCHEMA_PROMPT', '_LLM_REGISTRY', '_REFUSAL_MARKERS'}
    cb, cc = _const(_b, WANT), _const(TREE, WANT)
    miss = sorted(WANT - set(cc))
    ck('B5 プロンプト定数が全部ある', not miss, miss)
    cdiff = sorted(n for n in (set(cb) & set(cc)) if cb[n] != cc[n])
    ck('B6 プロンプト定数が元と一致', not cdiff, cdiff)
else:
    print('  SKIP  元ファイルが無いので B* を省略:', BRIDGE)

print('=' * 70)
print('[C] 偽 LLM で 1 ターン通す')
print('=' * 70)


class _Msg:
    def __init__(self, content=None, tool_calls=None):
        self.content = content
        self.tool_calls = tool_calls or []


class _TC:
    def __init__(self, name, args, i=0):
        self.id = f'call_{i}'
        self.type = 'function'
        self.function = type('F', (), {'name': name, 'arguments': json.dumps(args)})()


class _Rsp:
    def __init__(self, msg):
        self.choices = [type('Ch', (), {'message': msg})()]


class _FakeClient:
    """1 回目でツールを呼び、2 回目以降は本文だけ返す（＝1 ターン 1 生成で抜ける）。"""

    def __init__(self, script):
        self.script = list(script)
        self.calls = []
        self.chat = type('C', (), {'completions': self})()

    def create(self, **kw):
        self.calls.append(kw)
        return _Rsp(self.script.pop(0) if self.script else _Msg('おしまい'))


def _first_diff(a, b):
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return f'…{a[max(0, i-60):i+60]!r} != …{b[max(0, i-60):i+60]!r}'
    return f'長さ {len(a)} != {len(b)}'


async def _run():
    from h3_server import krea2_review as R
    R._pending_images.clear()
    R._selection_by_channel.clear()
    R._review_sessions.clear()
    C._chat_history_krea2.clear()

    made = []

    def _fake_gen(prompt, **kw):
        made.append((prompt, kw))
        p = os.path.join(ROOT, '_tests', '.tmp_chat_img.png')
        with open(p, 'wb') as f:
            f.write(b'\x89PNG\r\n\x1a\n' + b'0' * 64)
        return {'files': [p], 'seed': 7, 'variant': 'krea2', 'scene_type': kw.get('scene_type'),
                'width': kw.get('width'), 'height': kw.get('height')}

    C.generate_krea2_discord = _fake_gen
    fake = _FakeClient([_Msg('いっとくね！', [_TC('generate_krea2', {
        'prompt': 'a woman in a cotton dress', 'count': 2, 'scene_type': 'solo'})])])
    C._resolve_llm = lambda cid: (fake, 'fake-model', 'grok', 'Fake')

    sink = C.ListSink()
    await C.chat_turn_krea2('白いワンピで2枚作って', sink, 0)

    ck('C1 生成が 2 枚呼ばれた', len(made) == 2, len(made))
    ck('C2 相棒の一言が先に出る', any('いっとく' in m for m in sink.messages), sink.messages[:3])
    # 年齢アンカー・写真品質句は実 generator の中で付く（ここでは stub なので付かないのが正しい）。
    # ここで見るのは「LLM が書いた prompt がそのまま渡ること」と「解像度ガードが効くこと」。
    ck('C3 LLM の prompt がそのまま渡る',
       made and made[0][0] == 'a woman in a cotton dress', made[0][0][:60] if made else '')
    ck('C3b サイズ未指定なら既定 1024x1280（4:5）に矯正される',
       made and (made[0][1].get('width'), made[0][1].get('height')) == (1024, 1280),
       made[0][1] if made else '')
    ck('C4 検品セッションが開く', R.public_review(0)['total'] == 2, R.public_review(0))
    ck('C5 履歴に user と assistant が残る',
       len(C._chat_history_krea2.get(0, [])) >= 2, C._chat_history_krea2.get(0))
    ck('C6 ツールが native で渡っている',
       any('tools' in kw for kw in fake.calls), [sorted(k) for k in fake.calls][:1])
    ck('C7 system に売れ筋ガイドが入っている',
       any('売れ筋ガイド' in (kw['messages'][0]['content']) for kw in fake.calls))

    # 質問ターンは生成しない（2026-08-19 の「質問なのに勝手に生成する」対策）
    made.clear()
    fake2 = _FakeClient([_Msg('上からになるのはカメラ指定が無いからだよ')])
    C._resolve_llm = lambda cid: (fake2, 'fake-model', 'grok', 'Fake')
    sink2 = C.ListSink()
    await C.chat_turn_krea2('生成する前になんで上からのアングルになるか教えて', sink2, 0)
    ck('C8 質問ターンでは生成しない', not made, made)
    ck('C9 質問には答える', any('カメラ' in m for m in sink2.messages), sink2.messages)
    _tc = [kw.get('tool_choice') for kw in fake2.calls]
    ck('C10 質問ターンは tool_choice=none', _tc and _tc[0] == 'none', _tc)

    # 中断: ターン開始時にフラグはクリアされる仕様なので、生成が始まってから立てる
    made.clear()

    def _gen_then_abort(prompt, **kw):
        C._abort_by_channel[0] = True      # 1 枚目のあとに「止めて」が来た状況
        return _fake_gen(prompt, **kw)

    C.generate_krea2_discord = _gen_then_abort
    fake3 = _FakeClient([_Msg('やるね', [_TC('generate_krea2', {'prompt': 'x', 'count': 5})])])
    C._resolve_llm = lambda cid: (fake3, 'fake-model', 'grok', 'Fake')
    sink3 = C.ListSink()
    await C.chat_turn_krea2('5枚生成して', sink3, 0)
    ck('C11 中断でバッチが途中で止まる（5 枚投げない）', len(made) < 5, len(made))
    ck('C12 中断したことを伝える', any('中断' in m for m in sink3.messages), sink3.messages)
    C._abort_by_channel.pop(0, None)
    try:
        os.remove(os.path.join(ROOT, '_tests', '.tmp_chat_img.png'))
    except OSError:
        pass


asyncio.run(_run())

print('=' * 70)
if FAILS:
    print('FAILS:', FAILS)
    sys.exit(1)
print('ALL OK')
