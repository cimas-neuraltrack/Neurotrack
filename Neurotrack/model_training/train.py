# model_training/train.py

from pathlib import Path
import joblib
import pandas as pd
from sklearn.linear_model import LassoCV
from sklearn.metrics import accuracy_score, classification_report
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

# 1. Download/Load Oxford Dataset
# URL to public UCI Oxford Parkinson's Dataset
DATA_URL = "https://archive.ics.uci.edu/ml/machine-learning-databases/parkinsons/parkinsons.data"

print("Fetching real Parkinson's voice dataset...")
df = pd.read_csv(DATA_URL)

# Features (drop non-numeric name & status label)
X = df.drop(columns=["name", "status"])
y = df["status"]  # 1 = Parkinson's, 0 = Healthy

# 2. Train-Test Split
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y
)

# 3. Scaling
scaler = StandardScaler()
X_train_scaled = scaler.fit_transform(X_train)
X_test_scaled = scaler.transform(X_test)

# 4. Stage 2: L1-Based Feature Selection
# Using LassoCV to select significant features
l1_selector = LassoCV(cv=5, random_state=42).fit(X_train_scaled, y_train)
# Mask features where weight is non-zero
feature_mask = l1_selector.coef_ != 0

X_train_selected = X_train_scaled[:, feature_mask]
X_test_selected = X_test_scaled[:, feature_mask]

print(
    f"L1 Selection: Reduced features from {X_train.shape[1]} down to {X_train_selected.shape[1]}"
)

# 5. Stage 3: RBF Support Vector Classifier (SVCM)
model = SVC(kernel="rbf", probability=True, C=1.0, random_state=42)
model.fit(X_train_scaled, y_train)  # Train classifier

# 6. Evaluate
y_pred = model.predict(X_test_scaled)
print(f"Model Accuracy: {accuracy_score(y_test, y_pred) * 100:.2f}%")
print("\nClassification Report:\n", classification_report(y_test, y_pred))

# 7. Save Model & Scaler
MODEL_DIR = Path(__file__).resolve().parent
joblib.dump(model, MODEL_DIR / "parkinsons_model.joblib")
joblib.dump(scaler, MODEL_DIR / "scaler.joblib")
print(f"Saved trained model to {MODEL_DIR / 'parkinsons_model.joblib'}")