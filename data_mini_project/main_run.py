
# main_run.py
from __future__ import annotations
import os, json, pandas as pd
from tox_pipeline_core import build_features
from user_model import evaluate_models

CSV_PATH = os.environ.get("CSV_PATH", "C:/workspace/data_mini_project/train.csv")

def main():
    df = pd.read_csv(CSV_PATH)
    X, payload = build_features(df, prefer_fp_for_union="fcfp")  # "ecfp"/"fcfp"/"ptfp" 선택 가능
    y = payload["y"]
    meta = payload["meta"]

    print("=== SUMMARY ===")
    print(json.dumps(meta, indent=2, ensure_ascii=False))

    if y is None:
        print("[WARN] No label column found—skip modeling.")
        return

    scores, lr, rf = evaluate_models(X, y, cv=5)
    print("=== CV SCORES ===")
    print(json.dumps(scores, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()
