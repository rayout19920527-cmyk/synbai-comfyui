# -*- coding: utf-8 -*-
"""認証: 単一の共有トークン（H3_APP_TOKEN）を Bearer で照合する。

利用者は本人だけなので、ユーザー管理は持たない。トークンは secrets.env に置き、
`python -m h3_server --init-token` が生成する。比較は hmac.compare_digest。
"""
import hmac
import os
import secrets

TOKEN_KEY = "H3_APP_TOKEN"


def load_token() -> str:
    # h3_core が secrets.env を環境変数へ読み込んだ後に呼ぶ前提
    return (os.environ.get(TOKEN_KEY) or "").strip()


def init_token(secrets_path: str, force: bool = False) -> str:
    """secrets.env に H3_APP_TOKEN を書く。既にあれば（force でなければ）そのまま返す。

    書き方は「空の行をその場で埋める・重複キー行を畳む・無ければ末尾に足す」。
    _secret() は先に出た行が勝つ（setdefault）ので、末尾追記だけだと空行に負ける（CLAUDE.md の教訓）。
    """
    lines = []
    if os.path.exists(secrets_path):
        with open(secrets_path, encoding="utf-8") as f:
            lines = f.read().splitlines()
    current = ""
    for ln in lines:
        if ln.startswith(TOKEN_KEY + "="):
            current = ln.split("=", 1)[1].strip().strip('"').strip("'")
            if current:
                break
    if current and not force:
        os.environ[TOKEN_KEY] = current
        return current
    token = secrets.token_urlsafe(32)
    out, done = [], False
    for ln in lines:
        if ln.startswith(TOKEN_KEY + "="):
            if not done:
                out.append(f"{TOKEN_KEY}={token}")
                done = True
            continue   # 重複行は畳む
        out.append(ln)
    if not done:
        out.append(f"{TOKEN_KEY}={token}")
    tmp = secrets_path + f".{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out) + "\n")
    os.replace(tmp, secrets_path)
    os.environ[TOKEN_KEY] = token
    return token


def check_bearer(header_value: str, token: str) -> bool:
    if not token:
        return False
    if not header_value or not header_value.lower().startswith("bearer "):
        return False
    given = header_value[7:].strip()
    return hmac.compare_digest(given.encode("utf-8"), token.encode("utf-8"))


def check_query_token(given: str, token: str) -> bool:
    if not token or not given:
        return False
    return hmac.compare_digest(given.encode("utf-8"), token.encode("utf-8"))


def fingerprint(token: str) -> str:
    """ログ用。トークン本体は絶対に出さない。"""
    import hashlib
    return hashlib.sha256(token.encode("utf-8")).hexdigest()[:10] if token else "(none)"
