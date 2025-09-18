#!/usr/bin/env python3
"""
Script to rename PNG files by extracting the last two parts of the filename
(hdbscan and number) and organizing them into a new folder.
"""

import os
import glob
import argparse
import shutil
from pathlib import Path


def rename_png_files(source_folder, output_folder_name):
    """
    Rename PNG files by extracting the last two parts of the filename
    and organize them into a new folder.
    
    Args:
        source_folder (str): Path to the folder containing PNG files
        output_folder_name (str): Name for the new output folder
    """
    # Create the output folder path
    source_path = Path(source_folder)
    output_folder = source_path.parent / output_folder_name
    
    # Create output folder if it doesn't exist
    output_folder.mkdir(exist_ok=True)
    print(f"Created output folder: {output_folder}")
    
    # Find all PNG files in the source folder (including subdirectories)
    png_pattern = str(source_path / "**/*.png")
    png_files = glob.glob(png_pattern, recursive=True)
    
    if not png_files:
        print(f"No PNG files found in {source_folder}")
        return
    
    print(f"Found {len(png_files)} PNG files")
    
    # Track used filenames to handle duplicates
    used_filenames = {}
    renamed_count = 0
    
    for png_file in png_files:
        # Get just the filename without path
        filename = Path(png_file).name
        
        # Split by underscores
        parts = filename.split('_')
        
        if len(parts) >= 2:
            # Take the last two parts
            last_two_parts = '_'.join(parts[-2:])
            
            # Handle duplicates by adding counter suffix
            base_filename = last_two_parts
            if base_filename in used_filenames:
                used_filenames[base_filename] += 1
                counter = used_filenames[base_filename]
                # Extract the number from the filename (e.g., "hdbscan_7" -> "7")
                if base_filename.startswith("hdbscan_"):
                    num_part = base_filename.split("_", 1)[1]
                    # Remove .png extension if present and add counter before it
                    if num_part.endswith('.png'):
                        num_part = num_part[:-4]  # Remove .png
                    new_filename = f"hdbscan_{num_part}_{counter}.png"
                else:
                    # Remove .png extension if present and add counter before it
                    if base_filename.endswith('.png'):
                        base_name = base_filename[:-4]  # Remove .png
                        new_filename = f"{base_name}_{counter}.png"
                    else:
                        new_filename = f"{base_filename}_{counter}"
            else:
                used_filenames[base_filename] = 1
                new_filename = base_filename
            
            # Create output path
            output_path = output_folder / new_filename
            
            # Copy the file with new name
            try:
                shutil.copy2(png_file, output_path)
                print(f"Renamed: {filename} -> {new_filename}")
                renamed_count += 1
            except Exception as e:
                print(f"Error copying {filename}: {e}")
        else:
            print(f"Skipping {filename}: filename doesn't have enough parts")
    
    print(f"\nSuccessfully renamed and copied {renamed_count} files to {output_folder}")


def main():
    parser = argparse.ArgumentParser(
        description="Rename PNG files by extracting the last two parts of the filename"
    )
    parser.add_argument(
        "output_folder_name",
        help="Name for the new output folder"
    )
    parser.add_argument(
        "--source",
        default="/home/hunter/Documents/GitHub/tweety_bert/imgs/selected_regions",
        help="Source folder containing PNG files (default: /home/hunter/Documents/GitHub/tweety_bert/imgs/selected_regions)"
    )
    
    args = parser.parse_args()
    
    # Check if source folder exists
    if not os.path.exists(args.source):
        print(f"Error: Source folder '{args.source}' does not exist")
        return
    
    rename_png_files(args.source, args.output_folder_name)


if __name__ == "__main__":
    main() 