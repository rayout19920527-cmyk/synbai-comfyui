# -*- coding: utf-8 -*-
"""単体テストを一括実行する（2026-08-17 / 2026-09-18 に移植先へ向け直し）。

使い方: プロジェクトルートで  python -X utf8 _tests/run_all.py

もとは生成物 ipynb（Discord bot）からロジックを実抽出して検証していた。
Krea2 が h3_server/krea2_*.py へ逐語で移植されたので、ソースの取得先は `_tests/_h3src.py` に
一本化してある（ipynb / local/ / C:/synbai/bridge_body.py には依存しない）。
h3_server を触ったら必ず回すこと。
"""
import subprocess
import sys
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SUITES = [
    ('t_gate',    '会話ゲート（F1/F2/F3・生成意図の取りこぼしと誤爆）'),
    ('t_guard2',  '暴走ガード（G1/F4/F5・正常系を殺さないこと）'),
    ('t_honesty', 'ツールの正直化（set_checkpoint / ask_clarification / 0 枚生成・嘘の成功）'),
    ('t_silent',  '無言スキップの可視化（E2/E4/F6/F11）'),
    ('t_phase6',  '残存していた無音失敗の可視化（G2-1〜G2-5）'),
    ('t_runpod_mode', '会話制御レイヤーのフラグ（ENABLE_TOOL_GATING / ENABLE_RUNAWAY_GUARD の既定 False）'),
    ('t_camera',  'カメラアングル/フレーミングの機械注入と後方互換 byte 一致（Phase A）'),
    ('t_fidelity', '忠実翻訳・参照画像 auto-clear・生成発火・写真品質可視化（修正0/1/2/3）'),
    ('t_savepath', '保存パイプライン堅牢化（原子的保存+サイズ検証・台帳は確定後・無言 fail の解消）'),
    ('t_pod_mode', 'Pod 時代のプロンプト整形に戻すモード（機械注入の停止と可逆性）'),
    ('t_act_camera', '行為シーンのカメラ注入（顔アップ化の防止）と解剖・多体分離の補強'),
    ('t_convo_ask', '質問・説明ターンの誤爆（なんでも/説明的/理由 の部分一致）と正当な no-gen の両立'),
    ('t_long_intent', '長文・複雑な入力の生成意図（長い英語プロンプト/日本語の情景指示を拾う）'),
    ('t_genpath', 'Krea2 生成ディスパッチを実行して検証（スロット会計・中断・失敗記録）'),
    ('t_budget',  'system 予算（長さ×履歴件数で壊れるのを、伸ばした時点で赤くする）'),
    ('t_h3_core',  'h3_server/h3_core.py（Discord 非依存コアの抽出不変条件・元コードとの差分・dotted/<d>/cancel）'),
    ('t_krea2_core', 'h3_server/krea2_core.py（Krea2 生成コアの抽出不変条件・bridge_body.py との差分）'),
    ('t_krea2_chat', 'Krea2 会話エンジン（channel→sink の改名以外は元と同じ・偽 LLM で 1 ターン）'),
    ('t_krea2_wf_golden', 'Krea2 の出来上がりを凍結（WF dict と最終プロンプト。bridge 削除後の唯一の砦）'),
    ('t_h3_server', 'h3_server API（偽 ComfyUI でジョブ寿命・Range・中断・永続・preview・LoRA・WS）'),
    ('t_studio_gpu', 'STUDIO S4（偽ワーカー+実 ffmpeg で キャラ→声→動画→連結 の状態機械）'),
]

fails = []
for mod, desc in SUITES:
    print('=' * 78)
    print(f'{mod}  — {desc}')
    print('=' * 78)
    r = subprocess.run([sys.executable, '-X', 'utf8', os.path.join(HERE, mod + '.py')],
                       cwd=ROOT)
    if r.returncode != 0:
        fails.append(mod)

print('=' * 78)
if fails:
    print(f'FAIL: {", ".join(fails)}')
    sys.exit(1)
print(f'ALL SUITES PASS ({len(SUITES)} 本)')
