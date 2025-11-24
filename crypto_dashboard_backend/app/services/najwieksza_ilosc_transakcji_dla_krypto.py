"""
Analiza 24-godzinnego wolumenu transakcyjnego dla kryptowalut o największej kapitalizacji (proxy: quoteVolume).

Dane wejściowe:
- tickery z Binance (spot),
- pary kończące się na /USDC (jako proxy dużych rynków).

Dane wyjściowe:
- symbol pary (np. BTC/USDC),
- volume_24h (quoteVolume),
- timestamp wygenerowania (Europe/Warsaw),
- zapis do: app/results/najwieksza_ilosc_transakcji_dla_krypto.json

Możliwe użycie:
- jako skrypt,
- przez klasę MarketCapVolumeService.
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


@dataclass
class MarketCapVolumeService:
    """
    Serwis odpowiedzialny za:
    - wybranie top rynków wg „kapitalizacji” (quoteVolume na /USDC),
    - pobranie 24h wolumenu transakcyjnego dla tych par,
    - zapis do JSON.
    """

    exchange: ccxt.Exchange
    top_limit: int = 20
    output_dir: str = "app/results"
    output_filename: str = "najwieksza_ilosc_transakcji_dla_krypto.json"

    @property
    def output_path(self) -> str:
        return os.path.join(self.output_dir, self.output_filename)

    def get_top_cryptos_by_market_cap(self) -> List[Tuple[str, float]]:
        """
        Zwraca listę (symbol, market_cap_proxy) dla top N par /USDC.
        market_cap_proxy = quoteVolume z tickera.
        """
        tickers = self.exchange.fetch_tickers()
        market_data: List[Tuple[str, float]] = []

        for symbol, data in tickers.items():
            try:
                if symbol.endswith("/USDC"):
                    market_cap = float(data.get("quoteVolume", 0) or 0)
                    if market_cap > 0:
                        market_data.append((symbol, market_cap))
            except Exception as e:
                logger.warning(
                    "Błąd przy obróbce tickera %s w market_cap: %s", symbol, e
                )

        sorted_data = sorted(market_data, key=lambda x: x[1], reverse=True)
        return sorted_data[: self.top_limit]

    def get_transaction_volume(self, symbols: List[Tuple[str, float]]) -> List[Dict[str, Any]]:
        """
        Dla listy (symbol, market_cap_proxy) pobiera 24h wolumen transakcyjny (quoteVolume).
        """
        volume_data: List[Dict[str, Any]] = []
        for symbol, _ in symbols:
            try:
                ticker = self.exchange.fetch_ticker(symbol)
                volume = float(ticker.get("quoteVolume", 0) or 0)
                volume_data.append(
                    {
                        "symbol": symbol,
                        "volume_24h": round(volume, 2),
                    }
                )
            except Exception as e:
                logger.warning(
                    "Błąd pobierania wolumenu dla %s: %s", symbol, e
                )
                volume_data.append(
                    {
                        "symbol": symbol,
                        "volume_24h": None,
                        "error": str(e),
                    }
                )
        return volume_data

    def build_output_payload(self, volume_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Buduje strukturę JSON, którą zapisujemy do pliku.
        """
        warsaw_time = datetime.now(timezone("Europe/Warsaw"))
        return {
            "generated_at": warsaw_time.isoformat(),
            "generated_at_human": warsaw_time.strftime("%Y-%m-%d %H:%M:%S"),
            "data": volume_data,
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
        1) wybór top rynków wg market_cap_proxy,
        2) pobranie wolumenów,
        3) zapis do pliku.
        """
        logger.info("📊 Pobieranie danych kapitalizacji i wolumenów...")
        top_cryptos = self.get_top_cryptos_by_market_cap()
        volume_data = self.get_transaction_volume(top_cryptos)
        payload = self.build_output_payload(volume_data)
        self.save_output(payload)
        return payload


def main() -> None:
    exchange = create_exchange()
    service = MarketCapVolumeService(exchange=exchange)
    service.run()


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    main()
