"""Configuration and constants for the pipeline."""

import os
from typing import Dict, List
from dotenv import load_dotenv

load_dotenv()

TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

ALLOW_SITES = [
    "thevc.kr",
    "k-startup.go.kr",
    "crunchbase.com",
    "rocketpunch.com",
    "jobplanet.co",
    "linkedin.com",
]

BLOCK_SITES = [
    "facebook.com",
    "eventbrite.com",
    "meetup.com",
    "medium.com",
    "substack.com",
    "youtube.com",
    "tistory.com",
    "colosseum.global"
    "blog.",
    "/blog/",
]

SEGMENT_HINTS: Dict[str, List[str]] = {
    "last-mile": ["last-mile", "delivery", "route", "dispatch", "라스트마일", "배달"],
    "warehouse": ["warehouse", "fulfillment", "amr", "agv", "picking", "창고"],
    "forecasting": ["demand forecasting", "inventory forecasting", "forecast", "time series", "수요예측", "재고예측"],
}

AI_HINTS = [
    "ai",
    "artificial intelligence",
    "machine learning",
    "ml",
    "deep learning",
    "forecast",
    "optimization",
    "llm",
    "computer vision",
    "cv",
    "reinforcement learning",
    "autonomous",
    "robot",
    "predictive",
    "경로 최적화",
    "수요예측",
    "창고 자동화",
]

NON_STARTUP_DOMAINS = [
    "samsung",
    "hyundai",
    "kia",
    "lg",
    "naver",
    "kakao",
    "coupang",
    "cjlogistics",
    "cj.net",
    "lotte",
    "hanjin",
    "hmm.co",
    "ups.com",
    "fedex.com",
    "dhl",
    "maersk",
    "cosco",
    "singpost",
    "yamato",
]

INVESTOR_HINTS = [
    "venture",
    "ventures",
    "vc",
    "capital",
    "fund",
    "investment",
    "invest",
    "partners",
    "accelerator",
    "angel",
    "seed fund",
    "벤처",
    "투자",
]
