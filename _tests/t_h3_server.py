# -*- coding: utf-8 -*-
"""h3_server（aiohttp API + ジョブキュー）の回帰テスト。GPU 無し・ComfyUI は偽物。

  S*  … 認証 / health / 素材 / ジョブ寿命（queued→running→done）/ Range 配信 / 中断 / 再起動永続 /
        preview の byte 一致 / LoRA 経路検証 / openapi / WebSocket

一時ルートに local_paths_h3.json と secrets.env を作り、SYNBAI_H3_ROOT をそこへ向けて h3_core を import する
（実機の C:/synbai_h3 には触れない）。偽 ComfyUI は /upload/image /prompt /history /interrupt /system_stats
/object_info を最小限に実装する。

使い方: プロジェクトルートで  python -X utf8 _tests/t_h3_server.py
"""
import asyncio
import io
import json
import os
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

FAILS = []


def ck(name, cond, extra=''):
    print(('  OK   ' if cond else '  FAIL ') + name
          + (('   ' + str(extra)[:400]) if (extra and not cond) else ''))
    if not cond:
        FAILS.append(name)


# ---- 一時ルート ----------------------------------------------------------------------
TMP = tempfile.mkdtemp(prefix='h3srv_')
BASE = os.path.join(TMP, 'comfy_base')
for d in ('models/loras', 'models/text_encoders', 'models/diffusion_models', 'models/vae'):
    os.makedirs(os.path.join(BASE, d), exist_ok=True)
FFDIR = 'C:/synbai_h3/bin' if os.path.isdir('C:/synbai_h3/bin') else ''
with open(os.path.join(TMP, 'local_paths_h3.json'), 'w', encoding='utf-8') as f:
    json.dump({'comfy_install': TMP + '/ComfyUI', 'comfy_main': TMP + '/ComfyUI/main.py',
               'comfy_python': sys.executable, 'comfy_base': BASE, 'data_dir': TMP + '/data',
               'log_path': TMP + '/logs/comfyui_h3.log', 'tmp_dir': TMP + '/tmp',
               'ffmpeg_dir': FFDIR, 'te_mode': 'heretic', 'sampler': 'euler', 'scheduler': 'beta'}, f)
with open(os.path.join(TMP, 'secrets.env'), 'w', encoding='utf-8') as f:
    f.write('H3_APP_TOKEN=testtoken123\n')
# Krea2(8188) の ComfyUI 設定も一時ルートに作る。
# 無いと krea2_core が C:/synbai/local_paths.json に落ちて実機の ComfyUI-Shared を走査する
# ＝テストがこのマシンの models に依存してしまう。
with open(os.path.join(TMP, 'local_paths_krea2.json'), 'w', encoding='utf-8') as f:
    json.dump({'comfy_install': TMP + '/ComfyUI', 'comfy_main': TMP + '/ComfyUI/main.py',
               'comfy_python': sys.executable, 'comfy_base': BASE}, f)
os.environ['SYNBAI_KREA2_PATHS'] = os.path.join(TMP, 'local_paths_krea2.json')
os.environ['SYNBAI_H3_ROOT'] = TMP.replace('\\', '/')
os.environ['SECRETS_ENV_FILE'] = os.path.join(TMP, 'secrets.env')
for k in ('ANTHROPIC_API_KEY', 'XAI_API_KEY', 'H3_APP_TOKEN'):
    os.environ.pop(k, None)

from h3_server import h3_core as core   # noqa: E402
from h3_server import auth               # noqa: E402
from h3_server.api import build_app      # noqa: E402
from h3_server.assets import AssetStore  # noqa: E402
from h3_server.jobs import GpuWorker, JobStore  # noqa: E402

from aiohttp import web                  # noqa: E402
from aiohttp.test_utils import TestClient, TestServer  # noqa: E402

TOKEN = auth.load_token()
H = {'Authorization': 'Bearer ' + TOKEN}
OUT = os.path.join(TMP, 'outputs')
core.OUTPUT_BASE = OUT
core._H3_MODELS_MISSING = []
core.H3_LOUDNORM = False
core.H3_MOSAIC = False
core.H3_VFI = False
core.H3_GRAIN = False
core.H3_TURBO = False


# ---- 偽 ComfyUI ---------------------------------------------------------------------
class FakeComfy:
    def __init__(self):
        self.mode = 'complete'      # complete | hang
        self.complete_after = 3
        self.prompts = {}           # pid -> {'wf':..., 'polls':0}
        self.interrupted = 0
        self.seq = 0

    def app(self):
        app = web.Application()

        async def stats(_):
            return web.json_response({'devices': [{'name': 'FakeGPU', 'vram_total': 32 * 1024 ** 3, 'vram_free': 30 * 1024 ** 3}]})

        async def object_info(_):
            return web.json_response({})

        async def upload(request):
            reader = await request.multipart()
            name = 'x.bin'
            async for part in reader:
                if part.name == 'image':
                    name = part.filename
                    await part.read()
            return web.json_response({'name': name})

        async def prompt(request):
            body = await request.json()
            self.seq += 1
            pid = f'fake{self.seq:04d}'
            self.prompts[pid] = {'wf': body.get('prompt'), 'polls': 0}
            return web.json_response({'prompt_id': pid})

        async def history(request):
            pid = request.match_info['pid']
            e = self.prompts.get(pid)
            if not e:
                return web.json_response({})
            e['polls'] += 1
            if self.mode == 'hang' or e['polls'] < self.complete_after:
                return web.json_response({})
            sub = 'h3/fake'
            os.makedirs(os.path.join(OUT, sub), exist_ok=True)
            fn = f'{pid}.mp4'
            with open(os.path.join(OUT, sub, fn), 'wb') as f:
                f.write(bytes(range(256)) * 16)   # 4096 bytes
            return web.json_response({pid: {'status': {'completed': True, 'status_str': 'success'},
                                            'outputs': {'92': {'videos': [{'filename': fn, 'subfolder': sub, 'type': 'output'}]}}}})

        async def interrupt(_):
            self.interrupted += 1
            return web.json_response({})

        app.add_routes([web.get('/system_stats', stats), web.get('/object_info', object_info),
                        web.post('/upload/image', upload), web.post('/prompt', prompt),
                        web.get('/history/{pid}', history), web.post('/interrupt', interrupt)])
        return app


def make_png():
    from PIL import Image
    im = Image.new('RGB', (64, 96), (200, 100, 50))
    b = io.BytesIO(); im.save(b, 'PNG'); return b.getvalue()


async def wait_state(client, jid, states, timeout=30):
    t0 = time.time()
    last = None
    while time.time() - t0 < timeout:
        r = await client.get(f'/v1/jobs/{jid}', headers=H)
        last = await r.json()
        if last['state'] in states:
            return last
        await asyncio.sleep(0.2)
    return last


async def main():
    fake = FakeComfy()
    fsrv = TestServer(fake.app())
    await fsrv.start_server()
    core.COMFY_URL = f'http://127.0.0.1:{fsrv.port}'
    core.COMFY_PORT = fsrv.port

    loop = asyncio.get_running_loop()
    jobs_dir = os.path.join(TMP, 'data', 'jobs')
    store = JobStore(jobs_dir, loop=loop)
    assets = AssetStore(os.path.join(TMP, 'data', 'assets'),
                        ffmpeg=(FFDIR + '/ffmpeg.exe') if FFDIR else 'ffmpeg',
                        ffprobe=(FFDIR + '/ffprobe.exe') if FFDIR else 'ffprobe')
    worker = GpuWorker(store, core, assets, backend='pc')
    worker.start()

    # STUDIO: 偽 Grok（固定 JSON）を差し込んで LLM 無しで契約を検証する
    from h3_server import studio as studio_mod
    from h3_server.studio import ProjectStore
    _plan_json = {'title': 'オフィスの夜', 'logline': '上司と部下', 'character': {
        'name': 'あや', 'age': 24, 'look_ja': '黒髪ロング', 'look_en': 'a Japanese woman, black long hair, office blouse',
        'voice_en': 'an adult Japanese woman, soft clear voice, on-screen'},
        'scenes': [
            {'n': 1, 'title': '残業', 'kind': 'talk', 'location_en': 'office at night', 'time_of_day': 'night',
             'act': None, 'intensity': None, 'duration_sec': 40, 'summary_ja': '二人きりの残業'},
            {'n': 2, 'title': '接近', 'kind': 'action', 'location_en': 'office desk', 'time_of_day': 'night',
             'act': 'sex', 'intensity': 'normal', 'duration_sec': 45, 'summary_ja': '机の上で'}]}
    _script_json = {'clips': [
        {'prompt_en': 'A woman leans on a desk and speaks to the camera.', 'dialogue_ja': 'まだ帰らないの', 'sound_en': 'quiet office hum'},
        {'prompt_en': 'She steps closer, still clothed.', 'dialogue_ja': 'これはとても長い台詞なので切られるはず', 'sound_en': 'footsteps'}]}

    def _fake_grok(system, user, tries=3):
        return _plan_json if 'planner' in system else _script_json
    studio_mod._grok_json = _fake_grok
    projects = ProjectStore(os.path.join(TMP, 'data', 'projects'))

    app = build_app(core, store, worker, assets, TOKEN, 'pc', None, projects=projects)
    client = TestClient(TestServer(app))
    await client.start_server()

    print('=' * 70); print('[S] 認証 / health'); print('=' * 70)
    r = await client.get('/v1/jobs')
    ck('S1 トークン無しは 401', r.status == 401)
    r = await client.get('/v1/jobs', headers={'Authorization': 'Bearer wrong'})
    ck('S2 誤トークンは 401', r.status == 401)
    r = await client.get('/v1/health')
    j = await r.json()
    ck('S3 /health は無認証で 200', r.status == 200 and j.get('ok') is True, j)
    ck('S4 /health が偽 ComfyUI の GPU を見ている', (j.get('gpu') or {}).get('name') == 'FakeGPU', j.get('gpu'))
    r = await client.get('/v1/capabilities', headers=H)
    j = await r.json()
    ck('S5 capabilities に解像度と act', '768x1344' in j['resolutions'] and any(a['key'] == 'sex' for a in j['acts']))

    print('=' * 70); print('[S] 素材'); print('=' * 70)
    png = make_png()
    from aiohttp import FormData
    fd = FormData(); fd.add_field('file', png, filename='start.png', content_type='image/png')
    r = await client.post('/v1/assets', data=fd, headers=H)
    a = await r.json()
    ck('S6 画像アップロード 201', r.status == 201 and len(a.get('id', '')) == 64, a)
    ck('S7 画像の幅高が取れる', a.get('width') == 64 and a.get('height') == 96, a)
    aid = a['id']
    r = await client.get(f'/v1/assets/{aid}/thumb.jpg', headers=H)
    ck('S8 サムネイル 200', r.status == 200 and r.headers.get('Content-Type', '').startswith('image/'))
    fd = FormData(); fd.add_field('file', b'zzz', filename='bad.exe')
    r = await client.post('/v1/assets', data=fd, headers=H)
    ck('S9 未対応拡張子は 400', r.status == 400)

    print('=' * 70); print('[S] ジョブ投入の検証'); print('=' * 70)
    r = await client.post('/v1/jobs', json={'kind': 'i2v', 'params': {'prompt': 'x'}}, headers=H)
    ck('S10 i2v に image_asset が無いと 400', r.status == 400, await r.text())
    r = await client.post('/v1/jobs', json={'kind': 'finish', 'params': {}}, headers=H)
    ck('S11 未実装 kind は 501', r.status == 501)
    r = await client.post('/v1/jobs', json={'kind': 'i2v', 'params': {'prompt': 'x', 'image_asset': 'f' * 64}}, headers=H)
    ck('S12 存在しない素材は 400', r.status == 400)
    r = await client.post('/v1/jobs', json={'kind': 'i2v', 'params': {'prompt': 'x', 'image_asset': aid, 'res': '1x1'}}, headers=H)
    ck('S13 res が一覧外なら 400', r.status == 400)

    print('=' * 70); print('[S] ジョブ寿命 + WS + Range'); print('=' * 70)
    ws = await client.ws_connect(f'/v1/ws?token={TOKEN}')
    hello = await ws.receive_json()
    ck('S14 WS hello', hello.get('type') == 'hello')
    r = await client.post('/v1/jobs', json={'kind': 'i2v', 'label': 'テスト',
                                            'params': {'prompt': 'a woman smiles', 'image_asset': aid,
                                                       'seconds': 5, 'res': '768x1344', 'seed': 7}}, headers=H)
    j = await r.json()
    ck('S15 i2v 投入 201 / queued', r.status == 201 and j['state'] == 'queued', j)
    jid = j['id']
    done = await wait_state(client, jid, ('done', 'failed', 'cancelled'), timeout=40)
    ck('S16 done になる', done and done['state'] == 'done', done and done.get('error'))
    res = (done or {}).get('result') or {}
    ck('S17 result に video_url / seed=7', res.get('video_url') == f'/v1/jobs/{jid}/video' and res.get('seed') == 7, res)
    ck('S18 result にサーバー内パスを出さない', 'video' not in res and 'raw_video' not in res, list(res))
    # WS で done を受け取っているか
    got_done = False
    try:
        while True:
            ev = await asyncio.wait_for(ws.receive_json(), timeout=2)
            if ev.get('type') == 'job.update' and ev['job']['id'] == jid and ev['job']['state'] == 'done':
                got_done = True
                break
    except asyncio.TimeoutError:
        pass
    ck('S19 WS が job.update(done) を配信', got_done)
    # 投入された WF を偽 ComfyUI 側で確認
    wf = list(fake.prompts.values())[-1]['wf']
    ck('S20 WF の SaveVideo prefix にセッションが入る', 'h3/' in wf['92']['inputs']['filename_prefix'], wf['92']['inputs'])
    r = await client.get(f'/v1/jobs/{jid}/video', headers=H)
    body = await r.read()
    ck('S21 動画 200 / 4096 bytes', r.status == 200 and len(body) == 4096, (r.status, len(body)))
    r = await client.get(f'/v1/jobs/{jid}/video', headers={**H, 'Range': 'bytes=0-99'})
    body = await r.read()
    ck('S22 Range 206 / 100 bytes / Content-Range', r.status == 206 and len(body) == 100
       and r.headers.get('Content-Range', '').startswith('bytes 0-99/4096'), (r.status, r.headers.get('Content-Range')))
    r = await client.get(f'/v1/jobs/{jid}/video', headers={**H, 'Range': 'bytes=999999-'})
    ck('S23 範囲外 Range は 416', r.status == 416, r.status)
    r = await client.get('/v1/jobs?state=done', headers=H)
    ck('S24 一覧に done が出る', any(x['id'] == jid for x in await r.json()))

    print('=' * 70); print('[S] 中断'); print('=' * 70)
    fake.mode = 'hang'
    r = await client.post('/v1/jobs', json={'kind': 't2v', 'params': {'prompt': 'hang test'}}, headers=H)
    j2 = await r.json(); jid2 = j2['id']
    running = await wait_state(client, jid2, ('running',), timeout=20)
    ck('S25 running になる', running and running['state'] == 'running', running)
    r = await client.delete(f'/v1/jobs/{jid2}', headers=H)
    ck('S26 実行中の削除は 409', r.status == 409)
    r = await client.post(f'/v1/jobs/{jid2}/cancel', headers=H)
    cj = await r.json()
    ck('S27 cancel が cancelling を返す', cj.get('state') == 'cancelling', cj)
    canc = await wait_state(client, jid2, ('cancelled', 'failed', 'done'), timeout=20)
    ck('S28 cancelled になる', canc and canc['state'] == 'cancelled', canc)
    ck('S29 偽 ComfyUI が /interrupt を受けた', fake.interrupted >= 1, fake.interrupted)
    fake.mode = 'complete'
    # queued のまま中断
    fake.mode = 'hang'
    r = await client.post('/v1/jobs', json={'kind': 't2v', 'params': {'prompt': 'q1'}}, headers=H)
    q1 = (await r.json())['id']
    r = await client.post('/v1/jobs', json={'kind': 't2v', 'params': {'prompt': 'q2'}}, headers=H)
    q2 = (await r.json())['id']
    r = await client.post(f'/v1/jobs/{q2}/cancel', headers=H)
    ck('S30 queued の中断は即 cancelled', (await r.json()).get('state') == 'cancelled')
    await client.post(f'/v1/jobs/{q1}/cancel', headers=H)
    await wait_state(client, q1, ('cancelled',), timeout=20)
    fake.mode = 'complete'

    print('=' * 70); print('[S] 再起動の永続'); print('=' * 70)
    # running のまま落ちた体で、別 store を同じディレクトリから起こす
    store.update(jid2, state='running')
    store2 = JobStore(jobs_dir)
    req = store2.recover_on_boot()
    j2b = store2.get(jid2)
    ck('S31 running は failed(再起動) に', j2b.state == 'failed' and '再起動' in (j2b.error or ''), j2b.error)
    ck('S32 done のジョブは結果ごと残る', store2.get(jid).state == 'done' and store2.get(jid).result.seed == 7)
    ck('S33 queued は再投入リストに', isinstance(req, list))

    print('=' * 70); print('[S] preview / LoRA / openapi'); print('=' * 70)
    r = await client.post('/v1/preview', json={'prompt': 'a woman smiles', 'lane': 'fl2va'}, headers=H)
    pv = await r.json()
    expect = core._h3_preview_prompt('a woman smiles', None, None, 'fixed', [], 'fl2va')
    ck('S34 preview が _h3_preview_prompt と byte 一致', pv.get('prompt_submitted') == expect, pv)
    r = await client.post('/v1/preview', json={'prompt': '彼女がゆっくり微笑んでこちらを見つめる', 'lane': 'r2v', 'n_refs': 2,
                                               'dialogue': {'text_ja': 'やあ', 'voice': 'a soft voice'}}, headers=H)
    pv = await r.json()
    ck('S35 preview に台詞が公式書式で入る', '(S1) says: <d>[Japanese] やあ</d>' in pv.get('prompt_in', ''), pv)
    ck('S36 翻訳キー無しの警告', any('原文' in w for w in pv.get('warnings', [])), pv.get('warnings'))
    # LoRA
    for fn in ('x_ref2v.safetensors', 'y_fl2v.safetensors'):
        open(os.path.join(BASE, 'models', 'loras', fn), 'wb').write(b'0')
    r = await client.put('/v1/lora/fl2va', json={'stack': [{'file': 'x_ref2v.safetensors', 'strength': 1.0}]}, headers=H)
    ck('S37 経路不一致の LoRA は 400', r.status == 400, await r.text())
    r = await client.put('/v1/lora/fl2va', json={'stack': [{'file': 'y_fl2v.safetensors', 'strength': 5.0}]}, headers=H)
    ck('S38a strength 2.0 超は 400（契約: 黙ってクランプしない）', r.status == 400)
    r = await client.put('/v1/lora/fl2va', json={'stack': [{'file': 'y_fl2v.safetensors', 'strength': 1.5}]}, headers=H)
    lj = await r.json()
    ck('S38 経路一致は 200 / strength 1.5', r.status == 200 and lj['stack'][0]['strength'] == 1.5, lj)
    r = await client.get('/v1/lora?lane=r2v', headers=H)
    lj = await r.json()
    cands = [c['file'] for c in lj['candidates']]
    ck('S39 r2v の候補に fl2v 用が出ない', 'x_ref2v.safetensors' in cands and 'y_fl2v.safetensors' not in cands, cands)
    r = await client.delete('/v1/lora/all', headers=H)
    lj = await r.json()
    ck('S40 全外し', lj['fl2va'] == [] and lj['r2v'] == [])
    r = await client.get('/v1/openapi.json', headers=H)
    oj = await r.json()
    ck('S41 openapi に Job / JobCreate', 'Job' in oj['components']['schemas'] and 'JobCreate' in oj['components']['schemas'])
    r = await client.get('/v1/outputs', headers=H)
    ck('S42 outputs 一覧に生成物', any(x['path'].endswith('.mp4') for x in await r.json()))
    r = await client.delete(f'/v1/jobs/{jid}', headers=H)
    ck('S43 done の削除 OK', r.status == 200 and store.get(jid) is None)
    # APK 配布（秘密パス）
    os.makedirs(os.path.join(core.LOCAL_DATA_DIR, 'apk'), exist_ok=True)
    open(os.path.join(core.LOCAL_DATA_DIR, 'apk', 'SynbaiH3.apk'), 'wb').write(b'PK\x03\x04apk')
    fp = auth.fingerprint(TOKEN)
    r = await client.get(f'/dl/{fp}/SynbaiH3.apk')
    ck('S44 /dl 正しい指紋で無認証 200', r.status == 200 and (await r.read()) == b'PK\x03\x04apk', r.status)
    r = await client.get('/dl/0000000000/SynbaiH3.apk')
    ck('S45 /dl 指紋違いは 404', r.status == 404)
    r = await client.get(f'/dl/{fp}/../secrets.env')
    ck('S46 /dl は .apk 以外・パス脱出を拒否', r.status in (404, 400))
    # ペアリング（一回きり）
    r = await client.get(f'/dl/{fp}/pair.json')
    ck('S47 pair_once が無ければ 404', r.status == 404)
    open(os.path.join(core.LOCAL_DATA_DIR, 'pair_once'), 'w').write('1')
    r = await client.get(f'/dl/{fp}/pair.json')
    pj = await r.json()
    ck('S48 pair_once があれば 1 回だけトークンを返す', r.status == 200 and pj.get('token') == TOKEN)
    r = await client.get(f'/dl/{fp}/pair.json')
    ck('S49 2 回目は 404（一回きり）', r.status == 404 and not os.path.exists(os.path.join(core.LOCAL_DATA_DIR, 'pair_once')))

    print('=' * 70); print('[T] STUDIO（企画→台本の段階確認）'); print('=' * 70)
    r = await client.post('/v1/studio', json={'concept': 'オフィスで上司と部下'}, headers=H)
    pj = await r.json()
    ck('T1 作品作成 201 / plan が draft・他は locked', r.status == 201
       and pj['stages']['plan']['status'] == 'draft' and pj['stages']['script']['status'] == 'locked', pj.get('stages'))
    pid = pj['pid']
    r = await client.post('/v1/studio', json={'concept': '女子高生と'}, headers=H)
    ck('T2 未成年語は 400', r.status == 400, await r.text())
    r = await client.post(f'/v1/studio/{pid}/script/propose', headers=H)
    ck('T3 未承認の段の propose は 400', r.status == 400)
    r = await client.post(f'/v1/studio/{pid}/plan/propose', headers=H)
    pj = await r.json()
    ck('T4 plan 提案でシーンが入る', r.status == 200 and len(pj['stages']['plan']['ai']['scenes']) == 2, pj['stages']['plan'].get('error'))
    ck('T5 title が反映', pj['title'] == 'オフィスの夜', pj['title'])
    r = await client.post(f'/v1/studio/{pid}/plan/edit', json={'value': {'title': '手直し版', 'scenes': _plan_json['scenes']}}, headers=H)
    ck('T6 編集が user に入る', (await r.json())['stages']['plan']['user']['title'] == '手直し版')
    r = await client.post(f'/v1/studio/{pid}/plan/approve', headers=H)
    pj = await r.json()
    ck('T7 承認で script が開く', pj['stages']['plan']['status'] == 'approved' and pj['stages']['script']['status'] == 'draft')
    r = await client.post(f'/v1/studio/{pid}/script/propose', headers=H)
    pj = await r.json()
    scenes = pj['stages']['script']['ai']['scenes']
    ck('T8 台本がシーンごとに出る', r.status == 200 and len(scenes) == 2 and 'clips' in scenes[0], scenes)
    ck('T9 台詞が 12 文字に丸められる', scenes[0]['clips'][1]['dialogue_ja'] == 'これはとても長い台詞なの'
       and len(scenes[0]['clips'][1]['dialogue_ja']) == 12, scenes[0]['clips'][1]['dialogue_ja'])
    r = await client.get('/v1/studio', headers=H)
    ck('T10 一覧に出る', any(x['pid'] == pid for x in await r.json()))
    # 承認済み plan を再承認→ script は下流としてリセットされない（plan→script の 1 段だけなので）
    r = await client.get(f'/v1/studio/{pid}', headers=H)
    ck('T11 取得できる', (await r.json())['pid'] == pid)
    r = await client.delete(f'/v1/studio/{pid}', headers=H)
    ck('T12 削除', (await r.json())['ok'] is True)
    # projects=None なら 501
    app2 = build_app(core, store, worker, assets, TOKEN, 'pc', None, projects=None)
    c2 = TestClient(TestServer(app2)); await c2.start_server()
    r = await c2.get('/v1/studio', headers=H)
    ck('T13 XAI 無しは 501', r.status == 501)
    await c2.close()

    print('=' * 70); print('[K] Krea2 画像レーン（kind=image のバッチ）'); print('=' * 70)
    from h3_server import krea2_core as K2
    _k2_calls = []

    def _fake_gen(prompt, **kw):
        """ComfyUI に出さず、OUTPUT_BASE 配下に本物の PNG を 1 枚置く。

        本物の generate_krea2 と同じ形の dict を返す（キーが変わったら jobs.krea2_notes が壊れる）。
        """
        _k2_calls.append((prompt, kw))
        n = len(_k2_calls)
        if getattr(_fake_gen, 'boom', 0) and n <= _fake_gen.boom:
            raise RuntimeError(f'わざと失敗 #{n}')
        d = os.path.join(OUT, 'krea2')
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, f'img_{n:04d}.png')
        with open(p, 'wb') as fh:
            fh.write(make_png())
        return {'files': [p], 'seed': 1000 + n, 'variant': 'krea2', 'scene_type': kw.get('scene_type'),
                'width': kw.get('width'), 'height': kw.get('height'),
                'fd_status': {'applied': False, 'reason': 'model_missing'},
                'lora_skipped': [{'file': 'krea2/x.safetensors', 'tune_key': 'krea2_realism_strength',
                                  'strength': 0.7, 'reason': 'file_not_found'}]}

    _real_gen = K2.generate_krea2
    K2.generate_krea2 = _fake_gen
    try:
        r = await client.get('/v1/capabilities', headers=H)
        j = await r.json()
        ck('K1 capabilities の kinds に image', 'image' in j['kinds'], j['kinds'])
        _ic = j.get('image') or {}
        ck('K2 capabilities が画像の既定サイズを返す',
           _ic.get('size_default', {}).get('height') == 1536, _ic.get('size_default'))
        ck('K3 capabilities が krea2 の tuning 既定を返す',
           _ic.get('tuning_default', {}).get('krea2_2pass') == 1
           and _ic['tuning_default'].get('krea2_idol') == 0, _ic.get('tuning_default', {}))
        ck('K4 capabilities が tuning の範囲を返す',
           _ic.get('tuning_range', {}).get('krea2_steps') == [4, 20], _ic.get('tuning_range', {}).get('krea2_steps'))

        # prompt_pool × count_per_prompt = 確定配分（2 シチュ × 2 枚 = 4 枚。count は無視される）
        _k2_calls.clear()
        r = await client.post('/v1/jobs', headers=H, json={
            'kind': 'image', 'label': 'k2',
            'params': {'prompt_pool': ['a woman in red', 'a woman in blue'],
                       'count_per_prompt': 2, 'count': 99, 'scene_type': 'solo'}})
        ck('K5 kind=image が受理される（以前は 501）', r.status in (200, 201), r.status)
        jid = (await r.json())['id']
        _w = await wait_state(client, jid, ('done', 'failed'), timeout=60)
        ck('K6 done', _w['state'] == 'done', _w.get('error'))
        r = await client.get(f'/v1/jobs/{jid}', headers=H)
        jb = await r.json()
        ck('K7 4 枚生成（プールの確定配分・count は無視）', len(_k2_calls) == 4, len(_k2_calls))
        ck('K8 プールの各要素が 2 枚ずつ',
           sorted(p for p, _ in _k2_calls) == ['a woman in blue'] * 2 + ['a woman in red'] * 2,
           sorted(p for p, _ in _k2_calls))
        ck('K9 public() にサーバー内パスが出ない', 'images' not in (jb['result'] or {}), jb['result'])
        ck('K10 image_urls が 4 本', len(jb['result']['image_urls']) == 4, jb['result'].get('image_urls'))
        ck('K11 無言スキップが notes に出る',
           any('顔補正なしで生成' in x for x in jb['result']['notes'])
           and any('LoRA 未適用' in x for x in jb['result']['notes']), jb['result']['notes'])
        ck('K12 同じ警告は畳まれている', len(jb['result']['notes']) == 2, jb['result']['notes'])

        r = await client.get(f'/v1/jobs/{jid}/images', headers=H)
        j2 = await r.json()
        ck('K13 /images が枚数を返す', j2['count'] == 4 and len(j2['items']) == 4, j2.get('count'))
        r = await client.get(f'/v1/jobs/{jid}/images/0', headers=H)
        ck('K14 画像が取れる', r.status == 200 and (await r.read())[:4] == b'\x89PNG', r.status)
        r = await client.get(f'/v1/jobs/{jid}/images/0/thumb.jpg', headers=H)
        ck('K15 サムネイルが取れる', r.status == 200 and (await r.read())[:2] == b'\xff\xd8', r.status)
        r = await client.get(f'/v1/jobs/{jid}/images/99', headers=H)
        ck('K16 範囲外は 404', r.status == 404, r.status)

        # 失敗が続いたら打ち切る（成功 0 枚なら 2 連続。同じエラーを 200 回投げない）
        _k2_calls.clear()
        _fake_gen.boom = 99
        r = await client.post('/v1/jobs', headers=H, json={
            'kind': 'image', 'params': {'prompt': 'x', 'count': 20}})
        jid2 = (await r.json())['id']
        _w2 = await wait_state(client, jid2, ('done', 'failed'), timeout=60)
        _fake_gen.boom = 0
        ck('K17 全部失敗なら job も failed', _w2['state'] == 'failed', _w2['state'])
        ck('K18 2 連続で打ち切る（20 回投げない）', len(_k2_calls) == 2, len(_k2_calls))
        _e = (await (await client.get(f'/v1/jobs/{jid2}', headers=H)).json()).get('error') or ''
        ck('K19 失敗理由が残る', 'わざと失敗' in _e, _e[:120])
    finally:
        K2.generate_krea2 = _real_gen

    print('=' * 70); print('[K2] Krea2 の会話 / 設定 / 検品'); print('=' * 70)
    from h3_server import krea2_chat as KC
    from h3_server import krea2_review as KR

    # チューニング
    r = await client.get('/v1/krea2/tuning', headers=H)
    j = await r.json()
    ck('K20 tuning の既定が返る', j['defaults'].get('krea2_2pass') == 1, j.get('defaults', {}))
    r = await client.put('/v1/krea2/tuning', headers=H, json={'set': {'krea2_steps': 999}})
    j = await r.json()
    ck('K21 範囲外はクランプして実値を返す', '20' in str(j['applied'].get('krea2_steps')), j)
    r = await client.put('/v1/krea2/tuning', headers=H, json={'set': {'no_such': 1}})
    j = await r.json()
    ck('K22 未知キーは黙って成功にしない', j['ok'] is False and j['errors'], j)
    await client.put('/v1/krea2/tuning', headers=H, json={'reset': True})

    # checkpoint（このテストの comfy_base には ckpt が無いので空一覧になる）
    r = await client.get('/v1/krea2/checkpoint', headers=H)
    ck('K23 checkpoint 一覧が返る', r.status == 200)
    r = await client.put('/v1/krea2/checkpoint', headers=H, json={'name': '../evil.safetensors'})
    ck('K24 パス区切りを拒否', r.status == 400, r.status)

    # LoRA
    r = await client.get('/v1/krea2/loras', headers=H)
    j = await r.json()
    ck('K25 LoRA 候補にカテゴリが付く', 'categories' in j and 'stack' in j, sorted(j))
    r = await client.put('/v1/krea2/loras', headers=H,
                         json={'stack': [{'file': 'krea2/nope.safetensors', 'strength': 0.8}]})
    j = await r.json()
    ck('K26 実在しない LoRA は積まない', j['ok'] is False and j['missing'], j)

    # シチュ・ストック
    r = await client.get('/v1/krea2/scenes', headers=H)
    j = await r.json()
    ck('K27 シチュ種が入っている', j['total'] >= 38, j.get('total'))
    r = await client.post('/v1/krea2/scenes', headers=H, json={'scenes': ['夜のコンビニ前で立ち話']})
    ck('K28 シチュを足せる', (await r.json())['added'] == 1)

    # 会話（偽 LLM）
    KC._chat_history_krea2.clear()
    KR._pending_images.clear()
    KR._review_sessions.clear()
    _made = []

    def _kc_gen(prompt, **kw):
        _made.append(prompt)
        d = os.path.join(OUT, 'krea2')
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, f'chat_{len(_made)}.png')
        with open(p, 'wb') as fh:
            fh.write(make_png())
        return {'files': [p], 'seed': 42, 'variant': 'krea2', 'width': kw.get('width'),
                'height': kw.get('height'), 'scene_type': kw.get('scene_type')}

    class _M:
        def __init__(self, c=None, tc=None):
            self.content, self.tool_calls = c, tc or []

    class _T:
        def __init__(self, name, args):
            self.id, self.type = 'c1', 'function'
            self.function = type('F', (), {'name': name, 'arguments': json.dumps(args)})()

    class _FC:
        def __init__(self, script):
            self.script, self.calls = list(script), []
            self.chat = type('C', (), {'completions': self})()

        def create(self, **kw):
            self.calls.append(kw)
            m = self.script.pop(0) if self.script else _M('おわり')
            return type('R', (), {'choices': [type('Ch', (), {'message': m})()]})()

    KC.generate_krea2_discord = _kc_gen   # GPU ラッパを差し替え（ComfyUI を使わない）
    KC._resolve_llm = lambda cid: (_FC([_M('2枚いくね！', [_T('generate_krea2', {
        'prompt': 'a woman in a white dress', 'count': 2})])]), 'fake', 'grok', 'Fake')

    r = await client.post('/v1/krea2/chat', headers=H, json={'text': '白いワンピで2枚'})
    ck('K29 会話は受理して即返る', r.status == 200 and (await r.json())['accepted'], r.status)
    for _ in range(100):
        if len(_made) >= 2:
            break
        await asyncio.sleep(0.1)
    ck('K30 会話から 2 枚生成される', len(_made) == 2, len(_made))
    r = await client.get('/v1/krea2/chat/history', headers=H)
    j = await r.json()
    ck('K31 履歴が読める', any(m['role'] == 'user' for m in j['messages']), j['messages'][:2])

    # 検品
    for _ in range(50):
        if (await (await client.get('/v1/krea2/review', headers=H)).json())['total'] >= 2:
            break
        await asyncio.sleep(0.1)
    r = await client.get('/v1/krea2/review', headers=H)
    rv = await r.json()
    ck('K32 検品キューに 2 枚', rv['total'] == 2, rv)
    sid0 = rv['items'][0]['sid']
    r = await client.get(f'/v1/krea2/images/{sid0}', headers=H)
    ck('K33 検品用の画像が取れる', r.status == 200 and (await r.read())[:4] == b'\x89PNG')
    r = await client.get(f'/v1/krea2/images/{sid0}/thumb.jpg', headers=H)
    ck('K34 サムネイルが取れる', r.status == 200 and (await r.read())[:2] == b'\xff\xd8')
    await client.post('/v1/krea2/review/verdict', headers=H, json={'sid': sid0, 'verdict': 'pass'})
    r = await client.post('/v1/krea2/review/verdict', headers=H,
                          json={'sid': rv['items'][1]['sid'], 'verdict': 'reject'})
    ck('K35 判定を記録できる', (await r.json())['remaining'] == 0, await r.json() if False else '')
    r = await client.post('/v1/krea2/review/verdict', headers=H, json={'sid': sid0, 'verdict': 'x'})
    ck('K36 不正な判定は 400', r.status == 400, r.status)
    r = await client.post('/v1/krea2/review/finalize', headers=H, json={})
    j = await r.json()
    ck('K37 合格 1 枚だけ approved に入る', j['saved'] == 1 and j['rejected'] == 1, j)
    _ap = os.path.join(OUT, 'approved')
    _files = [f for _d, _s, fs in os.walk(_ap) for f in fs]
    ck('K38 approved に実ファイルがある', any(f.endswith('.png') for f in _files), _files)
    ck('K39 台帳（manifest.jsonl）が書かれる', 'manifest.jsonl' in _files, _files)
    r = await client.get('/v1/krea2/review', headers=H)
    ck('K40 finalize でセッションが閉じる', (await r.json())['active'] is False)

    r = await client.post('/v1/krea2/chat/stop', headers=H)
    ck('K41 停止を受け付ける', (await r.json())['stopping'] is True)
    KC._abort_by_channel.clear()

    await ws.close()
    await client.close()
    await fsrv.close()


try:
    asyncio.run(main())
finally:
    shutil.rmtree(TMP, ignore_errors=True)

print('=' * 70)
if FAILS:
    print('FAILS:', FAILS)
    sys.exit(1)
print('ALL OK')
