# -*- coding: utf-8 -*-
"""
_patch_panel_help_base.py

base ノート `synbai_discord_bridge.ipynb`（真実のソース）へ「/panel コックピット（読取専用）＋自動 /help」を追加するパッチ。
Phase 0 会話#A。40コマンドの発見性欠如（/help 不在）と状態の分散表示（今のエンジン/LoRA/ckpt/tune/ストック残が1発で見えない）を解消。

追加（cell7、いずれも @tree.command・_ch_ok ガード付き）:
  - /help  : tree.get_commands(guild=_GUILD) を接頭辞でグループ化して自動生成。コマンド追加時のヘルプ保守ゼロ。
             コマンド数に依存せず 1900 字チャンクで ephemeral 送信（embed 6000 字上限を回避）。
  - /panel : このチャンネルの現在設定（エンジン/会話モデル/checkpoint/顔LoRA/チューニング上書き/シチュ残/選択枚数）を 1 embed。
             状態アクセサは全て globals().get で guarded ＝ base standalone（unified 専用関数が無い）でも壊れず degrade。

会話エンジン核心には非接触（生成ループ・chat_turn・ガード類に触れない）。インタラクティブボタン（エンジン切替/生成/保存）は後続の別パッチ。
流儀: 既存 _patch_*.py と同じ。アンカー完全一致 str.replace（count assert）→ compile 検証 → 保存 → json 再検証。
"""
import ast
import json
import sys

NB = 'synbai_discord_bridge.ipynb'


def _cell_src(cell):
    return ''.join(cell['source'])


def _set_cell(cell, s):
    cell['source'] = s.splitlines(keepends=True)


def repl_once(s, old, new, label):
    n = s.count(old)
    assert n == 1, f'[{label}] アンカー一致数 {n}（期待 1）'
    return s.replace(old, new, 1)


PANEL_HELP = '''# ── /help（自動生成）・/panel（現在設定の1画面表示）（Phase 0 会話#A・2026-07-14） ──
@tree.command(name='help', description='使えるスラッシュコマンド一覧（カテゴリ別・自動生成）', guild=_GUILD)
async def cmd_help(itx: discord.Interaction):
    if not _ch_ok(itx):
        return await itx.response.send_message('このチャンネルでは使えません', ephemeral=True)
    _cmds = sorted(tree.get_commands(guild=_GUILD), key=lambda c: c.name)
    _groups = {}
    for _c in _cmds:
        _groups.setdefault(_c.name.split('_')[0], []).append(_c)
    _txt = '\\U0001f4d6 コマンド一覧（計 ' + str(len(_cmds)) + ' 個）' + chr(10)
    for _g in sorted(_groups):
        _txt += chr(10) + '**' + _g + '**' + chr(10)
        _txt += chr(10).join('`/' + _c.name + '` — ' + (_c.description or '') for _c in _groups[_g]) + chr(10)
    await itx.response.defer(ephemeral=True)
    _buf = ''
    for _line in _txt.split(chr(10)):
        if len(_buf) + len(_line) + 1 > 1900:
            await itx.followup.send(_buf, ephemeral=True)
            _buf = ''
        _buf += _line + chr(10)
    if _buf.strip():
        await itx.followup.send(_buf, ephemeral=True)

@tree.command(name='panel', description='このチャンネルの現在設定（エンジン/LoRA/ckpt/チューニング/シチュ残/選択）を1画面表示', guild=_GUILD)
async def cmd_panel(itx: discord.Interaction):
    if not _ch_ok(itx):
        return await itx.response.send_message('このチャンネルでは使えません', ephemeral=True)
    cid = itx.channel_id
    def _gg(name):
        return globals().get(name)
    _re = _gg('_resolve_engine')
    _eng = _re(cid) if callable(_re) else 'z_image'
    _mk = _gg('_model_key_by_channel') or {}
    _model = _mk.get(cid, _gg('_DEFAULT_LLM_KEY') or 'hermes')
    _ckpt = '(既定)'
    _gk = _gg('_get_krea2_checkpoint')
    if _eng == 'krea2' and callable(_gk):
        try:
            _ckpt = str(_gk(cid))
        except Exception:
            pass
    _lora = '(なし)'
    _gcl = _gg('_get_channel_lora')
    if callable(_gcl):
        try:
            _sel = _gcl(cid, _eng) or {}
            if _sel.get('file'):
                _lora = _sel['file'].rsplit('/', 1)[-1] + ' (str ' + str(_sel.get('strength', 0.8)) + ')'
        except Exception:
            pass
    _tbc = _gg('_tuning_by_channel') or {}
    _ov = _tbc.get(cid, {}) or {}
    _tune = ', '.join(str(k) + '=' + str(v) for k, v in list(_ov.items())[:12]) if _ov else '(既定のまま)'
    _scene = '-'
    _sck = _gg('_scene_char_key')
    _sps = _gg('_scene_pool_status')
    if callable(_sck) and callable(_sps):
        try:
            _st = _sps(_sck(cid))
            _scene = '未使用 ' + str(_st.get('unused', '?')) + ' / 全 ' + str(_st.get('total', '?'))
        except Exception:
            pass
    _sel_n = 0
    _gs = _gg('_get_selection')
    if callable(_gs):
        try:
            _sel_n = len(_gs(cid))
        except Exception:
            pass
    _emb = discord.Embed(title='\\U0001f39b\\ufe0f コントロールパネル', color=0x2ecc71)
    _emb.add_field(name='エンジン', value=str(_eng), inline=True)
    _emb.add_field(name='会話モデル', value=str(_model), inline=True)
    _emb.add_field(name='チェックポイント', value=_ckpt[:200], inline=True)
    _emb.add_field(name='顔LoRA', value=_lora[:1024], inline=False)
    _emb.add_field(name='チューニング上書き', value=_tune[:1024], inline=False)
    _emb.add_field(name='シチュ・ストック', value=_scene, inline=True)
    _emb.add_field(name='選択中', value=str(_sel_n) + ' 枚', inline=True)
    _emb.set_footer(text='変更は /engine /model /lora /checkpoint /tune /scenes、コマンド一覧は /help')
    await itx.response.send_message(embed=_emb, ephemeral=True)


'''


def main():
    nb = json.load(open(NB, encoding='utf-8'))
    c7 = nb['cells'][7]
    s7 = _cell_src(c7)

    s7 = repl_once(
        s7,
        '# ── ブロック実行（Colab idle 死回避） ',
        PANEL_HELP + '# ── ブロック実行（Colab idle 死回避） ',
        'cell7 panel/help')

    try:
        ast.parse(s7)
    except SyntaxError as e:
        print(f'❌ cell7 構文エラー: {e}')
        sys.exit(1)

    _set_cell(c7, s7)
    with open(NB, 'w', encoding='utf-8') as f:
        json.dump(nb, f, ensure_ascii=False, indent=1)
        f.write('\n')

    json.load(open(NB, encoding='utf-8'))
    print('OK: _patch_panel_help_base.py 適用完了（/help 自動生成 + /panel 現在設定表示）')


if __name__ == '__main__':
    main()
