"""
Analiza trendu SMA dla największych kryptowalut pod względem wolumenu (proxy kapitalizacji).

Dla top N par /USDT:
- pobiera ostatnie 50 dziennych świec,
- liczy SMA(5) i SMA(20),
- określa:
    * trend: 'uptrend' / 'downtrend',
    * decision: 'invest' / 'hold',
- zapisuje wynik do: app/results/krypto.json

Możliwe użycie:
- jako skrypt,
- przez klasę SmaTrendService.
"""

import json
import logging
import os
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Tuple

import ccxt  # type: ignore
from pytz import timezone  # type: ignore

logger = logging.getLogger(__name__)


def create_exchange() -> ccxt.Exchange:
    """
    Inicjalizuje giełdę Binance (spot).
    """
    ex = ccxt.binance()
    ex.load_markets()
    return ex


def calculate_sma(prices: List[float], period: int = 5) -> List[Any]:
    """
    Liczy prostą średnią kroczącą (SMA) dla listy cen.
    Zwraca listę tej samej długości, z None tam, gdzie nie ma jeszcze pełnego okna.
    """
    sma: List[Any] = []
    for i in range(len(prices)):
        if i + 1 >= period:
            window = prices[i + 1 - period : i + 1]
            sma.append(round(sum(window) / period, 4))
        else:
            sma.append(None)
    return sma


@dataclass
class SmaTrendService:
    """
    Serwis analizujący trendy SMA(5) i SMA(20) dla największych krypto (wg wolumenu).
    """

    exchange: ccxt.Exchange
    top_limit: int = 3
    timeframe: str = "1d"
    candles_limit: int = 50
    output_dir: str = "app/results"
    output_filename: str = "krypto.json"

    @property
    def output_path(self) -> str:
        return os.path.join(self.output_dir, self.output_filename)

    def get_top_cryptos(self) -> List[str]:
        """
        Zwraca listę symboli /USDT o największym 24h wolumenie (quoteVolume).
        """
        tickers = self.exchange.fetch_tickers()
        market_data: List[Tuple[str, float]] = []

        for symbol, data in tickers.items():
            try:
                if symbol.endswith("/USDT") and symbol in self.exchange.markets:
                    volume = float(data.get("quoteVolume", 0) or 0)
                    if volume > 0:
                        market_data.append((symbol, volume))
            except Exception as e:
                logger.warning(
                    "Błąd przy analizie tickera %s w get_top_cryptos: %s", symbol, e
                )

        market_data.sort(key=lambda x: x[1], reverse=True)
        return [x[0] for x in market_data[: self.top_limit]]

    def get_historical_data(self, symbol: str) -> Tuple[List[str], List[float]]:
        """
        Pobiera dane OHLCV i wyciąga daty + ceny zamknięcia.
        """
        ohlcv = self.exchange.fetch_ohlcv(
            symbol, timeframe=self.timeframe, limit=self.candles_limit
        )
        dates = [
            datetime.fromtimestamp(x[0] / 1000).strftime("%Y-%m-%d") for x in ohlcv
        ]
        close_prices = [float(x[4]) for x in ohlcv]
        return dates, close_prices

    def analyze_symbol(self, symbol: str) -> Dict[str, Any]:
        """
        Analizuje pojedynczy symbol:
        - pobiera dane historyczne,
        - liczy SMA(5) i SMA(20),
        - określa trend i decyzję inwestycyjną.
        """
        dates, close_prices = self.get_historical_data(symbol)
        sma_5 = calculate_sma(close_prices, 5)
        sma_20 = calculate_sma(close_prices, 20)

        last_sma_5_list = [x for x in sma_5 if x is not None]
        last_sma_20_list = [x for x in sma_20 if x is not None]

        if not last_sma_5_list or not last_sma_20_list:
            logger.warning(
                "Brak wystarczających danych SMA dla %s", symbol
            )
            decision = "hold"
            trend = "unknown"
        else:
            last_sma_5 = last_sma_5_list[-1]
            last_sma_20 = last_sma_20_list[-1]

            decision = "invest" if last_sma_5 > last_sma_20 else "hold"
            trend = "uptrend" if last_sma_5 > last_sma_20 else "downtrend"

        return {
            "symbol": symbol,
            "trend": trend,
            "decision": decision,
            "dates": dates,
            "close_prices": close_prices,
            "sma_5": sma_5,
            "sma_20": sma_20,
        }

    def build_output_payload(self, results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Buduje strukturę JSON do zapisu.
        """
        warsaw_time = datetime.now(timezone("Europe/Warsaw"))
        return {
            "generated_at": warsaw_time.isoformat(),
            "generated_at_human": warsaw_time.strftime("%Y-%m-%d %H:%M:%S"),
            "data": results,
        }

    def save_output(self, payload: Dict[str, Any]) -> None:
        """
        Zapisuje wynik do pliku JSON.
        """
        os.makedirs(self.output_dir, exist_ok=True)
        with open(self.output_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)
        logger.info("✅ Wynik zapisany do: %s", self.output_path)

    def run(self) -> Dict[str, Any]:
        """
        Pełny przebieg:
        - wybór top symboli,
        - analiza SMA,
        - zapis do pliku.
        """
        top_cryptos = self.get_top_cryptos()
        results: List[Dict[str, Any]] = []

        for symbol in top_cryptos:
            logger.info("📊 Analiza SMA: %s", symbol)
            try:
                results.append(self.analyze_symbol(symbol))
            except Exception as e:
                logger.exception("Błąd analizy symbolu %s: %s", symbol, e)

        payload = self.build_output_payload(results)
        self.save_output(payload)
        return payload


def main() -> None:
    exchange = create_exchange()
    service = SmaTrendService(exchange=exchange)
    service.run()


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    main()
