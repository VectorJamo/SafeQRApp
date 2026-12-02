from pathlib import Path
import pandas as pd
import numpy as np
import pickle
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report

_HERE = Path(__file__).resolve().parent        # engine/random_forest_classifier
_MODELS = _HERE.parent / "models"
_DATASET = _HERE.parent / "dataset" / "URL_Dataset_Processed.csv"

df = pd.read_csv(_DATASET)

X = df.drop(columns=["type"])
y = df["type"]

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, stratify=y, random_state=17
)

# class_weight is left at None on purpose: "balanced" up-weights phishing ~4.7x
# relative to benign, which turned plain homepages like google.com (76% benign
# in the data) into "phishing". Real traffic is mostly benign, so the data's
# own class prior is the right one for a scanner.
dt = RandomForestClassifier(
    n_estimators=100,
    random_state=17,
    min_samples_leaf=2,   # leaves need 2+ rows: less overfitting to single noisy labels
    n_jobs=-1,
)
dt.fit(X_train, y_train)

y_pred = dt.predict(X_test)
print("=== rf_seed1 Classification Report ===")
print(classification_report(y_test, y_pred))

importances = pd.Series(dt.feature_importances_, index=X.columns)
print("Top 20 Feature Importances:")
print(importances.nlargest(20).to_string())

with open(_MODELS / "rf_url_seed1.pkl", "wb") as f:
    pickle.dump(dt, f)

X_test.to_csv(_MODELS / "X_url_test.csv", index=True)
y_test.to_csv(_MODELS / "y_url_test.csv", index=True)

print("\nSaved: rf_url_seed1.pkl, X_url_test.csv, y_url_test.csv")