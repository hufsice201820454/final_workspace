from __future__ import annotations
import os
import re
from dataclasses import dataclass
from typing import Dict, List, Tuple, Optional

import numpy as np
import pandas as pd

from sklearn.decomposition import PCA, KernelPCA
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.cluster import KMeans
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.metrics import roc_auc_score, accuracy_score
from sklearn.preprocessing import StandardScaler

# =========================
# 0) CONFIG / DETECTORS
# =========================

@dataclass
class ColumnMap:
    smiles: str
    label: str
    ecfp: List[str]
    fcfp: List[str]
    ptfp: List[str]
    descriptors: Dict[str, str]  # e.g., {"MolWt": "MolWt_x", "clogp": "clogp", "TPSA":"TPSA", ...}

def _pick_first(df: pd.DataFrame, candidates: List[str]) -> Optional[str]:
    for c in candidates:
        if c in df.columns:
            return c
    return None

def detect_columns(df: pd.DataFrame) -> ColumnMap:
    cols = df.columns.tolist()
    low = [c.lower() for c in cols]
    cmap = dict(zip(low, cols))  # lower->original

    # SMILES
    smiles = None
    for key in ("smiles", "smile", "smile_string"):
        if key in cmap:
            smiles = cmap[key]; break
    if smiles is None:
        raise ValueError("SMILES column not found")

    # Label
    label = None
    for key in ("label", "target", "y"):
        if key in cmap:
            label = cmap[key]; break
    if label is None:
        raise ValueError("label/target column not found")

    # Fingerprints (prefix match)
    ecfp = [c for c in cols if c.lower().startswith("ecfp_")]
    fcfp = [c for c in cols if c.lower().startswith("fcfp_")]
    ptfp = [c for c in cols if c.lower().startswith("ptfp_")]

    # Descriptors: try common names in PDFs
    descriptor_aliases = {
        "MolWt": ["MolWt", "MolWt_x", "MolWt_y", "mw", "molecularweight", "mol_weight", "mol_wt"],
        "clogp": ["clogp", "logp", "LogP", "slogp"],
        "sa_score": ["sa_score", "sascore", "sa"],
        "qed": ["qed"],
        "TPSA": ["TPSA", "tpsa"],
        "HBD": ["NumHBD", "numhbd", "HBD"],
        "HBA": ["NumHBA", "numhba", "HBA"],
        "RotatableBonds": ["NumRotatableBonds", "rotatablebonds", "RotBonds"],
        "FractionCSP3": ["FractionCSP3", "fractioncsp3"],
        "HeavyAtomCount": ["HeavyAtomCount", "heavyatomcount"]
    }
    descriptors: Dict[str, str] = {}
    for k, cand in descriptor_aliases.items():
        found = _pick_first(df, [c for c in cand if c in cols])
        if found: descriptors[k] = found

    return ColumnMap(
        smiles=smiles,
        label=label,
        ecfp=ecfp,
        fcfp=fcfp,
        ptfp=ptfp,
        descriptors=descriptors
    )

# =========================
# 1) BASIC STATS
# =========================

def basic_stats(df: pd.DataFrame, cm: ColumnMap) -> Dict:
    y = df[cm.label].values
    label_counts = df[cm.label].value_counts().to_dict()
    return {
        "shape": df.shape,
        "label_counts": label_counts,
        "num_ecfp": len(cm.ecfp),
        "num_fcfp": len(cm.fcfp),
        "num_ptfp": len(cm.ptfp),
        "desc_present": list(cm.descriptors.keys()),
    }

# =========================
# 2) FINGERPRINT ANALYSIS
# =========================

def _binary_rate(arr: np.ndarray) -> float:
    # fraction of ones
    return float(arr.mean())

def fingerprint_sparsity(df: pd.DataFrame, fp_cols: List[str]) -> Dict:
    X = df[fp_cols].astype(np.float32).values
    return {
        "num_bits": X.shape[1],
        "avg_active_bits": float(X.sum(axis=1).mean()),
        "avg_activation_rate": float(X.mean())
    }

def bit_impact_scores(df: pd.DataFrame, fp_cols: List[str], label_col: str) -> pd.DataFrame:
    """
    Impact = |activation_rate(label=0) - activation_rate(label=1)|
    """
    X = df[fp_cols].astype(np.float32).values
    y = df[label_col].values
    mask_tox = (y == 0)
    mask_non = (y == 1)

    act_tox = X[mask_tox].mean(axis=0)
    act_non = X[mask_non].mean(axis=0)
    impact = np.abs(act_tox - act_non)

    out = pd.DataFrame({
        "bit": fp_cols,
        "act_rate_tox": act_tox,
        "act_rate_non": act_non,
        "impact": impact
    }).sort_values("impact", ascending=False).reset_index(drop=True)
    return out

def build_union_cnt_topbits(df: pd.DataFrame, fp_cols: List[str], label_col: str, N: int = 8) -> Tuple[pd.Series, List[str]]:
    """
    3조 전략: 독성↑/↓ Top-N bit을 추출하고, 샘플별로 해당 비트가 켜진 개수의 합을 하나의 지표로 사용.
    여기서는 'impact' 상위 N개를 union으로 잡는다.
    """
    top = bit_impact_scores(df, fp_cols, label_col).head(N)
    top_bits = top["bit"].tolist()
    union_cnt = df[top_bits].sum(axis=1).astype(int)
    return union_cnt, top_bits

def tanimoto_similarity_group_avg(df: pd.DataFrame, bit_cols: List[str], label_col: str) -> Dict[str, float]:
    """
    3조 전략: 라벨별 평균 타니모토 유사도
    """
    B = df[bit_cols].astype(bool).values
    y = df[label_col].values
    res = {}
    for g in [0, 1]:
        idx = np.where(y == g)[0]
        if len(idx) < 2:
            res[f"group_{g}_avg_tanimoto"] = np.nan
            continue
        sub = B[idx]
        # Compute average pairwise tanimoto
        # T = (A∧B).sum / (A∨B).sum; approximate via random sampling for speed if large
        n = sub.shape[0]
        pairs = min(5000, n*(n-1)//2)  # sample up to 5k pairs
        rng = np.random.default_rng(42)
        sims = []
        for _ in range(pairs):
            i, j = rng.integers(0, n, size=2)
            if i == j: continue
            a = sub[i]; b = sub[j]
            inter = np.logical_and(a, b).sum()
            union = np.logical_or(a, b).sum()
            sims.append(inter/union if union>0 else 0.0)
        res[f"group_{g}_avg_tanimoto"] = float(np.mean(sims)) if sims else np.nan
    return res

def pca_transform(df: pd.DataFrame, fp_cols: List[str], n_components: int = 64, scale: bool = False) -> np.ndarray:
    X = df[fp_cols].astype(np.float32).values
    if scale:
        X = StandardScaler(with_mean=True, with_std=True).fit_transform(X)
    pca = PCA(n_components=n_components, random_state=42)
    Z = pca.fit_transform(X)
    return Z

def attention_elixirfp_transform(
    df: pd.DataFrame,
    fp_cols: List[str],
    label_col: str,
    n_components: int = 128,
    kernel: str = "rbf",
    max_features_for_rf: Optional[int] = None
) -> np.ndarray:

    X = df[fp_cols].astype(np.float32).values
    y = df[label_col].astype(int).values

    used_cols = fp_cols
    XX = X
    if max_features_for_rf and X.shape[1] > max_features_for_rf:
        # pick most frequent bits first (higher variance); simple heuristic
        bit_var = X.mean(axis=0)  # activation rate
        idx = np.argsort(-bit_var)[:max_features_for_rf]
        XX = X[:, idx]
        used_cols = [fp_cols[i] for i in idx]

    rf = RandomForestClassifier(
        n_estimators=200, max_depth=None, n_jobs=-1, random_state=42,
        class_weight="balanced_subsample"
    )
    rf.fit(XX, y)
    imp = rf.feature_importances_
    # Map back to full set
    weights = np.zeros(X.shape[1], dtype=np.float32)
    if XX is X:
        weights[:] = imp
    else:
        for k, i in enumerate(idx):
            weights[i] = imp[k]

    w = weights / (weights.max() + 1e-12)
    w = 0.1 + 0.9 * w 

    Xw = X * w  # attention weighting
    kpca = KernelPCA(n_components=n_components, kernel=kernel, random_state=42)
    Zw = kpca.fit_transform(Xw)
    return Zw

def smiles_ngrams_tfidf(
    smiles: pd.Series,
    ngram_range: Tuple[int, int] = (3, 3),
    max_features: int = 2048,
    analyzer: str = "char"
) -> Tuple[np.ndarray, TfidfVectorizer]:

    smiles = smiles.fillna("").astype(str)
    vec = TfidfVectorizer(
        analyzer=analyzer,
        ngram_range=ngram_range,
        max_features=max_features,
        lowercase=False
    )
    X = vec.fit_transform(smiles)
    return X, vec

def cluster_smiles_features(X_tfidf, k: int = 5, random_state: int = 42) -> np.ndarray:
    kmeans = KMeans(n_clusters=k, n_init=10, random_state=random_state)
    labels = kmeans.fit_predict(X_tfidf)
    return labels

def mw_x_clogp_feature(df: pd.DataFrame, cm: ColumnMap) -> pd.Series:
    mol_cand = [c for c in ["MolWt", "MolWt_x", "MolWt_y"] if c in cm.descriptors.values()]
    if mol_cand:
        mol = mol_cand[0]
    else:
        mol = cm.descriptors.get("HeavyAtomCount", None)
        if mol is None:
            raise ValueError("No MolWt/HeavyAtomCount available for MW×clogP feature.")
    clogp_col = cm.descriptors.get("clogp", None)
    if clogp_col is None:
        clogp_col = cm.descriptors.get("clogp", None) or ("LogP" if "LogP" in df.columns else None)
    if clogp_col is None:
        raise ValueError("No clogP/LogP column available.")
    return df[mol].astype(float) * df[clogp_col].astype(float)

def ecfp_fcfp_intersection_count(df: pd.DataFrame, ecfp_cols: List[str], fcfp_cols: List[str]) -> pd.Series:
    def parse_idx(name: str) -> Optional[int]:
        m = re.search(r"_(\d+)$", name)
        return int(m.group(1)) if m else None

    ecfp_map: Dict[int, str] = {}
    fcfp_map: Dict[int, str] = {}
    for c in ecfp_cols:
        idx = parse_idx(c)
        if idx is not None:
            ecfp_map[idx] = c
    for c in fcfp_cols:
        idx = parse_idx(c)
        if idx is not None:
            fcfp_map[idx] = c

    shared_idx = sorted(set(ecfp_map.keys()) & set(fcfp_map.keys()))

    if shared_idx:
        E = df[[ecfp_map[i] for i in shared_idx]].astype(bool).values
        F = df[[fcfp_map[i] for i in shared_idx]].astype(bool).values
        inter = np.logical_and(E, F).sum(axis=1)
    else:
        # Fallback: positional alignment up to min length
        n = min(len(ecfp_cols), len(fcfp_cols))
        if n == 0:
            inter = np.zeros(len(df), dtype=int)
        else:
            E = df[ecfp_cols[:n]].astype(bool).values
            F = df[fcfp_cols[:n]].astype(bool).values
            inter = np.logical_and(E, F).sum(axis=1)

    return pd.Series(inter, index=df.index, name="ecfp_fcfp_intersection")

def build_feature_union(
    df: pd.DataFrame,
    cm: ColumnMap,
    n_pca: int = 64,
    n_kpca: int = 128,
    topN: int = 8,
    smiles_tfidf_max: int = 2048,
    smiles_ngram: Tuple[int, int] = (3,3)
) -> Tuple[np.ndarray, Dict]:
    # FP PCA
    Z_ecfp_pca = pca_transform(df, cm.ecfp, n_components=n_pca)
    Z_fcfp_pca = pca_transform(df, cm.fcfp, n_components=n_pca)
    # Attention-ElixirFP on PTFP (or ECFP/FCFP as needed)
    Z_ptfp_att = attention_elixirfp_transform(df, cm.ptfp, cm.label, n_components=n_kpca, kernel="rbf", max_features_for_rf=1024)

    # union_cnt_topbits (use FCFP by default, can be changed)
    union_cnt, top_bits = build_union_cnt_topbits(df, cm.fcfp, cm.label, N=topN)
    union_cnt = union_cnt.values.reshape(-1, 1)

    # domain features
    mwxclogp = mw_x_clogp_feature(df, cm).values.reshape(-1, 1)
    ecfp_fcfp_inter = ecfp_fcfp_intersection_count(df, cm.ecfp, cm.fcfp).values.reshape(-1, 1)

    X_smiles, vec = smiles_ngrams_tfidf(df[cm.smiles], ngram_range=smiles_ngram, max_features=smiles_tfidf_max)
    smiles_clusters = cluster_smiles_features(X_smiles, k=5).reshape(-1, 1)

    from sklearn.decomposition import TruncatedSVD
    svd = TruncatedSVD(n_components=128, random_state=42)
    X_smiles_128 = svd.fit_transform(X_smiles)

    X_union = np.hstack([
        Z_ecfp_pca, Z_fcfp_pca, Z_ptfp_att,
        union_cnt, mwxclogp, ecfp_fcfp_inter,
        X_smiles_128, smiles_clusters
    ])

    meta = {
        "top_bits": top_bits,
        "smiles_vectorizer": vec,
        "smiles_svd": svd,
        "shapes": {
            "Z_ecfp_pca": Z_ecfp_pca.shape,
            "Z_fcfp_pca": Z_fcfp_pca.shape,
            "Z_ptfp_att": Z_ptfp_att.shape,
            "union_cnt": union_cnt.shape,
            "mwxclogp": mwxclogp.shape,
            "ecfp_fcfp_inter": ecfp_fcfp_inter.shape,
            "X_smiles_128": X_smiles_128.shape,
            "smiles_clusters": smiles_clusters.shape
        }
    }
    return X_union, meta

def train_eval_models(X: np.ndarray, y: np.ndarray, cv_splits: int = 5) -> Dict:
    skf = StratifiedKFold(n_splits=cv_splits, shuffle=True, random_state=42)

    rf = RandomForestClassifier(
        n_estimators=400, max_depth=None, n_jobs=-1, random_state=42,
        class_weight="balanced_subsample"
    )

    recall_scores = cross_val_score(rf, X, y, cv=skf, scoring="recall", n_jobs=-1)
    return {
        "RF_RECALL_mean": float(recall_scores.mean()),
        "RF_RECALL_std": float(recall_scores.std()),
        "RF_RECALL_per_fold": [float(s) for s in recall_scores]
    }


def run_pipeline(csv_path: str) -> Dict:
    df = pd.read_csv(csv_path)
    cm = detect_columns(df)

    summary = basic_stats(df, cm)
    sparsity = {
        "ECFP": fingerprint_sparsity(df, cm.ecfp),
        "FCFP": fingerprint_sparsity(df, cm.fcfp),
        "PTFP": fingerprint_sparsity(df, cm.ptfp)
    }

    impact_fcfp = bit_impact_scores(df, cm.fcfp, cm.label)
    tanimoto_res = tanimoto_similarity_group_avg(df, cm.ecfp, cm.label)

    X_union, meta = build_feature_union(df, cm)
    y = df[cm.label].astype(int).values

    metrics = train_eval_models(X_union, y)

    return {
        "summary": summary,
        "sparsity": sparsity,
        "tanimoto_group_avg": tanimoto_res,
        "feature_union_shapes": meta["shapes"],
        "top_bits": meta["top_bits"],
        "cv_metrics": metrics
    }

if __name__ == "__main__":
    CSV = "C:/workspace/data_mini_project/train_df_descriptors.csv"  
    assert os.path.exists(CSV), f"CSV not found: {CSV}"
    report = run_pipeline(CSV)
    import json
    print(json.dumps(report, indent=2, ensure_ascii=False))
