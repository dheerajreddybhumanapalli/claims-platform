"""Optional LLM polish layer. Falls back to the extractive summarizer when unconfigured."""

import json
import urllib.request

from .base import SummaryResult
from .extractive import ExtractiveSummarizer


class OpenAIRefiner:
    model = "gpt-4o-mini"

    def __init__(self, api_key: str, base_url: str = "https://api.openai.com/v1"):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self._fallback = ExtractiveSummarizer()

    def summarize(self, claim) -> SummaryResult:
        base = self._fallback.summarize(claim)
        if not self.api_key:
            return base

        prompt = (
            "Rewrite this claims summary for a human reviewer. Be concise and factual.\n\n"
            f"{base.summary_text}\n\n{base.reviewer_report}"
        )
        body = json.dumps(
            {
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.2,
            }
        ).encode()
        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=body,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read())
            text = data["choices"][0]["message"]["content"].strip()
            return SummaryResult(
                summary_text=text, reviewer_report=base.reviewer_report, model=self.model
            )
        except Exception:  # noqa: BLE001 - never fail a claim on summary polish
            return base
