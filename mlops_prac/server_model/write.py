#write.py 재하 코드랑 합쳐야 함, log파일을 읽고 log파일을 기반으로 보고서 작성 로직 작성
#임의로 log파일을 생성하고 보고서를 작성 예정
#보고서의 Template는 OpenAI key를 사용

#보고서 자동 작성 로직을 만드려면 
"""
AIOps RMSE 보고서 자동 생성 스크립트
- 입력: LOG_PATH = r"D:\workspace\MLOps\model_serving\server\log\app.log"
- .env: OPEN_API_KEY=[YOUR_KEY]
- 출력: D:\workspace\MLOps\model_serving\server\reports\AIOps_RMSE_Report_YYYYMMDD_HHMM.docx
"""

import os
import re
import json
import math
import statistics as stats
from datetime import datetime, timezone
from typing import List, Tuple, Dict, Optional, Iterable, Any

# ---- 1) 경로/상수 ----------------------------------------------------------
LOG_PATH = r"C:\workspace\mlops_prac\server\app.log"  # (요청 고정)
BASE_DIR = os.path.dirname(LOG_PATH)
REPORT_DIR = os.path.join(BASE_DIR, "reports")
ASSET_DIR  = os.path.join(BASE_DIR, "reports", "_assets")
RMSE_HISTORY_PATH = os.path.join(REPORT_DIR, "rmse_history.csv")
os.makedirs(REPORT_DIR, exist_ok=True)
os.makedirs(ASSET_DIR,  exist_ok=True)

# ---- 2) 의존성: .env, OpenAI, docx, matplotlib -----------------------------
# pip install python-dotenv openai python-docx matplotlib pandas
from dotenv import load_dotenv, find_dotenv
load_dotenv(find_dotenv(), override=True)

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")  # .env 에 보관된 키
if not OPENAI_API_KEY:
    raise RuntimeError("OPENAI_API_KEY not found in .env")
else:
    print("OPENAI_API_KEY is available application will be started")
    # Sanitize possible whitespace to avoid HTTP header errors
    OPENAI_API_KEY = OPENAI_API_KEY.strip()

# OpenAI 최신 SDK (v1.x)
try:
    from openai import OpenAI
    openai_client = OpenAI(api_key=OPENAI_API_KEY)
    _OPENAI_IS_V1 = True
except Exception:
    # 구버전 호환 (필요시)
    import openai
    openai.api_key = OPENAI_API_KEY
    _OPENAI_IS_V1 = False

from docx import Document
from docx.shared import Inches, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
import pandas as pd
import matplotlib.pyplot as plt

# ---- 3) 로그 파싱 -----------------------------------------------------------
LOG_LINE_PATTERN = re.compile(
    r"^(?P<ts>\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}).*RMSE\D+(?P<rmse>[0-9]+(?:\.[0-9]+)?)",
    re.IGNORECASE
)

def parse_rmse_log(log_path: str) -> pd.DataFrame:
    """
    로그에서 (timestamp, rmse) DataFrame 생성
    """
    if not os.path.exists(log_path):
        raise FileNotFoundError(f"Log not found: {log_path}")

    rows = []
    with open(log_path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            m = LOG_LINE_PATTERN.search(line.strip())
            if m:
                ts = datetime.strptime(m.group("ts"), "%Y-%m-%d %H:%M:%S")
                rmse = float(m.group("rmse"))
                rows.append({"timestamp": ts, "rmse": rmse})

    if not rows:
        raise ValueError("No RMSE lines parsed from log. Check format.")

    df = pd.DataFrame(rows).sort_values("timestamp").reset_index(drop=True)
    return df


def records_to_dataframe(records: Iterable[Dict[str, Any]]) -> pd.DataFrame:
    """
    외부에서 전달된 RMSE 레코드(timestamp, rmse)를 DataFrame으로 변환
    """
    rows = []
    for rec in records:
        if "rmse" not in rec:
            raise ValueError("RMSE value missing in record")
        ts = rec.get("timestamp")
        if ts is None:
            ts_obj = datetime.now()
        elif isinstance(ts, datetime):
            ts_obj = ts
        elif isinstance(ts, str):
            try:
                ts_obj = datetime.fromisoformat(ts)
            except ValueError:
                ts_obj = datetime.strptime(ts, "%Y-%m-%d %H:%M:%S")
        elif isinstance(ts, (int, float)):
            ts_obj = datetime.fromtimestamp(ts)
        else:
            raise ValueError(f"Unsupported timestamp type: {type(ts)}")

        if ts_obj.tzinfo is not None:
            ts_obj = ts_obj.astimezone(timezone.utc).replace(tzinfo=None)

        rows.append(
            {
                "timestamp": ts_obj,
                "rmse": float(rec["rmse"]),
                "label": rec.get("label"),
            }
        )

    if not rows:
        raise ValueError("No RMSE records provided.")

    df = pd.DataFrame(rows).sort_values("timestamp").reset_index(drop=True)
    return df

# ---- 4) 지표/드리프트 신호 계산 --------------------------------------------
def compute_metrics(df: pd.DataFrame) -> Dict:
    s = df["rmse"].astype(float)
    n = len(s)

    # 기본 통계
    mean_rmse = float(s.mean())
    median_rmse = float(s.median())
    std_rmse = float(s.std(ddof=1)) if n > 1 else 0.0
    min_rmse = float(s.min())
    max_rmse = float(s.max())

    # 최근 구간(마지막 20% vs 이전 80%) 분할 비교로 간단 드리프트 가설
    split_idx = max(1, int(n * 0.8))
    head, tail = s.iloc[:split_idx], s.iloc[split_idx:]
    tail_mean = float(tail.mean()) if len(tail) else mean_rmse
    head_mean = float(head.mean()) if len(head) else mean_rmse
    mean_shift = tail_mean - head_mean

    # 비율 변화(최근 값 vs 초기 값)
    pct_change_vs_first = float(((s.iloc[-1] - s.iloc[0]) / (s.iloc[0] + 1e-9)) * 100.0) if n > 1 else 0.0
    pct_change_last5 = None
    if n >= 6:
        base = s.iloc[-6]
        pct_change_last5 = float(((s.iloc[-1] - base) / (base + 1e-9)) * 100.0)

    # 단순 드리프트 판단 규칙(보수적으로)
    #  - 최근 20% 평균이 이전 80% 평균보다 유의하게 큼 + z-score 상위 구간 존재
    drift_signals = []

    # z-score 이상치 (최근 20% 내 z>2.0 비율)
    zscores = ((s - mean_rmse) / (std_rmse + 1e-9)).fillna(0.0)
    tail_z = zscores.iloc[split_idx:] if len(zscores) > split_idx else pd.Series([])
    high_z_ratio = float((tail_z > 2.0).mean()) if len(tail_z) else 0.0
    if len(tail) and tail_mean > head_mean * 1.05 and high_z_ratio >= 0.2:
        drift_signals.append("최근 구간 평균이 과거 대비 유의한 상향 이동(+5%↑)이며, 고 z-score 비율이 높음(≥20%).")

    # 추세선(단순): 증가 기울기?
    x = pd.Series(range(n), dtype=float)
    slope = float(((x - x.mean()) * (s - s.mean())).sum() / ((x - x.mean())**2).sum() + 1e-9)
    if slope > 0.01:  # 임계값은 도메인에 맞게 조정
        drift_signals.append("시간 경과에 따른 RMSE 상승 추세(양의 기울기) 관찰.")

    # 요약
    return {
        "count": int(n),
        "mean_rmse": mean_rmse,
        "median_rmse": median_rmse,
        "std_rmse": std_rmse,
        "min_rmse": min_rmse,
        "max_rmse": max_rmse,
        "head_mean": float(head_mean),
        "tail_mean": float(tail_mean),
        "mean_shift": float(mean_shift),
        "pct_change_vs_first": pct_change_vs_first,
        "pct_change_last5": pct_change_last5,
        "high_z_ratio_recent": high_z_ratio,
        "slope": slope,
        "drift_signals": drift_signals,
        "last_timestamp": df["timestamp"].iloc[-1].strftime("%Y-%m-%d %H:%M:%S"),
        "first_timestamp": df["timestamp"].iloc[0].strftime("%Y-%m-%d %H:%M:%S"),
    }

# ---- 5) 시각화(차트) --------------------------------------------------------
def plot_rmse_series(df: pd.DataFrame, out_png: str) -> None:
    plt.figure(figsize=(10, 4.5))
    plt.plot(df["timestamp"], df["rmse"], marker="o")
    plt.title("RMSE Over Time")
    plt.xlabel("Timestamp")
    plt.ylabel("RMSE")
    plt.grid(True, linestyle="--", alpha=0.5)
    plt.tight_layout()
    plt.savefig(out_png, dpi=150)
    plt.close()

# ---- 6) LLM 요청(OPEN_API_KEY 사용) -----------------------------------------
def generate_aiops_report_text(metrics: Dict, df: pd.DataFrame) -> str:
    """
    LLM으로 한국어 AIOps 보고서 본문 생성
    - 입력: 계산된 지표(metrics), RMSE 시계열(요약)
    - 출력: 마크다운/프리텍스트 형태의 보고서 본문
    """
    # 프롬프트에 들어갈 간단 요약(토큰 절약)
    tail = df.tail(min(10, len(df)))[["timestamp", "rmse"]]
    tail_str = "\n".join([f"{r.timestamp.strftime('%Y-%m-%d %H:%M:%S')} | RMSE={r.rmse:.3f}" for r in tail.itertuples()])

    # Recent (last 20% or min 10) summary metrics added to prompt
    _recent_n = max(10, int(len(df) * 0.2))
    _recent_df = df.tail(_recent_n)
    _recent_s = _recent_df["rmse"].astype(float)
    _r_mean = float(_recent_s.mean()) if len(_recent_s) else float("nan")
    _r_median = float(_recent_s.median()) if len(_recent_s) else float("nan")
    _r_std = float(_recent_s.std(ddof=1)) if len(_recent_s) > 1 else 0.0
    _r_min = float(_recent_s.min()) if len(_recent_s) else float("nan")
    _r_max = float(_recent_s.max()) if len(_recent_s) else float("nan")

    tail_str = (
        f"[최근 데이터 요약 메트릭]\n"
        f"- 최근 표본 수: {len(_recent_s)}\n"
        f"- 최근 평균/중앙값/표준편차: {_r_mean:.4f} / {_r_median:.4f} / {_r_std:.4f}\n"
        f"- 최근 최소/최대: {_r_min:.4f} / {_r_max:.4f}\n\n"
        f"[최근 10개 로그 스냅샷]\n" + tail_str
    )

    system_prompt = (
        "너는 AIOps 전문 분석가다. 아래 메트릭과 로그 요약을 바탕으로, 데이터 드리프트로 인한 재학습 필요성을 "
        "경영진/운영팀 모두 이해할 수 있게 한국어로 간결하고 논리적인 보고서를 작성하라. "
        "과도한 수사를 배제하고, 근거-결론-권고 순으로 정리하라."
    )
#요약 메트릭, 최근 데이터 요약 메트릭을 user prompt에서 둘다 생성한 후 보고서에 둘다 넣어야 함
    user_prompt = f"""
[요약 메트릭]
- 표본 수: {metrics['count']}
- 평균 RMSE: {metrics['mean_rmse']:.4f}, 중앙값: {metrics['median_rmse']:.4f}, 표준편차: {metrics['std_rmse']:.4f}
- 최소/최대 RMSE: {metrics['min_rmse']:.4f} / {metrics['max_rmse']:.4f}
- 초반 평균 vs 최근 평균: {metrics['head_mean']:.4f} → {metrics['tail_mean']:.4f} (이동: {metrics['mean_shift']:+.4f})
- 첫값 대비 최근값 증감률: {metrics['pct_change_vs_first']:.2f}%
- 최근 5개 기준 증감률: {metrics['pct_change_last5'] if metrics['pct_change_last5'] is not None else 'N/A'}%
- 최근 고 z-score(>2.0) 비율: {metrics['high_z_ratio_recent']:.2f}
- 시간 추세 기울기: {metrics['slope']:.4f}
- 구간: {metrics['first_timestamp']} ~ {metrics['last_timestamp']}
- 드리프트 시그널: {('없음' if not metrics['drift_signals'] else '; '.join(metrics['drift_signals']))}

[최근 10개 로그 스냅샷]
{tail_str}

[작성 요청]
1) 사실(지표와 로그) → 2) 분석(의미와 영향) → 3) 결론(재학습 필요성) → 4) 조치 권고(운영 계획) 순으로 600~900자 내 서술형.
5) 제목 1개, 하위 소제목(개요/분석/결론/권고) 사용.
6) 과장 금지, 수치와 근거는 위 정보에 기반.
"""

    if _OPENAI_IS_V1:
        # 최신 SDK
        resp = openai_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user",   "content": user_prompt},
            ],
            temperature=0.3,
        )
        return resp.choices[0].message.content.strip()
    else:
        # 구버전 대비
        resp = openai.ChatCompletion.create(
            model="gpt-4",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user",   "content": user_prompt},
            ],
            temperature=0.3,
        )
        return resp["choices"][0]["message"]["content"].strip()

# ---- 7) DOCX 생성 -----------------------------------------------------------
def build_docx(report_text: str, chart_png: Optional[str], metrics: Dict, out_path: str) -> None:
    doc = Document()

    # 폰트 사이즈 유틸
    def add_para(text, bold=False, size=11, align=None):
        p = doc.add_paragraph()
        run = p.add_run(text)
        run.bold = bold
        run.font.size = Pt(size)
        if align:
            p.alignment = align
        return p

    # 제목
    add_para("AIOps RMSE 변화 분석 보고서", bold=True, size=18, align=WD_ALIGN_PARAGRAPH.CENTER)
    add_para(f"기간: {metrics['first_timestamp']} ~ {metrics['last_timestamp']}", size=10, align=WD_ALIGN_PARAGRAPH.CENTER)
    add_para(" ")

    # 차트
    if chart_png and os.path.exists(chart_png):
        doc.add_picture(chart_png, width=Inches(6.0))
        add_para("그림 1. RMSE 시계열 변화", size=9, align=WD_ALIGN_PARAGRAPH.CENTER)
        add_para(" ")

    # 본문(LLM 결과)
    for line in report_text.splitlines():
        if line.strip().startswith("# "):
            add_para(line.replace("# ", ""), bold=True, size=14)
        elif line.strip().startswith("## "):
            add_para(line.replace("## ", ""), bold=True, size=12)
        else:
            add_para(line, size=11)

    # 저장
    doc.save(out_path)

# ---- 8) 보고서 실행 유틸 ----------------------------------------------------
def run_report(
    rmse_records: Optional[Iterable[Dict[str, Any]]] = None,
    persist_history: bool = True,
) -> Dict[str, Any]:
    """
    RMSE 레코드 또는 로그를 기반으로 보고서를 생성하고 경로를 반환한다.

    Args:
        rmse_records: 외부에서 전달된 RMSE 측정값 목록
        persist_history: True일 경우 내부 rmse_history.csv에 누적 저장
    """
    if rmse_records:
        df_new = records_to_dataframe(rmse_records)
        if persist_history and os.path.exists(RMSE_HISTORY_PATH):
            df_hist = pd.read_csv(RMSE_HISTORY_PATH, parse_dates=["timestamp"])
            df = pd.concat([df_hist, df_new], ignore_index=True)
        else:
            df = df_new
        df.sort_values("timestamp", inplace=True)
        df.reset_index(drop=True, inplace=True)
        if persist_history:
            df_to_save = df.copy()
            df_to_save["timestamp"] = df_to_save["timestamp"].dt.strftime("%Y-%m-%d %H:%M:%S")
            df_to_save.to_csv(RMSE_HISTORY_PATH, index=False, encoding="utf-8")
    else:
        df = parse_rmse_log(LOG_PATH)

    metrics = compute_metrics(df)

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    chart_png = os.path.join(ASSET_DIR, f"rmse_series_{ts}.png")
    plot_rmse_series(df, chart_png)

    report_text = generate_aiops_report_text(metrics, df)

    out_docx = os.path.join(REPORT_DIR, f"AIOps_RMSE_Report_{ts}.docx")
    build_docx(report_text, chart_png, metrics, out_docx)

    meta_json = os.path.join(REPORT_DIR, f"AIOps_RMSE_Report_{ts}.json")
    with open(meta_json, "w", encoding="utf-8") as f:
        json.dump(
            {"metrics": metrics, "docx": out_docx, "chart": chart_png, "generated_at": ts},
            f,
            ensure_ascii=False,
            indent=2,
        )

    print("✅ 보고서 생성 완료")
    print(f"- DOCX:  {out_docx}")
    print(f"- 차트:   {chart_png}")
    print(f"- 메타:   {meta_json}")

    return {
        "docx_path": out_docx,
        "chart_path": chart_png,
        "meta_path": meta_json,
        "metrics": metrics,
    }


def main():
    run_report()


if __name__ == "__main__":
    main()
