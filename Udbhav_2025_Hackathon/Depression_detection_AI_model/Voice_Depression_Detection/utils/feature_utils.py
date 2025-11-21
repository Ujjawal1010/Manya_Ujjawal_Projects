import numpy as np
import librosa

def extract_features(file_path, sr=16000, n_mfcc=13):
    y, sr = librosa.load(file_path, sr=sr)

    # Fundamental frequency (pitch)
    try:
        f0 = librosa.yin(y, fmin=80, fmax=400)
        f0 = f0[f0 > 0] if np.any(f0 > 0) else np.array([0.0])
    except Exception:
        f0 = np.array([0.0])

    # RMS energy
    rms = librosa.feature.rms(y=y)[0]

    # HNR (harmonic-to-noise ratio proxy)
    harmonic, percussive = librosa.effects.hpss(y)
    hnr = np.mean(harmonic**2) / (np.mean(percussive**2) + 1e-6)

    # MFCCs
    mfccs = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=n_mfcc)

    # Pauses
    intervals = librosa.effects.split(y, top_db=30)
    total_duration = librosa.get_duration(y=y, sr=sr)
    voiced_time = sum((end - start) for start, end in intervals) / sr if intervals.size else 0.0
    pause_time = total_duration - voiced_time
    num_pauses = len(intervals)
    mean_pause_dur = (pause_time / num_pauses) if num_pauses else 0.0
    pause_ratio = pause_time / total_duration if total_duration > 0 else 0.0

    feats = {
        "f0_mean": np.mean(f0),
        "f0_median": np.median(f0),
        "f0_std": np.std(f0),
        "f0_min": np.min(f0),
        "f0_max": np.max(f0),
        "rms_mean": np.mean(rms),
        "hnr_mean": hnr,
        "num_pauses": num_pauses,
        "mean_pause_duration": mean_pause_dur,
        "pause_ratio": pause_ratio,
    }

    for i in range(mfccs.shape[0]):
        feats[f"mfcc_{i+1}_mean"] = np.mean(mfccs[i])
        feats[f"mfcc_{i+1}_std"] = np.std(mfccs[i])

    return feats
