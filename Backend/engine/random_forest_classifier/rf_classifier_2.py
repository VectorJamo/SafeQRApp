from pathlib import Path
import pandas as pd
import numpy as np
import pickle
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report

_HERE = Path(__file__).resolve().parent        # engine/random_forest_classifier
_MODELS = _HERE.parent / "models"
_DATASET = _HERE.parent / "dataset" / "URL_Dataset_Processed.csv"

df = pd.read_csv(_DATASET)

X_all = df.drop(columns=["type"])
y_all = df["type"]

X_test = pd.read_csv(_MODELS / "X_url_test.csv", index_col=0)
y_test = pd.read_csv(_MODELS / "y_url_test.csv", index_col=0).squeeze()

train_idx = X_all.index.difference(X_test.index)
X_train = X_all.loc[train_idx]
y_train = y_all.loc[train_idx]

# Same settings as rf_classifier_1.py -- see the note there on class_weight.
dt = RandomForestClassifier(
    n_estimators=100,
    random_state=17,
    min_samples_leaf=2,
    n_jobs=-1,
)
dt.fit(X_train, y_train)

y_pred = dt.predict(X_test)
print("=== rf_seed2 Classification Report ===")
print(classification_report(y_test, y_pred))

importances = pd.Series(dt.feature_importances_, index=X_all.columns)
print("Top 20 Feature Importances:")
print(importances.nlargest(20).to_string())

with open(_MODELS / "rf_url_seed2.pkl", "wb") as f:
    pickle.dump(dt, f)

print("\nSaved: rf_url_seed2.pkl")
