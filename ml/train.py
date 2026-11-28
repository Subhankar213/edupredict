from pathlib import Path
import json
import joblib
import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LinearRegression
from sklearn.tree import DecisionTreeRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "student-por.csv"
MODEL_PATH = ROOT / "backend" / "model" / "student_pipeline.joblib"
METRICS_PATH = ROOT / "backend" / "model" / "model_metrics.json"
FEATURES = ["studytime", "failures", "absences", "G1", "G2"]
TARGET = "G3"

def load_data():
    df = pd.read_csv(DATA_PATH, sep=";")
    missing = [c for c in FEATURES + [TARGET] if c not in df.columns]
    if missing:
        raise ValueError(f"Missing expected columns: {missing}")
    print(f"Dataset loaded: {len(df)} records")
    print("Missing values:", int(df[FEATURES + [TARGET]].isna().sum().sum()))
    print("Duplicate records:", int(df.duplicated().sum()))
    return df

def main():
    df = load_data()
    X = df[FEATURES]
    y = df[TARGET]
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.20, random_state=42)

    models = {
        "Linear Regression": LinearRegression(),
        "Decision Tree": DecisionTreeRegressor(random_state=42, max_depth=8),
        "Random Forest": RandomForestRegressor(n_estimators=200, random_state=42, n_jobs=-1),
    }
    results = {}
    pipelines = {}
    for name, estimator in models.items():
        pipeline = Pipeline([
            ("scaler", StandardScaler()),
            ("model", estimator),
        ])
        pipeline.fit(X_train, y_train)
        predictions = np.clip(pipeline.predict(X_test), 0, 20)
        results[name] = {
            "MAE": float(mean_absolute_error(y_test, predictions)),
            "RMSE": float(np.sqrt(mean_squared_error(y_test, predictions))),
            "R2": float(r2_score(y_test, predictions)),
        }
        pipelines[name] = pipeline

    best_name = max(results, key=lambda n: results[n]["R2"])
    best_pipeline = pipelines[best_name]

    feature_names = FEATURES
    model = best_pipeline.named_steps["model"]
    importances = None
    if hasattr(model, "feature_importances_"):
        importances = {name: float(value) for name, value in zip(feature_names, model.feature_importances_)}
    elif hasattr(model, "coef_"):
        importances = {name: float(abs(value)) for name, value in zip(feature_names, model.coef_.ravel())}

    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(best_pipeline, MODEL_PATH)
    payload = {
        "selected_model": best_name,
        "metrics": results,
        "feature_importance": importances,
        "features": FEATURES,
        "target": TARGET,
        "dataset": {
            "source": "UCI Machine Learning Repository — Student Performance (ID 320)",
            "url": "https://archive.ics.uci.edu/dataset/320/student-performance",
            "file": "data/student-por.csv",
            "subject": "Portuguese",
            "records": len(df),
            "train_records": len(X_train),
            "test_records": len(X_test),
        },
    }
    METRICS_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps(payload, indent=2))

if __name__ == "__main__":
    main()
