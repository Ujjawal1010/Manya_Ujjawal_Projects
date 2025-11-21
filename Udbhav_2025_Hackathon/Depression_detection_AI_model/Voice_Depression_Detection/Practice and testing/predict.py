import os
import sys
import joblib
import numpy as np
import pandas as pd
import librosa
import warnings
warnings.filterwarnings("ignore")

MODEL_PATH = "xgb_model.pkl"
SCALER_PATH = "scaler.pkl"
FEATURE_COLUMNS_PATH = "feature_columns.pkl"
TRAIN_MEANS_PATH = "train_feature_means.pkl" 

def load_or_exit(path, name):
    if not os.path.exists(path):
        print(f"❌ Required file not found: {path}  (expected {name})")
        sys.exit(1)
    return joblib.load(path)

model = load_or_exit(MODEL_PATH, "model")
scaler = load_or_exit(SCALER_PATH, "scaler")
feature_columns = load_or_exit(FEATURE_COLUMNS_PATH, "feature_columns")

train_means = None
if os.path.exists(TRAIN_MEANS_PATH):
    train_means = joblib.load(TRAIN_MEANS_PATH)
    if isinstance(train_means, (pd.Series, pd.DataFrame)):
        train_means = pd.Series(train_means).squeeze()
else:
    train_means = None


threshold = 0.5

def extract_features(file_path, sr=16000, n_mfcc=13):
    y, sr = librosa.load(file_path, sr=sr)
    try:
        f0_all = librosa.yin(y, fmin=80, fmax=400, sr=sr)
        f0 = f0_all[f0_all > 0] if np.any(f0_all > 0) else np.array([0.0])
    except Exception:
        f0 = np.array([0.0])

    rms = librosa.feature.rms(y=y)[0] if y.size else np.array([0.0])

    try:
        harmonic, percussive = librosa.effects.hpss(y)
        hnr = (np.mean(harmonic**2) / (np.mean(percussive**2) + 1e-12))
    except Exception:
        hnr = 0.0

    mfccs = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=n_mfcc) if y.size else np.zeros((n_mfcc, 1))

    intervals = librosa.effects.split(y, top_db=30) if y.size else np.empty((0,2), dtype=int)
    total_duration = librosa.get_duration(y=y, sr=sr) if y.size else 0.0
    voiced_time = sum((end - start) for start, end in intervals) / sr if intervals.size else 0.0
    pause_time = max(0.0, total_duration - voiced_time)
    num_pauses = max(0, len(intervals) - 1) if intervals.size else 0
    mean_pause_duration = (pause_time / num_pauses) if num_pauses > 0 else 0.0
    pause_ratio = (pause_time / total_duration) if total_duration > 0 else 0.0

    feats = {}
    feats["f0_mean"] = float(np.mean(f0))
    feats["f0_median"] = float(np.median(f0))
    feats["f0_std"] = float(np.std(f0))
    feats["f0_min"] = float(np.min(f0))
    feats["f0_max"] = float(np.max(f0))

    feats["rms_mean"] = float(np.mean(rms))
    feats["rms_std"] = float(np.std(rms))
    feats["rms_max"] = float(np.max(rms))

    feats["hnr_mean"] = float(hnr)

    feats["duration"] = float(total_duration)
    feats["voiced_fraction"] = float(voiced_time / total_duration) if total_duration > 0 else 0.0
    feats["num_pauses"] = int(num_pauses)
    feats["total_pause_duration"] = float(pause_time)
    feats["mean_pause_duration"] = float(mean_pause_duration)
    feats["pause_ratio"] = float(pause_ratio)

    for i in range(mfccs.shape[0]):
        feats[f"mfcc_{i+1}_mean"] = float(np.mean(mfccs[i]))
        feats[f"mfcc_{i+1}_std"]  = float(np.std(mfccs[i]))

    return feats

def main():
    file_path = input("Enter the path or name of the .wav file to predict: ").strip()
    if not os.path.exists(file_path):
        print(f"❌ File not found: {file_path}")
        return

    print(f"✅ File loaded: {file_path}")
    feat_dict = extract_features(file_path)
    X_new = pd.DataFrame([feat_dict], columns=feature_columns)

    if train_means is not None:
        fill_values = {}
        for c in feature_columns:
            if c in train_means.index:
                fill_values[c] = train_means[c]
            else:
                fill_values[c] = 0.0
        X_new = X_new.fillna(pd.Series(fill_values))
    else:
        X_new = X_new.fillna(0.0)

    X_new.replace([np.inf, -np.inf], 0.0, inplace=True)

    try:
        X_new_scaled = scaler.transform(X_new)
    except ValueError as e:
        print("❌ Feature mismatch or shape error when scaling:")
        print(str(e))
        print("Columns in new sample:", list(X_new.columns))
        print("Expected columns:", feature_columns)
        return

    if hasattr(model, "predict_proba"):
        probs = model.predict_proba(X_new_scaled)[0]
        # find the column index corresponding to label '1' (Depressed)
        try:
            idx_one = list(model.classes_).index(1)
        except ValueError:
            # fallback: if class '1' not found, assume last column is class 1
            idx_one = -1
        prob = float(probs[idx_one])
    else:
        pred = model.predict(X_new_scaled)[0]
        prob = float(pred)


    label = "Depressed" if prob >= threshold else "Healthy"

    print("\n---------------------------")
    print(f"Predicted Label: {label}")
    print(f"Confidence (probability of depressed): {prob:.3f}")
    print(f"Decision threshold used: {threshold:.3f}")
    print("---------------------------\n")

if __name__ == "__main__":
    main()
