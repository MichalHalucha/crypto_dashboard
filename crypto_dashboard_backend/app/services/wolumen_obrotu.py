"""
Analiza wolumenu obrotu na Binance (Futures USDⓈ-M → Spot) dla listy krypto.

Wejście:
- JSON z listą krypto (np. app/results/najwieksze_zmiany_24h.json),
  w formacie:
  {
    "data": [
      {"symbol": "BTCUSDT", ...},
      ...
    ]
  }

Wyjście:
- app/results/wolumen_obrotu.json

Zawiera dla każdej krypto m.in.:
- średni wolumen z ostatnich świec,
- wolumen z ostatniej świecy,
- % zmiany wolumenu,
- kategorie (strong_increase / stable / ...),
- statystyki podsumowujące.

Możliwe uruchomienie:
- jako skrypt (python wolumen_obrotu.py),
- z nadpisaniem ścieżek przez ENV/CLI (INPUT_JSON/OUTPUT_JSON lub --input/--output),
- z kodu Pythona przez klasę VolumeAnalysisService.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Callable

import ccxt  # type: ignore
import pandas as pd  # type: ignore
from pytz import timezone  # type: ignore

logger = logging.getLogger(__name__)

# ======================= KONFIGURACJA ŚCIEŻEK =======================

BASE_DIR = Path.cwd()

# Domyślne ścieżki zgodnie z układem projektu
DEFAULT_INPUT = BASE_DIR / "app" / "results" / "najwieksze_zmiany_24h.json"
DEFAULT_OUTPUT = BASE_DIR / "app" / "results" / "wolumen_obrotu.json"

# Parametry z ENV (opcjonalnie)
ENV_INPUT = os.environ.get("INPUT_JSON") or os.environ.get("TOP_GAINERS_JSON")
ENV_OUTPUT = os.environ.get("OUTPUT_JSON")

# Parametry analizy
TIMEFRAME = "1h"
LIMIT = 48
MAX_RETRIES = 4
INITIAL_BACKOFF_SEC = 1.0
TIMEOUT_MS = 20000


# ======================= NARZĘDZIA =======================

def resolve_path(p: Optional[str], default: Path) -> Path:
    """
    Zwraca absolutną ścieżkę. Ścieżki względne liczone są względem BASE_DIR.
    """
    if not p:
        return default
    path = Path(p)
    if not path.is_absolute():
        path = BASE_DIR / path
    return path


def safe_load_json(path: Path) -> Dict[str, Any]:
    """
    Wczytuje JSON z pliku i upewnia się, że zawiera listę w polu 'data'.

    W razie błędu zwraca słownik:
    {
      "generated_at": None,
      "data": [],
      "_error": "Opis błędu",
      "_tried": ["ścieżka"]
    }
    """
    try:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict) or "data" not in data or not isinstance(
            data["data"], list
        ):
            raise ValueError("Oczekiwano obiektu z kluczem 'data' będącym listą.")
        data["_source_path"] = str(path)
        return data
    except Exception as e:
        logger.warning("Błąd przy wczytywaniu JSON z %s: %s", path, e)
        return {
            "generated_at": None,
            "data": [],
            "_error": f"{type(e).__name__}: {e}",
            "_tried": [str(path)],
        }


def with_retries(fn: Callable, *args, **kwargs):
    """
    Wywołuje funkcję z prostym mechanizmem retry z narastającym opóźnieniem.
    Używane głównie przy requestach do giełdy (ccxt).
    """
    backoff = INITIAL_BACKOFF_SEC
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            return fn(*args, **kwargs)
        except (
            ccxt.NetworkError,
            ccxt.DDoSProtection,
            ccxt.ExchangeNotAvailable,
            ccxt.RequestTimeout,
        ):
            if attempt == MAX_RETRIES:
                raise
            logger.warning("Błąd sieci, próba %s/%s, sleep=%ss", attempt, MAX_RETRIES, backoff)
            time.sleep(backoff)
            backoff *= 2


def categorize_change(pct: float) -> str:
    """
    Prosta kategoryzacja zmiany wolumenu w %.
    """
    if pct > 30:
        return "strong_increase"
    elif 10 < pct <= 30:
        return "moderate_increase"
    elif -10 <= pct <= 10:
        return "stable"
    elif -30 <= pct < -10:
        return "moderate_decrease"
    else:
        return "strong_decrease"


# ======================= INICJALIZACJA GIEŁD =======================

def init_exchange(exchange_id: str):
    """
    Tworzy i inicjalizuje instancję giełdy ccxt (np. binanceusdm, binance).
    """
    ex = getattr(ccxt, exchange_id)(
        {
            "enableRateLimit": True,
            "timeout": TIMEOUT_MS,
        }
    )
    with_retries(ex.load_markets)
    return ex


def map_to_usdm_variants(spot_like_symbol: str) -> List[str]:
    base_quote = spot_like_symbol.upper()
    return [f"{base_quote}:USDT", base_quote]


def map_to_spot_variants(spot_like_symbol: str) -> List[str]:
    return [spot_like_symbol.upper()]


def select_market(symbol_spot_like: str, ex_usdm, ex_spot) -> Tuple[Optional[str], Optional[str], List[str]]:
    """
    Dla symbolu w stylu SPOT (np. 'BTC/USDT') wybiera:
      - najpierw Futures USDM (o ile jest),
      - inaczej SPOT.

    Zwraca:
      (wybrany_symbol_ccxt, typ_rynku, lista_próbowanych_wariantów)
    """
    tried: List[str] = []
    if ex_usdm is not None:
        for v in map_to_usdm_variants(symbol_spot_like):
            tried.append(f"USDM:{v}")
            if v in ex_usdm.markets:
                return v, "futures", tried
    for v in map_to_spot_variants(symbol_spot_like):
        tried.append(f"SPOT:{v}")
        if v in ex_spot.markets:
            return v, "spot", tried
    return None, None, tried


# ======================= RDZEŃ ANALIZY =======================

def extract_symbols(raw_data: Dict[str, Any]) -> List[str]:
    """
    Z pliku wejściowego (z polem 'data') wyciąga listę symboli,
    normalizując do formy 'BASE/QUOTE' (np. BTC/USDT).
    """
    out: List[str] = []
    for item in raw_data.get("data", []):
        sym = (item or {}).get("symbol")
        if not isinstance(sym, str):
            continue
        sym = sym.strip().upper()
        if "/" not in sym:
            sym = f"{sym}/USDT"
        out.append(sym)
    # deduplikacja przy zachowaniu kolejności
    seen = set()
    uniq: List[str] = []
    for s in out:
        if s not in seen:
            uniq.append(s)
            seen.add(s)
    return uniq


def fetch_volume_analysis_for_file(
    input_json_path: Path,
    timeframe: str = TIMEFRAME,
    limit: int = LIMIT,
) -> Dict[str, Any]:
    """
    Główna funkcja analityczna:
    - wczytuje plik wejściowy z listą krypto,
    - próbuje dopasować każdy symbol do rynku (USDM → SPOT),
    - pobiera świece OHLCV,
    - liczy średni wolumen, ostatni wolumen i % zmiany,
    - klasyfikuje wynik i buduje podsumowanie.
    """
    source = safe_load_json(input_json_path)
    symbols_raw = extract_symbols(source)
    input_path_effective = source.get("_source_path", str(input_json_path))
    input_load_error = source.get("_error")

    try:
        ex_usdm = init_exchange("binanceusdm")
        usdm_init_error = None
    except Exception as e:
        ex_usdm = None
        usdm_init_error = str(e)
        logger.warning("Nie udało się zainicjalizować binanceusdm: %s", e)

    ex_spot = init_exchange("binance")

    results: List[Dict[str, Any]] = []
    totals_status = {
        "ok": 0,
        "not_found": 0,
        "insufficient_data": 0,
        "error": 0,
    }
    totals_category = {
        "strong_increase": 0,
        "moderate_increase": 0,
        "stable": 0,
        "moderate_decrease": 0,
        "strong_decrease": 0,
    }
    totals_by_market = {"futures": 0, "spot": 0}

    for spot_like in symbols_raw:
        try:
            chosen_symbol, market_type, tried_variants = select_market(
                spot_like, ex_usdm, ex_spot
            )
            if not chosen_symbol or not market_type:
                results.append(
                    {
                        "symbol": spot_like,
                        "status": "not_found",
                        "tried": tried_variants,
                        "message": "Brak na Futures USDⓈ-M i Spot (Binance)",
                    }
                )
                totals_status["not_found"] += 1
                continue

            ex = ex_usdm if market_type == "futures" else ex_spot
            try:
                ohlcv = with_retries(
                    ex.fetch_ohlcv,
                    chosen_symbol,
                    timeframe=timeframe,
                    limit=limit,
                )
            except Exception as e:
                results.append(
                    {
                        "symbol": spot_like,
                        "mapped_symbol": chosen_symbol,
                        "market_type": market_type,
                        "status": "error",
                        "error": str(e),
                        "tried": tried_variants,
                    }
                )
                totals_status["error"] += 1
                continue

            if not ohlcv:
                results.append(
                    {
                        "symbol": spot_like,
                        "mapped_symbol": chosen_symbol,
                        "market_type": market_type,
                        "status": "insufficient_data",
                        "message": "Brak świec OHLCV",
                        "tried": tried_variants,
                    }
                )
                totals_status["insufficient_data"] += 1
                continue

            df = pd.DataFrame(
                ohlcv,
                columns=[
                    "timestamp",
                    "open",
                    "high",
                    "low",
                    "close",
                    "volume",
                ],
            )
            if df["volume"].isna().all():
                results.append(
                    {
                        "symbol": spot_like,
                        "mapped_symbol": chosen_symbol,
                        "market_type": market_type,
                        "status": "insufficient_data",
                        "message": "Wolumen niedostępny",
                        "tried": tried_variants,
                    }
                )
                totals_status["insufficient_data"] += 1
                continue

            avg_volume = float(df["volume"].mean())
            last_volume = float(df["volume"].iloc[-1])
            volume_change_pct = (
                ((last_volume - avg_volume) / avg_volume) * 100 if avg_volume > 0 else 0.0
            )

            category = categorize_change(volume_change_pct)
            description = (
                "Wolumen dynamicznie rośnie"
                if volume_change_pct > 30
                else "Umiarkowany wzrost wolumenu"
                if 10 < volume_change_pct <= 30
                else "Wolumen stabilny"
                if -10 <= volume_change_pct <= 10
                else "Umiarkowany spadek wolumenu"
                if -30 <= volume_change_pct < -10
                else "Silny spadek wolumenu"
            )

            results.append(
                {
                    "symbol": spot_like,
                    "mapped_symbol": chosen_symbol,
                    "market_type": market_type,
                    "status": "ok",
                    "avg_volume": round(avg_volume, 6),
                    "last_volume": round(last_volume, 6),
                    "volume_change_pct": round(volume_change_pct, 2),
                    "category": category,
                    "description": description,
                    "tried": tried_variants,
                }
            )

            totals_status["ok"] += 1
            totals_by_market[market_type] += 1
            totals_category[category] += 1

        except Exception as e:
            logger.exception("Błąd przy analizie symbolu %s", spot_like)
            results.append(
                {
                    "symbol": spot_like,
                    "status": "error",
                    "error": str(e),
                }
            )
            totals_status["error"] += 1

    warsaw_time = datetime.now(timezone("Europe/Warsaw"))
    return {
        "generated_at": warsaw_time.isoformat(),
        "generated_at_human": warsaw_time.strftime("%Y-%m-%d %H:%M:%S"),
        "input_file": input_path_effective,
        "timeframe": timeframe,
        "limit": limit,
        "summary": {
            "count_input": len(symbols_raw),
            "totals_status": totals_status,
            "totals_by_market": totals_by_market,
            "categories_count": totals_category,
            "usdm_init_error": usdm_init_error,
            "input_error": input_load_error,
        },
        "data": results,
    }


# ======================= ZAPIS + SERWIS OOP =======================

def save_output(output: Dict[str, Any], output_path: Path) -> None:
    """
    Zapisuje wynik analizy do pliku JSON.
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    logger.info("Zapisano wynik analizy wolumenu do: %s", output_path)


@dataclass
class VolumeAnalysisService:
    """
    Obiektowa „fasada” nad analizą wolumenu.

    Umożliwia:
    - użycie w testach/innych modułach (bez pisania CLI),
    - łatwe podmiany parametrów (timeframe, limit).
    """

    timeframe: str = TIMEFRAME
    limit: int = LIMIT

    def analyze_file(self, input_path: Path) -> Dict[str, Any]:
        """
        Analizuje plik wejściowy i zwraca strukturę JSON (jeszcze bez zapisu).
        """
        return fetch_volume_analysis_for_file(
            input_json_path=input_path,
            timeframe=self.timeframe,
            limit=self.limit,
        )

    def analyze_and_save(self, input_path: Path, output_path: Path) -> None:
        """
        Analizuje i od razu zapisuje wynik do pliku JSON.
        """
        logger.info("Start analizy wolumenu: input=%s, output=%s", input_path, output_path)
        output = self.analyze_file(input_path)
        save_output(output, output_path)


# ======================= CLI: MAIN =======================

def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    """
    Parser argumentów CLI:
    --input  ścieżka do pliku wejściowego
    --output ścieżka do pliku wynikowego
    """
    p = argparse.ArgumentParser(description="Analiza wolumenu Binance (Futures→Spot)")
    p.add_argument("--input", dest="input_json", default=None, help="Ścieżka do wejścia JSON")
    p.add_argument("--output", dest="output_json", default=None, help="Ścieżka do wyjścia JSON")
    return p.parse_args(argv)


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    args = parse_args()

    input_path = resolve_path(args.input_json or ENV_INPUT, DEFAULT_INPUT)
    output_path = resolve_path(args.output_json or ENV_OUTPUT, DEFAULT_OUTPUT)

    logger.info("Wejście: %s", input_path)
    logger.info("Wyjście: %s", output_path)

    service = VolumeAnalysisService()

    try:
        service.analyze_and_save(input_path, output_path)
    except Exception as e:
        logger.exception("Błąd krytyczny analizy wolumenu: %s", e)
        sys.exit(1)
