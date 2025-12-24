from __future__ import annotations

import os
import re
from typing import List, Optional, Tuple


def _ensure_dir(base: str) -> str:
    os.makedirs(base, exist_ok=True)
    return base


def _normalize_number(num_str: str) -> Optional[float]:
    try:
        s = num_str.replace(",", "").strip()
        return float(s)
    except Exception:
        return None


def parse_year_series(text: str) -> Tuple[List[int], List[float], str]:
    year_pat = re.compile(r"(20[0-3][0-9])")
    num_unit_pat = re.compile(r"([\d,.]+)\s*(조원|억원|조|억|billion|million)?", re.IGNORECASE)
    pairs: List[Tuple[int, float]] = []
    unit_found: str = ""
    for ln in (text or "").splitlines():
        y_m = year_pat.search(ln)
        if not y_m:
            continue
        y = int(y_m.group(1))
        n_m = num_unit_pat.search(ln)
        if not n_m:
            continue
        num = _normalize_number(n_m.group(1))
        if num is None:
            continue
        unit = n_m.group(2) or unit_found or ""
        if unit and not unit_found:
            unit_found = unit
        pairs.append((y, num))
    pairs = sorted(pairs, key=lambda x: x[0])[-5:]
    years = [p[0] for p in pairs]
    sizes = [p[1] for p in pairs]
    return years, sizes, (unit_found or "")


def save_market_charts(
    out_dir: str,
    company: str,
    domain: str,
    years: List[int],
    sizes: List[float],
    unit: str,
    source_urls: List[str],
) -> List[str]:
    try:
        import matplotlib.pyplot as plt  # type: ignore
        try:
            import koreanize_matplotlib  # type: ignore
        except Exception:
            pass
    except Exception:
        return []

    _ensure_dir(out_dir)
    files: List[str] = []
    try:
        fig, ax = plt.subplots(figsize=(8, 4))
        ax.bar([str(y) for y in years], sizes, color="#4C78A8")
        ax.set_title(f"{domain} Market Size (last {len(years)}y)")
        ax.set_ylabel(unit or "Scale")
        ax.set_xlabel("Year")
        src = ", ".join([u for u in source_urls if u][:3])
        if src:
            fig.text(0.01, 0.01, f"Src: {src}", fontsize=8)
        fname = f"market_size_{domain}_{company}.png".replace(" ", "_")
        path = os.path.join(out_dir, fname)
        fig.tight_layout()
        fig.savefig(path, dpi=150)
        plt.close(fig)
        files.append(path)
    except Exception:
        pass
    return files

