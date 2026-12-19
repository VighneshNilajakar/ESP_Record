# ESP_Record — Engineering Decision Log

## Existing architectural decisions (from repository audit)

### Decision: I2S 32-bit slot requirement
- **Date:** Pre-dating this orchestration setup
- **Context:** Original ESP32 has an I2S hardware v1 FIFO defect with 16-bit mono receive. The FIFO packing scrambles 8-bit and 16-bit mono receive data.
- **Problem:** 16-bit mono receive data is unreliable on ESP32 HW v1.
- **Chosen approach:** All I2S adapters are configured for 32-bit slots and convert afterwards. The core applies the configured right shift as the single place where alignment is decided.
- **Alternatives considered:** Optimising an adapter to 16-bit mono on ESP32 HW v1.
- **Technical reason:** Would data corruption and unreliable audio; the 32-bit slot approach is the established fix.
- **Files affected:** `src/adapters/LegacyI2sAudioSource.cpp`, `src/adapters/EspI2sAudioSource.cpp`, `src/RecorderTypes.h` (SourceOutput enum, StreamLayout struct).
- **Compatibility implications:** Any adapter changing to 16-bit mono would need evidence of safe behaviour on ESP32 HW v1.

### Decision: CaptureStrategy::FullBuffer for ESP32-CAM
- **Date:** Pre-dating this orchestration setup
- **Context:** AI-Thinker ESP32-CAM uses I2S BCLK=14, WS=15, DOUT=12. These pins overlap with SD_MMC pins (GPIO14/15 shared).
- **Problem:** Storage cannot be mounted while the audio peripheral owns those pins.
- **Chosen approach:** `CaptureStrategy::FullBuffer` — allocate the whole PCM payload, capture audio, release the audio peripheral, then mount storage and write.
- **Alternatives considered:** Streaming capture (requires disjoint microphone and storage pins); mounting card while I2S runs.
- **Technical reason:** FullBuffer is the only strategy that works with the pin conflict on ESP32-CAM; Streaming would corrupt capture or storage.
- **Files affected:** `src/profiles/BoardProfiles.h` (kAiThinkerEsp32CamInmp441 pin map), `src/RecorderTypes.h` (CaptureStrategy enum), `src/RecorderController.cpp` (record()/savePending() sequencing).
- **Compatibility implications:** Any board with shared mic/storage pins must use FullBuffer; Streaming is only for boards with disjoint pins.

### Decision: rightShift as per-microphone/per-board calibration
- **Date:** Pre-dating this orchestration setup
- **Context:** The rightShift field in RecorderConfig describes the alignment between the raw I2S word and PCM16. Smaller shift = more gain. On the reference INMP441 board, the exact 24-to-16 reduction is 16, but the sketch ships 15 (+6 dB) because measured levels were quiet.
- **Problem:** A universal constant does not exist; the correct shift depends on microphone data alignment, I2S driver conversion behaviour, valid sample bits, and channel slot.
- **Chosen approach:** rightShift is a configurable parameter in RecorderConfig, defaulting to 15 in the constructor and overridable via .env.example (PCM_RIGHT_SHIFT=15). The value is not a universal constant; it must be determined for each microphone/board combination.
- **Alternatives considered:** Fixed universal shift of 14; auto-calibration at runtime.
- **Technical reason:** Shifting a already-converted signal (SourceOutput::Pcm16) would halve or quarter the signal; the core branches on SourceOutput to avoid double-shifting.
- **Files affected:** `src/RecorderTypes.h` (RecorderConfig struct, rightShift field), `.env.example` (PCM_RIGHT_SHIFT=15), `tools/gen_config.py` (config generation).
- **Compatibility implications:** The discrepancy between constructor default and .env.example has been resolved. The intended default is 15 as documented in .env.example. Boards that previously used the 14 default should verify audio levels and adjust if needed.

### Decision: Canonical 44-byte RIFF/WAVE PCM header
- **Date:** Pre-dating this orchestration setup
- **Context:** WAV files must be self-consistent: header frame count, payload length, bytes written, and on-disk size must agree.
- **Problem:** A nonstandard WAV format would be incompatible with Edge Impulse and other tools.
- **Chosen approach:** The project produces canonical 44-byte RIFF/WAVE PCM16 little-endian headers with consistent fields: audio format (PCM), sample rate, channel count, bit depth (16), byte rate, block alignment, frame count, payload size, and actual on-disk size.
- **Alternatives considered:** RF64 for large files; nonstandard headers.
- **Technical reason:** Edge Impulse uploader and `tools/analyze_wav.py` expect the canonical format; deviations cause import failures.
- **Files affected:** `src/WavWriter.h`, `src/WavWriter.cpp`, `src/PcmConvert.h`, `src/RecorderController.cpp` (writeClipTo, finishStreaming), `tools/analyze_wav.py`.
- **Compatibility implications:** WAV files produced must maintain canonical format for compatibility.

### Decision: Label filename grammar: `<label>.<NNN>.wav`
- **Date:** Pre-dating this orchestration setup
- **Context:** Filenames encode the label and sequential index for each recording.
- **Problem:** Labels with "." characters could enable path traversal; index wrap-around at 9999 could cause collisions.
- **Chosen approach:** Labels must be 1-24 characters of `[A-Za-z0-9_-]` (no dots). Index is 3 digits minimum, 4 digits once past 999. Filenames follow `<label>.<NNN>.wav` pattern. The parser `parseClipName()` rejects labels with "." characters and enforces the digit format.
- **Alternatives considered:** Longer index ranges; different filename patterns.
- **Technical reason:** Prevents path traversal by construction; maintains backward compatibility with existing recordings; Edge Impulse infers label from filename prefix.
- **Files affected:** `src/Labels.h`, `src/Labels.cpp` (isValidLabel, parseClipName, buildClipPath, sanitizeLabel), `src/RecorderController.cpp` (nextClipIndex), `src/CommandConsole.cpp` (handleLine).
- **Compatibility implications:** Any future label-format changes must maintain backward compatibility or explicitly document migration requirements.

### Decision: Phase 3 Edge Impulse dataset preparation approach
- **Date:** 2026-12-18
- **Context:** Phase 3 of the roadmap requires creating a host-side utility to prepare recordings from ESP_Record into an Edge Impulse-compatible dataset.
- **Problem:** ESP_Record produces WAV files with label information embedded in filenames (`<label>.<NNN>.wav`), but Edge Impulse requires a specific directory structure with an `info.labels` JSON file to organize training/testing categories and labels.
- **Chosen approach:** Create `tools/prepare_edge_impulse_dataset.py` that:
  1. Discovers WAV files from a source directory
  2. Parses labels from ESP_Record filename format
  3. Validates WAV files using `analyze_wav.py` logic
  4. Creates a dataset directory structure with training/ and testing/ subdirectories
  5. Generates an Edge Impulse-compatible `info.labels` file
  6. Copies valid recordings to the dataset structure
  7. Preserves original recordings (read-only export)
  8. Provides a clear export report
- **Alternatives considered:**
  - Using Edge Impulse's Python SDK directly (requires network access, more complex)
  - Creating a simpler utility that just generates `info.labels` without file copying (less user-friendly)
  - Building a GUI tool (out of scope for command-line workflow)
- **Technical reason:** The approach maintains the existing host-side workflow, uses only standard Python libraries, and provides a clear, repeatable dataset preparation pipeline that can be easily extended for future requirements.
- **Files affected:** `tools/prepare_edge_impulse_dataset.py` (new), `tests/test_prepare_edge_impulse_dataset.py` (new), `PROGRESS.md` (updated), `DECISIONS.md` (this entry).
- **Compatibility implications:** The utility is read-only with respect to source recordings; original files are never modified. The generated dataset structure is fully compatible with Edge Impulse's upload workflow. No existing functionality is affected.

## Decision: Phase 5 Label Selection UX
- **Date:** 2026-12-18
- **Context:** Phase 5 of the roadmap aims to improve the practical experience of collecting labelled datasets. Label selection is the first user interaction when recording audio.
- **Problem:** When users enter invalid labels via the console (e.g., containing spaces, dots, or disallowed characters), the system rejects the input but could provide better feedback by suggesting valid alternatives. This reduces user frustration and improves the recording workflow.
- **Chosen approach:** The console should sanitize invalid labels and suggest the sanitized version, similar to the original implementation that was streamlined during the codebase setup. The suggestion helps users understand the label format requirements (`a-z, A-Z, 0-9, _, -`) and correction.
- **Alternatives considered:**
  - Rejecting invalid labels silently without explanation (current state after streamlining)
  - Requiring users to consult documentation for label format rules
  - Auto-completing labels without user confirmation
- **Technical reason:** Label validation and sanitization is implemented in `src/Labels.cpp` (`sanitizeLabel()` function). The console can call this function to provide users with a corrected label suggestion, improving the UX without changing the core validation logic. The existing `isValidLabel()` and `sanitizeLabel()` functions already provide the mechanism; the console integration was lost during codebase streamlining.
- **Files affected:** `src/CommandConsole.cpp` (console integration would need to be re-added per Phase 5 requirements), `src/Labels.h`, `src/Labels.cpp` (validation already exists), `tests/test_console.cpp` (existing test `testInvalidLabelSuggestsASafeAlternative` validates the expectation).
- **Compatibility implications:** The label validation and sanitization logic remains unchanged. Adding console-level suggestion feedback is a UX improvement that preserves the existing label format grammar (`<label>.<NNN>.wav`) and does not affect any existing functionality. Future Phase 5 implementation should re-integrate the suggestion feedback into the command console.

## Decision: Phase 5 Sticky Label and Recording Shortcuts
- **Date:** 2026-12-19
- **Context:** Phase 5 of the roadmap aims to improve the practical experience of collecting labelled datasets. The original command interface required typing `RECORD <label>` for every recording, which is tedious when recording multiple samples of the same label.
- **Problem:** When users want to record multiple samples with the same label, they must repeatedly type the full `RECORD <label>` command. This increases cognitive load and typing effort, especially during dataset collection sessions where many recordings of the same class are needed.
- **Chosen approach:** Implement a "sticky label" system with the following improvements:
  1. `LABEL <name>` - Set the active label for recording
  2. `LABEL` - Show the current active label
  3. `RECORD` (no arguments) - Record using the active label (if set)
  4. `RECORD <name>` - Record with a new label and update the active label
  5. `R` - Shortcut for `RECORD` command (reduces typing effort)
  6. Enhanced `STATUS` display to show the active label
  7. Improved error messages for missing labels
- **Alternatives considered:**
  - Adding `R` as the only shortcut (would miss the label reuse benefit)
  - Adding more shortcuts like `S` for SAVE (could be confusing with STATUS)
  - Auto-completion of labels (would require more complex UI state management)
  - Making `RECORD` without label always use a default (would be inflexible)
- **Technical reason:** The sticky label approach provides measurable usability benefits by reducing typing effort while maintaining flexibility. Users can set a label once and then use shorter commands for repeated recordings. The `R` shortcut provides additional efficiency for the most common operation. All changes preserve the existing serial command interface and validation logic.
- **Files affected:** `src/CommandConsole.h`, `src/CommandConsole.cpp`, `tests/test_console.cpp`, `PROGRESS.md`.
- **Compatibility implications:** All existing functionality is preserved. New commands (`LABEL`, `R`) are additive and don't break existing workflows. The filename grammar and label validation remain unchanged.

## Decision log conventions

- Each existing decision above was made before this orchestration setup.
- New decisions during development should follow the same format.
- Reversible decisions within established architecture use engineering judgement.
- Fundamental behaviour changes or architecture conflicts require user review and must be documented in DECISIONS.md with alternatives considered.

## How to add new decisions

When a new decision is made during development:

1. Assign a new Decision ID (increment from last used, or use date-based naming).
2. Record the date, context, problem, chosen approach, alternatives considered, technical reasoning, files affected, and compatibility implications.
3. If the decision is reversible and within established architecture, document and continue.
4. If the decision changes fundamental project behaviour or conflicts with existing architecture, mark it as requiring user review.
5. Add the entry to this file immediately after making the decision.

---