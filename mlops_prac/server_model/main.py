#### 다음 실습 코드는 학습 목적으로만 사용 바랍니다. 문의 : audit@korea.ac.kr 임성열 Ph.D.
#### 제공되는 실습 코드는 완성된 버전이 아니며, 일부 이스터 에그 (개선이 필요한 발견 사항)을 포함하고 있습니다.

# pip install fastapi "uvicorn[standard]" pandas pytz python-multipart
# pip install -U pip wheel
# pip install matplotlib

'''설치 패키지 설명 :
# fastapi, uvicorn[standard] : FastAPI를 통한 모델 서빙에 필요, uvicorn[standard]는 의존성 패키지까지 추가 설치
# pandas: pd (데이터프레임 처리)
# pytz: 시간대(timezone) 처리
# python-multipart: 파일 업로드 처리'''

# main.py
import os
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

from contextlib import asynccontextmanager
import asyncio
import base64
from datetime import datetime
import importlib
import os
from pathlib import Path
from typing import Dict, Optional, TYPE_CHECKING

import pandas as pd
import pytz
from fastapi import FastAPI, APIRouter, File, UploadFile, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, Response
# 상대 경로 사용, 현재 폴더인 servrer_model 상위 폴더에서 현 위치 인식
from fastapi.staticfiles import StaticFiles
# 정적 마운트 아래에 추가
from fastapi import Response

if TYPE_CHECKING:  # 타입 힌트 전용(런타임 의존성은 지연 로딩)
    from . import model as model_module
    from . import weight_used_model as weight_module
    from . import write as write_module

# 시간 컬럼 자동 인식 후보 (CO 데이터셋 호환)
TIME_COL_CANDIDATES = [
    "Date", "date", "datetime", "timestamp", "time", "DateTime", "Time (s)"
]

def _import_module(module_name: str, *, required: bool = True):
    """server_model 내부 모듈을 지연 로딩 (필요 시 HTTP 예외 변환)"""
    try:
        return importlib.import_module(f".{module_name}", package=__package__)
    except ModuleNotFoundError as exc:
        if required:
            raise HTTPException(status_code=500, detail=f"모듈 '{module_name}'을(를) 찾을 수 없습니다: {exc}") from exc
        return None
    except Exception as exc:
        if required:
            raise HTTPException(status_code=500, detail=f"모듈 '{module_name}' 로딩 실패: {exc}") from exc
        return None

def _find_time_col(df: pd.DataFrame):
    for c in df.columns:
        if c in TIME_COL_CANDIDATES:
            return c
    return None

# uvicorn 실행 위치에 따라서, 파일 경로 식별이 달라지는 점 확인하기 (현재 디렉토리 위치는 model_serving이고, 하위에 server_model 디렉토리내에 main.py가 있다고 할 때)
# python -m uvicorn server_model.main:app --port 8001 --reload

# from . import config
# 이 경우는 상대 경로로써, 현재 실행 중인 main.py와 같은 디렉토리 위치에서 config.py 찾아서 가져오므로, 해당 파일 확인 필요
# model_serving/server_model/config.py

from config import UPLOAD_DIR, IMAGE_DIR, MODEL_IMG_DIR, RETRAIN_RMSE_THRESHOLD
from . import db
# 이 경우는 현재 uvicorn 실행한 경로 위치인 model_serving과 같은 디렉토리 위치에서 config.py 찾아서 가져오므로, 해당 파일 확인 필요
# model_serving/config.py

# -------------------------------------------------
# 경로/디렉터리 및 프리픽스(root_path)
# -------------------------------------------------
STD_DIR = Path(__file__).resolve().parents[1]          # .../model_serving_win
PUBLIC_DIR = STD_DIR / "vue-frontend" / "dist"   
# 프록시 하위 경로에서 서비스할 경우 설정 (예: /api/v2)
APP_ROOT_PATH = os.getenv("APP_ROOT_PATH", "").rstrip("/")  # 빈 문자열 또는 "/api/v2"

# 타임존
timezone = pytz.timezone("Asia/Seoul")

router = APIRouter()

# -------------------------------------------------
# Lifespan: 스타트업을 가볍게 (블로킹 작업 금지)
# -------------------------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    # 정적/결과 디렉터리 보장
    for d in (PUBLIC_DIR, UPLOAD_DIR, IMAGE_DIR, MODEL_IMG_DIR):
        Path(d).mkdir(parents=True, exist_ok=True)
    yield
    # 종료 시 별도 정리 없음

app = FastAPI(
    lifespan=lifespan,
    root_path=APP_ROOT_PATH,           # ✅ 프리픽스 반영
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 필요 시 도메인 제한
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# /static 경로에 정적 리소스 제공
app.mount("/assets", StaticFiles(directory=PUBLIC_DIR / "assets"), name="assets")
app.mount("/static", StaticFiles(directory=PUBLIC_DIR), name="static")

@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    ico = PUBLIC_DIR / "favicon.ico"
    if ico.exists():
        return FileResponse(str(ico), media_type="image/x-icon")
    png = PUBLIC_DIR / "favicon.png"
    if png.exists():
        return FileResponse(str(png), media_type="image/png")
    return Response(status_code=204)  # 404 대신 조용히 처리

# 간단한 요청 로그 (디버그용)
@app.middleware("http")
async def log_requests(request: Request, call_next):
    resp: Response
    try:
        resp = await call_next(request)
    finally:
        # 필요한 경우 상세 로깅 추가
        pass
    return resp

# -------------------------------------------------
# 유틸
# -------------------------------------------------
def _b64_png(path: Path) -> str:
    """PNG 파일을 data URI(base64)로 변환"""
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"Image not found: {path}")
    try:
        with open(path, "rb") as f:
            encoded = base64.b64encode(f.read()).decode("ascii")
        return "data:image/png;base64," + encoded
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error reading image: {e}")

async def _read_csv_async(file_path: Path) -> pd.DataFrame:
    """CSV를 스레드에서 읽기 (이벤트 루프 비블로킹)
    - 날짜/시간 컬럼을 자동 탐지해 DatetimeIndex로 설정
    """
    def _read():
        df = pd.read_csv(file_path)
        tcol = _find_time_col(df)
        if tcol is None:
            raise ValueError("시간 컬럼(Date/Datetime/Time (s) 등)을 찾을 수 없습니다.")
        # 우선 숫자로 시도 (Time (s) 대응)
        as_num = pd.to_numeric(df[tcol], errors="coerce")
        if as_num.notna().mean() > 0.9:  # 대다수 숫자면 숫자 인덱스 사용
            df[tcol] = as_num
            idxed = df.dropna(subset=[tcol]).set_index(tcol)
        else:
            try:
                df[tcol] = pd.to_datetime(df[tcol])
            except Exception as exc:
                raise ValueError(f"시간 컬럼 파싱 실패: {tcol} ({exc})") from exc
            idxed = df.set_index(tcol)
        idxed = idxed.sort_index()
        return idxed.fillna("NaN")
    return await asyncio.to_thread(_read)


# -------------------------------------------------
# 헬스체크 / 루트
# -------------------------------------------------
@app.get("/health")
def health():
    return {"status": "ok", "root_path": APP_ROOT_PATH or "/"}

@app.get("/")
def root():
    """
    index.html을 반환하되, 프리픽스가 있을 경우 <base href=".../">를 주입해
    정적 자원 경로 문제를 완화합니다.
    """
    index_html = PUBLIC_DIR / "index.html"
    if not index_html.exists():
        return {"message": "public/index.html not found. Place your frontend under /public or use /static."}

    html = index_html.read_text(encoding="utf-8", errors="ignore")

    rp = APP_ROOT_PATH or "/"
    # 이미 base가 없다면 <head> 바로 뒤에 주입
    if "<base" not in html.lower():
        html = html.replace("<head>", f'<head><base href="{rp if rp.endswith("/") else rp + "/"}">', 1)

    return HTMLResponse(content=html)

# -------------------------------------------------
# 업로드/예측
# -------------------------------------------------
@router.post("/upload")
async def post_data_set(file: UploadFile = File(...)):
    """
    CSV 업로드 → 두 LSTM 모델(weight_used_model, model)로 예측 수행
    - 무거운 연산은 모두 스레드로 오프로드하여 서버 반응성 유지
    - 모델 모듈은 요청 시 동적 임포트(스타트업 블로킹 방지)
    """
    try:
        # 1) 저장 경로 구성
        current_time = datetime.now(timezone).strftime("%Y%m%d_%H%M%S")
        new_filename = f"{current_time}_{file.filename}"
        file_location = Path(UPLOAD_DIR) / new_filename

        # 2) 업로드 파일 저장
        contents = await file.read()
        await asyncio.to_thread(file_location.write_bytes, contents)

        # 3) CSV 로드
        dataset = await _read_csv_async(file_location)

        # 3-1) 원본 CSV를 PostgreSQL에 기록 (환경 미설정 시 자동 무시)
        csv_logged = False
        try:
            csv_logged = await asyncio.to_thread(db.log_uploaded_csv, new_filename, dataset.copy())
        except Exception as log_exc:  # pragma: no cover - 로깅 실패는 무시
            print(f"[warn] failed to persist CSV log: {log_exc}")

        # 4) 모듈 지연 임포트
        weight_mod = _import_module("weight_used_model", required=False)
        model_mod = _import_module("model")

        retrained = False
        retrain_reasons: list[str] = []
        previous_metrics = None
        model_update_details: Dict[str, object] | None = None
        result_visualizing_LSTM_v2: Optional[str] = None
        result_evaluating_LSTM_v2_value: Optional[float] = None
        result_evaluating_LSTM_v2: Optional[str] = None
        need_reprocess = False
        combined_dataset: Optional[pd.DataFrame] = None

        # 5) 예측 실행 (스레드 오프로드)
        try:
            (
                result_visualizing_LSTM_v2,
                result_evaluating_LSTM_v2_value,
                result_evaluating_LSTM_v2,
            ) = await asyncio.to_thread(model_mod.process, dataset)
        except Exception as initial_exc:
            retrain_reasons.append(
                "기존 모델 예측 중 오류가 발생하여 업로드된 데이터로 재학습을 진행했습니다."
            )
            try:
                await asyncio.to_thread(model_mod.train_and_save, dataset)
                retrained = True
                need_reprocess = True
                model_update_details = {"mode": "full", "reason": f"initial_error: {initial_exc}"}
            except Exception as retrain_exc:
                raise HTTPException(
                    status_code=500,
                    detail=f"모델 예측/재학습에 실패했습니다. 원인: {initial_exc} / {retrain_exc}",
                ) from retrain_exc

        threshold_enabled = (
            RETRAIN_RMSE_THRESHOLD is not None and RETRAIN_RMSE_THRESHOLD > 0
        )
        incremental_error: Optional[str] = None
        if (
            threshold_enabled
            and result_evaluating_LSTM_v2_value is not None
            and result_evaluating_LSTM_v2_value > RETRAIN_RMSE_THRESHOLD
        ):
            previous_metrics = {
                "rmse_value": result_evaluating_LSTM_v2_value,
                "rmse_message": result_evaluating_LSTM_v2,
            }
            threshold_reason = (
                f"RMSE {result_evaluating_LSTM_v2_value:.4f} exceeded threshold "
                f"{RETRAIN_RMSE_THRESHOLD:.4f}, retraining triggered."
            )
            retrain_reasons.append(threshold_reason)
            try:
                inc_result = await asyncio.to_thread(
                    model_mod.train_incremental,
                    dataset,
                )
                retrained = bool(inc_result.get("trained"))
                if retrained:
                    model_update_details = inc_result
                    need_reprocess = True
                    retrain_reasons.append("증분 학습(incremental fine-tuning)이 수행되었습니다.")
                else:
                    incremental_error = "추가 학습이 수행되지 않았습니다."
            except FileNotFoundError:
                incremental_error = "기존 모델 또는 아티팩트가 없어 전체 재학습으로 전환했습니다."
            except Exception as inc_exc:
                incremental_error = f"추가 학습 실패: {inc_exc}"

            if not retrained:
                if incremental_error:
                    retrain_reasons.append(incremental_error)
                if combined_dataset is None:
                    try:
                        base_dataset = await asyncio.to_thread(model_mod._load_training_dataset)
                    except FileNotFoundError:
                        base_dataset = None
                    if base_dataset is not None:
                        combined_dataset = pd.concat([base_dataset, dataset], axis=0, ignore_index=True)
                    else:
                        combined_dataset = dataset
                await asyncio.to_thread(model_mod.train_and_save, combined_dataset)
                retrained = True
                need_reprocess = True
                update_info = {"mode": "full", "reason": "fallback_full_retrain"}
                if model_update_details:
                    update_info["previous_update"] = model_update_details
                model_update_details = update_info
                retrain_reasons.append("전체 데이터로 재학습을 수행했습니다.")

        if need_reprocess or result_visualizing_LSTM_v2 is None:
            (
                result_visualizing_LSTM_v2,
                result_evaluating_LSTM_v2_value,
                result_evaluating_LSTM_v2,
            ) = await asyncio.to_thread(model_mod.process, dataset)

        retrain_reason = " ".join(reason for reason in retrain_reasons if reason) if retrain_reasons else None

        weight_visual_b64 = None
        weight_rmse_value = None
        weight_rmse_msg = None
        weight_error = None
        if weight_mod is None:
            weight_error = "weight_used_model 모듈을 로드할 수 없습니다."
        else:
            try:
                (
                    result_visualizing_LSTM,
                    result_evaluating_LSTM_value,
                    result_evaluating_LSTM,
                ) = await asyncio.to_thread(weight_mod.process, dataset)
                weight_img_path = Path(result_visualizing_LSTM)
                if not weight_img_path.exists():
                    raise FileNotFoundError(f"File not found: {weight_img_path}")
                weight_visual_b64 = _b64_png(weight_img_path)
                weight_rmse_value = result_evaluating_LSTM_value
                weight_rmse_msg = result_evaluating_LSTM
            except Exception as weight_exc:
                weight_error = str(weight_exc)

        img2 = Path(result_visualizing_LSTM_v2)
        if not img2.exists():
            raise HTTPException(status_code=500, detail=f"File not found: {img2}")

        response_payload = {
            "result_visualizing_LSTM": weight_visual_b64,
            "result_evaluating_LSTM": weight_rmse_msg,
            "result_evaluating_LSTM_value": weight_rmse_value,
            "result_visualizing_LSTM_v2": _b64_png(img2),
            "result_evaluating_LSTM_v2": result_evaluating_LSTM_v2,
            "result_evaluating_LSTM_v2_value": result_evaluating_LSTM_v2_value,
            "saved_filename": new_filename,
            "model_retrained": retrained,
            "rmse_threshold": RETRAIN_RMSE_THRESHOLD,
        }
        if model_update_details:
            response_payload["model_update_details"] = model_update_details
        if weight_error:
            response_payload["weight_model_error"] = "weight_used_model 처리 중 오류가 발생했습니다."
            response_payload["weight_model_error_detail"] = weight_error

        # -------------------------------------------------
        # Chart y-axis bounds (for frontend charts)
        # - Flow rate: fixed [235, 245]
        # - Temperature: trimmed auto bounds with padding
        # -------------------------------------------------
        try:
            chart_bounds: Dict[str, Dict[str, float | int | bool]] = {}
            # Flow fixed bounds (apply regardless of data presence)
            chart_bounds["Flow rate (mL/min)"] = {"min": 235.0, "max": 245.0, "fixed": True}

            # Temperature dynamic bounds if column exists
            temp_col_candidates = [
                "Temperature (C)",
                "Temperature (°C)",
                "Temperature",
            ]
            temp_col = next((c for c in temp_col_candidates if c in dataset.columns), None)
            if temp_col is not None:
                s = pd.to_numeric(dataset[temp_col], errors="coerce").dropna()
                if len(s) > 0:
                    trim = 0.20
                    q_low = s.quantile(trim)
                    q_high = s.quantile(1 - trim)
                    vmin = float(q_low)
                    vmax = float(q_high)
                    if vmin == vmax:
                        pad = max(0.01, abs(vmin) * 0.01)
                    else:
                        pad = max((vmax - vmin) * 0.08, 0.01)
                    ymin = float(vmin - pad)
                    ymax = float(vmax + pad)
                    chart_bounds[temp_col] = {
                        "min": ymin,
                        "max": ymax,
                        "trimPercent": int(trim * 100),
                        "fixed": False,
                    }
        except Exception as _:
            # If any issue computing bounds, do not block request
            pass

        if 'chart_bounds' not in response_payload and locals().get('chart_bounds'):
            response_payload["chart_bounds"] = chart_bounds

        if retrained and previous_metrics:
            response_payload.update(
                {
                    "previous_model_rmse_value": previous_metrics["rmse_value"],
                    "previous_model_rmse_message": previous_metrics["rmse_message"],
                }
            )
        if retrain_reason:
            response_payload["model_retrain_reason"] = retrain_reason

        rmse_logged = False
        if result_evaluating_LSTM_v2_value is not None:
            try:
                rmse_logged = await asyncio.to_thread(
                    db.log_rmse,
                    new_filename,
                    float(result_evaluating_LSTM_v2_value),
                    result_evaluating_LSTM_v2 or "",
                )
            except Exception as log_exc:  # pragma: no cover
                print(f"[warn] failed to persist RMSE log: {log_exc}")

        response_payload["db_log"] = {"csv_logged": csv_logged, "rmse_logged": rmse_logged}

        try:
            report_timestamp = datetime.now(timezone)
            rmse_records = [
                {
                    "timestamp": report_timestamp,
                    "rmse": result_evaluating_LSTM_v2_value,
                    "label": "model_lstm_latest",
                },
                {
                    "timestamp": report_timestamp,
                    "rmse": result_evaluating_LSTM_value,
                    "label": "weight_model_latest",
                },
            ]
            if retrained and previous_metrics:
                rmse_records.append(
                    {
                        "timestamp": report_timestamp,
                        "rmse": previous_metrics["rmse_value"],
                        "label": "model_lstm_previous",
                    }
                )
            write_mod = _import_module("write", required=False)
            if write_mod is None:
                response_payload["report_error"] = "write 모듈을 로드할 수 없어 보고서를 만들지 않았습니다."
            else:
                report_result = await asyncio.to_thread(write_mod.run_report, rmse_records)
                metrics_serializable: Dict[str, object] = {}
                for key, value in report_result.get("metrics", {}).items():
                    if isinstance(value, datetime):
                        metrics_serializable[key] = value.strftime("%Y-%m-%d %H:%M:%S")
                    elif isinstance(value, (int, float, bool)) or value is None:
                        metrics_serializable[key] = value
                    else:
                        metrics_serializable[key] = str(value)

                response_payload["report"] = {
                    "docx_path": report_result.get("docx_path"),
                    "chart_path": report_result.get("chart_path"),
                    "meta_path": report_result.get("meta_path"),
                    "metrics": metrics_serializable,
                }
        except Exception as report_exc:  # pragma: no cover - 보고서 실패는 응답만 전달
            response_payload["report_error"] = str(report_exc)

        return response_payload

    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# -------------------------------------------------
# 다운로드/뷰
# -------------------------------------------------
@router.get("/download")
async def download():
    """weight_used_model이 생성한 stock 예측 이미지를 다운로드"""
    try:
        weight_mod = _import_module("weight_used_model")
        img_name = Path(weight_mod.get_stock_png())
        if not img_name.exists():
            raise HTTPException(status_code=404, detail=f"File not found: {img_name}")
        return FileResponse(path=str(img_name), media_type="image/png", filename=img_name.name)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/download_shapes")
async def download_model_architecture_shapes():
    """weight_used_model이 생성한 모델 구조(shapes) 이미지를 다운로드"""
    try:
        weight_mod = _import_module("weight_used_model")
        img_name = Path(weight_mod.get_model_shapes_png())
        if not img_name.exists():
            raise HTTPException(status_code=404, detail=f"File not found: {img_name}")
        return FileResponse(path=str(img_name), media_type="image/png", filename=img_name.name)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/view-download")
async def view_downloaded_image():
    """weight_used_model이 생성한 stock 예측 이미지를 HTML로 보기"""
    try:
        weight_mod = _import_module("weight_used_model")
        img_name = Path(weight_mod.get_stock_png())
        img_base64 = _b64_png(img_name)
        return HTMLResponse(
            content=f"""
            <html>
                <body>
                    <h1>Downloaded Stock Prediction Image</h1>
                    <img src="{img_base64}" alt="Stock Prediction Image" />
                </body>
            </html>
            """
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

app.include_router(router)

# 실행 명령어 예시: 순서대로 백엔드 띄운 후, 프론트엔드 띄우기, 현재 디렉토리 server_model 상위에서 실행 (상대 경로 . 사용)
# python -m uvicorn server_model.main:app --port 8001 --reload
# http://localhost:8001/static/index.html
