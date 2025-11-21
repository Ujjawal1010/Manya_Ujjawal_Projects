# run command: streamlit run app/streamlit_app.py
import sys
import os
import tempfile
import warnings
warnings.filterwarnings("ignore")

project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

import streamlit as st
import joblib
import numpy as np
import pandas as pd
import librosa

MODEL_PATH = os.path.join(project_root, "Models", "xgb_model.pkl")
SCALER_PATH = os.path.join(project_root, "Models", "scaler.pkl")
FEATURE_COLUMNS_PATH = os.path.join(project_root, "Models", "feature_columns.pkl")
TRAIN_MEANS_PATH = os.path.join(project_root, "Models", "train_feature_means.pkl")
THRESHOLD_PATH = os.path.join(project_root, "Models", "threshold.pkl")  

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

@st.cache_resource
def load_artifacts():
    if not os.path.exists(MODEL_PATH):
        raise FileNotFoundError(f"Model not found: {MODEL_PATH}")
    if not os.path.exists(SCALER_PATH):
        raise FileNotFoundError(f"Scaler not found: {SCALER_PATH}")
    if not os.path.exists(FEATURE_COLUMNS_PATH):
        raise FileNotFoundError(f"Feature columns not found: {FEATURE_COLUMNS_PATH}")

    model = joblib.load(MODEL_PATH)
    scaler = joblib.load(SCALER_PATH)
    feature_columns = joblib.load(FEATURE_COLUMNS_PATH)

    train_means = None
    if os.path.exists(TRAIN_MEANS_PATH):
        try:
            train_means = joblib.load(TRAIN_MEANS_PATH)
            if not isinstance(train_means, pd.Series):
                train_means = pd.Series(train_means).squeeze()
        except Exception:
            train_means = None

    threshold = 0.5
    if os.path.exists(THRESHOLD_PATH):
        try:
            threshold = float(joblib.load(THRESHOLD_PATH))
        except Exception:
            threshold = 0.5

    return model, scaler, feature_columns, train_means, float(threshold)

def reload_artifacts():
    try:
        st.cache_resource.clear()
    except Exception:
        pass
    st.experimental_rerun()

st.set_page_config(page_title="Voice Depression Detector", layout="centered")
st.title("🗣️ Voice Depression Detector (Streamlit)")

col1, col2 = st.columns([1, 1])
with col1:
    if st.button("Reload model artifacts"):
        reload_artifacts()
with col2:
    debug_mode = st.checkbox("Show debug info", value=False)

try:
    model, scaler, feature_columns, train_means, threshold = load_artifacts()
except Exception as e:
    st.error(f"Failed to load artifacts: {e}")
    st.stop()

st.markdown(f"**Model:** `{os.path.basename(MODEL_PATH)}`  •  **Threshold:** {threshold:.2f}")
if debug_mode:
    st.write("model.classes_:", getattr(model, "classes_", None))

uploader = st.file_uploader("Upload a WAV file", type=["wav","mp3","m4a"], accept_multiple_files=False)

if uploader:
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".wav")
    tmp.write(uploader.read())
    tmp.flush()
    st.audio(tmp.name)

    st.info("Extracting features...")
    try:
        feat_dict = extract_features(tmp.name)
    except Exception as e:
        st.error(f"Feature extraction failed: {e}")
        tmp.close()
        raise

    X = pd.DataFrame([feat_dict], columns=feature_columns)

    if train_means is not None:
        if not isinstance(train_means, pd.Series):
            train_means = pd.Series(train_means)
        train_means = train_means.reindex(feature_columns).fillna(0.0)
        X = X.fillna(train_means)
    else:
        X = X.fillna(0.0)

    X.replace([np.inf, -np.inf], 0.0, inplace=True)

    if debug_mode:
        st.subheader("Feature debug")
        st.write("Any NaNs:", bool(X.isna().any().any()))
        st.write(X.isna().sum().sort_values(ascending=False).head(20))
        st.dataframe(X.T.head(60))

    try:
        Xs = scaler.transform(X)
    except Exception as e:
        st.error(f"Scaling failed: {e}")
        st.write("Columns provided:", list(X.columns))
        tmp.close()
        st.stop()

    if hasattr(model, "predict_proba"):
        proba_all = model.predict_proba(Xs)[0]
        try:
            idx_one = list(model.classes_).index(1)
        except ValueError:
            idx_one = -1
        prob = float(proba_all[idx_one])
    else:
        pred = model.predict(Xs)[0]
        prob = float(pred)
        proba_all = None

    label = "Depressed" if prob >= threshold else "Healthy"

    st.success(f"Prediction: **{label}** — Confidence: {prob:.3f}")
    st.write(f"Decision threshold used: {threshold:.3f}")

    if debug_mode:
        st.write("predict_proba raw:", proba_all)
        st.write("model.classes_:", getattr(model, "classes_", None))

    st.subheader("Extracted features (sample)")
    df_feats = pd.DataFrame(feat_dict, index=[0]).T.rename(columns={0: "value"})
    st.dataframe(df_feats.sort_values("value", ascending=False).head(12))

    if hasattr(model, "feature_importances_"):
        import matplotlib.pyplot as plt
        import seaborn as sns
        fi = pd.Series(model.feature_importances_, index=feature_columns).sort_values(ascending=False)[:20]
        fig, ax = plt.subplots(figsize=(6, 4))
        sns.barplot(x=fi.values, y=fi.index, ax=ax)
        ax.set_title("Top model feature importances")
        st.pyplot(fig)

    try:
        tmp.close()
    except Exception:
        pass
