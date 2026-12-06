# -*- coding: utf-8 -*-
"""ノート群の回帰チェック（読み取り専用・CI 代わり）。2026-08-17 Phase 5。

背景: 直近の不具合はほぼ全て「自分が入れたガード/機能」が原因だった。
パッチ適用・再生成のたびにこれを実行し、出力の差分を目視することで
「静かに壊れた」状態で出荷するのを防ぐ。

使い方:  python -X utf8 _check_risky_patterns.py
"""
import ast
import json
import re
import sys

NOTEBOOKS = [
    ('synbai_discord_bridge.ipynb', 36),            # base（2026-09-07 /review 追加で 35→36）
    ('synbai_discord_bridge_unified.ipynb', 45),    # unified（2026-08-27 /engine 削除で 45→44、09-07 /review で 45）
    ('synbai_discord_bridge_unified_setup.ipynb', 0),
]

# 再生成で消えてはいけないマーカー（機能ごとの代表的な識別子）
MARKERS = [
    '_abort_by_channel',       # P0 /stop
    '_ensure_ckpt_local',      # Part H モデル実体化
    'filmic tonality',         # Part I 光学語
    '_find_queued_pid',        # C-2 二重投入防止
    '_token_fingerprint',      # トークン診断
    '_secret_probe',           # Secrets 例外の可視化
    '_tool_calls_total',       # G1 暴走ガード
    '_gen_kw_soft',            # F1 依頼系の生成意図
    '_scene_pool_commit',      # F7 peek/commit
    '_krea2_strip_gloss',      # 艶語サニタイザ
    '_krea2_camera_spec',      # カメラアングル機械注入（None ゲート型・byte 一致保証）
]

RE_MAGIC = re.compile(r'^\s*[!%]')


def cell_sources(path):
    nb = json.load(open(path, encoding='utf-8-sig'))
    return nb, [(i, ''.join(c['source'])) for i, c in enumerate(nb['cells']) if c['cell_type'] == 'code']


def strip_magics(src):
    out = []
    for line in src.split('\n'):
        st = line.lstrip()
        out.append(line[:len(line) - len(st)] + 'pass' if (st.startswith('!') or st.startswith('%')) else line)
    return '\n'.join(out)


def main():
    fails = []
    checked = 0        # 実際に検査できたノートの数（全 SKIP で「ALL OK」と嘘をつかないため）
    print('=' * 78)
    print('SYNBAI ノート回帰チェック')
    print('=' * 78)

    for path, want_slash in NOTEBOOKS:
        try:
            nb, cells = cell_sources(path)
        except FileNotFoundError:
            print(f'\n[{path}] SKIP（ファイルなし）')
            continue
        checked += 1

        # --- 1. compile ---
        bad = []
        for i, src in cells:
            try:
                compile(strip_magics(src), f'<{path}:{i}>', 'exec', ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
            except SyntaxError as e:
                bad.append(f'cell{i}: {e}')
        joined = '\n'.join(s for _, s in cells)
        slash = len(re.findall(r'@tree\.command', joined))

        print(f'\n[{path}]')
        print(f'  cells={len(nb["cells"])} code={len(cells)} compile={"OK" if not bad else "FAIL"} '
              f'slash={slash}（期待 {want_slash}）')
        for b in bad:
            print(f'    ! {b}')
            fails.append(f'{path} compile {b}')
        if slash != want_slash:
            fails.append(f'{path} slash {slash}!={want_slash}')

        # --- 2. 制御文字 0x08（非 raw 文字列の \b がバックスペース化した痕跡）---
        raw = open(path, 'rb').read()
        n_bs = raw.count(b'\x08')
        print(f'  制御文字 0x08: {n_bs} 件' + ('  ← 要確認' if n_bs else ''))
        if n_bs:
            fails.append(f'{path} 0x08 x{n_bs}')

        # --- 3. except: pass の件数（増加を目視するための指標）---
        n_pass = len(re.findall(r'except[^\n]*:\s*\n\s*pass\b', joined)) + \
                 len(re.findall(r'except[^\n]*:\s*pass\b', joined))
        print(f'  except: pass = {n_pass} 件（増えていたら「失敗が見えなくなる箇所」を疑う）')

        # --- 4. ターンごと中断を伴うガード（per-call skip が既定・中断は最終手段）---
        guards = []
        for i, src in cells:
            for m in re.finditer(r'^\s*(if\s+[^\n]*(?:_dup|_flood|_over_limit|_nongen|_abort|_fatal|'
                                 r'sig_counts|calls_total)[^\n]*):\s*$', src, re.M):
                ln = src[:m.start()].count('\n') + 1
                # 直後 25 行に return/break があるか
                tail = src[m.end():m.end() + 1200]
                kind = 'ターン中断' if re.search(r'^\s*(return|break)\b', tail, re.M) else 'skip/警告'
                guards.append((i, ln, kind, m.group(1).strip()[:76]))
        print(f'  ガード判定: {len(guards)} 件')
        for i, ln, kind, txt in guards:
            print(f'    - cell{i}:{ln} [{kind}] {txt}')

    # --- 5. マーカー健在（unified で確認）---
    try:
        _, cells = cell_sources('synbai_discord_bridge_unified.ipynb')
        u = '\n'.join(s for _, s in cells)
        print('\n[マーカー健在チェック / unified]')
        for m in MARKERS:
            ok = m in u
            print(f'  {"OK  " if ok else "MISS"} {m}')
            if not ok:
                fails.append(f'marker missing: {m}')
    except FileNotFoundError:
        pass

    print('\n' + '=' * 78)
    if checked == 0:
        # 2026-09-18 の Discord 全廃で検査対象（bridge ノート）が 1 本も無くなった。
        # 何も見ていないのに ALL OK を返すのは「嘘の成功」なので、明示して落とす。
        print('検査対象のノートが 1 本もありません（Discord bridge は 2026-09-18 に全廃）。')
        print('h3_server の回帰は `_tests/run_all.py` が見ます。このスクリプトは役目を終えました。')
        return 1
    if fails:
        print(f'FAIL: {len(fails)} 件')
        for f in fails:
            print(f'  - {f}')
        return 1
    print('ALL OK')
    return 0


if __name__ == '__main__':
    sys.exit(main())
