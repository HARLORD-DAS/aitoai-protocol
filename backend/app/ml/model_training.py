from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import numpy as np

from app.core.config import get_ml_model_dir
from app.ml.compatibility_model import (
    build_compatibility_keras_model,
    check_ml_dependencies,
    save_model_artifacts,
)
from app.ml.dataset import LABEL_NAMES, LABEL_TO_INDEX, generate_synthetic_dataset
from app.ml.feature_extractor import FEATURE_NAMES, extract_features


def _records_to_arrays(records: list[dict[str, Any]]) -> tuple[np.ndarray, np.ndarray]:
    xs: list[np.ndarray] = []
    ys: list[int] = []
    for rec in records:
        vec, _ = extract_features(
            rec["sender"],
            rec["receiver"],
            rec.get("requirements", ""),
            rec.get("communication_method", "http_json"),
        )
        xs.append(vec)
        if "label_index" in rec:
            ys.append(int(rec["label_index"]))
        else:
            ys.append(LABEL_TO_INDEX[str(rec["label"])])
    return np.vstack(xs), np.array(ys, dtype=np.int32)


def train_compatibility_model(
    *,
    num_samples: int = 600,
    epochs: int = 25,
    test_size: float = 0.2,
    random_state: int = 42,
    custom_dataset: list[dict[str, Any]] | None = None,
    model_dir: Path | None = None,
) -> dict[str, Any]:
    """Train, evaluate without data leakage, and persist the Keras compatibility model."""
    deps = check_ml_dependencies()
    if not deps["tensorflow_available"]:
        raise RuntimeError(f"TensorFlow is not available: {deps['tensorflow_error']}")
    if not deps["sklearn_available"]:
        raise RuntimeError(f"scikit-learn is not available: {deps['sklearn_error']}")

    import tensorflow as tf  # type: ignore
    from sklearn.metrics import (
        accuracy_score,
        confusion_matrix,
        f1_score,
        precision_score,
        recall_score,
    )
    from sklearn.model_selection import train_test_split
    from sklearn.preprocessing import StandardScaler

    tf.keras.utils.set_random_seed(random_state)

    if custom_dataset:
        records = custom_dataset
        is_synthetic = all(bool(r.get("is_synthetic", False)) for r in records)
        dataset_source = "custom_supplied_dataset"
    else:
        records, ds_meta = generate_synthetic_dataset(num_samples=num_samples, random_state=random_state)
        is_synthetic = True
        dataset_source = ds_meta["data_source"]

    X, y = _records_to_arrays(records)

    # Split BEFORE fitting the scaler to prevent any test-set leakage.
    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=test_size,
        random_state=random_state,
        stratify=y,
    )

    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)

    model = build_compatibility_keras_model(input_dim=X_train_scaled.shape[1], num_classes=len(LABEL_NAMES))
    early_stop = tf.keras.callbacks.EarlyStopping(
        monitor="val_loss",
        patience=5,
        restore_best_weights=True,
    )
    history = model.fit(
        X_train_scaled,
        y_train,
        validation_split=0.15,
        epochs=epochs,
        batch_size=32,
        verbose=0,
        callbacks=[early_stop],
    )

    test_probs = model.predict(X_test_scaled, verbose=0)
    y_pred = np.argmax(test_probs, axis=1)

    metrics = {
        "accuracy": round(float(accuracy_score(y_test, y_pred)), 4),
        "precision_weighted": round(float(precision_score(y_test, y_pred, average="weighted", zero_division=0)), 4),
        "recall_weighted": round(float(recall_score(y_test, y_pred, average="weighted", zero_division=0)), 4),
        "f1_weighted": round(float(f1_score(y_test, y_pred, average="weighted", zero_division=0)), 4),
        "confusion_matrix": confusion_matrix(y_test, y_pred, labels=list(range(len(LABEL_NAMES)))).tolist(),
        "labels": LABEL_NAMES,
    }

    target_dir = model_dir or get_ml_model_dir()
    trained_at = datetime.now(timezone.utc).isoformat()
    metadata = {
        "model_version": "1.0.0",
        "architecture": "Keras Sequential MLP (64 -> 32 -> 3)",
        "trained_at": trained_at,
        "dataset_source": dataset_source,
        "is_synthetic": is_synthetic,
        "sample_count": int(len(records)),
        "train_count": int(len(X_train)),
        "test_count": int(len(X_test)),
        "epochs_requested": int(epochs),
        "epochs_completed": int(len(history.history.get("loss", []))),
        "feature_count": len(FEATURE_NAMES),
        "feature_names": FEATURE_NAMES,
        "metrics": metrics,
        "disclaimer": (
            "Model trained on synthetic benchmark data for pipeline verification only; "
            "do not treat synthetic evaluation metrics as production accuracy."
            if is_synthetic
            else "Model trained on user-supplied dataset."
        ),
    }

    save_model_artifacts(
        model_dir=target_dir,
        model=model,
        scaler_mean=scaler.mean_,
        scaler_scale=scaler.scale_,
        metadata=metadata,
    )

    return {
        "status": "trained",
        "model_dir": str(target_dir),
        **metadata,
    }
