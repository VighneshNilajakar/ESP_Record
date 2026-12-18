#!/usr/bin/env python3
"""Prepare an Edge Impulse-compatible dataset from ESP_Record WAV files.

This script processes recordings from ESP_Record and creates an Edge Impulse
dataset with proper labels and organization.

Exit codes:
0  Success
1  Usage error
2  General error
3  No valid recordings found
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# Add the tools directory to the path to import analyze_wav
sys.path.insert(0, str(Path(__file__).parent))

import analyze_wav

# Edge Impulse info.labels format (version 1)
INFO_LABELS_SCHEMA = {
    "version": 1,
    "files": []
}

def setup_logging(verbose: bool) -> logging.Logger:
    """Set up logging configuration."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    return logging.getLogger(__name__)

def parse_label_from_filename(filename: str) -> Optional[Tuple[str, int]]:
    """Parse label and index from filename.

    Expected format: <label>.<NNN>.wav
    Returns (label, index) or None if invalid.
    """
    if not filename.endswith(".wav"):
        return None

    # Remove extension
    basename = filename[:-4]

    # Find the last dot (should be before the 3-digit index)
    last_dot = basename.rfind(".")
    if last_dot <= 0 or last_dot >= len(basename) - 1:
        return None

    label_part = basename[:last_dot]
    index_part = basename[last_dot + 1:]

    # Check if index is numeric and has correct length (3-4 digits)
    if not index_part.isdigit():
        return None

    if len(index_part) < 3 or len(index_part) > 4:
        return None

    # Parse index (remove leading zeros for comparison)
    try:
        index = int(index_part)
    except ValueError:
        return None

    # Parse label - must be valid ESP_Record label format
    # Labels must be 1-24 chars, a-zA-Z0-9_-
    if not label_part:
        return None

    if len(label_part) > 24:
        return None

    for char in label_part:
        if not (char.isalnum() or char == '_' or char == '-'):
            return None

    return (label_part, index)

def discover_recordings(source_dir: Path) -> List[Path]:
    """Discover WAV files in the source directory.

    Returns a list of WAV file paths.
    """
    recordings = []

    if not source_dir.exists():
        raise FileNotFoundError(f"Source directory does not exist: {source_dir}")

    for entry in source_dir.iterdir():
        if entry.is_file() and entry.suffix.lower() == ".wav":
            recordings.append(entry)

    return recordings

def validate_wav_file(wav_path: Path, logger: logging.Logger) -> Tuple[bool, Dict[str, Any]]:
    """Validate a WAV file using analyze_wav logic.

    Returns (is_valid, analysis_result).
    """
    try:
        # Use analyze_wav.analyze() to validate the file
        exit_code = analyze_wav.analyze(wav_path)

        if exit_code == 0:
            # Successfully readable
            return True, {"status": "valid", "exit_code": exit_code}
        else:
            # Error in the file
            return False, {"status": "invalid", "exit_code": exit_code}
    except Exception as e:
        logger.error(f"Error validating {wav_path}: {e}")
        return False, {"status": "error", "error": str(e)}

def determine_category(label: str) -> str:
    """Determine training/testing category based on label.

    ESP_Record typically uses:
    - 'noise' for background noise
    - 'unknown' for other non-target sounds
    - Custom labels for the actual target classes

    For simplicity, we put noise and unknown in testing,
    and custom labels in training.
    """
    label_lower = label.lower()
    if label_lower in ("noise", "unknown"):
        return "testing"
    else:
        return "training"

def create_edge_impulse_labels(
    recordings: List[Tuple[str, str, Dict]],
    logger: logging.Logger
) -> Dict[str, Any]:
    """Create an Edge Impulse-compatible info.labels file.

    Args:
        recordings: List of (label, path, analysis_info) tuples
        logger: Logger instance

    Returns:
        Edge Impulse info.labels data structure
    """
    files = []

    for label, path, analysis_info in recordings:
        category = determine_category(label)

        file_info = {
            "path": path,
            "name": Path(path).stem,  # filename without extension
            "category": category,
            "label": {
                "type": "label",
                "label": label
            }
        }

        # Add metadata if we have useful information
        if analysis_info.get("status") == "valid":
            file_info["metadata"] = {
                "validation": "passed",
                "sample_rate": 16000,
                "channels": 1
            }

        files.append(file_info)
        if logger:
            logger.info(f"Added to info.labels: {path} (label: {label}, category: {category})")

    return {"version": 1, "files": files}

def export_to_edge_impulse_dataset(
    source_dir: Path,
    output_dir: Path,
    include_invalid: bool,
    logger: logging.Logger
) -> Tuple[List[Tuple[str, str, Dict]], List[str]]:
    """Export recordings to Edge Impulse dataset format.

    Args:
        source_dir: Directory containing original WAV files
        output_dir: Directory to create the dataset in
        include_invalid: Whether to include invalid recordings
        logger: Logger instance

    Returns:
        Tuple of (valid_recordings, invalid_files)
    """
    # Discover all WAV files
    if logger:
        logger.info(f"Discovering recordings in {source_dir}")
    all_files = discover_recordings(source_dir)

    if logger:
        logger.info(f"Found {len(all_files)} WAV files")

    # Parse labels and analyze each file
    valid_recordings = []
    invalid_files = []

    for wav_path in all_files:
        if logger:
            logger.info(f"Processing {wav_path.name}")

        # Parse label from filename
        parsed = parse_label_from_filename(wav_path.name)
        if parsed is None:
            if logger:
                logger.warning(f"Invalid filename format: {wav_path.name}")
            invalid_files.append(wav_path.name)
            continue

        label, index = parsed
        if logger:
            logger.info(f"  Label: {label}, Index: {index}")

        # Validate the WAV file
        is_valid, analysis_info = validate_wav_file(wav_path, logger)

        if is_valid:
            valid_recordings.append((label, str(wav_path), analysis_info))
            if logger:
                logger.info(f"  ✓ File is valid")
        elif include_invalid:
            if logger:
                logger.warning(f"  ✗ File is invalid but included: {analysis_info}")
            valid_recordings.append((label, str(wav_path), analysis_info))
        else:
            if logger:
                logger.warning(f"  ✗ File is invalid and will be skipped")
            invalid_files.append(wav_path.name)

    return valid_recordings, invalid_files

def write_info_labels(labels_data: Dict[str, Any], output_path: Path, logger: logging.Logger):
    """Write info.labels file to disk.

    Args:
        labels_data: Edge Impulse info.labels data structure
        output_path: Path to write the file
        logger: Logger instance
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, 'w') as f:
        json.dump(labels_data, f, indent=2)

    if logger:
        logger.info(f"Wrote info.labels to {output_path}")

def create_dataset_structure(output_dir: Path, logger: logging.Logger):
    """Create the standard Edge Impulse dataset directory structure.

    Args:
        output_dir: Root directory for the dataset
        logger: Logger instance
    """
    output_dir.mkdir(parents=True, exist_ok=True)

    # Create subdirectories for training and testing
    (output_dir / "training").mkdir(exist_ok=True)
    (output_dir / "testing").mkdir(exist_ok=True)

    if logger:
        logger.info(f"Created dataset directory structure at {output_dir}")
        logger.info(f"  - {output_dir}/training/")
        logger.info(f"  - {output_dir}/testing/")

def copy_files_to_dataset(
    valid_recordings: List[Tuple[str, str, Dict]],
    source_root: Path,
    dataset_dir: Path,
    logger: logging.Logger
):
    """Copy valid recordings to the dataset directory structure.

    Args:
        valid_recordings: List of (label, source_path, analysis_info) tuples
        source_root: Root directory containing original files
        dataset_dir: Dataset root directory
        logger: Logger instance
    """
    copied_count = 0

    for label, source_path, analysis_info in valid_recordings:
        category = determine_category(label)
        dest_dir = dataset_dir / category

        source_file = Path(source_path)
        dest_file = dest_dir / source_file.name

        try:
            # Copy the file
            dest_file.write_bytes(source_file.read_bytes())
            if logger:
                logger.info(f"Copied {source_file.name} to {dest_dir}/")
            copied_count += 1
        except Exception as e:
            if logger:
                logger.error(f"Failed to copy {source_file.name}: {e}")

    if logger:
        logger.info(f"Copied {copied_count} files to the dataset")

def main():
    parser = argparse.ArgumentParser(
        description="Prepare an Edge Impulse-compatible dataset from ESP_Record WAV files"
    )
    parser.add_argument(
        "source_dir",
        type=Path,
        help="Directory containing original WAV recordings (microSD export)"
    )
    parser.add_argument(
        "output_dir",
        type=Path,
        help="Directory for the Edge Impulse dataset"
    )
    parser.add_argument(
        "--include-invalid",
        action="store_true",
        help="Include invalid/incomplete recordings in the export"
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable verbose logging"
    )

    args = parser.parse_args()

    # Set up logging
    logger = setup_logging(args.verbose)

    try:
        # Export recordings to dataset format
        logger.info("Starting Edge Impulse dataset preparation")
        logger.info(f"Source directory: {args.source_dir}")
        logger.info(f"Output directory: {args.output_dir}")
        logger.info(f"Include invalid: {args.include_invalid}")

        # Create the dataset structure
        create_dataset_structure(args.output_dir, logger)

        # Export and analyze files
        valid_recordings, invalid_files = export_to_edge_impulse_dataset(
            args.source_dir,
            args.output_dir,
            args.include_invalid,
            logger
        )

        if not valid_recordings:
            logger.error("No valid recordings found")
            return 3

        # Create info.labels file
        logger.info("Creating Edge Impulse info.labels file")
        labels_data = create_edge_impulse_labels(valid_recordings, logger)

        # Write info.labels to dataset root
        write_info_labels(labels_data, args.output_dir / "info.labels", logger)

        # Copy files to dataset structure
        logger.info("Copying files to dataset structure")
        copy_files_to_dataset(valid_recordings, args.source_dir, args.output_dir, logger)

        # Generate report
        logger.info("\n" + "="*60)
        logger.info("DATASET PREPARATION SUMMARY")
        logger.info("="*60)
        logger.info(f"Source directory: {args.source_dir}")
        logger.info(f"Dataset directory: {args.output_dir}")
        logger.info(f"Total recordings found: {len(valid_recordings) + len(invalid_files)}")
        logger.info(f"Valid recordings: {len(valid_recordings)}")
        logger.info(f"Invalid recordings: {len(invalid_files)}")

        if invalid_files:
            logger.info("\nInvalid files:")
            for filename in invalid_files:
                logger.info(f"  - {filename}")

        logger.info("\nDataset structure:")
        for item in (args.output_dir).iterdir():
            if item.is_dir():
                file_count = sum(1 for _ in item.glob("*.wav"))
                logger.info(f"  - {item.name}/ ({file_count} files)")

        logger.info(f"\nEdge Impulse info.labels generated with {len(valid_recordings)} entries")
        logger.info(f"Dataset is ready for upload to Edge Impulse Studio")

        return 0

    except Exception as e:
        if logger:
            logger.error(f"Error during dataset preparation: {e}")
        return 2

if __name__ == "__main__":
    raise SystemExit(main())