# ESP_Record — Persistent Engineering Instructions

**Agent:** Build

**Repository:** ESP_Record

---

## 1. Project identity

**Project:** ESP_Record

**Purpose:**

ESP_Record is a modular ESP-based audio dataset recorder. It records labelled audio using supported digital microphones and stores valid WAV recordings on microSD. Its primary integration target is Edge Impulse.

The firmware operates independently without requiring Wi-Fi, cloud connectivity or Edge Impulse credentials. Edge Impulse integration remains host-side.

**Primary objectives:**

- Reliable audio acquisition.
- Accurate PCM conversion.
- Consistent WAV generation.
- Labelled dataset collection.
- Hardware portability.
- Memory-aware recording.
- Reliable storage operations.
- Automated testing.
- Straightforward Edge Impulse integration.

---

## 2. Existing architecture — Preserve it

The current architecture is intentional. Do not rebuild or reorganise it.

### Portable recording core

- `src/RecorderController.*` — Board-agnostic sequencing: capture, statistics, byte-exact save.
- `src/RecorderTypes.*` — Status enum, SampleSlot, CaptureStrategy, RecorderConfig, StreamLayout, SourceOutput.
- `src/AudioDatasetRecorder.*` — Umbrella header; AudioStats, PcmConvert, WavWriter, Labels interfaces.
- `src/CommandConsole.*` — Line protocol: RECORD, SAVE, DISCARD, LIST, STATUS, HELP.
- `src/Labels.*` — Label validation, sanitisation, filename generation (`<label>.<NNN>.wav`).
- `src/WavWriter.*` — Canonical 44-byte RIFF/WAVE PCM header writer; WAV inspection.
- `src/PcmConvert.*` — I2S word to PCM16 conversion; right-shift alignment; attenuation.
- `src/AudioStats.*` — Running audio measurements (peak, RMS, clipped samples, DC offset, mean).
- `src/Services.*` — IClock, IAllocator, ILogger interfaces; NullLogger, BumpAllocator, SystemAllocator.

### Interfaces

- `src/IAudioSource.h` — begin()/readWords()/end(); outputFormat(); layout().
- `src/IStorageBackend.h` — begin()/end()/createWriter()/listDir()/fileSize()/remove()/exists().
- `src/IIndicator.h` — setRecording()/setSuccess()/allOff()/setError().

### Hardware-specific adapters

- `src/adapters/` — The ONLY code that knows a chip exists.
  - `LegacyI2sAudioSource` — core 2.x, driver/i2s.h.
  - `EspI2sAudioSource` — core 3.x, ESP_I2S.h, 32-bit slots.
  - `PdmI2sAudioSource` — core 3.x, PDM RX on I2S port 0.
  - `SdMmcStorage` / `SpiSdStorage` — Storage buses.
  - `GpioIndicator` — Status LED.
  - `ArduinoEnvironment` — millis, Serial, PSRAM-first allocator.

### Board profiles

- `src/profiles/BoardProfiles.*` — Named pin maps (documentation + defaults).
  - `kAiThinkerEsp32CamInmp441` — The reference profile.
  - `kGenericEsp32DevKit` — Generic ESP32 dev board defaults.
  - `kGenericEsp32S3` — Generic ESP32-S3 defaults.
  - `kGenericEsp32C3` — Single I2S controller; use I2S_NUM_0 only.
  - `kGenericEsp32S2` — Generic ESP32-S2 defaults.
  - `kGenericEsp32S3Pdm` — PDM microphone map for ESP32-S3.

### Supporting components

- `examples/` — Board-specific example sketches.
- `tests/` — Native C++ unit tests, Python tests, configuration tests.
- `tools/` — WAV analysis, config generation, and Edge Impulse dataset preparation utilities.
- `docs/` — Architecture, hardware, audio quality, Edge Impulse, troubleshooting, support matrix.

**Preserve the separation between portable functionality and hardware-specific implementations.**

Do not introduce duplicate recording engines or unnecessarily couple portable code to ESP-IDF-specific functionality.

Prefer extending existing abstractions over introducing parallel implementations.

Architectural changes are allowed when technically justified, but must preserve existing functionality and include appropriate regression tests.

---

## 3. Hardware support and constraints

| Board | Verification status |
|---|---|
| AI-Thinker ESP32-CAM + INMP441 | **Hardware verified** (reference board) |
| Generic ESP32 DevKit | Compile tested |
| ESP32-S3 | Compile tested |
| ESP32-C3 | Adapter compile tested; no runnable sketch |
| ESP32-S2 | Adapter compile tested; no runnable sketch |
| ESP32-C6 | Adapter compile tested; no runnable sketch |

### Reference configuration

- AI-Thinker ESP32-CAM.
- Original ESP32, ESP32-D0WDQ6-V3, revision 3.1.
- INMP441 microphone.
- Arduino-ESP32 2.0.14.
- SD_MMC, 1-bit mode.
- 16 kHz mono PCM16.

### Critical hardware constraints (read before changing anything)

1. **ESP32-CAM microphone GPIO14 and GPIO15 overlap with SD_MMC pins.** The reference configuration therefore uses `CaptureStrategy::FullBuffer` — I2S is released before the card is mounted. Do not change this pin assignment without demonstrating a hardware reason and evaluating boot implications.

2. **GPIO12 is a classic ESP32 strapping pin.** Different cards, pull-ups, modules and reset conditions may affect boot. If the board stops booting, disconnect the microphone DOUT wire while powered off, then reassess the pin profile. GPIO32 is not broken out on user modules and should not be assumed available.

3. **GPIO4 serves as the ESP32-CAM flash LED and SD_D1.** The example only toggles GPIO4 while SD_MMC is unmounted and uses one-bit SD mode when saving. Do not switch to four-bit SD mode without redesigning the pin/LED arrangement.

4. **Original ESP32 I2S hardware has a mono 16-bit receive FIFO limitation.** Every I2S adapter here is therefore configured for **32-bit slots** and converts afterwards. Do not "optimise" an adapter to 16-bit mono on ESP32 HW v1 — this is a hardware defect, not a missed optimisation.

5. **PDM receive exists only on I2S port 0**, and the PDM data width is fixed at 16 bits. `PdmI2sAudioSource` reflects both limits.

6. **ESP32-C3, S2 and C6 have one I2S controller**, so there is no second port for concurrent capture. Do not infer generic ESP32 capabilities onto these chips.

7. **SD_MMC is not universally available**, and on the ESP32-CAM its pins overlap the microphone's. This is the reason `CaptureStrategy::FullBuffer` exists.

### Never mark a board as hardware verified without physical test evidence.

Do not introduce universal GPIO assignments.

---

## 4. Audio and WAV invariants

These are critical project invariants that must be preserved.

### I2S acquisition

Preserve the existing:

- Legacy I2S adapter (Arduino-ESP32 2.x, driver/i2s.h).
- Arduino-ESP32 3.x I2S adapter (ESP_I2S.h, 32-bit slots).
- PDM adapter where supported (I2S port 0 only, 16-bit data width).
- Required 32-bit acquisition slots (avoid ESP32 HW v1 FIFO defect).
- Microphone channel selection (Left/Right/Both slots).
- Configurable PCM right-shift (per-microphone/per-board calibration).
- Correct handling of `SourceOutput::Pcm16` (already converted; core must not shift again).

Do not apply a second PCM shift to samples already provided as PCM16.

Do not change sample-conversion assumptions without evidence.

### PCM conversion

Preserve:

- Signed PCM conversion.
- Correct arithmetic shifting (rightShift describes alignment between raw word and PCM16; smaller shift = more gain; values above 31 are clamped).
- Saturation rather than integer wrapping (a wrapped sample is an audible click; a saturated one is merely loud).
- Correct channel handling (wordsPerFrame = 1 when driver already selected the slot; 2 for interleaved left/right).
- Existing microphone-specific conversion configuration.

### WAV generation

The project must continue producing canonical 44-byte RIFF/WAVE PCM headers.

Maintain consistency between:

- Audio format (PCM).
- Sample rate (e.g., 16000 Hz).
- Channel count (1 or 2).
- Bit depth (16).
- Byte rate (sampleRate * channels * 2).
- Block alignment (channels * 2).
- Frame count (per-channel frame count).
- Payload size (frames * channels * 2).
- Actual on-disk file size (44 + payload).

Never introduce a nonstandard WAV format without a demonstrated requirement.

---

## 5. Recording strategies

Maintain both existing recording strategies.

### FullBuffer

- Allocate memory for the complete PCM payload (PSRAM preferred).
- Capture audio before mounting conflicting storage peripherals.
- Release audio resources.
- Mount storage and save the completed recording.
- Preserve retry behaviour when saving fails.

**Key invariant:** A reset or power loss between `RECORD` and `SAVE` loses the clip: RAM does not survive it. This is inherent to the strategy, not a defect.

### Streaming

- Mount storage before capturing audio.
- Create the WAV file and write samples progressively.
- Minimise RAM consumption (one DMA block ~1 KB).
- Require compatible microphone and storage pin assignments (pins must be disjoint).

Do not silently switch strategies if the selected hardware has peripheral GPIO conflicts.

Always calculate recording memory requirements and handle insufficient memory safely.

Never assume every ESP32 board has the same PSRAM availability or heap capacity.

---

## 6. Resource management and established fixes

Preserve the existing resource-management mechanisms. The audit confirmed that `StorageMountGuard` has been introduced for storage cleanup and that writer lifecycle tests have been updated.

Maintain these invariants:

1. Audio peripherals are released on **every** exit path from `record()`.
2. `allOff()` is called on every exit path, including a failed `begin()`.
3. Successfully mounted storage is unmounted **exactly once**.
4. Writers have clear ownership and destruction semantics; the controller always deletes the writer, including on failure paths.
5. Writers are not accidentally closed multiple times.
6. Failed saves do not leave partial WAV files appearing complete — the partial file is deleted.
7. Failed FullBuffer saves preserve pending recordings in RAM for retry where supported.
8. Short captures follow the configured truncation policy (`acceptTruncatedClip`).

The following existing test patterns must be preserved:

- `checkWriterLifecycle()` — verifies every writer is created, closed, and destroyed exactly once.
- `checkUnmountedOnce()` — verifies storage is mounted once and unmounted once.

The filesystem writer must report actual accepted write lengths.

The controller must check byte counts rather than trusting status codes alone.

Extend existing tests when required. Do not replace already-working cleanup mechanisms with alternative designs without a demonstrated technical reason.

---

## 7. Labels and filenames

Preserve the current filename grammar:

`<label>.<NNN>.wav`

Examples:

- `noise.001.wav`
- `noise.002.wav`
- `hey_hotpin.001.wav`

The existing parser enforces:

- Valid supported label characters (a-z, A-Z, 0-9, _, -).
- Rejects dots and path separators in labels (prevents path traversal).
- Enforces the expected numeric index format (3 digits minimum, 4 digits once past 999).
- Prevents path traversal by construction (labels never contain `.`).
- Preserves valid label spelling.

Do not unnecessarily rewrite `parseClipName()`.

Any future label-format changes must maintain backward compatibility or explicitly document migration requirements.

---

## 8. Configuration management

The existing configuration workflow consists of:

- `.env.example`
- `tools/gen_config.py`
- `src/profiles/BoardProfiles.*`
- `platformio.ini`

Preserve this workflow.

Keep GPIO assignments and recording parameters configurable.

Avoid scattered hardcoded values.

Validate incompatible board, audio and storage configurations.

### Configuration alignment

The `rightShift` parameter in `RecorderConfig` defaults to `15`, matching `.env.example`. This value was determined through measured testing on the reference AI-Thinker ESP32-CAM + INMP441 setup, where shift 15 (+6 dB) produced appropriate audio levels for both quiet and loud recordings.

**Note:** The `rightShift` value is a per-microphone/per-board calibration parameter. The configured value of 15 works for the INMP441 on ESP32-CAM. Other microphone configurations may require adjustment based on their data alignment characteristics.

---

## 9. Edge Impulse integration

ESP_Record currently produces standalone WAV recordings with labels embedded in filenames (`<label>.<NNN>.wav`). The intended workflow is entirely host-side.

### Workflow

1. Record audio using the ESP development board.
2. Transfer recordings from microSD to the host computer.
3. Validate WAV files using `python tools/analyze_wav.py <file.wav>`.
4. Prepare dataset metadata on the host computer.
5. Upload the dataset through Edge Impulse's existing uploader.
6. Split long recordings where appropriate using Edge Impulse Studio's "Split sample" action.
7. Verify labels and training/testing categories.

### info.labels manifest structure (verify against current Edge Impulse uploader before assuming validity)

The current implementation in `tools/prepare_edge_impulse_dataset.py` generates this structure:

```json
{
  "version": 1,
  "files": [
    {
      "path": "/noise.001.wav",
      "name": "noise.001",
      "category": "testing",
      "label": {
        "type": "label",
        "label": "noise"
      },
      "metadata": {
        "validation": "passed",
        "sample_rate": 16000,
        "channels": 1
      }
    }
  ]
}
```

**Fields:**
- `version`: The schema version (currently 1)
- `files`: Array of file entries
  - `path`: Full or relative path to the WAV file
  - `name`: Filename stem (from the WAV filename)
  - `category`: `"training"` or `"testing"` based on label (noise/unknown → testing, others → training)
  - `label`: Object with `type: "label"` and `label: "<label_name>"`
  - `metadata` (optional): Validation status and audio properties for valid recordings

**Before implementing a host-side utility:**

- Verify the exact schema using current official Edge Impulse documentation and uploader behaviour.
- Do not invent undocumented schema fields.
- Prefer session-aware dataset splitting to prevent related recordings leaking between training and testing sets.

### What MUST NOT be done

- Do not add API clients, cloud networking or credentials to embedded firmware.
- Do not implement firmware-side cloud connectivity.
- Do not assume the above `info.labels` structure is complete or up-to-date; verify against the current Edge Impulse uploader before use.

---

## 10. Testing and build verification

Preserve the existing testing architecture.

### Known Python test command

```bash
PYTHONDONTWRITEBYTECODE=1 python -m unittest discover -s tests -p "test_*.py" -v
```

### Known Python syntax check

```bash
python -m py_compile tools/analyze_wav.py tools/gen_config.py tools/prepare_edge_impulse_dataset.py
```

### Known native C++ test command (Linux / WSL / Git Bash)

```bash
mkdir -p build
g++ -std=c++17 -Wall -Wextra -Werror \
  -I tests/native_stubs -I tests -I src \
  $(find src -name '*.cpp' | sort) \
  tests/test_core.cpp \
  tests/test_controller.cpp \
  tests/test_console.cpp \
  tests/test_main.cpp \
  -o build/test_adr
./build/test_adr
```

*On Windows, run from WSL/Git Bash with a C++17 compiler, or use PlatformIO. If using MSVC instead of `g++`, report this; do not claim the CI command passed.*

### Known PlatformIO compile gate

```bash
pio run
pio run -e esp32cam_core2
pio run -e esp32_s3_core3
```

The full local matrix in `platformio.ini` also includes `esp32dev_core2`, `esp32dev_core3`, `esp32_c3_core3`, `esp32_s2_core3`, and `esp32_c6_core3`.

### GitHub Actions CI matrix

The matrix in `.github/workflows/tests.yml` uses Arduino-ESP32 2.0.14 and 3.0.2. Example entries verify board/core/sketch combinations.

### Rules

- Never delete existing tests to obtain a passing build.
- Never weaken existing assertions.
- Add regression tests for functional changes.
- Test failure paths as well as success paths.
- Preserve `-Wall -Wextra -Werror` host compilation.
- Do not claim unexecuted tests have passed.
- Do not represent compilation as hardware testing.

---

## 11. Autonomous development policy

The user intends to develop ESP_Record through multiple phases with minimal intervention.

OpenCode should behave as an autonomous engineering agent within the approved project scope.

For ordinary development work:

1. Inspect the existing implementation.
2. Identify the next incomplete roadmap task.
3. Understand expected behaviour.
4. Make a conservative engineering decision.
5. Add or update tests.
6. Implement the change.
7. Run verification.
8. Fix implementation-related failures.
9. Review the diff.
10. Update documentation and progress.

Prefer reversible decisions that preserve the existing architecture.

Record significant decisions and technical reasoning in project documentation.

Maintain progress so development can resume after interrupted sessions.

Pause only when genuinely necessary, including:

- Physical hardware testing.
- Microphone or SD-card wiring.
- Firmware flashing.
- Missing external credentials.
- Irreversible operations.
- Materially ambiguous requirements that cannot be resolved from existing documentation.

When a human action is necessary, document:

- What is blocked.
- Why it requires the user.
- Exact instructions or commands.
- What can continue independently.

Do not fabricate hardware validation.

---

## 12. Git and data safety

Preserve existing user work and data.

Never:

- Run `git reset --hard`.
- Run `git clean`.
- Discard uncommitted user changes.
- Force-push.
- Push to remote repositories without authorization.
- Delete existing recordings or datasets.
- Overwrite user-created configuration without authorization.
- Perform destructive maintenance operations automatically.

Do not commit or push unless explicitly requested.

---

## 13. Development reporting

At the completion of each meaningful milestone, record:

- Current phase.
- Completed tasks.
- Files changed.
- Tests executed.
- Test results.
- Build results.
- Hardware verification status.
- Remaining problems.
- Next planned task.

Keep the reports factual and actionable.

When a project roadmap and progress file exist, treat them as the source of truth for autonomous continuation.

Do not invent completed work.

---

## 14. Scope and modification policy

This section distinguishes between the initial instruction-file establishment and subsequent autonomous development.

### 14a. Initial instruction-file establishment (completed)

When `AGENTS.md` was first created, that file was the sole deliverable. No application source, test, tool, or configuration files were to be modified during that task. That task is now complete.

### 14b. Subsequent autonomous roadmap development

The `esp-record-developer` agent **is permitted** to modify the following as required by the approved roadmap:

- `src/` application source files.
- `examples/` board-specific sketches.
- `tests/` unit tests, fakes, and compile-check files.
- `tools/` host-side utilities.
- `platformio.ini` and `.env.example` (for configuration alignment, not dependency bumps).
- `docs/` project documentation.
- `PROGRESS.md`, `DECISIONS.md`, `ROADMAP.md`.

**What remains prohibited at all times:**

- Modifying existing recording datasets or WAV files.
- Modifying hardware configurations without a demonstrated technical reason.
- Changing dependency or platform versions in `platformio.ini` or `library_deps`.
- Adding API clients, cloud networking or credentials to embedded firmware.
- Introducing a nonstandard WAV format without a demonstrated requirement.
- Rebuilding or reorganising the existing architecture (see Section 2).
- Removing, weakening, or replacing already-working resource-management mechanisms (see Section 6).

All modifications must preserve the architectural invariants, resource-lifecycle invariants, audio invariants, and label-grammar invariants documented in Sections 4–8.

Roadmap phases define what to build; this file defines what must not be broken.

---

## 15. Completion criteria

After establishing this `AGENTS.md` (completed):

1. Re-read the resulting file.
2. Check for contradictions with existing project documentation.
3. Confirm that all important architectural invariants are represented.
4. Confirm that autonomous development expectations are documented.
5. Confirm that no application source files were modified during the establishment task.
6. Report the final file location and a brief summary.

This `AGENTS.md` serves as the permanent engineering instruction set for subsequent ESP_Record development.

For subsequent roadmap phases (0–6), completion is governed by the acceptance criteria in `ROADMAP.md` and tracked in `PROGRESS.md`. The criteria above apply only to the original file-establishment task, which is complete.

---