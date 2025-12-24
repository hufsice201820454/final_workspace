#### 다음 실습 코드는 학습 목적으로만 사용 바랍니다. 문의 : audit@korea.ac.kr 임성열 Ph.D.
#### 제공되는 실습 코드는 완성된 버전이 아니며, 일부 이스터 에그 (개선이 필요한 발견 사항)을 포함하고 있습니다.

"""
LSTM 모델 서빙 로직.
trainLSTM.txt에서 사용한 학습 파이프라인(다중 피처 + StandardScaler + y!=0 필터)을 그대로 재현합니다.
"""

import json
import math
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, Optional, Tuple

import numpy as np
import pandas as pd

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from joblib import dump, load  # type: ignore
from sklearn.metrics import mean_squared_error  # type: ignore
from sklearn.preprocessing import StandardScaler  # type: ignore

from keras import backend as K  # type: ignore
from keras import callbacks, layers, models, optimizers  # type: ignore
from keras.models import load_model as keras_load_model  # type: ignore
from keras.utils import plot_model  # type: ignore

from config import (
    DATA_PATH,
    MODEL_PLOT_PATH,
    MODEL_SAVE_PATH,
    MODEL_SHAPES_PLOT_PATH,
    PREDICTION_PLOT_PATH,
    UPLOAD_DIR,
)

# ==============================
# 하이퍼파라미터 (trainLSTM.txt 기준)
# ==============================
TARGET_COL = "CO (ppm)"
TIME_COL_CANDIDATES = [
    "Date",
    "date",
    "datetime",
    "timestamp",
    "time",
    "DateTime",
    "Time (s)",
]
SEQ_LEN = 24
HORIZON = 1
TEST_RATIO = 0.2
BATCH_SIZE = 128
EPOCHS = 3
LR = 1e-3
RANDOM_STATE = 42

# 아티팩트 저장 경로
ARTIFACT_DIR = Path(MODEL_SAVE_PATH).parent / "artifacts"
X_SCALER_PATH = ARTIFACT_DIR / "x_scaler.joblib"
Y_SCALER_PATH = ARTIFACT_DIR / "y_scaler.joblib"
METADATA_PATH = ARTIFACT_DIR / "metadata.json"

# ==============================
# 공용 유틸
# ==============================
APP_LOG_PATH = Path("C:/workspace/mlops_prac/model_serving/model_serving_win/server/app.log")


def _ensure_paths() -> None:
    """필요한 경로 생성"""
    for path in (
        Path(MODEL_SAVE_PATH),
        Path(MODEL_PLOT_PATH),
        Path(MODEL_SHAPES_PLOT_PATH),
        Path(PREDICTION_PLOT_PATH),
        ARTIFACT_DIR,
    ):
        path.parent.mkdir(parents=True, exist_ok=True)


def _log_rmse(rmse: float, label: str = "model_lstm") -> None:
    try:
        APP_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with APP_LOG_PATH.open("a", encoding="utf-8") as f:
            f.write(f"{ts} [{label}] RMSE: {rmse}\n")
    except Exception:
        pass


# ==============================
# 데이터 전처리
# ==============================
def _find_time_col(df: pd.DataFrame) -> Optional[str]:
    for col in df.columns:
        if col in TIME_COL_CANDIDATES:
            return col
    return None


def _ensure_sorted_by_time(df: pd.DataFrame) -> pd.DataFrame:
    tcol = _find_time_col(df)
    if tcol is None:
        return df.reset_index(drop=True)
    try:
        df = df.copy()
        df[tcol] = pd.to_datetime(df[tcol])
        return df.sort_values(tcol).reset_index(drop=True)
    except Exception:
        return df.reset_index(drop=True)


def _prepare_numeric_dataset(df: pd.DataFrame) -> Tuple[pd.DataFrame, list[str]]:
    """
    학습에 필요한 숫자 컬럼만 추출하고 타깃이 0이 아닌 샘플만 남겨 반환.
    """
    df_sorted = _ensure_sorted_by_time(df)
    numeric_df = df_sorted.select_dtypes(include=[np.number]).copy()
    if TARGET_COL not in numeric_df.columns and TARGET_COL in df_sorted.columns:
        numeric_df[TARGET_COL] = pd.to_numeric(df_sorted[TARGET_COL], errors="coerce")

    if TARGET_COL not in numeric_df.columns:
        raise ValueError(f"Target column '{TARGET_COL}'를 찾을 수 없습니다.")

    numeric_df = numeric_df.ffill().bfill().dropna(axis=0)
    numeric_df = numeric_df[numeric_df[TARGET_COL] != 0].reset_index(drop=True)
    if len(numeric_df) < SEQ_LEN + HORIZON:
        raise ValueError("유효 데이터가 부족합니다. (타깃이 0이 아닌 레코드가 너무 적습니다.)")

    feature_cols = [c for c in numeric_df.columns if c != TARGET_COL]
    if not feature_cols:
        raise ValueError("모델 학습에 사용할 피처가 없습니다.")
    return numeric_df, feature_cols


def _time_split_index(n_rows: int, test_ratio: float) -> Tuple[int, int]:
    split_idx = int(n_rows * (1 - test_ratio))
    return split_idx, n_rows


def _train_val_split(df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame]:
    split_idx, _ = _time_split_index(len(df), TEST_RATIO)
    train_df = df.iloc[:split_idx].copy()
    val_df = df.iloc[split_idx:].copy()
    if len(val_df) < SEQ_LEN + HORIZON:
        # 검증 구간이 너무 짧으면 전체 데이터 사용
        return df.copy(), df.copy()
    return train_df, val_df


def _make_sequences(
    values: np.ndarray, target_idx: int, seq_len: int = SEQ_LEN, horizon: int = HORIZON
) -> Tuple[np.ndarray, np.ndarray]:
    X, y = [], []
    total_steps = values.shape[0]
    last_start = total_steps - seq_len - horizon + 1
    for start in range(max(last_start, 0)):
        end = start + seq_len
        X.append(values[start:end, :-1])
        y.append(values[end + horizon - 1, target_idx])
    if not X:
        return np.empty((0, seq_len, values.shape[1] - 1)), np.empty((0,))
    return np.asarray(X, dtype=np.float32), np.asarray(y, dtype=np.float32)


def _save_artifacts(
    x_scaler: StandardScaler,
    y_scaler: StandardScaler,
    feature_cols: list[str],
    extra: Optional[Dict[str, Any]] = None,
) -> None:
    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    dump(x_scaler, X_SCALER_PATH)
    dump(y_scaler, Y_SCALER_PATH)
    metadata = {
        "feature_cols": feature_cols,
        "target_col": TARGET_COL,
        "seq_len": SEQ_LEN,
        "horizon": HORIZON,
        "last_trained_at": datetime.now().isoformat(),
    }
    if extra:
        metadata.update(extra)
    METADATA_PATH.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")


def _load_artifacts() -> Tuple[StandardScaler, StandardScaler, dict]:
    if not (X_SCALER_PATH.exists() and Y_SCALER_PATH.exists() and METADATA_PATH.exists()):
        raise FileNotFoundError("스케일러/메타데이터가 존재하지 않습니다. 먼저 모델을 학습하세요.")
    x_scaler = load(X_SCALER_PATH)
    y_scaler = load(Y_SCALER_PATH)
    metadata = json.loads(METADATA_PATH.read_text(encoding="utf-8"))
    return x_scaler, y_scaler, metadata


def _artifacts_available() -> bool:
    return X_SCALER_PATH.exists() and Y_SCALER_PATH.exists() and METADATA_PATH.exists()


def load_dataset() -> pd.DataFrame:
    """
    기본 CSV 로딩: DATA_PATH 우선, 없으면 업로드 디렉터리 최신 파일 사용.
    """
    csv_path = Path(DATA_PATH)
    if not csv_path.exists():
        csv_files = sorted(Path(UPLOAD_DIR).glob("*.csv"))
        if not csv_files:
            raise FileNotFoundError(f"CSV not found: {DATA_PATH} and no files in {UPLOAD_DIR}")
        csv_path = csv_files[-1]
    return pd.read_csv(csv_path)


# ==============================
# 모델 생성 및 학습/추론
# ==============================
def _build_model(n_features: int) -> models.Model:
    inputs = layers.Input(shape=(SEQ_LEN, n_features))
    x = layers.LSTM(128, return_sequences=True, dropout=0.2)(inputs)
    x = layers.LSTM(64, dropout=0.2)(x)
    x = layers.Dense(64, activation="relu")(x)
    outputs = layers.Dense(1)(x)
    model = models.Model(inputs, outputs)
    model.compile(optimizer=optimizers.Adam(LR), loss="mse")
    return model


def _prepare_sequences_for_split(
    df: pd.DataFrame,
    feature_cols: list[str],
    x_scaler: StandardScaler,
    y_scaler: StandardScaler,
) -> Tuple[np.ndarray, np.ndarray]:
    X_scaled = x_scaler.transform(df[feature_cols].values)
    y_scaled = y_scaler.transform(df[[TARGET_COL]].values).ravel()
    merged = np.concatenate([X_scaled, y_scaled.reshape(-1, 1)], axis=1)
    target_idx = merged.shape[1] - 1
    return _make_sequences(merged, target_idx, SEQ_LEN, HORIZON)


def _export_model_plots(model: models.Model) -> None:
    try:
        plot_model(model, to_file=str(MODEL_PLOT_PATH))
        plot_model(model, to_file=str(MODEL_SHAPES_PLOT_PATH), show_shapes=True)
    except Exception:
        pass


def train_and_save(dataset: Optional[pd.DataFrame] = None, epochs: int = EPOCHS, batch_size: int = BATCH_SIZE):
    """
    주어진 데이터셋을 이용해 모델을 학습하고 .keras 및 스케일러/메타데이터를 저장.
    """
    _ensure_paths()
    if dataset is None:
        dataset = load_dataset()

    numeric_df, feature_cols = _prepare_numeric_dataset(dataset)
    train_df, val_df = _train_val_split(numeric_df)

    x_scaler = StandardScaler()
    y_scaler = StandardScaler()
    x_scaler.fit(train_df[feature_cols].values)
    y_scaler.fit(train_df[[TARGET_COL]].values)

    X_tr, y_tr = _prepare_sequences_for_split(train_df, feature_cols, x_scaler, y_scaler)
    X_val, y_val = _prepare_sequences_for_split(val_df, feature_cols, x_scaler, y_scaler)

    if len(X_tr) == 0:
        raise ValueError("학습 시퀀스를 생성하지 못했습니다. 데이터 길이를 확인하세요.")

    model = _build_model(n_features=len(feature_cols))
    callbacks_list = [
        callbacks.EarlyStopping(monitor="val_loss", patience=5, restore_best_weights=True),
    ]
    history = model.fit(
        X_tr,
        y_tr,
        validation_data=(X_val, y_val) if len(X_val) > 0 else None,
        epochs=epochs,
        batch_size=batch_size,
        callbacks=callbacks_list,
        verbose=1,
    )

    model.save(MODEL_SAVE_PATH)
    _export_model_plots(model)
    _save_artifacts(
        x_scaler,
        y_scaler,
        feature_cols,
        extra={
            "fine_tune_count": 0,
            "last_fine_tuned_at": None,
        },
    )

    try:
        _save_loss_plot(history)
    except Exception:
        pass

    # 재학습 이후 RMSE 로그
    try:
        _, rmse_value, _ = process(dataset)
        _log_rmse(float(rmse_value), label="model_lstm_retrained")
    except Exception:
        pass

    return model


def train_incremental(
    dataset: Optional[pd.DataFrame] = None,
    latest_dataset: Optional[pd.DataFrame] = None,
    epochs: int = EPOCHS,
    batch_size: int = 64,
    learning_rate_scale: float = 0.2,
    latest_weight: int = 3,
) -> Dict[str, Any]:
    """
    기존 모델과 스케일러를 사용하여 추가 학습(fine-tuning)을 수행합니다.

    Returns:
        dict: 학습 결과 정보 (trained, mode, epochs, learning_rate 등)
    """
    _ensure_paths()
    if not (_artifacts_available() and Path(MODEL_SAVE_PATH).exists()):
        raise FileNotFoundError("기존 모델/아티팩트가 없어 추가 학습을 수행할 수 없습니다.")

    if dataset is None:
        dataset = load_dataset()

    numeric_df, feature_cols_candidate = _prepare_numeric_dataset(dataset)
    x_scaler, y_scaler, metadata = _load_artifacts()
    feature_cols = metadata.get("feature_cols", feature_cols_candidate)

    missing_features = [col for col in feature_cols if col not in numeric_df.columns]
    if missing_features:
        raise ValueError(f"추가 학습 데이터에 필요한 피처가 없습니다: {missing_features}")

    numeric_df = numeric_df[feature_cols + [TARGET_COL]].copy()

    latest_numeric: Optional[pd.DataFrame] = None
    if latest_dataset is not None:
        try:
            latest_numeric, _ = _prepare_numeric_dataset(latest_dataset)
            latest_numeric = latest_numeric[feature_cols + [TARGET_COL]].copy()
        except Exception:
            latest_numeric = None
    train_df, val_df = _train_val_split(numeric_df)

    if latest_numeric is not None:
        repeated_latest = pd.concat([latest_numeric] * max(latest_weight - 1, 1), ignore_index=True)
        train_df = pd.concat([train_df, repeated_latest], ignore_index=True)

    X_tr, y_tr = _prepare_sequences_for_split(train_df, feature_cols, x_scaler, y_scaler)
    if len(X_tr) == 0:
        raise ValueError("추가 학습 시퀀스를 생성하지 못했습니다. 데이터 길이를 확인하세요.")
    X_val, y_val = _prepare_sequences_for_split(val_df, feature_cols, x_scaler, y_scaler)
    val_data = (X_val, y_val) if len(X_val) > 0 else None

    model = keras_load_model(str(MODEL_SAVE_PATH))

    used_lr = None
    original_lr = None
    optimizer = model.optimizer
    try:
        if hasattr(optimizer, "learning_rate"):
            original_lr = float(K.get_value(optimizer.learning_rate))
            used_lr = original_lr
            if learning_rate_scale and learning_rate_scale > 0:
                used_lr = original_lr * learning_rate_scale
                K.set_value(optimizer.learning_rate, used_lr)
    except Exception:
        used_lr = None
        original_lr = None

    callbacks_list = [
        callbacks.EarlyStopping(monitor="val_loss", patience=3, restore_best_weights=True),
    ]
    history = model.fit(
        X_tr,
        y_tr,
        validation_data=val_data,
        epochs=epochs,
        batch_size=batch_size,
        callbacks=callbacks_list,
        verbose=1,
    )

    if original_lr is not None and used_lr is not None and original_lr != used_lr:
        try:
            K.set_value(optimizer.learning_rate, original_lr)
        except Exception:
            pass

    model.save(MODEL_SAVE_PATH)
    _export_model_plots(model)

    fine_tune_count = metadata.get("fine_tune_count", 0) + 1
    _save_artifacts(
        x_scaler,
        y_scaler,
        feature_cols,
        extra={
            "fine_tune_count": fine_tune_count,
            "last_fine_tuned_at": datetime.now().isoformat(),
        },
    )

    try:
        _save_loss_plot(history)
    except Exception:
        pass

    return {
        "trained": True,
        "mode": "incremental",
        "epochs": epochs,
        "batch_size": batch_size,
        "learning_rate": used_lr,
        "fine_tune_count": fine_tune_count,
    }


def process(dataset: Optional[pd.DataFrame] = None) -> Tuple[str, float, str]:
    """
    저장된 모델과 스케일러를 이용해 예측 및 평가 수행.
    """
    _ensure_paths()
    model_path = Path(MODEL_SAVE_PATH)
    if not model_path.exists():
        raise FileNotFoundError(f"저장된 모델이 없습니다: {MODEL_SAVE_PATH}")
    model = keras_load_model(str(model_path))

    if dataset is None:
        dataset = load_dataset()
    numeric_df, feature_cols = _prepare_numeric_dataset(dataset)

    x_scaler, y_scaler, metadata = _load_artifacts()
    meta_features = metadata.get("feature_cols", feature_cols)
    if set(meta_features) != set(feature_cols):
        missing = set(meta_features) - set(numeric_df.columns)
        if missing:
            raise ValueError(f"데이터에 필요한 피처가 없습니다: {sorted(missing)}")
        feature_cols = meta_features

    train_df, val_df = _train_val_split(numeric_df)
    eval_df = val_df if len(val_df) >= SEQ_LEN + HORIZON else numeric_df

    X_eval, y_eval_scaled = _prepare_sequences_for_split(eval_df, feature_cols, x_scaler, y_scaler)
    if len(X_eval) == 0:
        raise ValueError("평가 시퀀스를 생성할 수 없습니다.")

    pred_scaled = model.predict(X_eval)
    pred_values = y_scaler.inverse_transform(pred_scaled).ravel()
    true_values = y_scaler.inverse_transform(y_eval_scaled.reshape(-1, 1)).ravel()

    img_path = plot_predictions(true_values, pred_values)
    rmse_value, rmse_msg = return_rmse(true_values, pred_values)
    return img_path, rmse_value, rmse_msg


# ==============================
# 시각화 & 메트릭
# ==============================
def plot_predictions(actual: Iterable[float], predicted: Iterable[float]) -> str:
    actual_arr = np.asarray(list(actual), dtype=float)
    pred_arr = np.asarray(list(predicted), dtype=float)

    plt.clf()
    plt.figure(dpi=120)
    plt.plot(actual_arr, label="CO (actual)")
    plt.plot(pred_arr, label="CO (predicted)")
    plt.title("CO Prediction")
    plt.xlabel("Time Step")
    plt.ylabel("CO (ppm)")
    plt.legend()
    plt.tight_layout()
    plt.savefig(PREDICTION_PLOT_PATH)
    return str(PREDICTION_PLOT_PATH)


def _save_loss_plot(history) -> None:
    if history is None:
        return
    loss = history.history.get("loss")
    val_loss = history.history.get("val_loss")
    if not loss and not val_loss:
        return
    plt.clf()
    plt.figure(dpi=120)
    if loss:
        plt.plot(loss, label="loss")
    if val_loss:
        plt.plot(val_loss, label="val_loss")
    plt.title("Training Loss")
    plt.xlabel("Epoch")
    plt.ylabel("Loss")
    plt.legend()
    plt.tight_layout()
    out_path = Path(PREDICTION_PLOT_PATH).parent / "loss.png"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(out_path)


def return_rmse(actual: Iterable[float], predicted: Iterable[float]) -> Tuple[float, str]:
    actual_arr = np.asarray(list(actual), dtype=float)
    pred_arr = np.asarray(list(predicted), dtype=float)
    rmse = math.sqrt(mean_squared_error(actual_arr, pred_arr))
    msg = f"The root mean squared error is {rmse}."
    print(msg)
    _log_rmse(rmse, label="model_lstm_latest")
    return rmse, msg


# ==============================
# 스크립트 실행 진입점
# ==============================
if __name__ == "__main__":
    np.random.seed(RANDOM_STATE)
    import tensorflow as tf

    tf.random.set_seed(RANDOM_STATE)
    df = load_dataset()
    train_and_save(df, epochs=EPOCHS, batch_size=BATCH_SIZE)
