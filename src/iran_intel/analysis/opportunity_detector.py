"""Creative opportunity detection engine.

Goes beyond simple signal forwarding — connects dots between signals,
identifies non-obvious investment opportunities, and generates strategic insights.
"""

from __future__ import annotations

import json
import logging

from openai import AsyncOpenAI

logger = logging.getLogger(__name__)

OPPORTUNITY_SYSTEM_PROMPT = """You are a creative investment strategist specializing in Iran.

Your job is NOT to just summarize signals. You must CONNECT THE DOTS and find
non-obvious investment opportunities that others might miss.

Examples of the kind of thinking expected:
- Water scarcity news → solar-powered irrigation or desalination tech could be profitable
- Export growth data → find specific export-oriented sectors or assets to invest in
- Cold storage shortage + agriculture boom → cold storage infrastructure investment
- Construction slowdown → land accumulation while prices dip
- Sanctions easing rumors → identify first-mover advantage sectors
- High inflation + rial depreciation → hard asset rotation strategies
- Energy subsidy cuts → renewable energy sector beneficiaries
- Population demographics → housing demand in specific cities

Think like a creative, contrarian investor. Look for SECOND-ORDER effects.

Return your analysis as valid JSON:
{
    "opportunities": [
        {
            "title": "Short opportunity title",
            "thesis": "2-3 sentences explaining the investment thesis",
            "trigger_signals": ["List of signals that led to this idea"],
            "sectors": ["relevant", "sectors"],
            "time_horizon": "short_term" | "medium_term" | "long_term",
            "confidence": 0.0-1.0,
            "risks": "Key risks to this thesis",
            "action_steps": "Concrete next steps for the investor"
        }
    ]
}

Return 0-3 opportunities maximum. Quality over quantity. Only propose ideas
you have genuine conviction about based on the signals provided.
"""


class OpportunityDetector:
    """Detects creative, non-obvious investment opportunities by connecting signals."""

    def __init__(self, api_key: str, model: str = "gpt-4o") -> None:
        self.client = AsyncOpenAI(api_key=api_key)
        self.model = model

    async def detect_opportunities(
        self, recent_signals_summary: str
    ) -> list[dict]:
        """Analyze recent signals for creative investment opportunities.

        Args:
            recent_signals_summary: A text summary of recent analyzed signals.

        Returns:
            List of opportunity dicts.
        """
        if not recent_signals_summary.strip():
            return []

        prompt = (
            "Here are the most recent investment-relevant signals from Iran:\n\n"
            f"{recent_signals_summary}\n\n"
            "Based on these signals, identify creative, non-obvious investment "
            "opportunities. Think about second-order effects, supply chain gaps, "
            "policy implications, and contrarian plays."
        )

        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": OPPORTUNITY_SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.5,
                response_format={"type": "json_object"},
                max_tokens=3000,
            )

            raw = response.choices[0].message.content or "{}"
            parsed = json.loads(raw)
            opportunities = parsed.get("opportunities", [])

            logger.info(f"Opportunity detector found {len(opportunities)} ideas.")
            return opportunities

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse opportunity response: {e}")
            return []
        except Exception as e:
            logger.error(f"Opportunity detection failed: {e}")
            return []
