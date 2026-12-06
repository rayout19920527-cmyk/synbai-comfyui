# -*- coding: utf-8 -*-
"""h3_server — MiniMax H3 動画生成の HTTP/WebSocket サーバー（Android アプリの裏側）。

PC（Windows / RTX 5090）と RunPod Pod（Linux）で同一コード。ComfyUI（8288）と
Discord 非依存の生成コア h3_core.py を包み、ジョブキュー・永続化・ファイル配信・認証を担う。
"""
__version__ = "0.1.0"
