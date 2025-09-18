#!/usr/bin/env python
"""
simple_wav_visualizer.py
========================
Simple visualizer for random wav files from a directory.
Creates spectrogram panels of randomly sampled wav files.
"""

from __future__ import annotations
import argparse
import random
from pathlib import Path

import numpy as np
import matplotlib.pyplot as plt
import soundfile as sf
from scipy.signal import spectrogram

# ───────── tunables ──────────
ROW_DUR         = 10.0        # seconds per horizontal lane
SPEC_NPERSEG    = 1024
SPEC_NOVERLAP   = 512
SPEC_VMIN, SPEC_VMAX = -90, -20   # dB colour‑range


# ────────────────── helpers ──────────────────
def _draw_segment(ax, audio, sr, offset, dur):
    """Draw a greyscale spectrogram of `audio[0:dur]` at x‑offset `offset`."""
    if dur <= 0:
        return
    
    audio_segment = audio[: int(round(dur * sr))]
    if len(audio_segment) == 0:
        return
        
    # Adjust nperseg if audio is too short
    nperseg = min(SPEC_NPERSEG, len(audio_segment))
    if nperseg == 0:
        return
        
    f, t, S = spectrogram(
        audio_segment,
        fs=sr, nperseg=nperseg, noverlap=SPEC_NOVERLAP,
        scaling="spectrum", mode="magnitude",
    )
    
    if S.size == 0:
        return
        
    S_db = 20 * np.log10(S + 1e-12)
    ax.pcolormesh(
        offset + t, f, S_db,
        shading="auto", cmap="gray_r",
        vmin=SPEC_VMIN, vmax=SPEC_VMAX,
    )


def _save_legend(out_dir: Path):
    """One‑off legend PNG."""
    fig, ax = plt.subplots(figsize=(3, 1.5))
    ax.axis("off")
    handles = [
        plt.Line2D([0], [0], color="red", ls="--", lw=2,
                   label="File boundary"),
    ]
    ax.legend(handles=handles, frameon=False, loc="center")
    fig.savefig(out_dir / "visualizer_key.png", dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"[INFO] Saved {(out_dir/'visualizer_key.png').resolve()}")


# ────────────────── core engine ──────────────────
def build_wav_panels(wav_dir: str | Path,
                     *,
                     sr: int = 44_100,
                     rows_per_fig: int = 6,
                     max_files: int = 50,
                     output_dir: str | Path = None):
    """
    Create spectrogram panels from random wav files in a directory.
    
    Args:
        wav_dir: Directory containing wav files
        sr: Expected sample rate
        rows_per_fig: Number of spectrogram rows per figure
        max_files: Maximum number of files to process
        output_dir: Output directory (defaults to 'wav_panels')
    """
    wav_dir = Path(wav_dir)
    
    if not wav_dir.exists():
        raise FileNotFoundError(f"Directory not found: {wav_dir}")
    
    # Find all wav files recursively
    wav_files = list(wav_dir.rglob("*.wav"))
    if not wav_files:
        # Try other audio formats recursively
        wav_files = list(wav_dir.rglob("*.flac")) + list(wav_dir.rglob("*.mp3"))
    
    if not wav_files:
        raise FileNotFoundError(f"No audio files found in {wav_dir} or its subdirectories")
    
    print(f"[INFO] Found {len(wav_files)} audio files")
    
    # Randomly sample files
    if max_files and len(wav_files) > max_files:
        wav_files = random.sample(wav_files, max_files)
        print(f"[INFO] Randomly sampled {max_files} files")
    else:
        random.shuffle(wav_files)
        print(f"[INFO] Using all {len(wav_files)} files (shuffled)")
    
    # Create output directory
    if output_dir is None:
        output_dir = Path("plots/simple_wav_visualizer_panels")
    else:
        output_dir = Path(output_dir)
    
    output_dir.mkdir(parents=True, exist_ok=True)
    print(f"[INFO] Output directory: {output_dir.resolve()}")
    
    # Process files
    _process_wav_files(wav_files, output_dir, sr, rows_per_fig)


def _process_wav_files(wav_files, output_dir, sr, rows_per_fig):
    """Process a list of wav files and save spectrogram panels."""
    file_idx, file_progress, fig_no = 0, 0.0, 1
    legend_done = False
    
    print(f"[INFO] Starting to generate spectrogram panels for {len(wav_files)} files...")

    while file_idx < len(wav_files):
        fig, axes = plt.subplots(
            rows_per_fig, 1,
            figsize=(10, 2 * rows_per_fig),
            sharex=True, constrained_layout=True,
        )
        axes = np.atleast_1d(axes)

        for ax in axes:
            if file_idx >= len(wav_files):
                ax.axis("off")
                continue

            offset, titles = 0.0, []
            while offset < ROW_DUR and file_idx < len(wav_files):
                wav_path = wav_files[file_idx]

                # ─── lazy‑load WAV once per recording ───
                if file_progress == 0.0:
                    try:
                        audio_full, sr_file = sf.read(wav_path)
                        if audio_full.ndim > 1:
                            audio_full = audio_full.mean(axis=1)
                        if sr_file != sr:
                            print(f"[WARN] {wav_path.name}: "
                                  f"sr {sr_file} ≠ {sr}; using {sr_file}")
                            sr = sr_file
                    except Exception as e:
                        print(f"[ERROR] Could not read {wav_path}: {e}")
                        file_idx += 1
                        continue

                # Get file duration
                duration_seconds = len(audio_full) / sr
                remaining = duration_seconds - file_progress
                seg_dur   = min(remaining, ROW_DUR - offset)

                # slice audio for this row fragment
                start_idx = int(round(file_progress * sr))
                seg_audio = audio_full[
                    start_idx : start_idx + int(round(seg_dur * sr))
                ]
                _draw_segment(ax, seg_audio, sr, offset, seg_dur)

                # advance cursors
                file_progress += seg_dur
                offset       += seg_dur

                finished = abs(file_progress - duration_seconds) < 1e-6
                if finished:
                    ax.axvline(offset, color="red", ls="--", lw=1.0, zorder=6)
                    titles.append(wav_path.name)
                    file_idx     += 1
                    file_progress = 0.0

            # aesthetics
            ax.set_xlim(0, ROW_DUR)
            ax.set_ylim(0, 10_000)
            ax.set_yticks([0, 2500, 5000, 7500, 10_000])
            ax.set_ylabel("Freq [Hz]")
            ax.tick_params(labelsize=8)
            if titles:
                ax.set_title(" + ".join(titles), fontsize=9, pad=4)

        axes[-1].set_xlabel("Time [s]")
        fig.suptitle(f"Wav file spectrogram panel {fig_no}", fontsize=12)
        out_png = output_dir / f"wav_panel_{fig_no:03d}.png"
        fig.savefig(out_png, dpi=300)
        plt.close(fig)
        print(f"[INFO] Saved {out_png.resolve()} (panel {fig_no}, processed {file_idx}/{len(wav_files)} files)")

        if not legend_done:
            _save_legend(output_dir)
            legend_done = True

        fig_no += 1


# ────────────────── CLI entrypoint ──────────────────
if __name__ == "__main__":
    ap = argparse.ArgumentParser(
        description="Simple visualizer for random wav files from a directory."
    )
    ap.add_argument("wav_dir", type=Path,
                    help="Directory containing wav files")
    ap.add_argument("--sr",         default=44_100, type=int,
                    help="Expected sample rate (overridden if WAV differs).")
    ap.add_argument("--rows",       default=6, type=int, dest="rows_per_fig",
                    help="Spectrogram rows per PNG.")
    ap.add_argument("--max_files", default=50, type=int,
                    help="Maximum number of files to process.")
    ap.add_argument("--output_dir", default=None, type=Path,
                    help="Output directory (defaults to 'plots/simple_wav_visualizer_panels').")
    args = ap.parse_args()

    build_wav_panels(
        args.wav_dir,
        sr=args.sr,
        rows_per_fig=args.rows_per_fig,
        max_files=args.max_files,
        output_dir=args.output_dir,
    ) 