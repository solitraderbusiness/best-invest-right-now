"""AI-powered signal analysis engine.

Takes raw collected signals, sends them to GPT-4 for analysis, and returns
structured assessments of credibility, impact, and actionability.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass

from openai import AsyncOpenAI

from iran_intel.config import AlertSensitivity
from iran_intel.storage.models import AlertType, ImpactLevel, SignalType

logger = logging.getLogger(__name__)

ANALYSIS_SYSTEM_PROMPT = """You are an expert Iran-focused investment intelligence analyst.
You have deep knowledge of:
- Iranian economy (inflation, rial, sanctions, stock market, real estate)
- Global macro factors affecting Iran (oil, geopolitics, trade)
- Iranian business sectors (agriculture, mining, energy, construction, tech)
- Persian-language financial terminology

Your job: analyze incoming signals from news, social media, and other sources.
For each signal, you must determine if it is relevant to investment decisions in Iran.

RESPOND ONLY IN VALID JSON with this exact schema:
{
    "is_relevant": true/false,
    "alert_type": "opportunity" | "risk" | "trend",
    "impact_level": "high" | "medium" | "low",
    "signal_type": "short_term_trade" | "medium_term_investment" | "long_term_strategic",
    "credibility_score": 0.0-1.0,
    "summary": "1-2 sentence summary",
    "why_it_matters": "Why this matters for Iranian investment",
    "possible_actions": "Concrete actions an investor could consider",
    "sectors": ["list", "of", "relevant", "sectors"],
    "reasoning": "Brief internal reasoning for your assessment"
}

If the signal is NOT relevant to Iran investment, set is_relevant=false and leave other fields minimal.

Be rigorous:
- Only mark something as "high" impact if it could materially move markets or create clear opportunities.
- Be skeptical of unverified rumors — lower credibility score.
- Prefer concrete, specific signals over vague commentary.
"""

BATCH_ANALYSIS_PROMPT = """Analyze the following batch of signals collected from various sources.
For each signal, provide your assessment.

IMPORTANT:
- Filter aggressively. Most signals are noise. Only flag truly meaningful ones.
- Sensitivity level: {sensitivity}
  - "high" sensitivity = flag more signals, including weaker ones
  - "medium" sensitivity = only notable signals
  - "low" sensitivity = only flag very high-impact, high-confidence signals

Respond with a JSON array. One object per signal, in the same order as the input.

SIGNALS:
{signals}
"""


@dataclass
class AnalysisResult:
    """Structured output from the AI analysis of a single signal."""

    is_relevant: bool
    alert_type: AlertType
    impact_level: ImpactLevel
    signal_type: SignalType
    credibility_score: float
    summary: str
    why_it_matters: str
    possible_actions: str
    sectors: list[str]


class SignalAnalyzer:
    """Sends raw signals to GPT-4 for investment relevance analysis."""

    def __init__(self, api_key: str, model: str = "gpt-4o") -> None:
        self.client = AsyncOpenAI(api_key=api_key)
        self.model = model

    async def analyze_batch(
        self,
        signals: list[dict],
        sensitivity: AlertSensitivity = AlertSensitivity.MEDIUM,
    ) -> list[AnalysisResult | None]:
        """Analyze a batch of raw signals.

        Args:
            signals: List of dicts with keys: content, source_name, source_type, author
            sensitivity: Alert sensitivity level

        Returns:
            List of AnalysisResult (or None for irrelevant signals), same order as input.
        """
        if not signals:
            return []

        # Format signals for the prompt
        formatted = []
        for i, sig in enumerate(signals):
            formatted.append(
                f"[Signal {i+1}]\n"
                f"Source: {sig.get('source_name', 'unknown')} ({sig.get('source_type', 'unknown')})\n"
                f"Author: {sig.get('author', 'N/A')}\n"
                f"Content: {sig.get('content', '')[:1000]}\n"
            )

        prompt = BATCH_ANALYSIS_PROMPT.format(
            sensitivity=sensitivity.value,
            signals="\n---\n".join(formatted),
        )

        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": ANALYSIS_SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.2,
                response_format={"type": "json_object"},
                max_tokens=4096,
            )

            raw_text = response.choices[0].message.content or "[]"
            parsed = json.loads(raw_text)

            # Handle both {"results": [...]} and direct [...]
            if isinstance(parsed, dict):
                parsed = parsed.get("results", parsed.get("signals", []))
            if not isinstance(parsed, list):
                parsed = [parsed]

            results: list[AnalysisResult | None] = []
            for item in parsed:
                if not item.get("is_relevant", False):
                    results.append(None)
                    continue

                results.append(
                    AnalysisResult(
                        is_relevant=True,
                        alert_type=AlertType(item.get("alert_type", "trend")),
                        impact_level=ImpactLevel(item.get("impact_level", "low")),
                        signal_type=SignalType(item.get("signal_type", "medium_term_investment")),
                        credibility_score=float(item.get("credibility_score", 0.5)),
                        summary=item.get("summary", ""),
                        why_it_matters=item.get("why_it_matters", ""),
                        possible_actions=item.get("possible_actions", ""),
                        sectors=item.get("sectors", []),
                    )
                )

            return results

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse AI response as JSON: {e}")
            return [None] * len(signals)
        except Exception as e:
            logger.error(f"AI analysis failed: {e}")
            return [None] * len(signals)

    async def answer_question(self, question: str, context: str = "") -> str:
        """Answer a freeform question from the admin about Iranian markets.

        Args:
            question: The user's question
            context: Optional recent signal context to ground the answer

        Returns:
            Natural language answer string.
        """
        messages = [
            {
                "role": "system",
                "content": (
                    "You are an expert Iran investment analyst. Answer the user's question "
                    "based on your knowledge and the recent signals provided as context. "
                    "Be specific, data-driven, and actionable. If you are uncertain, say so."
                ),
            },
        ]
        if context:
            messages.append({"role": "user", "content": f"Recent intelligence:\n{context}"})
        messages.append({"role": "user", "content": question})

        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=0.3,
                max_tokens=2000,
            )
            return response.choices[0].message.content or "Unable to generate answer."
        except Exception as e:
            logger.error(f"Question answering failed: {e}")
            return f"Error answering question: {e}"
