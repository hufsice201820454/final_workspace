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


def parse_share_pct(text: str) -> Optional[float]:
    """텍스트에서 'xx%' 또는 'share: 0.x' 형태를 찾아 %로 반환.
    실패 시 None.
    """
    m = re.search(r"(\d{1,2}(?:\.\d+)?)\s*%", text or "")
    if m:
        try:
            v = float(m.group(1))
            return max(0.0, min(100.0, v))
        except Exception:
            return None
    m = re.search(r"share\s*[:=]\s*0\.(\d+)", text or "", re.IGNORECASE)
    if m:
        try:
            v = float("0." + m.group(1)) * 100.0
            return max(0.0, min(100.0, v))
        except Exception:
            return None
    return None


def save_market_charts(
    out_dir: str,
    company: str,
    domain: str,
    years: List[int],
    sizes: List[float],
    unit: str,
    share_pct: Optional[float],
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
        # 막대 + 꺾은선(트렌드) 복합 차트, 값 라벨 표시
        fig, ax = plt.subplots(figsize=(9, 4.8))
        xs = [str(y) for y in years]
        bars = ax.bar(xs, sizes, color="#4C78A8", alpha=0.85, label="Market Size")
        ax.plot(xs, sizes, color="#F58518", marker="o", linewidth=2.0, label="Trend")
        ax.set_title(f"{domain} 시장규모 (최근 {len(years)}년)")
        ax.set_ylabel(unit or "규모")
        ax.set_xlabel("연도")
        # 값 라벨(막대 상단 및 라인 포인트)
        for rect, v in zip(bars, sizes):
            ax.annotate(f"{v}", xy=(rect.get_x()+rect.get_width()/2, rect.get_height()),
                        xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=8)
        for x, v in zip(xs, sizes):
            ax.annotate(f"{v}", xy=(x, v), xytext=(0, -12), textcoords="offset points",
                        ha="center", va="top", color="#F58518", fontsize=8)
        ax.legend(loc="best", fontsize=8)
        src = ", ".join([u for u in source_urls if u][:3])
        if src:
            fig.text(0.01, 0.01, f"출처: {src}", fontsize=8)
        fname = f"market_size_{domain}_{company}.png".replace(" ", "_")
        path = os.path.join(out_dir, fname)
        fig.tight_layout()
        fig.savefig(path, dpi=150)
        plt.close(fig)
        files.append(path)
    except Exception:
        pass

    if share_pct is not None:
        try:
            fig, ax = plt.subplots(figsize=(4, 4))
            sp = max(0.0, min(100.0, share_pct))
            ax.pie([sp, 100.0 - sp], labels=[company, "Others"], startangle=90, autopct="%1.1f%%")
            ax.set_title(f"{company} 시장점유율")
            src = ", ".join([u for u in source_urls if u][:3])
            if src:
                fig.text(0.01, 0.01, f"출처: {src}", fontsize=8)
            fname = f"market_share_{domain}_{company}.png".replace(" ", "_")
            path = os.path.join(out_dir, fname)
            fig.tight_layout()
            fig.savefig(path, dpi=150)
            plt.close(fig)
            files.append(path)
        except Exception:
            pass
    return files
