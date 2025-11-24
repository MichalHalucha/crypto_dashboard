"""
Sentiment rynkowy (Fear & Greed Index + placeholder Altcoin Season Index).

Pobiera:
- indeks Fear & Greed z API Alternative.me,
- (na razie) placeholder Altcoin Season Index.

Zwraca JSON w formacie:
{
  "generated_at": "...",
  "generated_at_human": "...",
  "data": {
    "fear_greed_index": {...},
    "altcoin_season_index": {...}
  }
}

Domyślny zapis:
- app/results/sentyment_rynkowy.json
"""

import json
import logging
import os
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, Any

import requests
from pytz import timezone  # type: ignore

logger = logging.getLogger(__name__)


@dataclass
class MarketSentimentService:
    """
    Serwis do pobierania i zapisu danych o sentymencie rynkowym.
    """

    output_dir: str = "app/results"
    output_filename: str = "sentyment_rynkowy.json"

    @property
    def output_path(self) -> str:
        return os.path.join(self.output_dir, self.output_filename)

    def fetch_fear_and_greed(self) -> Dict[str, Any]:
        """
        Pobiera indeks Fear & Greed z API Alternative.me.
        """
        try:
            response = requests.get("https://api.alternative.me/fng/", timeout=10)
            response.raise_for_status()
            data = response.json()
            fng = data["data"][0]
            return {
                "value": int(fng["value"]),
                "classification": fng["value_classification"],
            }
        except Exception as e:
            logger.warning("Fear & Greed API error: %s", e)
            return {
                "error": f"Fear & Greed API error: {str(e)}"
            }

    def fetch_altcoin_season_index(self) -> Dict[str, Any]:
        """
        Placeholder Altcoin Season Index.

        W przyszłości można tu podpiąć realne API.
        """
        return {
            "error": "Altcoin Season Index is currently not available via public API"
        }

    def build_sentiment_snapshot(self) -> Dict[str, Any]:
        """
        Buduje kompletną strukturę JSON z danymi sentymentu.
        """
        results: Dict[str, Any] = {}

        results["fear_greed_index"] = self.fetch_fear_and_greed()
        results["altcoin_season_index"] = self.fetch_altcoin_season_index()

        warsaw_time = datetime.now(timezone("Europe/Warsaw"))
        return {
            "generated_at": warsaw_time.isoformat(),
            "generated_at_human": warsaw_time.strftime("%Y-%m-%d %H:%M:%S"),
            "data": results,
        }

    def save_to_file(self, payload: Dict[str, Any]) -> None:
        """
        Zapisuje snapshot sentymentu do pliku JSON.
        """
        os.makedirs(self.output_dir, exist_ok=True)
        with open(self.output_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)
        logger.info("Wynik sentymentu zapisany do: %s", self.output_path)

    def run(self) -> Dict[str, Any]:
        """
        Pełny przebieg:
        - pobierz dane,
        - zapisz do pliku,
        - zwróć strukturę JSON (np. do testów).
        """
        snapshot = self.build_sentiment_snapshot()
        self.save_to_file(snapshot)
        return snapshot


# Zachowanie kompatybilności z Twoją starą funkcją
def fetch_sentiment_data() -> None:
    """
    Stara funkcja entrypoint – zostawiona dla kompatybilności.

    Teraz używa pod spodem MarketSentimentService.run().
    """
    service = MarketSentimentService()
    service.run()


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    fetch_sentiment_data()
