# Android rendering evaluation

## Implemented

`tools/render_eval.py` defaults to attaching to the running foreground game. It does not take screenshots, send keys, restart the app, or change HDR parameters. Each run has a new output directory, fresh-log capture boundaries, pass/attachment/present metadata, per-file byte checks and SHA-256 hashes, diagnostic cleanup, and explicit incomplete status on failures. Device-backed capture and offline analysis are separate operations.

Example from the workspace root:

```sh
python3 Games/MacNativeGames/games/totk/android/tools/render_eval.py Games/build/android-totk/eval-cave-001 --serial 4c030f7e --scene cave-torch --samples 3 --skip 65
python3 Games/MacNativeGames/games/totk/android/tools/render_eval.py Games/build/android-totk/eval-cave-001 --analyse
```

Diag.30 lacks the completion event: add `--legacy-capture` for that host. This explicitly weaker mode waits for stable completed-file records; the new backend reports an exact completion count. New hosts also export original attachment bytes with `DM_VK_PASSDUMP_RAW=1` (the harness sets the environment control automatically). The Vulkan format in the manifest defines how to decode the raw attachment. PPM values are clamped previews, not physical HDR luminance measurements. Depth previews are normalized independently; compare raw depth instead.

For a restart, explicitly use `--launch --scene-marker REGEX`. This invokes the existing delayed confirmation script once and waits for a fresh-log rendering signature. A timeout fails the run rather than issuing additional speculative keys. A rendering signature proves activity, not save identity: a scene-specific capture/reference is still required. The currently running scene remains the default to preserve the user's repro position.

## What is not implemented

There is no standalone offscreen command replay yet. The backend's current pass dumps do not contain all draw commands, descriptor histories, initial buffer/image contents or synchronization events. Calling this pipeline headless rendering would be incorrect. Mac replay cannot establish Qualcomm driver correctness.

A complete replay implementation needs an owned capture format containing shader/reflection bundles, pipeline state, ordered guest command records, referenced buffer/image subresources and their initial state, CPU updates, image aliases, and synchronization. Guest CPU reads of GPU outputs require recording their dependency boundary. Resource identity must be stable capture IDs rather than process pointers. Replay should use the Android renderer with an offscreen final target and finite-frame termination. A separate present/HDR acceptance test remains necessary.

## Compatibility evidence and priority

* Mac source `games/totk/third_party/d2r_gfx/gfx/nvn/nvn_mtl.m` marks the original NVN attachment GPU-owned before using compressed-block shadows. Android omitted this on the BC render path; the pending patch uses `vk_tex_mark_written(base,t)`. It is compiled but not yet device-accepted.
* Mac's storage-sharing implementation includes compatible format views and usage unions. Android still keys images by a fuller descriptor. Do not indiscriminately merge overlapping allocations: compare actual layout/subresources and copy semantics first.
* The underground capture has populated albedo, normal and depth images, while the subsequent lighting image is very dark. This narrows investigation to lighting inputs/composition; it does not prove that a particular shader is at fault.
* The 1x1 environment-light pass executes and binds a 64x64 cube map. Next capture its six faces and the storage-buffer output before checking character lighting constants.
* HDR brightness was accepted by the user on diag.30. Preserve its SurfaceControl presentation and stable PQ content range while investigating scene lighting.

## Open-source references

* Mesa's debugging guide distinguishes API/frame capture from raw command replay: https://docs.mesa3d.org/graphics-debugging/debugging-misrenderings-crashes.html
* Freedreno/Turnip documents command-stream capture and replay tooling: https://docs.mesa3d.org/drivers/freedreno.html
* Mesa u_trace provides GPU render-stage timing: https://docs.mesa3d.org/u_trace.html
* drm-shim initializes drivers without hardware, but is not a substitute for a real Adreno rendering oracle: https://docs.mesa3d.org/ci/drm-shim.html
* Eden alias synchronization reference: https://git.eden-emu.dev/eden-emu/eden/pulls/3740
* Local Eden reference remains pinned at 26a03d2473787abf3223b2d0e65b291eee00c1e1. Study `texture_cache/texture_cache.h` and `shader_recompiler/backend/spirv/emit_spirv_warp.cpp`; no GPL implementation has been copied into the backend.

Validation must report capture success, numerical comparisons, temporal artifacts, and user visual acceptance separately. A successful shader compile or a nonblack image is not visual acceptance.

## Same-frame attachment selection

Backend diag47 adds `--attachments 0x8 --no-depth` to select only color
attachment 3. Use `--skip 0` to retain the early and late matching passes of
one present without filling the 96-slot budget with other G-buffer targets.
The harness requires backend acknowledgement of a nondefault mask and rejects
unrequested attachments. The UI capture button resets the mask to all targets.
Pass numbers are submission-local; always compare the recorded `present` and
attachment identity. A full slot budget still does not prove whole-frame coverage.
