
from __future__ import annotations
import numpy as np
import pandas as pd
from dataclasses import dataclass
from typing import List, Dict, Optional, Tuple

from sklearn.decomposition import PCA, KernelPCA, TruncatedSVD
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.cluster import KMeans

@dataclass
class ColumnMap:
    smiles: Optional[str]
    label: Optional[str]
    ecfp: List[str]
    fcfp: List[str]
    ptfp: List[str]
    descriptors: Dict[str, str]

def detect_columns(df: pd.DataFrame) -> ColumnMap:
    cols = df.columns.tolist()
    low = [c.lower() for c in cols]
    cmap = dict(zip(low, cols))

    smiles = next((cmap[k] for k in ["smiles","smile","smile_string"] if k in cmap), None)
    label  = next((cmap[k] for k in ["label","target","y"] if k in cmap), None)

    ecfp = [c for c in cols if c.lower().startswith("ecfp_")]
    fcfp = [c for c in cols if c.lower().startswith("fcfp_")]
    ptfp = [c for c in cols if c.lower().startswith("ptfp_")]

    descriptor_aliases = {
        "MolWt": ["MolWt","MolWt_x","MolWt_y","mw","molecularweight","mol_weight","mol_wt"],
        "clogp": ["clogp","logp","LogP","slogp"],
        "sa_score": ["sa_score","sascore","sa"],
        "qed": ["qed"],
        "TPSA": ["TPSA","tpsa"],
        "HBD": ["NumHBD","numhbd","HBD"],
        "HBA": ["NumHBA","numhba","HBA"],
        "RotatableBonds": ["NumRotatableBonds","rotatablebonds","RotBonds"],
        "FractionCSP3": ["FractionCSP3","fractioncsp3"],
        "HeavyAtomCount": ["HeavyAtomCount","heavyatomcount"],
        "is_valid_mol": ["is_valid_mol"]
    }
    descriptors: Dict[str,str] = {}
    for k, cand in descriptor_aliases.items():
        for cc in cand:
            if cc in cols:
                descriptors[k] = cc
                break

    return ColumnMap(smiles=smiles, label=label, ecfp=ecfp, fcfp=fcfp, ptfp=ptfp, descriptors=descriptors)

def basic_summary(df: pd.DataFrame, cm: ColumnMap) -> Dict:
    return {
        "shape": df.shape,
        "has_smiles": cm.smiles is not None,
        "has_label": cm.label is not None,
        "num_ecfp": len(cm.ecfp),
        "num_fcfp": len(cm.fcfp),
        "num_ptfp": len(cm.ptfp),
        "descriptors": list(cm.descriptors.keys())
    }

def bit_impact_scores(df: pd.DataFrame, fp_cols: List[str], label_col: str) -> pd.DataFrame:
    X = df[fp_cols].astype(np.float32).values
    y = df[label_col].values
    tox = (y == 0); non = (y == 1)
    act_t = X[tox].mean(axis=0) if tox.any() else np.zeros(X.shape[1])
    act_n = X[non].mean(axis=0) if non.any() else np.zeros(X.shape[1])
    impact = np.abs(act_t - act_n)
    return (pd.DataFrame({"bit": fp_cols, "impact": impact})
              .sort_values("impact", ascending=False).reset_index(drop=True))

def build_union_cnt_topbits(df: pd.DataFrame, fp_cols: List[str], label_col: str, N: int=8) -> Tuple[pd.Series, List[str]]:
    if not fp_cols or label_col not in df.columns:  # graceful skip
        return pd.Series([0]*len(df), index=df.index, name="union_cnt_topbits"), []
    top = bit_impact_scores(df, fp_cols, label_col).head(N)
    top_bits = top["bit"].tolist()
    return df[top_bits].sum(axis=1).astype(int).rename("union_cnt_topbits"), top_bits

def pca_block(df: pd.DataFrame, cols: List[str], n_components: int=64) -> np.ndarray:
    if not cols:
        return np.zeros((len(df), 0), dtype=np.float32)
    X = df[cols].astype(np.float32).values
    pca = PCA(n_components=min(n_components, X.shape[1]), random_state=42)
    return pca.fit_transform(X)

def attention_kpca_block(df: pd.DataFrame, cols: List[str], label_col: Optional[str], n_components: int=128) -> np.ndarray:
    if not cols:
        return np.zeros((len(df), 0), dtype=np.float32)
    X = df[cols].astype(np.float32).values
    if label_col is not None and label_col in df.columns:
        y = df[label_col].astype(int).values
        rf = RandomForestClassifier(n_estimators=200, n_jobs=-1, random_state=42, class_weight="balanced_subsample")
        rf.fit(X, y)
        w = rf.feature_importances_.astype(np.float32)
        w = (w / (w.max() + 1e-12)) * 0.9 + 0.1
        X = X * w
    kpca = KernelPCA(n_components=min(n_components, X.shape[1]), kernel="rbf", random_state=42)
    return kpca.fit_transform(X)

def smiles_tfidf_block(smiles: Optional[pd.Series], n_components: int=128) -> Tuple[np.ndarray, Dict]:
    if smiles is None:
        return np.zeros((0,0)), {}
    s = smiles.fillna("").astype(str)
    vec = TfidfVectorizer(analyzer="char", ngram_range=(3,3), max_features=2048, lowercase=False)
    X = vec.fit_transform(s)
    svd = TruncatedSVD(n_components=min(n_components, X.shape[1]-1) if X.shape[1]>1 else 1, random_state=42)
    Xs = svd.fit_transform(X)
    km = KMeans(n_clusters=5, n_init=10, random_state=42)
    clusters = km.fit_predict(X)
    clusters = clusters.reshape(-1,1)
    return np.hstack([Xs, clusters]), {"vectorizer": vec, "svd": svd, "kmeans": km}

def mw_x_clogp_feature(df: pd.DataFrame, cm: ColumnMap) -> Optional[np.ndarray]:
    clogp = cm.descriptors.get("clogp") or ("LogP" if "LogP" in df.columns else None)
    if clogp is None: return None
    mol = None
    for key in ["MolWt","MolWt_x","MolWt_y"]:
        if key in cm.descriptors.values():
            mol = key; break
    if mol is None:
        mol = cm.descriptors.get("HeavyAtomCount", None)
    if mol is None: return None
    return (df[mol].astype(float) * df[clogp].astype(float)).values.reshape(-1,1)

def ecfp_fcfp_intersection(df: pd.DataFrame, ecfp_cols: List[str], fcfp_cols: List[str]) -> Optional[np.ndarray]:
    if not ecfp_cols or not fcfp_cols:
        return None
    E = df[ecfp_cols].astype(bool).values
    F = df[fcfp_cols].astype(bool).values
    inter = np.logical_and(E, F).sum(axis=1).reshape(-1,1)
    return inter.astype(np.float32)

def build_features(df: pd.DataFrame, prefer_fp_for_union: str="fcfp") -> Tuple[np.ndarray, Dict]:
    cm = detect_columns(df)
    meta: Dict = {"column_map": cm.__dict__}

    Z_ecfp = pca_block(df, cm.ecfp, n_components=64)    # PCA if present
    Z_fcfp = pca_block(df, cm.fcfp, n_components=64)    # PCA if present
    Z_ptfp = attention_kpca_block(df, cm.ptfp, cm.label, n_components=128)  # Kernel PCA w/ attention if present
    meta["shapes_fp"] = {"ecfp_pca": Z_ecfp.shape, "fcfp_pca": Z_fcfp.shape, "ptfp_kpca": Z_ptfp.shape}

    # union_cnt_topbits (impact from chosen fp if present)
    fp_for_union = {"ecfp": cm.ecfp, "fcfp": cm.fcfp, "ptfp": cm.ptfp}.get(prefer_fp_for_union, cm.fcfp)
    union_cnt, top_bits = build_union_cnt_topbits(df, fp_for_union, cm.label if cm.label in df.columns else None, N=8)
    meta["top_bits"] = top_bits
    U = union_cnt.values.reshape(-1,1) if len(union_cnt)>0 else np.zeros((len(df),1), dtype=np.float32)

    # domain features
    MWxLogP = mw_x_clogp_feature(df, cm)
    INTER   = ecfp_fcfp_intersection(df, cm.ecfp, cm.fcfp)
    meta["shapes_domain"] = {"MWxLogP": None if MWxLogP is None else MWxLogP.shape,
                             "ECFP_FCFP_inter": None if INTER is None else INTER.shape}

    # smiles
    Xsmi, smi_meta = smiles_tfidf_block(df[cm.smiles] if cm.smiles in df.columns else None, n_components=128)
    meta["shapes_smiles"] = {"tfidf_svd_clusters": Xsmi.shape}

    blocks = [Z_ecfp, Z_fcfp, Z_ptfp, U]
    if MWxLogP is not None: blocks.append(MWxLogP)
    if INTER is not None:   blocks.append(INTER)
    if Xsmi.size > 0:       blocks.append(Xsmi)

    X = np.hstack([b for b in blocks if b is not None and b.size>0]) if blocks else np.zeros((len(df),0))
    y = df[cm.label].astype(int).values if (cm.label and cm.label in df.columns) else None

    meta["feature_union_shape"] = X.shape
    return X, {"y": y, "meta": meta}
