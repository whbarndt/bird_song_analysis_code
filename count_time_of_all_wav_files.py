import os
import soundfile as sf

# Folder path (change if needed)
folder_path = '/home/hunter/Documents/bird-song-data/labeled_ZF_data'

# Initialize variables
total_duration_seconds = 0.0
all_sample_rates = set()
all_channels = set()
total_frames = 0  # Sum of frames (samples per channel) across all files
wav_file_count = 0

# Recursively iterate over all files in the folder
print(f"Searching for WAV files in: {folder_path}")
for root, dirs, files in os.walk(folder_path):
    for filename in files:
        if filename.endswith('.wav'):
            wav_path = os.path.join(root, filename)
            print(f"Processing {wav_path}...")
            
            try:
                # Load WAV metadata using soundfile
                info = sf.info(wav_path)
                # Add duration
                total_duration_seconds += info.duration
                # Collect sample rate and channels
                all_sample_rates.add(info.samplerate)
                all_channels.add(info.channels)
                # Calculate frames for this file
                frames = int(info.duration * info.samplerate)
                total_frames += frames
                wav_file_count += 1
                
            except Exception as e:
                print(f"Error processing {wav_path}: {e}")

# Output results
print(f"\n=== RESULTS ===")
print(f"Total WAV files found: {wav_file_count}")
print(f"Total duration: {total_duration_seconds:.2f} seconds")
print(f"Which is approximately {total_duration_seconds / 3600:.2f} hours")

if len(all_sample_rates) == 1:
    sr = next(iter(all_sample_rates))
    print(f"All files have the same sampling rate: {sr} Hz")
    # Total time = total_frames / sr (should match total_duration_seconds)
    print(f"Total number of samples (frames): {total_frames}")
    print(f"Total time calculated as total_samples / sampling_rate: {total_frames / sr:.2f} seconds")
else:
    print(f"Sampling rates vary: {all_sample_rates}")
    print("Cannot compute a single 'total samples / sampling rate' since rates differ.")
    print("Use the total duration calculated from individual files instead.")

if len(all_channels) == 1:
    print(f"All files have {next(iter(all_channels))} channels")
else:
    print(f"Channels vary: {all_channels}")

# Note: If channels > 1, the 'samples' might be interpreted as frames * channels for total data points.
# But for duration, it's always frames / sr.