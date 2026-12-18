#!/usr/bin/env python3
"""Tests for tools/prepare_edge_impulse_dataset.py.

This script tests the Edge Impulse dataset preparation functionality.
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import mock_open, patch

# Import the module to test
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

from tools.prepare_edge_impulse_dataset import (
    parse_label_from_filename,
    create_edge_impulse_labels,
    determine_category,
)

import tools.analyze_wav as analyze_wav_module
class TestPrepareEdgeImpulseDataset(unittest.TestCase):
    """Test cases for prepare_edge_impulse_dataset.py."""

    def test_parse_label_from_valid_filename(self):
        """Test parsing valid filename formats."""
        # Test standard format
        result = parse_label_from_filename("noise.001.wav")
        self.assertEqual(result, ("noise", 1))

        # Test with custom label
        result = parse_label_from_filename("hey_hotpin.123.wav")
        self.assertEqual(result, ("hey_hotpin", 123))

        # Test with 4-digit index
        result = parse_label_from_filename("noise.9999.wav")
        self.assertEqual(result, ("noise", 9999))

        # Test label with underscores and hyphens
        result = parse_label_from_filename("test_label-123.456.wav")
        self.assertEqual(result, ("test_label-123", 456))

    def test_parse_label_from_invalid_filename(self):
        """Test parsing invalid filename formats."""
        # Wrong extension
        result = parse_label_from_filename("noise.001.txt")
        self.assertIsNone(result)

        # No extension
        result = parse_label_from_filename("noise.001")
        self.assertIsNone(result)

        # Missing index
        result = parse_label_from_filename("noise.wav")
        self.assertIsNone(result)

        # Empty label
        result = parse_label_from_filename(".001.wav")
        self.assertIsNone(result)

        # Label with dot
        result = parse_label_from_filename("noise.label.001.wav")
        self.assertIsNone(result)

        # Invalid label characters
        result = parse_label_from_filename("noise label.001.wav")
        self.assertIsNone(result)

        result = parse_label_from_filename("noise/../001.wav")
        self.assertIsNone(result)

        # Index too short
        result = parse_label_from_filename("noise.01.wav")
        self.assertIsNone(result)

        # Index too long
        result = parse_label_from_filename("noise.12345.wav")
        self.assertIsNone(result)

        # Non-numeric index
        result = parse_label_from_filename("noise.xyz.wav")
        self.assertIsNone(result)

    def test_determine_category(self):
        """Test category determination based on label."""
        # Built-in labels go to testing
        self.assertEqual(determine_category("noise"), "testing")
        self.assertEqual(determine_category("unknown"), "testing")
        self.assertEqual(determine_category("NOISE"), "testing")  # Case insensitive

        # Custom labels go to training
        self.assertEqual(determine_category("hello"), "training")
        self.assertEqual(determine_category("hotpin"), "training")
        self.assertEqual(determine_category("custom_label"), "training")

    def test_create_edge_impulse_labels_basic(self):
        """Test basic info.labels creation."""
        recordings = [
            ("noise", "/path/to/noise.001.wav", {"status": "valid"}),
            ("hello", "/path/to/hello.002.wav", {"status": "valid"}),
            ("unknown", "/path/to/unknown.003.wav", {"status": "valid"}),
        ]

        labels_data = create_edge_impulse_labels(recordings, None)

        self.assertEqual(labels_data["version"], 1)
        self.assertEqual(len(labels_data["files"]), 3)

        # Check first file
        self.assertEqual(labels_data["files"][0]["path"], "/path/to/noise.001.wav")
        self.assertEqual(labels_data["files"][0]["category"], "testing")
        self.assertEqual(labels_data["files"][0]["label"]["label"], "noise")

        # Check second file
        self.assertEqual(labels_data["files"][1]["category"], "training")
        self.assertEqual(labels_data["files"][1]["label"]["label"], "hello")

        # Check third file
        self.assertEqual(labels_data["files"][2]["category"], "testing")
        self.assertEqual(labels_data["files"][2]["label"]["label"], "unknown")

    def test_create_edge_impulse_labels_with_metadata(self):
        """Test info.labels creation with metadata."""
        recordings = [
            ("noise", "/path/to/noise.001.wav", {"status": "valid", "sample_rate": 16000}),
        ]

        labels_data = create_edge_impulse_labels(recordings, None)

        # Check that metadata is included
        self.assertIn("metadata", labels_data["files"][0])
        self.assertEqual(labels_data["files"][0]["metadata"]["validation"], "passed")
        self.assertEqual(labels_data["files"][0]["metadata"]["sample_rate"], 16000)

    def test_create_edge_impulse_labels_invalid(self):
        """Test info.labels creation with invalid recordings (no metadata)."""
        recordings = [
            ("noise", "/path/to/noise.001.wav", {"status": "invalid"}),
        ]

        labels_data = create_edge_impulse_labels(recordings, None)

        # Invalid recordings should not have metadata
        self.assertNotIn("metadata", labels_data["files"][0])


class TestPrepareEdgeImpulseDatasetIntegration(unittest.TestCase):
    """Integration tests for prepare_edge_impulse_dataset.py."""

    def setUp(self):
        """Set up test environment."""
        self.temp_dir = Path(tempfile.mkdtemp())
        self.source_dir = self.temp_dir / "source"
        self.output_dir = self.temp_dir / "output"

        # Create source directory
        self.source_dir.mkdir()

        # Create some test WAV files (just empty files for testing)
        self.create_test_wav_files()

    def tearDown(self):
        """Clean up test environment."""
        import shutil
        shutil.rmtree(self.temp_dir)

    def create_test_wav_files(self):
        """Create test WAV files with various filename formats."""
        # Valid recordings
        valid_files = [
            "noise.001.wav",
            "hello.002.wav",
            "unknown.003.wav",
            "custom_label.004.wav",
        ]

        for filename in valid_files:
            file_path = self.source_dir / filename
            file_path.write_bytes(b"fake wav data")

        # Invalid filename formats
        invalid_files = [
            "invalid.txt",
            "noindex.wav",
            "noise..001.wav",
            "noise label.001.wav",
        ]

        for filename in invalid_files:
            file_path = self.source_dir / filename
            file_path.write_bytes(b"fake data")

    @patch('tools.prepare_edge_impulse_dataset.parse_label_from_filename')
    @patch('tools.prepare_edge_impulse_dataset.validate_wav_file')
    def test_export_to_edge_impulse_dataset_success(self, mock_validate, mock_parse):
        """Test successful dataset export."""
        # Mock the dependencies
        # Use a function instead of a list so the mock can handle any number of calls
        def parse_side_effect(filename):
            if filename.endswith(".txt"):
                return None
            elif "noise label" in filename:
                return None
            elif "noise..001" in filename:
                return None
            elif "noindex" in filename:
                return None
            else:
                # Parse the valid format
                base = filename[:-4]  # remove .wav
                last_dot = base.rfind(".")
                if last_dot <= 0:
                    return None
                label = base[:last_dot]
                index_str = base[last_dot+1:]
                if not index_str.isdigit():
                    return None
                return (label, int(index_str))

        mock_parse.side_effect = parse_side_effect

        # mock_validate should return valid status for all files
        mock_validate.side_effect = [(True, {"status": "valid"})]
        mock_validate.side_effect = lambda *args: (True, {"status": "valid"})

        # Import and test the module
        import tools.prepare_edge_impulse_dataset as module

        # Test export function
        valid_recordings, invalid_files = module.export_to_edge_impulse_dataset(
            self.source_dir, self.output_dir, True, None
        )

        # Check that valid recordings are found
        self.assertTrue(len(valid_recordings) > 0)
        # Check that invalid recordings are also captured
        self.assertTrue(len(invalid_files) > 0)

        # Check valid recordings content
        labels = [r[0] for r in valid_recordings]
        self.assertIn("noise", labels)
        self.assertIn("hello", labels)
        self.assertIn("unknown", labels)
        self.assertIn("custom_label", labels)

    def test_info_labels_file_structure(self):
        """Test that info.labels file has the correct structure."""
        import tools.prepare_edge_impulse_dataset as module

        # Create test recordings
        recordings = [
            ("noise", "/training/noise.001.wav", {"status": "valid"}),
            ("hello", "/training/hello.002.wav", {"status": "valid"}),
        ]

        labels_data = module.create_edge_impulse_labels(recordings, None)

        # Validate structure
        self.assertIn("version", labels_data)
        self.assertEqual(labels_data["version"], 1)

        self.assertIn("files", labels_data)
        self.assertEqual(len(labels_data["files"]), 2)

        # Validate each file entry
        for file_entry in labels_data["files"]:
            self.assertIn("path", file_entry)
            self.assertIn("name", file_entry)
            self.assertIn("category", file_entry)
            self.assertIn("label", file_entry)

            self.assertIn("type", file_entry["label"])
            self.assertEqual(file_entry["label"]["type"], "label")
            self.assertIn("label", file_entry["label"])

            # Validate categories
            self.assertIn(file_entry["category"], ["training", "testing"])

    def test_info_labels_with_optional_fields(self):
        """Test info.labels includes optional fields when available."""
        import tools.prepare_edge_impulse_dataset as module

        # Test with valid recording (should have metadata)
        recordings_with_metadata = [
            ("noise", "/training/noise.001.wav", {"status": "valid", "sample_rate": 16000}),
        ]

        labels_data = module.create_edge_impulse_labels(recordings_with_metadata, None)
        file_entry = labels_data["files"][0]

        self.assertIn("metadata", file_entry)
        self.assertEqual(file_entry["metadata"]["validation"], "passed")

        # Test with invalid recording (should not have metadata)
        recordings_without_metadata = [
            ("noise", "/training/noise.001.wav", {"status": "invalid"}),
        ]

        labels_data = module.create_edge_impulse_labels(recordings_without_metadata, None)
        file_entry = labels_data["files"][0]

        self.assertNotIn("metadata", file_entry)


if __name__ == "__main__":
    unittest.main()