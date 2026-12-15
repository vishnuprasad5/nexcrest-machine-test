"""Intentionally flawed assessment exercise. Find and correct at least 3 problems.
Run from the package root: python exercises/debug_pipeline.py
Dependencies: pandas and scikit-learn. Do not treat this as a correct example.
"""
from pathlib import Path
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.model_selection import train_test_split
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score

data = pd.read_csv(Path(__file__).resolve().parents[1] / "data/device_complaints.csv")
text = data["complaint"] + " " + data["device_type"]
vectorizer = TfidfVectorizer()
X = vectorizer.fit_transform(text)
y = data["device_type"]
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
model = LogisticRegression(max_iter=500)
model.fit(X_train, y_train)
predictions = model.predict(X_train)
print("Test accuracy:", accuracy_score(y_train, predictions))
