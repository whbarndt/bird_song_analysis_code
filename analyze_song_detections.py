#!/usr/bin/env python3
"""
Script to analyze song detection JSON files and calculate statistics.
Outputs results to a CSV file in the stats directory organized by bird species.
All output is logged to a file in the logging directory.
"""

import json
import os
import glob
import csv
import argparse
import sys
import logging
from datetime import datetime
from pathlib import Path
import statistics

def setup_logging(bird_species, input_dir):
    """
    Set up logging to file.
    
    Args:
        bird_species (str): Bird species name
        input_dir (str): Input directory path
        
    Returns:
        logging.Logger: Configured logger
    """
    # Create logging directory if it doesn't exist
    logging_dir = Path('logging')
    logging_dir.mkdir(exist_ok=True)
    
    # Create log filename with timestamp
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_filename = f"{bird_species}_song_detection_analysis_{timestamp}.log"
    log_file_path = logging_dir / log_filename
    
    # Configure logging
    logger = logging.getLogger(f"{bird_species}_analysis")
    logger.setLevel(logging.INFO)
    
    # Create file handler
    file_handler = logging.FileHandler(log_file_path)
    file_handler.setLevel(logging.INFO)
    
    # Create formatter
    formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
    file_handler.setFormatter(formatter)
    
    # Add handler to logger
    logger.addHandler(file_handler)
    
    # Log initial information
    logger.info(f"Log file created: {log_file_path}")
    logger.info(f"Analysis started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info(f"Input directory: {input_dir}")
    logger.info(f"Bird species: {bird_species}")
    logger.info("-" * 80)
    
    return logger

def get_bird_species_from_path(input_dir):
    """
    Extract bird species from the input directory path.
    
    Args:
        input_dir (str): Path to the input directory
        
    Returns:
        str: Bird species name (e.g., 'CAN' for canaries)
    """
    path = Path(input_dir)
    
    # Look for bird species in the path components
    # Common patterns: song_detection_data/BIRD_NAME/ or similar
    for part in path.parts:
        if part in ['CAN', 'ZF', 'BF']:  # Add more species as needed
            return part
    
    # If no known species found, use the last directory name
    return path.name

def is_song_detection_file(json_file_path, logger):
    """
    Check if a JSON file contains song detection data.
    
    Args:
        json_file_path (str): Path to the JSON file
        logger: Logger instance
        
    Returns:
        bool: True if it's a song detection file, False otherwise
    """
    try:
        with open(json_file_path, 'r') as f:
            data = json.load(f)
        
        # Check if it's a list (song detection files are lists of song data)
        if not isinstance(data, list):
            return False
        
        # Check if the first item has the expected structure
        if len(data) == 0:
            return False
        
        first_item = data[0]
        required_keys = ['filename', 'song_present', 'segments']
        
        # Check if it has the required keys
        if not all(key in first_item for key in required_keys):
            return False
        
        # Check if segments is a list and has the expected structure
        segments = first_item.get('segments', [])
        if not isinstance(segments, list):
            return False
        
        if len(segments) > 0:
            segment = segments[0]
            segment_keys = ['onset_ms', 'offset_ms']
            if not all(key in segment for key in segment_keys):
                return False
        
        return True
        
    except Exception as e:
        logger.error(f"Error checking file format for {json_file_path}: {e}")
        return False

def analyze_song_detection_file(json_file_path, logger):
    """
    Analyze a single song detection JSON file and return statistics.
    
    Args:
        json_file_path (str): Path to the JSON file
        logger: Logger instance
        
    Returns:
        dict: Dictionary containing various statistics
    """
    try:
        with open(json_file_path, 'r') as f:
            data = json.load(f)
        
        # Initialize statistics
        total_duration_ms = 0
        song_count = 0
        segment_count = 0
        durations = []
        songs_with_multiple_segments = 0
        
        # Process each song detection
        for song_data in data:
            if song_data.get('song_present', False):
                song_count += 1
                segments = song_data.get('segments', [])
                segment_count += len(segments)
                
                # Check if this song has multiple segments
                if len(segments) > 1:
                    songs_with_multiple_segments += 1
                
                # Calculate duration for each segment
                for segment in segments:
                    onset_ms = segment.get('onset_ms', 0)
                    offset_ms = segment.get('offset_ms', 0)
                    duration_ms = offset_ms - onset_ms
                    
                    if duration_ms > 0:  # Only count valid durations
                        total_duration_ms += duration_ms
                        durations.append(duration_ms)
        
        # Calculate additional statistics
        avg_duration_ms = statistics.mean(durations) if durations else 0
        median_duration_ms = statistics.median(durations) if durations else 0
        min_duration_ms = min(durations) if durations else 0
        max_duration_ms = max(durations) if durations else 0
        std_duration_ms = statistics.stdev(durations) if len(durations) > 1 else 0
        
        # Convert to seconds for readability
        total_duration_sec = total_duration_ms / 1000
        avg_duration_sec = avg_duration_ms / 1000
        median_duration_sec = median_duration_ms / 1000
        min_duration_sec = min_duration_ms / 1000
        max_duration_sec = max_duration_ms / 1000
        std_duration_sec = std_duration_ms / 1000
        
        return {
            'filename': os.path.basename(json_file_path),
            'total_duration_sec': total_duration_sec,
            'total_duration_hours': total_duration_sec / 3600,
            'song_count': song_count,
            'segment_count': segment_count,
            'avg_duration_sec': avg_duration_sec,
            'median_duration_sec': median_duration_sec,
            'min_duration_sec': min_duration_sec,
            'max_duration_sec': max_duration_sec,
            'std_duration_sec': std_duration_sec,
            'songs_with_multiple_segments': songs_with_multiple_segments,
            'avg_segments_per_song': segment_count / song_count if song_count > 0 else 0
        }
        
    except Exception as e:
        logger.error(f"Error processing {json_file_path}: {e}")
        return {
            'filename': os.path.basename(json_file_path),
            'total_duration_sec': 0,
            'total_duration_hours': 0,
            'song_count': 0,
            'segment_count': 0,
            'avg_duration_sec': 0,
            'median_duration_sec': 0,
            'min_duration_sec': 0,
            'max_duration_sec': 0,
            'std_duration_sec': 0,
            'songs_with_multiple_segments': 0,
            'avg_segments_per_song': 0
        }

def get_bird_identifier(filename):
    """
    Extract bird identifier from filename (e.g., R01, USA5508, etc.).
    
    Args:
        filename (str): The JSON filename
        
    Returns:
        str: Bird identifier
    """
    # Remove the _song_detection.json suffix
    base_name = filename.replace('_song_detection.json', '')
    
    # Extract the bird identifier (usually the first part before underscore)
    if '_' in base_name:
        bird_id = base_name.split('_')[0]
    else:
        bird_id = base_name
    
    return bird_id

def get_parent_folder_name(input_dir):
    """
    Extract the parent folder name from the input directory path.
    
    Args:
        input_dir (str): Path to the input directory
        
    Returns:
        str: Parent folder name (e.g., 'GLABSSD_baseline')
    """
    path = Path(input_dir)
    return path.name

def main():
    """Main function to analyze all JSON files and output results."""
    
    # Parse command line arguments
    parser = argparse.ArgumentParser(description='Analyze song detection JSON files and output statistics')
    parser.add_argument('input_dir', help='Directory containing song detection JSON files to analyze')
    parser.add_argument('--output-dir', default='output/stats', help='Output directory for statistics (default: output/stats)')
    
    args = parser.parse_args()
    
    # Validate input directory
    input_dir = Path(args.input_dir)
    if not input_dir.exists():
        print(f"Error: Input directory '{input_dir}' does not exist")
        sys.exit(1)
    
    if not input_dir.is_dir():
        print(f"Error: '{input_dir}' is not a directory")
        sys.exit(1)
    
    # Get bird species from input directory
    bird_species = get_bird_species_from_path(input_dir)
    
    # Get parent folder name for CSV filename
    parent_folder_name = get_parent_folder_name(input_dir)
    
    # Set up logging
    logger = setup_logging(bird_species, input_dir)
    
    try:
        logger.info(f"Detected bird species: {bird_species}")
        logger.info(f"Parent folder: {parent_folder_name}")
        
        # Create output directory structure
        output_dir = Path(args.output_dir)
        bird_stats_dir = output_dir / bird_species
        bird_stats_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"Output will be saved to: {bird_stats_dir}")
        
        # Find all JSON files in the input directory
        all_json_files = list(input_dir.glob('*.json'))
        
        if not all_json_files:
            logger.warning(f"No JSON files found in {input_dir}")
            return
        
        logger.info(f"Found {len(all_json_files)} JSON files")
        
        # Filter for song detection files
        song_detection_files = []
        for json_file in all_json_files:
            logger.info(f"Checking {json_file.name}...")
            if is_song_detection_file(json_file, logger):
                song_detection_files.append(json_file)
                logger.info(f"  ✓ Valid song detection file")
            else:
                logger.info(f"  ✗ Skipping (not a song detection file)")
        
        if not song_detection_files:
            logger.warning("No valid song detection JSON files found")
            return
        
        logger.info(f"\nFound {len(song_detection_files)} valid song detection files")
        
        # Analyze each file and create individual CSV files
        total_stats = {
            'total_duration_sec': 0,
            'total_songs': 0,
            'total_segments': 0,
            'total_files': len(song_detection_files)
        }
        
        # Collect all results for the combined CSV
        all_results = []
        
        for json_file in song_detection_files:
            logger.info(f"Analyzing {json_file.name}...")
            stats = analyze_song_detection_file(json_file, logger)
            all_results.append(stats)
            
            # Accumulate totals for summary
            total_stats['total_duration_sec'] += stats['total_duration_sec']
            total_stats['total_songs'] += stats['song_count']
            total_stats['total_segments'] += stats['segment_count']
        
        # Create combined CSV file with all results
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        combined_csv_file = bird_stats_dir / f"{parent_folder_name}_{bird_species}_song_detection_analysis_{timestamp}.csv"
        
        # Write combined results to CSV
        with open(combined_csv_file, 'w', newline='') as csvfile:
            fieldnames = [
                'filename',
                'total_duration_sec',
                'total_duration_hours',
                'song_count',
                'segment_count',
                'avg_duration_sec',
                'median_duration_sec',
                'min_duration_sec',
                'max_duration_sec',
                'std_duration_sec',
                'songs_with_multiple_segments',
                'avg_segments_per_song'
            ]
            
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            
            for result in all_results:
                writer.writerow(result)
        
        logger.info(f"Combined CSV created: {combined_csv_file.name}")
        logger.info(f"Total rows in CSV: {len(all_results)}")
        
        # Print summary
        logger.info(f"\nAnalysis complete! Combined CSV saved to: {combined_csv_file}")
        logger.info(f"\nSummary:")
        logger.info(f"Bird species: {bird_species}")
        logger.info(f"Parent folder: {parent_folder_name}")
        logger.info(f"Total files analyzed: {total_stats['total_files']}")
        
        total_duration = total_stats['total_duration_sec']
        total_songs = total_stats['total_songs']
        total_segments = total_stats['total_segments']
        
        logger.info(f"Total song duration across all files: {total_duration:.2f} seconds ({total_duration/60:.2f} minutes)")
        logger.info(f"Total songs detected: {total_songs}")
        logger.info(f"Total segments detected: {total_segments}")
        
        if total_songs > 0:
            logger.info(f"Average segments per song: {total_segments/total_songs:.2f}")
        
        logger.info(f"\nAnalysis completed at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        
    except Exception as e:
        logger.error(f"Unexpected error during analysis: {e}")
        raise

if __name__ == "__main__":
    main() 