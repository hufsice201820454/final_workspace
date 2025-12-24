"""
보조(weight) 모델 서빙 모듈.
현재는 주 모델(model.py)과 동일한 파이프라인을 사용해 결과를 반환합니다.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional, Tuple

import pandas as pd

from config import MODEL_SHAPES_PLOT_PATH, PREDICTION_PLOT_PATH
from . import model as primary_model


def process(dataset: Optional[pd.DataFrame] = None) -> Tuple[str, float, str]:
    """
    주 모델과 동일한 방식으로 예측 및 평가 수행.
    """
    return primary_model.process(dataset)


def get_model_shapes_png() -> str:
    """모델 구조(shapes) 이미지 경로 반환"""
    Path(MODEL_SHAPES_PLOT_PATH).parent.mkdir(parents=True, exist_ok=True)
    return str(MODEL_SHAPES_PLOT_PATH)


def get_stock_png() -> str:
    """예측 결과 이미지 경로 반환"""
    Path(PREDICTION_PLOT_PATH).parent.mkdir(parents=True, exist_ok=True)
    return str(PREDICTION_PLOT_PATH)
