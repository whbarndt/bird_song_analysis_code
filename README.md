# Bird Song Analysis Code

A collection of Python scripts for analyzing bird song data, including detection analysis, spectrogram generation, quality control, and data format conversion.

## Overview

This repository contains tools for processing and analyzing bird song recordings, with support for various data formats and visualization techniques.

## Scripts

### Core Analysis Scripts

- **`analyze_song_detections.py`** - Analyzes song detection JSON files and calculates statistics, outputting results to CSV files organized by bird species
- **`auto_hdbscan_spectrograms.py`** - Automatically generates spectrograms for HDBSCAN clustering results, sampling spectrograms from each cluster
- **`annotated_song_QC.py`** - Quality control tool for annotated song data
- **`csv_to_json_converter.py`** - Converts CSV files with syllable annotations to song detection JSON format and decoded database JSON format

### Visualization and Utility Scripts

- **`simple_wav_visualizer.py`** - Simple visualization tool for WAV audio files
- **`song_QC_visualiser.py`** - Visualization tool for song quality control
- **`rename_png_files.py`** - Utility script for renaming PNG files
- **`count_time_of_all_wav_files.py`** - Calculates total duration of WAV files in a directory

## Features

- **Flexible Configuration**: Uses YAML configuration files for pipeline inputs [[memory:7365121]]
- **Comprehensive Logging**: Uses structured logging with `log.info` and `log.error` for console output [[memory:7365110]]
- **Batch Processing**: Support for processing multiple files and directories
- **Quality Control**: Built-in QC tools for data validation
- **Visualization**: Multiple visualization tools for spectrograms and audio data
- **Format Conversion**: Convert between CSV, JSON, and other data formats

## Requirements

- Python 3.x
- NumPy
- Matplotlib
- PyYAML
- Additional dependencies as specified in individual scripts

## Usage

Most scripts support configuration via YAML files placed in a `config_file` folder [[memory:7365121]]. Configuration parameters can be modified through the config file rather than editing code directly [[memory:7365105]].

### Example Usage

```bash
# Analyze song detections
python analyze_song_detections.py

# Generate HDBSCAN spectrograms
python auto_hdbscan_spectrograms.py path/to/data.npz

# Convert CSV to JSON
python csv_to_json_converter.py --config path/to/config.yaml
```

## Environment

This project uses a micromamba environment named 'bird-conv' [[memory:5095362]]. Activate the environment before running scripts:

```bash
micromamba activate bird-conv
```

## Contributing

This is a research-focused repository for bird song analysis. For questions or contributions, please refer to the individual script documentation.

## License

Please check individual scripts for licensing information.
