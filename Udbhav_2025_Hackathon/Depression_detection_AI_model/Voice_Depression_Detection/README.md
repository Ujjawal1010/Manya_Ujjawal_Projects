🗣️ Voice Depression Detector

A Streamlit web application that analyzes human voice recordings to detect signs of depression or classify the person as healthy, using machine learning and audio signal processing techniques.

🚀 Overview
This project uses audio feature extraction (MFCCs, pitch, RMS energy, pause ratio, etc.) from user-recorded or uploaded speech files.
A trained XGBoost model then predicts whether the speaker exhibits depressive traits or not.

The app is built using Streamlit, making it simple and interactive to test predictions directly in a browser.


🧠 Features

🎙 Upload a .wav, .mp3, or .m4a voice recording
🔍 Automatic feature extraction using librosa
⚙️ Audio features include:
Pitch (f0_mean, f0_std, etc.)
MFCCs (Mel-Frequency Cepstral Coefficients)
Energy (rms_mean, rms_std)
Pause-based speech metrics (voiced fraction, mean pause duration, pause ratio)
Harmonic-to-Noise Ratio (HNR)
🧮 Machine Learning model prediction using XGBoost
📈 Optionally display feature importance
💾 Cached model and scaler loading for efficiency


🧬 How It Works

User uploads an audio file (preferably a short speech sample).
Features are extracted using librosa.
The features are normalized using a pre-fitted scaler.pkl.
The trained xgb_model.pkl predicts the probability of depression.
If the probability ≥ threshold.pkl value → classified as Depressed, else Healthy.
Streamlit displays results and confidence score.

📊 Example Output

Prediction: Depressed
Confidence: 0.84
Threshold: 0.5

🔮 Future Improvements

Support for real-time microphone recording
Larger and more diverse dataset
Integration with a deep learning model (e.g., CNNs on spectrograms)
Deployment via Streamlit Cloud or Docker

