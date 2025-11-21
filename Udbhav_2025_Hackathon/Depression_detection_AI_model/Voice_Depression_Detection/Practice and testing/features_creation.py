#!/usr/bin/env python3
"""
extract_features_from_splits.py

Scans a directory structured as:
  Splits/
    Train/Healthy/*.wav
    Train/Depressed/*.wav
    Validate/Healthy/*.wav
    Validate/Depressed/*.wav
    Test/Healthy/*.wav
    Test/Depressed/*.wav

For each WAV it computes the requested features:
  1. MFCCs (mean & std for first 13)
  2. Pitch (F0) statistics
  3. Jitter (local)
  4. Shimmer (local)
  5. HNR (mean)
  6. Energy (RMS) mean/std/max
  7. Speech rate (voiced fraction as proxy)
  8. Pauses (count, total duration, mean duration, pause ratio)
  9. Spectral features (centroid, bandwidth, rolloff, flux mean/std)

Output: a CSV file (default: features.csv) with one row per file.
First column: path (relative to base_dir). Then columns for features.

Dependencies:
  pip install numpy pandas librosa soundfile praat-parselmouth scipy

Usage:
  python extract_features_from_splits.py --base_dir Splits --out_csv features.csv

"""

import os
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
import librosa
import soundfile as sf
import parselmouth
import math
from scipy.spatial.distance import euclidean


# -------------------------------
# Helper feature functions
# -------------------------------

def safe_load(path, sr=16000):
    y, sr = librosa.load(path, sr=sr)
    return y, sr


def compute_mfcc_features(y, sr, n_mfcc=13, frame_length=400, hop_length=160):
    mfcc = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=n_mfcc, n_fft=frame_length, hop_length=hop_length)
    means = mfcc.mean(axis=1)
    stds = mfcc.std(axis=1)
    out = {}
    for i in range(n_mfcc):
        out[f"mfcc_{i+1}_mean"] = float(means[i])
        out[f"mfcc_{i+1}_std"] = float(stds[i])
    return out


def compute_rms(y, frame_length=400, hop_length=160):
    rms = librosa.feature.rms(y=y, frame_length=frame_length, hop_length=hop_length)[0]
    return {"rms_mean": float(rms.mean()),
            "rms_std": float(rms.std()),
            "rms_max": float(rms.max())}


def compute_spectral_features(y, sr, frame_length=400, hop_length=160):
    cent = librosa.feature.spectral_centroid(y=y, sr=sr, n_fft=frame_length, hop_length=hop_length)[0]
    bw = librosa.feature.spectral_bandwidth(y=y, sr=sr, n_fft=frame_length, hop_length=hop_length)[0]
    roll = librosa.feature.spectral_rolloff(y=y, sr=sr, n_fft=frame_length, hop_length=hop_length)[0]
    # Spectral flux: compute magnitude spectrogram and compute L2 between successive frames
    S = np.abs(librosa.stft(y, n_fft=frame_length, hop_length=hop_length))
    # normalize per frame to avoid scale differences
    S_norm = S / (np.linalg.norm(S, axis=0, keepdims=True) + 1e-8)
    flux = np.sqrt(np.sum(np.diff(S_norm, axis=1)**2, axis=0)) if S_norm.shape[1] > 1 else np.array([0.0])

    out = {
        "spec_centroid_mean": float(np.mean(cent)) if cent.size else float('nan'),
        "spec_centroid_std": float(np.std(cent)) if cent.size else float('nan'),
        "spec_bandwidth_mean": float(np.mean(bw)) if bw.size else float('nan'),
        "spec_bandwidth_std": float(np.std(bw)) if bw.size else float('nan'),
        "spec_rolloff_mean": float(np.mean(roll)) if roll.size else float('nan'),
        "spec_rolloff_std": float(np.std(roll)) if roll.size else float('nan'),
        "spec_flux_mean": float(np.mean(flux)) if flux.size else float('nan'),
        "spec_flux_std": float(np.std(flux)) if flux.size else float('nan')
    }
    return out


def compute_pauses_and_speech_rate(y, sr, top_db=30, min_pause_sec=0.15):
    # Use librosa.effects.split to find non-silent intervals
    intervals = librosa.effects.split(y, top_db=top_db)
    total_duration = len(y) / sr
    voiced_time = 0.0
    for s, e in intervals:
        voiced_time += (e - s) / sr
    pause_time = max(0.0, total_duration - voiced_time)
    # count pauses as gaps between voiced intervals longer than min_pause_sec
    num_pauses = 0
    pause_durations = []
    if len(intervals) > 1:
        for i in range(1, len(intervals)):
            gap = (intervals[i][0] - intervals[i-1][1]) / sr
            if gap >= min_pause_sec:
                num_pauses += 1
                pause_durations.append(gap)
    mean_pause = float(np.mean(pause_durations)) if pause_durations else 0.0
    pause_ratio = pause_time / total_duration if total_duration > 0 else 0.0
    voiced_fraction = voiced_time / total_duration if total_duration > 0 else 0.0
    return {
        "duration": float(total_duration),
        "voiced_fraction": float(voiced_fraction),
        "num_pauses": int(num_pauses),
        "total_pause_duration": float(pause_time),
        "mean_pause_duration": float(mean_pause),
        "pause_ratio": float(pause_ratio)
    }


def compute_pitch_jitter_shimmer_hnr(path):
    try:
        snd = parselmouth.Sound(path)
        # Pitch
        pitch = snd.to_pitch()
        f0_values = pitch.selected_array['frequency']
        f0_nonzero = f0_values[f0_values > 0]
        if f0_nonzero.size:
            f0_mean = float(np.mean(f0_nonzero))
            f0_std = float(np.std(f0_nonzero))
            f0_median = float(np.median(f0_nonzero))
            f0_min = float(np.min(f0_nonzero))
            f0_max = float(np.max(f0_nonzero))
        else:
            f0_mean = f0_std = f0_median = f0_min = f0_max = float('nan')

        # PointProcess for jitter/shimmer
        point_process = parselmouth.praat.call(snd, "To PointProcess (periodic, cc)", 75, 500)
        try:
            jitter_local = parselmouth.praat.call(point_process, "Get jitter (local)", 0, 0.02, 1.3)
        except Exception:
            jitter_local = float('nan')
        try:
            shimmer_local = parselmouth.praat.call([snd, point_process], "Get shimmer (local)", 0, 0.02, 1.3, 1.6)
        except Exception:
            shimmer_local = float('nan')

        # HNR (harmonicity)
        try:
            harmonicity = parselmouth.praat.call(snd, "To Harmonicity (cc)", 0.01, 75, 0.1, 1.0)
            hnr = parselmouth.praat.call(harmonicity, "Get mean", 0, 0)
        except Exception:
            hnr = float('nan')

        return {
            "f0_mean": f0_mean,
            "f0_std": f0_std,
            "f0_median": f0_median,
            "f0_min": f0_min,
            "f0_max": f0_max,
            "jitter_local": float(jitter_local) if jitter_local is not None else float('nan'),
            "shimmer_local": float(shimmer_local) if shimmer_local is not None else float('nan'),
            "hnr_mean": float(hnr) if hnr is not None else float('nan')
        }
    except Exception as e:
        # If parselmouth fails for some files, return NaNs but do not crash
        return {
            "f0_mean": float('nan'),
            "f0_std": float('nan'),
            "f0_median": float('nan'),
            "f0_min": float('nan'),
            "f0_max": float('nan'),
            "jitter_local": float('nan'),
            "shimmer_local": float('nan'),
            "hnr_mean": float('nan')
        }


# -------------------------------
# Main loop
# -------------------------------

def scan_and_extract(base_dir: str, out_csv: str, sr=16000):
    base = Path(base_dir)
    rows = []
    # Walk expected structure: Splits/{Train,Validate,Test}/{Healthy,Depressed}/*.wav
    splits = [p for p in base.iterdir() if p.is_dir()]
    for split_dir in sorted(splits):
        split_name = split_dir.name
        for label_dir in sorted(split_dir.iterdir()):
            if not label_dir.is_dir():
                continue
            label = label_dir.name
            for wav_path in sorted(label_dir.glob('**/*.wav')):
                rel_path = str(wav_path.relative_to(base))
                print(f"Processing {rel_path} ...")
                try:
                    y, _ = safe_load(str(wav_path), sr=sr)
                    # frame params
                    frame_length = int(0.025 * sr)
                    hop_length = int(0.010 * sr)

                    feats = {}
                    feats.update(compute_pauses_and_speech_rate(y, sr, top_db=30))
                    feats.update(compute_rms(y, frame_length=frame_length, hop_length=hop_length))
                    feats.update(compute_spectral_features(y, sr, frame_length=frame_length, hop_length=hop_length))
                    feats.update(compute_mfcc_features(y, sr, n_mfcc=13, frame_length=frame_length, hop_length=hop_length))

                    # parselmouth features (pitch, jitter, shimmer, hnr)
                    pm_feats = compute_pitch_jitter_shimmer_hnr(str(wav_path))
                    feats.update(pm_feats)

                    # assemble row (first column path, next features)
                    row = {"path": rel_path}
                    # append features in a consistent sorted order
                    for k in sorted(feats.keys()):
                        row[k] = feats[k]
                    # Optionally include label and split at the end for convenience
                    row["label"] = label
                    row["split"] = split_name

                    rows.append(row)
                except Exception as e:
                    print(f"Failed to process {rel_path}: {e}")

    # Build dataframe and write CSV
    if not rows:
        print("No rows processed. Exiting.")
        return
    df = pd.DataFrame(rows)
    # Ensure path is first column
    cols = list(df.columns)
    if cols[0] != 'path':
        cols.insert(0, cols.pop(cols.index('path')))
    df = df[cols]
    df.to_csv(out_csv, index=False)
    print(f"Wrote {len(df)} rows to {out_csv}")


# -------------------------------
# CLI
# -------------------------------

def main():
    parser = argparse.ArgumentParser(description="Extract audio features from folder splits and write CSV")
    parser.add_argument('--base_dir', type=str, default='Splits', help='Base directory containing Train/Validate/Test subfolders')
    parser.add_argument('--out_csv', type=str, default='features.csv', help='Output CSV filename')
    parser.add_argument('--sr', type=int, default=16000, help='Resample rate (Hz)')
    args = parser.parse_args()

    scan_and_extract(args.base_dir, args.out_csv, sr=args.sr)


if __name__ == '__main__':
    main()
