# TOTK Android / Snapdragon 8 Elite

## Adaptive HDR mapping update (2026-10-29, diag.39)

Current candidate: `Games/build/android-totk/TOTK-touch-39.apk`.
The default authoring target now matches the reference mod: 1000 nit peak and
203 nit white (about 4.93x), rather than the panel's advertised 3200 nit / 203.
For relative-white scRGB, the tone-map peak is the smaller of the requested
range and the current granted display headroom, matching the Mac EDR policy.
The compositor request remains independent, so a granted ratio of 1 during a
transition cannot permanently suppress the HDR request. PQ keeps its authored
absolute-nit policy. Exposure, game white and UI white defaults are unchanged.

`configure.py headroom=4` limits the target ratio directly (range 1..16);
`headroom=auto` removes that additional cap. `peak_nits` remains available;
`peak_nits=auto` now restores the 1000 nit default, capped by display capability.
The effective target is the smaller of the peak/white ratio and `headroom`.
These settings change the mapping range, not overall exposure. Reinstall the
configured package and restart to apply. Device acceptance of highlight detail
under varying available headroom remains pending.

## Touch and HDR presentation update (2026-10-29)

Current touch/HDR candidate: `Games/build/android-totk/TOTK-touch-38.apk`
(version `1.4.3-android-diag.38`). The earlier candidates below are historical.

The independent HDR child left NativeActivity without a queued buffer, so its
input layer had an empty touch region. A black RGBA backing buffer now establishes
the activity's input bounds. HDR pixels are acquired through an ImageReader and
submitted to an application-owned SurfaceControl together with their dataspace
and headroom, rather than setting brightness on a container above an implicit
BLAST child. Previous images are released using the compositor release fence;
latest-image acquisition avoids accumulating stale menu frames.

When extended brightness is supported, FP16 scRGB carries linear values relative
to SDR white (`currentBufferRatio=1`); desired headroom is separate. PQ remains a
fallback. SDR and scRGB clear stale PQ mastering metadata. This does not change
the game's exposure or scene grading. The device user confirmed restored touch,
ordinary brightness and menu response in diag.37. Four focused native regression
tests pass for diag.38, covering backing buffers, same-layer metadata, release
fences, lifecycle and the existing HDR uniform/metadata contract.

Full highlight-brightness acceptance remains pending. On this HyperOS 4 device,
the compositor received desired headroom 15.76, but the OEM thermal controller
reported a 160–250 nit cap and actual HDR/SDR headroom often remained 1.0. The
read-only device policy has a 250 nit tier at 42–45 degrees and a 160 nit tier at
45 degrees and above under indoor illumination. A lower SDR white can expose
more headroom beneath this cap. Screenshots do not measure physical luminance;
repeat highlight acceptance after thermal recovery. No system thermal policy or
global brightness setting was changed. Evidence and a complete backend source
snapshot are under `Games/build/android-totk/artifacts-audit/touch38-*` and
`Games/build/android-totk/touch38-source/`.


An integrated build candidate for TOTK 1.4.3 on Adreno 830. **The black title
background is fixed and verified on the target phone in SDR and HDR.** The existing
underground save now renders the character, stone scene and torch illumination.
Sustained performance, all gameplay/input paths, physical HDR calibration and
complete parity with MacNativeGames still require acceptance testing.

The older complete-data candidate is `Games/dist/TOTK-Android-HDR-S8Elite/`:
its APK predates the current rendering fix and must not be treated as final.
Current device candidate: `Games/build/android-totk/TOTK-compat-17.apk`.
The older folder contains APK, complete private
RomFS/data, rewritten modules, 28,669 Vulkan shaders, installer, configuration
tool, diagnostics, validation records and source patch. It is about 18.24 GB.
Game-derived files and signing keys are outside this source repository.

## Implemented paths

- Exact TOTK 1.4.3 build gate and original-instruction checks for 960x540 scene
  rendering under a 1280x720 handheld canvas. Preserve upstream frame-step,
  movie cap, menu timing and SDK memory patches.
- Authenticated compose/post shader patches using the PR's scene HDR math;
  FP16 companion textures, RGB-only sampling/alpha blend semantics, guest-format
  mirrors and exact final-copy capture restricted to registered window textures.
- HDR10 surface negotiation, Android HDR window mode, linear touch-UI composition,
  BT.2020/PQ presentation, display-reported peak with explicit calibration overrides.
  Pause-menu HDR/SDR toggle and grading through `configure.py`.
- Large CPU-backed texture mip reduction with full-size restoration for render,
  storage, copy and readback uses; fence-deferred replica eviction; low-memory
  callback; empty allocation-block release and bounded retained upload scratch.
- Original MacNativeGames 200 Hz motion fusion fed by Android phone sensors,
  paused in background/menu and when a controller is attached.
- Existing Vulkan pipeline cache, Android input/haptics/lifecycle/ADPF paths.
- Full shader package generation with strict missing-output/unknown-binding checks,
  storage-image capability repair, and the exact TOTK visibility-counter lowering.
  Shader words use a private file mapping rather than an additional persistent
  heap copy per loaded shader.

The backend is nx2android at `e490097eb247b1bb6a2d9952f754cd0f070c86e6`, with
`patches/nx2android-totk-mobile-hdr.patch`. The old
`nx2android-external-profiles.patch` is superseded by that full patch; do not apply
both. `backend-source-lock.json` pins every changed source file. The full patch
has been replayed against pristine pinned files and all 24 hashes matched.
MacNativeGames baseline: `b500388`. NDK r27c, arm64 Android API 31, 16 KiB ELF alignment.

## Validation completed locally

- Release runtime: 139 sources, zero compilation failures; link and strip succeed.
- APK v2 signature validates, Android manifest decodes, packaged library matches
  its recorded release build. The latest diagnostic APK is installed on the
  Xiaomi 24129PN74C / Adreno 830; final release packaging remains pending.
- All 28,669 SPIR-V modules and reflection envelopes validate, zero failures.
- All 304,243 delivered RomFS files compared byte-for-byte to the indexed source;
  original image SHA-256 checked first.
- Ten regression tests pass with no skips, including the actual rewritten main,
  production vertex-interface conversion plus SPIR-V validation, and conditional
  clear/timestamp lifecycle semantics.
- HDR math parity: 1,040 input cases, maximum absolute PQ error 7.09295273e-6,
  comparing the Android SPIR-V cross-compiled to Metal against original PR MSL
  on the Mac GPU. This does not test Adreno, game render passes, or the panel.
- Motion fusion test: 200 Hz history, angular units, orthonormal attitude,
  pause/resume and axis validation. Physical sensor mapping remains to be tested.

## Target-device rendering evidence (2026-10-28)

- Root cause: Android ignored `OP_RENDER_COND` and timestamp reports wrote time
  into the counter field. TOTK's conditional clears consequently erased tile
  lighting and scene accumulation. Ported the existing MIT native semantics;
  diag.16 restored the title stone-wall background under original SDR shaders.
- diag.17 keeps that background with HDR10 presentation and both mobile texture
  options enabled, and renders the existing underground save. CPU-authored BC4
  ReadTexels now reads guest storage before upload, as the Metal backend does.
- HDR FP16 scene and final canvas have finite channels up to 6.832, rather than a
  0..1 SDR clamp. HDR10 negotiation and authenticated scene compose are logged.
  A screenshot is not a measurement of the panel's physical peak luminance.
- Khronos core and synchronization validation report no errors in the captured
  diag.17 title and underground run. Unused fragment-output warnings remain for
  draws without color attachments. The earlier attachment usage, vertex type,
  present clear/blit and overlapping uniform-copy errors were corrected.
- Performance is not accepted: validation enabled measured about 14 fps at title
  and 8 fps underground. Without validation, the stationary underground run
  measured frame p50 53.34 ms / GPU p50 48.88 ms (about 19 fps); no 30/60 fps
  gameplay claim is made.
- Evidence: `Games/build/android-totk/conditional16/`, `hdr17/`, `normal17/`.

## Unified installation and acceptance

From the delivered package:

```sh
python3 install.py --launch
# After one combined gameplay/input/HDR/resume/sustained-run test:
python3 install.py --collect
```

The installer checks critical package hashes, runs the Adreno 830 compute probe,
installs without uninstalling, and resumably transfers data. Existing settings
and saves remain. It requires Python 3 and Android platform-tools; either USB or
an already paired ADB wireless connection is usable. No automatic phone pairing.

`configure.py` lists supported HDR grading and mobile settings. For example:

```sh
python3 configure.py peak_nits=auto paper_white_nits=200
python3 configure.py exposure=0.5 texture_budget_mb=768
```

Reinstall/update data and restart to apply. The application remains in handheld
mode because the render patch compensates for that specific canvas. The surface
stays HDR-capable while the scene toggle is off, allowing SDR content to be
composed at paper white without destroying the swapchain mid-frame.

## Delayed launch into an existing save

Use the generic ADB launcher instead of checking an image between menu presses:

```sh
python3 games/totk/android/tools/launch_save.py --serial 4c030f7e
```

It force-stops and starts the app, waits 30 seconds, then sends three Nintendo A
confirmations (Android right face button / keycode 97), 2 seconds apart, and
waits 30 seconds for loading. Each key is held for 500 ms so polling cannot miss
an instantaneous injected tap. The script takes no screenshots.

Override `--boot-delay`, `--press-delay`, `--load-delay`, `--presses`, `--keycode`,
`--package` and `--activity` for another device/game; `--no-launch` resumes the
sequence from an already prepared screen. `--dry-run` prints the plan and
`--report <path.json>` records command timings. A failed ADB command stops the
remaining sequence. Completion reports input delivery, not rendering acceptance.
The complete package includes the same tool as `launch_save.py`.

## Reproduction tools

- `prepare_profile.py`: isolated profile and handheld patches. After shader scan,
  its manual fact keeps the visibility shader's audited ballot shape.
- `unpack_romfs.py`: indexed image to file tree with safe path/range checks.
- Upstream `shader_split.py`: generate private shader map/facts/package.
- Upstream patched `shader_vk.py --strict --hdr-patcher ... --spirv-cross ...
  --glslc ...`: full Vulkan bundle; requires project-local .NET 10 translator.
- `validate_bundle.py`: every module checked with NDK `spirv-val`.
- `build.py`: exact source-lock verification, host and independent HDR probe.
- `package.py`: assemble validated shaders, modules, RomFS, runtime and tools.
- `verify_data.py`: compare delivered game assets to authenticated source bytes.
- `snapshot_backend.py`: preserve dependency changes as a source patch.

The private work folder used locally is `Games/inputs/totk-android-work`;
logs and local reports are under `Games/build/logs` and `Games/build/android-totk`.

## Remaining limits

The latest diagnostic candidate boots and renders the title and underground
scene. Resource retirement during sustained play, texture-alias edge cases,
physical gyro axes, panel peak calibration, and sustained performance still need
acceptance testing. All original TOTK graphics fixes have not been demonstrated
equivalent across every gameplay scene.
Apple MetalFX paths are not implemented on Android. The native game's EASU path
is retained; this is not a claim of Vulkan equivalents for Apple frame generation
or temporal upscaling. Bluetooth-controller gyro has not been added; phone gyro
is used only for touch play.

The renderer inherited an alias diagnostic that can report stale reads across
different texture descriptions. Whether TOTK encounters such cases must be
established on device; no correctness claim is made for unobserved alias paths.

Sources: https://docs.vulkan.org/refpages/latest/refpages/source/VkColorSpaceKHR.html
and https://developer.android.com/reference/android/view/Window#setColorMode(int).
RenoDX attribution remains in `../third_party/d2r_gfx/gfx/nvn/LICENSE.renodx`,
also included in the package. Imported motion code retains MacNativeGames' MIT notice.
