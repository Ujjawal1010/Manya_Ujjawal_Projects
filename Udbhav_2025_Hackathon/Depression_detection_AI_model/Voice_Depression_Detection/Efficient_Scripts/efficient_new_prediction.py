import os
import sys
import joblib
import numpy as np
import pandas as pd
import librosa
import warnings
warnings.filterwarnings("ignore")

MODEL_PATH = "Efficient_Models/efficient_xgb_model.pkl"
SCALER_PATH = "Efficient_Models/efficient_scaler.pkl"
FEATURE_COLUMNS_PATH = "Efficient_Models/efficient_feature_columns.pkl"
TRAIN_MEANS_PATH = "Efficient_Models/efficient_train_feature_means.pkl"

DEBUG = False  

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
    if isinstance(train_means, (pd.DataFrame, pd.Series)):
        train_means = pd.Series(train_means).squeeze()
    else:
        try:
            train_means = pd.Series(train_means)
        except Exception:
            train_means = None
else:
    train_means = None

threshold = 0.5

def extract_features(file_path, sr=16000):
    y, sr = librosa.load(file_path, sr=sr)

    f0_std, f0_min = 0.0, 0.0

    try:
        f0_all = librosa.yin(y, fmin=80, fmax=400, sr=sr)
        f0 = f0_all[f0_all > 0]
        if f0.size > 0:
            f0_std = float(np.std(f0))
            f0_min = float(np.min(f0))
    except Exception as e:
        if DEBUG:
            print(f"⚠️ F0 extraction failed for {file_path}: {e}")

    return {"f0_std": f0_std, "f0_min": f0_min}

def main():
    file_path = input("Enter the path or name of the .wav file to predict: ").strip()
    if not os.path.exists(file_path):
        print(f"❌ File not found: {file_path}")
        return

    print(f"✅ File loaded: {file_path}")
    feat_dict = extract_features(file_path)

    X_new = pd.DataFrame([feat_dict], columns=feature_columns)

    if train_means is not None:
        if not isinstance(train_means, pd.Series):
            train_means = pd.Series(train_means)
        fill_series = train_means.reindex(feature_columns).fillna(0.0)
        X_new = X_new.fillna(fill_series)
    else:
        X_new = X_new.fillna(0.0)

    X_new.replace([np.inf, -np.inf], 0.0, inplace=True)

    if DEBUG:
        print("X_new columns:", list(X_new.columns))
        print("Any NaNs:", X_new.isna().any().any())
        print("Model classes_:", getattr(model, "classes_", None))

    try:
        X_new_scaled = scaler.transform(X_new)
    except ValueError as e:
        print("❌ Feature mismatch or shape error when scaling:")
        print(str(e))
        print("Columns in new sample:", list(X_new.columns))
        print("Expected columns:", feature_columns)
        return

    if hasattr(model, "predict_proba"):
        proba_all = model.predict_proba(X_new_scaled)[0]
        try:
            idx_one = list(model.classes_).index(1)
        except ValueError:
            idx_one = -1
        prob = float(proba_all[idx_one])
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
