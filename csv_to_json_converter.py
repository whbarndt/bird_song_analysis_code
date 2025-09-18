#!/usr/bin/env python3
"""
Script to convert CSV file(s) with syllable annotations to song detection JSON format and decoded database JSON format.

Uses YAML configuration file for flexible input/output settings.

Modes supported in config:
1. Single file mode: Convert one CSV file
2. Batch mode: Convert all CSV files in bird directories within a parent directory

Input CSV format: files,onsets,offsets,labels
Output formats:
1. Song detection JSON: List of dictionaries with filename, song_present, segments, spec_parameters
2. Decoded database JSON: Dictionary with metadata and results containing syllable-specific information

Usage:
- Default config: python csv_to_json_converter.py
- Custom config: python csv_to_json_converter.py --config path/to/config.yaml
"""

import csv
import json
import argparse
from collections import defaultdict
import logging
from datetime import datetime
import os
import glob
import yaml
from pathlib import Path

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
log = logging.getLogger(__name__)


def discover_csv_files(parent_directory):
    """
    Discover CSV files in bird directories within a parent directory.
    
    Args:
        parent_directory (str): Path to parent directory containing bird directories
    
    Returns:
        list: List of tuples (bird_name, csv_path) for each discovered CSV file
    """
    csv_files = []
    
    if not os.path.exists(parent_directory):
        log.error(f"Parent directory not found: {parent_directory}")
        return csv_files
    
    # Look for CSV files in subdirectories
    for bird_dir in os.listdir(parent_directory):
        bird_path = os.path.join(parent_directory, bird_dir)
        
        if os.path.isdir(bird_path):
            # Look for CSV files in this bird directory
            csv_pattern = os.path.join(bird_path, "*.csv")
            found_csvs = glob.glob(csv_pattern)
            
            if found_csvs:
                # Use the first CSV file found (assuming one per bird)
                csv_files.append((bird_dir, found_csvs[0]))
                log.info(f"Found CSV for bird '{bird_dir}': {found_csvs[0]}")
            else:
                log.warning(f"No CSV file found in bird directory: {bird_dir}")
    
    log.info(f"Discovered {len(csv_files)} CSV files in {len(os.listdir(parent_directory))} directories")
    return csv_files


def create_label_mapping(labels):
    """
    Create a mapping from letter labels to unique numbers.
    
    Args:
        labels (set): Set of unique labels from the CSV
    
    Returns:
        dict: Mapping from label to number
    """
    sorted_labels = sorted(labels)
    return {label: str(idx) for idx, label in enumerate(sorted_labels)}


def combine_adjacent_segments(segments, gap_threshold_ms=500):
    """
    Combine adjacent segments that are close together.
    
    Args:
        segments (list): List of segments with onset_ms and offset_ms
        gap_threshold_ms (float): Maximum gap between segments to combine them
    
    Returns:
        list: Combined segments
    """
    if not segments:
        return []
    
    # Sort segments by onset time
    sorted_segments = sorted(segments, key=lambda x: x['onset_ms'])
    combined = [sorted_segments[0]]
    
    for segment in sorted_segments[1:]:
        last_segment = combined[-1]
        gap = segment['onset_ms'] - last_segment['offset_ms']
        
        if gap <= gap_threshold_ms:
            # Combine segments
            combined[-1]['offset_ms'] = segment['offset_ms']
        else:
            # Keep as separate segment
            combined.append(segment)
    
    return combined


def convert_csv_to_formats_batch(csv_files_list, song_detection_path=None, decoded_db_path=None, step_size=119, nfft=1024, gap_threshold_ms=500):
    """
    Convert multiple CSV files to combined song detection JSON and/or decoded database JSON formats.
    
    Args:
        csv_files_list (list): List of tuples (bird_name, csv_path)
        song_detection_path (str): Path to output song detection JSON file (optional)
        decoded_db_path (str): Path to output decoded database JSON file (optional)
        step_size (int): Step size for spec_parameters (default: 119)
        nfft (int): NFFT for spec_parameters (default: 1024)
        gap_threshold_ms (float): Gap threshold for combining adjacent segments (default: 100)
    """
    
    all_song_detection_data = []
    all_decoded_db_data = []
    global_label_mapping = {}
    all_labels = set()
    
    log.info(f"Starting batch processing of {len(csv_files_list)} CSV files")
    
    # First pass: collect all labels from all CSV files to create global mapping
    log.info("First pass: collecting all labels for global mapping")
    for bird_name, csv_path in csv_files_list:
        try:
            with open(csv_path, 'r') as csvfile:
                reader = csv.DictReader(csvfile)
                for row in reader:
                    all_labels.add(row['labels'])
        except Exception as e:
            log.error(f"Error reading labels from {csv_path}: {e}")
            continue
    
    # Create global label mapping
    global_label_mapping = create_label_mapping(all_labels)
    log.info(f"Created global label mapping: {global_label_mapping}")
    
    # Second pass: process each CSV file
    log.info("Second pass: processing each CSV file")
    for bird_name, csv_path in csv_files_list:
        log.info(f"Processing bird '{bird_name}' from {csv_path}")
        
        try:
            # Process this CSV file
            bird_song_data, bird_decoded_data = convert_single_csv_to_formats(
                csv_path, bird_name, global_label_mapping, step_size, nfft, gap_threshold_ms
            )
            
            all_song_detection_data.extend(bird_song_data)
            all_decoded_db_data.extend(bird_decoded_data)
            
        except Exception as e:
            log.error(f"Error processing {csv_path}: {e}")
            continue
    
    # Write combined song detection file
    if song_detection_path and all_song_detection_data:
        # Sort by filename for consistent output
        all_song_detection_data.sort(key=lambda x: x['filename'])
        
        log.info(f"Writing combined song detection JSON file: {song_detection_path}")
        with open(song_detection_path, 'w') as jsonfile:
            json.dump(all_song_detection_data, jsonfile, indent=4)
    
    # Write combined decoded database file
    if decoded_db_path and all_decoded_db_data:
        decoded_db_data = {
            "metadata": {
                "classifier_path": "csv_conversion_batch",
                "spec_dst_folder": "imgs/decoder_specs_inference_test",
                "output_path": decoded_db_path,
                "visualize": False,
                "dump_interval": 500,
                "apply_post_processing": True
            },
            "results": all_decoded_db_data
        }
        
        # Sort by filename for consistent output
        decoded_db_data["results"].sort(key=lambda x: x['file_name'])
        
        log.info(f"Writing combined decoded database JSON file: {decoded_db_path}")
        with open(decoded_db_path, 'w') as jsonfile:
            json.dump(decoded_db_data, jsonfile, indent=4)
    
    # Print summary statistics
    files_with_song = sum(1 for entry in all_song_detection_data if entry.get('segments'))
    total_segments = sum(len(entry.get('segments', [])) for entry in all_song_detection_data)
    
    log.info(f"Batch conversion complete!")
    log.info(f"Summary:")
    log.info(f"  - Total files processed: {len(all_song_detection_data)}")
    log.info(f"  - Files with song: {files_with_song}")
    log.info(f"  - Files without song: {len(all_song_detection_data) - files_with_song}")
    log.info(f"  - Total segments: {total_segments}")


def convert_single_csv_to_formats(csv_file_path, bird_name, global_label_mapping, step_size=119, nfft=1024, gap_threshold_ms=500):
    """
    Convert a single CSV file to song detection and decoded database formats.
    
    Args:
        csv_file_path (str): Path to input CSV file
        bird_name (str): Name of the bird (for logging)
        global_label_mapping (dict): Global label mapping from all birds
        step_size (int): Step size for spec_parameters (default: 119)
        nfft (int): NFFT for spec_parameters (default: 1024)
        gap_threshold_ms (float): Gap threshold for combining adjacent segments (default: 100)
    
    Returns:
        tuple: (song_detection_data, decoded_db_data)
    """
    
    # Dictionary to group segments by filename with labels
    file_data = defaultdict(list)
    
    log.info(f"Reading CSV file: {csv_file_path}")
    
    with open(csv_file_path, 'r') as csvfile:
        reader = csv.DictReader(csvfile)
        
        for row in reader:
            # Extract filename and remove .not.mat extension
            filename_with_ext = row['files']
            if filename_with_ext.endswith('.wav.not.mat'):
                filename = filename_with_ext[:-8]  # Remove '.not.mat'
            else:
                filename = filename_with_ext
            
            # Convert onset and offset to milliseconds
            onset_ms = float(row['onsets'])
            offset_ms = float(row['offsets'])
            label = row['labels']
            
            # Store segment data with label
            segment_data = {
                "onset_ms": onset_ms,
                "offset_ms": offset_ms,
                "label": label
            }
            
            file_data[filename].append(segment_data)
    
    log.info(f"Found {len(file_data)} unique files for bird '{bird_name}'")
    
    # Generate song detection format
    song_detection_data = []
    
    for filename, segments in file_data.items():
        # Sort segments by onset time
        segments.sort(key=lambda x: x['onset_ms'])
        
        # Create segments without labels for song detection
        song_segments = [{"onset_ms": s["onset_ms"], "offset_ms": s["offset_ms"]} for s in segments]
        
        # Combine adjacent segments
        combined_segments = combine_adjacent_segments(song_segments, gap_threshold_ms)
        
        # Add timebins to segments (approximate conversion)
        segments_with_timebins = []
        for seg in combined_segments:
            # Approximate timebin conversion: assume ~2.7ms per timebin (typical for 44.1kHz)
            onset_timebin = int(seg['onset_ms'] / 2.7)
            offset_timebin = int(seg['offset_ms'] / 2.7)
            
            segment_with_timebins = {
                "onset_timebin": onset_timebin,
                "offset_timebin": offset_timebin,
                "onset_ms": seg['onset_ms'],
                "offset_ms": seg['offset_ms']
            }
            segments_with_timebins.append(segment_with_timebins)
        
        entry = {
            "filename": filename,
            "song_present": len(combined_segments) > 0,
            "segments": segments_with_timebins,
            "spec_parameters": {
                "step_size": step_size,
                "nfft": nfft
            }
        }
        song_detection_data.append(entry)
    
    # Generate decoded database format
    decoded_db_data = []
    
    # Create song segments mapping for relative timing calculations
    song_segments_by_file = {}
    for entry in song_detection_data:
        song_segments_by_file[entry['filename']] = entry['segments']
    
    for filename, segments in file_data.items():
        # Sort segments by onset time
        segments.sort(key=lambda x: x['onset_ms'])
        
        if segments:
            # Get the song detection segments for this file
            song_segments = song_segments_by_file.get(filename, [])
            
            if song_segments:
                # Create multiple entries for each song segment
                for seg_idx, song_seg in enumerate(song_segments):
                    song_start_ms = song_seg['onset_ms']
                    song_end_ms = song_seg['offset_ms']
                    
                    # Find syllables that fall within this song segment
                    syllables_in_segment = []
                    for segment in segments:
                        seg_start = segment['onset_ms']
                        seg_end = segment['offset_ms']
                        
                        # Check if syllable overlaps with song segment
                        if seg_start < song_end_ms and seg_end > song_start_ms:
                            # Calculate relative timing within the song segment
                            rel_start = max(0, seg_start - song_start_ms)
                            rel_end = min(song_end_ms - song_start_ms, seg_end - song_start_ms)
                            
                            syllables_in_segment.append({
                                'label': segment['label'],
                                'rel_start': rel_start,
                                'rel_end': rel_end
                            })
                    
                    if syllables_in_segment:
                        # Group syllables by mapped label with relative timings
                        label_groups = defaultdict(list)
                        for syl in syllables_in_segment:
                            mapped_label = global_label_mapping[syl['label']]
                            label_groups[mapped_label].append([syl['rel_start'], syl['rel_end']])
                        
                        # Create syllable onsets/offsets in milliseconds (relative)
                        syllable_ms = {}
                        syllable_timebins = {}
                        
                        for label, label_segments in label_groups.items():
                            syllable_ms[label] = label_segments
                            # For timebins, we'll use the same values as ms for now
                            syllable_timebins[label] = [[s[0], s[1]] for s in label_segments]
                        
                        # Create filename with segment index before .wav extension
                        filename_base = filename.replace('.wav', '')
                        segment_filename = f"{filename_base}_{seg_idx}.wav"
                        
                        result_entry = {
                            "file_name": segment_filename,
                            "creation_date": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
                            "song_present": True,
                            "syllable_onsets_offsets_ms": syllable_ms,
                            "syllable_onsets_offsets_timebins": syllable_timebins
                        }
                        
                        decoded_db_data.append(result_entry)
            else:
                # No song segments found, create entry with all syllables as absolute timing
                log.warning(f"No song segments found for {filename}, using absolute timing")
                
                # Group segments by mapped label
                label_groups = defaultdict(list)
                for segment in segments:
                    mapped_label = global_label_mapping[segment['label']]
                    label_groups[mapped_label].append([segment['onset_ms'], segment['offset_ms']])
                
                # Create syllable onsets/offsets in milliseconds
                syllable_ms = {}
                syllable_timebins = {}
                
                for label, label_segments in label_groups.items():
                    syllable_ms[label] = label_segments
                    syllable_timebins[label] = [[s[0], s[1]] for s in label_segments]
                
                result_entry = {
                    "file_name": filename,
                    "creation_date": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
                    "song_present": True,
                    "syllable_onsets_offsets_ms": syllable_ms,
                    "syllable_onsets_offsets_timebins": syllable_timebins
                }
                
                decoded_db_data.append(result_entry)
        else:
            result_entry = {
                "file_name": filename,
                "creation_date": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
                "song_present": False,
                "error": "No segments found",
                "syllable_onsets_offsets_ms": {},
                "syllable_onsets_offsets_timebins": {}
            }
            
            decoded_db_data.append(result_entry)
    
    return song_detection_data, decoded_db_data


def convert_csv_to_formats(csv_file_path, song_detection_path=None, decoded_db_path=None, step_size=119, nfft=1024, gap_threshold_ms=500):
    """
    Convert CSV file to both song detection JSON and decoded database JSON formats.
    
    Args:
        csv_file_path (str): Path to input CSV file
        song_detection_path (str): Path to output song detection JSON file (optional)
        decoded_db_path (str): Path to output decoded database JSON file (optional)
        step_size (int): Step size for spec_parameters (default: 119)
        nfft (int): NFFT for spec_parameters (default: 1024)
        gap_threshold_ms (float): Gap threshold for combining adjacent segments (default: 100)
    """
    
    # Dictionary to group segments by filename with labels
    file_data = defaultdict(list)
    all_labels = set()
    
    log.info(f"Reading CSV file: {csv_file_path}")
    
    try:
        with open(csv_file_path, 'r') as csvfile:
            reader = csv.DictReader(csvfile)
            
            for row in reader:
                # Extract filename and remove .not.mat extension
                filename_with_ext = row['files']
                if filename_with_ext.endswith('.wav.not.mat'):
                    filename = filename_with_ext[:-8]  # Remove '.not.mat'
                else:
                    filename = filename_with_ext
                
                # Convert onset and offset to milliseconds
                onset_ms = float(row['onsets'])
                offset_ms = float(row['offsets'])
                label = row['labels']
                
                # Collect all unique labels
                all_labels.add(label)
                
                # Store segment data with label
                segment_data = {
                    "onset_ms": onset_ms,
                    "offset_ms": offset_ms,
                    "label": label
                }
                
                file_data[filename].append(segment_data)
        
        # Create label mapping from letters to numbers
        label_mapping = create_label_mapping(all_labels)
        log.info(f"Created label mapping: {label_mapping}")
        
        log.info(f"Found {len(file_data)} unique files")
        
        # Generate song detection format
        if song_detection_path:
            song_detection_data = []
            
            for filename, segments in file_data.items():
                # Sort segments by onset time
                segments.sort(key=lambda x: x['onset_ms'])
                
                # Create segments without labels for song detection
                song_segments = [{"onset_ms": s["onset_ms"], "offset_ms": s["offset_ms"]} for s in segments]
                
                # Combine adjacent segments
                combined_segments = combine_adjacent_segments(song_segments, gap_threshold_ms)
                
                # Add timebins to segments (approximate conversion)
                segments_with_timebins = []
                for seg in combined_segments:
                    # Approximate timebin conversion: assume ~2.7ms per timebin (typical for 44.1kHz)
                    onset_timebin = int(seg['onset_ms'] / 2.7)
                    offset_timebin = int(seg['offset_ms'] / 2.7)
                    
                    segment_with_timebins = {
                        "onset_timebin": onset_timebin,
                        "offset_timebin": offset_timebin,
                        "onset_ms": seg['onset_ms'],
                        "offset_ms": seg['offset_ms']
                    }
                    segments_with_timebins.append(segment_with_timebins)
                
                entry = {
                    "filename": filename,
                    "song_present": len(combined_segments) > 0,
                    "segments": segments_with_timebins,
                    "spec_parameters": {
                        "step_size": step_size,
                        "nfft": nfft
                    }
                }
                song_detection_data.append(entry)
            
            # Sort by filename for consistent output
            song_detection_data.sort(key=lambda x: x['filename'])
            
            log.info(f"Writing song detection JSON file: {song_detection_path}")
            
            with open(song_detection_path, 'w') as jsonfile:
                json.dump(song_detection_data, jsonfile, indent=4)
        
        # Generate decoded database format
        if decoded_db_path:
            decoded_db_data = {
                "metadata": {
                    "classifier_path": "csv_conversion",
                    "spec_dst_folder": "imgs/decoder_specs_inference_test",
                    "output_path": decoded_db_path,
                    "visualize": False,
                    "dump_interval": 500,
                    "apply_post_processing": True
                },
                "results": []
            }
            
            # First, we need the song detection segments to calculate relative timings
            song_segments_by_file = {}
            if song_detection_path:
                # Load the song detection data we just created
                with open(song_detection_path, 'r') as f:
                    song_detection_data = json.load(f)
                for entry in song_detection_data:
                    song_segments_by_file[entry['filename']] = entry['segments']
            
            for filename, segments in file_data.items():
                # Sort segments by onset time
                segments.sort(key=lambda x: x['onset_ms'])
                
                if segments:
                    # Get the song detection segments for this file
                    song_segments = song_segments_by_file.get(filename, [])
                    
                    if song_segments:
                        # Create multiple entries for each song segment
                        for seg_idx, song_seg in enumerate(song_segments):
                            song_start_ms = song_seg['onset_ms']
                            song_end_ms = song_seg['offset_ms']
                            
                            # Find syllables that fall within this song segment
                            syllables_in_segment = []
                            for segment in segments:
                                seg_start = segment['onset_ms']
                                seg_end = segment['offset_ms']
                                
                                # Check if syllable overlaps with song segment
                                if seg_start < song_end_ms and seg_end > song_start_ms:
                                    # Calculate relative timing within the song segment
                                    rel_start = max(0, seg_start - song_start_ms)
                                    rel_end = min(song_end_ms - song_start_ms, seg_end - song_start_ms)
                                    
                                    syllables_in_segment.append({
                                        'label': segment['label'],
                                        'rel_start': rel_start,
                                        'rel_end': rel_end
                                    })
                            
                            if syllables_in_segment:
                                # Group syllables by mapped label with relative timings
                                label_groups = defaultdict(list)
                                for syl in syllables_in_segment:
                                    mapped_label = label_mapping[syl['label']]
                                    label_groups[mapped_label].append([syl['rel_start'], syl['rel_end']])
                                
                                # Create syllable onsets/offsets in milliseconds (relative)
                                syllable_ms = {}
                                syllable_timebins = {}
                                
                                for label, label_segments in label_groups.items():
                                    syllable_ms[label] = label_segments
                                    # For timebins, we'll use the same values as ms for now
                                    syllable_timebins[label] = [[s[0], s[1]] for s in label_segments]
                                
                                # Create filename with segment index before .wav extension
                                filename_base = filename.replace('.wav', '')
                                segment_filename = f"{filename_base}_{seg_idx}.wav"
                                
                                result_entry = {
                                    "file_name": segment_filename,
                                    "creation_date": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
                                    "song_present": True,
                                    "syllable_onsets_offsets_ms": syllable_ms,
                                    "syllable_onsets_offsets_timebins": syllable_timebins
                                }
                                
                                decoded_db_data["results"].append(result_entry)
                    else:
                        # No song segments found, create entry with all syllables as absolute timing
                        log.warning(f"No song segments found for {filename}, using absolute timing")
                        
                        # Group segments by mapped label
                        label_groups = defaultdict(list)
                        for segment in segments:
                            mapped_label = label_mapping[segment['label']]
                            label_groups[mapped_label].append([segment['onset_ms'], segment['offset_ms']])
                        
                        # Create syllable onsets/offsets in milliseconds
                        syllable_ms = {}
                        syllable_timebins = {}
                        
                        for label, label_segments in label_groups.items():
                            syllable_ms[label] = label_segments
                            syllable_timebins[label] = [[s[0], s[1]] for s in label_segments]
                        
                        result_entry = {
                            "file_name": filename,
                            "creation_date": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
                            "song_present": True,
                            "syllable_onsets_offsets_ms": syllable_ms,
                            "syllable_onsets_offsets_timebins": syllable_timebins
                        }
                        
                        decoded_db_data["results"].append(result_entry)
                else:
                    result_entry = {
                        "file_name": filename,
                        "creation_date": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
                        "song_present": False,
                        "error": "No segments found",
                        "syllable_onsets_offsets_ms": {},
                        "syllable_onsets_offsets_timebins": {}
                    }
                    
                    decoded_db_data["results"].append(result_entry)
            
            # Sort by filename for consistent output
            decoded_db_data["results"].sort(key=lambda x: x['file_name'])
            
            log.info(f"Writing decoded database JSON file: {decoded_db_path}")
            
            with open(decoded_db_path, 'w') as jsonfile:
                json.dump(decoded_db_data, jsonfile, indent=4)
        
        log.info(f"Conversion complete! Processed {len(file_data)} files")
        
        # Print summary statistics
        files_with_song = sum(1 for segments in file_data.values() if segments)
        total_segments = sum(len(segments) for segments in file_data.values())
        
        log.info(f"Summary:")
        log.info(f"  - Files with song: {files_with_song}")
        log.info(f"  - Files without song: {len(file_data) - files_with_song}")
        log.info(f"  - Total segments: {total_segments}")
        
        # QC Checks
        if song_detection_path:
            with open(song_detection_path, 'r') as f:
                song_data = json.load(f)
            
            songs_with_segments = sum(1 for entry in song_data if entry.get('segments'))
            log.info(f"QC Check - Song detection entries with segments: {songs_with_segments}/{len(song_data)}")
            
            # Check a few examples
            for i, entry in enumerate(song_data[:3]):
                if entry.get('segments'):
                    log.info(f"QC Example {i+1}: {entry['filename']} has {len(entry['segments'])} segments")
                    for j, seg in enumerate(entry['segments'][:2]):  # Show first 2 segments
                        log.info(f"  Segment {j}: {seg['onset_ms']:.1f}ms - {seg['offset_ms']:.1f}ms")
        
        if decoded_db_path:
            with open(decoded_db_path, 'r') as f:
                decoded_data = json.load(f)
            
            entries_with_syllables = sum(1 for entry in decoded_data['results'] if entry.get('syllable_onsets_offsets_ms'))
            log.info(f"QC Check - Decoded database entries with syllables: {entries_with_syllables}/{len(decoded_data['results'])}")
            
            # Check a few examples
            for i, entry in enumerate(decoded_data['results'][:3]):
                if entry.get('syllable_onsets_offsets_ms'):
                    syllables = entry['syllable_onsets_offsets_ms']
                    total_syllable_segments = sum(len(segments) for segments in syllables.values())
                    log.info(f"QC Example {i+1}: {entry['file_name']} has {len(syllables)} syllable types, {total_syllable_segments} total segments")
                    for syl_id, segments in list(syllables.items())[:2]:  # Show first 2 syllable types
                        log.info(f"  Syllable {syl_id}: {len(segments)} segments")
                        if segments:
                            log.info(f"    First segment: {segments[0][0]:.1f}ms - {segments[0][1]:.1f}ms")
        
    except FileNotFoundError:
        log.error(f"CSV file not found: {csv_file_path}")
        raise
    except Exception as e:
        log.error(f"Error processing file: {e}")
        raise


def load_config(config_path):
    """Load configuration from YAML file."""
    try:
        with open(config_path, 'r') as f:
            config = yaml.safe_load(f)
        log.info(f"Loaded configuration from {config_path}")
        return config
    except Exception as e:
        log.error(f"Error loading config file {config_path}: {e}")
        return None


def process_config_mode(config):
    """Process files based on configuration file."""
    mode = config.get("mode", "batch")
    input_dir = config.get("input_directory")
    output_dir = config.get("output_directory", "output")
    
    # Create output directory if it doesn't exist
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    
    # Get processing parameters
    step_size = config.get("step_size", 119)
    nfft = config.get("nfft", 1024)
    gap_threshold_ms = config.get("gap_threshold_ms", 500)
    
    # Generate output filenames
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    song_detection_file = config.get("song_detection_filename", f"song_detection_{timestamp}.json")
    decoded_db_file = config.get("decoded_db_filename", f"decoded_database_{timestamp}.json")
    
    song_detection_path = os.path.join(output_dir, song_detection_file)
    decoded_db_path = os.path.join(output_dir, decoded_db_file)
    
    log.info(f"Processing mode: {mode}")
    log.info(f"Input directory: {input_dir}")
    log.info(f"Output directory: {output_dir}")
    log.info(f"Song detection output: {song_detection_path}")
    log.info(f"Decoded database output: {decoded_db_path}")
    
    if mode == "batch":
        # Batch mode: process all CSV files in bird directories
        log.info(f"Starting batch mode processing from directory: {input_dir}")
        
        # Discover CSV files in bird directories
        csv_files_list = discover_csv_files(input_dir)
        
        if not csv_files_list:
            log.error("No CSV files found in bird directories")
            return
        
        # Process all CSV files
        convert_csv_to_formats_batch(
            csv_files_list,
            song_detection_path, 
            decoded_db_path, 
            step_size, 
            nfft,
            gap_threshold_ms
        )
    elif mode == "single":
        # Single file mode: process one CSV file
        csv_file = config.get("csv_file")
        if not csv_file:
            log.error("csv_file must be specified in config for single mode")
            return
            
        log.info(f"Starting single file mode processing: {csv_file}")
        
        convert_csv_to_formats(
            csv_file, 
            song_detection_path, 
            decoded_db_path, 
            step_size, 
            nfft,
            gap_threshold_ms
        )
    else:
        log.error(f"Invalid mode: {mode}. Must be 'single' or 'batch'")


def main():
    """Main function to handle configuration file."""
    parser = argparse.ArgumentParser(
        description="Convert CSV syllable annotations to song detection JSON and/or decoded database JSON format using YAML configuration"
    )
    
    parser.add_argument(
        "--config", 
        default="config/csv_converter_config.yaml",
        help="Path to YAML configuration file (default: config/csv_converter_config.yaml)"
    )
    
    args = parser.parse_args()
    
    # Load and process configuration
    config = load_config(args.config)
    if config is None:
        return
    
    process_config_mode(config)


if __name__ == "__main__":
    main()
