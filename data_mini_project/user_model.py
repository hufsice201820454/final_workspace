
from __future__ import annotations
import numpy as np
from typing import Dict

from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.preprocessing import StandardScaler

def evaluate_models(X: np.ndarray, y: np.ndarray, cv: int=5) -> Dict:
    results = {}

    # ── Baseline 1: Logistic Regression (scaling 포함)
    scaler = StandardScaler()
    Xs = scaler.fit_transform(X)
    lr = LogisticRegression(max_iter=2000, class_weight="balanced")
    res_lr_auc = cross_val_score(lr, Xs, y, cv=cv, scoring="roc_auc", n_jobs=-1)
    res_lr_acc = cross_val_score(lr, Xs, y, cv=cv, scoring="accuracy", n_jobs=-1)
    results["LR_ROC_AUC_mean"] = float(res_lr_auc.mean())
    results["LR_ACC_mean"]     = float(res_lr_acc.mean())

    # ── Baseline 2: RandomForest
    rf = RandomForestClassifier(n_estimators=400, n_jobs=-1, random_state=42, class_weight="balanced_subsample")
    res_rf_auc = cross_val_score(rf, X, y, cv=cv, scoring="roc_auc", n_jobs=-1)
    res_rf_acc = cross_val_score(rf, X, y, cv=cv, scoring="accuracy", n_jobs=-1)
    results["RF_ROC_AUC_mean"] = float(res_rf_auc.mean())
    results["RF_ACC_mean"]     = float(res_rf_acc.mean())

    return results, lr , rf
