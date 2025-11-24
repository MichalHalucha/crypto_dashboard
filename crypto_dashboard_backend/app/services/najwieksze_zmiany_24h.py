"""
Analiza największych stabilnych wzrostów w ciągu ostatnich 24 godzin na rynku spot Binance.

Zastosowanie:
- wykrywanie kryptowalut ze zdrowym i stabilnym trendem wzrostowym (bez „pomp”).

Dane wyjściowe:
- symbol pary (np. ARB/USDT),
- procentowy wzrost w 24h,
- status: "ok" jeśli dane kompletne i wzrost stabilny,
- znacznik czasu wygenerowania (Europe/Warsaw),
- zapis do: app/results/najwieksze_zmiany_24h.json

Możliwe użycie:
- jako skrypt (python najwieksze_zmiany_24h.py),
- z kodu Pythona przez klasę TopStableMoversService.
"""

import json
import logging
import os
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List

import ccxt  # type: ignore
import numpy as np  # type: ignore
from pytz import timezone  # type: ignore

logger = logging.getLogger(__name__)


# ───────── Inicjalizacja giełdy ─────────

def create_exchange() -> ccxt.Exchange:
    """
    Tworzy i inicjalizuje instancję giełdy Binance (spot).
    """
    ex = ccxt.binance()
    ex.load_markets()
    return ex


# ───────── Funkcje pomocnicze ─────────

def is_normal_usdt_pair(symbol: str) -> bool:
    """
    Zwraca True, jeśli symbol jest „normalną” parą do USDT
    (bez lewarowanych UP/DOWN/BULL/BEAR/5L/5S).
    """
    blacklist = ["UP/", "DOWN/", "BULL/", "BEAR/", "5L/", "5S/"]
    return symbol.endswith("/USDT") and not any(token in symbol for token in blacklist)


def get_historical_closes(
    exchange: ccxt.Exchange, symbol: str, timeframe: str = "1h", limit: int = 24
) -> List[float]:
    """
    Pobiera ceny zamknięcia (close) dla ostatnich `limit` świec.
    Zwraca pustą listę, jeśli nie udało się pobrać pełnego zestawu danych.
    """
    try:
        ohlcv = exchange.fetch_ohlcv(symbol, timeframe=timeframe, limit=limit)
        closes = [x[4] for x in ohlcv]
        return closes if len(closes) == limit else []
    except Exception as e:
        logger.warning("Błąd pobierania OHLCV dla %s: %s", symbol, e)
        return []


def is_gradual_growth(prices: List[float], max_jump_threshold: float = 0.3) -> bool:
    """
    Sprawdza, czy wzrost jest „stopniowy” (bez dużych skoków).
    max_jump_threshold – maksymalny dopuszczalny skok między świecami (w ułamku, np. 0.3 = 30%).
    """
    if len(prices) < 2:
        return False
    returns = np.diff(prices) / prices[:-1]
    max_jump = float(np.max(np.abs(returns)))
    return max_jump < max_jump_threshold


# ───────── Serwis obiektowy ─────────

@dataclass
class TopStableMoversService:
    """
    Serwis odpowiedzialny za:
    - pobranie tickers z Binance,
    - przefiltrowanie normalnych par USDT,
    - odrzucenie „pompek”,
    - wyliczenie stabilnych wzrostów w 24h,
    - zapis wyniku do pliku JSON.
    """

    exchange: ccxt.Exchange
    timeframe: str = "1h"
    candles_limit: int = 24
    top_n: int = 20
    output_dir: str = "app/results"
    output_filename: str = "najwieksze_zmiany_24h.json"

    @property
    def output_path(self) -> str:
        return os.path.join(self.output_dir, self.output_filename)

    def get_top_movers_24h(self) -> List[Dict[str, Any]]:
        """
        Zwraca listę top N symboli z największym stabilnym wzrostem w 24h.
        """
        logger.info("Pobieram tickers z Binance (spot)...")
        tickers = self.exchange.fetch_tickers()
        results: List[Dict[str, Any]] = []

        for symbol, data in tickers.items():
            try:
                if not is_normal_usdt_pair(symbol):
                    continue
                market = self.exchange.markets.get(symbol)
                if not market or not market.get("active", False):
                    continue

                prices = get_historical_closes(
                    self.exchange,
                    symbol,
                    timeframe=self.timeframe,
                    limit=self.candles_limit,
                )
                if len(prices) != self.candles_limit:
                    continue

                if not is_gradual_growth(prices):
                    # odrzucamy „pompki”
                    continue

                change_pct = ((prices[-1] - prices[0]) / prices[0]) * 100
                results.append(
                    {
                        "symbol": symbol,
                        "change_24h_pct": round(change_pct, 2),
                        "status": "ok",
                    }
                )
            except Exception as e:
                logger.warning("Błąd podczas analizy symbolu %s: %s", symbol, e)

        results.sort(key=lambda x: x["change_24h_pct"], reverse=True)
        return results[: self.top_n]

    def build_output_payload(self, movers: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Buduje strukturę JSON do zapisu.
        """
        warsaw_time = datetime.now(timezone("Europe/Warsaw"))
        return {
            "generated_at": warsaw_time.isoformat(),
            "generated_at_human": warsaw_time.strftime("%Y-%m-%d %H:%M:%S"),
            "data": movers,
        }

    def save_output(self, payload: Dict[str, Any]) -> None:
        """
        Zapisuje wynik analizy do pliku JSON.
        """
        os.makedirs(self.output_dir, exist_ok=True)
        with open(self.output_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)
        logger.info("✅ Wynik zapisany do: %s", self.output_path)

    def run(self) -> Dict[str, Any]:
        """
        Pełny przebieg:
        - oblicz movers,
        - zbuduj payload,
        - zapisz do pliku,
        - zwróć dane (np. do testów).
        """
        logger.info("⏳ Analiza stabilnych wzrostów 24h...")
        movers = self.get_top_movers_24h()
        payload = self.build_output_payload(movers)
        self.save_output(payload)
        return payload


# ───────── CLI ─────────

def main() -> None:
    """
    Punkt wejścia przy uruchomieniu jako skrypt.
    """
    exchange = create_exchange()
    service = TopStableMoversService(exchange=exchange)
    service.run()


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    main()
