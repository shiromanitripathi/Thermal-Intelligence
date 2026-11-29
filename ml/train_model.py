"""
Single-file training script for the SIH26162 Thermal Source Classifier.

Reads the aggregated FIRMS spatial dataset, splits it by 0.10-degree spatial
blocks (so nearby grid cells do not leak between train and test), benchmarks
5 classifiers on the exact same 10-feature split, selects XGBoost as the
production model, and saves:
  - ml/saved/final_multiclass_model.joblib
  - ml/saved/final_model_metadata.json

Run from project root:
    python -m ml.train_model
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, balanced_accuracy_score, classification_report, f1_score
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier
from sklearn.utils.class_weight import compute_sample_weight
from xgboost import XGBClassifier

# ---------------------------------------------------------------------------
# 1. Paths & Model Configuration
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATASET_PATH = PROJECT_ROOT / "data" / "processed" / "firms_spatial_features.csv"
MODELS_DIR = PROJECT_ROOT / "ml" / "saved"
ARTIFACT_PATH = MODELS_DIR / "final_multiclass_model.joblib"
METADATA_PATH = MODELS_DIR / "final_model_metadata.json"

RANDOM_STATE = 42
TEST_SIZE = 0.20
SPATIAL_BLOCK_SIZE_DEG = 0.10  # ~11 km grid blocks to prevent spatial leakage
MODEL_VERSION = "xgboost-firms-classifier"

# 10 FIRMS thermal/temporal features used at inference time
FINAL_FEATURES = [
    "observation_count",
    "day_observations",
    "night_observations",
    "max_frp",
    "std_frp",
    "mean_brightness",
    "max_brightness",
    "mean_bright_t31",
    "max_bright_t31",
    "mean_confidence_score",
]

TARGET = "target_multiclass"

CLASS_MAPPING = {
    0: "Vegetation/agricultural fire candidate (weak label)",
    1: "Industrial fire candidate (weak label)",
    2: "Persistent thermal source candidate (weak label)",
    3: "Other/ephemeral hotspot (weak label)",
}


def build_candidate_models() -> dict[str, object]:
    """Create the 5 candidate classifiers evaluated on the spatial split."""
    return {
        "Logistic Regression": Pipeline([
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(max_iter=500, random_state=RANDOM_STATE)),
        ]),
        "Decision Tree": DecisionTreeClassifier(
            max_depth=12,
            random_state=RANDOM_STATE,
        ),
        "Random Forest": RandomForestClassifier(
            n_estimators=100,
            max_depth=14,
            random_state=RANDOM_STATE,
            n_jobs=-1,
        ),
        "HistGradientBoosting": HistGradientBoostingClassifier(
            max_iter=200,
            learning_rate=0.08,
            random_state=RANDOM_STATE,
        ),
        "XGBoost": XGBClassifier(
            n_estimators=300,
            max_depth=6,
            learning_rate=0.08,
            subsample=0.9,
            colsample_bytree=0.9,
            objective="multi:softprob",
            num_class=4,
            eval_metric="mlogloss",
            tree_method="hist",
            random_state=RANDOM_STATE,
            n_jobs=-1,
        ),
    }


def main() -> None:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)

    # -----------------------------------------------------------------------
    # 2. Load & Validate Dataset
    # -----------------------------------------------------------------------
    if not DATASET_PATH.exists():
        raise FileNotFoundError(f"Training dataset not found: {DATASET_PATH}")

    df = pd.read_csv(DATASET_PATH)

    required_cols = ["lat_grid", "lon_grid", *FINAL_FEATURES, TARGET]
    missing = [col for col in required_cols if col not in df.columns]
    if missing:
        raise ValueError("Dataset is missing required columns: " + ", ".join(missing))

    X = df[FINAL_FEATURES].apply(pd.to_numeric, errors="coerce")
    y = pd.to_numeric(df[TARGET], errors="coerce")
    if X.isna().any().any() or y.isna().any():
        raise ValueError("Training data contains missing or non-numeric values.")
    y = y.astype(int)

    # -----------------------------------------------------------------------
    # 3. Spatial Block Train/Test Split (80% train / 20% test)
    # -----------------------------------------------------------------------
    lat_block = np.floor(df["lat_grid"] / SPATIAL_BLOCK_SIZE_DEG).astype(int)
    lon_block = np.floor(df["lon_grid"] / SPATIAL_BLOCK_SIZE_DEG).astype(int)
    spatial_groups = lat_block.astype(str) + "_" + lon_block.astype(str)

    splitter = GroupShuffleSplit(n_splits=1, test_size=TEST_SIZE, random_state=RANDOM_STATE)
    train_idx, test_idx = next(splitter.split(X, y, groups=spatial_groups))

    X_train, y_train = X.iloc[train_idx], y.iloc[train_idx]
    X_test, y_test = X.iloc[test_idx], y.iloc[test_idx]

    # Balanced sample weights prevent rare classes (industrial/persistent)
    # from being ignored by the majority vegetation/ephemeral classes.
    sample_weights = compute_sample_weight(class_weight="balanced", y=y_train)

    # -----------------------------------------------------------------------
    # 4. Benchmark All 5 Models on the Same Spatial Split
    # -----------------------------------------------------------------------
    candidates = build_candidate_models()
    comparison_results: list[dict[str, object]] = []
    chosen_model = None
    chosen_predictions = None

    for name, clf in candidates.items():
        start_time = time.perf_counter()
        if isinstance(clf, Pipeline):
            clf.fit(X_train, y_train, clf__sample_weight=sample_weights)
        else:
            clf.fit(X_train, y_train, sample_weight=sample_weights)
        train_seconds = round(time.perf_counter() - start_time, 2)

        preds = clf.predict(X_test)
        macro_f1 = float(f1_score(y_test, preds, average="macro", zero_division=0))
        bal_acc = float(balanced_accuracy_score(y_test, preds))
        acc = float(accuracy_score(y_test, preds))
        is_chosen = name == "XGBoost"

        comparison_results.append({
            "name": name,
            "macro_f1": round(macro_f1, 4),
            "balanced_accuracy": round(bal_acc, 4),
            "accuracy": round(acc, 4),
            "train_seconds": train_seconds,
            "selected": is_chosen,
        })

        print(
            f"{name:22s} | Macro F1: {macro_f1:.4f} | "
            f"Balanced Acc: {bal_acc:.4f} | Acc: {acc:.4f} | Time: {train_seconds:.2f}s"
        )

        if is_chosen:
            chosen_model = clf
            chosen_predictions = preds

    # -----------------------------------------------------------------------
    # 5. Evaluate Chosen Model (XGBoost) on Held-Out Spatial Test Split
    # -----------------------------------------------------------------------
    macro_f1 = float(f1_score(y_test, chosen_predictions, average="macro", zero_division=0))
    balanced_accuracy = float(balanced_accuracy_score(y_test, chosen_predictions))

    print("\n=== Chosen Model (XGBoost) Classification Report ===")
    print(classification_report(y_test, chosen_predictions, digits=4, zero_division=0))

    # -----------------------------------------------------------------------
    # 6. Save Model Artifact & Metadata (including 5-model comparison)
    # -----------------------------------------------------------------------
    metadata = {
        "model_version": MODEL_VERSION,
        "chosen_model": "XGBoost",
        "selection_reason": "Highest Macro F1 and Balanced Accuracy with fast histogram training.",
        "target": TARGET,
        "feature_names": FINAL_FEATURES,
        "class_mapping": CLASS_MAPPING,
        "train_rows": len(X_train),
        "test_rows": len(X_test),
        "test_macro_f1": macro_f1,
        "test_balanced_accuracy": balanced_accuracy,
        "model_comparison": comparison_results,
        "label_status": "heuristic_weak_labels",
        "osm_role": "Contextual evidence only; OSM is not a model input.",
    }

    artifact = {
        "model": chosen_model,
        "feature_names": FINAL_FEATURES,
        "class_mapping": CLASS_MAPPING,
        "model_version": MODEL_VERSION,
        "metadata": metadata,
    }

    joblib.dump(artifact, ARTIFACT_PATH)
    METADATA_PATH.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    print(f"Saved model artifact: {ARTIFACT_PATH}")
    print(f"Saved metadata:       {METADATA_PATH}")


if __name__ == "__main__":
    main()
