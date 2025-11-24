"""
Analiza wskaźników technicznych (RSI, MACD, SMA, ADX) dla kryptowalut z Binance.

Priorytet:
- USDT-M Futures (USDⓈ-M),
- fallback na rynek spot (USDT/FDUSD/USDC).

Źródło listy:
- app/results/najwieksze_zmiany_24h.json (TOP N wg change_24h_pct, status == "ok").

Wynik:
- app/results/RSI_MACD_srednie_kroczace.json

Możliwe uruchomienie:
- bezpośrednio jako skrypt,
- z kodu Pythona przez klasę TechnicalIndicatorsService.
"""

import json
import logging
import os
from dataclasses import dataclass
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple

import ccxt  # type: ignore
import pandas as pd  # type: ignore
from pytz import timezone  # type: ignore
from ta.momentum import RSIIndicator  # type: ignore
from ta.trend import MACD, SMAIndicator, ADXIndicator  # type: ignore

logger = logging.getLogger(__name__)

# ─────────────────── Konfiguracja ───────────────────
TOP24H_JSON_PATH = "app/results/najwieksze_zmiany_24h.json"

TOP_N: Optional[int] = 20
ORDER_BY: str = "input"  # albo "score"

ALLOW_SPOT_FALLBACK: bool = True
SPOT_QUOTES: List[str] = ["USDT", "FDUSD", "USDC"]

TIMEFRAME: str = "1h"
CANDLES_LIMIT: int = 50

DEFAULT_RAW_CRYPTOS = ["BTC/USDT", "ETH/USDT", "PEPE/USDT", "MATIC/USDT"]

# ─────────────────── Inicjalizacja giełd ───────────────────

exchange_usdm = ccxt.binanceusdm()
exchange_usdm.load_markets()

exchange_spot = ccxt.binance()
exchange_spot.load_markets()


# ─────────────────── Pomocnicze ───────────────────

def _to_base_quote(sym: str) -> Optional[str]:
    """
    Normalizuje symbol do formatu 'BASE/QUOTE' (np. BTC/USDT).
    Obsługuje formy: 'BTCUSDT', 'BTC/USDT', itp.
    Zwraca None, gdy nie da się zinterpretować.
    """
    if not isinstance(sym, str) or not sym:
        return None

    s = sym.strip().upper().replace(" ", "")
    if "/" in s:
        base, quote = s.split("/", 1)
        base, quote = base.strip(), quote.strip()
        if base and quote:
            return f"{base}/{quote}"

    common_quotes = [
        "USDT",
        "BUSD",
        "USDC",
        "FDUSD",
        "TUSD",
        "BTC",
        "ETH",
    ]
    for q in common_quotes:
        if s.endswith(q) and len(s) > len(q):
            base = s[: -len(q)]
            if base and base.isalnum():
                return f"{base}/{q}"
    return None


def load_symbols_from_top24h(json_path: str, top_n: Optional[int] = TOP_N) -> List[str]:
    """
    Czyta app/results/najwieksze_zmiany_24h.json i zwraca listę symboli 'BASE/QUOTE'
    (posortowaną malejąco po change_24h_pct, przefiltrowaną po status == 'ok').
    """
    try:
        if not os.path.exists(json_path):
            logger.warning("Plik nie istnieje: %s", json_path)
            return []

        with open(json_path, "r", encoding="utf-8") as f:
            payload = json.load(f)

        rows = payload.get("data", [])
        if not isinstance(rows, list) or not rows:
            logger.warning(
                "Brak sekcji 'data' lub pusta lista w najwieksze_zmiany_24h.json"
            )
            return []

        filtered = [
            r
            for r in rows
            if isinstance(r, dict)
            and r.get("status") == "ok"
            and isinstance(r.get("symbol"), str)
        ]

        filtered.sort(
            key=lambda r: (r.get("change_24h_pct") is not None, r.get("change_24h_pct")),
            reverse=True,
        )

        if top_n is not None:
            filtered = filtered[:top_n]

        symbols: List[str] = []
        seen = set()
        for r in filtered:
            s = (r.get("symbol") or "").strip().upper()
            if "/" in s:
                base, quote = s.split("/", 1)
                candidate = f"{base}/{quote}"
            else:
                candidate = _to_base_quote(s) or ""
            if candidate and candidate not in seen:
                symbols.append(candidate)
                seen.add(candidate)

        if not symbols:
            logger.warning(
                "Nie znaleziono poprawnych symboli w 'data' (status == ok)."
            )
        return symbols

    except Exception as e:
        logger.exception("Błąd podczas wczytywania %s: %s", json_path, e)
        return []


def normalize_symbols(
    raw_symbols: List[str],
) -> Tuple[List[Tuple[str, str]], List[Dict[str, str]]]:
    """
    Mapuje 'BASE/QUOTE' → instrument do analizy:
      1) próbuje USDT-M Futures (USDⓈ-M),
      2) jeśli brak i ALLOW_SPOT_FALLBACK = True → próbuje SPOT (BASE/QUOTE, BASE/USDT, BASE/FDUSD, ...).

    Zwraca:
      - found: lista (symbol_ccxt, market_type) gdzie market_type ∈ {"usdm","spot"},
      - skipped: lista {"input": "...", "reason": "..."}.
    """
    found: List[Tuple[str, str]] = []
    skipped: List[Dict[str, str]] = []

    for symbol in raw_symbols:
        try:
            base, quote = symbol.split("/")
            base, quote = base.strip().upper(), quote.strip().upper()
        except ValueError:
            skipped.append(
                {"input": str(symbol), "reason": "nieprawidłowy format symbolu"}
            )
            continue

        usdm_candidates = [
            f"{base}/{quote}:USDT",
            f"1000{base}/{quote}:USDT",
        ]
        if quote != "USDT":
            usdm_candidates += [
                f"{base}/USDT:USDT",
                f"1000{base}/USDT:USDT",
            ]

        usdm_found = next(
            (c for c in usdm_candidates if c in exchange_usdm.markets), None
        )
        if usdm_found:
            found.append((usdm_found, "usdm"))
            continue

        if ALLOW_SPOT_FALLBACK:
            spot_candidates = [f"{base}/{quote}"] + [
                f"{base}/{q}" for q in SPOT_QUOTES
            ]
            spot_found = next(
                (c for c in spot_candidates if c in exchange_spot.markets), None
            )
            if spot_found:
                found.append((spot_found, "spot"))
                continue

        skipped.append(
            {
                "input": f"{base}/{quote}",
                "reason": "brak na USDM; brak na spot lub inna kwota",
            }
        )
    return found, skipped


def get_historical_data(
    symbol: str, market_type: str, timeframe: str = TIMEFRAME, limit: int = CANDLES_LIMIT
) -> pd.DataFrame:
    """
    Pobiera dane OHLCV dla danego symbolu i rynku (usdm/spot) i zwraca DataFrame.
    """
    ex = exchange_usdm if market_type == "usdm" else exchange_spot
    ohlcv = ex.fetch_ohlcv(symbol, timeframe=timeframe, limit=limit)
    df = pd.DataFrame(
        ohlcv, columns=["timestamp", "open", "high", "low", "close", "volume"]
    )
    df = df[df["close"] > 0]
    df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms")
    return df


# ─────────────────── Analiza wskaźników ───────────────────

def analyze_crypto(symbol: str, market_type: str) -> Dict[str, Any]:
    """
    Analizuje pojedynczy instrument (RSI, MACD, SMA, ADX) i zwraca wynik + score.
    """
    try:
        df = get_historical_data(symbol, market_type)
    except Exception as e:
        logger.warning("Błąd pobierania danych dla %s (%s): %s", symbol, market_type, e)
        return {
            "symbol": symbol,
            "market_type": market_type,
            "status": "failed_analysis",
            "error": str(e),
        }

    num_candles = len(df)
    missing: List[str] = []
    indicators: Dict[str, Any] = {}

    # RSI
    if num_candles >= 14:
        try:
            df["RSI"] = RSIIndicator(df["close"], window=14).rsi()
            indicators["rsi"] = round(float(df["RSI"].iloc[-1]), 2)
            indicators["rsi_signal"] = (
                "buy"
                if indicators["rsi"] < 30
                else "sell"
                if indicators["rsi"] > 70
                else "neutral"
            )
        except Exception as e:
            missing.append(f"RSI ({e})")
    else:
        missing.append("RSI (min 14 świec)")

    # MACD
    if num_candles >= 26:
        try:
            macd = MACD(df["close"], window_slow=26, window_fast=12, window_sign=9)
            df["MACD"] = macd.macd()
            df["MACD_signal"] = macd.macd_signal()
            indicators["macd"] = round(float(df["MACD"].iloc[-1]), 4)
            indicators["macd_signal"] = round(float(df["MACD_signal"].iloc[-1]), 4)
            indicators["macd_decision"] = (
                "buy"
                if indicators["macd"] > indicators["macd_signal"]
                else "sell"
            )
        except Exception as e:
            missing.append(f"MACD ({e})")
    else:
        missing.append("MACD (min 26 świec)")

    # SMA
    if num_candles >= 20:
        try:
            df["SMA_5"] = SMAIndicator(df["close"], window=5).sma_indicator()
            df["SMA_20"] = SMAIndicator(df["close"], window=20).sma_indicator()
            indicators["sma_5"] = round(float(df["SMA_5"].iloc[-1]), 4)
            indicators["sma_20"] = round(float(df["SMA_20"].iloc[-1]), 4)
            indicators["sma_decision"] = (
                "buy"
                if indicators["sma_5"] > indicators["sma_20"]
                else "sell"
            )
        except Exception as e:
            missing.append(f"SMA ({e})")
    else:
        missing.append("SMA (min 20 świec)")

    # ADX
    if num_candles >= 14:
        try:
            df["ADX"] = ADXIndicator(
                df["high"], df["low"], df["close"], window=14
            ).adx()
            indicators["adx"] = round(float(df["ADX"].iloc[-1]), 2)
            indicators["adx_strength"] = (
                "strong" if indicators["adx"] > 25 else "weak"
            )
        except Exception as e:
            missing.append(f"ADX ({e})")
    else:
        missing.append("ADX (min 14 świec)")

    if not indicators:
        return {
            "symbol": symbol,
            "market_type": market_type,
            "status": "failed_analysis",
            "error": "Brak wystarczających danych do obliczenia jakiegokolwiek wskaźnika",
        }

    score = 0
    if indicators.get("rsi_signal") == "buy":
        score += 1
    if indicators.get("macd_decision") == "buy":
        score += 1
    if indicators.get("sma_decision") == "buy":
        score += 1
    if indicators.get("adx_strength") == "strong":
        score += 1

    return {
        "symbol": symbol,
        "market_type": market_type,
        "status": "complete",
        "candles": num_candles,
        "score": score,
        **indicators,
        "missing_indicators": missing,
    }


def analyze_all(pairs_in_order: List[Tuple[str, str]]) -> Dict[str, List[Dict[str, Any]]]:
    """
    Analizuje wszystkie pary i rozdziela wyniki na:
    - complete,
    - failed_analysis.
    """
    results: Dict[str, List[Dict[str, Any]]] = {
        "complete": [],
        "failed_analysis": [],
    }
    for sym, mtype in pairs_in_order:
        res = analyze_crypto(sym, mtype)
        if res["status"] == "complete":
            results["complete"].append(res)
        else:
            results["failed_analysis"].append(res)

    if ORDER_BY == "score":
        results["complete"].sort(key=lambda x: x.get("score", 0), reverse=True)
    return results


# ─────────────────── Serwis OOP + main ───────────────────

@dataclass
class TechnicalIndicatorsService:
    """
    Serwis odpowiedzialny za pełen przebieg analizy wskaźników technicznych.
    """

    input_path: str = TOP24H_JSON_PATH
    output_dir: str = "app/results"
    output_filename: str = "RSI_MACD_srednie_kroczace.json"

    @property
    def output_path(self) -> str:
        return os.path.join(self.output_dir, self.output_filename)

    def run(self) -> Dict[str, Any]:
        """
        Główny przebieg:
        1. wczytaj symbole z najwieksze_zmiany_24h.json,
        2. fallback na listę domyślną, jeśli brak,
        3. zmapuj na rynki (USDM → spot fallback),
        4. przeprowadź analizę wskaźników,
        5. zapisz wynik do JSON.
        """
        raw_from_json = load_symbols_from_top24h(self.input_path, TOP_N)
        raw_cryptos = raw_from_json if raw_from_json else DEFAULT_RAW_CRYPTOS

        pairs, skipped = normalize_symbols(raw_cryptos)

        warsaw_time = datetime.now(timezone("Europe/Warsaw"))

        os.makedirs(self.output_dir, exist_ok=True)
        output_path = self.output_path

        analyzed_pairs_meta = [{"symbol": s, "market_type": m} for (s, m) in pairs]

        if not pairs:
            logger.error(
                "Brak poprawnych symboli do analizy (ani USDM, ani SPOT). Zapisuję pusty wynik."
            )
            output = {
                "generated_at": warsaw_time.isoformat(),
                "generated_at_human": warsaw_time.strftime(
                    "%Y-%m-%d %H:%M:%S"
                ),
                "source_file": self.input_path,
                "top_n": TOP_N,
                "order_by": ORDER_BY,
                "timeframe": TIMEFRAME,
                "limit_candles": CANDLES_LIMIT,
                "allow_spot_fallback": ALLOW_SPOT_FALLBACK,
                "spot_quotes_tried": SPOT_QUOTES,
                "input_symbols_raw": raw_cryptos,
                "input_pairs_analyzed": analyzed_pairs_meta,
                "not_found": skipped,
                "data": {"complete": [], "failed_analysis": []},
            }
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(output, f, indent=2, ensure_ascii=False)
            return output

        data = analyze_all(pairs)

        output = {
            "generated_at": warsaw_time.isoformat(),
            "generated_at_human": warsaw_time.strftime("%Y-%m-%d %H:%M:%S"),
            "source_file": self.input_path,
            "top_n": TOP_N,
            "order_by": ORDER_BY,
            "timeframe": TIMEFRAME,
            "limit_candles": CANDLES_LIMIT,
            "allow_spot_fallback": ALLOW_SPOT_FALLBACK,
            "spot_quotes_tried": SPOT_QUOTES,
            "input_symbols_raw": raw_cryptos,
            "input_pairs_analyzed": analyzed_pairs_meta,
            "not_found": skipped,
            "data": data,
        }

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(output, f, indent=2, ensure_ascii=False)

        logger.info("Wynik RSI/MACD/SMA/ADX zapisany do: %s", output_path)
        return output


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    service = TechnicalIndicatorsService()
    service.run()
