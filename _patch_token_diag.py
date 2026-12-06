# -*- coding: utf-8 -*-
"""base `synbai_discord_bridge.ipynb` に「トークン診断強化」パッチを当てる（2026-08-17）。

背景: suzuki の Colab Secrets が古いトークンを返し続けていたが、起動ログが
`HTTP Error 401` しか出さないため「古い / 空白混入 / 別アプリ / トグルOFF」を
区別できず原因究明に数時間を要した。ログだけで切り分けられるようにする。

B-1: `_get_secret()` に strip + 空白除去の警告（Colab 経路に strip が無い不整合の解消）
B-2: `_print_discord_token_identity()` にトークン指紋(sha256先頭10桁)と長さを出力
     （**トークン本体は絶対に出さない**）。401 のときは原因候補を明示。
B-3: `_get_secret()` の RuntimeError に「ノートブックアクセスのトグル OFF」の可能性を明記し、
     Colab userdata の例外内容を可視化（`_secret()` は無音で握り潰すため base 側で補う）。

真実のソース=base。`_gen_unified_bridge.py` 再生成で unified へ伝播
（generator の repl_once アンカーとは非衝突を確認済み: `_get_secret` / `_print_discord_token_identity`
  / `Discord token 確認失敗` / `v = _secret(name)` はいずれも generator 内に 0 件）。
`_compat_block.py`（COMPAT_SECRETS）は**変更しない**（他6ノートへの波及を避けるため）。
"""
import json, ast

P = 'synbai_discord_bridge.ipynb'
nb = json.load(open(P, encoding='utf-8-sig'))


def cell_join(i):
    return ''.join(nb['cells'][i]['source'])


def set_cell(i, s):
    nb['cells'][i]['source'] = s.splitlines(keepends=True)


def repl(i, old, new, tag):
    s = cell_join(i)
    n = s.count(old)
    assert n == 1, f'[{tag}] cell{i}: 期待1件だが{n}件: {old[:70]!r}'
    set_cell(i, s.replace(old, new))
    print(f'  OK [{tag}] cell{i}')


# ============ B-1 / B-3: cell1 `_get_secret` ============
GS_OLD = '''def _get_secret(name, required=True):
    v = _secret(name)
    if v:
        return v
    if required:
        raise RuntimeError(
            f"Secrets に '{name}' が見つかりません。"
            " Colab: 左サイドバーの🔑 / RunPod: 環境変数 or /workspace/secrets.env に登録してください。")
    return None'''

GS_NEW = '''def _secret_probe(name):
    """Colab userdata が「例外」なのか「未登録/空」なのかを判別する（`_secret()` は無音で握り潰すため）。
    戻り値: ('ok', 値) / ('empty', None) / ('error', 例外の型名+メッセージ) / ('not_colab', None)。2026-08-17 B-3"""
    if not IS_COLAB:
        return ('not_colab', None)
    try:
        from google.colab import userdata
        v = userdata.get(name)
        return ('ok', v) if v else ('empty', None)
    except Exception as _e:
        return ('error', f'{type(_e).__name__}: {_e}')


def _get_secret(name, required=True):
    v = _secret(name)
    if v:
        # Colab 経路は `_secret()` で strip されない（secrets.env 経路のみ strip 済み）。
        # 前後の空白/改行が残ると Discord 等の認証が 401 になり、原因が分からなくなるため
        # ここで一律に落とす。落ちた場合だけ警告する。2026-08-17 B-1
        _vs = v.strip()
        if _vs != v:
            print(f'⚠️ {name}: 前後の空白/改行を除去しました（コピペ事故の可能性）')
        if _vs:
            return _vs
        v = ''
    if required:
        _st, _detail = _secret_probe(name)
        if _st == 'error':
            _hint = (f" Colab Secrets の読み取りで例外が出ています（{_detail}）。"
                     "🔑 パネルで、このノートブックへのアクセス（トグル）が ON か確認してください。")
        elif _st == 'empty':
            _hint = " Colab Secrets には登録されていますが値が空です。値を貼り直してください。"
        else:
            _hint = " Colab: 左サイドバーの🔑 / RunPod: 環境変数 or /workspace/secrets.env に登録してください。"
        raise RuntimeError(f"Secrets に '{name}' が見つかりません。" + _hint)
    return None'''
repl(1, GS_OLD, GS_NEW, 'B-1/B-3 _get_secret')

# ============ B-2: cell7 `_print_discord_token_identity` ============
TI_OLD = '''def _print_discord_token_identity():
    import json as _json_id
    import urllib.request as _urlreq
    try:
        _req = _urlreq.Request(
            'https://discord.com/api/v10/users/@me',
            headers={'Authorization': f'Bot {DISCORD_BOT_TOKEN}', 'User-Agent': 'synbai-comfyui'},
        )
        with _urlreq.urlopen(_req, timeout=10) as _resp:
            _data = _json_id.loads(_resp.read().decode('utf-8'))
        _name = _data.get('username', '?')
        _disc = _data.get('discriminator')
        _tag = _name if not _disc or _disc == '0' else f'{_name}#{_disc}'
        print(f'🤖 Discord token Bot: {_tag} / id={_data.get("id")}')
        print('   ↑ この Bot/Application を Developer Portal で開いて Message Content Intent が ON か確認してください。')
    except Exception as _e:
        print(f'⚠️ Discord token 確認失敗: {_e}')'''

TI_NEW = '''def _token_fingerprint(tok):
    """トークンの指紋（sha256 先頭10桁）と長さ。**トークン本体は絶対に出さない**。2026-08-17 B-2"""
    import hashlib as _hl
    tok = tok or ''
    return f'fp={_hl.sha256(tok.strip().encode()).hexdigest()[:10]} len={len(tok)}'


def _print_discord_token_identity():
    import json as _json_id
    import urllib.request as _urlreq
    _fp = _token_fingerprint(DISCORD_BOT_TOKEN)
    try:
        _req = _urlreq.Request(
            'https://discord.com/api/v10/users/@me',
            headers={'Authorization': f'Bot {DISCORD_BOT_TOKEN}',
                     'User-Agent': 'DiscordBot (https://github.com/Rapptz/discord.py 2.3.2) Python/3.11 aiohttp/3.9.1'},
        )
        with _urlreq.urlopen(_req, timeout=10) as _resp:
            _data = _json_id.loads(_resp.read().decode('utf-8'))
        _name = _data.get('username', '?')
        _disc = _data.get('discriminator')
        _tag = _name if not _disc or _disc == '0' else f'{_name}#{_disc}'
        print(f'🤖 Discord token Bot: {_tag} / id={_data.get("id")} / {_fp}')
        print('   ↑ この Bot/Application を Developer Portal で開いて Message Content Intent が ON か確認してください。')
    except Exception as _e:
        # 401 は「値が古い/別アプリ/空白混入」のいずれでも同じ文言になるため、指紋と切り分け手順を必ず添える。
        _code = getattr(_e, 'code', None)
        print(f'⚠️ Discord token 確認失敗: {_e} / {_fp}')
        if _code == 401:
            print('   → このトークンは Discord に拒否されました（値が古い / 別アプリ / 文字化けのいずれか）。')
            print('   → Developer Portal で Reset Token した直後の値が Secrets に入っているか、')
            print('      上の fp で照合してください（Secrets を変えたら cell1 を再実行、効かなければページ再読み込み）。')
        elif _code == 403:
            print('   → Cloudflare にブロックされた可能性（トークンの正否とは無関係）。')'''
repl(7, TI_OLD, TI_NEW, 'B-2 token identity')


# ============ 検証 + 書き込み ============
def _strip_magics(src):
    out = []
    for line in src.split('\n'):
        st = line.lstrip()
        if st.startswith('!') or st.startswith('%'):
            out.append(line[:len(line) - len(st)] + 'pass')
        else:
            out.append(line)
    return '\n'.join(out)


for i, c in enumerate(nb['cells']):
    if c['cell_type'] == 'code':
        src = cell_join(i)
        try:
            compile(_strip_magics(src), f'<cell{i}>', 'exec', ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
        except SyntaxError as e:
            raise SystemExit(f'compile FAIL cell{i}: {e}')

# トークン本体を print していないことの機械検証（HTTP ヘッダでの使用は正当・print だけを禁止）
_bad = []
for _i, _c in enumerate(nb['cells']):
    if _c['cell_type'] != 'code':
        continue
    for _k, _ln in enumerate(cell_join(_i).split('\n'), 1):
        # `fingerprint(` が `print(` に部分一致するため単語境界で判定する（raw 文字列必須）
        if 'DISCORD_BOT_TOKEN' in _ln and __import__('re').search(r'\bprint\(', _ln):
            _bad.append(f'cell{_i}:{_k}: {_ln.strip()[:100]}')
assert not _bad, 'トークン本体を print している箇所がある:\n' + '\n'.join(_bad)
print('  OK [検証] トークン本体の print なし')

json.dump(nb, open(P, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('WROTE', P)
