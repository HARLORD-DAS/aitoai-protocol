import importlib.metadata
import importlib.util
import json
from pathlib import Path
from typing import Any
import numpy as np

from app.ml.dataset import LABEL_NAMES
from app.ml.feature_extractor import FEATURE_NAMES

MODEL_FILENAME = "compatibility_mlp.keras"
SCALER_FILENAME = "scaler_params.json"
METADATA_FILENAME = "training_metadata.json"

_DEPS_CACHE: dict[str, Any] | None = None


def _package_status(dist_name: str, module_name: str) -> tuple[bool, str | None, str | None]:
    spec = importlib.util.find_spec(module_name)
    if spec is None:
        return False, None, f"{module_name} is not installed."
    try:
        return True, importlib.metadata.version(dist_name), None
    except importlib.metadata.PackageNotFoundError:
        return True, "installed", None


def check_ml_dependencies(force_import: bool = False) -> dict[str, Any]:
    global _DEPS_CACHE
    if _DEPS_CACHE is not None and not force_import:
        return _DEPS_CACHE

    if not force_import:
        tf_available, tf_version, tf_error = _package_status("tensorflow", "tensorflow")
        sk_available, sk_version, sk_error = _package_status("scikit-learn", "sklearn")
        _DEPS_CACHE = {
            "tensorflow_available": tf_available,
            "tensorflow_version": tf_version,
            "tensorflow_error": tf_error,
            "sklearn_available": sk_available,
            "sklearn_version": sk_version,
            "sklearn_error": sk_error,
        }
        return _DEPS_CACHE

    tf_available = False
    tf_version = None
    tf_error = None
    sk_available = False
    sk_version = None
    sk_error = None

    try:
        import tensorflow as tf  # type: ignore

        tf_available = True
        tf_version = getattr(tf, "__version__", "unknown")
    except Exception as exc:
        tf_error = str(exc)

    try:
        import sklearn  # type: ignore

        sk_available = True
        sk_version = getattr(sklearn, "__version__", "unknown")
    except Exception as exc:
        sk_error = str(exc)

    _DEPS_CACHE = {
        "tensorflow_available": tf_available,
        "tensorflow_version": tf_version,
        "tensorflow_error": tf_error,
        "sklearn_available": sk_available,
        "sklearn_version": sk_version,
        "sklearn_error": sk_error,
    }
    return _DEPS_CACHE


def build_compatibility_keras_model(input_dim: int, num_classes: int = len(LABEL_NAMES)):
    """Create the TensorFlow/Keras MLP architecture for agent compatibility prediction."""
    import tensorflow as tf  # type: ignore

    model = tf.keras.Sequential(
        [
            tf.keras.layers.Input(shape=(input_dim,), name="agent_pair_features"),
            tf.keras.layers.Dense(64, activation="relu", name="hidden_1"),
            tf.keras.layers.Dropout(0.2, name="dropout_1"),
            tf.keras.layers.Dense(32, activation="relu", name="hidden_2"),
            tf.keras.layers.Dropout(0.15, name="dropout_2"),
            tf.keras.layers.Dense(num_classes, activation="softmax", name="compatibility_probs"),
        ],
        name="aipg_compatibility_mlp",
    )
    model.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=0.002),
        loss="sparse_categorical_crossentropy",
        metrics=["accuracy"],
    )
    return model


def save_model_artifacts(
    model_dir: Path,
    model: Any,
    scaler_mean: np.ndarray,
    scaler_scale: np.ndarray,
    metadata: dict[str, Any],
) -> None:
    model_dir.mkdir(parents=True, exist_ok=True)
    model.save(model_dir / MODEL_FILENAME)
    (model_dir / SCALER_FILENAME).write_text(
        json.dumps(
            {
                "feature_names": FEATURE_NAMES,
                "mean": [float(x) for x in scaler_mean],
                "scale": [float(x) if float(x) != 0.0 else 1.0 for x in scaler_scale],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (model_dir / METADATA_FILENAME).write_text(
        json.dumps(metadata, indent=2),
        encoding="utf-8",
    )


def artifacts_exist(model_dir: Path) -> bool:
    return (
        (model_dir / MODEL_FILENAME).is_file()
        and (model_dir / SCALER_FILENAME).is_file()
        and (model_dir / METADATA_FILENAME).is_file()
    )


def load_model_metadata(model_dir: Path) -> dict[str, Any] | None:
    meta_path = model_dir / METADATA_FILENAME
    if not meta_path.is_file():
        return None
    return json.loads(meta_path.read_text(encoding="utf-8"))


def load_model_artifacts(model_dir: Path) -> tuple[Any, np.ndarray, np.ndarray, dict[str, Any]]:
    import tensorflow as tf  # type: ignore

    if not artifacts_exist(model_dir):
        raise FileNotFoundError(f"Trained model artifacts not found in {model_dir}.")

    model = tf.keras.models.load_model(model_dir / MODEL_FILENAME)
    scaler_data = json.loads((model_dir / SCALER_FILENAME).read_text(encoding="utf-8"))
    metadata = json.loads((model_dir / METADATA_FILENAME).read_text(encoding="utf-8"))
    mean = np.array(scaler_data["mean"], dtype=np.float32)
    scale = np.array(scaler_data["scale"], dtype=np.float32)
    return model, mean, scale, metadata
