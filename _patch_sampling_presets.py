import json
from pathlib import Path


NB_PATH = Path("synbai_discord_bridge.ipynb")


def _replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected 1 match, got {count}")
    return text.replace(old, new, 1)


def _replace_count(text: str, old: str, new: str, expected: int, label: str) -> str:
    count = text.count(old)
    if count != expected:
        raise RuntimeError(f"{label}: expected {expected} matches, got {count}")
    return text.replace(old, new)


def _cell_src(nb, idx: int) -> str:
    return "".join(nb["cells"][idx]["source"])


def _set_cell_src(nb, idx: int, src: str) -> None:
    nb["cells"][idx]["source"] = src.splitlines(keepends=True)


nb = json.loads(NB_PATH.read_text(encoding="utf-8"))

# ---------------------------------------------------------------------------
# Cell 4: workflow defaults, prompt-adherence clauses, sampler/scheduler wiring
# ---------------------------------------------------------------------------
c4 = _cell_src(nb, 4)

c4 = _replace_once(
    c4,
    "    'speed_mode':      0,\n"
    "    'japanese_style':  1,\n"
    "}\n",
    "    'speed_mode':      0,\n"
    "    'japanese_style':  1,\n"
    "    'sampler_name':    'euler',\n"
    "    'scheduler':       'simple',\n"
    "    'steps':           9,\n"
    "    'detailer_steps':  9,\n"
    "}\n",
    "cell4 PROMPT_TUNING sampling defaults",
)

c4 = _replace_once(
    c4,
    "    'shift': (1, 10), 'japanese_anchor': (0, 1), 'photoreal': (0, 1),\n"
    "    'speed_mode': (0, 1),\n"
    "}\n",
    "    'shift': (1, 10), 'japanese_anchor': (0, 1), 'photoreal': (0, 1),\n"
    "    'speed_mode': (0, 1),\n"
    "    'steps': (4, 24), 'detailer_steps': (4, 24),\n"
    "}\n",
    "cell4 _TUNE_RANGE sampling ranges",
)

c4 = _replace_once(
    c4,
    "_JAPANESE_STYLE_CLAUSE = ('realistic everyday Japanese clothing with visible fabric texture '\n"
    "                          'such as cotton weave or wool knit, natural wrinkles and fit, '\n"
    "                          'in a genuine Japanese interior or street location, '\n"
    "                          'not cosplay, not costume-like, not shiny synthetic fabric, not anime-inspired.')\n",
    "_JAPANESE_STYLE_CLAUSE = ('realistic everyday Japanese clothing with visible fabric texture '\n"
    "                          'such as cotton weave or wool knit, natural wrinkles and fit, '\n"
    "                          'in a genuine Japanese interior or street location, '\n"
    "                          'not cosplay, not costume-like, not shiny synthetic fabric, not anime-inspired.')\n"
    "\n"
    "def _prompt_adherence_clauses(*texts):\n"
    "    \"\"\"Return positive/negative clauses for explicit user constraints that models often ignore.\"\"\"\n"
    "    raw = ' '.join(str(t or '') for t in texts).lower()\n"
    "    positive, negative = [], []\n"
    "    no_pubic_markers = (\n"
    "        'no pubic hair', 'without pubic hair', 'hairless pubic', 'shaved pubic',\n"
    "        'clean-shaven', 'clean shaven', 'bare pubic', 'smooth pubic',\n"
    "        '陰毛なし', '陰毛無し', '陰毛をなく', '陰毛を無く', '陰毛消',\n"
    "        '無毛', '剃毛', 'パイパン', '毛なし', '毛無し', '毛をなく', '毛を無く',\n"
    "    )\n"
    "    if any(m in raw for m in no_pubic_markers):\n"
    "        positive.append('completely hairless pubic area, clean smooth shaved vulva, no pubic hair, no stubble')\n"
    "        negative.append('pubic hair, hairy pubic area, bush, stubble, unshaved pubic area')\n"
    "    return positive, negative\n",
    "cell4 prompt adherence helper",
)

c4 = _replace_once(
    c4,
    "    t = tuning if tuning is not None else PROMPT_TUNING\n",
    "    t = tuning if tuning is not None else PROMPT_TUNING\n"
    "\n"
    "    def _int_tune(name, default, lo=1, hi=50):\n"
    "        try:\n"
    "            v = int(float(t.get(name, default)))\n"
    "        except Exception:\n"
    "            v = int(default)\n"
    "        return max(lo, min(hi, v))\n"
    "\n"
    "    _sampler_name = str(t.get('sampler_name', 'euler') or 'euler')\n"
    "    _scheduler = str(t.get('scheduler', 'simple') or 'simple')\n"
    "    _steps = _int_tune('steps', 9, 1, 50)\n"
    "    _detailer_steps = _int_tune('detailer_steps', _steps, 1, 50)\n",
    "cell4 sampler local variables",
)

c4 = _replace_once(
    c4,
    "    node100_text = pose + ' ' + _suffix + (' ' + _skin if _skin else '')\n",
    "    node100_text = pose + ' ' + _suffix + (' ' + _skin if _skin else '')\n"
    "\n"
    "    _adh_pos, _adh_neg = _prompt_adherence_clauses(costume, pose)\n"
    "    if _adh_pos:\n"
    "        _adh_text = ' '.join(_adh_pos)\n"
    "        node42_text = node42_text.rstrip('. ') + '. ' + _adh_text\n"
    "        node100_text = node100_text.rstrip('. ') + '. ' + _adh_text\n"
    "    _negative_text = ', '.join(_adh_neg)\n",
    "cell4 prompt adherence application",
)

c4 = _replace_once(
    c4,
    "        '7':  {'class_type': 'CLIPTextEncode',\n"
    "               'inputs': {'clip': ['56', 0], 'text': ''}},\n",
    "        '7':  {'class_type': 'CLIPTextEncode',\n"
    "               'inputs': {'clip': ['56', 0], 'text': _negative_text}},\n",
    "cell4 main negative prompt",
)

c4 = _replace_once(
    c4,
    "                          'seed': 0, 'steps': 9, 'cfg': t['cfg'],\n"
    "                          'sampler_name': 'euler', 'scheduler': 'simple', 'denoise': 1}},\n",
    "                          'seed': 0, 'steps': _steps, 'cfg': t['cfg'],\n"
    "                          'sampler_name': _sampler_name, 'scheduler': _scheduler, 'denoise': 1}},\n",
    "cell4 main KSampler sampling",
)

c4 = _replace_once(
    c4,
    "                              'seed': 0, 'steps': 9, 'cfg': t.get('detailer_cfg', t['cfg']), 'sampler_name': 'euler',\n"
    "                              'scheduler': 'simple', 'denoise': t.get('detailer_face_denoise', 0.45), 'feather': 40,\n",
    "                              'seed': 0, 'steps': _detailer_steps, 'cfg': t.get('detailer_cfg', t['cfg']), 'sampler_name': _sampler_name,\n"
    "                              'scheduler': _scheduler, 'denoise': t.get('detailer_face_denoise', 0.45), 'feather': 40,\n",
    "cell4 face detailer sampling",
)

c4 = _replace_once(
    c4,
    "                               'seed': 0, 'steps': 9, 'cfg': t.get('detailer_cfg', t['cfg']), 'sampler_name': 'euler',\n"
    "                               'scheduler': 'simple', 'denoise': _den, 'feather': 40,\n",
    "                               'seed': 0, 'steps': _detailer_steps, 'cfg': t.get('detailer_cfg', t['cfg']), 'sampler_name': _sampler_name,\n"
    "                               'scheduler': _scheduler, 'denoise': _den, 'feather': 40,\n",
    "cell4 genital detailer sampling",
)

c4 = _replace_once(
    c4,
    "\n    # ================================================================\n"
    "    # 動的 LoRA チェーン (node 48: 男性器 / node 49: 爆乳スライダー)\n",
    "\n    if _negative_text and '78' in wf:\n"
    "        wf['78']['inputs']['text'] = wf['78']['inputs']['text'].rstrip(', ') + ', ' + _negative_text\n"
    "\n"
    "    # ================================================================\n"
    "    # 動的 LoRA チェーン (node 48: 男性器 / node 49: 爆乳スライダー)\n",
    "cell4 detailer negative extension",
)

c4 = _replace_once(
    c4,
    "        wf['3s'] = {'class_type': 'KSamplerSelect',\n"
    "                    'inputs': {'sampler_name': 'euler'}}\n",
    "        wf['3s'] = {'class_type': 'KSamplerSelect',\n"
    "                    'inputs': {'sampler_name': _sampler_name}}\n",
    "cell4 detail daemon sampler",
)

c4 = _replace_once(
    c4,
    "        wf['3b'] = {'class_type': 'BasicScheduler',\n"
    "                    'inputs': {'model': _sampler_model,\n"
    "                               'scheduler': 'simple', 'steps': 9, 'denoise': 1.0}}\n",
    "        wf['3b'] = {'class_type': 'BasicScheduler',\n"
    "                    'inputs': {'model': _sampler_model,\n"
    "                               'scheduler': _scheduler, 'steps': _steps, 'denoise': 1.0}}\n",
    "cell4 detail daemon scheduler",
)

c4 = _replace_count(
    c4,
    "                                   'seed': 0, 'steps': 9,\n"
    "                                   'cfg': t.get('detailer_cfg', t['cfg']),\n"
    "                                   'sampler_name': 'euler',\n"
    "                                   'scheduler': 'simple',\n",
    "                                   'seed': 0, 'steps': _detailer_steps,\n"
    "                                   'cfg': t.get('detailer_cfg', t['cfg']),\n"
    "                                   'sampler_name': _sampler_name,\n"
    "                                   'scheduler': _scheduler,\n",
    2,
    "cell4 hand/male detailer sampling",
)

_set_cell_src(nb, 4, c4)

# ---------------------------------------------------------------------------
# Cell 5: sampling helpers and session restore allow-list
# ---------------------------------------------------------------------------
c5 = _cell_src(nb, 5)

c5 = _replace_once(
    c5,
    "    'shift': (1.0, 10.0), 'japanese_anchor': (0, 1), 'photoreal': (0, 1),\n"
    "    'speed_mode': (0, 1),\n"
    "    'japanese_style': (0, 1),\n"
    "}\n",
    "    'shift': (1.0, 10.0), 'japanese_anchor': (0, 1), 'photoreal': (0, 1),\n"
    "    'speed_mode': (0, 1),\n"
    "    'japanese_style': (0, 1),\n"
    "    'steps': (4, 24), 'detailer_steps': (4, 24),\n"
    "}\n",
    "cell5 _TUNE_RANGE sampling ranges",
)

sampling_helpers = r'''

_SAMPLING_ALLOWED_SAMPLERS = ('euler', 'euler_ancestral', 'dpmpp_2m', 'dpmpp_2m_sde')
_SAMPLING_ALLOWED_SCHEDULERS = ('simple', 'normal', 'karras', 'sgm_uniform')
_SAMPLING_TUNE_KEYS = {
    'sampling_preset', 'sampler_name', 'scheduler', 'steps', 'detailer_steps',
    'krea2_sampler', 'krea2_scheduler', 'krea2_steps', 'krea2_pass2_steps',
    'krea2_cfg', 'krea2_variance_strength',
    'krea2_fd_sampler', 'krea2_fd_scheduler', 'krea2_fd_steps',
}
_SAMPLING_PRESETS = {
    'balanced': {
        'label': '標準',
        'sampler_name': 'euler', 'scheduler': 'simple', 'steps': 9, 'detailer_steps': 9,
        'krea2_sampler': 'euler', 'krea2_scheduler': 'simple',
        'krea2_steps': 12, 'krea2_pass2_steps': 4, 'krea2_cfg': 1.0,
        'krea2_variance_strength': 10.0, 'krea2_fd_sampler': 'euler',
        'krea2_fd_scheduler': 'simple', 'krea2_fd_steps': 9,
    },
    'prompt': {
        'label': '追従重視',
        'sampler_name': 'euler', 'scheduler': 'simple', 'steps': 12, 'detailer_steps': 10,
        'krea2_sampler': 'euler', 'krea2_scheduler': 'simple',
        'krea2_steps': 16, 'krea2_pass2_steps': 5, 'krea2_cfg': 1.2,
        'krea2_variance_strength': 6.0, 'krea2_fd_sampler': 'euler',
        'krea2_fd_scheduler': 'simple', 'krea2_fd_steps': 10,
    },
    'quality': {
        'label': '品質重視',
        'sampler_name': 'dpmpp_2m', 'scheduler': 'simple', 'steps': 14, 'detailer_steps': 11,
        'krea2_sampler': 'dpmpp_2m', 'krea2_scheduler': 'simple',
        'krea2_steps': 18, 'krea2_pass2_steps': 6, 'krea2_cfg': 1.1,
        'krea2_variance_strength': 8.0, 'krea2_fd_sampler': 'dpmpp_2m',
        'krea2_fd_scheduler': 'simple', 'krea2_fd_steps': 11,
    },
    'fast': {
        'label': '高速',
        'sampler_name': 'euler', 'scheduler': 'simple', 'steps': 6, 'detailer_steps': 6,
        'krea2_sampler': 'euler', 'krea2_scheduler': 'simple',
        'krea2_steps': 8, 'krea2_pass2_steps': 2, 'krea2_cfg': 1.0,
        'krea2_variance_strength': 10.0, 'krea2_fd_sampler': 'euler',
        'krea2_fd_scheduler': 'simple', 'krea2_fd_steps': 6,
    },
}

def _set_sampling_preset(channel_id: int, preset: str) -> str:
    key = str(preset or '').strip().lower()
    if key not in _SAMPLING_PRESETS:
        return f'❌ 不明なプリセット: {preset}。使用可能: {", ".join(_SAMPLING_PRESETS)}'
    _tuning_by_channel.setdefault(channel_id, {})
    _tuning_by_channel[channel_id]['sampling_preset'] = key
    for k, v in _SAMPLING_PRESETS[key].items():
        if k != 'label':
            _tuning_by_channel[channel_id][k] = v
    _mark_session_dirty()
    return f'✅ sampling = {key}（{_SAMPLING_PRESETS[key]["label"]}）'

def _set_sampling_custom(channel_id: int, sampler: str, scheduler: str, steps: int, detailer_steps: int = None) -> str:
    sampler = str(sampler or '').strip().lower()
    scheduler = str(scheduler or '').strip().lower()
    if sampler not in _SAMPLING_ALLOWED_SAMPLERS:
        return f'❌ sampler は {", ".join(_SAMPLING_ALLOWED_SAMPLERS)} から選択してください'
    if scheduler not in _SAMPLING_ALLOWED_SCHEDULERS:
        return f'❌ scheduler は {", ".join(_SAMPLING_ALLOWED_SCHEDULERS)} から選択してください'
    try:
        steps = int(steps)
    except Exception:
        return '❌ steps は整数で指定してください'
    steps = max(4, min(24, steps))
    if detailer_steps is None:
        detailer_steps = max(4, min(24, steps))
    else:
        try:
            detailer_steps = int(detailer_steps)
        except Exception:
            return '❌ detailer_steps は整数で指定してください'
        detailer_steps = max(4, min(24, detailer_steps))
    _tuning_by_channel.setdefault(channel_id, {})
    _tuning_by_channel[channel_id].update({
        'sampling_preset': 'custom',
        'sampler_name': sampler, 'scheduler': scheduler,
        'steps': steps, 'detailer_steps': detailer_steps,
        'krea2_sampler': sampler, 'krea2_scheduler': scheduler,
        'krea2_steps': steps, 'krea2_pass2_steps': max(2, min(12, round(steps / 3))),
        'krea2_fd_sampler': sampler, 'krea2_fd_scheduler': scheduler,
        'krea2_fd_steps': detailer_steps,
    })
    _mark_session_dirty()
    return f'✅ sampling custom: sampler={sampler}, scheduler={scheduler}, steps={steps}, detailer_steps={detailer_steps}'

def _reset_sampling(channel_id: int) -> str:
    cur = _tuning_by_channel.get(channel_id)
    if cur:
        for k in list(_SAMPLING_TUNE_KEYS):
            cur.pop(k, None)
        if not cur:
            _tuning_by_channel.pop(channel_id, None)
    _mark_session_dirty()
    return '✅ Sampler/Scheduler/Steps を既定に戻しました'

def _sampling_summary(channel_id: int) -> str:
    eff = _get_effective_tuning(channel_id)
    preset = eff.get('sampling_preset', 'default')
    return (
        f'Z-Image: preset={preset}, sampler={eff.get("sampler_name", "euler")}, '
        f'scheduler={eff.get("scheduler", "simple")}, steps={eff.get("steps", 9)}, '
        f'detailer_steps={eff.get("detailer_steps", 9)}\n'
        f'Krea2: sampler={eff.get("krea2_sampler", eff.get("sampler_name", "euler"))}, '
        f'scheduler={eff.get("krea2_scheduler", eff.get("scheduler", "simple"))}, '
        f'steps={eff.get("krea2_steps", 12)}, pass2_steps={eff.get("krea2_pass2_steps", 4)}, '
        f'cfg={eff.get("krea2_cfg", 1.0)}, variance={eff.get("krea2_variance_strength", 10.0)}'
    )
'''

c5 = _replace_once(
    c5,
    "\n\n\ndef _get_checkpoint_override(channel_id: int):\n",
    sampling_helpers + "\n\ndef _get_checkpoint_override(channel_id: int):\n",
    "cell5 sampling helper block",
)

c5 = _replace_once(
    c5,
    "    tune_range = globals().get('_TUNE_RANGE', {})\n"
    "    for cid_str, overrides in state.get('tuning', {}).items():\n"
    "        try:\n"
    "            cid = int(cid_str)\n"
    "            valid = {k: v for k, v in overrides.items() if k in tune_range}\n",
    "    tune_range = globals().get('_TUNE_RANGE', {})\n"
    "    sampling_keys = globals().get('_SAMPLING_TUNE_KEYS', set())\n"
    "    for cid_str, overrides in state.get('tuning', {}).items():\n"
    "        try:\n"
    "            cid = int(cid_str)\n"
    "            valid = {k: v for k, v in overrides.items() if k in tune_range or k in sampling_keys}\n",
    "cell5 tuning restore sampling allowlist",
)

_set_cell_src(nb, 5, c5)

# ---------------------------------------------------------------------------
# Cell 7: Discord commands for sampling presets/custom values
# ---------------------------------------------------------------------------
c7 = _cell_src(nb, 7)
sampling_commands = r'''

@tree.command(name='sampling', description='Sampler/Scheduler/Steps プリセットを選択', guild=_GUILD)
@app_commands.choices(preset=[
    app_commands.Choice(name='標準', value='balanced'),
    app_commands.Choice(name='追従重視', value='prompt'),
    app_commands.Choice(name='品質重視', value='quality'),
    app_commands.Choice(name='高速', value='fast'),
])
async def cmd_sampling(itx: discord.Interaction, preset: app_commands.Choice[str]):
    if not _ch_ok(itx): return
    result = _set_sampling_preset(itx.channel_id, preset.value)
    await itx.response.send_message(result + '\n' + _sampling_summary(itx.channel_id), ephemeral=True)

@tree.command(name='sampling_custom', description='Sampler/Scheduler/Steps を選択して変更', guild=_GUILD)
@app_commands.describe(steps='メイン Steps（4〜24）', detailer_steps='Detailer Steps（4〜24）')
@app_commands.choices(
    sampler=[
        app_commands.Choice(name='euler', value='euler'),
        app_commands.Choice(name='euler_ancestral', value='euler_ancestral'),
        app_commands.Choice(name='dpmpp_2m', value='dpmpp_2m'),
        app_commands.Choice(name='dpmpp_2m_sde', value='dpmpp_2m_sde'),
    ],
    scheduler=[
        app_commands.Choice(name='simple', value='simple'),
        app_commands.Choice(name='normal', value='normal'),
        app_commands.Choice(name='karras', value='karras'),
        app_commands.Choice(name='sgm_uniform', value='sgm_uniform'),
    ],
)
async def cmd_sampling_custom(
    itx: discord.Interaction,
    sampler: app_commands.Choice[str],
    scheduler: app_commands.Choice[str],
    steps: int = 12,
    detailer_steps: int = 9,
):
    if not _ch_ok(itx): return
    result = _set_sampling_custom(itx.channel_id, sampler.value, scheduler.value, steps, detailer_steps)
    await itx.response.send_message(result + '\n' + _sampling_summary(itx.channel_id), ephemeral=True)

@tree.command(name='sampling_show', description='現在の Sampler/Scheduler/Steps を表示', guild=_GUILD)
async def cmd_sampling_show(itx: discord.Interaction):
    if not _ch_ok(itx): return
    await itx.response.send_message(_sampling_summary(itx.channel_id), ephemeral=True)

@tree.command(name='sampling_reset', description='Sampler/Scheduler/Steps を既定に戻す', guild=_GUILD)
async def cmd_sampling_reset(itx: discord.Interaction):
    if not _ch_ok(itx): return
    result = _reset_sampling(itx.channel_id)
    await itx.response.send_message(result + '\n' + _sampling_summary(itx.channel_id), ephemeral=True)
'''

c7 = _replace_once(
    c7,
    "    await itx.response.send_message('✅ チューニングを既定に戻しました', ephemeral=True)\n"
    "\n"
    "\n"
    "@tree.command(name='mosaic_train_cmd', description='モザイク検出モデルの自動学習コマンドを表示', guild=_GUILD)\n",
    "    await itx.response.send_message('✅ チューニングを既定に戻しました', ephemeral=True)\n"
    + sampling_commands +
    "\n\n@tree.command(name='mosaic_train_cmd', description='モザイク検出モデルの自動学習コマンドを表示', guild=_GUILD)\n",
    "cell7 sampling commands",
)

_set_cell_src(nb, 7, c7)

NB_PATH.write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding="utf-8")
print("patched sampling presets into synbai_discord_bridge.ipynb")
