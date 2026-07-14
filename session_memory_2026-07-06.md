# Session Memory - 2026-07-06

## User Intent

The user is building a Discord-driven ComfyUI image generation workflow with automated post-processing, Google Drive output, and training-assisted mosaic detection.

Main goals discussed:
- Mosaic should reliably target genital areas only, avoiding accidental coverage of mouth/hands/other regions.
- Mosaic should be externalized from Discord generation flow where appropriate: generate, select/review, route to mosaic worker/tool, then save to Google Drive.
- The user wants a custom mosaic tool with automated training from uploaded learning materials, ideally low-friction.
- Male genital detection should be supported as well as female genital detection.
- Prompt adherence in Discord feels weak. Example: prompts asking for no pubic hair still produce it.
- Discord should expose Sampler, Scheduler, and Steps as selectable controls rather than hard-coded values.

## Implemented Work

### Mosaic / External Tool Direction

Previously added and updated:
- `mosaic_worker.py`
- `mosaic_train.py`
- Mosaic training automation patches and notebook integrations.

The design direction is:
- Discord generates images.
- User selects or reviews images.
- Selected images are processed by the external mosaic worker/tool.
- Processed images are saved/routed to Google Drive folders.
- Training materials can be uploaded to Drive and used by the training notebook/scripts.

Mosaic work already includes:
- External mosaic worker path.
- Training automation path.
- Model profile loading for approved trained detector models.
- Scene-gated male genital inclusion where appropriate.
- Tuning commands for mosaic mask/blur behavior.

### Prompt Adherence And Sampling Controls

Implemented in the latest turn:

Files changed:
- `synbai_discord_bridge.ipynb`
- `synbai_discord_bridge_unified.ipynb`
- `_gen_unified_bridge.py`
- `_patch_sampling_presets.py`
- `_patch_prompt_constraints.py`

Added Discord commands:
- `/sampling`
  - Presets: standard, prompt-adherence, quality, fast.
- `/sampling_custom`
  - Selectable `Sampler`, `Scheduler`, `Steps`, `Detailer Steps`.
- `/sampling_show`
- `/sampling_reset`

Sampling settings now affect:
- Z-Image main KSampler.
- Z-Image Face / genital / hand / male Detailer nodes.
- Z-Image DetailDaemon path.
- Krea2 main sampler.
- Krea2 2-pass sampler.
- Krea2 FaceDetailer sampler.

Current default behavior:
- Z-Image: `euler / simple / steps=9`.
- Krea2: `euler / simple / steps=12`, pass2 `steps=4`.

Preset intent:
- `balanced`: current/default behavior.
- `prompt`: improves prompt adherence by increasing steps, slightly raising Krea2 cfg, lowering Krea2 variance.
- `quality`: more steps and `dpmpp_2m`.
- `fast`: fewer steps.

Added persistence:
- Sampling choices are stored in `_tuning_by_channel`.
- Session restore allow-list was expanded with `_SAMPLING_TUNE_KEYS`, so selected sampling values survive notebook/bot restart.

### Prompt Constraint Reinforcement

Added `_prompt_adherence_clauses(*texts)` to detect explicit user constraints that image models often ignore.

Currently detects:
- English phrases such as `no pubic hair`, `without pubic hair`, `hairless pubic`, `shaved pubic`, `clean-shaven`.
- Japanese phrases such as `陰毛なし`, `陰毛無し`, `陰毛をなく`, `陰毛を無く`, `無毛`, `剃毛`, `パイパン`, `毛なし`, `毛無し`.

When detected:
- Adds positive reinforcement: hairless / clean-shaven wording.
- Adds negative reinforcement: pubic hair / stubble / unshaven wording.

Applied to:
- Z-Image positive prompt construction.
- Z-Image negative prompt nodes.
- Krea2 prompt and negative prompt before workflow build.

Added system prompt rules:
- User-specified elements must remain in every generated prompt/prompt_pool item.
- Negative constraints such as "none", "without", "do not include", and similar Japanese instructions must also be preserved in English prompts.

## Validation Done

Commands/checks completed successfully:
- `_patch_sampling_presets.py` executed successfully.
- `_patch_prompt_constraints.py` executed successfully.
- `_gen_unified_bridge.py` regenerated `synbai_discord_bridge_unified.ipynb`.
- Base notebook syntax check OK.
- Unified notebook syntax check OK.
- `py_compile` OK for edited Python scripts.
- Keyword verification confirmed sampling commands and prompt-adherence additions are present.

## Current Git State Relevant To This Work

Known touched files:
- Modified: `_gen_unified_bridge.py`
- Modified: `synbai_discord_bridge.ipynb`
- Modified: `synbai_discord_bridge_unified.ipynb`
- Untracked: `_patch_sampling_presets.py`
- Untracked: `_patch_prompt_constraints.py`
- Untracked: this memory file.

There are many pre-existing dirty files in the repo from earlier work. Do not revert unrelated changes.

## Next Practical Steps

To use the latest changes:
- Re-run the relevant notebook cells in Colab.
- Restart the Discord bot cell.
- Wait for slash command sync.
- Test:
  - `/sampling_show`
  - `/sampling preset:追従重視`
  - `/sampling_custom sampler:euler scheduler:simple steps:12 detailer_steps:10`
  - Prompt containing no-pubic-hair / Japanese equivalent to confirm the generated workflow receives the reinforced clauses.

If prompt adherence still fails:
- Inspect the actual prompt passed to ComfyUI.
- Consider adding a visible debug mode to print final positive/negative prompts per generated image.
- Consider per-engine negative prompt strength/cfg tuning, especially for Krea2 where negative effects depend on cfg.

## Important Context

The user prefers low-friction automation:
- Upload learning materials to Drive.
- Avoid manual complex training steps where possible.
- Automate detector training/apply/report flow.

For future implementation:
- Prioritize simple Discord/Notebook commands over manual file operations.
- Keep workflows channel-scoped and persistent across Colab restarts.
- Avoid breaking existing mosaic and review pipeline behavior.
