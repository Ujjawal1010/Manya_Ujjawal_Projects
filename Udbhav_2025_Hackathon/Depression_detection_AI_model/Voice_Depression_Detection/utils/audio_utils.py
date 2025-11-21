import librosa
import soundfile as sf
import numpy as np
import os

def trim_silence(y, sr, top_db=25):
    yt, _ = librosa.effects.trim(y, top_db=top_db)
    return yt

def normalize_audio(y):
    return y / np.max(np.abs(y)) if np.max(np.abs(y)) != 0 else y

def load_audio(file_path, sr=16000):
    y, sr = librosa.load(file_path, sr=sr)
    y = trim_silence(y, sr)
    y = normalize_audio(y)
    return y, sr
