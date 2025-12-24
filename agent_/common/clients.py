"""API clients for external services like Tavily and OpenAI."""

import requests
import json
from openai import OpenAI
from typing import Any, Dict, List
from .settings import OPENAI_API_KEY, OPENAI_MODEL, TAVILY_API_KEY

class Tavily:
    """A client for the Tavily Search API."""
    def __init__(self, api_key: str = TAVILY_API_KEY, base: str = "https://api.tavily.com", timeout: int = 20):
        if not api_key:
            raise ValueError("TAVILY_API_KEY is required")
        self.key = api_key
        self.base = base
        self.timeout = timeout

    def search(self, query: str, k: int = 8) -> List[Dict[str, str]]:
        """Performs a search using the Tavily API."""
        url = f"{self.base}/search"
        payload = {
            "api_key": self.key,
            "query": query,
            "max_results": max(1, min(k, 10)),
            "include_answer": False,
            "search_depth": "advanced",
        }
        response = requests.post(url, json=payload, timeout=self.timeout)
        response.raise_for_status()
        out: List[Dict[str, str]] = []
        for res in response.json().get("results", [])[:k]:
            out.append(
                {
                    "title": res.get("title", ""),
                    "url": res.get("url", ""),
                    "snippet": res.get("content", "") or "",
                }
            )
        return out

    def extract(self, urls: List[str]) -> Dict[str, str]:
        """Extracts content from a list of URLs using the Tavily API."""
        if not urls:
            return {}
        url = f"{self.base}/extract"
        payload = {"api_key": self.key, "urls": urls}
        response = requests.post(url, json=payload, timeout=self.timeout)
        if not response.ok:
            return {}
        data = response.json().get("results", [])
        return {item.get("url", ""): item.get("content", "") or "" for item in data}


class OAI:
    """A client for the OpenAI Chat Completions API."""
    def __init__(self, model: str = OPENAI_MODEL):
        if not OPENAI_API_KEY:
            raise ValueError("OPENAI_API_KEY is required")
        self.client = OpenAI()
        self.model = model

    def json_chat(self, system: str, user: str, temperature: float = 0.0) -> Dict[str, Any]:
        """Gets a JSON response from the OpenAI Chat Completions API."""
        response = self.client.chat.completions.create(
            model=self.model,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            temperature=temperature,
        )
        return json.loads(response.choices[0].message.content)
