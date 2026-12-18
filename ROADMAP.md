# ESP_Record — Development Roadmap

## Prerequisite

Root `AGENTS.md` must exist before starting this roadmap.

---

## PHASE 0 — Development Baseline

**Purpose:** Establish a reproducible development environment and verification baseline.

**Tasks:**

- Verify repository state and identify actual build commands.
- Identify all test commands and verify existing test coverage.
- Inspect Arduino compilation checks and PlatformIO environments.
- Identify hardware-validation limitations.
- Document development commands.

**Acceptance criteria:**

- Development commands are documented.
- Baseline test results are recorded.
- Existing architecture is understood.
- No user modifications are overwritten.

---

## PHASE 1 — Recording Engine Reliability

**Purpose:** Ensure that recording operations are reliable under both normal and failure conditions.

**Review topics:**

- Recording resource lifecycle.
- FullBuffer allocation and capture.
- Streaming capture.
- Storage mount/unmount handling.
- Writer creation and destruction.
- WAV finalization and integrity.
- Partial write handling.
- Truncated recording behaviour (acceptTruncatedClip).
- Label validation and filename generation.
- Error recovery paths.
- Recording status reporting.

**IMPORTANT:** The latest audit confirms that `StorageMountGuard` and writer lifecycle tests have already been introduced. Verify the current implementation before creating work items. Do not recreate already implemented fixes.

**Known configuration discrepancy:**

- `RecorderConfig` constructor: `rightShift(14)`.
- `.env.example`: `PCM_RIGHT_SHIFT=15`.

Determine the intended default through actual project evidence. Do not modify microphone gain without establishing the intended behaviour and preserving reference-board audio quality.

**Acceptance criteria:**

- Resource lifecycle invariants hold.
- Failure paths are tested.
- Existing recording functionality remains intact.
- Configuration discrepancies are resolved or explicitly documented.

---

## PHASE 2 — Audio Quality and Diagnostics

**Purpose:** Provide consistent, technically valid audio datasets.

**Review topics:**

- INMP441 acquisition.
- I2S channel selection.
- Sample conversion and right-shift alignment.
- PCM clipping detection.
- DC offset measurements.
- Peak and RMS measurements.
- Sample rate accuracy.
- Recording duration accuracy.
- WAV integrity (header consistency, payload size).

**Acceptance criteria:**

- Audio conversion behaviour has regression tests.
- WAV integrity is validated.
- Diagnostic tooling reports actionable errors.
- Hardware-specific observations remain documented.

---

## PHASE 3 — Edge Impulse Dataset Preparation

**Purpose:** Make the recordings directly usable as an Edge Impulse dataset.

**Develop host-side utility:** `tools/prepare_edge_impulse_dataset.py`

**Required functionality:**

- Discover recordings on microSD.
- Recover labels from filenames (`<label>.<NNN>.wav`).
- Validate WAV files using `tools/analyze_wav.py` logic.
- Detect invalid recordings.
- Generate an Edge Impulse-compatible `info.labels` file.
- Prepare a separate dataset directory.
- Preserve original recordings (read-only export).
- Provide a clear export report.

**Verify the `info.labels` format** against current official Edge Impulse documentation and uploader behaviour.

**Consider recording-session provenance** when assigning training and testing categories.

**Acceptance criteria:**

- Dataset export is repeatable.
- Metadata is validated.
- Original recordings remain untouched.
- Automated tests cover valid and invalid recordings.
- The prepared dataset can be uploaded through the supported Edge Impulse workflow.

---

## PHASE 4 — Board Compatibility

**Purpose:** Systematically improve support for ESP-based development boards.

**Priority order:**

1. AI-Thinker ESP32-CAM (reference profile).
2. Generic ESP32 DevKit.
3. ESP32-S3.

**Separately investigate:**

- ESP32-C3.
- ESP32-S2.
- ESP32-C6.

**Review topics:**

- Board profiles and pin mappings.
- I2S implementation compatibility (Legacy vs ESP_I2S.h).
- PDM support availability and limitations.
- GPIO validation and conflict detection.
- LED configuration and behaviour.
- SD interface selection (SdMmcStorage vs SpiSdStorage).
- Memory requirements and PSRAM availability.
- Peripheral conflicts (e.g., GPIO14/15 vs SD_MMC on ESP32-CAM).
- Platform compatibility (Arduino-ESP32 2.x vs 3.x).

**Maintain explicit pin mappings.** Do not claim new hardware support based only on compilation.

**Acceptance criteria:**

- Profiles are documented with explicit pin mappings.
- Compile coverage is accurate and honest.
- Pin conflicts are detectable from the profiles.
- Hardware test procedures are available or documented.
- Verification status is honest (no unverified "hardware verified" claims).

---

## PHASE 5 — Recording Usability

**Purpose:** Improve the practical experience of collecting labelled datasets.

**Evaluate existing functionality before implementing changes.**

**Consider topics:**

- Label selection UX.
- Recording controls (RECORD/SAVE/DISCARD).
- Status indication (LED, serial output).
- Error messages and clarity.
- Recording management (pending clips, retry behaviour).
- Dataset collection workflow (from record to upload).

**Preserve the current serial command interface.** Avoid unnecessary dependencies, wireless functionality and cloud integrations.

**Only implement improvements** that provide measurable usability benefits.

---

## PHASE 6 — Integration and Release Readiness

**Purpose:** Establish a stable release candidate.

**Execute the complete repository test and build matrix:**

- Native C++ host tests (`g++ -Wall -Wextra -Werror`).
- Python unit tests (`test_*.py`).
- Configuration generation (`tools/analyze_wav.py`, `tools/gen_config.py`).
- WAV validation.
- Arduino compilation (matrix from `.github/workflows/tests.yml`).
- PlatformIO environments (`platformio.ini`).
- CI consistency (GitHub Actions).
- Documentation review.
- Hardware support matrix accuracy.
- Dataset preparation workflow validation.

**Resolve regressions and update release documentation.**

**Acceptance criteria:**

- All applicable automated tests pass.
- Build results are recorded and consistent.
- No unexplained regression remains.
- Known limitations are explicitly documented.
- Outstanding physical hardware validation is listed.

---