# neurotrack/voice_service/main.py

import io
from pathlib import Path
from typing import List

import joblib
import librosa
import numpy as np

from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel

app = FastAPI(
    title="NeuroTrack Voice Service",
    description="Upload .wav audio files directly for voice analysis.",
)

# Locate and load the trained model relative to this file
MODEL_PATH = (
    Path(__file__).resolve().parent.parent
    / "model_training"
    / "parkinsons_model.joblib"
)

if not MODEL_PATH.exists():
    raise FileNotFoundError(
        f"Model file not found at {MODEL_PATH}. Run model_training/train.py first."
    )

model = joblib.load(MODEL_PATH)


def extract_features_from_audio_bytes(audio_bytes: bytes) -> np.ndarray:
    """Load audio bytes with librosa and extract 22 numerical features."""
    try:
        # Load audio file from bytes in memory (sr=None preserves original sampling rate)
        y, sr = librosa.load(io.BytesIO(audio_bytes), sr=None)

        # Calculate standard voice & acoustic features
        mfcc = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=12)  # 12 MFCC coefficients
        chroma = librosa.feature.chroma_stft(y=y, sr=sr)  # 5 Chroma features
        spectral_contrast = librosa.feature.spectral_contrast(
            y=y, sr=sr
        )  # 5 Spectral contrast features

        # Aggregate means to form a 22-element feature vector
        mfcc_mean = np.mean(mfcc, axis=1)  # 12 values
        chroma_mean = np.mean(chroma[:5], axis=1)  # 5 values
        contrast_mean = np.mean(spectral_contrast[:5], axis=1)  # 5 values

        features = np.concatenate([mfcc_mean, chroma_mean, contrast_mean])

        # Ensure exactly 22 features match the model input shape
        if len(features) < 22:
            features = np.pad(features, (0, 22 - len(features)))
        elif len(features) > 22:
            features = features[:22]

        return features.reshape(1, -1)

    except Exception as e:
        raise HTTPException(
            status_code=400, detail=f"Failed to process audio file: {str(e)}"
        )


class VoiceFeaturesRequest(BaseModel):
    features: List[float]


@app.get("/")
def health_check():
    return {
        "status": "online",
        "service": "NeuroTrack Voice Assessment API",
        "model_loaded": True,
    }


# Endpoint 1: Upload a real .wav file directly
@app.post("/predict-audio")
async def predict_audio(file: UploadFile = File(...)):
    # Validate file extension
    if not file.filename.lower().endswith((".wav", ".mp3", ".ogg", ".flac")):
        raise HTTPException(
            status_code=400,
            detail="Invalid file format. Please upload an audio file (.wav, .mp3, etc.).",
        )

    # Read uploaded file content
    contents = await file.read()

    # Extract 22 features automatically using librosa
    features_array = extract_features_from_audio_bytes(contents)

    # Predict
    prediction = int(model.predict(features_array)[0])
    probabilities = model.predict_proba(features_array)[0].tolist()

    return {
        "filename": file.filename,
        "prediction": prediction,
        "label": "Positive / At Risk" if prediction == 1 else "Healthy / Control",
        "confidence": max(probabilities),
        "probabilities": {
            "healthy": probabilities[0],
            "at_risk": probabilities[1],
        },
    }


# Endpoint 2: Raw numerical vector fallback (for testing)
@app.post("/predict")
def predict_voice(request: VoiceFeaturesRequest):
    if len(request.features) != 22:
        raise HTTPException(
            status_code=400,
            detail=f"Expected 22 features, received {len(request.features)}",
        )

    input_data = np.array(request.features).reshape(1, -1)
    prediction = int(model.predict(input_data)[0])
    probabilities = model.predict_proba(input_data)[0].tolist()

    return {
        "prediction": prediction,
        "label": "Positive / At Risk" if prediction == 1 else "Healthy / Control",
        "confidence": max(probabilities),
        "probabilities": {
            "healthy": probabilities[0],
            "at_risk": probabilities[1],
        },
    }