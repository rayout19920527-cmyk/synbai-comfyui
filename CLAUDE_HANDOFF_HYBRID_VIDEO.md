# Claude Code Handoff: SYNBAI Hybrid Video

## Goal
- Continue work on `synbai_video_hybrid_setup.ipynb` and `synbai_discord_bridge_hybrid_video.ipynb`.
- The user wants a single ComfyUI workflow that combines Wan 2.2 image/video guide generation with LTX2.3-10Eros audio/lipsync, instead of running Wan and LTX as separate jobs.
- Keep the current quality-first stance: Q5/default settings are preserved. Do not silently downgrade to Q4 or shorter duration unless the user asks.

## Conversation Context
- User mentioned OmniNFT, Qwen3.6, non-censored ID-LoRA/lipsync references from X.
- User asked whether Wan2.2 and LTX2.3 can be made into one workflow like the reference workflow.
- We implemented a single-graph approach:
  - Add Wan 2.2 nodes into the TenStrip LTX2.3-10Eros UI workflow.
  - Connect Wan `VAEDecode` output into the LTX image-conditioning path.
  - Specifically, move link `1598` from original source node `663` to `SYNBAI Wan Guide Decode` output slot `0`.
- User then asked for thorough inspection of missing models/errors/bugs and future likely issues.
- We added preflight validation rather than changing quality defaults.

## Files Touched
- `synbai_video_hybrid_setup.ipynb`
- `synbai_discord_bridge_hybrid_video.ipynb`
- This handoff file: `CLAUDE_HANDOFF_HYBRID_VIDEO.md`

Do not assume other dirty files are ours. Current repo also had unrelated dirty/untracked state:
- `CLAUDE.md`
- `synbai_discord_bridge.ipynb`
- `extract_cells.py`
- `参考フォルダ/`

## Current Implementation
- Main workflow name is now `synbai_hybrid_wan_ltx_single_graph.json`.
- Setup notebook:
  - Downloads TenStrip LTX workflow.
  - Injects Wan 2.2 single-graph nodes.
  - Runs workflow structure/link preflight before and after patching.
  - Adds model cache preflight in setup cell 3.
- Bridge notebook:
  - Uses OpenRouter model default `qwen/qwen3.6-35b-a3b`.
  - Adds OmniNFT LoRA model entry:
    - repo: `Kijai/LTX2.3_comfy`
    - file: `loras/LTX-2.3-OmniNFT-RL-Lora_bf16.safetensors`
    - Comfy path/name: `loras/ltx23` / `ltx23/LTX-2.3-OmniNFT-RL-Lora_bf16.safetensors`
    - default strength: `0.65`
  - Runtime generation now calls `_run_single_graph_hybrid()` from `generate_hybrid_video()`.
  - Old `_run_wan_guide()` and `_run_ltx_audio()` helpers still exist as legacy helpers, but normal path does not call them.

## Important Workflow Details
- TenStrip base workflow critical IDs verified against downloaded reference:
  - Node `644`: `LTXAddVideoICLoRAGuide`
  - Node `530`: `ResizeImageMaskNode`
  - Node `663`: original `ImageResizeKJv2`
  - Link `1598`: `663:0 -> 530:0 IMAGE` originally
  - Patched link `1598`: `SYNBAI Wan Guide Decode:0 -> 530:0 IMAGE`
- This makes the LTX reference image path consume Wan output.
- `wan_strength > 0` uses Wan decode as guide.
- `wan_strength <= 0` falls back to original image source `663`.

## Added Preflight / Bug Fixes
- Setup workflow preflight:
  - Validates required TenStrip node IDs and link IDs.
  - Validates link integrity.
  - Validates `SYNBAI Wan Guide Decode` and link `1598` after patch.
- Bridge startup preflight:
  - Validates model cache and local ComfyUI model files.
  - Validates workflow structure before `/workflow/convert`.
  - Validates converted API node types exist in `/object_info`.
- Runtime preflight:
  - `_preflight_local_model_files(ltx_quant)`
  - `_preflight_vram_hint(ltx_quant, resolution, duration_sec)`
  - `_validate_runtime_single_graph_ui(...)`
  - `_preflight_api_node_types(api)`
- `_wait_for_completion()` was made stricter:
  - Looks for existing output files on disk.
  - Prefers videos/gifs over images.
  - Uses `expected_prefix` to select the correct final video.
  - Raises detailed error if ComfyUI history reports output but file is missing.
- Removed stale references to old workflow name `synbai_hybrid_10eros_custom_audio.json`.

## Verification Already Done Locally
- Both notebooks parse as JSON.
- Old workflow name count is `0`.
- Required helper functions are present.
- Local TenStrip temp workflow check passed:
  - raw base required node/link IDs OK
  - patched Wan link `1598` OK
- Local Python is unavailable on this Windows environment, so notebook cell `ast.parse` and real ComfyUI execution were not run.

## Next Colab Test Order
1. Run `synbai_video_hybrid_setup.ipynb`:
   - cell 1
   - cell 2
   - cell 3
   - cell 4 if bundle rebuild is needed
2. Run `synbai_discord_bridge_hybrid_video.ipynb`:
   - cell 1
   - cell 2
   - cell 3
   - open ComfyUI debug URL and inspect `synbai_hybrid_wan_ltx_single_graph.json`
   - cell 4 if saving tuned workflow back to Drive
   - cell 5
   - cell 6

## Expected Risks / Things to Watch
- L4 24GB may be tight because the single graph loads Wan + LTX together.
- Keep Q5 by default per user preference. If OOM happens, recommend Q4 or shorter duration, but do not change defaults silently.
- `/workflow/convert` requires `comfyui-workflow-to-api-converter-endpoint`; bridge cell 3 now detects missing endpoint.
- If TenStrip updates workflow node/link IDs, setup preflight should fail early. Then update the hardcoded IDs and link mapping.
- Q4 is declared but disabled by default. If user selects `ltx_quant=q4`, setup cell 1 must enable `ltx_10eros_q4`, then setup cell 3 and bridge cell 2 must be rerun.

## Session Update (2026-06-08)
- Re-verified local state: both hybrid notebooks pass JSON load AND `ast.parse` on every code cell (Python `py` 3.14.3 is available on this Windows box, so the previously-skipped `ast.parse` now passed).
- Confirmed all handoff search targets present, old workflow name count = 0 in both notebooks, setup/bridge cell 1 settings identical (DRIVE_KIND / PROJECT_DIR / BUNDLE_NAME / COMFYUI_COMMIT / OMNINFT_*).
- Confirmed runtime wiring is consistent: output `filename_prefix=output_prefix` (cell5) ↔ ComfyUI `--output-directory OUTPUT_BASE` (cell3) ↔ `expected_prefix='final/{session_id}/hybrid'` in `_wait_for_completion`. No bugs found in static review.
- Confirmed `_run_wan_guide` / `_run_ltx_audio` are defined-but-unused (1 occurrence each = def only); active path is `generate_hybrid_video → _run_single_graph_hybrid` (2 occurrences).
- **Synced CLAUDE.md to the single-graph design** (was still describing the old `synbai_hybrid_10eros_custom_audio.json` two-job design): updated the Hybrid Video design table, wan_strength semantics, single-graph link/legacy notes, setup cell 2 / bridge cell 5 cell tables, output layout, guardrails, and added 7 new "してはいけないこと" rules (single-graph architecture, workflow name, link-1598 contract, preflights, OmniNFT default, qwen3.6 LLM default). The single remaining mention of the old name is the explicit "do not reintroduce it" prohibition.
- Still NOT done: real Colab execution (no GPU here). Next step remains the "Next Colab Test Order" below.

## Session Update (2026-06-08, part 2): full-adult conversational pipeline

Implemented (notebook edits, Colab-unverified — features are additive and do not block base generation):
- **cell 1**: conversational LLM default `qwen/qwen3.6-35b-a3b` → `nousresearch/hermes-4-405b`; added `ANTHROPIC_API_KEY`, `ENABLE_CLAUDE_REFINE`, `ENABLE_VIDEO_QA`; added `VIDEO_TUNING` + `VIDEO_TUNING_SPEC` dicts.
- **cell 5 (Phase 4)**: `_merge_tuning(tuning)`; wired Wan sampler (`_configure_single_graph_wan`) and LTX LoRA strengths / crf / fps (`_patch_10eros_ui`) to read from VIDEO_TUNING; threaded `tuning` through `_patch_single_graph_ui` → `_run_single_graph_hybrid` → `generate_hybrid_video(tuning=)` + metadata.
- **cell 5 (Phase 3)**: Claude helpers `video_refine_prompt`, `analyze_reference_image_video`, `_inspect_video_frame` (representative-frame QA), learn/distill (`_video_good_examples`, `add_video_good_example`, `distill_video_examples`, `_format_video_distilled_for_injection`/`_format_video_learn_for_injection`). All claude-haiku-4-5 + asyncio.to_thread, graceful degrade w/o key.
- **cell 6 (full rewrite, Phase 2+5)**: ported Hermes 4 agentic engine (`chat_turn_v`, `_to_hermes_messages_v`, `_parse_video_tool_calls` w/ Extra-data recursion, `_strip_thinking_video`, `_get_history_v`/`_prune_history_v`, 1-turn-1-gen guard + hop break, max_tokens=8192/temp=0.7). Full-adult `_VIDEO_SYSTEM` (explicit allowed). Tools: `generate_hybrid_video` / `set_video_tuning` / `ask_clarification`. Per-channel tuning `_video_tuning_by_channel`/`_get_video_tuning`/`_coerce_tuning_value`. Shared `_generate_and_reply` w/ post-gen QA notify. Slash: `/hybrid /free /ref /learn /distill /chat_reset /video_set /video_reset /video_show /queue /cancel`.
- **cell 0 markdown + CLAUDE.md**: updated to describe Hermes 4 chat, Claude 4 functions, 3-layer VIDEO_TUNING, full-adult policy; added guardrails. No video swipe-review/auto-mosaic (out of scope; QA is notify-only; manual mosaic before sale).

Verification done locally: JSON valid (utf-8-sig), all hybrid setup+bridge code cells `compile()` with `PyCF_ALLOW_TOP_LEVEL_AWAIT`, cell6 cross-references all resolve to cells 1/3/5, no stale `video_chat_turn`/qwen3.6.

NOT verified (needs Colab): real generation, OOM (Wan A14B high+low GGUF + LTX 10Eros GGUF + gemma co-resident on L4 24GB is the top risk), Hermes explicit steering, Claude calls. New secret: `ANTHROPIC_API_KEY`. Plan file: `~/.claude/plans/claude-api-av-proud-yao.md`.

## Session Update (2026-06-08, part 3): A100 quality profile

User chose A100. Researched feasibility: **LTX2.3 is 22B; bf16 = ~42GB which does NOT fit A100 40GB (needs 48GB).** No bf16 10Eros exists in the GGUF repo. So bf16 is infeasible; the real A100 high-quality path is **Q8_0 GGUF (22.8GB, near-bf16) + gemma fp8 `gemma_3_12B_it_fp8_scaled.safetensors` (13.2GB)** — reuses the existing GGUF/DualCLIP loaders, no fork.

Implemented `QUALITY_PROFILE` ("a100" default | "l4"):
- **cell 1 (setup + bridge, identical)**: `QUALITY_PROFILE` → `DEFAULT_LTX_QUANT` (q8|q5) + `GEMMA_ENCODER_FILE` (fp8|fp4); `LTX_QUANT_FILES` adds q8 `10Eros_v1-Q8_0.gguf`; MODELS adds `ltx_10eros_q8` + `ltx_gemma_fp8` with profile-conditional `enabled`, and q5/fp4 enabled only for "l4".
- **cell 2 (bridge)**: GPU check is now VRAM-based (≥39=A100 ◎ / ≥22=L4 min / <22=OOM warn). Lightweight UI patch + validation read `DEFAULT_LTX_QUANT` / `GEMMA_ENCODER_FILE` instead of hardcoded q5/fp4. The fp8 filename has NO `e4m3fn`, so it passes the cell-2 `forbidden` check (which only lists e4m3fn fp8 names).
- **cell 2 (setup)**: GPU check VRAM-based (same).
- **cell 5 (bridge)**: node 516 DualCLIPLoader uses `GEMMA_ENCODER_FILE`; quant→key maps add q8; `_preflight_vram_hint` is quant-aware (q8 wants ≥39GB).
- **cell 6 (bridge)**: `/hybrid` ltx_quant choices add q8 + default `DEFAULT_LTX_QUANT`; chat tool enum `["q8","q5","q4"]`; chat coerce default `DEFAULT_LTX_QUANT`.
- cell 0 markdown + CLAUDE.md updated (profile table, bf16-infeasible note, VRAM-based GPU check, guardrails).

NOT added: `--highvram` (single-graph all-resident ~42GB would exceed A100 40GB → OOM; ComfyUI default sequential VRAM mgmt is optimal). Still Colab-unverified. To switch back to L4, set `QUALITY_PROFILE="l4"` in BOTH cell 1s, rerun setup cell 3 + bridge cell 2.

## Session Update (2026-06-08, part 4): bug audit + fixes

Ran a 3-agent + self static audit of the part-1/2/3 changes. Real bugs found & fixed (bridge notebook):
- **HIGH**: `_generate_and_reply` (cell6) had `ltx_quant="q5"` default → `/free` and `/ref` (which don't pass ltx_quant) generated at q5 even on a100 profile. → `DEFAULT_LTX_QUANT`.
- `_coerce_chat_gen_args` invalid-quant fallback `"q5"` → `DEFAULT_LTX_QUANT`; `generate_hybrid_video` (cell5) default `"q5"` → `DEFAULT_LTX_QUANT`; cell5 `(ltx_quant or "q5")` ×4 → `(ltx_quant or DEFAULT_LTX_QUANT)`.
- `VIDEO_TUNING_SPEC['face_lora_strength']` (0.0,1.5) → (0.0,1.2) to match generate clamp.
- Error msg "Use q5 or q4" → "Use q8 (A100), q5 (L4), or q4."
- /ref count>1 now prints per-video progress.
Dismissed as false positives: channel.send-after-defer (token-independent), tool_result orphaning (matches same-turn assistant.tool_calls), parse-error visible-text pop (proven image-bridge pattern), /free|/ref inline attachments (impossible via Discord slash; cache-by-design), /hybrid scene_type (learn-metadata only in video bridge), metadata tuning serialization (always validated values). All cells compile (top-level-await). CLAUDE.md guardrail added.

## Session Update (2026-06-08, part 5): runtime NameError fix (cell1 crash)

Fresh pre-Colab audit (real-eyes read, not just compile/ast). Found & fixed a **guaranteed cell1 crash** that all prior compile()/ast.parse() audits missed (those only check syntax, not name-resolution order):
- **CRITICAL**: bridge cell 1 `VIDEO_TUNING` dict (defined high in the cell) had `'fps': FPS`, but `FPS = 24` was defined ~27 lines later in the RESOLUTIONS block. Top-level sequential execution → `NameError: name 'FPS' is not defined` on cell-1 run, before anything else. → Moved `FPS = 24` above `VIDEO_TUNING` (and removed the later duplicate).
- Verified the fix by `exec()`-ing the pre-`google.colab`-import portion of cell 1 in a clean namespace: runs clean, `FPS=24`, `VIDEO_TUNING['fps']=24`, every `VIDEO_TUNING` key present in `VIDEO_TUNING_SPEC`, every default within its spec range.
- Audited the tuning propagation chain end-to-end (the handoff's stated top silent-bug risk): `generate_hybrid_video(tuning) → _merge_tuning → _run_single_graph_hybrid(tuning) → _patch_single_graph_ui(tuning) → _patch_10eros_ui(tuning) + _configure_single_graph_wan(tuning)`. All tuning keys (wan_steps/cfg/sampler/scheduler, ltx_distilled_1/2/edit_anything/omninft strengths, fps nodes 542/600/597, crf 597) actually reach widgets. **No bug** — chain is intact.
- Both notebooks re-validated: JSON valid + all code cells compile with `PyCF_ALLOW_TOP_LEVEL_AWAIT`.
- Lesson for next audit: `compile()`/`ast.parse()` do NOT catch top-level use-before-def NameErrors. For each cell, `exec()` the safely-runnable head (up to the first Colab/heavy import) in a throwaway namespace to surface this bug class.

Then ran two scope-aware AST static scans across ALL cells of BOTH hybrid notebooks (in execution order):
1. **Top-level use-before-def / undefined-name** (startup-crash class): tracks module-scope bindings statement-by-statement across cells, skips function/lambda/comprehension bodies. Result after the FPS fix: **both notebooks CLEAN** (FPS was the only instance).
2. **Undefined global/helper references inside function bodies** (call-time-crash class): per-function scope tracking (params + locals + imports + for/with/except/comprehension targets + nested-def names) against the union of all module-level globals + builtins. Result: setup CLEAN; bridge produced 4 flags — all verified **false positives** (closures): `_write_placeholder_image` does `import struct, zlib` and defines `_chunk(tag, data)`; the nested `_chunk` references `struct`/`zlib` via closure and `tag`/`data` are its params. Code is correct.
- Net: no NameError/undefined-symbol crash remains, at startup or mid-generation. Remaining risks are purely runtime-semantic (OOM with Wan A14B high+low + LTX 10Eros + gemma co-resident, model download availability, ComfyUI node behavior, Hermes explicit steering, /workflow/convert) — only verifiable on Colab.
- Still NOT done: real Colab execution.

## Useful Search Targets
- `synbai_hybrid_wan_ltx_single_graph.json`
- `SYNBAI Wan Guide Decode`
- `_run_single_graph_hybrid`
- `_validate_runtime_single_graph_ui`
- `_preflight_local_model_files`
- `OMNINFT_LORA_STRENGTH`
- `qwen/qwen3.6-35b-a3b`

