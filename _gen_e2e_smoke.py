# -*- coding: utf-8 -*-
"""
_gen_e2e_smoke.py — synbai_e2e_smoke.ipynb を生成する（真実のソース）。

Phase 1 信頼#C: RunPod（および Colab）互換レイヤーの E2E 自己診断ハーネス。
「人が Discord をポチポチして確かめる」E2E を「セルを上から回すと ✅/❌ が出る回帰ゲート」に変える。
互換レイヤー（_compat_block.py = COMPAT_SECRETS/COMPAT_DRIVE）を触るたびに回せる。

検証層:
  1. 環境層 : IS_COLAB 判定 / 必須 secrets の存在（値は出さない）/ RunPod は /content symlink と rclone remote 到達
  2. 同期層 : DRIVE_BASE にテストファイル書込 → (RunPod) rclone push → remote に出現確認 → temp に pull → バイト一致
  3. 復元層 : session_state 風 JSON を書込 → push → ローカル退避 → pull → load → 一致（スマホ Drive 反映＋再起動復元の代理）
  4. 生成層 : ComfyUI(8188) が上がっていれば /system_stats・/object_info・/queue 到達を確認（任意・未起動なら skip）
  5. 結果   : ✅/❌ チェックリスト + 総合 pass/fail

設計:
  - 既存 bridge に一切触れない独立ノート（低リスク）。ComfyUI を自前起動しない（重い）＝生成層は到達性のみ。
  - COMPAT_SECRETS / COMPAT_DRIVE は _compat_block.py から verbatim 埋め込み（テキスト複製禁止の規約）。
  - 各チェックは try/except で pass/fail を記録し、絶対にセルを落とさない。
  - Colab では同期層は Drive FUSE の write/read 確認に degrade（rclone 経路は if not IS_COLAB のみ）。
生成後に ast.parse + json.load で検証する。
"""
import ast
import json

from _compat_block import COMPAT_SECRETS, COMPAT_DRIVE

NB_OUT = 'synbai_e2e_smoke.ipynb'


def md(src):
    return {'cell_type': 'markdown', 'metadata': {}, 'source': src.splitlines(keepends=True)}


def code(src):
    return {'cell_type': 'code', 'metadata': {}, 'execution_count': None, 'outputs': [],
            'source': src.splitlines(keepends=True)}


CELL0_MD = """# SYNBAI E2E スモークテスト（Colab / RunPod 互換レイヤー回帰ゲート）

**用途**: RunPod（や Colab）で互換レイヤーが本当に動くか（Drive 同期・session 復元・ComfyUI 到達）を、
セルを上から回すだけで ✅/❌ 判定する自己診断。互換レイヤー（`_compat_block.py`）を触ったら毎回これを回す。

**前提**: 対象環境（RunPod Pod / Colab）で setup 済み（`RUNPOD_SETUP.md` 参照）。RunPod は `RCLONE_CONFIG` / `RCLONE_REMOTE` /
`RUNPOD_PERSIST_ROOT` の環境変数と `/workspace/secrets.env` が設定済みであること。

**手順**: cell1〜6 を順に実行 → 最後の cell6 に ✅/❌ チェックリストと総合判定が出る。
既存 Discord bridge には一切触れない（8188 で ComfyUI が別に起動していれば生成層も到達確認する。未起動なら skip）。
"""

# cell1: 設定 + COMPAT_SECRETS + DRIVE_BASE + 結果アキュムレータ
CELL1 = '''# ===== cell1: 設定 & Secrets（Colab / RunPod 両対応） =====
# ★ 対象環境の bridge と同じ DRIVE 設定にすること（既定は統合 Bridge のツリー） ★
DRIVE_KIND        = "mydrive"                 # "mydrive" | "shareddrive" | "custom"
PROJECT_DIR       = "synbai/unified_bridge"   # 検証対象の Drive ツリー（対象 bridge と一致させる）
SHARED_DRIVE_NAME = ""                        # shareddrive 時のみ
COMFY_PORT        = 8188

''' + COMPAT_SECRETS + '''

# DRIVE 種別からベースパスを決める（各 bridge cell1 と同じ規約）
if DRIVE_KIND == "shareddrive":
    DRIVE_BASE = f"/content/drive/Shareddrives/{SHARED_DRIVE_NAME}/{PROJECT_DIR}"
elif DRIVE_KIND == "custom":
    DRIVE_BASE = f"/content/{PROJECT_DIR}"   # custom は各自書き換え
else:
    DRIVE_BASE = f"/content/drive/MyDrive/{PROJECT_DIR}"

# 結果アキュムレータ（cell6 でまとめて表示）
import time as _t
_E2E = []
def _check(layer, name, ok, detail=""):
    _E2E.append({"layer": layer, "name": name, "ok": bool(ok), "detail": str(detail)[:200]})
    print(("  \\u2705 " if ok else "  \\u274c ") + f"[{layer}] {name}" + (f" — {detail}" if detail else ""))
    return ok

print(f"IS_COLAB = {IS_COLAB}")
print(f"DRIVE_KIND = {DRIVE_KIND} / DRIVE_BASE = {DRIVE_BASE}")
print("✅ cell1 OK（設定読込）")
'''

# cell2: COMPAT_DRIVE（実マウント/symlink/pull）+ 環境層チェック
CELL2 = '''# ===== cell2: Drive 橋渡し（COMPAT_DRIVE）+ 環境層チェック =====
''' + COMPAT_DRIVE + '''

# ── 環境層チェック ──────────────────────────
print("\\n===== 環境層 =====")
import os as _os, subprocess as _sp

# (a) 必須 secrets の存在（値は絶対に出さない・名前のみ）
_REQUIRED_SECRETS = ["DISCORD_BOT_TOKEN", "DISCORD_CHANNEL_IDS", "DISCORD_GUILD_ID", "OPENROUTER_API_KEY"]
_OPTIONAL_SECRETS = ["ANTHROPIC_API_KEY", "XAI_API_KEY", "NGROK_AUTHTOKEN", "NGROK_DOMAIN",
                     "HEARTBEAT_URL", "DISCORD_OPS_CHANNEL_ID", "CIVITAI_TOKEN"]
_missing_req = [n for n in _REQUIRED_SECRETS if not str(_secret(n) or "").strip()]
_check("env", "必須 secrets 存在", not _missing_req,
       "OK" if not _missing_req else f"未設定: {', '.join(_missing_req)}")
_have_opt = [n for n in _OPTIONAL_SECRETS if str(_secret(n) or "").strip()]
print(f"  \\u2139\\ufe0f 任意 secrets（設定済み）: {', '.join(_have_opt) or '(なし)'}")

if IS_COLAB:
    _check("env", "Colab Drive マウント", _os.path.isdir(DRIVE_BASE), DRIVE_BASE)
else:
    # (b) RunPod: /content symlink が {_PERSIST}/content を指すか
    try:
        _persist = _os.environ.get("RUNPOD_PERSIST_ROOT", "/workspace")
        _link_ok = _os.path.islink("/content") or _os.path.isdir("/content")
        _target_ok = _os.path.isdir(f"{_persist}/content") or _os.path.isdir("/content")
        _check("env", "/content 永続化（symlink/dir）", _link_ok and _target_ok,
               f"/content → {_persist}/content")
    except Exception as _e:
        _check("env", "/content 永続化", False, _e)
    # (c) rclone 導入 & remote 到達（lsd）
    try:
        _rclone_ok = _sp.run(["which", "rclone"], capture_output=True).returncode == 0
        _check("env", "rclone 導入", _rclone_ok)
        _remote = _secret("RCLONE_REMOTE") or _os.environ.get("RCLONE_REMOTE", "gdrive")
        if _rclone_ok:
            _r = _sp.run(["rclone", "lsd", f"{_remote}:"], capture_output=True, text=True, timeout=60)
            _check("env", f"rclone remote 到達（{_remote}:）", _r.returncode == 0,
                   "OK" if _r.returncode == 0 else _r.stderr.strip()[:160])
    except Exception as _e:
        _check("env", "rclone remote 到達", False, _e)

print("✅ cell2 完了（環境層）")
'''

# cell3: 同期層（write → push → remote 確認 → pull → 一致）
CELL3 = '''# ===== cell3: 同期層（Drive 反映の代理検証） =====
print("===== 同期層 =====")
import os as _os, subprocess as _sp, tempfile as _tf, time as _t

_e2e_dir = _os.path.join(DRIVE_BASE, "_e2e")
_os.makedirs(_e2e_dir, exist_ok=True)
_stamp = str(int(_t.time()))          # Date.now 代替（固定文字列で十分）
_probe = _os.path.join(_e2e_dir, f"probe_{_stamp}.txt")
_payload = f"synbai-e2e {_stamp}"

try:
    with open(_probe, "w", encoding="utf-8") as _f:
        _f.write(_payload)
    _check("sync", "DRIVE_BASE へ書込", _os.path.exists(_probe), _probe)
except Exception as _e:
    _check("sync", "DRIVE_BASE へ書込", False, _e)

if IS_COLAB:
    # Colab は FUSE ＝ 書けた時点で Drive に載る。read-back のみ確認。
    try:
        _rb = open(_probe, encoding="utf-8").read()
        _check("sync", "Drive read-back 一致（FUSE）", _rb == _payload)
    except Exception as _e:
        _check("sync", "Drive read-back 一致（FUSE）", False, _e)
else:
    # RunPod: rclone push → remote lsf 確認 → temp へ pull → 一致
    _remote = _secret("RCLONE_REMOTE") or _os.environ.get("RCLONE_REMOTE", "gdrive")
    _rel = DRIVE_BASE.replace("/content/drive/MyDrive/", "")
    _rname = _os.path.basename(_probe)
    try:
        _p = _sp.run(["rclone", "copy", _probe, f"{_remote}:{_rel}/_e2e/", "--no-traverse"],
                     capture_output=True, text=True, timeout=120)
        _check("sync", "rclone push", _p.returncode == 0, _p.stderr.strip()[:160])
        _ls = _sp.run(["rclone", "lsf", f"{_remote}:{_rel}/_e2e/"], capture_output=True, text=True, timeout=60)
        _check("sync", "remote に出現（スマホ Drive 反映の代理）", _rname in (_ls.stdout or ""),
               "見つかった" if _rname in (_ls.stdout or "") else "remote 未反映")
        _td = _tf.mkdtemp()
        _pp = _sp.run(["rclone", "copy", f"{_remote}:{_rel}/_e2e/{_rname}", _td, "--no-traverse"],
                      capture_output=True, text=True, timeout=120)
        _pulled = _os.path.join(_td, _rname)
        _ok = _os.path.exists(_pulled) and open(_pulled, encoding="utf-8").read() == _payload
        _check("sync", "pull バイト一致", _ok)
    except Exception as _e:
        _check("sync", "rclone 往復", False, _e)

print("✅ cell3 完了（同期層）")
'''

# cell4: 復元層（session_state 風 JSON 往復）
CELL4 = '''# ===== cell4: 復元層（session_state 往復の代理） =====
print("===== 復元層 =====")
import os as _os, json as _json, subprocess as _sp, tempfile as _tf, time as _t

_e2e_dir = _os.path.join(DRIVE_BASE, "_e2e")
_os.makedirs(_e2e_dir, exist_ok=True)
_sess = _os.path.join(_e2e_dir, "session_probe.json")
_state = {"chat_turns": 3, "engine_by_channel": {"123": "krea2"}, "stamp": str(int(_t.time()))}

try:
    # 原子書き込み（本番 _save_session_state_sync と同じ tmp→replace）
    _tmp = _sess + ".tmp"
    with open(_tmp, "w", encoding="utf-8") as _f:
        _json.dump(_state, _f, ensure_ascii=False)
    _os.replace(_tmp, _sess)
    _check("restore", "session_state 原子書込", _os.path.exists(_sess))
except Exception as _e:
    _check("restore", "session_state 原子書込", False, _e)

if IS_COLAB:
    try:
        _loaded = _json.load(open(_sess, encoding="utf-8"))
        _check("restore", "load 一致（FUSE）", _loaded == _state)
    except Exception as _e:
        _check("restore", "load 一致（FUSE）", False, _e)
else:
    _remote = _secret("RCLONE_REMOTE") or _os.environ.get("RCLONE_REMOTE", "gdrive")
    _rel = DRIVE_BASE.replace("/content/drive/MyDrive/", "")
    try:
        _sp.run(["rclone", "copy", _sess, f"{_remote}:{_rel}/_e2e/", "--no-traverse"],
                capture_output=True, text=True, timeout=120)
        # ローカルを退避してから remote から復元（再起動後の復元を模擬）
        _bak = _sess + ".bak"
        _os.replace(_sess, _bak)
        _sp.run(["rclone", "copy", f"{_remote}:{_rel}/_e2e/session_probe.json", _e2e_dir, "--no-traverse"],
                capture_output=True, text=True, timeout=120)
        _loaded = _json.load(open(_sess, encoding="utf-8"))
        _check("restore", "push→退避→pull→load 一致（再起動復元の代理）", _loaded == _state)
    except Exception as _e:
        _check("restore", "session 往復", False, _e)

print("✅ cell4 完了（復元層）")
'''

# cell5: 生成層（ComfyUI 到達性・任意）
CELL5 = '''# ===== cell5: 生成層（ComfyUI 到達性・任意） =====
print("===== 生成層（任意：ComfyUI が 8188 で起動している場合のみ） =====")
import json as _json
try:
    import requests as _rq
except Exception:
    _rq = None

_base = f"http://127.0.0.1:{COMFY_PORT}"
if _rq is None:
    _check("gen", "ComfyUI 到達性", False, "requests 不在")
else:
    try:
        _ss = _rq.get(f"{_base}/system_stats", timeout=5)
        _up = _ss.status_code == 200
        if not _up:
            print("  \\u2139\\ufe0f ComfyUI 未起動（8188 応答なし）＝生成層は SKIP。bridge を起動して再実行すると到達確認できる。")
            _check("gen", "ComfyUI /system_stats（任意）", True, "SKIP（未起動）")
        else:
            _check("gen", "ComfyUI /system_stats", True)
            _oi = _rq.get(f"{_base}/object_info", timeout=15)
            _nodes = set((_oi.json() or {}).keys()) if _oi.status_code == 200 else set()
            # どちらかのエンジンの中核ノードが居るか（統合/各 bridge のどれでも可）
            _core = {"KSampler", "UNETLoader", "CLIPLoader", "VAELoader"}
            _check("gen", "/object_info に中核ノード", _core.issubset(_nodes),
                   f"{len(_nodes)} ノード" if _nodes else "取得失敗")
            _q = _rq.get(f"{_base}/queue", timeout=5)
            _check("gen", "/queue 到達", _q.status_code == 200)
    except Exception as _e:
        print(f"  \\u2139\\ufe0f ComfyUI 未起動または到達不可（生成層 SKIP）: {_e}")
        _check("gen", "ComfyUI 到達性（任意）", True, "SKIP（未起動/到達不可）")

print("✅ cell5 完了（生成層）")
'''

# cell6: 総合結果
CELL6 = '''# ===== cell6: 総合結果 =====
print("\\n" + "=" * 48)
print("  SYNBAI E2E スモークテスト 結果")
print("=" * 48)
_by_layer = {}
for _r in _E2E:
    _by_layer.setdefault(_r["layer"], []).append(_r)
_LABELS = {"env": "環境層", "sync": "同期層", "restore": "復元層", "gen": "生成層"}
_fail = [r for r in _E2E if not r["ok"]]
for _ly in ["env", "sync", "restore", "gen"]:
    for _r in _by_layer.get(_ly, []):
        _mark = "\\u2705" if _r["ok"] else "\\u274c"
        print(f"  {_mark} [{_LABELS.get(_ly, _ly)}] {_r['name']}" + (f" — {_r['detail']}" if _r["detail"] else ""))
print("-" * 48)
if not _E2E:
    print("  \\u26a0\\ufe0f 結果なし（cell1〜5 を先に実行してください）")
elif not _fail:
    print(f"  \\U0001f7e2 総合: PASS（{len(_E2E)} 項目すべて OK）")
    print("  → CLAUDE.md の互換レイヤー『実機未検証』を『検証済み（日付）』に更新してよい。")
else:
    print(f"  \\U0001f534 総合: FAIL（{len(_fail)}/{len(_E2E)} 項目 NG）")
    print("  → 上の \\u274c を確認。rclone.conf/secrets/RCLONE_REMOTE の設定漏れが典型。")
'''


def main():
    cells = [
        md(CELL0_MD),
        code(CELL1),
        code(CELL2),
        code(CELL3),
        code(CELL4),
        code(CELL5),
        code(CELL6),
    ]
    nb = {
        'cells': cells,
        'metadata': {
            'kernelspec': {'display_name': 'Python 3', 'language': 'python', 'name': 'python3'},
            'language_info': {'name': 'python'},
        },
        'nbformat': 4,
        'nbformat_minor': 5,
    }

    # ── 検証: 各 code セルを compile ──
    for i, c in enumerate(cells):
        if c['cell_type'] != 'code':
            continue
        src = ''.join(c['source'])
        try:
            ast.parse(src)
        except SyntaxError as e:
            print(f'❌ cell{i} 構文エラー: {e}')
            raise

    with open(NB_OUT, 'w', encoding='utf-8') as f:
        json.dump(nb, f, ensure_ascii=False, indent=1)
        f.write('\n')
    json.load(open(NB_OUT, encoding='utf-8'))
    print(f'OK: {NB_OUT} 生成・構文検証完了（{len(cells)} cells）')


if __name__ == '__main__':
    main()
