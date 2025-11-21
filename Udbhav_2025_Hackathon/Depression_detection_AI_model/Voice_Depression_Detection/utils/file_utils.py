import os
import joblib

def save_object(obj, path, name):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    full_path = os.path.join(path, name)
    joblib.dump(obj, full_path)
    print(f"✅ Saved {name} to {full_path}")

def load_object(full_path, name):
    if not os.path.exists(full_path):
        raise FileNotFoundError(f"❌ {name} not found at {full_path}")
    return joblib.load(full_path)
