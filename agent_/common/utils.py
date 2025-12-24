"""Utility functions for data processing and validation."""

import re
from urllib.parse import urlparse
from .settings import BLOCK_SITES, ALLOW_SITES, SEGMENT_HINTS, INVESTOR_HINTS

def domain(url: str) -> str:
    """Extracts the domain from a URL."""
    try:
        return urlparse(url).netloc.lower()
    except Exception:
        return ""

def is_blocked(url: str) -> bool:
    """Checks if a URL is from a blocked site."""
    host = domain(url)
    if any(block in host for block in BLOCK_SITES):
        return True
    path = urlparse(url).path.lower()
    if "/event" in path or "/events" in path:
        return True
    if "/blog/" in path:
        return True
    return False

def allow_weight(url: str) -> int:
    """Assigns a weight to a URL based on allowed sites."""
    host = domain(url)
    score = 10
    for idx, allowed in enumerate(ALLOW_SITES):
        if allowed in host:
            score = max(score, 100 - idx * 10)
    return score

def text_snippet(text: str, max_words: int = 80) -> str:
    """Creates a text snippet with a maximum number of words."""
    if not text:
        return ""
    cleaned = re.sub(r"\s+", " ", text).strip()
    return " ".join(cleaned.split()[:max_words])

def looks_like_company_page(title: str, snippet: str) -> bool:
    """Checks if a page looks like a company page based on keywords."""
    haystack = f"{title} {snippet}".lower()
    keywords = [
        "company",
        "startup",
        "about",
        "solutions",
        "products",
        "services",
        "logistics",
        "물류",
        "contact",
        "overview",
    ]
    return any(keyword in haystack for keyword in keywords)

def country_from_domain(url: str) -> str:
    """Guesses the country from the URL's top-level domain."""
    host = domain(url)
    if host.endswith(".kr"):
        return "KR"
    if host.endswith(".jp"):
        return "JP"
    if host.endswith(".cn"):
        return "CN"
    return "Global"

def segment_guess(title: str, snippet: str) -> str:
    """Guesses the startup's segment based on keywords."""
    haystack = f"{title} {snippet}".lower()
    for segment, hints in SEGMENT_HINTS.items():
        if any(hint.lower() in haystack for hint in hints):
            return "Warehouse" if segment == "warehouse" else segment.capitalize()
    return "Logistics"

def normalize_company_name(raw: str, fallback: str = "") -> str:
    """Normalizes a company name string."""
    name = (raw or "").strip().strip('"').strip("'")
    name = re.sub(r"\s+", " ", name) if name else ""
    if not name:
        name = (fallback or "").strip()
    if name.lower().startswith("the "):
        name = name[4:]
    return name

def is_investor_label(name: str) -> bool:
    """Checks if a name looks like an investor."""
    lowered = (name or "").lower()
    return any(token in lowered for token in INVESTOR_HINTS)

def is_generic_label(name: str) -> bool:
    """Checks if a name is a generic label."""
    if not name:
        return True
    lowered = name.lower()
    if "," in name or " 및 " in name or " and " in lowered:
        return True
    if "·" in name and ("스타트업" in name or "기업" in name):
        return True
    generic_keywords = ["스타트업", "기업", "startups", "companies", "생태계"]
    if any(keyword in lowered for keyword in generic_keywords):
        return True
    return False

def extract_primary_name(text: str) -> str:
    """Extracts the primary company name from a text."""
    if not text:
        return ""
    # English/number mixed names
    for token in re.findall(r"[A-Z][A-Za-z0-9&\-]+(?:\s[A-Z][A-Za-z0-9&\-]+)*", text):
        candidate = normalize_company_name(token)
        if candidate and not is_generic_label(candidate) and not is_investor_label(candidate):
            return candidate
    # Korean names followed by keywords
    for token in re.findall(r"[가-힣A-Za-z·]+(?:코퍼레이션|컴퍼니|테크놀로지|테크|모빌리티|로지스틱스|플랫폼|랩스|솔루션|주식회사|물류)", text):
        candidate = normalize_company_name(token)
        if candidate and not is_generic_label(candidate) and not is_investor_label(candidate):
            return candidate
    # Fallback to any 2+ syllable Hangul word
    hangul = re.findall(r"[가-힣]{2,}", text)
    for token in hangul:
        candidate = normalize_company_name(token)
        if candidate and not is_generic_label(candidate) and not is_investor_label(candidate):
            return candidate
    return ""
