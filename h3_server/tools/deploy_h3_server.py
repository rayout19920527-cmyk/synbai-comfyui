# -*- coding: utf-8 -*-
"""h3_server パッケージを配備先へコピーする（PC: C:/synbai_h3/server/h3_server）。

  python h3_server/tools/deploy_h3_server.py            # 既定の配備先へ
  python h3_server/tools/deploy_h3_server.py --dest D:/x  # 任意

配備先は「パッケージの親ディレクトリ」。起動は配備先で
  <venv python> -m h3_server.server
真実のソースはリポジトリ側（このファイルの親の親）。配備先を手で編集しない。
コピー前に _tests/t_h3_core.py と _tests/t_h3_server.py を回し、落ちたら配備しない。
"""
import argparse
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.normpath(os.path.join(HERE, '..'))          # h3_server/
REPO = os.path.normpath(os.path.join(PKG, '..'))
DEFAULT_DEST = os.environ.get('SYNBAI_H3_ROOT', 'C:/synbai_h3') + '/server'

EXCLUDE_DIRS = {'__pycache__', '.pytest_cache'}


def run_tests(python):
    for t in ('t_h3_core', 't_h3_server'):
        r = subprocess.run([python, '-X', 'utf8', os.path.join(REPO, '_tests', t + '.py')],
                           cwd=REPO, capture_output=True, text=True, encoding='utf-8', errors='replace')
        tail = (r.stdout or '').strip().splitlines()[-1:] or ['']
        print(f'  {t}: exit={r.returncode} {tail[0][:80]}')
        if r.returncode != 0:
            print((r.stdout or '')[-2000:])
            raise SystemExit(f'{t} が落ちたので配備しません')


def copy_pkg(dest_parent):
    dst = os.path.join(dest_parent, 'h3_server')
    os.makedirs(dest_parent, exist_ok=True)
    n = 0
    for dp, dn, fn in os.walk(PKG):
        dn[:] = [d for d in dn if d not in EXCLUDE_DIRS]
        rel = os.path.relpath(dp, PKG)
        out_dir = os.path.join(dst, rel) if rel != '.' else dst
        os.makedirs(out_dir, exist_ok=True)
        for f in fn:
            if f.endswith(('.pyc',)):
                continue
            shutil.copy2(os.path.join(dp, f), os.path.join(out_dir, f))
            n += 1
    return dst, n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dest', default=DEFAULT_DEST)
    ap.add_argument('--python', default=os.environ.get('SYNBAI_H3_ROOT', 'C:/synbai_h3') + '/venv/Scripts/python.exe')
    ap.add_argument('--skip-tests', action='store_true')
    a = ap.parse_args()
    python = a.python if os.path.exists(a.python) else sys.executable
    if not a.skip_tests:
        print('テスト:')
        run_tests(python)
    dst, n = copy_pkg(a.dest)
    print(f'配備: {dst}  ({n} ファイル)')
    print(f'起動:  cd {a.dest} && "{python}" -m h3_server.server')
    print(f'トークン: cd {a.dest} && "{python}" -m h3_server.server --init-token')
    return 0


if __name__ == '__main__':
    sys.exit(main())
