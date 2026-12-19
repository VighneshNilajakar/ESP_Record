# Edge Impulse dataset workflow

This recorder produces long PCM16 WAV clips so they can be split into labeled windows in Edge Impulse.

1. Configure the impulse to use the same sample rate as the recordings (the reference is 16 kHz) and note the impulse's window/segment length.
2. Record multiple sessions for each label; avoid capturing all labels back-to-back in one identical room/pose only.
3. Use consistent recorder gain and microphone layout across labels.
4. Copy WAV files from the card to the computer and run `python tools/analyze_wav.py <file.wav>`.
5. Upload WAVs to Edge Impulse and use **Split sample** at the configured segment size (the HOTPIN model currently uses 1,000 ms segments per the user's project context).
6. Listen to / inspect individual split segments. Delete empty, mislabeled or clipped windows; auto splitting can miss a phrase or split across a boundary.
7. Keep train/test data separated by recording session where possible to avoid near-identical adjacent windows leaking between sets.
8. Include realistic `noise` and `unknown` negatives. They have different meanings: background/ambient non-target audio vs ordinary speech/other non-target sounds. Define the class policy clearly before recording.

A validation score is only meaningful when the dataset is representative. Do not assume that perfect validation accuracy proves reliable wake-word detection in the physical environment.

## Automated dataset preparation

`tools/prepare_edge_impulse_dataset.py` automates steps 4–7 of the manual workflow above: it discovers recordings, recovers labels from filenames, validates the WAV files, and produces a ready-to-upload dataset directory.

### Usage

```bash
python tools/prepare_edge_impulse_dataset.py <source_dir> <output_dir> [--include-invalid] [--verbose]
```

- `<source_dir>` — directory containing the WAV files copied off the microSD card.
- `<output_dir>` — dataset directory to create (original recordings are never modified).
- `--include-invalid` — also include recordings that failed WAV validation (flagged in the report).
- `--verbose` — per-file logging.

Exit codes: `0` success, `1` usage error, `2` general error, `3` no valid recordings found.

### What it does

1. Discovers all `.wav` files in the source directory.
2. Parses the label and index from the ESP_Record filename grammar `<label>.<NNN>.wav` (labels: 1–24 chars of `A-Za-z0-9_-`; index: 3–4 digits). Files that do not match are reported as invalid.
3. Validates each WAV using the same logic as `tools/analyze_wav.py`.
4. Creates `<output_dir>/training/` and `<output_dir>/testing/` directories.
5. Copies valid recordings into the matching category directory (copy, never move — originals stay untouched).
6. Writes an `info.labels` manifest at the dataset root.
7. Prints a summary report (found / valid / invalid counts, invalid file list, per-directory file counts).

### `info.labels` format

The generated manifest is Edge Impulse uploader format, version 1:

```json
{
  "version": 1,
  "files": [
    {
      "path": "C:/data/recordings/noise.001.wav",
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

- `name` is the filename stem (e.g. `noise.001`); the label text in `label.label` is the label recovered from the filename grammar.
- `metadata` is present only for recordings that passed validation.

### Category assignment policy

The tool assigns categories by label:

- `noise` and `unknown` (case-insensitive) → `testing`
- every other label → `training`

This is a deliberate simplification. It keeps negatives out of the training set, but it is **not** session-aware splitting: recordings from the same session are not deliberately separated between training and testing. If near-identical adjacent windows leaking between sets is a concern for your model, review the generated dataset and move files between `training/` and `testing/` (and fix their `category` in `info.labels`) before uploading, following the session-separation guidance in the manual workflow above.

### Known limitations

- The `metadata.sample_rate` and `metadata.channels` values are fixed to the reference configuration (16 kHz, mono); they are not read back from each file. Verify with `tools/analyze_wav.py` if you record at a different rate.
- The tool is read-only with respect to the source directory: it only copies, never deletes or modifies the original recordings.
- Long recordings are still split manually in Edge Impulse Studio (**Split sample**); the tool does not perform windowing.

Before uploading, spot-check the generated `info.labels` against the current Edge Impulse uploader behaviour, since the uploader's accepted manifest fields can change between Studio releases.
