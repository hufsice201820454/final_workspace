# config.py

import os
from pathlib import Path

# 기본 경로 (끝에 '\' 금지). 환경변수 BASE_DIR이 있으면 우선 사용.
BASE_DIR = Path(os.getenv("BASE_DIR", "C:\workspace\mlops_prac\server")).resolve()

# 디렉터리
UPLOAD_DIR    = BASE_DIR / "uploaded_files"
MODEL_DIR     = BASE_DIR / "model"
IMAGE_DIR     = BASE_DIR / "view-model-architecture"
MODEL_IMG_DIR = BASE_DIR / "model-images"

# 파일 경로
DATA_PATH               = UPLOAD_DIR / "new_data.csv"
MODEL_SAVE_PATH         = MODEL_DIR / "co_lstm.keras"
MODEL_PLOT_PATH         = IMAGE_DIR / "model.png"
MODEL_SHAPES_PLOT_PATH  = IMAGE_DIR / "shapes" / "model_shapes.png"
PREDICTION_PLOT_PATH    = IMAGE_DIR / "co.png"
RETRAIN_RMSE_THRESHOLD = float(os.getenv("RETRAIN_RMSE_THRESHOLD", "0.15"))